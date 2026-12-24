"""Builds the HEADCOUNT sound library: assets/sounds/*.ogg, assets/data/sounds.json,
the 'files' lists and authored entries in assets/provenance_sounds.json, and the measurement report.

Inputs: the archives unpacked by tools/fetch_sounds.py into downloads/sounds/<source id>/ (CC0 only),
and the synthesis below. Every recipe declares its work in code; nothing is hand-edited afterwards.

Usage:
    python -I tools/build_sounds.py                 build everything, rewrite json and provenance
    python -I tools/build_sounds.py --only carousel build cues whose name starts with the prefix
    python -I tools/build_sounds.py --measure       write evidence/sounds_report.txt and spectrogram sheets

Output: 48 kHz Vorbis (ffmpeg libvorbis, q4), peak normalised to -3 dBFS. Mono for positional cues,
stereo for ambience beds. Loops are made seamless by a 0.8 s equal-power crossfade of the tail into the head.
"""
import datetime
import fnmatch
import hashlib
import json
import os
import subprocess
import sys
import zlib
from functools import lru_cache

import numpy as np
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "downloads", "sounds")
OUT = os.path.join(ROOT, "assets", "sounds")
DATA = os.path.join(ROOT, "assets", "data", "sounds.json")
PROV = os.path.join(ROOT, "assets", "provenance_sounds.json")
EVID = os.path.join(ROOT, "evidence")
SR = 48000
PEAK = 10 ** (-3 / 20)
SEAM = 0.8

CUES = []
CUR_SRC = set()  # packs used by the cue being built, for provenance


# ----------------------------------------------------------------------------- recordings

@lru_cache(None)
def _index():
    idx = {}
    for pack in sorted(os.listdir(SRC)):
        d = os.path.join(SRC, pack)
        if not os.path.isdir(d):
            continue
        files = []
        for dp, _dn, fn in os.walk(d):
            if "__MACOSX" in dp:
                continue
            for f in fn:
                if f.lower().endswith((".wav", ".ogg", ".mp3", ".flac")) and not f.startswith("._"):
                    files.append(os.path.join(dp, f))
        idx[pack] = sorted(files)
    return idx


def pick(pack, pattern):
    hits = [f for f in _index().get(pack, []) if fnmatch.fnmatch(os.path.basename(f).lower(), pattern.lower())]
    if not hits:
        raise RuntimeError(f"no recording {pack}:{pattern}")
    return hits


@lru_cache(None)
def _decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True, stdin=subprocess.DEVNULL).stdout
    return np.frombuffer(raw, "<f4").astype(np.float64)


def trim_sil(x, thr=0.02):
    pk = np.abs(x).max()
    if pk == 0:
        return x
    on = np.nonzero(np.abs(x) > pk * thr)[0]
    a = max(on[0] - int(0.002 * SR), 0)
    b = min(on[-1] + int(0.01 * SR), len(x))
    return x[a:b]


def rec(pack, pattern, i=0, trim=True):
    """The i-th file of a pack whose basename matches the pattern (cyclic), as mono float."""
    CUR_SRC.add(pack)
    files = pick(pack, pattern)
    x = _decode(files[i % len(files)]).copy()
    return trim_sil(x) if trim else x


def rec_seg(pack, pattern, start, dur, i=0):
    CUR_SRC.add(pack)
    files = pick(pack, pattern)
    x = _decode(files[i % len(files)])
    a = int(start * SR)
    return x[a:a + int(dur * SR)].copy()


# ----------------------------------------------------------------------------- primitives

def n_of(sec):
    return int(round(sec * SR))


def t_of(n):
    return np.arange(n) / SR


def norm(x, peak=1.0):
    m = np.abs(x).max()
    return x * (peak / m) if m > 1e-12 else x


def rng(seed):
    return np.random.default_rng(seed)


def noise(sec, seed=0, color="w"):
    n = n_of(sec)
    w = rng(seed).standard_normal(n)
    if color == "w":
        return w
    F = np.fft.rfft(w)
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = f[1]
    if color == "p":
        F = F / np.sqrt(f)
    elif color == "b":
        F = F / f
    return norm(np.fft.irfft(F, n))


def _clampf(f):
    return min(max(f, 20.0), SR / 2 - 200.0)


def lpf(x, f, o=2):
    return signal.sosfilt(signal.butter(o, _clampf(f), "low", fs=SR, output="sos"), x)


def hpf(x, f, o=2):
    return signal.sosfilt(signal.butter(o, _clampf(f), "high", fs=SR, output="sos"), x)


def bpf(x, lo, hi, o=2):
    return signal.sosfilt(signal.butter(o, [_clampf(lo), _clampf(hi)], "band", fs=SR, output="sos"), x)


def ad(n, attack, tau):
    """Linear attack then exponential decay envelope, tau in seconds."""
    t = t_of(n)
    return np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-t / max(tau, 1e-4))


def sweep(f0, f1, sec, phase=0.0):
    n = n_of(sec)
    t = t_of(n)
    f = np.full(n, float(f0)) if f0 == f1 else f0 * (f1 / f0) ** (t / sec)
    return np.sin(2 * np.pi * np.cumsum(f) / SR + phase)


def sine(f, sec, phase=0.0):
    return np.sin(2 * np.pi * f * t_of(n_of(sec)) + phase)


def tone(f, sec, tau=None, partials=((1, 1.0),)):
    t = t_of(n_of(sec))
    y = sum(a * np.sin(2 * np.pi * f * k * t) for k, a in partials)
    if tau:
        y = y * np.exp(-t / tau)
    return y


def bell(f, sec, tau=1.4, ratios=((1.0, 1.0), (2.0, 0.45), (2.76, 0.35), (5.4, 0.18), (8.93, 0.1))):
    t = t_of(n_of(sec))
    y = np.zeros_like(t)
    for k, a in ratios:
        y += a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / (tau / (1 + 0.5 * (k - 1))))
    return norm(y * np.minimum(t / 0.003, 1.0))


def click(seed, f=3000.0, tau=0.003, sec=0.02, bw=0.7):
    n = n_of(sec)
    t = t_of(n)
    w = noise(sec, seed)
    y = bpf(w, f * (1 - bw / 2), f * (1 + bw / 2)) * np.exp(-t / tau)
    return norm(y, 0.9)


def burst(seed, sec, lo, hi, tau, attack=0.002):
    n = n_of(sec)
    t = t_of(n)
    y = bpf(noise(sec, seed), lo, hi) * np.exp(-t / tau) * np.minimum(t / attack, 1.0)
    return norm(y)


def thud(f0, f1, sec, tau, seed=None):
    n = n_of(sec)
    t = t_of(n)
    y = sweep(f0, f1, sec) * np.exp(-t / tau) * np.minimum(t / 0.002, 1.0)
    if seed is not None:
        y = y + 0.15 * burst(seed, sec, 80, 400, tau / 2)
    return norm(y)


def P(t, x, g=1.0):
    return (t, x, g)


def mix(parts):
    end = 0
    for t, x, g in parts:
        end = max(end, max(n_of(t), 0) + len(x))
    out = np.zeros(end)
    for t, x, g in parts:
        a = max(n_of(t), 0)
        out[a:a + len(x)] += g * x
    return out


def addp(*terms):
    """Sum of arrays of possibly different lengths, zero-padded to the longest."""
    m = max(len(x) for x in terms)
    out = np.zeros(m)
    for x in terms:
        out[:len(x)] += x
    return out


def fitn(x, n):
    x = np.asarray(x)
    return np.pad(x, (0, max(0, n - len(x))))[:n]


def warp(x, rates):
    """Resample x along a per-output-sample rate curve (rate 1 = original speed)."""
    pos = np.concatenate([[0.0], np.cumsum(rates)[:-1]])
    pos = np.clip(pos, 0, len(x) - 1)
    return np.interp(pos, np.arange(len(x)), x)


def pitch(x, r):
    """Playback rate r: r > 1 is shorter and higher."""
    return np.interp(np.arange(0, len(x) - 1, r), np.arange(len(x)), x)


def fade(x, a_ms=2.0, r_ms=4.0):
    x = x.copy()
    a = min(n_of(a_ms / 1000), len(x) // 2)
    r = min(n_of(r_ms / 1000), len(x) // 2)
    if a:
        x[:a] *= np.linspace(0, 1, a)
    if r:
        x[-r:] *= np.linspace(1, 0, r)
    return x


def seam(x, sec=SEAM):
    """Makes a loop from x, which must carry sec seconds of extra material past the loop length."""
    n = n_of(sec)
    L = len(x) - n
    y = x[:L].copy()
    t = np.linspace(0, np.pi / 2, n)
    y[:n] = x[:n] * np.sin(t) + x[L:L + n] * np.cos(t)
    return y


def room(x, t60, wet, seed=0):
    n = n_of(t60 * 1.2)
    t = t_of(n)
    tail = bpf(noise(t60 * 1.2, seed), 120, 4000) * np.exp(-6.9 * t / t60)
    tail = tail / np.sqrt((tail ** 2).sum())
    size = len(x) + n
    wetsig = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(tail, size), size)
    dry = np.pad(x, (0, n))
    return dry * (1 - wet) + wetsig * wet * 2.5


def stereo_pair(left, right):
    m = max(len(left), len(right))
    out = np.zeros((2, m))
    out[0, :len(left)] = left
    out[1, :len(right)] = right
    return out


def pan(x, p):
    """Constant power pan, p in [-1, 1]."""
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)])


def ratchet(seed, count, period, f=2400.0, jitter=0.03, tau=0.004, gain=0.8):
    r = rng(seed)
    parts = []
    for k in range(count):
        parts.append(P(k * period + r.uniform(-jitter, jitter) * period, click(seed + k, f * r.uniform(0.9, 1.1), tau), gain))
    return mix(parts)


def breath(sec, seed, inhale=0.4, depth=1.0):
    """Synthesised breath: filtered noise with an inhale swell and an exhale fall."""
    n = n_of(sec)
    t = t_of(n) / sec
    env = np.sin(np.pi * np.clip(t, 0, 1)) ** (1.0 + inhale)
    return norm(bpf(noise(sec, seed), 250, 1400) * env * depth)


def heart(seed, gap=0.0):
    return mix([P(0.0, thud(70, 42, 0.12, 0.03, seed), 1.0), P(0.19, thud(62, 40, 0.09, 0.025, seed + 1), 0.7)])


# ----------------------------------------------------------------------------- output

def write_ogg(path, x):
    if x.ndim == 1:
        data = x[:, None]
        ch = 1
    else:
        data = x.T
        ch = 2
    pk = np.abs(data).max()
    if pk > 1e-9:
        data = data * (PEAK / pk)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", str(ch), "-i", "-",
                    "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
                    "-c:a", "libvorbis", "-q:a", "4", path],
                   input=np.ascontiguousarray(data).astype("<f4").tobytes(), check=True)


def cue(name, n=1, *, loop=False, stereo=False, bus="world", gain=1.0, pitch_var=0.0, dist=(1.0, 20.0),
        prio=50, desc=""):
    def deco(fn):
        CUES.append(dict(name=name, n=n, loop=loop, stereo=stereo, bus=bus, gain=gain, pitch_var=pitch_var,
                         dist=dist, prio=prio, desc=desc, fn=fn))
        return fn
    return deco


def seeded(name, v):
    return zlib.crc32(f"{name}:{v}".encode())


# ----------------------------------------------------------------------------- footsteps

@cue("step_rubber", 5, pitch_var=0.08, dist=(1, 16), prio=40, desc="Synthesised rubber sole: low thud, tread slip and a small squeak burst.")
def _(v):
    s = seeded("step_rubber", v)
    x = mix([P(0, thud(110 + 8 * v, 48, 0.16, 0.035, s), 1.0), P(0.01, burst(s + 1, 0.05, 1200, 3600, 0.008), 0.25)])
    return fade(x)


@cue("step_metal", 5, pitch_var=0.08, dist=(1, 18), prio=40, desc="Recorded metal hit (metalwood pack) with a sub thud for body.")
def _(v):
    x = mix([P(0, rec("metalwood", f"metal_hit_0{v % 5 + 1}.ogg"), 0.8), P(0, thud(120, 60, 0.1, 0.03), 0.5)])
    return fade(pitch(x, 1 + 0.03 * v))


@cue("step_carpet", 5, pitch_var=0.06, dist=(1, 12), prio=40, desc="Soft pile tread: filtered noise, a heel thud and a low-passed recorded walk on snow-covered gravel (snow pack).")
def _(v):
    s = seeded("step_carpet", v)
    snow_step = fitn(lpf(rec("snow", f"Corsica_S-Walking_on_snow_covered_gravel_{v + 1:02d}.flac"), 1400), n_of(0.3))
    x = mix([P(0, burst(s, 0.22, 60, 900, 0.05, 0.01), 0.9), P(0, thud(70, 40, 0.12, 0.035), 0.5), P(0, snow_step, 0.5)])
    return fade(x)


