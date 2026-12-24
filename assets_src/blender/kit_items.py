"""Loose items, the aluminium field kit case (reference 02) and the amber technical drawings of the three weapons.

    python tools/blend.py assets_src/blender/kit_items.py [items/ kit/ drawings] [--preview]

Items are authored at the size they lie in the tray, centred on the origin with their lowest point on z = 0. Ammunition is
authored for flight: the bolt's tip points to -Y (forward). Everything else reads as in reference 02 seen from above with
the case front toward -Y: the tank stands along Y with its valve toward +Y, the flare shell has its brass toward -Y, the
tag's rope loop is at -X.

The case: origin on the floor under the body centre, front (latches, handle) toward -Y, lid authored closed. The lid
opens by turning it about -X (negative angle round X), a latch by turning it about +X. Every case socket has +Z out of its
surface and +Y up the page as the player reads it with the lid laid fully back.

`drawings` writes assets/data/drawings/<weapon>.json and draws each to evidence/previews/drawing_<weapon>.png.
"""
import json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree
import hc
import weapons as W
from weapons import cyl, guard, root, screw, screws

XR90 = (90, 0, 0)


def slab(pts, z0, z1, mat, bevel=.003, seg=2, holes=()):
    """Outline in plan [(x, y)] extruded from z0 to z1."""
    o = hc.prism([(x, -y) for x, y in pts], z1 - z0, (0, 0, (z0 + z1) / 2), XR90, mat, bevel, seg, holes=[[(x, -y) for x, y in h] for h in holes])
    return o


def rr(w, h, r, x=0, y=0, n=6): return hc.rounded_rect(w, h, r, n, (x, y))


def turned_y(profile, z, mat, x=0.0, sides=24):
    """Lathe lying along +Y: profile [(y, radius)]."""
    return hc.lathe(guard([(r, y) for y, r in profile], .001), (x, 0, z), (-90, 0, 0), mat, sides)


def lettering(*a, **k):
    """hc.text lying flat, without its hidden underside and with straighter curves."""
    o = hc.text(*a, **k); bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -.9], context="FACES")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(14), verts=bm.verts, edges=bm.edges); bm.to_mesh(o.data); bm.free(); return o


# ---------------------------------------------------------------- items
def bolt():
    """Pin bolt: slotted driving head, collar, shank and point. Tip toward -Y."""
    R = .0128
    prof = [(.0375, 0), (.0375, .0092), (.0355, .0118), (.0335, .0118), (.0325, R), (.0235, R), (.0225, .0112), (.0205, .0112), (.0195, .0092), (.0115, .0092), (.0105, .0068), (-.0255, .0068), (-.0268, .0060), (-.0375, 0)]
    b = [hc.lathe([(r, -y) for y, r in prof], (0, 0, R), XR90, "brushed_steel", 16)]
    for i in range(6):
        k = hc.box((.0056, .0064, .0008), (0, .0280, R * 1.985), mat="ink_black", bevel=0)
        k.data.transform(Matrix.Translation((0, 0, R)) @ Matrix.Rotation(i * math.tau / 6, 4, "Y") @ Matrix.Translation((0, 0, -R))); b.append(k)
    return root("bolt", b)


def flare_shell():
    R = .0100
    b = [hc.lathe([(0, -.0300), (.0098, -.0300), (.0108, -.0292), (.0108, -.0270), (.0100, -.0262), (.0100, -.0090), (.0096, -.0086), (0, -.0086)], (0, 0, .0108), (-90, 0, 0), "brass", 20)]
    b.append(hc.lathe(guard([(0, -.0090), (R * .96, -.0090), (R * .985, -.0078), (R * .985, .0278), (R * .90, .0300), (R * .55, .0300), (R * .45, .0288), (0, .0288)], .0008), (0, 0, .0108), (-90, 0, 0), "flare_red", 20))
    b.append(turned_y([(-.0130, .01025), (-.0122, .0105), (-.0112, .01025)], .0108, "brass", sides=16))
    b.append(hc.cyl(.0032, .0008, (0, -.0302, .0108), XR90, "gun_steel", 0, 12))
    return root("flare_shell", b)


def medkit():
    w, d = .146, .086
    b = [slab(rr(w, d, .014), 0, .024, "cream_enamel", .0035)]
    b.append(slab(rr(w - .003, d - .003, .013), .024, .027, "gun_steel", .0006, 1))
    b.append(slab(rr(w, d, .014), .027, .042, "cream_enamel", .0045, 3))
    b.append(hc.tube([(x, y, .0272) for x, y in rr(w, d, .014)], .0017, "brass", 6, closed=True))
    b.append(hc.tube([(x, y, .0400) for x, y in rr(w - .008, d - .008, .011)], .0012, "brass", 6, closed=True))
    b.append(slab(rr(w - .016, d - .016, .008), .040, .0432, "cream_clean", .0012))
    s, a = .019, .0064
    b.append(slab([(-a, s), (a, s), (a, a), (s, a), (s, -a), (a, -a), (a, -s), (-a, -s), (-a, -a), (-s, -a), (-s, a), (-a, a)], .0430, .0441, "sign_red", .0003, 1))
    for x in (-.043, .043):
        b.append(hc.cyl(.0035, .022, (x, d / 2 + .001, .027), (0, 90, 0), "brass", .0008, 12))
        b.append(hc.box((.022, .003, .016), (x, d / 2 - .0002, .027), mat="brass", bevel=.0008))
    # front latch and side clips
    b.append(hc.box((.028, .004, .022), (0, -d / 2 - .0012, .024), mat="gun_steel", bevel=.0012))
    b.append(hc.tube([(-.010, -d / 2 - .0035, .030), (-.010, -d / 2 - .0045, .012), (.010, -d / 2 - .0045, .012), (.010, -d / 2 - .0035, .030)], .0018, "brushed_steel", 8))
    b.append(hc.box((.017, .005, .007), (0, -d / 2 - .004, .031), mat="brushed_steel", bevel=.0015))
    for x in (-1, 1): b.append(hc.box((.0035, .040, .006), (x * (w / 2 + .001), 0, .026), mat="brass", bevel=.001))
    b.append(screws([(x, y, .0431) for x in (-.056, .056) for y in (-.026, .026)], (0, 0, 1), .0022, .001))
    return root("medkit", b)


def o2_tank():
    R = .034; z = R
    b = [turned_y([(-.078, 0), (-.078, .027), (-.075, .032), (-.070, R), (.030, R), (.040, .031), (.047, .024), (.050, .015), (.050, 0)], z, "blue_paint", sides=32)]
    for y in (-.056, -.045): b.append(turned_y([(y, R - .0002), (y + .0005, R + .0005), (y + .0065, R + .0005), (y + .007, R - .0002)], z, "sign_paint", sides=32))
    b.append(turned_y([(-.071, R - .001), (-.0705, R + .0008), (-.0685, R + .0008), (-.068, R - .001)], z, "gun_steel", sides=28))
    # neck, valve block, handwheel, outlet and gauge
    b.append(turned_y([(.048, .016), (.050, .0165), (.055, .0165), (.056, .010), (.061, .010), (.062, 0)], z, "brushed_steel"))
    b.append(hc.box((.022, .016, .020), (0, .068, z), mat="brushed_steel", bevel=.003, segments=1))
    b.append(turned_y([(.075, .006), (.079, .006), (.079, .0125), (.0805, .0135), (.0835, .0135), (.085, .0115), (.085, 0)], z, "gun_steel"))
    for i in range(8):
        a = i * math.tau / 8; b.append(hc.box((.003, .0055, .003), (.0135 * math.cos(a), .0818, z + .0135 * math.sin(a)), (0, -math.degrees(a), 0), "gun_steel", .0006, 1))
    b.append(hc.cyl(.0062, .012, (-.015, .068, z), (0, 90, 0), "brass", .001, 6))
    b.append(hc.cyl(.0045, .012, (.014, .068, z), (0, 90, 0), "brushed_steel", .001, 12))
    g = (.031, .066, z + .004)
    b.append(hc.lathe(guard([(0, -.007), (.0125, -.007), (.0145, -.005), (.0145, .006), (.0132, .0075), (.0120, .0060), (0, .0060)], .001), g, mat="brass", sides=28))
    b.append(hc.cyl(.0118, .0008, (g[0], g[1], g[2] + .0064), mat="card_cream", bevel=0, sides=28))
    for i in range(7):
        a = math.radians(225 - i * 45); b.append(hc.box((.0028, .0008, .0004), (g[0] + .0088 * math.cos(a), g[1] + .0088 * math.sin(a), g[2] + .0070), (0, 0, math.degrees(a)), "ink_black", 0))
    b.append(hc.box((.011, .0011, .0006), (g[0] - .0026, g[1] - .0026, g[2] + .0075), (0, 0, 45), "ink_black", 0))
    b.append(hc.cyl(.0016, .0016, (g[0], g[1], g[2] + .0076), mat="brass", bevel=0, sides=8))
    b.append(wrap(lettering("O", .026, (-.0035, 0, 0), (0, 0, 0), "sign_paint", "ui.ttf", .0006), R, z, .006))
    b.append(wrap(lettering("2", .014, (.0115, -.008, 0), (0, 0, 0), "sign_paint", "ui.ttf", .0006), R, z, .006))
    return root("o2_tank", b)


