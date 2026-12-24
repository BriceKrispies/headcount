"""Mara Vale, passenger services chief: reference 03."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from people import *

TONE = (.520, .365, .272)


def sculpt():
    s = Sculpt("female")
    # Nose: broader wings, a rounder and lower tip, a softer bridge.
    s.push((0, -.1675, 1.503), (.010, .012, .010), (0, .0010, -.0024), False); s.swell((0, -.160, 1.502), (.009, .012, .008), .0005, False); s.push((.0150, -.145, 1.499), (.0065, .014, .008), (.0020, -.0004, 0)); s.swell((.013, -.150, 1.500), (.006, .010, .006), .0004); s.push((0, -.150, 1.525), (.007, .02, .014), (0, .0012, 0), False)
    # Fuller lips.
    s.push((0, -.153, 1.4745), (.017, .012, .0055), (0, -.0014, .0004), False); s.push((0, -.152, 1.4610), (.015, .012, .0055), (0, -.0014, -.0008), False)
    # Cheekbones, fuller lower cheeks and the beginning of jowls.
    s.push((.052, -.100, 1.515), (.016, .03, .012), (.0022, -.0016, 0)); s.swell((.042, -.108, 1.478), (.018, .03, .017), .0004); s.push((.050, -.092, 1.482), (.012, .03, .014), (-.0026, .0008, 0)); s.swell((.043, -.088, 1.447), (.012, .03, .008), .0012); s.push((.048, -.095, 1.474), (.013, .03, .013), (-.0030, .0012, 0)); s.push((.050, -.070, 1.452), (.016, .03, .008), (.0012, 0, -.0008)); s.swell((0, -.120, 1.425), (.030, .035, .010), .0014, False)
    # Heavier outer lids, slightly larger eyes, soft bags beneath.
    s.scale((.0329, -.1209, 1.5344), (.020, .03, .013), (1.05, 1, 1.08)); s.push((.043, -.120, 1.5490), (.011, .02, .006), (0, -.0016, -.0022)); s.swell((.031, -.127, 1.5225), (.013, .02, .0048), .0013)
    # Folds with real volume: nose to mouth, mouth to jaw, under the bags.
    s.crease([(.0185, 1.4985), (.0235, 1.4915), (.0285, 1.4815), (.0315, 1.4715)], .0036, .0011, .75, (1, 0, .35)); s.crease([(.0285, 1.4610), (.0300, 1.4550), (.0300, 1.4480)], .0022, .0004, .6, (1, 0, 0)); s.crease([(.0190, 1.5265), (.0240, 1.5195), (.0310, 1.5160), (.0390, 1.5165)], .0026, .0006, .8, (0, 0, 1))
    return s


def fine_lines():
    s = Sculpt("female"); r = np.random.RandomState(4)
    for z, d in ((1.5735, .00022), (1.5815, .00026), (1.5905, .00020)):
        s.crease([(x, z + .0012 * math.sin(x * 90 + z * 900) - 6 * x * x * .35) for x in np.linspace(-.040, .040, 9)], .00075, d, .5, None, False, .8)
    for x, a in ((.0048, .3), (.0072, -.4)): s.crease([(x + a * .0012, 1.5490), (x, 1.5560), (x + .0008, 1.5630)], .0008, .00026, .5)
    for a, l in ((24, .013), (6, .015), (-12, .014), (-30, .010)): t = math.radians(a); s.crease([(.0515 + math.cos(t) * l * k, 1.5345 + .0012 * a / 24 + math.sin(t) * l * k - .0010 * k * k) for k in (0, .33, .66, 1)], .00055, .00022, .6)
    for i in range(6): z = 1.5262 - i * .0019; s.crease([(.021 + .0012 * i, z + .0006), (.030, z - .0016 - .0002 * i), (.041 - .0008 * i, z + .0002)], .00045, .00010, .5)
    for i in range(5): x = .003 + i * .0044; s.crease([(x, 1.4790 - i * .0006), (x * 1.06, 1.4835 - i * .0006)], .0005, .00011, .4)
    for z in (1.400, 1.385): s.crease([(x, z + 9 * x * x * .4) for x in np.linspace(-.035, .035, 7)], .0011, .00035, .5, None, False)
    return s


def body(): return Body("female", sculpt(), height=1.655, lift=.028)


BUN = unit(A(0, .95, .26))       # where the hair is gathered and tied: the back of the crown


def line(P):
    """Mara's own hairline: metres above it at base-body points. A low point in the middle, temples drawn back, and nowhere straight."""
    return hairline(P, recede=.0130, side=-.004) + ramp(-P[:, 1], .05, .09) * (.0085 * np.exp(-((P[:, 0] - .004) / .015) ** 2) - .0015) + .0032 * vnoise(P * A(1, .4, .4), 85, 31) + .0018 * vnoise(P * A(1, .4, .4), 230, 32)


def volume(d):
    """Depth of Mara's hair over the skull by direction: full at the crown, close at the temples and nape."""
    up, back, side = d[:, 2], d[:, 1], np.abs(d[:, 0]); return .010 + .009 * ramp(up, -.1, .75) + .012 * ramp(back, -.35, .6) * ramp(up, -.95, -.2) - .006 * side


