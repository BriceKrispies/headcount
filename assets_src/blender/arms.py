"""The player's arms: canvas jacket sleeves, work gloves (leather fingers and palm, knit back), and every first-person hand action. References 01, 03 and 05.

Model origin = the camera, view along -Y, up +Z, the player's right hand at -X. Hands are fitted to the exported weapon meshes, and the
bone `weapon` carries the weapon's origin, so the game keeps hand and weapon together by drawing the arms at
(its weapon matrix) x inverse(weapon bone)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from people import *
from people import _hash

CUT = {"thumb": (1, .80), "index": (1, .84), "middle": (1, .82), "ring": (1, .84), "pinky": (1, .86)}      # where the end of a finger starts: joint, share of the way to the next
COVER = .0020        # how far the glove stands off the skin on the fingers; the grips stop the skin .0022 short of what is held
CHAIN = [("arm", "upper"), ("fore", "fore"), ("hand", "hand")] + [(f"{f}{i}", f"{f}{i}") for f in FINGERS for i in range(3)]
PROPS = ("prop_radio", "prop_medkit", "prop_shell", "prop_tag")
AWAY = A(0, .60, -.60)       # behind the camera: where props wait while a clip does not use them


def arm_pose(B): p = Pose(B); p.loose = 34; return p


def body():
    B = Body("male", height=1.80); C = (B.J["eye_l"] + B.J["eye_r"]) / 2 + A(0, -.012, 0); B.eye = C; B.P1 = B.P1 - C; B.P3 = B.P3 - C; B.J = {k: v - C for k, v in B.J.items()}; B.lift = -C[2]; return B


def tipward(Q, J, k=1.0):
    """Metres past the start of a finger's last joint (negative before it) for base-body points of either hand."""
    X = Q * np.stack([np.sign(Q[:, 0]), Q[:, 0] * 0 + 1, Q[:, 0] * 0 + 1], 1); best = np.full(len(Q), 9.0); out = np.full(len(Q), -.02)
    for f, (i, at) in CUT.items():
        a, b, c = J[f"{f}{i}_l"], J[f"{f}{i + 1}_l"], J[f"{f}{i + 2}_l"]; u = unit(b - a); t = (X - a) @ u; e = A(*a) + u * np.clip(t, -.012, np.linalg.norm(b - a) + np.linalg.norm(c - b) + .01)[:, None]; bent = np.linalg.norm(X - (b + (c - b) * np.clip((X - b) @ unit(c - b) / np.linalg.norm(c - b), 0, 1)[:, None]), axis=1); d = np.minimum(np.linalg.norm(X - e, axis=1), bent); m = d < best; best[m] = d[m]; out[m] = np.maximum(t, 0)[m] * 1.0 + np.minimum(t, 0)[m] - np.linalg.norm(b - a) * at
    return out


class Digits:
    """Where a point lies on a hand, in the base body's space: along which finger, how far, on its back or its pad side."""
    WEB = {"thumb": .30, "index": .40, "middle": .42, "ring": .40, "pinky": .36}      # where leather takes over from knit, as a share of the first bone

    def __init__(self, J):
        self.H = J["hand_l"]; self.fwd = unit(J["middle1_l"] - self.H); wide = unit(J["index0_l"] - J["pinky0_l"]); b = unit(np.cross(wide, self.fwd)); self.back = b * np.sign(b[0]); self.wide = unit(np.cross(self.fwd, self.back)); self.chain = {f: np.array([J[f"{f}{i}_l"] for i in range(4)]) for f in FINGERS}; self.up = {}
        for f, c in self.chain.items(): ax = unit(c[3] - c[1]); u = self.back + A(0, -1, 0) * .1 if f != "thumb" else A(.45, -.25, .75); self.up[f] = unit(u - ax * (u @ ax))
        self.long = {f: np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))] for f, c in self.chain.items()}

    def at(self, X):
        """X mirrored to the left hand. Returns the finger's index, metres along it, height above its axis (toward the back), offset sideways, distance."""
        n = len(X); best = np.full(n, 9.0); out = [np.zeros(n, int)] + [np.zeros(n) for _ in range(3)]
        for k, f in enumerate(FINGERS):
            c, L = self.chain[f], self.long[f]
            for i in range(3):
                a = c[i]; ax = unit(c[i + 1] - a); l = L[i + 1] - L[i]; t = (X - a) @ ax; tc = np.clip(t, -.02 if i == 0 else 0, l + (.02 if i == 2 else 0)); q = X - a - ax * tc[:, None]; d = np.linalg.norm(q, axis=1); m = d < best; best[m] = d[m]; u = unit(self.up[f] - ax * (self.up[f] @ ax)); v = np.cross(ax, u); out[0][m] = k; out[1][m] = L[i] + tc[m]; out[2][m] = q[m] @ u; out[3][m] = q[m] @ v
        return (*out, best)

    def marks(self, X, N):
        """Everything painted or raised on the glove at points X with normals N, both mirrored to the left hand."""
        k, s, u, w, r = self.at(X); pick = lambda fn: np.array([fn(f) for f in FINGERS])[k]; L1, L2 = pick(lambda f: self.long[f][1]), pick(lambda f: self.long[f][2]); web = pick(lambda f: self.WEB[f]) * L1; along = (X - self.H) @ self.fwd; d = N @ self.back; thumb = k == 0; over = unit(np.stack([u, w], 1)); m = dict(k=k, s=s, u=u, w=w, along=along, d=d)
        finger = (s - web) * np.where(r < .022, 1, 0) - np.where(r < .022, 0, .01); palm = np.minimum((.10 - d) * .014, along + .004); m["edge"] = np.maximum(finger, palm); m["finger"] = ramp(finger, -.0004, .0004); m["leather"] = ramp(m["edge"], -.0003, .0003)
        ovals = []
        for c, a, b, f0 in ((L1, .0112, .0068, 0), (L2, .0070, .0052, 1), (np.where(thumb, -9, 0), .0125, .0088, 2)):
            back = ramp(over[:, 0], .15, .45) if f0 < 2 else ramp(d, .35, .6); e = (np.abs((s - c) / a) ** 2.6 + np.abs((w / b)) ** 2.6) ** (1 / 2.6); ovals.append(np.where(back > .02, e + (1 - back) * .6, 9))
        m["pads"] = ovals; m["fold"] = [s - L1, s - L2]; m["under"] = ramp(-over[:, 0], -.25, .15); return m


