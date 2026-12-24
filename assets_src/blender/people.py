"""Shared human system for HEADCOUNT: base bodies, shaping, skeleton, skinning, painted skin, eyes and glTF assembly.

Every person starts from the CC0 'Blender Studio Human Base Meshes' bodies. A character script shapes the face and body
with brushes written in the base body's own coordinates, so the same landmarks serve mesh, skeleton and painting.

Coordinates: metres, Z up, the person faces -Y; +X is the person's LEFT. Bone names end in _l / _r.
Bones are axis aligned in the rest pose: a bone's local rotation is a rotation about the model's own axes.
"""
import pickle
import glob, hashlib, inspect, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import hc

SOURCE = next(iter(glob.glob(os.path.expanduser("~/tools/human-base-meshes/extracted/*/human_base_meshes_bundle.blend"))), "")
CACHE = os.path.join(hc.ROOT, "tmp", "people")
A = lambda *v: np.array(v, float)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
smooth01 = lambda x: (lambda t: t * t * (3 - 2 * t))(np.clip(x, 0, 1))
ramp = lambda x, a, b: smooth01((x - a) / (b - a))
MIRROR = A(-1, 1, 1)


def rot(axis, deg):
    """Rotation matrix about an axis ('x', 'y', 'z' or a vector)."""
    a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}.get(axis, axis) if isinstance(axis, str) else axis
    a = unit(np.array(a, float)); t = math.radians(deg); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K


# ---- noise ----
def _hash(i, j, k, seed):
    h = (i * 73856093 ^ j * 19349663 ^ k * 83492791 ^ seed * 2654435761) & 0xFFFFFFFF; h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF; return ((h ^ (h >> 16)) & 0xFFFFFF) / float(0xFFFFFF)


def vnoise(P, freq, seed=0):
    """Smooth value noise in [-1, 1] at world-space points."""
    q = np.asarray(P, float) * freq + 1000.; i = np.floor(q).astype(np.int64); f = q - i; f = f * f * f * (f * (f * 6 - 15) + 10); out = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2]); out = out + w * _hash(i[:, 0] + a, i[:, 1] + b, i[:, 2] + c, seed)
    return out * 2 - 1


def fbm(P, freq, octaves=4, seed=0, gain=.5):
    s, a, t = 0, 1, 0
    for o in range(octaves): s = s + a * vnoise(P, freq * 2 ** o, seed + o * 17); t += a; a *= gain
    return s / t


# ---- base bodies ----
_base = {}


def base(sex):
    """Levels 0-3 of a base body: P{L}, F{L} (quads), uv{L}, set{L} (artist's part labels), eye mesh and centres."""
    if sex in _base: return _base[sex]
    path = os.path.join(CACHE, f"body_{sex}.npz")
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True); b = f"GEO-body_{sex}_realistic"
        with bpy.data.libraries.load(SOURCE) as (s, d): d.objects = [b, b + ".eye.L", b + ".eye.R"]
        o = d.objects[0]
        for q in d.objects: bpy.context.scene.collection.objects.link(q)
        sets = np.zeros(len(o.data.polygons), int); o.data.attributes[".sculpt_face_set"].data.foreach_get("value", sets); out = {}
        for L in range(1, 4):
            o.modifiers[0].levels = L; bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            P = np.zeros(len(e.vertices) * 3); e.vertices.foreach_get("co", P); F = np.zeros(len(e.loops), np.int64); e.loops.foreach_get("vertex_index", F); uv = np.zeros(len(e.loops) * 2); e.uv_layers[0].data.foreach_get("uv", uv)
            per = [0]
            for p in o.data.polygons: per.append(per[-1] + (4 ** L if len(p.vertices) == 4 else 3 * 4 ** (L - 1)))
            s = np.repeat(sets, np.diff(per)); out.update({f"P{L}": P.reshape(-1, 3), f"F{L}": F.reshape(-1, 4), f"uv{L}": uv.reshape(-1, 4, 2), f"set{L}": s}); assert len(s) == len(F) // 4
        eye = d.objects[1]; out["eyeP"] = np.array([v.co[:] for v in eye.data.vertices]); out["eye_l"] = np.array(d.objects[1].matrix_local.translation); out["eye_r"] = np.array(d.objects[2].matrix_local.translation)
        for q in d.objects: bpy.data.objects.remove(q)
        np.savez(path, **out)
    _base[sex] = dict(np.load(path)); return _base[sex]


def vertex_normals(P, F):
    n = np.cross(P[F[:, 2]] - P[F[:, 0]], P[F[:, 3 % F.shape[1]]] - P[F[:, 1]]) if F.shape[1] == 4 else np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(F.shape[1]): np.add.at(N, F[:, k], n)
    return unit(N)


def edges_of(F):
    E = np.concatenate([F[:, [i, (i + 1) % F.shape[1]]] for i in range(F.shape[1])]); E.sort(1); return np.unique(E, axis=0)


def diffuse(W, F, steps, amount=.5, mask=None):
    """Average vertex values over mesh neighbours. mask limits where it acts."""
    E = edges_of(F); E = np.concatenate([E, E[:, ::-1]]); n = len(W); c = np.maximum(np.bincount(E[:, 0], minlength=n), 1); W = W.astype(float); one = W.ndim == 1; W = W[:, None] if one else W; a = amount if mask is None else (amount * mask)[:, None]
    for _ in range(steps):
        S = np.stack([np.bincount(E[:, 0], W[E[:, 1], k], n) for k in range(W.shape[1])], 1); W = W + (S / c[:, None] - W) * a
    return W[:, 0] if one else W


# ---- shaping ----
class Sculpt:
    """Brush strokes in base coordinates, evaluated on any points of the body. x > 0 strokes are mirrored unless told not to."""

    def __init__(self, sex): self.b = base(sex); self.ops = []; self.sex = sex; self._front = None

    def snap(self, x, z):
        """A point of the front surface over (x, z)."""
        if self._front is None: P = self.b["P2"]; self._front = P[(P[:, 1] < -.03) & (P[:, 2] > 1.3)]
        d = np.hypot(self._front[:, 0] - x, self._front[:, 2] - z); near = self._front[d < max(.0025, d.min() + .0005)]; return A(x, near[:, 1].min(), z)

    def push(self, at, radius, by, mirror=True):
        """Move everything near `at` by `by`, falling off with a Gaussian of the given radius (number or xyz)."""
        self.ops.append(("push", A(*at), np.ones(3) * np.array(radius, float), A(*by), mirror)); return self

    def swell(self, at, radius, amount, mirror=True):
        """Inflate (or pinch, if negative) along the normals."""
        self.ops.append(("swell", A(*at), np.ones(3) * np.array(radius, float), amount, mirror)); return self

    def crease(self, path, width, depth, lip=.6, side=None, mirror=True, taper=.6):
        """A fold in the skin along (x, z) points of the front, with a rounded bulge on the `side` it hangs from."""
        self.ops.append(("crease", np.array([self.snap(*p) if len(p) == 2 else A(*p) for p in path]), width, depth, mirror, lip, None if side is None else A(*side), taper)); return self

    def scale(self, at, radius, k, mirror=True):
        """Scale round a centre with a Gaussian falloff. k: number or xyz."""
        self.ops.append(("scale", A(*at), np.ones(3) * np.array(radius, float), np.ones(3) * np.array(k, float), mirror)); return self

    def warp(self, fn):
        """Any function of points returning displacement."""
        self.ops.append(("warp", fn)); return self

    def height(self, P, only=None):
        """Sum of crease profiles at points, in metres along the normal."""
        h = np.zeros(len(P))
        for op in self.ops if only is None else only:
            if op[0] == "crease":
                for m in ((1, -1) if op[4] else (1,)): h += _crease(P * A(m, 1, 1), *op[1:4], *op[5:])
        return h

    def __call__(self, P, N):
        P = P.copy(); Q = P.copy()
        for op in self.ops:
            k = op[0]
            if k == "warp": Q = Q + op[1](P); continue
            if k == "crease": continue
            for m in ((1, -1) if op[4] else (1,)):
                s = A(m, 1, 1); d = ((P * s - op[1]) / op[2]); w = np.exp(-(d * d).sum(1))
                if k == "push": Q += w[:, None] * op[3] * s
                elif k == "swell": Q += (w * op[3])[:, None] * N
                elif k == "scale": Q += w[:, None] * (P * s - op[1]) * (op[3] - 1) * s
        return Q + N * self.height(P)[:, None]


def _crease(P, path, width, depth, lip, side, taper):
    out = np.zeros(len(P)); r = width * 4.5; near = np.nonzero(((P > path.min(0) - r) & (P < path.max(0) + r)).all(1))[0]
    if not len(near): return out
    Q = P[near]; best = np.full(len(Q), 9.); tt = np.zeros(len(Q)); off = np.zeros((len(Q), 3)); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    for i in range(len(path) - 1):
        a, d = path[i], path[i + 1] - path[i]; t = np.clip((Q - a) @ d / (d @ d), 0, 1); c = Q - a - t[:, None] * d; k = np.linalg.norm(c, axis=1); m = k < best; best[m] = k[m]; tt[m] = (L[i] + t[m] * (L[i + 1] - L[i])) / L[-1]; off[m] = c[m]
    fade = np.clip(np.sin(np.pi * np.clip(tt, 0, 1)), 0, 1) ** taper; v = -np.exp(-(best / width) ** 2)
    if side is not None: s = off @ unit(side); v = v + lip * np.exp(-((s - width * 1.7) / (width * 1.3)) ** 2) * np.exp(-(np.maximum(best - np.abs(s), 0) / width) ** 2)
    out[near] = v * depth * fade; return out


# ---- skeleton ----
SIDES = ("l", "r")
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
PARENT = {"root": None, "hips": "root", "spine1": "hips", "spine2": "spine1", "chest": "spine2", "neck": "chest", "head": "neck", "jaw": "head"}
for _s in SIDES:
    PARENT.update({f"{b}_{_s}": "head" for b in ("eye", "lid", "brow", "mouth")}); PARENT.update({f"clavicle_{_s}": "chest", f"upper_{_s}": f"clavicle_{_s}", f"fore_{_s}": f"upper_{_s}", f"hand_{_s}": f"fore_{_s}", f"thigh_{_s}": "hips", f"shin_{_s}": f"thigh_{_s}", f"foot_{_s}": f"shin_{_s}", f"toe_{_s}": f"foot_{_s}"})
    for _f in FINGERS: PARENT.update({f"{_f}0_{_s}": f"hand_{_s}", f"{_f}1_{_s}": f"{_f}0_{_s}", f"{_f}2_{_s}": f"{_f}1_{_s}"})
BONES = list(PARENT); INDEX = {b: i for i, b in enumerate(BONES)}
FACE_BONES = [b for b in BONES if b == "jaw" or b.split("_")[0] in ("eye", "lid", "brow", "mouth")]

# Joint centres of the left side and the middle, in base coordinates.
JOINTS = {
    "female": {"root": (0, 0, 0), "hips": (0, .004, .935), "spine1": (0, .012, 1.01), "spine2": (0, .016, 1.10), "chest": (0, .014, 1.19), "neck": (0, .010, 1.385), "head": (0, -.022, 1.470), "jaw": (0, -.058, 1.502),
        "eye": (.0329, -.1209, 1.5344), "lid": (.0329, -.1209, 1.5344), "brow": (.030, -.125, 1.556), "mouth": (.022, -.135, 1.466),
        "clavicle": (.022, -.012, 1.365), "upper": (.146, .012, 1.343), "fore": (.2371, .0276, 1.0643), "hand": (.3400, -.0235, .8690),
        "thigh": (.082, .004, .885), "shin": (.1070, .004, .4560), "foot": (.1204, .045, .080), "toe": (.1520, -.066, .022),
        "thumb": [(.3400, -.0520, .8480), (.3452, -.0965, .8250), (.3504, -.1234, .8036), (.3560, -.1500, .7900)], "index": [(.3835, -.0790, .8010), (.3999, -.1094, .7636), (.4038, -.1236, .7410), (.4130, -.1385, .7160)],
        "middle": [(.3880, -.0610, .7960), (.4084, -.0834, .7495), (.4139, -.0967, .7208), (.4235, -.1090, .6930)], "ring": [(.3850, -.0410, .7900), (.4072, -.0570, .7424), (.4088, -.0658, .7173), (.4165, -.0750, .6910)], "pinky": [(.3790, -.0240, .7850), (.3967, -.0239, .7429), (.4004, -.0253, .7255), (.4095, -.0270, .7030)]},
    "male": {"root": (0, 0, 0), "hips": (0, .004, .940), "spine1": (0, .012, 1.02), "spine2": (0, .016, 1.11), "chest": (0, .014, 1.20), "neck": (0, .010, 1.400), "head": (0, -.022, 1.500), "jaw": (0, -.056, 1.538),
        "eye": (.0329, -.1218, 1.5737), "lid": (.0329, -.1218, 1.5737), "brow": (.030, -.127, 1.596), "mouth": (.024, -.133, 1.500),
        "clavicle": (.024, -.010, 1.378), "upper": (.170, .010, 1.358), "fore": (.2941, 0, 1.0905), "hand": (.3730, -.0600, .8860),
        "thigh": (.090, 0, .885), "shin": (.1370, .012, .4500), "foot": (.1719, .056, .070), "toe": (.2250, -.050, .020),
        "thumb": [(.3650, -.0880, .8650), (.3673, -.1330, .8415), (.3697, -.1581, .8175), (.3685, -.1860, .8060)], "index": [(.4050, -.1170, .8210), (.4194, -.1476, .7833), (.4200, -.1605, .7598), (.4235, -.1750, .7350)],
        "middle": [(.4100, -.1000, .8150), (.4296, -.1235, .7688), (.4322, -.1362, .7394), (.4375, -.1520, .7130)], "ring": [(.4090, -.0810, .8080), (.4302, -.0983, .7593), (.4279, -.1063, .7332), (.4320, -.1170, .7080)], "pinky": [(.4030, -.0650, .8010), (.4213, -.0631, .7579), (.4236, -.0626, .7395), (.4310, -.0620, .7170)]},
}


def base_joints(sex):
    """{bone: position} plus '<finger>3_x' tips, in base coordinates."""
    out = {}
    for k, v in JOINTS[sex].items():
        if isinstance(v, list):
            for i, p in enumerate(v): out[f"{k}{i}_l"] = A(*p); out[f"{k}{i}_r"] = A(*p) * MIRROR
        elif k in PARENT: out[k] = A(*v)
        else: out[f"{k}_l"] = A(*v); out[f"{k}_r"] = A(*v) * MIRROR
    return out


TAILS = {"hips": "spine1", "spine1": "spine2", "spine2": "chest", "chest": "neck", "neck": "head", **{f"{a}_{s}": f"{b}_{s}" for s in SIDES for a, b in (("clavicle", "upper"), ("upper", "fore"), ("fore", "hand"), ("thigh", "shin"), ("shin", "foot"), ("foot", "toe"), *((f"{f}{i}", f"{f}{i + 1}") for f in FINGERS for i in range(3)))}}


def heat_weights(sex):
    """Skin weights of the base body at level 1 from bone heat, with the face bones painted by landmark. Cached."""
    b = base(sex); path = os.path.join(CACHE, f"weights_{sex}.npz"); J = base_joints(sex); key = np.r_[np.concatenate([J[k] for k in sorted(J)]), 2.1]
    if os.path.exists(path):
        z = np.load(path)
        if len(z["key"]) == len(key) and np.allclose(z["key"], key): return z["W"].astype(float)
    P, F = b["P1"], b["F1"]; me = bpy.data.meshes.new("heat"); me.from_pydata((P * 10).tolist(), [], F.tolist()); o = bpy.data.objects.new("heat", me); bpy.context.scene.collection.objects.link(o)
    ar = bpy.data.armatures.new("heat"); ao = bpy.data.objects.new("heat_rig", ar); bpy.context.scene.collection.objects.link(ao); bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode="EDIT"); top = P[:, 2].max()
    for n in BONES:
        if n == "root" or n in FACE_BONES: continue
        e = ar.edit_bones.new(n); e.head = J[n] * 10; s = n[-2:]; e.tail = J[TAILS[n]] if n in TAILS else (0, J["head"][1] - .01, top - .02) if n == "head" else tuple(J["hand" + s] + (J["middle0" + s] - J["hand" + s]) * .75) if n.startswith("hand") else tuple(J["toe" + s] + A(.02 * (1 if s == "_l" else -1), -.05, -.006)); e.tail = e.tail * 10
    bpy.ops.object.mode_set(mode="OBJECT"); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); ao.select_set(True); bpy.context.view_layer.objects.active = ao; bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    W = np.zeros((len(P), len(BONES))); names = {g.index: INDEX[g.name] for g in o.vertex_groups}
    for v in me.vertices:
        for g in v.groups: W[v.index, names[g.group]] = g.weight
    bpy.data.objects.remove(o); bpy.data.objects.remove(ao); print("unweighted", (W.sum(1) < .5).sum(), flush=True)
    bad = W.sum(1) < .5; ok = np.nonzero(~bad)[0]; kd = tree(P[ok])
    for i in np.nonzero(bad)[0]: W[i] = W[ok[kd.find(P[i])[1]]]
    W /= W.sum(1, keepdims=True); W = clean_weights(W, P, J, b); W = face_weights(W, P, F, b, J); np.savez(path, W=W.astype(np.float32), key=key); return W


def clean_weights(W, P, J, b):
    """No bone reaches across the body: arms stay off the ribs, fingers off the forearm, one leg off the other."""
    for s, m in (("l", 1), ("r", -1)):
        x = P[:, 0] * m; leg = [INDEX[f"{k}_{s}"] for k in ("thigh", "shin", "foot", "toe")]; W[:, leg] *= ramp(x, -.03, .02)[:, None]
        arm = [i for n, i in INDEX.items() if n.endswith("_" + s) and n.split("_")[0] not in ("thigh", "shin", "foot", "toe", "clavicle") and n not in FACE_BONES]; W[:, arm] *= (x > .06)[:, None]
    dead = W.sum(1) < 1e-6; W[dead, INDEX["hips"]] = 1; return W / W.sum(1, keepdims=True)


def face_weights(W, P, F, b, J):
    """Carve the face bones out of the head's share."""
    sets = b["set1"]; n = len(P); E = J["eye_l"]; mz = J["mouth_l"][2] + .0015; my = J["mouth_l"][1]
    # The neck must not pull on the face, or a nod tears the cheek beside the mouth.
    face = ramp(P[:, 1], -.035, -.075) * ramp(P[:, 2], mz - .060, mz - .030); hd = [INDEX[k] for k in ("head", *FACE_BONES)]; others = np.setdiff1d(np.arange(W.shape[1]), hd); W[:, INDEX["head"]] += W[:, others].sum(1) * face; W[:, others] *= (1 - face)[:, None]; head = W[:, INDEX["head"]].copy()
    # Jaw: the artist's jaw set, softened along the cheeks and the throat; lips only meet at their corners, so they part cleanly.
    jaw = np.zeros(n); jaw[F[sets == 22].ravel()] = 1; bag = np.zeros(n, bool); bag[F[np.isin(sets, (8,))].ravel()] = 1; jaw[bag] = np.where(P[bag, 2] < mz - .001, 1, 0); hold = (1 - ramp(np.abs(P[:, 0]), .008, .023)) * ramp(P[:, 1], my + .016, my + .008) * (1 - ramp(np.abs(P[:, 2] - mz), .006, .013)); keep = jaw.copy(); jaw = diffuse(jaw, F, 110, .75, 1 - .995 * hold); jaw = jaw + (keep - jaw) * hold * .75; jaw *= ramp(P[:, 2], mz - .085, mz - .050)
    share = {"jaw": jaw}
    for s, m in (("l", 1), ("r", -1)):
        Q = P * A(m, 1, 1); d = Q - E; u = np.clip(d[:, 0] / .0165, -1, 1); arch = np.clip(1 - u * u, 0, 1) ** .8; front = (d[:, 1] < .004) & (np.abs(d[:, 0]) < .0165); up = d[:, 2] - (-.002)
        share[f"lid_{s}"] = np.where(front & (up > 0), arch * (1 - ramp(d[:, 2], .0085, .0155)), 0)
        g = lambda c, r: np.exp(-(((Q - A(*c)) / A(*r)) ** 2).sum(1))
        bj = J["brow_l"]; share[f"brow_{s}"] = np.clip(1.15 * np.maximum(g(bj + A(-.010, -.004, .003), (.011, .03, .011)), g(bj + A(.008, 0, .004), (.015, .03, .010))), 0, 1) * ramp(d[:, 2], .010, .018)
        share[f"mouth_{s}"] = np.clip(1.1 * g(J["mouth_l"] + A(.003, 0, 0), (.012, .02, .013)), 0, 1) * .85
    total = sum(share.values()); k = np.where(total > 1, 1 / np.maximum(total, 1), 1)
    for name, w in share.items(): w = w * k * (head + W[:, INDEX["neck"]] if name == "jaw" else head); W[:, INDEX[name]] = w
    face = W[:, [INDEX[k] for k in share]].sum(1); rest = W[:, [INDEX["head"], INDEX["neck"]]]; r = rest.sum(1); keep = np.clip(r - face, 0, 1) / np.maximum(r, 1e-9); W[:, INDEX["head"]] *= keep; W[:, INDEX["neck"]] *= keep; return W / W.sum(1, keepdims=True)


def tree(P):
    k = KDTree(len(P))
    for i, p in enumerate(P): k.insert(p, i)
    k.balance(); return k


def spread(P, W, Q, k=5, power=2):
    """Carry per-vertex values W from points P to points Q by inverse distance."""
    kd = tree(P); out = np.zeros((len(Q), W.shape[1]))
    for i, q in enumerate(Q):
        f = kd.find_n(q, k); w = np.array([1 / (d ** power + 1e-10) for _, _, d in f]); out[i] = (w[:, None] * W[[j for _, j, _ in f]]).sum(0) / w.sum()
    return out


def subdivided(V1, b, L):
    """Carry level-1 vertex values to level L (2 or 3) by averaging over the faces: exact at shared corners, linear between."""
    V, F = V1, b["F1"]
    for l in range(2, L + 1):
        G = b[f"F{l}"].reshape(len(F), 4, 4); n = len(b[f"P{l}"]); out = np.zeros((n, V.shape[1])); c = V[F]
        # Child quad k of a face holds: corner k, two edge middles and the face centre, in some order found by position.
        P0, P1 = b[f"P{l - 1}"], b[f"P{l}"]; cand = np.concatenate([P0[F], (P0[F] + P0[np.roll(F, -1, 1)]) / 2, P0[F].mean(1, keepdims=True)], 1); val = np.concatenate([c, (c + np.roll(c, -1, 1)) / 2, c.mean(1, keepdims=True)], 1)
        q = P1[G.reshape(len(F), 16)]; d = ((q[:, :, None] - cand[:, None]) ** 2).sum(-1); i = d.argmin(-1); out[G.reshape(-1)] = np.take_along_axis(val, i[..., None], 1).reshape(-1, V.shape[1]); V, F = out, b[f"F{l}"]
    return V


