"""Gate 12 baggage carousel: the oval of reference 03, its slat, and the tunnel arch with the painted 12.

python tools/blend.py assets_src/blender/carousel.py [names...] [--preview] [--no-export]

Authoring space: metres, Z up, origin on the floor at the centre of the oval, long axis along X. The +X end holds the
tunnel mouth. Running the carousel builder also writes assets/data/carousel_path.json: the slat centre line in engine
axes (engine x = blender x, engine y = blender z, engine z = -blender y).
"""
import json, math, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import hc
from mathutils import Matrix, Vector, noise

ROOT = hc.ROOT
H = 2.0                 # half the straight run (the ends are centred on x = +-H)
R_OUT = 2.50            # outer radius of the steel lip (9 x 5 m overall)
R_LIP = 2.45            # centre line of the lip wall (thickness .10)
R_BELT = 1.85           # slat centre line: belt runs from r 1.30 to r 2.40
R_ISLAND = 1.30
Z_BELT_TOP = .61        # belt surface: 0.61 m above the floor (lip top 0.80 m)
Z_BELT_C = .59          # belt band centre (band .04 thick)
Z_ISLAND = .67
LIP_H = .80
MOUTH_HALF = .60        # tunnel mouth: a 1.2 m wide opening in the lip at +X
TUNNEL_X = H + R_LIP    # the mouth sits on the lip centre line at angle 0


def loop(r, n_arc=30, straight=2):
    """Closed CCW oval at radius r centred on (+-H, 0), starting at the bottom straight's left end. Returns (x, y)."""
    pts = []
    for i in range(straight): pts.append((-H + 2 * H * i / (straight - 1), -r))
    for i in range(1, n_arc + 1): a = -math.pi / 2 + math.pi * i / n_arc; pts.append((H + r * math.cos(a), r * math.sin(a)))
    for i in range(1, straight): pts.append((H - 2 * H * i / (straight - 1), r))
    for i in range(1, n_arc): a = math.pi / 2 + math.pi * i / n_arc; pts.append((-H + r * math.cos(a), r * math.sin(a)))
    out = []
    for p in pts:
        if not out or (Vector(p) - Vector(out[-1])).length > 1e-6: out.append(p)
    return out


def path_length(pts):
    return sum((Vector(b) - Vector(a)).length for a, b in zip(pts, pts[1:] + pts[:1]))


def resample(pts, step):
    """Evenly spaced points along a closed polyline, `step` apart."""
    seg = [(Vector(a), Vector(b)) for a, b in zip(pts, pts[1:] + pts[:1])]
    L = sum((b - a).length for a, b in seg); n = max(3, round(L / step)); out = []; k = 0; acc = 0.0
    for i in range(n):
        want = L * i / n
        while acc + (seg[k][1] - seg[k][0]).length < want: acc += (seg[k][1] - seg[k][0]).length; k += 1
        a, b = seg[k]; t = (want - acc) / max((b - a).length, 1e-9); q = a.lerp(b, t); out.append((q.x, q.y))
    return out


def belt_path_3d(z):
    return [(x, y, z) for x, y in loop(R_BELT, 60, 2)]


def write_path_json(pts_xy):
    """Slat centre line, 0.1 m apart, in engine axes. Closed loop: the last point is not repeated."""
    L = path_length(pts_xy)
    pts = resample(pts_xy, .1)
    data = {"points": [[round(x, 4), round(Z_BELT_TOP, 4), round(-y, 4)] for x, y in pts],
            "length": round(L, 3), "slat_pitch": round(L / 90, 4)}
    out = os.path.join(ROOT, "assets", "data", "carousel_path.json"); os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(data, open(out, "w"), separators=(",", ":"))
    print(f"CAROUSEL PATH {len(pts)} points, length {L:.3f} m, slat pitch {L / 90:.4f} m", flush=True)