def glove_painter(g):
    """Worn dark leather with stitched seams, padded knuckles and dark creases; charcoal knit on the back of the hand and the wrist."""
    def paint(P, N):
        X = P * np.stack([np.sign(P[:, 0]), P[:, 0] * 0 + 1, P[:, 0] * 0 + 1], 1); M = N * np.stack([np.sign(P[:, 0]), P[:, 0] * 0 + 1, P[:, 0] * 0 + 1], 1); m = g.marks(X, M); n = len(P); L = m["leather"]; F = m["finger"]; big, mid, fine = fbm(P, 45, 3, 5), fbm(P, 170, 3, 9), fbm(P, 900, 2, 13); bump = lambda x, w: np.exp(-(x / w) ** 2); dash = lambda q, p=.0030: ramp(np.sin(np.pi * 2 * q / p), -.35, .05)
        # Leather: grain, wrinkles that gather at the joints, rubbed paler where the hand bears on things.
        cell = np.abs(vnoise(P, 520, 21)) + .6 * np.abs(vnoise(P, 900, 22)); h = -.00007 * ramp(cell, .22, .0); wr = ramp(1 - np.abs(vnoise(P * A(1, 1, 1), 95, 31)) * 7, 0, 1) * ramp(mid, -.3, .5); h -= .00016 * wr; dark = .35 * wr + .25 * ramp(cell, .2, 0); rub = np.clip(.42 + .55 * big + .45 * mid + .3 * fine, 0, 1) * .55; shut = np.zeros(n)
        for i, t in enumerate(m["fold"]):      # Folds across the finger where it bends.
            for o, k in ((0, 1.0), (-.0028, .55), (.0030, .45)): line = bump(t - o - .0011 * vnoise(P, 110, 40 + i), .00055) * k * (.55 + .6 * mid) * (.35 + .65 * m["under"]) * F; h -= .00030 * line; shut = np.maximum(shut, line); h += .00012 * bump(np.abs(t - o) - .0011, .0006) * k * F
        thread = np.zeros(n)
        for i, e in enumerate(m["pads"]):
            on = 1 - ramp(e, .90, 1.0); size = (.0112, .0070, .0125)[i]; zone = F if i < 2 else 1; L = np.maximum(L, on * zone); h += .00060 * on * zone * (1, .5, 1)[i]; ring = bump((e - 1.05) * size * .75, .0008) * zone; h -= .00025 * ring; shut = np.maximum(shut, ring * .55); a = m["s"] - (g_long[i][m["k"]] if i < 2 else 0)
            for c in ((-.42, 0, .42) if i != 1 else (0,)): q = bump(a - c * size, .00065) * on * zone * ramp(e, .86, .74); h -= .00045 * q; shut = np.maximum(shut, q * .8)
            st = bump((e - .84) * size * .75, .00042) * zone * dash(np.arctan2(m["w"] / .0068, a / size) * size * .8, .0027) * (i != 1); thread = np.maximum(thread, st); rub = np.maximum(rub, on * zone * np.clip(.62 + .5 * mid + .4 * fine, 0, 1))
        # Seams: a raised welt down both sides of each finger and over its end, stitched on either side; another where leather meets knit.
        v = m["u"] - .0004; side = F * (1 - ramp(np.maximum(-(m["pads"][0] - 1), 0), 0, .1)); welt = bump(v, .00075) * side; h += .00055 * welt; gut = (bump(np.abs(v) - .0014, .00045)) * side; h -= .00018 * gut; shut = np.maximum(shut, gut * .75); q = m["s"] - np.abs(m["w"]); thread = np.maximum(thread, bump(np.abs(v) - .0024, .00040) * side * dash(q)); e = m["edge"]; lap = bump(e - .0004, .0007) * (1 - np.minimum(1, 0 * e)); h += .00050 * lap; thread = np.maximum(thread, bump(e - .0021, .00042) * dash(m["along"] + m["w"] * .7)); shut = np.maximum(shut, bump(e + .0007, .0006) * .8)
        mid_ = F * ramp(m["under"], .5, 1) * ramp(m["s"], .012, .018); y = bump(m["w"], .0007) * mid_; h += .00045 * y; y = bump(np.abs(m["w"]) - .0013, .00045) * mid_; h -= .00016 * y; shut = np.maximum(shut, y * .7); thread = np.maximum(thread, bump(np.abs(m["w"]) - .0023, .00040) * mid_ * dash(m["s"]))      # and one down the middle of the finger's grip side
        tips = F * ramp(m["s"], g_long[1][m["k"]] + .006, g_long[1][m["k"]] + .016) * m["under"]; rub = np.maximum(rub, tips * np.clip(.25 + .6 * mid + .4 * fine, 0, 1)); base = A(.080, .069, .062); worn = A(.168, .141, .120); col = base + (worn - base) * np.clip(rub * (.75 + .3 * welt), 0, 1)[:, None]; col *= (1 + .10 * mid + .08 * fine)[:, None]; col *= (1 - .62 * np.clip(np.maximum(shut, dark * .7), 0, 1))[:, None]; h += .00028 * thread; col = col + (A(.33, .28, .21) * (1 + .15 * fine)[:, None] - col) * (thread * .8)[:, None]; rough = .90 - .06 * rub + .05 * fine + .06 * shut
        # Knit: columns of V stitches along the hand, ribbed at the wrist.
        flat = np.abs(M @ g.back) > np.abs(M @ g.wide); Q = X - g.H; c = np.where(flat, Q @ g.wide, Q @ g.back) / .0033; row = m["along"] / .0027; half = np.abs((c % 1) - .5) * 2; t = (row + half * .62 + .08 * vnoise(P, 300, 3)) % 1; yarn = np.sin(np.pi * t) ** .7 * np.clip(1 - (2 * half - 1) ** 2, 0, 1) ** .45; rib = .5 + .5 * np.sin(np.pi * c) * ramp(-m["along"], .004, .012); hk = .00050 * yarn + .00035 * rib * ramp(-m["along"], .004, .012); own = _hash(np.floor(c).astype(np.int64), np.floor(row + half * .62).astype(np.int64), np.zeros(n, np.int64), 7); kc = A(.165, .156, .150) * ((.36 + .74 * yarn) * (.86 + .28 * own) * (1 + .10 * big) * (.80 + .20 * rib))[:, None]
        # Fluff worn into the leather's border, grime over everything.
        col = kc + (col - kc) * L[:, None]; h = hk + (h - hk) * L; rough = 1.0 + (rough - 1.0) * L; col *= (1 - .22 * ramp(fbm(P, 28, 3, 77), .0, .6))[:, None]; return np.clip(col, .012, 1), np.clip(rough, .80, 1), h
    g_long = np.array([[g.long[f][1] for f in FINGERS], [g.long[f][2] for f in FINGERS]]); return paint


