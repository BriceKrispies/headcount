"""The Matron (boss 2), her rescue cradle and her surgical screen.

python tools/blend.py assets_src/blender/matron.py [machines/matron machines/cradle machines/surgical_screen] [--preview]
python tools/blend.py assets_src/blender/matron.py scene [views...]        (all three from the reference camera; no export)

Everything is laid out in one "rotunda" frame: the reference camera stands at (0, 0, 1.65) looking +Y. Each model is then
moved to its own origin, so the rest pose of the three together reproduces reference 04.

The face mask is sculpted by code from the CC0 mesh "GEO-head_animation_realistic" (with its two sclera spheres as closed
eye domes) from Blender Studio's Human Base Meshes 1.4.1 bundle.
"""
import glob, json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import hc

V = Vector
UP = V((0, 0, 1))
SOURCE = os.environ.get("HC_HEADS") or next(iter(glob.glob(os.path.expanduser("~/tools/human-base-meshes/extracted/*/human_base_meshes_bundle.blend"))), "")

# ---- layout (rotunda frame) ----
ORIGIN = V((.10, 6.60, 7.00))                    # matron: ceiling ring centre
CRADLE_AT, CRADLE_YAW, CRADLE_SCALE = V((-1.02, 5.58, 0)), -38.0, 1.15
SCREEN_AT, SCREEN_YAW = V((2.40, 4.66, 0)), -27.0
FACE_AT, FACE_SCALE = V((-.77, 5.50, 3.14)), 7.75
FACE_PITCH, FACE_ROLL, FACE_YAW = 9.0, -12.0, -5.0
EYE = V((0, 0, 1.65))
REF_CAM = (tuple(EYE), (0, 5.0, 1.80), 79.8)


def rz(a): return Matrix.Rotation(math.radians(a), 3, "Z")


def screen_point(x, y, z): return SCREEN_AT + rz(SCREEN_YAW) @ V((x, y, z))


def cradle_point(x, y, z): return CRADLE_AT + rz(CRADLE_YAW) @ V((x, y, z)) * CRADLE_SCALE


# The screen's top rail where the hand takes it, and the front normal of that panel.
GRIP = screen_point(.12, 0, 2.41)
GRIP_N = rz(SCREEN_YAW) @ V((0, -1, 0))
GRIP_X = rz(SCREEN_YAW) @ V((1, 0, 0))


# ---- small helpers ----
def box(size, loc=(0, 0, 0), rot=(0, 0, 0), mat="cream_enamel", bevel=.004, taper=(1, 1), name="box"):
    return hc.box(size, loc, rot, mat, bevel if min(size) > .02 else 0, 1, name, taper)


def hose(points, r, mat="rubber_black", pitch=.95):
    """Corrugated hose: two samples a rib, ten sides."""
    pts = hc.smooth_path(points, 10); seg = [(b - a).length for a, b in zip(pts, pts[1:])]; cum = np.concatenate([[0], np.cumsum(seg)]); L = cum[-1]
    n = max(int(L / (r * pitch)), 6); fine = []
    for i in range(2 * n + 1):
        w = L * i / (2 * n); k = min(int(np.searchsorted(cum, w, "right")) - 1, len(seg) - 1); fine.append(pts[k].lerp(pts[k + 1], (w - cum[k]) / max(seg[k], 1e-6)))
    return hc.tube(fine, r, mat, 8 if r < .08 else 12, name="hose", radii=[1.0, .83] * n + [1.0], smooth=0)


def cyl(r, h, loc=(0, 0, 0), rot=(0, 0, 0), mat="brushed_steel", bevel=.003, sides=None):
    """hc.cyl with facets and bevels spent by size: only drums big enough to catch a highlight are bevelled."""
    auto = int(min(max(6 + r * 62, 6), 22)); sides = auto if sides is None else min(sides, max(auto, 8))
    return hc.cyl(r, h, loc, rot, mat, bevel if r >= .11 else 0, sides)


def bolts(positions, r=.006, h=.004, axis=(0, 0, 1), mat="gun_steel", name="bolts"):
    """Chamfered hex heads, twenty triangles each."""
    q = V((0, 0, 1)).rotation_difference(V(axis)).to_matrix().to_4x4(); bm = bmesh.new()
    for i, p in enumerate(positions):
        M = Matrix.Translation(p) @ q
        a, b = ([bm.verts.new(M @ V((r * k * math.cos(j * 1.0472 + i * .4), r * k * math.sin(j * 1.0472 + i * .4), z))) for j in range(6)] for k, z in ((1, 0), (.78, h)))
        for j in range(6): bm.faces.new((a[j], a[(j + 1) % 6], b[(j + 1) % 6], b[j]))
        bm.faces.new(b)
    return hc.from_bmesh(bm, name, mat)


def orient(o, at, d, roll=0.0):
    """Turn a part built along +Z so that +Z runs along d, then put its own origin at `at`."""
    q = V((0, 0, 1)).rotation_difference(V(d).normalized()).to_matrix().to_4x4()
    o.data.transform(Matrix.Translation(at) @ q @ Matrix.Rotation(math.radians(roll), 4, "Z")); return o


def frame(at, x, z):
    """Local frame with +X = x (the joint axis) and +Z as near z as x allows."""
    x = V(x).normalized(); z = V(z); z = (z - x * z.dot(x)).normalized(); y = z.cross(x)
    M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = V(at); return M


def place(parts, M):
    for p in parts: p.data.transform(M)
    return parts


def rod(a, b, r, mat="brushed_steel", sides=None, bevel=.004):
    a, b = V(a), V(b); return orient(cyl(r, (b - a).length, (0, 0, (b - a).length / 2), mat=mat, sides=sides, bevel=bevel), a, b - a)


def ring_of(r, wire, at, axis, mat="gun_steel", sides=8, n=40):
    n = int(min(max(9 + r * 17, 14 if .1 < r < .4 else 9), n)); sides = 4 if wire < .02 else min(sides, 6)
    o = hc.tube([(r * math.cos(i / n * 6.2832), r * math.sin(i / n * 6.2832), 0) for i in range(n)], wire, mat, sides, closed=True)
    return orient(o, at, axis)


def disc(at, axis, r, t, mat="gun_steel", sides=None, bevel=.008):
    return orient(cyl(r, t, mat=mat, sides=sides, bevel=bevel), at, axis)


def joint_drum(at, axis, r, w, nb=8):
    """A dark rotary joint: drum, two faces with a bearing ring, hub cap and bolt circle."""
    a = V(axis).normalized(); at = V(at); out = [disc(at, a, r * .82, w, "dark_steel")]
    for s in (-1, 1):
        f = at + a * s * w / 2
        out += [disc(f, a, r, w * .16, "gun_steel"), ring_of(r * .66, r * .055, f + a * s * w * .085, a), disc(f + a * s * w * .1, a, r * .36, w * .14, "brushed_steel", 24)]
        u = a.orthogonal().normalized(); v = a.cross(u)
        out.append(bolts([f + a * s * w * .08 + (u * math.cos(i / nb * 6.2832) + v * math.sin(i / nb * 6.2832)) * r * .84 for i in range(nb)], r * .07, r * .06, tuple(a * s), "brushed_steel"))
        out.append(bolts([f + a * s * w * .17], r * .13, r * .1, tuple(a * s)))
    return out


def piston(a, b, r, mat="brushed_steel"):
    """Hydraulic ram from eye to eye."""
    a, b = V(a), V(b); d = b - a; m = a + d * .55; side = d.orthogonal().normalized()
    out = [rod(a, m, r, "dark_steel"), rod(m - d * .02, b, r * .55, "chrome", 12), disc(m, d, r * 1.22, r * .9, "gun_steel", 20, .004), disc(a + d * .12, d, r * 1.16, r * .5, "brass", 20, .003)]
    for p in (a, b): out += [disc(p, side, r * 1.05, r * 2.1, "gun_steel", 16, .004), disc(p, side, r * .45, r * 2.45, "brushed_steel", 10, .002)]
    return out