@cue("step_tile", 5, pitch_var=0.06, dist=(1, 20), prio=40, desc="Hard-shoe tile clack: two resonant tones and a click.")
def _(v):
    s = seeded("step_tile", v)
    f = 1700 + 90 * v
    x = mix([P(0, click(s, 3200, 0.002), 0.8), P(0.002, tone(f, 0.08, 0.012), 0.5),
             P(0.0, burst(s + 3, 0.02, 2000, 7000, 0.003), 0.5), P(0.05, thud(160, 90, 0.07, 0.02), 0.3)])
    return fade(x)


@cue("step_grate", 5, pitch_var=0.08, dist=(1, 18), prio=40, desc="Recorded thin metal sheet (metalwood) with a sharp high click; reads as a grating ring.")
def _(v):
    x = mix([P(0, rec("metalwood", f"metal_sheet_0{v % 6 + 1}.ogg"), 0.8), P(0, click(seeded("step_grate", v), 4200, 0.002), 0.5)])
    return fade(pitch(x, 1 + 0.04 * v))


@cue("step_wet", 5, pitch_var=0.08, dist=(1, 16), prio=40, desc="Recorded mud step (steps pack) with a small bubble splash from the water pack.")
def _(v):
    x = mix([P(0, rec("steps", "mud02.ogg"), 1.0), P(0.05, rec("water40", f"bubble_0{v % 3 + 1}.ogg"), 0.35)])
    return fade(pitch(x, 1.0 + 0.04 * v))


@cue("land", 1, pitch_var=0.04, dist=(1, 25), prio=60, desc="Heavy two-step landing: sub thud, a recorded wooden fall (breaking pack) and a short dust burst.")
def _():
    x = mix([P(0, thud(85, 35, 0.4, 0.12, 11), 1.0), P(0.0, rec("breaking", "bfh1_wood_falling_01.ogg"), 0.4),
             P(0.02, burst(12, 0.12, 200, 1500, 0.03), 0.4)])
    return fade(x)


@cue("cloth_move", 4, pitch_var=0.1, dist=(1, 8), prio=30, desc="Recorded cloth rub (rpg_kenney cloth1-4) with a light swish layer from the swishes pack.")
def _(v):
    x = addp(rec("rpg_kenney", f"cloth{v + 1}.ogg"), 0.35 * rec("swishes", f"swish-{v + 1}.wav"))
    return fade(norm(x))


# ----------------------------------------------------------------------------- weapons

@cue("bolt_fire", 3, pitch_var=0.04, dist=(3, 60), prio=90, desc="Heavy pneumatic slam: recorded slam and spring twang with a sub thud and a hiss tail.")
def _(v):
    s = seeded("bolt_fire", v)
    x = mix([P(0, rec("sfx100", f"slam_0{v + 1}.ogg"), 1.0), P(0.01, rec("sfx100", f"spring_0{v + 2}.ogg"), 0.5),
             P(0, thud(60, 28, 0.55, 0.12, s), 0.9), P(0.05, burst(s, 0.35, 900, 5000, 0.09), 0.25)])
    return fade(x, 1, 10)


@cue("bolt_impact_metal", 3, pitch_var=0.05, dist=(2, 40), prio=70, desc="Recorded metal impact (sfx100 metal set) plus a short ring.")
def _(v):
    x = mix([P(0, rec("sfx100", f"metal_0{[1, 4, 8][v]}.ogg"), 1.0), P(0.0, click(seeded("bolt_impact_metal", v), 2600, 0.004), 0.5)])
    return fade(x)


@cue("bolt_impact_soft", 2, pitch_var=0.05, dist=(2, 30), prio=60, desc="Recorded wood hit with a low body thud.")
def _(v):
    x = mix([P(0, rec("metalwood", f"wood_hit_0{v * 4 + 2}.ogg"), 1.0), P(0, thud(150, 80, 0.14, 0.04), 0.5)])
    return fade(x)


@cue("bolt_pin", 1, pitch_var=0.0, dist=(2, 40), prio=80, desc="Locking head clack (recorded slam and click) with a strained motor groan (pitched saw) under it.")
def _():
    strain = pitch(rec("loops30", "saw.ogg"), 0.55)[: n_of(0.7)]
    x = mix([P(0, rec("metalwood", "metal_slam_01.ogg"), 1.0), P(0, click(3, 2800, 0.003), 0.6),
             P(0.18, fade(strain, 0.05, 0.2), 0.35), P(0.2, thud(90, 55, 0.2, 0.06), 0.4)])
    return fade(x)


@cue("bolt_dry", 1, dist=(2, 25), prio=60, desc="Dry fire: recorded UI switch with a metal click.")
def _():
    x = mix([P(0, rec("ui_kenney", "switch12.wav"), 0.9), P(0.06, rec("sfx100", "metal_03.ogg"), 0.5)])
    return fade(x)


@cue("bolt_mag_out", 1, dist=(1, 8), prio=50, desc="Magazine release: recorded hatch opening and a short metal drop.")
def _():
    x = mix([P(0, rec("metalwood", "metal_open_01.ogg"), 0.8), P(0.25, rec("sfx100", "metal_05.ogg"), 0.6)])
    return fade(x)


@cue("bolt_mag_in", 1, dist=(1, 8), prio=50, desc="Magazine seat: recorded metal close and a spring snap.")
def _():
    x = mix([P(0, rec("metalwood", "metal_close_01.ogg"), 0.9), P(0.3, click(9, 2200, 0.004), 0.9)])
    return fade(x)


@cue("bolt_rack", 1, dist=(1, 8), prio=50, desc="Charging rack: a run of recorded spring ticks.")
def _():
    x = mix([P(k * 0.06, rec("sfx100", "spring_04.ogg"), 0.35 + 0.05 * (k % 2)) for k in range(7)])
    return fade(x)


@cue("spool_reel", 1, dist=(1, 12), prio=50, desc="Return spool: a fast ratchet train slowing down over the length of the reel, over a motor hum.")
def _():
    sec = 1.4
    rates = np.linspace(1.0, 0.45, n_of(sec))
    ticks = ratchet(21, 40, 0.035, 2600, 0.02, 0.003, 0.6)
    ticks = np.pad(ticks, (0, max(0, n_of(sec) - len(ticks))))[: n_of(sec)]
    hum = lpf(rec("loops30", "machine_02.ogg", trim=False)[: n_of(sec)], 900) * 0.25
    x = mix([P(0, ticks), P(0, hum)])
    return fade(x)


@cue("flare_fire", 2, pitch_var=0.04, dist=(3, 50), prio=85, desc="Flare pistol pop (synth thud) with a recorded spell-fire whoosh.")
def _(v):
    s = seeded("flare_fire", v)
    x = mix([P(0, thud(220, 60, 0.07, 0.02), 0.9), P(0.0, rec("rpg80", f"spell_fire_0{3 + 2 * v}.ogg"), 0.7),
             P(0.0, rec("flame", "flame_0.ogg"), 0.5),
             P(0.01, burst(s, 0.3, 800, 4000, 0.07), 0.3)])
    return fade(x, 1, 10)


@cue("flare_burn_loop", 1, loop=True, pitch_var=0.0, dist=(2, 30), prio=60, desc="Seamless loop from a recorded fireplace (fire pack) band-limited to the burn roar.")
def _():
    raw = rec_seg("fireplace", "fire.wav", 4.0, 12.0 + SEAM)
    return seam(addp(lpf(raw, 9000) * 0.9, burst(31, len(raw) / SR, 1200, 6000, 9.0) * 0.05))


@cue("flare_land", 1, dist=(2, 30), prio=60, desc="Spent flare landing: recorded metal knock and a short hiss.")
def _():
    x = mix([P(0, rec("sfx100", "metal_12.ogg"), 0.9), P(0.02, burst(41, 0.25, 1200, 6000, 0.06), 0.3)])
    return fade(x)


@cue("flare_open", 1, dist=(1, 8), prio=50, desc="Long-burn sleeve opens: recorded metal open and a switch.")
def _():
    x = mix([P(0, rec("sfx100", "metal_03.ogg"), 0.9), P(0.15, rec("sfx100", "switch_01.ogg"), 0.7)])
    return fade(x)


@cue("flare_load", 1, dist=(1, 8), prio=50, desc="Flare seated in the barrel: recorded metal close and a click.")
def _():
    x = mix([P(0, rec("sfx100", "metal_07.ogg"), 0.9), P(0.2, click(51, 2400, 0.004), 0.7)])
    return fade(x)


@cue("flare_dry", 1, dist=(1, 8), prio=60, desc="Flare misfire: switch click and a short low ignition hum.")
def _():
    x = mix([P(0, rec("ui_kenney", "click3.wav"), 1.0), P(0.05, thud(160, 90, 0.2, 0.05), 0.4)])
    return fade(x)


@cue("cutter_start", 1, dist=(1, 15), prio=60, desc="Cutter spin-up: rising sweep over a recorded machine hum.")
def _():
    n = n_of(0.9)
    env = np.linspace(0.1, 1.0, n) ** 2
    x = sweep(260, 900, 0.9) * env * 0.5 + fitn(rec("loops30", "machine_03.ogg"), n) * env * 0.4
    return fade(x)


@cue("cutter_loop", 1, loop=True, dist=(1, 15), prio=60, desc="Seamless loop of a recorded saw (loops30) at steady speed.")
def _():
    raw = pitch(rec("loops30", "saw.ogg", trim=False), 1.0)
    raw = np.tile(raw, 2)[: n_of(2.3 + SEAM)]
    return seam(raw * 0.6)


@cue("cutter_cut_loop", 1, loop=True, dist=(1, 15), prio=70, desc="Seamless arc-on-metal loop: recorded saw plus a crackle of sparse band-limited impulses.")
def _():
    sec = 2.3 + SEAM
    base = np.tile(rec("loops30", "saw.ogg", trim=False), 2)[: n_of(sec)] * 0.5
    crk = np.zeros(n_of(sec))
    r = rng(77)
    idx = r.integers(0, len(crk) - 100, size=int(sec * 220))
    crk[idx] = r.uniform(0.4, 1.0, size=len(idx))
    crk = bpf(crk, 2500, 9000) * 6
    hiss = bpf(noise(sec, 78), 3000, 8000) * 0.12
    return seam(base + crk * 0.5 + hiss)


@cue("cutter_stop", 1, dist=(1, 15), prio=60, desc="Cutter spin-down: recorded saw slowed to nothing, then a clunk.")
def _():
    s = pitch(rec("loops30", "saw.ogg"), 1.0)
    rates = np.linspace(1.0, 0.2, n_of(0.9))
    dec = warp(s, rates)[: n_of(0.9)]
    dec = dec * np.linspace(0.6, 0.0, len(dec))
    x = mix([P(0, dec, 0.8), P(0.85, thud(90, 45, 0.15, 0.05, 9), 0.7)])
    return fade(x)


@cue("cutter_empty", 1, dist=(1, 8), prio=50, desc="Cell empty: falling sweep and a deny click.")
def _():
    x = mix([P(0, sweep(1200, 400, 0.4), 0.45), P(0.42, rec("ui_kenney", "click5.wav"), 0.9)])
    return fade(x)


@cue("bypass_connect", 1, dist=(1, 12), prio=60, desc="Bypass module seated: recorded switch, a relay click and a low thump.")
def _():
    x = mix([P(0, rec("ui_kenney", "switch33.wav"), 0.8), P(0.1, click(61, 1700, 0.004), 0.8), P(0.12, thud(70, 40, 0.2, 0.05), 0.6)])
    return fade(x)


@cue("equip", 3, dist=(1, 8), prio=40, desc="Equipment clipped on: a recorded tool knock with a metal click.")
def _(v):
    x = mix([P(0, rec("sfx100", f"tools_0{[1, 3, 5][v]}.ogg"), 0.9), P(0.1, rec("sfx100", f"metal_0{[2, 5, 8][v]}.ogg"), 0.6)])
    return fade(x)


@cue("mod_fit", 1, dist=(1, 8), prio=40, desc="Mod seated: recorded lock click and a small snap.")
def _():
    x = mix([P(0, rec("rpg80", "lock_01.ogg"), 0.9), P(0.12, click(71, 2800, 0.003), 0.6)])
    return fade(x)