def kick_panels():
    """Steel skirt proud of the lip outside, with seams and fasteners every 2 m."""
    pts = [(x, y, 0) for x, y in loop(R_OUT, 40, 2) if not (x > H + .001 and abs(y) < MOUTH_HALF)]
    panel = hc.sweep(pts, [(0, .04), (.026, .04), (.026, .45), (0, .45)], "dark_steel", closed=False, up=(0, 0, 1), smooth=0, name="kick")
    parts = [panel]
    xy = resample(loop(R_OUT, 40, 2), 2.0)
    bolts = []
    for i, (x, y) in enumerate(xy):
        if x > H + .4 and abs(y) < MOUTH_HALF + .1: continue
        j, k = xy[(i + 1) % len(xy)], xy[i - 1]; t = Vector((j[0] - k[0], j[1] - k[1], 0)).normalized(); n = Vector((t.y, -t.x, 0))   # outward for CCW
        if n.dot(Vector((x, y, 0))) < 0: n = -n
        ang = math.degrees(math.atan2(t.y, t.x))
        parts.append(hc.box((.005, .034, .40), (x + n.x * .028, y + n.y * .028, .245), (0, 0, ang), mat="dark_steel", bevel=.001, name="seam"))
        for z in (.12, .36):
            bolts.append(hc.cyl(.0042, .007, (x + n.x * .0285, y + n.y * .0285, z), (90, 0, math.degrees(math.atan2(n.y, n.x)) + 90), "gun_steel", 0, 6, name="bolt"))
    return parts + bolts


# ---------------------------------------------------------------- carousel parts
# Masks a part wants beyond what `finish` works out, by vertex position: (edge wear, grime, tint).
WANT = {}


def key(co): return (round(co[0], 4), round(co[1], 4), round(co[2], 4))


def mesh(name, mat, faces, smooth=30):
    """faces: [(corner points, (wear, grime, tint) per corner or None)], corners counter-clockwise from the visible side."""
    bm = bmesh.new(); seen = {}
    for pts, want in faces:
        vs = []
        for i, p in enumerate(pts):
            k = key(p)
            if k not in seen: seen[k] = bm.verts.new(p)
            vs.append(seen[k])
            if want: WANT[k] = want[i]
        if len(set(vs)) == len(vs) >= 3:
            try: bm.faces.new(vs)
            except ValueError: pass
    return hc.from_bmesh(bm, name, mat, smooth=smooth, recalc=False)


def stadium(r, n=18, step=.3):
    """Outline of the island oval at radius r, counter-clockwise, points along the straights too."""
    out = []; k = max(1, round(2 * H / step))
    for i in range(k + 1): out.append((-H + 2 * H * i / k, -r))
    for i in range(1, n): a = -math.pi / 2 + math.pi * i / n; out.append((H + r * math.cos(a), r * math.sin(a)))
    for i in range(k + 1): out.append((H - 2 * H * i / k, r))
    for i in range(1, n): a = math.pi / 2 + math.pi * i / n; out.append((-H + r * math.cos(a), r * math.sin(a)))
    return out