def strand_texture(name, dark=(.125, .092, .073), grey=(.370, .345, .315), res=512, seed=2):
    """Hair from root (v = 0) to tip (v = 1), dark where it leaves the head. Left half: plain. Right half: greying.
    Dull, and part metal, which stands for the little light such dark hair throws back: with a plain surface's sheen it turns grey under a lamp."""
    r = np.random.RandomState(seed); y, x = np.mgrid[0:res * 2, 0:res]; v = y / (res * 2 - 1.0); col = np.zeros((res * 2, res, 3)); h = np.full((res * 2, res), -1.0); n = 170
    for layer in range(3):
        wander = 1.6 * np.sin(2 * np.pi * (v + r.rand())) + .8 * np.sin(2 * np.pi * (3 * v + r.rand())); c = (x + wander + layer * 4) / res * n; i = np.floor(c).astype(int) % n; f = c - np.floor(c); g = r.rand(n) < np.where(np.arange(n) < n // 2, .01, .40); tone = np.where(g[:, None], A(*grey) * (.65 + .45 * r.rand(n))[:, None], A(*dark) * (.55 + .75 * r.rand(n) ** 1.5)[:, None]); prof = np.sqrt(np.clip(1 - (2 * f - 1) ** 2, 0, 1)); height = prof * .5 + (r.rand(n) * .9)[i] + layer * .12; m = height > h; h = np.where(m, height, h); col = np.where(m[..., None], tone[i] * (.45 + .55 * prof)[..., None], col)
    col *= (.55 + .45 * ramp(v, .0, .30))[..., None]; gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .45; N = unit(np.stack([-gx, gx * 0, np.ones_like(h)], -1)); orm = np.dstack([np.ones_like(h), np.ones_like(h), np.full_like(h, .75)]); return tex_material(name, image(name + "_color", col), image(name + "_normal", N * .5 + .5, True), image(name + "_orm", orm, True)).name


def fine(paths, width, out, mat, seed, grey=0.0, fold=.30, tilt=.10, window=.034):
    """Single strands as ribbons that taper to a point, lit as part of the mass they lie in rather than as round cords."""
    r = np.random.RandomState(seed); O, N = [], []
    for p in paths: o = out(p); t = unit(np.gradient(p, axis=0)); side = unit(np.cross(t, o)); O.append(unit(np.cross(side, t) + side * r.randn() * tilt))
    q = ribbon(paths, width * (.65 + .7 * r.rand(len(paths))), mat, normals=O)
    for p, o in zip(paths, O): t = unit(np.gradient(p, axis=0)); side = unit(np.cross(t, o)); u = np.cross(side, t); k = math.sqrt(1 - fold * fold); N.append(np.stack([u * k - side * fold, u * k + side * fold], 1).reshape(-1, 3))
    q.N = np.concatenate(N); n = len(paths); g = r.rand(n) < (np.array([grey(p[0]) for p in paths]) if callable(grey) else np.broadcast_to(grey, n)); u0 = np.where(g, .5, 0) + .01 + r.rand(n) * (.48 - window); f = q.own[q.F[:, 0]]; long = np.array([np.linalg.norm(np.diff(p, axis=0), axis=1).sum() for p in paths]); q.uv = np.stack([u0[f][:, None] + q.uv[..., 0] * 2 * window, .015 + .97 * q.uv[..., 1] / long[f][:, None]], -1); return q


def tuft(c, n, spread, out, r, segs, close=(1, .35), radius=(.0008, .0022), wave=(.018, .036), lengths=(.75, 1)):
    """n strands that travel together along the path c. close: how wide they lie apart at the root and at the tip."""
    res = []
    for _ in range(n):
        p = resample(c, 80); p = resample(p[:int(80 * (lengths[0] + (lengths[1] - lengths[0]) * r.rand()))], segs); o = out(p); t = unit(np.gradient(p, axis=0)); side = unit(np.cross(t, o)); q = np.linspace(0, 1, segs)[:, None]; a, b = r.randn(2) * spread; res.append(curl(p + (side * a + o * b * .6) * (close[0] + (close[1] - close[0]) * q ** 1.5), radius[0] + (radius[1] - radius[0]) * r.rand(), wave[0] + (wave[1] - wave[0]) * r.rand(), r.rand() * 6.3, o, .8, .3))
    return res


class Rooted(Scalp):
    """The scalp behind Mara's own hairline, by margin metres."""

    def __init__(self, body, margin=0.0): super().__init__(body, side=-.03, margin=-.012); self.F = self.F[line(self.P0[self.F].mean(1)) > margin]


def hair(B, seed=3):
    """Curly hair swept off the face, gathered and tied at the back of the crown, a loose knot of ringlets beyond the tie."""
    S = Rooted(B, .001); k = B.size; r = np.random.RandomState(seed); m = strand_texture("tex_mara_hair"); C = S.C; out = S.outward; vol = lambda d: volume(d) * k * (1 + .30 * vnoise(d, 3.2, 41) + .16 * vnoise(d, 8.5, 42)); cap = hair_cap(Rooted(B, .024), lambda d: vol(d) * .62, m, lump=.0030, knot=BUN); cap.uv = np.stack([.02 + cap.uv[..., 0] % 1 * .40, .10 + .16 * (cap.uv[..., 1] % 1)], -1); parts = [cap]
    streak = lambda p: .03 + .55 * math.exp(-((abs(p[0]) - .050 * k) / .016) ** 2 - ((p[1] - C[1] + .060 * k) / .034) ** 2) + .35 * math.exp(-((p[0] - .012 * k) / .009) ** 2) * (p[1] < C[1] - .03 * k); tie = C + BUN * (S.skull(BUN[None])[0] + .013 * k)
    edge = lambda c: np.exp(-((line(c) - .015) / .011) ** 2) * (.35 + 1.3 * ramp(c[:, 1], -.04, -.09)); P1, _, _ = S.roots(110, seed, edge); P2, _, _ = S.roots(90, seed + 1); P = np.concatenate([P1, P2]); swept, gone = [], []
    for i in range(len(P)):
        d0 = unit(P[i] - C); end = unit(BUN + r.randn(3) * .10); t = np.linspace(0, 1, 60)[:, None]; d = slerp(d0[None], end[None], t ** (.85 + .3 * r.rand())); v = vol(d) * (.88 + .18 * r.rand()) * (1 - .35 * ramp(t[:, 0], .78, 1)); lift = np.minimum(1, .06 + t[:, 0] * 9); p = C + d * (S.skull(d) + v * lift + .0010 * k)[:, None]; p[0] = P[i]; c = curl(p, (.0027 + .0031 * r.rand()) * k, (.056 + .036 * r.rand()) * k, r.rand() * 6.3, out(p), .60, .35); g = streak(P[i]); q = tuft(c, 8 if i < len(P1) else 6, .0044 * k, out, r, 18, (1.0, .45), (.0006, .0016), (.050, .085), (.80, 1)); swept += q; gone += [g] * len(q)
    top = B.J["eye_l"][2] + .007 * k; ear = lambda q: ((np.abs(q[:, 0]) > .067 * k) & (q[:, 1] > -.052) & (q[:, 1] < .002) & (q[:, 2] < top)).any(); held = [i for i, q in enumerate(swept) if not ear(q)]; swept = [swept[i] for i in held]; gone = [gone[i] for i in held]
    parts.append(fine(swept, .00125 * k, out, m, seed, np.array(gone)))
    # The tie, and the knot of ringlets it holds.
    e1 = unit(np.cross(BUN, A(1, 0, 0))); e2 = np.cross(BUN, e1); a = np.linspace(0, 2 * np.pi, 25)[:-1]; ring = tie + (e1 * np.cos(a)[:, None] + e2 * np.sin(a)[:, None]) * .0200 * k; parts.append(strip(ring, .0042 * k, "cloth_dark", None, 6, closed=True)); knot = tie + BUN * .030 * k; core = from_object(hc.sphere(1, tuple(knot), tuple(A(.016, .015, .016) * k), "hair", 12))[0]; core.mat = m; core.uv = np.zeros((len(core.F), core.F.shape[1], 2)) + A(.2, .06); parts.append(core); o2 = lambda p: unit(p - knot + BUN * .004); ball = []
    for i in range(90):
        w = r.rand() * 6.283; e = e1 * math.cos(w) + e2 * math.sin(w); t = np.linspace(0, 1, 46)[:, None]; big = (.030 + .024 * r.rand()) * k; turn = 2.5 + 1.5 * r.rand(); loose_ = r.rand() < .28; far = .034 * r.rand() if loose_ else .004; ang = t * turn; p = tie + BUN * .004 * k + (BUN * (1 - np.cos(ang)) * .80 + e * np.sin(ang) * .98 + e * t * (.35 if loose_ else .05)) * big + e * .010 * k * np.minimum(1, t * 4) + (e * .5 + BUN * .5 + A(0, 0, -.8)) * t ** 3 * far * k; c = curl(p, (.0042 + .0036 * r.rand()) * k, (.034 + .016 * r.rand()) * k, r.rand() * 6.3, o2(p), .85, .45); ball += tuft(c, 6, .0014 * k, o2, r, 23, (1.0, .8), (.0002, .0008), (.030, .050), (.75, 1))
    parts.append(fine(ball, .00115 * k, o2, m, seed + 1, .10, tilt=.30))
    # Short new hair along the hairline, and stray hairs over the whole.
    # A band about 14 mm deep where single hairs stand further and further apart, skin between them, then the short new growth.
    band = Rooted(B, -.006); P, N, P0 = band.roots(6400, seed + 5, lambda c: np.exp(-((line(c) - .008) / .012) ** 2) * (c[:, 1] < -.004)); d = line(P0); keep = np.nonzero(r.rand(len(P)) < 1.0 * ramp(d, -.002, .015) * (d < .024) + .04 * (d > -.005) * (d < .002))[0][:1100]; long, baby = [], []; print('  hairline band', len(keep), 'hairs'); sweep = lambda q: unit(slerp(out(q[None]), BUN[None], np.full((1, 1), .25))[0] - out(q[None])[0])
    for i in keep:
        n = N[i]; go = unit(sweep(P[i]) + r.randn(3) * .20); go = unit(go - n * (go @ n)); t = np.linspace(0, 1, 8)[:, None]; L = (.018 + .030 * r.rand()) * k; p = P[i] + go * t * L + n * (.0004 + t ** 1.3 * (.004 + .006 * r.rand()) * k); long.append(S.clear(curl(p, (.0006 + .0016 * r.rand()) * k, (.020 + .018 * r.rand()) * k, r.rand() * 6, None, 1, .5), .0004))
    parts.append(fine(long, .00072 * k, out, m, seed + 6, streak)); front = lambda c: np.exp(-((line(c) - .003) / .005) ** 2) * (c[:, 1] < -.015); P, N, _ = band.roots(150, seed + 8, front)
    for i in range(len(P)):
        n = N[i]; side = unit(np.cross(n, sweep(P[i]))); w = r.randn() * .9; go = unit(sweep(P[i]) * math.cos(w) + side * math.sin(w)); L = (.006 + .017 * r.rand() ** 1.5) * k; t = np.linspace(0, 1, 11)[:, None]; bend = side * np.sign(w) * t ** 2 * L * (.3 + .8 * r.rand()); baby.append(S.clear(curl(P[i] + go * t * L + bend + n * (.0004 + .003 * t), (.0008 + .0014 * r.rand()) * k, (.010 + .008 * r.rand()) * k, r.rand() * 6, None, .8, .6), .0004))
    parts.append(fine([q for q in baby if clear_face(B, q) is not None], .00055 * k, out, m, seed + 9, .05))
    # Curls that have sprung out of the mass, so that its outline is never smooth.
    P, _, _ = S.roots(58, seed + 12, lambda c: .3 + ramp(c[:, 2] - S.C[2], -.02, .06)); sprung = []
    for i in range(len(P)):
        d0 = unit(P[i] - C); d1 = unit(slerp(d0[None], unit(BUN + r.randn(3) * .35)[None], np.full((1, 1), .25 + .30 * r.rand()))[0] + r.randn(3) * .16); t = np.linspace(0, 1, 50)[:, None]; d = slerp(d0[None], d1[None], t); hump = np.sin(np.pi * t[:, 0] ** .8) * (.004 + .012 * r.rand() ** 1.3) * k + t[:, 0] ** 3 * .006 * r.rand() * k; p = C + d * (S.skull(d) + vol(d) * np.minimum(1, .3 + 5 * t[:, 0]) + hump)[:, None]; c = curl(p, (.0030 + .0035 * r.rand()) * k, (.026 + .016 * r.rand()) * k, r.rand() * 6.3, out(p), .9, .4); sprung += tuft(c, 4, .0012 * k, out, r, 20, (1, 1.2), (.0002, .0008), (.030, .050), (.7, 1))
    parts.append(fine(sprung, .00095 * k, out, m, seed + 13, .22, tilt=.3)); fly = []; P, _, _ = S.roots(110, seed + 7)
    for i in range(len(P)): d = unit(out(P[i]) + r.randn(3) * .10); base_ = C + d * (S.skull(d[None])[0] + vol(d[None])[0] * .85); go = unit(np.cross(d, r.randn(3)) + d * (.10 + .30 * r.rand()) + BUN * .6); t = np.linspace(0, 1, 13)[:, None]; np.linalg.norm(base_ - P[i]) < .045 and fly.append(curl(base_ + (go * t + d * t * (1 - t) * .4) * (.018 + .026 * r.rand()) * k, .0032 * k, .022 * k, r.rand() * 6, None, 1, .5))
    for i in range(26): e = unit(r.randn(3) + BUN * .8); t = np.linspace(0, 1, 13)[:, None]; fly.append(curl(knot + e * (.044 + .022 * t) * k + unit(np.cross(e, r.randn(3))) * t * .018 * k, .0035 * k, .020 * k, r.rand() * 6, None, 1, .5))
    loose = threads([q for q in fly if q[-1, 1] > C[1] - .060 * k and clear_face(B, q) is not None][:80], .00022 * k, m); loose.uv = np.zeros((len(loose.F), 4, 2)) + A(.15, .7); parts.append(loose)
    for q in parts: q.rigid("head")
    return parts + tendrils(B, S, np.random.RandomState(seed + 21), m)


def clear_face(B, q):
    """The part of a loose strand that leaves the face alone: nothing below the brows in front, nothing across the cheek. None when little is left."""
    k = B.size; E = B.J["eye_l"]; y = (q[:, 1] - E[1]) / k; low = E[2] + np.where(y < .030, .029, np.where(y < .062, .012, np.where(y < .085, -.022, -.090))) * k; bad = np.nonzero(q[:, 2] < low)[0]; n = bad[0] if len(bad) else len(q); return resample(q[:n], len(q)) if n > max(3, .35 * len(q)) else None


def tendrils(B, S, r, m):
    """Ringlets that have worked loose: over the left brow and temple, before each ear, and at the nape."""
    k = B.size; H = B.J["head"]; sets = []
    def lock(x, y, z, reach, n, bone, rad, wave, out, many=6):
        a = H + A(x, y, z) * k
        for i in range(n):
            o = r.randn(3) * A(.007, .004, .005) * k; L = reach * k * (.70 + .45 * r.rand()); t = np.linspace(0, 1, 50)[:, None]; go = A(*out) * (.8 + .5 * r.rand()); p = a + o + go * k * (1 - (1 - t) ** 2.2) + A(0, 0, -1) * L * t ** 1.4 + r.randn(3) * t * .008 * k; c = curl(p, rad * k * (.7 + .6 * r.rand()), wave * 1.55 * k * (.85 + .35 * r.rand()), r.rand() * 6.3, None, 1, .8); near = lambda p: unit((p - S.C) * A(1, 1, .3)); kept_ = [clear_face(B, S.clear(q, .0030)) for q in tuft(c, many, .0010 * k, near, r, 32, (1, 1.5), (.0002, .0008), (.030, .050), (.55, 1))]; sets.extend((q, bone) for q in kept_ if q is not None)
    lock(.030, -.104, .146, .034, 2, "lock_l", .0044, .017, (.010, -.012, .010), 4); lock(.047, -.090, .134, .050, 3, "lock_l", .0050, .018, (.016, -.010, .006), 4); lock(.060, -.070, .112, .058, 3, "lock_l", .0050, .018, (.014, -.004, .002), 5); lock(.012, -.110, .148, .024, 1, "head", .0036, .014, (-.008, -.010, .009), 3); lock(.022, -.108, .147, .040, 1, "head", .0046, .017, (.004, -.014, .010), 4); lock(-.034, -.102, .144, .042, 1, "head", .0046, .018, (-.006, -.014, .009), 4); lock(-.020, -.108, .148, .028, 2, "head", .0038, .015, (-.010, -.010, .009), 3); lock(-.046, -.090, .134, .044, 2, "head", .0044, .017, (-.014, -.009, .007), 4); lock(-.060, -.070, .112, .052, 3, "head", .0046, .018, (-.013, -.004, .003), 4); lock(-.070, -.036, .062, .070, 2, "curl_r", .0042, .020, (-.012, .004, 0)); lock(.070, -.036, .062, .070, 2, "curl_l", .0042, .020, (.012, .004, 0))
    for i in range(7): lock((r.rand() - .5) * .09, .030 + .02 * r.rand(), .004 + .02 * r.rand(), .034, 1, "head", .0040, .018, ((r.rand() - .5) * .02, .013, .002), 4)
    parts = []; o = lambda p: unit((p - S.C) * A(1, 1, .3))
    for i, bone in enumerate(("lock_l", "curl_l", "curl_r", "head")):
        own = [p for p, b in sets if b == bone]; print("  loose curls on", bone, len(own))
        if not own: continue
        q = fine(own, .00090 * k, o, m, 11 + i, .16, tilt=.35); q.W = np.zeros((len(q.P), len(BONES) + 3)); q.W[:, {"lock_l": len(BONES), "curl_l": len(BONES) + 1, "curl_r": len(BONES) + 2}.get(bone, INDEX["head"])] = 1; parts.append(q)
    return parts


def shade_hair(rig, name="tex_mara_hair", open_to_light=.22):
    """Hair keeps most of the surroundings' light to itself: without this every strand mirrors the room and dark hair turns pale."""
    for o in [o for o in rig.children if o.type == "MESH"]:
        me = o.data; ids = [i for i, m in enumerate(me.materials) if m and m.name == name]
        if not ids: continue
        at = me.color_attributes["masks"]; c = np.zeros(len(me.vertices) * 4, np.float32); at.data.foreach_get("color", c); c = c.reshape(-1, 4); v = sorted({i for f in me.polygons if f.material_index in ids for i in f.vertices}); c[v, 0] = open_to_light; at.data.foreach_set("color", c.ravel())
    return rig


def extra_bones(B): k, H = B.size, B.J["head"]; return (("lock_l", H + A(.040, -.106, .138) * k, "head"), ("curl_l", H + A(.069, -.040, .060) * k, "head"), ("curl_r", H + A(-.069, -.040, .060) * k, "head"))


def scalp_mask(c): return ramp(line(c.P) + .0035 * vnoise(c.P * A(1, .3, 1), 420, 5) + .0045 * vnoise(c.P * A(1, .22, .45), 1000, 6), -.001, .017) ** 1.3 * (np.abs(c.P[:, 0]) < .079)


def head_parts(B):
    front = lambda c: (c[:, 1] < -.078) & (c[:, 2] > 1.425) & (c[:, 2] < 1.60) & (np.abs(c[:, 0]) < .062) & (c[:, 1] < -.095 + .35 * np.maximum(np.abs(c[:, 0]) - .03, 0)); low = low_region(B, "head", lambda c: (c[:, 2] > 1.345) & ~((line(c) > .044) & (hairline(c, side=-.005) > .016) & (np.abs(c[:, 0]) < .080)), lambda c: ~(front(c) | (np.abs(c[:, 0]) > .064) & (c[:, 2] > 1.478))); sk = Skin(B, "tex_mara_skin", 2048)
    m = sk.bake("head", face_painter(TONE, .9, .55, 1.5, (.43, .215, .175), .8, under_eye=.75, seed=12, wrinkles=fine_lines(), brow=((.055, .038, .030), .7), scalp=((.045, .034, .028), scalp_mask)), low[:4]); eye = eye_texture("tex_mara_eye"); E = np.minimum(np.linalg.norm(low[0] - B.J["eye_l"], axis=1), np.linalg.norm(low[0] - B.J["eye_r"], axis=1)); mouth = np.linalg.norm(low[0] - (B.J["mouth_l"] + B.J["mouth_r"]) / 2, axis=1); parts = [lighten(Part(low[0], low[1], m.name, low[4], low[3], N=low[2]), .80, np.clip(ramp(E, .045, .030) + ramp(mouth, .050, .035), 0, 1))]
    for s in SIDES: parts += [eyeball(B, s, eye.name), lashes(B, s)]
    return parts + [brow_hairs(B), *plaster(B), *teeth(B)] + hair(B)


def plaster(B):
    """The dressing on her right temple: a strip with a raised pad, following the skin."""
    b = B.b; F = b["F3"][region(b, 3, "head")]; bvh = BVHTree.FromPolygons(b["P3"].tolist(), F.tolist()); nx, ny = 15, 7; P = []; c, a = A(-.0415, -.112, 1.5775), math.radians(11)
    for j in range(ny):
        for i in range(nx):
            u, v = i / (nx - 1) * 2 - 1, j / (ny - 1) * 2 - 1; x, z = u * .0150, v * .0056; q = c + A(x * math.cos(a) - z * math.sin(a), 0, x * math.sin(a) + z * math.cos(a)); d = unit(A(.55, 1, 0)); h = bvh.ray_cast(Vector(q - d * .2), Vector(d)); f = F[h[2]]; s, n = B.P3[f].mean(0), unit(B.N3[f].mean(0)); o = bvh.ray_cast(Vector(q - d * .2), Vector(d))[0]; near = f[np.argmin(np.linalg.norm(b["P3"][f] - np.array(o), axis=1))]; s = B.P3[near] + (np.array(o) - b["P3"][near]) * B.size; edge = max(abs(u), abs(v)) > .99; pad = ramp(.42 - abs(u), 0, .08) * ramp(.80 - abs(v), 0, .15); P.append(s + n * (-.0004 if edge else .0007 + .0006 * pad))
    F = np.array([(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]); q = Part(P, F, "tape_white"); q.W = body_weights(B, q.P, 4); return [q]


# ---- clothes ----
ARM = lambda B, s, Q: _along(B, s, Q)


def _along(B, s, Q):
    """Distance past the elbow (negative above it) for base points of one arm."""
    J = B.J0; u = unit(J[f"hand_{s}"] - J[f"fore_{s}"]); return (Q - J[f"fore_{s}"]) @ u


OPEN = np.array([(.80, .128), (.86, .118), (.92, .092), (.98, .062), (1.05, .042), (1.12, .032), (1.19, .029), (1.25, .036), (1.31, .046), (1.375, .054), (1.45, .060)])


def jacket(B, under):
    """Service jacket, worn open: draped shell, front cut away below the buttons, collar, lapels, brass piping and rolled sleeves."""
    k = B.size; parts = []; L = B.lift; elbow = .098
    def keep(c, sets):
        x = np.abs(c[:, 0]); s = np.sign(c[:, 0]); neck = (c[:, 2] > 1.372 + .035 * ramp(c[:, 1], -.03, .04)) & (x < .070); fore = np.isin(sets, (11, 12)); trunk = np.isin(sets, (1, 18, 19, 20, 21, 23, 24)); al = _along(B, "l", c * np.stack([s, s * 0 + 1, s * 0 + 1], 1)); return (fore & (al < elbow) | trunk & (c[:, 2] > .800)) & ~neck & (c[:, 2] < 1.40)
    def off(Q): x = np.abs(Q[:, 0]); arm = ramp(x, .15, .20); return .011 + .004 * arm + .006 * ramp(Q[:, 2], 1.02, .90) + .003 * np.exp(-((Q[:, 2] - 1.36) / .03) ** 2)
    P, F, Q, N = shell(B, keep, off, 26, .007); S = np.sign(Q[:, 0]); al = _along(B, "l", np.abs(Q) * A(1, 0, 1) + Q * A(0, 1, 0)); sleeve = ramp(np.abs(Q[:, 0]), .165, .205) * (Q[:, 2] < 1.32) * (Q[:, 2] > .93) * ramp(al, -.27, -.20) * (np.abs(Q[:, 0]) - .165 > (1.30 - Q[:, 2]) * .22 - .02)
    # Shoulder pads square the line a little; the skirt of the jacket flares over the hips.
    P = P + A(0, 0, 1) * (.007 * np.exp(-((np.abs(Q[:, 0]) - .150) / .035) ** 2) * ramp(Q[:, 2], 1.31, 1.36))[:, None]; flare = ramp(Q[:, 2], .98, .82) * (np.abs(Q[:, 0]) < .20); P = P + unit(P * A(1, 1, 0) + A(0, 1e-6, 0)) * (flare * .020)[:, None]
    rim = rim_of(F, len(P)); pin = np.clip(np.maximum.reduce([rim * (Q[:, 2] > 1.33), rim * sleeve * .96, .9 * np.exp(-((Q[:, 2] - 1.375) / .02) ** 2), .55 * (np.abs(Q[:, 0]) < .05) * (Q[:, 1] < 0)]), 0, 1)
    # The rest shape is the full-length garment; it starts pushed up the arms and settled at the waist, so real cloth has to buckle.
    ax = unit(B.J["hand_l"] - B.J["fore_l"]); up_ = unit(B.J["fore_l"] - B.J["upper_l"]); way = np.where(al[:, None] > 0, ax, up_) * np.stack([S, S * 0 + 1, S * 0 + 1], 1); push = np.interp(al, [-.20, -.12, .098], [0, .006, .060]) * sleeve; r = np.random.RandomState(2); low = ramp(Q[:, 2], 1.06, .93) * (1 - sleeve); start = P - way * push[:, None]; start = clear_of(B, start, .008); ub = surface(*under); near = Q[:, 2] < 1.06; moved = np.zeros_like(start); moved[near] = clear_of(None, start[near], .006, ub) - start[near]; soft = diffuse(moved, F, 40, .8, 1 - .9 * (np.linalg.norm(moved, axis=1) > 1e-5)); start = start + np.where((np.linalg.norm(soft, axis=1) > np.linalg.norm(moved, axis=1))[:, None], soft, moved); rest = P.copy(); rest = rest + unit(rest * A(1, 1, 0) + A(0, 1e-6, 0)) * (low * .016)[:, None]
    pin = np.maximum(pin, rim * sleeve); D = drape(start + r.randn(*P.shape) * .0009, F, pin, B, 42, 0, 15, 4.0, 1.0, .35, colliders=[under], rest=rest, smooth=1); hip = np.exp(-(((D[:, 2] - L) / k - 1.00) / .045) ** 2) * (1 - sleeve) * (1 - rim); D = diffuse(D, F, 30, .6, hip)
    # Slept-in sleeves: ridges that wrap the arm at a slant, deepest above the cuff and in the crook of the elbow.
    ang = np.arctan2(Q[:, 1] + .02, np.abs(Q[:, 0]) - .23); wob = vnoise(Q, 14, 21); ph = al * 150 + 1.1 * np.sin(ang + .8) + 2.6 * wob; amp = sleeve * np.interp(al, [-.26, -.17, -.06, .02, .07], [.0008, .0022, .0050, .0055, .0030]) * (.55 + .6 * np.clip(vnoise(Q * A(1, 1.6, 1), 20, 22) + .5, 0, 1)); D = D + vertex_normals(D, F) * (amp * (1 - np.abs(np.sin(ph / 2)) ** .8 * 1.6))[:, None]; D = clear_of(B, D, np.where(sleeve > .3, .0045, .003)); D = outside(D, D[:, 2] < L + 1.05 * k, ub, .0045); W = smoothed_weights(B, D, F, 8)
    x, z = D[:, 0], (D[:, 2] - L) / k; gap = np.interp(z, OPEN[:, 0], OPEN[:, 1]) * k; front = Q[:, 1] < .0; f = np.where(front, np.abs(x) - gap, .05); f = np.minimum(f, z - (.850 + .012 * ramp(D[:, 1], .06, -.06))); q = isocut(D, F, f, W, Q); C, T, CW, CQ, mark = q; uv0 = box_uv(CQ, T); P2, T2, W2 = thicken(C, T, .0035, CW); body_uv = np.concatenate([uv0, box_uv(P2, T2[len(T):])]); parts.append(lighten(Part(P2, T2, "cloth_teal", W2, body_uv), .62)); skin = surface(C, T)
    for c, closed in hem_loops(T, mark):
        pts = C[c]; run = pts[pts[:, 2] < L + 1.175 * k] if not closed else pts
        if len(run) > 8 and np.ptp(run[:, 2]) > .05: r = resample(run, 90); r = diffuse_path(r, 6); parts.append(strip(r + unit(r * A(1, 1, 0)) * .001, .0017 * k, "gold_trim", body_weights(B, r), 6))
    parts += collar(B, skin, L, k) + cuffs(B, k)
    # Two brass buttons on her right front, two on the left.
    for zz in (1.140, 1.062):
        for s in (-1, 1):
            g = np.interp(zz, OPEN[:, 0], OPEN[:, 1]); o = on(skin, A(s * (g + .017) * k, -.4, zz * k + L)); parts += button(B, *o, .0088 * k)
    # Breast darts and the wings bar.
    c, n = on(skin, A(-.0745 * k, -.4, 1.262 * k + L), .0085); parts += pin_badge(B, c, n, k); return parts, skin


def outside(P, which, bvh, gap):
    """Move points radially so they stay outside everything worn beneath them at their height (the outermost hit counts, not the nearest)."""
    P = P.copy()
    for i in np.nonzero(which)[0]:
        c = A(0, .01, P[i, 2]); d = (P[i] - c) * A(1, 1, 0); R = np.linalg.norm(d); d = d / max(R, 1e-6)
        for a in (-.05, 0, .05):
            for z in (-.008, 0, .008):
                e = A(d[0] - a * d[1], d[1] + a * d[0], 0); h = bvh.ray_cast(Vector(c + e * .5 + A(0, 0, z)), Vector(-e), .45)
                if h[0]: R = max(R, .5 - h[3] + gap)
        P[i] = c + d * R
    return P


def diffuse_path(p, n):
    for _ in range(n): p = np.concatenate([p[:1], (p[:-2] + p[1:-1] * 2 + p[2:]) / 4, p[-1:]])
    return p


def on(bvh, start, lift=0.0, way=(0, 1, 0)):
    h = bvh.ray_cast(Vector(start), Vector(way)); h = h if h[0] else bvh.find_nearest(Vector((start[0], -.03, start[2]))); n = np.array(h[1]); n = n if n @ np.array(way) < 0 else -n; return np.array(h[0]) + n * lift, n


def button(B, c, n, r, mat="brass"):
    o = hc.lathe([(0, .55), (.45, .50), (.80, .34), (.84, .22), (.90, .24), (1.0, .20), (1.0, .02), (0, 0)], mat=mat, sides=12); q = from_object(o, 60)[0]; R = aim((0, 0, 1), n); q.P = c + (q.P * r) @ R.T; q.W = np.repeat(body_weights(B, c[None]), len(q.P), 0); return [q]


def pin_badge(B, c, n, k):
    """The line's two-bar pin on the lapel."""
    out = []; up = unit(A(0, 0, 1) - n * n[2]); s = np.cross(up, n); a = math.radians(-24); u, v = s * math.cos(a) + up * math.sin(a), up * math.cos(a) - s * math.sin(a)
    for d in (-1, 1): q = from_object(hc.box((.024, .0055, .0022), (0, d * .0038, .0012), mat="brass", bevel=.0006))[0]; q.P = c + (q.P @ np.stack([u, v, n])) * k; q.W = np.repeat(body_weights(B, c[None]), len(q.P), 0); out.append(q)
    return out


def sheet(B, G, mat, depth=.003, piping=None, r=.0017, weights=None):
    """A cloth panel from an (m, n, 3) grid, thickness on its last column and end rows, optionally piped along that edge."""
    m, n = G.shape[:2]; P = G.reshape(-1, 3); F = grid_faces(m, n); W = weights if weights is not None else smoothed_weights(B, P, F, 3); uv = grid_uv(P, m, n); P2, T2, W2 = thicken(P, F, depth, W); t0 = np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]]); q = Part(P2, T2, mat, W2, np.concatenate([t0, box_uv(P2, T2[len(t0):])])); out = [q]
    if piping is not None: out.append(strip(piping, r, "gold_trim", body_weights(B, np.asarray(piping)), 6))
    return out


