"""Ivo, the ship's electrician: about sixty, heavy, grey stubble, glasses pushed up on thinning hair, navy boiler suit and a tool belt."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from survivors import *

TONE_I = (.735, .545, .455); TABLE = (.75, .755); PIVOT, KNOB, THROW = A(0, -.85, 1.36), .255, 55.0     # table edge and height; the release lever


def shape():
    def own(s, E, mz, N, C): s.push((0, N[1] + .010, N[2] + .012), (.009, .016, .009), (0, -.0022, .0008), False); s.swell((.046, -.105, mz + .020), (.015, .03, .014), .0016); s.swell((.043, -.092, mz - .029), (.016, .03, .011), .0042); s.crease([(.034, mz - .016), (.0365, mz - .026), (.0345, mz - .036)], .0030, .0011, .7, (1, 0, 0)); s.swell((.026, -.135, mz + .024), (.012, .02, .012), .0016); s.push((.020, -.142, E[2] + .024), (.018, .02, .008), (0, -.0018, -.0014))
    s = features("male", nose=1.3, long_nose=.5, bridge=.6, lips=-.3, jaw=1.1, cheek=.6, heavy=1.5, fold=1.5, ridge=1.1, bags=1.9, ears=1.1, age=1.45, extra=own); return Body("male", s, {"neck": .93}, 1.80, .026, {"chest": (1.08, 1.16, 1), "spine2": (1.13, 1.42, 1), "spine1": (1.18, 1.56, 1), "hips": (1.12, 1.27, 1), "upper": 1.09, "fore": 1.14, "hand": 1.05, "thigh": 1.08, "shin": 1.03, "neck": 1.12, "clavicle": 1.04})


def ring_on(sheet_, B, z, n=72):
    """Points and outward directions round what is worn at height z (hull, base metres)."""
    k = B.size; bv = surface(*sheet_); c, r = waist_ring(B, z, n); a = 2 * math.pi * np.arange(n) / n; u = np.stack([np.cos(a), np.sin(a), 0 * a], 1); R = []
    for i in range(n): far = r[i] + .075 * k; h = bv.ray_cast(Vector(c + u[i] * far), Vector(-u[i])); R.append(max(r[i], far - h[3]) if h[0] else r[i])
    R = np.array(R)
    for _ in range(4): R = np.maximum(R, (np.roll(R, 1) + np.roll(R, -1)) / 2 * .999)
    return c, u, R


def hung(B, obj, at, out, bone="hips", tilt=0.0):
    """Library shapes (built with their back at y = 0, outward -Y) fixed to the belt."""
    R = aim((0, -1, 0), out); up = R @ A(0, 0, 1); fix = np.stack([unit(np.cross(A(0, 0, 1), -out)), -out, A(0, 0, 1)], 1); q = [t for o in obj for t in from_object(o)]
    for t in q: t.P = at + (t.P @ rot("y", tilt).T) @ fix.T; t.rigid(bone)
    return q


def tool_belt(B, sheet_):
    k = B.size; z = .985; c, u, r = ring_on(sheet_, B, z); n = len(u); mid = c + u * (r + .004)[:, None]; loop_ = np.concatenate([mid, mid[:1]]); un = np.concatenate([u, u[:1]]); out = [band(B, loop_, .052 * k, .0055, "leather_brown", None, un)]; at = lambda deg: (lambda i: (mid[i] + u[i] * .0055, u[i]))(int(round((deg % 360) / 360 * n)) % n); f, d = at(270); o = hc.prism(hc.rounded_rect(.062, .060, .006), .005, mat="brushed_steel", bevel=.0014, holes=[hc.rounded_rect(.044, .042, .004)]); pin = hc.cyl(.0022, .052, (0, -.007, 0), (0, 90, 0), "brushed_steel", .0005, 8)
    q = [t for x in (o, pin) for t in from_object(x)]
    for t in q: t.P = t.P + f; t.rigid("hips")
    out += q; pouch = lambda w, h, dp: [hc.box((w, dp, h), (0, -dp / 2, -h * .30), mat="leather_brown", bevel=.008, segments=2), hc.box((w * 1.04, dp * 1.08, h * .30), (0, -dp / 2 - .0015, h * .10), mat="leather_black", bevel=.006, segments=2), hc.cyl(.0050, .004, (0, -dp - .004, h * .00), (90, 0, 0), "brass", .001, 10)]
    p, d = at(322); out += hung(B, pouch(.105, .130, .045), p, d); p, d = at(208)
    # Right hip: an open sheath with two screwdrivers, pliers and a lamp tester.
    drv = lambda x, col, L, s: [hc.cyl(.0105, .075, (x, -.020, .058 + s), mat=col, bevel=.003, sides=10), hc.cyl(.0065, .016, (x, -.020, .016 + s), mat="brushed_steel", bevel=.001, sides=8), hc.cyl(.0032, L, (x, -.020, -.025 + s), mat="brushed_steel", bevel=.0004, sides=6)]
    out += hung(B, [hc.box((.110, .036, .120), (0, -.020, -.045), mat="leather_brown", bevel=.007, segments=2), hc.box((.112, .040, .016), (0, -.020, .006), mat="leather_black", bevel=.003), *drv(-.034, "red_paint", .08, 0), *drv(-.006, "yellow_paint", .08, .010), hc.box((.013, .012, .085), (.022, -.018, .050), (0, 6, 0), mat="rubber_black", bevel=.004), hc.box((.013, .012, .085), (.040, -.018, .050), (0, -6, 0), mat="rubber_black", bevel=.004)], p, d)
    p, d = at(150); out += hung(B, [hc.cyl(.033, .020, (0, -.016, -.055), (90, 0, 0), "ink_black", .002, 20), hc.cyl(.018, .0215, (0, -.016, -.055), (90, 0, 0), "card_cream", .001, 16), hc.box((.012, .004, .050), (0, -.005, -.012), mat="leather_black", bevel=.001)], p, d); p, d = at(28); out += hung(B, [hc.cyl(.0175, .130, (0, -.022, -.045), mat="dark_enamel", bevel=.003, sides=16), hc.cyl(.0235, .030, (0, -.022, -.122), mat="dark_enamel", bevel=.004, sides=16), hc.box((.046, .004, .022), (0, -.0425, -.035), mat="leather_black", bevel=.001), hc.box((.052, .006, .100), (0, -.003, -.03), mat="leather_black", bevel=.002)], p, d); return out


def pockets(B, sheet_):
    """Two breast pockets with flaps, a pencil and folding rule, a fly front with a pull, and stitching across the shoulders."""
    k, L = B.size, B.lift; bv = surface(*sheet_); up = B.J0["neck"][2] - 1.385; out = []
    def patch(x0, x1, z0, z1, lift, mat, m=8, n=8, sag=0.0):
        G = np.array([[on(bv, A(x * k, -.5, (z - sag * math.sin(math.pi * (x - x0) / (x1 - x0))) * k + L), lift * k)[0] for x in np.linspace(x0, x1, n)] for z in np.linspace(z1, z0, m)]); P = G.reshape(-1, 3)
        F = facing(P, grid_faces(m, n), A(0, -1, 0)); return panel(P, F, mat, smoothed_weights(B, P, F, 3), None, .003)
    for s in (-1, 1): out += [patch(*sorted((s * .055, s * .150)), 1.150 + up, 1.262 + up, .0030, "cloth_navy"), patch(*sorted((s * .052, s * .153)), 1.232 + up, 1.272 + up, .0065, "cloth_navy", 5, 9, .006)]; c, n = on(bv, A(s * .102 * k, -.5, (1.238 + up) * k + L), .0068 * k); out += button(B, c, n, .0068 * k, "dark_steel")
    G = np.array([[on(bv, A(x * k, -.5, z * k + L), (.0050 if abs(x) < .018 else .0005) * k)[0] for x in (-.021, -.017, -.008, .008, .017, .021)] for z in np.linspace(1.330 + up, .93, 34)]); P = G.reshape(-1, 3); F = facing(P, grid_faces(34, 6), A(0, -1, 0)); out.append(Part(P, F, "cloth_navy", smoothed_weights(B, P, F, 3), box_uv(P, F)))
    for x in (-.0150, .0150): e = np.array([on(bv, A(x * k, -.5, z * k + L), .0056 * k)[0] for z in np.linspace(1.325 + up, .94, 40)]); out.append(strip(e, .0007, "cloth_canvas", body_weights(B, e), 4))
    c, n = on(bv, A(.092 * k, -.5, (1.258 + up) * k + L), .010 * k)
    for o in (hc.cyl(.0036, .105, (0, 0, .012), mat="yellow_paint", bevel=.0008, sides=6), hc.box((.016, .006, .115), (.018, 0, .004), mat="orange_paint", bevel=.0012)):
        for q in from_object(o): q.P = q.P * k + c; q.W = np.repeat(body_weights(B, c[None]), len(q.P), 0); out.append(q)
    c, n = on(bv, A(-.102 * k, -.5, (1.296 + up) * k + L), .0030 * k); G = np.array([[on(bv, c + A(x, -.4, z), .0032)[0] for x in np.linspace(-.036, .036, 7)] for z in np.linspace(.010, -.010, 4)]); P = G.reshape(-1, 3); F = facing(P, grid_faces(4, 7), A(0, -1, 0)); out.append(Part(P, F, "cloth_shirt", body_weights(B, P), box_uv(P, F)))
    letters = {"I": ((.5, 0, .5, 1),), "V": ((0, 1, .5, 0), (1, 1, .5, 0)), "O": ((0, 0, 0, 1), (1, 0, 1, 1), (0, 0, 1, 0), (0, 1, 1, 1))}
    for i, ch in enumerate("IVO"):
        for a, b, d, e in letters[ch]:
            p = [c + A((i - 1) * .017 + (x - .5) * .009, 0, (z - .5) * .011) for x, z in ((a, b), (d, e))]; path = np.array([on(bv, q + A(0, -.4, 0), .0040)[0] for q in (p[0], (p[0] + p[1]) / 2, p[1])]); out.append(strip(path, .0010, "cloth_oxblood", body_weights(B, path), 4))
    return out


def dress(B):
    hair_ = hair_texture("tex_ivo_hair", (.44, .42, .395), (.66, .645, .615), (.5, .5), 512, 27, .78).name; S = Scalp(B); e = B.J0["eye_l"][2]; P = face_of(B, "tex_ivo", face_painter(TONE_I, .9, 1.25, .8, (.60, .37, .33), .5, stubble=1.5, stubble_color=(.47, .46, .45), under_eye=.95, seed=131, wrinkles=lines("male", 1.6), sweat=.9, brow=((.33, .29, .26), .5), scalp=((.40, .36, .33), lambda c: .55 * ramp(hairline(c.P, "male") + .006 * vnoise(c.P, 200, 5), -.006, .010) * (1 - .75 * ramp(c.P[:, 2], c.J["eye_l"][2] + .050, c.J["eye_l"][2] + .085)) * (np.abs(c.P[:, 0]) < .079))), 2048, .55, eye=dict(iris=(.115, .175, .215), white=(.68, .60, .53)), brows=190, brow_mat=hair_, brow_len=.0100, lashes_=(26, 12))
    side = lambda c: (1 - .985 * ramp(c[:, 2], e + .046, e + .072)); P.append(worn(comb(B, S, hair_, 1500, away((0, .1, 1), (0, .75, 0)), lambda d: .025 - .008 * float(ramp(d[2], .3, .8)), lambda d: .0085 - .004 * float(ramp(d[2], .3, .8)), 28, (.0007, .05), .0025, 1, 5, side, gravity=.55, fold=.4, gap=.002))); P.append(worn(comb(B, S, hair_, 170, away((.1, -1, .25), (0, .3, 0)), .050, .0030, 29, (.0010, .06), .0016, 1, 7, lambda c: ramp(c[:, 2], e + .055, e + .075), gravity=.0, fold=.4)))
    lo = lower(B, "cloth_navy", 1.03, .085, (.098, .094), .013, .42, seed=14, folds=1.3); tee = upper(B, "cloth_shirt", 1.22, -.24, .004, neck=-.006, tight=True, ratio=.25); hi = upper(B, "cloth_navy", .955, .165, .015, neck=-.014, vee=.060, flare=.0, folds=1.35, seed=15, ratio=.45, under=lo.sheet, over=tee.sheet, slack=.08); both = merged(hi.sheet, lo.sheet); cuffs_ = [lighten(q, .5) for q in [rolled(B, s, .135, .178, .0085, "cloth_navy", 34 + i, .006, slope=.004) for i, s in enumerate(SIDES)]]
    tuck(tee, lo, hi); P += [lo, hi, tee, *cuffs_, *neckline(B, "cloth_navy", .050, .034, over=hi.sheet), *pockets(B, hi.sheet), *tool_belt(B, both), hands_of(B, "tex_ivo", hand_painter(TONE_I, .9, 1.3, .7, 27, sweat=.5), 1024, .40, .09), *shoes(B, "leather_black", .20, .026, .55), *spectacles(B, .06, 47)]; return [scaled(q) for q in P]


def pocket_at(B): c, _ = waist_ring(B, 1.10); return A(0, c[1], 1.16 * B.size + B.lift)


def build_ivo(B): parts, _ = kept("ivo", lambda: (dress(B), None)); at = pocket_at(B); return assemble("ivo", parts + on_bone(handset(), 0, at), B.J, extra=(("prop_radio", at, "chest"),)), parts


def lever_angle(x):
    """The engine's lever: driven from 1.4 s, over in half a second."""
    return THROW * float(np.clip((x - 1.4) / .5, 0, 1))


