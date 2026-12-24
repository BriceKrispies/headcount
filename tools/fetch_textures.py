#!/usr/bin/env python3
"""Fetch, verify and process every texture set, font and space image HEADCOUNT uses.

Run from the repository root, with the asset venv (numpy, Pillow and fontTools; the venv is built with
--system-site-packages so numpy and Pillow come from the system Python):

    tmp/venv-assets/Scripts/python.exe -I tools/fetch_textures.py            # everything
    tmp/venv-assets/Scripts/python.exe -I tools/fetch_textures.py --only bark # one set
    tmp/venv-assets/Scripts/python.exe -I tools/fetch_textures.py --sheet    # contact sheet only

Sources (official only): Poly Haven (CC0, https://polyhaven.com, API https://api.polyhaven.com) and
ambientCG (CC0 1.0, https://ambientcg.com, API https://ambientcg.com/api/v2/full_json). Fonts come from the
google/fonts GitHub repository (SIL OFL 1.1). The planet base is NASA Visible Earth, Blue Marble (August 2004).

Downloads go to downloads/textures/<source>_<id>/ (git-ignored), one folder per source. Every download is
checked against the publisher's own md5 (Poly Haven API) or size (ambientCG API) and its sha256 is recorded in
assets/provenance.json. Archives are untrusted: only image entries are read from them, by basename, and nothing
is executed. Procedural sets (rubber floor, painted metal, knit, foam, skin, flat) and the space images are
authored here with numpy; their provenance carries creator "HEADCOUNT project" and no download hash.

Colour maps are multiplied by a material tint at runtime (assets/data/materials.json), so each colour map is
normalised: most hue removed (a little natural variation kept) and mean linear luminance set to the target.
Natural-hue sets keep their colour and are only scaled to a mean luminance.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DL = os.path.join(ROOT, "downloads", "textures")
TEX = os.path.join(ROOT, "assets", "textures")
SPACE = os.path.join(TEX, "space")
FONTS = os.path.join(ROOT, "assets", "fonts")
LIC = os.path.join(ROOT, "assets", "licenses")
PROV = os.path.join(ROOT, "assets", "provenance.json")
MATS = os.path.join(ROOT, "assets", "data", "materials.json")
SHEET = os.path.join(ROOT, "evidence", "previews", "textures.png")
UA = "asset-fetch/1.0"
DATE = "2026-12-23"
N = 1024
LUMA = np.array([0.2126, 0.7152, 0.0722])
CC0 = "CC0 1.0 Universal"
CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
OFL = "SIL Open Font License 1.1"
OFL_URL = "https://openfontlicense.org/"
BLUE_MARBLE = ("https://assets.science.nasa.gov/dynamicimage/assets/science/esd/eo/images/bmng/"
               "bmng-topography-bathymetry/august/world.topo.bathy.200408.3x5400x2700.jpg")

# set name -> (source, mode, mean linear luminance)
#   source: ("ph", id) Poly Haven, ("ambientcg", id) ambientCG, ("proc", name) authored here
#   mode: "neutral" (hue removed, mean luminance), "natural" (hue kept, mean luminance), "flat"
SETS = [
    ("bark", ("ph", "bark_brown_02"), "natural", 0.55),
    ("brushed_metal", ("ambientcg", "Metal009"), "neutral", 0.8),
    ("canvas", ("ph", "hessian_230"), "neutral", 0.8),
    ("carpet", ("ph", "dirty_carpet"), "neutral", 0.8),
    ("concrete", ("ph", "concrete"), "natural", 0.55),
    ("corduroy", ("ph", "ribbed_corduroy"), "neutral", 0.8),
    ("foam", ("proc", "foam"), "neutral", 0.8),
    ("knit", ("proc", "knit"), "neutral", 0.8),
    ("leaf", ("ph", "forest_leaves_03"), "natural", 0.55),
    ("leather", ("ph", "brown_leather"), "neutral", 0.8),
    ("linen", ("ph", "rough_linen"), "neutral", 0.8),
    ("metal_grate", ("ph", "metal_grate_rusty"), "neutral", 0.8),
    ("painted_metal", ("proc", "painted_metal"), "neutral", 0.8),
    ("paper", ("ambientcg", "Paper001"), "neutral", 0.8),
    ("porcelain", ("ambientcg", "Porcelain001"), "neutral", 0.8),
    ("rubber_floor", ("proc", "rubber_floor"), "neutral", 0.8),
    ("rusty_metal", ("ph", "rusty_metal_02"), "natural", 0.55),
    ("scratched_metal", ("ambientcg", "Metal038"), "neutral", 0.8),
    ("skin", ("proc", "skin"), "neutral", 0.9),
    ("soil", ("ph", "farm_soil"), "natural", 0.55),
    ("terrazzo", ("ph", "terrazzo_tiles"), "neutral", 0.8),
    ("tiles_white", ("ph", "long_white_tiles"), "neutral", 0.8),
    ("wood_veneer", ("ph", "oak_veneer_01"), "natural", 0.55),
    ("wool", ("proc", "felt"), "neutral", 0.8),
    ("flat", ("proc", "flat"), "flat", 1.0),
]

# Google Fonts static (or instanced) faces: output name -> (repo folder, file, instance axes or None)
FONT_FILES = [
    ("sign.ttf", "barlowcondensed", "BarlowCondensed-SemiBold.ttf", None),
    ("sign_bold.ttf", "barlowcondensed", "BarlowCondensed-Bold.ttf", None),
    ("ui.ttf", "sourcesans3", "SourceSans3[wght].ttf", {"wght": 400}),
    ("mono.ttf", "ibmplexmono", "IBMPlexMono-Regular.ttf", None),
]
OFL_FAMILIES = {"barlowcondensed": "BarlowCondensed", "sourcesans3": "SourceSans3", "ibmplexmono": "IBMPlexMono"}


# ---------------------------------------------------------------- downloads

def http_get(url, timeout=600):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def fetch(url, folder, name, md5=None, size=None):
    """Download once into folder/name, verify against the publisher's md5 or size, return (path, sha256)."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        data = http_get(url)
        open(path, "wb").write(data)
    data = open(path, "rb").read()
    if size is not None and len(data) != size:
        raise SystemExit(f"size mismatch for {name}: got {len(data)}, publisher says {size}")
    if md5 is not None and hashlib.md5(data).hexdigest() != md5:
        raise SystemExit(f"md5 mismatch for {name} against the Poly Haven API")
    return path, sha256(data)


