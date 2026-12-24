"""What chapter 5 makes the player look at: the deck viewer, three lit window bays on the liner's flank, the four who sit
at table seven, the claim belt in the customs hall, the tag on it and the lit wall behind the transfer tube.

    python tools/blend.py assets_src/blender/look.py [names...] [--preview] [--no-export]

A bay's origin is at the bottom centre of its opening, on the hull face; the opening faces -Y (engine +Z) and the room
runs 3.2 m back along +Y. The viewer across the gap looks up into these rooms, so their floors stand a little above the
sill and climb towards the back: anything lower would be hidden by the sill.
"""
import math, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import hc
import setpieces as S
from setpieces import Mesh, box, cyl, lathe, prism, text, rod, join, masks
from mathutils import Matrix, Vector

TAU = math.tau
FLOOR = .14                    # front of every bay's floor, above the sill
DEPTH = 3.2
HX, TOP = 2.17, 2.47           # inner half width and ceiling


def clean(name, parts, grime=.1, spread=.2, seed=1):
    o = join(name, parts)
    r = random.Random(seed)
    masks(o, [grime + r.random() * spread for _ in o.data.vertices])
    return o


def move(parts, at=(0, 0, 0), turn=0.0):
    """Turn parts about Z and set them down at `at`."""
    bpy.context.view_layer.update()
    m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    for p in parts:
        p.data.transform(m @ p.matrix_world)
        p.matrix_world = Matrix.Identity(4)
    return parts


def sheet(name, mat, rows, closed, grime, flip=False, smooth=80):
    """A cloth: rows of points joined into one surface with shared vertices. grime(k, i) per vertex."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in row] for row in rows]
    n = len(rows[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            f = [a[i], b[i], b[j], a[j]]
            bm.faces.new(f[::-1] if flip else f)
    o = hc.from_bmesh(bm, name, mat, smooth=smooth, recalc=False)
    masks(o, [grime(k, i) for k in range(len(rows)) for i in range(n)])
    return o


# ---------------------------------------------------------------- the deck viewer
def deck_viewer():
    """Coin-operated observation binoculars. Blender -Y is where the lenses look; the user stands at +Y."""
    PIV = 1.47
    cast, brass, steel = [], [], []
    steel += [lathe([(0, 0), (.225, 0), (.225, .02), (.19, .035), (0, .035)], mat="gun_steel", sides=28)]
    steel += [cyl(.014, .02, (.19 * math.cos(a), .19 * math.sin(a), .045), mat="brushed_steel", sides=6, bevel=0) for a in [TAU * (i + .5) / 6 for i in range(6)]]
    cast += [lathe([(0, .035), (.17, .035), (.17, .07), (.12, .12), (.085, .22), (.072, .30), (0, .30)], mat="cream_enamel", sides=28),
             lathe([(.072, .30), (.062, .34), (.056, 1.10), (.066, 1.14), (.085, 1.17), (.085, 1.22), (.06, 1.245), (.05, 1.30), (0, 1.30)], mat="cream_enamel", sides=28)]
    for k in range(8):
        a = TAU * (k + .5) / 8
        cast.append(box((.012, .02, .68), (.059 * math.cos(a), .059 * math.sin(a), .72), "cream_enamel", .005, 1, rot=(0, 0, math.degrees(a) + 90)))
    brass += [lathe([(.06, -.02), (.072, -.008), (.072, .008), (.06, .02)], (0, 0, z), mat="brass", sides=24) for z in (.345, 1.12)]
    # the fork that carries the head on its trunnions
    cast += [box((.40, .09, .05), (0, 0, 1.305), "cream_enamel", .018)]
    for s in (-1, 1):
        cast += [box((.035, .085, .20), (s * .185, 0, 1.40), "cream_enamel", .012), cyl(.05, .045, (s * .185, 0, PIV), (0, 90, 0), "cream_enamel", sides=20, bevel=.008)]
        brass.append(cyl(.026, .02, (s * .215, 0, PIV), (0, 90, 0), "brass", sides=6, bevel=0))
    # coin box and the plate, on the user's side
    cast.append(box((.15, .09, .20), (0, .085, .92), "cream_enamel", .02))
    steel += [box((.05, .012, .008), (0, .132, .975), "ink_black", .001, 1), box((.075, .012, .055), (0, .132, .87), "gun_steel", .006, 1)]
    plate = [box((.27, .018, .07), (0, .072, 1.135), "sign_dark", .005, 1), box((.285, .014, .085), (0, .067, 1.135), "brass", .006, 1),
             text("DECK VIEWER", .026, (0, .0825, 1.135), (90, 0, 180))]
    base = clean("base", cast + brass + steel + plate, .08, .2)
    # ---- the head: a heavy casting, two barrels, two eyepieces, two handles
    body = [prism(hc.rounded_rect(.31, .215, .085, 5, (0, 1.525)), .23, (0, -.005, 0), mat="cream_enamel", bevel=.022, segments=2)]
    hb, hs, glass = [], [], []
    body.append(prism(hc.rounded_rect(.22, .06, .028, 4, (0, 1.65)), .17, (0, 0, 0), mat="cream_enamel", bevel=.012, segments=1))
    for s in (-1, 1):
        x = s * .085
        body.append(lathe([(0, .10), (.082, .10), (.082, .155), (.09, .165), (.09, .205), (.078, .205), (.074, .17)], (x, 0, 1.525), (90, 0, 0), "cream_enamel", sides=28))
        hb.append(lathe([(.079, .20), (.092, .205), (.092, .225), (.076, .225)], (x, 0, 1.525), (90, 0, 0), "brass", sides=28))
        glass.append(cyl(.074, .008, (x, -.182, 1.525), (90, 0, 0), "screen_dark", sides=28, bevel=0))
        glass.append(S.hc.sphere(.07, (x, -.183, 1.525), (1, .22, 1), "glass_clear", 8))
        ex = s * .036
        hs.append(lathe([(0, .09), (.03, .09), (.03, .13), (.022, .135), (.022, .165), (0, .165)], (ex, 0, 1.50), (-90, 0, 0), "gun_steel", sides=20))
        hs.append(lathe([(.012, .165), (.027, .162), (.031, .188), (.024, .19), (.012, .172)], (ex, 0, 1.50), (-90, 0, 0), "rubber_black", sides=20))
        glass.append(cyl(.012, .004, (ex, .167, 1.50), (90, 0, 0), "screen_dark", sides=12, bevel=0))
        # side handle: a loop off the casting toward the user
        pts = [(s * .15, -.02, 1.57), (s * .205, .0, 1.575), (s * .217, .07, 1.56), (s * .217, .10, 1.50), (s * .203, .085, 1.44), (s * .15, .045, 1.445)]
        hb.append(hc.tube(pts, .012, "brass", sides=8, smooth=5))
        hs.append(rod((s * .217, .082, 1.54), (s * .212, .098, 1.465), .019, "rubber_black", 10))
    hb += [cyl(.03, .035, (0, 0, 1.695), mat="brass", sides=16, bevel=.004), S.hc.sphere(.022, (0, 0, 1.728), mat="brass", rings=8)]
    hs += [cyl(.007, .004, (x, .112, z), (90, 0, 0), "brushed_steel", sides=6, bevel=0) for x in (-.11, .11) for z in (1.45, 1.60)]
    head = join("head", body + hb + hs + glass, origin=(0, 0, PIV))
    hc.finish(head)
    hc.parent(head, base)
    return base


# ---------------------------------------------------------------- the shell of a bay
def stud(m, x, z, y, s=.03):
    c = [(x - s, y, z), (x, y, z - s), (x + s, y, z), (x, y, z + s)]
    for i in range(4):
        m.face([c[i], c[(i + 1) % 4], (x, y - .022, z)], grime=.1)


def frame():
    """A broad riveted surround with rounded corners, cream like the liner's ribs, a brass bead inside it."""
    ring, studs = Mesh(), Mesh()
    outer = hc.rounded_rect(4.78, 2.80, .36, 6, (0, 1.2))
    mid = hc.rounded_rect(4.50, 2.66, .36, 6, (0, 1.2))
    inner = hc.rounded_rect(4.20, 2.40, .30, 6, (0, 1.2))
    n = len(inner)
    at = lambda p, y: (p[0], y, p[1])
    for i in range(n):
        j = (i + 1) % n
        out = (outer[i][0], 0, outer[i][1] - 1.2)
        ring.face([at(outer[i], -.07), at(outer[j], -.07), at(mid[j], -.15), at(mid[i], -.15)], grime=.15)
        ring.face([at(mid[i], -.15), at(mid[j], -.15), at(inner[j], -.09), at(inner[i], -.09)], grime=.05)
        ring.face([at(outer[i], -.07), at(outer[j], -.07), at(outer[j], .03), at(outer[i], .03)], out, .4)
        ring.face([at(inner[i], -.09), at(inner[j], -.09), at(inner[j], .06), at(inner[i], .06)], (-out[0], 0, -out[2]), .3)
    pts = [Vector(p) for p in mid]
    length = [(pts[(i + 1) % n] - pts[i]).length for i in range(n)]
    total, k, acc = sum(length), 0, 0.0
    for i in range(48):
        want = total * i / 48
        while acc + length[k] < want:
            acc += length[k]
            k += 1
        q = pts[k].lerp(pts[(k + 1) % n], (want - acc) / max(length[k], 1e-6))
        stud(studs, q.x, q.y, -.15, .038)
    bead = hc.tube([(x, -.085, z) for x, z in inner], .018, "brass", sides=6, closed=True)
    a = ring.make("frame_ring", "cream_clean", True)
    b = studs.make("frame_rivets", "brushed_steel", True)
    masks(bead, .1)
    return join("frame", [a, b, bead])


