#!/usr/bin/env python3
"""Sounds for the installer: pebbles and slabs touching, in a small room.

Nothing here is a note. Each contact is a short, uneven push into a body with a
few dozen unrelated resonances, high ones dying first. Contacts bounce, grit
moves, and every sound is made several times over so no two presses match.
"""
import os, sys, wave
import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt
SR = 48000; out = sys.argv[1]; os.makedirs(out, exist_ok=True); rng = np.random.default_rng(11)
U = rng.uniform

def band(x, lo, hi): return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)
class Body:
    """One object. Its resonances stay the same between hits; how hard each one is excited doesn't."""
    def __init__(self, low, high, n, ring):
        self.f = np.sort(np.exp(U(np.log(low), np.log(high), n))); self.a = U(.3, 1, n) * (self.f / low) ** -.55
        self.d = ring * (self.f / low) ** -.75 * U(.6, 1.4, n)
    def hit(self, hard=1.0, soft=.0006, d=.35):
        n = int(SR * d); x = np.arange(n) / SR; k = max(3, int(SR * soft * U(.85, 1.2) / hard ** .4))
        push = np.sin(np.pi * np.arange(k) / k) ** 1.5 * (1 + .5 * rng.standard_normal(k))      # skin of the stone is rough
        y = np.zeros(n)
        for f, a, t in zip(self.f, self.a, self.d): y += a * U(.45, 1) * np.sin(2 * np.pi * f * U(.997, 1.003) * x + U(0, .6)) * np.exp(-x / t)
        y = fftconvolve(y, push)[:n]; y /= np.abs(y).max()
        g = band(rng.standard_normal(n), 1800, 9000) * np.exp(-x / U(.0015, .004)); y += .35 * g / np.abs(g).max()
        return y * hard
def grit(d, lo, hi, rate):
    """Lots of tiny grains catching as one surface drags over another. rate(t) is grains per second."""
    n = int(SR * d); y = np.zeros(n + 2000); t = 0
    while t < d:
        t += rng.exponential(1 / max(1, rate(t / d))); i = int(t * SR)
        if i < n: k = rng.integers(40, 400); y[i:i + k] += rng.pareto(2.2) * rng.standard_normal(k) * np.exp(-np.arange(k) / (k / 5))
    y = np.tanh(y[:n] / 3); return band(y, lo, hi)
def put(*parts):
    y = np.zeros(max(int(a * SR) + len(p) for a, p in parts))
    for a, p in parts: i = int(a * SR); y[i:i + len(p)] += p
    return y
n = int(SR * .22); room = rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * .035)); room = band(room, 250, 4500); room[:int(.004 * SR)] = 0; room /= np.sqrt((room ** 2).sum())
def save(name, peak, make, takes=4, wet=.16):
    for i in range(takes):
        y = make(); y = np.concatenate([y, np.zeros(int(.2 * SR))]); w = fftconvolve(y, room)[:len(y)]
        y = np.tanh(1.3 * (y / np.abs(y).max() + wet * w / np.abs(w).max())); y = sosfilt(butter(1, 11000, fs=SR, output="sos"), y)
        loud = np.nonzero(np.abs(y) > .001 * np.abs(y).max())[0][-1] + 1; y = y[:loud]; k = min(len(y), 480); y[-k:] *= np.linspace(1, 0, k)
        y *= peak * U(.88, 1) / np.abs(y).max()
        with wave.open(f"{out}/{name}-{i + 1}.wav", "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes((y * 32767).astype("<i2").tobytes())

chip, pebble, cobble, slab = Body(1900, 9000, 22, .006), Body(850, 8000, 30, .012), Body(330, 6000, 34, .022), Body(85, 3200, 40, .06)
pa, pb = Body(620, 7000, 28, .014), Body(980, 8500, 28, .011)
def settle(b, at, hard, gap):     # a stone put down doesn't land once
    r = []
    while hard > .04: r.append((at, b.hit(hard))); at += gap * U(.8, 1.2); hard *= U(.25, .45); gap *= .55
    return r
save("move", .15, lambda: chip.hit(.6), 6); save("key", .16, lambda: put((0, chip.hit(.7)), (U(.004, .009), pebble.hit(.25))), 6)
save("select", .36, lambda: put((0, pebble.hit(.9)), *settle(cobble, U(.010, .016), .7, .03)))
save("back", .28, lambda: put((0, cobble.hit(.6, .0012)), (.012, .25 * grit(.09, 900, 5000, lambda t: 900 * (1 - t)))))
def hold():
    d = 2.1; x = np.arange(int(SR * d)) / SR / d; g = grit(d, 260, 5200, lambda t: 260 + 2600 * t ** 1.5); low = grit(d, 60, 260, lambda t: 200 + 600 * t)
    return (g / np.abs(g).max() + 1.1 * low / np.abs(low).max()) * (.10 + .9 * x ** 1.7)
save("hold", .40, hold, 2)
save("start", .62, lambda: put((0, 1.3 * slab.hit(1, .0035, .7)), (.003, .5 * cobble.hit(1)), (.02, .4 * grit(.55, 500, 6000, lambda t: 2600 * (1 - t) ** 3 + 20)), *settle(pebble, .16, .22, .09)), 2)
save("done", .52, lambda: put((0, .25 * grit(.34, 300, 4200, lambda t: 1500 * t)), (.34, 1.2 * slab.hit(1, .003, .8)), *settle(cobble, .345, .6, .075)), 2, .24)
save("error", .42, lambda: put((0, slab.hit(.7, .005)), (U(.14, .16), slab.hit(.9, .005))), 2, .08)
save("blue", .42, lambda: pa.hit(1), 6); save("red", .42, lambda: pb.hit(1), 6); save("wall", .20, lambda: cobble.hit(.5, .0014), 4)
save("point", .42, lambda: put((0, cobble.hit(1, .001)), (.03, .4 * grit(.3, 500, 5000, lambda t: 1500 * (1 - t) ** 2)), *settle(pebble, .09, .35, .06)), 3)
save("win", .55, lambda: put((0, 1.1 * slab.hit(1, .003, .7)), *settle(cobble, .11, .8, .1), *settle(pebble, .2, .5, .08), (.05, .3 * grit(.6, 400, 6000, lambda t: 1800 * (1 - t) ** 2))), 2, .24)