def bake_glove(name, base_, P, F, N, uv, paint, res=2048):
    """Colour, tangent normals and roughness for one mesh, painted per texel at base-body positions."""
    res = res // 2 if "draft" in hc.ARGS else res; T = tangents(P, F, uv, N); img, mask = splat(uv, np.concatenate([base_[F], P[F], N[F], T], 2), res); color, rough, h = paint(img[mask][:, :3], unit(img[mask][:, 6:9])); full = bleed(np.dstack([img[..., 3:]]), mask, 6); H = np.zeros((res, res, 1)); H[mask, 0] = h; H = bleed(H, mask, 6)[..., 0]; Q, n0, tl, sg = full[..., :3], unit(full[..., 3:6]), unit(full[..., 6:9]), np.sign(full[..., 9:])
    du = lambda x: (np.roll(x, -1, 1) - np.roll(x, 1, 1)) / 2; dv = lambda x: (np.roll(x, -1, 0) - np.roll(x, 1, 0)) / 2; Pu, Pv, hu, hv = du(Q), dv(Q), du(H), dv(H); inner = mask.copy()
    for ax in (0, 1):
        for q in (1, -1): inner &= np.roll(mask, q, ax)
    det = (n0 * np.cross(Pu, Pv)).sum(-1); g = (hu[..., None] * np.cross(Pv, n0) + hv[..., None] * np.cross(n0, Pu)) / np.where(np.abs(det) < 1e-14, 1e-14, det)[..., None]; g[~inner] = 0; g = g * 1.35; k = np.linalg.norm(g, axis=-1, keepdims=True); g = g / np.maximum(k / 2.0, 1); n = unit(n0 - g); bt = sg * np.cross(n0, tl); ns = unit(np.stack([(n * tl).sum(-1), (n * bt).sum(-1), np.maximum((n * n0).sum(-1), .15)], -1))      # 1.35: the game shows own normal maps at 0.6 of their strength
    C = np.zeros((res, res, 3)); C[mask] = color; R = np.zeros((res, res, 1)); R[mask, 0] = rough; return tex_material(name, image(name + "_color", bleed(C, mask)), image(name + "_normal", bleed(ns, mask) * .5 + .5, True, 95), image(name + "_orm", np.dstack([np.ones((res, res)), bleed(R, mask)[..., 0], np.zeros((res, res))]), True)).name


def squeezed(H, P, F, W, most=.0055, rounds=8):
    """The glove gives way where it presses on a weapon: points that would sink in, in any weapon grip, are moved out by the shortest way."""
    given = np.zeros_like(P); h = H.h; side = P[:, 0] > 0; trail = []; idle = H.free("l", (.21, -.24, -.38), (-.35, -.90, -.10), (.80, .1, .55), 1.5); holds = []
    for w, field in H.solid.items():
        R, at = carried(w); fr = {"weapon": (R, at), w: (R, at)}; left = h.get(w + "_l")
        for right in (h[w + "_r"], h[w + "_fire"]): G = H.pose(fr, (right, right, 1.0), (left or idle, left or idle, 1.0)).matrices(); holds.append((field, R, at, np.einsum("nb,bij->nij", W, G), ~side | (left is not None)))
    for k in range(rounds):
        worst = 0
        for field, R, at, M, on in holds:
            X = (np.einsum("nij,nj->ni", M[:, :3, :3], P + given) + M[:, :3, 3] - at) @ R; need = np.where(on, np.maximum(-field(X) - .0003, 0), 0); worst = max(worst, need.max()); i = np.nonzero(need > 0)[0]
            if not len(i): continue
            e = .0022; g = unit(np.stack([field(X[i] + A(*v) * e) - field(X[i] - A(*v) * e) for v in np.eye(3)], -1) + 1e-9); given[i] += np.einsum("nji,nj->ni", M[i][:, :3, :3], g @ R.T) * need[i][:, None]
        soft = diffuse(given, F, 2, .5); given = np.where((np.linalg.norm(soft, axis=1) > np.linalg.norm(given, axis=1))[:, None], soft, given); given *= np.minimum(1, most / np.maximum(np.linalg.norm(given, axis=1), 1e-9))[:, None]; trail.append(round(1000 * float(worst), 1))
    print(f"  gloves: deepest point in a weapon, round by round, mm {trail}; {int((np.linalg.norm(given, axis=1) > .001).sum())} of {len(P)} points moved", flush=True); return P + given


def gloves(B, H):
    """Both gloves, each one closed surface from the wrist to the fingertips, with raised seams down the sides of the fingers."""
    b = B.b; F = b["F1"]; sets = b["set1"]; J = B.J0; c = b["P1"][F].mean(1); flip = lambda Q: Q * np.stack([np.sign(Q[:, 0]), Q[:, 0] * 0 + 1, Q[:, 0] * 0 + 1], 1); X = flip(c); u = unit(J["hand_l"] - J["fore_l"]); wrist = (X - J["hand_l"]) @ u; keep = np.isin(sets, (9, 10, *range(64, 104))) | np.isin(sets, (11, 12)) & (wrist > -.075); uv = hand_uv(b["uv1"].reshape(-1, 4, 2), sets)[keep]; dig = Digits(J)
    f = tipward(b["P1"], J); used, inv = np.unique(F[keep], return_inverse=True); G = inv.reshape(-1, 4); Q = b["P1"][used]; N = unit(diffuse(B.N1[used], G, 2, .5)); Xq = flip(Q); w = (Xq - J["hand_l"]) @ u
    # The glove has taken the hand's shape: slack across the back, ribbing at the wrist, a gather in the palm.
    slack = .0021 + .0010 * vnoise(Q, 55, 3) + .0008 * vnoise(Q, 130, 4) + .0016 * ramp(-w, -.01, .03); rib = .0007 * np.sin(np.arctan2(*(((Xq - J["hand_l"]) - w[:, None] * u) @ np.stack([unit(np.cross(u, A(0, 1, 0))), unit(np.cross(u, np.cross(u, A(0, 1, 0))))]).T).T) * 34) * ramp(-w, -.004, .008); fold = .0016 * np.sin(w * 420 + 2.5 * vnoise(Q, 40, 9)) * np.exp(-((w + .006) / .020) ** 2); over = slack + rib + fold; e = f[used]; W = B.W1[used]
    # On the fingers the cover is even and thin, and close to the tip it bridges the nail and its folds. Pads stand on the knuckles.
    even = COVER + .00025 * vnoise(Q, 130, 4); round_ = np.einsum("ij,ij->i", diffuse(B.P1[used], G, 8, .5) - B.P1[used], N); even = even + (np.clip(even + round_ * 1.6, .0008, .0022) - even) * ramp(e, .002, .008); over = over + (even - over) * ramp(e, -.055, -.035); m = dig.marks(Xq, flip(N)); over = over + sum(h * (1 - ramp(o, .75, 1.15)) for o, h in zip(m["pads"], (.0013, .0005, .0014))); P = squeezed(H, B.P1[used] + N * over[:, None], G, W)
    n = vertex_normals(P, G); mat = bake_glove("tex_arms_glove", Q, P, G, n, uv, glove_painter(dig)); parts = [Part(P, G, mat, W, uv, N=n)]
    # The welt of each side seam, standing proud of the leather, following it over the fingertip.
    middle = Q[G].mean(1); digit = dig.at(flip(middle)); count = 0; q = dig.H + dig.fwd * .045 - dig.back * .02; plain = uv[np.argmin(np.linalg.norm(Q[G].mean(1) - q, axis=1))].mean(0)      # the welts take one tone, a plain patch of the palm
    for s_ in SIDES:
        mir = A(1 if s_ == "l" else -1, 1, 1)
        for name in FINGERS:
            ch = np.array([B.J[f"{name}{i}_{s_}"] for i in range(4)]); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ch, axis=0), axis=1))]; up = dig.up[name] * mir; t0 = dig.WEB[name] * L[1] + .001; end = L[3] - .007; rays = []
            def frame(t): i = min(int(np.searchsorted(L, t, "right")) - 1, 2); ax = unit(ch[i + 1] - ch[i]); q = unit(up - ax * (up @ ax)); return ch[i] + ax * (t - L[i]) + q * .0004, ax, np.cross(ax, q)
            for t in np.linspace(t0, end, 24): o, ax, v = frame(t); rays.append((o, v))
            o, ax, v = frame(end); rays += [(o, v * math.cos(a) + ax * math.sin(a)) for a in np.linspace(0, math.pi, 15)[1:-1]]
            for t in np.linspace(end, t0, 24): o, ax, v = frame(t); rays.append((o, -v))
            own = (digit[0] == FINGERS.index(name)) & (digit[4] < .020) & (np.sign(middle[:, 0]) == mir[0]); Go = G[own]; hull = surface(P, Go)
            hits = [hull.ray_cast(Vector(o), Vector(d), .025) for o, d in rays]; pts = np.array([h[0] for h in hits if h[0] is not None]); pts = resample(diffuse_path(resample(pts, 60), 14), 44); near = [hull.find_nearest(Vector(q)) for q in pts]; gn = diffuse_path(np.array([n[Go[h[2]]].mean(0) for h in near]), 6); pts = diffuse_path(np.array([h[0] for h in near]), 3) - unit(gn) * .00020
            wt = np.array([1 / (np.linalg.norm(P[Go[h[2]]] - np.array(h[0]), axis=1) + 1e-5) ** 2 for h in near]); cw = np.einsum("pc,pcb->pb", wt / wt.sum(1)[:, None], W[Go[[h[2] for h in near]]]); cord = strip(pts, .00078, mat, cw / cw.sum(1)[:, None], 6, normals=unit(gn)); row = np.arange(len(cord.P)) % len(pts); ring = np.arange(len(cord.P)) // len(pts); cord.uv = plain + np.stack([(ring[cord.F] - ring[cord.F].min(1)[:, None] == 1) * .0002, (row[cord.F] > row[cord.F].min(1)[:, None]) * .0002], -1); parts.append(cord); count += 1
    print(f"  gloves: {count} finger seams, {len(hem_loops(G))} open edges (the two wrists)", flush=True); return parts