def shell(back, side, floor="wood_walnut", rise=0.0, steps=0):
    """Floor, ceiling and three walls, closed behind the opening. steps: a floor that climbs `rise` per step."""
    parts = []
    walls = [box((2 * HX + .08, .05, TOP + .10), (0, DEPTH - .025, (TOP - .05) / 2 + .0), back, .004, 1)]
    for s in (-1, 1):
        walls.append(box((.05, DEPTH - .06, TOP + .10), (s * (HX + .025), DEPTH / 2 + .03, TOP / 2 - .03), side, .004, 1))
    walls.append(box((2 * HX + .08, DEPTH - .06, .05), (0, DEPTH / 2 + .03, TOP + .025), side, .004, 1))
    floors = []
    n = steps + 1
    for i in range(n):
        y0, y1 = .06 + (DEPTH - .1) * i / n, .06 + (DEPTH - .1) * (i + 1) / n
        z = FLOOR + rise * i
        floors.append(box((2 * HX, y1 - y0, z + .08), (0, (y0 + y1) / 2, (z - .08) / 2), floor, .006, 1))
        if steps:
            floors.append(box((2 * HX, .035, .03), (0, y0 + .015, z - .008), "brass", .006, 1))
    # ceiling ribs and corner posts give the room its depth
    for y in (.9, 1.9, 2.9):
        walls.append(box((2 * HX, .09, .09), (0, y, TOP - .04), "cream_clean", .02, 1))
    for s in (-1, 1):
        for y in (.95, 2.2):
            walls.append(box((.06, .12, TOP), (s * (HX - .02), y, TOP / 2), "cream_clean", .02, 1))
    return [clean("walls", walls, .12, .25, 2), clean("floor", floors, .1, .2, 3)]


def panelled(y, n, z0, z1, mat, mould, width=2 * HX):
    out = []
    for i in range(n):
        x = -width / 2 + width * (i + .5) / n
        w, h = width / n - .16, z1 - z0
        for dx, dz, sx, sz in ((0, h / 2, w, .045), (0, -h / 2, w, .045), (-w / 2, 0, .045, h), (w / 2, 0, .045, h)):
            out.append(box((sx, .035, sz), (x + dx, y - .017, (z0 + z1) / 2 + dz), mould, .012, 1))
        out.append(box((w - .16, .02, h - .16), (x, y - .01, (z0 + z1) / 2), mat, .008, 1))
    return out


