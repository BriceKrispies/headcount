"""The eight people found in the ward and after it, and the wardrobe they (and Ivo) are dressed from."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mara import *
from mara import _along, _outline

TILE = {}                             # textures repeat every so many metres


# ---- cloth textures ----
def fabric(name, color, size=.12, weave="linen", res=512, rough=.85, relief=1.0):
    """A small repeating cloth texture. color(u, v) -> sRGB arrays over one tile, with u, v in 0..1."""
    y, x = np.mgrid[0:res, 0:res] / res; n = max(8, round(size / .0026)); T = 2 * np.pi; per = lambda f, p: np.sin(T * (f * x + p)) * np.sin(T * (round(f * .7) * y + p * 2))
    if weave == "knit": m = max(6, round(size / .0070)); a = m * y + .42 * np.abs(2 * ((m * 1.0 * x) % 1) - 1); h = np.abs(np.sin(T * a / 2 * 2)) ** .7 * np.abs(np.sin(T * m * x)) ** .5
    elif weave == "satin": h = .15 * np.abs(np.sin(T * n * .5 * (x + y)))
    elif weave == "fleece": r = np.random.RandomState(3); h = r.rand(res, res); h = sum(np.roll(np.roll(h, i, 0), j, 1) for i in range(-3, 4) for j in range(-3, 4)) / 49; h = (h - h.min()) / np.ptp(h)
    else: s = (np.floor(n * x) + np.floor(n * y)) % 2; h = np.where(s, np.abs(np.sin(np.pi * n * x)), np.abs(np.sin(np.pi * n * y))) ** .6
    c = np.clip(np.asarray(color(x, y), float) * (.80 + .22 * h + .025 * per(3, .1) + .02 * per(7, .4))[..., None], 0, 1); k = .9 * relief; gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; N = unit(np.stack([-gx, -gy, np.ones_like(h)], -1)); orm = np.dstack([.7 + .3 * h, np.full_like(h, rough) - .06 * h, h * 0]); TILE[name] = size; return tex_material(name, image(name + "_color", c), image(name + "_normal", N * .5 + .5, True), image(name + "_orm", orm, True)).name


def plain(*rgb): return lambda x, y: np.ones(x.shape + (3,)) * A(*rgb)


def striped(ground, line, n=3, share=.28, second=None):
    def f(x, y): t = (x * n) % 1; k = (t < share)[..., None]; c = np.where(k, A(*line), A(*ground)); return c if second is None else np.where(((t > .55) & (t < .62))[..., None], A(*second), c)
    return f


def dotted(ground, dot, n=4, r=.17):
    def f(x, y): u, v = (x * n) % 1 - .5, (y * n) % 1 - .5; o = (np.floor(x * n) + np.floor(y * n)) % 2 == 0; d = np.minimum(np.abs(u) + np.abs(v), 9); return np.where(((d < r) & o)[..., None], A(*dot), A(*ground))
    return f


def checked(a, b, n=4):
    def f(x, y): k = ((x * n) % 1 < .5).astype(float) + ((y * n) % 1 < .5); return A(*a) + (A(*b) - A(*a)) * (k / 2)[..., None]
    return f


def scaled(q):
    if q.mat in TILE and q.uv is not None and not getattr(q, "tiled", False): q.uv = q.uv / TILE[q.mat]; q.tiled = True
    return q


# ---- garments ----
def tailored(B, Q, T, mat):
    """Cloth coordinates in metres: along the trunk, sleeve or leg and round it, so stripes run straight. Each girth is a whole number of
    texture repeats, so the seam does not show."""
    J, k = B.J0, B.size; C = Q[T].mean(1); s = np.where(C[:, 0] < 0, -1.0, 1.0); a, b, c = J["upper_l"], J["fore_l"], J["hand_l"]; x = np.abs(C[:, 0]); ax = np.interp(-C[:, 2], [-a[2], -b[2], -c[2]], [a[0], b[0], c[0]]); arm = (x > ax - .055) & (C[:, 2] < a[2] + .01) & (x > a[0] - .015); leg = ~arm & (C[:, 2] < .82); size = TILE.get(mat, .1); uv = np.zeros(T.shape + (2,))
    def put(sel, centre, r0):
        if not sel.any(): return
        r0 = max(1, round(2 * np.pi * r0 * k / size)) * size / (2 * np.pi); P = Q[T[sel]]; S = np.stack([s[sel]] * 3, 1); P = P * np.stack([S, S * 0 + 1, S * 0 + 1], -1) if centre != "trunk" else P
        if centre == "trunk": d = P[..., :2] - A(0, .0); v = P[..., 2] * k; th = np.arctan2(d[..., 0], -d[..., 1])
        elif centre == "leg": zs = np.linspace(P[..., 2].min(), P[..., 2].max(), 24); band = P.reshape(-1, 3); own = [band[np.abs(band[:, 2] - z) < .03] for z in zs]; cx = [np.interp(P[..., 2], zs, diffuse_path(np.array([[(o[:, j].min() + o[:, j].max()) / 2] * 3 for o in own]), 3)[:, 0]) for j in (0, 1)]; th = np.arctan2(P[..., 0] - cx[0], -(P[..., 1] - cx[1])); v = P[..., 2] * k
        else:
            low = (P.mean(1) - b) @ unit(c - b) > 0; u = np.where(low[:, None], unit(c - b), unit(b - a)); o = np.where(low[:, None], b, b); e = unit(np.cross(u, A(0, 1, 0))); f = np.cross(u, e); d = P - o[:, None]; v = -(d * u[:, None]).sum(-1) * k; th = np.arctan2((d * f[:, None]).sum(-1), (d * e[:, None]).sum(-1))
        w = th - th[:, :1]; th = th[:, :1] + (w + np.pi) % (2 * np.pi) - np.pi; turn = size * .15 + r0 * np.pi / 2 if centre == "leg" else 0; uv[sel] = np.stack([th * r0 + turn, v], -1)     # The inner seam falls on plain ground, never on a bright line.
    put(~arm & ~leg, "trunk", .150); put(arm, "arm", .050); put(leg, "leg", .085); return uv


def panel(P, F, mat, W, uv=None, depth=.0025, ratio=1.0):
    """A finished open garment: turned hems, texture coordinates, fewer triangles."""
    T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]) if F.shape[1] == 4 else F; P2, T2, W2 = thicken(P, F, depth, W); u0 = box_uv(P, T) if uv is None else uv; q = Part(P2, T2, mat, W2, np.concatenate([u0, box_uv(P2, T2[len(T):])])); return lighten(q, ratio) if ratio < 1 else q


def upper(B, mat, hem=.86, cuff=.205, loose=.012, neck=0.0, vee=None, gap=None, flare=.012, frames=26, ratio=.25, folds=1.0, slack=.05, under=None, over=None, tight=False, seed=2, depth=.0028, wide=0.0):
    """A shirt, coat, jacket or bodice: the body's own surface lifted off, its sleeves pushed up a little and settled as cloth.
    cuff: end of the sleeve past the elbow (metres; negative is short). vee: depth of the neck opening. gap: fn(z) half opening down the front."""
    k, L = B.size, B.lift; up = B.J0["neck"][2] - 1.385; reach = np.linalg.norm(B.J0["hand_l"] - B.J0["fore_l"]); cuff = min(cuff, reach - .012); along_ = lambda c: _along(B, "l", np.abs(c) * A(1, 0, 1) + c * A(0, 1, 0))
    def keep(c, sets): x = np.abs(c[:, 0]); hole = (c[:, 2] > 1.390 + up - neck + .035 * ramp(c[:, 1], -.03, .04)) & (x < .058 + wide); fore = np.isin(sets, (11, 12)); trunk = np.isin(sets, (1, 18, 19, 20, 21, 23, 24)); return (((fore | np.isin(sets, (20, 21))) & (along_(c) < cuff + .030)) | trunk & ~np.isin(sets, (20, 21)) & (c[:, 2] > hem)) & ~hole & (c[:, 2] < 1.415 + up)
    def off(Q): x = np.abs(Q[:, 0]); return loose + .4 * loose * ramp(x, .15, .20) + .4 * loose * ramp(Q[:, 2], 1.02, .90)
    P, F, Q, N = shell(B, keep, off, 18, min(.007, loose * .7)); S = np.sign(Q[:, 0]); al = along_(Q); sh = B.J0["upper_l"]; sleeve = ramp(np.abs(Q[:, 0]), sh[0] + .020, sh[0] + .060) * (Q[:, 2] < sh[2] - .02) * (Q[:, 2] > .90) * ramp(al, -.27, -.20) * (np.abs(Q[:, 0]) - sh[0] - .02 > (1.30 + up - Q[:, 2]) * .22 - .02); rim = rim_of(F, len(P))
    low = (Q[:, 2] < 1.06) & (sleeve < .3)
    if low.any():
        zs = np.linspace(max(hem, .80), 1.06, 6); rings = [waist_ring(B, z, 48) for z in zs]; R = np.array([r for _, r in rings]); cy = np.array([c[1] for c, _ in rings]); i = np.nonzero(low)[0]; z = np.clip(Q[i, 2], zs[0], zs[-1]); c = np.stack([z * 0, np.interp(z, zs, cy), P[i, 2]], 1); d = P[i] - c; a = (np.arctan2(d[:, 1], d[:, 0]) / (2 * np.pi)) % 1 * 48; rad = np.array([np.interp(zz, zs, R[:, int(q) % 48] * (1 - q % 1) + R[:, (int(q) + 1) % 48] * (q % 1)) for zz, q in zip(z, a)]); t = ramp(Q[i, 2], 1.06, 1.0); r0 = np.linalg.norm(d[:, :2], axis=1); r1 = np.maximum(r0, rad + loose + flare * ramp(Q[i, 2], 1.0, .84)); P[i, :2] = c[:, :2] + d[:, :2] / r0[:, None] * (r0 + (r1 - r0) * t)[:, None]
    if not tight:
        ax, au = unit(B.J["hand_l"] - B.J["fore_l"]), unit(B.J["fore_l"] - B.J["upper_l"]); way = np.where(al[:, None] > 0, ax, au) * np.stack([S, S * 0 + 1, S * 0 + 1], 1); push = np.interp(al, [-.20, -.12, max(cuff, .02)], [0, .004, .026 if cuff > .05 else .006]) * sleeve; r = np.random.RandomState(seed); start = clear_of(B, P - way * push[:, None], .004); rest = P + unit(P * A(1, 1, 0) + A(0, 1e-6, 0)) * (ramp(Q[:, 2], 1.10, .92) * (1 - sleeve) * slack * .35)[:, None]; pin = np.clip(np.maximum.reduce([rim * (Q[:, 2] > 1.33 + up), .9 * np.exp(-((Q[:, 2] - 1.375 - up) / .02) ** 2), rim * sleeve, .5 * (gap is not None) * (np.abs(Q[:, 0]) < .05) * (Q[:, 1] < 0)]), 0, 1); P = drape(start + r.randn(*P.shape) * .0009, F, pin, B, frames, 0, 14, 2.5, 1.0, .3, colliders=[under] if under is not None else (), rest=rest, smooth=1)
        ang = np.arctan2(Q[:, 1] + .02, np.abs(Q[:, 0]) - sh[0] - .08); ph = al * 140 + 1.1 * np.sin(ang + .8) + 2.6 * vnoise(Q, 14, seed + 21); amp = folds * sleeve * ramp(cuff + .004 - al, 0, .030) * np.interp(al, [-.26, -.17, -.06, .02, .12, .2], [.0004, .0015, .0036, .0040, .0022, .0030]) * (.55 + .6 * np.clip(vnoise(Q * A(1, 1.6, 1), 20, seed + 22) + .5, 0, 1)); P = P + vertex_normals(P, F) * (amp * (1 - np.abs(np.sin(ph / 2)) ** .8 * 1.6))[:, None]; P = P + vertex_normals(P, F) * (folds * .0035 * vnoise(Q * A(1, 1, .35), 26, seed + 5) * (1 - sleeve))[:, None]
    P = clear_of(B, P, .003 + (.0 if tight else .0035) * sleeve)
    if over is not None: P = clear_of(None, P, .0045, surface(*over)); P = clear_of(B, P, .003)
    if under is not None: P = outside(P, (P[:, 2] < L + 1.08 * k) & (sleeve < .3), surface(*under), .004)
    W = smoothed_weights(B, P, F, 8); f = np.full(len(P), .05); front = Q[:, 1] < 0; x = np.abs(P[:, 0]) / k; z = (P[:, 2] - L) / k
    if childlike(B): x, z = np.abs(Q[:, 0]), Q[:, 2]
    if vee: f = np.where(front, x - .055 * np.clip((z - (1.375 + up - vee)) / vee, -.2, 1.2), f)
    if gap is not None: f = np.where(front, np.minimum(f, x - gap(z - up)), f)
    qx, line = np.abs(Q[:, 0]), 1.372 + up - neck + .035 * ramp(Q[:, 1], -.03, .04); b1 = B.b; arm_ = np.isin(np.unique(b1["F1"][keep(b1["P1"][b1["F1"]].mean(1), b1["set1"])]), np.unique(b1["F1"][np.isin(b1["set1"], (11, 12, 20, 21))])); f = np.minimum(f, np.maximum(line - Q[:, 2], qx - .070 - wide)); f = np.where(arm_, np.minimum(f, cuff - al), f)
    f = np.minimum(f, np.where(sleeve > .3, .05, z - hem - .012)); T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); C, T, CW, CQ, mark = isocut(P, F, f, W, Q); q = panel(C, T, mat, CW, tailored(B, CQ, T, mat), depth, ratio); q.sheet = (C, T); q.edges = [C[c] for c, closed in hem_loops(T, mark) if len(c) > 12]; return q


def lower(B, mat, waist=1.03, hem=.10, wide=(.090, .080), loose=.010, ratio=.24, frames=22, seed=4, folds=1.0, depth=.0028):
    """Trousers: legs that hang from hip and seat as tubes instead of following the calves. wide: radius at knee and hem."""
    k, L = B.size, B.lift
    def keep(c, sets): return np.isin(sets, (15, 16, 18, 19, 23, 24, 1)) & (c[:, 2] < waist) & (c[:, 2] > hem) & (np.abs(c[:, 0]) < .27)
    P, F, Q, N = shell(B, keep, lambda Q: loose * (.55 + .45 * ramp(Q[:, 2], 1.0, .92)), 14, .004); J = B.J
    for s, m in (("l", 1), ("r", -1)):
        i = np.nonzero((Q[:, 0] * m > 0) & (Q[:, 2] < .82))[0]; z = P[i, 2]; pts = np.array([J[f"foot_{s}"], J[f"shin_{s}"], J[f"thigh_{s}"]]); c = np.stack([np.interp(z, pts[:, 2], pts[:, j]) for j in (0, 1)], 1); d = P[i, :2] - c; r0 = np.linalg.norm(d, axis=1); zz = Q[i, 2]; want = np.interp(zz, [hem, .46, .70, .80], [wide[1], wide[0], .094, .098]) * k; t = ramp(zz, .82, .70); r1 = np.maximum(r0 + loose * .4, want); new = c + d / np.maximum(r0, 1e-6)[:, None] * (r0 + (r1 - r0) * t)[:, None]; new[:, 0] = np.where(new[:, 0] * m < .004, .004 * m, new[:, 0]); P[i, :2] = new
    r = np.random.RandomState(seed); rim = rim_of(F, len(P)); pin = np.clip(np.maximum(ramp(Q[:, 2], waist - .06, waist - .02), rim * (Q[:, 2] < hem + .03) * .8), 0, 1); drop = ramp(Q[:, 2], .5, hem) * .022; start = P + A(0, 0, 1) * drop[:, None] + r.randn(*P.shape) * .0008; P = drape(start, F, pin, B, frames, 0, 14, 2.0, 1.0, .3, rest=P, smooth=1)
    side = np.arctan2(Q[:, 1], np.abs(Q[:, 0]) - .11); ph = Q[:, 2] * 120 + 1.4 * np.sin(side + 1) + 2.8 * vnoise(Q, 12, seed + 1); amp = folds * np.interp(Q[:, 2], [hem, .16, .30, .42, .50, .62, .78, .86, .95], [.0042, .0046, .0016, .0030, .0034, .0010, .0030, .0014, .0003]); P = P + vertex_normals(P, F) * (amp * (1 - np.abs(np.sin(ph / 2)) ** .8 * 1.6))[:, None]; fork = np.exp(-((Q[:, 2] - .835) / .055) ** 2) * ramp(np.abs(Q[:, 0]), .085, .045); P = diffuse(P, F, 40, .6, fork); P = clear_of(B, P, .003); W = smoothed_weights(B, P, F, 6); q = panel(P, F, mat, W, tailored(B, Q, np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]), mat), depth, ratio); q.sheet = (P, F); return q


def tube(B, mat, z0=1.02, z1=.40, flare=.06, pleat=.006, folds=11, n=72, m=22, seed=8, ratio=.6, slack=.012, frames=24, close=.006):
    """The skirt of a gown or dress: gathered at z0 and hanging to z1."""
    k, L = B.size, B.lift; zs = np.linspace(z0, z1, m); levels = [z for z in (1.06, 1.0, .95, .90, .86, .82) if z <= z0 + .05]; H = [waist_ring(B, z, n) for z in levels]; R = np.array([r for _, r in H][::-1]); cy = [c[1] for c, _ in H][::-1]; lv = levels[::-1]; a = 2 * math.pi * np.arange(n) / n; u = np.stack([np.cos(a), np.sin(a), 0 * a], 1); r = np.random.RandomState(seed); w = .6 * np.sin(folds * a + 1.3 * np.sin(3 * a)) + .4 * np.sin(round(folds * 1.6) * a + 1); rows = []; widest = R.max(0)
    for z in zs: rad = np.array([np.interp(z, lv, R[:, i]) for i in range(n)]); t = ramp(z, z0, .86); rad = np.maximum(rad, widest * t) + max(0, .84 - z) * flare / .45; rows.append(A(0, np.interp(z, lv, cy), z * k + L) + u * (rad + close + w * pleat * (.25 + t))[:, None])
    P = np.array(rows).reshape(-1, 3); F = facing(P, grid_faces(m, n, False, True), lambda q: q * A(1, 1, 0)); z = np.repeat(zs, n); D = drape(P, F, np.where(z > z0 - .03, 1.0, np.where(z > z0 - .08, .4, 0)), B, frames, slack, 10, .5, 1.0, .3, smooth=1); W = np.zeros((len(P), len(BONES))); left = ramp(D[:, 0] / k, -.085, .085); th = ramp(z, .97, .70) * .82; sh = ramp(z, .52, .28) * .55
    for s, q in (("l", left), ("r", 1 - left)): W[:, INDEX[f"thigh_{s}"]] = th * (1 - sh) * q; W[:, INDEX[f"shin_{s}"]] = th * sh * q
    W[:, INDEX["hips"]] = 1 - W.sum(1); t = ramp(z, .94, 1.02)[:, None]; W = W * (1 - t) + smoothed_weights(B, D, F, 3) * t; uv = grid_uv(P, m, n, False, True); uv = uv if (F == grid_faces(m, n, False, True)).all() else uv[:, ::-1]; q = panel(D, F, mat, W, np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]]), .0028, ratio); q.sheet = (D, F); return q


def shawl(B, mat, z1=.80, seed=5, n=84, m=28, cover=.88, thick=.010, ratio=.7, over=None):
    """A blanket round the shoulders, open at the front, heavy folds falling from the shoulders."""
    k, L = B.size, B.lift; up = B.J0["neck"][2] - 1.385; zs = np.r_[np.linspace(1.392, 1.362, 5), np.linspace(1.345, z1, m - 5)] + np.r_[np.full(5, up), np.full(m - 5, up * .5)]; arms = ~np.isin(np.arange(len(B.b["P1"])), np.unique(B.b["F1"][np.isin(B.b["set1"], (9, 10, 11, 12, 17, 22, *range(64, 104)))])); P1 = B.b["P1"]; r = np.random.RandomState(seed); rows = []
    for i, z in enumerate(zs):
        sel = arms & (np.abs(P1[:, 2] - z) < max(.010, np.sort(np.abs(P1[arms, 2] - z))[24])); q = B.P1[sel][:, :2]; h = _outline(q, 0, 240); c = A(0, .5 * (h[:, 1].min() + h[:, 1].max())); d = h - c; ang = np.arctan2(d[:, 0], d[:, 1]); o = np.argsort(ang); h, ang = h[o], ang[o]; g = np.linspace(-math.pi, math.pi, 361); R = np.interp(g, ang, np.linalg.norm(h - c, axis=1), period=2 * math.pi); half = math.pi * (cover + .05 * ramp(z, 1.3, 1.4)); a = np.linspace(-half, half, n); down = ramp(z, 1.36 + up, z1); fold = (.75 * np.sin(9 * a + 1.5 * np.sin(2 * a) + .5) + .4 * np.sin(17 * a + 2)) * (.0015 + .0125 * down); big = .055 * k * down * np.abs(np.sin(a)) ** 2; rad = np.interp(a, g, R) + (.010 + .006 * down) * k + thick * .5 + fold * k + big * .4; sag = -.030 * down * np.abs(np.sin(a / 2 + .3)) ** 2 - .012 * np.sin(5 * a) * down; rows.append(np.stack([c[0] + rad * np.sin(a), c[1] + rad * np.cos(a), np.full(n, z * k + L) + sag * k], 1))
    G = np.array(rows); G[:, :, 1] += -.0; P = G.reshape(-1, 3); F = facing(P, grid_faces(m, n), lambda q: (q - A(0, 0, 0)) * A(1, 1, 0)); P = diffuse(P, F, 3, .5, 1 - rim_of(F, len(P))); P = clear_of(B, P, .006)
    if over is not None:
        for _ in range(3): P = clear_of(None, P, .016, surface(*over)); P = diffuse(P, F, 2, .5, 1 - rim_of(F, len(P)))
        P = clear_of(None, P, .015, surface(*over))
    W = smoothed_weights(B, P, F, 14); arm = W[:, [INDEX[b] for b in BONES if b.split("_")[0] in ("fore", "hand", *(f"{f}{i}" for f in FINGERS for i in range(3)))]].sum(1); W[:, [INDEX[b] for b in BONES if b.split("_")[0] in ("fore", "hand", *(f"{f}{i}" for f in FINGERS for i in range(3)))]] = 0; z = (P[:, 2] - L) / k
    for s, m_ in (("l", 1), ("r", -1)): a = W[:, INDEX[f"upper_{s}"]]; W[:, INDEX[f"upper_{s}"]] = a * .80; W[:, INDEX["chest"]] += a * .20
    W[:, INDEX["chest"]] += arm; W = diffuse(W / W.sum(1, keepdims=True), F, 10, .5); uv = grid_uv(P, m, n); uv = uv if (F == grid_faces(m, n)).all() else uv[:, ::-1]; front = Part(P, F, mat, W, uv); front = lighten(front, ratio); N = vertex_normals(front.P, front.F); back = Part(front.P - N * thick, front.F[:, ::-1], mat, front.W, front.uv[:, ::-1]); out = [front, back]
    edge = np.concatenate([G[:, 0], G[-1, 1:-1], G[::-1, -1], G[0, ::-1][1:-1]]); e = resample(np.concatenate([edge, edge[:1]]), 110)[:-1]; bv = surface(front.P, front.F); e = np.array([np.array(bv.find_nearest(Vector(p))[0]) for p in e]); e = e - A(0, 0, 0); W = front.W[[int(((front.P - p) ** 2).sum(1).argmin()) for p in e]]; out.append(strip(e, thick * .62, mat, W, 6, closed=True)); return out


def band(B, path, width, thick, mat, W=None, normals=None):
    """A flat strap following a path: sections across it, turned over at the edges."""
    p = np.asarray(path, float); t = unit(np.gradient(p, axis=0)); n = normals; s = unit(np.cross(t, n)); prof = [(-1, 0), (-1, .8), (-.85, 1), (.85, 1), (1, .8), (1, 0)]; G = np.array([p + s * (width / 2 * a) + n * (thick * b) for a, b in prof]); P = G.reshape(-1, 3); F = facing(P, grid_faces(6, len(p)), lambda c: np.repeat(n[None], 1, 0)[0][np.minimum(np.arange(len(c)) % (len(p) - 1), len(n) - 1)]); return Part(P, F, mat, W if W is not None else body_weights(B, P), box_uv(P, F))


def hem_band(B, edge, width, thick, mat, up=(0, 0, 1), sides=8):
    """Ribbing or piping along a garment's cut edge."""
    e = resample(np.asarray(edge), max(16, int(np.linalg.norm(np.diff(edge, axis=0), axis=1).sum() / .014))); return strip(diffuse_path(e, 2), thick, mat, smoothed_weights(B, e), sides)