@cue("mod_remove", 1, dist=(1, 8), prio=40, desc="Mod removed: recorded lock release and a spring.")
def _():
    x = mix([P(0, rec("rpg80", "lock_03.ogg"), 0.9), P(0.1, rec("sfx100", "spring_05.ogg"), 0.5)])
    return fade(x)


# ----------------------------------------------------------------------------- kit and UI

@cue("case_open", 1, bus="ui", dist=None, prio=50, desc="Aluminium case: recorded latch release then the lid.")
def _():
    x = mix([P(0, rec("metalwood", "lock_open_01.ogg"), 0.9), P(0.15, rec("metalwood", "metal_open_01.ogg"), 0.7)])
    return fade(x)


@cue("case_close", 1, bus="ui", dist=None, prio=50, desc="Case lid closed: recorded metal close and wood close.")
def _():
    x = mix([P(0, rec("metalwood", "metal_close_01.ogg"), 0.9), P(0.12, rec("metalwood", "wood_close_01.ogg"), 0.5)])
    return fade(x)


@cue("case_latch", 1, bus="ui", dist=None, prio=50, desc="Case latch snapped home: recorded key click.")
def _():
    return fade(rec("rpg_kenney", "metalLatch.ogg"))


@cue("item_pick", 3, bus="ui", dist=None, prio=40, desc="Item lifted from the tray: recorded wooden item knock and cloth.")
def _(v):
    x = mix([P(0, rec("rpg_kenney", ["handleSmallLeather.ogg", "handleSmallLeather2.ogg", "handleCoins.ogg"][v]), 0.8),
             P(0, burst(seeded("item_pick", v), 0.1, 400, 2500, 0.03), 0.3)])
    return fade(x)


@cue("item_drop", 3, bus="ui", dist=None, prio=40, desc="Item dropped in the tray: recorded metal and wood falls.")
def _(v):
    x = mix([P(0, rec("metalwood", ["metal_falling_01.ogg", "metal_falling_02.ogg", "wood_falling_03.ogg"][v]), 0.8)])
    return fade(x)


@cue("item_rotate", 1, bus="ui", dist=None, prio=30, desc="Item turned in the tray: recorded tool scrape.")
def _():
    return fade(rec("metalwood", "tools_11.ogg"), 2, 6)


@cue("ui_tick", 1, bus="ui", dist=None, prio=30, desc="Interface tick: recorded UI click.")
def _():
    return fade(rec("ui_kenney", "click2.wav"))


@cue("ui_tab", 1, bus="ui", dist=None, prio=30, desc="Tab change: recorded rollover with a light click.")
def _():
    return fade(mix([P(0, rec("ui_kenney", "rollover2.wav"), 1.0), P(0.02, rec("ui_kenney", "click5.wav"), 0.4)]))


@cue("ui_deny", 1, bus="ui", dist=None, prio=40, desc="Denied action: recorded interface error tone with a falling buzz.")
def _():
    x = mix([P(0, rec("interface_kenney", "error_001.ogg"), 1.0), P(0.0, sweep(220, 140, 0.12), 0.25)])
    return fade(x)


@cue("medkit_use", 1, bus="ui", dist=None, prio=50, desc="Medkit opened and applied: velcro burst, recorded paper, a small snap.")
def _():
    s = seeded("medkit_use", 0)
    x = mix([P(0, burst(s, 0.6, 1500, 5000, 0.25, 0.05), 0.6), P(0.1, rec("sfx100", "paper_02.ogg"), 0.6),
             P(0.5, click(s + 1, 2600, 0.003), 0.6)])
    return fade(x)


@cue("tag_tear", 1, bus="ui", dist=None, prio=50, desc="Luggage tag torn off: recorded paper and a fast high tear burst.")
def _():
    x = mix([P(0, rec("sfx100", "paper_03.ogg"), 1.0), P(0.02, hpf(burst(88, 0.12, 2000, 9000, 0.04), 2000), 0.6)])
    return fade(x)


@cue("tag_attach", 1, bus="ui", dist=None, prio=50, desc="Tag clipped on: recorded paper and a click.")
def _():
    return fade(mix([P(0, rec("sfx100", "paper_04.ogg"), 0.9), P(0.15, click(89, 2400, 0.004), 0.6)]))


@cue("paper", 3, bus="ui", dist=None, prio=30, desc="Paper handled: recorded paper rustles.")
def _(v):
    return fade(rec("sfx100", f"paper_0{v + 1}.ogg"))


@cue("pickup", 3, bus="ui", dist=None, prio=40, desc="Pickup chime-free grab: recorded coin and small item sounds.")
def _(v):
    return fade(rec("rpg80", ["item_coins_01.ogg", "item_coins_02.ogg", "item_misc_04.ogg"][v]))


# ----------------------------------------------------------------------------- carousel, gate, lever

def _rumble(sec, seed, lp_f=260, amp=0.6):
    n = n_of(sec)
    t = t_of(n)
    base = lpf(noise(sec, seed, "b"), lp_f, 2)
    tread = bpf(noise(sec, seed + 1), 120, 700) * (0.55 + 0.45 * np.sin(2 * np.pi * 7.5 * t))
    return norm(base) * amp + norm(tread) * 0.18


def _catch(seed, pitch_mul=1.0):
    return mix([P(0, thud(95 * pitch_mul, 42, 0.26, 0.06, seed), 1.0),
                P(0.01, burst(seed + 1, 0.2, 800, 3200, 0.04), 0.45),
                P(0.0, click(seed + 2, 1800, 0.003), 0.5),
                P(0.03, tone(520 * pitch_mul, 0.2, 0.05), 0.12)])


@cue("carousel_loop", 1, loop=True, dist=(2, 30), prio=80, desc="Signature loop: rubber-plate rumble with a wheel catch every 4 s, seamless over 16 s.")
def _():
    sec = 16.0
    raw = _rumble(sec + SEAM, 101)
    for k in range(4):
        t0 = k * 4.0 + 2.0
        a = n_of(t0)
        c = _catch(200 + k)
        raw[a:a + len(c)] += c[: max(0, len(raw) - a)] * 0.8
    return seam(raw)


@cue("carousel_seam", 3, dist=(2, 30), prio=80, desc="One wheel catching a seam: thud, rubber click and a ringing plate.")
def _(v):
    return fade(_catch(300 + v * 7, 1.0 + 0.05 * v), 1, 10)


@cue("carousel_stop", 1, dist=(2, 30), prio=70, desc="Carousel slows: rumble decays and a last catch.")
def _():
    sec = 2.2
    base = _rumble(sec, 110)
    env = np.exp(-t_of(n_of(sec)) / 0.8)
    x = mix([P(0, base * env, 0.9), P(0.9, _catch(310), 0.8)])
    return fade(x, 1, 30)


@cue("carousel_start", 1, dist=(2, 30), prio=70, desc="Carousel starts: rumble swells in, first catch near the end.")
def _():
    sec = 2.4
    base = _rumble(sec, 111)
    env = np.minimum(t_of(n_of(sec)) / 1.6, 1.0) ** 1.5
    x = mix([P(0, base * env, 0.9), P(1.6, _catch(320), 0.6)])
    return fade(x)


@cue("lever_throw", 2, dist=(1, 15), prio=60, desc="Lever pulled: recorded switch and metal slam.")
def _(v):
    x = mix([P(0, rec("sfx100", f"switch_0{v + 1}.ogg"), 0.9), P(0.12, rec("sfx100", "metal_10.ogg"), 0.6)])
    return fade(x)


@cue("lever_return", 1, dist=(1, 15), prio=55, desc="Spring return: recorded spring run and a seat click.")
def _():
    x = mix([P(0, rec("sfx100", "spring_02.ogg"), 1.0), P(0.5, click(401, 2200, 0.004), 0.5)])
    return fade(x)


@cue("trolley_roll_loop", 1, loop=True, dist=(2, 30), prio=60, desc="Seamless trolley roll: rail-joint clicks every 0.4 s over 3.2 s of band-limited wheel noise.")
def _():
    sec = 3.2
    total = sec + SEAM
    base = bpf(noise(total, 501), 250, 1400) * 0.25
    parts = [P(0, base)]
    for k in range(int(total / 0.4)):
        parts.append(P(k * 0.4, click(510 + k, 1500, 0.01, 0.06), 0.5))
    return seam(mix(parts)[: n_of(total)])


@cue("trolley_impact", 1, dist=(2, 30), prio=75, desc="Trolley hits the buffer: recorded slam and a falling metal drop.")
def _():
    x = mix([P(0, rec("sfx100", "slam_05.ogg"), 1.0), P(0.05, rec("metalwood", "metal_falling_01.ogg"), 0.5)])
    return fade(x)


@cue("cable_release", 1, dist=(2, 30), prio=70, desc="Cable released: recorded spring whip and a snap.")
def _():
    x = mix([P(0, rec("sfx100", "spring_06.ogg"), 0.9), P(0.05, rec("sfx100", "metal_02.ogg"), 0.6)])
    return fade(x)


@cue("dynamo_crank_loop", 1, loop=True, dist=(1, 12), prio=50, desc="Hand-crank dynamo loop: ratchet clicks at 2 per second over a 120 Hz whine, seamless over 4 s.")
def _():
    sec = 4.0 + SEAM
    clicks = ratchet(601, int(sec * 2), 0.5, 2200, 0.02, 0.003, 0.5)[: n_of(sec)]
    t = t_of(n_of(sec))
    whine = 0.22 * np.sin(2 * np.pi * 120 * t) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.5 * t))
    return seam(addp(clicks, whine, bpf(noise(sec, 602), 800, 3000) * 0.03))


# ----------------------------------------------------------------------------- split-flap

def _flap(seed, r=1.0):
    return mix([P(0, click(seed, 2200 * r, 0.0035, 0.05), 1.0), P(0.002, bpf(noise(0.04, seed + 1), 1500 * r, 6000 * r) * np.exp(-t_of(n_of(0.04)) / 0.008), 0.5),
                P(0.0, tone(900 * r, 0.02, 0.004), 0.25)])


@cue("flap_tick", 6, dist=(1, 20), prio=60, desc="Single split-flap tile: plastic click with a light slap; six pitch and grain variants.")
def _(v):
    return fade(_flap(seeded("flap_tick", v), 0.92 + 0.03 * v), 0.5, 5)


@cue("flap_run_loop", 1, loop=True, dist=(1, 20), prio=70, desc="Seamless board turning: 24 flap ticks per 2 s loop drawn from the six tile variants.")
def _():
    sec = 2.0 + SEAM
    r = rng(700)
    parts = []
    for k in range(24):
        parts.append(P(k * (2.0 / 24) + r.uniform(0, 0.012), _flap(710 + int(r.integers(0, 6))), 0.8))
    return seam(fitn(mix(parts), n_of(sec)))


@cue("flap_storm", 1, dist=(2, 40), prio=85, desc="Thousands of tiles: dense ticks at 80 per second for 3 s, slowing to 8 per second over 4 s, then a settle.")
def _():
    parts = []
    r = rng(720)
    t = 0.0
    while t < 3.0:
        parts.append(P(t, _flap(730 + int(r.integers(0, 40)), r.uniform(0.9, 1.05)), 0.45))
        t += 1 / 80 * r.uniform(0.8, 1.2)
    while t < 7.0:
        gap = 1 / (80 - (t - 3.0) * 18)
        parts.append(P(t, _flap(760 + int(r.integers(0, 40)), r.uniform(0.9, 1.05)), 0.55))
        t += gap * r.uniform(0.9, 1.1)
    parts.append(P(7.0, _flap(800, 0.8), 1.0))
    return fade(norm(mix(parts)), 2, 30)


@cue("flap_settle", 1, dist=(1, 20), prio=70, desc="Last tile settles: a firm clack with a resonant ring and a low thud.")
def _():
    x = mix([P(0, click(810, 1500, 0.004), 1.0), P(0.0, tone(800, 0.1, 0.03), 0.3), P(0.02, thud(90, 50, 0.2, 0.05), 0.5)])
    return fade(x)


# ----------------------------------------------------------------------------- doors, lifts, relays

@cue("door_slide_open", 1, dist=(2, 25), prio=60, desc="Sliding door opening: recorded metal open, pitched slightly down.")
def _():
    return fade(pitch(rec("metalwood", "door_open_01.ogg"), 0.9), 2, 15)


@cue("door_slide_close", 1, dist=(2, 25), prio=60, desc="Sliding door closing: recorded metal close and a soft seat thud.")
def _():
    return fade(mix([P(0, rec("metalwood", "metal_close_01.ogg"), 0.9), P(0.35, thud(120, 60, 0.1, 0.03), 0.4)]))