def room(name, extra):
    e = bpy.data.objects.new("setpieces_" + name, None)
    bpy.context.scene.collection.objects.link(e)
    for k in extra:
        hc.parent(k, e)
    return e


# ---------------------------------------------------------------- arrivals
def bench(w=1.55):
    """A lounge bench facing -Y, origin on the floor under it."""
    red = [box((w, .46, .13), (0, 0, .415), "upholstery_oxblood", .045, 2)]
    red.append(box((w, .12, .34), (0, .235, .66), "upholstery_oxblood", .045, 2, rot=(-9, 0, 0)))
    frame_ = [box((w, .06, .06), (0, .05, .31), "gun_steel", .012, 1)]
    for x in (-w / 2 + .03, 0, w / 2 - .03):
        frame_ += [rod((x, -.17, .0), (x, -.10, .33), .022, "gun_steel", 8), rod((x, .24, 0), (x, .13, .33), .022, "gun_steel", 8),
                   rod((x, .17, .32), (x, .27, .66), .018, "gun_steel", 8)]
    for x in (-w / 2 - .03, w / 2 + .03):
        frame_ += [box((.055, .52, .045), (x, .01, .60), "wood_walnut", .016, 1), rod((x, -.2, .36), (x, -.2, .59), .018, "brass", 8),
                   rod((x, .2, .36), (x, .2, .59), .018, "brass", 8)]
    return red, frame_


def look_arrivals():
    reds, metal = [], []
    for row in range(3):
        z = FLOOR + .16 * row
        y = .06 + (DEPTH - .1) * (row + .42) / 3
        for x in (-1.13, 1.13):
            a, b = bench(1.55)
            reds += move(a, (x, y, z))
            metal += move(b, (x, y, z))
    wall = panelled(DEPTH - .05, 4, .35, 1.05, "panel_brown", "wood_walnut")
    wall.append(box((2 * HX, .05, .07), (0, DEPTH - .075, 1.15), "brass", .016, 1))
    # a framed panel, 2.0 x 1.4 round z 1.75, for the level's portrait board
    board = [box((2.0, .04, 1.34), (0, DEPTH - .08, 1.75), "sign_dark", .002, 1)]
    for dz in (-.70, .70):
        board.append(box((2.14, .09, .06), (0, DEPTH - .095, 1.75 + dz), "brass", .016, 1))
    for dx in (-1.035, 1.035):
        board.append(box((.07, .09, 1.34), (dx, DEPTH - .095, 1.75), "brass", .016, 1))
    gx, gy = -1.88, 1.95
    lamp = [lathe([(0, 0), (.17, 0), (.16, .03), (.04, .07), (0, .07)], (gx, gy, FLOOR + .16), mat="brass", sides=20),
            rod((gx, gy, FLOOR + .2), (gx, gy, 1.78), .025, "brass", 10), cyl(.09, .06, (gx, gy, 1.80), mat="brass", sides=16, bevel=.01)]
    globe = [hc.sphere(.17, (gx, gy, 1.98), mat="lamp_globe", rings=10)]
    case = [box((.62, .22, .42), (0, 0, .23), "leather_brown", .045, 2), box((.64, .225, .035), (0, 0, .25), "leather_black", .008, 1)]
    case += [hc.tube([(-.1, 0, .44), (-.085, 0, .53), (.085, 0, .53), (.1, 0, .44)], .02, "leather_black", sides=8, smooth=4)]
    for x in (-.29, .29):
        for z in (.05, .41):
            case.append(box((.075, .235, .075), (x, 0, z), "brass", .012, 1))
    case.append(box((.13, .006, .09), (.14, -.117, .30), "card_tag", .001, 1))
    case = move(case, (.12, .42, FLOOR - .02), 14)
    return room("look_arrivals", shell("cream_enamel", "mint_paint", "wood_walnut", .16, 2) + [frame(), clean("benches", reds, .05, .2, 4),
                clean("bench_frames", metal, .1, .2, 5), clean("wall", wall + board, .05, .12, 6), clean("lamp", lamp, .05, .2, 7),
                clean("globe", globe, 0, 0, 8), clean("case", case, .1, .2, 9)])


# ---------------------------------------------------------------- garden
TABLE = (0.0, 1.62)            # centre of the table (x, y)
DAIS = FLOOR + .04
CLOTH = DAIS + .76             # the top of the cloth: the ushers' hands rest here
SEAT = DAIS + .47              # the top of the chair seats
RADIUS = .66
CHAIR_AT = .93                 # chair centre from the table's centre
CHAIRS = (-112, -32, 32, 112)  # degrees from straight back (+Y); the front stays open


def chair_places():
    """(position, turn) of each chair; at turn 0 a sitter faces -Y."""
    out = []
    for a in CHAIRS:
        t = math.radians(a)
        out.append(((TABLE[0] + CHAIR_AT * math.sin(t), TABLE[1] + CHAIR_AT * math.cos(t), DAIS), -a))
    return out


def chair():
    """Origin on the floor under the seat's middle, sitter facing -Y. Seat y -.25..+.10, back behind y +.17."""
    h = SEAT - DAIS
    seat = [box((.46, .35, .075), (0, -.075, h - .0375), "upholstery_oxblood", .022, 2)]
    wood = [box((.48, .37, .045), (0, -.075, h - .095), "wood_walnut", .01, 1)]
    for x in (-.21, .21):
        wood += [rod((x, -.23, 0), (x, -.22, h - .1), .022, "wood_walnut", 8), rod((x, .23, 0), (x, .185, h - .05), .025, "wood_walnut", 8),
                 rod((x, .185, h - .05), (x * 1.04, .235, h + .62), .024, "wood_walnut", 8), box((.035, .14, .035), (x, .12, h - .095), "wood_walnut", .008, 1)]
    wood += [box((.52, .045, .09), (0, .232, h + .59), "wood_walnut", .02, 2), box((.42, .025, .045), (0, .215, h + .30), "wood_walnut", .008, 1)]
    seat.append(box((.34, .04, .14), (0, .225, h + .47), "upholstery_oxblood", .018, 2))
    return seat, wood