def sleeve(B, s):
    """A work jacket's sleeve: heavy canvas that hangs off the arm, buckles above the cuff and in the crook of the elbow."""
    k = B.size; J = B.J; a, e, h = J[f"upper_{s}"], J[f"fore_{s}"], J[f"hand_{s}"]; L1, L2 = np.linalg.norm(e - a), np.linalg.norm(h - e); n = 56; seed = 3 if s == "l" else 8; m = 1 if s == "l" else -1; start, end = L1 * .42, L1 + L2 - .046; ts = np.r_[np.linspace(start, L1 + .02, 26), np.linspace(L1 + .02, end - .052, 34)[1:], np.linspace(end - .052, end, 14)[1:]]; skin = surface(B.P1, B.b["F1"]); G, base_r = [], []
    centre = lambda t: a + (e - a) * (t / L1) if t < L1 else e + (h - e) * ((t - L1) / L2)
    cs = np.array([centre(t) for t in ts]); cs = diffuse_path(cs, 8); tg = unit(np.gradient(cs, axis=0)); e1 = unit(np.cross(tg, A(0, 1, 0))) * m; e2 = np.cross(tg, e1) * m; ang = 2 * np.pi * np.arange(n) / n
    for i, t in enumerate(ts):
        r = []
        for w in ang: d = e1[i] * math.cos(w) + e2[i] * math.sin(w); q = skin.ray_cast(Vector(cs[i]), Vector(d), .12); r.append(q[3] if q[0] else .045)
        base_r.append(r)
    R = np.array(base_r); R = np.minimum(R, .075)
    for _ in range(4): R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4; R = np.concatenate([R[:1], (R[:-2] + 2 * R[1:-1] + R[2:]) / 4, R[-1:]])
    T, Wg = np.meshgrid(ts, ang, indexing="ij"); V = np.stack([T, np.cos(Wg) * .05, np.sin(Wg) * .05], -1).reshape(-1, 3); nz = lambda f, sd: vnoise(V, f, seed + sd).reshape(T.shape); cuff = ramp(T, end - .054, end - .048); under = R + .0115 + .005 * ramp(T, L1 * .5, L1); wide = np.maximum(under, .0445 * k); wide = wide + (.0510 * k - wide) * ramp(T, end - .11, end - .02) * .75
    # Folds: slanted rings where the cloth is pushed together, long drags between them.
    push = .30 + .9 * np.exp(-((T - (end - .085)) / .040) ** 2) + .85 * np.exp(-((T - L1) / .050) ** 2) * (.55 + .45 * np.cos(Wg + 1.2)); phase = T * 128 + 1.5 * np.sin(Wg + seed) + .8 * np.sin(2 * Wg + seed * 2) + 3.0 * nz(15, 1); ridge = 1 - np.abs(np.sin(phase / 2)) ** .75 * 1.75; ridge2 = np.sin(T * 210 + 2.5 * np.sin(Wg * 1.0 + 2) + 4 * nz(24, 2)); amp = push * (.55 + .7 * np.clip(nz(16, 3) + .45, 0, 1.2)); fold = amp * (.0062 * ridge + .0013 * ridge2) + .0035 * nz(11, 5); rad = np.maximum(wide + fold * (1 - cuff), R + .0045) + cuff * (.0042 + .0010 * nz(30, 7)); P = (cs[:, None] + (e1[:, None] * np.cos(ang)[None, :, None] + e2[:, None] * np.sin(ang)[None, :, None]) * rad[..., None])
    lip = [cs[-1] + tg[-1] * .0014 + (P[-1] - cs[-1]) * q for q in (.985, .93, .90)] + [cs[-6] + (P[-6] - cs[-6]) * .84]; P = np.concatenate([P, np.array(lip)]); m2 = len(P); flat = P.reshape(-1, 3); F = grid_faces(m2, n, False, True); uv = grid_uv(flat, m2, n, False, True); c0 = np.repeat(np.r_[cs, cs[-1:], cs[-1:], cs[-1:], cs[-6:-5]], n, 0); probe = F[: n * 20]; out = np.cross(flat[probe[:, 1]] - flat[probe[:, 0]], flat[probe[:, 3]] - flat[probe[:, 0]]); flip = ((flat[probe].mean(1) - c0[probe].mean(1)) * out).sum() < 0
    if flip: F, uv = F[:, ::-1], uv[:, ::-1]
    W = body_weights(B, flat, 8); W = diffuse(W, F, 6); N = vertex_normals(flat, F); rows = np.repeat(np.arange(m2 - 1), n); mid = np.r_[(ts[:-1] + ts[1:]) / 2, [9] * 4][rows]; d = end - .062 - mid; mats = np.where((d > .0) & (d < .010) | (d > .027) & (d < .037), 1, np.where((d >= .010) & (d <= .027), 2, 0)); parts = []
    for i, mt in enumerate(("cloth_canvas", "cloth_shirt", "cloth_oxblood")):
        f = F[mats == i]
        if len(f): u, inv = np.unique(f, return_inverse=True); parts.append(Part(flat[u], inv.reshape(f.shape), mt, W[u], uv[mats == i] * (3.2 if i == 0 else 1.6), N=N[u]))
    # Stitch lines on the cuff and its tab.
    for t in (end - .044, end - .006): i = int(np.argmin(np.abs(ts - t))); parts.append(strip(P[i] + unit(P[i] - cs[i]) * .0004, .0006, "cloth_shirt", W[i * n:(i + 1) * n], 4, closed=True))
    i0, i1 = int(np.argmin(np.abs(ts - (end - .036)))), int(np.argmin(np.abs(ts - (end - .013)))); j0 = int(n * .20); tab = np.array([[P[i, (j0 + j) % n] + unit(P[i, (j0 + j) % n] - cs[i]) * (.0030 if 0 < j < 13 and i0 < i < i1 else .0002) for j in range(14)] for i in range(i0, i1 + 1)]); q = tab.reshape(-1, 3); tf = facing(q, grid_faces(len(tab), 14), lambda c: c - cs[i0]); parts.append(Part(q, tf, "cloth_canvas", body_weights(B, q), box_uv(q, tf) * 3.2)); im = len(tab) // 2; c = tab[im, 10]; nn = unit(c - cs[i0 + im]); bt = from_object(hc.lathe([(0, .0030), (.0050, .0032), (.0070, .0020), (.0074, 0)], mat="dark_steel", sides=16), 60)[0]; bt.P = c + bt.P @ aim((0, 0, 1), nn).T; bt.W = np.repeat(body_weights(B, c[None]), len(bt.P), 0); parts.append(bt); return parts