def wrap(o, r, axis_z, y):
    """Bend flat lettering (lying in XY) round a cylinder of radius r that lies along Y."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    for _ in range(2): bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .004], cuts=1); bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for v in bm.verts:
        a = v.co.x / r; q = r + .0004 + v.co.z; v.co = Vector((q * math.sin(a), v.co.y + y, axis_z + q * math.cos(a)))
    bm.to_mesh(o.data); bm.free(); return o


def _tag(name, printed):
    x0, x1, h, c = -.040, .078, .058, .012
    outline = [(x0 + c, h / 2), (x1 - c * .7, h / 2), (x1, h / 2 - c * .7), (x1, -h / 2 + c * .7), (x1 - c * .7, -h / 2), (x0 + c, -h / 2), (x0, -h / 2 + c), (x0, h / 2 - c)]
    hole = [(-.028 + .0042 * math.cos(i * math.tau / 16), .0042 * math.sin(i * math.tau / 16)) for i in range(16)]
    b = [slab(outline, .001, .0045, "card_tag", .0008, 1, holes=[hole])]
    b.append(hc.lathe([(.0040, .0008), (.0068, .0008), (.0075, .0048), (.0062, .0060), (.0046, .0052), (.0040, .0008)], (-.028, 0, 0), mat="brass", sides=24))
    # twisted rope loop: two strands wound round one path
    path = hc.smooth_path([(-.028, -.002, .0055), (-.045, -.006, .0035), (-.058, -.015, .0025), (-.071, -.015, .0025), (-.076, -.003, .0025), (-.069, .010, .0025), (-.052, .007, .0030), (-.040, .003, .0040), (-.028, .002, .0058)], 11)
    for k in (0, 1, 2):
        pts = []
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); s = t.cross(Vector((0, 0, 1))).normalized(); u = s.cross(t); a = i * .75 + k * math.tau / 3
            pts.append(p + (s * math.cos(a) + u * math.sin(a)) * .00085)
        b.append(hc.tube(pts, .00095, "rope", 5))
    b.append(hc.cyl(.0026, .006, (-.040, .0025, .004), (0, 90, 0), "rope", .001, 10))
    if printed:
        b.append(lettering("GATE 12", .0185, (.025, .0100, .0046), (0, 0, 0), "ink_black", "sign.ttf", .0006))
        x = -.008
        for i, (w, g) in enumerate([(2, 1), (1, 1), (3, 2), (1, 1), (1, 2), (4, 1), (2, 2), (1, 1), (3, 1), (1, 2), (2, 1), (1, 1), (3, 2), (2, 1), (1, 1), (1, 2), (4, 1), (1, 1), (2, 2), (1, 0)]):
            u = .00091; b.append(hc.box((w * u, .0165, .0006), (x + w * u / 2, -.0145, .0046), mat="ink_black", bevel=0)); x += (w + g) * u
    else:
        for y in (.010, -.004, -.017): b.append(hc.box((.072, .0007, .0005), (.028, y, .0046), mat="ink_black", bevel=0))
    return root(name, b)


def tag_gate12(): return _tag("tag_gate12", True)
def tag_blank(): return _tag("tag_blank", False)


def lockout_key():
    """The lock-out key: steel, 90 mm, with a red tag on a split ring. Lies flat, bit toward +X."""
    z = .0035
    bow = [(-.028 + .013 * math.cos(a * math.tau / 24), .013 * math.sin(a * math.tau / 24), z) for a in range(24)]
    b = [hc.tube(bow, .0034, "brushed_steel", sides=8, closed=True)]
    b.append(hc.lathe([(0, 0), (.0032, .0004), (.0032, .044), (.0045, .046), (.0045, .050), (.0032, .052), (.0032, .0625), (.002, .064), (0, .064)], (-.016, 0, z), (0, 90, 0), "brushed_steel", 12))
    b.append(slab([(.022, -.0028), (.043, -.0028), (.043, -.0135), (.038, -.0135), (.038, -.008), (.034, -.008), (.034, -.012), (.029, -.012), (.029, -.006), (.022, -.006)], .0018, .0052, "brushed_steel", .0004, 1))
    ring = [(-.046 + .008 * math.cos(a * math.tau / 16), .003 + .008 * math.sin(a * math.tau / 16), .0022) for a in range(16)]
    b.append(hc.tube(ring, .0011, "gun_steel", sides=6, closed=True))
    tag = [(-.050, .007), (-.038, .011), (-.008, .030), (-.018, .046), (-.050, .027), (-.055, .014)]
    hole = [(-.048 + .0025 * math.cos(a * math.tau / 8), .0125 + .0025 * math.sin(a * math.tau / 8)) for a in range(8)]
    b.append(slab(tag, 0, .0022, "red_paint", .0005, 1, holes=[hole]))
    b.append(lettering("44", .010, (-.027, .028, .0028), (0, 0, 33), "sign_paint", "sign.ttf", .0004))
    return root("lockout_key", b)


def recorder():
    w, d, h = .128, .070, .028
    b = [slab(rr(w, d, .009, n=4), 0, h - .006, "leather_brown", .002, 1)]
    b.append(slab(rr(w - .001, d - .001, .009, n=4), h - .008, h, "brushed_steel", .0025, 1))
    hole = rr(.066, .036, .006, -.022, .006, n=4)
    b.append(slab(rr(w - .008, d - .008, .006, n=4), h - .001, h + .0035, "dark_enamel", .0012, 1, holes=[hole]))
    b.append(slab(hole, h - .001, h + .0004, "screen_dark", 0))
    for x in (-.038, -.006):
        b.append(hc.lathe([(.0125, 0), (.0125, .0018), (.0095, .0018), (.0095, .0008), (.004, .0008), (.004, .0026), (0, .0026)], (x, .006, h), mat="brushed_steel", sides=18))
        b.append(hc.cyl(.0092 if x < -.02 else .0075, .001, (x, .006, h + .0009), mat="leather_brown", bevel=0, sides=18))
        for i in range(3):
            a = i * math.tau / 3; b.append(hc.box((.0075, .0018, .0008), (x + .0042 * math.cos(a), .006 + .0042 * math.sin(a), h + .0024), (0, 0, math.degrees(a)), "gun_steel", .0002, 1))
    for i in range(7): b.append(hc.box((.028, .0026, .0012), (.037, .024 - i * .0062, h + .0036), mat="ink_black", bevel=0))
    for i, mat in enumerate(("red_paint", "cream_clean", "cream_clean", "gun_steel")):
        b.append(hc.box((.017, .010, .009), (-.046 + i * .021, -d / 2 - .003, h - .012), mat=mat, bevel=.0022))
    b.append(hc.cyl(.0028, .0016, (.047, -.026, h + .004), mat="lamp_red", bevel=.0005, sides=12))
    b.append(lettering("PASSENGER LOG", .0042, (-.022, -.020, h + .0037), (0, 0, 0), "sign_paint", "mono.ttf", .0004))
    b.append(hc.cyl(.009, .006, (w / 2 + .002, .006, h - .013), (0, 90, 0), "gun_steel", .0012, 20))
    b.append(screws([(x, y, h + .0035) for x, y in ((-.056, .027), (.056, -.027))], (0, 0, 1), .0019, .0009))
    return root("recorder", b)


def memory_spool():
    R = .034
    b = [hc.cyl(.027, .013, (0, 0, .0105), mat="leather_brown", bevel=.001, sides=36)]
    for z, top in ((.002, False), (.019, True)):
        holes = [[(c * math.cos(a) - s * math.sin(a), c * math.sin(a) + s * math.cos(a)) for c, s in ((.0205 + .0085 * math.cos(t), .0095 * math.sin(t)) for t in (j * math.tau / 14 for j in range(14)))] for a in (i * math.tau / 3 for i in range(3))]
        b.append(slab([(R * math.cos(i * math.tau / 40), R * math.sin(i * math.tau / 40)) for i in range(40)], z - .002, z + .002, "brushed_steel", .0008, 1, holes=holes))
    b.append(hc.lathe(guard([(0, .021), (.0105, .021), (.0105, .0235), (.0085, .0250), (.0045, .0250), (.0040, .0215), (0, .0215)], .0008), mat="gun_steel", sides=24))
    b.append(hc.box((.0022, .0095, .002), (0, .0026, .0226), mat="ink_black", bevel=0))
    b.append(hc.box((.016, .009, .0006), (0, -.0255, .0213), mat="card_cream", bevel=.0002, segments=1))
    b.append(lettering("M-7", .0042, (0, -.0255, .0217), (0, 0, 0), "ink_black", "mono.ttf", .0004))
    b.append(hc.tube([(.0265, .004, .012), (.031, -.010, .010), (.024, -.028, .006), (.012, -.033, .002)], .0007, "copper", 5, 6))
    return root("memory_spool", b)


def work_order():
    w, d = .136, .074
    b = [slab(rr(w, d, .004, n=3), 0, .004, "panel_brown", .0012, 1)]
    b.append(slab([(-.060, .033), (.064, .033), (.064, -.024), (.054, -.034), (-.060, -.034)], .004, .0052, "paper", .0002, 1))
    b.append(slab([(.064, -.024), (.054, -.024), (.054, -.034)], .0052, .0062, "card_cream", .0002, 1))
    b.append(lettering("WORK ORDER 2416", .0062, (.004, .0255, .0054), (0, 0, 0), "ink_black", "mono.ttf", .0003))
    for i, L in enumerate((.096, .088, .100, .064, .092, .046)):
        y = .014 - i * .0072; x = -.046
        for j, part in enumerate((.3, .18, .22, .3)):
            b.append(hc.box((L * part - .003, .0017, .0003), (x + L * part / 2, y, .0053), mat="ink_black", bevel=0)); x += L * part
    b.append(hc.tube([(x, y, .0055) for x, y in rr(.034, .014, .003, .036, -.021, 2)], .0006, "sign_red", 4, closed=True))
    b.append(lettering("HELD", .0064, (.036, -.021, .0054), (0, 0, 0), "sign_red", "sign.ttf", .0003))
    b.append(hc.box((.012, .042, .004), (-.062, 0, .0062), mat="gun_steel", bevel=.0015))
    b.append(hc.cyl(.0036, .046, (-.066, 0, .008), XR90, "brushed_steel", .001, 14))
    b.append(screws([(-.059, y, .0082) for y in (-.014, .014)], (0, 0, 1), .0024, .001))
    return root("work_order", b)


def fuse():
    R = .0115; prof = [(-.033, 0), (-.033, .009), (-.031, .0112), (-.019, .0112), (-.018, .0098)]
    b = []
    for sx in (-1, 1): b.append(hc.lathe(guard([(r, x) for x, r in prof] + [(0, -.018)], .001), (0, 0, R), (0, 90 * -sx, 0), "brass", 24))
    b.append(hc.lathe(guard([(0, -.019), (.0098, -.019), (.0098, .019), (0, .019)], .001), (0, 0, R), (0, 90, 0), "ceramic", 24))
    for sx in (-.0225, .0225): b.append(hc.lathe([(.0110, -.001), (.0121, 0), (.0110, .001)], (sx, 0, R), (0, 90, 0), "brass", 24))
    b.append(hc.box((.024, .010, .0007), (0, 0, R + .0099), mat="sign_red", bevel=.0002, segments=1))
    b.append(lettering("30A", .0055, (0, 0, R + .0104), (0, 0, 0), "sign_paint", "mono.ttf", .0004))
    return root("fuse", b)


ITEMS = {"bolt": bolt, "flare_shell": flare_shell, "medkit": medkit, "o2_tank": o2_tank, "tag_gate12": tag_gate12, "tag_blank": tag_blank,
         "recorder": recorder, "memory_spool": memory_spool, "work_order": work_order, "fuse": fuse, "lockout_key": lockout_key}


# ---------------------------------------------------------------- the case
CW, CD = .92, .51                   # body width and depth (the handle adds 0.06 in front)
HY, HZ = .264, .095                 # hinge line
TX, TY = -.150, .030                # tray centre
RX, RY = .290, .030                 # reader centre
FLOOR = .060                        # foam floor of the tray
HANDLE_X, LATCHES = -.090, (-.325, .375)
FRONT = -CD / 2


def outline(inset=0.0): return rr(CW - inset * 2, CD - inset * 2, max(.048 - inset, .008), 0, 0, 7)


def ring(o0, o1, z0, z1, mat, bevel=.004, seg=2):
    return slab(outline(o0), z0, z1, mat, bevel, seg, holes=[outline(o1)])


# ---- the shaped beds in the foam
CELL, PIT = .08, .036               # tray cell; floor of a cut-out. Items rest at FLOOR + .0016 wherever the player puts them,
                                    # so beds go down into the deck and nothing in the tray may rise above that.


def cell_mid(col, row, w=1, h=1): return (TX - .28 + (col + w / 2) * CELL, TY + .20 - (row + h / 2) * CELL)


def disk(mask, r):
    """Binary dilation by a disc of r pixels."""
    out = mask.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r + r: out |= np.roll(mask, (dy, dx), (0, 1))
    return out


def trace(mask):
    """Outer loops of the set pixels, as pixel-corner points."""
    nxt = {}; m = np.pad(mask, 1)
    for y, x in zip(*np.nonzero(m)):
        for out, a, b in ((m[y - 1, x], (x, y), (x + 1, y)), (m[y, x + 1], (x + 1, y), (x + 1, y + 1)), (m[y + 1, x], (x + 1, y + 1), (x, y + 1)), (m[y, x - 1], (x, y + 1), (x, y))):
            if not out: nxt.setdefault(a, []).append(b)
    loops = []
    while nxt:
        start = p = next(iter(nxt)); loop = []
        while True:
            q = nxt[p].pop()
            if not nxt[p]: del nxt[p]
            loop.append((p[0] - 1, p[1] - 1)); p = q
            if p == start: break
        a = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]))
        if a > 300: loops.append(loop)                      # positive: an outer boundary of some size
    return loops


def simplify(pts, eps):
    def dp(a):
        if len(a) < 3: return a[:-1]
        u, v = a[0], a[-1]; d = v - u; L = np.linalg.norm(d)
        off = np.abs((a[:, 0] - u[0]) * d[1] - (a[:, 1] - u[1]) * d[0]) / L if L > 1e-9 else np.linalg.norm(a - u, axis=1)
        k = int(off.argmax())
        if off[k] <= eps: return a[:1]
        return np.concatenate([dp(a[:k + 1]), dp(a[k:])])
    a = np.array(pts, float); k = int(np.linalg.norm(a - a[0], axis=1).argmax())
    return np.concatenate([dp(a[:k + 1]), dp(np.concatenate([a[k:], a[:1]]))])


def silhouette(items, cell, margin, close, notches=()):
    """Plan outline of the tools lying in one footprint, as the game lays them: [(object, basis, scale, dx, dy)].
    Returns loops of (x, y), grown by `margin` mm with hollows narrower than twice `close` mm filled."""
    col, row, w, h = cell; mx, my = cell_mid(*cell); pad = 30
    x0, y0 = mx - w * CELL / 2 - pad / 1000, my - h * CELL / 2 - pad / 1000; mask = np.zeros((h * 80 + 2 * pad, w * 80 + 2 * pad), bool)
    for obj, basis, scale, dx, dy in items:
        bpy.context.view_layer.update(); obj.matrix_world = basis; bpy.context.view_layer.update()
        tris = []
        for o in hc.family(obj):
            if o.type != "MESH": continue
            me = o.data; me.calc_loop_triangles(); co = np.array([o.matrix_world @ v.co for v in me.vertices])
            tris.append(co[np.array([t.vertices for t in me.loop_triangles])][..., :2])
        t = np.concatenate(tris); lo, hi = t.reshape(-1, 2).min(0), t.reshape(-1, 2).max(0)
        room = np.array([min(w * CELL, .075) if w * h == 1 else w * CELL - .01, h * CELL - .01])
        k = min(scale, *(room / np.maximum(hi - lo, 1e-4)))
        t = ((t - (lo + hi) / 2) * k + (mx + dx - x0, my + dy - y0)) * 1000
        for a, b, c in t:
            bx0, by0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int); bx1, by1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
            n = int(max(bx1 - bx0, by1 - by0)) + 1
            if n <= 3: mask[by0:by1 + 1, bx0:bx1 + 1] = True; continue
            u = np.linspace(0, 1, n + 1); U, V_ = np.meshgrid(u, u); ok = U + V_ <= 1
            q = a + U[ok][:, None] * (b - a) + V_[ok][:, None] * (c - a); mask[q[:, 1].astype(int), q[:, 0].astype(int)] = True
    mask = ~disk(~disk(mask, margin + close), close)
    yy, xx = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]
    for nx, ny, r in notches:                               # finger holes, from the middle of the footprint
        mask |= np.hypot(xx - (mx + nx - x0) * 1000, yy - (my + ny - y0) * 1000) < r * 1000
    # nothing may leave the tray
    mask &= (x0 + xx / 1000 > TX - .275) & (x0 + xx / 1000 < TX + .275) & (y0 + yy / 1000 > TY - .195) & (y0 + yy / 1000 < TY + .195)
    return [[(x0 + px / 1000, y0 + py / 1000) for px, py in simplify(loop, 2.1)] for loop in trace(mask)]


def beds():
    """name -> loops: every cell of the 7 x 5 tray holds the bed of something, laid out as reference 02."""
    before = set(bpy.data.objects)
    lie = lambda cols: Matrix(cols).transposed().to_4x4()
    left = lie(((0, 0, 1), (1, 0, 0), (0, 1, 0))); right = lie(((0, 0, -1), (-1, 0, 0), (0, 1, 0)))
    turn = Matrix.Rotation(math.radians(90), 4, "Z"); I = Matrix()
    gun = W.bolt_driver()
    shell = flare_shell(); bpy.context.view_layer.update(); ys = [(o.matrix_world @ Vector(c)).y for o in hc.family(shell) if o.type == "MESH" for c in o.bound_box]; length = max(ys) - min(ys)
    for o in hc.family(shell)[::-1]: bpy.data.objects.remove(o)
    out = {
        "driver": silhouette([(gun, left, .653, 0, 0)], (0, 0, 7, 2), 5, 7, [(.03, -.052, .017)]),
        "pistol": silhouette([(W.flare_pistol(), left, .651, 0, 0)], (0, 2, 2, 1), 4, 5, [(-.052, -.012, .013)]),
        "cutter": silhouette([(W.arc_cutter(), right, .589, 0, 0)], (2, 2, 5, 1), 4, 6, [(-.02, -.028, .012)]),
        "bolts": silhouette([(bolt(), turn, .78, sx, sy) for sx in (-.035, .035) for sy in (-.025, 0, .025)], (0, 3, 2, 1), 2, 3),
        # one channel a shell: the game lays three to a cell, each no longer than 48 mm
        **{f"flare_{c}{i}": silhouette([(flare_shell(), I, min(1.14, .048 / length), (i - 1) * .026, .013)], (c, 3, 1, 1), 1, 1) for c in (2, 3) for i in range(3)},
        "medkit": silhouette([(medkit(), I, .9, 0, 0)], (4, 3, 2, 1), 4, 3, [(.0, -.031, .012)]),
        "o2": silhouette([(o2_tank(), I, 1.0, 0, 0)], (6, 3, 1, 2), 4, 4, [(-.027, -.02, .012), (.027, -.02, .012)]),
        "head": silhouette([(W.locking_head(), Matrix.Rotation(math.radians(-90), 4, "Z"), .95, 0, 0)], (0, 4, 2, 1), 4, 4, [(.047, 0, .012)]),
        "tag": silhouette([(tag_gate12(), I, 1.19, 0, 0)], (2, 4, 2, 1), 4, 5),
    }
    for o in set(bpy.data.objects) - before:
        me = o.data if o.type == "MESH" else None; bpy.data.objects.remove(o)
        if me and not me.users: bpy.data.meshes.remove(me)
    return out


def inside(x, y, loop):
    hit = False
    for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) / (y1 - y0) * (x1 - x0): hit = not hit
    return hit


def crossing(loop, axis, at):
    """The span of a loop where the line `coordinate[axis] == at` crosses it."""
    o = 1 - axis; hits = []
    for a, b in zip(loop, loop[1:] + loop[:1]):
        if (a[axis] > at) != (b[axis] > at): hits.append(a[o] + (at - a[axis]) / (b[axis] - a[axis]) * (b[o] - a[o]))
    return (min(hits), max(hits)) if hits else None


def elastic(loop, axis, at):
    """A webbing loop across a bed, below where the tool rests, riveted to the foam at each end."""
    span = crossing(loop, axis, at)
    if not span: return []
    lo, hi = span; out = []; xy = lambda t, side=0: (at + side, t) if axis == 0 else (t, at + side)
    size = lambda a, b, c: (a, b, c) if axis == 0 else (b, a, c)
    mid = (lo + hi) / 2
    out.append(hc.box(size(.0125, hi - lo - .006, .0022), (*xy(mid), .0505), mat="cloth_canvas", bevel=0))
    for side in (-.0046, .0046): out.append(hc.box(size(.0009, hi - lo - .008, .0006), (*xy(mid, side), .0518), mat="card_cream", bevel=0))
    for end, sg in ((lo, 1), (hi, -1)):
        tilt = math.degrees(math.atan2(.0105, .009))
        rot = (-sg * tilt, 0, 0) if axis == 0 else (0, sg * tilt, 0)
        out.append(hc.box(size(.0125, .0145, .0022), (*xy(end + sg * .0022), .0558), rot, "cloth_canvas", 0, 1))
        out.append(hc.box(size(.016, .0085, .0016), (*xy(end - sg * .0042), .0608), mat="leather_brown", bevel=0))
        for side in (-.0042, .0042): out.append(hc.cyl(.0024, .0012, (*xy(end - sg * .0042, side), .0613), mat="aluminium_case", bevel=0, sides=8))
    return out


def bed_parts(found):
    """Floors, raised lips with worn crests, webbing and the stitched label."""
    b = []; r = random.Random(4)
    for name, loops in found.items():
        for loop in loops:
            b.append(slab(loop, PIT - .001, PIT + .0006, "rubber_black", 0, 1))
            pts = [(x, y, FLOOR - .0008) for x, y in loop]
            b.append(hc.tube(pts, .0022, "foam_black", 4, closed=True, name="lip"))
            # the crest has rubbed pale in places
            fine = []
            for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
                n = max(int(math.hypot(x1 - x0, y1 - y0) / .006), 1); fine += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n)]
            i = 0
            while i < len(fine) - 1:
                n = r.randint(2, 9)
                if r.random() < .68:
                    run = [(x, y, FLOOR + .00125) for x, y in fine[i:i + n + 1]]
                    b.append(hc.tube(run, .00085, "cloth_canvas", 3, name="wear", radii=list(.35 + .65 * np.sin(np.linspace(.2, math.pi - .2, len(run))))))
                i += n + r.randint(1, 5)
    for name, axis, ats in (("driver", 0, (-.17, .06)), ("pistol", 0, (-.012,)), ("cutter", 0, (-.11, .07)), ("medkit", 0, (.03,)), ("o2", 1, (-.035, .03))):
        loop = max(found[name], key=len); xs, ys = zip(*loop); c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        for d in ats: b += elastic(loop, axis, c[axis] + d)
    # the stitched label in the one spare double cell
    lx, ly = cell_mid(4, 4, 2, 1); ly += .003
    b.append(slab(rr(.134, .056, .006, lx, ly), FLOOR - .001, FLOOR + .0009, "card_cream", .0006, 1))
    for i in range(-6, 7):
        for sy in (-1, 1): b.append(hc.box((.0052, .0009, .0005), (lx + i * .0093, ly + sy * .0232, FLOOR + .00105), mat="leather_brown", bevel=0))
    for j in range(-2, 3):
        for sx in (-1, 1): b.append(hc.box((.0009, .0052, .0005), (lx + sx * .0618, ly + j * .0083, FLOOR + .00105), mat="leather_brown", bevel=0))
    b.append(lettering("FIELD KIT  12", .0112, (lx, ly + .0075, FLOOR + .0012), (0, 0, 0), "ink_black", "sign_bold.ttf", .0004))
    b.append(lettering("COUNT TOOLS OUT AND IN", .0050, (lx, ly - .0100, FLOOR + .0012), (0, 0, 0), "ink_black", "mono.ttf", .0004))
    return b


def case():
    b = []
    found = beds()
    # ---- shell: textured walls between two aluminium frames
    b.append(slab(outline(.010), .004, .016, "dark_enamel", .003))
    b.append(ring(.004, .020, .012, .084, "leather_black", .003))
    b.append(ring(0, .018, .080, .095, "aluminium_case", .0048, 3))
    b.append(ring(.001, .017, .006, .022, "aluminium_case", .0045))
    b.append(ring(.0175, .022, .086, .0925, "rubber_black", .0012, 1))
    # frame beading on the front and sides
    for z in (.034, .068):
        b.append(hc.box((CW - .14, .004, .006), (0, FRONT + .0035, z), mat="aluminium_case", bevel=.0015))
        for sx in (-1, 1): b.append(hc.box((.004, CD - .14, .006), (sx * (CW / 2 - .0035), 0, z), mat="aluminium_case", bevel=.0015))
    # corner caps with rivets
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (CW / 2 - .048), sy * (CD / 2 - .048); a0 = {(1, 1): 0, (-1, 1): 90, (-1, -1): 180, (1, -1): 270}[(sx, sy)]
            arc = [(cx + .0485 * math.cos(math.radians(a0 + i * 9)), cy + .0485 * math.sin(math.radians(a0 + i * 9))) for i in range(11)]
            inner = [(cx + .040 * math.cos(math.radians(a0 + i * 9)), cy + .040 * math.sin(math.radians(a0 + i * 9))) for i in range(10, -1, -1)]
            b.append(slab(arc + inner, .020, .082, "aluminium_case", .003))
            for k in (14, 76):
                n = Vector((math.cos(math.radians(a0 + k)), math.sin(math.radians(a0 + k)), 0))
                for z in (.033, .069): b.append(screw((cx + n.x * .0483, cy + n.y * .0483, z), n, .0042, .002))
    # rim rivets
    b.append(screws([(x, sy * (CD / 2 - .009), .095) for x in (-.36, -.12, .12, .36) for sy in (-1, 1)] + [(sx * (CW / 2 - .009), y, .095) for sx in (-1, 1) for y in (-.15, .15)], (0, 0, 1), .004, .0014))
    # ---- deck: foam bed, tray surround and the thin cell ridges
    bed = slab(outline(.019), .016, FLOOR, "foam_black", .002, 1)
    loops = [loop for group in found.values() for loop in group]
    b.append(hc.cut(bed, *[slab(loop, PIT, FLOOR + .02, "foam_black", 0, 1) for loop in loops]))
    tray = rr(.560, .400, .010, TX, TY)
    b.append(slab(rr(.580, .420, .016, TX, TY), FLOOR - .002, .076, "foam_black", .0045, 2, holes=[tray]))
    b += bed_parts(found)

    lx, ly = cell_mid(4, 4, 2, 1); label = [(x, y) for x, y in rr(.142, .064, .008, lx, ly + .003)]

    def ridge(a, c):
        """A cell ridge from a to c, broken wherever a bed cuts through it, with its paler moulded crest."""
        a, c = np.array(a), np.array(c); n = int(np.linalg.norm(c - a) / .004); step = (c - a) / n
        side = np.array((-step[1], step[0])) / np.linalg.norm(step) * .004
        free = [not any(inside(*(a + step * (i + .5) + side * k), loop) for loop in loops + [label] for k in (-1, 0, 1)) for i in range(n)] + [False]
        start = None
        for i, f in enumerate(free):
            if f and start is None: start = i
            if not f and start is not None:
                p, q = a + step * start, a + step * i; start = None; d = np.abs(q - p); m = (p + q) / 2
                if d.max() < .006: continue
                along = 0 if d[0] > d[1] else 1; L = float(d[along])
                size = lambda w, h: (L, w, h) if along == 0 else (w, L, h)
                b.append(hc.box(size(.0034, .0030), (*m, FLOOR + .0002), mat="foam_black", bevel=.0012, segments=1))
                b.append(hc.box(size(.0007, .0005), (*m, FLOOR + .0017), mat="cloth_canvas", bevel=0))
    for i in range(1, 7): ridge((TX - .28 + i * CELL, TY - .199), (TX - .28 + i * CELL, TY + .199))
    for j in range(1, 5): ridge((TX - .279, TY - .20 + j * CELL), (TX + .279, TY - .20 + j * CELL))
    # the surround: its inner edge rubbed pale in runs, riveted down at the corners
    r = random.Random(9); edge = [(x, y) for x, y in rr(.566, .406, .012, TX, TY, 8)]; fine = []
    for (x0, y0), (x1, y1) in zip(edge, edge[1:] + edge[:1]):
        n = max(int(math.hypot(x1 - x0, y1 - y0) / .008), 1); fine += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, .0758) for i in range(n)]
    i = 0
    while i < len(fine) - 1:
        n = r.randint(3, 16); run = fine[i:i + n + 1]
        b.append(hc.tube(run, .0010, "cloth_canvas", 4, name="wear", radii=list(.4 + .6 * np.sin(np.linspace(.2, math.pi - .2, len(run))))))
        i += n + r.randint(2, 7)
    for x, y in [(sx * .2830, sy * .2030) for sx in (-1, 1) for sy in (-1, 1)] + [(x, sy * .2045) for x in (-.10, .10) for sy in (-1, 1)]:
        b.append(hc.lathe([(.0058, 0), (.0054, .0012), (.0036, .0012), (.0030, .0030), (.0012, .0040), (0, .0042)], (TX + x, TY + y, .0755), mat="aluminium_case", sides=8))
    # ---- equipment reader: recessed glass in a bolted frame
    screen = rr(.290, .380, .012, RX, RY)
    b.append(slab(rr(.306, .420, .016, RX, RY), FLOOR, .069, "dark_enamel", .0015, 1))
    b.append(slab(rr(.308, .420, .018, RX, RY), .068, .079, "dark_enamel", .0035, 2, holes=[screen]))
    b.append(slab(screen, .068, .0708, "screen_dark", .0004, 1))
    b.append(hc.tube([(x, y, .0715) for x, y in rr(.292, .382, .013, RX, RY)], .0016, "rubber_black", 6, closed=True))
    b.append(screws([(RX + sx * .1455, RY + sy * .2005, .079) for sx in (-1, 1) for sy in (-1, 1)], (0, 0, 1), .0052, .0022))
    # ---- lower lip: hardware deck with the key legend strip
    b.append(slab(rr(CW - .044, .060, .016, 0, -.207), FLOOR - .004, .082, "dark_enamel", .0035))
    b.append(slab(rr(.270, .042, .006, .285, -.207), .0815, .0845, "aluminium_case", .0012, 1, holes=[rr(.256, .030, .004, .285, -.207)]))
    b.append(slab(rr(.256, .030, .004, .285, -.207), .081, .0832, "screen_dark", .0003, 1))
    b.append(screws([(.285 + sx * .141, -.207, .082) for sx in (-1, 1)] + [(x, -.207, .082) for x in (-.415, -.10, .10)], (0, 0, 1), .0042, .0016))
    for x in (-.30, -.29, -.28, -.27, -.26): b.append(hc.box((.0045, .030, .0016), (x, -.207, .0826), (0, 0, -28), "gun_steel", .0005, 1))
    # ---- hinges: the two outer knuckles of each belong to the body
    for hx in (-.320, .320):
        for dx in (-.031, .031):
            b.append(hc.cyl(.0105, .027, (hx + dx, HY, HZ), (0, 90, 0), "aluminium_case", .002, 20))
            b.append(hc.box((.027, .012, .030), (hx + dx, CD / 2 + .002, HZ - .015), mat="aluminium_case", bevel=.0025))
            b.append(screws([(hx + dx, CD / 2 + .008, HZ - .020)], (0, 1, 0), .0038))
        b.append(hc.cyl(.0045, .098, (hx, HY, HZ), (0, 90, 0), "gun_steel", .001, 12))
    # ---- latch bases, handle ears, feet
    for lx in LATCHES:
        b.append(hc.box((.062, .007, .062), (lx, FRONT - .001, .048), mat="aluminium_case", bevel=.003))
        b.append(hc.box((.040, .004, .048), (lx, FRONT - .0048, .050), mat="gun_steel", bevel=.0015))
        b.append(screws([(lx + sx * .024, FRONT - .0045, .048 + sz * .022) for sx in (-1, 1) for sz in (-1, 1)], (0, -1, 0), .0036))
        for sx in (-1, 1): b.append(hc.box((.010, .016, .016), (lx + sx * .030, FRONT - .009, .026), mat="aluminium_case", bevel=.002))
    for sx in (-1, 1):
        x = HANDLE_X + sx * .158
        b.append(hc.box((.046, .008, .050), (x, FRONT - .002, .046), mat="dark_steel", bevel=.003))
        for dx in (-.013, .013): b.append(hc.box((.007, .024, .024), (x + dx, FRONT - .014, .046), mat="aluminium_case", bevel=.0025))
        b.append(hc.cyl(.005, .040, (x, FRONT - .018, .046), (0, 90, 0), "gun_steel", .001, 12))
        b.append(screws([(x, FRONT - .006, .030), (x, FRONT - .006, .064)], (0, -1, 0), .0038))
    for x in (-.37, .37):
        for y in (-.20, .20): b.append(hc.cyl(.022, .006, (x, y, .003), mat="rubber_black", bevel=.002, sides=20))
    r = root("case", b)

    # ---- moving hardware
    for name, lx in zip(("latch_l", "latch_r"), LATCHES):
        pivot = (lx, FRONT - .012, .026)
        p = [hc.cyl(.0065, .050, pivot, (0, 90, 0), "gun_steel", .0012, 14)]
        p.append(hc.box((.034, .007, .066), (lx, FRONT - .0125, .060), mat="aluminium_case", bevel=.003))
        p.append(hc.box((.022, .004, .040), (lx, FRONT - .0175, .055), mat="brushed_steel", bevel=.0018))
        p.append(hc.box((.040, .016, .012), (lx, FRONT - .010, .097), mat="aluminium_case", bevel=.004))
        p.append(hc.box((.030, .010, .008), (lx, FRONT - .004, .104), mat="aluminium_case", bevel=.0025))
        W.moving(name, p, pivot, r)
    pv = (HANDLE_X, FRONT - .018, .046)
    h = [hc.tube([(HANDLE_X + x, FRONT - y, z) for x, y, z in ((-.145, .018, .046), (-.142, .029, .050), (-.124, .036, .054), (-.095, .037, .055), (.095, .037, .055), (.124, .036, .054), (.142, .029, .050), (.145, .018, .046))], .0085, "gun_steel", 14, 6)]
    h.append(hc.lathe(guard([(0, -.102), (.0125, -.102), (.0158, -.094), (.0175, -.05), (.0182, 0), (.0175, .05), (.0158, .094), (.0125, .102), (0, .102)], .001), (HANDLE_X, FRONT - .037, .055), (0, 90, 0), "leather_black", 28))
    for sx in (-1, 1): h.append(hc.lathe([(.0125, -.006), (.0162, -.004), (.0162, .004), (.0125, .006)], (HANDLE_X + sx * .103, FRONT - .037, .055), (0, 90, 0), "gun_steel", 28))
    W.moving("handle", h, pv, r)

    # ---- lid, authored closed
    L = []
    L.append(ring(0, .018, .097, .111, "aluminium_case", .0048, 3))
    L.append(ring(.004, .020, .109, .150, "leather_black", .003))
    L.append(ring(.001, .019, .146, .158, "aluminium_case", .0045))
    L.append(slab(outline(.014), .142, .156, "dark_enamel", .003))
    for y in (-.13, 0, .13): L.append(slab(rr(CW - .14, .050, .024, 0, y), .155, .1605, "dark_enamel", .0025))
    for sx in (-1, 1):
        L.append(hc.box((.004, CD - .14, .006), (sx * (CW / 2 - .0035), 0, .128), mat="aluminium_case", bevel=.0015))
    L.append(hc.box((CW - .14, .004, .006), (0, FRONT + .0035, .128), mat="aluminium_case", bevel=.0015))
    for off in (0, .040): L.append(slab([(-.30 + off, -.035), (-.282 + off, -.035), (-.250 + off, .035), (-.268 + off, .035)], .1600, .1612, "sign_paint", .0003, 1))
    # inside: the framed label strip by the hinge, a document pocket and two straps
    # (it stands proud to the rim face so it reads from above when the lid lies back)
    strip = rr(.800, .032, .004, 0, .222)
    L.append(slab(rr(.812, .042, .006, 0, .222), .0962, .112, "aluminium_case", .0015, 1, holes=[strip]))
    L.append(slab(strip, .0978, .1425, "dark_enamel", .0005, 1))
    L.append(screws([(sx * .389, .222 + sy * .010, .0978) for sx in (-1, 1) for sy in (-1, 1)], (0, 0, -1), .0026, .001))
    L.append(slab(rr(.780, .320, .020, 0, -.012), .1385, .1425, "leather_black", .0018, 1))
    for x in (-.20, .20):
        L.append(hc.box((.034, .350, .003), (x, -.010, .1372), mat="cloth_canvas", bevel=.001, segments=1))
        L.append(hc.box((.046, .024, .006), (x, -.110, .1358), mat="gun_steel", bevel=.002))
    for lx in LATCHES: L.append(hc.box((.050, .010, .016), (lx, FRONT - .001, .112), mat="aluminium_case", bevel=.003))
    for hx in (-.320, .320):
        L.append(hc.cyl(.0105, .033, (hx, HY, HZ), (0, 90, 0), "aluminium_case", .002, 20))
        L.append(hc.box((.033, .012, .030), (hx, CD / 2 + .002, HZ + .016), mat="aluminium_case", bevel=.0025))
        L.append(screws([(hx, CD / 2 + .008, HZ + .022)], (0, 1, 0), .0038))
    lid = W.moving("lid", L, (0, HY, HZ), r)

    hc.socket("socket_tray", (TX, TY, FLOOR), to=r)
    hc.socket("socket_reader", (RX, RY, .0712), to=r)
    hc.socket("socket_keys", (.285, -.207, .0836), to=r)
    hc.socket("socket_tabs", (0, .222, .0974), (180, 0, 0), to=lid)
    return r


# ---------------------------------------------------------------- technical drawings
def mesh_data(obj, M):
    """World-space triangles and welded feature candidates of one object placed by M."""
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.transform(M @ obj.matrix_world); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5); bm.normal_update()
    # crumbs (chequering, screw sockets) would only be noise on a drawing
    seen, crumbs = set(), []
    for v in bm.verts:
        if v in seen: continue
        part, todo = [v], [v]; seen.add(v)
        while todo:
            for e in todo.pop().link_edges:
                for w in e.verts:
                    if w not in seen: seen.add(w); part.append(w); todo.append(w)
        if max(max(q.co[i] for q in part) - min(q.co[i] for q in part) for i in range(3)) < .0042: crumbs += part
    bmesh.ops.delete(bm, geom=crumbs, context="VERTS"); return bm


def feature_edges(bm, crease=27):
    out = []
    for e in bm.edges:
        fs = e.link_faces
        if not fs: continue
        n = [f.normal for f in fs]
        if len(fs) == 2:
            sil = (n[0].x > 1e-4) != (n[1].x > 1e-4)
            if not sil and (n[0].angle(n[1], 0) < math.radians(crease) or max(n[0].x, n[1].x) <= 1e-4): continue
        elif max(f.x for f in n) <= 1e-4: continue
        mid = sum((f.calc_center_median() for f in fs), Vector()) / len(fs); out.append((e.verts[0].co.copy(), e.verts[1].co.copy(), list(n), mid))
    return out


def visible_segments(edges, tree, step):
    """Parts of each edge a viewer at +X can see: samples are nudged off the surface both ways and ray cast."""
    out = []; X = Vector((1, 0, 0))
    for a, b, normals, mid in edges:
        L = Vector((b.y - a.y, b.z - a.z)).length
        if L < step * .25: continue
        n = max(int(L / step) + 1, 2); run = None; last = None
        for i in range(n + 1):
            p = a.lerp(b, i / n); q = p.lerp(a.lerp(b, .5), min(.02, 1))
            seen = any(tree.ray_cast(q + m * .00035 + X * .0003, X, 2)[0] is None for m in normals)
            if seen:
                if run is None: run = p
                last = p
            if (not seen or i == n) and run is not None:
                if (last - run).length > 1e-5: out.append((run, last))
                run = None
    return out


def rdp(pts, eps):
    if len(pts) < 3: return pts
    a, b = pts[0], pts[-1]; ab = b - a; L = ab.length
    d = [abs(ab.x * (p.y - a.y) - ab.y * (p.x - a.x)) / L if L > 1e-9 else (p - a).length for p in pts[1:-1]]
    i = int(np.argmax(d))
    if d[i] <= eps: return [a, b]
    return rdp(pts[:i + 2], eps)[:-1] + rdp(pts[i + 1:], eps)


def chain(segs, snap, eps):
    """Join touching segments into polylines, then simplify: fewer, longer lines."""
    key = lambda p: (round(p.x / snap), round(p.y / snap)); node = {}; ends = []
    for i, (a, b) in enumerate(segs):
        ka, kb = key(a), key(b); ends.append((ka, kb))
        node.setdefault(ka, []).append(i); node.setdefault(kb, []).append(i)
    used = [False] * len(segs); polys = []
    order = sorted(range(len(segs)), key=lambda i: (len(node[ends[i][0]]) == 2 and len(node[ends[i][1]]) == 2))
    for s in order:
        if used[s]: continue
        used[s] = True; pts = [segs[s][0], segs[s][1]]
        for end in (1, 0):
            cur = s; k = ends[s][end]
            while True:
                nxt = [j for j in node[k] if not used[j]]
                if not nxt: break
                d0 = (pts[-1] - pts[-2]) if end else (pts[0] - pts[1])

                def turn(j):
                    a, b = segs[j]; far = b if ends[j][0] == k else a; near = a if ends[j][0] == k else b
                    v = far - near; return d0.angle_signed(v, 0) if v.length and d0.length else 3
                j = min(nxt, key=lambda j: abs(turn(j)))
                if abs(turn(j)) > 2.0: break
                used[j] = True; a, b = segs[j]; far, fk = (b, ends[j][1]) if ends[j][0] == k else (a, ends[j][0])
                pts.append(far) if end else pts.insert(0, far); k = fk
        polys.append(pts)
    out = []
    for p in polys:
        if len(p) > 3 and (p[0] - p[-1]).length < snap * 2:
            h = len(p) // 2; q = rdp(p[:h + 1], eps)[:-1] + rdp(p[h:], eps)
        else: q = rdp(p, eps)
        out += [(a, b) for a, b in zip(q, q[1:]) if (b - a).length > 1e-9]
    return out


def dedupe(segs, gap, min_len):
    """Longest first; cut away whatever runs alongside a line already kept (bevels would otherwise double every edge)."""
    kept = []; A = np.zeros((0, 2)); D = np.zeros((0, 2)); Ln = np.zeros(0)
    for a, b in sorted(segs, key=lambda s: -(s[1] - s[0]).length):
        p, q = np.array(a), np.array(b); L = float(np.linalg.norm(q - p))
        if L < min_len: continue
        d = (q - p) / L; n = max(int(L / (gap * .5)), 2); t = np.linspace(0, 1, n + 1); pts = p + (q - p) * t[:, None]; free = np.ones(n + 1, bool)
        if len(A):
            near = np.abs(D @ d) > .97
            for a0, d0, l0 in zip(A[near], D[near], Ln[near]):
                rel = pts - a0; along = rel @ d0; perp = np.abs(rel[:, 0] * d0[1] - rel[:, 1] * d0[0]); free &= ~((perp < gap) & (along > -gap * .3) & (along < l0 + gap * .3))
        i = 0
        while i <= n:
            if not free[i]: i += 1; continue
            j = i
            while j < n and free[j + 1]: j += 1
            s0, s1 = pts[i], pts[j]; l = float(np.linalg.norm(s1 - s0))
            if l >= min_len: kept.append((Vector(s0), Vector(s1))); A = np.vstack([A, s0]); D = np.vstack([D, (s1 - s0) / l]); Ln = np.append(Ln, l)
            i = j + 1
    return kept


def draw_png(path, lines, parts, aspect, width=1600, pad=40):
    H = int(width * aspect) + pad * 2; Wd = width + pad * 2; img = np.zeros((H, Wd, 3), np.float32) + np.array([.022, .020, .018], np.float32)
    lit = {i for v in parts.values() for i in v}
    for i, (x0, y0, x1, y1) in enumerate(lines):
        a = np.array([x0, y0]) * width + pad; b = np.array([x1, y1]) * width + pad; col = np.array([1.0, .62, .08] if i in lit else [.80, .55, .24], np.float32); half = 1.5 if i in lit else .9
        lo = np.maximum(np.floor(np.minimum(a, b) - 3), 0).astype(int); hi = np.minimum(np.ceil(np.maximum(a, b) + 4), [Wd, H]).astype(int)
        if (hi <= lo).any(): continue
        yy, xx = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]]; P = np.stack([xx, yy], -1) - a; ab = b - a; t = np.clip(P @ ab / max(ab @ ab, 1e-9), 0, 1); dist = np.linalg.norm(P - ab * t[..., None], axis=-1)
        k = np.clip(half + .5 - dist, 0, 1)[..., None]; reg = img[lo[1]:hi[1], lo[0]:hi[0]]; reg[:] = np.maximum(reg, reg * (1 - k) + col * k)
    im = bpy.data.images.new("drawing", Wd, H); rgba = np.ones((H, Wd, 4), np.float32); rgba[..., :3] = img[::-1]; im.pixels.foreach_set(rgba.ravel()); im.filepath_raw = path; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)


def drawing(name):
    hc.reset(); r = W.WEAPONS[name](); bpy.context.view_layer.update()
    body = [o for o in hc.family(r) if o.type == "MESH"]; sockets = {o.name.split(".")[0]: o for o in hc.family(r) if o.type == "EMPTY"}
    mods = {}
    for slot, mod in W.FITS[name].items():
        m = W.MODS[mod](); M = sockets["socket_" + slot].matrix_world.copy(); bpy.context.view_layer.update(); mods[slot] = (m, M)
    I = Matrix.Identity(4)

    def gather(items):
        verts, polys, bms = [], [], []
        for o, M in items:
            bm = mesh_data(o, M); bm.verts.index_update(); base = len(verts)
            verts += [v.co.copy() for v in bm.verts]; polys += [[base + v.index for v in f.verts] for f in bm.faces]; bms.append(bm)
        return BVHTree.FromPolygons(verts, polys), bms

    plain_tree, plain = gather([(o, I) for o in body])
    full_tree, full = gather([(o, I) for o in body] + [(m, M) for m, M in mods.values()])
    pts = np.array([v.co for bm in full for v in bm.verts]); ymin, ymax = pts[:, 1].min(), pts[:, 1].max(); zmin, zmax = pts[:, 2].min(), pts[:, 2].max(); span = ymax - ymin
    flat = lambda p: Vector(((p.y - ymin) / span, (zmax - p.z) / span))

    def process(edges, tree):
        segs = [(flat(a), flat(b)) for a, b in visible_segments(edges, tree, span * .0016)]
        return dedupe(chain(segs, .0012, .0011), .0046, .0050)

    base = process([e for bm in plain for e in feature_edges(bm)], plain_tree)
    extra = {slot: process([e for bm in full[len(body) + i:len(body) + i + 1] for e in feature_edges(bm)], full_tree) for i, slot in enumerate(mods)}
    room = 1500 - sum(len(v) for v in extra.values()); base = sorted(base, key=lambda s: -(s[1] - s[0]).length)[:room]
    lines, parts = [], {}
    lines += base
    for slot, segs in extra.items():
        parts[slot] = list(range(len(lines), len(lines) + len(segs))); lines += segs
    data = {"w": 1.0, "h": round(float((zmax - zmin) / span), 5), "lines": [[round(float(c), 4) for c in (a.x, a.y, b.x, b.y)] for a, b in lines], "parts": parts}
    path = os.path.join(hc.ROOT, "assets", "data", "drawings", name + ".json"); os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n") as f: json.dump(data, f, separators=(",", ":"))
    draw_png(os.path.join(hc.PREVIEWS, "drawing_" + name + ".png"), data["lines"], parts, data["h"])
    for bm in plain + full: bm.free()
    print(f"DRAWING {name}: {len(lines)} lines, parts " + ", ".join(f"{k} {len(v)}" for k, v in parts.items()), flush=True)


# ---------------------------------------------------------------- the open case, for review only
def tray_point(px, py):
    """Reference 02 tray pixels (x 133..1000, y 143..783) -> the model's tray."""
    return (TX - .28 + (px - 133) / 867 * .56, TY + .20 - (py - 143) / 640 * .40)


