#!/usr/bin/env python3
"""Grow a slab of pietersite.

Real pietersite is tiger's eye that shattered and healed: shards of silky
fibre, each pointing its own way, so each one flashes at a different angle.
We do the same thing here. Outputs:

  albedo.png   colour of the stone with no flash
  fibre.png    R,G = fibre direction (cos 2a, sin 2a), B = strand brightness
  slab-*.png   finished renders lit from one angle (wallpaper, boot)
"""
import argparse, os
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--w", type=int, default=2560)
ap.add_argument("--h", type=int, default=1600)
ap.add_argument("--seed", type=int, default=9)
ap.add_argument("--seam", type=float, default=.52, help="where blue turns to red, 0 to 1 across")
ap.add_argument("--shards", type=int, default=58)
a = ap.parse_args()
PAD = 90                     # strands go wrong near the border, so grow extra and trim
W, H = a.w + 2 * PAD, a.h + 2 * PAD
rng = np.random.default_rng(a.seed)
os.makedirs(a.out, exist_ok=True)

def noise(scale, octaves=4):
    out = np.zeros((H, W), np.float32); amp = 1.0
    for _ in range(octaves):
        gh, gw = int(H / scale) + 4, int(W / scale) + 4
        g = rng.standard_normal((gh, gw)).astype(np.float32)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / scale + 1
        out += amp * nd.map_coordinates(g, [yy, xx], order=3, mode="reflect")
        scale = max(scale / 2, 1.5); amp *= 0.5
    return out / out.std()

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
# shards: warped voronoi, stretched along one diagonal seam
wx = xx + 95 * noise(420) + 14 * noise(60, 3); wy = yy + 95 * noise(420) + 14 * noise(60, 3)
n = a.shards
pts = np.c_[rng.uniform(-200, W + 200, n), rng.uniform(-200, H + 200, n)]
s = np.array([1.0, 1.55])
d, idx = cKDTree(pts * s).query(np.c_[wx.ravel(), wy.ravel()] * s, k=2, workers=-1)
edge = (d[:, 1] - d[:, 0]).reshape(H, W).astype(np.float32); cell = idx[:, 0].reshape(H, W)

# fibre direction: one slow storm across the slab, plus each shard's own tilt
storm = 0.55 * noise(700, 3)
tilt = rng.normal(0, .62, n).astype(np.float32)
ang = storm + tilt[cell] + 0.10 * noise(130, 2) + 0.6

# strands: smear noise along the fibres
grain = 0.65 * nd.gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), 1.0) * 3 + 0.55 * noise(9, 2)
c, sn = np.cos(ang), np.sin(ang)
acc = grain.copy()
for sign in (1, -1):
    px, py = xx.copy(), yy.copy()
    for i in range(34):
        ix = np.clip(px, 0, W - 1).astype(np.int32); iy = np.clip(py, 0, H - 1).astype(np.int32)
        px += sign * 2.4 * c[iy, ix]; py += sign * 2.4 * sn[iy, ix]
        acc += grain[np.clip(py, 0, H - 1).astype(np.int32), np.clip(px, 0, W - 1).astype(np.int32)]
strand = acc / acc.std()
strand = np.clip(0.5 + 0.2 * strand, 0, 1)

# colour: blue where the iron never rusted, red where it did
seam = (xx / W - a.seam) * 1.5 + (yy / H - 0.5) * -0.55
lean = seam + 0.35 * noise(520, 3) + rng.normal(0, .42, n)[cell]
band = nd.gaussian_filter(strand, 3) - 0.5
red = 1 / (1 + np.exp(-(lean + 0.9 * band) * 7))
def C(h): return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], np.float32) / 255
def ramp(t, stops):
    t = np.clip(t, 0, 1); xs = np.linspace(0, 1, len(stops)); st = np.array([C(q) for q in stops])
    return np.stack([np.interp(t, xs, st[:, k]) for k in range(3)], -1).astype(np.float32)
v = np.clip(strand * 0.85 + 0.12 * noise(240, 2) + 0.05, 0, 1)
blue = ramp(v, ["03050c", "08142f", "0d2a60", "2252a0", "86b0dc"])
rust = ramp(v, ["0d0403", "3f0c07", "981f0e", "dc401d", "f5aa78"])
col = blue * (1 - red[..., None]) + rust * red[..., None]
# healed cracks: dark, with a thin line of quartz in a few of them
crack = np.exp(-(edge / 7.0) ** 2); quartz = np.exp(-((edge - 1) / 1.6) ** 2) * np.clip(noise(300, 2) - .7, 0, 1)
col *= (1 - 0.8 * crack)[..., None]; col += (quartz * .5)[..., None] * C("e8d9c8")

def save(name, arr): Image.fromarray((np.clip(arr[PAD:-PAD, PAD:-PAD], 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(a.out, name))
def light(theta, lo=.28, hi=1.75):
    f = np.abs(np.cos(ang - theta)) ** 5
    f = nd.gaussian_filter(f, 2)
    lit = col * (lo + hi * f * (.45 + .9 * strand))[..., None]
    return lit / (1 + .18 * lit)
save("albedo.png", col)
save("fibre.png", np.stack([.5 + .5 * np.cos(2 * ang), .5 + .5 * np.sin(2 * ang), strand], -1))
save("slab.png", light(.55)); save("slab-calm.png", light(.55, .13, .62))