def diffuse_path(p, n):
    for _ in range(n): p = np.concatenate([p[:1], (p[:-2] + p[1:-1] * 2 + p[2:]) / 4, p[-1:]])
    return p


def load(name):
    """An exported model as (root object, all its objects), standing at the origin in its own frame."""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(hc.MODELS, name + ".glb")); new = [o for o in bpy.data.objects if o not in before]; bpy.context.view_layer.update()
    for o in new:
        for sl in o.material_slots if o.type == "MESH" else (): sl.material = hc.material(sl.material.name.split(".")[0])
    return [o for o in new if o.parent is None][0], new


def item(name, bone, turn=None, ratio=1.0):
    """A held thing baked into the arms' mesh, riding on its own bone. Its rest place is the model's origin."""
    if name is None: parts = handset()
    else:
        root, objs = load(name); rest = [o for o in objs if o.type != "MESH"]; parts = [q for o in objs if o.type == "MESH" for q in from_object(o, 45)]
        for o in rest: bpy.data.objects.remove(o)
        for q in parts: q.mat = q.mat.split(".")[0]
    i = len(BONES) + PROPS.index(bone)
    for q in parts: q.W = np.zeros((len(q.P), len(BONES) + len(PROPS))); q.W[:, i] = 1
    return [lighten(q, ratio) if ratio < 1 and q.tris() > 200 else q for q in parts]


def build(B, H):
    """The skinned model with the manifest's bones, plus `weapon` and one bone for each prop."""
    parts = gloves(B, H) + sleeve(B, "l") + sleeve(B, "r"); extra = [("weapon", A(0, 0, 0), "root")] + [(p, A(0, 0, 0), "root") for p in PROPS]; to = {}
    for s in SIDES:
        for new, old in CHAIN: to[f"{old}_{s}"] = len(extra); par = "root" if new == "arm" else (dict(fore="arm", hand="fore").get(new) or ("hand" if new[-1] == "0" else f"{new[:-1]}{int(new[-1]) - 1}")) + f"_{s}"; extra.append((f"{new}_{s}", B.J[f"{old}_{s}"], par))
    items = item(None, "prop_radio") + item("items/medkit", "prop_medkit", ratio=.5) + item("items/flare_shell", "prop_shell", ratio=.6) + item("items/tag_blank", "prop_tag")
    for q in parts:
        W = np.zeros((len(q.P), len(BONES) + len(extra)))
        for i, b in enumerate(BONES): W[:, len(BONES) + to.get(b, to["upper_l"] if b != "upper_r" and (q.P[:, 0].mean() > 0) else to["upper_r"])] += q.W[:, i]
        if (np.sign(q.P[:, 0]) != np.sign(q.P[:, 0].mean())).any():
            for i, b in enumerate(BONES):
                if b not in to: w = q.W[:, i]; r = q.P[:, 0] < 0; W[:, len(BONES) + to["upper_l"]] -= w * r * (q.P[:, 0].mean() > 0); W[:, len(BONES) + to["upper_r"]] += w * r * (q.P[:, 0].mean() > 0); W[:, len(BONES) + to["upper_r"]] -= w * ~r * (q.P[:, 0].mean() <= 0); W[:, len(BONES) + to["upper_l"]] += w * ~r * (q.P[:, 0].mean() <= 0)
        q.W = W
    for q in items: W = np.zeros((len(q.P), len(BONES) + len(extra))); W[:, len(BONES) + 1:len(BONES) + 1 + len(PROPS)] = q.W[:, len(BONES):]; q.W = W
    J = dict(B.J); J["root"] = A(0, 0, 0); return assemble("arms", parts + items, J, bones=["root"], extra=extra, ao_reach=.05)


# ---- the weapon in view, moving exactly as the game moves it ----
V2B = np.array([(-1, 0, 0), (0, 0, 1), (0, 1, 0)], float)       # the game's view axes (right, up, back) to the model's
HIP = {"bolt": (.19, -.15, -.44), "flare": (.16, -.15, -.44), "cutter": (.17, -.18, -.40)}
TICKS = {"bolt": 112, "flare": 84}
smooth = lambda x: float(np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1)))


def carried(w, action="idle", t=0.0):
    """Weapon frame in model space for an action at t (0..1 of it). Mirrors `hands` in crates/headcount/src/stage.rs."""
    away = {"equip": 1 - smooth(t), "lower": smooth(t), "away": 1.0}.get(action, 0.0); tick = t * 30; kick = math.exp(-tick * .22) * min(tick * .7 + .2, 1) if action == "fire" else 0; power = {"bolt": 1.0, "flare": 1.4, "cutter": 0.0}[w]; dip = math.sin(math.pi * t) if action == "reload" else 0.0; o = A(*HIP[w]) + A(.02, -.32, .08) * away + A(0, .012, .065) * kick * power + A(-.03, -.05, .03) * dip
    R = rot("y", math.degrees(.05)) @ rot("x", math.degrees(kick * .13 * power - away * .7 + dip * .22)) @ rot("z", math.degrees(-.02 - dip * .35)); return V2B @ R @ V2B.T, V2B @ o