def plate(name, mat, pts, z0, z1, chamfer=.006, grime=.15, wear=.6):
    """A flat plate with a chamfered top edge from a convex-ish outline (counter-clockwise), worn on its edge."""
    n = len(pts); P = [Vector(p) for p in pts]; c = sum(P, Vector((0, 0))) / n
    inner = []
    for i, p in enumerate(P):
        a, b = (p - P[i - 1]).normalized(), (P[(i + 1) % n] - p).normalized()
        na, nb = Vector((-a.y, a.x)), Vector((-b.y, b.x)); m = na + nb; m /= max(m.length_squared / 2, .35)
        inner.append(p + m * chamfer)
    r = random.Random(f"{name}{round(c.x, 2)}{round(c.y, 2)}"); base = r.uniform(.6, 1.6) * grime; t = r.uniform(.82, 1.0)
    V = lambda p, z: (p.x, p.y, z)
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append(([V(P[i], z0), V(P[j], z0), V(P[j], z1 - chamfer), V(P[i], z1 - chamfer)], [(0, base + .3, t)] * 4))
        faces.append(([V(P[i], z1 - chamfer), V(P[j], z1 - chamfer), V(inner[j], z1), V(inner[i], z1)], [(wear, base, t)] * 2 + [(wear * .6, base, t)] * 2))
    # a second ring and a middle give the top vertices to carry blotches
    mid = [p.lerp(c, .45) for p in inner]
    for i in range(n):
        j = (i + 1) % n
        w = [(0, base * r.uniform(.3, 2.0), t) for _ in range(4)]
        faces.append(([V(inner[i], z1), V(inner[j], z1), V(mid[j], z1), V(mid[i], z1)], [(wear * .6, base, t)] * 2 + w[:2]))
        faces.append(([V(mid[i], z1), V(mid[j], z1), V(c, z1)], [w[0], w[1], (0, base * r.uniform(.3, 2.0), t)]))
    return mesh(name, mat, faces)


def centre_line():
    """The slat centre line with its outward normal, as a function of distance along the belt."""
    pts = resample(loop(R_BELT, 90, 2), .02); n = len(pts); L = path_length(pts)

    def at(s, v, z):
        f = (s % L) / L * n; i = int(f) % n; k = f - int(f)
        def one(i):
            a, b = Vector(pts[i - 1]), Vector(pts[(i + 1) % n]); t = (b - a).normalized(); return Vector(pts[i]), Vector((t.y, -t.x))
        (p, m), (q, o) = one(i), one((i + 1) % n); c = p.lerp(q, k) + m.lerp(o, k).normalized() * v
        return (c.x, c.y, z)
    return at, L


def slats():
    """Overlapping crescent plates: the trailing edge of each rides over the next, leaving a shadowed step and a seam."""
    at, L = centre_line(); n = 74; pitch = L / n; W = .552; NV = 10
    steel, lip, gap = [], [], []
    r = random.Random(12)
    vs = [-W + 2 * W * j / NV for j in range(NV + 1)]
    bow = lambda v: .11 * (1 - (v / W) ** 2)
    top = Z_BELT_TOP
    for i in range(n):
        s0 = i * pitch; tint = r.uniform(.6, 1.0); dirt = r.uniform(.0, .35); polish = r.uniform(.25, .75)
        #        offset along the belt, height, wear, grime
        rows = [(-.014, top - .0165, 0, .9), (.050, top - .0095, 0, .55 + dirt), (pitch * .55, top - .004, 0, dirt),
                (pitch - .020, top - .0012, .15 * polish, dirt), (pitch - .006, top, polish, .05), (pitch, top - .004, polish, .1),
                (pitch, top - .0135, 0, .9)]
        for (a, za, wa, ga), (b, zb, wb, gb) in zip(rows, rows[1:]):
            for j in range(NV):
                v0, v1 = vs[j], vs[j + 1]
                side = lambda v: .45 if abs(v) > .46 else 0
                quad = [at(s0 + a + bow(v0), v0, za), at(s0 + b + bow(v0), v0, zb), at(s0 + b + bow(v1), v1, zb), at(s0 + a + bow(v1), v1, za)]
                k = r.uniform(.35, 1.35)
                want = [(wa * k, ga + side(v0), tint), (wb * k, gb + side(v0), tint), (wb * k, gb + side(v1), tint), (wa * k, ga + side(v1), tint)]
                steel.append((quad, want))
        # a rubber wiper under the seam and two countersunk screws near the ends of the plate
        for j in range(NV):
            v0, v1 = vs[j], vs[j + 1]
            a0, a1 = s0 + pitch + bow(v0), s0 + pitch + bow(v1)
            gap.append(([at(a0 - .004, v0, top - .0125), at(a0 + .011, v0, top - .0125), at(a1 + .011, v1, top - .0125), at(a1 - .004, v1, top - .0125)], None))
        for v in (-.45, .45):
            p = at(s0 + pitch * .55 + bow(v), v, top - .0045)
            lip.append(hc.cyl(.011, .003, p, (0, 0, i * 37), "gun_steel", 0, 6, name="screw"))
    return [mesh("slats", "dark_enamel", steel, 40), mesh("wipers", "rubber_black", gap)] + lip