@cue("door_hinge_open", 1, dist=(2, 25), prio=60, desc="Hinged door creak: recorded door with a slow open.")
def _():
    return fade(rec("rpg_kenney", "doorOpen_1.ogg"), 3, 40)


@cue("door_hinge_close", 1, dist=(2, 25), prio=60, desc="Hinged door shut: recorded door close and a frame knock.")
def _():
    return fade(mix([P(0, rec("rpg_kenney", "doorClose_1.ogg"), 1.0), P(0.02, thud(100, 50, 0.12, 0.03), 0.4)]))


@cue("door_locked", 1, dist=(2, 20), prio=60, desc="Locked door: recorded lock rattle and a metal knock.")
def _():
    return fade(mix([P(0, rec("rpg80", "lock_02.ogg"), 0.9), P(0.15, rec("metalwood", "metal_hit_03.ogg"), 0.8)]))


@cue("door_pressure_open", 1, dist=(2, 25), prio=65, desc="Pressure door bleeds air as it opens: filtered hiss rising then a seal thump.")
def _():
    n = n_of(1.0)
    hiss = bpf(noise(1.0, 901), 1500, 7000) * np.minimum(t_of(n) / 0.7, 1) * np.exp(-t_of(n) / 0.6)
    return fade(mix([P(0, hiss, 0.6), P(0.6, thud(110, 45, 0.2, 0.05), 0.8), P(0.0, rec("sfx100", "metal_09.ogg"), 0.4)]))


@cue("door_pressure_close", 1, dist=(2, 25), prio=65, desc="Pressure door seals: a short hiss decaying into a clunk.")
def _():
    n = n_of(0.9)
    hiss = bpf(noise(0.9, 902), 1200, 6000) * np.exp(-t_of(n) / 0.25)
    return fade(mix([P(0, hiss, 0.5), P(0.25, thud(130, 55, 0.22, 0.05), 0.9)]))


@cue("wheel_turn", 1, dist=(1, 10), prio=50, desc="Hand wheel turned: recorded metal scrape with a ratchet.")
def _():
    return fade(mix([P(0, rec("sfx100", "metal_04.ogg"), 0.8), P(0, ratchet(950, 6, 0.09, 1800, 0.02, 0.003, 0.3), 1.0)]))


@cue("lift_loop", 1, loop=True, dist=(2, 30), prio=60, desc="Lift cab hum: recorded machine loop with a cable drone, seamless over 2.4 s.")
def _():
    base = np.tile(rec("loops30", "machine_06.ogg", trim=False), 2)[: n_of(2.4 + SEAM)]
    t = t_of(len(base))
    drone = 0.25 * np.sin(2 * np.pi * 55 * t) + 0.12 * np.sin(2 * np.pi * 110 * t)
    return seam(base * 0.5 + drone * 0.4)


@cue("lift_start", 1, dist=(2, 30), prio=60, desc="Lift starts: rising motor whine, a spring twang and a thud.")
def _():
    sec = 1.2
    env = np.minimum(t_of(n_of(sec)) / 0.8, 1) ** 1.2
    x = mix([P(0, sweep(60, 110, sec) * env, 0.5), P(0, rec("metalwood", "metal_spring_01.ogg"), 0.5), P(0.05, thud(70, 35, 0.2, 0.06), 0.4)])
    return fade(x, 2, 20)


@cue("lift_stop", 1, dist=(2, 30), prio=65, desc="Lift stops: a clunk of brake engagement and a sub thud.")
def _():
    return fade(mix([P(0, rec("sfx100", "slam_03.ogg"), 0.9), P(0.02, thud(60, 30, 0.3, 0.08), 0.7)]))


@cue("hatch_open", 1, dist=(2, 20), prio=55, desc="Hatch opens: recorded metal open pitched down, plus a clank.")
def _():
    return fade(mix([P(0, pitch(rec("metalwood", "metal_open_01.ogg"), 0.8), 0.8), P(0.3, rec("sfx100", "metal_11.ogg"), 0.6)]))


@cue("relay_click", 4, dist=(1, 15), prio=50, desc="Relay pull-in: a sharp contact click, a second bounce click and a faint coil ring.")
def _(v):
    s = seeded("relay_click", v)
    x = mix([P(0, click(s, 1800 + 60 * v, 0.003), 1.0), P(0.012, click(s + 1, 1100, 0.003), 0.5),
             P(0.0, tone(360, 0.06, 0.012), 0.12)])
    return fade(x)


@cue("breaker_throw", 1, dist=(1, 15), prio=60, desc="Breaker thrown: metal slam, spring, relay contact and a short buzz.")
def _():
    x = mix([P(0, rec("metalwood", "metal_slam_01.ogg"), 1.0), P(0.04, rec("sfx100", "spring_07.ogg"), 0.4),
             P(0.1, click(960, 1600, 0.003), 0.7), P(0.25, sweep(110, 70, 0.3) * np.exp(-t_of(n_of(0.3)) / 0.12), 0.3)])
    return fade(x)


@cue("fuse_insert", 1, dist=(1, 8), prio=45, desc="Fuse pushed home: small metal tap and a contact click.")
def _():
    return fade(mix([P(0, rec("sfx100", "metal_02.ogg"), 0.8), P(0.08, click(971, 3000, 0.002), 0.6)]))


# ----------------------------------------------------------------------------- Porter

@cue("porter_rail_loop", 1, loop=True, dist=(3, 40), prio=75, desc="Porter on its rail: filtered roller noise amplitude-modulated at wheel rate plus a 90 Hz drive hum, seamless over 4 s.")
def _():
    sec = 4.0 + SEAM
    t = t_of(n_of(sec))
    roll = bpf(noise(sec, 1001), 300, 2600) * (0.6 + 0.4 * np.sin(2 * np.pi * 6.2 * t))
    hum = 0.2 * np.sin(2 * np.pi * 90 * t) + 0.08 * np.sin(2 * np.pi * 180 * t)
    return seam(roll * 0.45 + hum)


@cue("porter_rail_squeal", 3, dist=(3, 40), prio=80, desc="Wheel squeal on the rail: a rising tone with vibrato over band-limited noise.")
def _(v):
    sec = 0.9
    t = t_of(n_of(sec))
    tone_ = np.sin(2 * np.pi * (1900 + 250 * v) * t + 4 * np.sin(2 * np.pi * 6 * t)) * np.minimum(t / 0.05, 1)
    x = tone_ * 0.35 + bpf(noise(sec, 1010 + v), 2000, 6000) * 0.25
    return fade(x * np.exp(-t / 0.7), 3, 60)


@cue("porter_click", 1, dist=(2, 40), prio=95, desc="Single clamp telegraph click: sharp switch-like transient with a metal tick.")
def _():
    return fade(mix([P(0, rec("sfx100", "switch_02.ogg"), 0.9), P(0.0, click(1020, 4000, 0.0025), 0.7)]))


@cue("porter_clamp", 2, dist=(2, 40), prio=90, desc="Clamp closing: a ratchet train and a metal slam.")
def _(v):
    x = mix([P(0, rec("sfx100", f"metal_0{1 + 3 * v}.ogg"), 0.9), P(0.0, ratchet(1030 + v, 6, 0.04, 2000, 0.01, 0.003, 0.5), 1.0),
             P(0.28, thud(80, 40, 0.25, 0.07), 0.6)])
    return fade(x)


@cue("porter_servo", 4, dist=(2, 40), prio=75, desc="Servo whine: short sweep with a gear tick, four pitches.")
def _(v):
    sec = 0.25 + 0.05 * v
    f0 = 650 + 110 * v
    t = t_of(n_of(sec))
    env = np.sin(np.pi * np.clip(t / sec, 0, 1))
    x = sweep(f0, f0 * 1.5, sec) * env * 0.35 + click(seeded("porter_servo", v), 1800, 0.004, sec) * 0.4
    return fade(x, 2, 20)


@cue("porter_tag", 1, dist=(2, 25), prio=80, desc="Stapler-like tag gun: recorded tool knock and a plastic click, quick.")
def _():
    return fade(mix([P(0, rec("rpg80", "lock_03.ogg"), 0.6), P(0.0, click(1050, 3000, 0.003), 0.9), P(0.09, rec("sfx100", "tools_03.ogg"), 0.5)]))


@cue("porter_strain_loop", 1, loop=True, dist=(2, 40), prio=80, desc="Motor under load: a pitched saw slowly modulated in pitch and grit, seamless over 3 s.")
def _():
    sec = 3.0 + SEAM
    base = np.tile(pitch(rec("loops30", "saw.ogg", trim=False), 0.7), 3)[: n_of(sec)]
    t = t_of(len(base))
    mod = base * (0.7 + 0.3 * np.sin(2 * np.pi * 0.6 * t))
    grit = bpf(noise(sec, 1060), 1500, 4000) * 0.12
    return seam(mod * 0.5 + grit)


@cue("porter_die", 1, dist=(2, 40), prio=95, desc="Motor winds down over 6 s: recorded saw slowed by a falling rate curve, plus sparse clicks and a final clunk.")
def _():
    sec = 6.0
    s = np.tile(rec("loops30", "saw.ogg", trim=False), 4)
    rates = np.linspace(1.0, 0.08, n_of(sec))
    y = warp(s, rates)[: n_of(sec)]
    y = y * np.linspace(0.8, 0.05, len(y))
    clicks = ratchet(1070, 9, 0.6, 2400, 0.04, 0.003, 0.3)[: n_of(sec)]
    return fade(mix([P(0, y, 0.7), P(0, np.pad(clicks, (0, max(0, n_of(sec) - len(clicks)))), 1.0), P(5.7, thud(70, 35, 0.3, 0.08), 0.8)]), 2, 30)


@cue("porter_boots", 3, pitch_var=0.06, dist=(1, 18), prio=70, desc="Leather boots knocking on a hard floor: a sub thud, a heel click and a recorded wood step.")
def _(v):
    x = mix([P(0, thud(120 + 10 * v, 50, 0.12, 0.03), 1.0), P(0.0, click(seeded("porter_boots", v), 1600, 0.003), 0.5),
             P(0.02, lpf(rec("steps", f"wood0{v + 1}.ogg"), 1500), 0.4)])
    return fade(x)


# ----------------------------------------------------------------------------- Usher

@cue("usher_roll_loop", 1, loop=True, dist=(2, 30), prio=75, desc="Wheeled attendant rolling on tile: tread noise with a tick at each caster, seamless over 4 s.")
def _():
    sec = 4.0 + SEAM
    t = t_of(n_of(sec))
    roll = bpf(noise(sec, 1101), 1500, 5000) * 0.12 * (0.5 + 0.5 * np.sin(2 * np.pi * 4 * t))
    parts = [P(0, roll)]
    for k in range(16):
        parts.append(P(k * 0.25, click(1110 + k, 2800, 0.003, 0.02), 0.3))
    return seam(mix(parts)[: n_of(sec)] + lpf(noise(sec, 1102), 200) * 0.05)


@cue("usher_hood", 3, dist=(2, 30), prio=70, desc="Optical hood swivels: a short servo sweep and a plastic detent click.")
def _(v):
    sec = 0.3
    x = sweep(480 + 120 * v, 900 + 120 * v, sec) * np.sin(np.pi * np.linspace(0, 1, n_of(sec))) * 0.3
    return fade(mix([P(0, x), P(0.22, click(1130 + v, 2400, 0.003), 0.6)]), 2, 20)


@cue("usher_alert", 1, dist=(2, 40), prio=95, desc="Usher alert: two short synthetic chirps with a soft attack.")
def _():
    return fade(mix([P(0, tone(1400, 0.1, 0.05), 0.5), P(0.16, tone(1900, 0.12, 0.06), 0.5)]), 3, 20)


@cue("usher_grab", 1, dist=(2, 30), prio=95, desc="Usher grabs: recorded metal slam and a sharp burst.")
def _():
    return fade(mix([P(0, rec("sfx100", "metal_09.ogg"), 1.0), P(0.0, rec("sfx100", "slam_04.ogg"), 0.6), P(0.0, burst(1140, 0.2, 800, 4000, 0.05), 0.4)]))


@cue("usher_jam", 1, dist=(2, 30), prio=80, desc="Wheel jammed: pitched recorded saw grinding into a clunk.")
def _():
    s = pitch(rec("loops30", "saw.ogg", trim=False), 0.6)[: n_of(0.8)]
    return fade(mix([P(0, s, 0.5), P(0.75, thud(90, 40, 0.2, 0.06), 0.9)]))


