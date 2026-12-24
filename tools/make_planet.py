"""The planet below the Meridian: a cold ocean world of our own, made from noise on the sphere, so it has no seam.

python tools/make_planet.py   writes assets/textures/space/planet_color.jpg"""
import os
import numpy as np
from PIL import Image

W, H = 4096, 2048
rng = np.random.default_rng(1212)
table = rng.random(4096, dtype=np.float32)
perm = rng.permutation(4096).astype(np.int64)


def noise(p):
    i = np.floor(p).astype(np.int64); f = (p - i).astype(np.float32); f = f * f * (3 - 2 * f)
    at = lambda dx, dy, dz: table[perm[(perm[(perm[(i[..., 0] + dx) & 4095] + i[..., 1] + dy) & 4095] + i[..., 2] + dz) & 4095]]
    mix = lambda a, b, t: a + (b - a) * t
    x = [[mix(at(0, y, z), at(1, y, z), f[..., 0]) for y in (0, 1)] for z in (0, 1)]
    return mix(mix(x[0][0], x[0][1], f[..., 1]), mix(x[1][0], x[1][1], f[..., 1]), f[..., 2])


def fbm(p, octaves, ridged=False):
    s, a, t = 0.0, 0.5, 0.0
    for k in range(octaves):
        n = noise(p * 2.03 ** k + 17.3 * k)
        s = s + a * ((1 - abs(2 * n - 1)) if ridged else n); t += a; a *= 0.52
    return s / t


step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
out = np.zeros((H, W, 3), np.float32)
lon = (np.arange(W) + .5) / W * 2 * np.pi
for y0 in range(0, H, 128):
    lat = (np.arange(y0, y0 + 128) + .5) / H * np.pi
    lo, la = np.meshgrid(lon, lat)
    p = np.stack([np.sin(la) * np.sin(lo), np.cos(la), np.sin(la) * np.cos(lo)], -1).astype(np.float32)
    q = np.stack([fbm(p * 2.1 + o, 4) for o in (3.1, 41.7, 88.2)], -1) - 0.5
    land = fbm(p * 1.7 + q * 1.5 + 7, 8) + 0.06 * (fbm(p * 11, 4, True) - 0.5)
    shore = step(.575, .59, land); deep = step(.40, .575, land); high = step(.60, .70, land)
    sea = np.array([.012, .045, .10]) + deep[..., None] * np.array([.015, .085, .12])
    rock = np.array([.17, .15, .125]) + high[..., None] * np.array([.22, .23, .24]) + (fbm(p * 26, 4)[..., None] - .5) * .10
    ice = step(.93, .985, np.abs(p[..., 1]) + (land - .5) * .5)[..., None]
    col = sea * (1 - shore[..., None]) + rock * shore[..., None]
    col = col * (1 - ice) + np.array([.62, .70, .78]) * ice
    # cloud drawn out along the parallels and wound up by the same field that shapes the land
    w = np.stack([fbm(p * 3.0 + o, 5) for o in (60.0, 71.0, 83.0)], -1) - 0.5
    flow = p * np.array([2.2, 5.6, 2.2], np.float32) + w * 3.4
    cloud = fbm(flow, 8); wisps = fbm(p * np.array([7, 22, 7], np.float32) + w * 9, 6, True)
    cover = np.clip(step(.50, .70, cloud) * (.45 + .75 * wisps) + .35 * step(.62, .9, wisps) * step(.42, .55, cloud), 0, 1)[..., None]
    out[y0:y0 + 128] = col * (1 - cover * .92) + np.array([.80, .85, .90]) * cover * .92
out *= .6  # it lights the window, not the room
srgb = np.where(out <= .0031308, out * 12.92, 1.055 * np.clip(out, 0, 1) ** (1 / 2.4) - .055)
path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "textures", "space", "planet_color.jpg")
Image.fromarray((np.clip(srgb, 0, 1) * 255 + .5).astype(np.uint8)).save(path, quality=92)