class Body:
    """A shaped person: base mesh levels 1 and 3 pushed through the sculpt and the proportions, with joints and weights."""

    def __init__(self, sex, sculpt=None, proportions=None, height=None, lift=0.0, thick=None):
        b = self.b = base(sex); self.sex = sex; self.sculpt = sculpt or Sculpt(sex); self.W1 = heat_weights(sex); J = base_joints(sex); self.J0 = J; self.lift = lift
        N1, N3 = vertex_normals(b["P1"], b["F1"]), vertex_normals(b["P3"], b["F3"]); P1, P3 = self.sculpt(b["P1"], N1), self.sculpt(b["P3"], N3); names = list(J); JP = np.array([J[k] for k in names])
        # Joints ride along with the flesh round them, without the skin creases.
        jn = np.zeros_like(JP); soft = [o for o in self.sculpt.ops if o[0] in ("push", "warp")]; s = Sculpt(sex); s.ops = soft; JP = s(JP, jn); W3 = None
        self.k = np.eye(4); P = {1: P1, 3: P3}
        if proportions or thick:
            Ws = diffuse(self.W1, b["F1"], 26, .7); Ws /= Ws.sum(1, keepdims=True); W3 = diffuse(subdivided(Ws, b, 3), b["F3"], 14, .7); W3 /= W3.sum(1, keepdims=True); G = self._stretch(dict(zip(names, JP)), proportions or {}, thick or {}); Wj = np.zeros((len(names), len(BONES)))
            for i, n in enumerate(names): Wj[i, INDEX[n if n in INDEX else n.replace("3_", "2_")]] = 1
            own = np.array([PARENT[n] if n in PARENT and PARENT[n] else n.replace("3_", "2_") if n not in PARENT else "root" for n in names]); Wj[:] = 0; Wj[np.arange(len(names)), [INDEX[o] for o in own]] = 1
            f = lambda P, W: np.einsum("nb,bij,nj->ni", W, G, np.c_[P, np.ones(len(P))])[:, :3]; P = {1: f(P1, Ws), 3: f(P3, W3)}; JP = f(JP, Wj)
        z0 = P[1][:, 2].min(); k = (height / (P[1][:, 2].max() - z0)) if height else 1; self.size = k; t = lambda q: (q - A(0, 0, z0)) * k + A(0, 0, lift); self.P1, self.P3 = t(P[1]), t(P[3]); self.J = dict(zip(names, t(JP))); self.J["root"] = A(0, 0, 0); self.N1, self.N3 = vertex_normals(self.P1, b["F1"]), vertex_normals(self.P3, b["F3"])

    def _stretch(self, J, prop, thick):
        """Global matrices that scale each bone's flesh. prop: {bone stem: length factor}, thick: {bone stem: girth factor}."""
        G = np.tile(np.eye(4), (len(BONES), 1, 1))
        for n in BONES[1:]:
            stem = n.split("_")[0]; g = G[INDEX[PARENT[n]]]; h = J[n]; tail = J.get(TAILS.get(n, ""), None); d = unit(tail - h) if tail is not None else A(0, 0, 1); L, T = prop.get(n, prop.get(stem, 1)), thick.get(n, thick.get(stem, 1)); T = np.ones(3) * np.array(T, float) if not isinstance(T, (int, float)) else np.ones(3) * T
            S = np.diag(T) @ (np.eye(3) - np.outer(d, d)) + L * np.outer(d, d); M = np.eye(4); M[:3, :3] = S; at = (g @ np.r_[h, 1])[:3]; M[:3, 3] = at - S @ h; G[INDEX[n]] = M
        return G


# ---- rasterising attributes into texture space ----
def splat(uv, V, res, chunk=400000):
    """Average per-corner values V (n, c, k) of polygons with corner uv (n, c, 2) into a res x res image. Returns image, cover."""
    if uv.shape[1] == 4: uv, V = np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]]), np.concatenate([V[:, [0, 1, 2]], V[:, [0, 2, 3]]])
    k = V.shape[2]; img = np.zeros((res * res, k)); cov = np.zeros(res * res); q = uv * res; side = np.max(np.linalg.norm(q - np.roll(q, 1, 1), axis=2), axis=1); n = np.clip(np.ceil(side * 1.6).astype(int) + 1, 2, 400); order = 2 ** np.ceil(np.log2(n)).astype(int)
    for m in np.unique(order):
        ids = np.nonzero(order == m)[0]; i, j = np.meshgrid(np.arange(m), np.arange(m), indexing="ij"); keep = i + j < m; a = (i[keep] + 1 / 3) / m; b = (j[keep] + 1 / 3) / m; bary = np.stack([1 - a - b, a, b], 1); step = max(1, chunk // len(bary))
        for s in range(0, len(ids), step):
            f = ids[s:s + step]; p = np.einsum("sc,fcx->fsx", bary, q[f]).reshape(-1, 2); val = np.einsum("sc,fck->fsk", bary, V[f]).reshape(-1, k); x = np.floor(p).astype(int); ok = ((x >= 0) & (x < res)).all(1); at = x[ok, 1] * res + x[ok, 0]; cov += np.bincount(at, minlength=res * res)
            for c in range(k): img[:, c] += np.bincount(at, val[ok, c], res * res)
    img /= np.maximum(cov, 1)[:, None]; return img.reshape(res, res, k), cov.reshape(res, res) > 0


def bleed(img, mask, steps=12):
    """Grow filled texels outward so filtering never picks up empty space."""
    img = img.copy(); mask = mask.copy()
    for _ in range(steps):
        s = np.zeros_like(img); c = np.zeros(mask.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)): m = np.roll(mask, (dy, dx), (0, 1)); s += np.roll(img, (dy, dx), (0, 1)) * m[..., None]; c += m
        new = ~mask & (c > 0); img[new] = s[new] / c[new][:, None]; mask |= new
    img[~mask] = img[mask].mean(0) if mask.any() else 0; return img


def blur(img, r):
    k = np.exp(-(np.arange(-3 * math.ceil(r), 3 * math.ceil(r) + 1) / r) ** 2 / 2); k /= k.sum(); out = img
    for ax in (0, 1): out = sum(w * np.roll(out, i - len(k) // 2, ax) for i, w in enumerate(k))
    return out


def image(name, rgb, data=False, quality=92):
    """Save an (h, w, 3) array in 0..1 (display values) as a JPEG texture and return the Blender image."""
    h, w = rgb.shape[:2]; im = bpy.data.images.new(name, w, h); im.colorspace_settings.name = "Non-Color" if data else "sRGB"; px = np.ones((h, w, 4), np.float32); px[..., :3] = np.clip(rgb, 0, 1); im.pixels.foreach_set(px.ravel()); d = os.path.join(hc.ROOT, "assets", "textures", "people"); os.makedirs(d, exist_ok=True); path = os.path.join(d, name + ".jpg"); im.filepath_raw = path; im.file_format = "JPEG"; bpy.context.scene.render.image_settings.quality = quality; im.save(quality=quality) if "quality" in im.bl_rna.functions["save"].parameters else im.save(); bpy.data.images.remove(im); im = bpy.data.images.load(path); im.name = name; im.colorspace_settings.name = "Non-Color" if data else "sRGB"; return im


def tex_material(name, color, normal=None, orm=None, rough=None, strength=1.0):
    """A glTF-ready material with embedded maps. orm: occlusion, roughness, metal in r, g, b."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; N, L = t.nodes, t.links; b = N["Principled BSDF"]; i = N.new("ShaderNodeTexImage"); i.image = color; L.new(i.outputs[0], b.inputs["Base Color"])
    if normal: n = N.new("ShaderNodeTexImage"); n.image = normal; q = N.new("ShaderNodeNormalMap"); q.inputs[0].default_value = strength; L.new(n.outputs[0], q.inputs[1]); L.new(q.outputs[0], b.inputs["Normal"])
    if orm: o = N.new("ShaderNodeTexImage"); o.image = orm; s = N.new("ShaderNodeSeparateColor"); L.new(o.outputs[0], s.inputs[0]); L.new(s.outputs[1], b.inputs["Roughness"]); L.new(s.outputs[2], b.inputs["Metallic"])
    elif rough is not None: b.inputs["Roughness"].default_value = rough
    return m


# ---- assembling ----
class Part:
    """Geometry waiting to be joined: points, polygons (rows of 3 or 4), per-corner uv, material, weights over BONES."""

    def __init__(self, P, F, mat, W=None, uv=None, smooth=True, ao=True, N=None): self.P, self.F, self.mat, self.W, self.uv, self.smooth, self.ao, self.N = np.asarray(P, float), np.asarray(F, np.int64), mat, W, uv, smooth, ao, N

    def rigid(self, bone): self.W = np.zeros((len(self.P), len(BONES))); self.W[:, INDEX[bone]] = 1; return self

    def tris(self): return len(self.F) * (self.F.shape[1] - 2)


def from_object(o, sharp=38, remove=True):
    """Parts (one per material) out of a Blender object made with hc."""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(sharp)]); bmesh.ops.triangulate(bm, faces=bm.faces[:]); P = np.array([v.co[:] for v in bm.verts]); F = np.array([[v.index for v in f.verts] for f in bm.faces]); m = np.array([f.material_index for f in bm.faces]); bm.free(); out = []
    for i, mat in enumerate(o.data.materials):
        f = F[m == i]
        if len(f): used, inv = np.unique(f, return_inverse=True); out.append(Part(P[used], inv.reshape(f.shape), mat.name))
    if remove: bpy.data.objects.remove(o)
    return out


def box_uv(P, F):
    n = np.abs(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])); ax = n.argmax(1); pick = np.array([[1, 2], [0, 2], [0, 1]])[ax]; C = P[F]; return np.take_along_axis(C, np.repeat(pick[:, None], F.shape[1], 1), 2)


def occlusion(parts, reach=.10, rays=14):
    """Ambient occlusion per vertex against every part in the rest pose, short reach so hanging arms do not shade the ribs."""
    P = np.concatenate([p.P for p in parts]); off = np.r_[0, np.cumsum([len(p.P) for p in parts])]; F = [f for p, o in zip(parts, off) for f in (p.F + o).tolist()]; bvh = BVHTree.FromPolygons(P.tolist(), F); D = []
    for i in range(rays): z = (i + .5) / rays; t = i * 2.399963; s = math.sqrt(1 - z); D.append((s * math.cos(t), s * math.sin(t), math.sqrt(z)))
    D = np.array(D); out = []
    for p in parts:
        N = vertex_normals(p.P, p.F); a = np.ones(len(p.P))
        if p.ao:
            t = unit(np.cross(N, np.where(np.abs(N[:, :1]) < .9, A(1, 0, 0), A(0, 1, 0)))); b = np.cross(N, t)
            for i in range(len(p.P)):
                o = Vector(p.P[i] + N[i] * .0012); hit = 0
                for d in D @ np.stack([t[i], b[i], N[i]]):
                    h = bvh.ray_cast(o, Vector(d), reach)
                    if h[0]: hit += 1 - h[3] / reach
                a[i] = 1 - hit / rays
        out.append(a)
    return out


def limit4(W):
    o = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, o, 1); w[w < .004] = 0; return o, w / w.sum(1, keepdims=True)


def rig_object(name, J, bones=None, extra=()):
    """The shared skeleton as an armature with axis-aligned bones. extra: (name, position, parent)."""
    ar = bpy.data.armatures.new(name + "_rig"); ao = bpy.data.objects.new(name, ar); bpy.context.scene.collection.objects.link(ao); bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode="EDIT")
    for n, h, par in [(b, J[b], PARENT[b]) for b in (bones or BONES)] + list(extra):
        e = ar.edit_bones.new(n); e.head = h; e.tail = np.array(h) + A(0, .03, 0); e.roll = 0; e.use_connect = False
        if par and par in ar.edit_bones: e.parent = ar.edit_bones[par]
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in ao.pose.bones: b.rotation_mode = "QUATERNION"
    return ao


def assemble(name, parts, J, bones=None, extra=(), grime=None, ao_reach=.10):
    """Join parts into one skinned mesh under the skeleton. Returns the armature object (the model's root)."""
    names = list(bones or BONES) + [e[0] for e in extra]; rig = rig_object(name, J, bones, extra); occ = occlusion(parts, ao_reach); P = np.concatenate([p.P for p in parts]); off = np.r_[0, np.cumsum([len(p.P) for p in parts])]; faces = [tuple(f) for p, o in zip(parts, off) for f in (p.F + o).tolist()]
    me = bpy.data.meshes.new(name + "_mesh"); me.from_pydata(P.tolist(), [], faces); mats = []; mi = []; uv = []
    for p in parts:
        if p.mat not in mats: mats.append(p.mat); me.materials.append(bpy.data.materials.get(p.mat) or hc.material(p.mat))
        mi += [mats.index(p.mat)] * len(p.F); uv.append((p.uv if p.uv is not None else box_uv(p.P, p.F)).reshape(-1, 2))
    me.polygons.foreach_set("material_index", mi); lay = me.uv_layers.new(name="UVMap"); lay.data.foreach_set("uv", np.concatenate(uv).astype(np.float32).ravel()); me.shade_smooth(); hard = [p for p in parts if not p.smooth]
    at = me.color_attributes.new("masks", "FLOAT_COLOR", "POINT"); a = np.concatenate(occ); g = np.concatenate([np.zeros(len(p.P)) if p.mat.startswith(("tex_", "eye", "hair", "teeth")) else np.clip((1 - o) * .7, 0, 1) for p, o in zip(parts, occ)]); g = g if grime is None else np.clip(g + grime(P) * (g > 0), 0, 1); at.data.foreach_set("color", np.stack([np.clip(a, 0, 1), np.zeros(len(P)), g, np.ones(len(P))], 1).astype(np.float32).ravel()); me.color_attributes.active_color = at
    if False:
        me.set_sharp_from_angle(angle=math.radians(38)); sh = np.zeros(len(me.edges), bool); me.attributes["sharp_edge"].data.foreach_get("value", sh); ev = np.zeros(len(me.edges) * 2, int); me.edges.foreach_get("vertices", ev); flag = np.concatenate([np.full(len(p.P), not p.smooth) for p in parts]); me.attributes["sharp_edge"].data.foreach_set("value", sh & flag[ev.reshape(-1, 2)[:, 0]])
    o = bpy.data.objects.new(name + "_body", me); bpy.context.scene.collection.objects.link(o); o["keep_uv"] = 1; groups = [o.vertex_groups.new(name=n) for n in names]; k = 0; look = {b: i for i, b in enumerate(names)}
    remap = np.array([look.get(b, 0) for b in BONES] + list(range(len(names) - len(extra), len(names))))
    for p in parts:
        idx, w = limit4(p.W)
        for col in range(4):
            for bi in np.unique(idx[:, col]):
                sel = np.nonzero((idx[:, col] == bi) & (w[:, col] > 0))[0]; q = np.round(w[sel, col], 3)
                for val in np.unique(q): groups[remap[bi]].add((sel[q == val] + k).tolist(), float(val), "ADD")
        k += len(p.P)
    me.normals_split_custom_set_from_vertices(np.concatenate([p.N if p.N is not None else vertex_normals(p.P, p.F) for p in parts]).tolist()); m = o.modifiers.new("rig", "ARMATURE"); m.object = rig; o.parent = rig; print(f"{name}: {sum(p.tris() for p in parts)} triangles", {m: sum(p.tris() for p in parts if p.mat == m) for m in mats}, flush=True); return rig


# ---- skin ----
HEAD_SETS, MOUTH_SETS = (2, 3, 4, 5, 17, 22), (7, 8)
LAND = {"female": dict(nose=(0, -.1675, 1.503), wing=(.0165, -.143, 1.498), chin=(0, -.146, 1.440), cheek=(.044, -.110, 1.505), top=((0, .4768), (.006, .4783), (.014, .4742), (.020, .4702), (.0258, .4657)), low=((0, .4570), (.009, .4578), (.016, .4602), (.021, .4625), (.0258, .4650)), line=1.4672, z=1.0, brow=((.0125, 1.5520), (.021, 1.5558), (.032, 1.5588), (.043, 1.5578), (.052, 1.5525))),
        "male": dict(nose=(0, -.1690, 1.5365), wing=(.0185, -.143, 1.531), chin=(0, -.142, 1.468), cheek=(.045, -.110, 1.543), top=((0, .5105), (.006, .5118), (.014, .5078), (.021, .5040), (.0290, .4995)), low=((0, .4898), (.009, .4908), (.017, .4935), (.023, .4962), (.0290, .4988)), line=1.5005, z=1.0, brow=((.0115, 1.5930), (.021, 1.5975), (.033, 1.6010), (.045, 1.5990), (.054, 1.5920)))}


def head_uv(uv, sets):
    """Both halves of the base body's head in one square, the face given more room than the scalp, none mirrored."""
    t = np.floor(uv.mean(1)).astype(int); q = uv - t[:, None]; inner = t[:, 0] == 1; q = np.where(inner[:, None, None], (q - A(.083, .239)) * .34 + A(.800, .055), q)
    # Denser toward the front of the face.
    u = q[..., 0]; d = lambda x: .55 * x + .45 * (np.log1p(np.exp((x - .46) * 22)) / 22) / .54; u = d(u) / d(1.0); left = (t[:, 1] >= 2)[:, None]
    return np.stack([np.where(left, 1 - u / 2 * .994 - .003, u / 2 * .994 + .003), q[..., 1] * .994 + .003], -1)


def hand_uv(uv, sets):
    """Hands across the top two thirds, forearms (and upper arms) below."""
    t = np.floor(uv.mean(1)).astype(int); q = uv - t[:, None]; arm = (t[:, 0] == 3)[:, None]; left = (t[:, 1] >= 2)[:, None]; u = np.where(left, 1 - q[..., 0], q[..., 0]) * .496 + .002 + .5 * left; return np.stack([u, np.where(arm, q[..., 1] * .33 + .002, q[..., 1] * .66 + .336)], -1)


def region(b, L, kind):
    s = b[f"set{L}"]; t = np.floor(b[f"uv{L}"].reshape(-1, 4, 2).mean(1)).astype(int)
    if kind == "head": return (t[:, 0] <= 1) & np.isin(t[:, 1], (0, 2))
    if kind == "hands": return np.isin(t[:, 0], (2, 3)) & np.isin(t[:, 1], (0, 2))
    return np.ones(len(s), bool)


def scatter(P, tri_area_points, seed=0): return None


class Skin:
    """Bakes a person's skin maps: colour, tangent normal and occlusion/roughness, from the detailed mesh plus painted detail."""

    def __init__(self, body, name, res=2048): self.body, self.name, self.res = body, name, res // 2 if "draft" in hc.ARGS else res

    def bake(self, kind, paint, low):
        """Bake unless the same mesh, code and settings were baked before (tmp/people/*.key)."""
        cells = [f"{k}={v}" for k, v in sorted(inspect.getclosurevars(paint).nonlocals.items()) if not callable(v) and not isinstance(v, Sculpt)]; h = hashlib.md5()
        for a in (self.body.P3, low[0], low[1], low[3]): h.update(np.ascontiguousarray(np.round(a, 6)).tobytes())
        for v in inspect.getclosurevars(paint).nonlocals.values(): h.update(repr([[np.round(x, 6).tolist() if isinstance(x, np.ndarray) else x for x in o] for o in v.ops]).encode() if isinstance(v, Sculpt) else b"")
        for f in (paint, Ctx, Skin._bake, pores, brow_mask, beard_area, self_nail, *[v for v in inspect.getclosurevars(paint).nonlocals.values() if inspect.isfunction(v)]): h.update(inspect.getsource(f).encode())
        h.update((str(self.res) + repr(cells)).encode()); key = os.path.join(CACHE, self.name + ".key"); d = os.path.join(hc.ROOT, "assets", "textures", "people"); q = self.name; files = [os.path.join(d, q + e + ".jpg") for e in ("_color", "_normal", "_orm")]
        if os.path.exists(key) and open(key).read() == h.hexdigest() and all(map(os.path.exists, files)): ims = [bpy.data.images.load(f) for f in files]; ims[1].colorspace_settings.name = ims[2].colorspace_settings.name = "Non-Color"; return tex_material(q, *ims)
        t = time.time(); m = self._bake(kind, paint, low); open(key, "w").write(h.hexdigest()); print(f"baked {q} in {time.time() - t:.0f} s", flush=True); return m

    def _bake(self, kind, paint, low):
        """paint(ctx) -> (sRGB colour (n, 3), roughness (n,), height in metres (n,)) at texels. low: (P, F, N) the game mesh's faces of this region with their uv."""
        b, B, res = self.body.b, self.body, self.res; to = head_uv if kind == "head" else hand_uv; m = region(b, 3, kind); F = b["F3"][m]; uv = to(b["uv3"][m] if b["uv3"].ndim == 3 else b["uv3"].reshape(-1, 4, 2)[m], b["set3"][m])
        # Cavity from the sculpt: how far each vertex sits below the average of its surroundings.
        P3, N3 = B.P3, B.N3; cav = ((diffuse(P3, b["F3"], 10, .7) - P3) * N3).sum(1); wide = ((diffuse(P3, b["F3"], 60, .8) - P3) * N3).sum(1); V = np.concatenate([b["P3"], P3, N3, cav[:, None], wide[:, None]], 1); inner = (np.floor(b["uv3"].reshape(-1, 4, 2)[m].mean(1)[:, 0]) == 1).astype(float); img, mask = splat(uv, np.concatenate([V[F], np.repeat(inner[:, None, None], 4, 1)], 2), res); ctx = Ctx(img[mask], b, B, kind); color, rough, h = paint(ctx)
        H = np.zeros((res, res)); H[mask] = h; full = bleed(np.dstack([img[..., 3:9], H]), mask, 6); P, N, H = full[..., :3], unit(full[..., 3:6]), full[..., 6]
        du = lambda x: (np.roll(x, -1, 1) - np.roll(x, 1, 1)) / 2; dv = lambda x: (np.roll(x, -1, 0) - np.roll(x, 1, 0)) / 2; Pu, Pv, hu, hv = du(P), dv(P), du(H), dv(H); inner = mask.copy()
        for ax in (0, 1):
            for s in (1, -1): inner &= np.roll(mask, s, ax)
        det = (N * np.cross(Pu, Pv)).sum(-1); g = (hu[..., None] * np.cross(Pv, N) + hv[..., None] * np.cross(N, Pu)) / np.where(np.abs(det) < 1e-14, 1e-14, det)[..., None]; g[~inner] = 0; k = np.linalg.norm(g, axis=-1, keepdims=True); g = g / np.maximum(k / 1.2, 1); n = unit(N - g)
        lp, lf, ln, luv = low; T = tangents(lp, lf, luv, ln); fr, fm = splat(luv, np.concatenate([ln[lf], T[:, :, :3], T[:, :, 3:]], -1), res); fr = bleed(fr, fm, 6); ns = np.zeros((res, res, 3)); nl, tl, sg = unit(fr[..., :3]), unit(fr[..., 3:6]), np.sign(fr[..., 6:]); bt = sg * np.cross(nl, tl); ns = unit(np.stack([(n * tl).sum(-1), (n * bt).sum(-1), np.maximum((n * nl).sum(-1), .15)], -1))
        C = np.zeros((res, res, 3)); C[mask] = color; R = np.zeros((res, res, 1)); R[mask, 0] = rough; AO = np.ones((res, res, 1)); AO[mask, 0] = np.clip(1 - np.maximum(ctx.cav, 0) / .0009, .35, 1)
        orm = np.dstack([bleed(AO, mask), np.clip(bleed(R, mask), .05, 1), np.zeros((res, res, 1))]); q = self.name; return tex_material(q, image(q + "_color", bleed(C, mask)), image(q + "_normal", bleed(ns, mask & fm) * .5 + .5, True, 95), image(q + "_orm", orm, True))


def tangents(P, F, uv, N):
    """Per-corner tangents with handedness, averaged over vertices that share a uv (as MikkTSpace does in effect)."""
    if F.shape[1] == 4: d1, d2, u1, u2 = P[F[:, 2]] - P[F[:, 0]], P[F[:, 3]] - P[F[:, 1]], uv[:, 2] - uv[:, 0], uv[:, 3] - uv[:, 1]
    else: d1, d2, u1, u2 = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]], uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    det = u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0]; t = unit((d1 * u2[:, 1:2] - d2 * u1[:, 1:2]) * np.sign(det)[:, None]); k = F.shape[1]; key = np.concatenate([F.reshape(-1, 1), np.round(uv.reshape(-1, 2) * 1e5).astype(int)], 1); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); S = np.zeros((inv.max() + 1, 3)); np.add.at(S, inv, np.repeat(t, k, 0)); T = S[inv].reshape(len(F), k, 3); n = N[F]; T = unit(T - n * (T * n).sum(-1, keepdims=True)); return np.concatenate([T, np.repeat(np.sign(det), k).reshape(len(F), k, 1)], -1)