def get_polyhaven(asset):
    info = json.loads(http_get(f"https://api.polyhaven.com/info/{asset}"))
    files = json.loads(http_get(f"https://api.polyhaven.com/files/{asset}"))
    folder = os.path.join(DL, f"polyhaven_{asset}")
    roles = {"color": "Diffuse", "normal": "nor_gl", "orm": "arm"}
    paths, hashes = {}, {}
    for role, key in roles.items():
        spec = files[key]["1k"]["jpg"]
        name = os.path.basename(spec["url"])
        path, digest = fetch(spec["url"], folder, name, md5=spec["md5"], size=spec["size"])
        paths[role] = path
        hashes[name] = digest
    return dict(title=info["name"], creator=", ".join(f"{k} ({v})" for k, v in info["authors"].items()),
                url=f"https://polyhaven.com/a/{asset}", license=CC0, license_url=CC0_URL,
                paths=paths, hashes=hashes)


def get_ambientcg(asset):
    d = json.loads(http_get(f"https://ambientcg.com/api/v2/full_json?id={asset}&include=downloadData"))
    a = d["foundAssets"][0]
    zips = a["downloadFolders"]["default"]["downloadFiletypeCategories"]["zip"]["downloads"]
    spec = [z for z in zips if z["attribute"] == "1K-JPG"][0]
    folder = os.path.join(DL, f"ambientcg_{asset}")
    zpath, zhash = fetch(spec["downloadLink"], folder, spec["fileName"], size=spec["size"])
    roles = {"Color": "color", "NormalGL": "normal", "Roughness": "rough", "Metalness": "metal",
             "AmbientOcclusion": "ao"}
    paths, hashes = {}, {spec["fileName"]: zhash}
    # Only image entries are read, by basename, from the untrusted archive. Nothing is extracted as a path.
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            base = os.path.basename(info.filename)
            if info.is_dir() or not base.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            for key, role in roles.items():
                if f"_{key}." in base and role not in paths:
                    data = z.read(info)
                    out = os.path.join(folder, base)
                    open(out, "wb").write(data)
                    paths[role] = out
                    hashes[base] = sha256(data)
    missing = {"color", "normal", "rough"} - set(paths)  # AO and metalness are optional per asset
    if missing:
        raise SystemExit(f"{asset}: archive lacks {sorted(missing)}")
    return dict(title=a.get("displayName", asset), creator="ambientCG",
                url=f"https://ambientcg.com/a/{asset}", license=CC0, license_url=CC0_URL,
                paths=paths, hashes=hashes)


