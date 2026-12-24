"""The Porter, first boss: a red-jacketed luggage handler hung from an overhead twin rail (reference 01), its rail
pieces and switch, and the rig description the game solves its arms with.

    python tools/blend.py assets_src/blender/porter.py [porter porter_rail_straight ...] [--preview] [--pose] [--shots=ref,mask]

Geometry is authored in floor coordinates (z = 0 is the deck under the machine); the exported origin is the rail
trolley: the running surface of the twin rail, H above the deck.
"""
import json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, bpy
from mathutils import Matrix, Vector, noise
import hc

H = 4.95                                   # running surface of the rail above the deck
V = Vector
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def lerp_table(t, x):
    """Piecewise linear over [(key, a, b, ...)] with descending or ascending keys."""
    pts = sorted(t)
    if x <= pts[0][0]: return pts[0][1:]
    for a, b in zip(pts, pts[1:]):
        if x <= b[0]:
            k = (x - a[0]) / (b[0] - a[0]); return tuple(p + (q - p) * k for p, q in zip(a[1:], b[1:]))
    return pts[-1][1:]


def along(a, b, r, mat="dark_steel", sides=10, name="rod", bevel=.002):
    """Cylinder from a to b."""
    a, b = V(a), V(b); d = b - a; o = hc.cyl(r, d.length, mat=mat, sides=sides, bevel=bevel, name=name)
    o.data.transform(Matrix.Translation((a + b) / 2) @ Z.rotation_difference(d.normalized()).to_matrix().to_4x4()); return o


def bolts(positions, r=.006, h=.004, axis=(0, 0, 1), mat="gun_steel"):
    """Plain hex heads: at this size a bevel is all triangles and no light."""
    q = Z.rotation_difference(V(axis)).to_matrix().to_4x4(); parts = []
    for i, p in enumerate(positions): o = hc.cyl(r, h, (0, 0, h / 2), (0, 0, i * 23), mat, 0, 6); o.data.transform(Matrix.Translation(p) @ q); parts.append(o)
    return hc.join("bolts", parts)


def bar(a, b, w, d, mat="dark_steel", bevel=.006, name="bar", over=0.0):
    """Bevelled rectangular bar from a to b: w across (x-ish), d deep (y-ish)."""
    a, b = V(a), V(b); v = b - a; u = v.normalized(); o = hc.box((w, d, v.length + over * 2), mat=mat, bevel=bevel, segments=1, name=name)
    o.data.transform(Matrix.Translation((a + b) / 2) @ Z.rotation_difference(u).to_matrix().to_4x4()); return o


def drum(c, axis, r, length, mat="dark_steel", sides=18, bevel=.008, name="drum"):
    sides = min(sides, 20 if r > .06 else 12); bevel = bevel if r > .045 else 0
    a = V(axis).normalized() * length / 2; return along(V(c) - a, V(c) + a, r, mat, sides, name, bevel)


def ring(c, axis, R, r, mat="dark_steel", n=16, sides=6, name="ring"):
    n, sides = min(n, 24), min(sides, 6)
    q = Z.rotation_difference(V(axis).normalized()); pts = [V(c) + q @ V((R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n), 0)) for i in range(n)]
    return hc.tube(pts, r, mat, sides, closed=True, name=name)


def cable(points, r=.008, mat="cable_black", per=4, sides=5): return hc.tube(points, r, mat, sides, smooth=min(per, 5), name="cable")


