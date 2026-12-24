"""Furnishings of the Promenade and the Muster deck: tables set for service, chairs, planting, the projection booth,
the bar, the laundry, wayfinding, the lifeboat gallery, the muster desk and the things that hang.

python tools/blend.py assets_src/blender/furnishings.py [names...] [--preview] [--no-export]
Authoring space as in fittings.py: metres, Z up, front faces -Y, origin on the floor under the centre. Wall pieces
(lifeboat_door, notice_board, wall_panel_poster) have their back on the plane y = 0; notice_board and wall_panel_poster
are centred on the origin. chandelier_ring hangs: its origin is on the ceiling.
"""
import math, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, bpy
import hc
from mathutils import Matrix, Vector

P = "furniture/"
TAU = math.tau


def tube(pts, r, mat="chrome", sides=8, smooth=0, closed=False, radii=None, name="tube"):
    return hc.tube(pts, r, mat, sides=sides, smooth=smooth, closed=closed, radii=radii, name=name)


def box(size, loc, mat, bevel=.006, rot=(0, 0, 0), seg=2, name="box"):
    return hc.box(size, loc, rot, mat, bevel, seg, name)


def cyl(r, h, loc, mat, rot=(0, 0, 0), sides=24, r2=None, bevel=.004, name="cyl"):
    return hc.cyl(r, h, loc, rot, mat, bevel, sides, r2, name)


def lathe(profile, loc=(0, 0, 0), mat="porcelain", sides=28, rot=(0, 0, 0), smooth=40):
    return hc.lathe(profile, loc, rot, mat, sides, smooth=smooth)


def done(name, parts):
    return hc.join(P + name, parts)


def mesh(verts, faces, mat, smooth=40, name="mesh"):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    return hc.from_bmesh(bm, name, mat, smooth=smooth)


def grid(nu, nv, f, mat, smooth=60, name="sheet", wrap=False):
    """A surface f(u, v) with u, v in 0..1."""
    cols = nu if wrap else nu + 1
    verts = [f(i / nu, j / nv) for j in range(nv + 1) for i in range(cols)]
    faces = []
    for j in range(nv):
        for i in range(nu):
            k = (i + 1) % cols
            faces.append((j * cols + i, j * cols + k, (j + 1) * cols + k, (j + 1) * cols + i))
    return mesh(verts, faces, mat, smooth, name)


# ---------------------------------------------------------------- table service
def plate(x, y, z, r=.13):
    return [lathe([(0, .004), (r * .6, .004), (r * .72, .012), (r, .018), (r, .022), (r * .7, .017), (r * .58, .009), (0, .009)], (x, y, z), "porcelain", 28),
            lathe([(r * .9, .0215), (r * .94, .0232), (r * .97, .0225)], (x, y, z), "brass", 28)]


def glass(x, y, z, tipped=False):
    prof = [(0, .002), (.034, .002), (.034, .006), (.005, .010), (.005, .075), (.022, .09), (.036, .12), (.034, .16), (.032, .16), (.033, .12), (.02, .095), (0, .092)]
    o = lathe(prof, (0, 0, 0), "glass_clear", 20)
    if tipped:
        hc.move(o, (0, 0, -.08))
        hc.move(o, (x, y, z + .036), (90, 0, 55))
    else:
        hc.move(o, (x, y, z))
    return [o]


def cutlery(x, y, z, yaw=0):
    """A fork or knife, lying along Y."""
    p = [box((.008, .11, .004), (0, -.045, .002), "chrome", .0015), box((.016, .075, .003), (0, .045, .002), "chrome", .0012)]
    for o in p:
        hc.move(o, rot=(0, 0, yaw))
        hc.move(o, (x, y, z))
    return p


def napkin(x, y, z, yaw=0):
    p = [box((.075, .15, .007), (0, 0, .0035), "cloth_white", .0033), box((.062, .14, .006), (.004, .002, .0095), "cloth_white", .0028, (0, 0, 3)),
         lathe([(.017, -.012), (.02, -.008), (.02, .008), (.017, .012)], (0, -.015, .009), "brass", 18, (90, 0, 0))]
    for o in p:
        hc.move(o, rot=(0, 0, yaw))
        hc.move(o, (x, y, z))
    return p


def table_lamp(x, y, z):
    return [lathe([(0, 0), (.055, 0), (.058, .01), (.02, .022), (.01, .04), (.009, .17), (.016, .175), (0, .176)], (x, y, z), "brass", 24),
            lathe([(.085, .165), (.082, .175), (.05, .245), (.03, .262), (0, .266)], (x, y, z), "window_glow", 28),
            lathe([(.087, .162), (.088, .17), (.083, .172)], (x, y, z), "brass", 28),
            hc.sphere(.01, (x, y, z + .272), mat="brass", rings=6)]


def cloth(a, b, top=.742, hem=.14, folds=11, mat="cloth_white", seed=0):
    """An oval cloth with its top at `top`, hanging in folds to `hem` above the floor."""
    rnd = random.Random(seed)
    phase = rnd.random() * TAU
    n = 96
    rows = [(0.0, 0, 0), (.6, 0, .001), (.93, 0, 0), (.985, 0, -.004), (1.0, 0, -.018), (1.0, .25, -.09), (1.0, .6, -.25), (1.0, .85, -.45), (1.0, 1.0, hem - top)]

    def f(u, v):
        k = v * (len(rows) - 1)
        i = min(int(k), len(rows) - 2)
        t = k - i
        s, amp, dz = (rows[i][j] + (rows[i + 1][j] - rows[i][j]) * t for j in range(3))
        th = u * TAU
        w = amp * (.028 * math.sin(folds * th + phase) + .008 * math.sin((folds * 2 + 3) * th))
        return (math.cos(th) * (a * s + w - amp * .03), math.sin(th) * (b * s + w - amp * .03), top + dz)

    return [grid(n, 16, f, mat, 70, "cloth", wrap=True)]


def pedestal_leg(top=.72):
    return [lathe([(0, 0), (.30, 0), (.31, .012), (.12, .045), (.045, .08), (.038, top - .06), (.09, top - .01), (0, top)], (0, 0, 0), "chrome", 32)]


def setting(side, z, a, lay=True):
    """A place at the east (side 1) or west (-1) of a table: plate, cutlery, glass and napkin."""
    x = side * a
    p = plate(x, 0, z) + cutlery(x, -.165, z, 90) + cutlery(x, .165, z, 90) + glass(x - side * .11, side * .2, z)
    return p + napkin(x, 0, z + .01, 90 * (side - 1))


def dining_table_round():
    z = .744
    parts = pedestal_leg() + cloth(.50, .50)
    parts += setting(-1, z, .31) + setting(1, z, .31)
    parts += table_lamp(0, -.27, z)
    return done("dining_table_round", parts)


def dining_table_seven():
    """The arguing table: oval, 1.6 by 1.0. The pickups of the level lie at (.45,-.3) and (-.3,-.2) (-.05,-.25)."""
    z = .744
    parts = [lathe([(0, 0), (.26, 0), (.27, .012), (.09, .045), (.038, .09), (.034, .66), (.08, .71), (0, .72)], (x, 0, 0), "chrome", 28) for x in (-.4, .4)]
    parts += cloth(.80, .50, folds=17, seed=7)
    parts += plate(-.45, -.1, z, .12) + cutlery(-.6, -.1, z) + cutlery(-.3, -.04, z) + glass(-.58, .1, z) + napkin(-.45, -.1, z + .01, 8)
    # the disturbed place: the plate pushed askew, the glass over, the fork dropped, the napkin thrown down
    parts += plate(.5, .15, z, .12) + glass(.27, .3, z, tipped=True) + cutlery(.66, -.02, z, 63) + cutlery(.3, .08, z, -38)
    crumple = grid(8, 8, lambda u, v: (.6 + (u - .5) * .15 + .012 * math.sin(v * 9), .02 + (v - .5) * .13,
                                       z + .008 + .022 * math.sin(u * 3.1) * math.sin(v * 3.1) + .007 * math.sin(u * 11 + v * 7)), "cloth_white", name="napkin")
    parts.append(crumple)
    parts += table_lamp(0, .06, z)
    # the child's corner: a drawing and four crayons
    parts.append(box((.24, .17, .002), (.02, .33, z + .002), "paper", .0005, (0, 0, 8)))
    for (pts, m) in (([(-.06, .30), (-.02, .37), (.02, .30), (-.06, .30)], "sign_red"), ([(.05, .29), (.05, .34), (.08, .36), (.11, .34), (.11, .29), (.05, .29)], "blue_paint"),
                     ([(-.07, .28), (.12, .28)], "ink_black")):
        parts.append(tube([(x, y, z + .0038) for x, y in pts], .0014, m, 4))
    for i, m in enumerate(("red_paint", "blue_paint", "orange_paint", "mint_paint")):
        o = cyl(.006, .09, (0, 0, 0), m, (0, 90, 0), 8, bevel=.001)
        hc.move(o, (0, 0, 0), (0, 0, 70 + i * 21))
        hc.move(o, (.17 + i * .022, .33 - i * .02, z + .006))
        parts.append(o)
    return done("dining_table_seven", parts)