def place(obj, basis, px, py, scale=1.0, lift=0.0):
    """Turn obj by `basis`, scale it and set it down with the centre of its plan bounds on a reference pixel."""
    bpy.context.view_layer.update()
    obj.matrix_world = basis @ Matrix.Scale(scale, 4); bpy.context.view_layer.update()
    pts = np.array([o.matrix_world @ Vector(c) for o in hc.family(obj) if o.type == "MESH" for c in o.bound_box]); lo, hi = pts.min(0), pts.max(0); x, y = tray_point(px, py)
    obj.matrix_world = Matrix.Translation((x - (lo[0] + hi[0]) / 2, y - (lo[1] + hi[1]) / 2, FLOOR + .0016 + lift - lo[2])) @ obj.matrix_world
    bpy.context.view_layer.update(); return obj


def kit_scene(r):
    kids = {o.name: o for o in hc.family(r)}
    kids["lid"].rotation_euler.x = math.radians(-176)
    for n in ("latch_l", "latch_r"): kids[n].rotation_euler.x = math.radians(104)
    out = [r]
    lie = lambda cols: Matrix(cols).transposed().to_4x4()
    left = lie(((0, 0, 1), (1, 0, 0), (0, 1, 0))); right = lie(((0, 0, -1), (-1, 0, 0), (0, 1, 0)))
    s = (.56 / 867) / (.78 / 789)
    gun = W.bolt_driver(); W.digits("bolt_driver", gun); out.append(place(gun, left, 562, 270, s))
    out.append(place(W.flare_pistol(), left, 266, 463, (.56 / 867) / (.20 / 201.5)))
    out.append(place(W.arc_cutter(), right, 683, 448, (.56 / 867) / (.60 / 547)))
    for col in (193, 293):
        for row in (558, 593, 628): out.append(place(bolt(), Matrix.Rotation(math.radians(90), 4, "Z"), col, row, .78))
    for px in (452, 500): out.append(place(flare_shell(), Matrix(), px, 590, 1.14))
    out.append(place(medkit(), Matrix(), 694, 593, .84))
    out.append(place(o2_tank(), Matrix(), 920, 642, 1.05))
    out.append(place(W.return_spool(), Matrix.Rotation(math.radians(-90), 4, "X"), 226, 724, .95))
    out.append(place(tag_gate12(), Matrix(), 463, 727, 1.19))
    # stand-ins for what the game writes on the reader, the lid strip and the lip
    path = os.path.join(hc.ROOT, "assets", "data", "drawings", "bolt_driver.json")

    def label(s, size, x, y, z, mat="sign_paint", font="sign.ttf", align="LEFT"):
        out.append(hc.text(s, size, (x, y, z), (0, 0, 0), mat, font, .0004, align))

    z = .0716
    label("01  /  EQUIPPED", .0095, RX - .125, RY + .166, z, "lamp_amber"); label("BOLT DRIVER", .024, RX - .128, RY + .128, z)
    if os.path.exists(path):
        d = json.load(open(path)); k = .255; lit = set(d["parts"].get("mod_a", ()))
        for i, (x0, y0, x1, y1) in enumerate(d["lines"]):
            a = Vector((RX - k / 2 + x0 * k, RY + .085 - y0 * k, z)); b = Vector((RX - k / 2 + x1 * k, RY + .085 - y1 * k, z))
            if (b - a).length > 1e-4: out.append(hc.tube([a, b], .00028 if i in lit else .0002, "lamp_amber" if i in lit else "sign_paint", 3))
    label("LOADED     06        RESERVE     18", .0085, RX - .125, RY - .006, z)
    label("FITTED", .007, RX - .045, RY - .048, z, "lamp_amber"); label("Locking head", .0105, RX - .045, RY - .064, z, font="ui.ttf"); label("Empty socket", .0105, RX - .045, RY - .130, z, font="ui.ttf")
    head = W.locking_head(); head.matrix_world = Matrix.Translation((RX - .072, RY - .064, z + .03)) @ Matrix.Rotation(math.radians(-70), 4, "Z") @ Matrix.Scale(.62, 4); out.append(head)
    for y in (RY + .012, RY - .030, RY - .098): out.append(hc.box((.26, .0007, .0003), (RX, y, z), mat="sign_paint", bevel=0))
    label("[F] Modify   |   [R] Rotate   |   [TAB] Close", .0078, .285, -.207, .0838, align="CENTER")
    lid = kids["lid"]; bpy.context.view_layer.update(); tabs = next(o for o in lid.children if o.name.startswith("socket_tabs")).matrix_world
    for s_, x, mat in (("//  FIELD KIT", -.32, "sign_paint"), ("INVENTORY", -.11, "lamp_amber"), ("DECK PLAN", .10, "sign_paint"), ("RECORDINGS", .29, "sign_paint")):
        t = hc.text(s_, .0115, (x, 0, .001), (0, 0, 0), mat, "sign.ttf", .0004, spacing=1.3); t.matrix_world = tabs; out.append(t)
    bpy.context.view_layer.update(); return out