# ---------------------------------------------------------------- colour

def srgb_to_lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(y):
    y = np.clip(y, 0.0, 1.0)
    return np.where(y <= 0.0031308, 12.92 * y, 1.055 * y ** (1 / 2.4) - 0.055)


def to_u8(x):
    return np.clip(np.round(x * 255.0), 0, 255).astype(np.uint8)


def mean_lum(lin):
    return float((np.clip(lin, 0, 1) @ LUMA).mean())


def solve_scale(lin, target):
    """Scale so that the mean luminance of the clipped result equals target (bisection)."""
    lo, hi = 1e-3, 50.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if mean_lum(lin * mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def normalise_colour(srgb01, mode, target, chroma=0.15):
    """srgb01: float array (N,N,3) in [0,1], sRGB encoded. Returns uint8 sRGB."""
    lin = srgb_to_lin(np.clip(srgb01, 0, 1))
    if mode == "neutral":
        y = (lin @ LUMA)[..., None]
        lin = y + chroma * (lin - y)  # remove most hue, keep a little natural variation
    lin = np.clip(lin, 0, None)
    s = solve_scale(lin, target)
    return to_u8(lin_to_srgb(np.clip(lin * s, 0, 1)))


# ---------------------------------------------------------------- procedural helpers

def fbm(seed, beta=2.0, aniso=(1.0, 1.0), shape=(N, N)):
    """Tileable noise: random field with power spectrum ~ f^-beta, zero mean, unit std.
    aniso=(ay, ax): ay > 1 makes features elongated along rows (the V direction for textures)."""
    rng = np.random.default_rng(seed)
    h, w = shape
    spec = np.fft.fft2(rng.standard_normal((h, w)))
    fy = np.fft.fftfreq(h)[:, None] * aniso[0]
    fx = np.fft.fftfreq(w)[None, :] * aniso[1]
    f = np.sqrt(fy ** 2 + fx ** 2)
    filt = np.zeros_like(f)
    m = f > 0
    filt[m] = f[m] ** (-beta / 2)
    n = np.real(np.fft.ifft2(spec * filt))
    return (n - n.mean()) / (n.std() + 1e-12)


def normal_from_height(h, k):
    """OpenGL convention (green up): n = normalize(-dh/du, dh/d(row), 1/k)."""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    n = np.stack([-gx * k, gy * k, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return to_u8(n * 0.5 + 0.5)


def pack_orm(ao, rough, metal):
    return np.stack([to_u8(ao), to_u8(rough), to_u8(metal)], -1)


def gray3(v):
    return np.repeat(v[..., None], 3, -1)


# ---------------------------------------------------------------- procedural sets

def proc_rubber_floor():
    x = np.broadcast_to(np.arange(N)[None, :], (N, N)).astype(float)
    ribs = 0.5 + 0.5 * np.cos(2 * np.pi * 40 * x / N)  # exactly 40 longitudinal ribs per tile (along V)
    rib = ribs ** 0.6
    n1 = fbm(1, beta=1.6)
    grain = fbm(2, beta=0.6)
    scuff = fbm(3, beta=1.8, aniso=(5, 1))
    paths = np.zeros((N, N))
    for c in (0.3, 0.7):  # two worn-smoother walking paths along V
        paths = np.maximum(paths, np.exp(-(((x - c * N) / (0.05 * N)) ** 2)))
    paths *= np.clip(0.6 + 0.4 * fbm(4, beta=2.0, aniso=(6, 1)), 0, 1)
    h = 0.6 * rib + 0.08 * n1 + 0.02 * grain
    lum = (0.9 + 0.06 * n1) * (0.8 + 0.2 * rib)
    lum = lum + 0.10 * np.clip((scuff - 1.8) / 1.0, 0, 1)  # scuffs: worn, lighter streaks
    rough = 0.60 + 0.05 * n1 - 0.25 * paths + 0.03 * grain
    ao = np.clip(0.55 + 0.45 * rib, 0, 1)
    return dict(color=gray3(np.clip(lum, 0, 1)), normal=normal_from_height(h, 3.0),
                orm=pack_orm(ao, rough, np.zeros((N, N))))


def proc_painted_metal():
    peel = fbm(11, beta=1.8)  # orange-peel
    stain = fbm(12, beta=3.0)
    streak = fbm(13, beta=2.2, aniso=(8, 1))
    scr = fbm(14, beta=0.5, aniso=(30, 1))  # long thin scratches along V
    sc = np.clip((scr - 2.4) / 0.6, 0, 1)
    h = 0.012 * peel - 0.01 * sc
    lum = 0.97 + 0.012 * peel + 0.008 * stain + 0.015 * streak - 0.04 * sc
    rough = 0.42 + 0.03 * peel + 0.015 * stain + 0.06 * sc
    ao = np.clip(0.97 + 0.03 * stain, 0, 1)
    return dict(color=gray3(np.clip(lum, 0, 1)), normal=normal_from_height(h, 25.0),
                orm=pack_orm(ao, rough, np.zeros((N, N))))


def proc_knit():
    yy, xx = np.mgrid[0:N, 0:N].astype(float)
    cx = (xx % 16) / 16 - 0.5  # stitch column, 64 across
    cy = (yy % 32) / 32  # stitch row, 32 down
    ridge = np.exp(-(((np.abs(cx) - (0.05 + 0.35 * (1 - cy))) / 0.09) ** 2))  # V-shaped stitch legs
    loop = ridge * (0.8 + 0.2 * np.sin(np.pi * cy))
    yarn = fbm(21, beta=1.0)
    h = loop + 0.05 * yarn
    lum = 0.85 + 0.10 * loop + 0.03 * yarn
    ao = np.clip(0.6 + 0.4 * loop, 0, 1)
    return dict(color=gray3(np.clip(lum, 0, 1)), normal=normal_from_height(h, 20.0),
                orm=pack_orm(ao, np.full((N, N), 0.85), np.zeros((N, N))))


def proc_felt():
    """Plain melton wool: short fibres lying every way over a soft nap, no weave to be seen."""
    rng = np.random.default_rng(71)
    h = np.zeros((N, N))
    for k in range(10):
        a = np.pi * (k + rng.random()) / 10
        fx, fy = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N)
        along, across = fx * np.cos(a) + fy * np.sin(a), -fx * np.sin(a) + fy * np.cos(a)
        band = np.exp(-(along / 38) ** 2 - ((np.abs(across) - 230) / 110) ** 2)
        layer = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * band))
        h += np.maximum(layer / layer.std(), 0.4)
    h = (h - h.min()) / (h.max() - h.min())
    nap = fbm(72, 2.2)
    lum = 0.75 + 0.5 * (h - h.mean()) + 0.035 * nap
    return dict(color=gray3(np.clip(lum, 0, 1)), normal=normal_from_height(h, 9.0),
                orm=pack_orm(0.75 + 0.25 * h, 0.9 + 0.08 * (1 - h), np.zeros((N, N))))