@cue("usher_die", 1, dist=(2, 30), prio=90, desc="Usher powers down: a falling whine over 2.5 s with a final knock.")
def _():
    sec = 2.5
    t = t_of(n_of(sec))
    x = sweep(900, 120, sec) * np.exp(-t / 1.6) * 0.4 + bpf(noise(sec, 1150), 300, 2000) * np.exp(-t / 0.9) * 0.1
    return fade(mix([P(0, x), P(2.3, thud(80, 40, 0.15, 0.05), 0.8)]), 2, 30)


# ----------------------------------------------------------------------------- Orderly

@cue("orderly_crawl_loop", 1, loop=True, dist=(2, 25), prio=75, desc="Ceiling crawler: scratchy band-limited noise pulsed at 12 Hz plus a soft rustle, seamless over 3 s.")
def _():
    sec = 3.0 + SEAM
    t = t_of(n_of(sec))
    scratch = bpf(noise(sec, 1201), 2000, 6000) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 12 * t)))
    rustle = bpf(noise(sec, 1202), 400, 2000) * 0.15
    return seam(scratch * 0.12 + rustle)


@cue("orderly_ear", 3, dist=(2, 25), prio=85, desc="Trumpet swivel: a rising horn-like sweep with a second harmonic and a servo tick.")
def _(v):
    sec = 0.6
    t = t_of(n_of(sec))
    f0 = 360 + 60 * v
    horn = sum(a * np.sin(2 * np.pi * f0 * k * t) for k, a in ((1, 1.0), (2, 0.5), (3, 0.25)))
    env = np.minimum(t / 0.08, 1) * np.sin(np.pi * np.clip(t / sec, 0, 1))
    return fade(mix([P(0, horn * env * 0.2), P(0, bpf(noise(sec, 1210 + v), 800, 3000) * env * 0.1), P(0.5, click(1220 + v, 2000, 0.004), 0.5)]), 3, 30)


@cue("orderly_listen", 1, dist=(2, 25), prio=85, desc="Held inhale: a stretched recorded breath (creature pack) with a rising band of noise, 1.5 s.")
def _():
    b = pitch(rec("creature80", "breath.ogg"), 0.5)[: n_of(1.5)]
    b = np.pad(b, (0, max(0, n_of(1.5) - len(b))))
    swell = bpf(noise(1.5, 1230), 700, 3800) * np.minimum(t_of(n_of(1.5)) / 1.3, 1) ** 2 * 0.2
    return fade(norm(b * 0.6 + swell), 30, 120)


@cue("orderly_tape", 2, dist=(1, 12), prio=60, desc="Restraint tape pulled and torn: recorded paper with a high tear burst and a tape whine.")
def _(v):
    x = mix([P(0, rec("sfx100", f"paper_0{v + 1}.ogg"), 1.0), P(0.05, hpf(burst(1240 + v, 0.45, 2000, 9000, 0.2), 2000), 0.5),
             P(0.0, sweep(900, 1500, 0.4) * np.exp(-t_of(n_of(0.4)) / 0.25), 0.12)])
    return fade(x)


@cue("orderly_drop", 1, dist=(2, 25), prio=70, desc="Orderly drops to the floor: recorded metal fall and a thud.")
def _():
    return fade(mix([P(0, rec("metalwood", "metal_falling_02.ogg"), 1.0), P(0.02, thud(100, 45, 0.2, 0.05), 0.7)]))


@cue("orderly_die", 1, dist=(2, 25), prio=90, desc="Orderly stops: a falling whine over 2 s and a final clunk.")
def _():
    sec = 2.0
    t = t_of(n_of(sec))
    x = sweep(600, 80, sec) * np.exp(-t / 1.0) * 0.35
    return fade(mix([P(0, x), P(1.9, thud(70, 35, 0.3, 0.08), 0.9)]), 2, 30)


# ----------------------------------------------------------------------------- Matron

@cue("matron_servo", 5, dist=(2, 30), prio=70, desc="Matron servo: five short whines at different pitches with a gear tick.")
def _(v):
    sec = 0.22 + 0.04 * v
    f0 = 800 + 90 * v
    t = t_of(n_of(sec))
    env = np.sin(np.pi * np.clip(t / sec, 0, 1))
    x = sweep(f0, f0 * 1.3, sec) * env * 0.3 + click(seeded("matron_servo", v), 2200, 0.004, sec) * 0.35
    return fade(x, 2, 20)


@cue("matron_hum_loop", 1, loop=True, dist=(2, 30), prio=70, desc="Matron gantry hum: 60 Hz with odd harmonics and soft air, seamless over 6 s.")
def _():
    sec = 6.0 + SEAM
    t = t_of(n_of(sec))
    hum = sum(a * np.sin(2 * np.pi * 60 * k * t) for k, a in ((1, 0.3), (3, 0.14), (5, 0.07), (7, 0.03)))
    air = lpf(noise(sec, 1301), 900) * 0.06
    return seam(hum * (0.85 + 0.15 * np.sin(2 * np.pi * 0.2 * t)) + air)


@cue("matron_clasp", 1, dist=(2, 25), prio=85, desc="Surgical clasp closing: recorded metal slam, a lock and a spring.")
def _():
    return fade(mix([P(0, rec("metalwood", "metal_slam_01.ogg"), 1.0), P(0.1, rec("metalwood", "lock_open_01.ogg"), 0.5), P(0.25, rec("sfx100", "spring_03.ogg"), 0.4)]))


@cue("matron_needle", 2, dist=(1, 12), prio=80, desc="Needle advance: a high click with a short air swoosh and a tiny metal tick.")
def _(v):
    x = mix([P(0, click(1400 + v, 5000, 0.002), 0.9), P(0.0, hpf(burst(1410 + v, 0.05, 3000, 9000, 0.02), 3000), 0.5),
             P(0.06, rec("metalwood", f"metal_hit_0{v + 2}.ogg"), 0.3)])
    return fade(x)


@cue("matron_feed_loop", 1, loop=True, dist=(2, 25), prio=65, desc="Feed pump: recorded pump loop (loops30) seamless over 2.3 s.")
def _():
    raw = np.tile(rec("loops30", "pump_01.ogg", trim=False), 2)[: n_of(2.3 + SEAM)]
    return seam(raw * 0.8)


@cue("matron_feed_cut", 1, dist=(2, 25), prio=65, desc="Feed cut: pump winds down and a switch clicks off.")
def _():
    p = rec("loops30", "pump_02.ogg", trim=False)
    rates = np.linspace(1.0, 0.1, n_of(0.9))
    y = warp(p, rates)[: n_of(0.9)] * np.linspace(0.8, 0.0, n_of(0.9))
    return fade(mix([P(0, y, 0.7), P(0.5, rec("ui_kenney", "switch19.wav"), 0.8)]))


@cue("matron_screen", 1, dist=(2, 25), prio=75, desc="Surgical screen swings across: recorded metal open and a machine whirr.")
def _():
    return fade(mix([P(0, rec("metalwood", "metal_open_01.ogg"), 0.9), P(0.0, rec("sfx100", "machine_02.ogg"), 0.4)]))


@cue("matron_vent", 1, dist=(3, 50), prio=90, desc="Air dumped from the rotunda: long filtered hiss with a rush then a low thump.")
def _():
    sec = 2.8
    n = n_of(sec)
    t = t_of(n)
    rush = bpf(noise(sec, 1450), 300, 4000) * (np.minimum(t / 0.1, 1) * np.exp(-t / 1.1))
    return fade(mix([P(0, rush, 0.9), P(0.0, thud(70, 35, 0.4, 0.1), 0.5)]), 5, 60)


@cue("matron_die", 1, dist=(2, 30), prio=90, desc="Matron powers down: the hum sweeps lower over 3 s and clicks off.")
def _():
    sec = 3.0
    t = t_of(n_of(sec))
    x = (np.sin(2 * np.pi * np.cumsum(60 * (0.2 ** (t / sec))) / SR) * 0.4 * np.exp(-t / 2.0)
         + bpf(noise(sec, 1460), 200, 1200) * 0.05 * np.exp(-t / 1.0))
    return fade(mix([P(0, x), P(2.9, click(1470, 1500, 0.003), 0.7)]), 2, 30)


# ----------------------------------------------------------------------------- Captain

@cue("captain_arm", 4, dist=(4, 70), prio=90, desc="Articulated hydraulic arm: recorded heavy machine segment (loops30) with a pneumatic hiss and a sub, four segments.")
def _(v):
    sec = 1.6
    seg = rec_seg("loops30", "machine_11.ogg", 0.4 * v, sec)
    seg = np.pad(seg, (0, max(0, n_of(sec) - len(seg))))[: n_of(sec)]
    t = t_of(len(seg))
    env = np.sin(np.pi * np.clip(t / sec, 0, 1)) ** 0.7
    x = seg * env * 0.7 + bpf(noise(sec, 1500 + v), 600, 3500) * env * 0.12 + thud(55, 30, sec, 0.5, 1510 + v) * 0.6
    return fade(x, 10, 60)


@cue("captain_slam", 3, dist=(4, 80), prio=95, desc="Captain's clamp slams home: sub thud, recorded metal fall and a pneumatic release.")
def _(v):
    x = mix([P(0, thud(45, 24, 0.8, 0.2, 1600 + v), 1.0), P(0.0, rec("metalwood", "metal_falling_01.ogg"), 0.5),
             P(0.0, rec("scifi_kenney", f"explosionCrunch_00{v}.ogg"), 0.5),
             P(0.05, burst(1610 + v, 0.5, 300, 2500, 0.15), 0.35)])
    return fade(x, 2, 40)


@cue("captain_lens_loop", 1, loop=True, dist=(3, 60), prio=80, desc="Rotating signal lens: recorded motor loop (loops30) with a light tonal whine, seamless over 2.7 s.")
def _():
    raw = np.tile(rec("loops30", "machine_09.ogg", trim=False), 2)[: n_of(2.7 + SEAM)]
    t = t_of(len(raw))
    whine = 0.1 * np.sin(2 * np.pi * 1200 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 2.0 * t))
    return seam(raw * 0.5 + whine)


@cue("captain_horn", 1, dist=None, bus="ambience", prio=95, desc="Ship's horn: synthesised low brass-like horn (110 Hz with partials, breath noise, slow attack and release), the only near-musical sound.")
def _():
    sec = 3.2
    n = n_of(sec)
    t = t_of(n)
    f = 110 * (1 + 0.004 * np.sin(2 * np.pi * 5 * t))
    phase = 2 * np.pi * np.cumsum(f) / SR
    horn = sum(a * np.sin(k * phase) for k, a in ((1, 1.0), (2, 0.6), (3, 0.35), (4, 0.22), (5, 0.12), (6, 0.06)))
    env = np.minimum(t / 0.35, 1.0) * np.minimum((sec - t) / 0.6, 1.0)
    breath_ = bpf(noise(sec, 1700), 200, 900) * 0.15
    return fade(norm((horn * env + breath_ * env) * 0.8, 1.0), 5, 80)


@cue("captain_pulse_warn", 1, dist=(4, 60), prio=90, desc="Pulse warning: three soft electronic beeps at 1 kHz.")
def _():
    beeps = [P(k * 0.28, tone(1000, 0.09, 0.05) * np.hanning(n_of(0.09)), 0.6) for k in range(3)]
    return fade(mix(beeps), 3, 30)


@cue("captain_pulse", 1, dist=(4, 80), prio=95, desc="Pulse discharge: low thump, a shock noise burst and a click.")
def _():
    return fade(mix([P(0, thud(55, 28, 0.5, 0.15, 1750), 1.0), P(0.0, burst(1751, 0.3, 500, 6000, 0.06), 0.5), P(0.02, click(1752, 2000, 0.004), 0.5),
                     P(0.0, rec("scifi_kenney", "forceField_000.ogg"), 0.35)]), 2, 30)


@cue("captain_shutter", 1, dist=(4, 60), prio=85, desc="Shutter opens: recorded metal open and a ratchet of its drive.")
def _():
    return fade(mix([P(0, rec("metalwood", "metal_open_01.ogg"), 1.0), P(0.1, ratchet(1770, 8, 0.07, 1500, 0.02, 0.004, 0.25), 1.0), P(0.5, rec("sfx100", "metal_07.ogg"), 0.4)]))


@cue("captain_drive_loop", 1, loop=True, dist=(4, 80), prio=90, desc="Drive machinery: recorded heavy machine (loops30) low-passed with a 50 Hz drive hum, seamless over 4.5 s.")
def _():
    raw = np.tile(rec("loops30", "machine_08.ogg", trim=False), 2)[: n_of(4.5 + SEAM)]
    t = t_of(len(raw))
    return seam(lpf(raw, 700) * 0.7 + 0.2 * np.sin(2 * np.pi * 50 * t))