def shoes(B, mat="leather_black", top=.11, heel=.016, ratio=.30, sole=None):
    out = [lighten(q, ratio) if q.tris() > 400 else q for q in boots(B, B.size, mat, heel, top)]
    if sole:
        for q in out: q.mat = sole if q.mat == "rubber_black" else q.mat
    return out


def buttons(B, sheet_, zs, x=0.0, r=.0065, mat="ceramic", lift=.0006):
    s = surface(*sheet_); k, L = B.size, B.lift; out = []
    for z in zs:
        for xx in (x if isinstance(x, tuple) else (x,)): c, n = on(s, A(xx * k, -.4, z * k + L), lift); out += button(B, c, n, r * k, mat)
    return out


def apron(B, mat, sheet_, top=1.24, bottom=.52, wide=.20, on_=()):
    """Bib apron tied behind, lying over what is worn beneath."""
    k, L = B.size, B.lift; bv = surface(*sheet_); m, n = 30, 21; G = np.zeros((m, n, 3)); c, r = waist_ring(B, 1.0, 72)
    for i in range(m):
        z = top + (bottom - top) * i / (m - 1); w = np.interp(z, [bottom, .95, 1.02, 1.10, top], [wide * 1.25, wide * 1.35, wide * 1.2, .115, .085])
        for j in range(n):
            e = j / (n - 1) * 2 - 1; a = e * w; h = bv.ray_cast(Vector((a * k * .98, -.6, z * k + L)), Vector((0, 1, 0))); y = h[0][1] if h[0] else None; G[i, j] = (a * k, y if y is not None and y < .06 else np.nan, z * k + L)
    for i in range(m):
        y = G[i, :, 1]; ok = ~np.isnan(y); G[i, :, 1] = np.interp(np.arange(n), np.nonzero(ok)[0], y[ok]) if ok.any() else G[i - 1, :, 1]
        if i: G[i, :, 1] = np.minimum(G[i, :, 1], G[i - 1, :, 1] + (.004 if top + (bottom - top) * i / (m - 1) < .93 else .03))
    for _ in range(3): y = G[..., 1]; q = np.pad(y, 1, mode="edge"); G[..., 1] = np.minimum(y, (q[1:-1, :-2] + q[1:-1, 2:] + q[:-2, 1:-1] + q[2:, 1:-1]) / 4)
    jj, ii = np.meshgrid(np.arange(n), np.arange(m)); G[..., 1] -= .006 + .007 * ramp(ii, 9, 16) + .004 * np.sin(jj * 1.1 + 1.2 * np.sin(ii * .2)) * ramp(ii, 10, 26); P = G.reshape(-1, 3); F = facing(P, grid_faces(m, n), A(0, -1, 0)); W = smoothed_weights(B, P, F, 4); z = np.repeat(np.linspace(top, bottom, m), n); t = ramp(z, .95, .75)[:, None] * .75; left = ramp(P[:, 0] / k, -.09, .09); H = np.zeros_like(W); H[:, INDEX["hips"]] = .3; H[:, INDEX["thigh_l"]] = .7 * left; H[:, INDEX["thigh_r"]] = .7 * (1 - left); W = W * (1 - t) + H * t
    if on_:     # It moves with the cloth it lies on, so sitting never pushes a knee through it.
        OP = np.concatenate([q.P for q in on_]); OW = np.concatenate([q.W for q in on_]); near = tree(OP); W = diffuse(np.array([OW[[j for _, j, _d in near.find_n(p, 8)]].mean(0) for p in P]), F, 8, .5); np.put_along_axis(W, np.argsort(-W, 1)[:, 4:], 0, 1); W = W / W.sum(1, keepdims=True)
    cloth = panel(P, F, mat, W, None, .002); out = [double(cloth, .0012)]
    for q in on_: tuck(q, cloth, margin=.034, reach=.10)
    a = 2 * math.pi * np.arange(72) / 72; u = np.stack([np.cos(a), np.sin(a), 0 * a], 1); ring = []
    for i in range(72): h = bv.ray_cast(Vector(c + u[i] * (r[i] + .07 * k)), Vector(-u[i])); ring.append((np.array(h[0]) if h[0] else c + u[i] * r[i]) + u[i] * .004)
    ring = np.array(ring); sel = [i % 72 for i in range(-6, 43)]; out.append(band(B, ring[sel], .022 * k, .002, mat, None, u[sel])); back = ring[18]
    for s in (-1, 1): loop_ = smooth_curve(np.array([back, back + A(.05 * s, .020, .012) * k, back + A(.085 * s, .018, -.020) * k, back + A(.040 * s, .022, -.012) * k, back + A(0, .012, 0) * k]), 22); out.append(strip(loop_, .0055 * k, mat, np.repeat(body_weights(B, back[None]), 22, 0), 5, .35)); tail = smooth_curve(np.array([back + A(0, .010, 0), back + A(.025 * s, .022, -.08) * k, back + A(.040 * s, .020, -.17) * k]), 14); out.append(strip(tail, .0060 * k, mat, np.repeat(body_weights(B, back[None]), 14, 0), 5, .3))
    for s in (-1, 1):
        a0 = G[0, 0 if s < 0 else -1]; neck = B.J["neck"]; pts = [a0, *[on(bv, A(x * s * k, -.4, z * k + L), .004, (0, 1, 0))[0] for x, z in ((.078, 1.30),)], neck + A(.074 * s, -.020, .022) * k, neck + A(.050 * s, .062, .040) * k, neck + A(0, .078, .040) * k]; path = smooth_curve(np.array(pts), 26); path = clear_of(None, path, .004, bv); path = clear_of(B, path, .006); nn = np.array([unit(p - np.array([0, neck[1] + .01, p[2] - .05])) for p in path]); t = unit(np.gradient(path, axis=0)); nn = unit(nn - t * (nn * t).sum(1, keepdims=True)); out.append(double(band(B, path, .020 * k, .002, mat, None, nn)))
    return out