def collar(B, skin, L, k):
    """Notched lapels rolled back from the opening, and the collar round the neck."""
    out = []; n = 9; at = lambda x, z: (x * k, z * k + L)
    for s in (-1, 1):
        m = 26; fold = [(np.interp(z, OPEN[:, 0], OPEN[:, 1]), z) for z in np.linspace(1.180, 1.368, m)]; edge = np.array([(.030, 1.180), (.050, 1.205), (.074, 1.240), (.0965, 1.281), (.1040, 1.2985), (.0880, 1.3080), (.0740, 1.3160), (.0700, 1.3380), (.0620, 1.3660)]); kk = np.r_[0, np.cumsum(np.hypot(*np.diff(edge, axis=0).T))]; e = [(np.interp(t, kk, edge[:, 0]), np.interp(t, kk, edge[:, 1])) for t in np.interp(np.linspace(0, 1, m), [0, .60, .66, .80, 1], [0, kk[4], kk[4] + .002, kk[6], kk[-1]])]; G = np.zeros((m, n, 3))
        for i in range(m):
            for j in range(n):
                t = j / (n - 1); x, z = fold[i][0] + (e[i][0] - fold[i][0]) * t, fold[i][1] + (e[i][1] - fold[i][1]) * t; x, z = at(max(x, .003 + np.interp(z, OPEN[:, 0], OPEN[:, 1])), z); p, nn = on(skin, A(s * x, -.4, z)); roll = .0045 + .0060 * math.exp(-(t / .22) ** 2) * math.sin(math.pi * min(1, .15 + i / m)) + .0022 * t; G[i, j] = p + nn * roll * k
            G[i, 0] += A(-s * .0040, -.0005, 0) * k
        G = G if s > 0 else G[::-1]; pipe = G[:, -1] if s > 0 else G[::-1, -1]; pipe = pipe[: int(m * .80)] + A(0, -.0008, 0); P = G.reshape(-1, 3); out += sheet(B, G if facing_ok(G) else G[:, ::-1], "cloth_teal", .003, diffuse_path(resample(pipe, 60), 1), .0018 * k)
    # Collar: from one notch round the back of the neck to the other. K is the fold, O the outer edge.
    K = [(-.054, -.066, 1.352), (-.063, -.034, 1.386), (-.067, .000, 1.410), (-.056, .034, 1.428), (-.030, .054, 1.437), (0, .060, 1.440)]; O = [(-.1060, -.075, 1.318), (-.1160, -.035, 1.352), (-.1120, .012, 1.374), (-.0900, .058, 1.380), (-.0500, .082, 1.376), (0, .088, 1.374)]; full = lambda q: smooth_curve(np.array(q + [(-x, y, z) for x, y, z in q[-2::-1]]), 49); K, O = full(K), full(O); m = len(K); J = B.J0; G = np.zeros((m, 11, 3)); stand = np.zeros((m, 5, 3))
    for i in range(m):
        a, b = K[i] * k + A(0, 0, L), O[i] * k + A(0, 0, L); d = unit((b - a) * A(1, 1, 0))
        for j in range(11): t = j / 10; G[i, j] = a + (b - a) * t + A(0, 0, 1) * (.010 * math.sin(math.pi * min(t * 1.25, 1)) + (-.002 if j == 0 else 0)) * k + d * .004 * math.sin(math.pi * t) * k
        for j in range(5): t = j / 4; stand[i, j] = a + A(0, 0, -.034 * t) * k - d * (.0035 + .002 * t) * k
    q = G.reshape(-1, 3); bv = skin; q2 = q.copy()
    for i, p in enumerate(q):
        h = bv.find_nearest(Vector(p)); pt, nn = np.array(h[0]), np.array(h[1]); nn = nn if nn[2] > -.3 else -nn; dd = (p - pt) @ nn
        if dd < .0055: q2[i] = p + nn * (.0055 - dd)
    G = q2.reshape(m, 11, 3); G = G if facing_ok(G, up=True) else G[::-1]; out += sheet(B, G, "cloth_teal", .003, np.concatenate([resample(G[0, 3:], 8)[:-1], G[:, -1], resample(G[-1, 3:], 8)[::-1][1:]]) + A(0, 0, .0006), .0018 * k); st = stand.reshape(-1, 3); F = grid_faces(m, 5); F = facing(st, F, lambda c: (c - (B.J["neck"] + A(0, -.01, 0))) * A(-1, -1, 0)); out.append(double(Part(st, F, "cloth_teal", smoothed_weights(B, st, F, 2), box_uv(st, F)))); return out