def proc_foam():
    w = np.abs(fbm(31, beta=1.2))
    h = 1 - np.clip(w / 2.5, 0, 1)  # cell walls high, cell cavities low
    lum = 0.9 + 0.1 * h
    ao = 0.5 + 0.5 * h
    rough = 0.9 + 0.03 * fbm(32, beta=2.0)
    return dict(color=gray3(np.clip(lum, 0, 1)), normal=normal_from_height(h, 20.0),
                orm=pack_orm(ao, rough, np.zeros((N, N))))


def proc_skin():
    pores = fbm(41, beta=0.5)
    p = np.clip((pores - 2.3) / 0.5, 0, 1)
    blotch = fbm(42, beta=3.5) * 0.5
    lum = 0.92 + 0.02 * blotch - 0.08 * p
    h = -0.5 * p + 0.1 * blotch
    rough = 0.5 + 0.05 * blotch
    return dict(color=gray3(np.clip(lum, 0, 1)), normal=normal_from_height(h, 8.0),
                orm=pack_orm(np.ones((N, N)), rough, np.zeros((N, N))))


def proc_flat():
    return dict(color=np.ones((N, N, 3)), normal=np.full((N, N, 3), 0, np.uint8) + np.array([128, 128, 255], np.uint8),
                orm=np.full((N, N, 3), 0, np.uint8) + np.array([255, 128, 0], np.uint8))


