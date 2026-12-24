#!/usr/bin/env python3
"""Cut the installer's sounds out of real recordings of rocks.

usage: sounds.py RECORDINGS_DIR OUT_DIR      (needs ffmpeg; missing recordings are downloaded)

The recordings are from the Sunset Editorial and USC film sound libraries,
which their owners put in the public domain (CC0) on archive.org. The only
tricks are cutting, fading, filtering and speed: a big rock played faster is a
small rock. The finished files are kept in the repo, so a build doesn't need this.
"""
import os, subprocess, sys, urllib.parse, wave
import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt
SR = 48000; src, out = sys.argv[1:3]; os.makedirs(src, exist_ok=True); os.makedirs(out, exist_ok=True); rng = np.random.default_rng(5)
FILES = {
    "heavy": ("SSE_Library_ROCKS", "CRASH & DEBRIS/ROCKCrsh_Heavy stone falling onto stone_CS_USC.wav"),
    "wall": ("Red_Library_Foley_Props_4", "R26-22-Hitting Objects on Stone Wall with Breakage.wav"),
    "rocks": ("SSE_Library_NATURAL_DISASTER", "NATDAval_Rocks falling_CS_USC.wav"),
}
def load(k):
    p = f"{src}/{k}.wav"
    if not os.path.exists(p): subprocess.run(["curl", "-fsSL", "-o", p, f"https://archive.org/download/{FILES[k][0]}/" + urllib.parse.quote(FILES[k][1])], check=True)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return sosfiltfilt(butter(2, 45, "high", fs=SR, output="sos"), np.frombuffer(raw, "<i2") / 32768)
tape = {k: load(k) for k in FILES}
def onsets(y, apart, drop):
    """Where each hit starts, to the millisecond."""
    h = 48; e = np.sqrt(np.convolve(y ** 2, np.ones(240) / 240, "same")[::h]); big = e > e.max() * drop; r = []
    for i in np.nonzero(big)[0]:
        if not r or (i - r[-1]) * h / SR > apart:
            j = i
            while j > 0 and e[j] > e[i] * .12 and i - j < 40: j -= 1
            r.append(j)
        # stay inside the same hit until it has been quiet for a while
        elif (i - r[-1]) * h / SR <= apart: pass
    return [i * h / SR for i in r]
drops = onsets(tape["heavy"], 1.4, .25)
hits = [t for t in onsets(tape["wall"], 2.0, .22) if t > 2]      # before that it is someone announcing the take
print("drops", np.round(drops, 2), "hits", np.round(hits, 2))
def cut(k, at, length, speed=1.0, lead=.002):
    """length is how long it lasts once sped up."""
    y = tape[k]; n = int(length * SR); pos = (at - lead * speed) * SR + np.arange(n) * speed
    if speed > 1: y = sosfiltfilt(butter(4, min(.95, .9 / speed), output="sos"), y[max(0, int(pos[0]) - 4800):int(pos[-1]) + 4800]); pos -= max(0, int((at - lead * speed) * SR) - 4800)
    z = np.interp(pos, np.arange(len(y)), y); x = np.arange(n) / n; z *= np.minimum(1, np.arange(n) / 48) * np.where(x > .35, .5 + .5 * np.cos(np.pi * (x - .35) / .65), 1)
    return z / np.abs(z).max()
def low(y, f): return sosfilt(butter(2, f, "low", fs=SR, output="sos"), y)
def put(*parts):
    y = np.zeros(max(int(a * SR) + len(p) for a, p in parts))
    for a, p in parts: i = int(a * SR); y[i:i + len(p)] += p
    return y
def save(name, peak, takes):
    for i, y in enumerate(takes):
        y = np.tanh(1.25 * y / np.abs(y).max()); y *= peak / np.abs(y).max()
        with wave.open(f"{out}/{name}-{i + 1}.wav", "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes((y * 32767).astype("<i2").tobytes())
H = lambda i: hits[i % len(hits)]; D = lambda i: drops[i % len(drops)]; w = lambda a, b: rng.uniform(a, b)
save("move", .17, [low(cut("wall", H(i), .06, w(2.5, 2.9)), 5200) for i in range(6)])
save("key", .15, [low(cut("wall", H(i + 5), .05, w(3.0, 3.5)), 6000) for i in range(6)])
save("select", .42, [put((0, .8 * cut("heavy", D(i), .26, w(2.1, 2.4))), (0, .6 * cut("wall", H(i + 2), .14, w(1.7, 1.9)))) for i in range(4)])
save("back", .30, [low(cut("heavy", D(i + 1), .2, w(2.7, 3.0)), 2600) for i in range(4)])
def hold(at):
    y = cut("rocks", at, 2.15, .72); x = np.arange(len(y)) / len(y); y = tape["rocks"][int(at * SR):][:int(2.15 * SR * .72) + 9]
    y = np.interp(np.arange(len(x)) * .72, np.arange(len(y)), y); y = .55 * low(y, 1500) + low(y, 260) * 1.6
    return y / np.abs(y).max() * (.06 + .94 * x ** 1.8) * np.minimum(1, (1 - x) * 60)
save("hold", .55, [hold(27.0), hold(30.5)])
save("start", .80, [cut("heavy", drops[0], 1.7, .86)])
save("done", .70, [cut("heavy", drops[-1] - .52, 2.0, .95, 0)])          # this one slides, then lands
save("error", .50, [put((0, .7 * low(cut("heavy", D(1), .3, 1.5), 700)), (.17, low(cut("heavy", D(2), .4, 1.4), 700)))])
save("blue", .46, [cut("wall", H(i), .16, w(1.25, 1.35)) for i in range(6)])
save("red", .46, [cut("wall", H(i + 6), .14, w(1.7, 1.85)) for i in range(6)])
save("wall", .26, [low(cut("heavy", D(i), .14, w(3.2, 3.6)), 2400) for i in range(4)])
save("point", .60, [cut("heavy", D(i + 1), .7, w(1.35, 1.5)) for i in range(3)])
save("win", .80, [put((0, cut("heavy", drops[0], 1.6, 1.0)), (.24, .7 * cut("heavy", D(1), 1.1, 1.3)), (.42, .5 * cut("heavy", D(3), .9, 1.7)))])