class Ivo(Motion):
    def __init__(self, rig, B, parts):
        super().__init__(rig, B, parts, .060, stoop=4.0, quick="draft" in hc.ARGS); self.prop("prop_radio", pocket_at(B)); self.set_huddle(); self.grip("radio_r", "r", Field(boxed((.056, .042, .176)), (-.10, -.09, -.16), (.10, .09, .16)), (.066, .030, -.070), (-.75, .10, .62), (.30, .95, .05), "prop_radio", sway=2); self.lowest()
        ball = hc.sphere(.040, (0, 0, KNOB)); stem = hc.cyl(.0125, .19, (0, 0, .11)); self.grip("lever_r", "r", Field([ball, stem], (-.10, -.10, .10), (.10, .10, .34)), (-.010, .060, KNOB + .028), (.05, -.96, .05), (0, .10, 1), "lever", sway=2); [bpy.data.objects.remove(o) for o in (ball, stem)]

    def kneel(self, t, secs=7.0):
        """Right knee down, left foot flat, working at something low in front of him."""
        k, J = self.k, self.B.J; p = Pose(self.B); thigh = np.linalg.norm(J["shin_r"] - J["thigh_r"]); b = wave(t, 2); work = wave(t, 4, .1); p.at = A(-.01 + .004 * wave(t, 1), .02, thigh + .075 * k) - J["hips"] * A(0, 1, 1) + A(0, 0, J["hips"][2] - J["thigh_r"][2]); p.spine(20 + self.stoop - .6 * b + .8 * work, 2, -5, (.10, .28, .32, .30)); p.set("hips", 6, 0, 4); p.head(14 + 2 * wave(t, 1, .3), 3, 5 * wave(t, 1)); p.leg("l", A(.13 * k, -.36 * k, J["foot_l"][2]), A(.18, -1, 0), A(.12, -1, .8)); an = A(-.11 * k, .47 * k, .125 * k); p.leg("r", an, A(-.05, -.62, -.78), A(-.05, -1, -.6), up=A(0, -.78, .62)); p.set("toe_r", -52)
        C = p.world("chest")[1]; z = .62; tw = wave(t, 4); r = Hold((-.12 + .012 * tw, -.46, z + .05 + .008 * work), (.42, -.86, -.30), (-.45 + .25 * tw, .10, .85), digits_of(Pose(self.B).fingers("r", (38, 46, 24), (44, 52, 28), (50, 56, 30), (54, 58, 30), (14, 22, 18)), "r")); l = Hold((.13, -.45, z + .02), (-.50, -.85, -.10), (.55, .10, .80), digits_of(Pose(self.B).fingers("l", (28, 36, 20), (34, 42, 22), (38, 46, 24), (42, 48, 24), (6, 14, 12)), "l")); self.arm(p, "r", r, elbow=A(-.7, .5, -.5)); self.arm(p, "l", l, elbow=A(.7, .5, -.5)); p.eyes((.0, -.62, z)); return p.face(frown=.55, jaw=.5)

    def ear(self, p, k=1.0, turn=None):
        """The handset at his right ear, mouthpiece toward his mouth; k = 0: lowered to his chest."""
        R, h = p.world("head"); C, c = p.world("chest"); Q = lambda M: Matrix(M.tolist()).to_quaternion(); T = getattr(self, "tilts", {}); u, v = turn or T.get(1, (-36, 90)); up = R @ rot("x", u) @ rot("z", v); u, v = turn or T.get(0, (14, 168)); low = C @ turned(v, u, 10); K = np.array(Q(low).slerp(Q(up), k).to_matrix()); a, b = c + C @ (A(-.09, -.34, -.14) * self.k), h + R @ (A(-.106, -.050, .000) * self.k); self.carry(p, "prop_radio", K, a + (b - a) * k + A(-.05, -.08, 0) * math.sin(math.pi * k))
        if turn: return p
        e = self.elbows; self.arm(p, "r", "radio_r", elbow=e[1] * k + e[0] * (1 - k), shrug=(4, 7 * k)); return p

    def lowest(self):
        """The way of holding the receiver, at the ear and at the chest, that asks least of shoulder, forearm and wrist."""
        self.tilts = {}
        for k, base_, us, vs in ((1, lambda: self.stand(0, lean=8, nod=5, tilt=-5, weight=-.3), (-75, -62, -49, -36, -23, -10), (66, 82, 98, 114)), (0, lambda: self.stand(0, lean=6, nod=4, weight=-.3), (-16, 0, 14, 28), (120, 140, 160, 180, 200))):
            best = None
            for u in us:
                for v in vs:
                    p = self.ear(base_(), k, (u, v)); e = self.easiest(p, "r", "radio_r", (-.45, -.15, -1), shrug=(4, 7 * k)); c = self.asks + (abs(u + 36) + abs(v - 90)) * .15 * k
                    if best is None or c < best[0]: best = (c, u, v, e)
            self.tilts[k] = best[1:3]; self.elbows[k] = best[3]; print(f"  receiver {k}: tilt {best[1]} roll {best[2]} elbow {np.round(best[3], 2)} cost {best[0]:.0f}", flush=True)

    def hold_receiver(self, t, secs=7.0):
        p = self.stand(t, secs, lean=8, nod=5 + 1.5 * wave(t, 1), tilt=-5, look=4 * wave(t, 1, .3), weight=-.3); self.ear(p); self.arm(p, "l", "wrap_l", elbow=A(.55, -.2, -1)); p.eyes(yaw=6 * wave(t, 2, .2), pitch=10); return p.face(frown=.45, sad=.25, jaw=.8)

    def reaction_still(self, t, secs=5.0):
        """Eli answers: he stops dead, his eyes come up, and the receiver sinks."""
        x = t * secs; a = rise(x, .25, .60); low = rise(x, 2.0, 4.4)
        p = self.stand(0, secs, lean=8 - 4 * a + 2 * low, nod=5 - 8 * a + 7 * low, tilt=-5 + 5 * low, look=0, weight=-.3, sway=.25); self.ear(p, 1 - low); self.arm(p, "l", "wrap_l", None, low * .85, elbow=A(.6, -.0, -1), arc=(.03, -.04, 0)); p.eyes(yaw=0, pitch=10 - 12 * a + 8 * low); p.shut = 9 - 6 * a + 5 * low + 40 * rise(x, 3.1, 3.2) * (1 - rise(x, 3.25, 3.4)); return p.face(sad=.25 + .7 * a, raise_=.75 * a - .3 * low, jaw=.8 + 4.2 * a - 1.2 * low, frown=.45 * (1 - a) + .2 * low)

    def point(self, t, secs=2.8):
        """An arm out ahead of him with the whole hand behind it."""
        a = rise(t, .06, .30) * (1 - rise(t, .78, 1.0)); p = self.stand(t, secs, lean=5 * a, turn=16 * a, look=-13 * a, nod=-1); S = p.world("upper_r")[1]; q = Pose(self.B).fingers("r", (2, 5, 3), (62, 80, 45), (68, 84, 48), (70, 84, 48), (26, 30, 34)); h = Hold(S + A(-.05, -.515, .035) * self.k * (1 + .010 * wave(t, 4)), (.04, -1, .06), (-.55, .05, .83), digits_of(q, "r")); self.arm(p, "r", None, h, a, elbow=A(-.6, .3, -1), arc=(-.05, -.05, -.02), shrug=(3 * a, 8 * a)); self.arm(p, "l", self.hanging(p, "l", t, 4)); self.speech(p, t, secs, 7, .7 * a, sad=.2, frown=.3); p.eyes(yaw=0, pitch=0); return p

    def lever(self, deg): return rot("x", -deg), PIVOT

    def pull_release(self, t, secs=3.4):
        """Reaches the release, takes the ball, and drags it down toward himself with his weight (lever: 1.4 to 1.9 s)."""
        x = t * secs; g = rise(x, .15, 1.0); off = rise(x, 2.45, 3.2); d = lever_angle(x); pull_ = rise(x, 1.36, 2.0); w = rise(x, .95, 1.4) * (1 - rise(x, 2.1, 3.0)); p = self.stand(0, secs, lean=14 * g * (1 - off) + 3 - 13 * pull_ * (1 - off), nod=-6 * g * (1 - off) + 4 * pull_, turn=9 * g * (1 - pull_) * (1 - off), look=-6 * g * (1 - off), weight=-.3, feet=((.02, -.10), (-.02, .16)), sway=.2, drop=.028 + .035 * pull_ * (1 - off)); p.at = p.at + A(0, -.06 * g * (1 - off) + .085 * pull_ * (1 - off), 0); R, o = self.lever(d); p.frames = {**getattr(p, "frames", {}), "lever": (R, o)}; L = self.h["lever_r"]; hand = Hold(L.wrist, R.T @ rot("x", -d * .45) @ L.f, R.T @ rot("x", -d * .45) @ L.b, L.digits, "lever")
        # The palm rolls over the ball as the lever comes down, so the wrist never folds.
        c = A(0, 0, KNOB); Q = R.T @ rot("x", -d * .45); hand = Hold(c + Q @ (L.wrist - c), Q @ L.f, Q @ L.b, L.digits, "lever")
        p.set("clavicle_r", 0, 5 * g, -4 * g); J = self.B.J; full = .975 * (np.linalg.norm(J["fore_r"] - J["upper_r"]) + np.linalg.norm(J["hand_r"] - J["fore_r"]))
        for _ in range(3): rest = self.hold(p, hand).wrist - p.world("upper_r")[1]; p.at = p.at + unit(rest) * A(1, 1, .4) * max(0, np.linalg.norm(rest) - full) * g * (1 - rise(x, 2.45, 2.95))
        p.feet(*p.footing)
        if off: self.arm(p, "r", hand, self.hanging(p, "r", t, 6), off, elbow=A(-.55, .2, -1), arc=(-.06, .05, .04))
        else: self.arm(p, "r", None, hand, g, elbow=A(-.55, .2, -1), arc=(-.03, -.13, -.06), shrug=(5 * g, 4 * g))
        self.arm(p, "l", self.hanging(p, "l", t, 4 + 9 * w, .01, 1 + .7 * w)); p.eyes(tuple(o + R @ c) if off < .5 else None, pitch=4); return p.face(frown=.35 + .6 * w, jaw=.4 + .4 * w, sad=.3)

    def throw_breaker(self, t, secs=2.2):
        """A knife switch at chest height, thrown up and away with the right arm."""
        x = t * secs; g = rise(x, .10, .60); u = rise(x, .75, .98); off = rise(x, 1.35, 2.05); C0 = self.stand(0).world("chest")[1]; p = self.stand(0, secs, lean=7 * g * (1 - off), turn=(-7 + 20 * u) * g * (1 - off), look=(5 - 14 * u) * g * (1 - off), nod=3, weight=-.2, sway=.2, feet=((.02, -.06), (-.02, .10))); q = Pose(self.B).fingers("r", (58, 72, 40), (62, 76, 42), (66, 78, 44), (68, 78, 44), (24, 30, 28)); a = Hold(C0 + A(-.13, -.46, -.10) * self.k, (.10, -.98, -.10), (-.35, .0, .94), digits_of(q, "r")); b = Hold(C0 + A(-.13, -.52, .20) * self.k, (.10, -.80, .58), (-.35, .52, .78), digits_of(q, "r")); self.arm(p, "r", None if u == 0 and g < 1 else blend_hold(a, b, u, (0, -.04, 0)), a if u == 0 else (blend_hold(a, b, u, (0, -.04, 0)) if off == 0 else self.hanging(p, "r", t, 4)), g if u == 0 else off, elbow=A(-.7, .3, -.8), arc=(-.04, 0, 0)); self.arm(p, "l", self.hanging(p, "l", t, 4)); p.eyes(yaw=4, pitch=4); p.shut = 7 + 30 * rise(x, .88, .96) * (1 - rise(x, 1.05, 1.25)); return p.face(frown=.7 * g * (1 - off) + .1, jaw=.4)

    def exhausted(self, t, secs=8.0):
        """Forearms on his thighs, head low."""
        b = wave(t, 2); p = self.seat(t, secs, .45, 40, 20, .15, .34); p.head(10 + 2 * wave(t, 1, .2) - 1.0 * b, 2, 3 * wave(t, 1, .5))
        for s, m in (("l", 1), ("r", -1)): kn = p.world(f"shin_{s}")[1]; w = kn + A(-.070 * m, .045, .095 + (.022 if s == "r" else 0)) * self.k; q = Pose(self.B).fingers(s, (24, 26, 14), (28, 30, 16), (32, 32, 16), (34, 34, 18), (4, 10, 10)); self.arm(p, s, Hold(w, (-.62 * m, -.50, -.60), (.10 * m, -.80, .59), digits_of(q, s)), elbow=A(.55 * m, .75, .10), shrug=(4 + .8 * b, 6))
        p.eyes(pitch=14); p.tired = 20; return p.face(sad=.7, jaw=1.4 + .8 * b, frown=.2)