class Ctx:
    """What a painter knows about each texel: P (base position), S (shaped position), N, cavity, and landmark helpers."""

    def __init__(self, a, b, body, kind): self.P, self.S, self.N, self.cav, self.wide, self.inner = a[:, :3], a[:, 3:6], unit(a[:, 6:9]), a[:, 9], a[:, 10], a[:, 11]; self.body, self.J, self.L, self.kind = body, body.J0, LAND[body.sex], kind; self.X = self.P * A(1, 1, 1); self.X[:, 0] = np.abs(self.X[:, 0])

    def near(self, at, r): return np.exp(-(((self.X - A(*at)) / r) ** 2).sum(1))

    def spots(self, count, box, seed, rmin, rmax, weight=None):
        """Random round spots on the skin inside box: returns 0..1 darkness."""
        r = np.random.RandomState(seed); lo, hi = np.array(box, float); inside = np.nonzero(((self.P > lo) & (self.P < hi)).all(1))[0]
        if not len(inside): return np.zeros(len(self.P))
        pick = inside[r.randint(0, len(inside), count * 3)]
        if weight is not None: pick = pick[r.rand(len(pick)) < weight[pick]]
        pick = pick[:count]; C = self.P[pick]; rad = rmin + (rmax - rmin) * r.rand(len(C)) ** 3; out = np.zeros(len(self.P)); kd = KDTree(max(len(C), 1))
        for i, c in enumerate(C): kd.insert(c, i)
        kd.balance(); order = np.argsort(self.P[inside, 2]); z = self.P[inside, 2][order]
        for c, q in zip(C, rad):
            a, e = np.searchsorted(z, (c[2] - q * 2, c[2] + q * 2)); k = inside[order[a:e]]; d = np.linalg.norm(self.P[k] - c, axis=1); out[k] = np.maximum(out[k], (1 - ramp(d, q * .55, q * 1.25)) * (.55 + .45 * r.rand()))
        return out

    def lips(self, grow=0.0):
        """1 inside the red of the lips, soft at the border."""
        L = self.L; x, z = self.X[:, 0], self.P[:, 2]; t, l = np.array(L["top"]), np.array(L["low"]); top = np.interp(x, t[:, 0], t[:, 1] + 1.0) + grow; low = np.interp(x, l[:, 0], l[:, 1] + 1.0) - grow; front = self.P[:, 1] < self.J["mouth_l"][1] + .012; return ramp(top - z, -.0010, .0014) * ramp(z - low, -.0012, .0018) * (x < t[-1, 0]) * front


def pores(P, seed, spacing, size, res_points=None):
    """Cellular pits: 1 at the middle of a pore. Jittered grid in 3D, so it needs no surface parameterisation."""
    q = P / spacing; i = np.floor(q).astype(np.int64); best = np.full(len(P), 9.0)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                n = i + (a, b, c); h = np.stack([_hash(n[:, 0], n[:, 1], n[:, 2], seed + k) for k in range(3)], 1); best = np.minimum(best, ((q - n - h) ** 2).sum(1))
    return np.exp(-best * (spacing / size) ** 2)


def face_painter(tone, age=.5, red=1.0, freckle=.6, lip=(.50, .27, .23), lipmix=.75, stubble=0.0, stubble_color=(.20, .19, .18), under_eye=.6, seed=1, wrinkles=None, brow=None, scalp=None, beard=None, sweat=.5, hairline=None):
    """The standard face. tone: sRGB skin colour. wrinkles: Sculpt whose creases become fine lines. scalp: (sRGB, mask function)."""
    tone = A(*tone)
    def paint(c):
        P, X, J, L = c.P, c.X, c.J, c.L; n = len(P); E, M = J["eye_l"], J["mouth_l"]; col = np.tile(tone, (n, 1)); luma = tone.mean(); dark = 1 - luma
        big, mid, fine = fbm(P, 35, 3, seed), fbm(P, 130, 3, seed + 3), fbm(P, 700, 2, seed + 7); col *= (1 + .055 * big + .06 * mid + .035 * fine)[:, None]
        flush = np.clip(.75 * c.near(L["cheek"], (.022, .05, .017)) + 1.0 * c.near(L["nose"], (.013, .022, .012)) + .5 * c.near(L["wing"], (.008, .015, .008)) + .45 * c.near(L["chin"], (.014, .02, .010)) + .5 * ramp(X[:, 0], .066, .080), 0, 1) * red; col = col * (1 - flush[:, None] * (1 - A(1.04, .80, .74)) * .8)
        yellow = np.clip(c.near((0, L["nose"][1] + .03, E[2] + .055), (.04, .05, .025)), 0, 1); col *= 1 + yellow[:, None] * A(.05, .03, -.05)
        shade = np.clip(c.near((E[0] - .006, E[1], E[2] - .0135), (.014, .03, .0065)) + .5 * c.near((E[0] - .013, E[1], E[2] - .002), (.006, .02, .009)), 0, 1) * under_eye; col *= 1 - shade[:, None] * A(.30, .36, .30)
        lid = np.exp(-(((X - E) / A(.018, .03, .0095)) ** 2).sum(1)); col *= 1 - lid[:, None] * A(.14, .22, .22) * (.5 + .5 * under_eye); rim = c.near((M[0] * .3, M[1], M[2] - .010), (.020, .03, .006)); col *= 1 - rim[:, None] * .10
        # Sun damage, freckles and a few moles.
        blot = ramp(fbm(P, 75, 4, seed + 11), -.05, .75); face = ramp(P[:, 1], -.05, -.10) * ramp(P[:, 2], L["chin"][2] - .02, L["chin"][2] + .01); col *= 1 - (blot * face * .11 * (.4 + age))[:, None] * A(.8, 1, 1.1); z0, z1 = L["chin"][2] - .02, E[2] + .08
        w = np.clip(.18 + .9 * c.near((L["cheek"][0] * .75, L["cheek"][1], L["cheek"][2] + .008), (.030, .06, .022)) + .4 * c.near(L["nose"], (.015, .03, .02)), 0, 1); f = c.spots(int(620 * freckle), ((-.075, -.18, z0), (.075, -.04, z1)), seed, .00025, .00085, w); col *= 1 - f[:, None] * A(.20, .27, .30) * .85; m = c.spots(int(9 * freckle + 2), ((-.07, -.18, z0), (.07, -.05, z1)), seed + 5, .0007, .0014); col = col * (1 - m[:, None] * .5)
        h = -c.lips(0) * 0; h = h + fine * .00001 - .000120 * pores(P, seed, .00130, .00038) * face * (1 - .75 * lid) - .000080 * pores(P, seed + 9, .0021, .00062) * np.clip(flush + .3, 0, 1) * face; h += .000040 * fbm(P, 1100, 2, seed + 21) * face + .000060 * fbm(P, 330, 2, seed + 22) * face
        lines = wrinkles.height(P) if wrinkles else np.zeros(n); h = h + lines; col *= 1 - np.clip(-lines / .00040, 0, 1)[:, None] * A(.08, .12, .13)
        col *= 1 - np.clip(c.cav / .0006, 0, 1)[:, None] * A(.38, .48, .50)
        ls = c.lips(); inside = c.inner * ramp(P[:, 1], M[1] - .010, M[1] + .004); grain = vnoise(P * A(1, .25, .25), 1500, seed + 31) * .6 + vnoise(P * A(1, .2, .2), 800, seed + 33) * .7; lc = A(*lip) * (1 + .10 * grain + .10 * mid)[:, None] * (1 - .20 * ramp(P[:, 2], M[2], M[2] + .003))[:, None]; col = col + (lc - col) * (ls * lipmix)[:, None]; h += ls * (.000055 * grain); col = col + (A(.26, .10, .09) - col) * inside[:, None]
        rough = .52 - .10 * c.near((0, L["nose"][1], E[2] + .045), (.04, .06, .03)) - .13 * c.near(L["nose"], (.012, .03, .016)) - .08 * c.near(L["cheek"], (.02, .04, .012)) - .06 * lid + .05 * mid + .05 * fine; rough = rough - sweat * .10 * ramp(big + mid, 0, 1); rough = rough + (.40 + .08 * grain - rough) * ls; rough += .10 * pores(P, seed, .00125, .00036); rough = np.where(inside > .5, .3, rough)
        if stubble:
            area = beard(c) if beard else beard_area(c); d = pores(P, seed + 40, .00095, .00021) + .8 * pores(P, seed + 41, .0012, .00023); k = area * np.clip(.85 + .5 * mid, 0, 1); col = col + (A(*stubble_color) - col) * np.clip(k * (.13 + .75 * d) * stubble, 0, 1)[:, None]; h += k * d * .00006 * stubble
        if brow is not None: k = brow_mask(c) * brow[1]; col = col + (A(*brow[0]) - col) * k[:, None]
        if scalp is not None: k = scalp[1](c); s = np.clip(k * (.86 + .25 * fine), 0, 1); col = col + (A(*scalp[0]) - col) * s[:, None]; rough = rough + (.75 - rough) * s
        # Wet pink edge of the lids.
        r = np.linalg.norm(X - E, axis=1); edge = ramp(r, .0150, .0128) * (X[:, 1] < E[1] - .004); col = col + (A(.46, .25, .21) * (.6 + tone.mean()) - col) * (edge * .55)[:, None]; rough = rough + (.22 - rough) * edge * .7
        return np.clip(col, .01, 1), np.clip(rough, .16, .9), h
    return paint


def beard_area(c):
    L, M, X, P = c.L, c.J["mouth_l"], c.X, c.P; z = P[:, 2]; low = ramp(z, M[2] - .085, M[2] - .055); cheek = 1 - ramp(z - (M[2] + .004 + np.clip(X[:, 0] - .030, 0, 1) * 1.1), -.004, .010); lip = ramp(X[:, 0], .030, .020) * ramp(z, M[2] + .034, M[2] + .024); return np.clip(np.maximum(cheek, lip) * low, 0, 1) * (1 - c.lips(.0008)) * ramp(P[:, 1], -.030, -.060) * (X[:, 0] < .068)


def brow_mask(c):
    b = np.array(c.L["brow"]); x = c.X[:, 0]; z = np.interp(x, b[:, 0], b[:, 1]); w = np.interp(x, b[:, 0], (.0030, .0038, .0034, .0024, .0012)); d = np.abs(c.P[:, 2] - z) / w; return (1 - ramp(d, .35, 1.1)) * ramp(x, b[0, 0] - .002, b[0, 0] + .004) * (1 - ramp(x, b[-1, 0] - .003, b[-1, 0] + .001)) * (c.P[:, 1] < -.08) * np.clip(.8 + .6 * vnoise(c.P * A(1, .2, .5), 1300, 77), 0, 1)


def hand_painter(tone, age=.5, red=1.0, freckle=.5, seed=1, nail=(.66, .46, .38), sweat=.3, hair=0.0):
    """Hands and forearms: redder knuckles and fingertips, paler palms, veins, knuckle creases and nails."""
    tone = A(*tone)
    def paint(c):
        P, J = c.P, c.J; n = len(P); X = c.X.copy(); big, mid, fine = fbm(P, 30, 3, seed), fbm(P, 130, 3, seed + 3), fbm(P, 800, 2, seed + 7); col = tone * (1 + .06 * big + .07 * mid + .04 * fine)[:, None]; H = J["hand_l"]; fwd = unit(J["middle1_l"] - H); wide = unit(J["index0_l"] - J["pinky0_l"]); back = unit(np.cross(wide, fwd)); back = back * np.sign(back[0]); Q = X - H; along = Q @ fwd; N = c.N.copy(); N[:, 0] *= np.sign(P[:, 0]); d = N @ back
        hand = ramp(along, -.02, .02); palm = ramp(-d, .05, .55) * hand; pale = tone + (A(.72, .50, .40) - tone) * .55; col = col + (pale * (1 + .06 * mid)[:, None] - col) * palm[:, None]; h = .000014 * fbm(P, 1400, 2, seed + 21) - .000022 * pores(P, seed, .0013, .0004); rough = .56 + .06 * mid - .06 * palm
        for f in FINGERS:
            j = [J[f"{f}{i}_l"] for i in range(4)]
            for i in (1, 2) if f == "thumb" else (0, 1, 2):
                ax = unit(j[min(i + 1, 3)] - j[max(i - 1, 0)]); q = X - j[i]; t = q @ ax; r = np.linalg.norm(q - t[:, None] * ax, axis=1); k = np.exp(-(t / .008) ** 2) * ramp(r, .020, .012) * ramp(d, -.1, .4); col *= 1 - k[:, None] * A(.05, .20, .22) * red * .8
                if i or f == "thumb": g = np.exp(-(t / .0052) ** 2) * (r < .014) * (d > .1); h += -.00010 * g * np.clip(np.cos(t / .0021 * math.pi) * .8 + .5 * vnoise(P, 900, seed + i), 0, 1) * (.5 + age)
            ax = unit(j[3] - j[2]); q = X - j[2]; t = q @ ax; L = np.linalg.norm(j[3] - j[2]); tip = ramp(t, L * .35, L) * (np.linalg.norm(q - t[:, None] * ax, axis=1) < .013) * (t < L * 1.6); col *= 1 - tip[:, None] * A(-.03, .13, .14) * red; nl = self_nail(c, X, N, j, f, back); col = col + (A(*nail) * (1 + .05 * fine)[:, None] - col) * nl[0][:, None] * .85; col = col + (A(.80, .70, .60) - col) * (nl[1] * .6)[:, None]; rough = rough + (.32 - rough) * nl[0]; h = h * (1 - nl[0]); col *= 1 - nl[2][:, None] * A(.25, .33, .35)
        vein = ramp(1 - np.abs(vnoise(P * A(1, 1, .45), 75, seed + 50)) * 5, .2, 1) * ramp(d, .2, .8) * ramp(along, -.06, .0) * (1 - ramp(along, .06, .085)); h += vein * .00035 * age; col *= 1 - vein[:, None] * A(.10, .05, .02) * age
        f = c.spots(int(700 * freckle), ((-.45, -.2, .6), (.45, .2, 1.3)), seed + 2, .0004, .0016, ramp(d, -.2, .4) * .9 + .1); col *= 1 - f[:, None] * A(.26, .34, .38); col *= 1 - np.clip(c.cav / .0006, 0, 1)[:, None] * A(.30, .40, .42)
        # The skin above the elbow is hidden by sleeves.
        return np.clip(col, .01, 1), np.clip(rough - sweat * .06, .16, .9), h
    return paint


def self_nail(c, X, N, j, f, back):
    """(nail, free edge, cuticle) masks of a digit, from the direction its nail faces on the base mesh."""
    ax = unit(j[3] - j[2]); up = unit(back + A(0, -1, 0) * .1) if f != "thumb" else unit(A(.45, -.25, .75)); up = unit(up - ax * (up @ ax)); s = np.cross(ax, up); L = np.linalg.norm(j[3] - j[2]); q = X - j[2]; t, w = (q @ ax) / L, q @ s; half = {"thumb": .0068, "pinky": .0040}.get(f, .0050); facing = ramp(N @ up, .35, .7); a, e = (t - .80) / .26, w / half; r = np.sqrt(np.abs(a) ** 2.6 + np.abs(e) ** 2.6); near = (np.linalg.norm(q - (q @ ax)[:, None] * ax, axis=1) < .014) * facing; return (1 - ramp(r, .88, 1.0)) * near, (1 - ramp(r, .9, 1.0)) * ramp(a, .72, .86) * near, np.exp(-((r - 1.06) / .09) ** 2) * near


def low_region(body, kind, keep=None, coarse=None):
    """The game mesh of a skin region: (P, F, N, uv, W). keep(face centres in base coordinates) drops hidden skin; faces where
    coarse(centres) holds use the base body's level 0 instead of level 1, with the border pulled straight so no crack opens."""
    b = body.b; m = region(b, 1, kind); C = b["P1"][b["F1"]].mean(1); m = m & keep(C) if keep is not None else m; F = b["F1"]; uv = (head_uv if kind == "head" else hand_uv)(b["uv1"].reshape(-1, 4, 2), b["set1"]); P = body.P1.copy(); N = body.N1; fine = m.copy(); big, buv = [], []; n0 = 10582
    if coarse is not None:
        L = (F < n0).argmax(1); own = F[np.arange(len(F)), L]; c = coarse(C); i = 0; n = len(F); starts = []
        # Children of one original quad are four in a row and share their centre vertex.
        while i < n:
            four = i + 4 <= n and len(np.intersect1d(np.intersect1d(F[i], F[i + 1]), np.intersect1d(F[i + 2], F[i + 3]))) == 1; starts.append((i, four)); i += 4 if four else 3
        for i, four in starts:
            if four and m[i:i + 4].all() and c[i:i + 4].all():
                fine[i:i + 4] = False; q = own[i:i + 4]; big.append(q); buv.append(uv[np.arange(i, i + 4), L[i:i + 4]])
                for k in range(4):
                    mid = [v for v in np.intersect1d(F[i + k], F[i + (k + 1) % 4]) if v >= n0]; mid = [v for v in mid if v not in F[i + (k + 2) % 4]]
                    for v in mid: P[v] = (body.P1[q[k]] + body.P1[q[(k + 1) % 4]]) / 2
    G = np.concatenate([F[fine], np.array(big).reshape(-1, 4).astype(int)]); guv = np.concatenate([uv[fine], np.array(buv).reshape(-1, 4, 2)]); used, inv = np.unique(G, return_inverse=True); return P[used], inv.reshape(G.shape), N[used], guv, body.W1[used]


# ---- clothes ----
def shell(body, keep, offset, settle=8, gap=.003, hull=0):
    """A garment's first shape: body faces where keep(centres in base coordinates, part labels), lifted off the skin and smoothed so it
    bridges hollows instead of clinging. offset: metres or fn(base points). Returns (P, F, base points, N)."""
    b = body.b; F = b["F1"][keep(b["P1"][b["F1"]].mean(1), b["set1"])]; used, inv = np.unique(F, return_inverse=True); F = inv.reshape(F.shape); Q = b["P1"][used]; o = offset(Q) if callable(offset) else np.full(len(Q), float(offset)); N = unit(diffuse(body.N1[used], F, 6, .6)); P = body.P1[used] + N * o[:, None]
    for _ in range(settle): S = diffuse(P, F, 3, .5, 1 - rim_of(F, len(P))); P = clear_of(body, S, np.minimum(gap, o * .7))
    return P, F, Q, vertex_normals(P, F)


def rim_of(F, n): r = np.zeros(n); r[boundary(F)] = 1; return r


def surface(P, F): return BVHTree.FromPolygons(np.asarray(P).tolist(), np.asarray(F).tolist())


def clear_of(body, P, gap, bvh=None):
    """Push points at least `gap` outside the skin (or another surface)."""
    open_ = bvh is not None
    if bvh is None:
        if not hasattr(body, "_skin"): body._skin = surface(body.P1, body.b["F1"])
        bvh = body._skin
    out = P.copy(); gap = np.broadcast_to(gap, (len(P),))
    for i, p in enumerate(P):
        h = bvh.find_nearest(Vector(p)); q, n = np.array(h[0]), np.array(h[1]); d = p - q; k = d @ n
        if open_ and np.linalg.norm(d - n * k) > .006: continue  # Past the open edge of a sheet there is nothing to clear.
        if k < gap[i]: out[i] = q + n * gap[i] + (d - n * k) * .85
    return out


def drape(P, F, pin, body=None, frames=40, grow=0.0, stiffness=12, bend=.6, gravity=1.0, mass=.35, colliders=(), quality=8, self_hit=False, smooth=1, grow_at=None, distance=.0025, rest=None):
    """Settle a garment with Blender's cloth solver over the body, so its folds come from real slack. pin: 0..1 per vertex."""
    sc = bpy.context.scene; made = []; me = bpy.data.meshes.new("cloth"); me.from_pydata(P.tolist(), [], F.tolist()); o = bpy.data.objects.new("cloth", me); sc.collection.objects.link(o); g = o.vertex_groups.new(name="pin")
    for i, w in enumerate(np.asarray(pin, float)):
        if w > 0: g.add([i], float(w), "REPLACE")
    solids = [(body.P1, body.b["F1"][~np.isin(body.b["set1"], range(64, 104))])] if body is not None else []
    for Q, G in [*solids, *colliders]:
        cm = bpy.data.meshes.new("solid"); cm.from_pydata(np.asarray(Q).tolist(), [], np.asarray(G).tolist()); c = bpy.data.objects.new("solid", cm); sc.collection.objects.link(c); m = c.modifiers.new("c", "COLLISION"); c.collision.thickness_outer = .001; c.collision.cloth_friction = 12; made.append(c)
    if rest is not None: o.shape_key_add(name="Basis"); kb = o.shape_key_add(name="rest"); kb.data.foreach_set("co", np.asarray(rest, np.float32).ravel()); kb.value = 0
    m = o.modifiers.new("cloth", "CLOTH"); s = m.settings; s.quality = quality; s.mass = mass; s.tension_stiffness = s.compression_stiffness = s.shear_stiffness = stiffness; s.bending_stiffness = bend; s.vertex_group_mass = "pin"; s.pin_stiffness = 1; s.effector_weights.gravity = gravity; s.air_damping = 2; s.tension_damping = s.compression_damping = 8
    if grow_at is not None:
        q = o.vertex_groups.new(name="grow")
        for i, w in enumerate(grow_at): q.add([i], float(np.clip(w, 0, 1)), "REPLACE")
        s.vertex_group_shrink = "grow"; s.shrink_min = 0; s.shrink_max = -grow
    else: s.shrink_min = -grow
    if rest is not None: s.rest_shape_key = o.data.shape_keys.key_blocks["rest"]
    m.collision_settings.use_collision = True; m.collision_settings.distance_min = distance; m.collision_settings.collision_quality = 3; m.collision_settings.use_self_collision = self_hit; m.collision_settings.self_distance_min = .003; m.point_cache.frame_start = 1; m.point_cache.frame_end = frames; sc.frame_start = 1; sc.frame_end = frames
    for f in range(1, frames + 1): sc.frame_set(f)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); R = np.zeros(len(P) * 3); e.data.vertices.foreach_get("co", R); R = R.reshape(-1, 3).copy(); sc.frame_set(1)
    for x in (o, *made): bpy.data.objects.remove(x)
    if not np.isfinite(R).all() or np.abs(R - P).max() > .6: print("cloth blew up; keeping the first shape", flush=True); return P
    return diffuse(R, F, smooth, .35) if smooth else R


def isocut(P, F, f, *attrs):
    """Keep the side where f >= 0, cutting faces along f = 0. Corners almost on the line snap to it. Returns (P, F tris, attrs...), and the cut's vertices."""
    T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]) if F.shape[1] == 4 else F; P = P.copy(); f = np.asarray(f, float).copy(); A_ = [np.asarray(a, float).copy() for a in attrs]; E = edges_of(T); cross = E[(f[E[:, 0]] * f[E[:, 1]]) < 0]; t = f[cross[:, 0]] / (f[cross[:, 0]] - f[cross[:, 1]]); P0 = P.copy(); A0 = [a.copy() for a in A_]; f0 = f.copy()
    for (a, b), k in zip(cross, t):
        for i, j, q in ((a, b, k), (b, a, 1 - k)):
            if q < .28 and f[i] != 0: P[i] = P0[i] + (P0[j] - P0[i]) * q; f[i] = 0; [x.__setitem__(i, y[i] + (y[j] - y[i]) * q) for x, y in zip(A_, A0)]
    pts, ex, cut, out = list(P), [list(a) for a in A_], {}, []; on = set(np.nonzero(f == 0)[0].tolist())
    def mid(a, b):
        k = (min(a, b), max(a, b))
        if k not in cut: t = f[a] / (f[a] - f[b]); cut[k] = len(pts); on.add(len(pts)); pts.append(P[a] + (P[b] - P[a]) * t); [e.append(x[a] + (x[b] - x[a]) * t) for e, x in zip(ex, A_)]
        return cut[k]
    for tri in T:
        g = f[tri]
        if (g >= 0).all():
            if (g > 0).any(): out.append(list(tri))
            continue
        if (g <= 0).all(): continue
        poly = []
        for i in range(3):
            a, b = tri[i], tri[(i + 1) % 3]
            if f[a] >= 0: poly.append(a)
            if f[a] * f[b] < 0: poly.append(mid(a, b))
        out += [[poly[0], poly[i], poly[i + 1]] for i in range(1, len(poly) - 1)]
    F = np.array(out); used, inv = np.unique(F, return_inverse=True); mark = np.isin(used, list(on)); return (np.array(pts)[used], inv.reshape(-1, 3), *[np.array(e)[used] for e in ex], mark)