def facing_ok(G, up=False):
    n = np.cross(G[1:, :-1] - G[:-1, :-1], G[:-1, 1:] - G[:-1, :-1]).reshape(-1, 3).mean(0); n = -n; return (n[2] if up else -n[1]) > 0


def smooth_curve(p, n): return resample(np.array([q[:] for q in hc.smooth_path([tuple(x) for x in p], 10)]), n)


def ring_about(B, s, t, n=40):
    """Skin points round a forearm at a distance t past the elbow: (centre, axis, (n, 3) points, radii)."""
    J = B.J; a, b = J[f"fore_{s}"], J[f"hand_{s}"]; u = unit(b - a); c = a + u * t * B.size; e = unit(np.cross(u, A(0, 1, 0))); f = np.cross(u, e)
    if not hasattr(B, "_skin"): B._skin = surface(B.P1, B.b["F1"])
    out = []
    for i in range(n):
        w = 2 * math.pi * i / n; d = e * math.cos(w) + f * math.sin(w); h = B._skin.ray_cast(Vector(c), Vector(d), .09); out.append(np.array(h[0]) if h[0] else c + d * .045)
    out = np.array(out); return c, u, out


def rolled(B, s, t0, t1, thick, mat, seed, gap=.004, n=44, rows=12, slope=0.0):
    """A turned-back cuff: a soft band round the forearm from t0 to t1, bulging, with crumples and a closed inner lip."""
    r = np.random.RandomState(seed); G = []; prof = [(.97, -.95), (1.0, .45), (.90, .92), (.70, 1.05), (.45, 1.0), (.20, 1.04), (.03, .88), (-.01, .45), (.04, .12), (.25, .02)]; ph = r.rand(4) * 6.3
    for i in range(len(prof)):
        a, h = prof[i]; ring = []
        for j in range(n):
            w = 2 * math.pi * j / n; t = t1 + (t0 - t1) * a + slope * math.cos(w + .6) + .0035 * math.sin(2 * w + ph[0]) + .0020 * math.sin(5 * w + ph[1]); c, u, ringp = _cached_ring(B, s, round(t, 3), n); d = ringp[j] - c; rad = np.linalg.norm(d); hh = gap + thick * h * (1 + .22 * math.sin(3 * w + ph[2] + a * 2) + .13 * math.sin(7 * w + ph[3] - a * 5)); ring.append(c + d / rad * (max(rad, .034 * B.size) + hh * B.size))
        G.append(ring)
    G = np.array(G); P = G.reshape(-1, 3); m = len(G); F = grid_faces(m, n, False, True); c0 = _cached_ring(B, s, round((t0 + t1) / 2, 3), n)[0]; u = _cached_ring(B, s, 0, n)[1]; out = lambda c: (c - c0) - ((c - c0) @ u)[:, None] * u; uv = grid_uv(P, m, n, False, True); F2 = facing(P, F, lambda c: out(c) * (np.arange(len(c)) < n * 6)[:, None]); uv = uv[:, ::-1] if (F2 != F).any() else uv; return Part(P, F2, mat, smoothed_weights(B, P, F2, 5), uv)


_rings = {}
def _cached_ring(B, s, t, n):
    if (id(B), s, t, n) not in _rings: _rings[(id(B), s, t, n)] = ring_about(B, s, t, n)
    return _rings[(id(B), s, t, n)]


def cuffs(B, k): return [lighten(q, .6) for q in [rolled(B, s, .018, .066, .0125, "cloth_teal", 4 + i, .010, slope=.006) for i, s in enumerate(SIDES)] + [rolled(B, s, .054, .098, .0080, "cloth_shirt", 9 + i, .0045, slope=.008) for i, s in enumerate(SIDES)]]


def shirt(B, k):
    """Cream shirt seen in the jacket's opening, with a placket, buttons and an open collar."""
    L = B.lift; keep = lambda c, sets: (c[:, 2] > .955) & (c[:, 2] < 1.395) & (np.abs(c[:, 0]) < np.interp(c[:, 2], OPEN[:, 0], OPEN[:, 1]) + .030) & (c[:, 1] < -.02); P, F, Q, N = shell(B, keep, lambda Q: np.where(np.abs(Q[:, 0]) > np.interp(Q[:, 2], OPEN[:, 0], OPEN[:, 1]) + .004, .0012, .0055), 12, .0035); N = vertex_normals(P, F); fold = .0022 * np.sin(Q[:, 0] * 120 + 6 * vnoise(Q, 9, 3)) * ramp(Q[:, 2], 1.13, 1.02) + .0016 * vnoise(Q * A(1, 1, .35), 60, 5); P = P + N * fold[:, None]; v = np.abs(Q[:, 0]) - np.interp(Q[:, 2], [1.312, 1.335, 1.360, 1.385, 1.40], [-.004, .010, .028, .046, .056]); W = smoothed_weights(B, P, F, 4); C, T, CW, CQ, mark = isocut(P, F, v + .0006, W, Q); P2, T2, W2 = thicken(C, T, .002, CW, mark); parts = [Part(P2, T2, "cloth_shirt", W2, np.concatenate([box_uv(CQ, T), box_uv(P2, T2[len(T):])]))]; skin = surface(C, T)
    G = []
    for z in np.linspace(.965, 1.306, 32): G.append([sum(on(skin, A(x * k, -.4, z * k + L), .0022 * k if abs(x) < .012 else .0002), start=A(0, 0, 0))[:3] * 0 + on(skin, A(x * k, -.4, z * k + L), .0024 * k if abs(x) < .0125 else .0002 * k)[0] for x in (-.0135, -.0120, -.0090, 0, .0090, .0120, .0135)])
    G = np.array(G); P = G.reshape(-1, 3); F = facing(P, grid_faces(32, 7), A(0, -1, 0)); parts.append(Part(P, F, "cloth_shirt", body_weights(B, P), box_uv(P, F)))
    for z in (1.262, 1.190, 1.118, 1.046): c, n = on(skin, A(0, -.4, z * k + L), .0024 * k); parts += button(B, c, n, .0052 * k, "ceramic")
    for s in (-1, 1):
        # Open collar points lying on the chest.
        m, n = 14, 6; K = smooth_curve(np.array([(.004, 1.262), (.022, 1.310), (.046, 1.362), (.056, 1.392)]), m)[:, :2] if False else np.stack([np.interp(np.linspace(0, 1, m), [0, .4, .8, 1], [.010, .026, .046, .057]), np.linspace(1.320, 1.396, m)], 1); E = np.stack([np.interp(np.linspace(0, 1, m), [0, .3, .6, 1], [.030, .062, .073, .078]), np.interp(np.linspace(0, 1, m), [0, .3, .6, 1], [1.290, 1.318, 1.352, 1.394])], 1); G = np.zeros((m, n, 3))
        for i in range(m):
            for j in range(n): t = j / (n - 1); q = K[i] + (E[i] - K[i]) * t; p, nn = on(B._skin, A(s * q[0] * k, -.4, q[1] * k + L)); G[i, j] = p + nn * (.0078 + .0030 * math.exp(-(t / .25) ** 2)) * k
        G = G if facing_ok(G) else G[::-1]; parts += sheet(B, G, "cloth_shirt", .002)
    return parts