def hose(points, r, ribs):
    """hc.hose at a third of the triangles: eight sides, two rings per rib."""
    pts = hc.smooth_path(points, 10); L = sum((b - a).length for a, b in zip(pts, pts[1:])); n = max(int(L * ribs * .45) * 2, 8); acc = [0]
    for a, b in zip(pts, pts[1:]): acc.append(acc[-1] + (b - a).length)
    out = []; k = 0
    for i in range(n + 1):
        want = L * i / n
        while k < len(pts) - 2 and acc[k + 1] < want: k += 1
        out.append(pts[k].lerp(pts[k + 1], min((want - acc[k]) / max(acc[k + 1] - acc[k], 1e-6), 1)))
    return hc.tube(out, r, "rubber_black", 6, name="hose", radii=[1.0, .8] * (n // 2) + [1.0])


def node(name, parts, pivot, up=None):
    o = hc.join(name, parts, origin=tuple(pivot))
    if up: hc.parent(o, up)
    return o


def grid(name, rows, mat, skip=None, smooth=50, thickness=0.0, wrap=False):
    """Mesh from rows of points; skip(i, j) drops a quad. thickness > 0 gives a real shell with a rim."""
    bm = bmesh.new(); vs = [[bm.verts.new(p) for p in r] for r in rows]; n = len(rows[0])
    for j in range(len(rows) - 1):
        for i in range(n if wrap else n - 1):
            if skip and skip(i, j): continue
            k = (i + 1) % n
            try: bm.faces.new((vs[j][i], vs[j + 1][i], vs[j + 1][k], vs[j][k]))
            except ValueError: pass
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    o = hc.from_bmesh(bm, name, mat, smooth=smooth)
    if thickness:
        m = o.modifiers.new("s", "SOLIDIFY"); m.thickness = thickness; m.offset = 0; hc.apply(o)
    return o


# ================================================================ coat
TOP = [(3.555, .17, .125), (3.545, .29, .17), (3.505, .43, .215), (3.425, .54, .25), (3.30, .56, .265)]   # z, half width, half depth
BODY = [(3.30, .56, .265), (3.10, .47, .275), (2.90, .40, .24), (2.68, .325, .20), (2.50, .33, .20), (2.25, .345, .21), (1.95, .33, .20), (1.50, .27, .17)]
SLOPE = [(3.555, -.02, -.02), (3.30, -.01, -.04), (2.9, .03, -.03), (2.5, .075, 0), (1.9, .13, .02), (1.5, .15, .02)]   # z, centre x, centre y


class Coat:
    def __init__(self, seed=7):
        r = random.Random(seed); self.strips = []; t = -math.pi
        while t < math.pi - .001:
            w = r.uniform(.11, .30); e = min(t + w, math.pi)
            if math.pi - e < .09: e = math.pi
            self.strips.append((t, e, r.uniform(.03, .40) ** 1.0, r.uniform(-.02, .32), r.uniform(-1, 1), r.uniform(-1, 1))); t = e

    def strip(self, th):
        th = (th + math.pi) % (2 * math.pi) - math.pi
        for s in self.strips:
            if s[0] <= th < s[1]: return s
        return self.strips[-1]

    def base_hem(self, th):
        g = lambda c, w: math.exp(-((((th - c + math.pi) % (2 * math.pi)) - math.pi) / w) ** 2)
        return 2.30 + .22 * math.sin(th) ** 2 - .42 * g(.42, .42) - .14 * g(-.55, .3) - .30 * g(math.pi, .8)

    def bottom(self, th):
        a, b, long, *_ = self.strip(th); u = ((th + math.pi) % (2 * math.pi) - math.pi - a) / (b - a)
        return self.base_hem(th) - long * (1 - abs(2 * u - 1) ** 1.4) - .045 * noise.noise(V((th * 23, 3.1, 0))) - .025 * noise.noise(V((th * 71, 1.3, 0)))

    def point(self, th, z, a, b, off=0.0, hang=True):
        s, c = math.sin(th), math.cos(th); cx, cy = lerp_table(SLOPE, z)
        ex = math.copysign(abs(s) ** .82, s); ey = -math.copysign(abs(c) ** .82, c)
        down = max(0.0, min(1.0, (3.45 - z) / 1.3)); front = math.exp(-((math.atan2(s, c)) / .75) ** 2)
        chest = front * (1 if z > 2.62 else max(0, 1 - (2.62 - z) / .2))
        wob = noise.noise(V((s * 2.1, c * 2.1, z * 1.7)))
        pleat = (abs(math.sin(th * 5.5 + 2.6 * wob + z * 1.3)) - .62) * (.014 + .085 * down ** 1.5) * (1 - .8 * chest)
        fine = (abs(math.sin(th * 14 + 3.0 * noise.noise(V((s * 4, c * 4, z * 3.3))) - z * 3)) - .6) * (.008 + .022 * down) * (1 - .7 * chest)
        drape = .017 * math.sin(z * 19 + abs(s) * 11 + 3 * wob) * math.exp(-((z - 3.12) / .25) ** 2) * (1 - .55 * front)
        bunch = .016 * math.sin(z * 41 + 6 * noise.noise(V((s * 3, c * 3, 0)))) * math.exp(-((z - 2.66) / .14) ** 2)
        rumple = .016 * noise.noise(V((s * 6, c * 6, z * 5.5))) + .006 * noise.noise(V((s * 17, c * 17, z * 16)))
        d = (pleat + fine + drape + bunch) * min(1, max(0, (3.53 - z) / .12)) + rumple + off
        n = V((s / a, -c / b, 0)).normalized()
        p = V((cx + a * ex, cy + b * ey, z)) + n * d
        if hang:
            st = self.strip(th); slit = self.base_hem(th) + st[3]
            if z < slit:
                k = (slit - z) / .35; t = V((c, s, 0)); p += n * (st[4] * .045 * k) + t * (st[5] * .03 * k)
        return p

    def surf(self, th, z, off=0.0):
        a, b = lerp_table(BODY, z); return self.point(th, z, a, b, off)

    def at_x(self, x, z, off=0.0, back=False):
        """Point on the front (or back) of the coat with a given x."""
        lo, hi = -1.5, 1.5
        for _ in range(24):
            m = (lo + hi) / 2; th = math.pi - m if back else m
            if self.surf(th, z, off).x < x: lo = m
            else: hi = m
        return self.surf(math.pi - lo if back else lo, z, off)

    def mesh(self, cols=104, rows=27):
        ths = [-math.pi + 2 * math.pi * i / cols for i in range(cols)]
        bots = [self.bottom(t) for t in ths]; R = []
        for z, a, b in TOP[:-1]:
            R.append([self.point(t, z - .045 * math.sin(t) ** 2 * min(1, (3.555 - z) / .1) + .008 * noise.noise(V((t * 5, z * 9, 0))), a, b, hang=False) for t in ths])
        zs = []
        for j in range(rows + 1):
            v = j / rows; row = []; zr = []
            for i, t in enumerate(ths):
                top = 3.30 - .045 * math.sin(t) ** 2; z = top + (bots[i] - top) * v; row.append(self.surf(t, z)); zr.append(z)
            R.append(row); zs.append(zr)
        nt = len(TOP) - 1

        def skip(i, j):
            if j < nt: return False
            k = j - nt; z = (zs[k][i] + zs[min(k + 1, rows)][i]) / 2; t = ths[i] + math.pi / cols
            s = self.strip(ths[i]); s2 = self.strip(ths[(i + 1) % cols])
            if s != s2 and z < self.base_hem(t) + min(s[3], s2[3]) + .02: return True          # slit between strips
            p = R[j][i]
            if p.y < 0 and z > 2.90 + 2.2 * abs(p.x + .17) + .04 * noise.noise(p * 19) and -.36 < p.x < .0: return True
            return z < 2.75 and noise.noise(p * 11.0 + V((4.2, 0, 0))) > .55 - .10 * max(0, 2.3 - z)     # moth holes and tears
        return grid("coat", R, "cloth_oxblood", skip, 55, .009, wrap=True)


def flap(name, anchor, width, length, seed, out, thick=.007, mat="cloth_oxblood", cols=13, rows=9):
    """A torn panel hanging from the polyline `anchor`, falling by `length` with pleats, pushed along `out`."""
    r = random.Random(seed); pts = [V(p) for p in anchor]; out = V(out).normalized()
    seg = [(b - a).length for a, b in zip(pts, pts[1:])]; L = sum(seg)

    def top(u):
        d = u * L
        for k, s in enumerate(seg):
            if d <= s or k == len(seg) - 1: return pts[k].lerp(pts[k + 1], min(d / s, 1))
            d -= s
    teeth = [r.uniform(.45, 1.0) for _ in range(9)]; R = []
    for j in range(rows + 1):
        v = j / rows; row = []
        for i in range(cols + 1):
            u = i / cols; q = u * 8; k = int(min(q, 7.999)); f = q - k
            ln = length * (.55 * (teeth[k] * (1 - f) + teeth[k + 1] * f) + .45 * teeth[k] * (1 - abs(2 * f - 1)) + .08 * noise.noise(V((u * 31, seed, 0))))
            p = top(u) + V((0, 0, -ln * v))
            p += out * (v ** .6 * width * .5 + (abs(math.sin(u * 17 + seed + 2 * noise.noise(V((u * 4, v * 3, seed))))) - .6) * .05 * v ** .5 + .02 * noise.noise(V((u * 9, v * 7, seed))))
            row.append(p)
        R.append(row)
    skip = lambda i, j: (cols > 6 and i % 4 == 2 and j > rows * (.35 + .3 * r.random())) or (j > rows * .55 and noise.noise(V((i * .9, j * .7, seed))) > .48)
    return grid(name, R, mat, skip, 55, thick)


def button(p, n, r=.024):
    n = V(n).normalized(); q = Z.rotation_difference(n).to_matrix().to_4x4()
    o = hc.lathe([(0, 0), (r, 0), (r, .006), (r * .78, .011), (r * .66, .008), (r * .45, .013), (0, .017)], mat="brass", sides=14, smooth=40, name="button")
    o.data.transform(Matrix.Translation(p) @ q); return o


def build_coat():
    coat = Coat(); parts = [coat.mesh()]; r = random.Random(3)

    def normal(x, z):
        p = coat.at_x(x, z); a = coat.at_x(x + .02, z) - coat.at_x(x - .02, z); b = coat.at_x(x, z + .02) - coat.at_x(x, z - .02); n = a.cross(b)
        return (n if n.y < 0 else -n).normalized()
    # double-breasted front: five pairs of buttons with braid loops between them
    for k in range(5):
        z = 3.19 - .132 * k; half = .160 - .015 * k; mid = .075 + .015 * k
        for s in (-1, 1): x = mid + s * half; parts.append(button(coat.at_x(x, z, .026), normal(x, z) + V((0, 0, -.1)), .040 - .0012 * k))
        for dz in (.013, -.013):
            parts.append(hc.tube([coat.at_x(mid - half + half * 2 * i / 10, z + dz * (1 - .55 * math.sin(math.pi * i / 10)), .022) for i in range(11)], .012, "cloth_oxblood", 5, name="braid"))
    # placket edges and waist seam piping
    for s, x0, x1 in ((-1, -.19, -.10), (1, .25, .15)):
        parts.append(hc.tube([coat.at_x(x0 + (x1 - x0) * i / 16, 3.27 - .72 * i / 16, .011) for i in range(17)], .0065, "gold_trim", 6, name="pipe"))
    # the overlapping breast panel, a real second layer with its own thickness and edge
    R = [[coat.at_x(.075 + .015 * ((3.26 - z) / .132) + (.160 - .015 * ((3.26 - z) / .132) + .045) * (2 * i / 14 - 1), z, .010 + .004 * noise.noise(V((i * .8, z * 14, 3)))) for i in range(15)] for z in (3.27 - .755 * j / 18 for j in range(19))]
    parts.append(grid("breast", R, "cloth_oxblood", lambda i, j: j > 15 and i % 5 == 2, 55, .008))
    for col in (0, -1): parts.append(hc.tube([row[col] + V((0, -.006, 0)) for row in R[:-2]], .0062, "gold_trim", 5, name="pipe"))
    for x0, x1, side in ((-.31, -.165, -1), (.0, -.155, 1)):
        R = []
        for j in range(9):
            v = j / 8; z = 3.40 - .46 * v; x = x0 + (x1 - x0) * v; wide = .095 * math.sin(math.pi * min(1, v * .75 + .2)) * (1 - v * .5)
            R.append([coat.at_x(x, z, .016), coat.at_x(x + side * wide * .5, z, .04), coat.at_x(x + side * wide, z + .012, .022)])
        parts.append(grid("lapel", R, "cloth_oxblood", None, 40, .009)); parts.append(hc.tube([row[2] for row in R], .0055, "gold_trim", 5, name="pipe"))
    # shoulder seams
    for s in (-1, 1):
        parts.append(hc.tube([coat.surf(s * (.55 + .02 * i), 3.29 - .0 * i, .006) for i in range(0, 46, 4)], .0055, "cloth_oxblood", 6, name="seam"))
    # standing collar, open at the throat, its own thickness, piped along the top
    for name, rows_off, mat in (("collar", 0, "cloth_oxblood"),):
        R = []
        for j in range(5):
            v = j / 4; row = []
            for i in range(33):
                t = .42 + (2 * math.pi - .84) * i / 32; tall = .085 + .03 * (1 - math.cos(t)) / 2
                p = V((-.02 + (.168 + .028 * v) * math.sin(t), -.02 - (.125 + .022 * v) * math.cos(t), 3.548 + tall * v - .012 * (1 - v)))
                row.append(p + V((0, 0, .007 * noise.noise(V((t * 6, v * 4, 2))))))
            R.append(row)
        parts.append(grid(name, R, mat, None, 60, .014)); parts.append(hc.tube(R[-1], .0075, "gold_trim", 6, name="collarpipe"))
    # epaulettes with a button and a short fringe
    for s in (-1, 1):
        c = V((s * .40 - .01, -.05, 3.522)); rot = (0, s * 17, 0)
        e = hc.prism(hc.rounded_rect(.23, .14, .065), .024, rot=(90, 0, 0), mat="cloth_oxblood", bevel=.007, name="epaulette")
        rim = hc.tube([V((x, z, .015)) for x, z in hc.rounded_rect(.20, .11, .052)], .0075, "gold_trim", 6, closed=True)
        bits = [e, rim, button((-s * .07, 0, .012), Z, .019)]
        for i in range(9):
            a = -1.5 + 3 * i / 8; p = V((s * (.05 + .065 * math.cos(a)), .07 * math.sin(a), 0))
            bits.append(cable([p, p + V((s * .025, 0, -.02)), p + V((s * .03, r.uniform(-.01, .01), -.05 - r.random() * .05))], .006, "gold_trim", 2, 4))
        o = hc.join("ep", bits); hc.move(o, c, rot); parts.append(o)
    # torn shoulder cape, front and back of each shoulder
    for s in (-1, 1):
        wide = 1.0 if s > 0 else 1.35
        parts.append(flap("capef", [(s * .20, -.245, 3.45), (s * .40, -.27, 3.42), (s * .545, -.19, 3.38), (s * .575, -.02, 3.38)], .13 * wide * wide, .58 if s < 0 else .42, 11 + s, (s * .7, -.7, 0)))
        parts.append(flap("capeb", [(s * .575, .0, 3.38), (s * .54, .19, 3.39), (s * .36, .26, 3.43), (s * .14, .24, 3.47)], .14, .62, 23 + s, (s * .5, .8, 0)))
    # a few loose shreds hanging below the hem
    for i in range(9):
        t = r.uniform(-1.6, 2.4); z = coat.base_hem(t) + r.uniform(.0, .18); p = coat.surf(t, z, -.012); q = coat.surf(t + r.uniform(.03, .07), z, -.012)
        parts.append(flap("shred", [p, q], .02, r.uniform(.18, .42), 40 + i, (math.sin(t), -math.cos(t), 0), .005, cols=4, rows=6))
    for o in parts:
        for v in o.data.vertices: v.co = hang_twist(v.co)
    return parts


def hang_twist(p):
    """The coat hangs off true: chest turned toward the head, that shoulder dropped."""
    k = min(1.0, max(0.0, (p.z - 2.1) / 1.0)); broad = 1 + .10 * min(1.0, max(0.0, (p.z - 2.5) / .5))
    q = Matrix.Rotation(math.radians(-17 * k), 3, Z) @ V((p.x * broad, p.y, 0))
    return V((q.x, q.y, p.z + .11 * q.x * k))


# ================================================================ torso
NECK = V((-.36, -.14, 3.56))              # head joint
SHOULDER = lambda s: V((s * .60, 0, 3.345))
HIP = lambda s: V((s * .125 + .07, .03, 2.40))
TORSO = V((0, 0, 3.64))


def torso_frame():
    p = []
    # suspension eye and steel yoke the coat hangs from
    p.append(ring(TORSO + V((0, 0, .005)), Y, .048, .022, "gun_steel", 20, 10))
    p.append(bar(TORSO + V((0, 0, -.04)), (0, 0, 3.50), .075, .06, "dark_steel", .012))
    for s in (-1, 1):
        path = [V((0, 0, 3.55)), V((s * .2, .0, 3.56)), V((s * .42, 0, 3.49)), V((s * .555, 0, 3.37))]
        for a, b in zip(path, path[1:]):
            for dy in (-.045, .045): p.append(bar(a + V((0, dy, 0)), b + V((0, dy, 0)), .045, .022, "dark_steel", .006, over=.015))
        for q in path[1:]: p.append(drum(q, Y, .026, .135, "gun_steel", 12, .006))
        # shackles and tie rods that show above the shoulders
        p.append(ring((s * .10, -.01, 3.615), (0, 1, s * .2), .032, .011, "gun_steel", 14, 8))
        p.append(along((s * .055, 0, 3.64), (s * .25, -.02, 3.57), .013, "gun_steel", 8))
        p.append(cable([(s * .04, -.03, 3.66), (s * .16, -.09, 3.66), (s * .26, -.07, 3.55), (s * .24, -.05, 3.40)], .011))
        # shoulder bearing housings (fixed half; the arm's drum turns inside them, axis front to back)
        S = SHOULDER(s)
        for dy in (-.085, .085): p.append(drum(S + V((0, dy, 0)), Y, .083, .04, "dark_steel", 24, .008)); p.append(drum(S + V((0, dy * 1.25, 0)), Y, .032, .02, "brass", 6, .004))
        p.append(bar(S + V((-s * .06, .085, 0)), (s * .30, .085, 3.40), .05, .04))
        p.append(bar(S + V((-s * .06, -.085, 0)), (s * .30, -.085, 3.40), .05, .04))
    # spine, ribs, waist gearbox and hip bar: what shows through the tears
    p.append(bar((0, .05, 3.55), (.09, .04, 2.45), .075, .07, "dark_steel", .012))
    for k in range(5):
        z = 3.33 - .13 * k; w = .30 - .04 * k + (.02 if k > 3 else 0)
        p.append(hc.tube([(.0 + .012 * k + w * math.sin(a), .03 - .15 * math.cos(a), z - .03 * abs(math.sin(a))) for a in (-2.1 + 4.2 * i / 16 for i in range(17))], .016, "dark_steel", 6))
    p.append(hc.box((.26, .17, .19), (.07, .02, 2.55), mat="gun_steel", bevel=.025)); p.append(drum((.07, -.08, 2.55), Y, .062, .05, "dark_steel"))
    p.append(drum((.07, .03, 2.40), X, .032, .40, "dark_steel", 14))
    # ribbed hoses up the throat to the neck joint
    p.append(hose([(.02, .04, 3.42), (-.09, -.05, 3.57), (-.25, -.09, 3.55), NECK + V((.04, .01, .0))], .034, 22))
    for dy, dz in ((-.05, -.03), (.05, -.01)):
        p.append(hose([(.01, -.02 + dy, 3.34), (-.12, -.10 + dy, 3.40 + dz), (-.27, -.13 + dy * .5, 3.40 + dz), NECK + V((.0, dy * .4, -.03))], .018, 36))
    for k in range(4):
        x = -.24 + .05 * k
        p.append(hose([(x, -.02, 3.44), (x - .02, -.155, 3.28), (x + .05, -.14, 3.05), (x + .11, -.06, 2.88)], .022, 30))
    p.append(hc.box((.20, .06, .22), (-.14, -.07, 3.17), mat="dark_enamel", bevel=.02)); p.append(drum((-.13, -.11, 3.14), Y, .045, .04, "gun_steel")); p.append(ring((-.13, -.135, 3.14), Y, .046, .007, "brass"))
    p.append(bar((-.05, -.01, 3.52), NECK + V((.05, .02, .0)), .045, .045))
    p.append(hc.sphere(.052, NECK, mat="gun_steel", rings=8))
    return p


def torso_cables():
    p = []; r = random.Random(5)
    runs = [[(-.17, -.08, 2.55), (-.27, -.10, 2.05), (-.24, -.08, 1.72), (-.15, -.08, 1.90), (-.12, -.06, 2.45)],
            [(.02, -.11, 2.50), (-.02, -.12, 1.85), (.05, -.12, 1.62), (.10, -.10, 1.95), (.13, -.07, 2.5)],
            [(.22, -.06, 2.55), (.30, -.08, 1.95), (.33, -.07, 1.35), (.36, -.07, 1.62), (.30, -.04, 2.3)],
            [(.26, .08, 2.5), (.38, .09, 2.0), (.40, .07, 1.62), (.34, .08, 1.9), (.20, .10, 2.55)],
            [(-.30, .10, 2.9), (-.36, .14, 2.3), (-.30, .12, 1.95), (-.22, .12, 2.5)],
            [(.10, .15, 2.7), (.16, .17, 2.0), (.12, .14, 1.40), (.07, .12, 1.55)]]
    for i, pts in enumerate(runs):
        p.append(cable(pts, .0095 if i % 2 else .0125, per=5))
        for q in (pts[0], pts[-1]): p.append(drum(q, Z, .018, .05, "gun_steel", 8, .004))
    p.append(cable([(.20, -.07, 2.45), (.235, -.09, 1.9), (.245, -.09, 1.50)], .008))
    p.append(ring((.245, -.09, 1.455), Y, .03, .009, "dark_steel", 14, 6)); p.append(ring((.07, .12, 1.57), (1, 1, 0), .024, .008, "dark_steel", 12, 6))
    return p


# ================================================================ head
MASK_C = V((-.515, -.30, 3.375))
HEAD_ROT = (17, -23, -33)
HL = .70


def mask_w(v): return .183 * math.sin(math.pi * min(max(v, .002), .998) ** .86) ** .60 * (1 - .20 * v)


def mask_pt(u, v, off=0.0):
    w = mask_w(v); d = .140 * math.sin(math.pi * min(max(v, .01), .99)) ** .42 * max(0, 1 - abs(u) ** 2.3) ** .55
    d += .012 * math.exp(-(u / .16) ** 2) * math.exp(-((v - .55) / .2) ** 2)          # the faintest ridge where a nose would be
    return V((u * w, -d - off, (.5 - v) * HL))


def head_parts():
    """Built round the mask centre facing -Y, then posed."""
    p = []; nu, nv = 28, 34
    us = [-math.cos(math.pi * i / nu) for i in range(nu + 1)]; vs = [.004 + .992 * (1 - math.cos(math.pi * j / nv)) / 2 for j in range(nv + 1)]
    p.append(grid("mask", [[mask_pt(u, v) for u in us] for v in vs], "ivory_mask", None, 0))
    rim = [mask_pt(1, .004 + .992 * j / 26) for j in range(27)] + [mask_pt(-1, .996 - .992 * j / 26) for j in range(1, 26)]
    p.append(hc.tube(rim, .0085, "dark_enamel", 6, closed=True, name="rim"))
    # the one red mark: a short slot, proud of the porcelain
    mark = [mask_pt(-.20 + .045 * k / 8, .41 + .15 * k / 8, .0015) for k in range(9)]
    p.append(hc.tube(mark, .0085, "flare_red", 8, name="mark", radii=[.45, .85, 1, 1, 1, 1, 1, .85, .45]))
    # hairline cracks as fine inlaid lines
    r = random.Random(12)
    for u, v, du, dv, n in ((.93, .30, -.070, .012, 9), (.62, .34, -.02, .030, 6), (-.93, .66, .07, .016, 7), (.10, .97, .012, -.028, 7), (-.55, .20, .05, .022, 5)):
        pts = []; q = (u, v)
        for k in range(n):
            w = (max(-.97, min(.97, q[0] + du + r.uniform(-.025, .025))), q[1] + dv + r.uniform(-.012, .012))
            pts += [mask_pt(q[0] + (w[0] - q[0]) * i / 3, q[1] + (w[1] - q[1]) * i / 3, .0012) for i in range(3)]; q = w
        p.append(hc.tube(pts, .0014, "ink_black", 3, name="crack", radii=[1] * (len(pts) // 2) + [.75] * (len(pts) // 4) + [.4] * (len(pts) - len(pts) // 2 - len(pts) // 4)))
    # the machine behind the face
    back = []
    for j in range(17):
        v = .03 + .94 * j / 16; w = mask_w(v) * .95; d = .175 * math.sin(math.pi * v) ** .5
        back.append([V((w * math.cos(a) * (1.12 if math.cos(a) > 0 else 1), d * math.sin(a) + .004, (.5 - v) * HL)) for a in (math.pi * i / 16 for i in range(17))])
    p.append(grid("skull", back, "dark_enamel", None, 40))
    for k, v in enumerate((.30, .50, .70)):
        w = mask_w(v) * .95; d = .175 * math.sin(math.pi * v) ** .5
        p.append(hc.tube([(w * 1.03 * math.cos(a) * (1.12 if math.cos(a) > 0 else 1), d * 1.05 * math.sin(a) + .004, (.5 - v) * HL) for a in (math.pi * i / 16 for i in range(17))], .011, "dark_steel", 6))
    for s in (-1, 1):
        c = V((s * mask_w(.40) * (1.09 if s > 0 else .95), .05, .07))
        p.append(drum(c, X, .058, .045, "dark_steel", 20)); p.append(ring(c + V((s * .026, 0, 0)), X, .040, .008, "brass", 18, 6)); p.append(drum(c + V((s * .025, 0, 0)), X, .018, .02, "gun_steel", 6, .003))
        p.append(cable([c + V((s * .01, .03, -.02)), c + V((-s * .02, .12, -.08)), (s * .03, .14, -.18)], .009))
    p.append(hose([(0, .09, .05), (0, .17, -.02), (0, .16, -.14)], .028, 30))
    return p


def cap_parts():
    """Built at the origin (band bottom), front -Y."""
    p = []
    p.append(hc.lathe([(0, .0), (.172, .0), (.178, .052), (.182, .058), (.214, .128), (.222, .142), (.220, .154), (.204, .164), (.12, .176), (0, .180)], mat="cloth_oxblood", sides=36, smooth=40, name="crown"))
    for z, R, rr in ((.018, .178, .0065), (.043, .181, .0055), (.142, .222, .0045)):
        p.append(ring((0, 0, z), Z, R, rr, "gold_trim" if z < .1 else "cloth_oxblood", 24, 6))
    # patent visor, swept round the front and dipping
    R = [[V(((.172 + .085 * v) * math.sin(a), -(.172 + .085 * v * math.cos(a * .9)) * math.cos(a), .006 - .045 * v * math.cos(a * .7))) for a in (-1.12 + 2.24 * i / 20 for i in range(21))] for v in (0, .35, .7, 1)]
    p.append(grid("visor", R, "plastic_black", None, 60, .011)); p.append(hc.tube(R[-1], .0065, "dark_steel", 6))
    p.append(hc.tube([(.183 * math.sin(a), -.183 * math.cos(a), .030) for a in (-1.4 + 2.8 * i / 30 for i in range(31))], .009, "leather_black", 6, name="strap"))
    for a in (-1.38, 1.38): p.append(button((.19 * math.sin(a), -.19 * math.cos(a), .030), (math.sin(a), -math.cos(a), 0), .016))
    # badge: a ringed boss with a little crown of points
    q = V((0, -.203, .098)); n = V((0, -1, .38)).normalized()
    p.append(button(q, n, .034)); p.append(ring(q + n * .007, n, .036, .0055, "brass", 24, 6))
    o = hc.join("cap", p); hc.move(o, scale=(1, .93, 1)); return o


def head_node(up):
    face = hc.join("face", head_parts())
    cap = cap_parts(); hc.move(cap, (0, .0, .214), (10, -4, 0), 1.05)
    o = hc.join("h", [face, cap]); hc.move(o, MASK_C, HEAD_ROT, 1.12)
    R = hc._rot(HEAD_ROT); back = MASK_C + R @ V((0, .13, -.01))
    stem = [along(NECK, NECK.lerp(back, .95), .033, "dark_steel"), drum(NECK, X, .045, .15, "dark_steel"), drum(NECK, X, .022, .175, "brass", 6, .003), hose([NECK + V((0, .04, .02)), NECK.lerp(back, .5) + V((0, .09, .05)), back + V((0, .02, .05))], .018, ribs=36)]
    return node("head", [o] + stem, NECK, up)


# ================================================================ chain, turret, scanner
CHAIN = [V((0, 0, 4.30)), V((0, 0, 4.08)), V((0, 0, 3.86)), TORSO]


def link_parts(a, b, axis_top, axis_bot):
    """A forged link: a clevis on the pin above, a tongue that the next clevis straddles below."""
    p = []; A = V(axis_top); B = V(axis_bot); S = Z.cross(A).normalized()
    for s in (-1, 1):
        p.append(drum(a + A * s * .07, A, .078, .046, "gun_steel", 18, .007))
        p.append(bar(a + A * s * .07, a + A * s * .045 + V((0, 0, -.11)), .09 if abs(A.y) else .046, .09 if abs(A.x) else .046, "gun_steel", .008))
    p.append(drum(a, A, .030, .22, "gun_steel", 6, .004))
    mid = a.lerp(b, .5)
    p.append(hc.box((.18 if abs(A.x) else .11, .18 if abs(A.y) else .11, .08), mid + V((0, 0, .012)), mat="gun_steel", bevel=.018))
    p.append(bar(mid, b, .09, .09, "gun_steel", .02)); p.append(drum(b, B, .062, .09, "gun_steel", 18, .006))
    loop = [mid + A * (.135 * math.cos(t)) + Z * (.125 * math.sin(t)) + S * .012 * math.sin(t) for t in (2 * math.pi * i / 16 for i in range(16))]
    p.append(hc.tube(loop, .025, "gun_steel", 6, closed=True, name="shackle"))
    return p


def build_chain(turret):
    up = turret; out = []
    axes = [X, Y, X, Y]
    for i in range(3):
        o = node(f"mast{i}", link_parts(CHAIN[i], CHAIN[i + 1], axes[i], axes[i + 1]), CHAIN[i], up); up = o; out.append(o)
    return out


def build_turret(carriage):
    z = 4.40; p = [hc.cyl(.21, .05, (0, 0, z + .025), mat="dark_steel", sides=36, bevel=.01), hc.cyl(.17, .04, (0, 0, z - .012), mat="gun_steel", sides=36, bevel=.008)]
    p.append(hc.join("teeth", [hc.box((.022, .022, .03), (.222 * math.cos(a), .222 * math.sin(a), z + .028), (0, 0, math.degrees(a)), "gun_steel", 0, 1) for a in (2 * math.pi * i / 28 for i in range(28))]))
    p.append(bolts([(.13 * math.cos(a), .13 * math.sin(a), z - .032) for a in (i * math.pi / 4 for i in range(8))], .014, .012, (0, 0, -1)))
    for s in (-1, 1):
        p.append(bar((s * .12, 0, z - .02), (s * .095, 0, CHAIN[0].z), .05, .16, "dark_steel", .016)); p.append(drum((s * .098, 0, CHAIN[0].z), X, .085, .05))
    p.append(bar((0, -.12, z - .02), (0, -.215, z - .09), .05, .035))
    p.append(cable([(.12, .1, z - .02), (.17, .14, 4.12), (.11, .10, 3.90), (.05, .06, 3.72)], .014))
    p.append(cable([(-.14, .08, z - .02), (-.19, .12, 4.16), (-.12, .09, 3.92), (-.06, .05, 3.70)], .010))
    return node("turret", p, (0, 0, z), carriage)


def build_beam(turret):
    c = V((0, -.235, 4.29)); p = [hc.box((.13, .12, .10), c, mat="dark_enamel", bevel=.022), drum(c + V((0, -.07, 0)), Y, .045, .045, "gun_steel"), drum(c + V((0, -.095, 0)), Y, .030, .012, "lens_red", 18, .003), ring(c + V((0, -.097, 0)), Y, .034, .008, "dark_steel", 20, 6), drum(c, X, .02, .16, "brass", 6, .003)]
    o = node("beam", p, c, turret); hc.socket("socket_beam", c + V((0, -.105, 0)), to=o); return o


# ================================================================ arms
def arm_joints(s):
    return V((s * .60, 0, 3.345)), V((s * .66, -.0, 3.285)), V((s * .90, -.02, 2.31)), V((s * 1.035, -.04, 1.615)), V((s * 1.12, -.05, .965))


def fork(c, parts, r=.096, gap=.066):
    for s in (-1, 1):
        parts.append(drum(c + X * s * gap, X, r, .030, "gun_steel", 24, .008)); parts.append(drum(c + X * s * (gap + .019), X, r * .42, .016, "brass" if r > .07 else "dark_steel", 6, .003))
    parts.append(drum(c, X, .018, gap * 2 + .05, "dark_steel", 8, .003))


def hub(c, parts, r=.084, w=.094):
    parts.append(drum(c, X, r, w, "dark_steel", 24, .01))
    for s in (-1, 1): parts.append(ring(c + X * s * (w / 2 + .001), X, r * .7, .006, "gun_steel", 18, 6))


def lug(a, b, f):
    """Point a fraction along a segment."""
    return a.lerp(b, f)


def build_arm(s, pre, torso):
    S, U, E, W, T = arm_joints(s); front = V((0, -1, 0)); out = V((s, 0, 0))
    # shoulder: turns front-to-back axis (spread); carries the pitch fork
    p = [drum(S, Y, .068, .13, "dark_steel", 24, .01), bar(S, U + V((0, .0, .0)), .08, .09, "gun_steel", .018, over=.02)]
    fork(U, p, .10, .07)
    sh = node(pre + "shoulder", p, S, torso)
    # upper arm: twin flat bars, a ram in front, a cable down the outside, the torn end of a sleeve
    d = (E - U).normalized(); side = d.cross(front).normalized()
    if side.x < 0: side = -side
    p = []; hub(U, p, .09, .096)
    for k in (-1, 1): p.append(bar(U + side * k * .042, lug(U, E, .93) + side * k * .054, .050, .076, "gun_steel", .008, over=.01))
    for f in (.16, .52, .86): p.append(bar(lug(U, E, f) - side * .075, lug(U, E, f) + side * .075, .07, .05, "dark_steel", .008))
    p.append(bolts([lug(U, E, f) + side * k * .034 + front * .03 for f in (.16, .52, .86) for k in (-1, 1)], .012, .01, front))
    a, b = lug(U, E, .17) + front * .072, lug(U, E, .84) + front * .072
    p += [along(a, a.lerp(b, .58), .040, "dark_steel", 14), along(a.lerp(b, .52), b, .021, "chrome", 10)]
    for q in (a, b, a.lerp(b, .58)): p.append(drum(q, X, .030 if q != b else .022, .072, "gun_steel", 14, .006))
    for f in (.17, .84): p.append(bar(lug(U, E, f), lug(U, E, f) + front * .075, .03, .03))
    for k in (-1, 1): p.append(bar(lug(U, E, .90) + side * k * .045, E + X * k * .060, .024, .085, "gun_steel", .008))
    p.append(bar(lug(U, E, .2) + side * s * .074 + front * .034, lug(U, E, .88) + side * s * .084 + front * .034, .012, .012, "brass", .003))
    fork(E, p)
    p.append(cable([lug(U, E, .05) + out * .07, lug(U, E, .3) + out * .10, lug(U, E, .6) + out * .068, lug(U, E, .85) + out * .085], .011))
    p.append(cable([lug(U, E, .08) - out * .06 + V((0, .04, 0)), lug(U, E, .45) - out * .09 + V((0, .05, 0)), lug(U, E, .83) - out * .06 + V((0, .04, 0))], .008))
    p.append(flap("sleeve", [U + out * .03 + V((-s * .08, -.085, .02)), U + out * .085 + V((0, -.06, -.02)), U + out * .11 + V((0, .02, -.05)), U + out * .06 + V((-s * .04, .09, -.02))], .05, .56 if s > 0 else .46, 61 + s, (s, -.25, 0), cols=18))
    up = node(pre + "upper", p, U, sh)
    # forearm: two round tie bars with clamp collars
    d = (W - E).normalized(); side = d.cross(front).normalized()
    if side.x < 0: side = -side
    p = []; hub(E, p, .084, .096)
    p.append(drum(E + front * .070, Y, .046, .025, "brass", 20, .006)); p.append(drum(E + front * .086, Y, .018, .012, "dark_steel", 6, .002))
    for k in (-1, 1): p.append(along(E + side * k * .036, W + side * k * .048, .033, "gun_steel", 10))
    p.append(along(lug(E, W, .06) + V((0, .035, 0)), lug(E, W, .94) + V((0, .035, 0)),   .017, "chrome", 8))
    for f, h in ((.13, .075), (.60, .055), (.88, .09)):
        c = lug(E, W, f); p.append(bar(c - d * h / 2, c + d * h / 2, .140, .105, "dark_steel", .016)); p.append(bolts([c + front * .043 + side * k * .030 for k in (-1, 1)], .012, .01, front))
    for k in (-1, 1): p.append(bar(lug(E, W, .9) + side * k * .045, W + X * k * .055, .022, .07, "gun_steel", .007))
    fork(W, p, .084, .060)
    p.append(cable([lug(E, W, .1) + out * .075, lug(E, W, .36) + out * .092, lug(E, W, .6) + out * .066, lug(E, W, .87) + out * .07], .0095))
    fo = node(pre + "fore", p, E, up)
    # wrist: a short strut, rotator collars and the jaw block
    d = (T - W).normalized(); side = d.cross(front).normalized()
    if side.x < 0: side = -side
    p = []; hub(W, p, .074, .082)
    p.append(bar(lug(W, T, .02), lug(W, T, .97), .082, .095, "gun_steel", .012))
    for k in (-1, 1):
        a, b = lug(W, T, .13) + side * k * .062, lug(W, T, .72) + side * k * .062
        p += [along(a, a.lerp(b, .55), .025, "dark_steel", 10), along(a.lerp(b, .5), b, .013, "chrome", 8), drum(a, Y, .022, .05, "gun_steel", 10, .004), drum(b, Y, .02, .05, "gun_steel", 10, .004)]
    for f, rad in ((.24, .072), (.62, .064), (.74, .082)):
        c = lug(W, T, f); p.append(along(c - d * .024, c + d * .024, rad, "gun_steel" if f < .7 else "dark_steel", 16, bevel=.007))
    p.append(hc.box((.21, .14, .15), T + V((0, 0, -.02)), mat="gun_steel", bevel=.028))
    p.append(hc.box((.135, .165, .095), T + V((0, 0, -.015)), mat="dark_steel", bevel=.016))
    for k in (-1, 1):
        c = T + V((k * .055, 0, -.065)); p.append(drum(c, Y, .020, .15, "brass", 6, .003))
    for k in (-1, 1): p.append(bar(T + V((k * .045, 0, .09)), T + V((k * .112, 0, -.065)), .038, .12, "gun_steel", .012, over=.012))
    p.append(bar(T + V((0, -.082, .07)), T + V((0, -.082, -.10)), .045, .03, "gun_steel", .008))
    # the fixed middle finger with its pad, as in the reference
    p.append(bar(T + V((0, -.012, -.07)), T + V((s * .005, -.012, -.77)), .056, .048, "gun_steel", .012))
    p.append(hc.box((.085, .075, .11), T + V((s * .005, -.012, -.80)), mat="gun_steel", bevel=.025, taper=(.6, .9)))
    p.append(hc.box((.07, .062, .02), T + V((s * .005, -.012, -.862)), mat="rubber_black", bevel=.007))
    p.append(cable([lug(W, T, .06) + out * .062, lug(W, T, .4) + out * .098, lug(W, T, .82) + out * .09, T + out * .07 + V((0, -.02, -.02))], .0085))
    wr = node(pre + "wrist", p, W, fo)
    for k, name in ((1, "tong_a"), (-1, "tong_b")):
        c = T + V((k * .055, 0, -.065)); p = [drum(c, Y, .040, .082, "dark_steel", 18, .008)]
        path = [c, c + V((k * .175, 0, -.19)), c + V((k * .195, 0, -.56)), c + V((-k * .002, 0, -.83))]
        for a, b, w in zip(path, path[1:], (.082, .072, .080)):
            p.append(bar(a, b, w, .074, "gun_steel", .016, over=.022))
            p.append(bar(a.lerp(b, .15) + V((0, -.040, 0)), a.lerp(b, .85) + V((0, -.040, 0)), w * .34, .012, "dark_steel", .003))
        for q in path[1:-1]: p.append(drum(q, Y, .030, .078, "dark_steel", 12, .007)); p.append(drum(q + V((0, -.043, 0)), Y, .014, .012, "brass", 6, .002))
        tip = path[-1]
        p.append(hc.box((.055, .075, .085), tip + V((k * .012, 0, .012)), (0, k * 38, 0), "gun_steel", .016))
        p.append(hc.box((.016, .062, .07), tip + V((-k * .016, 0, .004)), mat="rubber_black", bevel=.005))
        node(pre + name, p, c, wr)
    return sh


# ================================================================ legs and boots
def loft(name, rings, mat, cap=True, smooth=50):
    bm = bmesh.new(); vs = [[bm.verts.new(p) for p in r] for r in rings]; n = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if cap: bm.faces.new(vs[0][::-1]); bm.faces.new(vs[-1])
    return hc.from_bmesh(bm, name, mat, smooth=smooth)


def boot():
    """Sole bottom at z = 0, ankle over the origin, toe toward -Y."""
    p = []; n = 18
    ell = lambda z, rx, ry, cy=0.0: [V((rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n), z + .003 * noise.noise(V((i * .7, z * 30, 0))))) for i in range(n)]
    # shaft with a real opening
    p.append(loft("shaft", [ell(.10, .074, .092, -.005), ell(.17, .070, .080), ell(.215, .076, .085), ell(.235, .070, .080), ell(.27, .078, .086), ell(.36, .086, .093), ell(.425, .096, .102), ell(.432, .083, .089), ell(.35, .072, .078)], "leather_black", cap=False))
    p.append(ring((0, 0, .427), Z, .093, .007, "leather_black", 30, 6)); o = p[-1]; o.data.transform(Matrix.Translation((0, 0, .427)) @ Matrix.Diagonal((1, 1.07, 1, 1)) @ Matrix.Translation((0, 0, -.427)))
    # foot: sections from heel to toe
    sec = lambda y, w, zb, zt: [V((w * math.copysign(abs(math.cos(a)) ** .7, math.cos(a)), y, zb + (zt - zb) * (math.copysign(abs(math.sin(a)) ** .7, math.sin(a)) * .5 + .5))) for a in (2 * math.pi * i / n for i in range(n))]
    p.append(loft("foot", [sec(.095, .035, .045, .12), sec(.082, .064, .032, .17), sec(.02, .074, .030, .20), sec(-.055, .072, .028, .185), sec(-.11, .074, .026, .135), sec(-.165, .082, .026, .118), sec(-.22, .072, .028, .104), sec(-.247, .042, .034, .082)], "leather_black"))
    sole = [(.07, .085), (.082, .02), (.066, -.07), (.092, -.17), (.078, -.235), (.035, -.262), (-.035, -.262), (-.078, -.235), (-.092, -.17), (-.066, -.07), (-.082, .02), (-.07, .085), (-.035, .108), (.035, .108)]
    o = hc.prism([(q.x * .9, -q.y) for q in hc.smooth_path([(x, y, 0) for x, y in sole + sole[:1]], 3)][:-1], .030, mat="rubber_black", bevel=.007, name="sole"); hc.move(o, (0, 0, .024), (90, 0, 0)); p.append(o)
    p.append(hc.box((.135, .085, .028), (0, .057, .008), mat="rubber_black", bevel=.008, name="heel"))
    p.append(hc.tube([(.078 * math.sin(a), -.166 - .006 * math.cos(a), .072 + .052 * math.cos(a)) for a in (-1.45 + 2.9 * i / 14 for i in range(15))], .004, "leather_black", 5, name="toecap"))
    # tongue, eyelets and crossed laces up the front
    path = [V((0, -.152, .128)), V((0, -.115, .148)), V((0, -.090, .178)), V((0, -.083, .235)), V((0, -.087, .29)), V((0, -.092, .345)), V((0, -.098, .40))]
    p.append(hc.sweep(path, [(-.020, -.008), (.020, -.008), (.020, .006), (-.020, .006)], "leather_black", up=(0, -1, .35), name="tongue"))
    for k, (a, b) in enumerate(zip(path, path[1:])):
        for s in (-1, 1):
            p.append(hc.tube([a + V((s * .030, -.004, 0)), a.lerp(b, .5) + V((0, -.014, 0)), b + V((-s * .030, -.004, 0))], .0045, "cable_black", 5, name="lace"))
            p.append(ring(a + V((s * .033, -.001, 0)), (s * .35, -1, 0), .0075, .0028, "gun_steel", 8, 4))
    for s in (-1, 1): p.append(cable([path[-1] + V((s * .02, -.008, 0)), path[-1] + V((s * .06, -.045, -.04)), path[-1] + V((s * .045, -.04, -.12))], .0042, "cable_black", 4, 5))
    o = hc.join("boot", p)
    for v in o.data.vertices:
        if v.co.y < -.10: v.co.y = -.10 + (v.co.y + .10) * 1.18; v.co.x *= 1.06
    return o


def build_leg(s, name, sole_z, torso):
    hip = HIP(s); ankle = V((s * .135 + .05, -.045 if s < 0 else -.085, sole_z + .12)); knee = hip.lerp(ankle, .47) + V((0, -.045, 0)); p = []
    p.append(drum(hip, X, .045, .085, "gun_steel", 16))
    p.append(bar(hip, knee, .036, .045, "dark_steel", .008)); p.append(drum(knee, X, .034, .072, "gun_steel", 16)); p.append(drum(knee, X, .014, .092, "brass", 6, .002))
    rot = (17 if s < 0 else 12, 0, s * 7 - 24); top = ankle + hc._rot(rot) @ V((0, .012, .36))
    p.append(bar(knee, top, .032, .040, "dark_steel", .007)); p.append(along(top, ankle, .019, "gun_steel", 10)); p.append(drum(top, X, .026, .056, "gun_steel", 12))
    p.append(along(knee.lerp(top, .2), knee.lerp(top, .2) + (top - knee).normalized() * .06, .030, "gun_steel", 12))
    p.append(cable([hip + V((s * .05, -.04, -.1)), hip.lerp(knee, .7) + V((s * .07, -.05, 0)), knee + V((s * .025, -.06, -.06)), knee.lerp(top, .6) + V((s * .048, -.02, 0)), top + V((s * .03, -.03, -.08))], .0085))
    # the limp remains of black trousers
    R = []; n = 18; rows = 12
    for j in range(rows + 1):
        v = j / rows; row = []
        for i in range(n):
            a = 2 * math.pi * i / n; long = .56 + .22 * noise.noise(V((i * .9, s * 3, 0))) + (.12 if i % 3 == 0 else 0)
            f = min(v * long, 1.08); c = hip.lerp(knee, f / .62) if f < .62 else knee.lerp(top, (f - .62) / .38)
            rad = (.095 - .04 * f) * (1 + .28 * math.sin(a * 4 + 5 * noise.noise(V((i * .3, v * 4, s))))) + .014 * math.sin(f * 37 + a * 2) * math.exp(-((f - .6) / .18) ** 2)
            row.append(c + V((rad * math.cos(a), rad * .8 * math.sin(a), 0)))
        R.append(row)
    p.append(grid("trouser", R, "cloth_dark", lambda i, j: j > rows * .62 and noise.noise(V((i * 1.3, j * .5, s * 5))) > .18, 55, .006, wrap=True))
    b = boot(); hc.move(b, (0, 0, -.12)); hc.move(b, ankle, rot); p.append(b)
    return node(name, p, hip, torso)


# ================================================================ carriage (world z; the rail surface is at H)
RAIL_X = .215


def carriage_body():
    p = []; z = H
    # neck that drops through the gap between the rails
    p.append(hc.box((.22, .66, .34), (0, 0, z - .02), mat="gun_steel", bevel=.03))
    p.append(hc.box((.25, .50, .05), (0, 0, z + .165), mat="dark_enamel", bevel=.012))
    for y in (-.30, .30):
        p.append(drum((0, y, z + .095), X, .030, .66, "gun_steel", 14))
        for s in (-1, 1):
            p.append(hc.box((.05, .17, .15), (s * .312, y, z + .10), mat="gun_steel", bevel=.022))
            p.append(drum((s * .342, y, z + .095), X, .045, .018, "gun_steel", 24, .005)); p.append(bolts([(s * .351, y, z + .095)], .018, .012, (s, 0, 0)))
    for s in (-1, 1):
        p.append(bar((s * .312, -.36, z + .185), (s * .312, .36, z + .185), .05, .05, "gun_steel", .012))
        p.append(bar((s * .11, 0, z + .17), (s * .31, 0, z + .185), .05, .08, "gun_steel", .012))
    # rail-end buffers and wipers
    for y in (-.43, .43):
        for s in (-1, 1): p.append(hc.box((.07, .045, .05), (s * RAIL_X, y, z + .035), mat="rubber_black", bevel=.012)); p.append(bar((s * RAIL_X, y * .93, z + .07), (s * .31, y * .80, z + .17), .03, .03))
    # the cast under-body
    p.append(hc.box((.52, .80, .25), (0, 0, z - .305), mat="gun_steel", bevel=.055, segments=3))
    p.append(hc.box((.56, .84, .045), (0, 0, z - .202), mat="dark_enamel", bevel=.012))
    p.append(hc.box((.44, .66, .06), (0, 0, z - .455), mat="gun_steel", bevel=.02))
    p.append(bolts([(s * .24, y, z - .1795) for s in (-1, 1) for y in (-.38, -.19, .19, .38)], .014, .012))
    for y in (-.405, .405):
        p.append(hc.box((.40, .03, .17), (0, y, z - .305), mat="dark_enamel", bevel=.008))
        for k in range(5): p.append(hc.box((.30, .014, .012), (0, y * 1.045, z - .355 + .025 * k), mat="gun_steel", bevel=.004, segments=1))
        p.append(drum((0, y * 1.05, z - .245), Y, .030, .03, "brass", 16, .005))
    for s in (-1, 1):
        for k in range(3): p.append(hc.box((.02, .025, .22), (s * .268, -.30 + .30 * k, z - .31), mat="gun_steel", bevel=.006))
    # junction box with hinged cover, glands and conduit (on the -X flank)
    p.append(hc.box((.085, .25, .33), (-.305, .07, z - .347), mat="dark_enamel", bevel=.018))
    p.append(hc.box((.022, .215, .30), (-.352, .07, z - .347), mat="aluminium_case", bevel=.007))
    p.append(bolts([(-.364, .07 + a * .085, z - .347 + b * .12) for a in (-1, 1) for b in (-1, 1)], .011, .009, (-1, 0, 0)))
    for k in (-1, 1): p.append(drum((-.362, -.03, z - .33 + k * .07), Z, .012, .05, "gun_steel", 8, .002))
    for y in (0, .14):
        p.append(drum((-.31, y, z - .475), Z, .025, .045, "brass", 6, .004))
        p.append(cable([(-.31, y, z - .47), (-.32, y + .03, z - .60), (-.21, y * .5 + .03, z - .60), (-.13, y * .4, z - .50)], .015))
    # drive motor with fins and a fan cowl (+X flank)
    c = V((.34, -.19, z - .29)); p.append(drum(c, Y, .115, .30, "dark_enamel", 28, .018))
    for k in range(9): p.append(ring(c + V((0, -.10 + .025 * k, 0)), Y, .117, .006, "gun_steel", 16, 4))
    p.append(drum(c + V((0, -.175, 0)), Y, .095, .06, "gun_steel", 28, .014)); p.append(hc.box((.06, .11, .05), c + V((.11, .02, .04)), mat="gun_steel", bevel=.012))
    p.append(hc.box((.10, .10, .14), c + V((-.07, .18, 0)), mat="gun_steel", bevel=.022))
    # cable drum with flanges, wound cable and a pawl
    c = V((.345, .21, z - .31))
    p.append(drum(c, X, .060, .17, "gun_steel", 20, .006))
    for s in (-1, 1): p.append(drum(c + V((s * .085, 0, 0)), X, .140, .018, "gun_steel", 32, .006)); p.append(drum(c + V((s * .1, 0, 0)), X, .030, .022, "brass", 6, .004))
    p.append(hc.tube([c + V((-.07 + .021 * i / 12, .076 * math.cos(i * math.pi / 6), .076 * math.sin(i * math.pi / 6))) for i in range(80)], .0105, "cable_black", 6, name="winding"))
    p.append(bar(c + V((-.10, -.0, .0)), (.20, .21, z - .22), .03, .06))
    p.append(cable([c + V((0, -.08, 0)), c + V((-.02, -.13, -.16)), (.20, .05, z - .56), (.10, .03, z - .50)], .013))
    # front face: cast bosses like the reference beam end
    for y in (-.22, .22):
        p.append(drum((-.265, y, z - .30), X, .055, .03, "gun_steel", 20, .006)); p.append(drum((-.285, y, z - .30), X, .022, .02, "gun_steel", 6, .003))
    # a stencilled inspection plate
    p.append(hc.box((.006, .12, .05), (-.366, .07, z - .32), mat="yellow_paint", bevel=.002, segments=1))
    for k in range(3): p.append(hc.box((.004, .016, .034), (-.370, .045 + .024 * k, z - .32), (25, 0, 0), "sign_dark", .001, 1))
    return p


def wheel(i, x, y):
    s = 1 if x > 0 else -1; c = V((x, y, H + .095)); p = [drum(c, X, .095, .066, "gun_steel", 32, .007), drum(c - X * s * .057, X, .117, .022, "dark_steel", 32, .006), drum(c + X * s * .037, X, .06, .012, "dark_steel", 24, .003)]
    p.append(bolts([c + V((s * .042, .038 * math.cos(a), .038 * math.sin(a))) for a in (k * math.pi / 3 for k in range(6))], .009, .008, (s, 0, 0)))
    return node(f"wheel_{i}", p, c)


# ================================================================ porter
def build_porter():
    carriage = node("carriage", carriage_body(), (0, 0, H))
    for i, (x, y) in enumerate(((RAIL_X, -.30), (-RAIL_X, -.30), (RAIL_X, .30), (-RAIL_X, .30))): hc.parent(wheel(i, x, y), carriage)
    turret = build_turret(carriage); build_beam(turret); chain = build_chain(turret)
    torso = node("torso", build_coat() + torso_frame() + torso_cables(), TORSO, chain[-1])
    head_node(torso)
    build_arm(1, "l_", torso); build_arm(-1, "r_", torso)
    build_leg(1, "leg_l", .73, torso); build_leg(-1, "leg_r", .865, torso)
    carriage.location.z -= H; bpy.context.view_layer.update()
    weather(torso)
    for o in hc.family(carriage):
        if o.type == "MESH" and o.name.startswith(("l_", "r_", "carriage", "turret", "mast", "wheel")): tarnish(o)
    return carriage


def tarnish(o, base=.30):
    """Old oil on worn steel: the same mask, lighter, on the metal of the limbs and carriage."""
    hc.finish(o)
    me = o.data; metal = [i for i, m in enumerate(me.materials) if m.name in ("gun_steel", "dark_steel", "chrome", "aluminium_case")]
    verts = {v for p in me.polygons if p.material_index in metal for v in p.vertices}; at = me.color_attributes["masks"]
    for i in verts:
        c = list(at.data[i].color); c[2] = max(0.0, min(1.0, c[2] * .6 + base + .34 * noise.noise(me.vertices[i].co * 9.0))); at.data[i].color = c


def weather(torso):
    """The tunic is years dirtier than the machine under it: raise the grime mask on the cloth only."""
    hc.finish(torso)
    me = torso.data; cloth = [i for i, m in enumerate(me.materials) if m.name == "cloth_oxblood"]
    verts = {v for p in me.polygons if p.material_index in cloth for v in p.vertices}; at = me.color_attributes["masks"]
    for i in verts:
        co = me.vertices[i].co; c = list(at.data[i].color)
        c[2] = min(1.0, c[2] * .5 + .34 + .30 * noise.noise(co * 4.5) + .22 * max(0, min(1, -.9 - co.z))); at.data[i].color = c


# ================================================================ rail
def i_rail(points, name="rail"):
    """One rail of the pair: an I section whose top face is the running surface at z = 0."""
    prof = [(-.045, 0), (.045, 0), (.045, -.028), (.012, -.036), (.012, -.105), (.05, -.113), (.05, -.135), (-.05, -.135), (-.05, -.113), (-.012, -.105), (-.012, -.036), (-.045, -.028)]
    return hc.sweep([V(p) + V((0, 0, 0)) for p in points], prof, "dark_steel", name=name, up=(0, 0, 1))


def twin(path, ties, hang=True):
    """path(t) -> (point, tangent) on the centre line, t in 0..1."""
    p = []; n = 25
    for s in (-1, 1):
        pts = []
        for i in range(n):
            c, t = path(i / (n - 1)); pts.append(c + t.cross(Z).normalized() * s * RAIL_X + V((0, 0, -.0675 + .0675)))
        p.append(i_rail(pts))
    # the beam that carries every yoke; the hangers hold the beam
    spine = [path(i / (n - 1))[0] + V((0, 0, .51)) for i in range(n)]
    p.append(hc.sweep(spine, [(-.055, -.05), (.055, -.05), (.055, .05), (-.055, .05)], "dark_steel", name="spine", up=(0, 0, 1)))
    for u in ties:
        c, t = path(u); side = t.cross(Z).normalized(); a = math.degrees(math.atan2(side.y, side.x))
        # a yoke that passes outside the wheels and hangs the pair from the deck above
        p.append(hc.box((.92, .09, .06), c + V((0, 0, .45)), (0, 0, a), "dark_steel", .012))
        for s in (-1, 1):
            p.append(bar(c + side * s * .42 + V((0, 0, .45)), c + side * s * .42 + V((0, 0, -.165)), .03, .07, "dark_steel", .008))
            p.append(hc.box((.20, .08, .032), c + side * s * .33 + V((0, 0, -.151)), (0, 0, a), "dark_steel", .008))
            p.append(bolts([c + side * s * k + V((0, 0, -.135)) for k in (.30, .38)], .013, .012))
            if hang:
                p.append(along(c + side * s * .25 + V((0, 0, .47)), c + side * s * .25 + V((0, 0, .72)), .018, "gun_steel", 8))
                p.append(hc.box((.14, .14, .025), c + side * s * .25 + V((0, 0, .72)), (0, 0, a), "dark_steel", .008))
    return p


def straight(t): return V((0, 1 - 2 * t, 0)), V((0, -1, 0))


def curve(t):
    a = t * math.pi / 2; return V((3 * (1 - math.cos(a)), -3 * math.sin(a), 0)), V((math.sin(a), -math.cos(a), 0))


def build_rail_straight(): return node("porter_rail_straight", twin(straight, (.25, .75), hang=False) + [cable([(.30, 1, -.03), (.31, .5, -.06), (.30, -.5, -.06), (.30, -1, -.03)], .014)], (0, 0, 0))


def build_rail_curve(): return node("porter_rail_curve", twin(curve, (.1, .37, .63, .9), hang=False), (0, 0, 0))


def build_switch():
    """Straight 2 m piece whose middle blade swings at its entry end toward a branch on +X."""
    p = []
    for y0, y1 in ((1.0, .80), (-.80, -1.0)):
        for s in (-1, 1): p.append(i_rail([(s * RAIL_X, y0, 0), (s * RAIL_X, y1, 0)]))
    for s in (-1, 1): p.append(i_rail([(RAIL_X * s + .36, -.83, 0), (RAIL_X * s + .42, -1.0, 0)]))
    for y in (.90, -.90):
        c = V((0, y, 0))
        p.append(hc.box((1.20 if y < 0 else .92, .09, .06), c + V((.14 if y < 0 else 0, 0, .45)), mat="dark_steel", bevel=.012))
        for x in ((-.42, .70) if y < 0 else (-.42, .42)):
            p.append(bar((x, y, .45), (x, y, -.165), .03, .07)); p.append(hc.box((.16, .08, .032), (x * .82 if abs(x) < .5 else .66, y, -.151), mat="dark_steel", bevel=.008))
    p.append(hc.box((1.0, .14, .05), (.12, -.62, .47), mat="dark_enamel", bevel=.012))
    for x in (-.30, .56): p.append(bar((x, -.62, .47), (x, -.90, .45), .06, .04))
    p.append(hc.box((.24, .34, .17), (-.36, .50, .50), mat="yellow_paint", bevel=.03)); p.append(bolts([(-.36 + a * .08, .50 + b * .13, .585) for a in (-1, 1) for b in (-1, 1)], .012, .012))
    p.append(bar((-.42, .50, .45), (-.42, .9, .45), .05, .04)); p.append(along((-.26, .46, .47), (.04, .20, .34), .022, "chrome"))
    p.append(cable([(-.36, .66, .52), (-.40, .84, .60), (-.30, .98, .50)], .014))
    root = node("rail_switch", p, (0, 0, 0))
    b = []
    for s in (-1, 1): b.append(i_rail([(s * RAIL_X, .79, 0), (s * RAIL_X, -.79, 0)]))
    piv = V((0, .80, .34))
    b.append(drum(piv, Z, .07, .06, "gun_steel"))
    for y in (.60, -.60):
        b.append(hc.box((.78, .06, .045), (0, y, .34), mat="dark_steel", bevel=.01))
        for s in (-1, 1): b.append(bar((s * .375, y, .34), (s * .375, y, -.145), .025, .06)); b.append(hc.box((.14, .06, .028), (s * .31, y, -.149), mat="dark_steel", bevel=.007))
    b.append(bar((0, .80, .34), (0, -.60, .34), .06, .045)); b.append(hc.box((.10, .10, .06), (.04, .20, .34), mat="gun_steel", bevel=.012))
    node("blade", b, piv, root)
    return root


# ================================================================ rig description
def eng(v): return [round(v.x, 4), round(v.z, 4), round(-v.y, 4)]


AX = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}                # engine axes
RIG = {  # name: (axis, range, next joint or None, note)
    "carriage": (None, None, "turret", "root; its origin is the running surface of the rail. The game moves and yaws it along the rail"),
    "turret": ("y", [-180, 180], "mast0", "yaw"),
    "mast0": ("x", [-45, 45], "mast1", "swing fore and aft"), "mast1": ("z", [-35, 35], "mast2", "swing side to side"), "mast2": ("x", [-45, 45], "torso", "swing fore and aft"),
    "torso": ("z", [-20, 20], None, "bank; may also yaw about y (+-30) on the eye"),
    "head": ("x", [-30, 40], None, "pitch, positive nods down; also yaw about y (+-55)"),
    "beam": ("x", [-20, 75], None, "scanner pitch, positive aims down; socket_beam is the lens"),
    "shoulder": ("z", None, "upper", "spread; positive moves the hand toward +x"),
    "upper": ("x", [-130, 45], "fore", "pitch; negative swings forward"),
    "fore": ("x", [-120, 20], "wrist", "elbow; negative swings forward"),
    "wrist": ("x", [-75, 75], "tong", "pitch; negative swings forward"),
    "tong_a": ("z", [-8, 45], None, "jaw on the +x side; positive opens"),
    "tong_b": ("z", [-45, 8], None, "jaw on the -x side; negative opens"),
    "leg": ("x", [-60, 45], None, "limp: swing with gravity and drag; also z +-20"),
    "wheel": ("x", [-360, 360], None, "spins; positive rolls toward the front (+z); radius 0.095"),
}


def write_rig(root):
    nodes = {}; objs = {o.name: o for o in hc.family(root)}; world = lambda n: objs[n].matrix_world.translation.copy()
    for name, o in objs.items():
        side = name[:2] if name[:2] in ("l_", "r_") else ""; key = name[len(side):] if side else name
        key = key.split("_")[0] if key.startswith(("wheel", "leg")) else key
        if o.type != "MESH":
            nodes[name] = {"parent": o.parent.name, "pivot": eng(world(name)), "offset": eng(world(name) - world(o.parent.name)), "socket": True, "forward": [0, 0, 1]}; continue
        axis, rng, nxt, note = RIG[key]
        if key == "shoulder": rng = [-25, 100] if side == "l_" else [-100, 25]
        e = {"parent": o.parent.name if o.parent else None, "pivot": eng(world(name)), "offset": eng(world(name) - world(o.parent.name)) if o.parent else eng(world(name)),
             "axis": AX.get(axis), "range_deg": rng, "note": note}
        if nxt == "tong":
            S, U, E, W, T = arm_joints(1 if side == "l_" else -1); e["next"] = None; e["length"] = round((T - W).length, 4)
            grip = V((0, 0, -.62)) + T - world(name); e["grip_point"] = eng(grip); e["grip_length"] = round(grip.length, 4); e["tip_point"] = eng(V((0, 0, -.93)) + T - world(name))
        elif nxt:
            child = side + nxt; e["next"] = child; e["length"] = round((world(child) - world(name)).length, 4)
        nodes[name] = e
    doc = {"model": "machines/porter", "units": "metres, degrees", "space": "engine: +x the Porter's left, +y up, +z front; pivots are in model space at rest (origin on the rail), offset is relative to the parent node",
           "rest": "every node has identity rotation; rest angles are baked into the geometry", "rotation": "right-hand rule about `axis` in the node's local frame",
           "rail_height_above_floor": H, "nodes": nodes,
           "ik": {"chain": ["shoulder", "upper", "fore", "wrist"], "method": "shoulder spreads the arm plane; upper, fore and wrist are a planar 3-link in y/z; `grip_point` (offset from the wrist pivot) is the point between the jaws"},
           "rail_pieces": {"porter_rail_straight": "2 m, centred on the origin, runs along z; running surface at y=0", "porter_rail_curve": "origin at the entry end heading +z, quarter circle radius 3 turning toward +x, ends at (3, 0, 3) heading +x",
                           "rail_switch": "2 m straight centred on the origin; node `blade` pivots about y at its entry end (z=-0.8): 0 = straight, +14 deg = branch toward +x"}}
    path = os.path.join(hc.ROOT, "docs", "rigs", "porter.json"); os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n") as f: json.dump(doc, f, indent=1)
    print("RIG", path, len(nodes), "nodes", flush=True)


# ================================================================ previews
def pose(root):
    """Reach forward and down to grab at chest height 2.5 m ahead. Angles are engine-space, as in the rig file."""
    o = {c.name: c for c in hc.family(root)}
    axis = {"x": V((1, 0, 0)), "y": V((0, 0, 1)), "z": V((0, -1, 0))}

    def turn(name, ax, deg):
        n = o[name]; n.rotation_mode = "QUATERNION"; n.rotation_quaternion = Matrix.Rotation(math.radians(deg), 4, axis[ax]).to_quaternion() @ n.rotation_quaternion
    turn("mast0", "x", -9); turn("mast2", "x", -9); turn("head", "x", -8); turn("beam", "x", 35)
    bpy.context.view_layer.update(); target = V((0, -2.5, 1.3 - H))
    for s, pre in ((1, "l_"), (-1, "r_")):
        turn(pre + "shoulder", "z", -s * 4)
        bpy.context.view_layer.update(); U = o[pre + "upper"].matrix_world.translation.copy()
        S, u, E, W, T = arm_joints(s); grip = T + V((0, 0, -.62))
        seg = [(E - u), (W - E), (grip - W)]; L = [V((v.y, v.z)).length for v in seg]
        rest = [math.atan2(v.y, v.z) for v in seg]                        # angle in the y/z plane
        goal = V((target.y - U.y, target.z - U.z))
        inherited = math.radians(-18)                                    # the chain already pitches the torso forward
        best = None
        for w_abs in range(-100, -19, 2):                                 # absolute pitch of the last link from straight down
            wa = math.radians(w_abs); end = V((math.sin(wa) * L[2], -math.cos(wa) * L[2])); t = goal - end; d = t.length
            if d > L[0] + L[1] - 1e-3 or d < abs(L[0] - L[1]): continue
            a = math.acos((L[0] ** 2 + d * d - L[1] ** 2) / (2 * L[0] * d)); base = math.atan2(t.x, -t.y)
            th1 = base + a; knee = V((math.sin(th1) * L[0], -math.cos(th1) * L[0])); r = t - knee; th2 = math.atan2(r.x, -r.y)
            cost = abs(math.degrees(th2 - wa) + 8)
            if best is None or cost < best[0]: best = (cost, th1, th2, wa)
        if best is None:
            th = math.atan2(goal.x, -goal.y); best = (0, th, th, th); print("reach short by", goal.length - sum(L), flush=True)
        # angle from straight down toward the front (-y) is negative here; an x rotation by r adds r to it
        absolute = best[1:]
        restdown = [math.atan2(v.y, -v.z) for v in seg]
        prev = inherited; angles = []
        for name, a, r0 in zip(("upper", "fore", "wrist"), absolute, restdown):
            need = a - r0 - prev; angles.append(math.degrees(need)); turn(pre + name, "x", math.degrees(need)); prev += need
        turn(pre + "tong_a", "z", 30); turn(pre + "tong_b", "z", -30)
        print(pre, "pose upper/fore/wrist", [round(a, 1) for a in angles], flush=True)
    bpy.context.view_layer.update()
    for s, pre in ((1, "l_"), (-1, "r_")):
        w = o[pre + "wrist"].matrix_world; S, u, E, W, T = arm_joints(s); g = w @ (T + V((0, 0, -.62)) - W); print(pre, "grip at", [round(g.x, 2), round(g.y, 2), round(g.z + H, 2)], flush=True)


def bend(root):
    """Sixty degrees at each pitch joint (and the chain kicked), to prove nothing opens up."""
    o = {c.name: c for c in hc.family(root)}
    for pre in ("l_", "r_"):
        for name, deg in (("upper", -30), ("fore", -60), ("wrist", 60), ("tong_a", 30), ("tong_b", -30)):
            o[pre + name].rotation_mode = "XYZ"; o[pre + name].rotation_euler[1 if name.startswith("tong") else 0] = math.radians(-deg if name.startswith("tong") else deg)
    for name, deg in (("leg_l", -45), ("leg_r", 30), ("head", -25)): o[name].rotation_euler.x = math.radians(deg)


def backdrop():
    """A lit haze behind the machine, so the silhouette reads as it does against the hall in the reference."""
    m = bpy.data.materials.new("pv_haze"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links
    em = N.new("ShaderNodeEmission"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = .5; nz.inputs["Detail"].default_value = 6; co = N.new("ShaderNodeTexCoord"); L.new(co.outputs["Object"], nz.inputs["Vector"])
    rp = N.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].position = .3; rp.color_ramp.elements[0].color = (.028, .03, .03, 1); rp.color_ramp.elements[1].position = .75; rp.color_ramp.elements[1].color = (.13, .135, .13, 1)
    L.new(nz.outputs[0], rp.inputs[0]); L.new(rp.outputs[0], em.inputs[0]); L.new(em.outputs[0], N["Material Output"].inputs[0])
    out = []
    for loc, power, color, size in (((-3.0, -5.5, -2.0), 130, (1, .9, .78), 3.0), ((3.5, -.5, -.6), 130, (.75, .84, 1), 1.5), ((0, 2.4, -.3), 150, (.8, .87, 1), 3.0)):
        l = bpy.data.lights.new("fill", "AREA"); l.energy = power; l.color = color; l.size = size; o = bpy.data.objects.new("fill", l); bpy.context.scene.collection.objects.link(o)
        o.location = (loc[0], loc[1], loc[2]); o.rotation_euler = (V((0, 0, -2.4)) - V(loc)).to_track_quat("-Z", "Y").to_euler(); out.append(o)
    for name, pts, mt in (("wall", [(-14, 3.2, -H - 1), (14, 3.2, -H - 1), (14, 3.2, 3), (-14, 3.2, 3)], m),):
        me = bpy.data.meshes.new(name); me.from_pydata(pts, [], [(0, 1, 2, 3)]); me.materials.append(mt); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); out.append(o)
    fm = bpy.data.materials.new("pv_deck"); fm.use_nodes = True; b = fm.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.03, .03, .032, 1); b.inputs["Roughness"].default_value = .35
    me = bpy.data.meshes.new("deck"); me.from_pydata([(-14, -12, -H), (14, -12, -H), (14, 3.2, -H), (-14, 3.2, -H)], [], [(0, 1, 2, 3)]); me.materials.append(fm); o = bpy.data.objects.new("deck", me); bpy.context.scene.collection.objects.link(o); out.append(o)
    return out


def shots_for(names):
    z = lambda v: v - H
    S = {"ref": ((.11, -7.0, z(1.65)), (.11, 0, z(2.62)), 42.6, (680, 1140)),
         "mask": ((-.95, -1.95, z(3.1)), (-.53, -.2, z(3.36)), 34, (800, 850)),
         "torso": ((-.1, -3.4, z(2.3)), (.02, 0, z(2.72)), 38, (800, 950)),
         "wrist": ((.55, -2.1, z(.95)), (1.12, -.05, z(.75)), 40, (700, 1000)),
         "carriage": ((-2.0, -1.8, z(3.6)), (0, 0, z(4.6)), 40, (1000, 700)),
         "boots": ((-.35, -1.9, z(1.3)), (.06, -.05, z(1.3)), 37, (750, 950)),
         "back": ((1.9, 4.2, z(2.4)), (0, 0, z(2.7)), 46, (800, 1100)),
         "side": ((-6.0, -.4, z(2.2)), (0, 0, z(2.6)), 45, (700, 1100)),
         "far": ((2.0, -14.5, z(1.65)), (0, 0, z(2.5)), 26, (600, 900)),
         "pose": ((-6.6, -3.6, z(1.9)), (0, -1.2, z(2.4)), 46, (1100, 950)),
         "joints": ((-2.7, -2.4, z(2.3)), (-.9, -1.0, z(2.2)), 46, (1100, 800)),
         "bend": ((-6.2, -2.2, z(1.9)), (0, -.4, z(2.1)), 44, (900, 950)),
         "elbow": ((-2.5, -1.7, z(2.2)), (-.9, -.45, z(2.0)), 40, (900, 900)),
         "posef": ((.2, -7.0, z(1.65)), (0, -1.0, z(2.5)), 44, (900, 1000))}
    return [(n, S[n]) for n in names]


def render(root, names, posed):
    extras = backdrop()
    # the rail runs across the view in the reference: carriage yawed on to it, the turret turned back to the camera
    o = {c.name: c for c in hc.family(root)}
    o["carriage"].rotation_euler.z = math.pi / 2; o["turret"].rotation_euler.z = -math.pi / 2
    if posed: pose(root)
    if "--bend" in hc.ARGS: bend(root)
    rails = []
    for k in (-1, 0, 1, 2):
        r = build_rail_straight(); r.name = f"pvrail{k}"; r.rotation_euler.z = math.pi / 2; r.location.x = 2.0 * k; rails.append(r)
    bpy.context.view_layer.update()
    for name, (eye, at, fov, size) in shots_for(names):
        hc.preview("porter_" + name, [root] + rails + [o for o in extras if name != "back" or o.name != "wall"], camera=[(eye, at, fov)], size=size, focus=(0, 0, 2.7 - H), radius=2.7, floor=False, samples=32)


def main():
    builders = {"porter": build_porter, "porter_rail_straight": build_rail_straight, "porter_rail_curve": build_rail_curve, "rail_switch": build_switch}
    want = [a for a in hc.ARGS if not a.startswith("--")] or list(builders)
    shots = next((a.split("=")[1].split(",") for a in hc.ARGS if a.startswith("--shots=")), None)
    for name in want:
        hc.reset(); random.seed(name); root = builders[name]()
        meshes = [o for o in hc.family(root) if o.type == "MESH"]
        if "--no-export" not in hc.ARGS:
            hc.export("machines/" + name, root)
            if name == "porter": write_rig(root)
        for o in meshes:
            print(f"  {o.name}: {hc.stats([o])}", flush=True) if "--tris" in hc.ARGS else None
        if "--preview" in hc.ARGS:
            if name == "porter":
                posed = "--pose" in hc.ARGS
                render(root, shots or (["pose", "posef", "joints"] if posed else ["ref", "mask", "torso", "wrist", "carriage", "boots"]), posed)
            else:
                hc.preview("machines_" + name, root, views=("three", "low"), floor=False)


if __name__ == "__main__": main()