def tuck(*layers, margin=.030, reach=.055):
    """Garments from the innermost to the outermost: drop the cloth of each that a later one hides, so it can never push through when
    the wearer moves. A strip `margin` wide stays under every hem and opening."""
    for i, q in enumerate(layers[:-1]):
        tri = lambda F: np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]) if F.shape[1] == 4 else F; Ps, Fs, n = [], [], 0
        for o in layers[i + 1:]: P, F = getattr(o, "sheet", (o.P, o.F)); Ps.append(P); Fs.append(tri(F) + n); n += len(P)
        P, F = np.concatenate(Ps), np.concatenate(Fs); bv = surface(P, F); rim = tree(P[np.nonzero(rim_of(F, len(P)))[0]]); N = vertex_normals(q.P, tri(q.F)); hid = np.zeros(len(q.P), bool); OP = np.concatenate([o.P for o in layers[i + 1:]]); OW = np.concatenate([o.W for o in layers[i + 1:]]); near = tree(OP); moved = q.P.copy(); W = q.W.copy()
        for j, (p, nn) in enumerate(zip(q.P, N)):
            h = bv.ray_cast(Vector(p - nn * .008), Vector(nn), reach); 
            if h[0] is None or np.array(h[1]) @ nn < .2: continue
            d = rim.find(h[0])[2]; hid[j] = d > margin; t = min(d / .016, 1); f = near.find_n(h[0], 3); w = np.array([1 / (x[2] + 1e-4) for x in f]); w = (OW[[x[1] for x in f]] * w[:, None]).sum(0) / w.sum()
            W[j] = W[j] * (1 - t) + w * t; moved[j] = p - nn * .006 * t     # What stays under an edge moves with the cloth over it, a little further in.
        top = np.argsort(-W, 1)[:, 4:]; np.put_along_axis(W, top, 0, 1); q.W = W / W.sum(1, keepdims=True); q.P = moved
        keep = ~hid[q.F].all(1); used, inv = np.unique(q.F[keep], return_inverse=True); q.F = inv.reshape(-1, q.F.shape[1]); q.P = q.P[used]; q.uv = None if q.uv is None else q.uv[keep]; q.W = None if q.W is None else q.W[used]; q.N = None if q.N is None else q.N[used]; print(f"  tucked {q.mat}: {100 * (1 - keep.mean()):.0f}% hidden", flush=True)
    return layers


def hem_loops(F, only=None):
    """Ordered chains of boundary vertices."""
    E = np.concatenate([F[:, [i, (i + 1) % F.shape[1]]] for i in range(F.shape[1])]); K = np.sort(E, 1); u, inv, n = np.unique(K, axis=0, return_inverse=True, return_counts=True); E = E[n[inv.ravel()] == 1]
    if only is not None: E = E[only[E[:, 0]] & only[E[:, 1]]]
    nxt = {}; 
    for a, b in E: nxt.setdefault(a, []).append(b)
    has = set(E[:, 1].tolist()); starts = [a for a in nxt if a not in has] + list(nxt); seen, out = set(), []
    for a in starts:
        if a in seen: continue
        c = [a]; seen.add(a)
        while c[-1] in nxt:
            b = next((q for q in nxt[c[-1]] if q not in seen), None)
            if b is None: break
            c.append(b); seen.add(b)
        closed = c[0] in nxt.get(c[-1], []); 
        if len(c) > 3: out.append((c, closed))
    return out


def thicken(P, F, depth, W=None, only=None):
    """Turn the edges of an open sheet inward by `depth`, giving it a visible thickness without a second layer."""
    N = vertex_normals(P, F); pts, faces, ws = [P], [F if F.shape[1] == 3 else np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])], [W] if W is not None else []; n = len(P)
    for c, closed in hem_loops(F, only):
        c = np.array(c); q = P[c]; t = np.roll(q, -1, 0) - np.roll(q, 1, 0) if closed else np.gradient(q, axis=0); inw = unit(np.cross(unit(t), N[c])) * -1; back = q - N[c] * depth - inw * 0; deep = back + _inward(P, F, c, N) * depth * 3; m = len(c); ring = [c, np.arange(n, n + m), np.arange(n + m, n + 2 * m)]; pts += [back, deep]; n += 2 * m
        if W is not None: ws += [W[c], W[c]]
        k = np.arange(m if closed else m - 1); j = (k + 1) % m
        for a, b in zip(ring, ring[1:]): faces.append(np.concatenate([np.stack([a[j[k]], a[k], b[k]], 1), np.stack([a[j[k]], b[k], b[j[k]]], 1)]))
    return np.concatenate(pts), np.concatenate(faces), np.concatenate(ws) if W is not None else None


def _inward(P, F, c, N):
    """Direction from each hem vertex into its sheet."""
    s = np.zeros((len(P), 3)); k = np.zeros(len(P)); C = P[F].mean(1)
    for j in range(F.shape[1]): np.add.at(s, F[:, j], C); np.add.at(k, F[:, j], 1)
    d = s[c] / np.maximum(k[c], 1)[:, None] - P[c]; d = d - N[c] * (d * N[c]).sum(1, keepdims=True); return unit(d)


def grid_faces(m, n, close_m=False, close_n=False):
    """Quads of an m x n point grid (row major), optionally wrapped."""
    i, j = np.meshgrid(np.arange(m if close_m else m - 1), np.arange(n if close_n else n - 1), indexing="ij"); i, j = i.ravel(), j.ravel(); a, b = (i + 1) % m, (j + 1) % n; return np.stack([i * n + j, i * n + b, a * n + b, a * n + j], 1)


def facing(P, F, out):
    """Wind faces so they look along out (direction or fn of face centres)."""
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, -1]] - P[F[:, 0]]); d = out(P[F].mean(1)) if callable(out) else np.broadcast_to(out, n.shape); return F[:, ::-1] if ((n * d).sum(1)).sum() < 0 else F


def grid_uv(P, m, n, close_m=False, close_n=False, scale=1.0):
    """Cloth coordinates in metres along a grid's rows and columns, for the faces of grid_faces."""
    G = P.reshape(m, n, 3); u = np.zeros((m + 1, n + 1)); row = np.concatenate([G, G[:, :1]], 1); L = np.linalg.norm(np.diff(row, axis=1), axis=2).mean(0); col = np.concatenate([G, G[:1]], 0); M = np.linalg.norm(np.diff(col, axis=0), axis=2).mean(1); U = np.r_[0, np.cumsum(L)]; V = np.r_[0, np.cumsum(M)]; i, j = np.meshgrid(np.arange(m if close_m else m - 1), np.arange(n if close_n else n - 1), indexing="ij"); i, j = i.ravel(), j.ravel(); q = lambda a, b: np.stack([U[b], V[a]], 1); return np.stack([q(i, j), q(i, j + 1), q(i + 1, j + 1), q(i + 1, j)], 1) * scale


def flat_uv(P0, F, scale=1.0):
    """Cloth coordinates from the unfolded shape: a cylinder map about the body for the trunk and about each arm for the sleeves would seam; box mapping of the smooth first shape is steadier."""
    return box_uv(P0, F) * scale


def strip(path, r, mat, W=None, sides=6, flat=1.0, normals=None, closed=False):
    """A round or flattened cord along a path (piping, straps, frames)."""
    p = np.asarray(path, float); m = len(p); t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)); n = normals if normals is not None else unit(np.cross(t, np.where(np.abs(t[:, 2:]) < .9, A(0, 0, 1), A(1, 0, 0)))); s = unit(np.cross(t, n)); u = np.cross(s, t); P = np.concatenate([[p + (s * math.cos(a) + u * math.sin(a) * flat) * np.asarray(r).reshape(-1, 1) for a in [2 * math.pi * j / sides]][0] for j in range(sides)]); F = grid_faces(sides, m, True, closed)[:, ::-1]; q = Part(P, F, mat, None if W is None else np.concatenate([W] * sides)); q.uv = grid_uv(P, sides, m, True, closed)[:, ::-1]; q.F = facing(P, F, lambda c: c - p[np.argmin(((c[:, None] - p[None]) ** 2).sum(-1), 1)])
    if (q.F != F).any(): q.uv = q.uv[:, ::-1]
    return q


def smoothed_weights(body, P, F=None, steps=6, k=6):
    W = body_weights(body, P, k); W[:, [INDEX[b] for b in FACE_BONES]] = 0; W /= np.maximum(W.sum(1, keepdims=True), 1e-9); return diffuse(W, F, steps, .5) if F is not None else W


def double(part, gap=.0007):
    """Give a sheet a back face for renderers that cull, a hair's breadth behind the front."""
    N = part.N if part.N is not None else vertex_normals(part.P, part.F); return Part(np.concatenate([part.P, part.P - N * gap]), np.concatenate([part.F, part.F[:, ::-1] + len(part.P)]), part.mat, np.concatenate([part.W, part.W]) if part.W is not None else None, np.concatenate([part.uv, part.uv[:, ::-1]]) if part.uv is not None else None, N=np.concatenate([N, -N]))


def lighten(part, ratio, keep=None):
    """Fewer triangles for a finished part; shading normals and weights still come from the full one. keep: 0..1 per vertex, 1 protects."""
    me = bpy.data.meshes.new("d"); me.from_pydata(part.P.tolist(), [], part.F.tolist()); uv = me.uv_layers.new(name="u"); uv.data.foreach_set("uv", (part.uv if part.uv is not None else box_uv(part.P, part.F)).astype(np.float32).ravel()); o = bpy.data.objects.new("d", me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio; m.use_collapse_triangulate = True
    if keep is not None:
        g = o.vertex_groups.new(name="k")
        for v in np.unique(np.round(keep, 2)): g.add(np.nonzero(np.round(keep, 2) == v)[0].tolist(), float(1 - v), "REPLACE")
        m.vertex_group = "k"; m.vertex_group_factor = 4
    bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); n = len(e.vertices); P = np.zeros(n * 3); e.vertices.foreach_get("co", P); P = P.reshape(-1, 3); e.calc_loop_triangles(); F = np.zeros(len(e.loop_triangles) * 3, int); e.loop_triangles.foreach_get("vertices", F); L = np.zeros(len(F), int); e.loop_triangles.foreach_get("loops", L); u = np.zeros(len(e.loops) * 2); e.uv_layers[0].data.foreach_get("uv", u); F = F.reshape(-1, 3); U = u.reshape(-1, 2)[L].reshape(-1, 3, 2); bpy.data.objects.remove(o); kd = tree(part.P); N = part.N if part.N is not None else vertex_normals(part.P, part.F); fn = vertex_normals(P, F); at = []
    for i, p in enumerate(P): c = kd.find_n(p, 10); near = [j for _, j, d in c if d < c[0][2] + 2e-5]; j = max(near, key=lambda j: N[j] @ fn[i]); at.append(j if N[j] @ fn[i] > .35 else next((j for _, j, _d in c if N[j] @ fn[i] > .35), j))
    return Part(P, F, part.mat, None if part.W is None else part.W[at], U, part.smooth, part.ao, N[at])


def handset():
    """The hand radio everyone carries: worn black body, slotted ear and mouth pieces, a talk bar, an amber window and a stub aerial. Upright on Z, face toward -Y, centred on the grip."""
    k = [hc.box((.056, .038, .176), (0, 0, 0), mat="plastic_black", bevel=.009, segments=3), hc.box((.050, .008, .046), (0, -.0195, .058), mat="dark_enamel", bevel=.003), hc.box((.050, .008, .036), (0, -.0195, -.062), mat="dark_enamel", bevel=.003), hc.cyl(.0060, .052, (.018, .006, .112), mat="rubber_black", bevel=.002, sides=14), hc.cyl(.0080, .012, (-.016, .004, .092), mat="brass", bevel=.0015, sides=16), hc.box((.006, .018, .058), (.0290, 0, .016), mat="yellow_paint", bevel=.002), hc.box((.020, .003, .007), (0, -.0195, .024), mat="lamp_amber", bevel=.0008), hc.box((.034, .006, .110), (0, .0195, .004), mat="brushed_steel", bevel=.002)]
    k += [hc.box((.034, .0015, .0022), (0, -.0238, z), mat="ink_black", bevel=.0004, segments=1) for z in (.048, .055, .062, .069, -.054, -.062, -.070)]; return [q for o in k for q in from_object(o)]


# ---- eyes ----
def eye_texture(name, iris=(.17, .085, .035), white=(.66, .60, .54), res=512, pupil=.36, seed=3):
    y, x = np.mgrid[0:res, 0:res]; x = (x + .5) / res * 2 - 1; y = (y + .5) / res * 2 - 1; r = np.hypot(x, y) * 115; a = np.arctan2(y, x); P = np.stack([np.cos(a) * 3, np.sin(a) * 3, r / 60], -1).reshape(-1, 3); ray = (vnoise(P, 9, seed) * .6 + vnoise(P * A(1, 1, .3), 22, seed + 1) * .6).reshape(res, res); R = 29.0; k = r / R
    vein = ramp(1 - np.abs(vnoise(np.stack([np.cos(a) * 1.5, np.sin(a) * 1.5, r / 25], -1).reshape(-1, 3), 5, seed + 4)).reshape(res, res) * 9, .1, 1) * ramp(r, 38, 75); col = np.ones((res, res, 3)) * A(*white); col *= 1 - ramp(r, 34, 80)[..., None] * A(.12, .28, .30); col *= 1 - vein[..., None] * A(.10, .34, .36) * .8
    ir = A(*iris) * (1 + .55 * ray[..., None]) * (1 + .9 * np.exp(-((k - pupil - .12) / .14) ** 2))[..., None]; ir *= 1 - ramp(k, .80, 1.0)[..., None] * .75; f = 1 - ramp(k, .95, 1.06); col = col + (ir - col) * f[..., None]; col = col + (A(.008, .007, .007) - col) * (1 - ramp(k, pupil - .03, pupil + .03))[..., None]; return tex_material(name, image(name + "_color", col), rough=.07)


def eyeball(body, side, mat, segments=28, rings=16, radius=None):
    """A front three quarters of a ball with a corneal bulge, looking along -Y, skinned to its eye bone."""
    E = body.J[f"eye_{side}"]; R = (radius or .01225) * body.size; P, uv, F = [], [], []; lim = 115.0
    for i in range(rings + 1):
        th = lim * i / rings
        for s in range(segments): a = 2 * math.pi * s / segments; bulge = 1 + .055 * math.exp(-(th / 24) ** 4); t = math.radians(th); P.append(E + R * bulge * A(math.sin(t) * math.cos(a), -math.cos(t), math.sin(t) * math.sin(a))); uv.append((.5 + .5 * th / lim * math.cos(a), .5 + .5 * th / lim * math.sin(a)))
    for i in range(rings):
        for s in range(segments): q = (s + 1) % segments; F.append((i * segments + s, i * segments + q, (i + 1) * segments + q, (i + 1) * segments + s))
    F = np.array(F); return Part(P, F, mat, uv=np.array(uv)[F]).rigid(f"eye_{side}")


def lid_margin(body, side, n=22):
    """Points along the upper and lower lid edges of the shaped face, found by looking at the eye from the front."""
    E = body.J[f"eye_{side}"]; k = body.size; b = body.b; F = b["F3"]; near = (np.abs(body.P3[F].mean(1) - E) < A(.026, .03, .02) * k).all(1); bvh = BVHTree.FromPolygons(body.P3.tolist(), F[near].tolist()); up, low = [], []
    for x in np.linspace(-.0135, .0135, n) * k:
        hit = []
        for z in np.arange(-.012, .014, .00025) * k:
            h = bvh.ray_cast(Vector((E[0] + x, E[1] - .05, E[2] + z)), Vector((0, 1, 0)), .1); r = np.linalg.norm(np.array(h[0]) - E) if h[0] else 0; hit.append((z, np.array(h[0]) if h[0] and h[0][1] < E[1] - .001 * k else None))
        gap = [i for i, q in enumerate(hit) if q[1] is None and abs(q[0]) < .010 * k]
        if len(gap) > 2 and gap[0] > 0 and gap[-1] < len(hit) - 1 and hit[gap[-1] + 1][1] is not None and hit[gap[0] - 1][1] is not None: up.append(hit[gap[-1] + 1][1]); low.append(hit[gap[0] - 1][1])
    return np.array(up), np.array(low)


def ribbon(paths, width, mat, W=None, normals=None, taper=True, fold=0.0, twist=0.0):
    """Flat strands: each path (m, 3) becomes a strip tapering to its tip. width: number or per path. fold > 0 adds a raised spine."""
    P, F, uv, own = [], [], [], []; n = 0; width = np.broadcast_to(width, (len(paths),))
    for i, (p, w) in enumerate(zip(paths, width)):
        p = np.asarray(p, float); m = len(p); t = unit(np.gradient(p, axis=0)); nn = normals[i] if normals is not None else np.tile(A(0, -1, 0), (m, 1)); s = unit(np.cross(t, nn)); u = np.cross(s, t); k = np.linspace(0, 1, m); ww = (w / 2 * (np.minimum(1, (1 - k) / (.45 if taper is True else taper) + (.06 if taper is True else .45)) * np.minimum(1, .45 + k / .12) if taper else np.ones(m)))[:, None]
        if twist: a = (twist * k)[:, None]; s, u = s * np.cos(a) + u * np.sin(a), u * np.cos(a) - s * np.sin(a)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        if fold: rows = np.stack([p - s * ww, p + u * ww * fold, p + s * ww], 1); c = 3
        else: rows = np.stack([p - s * ww, p + s * ww], 1); c = 2
        P.append(rows.reshape(-1, 3)); own.append(np.full(m * c, i)); a = np.arange(m - 1)[:, None] * c + np.arange(c - 1)[None]; f = np.stack([a, a + 1, a + c + 1, a + c], -1).reshape(-1, 4); F.append(f + n); uvv = np.stack([np.tile(np.arange(c) * .5 / max(c - 1, 1), m), np.repeat(L, c)], 1); uv.append(uvv[f]); n += m * c
    P, F, uv, own = np.concatenate(P), np.concatenate(F), np.concatenate(uv), np.concatenate(own); q = Part(P, F, mat, None if W is None else np.asarray(W)[own] if len(W) == len(paths) else W, uv, ao=False); q.own = own; return q


def lashes(body, side, length=(.0085, .0045), count=(46, 26), mat="rubber_black", width=.00035, seed=5):
    """Curved lashes on both lids, moving with them."""
    r = np.random.RandomState(seed); up, low = lid_margin(body, side); E = body.J[f"eye_{side}"]; k = body.size; out = []; wu = []
    for pts, L, c, sg in ((up, length[0], count[0], 1), (low, length[1], count[1], -1)):
        for i in range(c):
            t = (i + r.rand() * .8) / c * (len(pts) - 1); a = int(min(t, len(pts) - 2)); p = pts[a] + (pts[a + 1] - pts[a]) * (t - a); x = (p[0] - E[0]) / (.0165 * k); d = unit(A(x * .55 + r.randn() * .08, -1, .02 * sg)); l = L * k * (.65 + .35 * math.cos(x * 1.1)) * (.8 + .3 * r.rand()); q = np.linspace(0, 1, 5)[:, None]; out.append(p + A(0, .0004, 0) * k + d * l * q * (1 - .25 * q) + A(0, 0, 1) * sg * l * (.62 * q ** 2 - .12 * q)); wu.append(p)
    part = ribbon(out, width * k, mat, normals=[np.tile(A(0, -.2, 1), (5, 1))] * len(out)); part.N = np.tile(unit(A(0, -1, -.6)), (len(part.P), 1)); W = body_weights(body, np.array(wu), 3); part.W = W[part.own]; return part


def brow_hairs(body, count=170, length=.0068, mat="rubber_black", width=.00026, seed=8, thin=0.0):
    """Eyebrow hairs lying on the skin along the brow line."""
    r = np.random.RandomState(seed); b = np.array(LAND[body.sex]["brow"]); front = body.b["P3"]; sel = np.nonzero((front[:, 1] < -.08) & (np.abs(front[:, 2] - b[:, 1].mean()) < .02))[0]; bvh = BVHTree.FromPolygons(front.tolist(), body.b["F3"][region(body.b, 3, "head")].tolist()); out, nor = [], []; F3 = body.b["F3"][region(body.b, 3, "head")]
    for s in (1, -1):
        for i in range(count):
            u = r.rand(); x = b[0, 0] + (b[-1, 0] - b[0, 0]) * u; z = np.interp(x, b[:, 0], b[:, 1]); w = np.interp(u, (0, .2, .6, 1), (.0028, .0034, .0025, .0008)); z += (r.rand() * 2 - 1) * w; path, nn = [], []; a = math.radians(np.interp(u, (0, .15, .5, 1), (78, 48, 14, -22)) + r.randn() * 9 - (z - np.interp(x, b[:, 0], b[:, 1])) / w * 14); L = length * (.65 + .5 * r.rand()) * np.interp(u, (0, .3, 1), (.8, 1, .7))
            for q in np.linspace(0, 1, 5):
                px, pz = x + math.cos(a) * L * q, z + math.sin(a) * L * q; g = F3[bvh.ray_cast(Vector((px * s, -.3, pz)), Vector((0, 1, 0)))[2]]; path.append(body.P3[g].mean(0) + body.N3[g].mean(0) * (.0003 + .0009 * q * (1 - q) * 4) * body.size); nn.append(unit(body.N3[g].mean(0)))
            out.append(np.array(path)); nor.append(np.array(nn))
    part = ribbon(out, width * body.size, mat, normals=nor); part.W = body_weights(body, np.array([p[1] for p in out]), 3)[part.own]; return part


def teeth(body, wide=.0235, deep=.030, back=.0125, tall=(.0088, .0078)):
    """Upper and lower rows behind the lips: the upper follows the skull, the lower the jaw."""
    k = body.size; M = (body.J["mouth_l"] + body.J["mouth_r"]) / 2; front = body.P1[np.isin(np.arange(len(body.P1)), np.unique(body.b["F1"][np.isin(body.b["set1"], (17, 22))])) & (np.abs(body.P1[:, 0]) < .004) & (np.abs(body.P1[:, 2] - M[2]) < .004), 1].min(); out = []; n = 61
    for row, (bone, sgn) in enumerate((("head", 1), ("jaw", -1))):
        a = np.linspace(-1.15, 1.15, n); w, d = wide * (1 if row == 0 else .92) * k, deep * k; G = []; sx = np.sin(a); path = np.stack([sx * w, front + back * k + (row * .0014) * k + (1 - np.cos(a)) * d, 0 * a], 1); arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; arc -= arc[-1] / 2; pitch = (.0078 if row == 0 else .0058) * k; f = np.abs((arc / pitch) % 1 - .5) * 2; gap = ramp(f, .72, 1.0); nrm = unit(np.stack([np.sin(a) * d, -np.cos(a) * w, 0 * a], 1))
        for v, bulge, inset in ((0, -.0012, 1), (.04, .0004, 1), (.35, .0010, .8), (.75, .0004, .7), (1.0, -.0016, .6)): z = M[2] + sgn * (-.0014 + v * tall[row]) * k + sgn * gap * (.0012 * (v < .1)) * k; G.append(path + nrm * ((bulge - gap * .0011 * inset) * k)[:, None] + A(0, 0, 1) * z[:, None])
        P = np.array(G).reshape(-1, 3); F = facing(P, grid_faces(5, n), A(0, -1, 0)); out.append(Part(P, F, "teeth", ao=False).rigid(bone))
    return out


def body_weights(body, Q, k=6):
    """Skin weights of the nearest skin for points near the shaped body."""
    if not hasattr(body, "_kd"): body._kd = tree(body.P1)
    out = np.zeros((len(Q), len(BONES)))
    for i, q in enumerate(Q): f = body._kd.find_n(q, k); w = np.array([1 / (d * d + 1e-9) for _, _, d in f]); out[i] = (w[:, None] * body.W1[[j for _, j, _ in f]]).sum(0) / w.sum()
    return out


