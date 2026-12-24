#!/usr/bin/env python3
"""Sounds for the installer. All of them are stone being struck: a few ringing
modes with the uneven spacing a stone bar has, plus a click of noise on top."""
import os, sys, wave
import numpy as np
SR = 48000; out = sys.argv[1]; os.makedirs(out, exist_ok=True); rng = np.random.default_rng(3)
MODES = [(1, 1, 1), (2.76, .45, .55), (5.40, .22, .3), (8.93, .1, .18)]

def t(d): return np.arange(int(SR * d)) / SR
def noise(d, lo, hi):
    n = int(SR * d); f = np.fft.rfft(rng.standard_normal(n)); q = np.fft.rfftfreq(n, 1 / SR)
    f *= np.exp(-((np.log(np.maximum(q, 1)) - np.log((lo * hi) ** .5)) / (np.log(hi / lo) / 2)) ** 2); x = np.fft.irfft(f, n); return x / np.abs(x).max()
def strike(hz, ring, d=None, click=.35, bright=1.0):
    x = t(d or ring * 5); y = sum(a * (bright if i else 1) * np.sin(2 * np.pi * hz * r * x) * np.exp(-x / (ring * k)) for i, (r, a, k) in enumerate(MODES) if hz * r < 15000)
    c = noise(.03, 1500, 7000) * np.exp(-t(.03) / .004); y[:len(c)] += click * c[:len(y)]
    return y * np.minimum(1, x / .0008)
def mix(*parts):
    n = max(int(at * SR) + len(p) for at, p in parts); y = np.zeros(n)
    for at, p in parts: i = int(at * SR); y[i:i + len(p)] += p
    return y
def save(name, y, peak):
    y = y / np.abs(y).max() * peak; k = min(len(y), int(.01 * SR)); y[-k:] *= np.linspace(1, 0, k)
    with wave.open(f"{out}/{name}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype("<i2").tobytes())

D, A, FS, D2, A2 = 293.66, 440.0, 739.99, 587.33, 880.0
save("move", strike(1175, .012, .07, .5), .16)
save("key", strike(1480, .009, .05, .6), .14)
save("select", mix((0, strike(D2, .07, .35)), (.045, .6 * strike(A2, .08, .35, .1))), .34)
save("back", mix((0, strike(A, .06, .3)), (.05, .7 * strike(D, .07, .35, .1))), .30)
# held down: grinding that climbs until it lets go. Quiet to loud over 2 seconds.
x = t(2.2); g = noise(2.2, 90, 700) * (.65 + .35 * np.sin(2 * np.pi * (9 * x + 3 * x ** 2))); rise = np.sin(2 * np.pi * (70 * x + 22 * x ** 2))
save("hold", (g * .7 + rise * .5) * (.12 + .88 * (x / 2.2) ** 1.6), .42)
save("start", mix((0, 1.2 * strike(73.4, .35, 1.8, 1.2)), (0, .5 * noise(.5, 200, 3000) * np.exp(-t(.5) / .07)), (.02, .5 * strike(D, .3, 1.5))), .6)
save("done", mix((0, strike(D, .55, 3, .2, .7)), (.13, strike(FS / 2, .55, 3, .15, .7)), (.26, strike(A, .55, 3, .15, .7)), (.42, 1.1 * strike(D2, .8, 3.6, .15, .7)), (.42, .5 * strike(D / 2, .9, 3.6, .1, .4))), .5)
save("error", mix((0, strike(116, .09, .5, .4, .4)), (.17, strike(98, .12, .7, .4, .4))), .45)
save("blue", strike(330, .05, .25, .5), .4); save("red", strike(495, .05, .25, .5), .4); save("wall", strike(220, .02, .1, .3), .2)
save("point", mix((0, strike(A, .1, .5)), (.09, strike(D, .14, .7))), .36)
save("win", mix((0, strike(D2, .15, .8)), (.1, strike(FS, .15, .8)), (.2, strike(A2, .3, 1.6))), .42)
