"""Mix the score of a recorded run into sound and join it to the picture.

python tools/soundtrack.py run.mp4 out.mp4      (reads run.mp4.score)
The room's echo and the muffling behind walls are not in it; loudness, distance and direction are.
"""
import collections, json, subprocess, sys, wave
import numpy as np
SR = 44100
src, out = sys.argv[1:3]
bank = json.load(open("assets/data/sounds.json", encoding="utf8"))
cache = {}
def data(f):
    if f not in cache:
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "assets/sounds/" + f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
        cache[f] = np.frombuffer(raw, np.float32)
    return cache[f]
def sides(pan):
    a = (np.asarray(pan, np.float32) + 1) * np.pi / 4
    return np.cos(a), np.sin(a)
shots, loops, end = [], collections.defaultdict(list), 0.0
for l in open(src + ".score", encoding="utf8"):
    p = l.split()
    end = max(end, float(p[1]))
    if p[0] == "p": shots.append((float(p[1]), p[2], *map(float, p[3:6]), int(p[7])))
    else: loops[p[2]].append((float(p[1]), *map(float, p[3:6])))
mix = np.zeros((int((end + 4) * SR), 2), np.float32)
for t, name, amp, pan, rate, r in shots:
    f = bank[name]["files"]; d = data(f[r])
    if abs(rate - 1) > .004: d = np.interp(np.arange(0, len(d) - 1, rate), np.arange(len(d)), d).astype(np.float32)
    i = int(t * SR); n = min(len(d), len(mix) - i); a, b = sides(pan)
    mix[i:i + n, 0] += d[:n] * amp * a; mix[i:i + n, 1] += d[:n] * amp * b
for key, v in loops.items():
    name = key.rsplit("/", 1)[1]; d = data(bank[name]["files"][0]); v = np.array(v, np.float32)
    cuts = np.where(np.diff(v[:, 0]) > .2)[0] + 1
    for s in np.split(v, cuts):
        # In pieces, so that a loop that lasts the whole game does not need the whole game's memory at once.
        phase = 0.0
        for k in range(0, len(s), 600):
            q = s[k:k + 601]
            if len(q) < 2: continue
            i, n = int(q[0, 0] * SR), int((q[-1, 0] - q[0, 0]) * SR); x = q[0, 0] + np.arange(n) / SR
            rate = np.interp(x, q[:, 0], q[:, 3]); at = phase + np.cumsum(rate); phase = float(at[-1]) if n else phase
            if q[:, 1].max() < .002: continue
            w = d[(at % len(d)).astype(np.int64)] * np.interp(x, q[:, 0], q[:, 1]); a, b = sides(np.interp(x, q[:, 0], q[:, 2]))
            mix[i:i + n, 0] += w * a; mix[i:i + n, 1] += w * b
peak = np.abs(mix).max(); rms = float(np.sqrt((mix ** 2).mean()))
print(f"{len(shots)} sounds, {len(loops)} loops, {end:.0f} s, peak {peak:.2f}, rms {20 * np.log10(rms + 1e-9):.1f} dB")
mix = np.tanh(mix * .9)
with wave.open(out + ".wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32000).astype("<i2").tobytes())
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", out + ".wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out], check=True)