def steel_lip():
    """Brushed steel wall with a rolled lip, scuffed, with splice plates and bolts; open across the tunnel mouth."""
    pts = [p for p in resample(loop(R_LIP, 90, 2), .09) if not (p[0] > H and abs(p[1]) < MOUTH_HALF)]
    # start the open run at one side of the mouth so the sweep does not jump across it
    jump = max(range(len(pts)), key=lambda i: (Vector(pts[i]) - Vector(pts[i - 1])).length); pts = pts[jump:] + pts[:jump]
    pts = [(x, y, 0) for x, y in pts]
    bead = [(.012 + .046 * math.cos(math.radians(a)), LIP_H - .046 + .046 * math.sin(math.radians(a))) for a in range(-50, 221, 30)]
    prof = [(-.048, 0), (.050, 0), (.050, .50), (.040, .515), (.040, .70)] + bead + [(-.048, .735), (-.048, .63), (-.062, .615), (-.062, .59), (-.048, .575)]
    wall = hc.sweep(pts, prof, "brushed_steel", closed=False, up=(0, 0, 1), smooth=35, name="lip")
    for v in wall.data.vertices:
        p = v.co; a = noise.noise(Vector((p.x * 2.3, p.y * 2.3, p.z * 7))); b = noise.noise(Vector((p.x * 9, p.y * 9, p.z * 14 + 5)))
        low = max(0, .25 - p.z) * 2.4
        WANT[key(p)] = (0, min(1, max(0, .28 + .9 * a + .5 * b) + low), min(1, max(.55, .86 + .3 * b)))
    parts = [wall]
    outward = lambda x, y: Vector((x - max(-H, min(H, x)), y, 0)).normalized()
    ring = resample(loop(R_LIP, 90, 2), .42)
    for i, (x, y) in enumerate(ring):
        if x > H and abs(y) < MOUTH_HALF + .12: continue
        o = outward(x, y); c = Vector((x, y, 0)); ang = math.degrees(math.atan2(o.y, o.x)) + 90
        # bolt heads on top of the roll and on the face that looks into the belt
        parts.append(hc.cyl(.011, .007, c + o * .012 + Vector((0, 0, LIP_H + .001)), (0, 0, i * 29), "gun_steel", 0, 6, name="bolt"))
        parts.append(hc.cyl(.009, .008, c - o * .051 + Vector((0, 0, .665)), (90, 0, ang), "gun_steel", 0, 6, name="bolt"))
        if i % 4 == 0:
            parts.append(hc.box((.05, .014, .16), c - o * .051 + Vector((0, 0, .665)), (0, 0, ang), "gun_steel", .003, 1, name="splice"))
            parts.append(hc.box((.008, .006, .19), c + o * .0405 + Vector((0, 0, .607)), (0, 0, ang), "rubber_black", .001, 1, name="joint"))
    return parts


def belt_and_frame():
    frame = hc.sweep(belt_path_3d(.29), [(-.565, -.23), (.565, -.23), (.565, .23), (-.565, .23)], "dark_steel", closed=True, up=(0, 0, 1), smooth=0, name="frame")
    band = hc.sweep(belt_path_3d(.548), [(-.556, -.035), (.556, -.035), (.556, .035), (-.556, .035)], "rubber_black", closed=True, up=(0, 0, 1), smooth=0, name="belt")
    return [frame, band]


