#!/usr/bin/env python3
"""usage: make.py river|slate|kiln [NAME ...]    writes ./DIRECTION/*.wav      (needs numpy, scipy, gcc)"""
import sys, os, wave
from stone import *
from scipy.signal import fftconvolve
which = sys.argv[1]; only = sys.argv[2:]; here = os.path.dirname(os.path.abspath(__file__)); out = f"{here}/{which}"; os.makedirs(out, exist_ok=True)
# The things on the table. Half sizes in metres.
SET = dict(
    river=dict(slab=lambda: Stone(.15, .11, .011, "limestone", 5, .02, 1), foot=(5e4, 60), room=dict(seed=3, wet=.8),
        small=[lambda i=i: Stone(.031 + .002 * i, .024, .0042 + .0004 * i, "basalt", 2.5, .07, 20 + i, N=8) for i in range(3)],
        flat=[lambda i=i: Stone(.052 + .003 * i, .040, .0070 + .0005 * i, "granite", 2.5, .06, 30 + i) for i in range(3)],
        blue=lambda: Stone(.086, .060, .0066, "basalt", 2.6, .05, 41), red=lambda: Stone(.058, .045, .0060, "jasper", 2.4, .06, 42),
        big=lambda: Stone(.125, .095, .017, "granite", 2.8, .05, 43), R=.010, press=2., dead=14, thump=3.2),
    slate=dict(slab=lambda: Stone(.21, .15, .0095, "slate", 7, .012, 2), foot=(4e4, 38), room=dict(seed=8, wet=1.0),
        small=[lambda i=i: Stone(.034 + .002 * i, .027, .0030 + .0003 * i, "slate", 5, .03, 50 + i, N=8) for i in range(3)],
        flat=[lambda i=i: Stone(.066 + .004 * i, .047, .0045 + .0004 * i, "slate", 5, .03, 60 + i) for i in range(3)],
        blue=lambda: Stone(.100, .066, .0052, "slate", 5, .03, 71), red=lambda: Stone(.064, .048, .0046, "jasper", 4.5, .03, 72),
        big=lambda: Stone(.18, .13, .013, "slate", 7, .02, 73), R=.006, press=3., dead=26, thump=6, even=.45),
    kiln=dict(slab=lambda: Stone(.13, .13, .012, "soapstone", 6, .015, 3), foot=(5e4, 80), room=dict(seed=5, wet=.8),
        small=[lambda i=i: Stone(.026 + .002 * i, .024, .0030 + .0003 * i, "stoneware", 4, .03, 80 + i, N=8) for i in range(3)],
        flat=[lambda i=i: Stone(.050 + .003 * i, .048, .0040 + .0003 * i, "stoneware", 4, .03, 85 + i) for i in range(3)],
        blue=lambda: Bowl(.056, .058, .0062, "stoneware", seed=91), red=lambda: Bowl(.040, .036, .0050, "porcelain", seed=92),
        big=lambda: Bowl(.088, .075, .0120, "stoneware", seed=93), R=.007, press=2., dead=16, thump=2.0))[which]
made = {}; GR = {}
def get(k, i=None):
    if (k, i) not in made: made[k, i] = SET[k]() if i is None else SET[k][i % len(SET[k])]()
    return made[k, i]
ROOM = room(**SET["room"]); BENCH = Bench(seed=len(which), lo=dict(river=95, slate=70, kiln=85)[which], q=5); BENCH.A *= SET["thump"]
def heavy(i): b = Bench(seed=9 + i, lo=48, hi=700, n=18, mass=7, q=6); b.A *= SET["thump"] * .4; return b
def table(sc, scale=1.0, bench=None):
    """The slab on felt feet on the bench. It is already at rest, so it carries no gravity of its own."""
    s = get("slab"); a = sc.add(s, back=.35); s.grav = 0 * s.grav; b = sc.add(bench or BENCH, (0, 0, -.05)); k, c = SET["foot"]
    for x, y in ((-.7, -.62), (.72, -.6), (-.66, .64), (.6, .68)): f = s.face(x, y, -1); sc.pad(a, f, k * scale, c * scale, b, f)
    for x, y in ((-.8, .1), (-.4, -.35), (-.35, .4), (.05, -.75), (.08, .05), (.1, .8), (.45, -.3), (.42, .38), (.85, .05)): f = s.face(x, y, -1); sc.pad(a, f, 0, SET["dead"], b, f)   # it lies on wood, so it can't ring freely
    return a