def table():
    """Round table under a white cloth that falls in folds."""
    n, rows = 72, []
    profile = [(.012, CLOTH, 0), (RADIUS * .6, CLOTH, 0), (RADIUS - .025, CLOTH, 0), (RADIUS, CLOTH - .012, 0), (RADIUS + .012, CLOTH - .05, .006),
               (RADIUS + .02, CLOTH - .14, .02), (RADIUS + .025, CLOTH - .25, .033), (RADIUS + .035, DAIS + .23, .055)]
    for r, z, fold in profile:
        rows.append([(TABLE[0] + (r + fold * math.cos(9 * TAU * i / n)) * math.cos(TAU * i / n),
                      TABLE[1] + (r + fold * math.cos(9 * TAU * i / n)) * math.sin(TAU * i / n), z) for i in range(n)])
    cloth = sheet("cloth", "cloth_white", rows, True, lambda k, i: .02 + (.14 * max(0, -math.cos(9 * TAU * i / n)) if k > 3 else 0))
    leg = [rod((TABLE[0], TABLE[1], DAIS), (TABLE[0], TABLE[1], CLOTH - .04), .06, "wood_walnut", 12),
           lathe([(0, 0), (.3, 0), (.28, .03), (.08, .09), (0, .09)], (TABLE[0], TABLE[1], DAIS), mat="wood_walnut", sides=20)]
    return cloth, leg


def look_garden():
    wall = panelled(DEPTH - .05, 3, .45, 2.3, "wood_walnut", "wood_walnut")
    wall += [box((2 * HX, .05, .06), (0, DEPTH - .07, z), "brass", .014, 1) for z in (.40, 2.36)]
    wall += [cyl(.24, .03, (0, DEPTH - .09, 1.85), (90, 0, 0), "brass", sides=28, bevel=.006), cyl(.19, .02, (0, DEPTH - .11, 1.85), (90, 0, 0), "sign_dark", sides=28, bevel=0)]
    seats, wood = [], []
    for at, turn in chair_places():
        a, b = chair()
        seats += move(a, at, turn)
        wood += move(b, at, turn)
    cloth, leg = table()
    tx, ty = TABLE
    lamp = [lathe([(0, 0), (.1, 0), (.095, .02), (.03, .05), (.018, .16), (.03, .2), (.012, .25), (0, .25)], (tx, ty, CLOTH), mat="brass", sides=20),
            rod((tx, ty, CLOTH + .24), (tx, ty, CLOTH + .36), .008, "brass", 8)]
    shade = [lathe([(.15, 0), (.14, .012), (.075, .14), (.055, .15), (0, .15)], (tx, ty, CLOTH + .31), mat="lamp_globe", sides=24)]
    trim = [lathe([(.148, -.006), (.156, .004), (.146, .016)], (tx, ty, CLOTH + .31), mat="brass", sides=24),
            hc.sphere(.018, (tx, ty, CLOTH + .475), mat="brass", rings=6)]
    r = random.Random(8)
    tubs, leaves = [], Mesh()
    for s in (-1, 1):
        x, y = s * 1.76, 2.35
        tubs += [lathe([(0, 0), (.2, 0), (.27, .42), (.29, .44), (.29, .48), (.24, .48), (.23, .44), (0, .44)], (x, y, DAIS), mat="mint_paint", sides=16),
                 lathe([(.235, -.02), (.27, 0), (.235, .02)], (x, y, DAIS + .26), mat="brass", sides=16),
                 rod((x, y, DAIS + .4), (x + s * -.02, y, 1.42), .04, "bark", 8)]
        for dx, dz in ((-.18, 1.45), (.16, 1.62)):
            tubs.append(rod((x, y, 1.1), (x + dx * -s, y - .05, dz), .022, "bark", 6))
        # a crown of broad leaves in three clumps
        for cx, cy, cz, rad, n in ((x, y, 1.78, .36, 130), (x - s * .16, y - .1, 1.45, .25, 70), (x + s * .04, y, 2.12, .24, 70)):
            for i in range(n):
                while True:
                    d = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)))
                    if d.length <= 1:
                        break
                c = Vector((cx, cy, cz)) + d * rad
                c.x = max(-HX + .06, min(HX - .06, c.x))
                a = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-.6, .6))).normalized() * .085
                b = a.orthogonal().normalized() * .04
                leaves.face([c + a, c + b, c - a, c - b], (0, -1, .6), r.uniform(0, .4))
    crown = leaves.make("leaves", "leaf", True, smooth=0)
    floor_ = [box((3.0, 2.3, .04), (0, 1.66, FLOOR + .02), "carpet_oxblood", .012, 1)]
    number = [box((.20, .012, .15), (tx, ty - .50, CLOTH + .075), "card_cream", .002, 1),
              text("7", .085, (tx, ty - .508, CLOTH + .075), (90, 0, 0), "ink_black", depth=.003),
              box((.22, .07, .012), (tx, ty - .50, CLOTH + .006), "brass", .003, 1)]
    return room("look_garden", shell("wood_walnut", "wood_walnut", "wood_walnut") + [frame(), clean("wall", wall, .05, .15, 2),
                clean("chair_seats", seats, .05, .15, 3), clean("chair_wood", wood, .05, .2, 4), join("cloth", [cloth]),
                clean("table_leg", leg, .1, .2, 5), clean("lamp", lamp + trim, .05, .15, 6), clean("shade", shade, 0, 0, 7),
                clean("trees", tubs, .1, .25, 8), join("leaves", [crown]), clean("carpet", floor_, .1, .25, 9),
                clean("table_number", number, .03, .08, 10)])