def arrow(x, y, direction):
    """A painted arrow that bends with the belt, worn through in places."""
    L = [(-.34, -.045), (.06, -.045), (.06, -.13), (.34, 0), (.06, .13), (.06, .045), (-.34, .045)]
    pts = [(x + px * direction, y + py * direction) for px, py in L]
    o = plate("arrow", "sign_paint", pts, .7195, .7235, .0012, .55, 0)
    return o


def island():
    parts = []
    # skirt: a steel kerb against the belt, a sloped plated wall and a rolled rim
    kerb = [(x, y, 0) for x, y in stadium(R_ISLAND, 24, .25)]
    prof = [(.012, .54), (.012, .632), (.004, .645), (-.07, .70), (-.09, .70), (-.09, .54)]
    skirt = hc.sweep(kerb, prof, "brushed_steel", closed=True, up=(0, 0, 1), smooth=35, name="skirt")
    for v in skirt.data.vertices:
        p = v.co; a = noise.noise(Vector((p.x * 3, p.y * 3, p.z * 20)))
        WANT[key(p)] = (0, min(1, max(0, .45 + .9 * a) + (.35 if p.z < .6 else 0)), .8)
    parts.append(skirt)
    parts.append(hc.sweep([(x, y, .702) for x, y in stadium(R_ISLAND - .085, 24, .25)], [(.014 * math.cos(a * math.pi / 4), .014 * math.sin(a * math.pi / 4)) for a in range(8)], "gun_steel", closed=True, up=(0, 0, 1), name="rim"))
    # the dark bed the plates sit on shows in the seams
    bed = [(x, y) for x, y in stadium(R_ISLAND - .08, 24, .5)]
    parts.append(plate("bed", "rubber_black", bed, .60, .706, .003, .2, 0))
    r1, r2, z0, z1 = .40, 1.185, .70, .719
    screws = []
    for sy in (-1, 1):
        for i in range(4):
            x0, x1 = -H + i + .006, -H + i + .994
            a, b = sorted((sy * r1, sy * r2))
            parts.append(plate("deck", "dark_enamel" if i % 2 else "dark_steel", [(x0, a), (x1, a), (x1, b), (x0, b)], z0, z1, .007, .3, .8))
            for x in (x0 + .06, (x0 + x1) / 2, x1 - .06):
                for y in (a + .05, b - .05): screws.append((x, y, z1))
    for sx in (-1, 1):
        for i in range(3):
            a0 = math.radians(-90 + 60 * i) + (0 if sx > 0 else math.pi); a1 = a0 + math.radians(60)
            g0, g1 = .006 / r2, .006 / r1
            arc = [(sx * H + r2 * math.cos(a0 + g0 + (a1 - a0 - 2 * g0) * k / 8), r2 * math.sin(a0 + g0 + (a1 - a0 - 2 * g0) * k / 8)) for k in range(9)]
            arc += [(sx * H + r1 * math.cos(a1 - g1 - (a1 - a0 - 2 * g1) * k / 4), r1 * math.sin(a1 - g1 - (a1 - a0 - 2 * g1) * k / 4)) for k in range(5)]
            parts.append(plate("fan", "dark_steel" if i % 2 else "dark_enamel", arc, z0, z1, .007, .3, .8))
            for k in (.12, .88):
                a = a0 + (a1 - a0) * k; screws.append((sx * H + (r2 - .05) * math.cos(a), (r2 - .05) * math.sin(a), z1))
    for i, p in enumerate(screws): parts.append(hc.cyl(.012, .005, (p[0], p[1], p[2] + .001), (0, 0, i * 41), "gun_steel", 0, 6, name="screw"))
    # the raised spine: a plated hump with cross ribs
    spine = [(x, y) for x, y in stadium(.38, 16, .4)]
    parts.append(plate("spine", "dark_steel", spine, .70, .765, .022, .3, .7))
    crown = [(x, y) for x, y in stadium(.27, 16, .4)]
    parts.append(plate("crown", "dark_enamel", crown, .765, .80, .014, .35, .9))
    n = 27
    for i in range(n):
        x = -H + 2 * H * i / (n - 1)
        parts.append(hc.box((.05, .50, .022), (x, 0, .806), mat="dark_steel", bevel=.007, segments=1, name="rib"))
    for sx in (-1, 1):
        for k in range(-3, 4):
            a = math.radians(22 * k) + (0 if sx > 0 else math.pi)
            parts.append(hc.box((.17, .035, .018), (sx * H + .155 * math.cos(a), .155 * math.sin(a), .805), (0, 0, math.degrees(a)), "dark_steel", .005, 1, name="spoke"))
        parts.append(hc.cyl(.075, .04, (sx * H, 0, .815), (0, 0, 0), "brushed_steel", .012, 24, name="boss"))
    # arrows the way the belt runs: +x on the near side, -x on the far side, one round each end
    parts += [arrow(-.95, -.80, 1), arrow(1.05, -.80, 1), arrow(.95, .80, -1), arrow(-1.05, .80, -1)]
    return parts