def under(b, ang, r):
    """A spot on the underside, where the thing would touch the table."""
    if isinstance(b, Bowl): return b.pt(.24, ang, -.5) if b.X(np.array(.24), np.array(-.5), np.array(0.))[2] < b.X(np.array(.24), np.array(.5), np.array(0.))[2] else b.pt(.24, ang, .5)
    return b.face(r * np.cos(ang), r * np.sin(ang), -1)
def put(sc, tab, b, rng, at, speed, tilt, hold=1.0, n=5, rough=6e-5, R=None, release=.05, press=None, r=.55, wait=0., loss=1.2, soft=.5):
    """A hand sets b down: one edge lands, the rest follows, the fingers damp it and then let go."""
    s = sc.b[tab]; h = .012; a0 = rng.uniform(0, 6.28); ti = rng.uniform(0, 6.28); P = [under(b, a0 + 2 * np.pi * j / n + rng.normal(0, .16), r * rng.uniform(.85, 1.1)) for j in range(n)]
    g = np.array([p[0] * np.cos(ti) + p[1] * np.sin(ti) for p in P]) * tilt * SET.get("even", 1.) + rng.uniform(0, rough, n); g -= g.min(); zz = min(p[2] for p in P); i = sc.add(b, (at[0], at[1], s.ax[2] - zz), (0, 0, -speed), (rng.normal(0, .25) * speed * 6, rng.normal(0, .25) * speed * 6))
    for p, gg in zip(P, g): sc.touch(i, p, tab, s.face((at[0] + p[0]) / s.ax[0], (at[1] + p[1]) / s.ax[1]), gg + wait, (R or SET["R"]) * rng.uniform(.4, 1.5), loss, soft=soft)
    top = [b.pt(.97, x, .5) for x in (.4, 2.4, 4.6)] if isinstance(b, Bowl) else [b.face(.72 * np.cos(x), .72 * np.sin(x), 1) for x in rng.uniform(0, .6) + np.array([.3, 2.2, 4.4])]
    for p in top:
        for d in ((0, 0, 1), (1, 0, 0), (0, 1, 0)): sc.pad(i, p, 60 * hold, 12 * hold * b.mass ** .5 * rng.uniform(.6, 1.4), until=release, dirn=d)
    x = np.arange(int(1.4 * SR)) / SR; f = (press if press is not None else SET["press"]) * rng.uniform(.7, 1.3) * np.exp(-x / max(release, .01) / .8); sc.push(i, top[0] * .4 + top[1] * .35 + top[2] * .25 if not isinstance(b, Bowl) else top[0], -f); return i
def tap(sc, tab, b, rng, at, speed, hold=1.0, R=None, edge=.8, loss=.8, soft=.5):
    """b is kept in the hand and one edge of it knocks the table once."""
    s = sc.b[tab]; a = rng.uniform(0, 6.28); p = under(b, a, edge); i = sc.add(b, (at[0], at[1], s.ax[2] - p[2]), (0, 0, -speed)); sc.touch(i, p, tab, s.face((at[0] + p[0]) / s.ax[0], (at[1] + p[1]) / s.ax[1]), 0, (R or SET["R"]) * rng.uniform(.6, 1.4), loss, soft=soft)
    for x in rng.uniform(0, 6) + np.array([0, 1.9, 3.4]):
        q = b.pt(.9, x, .5) if isinstance(b, Bowl) else b.face(.6 * np.cos(x), .6 * np.sin(x), 1)
        for d in ((0, 0, 1), (1, 0, 0), (0, 1, 0)): sc.pad(i, q, 300 * hold, 6 * hold * b.mass ** .5 * rng.uniform(.6, 1.5), dirn=d)
    up = np.zeros(int(1.2 * SR)); up[int(.003 * SR):] = b.mass * 13; sc.push(i, p, up); return i   # and the hand lifts away