# ---------------------------------------------------------------- muster
def folding_seat():
    """Slatted folding chair facing -Y, origin on the floor."""
    steel, wood = [], []
    for x in (-.2, .2):
        steel += [rod((x, -.2, 0), (x, .14, .46), .018, "gun_steel", 5), rod((x, .2, 0), (x, -.16, .46), .018, "gun_steel", 5),
                  rod((x, .14, .46), (x, .22, .84), .018, "gun_steel", 5)]
    for y, z in ((-.2, .02), (.2, .02), (-.03, .23)):
        steel.append(rod((-.2, y, z), (.2, y, z), .012, "gun_steel", 4))
    for y in (-.14, -.05, .04, .13):
        wood.append(box((.44, .075, .025), (0, y, .465), "wood_light", 0, 1))
    for z in (.68, .80):
        wood.append(box((.44, .025, .085), (0, .185 + (z - .68) * .22, z), "wood_light", 0, 1, rot=(-12, 0, 0)))
    return steel, wood


def blanket(seed):
    """Left on a chair: over the back, across the seat and hanging off the front."""
    r = random.Random(seed)
    path = [(.30, .46), (.265, .70), (.215, .865), (.17, .875), (.14, .72), (.11, .50), (-.02, .492), (-.175, .49), (-.215, .46), (-.235, .30), (-.245, .14)]
    skew = r.uniform(-.05, .05)
    xs = [-.2 + .4 * i / 6 for i in range(7)]
    rows = [[(x + skew * k / 10, y + (.014 * math.sin(i * 2.1 + seed + k * .7) if k in (0, 1, 9, 10) else 0),
              z + (.012 * math.sin(i * 1.7 + seed) if 5 <= k <= 7 and i % 2 else 0) + (r.uniform(-.03, .03) if k in (0, 10) else 0))
             for i, x in enumerate(xs)] for k, (y, z) in enumerate(path)]
    fold = lambda k, i: .08 + .14 * (i % 2)
    under = [[(x, y - .004, z - .004) for x, y, z in row] for row in rows]
    return [sheet("blanket", "cloth_blanket", rows, False, fold, flip=False), sheet("blanket_under", "cloth_blanket", under, False, fold, flip=True)]


def lantern():
    """A hand lantern standing on the origin, .36 tall with its handle."""
    metal = [lathe([(0, 0), (.095, 0), (.095, .045), (.07, .065), (0, .065)], mat="red_paint", sides=16),
             lathe([(0, .235), (.075, .235), (.09, .25), (.04, .29), (0, .29)], mat="red_paint", sides=16)]
    for k in range(4):
        a = TAU * (k + .5) / 4
        metal.append(rod((.072 * math.cos(a), .072 * math.sin(a), .05), (.072 * math.cos(a), .072 * math.sin(a), .25), .007, "gun_steel", 6))
    metal.append(hc.tube([(-.07, 0, .25), (-.085, 0, .33), (0, 0, .38), (.085, 0, .33), (.07, 0, .25)], .008, "gun_steel", sides=6, smooth=4))
    glow = [lathe([(.001, .065), (.045, .075), (.058, .14), (.045, .215), (.001, .235)], mat="lamp_amber", sides=14)]
    return metal, glow


def look_muster():
    steel, wood, cloths, metal, glows = [], [], [], [], []
    r = random.Random(31)
    for row in range(3):
        z = FLOOR + .16 * row
        y = .06 + (DEPTH - .1) * (row + .5) / 3
        for i, x in enumerate((-1.62, -1.06, -.50, .50, 1.06, 1.62)):
            turn, dx, dy = r.uniform(-9, 9), r.uniform(-.03, .03), r.uniform(-.05, .05)
            a, b = folding_seat()
            steel += move(a, (x + dx, y + dy, z), turn)
            wood += move(b, (x + dx, y + dy, z), turn)
            if (row, i) in ((0, 1), (0, 4), (1, 3), (2, 0), (2, 5)):
                c = blanket(row * 7 + i)
                cloths += move(c, (x + dx, y + dy, z), turn)
    for at, turn, down in (((-.02, .40, FLOOR), 20, False), ((1.68, .36, FLOOR), -30, False), ((-1.80, .23, FLOOR), 6, True)):
        a, g = lantern()
        if down:            # knocked over, resting on its base rim and its cap
            bpy.context.view_layer.update()
            m = Matrix.Translation((0, 0, .095)) @ Matrix.Rotation(math.radians(91.5), 4, "Y")
            for p in a + g:
                p.data.transform(m @ p.matrix_world)
                p.matrix_world = Matrix.Identity(4)
        metal += move(a, at, turn)
        glows += move(g, at, turn)
    # the number painted on the back wall, high enough to clear the rows
    y = DEPTH - .06
    paint = [text("7", .82, (0, y - .002, 1.82), (90, 0, 0), "sign_red", depth=.004), text("MUSTER STATION", .13, (0, y - .002, 2.32), (90, 0, 0), "ink_black", depth=.004)]
    paint += [box((1.5, .008, .045), (0, y, z), "sign_red", .001, 1) for z in (1.30, 2.20)]
    paint += [box((.045, .008, .94), (x, y, 1.75), "sign_red", .001, 1) for x in (-.75, .75)]
    dado = [box((2 * HX, .02, .55), (0, DEPTH - .055, .55), "service_green", .004, 1)]
    for s in (-1, 1):       # life vests on a rail down the side walls
        dado.append(rod((s * (HX - .06), .5, 1.75), (s * (HX - .06), 2.9, 1.75), .022, "brass", 8))
        for yy in (.8, 1.45, 2.1, 2.75):
            dado += [box((.11, .34, .42), (s * (HX - .09), yy, 1.48), "orange_paint", .05, 2), box((.115, .05, .44), (s * (HX - .092), yy, 1.48), "cloth_canvas", .008, 1)]
    return room("look_muster", shell("cream_clean", "cream_enamel", "rubber_floor", .16, 2) + [frame(), clean("seat_frames", steel, .1, .2, 4),
                clean("seat_slats", wood, .1, .2, 5), clean("blankets", cloths, .05, .15, 6), clean("lanterns", metal, .1, .2, 7),
                clean("lantern_glow", glows, 0, 0, 8), clean("paint", paint, .05, .1, 9), clean("dado", dado, .1, .25, 10)])