def ivo_clips(rig, B, parts):
    M = Ivo(rig, B, parts); m = M.make; mood = dict(sad=.15, frown=.35); m("idle", 7.0, lambda t: M.idle(t, 7.0, lean=1, nod=4, feet=((.03, 0), (-.03, .02))), True, 9); m("walk", 1.16, lambda t: M.walk(t, 1.16, arms=17, wide=-.018), True, 9); m("talk_a", 6.0, lambda t: M.talk(t, 6.0, "a", mood), True, 9); m("talk_b", 7.0, lambda t: M.talk(t, 7.0, "b", mood), True, 9); m("kneel_work", 7.0, M.kneel, True, 9); m("hold_receiver", 7.0, M.hold_receiver, True, 9); m("reaction_still", 5.0, M.reaction_still); m("point", 2.8, M.point, lids=8); m("pull_release", 3.4, M.pull_release, lids=9); m("throw_breaker", 2.2, M.throw_breaker); m("sit_exhausted", 8.0, M.exhausted, True); m("look_up", 4.0, M.look_up, lids=8); return M


def ivo_reel(rig, M):
    ball = hc.sphere(.040, (0, 0, KNOB), mat="lamp_amber"); stem = hc.cyl(.0125, .23, (0, 0, .11), mat="brass"); piv = hc.empty("lever_preview") if hasattr(hc, "empty") else bpy.data.objects.new("lever_preview", None)
    if piv.name not in bpy.context.scene.collection.objects and not piv.users_collection: bpy.context.scene.collection.objects.link(piv)
    for o in (ball, stem): o.parent = piv
    def place(rg, c, t): R, o = M.lever(lever_angle(t)); piv.matrix_world = Matrix.Translation(Vector(o if c == "pull_release" else (0, 0, -40))) @ Matrix(R.tolist()).to_4x4()
    T = lambda c, ts, e=(-1.5, -3.1, 1.4), at=(0, -.12, .93), f=35: [(c, t, e, at, f) for t in ts]; side = (-3.0, -1.6, 1.4); film("ivo_clips", rig, T("idle", (0, 3)) + T("walk", (0, .29, .58), (3.1, -.9, 1.15)) + T("talk_a", (1, 2.6)) + T("talk_b", (3,)) + T("kneel_work", (0, 3), side, (0, -.15, .6)) + T("hold_receiver", (0, 4)) + T("reaction_still", (.8, 2.8, 5)) + T("point", (1.3,)) + T("pull_release", (.6, 1.3, 1.63, 2.0, 2.8), side, (0, -.3, 1.0), 38) + T("throw_breaker", (.65, 1.1), side) + T("sit_exhausted", (0, 4), (2.6, -2.2, 1.2), (0, -.2, .65)) + T("look_up", (2,)), (380, 560), 8, "flat", 12, (ball, stem), place)
    near = lambda c, t, b, e=(-.30, -.36, .14), f=32: (c, t, e, (0, 0, 0), f, b); film("ivo_holds", rig, [near("hold_receiver", 0, "middle0_r", (-.45, -.25, .05)), near("hold_receiver", 0, "head", (-.35, -.75, .05), 30), near("reaction_still", 5, "middle0_r", (-.30, -.40, .15)), near("pull_release", 1.3, "middle0_r", (-.35, .10, .25)), near("pull_release", 2.0, "middle0_r", (-.40, .0, .25)), near("sit_exhausted", 1, "middle0_r", (.1, -.6, .15), 34), near("kneel_work", 1, "middle0_r", (.0, -.5, .30), 36), near("point", 1.3, "middle0_r", (-.40, -.3, .1))], (620, 620), 4, "flat", 20, (ball, stem), place)


