"""Set pieces: the liner's flank, desks, customs bench, transformer, ward curtain, mural, posters, gallery, board housing.

    python tools/blend.py assets_src/blender/setpieces.py [names] --preview

Front of every model is -Y (engine +Z at yaw 0). Writes assets/models/setpieces/.
"""
import math, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, bpy
import numpy as np
import hc
from mathutils import Vector

P = "setpieces/"
TAU = math.tau
cyl, lathe, prism, text = hc.cyl, hc.lathe, hc.prism, hc.text


def box(size, loc=(0, 0, 0), mat="cream_enamel", bevel=.004, segments=2, rot=(0, 0, 0)):
    return hc.box(size, loc, rot, mat, bevel, segments)


def join(name, parts, origin=(0, 0, 0)):
    bpy.context.view_layer.update()  # parts turned or moved after they were made must have their matrices
    return hc.join(name, parts, origin)


def root(name, kids):
    e = bpy.data.objects.new(P.rstrip("/") + "_" + name, None)
    bpy.context.scene.collection.objects.link(e)
    for k in kids:
        hc.parent(k, e)
    return e


def rod(a, b, r, mat="brushed_steel", sides=10):
    a, b = Vector(a), Vector(b)
    d = b - a
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return cyl(r, d.length, tuple((a + b) / 2), tuple(math.degrees(v) for v in q.to_euler()), mat, bevel=0, sides=sides)


class Mesh:
    """Loose faces collected into one object; every face is turned to look along `want`."""

    def __init__(self):
        self.v, self.f, self.b = [], [], []

    def face(self, pts, want=(0, -1, 0), grime=0.0):
        a, b, c = Vector(pts[0]), Vector(pts[1]), Vector(pts[2])
        n = (b - a).cross(c - a)
        if n.length < 1e-10 and len(pts) > 3:
            n = (c - a).cross(Vector(pts[3]) - a)
        pts = list(pts)
        if n.dot(Vector(want)) < 0:
            pts.reverse()
        k = len(self.v)
        self.v += [tuple(p) for p in pts]
        self.b += [grime] * len(pts)
        self.f.append(list(range(k, k + len(pts))))

    def make(self, name, mat, preset=False, smooth=30):
        bm = bmesh.new()
        vs = [bm.verts.new(v) for v in self.v]
        for f in self.f:
            bm.faces.new([vs[i] for i in f])
        o = hc.from_bmesh(bm, name, mat, smooth=smooth)
        if preset:
            masks(o, self.b)
        return o


def masks(o, grime=0.0):
    """Clean masks (no occlusion, no wear) for flat work that vertex occlusion would blotch."""
    n = len(o.data.vertices)
    c = np.zeros((n, 4), np.float32)
    c[:, 0] = c[:, 3] = 1
    c[:, 2] = grime if np.isscalar(grime) else np.asarray(grime, np.float32)[:n]
    at = o.data.color_attributes.new("masks", "FLOAT_COLOR", "POINT")
    at.data.foreach_set("color", c.ravel())
    o.data.color_attributes.active_color = at
    hc.box_uv(o)
    return o


def worn(o, floor=None, others=(), amount=1.0):
    """Finish, then paint the wear the engine needs to chip: hard on bevel crests and on low parts by the floor."""
    hc.finish(o, others=others)
    at = o.data.color_attributes["masks"]
    me = o.data
    zs = [(o.matrix_world @ v.co).z for v in me.vertices]
    tall = [0.0] * len(zs)
    for p in me.polygons:
        h = max(zs[i] for i in p.vertices) - min(zs[i] for i in p.vertices)
        for i in p.vertices:
            tall[i] = max(tall[i], h)
    r = random.Random(7)
    for i in range(len(zs)):
        c = list(at.data[i].color)
        if amount == 0:
            c[1] = 0.0
        elif c[1] > .05:
            c[1] = min(1.0, c[1] * 1.6 * amount)
            c[2] = max(c[2], .25)
        if floor is not None and zs[i] - floor < .16 and tall[i] < .2:
            c[1] = max(c[1], (.55 + .45 * r.random()) * amount)
            c[2] = max(c[2], .4 + .4 * r.random())
        at.data[i].color = c
    return o