def side_plate(pts, x0, x1, mat="cream_enamel", bevel=.022):
    """A plate whose outline is drawn in the local (y, z) side plane, spanning x0..x1."""
    o = hc.prism([(p[0], p[1]) for p in pts], x1 - x0, mat=mat, bevel=bevel, segments=1 if bevel < .02 else 2)
    o.data.transform(Matrix.Translation(((x0 + x1) / 2, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z")); return o


def segment(A, B, axis, w, h, rj, bend=1.0, piston_side=True, seed=0):
    """One arm link from pivot A to pivot B: drum at A, two worn cream shell plates over a dark spine, a ram on the back."""
    w, h, rj = w * 1.50, h * 1.46, rj * 1.22
    A, B = V(A), V(B); L = (B - A).length; M = frame(A, axis, B - A); parts = []
    # In the local frame the link runs from z=0 to z=L; +y is the belly side and -y the back, depending on `bend`.
    k = bend
    prof = [(k * h * .34, rj * .55), (k * h * .62, L * .22), (k * h * .50, L * .72), (k * h * .26, L - rj * .7), (-k * h * .28, L - rj * .7), (-k * h * .50, L * .70), (-k * h * .56, L * .30), (-k * h * .36, rj * .55)]
    for s in (-1, 1):
        x0, x1 = sorted((s * w * .24, s * w * .50)); parts.append(side_plate(prof, x0, x1))
        fx = s * w * .50
        hatch = [(k * h * .24, L * .30), (k * h * .30, L * .60), (-k * h * .24, L * .64), (-k * h * .28, L * .34)]
        parts.append(side_plate(hatch, *sorted((fx - s * .004, fx + s * .012)), "cream_enamel", .008))
        parts.append(bolts([V((fx + s * .012, p[0] * .78, L * .47 + (p[1] - L * .47) * .82)) for p in hatch], w * .028, w * .02, (s, 0, 0)))
        parts.append(bolts([V((fx, 0, L * .16)), V((fx, 0, L * .82))], w * .06, w * .035, (s, 0, 0), "brushed_steel"))
    parts.append(box((w * .46, h * .52, L - rj * 1.5), (0, 0, L / 2), mat="dark_steel", bevel=.02))
    for i in range(3): parts.append(box((w * .52, h * .60, .028), (0, 0, L * (.34 + .13 * i)), mat="gun_steel", bevel=.006))
    for s in (-1, 1):                                  # fork round the next drum
        x0, x1 = sorted((s * w * .34, s * w * .48))
        parts.append(side_plate([(h * .30, L - rj * 1.5), (h * .34, L), (h * .22, L + rj * .6), (-h * .22, L + rj * .6), (-h * .34, L), (-h * .30, L - rj * 1.5)], x0, x1, "dark_steel", .012))
    if piston_side:
        y = -k * h * .72
        parts += piston((0, y, L * .10), (0, y * .92, L * .80), w * .085)
        for z in (L * .10, L * .80): parts.append(box((w * .2, h * .34, w * .13), (0, y * .74, z), mat="gun_steel", bevel=.01))
        parts.append(hc.tube([(w * .2, y * .55, L * .02), (w * .26, y * 1.12, L * .3), (w * .24, y * 1.08, L * .65), (w * .16, y * .5, L * .97)], w * .032, "cable_black", 6, smooth=4))
    place(parts, M)
    return parts + joint_drum(A, axis, rj, w * 1.12)


# =====================================================================================================================
# Face
# =====================================================================================================================
AXIS_Y = -.02
MASK_Z = (.1625, .3520)
CRACK = [(.022, .352), (.031, .336), (.040, .322), (.0505, .305), (.0548, .290), (.0535, .274), (.0478, .262), (.0410, .247), (.0352, .229), (.0362, .212), (.0338, .197), (.0285, .183), (.0262, .171), (.0215, .1645)]
_head = {}


def head_source():
    """The base head as a ray-castable tree in its own frame (metres, front -Y)."""
    if "t" not in _head:
        names = ["GEO-head_animation_realistic", "GEO-head_animation_realistic.sclera.L", "GEO-head_animation_realistic.sclera.R"]
        with bpy.data.libraries.load(SOURCE) as (s, d): d.objects = list(names)
        for o in d.objects:
            bpy.context.scene.collection.objects.link(o)
            for m in o.modifiers:
                if m.type == "MULTIRES": m.levels = min(1, m.total_levels)
        dg = bpy.context.evaluated_depsgraph_get(); P, F = [], []; org = None
        for o in d.objects:
            e = o.evaluated_get(dg); me = e.to_mesh(); M = o.matrix_world
            if org is None: org = M.translation.copy()
            n = len(P); P += [M @ v.co - org for v in me.vertices]; F += [[n + i for i in q.vertices] for q in me.polygons]; e.to_mesh_clear()
        _head["t"] = BVHTree.FromPolygons(P, F)
        for o in list(d.objects): bpy.data.objects.remove(o)
    return _head["t"]


def blur(a, s):
    if s <= 0: return a
    n = int(s * 3) + 1; k = np.exp(-.5 * (np.arange(-n, n + 1) / s) ** 2); k /= k.sum()
    for ax in (0, 1):
        p = np.pad(a, [(n, n) if i == ax else (0, 0) for i in range(2)], mode="edge")
        a = np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), ax, p)
    return a


def g(x, s): return np.exp(-(x / s) ** 2)


def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def lid_line(ax):
    """Height of the lower lid's edge over |x|, and its window. The outer corner is drawn up."""
    u = (ax - .0318) / .0176
    z = .2775 - .0030 * np.clip(1 - u * u, -1, 1) + .0026 * np.clip(u, -.4, 1.3) ** 3
    return z, sm(1.2, .8, np.abs(u - .04)), u


def gape(u):
    """How far the heavy upper lid stands off the lower: she looks down through a slit."""
    return .0046 * np.clip(1 - (u - .05) ** 2, 0, 1) ** .8


def lip_curves(ax):
    """Upper edge, parting line and lower edge of the lips over |x|."""
    u = np.clip(ax / .0252, 0, 1)
    # A closed, kind smile: the corners are drawn well up.
    mid = .2050 + .0082 * u ** 2.1 - .0006 * g(u, .25)
    top = mid + (.0085 * (1 - u ** 2) ** .8 - .0018 * g(u, .18) + .0010 * g(u - .3, .16)) * (u < 1)
    bot = mid - .0100 * np.clip(1 - u ** 2, 0, 1) ** .62
    return top, mid, bot


def seg_dist(X, Z, line):
    d = np.full(X.shape, 9.0)
    for (x0, z0), (x1, z1) in zip(line, line[1:]):
        dx, dz = x1 - x0, z1 - z0; t = np.clip(((X - x0) * dx + (Z - z0) * dz) / (dx * dx + dz * dz), 0, 1)
        d = np.minimum(d, np.hypot(X - x0 - t * dx, Z - z0 - t * dz))
    return d


def crack_line():
    r = random.Random(7); out = []
    for (x0, z0), (x1, z1) in zip(CRACK, CRACK[1:]):
        for i in range(4):
            t = i / 4; j = 0 if i == 0 else r.uniform(-.0005, .0005); out.append((x0 + (x1 - x0) * t + j, z0 + (z1 - z0) * t))
    return out + [CRACK[-1]]


def sculpt_field():
    """Radius of the sculpted mask round a vertical axis, on a (z, angle) grid."""
    tree = head_source(); T = np.radians(np.linspace(-78, 78, 313)); Z = np.linspace(.150, .385, 336); R = np.full((len(Z), len(T)), np.nan)
    for i, t in enumerate(T):
        d = V((math.sin(t), -math.cos(t), 0))
        for j, z in enumerate(Z):
            o = V((0, AXIS_Y, z)) + d * .4; h = tree.ray_cast(o, -d, .41)
            if h[0]: R[j, i] = .4 - h[3]
    for j in range(len(Z)):
        ok = ~np.isnan(R[j]); R[j] = np.interp(np.arange(len(T)), np.nonzero(ok)[0], R[j][ok]) if ok.any() else .02
    R = (R + R[:, ::-1]) / 2
    TT, ZZ = np.meshgrid(T, Z); X = R * np.sin(TT); AX = np.abs(X)
    # ears would drag the cheeks outward
    soft = blur(R, 2.2); heavy = blur(R, 7.0); eye = blur(R, 5.0)
    keep = np.clip(g((AX) / .024, 1) * sm(.226, .236, ZZ) * sm(.285, .262, ZZ) + g(AX / .030, 1.4) * sm(.188, .196, ZZ) * sm(.224, .216, ZZ), 0, 1)
    wheavy = 1 - keep
    R = soft * (1 - wheavy * .75) + heavy * wheavy * .75
    # nostrils and nose tip keep their crispness
    nose = g(X / .022, 1) ** 2 * g((ZZ - .243) / .016, 1) ** 2; R = R * (1 - nose * .7) + blur(np.where(True, soft, soft), .1) * nose * .7
    we = g((AX - .0318) / .021, 1) ** 2 * g((ZZ - .279) / .0125, 1) ** 2; R = R * (1 - we) + eye * we

    # ---- eyes: heavy lids, open by a slit ----
    zl, win, u = lid_line(AX)
    R += .0023 * g((ZZ - .2815) / .0075, 1) * g((AX - .032) / .017, 1)            # upper lid dome
    open_ = gape(u); zu = zl + open_
    R += .0015 * g(ZZ - zu - .0024, .0022) * win                                  # the upper lid's margin
    R += .0008 * g(ZZ - zl + .0028, .0020) * win                                  # the lower's
    R -= .0075 * sm(-.0006, .0006, ZZ - zl) * sm(.0006, -.0006, ZZ - zu) * sm(0, .0016, open_) * win   # the socket seen between them
    R -= .0007 * g(ZZ - (.2902 + .0026 * np.clip(1 - u * u, 0, 1)), .0016) * sm(1.3, .7, np.abs(u))   # lid crease
    # ---- brows: two long smooth arches running into the nose ----
    zb = .2945 + .0078 * np.clip(1 - ((AX - .036) / .030) ** 2, -1, 1)
    bw = sm(.066, .050, AX) * sm(.006, .016, AX)
    R += .0019 * g(ZZ - zb - .0016, .0031) * bw
    R -= .0010 * g(ZZ - zb + .0048, .0032) * bw
    # ---- nose bridge ----
    R += .0010 * g(X, .0045) * sm(.245, .258, ZZ) * sm(.292, .272, ZZ)
    # ---- lips ----
    top, mid, bot = lip_curves(AX); inlip = sm(.0276, .0242, AX)
    R += .0021 * g(ZZ - (mid + top) / 2, .0027) * inlip
    R += .0027 * g(ZZ - (mid * .45 + bot * .55), .0030) * inlip * g(AX, .017)
    R -= .0015 * g(ZZ - mid, .00080) * inlip
    R += .0007 * g(ZZ - top - .0005, .0009) * inlip                              # vermilion border
    R -= .0009 * g(ZZ - bot + .0035, .0028) * g(AX, .016)
    R -= .0016 * g(AX - .0268, .0030) * g(ZZ - mid, .0034)                        # corner of the smile
    R += .0014 * g(AX - .036, .010) * g(ZZ - .222, .010)                          # the cheek it lifts
    R -= .0008 * g(X, .0030) * sm(.215, .219, ZZ) * sm(.232, .227, ZZ)            # philtrum
    # ---- chin ----
    R += .0022 * g(AX, .014) * g(ZZ - .176, .009)
    R = blur(R, .7)
    X = R * np.sin(TT)
    # ---- the crack ----
    cl = crack_line(); d = seg_dist(X, ZZ, cl)
    R -= .0013 * g(d, .0008) + .0003 * g(d, .004) * (X > seg_side(ZZ))
    return T, Z, R


def seg_side(Z):
    z = [p[1] for p in CRACK][::-1]; x = [p[0] for p in CRACK][::-1]; return np.interp(Z, z, x)


def mask_width(z):
    zs = [.1625, .1645, .168, .174, .182, .192, .205, .222, .242, .265, .290, .315, .335, .352]
    ws = [.0050, .0110, .0180, .0255, .0330, .0405, .0490, .0570, .0630, .0668, .0682, .0668, .0615, .0520]
    return np.interp(z, zs, ws)


def warp(p):
    """Idealise the proportions after sculpting: narrow nose, small mouth with lifted corners, tapered chin."""
    x, y, z = p[..., 0].copy(), p[..., 1].copy(), p[..., 2].copy(); ax = np.abs(x)
    nose = np.exp(-((z - .250) / .024) ** 4) * np.exp(-(ax / .0245) ** 4); x *= 1 - .20 * nose
    mouth = np.exp(-((z - .205) / .016) ** 2) * np.exp(-(ax / .040) ** 4); x *= 1 - .07 * mouth
    z += .0016 * g(ax - .021, .009) * g(z - .207, .011)
    y -= .0016 * g(ax, .012) * g(z - .244, .012)
    chin = g(z - .175, .022); x *= 1 - .07 * chin; z -= .0030 * g(ax, .022) * g(z - .168, .012)
    return np.stack([x, y, z], -1)


class Surface:
    def __init__(self):
        self.T, self.Z, self.R = sculpt_field()

    def raw(self, x, z):
        """Point of the sculpt at front-view (x, z), before the proportion warp."""
        j = np.clip((z - self.Z[0]) / (self.Z[1] - self.Z[0]), 0, len(self.Z) - 1.001); j0 = int(j); f = j - j0
        row = self.R[j0] * (1 - f) + self.R[j0 + 1] * f; xs = row * np.sin(self.T)
        lo, hi = np.argmin(xs), np.argmax(xs); t = np.interp(x, xs[lo:hi + 1], self.T[lo:hi + 1]); r = np.interp(t, self.T, row)
        return np.array([r * math.sin(t), AXIS_Y - r * math.cos(t), z])

    def at(self, x, z, lift=0.0):
        p = warp(self.raw(x, z)); p[1] -= lift; return V(p.tolist())


def grid_mesh(name, P, mat, flip=False, smooth=70, close=False):
    """Quad sheet from an (rows, cols, 3) array."""
    bm = bmesh.new(); rows = [[bm.verts.new(tuple(p)) for p in r] for r in P]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for i in range(n if close else n - 1):
            j = (i + 1) % n; q = (a[i], a[j], b[j], b[i])
            if len({tuple(v.co) for v in q}) < 3: continue
            bm.faces.new(q[::-1] if flip else q)
    me = bpy.data.meshes.new(name); bm.normal_update(); bm.to_mesh(me); bm.free(); me.materials.append(hc.material(mat))
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); me.shade_smooth()
    if smooth: me.set_sharp_from_angle(angle=math.radians(smooth))
    return o


def make_mask(S):
    NR, NC = 162, 97
    zd = np.linspace(MASK_Z[0], MASK_Z[1], 2000)                                     # rows crowd where the lids and lips are
    den = np.cumsum(1 + 1.8 * g((zd - .2765) / .0085, 1) ** 2 + 1.8 * g((zd - .2055) / .0085, 1) ** 2); zz = np.interp(np.linspace(den[0], den[-1], NR), den, zd); s = np.linspace(-1, 1, NC); s = .55 * s + .45 * np.sin(s * math.pi / 2)
    P = np.array([[S.raw(x * mask_width(z), z) for x in s] for z in zz])
    loop = [(0, i) for i in range(NC)] + [(j, NC - 1) for j in range(1, NR)] + [(NR - 1, i) for i in range(NC - 2, -1, -1)] + [(j, 0) for j in range(NR - 2, 0, -1)]
    edge = np.array([P[j, i] for j, i in loop]); edge = warp(edge); P = warp(P)
    out = [grid_mesh("mask", P, "porcelain", smooth=75)]
    # The mask has thickness: its edge turns back and in, like a fired shell.
    c = np.array([0, -.03, .26]); band = [edge]
    for back, pull in ((.0022, .004), (.0065, .022), (.016, .075)):
        q = edge + (c - edge) * pull; q[:, 1] = edge[:, 1] + back; band.append(q)
    out.append(grid_mesh("rim", np.array(band), "porcelain", close=True, flip=True, smooth=60))
    return out, edge