# ---- hair ----
def comb(B, S, tex, n, flow, length, vol, seed=0, wave=(.0015, .05), width=.0060, per=1, segs=10, weight=None, grey=0.0, lift=.6, gravity=1.0, thin=1.0, gap=.0045, fold=.45, spread=.004, cut=None, taper=.45, face=0.0, part=0.0):
    """Locks grown root by root: each follows flow(point, direction) over the head and then hangs. length, vol: metres or fn(direction)."""
    r = np.random.RandomState(seed); k = B.size; P, N, P0 = S.roots(n, seed, weight); C = S.C; paths = []; f = lambda q, d: q(d) if callable(q) else q
    for i in range(n):
        d = S.outward(P[i]); L = f(length, d) * k * (.8 + .35 * r.rand()); st = L / 18; p = P[i].copy(); path = [p.copy()]; v = f(vol, d) * k; go = unit(N[i] * lift + flow(p, d))
        for j in range(18):
            q = S.outward(p); w = flow(p, q); low = ramp(-(p - C)[2] / k, .035, .085); w = unit(w * (1 - low * gravity) + A(0, 0, -1) * low * gravity + A(*(r.randn(3) * .10))); go = unit(go * .45 + w * .55); p = p + go * st; R = S.skull(unit(p - C)[None])[0] if low < .8 else 0; h = v * min(1, (j + 1) / 4) * (.7 + .5 * (i % 7) / 7); d2 = np.linalg.norm(p - C)
            if R and d2 < R + h: p = C + unit(p - C) * (R + h)
            path.append(p.copy())
        q = np.array(path)
        if face:  # Hair that would hang before the face is drawn aside, to the side of the parting it grows on.
            e = (q - C) / k; m = 1 if e[0, 0] >= part else -1; t = ramp(-e[:, 1], .005, .045) * ramp(-e[:, 2], -.062, -.020); x = e[:, 0] * m; q[:, 0] += m * k * np.maximum(0, face + .006 * r.rand() - x) * t; q[:, 1] += k * .030 * t * ramp(-e[:, 1], .05, .09)
        q = curl(resample(q, 34), wave[0] * k, wave[1] * k * (.8 + .4 * r.rand()), r.rand() * 6.3, S.outward(resample(q, 34)), .6, .4); q = S.clear(q, gap * k)
        if cut is not None:
            under = np.nonzero(q[:, 2] < C[2] + (cut(S.outward(q[17])) + r.randn() * .0025) * k)[0]; q = q[:max(5, under[0])] if len(under) else q
        paths.append(q)
    o = locks(paths, per, spread * k, width * k, lambda p: S.outward(p), seed, segs, (.985, 1) if cut is not None else (.85, 1), .0003, tex, grey, fold, taper); return o