# ---------------------------------------------------------------- flat pictures (mural, posters)
def clip(poly, a, b, c):
    """Keep the part of polygon where a*x + b*z <= c."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        dp, dq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if dp <= 0:
            out.append(p)
        if dp * dq < 0:
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def circle(cx, cz, rx, rz=None, n=64, tilt=0.0, a0=0, a1=360):
    rz = rx if rz is None else rz
    t = math.radians(tilt)
    pts = []
    full = a1 - a0 >= 360
    for i in range(n if full else n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        x, z = math.cos(a) * rx, math.sin(a) * rz
        pts.append((cx + x * math.cos(t) - z * math.sin(t), cz + x * math.sin(t) + z * math.cos(t)))
    return pts


class Picture:
    """Flat enamel shapes on a wall at y=y0, clipped to a rectangle; later shapes lie in front."""

    def __init__(self, w, h, at=(0, 0), y0=-.02, step=.0006):
        self.rect = (at[0] - w / 2, at[0] + w / 2, at[1] - h / 2, at[1] + h / 2)
        self.y, self.step, self.parts = y0, step, {}

    def add(self, poly, mat):
        x0, x1, z0, z1 = self.rect
        for a, b, c in ((-1, 0, -x0), (1, 0, x1), (0, -1, -z0), (0, 1, z1)):
            poly = clip(poly, a, b, c)
            if len(poly) < 3:
                return
        self.y -= self.step
        m = self.parts.setdefault(mat, Mesh())
        m.face([(x, self.y, z) for x, z in poly])

    def rect_(self, x, z, w, h, mat):
        self.add([(x - w / 2, z - h / 2), (x + w / 2, z - h / 2), (x + w / 2, z + h / 2), (x - w / 2, z + h / 2)], mat)

    def band(self, cx, cz, r0x, r0z, r1x, r1z, a0, a1, mat, tilt=0.0, n=60):
        o = circle(cx, cz, r1x, r1z, n, tilt, a0, a1)
        i = circle(cx, cz, r0x, r0z, n, tilt, a0, a1)
        for k in range(len(o) - 1):
            self.add_seg([i[k], o[k], o[k + 1], i[k + 1]], mat)

    def add_seg(self, quad, mat):
        keep = self.y
        self.add(quad, mat)
        self.y = keep

    def layer(self):
        self.y -= self.step

    def text(self, s, size, x, z, mat, spacing=1.0):
        self.y -= self.step
        t = text(s, size, (x, self.y - .001, z), mat=mat, spacing=spacing)
        self.words = getattr(self, "words", []) + [t]

    def build(self, name):
        made = [m.make(f"{name}_{k}", k, preset=True) for k, m in self.parts.items() if m.f]
        for t in getattr(self, "words", []):
            masks(t)
            made.append(t)
        o = join(name, made)
        return o


def frame_moulding(w, h, bar, depth, mat, y=0.0, bev=.012, name="frame"):
    """Four bevelled bars round a w x h opening, standing from y back to y-depth."""
    parts = []
    for x, z, sx, sz in ((0, h / 2 + bar / 2, w + 2 * bar, bar), (0, -h / 2 - bar / 2, w + 2 * bar, bar),
                         (-w / 2 - bar / 2, 0, bar, h), (w / 2 + bar / 2, 0, bar, h)):
        parts.append(box((sx, depth, sz), (x, y - depth / 2, z), mat, bev, 2))
    return parts


# ---------------------------------------------------------------- 1. the liner's flank
def _hl(z):
    return 13.0 - 3.6 * max(0.0, (-z - 2.5) / 4.5) ** 2 - 1.4 * max(0.0, (z - 2.5) / 3.0) ** 2


def _zb(x):
    return -7.0 + 1.7 * (abs(x) / 13) ** 3


def _zt(x):
    return 4.75 + .65 * (max(0.0, abs(x) - 9.2) / 3.8) ** 2


def _surf(x, z):
    return -.35 + 2.6 * (max(0.0, abs(x) - 6.6) / 6.4) ** 2 + 2.2 * (max(0.0, abs(z) - 2.8) / 4.2) ** 2


def _on(x, z, off=0.0):
    z = min(max(z, _zb(x)), _zt(x))
    x = min(max(x, -_hl(z)), _hl(z))
    return (x, _surf(x, z) + off, z)


def liner_window_section():
    r = random.Random(12)
    OW, OH = 5.9, 1.05  # no plating inside this: the great window's frame covers the rest
    hull, under, red, rivets = Mesh(), Mesh(), Mesh(), Mesh()
    zs = [-7.0, -6.2, -5.75, -4.8, -4.55, -3.25, -2.9, -1.5, -1.05, 0, 1.05, 1.5, 2.9, 3.2, 4.45, 5.4]

    def plate(m, x0, x1, z0, z1, off, grime):
        nx, nz = 3, 2
        for i in range(nx):
            for k in range(nz):
                q = [_on(x0 + (x1 - x0) * a / nx, z0 + (z1 - z0) * b / nz, off) for a, b in ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))]
                if (Vector(q[1]) - Vector(q[0])).length + (Vector(q[2]) - Vector(q[3])).length < .02 or abs(q[2][2] - q[0][2]) + abs(q[3][2] - q[1][2]) < .02:
                    continue
                m.face(q, grime=grime)

    def rivet(x, z, off):
        if z < _zb(x) + .08 or z > _zt(x) - .08 or abs(x) > _hl(z) - .08:
            return
        c = [Vector(_on(x + dx, z + dz, off)) for dx, dz in ((-.045, 0), (0, -.045), (.045, 0), (0, .045))]
        tip = Vector(_on(x, z, off - .025))
        for i in range(4):
            rivets.face([c[i], c[(i + 1) % 4], tip], grime=.1)

    # a dark skin behind the plates so the seams read as shadow lines
    xs = sorted([-13 + i * 26 / 48 for i in range(49)] + [-OW, OW])
    for x0, x1 in zip(xs, xs[1:]):
        for k in range(len(zs) - 1):
            z0, z1 = zs[k], zs[k + 1]
            if x0 >= -OW and x1 <= OW and z0 >= -OH and z1 <= OH:
                continue
            q = [_on(x0, z0, .09), _on(x1, z0, .09), _on(x1, z1, .09), _on(x0, z1, .09)]
            if abs(q[2][2] - q[0][2]) + abs(q[3][2] - q[1][2]) > .02:
                under.face(q, grime=.3)
    for k in range(len(zs) - 1):
        z0, z1 = zs[k], zs[k + 1]
        lap = -.03 if k % 2 else 0.0
        x = -13.0 - r.random() * 1.5
        while x < 13:
            x2 = x + r.uniform(1.7, 2.7)
            if z0 >= -OH and z1 <= OH:  # split round the window
                spans = [(x, min(x2, -OW)), (max(x, OW), x2)]
            else:
                spans = [(x, x2)]
            for a, b in spans:
                if b - a < .1 or b < -13 or a > 13:
                    continue
                m = red if z1 <= -4.79 and z0 >= -5.76 else hull
                plate(m, a + .012, b - .012, z0 + .012, z1 - .012, lap, r.choice((0, .05, .12, .22, .34, .5)))
                if z1 - z0 > .4:
                    n = max(2, int((z1 - z0) / .24))
                    for j in range(n):
                        rivet(a + .09, z0 + (z1 - z0) * (j + .5) / n, lap)
                    n = int((b - a) / .32)
                    for j in range(n):
                        rivet(a + .1 + (b - a - .2) * (j + .5) / max(n, 1), z1 - .09, lap)
            x = x2

    # ledges: decks that throw their own shadow lines, rails on the two promenades
    ledges, rails, trim = Mesh(), [], Mesh()

    def strip(m, z0, z1, out, x0=-13.0, x1=13.0, n=64, grime=0.0):
        for i in range(n):
            a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
            q = lambda x, z, off: _on(x, z, off)
            f0, f1, f2, f3 = q(a, z0, -out), q(b, z0, -out), q(b, z1, -out), q(a, z1, -out)
            m.face([f0, f1, f2, f3], grime=grime)
            m.face([f3, f2, q(b, z1, .05), q(a, z1, .05)], (0, -.2, 1), grime)
            m.face([f0, f1, q(b, z0, .05), q(a, z0, .05)], (0, -.2, -1), grime)

    for z, t, out in ((2.9, .26, .42), (-3.15, .24, .34), (-5.9, .16, .16)):
        strip(ledges, z, z + t, out, grime=.08)
    for x in np.arange(-13, 13.01, 1 / 1.0):
        for z, top in ((2.9 + .26, 3.66),):
            if abs(x) > _hl(z) - .15:
                continue
            a, b = Vector(_on(x, z, -.38)), Vector(_on(x, top, -.38))
            rails.append(rod(a, b, .028, "cream_clean", 5))
    for i in range(52):
        a, b = -13 + i * .5, -13 + (i + 1) * .5
        if max(abs(a), abs(b)) > _hl(3.66) - .15:
            continue
        rails.append(rod(_on(a, 3.66, -.38), _on(b, 3.66, -.38), .035, "cream_clean", 5))
    strip(trim, -4.6, -4.5, .06)
    strip(trim, 4.3, 4.37, .06)
    # caps along the sheer line and the keel so the silhouette is one curve
    for i in range(96):
        a, b = -13 + i * 26 / 96, -13 + (i + 1) * 26 / 96
        for zf, up in ((_zt, 1), (_zb, -1)):
            p0, p1 = _on(a, zf(a), -.22), _on(b, zf(b), -.22)
            q0, q1 = _on(a, zf(a) - .2 * up, -.22), _on(b, zf(b) - .2 * up, -.22)
            if abs(p0[0] - p1[0]) < .02:
                continue
            ledges.face([p0, p1, q1, q0], grime=.1)
            ledges.face([p0, p1, (p1[0], p1[1] + .5, p1[2]), (p0[0], p0[1] + .5, p0[2])], (0, 0, up), .1)

    # ---- windows: rows of cabins; a third dark, the rest warm at two strengths
    wins = {"win_dark": Mesh(), "win_dim": Mesh(), "win_bright": Mesh()}
    frames = Mesh()

    def window(cx, cz, w, h, rad, kind=None, surf=_surf, off=-.11):
        kind = kind or r.choices(("win_dark", "win_dim", "win_bright"), (34, 38, 28))[0]
        inner = hc.rounded_rect(w, h, rad, 3)
        outer = hc.rounded_rect(w + .15, h + .15, rad + .07, 3)
        at = lambda p, d: (cx + p[0], surf(cx + p[0], cz + p[1]) + d, cz + p[1])
        for i in range(len(inner)):
            j = (i + 1) % len(inner)
            frames.face([at(outer[i], off), at(outer[j], off), at(inner[j], off), at(inner[i], off)])
            frames.face([at(outer[i], off), at(outer[j], off), at(outer[j], .02), at(outer[i], .02)], (outer[i][0], 0, outer[i][1]))
            frames.face([at(inner[i], off), at(inner[j], off), at(inner[j], off + .05), at(inner[i], off + .05)], (-inner[i][0], 0, -inner[i][1]))
        wins[kind].face([at(p, off + .045) for p in inner])

    def row(z, w, h, rad, pitch, gap=.0, near=0.0):
        x = -12.6
        k = 0
        while x <= 12.6:
            if abs(x) <= _hl(z) - w and abs(x) >= near and _zb(x) + h < z < _zt(x) - h / 2 and r.random() > gap:
                window(x, z, w, h, rad)
            k += 1
            x += pitch * (1.55 if k % 7 == 0 else 1.0)

    row(-6.55, .26, .26, .129, 1.25, .1)
    row(-3.9, .42, .66, .2, .92, .04)
    row(-2.2, .52, .9, .24, 1.08, .04)
    row(-.72, .34, .5, .16, .78, .06, near=7.0)
    row(.72, .34, .5, .16, .78, .06, near=7.0)
    row(2.15, .56, .86, .26, 1.0, .03)
    row(3.9, .7, .58, .14, .98, .0)

    # ---- upper works: two rounded deckhouses, their windows, masts and two red lamps
    tiers, tier_lines = [], []
    for z0, z1, half, y in ((4.7, 6.05, 9.0, .15), (6.05, 6.72, 5.6, .45)):
        pts = hc.rounded_rect(half * 2, z1 - z0, .5, 6, at=(0, (z0 + z1) / 2))
        tiers.append(prism(pts, 1.2, (0, y + .6, 0), mat="cream_enamel", bevel=.03))
        tier_lines.append(box((half * 2 - .3, 1.5, .09), (0, y + .55, z1 + .02), "cream_clean", .025))
        x = -half + .55
        while x < half - .5:
            window(x, (z0 + z1) / 2 + .02, .34, (z1 - z0) * .5, .1, surf=lambda a, b, y=y: y, off=-.08)
            x += .62
    masts, beacons = [], []
    for x, top in ((-6.8, 7.0), (-2.2, 7.45), (7.4, 6.9)):
        masts.append(rod((x, .9, 5.0), (x, .9, top), .045, "dark_steel", 6))
        masts.append(rod((x - .45, .9, top - .35), (x + .45, .9, top - .35), .022, "dark_steel", 5))
        beacons.append(hc.sphere(.09, (x, .9, top + .05), mat="lamp_red", rings=8))
    lamps = join("beacons", beacons)
    masks(lamps)
    # ---- the great window: rounded frame 11.4 x 1.8 clear, a deep reveal and a lit lip
    ring = lambda w, h, rad: hc.rounded_rect(w, h, rad, 8)
    clear = ring(11.4, 1.8, .34)
    great = [prism(ring(12.7, 3.1, .95), .2, (0, -.47, 0), mat="cream_enamel", bevel=.05, holes=[ring(12.0, 2.4, .62)]),
             prism(ring(12.05, 2.45, .65), .16, (0, -.6, 0), mat="brass", bevel=.045, holes=[ring(11.62, 2.02, .45)]),
             prism(ring(11.64, 2.04, .46), .62, (0, -.24, 0), mat="dark_enamel", bevel=.012, holes=[clear])]
    lip = prism(ring(11.5, 1.9, .39), .02, (0, -.3, 0), mat="window_glow", bevel=0, holes=[ring(11.42, 1.82, .35)])
    back = prism(ring(11.6, 2.0, .44), .02, (0, .11, 0), mat="screen_dark", bevel=0)
    studs = []
    for i in range(70):
        a = i / 70
        per = 2 * (11.55 + 1.95)
        s = a * per
        if s < 11.55: q = (-5.775 + s, 1.375)
        elif s < 13.5: q = (6.18, .975 - (s - 11.55))
        elif s < 25.05: q = (5.775 - (s - 13.5), -1.375)
        else: q = (-6.18, -.975 + (s - 25.05))
        studs.append(hc.sphere(.05, (q[0], -.57, q[1]), (1, .6, 1), "brass", rings=6))

    hull_o = join("hull", [hull.make("h", "navy_paint", True), under.make("u", "dark_steel", True), rivets.make("rv", "navy_paint", True)])
    boot = red.make("boot_topping", "red_paint", True)
    led = join("ledges", [ledges.make("l", "cream_enamel", True)] + [masks(o) for o in rails])
    gold = trim.make("gold_lines", "gold_trim", True)
    fr_o = frames.make("window_frames", "cream_clean", True)
    w_o = [m.make(k, {"win_dark": "screen_dark", "win_dim": "window_glow", "win_bright": "lamp_warm"}[k], True) for k, m in wins.items()]
    upper = join("upper_works", tiers + tier_lines + masts)
    gf = join("great_frame", great + studs)
    masks(lip)
    lip.name = "great_glow"
    masks(back)
    back.name = "great_back"
    nodes = [hull_o, boot, led, gold, fr_o, *w_o, upper, lamps, gf, lip, back]
    sock = hc.socket("board", (0, 0, 0))
    e = root("liner_window_section", nodes + [sock])
    return e, {"camera": [((0, -32, 0), (0, 0, 0), 50), ((-18, -27, -5), (0, 0, .3), 52), ((-9, -9, -1), (-5, 0, -.3), 55), ((12, -10, 4), (8, 0, 3), 55)], "floor": False, "size": (1100, 700)}


# ---------------------------------------------------------------- 2. ticket desks
def _panels(x0, x1, y, z0, z1, n, mat, mould, depth=.03):
    """Raised panels in mouldings across a front face at y (faces -Y)."""
    parts = []
    w = (x1 - x0) / n
    for i in range(n):
        cx = x0 + w * (i + .5)
        pw, ph = w - .16, z1 - z0
        for dx, dz, sx, sz in ((0, ph / 2, pw, .05), (0, -ph / 2, pw, .05), (-pw / 2 + .025, 0, .05, ph - .05), (pw / 2 - .025, 0, .05, ph - .05)):
            parts.append(box((sx, depth, sz), (cx + dx, y - depth / 2, (z0 + z1) / 2 + dz), mould, .012))
        parts.append(box((pw - .18, depth * .7, ph - .17), (cx, y - depth * .35, (z0 + z1) / 2), mat, .016))
    return parts


def _ticket_desk(name, w, lamp_x, till_x, sign_x, title):
    h, hw = 1.25, w / 2
    wood = [box((w - .1, .9, 1.02), (0, .02, .66), "wood_walnut", .008)]
    bays = max(3, round(w / .9))
    wood += _panels(-hw + .12, hw - .12, -.43, .27, 1.03, bays, "wood_walnut", "wood_walnut")
    for i in range(bays + 1):
        x = -hw + .12 + (w - .24) * i / bays
        wood.append(box((.09, .06, 1.02), (x, -.455, .66), "wood_walnut", .016))
    for sx in (-1, 1):
        wood.append(box((.1, 1.0, 1.04), (sx * (hw - .06), .02, .66), "wood_walnut", .02))
    wood.append(box((w - .04, .08, .07), (0, -.47, 1.155), "wood_walnut", .02))
    # staff side: two shelves in an open carcass
    for z in (.45, .8):
        wood.append(box((w - .3, .16, .035), (0, .54 - .04, z), "wood_walnut", .006))
    for x in np.linspace(-hw + .15, hw - .15, bays):
        wood.append(box((.04, .1, 1.0), (x, .51, .66), "wood_walnut", .006))
    metal = [box((w - .12, .86, .12), (0, .04, .075), "dark_steel", .006),
             box((w - .08, .03, .14), (0, -.415, .09), "brushed_steel", .008),
             box((w, 1.1, .05), (0, 0, h - .025), "brushed_steel", .012, 3),
             box((w - .02, .02, .025), (0, -.548, h - .055), "brass", .006)]
    for sx in (-1, 1):
        metal.append(box((.03, .9, .14), (sx * (hw - .02), .04, .09), "brushed_steel", .008))
        for y in (-.36, .4):
            metal.append(cyl(.035, .03, (sx * (hw - .14), y, .015), mat="gun_steel", sides=12))
    screws = [(x, -.432, z) for x in np.linspace(-hw + .2, hw - .2, int(w * 4)) for z in (.09,)]
    metal.append(hc.bolts(screws, .012, .008, (0, -1, 0), "brass"))
    # foot rail
    metal.append(rod((-hw + .1, -.53, .2), (hw - .1, -.53, .2), .022, "brass", 14))
    for x in np.linspace(-hw + .25, hw - .25, bays):
        metal.append(rod((x, -.53, .2), (x, -.43, .2), .012, "brass", 8))
    # till
    tx, tz = till_x, h
    till = [box((.44, .4, .05), (tx, .12, tz + .025), "dark_steel", .012),
            box((.4, .34, .14), (tx, .13, tz + .12), "brass", .03, 3),
            box((.38, .2, .09), (tx, .2, tz + .23), "brass", .03, 3),
            box((.3, .02, .07), (tx, .095, tz + .235), "dark_enamel", .004),
            box((.24, .004, .035), (tx, .083, tz + .237), "lamp_amber", 0),
            box((.36, .16, .012), (tx, -.005, tz + .165), "dark_enamel", .003, rot=(24, 0, 0))]
    for i in range(7):
        for k in range(3):
            till.append(cyl(.015, .016, (tx - .14 + i * .047, -.055 + k * .045, tz + .158 + k * .02), (24, 0, 0), "porcelain", sides=10))
    till += [rod((tx + .2, .17, tz + .13), (tx + .27, .17, tz + .13), .012, "chrome"), rod((tx + .27, .17, tz + .13), (tx + .27, .17, tz + .22), .01, "chrome"),
             hc.sphere(.022, (tx + .27, .17, tz + .23), mat="wood_walnut", rings=8)]
    # lamp: a banker's lamp, its tube a node of its own
    lx = lamp_x
    lamp = [lathe([(0, 0), (.11, 0), (.11, .012), (.05, .03), (.018, .04), (0, .04)], (lx, .1, h), mat="brass", sides=24),
            rod((lx, .1, h + .03), (lx, .1, h + .31), .012, "brass"), rod((lx, .1, h + .31), (lx, .02, h + .34), .012, "brass")]
    half = [(-math.cos(a) * .085, math.sin(a) * .07) for a in np.linspace(0, math.pi, 14)]
    shade = prism(half + [(p[0] * .82, p[1] * .8) for p in half[::-1]], .36, (0, 0, 0), mat="mint_paint", bevel=.004)
    shade.rotation_euler = (0, 0, math.radians(90))
    shade.location = (lx, .02, h + .335)
    lamp.append(shade)
    for dx in (-.182, .182):
        cap = prism(half, .012, (0, 0, 0), mat="brass", bevel=.002)
        cap.rotation_euler = (0, 0, math.radians(90))
        cap.location = (lx + dx, .02, h + .335)
        lamp.append(cap)
    glow = rod((lx - .15, .02, h + .355), (lx + .15, .02, h + .355), .018, "lamp_amber", 10)
    # sign rail above the front edge
    sx0 = sign_x
    sign = [rod((sx0 - .55, -.4, h), (sx0 - .55, -.4, h + .42), .014, "brass"), rod((sx0 + .55, -.4, h), (sx0 + .55, -.4, h + .42), .014, "brass"),
            rod((sx0 - .6, -.4, h + .42), (sx0 + .6, -.4, h + .42), .012, "brass"),
            box((1.04, .022, .17), (sx0, -.4, h + .29), "sign_dark", .006),
            box((1.08, .03, .014), (sx0, -.4, h + .382), "brass", .004), box((1.08, .03, .014), (sx0, -.4, h + .2), "brass", .004),
            text(title, .085, (sx0, -.415, h + .29)), text(title, .085, (sx0, -.385, h + .29), rot=(90, 0, 180))]
    for x in (sx0 - .55, sx0 + .55):
        sign += [cyl(.035, .02, (x, -.4, h + .01), mat="brass", sides=16), hc.sphere(.022, (x, -.4, h + .43), mat="brass", rings=8),
                 rod((x, -.4, h + .29), (x + (.03 if x < sx0 else -.03), -.4, h + .29), .006, "brass")]
    body = join("body", wood)
    fit = join("fittings", metal)
    nodes = [body, fit, join("till", till), join("lamp", lamp), join("lamp_glow", [glow]), join("sign", sign)]
    for o in nodes:
        worn(o, floor=0.0 if o in (body, fit) else None, others=[q for q in nodes if q is not o])
    return root(name, nodes + [hc.socket("lamp_light", (lx, .02, h + .3))])


def ticket_desk_3m6():
    return _ticket_desk("ticket_desk_3m6", 3.6, -1.45, 1.15, .3, "TICKETS")


def ticket_desk_5m5():
    return _ticket_desk("ticket_desk_5m5", 5.5, -2.35, 1.9, .45, "ARRIVALS")


# ---------------------------------------------------------------- 3. customs bench
def customs_bench():
    top = 1.0
    body = [box((3.92, .84, .7), (0, .03, .5), "dark_enamel", .012)]
    body += _panels(-1.9, 1.9, -.39, .24, .78, 4, "dark_enamel", "wood_walnut", .034)
    for x in (-1.93, -.95, 0, .95, 1.93):
        body.append(box((.08, .06, .7), (x, -.42, .5), "wood_walnut", .016))
    body.append(box((4.0, .07, .07), (0, -.43, .875), "wood_walnut", .02))
    for x in np.linspace(-1.75, 1.75, 4):
        body.append(box((.6, .02, .035), (x, .458, .62), "brushed_steel", .006))
        body.append(box((.82, .016, .52), (x, .452, .5), "dark_enamel", .008))
    kick = [box((3.86, .78, .14), (0, .04, .08), "dark_steel", .006), box((3.96, .025, .15), (0, -.39, .09), "brushed_steel", .008)]
    for sx in (-1, 1):
        kick.append(box((.025, .86, .15), (sx * 1.975, .02, .09), "brushed_steel", .008))
    # roller bed between steel rails, rollers' crowns at the bench height; the scale plate at the right end
    bed = [box((3.96, .84, .03), (0, .02, .86), "gun_steel", .006)]
    for y in (-.42, .46):
        bed.append(box((4.0, .06, .13), (0, y, .945), "brushed_steel", .012))
        bed.append(hc.bolts([(x, y - .031, .93) for x in np.arange(-1.9, 1.95, .19)], .012, .008, (0, -1, 0), "gun_steel"))
    rollers = []
    for x in np.arange(-1.92, .98, .098):
        rollers.append(cyl(.04, .8, (x, .02, top - .04), (90, 0, 0), "chrome", bevel=.006, sides=16))
    scale = [box((.82, .78, .07), (1.52, .02, top - .065), "gun_steel", .01),
             box((.78, .74, .03), (1.52, .02, top - .015), "brushed_steel", .01)]
    for i in range(9):
        scale.append(box((.02, .7, .006), (1.2 + i * .08, .02, top + .001), "dark_steel", .002))
    scale += [box((.1, .08, .46), (1.52, .47, top + .14), "cream_enamel", .02),
              cyl(.23, .1, (1.52, .46, top + .56), (90, 0, 0), "cream_enamel", bevel=.02, sides=40),
              lathe([(.19, 0), (.23, 0), (.225, .025), (.19, .025), (.19, 0)], (1.52, .41, top + .56), (90, 0, 0), "brass", sides=40),
              cyl(.19, .008, (1.52, .405, top + .56), (90, 0, 0), "porcelain", bevel=0, sides=40)]
    for i in range(25):
        a = math.radians(-120 + i * 10)
        ln = .035 if i % 4 == 0 else .018
        rr = .17 - ln / 2
        scale.append(box((.006, .003, ln), (1.52 + math.sin(a) * rr, .399, top + .56 + math.cos(a) * rr), "ink_black", 0, rot=(0, math.degrees(a), 0)))
    needle = [prism([(-.008, -.03), (.008, -.03), (.001, .15), (-.001, .15)], .004, (1.52, .393, top + .56), mat="red_paint", bevel=0),
              cyl(.018, .012, (1.52, .39, top + .56), (90, 0, 0), "brass", sides=14)]
    plate = [box((.86, .016, .16), (-.48, -.47, .875), "sign_dark", .004), box((.9, .01, .2), (-.48, -.464, .875), "brass", .003),
             text("CUSTOMS", .095, (-.48, -.48, .875))]
    posts, ropes = [], []
    for sx in (-1, 1):
        x = sx * 2.34
        posts += [lathe([(0, 0), (.14, 0), (.14, .02), (.09, .045), (.035, .07), (0, .07)], (x, -.45, 0), mat="brass", sides=28),
                  cyl(.028, .94, (x, -.45, .52), mat="brass", sides=16),
                  lathe([(0, 0), (.045, 0), (.05, .02), (.028, .03), (.045, .06), (.03, .095), (0, .105)], (x, -.45, .97), mat="brass", sides=20),
                  cyl(.02, .06, (sx * 2.02, -.45, .93), (0, 90, 0), "brass", sides=12)]
        a, b = Vector((x - sx * .03, -.45, .95)), Vector((sx * 2.04, -.45, .93))
        pts = [a.lerp(b, t) + Vector((0, 0, -.16 * math.sin(math.pi * t))) for t in np.linspace(0, 1, 12)]
        ropes.append(hc.tube([tuple(p) for p in pts], .022, "cloth_oxblood", sides=10, name="rope"))
    nodes = [join("body", body), join("kick", kick), join("bed", bed), join("rollers", rollers), join("scale", scale),
             join("needle", needle, (1.52, .39, top + .56)), join("plate", plate), join("posts", posts), join("ropes", ropes)]
    for o in nodes:
        worn(o, floor=0.0 if o.name in ("body", "kick", "posts") else None, others=[q for q in nodes if q is not o])
    return root("customs_bench", nodes)


# ---------------------------------------------------------------- 4. transformer
def transformer():
    base = []
    for y in (-.5, .5):
        base.append(box((1.6, .2, .13), (0, y, .065), "dark_steel", .012))
        base.append(hc.bolts([(sx * .72, y, .13) for sx in (-1, 1)], .03, .025, (0, 0, 1), "gun_steel"))
    tank = [box((1.04, 1.1, 1.36), (0, .04, .83), "dark_enamel", .06, 3),
            box((1.14, 1.2, .09), (0, .04, 1.55), "dark_enamel", .018),
            box((.9, .03, 1.1), (0, -.52, .82), "dark_enamel", .012)]
    tank.append(hc.bolts([(x, y, 1.595) for x in np.linspace(-.5, .5, 7) for y in (-.51, .59)] + [(x, y, 1.595) for x in (-.52, .52) for y in np.linspace(-.3, .4, 5)], .022, .02, (0, 0, 1), "gun_steel"))
    fins = []
    for sx in (-1, 1):
        for i in range(9):
            y = -.42 + i * .115
            fins.append(box((.24, .028, 1.02), (sx * .66, y, .82), "dark_enamel", .012))
        for z in (.36, 1.28):
            fins.append(rod((sx * .66, -.46, z), (sx * .66, .54, z), .04, "dark_steel", 12))
            fins.append(rod((sx * .5, .04, z), (sx * .66, .04, z), .045, "dark_steel", 12))
    ins, term = [], []
    for x in (-.34, 0, .34):
        ins.append(cyl(.1, .05, (x, .12, 1.62), mat="gun_steel", sides=24))
        prof = [(0, 0), (.045, 0)]
        for i in range(5):
            z = .02 + i * .085
            prof += [(.048, z), (.092 - i * .005, z + .028), (.092 - i * .005, z + .04), (.046, z + .065)]
        prof += [(.04, .46), (0, .46)]
        ins.append(lathe(prof, (x, .12, 1.64), mat="porcelain", sides=20))
        term += [cyl(.035, .05, (x, .12, 2.12), mat="copper", sides=16), cyl(.014, .08, (x, .12, 2.16), mat="copper", sides=10),
                 box((.05, .13, .02), (x, .17, 2.14), "copper", .006)]
    tails = []
    for x in (-.34, 0, .34):
        tails.append(hc.tube([(x, .22, 2.14), (x, .4, 2.19), (x * 1.1, .62, 2.0), (x * 1.15, .68, 1.5), (x * 1.2, .66, .7), (x * 1.3, .66, .15), (x * 1.45, .68, .03)], .03, "cable_black", sides=8, smooth=6, name="tail"))
        tails.append(cyl(.042, .09, (x, .23, 2.14), (90, 0, 0), "brass", sides=14))
        tails.append(box((.11, .07, .05), (x * 1.2, .63, .7), "dark_steel", .008))
    warn = [box((.46, .014, .36), (-.14, -.545, 1.06), "yellow_paint", .006),
            prism([(-.08, -.06), (.08, -.06), (0, .08)], .006, (-.14, -.555, 1.1), mat="ink_black", bevel=0, holes=()),
            prism([(.012, .055), (-.022, -.002), (0, -.002), (-.014, -.045), (.026, .012), (.004, .012)], .004, (-.14, -.561, 1.098), mat="yellow_paint", bevel=0),
            text("DANGER", .055, (-.14, -.556, .99), mat="ink_black"), text("HIGH VOLTAGE", .04, (-.14, -.556, .925), mat="ink_black")]
    warn.append(hc.bolts([(-.14 + sx * .2, -.55, 1.06 + sz * .15) for sx in (-1, 1) for sz in (-1, 1)], .01, .006, (0, -1, 0), "gun_steel"))
    kit = [cyl(.085, .05, (.28, -.55, 1.24), (90, 0, 0), "brass", bevel=.008, sides=28), cyl(.068, .006, (.28, -.578, 1.24), (90, 0, 0), "porcelain", bevel=0, sides=28),
           box((.004, .002, .055), (.292, -.583, 1.262), "red_paint", 0, rot=(0, 28, 0)),
           cyl(.035, .1, (.3, -.55, .3), (90, 0, 0), "brass", sides=14), lathe([(.045, 0), (.06, .008), (.045, .016)], (.3, -.6, .3), (90, 0, 0), "red_paint", sides=16),
           box((.3, .02, .12), (.22, -.54, .66), "brushed_steel", .004), text("T-2  660 V", .032, (.22, -.552, .66), mat="ink_black"),
           rod((-.46, -.53, .28), (-.46, -.53, 1.4), .012, "copper", 8), rod((-.46, -.53, .28), (-.46, -.5, .13), .012, "copper", 8)]
    for sx in (-1, 1):
        kit.append(lathe([(.03, 0), (.05, 0), (.05, .025), (.03, .025), (.03, 0)], (sx * .42, -.4, 1.62), (90, 0, 0), "dark_steel", sides=18))
    nodes = [join("skids", base), join("tank", tank), join("fins", fins), join("insulators", ins), join("terminals", term),
             join("cable_tails", tails), join("warning_plate", warn), join("fittings", kit)]
    for o in nodes:
        worn(o, floor=0.0 if o.name in ("skids", "tank") else None, others=[q for q in nodes if q is not o], amount=0 if o.name in ("insulators", "terminals") else .75)
    return root("transformer", nodes)


# ---------------------------------------------------------------- 5. ward curtain bay
def ward_curtain_bay():
    top, H = 2.66, 3.4
    track = [box((3.0, .055, .045), (0, 0, top), "brushed_steel", .008), box((3.0, .022, .012), (0, 0, top - .028), "dark_steel", .002)]
    for x in (-1.47, .0):
        track += [rod((x, 0, top + .02), (x, 0, H), .014, "brushed_steel"), cyl(.055, .02, (x, 0, H - .01), mat="brushed_steel", sides=20),
                  box((.07, .075, .07), (x, 0, top), "cream_enamel", .012)]
    track += [box((.03, .075, .065), (1.3, 0, top), "cream_enamel", .008)]
    # the curtain: 2.6 m of cloth drawn to about half its run, deep folds, hem lifted off the floor
    nu, nv, folds = 120, 22, 9
    x0, x1 = -1.46, -.08
    r = random.Random(3)
    jitter = [r.uniform(.75, 1.25) for _ in range(folds * 2 + 2)]

    def pt(u, v):
        z = .24 + (top - .11 - .24) * v
        s = u * folds
        k = int(s * 2)
        amp = (.035 + .06 * (1 - v) ** .6) * (jitter[k] * (1 - (s * 2 - k)) + jitter[k + 1] * (s * 2 - k))
        sway = .018 * math.sin(u * 7 + (1 - v) * 3) * (1 - v)
        x = x0 + (x1 - x0) * u + .025 * math.sin(TAU * s * 2) * (1 - v) + .06 * u * (1 - v) ** 2
        return (x, amp * math.sin(TAU * s) + sway, z + (.012 * math.cos(TAU * s) if v == 0 else 0))

    bm = bmesh.new()
    for side, off in ((1, -.003), (-1, .003)):
        g = [[bm.verts.new((p[0], p[1] + off, p[2])) for p in (pt(i / nu, k / nv) for k in range(nv + 1))] for i in range(nu + 1)]
        for i in range(nu):
            for k in range(nv):
                q = (g[i][k], g[i + 1][k], g[i + 1][k + 1], g[i][k + 1])
                bm.faces.new(q if side > 0 else q[::-1])
    cloth = [hc.from_bmesh(bm, "c", "cloth_blanket", smooth=60, recalc=False)]
    hem = [pt(i / nu, .02) for i in range(nu + 1)]
    cloth.append(hc.tube(hem, .006, "cloth_blanket", sides=5, name="hem"))
    cloth.append(hc.tube([pt(i / nu, 1.0) for i in range(nu + 1)], .008, "cloth_white", sides=5, name="head"))
    hooks = []
    for i in range(folds * 2 + 1):
        u = min(.999, i / (folds * 2))
        p = pt(u, 1.0)
        hooks.append(rod(p, (p[0], 0, top - .03), .004, "chrome", 6))
        hooks.append(cyl(.012, .018, (p[0], 0, top - .03), mat="plastic_black", sides=10))
    pull = [rod((x1 + .02, -.01, top - .08), (x1 + .02, -.05, 1.05), .006, "plastic_black", 6), cyl(.016, .09, (x1 + .02, -.05, 1.0), mat="cream_clean", sides=12)]
    nodes = [join("track", track), join("curtain", cloth), join("hooks", hooks + pull)]
    for o in nodes:
        worn(o, others=[q for q in nodes if q is not o])
    return root("ward_curtain_bay", nodes), {"camera": [((-2.6, -4.2, 1.9), (-.1, 0, 1.55), 45), ((0, -5.2, 1.7), (0, 0, 1.7), 42)]}


# ---------------------------------------------------------------- 6. mural
def mural_8x2m6():
    """The liner passing a ringed world: project-authored, drawn here from flat enamel shapes."""
    W, H = 7.7, 2.3
    pic = Picture(W, H)
    pic.rect_(0, 0, W, H, "navy_paint")
    for i, a in enumerate(range(8, 176, 14)):  # sunburst from a low sun behind the stern
        a0, a1 = math.radians(a), math.radians(a + 6)
        pic.add([(-1.9, -.75), (-1.9 + 9 * math.cos(a0), -.75 + 9 * math.sin(a0)), (-1.9 + 9 * math.cos(a1), -.75 + 9 * math.sin(a1))], "blue_paint")
    r = random.Random(5)
    for _ in range(90):
        x, z = r.uniform(-W / 2, W / 2), r.uniform(-.1, H / 2)
        s = r.choice((.008, .008, .012, .018))
        pic.add(circle(x, z, s, n=6), "cream_clean")
    pic.layer()
    # the planet, rings behind first
    PX, PZ, PR, T = 2.15, .02, .98, 14
    ringset = ((1.78, .46, 1.62, .415, "gold_trim"), (1.59, .405, 1.45, .365, "cream_enamel"), (1.40, .35, 1.30, .32, "orange_paint"))
    for rx, rz, ix, iz, m in ringset:
        pic.band(PX, PZ, ix, iz, rx, rz, 0, 180, m, T)
    pic.layer()
    disc = circle(PX, PZ, PR, n=96)
    pic.add(disc, "mint_paint")
    t = math.tan(math.radians(T))
    for lo, hi, m in ((.62, .80, "cream_enamel"), (.34, .46, "blue_paint"), (.04, .24, "cream_enamel"), (-.10, -.04, "orange_paint"), (-.46, -.24, "blue_paint"), (-.74, -.62, "yellow_paint"), (-1.3, -.82, "blue_paint")):
        poly = clip(clip(disc, -t, 1, PZ - t * PX + hi), t, -1, -(PZ - t * PX + lo))
        if len(poly) > 2:
            pic.add(poly, m)
    cres = [p for p in circle(PX, PZ, PR, n=96, a0=-95, a1=85)] + [(PX + math.cos(math.radians(a)) * PR * .72, PZ + math.sin(math.radians(a)) * PR) for a in np.linspace(85, -95, 48)]
    pic.add(cres, "blue_paint")
    pic.layer()
    for rx, rz, ix, iz, m in ringset:
        pic.band(PX, PZ, ix, iz, rx, rz, 180, 360, m, T)
    pic.layer()
    # the liner: a long hull, red boot, three deck tiers, two raked funnels, masts and lit ports
    hull = [(-3.45, -.34), (-3.62, -.16), (-3.2, -.13), (.55, -.13), (1.0, -.05), (1.28, -.02), (1.02, -.3), (.62, -.56), (.2, -.66), (-2.85, -.66), (-3.25, -.55)]
    pic.add([(x, z - .025) for x, z in hull], "gold_trim")
    pic.add(hull, "cream_clean")
    pic.layer()
    low = clip(hull, 0, 1, -.47)
    pic.add(low, "red_paint")
    pic.add(clip(clip(hull, 0, 1, -.43), 0, -1, .46), "dark_enamel")
    pic.layer()
    for fx, fh in ((-1.9, .46), (-1.05, .5), (-.2, .46)):
        fun = [(fx - .15, .3), (fx + .15, .3), (fx + .04, .3 + fh), (fx - .24, .3 + fh)]
        pic.add(fun, "red_paint")
        pic.add(clip(clip(fun, 0, 1, .3 + fh - .08), 0, -1, -(.3 + fh - .16)), "cream_enamel")
        pic.add(clip(fun, 0, -1, -(.3 + fh - .06)), "dark_enamel")
    pic.layer()
    for x0, x1, z0, z1, m in ((-3.0, .5, -.13, .06, "cream_enamel"), (-2.7, .2, .06, .22, "cream_clean"), (-2.35, -.05, .22, .34, "cream_enamel")):
        pic.add([(x0, z0), (x1 + .22, z0), (x1, z1), (x0 + .1, z1)], m)
        pic.layer()
        pic.rect_((x0 + x1) / 2 + .08, z1 - .006, x1 - x0 + .05, .016, "gold_trim")
    for x in (-2.55, .28):
        pic.add([(x - .008, .2), (x + .008, .2), (x + .003, .92), (x - .003, .92)], "cream_clean")
    pic.add([(.28, .9), (.62, .83), (.28, .76)], "red_paint")
    pic.layer()
    for z, x0, x1, step, s in ((-.035, -2.9, .55, .14, .045), (.14, -2.55, .2, .13, .038), (.28, -2.15, -.05, .12, .032), (-.24, -3.25, .9, .16, .042), (-.36, -3.1, .7, .16, .036)):
        x = x0
        while x < x1:
            pic.add(circle(x, z, s / 2, s * .66, n=8), "lamp_amber" if r.random() > .3 else "dark_enamel")
            x += step
    pic.layer()
    # its wake, and the lettering band
    for dz, x1, m in ((-.30, -1.0, "mint_paint"), (-.42, -1.9, "cream_enamel"), (-.53, -2.6, "mint_paint")):
        pic.add([(-4.0, -.38 + dz * .7), (-3.3, -.42 + dz * .5), (x1, -.72 + dz * .35), (-4.0, -.56 + dz * .7)], m)
    pic.layer()
    pic.rect_(0, -H / 2 + .17, W, .34, "cream_enamel")
    pic.layer()
    pic.rect_(0, -H / 2 + .345, W, .03, "red_paint")
    pic.rect_(0, -H / 2 + .39, W, .018, "gold_trim")
    pic.text("THE  MERIDIAN  LINE", .19, 0, -H / 2 + .165, "navy_paint", spacing=1.15)
    for x in (-2.55, 2.55):
        pic.add(circle(x, -H / 2 + .165, .06, n=4), "red_paint")
    picture = pic.build("picture")
    fr = frame_moulding(W, H, .09, .075, "brass", y=0, bev=.022)
    fr += frame_moulding(W + .18, H + .18, .06, .1, "wood_walnut", y=0, bev=.018)
    for x in (-W / 6, W / 6):  # joints between the three enamel sheets
        fr.append(box((.022, .012, H), (x, -.034, 0), "brass", .004))
        fr.append(hc.bolts([(x, -.04, z) for z in np.linspace(-H / 2 + .08, H / 2 - .08, 9)], .012, .008, (0, -1, 0), "brass"))
    for x in (-W / 2 - .045, W / 2 + .045):
        for z in (-H / 2 - .045, H / 2 + .045):
            fr.append(cyl(.075, .035, (x, -.085, z), (90, 0, 0), "brass", bevel=.012, sides=24))
    back = box((W + .06, .02, H + .06), (0, -.01, 0), "dark_enamel", 0)
    frame = join("frame", fr + [back])
    worn(frame)
    return root("mural_8x2m6", [picture, frame]), {"camera": [((0, -8.6, 0), (0, 0, 0), 55), ((-5.2, -5.5, 1.0), (0, 0, 0), 55)], "floor": False, "size": (1400, 600), "columns": 1}


# ---------------------------------------------------------------- 7. posters
def _poster_frame():
    """The same panel and brass frame as furniture/wall_panel_poster."""
    parts = [box((1.0, .02, 1.44), (0, -.01, 0), "panel_brown", .004), box((.90, .006, 1.34), (0, -.022, 0), "card_cream", .001)]
    for x, z, w, h in ((0, .715, 1.06, .055), (0, -.715, 1.06, .055), (-.5, 0, .055, 1.39), (.5, 0, .055, 1.39)):
        parts.append(box((w, .05, h), (x, -.025, z), "brass", .014, segments=3))
    return parts


def _art():
    return Picture(.82, .86, at=(0, .19), y0=-.0262, step=.0004)


def _foot(pic, a, b, c):
    """The lettering under the picture."""
    low = Picture(.86, .42, at=(0, -.46), y0=-.028)
    low.rect_(0, -.29, .82, .035, a)
    low.text(b, .082 if len(b) < 14 else .066, 0, -.39, "sign_dark")
    low.text(c, .044, 0, -.52, "sign_dark", spacing=1.1)
    low.rect_(0, -.59, .4, .01, a)
    return low


def _poster_b():
    """The garden deck: palms under a glass vault, a low sun."""
    p = _art()
    p.rect_(0, .19, .82, .86, "mint_paint")
    p.add(circle(0, .08, .25, n=64), "yellow_paint")
    p.layer()
    for rr in (.36, .46, .56):
        p.band(0, -.02, rr, rr * 1.18, rr + .012, rr * 1.18 + .012, 0, 180, "cream_clean")
    for a in (30, 60, 90, 120, 150):
        t = math.radians(a)
        p.add([(math.cos(t) * .001 - .004, -.02), (math.cos(t) * .001 + .004, -.02), (math.cos(t) * .57 + .004, -.02 + math.sin(t) * .68), (math.cos(t) * .57 - .004, -.02 + math.sin(t) * .68)], "cream_clean")
    p.layer()
    p.rect_(0, -.17, .82, .16, "blue_paint")
    p.rect_(0, -.09, .82, .022, "gold_trim")
    for x0, h, lean in ((-.27, .52, .06), (.28, .4, -.07), (.14, .24, .02)):
        tip = (x0 + lean, -.13 + h)
        p.add([(x0 - .022, -.2), (x0 + .022, -.2), (tip[0] + .012, tip[1]), (tip[0] - .012, tip[1])], "panel_brown")
        p.layer()
        for ang in (-25, 15, 55, 95, 135, 180, 215):
            t = math.radians(ang)
            L = h * .42
            d = (math.cos(t) * L, math.sin(t) * L * .7)
            n = (-math.sin(t) * .035, math.cos(t) * .035)
            mid = (tip[0] + d[0] * .5, tip[1] + d[1] * .5 + .045)
            p.add([tip, (mid[0] + n[0], mid[1] + n[1]), (tip[0] + d[0], tip[1] + d[1] - .04), (mid[0] - n[0] * .4, mid[1] - n[1] * .4)], "cloth_teal")
    p.layer()
    for x in (-.06, .08):
        p.add(circle(x, -.14, .016, n=10), "ink_black")
        p.add([(x - .02, -.21), (x + .02, -.21), (x + .012, -.158), (x - .012, -.158)], "ink_black")
    return [p, _foot(p, "cloth_teal", "THE GARDEN DECK", "OPEN AT EVERY HOUR")]


def _poster_c():
    """Dinner beneath the rings."""
    p = _art()
    p.rect_(0, .19, .82, .86, "navy_paint")
    r = random.Random(2)
    for _ in range(34):
        p.add(circle(r.uniform(-.4, .4), r.uniform(.1, .6), r.choice((.004, .006, .008)), n=6), "cream_clean")
    p.layer()
    p.band(.05, .42, .25, .07, .36, .10, 0, 180, "gold_trim", 18)
    p.layer()
    p.add(circle(.05, .42, .19, n=64), "orange_paint")
    for dz, h in ((.07, .03), (-.02, .045), (-.1, .02)):
        p.add(clip(clip(circle(.05, .42, .19, n=64), 0, 1, .42 + dz + h), 0, -1, -(.42 + dz)), "cream_enamel")
    p.layer()
    p.band(.05, .42, .25, .07, .36, .10, 180, 360, "gold_trim", 18)
    p.layer()
    p.add([(-.45, -.25), (.45, -.25), (.45, -.02), (-.45, -.02)], "red_paint")
    p.layer()
    p.add(circle(0, -.02, .44, .07, n=48), "cream_clean")
    p.layer()
    for x in (-.19, .19):  # two glasses
        bowl = [(x + math.cos(math.radians(a)) * .08, .17 + math.sin(math.radians(a)) * .11) for a in np.linspace(180, 360, 20)]
        p.add(bowl, "mint_paint")
        p.add(clip(bowl, 0, 1, .14), "yellow_paint")
        p.rect_(x, .0, .012, .12, "mint_paint")
        p.add(circle(x, -.06, .055, .014, n=20), "mint_paint")
    p.add(circle(0, -.04, .075, .028, n=24), "gold_trim")
    p.rect_(0, .07, .014, .22, "gold_trim")
    p.add([(0, .17), (.02, .2), (0, .25), (-.02, .2)], "lamp_amber")
    return [p, _foot(p, "red_paint", "DINE BY RINGLIGHT", "THE LONG SALON  ·  SEVEN O'CLOCK")]


def _poster_d():
    """Keep your ticket: the boarding instruction, a hand's ticket under a green lamp."""
    p = _art()
    p.rect_(0, .19, .82, .86, "yellow_paint")
    for a in range(-90, 270, 24):
        a0, a1 = math.radians(a), math.radians(a + 12)
        p.add([(0, .42), (math.cos(a0), .42 + math.sin(a0)), (math.cos(a1), .42 + math.sin(a1))], "orange_paint")
    p.layer()
    p.add(circle(0, .42, .155, n=48), "dark_enamel")
    p.layer()
    p.add(circle(0, .42, .11, n=48), "mint_paint")
    p.add(circle(-.035, .455, .03, n=20), "cream_clean")
    p.layer()
    t = math.radians(-12)
    rot = lambda x, z: (x * math.cos(t) - z * math.sin(t), .02 + x * math.sin(t) + z * math.cos(t))
    tk = [rot(-.3, -.14), rot(.3, -.14), rot(.3, .14), rot(-.3, .14)]
    p.add([(x + .018, z - .018) for x, z in tk], "panel_brown")
    p.add(tk, "cream_clean")
    p.layer()
    p.add([rot(-.3, .075), rot(.3, .075), rot(.3, .14), rot(-.3, .14)], "red_paint")
    for k in range(11):
        z = -.135 + k * .025
        p.add([rot(.13, z), rot(.137, z), rot(.137, z + .012), rot(.13, z + .012)], "ink_black")
    for k, (z, w) in enumerate(((.03, .34), (-.02, .28), (-.07, .3))):
        p.add([rot(-.25, z), rot(-.25 + w, z), rot(-.25 + w, z + .018), rot(-.25, z + .018)], "ink_black")
    p.add([rot(x, z) for x, z in circle(.21, -.02, .045, n=20)], "blue_paint")
    return [p, _foot(p, "dark_enamel", "KEEP YOUR TICKET", "EVERY SEAT IS COUNTED")]