def chair_parts():
    """Faces -Y. Seat at .47, back to .92."""
    parts = []
    for sx in (-1, 1):
        x = sx * .2
        parts.append(tube([(x * 1.12, -.23, .012), (x, -.19, .40), (x, -.14, .415), (x, .15, .415), (x, .21, .40), (x * 1.12, .26, .012)], .014, "chrome", 10))
        parts.append(tube([(x, .16, .415), (x, .215, .50), (x * .95, .235, .70), (x * .9, .245, .78)], .013, "chrome", 10, 6))
        for y in (-.23, .26):
            parts.append(cyl(.019, .016, (x * 1.12, y, .008), "rubber_black", sides=12))
    for y in (-.14, .15):
        parts.append(tube([(-.2, y, .415), (.2, y, .415)], .011, "chrome", 8))
    parts.append(box((.46, .45, .035), (0, -.005, .432), "wood_walnut", .012, seg=3))
    parts.append(box((.45, .44, .07), (0, -.01, .478), "upholstery_orange", .03, seg=4))
    loop = [(-.215, -.215), (.215, -.215), (.215, .2), (-.215, .2)]
    parts.append(tube([(x, y - .005, .508) for x, y in loop], .006, "upholstery_oxblood", 6, closed=True))

    def back(u, v):
        th = u * TAU
        c, s = math.cos(th), math.sin(th)
        h = math.copysign(abs(c) ** .45, c) * .23
        hh = math.sin(v * math.pi)
        t = .032 * math.copysign(abs(s) ** .6, s) * (hh ** .35 if hh > 0 else 0)
        z = .60 + .32 * v
        w = 1 - .10 * max(v - .7, 0) / .3 - .06 * max(.2 - v, 0) / .2
        return (h * w, .235 - .045 * (h / .23) ** 2 + t + (v - .5) * .03, z)

    parts.append(grid(36, 14, back, "upholstery_orange", 60, "back", wrap=True))
    for x in (-.09, 0, .09):
        parts.append(hc.sphere(.011, (x, .2 - .045 * (x / .23) ** 2 - .001, .78), (1, .5, 1), mat="upholstery_oxblood", rings=6))
    return parts


def dining_chair():
    return done("dining_chair", chair_parts())


def chair_fallen():
    o = hc.join(P + "chair_fallen", chair_parts())
    hc.move(o, rot=(-90, 0, 0))
    hc.move(o, rot=(0, 0, 14))
    xs = [v.co for v in o.data.vertices]
    hc.move(o, (-(min(v.x for v in xs) + max(v.x for v in xs)) / 2, -(min(v.y for v in xs) + max(v.y for v in xs)) / 2, -min(v.z for v in xs)))
    return o


# ---------------------------------------------------------------- planting
def leaf(verts, faces, at, along, up, length, width):
    """A pointed leaf of four triangles, folded on its midrib."""
    a = along.normalized()
    s = a.cross(up).normalized() if abs(a.dot(up)) < .99 else a.orthogonal().normalized()
    n = s.cross(a).normalized()
    k = len(verts)
    verts += [at, at + a * length * .45 + s * width * .5 + n * width * .18, at + a * length, at + a * length * .45 - s * width * .5 + n * width * .18,
              at + a * length * .48]
    faces += [(k, k + 1, k + 4), (k + 4, k + 1, k + 2), (k, k + 4, k + 3), (k + 4, k + 2, k + 3)]


def rand_dir(r):
    while True:
        v = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)))
        if .05 < v.length < 1:
            return v.normalized()


def planter_tree():
    r = random.Random(11)
    parts = [lathe([(0, 0), (.70, 0), (.71, .06), (.76, .08), (.78, .50), (.80, .52), (.80, .56), (.71, .565), (.69, .50), (0, .50)], mat="wood_walnut", sides=48),
             lathe([(.778, .10), (.795, .11), (.795, .14), (.782, .15)], mat="brass", sides=48),
             lathe([(.782, .45), (.805, .46), (.805, .49), (.784, .50)], mat="brass", sides=48),
             grid(32, 6, lambda u, v: (math.cos(u * TAU) * .70 * (1 - v), math.sin(u * TAU) * .70 * (1 - v), .51 + .05 * v + .012 * math.sin(u * TAU * 7) * v * (1 - v) * 4),
                  "soil", wrap=True)]
    for i in range(26):
        a, d = r.random() * TAU, r.uniform(.12, .62)
        parts.append(hc.sphere(r.uniform(.018, .04), (math.cos(a) * d, math.sin(a) * d, .545), (1, 1, .6), mat="soil", rings=4))
    trunk = [(0, 0, .48), (.03, .01, 1.05), (-.04, .03, 1.65), (.02, -.02, 2.25), (.05, .02, 2.85), (0, .04, 3.45), (.03, 0, 3.95)]
    parts.append(tube(trunk, .11, "bark", 12, 4, radii=[1.25, 1.0, .88, .76, .64, .5, .36, .2]))
    for i in range(6):
        a = i * TAU / 6 + .4
        parts.append(tube([(0, 0, .66), (math.cos(a) * .14, math.sin(a) * .14, .545), (math.cos(a) * .34, math.sin(a) * .34, .50)], .04, "bark", 6, 3, radii=[1.2, .9, .4]))
    verts, faces, tips = [], [], []
    for i in range(13):
        h = 1.9 + i * .165
        t = trunk[min(int((h - .48) / .6), 5)]
        a = i * 2.4 + r.uniform(-.2, .2)
        reach = (1.15 - abs(h - 2.8) * .38) * r.uniform(.85, 1.1)
        start = Vector((t[0], t[1], h))
        out = Vector((math.cos(a), math.sin(a), 0))
        mid = start + out * reach * .55 + Vector((0, 0, .28))
        end = start + out * reach + Vector((0, 0, .50 + r.uniform(-.15, .2)))
        parts.append(tube([start, mid, end], .035 - i * .0014, "bark", 7, 4, radii=[1.3, 1.0, .75, .55, .32]))
        tips += [end, mid.lerp(end, .45)]
        for side in (-1, 1):
            e = mid + out * reach * .28 + Vector((-out.y, out.x, 0)) * side * r.uniform(.25, .42) + Vector((0, 0, r.uniform(.05, .3)))
            parts.append(tube([mid, mid.lerp(e, .55) + Vector((0, 0, .07)), e], .013, "bark", 5, 3, radii=[1.3, .9, .4]))
            tips.append(e)
    tips += [Vector((.03, 0, 4.05)), Vector((.2, .2, 3.95)), Vector((-.22, -.1, 3.9))]
    per = 1900 // len(tips)
    for t in tips:
        for _ in range(per):
            at = t + rand_dir(r) * (r.random() ** .5) * .36
            along = (at - t).normalized() * .6 + rand_dir(r) * .8 + Vector((0, 0, -.35))
            leaf(verts, faces, at, along, rand_dir(r) * .5 + Vector((0, 0, 1)), r.uniform(.14, .21), r.uniform(.075, .115))
    # leaves fallen on the soil and the floor round the planter
    for _ in range(46):
        a, d = r.random() * TAU, r.uniform(.15, 1.05)
        z = .575 if d < .66 else .006
        if .66 <= d < .84:
            continue
        leaf(verts, faces, Vector((math.cos(a) * d, math.sin(a) * d, z)), Vector((math.cos(a * 7), math.sin(a * 7), 0)), Vector((0, 0, 1)), .12, .07)
    parts.append(mesh(verts, faces, "leaf", 0, "leaves"))
    return done("planter_tree", parts)


def planter_low():
    r = random.Random(5)
    parts = [lathe([(0, 0), (.30, 0), (.33, .02), (.40, .33), (.42, .34), (.42, .38), (.36, .385), (.34, .33), (0, .33)], mat="wood_walnut", sides=36),
             lathe([(.343, .06), (.357, .07), (.357, .09), (.347, .10)], mat="brass", sides=36),
             lathe([(.345, .335), (.2, .35), (0, .36)], mat="soil", sides=36)]
    verts, faces = [], []
    for i in range(17):
        a = i * 2.4 + r.uniform(-.2, .2)
        out = Vector((math.cos(a), math.sin(a), 0))
        lift = r.uniform(.3, .62)
        far = r.uniform(.32, .58) * (1.1 - lift * .6)
        pts = [Vector((0, 0, .34)) + out * .03, Vector((0, 0, .34 + lift * .75)) + out * far * .4, Vector((0, 0, .34 + lift)) + out * far,
               Vector((0, 0, .34 + lift * .72)) + out * (far + .2)]
        path = hc.smooth_path(pts, 6)
        parts.append(tube(path, .006, "bark", 4, radii=[1.4, 1.0, .7, .4]))
        side = Vector((-out.y, out.x, 0))
        for k in range(3, len(path) - 1):
            p, d = path[k], (path[k + 1] - path[k]).normalized()
            size = .12 * math.sin(math.pi * min((k - 1) / len(path), .92)) + .03
            for s in (-1, 1):
                leaf(verts, faces, p, side * s + d * .6 + Vector((0, 0, -.15)), Vector((0, 0, 1)), size, size * .33)
    parts.append(mesh(verts, faces, "leaf", 0, "fronds"))
    return done("planter_low", parts)


# ---------------------------------------------------------------- projection
def reel(y, z, r, x=0):
    """A film reel in the YZ plane with its axle along X."""
    parts = []
    for dx in (-.024, .024):
        ring = [(x + dx, y + math.cos(i / 40 * TAU) * r, z + math.sin(i / 40 * TAU) * r) for i in range(40)]
        parts.append(tube(ring, .008, "brushed_steel", 6, closed=True))
        for k in range(5):
            a = k / 5 * TAU + .3
            parts.append(tube([(x + dx, y, z), (x + dx, y + math.cos(a) * r, z + math.sin(a) * r)], .007, "brushed_steel", 6))
    parts.append(cyl(r * .62, .03, (x, y, z), "plastic_black", (0, 90, 0), 36))
    parts.append(cyl(.03, .09, (x, y, z), "chrome", (0, 90, 0), 16))
    return parts