def worn(q, bone="head"): return q.rigid(bone)


# ---- a person ----
def face_of(B, name, painter, res=1024, share=.32, scalp=None, eye=None, brows=170, brow_mat="hair", brow_len=.0068, thin=0.0, lashes_=(16, 8), hidden=None, eyes_open=True):
    """The head: baked skin, eyes, lashes, brows and teeth."""
    neck = B.J0["neck"][2] - .080; low = low_region(B, "head", lambda c: (c[:, 2] > neck) & (~hidden(c) if hidden is not None else True), None); m = Skin(B, name + "_skin", res).bake("head", painter, low[:4]); q = Part(low[0], low[1], m.name, low[4], low[3], N=low[2]); E = np.minimum(np.linalg.norm(q.P - B.J["eye_l"], axis=1), np.linalg.norm(q.P - B.J["eye_r"], axis=1)) / B.size; M = np.linalg.norm((q.P - (B.J["mouth_l"] + B.J["mouth_r"]) / 2) / B.size / A(1.5, 1, 1), axis=1); nose = np.linalg.norm((q.P - (B.J["eye_l"] + B.J["eye_r"]) / 2) / B.size - (A(*LAND[B.sex]["nose"]) - A(0, base_joints(B.sex)["eye_l"][1], base_joints(B.sex)["eye_l"][2]) + A(0, .008, .006)), axis=1); q = lighten(q, min(1, 7000 * share / .36 / q.tris()), np.clip(np.maximum.reduce([ramp(E, .022, .014), ramp(M, .031, .023), .97 * ramp(nose, .032, .020), .95 * seams(q), .75 * ramp(np.abs(q.P[:, 0]) / B.size, .068, .074) * (np.abs(q.P[:, 2] - B.J["eye_l"][2] + .025 * B.size) < .045 * B.size), .55 * (q.P[:, 1] < B.J["head"][1] - .035 * B.size)]), 0, 1)); e = eye_texture(name + "_eye", **(eye or {}), res=256); out = [q]
    for s in SIDES: out += [eyeball(B, s, e.name, 16, 9), lashes(B, s, count=lashes_, width=.0006)]
    if brows: out.append(brow_hairs(B, brows, brow_len, brow_mat, .0006 if brows < 120 else .00045, thin=thin))
    return out + [lighten(t, .35) if t.tris() > 300 else t for t in teeth(B)]


def seams(q):
    """1 at vertices where the texture is cut, so reducing triangles does not smear one skin island into another."""
    v = q.F.ravel(); uv = q.uv.reshape(-1, 2); lo = np.full((len(q.P), 2), 9.0); hi = -lo; np.minimum.at(lo, v, uv); np.maximum.at(hi, v, uv); return ((hi - lo).max(1) > 1e-4).astype(float)


def hands_of(B, name, painter, res=512, share=.15, past=-.02):
    low = low_region(B, "hands", lambda c: _along(B, "l", np.abs(c) * A(1, 0, 1) + c * A(0, 1, 0)) > past); m = Skin(B, name + "_hands", res).bake("hands", painter, low[:4]); q = Part(low[0], low[1], m.name, low[4], low[3], N=low[2]); return lighten(q, share, .8 * seams(q))


# ---- faces ----
def features(sex, nose=0.0, long_nose=0.0, bridge=0.0, lips=0.0, jaw=0.0, chin=0.0, cheek=0.0, bone=0.0, fold=0.0, ridge=0.0, age=0.0, bags=0.0, ears=0.0, heavy=0.0, extra=None):
    """A distinct face from the base head. Values are roughly -1..1; age 0..1 deepens folds and loosens the lower face."""
    s = Sculpt(sex); L, J = LAND[sex], base_joints(sex); E, M = J["eye_l"], J["mouth_l"]; ez, mz, N, W, C = E[2], (L["line"]), A(*L["nose"]), A(*L["wing"]), A(*L["chin"]); mm = .001
    if nose: s.push(W, (.0065, .014, .008), (.0022 * nose, 0, 0)); s.swell(N, (.011, .012, .009), .0010 * nose, False)
    if long_nose: s.push(N, (.010, .013, .011), (0, -.0022 * long_nose, -.0024 * long_nose), False)
    if bridge: s.push((0, N[1] + .022, ez - .010), (.007, .02, .014), (0, -.0022 * bridge, 0), False)
    if lips: s.push((0, -.153, mz + .007), (.017, .012, .0055), (0, -.0016 * lips, .0006 * lips), False); s.push((0, -.152, mz - .0065), (.015, .012, .0055), (0, -.0018 * lips, -.0009 * lips), False)
    if jaw: s.push((.052, -.055, mz - .018), (.018, .04, .022), (.0045 * jaw, 0, 0))
    if chin: s.push(C, (.016, .02, .014), (0, -.0030 * chin, -.0022 * chin), False)
    if cheek: s.swell((.043, -.100, mz + .012), (.018, .03, .018), .0034 * cheek)
    if bone: s.push((.052, -.100, L["cheek"][2] + .010), (.016, .03, .012), (.0024 * bone, -.0020 * bone, 0)); s.push((.046, -.098, mz + .015), (.013, .03, .014), (-.0026 * bone, .0012 * bone, 0))
    if fold: s.push((E[0], E[1] - .006, ez + .0085), (.015, .02, .0045), (0, -.0010 * fold, -.0022 * fold)); s.push((E[0] - .012, E[1], ez), (.005, .02, .006), (0, -.0008 * fold, -.0010 * fold))
    if ridge: s.push((.018, -.140, ez + .020), (.016, .02, .007), (0, -.0024 * ridge, -.0008 * ridge))
    if ears: s.scale((.075, -.04, ez - .025), (.012, .03, .035), (1 + .25 * ears, 1 + .1 * ears, 1 + .15 * ears))
    if heavy: s.swell((0, -.092, C[2] - .020), (.040, .055, .022), .0045 * heavy, False); s.swell((.050, -.070, mz - .010), (.020, .04, .022), .0040 * heavy); s.swell((0, -.085, C[2] - .045), (.045, .04, .020), .0040 * heavy, False)
    if bags: s.swell((E[0] - .002, E[1] - .006, ez - .0120), (.013, .02, .0048), .0013 * bags); s.push((.043, -.120, ez + .0146), (.011, .02, .006), (0, -.0012 * bags, -.0020 * bags))
    if age:
        a = age; s.crease([(W[0] + .002, N[2] - .0045), (W[0] + .007, N[2] - .0115), (W[0] + .012, mz + .0145), (W[0] + .015, mz + .0045)], .0034, .0010 * a, .8, (1, 0, .35)); s.crease([(.0285, mz - .006), (.0300, mz - .012), (.0295, mz - .020)], .0022, .0006 * a, .6, (1, 0, 0)); s.crease([(.0190, ez - .008), (.0240, ez - .015), (.0310, ez - .0185), (.0390, ez - .018)], .0026, .0007 * a, .8, (0, 0, 1)); s.swell((.045, -.085, mz - .022), (.013, .03, .009), .0024 * a); s.push((.046, -.095, mz + .012), (.014, .03, .015), (-.0030 * a, .0014 * a, -.0006 * a))
        for i, z in enumerate((.034, .042, .050)): s.crease([(x, ez + z + .0012 * math.sin(x * 90 + i) - 2.0 * x * x) for x in np.linspace(-.040, .040, 9)], .0016, .00055 * a * (1 - .2 * i), .6, None, False)
        s.crease([(.0050, ez + .012), (.0044, ez + .019), (.0052, ez + .026)], .0013, .0006 * a, .6); [s.crease([(x, z0 + C[2] - 1.440 + 4 * x * x * .9) for x in np.linspace(-.036, .036, 7)], .0014, .0008 * a, .6, None, False) for z0 in (1.402, 1.388)]
        if a > .7: s.push((0, -.100, C[2] - .034), (.012, .03, .024), (0, -.005 * a * max(0, 1 - heavy), 0), False); s.push((.045, -.110, mz + .020), (.015, .03, .016), (-.0024 * a, .0030 * a, 0)); s.push((.058, -.080, ez + .020), (.014, .03, .018), (-.0024 * a, 0, 0))
    if extra: extra(s, E, mz, N, C)
    return s


def lines(sex, age):
    """Fine lines baked into the skin's normal map: crow's feet, forehead, under the eyes, over the lip."""
    s = Sculpt(sex); L, E = LAND[sex], base_joints(sex)["eye_l"]; mz, ez = L["line"], E[2]; a = age
    for i in range(6): z = ez + .030 + .0052 * i; s.crease([(x, z - 2.0 * x * x + .0010 * math.sin(70 * x + 2 * i)) for x in np.linspace(-.042, .042, 11)], .0008, .00022 * a, .5, None, False)
    for t0, l in ((26, .014), (8, .017), (-9, .017), (-25, .014), (-40, .010)): t = math.radians(t0); s.crease([(.0515 + math.cos(t) * l * k, ez + math.sin(t) * l * k - .0012 * k * k) for k in (0, .33, .66, 1)], .00055, .00026 * a, .6)
    for i in range(6): z = ez - .0082 - i * .0020; s.crease([(.020 + .0012 * i, z + .0006), (.030, z - .0018 - .0002 * i), (.042 - .0008 * i, z + .0002)], .00045, .00014 * a, .5)
    for i in range(6): x = .002 + i * .0042; s.crease([(x, mz + .0115 - i * .0006), (x * 1.06, mz + .0170 - i * .0006)], .0005, .00018 * a, .4)
    for i in range(4): s.crease([(.040 + .004 * i, mz + .030 - .002 * i), (.047 + .003 * i, mz + .014), (.049 + .002 * i, mz - .004)], .0006, .00016 * a, .4)
    return s


def away(K, bias=(0, 0, 0)):
    K = unit(A(*K)); b = A(*bias)
    return lambda p, q: unit(q * (q @ K) - K + b - q * (b @ q))