def scarf(B, k):
    """Burnt-orange scarf: a twisted fold round the neck, a knot under the throat and two ragged tails that hang from it."""
    L = B.lift; r = np.random.RandomState(6); half = [(0, -.0935, 1.334), (-.024, -.0835, 1.349), (-.047, -.060, 1.372), (-.0605, -.028, 1.396), (-.062, .004, 1.414), (-.048, .034, 1.428), (-.022, .050, 1.434), (0, .054, 1.435)]; path = smooth_curve(np.array(half + [(-x, y, z) for x, y, z in half[-2:0:-1]] + [half[0]]), 97)[:-1] * k + A(0, 0, L); m = len(path); skin = B._skin if hasattr(B, "_skin") else None; n = 30; G = np.zeros((m, n, 3)); t = unit(np.roll(path, -1, 0) - np.roll(path, 1, 0)); c0 = B.J["neck"] + A(0, -.010, .02)
    for i in range(m):
        o = path[i] - c0; o = unit(o - t[i] * (o @ t[i]) + A(0, 0, .15)); s = np.cross(t[i], o); a = i / m * 2 * math.pi; pinch = .45 + .55 * ramp(min(i, m - i) / m, .0, .13)
        for j in range(n): w = 2 * math.pi * j / n; rip = 1 + (.34 * math.sin(6 * w + 2.2 * math.sin(a) + a) + .20 * math.sin(9 * w - 2 * a)) * max(0, math.sin(w) + .25); G[i, j] = path[i] + (s * math.cos(w) * .0165 * pinch + o * math.sin(w) * .0085 * rip) * k + o * .003 * k
    P = G.reshape(-1, 3); P = clear_of(B, P, .0015); F = facing(P, grid_faces(m, n, True, True), lambda c: c - np.repeat(path, n, 0)[:len(c)]); W = body_weights(B, P); parts = [Part(P, F, "cloth_scarf", diffuse(W, F, 8), grid_uv(P, m, n, True, True) if (F == grid_faces(m, n, True, True)).all() else grid_uv(P, m, n, True, True)[:, ::-1])]
    front = lambda x, z: np.array(B._skin.ray_cast(Vector((x * k, -.4, z * k + L)), Vector((0, 1, 0)))[0]); kc = front(0, 1.327) + A(0, -.0175, 0) * k; u, v = 26, 16; G = np.zeros((v, u, 3))
    for i in range(v):
        ph = math.pi * i / (v - 1)
        for j in range(u): w = 2 * math.pi * j / u; f = 1 + .10 * math.sin(5 * w + 3 * ph) + .07 * math.sin(3 * w - 5 * ph); G[i, j] = kc + A(math.sin(ph) * math.cos(w) * .0195 * f, math.sin(ph) * math.sin(w) * .0140 * f, math.cos(ph) * .0185) * k + A(0, -.003, 0) * k * math.sin(ph) * (math.sin(4 * ph) > 0)
    P = G.reshape(-1, 3); F = facing(P, grid_faces(v, u, False, True), lambda c: c - kc); parts.append(Part(P, F, "cloth_scarf", np.repeat(body_weights(B, front(0, 1.327)[None]), len(P), 0), box_uv(P, F)))
    for s, length, yaw, wd in ((-1, .165, .10, .066), (1, .135, -.16, .058)):
        m, n = 26, 15; G = np.zeros((m, n, 3))
        for i in range(m):
            q = i / (m - 1); w = (.013 + (wd - .013) * q ** .75) * k
            for j in range(n):
                e = j / (n - 1) * 2 - 1; pl = math.sin(e * 6.5 + s + q * 1.4) * (.0085 - .002 * q) + math.sin(e * 3 + 2 * s) * .004 * q; z = -length * q * (1 - .10 * abs(e)) - .012; jag = (.006 * r.rand() + .007 * (j % 2)) if i == m - 1 else 0; G[i, j] = kc + A(s * (.007 + .017 * q) + e * w / k * .5 + yaw * .05 * q, -.004 - .008 * q + pl - .004 * (s < 0), z + jag) * k
        P = G.reshape(-1, 3); P = clear_of(B, P, .012); F = facing(P, grid_faces(m, n), A(0, -1, 0)); q = Part(P, F, "cloth_scarf", np.zeros((len(P), len(BONES) + 4)), grid_uv(P, m, n) if (F == grid_faces(m, n)).all() else grid_uv(P, m, n)[:, ::-1]); d = np.repeat(np.linspace(0, 1, m), n); q.W[:, len(BONES) + 3] = ramp(d, 0, .18); q.W[:, :len(BONES)] = body_weights(B, kc[None]) * (1 - q.W[:, -1:]); parts.append(double(q)); fr = [resample(np.stack([p, p + A(r.randn() * .003, r.randn() * .002, -.006 - .010 * r.rand())]), 3) for p in P[-n:] for _ in range(2)]; th = threads(fr, .0004, "cloth_scarf"); th.W = np.repeat(q.W[-1:], len(th.P), 0); parts.append(th)
    B.scarf_at = kc; return parts


def waist_ring(B, z, n=72, body_only=True):
    """The trunk's outline at a height: hull of the skin at that level, as n points by angle round its middle."""
    k = B.size; sel = (np.abs(B.b["P1"][:, 2] - z) < .012) & (np.abs(B.b["P1"][:, 0]) < .20); arms = np.zeros(len(sel), bool); arms[np.unique(B.b["F1"][np.isin(B.b["set1"], (9, 10, 11, 12, 20, 21, *range(64, 104)))])] = True; P = B.P1[sel & ~arms]; c = A(0, (P[:, 1].min() + P[:, 1].max()) / 2, z * k + B.lift); d = P - c; out = []
    for i in range(n): a = 2 * math.pi * i / n; u = A(math.cos(a), math.sin(a), 0); out.append(max(0.02, np.max(np.where((unit(d * A(1, 1, 0)) @ u) > .97, d @ u, 0))))
    r = np.array(out); r = np.where(r <= .021, np.nan, r); i = np.arange(n); ok = ~np.isnan(r); r = np.interp(i, i[ok], r[ok], period=n)
    for _ in range(3): r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
    return c, r


def belt(B, k):
    out = []; n = 72; z = .992; c, r = waist_ring(B, z, n); a = 2 * math.pi * np.arange(n) / n; u = np.stack([np.cos(a), np.sin(a), 0 * a], 1); mid = c + u * (r + .0105)[:, None]; h = .0185 * k; prof = [(-1, 0), (-1, .7), (-.9, 1), (.9, 1), (1, .7), (1, 0)]; G = np.array([[mid[i] + A(0, 0, 1) * h * p + u[i] * .0038 * q for i in range(n)] for p, q in prof]); P = G.reshape(-1, 3); F = facing(P, grid_faces(6, n, False, True), lambda q: (q - c) * A(1, 1, 0)); W = body_weights(B, P); out.append(Part(P, F, "leather_black", W, box_uv(P, F))); i = int(n * .75); f = mid[i] + u[i] * .0055; w0 = body_weights(B, f[None])
    o = hc.prism(hc.rounded_rect(.050, .046, .005), .0045, mat="brass", bevel=.0012, holes=[hc.rounded_rect(.037, .032, .003)]); pr = from_object(o) + from_object(hc.cyl(.0019, .042, (-.006, -.003, 0), (0, 90, 0), "brass", .0005, 10))
    for q in pr: q.P = q.P * k + f; q.W = np.repeat(w0, len(q.P), 0); out.append(q)
    for j in range(5):
        q = mid[(i + 5 + j * 2) % n] + u[(i + 5 + j * 2) % n] * .0040; e = from_object(hc.cyl(.0022, .0010, (0, 0, 0), (90, 0, 0), "brass", .0003, 10))[0]; e.P = e.P @ aim((0, -1, 0), u[(i + 5 + j * 2) % n]).T + q; e.W = np.repeat(body_weights(B, q[None]), len(e.P), 0); out.append(e)
    return out


def skirt(B, k):
    """Long dark skirt gathered into the waistband, to the middle of the shin, with a piped pocket flap on each hip."""
    n, m = 112, 34; L = B.lift; zs = np.r_[np.linspace(1.012, .94, 6), np.linspace(.92, .285, m - 6)]; rings = []; c0, r0 = waist_ring(B, 1.0, n); r = np.random.RandomState(8); a = 2 * math.pi * np.arange(n) / n; u = np.stack([np.cos(a), np.sin(a), 0 * a], 1); hipz = (.88, .82)
    hips = [waist_ring(B, z, n) for z in (.95, .90, .86, .82)]; base_r = [(1.0, c0, r0)] + [(z, *h) for z, h in zip((.95, .90, .86, .82), hips)]; wave = .55 * np.sin(18 * a + 1.3 * np.sin(3 * a)) + .30 * np.sin(29 * a + 1) + .25 * np.sin(11 * a)
    for z in zs:
        if z >= .82: zz = [b[0] for b in base_r][::-1]; q = np.array([b[2] for b in base_r][::-1]); rad = np.array([np.interp(z, zz, q[:, i]) for i in range(n)]); cy = np.interp(z, zz, [b[1][1] for b in base_r][::-1])
        else: rad = base_r[-1][2] + (.82 - z) * .20; cy = base_r[-1][1][1]
        w = ramp(z, 1.005, .90); rings.append(A(0, cy, z * k + L) + u * (rad + .0065 + .010 * w + wave * (.0015 + .0085 * w + .006 * ramp(z, .8, .3)))[:, None])
    P = np.array(rings).reshape(-1, 3); F = facing(P, grid_faces(m, n, False, True), lambda q: q * A(1, 1, 0)); pin = np.repeat(np.where(zs > .985, 1.0, np.where(zs > .95, .4, 0)), n); D = drape(P, F, pin, B, 34, .015, 10, .5, 1.0, .30, smooth=1); z = np.repeat(zs, n); W = np.zeros((len(P), len(BONES))); ax = D[:, 0] / k; left = ramp(ax, -.085, .085); front = ramp(-D[:, 1], -.10, .10); th = ramp(z, .97, .70) * .80; sh = ramp(z, .52, .28) * .55
    for s, w in (("l", left), ("r", 1 - left)): W[:, INDEX[f"thigh_{s}"]] = th * (1 - sh) * w; W[:, INDEX[f"shin_{s}"]] = th * sh * w
    W[:, INDEX["hips"]] = 1 - W.sum(1); top = body_weights(B, D[: n * 6]); W[: n * 6] = W[: n * 6] * (1 - ramp(z[: n * 6], .95, 1.0))[:, None] + top * ramp(z[: n * 6], .95, 1.0)[:, None]; uv = grid_uv(P, m, n, False, True); uv = uv if (F == grid_faces(m, n, False, True)).all() else uv[:, ::-1]; P2, T2, W2 = thicken(D, F, .003, W); t0 = np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]]); parts = [Part(P2, T2, "cloth_dark", W2, np.concatenate([t0, box_uv(P2, T2[len(t0):])]))]; bv = surface(D, F)
    for s in (-1, 1):
        G = np.zeros((5, 12, 3)); mid = -math.pi / 2 + s * 1.02
        for i in range(5):
            for j in range(12): an = mid + (j / 11 - .5) * .78; d = A(math.cos(an), math.sin(an), 0); zz = (.842 - .058 * i / 4 - (.010 * math.sin(math.pi * j / 11) * (i / 4))) * k + L; o = A(0, c0[1], zz); h = bv.ray_cast(Vector(o + d * .5), Vector(-d)); G[i, j] = np.array(h[0]) + d * (.004 + .003 * i / 4)
        # The flap is stiffer than the skirt: it spans the pleats instead of dipping into them.
        c = A(0, c0[1], 0); Rg = np.linalg.norm((G - c) * A(1, 1, 0), axis=2); E = Rg.copy()
        for _ in range(3): q = np.pad(E, 1, mode="edge"); E = np.maximum(Rg, (q[1:-1, :-2] + q[1:-1, 2:] + q[:-2, 1:-1] + q[2:, 1:-1]) / 4)
        E = np.full_like(E, 1) * (E.max(0, keepdims=True) * .5 + E.max() * .5); G = c * A(1, 1, 0) + (G - c) * A(1, 1, 0) * (E / Rg)[..., None] + G * A(0, 0, 1)
        P = G.reshape(-1, 3); F = facing(P, grid_faces(5, 12), lambda q: q * A(1, 1, 0)); wt = W[[int(((D - p) ** 2).sum(1).argmin()) for p in P]]; P2, T2, W2 = thicken(P, F, .003, wt); parts.append(Part(P2, T2, "cloth_dark", W2, box_uv(P2, T2))); edge = np.concatenate([G[:, 0], G[-1, 1:-1], G[::-1, -1]]); parts.append(strip(resample(edge, 40), .0015, "gold_trim", W[[int(((D - p) ** 2).sum(1).argmin()) for p in resample(edge, 40)]], 6))
    return parts


