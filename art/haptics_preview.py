#!/usr/bin/env python3
"""Hear the rumble patterns. Models the two motors in a gamepad: a heavy, slow
one and a light, fast one, both of which take a moment to spin up and down."""
import json, sys, wave
import numpy as np
SR = 48000; bank = json.load(open(sys.argv[1])); names = sys.argv[3:]
def motor(level, top, up, down):
    v = np.zeros(len(level)); s = 0.0
    for i, l in enumerate(level): s += (l - s) / (SR * (up if l > s else down)); v[i] = s
    ph = 2 * np.pi * np.cumsum(top * (.45 + .55 * v)) / SR
    return v ** 1.5 * (np.sin(ph) + .35 * np.sin(2 * ph) + .15 * np.sin(3 * ph))
out = []
for n in names:
    steps = bank[n] + [[0, 0, 420]]
    h, l = (np.concatenate([np.full(int(SR * s[2] / 1000), float(s[k])) for s in steps]) for k in (0, 1))
    out.append(.75 * motor(h, 62, .030, .045) + .42 * motor(l, 175, .012, .022))
y = np.concatenate(out); y /= max(1, np.abs(y).max() / .9)
with wave.open(sys.argv[2], "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype("<i2").tobytes())