def projector():
    parts = [cyl(.23, .04, (0, 0, .02), "dark_steel", sides=36), lathe([(.21, .04), (.1, .09), (.065, .14), (.06, .93), (.1, .98), (0, .98)], mat="dark_enamel", sides=28),
             cyl(.075, .03, (0, 0, .55), "chrome", sides=28)]
    parts += [box((.30, .34, .025), (0, 0, .99), "brushed_steel"), box((.20, .46, .30), (0, .02, 1.155), "mint_paint", .045, seg=4),
              box((.22, .20, .16), (0, .12, 1.36), "mint_paint", .05, seg=4)]
    for i in range(8):
        parts.append(box((.228, .012, .09), (0, .05 + i * .022, 1.36), "dark_steel", .003))
    parts.append(cyl(.075, .08, (0, -.24, 1.24), "dark_steel", (90, 0, 0), 32))
    parts.append(lathe([(0, 0), (.048, 0), (.048, .06), (.056, .065), (.056, .14), (.062, .145), (.062, .17), (.045, .172), (.042, .16), (0, .16)],
                       (0, -.27, 1.24), "chrome", 32, (90, 0, 0)))
    parts.append(cyl(.043, .006, (0, -.432, 1.24), "glass_wired", (90, 0, 0), 32, bevel=.001))
    for y, z, r in ((-.17, 1.56, .17), (.25, 1.58, .17)):
        parts.append(tube([(.065, y * .5, 1.3), (.065, y, z)], .016, "dark_steel", 10))
        parts.append(cyl(.02, .09, (.03, y, z), "chrome", (0, 90, 0), 12))
        parts += reel(y, z, r)
    parts.append(tube([(0, -.17, 1.455), (0, -.245, 1.34), (0, -.19, 1.26), (0, -.1, 1.30), (0, .1, 1.32), (0, .25, 1.475)], .005, "plastic_black", 4, 6))
    for k, (y, z) in enumerate(((-.12, 1.14), (.0, 1.08), (.14, 1.14))):
        parts.append(cyl(.026, .02, (-.11, y, z), "chrome", (0, 90, 0), 16))
        parts.append(box((.006, .006, .03), (-.123, y, z), "plastic_black", .001, (k * 35, 0, 0)))
    parts.append(tube([(0, .25, 1.05), (.02, .30, .8), (.06, .24, .3), (.18, .2, .045), (.34, .3, .012)], .009, "cable_black", 6, 8))
    return done("projector", parts)


def projection_screen_frame():
    parts = []
    for x in (-1.6, 1.6):
        parts.append(tube([(x, 0, .05), (x, 0, 2.55)], .028, "brushed_steel", 12))
        parts.append(tube([(x, -.3, .025), (x, .3, .025)], .025, "dark_steel", 10))
        for y in (-.3, .3):
            parts.append(cyl(.035, .012, (x, y, .006), "rubber_black", sides=12))
            parts.append(tube([(x, y * .8, .035), (x, 0, .45)], .012, "dark_steel", 8))
        parts.append(hc.sphere(.04, (x, 0, 2.57), mat="brass", rings=8))
    for z in (.62, 2.46):
        parts.append(tube([(-1.6, 0, z), (1.6, 0, z)], .02, "brushed_steel", 10))
    parts.append(grid(40, 20, lambda u, v: (-1.45 + 2.9 * u, .006 * math.sin(u * 17) * math.sin(v * math.pi) + .025 * math.sin(u * math.pi) * math.sin(v * math.pi),
                                          .74 + 1.60 * v - .02 * math.sin(u * math.pi * 5) ** 2 * (v > .9 or v < .1)), "cloth_white", 70))
    for x in (-1.45, 1.45):
        parts.append(box((.03, .012, 1.62), (x, 0, 1.54), "dark_enamel"))
    for i in range(9):
        x = -1.45 + 2.9 * i / 8
        for z0, z1 in ((.74, .62), (2.34, 2.46)):
            parts.append(tube([(x, 0, z0), (x, -.024, z1), (x, 0, z1 + (.02 if z1 > 1 else -.02))], .004, "rope", 5))
    return done("projection_screen_frame", parts)


def film_can(x, y, z, r, yaw):
    p = [lathe([(0, 0), (r, 0), (r, .016), (r * .97, .02), (r * 1.02, .022), (r * 1.02, .04), (r * .9, .045), (0, .045)], (x, y, z), "brushed_steel", 30)]
    o = box((.07, .001, .022), (0, 0, 0), "paper", 0)
    hc.move(o, (0, -r * 1.02 - .001, .03), (0, 0, 0))
    hc.move(o, rot=(0, 0, yaw))
    hc.move(o, (x, y, z))
    return p + [o]


def reel_rack():
    """.45 wide, .35 deep, flat top at 1.55."""
    r = random.Random(3)
    parts = [box((.025, .025, 1.52), (x, y, .76), "dark_steel", .004) for x in (-.21, .21) for y in (-.16, .16)]
    for z in (.10, .48, .86, 1.24):
        parts.append(box((.45, .35, .022), (0, 0, z), "wood_walnut", .004))
        parts.append(tube([(-.21, -.17, z + .06), (.21, -.17, z + .06)], .006, "brass", 6))
        top = z + .012
        for i in range(r.randint(2, 5)):
            parts += film_can(r.uniform(-.02, .02), r.uniform(-.008, .008), top + i * .046, .15, r.uniform(-20, 20))
    parts.append(box((.45, .35, .03), (0, 0, 1.535), "wood_walnut", .006))
    return done("reel_rack", parts)


# ---------------------------------------------------------------- bar and carts
def bottle(x, y, z, kind, mat):
    h, rr = ((.30, .040), (.26, .048), (.34, .034))[kind]
    return [lathe([(0, 0), (rr, 0), (rr * 1.02, .01), (rr, h * .6), (rr * .4, h * .76), (rr * .3, h * .96), (rr * .36, h * .97), (rr * .36, h), (0, h)], (x, y, z), mat, 10),
            lathe([(rr * 1.04, h * .2), (rr * 1.04, h * .45)], (x, y, z), "card_cream", 10),
            cyl(rr * .42, .025, (x, y, z + h + .012), "brass", sides=10, bevel=.002)]


def bar_counter_3m():
    r = random.Random(9)
    # counter in front (y -.35 .. 0), back shelves behind (y .17 .. .35)
    parts = [box((2.94, .26, .98), (0, -.16, .55), "wood_walnut", .012), box((2.96, .22, .1), (0, -.15, .05), "rubber_black", .008),
             box((3.0, .40, .05), (0, -.14, 1.075), "wood_walnut", .02, seg=4), tube([(-1.5, -.335, 1.08), (1.5, -.335, 1.08)], .014, "brass", 10)]
    for i in range(5):
        x = -1.18 + i * .59
        parts.append(box((.46, .012, .62), (x, -.294, .57), "leather_brown", .006))
        for dx in (-.245, .245):
            parts.append(box((.016, .016, .70), (x + dx, -.298, .57), "brass", .004))
    parts.append(tube([(-1.45, -.33, .17), (1.45, -.33, .17)], .02, "brass", 12))
    for x in (-1.4, -.47, .47, 1.4):
        parts.append(tube([(x, -.29, .17), (x, -.33, .17)], .013, "brass", 8))
    parts.append(box((3.0, .18, .95), (0, .26, .475), "wood_walnut", .01))
    parts.append(box((3.0, .02, 1.15), (0, .34, 1.525), "panel_brown", .004))
    for x in (-1.49, -.5, .5, 1.49):
        parts.append(box((.035, .17, 1.2), (x, .26, 1.55), "wood_walnut", .006))
    for z in (.965, 1.45, 1.90):
        parts.append(box((3.0, .19, .028), (0, .255, z), "wood_walnut", .006))
        parts.append(tube([(-1.48, .165, z + .06), (1.48, .165, z + .06)], .006, "brass", 6))
    parts.append(box((3.02, .2, .09), (0, .25, 2.17), "wood_walnut", .03, seg=3))
    parts.append(box((2.7, .02, .016), (0, .16, 2.12), "window_glow", .003))
    for z in (.98, 1.464):
        x = -1.36
        while x < 1.38:
            if min(abs(x - .5), abs(x + .5)) > .08 and r.random() < .85:
                parts += bottle(x, .25 + r.uniform(-.02, .02), z, r.randint(0, 2), r.choice(("glass_amber", "glass_mint", "glass_amber", "glass_wired")))
            x += r.uniform(.14, .2)
    for i in range(7):
        parts += glass(-1.2 + i * .12, .25, 1.914) if i < 6 else []
    for x in (.4, .72):
        parts += glass(x, -.13, 1.101)
    parts += bottle(.56, -.1, 1.101, 2, "glass_amber") + plate(-.9, -.14, 1.101, .11)
    return done("bar_counter_3m", parts)


def wheels(xs, ys, r, mat="rubber_black"):
    p = []
    for x in xs:
        for y in ys:
            p += [cyl(r, .03, (x, y, r), mat, (90, 0, 0), 24, bevel=.008), cyl(r * .45, .04, (x, y, r), "chrome", (90, 0, 0), 14),
                  box((.035, .05, .012), (x, y, r * 2 + .008), "chrome", .003), box((.012, .008, r + .02), (x, y - .024, r * 1.5), "chrome", .002),
                  box((.012, .008, r + .02), (x, y + .024, r * 1.5), "chrome", .002)]
    return p