def scalp_of(sex, recede=0.0, side=0.0, color=(.05, .04, .035), soft=.006): return (color, lambda c: ramp(hairline(c.P, sex, recede, side) + .004 * vnoise(c.P, 220, 5) + .0035 * vnoise(c.P * A(1, .3, 1), 700, 6), -soft * .8, soft) * (np.abs(c.P[:, 0]) < .079))


def smooth_neck(paint, k=.25):
    """Tone down the base body's neck creases for the young."""
    tag = repr({a: v for a, v in inspect.getclosurevars(paint).nonlocals.items() if not callable(v)})
    def f(c): tag; c.cav = c.cav * (k + (1 - k) * ramp(c.P[:, 2], c.L["chin"][2] - .012, c.L["chin"][2] + .004)); return paint(c)
    return f


def under_hair(sex, recede=0.0, side=0.0): return lambda c: (hairline(c, sex, recede, side) > .018) & (np.abs(c[:, 0]) < .080)


def moustache(B, count=210, mat="hair", length=.012, width=.0007, seed=4, grey=.0):
    r = np.random.RandomState(seed); L = LAND[B.sex]; F3 = B.b["F3"][region(B.b, 3, "head")]; bv = BVHTree.FromPolygons(B.b["P3"].tolist(), F3.tolist()); mz = L["line"]; out, nor = [], []
    for i in range(count):
        x = (r.rand() * 2 - 1) * .028; z = mz + .0115 + .0065 * r.rand() - .10 * abs(x) + .001; a = math.radians(-90 + np.sign(x) * (18 + 1500 * abs(x)) * .9); path, nn = [], []; l = length * (.7 + .5 * r.rand())
        for q in np.linspace(0, 1, 5): px, pz = x + math.cos(a) * l * q, z + math.sin(a) * l * q; h = bv.ray_cast(Vector((px, -.3, pz)), Vector((0, 1, 0))); g = F3[h[2]]; n = unit(B.N3[g].mean(0)); path.append(B.P3[g].mean(0) + n * (.0004 + .0034 * math.sin(math.pi * min(1, q + .15)) ** .7) * B.size); nn.append(n)
        out.append(np.array(path)); nor.append(np.array(nn))
    p = ribbon(out, width * B.size, mat, normals=nor); p.W = body_weights(B, np.array([p_[0] for p_ in out]), 3)[p.own]; return p


# ---- the people ----
class One:
    """One survivor's recipe: how to build and how they carry themselves."""
    def __init__(self, make, **motion): self.make, self.motion = make, motion


def girl():
    """a: a girl of ten in striped pyjamas, black bob."""
    def soft(s, E, mz, N, C): s.scale((E[0], E[1], E[2]), (.022, .03, .015), (1.10, 1, 1.16)); s.push((0, -.10, C[2]), (.05, .06, .030), (0, .004, .0065), False); s.push(N, (.012, .02, .014), (0, .0060, .0040), False); s.push((0, -.15, E[2] - .012), (.012, .03, .016), (0, .0048, 0), False); s.push((.050, -.06, mz - .018), (.022, .05, .024), (-.0050, 0, .002)); s.push((.070, -.125, 1.200), (.062, .06, .062), (0, .050, 0)); s.push((0, -.10, 1.20), (.05, .05, .07), (0, .010, 0), False); s.push((.10, 0, 1.0), (.05, .12, .07), (-.004, 0, 0))
    B = Body("female", features("female", nose=-.9, bridge=-1.1, lips=.2, cheek=1.1, fold=1.2, extra=soft), {"spine1": .88, "spine2": .88, "chest": .86, "clavicle": .80, "upper": .82, "fore": .82, "hand": .86, "thigh": .80, "shin": .82, "neck": .84}, 1.385, .010, {"chest": .86, "spine1": .92, "spine2": .88, "hips": .84, "upper": .84, "fore": .86, "thigh": .78, "shin": .82, "clavicle": .84, "neck": .80, "hand": .86}); tone = (.78, .605, .485); hair = hair_texture("tex_sv_a_hair", (.050, .042, .040), (.12, .10, .09), (.0, .0), 256, 4, .62).name; S = Scalp(B, margin=.0); K = (0, .30, .95); pj = fabric("tex_sv_a_pyjama", striped((.80, .77, .70), (.42, .53, .60), 3, .34, (.62, .24, .20)), .075)
    P = face_of(B, "tex_sv_a", smooth_neck(face_painter(tone, .0, .75, .25, (.68, .37, .33), .55, under_eye=.30, seed=31, sweat=.2, brow=((.10, .08, .07), .45), scalp=scalp_of("female")), .10), 1024, .36, eye=dict(iris=(.060, .032, .018), white=(.72, .67, .62)), brows=70, brow_mat=hair, lashes_=(14, 5), hidden=under_hair("female")); vol = lambda d: .010 + .004 * ramp(d[:, 2] if d.ndim > 1 else d[2], 0, .7); P.append(lighten(hair_cap(S, lambda d: vol(d) * .75 * B.size, hair, .001), .30)); line = lambda d: -.012 if d[1] < -.50 and abs(d[0]) < .72 else -.112; P.append(worn(comb(B, S, hair, 230, away(K), .26, lambda d: float(vol(d)), 5, (.0005, .12), .0150, 1, 9, gap=.005, fold=.25, cut=line, taper=.06))); edge = lambda c: np.exp(-(hairline(c) / .010) ** 2) * (c[:, 1] < -.06) * (np.abs(c[:, 0]) < .055) + .002; P.append(worn(comb(B, S, hair, 60, away(K), .15, .010, 6, (.0005, .12), .0120, 1, 8, edge, gap=.005, fold=.25, cut=lambda d: -.012, taper=.06)))
    lo = lower(B, pj, 1.02, .085, (.080, .072), .010); up = upper(B, pj, .85, .20, .012, neck=-.004, vee=.055, seed=3, under=lo.sheet); tuck(lo, up); P += [up, lo, *neckline(B, pj, .036, .024, over=up.sheet, wear=up), *buttons(B, up.sheet, height(B, A(1.27, 1.18, 1.09, 1.00, .91)), 0, .0065, "cloth_white"), hands_of(B, "tex_sv_a", hand_painter(tone, .0, .7, .2, 3, (.80, .58, .50)), past=.075), *shoes(B, "upholstery_orange", .085, .010)]; return B, P
    

def howell():
    """b: a thin man of about thirty, brown hair, pullover over a collar, grey trousers."""
    B = Body("male", features("male", nose=-.4, long_nose=.6, bridge=.5, jaw=-.7, chin=.3, bone=.7, ears=.8, bags=.5, ridge=.3, age=.18), {"neck": 1.06}, 1.80, .014, {"chest": .90, "spine1": .88, "spine2": .88, "hips": .92, "upper": .84, "fore": .90, "thigh": .88, "shin": .90, "neck": .90}); tone = (.745, .565, .470); hair = hair_texture("tex_sv_b_hair", (.20, .135, .090), (.30, .22, .16), (.02, .05), 256, 7, .72).name; S = Scalp(B); knit = fabric("tex_sv_b_knit", plain(.30, .355, .30), .056, "knit", rough=.92)
    P = face_of(B, "tex_sv_b", smooth_neck(face_painter(tone, .25, .8, .7, (.62, .36, .31), .55, stubble=.55, stubble_color=(.24, .17, .12), under_eye=.75, seed=41, wrinkles=lines("male", .3), brow=((.22, .15, .10), .5), scalp=scalp_of("male", color=(.17, .115, .08))), .5), 1024, .36, eye=dict(iris=(.10, .15, .15)), brows=80, brow_mat=hair, lashes_=(12, 5), hidden=under_hair("male")); vol = lambda d: .012 + .014 * ramp(d[2] if d.ndim == 1 else d[:, 2], .1, .85); P.append(lighten(hair_cap(S, lambda d: vol(d) * .75 * B.size, hair, .003), .30)); P.append(worn(comb(B, S, hair, 820, away((.25, .55, .80), (.62, -.12, 0)), lambda d: .030 + .034 * float(ramp(d[2], .2, .8)), lambda d: float(vol(d)), 8, (.0010, .080), .0050, 1, 5, gravity=.35, fold=.3, lift=.25, taper=True)))
    sh = upper(B, "cloth_shirt", 1.20, -.10, .005, neck=-.008, vee=.030, tight=True, ratio=.20); lo = lower(B, "cloth_dark", 1.02, .075, (.082, .078), .010); up = upper(B, knit, .875, .215, .013, neck=.006, vee=.080, folds=1.1, flare=.006, seed=5, over=sh.sheet, under=lo.sheet); tuck(sh, lo, up); P += [sh, up, lo, *[hem_band(B, e, 0, .0042, knit) for e in up.edges], *neckline(B, "cloth_shirt", over=up.sheet, wear=up), hands_of(B, "tex_sv_b", hand_painter(tone, .3, .9, .3, 5), past=.075), *shoes(B, "leather_brown", .10, .022)]; return B, P


def height(B, z):
    """Where a height on the ordinary adult body lies on this one, before its overall size: a child's trunk sits lower."""
    names = ("foot_l", "shin_l", "thigh_l", "spine1", "spine2", "chest", "neck"); a = [B.J0[n][2] for n in names]; b = [(B.J[n][2] - B.lift) / B.size for n in names]; return np.interp(z, a, b) + np.maximum(np.asarray(z) - a[-1], 0)


def childlike(B): return abs(height(B, B.J0["neck"][2]) - B.J0["neck"][2]) > .06


def neckline(B, mat, spread_=.042, tall=.030, over=None, wear=None):
    """A turned-down shirt collar round the neck."""
    k, L = B.size, B.lift; up = B.J0["neck"][2] - 1.385; K = [(-.012, -.088, 1.352), (-.040, -.068, 1.368), (-.060, -.034, 1.392), (-.064, .000, 1.414), (-.054, .034, 1.430), (-.030, .054, 1.438), (0, .060, 1.441)]; O = [(-spread_, -.100, 1.310), (-.070, -.076, 1.330), (-.084, -.036, 1.360), (-.086, .004, 1.384), (-.070, .044, 1.396), (-.036, .068, 1.400), (0, .074, 1.401)]; full = lambda q: smooth_curve(np.array(q + [(-x, y, z) for x, y, z in q[-2::-1]]) + A(0, 0, up), 37); K, O = full(K), full(O)
    if childlike(B): c0 = B.J0["neck"]; c1 = (B.J["neck"] - A(0, 0, L)) / k; K, O = [(q - c0) * A(.80, .72, .72) + c1 + A(0, -.006, -.004) for q in (K, O)]
    K, O = K * k + A(0, 0, L), O * k + A(0, 0, L); G = np.array([[a + (b - a) * t + A(0, 0, .007 * math.sin(math.pi * min(1, t * 1.2))) * k for t in np.linspace(0, 1, 6)] for a, b in zip(K, O)]); P = clear_of(B, G.reshape(-1, 3), np.tile(np.linspace(.006, .015, 6), len(K)) * k); P = P if over is None else clear_of(None, P, .0055 * k, surface(*over)); st = np.array([[a - A(0, 0, .030 * t) * k for t in (0, .5, 1)] for a in K]).reshape(-1, 3); st = clear_of(B, st, .004); c = B.J["neck"]; F = facing(P, grid_faces(len(K), 6), lambda q: (q - c) * A(1, 1, 0) + A(0, 0, .02)); F2 = facing(st, grid_faces(len(K), 3), lambda q: (q - c) * A(1, 1, 0)); W = smoothed_weights(B, P, F, 5)
    if wear is not None:     # The leaf of the collar lies on this garment and moves with it.
        near = tree(wear.P); t = np.tile(ramp(np.linspace(0, 1, 6), .15, .6), len(K))[:, None]; W = W * (1 - t) + np.array([wear.W[[j for _, j, _d in near.find_n(p, 5)]].mean(0) for p in P]) * t; np.put_along_axis(W, np.argsort(-W, 1)[:, 4:], 0, 1); W = W / W.sum(1, keepdims=True)
    return [double(panel(P, F, mat, W, None, .002), .0015), double(Part(st, F2, mat, smoothed_weights(B, st, F2, 3), box_uv(st, F2)), .001)]