def crazing():
    """Hairline cracks as front-view (x, z) polylines with a half width: they start at the rim or the split and wander in."""
    r = random.Random(23); out = []
    def walk(x, z, a, n, w):
        pts = [(x, z)]
        for i in range(n):
            a += r.uniform(-.55, .55); x += math.cos(a) * .0034; z += math.sin(a) * .0034
            if abs(x) > mask_width(z) * .93 or not .170 < z < .340: break
            if abs(abs(x) - .032) < .016 and abs(z - .279) < .006: break       # the lids stay whole
            if abs(x) < .022 and abs(z - .206) < .008: break                  # and so do the lips
            pts.append((x, z))
            if w > .00013 and r.random() < .13: walk(x, z, a + r.choice((-1, 1)) * r.uniform(.8, 1.3), n // 2, w * .7)
        if len(pts) > 2: out.append((pts, w))
    # (x as a share of the mask's width at z, z, heading in degrees, steps, half width)
    for u, z, a, n, w in ((-.92, .306, -8, 11, .00019), (-.92, .246, 25, 9, .00017), (.92, .262, 196, 10, .00019), (.92, .214, 145, 7, .00015),
                          (-.55, .176, 70, 7, .00016), (.30, .338, 250, 10, .00018), (-.45, .336, 290, 8, .00015), (.90, .314, 215, 8, .00016),
                          (-.90, .202, 10, 6, .00014)):
        walk(u * mask_width(z), z, math.radians(a), n, w)
    cl = crack_line()
    for i, a, n in ((4, 150, 6), (12, 205, 8), (19, -20, 6), (26, 165, 5)):
        if i < len(cl): walk(*cl[i], math.radians(a), n, .00015)
    return out


def face_details(S):
    """What is not sculpted: the light behind the lids, the split and the crazing, all laid on the sculpt."""
    out = []
    for side in (-1, 1):
        xs = np.linspace(.0150, .0490, 34); zl, _, u = lid_line(xs); zu = zl + gape(u); mid = (zl + zu) / 2
        def lay(x, z, back):
            # In front of the socket and behind the lids: placed from the edge of the lid, not from the pit's floor.
            q = S.at(side * x, float(z) + .0042, 0); return (q[0], q[1] + back, q[2] - .0042)
        k = slice(5, -6); n = len(xs[k]); fall = np.sin(np.linspace(.06, .94, n) * math.pi)
        dark = [lay(x, z, .0062) for x, z in zip(xs[1:-1], mid[1:-1])]
        out.append(hc.tube(dark, .0036, "ink_black", 8, name="socket", radii=list(.35 + .65 * np.sin(np.linspace(.03, .97, len(dark)) * math.pi))))
        out.append(hc.tube([lay(x, z, .0030) for x, z in zip(xs[k], mid[k])], .00125, "lens_red", 8, name="glow", radii=list(.15 + .85 * fall ** 1.5)))
        # the lid's margin is a rolled porcelain lip over the slit
        lid = [S.at(side * x, z + .0013, -.00012) for x, z in zip(xs, zu)]
        tail = lid_line(np.array([.0515, .0540]))[0]
        lid += [S.at(side * .0515, float(tail[0]) + .0014, -.0002), S.at(side * .0540, float(tail[0]) + .0026, -.0002)]
        out.append(hc.tube(lid, .00105, "porcelain", 6, name="lid", radii=list(np.clip(np.sin(np.linspace(0, 1, len(lid)) * math.pi * .92 + .12) ** .7, .2, 1))))
        # a dark line drawn along it, as on a doll
        line = [S.at(side * x, z + .0003, .0001) for x, z in zip(xs[1:-1], zu[1:-1])]
        out.append(hc.tube(line, .00042, "ink_black", 4, name="slit", radii=list(.3 + .7 * np.sin(np.linspace(0, 1, len(line)) * math.pi))))
    cl = crack_line(); pts = [S.at(x, z, .0002 + .00022 * float(sm(.29, .33, z))) for x, z in cl]
    out.append(hc.tube(pts, .00046, "ink_black", 4, name="crack", radii=list(.5 + .6 * np.sin(np.linspace(.08, .95, len(pts)) * math.pi))))
    for line, w in crazing():
        fine = [line[0]]
        for (x0, z0), (x1, z1) in zip(line, line[1:]): fine += [((x0 + x1) / 2, (z0 + z1) / 2), (x1, z1)]
        out.append(hc.tube([S.at(x, z, .00003) for x, z in fine], w * 1.4, "ink_black", 3, name="hair", radii=list(np.linspace(1.15, .35, len(fine)))))
    return out


def weathering(co):
    """(chip, grime) for front-view points of the mask, in face space after the proportion warp."""
    x, z = co[:, 0], co[:, 2]; ax = np.abs(x); r = np.random.RandomState(11)
    def noise(scale, seed):
        t = np.random.RandomState(seed).rand(64, 64); u, v = x / scale + 17.3, z / scale + 5.7; i, j = np.floor(u).astype(int) % 64, np.floor(v).astype(int) % 64
        fu, fv = sm(0, 1, u - np.floor(u)), sm(0, 1, v - np.floor(v))
        return (t[i, j] * (1 - fu) + t[(i + 1) % 64, j] * fu) * (1 - fv) + (t[i, (j + 1) % 64] * (1 - fu) + t[(i + 1) % 64, (j + 1) % 64] * fu) * fv
    n1, n2 = noise(.016, 1), noise(.0055, 2)
    zl, win, u = lid_line(ax); top, mid, bot = lip_curves(ax)
    grime = .05 + .30 * sm(.50, .82, n1 * .65 + n2 * .35)                                   # mottled glaze
    grime += .55 * (g(z - zl + .0002, .0014) + g(z - zl - gape(u), .0016)) * win               # the edges of the lids
    grime += .26 * g(z - (.2902 + .0026 * np.clip(1 - u * u, 0, 1)), .0020) * sm(1.3, .7, np.abs(u))     # lid crease
    grime += .22 * g(ax - .032, .016) * g(z - .2712, .0042) * (.55 + .9 * n2)                # hollow under the eye
    run = g(ax - .0335 - .0022 * np.sin(z * 310), .0021 + .001 * n2) * sm(.212, .240, z) * sm(.276, .268, z)
    grime += .30 * run * (.4 + n1)                                                           # what has run from the lids
    grime += .80 * g(z - mid, .00085) * sm(.0276, .0242, ax) + .25 * g(z - top - .0008, .0011) * sm(.026, .022, ax)
    grime += .22 * g(z - bot + .0022, .0013) * sm(.020, .012, ax)                            # crease under the lower lip
    grime += .5 * g(ax - .0268, .0028) * g(z - mid, .0030)                                   # corners of the mouth
    grime += .75 * g(ax - .0095, .0034) * g(z - .2385, .0030)                                # nostrils
    grime += .38 * g(ax - .0122, .0026) * sm(.232, .240, z) * sm(.256, .244, z)              # sides of the nose
    grime += .20 * g(ax, .016) * g(z - .1885, .0040)                                         # under the lower lip
    edge = sm(.80, .99, ax / mask_width(np.clip(z, .1625, .352))) + sm(.325, .345, z) + sm(.180, .166, z)
    grime += .42 * np.clip(edge, 0, 1) * (.5 + n1)                                           # dirt held at the rim
    d = np.full(x.shape, 9.0)
    for line in [(crack_line(), 1)] + crazing(): d = np.minimum(d, seg_dist(x, z, line[0]))
    grime += .22 * g(d, .0017)                                                               # stain wicking into the cracks
    # chips: flakes off the rim, along the split and on the chin, down to the fired body
    chip = np.zeros(len(x))
    for cx, cz, a, b, turn in ((-.0615, .2870, .0050, .0090, .2), (.0655, .2420, .0046, .0075, -.3), (-.0440, .2040, .0072, .0050, .7),
                               (.0200, .3420, .0100, .0048, -.15), (.0105, .1700, .0075, .0048, .1), (-.0190, .3150, .0038, .0027, .9),
                               (.0330, .2000, .0046, .0032, -.6), (.0530, .3190, .0062, .0040, -.8), (-.0200, .1765, .0042, .0030, .4)):
        c, s_ = math.cos(turn), math.sin(turn); px, pz = (x - cx) * c + (z - cz) * s_, -(x - cx) * s_ + (z - cz) * c
        q = np.hypot(px / a, pz / b) + (n2 - .5) * .75
        chip = np.maximum(chip, sm(1.12, .82, q))
    return chip, np.clip(grime, 0, 1)


# ---- nurse cap ----
CAP_IN = [(0, .3425), (.022, .3405), (.042, .3325), (.058, .318), (.0685, .299), (.0730, .278), (.0745, .255), (.0700, .236)]
CAP_OUT = [(0, .406), (.042, .402), (.084, .390), (.120, .372), (.163, .334), (.120, .310), (.096, .278), (.080, .234)]
CAP_YO = [-.118, -.114, -.100, -.084, -.064, -.050, -.040, -.028]
CAP_YI = [-.128, -.126, -.115, -.100, -.084, -.070, -.058, -.044]


def cap_curve(pts, n):
    """Half outline, crown to temple, resampled per span so inner and outer stay paired."""
    a3 = [(a, 0, b) for a, b in pts]; p = hc.smooth_path(a3[:5], n)[:-1] + hc.smooth_path(a3[4:], n); return [(q.x, q.z) for q in p]


def make_cap():
    N = 8; inner = cap_curve(CAP_IN, N); outer = [(x * .91, z) for x, z in cap_curve(CAP_OUT, N)]; m = len(inner)
    k = np.linspace(0, len(CAP_IN) - 1, m); yi = np.interp(k, range(len(CAP_IN)), CAP_YI); yo = np.interp(k, range(len(CAP_OUT)), CAP_YO)
    r = random.Random(5)
    chip = [0.0] * m
    for c in (9, 23, 34, 43, 51):
        if c < m - 1: chip[c] = r.uniform(.035, .075); chip[c + 1] = chip[c] * .45
    def half(sgn):
        rows = []
        for s in np.linspace(0, 1, 9):
            row = []
            for i in range(m):
                ss = s * (1 - chip[i] * s ** 6)
                xi, zi = inner[i]; xo, zo = outer[i]
                x = xi + (xo - xi) * ss; z = zi + (zo - zi) * ss
                y = yi[i] + (yo[i] - yi[i]) * ss - .0135 * math.sin(math.pi * ss * .86) + .004 * sm(.86, 1, ss)
                row.append((sgn * x, float(y), z))
            rows.append(row)
        return np.array(rows)
    R, L = half(1), half(-1)
    full = np.concatenate([L[:, ::-1], R[:, 1:]], axis=1)             # temple .. crown .. temple
    back = full.copy(); back[:, :, 1] += .0058
    out = [grid_mesh("cap_f", full, "porcelain", smooth=50), grid_mesh("cap_b", back, "porcelain", flip=True, smooth=50)]
    loop_f = np.concatenate([full[0, :], full[1:, -1], full[-1, -2::-1], full[-2:0:-1, 0]])
    loop_b = loop_f.copy(); loop_b[:, 1] += .0058
    out.append(grid_mesh("cap_e", np.array([loop_f, loop_b]), "porcelain", close=True, smooth=30))
    out.append(hc.tube([V(p) + V((0, -.0004, 0)) for p in full[0]], .0017, "porcelain", 5, name="cap_bead_in"))
    out.append(hc.tube([V(p) + V((0, -.0002, 0)) for p in full[-1]], .00135, "porcelain", 6, name="cap_bead_out"))
    for row in (6,):                                                   # a pressed fold line following the outline
        out.append(hc.tube([V(p) + V((0, -.0004, 0)) for p in full[row][4:-4]], .00055, "porcelain", 5, name="cap_fold"))
    # crown: the cap carries back over the skull
    edge = full[-1]; n = len(edge); crown = [edge + np.array([0, .0058, 0])]
    for t in (.33, .66, 1.0):
        q = edge.copy()
        q[:, 0] = edge[:, 0] * (1 - .55 * t * t); q[:, 2] = edge[:, 2] * (1 - .25 * t) + .345 * .25 * t + .010 * math.sin(math.pi * t * .8); q[:, 1] = edge[:, 1] * (1 - t) + .045 * t
        crown.append(q)
    out.append(grid_mesh("crown", np.array(crown), "porcelain", flip=True, smooth=55))
    # red cross, laid on the cap
    f = [o for o in out if o.name.startswith("cap_f")][0]; tree = BVHTree.FromPolygons([v.co[:] for v in f.data.vertices], [p.vertices[:] for p in f.data.polygons])
    def on(x, z, lift):
        h = tree.ray_cast(V((x, -.5, z)), V((0, 1, 0)), 1); return (x, h[0].y - lift if h[0] else -.13, z)
    cz, a, b = .3745, .0170, .0056
    for x0, x1, z0, z1, lift in ((-a, a, cz - b, cz + b, .0009), (-b, b, cz - a, cz + a, .0011)):
        out.append(grid_mesh("cross", np.array([[on(x, z, lift) for x in np.linspace(x0, x1, 9)] for z in np.linspace(z0, z1, 9)]), "sign_red", smooth=60))
    return out


def make_skull(edge):
    """What is behind the mask: a dark mechanical head with temple bearings and cable runs."""
    out = []
    rows = []
    c = np.array([0, -.005, .262])
    e = edge[::4]
    for t, back in ((0, .014), (.06, .034), (.22, .056), (.45, .072), (.72, .080), (1.0, .082)):
        q = e + (c - e) * t; q[:, 1] = e[:, 1] * (1 - t ** .6) + back * (t ** .6) + (.014 if t == 0 else 0)
        rows.append(q)
    out.append(grid_mesh("skull", np.array(rows), "dark_steel", close=True, flip=True, smooth=50))
    for s in (-1, 1):
        out += joint_drum((s * .0715, -.012, .262), (s, 0, 0), .021, .016, 8)
        for i, (z0, z1) in enumerate(((.30, .21), (.285, .19), (.25, .175))):
            out.append(hc.tube([(s * .060, -.010 + i * .012, z0), (s * (.082 + i * .004), .012 + i * .006, (z0 + z1) / 2), (s * .036, .03, z1)], .0034 - i * .0006, "cable_black", 6, smooth=6))
    for z in (.215, .235, .255): out.append(ring_of(.030, .0028, (0, .066, z), (0, 1, -.2), "gun_steel"))
    out += joint_drum((0, .045, .232), (1, 0, 0), .026, .060, 8)
    return out


FACE_C = V((0, -.07, .255))


def face_matrix():
    R = Matrix.Rotation(math.radians(FACE_YAW), 4, "Z") @ Matrix.Rotation(math.radians(FACE_PITCH), 4, "X") @ Matrix.Rotation(math.radians(FACE_ROLL), 4, "Y")
    return Matrix.Translation(FACE_AT) @ R @ Matrix.Diagonal((FACE_SCALE * 1.15, FACE_SCALE, FACE_SCALE, 1)) @ Matrix.Translation(-FACE_C)


def fh(x, y, z): return face_matrix() @ V((x, y, z))


def build_face():
    S = Surface(); mask, edge = make_mask(S); glazed = mask + face_details(S); n_glazed = sum(len(o.data.vertices) for o in glazed); cap = make_cap(); parts = glazed + cap + make_skull(edge)
    beads, at = [], n_glazed                                   # the piped edges stay whole; only the cap itself chips
    for o in cap:
        if o.name.startswith(("cap_bead", "cap_fold", "cross")): beads += range(at, at + len(o.data.vertices))
        at += len(o.data.vertices)
    place(parts, face_matrix())
    pivot = fh(0, .045, .232)
    face = hc.join("face", parts, pivot)
    # one glaze all over: what varies it is staining in the recesses (which also dulls it) and flakes off the fired body
    hc.finish(face, grime=.35)
    me = face.data; data = me.color_attributes["masks"].data
    back = face_matrix().inverted() @ Matrix.Translation(pivot)
    chip, stain = weathering(np.array([back @ me.vertices[i].co for i in range(n_glazed)]))
    for i in range(n_glazed):
        c = data[i].color; k = float(chip[i])
        data[i].color = (c[0], k, max(c[2], float(stain[i])) * (1 - k) + .42 * k, c[3])
    for i in beads: c = data[i].color; data[i].color = (c[0], 0, c[2] * .5, c[3])
    return face, pivot


# =====================================================================================================================
# Lamp dish
# =====================================================================================================================
DISH_C = V((-.80, 6.02, 3.93))
DISH_D = V((.02, -1, -.20)).normalized()
LAMPS = [(232, False), (207, True), (182, False), (158, False), (133, True), (108, False), (82, False), (57, False), (31, False), (6, True), (-19, False)]


def lens_disc(r, lit):
    """Fresnel-like lens built along +Z: concentric steps and radial flutes, so it reads lit or dark."""
    n = 28; radii = [.001, .14, .17, .33, .36, .49, .52, .65, .68, .81, .84, 1.0]
    hs = [.20, .20, .15, .17, .12, .14, .09, .11, .06, .08, .03, .0]
    P = np.array([[(r * a * math.cos(i / n * 6.2832), r * a * math.sin(i / n * 6.2832), r * (h * .55 + (.020 if (i % 2 == 0 and .2 < a < .97) else 0))) for i in range(n)] for a, h in zip(radii, hs)])
    if not lit: return grid_mesh("lens", P, "gun_steel", close=True, smooth=25)
    out = [grid_mesh("lens", P[a:b + 1], m, close=True, smooth=25) for a, b, m in ((0, 3, "lamp_globe"), (3, 7, "window_glow"), (7, 11, "glass_amber"))]
    return hc.join("lens", out)


def lamp(lit):
    r = .235; out = []
    out.append(hc.lathe([(0, -.17), (r * .62, -.17), (r * .96, -.08), (r * 1.10, -.02), (r * 1.14, .025), (r * 1.06, .055), (r * .99, .05), (r * .97, .0)], mat="dark_steel", sides=20))
    out.append(ring_of(r * 1.07, .017, (0, 0, .052), (0, 0, 1), "brass", 8, 40))
    lens = lens_disc(r * .96, lit); lens.data.transform(Matrix.Translation((0, 0, .012))); out.append(lens)
    if lit:
        out.append(hc.sphere(r * .15, (0, 0, .075), (1, 1, .6), "lamp_globe", 5))
        out.append(ring_of(r * .22, .006, (0, 0, .09), (0, 0, 1), "brass", 6, 24))
        for i in range(12):
            a = i / 12 * 6.2832; u = V((math.cos(a), math.sin(a), 0))
            out.append(rod(u * r * .24 + V((0, 0, .066)), u * r * .93 + V((0, 0, .028)), .0035, "brass", 4, 0))
    else:
        out.append(disc((0, 0, .08), (0, 0, 1), r * .11, .05, "brushed_steel", 16))
        for i in range(16):
            a = i / 16 * 6.2832; u = V((math.cos(a), math.sin(a), 0))
            out.append(rod(u * r * .18 + V((0, 0, .058)), u * r * .91 + V((0, 0, .022)), .0026, "dark_steel", 4, 0))
    for i in range(3):
        a = i * 2.094 + .4; u = V((math.cos(a), math.sin(a), 0))
        out.append(box((.05, .035, .05), tuple(u * r * 1.16 + V((0, 0, .02))), (0, 0, math.degrees(a)), "brass", .008))
    return out


def build_lamps():
    M = frame(DISH_C, DISH_D.cross(UP), DISH_D)          # local: x right, z out of the dish, y down or up
    right = V((1, 0, 0)); right = (right - DISH_D * right.dot(DISH_D)).normalized(); up = right.cross(DISH_D).normalized()
    if up.z < 0: up = -up
    def at(x, y, d=0): return DISH_C + right * x + up * y + DISH_D * d
    out = []
    body = hc.lathe([(0, -.42), (.55, -.42), (1.00, -.34), (1.38, -.22), (1.62, -.10), (1.72, .0), (1.70, .07), (1.62, .09), (1.585, .03), (1.45, -.06), (1.02, -.15), (.55, -.19), (0, -.20)], mat="dark_enamel", sides=36)
    orient(body, DISH_C, DISH_D); out.append(body)
    out += [ring_of(1.71, .032, at(0, 0, .075), DISH_D, "gun_steel", 7, 56), ring_of(1.61, .016, at(0, 0, .09), DISH_D, "brass", 8, 80), ring_of(1.02, .018, at(0, 0, -.14), DISH_D, "gun_steel", 8, 56), ring_of(1.30, .03, at(0, 0, -.30), DISH_D, "cream_enamel", 8, 64)]
    out.append(bolts([at(1.665 * math.cos(i / 36 * 6.2832), 1.665 * math.sin(i / 36 * 6.2832), .085) for i in range(36)], .022, .016, tuple(DISH_D), "brass"))
    for ang, lit in LAMPS:
        a = math.radians(ang); c = at(1.36 * math.cos(a), 1.33 * math.sin(a), .02); look = (DISH_D + (DISH_C - c).normalized() * .16).normalized()
        parts = lamp(lit); q = V((0, 0, 1)).rotation_difference(look).to_matrix().to_4x4(); place(parts, Matrix.Translation(c) @ q); out += parts
        am = a + math.radians(12.5)
        out.append(rod(at(1.13 * math.cos(am), 1.10 * math.sin(am), -.10), at(1.58 * math.cos(am), 1.55 * math.sin(am), .0), .022, "gun_steel", 8))
        out.append(disc(at(1.555 * math.cos(am), 1.525 * math.sin(am), .045), DISH_D, .045, .04, "brass", 12))
    for i in range(10):                                  # stiffening ribs and service hatches on the back
        a = i / 10 * 6.2832 + .2; u = right * math.cos(a) + up * math.sin(a)
        out.append(hc.tube([DISH_C + u * .45 - DISH_D * .45, DISH_C + u * 1.05 - DISH_D * .37, DISH_C + u * 1.55 - DISH_D * .17, DISH_C + u * 1.70 - DISH_D * .03], .028, "gun_steel", 6, smooth=2))
    squash = Matrix.Translation(DISH_C) @ (Matrix.Identity(3) - Matrix([[up[i] * up[j] * .10 for j in range(3)] for i in range(3)])).to_4x4() @ Matrix.Translation(-DISH_C)
    place(out, squash @ Matrix.Translation(DISH_C) @ Matrix.Scale(1.07, 4) @ Matrix.Translation(-DISH_C))
    out += joint_drum(DISH_C - DISH_D * .52, (1, 0, 0), .24, .62, 10)
    return hc.join("lamp_head", out, DISH_C - DISH_D * .52), DISH_C - DISH_D * .52


# =====================================================================================================================
# Ring, gantry and column
# =====================================================================================================================
def annulus(c, ro, ri, h, mat="cream_enamel", sides=40):
    o = hc.lathe([(ri, -h / 2), (ro - .06, -h / 2), (ro, -h / 2 + .06), (ro, h / 2 - .06), (ro - .06, h / 2), (ri, h / 2), (ri, -h / 2)], mat=mat, sides=sides)
    o.data.transform(Matrix.Translation(c)); return o


HUB = V((.05, 6.62, 0))


def build_ceiling():
    """The fixed mount at 7 m: bearing plate the gantry ring turns in."""
    c = ORIGIN; out = [annulus(c + V((0, 0, -.10)), 1.55, 1.0, .20), annulus(c + V((0, 0, -.24)), 1.38, 1.12, .10, "dark_steel")]
    out.append(bolts([c + V((1.45 * math.cos(i / 20 * 6.2832), 1.45 * math.sin(i / 20 * 6.2832), -.2)) for i in range(20)], .04, .04, (0, 0, -1)))
    for i in range(8):
        a = i / 8 * 6.2832
        out.append(box((.55, .14, .12), tuple(c + V((1.75 * math.cos(a), 1.75 * math.sin(a), -.07))), (0, 0, math.degrees(a)), "dark_enamel", .02))
    return out


def build_ring():
    c = V((HUB.x, HUB.y, 5.98)); out = []
    out += [annulus(c, 2.30, 1.72, .34), annulus(c + V((0, 0, -.23)), 2.12, 1.86, .13, "dark_steel"), annulus(c + V((0, 0, .24)), 2.14, 1.84, .14, "cream_enamel")]
    out += [ring_of(2.31, .022, c + V((0, 0, .06)), UP, "gun_steel", 6, 72), ring_of(2.31, .014, c + V((0, 0, -.09)), UP, "brass", 4, 56), ring_of(1.72, .05, c + V((0, 0, -.17)), UP, "gun_steel", 6, 48)]
    for i in range(24):
        a = i / 24 * 6.2832; u = V((math.cos(a), math.sin(a), 0))
        out.append(box((.012, .02, .30), tuple(c + u * 2.305), (0, 0, math.degrees(a)), "dark_steel", .003))
        out.append(bolts([c + u * 2.03 + V((0, 0, -.30))], .035, .028, (0, 0, -1)))
    for i in range(6):                                   # hanger rods up to the ceiling bearing
        a = i / 6 * 6.2832 + .5; u = V((math.cos(a), math.sin(a), 0))
        top = V((ORIGIN.x, ORIGIN.y, ORIGIN.z - .30)) + u * 1.22; low = c + u * 1.95 + V((0, 0, .3))
        out += [rod(low, top, .065, "cream_enamel", 16), disc(low, top - low, .12, .14, "gun_steel", 20), disc(top, top - low, .12, .14, "gun_steel", 20)]
    out += [annulus(V((ORIGIN.x, ORIGIN.y, ORIGIN.z - .36)), 1.34, 1.10, .14, "cream_enamel")]
    for i in range(4):                                   # spokes into the central mast
        a = i / 4 * 6.2832 + .8; u = V((math.cos(a), math.sin(a), 0))
        out.append(rod(c + u * 1.76, c + u * .3, .085, "dark_steel", 14))
    # central mast and lower turret, behind the head
    out += [rod((HUB.x, HUB.y, 6.0), (HUB.x, HUB.y, 2.35), .30, "dark_steel", 24, .02), rod((HUB.x, HUB.y, 6.75), (HUB.x, HUB.y, 6.0), .36, "cream_enamel", 24, .02)]
    for z, r, m in ((5.3, .42, "cream_enamel"), (4.30, .40, "cream_enamel"), (3.85, .35, "gun_steel"), (3.40, .40, "cream_enamel"), (2.95, .36, "gun_steel"), (2.55, .52, "dark_steel"), (2.28, .46, "cream_enamel"), (1.98, .30, "gun_steel")):
        out.append(hc.lathe([(0, z - .13), (r - .05, z - .13), (r, z - .08), (r, z + .08), (r - .05, z + .13), (0, z + .13)], (HUB.x, HUB.y, 0), mat=m, sides=22))
        out.append(bolts([V((HUB.x + r * math.cos(i / 8 * 6.2832), HUB.y + r * math.sin(i / 8 * 6.2832), z)) for i in range(8)], .02, .02, (0, -1, 0)))
    for i in (0, 5):
        a = -1.57 + (i - 2.5) * .42; u = V((math.cos(a), math.sin(a), 0))
        out.append(hose([HUB + u * .30 + V((0, 0, 4.3)), HUB + u * (.45 + .05 * (i % 2)) + V((0, 0, 3.4)), HUB + u * .40 + V((0, 0, 2.7)), HUB + u * .2 + V((0, 0, 2.2))], .042, "rubber_black"))
    out.append(rod(DISH_C - DISH_D * .52, (HUB.x, HUB.y, 3.75), .14, "gun_steel", 20))
    # feed drum: the smaller cream ring the sedation lines hang from
    d = FEED_RING
    out += [annulus(d, .98, .66, .24), annulus(d + V((0, 0, -.16)), .90, .72, .10, "dark_steel"), annulus(d + V((0, 0, .17)), .88, .74, .10)]
    out += [ring_of(.99, .016, d + V((0, 0, .03)), UP, "brass", 6, 48), ring_of(.66, .04, d + V((0, 0, -.12)), UP, "gun_steel", 6, 40)]
    out.append(bolts([d + V((.82 * math.cos(i / 16 * 6.2832), .82 * math.sin(i / 16 * 6.2832), -.21)) for i in range(16)], .025, .02, (0, 0, -1)))
    for i in range(3):
        a = i * 2.094 + .7; u = V((math.cos(a), math.sin(a), 0))
        out += [rod(d + u * .82 + V((0, 0, .2)), V((d.x, d.y, 0)) + u * .9 + V((0, 0, 5.9)), .05, "cream_enamel"), rod(d + u * .72, V((HUB.x, HUB.y, d.z + .3)), .06, "dark_steel")]
    # gimbal cables and hoses hanging in the throat below the head
    for i in range(3):
        x = (i - 1) * .27
        out.append(hose([(HUB.x + x * .6, 6.3, 3.2), (HUB.x + x * 1.8, 5.98 + .04 * (i % 2), 2.45), (HUB.x + x * 1.2, 6.2, 1.95), (HUB.x + x * .3, 6.5, 1.9)], .045, "rubber_black"))
    # arm mounts
    for S, n in ((SA, "a"), (SB, "b"), (SC, "c")):
        h = V((HUB.x, HUB.y, S.z - .1)); out += [rod(h, S - V((0, 0, .17)), .13, "dark_steel", 18), disc(S - V((0, 0, .2)), UP, .25, .10, "cream_enamel", 32)]
    # feed risers: piston-like stubs on the ring the amber tubes start from
    for p in (FEED_A0, FEED_B0, V((-1.75, 6.75, 4.4))):
        out += [rod(p, p + V((0, 0, .30)), .085, "chrome", 20), disc(p + V((0, 0, .28)), UP, .17, .14, "dark_steel", 28), disc(p + V((0, 0, .02)), UP, .12, .06, "brass", 24), ring_of(.10, .018, p + V((0, 0, .14)), UP, "gun_steel")]
    for tube, sock in ((FEED_A, "a"), (FEED_B, "b"), (FEED_C, "c")):
        pts = hc.smooth_path(tube, 12)
        out.append(hc.tube(pts[::4] + [pts[-1]], .072, "glass_amber", 9))
        out.append(hc.tube(pts[::4] + [pts[-1]], .022, "brass", 4))
        for f in (0, .34, .7, 1.0):
            i = min(int(f * (len(pts) - 1)), len(pts) - 2); out.append(disc(pts[i], pts[i + 1] - pts[i], .093, .055, "brass", 24, .006))
    return out


FEED_RING = V((1.86, 6.45, 4.34))
FEED_A0, FEED_B0 = V((1.80, 5.66, 3.92)), V((1.22, 6.02, 3.92))
FEED_A = [FEED_A0, (1.70, 5.68, 3.42), (1.34, 5.82, 3.00), (.80, 6.15, 2.80), (.30, 6.38, 2.80)]
FEED_B = [FEED_B0, (1.20, 5.98, 3.52), (1.00, 6.02, 3.24), (.60, 6.25, 3.10), (.28, 6.45, 3.15)]
FEED_C = [(-1.75, 6.75, 4.4), (-2.05, 6.70, 3.2), (-1.55, 6.68, 2.30), (-.85, 6.66, 2.02), (-.25, 6.60, 2.20)]

# arm pivots, rest pose
SA, EA, WA, TA, TIP = V((-2.34, 6.58, 3.56)), V((-3.02, 5.05, 3.98)), V((-3.04, 4.36, 3.08)), V((-2.70, 4.08, 2.66)), V((-1.60, 3.62, 1.42))
SB, EB, WB, LP = V((.66, 6.50, 3.34)), V((1.16, 5.95, 2.30)), V((.52, 5.90, 1.82)), V((.03, 5.72, 1.36))
SC, EC, FC = V((.60, 6.50, 2.28)), V((1.80, 5.58, 3.34)), V((2.46, 5.02, 3.14))
WC = GRIP + V((0, 0, .40)) - GRIP_N * .06


def yaw_block(S, towards):
    d = V(towards) - S; d.z = 0; side = d.normalized().cross(UP)
    out = [disc(S - V((0, 0, .12)), UP, .22, .09, "gun_steel", 32), disc(S - V((0, 0, .17)), UP, .27, .05, "dark_steel", 32)]
    for s in (-1, 1):
        o = box((.09, .30, .30), mat="cream_enamel", bevel=.03); o.data.transform(frame(S + side * s * .22 - V((0, 0, .01)), side, UP)); out.append(o)
    out.append(bolts([S + V((.22 * math.cos(i * .785), .22 * math.sin(i * .785), -.14)) for i in range(8)], .02, .02, (0, 0, -1)))
    return out, side


def axis_of(a, b, c):
    n = (V(b) - V(a)).cross(V(c) - V(b)).normalized(); return n


# ---- syringe ----
def knurl(z0, z1, r, mat="brushed_steel", n=48, rows=8, depth=.009):
    P = np.array([[((r - (depth if (i + j) % 2 else 0)) * math.cos((i + j * .0) / n * 6.2832), (r - (depth if (i + j) % 2 else 0)) * math.sin(i / n * 6.2832), z0 + (z1 - z0) * j / (rows - 1)) for i in range(n)] for j in range(rows)])
    return grid_mesh("knurl", P, mat, close=True, smooth=10)


def ring_band(z, h, r, mat="brushed_steel", sides=32):
    return hc.lathe([(r - .045, z), (r - .008, z), (r, z + .008), (r, z + h - .008), (r - .008, z + h), (r - .045, z + h)], mat=mat, sides=sides)


def syringe():
    """Built along +Z from the wrist flange to the needle tip."""
    L = (TIP - TA).length; k = L / 1.76
    body, plunger = [], []
    body += [hc.lathe([(0, .0), (.12, .0), (.15, .03), (.15, .10), (.10, .13), (0, .13)], mat="gun_steel", sides=36)]
    body += [hc.lathe([(0, .10), (.085, .10), (.085, .44), (0, .44)], mat="dark_steel", sides=24)]
    body += [knurl(.17, .35, .178), ring_band(.13, .045, .19, "gun_steel"), ring_band(.35, .05, .195), ring_band(.40, .04, .165, "dark_steel"), ring_band(.44, .06, .212, "gun_steel")]
    for s in (-1, 1):                                    # finger loops and clamp straps
        body.append(hc.tube([(s * .17, -.02, .14), (s * .31, -.03, .17), (s * .34, -.03, .34), (s * .30, -.02, .47), (s * .19, -.01, .50)], .027, "gun_steel", 12, smooth=8))
        body.append(box((.10, .17, .085), (s * .175, -.01, .47), mat="brushed_steel", bevel=.022))
        body.append(box((.045, .10, .22), (s * .205, -.005, .50), mat="gun_steel", bevel=.012))
        body.append(bolts([V((s * .23, -.005, .55)), V((s * .23, -.005, .45))], .017, .016, (s, 0, 0), "brushed_steel"))
    body += [ring_band(.50, .06, .198, "brushed_steel")]
    # glass barrel, fluid, bubbles, graduations
    body.append(hc.lathe([(.180, .555), (.183, .57), (.183, 1.10), (.180, 1.115)], mat="glass_clear", sides=44))
    body.append(hc.lathe([(0, .80), (.155, .80), (.166, .815), (.166, 1.10), (0, 1.10)], mat="glass_amber", sides=40))
    body.append(ring_of(.167, .004, V((0, 0, .805)), UP, "brass", 6, 40))
    r = random.Random(3)
    for i in range(12):
        a = r.uniform(-2.9, -.25) if i % 4 else r.uniform(0, 6.28); z = r.uniform(.815, 1.06) if i % 3 else r.uniform(.80, .88)
        body.append(hc.sphere(r.uniform(.004, .013), (math.cos(a) * .170, math.sin(a) * .170, z), mat="chrome" if i % 4 == 0 else "glass_clear", rings=3))
    for i in range(14):                                  # a froth line under the meniscus, facing the player's side
        a = r.uniform(-2.7, -.4); body.append(hc.sphere(r.uniform(.005, .011), (math.cos(a) * .167, math.sin(a) * .167, r.uniform(.803, .835)), mat="chrome" if i % 3 == 0 else "glass_clear", rings=3))
    for i in range(13):
        z = .61 + i * .036; span = 14 if i % 3 == 0 else 8
        body.append(hc.tube([(.1845 * math.cos(math.radians(a)), .1845 * math.sin(math.radians(a)), z) for a in np.linspace(-90 - span, -90 + span, 8)], .0028, "sign_paint", 4))
    for a in (30, 150, 270):
        a = math.radians(a + 18); body.append(rod((.198 * math.cos(a), .198 * math.sin(a), .53), (.198 * math.cos(a), .198 * math.sin(a), 1.16), .012, "gun_steel", 8))
    body += [ring_band(1.10, .035, .205, "gun_steel"), ring_band(1.135, .065, .215), ring_band(1.20, .02, .19, "dark_steel")]
    body.append(hc.lathe([(0, 1.19), (.185, 1.20), (.155, 1.235), (.10, 1.265), (.075, 1.27), (0, 1.27)], mat="brushed_steel", sides=40))
    body += [knurl(1.27, 1.375, .098, "chrome", 40, 7, .006), ring_band(1.375, .025, .105, "gun_steel")]
    body.append(hc.lathe([(0, 1.40), (.072, 1.40), (.068, 1.42), (.040, 1.50), (.026, 1.515), (0, 1.515)], mat="brushed_steel", sides=28))
    body.append(hc.lathe([(0, 1.50), (.0175, 1.50), (.0155, 1.62), (.012, 1.70), (.0005, 1.76)], mat="chrome", sides=14))
    plunger += [hc.lathe([(0, .745), (.160, .745), (.170, .757), (.170, .772), (.158, .776), (.170, .781), (.170, .796), (0, .80)], mat="rubber_black", sides=36), rod((0, 0, .30), (0, 0, .75), .036, "chrome", 16), disc((0, 0, .72), UP, .09, .04, "brushed_steel", 24)]
    for o in body + plunger: o.data.transform(Matrix.Scale(k, 4, (0, 0, 1))); o.data.transform(Matrix.Diagonal((1.12, 1.12, 1, 1)))
    d = (TIP - TA).normalized()
    M = frame(TA, d.cross(V((0, -1, .2))), d)
    place(body, M); place(plunger, M)
    return body, plunger, d, L


# ---- cradle grapple and latch ----
def grapple():
    """b4: the wrist housing that carries the yellow latch and two dark jaws round the cradle's grab bar."""
    out = []; n = axis_of(EB, WB, LP); d = (LP - WB).normalized()
    out += joint_drum(WB, n, .20, .34, 10)
    M = frame(WB, n, d); L = (LP - WB).length; parts = []
    for s in (-1, 1):
        x0, x1 = sorted((s * .10, s * .19))
        parts.append(side_plate([(.17, .02), (.19, L * .55), (.11, L + .04), (-.02, L + .10), (-.15, L - .02), (-.19, L * .40), (-.13, -.02)], x0, x1, "cream_enamel", .022))
        parts.append(bolts([V((s * .19, .06, L * .35)), V((s * .19, -.08, L * .55)), V((s * .19, .03, L * .72))], .022, .018, (s, 0, 0)))
    parts.append(box((.18, .22, L * .9), (0, 0, L * .5), mat="dark_steel", bevel=.02))
    place(parts, M); out += parts
    out += joint_drum(LP, n, .17, .44, 8)
    for s in (-1, 1):                                    # jaws hooking down over the grab bar
        a = LP + n * s * .16
        down = V((0, 0, -1))
        out.append(hc.tube([a, a + d * .15 + down * .02, a + d * .17 + down * .20, a + d * .02 + down * .28], .042, "gun_steel", 8, smooth=5, radii=[1.3, 1.1, .9, .55]))
    out += piston(WB + n * .0 + V((0, .05, .25)), LP + V((.10, .10, .14)), .045)
    return out


def latch():
    """The long yellow-marked latch lever that lies over the cradle. Pivot: the pin eye."""
    a = LP + V((-.02, -.20, 0)); e = cradle_point(-.50, -.42, 1.13)
    d = e - a; L = d.length; n = d.cross(UP).normalized()
    if n.y > 0: n = -n
    M = frame(a, n, d); parts = []
    # local: z along the lever; with x = axis, +y = z cross x
    up = 1 if (d.cross(n)).z > 0 else -1
    def pl(pts, t, mat, bv, x=0): parts.append(side_plate([(up * y * 1.7, z) for y, z in pts], x * 1.35 - t * .68, x * 1.35 + t * .68, mat, bv))
    pl([(-.11, -.12), (.14, -.13), (.21, -.02), (.20, .20), (.10, .30), (-.01, .34), (-.12, .22), (-.15, .02)], .085, "yellow_paint", .018)
    pl([(.09, .24), (.075, .55), (.02, .84), (-.015, L - .14), (-.02, L + .02), (-.10, L), (-.10, L * .66), (-.085, .46), (-.06, .24)], .075, "yellow_paint", .016)
    pl([(.14, -.02), (.135, .20), (.085, .25), (.085, -.02)], .012, "cream_enamel", .004, .048)
    for i in range(3): pl([(.005 - i * .006, .40 + i * .085), (-.055 - i * .006, .365 + i * .085), (-.055 - i * .006, .40 + i * .085), (.005 - i * .006, .435 + i * .085)], .006, "sign_dark", .0015, .040)
    place(parts, M)
    hole = M @ V((0, up * .034, .08))
    parts += [disc(hole, n, .12, .15, "gun_steel", 32), disc(hole + n * .074, n, .070, .012, "ink_black", 28, .002), ring_of(.094, .016, hole + n * .078, n, "brass"), disc(M @ V((0, -up * .03, L - .05)), n, .055, .14, "dark_steel", 24), disc(M @ V((0, -up * .03, L - .05)), n, .028, .165, "brushed_steel", 16)]
    parts.append(bolts([M @ V((.064, up * y * 1.7, z)) for y, z in ((-.07, -.05), (.10, -.06), (-.07, .20))], .018, .014, tuple(M.to_3x3() @ V((1, 0, 0)))))
    return parts, a, n, L, hole


# ---- hand ----
def phalanx(a, b, r, axis, tip=False):
    a, b = V(a), V(b); d = b - a; L = d.length; M = frame(a, axis, d)
    parts = [hc.box((r * 1.55, r * 1.75, L - r * 1.1), (0, 0, L / 2), mat="brushed_steel", bevel=r * .55, segments=1, taper=(.82, .80) if tip else (.92, .9))]
    parts.append(box((r * 1.0, r * .5, L - r * 1.8), (0, -r * .85, L / 2), mat="chrome", bevel=r * .2))
    parts.append(box((r * 1.0, r * .5, L - r * 1.8), (0, r * .85, L / 2), mat="gun_steel", bevel=r * .2))
    if tip: parts.append(hc.sphere(r * .66, (0, 0, L - r * .45), (1, 1, 1), "rubber_black", 5))
    place(parts, M)
    parts += [hc.cyl(r * .92, r * 1.9, mat="dark_steel", sides=14, bevel=0), hc.cyl(r * .45, r * 2.25, mat="brushed_steel", sides=10, bevel=0)]
    for o in parts[-2:]: orient(o, a, axis)
    return parts


def hand():
    """c4 (palm) and five three-joint fingers wrapped over the screen's top rail. Returns {node: (parts, pivot, axis, parent)}."""
    X, N, Z = GRIP_X, GRIP_N, UP
    def P(x, n, z): return GRIP + X * x * 1.22 + N * n * (1 if n < 0 else 1.12) + Z * z * 1.3
    nodes = {}
    palm = joint_drum(WC, X, .11, .24, 8)
    K = [P(-.17, -.03, .13), P(-.057, -.02, .145), P(.057, -.02, .143), P(.165, -.035, .125)]
    for i, k in enumerate(K):
        palm += [rod(WC + X * (i - 1.5) * .045, k, .034, "gun_steel", 14), rod(WC + X * (i - 1.5) * .03 - N * .05, k - N * .035, .013, "chrome", 8)]
    mid = (K[0] + K[3]) / 2
    o = box((.45, .10, .21), mat="dark_steel", bevel=.03, taper=(.62, 1)); o.data.transform(frame((WC + mid) / 2 - N * .005, X, WC - mid)); palm.append(o)
    o = box((.31, .04, .15), mat="brushed_steel", bevel=.012, taper=(.7, 1)); o.data.transform(frame((WC + mid) / 2 + N * .045, X, WC - mid)); palm.append(o)
    TK = P(-.20, -.10, .24); palm += [rod(WC - X * .06, TK, .042, "gun_steel", 14)]
    nodes["c4"] = (palm, WC, X, "c3")
    for i, k in enumerate(K):
        x = (k - GRIP).dot(X); s = 1.0 + .0 * i
        J = [k, P(x * 1.04, .095, .085), P(x * 1.12, .112, -.065), P(x * 1.20, .050, -.205 + .018 * abs(i - 1.5))]
        r = .054 if i < 3 else .048
        for j in range(3):
            nodes[f"c_finger{i}_{j}"] = (phalanx(J[j], J[j + 1], r * (1 - .09 * j), X, j == 2), J[j], X, "c4" if j == 0 else f"c_finger{i}_{j - 1}")
    J = [TK, P(-.245, -.115, .10), P(-.225, -.085, -.02), P(-.19, -.048, -.095)]
    for j in range(3):
        nodes[f"c_finger4_{j}"] = (phalanx(J[j], J[j + 1], .058 * (1 - .09 * j), X, j == 2), J[j], X, "c4" if j == 0 else f"c_finger4_{j - 1}")
    return nodes


# =====================================================================================================================
# Matron assembly
# =====================================================================================================================
def engine(v): return [round(float(v[0]), 4), round(float(v[2]), 4), round(float(-v[1]), 4)]


def save_rig(part):
    """Merge one model's entries into docs/rigs/matron.json."""
    path = os.path.join(hc.ROOT, "docs", "rigs", "matron.json"); os.makedirs(os.path.dirname(path), exist_ok=True)
    doc = json.load(open(path)) if os.path.exists(path) else {}; doc.update(part)
    with open(path, "w", newline="\n") as f: json.dump(doc, f, indent=1); f.write("\n")


def small_rig(root, joints):
    """Rig entries for the cradle and screen. joints: {node: (blender axis, type, range)}; positive follows the right hand."""
    bpy.context.view_layer.update(); o = {c.name: c for c in hc.family(root)}; nodes = {}
    for name, (axis, kind, rng) in joints.items():
        nodes[name] = {"parent": root.name, "pivot": engine(o[name].matrix_world.translation), "axis": engine(V(axis).normalized()), "type": kind, "range": list(rng), "length": 0}
    return {"nodes": nodes, "sockets": {n: {"parent": e.parent.name, "position": engine(e.matrix_world.translation)} for n, e in o.items() if n.startswith("socket_")}}


def build_matron(write_rig=True):
    rig = {}; objs = {}
    root = bpy.data.objects.new("matron", None); bpy.context.scene.collection.objects.link(root); root.location = ORIGIN; bpy.context.view_layer.update()

    def node(name, parts, pivot, par, axis=(0, 0, 1), rng=(-180, 180), length=0.0, kind="rotate", obj=None):
        o = obj or hc.join(name, parts, pivot); o.name = name
        hc.parent(o, objs[par] if par else root); objs[name] = o
        a = V(axis).normalized()
        rig[name] = {"parent": par or "matron", "pivot": engine(V(pivot) - ORIGIN), "axis": engine(a), "type": kind, "range": list(rng), "length": round(float(length), 4)}
        return o

    node("ceiling", build_ceiling(), ORIGIN, None, (0, 0, 1), (0, 0), kind="fixed")
    node("ring", build_ring(), V((HUB.x, HUB.y, ORIGIN.z - .30)), None, (0, 0, 1), (-60, 60))
    lamps, lp = build_lamps(); node("lamp_head", None, lp, "ring", (1, 0, 0), (-25, 25), (DISH_C - lp).length, obj=lamps)

    face, fp = build_face()
    n0, n1, n2 = V((-.30, 6.52, 2.95)), V((-.42, 6.36, 2.56)), V((-.58, 6.00, 2.54))
    def vert(a, b, r, axis=(1, 0, 0)):
        d = b - a; out = joint_drum(a, axis, r * 1.25, r * 2.0, 8); out.append(rod(a, b, r * .62, "dark_steel", 16))
        for i in range(1, 5): out.append(disc(a + d * (i / 5), d, r * (1.02 - .04 * i), d.length / 9, "gun_steel" if i % 2 else "dark_steel", 24, .008))
        for s in (-1, 1): out += piston(a + V((s * r * 1.15, 0, 0)), b + V((s * r * 1.0, 0, -.0)), r * .16)
        return out
    def hoses(a, b, off, r):
        out = []
        for o in off:
            o = V(o); m = (a + b) / 2 + o * 1.35; out.append(hose([a + o, m, b + o * .9], r))
            out += [disc(a + o, m - a - o, r * 1.3, r * 1.1, "gun_steel", 16), disc(b + o * .9, b + o * .9 - m, r * 1.3, r * 1.1, "gun_steel", 16)]
        return out
    node("neck0", vert(n0, n1, .14) + hoses(n0, n1, [(-.20, .02, 0), (.20, .02, 0), (0, .20, 0)], .052), n0, "ring", (1, 0, 0), (-35, 35), (n1 - n0).length)
    node("neck1", vert(n1, n2, .125) + hoses(n1, n2, [(-.19, 0, -.04), (.19, 0, -.04), (0, 0, -.18)], .052), n1, "neck0", (0, 0, 1), (-45, 45), (n2 - n1).length)
    n2p = vert(n2, fp, .11) + hoses(n2, fp, [(-.17, 0, -.03), (.17, 0, -.03)], .048)
    # the big ribbed loop that hangs beside the chin, as in the reference
    big = [fh(.078, .018, .300), fh(.099, -.032, .258), fh(.092, -.062, .208), fh(.064, -.066, .168), fh(.028, -.028, .146), fh(.000, .050, .170)]
    n2p.append(hose(big, .105, "rubber_black", .55))
    path = hc.smooth_path(big, 10)
    for i in range(4, len(path) - 3, 5): n2p.append(ring_of(.106, .007, path[i], path[i + 1] - path[i - 1], "dark_steel"))
    for p, q in ((big[0], big[1]), (big[-1], big[-2])): n2p += [disc(p, q - p, .128, .12, "gun_steel", 28), ring_of(.12, .012, p + (q - p).normalized() * .08, q - p, "brass")]
    n2p.append(hose([fh(-.076, .010, .240), fh(-.074, -.022, .186), fh(-.040, .000, .156), fh(-.005, .065, .170)], .062))
    n2p.append(hc.tube([fh(-.055, .02, .205), fh(-.050, -.02, .160), fh(-.010, -.01, .146), fh(.03, .05, .15)], .036, "glass_amber", 10, smooth=8))
    node("neck2", n2p, n2, "neck1", (1, 0, 0), (-35, 35), (fp - n2).length)
    node("face", None, fp, "neck2", (0, 1, 0), (-30, 30), (FACE_AT - fp).length, obj=face)

    # ---- arm A: syringe ----
    n = axis_of(SA, EA, WA)
    yb, side = yaw_block(SA, EA); node("a0", yb, SA, "ring", (0, 0, 1), (-70, 70))
    a1_axis = (EA - SA).cross(UP).normalized()
    node("a1", segment(SA, EA, a1_axis, .26, .28, .185, 1), SA, "a0", a1_axis, (-70, 80), (EA - SA).length)
    node("a2", segment(EA, WA, n, .23, .26, .175, -1), EA, "a1", n, (-130, 20), (WA - EA).length)
    n3 = axis_of(EA, WA, TA)
    a3 = segment(WA, TA, n3, .24, .27, .17, 1, False)
    a3 += [disc(TA - (TA - WA).normalized() * .06, TA - WA, .19, .16, "cream_enamel", 36, .025), ring_of(.195, .014, TA - (TA - WA).normalized() * .02, TA - WA, "gun_steel")]
    node("a3", a3, WA, "a2", n3, (-100, 100), (TA - WA).length)
    body, plunger, d, L = syringe()
    node("a4", body, TA, "a3", d, (-180, 180), L)
    node("plunger", plunger, TA + d * L * (.77 / 1.76), "a4", d, (0, round(L * .28 / 1.76, 3)), 0, "slide")
    hc.socket("socket_needle", TA + d * (L), (0, 0, 0)); s = bpy.context.scene.objects["socket_needle"]
    q = V((0, -1, 0)).rotation_difference(d); s.rotation_euler = q.to_euler(); bpy.context.view_layer.update(); hc.parent(s, objs["a4"])

    # ---- arm B: cradle grapple ----
    yb, side = yaw_block(SB, EB); node("b0", yb, SB, "ring", (0, 0, 1), (-70, 70))
    b1_axis = (EB - SB).cross(UP).normalized()
    node("b1", segment(SB, EB, b1_axis, .30, .34, .22, -1), SB, "b0", b1_axis, (-60, 80), (EB - SB).length)
    n = axis_of(SB, EB, WB)
    node("b2", segment(EB, WB, n, .28, .32, .21, 1), EB, "b1", n, (-120, 60), (WB - EB).length)
    n = axis_of(EB, WB, LP)
    node("b3", joint_drum(WB, n, .235, .26, 10), WB, "b2", n, (-70, 70), 0)
    node("b4", grapple(), WB, "b3", (LP - WB), (-180, 180), (LP - WB).length)
    parts, a, ax, L, hole = latch()
    node("latch", parts, a, "b4", ax if ax.cross(cradle_point(-.50, -.42, 1.13) - a).z > 0 else -ax, (-5, 55), L)
    e = hc.socket("socket_pin", hole, (0, 0, 0)); e.rotation_euler = V((0, -1, 0)).rotation_difference(ax).to_euler(); bpy.context.view_layer.update(); hc.parent(e, objs["latch"])

    # ---- arm C: screen hand ----
    yb, side = yaw_block(SC, EC); node("c0", yb, SC, "ring", (0, 0, 1), (-70, 70))
    c1_axis = (EC - SC).cross(UP).normalized()
    node("c1", segment(SC, EC, c1_axis, .25, .30, .19, 1), SC, "c0", c1_axis, (-70, 70), (EC - SC).length)
    n = axis_of(SC, EC, FC)
    node("c2", segment(EC, FC, n, .21, .24, .16, -1), EC, "c1", n, (-20, 140), (FC - EC).length)
    n = axis_of(EC, FC, WC)
    node("c3", segment(FC, WC, n, .18, .20, .135, -1), FC, "c2", n, (-110, 60), (WC - FC).length)
    for name, (parts, pivot, axis, par) in hand().items():
        finger = name != "c4"
        node(name, parts, pivot, par, axis, (-60, 25) if finger else (-90, 90), 0 if not finger else .1)
    for nm in rig:
        if nm.startswith("c_finger"):
            i, j = int(nm[8]), int(nm[10])
            nxt = rig.get(f"c_finger{i}_{j + 1}")
            here = V(rig[nm]["pivot"])
            if nxt: rig[nm]["length"] = round((V(nxt["pivot"]) - here).length, 4)
    rig["c4"]["length"] = round((GRIP - WC).length, 4)

    # feeds the player cuts, on the amber tubes
    for nm, tube in (("socket_feed_a", FEED_A), ("socket_feed_b", FEED_B)):
        pts = hc.smooth_path(tube, 12); hc.socket(nm, pts[int(len(pts) * .42)]); hc.parent(bpy.context.scene.objects[nm], objs["ring"])

    if write_rig:
        sockets = {o.name: {"parent": o.parent.name, "position": engine(o.matrix_world.translation - ORIGIN)} for o in bpy.context.scene.objects if o.name.startswith("socket_")}
        chains = {"syringe": ["a0", "a1", "a2", "a3", "a4"], "cradle": ["b0", "b1", "b2", "b3", "b4"], "screen": ["c0", "c1", "c2", "c3", "c4"], "neck": ["neck0", "neck1", "neck2", "face"]}
        doc = {"model": "machines/matron", "units": "metres, degrees; engine axes (Y up, front +Z)", "origin": "ceiling ring centre, 7 m above the floor",
               "notes": "Positive rotation is right-handed about axis. Nodes carry translation only, so every axis is the same in local and model space in the rest pose. range is relative to the rest pose (rest = 0). length is the distance to the next pivot (end effector for the last link).",
               "chains": chains, "end_effectors": {"syringe": engine(TIP - ORIGIN), "cradle": engine(LP - ORIGIN), "screen": engine(GRIP - ORIGIN)}, "nodes": rig, "sockets": sockets}
        save_rig(doc)
    return root


# =====================================================================================================================
# Cradle
# =====================================================================================================================
def channel_cushion(path, width, nchan, puff, mat="upholstery_oxblood", across=8, along=None):
    """Channel-stitched upholstery: a strip that follows `path` [(point, side, normal)] with `nchan` stuffed channels across `width`."""
    rows = []
    for c, s, n in path:
        row = []
        for i in range(nchan * across + 1):
            t = i / (nchan * across); ph = (i % across) / across
            h = puff * (math.sin(math.pi * ph) ** .45 if ph else 0)
            row.append(tuple(V(c) + V(s) * (t - .5) * width + V(n) * h))
        rows.append(row)
    return grid_mesh("cushion", np.array(rows), mat, smooth=50)


def cradle_wheels():
    out = []; wheels = []
    for i, (x, y) in enumerate(((-.66, -.84), (.66, -.84), (-.66, .84), (.66, .84))):
        r = .155
        w = [orient(hc.lathe([(.06, -.052), (r - .045, -.050), (r - .012, -.058), (r, -.040), (r, .040), (r - .012, .058), (r - .045, .050), (.06, .052)], mat="rubber_black", sides=36), (x, y, r), (1, 0, 0))]
        w += [disc((x, y, r), (1, 0, 0), r - .045, .085, "gun_steel", 32), disc((x, y, r), (1, 0, 0), .055, .14, "brushed_steel", 20), ring_of(r - .062, .009, V((x + math.copysign(.047, x), y, r)), (1, 0, 0), "brushed_steel")]
        w.append(bolts([V((x + math.copysign(.043, x), y + .062 * math.cos(k * 1.257), r + .062 * math.sin(k * 1.257))) for k in range(5)], .012, .01, (math.copysign(1, x), 0, 0)))
        wheels.append((f"wheel_{i}", w, V((x, y, r))))
        for s in (-1, 1):
            out.append(side_plate([(y - .05, r - .03), (y + .05, r - .03), (y + .09, r + .17), (y - .09, r + .17)], x + s * .078 - .012, x + s * .078 + .012, "dark_steel", .006))
        out.append(rod((x - .10, y, r), (x + .10, y, r), .022, "brushed_steel", 12))
        out.append(box((.21, .22, .05), (x, y, r + .17), mat="gun_steel", bevel=.012))
    return out, wheels


def build_cradle():
    """Authored front -Y: the foot end faces the player; the bolster runs along -X and round the head end."""
    root_parts = []
    frame_out, wheels = cradle_wheels(); root_parts += frame_out
    def loop(w, l, z, r, mat, wire):
        pts = [(x, y, z) for x, y in hc.rounded_rect(w, l, r, 8)]
        return hc.tube(pts, wire, mat, 12, closed=True)
    root_parts += [loop(1.44, 2.24, .335, .14, "gun_steel", .045), loop(1.50, 2.30, .425, .16, "brushed_steel", .030)]
    root_parts.append(box((1.40, 2.18, .05), (0, 0, .39), mat="dark_steel", bevel=.012))
    for x in (-.735, .735):
        root_parts.append(box((.05, 1.96, .12), (x, 0, .40), mat="gun_steel", bevel=.012))
        root_parts.append(bolts([V((math.copysign(.762, x), -.9 + .2 * i, .40)) for i in range(10)], .016, .012, (math.copysign(1, x), 0, 0), "brushed_steel"))
    root_parts.append(box((1.30, .05, .12), (0, -1.13, .40), mat="gun_steel", bevel=.012))
    root_parts.append(bolts([V((-.55 + .22 * i, -1.156, .40)) for i in range(6)], .016, .012, (0, -1, 0), "brushed_steel"))
    for y in (-.55, 0, .55): root_parts.append(rod((-.70, y, .34), (.70, y, .34), .028, "gun_steel", 10))
    # tube guard loops at the foot corners, and the rail down the open side
    for s in (-1, 1):
        root_parts.append(hc.tube([(s * .72, -.66, .42), (s * .73, -.69, .70), (s * .73, -.82, .78), (s * .72, -1.04, .77), (s * .68, -1.16, .70), (s * .64, -1.17, .42)], .030, "brushed_steel", 12, smooth=10))
        root_parts.append(rod((s * .73, -.69, .58), (s * .66, -1.165, .58), .018, "brushed_steel", 10))
    root_parts.append(hc.tube([(.73, -.45, .42), (.74, -.40, .66), (.74, .55, .70), (.73, .66, .42)], .026, "brushed_steel", 12, smooth=10))
    for y in (-.10, .22): root_parts.append(rod((.74, y, .40), (.74, y, .68), .018, "gun_steel", 8))
    # ---- upholstery ----
    seat = [((-.02 , y, .475 - .02 * (y < -1.0) - .012 * (y < -1.07)), (1, 0, 0), (0, 0, 1)) for y in (-1.10, -1.07, -1.0, -.8, -.4, 0, .4, .8, .98)]
    root_parts.append(channel_cushion(seat, 1.24, 10, .048))
    root_parts.append(box((1.25, 2.10, .085), (-.02, -.05, .452), mat="upholstery_oxblood", bevel=.035))
    # side bolster: rises toward the head end
    def bol(y): return float(np.interp(y, [-1.0, -.8, -.4, 0, .5, 1.0], [.56, .66, .78, .86, .95, 1.02]))
    ys = [-1.0, -.93, -.8, -.6, -.4, -.2, 0, .2, .4, .6, .8, .96]
    def wall(offset, lift):
        rows = []
        prof = [(-.50, .50), (-.555, .56), (-.615, .66), (-.655, .80), (-.665, .93), (-.69, 1.0), (-.74, .99), (-.755, .90), (-.745, .50)]
        for y in ys:
            top = bol(y); end = .55 if y <= -1.0 else (.85 if y <= -.93 else 1.0)
            rows.append([(x if z < .99 else x, y, .47 + (z - .47) * (top - .47) / .53 * end) for x, z in prof])
        return rows
    base = np.array(wall(0, 0))
    # channels run up the wall: stitch grooves every 0.13 m
    fine_y = np.linspace(-1.0, .96, 136); W = np.array([[np.array([np.interp(y, ys, base[:, i, k]) for k in range(3)]) for i in range(base.shape[1])] for y in fine_y])
    for j, y in enumerate(fine_y):
        ph = ((y + 1.0) / .131) % 1.0; h = .030 * (math.sin(math.pi * ph) ** .45)
        W[j, :6, 0] += h
    root_parts.append(grid_mesh("bolster", W, "upholstery_oxblood", smooth=50))
    for j in (0, -1):
        cap = [tuple(p) for p in W[j]]; bm = bmesh.new(); vs = [bm.verts.new(p) for p in cap]; bm.faces.new(vs if j else vs[::-1]); root_parts.append(hc.from_bmesh(bm, "cap", "upholstery_oxblood", smooth=30))
    root_parts.append(hc.tube([tuple(p) for p in W[::8, 6]] + [tuple(W[-1, 6])], .016, "upholstery_oxblood", 8, smooth=4))
    # head-end bolster
    head = []
    for x in np.linspace(-.66, .50, 89):
        ph = ((x + .66) / .132) % 1.0; h = .030 * (math.sin(math.pi * ph) ** .45); top = .99 - .16 * sm(.05, .5, x)
        head.append([(x, .82 - h, .50), (x, .86 - h, .66), (x, .91 - h, .80), (x, .97 - h * .6, top - .03), (x, 1.02, top), (x, 1.09, top - .03), (x, 1.10, .50)])
    root_parts.append(grid_mesh("headrest", np.array(head), "upholstery_oxblood", flip=True, smooth=50))
    root_parts.append(box((.03, .27, .34), (.515, .955, .66), mat="upholstery_oxblood", bevel=.015))
    # shell behind the bolster: cream panels on a tube frame
    for y0, y1 in ((-.92, -.36), (-.33, .30), (.33, .98)):
        pts = [(y0, .42), (y1, .42), (y1, bol(y1) - .05), (y0, bol(y0) - .05)]
        root_parts.append(side_plate(pts, -.792, -.755, "cream_enamel", .012))
        root_parts.append(bolts([V((-.792, y0 + .05, .47)), V((-.792, y1 - .05, .47)), V((-.792, y0 + .05, bol(y0) - .11)), V((-.792, y1 - .05, bol(y1) - .11))], .016, .012, (-1, 0, 0)))
    root_parts.append(hc.tube([(-.775, -.99, .42), (-.775, -.93, bol(-.93) + .02), (-.775, -.4, bol(-.4) + .02), (-.775, .5, bol(.5) + .02), (-.77, 1.05, bol(1.0) + .02), (-.70, 1.13, 1.02), (.30, 1.13, 1.00), (.52, 1.12, .86), (.56, 1.10, .42)], .028, "brushed_steel", 12, smooth=8))
    root_parts.append(side_plate([(1.10, .42), (1.145, .42), (1.145, .96), (1.10, .96)], -.62, .42, "cream_enamel", .012))
    root_parts.append(hc.text("RESCUE  CRADLE  7", .055, (-.797, -.02, .55), (90, 0, -90), "sign_dark"))
    # grab bar the grapple takes
    for x in (.16, .54): root_parts += [rod((x, .83, .80), (x, .83, 1.14), .026, "brushed_steel", 12), disc((x, .83, .86), UP, .045, .06, "gun_steel", 16)]
    root_parts.append(rod((.10, .83, 1.14), (.60, .83, 1.14), .036, "gun_steel", 16))
    root_parts.append(rod((.54, .83, 1.0), (.54, 1.10, .80), .022, "gun_steel", 10))
    # sensor pad in the seat
    root_parts += [box((.30, .30, .02), (-.04, .50, .523), mat="dark_enamel", bevel=.008), ring_of(.10, .009, V((-.04, .50, .536)), UP, "brass"), ring_of(.055, .006, V((-.04, .50, .536)), UP, "copper"), disc((-.04, .50, .534), UP, .028, .012, "lens_red", 20, .002)]
    for x, y in ((-.16, .38), (.08, .38), (-.16, .62), (.08, .62)): root_parts.append(bolts([V((x, y, .533))], .012, .008))
    # clasp hinge posts
    for s in (-1, 1):
        for y in (-.98, -.30): root_parts.append(side_plate([(y - .06, .36), (y + .06, .36), (y + .04, .55), (y - .04, .55)], s * .79 - .018, s * .79 + .018, "dark_steel", .008))
    # sedation feed bay at the head end, outside the shell
    root_parts.append(box((.40, .10, .30), (-.22, 1.19, .62), mat="dark_steel", bevel=.015))
    root_parts.append(hc.tube([(-.36, 1.245, .72), (-.30, 1.265, .60), (-.20, 1.255, .68), (-.10, 1.268, .56), (-.06, 1.235, .50)], .022, "glass_amber", 12, smooth=10))
    for p in ((-.36, 1.245, .72), (-.06, 1.235, .50)): root_parts.append(disc(p, (0, 1, 0), .04, .05, "brass", 20))

    root = hc.join("cradle_body", root_parts, (0, 0, 0))
    kids = []
    for name, parts, pivot in wheels: kids.append(hc.join(name, parts, pivot))
    # ---- the two clasps: broad curved cream bands hinged along the side rails ----
    for name, s, ys_, top in (("clasp_l", -1, (-1.02, -.20), 1.10), ("clasp_r", 1, (-1.00, -.05), 1.02)):
        parts = []
        a, b = ys_; x = s * .80
        path = hc.smooth_path([(x, a, .48), (x - s * .012, a + .10, .74), (x - s * .06, a + .30, .93), (x - s * .14, a + .55, top - .01), (x - s * .21, b, top)], 8)
        n = len(path); taper = list(np.interp(np.linspace(0, 1, n), [0, .15, .7, 1], [1.0, 1.06, .86, .80]))
        outline = [(u, v) for u, v in hc.rounded_rect(.33, .085, .036, 4)]
        parts.append(hc.sweep(path, outline, "cream_enamel", name="band", radii=taper, up=(s * .35, 0, 1)))
        parts.append(hc.tube([p + V((0, 0, .040 * k)) for p, k in zip(path, taper)][3:-3], .011, "cream_enamel", 8))
        tip = path[-1]; d = (path[-1] - path[-4]).normalized()
        parts += [orient(hc.cyl(.165, .15, mat="cream_enamel", sides=28, bevel=.02), tip - d * .02, d), orient(hc.tube([(.168 * math.cos(i / 28 * 6.2832), .168 * math.sin(i / 28 * 6.2832), 0) for i in range(28)], .016, "gun_steel", 6, closed=True), tip + d * .05, d), orient(hc.cyl(.10, .04, mat="dark_steel", sides=20, bevel=0), tip + d * .06, d)]
        for t in (.22, .48):
            p = path[int(t * (n - 1))]; parts.append(bolts([p + V((s * .04, 0, .057)), p + V((-s * .09, 0, .054))], .016, .014))
        pivot = V((s * .80, -.64, .48))
        parts += [rod((s * .80, -1.06, .48), (s * .80, -.24, .48), .036, "gun_steel", 16)]
        parts.append(hc.tube([(s * .80, -.30, .48), (x - s * .02, -.33, .76), path[int(n * .72)] - V((0, 0, .03))], .030, "gun_steel", 10, smooth=8))
        for y in (-1.06, -.24): parts.append(disc((s * .80, y, .48), (0, 1, 0), .058, .05, "brushed_steel", 24))
        kids.append(hc.join(name, parts, pivot))
    # cover over the sedation feed, hinged at its top edge
    cov = [box((.46, .035, .34), (-.22, 1.30, .62), mat="cream_enamel", bevel=.014), rod((-.45, 1.285, .80), (.01, 1.285, .80), .020, "gun_steel", 12), box((.16, .02, .05), (-.22, 1.318, .49), mat="gun_steel", bevel=.008), hc.text("FEED", .06, (-.22, 1.319, .66), (90, 0, 180), "sign_red")]
    cov += [bolts([V((x, 1.318, z)) for x in (-.40, -.04) for z in (.50, .74)], .014, .012, (0, 1, 0))]
    kids.append(hc.join("cover", cov, (-.22, 1.285, .80)))
    # the cradle's own needle, parked in a guide beside the headrest
    nd = [rod((.44, .76, .90), (.44, .76, 1.01), .040, "gun_steel", 16), disc((.44, .76, .90), UP, .050, .03, "brass", 20), rod((.44, .76, .90), (.37, .66, .73), .006, "chrome", 8, .001), disc((.44, .76, 1.02), UP, .028, .03, "glass_amber", 16)]
    kids.append(hc.join("needle", nd, (.44, .76, .95)))
    root_bracket = hc.join("needle_guide", [box((.05, .16, .04), (.44, .84, .93), mat="gun_steel", bevel=.008)], (0, 0, 0))
    root = hc.join("cradle", [root, root_bracket], (0, 0, 0))
    for k in kids: hc.parent(k, root)
    hc.socket("socket_heat", (-.04, .50, .56), to=root)
    for o in hc.family(root):
        if o.type == "MESH": o.data.transform(Matrix.Scale(CRADLE_SCALE, 4))
        o.location *= CRADLE_SCALE
    joints = {f"wheel_{i}": ((1, 0, 0), "rotate", (-180, 180)) for i in range(4)}
    joints.update({"clasp_l": ((0, 1, 0), "rotate", (0, 50)), "clasp_r": ((0, -1, 0), "rotate", (0, 50)), "cover": ((1, 0, 0), "rotate", (0, 110)), "needle": ((-.07, -.10, -.17), "slide", (0, .12))})
    save_rig({"cradle": small_rig(root, joints)})
    return root


# =====================================================================================================================
# Surgical screen
# =====================================================================================================================
def build_screen():
    """Three panels of wet mint glass in a steel tube frame on casters. Origin on the floor under the middle panel."""
    def top(x): return float(np.interp(abs(x), [0, .22, .42, .55, .62, .66], [2.41, 2.41, 2.395, 2.35, 2.27, 2.16]))
    panels = {"screen": (-.22, .22, 0), "panel_l": (-.66, -.22, -1), "panel_r": (.22, .66, 1)}
    fold = 17.0; made = {}
    r = random.Random(11)
    for name, (x0, x1, side) in panels.items():
        parts = []
        xs = np.linspace(x0, x1, 13)
        outline_top = [(x, 0, top(x)) for x in xs]
        path = [(x0, 0, .24)] + outline_top + [(x1, 0, .24)]
        parts.append(hc.tube(path, .022, "brushed_steel", 10))
        for z in (.24, .42): parts.append(rod((x0, 0, z), (x1, 0, z), .018, "brushed_steel", 8))
        P = np.array([[(x, .0, .43 + (top(x) - .02 - .43) * t) for x in xs] for t in np.linspace(0, 1, 5)])
        parts.append(grid_mesh("glass", P, "glass_mint"))
        for i in range(70):                                   # condensation beads
            x = r.uniform(x0 + .03, x1 - .03); z = r.uniform(.5, top(x) - .08)
            parts.append(hc.sphere(r.uniform(.0025, .0065), (x, -.002, z), (1, .45, 1.25), "glass_clear", 3))
        for x in (x0 + .02, x1 - .02):
            for z in (.55, 1.35, 2.1): parts.append(box((.035, .045, .06), (x, 0, z), mat="gun_steel", bevel=.008))
        xc = x0 + .05 if side < 0 else x1 - .05 if side > 0 else None
        for x in ([xc] if xc is not None else [x0 + .07, x1 - .07]):
            parts += [rod((x, 0, .24), (x, 0, .13), .018, "gun_steel", 10), box((.07, .09, .03), (x, .015, .13), mat="gun_steel", bevel=.008)]
            for s in (-1, 1): parts.append(side_plate([(.0, .055), (.05, .055), (.055, .12), (-.01, .12)], x + s * .026 - .005, x + s * .026 + .005, "dark_steel", .003))
            parts += [orient(cyl(.058, .036, mat="rubber_black", sides=24, bevel=.012), (x, .032, .058), (1, 0, 0)), disc((x, .032, .058), (1, 0, 0), .022, .05, "brushed_steel", 12)]
        if side:
            hinge = V((x0 if side > 0 else x1, 0, 0))
            M = Matrix.Translation(hinge) @ Matrix.Rotation(math.radians(fold * side), 4, "Z") @ Matrix.Translation(-hinge)
            place(parts, M)
            for z in (.7, 1.75): parts.append(disc((hinge.x, 0, z), UP, .030, .12, "gun_steel", 16))
            made[name] = hc.join(name, parts, hinge)
        else:
            made[name] = hc.join("surgical_screen", parts, (0, 0, 0))
    root = made["screen"]
    for n in ("panel_l", "panel_r"): hc.parent(made[n], root)
    hc.socket("socket_grip", (.12, 0, 2.41), to=root)
    save_rig({"surgical_screen": small_rig(root, {"panel_l": ((0, 0, 1), "rotate", (-60, 17)), "panel_r": ((0, 0, 1), "rotate", (-17, 60))})})
    return root


# =====================================================================================================================
# previews
# =====================================================================================================================
def at_origin(root):
    """The ceiling mount goes to (0, 0, 0): the engine hangs it 7 m above the floor."""
    root.location = (0, 0, 0); bpy.context.view_layer.update(); return root


def scene(views):
    """All three models placed as in the reference, shot from the reference camera and from close up."""
    hc.reset(); random.seed("scene")
    roots = []
    m = build_matron(False); roots.append(m)
    c = build_cradle(); c.location = CRADLE_AT; c.rotation_euler = (0, 0, math.radians(CRADLE_YAW)); roots.append(c)
    s = build_screen(); s.location = SCREEN_AT; s.rotation_euler = (0, 0, math.radians(SCREEN_YAW)); roots.append(s)
    bpy.context.view_layer.update()
    tris = [hc.stats(hc.family(r)) for r in roots]; print("TRIS matron/cradle/screen", tris, flush=True)
    for v in views: shot(v, roots)


def shot(v, roots):
    fc = fh(0, -.11, .262)
    nf = (face_matrix().to_3x3() @ V((0, -1, 0))).normalized()
    syr = TA.lerp(TIP, .5)
    cams = {
        "ref": dict(camera=[REF_CAM], size=(1672, 941), focus=(-.5, 5.6, 2.4), radius=3.0),
        "face": dict(camera=[(tuple(fc + nf * 3.5 + V((0, 0, -.3))), tuple(fc + V((0, 0, .02))), 36)], size=(1100, 900), focus=tuple(fc), radius=1.4),
        "face34": dict(camera=[(tuple(fc + rz(34) @ nf * 3.0), tuple(fc), 36), (tuple(fc + rz(-72) @ nf * 3.2), tuple(fc), 36)], size=(800, 800), focus=tuple(fc), radius=1.4),
        "syringe": dict(camera=[(tuple(syr + V((.5, -1.9, -.25))), tuple(syr + V((0, 0, .05))), 52)], size=(900, 900), focus=tuple(syr), radius=1.1),
        "latch": dict(camera=[((-.55, 3.75, 2.05), (-.35, 5.7, 1.2), 44)], size=(1100, 800), focus=(-.3, 5.6, 1.2), radius=1.2),
        "hand": dict(camera=[(tuple(GRIP + V((-.75, -1.15, -.05))), tuple(GRIP + V((0, 0, .05))), 48), (tuple(GRIP + V((.9, .7, .45))), tuple(GRIP), 48)], size=(800, 800), focus=tuple(GRIP), radius=1.0),
        "cradle": dict(camera=[((-2.75, 3.05, 2.05), (-.75, 5.55, .62), 48), ((1.55, 7.6, 1.9), (-.7, 5.6, .6), 48)], size=(900, 700), focus=(-.75, 5.55, .7), radius=1.5),
        "all": dict(camera=[((-7.0, -1.6, 3.4), (-.2, 6.0, 3.2), 50), ((8.5, 3.5, 4.2), (0, 6.0, 3.2), 50)], size=(1000, 900), focus=(0, 6, 3), radius=3.5),
    }
    kw = cams[v]
    if v in ("syringe",):
        rr = [roots[0]]
    elif v in ("face", "face34"):
        rr = [roots[0]]
    else:
        rr = roots
    hc.preview(f"matron_{v}", rr, floor=v not in ("face", "face34"), columns=2 if len(kw["camera"]) > 1 else 1, **kw)


if __name__ == "__main__":
    if "scene" in hc.ARGS:
        views = [a for a in hc.ARGS if a != "scene" and not a.startswith("--")] or ["ref", "face", "face34", "syringe", "latch", "hand", "cradle", "all"]
        scene(views)
    else:
        hc.main({
            "machines/matron": lambda: (at_origin(build_matron()), {"views": ("front", "three", "side", "back"), "floor": False}),
            "machines/cradle": lambda: (build_cradle(), {"views": ("three", "front", "side", "back")}),
            "machines/surgical_screen": lambda: (build_screen(), {"views": ("three", "front", "side", "back")}),
        })