@cue("captain_drive_cut", 1, dist=(4, 80), prio=85, desc="Drive cut: recorded machine slowed to nothing over 1.2 s, then a thunk.")
def _():
    d = rec("loops30", "machine_08.ogg", trim=False)
    rates = np.linspace(1.0, 0.05, n_of(1.2))
    y = warp(d, rates)[: n_of(1.2)] * np.linspace(0.9, 0.0, n_of(1.2))
    return fade(mix([P(0, y, 0.8), P(1.1, thud(70, 35, 0.25, 0.07, 1780), 0.9)]))


@cue("captain_die", 1, dist=(4, 80), prio=95, desc="Captain powers down: a long winding-down of machine noise and a final heavy thud, 4 s.")
def _():
    sec = 4.0
    d = np.tile(rec("loops30", "machine_11.ogg", trim=False), 3)
    rates = np.linspace(1.0, 0.07, n_of(sec))
    y = warp(d, rates)[: n_of(sec)] * np.linspace(0.9, 0.0, n_of(sec))
    return fade(mix([P(0, lpf(y, 1800), 0.7), P(3.8, thud(50, 25, 0.5, 0.15, 1790), 1.0)]), 3, 40)


# ----------------------------------------------------------------------------- air, breath, body

@cue("air_leak_loop", 1, loop=True, dist=(2, 25), prio=80, desc="Air leak: filtered hiss with slow wobble and sparse crackle, seamless over 4 s.")
def _():
    sec = 4.0 + SEAM
    t = t_of(n_of(sec))
    hiss = bpf(noise(sec, 1801), 2500, 7000) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.3 * t))
    return seam(hiss * 0.25 + bpf(noise(sec, 1802), 4000, 9000) * 0.05)


@cue("air_equalise", 1, dist=(2, 25), prio=75, desc="Pressure equalises: hiss fading out over 3 s after a valve thump.")
def _():
    n = n_of(3.0)
    t = t_of(n)
    hiss = bpf(noise(3.0, 1810), 1500, 6000) * np.exp(-t / 1.0) * np.minimum(t / 0.05, 1)
    return fade(mix([P(0, hiss, 0.6), P(0.0, thud(90, 45, 0.25, 0.06, 1811), 0.7)]), 3, 60)


@cue("valve_turn", 1, dist=(1, 8), prio=55, desc="Valve turned: recorded spring and a wood squeak under a short ratchet.")
def _():
    return fade(mix([P(0, rec("metalwood", "metal_spring_02.ogg"), 0.8), P(0.0, rec("metalwood", "wood_squeak_01.ogg"), 0.5), P(0.1, ratchet(1820, 5, 0.06, 1800, 0.02, 0.003, 0.25), 1.0)]))


@cue("vacuum_muffle_loop", 1, loop=True, bus="voice", dist=None, prio=85, desc="Own breathing and body noise with the helmet muffled: two synthesised breaths and heartbeats, seamless over 5 s.")
def _():
    sec = 5.0 + SEAM
    b = breath(2.5, 1830) * 0.5
    b2 = breath(2.5, 1831) * 0.45
    bodies = mix([P(0, b, 1.0), P(2.5, b2, 1.0)])
    beats = mix([P(0.0, heart(1832), 0.25), P(1.0, heart(1834), 0.25), P(2.5, heart(1836), 0.25), P(3.5, heart(1838), 0.25)])
    x = lpf(addp(bodies * 0.7, beats), 600)
    x = np.pad(x, (0, n_of(sec) - len(x))) if len(x) < n_of(sec) else x[: n_of(sec)]
    return seam(x)


@cue("breath_calm_loop", 1, loop=True, bus="voice", dist=None, prio=60, desc="Calm breathing: synthesised breath cycles of 4 s, seamless over 8 s.")
def _():
    sec = 8.0 + SEAM
    parts = [P(k * 4.0, breath(4.0, 1840 + k, inhale=1.0, depth=0.5), 1.0) for k in range(int(sec / 4.0) + 1)]
    return seam(mix(parts)[: n_of(sec)])


@cue("breath_low_air_loop", 1, loop=True, bus="voice", dist=None, prio=75, desc="Low-air breathing: faster 2 s cycles with a wheeze, seamless over 6 s.")
def _():
    sec = 6.0 + SEAM
    parts = [P(k * 2.0, breath(2.0, 1860 + k, inhale=0.4, depth=0.8) + bpf(noise(2.0, 1870 + k), 1800, 3500) * 0.08, 1.0) for k in range(int(sec / 2.0) + 1)]
    return seam(mix(parts)[: n_of(sec)])


@cue("heartbeat", 1, bus="voice", dist=None, prio=80, desc="Single heartbeat: lub and dub low thuds.")
def _():
    return fade(heart(1880), 2, 30)


@cue("hurt", 3, bus="voice", dist=None, prio=85, desc="Pain grunt: recorded creature hurt samples pitched up, band-limited into a human register (not speech).")
def _(v):
    src = ["hurt_01.ogg", "hurt_03.ogg", "hurt_05.ogg"][v]
    x = pitch(rec("creature80", src), 1.25)
    return fade(bpf(x, 220, 3200) * 1.2, 3, 40)


@cue("choke", 1, bus="voice", dist=None, prio=90, desc="Choking: recorded cough, pitched up and cut short, then a gasp breath.")
def _():
    c = pitch(rec("creature80", "cough_02.ogg"), 1.1)
    return fade(mix([P(0, bpf(c, 250, 3000), 1.0), P(0.5, breath(0.5, 1890, 0.2, 1.0), 0.8)]), 2, 40)


@cue("death", 1, bus="voice", dist=None, prio=100, desc="Last breath: a long synthesised exhale over two slowing heartbeats then silence.")
def _():
    sec = 3.0
    exhale = breath(sec, 1895, inhale=0.1, depth=0.7) * np.linspace(1, 0.0, n_of(sec)) ** 1.5
    return fade(mix([P(0, exhale, 1.0), P(0.7, heart(1896), 0.5), P(1.9, heart(1898), 0.3)]), 2, 500)


# ----------------------------------------------------------------------------- ambience beds (stereo)

BEDS = {
    # name: (seconds, room t60, hum freqs, bed color, band, events [(pattern pack, file pattern, per minute, gain, sweep)], note)
    "amb_cabin": dict(sec=24, t60=1.6, hum=[(50, 0.05)], color="b", band=(40, 900), level=0.14,
                      events=[("rpg_kenney", "creak?.ogg", 2, 0.5)],
                      note="night cabin: low fan hum, creaking wood, soft carpet room"),
    "amb_gate": dict(sec=28, t60=3.0, hum=[(100, 0.05)], color="b", band=(60, 600), level=0.2,
                     events=[("sfx100", "metal_0?.ogg", 3, 0.3)],
                     note="gate hall: distant carousel rumble, far plate rings and fan hum"),
    "amb_workshop": dict(sec=32, t60=2.2, hum=[(60, 0.04)], color="w", band=(150, 2400), level=0.1,
                         events=[("metalwood", "metal_hit_0?.ogg", 6, 0.5), ("loops30", "machine_0?.ogg", 3, 0.3)],
                         note="baggage workshop: metal knocks and a machine running somewhere"),
    "amb_arrivals": dict(sec=30, t60=4.5, hum=[(100, 0.05)], color="p", band=(80, 2000), level=0.12,
                         events=[("flap", "", 4, 0.25)],
                         note="arrivals hall: very large reverberant room, sparse distant flap ticks"),
    "amb_garden": dict(sec=30, t60=2.5, hum=[], color="p", band=(100, 3500), level=0.18, seg=("park", "park_ambience_river.wav", 60.0),
                       events=[("water40", "bubble_0?.ogg", 3, 0.3), ("rustle", "rustle*.flac", 6, 0.35)],
                       note="winter garden: river from the park pack (30 s segment), light drip and leaf whisper"),
    "amb_salon": dict(sec=26, t60=2.8, hum=[(60, 0.02)], color="p", band=(100, 2500), level=0.1,
                      events=[("sfx100", "dishes_0?.ogg", 3, 0.4)],
                      note="empty dining salon: room tone and distant china clinks"),
    "amb_gallery": dict(sec=34, t60=5.0, hum=[(120, 0.02)], color="p", band=(200, 3500), level=0.08, gain=0.6,
                        events=[], note="electrical gallery: airy high room tone and a single hum"),
    "amb_infirmary": dict(sec=30, t60=1.8, hum=[(400, 0.02), (120, 0.04)], color="w", band=(500, 6000), level=0.09,
                          events=[("sfx100", "machine_0?.ogg", 2, 0.25)],
                          note="infirmary: ventilator whine and sterile hiss"),
    "amb_oxygen": dict(sec=24, t60=2.0, hum=[(80, 0.06)], color="w", band=(1200, 5000), level=0.12,
                       events=[("loops30", "pump_0?.ogg", 2, 0.35)],
                       note="oxygen plant: pump cycle and pressurised hiss"),
    "amb_rotunda": dict(sec=36, t60=6.0, hum=[], color="p", band=(60, 1800), level=0.14,
                        events=[("sfx100", "door_0?.ogg", 1, 0.25)],
                        note="surgical rotunda: huge echoing room with a distant door"),
    "amb_cabins": dict(sec=28, t60=1.4, hum=[(50, 0.05), (100, 0.02)], color="b", band=(40, 1200), level=0.13,
                       events=[("metalwood", "metal_hit_0?.ogg", 2, 0.35)],
                       note="passenger cabins: corridor ventilation and pipe knocks"),
    "amb_lifeboat": dict(sec=30, t60=2.2, hum=[], color="p", band=(100, 2600), level=0.14,
                         events=[("metalwood", "metal_sheet_0?.ogg", 2, 0.3)],
                         note="lifeboat gallery: water slapping and a creaking davit"),
    "amb_customs": dict(sec=34, t60=5.5, hum=[(100, 0.04)], color="p", band=(60, 2200), level=0.12,
                        events=[("sfx100", "metal_0?.ogg", 2, 0.3)],
                        note="customs hall: fluorescent buzz and distant clanks in a big hall"),
    "amb_exterior": dict(sec=40, t60=7.0, hum=[], color="b", band=(30, 350), level=0.06, gain=0.25,
                         events=[("metalwood", "wood_cracking_0?.ogg", 1, 0.3)],
                         note="outside the hull: nearly silent, structure-borne creaks only"),
    "amb_tender": dict(sec=32, t60=2.0, hum=[(65, 0.08)], color="p", band=(60, 1600), level=0.14, seg=("park", "park_ambience_wind.wav", 90.0),
                       events=[("loops30", "water_flowing.ogg", 1, 0.25)],
                       note="rescue tender: engine drone, wind and water on the hull"),
}


def _bed_channel(name, spec, ch):
    sec = spec["sec"]
    total = sec + SEAM
    n = n_of(total)
    t = t_of(n)
    if "seg" in spec:
        pack, pat, start = spec["seg"]
        bed = fitn(rec_seg(pack, pat, start + 7.0 * ch, total), n)
        bed = lpf(bed, 6000)
    else:
        bed = bpf(noise(total, 2000 + ch, spec["color"]), spec["band"][0], spec["band"][1])
    bed = bed / (np.abs(bed).max() + 1e-9) * spec["level"]
    mod = 1.0 + 0.25 * np.sin(2 * np.pi * (0.07 + 0.02 * ch) * t + ch)
    out = bed * mod
    for f, a in spec["hum"]:
        out = out + a * np.sin(2 * np.pi * f * t + ch * 0.3)
    parts = []
    r = rng(3000 + ch + sum(map(ord, name)))
    for pack, pat, per_min, g in spec["events"]:
        if pack == "flap":
            files = None
        else:
            files = pick(pack, pat) if pat else None
            CUR_SRC.add(pack)
        count = max(1, int(per_min * total / 60))
        for _k in range(count):
            when = r.uniform(0, total - 1.0)
            if pack == "flap":
                ev = _flap(int(r.integers(0, 6)) + 7000, r.uniform(0.95, 1.05))
            else:
                fl = files[int(r.integers(0, len(files)))]
                ev = _decode(fl).copy()
                ev = trim_sil(ev) if len(ev) < 10 * SR else ev[: 3 * SR]
                ev = pitch(ev, r.uniform(0.9, 1.1))
            parts.append(P(when, ev, g * r.uniform(0.6, 1.0)))
    if parts:
        out = out + fitn(mix(parts), n) * (0.7 if ch == 0 else 0.5)
    out = fitn(room(out, spec["t60"], 0.25, 4000 + ch), n)
    return seam(out[:n])