# ---- previews ----
def studio(name, root, shots, size=(800, 1000), samples=32, light="gate", columns=3, props=()):
    """Contact sheet in the light of reference 03: cold window behind, warm lamp in front. shots: (eye, target, fov)."""
    sc = bpy.context.scene; made = []; keep = {o for r in (root, *props) for o in hc.family(r)}
    for o in sc.objects: o.hide_render = o not in keep
    for o in keep:
        if o.type == "MESH":
            for m in o.data.materials: hc._nodes(m)
    rigs = {"gate": [((-1.6, .9, 1.0), 150, (.42, .62, 1), 1.6), ((1.7, 1.2, .9), 110, (.42, .62, 1), 1.4), ((-1.1, -2.0, .55), 62, (1, .66, .38), .7), ((1.6, -1.6, .2), 16, (1, .7, .45), .8)], "flat": [((-1.5, -2, 1.2), 90, (1, .95, .9), 1.5), ((1.8, -1.2, .8), 50, (.9, .95, 1), 1.5), ((0, 2, 1.4), 60, (1, 1, 1), 1.5)]}[light]; sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.eevee.taa_render_samples = samples; sc.eevee.use_raytracing = True; sc.eevee.use_shadows = True; sc.render.resolution_x, sc.render.resolution_y = size; sc.render.image_settings.file_format = "PNG"; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    w = bpy.data.worlds.new("st"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.03, .035, .045, 1) if light == "gate" else (.25, .25, .26, 1); sc.world = w; cam = bpy.data.cameras.new("st"); cam.clip_start = .01; co = bpy.data.objects.new("st", cam); sc.collection.objects.link(co); sc.camera = co; made.append(co); tiles = []; tmp = os.path.join(CACHE, f"st_{os.getpid()}.png"); lamps = []
    for eye, at, fov, *before in shots:
        if before: before[0]()
        for o in lamps: bpy.data.objects.remove(o)
        lamps = []; d = max((Vector(eye) - Vector(at)).length * math.tan(math.radians(fov / 2)) * 1.6, .25)
        for p, e, c, s in rigs: l = bpy.data.lights.new("st", "AREA"); l.energy = e * d * d * .55; l.color = c; l.size = s * d; o = bpy.data.objects.new("st", l); sc.collection.objects.link(o); o.location = Vector(at) + Vector(p) * d; o.rotation_euler = (-Vector(p)).to_track_quat("-Z", "Y").to_euler(); lamps.append(o)
        co.location = eye; co.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler(); cam.angle = math.radians(fov); sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(tmp); a = np.zeros(size[0] * size[1] * 4, np.float32); im.pixels.foreach_get(a); tiles.append(a.reshape(size[1], size[0], 4)); bpy.data.images.remove(im)
    cols = min(columns, len(tiles)); rows = -(-len(tiles) // cols); sheet = np.zeros((rows * size[1], cols * size[0], 4), np.float32); sheet[..., 3] = 1
    for i, t in enumerate(tiles): y = (rows - 1 - i // cols) * size[1]; x = i % cols * size[0]; sheet[y:y + size[1], x:x + size[0]] = t
    im = bpy.data.images.new("sheet", cols * size[0], rows * size[1]); im.pixels.foreach_set(sheet.ravel()); out = os.path.join(hc.PREVIEWS, name.replace("/", "_") + ".png"); os.makedirs(hc.PREVIEWS, exist_ok=True); im.filepath_raw = out; im.file_format = "PNG"; im.save()
    for o in made + lamps: bpy.data.objects.remove(o)
    for o in sc.objects: o.hide_render = False
    print("PREVIEW", out, flush=True)


def head_shots(body, fov=22, dist=.95, lookat=None):
    c = lookat if lookat is not None else (body.J["head"] + A(0, -.05, .035)); d = lambda v: tuple(c + unit(A(*v)) * dist); return [(d((0, -1, .03)), tuple(c), fov), (d((-.72, -1, .05)), tuple(c), fov), (d((-1, 0, 0)), tuple(c), fov)]


# ---- hair ----
HAIRLINE = np.array([(-.150, 1.602), (-.135, 1.600), (-.115, 1.592), (-.098, 1.575), (-.082, 1.550), (-.072, 1.528), (-.060, 1.522), (-.052, 1.543), (-.030, 1.545), (-.015, 1.520), (0, 1.490), (.020, 1.462), (.050, 1.452)])


def hairline(P, sex="female", recede=0.0, side=0.0):
    """Height of a point above the hairline (positive: hair grows there). recede lifts the front corners, side lifts the sideburns."""
    dz = 0 if sex == "female" else .039; y = P[:, 1]; line = np.interp(y, HAIRLINE[:, 0], HAIRLINE[:, 1]) + dz; line = line + recede * ramp(y, -.055, -.10) * (.35 + .65 * np.exp(-((np.abs(P[:, 0]) - .042) / .020) ** 2)) + side * np.exp(-((y + .066) / .012) ** 2); return P[:, 2] - line


class Scalp:
    """The hair-bearing skin: sampling roots and measuring the skull from inside."""

    def __init__(self, body, recede=0.0, side=0.0, margin=0.0):
        b = body.b; self.body = body; self.k = body.size; F = b["F1"]; sets = b["set1"]; m = (sets == 17); C = b["P1"][F[m]].mean(1); m[np.nonzero(m)[0]] = hairline(C, body.sex, recede, side) > margin; self.F = F[m]; self.all = F[np.isin(sets, (17, 1))]; self.P0 = b["P1"]; self.C = body.J["head"] + A(0, -.022, .092) * self.k; self.bvh = BVHTree.FromPolygons(body.P1.tolist(), self.all.tolist()); self.line = (recede, side)

    def roots(self, n, seed=0, weight=None):
        """n random points on the scalp: (position, normal, base position)."""
        r = np.random.RandomState(seed); B = self.body; q = B.P1[self.F]; a = np.linalg.norm(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]), axis=1)
        if weight is not None: a = a * weight(self.P0[self.F].mean(1))
        f = r.choice(len(a), n, p=a / a.sum()); u, v = r.rand(2, n, 1); mix = lambda V: (V[:, 0] * (1 - u) + V[:, 1] * u) * (1 - v) + (V[:, 3] * (1 - u) + V[:, 2] * u) * v; return mix(q[f]), unit(mix(B.N1[self.F[f]])), mix(self.P0[self.F[f]])

    def skull(self, d):
        """Distance from the head's middle to its surface along unit directions."""
        out = np.zeros(len(d))
        for i, q in enumerate(d): h = self.bvh.ray_cast(Vector(self.C + q * .3), Vector(-q), .3); out[i] = np.linalg.norm(np.array(h[0]) - self.C) if h[0] else .09 * self.k
        return out

    def outward(self, P): return unit(P - self.C)

    def clear(self, p, gap=.0050):
        """Push loose hair out of the head and neck."""
        if not hasattr(self, "skin"): b = self.body.b; self.skin = BVHTree.FromPolygons(self.body.P1.tolist(), b["F1"][np.isin(b["set1"], (1, 2, 3, 17, 22))].tolist())
        out = p.copy()
        for i, q in enumerate(p):
            h = self.skin.find_nearest(Vector(q)); n = np.array(h[1]); d = (q - np.array(h[0])) @ n
            if h[3] < .03 and d < gap: out[i] = q + n * (gap - d)
        return out


def slerp(a, b, t):
    w = np.arccos(np.clip((a * b).sum(-1, keepdims=True), -1, 1)); s = np.maximum(np.sin(w), 1e-6); return np.where(w < 1e-4, a, (np.sin((1 - t) * w) * a + np.sin(t * w) * b) / s)


def curl(path, radius, wave, phase=0.0, up=None, flat=.6, grow=.25):
    """Wind a path into a loose helix. up: outward directions along it; flat < 1 presses the helix toward the head."""
    t = unit(np.gradient(path, axis=0)); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; up = up if up is not None else np.tile(A(0, -1, 0), (len(path), 1)); s = unit(np.cross(t, up)); u = np.cross(s, t); a = 2 * np.pi * L / wave + phase; k = (radius * np.minimum(1, L / (wave * grow + 1e-9)))[:, None] if np.isscalar(radius) else radius[:, None]; return path + (s * np.cos(a)[:, None] + u * np.sin(a)[:, None] * flat) * k


def resample(p, n):
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; q = np.linspace(0, L[-1], n); return np.stack([np.interp(q, L, p[:, i]) for i in range(3)], 1)


def strands(clumps, per, spread, width, seed=0, frizz=.0008, outward=None, mat="hair", grey=0.0, grey_at=None, segs=None, lengths=(.75, 1.0)):
    """Fill clump paths with fine ribbons shaded as if round. grey: share of strands in hair_grey. Returns Parts (weights unset)."""
    r = np.random.RandomState(seed); groups = {mat: ([], [], []), "hair_grey": ([], [], [])}
    for c in clumps:
        c = np.asarray(c); g = grey(c[0]) if callable(grey) else grey
        for i in range(per):
            m = len(c) if segs is None else segs; p = resample(c, 40); p = resample(p[:max(4, int(40 * (lengths[0] + (lengths[1] - lengths[0]) * r.rand())))], m); o = outward(p); t = unit(np.gradient(p, axis=0)); s = unit(np.cross(t, o)); q = np.linspace(0, 1, m)[:, None]; a, b = r.randn(2) * spread; p = p + (s * a + o * b * .6) * (.55 + .45 * np.sin(np.pi * q) + .5 * q * r.rand()) + np.cumsum(r.randn(m, 3), 0) * frizz * .35; G = groups["hair_grey" if r.rand() < g else mat]; G[0].append(p); G[1].append(o); G[2].append(width * (.7 + .6 * r.rand()))
    out = []
    for name, (P, O, w) in groups.items():
        if P: q = ribbon(P, np.array(w), name, normals=O); q.N = round_normals(q, O, P); out.append(q)
    return out


def round_normals(part, O, paths):
    N = []
    for p, o in zip(paths, O): t = unit(np.gradient(p, axis=0)); s = unit(np.cross(t, o)); u = np.cross(s, t); N.append(np.stack([u * .55 - s * .83, u * .55 + s * .83], 1).reshape(-1, 3))
    return np.concatenate(N)