def paddle(sc, tab, b, rng, at, speed):
    """The stone lies on fingertips just above the table and a pebble hits it. It is the stone you hear, not the table."""
    s = sc.b[tab]; z = s.ax[2] + b.ax[2] + .004; g = b.grav; i = sc.add(b, (at[0], at[1], z)); b.grav = 0 * g; a = rng.uniform(0, 6.28)
    for x in a + np.array([0, 2.0, 4.1]):
        p = b.face(.55 * np.cos(x), .55 * np.sin(x), -1); q = s.face((p[0] + at[0]) / s.ax[0], (p[1] + at[1]) / s.ax[1])
        for d in ((0, 0, 1), (1, 0, 0), (0, 1, 0)): sc.pad(i, p, 4e3, 7 * rng.uniform(.6, 1.5), tab, q, dirn=d)
    peb = get("flat", int(rng.integers(3))); x = rng.uniform(0, 6.28); rr = rng.uniform(.15, .75); p = b.face(rr * np.cos(x), rr * np.sin(x), 1); e = under(peb, rng.uniform(0, 6.28), rng.uniform(.2, .7)); j = sc.add(peb, (at[0] + p[0] - e[0], at[1] + p[1] - e[1], z + p[2] - e[2]), (0, 0, -speed)); sc.touch(j, e, i, p, 0, SET["R"] * rng.uniform(.5, 1.2), .6, soft=.10 if b is get("blue") else .24)
    up = np.zeros(int(1.2 * SR)); up[int(.002 * SR):] = peb.mass * 14; sc.push(j, e, up); return i
def cup(sc, tab, b, rng, at, speed):
    """A cup stands on the table with a finger or two on it, and a pebble knocks its side."""
    s = sc.b[tab]; ph = rng.uniform(0, 6.28); foot = [under(b, a, 1) for a in rng.uniform(0, 1) + np.array([0, 2.1, 4.2])]; g = b.grav; b.grav = 0 * g; i = sc.add(b, (at[0], at[1], s.ax[2] - foot[0][2]))
    for p in foot:
        q = s.face((p[0] + at[0]) / s.ax[0], (p[1] + at[1]) / s.ax[1])
        for d in ((0, 0, 1), (1, 0, 0), (0, 1, 0)): sc.pad(i, p, 2e4, 14, tab, q, dirn=d)
    for a in ph + rng.uniform(1.2, 5, 2):
        for d in ((1, 0, 0), (0, 1, 0)): sc.pad(i, b.pt(rng.uniform(.6, .95), a, .5), 500, rng.uniform(1.0, 3.5), dirn=d)
    w = b.pt(rng.uniform(.55, .97), ph, .5); n = np.array([np.cos(ph), np.sin(ph), 0]); peb = get("flat", int(rng.integers(3))); e = under(peb, ph, .85); j = sc.add(peb, np.array([at[0], at[1], s.ax[2] - foot[0][2]]) + w - e, -n * speed); sc.touch(j, e, i, w, 0, SET["R"] * rng.uniform(.5, 1.3), .6, dirn=n, soft=.18 if b is get("blue") else .5)
    return i
def mix(*parts):
    y = np.zeros(max(int(t * SR) + len(p) for t, p in parts))
    for t, p in parts: i = int(t * SR); y[i:i + len(p)] += p
    return y