def _poster_e():
    """Home by evening: a lit house on a hill, the ship crossing above."""
    p = _art()
    p.rect_(0, .19, .82, .86, "blue_paint")
    p.rect_(0, .06, .82, .18, "mint_paint")
    p.rect_(0, -.03, .82, .14, "yellow_paint")
    p.layer()
    ship = [(-.3, .45), (-.33, .485), (.16, .49), (.3, .515), (.2, .455), (.1, .425), (-.24, .425)]
    p.add(ship, "cream_clean")
    p.rect_(-.06, .5, .3, .026, "cream_clean")
    for fx in (-.13, -.04):
        p.add([(fx - .022, .51), (fx + .022, .51), (fx + .008, .56), (fx - .034, .56)], "red_paint")
    for i in range(10):
        p.add(circle(-.25 + i * .045, .465, .007, n=8), "lamp_amber")
    for dz, L in ((.0, .36), (-.025, .26)):
        p.add([(-.34, .448 + dz), (-.34 - L, .455 + dz), (-.34, .458 + dz)], "cream_enamel")
    p.layer()
    p.add(circle(-.3, -.42, .62, .42, n=64), "cloth_teal")
    p.layer()
    p.add(circle(.3, -.45, .6, .40, n=64), "panel_brown")
    p.layer()
    p.add([(.05, -.07), (.33, -.07), (.33, .11), (.05, .11)], "cream_enamel")
    p.add([(.02, .1), (.19, .24), (.36, .1)], "red_paint")
    p.rect_(.27, .2, .035, .08, "red_paint")
    p.layer()
    p.rect_(.12, .03, .07, .075, "lamp_amber")
    p.rect_(.12, .03, .008, .075, "panel_brown")
    p.rect_(.12, .03, .07, .008, "panel_brown")
    p.rect_(.255, -.01, .06, .12, "panel_brown")
    p.add([(.23, -.07), (.28, -.07), (-.02, -.25), (-.14, -.25)], "cream_enamel")
    return [p, _foot(p, "orange_paint", "HOME BY EVENING", "MERIDIAN LINE  ·  EVERY CROSSING")]