PROC = {"rubber_floor": proc_rubber_floor, "painted_metal": proc_painted_metal, "knit": proc_knit, "felt": proc_felt,
        "foam": proc_foam, "skin": proc_skin, "flat": proc_flat}


# ---------------------------------------------------------------- set processing

def load_rgb(path, size=N):
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im)


def load_gray(path, size=N):
    im = Image.open(path).convert("L")
    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im).astype(float) / 255.0


def build_set(name, src, mode, target):
    kind, ident = src
    if kind == "proc":
        out = PROC[ident]()
        if mode != "flat":
            out["color"] = normalise_colour(out["color"], mode, target)
        else:
            out["color"] = to_u8(out["color"])
        return out, None
    info = get_polyhaven(ident) if kind == "ph" else get_ambientcg(ident)
    p = info["paths"]
    if kind == "ph":
        orm = load_rgb(p["orm"])  # Poly Haven ARM: R occlusion, G roughness, B metallic
    else:
        ao = load_gray(p["ao"]) if "ao" in p else np.ones((N, N))
        metal = load_gray(p["metal"]) if "metal" in p else np.zeros((N, N))
        orm = pack_orm(ao, load_gray(p["rough"]), metal)
    color = normalise_colour(load_rgb(p["color"]).astype(float) / 255.0, mode, target)
    normal = load_rgb(p["normal"])  # already OpenGL convention in both sources
    return dict(color=color, normal=normal, orm=orm), info


# ---------------------------------------------------------------- space

def planet_color(bm_path):
    bm = np.asarray(Image.open(bm_path).convert("RGB").resize((2048, 1024), Image.LANCZOS)).astype(float) / 255
    lin = srgb_to_lin(bm)
    c = fbm(51, beta=2.2, shape=(1024, 2048))
    a = np.clip((c - 0.6) / 0.8, 0, 1) ** 1.2 * 0.7  # sparse, soft cloud cover
    cl = 0.92 * (0.9 + 0.1 * fbm(52, beta=2.0, shape=(1024, 2048)))
    out = lin * (1 - a[..., None]) + cl[..., None] * a[..., None]
    return to_u8(lin_to_srgb(out))