def serving_cart():
    parts = wheels((-.33, .33), (-.19, .19), .06)
    for x in (-.33, .33):
        for y in (-.19, .19):
            parts.append(tube([(x, y, .13), (x, y, .86)], .014, "chrome", 10))
        parts.append(tube([(x, -.19, .86), (x * 1.22, -.17, .93), (x * 1.22, .17, .93), (x, .19, .86)], .013, "brass", 10, 5))
    for z in (.27, .76):
        parts.append(box((.70, .42, .025), (0, 0, z), "wood_walnut", .008))
        parts.append(tube([(x, y, z + .045) for x, y in ((-.34, -.2), (.34, -.2), (.34, .2), (-.34, .2))], .008, "chrome", 8, closed=True))
    z = .773
    parts += plate(-.13, 0, z, .15)
    parts.append(lathe([(.125, .012), (.12, .06), (.08, .12), (.03, .14), (0, .142)], (-.13, 0, z), "chrome", 32))
    parts.append(hc.sphere(.018, (-.13, 0, z + .158), mat="brass", rings=8))
    parts += bottle(.17, .08, z, 0, "glass_mint") + glass(.13, -.08, z) + glass(.23, -.1, z)
    for k in range(5):
        parts += plate(-.12, 0, .283 + k * .014, .12)
    parts += napkin(.17, 0, .283, 0)
    return done("serving_cart", parts)


def lamp_cart():
    """The lamp of the gallery: its bulb is at 1.1, where the game puts the light."""
    parts = wheels((-.33, .33), (-.2, .2), .07)
    parts += [box((.90, .55, .05), (0, 0, .175), "dark_steel", .012), box((.82, .48, .012), (0, 0, .205), "service_grate", .003)]
    parts.append(tube([(.43, -.2, .19), (.62, -.2, .85), (.62, .2, .85), (.43, .2, .19)], .018, "chrome", 10, 4))
    parts.append(box((.22, .26, .2), (-.2, 0, .305), "yellow_paint", .025, seg=3))
    for x in (-.25, -.15):
        parts.append(cyl(.018, .025, (x, 0, .415), "brass", sides=12))
    parts.append(tube([(-.15, 0, .43), (-.08, .05, .52), (0, .03, .45), (0, .02, .6)], .008, "cable_black", 6, 8))
    parts.append(lathe([(0, .2), (.11, .2), (.11, .22), (.035, .27), (.022, .3), (.022, .95), (.05, .97), (.07, .99), (0, .99)], mat="brass", sides=24))
    parts.append(hc.sphere(.095, (0, 0, 1.10), mat="lamp_globe", rings=14))
    parts.append(lathe([(.14, 1.20), (.13, 1.215), (.06, 1.25), (.015, 1.265), (0, 1.265)], mat="brass", sides=32))
    for k in range(3):
        a = k / 3 * TAU
        c, s = math.cos(a), math.sin(a)
        parts.append(tube([(c * .065, s * .065, .99), (c * .125, s * .125, 1.08), (c * .13, s * .13, 1.205)], .006, "brass", 6, 5))
    return done("lamp_cart", parts)


# ---------------------------------------------------------------- laundry
def washing_machine():
    """1.2 wide, 1.0 deep, flat top at 1.1."""
    front = -.47
    shell = box((1.19, .92, .97), (0, -.01, .572), "cream_enamel", .035, seg=3)
    parts = [shell, box((1.2, 1.0, .045), (0, 0, 1.0775), "brushed_steel", .012)]
    for x in (-.52, .52):
        for y in (-.38, .40):
            parts.append(cyl(.045, .1, (x, y, .05), "dark_steel", sides=16))
    parts.append(box((1.13, .02, .17), (0, front - .008, .915), "dark_enamel", .008))
    for i, m in enumerate(("chrome", "chrome", "brass")):
        x = -.4 + i * .14
        parts.append(cyl(.036, .035, (x, front - .03, .915), m, (90, 0, 0), 20))
        parts.append(box((.008, .006, .045), (x, front - .05, .915), "ink_black", .001, (0, i * 40 - 30, 0)))
    for x, m in ((.2, "lamp_amber"), (.27, "lens_red")):
        parts.append(hc.sphere(.015, (x, front - .02, .915), (1, .7, 1), mat=m, rings=8))
    parts.append(box((.18, .008, .07), (.43, front - .02, .915), "brass", .003))
    at = (0, front - .012, .48)
    parts.append(lathe([(.385, 0), (.385, .03), (.35, .06), (.29, .065), (.27, .04), (.26, 0)], at, "chrome", 48, (90, 0, 0)))
    parts.append(cyl(.265, .008, (0, front - .006, .48), "screen_dark", (90, 0, 0), 48, bevel=.001))
    for i, (dx, dz, m) in enumerate(((-.07, -.11, "cloth_white"), (.08, -.09, "cloth_blanket"), (.0, -.03, "cloth_oxblood"), (-.11, -.01, "cloth_white"), (.1, .02, "cloth_white"))):
        parts.append(hc.dent(hc.sphere(.1, (dx, front - .012, .48 + dz), (1, .3, .8), mat=m, rings=9), .022, 14, i))
    parts.append(lathe([(.265, .045), (.2, .075), (.1, .092), (0, .095)], at, "glass_clear", 40, (90, 0, 0)))
    for k in range(12):
        a = k / 12 * TAU
        parts.append(hc.sphere(.012, (math.cos(a) * .325, front - .078, .48 + math.sin(a) * .325), (1, .5, 1), mat="brushed_steel", rings=6))
    for z in (.36, .60):
        parts.append(box((.09, .05, .06), (-.39, front - .02, z), "brushed_steel", .01))
        parts.append(cyl(.018, .085, (-.425, front - .045, z), "dark_steel", sides=12))
    parts.append(tube([(.34, front - .05, .42), (.40, front - .10, .44), (.40, front - .10, .56), (.34, front - .05, .58)], .018, "brass", 10, 4))
    return done("washing_machine", parts)


def laundry_boiler():
    """1.4 square, 1.9 high: the steam copper."""
    parts = [box((1.4, 1.4, .09), (0, 0, .045), "dark_steel", .015)]
    parts.append(lathe([(0, .09), (.6, .09), (.66, .16), (.66, 1.45), (.6, 1.62), (.36, 1.76), (.12, 1.8), (.12, 1.9), (0, 1.9)], mat="cream_enamel", sides=48))
    for z in (.28, .82, 1.36):
        parts.append(lathe([(.662, z), (.685, z + .012), (.685, z + .05), (.662, z + .062)], mat="copper", sides=48))
        parts += [hc.bolts([Vector((math.cos(k / 16 * TAU) * .685, math.sin(k / 16 * TAU) * .685, z + .031)) for k in range(12, 13)], .014, .01, (0, -1, 0))]
    parts.append(cyl(.11, .04, (0, -.665, 1.12), "brass", (90, 0, 0), 32))
    parts.append(cyl(.092, .006, (0, -.69, 1.12), "cream_clean", (90, 0, 0), 32, bevel=.001))
    parts.append(box((.008, .005, .07), (.015, -.697, 1.14), "red_paint", 0, (0, 30, 0)))
    parts.append(tube([(.5, -.45, 1.45), (.64, -.62, 1.4), (.64, -.64, .2), (.5, -.55, .09)], .045, "copper", 12, 6))
    ring = [(.64 + math.cos(k / 24 * TAU) * .09, -.71, .72 + math.sin(k / 24 * TAU) * .09) for k in range(24)]
    parts.append(tube(ring, .012, "red_paint", 8, closed=True))
    for a in (0, 60, 120):
        c, s = math.cos(math.radians(a)) * .09, math.sin(math.radians(a)) * .09
        parts.append(tube([(.64 - c, -.71, .72 - s), (.64 + c, -.71, .72 + s)], .008, "red_paint", 6))
    parts.append(tube([(.64, -.71, .72), (.64, -.63, .72)], .016, "brass", 8))
    parts.append(box((.5, .03, .32), (0, -.66, .48), "dark_enamel", .012))
    return done("laundry_boiler", parts)


def hanging(x0, x1, top, bottom, mat, seed, depth=.045):
    r = random.Random(seed)
    ph = r.random() * TAU
    w = x1 - x0

    def f(off):
        def g(u, v):
            z = top - (top - bottom) * v - .015 * math.sin(u * math.pi) * (1 - v)
            y = depth * v ** .5 * math.sin(u * w * 11 + ph) + .018 * v * math.sin(u * w * 27 + ph * 2) + off
            return (x0 + w * u + .03 * v * math.sin(u * 7 + ph) * (abs(u - .5) * 2), y, z + .03 * v * math.sin(u * 9 + ph))
        return g

    return [grid(40, 14, f(0), mat, 70)]