# ---------------------------------------------------------------- the four at table seven
def borrowed(file, **swaps):
    """Another script's parts, without running its build. swaps: (old, new) pieces of its source to change first."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), file)
    src = open(path, encoding="utf8").read()
    src = src[:src.rindex("\nif __name__ ==")]
    for old, new in swaps.values():
        assert old in src, old
        src = src.replace(old, new)
    ns = {"__name__": file[:-3] + "_parts", "__file__": path}
    exec(compile(src, file, "exec"), ns)
    return ns


def coat_of(mat, profile):
    """A garment as rings (z, half width, half depth), round the sitter's spine."""
    n = 20
    rows = [[(w * math.cos(TAU * i / n), d * math.sin(TAU * i / n), z) for i in range(n)] for z, w, d in profile]
    return sheet("coat", mat, rows, True, lambda k, i: .08 + .1 * (i % 3 == 0), smooth=60)


def mask_head(porter, height, pitch=7):
    """The Porter's ivory face on its bare skull, `height` tall, its centre at the origin, looking along -Y, chin down."""
    parts = porter["head_parts"]()
    bpy.context.view_layer.update()
    k = height / porter["HL"]
    m = Matrix.Rotation(math.radians(pitch), 4, "X") @ Matrix.Diagonal((k * 1.08, k, k, 1))
    for p in parts:
        p.data.transform(m @ p.matrix_world)
        p.matrix_world = Matrix.Identity(4)
    return parts


def diner(coat, leg, k, boost, hands, head, dress=False):
    """One of the ship's service frames in a passenger's clothes. Origin on the chair's seat, facing -Y.
    k: the body's size; boost: the cushion under a small one; hands: (x, y, z) of the wrists; head: the face's height."""
    z = lambda v: boost + k * v
    steel, brass, parts = [], [], []
    steel.append(box((.30 * k, .22, .07), (0, -.02, boost + .045), "gun_steel", .012, 1))
    if boost:
        parts.append(box((.34, .34, boost), (0, -.07, boost / 2), "cloth_blanket", .03, 2))
    # the spine shows between the clothes and the hips
    steel.append(rod((0, .02, boost + .07), (0, .02, z(.56)), .022 * k, "dark_steel", 8))
    brass += [lathe([(.026 * k, -.008), (.042 * k, 0), (.026 * k, .008)], (0, .02, z(v)), mat="brass", sides=12) for v in (.10, .135)]
    for s in (-1, 1):
        knee = (s * .11 * k, -.36 * k, boost + .07)
        foot = (s * .11 * k, -.40 * k, -.44 + boost * 1.6)
        parts.append(rod((s * .09 * k, -.02, boost + .065), knee, .058 * k, leg, 10))
        steel += [rod(knee, foot, .017, "dark_steel", 6), hc.sphere(.038 * k, knee, mat="gun_steel", rings=6)]
        parts.append(box((.085 * k, .17 * k, .065), (foot[0], foot[1] - .035, foot[2]), "leather_black", .025, 2))
    body = [(.15, .15, .10), (.25, .14, .095), (.37, .16, .11), (.46, .185, .11), (.53, .15, .09), (.565, .055, .05)]
    if dress:
        body = [(.06, .22, .19), (.17, .14, .11)] + body[1:]
    parts.append(coat_of(coat, [(z(v), k * w, k * d) for v, w, d in body]))
    parts.append(lathe([(.045 * k, z(.55)), (.07 * k, z(.56)), (.05 * k, z(.60))], (0, 0, 0), mat="cloth_shirt", sides=16))
    for s, wrist in zip((-1, 1), hands):
        shoulder = (s * .19 * k, 0, z(.47))
        elbow = (s * .25 * k, -.09, (z(.47) + wrist[2]) / 2 - .04)
        w = Vector(wrist)
        d = (w - Vector(elbow)).normalized()
        brass.append(hc.sphere(.05 * k, shoulder, mat="brass", rings=8))
        parts.append(rod(shoulder, elbow, .045 * k, coat, 10))
        steel += [hc.sphere(.034 * k, elbow, mat="gun_steel", rings=6)]
        # past the sleeve the forearm is two bare rods
        steel += [rod((elbow[0] + dx, elbow[1], elbow[2]), (w.x + dx, w.y, w.z), .009, "brushed_steel", 6) for dx in (-.014, .014)]
        brass.append(rod(w - d * .012, w + d * .012, .032 * k, "brass", 12))
        parts.append(box((.055 * k, .10 * k, .034), w + Vector((0, -.055 * k, -.006)), "cloth_white", .013, 2))
    neck = z(.57)
    steel += [rod((0, .02, z(.55)), (0, .02, neck + head * .25), .02 * k, "dark_steel", 8),
              hc.tube([(.05 * k, .03, z(.53)), (.055 * k, .05, neck), (.02, .05, neck + head * .3)], .008, "cable_black", 5, smooth=3)]
    brass.append(lathe([(.022 * k, -.012), (.036 * k, 0), (.022 * k, .012)], (0, .02, neck + .02), mat="brass", sides=12))
    return steel + brass + parts


def brimmed(z, r, mat, tall, brim):
    """A hat for a mask of half width r whose brow is at z."""
    return [lathe([(0, z + tall), (r * .7, z + tall - .006), (r * .92, z + tall * .5), (r, z), (r + brim, z - .008), (r + brim, z), (r * .96, z + .012)],
                  (0, .02, 0), mat=mat, sides=24),
            lathe([(r + .001, z + .012), (r + .004, z + .024), (r * .97, z + .036)], (0, .02, 0), mat="gold_trim", sides=24)]


def cup(at):
    x, y, z = at
    return [lathe([(0, 0), (.026, 0), (.038, .065), (.031, .065), (.022, .012), (0, .012)], (x, y, z), mat="porcelain", sides=14),
            hc.tube([(x + .032, y, z + .052), (x + .058, y, z + .036), (x + .028, y, z + .018)], .007, "porcelain", 6, smooth=3)]