OUT = {"l": (.55, .35, -.85), "r": (-.50, .45, -.85)}


class Hands:
    """All grips, solved once against the real meshes and kept in the space of what they hold."""

    def __init__(self, B):
        """Every hold is solved in the frame of the thing held (x to the player's left, -y away from the player, z up)."""
        self.B = B; self.h = {}; self.model = {}; self.solid = {}; self.grips = {"l": Grip(B, "l"), "r": Grip(B, "r")}; self.quick = dict(seeds=2, rounds=150) if "draft" in hc.ARGS else dict(seeds=4, rounds=260); G = .0022      # skin stops a glove's thickness short
        def solve(name, s, field, wrist, f, b, on, **kw):
            h, X, base = self.grips[s].solve(field, wrist, f, b, name=name, on=on, off=G, **{**self.quick, **kw}); self.h[name] = h; return X, base
        for w, name in (("bolt", "bolt_driver"), ("flare", "flare_pistol"), ("cutter", "arc_cutter")):
            root, objs = load("weapons/" + name); self.model[w] = (root, objs); mesh = [o for o in objs if o.type == "MESH"]; body_ = [o for o in mesh if not o.name.startswith("trigger")]; self.solid[w] = Field(body_, (-.12, -.38, -.14), (.12, .35, .18), cell=.0020)
            box, wrist, f, b, rest, trig = dict(bolt=(((-.09, -.09, -.13), (.09, .20, .06)), (-.062, .152, -.008), (.20, -.87, -.42), (-1, -.15, -.12), (-.044, -.030, -.004), (-.002, -.013, -.004)), flare=(((-.09, -.10, -.11), (.09, .20, .09)), (-.058, .152, .032), (.20, -.88, -.40), (-1, -.15, -.12), (-.020, -.030, .022), (-.002, -.012, .004)), cutter=(((-.10, -.07, -.10), (.10, .20, .14)), (-.066, .135, .100), (.42, -.62, -.66), (-.85, -.10, .35), (-.014, -.018, .008), (-.002, -.006, .002)))[w]
            F = Field(body_, *box, also={"bolt": [boxed((.022, .070, .058), (0, -.014, -.030))], "flare": [boxed((.022, .066, .062), (0, -.017, -.022))]}.get(w, ())); X, base = solve(w + "_r", "r", F, wrist, f, b, w, straight=("index",), aim={"index": rest}, sway=1.6)
            solve(w + "_fire", "r", Field(body_, *box), *base, w, only=("index",), keep=X, hold=(), palm=0, aim={"index": trig}, rounds=120, seeds=2)
            if w == "bolt": solve("bolt_l", "l", Field(body_, (-.10, -.37, -.12), (.10, -.16, .10)), (.062, -.215, -.085), (-.70, -.45, .55), (.45, .10, -.90), w, sway=1.6)
            if w == "cutter": solve("cutter_l", "l", Field(body_, (-.11, .14, -.10), (.11, .34, .11)), (.075, .285, -.035), (-.84, -.50, .20), (.15, .05, -1), w, sway=1.6)
            if w == "bolt":
                mag = Field([o for o in body_ if o.name.startswith("magazine")], (-.09, -.23, -.12), (.09, -.05, .06)); solve("mag", "l", mag, (.075, -.090, -.105), (-.70, -.45, .50), (.50, .05, -.86), w, palm=.2, tips=True, pinch=(0, -.140, -.036), hold=("thumb", "index", "middle"), sway=2)
                solve("carrier", "l", Field(body_, (-.13, -.14, .02), (.17, .14, .20)), (.125, .015, .125), (-.96, -.22, .05), (.10, -.25, .95), w, palm=0, tips=True, pinch=(0, -.004, .095), hold=("thumb", "index", "middle"), sway=1.5)
            if w == "flare": solve("barrel", "l", Field(body_, (-.10, -.15, -.05), (.10, .04, .14)), (.070, .005, -.020), (-.45, -.40, .78), (.80, .25, -.45), w, palm=.8, sway=2.5)
        B3 = lambda size, at, pad=.07: Field(boxed(size, at), A(*at) - A(*size) / 2 - pad, A(*at) + A(*size) / 2 + pad)
        solve("radio_l", "l", B3((.056, .042, .176), (0, 0, 0)), (-.066, .030, -.070), (.75, .10, .62), (-.30, .95, .05), "prop_radio", sway=2)
        solve("lever_r", "r", Field(rods((-.07, 0, 0), (.07, 0, 0), .017), (-.12, -.09, -.09), (.12, .09, .09)), (-.005, .078, .030), (0, -.98, .05), (0, .15, .98), "lever", sway=2)
        solve("medkit_r", "r", B3((.152, .096, .044), (0, 0, .022)), (.024, -.082, .088), (-.28, .95, -.18), (0, .15, 1), "prop_medkit", palm=.6, tips=True, sway=3)
        solve("shell_l", "l", Field(rods((0, -.031, .011), (0, .031, .011), .011), (-.06, -.08, -.05), (.08, .11, .09)), (.118, .070, .016), (-.88, -.38, .28), (.28, .12, .95), "prop_shell", palm=0, tips=True, hold=("thumb", "index", "middle"), pinch=(0, .021, .011), sway=2)
        solve("tag_r", "r", B3((.156, .058, .006), (0, 0, .004)), (-.040, -.125, .050), (-.15, .95, -.25), (0, .30, .95), "prop_tag", palm=0, tips=True, hold=("thumb", "index", "middle"), pinch=(-.050, -.017, .004), sway=3)

    def free(self, s, wrist, f, b, curl=1.0): p = arm_pose(self.B).relax(s, curl); return Hold(wrist, f, b, digits_of(p, s))

    def pose(self, frames, r, l, low=None):
        """r and l: (from, to, how far, arc) holds. frames: {name: (R, t)}; 'weapon' names the weapon bone's frame."""
        p = arm_pose(self.B)
        if low: p.low, p.loose = (0, .06, -.12 - .34 * low), 34 + 16 * low
        p.props = {"weapon": frames.get("weapon", (np.eye(3), AWAY))}
        for s, x in (("r", r), ("l", l)):
            a, b, k, arc = (*x, 1.0, (0, 0, 0))[:4] if len(x) == 2 else (*x, (0, 0, 0))[:4]; put_hold(p, s, blend_hold(a.seen(frames), b.seen(frames), k, arc), OUT[s])
            W, at = p.world(f"upper_{s}"); p.props[f"arm_{s}"] = (W, at - self.B.J[f"upper_{s}"])
        for n in PROPS: p.props[n] = frames.get(n, (np.eye(3), AWAY))
        return p


