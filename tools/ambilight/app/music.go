package main

import (
	"math"
	"math/rand"
)

const (
	bands     = 16  // one record of audio-levels
	bassBands = 5   // 40 to 250 Hz
	quiet     = -66 // dB; below this the music has stopped
)

// music turns band levels into light. It follows the volume by itself: 1.0 is
// the loudest recent sound, not full scale.
type music struct {
	peak      float64 // loudest band recently, dB
	bandTop   [bands]float64
	last      [bands]float64
	rise      float64    // usual rise from one record to the next, dB
	spread    float64    // its variance
	bass      [2]float64 // the two records before this one, dB
	bassTop   float64
	since     int            // records since the last beat
	level     [bands]float64 // 0..1, rises at once and falls smoothly
	loud      float64        // 0..1 over all bands, follows slowly
	beat      float64        // 1 on a bass hit, then falls
	started   bool
	predicted bool // flash calls come from tempo, not from update
	disco     disco
}

// update takes one record, 47 per second.
func (m *music) update(record []byte) {
	const span = 30.0 // dB between dark and full
	if !m.started {
		m.started, m.peak, m.bassTop = true, quiet, quiet
		for i := range m.bandTop {
			m.bandTop[i] = quiet
			m.last[i] = max(quiet, float64(record[i])*84/255-84)
		}
	}
	var db [bands]float64
	now := -84.0
	for i := range db {
		db[i] = float64(record[i])*84/255 - 84
		now = max(now, db[i])
	}
	// Both references fall 3 dB per second, so a quiet song brightens soon.
	m.peak = max(now, m.peak-0.064, quiet+10)
	loud, rise := 0.0, 0.0
	for i := range db {
		m.bandTop[i] = max(db[i], m.bandTop[i]-0.064, m.peak-24)
		v := 0.0
		if db[i] > quiet {
			v = max(0, min(1, (db[i]-m.bandTop[i]+span)/span))
		}
		m.level[i] = max(v, m.level[i]*0.86)
		loud += v / bands
		level := max(db[i], quiet)
		rise += max(0, min(20, level-m.last[i])) / bands
		m.last[i] = level
	}
	m.loud += (loud - m.loud) * 0.05
	// A beat is a bass hit: the bass jumps to near its recent maximum. The sharp
	// attack over all bands gives the moment, because long bass notes start too
	// softly for that. Drums without bass do not count. At most 3.6 per second.
	power := 0.0
	for _, v := range db[:bassBands] {
		power += math.Pow(10, max(quiet, v)/10)
	}
	bass := 10 * math.Log10(power)
	m.bassTop = max(bass, m.bassTop-0.128, quiet+6)
	jump := bass - min(m.bass[0], m.bass[1])
	m.bass[0], m.bass[1] = m.bass[1], bass
	m.beat *= 0.9
	m.disco.turn += (m.disco.goal - m.disco.turn) * 0.12
	m.since++
	attack := rise > 1 && rise > m.rise+1.5*math.Sqrt(m.spread)
	if !m.predicted && attack && jump > 2.5 && bass > m.bassTop-12 && bass > quiet+11 && m.since >= 14 {
		m.beat, m.since = 1, 0
		m.disco.next()
	}
	d := rise - m.rise
	m.rise += 0.02 * d
	m.spread += 0.02 * (d*d - m.spread)
}

// flash marks a predicted beat: full with bass, weaker in parts without it.
func (m *music) flash() {
	if m.loud < 0.03 {
		return
	}
	m.disco.next()
	m.beat = max(m.beat, 0.6)
	if m.bass[1] > m.bassTop-12 && m.bass[1] > quiet+11 {
		m.beat = 1
	}
}

// disco is a ring of coloured blocks around the TV that turns on every beat.
type disco struct {
	hues  [6]float64
	beats int
	goal  float64 // where the ring turns to, in blocks clockwise
	turn  float64 // where it is now
}