def _poster(design, name, scale):
    art, foot = design()
    a = art.build("art")
    f = foot.build("letters")
    fr = join("frame", _poster_frame())
    worn(fr)
    pic = join("picture", [a, f])
    for o in (pic, fr):
        if scale != 1:
            o.data.transform(__import__("mathutils").Matrix.Scale(scale, 4))
            hc.box_uv(o)
    return root(name, [pic, fr]), {"camera": [((0, -2.6 * scale, 0), (0, 0, 0), 36), ((-1.3 * scale, -2.0 * scale, .3 * scale), (0, 0, 0), 40)], "floor": False, "size": (600, 800)}


# ---------------------------------------------------------------- 8. gallery ring segment
def gallery_ring_segment():
    """4 m of walkway: back against the wall at y=0, deck top at z=0, edge at y=-1.4."""
    deck = [box((4.0, 1.34, .08), (0, -.67, -.04), "dark_steel", .008),
            box((4.0, .12, .24), (0, -1.34, -.11), "cream_enamel", .02),
            box((4.0, .14, .035), (0, -1.345, -.245), "brass", .01),
            box((4.0, .14, .035), (0, -1.345, .012), "brass", .01),
            box((4.0, .1, .2), (0, -.05, -.14), "cream_enamel", .016)]
    for i in range(20):
        deck.append(box((.012, 1.2, .006), (-1.9 + i * .2, -.66, .001), "gun_steel", .002))
    for x in (-1.0, 1.0):
        deck.append(box((.09, 1.22, .1), (x, -.68, -.13), "panel_brown", .012))
    for x in np.arange(-1.75, 1.9, .5):
        deck.append(prism(hc.rounded_rect(.38, .13, .05, 4, at=(x, -.11)), .012, (0, -1.404, 0), mat="panel_brown", bevel=.004))
    brackets = []
    for x in (-1.0, 1.0):
        outline = [(0, -.16), (1.24, -.16), (1.24, -.24)]
        outline += [(1.24 - 1.14 * math.sin(math.radians(a)), -.98 + .74 * math.cos(math.radians(a))) for a in np.linspace(0, 90, 14)]
        outline += [(0, -.98)]
        hole = [(.1, -.28), (.62, -.28), (.34, -.4), (.18, -.56), (.1, -.72)]
        g = prism(outline, .07, (0, 0, 0), mat="cream_enamel", bevel=.012, holes=[hole])
        g.rotation_euler = (0, 0, math.radians(-90))
        g.location = (x, 0, 0)
        brackets.append(g)
        brackets.append(box((.18, .04, .96), (x, -.02, -.55), "panel_brown", .012))
        brackets.append(hc.bolts([(x + sx * .06, -.04, z) for sx in (-1, 1) for z in (-.2, -.55, -.92)], .016, .012, (0, -1, 0), "brass"))
    rail = []
    for x in (-2.0, -1.0, 0.0, 1.0):
        rail += [box((.055, .055, 1.02), (x + .03, -1.32, .51), "dark_enamel", .01), box((.11, .11, .03), (x + .03, -1.32, .03), "brass", .008),
                 hc.sphere(.038, (x + .03, -1.32, 1.1), mat="brass", rings=10)]
    rail += [rod((-2, -1.32, 1.05), (2, -1.32, 1.05), .038, "wood_walnut", 16), rod((-2, -1.32, .55), (2, -1.32, .55), .014, "brass", 10),
             rod((-2, -1.32, .14), (2, -1.32, .14), .014, "brass", 10)]
    for x in np.arange(-1.85, 2.0, .2):
        rail.append(rod((x, -1.32, .14), (x, -1.32, .55), .007, "dark_enamel", 6))
    lampbody = [cyl(.2, .05, (0, -.72, -.105), mat="brass", sides=32), lathe([(.17, 0), (.2, 0), (.19, -.03), (.165, -.02), (.17, 0)], (0, -.72, -.128), mat="brass", sides=32)]
    glow = lathe([(0, -.1), (.07, -.09), (.13, -.06), (.165, -.01), (0, -.01)], (0, -.72, -.125), mat="lamp_globe", sides=28)
    nodes = [join("deck", deck), join("brackets", brackets), join("rail", rail), join("lamp_fitting", lampbody), join("lamp_glow", [glow])]
    for o in nodes:
        worn(o, others=[q for q in nodes if q is not o])
    e = root("gallery_ring_segment", nodes + [hc.socket("lamp_light", (0, -.72, -.3))])
    return e, {"camera": [((-3.6, -5.2, -1.4), (0, -.7, 0), 45), ((3.0, -4.0, 2.2), (0, -.7, 0), 45), ((5.0, -.7, -.1), (0, -.7, -.1), 30)], "floor": False}


# ---------------------------------------------------------------- 9. departure board housing
def departure_board_frame():
    """9 x 2.6 m: opening 6.8 x 1.9 for the split-flap board at y=0, a clock in each end."""
    rr = hc.rounded_rect
    opening = rr(6.8, 1.9, .12, 5)
    case = [prism(rr(9.0, 2.6, .5, 8), .34, (0, .02, 0), mat="dark_enamel", bevel=.05, holes=[rr(6.96, 2.06, .2, 5)]),
            prism(rr(9.0, 2.6, .5, 8), .04, (0, .2, 0), mat="dark_enamel", bevel=.01),
            prism(rr(8.82, 2.42, .42, 8), .05, (0, -.165, 0), mat="brass", bevel=.016, holes=[rr(8.7, 2.3, .37, 8)]),
            prism(rr(7.04, 2.14, .22, 5), .12, (0, -.14, 0), mat="brass", bevel=.028, holes=[opening])]
    back = box((6.9, .02, 2.0), (0, .12, 0), "screen_dark", 0)
    case.append(hc.bolts([(x, -.155, sz * 1.135) for x in np.linspace(-3.4, 3.4, 18) for sz in (-1, 1)], .022, .016, (0, -1, 0), "brass"))
    head = [prism(rr(2.6, .34, .12, 6, at=(0, 1.37)), .14, (0, -.19, 0), mat="dark_enamel", bevel=.016),
            prism(rr(2.68, .42, .15, 6, at=(0, 1.37)), .06, (0, -.16, 0), mat="brass", bevel=.014),
            text("DEPARTURES", .2, (0, -.263, 1.37), mat="lamp_amber", spacing=1.1)]
    clocks, hands = [], []
    for side, cx in (("l", -3.98), ("r", 3.98)):
        clocks += [lathe([(.36, 0), (.45, 0), (.44, .05), (.4, .075), (.36, .05), (.36, 0)], (cx, -.15, 0), (90, 0, 0), "brass", sides=48),
                   cyl(.37, .02, (cx, -.165, 0), (90, 0, 0), "porcelain", bevel=0, sides=48)]
        for i in range(60):
            a = TAU * i / 60
            ln, wd = (.075, .022) if i % 5 == 0 else (.03, .007)
            r0 = .34 - ln / 2
            clocks.append(box((wd, .004, ln), (cx + math.sin(a) * r0, -.178, math.cos(a) * r0), "ink_black", 0, rot=(0, math.degrees(a), 0)))
        for nm, ang, ln, wd, y in (("hour", -62, .19, .036, -.186), ("minute", 48, .3, .022, -.194)):
            h = prism([(-wd / 2, -.06), (wd / 2, -.06), (wd / 4, ln), (-wd / 4, ln)], .006, (0, 0, 0), mat="ink_black", bevel=0)
            h.rotation_euler = (0, math.radians(ang), 0)
            h.location = (cx, y, 0)
            hands.append(join(f"clock_{side}_{nm}", [h], (cx, y, 0)))
        clocks.append(cyl(.028, .02, (cx, -.2, 0), (90, 0, 0), "brass", sides=16))
        clocks.append(prism(rr(.5, .11, .04, 4, at=(cx, -.8)), .02, (0, -.165, 0), mat="brass", bevel=.005))
        clocks.append(text("SHIP" if side == "l" else "QUAY", .078, (cx, -.178, -.8), mat="ink_black"))
    rods = []
    for x in (-3.0, 3.0):
        rods += [rod((x, .03, 1.28), (x, .03, 2.8), .045, "dark_steel", 14), box((.26, .2, .09), (x, .03, 1.33), "dark_steel", .016),
                 cyl(.12, .05, (x, .03, 2.8), mat="dark_steel", sides=20),
                 hc.tube([(x + .12, .1, 1.3), (x + .14, .12, 1.9), (x + .08, .08, 2.8)], .018, "cable_black", sides=8, smooth=8, name="flex")]
    eye = [cyl(.09, .1, (4.0, -.19, .86), (90, 0, 0), "dark_steel", bevel=.016, sides=24), hc.sphere(.05, (4.0, -.245, .86), (1, .6, 1), "screen_dark", rings=12)]
    b = join("back", [back])
    nodes = [join("housing", case + eye), b, join("header", head), join("clocks", clocks), join("rods", rods)]
    for o in nodes:
        worn(o, others=[q for q in nodes + hands if q is not o])
    for o in hands:
        masks(o)
    e = root("departure_board_frame", nodes + hands + [hc.socket("board", (0, 0, 0))])
    return e, {"camera": [((0, -11.5, .2), (0, 0, .3), 48), ((-6.5, -7.0, -2.2), (-.5, 0, 0), 48), ((-4.6, -2.6, .1), (-3.6, 0, 0), 45)], "floor": False, "size": (1200, 600), "columns": 1}


BUILDERS = {P + f.__name__: f for f in (liner_window_section, ticket_desk_3m6, ticket_desk_5m5, customs_bench, transformer, ward_curtain_bay, mural_8x2m6)}
for _k, _d in (("b", _poster_b), ("c", _poster_c), ("d", _poster_d), ("e", _poster_e)):
    BUILDERS[P + f"poster_{_k}"] = lambda d=_d, k=_k: _poster(d, f"poster_{k}", 1.0)
    BUILDERS[P + f"poster_{_k}_small"] = lambda d=_d, k=_k: _poster(d, f"poster_{k}_small", .62)
BUILDERS.update({P + f.__name__: f for f in (gallery_ring_segment, departure_board_frame)})

# ---------------------------------------------------------------- stand-ins for the plain boxes
def done(name, groups, sockets=(), views=None, clean=()):
    """groups: {node: parts}. Finishes each with floor wear and occlusion from the others."""
    nodes = [join(k, v) for k, v in groups.items()]
    for o in nodes:
        if o.name in clean:
            masks(o)
        else:
            worn(o, floor=0.0, others=[q for q in nodes if q is not o])
    e = root(name, nodes + list(sockets))
    return (e, views) if views else e


def legs(w, d, h, t, mat, inset=.02, z0=0.0):
    return [box((t, t, h), (sx * (w / 2 - t / 2 - inset), sy * (d / 2 - t / 2 - inset), z0 + h / 2), mat, .008)
            for sx in (-1, 1) for sy in (-1, 1)]


def drawer(cx, y, cz, w, h, mat="wood_walnut", pull="brass"):
    """A drawer front standing proud of a face at y (faces -Y)."""
    return [box((w, .022, h), (cx, y - .011, cz), mat, .007),
            box((w - .06, .008, h - .05), (cx, y - .025, cz), mat, .003),
            rod((cx - .06, y - .048, cz), (cx + .06, y - .048, cz), .008, pull, 10),
            rod((cx - .05, y - .048, cz), (cx - .05, y - .022, cz), .005, pull, 8),
            rod((cx + .05, y - .048, cz), (cx + .05, y - .022, cz), .005, pull, 8)]


# ---- ch1 night cabin
def cabin_writing_desk():
    """2.2 x .76 x .8: two drawer pedestals, a knee hole, the leather writing top at .76."""
    wood, fit, top = [], [], []
    for sx in (-1, 1):
        cx = sx * .76
        wood.append(box((.6, .72, .62), (cx, .02, .39), "wood_walnut", .012))
        for i, (z, h) in enumerate(((.6, .14), (.43, .16), (.23, .2))):
            fit += drawer(cx, -.34, z, .52, h)
        fit.append(box((.56, .66, .08), (cx, .02, .04), "dark_steel", .008))
    wood.append(box((.92, .03, .46), (0, .34, .47), "wood_walnut", .006))
    wood += drawer(0, -.33, .655, .86, .085)
    wood.append(box((.92, .66, .02), (0, .02, .7), "wood_walnut", .004))
    wood.append(box((2.2, .8, .035), (0, 0, .7375), "wood_walnut", .012, 3))
    top.append(box((1.5, .6, .006), (.05, -.02, .757), "leather_black", .002))
    for sx in (-1, 1):
        for sy in (-1, 1):
            fit.append(box((.07, .07, .038), (sx * 1.07, sy * .37, .7372), "brass", .008))
    return done("cabin_writing_desk", {"carcass": wood, "fittings": fit, "blotter": top})


def cabin_bunk_couch():
    """2.1 x .5 x 1.0: a day bunk: walnut base with drawers, squab, pillow and a folded blanket, all at .5."""
    r = random.Random(4)
    base = [box((2.1, .98, .06), (0, 0, .05), "dark_steel", .006),
            box((2.06, .94, .22), (0, .01, .19), "wood_walnut", .012),
            box((.05, 1.0, .42), (-1.025, 0, .25), "wood_walnut", .02), box((.05, 1.0, .42), (1.025, 0, .25), "wood_walnut", .02)]
    fit = []
    for cx in (-.5, .5):
        fit += drawer(cx, -.46, .19, .9, .15)
    pad = [box((1.99, .97, .16), (0, 0, .38), "upholstery_orange", .06, 4)]
    for y in (-.45, .45):
        pad.append(rod((-.98, y * 1.075, .452), (.98, y * 1.075, .452), .007, "leather_brown", 8))
    for x in (-.66, -.22, .22, .66):
        pad.append(box((.012, .9, .008), (x, 0, .459), "leather_brown", .003))
    linen = [box((.46, .72, .075), (-.7, .03, .4625), "cloth_white", .036, 4)]
    bl = [box((.62, .9, .03), (.62, 0, .466), "cloth_blanket", .013, 3),
          box((.58, .86, .025), (.63, .01, .4875), "cloth_blanket", .012, 3),
          box((.6, .02, .2), (.62, -.488, .37), "cloth_blanket", .008)]
    for x in (.38, .86):
        bl.append(box((.035, .86, .004), (x, .01, .4995), "cloth_oxblood", .001))
    return done("cabin_bunk_couch", {"base": base, "drawers": fit, "squab": pad, "pillow": linen, "blanket": bl})


def cabin_shower_cubicle():
    """1.4 wide x 2.0 x .7: an enamel shower stall with a ribbed glass folding door."""
    shell = [box((1.4, .66, .12), (0, .02, .06), "cream_enamel", .016),
             box((1.4, .7, .1), (0, 0, 1.95), "cream_enamel", .02),
             box((1.36, .04, 1.82), (0, .33, 1.01), "cream_enamel", .008)]
    for sx in (-1, 1):
        shell.append(box((.05, .66, 1.82), (sx * .675, .02, 1.01), "cream_enamel", .014))
        shell.append(box((.17, .04, 1.82), (sx * .565, -.31, 1.01), "cream_enamel", .012))
        for k in range(6):
            shell.append(box((.11, .008, .016), (sx * .565, -.333, .3 + k * .035), "dark_steel", .003))
    trim = [box((.98, .03, .04), (0, -.32, .15), "chrome", .008), box((.98, .03, .04), (0, -.32, 1.87), "chrome", .008)]
    for x in (-.48, -.005, .005, .48):
        trim.append(box((.028, .034, 1.72), (x, -.32, 1.01), "chrome", .008))
    trim += [rod((.06, -.37, .9), (.06, -.37, 1.2), .012, "chrome"), rod((.06, -.37, .92), (.06, -.33, .92), .008, "chrome"), rod((.06, -.37, 1.18), (.06, -.33, 1.18), .008, "chrome"),
             rod((-.64, -.375, 1.35), (-.5, -.375, 1.35), .009, "brass"), rod((-.64, -.375, 1.35), (-.64, -.33, 1.35), .007, "brass"), rod((-.5, -.375, 1.35), (-.5, -.33, 1.35), .007, "brass")]
    towel = [box((.11, .022, .42), (-.57, -.385, 1.16), "cloth_white", .009, 3), box((.11, .022, .2), (-.57, -.352, 1.26), "cloth_white", .009, 3),
             rod((-.625, -.372, 1.362), (-.515, -.372, 1.362), .019, "cloth_white", 12)]
    glass = [box((.45, .008, 1.68), (sx * .245, -.305, 1.01), "glass_wired", 0) for sx in (-1, 1)]
    glass += [box((.008, .012, 1.66), (x, -.314, 1.01), "cream_clean", 0) for x in (-.4, -.32, -.24, -.16, -.08, .08, .16, .24, .32, .4)]
    plate = [box((.34, .012, .075), (0, -.356, 1.95), "sign_dark", .004), text("SHOWER", .042, (0, -.364, 1.95))]
    return done("cabin_shower_cubicle", {"shell": shell, "door_frame": trim, "door_glass": glass, "towel": towel, "plate": plate})