def boots(B, k, mat="leather_black", heel=.028, top=.36):
    """Laced ankle boots shaped on her feet: sections along the foot, a welt, a stacked heel and a shaft up the shin."""
    out = []; J = B.J
    for s in SIDES:
        an, to = J[f"foot_{s}"], J[f"toe_{s}"]; d = unit((to - an) * A(1, 1, 0)); w = np.cross(A(0, 0, 1), d); foot = B.P1[np.isin(np.arange(len(B.P1)), np.unique(B.b["F1"][np.isin(B.b["set1"], (13, 14, *range(25, 64)))])) & (np.sign(B.P1[:, 0]) == (1 if s == "l" else -1))]; q = foot - an * A(1, 1, 0); x, y = q @ d, q @ w; x0, x1 = x.min() - .006, x.max() + .012; n = 28; rows = []; secs = np.r_[np.linspace(x0, x0 + .02, 4), np.linspace(x0 + .035, x1 - .035, 10), x1 - np.array([.026, .017, .009, .003, 0])]
        for v in secs:
            near = np.abs(x - v) < .012; yy, zz = y[near], foot[near, 2]; lo, hi = (yy.min(), yy.max()) if near.sum() > 3 else (-.01, .01); ht = min(zz.max(), an[2] + .050) if near.sum() > 3 else .03; e = min(1, math.sqrt(max(0, 1 - max(0, (v - (x1 - .036)) / .036) ** 2)) + .02, math.sqrt(max(0, 1 - max(0, ((x0 + .030) - v) / .030) ** 2)) + .02); c = (lo + hi) / 2; hw = ((hi - lo) / 2 + .0045) * e; ht = max(.022, ht + .004) ; ht = (ht - B.lift) * (.45 + .55 * e) + B.lift; sec = []
            for j in range(n): a = 2 * math.pi * j / n; cy, cz = math.cos(a), math.sin(a); zz_ = (B.lift + ht) / 2 + (ht - B.lift) / 2 * np.sign(cz) * abs(cz) ** .75 if True else 0; sec.append(an * A(1, 1, 0) + d * v + w * (c + hw * np.sign(cy) * abs(cy) ** .8) + A(0, 0, zz_))
            rows.append(sec)
        G = np.array(rows); P = G.reshape(-1, 3); m = len(G); F = facing(P, grid_faces(m, n, False, True), lambda c: c - (P.mean(0))); W = body_weights(B, P, 8); out.append(Part(P, F, mat, diffuse(W, F, 6), box_uv(P, F)))
        rad = []
        for z in np.linspace(.055, top, 14):
            sel = np.abs(B.P1[:, 2] - z - B.lift) < .012; sel &= np.sign(B.P1[:, 0]) == (1 if s == "l" else -1); S = B.P1[sel]; c = A(*(S[:, :2].min(0) + S[:, :2].max(0)) / 2, z + B.lift) if z > .09 else A(an[0], an[1] + .004, z + B.lift); u = [(math.cos(2 * math.pi * j / n), math.sin(2 * math.pi * j / n), 0) for j in range(n)]; rr = [np.clip(np.max(np.where(unit((S - c) * A(1, 1, 0)) @ A(*e) > .93, (S - c) @ A(*e), .028)), .028, .066) for e in u]; rad.append([c + A(*e) * (q + .006 + .0012 * math.sin(z * 210 + 2 * math.sin(3 * math.atan2(e[1], e[0]))) * ramp(z, .20, .07)) for e, q in zip(u, rr)])
        G = np.array(rad); P = G.reshape(-1, 3); m = len(G); F = facing(P, grid_faces(m, n, False, True), lambda c: (c - an) * A(1, 1, 0)); W = diffuse(body_weights(B, P, 8), F, 6); P2, T2, W2 = thicken(P, F, .003, W); out.append(Part(P2, T2, mat, W2, box_uv(P2, T2)))
        outline = []
        for i in range(56): a = 2 * math.pi * i / 56; e = d * math.cos(a) + w * math.sin(a); f = foot - an * A(1, 1, 0); g = np.max(f @ e); outline.append((math.cos(a) * 0 + g, a))
        pts = [an * A(1, 1, 0) + d * (x0 + x1) / 2] ; hull = _outline(np.stack([x, y], 1), .009, 48); ring = lambda sc, z, cut=None: np.array([an * A(1, 1, 0) + d * (p[0] * 1.0 + 0) + w * p[1] + A(0, 0, z) for p in hull * 1.0]); lay = [ring(1, B.lift + .006), ring(1, B.lift + .004), ring(1, B.lift - .006), ring(1, B.lift - .008)]; G = np.array(lay); P = G.reshape(-1, 3); F = facing(P, grid_faces(4, 48, False, True), lambda c: c - P.mean(0)); bot = np.array([(3 * 48, 3 * 48 + i + 1, 3 * 48 + i) for i in range(1, 47)]); T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]], facing(P, bot, A(0, 0, -1))]); out.append(Part(P, T, "rubber_black", diffuse(body_weights(B, P + A(0, 0, .01), 8), F, 4)))
        hx = hull[hull[:, 0] < x0 + .062]; hl = np.concatenate([hx[np.argsort(np.arctan2(hx[:, 1] - 0, hx[:, 0] - (x0 + .062)) % (2 * math.pi))]]); lay = [[an * A(1, 1, 0) + d * (p[0] * sc + (1 - sc) * (x0 + .035)) + w * p[1] * sc + A(0, 0, z) for p in hl] for sc, z in ((.98, B.lift - .006), (.93, B.lift - heel * .7), (.94, .0015), (.92, 0))]; G = np.array(lay); P = G.reshape(-1, 3); nn = len(hl); F = facing(P, grid_faces(4, nn, False, True), lambda c: c - P.mean(0)); bot = facing(P, np.array([(3 * nn, 3 * nn + i + 1, 3 * nn + i) for i in range(1, nn - 1)]), A(0, 0, -1)); out.append(Part(P, np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]], bot]), "rubber_black").rigid(f"foot_{s}"))
        so = Part(ring(1, B.lift - .0075), facing(ring(1, 0), np.array([(0, i, i + 1) for i in range(1, 47)]), A(0, 0, -1)), "rubber_black"); so.W = body_weights(B, so.P, 8); 
        laces = []; top_z = lambda v: v
        for i in range(6): pass
    return out


def _outline(q, grow, n):
    """Convex-ish outline of flat points, grown outward and resampled by arc length."""
    from mathutils.geometry import convex_hull_2d
    h = q[convex_hull_2d([Vector(p) for p in q])]; c = h.mean(0); h = np.concatenate([h, h[:1]]); L = np.r_[0, np.cumsum(np.hypot(*np.diff(h, axis=0).T))]; t = np.linspace(0, L[-1], n, endpoint=False); r = np.stack([np.interp(t, L, h[:, i]) for i in (0, 1)], 1)
    for _ in range(3): r = (np.roll(r, 1, 0) + 2 * r + np.roll(r, -1, 0)) / 4
    return r + unit(r - c) * grow


def watch(B, k, s="l"):
    """Steel watch on a dark strap, just above the wrist bone."""
    J = B.J; ln = np.linalg.norm(J[f"hand_{s}"] - J[f"fore_{s}"]) / k; t = ln - .030; n = 40; c, u, ring = ring_about(B, s, t, n); out = []; w = .0085 * k; rad = np.linalg.norm(ring - c, axis=1); rad = np.convolve(np.r_[rad[-2:], rad, rad[:2]], np.ones(5) / 5, "valid"); d = unit(ring - c); prof = [(-1, .3), (-.9, 1), (.9, 1), (1, .3), (1, -.4), (-1, -.4)]; G = np.array([[c + d[i] * (rad[i] + .0022 + .0012 * q) + u * w * p for i in range(n)] for p, q in prof]); P = G.reshape(-1, 3); F = facing(P, grid_faces(6, n, True, True), lambda q: (q - c) * 1.0); wt = np.repeat(body_weights(B, (c + u * 0)[None] + d[:1] * rad[0]), len(P), 0); out.append(Part(P, F, "leather_black", wt, box_uv(P, F))); f0, b0, w0 = Pose(B).hand_axes(s); i = int(np.argmax(d @ b0)); o = c + d[i] * (rad[i] + .0055); nn = d[i]; R = np.stack([np.cross(u, nn), u, nn], 1)
    for q in from_object(hc.lathe([(0, .0030), (.0125, .0030), (.0135, .0036), (.0150, .0026), (.0155, .0006), (.0150, -.0030), (.0120, -.0038), (0, -.0038)], mat="brushed_steel", sides=28)) + from_object(hc.cyl(.0124, .0006, (0, 0, .0030), mat="ceramic", bevel=.0001, sides=28)) + from_object(hc.box((.0009, .0085, .0004), (0, .0035, .0036), mat="ink_black", bevel=.0001)) + from_object(hc.box((.0009, .0060, .0004), (.0026, 0, .0036), (0, 0, 90), mat="ink_black", bevel=.0001)): q.P = o + (q.P * k) @ R.T; q.W = np.repeat(wt[:1], len(q.P), 0); out.append(q)
    return out


def hands(B):
    J = B.J0; low = low_region(B, "hands", lambda c: _along(B, "l", c * np.stack([np.sign(c[:, 0]), c[:, 0] * 0 + 1, c[:, 0] * 0 + 1], 1)) > .055, lambda c: _along(B, "l", c * np.stack([np.sign(c[:, 0]), c[:, 0] * 0 + 1, c[:, 0] * 0 + 1], 1)) < .16); m = Skin(B, "tex_mara_hands", 2048).bake("hands", hand_painter(TONE, .8, .8, .8, 14), low[:4]); return [Part(low[0], low[1], m.name, low[4], low[3])]


def scarf_bone(B): return ("scarf", B.scarf_at, "chest")


def dressed(B):
    k = B.size; sc = [lighten(q, .26) if q.tris() > 1500 else q for q in scarf(B, k)]; sk = skirt(B, k); be = belt(B, k); P = np.concatenate([sk[0].P, be[0].P]); T = np.concatenate([sk[0].F, be[0].F[:, [0, 1, 2]] + len(sk[0].P), be[0].F[:, [0, 2, 3]] + len(sk[0].P)]); j, _ = jacket(B, (P, T)); sk[0] = lighten(sk[0], .52); bo = [lighten(q, .6) if q.tris() > 800 else q for q in boots(B, k)]; sh = shirt(B, k); coat = max((q for q in j if q.mat == "cloth_teal"), key=lambda q: q.tris()); [tuck(q, coat, margin=.026) for q in (*[q for q in sh if q.tris() > 300], sk[0])]; return [lighten(q, .46) for q in hands(B)] + j + sh + sc + sk + be + bo + watch(B, k)


LIP, GAP, LIP_R = .80, .30, 2.45      # lip top, her ankles' line to the lip's centre line, radius of the carousel's end


def lip(p):
    """Distance outside the carousel's steel lip, a wall 0.10 m thick with a half-round top, in front of her."""
    r = math.hypot(p[0], p[1] + GAP + LIP_R) - LIP_R; return math.hypot(r, max(p[2] - (LIP - .05), 0)) - .05


def reach(B, t=0.0, hips=.045, lean=38, side=-4, hy=-.268, slope=-.28, sink=-.05, drop=-4):
    """Reference 03: leaning over the lip, right hand resting on it, left hand not quite touching the yellow case. t: 0..1 of the loop."""
    b = math.sin(2 * math.pi * t); b2 = math.sin(2 * math.pi * t + 1.1); w = math.sin(4 * math.pi * t + .6); p = Pose(B); p.at = A(-.030, hips + .002 * b2, sink + .0015 * b); p.spine(lean + .7 * b, side, 6, (.42, .16, .20, .22)); p.feet((-.02, .02), (-.01, -.05), (16, 10)); p.head(-7 + .5 * b, 3, 7 + 1.2 * b2, .5)
    p.rest_hand("r", (-.245, hy, LIP + .07), (.36, -.90, slope), (-.10, slope, 1), lip, (0, 0, -1), (-.80, .60, .10), shrug=(4, drop)); p.contact = p.fit("r", lip, lay=True, limits=(40, 35, 25), start=(-26, 0, 0), spread={"index": 5, "middle": 1, "ring": -3, "pinky": -8}); p.thumb = p.fit_thumb("r", lip)
    k = .5 + .5 * b; p.arm("l", (.165 + .004 * b2, -.560 - .012 * k, 1.000 + .008 * k), (-.30, -.93, -.14 - .05 * k), (.35, .02, .90), (.80, .45, -.30), shrug=(2, 8)); p.fingers("l", (2 + 5 * k, 20 + 4 * k, 12), (12 + 6 * k, 26 + 3 * k, 14), (20 + 6 * k, 30, 16), (22 + 5 * k, 30, 16), (8, 6, 8), 5)
    case = A(0, -.86, .84); p.eyes(case, lids=11 + 40 * blink(t, .62)); p.face(sad=1.0, frown=.25, jaw=2.6 + .5 * b2, smile=-.15); return hang(p, w * .8)


def blink(t, at, width=.022): return max(0.0, 1 - abs(t - at) / width)


def hang(p, sway=0.0):
    """Loose locks and scarf tails stay plumb while she moves."""
    R = p.world("head")[0]; C = p.world("chest")[0]; own = lambda Q, k: aim(Q @ A(0, 0, 1), Q @ A(0, 0, 1) * (1 - k) + A(0, 0, 1) * k + A(sway * .01, 0, 0)); loc = lambda Q, k: Q.T @ np.array(Matrix(own(Q, k).tolist())) @ Q; p.props = {**getattr(p, "props", {}), "lock_l": (loc(R, .9), None), "curl_l": (loc(R, .75), None), "curl_r": (loc(R, .75), None), "scarf": (loc(C, .85), None)}; return p


def carousel_stand():
    """A stand-in lip, belt and case at the game's heights for previews."""
    import json as _j
    prof = [(-.05, -.40), (.05, -.40)] + [(.05 * math.cos(math.radians(a)), .35 + .05 * math.sin(math.radians(a))) for a in range(0, 181, 15)]; arc = [(math.sin(a) * LIP_R, -GAP - LIP_R + math.cos(a) * LIP_R, .40) for a in np.linspace(-.5, .5, 40)]; o = hc.sweep(arc, prof, "brushed_steel", up=(0, 0, 1)); belt_ = hc.box((3, 1.1, .04), (0, -GAP - .62, .59), mat="rubber_black"); path = os.path.join(hc.MODELS, "luggage", "suitcase_eli.glb"); out = [o, belt_]
    if os.path.exists(path):
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path); new = [q for q in bpy.data.objects if q not in before]
        for q in new:
            if q.parent is None: q.location = CASE
        out += [q for q in new if q.parent is None]
        for m in bpy.data.materials: m.name = m.name.split(".")[0] if m.name.split(".")[0] not in bpy.data.materials else m.name
    return out


def mood(p, lids=9, sad=.8, jaw=1.0):
    """Mara's resting face: tired lids, inner brows lifted, mouth corners down."""
    return hang(p.face(sad=sad, frown=.15, jaw=jaw, smile=-.2).lids(lids))


CASE = (0, -.90, .61)                 # where Eli's case stands on the belt while she reaches for it
SPOT = (.60, -.10, 0)                 # where she sets it down, on her left