def old_man():
    """c: a tall stooped man past eighty: pyjamas, moss cardigan, white fringe of hair, spectacles."""
    B = Body("male", features("male", nose=.6, long_nose=1.1, bridge=.3, lips=-.9, jaw=-.5, bone=1.0, ears=1.6, bags=1.1, ridge=.7, age=1.35), {}, 1.77, .012, {"chest": (.90, .96, 1), "spine1": .92, "spine2": .90, "hips": .92, "upper": .76, "fore": .84, "thigh": .82, "shin": .84, "neck": .86}); tone = (.755, .600, .510); hair = hair_texture("tex_sv_c_hair", (.66, .64, .60), (.78, .76, .72), (.3, .3), 256, 9, .75).name; S = Scalp(B); card = fabric("tex_sv_c_cardigan", plain(.33, .315, .19), .056, "knit", rough=.93); pj = fabric("tex_sv_c_pyjama", striped((.63, .66, .68), (.27, .32, .42), 3, .20), .08)
    P = face_of(B, "tex_sv_c", face_painter(tone, 1.0, .85, 1.6, (.60, .40, .36), .5, stubble=.45, stubble_color=(.70, .68, .66), under_eye=.9, seed=52, wrinkles=lines("male", 1.7)), 1024, .47, eye=dict(iris=(.13, .17, .19), white=(.66, .58, .50)), brows=90, brow_mat=hair, brow_len=.0095, lashes_=(9, 4)); fringe = lambda c: (1 - ramp(c[:, 2], base_joints("male")["eye_l"][2] + .030, base_joints("male")["eye_l"][2] + .055)) * (hairline(c, "male") > .004); P.append(worn(comb(B, S, hair, 1050, away((0, .1, 1), (0, .6, 0)), .028, .0055, 10, (.0009, .05), .0033, 1, 4, fringe, fold=.4, gravity=.6, taper=True, gap=.002)))
    top = upper(B, pj, .90, .20, .006, neck=-.012, vee=.05, tight=True, ratio=.20); lo = lower(B, pj, 1.02, .080, (.084, .086), .012); up = upper(B, card, .835, .20, .016, neck=.004, gap=lambda z: np.interp(z, [.8, 1.05, 1.30, 1.40], [.030, .008, .052, .060]), flare=.010, seed=6, folds=1.2, over=top.sheet, under=lo.sheet); tuck(top, lo, up); P += [top, up, lo, *[hem_band(B, e, 0, .0050, card) for e in up.edges], *buttons(B, up.sheet, (1.10, 1.02, .94), .020, .0085, "leather_brown"), *neckline(B, pj, over=up.sheet, wear=up), hands_of(B, "tex_sv_c", hand_painter(tone, 1.0, .9, 1.6, 7), past=.075), *shoes(B, "cloth_blanket", .080, .012), *spectacles(B)]; return B, P


def spectacles(B, up=0.0, tilt=0.0, mat="dark_steel", lens="glass_clear", wide=.0215, tall=.0170, round_=True):
    """Wire spectacles sitting on the nose, or pushed up on the head when up > 0 (metres up and back along the skull)."""
    k = B.size; E = (B.J["eye_l"] + B.J["eye_r"]) / 2; bv = surface(B.P1, B.b["F1"][np.isin(B.b["set1"], (2, 3, 4, 5, 17, 22))]); out = []; n = 28; c0 = E + A(0, -.034, -.004) * k; ear = [np.array([m * .078, -.030, B.J0["eye_l"][2] + .004]) for m in (1, -1)]; ear = [(np.array([q[0] * k, 0, 0]) + A(0, E[1] + .092 * k, E[2] + .004 * k)) for q in ear]; T = np.eye(3); off = A(0, 0, 0)
    for m in (1, -1):
        c = c0 + A(m * .0335, .002, 0) * k; ring = np.array([c + A(math.cos(a) * wide, .0035 * abs(math.cos(a)) * (1 if math.cos(a) * m > 0 else .3), math.sin(a) * tall) * k for a in 2 * math.pi * np.arange(n) / n]); out.append(strip(ring, .0011 * k, mat, None, 5, closed=True)); q = np.concatenate([[ring.mean(0)], ring]); F = np.array([(0, i + 1, (i + 1) % n + 1) for i in range(n)]); out.append(Part(q, facing(q, F, A(0, -1, 0)), lens, None, box_uv(q, F), ao=False)); h = c + A(m * wide, .0035, .004) * k; e = ear[0 if m > 0 else 1]; out.append(strip(smooth_curve(np.array([h, h + A(m * .006, .006, .001) * k, h + (e - h) * .55 + A(m * .002, 0, .001) * k, e, e + A(-m * .002, .012, -.016) * k]), 16), .0011 * k, mat, None, 5))
    out.append(strip(smooth_curve(np.array([c0 + A(-.0125, .001, .002) * k, c0 + A(0, -.003, .0055) * k, c0 + A(.0125, .001, .002) * k]), 9), .0012 * k, mat, None, 5))
    if up:
        piv = (ear[0] + ear[1]) / 2; R = rot("x", -tilt)
        for q in out: q.P = piv + (q.P - piv) @ R.T
        # Slid back along the temples until the frames rest on the head.
        back = R @ A(0, 1, 0); rim = np.concatenate([q.P for q in out if q.mat == mat and np.ptp(q.P[:, 0]) < .06 * k and len(q.P) > 90])[::3]; lo, hi = 0.0, .09 * k
        def room(t):
            d = 9
            for p in rim + back * t: h = bv.find_nearest(Vector(p)); d = min(d, (p - np.array(h[0])) @ np.array(h[1]))
            return d
        for _ in range(14): mid = (lo + hi) / 2; lo, hi = (mid, hi) if room(mid) > .0035 * k else (lo, mid)
        for q in out: q.P = q.P + back * lo
    return [q.rigid("head") for q in out]


def gown_woman():
    """d: a woman of about thirty-five in a ward gown, long red-brown hair, bare forearms, slippers."""
    B = Body("female", features("female", nose=-.5, long_nose=.3, lips=.5, bone=.8, chin=.2, bags=.6, age=.25), {"thigh": 1.02, "shin": 1.02}, 1.69, .010, {"chest": .97, "spine1": .95, "upper": .92, "fore": .95}); tone = (.800, .625, .540); hair = hair_texture("tex_sv_d_hair", (.300, .130, .070), (.40, .20, .12), (.04, .06), 256, 13, .60).name; S = Scalp(B, side=-.004); gown = fabric("tex_sv_d_gown", dotted((.70, .755, .755), (.32, .47, .56), 4), .09, rough=.88)
    P = face_of(B, "tex_sv_d", smooth_neck(face_painter(tone, .3, 1.0, 1.8, (.70, .40, .36), .6, under_eye=.95, seed=63, wrinkles=lines("female", .35), brow=((.30, .16, .10), .45), scalp=scalp_of("female", side=-.004, color=(.30, .16, .10))), .5), 1024, .36, eye=dict(iris=(.075, .135, .085)), brows=90, brow_mat=hair, lashes_=(16, 7), hidden=under_hair("female", 0, -.004)); vol = lambda d: .011 + .010 * ramp(d[2] if d.ndim == 1 else d[:, 2], 0, .8); P.append(lighten(hair_cap(S, lambda d: vol(d) * .70 * B.size * (.30 + .70 * ramp(d[:, 1], -.88, -.25)), hair, .003, soft=26), .30)); flow = lambda p, q: away((.18 + .0, -.10, .98), (0, .55, 0))(p, q); P.append(worn(comb(B, S, hair, 410, away((.18, -.45, .87), (0, .75, 0)), lambda d: .24 + .10 * float(ramp(d[1], -.3, .5)), lambda d: float(vol(d)), 14, (.0040, .15), .0095, 1, 12, lambda c: 1 + 7 * np.exp(-(hairline(c, "female", 0, -.004) / .011) ** 2) * (c[:, 1] < -.03), gap=.009, fold=.4, taper=True, face=.070, part=.018)))
    P[-1] = long_hair(B, P[-1]); up = upper(B, gown, .97, -.045, .013, neck=.012, folds=.8, seed=7, flare=.004, ratio=.30); sk = tube(B, gown, 1.02, .50, .050, .007, 9); P += [up, sk, *sash(B, gown, merged(up.sheet, sk.sheet)), *hem_tie(B, gown), hands_of(B, "tex_sv_d", hand_painter(tone, .3, .9, .9, 9), 512, .26, -.16), *shins(B, "tex_sv_d", tone), *shoes(B, "cloth_white", .075, .010)]; return B, P


def long_hair(B, q):
    """Hair that reaches the shoulders lies on them: its ends follow the neck and chest instead of swinging as a board."""
    z = q.P[:, 2]; n = B.J["neck"][2]; t = ramp(z, n + .045 * B.size, n - .050 * B.size)[:, None]; W = np.zeros((len(q.P), len(BONES))); W[:, INDEX["head"]] = 1; C = np.zeros_like(W); C[:, INDEX["chest"]] = 1; q.W = W * (1 - t) + C * t; return q


def sash(B, mat, sheet_, z=1.012, wide=.030):
    """A self-coloured waistband over the join of bodice and skirt."""
    bv = surface(*sheet_); c, r = waist_ring(B, z, 72); a = 2 * math.pi * np.arange(73) / 72; u = np.stack([np.cos(a), np.sin(a), 0 * a], 1); d = []
    for i in range(72): q = [bv.ray_cast(Vector(c + A(0, 0, h) + u[i] * (r[i] + .075 * B.size)), Vector(-u[i])) for h in (-.012, 0, .012)]; d.append(max([np.linalg.norm((np.array(x[0]) - c)[:2]) for x in q if x[0]] or [r[i] + .012]))
    d = np.array(d); d = np.maximum(d, (np.roll(d, 1) + d + np.roll(d, -1)) / 3); d = np.r_[d, d[0]]; return [double(band(B, c + u * (d + .001)[:, None], wide, .0025, mat, None, u))]


