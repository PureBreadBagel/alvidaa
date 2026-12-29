package main

import (
	"math"
	"time"
)

// A light that answers a drum is always late: hearing, analysing and sending
// take some 50 ms. tempo learns the beat instead and predicts the next one.
// Positions count records of audio-levels and mark the true time in the sound.
const (
	recordRate = 48000.0 / 1024
	memory     = 8 * 47 // records
	lightLag   = 0.020  // seconds from deciding a flash to seeing it
)

type tempo struct {
	n       int // records seen
	last    [bands]float64
	onset   [memory]float64 // rise over all bands, dB
	low     [memory]float64 // rise of the bass
	period  float64         // records per beat, 0 while there is no clear beat
	phase   float64         // position of one beat
	doubts  int             // results in a row that disagree with phase
	weak    int             // results in a row without a clear beat
	started time.Time       // smoothed time of position 0
}

func (t *tempo) update(record []byte, now time.Time) {
	i := t.n % memory
	t.onset[i], t.low[i] = 0, 0
	for b := range t.last {
		v := max(quiet, float64(record[b])*84/255-84)
		if t.n > 0 {
			d := max(0, min(20, v-t.last[b]))
			t.onset[i] += d / bands
			if b < bassBands {
				t.low[i] += d / bassBands
			}
		}
		t.last[b] = v
	}
	t.n++
	// Record n-1 ends at position n. Smooth the clock, as records arrive unevenly.
	zero := now.Add(-seconds(float64(t.n) / recordRate))
	if d := zero.Sub(t.started); d > 150*time.Millisecond || d < -150*time.Millisecond {
		t.started = zero
	} else {
		t.started = t.started.Add(d / 20)
	}
	if t.n >= 3*47 && t.n%24 == 0 {
		t.solve()
	}
}

func seconds(s float64) time.Duration { return time.Duration(s * float64(time.Second)) }

// near returns the distance from x to the closest multiple of period.
func near(x, period float64) float64 { return x - math.Round(x/period)*period }

func (t *tempo) solve() {
	count := min(t.n, memory)
	first := t.n - count
	all, low := make([]float64, count), make([]float64, count)
	meanAll, meanLow, sum := 0.0, 0.0, 0.0
	for k := range all {
		meanAll += t.onset[(first+k)%memory] / float64(count)
		meanLow += t.low[(first+k)%memory] / float64(count)
	}
	for k := range all {
		w := math.Exp(-float64(count-1-k) / (4 * recordRate))
		all[k] = w * max(0, t.onset[(first+k)%memory]-meanAll)
		low[k] = w * max(0, t.low[(first+k)%memory]-meanLow)
		sum += all[k]
	}
	if sum < 1 {
		t.unclear()
		return
	}
	// Strength of a tempo: how well the hits fit its beats and half beats.
	power := func(step float64) float64 {
		s, c := math.Sincos(step)
		x, y, re, im := 1.0, 0.0, 0.0, 0.0
		for _, v := range all {
			re += v * x
			im += v * y
			x, y = x*c-y*s, x*s+y*c
		}
		return math.Hypot(re, im)
	}
	best, period, clear := 0.0, 0.0, 0.0
	for bpm := 70.0; bpm < 140; bpm += 0.25 {
		p := 60 * recordRate / bpm
		fit := power(2*math.Pi/p) + power(4*math.Pi/p)
		usual := math.Log2(bpm/100) / 0.7
		score := fit * math.Exp(-usual*usual/2)
		if t.period > 0 {
			d := (bpm - 60*recordRate/t.period) / 1.5
			score *= 1 + 0.15*math.Exp(-d*d/2)
		}
		if score > best {
			best, period, clear = score, p, fit/sum
		}
	}
	if clear < 0.45 {
		t.unclear()
		return
	}
	t.weak = 0
	same := t.period > 0 && math.Abs(period/t.period-1) < 0.03
	// Which moment of the period is the beat: most hits, bass counts extra.
	const width = 0.025 * recordRate
	top, phase := 0.0, 0.0
	for s := 0.0; s < 32; s++ {
		at := s / 32 * period
		score, weight, shift := 0.0, 0.0, 0.0
		for k := range all {
			d := near(float64(first+k)-at, period)
			if math.Abs(d) > 4*width {
				continue
			}
			g := math.Exp(-d * d / (2 * width * width))
			score += g * (all[k] + 0.7*low[k])
			weight += g * all[k]
			shift += g * all[k] * d
		}
		if same {
			d := near(at-t.phase, period) / (0.04 * recordRate)
			score *= 1 + 0.35*math.Exp(-d*d/2)
		}
		if score > top {
			top, phase = score, at+shift/max(weight, 1e-9)
		}
	}
	now := float64(t.n)
	phase += math.Round((now-phase)/period) * period
	if same {
		if d := near(phase-t.phase, period); math.Abs(d) < 0.12*period {
			phase -= d / 2
			t.doubts = 0
		} else if t.doubts < 3 { // keep the beat until the new one is certain
			t.doubts++
			period = t.period
			phase = t.phase + math.Round((now-t.phase)/period)*period
		} else {
			t.doubts = 0
		}
	}
	t.period, t.phase = period, phase
}

func (t *tempo) unclear() {
	if t.weak++; t.weak >= 4 {
		t.period, t.doubts = 0, 0
	}
}

// beat is what the lights need to know of a tempo.
type beat struct {
	first  time.Time
	period time.Duration // 0: no clear beat
}

func (t *tempo) beat() beat {
	if t.period == 0 {
		return beat{}
	}
	return beat{t.started.Add(seconds(t.phase / recordRate)), seconds(t.period / recordRate)}
}

// due reports whether a beat falls due at now and the last flash was not for it.
func (b beat) due(now, flashed time.Time) bool {
	if b.period == 0 {
		return false
	}
	since := now.Sub(b.first) % b.period
	if since < 0 {
		since += b.period
	}
	return since < 80*time.Millisecond && now.Sub(flashed) > b.period*6/10
}