def clips(rig, B, H):
    h = H.h; low_l = H.free("l", (.26, -.16, -.46), (-.15, -.95, -.25), (.75, 0, .66)); low_r = H.free("r", (-.26, -.16, -.46), (.15, -.95, -.25), (-.75, 0, .66)); brace = H.free("l", (.21, -.24, -.38), (-.35, -.90, -.10), (.80, .1, .55), 1.5); wave = lambda t, a, n=1, ph=0: a * math.sin(2 * math.pi * (n * t + ph))
    def held(w, action, t, r=None, l=None, fix=None):
        R, at = carried(w, action, t); R, at = fix(R, at) if fix else (R, at); fr = {"weapon": (R, at), w: (R, at)}; r = r or (h[w + "_r"], h[w + "_r"], 1.0); l = l or ((h[w + "_l"],) * 2 + (1.0,) if w + "_l" in h else (brace, brace, 1.0)); return H.pose(fr, r, l)
    breathe = lambda t: lambda R, at: (rot("x", wave(t, .25)) @ R, at + A(0, 0, wave(t, .0010)))
    for w in ("bolt", "flare", "cutter"):
        clip(rig, w + "_idle", 4.0, lambda t: held(w, "idle", 0, fix=breathe(t)), True); clip(rig, w + "_equip", 1 / 3, lambda t: held(w, "equip", t))
    pull = lambda w: lambda t: (h[w + "_r"], h[w + "_fire"], track(t, [(0, 1), (.30, 1), (.62, 0)]))
    clip(rig, "bolt_fire", .5, lambda t: held("bolt", "fire", t, pull("bolt")(t))); clip(rig, "flare_fire", .6, lambda t: held("flare", "fire", t, pull("flare")(t))); clip(rig, "bolt_lower", 14 / 60, lambda t: held("bolt", "lower", t))
    clip(rig, "cutter_use", 1.0, lambda t: held("cutter", "idle", 0, (h["cutter_fire"],) * 2 + (1.0,), fix=lambda R, at: (rot("x", wave(t, .35, 3)) @ rot("y", wave(t, .3, 5, .2)) @ R, at + A(wave(t, .0009, 7), 0, wave(t, .0011, 9)))), True)

    def bolt_reload(t):
        R, at = carried("bolt", "reload", t); out = smooth((t - .12) / .14) * (1 - smooth((t - .45) / .20)); back = .05 * (smooth((t - .69) / .05) * (1 - smooth((t - .82) / .05))); fr = {"weapon": (R, at), "bolt": (R, at), "mag": (R, at + R @ A(0, 0, -.35 * out)), "car": (R, at + R @ A(0, back, 0))}; m, c = Hold(h["mag"].wrist, h["mag"].f, h["mag"].b, h["mag"].digits, "mag"), Hold(h["carrier"].wrist, h["carrier"].f, h["carrier"].b, h["carrier"].digits, "car"); a, b, k = steps(t, [(0, h["bolt_l"]), (.11, m), (.645, m), (.695, c), (.86, c), (.99, h["bolt_l"])]); return H.pose(fr, (h["bolt_r"],) * 2 + (1.0,), (a, b, k, (.05, 0, .01)), smooth((t - .63) / .06) * (1 - smooth((t - .87) / .1)))
    clip(rig, "bolt_reload", 112 / 60, bolt_reload)

    def flare_reload(t):
        R, at = carried("flare", "reload", t); op = .95 * smooth(t / .2) * (1 - smooth((t - .75) / .2)); G2B = np.array([(1, 0, 0), (0, 0, -1), (0, 1, 0)], float); Rb = G2B @ rot("x", math.degrees(op)) @ G2B.T; hinge = A(0, -.044, .022); axis = Rb @ A(0, -1, 0); mouth = hinge + Rb @ A(0, .045, .026); seat = mouth + axis * .036; fr = {"weapon": (R, at), "flare": (R, at), "tube": (R @ Rb, at + R @ (hinge - Rb @ hinge))}
        tube = Hold(h["barrel"].wrist, h["barrel"].f, h["barrel"].b, h["barrel"].digits, "tube"); S = lambda c: (R @ Rb, at + R @ (c - Rb @ A(0, 0, .011))); hand = S(mouth - axis * .010); path = track(t, [(.30, (.10, .12, -.20)), (.44, (0, 0, .0)), (.47, (0, 0, 0))]); push = smooth((t - .47) / .08); inside = (hand[0], hand[1] + path); fr["grab"] = inside; fr["prop_shell"] = (inside[0], inside[1] + R @ (axis * .046 * push)) if .27 < t < .985 else (np.eye(3), AWAY)
        if t >= .55: fr["prop_shell"] = S(seat)
        g = Hold(h["shell_l"].wrist, h["shell_l"].f, h["shell_l"].b, h["shell_l"].digits, "grab"); away_ = low_l; a, b, k = steps(t, [(0, brace), (.06, tube), (.19, tube), (.30, g), (.55, g), (.68, tube), (.96, tube), (1, brace)]); return H.pose(fr, (h["flare_r"],) * 2 + (1.0,), (a, b, k), smooth((t - .20) / .08) * (1 - smooth((t - .56) / .10)))
    clip(rig, "flare_reload", 84 / 60, flare_reload)
    gone = carried("bolt", "away")
    radio = lambda p, yaw, pitch: (rot("z", yaw) @ rot("x", pitch), A(*p))
    clip(rig, "radio_hold", 4.0, lambda t: H.pose({"prop_radio": radio((.115, -.43, -.115 + wave(t, .002)), 172, 12 + wave(t, .8)), "weapon": gone}, (low_r, low_r, 1.0), (h["radio_l"],) * 2 + (1.0,)), True)

    def radio_give(t):
        k = track(t, [(0, 0), (.42, 1), (.74, 1), (1, .45)]); g = smooth((t - .70) / .06); fr = {"weapon": gone, "hand": radio(A(.115, -.43, -.115) * (1 - k) + A(.045, -.545, -.105) * k, 172, 12 + 14 * k)}; fr["prop_radio"] = fr["hand"] if t < .74 else (np.eye(3), AWAY); g0 = Hold(h["radio_l"].wrist, h["radio_l"].f, h["radio_l"].b, h["radio_l"].digits, "hand"); op = Hold(g0.wrist, g0.f, g0.b, digits_of(arm_pose(B).fingers("l", (4, 12, 8), (6, 14, 8), (8, 16, 10), (10, 18, 10), (-6, 4, 4), 3), "l"), "hand"); return H.pose(fr, (low_r, low_r, 1.0), (g0, op, g))
    clip(rig, "radio_give", 70 / 60, radio_give)

    def pull_lever(t):
        a = math.radians(track(t, [(.30, 62), (.42, 60), (.72, -8), (.80, -6)])); knob = A(-.11, -.42, -.34) + A(0, -math.cos(math.pi / 2 - a) * .0 - math.sin(math.pi / 2 - a) * .10, math.sin(a) * .26); fr = {"weapon": gone, "lever": (rot("x", 0), knob)}; a_, b_, k = steps(t, [(0, low_r), (.28, h["lever_r"]), (.80, h["lever_r"]), (1, low_r)]); return H.pose(fr, (a_, b_, k), (low_l, low_l, 1.0))
    clip(rig, "pull_lever", 70 / 60, pull_lever)
    show = H.free("l", (.045, -.52, -.205), (-.86, -.40, .02), (.10, .28, .96), 1.6)

    def tear_tag(t):
        jerk = max(0, math.sin(2 * math.pi * 2 * t)) ** 2 if t < .70 else 0; off = smooth((t - .74) / .12); wr = Hold(show.wrist + A(0, .004 * jerk, .006 * jerk), show.f, show.b, show.digits); arm = unit(show.f); at = wr.wrist - arm * .115 + A(0, 0, .058); seat = (rot("z", math.degrees(math.atan2(arm[1], arm[0]))) @ rot("y", 0), at); lift = smooth(t / .25) * .10 + .28 * jerk + .5 * off; tag = (rot("y", -lift * 40) @ seat[0], seat[1] + A(-.02, .03, .05) * lift + A(-.16, .10, -.05) * off); fr = {"weapon": gone, "prop_tag": tag}; g = h["tag_r"]; a, b, k = steps(t, [(0, low_r), (.20, g), (1, g)]); return H.pose(fr, (a, b, k), (low_l, wr, smooth(t / .16) * (1 - .0 * off)), smooth(t / .2))
    clip(rig, "tear_tag", 1.6, tear_tag)

    def heal(t):
        lift = track(t, [(0, 0), (.22, 1), (.80, 1), (1, 0)]); wr = blend_hold(low_l, show, lift); arm = unit(show.f); at = show.wrist - arm * .150 + A(0, .0, .062); press = track(t, [(.30, .16), (.52, .012), (.60, 0), (.76, 0), (.86, .14)]); fr = {"weapon": gone, "prop_medkit": (rot("z", math.degrees(math.atan2(arm[1], arm[0]))) @ rot("x", 10 * press / .16), at + A(-.10, .06, 1) * press) if .12 < t < .97 else (np.eye(3), AWAY)}; fr["kit"] = (rot("z", math.degrees(math.atan2(arm[1], arm[0]))) @ rot("x", 10 * press / .16), at + A(-.10, .06, 1) * press); g = Hold(h["medkit_r"].wrist, h["medkit_r"].f, h["medkit_r"].b, h["medkit_r"].digits, "kit"); a, b, k = steps(t, [(0, low_r), (.28, g), (.84, g), (1, low_r)]); return H.pose(fr, (a, b, k), (wr, wr, 1.0), lift)
    clip(rig, "heal", 110 / 60, heal)
    ease_l, ease_r = H.free("l", (.235, -.235, -.335), (-.18, -.96, .02), (.72, -.05, .69), 1.3), H.free("r", (-.235, -.235, -.345), (.18, -.96, .02), (-.72, -.05, .69), 1.3)
    clip(rig, "empty_idle", 4.0, lambda t: H.pose({}, (ease_r.moved((0, 0, wave(t, .003, 1, .08))),) * 2 + (1.0,), (ease_l.moved((0, 0, wave(t, .003))),) * 2 + (1.0,)), True)