def ring():
    w, h = 1024, 8
    r = (np.arange(w) + 0.5) / w
    rr = np.broadcast_to(r[None, :], (h, w))
    band = fbm(61, beta=1.2, shape=(h, w))
    lum = np.clip(0.62 + 0.12 * band, 0, 1)
    rgb = np.stack([lum * 1.0, lum * 0.9, lum * 0.78], -1)
    alpha = np.clip(0.18 + 0.30 * np.clip(band * 0.5 + 0.5, 0, 1), 0, 1)
    alpha *= np.clip(np.minimum(rr / 0.04, (1 - rr) / 0.04), 0, 1)  # soft inner and outer edges
    alpha *= 1 - 0.85 * np.exp(-(((rr - 0.55) / 0.02) ** 2))  # Cassini-like gap
    rgba = np.dstack([to_u8(lin_to_srgb(rgb)), to_u8(alpha)])
    return Image.fromarray(rgba)


def stars():
    h, w = 1024, 2048
    img = np.full((h, w, 3), 0.003)
    rng = np.random.default_rng(71)
    # faint milky band: a tilted great circle with dust noise
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    lon = (xx / w) * 2 * np.pi
    lat = np.pi / 2 - (yy / h) * np.pi
    nz = np.array([np.sin(0.9), 0.0, np.cos(0.9)])  # galactic-plane normal, tilted
    dirs = np.stack([np.cos(lat) * np.cos(lon), np.sin(lat), np.cos(lat) * np.sin(lon)], -1)
    d = dirs @ nz
    dust = 0.6 + 0.4 * fbm(72, beta=2.0, shape=(h, w))
    band = np.exp(-(d / 0.16) ** 2) * np.clip(dust, 0, 1.2)
    img += (0.035 * band)[..., None] * np.array([0.85, 0.9, 1.0])

    def splat(count, lo, hi, sigma, power):
        px = rng.integers(0, w, count)
        py = rng.integers(0, h, count)
        bri = lo + (hi - lo) * rng.random(count) ** power
        tint = np.stack([0.85 + 0.15 * rng.random(count), 0.9 + 0.1 * rng.random(count),
                         1.0 - 0.15 * rng.random(count)], -1)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                g = np.exp(-(dx * dx + dy * dy) / (2 * sigma * sigma))
                yy2 = (py + dy) % h
                xx2 = (px + dx) % w
                np.add.at(img, (yy2, xx2), (bri * g)[:, None] * tint)

    splat(90000, 0.02, 0.25, 0.6, 3.0)  # many faint stars
    splat(1600, 0.2, 0.7, 0.9, 2.0)  # some medium
    splat(120, 0.7, 1.0, 1.2, 1.0)  # a few bright ones
    return to_u8(lin_to_srgb(np.clip(img, 0, 1)))


# ---------------------------------------------------------------- fonts

def fetch_fonts(prov):
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    os.makedirs(FONTS, exist_ok=True)
    os.makedirs(LIC, exist_ok=True)
    folder = os.path.join(DL, "fonts")
    done_lic = set()
    for out_name, fam, fname, axes in FONT_FILES:
        url = f"https://raw.githubusercontent.com/google/fonts/main/ofl/{fam}/{fname.replace('[', '%5B').replace(']', '%5D')}"
        src, digest = fetch(url, os.path.join(folder, fam), fname)
        dst = os.path.join(FONTS, out_name)
        if axes:
            f = TTFont(src)
            inst = instancer.instantiateVariableFont(f, axes, updateFontNames=True)
            inst.save(dst)
        else:
            open(dst, "wb").write(open(src, "rb").read())
        meta = http_get(f"https://raw.githubusercontent.com/google/fonts/main/ofl/{fam}/METADATA.pb").decode("utf-8")
        designer = re.search(r'designer:\s*"([^"]+)"', meta)
        if fam not in done_lic:
            lic_url = f"https://raw.githubusercontent.com/google/fonts/main/ofl/{fam}/OFL.txt"
            with open(os.path.join(LIC, f"OFL-{OFL_FAMILIES[fam]}.txt"), "wb") as fh:
                fh.write(http_get(lic_url))
            done_lic.add(fam)
        family = re.search(r'name:\s*"([^"]+)"', meta)
        prov.append(dict(
            id=f"font.{out_name[:-4]}", title=f"{family.group(1) if family else fam} ({fname})",
            creator=(designer.group(1) if designer else "unknown"),
            url=f"https://fonts.google.com/specimen/{fam}", license=OFL, license_url=OFL_URL,
            downloaded=DATE, sha256={fname: digest}, files=[f"assets/fonts/{out_name}"],
            changes=("static instance at wght 400 made with fontTools.varLib.instancer"
                     if axes else "copied unchanged from the google/fonts repository"),
            credit_required=False, source_url=url))
    prov_note = "licence texts: assets/licenses/OFL-*.txt"
    return prov_note