def hair_texture(name, dark=(.105, .084, .070), grey=(.36, .335, .31), greys=(.02, .34), res=512, seed=2, rough=.80, relief=.45):
    """Fine hairs running along v. The left half is the plain colour, the right half has many grey hairs; both wrap in v."""
    r = np.random.RandomState(seed); y, x = np.mgrid[0:res * 2, 0:res]; v = y / (res * 2.0); col = np.zeros((res * 2, res, 3)); h = np.zeros((res * 2, res)); n = 230
    for layer in range(3):
        wander = sum(a * np.sin(2 * np.pi * (f * v + q)) for a, f, q in zip((2.2, 1.2, .6), (1, 2, 5), r.rand(3))) * .5; c = (x + wander + layer * 5) / res * n; i = np.floor(c).astype(int) % n; f = c - np.floor(c); share = np.where(np.arange(n) < n // 2, greys[0], greys[1]); g = r.rand(n) < share; bright = .60 + .55 * r.rand(n) ** 2; base_ = np.where(g[:, None], A(*grey) * (.6 + .5 * r.rand(n))[:, None], A(*dark) * bright[:, None]); prof = np.sqrt(np.clip(1 - (2 * f - 1) ** 2, 0, 1)); lift = r.rand(n)[i] * .8 + .2 * np.sin(2 * np.pi * (v * r.randint(1, 4, n)[i] + r.rand(n)[i])); height = prof * .5 + lift + layer * .15; m = height > h; h = np.where(m, height, h); col = np.where(m[..., None], base_[i] * (.35 + .65 * prof)[..., None], col)
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 1.1 * relief; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .4; N = unit(np.stack([-gx, -gy, np.ones_like(h)], -1)); orm = np.dstack([np.clip(.45 + .5 * h, 0, 1), np.clip(rough + .12 * (1 - h), 0, 1), np.zeros_like(h)]); return tex_material(name, image(name + "_color", col), image(name + "_normal", N * .5 + .5, True), image(name + "_orm", orm, True))


def hair_uv(part, seed=0, window=.20, repeat=.10, grey=0.0):
    """Lay strand-texture coordinates on ribbons: each takes its own window across, and runs along in metres."""
    r = np.random.RandomState(seed); n = part.own.max() + 1; g = r.rand(n) < (np.array([grey(p) for p in part.starts]) if callable(grey) else grey); u0 = np.where(g, .5, 0) + r.rand(n) * (.5 - window); f = part.own[part.F[:, 0]]; uv = part.uv.copy(); uv[..., 0] = u0[f][:, None] + uv[..., 0] * 2 * window; uv[..., 1] = uv[..., 1] / repeat + r.rand(n)[f][:, None]; part.uv = uv; return part


def locks(clumps, per, spread, width, outward, seed=0, segs=22, lengths=(.75, 1.0), frizz=.0006, mat="hair", grey=0.0, fold=.50, taper=True):
    """Clump paths filled with textured ribbons that shade as rounded locks, facing outward."""
    r = np.random.RandomState(seed); P, O, w = [], [], []
    for c in clumps:
        for i in range(per):
            p = resample(np.asarray(c), 60); p = resample(p[:max(6, int(60 * (lengths[0] + (lengths[1] - lengths[0]) * r.rand())))], segs); o = outward(p); t = unit(np.gradient(p, axis=0)); s = unit(np.cross(t, o)); q = np.linspace(0, 1, segs)[:, None]; a, b = (r.randn(2) * spread) if per > 1 else (0, 0); p = p + (s * a + o * b * .6) * (.6 + .5 * q) + np.cumsum(r.randn(segs, 3), 0) * frizz * .3; o = unit(o + s * r.randn() * .35); P.append(p); O.append(o); w.append(width * (.65 + .7 * r.rand()))
    q = ribbon(P, np.array(w), mat, normals=O, taper=taper); q.starts = [p[0] for p in P]; N = []
    for p, o in zip(P, O): t = unit(np.gradient(p, axis=0)); s = unit(np.cross(t, o)); u = np.cross(s, t); k = math.sqrt(1 - fold * fold); N.append(np.stack([u * k - s * fold, u * k + s * fold], 1).reshape(-1, 3))
    q.N = np.concatenate(N); return hair_uv(q, seed, grey=grey)


def threads(paths, radius, mat, sides=3):
    """Thin closed tubes tapering to a point, for loose hair seen from every side."""
    P, F, N, own, n = [], [], [], [], 0; radius = np.broadcast_to(radius, (len(paths),))
    for i, (p, r) in enumerate(zip(paths, radius)):
        p = np.asarray(p); m = len(p); t = unit(np.gradient(p, axis=0)); a = unit(np.cross(t, np.where(np.abs(t[:, 2:]) < .9, A(0, 0, 1), A(1, 0, 0)))); b = np.cross(t, a); k = np.linspace(0, 1, m)[:, None]; rr = r * np.minimum(1, (1 - k) / .4 + .08)
        for j in range(sides): w = 2 * np.pi * j / sides; d = a * math.cos(w) + b * math.sin(w); P.append(p + d * rr); N.append(d)
        for j in range(sides): q = (j + 1) % sides; k0 = np.arange(m - 1); F.append(np.stack([n + j * m + k0, n + q * m + k0, n + q * m + k0 + 1, n + j * m + k0 + 1], 1))
        own.append(np.full(m * sides, i)); n += m * sides
    q = Part(np.concatenate(P), np.concatenate(F), mat, ao=False, N=np.concatenate(N)); q.own = np.concatenate(own); q.uv = np.zeros((len(q.F), 4, 2)); return q


def hair_cap(scalp, volume, mat="hair", lump=.004, seed=0, knot=None, soft=14):
    """The dark mass under the locks: the scalp raised to a share of the hair's depth. volume(directions) in metres."""
    B = scalp.body; used, inv = np.unique(scalp.F, return_inverse=True); P = B.P1[used]; d = scalp.outward(P); v = volume(d); E = edges_of(inv.reshape(-1, 4)); c = np.zeros(len(P)); rim = boundary(inv.reshape(-1, 4)); c[rim] = 1; dist = diffuse(1 - c, inv.reshape(-1, 4), soft, .8, 1 - c); full = ramp(dist, .25, .97); ridge = 0
    if knot is not None: a0 = np.arccos(np.clip(d @ knot, -1, 1)); x1 = unit(np.cross(knot, A(1, 0, 0))); az0 = np.arctan2(d @ np.cross(knot, x1), d @ x1); ridge = np.abs(np.sin(az0 * 11 + 2.2 * vnoise(P, 22, seed + 5) + 1.2 * np.sin(a0 * 7 + 4 * vnoise(P, 14, seed + 6)))) ** .7 - .6
    P = P + d * (v * full + .0005 + lump * (vnoise(P, 60, seed) * .5 + ridge * 1.1) * full)[:, None]; F = inv.reshape(-1, 4); q = Part(P, F, mat, ao=False).rigid("head")
    if knot is not None: a = np.arccos(np.clip(d @ knot, -1, 1)); e1 = unit(np.cross(knot, A(1, 0, 0))); e2 = np.cross(knot, e1); az = np.arctan2(d @ e2, d @ e1) / (2 * np.pi); u = az[F]; u = np.where(u - u.min(1, keepdims=True) > .5, u - 1, u); q.uv = np.stack([u * 9 + .0, a[F] * 1.05], -1); q.uv[..., 0] = (q.uv[..., 0] - np.floor(q.uv[..., 0].min(1, keepdims=True))) % 1000 * .5
    return q


def boundary(F):
    """Vertices on open edges."""
    E = np.concatenate([F[:, [i, (i + 1) % F.shape[1]]] for i in range(F.shape[1])]); K = np.sort(E, 1); u, inv, n = np.unique(K, axis=0, return_inverse=True, return_counts=True); return np.unique(u[n == 1])


# ---- posing ----
HINGE = {"fore": 145, "shin": 140}


def frame(d, n):
    d = unit(d); s = unit(np.cross(n, d)); return np.stack([d, s, np.cross(d, s)], 1)


def aim(a, b):
    """Smallest rotation taking direction a to b."""
    return np.array(Vector(unit(a)).rotation_difference(Vector(unit(b))).to_matrix())


def twist_about(R, axis):
    """The part of rotation R that turns about axis, in degrees."""
    q = Matrix(R.tolist()).to_quaternion(); return math.degrees(2 * math.atan2(A(q.x, q.y, q.z) @ unit(axis), q.w))


class Pose:
    """Local bone rotations (about the model's axes) for a body, with inverse kinematics on limbs and fingers.

    Angles: positive x pitches a bone's front down for the spine and head (forward bend), z turns to the person's left.
    """

    def __init__(self, body, like=None): self.J, self.body = body.J, body; self.R = {k: v.copy() for k, v in like.R.items()} if like else {}; self.at = like.at.copy() if like else A(0, 0, 0); self.extra = dict(like.extra) if like else {}; self.dirty = True

    def copy(self): return Pose(self.body, self)

    def set(self, bone, x=0, y=0, z=0, R=None): self.R[bone] = R if R is not None else rot("z", z) @ rot("x", x) @ rot("y", y); return self

    def add(self, bone, x=0, y=0, z=0): self.R[bone] = self.r(bone) @ rot("z", z) @ rot("x", x) @ rot("y", y); return self

    def r(self, b): return self.R.get(b, np.eye(3))

    def world(self, bone):
        """(rotation, position of the joint) in model space."""
        par = PARENT[bone]
        if par is None: return self.r(bone), self.J[bone]
        Rp, p = self.world(par); return Rp @ self.r(bone), p + Rp @ (self.J[bone] - self.J[par]) + (self.at if bone == "hips" else Rp @ self.extra[bone] if bone in self.extra and not np.isscalar(self.extra[bone]) else 0)

    def point(self, bone, q): R, p = self.world(bone); return p + R @ (np.array(q, float) - self.J[bone])

    def spine(self, bend=0, side=0, turn=0, share=(.15, .25, .3, .3)):
        for b, k in zip(("hips", "spine1", "spine2", "chest"), share): self.set(b, bend * k, side * k, turn * k)
        return self

    def head(self, nod=0, tilt=0, turn=0, neck=.45): self.set("neck", nod * neck, tilt * neck, turn * neck); self.set("head", nod * (1 - neck), tilt * (1 - neck), turn * (1 - neck)); return self

    def _limb(self, a, b, c, target, hint, stretch=.999):
        """Two-bone IK. hint: direction the middle joint should point, model space."""
        J = self.J; Rp, p = self.world(a); Rp = self.world(PARENT[a])[0]; u0, v0 = J[b] - J[a], J[c] - J[b]; la, lb = np.linalg.norm(u0), np.linalg.norm(v0); d = np.array(target, float) - p; D = np.linalg.norm(d); D2 = min(max(D, abs(la - lb) * 1.05), (la + lb) * stretch); d = unit(d); self.miss = max(0, D - D2); ca = np.clip((la * la + D2 * D2 - lb * lb) / (2 * la * D2), -1, 1); h = np.array(hint, float); h = unit(h - d * (h @ d)); u = d * ca + h * math.sqrt(1 - ca * ca); v = unit(d * D2 - u * la); n = unit(np.cross(h, d)); n0 = np.cross(u0, v0); flex = {"fore": A(0, -1, 0), "shin": A(0, 1, 0)}[b.split("_")[0]]; side = 1 if b.split("_")[0] == "fore" else 1; n0 = unit(np.cross(u0, flex)) * side; n1 = unit(np.cross(u, v - u * (u @ v))) if np.linalg.norm(np.cross(u, v)) > 1e-4 else unit(np.cross(u, -h)); Ra = frame(u, n1) @ frame(u0, n0).T; n0b = unit(n0 - unit(v0) * (n0 @ unit(v0))); Rb = frame(v, n1) @ frame(v0, n0b).T; self.R[a] = Rp.T @ Ra; self.R[b] = Ra.T @ Rb; return Rb

    def hand_axes(self, s):
        """Rest directions of a hand: (fingers, back of the hand, toward the thumb)."""
        J = self.J; f = unit(J[f"middle0_{s}"] - J[f"hand_{s}"]); w = J[f"index0_{s}"] - J[f"pinky0_{s}"]; w = unit(w - f * (w @ f)); b = np.cross(w, f) * (1 if s == "l" else -1); return f, b, w

    def arm(self, s, wrist, fingers=None, back=None, elbow=None, share=.5, shrug=None):
        """Put a wrist at a point with the fingers pointing one way and the back of the hand facing another. share: the forearm's part of the wrist's twist."""
        m = 1 if s == "l" else -1; elbow = A(.35 * m, .7, -.6) if elbow is None else np.array(elbow, float)
        if shrug is not None: self.set(f"clavicle_{s}", 0, -shrug[0] * m, shrug[1] * m)
        if getattr(self, "loose", 0) and fingers is not None: return self._from_hand(s, np.array(wrist, float), fingers, back)
        Rb = self._limb(f"upper_{s}", f"fore_{s}", f"hand_{s}", wrist, elbow)
        if fingers is None: self.R.setdefault(f"hand_{s}", np.eye(3)); return self
        f0, b0, w0 = self.hand_axes(s); f = unit(np.array(fingers, float)); b = np.array(back, float); b = unit(b - f * (b @ f)); Rh = np.stack([f, b, np.cross(f, b)], 1) @ np.stack([f0, b0, np.cross(f0, b0)], 1).T; ax = unit(self.J[f"hand_{s}"] - self.J[f"fore_{s}"]); t = twist_about(Rb.T @ Rh, ax); T = rot(ax, t * share); self.R[f"fore_{s}"] = self.r(f"fore_{s}") @ T; self.R[f"hand_{s}"] = (Rb @ T).T @ Rh; return self

    def _from_hand(self, s, wrist, fingers, back):
        """First-person arms, whose shoulders nobody sees: start at the hand, let the forearm run within `loose` degrees of it, and put elbow and shoulder where that leads."""
        up, fo, ha = f"upper_{s}", f"fore_{s}", f"hand_{s}"; J = self.J; f0, b0, _ = self.hand_axes(s); f = unit(np.array(fingers, float)); b = np.array(back, float); b = unit(b - f * (b @ f)); Rh = np.stack([f, b, np.cross(f, b)], 1) @ np.stack([f0, b0, np.cross(f0, b0)], 1).T; Rc = self.world(PARENT[up])[0]; self.extra.pop(up, None); S0 = self.world(up)[1]; a0, u0 = J[ha] - J[fo], J[fo] - J[up]; own = Rh @ unit(a0); want = unit(wrist - S0 - A(*getattr(self, "low", (0, .10, -.12)))); ang = math.degrees(math.acos(np.clip(own @ want, -1, 1))); lim = self.loose; go = lim * math.tanh(ang / lim); ax = np.cross(own, want); d = rot(ax / max(np.linalg.norm(ax), 1e-9), go) @ own if ang > .01 else own
        swing = lambda p, q, R: (lambda n, c: R if np.linalg.norm(n) < 1e-8 else rot(unit(n), math.degrees(math.acos(np.clip(c, -1, 1)))) @ R)(np.cross(p, q), p @ q); Rf = swing(own, d, Rh); E = wrist - d * np.linalg.norm(a0); v = unit(E - S0 - A(0, .12, 0)); Ru = swing(Rf @ unit(u0), v, Rf); S = E - v * np.linalg.norm(u0); self.R[up] = Rc.T @ Ru; self.R[fo] = Ru.T @ Rf; self.R[ha] = Rf.T @ Rh; self.extra[up] = Rc.T @ (S - S0); return self

    def leg(self, s, ankle, toe=None, knee=None, up=(0, 0, 1)):
        """Put an ankle at a point; toe: direction of the foot, model space."""
        m = 1 if s == "l" else -1; toe = A(.25 * m, -1, 0) if toe is None else np.array(toe, float); Rb = self._limb(f"thigh_{s}", f"shin_{s}", f"foot_{s}", ankle, toe * 1.0 + A(0, 0, .15) if knee is None else knee); t0 = self.J[f"toe_{s}"] - self.J[f"foot_{s}"]; t0 = unit(t0 * A(1, 1, 0)); u = np.array(up, float); toe = unit(toe - u * (toe @ u)); Rf = np.stack([toe, u, np.cross(toe, u)], 1) @ np.stack([t0, A(0, 0, 1), np.cross(t0, A(0, 0, 1))], 1).T; self.R[f"foot_{s}"] = Rb.T @ Rf; return self

    def feet(self, l=None, r=None, turn=(12, 12)):
        """Plant both feet flat. l, r: (x, y) or (x, y, z) offsets of the ankles from rest."""
        for s, o, t in (("l", l, turn[0]), ("r", r, -turn[1])): o = A(0, 0, 0) if o is None else np.r_[o, 0][:3]; a = math.radians(t); self.leg(s, self.J[f"foot_{s}"] + o, A(math.sin(a), -math.cos(a), 0))
        return self

    def curl_axis(self, s, f):
        f0, b0, w0 = self.hand_axes(s); d = unit(self.J[f"{f}3_{s}"] - self.J[f"{f}0_{s}"])
        if f == "thumb": d = unit(self.J[f"{f}3_{s}"] - self.J[f"{f}1_{s}"]); up = unit(b0 * .75 + w0 * .66); return unit(np.cross(d, up)) * -1
        return unit(np.cross(d, b0)) * -1

    def finger(self, s, f, a, spread=0, roll=0):
        """Flex a digit's three joints by degrees toward the palm; spread fans it away from the middle finger."""
        ax = self.curl_axis(s, f); b0 = self.hand_axes(s)[1]; m = 1 if s == "l" else -1
        for i in range(3):
            R = rot(ax, a[i])
            if i == 0 and spread: R = rot(b0, spread * m * {"index": 1, "thumb": 1, "middle": .15, "ring": -.6, "pinky": -1}[f]) @ R
            if i == 0 and roll: R = R @ rot(unit(self.J[f"{f}1_{s}"] - self.J[f"{f}0_{s}"]), roll * m)
            self.R[f"{f}{i}_{s}"] = R
        return self

    def fingers(self, s, index=None, middle=None, ring=None, pinky=None, thumb=None, spread=0):
        for f, a in zip(("index", "middle", "ring", "pinky", "thumb"), (index, middle, ring, pinky, thumb)):
            if a is not None: self.finger(s, f, a, spread)
        return self

    def relax(self, s, k=1.0):
        """A hand hanging at ease: each finger a little more closed than the one before."""
        return self.fingers(s, (14 * k, 20 * k, 10 * k), (20 * k, 24 * k, 12 * k), (24 * k, 26 * k, 14 * k), (26 * k, 26 * k, 14 * k), (4 * k, 10 * k, 12 * k), -4)

    def wrap(self, s, dist, which=("index", "middle", "ring", "pinky"), limits=(85, 100, 65), start=(-12, 0, 0), flesh=.0078, spread=0, slack=0.0):
        """Close fingers joint by joint until their flesh meets the surface dist(p) = 0 (metres outside a held thing)."""
        k = self.body.size * getattr(self.body, "hand_scale", 1)
        for f in which:
            a = list(start); r = [flesh * k * q for q in ((1.15, 1.05, .92) if f != "pinky" else (1.0, .9, .8))]
            for i in range(3):
                b = f"{f}{i}_{s}"; seg = self.J[f"{f}{i + 1}_{s}"] - self.J[b]
                for q in np.arange(start[i], limits[i] + .1, 1.5):
                    a[i] = q; self.finger(s, f, a, spread); R, p = self.world(b); g = [dist(p + R @ seg * u) - r[i] for u in ((.45, .7, 1.0) if i < 2 else (.4, .75))]
                    if min(g) <= -slack: break
            self.finger(s, f, a, spread)
        return self

    def digit_ids(self, s, f, i, cap=70):
        key = f"_digit_{f}{i}_{s}"
        if not hasattr(self.body, key): w = self.body.W1[:, INDEX[f"{f}{i}_{s}"]]; ids = np.nonzero(w > (.80 if i == 0 else .36))[0]; setattr(self.body, key, ids[:: max(1, len(ids) // cap)])
        return getattr(self.body, key)

    def fit(self, s, dist, digits=("index", "middle", "ring", "pinky"), limits=(85, 100, 65), start=(-14, 0, 0), press=.0012, spread=0.0, step=4.0, lay=False):
        """Close digits joint by joint until their skin (not just their bones) presses on dist = 0. lay: rest the straight
        finger on the surface before bending the next joint, instead of wrapping segment by segment. Returns {digit: closest distance}."""
        out = {}; spread = spread if isinstance(spread, dict) else {f: spread for f in digits}; near = lambda f, i: min(min(map(dist, self.skin(self.digit_ids(s, f, j)))) for j in range(i, 3 if i == 2 or lay else i + 1))
        for f in digits:
            a = list(start); put = lambda: self.finger(s, f, a, spread.get(f, 0))
            for i in range(3):
                lo = hi = start[i]; a[i] = lo; put()
                if near(f, i) > -press:
                    while hi < limits[i]:
                        hi = min(hi + step, limits[i]); a[i] = hi; put()
                        if near(f, i) < -press: break
                        lo = hi
                    if lo != hi:
                        for _ in range(4): m = (lo + hi) / 2; a[i] = m; put(); lo, hi = (lo, m) if near(f, i) < -press else (m, hi)
                    a[i] = lo; put()
            out[f] = min(near(f, i) for i in range(3))
        return out

    def fit_thumb(self, s, dist, bases=range(-20, 41, 10), spreads=range(-30, 41, 10), press=.0012, prefer=None, **kw):
        """Find the thumb pose that lies closest along dist = 0 without going in: tries base bends and spreads, then closes it."""
        best = None
        for sp in spreads:
            for b in bases:
                self.finger(s, "thumb", (b, 0, 0), sp); d = [min(map(dist, self.skin(self.digit_ids(s, "thumb", i, 25)))) for i in range(3)]; deep = -min(min(d), 0); score = deep * 20 + sum(abs(q) for q in d) + .00012 * (abs(b) + abs(sp)) + (prefer(self) if prefer else 0)
                if best is None or score < best[0]: best = (score, b, sp)
        _, b, sp = best; self.fit(s, dist, ("thumb",), (b + .1, 40, 45), (b, -4, -4), press, sp, **kw); return b, sp

    def touch(self, s, f):
        """Distance helper: world position of a fingertip pad."""
        R, p = self.world(f"{f}2_{s}"); return p + R @ (self.J[f"{f}3_{s}"] - self.J[f"{f}2_{s}"]) * .7

    # face
    def eyes(self, target=None, yaw=0, pitch=0, lids=0.0):
        """Turn both eyes to a point (or angles relative to the head) and let the upper lids follow. lids: extra closing, degrees."""
        R, _ = self.world("head")
        for s in SIDES:
            if target is not None: d = R.T @ (np.array(target, float) - self.world(f"eye_{s}")[1]); yaw = math.degrees(math.atan2(d[0], -d[1])); pitch = math.degrees(math.atan2(-d[2], math.hypot(d[0], d[1])))
            y, p = np.clip(yaw, -32, 32), np.clip(pitch, -22, 28); self.set(f"eye_{s}", p, 0, y); self.extra[f"lid_{s}"] = p
        return self.lids(lids)

    def lids(self, close=0.0, left=0.0, right=0.0):
        """Upper lids: 0 rest, about 46 fully shut. They already follow the gaze."""
        for s, e in (("l", left), ("r", right)): self.set(f"lid_{s}", float(np.clip(self.extra.get(f"lid_{s}", 0) * .55 + close + e, -6, 47)))
        return self

    def face(self, sad=0.0, frown=0.0, raise_=0.0, jaw=0.0, smile=0.0, purse=0.0):
        """sad lifts the inner brows, frown draws them down and in, jaw opens in degrees, smile raises the mouth corners (negative: droop)."""
        for s, m in (("l", 1), ("r", -1)):
            b = f"brow_{s}"; self.set(b, 0, (13 * sad - 9 * frown) * m, 0); self.extra[b] = A(-(.0016 * sad + .0026 * frown) * m, -.0004 * frown, .0030 * raise_ + .0012 * sad - .0030 * frown)
            self.extra[f"mouth_{s}"] = A((.0030 * smile - .0040 * purse) * m, .0012 * smile - .0020 * purse, .0032 * smile)
        self.set("jaw", jaw); return self

    def locals(self):
        """{bone: (rotation, translation)} for keyframes."""
        out = {b: (self.R.get(b, np.eye(3)), self.extra[b] if b in self.extra and not np.isscalar(self.extra[b]) else None) for b in BONES}; out["hips"] = (self.r("hips"), self.at); return out

    def matrices(self):
        """4x4 skinning matrices of every bone."""
        G = np.zeros((len(BONES), 4, 4))
        for i, b in enumerate(BONES):
            L = np.eye(4); R = self.r(b); h = self.J[b]; t = self.at if b == "hips" else self.extra[b] if b in self.extra and not np.isscalar(self.extra[b]) else 0; L[:3, :3] = R; L[:3, 3] = h - R @ h + t; G[i] = L if PARENT[b] is None else G[INDEX[PARENT[b]]] @ L
        return G

    def skin(self, idx):
        """Posed positions of body vertices idx."""
        G = self.matrices(); q = np.c_[self.body.P1[idx], np.ones(len(idx))]; return np.einsum("nb,bij,nj->ni", self.body.W1[idx], G, q)[:, :3]

    def palm_ids(self, s, which="palm"):
        """Vertices of one hand: 'palm' (without the digits) or 'hand' (all of it)."""
        key = f"_{which}_{s}"
        if not hasattr(self.body, key): W = self.body.W1; h = W[:, INDEX[f"hand_{s}"]]; f = W[:, [INDEX[f"{x}{i}_{s}"] for x in FINGERS for i in range(3)]].sum(1); setattr(self.body, key, np.nonzero(h > .75 if which == "palm" else h + f > .8)[0])
        return getattr(self.body, key)

    def rest_hand(self, s, wrist, fingers, back, dist, way, elbow=None, which="palm", press=.0015, rounds=5, **kw):
        """Place a hand, then slide it along `way` until its flesh just presses on the surface dist = 0."""
        w = np.array(wrist, float); way = unit(np.array(way, float)); ids = self.palm_ids(s, which)
        cast = getattr(dist, "cast", None)
        for _ in range(rounds):
            self.arm(s, w, fingers, back, elbow, **kw); d = min((cast or dist)(p) for p in self.skin(ids)[::3])
            if d > 1: break
            w = w + way * float(np.clip(d + press, -.10, .30))
        self.arm(s, w, fingers, back, elbow, **kw); self.gap = min(dist(p) for p in self.skin(ids)); self.miss = np.linalg.norm(self.world(f"hand_{s}")[1] - w); return self

    def audit(self):
        """Joint angles that a person could not reach, for the preview log."""
        out = []
        for s in SIDES:
            f, b, w = self.hand_axes(s); a = unit(self.J[f"hand_{s}"] - self.J[f"fore_{s}"]); v = self.r(f"hand_{s}") @ f; v0 = f; bend = math.degrees(math.acos(np.clip(v @ v0, -1, 1)))
            if getattr(self, "tell", False): print(f"wrist_{s} bend {bend:.0f}", flush=True)
            if bend > 62: out.append(f"wrist_{s} {bend:.0f}")
            t = twist_about(self.r(f"fore_{s}"), a) + twist_about(self.r(f"hand_{s}"), a)
            if abs(t) > 100: out.append(f"forearm twist_{s} {t:.0f}")
        return out


def apply_pose(rig, pose):
    for b, (R, t) in pose.locals().items():
        p = rig.pose.bones.get(b)
        if p: p.rotation_quaternion = Matrix(R.tolist()).to_quaternion(); p.location = t if t is not None else (0, 0, 0)
    for b, (R, t) in getattr(pose, "props", {}).items():
        p = rig.pose.bones.get(b)
        if p: p.rotation_quaternion = Matrix(np.asarray(R).tolist()).to_quaternion(); p.location = t if t is not None else (0, 0, 0)
    bpy.context.view_layer.update(); return rig


FPS = 30


def clip(rig, name, seconds, fn, loop=False):
    """Bake fn(t in 0..1) -> Pose into a glTF action. A loop's last frame equals its first."""
    n = round(seconds * FPS); keys = {}; bad = {}; last = {}; poses = []
    for i in range(n + 1):
        pose = fn((i % n) / n if loop else i / n); poses.append((pose.locals(), getattr(pose, "props", {})))
        for a in pose.audit() + [f"{j} misses by mm {1000 * d:.0f}" for j, d in getattr(pose, "short", []) if d > .006]: j, v = a.rsplit(" ", 1); bad.setdefault(j, []).append((abs(float(v)), float(v), i / FPS))
    ride = {b for _, q in poses for b in q}
    for L, props in poses:
        # A prop that is not in use rests hidden inside the body.
        for b, (R, t) in list(L.items()) + [(b, props.get(b, (np.eye(3), (0, 0, 0)))) for b in sorted(ride)]:
            q = Matrix(np.asarray(R).tolist()).to_quaternion()
            if b in last and q.dot(last[b]) < 0: q.negate()
            last[b] = q; keys.setdefault(b, ([], []))[0].append(tuple(q)); keys[b][1].append(tuple(t) if t is not None else (0, 0, 0))
    act = bpy.data.actions.new(name); act.use_fake_user = True; rig.animation_data_create(); slot = act.slots.new("OBJECT", rig.name); rig.animation_data.action = act; rig.animation_data.action_slot = slot; frames = np.arange(n + 1, dtype=float)
    for b, (q, t) in keys.items():
        if b not in rig.pose.bones: continue
        q, t = np.array(q), np.array(t)
        for path, data, rest in (("rotation_quaternion", q, (1, 0, 0, 0)), ("location", t, (0, 0, 0))):
            # The game lays a clip over `idle`, so anything that any clip moves is keyed in all of them.
            if np.abs(data - rest).max() < 1e-6 and path == "location" and not (b == "hips" or b.startswith(("brow", "mouth", "prop", "weapon", "arm"))): continue
            still = np.abs(data - data[0]).max() < 1e-6; fr, d = (frames[[0, -1]], data[[0, -1]]) if still else (frames, data)
            for c in range(d.shape[1]):
                fc = act.fcurves.new(f'pose.bones["{b}"].{path}', index=c, action_group=b); fc.keyframe_points.add(len(fr)); fc.keyframe_points.foreach_set("co", np.stack([fr, d[:, c]], 1).ravel()); fc.keyframe_points.foreach_set("interpolation", [1] * len(fr)); fc.update()
    if bad: print(f"  {name}: check", {j: f"{max(v)[1]:.0f} at {max(v)[2]:.2f} s ({len(v)} frames)" for j, v in bad.items()}, flush=True)
    print(f"  clip {name} {seconds:.2f} s{' loop' if loop else ''}", flush=True); return act


def solid(objects, frame_of=None):
    """Signed distance to imported meshes (metres, negative inside), as a function of a point in their own space."""
    P, F, n = [], [], 0
    for o in objects:
        me = o.data; M = np.array(o.matrix_world if frame_of is None else frame_of.matrix_world.inverted() @ o.matrix_world); v = np.array([x.co for x in me.vertices]); P.append(v @ M[:3, :3].T + M[:3, 3]); F += [[i + n for i in p.vertices] for p in me.polygons]; n += len(v)
    P = np.concatenate(P); bvh = BVHTree.FromPolygons(P.tolist(), F)
    def dist(p):
        h = bvh.find_nearest(Vector(p))
        if h[0] is None: return 9.0
        d = np.array(p) - np.array(h[0]); return h[3] if d @ np.array(h[1]) >= 0 else -h[3]
    return dist


class Hold:
    """A hand's place and grip: wrist, orientation (columns: fingers, back) and finger rotations, in the space of `on` ('model' or a carried thing)."""

    def __init__(self, wrist, fingers, back, digits, on="model"): f = unit(A(*fingers)); b = A(*back); b = unit(b - f * (b @ f)); self.wrist, self.f, self.b, self.digits, self.on = A(*wrist), f, b, digits, on

    def moved(self, by=(0, 0, 0), R=None): R = np.eye(3) if R is None else R; return Hold(self.wrist + A(*by), R @ self.f, R @ self.b, self.digits, self.on)

    def seen(self, frames):
        """The same hold in model space. frames: {name: (R, t)}."""
        if self.on == "model": return self
        R, t = frames[self.on]; return Hold(R @ self.wrist + t, R @ self.f, R @ self.b, self.digits)


def blend_hold(a, b, k, arc=(0, 0, 0)):
    """Between two model-space holds; arc lifts the path in the middle."""
    if k <= 0: return a
    if k >= 1: return b
    M = lambda h: Matrix(np.stack([h.f, h.b, np.cross(h.f, h.b)], 1).tolist()).to_quaternion(); R = np.array(M(a).slerp(M(b), k).to_matrix()); q = {n: np.array(Matrix(a.digits[n].tolist()).to_quaternion().slerp(Matrix(b.digits[n].tolist()).to_quaternion(), k).to_matrix()) for n in a.digits}; return Hold(a.wrist + (b.wrist - a.wrist) * k + A(*arc) * math.sin(math.pi * k), R[:, 0], R[:, 1], q)


def digits_of(pose, s): return {f"{f}{i}": pose.r(f"{f}{i}_{s}").copy() for f in FINGERS for i in range(3)}


def put_hold(pose, s, h, elbow=None, share=.5, shrug=None):
    for n, R in h.digits.items(): pose.R[f"{n}_{s}"] = R
    return pose.arm(s, h.wrist, h.f, h.b, elbow, share, shrug)


# ---- grips: the whole hand solved at once against the real shape of what it holds ----
class Field:
    """Distance to the union of imported meshes (metres, negative inside) on a grid, inside box (lo, hi) in their own space.
    Each loose part is filled by itself, so parts buried in one another do not turn the inside out."""

    def __init__(self, objects, lo, hi, cell=.0016, also=()):
        self.lo, self.cell = A(*lo), cell; self.n = np.ceil((A(*hi) - self.lo) / cell).astype(int) + 1; full = np.zeros(self.n, bool); parts = []
        for o in objects if not isinstance(objects, tuple) else ():
            me = o.data; M = np.array(o.matrix_world); v = np.array([x.co for x in me.vertices]) @ M[:3, :3].T + M[:3, 3]; key = {}; root = np.array([key.setdefault(tuple(np.round(q, 5)), i) for i, q in enumerate(v)]); par = list(range(len(v)))
            def find(i):
                while par[i] != i: par[i] = par[par[i]]; i = par[i]
                return i
            for q in me.polygons:
                a = find(root[q.vertices[0]])
                for j in q.vertices[1:]: par[find(root[j])] = a
            groups = {}
            for q in me.polygons: groups.setdefault(find(root[q.vertices[0]]), []).append([int(root[j]) for j in q.vertices])
            parts += [(v, g) for g in groups.values()]
        if isinstance(objects, tuple): parts = [objects]
        parts += list(also)
        ax = [self.lo[k] + np.arange(self.n[k]) * cell + 1e-5 * (k + 1) for k in range(3)]
        for v, g in parts:
            ids = sorted({j for q in g for j in q}); a, b = v[ids].min(0), v[ids].max(0)
            if (b < self.lo).any() or (a > A(*hi)).any() or (b - a).min() < 2e-4: continue
            to = {j: i for i, j in enumerate(ids)}; bvh = BVHTree.FromPolygons(v[ids].tolist(), [[to[j] for j in q] for q in g]); vote = np.zeros(self.n, np.int8); r = [np.nonzero((ax[k] > a[k] - cell) & (ax[k] < b[k] + cell))[0] for k in range(3)]
            for k in range(3):
                i, j = [x for x in range(3) if x != k]; way = [0, 0, 0]; way[k] = 1; way = Vector(way)
                for m in r[i]:
                    for n in r[j]:
                        at = [0, 0, 0]; at[i], at[j], at[k] = ax[i][m], ax[j][n], a[k] - .01; hits = []; o = Vector(at)
                        for _ in range(24):
                            h = bvh.ray_cast(o, way)
                            if h[0] is None: break
                            hits.append(h[0][k]); o = h[0] + way * 2e-6
                        if len(hits) % 2: continue
                        for x, y in zip(hits[::2], hits[1::2]):
                            sl = [0, 0, 0]; sl[i], sl[j], sl[k] = m, n, (ax[k] > x) & (ax[k] < y); vote[tuple(sl)] += 1
            full |= vote >= 2
        self.volume = full.sum() * cell ** 3; out, inn = self._edt(full), self._edt(~full); self.d = (np.sqrt(out) - np.sqrt(inn) + np.where(full, .5, -.5)) * cell; self.d = np.where(np.isfinite(self.d), self.d, .2)

    @staticmethod
    def _edt(mask):
        f = np.where(mask, 0, 1e6).astype(np.float32)
        for k in range(3):
            f = np.moveaxis(f, k, -1); n = f.shape[-1]; x = np.arange(n, dtype=np.float32); q = (x[:, None] - x[None]) ** 2; sh = f.shape; g = f.reshape(-1, n); out = np.empty_like(g)
            for a in range(0, len(g), 2048): out[a:a + 2048] = (g[a:a + 2048, None, :] + q).min(-1)
            f = np.moveaxis(out.reshape(sh), -1, k)
        return f

    def __call__(self, P):
        """Interpolated distance at points (..., 3); outside the box the way back to it is added."""
        q = (np.asarray(P, float) - self.lo) / self.cell; c = np.clip(q, 0, self.n - 1.001); off = np.linalg.norm(q - c, axis=-1) * self.cell; i = c.astype(int); t = c - i; out = 0
        for a in range(2):
            for b in range(2):
                for e in range(2): out = out + self.d[i[..., 0] + a, i[..., 1] + b, i[..., 2] + e] * np.where(a, t[..., 0], 1 - t[..., 0]) * np.where(b, t[..., 1], 1 - t[..., 1]) * np.where(e, t[..., 2], 1 - t[..., 2])
        return out + off


def boxed(size, at=(0, 0, 0)):
    """A box as (vertices, faces) for Field."""
    x, y, z = A(*size) / 2; v = A(*at) + np.array([(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)]); return v, [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]


def rods(a, b, r, n=20):
    """A rod between two points as (vertices, faces) for Field."""
    a, b = A(*a), A(*b); u = unit(b - a); e = unit(np.cross(u, A(.3, .5, .8))); f = np.cross(u, e); c = [e * math.cos(2 * math.pi * i / n) * r + f * math.sin(2 * math.pi * i / n) * r for i in range(n)]; return np.array([a + q for q in c] + [b + q for q in c]), [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [list(range(n))[::-1], list(range(n, 2 * n))]


def rots(ax, deg):
    """A batch of rotations about one axis (degrees, any shape)."""
    t = np.radians(np.asarray(deg, float))[..., None, None]; x, y, z = ax; K = np.array([(0, -z, y), (z, 0, -x), (-y, x, 0)]); return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * (K @ K)


class Grip:
    """One hand of a body, ready to be fitted to things. 25 numbers describe it: wrist (3), turn (3), four fingers (knuckle, curl,
    spread, last joint) and the thumb (base, spread, roll, two bends) and the first joint's share."""
    LOW = A(*[-.09] * 3, -45, -45, -45, *([-12, 2, -10, -14] * 4), -25, -35, -30, -4, -4); HIGH = A(*[.09] * 3, 45, 45, 45, *([88, 104, 10, 14] * 4), 45, 45, 30, 50, 62); UNIT = A(*[.012] * 3, 9, 9, 9, *([12, 14, 4, 5] * 4), 12, 12, 10, 12, 14)
    EASE = A(0, 0, 0, 0, 0, 0, 22, 30, 0, 0, 28, 34, 0, 0, 32, 36, 0, 0, 34, 36, 0, 0, 8, 0, 0, 12, 14)

    def __init__(self, body, s, count=620):
        self.b, self.s = body, s; J = body.J; p = Pose(body); names = [f"hand_{s}"] + [f"{f}{i}_{s}" for f in FINGERS for i in range(3)]; W = body.W1[:, [INDEX[n] for n in names]]; ids = np.nonzero(W.sum(1) > .8)[0]; ids = ids[np.argsort(vnoise(body.P1[ids], 9000, 3))][:count * 2]; ids = np.sort(ids); ids = ids[:: max(1, len(ids) // count)]
        self.f0, self.b0, self.w0 = p.hand_axes(s); self.names = names; self.P = body.P1[ids] - J[names[0]]; W = W[ids]; self.W = W / W.sum(1, keepdims=True); self.top = self.W.argmax(1); N = body.N1[ids]; self.at = np.array([J[n] - J[names[0]] for n in names]); self.tip = {f: J[f"{f}3_{s}"] - J[f"{f}2_{s}"] for f in FINGERS}; self.axis = {f: p.curl_axis(s, f) for f in FINGERS}; self.m = 1 if s == "l" else -1; self.roll = unit(J[f"thumb1_{s}"] - J[f"thumb0_{s}"]); self.inside = np.zeros(len(ids), bool)
        for k, n in enumerate(names):
            in_ = -self.b0 if k == 0 else np.cross(self.axis[n[:-3]], unit(self.tip[n[:-3]] if n[-3] == "2" else self.at[k + 1] - self.at[k])); in_ = in_ if k == 0 or n.startswith("thumb") else (in_ if in_ @ -self.b0 > 0 else -in_)
            if n.startswith("thumb"): in_ = in_ if (rots(self.axis["thumb"], 20.0) @ unit(self.tip["thumb"]) - unit(self.tip["thumb"])) @ in_ > 0 else -in_
            self.inside |= (self.top == k) & (N @ in_ > .45)

    def digits(self, X):
        """Local rotations (n, 16, 3, 3) of the hand's joints for parameter rows X; entry 0 is unused."""
        n = len(X); R = np.tile(np.eye(3), (n, 16, 1, 1)); fan = {"index": 1, "middle": .15, "ring": -.6, "pinky": -1}
        for k, f in enumerate(FINGERS):
            i = 1 + 3 * k; ax = self.axis[f]
            if f == "thumb": a = X[:, 22:27]; R[:, i] = rots(self.b0, a[:, 1] * self.m) @ rots(ax, a[:, 0]) @ rots(self.roll, a[:, 2] * self.m); R[:, i + 1] = rots(ax, a[:, 3]); R[:, i + 2] = rots(ax, a[:, 4])
            else: j = 6 + 4 * ["index", "middle", "ring", "pinky"].index(f); a = X[:, j:j + 4]; R[:, i] = rots(self.b0, a[:, 2] * self.m) @ rots(ax, a[:, 0]); R[:, i + 1] = rots(ax, a[:, 1]); R[:, i + 2] = rots(ax, np.clip(a[:, 1] * .56 + a[:, 3], -4, 68))
        return R

    def frame(self, X, base):
        """Hand rotation and wrist for rows X around a base (wrist, fingers, back)."""
        w, f, b = base; f = unit(A(*f)); b = A(*b); b = unit(b - f * (b @ f)); R0 = np.stack([f, b, np.cross(f, b)], 1) @ np.stack([self.f0, self.b0, np.cross(self.f0, self.b0)], 1).T; T = rots(A(1, 0, 0), X[:, 3]) @ rots(A(0, 1, 0), X[:, 4]) @ rots(A(0, 0, 1), X[:, 5]); return T @ R0, A(*w) + X[:, :3]

    def skin(self, X, base):
        """Skin points (n, points, 3) and joints: rotations and places (n, 16, ...), pads (n, 5, 3)."""
        L = self.digits(X); Rh, w = self.frame(X, base); n = len(X); R = np.empty((n, 16, 3, 3)); T = np.empty((n, 16, 3)); R[:, 0], T[:, 0] = Rh, w
        for k in range(1, 16): q = 0 if (k - 1) % 3 == 0 else k - 1; R[:, k] = R[:, q] @ L[:, k]; T[:, k] = T[:, q] + (R[:, q] @ (self.at[k] - self.at[q]))
        off = T - np.einsum("nkij,kj->nki", R, self.at); G = np.einsum("pk,nkij->npij", self.W, R); P = np.einsum("npij,pj->npi", G, self.P) + np.einsum("pk,nki->npi", self.W, off); pad = np.stack([T[:, 3 + 3 * k] + R[:, 3 + 3 * k] @ (self.tip[f] * .66) for k, f in enumerate(FINGERS)], 1); return P, R, T, pad

    def solve(self, field, wrist, fingers, back, name="", on="model", **kw):
        """`fit`, remembered on disk: the same hand, thing and wishes give the same answer without the search."""
        import hashlib, inspect
        base = (wrist, fingers, back); show = {k: (np.round(v, 5).tolist() if isinstance(v, np.ndarray) else v) for k, v in kw.items()}; key = hashlib.sha1(field.d.astype(np.float32).tobytes() + np.round(self.P, 6).tobytes() + np.round(field.lo, 6).tobytes() + (repr((np.round(A(*wrist), 6).tolist(), np.round(A(*fingers), 6).tolist(), np.round(A(*back), 6).tolist(), sorted(show.items(), key=lambda q: q[0]))) + inspect.getsource(Grip.fit)).encode()).hexdigest()[:20]; path = os.path.join(CACHE, f"grip_{key}.npy")
        if os.path.exists(path): X = np.load(path); return self.hold(X, base, on), X, base
        h, X, base = self.fit(field, wrist, fingers, back, name=name, on=on, **kw); np.save(path, X); return h, X, base

    def fit(self, field, wrist, fingers, back, hold=("index", "middle", "ring", "pinky", "thumb"), palm=1.0, only=None, aim=None, pinch=None, off=.0004, keep=None, start=None, sway=1.0, free=None, tips=False, seeds=5, rounds=260, name="", on="model", straight=(), seed=3):
        """Fit the hand to field. hold: digits that must touch; tips: only their last joints. palm: how much the palm should touch.
        only: digits allowed to move (the rest stay as `keep`, a parameter row). aim: {digit: point} its pad goes to. straight: digits kept long.
        off: how far the skin stays outside (a glove's thickness). sway: how willingly the hand leaves the given place and turn."""
        base = (wrist, fingers, back); fi = ["index", "middle", "ring", "pinky"]; seg = {(k, i): np.nonzero((self.top == 1 + 3 * j + i) & self.inside)[0] for j, k in enumerate(FINGERS) for i in range(3)}; pal = np.nonzero((self.top == 0) & self.inside)[0]; free = np.ones(27, bool); X0 = np.array(self.EASE if start is None else start, float) if keep is None else np.array(keep, float); aim = {k: A(*v) for k, v in (aim or {}).items()}
        for f in straight: j = 6 + 4 * fi.index(f); X0[j:j + 4] = (10, 14, 0, 0)
        if only is not None:
            free[:] = False
            for f in only: free[(slice(22, 27) if f == "thumb" else slice(6 + 4 * fi.index(f), 10 + 4 * fi.index(f)))] = True
        idx = np.nonzero(free)[0]; U, lo, hi = self.UNIT[idx], self.LOW[idx], self.HIGH[idx]; scale = getattr(self.b, "size", 1.0); wide = .0172 * scale; segs = [((k, i), (1.0, .8, 1.1)[i]) for k in hold for i in ((2,) if tips else (0, 1, 2) if k != "thumb" else (1, 2))]

        def cost(Z, full=False):
            Y = np.clip(Z, lo, hi); X = np.tile(X0, (len(Z), 1)); X[:, idx] = Y; P, R, T, pad = self.skin(X, base); D = field(P) - off; deep = np.clip(-D - .0006, 0, .05); c = (deep ** 2).sum(1) * 2.2e5 / D.shape[1] * 100 + deep.max(1) * 900 + (((Z - Y) / U) ** 2).sum(1) * 3; e = np.abs(D)
            for (k, i), w in segs:
                q = seg[(k, i)]
                if len(q): m = max(2, len(q) // 3); c = c + w * 2.4 * np.clip(np.partition(e[:, q], m - 1, 1)[:, :m].mean(1) / .010, 0, 6)
            if palm: m = max(3, len(pal) // 3); c = c + palm * 7 * np.clip(np.partition(e[:, pal], m - 1, 1)[:, :m].mean(1) / .010, 0, 6)
            for k, v in aim.items(): c = c + 5 * np.linalg.norm(pad[:, FINGERS.index(k)] - v, axis=1) / .008
            if pinch is not None: a = [FINGERS.index(f) for f in hold if f != "thumb"][:2]; c = c + 6 * np.linalg.norm((pad[:, a].mean(1) + pad[:, FINGERS.index("thumb")]) / 2 - A(*pinch), axis=1) / .006
            if only is None: c = c + (((X[:, :3] / .055) ** 2).sum(1) * 2.2 + ((X[:, 3:6] / 26) ** 2).sum(1) * 2.0) / sway
            for f in range(4):       # fingers side by side, sharing the work, never through one another
                j = 6 + 4 * f; c = c + (X[:, j + 2] / 9) ** 2 * .35 + (X[:, j + 3] / 12) ** 2 * .5
                if fi[f] in straight: c = c + ((X[:, j + 1] - 12) / 14) ** 2 * 1.5
                elif fi[f] not in hold and only is None: c = c + (((X[:, j:j + 2] - X0[j:j + 2]) / 16) ** 2).sum(1) * .8
                if f < 3 and fi[f] not in straight: c = c + (((X[:, j:j + 2] - X[:, j + 4:j + 6]) / 30) ** 2).sum(1) * .45
                if f < 3:
                    a, b = FINGERS.index(fi[f]), FINGERS.index(fi[f + 1])
                    for x, y in ((T[:, 2 + 3 * a], T[:, 2 + 3 * b]), (T[:, 3 + 3 * a], T[:, 3 + 3 * b]), (pad[:, a], pad[:, b])): c = c + np.clip(wide * .92 - np.linalg.norm(x - y, axis=1), 0, .02) / .003
            t = X[:, 22:27]; c = c + ((t[:, 0] - 8) / 30) ** 2 * .4 + (t[:, 1] / 30) ** 2 * .4 + (t[:, 2] / 18) ** 2 * .6 + ((t[:, 4] - t[:, 3] - 6) / 28) ** 2 * .4; th = FINGERS.index("thumb")
            for f in fi:
                a = FINGERS.index(f)
                for x in (T[:, 2 + 3 * a], T[:, 3 + 3 * a], pad[:, a], (T[:, 2 + 3 * a] + T[:, 3 + 3 * a]) / 2):
                    for y in (pad[:, th], T[:, 3 + 3 * th]): c = c + np.clip(wide * .98 - np.linalg.norm(x - y, axis=1), 0, .02) / .003
            return (c, D, X) if full else c

        n = len(idx); lam = 18 + int(3 * math.log(n)) * 2; mu = lam // 2; wt = np.log(mu + .5) - np.log(np.arange(1, mu + 1)); wt /= wt.sum(); me = 1 / (wt ** 2).sum(); cs = (me + 2) / (n + me + 5); ds = 1 + cs + 2 * max(0, math.sqrt((me - 1) / (n + 1)) - 1); cc = (4 + me / n) / (n + 4 + 2 * me / n); c1 = 2 / ((n + 1.3) ** 2 + me); cm = min(1 - c1, 2 * (me - 2 + 1 / me) / ((n + 2) ** 2 + me)); chi = math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n)); best = (1e18, None)
        for sd in range(seeds):
            rng = np.random.default_rng(seed * 100 + sd); x = X0[idx] / U + (rng.normal(0, .9, n) if sd else 0); sg = .9; C = np.eye(n); ps = pc = np.zeros(n)
            for g in range(rounds):
                if g % 4 == 0: ev, V = np.linalg.eigh((C + C.T) / 2); sq = np.sqrt(np.clip(ev, 1e-12, None)); inv = V @ np.diag(1 / sq) @ V.T
                y = (rng.normal(0, 1, (lam, n)) * sq) @ V.T; z = x + sg * y; c = cost(z * U); o = np.argsort(c); yw = wt @ y[o[:mu]]; x = x + sg * yw; ps = (1 - cs) * ps + math.sqrt(cs * (2 - cs) * me) * (inv @ yw); hs = np.linalg.norm(ps) < (1.4 + 2 / (n + 1)) * chi * math.sqrt(1 - (1 - cs) ** (2 * g + 2)); pc = (1 - cc) * pc + hs * math.sqrt(cc * (2 - cc) * me) * yw; C = (1 - c1 - cm) * C + c1 * np.outer(pc, pc) + cm * (y[o[:mu]].T * wt) @ y[o[:mu]]; sg = min(sg * math.exp(cs / ds * (np.linalg.norm(ps) / chi - 1)), 2.0)
                if c[o[0]] < best[0]: best = (c[o[0]], z[o[0]] * U)
                if sg < .004: break
        c, D, X = cost(best[1][None], True); D = D[0]; X = X[0]; near = lambda q: round(1000 * float(np.sort(np.abs(D[q]))[: max(2, len(q) // 4)].mean()), 1) if len(q) else None
        print(f"  grip {name or self.s}: cost {c[0]:.1f}, deepest {1000 * min(D.min(), 0):.1f} mm, palm {near(pal)}, " + ", ".join(f"{k} {[near(seg[(k, i)]) for i in range(3)]}" for k in FINGERS if only is None or k in only) + (f", wrist moved {1000 * np.linalg.norm(X[:3]):.0f} mm turned {np.linalg.norm(X[3:6]):.0f}" if only is None else ""), flush=True); return self.hold(X, base, on), X, base

    def hold(self, X, base, on="model"):
        R, w = self.frame(X[None], base); L = self.digits(X[None])[0]; return Hold(w[0], R[0] @ self.f0, R[0] @ self.b0, {f"{f}{i}": L[1 + 3 * k + i] for k, f in enumerate(FINGERS) for i in range(3)}, on)


def steps(t, keys, ease=True):
    """Which two keys t lies between and how far: keys is a list of (time, value)."""
    if t <= keys[0][0]: return keys[0][1], keys[0][1], 0.0
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t <= t1: k = (t - t0) / max(t1 - t0, 1e-9); return a, b, (k * k * (3 - 2 * k) if ease else k)
    return keys[-1][1], keys[-1][1], 1.0


def track(t, keys): a, b, k = steps(t, keys); return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


def lerp_pose(a, b, k):
    """Blend two poses bone by bone."""
    out = a.copy(); k = float(np.clip(k, 0, 1)); out.at = a.at + (b.at - a.at) * k
    for n in set(a.R) | set(b.R): q = Matrix(a.r(n).tolist()).to_quaternion().slerp(Matrix(b.r(n).tolist()).to_quaternion(), k); out.R[n] = np.array(q.to_matrix())
    for n in set(a.extra) | set(b.extra): x, y = a.extra.get(n, 0), b.extra.get(n, 0); out.extra[n] = x + (y - x) * k
    return out


# ---- acting: motions every person can play ----
def wave(t, n=1, ph=0.0): return math.sin(2 * math.pi * (n * t + ph))


def rise(t, a, b): return float(ramp(np.array([t]), a, b)[0])


def turned(yaw=0, pitch=0, roll=0): return rot("z", yaw) @ rot("x", pitch) @ rot("y", roll)


class Motion:
    """Plays one person. Hands are solved once against the clothed body or the held thing and kept as holds on a bone or a prop, so
    they stay in contact while the rest of the body moves. girth: extra room (m) the clothes need beside the hips."""

    def __init__(self, rig, B, parts=(), girth=0.0, finish=None, stoop=0.0, quick=False):
        self.rig, self.B, self.girth, self.finish, self.stoop = rig, B, girth, finish or (lambda p, t: p), stoop; self.h, self.props = {}, {}; self.k = B.size; self.quick = dict(seeds=2, rounds=150) if quick else dict(seeds=5, rounds=300); ps = [q for q in parts if q.W is not None and not q.mat.startswith(("hair", "tex_mara_hair"))]
        if ps: off = np.r_[0, np.cumsum([len(q.P) for q in ps])]; self.V = np.concatenate([q.P for q in ps]); W = np.concatenate([np.pad(q.W, ((0, 0), (0, max(0, len(BONES) + 12 - q.W.shape[1])))) for q in ps]); X = W[:, len(BONES):].sum(1); W = W[:, :len(BONES)].copy(); W[:, INDEX["head"]] += X; self.VW = W / np.maximum(W.sum(1, keepdims=True), 1e-9); self.T = [tuple(f) for q, o in zip(ps, off) for f in (q.F + o).tolist()]; self.lead = self.VW.argmax(1)
        self.grips, self.always, self.elbows = {}, (), {}

    # contact
    def body_dist(self, p, s, way=None, only=None):
        """Distance to the posed, clothed person without the arm s."""
        G = p.matrices(); P = np.einsum("nb,bij,nj->ni", self.VW, G, np.c_[self.V, np.ones(len(self.V))])[:, :3]; own = {INDEX[b] for b in BONES if b.endswith("_" + s) and b.split("_")[0] not in ("thigh", "shin", "foot", "toe", "clavicle", "eye", "lid", "brow", "mouth")}; bad = np.isin(self.lead, list(own)) if only is None else ~np.isin(self.lead, [INDEX[b] for b in only]); F = [f for f in self.T if not bad[f[0]]]; bvh = BVHTree.FromPolygons(P.tolist(), F)
        def dist(q):
            h = bvh.find_nearest(Vector(q))
            if h[0] is None: return 9.0
            d = np.array(q) - np.array(h[0]); inside = d @ np.array(h[1]) < 0
            if inside and way is not None: g = bvh.ray_cast(Vector(np.array(q) - way * .12), Vector(way)); inside = g[0] is not None and g[3] < .12     # Hems and open edges face both ways: only what lies behind the surface is inside.
            return -h[3] if inside else h[3]
        def cast(q):
            """How far a point can travel along `way` before it touches (negative: it is already past the surface)."""
            o = Vector(np.array(q) - way * .20); w = Vector(way); far = 0.0
            for _ in range(12):
                g = bvh.ray_cast(o, w)
                if g[0] is None: return 9.0
                far += g[3]
                if g[1].dot(w) < -.05: return far - .20     # Only a surface that faces the hand stops it.
                o = g[0] + w * 1e-4; far += 1e-4
            return 9.0
        if way is not None: dist.cast = cast
        return dist

    def lay(self, name, s, p, on, wrist, f, b, way, elbow=None, curl=(-8, 0, 0), limits=(70, 60, 40), press=.0008, shrug=None, only=None):
        """Slide a hand along `way` onto the clothed body of pose p, let the fingers settle on it, and remember it on bone `on`."""
        dist = self.body_dist(p, s, unit(A(*way)), only); f, b = unit(A(*f)), A(*b); b = unit(b - f * (b @ f)); w = np.cross(f, b); digits = np.setdiff1d(p.palm_ids(s, "hand"), p.palm_ids(s))[::5]; best = None
        def settle(turn, spin):
            """One way of holding the hand: tilted back off the surface by `turn` degrees, rolled by `spin` about the fingers."""
            T = rot(f, spin) @ rot(w, turn); p.relax(s, .7); p.rest_hand(s, wrist, T @ f, T @ b, dist, way, elbow, press=press, shrug=shrug); p.fit(s, dist, lay=True, limits=limits, start=curl, spread={"index": 4, "middle": 1, "ring": -2, "pinky": -5}, press=press); p.fit_thumb(s, dist, press=press)
            d = np.array([dist(q) for q in p.skin(digits)]); deep = float(np.maximum(-d, 0).max()); near = float(np.clip([min(dist(q) for q in p.skin(p.digit_ids(s, g, 2, 25))) for g in FINGERS], 0, .06).mean()); bad = sum(abs(float(x.rsplit(" ", 1)[1])) for x in p.audit() if f"_{s} " in x); return max(deep - .003, 0) * 4 + near + .00025 * (abs(turn) + abs(spin)) + bad * .001, deep, near, turn, spin
        first = settle(0, 0)
        if first[1] > .004 or first[2] > .02:     # Fingers sunk in or left in the air: try other tilts and keep the best.
            tries = [first] + [settle(t_, r_) for t_ in (-12, 12, 24, 36, 48) for r_ in (-20, 0, 20)]; best = min(tries); settle(*best[3:]); first = best
        print(f"  settled {name}: fingers in by {1000 * first[1]:.0f} mm, tips off by {1000 * first[2]:.0f} mm, tilt {first[3]} roll {first[4]}", flush=True); R, o = p.world(on); w = p.world(f"hand_{s}"); f0, b0, _ = p.hand_axes(s); self.h[name] = Hold(R.T @ (w[1] - o), R.T @ w[0] @ f0, R.T @ w[0] @ b0, digits_of(p, s), on); print(f"  lay {name}: palm {1000 * p.gap:.1f} mm, off reach {1000 * p.miss:.0f} mm", flush=True); return p

    def grip(self, name, s, field, wrist, f, b, on, **kw):
        if s not in self.grips: self.grips[s] = Grip(self.B, s)
        self.h[name] = self.grips[s].solve(field, wrist, f, b, name=name, on=on, **{**self.quick, **kw})[0]; return self.h[name]

    # props ride on their own bones under the chest: at rest they are inside the body, out of sight
    def prop(self, name, at): self.props[name] = A(*at)

    def carry(self, p, name, R, t):
        """Put a prop at a model-space place in pose p."""
        Rc, pc = p.world("chest"); p.props = {**getattr(p, "props", {}), name: (Rc.T @ R, Rc.T @ (A(*t) - pc) - (self.props[name] - self.B.J["chest"]))}; p.frames = {**getattr(p, "frames", {}), name: (R, A(*t))}

    def hold(self, p, h):
        """A hold in model space for this pose; h: name, Hold or None for a hanging arm."""
        h = self.h[h] if isinstance(h, str) else h
        if h.on == "model": return h
        fr = getattr(p, "frames", {}); return h.seen({h.on: fr[h.on] if h.on in fr else p.world(h.on)})

    def hanging(self, p, s, t=0.0, swing=0.0, out=0.0, curl=1.0, bend=.985):
        """The arm at the side. swing: degrees forward."""
        m = 1 if s == "l" else -1; J = self.B.J; S = p.world(f"upper_{s}")[1]; L = np.linalg.norm(J[f"fore_{s}"] - J[f"upper_{s}"]) + np.linalg.norm(J[f"hand_{s}"] - J[f"fore_{s}"]); a = math.radians(swing); d = unit(A(m * (.115 + (self.girth + out) / L), -.05 - math.sin(a), -math.cos(a))); q = Pose(self.B).relax(s, curl); return Hold(S + d * L * (bend - .0006 * abs(swing)), d + A(-m * .16, -.20, 0), (m * .85, -.50, .05), digits_of(q, s))

    def arm(self, p, s, a, b=None, k=1.0, elbow=None, arc=(0, 0, 0), shrug=None, share=.5):
        m = 1 if s == "l" else -1; a = self.hold(p, a) if a is not None else self.hanging(p, s); b = a if b is None else self.hold(p, b); h = blend_hold(a, b, k, arc); put_hold(p, s, h, A(m * .30, .75, -.55) if elbow is None else elbow, share, shrug); p.short = getattr(p, "short", []) + [(f"hand_{s}", float(np.linalg.norm(p.world(f"hand_{s}")[1] - h.wrist)))]; return p

    def easiest(self, p, s, h, want=(0, 0, -1), last=None, shrug=None):
        """The elbow direction that asks least of the shoulder, forearm and wrist for a hold; `want` breaks ties, `last` keeps a sequence smooth."""
        m = 1 if s == "l" else -1; best = None; want = unit(A(*want))
        for z in np.linspace(-1, .5, 7):
            for a in np.linspace(0, 2 * math.pi, 16, endpoint=False):
                e = unit(A(math.cos(a) * math.sqrt(max(0, 1 - z * z)), math.sin(a) * math.sqrt(max(0, 1 - z * z)), z)); q = p.copy(); q.frames = getattr(p, "frames", {}); self.arm(q, s, h, elbow=e, shrug=shrug); bad = sum(abs(float(x.rsplit(" ", 1)[1])) for x in q.audit() if f"_{s} " in x); c = bad + 14 * (1 - e @ want) + (0 if last is None else 40 * (1 - e @ last))
                if best is None or c < best[0]: best = (c, e, bad)
        self.asks = best[0]; return best[1]

    # stance
    def stand(self, t=0.0, secs=6.0, lean=0.0, side=0.0, turn=0.0, weight=.6, sway=1.0, nod=0.0, tilt=0.0, look=0.0, feet=((.012, 0), (-.010, .020)), out=(12, 15), drop=.012):
        n = max(1, round(secs / 3.7)); b = wave(t, n); s1 = wave(t, 1, .1) * sway; p = Pose(self.B); k = self.k; p.at = A(weight * .022 + .009 * s1, .004 * wave(t, 1, .37) * sway, -drop - .0022 * wave(t, 2, .2) * sway) * k; st = self.stoop; p.spine(lean + st - .5 * b, side - weight * 1.6 - .5 * s1, turn + .8 * wave(t, 1, .6) * sway, (.10, .22, .32, .36)); p.set("hips", (lean + st) * .10, weight * 2.4 + .7 * s1, turn * .15); p.footing = [A(*f, 0) * k if len(f) == 2 else A(*f) * k for f in feet] + [out]; p.feet(*p.footing)
        for s, m in (("l", 1), ("r", -1)): p.set(f"clavicle_{s}", 0, -(.8 * b) * m, 0)
        p.head(nod - st * .85 - lean * .5 + .5 * b, tilt + .8 * wave(t, 1, .8) * sway, look + 1.2 * wave(t, 1, .45) * sway); p.t = t; return p

    def both_hang(self, p, t, k=1.0): return [self.arm(p, s, self.hanging(p, s, t, 2.0 * wave(t, 1, q) + 3, curl=k)) for s, q in (("l", .2), ("r", .55))]

    def speech(self, p, t, secs, seed=0, amp=1.0, **mood):
        """Small mouth shapes at speaking pace, with pauses between phrases. Periodic over the clip."""
        r = np.random.RandomState(seed + 11); f = max(6, round(secs * 4.2)); env = np.clip(.62 + .6 * wave(t, max(1, round(secs / 2.6)), r.rand()) + .35 * wave(t, max(2, round(secs / 1.6)), r.rand()), 0, 1); a = (.5 + .5 * wave(t, f, .2 + .12 * wave(t, 3))) * (.65 + .35 * wave(t, round(f * .37), .4)); o = .5 + .5 * wave(t, round(f * .5), r.rand()); jaw = env * (1.2 + 6.2 * a) * amp; m = dict(sad=.2, frown=.1, raise_=.0); m.update(mood); m["raise_"] = m["raise_"] + .8 * env * max(0, wave(t, max(2, round(secs / 1.9)), r.rand())) ** 3; return p.face(jaw=jaw, purse=env * .75 * (1 - a) * o * amp, smile=m.pop("smile", 0) + env * .35 * (1 - o) * amp, **m), env

    def blinks(self, p, t, secs, lids=6.0, seed=0):
        r = np.random.RandomState(seed + 3); n = max(1, round(secs / 3.6)); at = [(i + .25 + .5 * r.rand()) / n for i in range(n)]; c = max(max(0.0, 1 - abs(t - a) * secs / .13) for a in at); return p.lids(lids + (45 - lids) * min(1, c * 1.4))

    def make(self, name, secs, fn, loop=False, lids=6.0, seed=None):
        seed = sum(map(ord, name)) if seed is None else seed; secs = round(secs * FPS) / FPS
        def one(t):
            p = fn(t)
            for n, at in getattr(self, "stow", {}).items():
                if n not in getattr(p, "props", {}): R, o = p.world("hips"); self.carry(p, n, R, o + R @ (at - self.B.J["hips"]))
            p.props = {**{n: (np.eye(3), (0, 0, 0)) for n in self.always + tuple(self.props)}, **getattr(p, "props", {})}; q = getattr(p, "shut", None); self.blinks(p, t, secs, getattr(p, "tired", lids), seed) if q is None else p.lids(q); return self.finish(p, t)
        return clip(self.rig, name, secs, one, loop)

    # motions
    def idle(self, t, secs=6.0, **kw): p = self.stand(t, secs, **kw); self.both_hang(p, t); p.eyes(yaw=5 * wave(t, 1, .3) + 2 * wave(t, 2, .7), pitch=2 + 2 * wave(t, 1, .05)); return p.face(sad=.25, jaw=.4)

    def walk(self, t, cycle=1.10, speed=1.2, lift=.055, arms=20, hold=None, bounce=.016, lean=3, wide=.0):
        """In place at `speed` metres a second, planted feet sliding back under the body at exactly that pace."""
        k = self.k; J = self.B.J; p = Pose(self.B); span = speed * cycle; st = .60; lean = lean + self.stoop; p.at = A(.014 * wave(t, 1, .80), .0, -(.020 + .030 * min(1, span / 1.3)) - bounce * wave(t, 2, .20 + .25)) * k; yaw = 6 * wave(t, 1, .02); p.set("hips", lean * .15, 2.4 * wave(t, 1, .77), yaw); p.set("spine1", lean * .2, -1.2 * wave(t, 1, .77), -yaw * .5); p.set("spine2", lean * .3, -1.0 * wave(t, 1, .77), -yaw * .7); p.set("chest", lean * .35, 0, -yaw * .75); p.head(-lean * .9 + .8 * wave(t, 2, .4), 0, yaw * .8 * .55)
        for s, ph in (("l", 0.0), ("r", .5)):
            u = (t + ph) % 1; an, toe = J[f"foot_{s}"], J[f"toe_{s}"]; ball = A(an[0], toe[1] + .012 * k, 0); heel = A(an[0], an[1] + .035 * k, 0); front = -span * st / 2; m = 1 if s == "l" else -1
            if u < st:
                y = front + span * u; q = u / st; pitch = -17 * (1 - ramp(np.array([q]), 0, .16)[0]) + 34 * float(ramp(np.array([q]), .62, 1.0)[0]) ** 1.3; z = 0.0
            else:
                q = (u - st) / (1 - st); e = q * q * (3 - 2 * q); y = -front + (2 * front) * (e * .86 + q * .14); pitch = 34 * (1 - min(1, q / .45)) ** 1.2 + 14 * math.sin(math.pi * min(1, q / .6)) * .7 - 17 * float(ramp(np.array([q]), .55, 1.0)[0]); z = lift * k * math.sin(math.pi * min(1, q * 1.04)) ** 1.1
            R = rot("x", pitch); piv = ball if pitch > 0 else heel; a = piv + R @ (an - piv) + A(-wide * m - .010 * m * k, y, z); d = R @ A(.10 * m, -1, 0); p.leg(s, a, d, knee=A(.06 * m, -1, .1), up=R @ A(0, 0, 1)); bend = float(np.clip(pitch, 0, 30)) if u < st else 30 * max(0, 1 - (u - st) / .10); p.set(f"toe_{s}", -bend * .9)
        for s, ph in (("l", .5), ("r", 0.0)):
            if hold and s in hold: self.arm(p, s, hold[s])
            else: sw = arms * wave(t, 1, ph + .25 - .02); self.arm(p, s, self.hanging(p, s, t, 4 + sw, .012, 1.2, .982 - .0011 * max(0, sw)))
        p.t = t; p.eyes(pitch=3); return p.face(sad=.15, jaw=.5)

    def talk(self, t, secs, kind="a", mood=None):
        """a: one hand explains, then lets go. b: quieter, the hands meet low in front."""
        mood = mood or {}; p = self.stand(t, secs, lean=3 if kind == "a" else 1, weight=.5 if kind == "a" else -.5, nod=2.2 * wave(t, 3, .1) + 1.2 * wave(t, 7), tilt=2 * wave(t, 2, .3), look=4 * wave(t, 1, .2)); _, env = self.speech(p, t, secs, 1 if kind == "a" else 5, **mood); c, R = p.world("chest")[1], p.world("chest")[0]; k = self.k; z = c[2]
        if kind == "a":
            up = rise(t, .03, .16) * (1 - rise(t, .74, .92)); beat = env * .022 * wave(t, 5, .1); q = Pose(self.B).fingers("r", (6, 18, 10), (12, 24, 12), (20, 30, 16), (24, 32, 16), (0, 8, 8), 6); h = Hold(A(-.205 - .02 * wave(t, 2), -.300 - .035 * wave(t, 2, .2), z - .115 + beat) * A(k, k, 1), (.42 + .15 * wave(t, 2, .4), -.88, .16 + beat * 4), (-.62 + .2 * wave(t, 2), .10, .70), digits_of(q, "r")); self.arm(p, "r", None, h, up, arc=(-.02, -.05, 0)); self.arm(p, "l", self.hanging(p, "l", t, 4))
        else:
            for s in SIDES if "low_l" in self.h else ():
                if "low_" + s not in self.elbows: self.elbows["low_" + s] = self.easiest(p, s, "low_" + s, (.5 if s == "l" else -.5, .75, -.55))
                self.arm(p, s, "low_" + s, elbow=self.elbows["low_" + s])
            for s in SIDES if "low_l" not in self.h else (): self.arm(p, s, self.hanging(p, s, t, 4))
        p.eyes(yaw=6 * wave(t, 2, .5), pitch=2 + 3 * max(0, wave(t, 1, .4))); return p

    def set_huddle(self):
        """Arms wrapped round oneself, and hands folded low in front."""
        k = self.k; p = self.stand(lean=6, nod=6, weight=0); r0 = p.world("fore_r")[1]; p.arm("l", r0 + A(.140, -.165, -.030) * k, (-.95, .12, -.12), (.10, -1, .10), A(.55, -.25, -1), shrug=(6, 6)); u = p.world("upper_l"); f = p.world("fore_l"); at = u[1] * .46 + f[1] * .54;     # The left arm is already across when the right hand takes hold of it.
        self.lay("wrap_r", "r", p, "chest", at + A(-.075, -.150, -.045) * k, (.90, .18, .36), (-.10, -1, .15), (.25, 1, 0), A(-.5, -.3, -1)); u, f = p.world("upper_r"), p.world("fore_r"); at = f[1] + A(.02, 0, -.035) * k
        q = p.copy(); self.lay("wrap_l", "l", q, "chest", at + A(.120, -.130, .0) * k, (-.95, .12, -.12), (.10, -1, .10), (-.15, 1, 0), A(.6, -.2, -1)); p = self.stand(weight=0); h = p.world("hips")[1]; y = -.20 * k - self.girth; low = Hold((-.045 * k, h[1] + y, h[2] + .045 * k), (.70, -.12, -.70), (-.36, -.88, -.25), digits_of(Pose(self.B).fingers("r", (34, 40, 22), (38, 44, 24), (40, 46, 24), (42, 46, 24), (10, 14, 14)), "r")); self.h["low_r"] = low; self.h["low_l"] = Hold((.055 * k, h[1] + y - .030 * k, h[2] + .040 * k), (-.70, -.10, -.70), (.36, -.88, -.25), digits_of(Pose(self.B).fingers("l", (30, 34, 18), (34, 38, 20), (38, 40, 20), (40, 40, 20), (4, 10, 10)), "l"))

    def huddle(self, t, secs=7.0):
        p = self.stand(t, secs, lean=7, side=1.5 * wave(t, 1, .2), nod=9 + 2 * wave(t, 1, .6), look=12 * wave(t, 1, .1), sway=1.5, weight=.35); [self.arm(p, s, "wrap_" + s, elbow=A(.55 * m, -.25, -1), shrug=(6 + 1.2 * wave(t, 2), 6)) for s, m in (("l", 1), ("r", -1))]; p.eyes(yaw=14 * wave(t, 1, .16), pitch=6); return p.face(sad=.8, jaw=.5, smile=-.2)

    def look_back(self, t, secs=3.4, far=1.0):
        a = rise(t, .06, .32) * (1 - rise(t, .70, .96)); p = self.stand(t, secs, lean=2, turn=26 * a * far, weight=.6 - .9 * a, look=48 * a * far, tilt=-4 * a, nod=-1 * a); self.both_hang(p, t); p.eyes(yaw=20 * (rise(t, 0, .10) * (1 - rise(t, .14, .34)) - rise(t, .64, .72) * (1 - rise(t, .78, .96))), pitch=2); return p.face(sad=.6 * a + .2, raise_=.5 * a, jaw=1.2 * a)

    def look_up(self, t, secs=4.0):
        a = rise(t, .05, .30) * (1 - rise(t, .78, 1.0)); p = self.stand(t, secs, lean=-7 * a, nod=-26 * a, look=6 * wave(t, 1) * a, drop=.010); self.both_hang(p, t); p.eyes(pitch=-14 * a, yaw=5 * wave(t, 2) * a); return p.face(sad=.7 * a + .2, raise_=.9 * a, jaw=.6 + 3.5 * a)

    def seat(self, t, secs=6.0, seat=.45, lean=6, nod=4, spread=.09, reach=.40, **kw):
        k = self.k; J = self.B.J; p = Pose(self.B); p.at = A(.004 * wave(t, 1), 0, seat + .098 * k + self.girth * .4 + self.B.lift * .3) - J["hips"] * A(0, 1, 1); b = wave(t, max(1, round(secs / 3.8))); st = self.stoop; p.spine(lean + st - .6 * b, 0, 0, (.05, .3, .33, .32)); p.set("hips", -4, 0, 0); p.head(nod - st * .7 - lean * .6, .8 * wave(t, 1, .3), 2.5 * wave(t, 1, .1))
        for s, m in (("l", 1), ("r", -1)): p.leg(s, A(m * (spread + .045) * k, -reach * k, J[f"foot_{s}"][2]), A(.14 * m, -1, 0), A(.12 * m, -1, .55))
        return p

    def sit(self, t, secs=6.0, seat=.45):
        p = self.seat(t, secs, seat)
        if "lap_l" not in self.h:
            q = self.seat(0, secs, seat)
            for s, m in (("l", 1), ("r", -1)): kn, hp = q.world(f"shin_{s}")[1], q.world(f"thigh_{s}")[1]; at = hp + (kn - hp) * .52; self.lay("lap_" + s, s, q, f"thigh_{s}", at + A(-.015 * m, .055, .14) * self.k, (-.34 * m, -.92, -.10), (.10 * m, .0, 1), (0, 0, -1), A(.7 * m, .5, -.35), only=("thigh_l", "thigh_r", "shin_l", "shin_r"))
        for s, m in (("l", 1), ("r", -1)): self.arm(p, s, "lap_" + s, elbow=A(.7 * m, .5, -.35))
        p.eyes(yaw=6 * wave(t, 1, .4), pitch=9); return p.face(sad=.4, jaw=.4)

    def lying(self, t=0.0, secs=7.0, turn=14, side=1):
        """Asleep on the back on z = 0, head toward +Y, the middle of the body over the origin."""
        k = self.k; J = self.B.J; p = Pose(self.B); b = wave(t, 1 if secs < 5 else 2); H = (self.B.P1[:, 2].max() - self.B.lift); back = self.B.P1[(np.abs(self.B.P1[:, 0]) < .1 * k) & (np.abs(self.B.P1[:, 2] - J["hips"][2] - .02) < .08 * k), 1].max() - J["hips"][1]; p.at = A(0, J["hips"][2] - self.B.lift - H / 2, back + self.girth * .5 + .008) - J["hips"]; p.set("hips", R=rot("x", -90)); p.set("spine1", 1); p.set("spine2", 1.5 - .6 * b); p.set("chest", 1 - 1.0 * b); p.set("neck", 8); p.set("head", 7 + .4 * b, 4 * side, turn * side)
        for s, m in (("l", 1), ("r", -1)): p.set(f"thigh_{s}", -3 - (5 if m == side else 0), -5 * m, 9 * m); p.set(f"shin_{s}", 5 + (9 if m == side else 0)); p.set(f"foot_{s}", 26); p.relax(s, 1.3)
        return p

    def sleep(self, t, secs=7.0):
        p = self.lying(t, secs)
        if "belly" not in self.h: q = self.lying(0, secs); c = q.world("spine2")[1]; self.lay("belly", "r", q, "spine2", c + A(-.090, -.030, .30) * self.k, (.88, -.38, -.12), (0, .05, 1), (0, 0, -1), A(-1, .2, -.35))
        self.arm(p, "r", "belly", elbow=A(-1, .2, -.35)); S = p.world("upper_l")[1]; p.arm("l", S + A(.17 * self.k + self.girth, -.475 * self.k, -S[2] + .055 * self.k), (-.05, -.98, -.12), (.55, 0, .85), A(1, .1, -.1)); p.shut = 46.5; return p.face(jaw=1.5 + .5 * wave(t, 2))

    def wake(self, t, secs=3.4):
        """From `sleep` to sitting up on the bed, one hand lifted against the light."""
        a = self.sleep(0); g = getattr(self, "_up", None)
        if g is None:
            q = self.lying(); q.at = q.at + A(0, .02, .02) * self.k; q.R["hips"] = rot("x", -14); q.spine(0, 0, 0); q.set("hips", -14); q.set("spine1", 13); q.set("spine2", 13); q.set("chest", 9); q.head(4, 0, 0)
            for s, m in (("l", 1), ("r", -1)): q.set(f"thigh_{s}", -72, -4 * m, 10 * m); q.set(f"shin_{s}", 14); q.set(f"foot_{s}", 14)
            for s, m in (("l", 1), ("r", -1)): S = q.world(f"upper_{s}")[1]; q.arm(s, S + A(.10 * m, .24, -S[2] + .050) * A(self.k, self.k, 1), (.50 * m, .80, -.12), (.1 * m, .1, 1), A(.7 * m, .8, 0)); q.relax(s, .5)
            self._up = g = q
        R0 = lambda p: p.world("chest")[0]
        def at_brow(p, tip, near): h = p.world("head"); q = Pose(self.B).relax("r", .5); return Hold(h[1] + h[0] @ (A(-.095, near, .020) * self.k), h[0] @ unit(A(tip, -.10, 1)), h[0] @ unit(A(-.25, -1, .15)), digits_of(q, "r"))
        if getattr(self, "_brow", None) is None:
            best = None
            for tip in (.2, .5, .9, 1.5):
                for near in (-.20, -.24): e = self.easiest(g, "r", at_brow(g, tip, near), (-.5, -.3, -1)); best = min(best or (9e9,), (self.asks, tip, near, R0(g).T @ e), key=lambda x: x[0])
            self._brow = best; print(f"  brow: tip {best[1]} near {best[2]} asks {best[0]:.0f}", flush=True)
        _, tip, near, e1 = self._brow; e0 = R0(a).T @ unit(A(-1, .2, -.35)); k = rise(t, .10, .58); p = lerp_pose(a, g, k); lift = rise(t, .50, .74) * (1 - rise(t, .92, 1.0) * .12)
        self.arm(p, "r", "belly", at_brow(p, tip, near), lift, elbow=R0(p) @ unit(e0 * (1 - lift) + e1 * lift), arc=(0, -.05 * self.k, 0)); 
        for s in SIDES:     # Heels stay on the bed while the trunk comes up.
            low = max(a.world(f"foot_{s}")[1][2], .062 * self.k)
            for _ in range(5): f, h = p.world(f"foot_{s}")[1], p.world(f"thigh_{s}")[1]; p.R[f"thigh_{s}"] = rot("x", -math.degrees((low - f[2]) / np.linalg.norm(f - h))) @ p.r(f"thigh_{s}")
        p.eyes(yaw=8 * wave(t, 1) * k, pitch=4); p.shut = 46.5 - 39 * rise(t, .12, .30) + 20 * rise(t, .34, .37) * (1 - rise(t, .38, .43)); return p.face(sad=.8 * k, raise_=.4 * k, jaw=1.5 + 1.5 * k)

    def wake_glass(self, t, secs=4.0, glass=.42):
        """Standing, a hand raised and laid flat on a pane `glass` metres in front."""
        if "pane" not in self.h: q = self.stand(lean=4); z = q.world("head")[1][2] - .06 * self.k; d = lambda c: c[1] + glass; q.relax("r", .3); q.rest_hand("r", (-.10 * self.k, -glass + .05, z - .10 * self.k), (.10, -.05, 1), (-.05, 1, .05), d, (0, -1, 0), A(-.55, -.1, -1), press=.0006); q.fit("r", d, lay=True, limits=(30, 25, 20), start=(-12, -2, -2), spread={"index": 6, "middle": 2, "ring": -4, "pinky": -9}, press=.0006); q.fit_thumb("r", d, press=.0006); w = q.world("hand_r"); f0, b0, _ = q.hand_axes("r"); self.h["pane"] = Hold(w[1], w[0] @ f0, w[0] @ b0, digits_of(q, "r")); print(f"  pane: palm {1000 * q.gap:.1f} mm, off reach {1000 * q.miss:.0f} mm", flush=True)
        a = rise(t, .10, .42); p = self.stand(t, secs, lean=4 * a, nod=-3 * a, tilt=5 * a); self.arm(p, "l", self.hanging(p, "l", t, 3)); self.arm(p, "r", None, "pane", a, elbow=A(-.55, -.1, -1), arc=(0, -.05, 0), shrug=(5 * a, 3 * a)); p.eyes(yaw=4 * wave(t, 2), pitch=2); return p.face(sad=1.0 * a, raise_=.5 * a, jaw=2 * a)


def film(name, rig, shots, size=(420, 640), columns=6, light="flat", samples=16, props=(), place=None):
    """Contact sheet of clips. shots: (clip, seconds, eye, target, fov[, bone]); eye and target are relative to the bone when one is given."""
    acts = bpy.data.actions; sc = bpy.context.scene; sc.render.fps = FPS; out = []
    def go(c, t):
        def f(): rig.animation_data.action = acts[c]; sc.frame_set(int(round(t * FPS))); bpy.context.view_layer.update(); place and place(rig, c, t); bpy.context.view_layer.update()
        return f
    for c, t, eye, at, fov, *bone in shots:
        go(c, t)(); o = A(*rig.pose.bones[bone[0]].matrix.translation) if bone else A(0, 0, 0); out.append((tuple(A(*eye) + o), tuple(A(*at) + o), fov, go(c, t)))
    studio(name, rig, out, size, samples, light, columns, props)


def exported(rig, name):
    """Write the model with every clip, resting in its bind pose."""
    bpy.context.scene.render.fps = FPS
    rig.animation_data.action = None
    for b in rig.pose.bones: b.rotation_quaternion = (1, 0, 0, 0); b.location = (0, 0, 0)
    bpy.context.view_layer.update(); return hc.export(name, rig, animations=True)


def at_rest(rig):
    if rig.animation_data: rig.animation_data.action = None
    for b in rig.pose.bones: b.rotation_quaternion = (1, 0, 0, 0); b.location = (0, 0, 0); b.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def on_bone(parts, i, at):
    """Parts that ride one extra bone (index i among the extras), moved to its rest place."""
    for q in parts: q.P = q.P + A(*at); q.W = np.zeros((len(q.P), len(BONES) + i + 1)); q.W[:, len(BONES) + i] = 1
    return parts


def kept(name, make):
    """Finished parts from the last run when `reuse` is given (work on motion without redoing the cloth); otherwise made and saved."""
    path = os.path.join(CACHE, name + ".parts"); d = os.path.join(hc.ROOT, "assets", "textures", "people")
    if "reuse" in hc.ARGS and os.path.exists(path):
        parts, more = pickle.load(open(path, "rb"))
        for m in {q.mat for q in parts if q.mat.startswith("tex_")}:
            ims = [bpy.data.images.load(f) if os.path.exists(f) else None for f in (os.path.join(d, m + e + ".jpg") for e in ("_color", "_normal", "_orm"))]
            for i in ims[1:]:
                if i: i.colorspace_settings.name = "Non-Color"
            tex_material(m, *ims, rough=None if ims[2] else .07)
        return parts, more
    parts, more = make(); pickle.dump((parts, more), open(path, "wb")); return parts, more