def emergency_locker_bench():
    """1.0 wide x 1.0 x .8: a red deck chest; its flat lid is exactly at 1.0 (things lie on it)."""
    body = [box((.96, .76, .84), (0, .0, .5), "red_paint", .02, 3)]
    body += [box((.09, .72, .09), (sx * .41, .02, .045), "dark_steel", .008) for sx in (-1, 1)]
    body.append(box((.82, .02, .56), (0, -.384, .48), "red_paint", .008))
    lid = [box((1.0, .8, .07), (0, 0, .965), "red_paint", .016, 3), box((.98, .78, .018), (0, 0, .925), "rubber_black", .004)]
    fit = []
    for x in (-.3, .3):
        fit += [box((.07, .024, .11), (x, -.405, .9), "brushed_steel", .006), box((.045, .02, .05), (x, -.42, .875), "dark_steel", .004),
                cyl(.012, .06, (x, .39, .93), (0, 90, 0), "gun_steel", sides=12)]
    for sx in (-1, 1):
        fit += [rod((sx * .49, -.14, .66), (sx * .49, .14, .66), .013, "brushed_steel"), box((.03, .05, .05), (sx * .478, -.14, .66), "dark_steel", .006), box((.03, .05, .05), (sx * .478, .14, .66), "dark_steel", .006)]
        fit += [box((.05, .012, .82), (sx * .452, -.385, .5), "brushed_steel", .004)]
        fit.append(hc.bolts([(sx * .452, -.39, z) for z in (.14, .36, .58, .8)], .012, .008, (0, -1, 0), "gun_steel"))
    mark = [box((.5, .008, .19), (0, -.397, .54), "cream_clean", .003), text("EMERGENCY", .072, (0, -.403, .575), mat="sign_red"), text("LAMPS · FLARES", .04, (0, -.403, .495), mat="ink_black"),
            box((.14, .006, .045), (0, -.398, .34), "cream_clean", .001), box((.045, .006, .14), (0, -.399, .34), "cream_clean", .001)]
    return done("emergency_locker_bench", {"chest": body, "lid": lid, "hardware": fit, "stencil": mark})


# ---- ch1 baggage workshop
def workbench_wall_4m2():
    """4.2 x .9 x 1.1: the long steel bench with a vise at the far end; steel top at .9."""
    frame, top, bits = [], [], []
    for x in (-2.03, -.7, .7, 2.03):
        frame += [box((.08, .08, .84), (x, y, .42), "dark_steel", .01) for y in (-.46, .48)]
        frame.append(box((.06, .94, .05), (x, .01, .14), "dark_steel", .008))
        frame += [box((.16, .16, .016), (x, y, .008), "gun_steel", .004) for y in (-.46, .48)]
    frame.append(box((4.14, .07, .09), (0, -.47, .805), "service_green", .01))
    frame.append(box((4.14, .03, .26), (0, .52, .71), "service_green", .006))
    frame.append(box((4.1, .9, .03), (0, .02, .18), "rusty_steel", .006))
    top.append(box((4.2, 1.1, .055), (0, 0, .8725), "brushed_steel", .012, 3))
    for cx in (-1.37, 1.37):
        frame.append(box((.62, .7, .26), (cx, -.12, .715), "service_green", .012))
        for z in (.775, .65):
            bits += drawer(cx, -.47, z, .56, .11, "service_green", "brushed_steel")
    r = random.Random(8)
    for x, w, h, m in ((-1.55, .55, .34, "dark_steel"), (-.95, .4, .22, "yellow_paint"), (.05, .7, .26, "panel_brown"), (.95, .45, .4, "service_green"), (1.6, .36, .2, "rusty_steel")):
        bits.append(box((w, .6, h), (x, .03, .195 + h / 2), m, .02, 3))
        bits.append(box((w * .9, .02, .04), (x, -.28, .195 + h * .78), "brushed_steel", .006))
    # the vise: beyond the last thing that lies on the bench
    vx = -1.82
    bits += [box((.22, .2, .05), (vx, -.32, .925), "gun_steel", .012), box((.14, .14, .1), (vx, -.34, .99), "blue_paint", .03, 3),
             box((.19, .06, .1), (vx, -.43, 1.07), "blue_paint", .016), box((.19, .06, .1), (vx, -.3, 1.07), "blue_paint", .016),
             box((.19, .014, .03), (vx, -.394, 1.11), "gun_steel", .003), box((.19, .014, .03), (vx, -.336, 1.11), "gun_steel", .003),
             cyl(.022, .14, (vx, -.51, 1.0), (90, 0, 0), "brushed_steel", sides=16), rod((vx - .1, -.575, 1.0), (vx + .1, -.575, 1.0), .009, "chrome"),
             hc.sphere(.016, (vx - .1, -.575, 1.0), mat="chrome", rings=8), hc.sphere(.016, (vx + .1, -.575, 1.0), mat="chrome", rings=8)]
    return done("workbench_wall_4m2", {"frame": frame, "top": top, "fittings": bits})