def manifest():
    """The typed passenger list: a sheet with a fold, on XZ, front toward +Y (its reader)."""
    m, n = 9, 5; P = np.array([[(-.095 + .19 * i / (n - 1), .0035 * abs(j - 4) / 4 + .0015 * math.cos(3 * i), -.135 + .27 * j / (m - 1)) for i in range(n)] for j in range(m)]).reshape(-1, 3); F = facing(P, grid_faces(m, n), A(0, 1, 0)); out = [double(Part(P, F, "paper", None, box_uv(P, F)), .0006)]; r = np.random.RandomState(4); ink = []
    for i in range(17):
        z = .112 - i * .0135; x0 = .080; w = .050 + .080 * r.rand() if i else .11; ink.append([(x0, .0052, z), (x0 - w, .0052, z), (x0 - w, .0052, z - .0030), (x0, .0052, z - .0030)])
    Q = np.array(ink).reshape(-1, 3); G = facing(Q, np.arange(len(Q)).reshape(-1, 4), A(0, 1, 0)); out.append(Part(Q, G, "ink_black", None, box_uv(Q, G), ao=False)); return out


def inside(B): c, _ = waist_ring(B, 1.10); return {"prop_radio": A(0, c[1], 1.155 * B.size + B.lift), "prop_paper": A(0, c[1], 1.07 * B.size + B.lift)}


def build(B, head=True):
    parts, B.scarf_at = kept("mara", lambda: ((head_parts(B) if head else []) + dressed(B), B.scarf_at)); at = inside(B); extra = (*extra_bones(B), scarf_bone(B), ("prop_radio", at["prop_radio"], "chest"), ("prop_paper", at["prop_paper"], "chest"), ("case", A(0, 0, 0), "root")); rig = assemble("mara", parts + on_bone(handset(), 4, at["prop_radio"]) + on_bone(manifest(), 5, at["prop_paper"]), B.J, extra=extra); shade_hair(rig); rig["parts"] = 0; global PARTS; PARTS = parts; return rig


def grown(p, t):
    """Her own weariness on top of whatever a clip asks of the face, and the plumb of her loose hair."""
    for s, m in (("l", 1), ("r", -1)): b = f"brow_{s}"; p.add(b, 0, 6.5 * m, 0); p.extra[b] = p.extra.get(b, A(0, 0, 0)) + A(-.0009 * m, 0, .0006); q = f"mouth_{s}"; p.extra[q] = p.extra.get(q, A(0, 0, 0)) + A(0, 0, -.0007)
    return hang(p, getattr(p, "swing", .4 * wave(t, 1)))


class Mara(Motion):
    def __init__(self, rig, B):
        super().__init__(rig, B, PARTS, .055, grown, 1.0, "draft" in hc.ARGS); [self.prop(k, v) for k, v in inside(B).items()]; self.set_huddle(); c, _ = waist_ring(B, 1.0); self.stow = {"prop_paper": A(0, c[1], .955 * B.size + B.lift)}; self.always = ("case",); radio = Field(boxed((.056, .042, .176)), (-.10, -.09, -.16), (.10, .09, .16)); paper = Field(boxed((.19, .004, .27)), (-.16, -.07, -.21), (.16, .07, .21))
        self.grip("radio_r", "r", radio, (.066, .030, -.070), (-.75, .10, .62), (.30, .95, .05), "prop_radio", sway=2)
        for s, m in (("l", 1), ("r", -1)): self.grip("paper_" + s, s, paper, (.153 * m, .009, -.145), (-.55 * m, -.30, .78), (.50 * m, -.80, .10), "prop_paper", palm=0, tips=True, hold=("thumb", "index", "middle"), pinch=(.076 * m, 0, -.055), sway=3)
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(hc.MODELS, "luggage", "suitcase_eli.glb")); new = [o for o in bpy.data.objects if o not in before]; bpy.context.view_layer.update(); self.case = [o for o in new if o.parent is None][0]; self.grip("case_l", "l", Field([o for o in new if o.type == "MESH" and not o.name.startswith("tag")], (-.12, -.10, .17), (.12, .12, .42)), (0, .070, .345), (0, -.62, -.78), (0, -.80, .60), "case", sway=2)
        for o in new:
            for sl in o.material_slots if o.type == "MESH" else (): sl.material = hc.material(sl.material.name.split(".")[0])
        q = self.stand(lean=9, nod=24); h = q.world("head")[1]; self.lay("face_r", "r", q, "head", h + A(-.012, -.26, -.085) * self.k, (.16, .16, .97), (-.05, -1, .12), (0, 1, 0), A(-.45, -.45, -1), curl=(-4, 2, 2), limits=(40, 40, 30))

    # her hands on the handset
    def with_radio(self, p, R, at, elbow=(-.7, .15, -.8)): self.carry(p, "prop_radio", R, at); e = self.elbows.setdefault(elbow, None); e = self.easiest(p, "r", "radio_r", elbow) if e is None else e; self.elbows[elbow] = e; self.arm(p, "r", "radio_r", elbow=e, shrug=(4, 7)); return p

    def chest_place(self, p): R, o = p.world("chest"); return R @ turned(180, 8, 14), o + R @ (A(-.010, -.225, -.055) * self.k)

    def cup(self, p, R, at): return Hold(at + R @ (A(-.120, .085, -.075) * 1.0), R @ A(.72, .02, .62), R @ A(-.25, .96, .02), digits_of(Pose(self.B).fingers("l", (34, 34, 16), (36, 36, 18), (38, 38, 18), (40, 40, 18), (6, 14, 12), 3), "l"))

    def radio_hold(self, t, secs=7.0):
        p = self.stand(t, secs, lean=5, nod=13 + 2 * wave(t, 1, .3), tilt=3, look=-3); R, at = self.chest_place(p); self.with_radio(p, R, at); self.arm(p, "l", self.cup(p, R, at), elbow=A(.7, .15, -.8)); p.eyes(pitch=11 + 4 * wave(t, 1, .55), yaw=-3); p.tired = 13; return p.face(sad=.9, jaw=.6, smile=.15 * max(0, wave(t, 1)))

    def radio_receive(self, t, secs=2.8):
        a = rise(t, .04, .30); b = rise(t, .44, .82); p = self.stand(t * .4, secs, lean=5 + 4 * a * (1 - b), nod=6 + 7 * b, tilt=3 * b, look=-3 * b); Rf, af = turned(150, -10, 0), p.world("chest")[1] + A(-.08, -.50, -.06) * self.k; Rc, ac = self.chest_place(p); q = lambda R: Matrix(R.tolist()).to_quaternion(); R = np.array(q(Rf).slerp(q(Rc), b).to_matrix()); at = af + (ac - af) * b + A(0, 0, .03) * math.sin(math.pi * b); have = t >= .36
        if have: self.carry(p, "prop_radio", R, at)
        fr = Hold(*(lambda h: (h.wrist, h.f, h.b))(self.h["radio_r"].seen({"prop_radio": (R, at)})), self.h["radio_r"].digits); op = Hold(fr.wrist, fr.f, fr.b, digits_of(Pose(self.B).fingers("r", (2, 12, 8), (4, 14, 8), (8, 16, 9), (12, 18, 10), (-8, 4, 4), 5), "r")); g = rise(t, .30, .40); grab = blend_hold(op, fr, g); self.arm(p, "r", None, grab, a, elbow=A(-.7, .15, -.8), arc=(-.03, -.04, 0)); self.arm(p, "l", None, self.cup(p, Rc, ac), rise(t, .52, .86), elbow=A(.7, .15, -.8), arc=(.03, -.06, 0)); p.eyes(pitch=9, yaw=-4); return p.face(sad=.9, raise_=.4 * a * (1 - b), jaw=1.8 * a)

    def radio_listen(self, t, secs=7.0):
        p = self.stand(t, secs, lean=3, nod=7 + 1.5 * wave(t, 1, .2), tilt=-7, look=-5); R, h = p.world("head"); Rs = R @ rot("x", -36) @ rot("z", 90); at = h + R @ (A(-.103, -.051, -.006) * self.k); self.with_radio(p, Rs, at, (-.50, -.25, -1)); self.arm(p, "l", "wrap_l", elbow=A(.5, -.25, -1)); p.eyes(yaw=8 * wave(t, 1, .5) - 6, pitch=12); p.tired = 12; return p.face(sad=1.0, frown=.15, jaw=1.0 + 1.0 * max(0, wave(t, 2, .4)))

    def carousel(self, t): p = reach(self.B, t); p.shut = None; p.tired = 11; return p

    def lift_body(self, x):
        """Her body and the case through the lift, before the arms: (pose, left hand's hold, case height)."""
        tr = lambda *k: track(x, list(k)); p = Pose(self.B); p.at = tr((0, (-.030, .045, -.05)), (.50, (.0, -.055, -.085)), (.95, (.03, .0, -.03)), (1.35, (.10, .04, -.10)), (1.80, (.17, .03, -.40)), (2.10, (.16, .03, -.39)), (2.95, (.014, 0, -.012))); lean, side, turn = tr((0, (38, -4, 6)), (.50, (55, 3, -14)), (.95, (31, -3, 6)), (1.35, (24, 6, 42)), (1.80, (46, 13, 38)), (2.10, (43, 12, 36)), (2.95, (2, -1, 0))); p.spine(lean, side, turn, (.38, .18, .21, .23)); feet = lambda: p.feet((-.02 + .032 * float(tr((0, 0), (1, 0), (1.35, 1))), .02), (-.01, -.05 + .07 * float(tr((0, 0), (2.1, 0), (2.9, 1)))), (16, 10)); nod, tilt, look = tr((0, (-7, 3, 7)), (.5, (-16, 0, 6)), (1.0, (2, 0, 6)), (1.35, (-2, 0, 14)), (1.8, (-8, 0, 12)), (2.2, (0, 0, 14)), (2.95, (16, 0, 30))); p.head(nod, tilt, look, .5); p.set("clavicle_l", 0, -1, 7)
        at = tr((.60, CASE), (.80, (.02, -.74, .84)), (.98, (.10, -.60, .885)), (1.30, (.50, -.41, .86)), (1.42, (.58, -.25, .70)), (1.55, (.60, -.14, .42)), (1.80, SPOT)); yaw = float(tr((.62, 0), (.95, 6), (1.45, 82), (1.8, 90))); sway = 7 * math.sin(max(0, x - .7) * 7) * math.exp(-1.2 * max(0, x - .7)) * (.60 < x < 1.72); Rc = turned(yaw) @ turned(0, sway); p.props = {"case": (Rc, at)}; p.frames = {"case": (Rc, at)}; w = self.hold(p, "case_l").wrist; J = self.B.J; full = .985 * (np.linalg.norm(J["fore_l"] - J["upper_l"]) + np.linalg.norm(J["hand_l"] - J["fore_l"])); need = rise(x, .15, .50) * (1 - rise(x, 2.25, 2.80)); more = 0.0
        while need > 0 and more < 22 and np.linalg.norm(w - p.world("upper_l")[1]) > full: more += .5; p.spine(lean + more * need, side, turn, (.38, .18, .21, .23))
        rest = w - p.world("upper_l")[1]; over = np.linalg.norm(rest) - full
        if over > 0 and need > 0: p.at = np.asarray(p.at, float) + unit(rest) * over * need
        feet(); return p, at

    def lift(self, t, secs=3.2):
        """Left hand takes the handle, the case swings over the lip and down on her left, and she straightens. The case leaves the belt at 0.60 s and stands from 1.80 s."""
        x = t * secs; P0 = getattr(self, "_reach0", None)
        if P0 is None:
            self._reach0 = P0 = reach(self.B, 0); own = P0.world("hand_l"); f0, b0, _ = P0.hand_axes("l"); self.near = Hold(own[1], own[0] @ f0, own[0] @ b0, digits_of(P0, "l")); own = P0.world("hand_r"); f0, b0, _ = P0.hand_axes("r"); self.lip_r = Hold(own[1], own[0] @ f0, own[0] @ b0, digits_of(P0, "r")); self.bends = []; last = unit(A(.80, .45, -.30))
            for y in (.45, .62, .80, .98, 1.15, 1.30, 1.45, 1.62, 1.80, 1.95): q, _ = self.lift_body(y); last = self.easiest(q, "l", "case_l", (.7, .5, -.2), last, (1, 7)); self.bends.append((y, last))
        p, at = self.lift_body(x); own = self.hanging(p, "l", t, 4); bend = track(x, [(0, A(.80, .45, -.30)), *self.bends, (2.75, A(.5, .75, -.4))])
        if x < .60: self.arm(p, "l", self.near, "case_l", rise(x, .05, .50), elbow=bend, arc=(0, 0, .035), shrug=(2, 8))
        elif x < 1.95: self.arm(p, "l", "case_l", elbow=bend, shrug=(1, 7))
        else: self.arm(p, "l", "case_l", own, rise(x, 1.95, 2.75), elbow=bend, arc=(.02, -.05, .04))
        if x < .95: self.arm(p, "r", self.lip_r, elbow=(-.80, .60, .10), shrug=(4, -4))
        else: self.arm(p, "r", self.lip_r, self.hanging(p, "r", t, 5), rise(x, .95, 1.55), elbow=A(-.6, .7, -.3), arc=(-.06, .03, .07))
        p.eyes(tuple(at + A(0, 0, .2)) if x < 2.4 else (.75, -.9, .5), lids=9); p.tired = 10; return p.face(sad=.9, frown=.3, jaw=1.5 + 1.5 * rise(x, .4, .7) * (1 - rise(x, 1.8, 2.3)))

    def turn_look(self, t, secs=3.4):
        a = rise(t, .10, .36) * (1 - rise(t, .80, 1.0)); p = self.stand(t, secs, lean=4 * (1 - a), nod=9 * (1 - a), turn=20 * a, look=36 * a, weight=.6 - .5 * a); self.both_hang(p, t); p.eyes(yaw=22 * rise(t, .04, .14) * (1 - rise(t, .2, .36)), pitch=8 * (1 - a) + 2); return p.face(sad=.6, raise_=.5 * a, jaw=1 + 1.2 * a)

    def grief(self, t, secs=8.0):
        sob = max(0, wave(t, 2, .1)) ** 2 * wave(t, 18) * .5; p = self.stand(t, secs, lean=9 + sob, nod=24 + 2 * wave(t, 1, .2) + sob, tilt=2, weight=.2, sway=1.6); self.arm(p, "r", "face_r", elbow=A(-.45, -.45, -1), shrug=(6 + 1.4 * sob, 8)); self.arm(p, "l", "wrap_l", elbow=A(.5, -.25, -1), shrug=(5 + 1.4 * sob, 6)); p.eyes(pitch=16); p.tired = 34; return p.face(sad=1.0, frown=.9, jaw=2.0 + .8 * wave(t, 2), smile=-.5)

    def roll_call(self, t, secs=9.0):
        up = max(rise(t, .34, .40) * (1 - rise(t, .50, .56)), rise(t, .80, .85) * (1 - rise(t, .93, .99))); p = self.stand(t, secs, lean=3, nod=17 - 15 * up, look=7 * up * wave(t, 1, .1), weight=.4); p.set("chest", 2, 0, 0); _, env = self.speech(p, t, secs, 3, .8, sad=.5); R, o = p.world("chest"); self.carry(p, "prop_paper", turned(2 * wave(t, 1), 38 + 1.5 * wave(t, 2), 0), o + A(.0, -.335, -.115 - .012 * up) * self.k); [self.arm(p, s, "paper_" + s, elbow=A(.75 * m, .25, -.8)) for s, m in (("l", 1), ("r", -1))]; p.eyes(pitch=17 * (1 - up) + 1, yaw=(5 * wave(t, 6)) * (1 - up)); return p

    def wave_on(self, t, secs=3.6):
        a = rise(t, .04, .22) * (1 - rise(t, .82, 1.0)); beat = .5 - .5 * math.cos(2 * math.pi * 2 * float(np.clip((t - .18) / .64, 0, 1))); p = self.stand(t, secs, lean=3 * a, turn=14 * a, look=(6 + 16 * beat) * a, weight=.7, nod=-1); C, k = p.world("chest")[1], self.k; q = Pose(self.B); hl = Hold(C + A(.40, -.27, -.02 + .03 * beat) * k, (.86, -.48, .10), (.05, .62, -.78), digits_of(q.fingers("l", (4, 10, 6), (8, 14, 7), (12, 18, 8), (16, 20, 9), (-4, 6, 6), 5), "l")); hr = Hold(C + A(-.17 + .20 * beat, -.36 - .03 * math.sin(math.pi * beat), .02 + .04 * math.sin(math.pi * beat)) * k, (.62 + .3 * beat, -.70 + .25 * beat, .30), (-.62 + .4 * beat, -.62, -.40), digits_of(q.fingers("r", (6, 12, 7), (9, 15, 8), (12, 18, 9), (15, 20, 10), (-4, 6, 6), 5), "r")); self.arm(p, "l", None, hl, a, elbow=A(.4, .5, -.9)); self.arm(p, "r", None, hr, a, elbow=A(-.7, .2, -.8)); self.speech(p, t, secs, 9, .9 * a, sad=.4); p.eyes(yaw=6 * beat * a, pitch=1); return p