def carousel():
    WANT.clear()
    pts = loop(R_BELT, 60, 2)
    parts = steel_lip() + kick_panels() + belt_and_frame() + slats() + island()
    root = hc.join("carousel", parts, origin=(0, 0, 0))
    hc.finish(root, ao_dist=.35)
    at = root.data.color_attributes["masks"]; hit = 0
    for i, v in enumerate(root.data.vertices):
        c = list(at.data[i].color); w = WANT.get(key(v.co))
        # occlusion on open flats stays clean; `finish` greys whole plates from one buried corner
        if w:
            hit += 1; c[1] = min(1.0, max(c[1], w[0])); c[2] = min(1.0, max(c[2] * .6, w[1])); c[3] = w[2]
        at.data[i].color = c
    print("CAROUSEL masks painted", hit, "of", len(root.data.vertices), flush=True)
    write_path_json(pts)
    return root


def slat():
    """One overlapping rubber plate, 0.26 m along the path (X) and 1.0 m across the belt, with two cleats."""
    parts = [hc.box((.26, 1.0, .012), (0, 0, .006), mat="rubber_black", bevel=.003, segments=2, name="plate")]
    for x in (-.07, .07):
        parts.append(hc.box((.012, .96, .008), (x, 0, .016), mat="rubber_black", bevel=.002, name="cleat"))
    return hc.join("slat", parts)


# ---------------------------------------------------------------- tunnel arch
def archline(hw, spring, z0=0.0, n=20):
    """Left jamb foot, up, over the semicircle and down the right jamb: points (x, z)."""
    return [(-hw, z0), (-hw, spring)] + [(-hw * math.cos(math.pi * i / n), spring + hw * math.sin(math.pi * i / n)) for i in range(1, n)] + [(hw, spring), (hw, z0)]