def write_cc0_licence():
    path = os.path.join(LIC, "CC0-1.0.txt")
    if not os.path.exists(path):
        open(path, "wb").write(http_get("https://creativecommons.org/publicdomain/zero/1.0/legalcode.txt"))


# ---------------------------------------------------------------- output

def save_jpg(arr, path, quality=92):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(arr).save(path, "JPEG", quality=quality, subsampling=0)


def texture_sets(only):
    mats = json.load(open(MATS))
    prov = []
    for name, src, mode, target in SETS:
        if only and name not in only:
            continue
        out, info = build_set(name, src, mode, target)
        d = os.path.join(TEX, name)
        save_jpg(out["color"], os.path.join(d, "color.jpg"))
        save_jpg(out["normal"], os.path.join(d, "normal.jpg"))
        save_jpg(out["orm"], os.path.join(d, "orm.jpg"))
        lum = float((srgb_to_lin(out["color"].astype(float) / 255) @ LUMA).mean())
        print(f"{name:16s} {src[0]:10s} mean linear lum {lum:.3f}")
        if info is None:
            prov.append(dict(
                id=f"texture.{name}", title=f"{name} (authored)", creator="HEADCOUNT project",
                url="", license="Project-authored (no third-party material)", license_url="",
                downloaded=DATE, sha256=None, files=[f"assets/textures/{name}/{r}.jpg" for r in ("color", "normal", "orm")],
                changes=f"Authored procedurally by tools/fetch_textures.py ({src[1]}); colour normalised to mean linear luminance {mode} target {target}.",
                credit_required=False))
        else:
            prov.append(dict(
                id=f"texture.{name}", title=info["title"], creator=info["creator"], url=info["url"],
                license=info["license"], license_url=info["license_url"], downloaded=DATE,
                sha256=info["hashes"], files=[f"assets/textures/{name}/{r}.jpg" for r in ("color", "normal", "orm")],
                changes=(f"1K JPG {'Diffuse' if src[0]=='ph' else 'Color'} colour map normalised ("
                         f"{'hue kept' if mode=='natural' else 'hue mostly removed'}, mean linear luminance {target}); "
                         f"normal map and {'ARM' if src[0]=='ph' else 'packed Ambient occlusion/Roughness/Metalness'} "
                         "used as orm (R occlusion, G roughness, B metallic); JPEG q92."),
                credit_required=False))
    return prov