def moving(w, c, t, name):
    """What the game does to a weapon's loose parts at t of a clip, for the previews."""
    if c == "bolt_reload" and name.startswith("magazine"): return Matrix.Translation((0, 0, -.35 * smooth((t - .12) / .14) * (1 - smooth((t - .45) / .20))))
    if c == "bolt_reload" and name.startswith("bolt_carrier"): return Matrix.Translation((0, .05 * (smooth((t - .69) / .05) * (1 - smooth((t - .82) / .05))), 0))
    if c == "flare_reload" and name.startswith("barrel"): h = Vector((0, -.044, .022)); return Matrix.Translation(h) @ Matrix.Rotation(.95 * smooth(t / .2) * (1 - smooth((t - .75) / .2)), 4, "X") @ Matrix.Translation(-h)
    return Matrix.Identity(4)


def look(rig, H, name, shots, view=True):
    """Contact sheet through the player's eyes (and close to the hands): shots are (clip, time 0..1, weapon or None, [close-up of 'l'/'r'])."""
    acts = bpy.data.actions; tiles = []; sc = bpy.context.scene; sc.render.fps = FPS
    for i, (c, t, w, near) in enumerate(shots):
        act = acts[c]; rig.animation_data.action = act; n = act.frame_range[1]; sc.frame_set(int(round(t * n))); bpy.context.view_layer.update(); M = rig.pose.bones["weapon"].matrix; props = []
        for k, (root, objs) in H.model.items():
            root.matrix_world = M if k == w else Matrix.Translation((0, 0, -50))
            if k == w: props.append(root)
            for o in objs:
                if o is root: continue
                if "at0" not in o: o["at0"] = [x for row in o.matrix_basis for x in row]
                o.matrix_basis = moving(k, c, t, o.name) @ Matrix(np.array(o["at0"]).reshape(4, 4).tolist()) if k == w else Matrix(np.array(o["at0"]).reshape(4, 4).tolist())
        bpy.context.view_layer.update(); p = rig.pose.bones; cams = [((0, 0, 0), (0, -1, 0), 82)]
        for s in near: h = p[f"middle0_{s}"].matrix.translation; m = 1 if s == "l" else -1; cams += [(tuple(h + Vector((m * .10, -.30, -.10))), tuple(h), 42), (tuple(h + Vector((-m * .22, .02, .24))), tuple(h), 42)]
        studio(f"{name}_{i}", rig, cams, (960, 540), 24, "gate", 3, props)
        tiles.append(os.path.join(hc.PREVIEWS, f"{name}_{i}.png"))
    return tiles


if __name__ == "__main__":
    hc.reset(); B = body(); H = Hands(B); rig = build(B, H); clips(rig, B, H)
    if "--no-export" not in hc.ARGS:
        rig.animation_data.action = None
        for b in rig.pose.bones: b.rotation_quaternion = (1, 0, 0, 0); b.location = (0, 0, 0)
        bpy.context.scene.render.fps = FPS; hc.export("player/arms", rig, animations=True)
    pick = [a for a in hc.ARGS if a.startswith("see=")]; sets = {"grips": [("bolt_idle", 0, "bolt", "lr"), ("flare_idle", 0, "flare", "r"), ("cutter_idle", 0, "cutter", "lr"), ("cutter_use", 0, "cutter", "r")], "bolt": [("bolt_reload", x, "bolt", "l") for x in (.12, .40, .64, .78)], "flare": [("flare_reload", x, "flare", "l") for x in (.15, .45, .55, .85)], "other": [("radio_hold", 0, None, "l"), ("radio_give", .6, None, "l"), ("pull_lever", .45, None, "r"), ("tear_tag", .4, None, "r"), ("heal", .65, None, "r"), ("empty_idle", 0, None, "l")]}
    for a in pick:
        for k in a[4:].split(","): look(rig, H, "arms_" + k, sets[k])