def kit_preview():
    hc.reset(); r = case(); objs = kit_scene(r)
    k = .56 / 867; cx, cy = TX - .28 + (836 - 133) * k, TY + .20 - (470 - 143) * k; w = 1672 * k; fov = 12; dist = w / 2 / math.tan(math.radians(fov) / 2)
    cy -= .010; t = math.radians(21)   # reference 02 looks a little from the front: the latches and handle show
    _warm(objs, "kit_case_open", [((cx, cy - math.sin(t) * dist, .065 + math.cos(t) * dist), (cx, cy, .065), fov)], (1672, 941))
    _warm(objs, "kit_case_three", [((-.85, -1.15, .95), (0, .05, .05), 40)], (1200, 800))


def _warm(objs, name, camera, size):
    # reference 02 is lit much harder from above than the dark-room default: add a warm overhead for this sheet only
    sun = bpy.data.lights.new("kit_sun", "SUN"); sun.energy = 2.2; sun.color = (1, .80, .58); sun.angle = .3
    lamp = bpy.data.objects.new("kit_sun", sun); bpy.context.scene.collection.objects.link(lamp); lamp.rotation_euler = (math.radians(25), math.radians(-30), 0); objs = [*objs, lamp]
    hc.preview(name, objs, camera=camera, size=size, dark=True, floor=True, radius=1.15, samples=32)