def workbench_heavy_2m6():
    """2.6 x 1.2 x 1.6: the assembly bench: thick top at 1.2, a stripped motor on the shelf, drawer bank."""
    frame = []
    for x in (-1.2, 0, 1.2):
        for y in (-.68, .68):
            frame += [box((.12, .12, 1.08), (x, y, .54), "dark_steel", .014), box((.22, .22, .02), (x, y, .01), "gun_steel", .005)]
    for y in (-.68, .68):
        frame.append(box((2.46, .07, .1), (0, y, 1.04), "dark_steel", .012))
        frame.append(box((2.46, .06, .06), (0, y, .24), "dark_steel", .01))
    for x in (-1.2, 1.2):
        frame.append(box((.07, 1.42, .1), (x, 0, 1.04), "dark_steel", .012))
    frame.append(box((2.4, 1.36, .03), (0, 0, .285), "service_grate", .006))
    top = [box((2.6, 1.6, .08), (0, 0, 1.14), "brushed_steel", .014, 3), box((2.54, 1.54, .025), (0, 0, 1.0975), "yellow_paint", .006)]
    top.append(hc.bolts([(sx * 1.22, sy * .72, 1.18) for sx in (-1, 1) for sy in (-1, 1)] + [(x, sy * .72, 1.18) for x in (-.4, .4) for sy in (-1, 1)], .022, .01, (0, 0, 1), "gun_steel"))
    bank = [box((.9, .8, .72), (.62, -.3, .66), "service_green", .016)]
    for z, h in ((.9, .2), (.66, .22), (.42, .2)):
        bank += drawer(.62, -.7, z, .82, h, "service_green", "brushed_steel")
    motor = [cyl(.26, .62, (-.55, 0, .56), (0, 90, 0), "gun_steel", bevel=.02, sides=28), cyl(.09, .18, (-.95, 0, .56), (0, 90, 0), "brushed_steel", bevel=.01, sides=20),
             box((.5, .4, .06), (-.55, 0, .33), "dark_steel", .01), box((.2, .2, .14), (-.5, -.2, .76), "gun_steel", .03)]
    for i in range(7):
        motor.append(cyl(.285, .025, (-.77 + i * .075, 0, .56), (0, 90, 0), "gun_steel", bevel=.004, sides=28))
    motor.append(hc.coil(.15, .022, 6, .012, (-.24, 0, .56), (0, 90, 0), "copper"))
    tools = []
    # tools lying flat on the top
    tools += [rod((-.35, .42, 1.2), (.1, .54, 1.2), .016, "chrome"), box((.09, .07, .03), (-.38, .41, 1.196), "chrome", .01, rot=(0, 0, 15)),
              rod((.1, .2, 1.201), (.34, .42, 1.201), .02, "wood_light"), box((.07, .17, .055), (.37, .45, 1.208), "gun_steel", .012, rot=(0, 0, -48)),
              box((.42, .3, .025), (.75, -.1, 1.193), "dark_enamel", .008)]
    for i in range(9):
        tools.append(cyl(.022 + .004 * (i % 3), .018, (.62 + (i % 3) * .11, -.18 + (i // 3) * .08, 1.214), mat="brass" if i % 2 else "gun_steel", sides=12))
    tools.append(hc.tube([(-.3, -.6, 1.2), (.05, -.45, 1.2), (.35, -.62, 1.2), (.6, -.5, 1.2), (1.0, -.66, 1.2)], .014, "cable_black", sides=8, smooth=8, name="lead"))
    return done("workbench_heavy_2m6", {"frame": frame, "top": top, "drawers": bank, "motor": motor, "tools": tools})


def parts_bench_1m5():
    """1.5 x 1.2 x .4: a wall cabinet of small drawers with open bins and a steel top at 1.2."""
    case = [box((1.5, .38, 1.1), (0, .01, .6), "service_green", .014), box((1.46, .34, .06), (0, .02, .03), "dark_steel", .008),
            box((1.5, .4, .04), (0, 0, 1.18), "brushed_steel", .01)]
    fronts, labels = [], []
    for row, z in enumerate((.16, .31, .46, .61)):
        for i in range(5):
            x = -.58 + i * .29
            fronts += [box((.26, .02, .13), (x, -.19, z), "service_green", .006), box((.09, .012, .024), (x, -.205, z - .025), "brushed_steel", .003)]
            labels.append(box((.11, .004, .035), (x, -.202, z + .025), "card_tag", .001))
    r = random.Random(9)
    bins = []
    for i in range(5):
        x = -.58 + i * .29
        bins += [box((.26, .03, .2), (x, -.185, .78), "yellow_paint" if i % 2 == 0 else "dark_steel", .008),
                 box((.22, .006, .16), (x, -.182, .93), "screen_dark", 0)]
        for k in range(7):
            bins.append(cyl(.022, .06, (x + r.uniform(-.08, .08), -.19 + r.uniform(-.004, .004), .89 + r.uniform(0, .05)), (r.uniform(60, 120), r.uniform(-60, 60), 0), r.choice(("brass", "brushed_steel", "copper")), sides=10))
    case.append(box((1.44, .02, .03), (0, -.19, 1.05), "brushed_steel", .006))
    return done("parts_bench_1m5", {"cabinet": case, "drawers": fronts, "labels": labels, "bins": bins})


# ---- ch2
def ticket_desk_3m2():
    return _ticket_desk("ticket_desk_3m2", 3.2, -1.25, .95, .2, "TICKETS")


def kitchen_hatch():
    """The serving counter (2.8 x 1.0 x .5) and the lit hatch in the wall .25 behind its middle."""
    wall = .28
    count = [box((2.76, .46, .9), (0, .01, .49), "brushed_steel", .014), box((2.7, .42, .06), (0, .02, .03), "dark_steel", .006),
             box((2.8, .5, .05), (0, 0, .975), "brushed_steel", .012, 3)]
    count += _panels(-1.34, 1.34, -.22, .14, .86, 4, "cream_enamel", "brushed_steel", .02)
    frame = []
    for x, z, sx, sz in ((0, 1.95, 2.56, .09), (-1.24, 1.45, .09, .92), (1.24, 1.45, .09, .92)):
        frame.append(box((sx, .1, sz), (x, wall - .05, z), "wood_walnut", .024, 3))
    frame.append(box((2.56, .34, .045), (0, wall - .17, 1.02), "wood_walnut", .012))
    glow = [box((2.4, .012, .9), (0, wall - .004, 1.45), "window_glow", 0)]
    inside = [box((2.4, .09, .022), (0, wall - .05, 1.62), "dark_steel", .004)]
    for i, x in enumerate((-.95, -.62, -.28, .5, .86)):
        rr = (.11, .085, .13, .09, .12)[i]
        inside += [cyl(rr, rr * 1.3, (x, wall - .05, 1.631 + rr * .65), mat="dark_steel", bevel=.012, sides=18),
                   cyl(rr * .9, .02, (x, wall - .05, 1.64 + rr * 1.3), mat="brushed_steel", bevel=.006, sides=18)]
    inside.append(rod((-.2, wall - .06, 1.86), (1.15, wall - .06, 1.86), .008, "brass"))
    for x in (.0, .18, .36, .98):
        inside += [rod((x, wall - .06, 1.86), (x, wall - .06, 1.72), .006, "dark_steel", 8), cyl(.055, .02, (x, wall - .06, 1.68), (90, 0, 0), "copper", sides=16)]
    shutter = [box((2.4, .025, .055), (0, wall - .09, 1.88), "brushed_steel", .01)]
    stuff = [lathe([(0, 0), (.06, 0), (.065, .012), (.03, .02), (.022, .05), (.008, .058), (0, .058)], (-.95, .02, 1.0), mat="brass", sides=20),
             cyl(.14, .012, (.55, .0, 1.006), mat="porcelain", sides=28), cyl(.14, .012, (.55, .0, 1.019), mat="porcelain", sides=28), cyl(.14, .012, (.55, .0, 1.032), mat="porcelain", sides=28),
             lathe([(0, 0), (.075, 0), (.09, .06), (.075, .16), (.03, .19), (0, .2)], (.95, .02, 1.0), mat="chrome", sides=24),
             hc.tube([(1.02, .02, 1.14), (1.1, .02, 1.12), (1.1, .02, 1.05), (1.03, .02, 1.04)], .01, "plastic_black", sides=8, smooth=6, name="handle")]
    for x in (-.45, -.32, -.19):
        stuff.append(lathe([(0, 0), (.035, 0), (.045, .09), (.04, .09), (.03, .012), (0, .012)], (x, .02, 1.0), mat="porcelain", sides=18))
    for o in stuff:
        o.location.y -= .16
    return done("kitchen_hatch", {"counter": count, "hatch_frame": frame, "hatch_glow": glow, "kitchen": inside, "shutter": shutter, "service": stuff},
                clean=("hatch_glow",), views={"camera": [((0, -4.2, 1.7), (0, 0, 1.0), 45), ((-2.6, -3.0, 2.2), (0, 0, 1.1), 45)]})


def balcony_switch_housing():
    """12 wide x 2.4 x 4: the transformer and lift-gear block that carries the balcony. Its deck is its top, at 2.4."""
    r = random.Random(6)
    core = [box((11.9, 3.9, 2.26), (0, 0, 1.17), "dark_steel", .03), box((11.96, 3.96, .1), (0, 0, .05), "gun_steel", .012)]
    deck = [box((12.0, 4.0, .07), (0, 0, 2.365), "dark_steel", .012)]
    for sy in (-1, 1):
        deck.append(box((11.98, .06, .14), (0, sy * 1.97, 2.26), "yellow_paint", .012))
    for sx in (-1, 1):
        deck.append(box((.06, 3.9, .14), (sx * 5.97, 0, 2.26), "yellow_paint", .012))
    ribs, doors, vents, gear = [], [], [], []
    xs = [-6 + 12 * i / 6 for i in range(7)]
    for x in xs:
        ribs.append(box((.14, .09, 2.2), (max(-5.93, min(5.93, x)), -1.955, 1.1), "gun_steel", .016))
        ribs.append(hc.bolts([(max(-5.93, min(5.93, x)), -2.0, z) for z in (.2, .65, 1.1, 1.55, 2.0)], .02, .014, (0, -1, 0), "brushed_steel"))
    for i in range(6):
        cx = -5 + i * 2.0
        if i in (1, 4):  # louvred transformer bays
            vents.append(box((1.6, .02, 1.7), (cx, -1.955, 1.1), "screen_dark", .002))
            for k in range(13):
                vents.append(box((1.62, .05, .075), (cx, -1.965, .34 + k * .128), "dark_enamel", .008, rot=(28, 0, 0)))
        elif i == 2:  # lift-gear window: a drum and its cable behind bars
            vents.append(box((1.6, .02, 1.5), (cx, -1.955, 1.15), "screen_dark", .002))
            gear += [cyl(.42, .03, (cx - .2, -1.975, 1.0), (90, 0, 0), "rusty_steel", bevel=.008, sides=32),
                     cyl(.3, .045, (cx - .2, -1.98, 1.0), (90, 0, 0), "gun_steel", bevel=.008, sides=32), cyl(.07, .07, (cx - .2, -1.985, 1.0), (90, 0, 0), "brass", sides=16),
                     cyl(.22, .03, (cx + .45, -1.975, 1.55), (90, 0, 0), "brushed_steel", bevel=.006, sides=28),
                     rod((cx - .2, -1.98, 1.42), (cx + .45, -1.98, 1.77), .012, "dark_steel", 8), rod((cx + .67, -1.98, 1.55), (cx + .67, -1.98, .4), .012, "dark_steel", 8)]
            gear += [rod((cx - .8 + k * .32, -2.0, .4), (cx - .8 + k * .32, -2.0, 1.9), .012, "brushed_steel", 8) for k in range(6)]
        else:
            for sx in (-1, 1):
                doors.append(box((.76, .035, 1.8), (cx + sx * .4, -1.96, 1.08), "dark_enamel", .012))
                doors.append(box((.03, .05, .18), (cx + sx * .08, -1.985, 1.12), "brushed_steel", .008))
                doors += [box((.5, .012, .03), (cx + sx * .4, -1.982, z), "screen_dark", .003) for z in (1.62, 1.7, 1.78)]
            doors.append(box((.36, .008, .24), (cx - .4, -1.982, 1.34), "yellow_paint", .003))
            doors.append(prism([(-.07, -.055), (.07, -.055), (0, .07)], .005, (cx - .4, -1.99, 1.35), mat="ink_black", bevel=0))
    for sx in (-1, 1):  # the two ends
        x = sx * 5.96
        for y in (-1.4, 0, 1.4):
            ribs.append(box((.08, .12, 2.2), (x, y, 1.1), "gun_steel", .014))
        for y in (-.7, .7):
            vents.append(box((.02, 1.05, 1.5), (sx * 5.955, y, 1.1), "screen_dark", .002))
            for k in range(11):
                vents.append(box((.05, 1.08, .075), (sx * 5.965, y, .4 + k * .128), "dark_enamel", .008, rot=(0, -28 * sx, 0)))
    for k, z in enumerate((2.14, 2.02)):
        gear.append(rod((-5.95, -2.02, z), (5.95, -2.02, z), .035 - k * .008, "copper" if k else "dark_steel", 10))
    for x in (-3.0, 3.0):
        gear += [box((.3, .09, .22), (x, -2.03, 2.05), "panel_brown", .012), cyl(.035, .03, (x, -2.085, 2.05), (90, 0, 0), "lamp_amber", sides=12)]
    return done("balcony_switch_housing", {"core": core, "deck": deck, "ribs": ribs, "doors": doors, "louvres": vents, "lift_gear": gear},
                views={"camera": [((-7, -12, 2.5), (0, -1, 1.1), 50), ((0, -11, 1.2), (0, -1, 1.1), 55), ((11, -6, 4.5), (3, 0, 1.4), 48)]})


def lift_call_post():
    """.2 x .2 post with the call box; the button faces -Y at 1.15."""
    post = [box((.2, .2, .035), (0, 0, .0175), "dark_steel", .008), box((.1, .1, .99), (0, .01, .52), "yellow_paint", .016),
            hc.bolts([(sx * .075, sy * .075, .035) for sx in (-1, 1) for sy in (-1, 1)], .014, .012, (0, 0, 1), "gun_steel")]
    for k in range(3):
        post.append(box((.104, .104, .055), (0, .01, .26 + k * .14), "ink_black", .006))
    head = [box((.2, .16, .27), (0, -.005, 1.12), "yellow_paint", .024, 3), box((.14, .012, .2), (0, -.089, 1.11), "brushed_steel", .006),
            box((.22, .19, .03), (0, -.015, 1.265), "dark_steel", .01)]
    btn = [cyl(.038, .014, (0, -.098, 1.15), (90, 0, 0), "brass", sides=24), cyl(.025, .026, (0, -.108, 1.15), (90, 0, 0), "red_paint", bevel=.008, sides=20),
           cyl(.011, .012, (0, -.097, 1.205), (90, 0, 0), "lamp_amber", sides=12), text("CALL", .032, (0, -.097, 1.06), mat="ink_black")]
    return done("lift_call_post", {"post": post, "call_box": head, "button": btn})


# ---- ch3 wreckage of the broken tube
def _wreck(name, w, h, d, seed):
    r = random.Random(seed)
    plates, ribs, wires, rub = [], [], [], []
    for i in range(9):  # torn skin plates leaning into a heap
        pw, ph = r.uniform(.22, .4), r.uniform(.2, .5) * h
        pts = [(-pw / 2, 0), (pw / 2, 0)]
        for k in range(5):
            t = 1 - k / 4
            pts.append((-pw / 2 + pw * t, ph * r.uniform(.6, 1.0)))
        p = prism(pts, .018, (0, 0, 0), mat=r.choice(("rusty_steel", "rusty_steel", "dark_steel", "cream_enamel")), bevel=.004)
        p.rotation_euler = (math.radians(r.uniform(-28, 28)), math.radians(r.uniform(-20, 20)), math.radians(r.uniform(0, 180)))
        p.location = (r.uniform(-w * .18, w * .18), r.uniform(-d * .3, d * .3), r.uniform(.02, h * .42))
        plates.append(p)
    # two bent frames of the tube standing up out of it
    for i, y in enumerate((-d * .28, d * .24)):
        top = h * (1.0 if i == 0 else .82)
        pts = [(-w * .36, y, .02), (-w * .3, y + .04, top * .55), (-w * .06, y - .03, top * .9), (w * .28, y + .05, top - .04), (w * .36, y - .06, top * .72)]
        ribs.append(hc.sweep(hc.smooth_path(pts, 8), [(-.03, -.022), (.03, -.022), (.03, -.012), (.006, -.012), (.006, .012), (.03, .012), (.03, .022), (-.03, .022), (-.03, .012), (-.006, .012), (-.006, -.012), (-.03, -.012)], "rusty_steel", name="frame"))
        ribs.append(hc.bolts([(-w * .34, y - .03, .1 + k * .12) for k in range(3)], .016, .012, (0, -1, 0), "gun_steel"))
    for i in range(4):
        a = (r.uniform(-w * .3, w * .3), r.uniform(-d * .3, d * .3), r.uniform(h * .35, h * .8))
        b = (r.uniform(-w * .4, w * .4), r.uniform(-d * .42, d * .42), .02)
        m = ((a[0] + b[0]) / 2 + r.uniform(-.1, .1), (a[1] + b[1]) / 2 + r.uniform(-.1, .1), a[2] * .75)
        wires.append(hc.tube([a, m, b], .011, r.choice(("cable_black", "cable_black", "copper")), sides=7, smooth=8, name="wire"))
    for i in range(34):
        s = r.uniform(.04, .12)
        rub.append(box((s, s * r.uniform(.6, 1.8), s * r.uniform(.3, .8)), (r.uniform(-w * .4, w * .4), r.uniform(-d * .43, d * .43), s * .22),
                       r.choice(("rusty_steel", "dark_steel", "dark_enamel")), .006, 1, rot=(r.uniform(-25, 25), r.uniform(-25, 25), r.uniform(0, 90))))
    edge = [(math.cos(a) * w * .47 * r.uniform(.7, 1.05), math.sin(a) * d * .47 * r.uniform(.7, 1.05)) for a in np.linspace(0, TAU, 12)[:-1]]
    deck = prism(edge, .045, (0, 0, 0), mat="dark_steel", bevel=.008)
    deck.rotation_euler = (math.radians(90), 0, 0)
    deck.location = (0, 0, .023)
    rub.append(deck)
    return done(name, {"plates": plates, "frames": ribs, "wires": wires, "rubble": rub})


def tube_wreck_a():
    return _wreck("tube_wreck_a", .5, 1.1, .8, 21)


def tube_wreck_b():
    return _wreck("tube_wreck_b", .5, .7, 1.1, 33)


# ---- ch5 posts and stands
def manifest_lectern():
    """.9 wide x .5 deep, front face at .25: the manifest lies open on its sloped top at about 1.05."""
    body = [box((.82, .44, .06), (0, 0, .03), "dark_steel", .008), box((.8, .46, .9), (0, -.0, .51), "wood_walnut", .014),
            box((.86, .5, .05), (0, 0, .975), "wood_walnut", .014)]
    body += [box((.66, .02, .03), (0, -.24, z), "wood_walnut", .008) for z in (.49, .93)]
    face = [box((.68, .016, .36), (0, -.242, .71), "sign_dark", .004), box((.72, .01, .02), (0, -.246, .9), "brass", .004), box((.72, .01, .02), (0, -.246, .52), "brass", .004)]
    top = [box((.9, .5, .035), (0, .0, 1.035), "wood_walnut", .01, rot=(9, 0, 0)), box((.9, .03, .03), (0, -.243, 1.018), "brass", .008)]
    book = []
    for sx in (-1, 1):
        book += [box((.27, .34, .02), (sx * .138, .0, 1.064), "paper", .005, rot=(9, 0, 0)), box((.29, .36, .008), (sx * .14, 0, 1.053), "leather_black", .002, rot=(9, 0, 0))]
        for k in range(9):
            y = -.12 + k * .03
            book.append(box((.2, .004, .001), (sx * .14, y, 1.0755 + y * math.tan(math.radians(9))), "ink_black", 0, rot=(9, 0, 0)))
    pen = [rod((.33, -.1, 1.052), (.36, .08, 1.08), .009, "brass"), rod((.4, .16, 1.09), (.4, .16, 1.13), .018, "dark_steel", 14)]
    pen.append(hc.tube([(.34, -.1, 1.05), (.43, -.16, 1.02), (.45, .05, 1.05), (.4, .16, 1.1)], .003, "cable_black", sides=6, smooth=8, name="chain"))
    return done("manifest_lectern", {"body": body, "face": face, "top": top, "book": book, "pen": pen})


def ground_lamp_stand():
    """A round stand, 1.1 high, with the plate the bulkhead lamp (origin at 1.3, facing front) is bolted to."""
    base = [lathe([(0, 0), (.2, 0), (.2, .05), (.15, .08), (0, .08)], mat="dark_steel", sides=28), cyl(.085, .94, (0, .0, .55), mat="yellow_paint", sides=24),
            lathe([(0, 1.0), (.17, 1.0), (.19, 1.03), (.19, 1.1), (0, 1.1)], mat="yellow_paint", sides=28)]
    base += [cyl(.09, .07, (0, 0, z), mat="ink_black", bevel=.008, sides=24) for z in (.3, .52, .74)]
    plate = [box((.2, .03, .34), (0, .045, 1.26), "dark_steel", .008), box((.06, .08, .1), (0, .07, 1.11), "dark_steel", .008),
             hc.bolts([(sx * .07, .029, z) for sx in (-1, 1) for z in (1.13, 1.41)], .012, .008, (0, -1, 0), "gun_steel"),
             hc.tube([(0, .065, 1.28), (.02, .12, 1.15), (.1, .12, .95), (.095, .05, .4), (.14, .06, .06)], .014, "cable_black", sides=8, smooth=8, name="lead")]
    return done("ground_lamp_stand", {"column": base, "bracket": plate})


def _sensor_stand(name, h, eye):
    """.5 x .5 cabinet h high, flat front at .25; a neck and plate carry the camera eye (origin .05 forward, at `eye`)."""
    cab = [box((.5, .5, .08), (0, 0, .04), "dark_steel", .01), box((.42, .42, h - .14), (0, .0, .08 + (h - .14) / 2), "yellow_paint", .02, 3),
           box((.5, .5, .06), (0, 0, h - .03), "yellow_paint", .012)]
    face = [box((.46, .05, .34), (0, -.225, h - .24), "dark_enamel", .012)]
    face.append(hc.bolts([(sx * .2, -.25, h - .24 + sz * .14) for sx in (-1, 1) for sz in (-1, 1)], .012, .006, (0, -1, 0), "brushed_steel"))
    for k in range(4):
        cab.append(box((.28, .012, .018), (0, -.212, .2 + k * .045), "ink_black", .003))
    zt = eye - h
    mount = [box((.09, .08, zt + .02), (0, .0, h + zt / 2 - .01), "dark_steel", .01), box((.15, .025, .15), (0, -.0175, eye), "dark_steel", .008),
             box((.16, .11, .014), (0, -.07, eye + .082), "yellow_paint", .004),
             hc.tube([(0, .03, eye), (0, .12, eye - .03), (0, .15, h + .005)], .012, "cable_black", sides=8, smooth=8, name="lead")]
    return done(name, {"cabinet": cab, "face": face, "mount": mount})


def heat_sensor_stand():
    return _sensor_stand("heat_sensor_stand", 1.2, 1.3)


def rescue_sensor_stand():
    return _sensor_stand("rescue_sensor_stand", 1.0, 1.1)


def captain_sensor_post():
    """.5 x 1.55 x .5: the Captain's rescue sensor, a lens in a brass hood at 1.38."""
    post = [box((.5, .5, .08), (0, 0, .04), "dark_steel", .01), box((.3, .3, 1.14), (0, 0, .65), "yellow_paint", .024, 3),
            box((.46, .46, .34), (0, 0, 1.38), "navy_paint", .05, 3), box((.5, .5, .04), (0, 0, 1.53), "brass", .012)]
    post += [box((.306, .306, .07), (0, 0, z), "ink_black", .008) for z in (.35, .63, .91)]
    eye = [lathe([(.085, 0), (.13, 0), (.125, .05), (.1, .075), (.085, .06), (.085, 0)], (0, -.225, 1.38), (90, 0, 0), "brass", sides=32),
           hc.sphere(.086, (0, -.235, 1.38), (1, .5, 1), "screen_dark", rings=16), cyl(.03, .012, (0, -.278, 1.38), (90, 0, 0), "lamp_amber", sides=16)]
    eye.append(hc.bolts([(math.cos(a) * .108, -.285, 1.38 + math.sin(a) * .108) for a in np.linspace(0, TAU, 7)[:-1]], .009, .008, (0, -1, 0), "gun_steel"))
    plate = [box((.24, .012, .1), (0, -.158, 1.08), "sign_dark", .003), text("SENSOR", .045, (0, -.166, 1.08))]
    return done("captain_sensor_post", {"post": post, "eye": eye, "plate": plate})


def _drive_post(name, s, face):
    """A steel post behind the junction box (which occupies y -.03...12, z .9..1.3) with its conduit to the drive, toward s*x."""
    y = .165
    post = [box((.3, .26, .025), (0, y, .0125), "gun_steel", .006), box((.085, .085, 1.28), (0, y, .65), "dark_steel", .01),
            box((.1, .1, .02), (0, y, 1.3), "gun_steel", .005),
            hc.bolts([(sx * .11, y + sy * .09, .025) for sx in (-1, 1) for sy in (-1, 1)], .018, .016, (0, 0, 1), "brushed_steel")]
    for sx in (-1, 1):
        post.append(prism([(0, 0), (.09, 0), (0, .16)] if sx > 0 else [(0, 0), (0, .16), (-.09, 0)], .014, (sx * .04, y, .025), mat="dark_steel", bevel=.002))
    plate = [box((.26, .024, .34), (0, y - .052, 1.1), "gun_steel", .005)]
    pts = [(.06 * s, .06, .91), (.07 * s, .07, .6), (.09 * s, .12, .2), (.16 * s, .15, .065), (.55 * s, .16, .055), (.9 * s, .16, .055), (1.0 * s, .12, .09)]
    pipe = [hc.tube(pts, .032, "brushed_steel", sides=12, smooth=8, name="conduit"), cyl(.045, .06, (.06 * s, .06, .9), mat="brass", sides=16),
            box((.1, .14, .14), (1.04 * s, .12, .09), "gun_steel", .014)]
    for x in (.35, .75):
        pipe += [box((.04, .1, .014), (x * s, .16, .09), "dark_steel", .003), box((.04, .016, .09), (x * s, .21, .045), "dark_steel", .003)]
    # the holder for the LAMPS sign (the level writes the word at y .74, just in front of it)
    x = -.07 * s
    tag = [box((.24, .012, .11), (0, -face, .74), "sign_dark", .003), box((.04, y + face, .03), (x, (y - face) / 2 + .006, .74), "dark_steel", .004)]
    return done(name, {"post": post, "backplate": plate, "conduit": pipe, "sign_plate": tag})


def drive_post_01():
    return _drive_post("drive_post_01", -1, .112)


def drive_post_02():
    return _drive_post("drive_post_02", 1, .132)


BOXES = (cabin_writing_desk, cabin_bunk_couch, cabin_shower_cubicle, emergency_locker_bench, workbench_wall_4m2, workbench_heavy_2m6, parts_bench_1m5,
         ticket_desk_3m2, kitchen_hatch, balcony_switch_housing, lift_call_post, tube_wreck_a, tube_wreck_b, manifest_lectern, ground_lamp_stand,
         heat_sensor_stand, rescue_sensor_stand, captain_sensor_post, drive_post_01, drive_post_02)
BUILDERS.update({P + f.__name__: f for f in BOXES})

# ---------------------------------------------------------------- the Gate 12 end of the liner, beside the transfer bridge
def gate12_exterior():
    """24 m of riveted hull, 11 m from keel strake to deck (z -3..8), front plane y = 0, 1 m deep. Five deep
    window bays at x = -8..8 (the level's lamps hang before them), a dim cabin behind each."""
    r = random.Random(21)
    bays = (-8.0, -4.0, 0.0, 4.0, 8.0)
    HW, HZ0, HZ1 = 1.35, 1.40, 3.50          # the hole in the plating; the frame's ring covers its corners
    hull, under, boot, studs, frames = Mesh(), Mesh(), Mesh(), Mesh(), Mesh()

    def stud(x, z, y, want=(0, -1, 0), s=.04):
        c = [(x - s, y, z), (x, y, z - s), (x + s, y, z), (x, y, z + s)]
        for i in range(4):
            studs.face([c[i], c[(i + 1) % 4], (x, y - .025, z)], grime=.1)

    def pieces(x0, x1, z0, z1):
        """The parts of a plate that do not cross a bay."""
        out = [(x0, x1)]
        if z1 > HZ0 + .01 and z0 < HZ1 - .01:
            for c in bays:
                out = [q for a, b in out for q in ((a, min(b, c - HW)), (max(a, c + HW), b)) if q[1] - q[0] > .02]
        return out

    zs = [-3.0, -2.05, -1.62, -.62, .40, HZ0, 2.45, HZ1, 4.85, 5.35, 6.45, 6.9, 8.0]
    for k, (z0, z1) in enumerate(zip(zs, zs[1:])):
        lap = -.045 if k % 2 else -.025
        x = -12.0 - r.random() * 1.4
        while x < 12:
            x2 = x + r.uniform(1.5, 2.5)
            for a, b in pieces(max(x, -12), min(x2, 12), z0, z1):
                if b - a < .06:
                    continue
                m = boot if (z0, z1) == (-2.05, -1.62) else hull
                g = r.choice((0, .06, .12, .2, .3, .45))
                i0, i1, j0, j1 = a + .014, b - .014, z0 + .014, z1 - .014
                m.face([(i0, lap, j0), (i1, lap, j0), (i1, lap, j1), (i0, lap, j1)], grime=g)
                for p, q, want in (((i0, j0), (i1, j0), (0, 0, -1)), ((i0, j1), (i1, j1), (0, 0, 1)), ((i0, j0), (i0, j1), (-1, 0, 0)), ((i1, j0), (i1, j1), (1, 0, 0))):
                    m.face([(p[0], lap, p[1]), (q[0], lap, q[1]), (q[0], .03, q[1]), (p[0], .03, p[1])], want, .55)
                if z1 - z0 > .4:
                    n = max(2, int((z1 - z0) / .26))
                    for j in range(n):
                        stud(a + .09, z0 + (z1 - z0) * (j + .5) / n, lap)
                    n = int((b - a) / .3)
                    for j in range(n):
                        stud(a + .12 + (b - a - .24) * (j + .5) / max(n, 1), z1 - .09, lap)
            x = x2
        for a, b in pieces(-12, 12, z0, z1):          # the dark skin that shows in the seams
            under.face([(a, .03, z0), (b, .03, z0), (b, .03, z1), (a, .03, z1)], grime=.5)
    # ends, back and keel
    for sx in (-1, 1):
        for z0, z1 in zip(zs, zs[1:]):
            x = sx * 12.0
            under.face([(x - sx * .02, .03, z0), (x - sx * .02, 1.0, z0), (x - sx * .02, 1.0, z1), (x - sx * .02, .03, z1)], (sx, 0, 0), .5)
            for y0, y1 in ((.02, .5), (.5, 1.0)):
                (boot if (z0, z1) == (-2.05, -1.62) else hull).face([(x, y0 + .012, z0 + .012), (x, y1 - .012, z0 + .012), (x, y1 - .012, z1 - .012), (x, y0 + .012, z1 - .012)], (sx, 0, 0), r.uniform(.05, .4))
    for i in range(12):
        a, b = -12 + 2 * i, -10 + 2 * i
        hull.face([(a + .012, 1.0, -3), (b - .012, 1.0, -3), (b - .012, 1.0, 8), (a + .012, 1.0, 8)], (0, 1, 0), r.uniform(.1, .4))
        hull.face([(a, 0, -3), (b, 0, -3), (b, 1.0, -3), (a, 1.0, -3)], (0, 0, -1), .5)
        # deck plates on the top
        for y0, y1 in ((-.02, .5), (.5, 1.02)):
            under.face([(a + .012, y0 + .012, 8.012), (b - .012, y0 + .012, 8.012), (b - .012, y1 - .012, 8.012), (a + .012, y1 - .012, 8.012)], (0, 0, 1), r.uniform(.1, .5))

    # the bays: a broad riveted frame standing proud, a deep reveal
    for c in bays:
        outer = hc.rounded_rect(3.04, 2.54, .55, 5, (c, 2.45))
        mid = hc.rounded_rect(2.80, 2.30, .50, 5, (c, 2.45))
        inner = hc.rounded_rect(2.46, 1.94, .42, 5, (c, 2.45))
        n = len(inner)
        for i in range(n):
            j = (i + 1) % n
            at = lambda p, y: (p[0], y, p[1])
            out = (outer[i][0] - c, 0, outer[i][1] - 2.45)
            frames.face([at(outer[i], -.10), at(outer[j], -.10), at(mid[j], -.17), at(mid[i], -.17)], grime=.12)
            frames.face([at(mid[i], -.17), at(mid[j], -.17), at(inner[j], -.12), at(inner[i], -.12)], grime=.05)
            frames.face([at(outer[i], -.10), at(outer[j], -.10), at(outer[j], .02), at(outer[i], .02)], out, .4)
            frames.face([at(inner[i], -.12), at(inner[j], -.12), at(inner[j], .16), at(inner[i], .16)], (-out[0], 0, -out[2]), .35)
        ring = [Vector((p[0], p[1])) for p in mid]
        length = [(ring[(i + 1) % n] - ring[i]).length for i in range(n)]
        total, k, acc = sum(length), 0, 0.0
        for i in range(34):
            want = total * i / 34
            while acc + length[k] < want:
                acc += length[k]
                k += 1
            q = ring[k].lerp(ring[(k + 1) % n], (want - acc) / max(length[k], 1e-6))
            stud(q.x, q.y, -.17, s=.035)

    # behind each opening, a cabin kept dim
    wall, floor_, seat, wood, brass, globe, drape, glow = Mesh(), [], [], [], [], [], Mesh(), Mesh()
    for i, c in enumerate(bays):
        x0, x1, z0, z1, y0, y1 = c - 1.36, c + 1.36, .85, 3.56, .05, .90
        wall.face([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], grime=.25)
        wall.face([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], (1, 0, 0), .4)
        wall.face([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (-1, 0, 0), .4)
        wall.face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, -1), .3)
        wall.face([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, 1), .3)
        wood.append(box((2.72, .04, 1.05), (c, .87, 1.37), "wood_walnut", .004, 1))
        wood.append(box((2.72, .06, .07), (c, .855, 1.93), "wood_walnut", .016, 1))
        for dx in (-.9, 0, .9):
            wood.append(box((.05, .05, 1.1), (c + dx, .855, 2.5), "wood_walnut", .01, 1))
        wood.append(box((2.72, .08, .09), (c, .84, 3.10), "wood_walnut", .02, 1))
        # two high-backed seats, a little table and the globe lamp between or beside them
        side = -1 if i % 2 else 1
        for dx, turn in ((-.72, 8), (.72, -8)):
            if i == 3 and dx > 0:
                continue          # one seat gone from this cabin
            x = c + dx + r.uniform(-.06, .06)
            seat += [box((.62, .17, 1.12), (x, .62, 1.72), "upholstery_oxblood", .075, 2, (0, 0, turn)),
                     box((.46, .1, .34), (x, .58, 2.34), "upholstery_oxblood", .05, 2, (0, 0, turn)),
                     box((.11, .34, .3), (x - .34, .47, 1.62), "upholstery_oxblood", .045, 2, (0, 0, turn)),
                     box((.11, .34, .3), (x + .34, .47, 1.62), "upholstery_oxblood", .045, 2, (0, 0, turn))]
        lx = c + (0 if i in (0, 2, 4) else .55 * side)
        brass += [rod((lx, .48, .9), (lx, .48, 2.12), .018, "brass", 8), cyl(.075, .05, (lx, .48, 2.13), mat="brass", sides=12, bevel=0),
                  cyl(.3, .035, (lx, .48, 1.55), mat="wood_walnut", sides=16, bevel=0)]
        globe.append(hc.sphere(.115, (lx, .48, 2.265), mat="lamp_globe", rings=9))
        brass.append(cyl(.03, .04, (lx, .48, 2.39), mat="brass", sides=10, bevel=0))
        # a drawn curtain to one side or both
        for s in ((side,) if i != 2 else (-1, 1)):
            xs = [c + s * (1.33 - .075 * k) for k in range(8)]
            ys = [.20 + (.10 if k % 2 else 0) for k in range(8)]
            pull = lambda k, z: xs[k] + s * (.22 * (k / 7) * max(0, 1 - abs(z - 1.9) / 1.3))
            for za, zb in ((.9, 1.9), (1.9, 2.6), (2.6, 3.5)):
                for k in range(7):
                    drape.face([(pull(k, za), ys[k], za), (pull(k + 1, za), ys[k + 1], za), (pull(k + 1, zb), ys[k + 1], zb), (pull(k, zb), ys[k], zb)], grime=.1 if k % 2 else .35)
        # glazing bars
        for dx in (-.45, .45):
            frames.face([(c + dx - .03, -.02, 1.45), (c + dx + .03, -.02, 1.45), (c + dx + .03, -.02, 3.45), (c + dx - .03, -.02, 3.45)], grime=.15)
            for s in (-1, 1):
                frames.face([(c + dx + .03 * s, -.02, 1.45), (c + dx + .03 * s, .06, 1.45), (c + dx + .03 * s, .06, 3.45), (c + dx + .03 * s, -.02, 3.45)], (s, 0, 0), .3)
        frames.face([(c - 1.25, -.022, 2.96), (c + 1.25, -.022, 2.96), (c + 1.25, -.022, 3.02), (c - 1.25, -.022, 3.02)], grime=.15)

    # small lights above and below: most dark, a few lit
    trim, dark = [], []
    for z, rad, xs in ((-1.12, .24, [-11.0 + 1.9 * i for i in range(12)]), (5.9, .27, [-10.6 + 1.75 * i for i in range(13)])):
        for x in xs:
            trim.append(lathe([(rad + .09, 0), (rad + .09, .05), (rad + .05, .09), (rad + .01, .08), (rad, .02)], (x, -.03, z), (90, 0, 0), "cream_clean", sides=16))
            dark.append(cyl(rad, .02, (x, -.05, z), (90, 0, 0), "window_glow" if r.random() < .16 else "screen_dark", sides=16, bevel=0))
            for k in range(6):
                a = math.tau * k / 6
                stud(x + (rad + .15) * math.cos(a), z + (rad + .15) * math.sin(a), -.045, s=.025)
    # the sign's backing, strakes, the sheer rail, corner posts and deck gear
    for part, z, h, d in ((trim, .86, .14, .20), (trim, 4.92, .16, .24), (trim, 6.93, .12, .17), (trim, -2.55, .2, .14)):
        part.append(box((24.0, d, h), (0, -d / 2, z), "cream_clean" if z > 0 else "dark_steel", .045, 2))
        for i in range(30):
            stud(-11.6 + .8 * i, z, -d, s=.035)
    plaque = [box((4.9, .05, .94), (0, -.06, 4.2), "dark_enamel", .016, 1)]
    for dz in (-.5, .5):
        plaque.append(box((5.06, .07, .07), (0, -.07, 4.2 + dz), "brass", .014, 1))
    for sx in (-1, 1):
        plaque.append(box((.07, .07, 1.0), (sx * 2.5, -.07, 4.2), "brass", .014, 1))
    deck = [rod((-12.0, -.02, 7.9), (12.0, -.02, 7.9), .17, "cream_clean", 14)]
    for x in [-11.8 + 1.18 * i for i in range(21)]:
        deck.append(rod((x, -.06, 8.0), (x, -.06, 9.0), .028, "cream_clean", 6))
    for z in (8.55, 9.02):
        deck.append(rod((-11.85, -.06, z), (11.85, -.06, z), .034, "cream_clean", 6))
    for x in (-9.0, -3.0, 3.4, 9.6):
        deck += [cyl(.22, .55, (x, .55, 8.27), mat="brushed_steel", sides=16),
                 lathe([(0, .26), (.2, .23), (.36, .1), (.37, .04), (.22, 0)], (x, .55, 8.5), mat="cream_clean", sides=18)]
    for x in (-11.7, 11.7):
        deck += [rod((x, .3, 8.0), (x, .3, 9.7), .05, "brushed_steel", 8), hc.sphere(.11, (x, .3, 9.78), mat="lamp_red", rings=6)]
    for sx in (-1, 1):
        for y in (0.0, 1.0):
            deck.append(rod((sx * 12.0, y, -3.0), (sx * 12.0, y, 8.0), .11, "cream_clean", 12))
        deck.append(rod((sx * 12.0, 0, 7.9), (sx * 12.0, 1.0, 7.9), .14, "cream_clean", 12))
    # a down-pipe and a cable box break the long rows
    for x in (-10.1, 6.0):
        deck.append(rod((x, -.14, -3.0), (x, -.14, .8), .075, "brushed_steel", 10))
        for z in (-2.2, -.4):
            deck.append(box((.22, .14, .1), (x, -.07, z), "dark_steel", .02, 1))

    def clean(o, base, spread, seed):
        n = random.Random(seed)
        g = [base + n.random() * spread for _ in o.data.vertices]
        masks(o, g)
        return o

    def loose(m, name, mat):
        return m.make(name, mat, True)

    nodes = [join("hull", [loose(hull, "h", "navy_paint"), loose(boot, "b", "red_paint"), loose(under, "u", "dark_steel"), loose(studs, "s", "navy_paint")]),
             join("frames", [loose(frames, "f", "cream_clean")])]
    cabin = [loose(wall, "w", "panel_brown"), loose(drape, "d", "cloth_oxblood")]
    fittings = join("fittings", [clean(join("t", trim + dark + plaque + deck), .05, .25, 3)])
    rooms = join("cabins", cabin + [clean(join("fur", wood + seat + brass), .0, .25, 4), clean(join("globes", globe), 0, 0, 5)])
    return (root("gate12_exterior", nodes + [fittings, rooms]),
            {"camera": [((11.0, -13.0, 1.7), (0.0, 0, 2.6), 62), ((2.5, -6.5, 1.7), (.4, 0, 2.6), 55), ((-19, -15, 11), (-4, 0, 3), 50), ((4.0, -3.4, 2.0), (4.0, 0, 2.4), 52)],
             "size": (1200, 800), "floor": False})


BUILDERS[P + "gate12_exterior"] = gate12_exterior


# ---------------------------------------------------------------- the arrivals service core, its gallery and pillars
def _studs(points, r=.016, want=(90, 0, 0), mat="gun_steel"):
    return [hc.cyl(r, r * .9, p, want, mat, 0, 6, name="stud") for p in points]


def _framed(w, h, at, y, mat="dark_enamel", mould="brass", bar=.04, proud=.018):
    """A flat panel on a face at y with a moulding round it (faces -Y). at = (x, z) of its middle."""
    x, z = at
    return [box((w, .012, h), (x, y - .006, z), mat, .004, 1),
            box((w + bar, proud + .012, bar), (x, y - proud / 2, z + h / 2), mould, .008, 1),
            box((w + bar, proud + .012, bar), (x, y - proud / 2, z - h / 2), mould, .008, 1),
            box((bar, proud + .012, h - bar), (x - w / 2, y - proud / 2, z), mould, .008, 1),
            box((bar, proud + .012, h - bar), (x + w / 2, y - proud / 2, z), mould, .008, 1)]


def _core_face(width, holes):
    """Deco wall dressing for one face of the core, built on the plane y = 0 facing -Y, centred on x.
    holes: x spans the dado and panels keep clear of."""
    w, brass, dark = [], [], []
    spans = [(-width / 2, width / 2)]
    for a, b in holes:
        spans = [q for s0, s1 in spans for q in ((s0, min(s1, a)), (max(s0, b), s1)) if q[1] - q[0] > .12]
    for a, b in spans:
        w.append(box((b - a, .03, .22), ((a + b) / 2, -.015, .11), "dark_steel", .01, 1))
        n = max(1, round((b - a) / .7))
        for i in range(n):
            x = a + (b - a) * (i + .5) / n
            dark += _framed((b - a) / n - .12, .74, (x, .68), 0, "panel_brown", "dark_steel", .045)
        brass.append(box((b - a, .045, .055), ((a + b) / 2, -.0225, 1.15), "brass", .016, 2))
        brass += _studs([(a + (b - a) * (i + .5) / (n * 3), -.033, .25) for i in range(n * 3)], .012)
    return w, brass, dark


def arrivals_core():
    """5.8 m wide west face (engine x 8.6 when placed at yaw -90), 5.4 m deep and high, with two cream pilasters."""
    body = [box((5.8, 5.36, 5.36), (0, 2.7, 2.69), "dark_enamel", .02, 1)]
    base, brass, dado, cream, metal = [], [], [], [], []
    for turn, at, width, holes in ((0, (0, 0, 0), 5.8, [(.78, 2.02)]), (-90, (-2.9, 2.7, 0), 5.4, []), (90, (2.9, 2.7, 0), 5.4, [])):
        a, b, c = _core_face(width, holes)
        if turn == 0:
            # the number's panel, a dial over the door, a louvred vent and the panel seams above the dado
            c += _framed(1.55, 1.62, (-1.2, 2.5), 0, "sign_dark", "brass", .05)
            for x, pw, z0, z1 in ((-2.3, .48, 1.3, 4.6), (-1.2, 1.55, 4.15, 4.6), (.12, .8, 1.3, 4.6), (1.4, 1.24, 4.0, 4.6), (2.42, .42, 1.3, 4.6)):
                c += _framed(pw, z1 - z0, (x, (z0 + z1) / 2), 0, "dark_enamel", "dark_steel", .035, .012)
                b += _studs([(x + sx * (pw / 2 - .07), -.016, z) for sx in (-1, 1) for z in (z0 + .08, (z0 + z1) / 2, z1 - .08)], .014)
            metal += [lathe([(.40, 0), (.40, .05), (.34, .08), (.33, .03), (0, .03)], (1.4, 0, 3.4), (90, 0, 0), "brass", sides=32),
                      cyl(.33, .012, (1.4, -.034, 3.4), (90, 0, 0), "porcelain", sides=32, bevel=0)]
            for k in range(12):
                t = math.tau * k / 12
                metal.append(box((.016, .006, .06 if k % 3 == 0 else .035), (1.4 + .27 * math.sin(t), -.042, 3.4 + .27 * math.cos(t)), "ink_black", 0, rot=(0, math.degrees(t), 0)))
            for ang, ln, wd in ((-58, .17, .026), (62, .25, .016)):
                t = math.radians(ang)
                metal.append(box((wd, .006, ln), (1.4 + ln / 2 * math.sin(t), -.05, 3.4 + ln / 2 * math.cos(t)), "ink_black", 0, rot=(0, ang, 0)))
            metal.append(box((.72, .03, .46), (.12, -.015, 3.55), "dark_steel", .008, 1))
            for i in range(6):
                metal.append(box((.62, .03, .03), (.12, -.034, 3.39 + i * .064), "gun_steel", .006, 1, rot=(35, 0, 0)))
            # a conduit drops from the cornice to the switch box beside the door
            metal += [rod((.42, -.035, 1.45), (.42, -.035, 4.7), .022, "brushed_steel", 8), box((.14, .05, .2), (.42, -.025, 4.0), "gun_steel", .012, 1)]
            metal += [box((.07, .06, .04), (.42, -.03, z), "dark_steel", .006, 1) for z in (1.6, 2.6, 3.2, 4.45)]
        else:
            for i in range(3):
                x = -width / 2 + width * (i + .5) / 3
                c += _framed(width / 3 - .22, 3.25, (x, 2.95), 0, "dark_enamel", "dark_steel", .04, .014)
                b += _studs([(x + sx * (width / 6 - .18), -.018, z) for sx in (-1, 1) for z in (1.42, 2.95, 4.5)], .014)
        for part, items in ((base, a), (brass, b), (dado, c)):
            if turn:
                o = join("face", items)
                hc.move(o, rot=(0, 0, turn))
                hc.move(o, at)
                part.append(o)
            else:
                part += items
    # cornice: three steps, carried round all three faces
    for z, h, out, mat in ((4.84, .09, .07, "brass"), (5.02, .24, .10, "cream_enamel"), (5.24, .2, .17, "cream_enamel")):
        cream.append(box((5.8 + 2 * out, 5.4 + out, h), (0, 2.7 - out / 2, z), mat, .025, 2))
    for i in range(29):
        cream.append(box((.09, .07, .11), (-2.8 + .2 * i, -.11, 4.84), "cream_enamel", .012, 1))
    # the pilasters at the front corners: plinth, fluted shaft, brass collars, stepped capital
    for x, w in ((-3.2, .7), (3.1, .5)):
        cream += [box((w, .9, .3), (x, .15, .15), "dark_steel", .03, 2), box((w - .08, .82, .14), (x, .15, .36), "cream_enamel", .025, 2),
                  box((w - .14, .76, 4.45), (x, .15, 2.66), "cream_enamel", .02, 1)]
        for k in (-1, 0, 1):
            cream.append(box((w * .13, .05, 3.5), (x + k * w * .22, -.245, 2.55), "cream_enamel", .018, 2))
        for z in (.5, 4.42):
            brass.append(box((w - .08, .83, .08), (x, .15, z), "brass", .022, 2))
        for z, gw, h in ((4.98, -.07, .2), (5.14, -.02, .13), (5.3, .02, .18)):
            cream.append(box((w + gw, .88 + gw, h), (x, .15, z), "cream_enamel", .025, 2))
    return done("arrivals_core", {"shell": body, "base": base, "brass": brass, "panels": dado, "cream": cream, "fittings": metal},
                views={"camera": [((-4.6, -7.4, 1.7), (0, .6, 2.5), 55), ((0, -8.6, 2.6), (0, 0, 2.7), 50), ((3.2, -3.6, 1.7), (1.0, 0, 2.4), 52)], "floor": True},
                clean=("shell",))


def gallery_slab():
    """The gallery's floor, 20.8 long (x), 5.1 deep (y), z 0..0.36: fascia to the west (-Y), coffered soffit below."""
    deck = [box((20.8, 5.04, .24), (0, 0, .23), "dark_enamel", .012, 1)]
    cream, brass, soffit = [], [], []
    for y in (-2.50, 2.50):
        cream += [box((20.8, .12, .26), (0, y, .19), "cream_enamel", .03, 2), box((20.8, .17, .08), (0, y, .33), "cream_enamel", .022, 2),
                  box((20.8, .15, .07), (0, y, .03), "cream_enamel", .022, 2)]
    brass.append(box((20.8, .022, .03), (0, -2.565, .215), "brass", .008, 1))
    for i in range(27):
        x = -10.14 + .78 * i
        brass += _framed(.58, .10, (x, .15), -2.56, "dark_enamel", "brass", .018, .01)
    beams = (-10.28, -8.2, -5.2, -2.9, .6, 3.0, 5.4, 7.8, 10.28)
    for x in beams:
        soffit += [box((.2, 4.9, .12), (x, 0, .0), "cream_enamel", .022, 2), box((.09, 4.9, .05), (x, 0, -.075), "dark_steel", .012, 1)]
        soffit += [hc.cyl(.02, .016, (x, y, -.108), (0, 0, 0), "brass", 0, 6, name="stud") for y in (-2.1, -.9, .9, 2.1)]
    for y in (-.95, 1.25):
        soffit.append(box((20.6, .1, .06), (0, y, .085), "dark_steel", .016, 1))
    for x0, x1 in zip(beams, beams[1:]):
        for y0, y1 in ((-2.4, -1.05), (-.85, 1.15), (1.35, 2.4)):
            cx, cy, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 - .38, y1 - y0 - .14
            soffit.append(box((w, d, .025), (cx, cy, .10), "panel_brown", .008, 1))
            for dx, dy, sx, sy in ((0, d / 2, w, .035), (0, -d / 2, w, .035), (w / 2, 0, .035, d), (-w / 2, 0, .035, d)):
                soffit.append(box((sx, sy, .03), (cx + dx, cy + dy, .095), "brass", .008, 1))
    return done("gallery_slab", {"deck": deck, "fascia": cream, "brass": brass, "soffit": soffit},
                views={"camera": [((-7.0, -9.0, -3.8), (0, 0, .1), 55), ((3.0, -5.0, -1.4), (1.5, -1.5, .1), 55)], "floor": False},
                clean=("deck", "soffit", "fascia", "brass"))


def gallery_pillar():
    """0.7 square, 5.4 tall: stepped plinth, ribbed octagonal shaft, brass collars, stepped capital."""
    cream, brass, dark = [], [], []
    dark += [box((.7, .7, .28), (0, 0, .14), "dark_steel", .03, 2)]
    cream += [box((.6, .6, .14), (0, 0, .35), "cream_enamel", .025, 2), box((.5, .5, .36), (0, 0, .6), "cream_enamel", .03, 2),
              lathe([(.235, .78), (.235, 4.62)], (0, 0, 0), mat="cream_enamel", sides=8, smooth=20)]
    for k in range(8):
        a = math.tau * (k + .5) / 8
        cream.append(box((.035, .06, 3.3), (.222 * math.cos(a), .222 * math.sin(a), 2.75), "cream_enamel", .012, 1, rot=(0, 0, math.degrees(a))))
    for z, r in ((.83, .27), (1.06, .25), (4.45, .25), (4.66, .28)):
        brass.append(lathe([(r - .04, -.04), (r, -.028), (r + .012, 0), (r, .028), (r - .04, .04)], (0, 0, z), mat="brass", sides=24))
    for z, s, h in ((4.82, .5, .24), (5.02, .59, .17), (5.19, .66, .17), (5.34, .7, .12)):
        cream.append(box((s, s, h), (0, 0, z), "cream_enamel", .03, 2))
    for k in range(4):
        a = math.pi / 2 * k
        dark += _studs([(.27 * math.sin(a) + dx * math.cos(a), -.27 * math.cos(a) + dx * math.sin(a), .14) for dx in (-.24, .24)], .018)
        brass.append(box((.3, .014, .05), (.252 * math.sin(a), -.252 * math.cos(a), .66), "brass", .004, 1, rot=(0, 0, math.degrees(a))))
    return done("gallery_pillar", {"plinth": dark, "shaft": cream, "brass": brass},
                views={"camera": [((-2.2, -3.4, 1.6), (0, 0, 2.2), 62), ((-1.3, -1.8, 4.2), (0, 0, 4.9), 48), ((-1.2, -1.7, 1.2), (0, 0, .6), 48)]})


# ---------------------------------------------------------------- the salon's junction board
def junction_board():
    """On the west wall (y = 0 is the wall, front -Y): the board stands .1 proud, z .7..1.9; three coloured feeds run
    up from the floor at x .6 (A), 0 (B), -.6 (C) to their terminals at z 1.38."""
    board = [box((2.0, .07, 1.2), (0, -.035, 1.3), "dark_enamel", .012, 1)]
    frame, fit, feeds, cer = [], [], [], []
    for z in (.72, 1.88):
        frame.append(box((2.04, .05, .06), (0, -.075, z), "brass", .016, 2))
    for x in (-.99, .99):
        frame.append(box((.06, .05, 1.12), (x, -.075, 1.3), "brass", .016, 2))
    frame += _studs([(x, -.102, z) for z in (.72, 1.88) for x in (-.97, -.66, -.33, 0, .33, .66, .97)], .012)
    for x, mat in ((.6, "blue_paint"), (0, "red_paint"), (-.6, "yellow_paint")):
        fit += _framed(.42, .9, (x, 1.24), -.07, "panel_brown", "dark_steel", .025, .014)
        fit += _studs([(x + sx * .17, -.09, z) for sx in (-1, 1) for z in (.83, 1.65)], .011)
        # the feed: floor gland, cable, two saddle clamps
        feeds.append(rod((x, -.137, .03), (x, -.137, 1.32), .028, mat, 10))
        feeds.append(box((.3, .012, .05), (x, -.09, .78), mat, .003, 1))
        fit += [cyl(.052, .06, (x, -.137, .03), mat="gun_steel", sides=10, bevel=0), cyl(.04, .07, (x, -.137, .09), mat="brass", sides=10, bevel=0)]
        for z in (.34, .66):
            fit += [box((.11, .045, .035), (x, -.15, z), "gun_steel", .008, 1), box((.035, .09, .035), (x - .04, -.11, z), "gun_steel", .006, 1),
                    box((.035, .09, .035), (x + .04, -.11, z), "gun_steel", .006, 1)]
        # fuse jaws at the jumper, the terminal on its porcelain at the cutting height
        for z in (.955, 1.135):
            fit += [box((.085, .08, .022), (x, -.125, z), "copper", .005, 1), box((.02, .03, .05), (x - .045, -.165, z), "copper", .004, 1),
                    box((.02, .03, .05), (x + .045, -.165, z), "copper", .004, 1)]
        cer += [box((.17, .05, .12), (x, -.095, 1.39), "porcelain", .014, 2)]
        for dx in (-.05, .05):
            cer.append(lathe([(0, 0), (.03, 0), (.022, .018), (.028, .03), (.018, .048), (0, .048)], (x + dx, -.115, 1.39), (90, 0, 0), "porcelain", sides=12))
            fit.append(cyl(.011, .03, (x + dx, -.175, 1.39), (90, 0, 0), "brass", sides=8, bevel=0))
        fit.append(rod((x - .05, -.17, 1.39), (x + .05, -.17, 1.39), .007, "copper", 6))
        fit.append(rod((x, -.137, 1.32), (x, -.165, 1.385), .014, "copper", 6))
        # pilot lens in a brass bezel
        fit += [lathe([(.052, 0), (.052, .025), (.04, .036), (.036, .012)], (x, -.07, 1.65), (90, 0, 0), "brass", sides=16),
                hc.sphere(.034, (x, -.085, 1.65), (1, .6, 1), "glass_amber", 6)]
    for z in (.34, .66):        # strut channel holding the clamps off the wall below the board
        frame.append(box((1.62, .07, .05), (0, -.035, z), "dark_steel", .008, 1))
    for x in (-.3, .3):
        fit += [lathe([(.11, 0), (.11, .035), (.092, .05), (.088, .022), (0, .022)], (x, -.07, 1.54), (90, 0, 0), "brass", sides=24),
                cyl(.088, .006, (x, -.095, 1.54), (90, 0, 0), "porcelain", sides=24, bevel=0),
                box((.008, .004, .075), (x + .022, -.101, 1.562), "ink_black", 0, rot=(0, 36 if x < 0 else -28, 0))]
        fit += [box((.012, .004, .022), (x + .07 * math.sin(a), -.1, 1.54 + .07 * math.cos(a)), "ink_black", 0, rot=(0, math.degrees(a), 0)) for a in (-1.0, -.5, 0, .5, 1.0)]
        # knife switch below the dial
        fit += [box((.12, .035, .26), (x, -.085, 1.1), "sign_dark", .008, 1), rod((x - .03, -.12, 1.02), (x - .03, -.155, 1.17), .008, "copper", 6),
                rod((x + .03, -.12, 1.02), (x + .03, -.155, 1.17), .008, "copper", 6), rod((x - .05, -.155, 1.17), (x + .05, -.155, 1.17), .016, "plastic_black", 8)]
    conduit = [rod((x, -.05, 1.9), (x, -.05, 2.55), .03, "brushed_steel", 8) for x in (-.86, .86)]
    conduit += [box((.11, .09, .05), (x, -.05, z), "gun_steel", .01, 1) for x in (-.86, .86) for z in (1.93, 2.3)]
    return done("junction_board", {"board": board, "frame": frame, "fittings": fit, "feeds": feeds, "insulators": cer, "conduit": conduit},
                views={"camera": [((0, -3.0, 1.45), (0, 0, 1.25), 48), ((1.7, -1.6, 1.55), (.2, 0, 1.2), 50), ((.3, -.95, 1.45), (.3, 0, 1.25), 52)]},
                clean=("board",))


# ---------------------------------------------------------------- the clinic's fire-door headers and walkway hangers
def fire_door_header():
    """2.2 x .62 x .16 with the lettering's faces left flat at |y| = .078; origin at the middle of its underside."""
    body = [box((2.2, .156, .62), (0, 0, .31), "dark_enamel", .012, 1)]
    red, steel = [], []
    for z in (.035, .585):
        red.append(box((2.24, .196, .07), (0, 0, z), "red_paint", .016, 2))
    for x in (-1.075, 1.075):
        steel.append(box((.09, .21, .66), (x, 0, .31), "gun_steel", .018, 2))
        steel += _studs([(x, s * .112, z) for s in (-1, 1) for z in (.09, .31, .53)], .018)
    steel += _studs([(x, s * .1, z) for s in (-1, 1) for x in (-.72, -.36, 0, .36, .72) for z in (.035, .585)], .013)
    # the door's closer and hold-open magnet along the top
    steel += [box((.62, .13, .11), (-.45, 0, .675), "dark_steel", .025, 2), cyl(.05, .1, (-.11, 0, .69), (0, 90, 0), "brass", sides=14, bevel=0),
              rod((-.08, 0, .69), (.55, 0, .66), .014, "brushed_steel", 8), box((.07, .09, .06), (.57, 0, .65), "gun_steel", .012, 1),
              box((.16, .1, .07), (.88, 0, .655), "dark_steel", .018, 2)]
    return done("fire_door_header", {"header": body, "bands": red, "steel": steel},
                views={"camera": [((-1.6, -2.3, -.2), (0, 0, .35), 46), ((0, -2.6, .35), (0, 0, .35), 46)], "floor": False}, clean=("header",))


def truss_hanger():
    """A 6.2 m tension rod: clevis on the walkway steel, turnbuckle, bolted plate at the roof."""
    rodp = [rod((0, 0, .14), (0, 0, 2.95), .022, "dark_steel", 8), rod((0, 0, 3.45), (0, 0, 6.14), .022, "dark_steel", 8)]
    fit = [box((.22, .22, .025), (0, 0, -.012), "gun_steel", .006, 1), box((.022, .1, .17), (-.035, 0, .085), "gun_steel", .006, 1),
           box((.022, .1, .17), (.035, 0, .085), "gun_steel", .006, 1), cyl(.018, .13, (0, 0, .12), (0, 90, 0), "brass", sides=8, bevel=0),
           cyl(.035, .1, (0, 0, .22), mat="gun_steel", sides=8, bevel=0)]
    for x in (-.033, .033):
        fit.append(rod((x, 0, 3.0), (x, 0, 3.4), .011, "gun_steel", 6))
    for z in (2.97, 3.43):
        fit += [box((.11, .06, .06), (0, 0, z), "gun_steel", .012, 1), cyl(.034, .035, (0, 0, z + (.045 if z > 3 else -.045)), mat="brass", sides=6, bevel=0)]
    fit += [cyl(.036, .09, (0, 0, z), mat="gun_steel", sides=8, bevel=0) for z in (1.6, 4.8)]
    fit += [box((.34, .34, .035), (0, 0, 6.182), "gun_steel", .008, 1), box((.022, .12, .12), (-.04, 0, 6.1), "gun_steel", .005, 1),
            box((.022, .12, .12), (.04, 0, 6.1), "gun_steel", .005, 1), cyl(.02, .14, (0, 0, 6.09), (0, 90, 0), "brass", sides=8, bevel=0)]
    fit += [hc.cyl(.022, .022, (sx * .12, sy * .12, 6.155), (0, 0, 0), "brushed_steel", 0, 6, name="stud") for sx in (-1, 1) for sy in (-1, 1)]
    return done("truss_hanger", {"rod": rodp, "fittings": fit},
                views={"camera": [((-.8, -1.1, .6), (0, 0, .2), 46), ((-1.0, -1.4, 3.3), (0, 0, 3.2), 46), ((-.8, -1.0, 5.4), (0, 0, 6.1), 46)], "floor": False})


# ---------------------------------------------------------------- the bridge's emergency shutter frame
def shutter_frame():
    """7.6 wide, .4 deep, piers 2.8 high and a lintel to 3.25 round a 2.4 opening; the display's board hangs over it.
    Both faces are dressed. Front (-Y) is the side people come from."""
    core, plate, red, steel, hazard, lamps = [], [], [], [], [], []
    for sx in (-1, 1):
        core.append(box((2.56, .32, 2.8), (sx * 2.51, 0, 1.4), "dark_steel", .012, 1))
    for s in (-1, 1):                                    # the two faces
        y = s * .16
        out = s * .2
        for sx in (-1, 1):
            for x0, x1 in ((1.45, 2.5), (2.52, 3.62)):
                for z0, z1 in ((.3, 1.2), (1.22, 1.9), (1.92, 2.78)):
                    cx = sx * (x0 + x1) / 2
                    plate.append(box((x1 - x0 - .02, .04, z1 - z0 - .02), (cx, y + s * .012, (z0 + z1) / 2), "navy_paint", .008, 1))
                    steel += _studs([(cx + dx * ((x1 - x0) / 2 - .08), y + s * .036, z) for dx in (-1, -.33, .33, 1) for z in (z0 + .07, z1 - .07)], .016)
            steel.append(box((2.56, .07, .28), (sx * 2.51, s * .175, .14), "gun_steel", .016, 2))
            # the guide channel beside the opening with hazard stripes on it
            steel.append(box((.18, .08, 2.8), (sx * 1.31, s * .17, 1.4), "gun_steel", .016, 2))
            steel.append(box((.04, .1, 2.8), (sx * 1.225, s * .18, 1.4), "brushed_steel", .01, 1))
            hazard.append(box((.14, .012, 2.45), (sx * 1.31, s * .214, 1.53), "yellow_paint", .002, 1))
            for i in range(9):
                hazard.append(box((.135, .006, .09), (sx * 1.31, s * .222, .48 + i * .26), "dark_enamel", .001, 1, rot=(0, sx * s * 34, 0)))
            steel.append(box((.14, .09, 2.8), (sx * 3.73, s * .17, 1.4), "gun_steel", .02, 2))
            steel += _studs([(sx * 3.73, s * .222, .25 + .3 * i) for i in range(9)], .018)
        # lintel and the shutter's drum cowl
        red.append(box((7.6, .08, .45), (0, y, 3.025), "red_paint", .018, 2))
        red.append(box((7.66, .11, .08), (0, y, 3.22), "red_paint", .022, 2))
        steel.append(box((7.64, .1, .06), (0, y + s * .005, 2.815), "gun_steel", .014, 1))
        for i in range(10):
            x = -3.42 + .76 * i
            steel.append(box((.03, .025, .34), (x, out + s * .006, 3.02), "gun_steel", .006, 1))
            steel += _studs([(x + .06, out + s * .006, z) for z in (2.92, 3.12)], .016)
    red.append(box((7.6, .24, .45), (0, 0, 3.025), "red_paint", .012, 1))
    core.append(box((2.9, .28, .22), (0, 0, 2.93), "dark_steel", .02, 1))
    # the sign's plate on the front (the level letters it) and a gauge cabinet on the other pier
    plate.append(box((1.95, .03, .52), (2.5, -.196, 2.2), "sign_dark", .006, 1))
    for dz in (-.28, .28):
        steel.append(box((2.02, .045, .04), (2.5, -.2, 2.2 + dz), "brass", .01, 1))
    for dx in (-.99, .99):
        steel.append(box((.04, .045, .56), (2.5 + dx, -.2, 2.2), "brass", .01, 1))
    steel += [box((.5, .09, .7), (-2.5, -.24, 1.45), "gun_steel", .025, 2), lathe([(.13, 0), (.13, .03), (.11, .045), (.105, .018), (0, .018)], (-2.5, -.285, 1.6), (90, 0, 0), "brass", sides=24),
              cyl(.105, .006, (-2.5, -.306, 1.6), (90, 0, 0), "porcelain", sides=24, bevel=0), box((.012, .004, .09), (-2.47, -.312, 1.63), "ink_black", 0, rot=(0, 35, 0)),
              rod((-2.66, -.3, 1.2), (-2.34, -.3, 1.2), .022, "red_paint", 10), rod((-2.38, -.29, 2.0), (-2.38, -.29, 2.8), .028, "brushed_steel", 8)]
    # display housing on two brackets
    steel.append(box((5.1, .06, .44), (0, -.20, 3.55), "dark_steel", .012, 1))
    for z in (3.33, 3.77):
        steel.append(box((5.18, .14, .05), (0, -.22, z), "gun_steel", .012, 1))
    for x in (-2.57, 2.57):
        steel.append(box((.07, .14, .46), (x, -.22, 3.55), "gun_steel", .014, 1))
    for x in (-2.2, 2.2):
        steel.append(box((.12, .2, .2), (x, -.08, 3.3), "gun_steel", .016, 1))
    for x in (-3.45, 3.45):
        steel.append(cyl(.11, .07, (x, 0, 3.295), mat="gun_steel", sides=14, bevel=0))
        lamps.append(hc.sphere(.085, (x, 0, 3.34), mat="lamp_red", rings=8))
    return done("shutter_frame", {"core": core, "plates": plate, "lintel": red, "steel": steel, "hazard": hazard, "beacons": lamps},
                views={"camera": [((-3.6, -7.2, 1.7), (0, 0, 1.9), 52), ((2.6, -2.8, 1.7), (1.9, 0, 1.9), 55), ((3.6, 7.0, 1.7), (0, 0, 1.8), 52)]},
                clean=("core", "beacons"))


BUILDERS.update({P + f.__name__: f for f in (arrivals_core, gallery_slab, gallery_pillar, junction_board, fire_door_header, truss_hanger, shutter_frame)})


if __name__ == "__main__":
    hc.main(BUILDERS)