def laundry_line_4m():
    parts = []
    for x in (-2.0, 2.0):
        parts.append(tube([(x, 0, .02), (x, 0, 2.55)], .028, "dark_steel", 10))
        parts.append(box((.1, .7, .035), (x, 0, .018), "dark_steel", .008))
        for y in (-.26, .26):
            parts.append(tube([(x, y, .035), (x, 0, .4)], .012, "dark_steel", 8))
    parts.append(tube([(-2.0, 0, 2.5), (-1.0, 0, 2.465), (0, 0, 2.452), (1.0, 0, 2.465), (2.0, 0, 2.5)], .008, "rope", 6, 6))
    for x0, x1, bottom, mat, seed in ((-1.87, -.72, 1.0, "cloth_white", 1), (-.58, .34, 1.32, "cloth_blanket", 2), (.5, 1.86, .92, "cloth_white", 3)):
        parts += hanging(x0, x1, 2.46, bottom, mat, seed)
        for x in (x0 + .08, (x0 + x1) / 2, x1 - .08):
            parts.append(box((.022, .035, .08), (x, 0, 2.47), "wood_light", .004))
    return done("laundry_line_4m", parts)


def heap(r, cx, cy, z, rx, ry, h, mat, seed):
    def f(u, v):
        th = u * TAU
        k = math.cos(v * math.pi / 2)
        w = 1 + .16 * math.sin(th * 3 + seed) + .09 * math.sin(th * 7 + v * 9)
        return (cx + math.cos(th) * rx * k * w, cy + math.sin(th) * ry * k * w, z + h * math.sin(v * math.pi / 2) * (1 + .22 * math.sin(th * 5 + v * 7 + seed) * k))
    return [grid(28, 8, f, mat, 60, wrap=True)]


def laundry_basket():
    parts = [lathe([(0, .02), (.23, .02), (.235, .03), (.29, .46), (.275, .46), (.22, .05), (0, .05)], mat="rope", sides=32)]
    for k, z in enumerate((.02, .09, .16, .23, .30, .37, .46)):
        rr = .235 + .055 * (z - .03) / .43
        ring = [(math.cos(i / 32 * TAU) * (rr + .006), math.sin(i / 32 * TAU) * (rr + .006), z) for i in range(32)]
        parts.append(tube(ring, .022 if k in (0, 6) else .012, "rope", 6, closed=True))
    for i in range(20):
        a = i / 20 * TAU
        parts.append(tube([(math.cos(a) * .247, math.sin(a) * .247, .03), (math.cos(a) * .302, math.sin(a) * .302, .46)], .009, "rope", 5))
    parts += heap(None, 0, 0, .40, .25, .25, .16, "cloth_white", 1) + heap(None, .07, -.05, .47, .14, .11, .1, "cloth_blanket", 3)
    drape = grid(10, 12, lambda u, v: (-.13 + .2 * u + .012 * math.sin(v * 8), -.2 - .1 * min(v * 2.5, 1) - .035 * math.sin(u * 9) * v,
                                     .52 - max(v - .25, 0) * .5 + .03 * math.sin(min(v * 4, 1) * math.pi / 2)), "cloth_white", 70)
    return done("laundry_basket", parts + [drape])


def linen_stack(x, y, z, w, d, n, seed, mats=("cloth_white",)):
    r = random.Random(seed)
    p = []
    for i in range(n):
        p.append(box((w * r.uniform(.94, 1.03), d * r.uniform(.94, 1.03), .037), (x + r.uniform(-.012, .012), y + r.uniform(-.012, .012), z + .02 + i * .037),
                     r.choice(mats), .016, (0, 0, r.uniform(-3, 3)), 3))
    return p


def folding_table():
    """2.6 by 1.1, top at .9."""
    parts = [box((2.6, 1.1, .045), (0, 0, .8775), "wood_light", .01), box((2.46, .96, .05), (0, 0, .83), "dark_steel", .006)]
    for x in (-1.1, 1.1):
        for dx, y in ((.014, -.42), (-.014, .42)):
            parts.append(tube([(x + dx, y, .02), (x + dx, -y, .83)], .022, "brushed_steel", 10))
        parts.append(tube([(x - .03, 0, .425), (x + .03, 0, .425)], .016, "dark_steel", 10))
        for y in (-.42, .42):
            parts.append(cyl(.035, .024, (x, y, .012), "rubber_black", sides=14))
    parts.append(tube([(-1.1, 0, .425), (1.1, 0, .425)], .018, "brushed_steel", 10))
    parts += linen_stack(-1.02, .12, .9, .44, .55, 6, 1) + linen_stack(1.02, -.05, .9, .46, .6, 4, 2) + linen_stack(1.0, -.05, 1.048, .4, .46, 2, 3, ("cloth_blanket",))
    parts += linen_stack(-.4, .38, .9, .4, .25, 2, 4)
    sheet = grid(30, 20, lambda u, v: (.05 + .65 * u, .08 + .46 * v + max(v - .95, 0) * 2 * .1, .903 + .004 * math.sin(u * 13) * math.sin(v * 11) - max(v - .95, 0) * 2.4), "cloth_white", 60)
    return done("folding_table", parts + [sheet])


def linen_shelves():
    """A bay 1.4 wide, .8 deep, 2.2 high."""
    r = random.Random(4)
    parts = [box((.04, .04, 2.2), (x, y, 1.1), "brushed_steel", .006) for x in (-.68, .68) for y in (-.38, .38)]
    for k, z in enumerate((.14, .66, 1.18, 1.70)):
        parts.append(box((1.38, .78, .025), (0, 0, z), "wood_light", .005))
        parts.append(tube([(-.68, -.39, z + .07), (.68, -.39, z + .07)], .008, "chrome", 6))
        for i, x in enumerate((-.44, 0, .44)):
            if r.random() < .84:
                parts += linen_stack(x, r.uniform(-.06, .08), z + .012, .38, .55, r.randint(3, 8), k * 3 + i, ("cloth_white", "cloth_white", "cloth_white", "cloth_blanket"))
    parts += heap(None, -.2, 0, 2.2, .35, .3, .02, "cloth_white", 2)
    parts.append(box((1.4, .8, .025), (0, 0, 2.19), "wood_light", .005))
    return done("linen_shelves", parts)


# ---------------------------------------------------------------- wayfinding and posts
def pedestal(y):
    """The yellow column a lever box stands on: .4 square, .9 high."""
    p = [box((.4, .4, .05), (0, y, .025), "dark_steel", .012, seg=3), lathe([(.19, .05), (.215, .062), (.19, .08)], (0, y, 0), "brass", 4, (0, 0, 45), 30), box((.32, .32, .79), (0, y, .445), "yellow_paint", .025, seg=3),
         box((.4, .4, .06), (0, y, .87), "yellow_paint", .018, seg=3), box((.18, .012, .34), (0, y - .163, .42), "dark_enamel", .004)]
    for x in (-.15, .15):
        for dy in (-.15, .15):
            p.append(hc.bolts([Vector((x, y + dy, .05))], .022, .014))
    for x in (-.065, .065):
        for z in (.28, .56):
            p.append(hc.sphere(.008, (x, y - .17, z), mat="brushed_steel", rings=6))
    return p


def lever_post():
    p = pedestal(0) + [tube([(x, -.175, .66), (x * .6, -.19, .7), (-x * .6, -.19, .7), (-x, -.175, .66)], .01, "brass", 10, 6) for x in (-.09,)]
    p.append(tube([(.1, .17, .05), (.1, .19, .3), (.08, .17, .82)], .016, "cable_black", 10, 8))
    return done("lever_post", p)


def wayfinding_drum():
    """Origin under the mast. The pedestal stands .24 in front of it. `head` turns about the vertical; at rest its arm
    points to the front (engine +Z)."""
    parts = pedestal(-.24)
    parts += [cyl(.11, .04, (0, 0, .02), "dark_steel", sides=28), tube([(0, 0, .04), (0, 0, 2.58)], .032, "brass", 14),
              cyl(.055, .06, (0, 0, 1.0), "brass", sides=20), box((.08, .26, .05), (0, -.1, .80), "dark_steel", .008),
              box((1.3, .06, .035), (0, 0, 2.585), "brass", .008), cyl(.06, .03, (0, 0, 1.82), "brass", sides=24)]
    for x in (-.35, .35):
        parts.append(tube([(0, 0, 2.38), (x, 0, 2.575)], .012, "brass", 8))
    root = done("wayfinding_drum", parts)
    head = [cyl(.17, .025, (0, 0, 1.865), "brass", sides=32), cyl(.17, .025, (0, 0, 2.245), "brass", sides=32), cyl(.11, .36, (0, 0, 2.055), "dark_enamel", sides=24),
            lathe([(.12, 2.258), (.05, 2.29), (.04, 2.34), (0, 2.345)], mat="brass", sides=24)]
    for k in range(18):
        a = k / 18 * 360
        for z, m in ((2.145, "cream_enamel" if k % 2 else "plastic_black"), (1.965, "plastic_black" if k % 2 else "cream_enamel")):
            o = box((.05, .006, .168), (0, -.152, z), m, .002, (-5, 0, 0))
            hc.move(o, rot=(0, 0, a))
            head.append(o)
        o = box((.03, .002, .02), (0, -.158, 2.145), "card_cream", 0)
        hc.move(o, rot=(0, 0, a))
        if k % 3:
            head.append(o)
    head += [tube([(0, -.14, 1.87), (0, -.92, 1.87)], .026, "brass", 12), tube([(0, -.6, 1.87), (0, -.2, 2.05)], .01, "brass", 8),
             hc.prism([(-.21, 0), (.21, 0), (0, .32)], .05, (0, -.84, 1.87), (-90, 0, 180), "yellow_paint", .012),
             box((.04, .46, .15), (0, -.5, 1.87), "cream_enamel", .012), box((.046, .40, .03), (0, -.5, 1.87), "orange_paint", .004),
             tube([(0, .14, 1.87), (0, .34, 1.87)], .014, "brass", 10), cyl(.055, .05, (0, .36, 1.87), "dark_steel", (90, 0, 0), 20)]
    h = hc.join("head", head, origin=(0, 0, 1.86))
    hc.parent(h, root)
    return root