def contact_sheet():
    mats = json.load(open(MATS))
    first_tint = {}
    for m in mats.values():
        first_tint.setdefault(m["tex"], m["tint"])
    names = [s[0] for s in SETS]
    tile, panel = 160, 320
    cols, rows_per = 2, 0
    cell_w = 3 * panel + 20
    cell_h = panel + 40
    nrows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, nrows * cell_h), (24, 24, 24))
    try:
        font = ImageFont.truetype(os.path.join(FONTS, "ui.ttf"), 22)
    except OSError:
        font = ImageFont.load_default()
    draw = ImageDraw.Draw(sheet)
    for i, name in enumerate(names):
        cx, cy = (i % cols) * cell_w, (i // cols) * cell_h
        draw.text((cx + 10, cy + 6), f"{name}  tint {first_tint.get(name, [1,1,1])}", fill=(230, 230, 230), font=font)
        col = np.asarray(Image.open(os.path.join(TEX, name, "color.jpg")).convert("RGB")).astype(float) / 255
        t = np.array(first_tint.get(name, [1, 1, 1]))
        tinted = to_u8(lin_to_srgb(np.clip(srgb_to_lin(col) * t, 0, 1)))
        nrm = np.asarray(Image.open(os.path.join(TEX, name, "normal.jpg")).convert("RGB"))
        rgh = np.asarray(Image.open(os.path.join(TEX, name, "orm.jpg")).convert("RGB"))[..., 1]
        panels = [tinted, nrm, gray3(rgh)]
        for j, arr in enumerate(panels):
            small = Image.fromarray(arr).resize((tile, tile), Image.LANCZOS)
            tiled = Image.new("RGB", (tile * 2, tile * 2))
            for ty in range(2):
                for tx in range(2):
                    tiled.paste(small, (tx * tile, ty * tile))
            sheet.paste(tiled, (cx + j * (panel + 5), cy + 36))
    os.makedirs(os.path.dirname(SHEET), exist_ok=True)
    sheet.save(SHEET)
    print("contact sheet:", SHEET)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--sheet", action="store_true")
    args = ap.parse_args()
    if args.sheet:
        contact_sheet()
        return
    prov = []
    prov += texture_sets(set(args.only))
    if not args.only:
        os.makedirs(SPACE, exist_ok=True)
        bm = fetch(BLUE_MARBLE, os.path.join(DL, "nasa_blue_marble"), "world.topo.bathy.200408.3x5400x2700.jpg")
        save_jpg(planet_color(bm[0]), os.path.join(SPACE, "planet_color.jpg"))
        ring().save(os.path.join(SPACE, "ring.png"))
        save_jpg(stars(), os.path.join(SPACE, "stars.jpg"))
        prov.append(dict(id="space.planet_color", title="Blue Marble: Topography and Bathymetry, August 2004",
                         creator="NASA Earth Observatory / Visible Earth (NASA)",
                         url="https://earthobservatory.nasa.gov/features/BlueMarble",
                         license="NASA media: generally not subject to copyright in the United States (NASA usage guidelines)",
                         license_url="https://www.nasa.gov/nasa-brand-center/images-and-media/",
                         downloaded=DATE, sha256={"world.topo.bathy.200408.3x5400x2700.jpg": bm[1]},
                         files=["assets/textures/space/planet_color.jpg"],
                         changes="Downscaled to 2048x1024 equirectangular; procedural cloud layer (tileable noise) composited over it.",
                         credit_required=False, source_url=BLUE_MARBLE))
        prov.append(dict(id="space.ring", title="Planet ring strip (authored)", creator="HEADCOUNT project", url="",
                         license="Project-authored", license_url="", downloaded=DATE, sha256=None,
                         files=["assets/textures/space/ring.png"],
                         changes="Authored: 1024x8 RGBA radial strip with a Cassini-like gap and soft edges.", credit_required=False))
        prov.append(dict(id="space.stars", title="Star field (authored)", creator="HEADCOUNT project", url="",
                         license="Project-authored", license_url="", downloaded=DATE, sha256=None,
                         files=["assets/textures/space/stars.jpg"],
                         changes="Authored: 2048x1024 equirectangular, many faint stars, a few bright ones, faint tilted milky band.",
                         credit_required=False))
        write_cc0_licence()
        fetch_fonts(prov)
    if not args.only:
        contact_sheet()
    existing = []
    if os.path.exists(PROV) and args.only:
        existing = [e for e in json.load(open(PROV)) if e["id"] not in {p["id"] for p in prov}]
    records = sorted(existing + prov, key=lambda e: e["id"])
    with open(PROV, "w", encoding="utf-8") as fh:
        json.dump(records, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print("provenance:", PROV, len(records), "records")


if __name__ == "__main__":
    sys.exit(main())