report = []
def save(name, i, peak, y, floor=-58, wet=True):
    if wet: y = fftconvolve(y, ROOM)
    y = sosfilt(butter(1, 28, "high", fs=SR, output="sos"), y); a = np.abs(y); on = np.nonzero(a > a.max() * .012)[0][0]; y = y[max(0, on - 24):]; e = np.sqrt(np.convolve(y ** 2, np.ones(480) / 480, "same")); end = np.nonzero(e > e.max() * 10 ** (floor / 20))[0][-1] + 960; y = y[:end].copy(); n = min(len(y), 1440); y[-n:] *= np.linspace(1, 0, n) ** 1.5; m = min(12, len(y)); y[:m] *= np.linspace(0, 1, m)
    y *= peak / np.abs(y).max(); d = np.random.default_rng(i).triangular(-1, 0, 1, len(y)); z = np.clip(np.round(y * 32767 + d), -32768, 32767).astype("<i2")
    with wave.open(f"{out}/{name}-{i + 1}.wav", "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes(z.tobytes())
def sound(name, count, peak, fn, vary=0., **k):
    if only and name not in only: return
    for i in range(count):
        rng = np.random.default_rng([sum(map(ord, name)), i, len(which)]); save(name, i, peak * 10 ** (rng.uniform(-vary, vary / 3) / 20), fn(i, rng), **k)
spot = lambda r, s=.5: (r.uniform(-s, s) * get("slab").ax[0], r.uniform(-s, s) * get("slab").ax[1])
def one(kind, **k):
    def f(i, r):
        sc = Scene(); t = table(sc); b = get(*kind(i)) if callable(kind) else get(*kind); GR.setdefault(id(b), b.grav); g = dict(k); g = {a: (v(r) if callable(v) and a != "go" else v) for a, v in g.items()}; secs = g.pop("secs", .5); go = g.pop("go", put); go(sc, t, b, r, spot(r), **g); y = sc.run(secs); b.grav = GR.setdefault(id(b), b.grav); return y
    return f
U = lambda a, b: (lambda r: r.uniform(a, b))
sound("move", 6, .15, one(lambda i: ("small", i), go=tap, speed=U(.035, .06), hold=1.6, secs=.25), vary=2.5)
sound("key", 6, .15, one(lambda i: ("small", i + 1), speed=U(.05, .09), tilt=U(.002, .006), hold=2.2, n=4, release=9, secs=.3), vary=3)
sound("select", 4, .40, one(lambda i: ("flat", i), speed=U(.10, .15), tilt=U(.004, .009), hold=2.2, release=.11, secs=.6), vary=1)
sound("back", 4, .30, one(lambda i: ("flat", i + 1), speed=U(.05, .07), tilt=U(.008, .014), hold=3.2, release=9, soft=.12, secs=.5), vary=1)
HIT = dict(go=cup, speed=U(.35, .6)) if which == "kiln" else dict(go=paddle, speed=U(.35, .6))
sound("blue", 6, .45, one(("blue", None), secs=.6, **HIT), vary=1.5)
sound("red", 6, .45, one(("red", None), secs=.6, **HIT), vary=1.5)
sound("wall", 4, .25, one(lambda i: ("flat", i), go=tap, speed=U(.05, .08), hold=4.5, soft=.07, edge=U(.15, .85), secs=.4), vary=1.5)
sound("error", 2, .50, lambda i, r: mix((0, one(("flat", 2), go=tap, speed=.16, hold=6., soft=.10, secs=.4)(i, r)), (r.uniform(.135, .16), .8 * one(("flat", 2), go=tap, speed=.13, hold=6., soft=.10, secs=.5)(i, r))))
def drop(i, r):
    """Let go a few centimetres up. The bounces and the settling are gravity."""
    return one(("red" if i % 2 else "blue", None), speed=U(.42, .5), tilt=U(.05, .09), hold=.0, press=0., release=.001, secs=1.1)(i, r)
sound("point", 3, .55, drop)
def slide(r, b, n, speed, load, at=.01):
    """b rubbed over the slab. The two rough faces decide the sound; speed and load are the hand's."""
    F = rub(r, n / SR, np.maximum(speed, .004), load, body=.004, fine=8e-5, patches=4); sc = Scene(); tb = table(sc); s = get("slab"); z = min(under(b, a, .5)[2] for a in (0, 2, 4)); g = b.grav; b.grav = 0 * g; k = sc.add(b, (at, 0, s.ax[2] - z))
    for j, f in enumerate(F):
        a = 1.57 * j + r.uniform(0, .8); p = under(b, a, .55); q = s.face(np.clip((p[0] + at) / s.ax[0], -.9, .9), np.clip(p[1] / s.ax[1], -.9, .9)); d = np.array([np.cos(a), np.sin(a), .8]); sc.push(k, p, f, tb, q, dirn=d / np.linalg.norm(d))
    for a in (.3, 2.2, 4.4):
        q = b.pt(.95, a, .5) if isinstance(b, Bowl) else b.face(.7 * np.cos(a), .7 * np.sin(a), 1)
        for d in ((0, 0, 1), (1, 0, 0), (0, 1, 0)): sc.pad(k, q, 900, 9, dirn=d)
    y = sc.run(n / SR + .1); b.grav = g; return y
def lid(i, r):
    """A heavy lid is set down, pushed home with a short scrape, and stops against its edge."""
    b = get("big"); sc = Scene(); t = table(sc, 1.5, heavy(i)); put(sc, t, b, r, (.004, .003), .36, r.uniform(.028, .04), hold=.8, press=20, release=.10, r=.7, R=.006); y = sc.run(1.2); y /= np.abs(y).max(); gg = b.grav
    n = int(r.uniform(.27, .32) * SR); x = np.arange(n) / n; v = .30 * np.sin(np.pi * x ** .75) ** .8; rubs = slide(r, b, n, v, np.clip(x / .1, 0, 1) * np.clip((1 - x) / .06, 0, 1) * (1 - .3 * x), .004); rubs *= .20 / np.abs(rubs).max()
    sc = Scene(); t = table(sc, 1.5, heavy(i)); tap(sc, t, b, r, (.004, .003), .10, hold=3., soft=.2); stop = sc.run(.6); stop *= .42 / np.abs(stop).max(); t0 = r.uniform(.15, .18); return mix((0, y), (t0, rubs), (t0 + n / SR - .012, stop))
sound("start", 2, .75, lid)
def cairn(n, gaps, speeds):
    """Stones stacked one on another by hand, each a little lighter than the last."""
    def f(i, r):
        parts = []; t0 = 0.
        for j in range(n):
            b = [("big", None), ("blue", None), ("red", None), ("small", 1)][j + (4 - n if n < 4 else 0)]; parts.append((t0, one(b, speed=speeds[j] * r.uniform(.9, 1.1), tilt=U(.006, .014), hold=1.8, release=.12, secs=1.0)(i, r) * 1.0)); t0 += gaps[min(j, len(gaps) - 1)] * r.uniform(.92, 1.08)
        return mix(*parts)
    return f
sound("done", 2, .65, cairn(3, (.30, .22), (.13, .15, .10)))
sound("win", 2, .75, cairn(4, (.27, .21, .16), (.20, .19, .18, .14)))
def grind(i, r):
    """A flat stone rubbed in circles on the slab by a hand that leans in harder and harder."""
    n = int(2.1 * SR); x = np.arange(n) / n; wob = lambda f, a: a * sosfilt(butter(2, f, fs=SR, output="sos"), r.normal(size=n + SR))[SR:] * np.sqrt(SR / f / 2); turn = np.cumsum(1.55 + 1.25 * x + wob(1.5, .10)) / SR
    speed = (.17 + .22 * x ** 1.1) * (1 + .27 * np.sin(2 * np.pi * turn + i) + .10 * np.sin(4 * np.pi * turn + 1)) * (1 + wob(9, .035)); load = (.24 + .76 * x ** 1.4) * (1 + .14 * np.sin(2 * np.pi * turn + 1.9)) * (1 + wob(7, .05)); load *= np.clip(x / .012, 0, 1) * np.clip((1 - x) / .025, 0, 1)
    return slide(r, get("flat", i), n, speed, load)
sound("hold", 2, .50, grind, floor=-70)
# the preview, played the way someone would use the installer
import subprocess
seq = [("move-1", .30), ("move-2", .22), ("move-3", .55), ("key-1", .19), ("key-4", .60), ("select-1", .75), ("back-1", .70), ("hold-1", 2.30), ("start-1", 1.5), ("done-1", 1.6), ("error-1", 1.0), ("blue-1", .52), ("red-1", .50), ("blue-2", .27), ("wall-1", .30), ("red-2", .75), ("point-1", 1.5), ("win-1", 2.0)]
t = .15; parts = []
for n, gap in seq:
    with wave.open(f"{out}/{n}.wav") as f: parts.append((t, np.frombuffer(f.readframes(f.getnframes()), "<i2") / 32768))
    t += gap
y = mix(*parts, (t, np.zeros(10))); assert np.abs(y).max() < 1; subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", "-b:a", "256k", f"{here}/{which}-preview.mp3"], input=(y * 32767).astype("<i2").tobytes(), check=True)