def _make_bed(name):
    spec = BEDS[name]

    def build():
        return np.stack([_bed_channel(name, spec, 0), _bed_channel(name, spec, 1)])
    return build


for _name, _spec in BEDS.items():
    cue(_name, 1, stereo=True, loop=True, bus="ambience", dist=None, prio=20, gain=_spec.get("gain", 0.8),
        desc=_spec["note"] + "; synthesised room tone and hum, with recorded events where listed; seamless stereo bed")(
        _make_bed(_name))


# ----------------------------------------------------------------------------- distant one-shots

@cue("far_clank", 4, bus="ambience", dist=(10, 90), prio=40, desc="Distant metal clank: recorded metal hit low-passed with a room tail.")
def _(v):
    x = addp(lpf(rec("metalwood", f"metal_hit_0{v + 1}.ogg"), 1100) * 0.9, lpf(rec("metalwood", "metal_falling_01.ogg"), 800) * 0.2 * (v % 2))
    return fade(room(x, 2.5, 0.35, 4100 + v), 2, 60)


@cue("far_door", 3, bus="ambience", dist=(10, 90), prio=40, desc="Distant door: recorded door low-passed with a room tail.")
def _(v):
    x = addp(lpf(rec("sfx100", f"door_0{v % 2 + 1}.ogg"), 900) * 0.9, lpf(rec("sfx100", f"door_close_0{v + 1}.ogg"), 900) * 0.4)
    return fade(room(x, 2.0, 0.4, 4200 + v), 2, 60)


@cue("far_pipe", 3, bus="ambience", dist=(10, 90), prio=40, desc="Distant pipe ring: recorded metal sheet with a resonant tone and a room tail.")
def _(v):
    x = addp(lpf(rec("metalwood", f"metal_sheet_0{v + 2}.ogg"), 1500) * 0.8, tone(180 + 40 * v, 1.2, 0.5) * 0.2)
    return fade(room(x, 3.0, 0.45, 4300 + v), 2, 80)


@cue("hull_groan", 4, bus="ambience", dist=(15, 120), prio=35, desc="Hull groan: a slowed recorded creak with a long low swell.")
def _(v):
    x = pitch(rec("rpg_kenney", f"creak{v % 3 + 1}.ogg"), 0.55)
    x = lpf(x, 350)
    n = len(x)
    return fade(lpf(room(x * np.hanning(n) if n else x, 3.0, 0.5, 4400 + v), 500), 40, 300)


@cue("drip", 3, bus="ambience", dist=(5, 40), prio=40, desc="Water drip: falling-pitch synthetic drop with a small splash and a room tail.")
def _(v):
    sec = 0.18
    t = t_of(n_of(sec))
    drop = sweep(1800 - 200 * v, 700, sec) * np.exp(-t / 0.035)
    splash = pitch(rec("water40", f"bubble_0{v + 1}.ogg"), 1.4) * 0.3
    return fade(room(mix([P(0, drop, 0.9), P(0.12, splash, 0.6)]), 1.2, 0.3, 4500 + v), 1, 30)


# ----------------------------------------------------------------------------- radio, tape, props, bells

@cue("radio_open", 1, bus="voice", dist=None, prio=60, desc="Radio on: recorded switch with a brief static hiss.")
def _():
    return fade(mix([P(0, rec("interface_kenney", "open_001.ogg"), 0.9), P(0.05, bpf(noise(0.25, 4600), 300, 3400) * np.exp(-t_of(n_of(0.25)) / 0.07), 0.5)]))


@cue("radio_close", 1, bus="voice", dist=None, prio=60, desc="Radio off: recorded switch and a hiss tail.")
def _():
    return fade(mix([P(0, rec("interface_kenney", "close_001.ogg"), 0.9), P(0.05, bpf(noise(0.3, 4610), 300, 3400) * np.exp(-t_of(n_of(0.3)) / 0.08), 0.4)]))


@cue("radio_static_loop", 1, loop=True, bus="voice", dist=None, prio=70, desc="Radio static: band-limited hiss with dense crackle, seamless over 6 s.")
def _():
    sec = 6.0 + SEAM
    hiss = bpf(noise(sec, 4620), 300, 3400) * 0.18
    crk = np.zeros(n_of(sec))
    r = rng(4621)
    idx = r.integers(0, len(crk) - 50, size=int(sec * 45))
    crk[idx] = r.uniform(0.3, 1.0, size=len(idx))
    return seam(hiss + hpf(bpf(crk * 3, 800, 4000), 200) * 0.2)


@cue("radio_bed_loop", 1, loop=True, bus="voice", dist=None, prio=65, desc="Radio bed: a 60 Hz set hum under a low band-limited noise, seamless over 6 s.")
def _():
    sec = 6.0 + SEAM
    t = t_of(n_of(sec))
    x = 0.12 * np.sin(2 * np.pi * 60 * t) + 0.05 * np.sin(2 * np.pi * 120 * t) + bpf(noise(sec, 4630), 200, 2500) * 0.07
    return seam(x)


@cue("tape_start", 1, bus="voice", dist=None, prio=60, desc="Tape deck starts: reel spin-up, a clunk and a head hiss.")
def _():
    sec = 1.0
    t = t_of(n_of(sec))
    spin = sweep(90, 160, sec) * np.minimum(t / 0.7, 1) * 0.3
    return fade(mix([P(0, spin), P(0.05, click(4640, 1200, 0.005), 0.6), P(0.2, bpf(noise(sec, 4641), 2000, 8000) * 0.08, 1.0)]), 2, 40)


@cue("tape_stop", 1, bus="voice", dist=None, prio=60, desc="Tape deck stops: spin decays with a clunk.")
def _():
    sec = 0.8
    t = t_of(n_of(sec))
    spin = sweep(160, 70, sec) * np.exp(-t / 0.3) * 0.3
    return fade(mix([P(0, spin), P(0.5, click(4650, 1000, 0.006), 0.8)]), 2, 40)


@cue("tape_bed_loop", 1, loop=True, bus="voice", dist=None, prio=60, desc="Tape bed: tape-head hiss with motor hum and slow wow, seamless over 8 s.")
def _():
    sec = 8.0 + SEAM
    t = t_of(n_of(sec))
    wow = 1 + 0.01 * np.sin(2 * np.pi * 0.8 * t)
    motor = 0.1 * np.sin(2 * np.pi * 90 * t * wow)
    hiss = bpf(noise(sec, 4660), 2000, 8000) * 0.05
    return seam(motor + hiss)


@cue("fork_drop", 1, dist=(1, 12), prio=40, desc="Fork falls on china: recorded dish clatter and a metal ring.")
def _():
    return fade(mix([P(0, rec("sfx100", "dishes_01.ogg"), 1.0), P(0.04, rec("sfx100", "metal_06.ogg"), 0.5)]))


@cue("cutlery", 4, dist=(1, 12), prio=35, desc="Cutlery set down: recorded dish clinks, four variants.")
def _(v):
    return fade(rec("sfx100", ["dishes_02.ogg", "dishes_03.ogg", "dishes_04.ogg", "dishes_01.ogg"][v]))


@cue("plate", 2, dist=(1, 12), prio=35, desc="Plate set down: recorded pottery tap, two variants.")
def _(v):
    return fade(rec("sfx100", ["pot_01.ogg", "pot_02.ogg"][v]))


@cue("blanket", 2, dist=(1, 8), prio=30, desc="Blanket moved: recorded heavy cloth (rpg_art) with a swish layer from the swishes pack.")
def _(v):
    return fade(norm(addp(rec("rpg_art", "cloth-heavy.wav"), 0.5 * rec("swishes", f"swish-{4 + 4 * v}.wav"))))


@cue("crowd_murmur_loop", 1, loop=True, bus="ambience", dist=None, prio=30, desc="(Not built: no clean CC0 crowd recording was found in the approved sources.)")
def _():
    raise RuntimeError("crowd_murmur_loop: no approved CC0 crowd recording; not built")


@cue("pa_chime", 1, bus="ambience", dist=None, prio=60, desc="Soft two-note liner chime: a recorded Kenney bong, then the same bong pitched down for the second note.")
def _():
    b = rec("interface_kenney", "bong_001.ogg")
    return fade(mix([P(0, b, 0.7), P(0.4, pitch(b, 0.75), 0.6)]), 3, 30)


@cue("bell_ring", 1, bus="ambience", dist=(5, 120), prio=85, desc="Brass departure bell: recorded bell with a heavier bell struck in the same frame.")
def _():
    return mix([P(0, rec("bell", "bell_ding1.wav"), 1.0), P(0.0, rec("sfx100", "bell_03.ogg"), 0.5)])


@cue("bell_rope", 1, dist=(2, 25), prio=65, desc="Bell pulled by hand: rope chain rattle and a soft thud.")
def _():
    return fade(mix([P(0, rec("rpg80", "chain_02.ogg"), 1.0), P(0.3, thud(90, 50, 0.2, 0.06, 4800), 0.5)]))


@cue("tender_dock", 1, dist=(5, 90), prio=80, desc="Tender docks: recorded metal slam, a clamp drop and a hiss of equalising air.")
def _():
    x = mix([P(0, rec("sfx100", "metal_04.ogg"), 0.8), P(0.0, rec("sfx100", "slam_06.ogg"), 0.8), P(0.3, bpf(noise(1.2, 4810), 1200, 5000) * np.exp(-t_of(n_of(1.2)) / 0.4), 0.3)])
    return fade(x, 2, 40)


@cue("fan_loop", 1, loop=True, dist=(2, 20), prio=40, desc="Fan: filtered blade whoosh amplitude-modulated at 9 Hz over a 100 Hz motor hum, seamless over 6 s.")
def _():
    sec = 6.0 + SEAM
    t = t_of(n_of(sec))
    whoosh = lpf(noise(sec, 4820), 1800) * (0.7 + 0.3 * np.sin(2 * np.pi * 9 * t))
    return seam(whoosh * 0.2 + 0.06 * np.sin(2 * np.pi * 100 * t))


@cue("pump_loop", 1, loop=True, dist=(2, 20), prio=45, desc="Pump: recorded pump loop (loops30) seamless over 2 s.")
def _():
    raw = np.tile(rec("loops30", "pump_02.ogg", trim=False), 2)[: n_of(2.0 + SEAM)]
    return seam(raw * 0.8)


@cue("transformer_loop", 1, loop=True, dist=(2, 20), prio=45, desc="Transformer: 100 Hz hum with odd harmonics and sparse crackle, seamless over 4 s.")
def _():
    sec = 4.0 + SEAM
    t = t_of(n_of(sec))
    hum = sum(a * np.sin(2 * np.pi * 100 * k * t) for k, a in ((1, 0.25), (3, 0.12), (5, 0.05)))
    crk = bpf(noise(sec, 4830), 2000, 6000) * 0.03
    return seam(hum + crk)


@cue("wheel_seam", 1, dist=(1, 8), prio=50, desc="A single luggage wheel catching on a seam: a plastic click, rubber thud and a ring, quieter than carousel_seam.")
def _():
    return fade(mix([P(0, _catch(4840, 1.2), 0.7), P(0.02, click(4843, 2200, 0.003), 0.5)]), 1, 20)


# ----------------------------------------------------------------------------- expected names

