"""Where the game is too loud, and what makes it so.

headcount.exe score run.score ch1 ch5; python tools/loudness.py run.score
For every sound: how often, its loudest peak and mean level as heard; then the tenths of a second whose peaks add up past
full scale, which the sound card would clip."""
import collections, json, subprocess, sys
import numpy as np
SR = 16000
bank = json.load(open("assets/data/sounds.json", encoding="utf8")); cache = {}
def env(f):
    if f not in cache:
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "assets/sounds/" + f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
        a = np.frombuffer(raw, np.float32); n = SR // 10; a = np.pad(a, (0, -len(a) % n)).reshape(-1, n)
        cache[f] = (np.abs(a).max(1), np.sqrt((a ** 2).mean(1)))
    return cache[f]
tenths = collections.defaultdict(lambda: collections.defaultdict(float)); power = collections.defaultdict(lambda: collections.defaultdict(float)); count = collections.Counter()
for l in open(sys.argv[1], encoding="utf8"):
    p = l.split(); t = int(float(p[1]) * 10)
    if p[0] == "p":
        row = bank[p[2]]; k = int(p[7]); amp = float(p[3]); pk, rm = env(row["files"][k]); count[p[2]] += 1
        for i in range(len(pk)): tenths[t + i][p[2]] = max(tenths[t + i][p[2]], pk[i] * amp); power[t + i][p[2]] = max(power[t + i][p[2]], rm[i] * amp)
    else:
        name = p[2].rsplit("/", 1)[1]; pk, rm = env(bank[name]["files"][0]); a = float(p[3])
        tenths[t][name] = max(tenths[t][name], pk[t % len(pk)] * a); power[t][name] = max(power[t][name], rm[t % len(rm)] * a)
db = lambda x: 20 * np.log10(max(x, 1e-6))
top, mean = collections.defaultdict(float), collections.defaultdict(list)
for t in tenths:
    for n, v in tenths[t].items(): top[n] = max(top[n], v); mean[n].append(power[t][n])
for n in sorted(top, key=lambda n: -np.mean(mean[n])): print(f"{n:22} x{count[n]:<4} {len(mean[n]) / 10:7.1f} s  peak {db(top[n]):6.1f}  level {db(np.mean(mean[n])):6.1f}")
tot = np.array([db(np.sqrt(sum(v * v for v in power[t].values()))) for t in sorted(power)])
print("level by tenth: median %.1f  p95 %.1f  max %.1f  p5 %.1f" % (np.median(tot), np.percentile(tot, 95), tot.max(), np.percentile(tot, 5)))
over = [t for t in sorted(tenths) if sum(tenths[t].values()) > 1.0]
print(len(over), "tenths could clip"); who = collections.Counter(n for t in over for n, v in tenths[t].items() if v > .3); print(who.most_common(14))