def yellow_case(at, turn):
    """The child's yellow case, stood on the carpet beside its chair."""
    parts = [box((.36, .15, .40), (0, 0, .215), "yellow_paint", .035, 3),
             box((.366, .156, .018), (0, 0, .30), "leather_brown", .004, 1),
             hc.tube([(-.07, 0, .41), (-.06, 0, .465), (.06, 0, .465), (.07, 0, .41)], .013, "leather_brown", 8, smooth=4),
             box((.06, .02, .05), (0, -.083, .30), "brass", .006, 1)]
    parts += [box((.035, .12, .03), (x, 0, .015), "brass", .008, 1) for x in (-.14, .14)]
    bpy.context.view_layer.update()
    move(parts, at, turn)
    return join("case", parts)


def look_seated():
    """A father, a mother, a second woman and a child at table seven: service frames in passengers' clothes under ivory
    masks. They keep the manners of dinner. The child's head is its own node and faces the back until it is turned."""
    porter = borrowed("porter.py")
    top = CLOTH - SEAT + .03                                   # where a wrist rests, above the cloth
    rest = lambda y=-.30: ((-.15, y, top), (.15, y, top))
    # chair index, coat, trousers, size, cushion, wrists, mask height, facing (engine yaw in the bay), dress
    cast = [
        (1, "cloth_navy", "cloth_dark", 1.0, 0.0, rest(), .32, 28, False),
        (2, "cloth_teal", "cloth_dark", .96, 0.0, ((-.15, -.30, top), (.10, -.22, .56)), .30, -30, True),
        (3, "cloth_canvas", "cloth_dark", .94, 0.0, rest(), .30, -55, True),
        (0, "cloth_scarf", "cloth_navy", .58, .07, ((-.11, -.29, top), (.11, -.29, top)), .215, 112, False),
    ]
    places = chair_places()
    figures, turning = [], None
    for i, (chair_, coat, leg, k, boost, hands, face, yaw, dress) in enumerate(cast):
        at, turn = places[chair_]
        seat = Vector((at[0], at[1], SEAT))
        bpy.context.view_layer.update()
        body = diner(coat, leg, k, boost, hands, face, dress)
        neck = boost + k * .57
        worn = []
        if i == 0:      # a shirt front, a tie and a trilby
            body += [prism([(-.065, neck - .03), (.065, neck - .03), (0, neck - .25)], .016, (0, -.105, 0), mat="cloth_shirt", bevel=.002),
                     prism([(-.018, neck - .035), (.018, neck - .035), (.03, neck - .21), (0, neck - .245), (-.03, neck - .21)], .012, (0, -.118, 0), mat="cloth_scarf", bevel=.002)]
            worn = brimmed(face * .36, face * .30, "cloth_dark", .10, .05)
        elif i == 1:    # a scarf at the throat, a cloche, a cup at her mouth
            body += [lathe([(.04, neck - .06), (.085, neck - .03), (.045, neck + .01)], (0, -.005, 0), mat="cloth_scarf", sides=18)]
            body += cup((hands[1][0] - .01, hands[1][1] - .09, hands[1][2] - .02))
            worn = brimmed(face * .34, face * .31, "cloth_scarf", .11, .018)
        elif i == 2:    # pearls and a pillbox
            body += [hc.sphere(.013, (.075 * math.cos(a), .06 * math.sin(a) - .02, neck - .03 + .03 * math.sin(a)), mat="porcelain", rings=5)
                     for a in [math.pi + math.pi * n / 10 for n in range(11)]]
            worn = brimmed(face * .42, face * .24, "cloth_teal", .06, .004)
        else:           # a school cap
            worn = brimmed(face * .36, face * .31, "cloth_navy", .075, .006)
            worn.append(box((face * .42, .09, .012), (0, -face * .36, face * .37), "cloth_navy", .005, 1))
        if i < 2:
            body += cup((.20, -.40, CLOTH - SEAT))
        bpy.context.view_layer.update()
        move(body, (at[0], at[1], SEAT), turn)
        head = mask_head(porter, face) + worn
        pivot = seat + Vector((0, 0, neck))
        pivot += Matrix.Rotation(math.radians(turn), 3, "Z") @ Vector((0, .02, 0))
        lift = Vector((0, -.02, face * .5 + .02))
        if i < 3:
            move(head, lift)
            move(head, pivot, yaw)
            figures.append(join(f"diner_{i + 1}", body + head))
            continue
        figures.append(join(f"diner_{i + 1}", body))
        move(head, lift)
        turning = join("turn_head", head)
        turning.location = pivot
        turning.rotation_euler = (0, 0, math.radians(yaw))
    case = yellow_case((-1.28, 1.14, DAIS), -14)
    bpy.context.view_layer.update()
    for f in figures + [turning, case]:
        hc.finish(f, ao_dist=.25)
    return room("look_seated", figures + [turning, case])


# ---------------------------------------------------------------- the customs hall's claim belt, and the tag
def customs_belt():
    """A short oval of the Gate 12 carousel's own belt, its west end under a hood that the cases come out of."""
    ns = borrowed("carousel.py",
                  lip=('wall = hc.sweep(pts, prof, "brushed_steel", closed=False', 'wall = hc.sweep(pts, prof, "brushed_steel", closed=True'),
                  kick=('"dark_steel", closed=False, up=(0, 0, 1), smooth=0, name="kick")', '"dark_steel", closed=True, up=(0, 0, 1), smooth=0, name="kick")'),
                  slats=("n = 74;", "n = 38;"))
    ns.update(H=1.0, R_ISLAND=.35, R_BELT=.90, R_LIP=1.50, R_OUT=1.55, MOUTH_HALF=0.0)
    ns["write_path_json"] = lambda pts: None
    island = lambda: [ns["plate"]("island", "dark_steel", ns["stadium"](.35, 14, .4), .55, .70, .012, .2, .7),
                      ns["plate"]("crown", "dark_enamel", ns["stadium"](.2, 12, .4), .70, .75, .012, .3, .8)]
    ns["island"] = island
    belt = ns["carousel"]()
    front = -1.1                                   # the hood's face, west of the straight run
    shell_, trim, strips = [], [], []
    for y0, y1, z0 in ((-1.6, -1.44, .80), (-.42, .42, .76), (1.44, 1.6, .80), (-1.44, -.42, 1.32), (.42, 1.44, 1.32)):
        shell_.append(box((.06, y1 - y0, 1.56 - z0), (front - .03, (y0 + y1) / 2, (z0 + 1.56) / 2), "cream_enamel", .012, 1))
    shell_.append(box((1.55, 3.2, .07), (front - .775, 0, 1.59), "cream_enamel", .02, 1))
    for y in (-1.56, 1.56):
        shell_.append(box((1.49, .07, .76), (front - .775, y, 1.18), "cream_enamel", .012, 1))
    shell_.append(box((.07, 3.19, .76), (front - 1.52, 0, 1.18), "cream_enamel", .012, 1))
    trim.append(box((.03, 3.24, .05), (front + .008, 0, 1.555), "brass", .01, 1))
    for y in (-.93, .93):
        trim.append(box((.03, 1.06, .045), (front + .008, y, 1.345), "brass", .01, 1))
        for i in range(8):
            strips.append(box((.008, .115, .085), (front - .02, y - .445 + i * .127, 1.278), "curtain_rubber", .002, 1))
    hood = clean("hood", shell_ + trim + strips, .08, .2, 4)
    hc.finish(hood, ao_dist=.3)
    return room("customs_belt", [belt, hood])