# ---------------------------------------------------------------- lantern, hatch, davit, partition
def paper_lantern():
    """Stands on its foot, .42 to the top of its handle."""
    def f(u, v):
        rr = .06 + .10 * math.sin(math.pi * (.06 + .88 * v)) ** .7
        rr *= 1 - .035 * abs(math.sin(v * math.pi * 11)) + .01 * math.sin(u * TAU * 24)
        return (math.cos(u * TAU) * rr, math.sin(u * TAU) * rr, .035 + .27 * v)

    parts = [grid(48, 44, f, "window_glow", 50, wrap=True), cyl(.085, .03, (0, 0, .018), "dark_enamel", sides=28),
             lathe([(.05, .302), (.095, .305), (.095, .328), (.05, .332)], mat="dark_enamel", sides=28)]
    parts.append(tube([(-.085, 0, .32), (-.06, 0, .39), (0, 0, .418), (.06, 0, .39), (.085, 0, .32)], .005, "brass", 8, 8))
    parts.append(tube([(0, 0, .004), (0, -.02, .004), (.01, -.11, .004)], .004, "red_paint", 6))
    return done("paper_lantern", parts)


def lifeboat_door():
    """A round hatch on the wall plane y = 0, centre 1.12 up, hinged on its left with a wheel."""
    cz = 1.12
    hole = [(math.cos(i / 48 * TAU) * .70, cz + math.sin(i / 48 * TAU) * .70) for i in range(48)]
    parts = [hc.prism(hc.rounded_rect(1.76, 2.18, .5, 10, (0, 1.09)), .09, (0, -.045, 0), mat="cream_enamel", bevel=.014, holes=[hole])]
    rot = (90, 0, 0)
    parts.append(lathe([(.70, .02), (.72, .09), (.76, .12), (.80, .10), (.82, .06)], (0, 0, cz), "brushed_steel", 56, rot))
    parts.append(lathe([(0, .17), (.35, .165), (.58, .14), (.66, .11), (.69, .06), (.69, .0)], (0, 0, cz), "orange_paint", 56, rot))
    parts.append(lathe([(.54, .146), (.56, .162), (.59, .162), (.61, .135)], (0, 0, cz), "cream_enamel", 56, rot))
    for k in range(16):
        a = (k + .5) / 16 * TAU
        parts.append(hc.sphere(.022, (math.cos(a) * .76, -.12, cz + math.sin(a) * .76), (1, .6, 1), mat="gun_steel", rings=6))
    for dz in (-.34, .34):
        parts.append(box((.4, .035, .09), (-.62, -.17, cz + dz), "dark_steel", .012))
        parts.append(box((.13, .1, .14), (-.82, -.13, cz + dz), "dark_steel", .015))
        parts.append(cyl(.033, .2, (-.82, -.18, cz + dz), "brushed_steel", sides=16))
    ring = [(math.cos(i / 36 * TAU) * .23, -.27, cz + math.sin(i / 36 * TAU) * .23) for i in range(36)]
    parts.append(tube(ring, .02, "red_paint", 10, closed=True))
    for a in (30, 150, 270):
        parts.append(tube([(0, -.27, cz), (math.cos(math.radians(a)) * .23, -.27, cz + math.sin(math.radians(a)) * .23)], .015, "red_paint", 8))
    parts.append(cyl(.06, .12, (0, -.22, cz), "brass", (90, 0, 0), 20))
    parts.append(cyl(.09, .012, (0, -.1, cz + .41), "brushed_steel", (90, 0, 0), 32))
    parts.append(cyl(.072, .06, (0, -.12, cz + .41), "screen_dark", (90, 0, 0), 32))
    parts.append(cyl(.07, .006, (0, -.155, cz + .41), "glass_wired", (90, 0, 0), 32, bevel=.001))
    parts.append(hc.text("LIFEBOAT", .08, (0, -.093, 1.99), mat="sign_dark"))
    parts.append(box((1.0, .14, .07), (0, -.07, .035), "dark_steel", .012))
    return done("lifeboat_door", parts)


def davit():
    parts = [box((.56, .56, .05), (0, 0, .025), "dark_steel", .012)]
    for x in (-.21, .21):
        for y in (-.21, .21):
            parts.append(hc.bolts([Vector((x, y, .05))], .03, .025))
    path = hc.smooth_path([(0, 0, .05), (0, 0, 1.1), (0, -.04, 1.9), (0, -.3, 2.42), (0, -.75, 2.65), (0, -1.15, 2.58)], 10)
    beam = [(-.07, -.085), (.07, -.085), (.07, -.06), (.02, -.05), (.02, .05), (.07, .06), (.07, .085), (-.07, .085), (-.07, .06), (-.02, .05), (-.02, -.05), (-.07, -.06)]
    parts.append(hc.sweep(path, beam, "cream_enamel", up=(1, 0, 0), name="arm"))
    for p in path[4:-3:4]:
        parts.append(hc.bolts([p + Vector((-.072, 0, 0))], .016, .012, (-1, 0, 0)))
    parts.append(cyl(.11, .34, (0, 0, .2), "orange_paint", sides=28))
    parts += [cyl(.10, .24, (0, -.2, .86), "rope", (0, 90, 0), 28, bevel=.02)]
    for x in (-.135, .135):
        parts.append(cyl(.14, .022, (x, -.2, .86), "dark_steel", (0, 90, 0), 32))
        parts.append(box((.02, .24, .12), (x, -.1, .86), "dark_steel", .006))
    parts.append(tube([(.14, -.2, .86), (.24, -.2, .86), (.24, -.34, .76), (.34, -.34, .76)], .016, "brushed_steel", 10))
    parts.append(cyl(.024, .1, (.36, -.34, .76), "rubber_black", (0, 90, 0), 14))
    end = path[-1]
    for x in (-.045, .045):
        parts.append(box((.014, .12, .2), (x, end.y, end.z - .1), "dark_steel", .004))
    parts.append(cyl(.085, .05, (0, end.y, end.z - .18), "brass", (0, 90, 0), 32))
    parts.append(tube([(0, -.3, .88), (0, -.16, 1.8), (0, -.3, 2.3), (0, -.75, 2.51), (0, end.y + .02, end.z - .095), (0, end.y - .085, end.z - .18), (0, end.y - .085, 1.72)],
                      .014, "rope", 8, 5))
    y = end.y - .085
    parts.append(box((.07, .06, .14), (0, y, 1.66), "yellow_paint", .02, seg=3))
    parts.append(tube([(0, y, 1.6), (0, y, 1.52), (0, y + .05, 1.46), (0, y, 1.41), (0, y - .06, 1.45), (0, y - .055, 1.50)], .017, "dark_steel", 8, 6))
    return done("davit", parts)


def lane_partition(name="lane_partition_2m", w=2.0):
    """A bay of the hall's lane divider. Longer bays let a run of any even number of decimetres be filled edge to edge."""
    g = w - 2.0
    h = g / 2
    parts = [box((1.92 + g, .07, 1.14), (0, 0, .70), "wood_walnut", .012), box((1.94 + g, .10, .09), (0, 0, .11), "dark_steel", .01)]
    for y in (-.038, .038):
        for x in (-.47 - h / 2, .47 + h / 2):
            parts.append(box((.82 + h, .014, .66), (x, y, .77), "cream_enamel", .008))
            for z in (.415, 1.125):
                parts.append(box((.86 + h, .018, .022), (x, y, z), "brass", .005))
        parts.append(box((1.9 + g, .012, .05), (0, y, .29), "orange_paint", .004))
    for x in (-.975 - h, 0, .975 + h):
        t = .05 if x else .035
        parts.append(box((t, .1, 1.27), (x, 0, .655), "brushed_steel", .012))
        if x:
            parts.append(box((.05, .2, .03), (x, 0, .015), "dark_steel", .008))
            parts.append(hc.sphere(.026, (x, 0, 1.295), (1, 1, .6), mat="brass", rings=8))
    parts.append(box((1.95 + g, .09, .035), (0, 0, 1.285), "wood_walnut", .012, seg=3))
    for x in (-.65 - h, 0, .65 + h):
        parts.append(tube([(x, 0, 1.29), (x, 0, 1.385)], .012, "brass", 10))
    parts.append(tube([(-w / 2, 0, 1.38), (w / 2, 0, 1.38)], .022, "brass", 14))
    for x in (-.9 - h, -.05, .05, .9 + h):
        for y in (-.047, .047):
            parts.append(hc.sphere(.009, (x, y, 1.19), mat="brass", rings=6))
    return done(name, parts)


def carpet_runner():
    """4 by 2.2 and a centimetre thick: laid on a floor without a collider, so the floor keeps its own footfall."""
    parts = [box((4.0, 2.2, .006), (0, 0, .004), "carpet_oxblood", .002)]
    for s in (-1, 1):
        parts.append(box((3.84, .09, .004), (0, s * .98, .0085), "carpet_ochre", .0015))
        parts.append(box((.09, 1.87, .004), (s * 1.875, 0, .0085), "carpet_ochre", .0015))
        parts.append(box((3.5, .025, .003), (0, s * .82, .0083), "gold_trim", .001))
    for x in (-1.2, 0, 1.2):
        for r, m, z in ((.42, "carpet_ochre", .0085), (.30, "carpet_oxblood", .0105), (.15, "gold_trim", .0115)):
            parts.append(box((r, r, .002), (x, 0, z), m, .0008, (0, 0, 45)))
    for i in range(44):
        for s in (-1, 1):
            parts.append(box((.1, .012, .003), (s * 2.045, -1.075 + i * .05, .0025), "rope", .001))
    return done("carpet_runner", parts)