EXPECTED = {
    "step_rubber": 5, "step_metal": 5, "step_carpet": 5, "step_tile": 5, "step_grate": 5, "step_wet": 5, "land": 1, "cloth_move": 4,
    "bolt_fire": 3, "bolt_impact_metal": 3, "bolt_impact_soft": 2, "bolt_pin": 1, "bolt_dry": 1, "bolt_mag_out": 1,
    "bolt_mag_in": 1, "bolt_rack": 1, "spool_reel": 1, "flare_fire": 2, "flare_burn_loop": 1, "flare_land": 1,
    "flare_open": 1, "flare_load": 1, "flare_dry": 1, "cutter_start": 1, "cutter_loop": 1, "cutter_cut_loop": 1,
    "cutter_stop": 1, "cutter_empty": 1, "bypass_connect": 1, "equip": 3, "mod_fit": 1, "mod_remove": 1,
    "case_open": 1, "case_close": 1, "case_latch": 1, "item_pick": 3, "item_drop": 3, "item_rotate": 1, "ui_tick": 1,
    "ui_tab": 1, "ui_deny": 1, "medkit_use": 1, "tag_tear": 1, "tag_attach": 1, "paper": 3, "pickup": 3,
    "carousel_loop": 1, "carousel_seam": 3, "carousel_stop": 1, "carousel_start": 1, "lever_throw": 2, "lever_return": 1,
    "trolley_roll_loop": 1, "trolley_impact": 1, "cable_release": 1, "dynamo_crank_loop": 1,
    "flap_tick": 6, "flap_run_loop": 1, "flap_storm": 1, "flap_settle": 1,
    "door_slide_open": 1, "door_slide_close": 1, "door_hinge_open": 1, "door_hinge_close": 1, "door_locked": 1,
    "door_pressure_open": 1, "door_pressure_close": 1, "wheel_turn": 1, "lift_loop": 1, "lift_start": 1, "lift_stop": 1,
    "hatch_open": 1, "relay_click": 4, "breaker_throw": 1, "fuse_insert": 1,
    "porter_rail_loop": 1, "porter_rail_squeal": 3, "porter_click": 1, "porter_clamp": 2, "porter_servo": 4,
    "porter_tag": 1, "porter_strain_loop": 1, "porter_die": 1, "porter_boots": 3,
    "usher_roll_loop": 1, "usher_hood": 3, "usher_alert": 1, "usher_grab": 1, "usher_jam": 1, "usher_die": 1,
    "orderly_crawl_loop": 1, "orderly_ear": 3, "orderly_listen": 1, "orderly_tape": 2, "orderly_drop": 1, "orderly_die": 1,
    "matron_servo": 5, "matron_hum_loop": 1, "matron_clasp": 1, "matron_needle": 2, "matron_feed_loop": 1,
    "matron_feed_cut": 1, "matron_screen": 1, "matron_vent": 1, "matron_die": 1,
    "captain_arm": 4, "captain_slam": 3, "captain_lens_loop": 1, "captain_horn": 1, "captain_pulse_warn": 1,
    "captain_pulse": 1, "captain_shutter": 1, "captain_drive_loop": 1, "captain_drive_cut": 1, "captain_die": 1,
    "air_leak_loop": 1, "air_equalise": 1, "valve_turn": 1, "vacuum_muffle_loop": 1, "breath_calm_loop": 1,
    "breath_low_air_loop": 1, "heartbeat": 1, "hurt": 3, "choke": 1, "death": 1,
    "amb_cabin": 1, "amb_gate": 1, "amb_workshop": 1, "amb_arrivals": 1, "amb_garden": 1, "amb_salon": 1, "amb_gallery": 1,
    "amb_infirmary": 1, "amb_oxygen": 1, "amb_rotunda": 1, "amb_cabins": 1, "amb_lifeboat": 1, "amb_customs": 1,
    "amb_exterior": 1, "amb_tender": 1,
    "far_clank": 4, "far_door": 3, "far_pipe": 3, "hull_groan": 4, "drip": 3,
    "radio_open": 1, "radio_close": 1, "radio_static_loop": 1, "radio_bed_loop": 1, "tape_start": 1, "tape_stop": 1,
    "tape_bed_loop": 1, "fork_drop": 1, "cutlery": 4, "pa_chime": 1, "bell_ring": 1, "bell_rope": 1, "tender_dock": 1,
    "fan_loop": 1, "pump_loop": 1, "transformer_loop": 1, "plate": 2, "blanket": 2, "wheel_seam": 1,
}
NOT_BUILT = {"crowd_murmur_loop"}


def files_for(c):
    return [f"{c['name']}.ogg"] if c["n"] == 1 else [f"{c['name']}_{i + 1}.ogg" for i in range(c["n"])]


def build_one(c, out_dir, log):
    CUR_SRC.clear()
    outs = []
    for v in range(c["n"]):
        x = c["fn"](v) if c["n"] > 1 else c["fn"]()
        x = np.asarray(x, dtype=np.float64)
        if not np.all(np.isfinite(x)):
            raise RuntimeError(f"{c['name']} variant {v}: non-finite samples")
        path = os.path.join(out_dir, files_for(c)[v])
        write_ogg(path, x)
        outs.append(os.path.basename(path))
    used = sorted(CUR_SRC)
    log.append((c["name"], outs, used))
    return outs


def main(argv):
    if "--measure" in argv:
        measure()
        return
    only = []
    if "--only" in argv:
        only = argv[argv.index("--only") + 1:]
    selected = [c for c in CUES if not only or any(c["name"].startswith(p) for p in only)]
    os.makedirs(OUT, exist_ok=True)
    log = []
    for c in selected:
        if c["name"] in NOT_BUILT:
            continue
        build_one(c, OUT, log)
    names = {c["name"] for c in CUES}
    missing = sorted(set(EXPECTED) - names - NOT_BUILT)
    if missing:
        raise SystemExit(f"recipes missing for: {missing}")
    if only:
        print(f"built {len(log)} cues (partial run; json not rewritten)")
        return
    table = {}
    built = {c["name"]: c for c in CUES}
    for name in sorted(EXPECTED):
        if name in NOT_BUILT:
            continue
        c = built[name]
        table[name] = dict(files=files_for(c), gain=c["gain"], pitch_var=c["pitch_var"], loop=c["loop"],
                           min_dist=c["dist"][0] if c["dist"] else None, max_dist=c["dist"][1] if c["dist"] else None,
                           bus=c["bus"], priority=c["prio"])
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    with open(DATA, "w", encoding="utf8", newline="\n") as f:
        json.dump(table, f, indent=1)
        f.write("\n")
    write_provenance(log, selected)
    total = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT) if f.endswith(".ogg"))
    print(f"{len(table)} sound names, {sum(len(v['files']) for v in table.values())} files, {total / 1e6:.2f} MB")


def write_provenance(log, selected):
    rows = json.load(open(PROV, encoding="utf8"))
    sources = [r for r in rows if r["kind"] == "source"]
    by_src = {r["id"]: [] for r in sources}
    authored = []
    desc = {c["name"]: c["desc"] for c in selected}
    for name, outs, used in log:
        for s in used:
            if s in by_src:
                by_src[s].extend(outs)
        digests = {o: hashlib.sha256(open(os.path.join(OUT, o), "rb").read()).hexdigest() for o in outs}
        authored.append(dict(kind="authored", id=name, title=name, creator="HEADCOUNT project",
                             url="", license="Made for HEADCOUNT from the CC0 recordings listed in `sources` (or from synthesis)",
                             license_url="", downloaded=None, sha256=digests, files=outs,
                             changes=desc.get(name, ""), sources=used, credit_required=False))
    for r in sources:
        r["files"] = sorted(set(by_src[r["id"]]))
        r["changes"] = ("Recordings resampled, trimmed, filtered, pitched and layered by tools/build_sounds.py; "
                        f"used by {len(r['files'])} output files.") if r["files"] else "Downloaded; not used by any output file."
    rows = sources + authored
    with open(PROV, "w", encoding="utf8", newline="\n") as f:
        json.dump(rows, f, indent=1, ensure_ascii=False)
        f.write("\n")


# ----------------------------------------------------------------------------- measurement

SPECTRA = [
    "step_metal_1", "step_tile_1", "bolt_fire_1", "bolt_pin", "carousel_loop", "carousel_seam_1", "flap_tick_1",
    "flap_run_loop", "flap_storm", "porter_click", "porter_rail_loop", "porter_die", "captain_horn", "captain_slam_1",
    "lift_loop", "matron_hum_loop", "amb_cabin", "usher_roll_loop", "radio_static_loop", "orderly_listen",
]


def _probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                          "stream=sample_rate,channels,codec_name", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    st = json.loads(out)["streams"][0]
    return int(st["sample_rate"]), int(st["channels"]), st["codec_name"]


def _decode_all(path, ch):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").astype(np.float64).reshape(-1, ch).T


def _spectrum_png(x, path, title):
    from PIL import Image, ImageDraw
    mono = x.mean(axis=0)
    win, hop = 1024, 256
    frames = max(1, (len(mono) - win) // hop)
    idx = np.arange(win)[None, :] + hop * np.arange(frames)[:, None]
    mag = np.abs(np.fft.rfft(mono[idx] * np.hanning(win)[None, :], axis=1)) + 1e-9
    db = np.clip((20 * np.log10(mag / mag.max()) + 90) / 90, 0, 1)
    gray = Image.fromarray((db.T[::-1] * 255).astype(np.uint8))
    h, w = 150, max(160, min(900, frames))
    gray = gray.resize((w, h))
    z = np.asarray(gray).astype(np.float64) / 255.0
    rgb = np.stack([np.clip(z * 1.6, 0, 1), np.clip((z - 0.35) * 1.8, 0, 1), np.clip(z * 0.5, 0, 1)], axis=2)
    img = Image.new("RGB", (w + 40, h + 22), (16, 16, 20))
    img.paste(Image.fromarray((rgb * 255).astype(np.uint8)), (40, 22))
    d = ImageDraw.Draw(img)
    d.text((4, 4), title[:60], fill=(230, 230, 230))
    d.text((4, 22), "24k", fill=(170, 170, 170))
    d.text((4, h + 8), "0 Hz", fill=(170, 170, 170))
    return img


def measure():
    from PIL import Image, ImageDraw
    table = json.load(open(DATA, encoding="utf8"))
    names = {}
    for name, row in table.items():
        for f in row["files"]:
            names[f] = (name, row)
    rows = []
    lines = [f"HEADCOUNT sound report, {datetime.date.today().isoformat()}",
             "Measured by tools/build_sounds.py --measure from the shipped .ogg files. Nothing here was listened to.",
             "columns: file | ch | rate | duration s | peak dBFS | RMS dBFS | centroid Hz | edge ratio | loop | note",
             "edge ratio = |first - last sample| over median sample step (loops: the seam; one-shots: start and end)", ""]
    worst = []
    for f in sorted(names):
        name, row = names[f]
        path = os.path.join(OUT, f)
        rate, ch, codec = _probe(path)
        x = _decode_all(path, ch)
        m = x.mean(axis=0)
        n = m.shape[0]
        peak = np.abs(x).max()
        rms = np.sqrt((x ** 2).mean())
        spec = np.abs(np.fft.rfft(m * np.hanning(n))) ** 2
        fr = np.fft.rfftfreq(n, 1 / SR)
        centroid = float((fr * spec).sum() / max(spec.sum(), 1e-12))
        step = np.percentile(np.abs(np.diff(m)), 99) + 1e-12
        if row["loop"]:
            seam_j = abs(m[0] - m[-1]) / step
            note = "loop"
        else:
            seam_j = max(abs(m[0]), abs(m[-1])) / max(np.abs(m).max(), 1e-12)
            note = "one-shot (edge: fraction of peak)"
        line = (f"{f:<28} {ch} {rate} {n / SR:7.3f} {20 * np.log10(peak + 1e-12):7.2f} {20 * np.log10(rms + 1e-12):7.2f} "
                f"{centroid:8.0f} {seam_j:8.3f} {str(row['loop']):5} {note}")
        lines.append(line)
        rows.append((f, n / SR, rate, ch, seam_j, row["loop"], peak))
        if rate != SR or codec != "vorbis":
            lines.append(f"  !! {f}: rate {rate} codec {codec}")
    bad = [r for r in rows if r[2] != SR or r[3] not in (1, 2)]
    lines.append("")
    lines.append(f"{len(rows)} files; total duration {sum(r[1] for r in rows):.1f} s")
    lines.append(f"loops: {sum(1 for r in rows if r[5])}; max loop seam edge ratio "
                 f"{max([r[4] for r in rows if r[5]] or [0]):.3f}")
    lines.append(f"files outside 48 kHz or not mono/stereo: {len(bad)}")
    os.makedirs(EVID, exist_ok=True)
    open(os.path.join(EVID, "sounds_report.txt"), "w", encoding="utf8", newline="\n").write("\n".join(lines) + "\n")
    sheet_dir = os.path.join(EVID, "sounds_spectra")
    os.makedirs(sheet_dir, exist_ok=True)
    picked = []
    for key in SPECTRA:
        for f in sorted(names):
            if os.path.splitext(f)[0] == key:
                picked.append(f)
                break
    for k in range(0, len(picked), 5):
        group = picked[k:k + 5]
        panels = []
        for f in group:
            path = os.path.join(OUT, f)
            rate, ch, _ = _probe(path)
            x = _decode_all(path, ch)
            panels.append(_spectrum_png(x, path, f))
        W = max(p.width for p in panels)
        H = sum(p.height + 6 for p in panels)
        sheet = Image.new("RGB", (W, H), (0, 0, 0))
        y = 0
        for p in panels:
            sheet.paste(p, (0, y))
            y += p.height + 6
        sheet.save(os.path.join(sheet_dir, f"sheet_{k // 5 + 1:02d}.png"))
    print(f"report: {len(rows)} files; spectrogram sheets: {len(picked)} sounds")


if __name__ == "__main__":
    main(sys.argv[1:])