def hem_tie(B, mat):
    c, r = waist_ring(B, 1.0, 72); a = 2 * math.pi * np.arange(73) / 72; u = np.stack([np.cos(a), np.sin(a), 0 * a], 1); r = np.r_[r, r[0]]; return [band(B, c + u * (r + .017)[:, None], .014, .003, mat, None, u)]


def shins(B, name, tone, lo=.05, hi=.62, ratio=.22, share=("shin", "foot", "thigh")):
    """Bare lower legs under a gown, with the plain skin material."""
    b = B.b; C = b["P1"][b["F1"]].mean(1); F = b["F1"][np.isin(b["set1"], (15, 16, 23, 24, 13, 14)) & (C[:, 2] > lo) & (C[:, 2] < hi)]; used, inv = np.unique(F, return_inverse=True); m = fabric(name + "_leg", plain(*tone), .10, "fleece", 128, .55, .12); P = B.P1[used].copy(); z = P[:, 2]; top = z.max(); t = ramp(z, top - .16, top - .04) * .42
    for q, m_ in (("l", 1), ("r", -1)): J = np.array([B.J[f"{b_}_{q}"] for b_ in ("foot", "shin", "thigh")]); i = np.nonzero(P[:, 0] * m_ > 0)[0]; c = np.stack([np.interp(z[i], J[:, 2], J[:, j]) for j in (0, 1)], 1); P[i, :2] = c + (P[i, :2] - c) * (1 - t[i])[:, None]     # Slimmer where the skirt hides it, so a stride never pushes it through.
    return [lighten(Part(P, inv.reshape(-1, 4), m, B.W1[used], N=B.N1[used]), ratio)]


def bride():
    """e: a young woman with dark skin and cropped coils, a cream bridal jacket over a white dress."""
    B = Body("female", features("female", nose=1.2, bridge=-.8, lips=1.3, bone=.7, cheek=.3, chin=.2), {"thigh": 1.03}, 1.72, .022, {"spine1": .96}); tone = (.355, .225, .160); hair = hair_texture("tex_sv_e_hair", (.040, .034, .032), (.10, .09, .08), (.0, .02), 256, 15, .90).name; S = Scalp(B, side=-.002); satin = fabric("tex_sv_e_satin", plain(.82, .775, .69), .10, "satin", 256, .42, .5); lace = fabric("tex_sv_e_dress", dotted((.83, .82, .79), (.74, .725, .69), 6, .22), .06, rough=.7)
    P = face_of(B, "tex_sv_e", smooth_neck(face_painter(tone, .1, .45, .2, (.40, .20, .175), .75, under_eye=.35, seed=74, sweat=.7, brow=((.035, .028, .025), .7), scalp=scalp_of("female", side=-.002, color=(.05, .038, .034))), .7), 1024, .36, eye=dict(iris=(.075, .040, .022), white=(.70, .64, .58)), brows=90, brow_mat=hair, lashes_=(18, 7), hidden=under_hair("female", 0, -.002)); vol = lambda d: .016 + .012 * ramp(d[2] if d.ndim == 1 else d[:, 2], -.1, .8); P.append(lighten(hair_cap(S, lambda d: vol(d) * .80 * B.size, hair, .008), .30)); P.append(worn(comb(B, S, hair, 1150, lambda p, q: unit(np.cross(q, A(math.sin(p[2] * 900), math.cos(p[0] * 700), math.sin(p[1] * 800)))), .017, lambda d: float(vol(d)) * .95 + .0040, 16, (.0022, .011), .0070, 1, 4, gravity=0, fold=.6, lift=.35)))
    bod = upper(B, lace, .97, -.20, .005, neck=.040, tight=True, ratio=.22, wide=.01); sk = tube(B, lace, 1.02, .16, .115, .011, 13, 84, 26, ratio=.6); jk = upper(B, satin, .945, .19, .011, neck=.004, gap=lambda z: np.interp(z, [.9, 1.02, 1.15, 1.30, 1.40], [.075, .030, .018, .050, .064]), folds=.8, flare=.012, seed=9, over=bod.sheet, under=sk.sheet); tuck(bod, sk, jk); P += [bod, sk, jk, *[hem_band(B, e, 0, .0036, satin) for e in jk.edges], *buttons(B, jk.sheet, (1.16, 1.12, 1.08), (-.026, .026), .0062, "ceramic"), *flower(B, jk.sheet), hands_of(B, "tex_sv_e", hand_painter(tone, .1, .3, .1, 11, (.58, .40, .33)), past=.075), *shins(B, "tex_sv_e", tone, .05, .34), *shoes(B, "cloth_white", .075, .024)]; return B, P


def flower(B, sheet_):
    """A small cloth rose pinned at the left breast."""
    c, n = on(surface(*sheet_), A(.078 * B.size, -.4, 1.255 * B.size + B.lift), .003); R = aim((0, 0, 1), n); out = []; w = body_weights(B, c[None])
    for ring, (cnt, rad, tilt) in enumerate(((5, .015, 25), (5, .010, 48), (3, .005, 70))):
        for i in range(cnt):
            a = 2 * math.pi * (i / cnt + ring * .13); G = np.array([[(u * .010 * (1 - .3 * v), v * .013, .003 * (1 - u * u) + .002 * v * v) for u in np.linspace(-1, 1, 5)] for v in np.linspace(0, 1, 4)]).reshape(-1, 3); G = G @ rot("x", tilt).T + A(0, rad * .4, .001 * ring); G = G @ rot("z", math.degrees(a)).T; Pp = c + (G * B.size) @ R.T; F = facing(Pp, grid_faces(4, 5), n); out.append(double(Part(Pp, F, "cloth_white", np.repeat(w, len(Pp), 0), box_uv(Pp, F)), .0005))
    return out


def cook():
    """f: the ship's cook, heavy, forty-five, thick moustache: double-breasted whites, checked trousers, neckerchief, cap."""
    B = Body("male", features("male", nose=1.0, long_nose=.4, bridge=.5, lips=.4, jaw=1.0, cheek=1.0, heavy=1.4, ridge=.5, bags=.8, age=.35), {"neck": .92}, 1.73, .016, {"chest": (1.10, 1.22, 1), "spine2": (1.16, 1.42, 1), "spine1": (1.18, 1.46, 1), "hips": (1.12, 1.22, 1), "upper": 1.18, "fore": 1.10, "thigh": 1.14, "shin": 1.05, "neck": 1.14, "clavicle": 1.05}); tone = (.560, .395, .290); hair = hair_texture("tex_sv_f_hair", (.060, .050, .046), (.30, .29, .28), (.08, .15), 256, 17, .75).name; S = Scalp(B); chk = fabric("tex_sv_f_check", checked((.80, .79, .76), (.16, .17, .20), 5), .075)
    P = face_of(B, "tex_sv_f", face_painter(tone, .5, .7, .4, (.47, .26, .22), .6, stubble=.8, stubble_color=(.12, .11, .11), under_eye=.8, seed=85, wrinkles=lines("male", .5), sweat=.8, brow=((.06, .05, .045), .7), scalp=scalp_of("male", color=(.10, .08, .07))), 1024, .36, eye=dict(iris=(.070, .038, .020)), brows=100, brow_mat=hair, brow_len=.0085, lashes_=(12, 5)); P.append(moustache(B, 210, hair)); P.append(worn(comb(B, S, hair, 480, away((0, .2, .98), (0, .4, 0)), .015, .004, 18, (.0006, .05), .0044, 1, 5, lambda c: .02 + (c[:, 2] < base_joints("male")["eye_l"][2] + .030 + .25 * np.maximum(0, c[:, 1] + .02)), gravity=.7, gap=.0025, lift=.15, taper=True)))
    lo = lower(B, chk, 1.02, .080, (.094, .088), .010); up = upper(B, "cloth_white", .845, .12, .014, neck=.002, flare=.010, folds=1.1, seed=10, under=lo.sheet); tuck(lo, up); P += [lo, up, *buttons(B, up.sheet, (1.27, 1.20, 1.13, 1.06), (-.040, .040), .0085, "cloth_white", .001), *kerchief(B, "cloth_oxblood"), *cap(B, S, "cloth_white"), hands_of(B, "tex_sv_f", hand_painter(tone, .5, .7, .3, 13), 512, .16, .04), *apron(B, "cloth_white", merged(up.sheet, lo.sheet), .99, .50, .150, (lo, up))[:2], *shoes(B, "leather_black", .10, .022)]; return B, P


def merged(*sheets):
    P, F, n = [], [], 0
    for p, f in sheets: f = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]) if f.shape[1] == 4 else f; P.append(p); F.append(f + n); n += len(p)
    return np.concatenate(P), np.concatenate(F)


def cap(B, S, mat, tall=.040):
    """A soft round cook's cap: a band and a sunken crown."""
    k = B.size; C = S.C; n = 40; a = 2 * math.pi * np.arange(n) / n; T = rot("x", 14); base_ = []
    for w in a:
        d = T @ A(math.cos(w), math.sin(w), .42); d = unit(d); base_.append(C + d * (S.skull(d[None])[0] + .0050 * k))
    base_ = np.array(base_); up = T @ A(0, 0, 1); c = base_.mean(0); r = base_ - c; rows = []
    for h, s in ((-.004, 1.0), (.008, 1.012), (.020, 1.015), (.0215, .985), (.027, 1.045), (.036, 1.06), (tall + .006, 1.02), (tall + .008, .86), (tall + .006, .60), (tall + .008, .30), (tall + .008, .02)): rows.append(c + r * s * (1 + (.018 * np.sin(9 * a + h * 90))[:, None] * (h > .03)) + up * h * k)
    P = np.array(rows).reshape(-1, 3); e = P - C; l = np.linalg.norm(e, axis=1); P = C + e * np.maximum(1, (S.skull(unit(e)) + .010 * k) / l)[:, None]; F = facing(P, grid_faces(len(rows), n, False, True), lambda q: q - (c + up * .02)); return [Part(P, F, mat, None, box_uv(P, F)).rigid("head")]


def kerchief(B, mat):
    """A cloth knotted at the throat: Mara's scarf without its tails, in another colour."""
    q = scarf(B, B.size)
    if B.sex == "male":
        for p in q: p.P = p.P + A(0, -.002, .012) * B.size; p.P = clear_of(B, p.P, .002) if len(p.P) > 600 else p.P
    out = []
    for p in q[:4]:
        p.mat = mat
        if p.W.shape[1] > len(BONES): p.W = np.repeat(body_weights(B, B.scarf_at[None]), len(p.P), 0)
        out.append(lighten(p, .16 if p.tris() > 1500 else .4))
    return out


