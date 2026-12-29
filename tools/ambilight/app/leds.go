package main

import "strconv"

const (
	frameW    = 160
	frameH    = 90
	frameSize = frameW * frameH * 3
)

// First side when walking clockwise from each corner.
var corners = map[string]int{"tl": top, "tr": right, "br": bottom, "bl": left}

// led is one physical LED. Index counts clockwise along its side.
type led struct{ side, index, count int }

// layout lists the LEDs in data order, starting at the DI end.
func layout(c config) []led {
	leds := make([]led, 0, c.total())
	first := corners[c.Corner]
	for n := 0; n < 4; n++ {
		s := (first + n) % 4
		if !c.Clockwise {
			s = (first + 3 - n) % 4
		}
		count := c.Sides[s].Count
		for i := 0; i < count; i++ {
			index := i
			if !c.Clockwise {
				index = count - 1 - i
			}
			leds = append(leds, led{s, index, count})
		}
	}
	return leds
}

type rgb [3]float64

// sample averages the outer 10% of the picture next to one LED.
func sample(frame []byte, l led) rgb {
	const dx, dy = frameW / 10, frameH / 10
	extent := frameW
	if l.side%2 == 1 {
		extent = frameH
	}
	a, b := l.index*extent/l.count, (l.index+1)*extent/l.count
	if a == b {
		b++
	}
	var x0, y0, x1, y1 int
	switch l.side {
	case top:
		x0, y0, x1, y1 = a, 0, b, dy
	case right:
		x0, y0, x1, y1 = frameW-dx, a, frameW, b
	case bottom:
		x0, y0, x1, y1 = frameW-b, frameH-dy, frameW-a, frameH
	default:
		x0, y0, x1, y1 = 0, frameH-b, dx, frameH-a
	}
	var sum [3]int
	for y := y0; y < y1; y++ {
		row := frame[3*(y*frameW+x0) : 3*(y*frameW+x1)]
		for i := 0; i < len(row); i += 3 {
			sum[0] += int(row[i])
			sum[1] += int(row[i+1])
			sum[2] += int(row[i+2])
		}
	}
	area := float64((x1 - x0) * (y1 - y0))
	return rgb{float64(sum[0]) / area, float64(sum[1]) / area, float64(sum[2]) / area}
}

func clamp(v float64) float64 { return max(0, min(255, v)) }

// saturate moves a colour away from (or towards) grey of the same brightness.
func saturate(c rgb, percent int) rgb {
	grey := 0.2126*c[0] + 0.7152*c[1] + 0.0722*c[2]
	k := float64(percent) / 100
	for i := range c {
		c[i] = clamp(grey + (c[i]-grey)*k)
	}
	return c
}

func parseColor(s string) rgb {
	v, _ := strconv.ParseUint(s[1:], 16, 32)
	return rgb{float64(v >> 16 & 255), float64(v >> 8 & 255), float64(v & 255)}
}

// Test colours: top red, right green, bottom blue, left yellow; first LED white.
var testColors = [4]rgb{{255, 0, 0}, {0, 255, 0}, {0, 0, 255}, {255, 200, 0}}

// target returns the wanted colours before smoothing and brightness.
func target(c config, leds []led, frame []byte, test bool) []rgb {
	out := make([]rgb, len(leds))
	fixed := parseColor(c.Color)
	for i, l := range leds {
		switch {
		case test && i == 0:
			out[i] = rgb{255, 255, 255}
		case test:
			out[i] = testColors[l.side]
		case !c.Sides[l.side].On:
		case c.Mode == "color":
			out[i] = fixed
		default:
			out[i] = saturate(sample(frame, l), c.Saturation)
		}
	}
	return out
}

func toBytes(colors []rgb, percent int) []byte {
	out := make([]byte, 0, 3*len(colors))
	for _, c := range colors {
		for _, v := range c {
			out = append(out, byte(clamp(v*float64(percent)/100)+0.5))
		}
	}
	return out
}