def clips(rig, B):
    M = Mara(rig, B); m = M.make; mood = dict(sad=.45)
    m("idle", 7.0, lambda t: M.idle(t, 7.0, nod=3), True, 9); m("carousel_reach", 8.0, M.carousel, True); m("carousel_lift_case", 3.2, M.lift); m("turn_look", 3.4, M.turn_look, lids=9); m("walk", 1.10, lambda t: M.walk(t, 1.10, arms=17), True, 9); m("talk_a", 6.0, lambda t: M.talk(t, 6.0, "a", mood), True, 9); m("talk_b", 7.0, lambda t: M.talk(t, 7.0, "b", mood), True, 9); m("radio_listen", 7.0, M.radio_listen, True); m("radio_receive", 2.8, M.radio_receive, lids=9); m("radio_hold", 7.0, M.radio_hold, True); m("grief", 8.0, M.grief, True); m("roll_call", 9.0, M.roll_call, True, 9); m("look_up", 4.0, M.look_up, lids=7); m("sit", 7.0, lambda t: M.sit(t, 7.0), True, 10); m("wave_on", 3.6, M.wave_on, lids=8); return M


def reel(rig, M, draft=True):
    """Every clip at three moments, and the hands that hold something."""
    F3, FR = (-1.5, -3.0, 1.35), (1.7, -2.9, 1.35); C = (0, -.12, .88); st = carousel_stand()
    def place(rg, c, t):
        far = Matrix.Translation((0, 0, -40)); on = c.startswith("carousel"); M.case.matrix_world = rg.pose.bones["case"].matrix if c == "carousel_lift_case" else far
        for o in st: o.hide_render = False; o.location.z = getattr(place, "z", {}).setdefault(o.name, o.location.z) - (0 if on and not (o in st[2:] and c == "carousel_lift_case") else 40)
    place.z = {}; T = lambda c, ts, e=F3, at=C, f=34: [(c, t, e, at, f) for t in ts]; body = T("idle", (0, 2.3, 5)) + T("walk", (0, .28, .55), (3.0, -.9, 1.1)) + T("carousel_lift_case", (.55, .80, .98, 1.3, 1.5, 1.78), (3.0, .6, 1.7), (.15, -.35, .65), 40) + T("turn_look", (.4, 1.6, 3.0)) + T("talk_a", (.8, 2.4, 4), FR) + T("talk_b", (.8, 3, 5)) + T("radio_listen", (0, 2.5, 5)) + T("radio_receive", (.7, 1.4, 2.7)) + T("radio_hold", (0, 2.5, 5)) + T("grief", (0, 2.5, 5)) + T("roll_call", (1, 4, 7.6), FR) + T("look_up", (.3, 2, 3.4)) + T("sit", (0, 2.5, 5), (2.6, -2.2, 1.2), (0, -.2, .65)) + T("wave_on", (.9, 1.6, 2.4))
    film("mara_clips", rig, body, (380, 560), 9, "flat", 12, (*st, M.case), place); near = lambda c, t, b, e=(-.30, -.36, .14), f=32: (c, t, e, (0, 0, 0), f, b)
    film("mara_holds", rig, [near("carousel_lift_case", .75, "middle0_l", (.25, -.34, .22)), near("carousel_lift_case", 1.35, "middle0_l", (.40, -.2, .15)), near("radio_listen", 0, "middle0_r", (-.45, -.25, .05)), near("radio_receive", 1.2, "middle0_r"), near("radio_hold", 0, "middle0_r", (-.15, -.50, .10)), near("radio_hold", 0, "middle0_l", (.25, -.45, .10)), near("roll_call", 1, "middle0_l", (.10, .42, .20)), near("roll_call", 1, "middle0_r", (-.35, -.35, .0)), near("grief", 1, "middle0_r", (-.40, -.45, .05), 34), near("talk_b", 3, "middle0_r", (-.25, -.42, .10)), near("sit", 1, "middle0_l", (.30, -.38, .25)), near("talk_a", 2, "head", (-.35, -.70, .05), 24)], (620, 620), 4, "flat", 20, (*st, M.case), place)


if __name__ == "__main__":
    if "probe" in hc.ARGS:
        hc.reset(); B = body()
        for a in [(), (.045, 38, -4, -.265, -.30)]:
            p = reach(B, .1, *a); print(p.contact, p.thumb); p.tell = True; w = p.world("hand_r")[1]; tips = [p.world(f"{f}2_r")[1] for f in ("index", "middle", "pinky")]; ids = p.palm_ids("r", "hand"); d = [lip(q) for q in p.skin(ids)]; print(a, "gap %.4f miss %.4f deepest %.4f" % (p.gap, p.miss, min(d)), np.round(w, 3), "shoulder", np.round(p.world("upper_r")[1], 3), "tips", [round(lip(t), 3) for t in tips],  "elbow", round(math.degrees(math.acos(unit(p.world("fore_r")[1] - p.world("upper_r")[1]) @ unit(w - p.world("fore_r")[1])))), "arm", round(np.linalg.norm(B.J["fore_r"] - B.J["upper_r"]) + np.linalg.norm(B.J["hand_r"] - B.J["fore_r"]), 3), "reach", round(np.linalg.norm(w - p.world("upper_r")[1]), 3), flush=True); W = B.W1[ids]; q = np.array(d); print("   worst by bone", {b: round(float(q[W.argmax(1) == INDEX[b]].min()), 3) for b in BONES if (W.argmax(1) == INDEX[b]).any()}, flush=True)
    if "reach" in hc.ARGS:
        hc.reset(); B = body(); r = build(B, "nohead" not in hc.ARGS); p = reach(B, .1); p.tell = True; print("audit", p.audit(), "palm gap", p.gap, flush=True); apply_pose(r, p); st = carousel_stand(); h = p.world("head")[1]; hr = p.world("middle0_r")[1]; hl = p.world("middle0_l")[1]
        studio("mara_reach", r, [((-1.35, -1.30, 1.55), (-.02, -.38, 1.13), 42), (tuple(hr + A(-.30, -.32, .26)), tuple(hr), 34), (tuple(hl + A(-.42, -.22, .12)), tuple(hl), 34), ((-2.6, -.3, 1.2), (0, -.3, .85), 38), ((1.6, -1.8, 1.4), (0, -.3, .9), 42), ((.3, -2.9, 1.3), (0, -.2, .9), 38)], (1000, 1000), light="gate", props=st)
    if "clothes" in hc.ARGS:
        hc.reset(); B = body(); r = build(B, "nohead" not in hc.ARGS); apply_pose(r, mood(Pose(B).relax("l").relax("r").eyes(pitch=3))); c = A(0, 0, .85); studio("mara_clothes", r, [(tuple(A(0, -3.4, .95)), tuple(c), 30), (tuple(A(-2.2, -2.6, 1.1)), tuple(c), 30), (tuple(A(2.2, 2.6, 1.1)), tuple(c), 30), (tuple(A(0, -1.3, 1.25)), tuple(A(0, 0, 1.22)), 30), (tuple(A(-.9, -1.0, 1.25)), tuple(A(0, 0, 1.20)), 30), (tuple(A(.4, 1.3, 1.35)), tuple(A(0, 0, 1.25)), 30)], (800, 1000), light="flat")
    if "face" in hc.ARGS:
        hc.reset(); B = body(); r = build(B); p = reach(B, .1); apply_pose(r, p); c = p.point("head", B.J["head"] + A(0, -.03, .06)); e = p.world("eye_r")[1]; studio("mara_head_ref", r, [(tuple(c + A(-.86, -.46, .03)), tuple(c), 25), (tuple(e + A(-.25, -.24, 0)), tuple(e), 14), (tuple(c + A(0, -.75, -.12)), tuple(c), 20)], (1184, 1024)); apply_pose(r, mood(Pose(B).relax("l").relax("r"))); studio("mara_head", r, head_shots(B, 24))
    if "head" in hc.ARGS:
        hc.reset(); B = body(); r = assemble("mara", head_parts(B), B.J, extra=extra_bones(B)); p = Pose(B).eyes(yaw=0, pitch=4); apply_pose(r, mood(p)); light = "flat" if "flat" in hc.ARGS else "gate"
        if "ref" in hc.ARGS: p = Pose(B).head(26, 0, 0).eyes(pitch=20); apply_pose(r, mood(p, 12)); c = p.point("head", B.J["head"] + A(0, -.03, .06)); e = p.world('eye_r')[1]; studio("mara_head_ref", r, [(tuple(c + A(-.82, -.50, .05)), tuple(c), 24), (tuple(e + A(-.25, -.30, 0)), tuple(e), 14), (tuple(e + A(.03, -.4, 0)), tuple(e + A(.03, 0, 0)), 16)], (1184, 1024), light=light)
        else: studio("mara_head", r, head_shots(B, 24), light=light)
    if "clips" in hc.ARGS or "export" in hc.ARGS:
        hc.reset(); B = body(); r = build(B, "nohead" not in hc.ARGS); M = clips(r, B)
        if "export" in hc.ARGS: exported(r, "people/mara")
        if "clips" in hc.ARGS: reel(r, M)