def ivo_look(rig, B):
    k = B.size; H = B.J["head"] + A(0, -.03, .055) * k; far = lambda a, d, z=0: tuple(H + A(math.sin(math.radians(a)) * d, -math.cos(math.radians(a)) * d, z)); g = lambda a: (3.6 * math.sin(math.radians(a)), -3.6 * math.cos(math.radians(a)), 1.2); mid = (0, 0, .92); studio("ivo", rig, [(far(0, .95), tuple(H), 20), (far(-38, .95), tuple(H), 20), (far(90, .95), tuple(H), 20), (g(0), mid, 32), (g(-40), mid, 32), (g(180), mid, 32), (tuple(B.J["hips"] + A(-.45, -.55, .15)), tuple(B.J["hips"] + A(0, 0, .06)), 40), (tuple(B.J["chest"] + A(.2, -.8, .1)), tuple(B.J["chest"] + A(0, 0, .03)), 34)], (720, 900), 24, "flat", 4)


if __name__ == "__main__":
    hc.reset(); B = shape(); rig, parts = build_ivo(B)
    if "clips" in hc.ARGS or "export" in hc.ARGS:
        M = ivo_clips(rig, B, parts)
        if "export" in hc.ARGS: exported(rig, "people/ivo")
        if "clips" in hc.ARGS: ivo_reel(rig, M)
    if "look" in hc.ARGS: at_rest(rig); ivo_look(rig, B)     # After the export: previews fill the materials with textures the game file must not carry.