# ---------------------------------------------------------------- desks and cabin pieces
def pen(x, y, z, yaw):
    o = [cyl(.0045, .15, (0, 0, 0), "orange_paint", (0, 90, 0), 8, bevel=.001), cyl(.0045, .02, (.085, 0, 0), "wood_light", (0, 90, 0), 8, r2=.001, bevel=0)]
    for q in o:
        hc.move(q, rot=(0, 0, yaw))
        hc.move(q, (x, y, z + .0045))
    return o


def desk(w, d, h, drawers=True):
    p = [box((w, d, .045), (0, 0, h - .0225), "wood_walnut", .012, seg=3)]
    side = min(.36, w * .3)
    for s in (-1, 1):
        x = s * (w / 2 - side / 2 - .03)
        p.append(box((side, d - .08, h - .12), (x, 0, (h - .12) / 2 + .075), "wood_walnut", .012))
        for fx in (-side / 2 + .04, side / 2 - .04):
            for fy in (-(d / 2 - .09), d / 2 - .09):
                p.append(cyl(.018, .08, (x + fx, fy, .04), "brass", sides=10))
        if drawers:
            for k in range(3):
                z = .075 + (h - .12) * (k + .5) / 3
                p.append(box((side - .04, .012, (h - .12) / 3 - .02), (x, -(d - .08) / 2 - .006, z), "wood_walnut", .006))
                p.append(tube([(x - .045, -(d - .08) / 2 - .02, z + .02), (x + .045, -(d - .08) / 2 - .02, z + .02)], .007, "brass", 8))
    p.append(box((w - side * 2 - .04, .025, h * .5), (0, d / 2 - .07, h * .65), "wood_walnut", .006))
    return p


def muster_desk():
    """1.4 by .8, top at .9. The level's manifest lies at (.1, .1): the desk's own papers keep to the right of it."""
    parts = desk(1.4, .8, .9)
    parts.append(box((1.3, .012, .05), (0, -.405, .84), "brass", .004))
    z = .9
    for i in range(5):
        parts.append(box((.21, .30, .002), (.43 + .003 * i, -.05, z + .002 + i * .0022), "paper", .0004, (0, 0, -6 + i * 2.5)))
    for k in range(11):
        parts.append(box((.15, .006, .0006), (.44, -.16 + k * .022, z + .0132), "ink_black", 0, (0, 0, 4)))
    parts += pen(.58, -.03, z, 78)
    parts.append(box((.24, .012, .016), (.43, .11, z + .01), "brass", .003, (0, 0, 4)))
    parts += table_lamp(-.5, .16, z)
    parts.append(hc.sphere(.05, (-.45, -.18, z + .012), (1, 1, .55), mat="brass", rings=10))
    parts.append(cyl(.012, .03, (-.45, -.18, z + .048), "brass", sides=10))
    parts += glass(.62, .24, z)
    return done("muster_desk", parts)


def cabin_desk():
    """.9 by .6, top at .76."""
    parts = desk(.9, .6, .76) + [box((.26, .2, .012), (-.2, -.08, .766), "leather_brown", .004, (0, 0, 9))] + pen(.02, -.15, .76, 30) + glass(.3, -.14, .76)
    return done("cabin_desk", parts)


def cabin_table():
    """1.2 by .8, top at .76."""
    parts = desk(1.2, .8, .76) + plate(.3, -.12, .76, .11) + glass(.42, .08, .76) + cutlery(.14, -.14, .76, 20)
    parts += bottle(.4, .22, .76, 0, "glass_mint")
    parts += [box((.2, .27, .03), (-.3, .1, .775), "card_cream", .006, (0, 0, 18))] + pen(-.3, -.14, .76, 55)
    return done("cabin_table", parts)


def cabin_berth():
    """2.0 by 1.0, mattress top at .5, head at -X."""
    parts = [box((2.0, 1.0, .20), (0, 0, .18), "wood_walnut", .02, seg=3), box((1.9, .9, .08), (0, 0, .04), "dark_steel", .008),
             box((1.94, .94, .17), (0, 0, .365), "cloth_white", .07, seg=4)]
    blanket = grid(36, 24, lambda u, v: (-.35 + 1.33 * u, -.51 + 1.02 * v, .462 + .026 * math.sin(math.pi * min(max(v, .06), .94)) + .01 * math.sin(u * 15 + v * 4) * math.sin(v * 9)
                                         - max(abs(v - .5) - .466, 0) * 4.0), "upholstery_orange", 60)
    parts.append(blanket)
    parts.append(box((.12, .96, .03), (-.33, 0, .48), "cloth_white", .012))
    parts += heap(None, -.7, 0, .44, .22, .36, .11, "cloth_white", 5)
    parts.append(box((.05, 1.0, .72), (-.99, 0, .44), "wood_walnut", .02, seg=3))
    parts.append(tube([(-.95, -.46, .84), (-.95, .46, .84)], .018, "brass", 10))
    for y in (-.46, .46):
        parts.append(tube([(-.97, y, .78), (-.95, y, .84)], .012, "brass", 8))
    for x in (-.5, .5):
        parts.append(tube([(x - .07, -.51, .18), (x + .07, -.51, .18)], .01, "brass", 8))
    return done("cabin_berth", parts)


def pedestal_stand():
    """.45 square, top at .95."""
    parts = [box((.45, .45, .04), (0, 0, .93), "wood_walnut", .012, seg=3), box((.42, .42, .06), (0, 0, .03), "wood_walnut", .012),
             lathe([(.14, .06), (.07, .14), (.055, .5), (.075, .7), (.06, .86), (.12, .91), (0, .91)], mat="wood_walnut", sides=32),
             lathe([(.072, .70), (.09, .72), (.072, .74)], mat="brass", sides=32), box((.4, .4, .025), (0, 0, .895), "brass", .006)]
    for k in range(10):
        a = k / 10 * TAU
        parts.append(tube([(math.cos(a) * .063, math.sin(a) * .063, .18), (math.cos(a) * .085, math.sin(a) * .085, .4), (math.cos(a) * .084, math.sin(a) * .084, .66)], .007, "brass", 10, 8))
    return done("pedestal_stand", parts)