// next is one beat: the ring turns by one block and one block gets a new random
// colour. Every 8 beats all colours change and the ring turns the other way.
func (d *disco) next() {
	n := len(d.hues)
	if d.beats%8 == 0 {
		for i := range d.hues {
			d.hues[i] = float64(i) / float64(n) // so that neighbours always differ
		}
		for i := range d.hues {
			d.recolour(i)
		}
	} else {
		d.recolour(rand.Intn(n))
	}
	if d.beats/8%2 == 0 {
		d.goal++
	} else {
		d.goal--
	}
	d.beats++
}

// recolour picks a random hue that differs clearly from both neighbours.
func (d *disco) recolour(i int) {
	n := len(d.hues)
	a, b := d.hues[(i+1)%n], d.hues[(i+n-1)%n]
	for {
		h := rand.Float64()
		if math.Abs(near(h-a, 1)) > 0.15 && math.Abs(near(h-b, 1)) > 0.15 {
			d.hues[i] = h
			return
		}
	}
}

// colour returns the colour at one LED, with a short blend between blocks.
func (d *disco) colour(l led) rgb {
	n := len(d.hues)
	at := math.Mod(around(l)*float64(n)-d.turn, float64(n))
	if at < 0 {
		at += float64(n)
	}
	i := int(at) % n
	c, next := hue(d.hues[i]), hue(d.hues[(i+1)%n])
	mix := max(0, (at-math.Floor(at)-0.85)/0.15)
	for ch := range c {
		c[ch] += (next[ch] - c[ch]) * mix
	}
	return c
}

// around runs clockwise from 0 at the top left corner to 1, by true distance.
func around(l led) float64 {
	f := (float64(l.index) + 0.5) / float64(l.count)
	return ([4]float64{0, 16, 25, 41}[l.side] + f*[4]float64{16, 9, 16, 9}[l.side]) / 50
}

// place is 0 at the bottom centre and 1 at the top centre, equal on both sides.
func place(l led) float64 {
	f := (float64(l.index) + 0.5) / float64(l.count)
	switch l.side {
	case bottom:
		return math.Abs(f-0.5) * 16 / 25
	case top:
		return 1 - math.Abs(f-0.5)*16/25
	case right:
		f = 1 - f
	}
	return (8 + 9*f) / 25
}

// hue gives a full colour; 0 red, 1/3 green, 2/3 blue.
func hue(h float64) (c rgb) {
	for i := range c {
		d := math.Abs(math.Mod(h*6+[3]float64{0, 4, 2}[i], 6) - 3)
		c[i] = 255 * max(0, min(1, d-1))
	}
	return c
}

// apply returns base with the brightness of the music.
func (m *music) apply(c config, leds []led, base []rgb) []rgb {
	out := make([]rgb, len(base))
	gain := float64(c.Sensitivity) / 100
	for i, l := range leds {
		colour, floor, v := base[i], 0.0, 0.0
		switch c.Style {
		case "pulse":
			floor, v = 0.06, m.beat
		case "spectrum":
			at := place(l) * (bands - 1)
			n := int(at)
			v = m.level[n]
			if n+1 < bands {
				v += (m.level[n+1] - v) * (at - float64(n))
			}
			floor, v = 0.03, v*v
			colour = rgb{}
			if c.Sides[l.side].On {
				colour = saturate(hue(place(l)*0.8), c.Saturation)
			}
		case "disco":
			floor, v = 0.15, max(m.beat, m.loud*0.35)
			colour = rgb{}
			if c.Sides[l.side].On {
				colour = saturate(m.disco.colour(l), c.Saturation)
			}
		default:
			floor, v = 0.2, max(m.beat, m.loud*0.35)
		}
		k := floor + (1-floor)*min(1, v*gain)
		for ch := range colour {
			out[i][ch] = colour[ch] * k
		}
	}
	return out
}