def pass4_preview():
    """Straight down as the player sees it (the game's tilt and field of view), empty and with the reference's tools."""
    cx, cy, cz = .0241, .0088, .065; t = math.radians(17); fov = 12; dist = .54 / math.tan(math.radians(fov) / 2)
    cam = [((cx, cy - math.sin(t) * dist, cz + math.cos(t) * dist), (cx, cy, cz), fov)]
    hc.reset(); r = case(); kids = {o.name: o for o in hc.family(r)}; kids["lid"].rotation_euler.x = math.radians(-176)
    for n in ("latch_l", "latch_r"): kids[n].rotation_euler.x = math.radians(104)
    bpy.context.view_layer.update(); _warm([r], "pass4_kit_empty", cam, (1672, 941))
    hc.reset(); r = case(); _warm(kit_scene(r), "pass4_kit_full", cam, (1672, 941))


def case_closed_preview():
    hc.reset(); r = case()
    hc.preview("kit_case", r, camera=[((-.95, -1.25, .80), (0, 0, .07), 38), ((0, -.0001, 2.6), (0, 0, .08), 24), ((0, -1.9, .35), (0, 0, .07), 30), ((1.0, 1.2, .7), (0, 0, .07), 38)], size=(836, 560), dark=False, floor=False)


def main():
    want = [a for a in hc.ARGS if not a.startswith("--")]; pv = "--preview" in hc.ARGS
    hit = lambda full: not want or any(full.startswith(w) for w in want)
    for name, fn in ITEMS.items():
        if not hit("items/" + name): continue
        hc.reset(); r = fn()
        if "--no-export" not in hc.ARGS: hc.export("items/" + name, r)
        if pv: hc.preview("items/" + name, r, views=("three", "top", "front", "side"), size=(500, 375), floor=False, dark=False)
    if hit("drawings"):
        for name in W.WEAPONS: drawing(name)
    if hit("kit/case"):
        hc.reset(); r = case()
        if "--no-export" not in hc.ARGS: hc.export("kit/case", r)
        if pv: pass4_preview()


if __name__ == "__main__":
    main()