def jo_tag():
    """A card tag standing on a case, leaning back to be read from above. Origin at its foot; it faces -Y."""
    lean = Matrix.Rotation(math.radians(-28), 4, "X")
    card = [prism([(-.15, .012), (.15, .012), (.15, .15), (.115, .17), (-.115, .17), (-.15, .15)], .008, mat="card_cream", bevel=.002),
            text("JO MERCER", .034, (0, -.0055, .095), (90, 0, 0), "ink_black", depth=.003),
            box((.25, .003, .006), (0, -.0045, .055), "flare_red", .001, 1), box((.25, .003, .006), (0, -.0045, .135), "flare_red", .001, 1),
            lathe([(.007, -.006), (.014, 0), (.007, .006)], (0, 0, .157), (90, 0, 0), "brass", sides=12)]
    bpy.context.view_layer.update()
    for p in card:
        p.data.transform(lean @ p.matrix_world)
        p.matrix_world = Matrix.Identity(4)
    top = lean @ Vector((0, 0, .157))
    card.append(hc.tube([top, (.07, top.y + .03, .08), (.13, .02, .004), (.17, .05, .002)], .004, "rope", 6, smooth=4))
    tag = clean("tag", card, .03, .08, 3)
    return room("jo_tag", [tag])


def tube_backlight():
    """The warm wall behind one 10 m length of the transfer tube, on its far (+X) side; the tube's own origin."""
    glow = [box((.03, 9.96, 2.55), (1.78, 0, 1.425), "window_glow", .002, 1)]
    rails = [box((.09, 10, .09), (1.78, 0, z), "dark_steel", .015, 1) for z in (.105, 2.745)]
    return room("tube_backlight", [clean("panel", glow, 0, 0, 1), clean("rails", rails, .1, .2, 2)])


# ---------------------------------------------------------------- build
def bay_lights(power=28):
    """Only for the previews: the level lights these rooms."""
    out = []
    for x, y, z, p in ((-1.0, .9, 2.25, power), (1.1, 2.2, 2.25, power * .7)):
        l = bpy.data.lights.new("pv_room", "POINT")
        l.energy, l.color, l.shadow_soft_size = p, (1, .72, .45), .15
        o = bpy.data.objects.new("pv_room", l)
        bpy.context.scene.collection.objects.link(o)
        o.location = (x, y, z)
        out.append(o)
    return out


SEAT_CAMERAS = [((0, -16, 1.2), (0, .5, 1.2), 12), ((0, -15.2, -3.6), (0, .5, 1.1), 12), ((-2.0, -1.0, 2.1), (0, 1.6, .75), 52), ((1.55, 1.2, 1.55), (-.3, 1.9, .75), 62)]
BAY_CAMERAS = [((0, -16, 1.2), (0, .5, 1.2), 12), ((0, -15.2, -3.6), (0, .5, 1.1), 12), ((0, -19, -3.5), (0, .5, 1.2), 16), ((-1.6, -5.5, .9), (0, 1.2, 1.1), 50)]

BUILDERS = {"props/deck_viewer": deck_viewer, "setpieces/look_arrivals": look_arrivals, "setpieces/look_garden": look_garden,
            "setpieces/look_muster": look_muster, "setpieces/look_seated": look_seated, "setpieces/customs_belt": customs_belt,
            "setpieces/jo_tag": jo_tag, "setpieces/tube_backlight": tube_backlight}


def main():
    want = [a for a in hc.ARGS if not a.startswith("--")]
    for name, fn in BUILDERS.items():
        if want and not any(name.startswith(w) for w in want):
            continue
        hc.reset()
        random.seed(name)
        r = fn()
        if "--no-export" not in hc.ARGS:
            hc.export(name, r)
        if "--preview" not in hc.ARGS:
            continue
        if name == "setpieces/customs_belt":
            hc.preview(name, r, camera=[((3.5, -4.5, 2.4), (0, 0, .7), 45), ((0, -.001, 7), (0, 0, 0), 45)])
            continue
        if name == "setpieces/jo_tag":
            hc.preview(name, r, camera=[((0, -.8, .45), (0, 0, .1), 32), ((.5, -.6, .3), (0, 0, .1), 36)])
            continue
        if name == "setpieces/tube_backlight":
            continue
        if name.startswith("props/"):
            hc.preview(name, r, camera=[((-1.3, 1.9, 1.7), (0, 0, .95), 40), ((1.2, -2.1, 1.6), (0, 0, .95), 40), ((0, 1.1, 1.62), (0, 0, 1.45), 36), ((0, 16, 1.6), (0, 0, 1.0), 12)])
            continue
        shown = [r]
        if name == "setpieces/look_seated":          # seen where they sit
            shown.append(look_garden())
        hc.preview(name, shown + bay_lights(), camera=SEAT_CAMERAS if name == "setpieces/look_seated" else BAY_CAMERAS, size=(1200, 800), floor=False)


if __name__ == "__main__":
    main()