# ---------------------------------------------------------------- wall pieces and the chandelier
def notice_board():
    r = random.Random(8)
    parts = [box((1.44, .025, .98), (0, -.0125, 0), "wood_light", .006), box((1.38, .012, .92), (0, -.028, -.0), "cloth_canvas", .002)]
    for x, z, w, h in ((0, .485, 1.5, .06), (0, -.485, 1.5, .06), (-.72, 0, .06, .93), (.72, 0, .06, .93)):
        parts.append(box((w, .06, h), (x, -.03, z), "wood_walnut", .016, seg=3))
    for i in range(9):
        x = -.52 + (i % 4) * .34 + r.uniform(-.04, .04) + (.17 if i // 4 == 1 else 0)
        z = (.24, -.08, -.30)[min(i // 4, 2)] + r.uniform(-.03, .03)
        w, h = r.uniform(.17, .26), r.uniform(.19, .27)
        if i // 4 == 2:
            x, h = .18, .2
        a = r.uniform(-7, 7)
        y = -.037 - i * .0012
        parts.append(box((w, .0015, h), (x, y, z), r.choice(("paper", "card_cream", "paper", "card_tag")), 0, (0, a, 0)))
        for k in range(r.randint(3, 6)):
            parts.append(box((w * r.uniform(.45, .75), .0008, .008), (x, y - .0012, z + h * .28 - k * .028), "ink_black", 0, (0, a, 0)))
        parts.append(hc.sphere(.011, (x, y - .006, z + h * .42), mat=r.choice(("red_paint", "brass", "blue_paint")), rings=8))
    parts.append(box((.6, .02, .1), (0, -.04, .415), "dark_enamel", .006))
    parts.append(hc.text("NOTICES", .055, (0, -.052, .415)))
    return done("notice_board", parts)


def arc_band(cx, cz, r0, r1, a0, a1, y, mat, n=40):
    pts = [(cx + math.cos(math.radians(a0 + (a1 - a0) * i / n)) * r1, cz + math.sin(math.radians(a0 + (a1 - a0) * i / n)) * r1) for i in range(n + 1)]
    pts += [(cx + math.cos(math.radians(a1 - (a1 - a0) * i / n)) * r0, cz + math.sin(math.radians(a1 - (a1 - a0) * i / n)) * r0) for i in range(n + 1)]
    return hc.prism(pts, .004, (0, y, 0), mat=mat, bevel=0)


def wall_panel_poster():
    """A liner travel poster: a ringed planet over a low sun and the line of the ship."""
    parts = [box((1.0, .02, 1.44), (0, -.01, 0), "panel_brown", .004), box((.90, .006, 1.34), (0, -.022, 0), "card_cream", .001)]
    for x, z, w, h in ((0, .715, 1.06, .055), (0, -.715, 1.06, .055), (-.5, 0, .055, 1.39), (.5, 0, .055, 1.39)):
        parts.append(box((w, .05, h), (x, -.025, z), "brass", .014, seg=3))
    parts.append(box((.82, .004, .86), (0, -.027, .19), "navy_paint", 0))
    disc = lambda cx, cz, r, y, m: hc.prism([(cx + math.cos(i / 48 * TAU) * r, cz + math.sin(i / 48 * TAU) * r) for i in range(48)], .004, (0, y, 0), mat=m, bevel=0)
    parts.append(disc(.08, .30, .21, -.031, "blue_paint"))
    parts.append(arc_band(.0, .36, .17, .20, 215, 315, -.035, "cream_clean"))
    parts.append(arc_band(.08, .06, .40, .43, 55, 130, -.033, "gold_trim"))
    for k, m in enumerate(("orange_paint", "red_paint", "orange_paint", "yellow_paint")):
        parts.append(arc_band(-.12, -.24, .08 + k * .055, .12 + k * .055, 0, 180, -.031 - k * .0001, m))
    parts.append(hc.prism([(-.41, -.02), (.05, .03), (.34, .14), (.41, .12), (.2, -.03), (-.41, -.08)], .004, (0, -.037, 0), mat="cream_clean", bevel=0))
    for i in range(9):
        parts.append(box((.012, .001, .012), (-.3 + i * .05, -.0395, -.045 + i * .004), "lamp_amber", 0))
    for x, z in ((-.3, .52), (-.18, .41), (.31, .55), (.33, .02), (-.33, .28)):
        parts.append(disc(x, z, .008, -.031, "cream_clean"))
    for i, (w, h, m) in enumerate(((.82, .04, "orange_paint"), (.62, .085, "sign_dark"), (.46, .03, "sign_dark"))):
        parts.append(box((w, .004, h), (0, -.027, (-.33, -.45, -.56)[i]), m, 0))
    return done("wall_panel_poster", parts)


def chandelier_ring():
    """Hangs from the origin: a ring of cream glass 1.8 across, 1.15 below the ceiling."""
    z, rr = -1.15, .90
    parts = [cyl(.2, .05, (0, 0, -.025), "brass", sides=40), lathe([(0, -.16), (.06, -.14), (.09, -.08), (.09, -.05), (0, -.05)], mat="brass", sides=32)]

    def band(r0, z0, r1, z1, mat, sides=72):
        return lathe([(r0, z0), (r1, z1)], mat=mat, sides=sides)

    parts.append(lathe([(rr - .085, z), (rr - .07, z - .045), (rr, z - .065), (rr + .07, z - .045), (rr + .085, z)], mat="window_glow", sides=72))
    parts.append(lathe([(rr - .10, z - .004), (rr - .105, z + .05), (rr - .07, z + .075), (rr + .07, z + .075), (rr + .105, z + .05), (rr + .10, z - .004), (rr + .085, z),
                        (rr - .085, z), (rr - .10, z - .004)], mat="brass", sides=72))
    for k in range(24):
        a = k / 24 * TAU
        c, s = math.cos(a), math.sin(a)
        parts.append(tube([(c * (rr - .095), s * (rr - .095), z), (c * (rr - .075), s * (rr - .075), z - .052), (c * rr, s * rr, z - .075),
                           (c * (rr + .075), s * (rr + .075), z - .052), (c * (rr + .095), s * (rr + .095), z)], .007, "brass", 6))
    for k in range(4):
        a = k / 4 * TAU + .4
        c, s = math.cos(a), math.sin(a)
        parts.append(tube([(c * .15, s * .15, -.05), (c * rr, s * rr, z + .07)], .010, "brass", 10))
        parts.append(hc.sphere(.035, (c * rr, s * rr, z + .09), mat="brass", rings=8))
        parts.append(tube([(c * rr, s * rr, z + .05), (c * .16, s * .16, z + .02)], .012, "brass", 8))
    parts.append(tube([(0, 0, -.14), (0, 0, z + .02)], .014, "brass", 10))
    parts.append(lathe([(0, z - .16), (.09, z - .12), (.17, z - .02), (.18, z + .02), (0, z + .03)], mat="window_glow", sides=40))
    parts.append(lathe([(.17, z + .01), (.2, z + .025), (.17, z + .045)], mat="brass", sides=40))
    parts.append(hc.sphere(.03, (0, 0, z - .18), mat="brass", rings=8))
    return done("chandelier_ring", parts)


def cam(dist, height, at, fov=42, side=-.6):
    return (dist * side, -dist, height), (0, 0, at), fov


def one(fn, *cams, **kw):
    return lambda: (fn(), {"camera": list(cams), **kw})


BUILDERS = {
    P + "dining_table_round": one(dining_table_round, cam(1.6, 1.6, .6), cam(.3, 2.2, .7, side=0)),
    P + "dining_table_seven": one(dining_table_seven, cam(1.9, 1.8, .6), ((0, -.4, 2.6), (0, 0, .7), 42)),
    P + "dining_chair": one(dining_chair, cam(1.4, 1.1, .45), ((1.7, .9, .9), (0, 0, .45), 42)),
    P + "chair_fallen": one(chair_fallen, cam(1.5, 1.1, .2), ((1.8, 0, .4), (0, 0, .2), 42)),
    P + "planter_tree": one(planter_tree, ((-3.4, -8.2, 3.0), (0, 0, 2.2), 42), cam(2.2, 1.9, .9)),
    P + "planter_low": one(planter_low, cam(1.6, 1.3, .5), cam(.5, 2.2, .4)),
    P + "projector": one(projector, cam(3.0, 2.0, .9), ((-2.6, 0, 1.3), (0, 0, .95), 42)),
    P + "projection_screen_frame": one(projection_screen_frame, cam(4.6, 2.0, 1.25, side=-.4), cam(1.6, 1.0, .9, side=-1.4)),
    P + "reel_rack": one(reel_rack, cam(2.9, 1.9, .8), cam(.7, 1.8, 1.2)),
    P + "bar_counter_3m": one(bar_counter_3m, cam(3.6, 2.0, 1.0, side=-.4), cam(1.6, 1.9, 1.1)),
    P + "serving_cart": one(serving_cart, cam(1.5, 1.5, .5), cam(.8, 1.5, .8)),
    P + "lamp_cart": one(lamp_cart, cam(2.0, 1.5, .6), cam(.9, 1.4, 1.05)),
    P + "washing_machine": one(washing_machine, cam(2.2, 1.6, .55), ((0, -2.6, .7), (0, 0, .55), 36)),
    P + "laundry_boiler": one(laundry_boiler, cam(3.4, 2.2, .9), cam(2.0, 1.2, .9, side=.6)),
    P + "laundry_line_4m": one(laundry_line_4m, cam(5.0, 2.0, 1.4, side=-.4), cam(2.0, 2.6, 1.9, side=-1.2)),
    P + "laundry_basket": one(laundry_basket, cam(1.1, 1.0, .3), cam(.4, 1.3, .3)),
    P + "folding_table": one(folding_table, cam(2.8, 2.0, .7), cam(.6, 2.6, .9)),
    P + "linen_shelves": one(linen_shelves, cam(3.0, 2.0, 1.1)),
    P + "lever_post": one(lever_post, cam(1.5, 1.2, .45)),
    P + "wayfinding_drum": one(wayfinding_drum, cam(3.6, 2.2, 1.35), cam(1.6, 2.5, 2.1), ((3.4, -.4, 1.8), (0, -.2, 1.35), 42)),
    P + "paper_lantern": one(paper_lantern, cam(.8, .5, .2)),
    P + "lifeboat_door": one(lifeboat_door, cam(3.2, 1.7, 1.1), ((-2.0, -1.0, 1.4), (-.4, 0, 1.1), 42)),
    P + "davit": one(davit, ((-4.6, -1.6, 1.8), (0, -.5, 1.35), 42), ((-1.6, -2.6, 1.5), (0, -.3, 1.0), 42)),
    P + "lane_partition_2m": one(lane_partition, cam(2.6, 1.8, .7), ((-2.6, -.9, 1.7), (0, 0, .7), 42)),
    P + "lane_partition_2m2": one(lambda: lane_partition("lane_partition_2m2", 2.2), cam(2.8, 1.8, .7)),
    P + "lane_partition_2m4": one(lambda: lane_partition("lane_partition_2m4", 2.4), cam(3.0, 1.8, .7)),
    P + "carpet_runner": one(carpet_runner, cam(3.4, 3.0, 0)),
    P + "muster_desk": one(muster_desk, cam(1.9, 1.9, .7), ((0, -.7, 2.4), (0, 0, .9), 42)),
    P + "cabin_desk": one(cabin_desk, cam(1.5, 1.5, .5)),
    P + "cabin_table": one(cabin_table, cam(1.8, 1.7, .5)),
    P + "cabin_berth": one(cabin_berth, cam(2.4, 1.8, .35), cam(.5, 2.8, .4)),
    P + "pedestal_stand": one(pedestal_stand, cam(1.4, 1.2, .5)),
    P + "notice_board": one(notice_board, ((-.6, -1.9, .3), (0, 0, 0), 46), ((0, -1.4, 0), (0, 0, 0), 46)),
    P + "wall_panel_poster": one(wall_panel_poster, ((-.7, -2.4, .2), (0, 0, 0), 42), ((0, -2.1, 0), (0, 0, 0), 42)),
    P + "chandelier_ring": one(chandelier_ring, ((-1.6, -2.6, -2.2), (0, 0, -.75), 46), ((0, -3.6, -.8), (0, 0, -.7), 42), floor=False),
}

if __name__ == "__main__":
    hc.main(BUILDERS)