def tunnel_arch():
    """The portal the belt runs into: a plated steel frame 2.4 m wide, a rolled hood, a tympanum with the stencilled
    12, a lit slot over it, and a rubber strip curtain in a 1.2 m opening. Faces -Y; origin on the floor mid-opening."""
    D = .25   # front face at y = -D
    OW, OT = .60, 1.62          # half width and top of the opening
    spring = 1.93
    parts = []
    # the plated face: an arch with the opening notched out of its foot
    outline = archline(1.15, spring)
    outline += [(OW, 0), (OW, OT), (-OW, OT), (-OW, 0)]
    parts.append(hc.prism(outline, .14, (0, -D + .09, 0), mat="brushed_steel", bevel=.012, segments=1, name="face"))
    # jambs and hood standing proud of it: a heavy rolled moulding
    hood = [(x, -D + .02, z) for x, z in archline(1.11, spring, .02, 28)]
    parts.append(hc.sweep(hood, [(-.09, -.07), (-.05, -.10), (.05, -.10), (.09, -.07), (.09, .05), (-.09, .05)], "brushed_steel", closed=False, up=(0, 1, 0), smooth=35, name="hood"))
    inner = [(x, -D + .01, z) for x, z in archline(.89, spring, .02, 28)]
    parts.append(hc.tube(inner, .030, "brushed_steel", 8, name="bead"))
    # rivets round the hood
    pts = [Vector((x, z)) for x, z in archline(1.11, spring, .12, 40)]
    total = sum((b - a).length for a, b in zip(pts, pts[1:])); n = int(total / .17); k = 0; acc = 0
    for i in range(n + 1):
        want = total * i / n
        while k < len(pts) - 2 and acc + (pts[k + 1] - pts[k]).length < want: acc += (pts[k + 1] - pts[k]).length; k += 1
        q = pts[k].lerp(pts[k + 1], min(1, (want - acc) / max((pts[k + 1] - pts[k]).length, 1e-6)))
        parts.append(hc.cyl(.017, .014, (q.x, -D - .082, q.y), (90, 0, 0), "gun_steel", 0, 6, name="rivet"))
    # tympanum: a dark recessed plate under the hood with the number
    tym = [(-.84, 1.79)] + [(x, z) for x, z in archline(.84, spring, 1.79, 24)][1:-1] + [(.84, 1.79)]
    parts.append(hc.prism(tym, .02, (0, -D + .012, 0), mat="dark_enamel", bevel=.006, segments=1, name="tympanum"))
    face = -D - .001
    number = hc.text("12", .66, (0, face - .003, 2.19), (90, 0, 0), mat="sign_paint", depth=.006, name="numeral")
    for z in (2.04, 2.34):          # stencil bridges cut the figures
        hc.cut(number, hc.box((.9, .06, .022), (0, face - .003, z), mat="sign_paint", bevel=0, name="cutter"))
    parts.append(number)
    for x in (-.55, .55):
        parts.append(hc.box((.012, .006, .66), (x, face - .001, 2.16), mat="rubber_black", bevel=.001, segments=1, name="seam"))
        for z in (1.90, 2.16, 2.42):
            parts.append(hc.cyl(.012, .010, (x + .035, face - .004, z), (90, 0, 0), "gun_steel", 0, 6, name="rivet"))
    # the lamp over the number, in a hooded trough
    parts.append(hc.box((.40, .07, .06), (0, -D - .02, 2.66), mat="dark_steel", bevel=.01, name="lamp_case"))
    parts.append(hc.box((.34, .02, .026), (0, -D - .058, 2.645), mat="lamp_warm", bevel=.006, name="lamp"))
    parts.append(hc.box((.44, .11, .014), (0, -D - .045, 2.698), mat="dark_steel", bevel=.004, name="lamp_hood"))
    # lintel over the opening and the curtain rail
    parts.append(hc.box((1.86, .06, .12), (0, -D - .005, 1.72), mat="dark_steel", bevel=.012, name="lintel"))
    for i in range(12): parts.append(hc.cyl(.014, .012, (-.83 + 1.66 * i / 11, -D - .04, 1.72), (90, 0, 0), "gun_steel", 0, 6, name="rivet"))
    parts.append(hc.box((1.30, .04, .05), (0, -D + .03, OT - .02), mat="gun_steel", bevel=.006, name="rail"))
    # opening reveals
    for sx in (-1, 1):
        parts.append(hc.box((.05, .07, OT), (sx * (OW + .025), -D - .005, OT / 2), mat="gun_steel", bevel=.012, name="reveal"))
        # pilaster plates, seams, rivets and a kick plate
        for z0, z1 in ((.30, .93), (.95, 1.64)):
            parts.append(hc.box((.24, .024, z1 - z0), (sx * .80, -D - .002, (z0 + z1) / 2), mat="brushed_steel", bevel=.008, segments=1, name="plate"))
            for dx in (-.085, .085):
                for z in (z0 + .06, (z0 + z1) / 2, z1 - .06):
                    parts.append(hc.cyl(.012, .010, (sx * .80 + dx, -D - .018, z), (90, 0, 0), "gun_steel", 0, 6, name="rivet"))
        parts.append(hc.box((.50, .05, .28), (sx * .90, -D - .025, .14), mat="dark_steel", bevel=.012, name="kick"))
        for dx in (-.19, 0, .19):
            parts.append(hc.cyl(.014, .012, (sx * .90 + dx, -D - .053, .22), (90, 0, 0), "gun_steel", 0, 6, name="rivet"))
    # an amber marker on the left jamb
    parts.append(hc.box((.10, .05, .16), (-.80, -D - .03, 1.48), mat="dark_steel", bevel=.012, name="marker_case"))
    parts.append(hc.sphere(.036, (-.80, -D - .062, 1.48), (1, .7, 1.2), "lamp_amber", 8, name="marker"))
    # the throat: dark sides, roof and back, so the opening goes somewhere
    for sx in (-1, 1): parts.append(hc.box((.05, .34, OT), (sx * (OW + .04), .08, OT / 2), mat="rubber_black", bevel=.004, segments=1, name="throat"))
    parts.append(hc.box((1.30, .34, .05), (0, .08, OT + .02), mat="rubber_black", bevel=.004, segments=1, name="throat"))
    parts.append(hc.box((1.30, .03, OT), (0, .235, OT / 2), mat="rubber_black", bevel=.004, segments=1, name="back"))
    for sx in (-1, 1): parts.append(hc.box((.12, .34, spring), (sx * 1.09, .08, spring / 2), mat="dark_enamel", bevel=.012, segments=1, name="side"))
    crown = [(x, .08, z) for x, z in archline(1.09, spring, spring, 24)][1:-1]
    parts.append(hc.sweep(crown, [(-.06, -.17), (.06, -.17), (.06, .17), (-.06, .17)], "dark_enamel", closed=False, up=(0, 1, 0), smooth=35, name="roof"))
    back = archline(1.09, spring, OT + .04, 24)
    parts.append(hc.prism(back, .03, (0, .235, 0), mat="dark_enamel", bevel=.004, segments=1, name="back_top"))
    # strip curtain: two staggered layers of hanging rubber
    r = random.Random(3)
    for layer, (y, off) in enumerate(((-D + .045, 0), (-D + .062, .06))):
        for i in range(10 - layer):
            x = -OW + .064 + off + i * .119
            z0 = .622 + r.uniform(0, .045)
            tilt = r.uniform(-1.3, 1.3)
            s = hc.box((.128, .008, OT - .03 - z0), (x, y + r.uniform(-.004, .004), (OT - .03 + z0) / 2), (0, tilt, r.choice((-1, 1)) * r.uniform(9, 20)), "curtain_rubber", .003, 1, name="strip")
            parts.append(s)
    # below the belt the opening is a dark skirt
    parts.append(hc.box((2 * OW, .04, .56), (0, -D + .10, .28), mat="rubber_black", bevel=.006, segments=1, name="skirt"))
    return hc.join("tunnel_arch", parts)


BUILDERS = {
    "gate12/carousel": lambda: (carousel(), {"camera": [
        ((-6.5, -9.0, 4.0), (0, 0, .4), 42),
        ((4.0, -2.0, 1.0), (3.6, 0, .4), 34),
        ((0, 0, 14), (0, 0, 0), 46),
        ((.6, -3.3, 1.75), (1.2, -1.3, .55), 58)]}),
    "gate12/slat": lambda: (slat(), {"camera": [((.4, -.9, .35), (0, 0, .01), 36), ((0, -.5, .5), (0, 0, 0), 30)]}),
    "gate12/tunnel_arch": lambda: (tunnel_arch(), {"camera": [((-3.0, -4.6, 1.7), (0, 0, 1.5), 42), ((0, -5.2, 1.6), (0, 0, 1.55), 40), ((1.3, -2.4, 1.5), (0, 0, 1.6), 52)]}),
}

if __name__ == "__main__":
    hc.main(BUILDERS)