def kitchen_woman():
    """g: a broad woman in her fifties from the galley: blue work dress, long apron, headscarf, cardigan sleeves pushed up."""
    B = Body("female", features("female", nose=.7, lips=-.3, jaw=.6, cheek=1.0, heavy=1.1, bags=.8, age=.55), {"neck": .94}, 1.60, .014, {"chest": (1.12, 1.16, 1), "spine2": (1.20, 1.26, 1), "spine1": (1.20, 1.28, 1), "hips": (1.16, 1.18, 1), "upper": 1.22, "fore": 1.14, "thigh": 1.16, "shin": 1.12, "neck": 1.12}); tone = (.770, .575, .490); hair = hair_texture("tex_sv_g_hair", (.30, .27, .25), (.52, .50, .48), (.4, .4), 256, 19, .75).name; S = Scalp(B); dress = fabric("tex_sv_g_dress", dotted((.27, .345, .44), (.62, .66, .68), 5, .14), .07); head = fabric("tex_sv_g_scarf", dotted((.55, .20, .16), (.82, .76, .64), 4, .18), .08)
    P = face_of(B, "tex_sv_g", face_painter(tone, .6, 1.5, .8, (.62, .35, .31), .5, under_eye=.7, seed=96, wrinkles=lines("female", .65), sweat=.7, brow=((.30, .24, .20), .4), scalp=scalp_of("female", color=(.36, .32, .30))), 1024, .36, eye=dict(iris=(.10, .16, .20)), brows=70, brow_mat=hair, lashes_=(12, 5), hidden=under_hair("female")); vol = lambda d: .016 + .012 * ramp(d[:, 1], -.2, .8); q = hair_cap(S, lambda d: vol(d) * B.size, "x", .003); q.mat = head; q.uv = box_uv(q.P, q.F); P.append(q); edge = lambda c: np.exp(-(hairline(c) / .007) ** 2) * (c[:, 1] < .0) + .001; P.append(worn(comb(B, S, hair, 90, away((0, -.75, .55), (0, .6, .1)), .045, .006, 20, (.0025, .05), .0068, 1, 7, edge, gravity=.2)))
    up = upper(B, dress, .97, .02, .009, neck=-.010, vee=.045, folds=.9, seed=11, ratio=.3); sk = tube(B, dress, 1.02, .40, .060, .008, 11); P += [up, sk, *neckline(B, "cloth_white", .046, over=up.sheet, wear=up), *apron(B, "cloth_white", merged(up.sheet, sk.sheet), 1.235, .46, .155, (up, sk)), hands_of(B, "tex_sv_g", hand_painter(tone, .6, 1.5, .5, 15), 512, .16, -.08), *shins(B, "tex_sv_g", tone, .05, .52), *shoes(B, "leather_black", .10, .020)]; return B, P


def ruth():
    """h: Ruth, near seventy: short white waves, nightdress, grey blanket held round her shoulders, slippers."""
    B = Body("female", features("female", nose=.3, long_nose=.6, bridge=.3, lips=-.6, bone=.7, bags=1.0, age=.95, ears=.5), {}, 1.60, .012, {"chest": .98, "spine1": 1.04, "spine2": 1.02, "upper": .92, "fore": .92, "shin": .90, "neck": .90}); tone = (.690, .510, .405); hair = hair_texture("tex_sv_h_hair", (.60, .585, .56), (.76, .75, .73), (.35, .35), 256, 23, .70).name; S = Scalp(B, side=-.002); night = fabric("tex_sv_h_night", striped((.76, .70, .70), (.60, .45, .48), 4, .10), .06); blanket = fabric("tex_sv_h_blanket", striped((.36, .39, .44), (.22, .25, .32), 1, .16, (.50, .47, .42)), .21, "fleece", rough=.95, relief=2.2)
    P = face_of(B, "tex_sv_h", face_painter(tone, .95, .8, 1.5, (.55, .33, .29), .5, under_eye=.95, seed=107, wrinkles=lines("female", 1.0), brow=((.45, .42, .40), .35), scalp=scalp_of("female", side=-.002, color=(.60, .53, .48))), 1024, .38, eye=dict(iris=(.085, .060, .035), white=(.66, .59, .52)), brows=60, brow_mat=hair, lashes_=(10, 4), hidden=under_hair("female", 0, -.002)); vol = lambda d: .018 + .012 * ramp(d[2] if d.ndim == 1 else d[:, 2], -.1, .8); P.append(lighten(hair_cap(S, lambda d: vol(d) * .76 * B.size * (.35 + .65 * ramp(d[:, 1], -.88, -.30)), hair, .006, soft=22), .30)); P.append(worn(comb(B, S, hair, 420, away((-.2, -.35, .9), (0, .45, 0)), .080, lambda d: float(vol(d)), 24, (.0050, .048), .0092, 1, 9, lambda c: 1 + 5 * np.exp(-(hairline(c, "female", 0, -.002) / .011) ** 2) * (c[:, 1] < -.03) + 1.5 * ramp(c[:, 2], 1.58, 1.62), gravity=.7, fold=.45, taper=True, face=.066)))
    up = upper(B, night, .97, .20, .010, neck=-.012, folds=1.0, seed=12, ratio=.24); sk = tube(B, night, 1.02, .22, .070, .008, 11); wrap = shawl(B, blanket, over=merged(up.sheet, sk.sheet)); belt_ = sash(B, night, merged(up.sheet, sk.sheet)); [tuck(q, wrap[0], margin=.12) for q in (up, sk)]; P += [up, sk, *belt_, *wrap, hands_of(B, "tex_sv_h", hand_painter(tone, .95, .7, 1.3, 17), past=.075), *shins(B, "tex_sv_h", tone, .05, .34), *shoes(B, "upholstery_orange", .080, .010)]; return B, P


PEOPLE = {"a": One(girl, stoop=0), "b": One(howell, stoop=4, girth=.012), "c": One(old_man, stoop=11, girth=.018), "d": One(gown_woman, stoop=2, girth=.012), "e": One(bride, stoop=0, girth=.030), "f": One(cook, stoop=2, girth=.055), "g": One(kitchen_woman, stoop=4, girth=.060), "h": One(ruth, stoop=9, girth=.050)}


def within(parts, budget):
    """Bring a person inside the triangle budget: cloth, hands and shoes give way evenly; faces, eyes and hair keep what they have."""
    free = [q.tris() > 240 and not any(w in q.mat for w in ("skin", "hair", "eye", "teeth", "rubber", "steel", "glass")) for q in parts]; have = sum(q.tris() for q, f in zip(parts, free) if f); fixed = sum(q.tris() for q in parts) - have; ratio = (budget - fixed) / have; print(f"  fixed {fixed}, cloth {have}, ratio {ratio:.2f}", flush=True)
    return parts if ratio >= 1 else [lighten(q, max(.2, ratio)) if f else q for q, f in zip(parts, free)]


def raise_person(letter):
    B, P = PEOPLE[letter].make(); P = within([scaled(q) for q in P], 24900); return assemble(f"survivor_{letter}", P, B.J), B, P


def survivor_clips(rig, B, P, letter):
    M = Motion(rig, B, P, quick="draft" in hc.ARGS, **PEOPLE[letter].motion); M.set_huddle(); m = M.make; old, child = letter in "ch", letter == "a"; mood = dict(sad=.5); cyc = .92 if child else 1.16 if old else 1.10; lids = 12 if old else 7
    m("idle", 6.0, lambda t: M.idle(t, 6.0, nod=4), True, lids); m("walk", cyc, lambda t: M.walk(t, cyc, arms=12 if old else 18, lift=.040 if old else .055), True, lids); m("wait_huddle", 7.0, M.huddle, True, lids); m("sleep", 7.0, M.sleep, True); m("wake", 3.4, M.wake); m("wake_glass", 4.0, M.wake_glass, lids=lids); m("look_back", 3.4, M.look_back, lids=lids); m("look_up", 4.0, M.look_up, lids=lids); m("sit", 6.0, M.sit, True, lids); m("talk_a", 5.0, lambda t: M.talk(t, 5.0, "a", mood), True, lids); return M


def survivor_reel(rig, letter, h):
    z = h * .53; T = lambda c, ts, e, at, f: [(c, t, e, at, f) for t in ts]; f = 34 * h / 1.7; film(f"survivor_{letter}_clips", rig, T("idle", (0, 3), (-1.5, -3.0, 1.35), (0, -.1, z), f) + T("walk", (0, .28, .55), (3.0, -.9, 1.1), (0, -.1, z), f) + T("wait_huddle", (0,), (1.5, -3.0, 1.35), (0, -.1, z), f) + T("wait_huddle", (3,), (0, -2.6, 1.35), (0, -.1, h * .68), f * .5) + T("sleep", (0,), (2.6, -1.6, 1.9), (0, 0, .1), 34) + T("wake", (1.0, 1.9, 2.8), (2.9, -.3, .7), (0, 0, .35), 36) + T("wake_glass", (.8, 2.5), (2.4, -2.2, 1.35), (0, -.2, z), f) + T("look_back", (1.6,), (-1.5, -3.0, 1.35), (0, -.1, z), f) + T("sit", (1,), (2.6, -2.2, 1.2), (0, -.2, .6), f) + T("talk_a", (2.2,), (1.6, -2.9, 1.35), (0, -.1, z), f), (380, 560), 8, "flat", 12)


def portrait(rig, letter, B):
    """Head from three sides, the whole figure from three, and the hands."""
    k = B.size; H = B.J["head"] + A(0, -.03, .055) * k; far = lambda a, d, z=0: tuple(H + A(math.sin(math.radians(a)) * d, -math.cos(math.radians(a)) * d, z)); top = B.P1[:, 2].max(); mid = (0, 0, top * .5); g = lambda a: (3.6 * math.sin(math.radians(a)), -3.6 * math.cos(math.radians(a)), top * .62); studio(f"survivor_{letter}", rig, [(far(0, .95), tuple(H), 20), (far(38, .95), tuple(H), 20), (far(90, .95), tuple(H), 20), (g(0), mid, 32 * top / 1.7), (g(35), mid, 32 * top / 1.7), (g(180), mid, 32 * top / 1.7)], (640, 860), 24, "flat", 6)


if __name__ == "__main__":
    for letter in [a for a in hc.ARGS if a in PEOPLE] or list(PEOPLE):
        hc.reset(); rig, B, P = raise_person(letter)
        if "clips" in hc.ARGS or "export" in hc.ARGS:
            survivor_clips(rig, B, P, letter)
            if "export" in hc.ARGS: exported(rig, f"people/survivor_{letter}")
            if "clips" in hc.ARGS: survivor_reel(rig, letter, B.P1[:, 2].max())
        if "look" in hc.ARGS: at_rest(rig); portrait(rig, letter, B)
