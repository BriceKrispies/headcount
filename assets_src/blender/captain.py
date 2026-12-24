"""Chapter V: the Captain (docking engine), its return drives and gangway brake, and everything seen outside the hull.

python tools/blend.py assets_src/blender/captain.py [names...] [--preview]
python tools/blend.py assets_src/blender/captain.py --hero [--views a,b,c]    (the reference composition and close-ups)

Arm naming follows the machine's own sides: l_* is at +X (screen right from the gangway), r_* at -X.
"""
import glob, json, math, os, random, sys
import bmesh, bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hc
from hc import box, cyl, sphere, lathe, prism, tube, sweep, hose, join, text, socket

TAU = math.tau
FWD = (90, 0, 0)                       # turns local +Z (lathe / cyl axis) to -Y, the front


# ---------------------------------------------------------------- helpers
def bolts(positions, r=.006, h=.004, axis=(0, 0, 1), mat="gun_steel", name="bolts"):
    """As hc.bolts with plain hex prisms: this machine has hundreds of heads and the bevel tripled their cost."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix().to_4x4(); parts = []
    for i, p in enumerate(positions): o = cyl(r, h, (0, 0, h / 2), (0, 0, i * 23), mat, 0, 6); o.data.transform(Matrix.Translation(p) @ q); parts.append(o)
    return join(name, parts)


def mesh_obj(name, verts, faces, mat, smooth=35):
    bm = bmesh.new(); vs = [bm.verts.new(v) for v in verts]
    for f in faces: bm.faces.new([vs[i] for i in f])
    return hc.from_bmesh(bm, name, mat, smooth=smooth)


def loft(xs, ring, mat, bevel=0, name="loft", smooth=35):
    """A solid whose cross-section ring(x) -> [(y, z), ...] changes along X."""
    bm = bmesh.new(); rows = [[bm.verts.new((x, y, z)) for y, z in ring(x)] for x in xs]; m = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for i in range(m): j = (i + 1) % m; bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel: hc._bevel(bm, bevel, 1, 40)
    return hc.from_bmesh(bm, name, mat, smooth=smooth)


def span(a, b, n): return [a + (b - a) * i / n for i in range(n + 1)]


def ring_xz(r, y, n=96, c=(0, 0), a0=0, a1=360):
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), y, c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + (0 if a1 - a0 >= 360 else 1))]


def torus(R, r, y=0, c=(0, 0), mat="brass", n=96, sides=10, a0=0, a1=360, name="torus"):
    closed = a1 - a0 >= 360
    return tube(ring_xz(R, y, n, c, a0, a1), r, mat, sides, closed=closed, name=name)


def rod(a, b, r, mat="brushed_steel", sides=16, bevel=.01, name="rod"):
    a, b = Vector(a), Vector(b); d = b - a
    o = cyl(r, d.length, mat=mat, sides=sides, bevel=bevel, name=name)
    o.data.transform(Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()); return o


def beam(a, b, w, h, mat="dark_steel", bevel=.02, up=(0, 0, 1), name="beam"):
    return sweep([a, b], [(-w / 2, -h / 2 + bevel), (-w / 2 + bevel, -h / 2), (w / 2 - bevel, -h / 2), (w / 2, -h / 2 + bevel), (w / 2, h / 2 - bevel), (w / 2 - bevel, h / 2), (-w / 2 + bevel, h / 2), (-w / 2, h / 2 - bevel)], mat, name=name, up=up, smooth=30)


def bolt_ring(n, R, y, c=(0, 0), r=.04, axis=(0, -1, 0), mat="gun_steel", phase=0):
    return bolts([(c[0] + R * math.cos(TAU * i / n + phase), y, c[1] + R * math.sin(TAU * i / n + phase)) for i in range(n)], r, r * .7, axis, mat)


def place(o, parent, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Make o a child of parent with an explicit local transform (rot in degrees, XYZ: X pitch first, Z yaw last)."""
    o.parent = parent; o.matrix_parent_inverse = Matrix.Identity(4); o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]; bpy.context.view_layer.update(); return o


def empty(name, parent, loc, rot=(0, 0, 0)):
    e = bpy.data.objects.new(name, None); e.empty_display_size = .2; bpy.context.scene.collection.objects.link(e); return place(e, parent, loc, rot)


def eng(v): return [round(float(v[0]), 3), round(float(v[2]), 3), round(float(-v[1]), 3)]


def lamp_box(loc, w=.18, h=.26, mat="lamp_amber", guard=True):
    """A caged bulkhead lamp facing -Y."""
    x, y, z = loc; p = [box((w * 1.35, .08, h * 1.25), (x, y + .03, z), mat="dark_steel", bevel=.02), box((w, .08, h), (x, y - .03, z), mat=mat, bevel=.035)]
    if guard:
        for dz in (-h * .22, h * .22): p.append(box((w * 1.15, .025, .022), (x, y - .08, z + dz), mat="dark_steel", bevel=.005, segments=1))
        p.append(box((.022, .025, h * 1.1), (x, y - .085, z), mat="dark_steel", bevel=.005, segments=1))
    return p


# ================================================================ THE CAPTAIN
LZ = 5.4                                # lens centre height
LR = 2.32                               # lens radius
ARM_L = (5.8, 3.1, 3.1)                 # upper, forearm, wrist to jaw tip
# reference pose: shoulder, elbow, wrist, jaw-tip direction
POSE = {
    "l": (Vector((5.7, -2.5, 5.2)), Vector((4.75, -7.9, 6.55)), Vector((5.7, -9.4, 3.95)), Vector((.1, -.2, -.97)), 66),
    "r": (Vector((-5.7, -2.5, 5.2)), Vector((-6.2, -7.9, 5.5)), Vector((-7.0, -9.2, 2.7)), Vector((.3, -.25, -.92)), 18),
}


def vy(x):  # plan curve of the visor deck's front edge
    return -2.7 + 2.3 * (abs(x) / 6.6) ** 2.2


def vz(x):  # its top surface
    return 7.75 - .75 * (abs(x) / 6.6) ** 2


def crown(x):  # top of the navy bulwark
    u = abs(x) / 6.9
    return 10.35 - 2.35 * u ** 2 + .75 * max(u - .72, 0) / .28 * u


def hull_bridge():
    p = []
    xs = span(-6.6, 6.6, 48)
    # cream sweeping deck: a lip and a chamfered underside
    p.append(loft(xs, lambda x: [(vy(x), vz(x)), (vy(x) - .06, vz(x) - .1), (vy(x), vz(x) - .42), (vy(x) + .3, vz(x) - .52), (2.6, vz(x) - .52), (2.6, vz(x) - .02)], "cream_enamel", .02))
    p.append(loft(xs, lambda x: [(vy(x) + .34, vz(x) - .515), (vy(x) + 1.35, vz(x) - .95), (2.55, vz(x) - .95), (2.55, vz(x) - .515)], "panel_brown", .02))
    for x in span(-6.3, 6.3, 22):   # plate seams on the lip and ribs under it
        p.append(box((.025, .03, .34), (x, vy(x) - .045, vz(x) - .26), mat="dark_steel", bevel=.004, segments=1))
        p.append(beam((x, vy(x) + .36, vz(x) - .57), (x, vy(x) + 1.33, vz(x) - .98), .09, .09, "dark_steel", .015))
    p.append(tube([(x, vy(x) - .05, vz(x) + .015) for x in xs], .055, "brushed_steel", 8))
    p.append(tube([(x, vy(x) + .28, vz(x) - .55) for x in xs], .06, "brass", 8))
    # wheelhouse: dark back wall, mullions, lit interiors
    wx = span(-5.0, 5.0, 40); wy = lambda x: vy(x) + .62
    p.append(loft(wx, lambda x: [(wy(x) + .5, vz(x)), (wy(x) + .9, vz(x)), (wy(x) + .9, vz(x) + .92), (wy(x) + .5, vz(x) + .92)], "screen_dark"))
    p.append(loft(wx, lambda x: [(wy(x) - .07, vz(x) - .02), (wy(x) + .5, vz(x) - .02), (wy(x) + .5, vz(x) + .13), (wy(x) - .07, vz(x) + .13)], "dark_enamel", .012))
    p.append(loft(wx, lambda x: [(wy(x) - .09, vz(x) + .84), (wy(x) + .55, vz(x) + .84), (wy(x) + .55, vz(x) + 1.02), (wy(x) - .09, vz(x) + 1.02)], "dark_enamel", .012))
    edges = span(-5.0, 5.0, 18); r = random.Random(7)
    for i, x in enumerate(edges):
        p.append(box((.085 if i % 3 else .15, .14, .74), (x, wy(x), vz(x) + .49), mat="dark_steel", bevel=.012, segments=1))
        p.append(bolts([(x, wy(x) - .07, vz(x) + .2), (x, wy(x) - .07, vz(x) + .78)], .02, .015, (0, -1, 0)))
    for a, b in zip(edges, edges[1:]):
        x = (a + b) / 2; z = vz(x)
        p.append(box((b - a - .1, .03, .035), (x, wy(x), z + .64), mat="dark_steel", bevel=.006, segments=1))
        if r.random() < .3: p.append(box((b - a - .12, .012, .4), (x, wy(x) + .03, z + .36), mat="glass_amber", bevel=.002, segments=1))
        if r.random() < .8:     # a warm strip lamp at the ceiling, a console and a shelf of dials below
            p.append(box(((b - a) * r.uniform(.3, .65), .03, .05), (x, wy(x) + .47, z + .74), mat="window_glow", bevel=.006, segments=1))
            p.append(box(((b - a) * .62, .2, .16), (x, wy(x) + .38, z + .2), mat="panel_brown", bevel=.02, segments=1))
            for k in range(r.randint(1, 3)):
                p.append(box((.07, .02, .05), (x + r.uniform(-.17, .17), wy(x) + .27, z + .23), mat="lamp_amber", bevel=.006, segments=1))
        if r.random() < .35:
            p.append(box((.14, .02, r.uniform(.18, .34)), (x + r.uniform(-.12, .12), wy(x) + .48, z + .42), mat="window_glow", bevel=.01, segments=1))
    # brass eyebrow over the windows, drooping at both ends
    brow = [(-5.55, wy(-5.55) - .1, vz(5.55) + .25), (-5.3, wy(-5.3) - .14, vz(5.3) + .8)] + [(x, wy(x) - .14, vz(x) + 1.07) for x in span(-5.0, 5.0, 30)] + [(5.3, wy(5.3) - .14, vz(5.3) + .8), (5.55, wy(5.55) - .1, vz(5.55) + .25)]
    p.append(tube(brow, .065, "brass", 8))
    # navy bulwark: the peak of the captain's cap
    bx = span(-6.9, 6.9, 56)

    def bw(x):
        z0 = vz(min(abs(x), 6.6)) + (1.0 if abs(x) < 5.2 else max(1.0 - (abs(x) - 5.2) * 1.0, .0)); y = vy(x) + .46; top = max(crown(x), z0 + .45)
        return [(y, z0), (y - .12, z0 + (top - z0) * .55), (y - .28, top), (y - .08, top + .03), (y + .3, z0 + (top - z0) * .5), (y + .75, z0)]
    p.append(loft(bx, bw, "navy_paint", .02))
    p.append(tube([(x, bw(x)[2][0] - .02, bw(x)[2][1] + .02) for x in bx], .085, "brushed_steel", 10))
    p.append(tube([(x, bw(x)[1][0] - .012, bw(x)[1][1] - .35) for x in span(-6.3, 6.3, 40)], .018, "gun_steel", 6))
    for s in (-1, 1):   # cheeks closing the wheelhouse sides
        p.append(loft(span(s * 4.98, s * 6.5, 8), lambda x: [(vy(x) + .5, vz(x) - .02), (2.4, vz(x) - .02), (2.4, vz(x) + 1.02), (vy(x) + .7, vz(x) + 1.02)], "navy_paint", .02))
        for x in (5.45, 5.9):
            p.append(box((.22, .04, .34), (s * x, vy(x) + .52, vz(x) + .45), mat="brass", bevel=.05))
            p.append(box((.14, .03, .26), (s * x, vy(x) + .5, vz(x) + .45), mat="window_glow", bevel=.04))
    # bridge roof, deckhouse, railings at the wings
    p.append(loft(span(-6.2, 6.2, 24), lambda x: [(vy(x) + .7, vz(x) + .9), (2.6, vz(x) + .9), (2.6, vz(x) + 1.05), (vy(x) + .7, vz(x) + 1.05)], "dark_enamel"))
    p.append(box((5.2, 2.2, .7), (0, .6, 9.3), mat="navy_paint", bevel=.12))
    p.append(box((5.5, 2.5, .1), (0, .6, 9.7), mat="cream_enamel", bevel=.04))
    for s in (-1, 1):
        rail = [(s * x, bw(x)[2][0] + .12, bw(x)[2][1] + .52) for x in span(4.5, 6.85, 10)]
        p.append(tube(rail, .032, "brushed_steel", 8))
        p.append(tube([(a, b, c - .24) for a, b, c in rail], .022, "brushed_steel", 6))
        for a, b, c in rail[::2]: p.append(rod((a, b, c - .56), (a, b, c), .026, sides=8, bevel=.004))
    # masts, yardarms, beacons
    for x, y, z0, h, lamp in ((-5.35, -.6, 8.9, 1.75, "lamp_red"), (5.35, -.6, 8.9, 1.85, "lamp_red"), (-6.3, .2, 8.3, 1.6, None), (6.45, -.3, 8.35, 1.4, "lamp_amber"), (0, -.9, 10.25, 1.3, "lamp_amber"), (-4.2, .8, 9.5, 2.6, None), (4.2, .8, 9.5, 1.7, None)):
        p += [cyl(.16, .14, (x, y, z0 + .05), mat="gun_steel", bevel=.02, sides=16), cyl(.12, h * .6, (x, y, z0 + h * .3), mat="brushed_steel", sides=10, r2=.07), cyl(.055, h * .45, (x, y, z0 + h * .8), mat="brushed_steel", sides=8)]
        for k, w in ((.45, .5), (.68, .3)):
            p.append(rod((x - w / 2, y, z0 + h * k), (x + w / 2, y, z0 + h * k), .018, sides=6, bevel=.003))
            p += [sphere(.035, (x - w / 2, y, z0 + h * k), mat="gun_steel", rings=4), sphere(.035, (x + w / 2, y, z0 + h * k), mat="gun_steel", rings=4)]
        p.append(lathe([(0, 0), (.14, .02), (.15, .06), (.05, .1)], (x, y, z0 + h * .58), mat="gun_steel", sides=12))
        if lamp: p += [sphere(.14, (x, y, z0 + h + .1), mat=lamp, rings=6), cyl(.07, .06, (x, y, z0 + h + .02), mat="brass", sides=10), torus(.17, .012, y, (x, z0 + h + .1), "dark_steel", 16, 5)]
    for x in (-3.3, 3.4):   # searchlights on the roof
        p += [cyl(.09, .35, (x, -.9, 9.55 - (x > 0) * 0), mat="dark_steel", sides=10), lathe([(0, .35), (.2, .25), (.26, 0), (.21, -.03)], (x, -1.05, 9.85), FWD, "brushed_steel", 20), cyl(.19, .02, (x, -1.05, 9.85), FWD, "glass_amber", sides=20)]
    return p


def crest():
    """Winged anchor in gold, standing proud of the bulwark: a few big solid shapes with dark gaps, to be read from the deck."""
    p = []; z = 9.52; y = vy(0) + .02
    def plate(pts, d=.2, dy=0.0): return prism(pts, d, (0, y + dy, 0), mat="gold_trim", bevel=.035, segments=1)
    p.append(torus(.2, .085, y - .02, (0, z + .66), "gold_trim", 20, 8))
    p.append(plate([(-.11, z + .5), (.11, z + .5), (.17, z - .6), (-.17, z - .6)], .26, -.02))
    p.append(plate([(-.5, z + .22), (.5, z + .22), (.5, z + .4), (-.5, z + .4)], .22, -.02))
    half = [(0, -.82), (.32, -.66), (.62, -.42), (.82, -.04), (.92, -.1), (.84, .2), (.5, -.06), (.62, -.1), (.46, -.36), (.18, -.54), (0, -.56)]
    p.append(plate([(a, z + b) for a, b in half] + [(-a, z + b) for a, b in half[-2:0:-1]], .2, -.01))
    for s in (-1, 1):   # wings: three broad feathers each, a clear gap between
        for x0, x1, z0, h in ((.3, 2.55, .34, .24), (.6, 2.2, .02, .22), (.96, 1.82, -.28, .2)):
            pts = [(x0, z + z0 - h / 2), (x0 + .08, z + z0 + h / 2 - .02), (x1 - .12, z + z0 + h / 2 + .06), (x1 + .08, z + z0 + h / 2 + .03), (x1 - .24, z + z0 - h / 2), (x0 + .2, z + z0 - h / 2 - .03)]
            p.append(plate([(s * a, b) for a, b in pts], .16))
    return p


def housing():
    """The drum that holds the lens: rings, clamps, trunnions, pipes, lanterns."""
    p = []
    p.append(lathe([(2.62, 0), (2.66, .3), (2.82, .36), (2.98, .28), (3.02, -.3), (3.16, -.4)], (0, 0, LZ), FWD, "dark_steel", 72, bevel=.02))
    p.append(lathe([(2.98, -.55), (3.3, -.5), (3.38, -1.2)], (0, 0, LZ), FWD, "dark_enamel", 8, smooth=20, bevel=.04))
    p.append(torus(2.74, .12, -.36, (0, LZ), "brass", 96, 10))
    p.append(torus(2.55, .055, -.22, (0, LZ), "brushed_steel", 96, 8))
    p.append(torus(3.07, .07, -.27, (0, LZ), "gun_steel", 96, 8))
    p.append(bolt_ring(44, 2.9, -.34, (0, LZ), .045, mat="brass"))
    for a in (38, 142, 218, 322, 90):     # brass clamps gripping the ring
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        p.append(box((.3, .34, .5), (2.79 * c, -.38, LZ + 2.79 * s), (0, 90 - a, 0), "brass", .05))
        p.append(bolts([(2.79 * c + d * s, -.55, LZ + 2.79 * s - d * c) for d in (-.07, .07)], .05, .04, (0, -1, 0)))
    for sx in (-1, 1):
        # trunnion: the shutter hinge
        for r, d, x, m in ((.46, .28, 2.92, "brass"), (.34, .5, 3.08, "dark_steel"), (.42, .2, 3.36, "brass"), (.24, .14, 3.5, "brushed_steel"), (.1, .1, 3.6, "brass")):
            p.append(cyl(r, d, (sx * x, -.45, LZ), (0, 90, 0), m, .035, 28))
        p.append(bolts([(sx * 3.47, -.45 + .32 * math.cos(TAU * i / 8), LZ + .32 * math.sin(TAU * i / 8)) for i in range(8)], .035, .03, (sx, 0, 0), "gun_steel"))
        p.append(box((.55, .7, .5), (sx * 3.2, -.05, LZ), mat="dark_steel", bevel=.08))
        # the brass pipes that sweep down from the trunnion and under the lens
        for r0, rr, y in ((3.22, .095, -.62), (2.96, .055, -.72)):
            pts = [(sx * r0 * math.cos(math.radians(a)), y, LZ + r0 * math.sin(math.radians(a)) * .96) for a in range(-8, -57, -6)]
            p.append(tube(pts, rr, "brass", 12, smooth=3))
            e = pts[-1]; d = (Vector(pts[-1]) - Vector(pts[-2])).normalized()
            p.append(rod(Vector(e) - d * .1, Vector(e) + d * .45, rr * 1.7, "brass", 16, .03))
            p.append(rod(Vector(e) + d * .4, Vector(e) + d * .75, rr * 1.2, "gun_steel", 12, .02))
            p.append(box((.14, .42, .14), (pts[4][0], y + .2, pts[4][2]), mat="gun_steel", bevel=.02))
        # lantern boxes above the trunnions
        x = sx * 3.0
        p.append(box((.5, .45, 1.05), (x, -.35, LZ + 1.35), mat="dark_steel", bevel=.07))
        for dz in (-.24, .24):
            p.append(box((.34, .08, .4), (x, -.6, LZ + 1.35 + dz), mat="brass", bevel=.05))
            p.append(box((.22, .05, .28), (x, -.635, LZ + 1.35 + dz), mat="glass_amber", bevel=.03))
            p.append(sphere(.05, (x, -.62, LZ + 1.35 + dz), mat="lamp_amber", rings=5))
        # corrugated hoses to the shoulders
        for dz, yy, rr in ((.25, -.2, .19), (-.35, -.05, .15)):
            p.append(hose([(sx * 3.1, -.1, LZ + dz), (sx * 3.6, yy - .4, LZ + dz - .55), (sx * 4.3, yy - .5, LZ + dz - .72), (sx * 5.0, -.9, LZ - .65 + dz * .3), (sx * 5.45, -.8, LZ - .1)], rr, "rubber_black", ribs=7))
            p.append(rod((sx * 3.0, -.1, LZ + dz), (sx * 3.34, -.3, LZ + dz - .2), rr * 1.3, "brass", 14, .025))
    # amber tell-tale under the visor
    p += [box((.62, .5, .3), (0, -1.0, LZ + 3.05), mat="dark_steel", bevel=.05), box((.4, .06, .17), (0, -1.27, LZ + 3.04), mat="lamp_amber", bevel=.03)]
    for x in (-.24, .24): p.append(box((.035, .08, .24), (x, -1.29, LZ + 3.04), mat="brass", bevel=.008, segments=1))
    return p


ARCH = [(-3.05, 0), (-3.05, 2.3), (-2.35, 2.92), (2.35, 2.92), (3.05, 2.3), (3.05, 0)]


def hull_body():
    p = []
    # the engine block, split round the tunnel
    p.append(prism([(-4.9, -2.2), (-3.45, -2.2), (-3.45, 2.6), (-2.6, 3.45), (2.6, 3.45), (3.45, 2.6), (3.45, -2.2), (4.9, -2.2), (4.9, 4.0), (3.9, 7.2), (-3.9, 7.2), (-4.9, 4.0)], 3.6, (0, 2.45, 0), mat="dark_enamel", bevel=.08, segments=1))
    p.append(box((7.4, 1.0, 3.0), (0, 5.4, 6.0), mat="dark_enamel", bevel=.2))
    p.append(box((12.6, 3.0, .35), (0, 2.6, 7.2), mat="navy_paint", bevel=.08))
    # closes the bridge's underside down to the block, so no sky shows past the shoulders
    p.append(box((11.6, .5, 3.6), (0, 3.9, 5.6), mat="dark_enamel", bevel=.08))
    p.append(box((14.0, .5, 1.5), (0, 3.4, 6.55), mat="dark_enamel", bevel=.08))
    for x in (-5.3, -4.6, 4.6, 5.3): p.append(box((.16, .16, 3.3), (x, 3.62, 5.6), mat="dark_steel", bevel=.03, segments=1))
    p.append(box((7.2, 3.4, 1.9), (0, 2.5, -1.28), mat="navy_paint", bevel=.12))
    p.append(box((6.4, .14, .5), (0, .5, -.75), mat="dark_steel", bevel=.05))
    p.append(bolts([(x, .42, -.75) for x in span(-2.8, 2.8, 8)], .08, .05, (0, -1, 0)))
    # tunnel: thick chamfered frame, ribbed walls, lamps
    out = [(-3.5, 0), (-3.5, 2.48), (-2.55, 3.32), (2.55, 3.32), (3.5, 2.48), (3.5, 0)]
    frame = out + ARCH[::-1]
    p.append(prism(frame, .8, (0, .35, 0), mat="dark_steel", bevel=.07, segments=2))
    p.append(tube([(x * 1.025, -.1, z * 1.025 + .01) for x, z in ARCH], .06, "gun_steel", 8))
    p.append(tube([(x * 1.11, -.08, z * 1.11) for x, z in ARCH], .09, "dark_steel", 8))
    pts = [(-3.3, .5), (-3.3, 1.3), (-3.3, 2.1), (-3.0, 2.65), (-2.45, 3.12), (-1.2, 3.12), (0, 3.12), (1.2, 3.12), (2.45, 3.12), (3.0, 2.65), (3.3, 2.1), (3.3, 1.3), (3.3, .5)]
    p.append(bolts([(x, -.05, z) for x, z in pts], .075, .06, (0, -1, 0)))
    for k in range(5):
        y = 1.1 + k * 1.2; s = 1 - k * .025
        rib = [(x * .98 * s, z * .985 * s) for x, z in ARCH]
        p.append(prism(rib + [(x * .9, z * .93) for x, z in rib[::-1]], .2, (0, y, 0), mat="dark_steel", bevel=.03, segments=1))
        for sx in (-1, 1):
            if k % 2 == 0: p.append(box((.05, .25, .12), (sx * 2.66 * s, y, 1.9), mat="lamp_amber", bevel=.015, segments=1))
    for sx in (-1, 1): p.append(box((.35, 6, 2.6), (sx * 3.05, 3.9, 1.3), mat="panel_brown", bevel=.04))
    p.append(box((6.2, 6, .25), (0, 3.9, 2.9), mat="dark_enamel", bevel=.03))
    p.append(box((6.4, 6.6, .3), (0, 3.6, -.16), mat="dark_steel", bevel=.03))
    # no end door: the gangway tube of the level runs through here
    # louvred intakes, pilasters, pipes and lamps on both flanks
    for sx in (-1, 1):
        x = sx * 4.18
        p.append(box((1.18, .16, 2.75), (x, .62, 2.7), mat="dark_steel", bevel=.05))
        for k in range(10): p.append(box((.94, .2, .1), (x, .5, 1.52 + k * .26), (35, 0, 0), "gun_steel", .018, 1))
        for dx in (-.52, .52): p.append(box((.1, .1, 2.6), (x + dx, .5, 2.7), mat="dark_steel", bevel=.025, segments=1))
        p.append(bolts([(x + dx, .45, z) for dx in (-.52, .52) for z in (1.5, 2.3, 3.1, 3.9)], .04, .03, (0, -1, 0)))
        for px, w in ((3.6, .22), (4.95, .42)):
            p.append(box((w, .7, 6.3), (sx * px, .45, 2.0), mat="dark_steel", bevel=.07))
            p.append(box((w * .5, .1, 6.0), (sx * px, .08, 2.0), mat="navy_paint", bevel=.03, segments=1))
        for k, z in enumerate((.35, 1.7, 3.1, 4.3)):
            p.append(box((.55, .2, .18), (sx * 4.95, .12, z), mat="gun_steel", bevel=.03, segments=1))
        for dx, r in ((5.32, .13), (5.6, .08)):
            p.append(tube([(sx * dx, .9, -2), (sx * dx, .6, 1.5), (sx * dx, .5, 3.6), (sx * (dx + .15), -.2, 4.6), (sx * (dx + .1), -.3, 5.2)], r, "gun_steel", 10, smooth=4))
            for z in (.6, 2.1): p.append(cyl(r * 1.45, .14, (sx * dx, .68 if z < 1 else .57, z), mat="dark_steel", sides=12))
        p += lamp_box((sx * 3.55, -.14, 2.45), .34, .18)
        p += lamp_box((sx * 5.0, .0, 3.45), .22, .3)
        p += lamp_box((sx * 4.4, .48, 4.55), .3, .14, guard=False)
        p += lamp_box((sx * 3.55, -.14, .55), .2, .28)
        # upper flank plating with access hatches
        for z, h in ((4.7, .9), (6.15, 1.5)):
            p.append(box((1.3, .14, h - .1), (sx * 4.0, .66 if z < 5 else .9, z), mat="navy_paint", bevel=.05))
            p.append(bolts([(sx * 4.0 + dx, (.59 if z < 5 else .83), z + dz) for dx in (-.55, .55) for dz in (-h * .36, h * .36)], .04, .03, (0, -1, 0)))
        # struts carrying the bridge wings
        p.append(beam((sx * 4.6, 1.2, 4.4), (sx * 6.1, .4, 6.5), .3, .36, "dark_steel", .05))
        p.append(beam((sx * 3.9, .9, 5.9), (sx * 4.9, -.9, 6.5), .2, .24, "dark_steel", .04))
        # shoulder sponson with its bearing
        S = POSE["l"][0].copy(); S.x *= sx
        p.append(box((1.2, 3.2, .9), (sx * 5.2, -.55, S.z - 1.05), mat="navy_paint", bevel=.18))
        p.append(beam((sx * 4.4, .5, 1.6), (S.x, S.y + .3, S.z - 1.4), .3, .34, "gun_steel", .06))
        p.append(beam((sx * 4.7, .9, 3.1), (S.x, S.y + .1, S.z - 1.05), .55, .55, "dark_steel", .1))
        p.append(cyl(.98, .3, (S.x, S.y, S.z - 1.02), mat="gun_steel", bevel=.06, sides=40))
        p.append(cyl(.8, .28, (S.x, S.y, S.z - .8), mat="dark_steel", bevel=.04, sides=40))
        p.append(bolts([(S.x + .89 * math.cos(TAU * i / 18), S.y + .89 * math.sin(TAU * i / 18), S.z - .87) for i in range(18)], .05, .04))
    # keel below the deck, seen from the flanks
    p.append(loft(span(-4.9, 4.9, 2), lambda x: [(.8, -2.1), (1.8, -4.4 + abs(x) * .2), (4.2, -4.4 + abs(x) * .2), (4.4, -2.1)], "navy_paint", .1))
    # the rescue heat sensor beside the arch, and its stencil
    p += [box((.46, .25, .62), (-3.62, -.2, 1.55), mat="yellow_paint", bevel=.05), cyl(.13, .1, (-3.62, -.34, 1.65), FWD, "brass", sides=24), cyl(.095, .08, (-3.62, -.38, 1.65), FWD, "glass_amber", sides=24),
          box((.3, .02, .1), (-3.62, -.335, 1.37), mat="sign_dark", bevel=.004), text("HEAT SENSOR", .045, (-3.62, -.35, 1.37), name="t"), tube([(-3.62, -.1, 1.24), (-3.62, .0, .8), (-3.4, .1, .2)], .03, "cable_black", 8, smooth=5)]
    return p


def lens_node():
    """A red dish lit from inside: broad ridged zones parted by fine dark grooves, behind a thin wire grille. Local origin at its centre; spins about local Y."""
    p = []; dome = lambda r: .5 * (1 - (r / LR) ** 2) + .02
    edges = [.66, .98, 1.3, 1.58, 1.85, 2.1, LR]
    for (a, b), lit in zip(zip(edges, edges[1:]), (.93, .9, .86, .82, .76, .68)):     # less of each zone glows toward the rim
        za, zb = dome(a), dome(b); w = b - a; prof = lambda u: za + .012 + (zb - za) * u + .07 * math.sin(math.pi * min(u * 1.1, 1)) ** .8
        us = sorted({.035 / w, lit, .2, .4, .6, .8, 1 - .02 / w} )
        p.append(lathe([(a, za - .03), (a + .035, za + .012)], (0, 0, 0), FWD, "flare_red", 96, smooth=50))
        glass = "lens_red" if a < .7 else "lens_deep" if a < 1.5 else "lens_dim"    # hottest round the core
        for m, part in ((glass, [u for u in us if u <= lit]), ("flare_red", [u for u in us if u >= lit])):
            if len(part) > 1: p.append(lathe([(a + w * u, prof(u)) for u in part] + ([(b, zb - .03)] if m == "flare_red" else []), (0, 0, 0), FWD, m, 96, smooth=65))
    for i in range(8):
        a = TAU * i / 8 + .39
        width = .042 if i % 4 == 0 else .014     # two opposite ribs stand out, so that the eye's spin can be read
        p.append(tube([(r * math.cos(a), -dome(r) - .1, r * math.sin(a)) for r in span(.72, LR + .04, 8)], width, "dark_steel", 5))
    for r in (1.14, 1.74): p.append(torus(r, .012, -dome(r) - .1, mat="dark_steel", n=72, sides=5))
    p.append(torus(LR + .1, .09, -.03, mat="dark_steel", n=96, sides=8))
    p.append(torus(.71, .032, -dome(.71) - .08, mat="brass", n=48, sides=8))
    return join("lens", p)


def core_node():
    p = []
    p.append(lathe([(.46, .56), (.54, .62), (.62, .55), (.71, .52)], (0, 0, 0), FWD, "lens_red", 48, smooth=60))
    p.append(lathe([(.27, .60), (.36, .67), (.46, .56)], (0, 0, 0), FWD, "lamp_amber", 48, smooth=60))
    p.append(lathe([(0, .55), (.27, .60)], (0, 0, 0), FWD, "lamp_amber", 48))
    p.append(sphere(.29, (0, -.57, 0), (1, .55, 1), "lamp_globe", 12))
    for r, y in ((.47, -.60), (.63, -.56)): p.append(torus(r, .01, y, mat="brass", n=40, sides=5))
    return join("lens_core", p)


def shutter(up):
    """An armoured eyelid on the trunnion axis. Authored closed, exported swung back into the drum (open)."""
    bm = bmesh.new(); R = 2.5; nu, nv = 40, 12; flat = .46; rows = []
    for j in range(nv + 1):
        e = math.pi / 2 * j / nv
        for r in (R,):
            rows.append([bm.verts.new((r * math.cos(math.pi * i / nu), -flat * r * math.sin(math.pi * i / nu) * math.cos(e) - .12, (1 if up else -1) * (r * math.sin(math.pi * i / nu) * math.sin(e) + .012))) for i in range(nu + 1)])
    for a, b in zip(rows, rows[1:]):
        for i in range(nu): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    r_ = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    for v in [g for g in r_["geom"] if isinstance(g, bmesh.types.BMVert)]: v.co = v.co * .965
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    p = [hc.from_bmesh(bm, "lid", "dark_steel", smooth=50)]
    s = 1 if up else -1
    def pt(phi, e, k=1.012): return (k * R * math.cos(phi), -k * flat * R * math.sin(phi) * math.cos(e) - .12, s * k * (R * math.sin(phi) * math.sin(e) + .012))
    for e in (.04, .52, 1.04, 1.55):    # ribs and rivets following the lid
        p.append(tube([pt(math.pi * i / 32, e) for i in range(33)], .045 if e < .1 else .03, "brass" if e < .1 else "gun_steel", 6))
        p.append(bolts([pt(math.pi * i / 14, e + .09, 1.02) for i in range(2, 13)], .035, .03, (0, -1, s * .4)))
    for sx in (-1, 1): p.append(cyl(.3, .12, (sx * 2.5, -.12, s * .18), (0, 90, 0), "gun_steel", sides=20))
    o = join("shutter_u" if up else "shutter_l", p)
    o.data.transform(Matrix.Rotation(math.radians(-90 if up else 90), 4, "X"))
    return o


def jaw(side, which):
    """One finger of the clamp: hinge at the origin, reaching along -Y, inner teeth toward -X*which. The tip stays 2.5 from the
    hinge (the strikes are measured to it); the bulk grows outward and in depth."""
    w = which
    outline = [(-.14, -.3), (.52, -.3), (1.22, .36), (1.4, 1.22), (1.08, 2.02), (.5, 2.4), (.11, 2.48), (-.14, 2.4), (-.34, 2.2), (.08, 2.16), (.42, 1.92),
               (-.2, 1.64), (.44, 1.46), (.5, 1.26), (-.18, .98), (.46, .84), (.46, .66), (-.16, .36), (.26, .24)]
    p = [prism([(w * a, b) for a, b in outline], 1.08, rot=(90, 0, 0), mat="dark_steel", bevel=.07, segments=1)]
    plate = [(.22, -.08), (1.04, .52), (1.18, 1.22), (.9, 1.9), (.5, 2.14), (.56, 1.9), (.66, 1.3), (.66, .68), (.18, .16)]
    edge = [(.5, -.3), (1.22, .36), (1.4, 1.22), (1.08, 2.02), (.5, 2.4), (.11, 2.48), (-.12, 2.4)]
    for dz in (-.6, .6):
        p.append(prism([(w * a, b) for a, b in plate], .1, (0, 0, dz), (90, 0, 0), "rusty_steel", .035, 1))
        p.append(bolts([(w * a, -b, dz + (.05 if dz > 0 else -.05)) for a, b in ((.36, .2), (.86, .66), (.94, 1.2), (.78, 1.7))], .065, .045, (0, 0, 1 if dz > 0 else -1)))
        # the rim of the finger, scraped bright
        p.append(tube([(w * a, -b, dz * .9) for a, b in edge], .042, "brushed_steel", 6))
    p.append(sweep([(w * a * .98, -b, 0) for a, b in edge], [(-.07, -.3), (.07, -.3), (.07, .3), (-.07, .3)], "gun_steel", up=(0, 0, 1)))
    # hardened teeth: wedges proud of the body, their points ground bright
    for tip, root_a, root_b in (((-.34, 2.2), (.06, 2.4), (.16, 2.04)), ((-.26, 1.64), (.3, 1.9), (.34, 1.44)), ((-.24, .98), (.32, 1.26), (.34, .76)), ((-.22, .36), (.3, .62), (.3, .16))):
        p.append(prism([(w * a, b) for a, b in (tip, root_a, root_b)], .74, rot=(90, 0, 0), mat="brushed_steel", bevel=.03, segments=1))
        near = lambda q: (tip[0] + (q[0] - tip[0]) * .72, tip[1] + (q[1] - tip[1]) * .72)
        for dz in (-.375, .375): p.append(tube([(w * a, -b, dz) for a, b in (near(root_a), tip, near(root_b))], .032, "chrome", 5))
    for dz in (-.63, .63):
        p.append(cyl(.38, .12, (0, 0, dz), mat="gun_steel", bevel=.03, sides=28)); p.append(cyl(.15, .12, (0, 0, dz * 1.15), mat="brushed_steel", sides=16))
    return join(f"{side}_jaw_{'a' if which > 0 else 'b'}", p)


def weather(o, worn=(), oil=(), seed=3):
    """Finish a part now and then paint it: paint rubbed off at the listed distances along -Y, oil weeping from the listed seams."""
    hc.finish(o); r = np.random.RandomState(seed); me = o.data; data = me.color_attributes["masks"].data
    for v in me.vertices:
        d = -v.co.y; a = math.atan2(v.co.z, v.co.x); c = data[v.index].color; g, b = c[1], c[2]
        if any(abs(d - e) < .022 for e in worn): g = max(g, float(r.choice((.2, .55, .95), p=(.4, .3, .3))))
        for e in oil:
            run = max(0.0, math.sin(a * 11 + e * 5)) ** 6                     # a few drips reach further than the rest
            if -.05 < d - e < .07 + .32 * run and math.hypot(v.co.x, v.co.z) > .6: b = max(b, .55 + .45 * run)
        data[v.index].color = (c[0], g, b, c[3])


def banded(drum, bands, sides=56):
    """A drum in black enamel along -Y with broad gold bands; returns its parts and its radius(distance)."""
    def rad(d):
        for (r0, a), (r1, b) in zip(drum, drum[1:]):
            if a <= d <= b and b > a: return r0 + (r1 - r0) * (d - a) / (b - a)
        return drum[-2][0]
    stops = {d for a, b in bands for d in (a - .03, a, a + .05, b - .05, b, b + .03)}
    profile = sorted(set([(d, r) for r, d in drum[:-1]] + [(d, rad(d)) for d in stops]))
    p = [lathe([(r, d) for d, r in profile] + [drum[-1]], (0, 0, 0), FWD, "navy_paint", sides, smooth=40)]
    for a, b in bands:
        mid = [d for d, _ in profile if a + .06 < d < b - .06]
        p.append(lathe([(rad(a) - .02, a - .008), (rad(a) + .035, a), (rad(a + .05) + .042, a + .05)] + [(rad(d) + .042, d) for d in mid] +
                       [(rad(b - .05) + .042, b - .05), (rad(b) + .035, b), (rad(b) - .02, b + .008)], (0, 0, 0), FWD, "gold_trim", sides, smooth=50))
        for d in (a + .012, b - .012): p.append(torus(rad(d) + .036, .014, -d, mat="brass", n=sides, sides=5))       # edges rubbed to the metal
        for d in (a - .045, b + .045): p.append(torus(rad(d) + .004, .02, -d, mat="gun_steel", n=sides, sides=5))
    return p, rad


def pivot_disc(x, r, sign, mat="gun_steel"):
    p = [cyl(r, .22, (x, 0, 0), (0, 90, 0), mat, .05, 32), cyl(r * .72, .1, (x + sign * .13, 0, 0), (0, 90, 0), "dark_steel", .02, 32), cyl(r * .3, .14, (x + sign * .2, 0, 0), (0, 90, 0), "brushed_steel", .025, 20)]
    p.append(bolts([(x + sign * .17, r * .52 * math.cos(TAU * i / 6), r * .52 * math.sin(TAU * i / 6)) for i in range(6)], .05, .04, (sign, 0, 0), "brass"))
    return p


def arm(side, root):
    """side 'l' (+X) or 'r' (-X). Every segment extends along its local -Y; rotations carry the reference pose."""
    sx = 1 if side == "l" else -1; inner = -sx; L1, L2, L3 = ARM_L
    S, E, W, T, roll = POSE[side]
    E = S + (E - S).normalized() * L1; W = E + (W - E).normalized() * L2
    # l0: turntable yoke
    p = [cyl(.74, .24, (0, 0, -.56), mat="dark_steel", bevel=.05, sides=36)]
    for dx in (-.62, .62):
        p.append(prism([(-.5, -.6), (.5, -.6), (.36, .25), (-.36, .25)], .22, (dx, 0, 0), (0, 0, 90), "navy_paint", .05, 1))
        p += pivot_disc(dx * 1.14, .44, 1 if dx > 0 else -1)
    n0 = join(f"{side}0", p)
    # l1: upper arm: twin dark girders, ribbed hose, chrome ram, elbow fork
    p = [cyl(.42, 1.0, (0, 0, 0), (0, 90, 0), "dark_steel", .06, 28)]
    for dx in (-.34, .34):
        p.append(beam((dx, -.1, .08), (dx, -L1 + .25, .08), .2, .46, "dark_steel", .045))
        p.append(beam((dx * 1.34, -.9, .1), (dx * 1.34, -L1 + 1.0, .1), .06, .2, "gun_steel", .015))
        p.append(bolts([(dx * 1.45, -y, .1) for y in (1.1, 1.9, 3.6, 4.4)], .05, .04, (1 if dx > 0 else -1, 0, 0)))
    for y in (4.2, 5.1):
        p.append(box((.95, .28, .3), (0, -y, .06), mat="gun_steel", bevel=.05, segments=1))
    # the shoulder drum
    bands = ((1.1, 1.4), (1.84, 2.14), (2.58, 2.88))
    drum, _ = banded([(.55, .42), (.86, .56), (.99, .8), (1.03, 1.0), (1.01, 3.0), (.93, 3.2), (.6, 3.24)], bands)
    p += drum
    p.append(lathe([(.9, 3.18), (1.08, 3.2), (1.12, 3.27), (1.12, 3.42), (1.04, 3.5), (.55, 3.52)], (0, 0, 0), FWD, "gun_steel", 48, bevel=.02))
    p.append(bolt_ring_y(18, .93, -3.52, .06))
    # below it the link is built up in layers of plate
    for sx in (-1, 1):
        p.append(box((.14, 1.75, .98), (sx * .56, -4.28, .02), mat="navy_paint", bevel=.05, segments=1))
        p.append(box((.1, 1.3, .66), (sx * .66, -4.36, .02), mat="dark_enamel", bevel=.04, segments=1))
        p.append(box((.08, .72, .36), (sx * .73, -4.42, .02), mat="gun_steel", bevel=.03, segments=1))
        p.append(bolts([(sx * .77, -y, z) for y in (4.15, 4.7) for z in (-.1, .14)], .055, .04, (sx, 0, 0)))
        p.append(bolts([(sx * .71, -y, z) for y in (3.85, 4.9) for z in (-.22, .26)], .05, .035, (sx, 0, 0)))
    p.append(box((1.02, 1.6, .24), (0, -4.3, .5), mat="navy_paint", bevel=.08, segments=1))
    p.append(box((.7, 1.1, .14), (0, -4.4, .66), mat="dark_enamel", bevel=.05, segments=1))
    p.append(rod((0, -3.4, -.46), (0, -4.3, -.44), .34, "navy_paint", 24, .05))
    p.append(rod((0, -4.2, -.44), (0, -5.2, -.34), .24, "chrome", 20, .02))
    for y, r in ((3.55, .41), (4.22, .39)): p.append(rod((0, -y, -.45), (0, -y - .18, -.45), r, "gun_steel", 24, .03))
    p.append(box((.55, .3, .35), (0, -5.25, -.26), mat="dark_steel", bevel=.06))
    for dx, rr in ((inner * .56, .14), (inner * -.53, .1)):
        p.append(hose([(dx, .0, .45), (dx * 1.55, -.9, 1.02), (dx * 1.95, -2.2, .9), (dx * 1.6, -3.55, 1.04), (dx * 1.1, -4.9, .86), (dx * .75, -5.55, .42)], rr * 1.2, "rubber_black", ribs=6))
        p.append(rod((dx * .75, -5.5, .46), (dx * .6, -5.8, .24), rr * 1.3, "brass", 14, .02))
    for dx in (-.62, .62):
        p.append(prism([(-.36, -.42), (.36, -.2), (.36, .2), (-.36, .42), (-.62, 0)], .2, (dx, -L1, 0), (0, 0, 90), "dark_steel", .045, 1))
        p += pivot_disc(dx * 1.2 + 0, .52, 1 if dx > 0 else -1) if False else []
        p += [cyl(.54, .2, (dx * 1.1, -L1, 0), (0, 90, 0), "gun_steel", .05, 36)]
        p += [o for o in pivot_disc(dx * 1.2, .4, 1 if dx > 0 else -1)]
    n1 = join(f"{side}1", p)
    upper_bands = bands
    # l2: forearm: the striped cuff
    p = [cyl(.4, 1.0, (0, 0, 0), (0, 90, 0), "gun_steel", .05, 28)]
    cuff = ((.56, .84), (1.18, 1.46), (1.8, 2.08))
    drum, rad = banded([(0, .06), (.64, .1), (1.08, .28), (1.28, .58), (1.36, .9), (1.38, 1.5), (1.3, 2.3), (1.22, 2.55), (.6, 2.55)], cuff)
    p += drum
    for d in (.34, 2.33):   # seams with rivets
        p.append(torus(rad(d) + .005, .022, -d, mat="gun_steel", n=56, sides=6))
        p.append(bolt_ring_y(28, rad(d + .08), -d - .08, .04))
    # wrist collar
    p.append(lathe([(.7, 2.45), (1.32, 2.47), (1.39, 2.56), (1.39, 2.72), (1.29, 2.8), (.9, 2.82), (.82, 2.6)], (0, 0, 0), FWD, "dark_enamel", 48, bevel=.02))
    p.append(torus(1.39, .035, -2.64, mat="brushed_steel", n=56, sides=6))
    p.append(bolt_ring_y(16, 1.14, -2.82, .08))
    p.append(cyl(.55, .5, (0, -2.85, 0), FWD, "dark_steel", .04, 28))
    for dx in (-.55, .55):
        p.append(prism([(-.34, -.3), (.34, -.14), (.34, .14), (-.34, .3)], .16, (dx, -L2, 0), (0, 0, 90), "dark_steel", .035, 1))
        p += pivot_disc(dx * 1.14, .3, 1 if dx > 0 else -1)
    # elbow yoke carrying the ram
    A = Vector((inner * 1.65, -.12, -.2))
    p.append(beam((0, .05, .0), (A.x, A.y, A.z), .62, .52, "dark_steel", .08))
    p.append(beam((0, .05, .0), (A.x * .72, A.y * .72, A.z * .72), .78, .34, "gun_steel", .05))
    p.append(cyl(.2, .5, A, (0, 90, 0), "gun_steel", .03, 20))
    n2 = join(f"{side}2", p)
    # l3: wrist block and the jaw hinge plates
    hy = -.85
    p = [cyl(.34, 1.3, (0, 0, 0), (0, 90, 0), "dark_steel", .03, 24)]
    p += [cyl(.13, 1.42, (0, 0, 0), (0, 90, 0), "gun_steel", .02, 16)]
    p.append(box((1.1, .75, 1.3), (0, -.33, 0), mat="dark_steel", bevel=.16, segments=2))
    face = [(-1.0, .3), (-.55, -.05), (.55, -.05), (1.0, .3), (1.02, .86), (.62, 1.12), (.28, .9), (-.28, .9), (-.62, 1.12), (-1.02, .86)]
    for dz in (-.8, .8):
        p.append(prism(face, .26, (0, 0, dz), (90, 0, 0), "dark_steel", .055, 1))
        for jx in (-.5, .5):
            p.append(cyl(.22, .2, (jx, hy, dz * 1.2), mat="gun_steel", bevel=.035, sides=24)); p.append(cyl(.09, .1, (jx, hy, dz * 1.36), mat="brushed_steel", sides=12))
        p.append(bolts([(a, -b, dz + (.13 if dz > 0 else -.13)) for a, b in ((-.72, .34), (.72, .34), (-.3, .12), (.3, .12), (-.82, .76), (.82, .76))], .06, .045, (0, 0, 1 if dz > 0 else -1)))
    for jx in (-.5, .5): p.append(cyl(.15, 1.84, (jx, hy, 0), mat="brushed_steel", sides=16))
    for k in (-1, 0, 1): p.append(box((.24, .2, .9), (k * .33, -.86 + abs(k) * .06, 0), mat="gun_steel", bevel=.04, segments=1))
    B = Matrix.Rotation(math.radians(-roll), 3, "Y") @ Vector((inner * 1.55, -.3, -.2))
    p.append(beam((0, -.3, .1), B, .34, .3, "dark_steel", .05)); p.append(cyl(.18, .46, B, (0, 90, 0), "gun_steel", .03, 20))
    n3 = join(f"{side}3", p)
    ja, jb = jaw(side, 1), jaw(side, -1)
    # pose: solve local yaw / pitch for each link
    def angles(d): d = d.normalized(); return math.degrees(math.asin(max(-1, min(1, -d.z)))), math.degrees(math.atan2(d.x, -d.y))
    pitch1, yaw1 = angles(E - S)
    place(n0, root, S, (0, 0, yaw1)); place(n1, n0, (0, 0, 0), (pitch1, 0, 0))
    m1 = Matrix.Rotation(math.radians(yaw1), 3, "Z") @ Matrix.Rotation(math.radians(pitch1), 3, "X")
    pitch2, yaw2 = angles(m1.inverted() @ (W - E)); place(n2, n1, (0, -L1, 0), (pitch2, 0, yaw2))
    m2 = m1 @ Matrix.Rotation(math.radians(yaw2), 3, "Z") @ Matrix.Rotation(math.radians(pitch2), 3, "X")
    pitch3, yaw3 = angles(m2.inverted() @ T); place(n3, n2, (0, -L2, 0), (pitch3, 0, yaw3))
    n3.rotation_euler = (Matrix.Rotation(math.radians(yaw3), 3, "Z") @ Matrix.Rotation(math.radians(pitch3), 3, "X") @ Matrix.Rotation(math.radians(roll), 3, "Y")).to_euler("XYZ")
    spread = 17 if side == "l" else 9
    place(ja, n3, (.5, hy, 0), (0, 0, spread)); place(jb, n3, (-.5, hy, 0), (0, 0, -spread))
    socket_ = empty(f"socket_jaw_{side}", n3, (0, hy - 1.9, 0))
    # ram pair: cylinder from the elbow yoke, rod from the wrist, aimed at each other
    bpy.context.view_layer.update()
    a_w = n2.matrix_world @ A; b_w = n3.matrix_world @ B; dist = (b_w - a_w).length
    ca = [rod((0, -.05, 0), (0, -dist * .62, 0), .43, "navy_paint", 24, .04), cyl(.34, .56, (0, 0, 0), (0, 90, 0), "dark_steel", .06, 20), rod((0, -dist * .2, 0), (0, -dist * .42, 0), .47, "gun_steel", 24, .04)]
    for y, r in ((.3, .5), (dist * .62 - .28, .52)): ca.append(rod((0, -y, 0), (0, -y - .26, 0), r, "gun_steel", 24, .04))
    cb = [rod((0, -.05, 0), (0, -dist * .68, 0), .3, "chrome", 24, .02), cyl(.32, .52, (0, 0, 0), (0, 90, 0), "dark_steel", .06, 20), rod((0, -.12, 0), (0, -.62, 0), .4, "gun_steel", 20, .05)]
    ra, rb = join(f"{side}_ram_a", ca), join(f"{side}_ram_b", cb)
    for o, par, loc, d in ((ra, n2, A, b_w - a_w), (rb, n3, B, a_w - b_w)):
        place(o, par, loc); bpy.context.view_layer.update()
        o.rotation_euler = (par.matrix_world.to_3x3().inverted() @ d).to_track_quat("-Y", "Z").to_euler("XYZ")
    bpy.context.view_layer.update()
    for o, bands, seams in ((n1, upper_bands, (3.5,)), (n2, cuff, (2.8,))):
        edges = [d for a, b in bands for d in (a, a + .05, b - .05, b)]
        weather(o, edges, [e for a, b in bands for e in (b + .02,)] + list(seams), seed=len(side + o.name))
    for o in (ja, jb, n3): weather(o, oil=(), seed=5)
    return [n0, n1, n2, n3, ja, jb, ra, rb]


BOOM = 4.7      # one section's length; three of them carry a shoulder up to 12 m out along the bridge


def boom(side, root):
    """Three nested tubes, each with its origin at its front end and its body behind it; the last carries the shoulder."""
    S = POSE[side][0]; out = []
    for k, (r, mat) in enumerate(((.62, "navy_paint"), (.52, "dark_steel"), (.43, "brushed_steel")), 1):
        p = [rod((0, 0, 0), (0, BOOM, 0), r, mat, 32, .02)]
        if k < 3:       # gland and wiper ring where the next section comes out
            p.append(rod((0, -.02, 0), (0, .34, 0), r + .09, "gun_steel", 32, .035)); p.append(rod((0, .42, 0), (0, .5, 0), r + .05, "brass", 32, .015))
            p.append(bolt_ring(12, r + .02, -.02, r=.035))
        if k == 1:
            for y in (1.5, 2.9): p.append(rod((0, y, 0), (0, y + .14, 0), r + .05, "gun_steel", 32, .02))
        for dx in (-1, 1): p.append(rod((dx * r * .72, .1, r * .72), (dx * r * .72, BOOM - .1, r * .72), .03, "dark_steel", 8, .005))
        if k == 3:      # the carriage under the turntable
            p.append(box((1.25, 1.5, .62), (0, .1, .1), mat="dark_steel", bevel=.12, segments=2))
            p.append(cyl(.68, .26, (0, 0, .42), mat="gun_steel", bevel=.04, sides=36))
            for dx in (-.64, .64):
                p.append(box((.08, 1.1, .4), (dx, .1, .1), mat="rusty_steel", bevel=.03, segments=1))
                p.append(bolts([(dx * 1.06, y, z) for y in (-.3, .1, .5) for z in (-.02, .22)], .05, .04, (1 if dx > 0 else -1, 0, 0)))
            p.append(box((.5, .08, .16), (0, -.68, .1), mat="lamp_amber", bevel=.02, segments=1))
        out.append(place(join(f"{side}_boom{k}", p), root, (S.x, S.y, S.z - 1.0)))
    return out


def bolt_ring_y(n, R, y, r):
    """Rivets standing radially round a drum on the Y axis."""
    parts = []
    for i in range(n):
        a = TAU * i / n; parts.append(bolts([(R * math.cos(a) * .995, y, R * math.sin(a) * .995)], r, r * .7, (math.cos(a), 0, math.sin(a))))
    return join("rivets", parts)


def write_rig(root):
    bpy.context.view_layer.update()
    AX = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}
    spec = {
        "lens": dict(dof=[{"axis": AX["z"], "range": [-360, 360], "what": "spin about its own forward axis"}, {"axis": AX["y"], "range": [-8, 8], "what": "optional gaze yaw"}, {"axis": AX["x"], "range": [-8, 8], "what": "optional gaze pitch"}]),
        "lens_core": dict(dof=[{"axis": AX["z"], "range": [-360, 360]}], scale=[.6, 1.25]),
        "shutter_u": dict(dof=[{"axis": AX["x"], "range": [0, 90], "what": "0 open (as exported), 90 closed"}]),
        "shutter_l": dict(dof=[{"axis": AX["x"], "range": [-90, 0], "what": "0 open (as exported), -90 closed"}]),
    }
    for s in "lr":
        yr = [-70, 35] if s == "l" else [-35, 70]
        spec[f"{s}0"] = dict(dof=[{"axis": AX["y"], "range": yr, "what": "shoulder yaw"}])
        spec[f"{s}1"] = dict(dof=[{"axis": AX["x"], "range": [-45, 55], "what": "shoulder pitch, positive lowers"}], length=ARM_L[0])
        spec[f"{s}2"] = dict(dof=[{"axis": AX["y"], "range": [-75, 75], "what": "elbow swivel"}, {"axis": AX["x"], "range": [-20, 115], "what": "elbow pitch"}], length=ARM_L[1])
        spec[f"{s}3"] = dict(dof=[{"axis": AX["y"], "range": [-50, 50], "what": "wrist yaw"}, {"axis": AX["x"], "range": [-30, 100], "what": "wrist pitch"}, {"axis": AX["z"], "range": [-90, 90], "what": "wrist roll (applied first)"}], length=ARM_L[2])
        spec[f"{s}_jaw_a"] = dict(dof=[{"axis": AX["y"], "range": [-14, 34], "what": "positive opens; 0 is fingers parallel, -14 closes the tips"}], length=2.4)
        spec[f"{s}_jaw_b"] = dict(dof=[{"axis": AX["y"], "range": [-34, 14], "what": "negative opens"}], length=2.4)
        spec[f"{s}_ram_a"] = dict(aim_at=f"{s}_ram_b")
        spec[f"{s}_ram_b"] = dict(aim_at=f"{s}_ram_a")
    objs = {o.name: o for o in hc.family(root)}
    nodes = {}
    for name, d in spec.items():
        o = objs[name]; q = o.matrix_local.to_quaternion()
        nodes[name] = dict(parent=o.parent.name, pivot_local=eng(o.matrix_local.translation), pivot_world=eng(o.matrix_world.translation),
                           exported_rotation_xyzw=[round(q.x, 4), round(q.z, 4), round(-q.y, 4), round(q.w, 4)], **d)
    for o in hc.family(root):
        if o.name.startswith("socket_"): nodes[o.name] = dict(parent=o.parent.name, pivot_local=eng(o.matrix_local.translation), pivot_world=eng(o.matrix_world.translation))
    rig = dict(
        model="machines/captain", space="engine: metres, Y up, +Z out of the machine toward the player; origin on the deck under the lens",
        sides="l_* is the machine's own left (+X, screen right from the gangway); r_* is -X",
        arm_ik=dict(chain=["0 yaw", "1 pitch", "2 swivel+pitch", "3 yaw+pitch+roll"], segment_axis="each link extends along its local +Z at zero rotation",
                    rotation_order="local rotation = Ry(yaw) * Rx(pitch) * Rz(roll)", lengths=dict(upper=ARM_L[0], forearm=ARM_L[1], wrist_to_jaw_tip=ARM_L[2]), reach=sum(ARM_L),
                    rams="after solving, point each *_ram_a and *_ram_b local +Z at the other's pivot"),
        nodes=nodes)
    path = os.path.join(hc.ROOT, "docs", "rigs", "captain.json"); os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(rig, open(path, "w"), indent=1); print("RIG", path, flush=True)


def captain():
    top = hull_bridge()
    for o in top: o.data.transform(Matrix.Diagonal((1.07, 1, 1, 1)))
    parts = top + crest() + housing() + hull_body()
    root = join("captain", parts)
    for o, loc in ((lens_node(), (0, 0, LZ)), (core_node(), (0, 0, LZ)), (shutter(True), (0, 0, LZ)), (shutter(False), (0, 0, LZ))): place(o, root, loc)
    for s in "lr": arm(s, root); boom(s, root)
    empty("socket_beam", bpy.data.objects["lens"], (0, -.7, 0))
    empty("socket_sensor", root, (-3.62, -.45, 1.65))
    write_rig(root)
    for o in hc.family(root)[1:]:
        if o.name[0] in "lr" and o.name[1] in "0123_": print("POSE", o.name, [round(math.degrees(a)) for a in o.rotation_euler], flush=True)
    return root


# ================================================================ RETURN DRIVES
def return_drive(num="02"):
    """Cable return housing on a rail bed. 01 is handed: its conductor leaves toward -X."""
    hand = 1 if num == "02" else -1

    def H(o): return o if hand > 0 else hc.mirror(o) if True else o

    def mir(parts):
        if hand > 0: return parts
        out = []
        for o in parts: out.append(hc.mirror(o)); bpy.data.objects.remove(o)
        return out
    p = []
    # rail bed: two running rails toward the camera and behind, sleepers, cable slot
    for x in (-.62, -.24, .0):
        big = x < -.5
        p.append(box((.13 if big else .085, 3.0, .075), (x, -.45, .09), mat="rusty_steel", bevel=.012))
        p.append(box((.075 if big else .045, 3.0, .03), (x, -.45, .14), mat="gun_steel", bevel=.008, segments=1))
    for y in (-1.8, -1.15, -.5, .2, .75):
        p.append(box((1.95, .2, .06), (.05, y, .03), mat="dark_steel", bevel=.012, segments=1))
        p.append(bolts([(x, y, .06) for x in (-.8, -.42, .22, .9)], .032, .025))
    for y in (-1.6, -.95):
        p.append(box((.24, .16, .06), (-.12, y, .17), mat="gun_steel", bevel=.012))
        p.append(box((.2, .22, .1), (-.62, y + .12, .17), mat="rusty_steel", bevel=.02))
        p.append(cyl(.055, .03, (-.62, y + .12, .235), mat="brushed_steel", sides=12))
    # base frame and end posts
    for y in (-.46, .42):
        p.append(box((1.82, .12, .16), (.02, y, .16), mat="dark_steel", bevel=.02) if y > 0 else box((.9, .12, .16), (.72, y, .16), mat="dark_steel", bevel=.02))
    p.append(box((.14, .12, .3), (-.82, -.46, .22), mat="rusty_steel", bevel=.025))
    p.append(box((.12, .95, .34), (-.85, 0, .28), mat="dark_steel", bevel=.03))
    # side cheeks of the yellow shell: the arch over the sheave
    cheek = [(-.82, .12), (-.82, .62), (-.66, .93), (-.42, 1.02), (.12, 1.02), (.2, .93), (.2, .74), (.38, .58), (.44, .12), (.2, .12), (.2, .52), (.12, .6), (-.54, .6), (-.62, .52), (-.62, .12)]
    plate = [(-.73, .66), (-.62, .92), (-.45, .975), (.08, .975), (.14, .91), (.14, .72), (.3, .59), (.18, .53), (.1, .63), (-.55, .63)]
    p.append(prism(plate, .02, (0, -.49, 0), mat="yellow_paint", bevel=.006, segments=1))
    p.append(bolts([(x, -.5, z) for x, z in ((-.67, .69), (-.57, .91), (.07, .93), (.22, .6), (-.3, .66))], .018, .012, (0, -1, 0)))
    p.append(prism([(.12, .96), (.34, 1.02), (.66, .9), (.72, .74), (.62, .74), (.57, .84), (.34, .93), (.14, .88)], .34, (0, .13, 0), mat="dark_steel", bevel=.022, segments=1))
    p.append(beam((.66, .13, .8), (.66, .13, .3), .07, .14, "dark_steel", .012, up=(0, 1, 0)))
    p.append(bolts([(.34, -.045, .97), (.6, -.045, .86)], .03, .02, (0, -1, 0)))
    for y in (-.45, .43):
        p.append(prism(cheek, .075, (0, y, 0), mat="yellow_paint", bevel=.016))
        s = -1 if y < 0 else 1
        edge = [(x, y + s * .042, z) for x, z in cheek[7:9]]
        p.append(tube([(.2, y + s * .04, .93), (.2, y + s * .04, .76), (.39, y + s * .04, .59), (.45, y + s * .04, .14)], .022, "brushed_steel", 8))
        p.append(tube([(-.6, y + s * .035, .14), (-.6, y + s * .035, .5), (-.52, y + s * .035, .58), (.1, y + s * .035, .58), (.18, y + s * .035, .5), (.18, y + s * .035, .14)], .016, "dark_steel", 8))
        p.append(bolts([(x, y + s * .037, z) for x, z in ((-.77, .2), (-.77, .57), (-.6, .88), (.13, .96), (.33, .5), (.37, .2), (-.69, .2), (.27, .2))], .022, .014, (0, s, 0)))
        p.append(box((.2, .03, .1), (-.72, y + s * .045, .17), mat="rusty_steel", bevel=.008, segments=1))
        p.append(box((.24, .03, .1), (.32, y + s * .045, .17), mat="rusty_steel", bevel=.008, segments=1))
    p.append(box((.075, .85, .42), (-.78, 0, .6), mat="yellow_paint", bevel=.018))
    for k in range(5): p.append(box((.02, .5, .024), (-.825, 0, .48 + k * .06), mat="dark_steel", bevel=.005, segments=1))
    # inside: dark backing, sheave with flanges on its axle, spare brake shoes, winding
    p.append(box((.95, .06, .9), (-.2, .3, .55), mat="dark_enamel", bevel=.01, segments=1))
    for x, r, w, m in ((-.2, .235, .34, "gun_steel"), (-.41, .29, .045, "dark_steel"), (-.48, .27, .035, "rusty_steel"), (.0, .29, .045, "dark_steel"), (.07, .27, .035, "rusty_steel"), (-.2, .07, .86, "brushed_steel")):
        p.append(cyl(r, w, (x, -.16, .35), (0, 90, 0), m, .01, 28))
    for x in (-.32, -.08): p.append(torus_x(.238, .012, (x, -.16, .35), "dark_steel"))
    p.append(box((.4, .5, .2), (-.2, -.05, .66), mat="dark_steel", bevel=.04))
    for x in (-.5, -.32, -.14): p.append(box((.12, .3, .14), (x, .02, .84), mat="gun_steel", bevel=.025, segments=1))
    # winding drum behind the insulators
    p.append(cyl(.16, .22, (.05, -.17, .84), (0, 90, 0), "dark_steel", .02, 28))
    p.append(cyl(.19, .04, (-.07, -.17, .84), (0, 90, 0), "gun_steel", .01, 28))
    p.append(box((.3, .3, .2), (.08, -.1, .66), mat="rusty_steel", bevel=.035))
    # right-hand frame: grab tubes, slats, terminal tower
    for y in (-.44, .4):
        p.append(tube([(.36, y, .6), (.62, y, .6), (.7, y, .55), (.72, y, .46), (.72, y, .2)], .036, "brushed_steel", 12, smooth=4))
        for z in (.42, .32, .23): p.append(rod((.42, y, z), (.72, y, z), .019, "gun_steel", 10, .004))
        p.append(box((.13, .15, .08), (.72, y, .2), mat="dark_steel", bevel=.02))
    p.append(box((.82, .7, .14), (.78, .0, .27), mat="dark_steel", bevel=.035))
    p.append(box((.2, .34, .6), (1.13, -.12, .5), mat="rusty_steel", bevel=.035))
    p.append(box((.24, .38, .07), (1.13, -.12, .77), mat="gun_steel", bevel=.015))
    p.append(cyl(.11, .12, (1.05, -.17, .84), (0, 90, 0), "dark_steel", .02, 28))
    p.append(cyl(.06, .2, (1.13, -.17, .84), (0, 90, 0), "brass", .012, 20))
    p.append(bolts([(1.13 + dx, -.292, z) for dx in (-.06, .06) for z in (.3, .66)], .022, .016, (0, -1, 0)))
    p.append(tube([(1.13, -.12, .8), (1.16, .1, .75), (1.0, .3, .5), (.7, .36, .3)], .03, "cable_black", 10, smooth=6))
    # lifting eyes and a data plate
    p.append(box((.2, .008, .09), (-.3, -.503, .7), mat="aluminium_case", bevel=.003, segments=1))
    p.append(text("MERIDIAN  DOCK  WORKS", .0095, (-.3, -.508, .718), mat="sign_dark", font="mono.ttf", name="t"))
    p.append(text("RETURN LOAD 40 kN", .0095, (-.3, -.508, .685), mat="sign_dark", font="mono.ttf", name="t"))
    p = mir(p)
    # lettering is never mirrored
    p.append(text(f"RETURN {num}", .105, (hand * -.25, -.5008, .815), mat="sign_dark", name="t"))
    root = join(f"return_drive" if num == "02" else "return_drive_01", p)
    # torn top cover, hinged along the back edge
    r = random.Random(int(num))
    prof = [(-.83, .60), (-.805, .76), (-.71, .93), (-.56, 1.045), (-.36, 1.09), (-.27, 1.093), (-.18, 1.096), (-.1, 1.095), (-.02, 1.09), (.06, 1.07), (.13, 1.04), (.2, 1.0)]
    bm = bmesh.new(); ny = 16; rows = []
    for j in range(ny + 1):
        y = -.5 + j * .98 / ny; row = []
        for i, (x, z) in enumerate(prof):
            bite = (.02, .17, .06, .25, .1, .2, .0, .13)[(j * 3) % 8]     # the torn edge: deep and shallow bites in turn
            tear = -bite * {9: .3, 10: .65, 11: 1.0}.get(i, 0); lift = (.045 if j % 2 else -.02) if i == 11 else 0
            if j in (0, ny): lift += {6: -.03, 7: .022, 8: -.045, 9: .012, 10: -.075, 11: -.02}.get(i, 0)
            row.append(bm.verts.new((x + tear, y, z - (.02 if j in (0, ny) else 0) + lift)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(len(prof) - 1): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    for v in [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]: v.co += Vector((.004, 0, -.028))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    c = [hc.from_bmesh(bm, "shell", "yellow_paint", smooth=40)]
    for y in (-.5, .48):
        c.append(tube([(x, y, z - .02) for x, z in prof[:5]], .024, "rusty_steel", 8, smooth=4))
    for y in (-.17, .15):
        c.append(tube([(x, y, z + .006) for x, z in prof[:5]], .012, "dark_steel", 6, smooth=4))
    c.append(bolts([(-.775, y, .83) for y in (-.4, -.05, .33)], .022, .015, (-.9, 0, .45)))
    for y in (-.3, .25): c.append(cyl(.035, .14, (-.83, y, .61), FWD, "gun_steel", .006, 14))
    c = mir(c)
    cover = join("cover" if num == "02" else "cover", c, (hand * -.83, 0, .61))
    cover.name = "cover"; hc.parent(cover, root)
    # conductor: three white insulators and the stranded copper they carry
    k = [cyl(.1, .1, (.18, -.17, .84), (0, 90, 0), "dark_steel", .015, 28)]
    for i in range(3):
        k.append(lathe([(.07, -.042), (.135, -.038), (.168, -.012), (.168, .012), (.135, .038), (.07, .042)], (.265 + i * .09, -.17, .84), (0, 90, 0), "ceramic", 28, smooth=70))
    k.append(cyl(.115, .09, (.55, -.17, .84), (0, 90, 0), "gun_steel", .018, 32))
    k.append(bolt_ring_x(6, .08, .598, (-.17, .84), .014))
    for i in range(9):      # twisted strands
        a = TAU * i / 9
        k.append(tube([(x, -.17 + .034 * math.cos(a + x * 11), .84 + .034 * math.sin(a + x * 11)) for x in span(.57, 1.06, 18)], .0135, "copper", 4))
    k.append(cyl(.03, .5, (.8, -.17, .84), (0, 90, 0), "copper", .004, 12))
    for x, rr, w in ((.93, .058, .03), (.975, .066, .05)): k.append(cyl(rr, w, (x, -.17, .84), (0, 90, 0), "copper", .008, 24))
    k = mir(k)
    cond = join("conductor", k, (hand * .18, -.17, .84)); cond.name = "conductor"; hc.parent(cond, root)
    socket("socket_cut", (hand * .66, -.17, .875), to=root)
    return root


def torus_x(R, r, c, mat, n=32, sides=6):
    return tube([(c[0], c[1] + R * math.cos(a), c[2] + R * math.sin(a)) for a in (TAU * i / n for i in range(n))], r, mat, sides, closed=True)


def bolt_ring_x(n, R, x, c, r):
    return bolts([(x, c[0] + R * math.cos(TAU * i / n), c[1] + R * math.sin(TAU * i / n)) for i in range(n)], r, r, (1, 0, 0), "brushed_steel")


def return_views(num="02"):
    h = 1 if num == "02" else -1
    return [((h * -.35, -2.7, 1.55), (0, 0, .52), 44), ((h * 1.9, -2.0, 1.4), (h * .15, 0, .55), 42), ((h * -2.2, -1.5, 1.6), (0, 0, .5), 42), ((h * .75, -1.15, 1.15), (h * .35, -.15, .82), 40)]


# ================================================================ GANGWAY BRAKE
def gangway_brake(name="gangway_brake", what="GANGWAY BRAKE", how="PIN AT FULL EXTENSION"):
    """Deck-mounted band brake on the gangway's haul cable: drum, ratchet, a tall lever with a pin hole."""
    p = [box((1.3, .9, .08), (0, 0, .04), mat="dark_steel", bevel=.015)]
    p.append(bolts([(x, y, .08) for x in (-.55, .55) for y in (-.36, .36)], .045, .035))
    for x in (-.36, .36):
        p.append(prism([(-.34, .08), (.34, .08), (.16, .62), (.05, .72), (-.13, .72), (-.24, .62)], .07, (x, 0, 0), (0, 0, 90), "navy_paint", .016))
        p.append(cyl(.11, .08, (x * 1.12, 0, .58), (0, 90, 0), "brass", .016, 16))
        p.append(bolts([(x * 1.17, .075 * math.cos(TAU * i / 4), .58 + .075 * math.sin(TAU * i / 4)) for i in range(4)], .018, .016, (1 if x > 0 else -1, 0, 0)))
    p.append(rod((0, -.24, .08), (0, -.24, .42), .022, "brushed_steel", 8, .004)); p.append(cyl(.06, .05, (0, -.24, .1), mat="gun_steel", bevel=.008, sides=12))
    # quadrant with ratchet teeth beside the lever
    qx = .56
    q = [(math.sin(a) * .62, .2 + math.cos(a) * .62) for a in (math.radians(d) for d in range(-42, 43, 6))]
    teeth = []
    for (a, b), (c, d) in zip(q, q[1:]): teeth += [(a, b), (a * .3 + c * .7, .2 + (b * .3 + d * .7 - .2) * 1.075)]
    p.append(prism(teeth + [q[-1]] + [(x * .82, .2 + (z - .2) * .82) for x, z in q[::-1]], .045, (qx, 0, 0), (0, 0, 90), "gun_steel", .007, 1))
    for y in (-.25, .25): p.append(beam((qx, y, .08), (qx, y * 1.1, .66), .045, .07, "dark_steel", .01))
    p.append(box((.3, .5, .06), (.45, 0, .11), mat="dark_steel", bevel=.012))
    p.append(box((.66, .03, .15), (0, -.385, .2), mat="yellow_paint", bevel=.008))
    for x in (-.2, .2): p.append(box((.05, .03, .12), (x, -.36, .11), mat="dark_steel", bevel=.005, segments=1))
    p.append(text(what, .036, (0, -.402, .225), mat="sign_dark", name="t"))
    p.append(text(how, .022, (0, -.402, .172), mat="sign_dark", name="t"))
    for x in (-.27, .27): p += lamp_box((x, -.43, .2), .05, .07, guard=False)
    root = join(name, p)
    d = [cyl(.25, .46, (0, 0, .58), (0, 90, 0), "gun_steel", 0, 24), cyl(.06, .86, (0, 0, .58), (0, 90, 0), "brushed_steel", 0, 12)]
    for x in (-.245, .245): d += [cyl(.34, .045, (x, 0, .58), (0, 90, 0), "rusty_steel", .01, 28), bolt_ring_x(8, .2, x + math.copysign(.024, x), (0, .58), .016)]
    for i in range(9): d.append(torus_x(.262, .021, (-.176 + i * .044, 0, .58), "dark_steel", 18, 4))
    drum = join("drum", d, (0, 0, .58)); hc.parent(drum, root)
    ly = .43
    l = [cyl(.1, .14, (ly, 0, .2), (0, 90, 0), "dark_steel", 0, 16), beam((ly, 0, .2), (ly, 0, 1.26), .075, .1, "yellow_paint", .018, up=(0, 1, 0)),
         cyl(.033, .34, (ly, 0, 1.4), mat="brushed_steel", sides=16), cyl(.046, .24, (ly, 0, 1.44), mat="rubber_black", bevel=.012, sides=20),
         sphere(.062, (ly, 0, 1.6), mat="glass_amber", rings=6),
         tube([(ly, -.04, 1.3), (ly, -.12, 1.36), (ly, -.11, 1.52), (ly, -.05, 1.55)], .014, "brushed_steel", 6, smooth=3),
         box((.05, .1, .16), (ly + .09, 0, .8), mat="gun_steel", bevel=.012), rod((ly, -.07, .84), (ly, -.07, 1.34), .009, "brushed_steel", 8, .002)]
    l.append(torus_x(.065, .022, (ly, 0, .98), "brass", 16))
    lever = join("lever", l, (ly, 0, .2)); hc.parent(lever, root)
    socket("socket_pin", (ly, -.09, .98), to=lever)
    return root


# ================================================================ GANGWAY, TUBE, WINDBREAK
def gangway():
    """10 m of deck, running along Y. 7.6 m between the walls."""
    p = [box((7.9, 10, .16), (0, 0, -.1), mat="dark_steel", bevel=.01, segments=1)]
    for x, w in ((-2.55, 2.45), (0, 2.6), (2.55, 2.45)):
        for y in span(-3.75, 3.75, 3): p.append(box((w - .03, 2.47, .024), (x, y, -.008), mat="dark_steel", bevel=.006, segments=1))
    for i in range(50):     # raised tread bars
        y = -4.9 + i * .2
        for x in (-2.75, -1.75, 1.75, 2.75): p.append(box((.82, .045, .01), (x, y, .008), mat="dark_enamel", bevel=.003, segments=1))
    for x in (-.17, .17): p.append(box((.1, 10, .004), (x, 0, .006), mat="sign_paint", bevel=.001, segments=1))
    for y in span(-3.75, 3.75, 3): p.append(bolts([(x, y + d, .004) for x in (-3.65, -1.33, 1.33, 3.65) for d in (-1.1, 1.1)], .025, .012))
    for sx in (-1, 1):
        X = sx * 3.86
        p.append(box((.3, 10, .14), (X, 0, .07), mat="rusty_steel", bevel=.025))
        for y in span(-3.75, 3.75, 3):
            p.append(box((.08, 2.36, .86), (X, y, .58), mat="panel_brown", bevel=.02))
            p.append(box((.1, .06, .72), (X - sx * .012, y, .57), mat="dark_steel", bevel=.012, segments=1))
            for dy in (-.53, .53):
                p.append(box((.03, .86, .56), (X - sx * .048, y + dy, .56), mat="dark_steel", bevel=.012, segments=1))
                p.append(box((.036, .76, .46), (X - sx * .056, y + dy, .56), mat="panel_brown", bevel=.01, segments=1))
            p.append(box((.05, 2.3, .07), (X - sx * .06, y, .19), mat="brushed_steel", bevel=.01, segments=1))
            for dy in (-1.0, 1.0): p.append(bolts([(X - sx * .045, y + dy, z) for z in (.24, .92)], .022, .016, (-sx, 0, 0)))
        for y in span(-5, 5, 4):
            yy = min(max(y, -4.93), 4.93)
            p.append(box((.17, .13, 1.06), (X - sx * .02, yy, .62), mat="dark_steel", bevel=.025))
        for y in span(-3.75, 3.75, 3):       # inverted U handrail per bay
            p.append(tube([(X, y - 1.14, .98), (X, y - 1.14, 1.15), (X, y - 1.04, 1.24), (X, y + 1.04, 1.24), (X, y + 1.14, 1.15), (X, y + 1.14, .98)], .048, "rusty_steel", 10))
            p.append(rod((X, y, .98), (X, y, 1.22), .025, "rusty_steel", 8, .004))
        p.append(tube([(X - sx * .09, -5, 1.04), (X - sx * .09, 5, 1.04)], .024, "brass", 8))
        for y in (-2.5, 2.5):
            x = X - sx * .12
            p += [box((.07, .24, .34), (x, y, .66), mat="dark_steel", bevel=.03), box((.08, .15, .25), (x - sx * .035, y, .66), mat="lamp_amber", bevel=.035)]
            for dz in (-.07, .0, .07): p.append(box((.02, .2, .016), (x - sx * .082, y, .66 + dz), mat="dark_steel", bevel=.003, segments=1))
            p.append(box((.022, .016, .3), (x - sx * .088, y, .66), mat="dark_steel", bevel=.003, segments=1))
        p.append(tube([(X + sx * .14, -5, .3), (X + sx * .14, 5, .3)], .07, "cable_black", 8))
        p.append(box((.22, 10, .5), (sx * 3.7, 0, -.43), mat="navy_paint", bevel=.03))
        for y in span(-4.4, 4.4, 8):
            p.append(box((.08, .1, .8), (X + sx * .06, y, .56), mat="dark_steel", bevel=.015, segments=1))
            p.append(box((.1, .16, .44), (sx * 3.85, y, -.43), mat="dark_steel", bevel=.02, segments=1))
        p.append(box((.05, 10, .06), (X + sx * .06, 0, .9), mat="rusty_steel", bevel=.012, segments=1))
    for y in span(-4.4, 4.4, 4):   # cross girders under the deck
        p.append(box((7.4, .18, .36), (0, y, -.36), mat="dark_steel", bevel=.03, segments=1))
    for sx in (-1, 1): p.append(beam((sx * .4, -4.6, -.5), (sx * 3.3, 4.6, -.5), .14, .14, "dark_steel", .02))
    return join("gangway_10m", p)


def transfer_tube():
    """10 m of glass-roofed walkway along Y, floor top at z=0, 3.2 m wide."""
    p = [box((3.3, 10, .3), (0, 0, -.16), mat="dark_enamel", bevel=.05), box((2.7, 10, .03), (0, 0, .0), mat="dark_steel", bevel=.004, segments=1)]
    for i in range(33): p.append(box((2.2, .05, .008), (0, -4.8 + i * .3, .018), mat="dark_enamel", bevel=.002, segments=1))
    for sx in (-1, 1):
        for y in span(-4, 4, 4):
            p.append(box((.05, .7, .13), (sx * 1.51, y, .2), mat="dark_steel", bevel=.012, segments=1))
            p.append(box((.03, .6, .06), (sx * 1.48, y, .2), mat="lamp_amber", bevel=.008, segments=1))
        for y in span(-5, 5, 5):
            p.append(beam((sx * 1.3, min(max(y, -4.9), 4.9), -.42), (sx * .2, min(max(y, -4.9), 4.9), -1.2), .1, .12, "dark_steel", .015))
    p.append(rod((0, -5, -1.2), (0, 5, -1.2), .2, "navy_paint", 12, .02))
    R, cz = 1.65, 1.35
    def arc(y, r=R, a0=-18, a1=198, n=20): return [(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), y, cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    for i, y in enumerate(span(-5, 5, 5)):
        yy = min(max(y, -4.94), 4.94)
        p.append(sweep(arc(yy), [(-.06, -.07), (.06, -.07), (.06, .07), (-.06, .07)], "dark_steel", up=(0, 1, 0)))
        for a, b, c in (arc(yy)[0], arc(yy)[-1]): p.append(rod((a, b, -.2), (a, b, c), .075, "dark_steel", 8, .01))
    for a in (22, 58, 90, 122, 158):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        p.append(rod(((R - .02) * c, -5, cz + (R - .02) * s), ((R - .02) * c, 5, cz + (R - .02) * s), .025, "gun_steel", 8, .004))
    for a in (40, 140):   # warm strip lamps under the roof
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        for y in span(-4, 4, 4):
            p.append(box((.14, 1.3, .07), ((R - .09) * c, y, cz + (R - .09) * s), (0, 90 - a, 0), "dark_steel", .02, 1))
            p.append(box((.08, 1.2, .03), ((R - .14) * c, y, cz + (R - .14) * s), (0, 90 - a, 0), "lamp_warm", .01, 1))
    for sx in (-1, 1):
        p.append(box((.07, 10, .62), (sx * 1.56, 0, .31), mat="panel_brown", bevel=.015))
        p.append(rod((sx * 1.52, -5, .96), (sx * 1.52, 5, .96), .032, "brushed_steel", 10, .005))
        for y in span(-4.5, 4.5, 9): p.append(rod((sx * 1.55, y, .62), (sx * 1.52, y, .96), .018, "brushed_steel", 8, .003))
        p.append(rod((sx * 1.62, -5, .66), (sx * 1.62, 5, .66), .05, "dark_steel", 8, .008))
        p.append(rod((sx * 1.3, -5, -.42), (sx * 1.3, 5, -.42), .16, "dark_steel", 12, .02))
    frame = join("transfer_tube_10m", p)
    g = []
    pts = arc(0, R - .005, 0, 180, 18)
    verts = [(x, y, z) for y in (-5, 5) for x, _, z in pts]; n = len(pts)
    warm = [i for i in range(n - 1) if i < 4 or i >= n - 5]
    g.append(mesh_obj("g", verts, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1) if i not in warm], "glass_clear", 60))
    g.append(mesh_obj("g", verts, [(i, i + 1, n + i + 1, n + i) for i in warm], "glass_wired", 60))
    for sx in (-1, 1): g.append(mesh_obj("g", [(sx * 1.6, -5, .62), (sx * 1.6, 5, .62), (sx * 1.645, 5, cz), (sx * 1.645, -5, cz)], [(0, 1, 2, 3)], "glass_clear"))
    glass = join("glass", g); hc.parent(glass, frame)
    return frame


def windbreak():
    """2.4 x 2.2 m shield riding a floor track across the gangway (slides along X, 'shield' node)."""
    p = []
    for y in (-.3, .3):
        p.append(box((7.4, .09, .07), (0, y, .035), mat="rusty_steel", bevel=.012))
        p.append(box((7.4, .035, .035), (0, y, .085), mat="gun_steel", bevel=.008, segments=1))
    for x in span(-3.6, 3.6, 8): p.append(box((.14, .82, .025), (x, 0, .012), mat="dark_steel", bevel=.005, segments=1))
    for sx in (-1, 1):
        p.append(box((.16, .82, .2), (sx * 3.72, 0, .1), mat="yellow_paint", bevel=.03))
        for y in (-.3, .3): p.append(cyl(.07, .1, (sx * 3.6, y, .15), (0, 90, 0), "rubber_black", .02, 16))
    root = join("windbreak", p)
    s = []
    outline = [(-1.2, .28), (1.2, .28), (1.2, 1.92), (.92, 2.2), (-.92, 2.2), (-1.2, 1.92)]
    slot = hc.rounded_rect(1.3, .2, .08, 4, (0, 1.7))
    s.append(prism(outline, .08, mat="dark_steel", bevel=.018, holes=[slot]))
    s.append(box((1.36, .03, .24), (0, 0, 1.7), mat="glass_wired", bevel=.004))
    s.append(tube([(x, -.02, z) for x, z in outline], .05, "gun_steel", 8, closed=True))
    for x in (-.8, 0, .8):
        s.append(beam((x, -.07, .34), (x, -.07, 1.54), .1, .07, "gun_steel", .012, up=(0, 1, 0)))
        s.append(beam((x, .08, 1.5), (x, .42, .24), .09, .09, "rusty_steel", .012, up=(1, 0, 0)))
    s.append(beam((-1.1, .42, .25), (1.1, .42, .25), .1, .12, "rusty_steel", .014))
    for x in (-.4, .4):
        for z, h in ((.9, .44), (1.4, .3)):
            s.append(box((.66, .025, h), (x, -.047, z), mat="panel_brown", bevel=.008, segments=1))
            s.append(bolts([(x + dx, -.062, z + dz) for dx in (-.28, .28) for dz in (-h * .36, h * .36)], .018, .012, (0, -1, 0)))
    s.append(box((1.1, .012, .12), (0, -.05, 1.93), mat="yellow_paint", bevel=.003, segments=1))
    s.append(text("PRESSURE SHIELD", .06, (0, -.06, 1.93), mat="sign_dark", name="t"))
    for z in (.62, 1.18):
        s.append(box((2.28, .05, .1), (0, -.06, z), mat="gun_steel", bevel=.012))
        s.append(bolts([(x, -.09, z) for x in (-1.05, -.6, -.2, .2, .6, 1.05)], .03, .022, (0, -1, 0)))
    for i in range(10):
        s.append(prism([(-1.14 + i * .23, .34), (-1.02 + i * .23, .34), (-.9 + i * .23, .48), (-1.02 + i * .23, .48)], .012, (0, -.046, 0), mat="yellow_paint" if True else "", bevel=.002, segments=1))
    for x in (-.9, .9):
        s.append(box((.34, .86, .12), (x, 0, .24), mat="rusty_steel", bevel=.025))
        for y in (-.3, .3): s.append(cyl(.105, .09, (x, y, .205), FWD, "gun_steel", .018, 24))
    for sx in (-1, 1):
        s.append(tube([(sx * 1.24, -.02, .9), (sx * 1.34, -.02, .98), (sx * 1.34, -.02, 1.34), (sx * 1.24, -.02, 1.42)], .022, "brass", 8))
        s += lamp_box((sx * .98, -.09, 1.95), .09, .13)
    shield = join("shield", s); hc.parent(shield, root)
    return root


# ================================================================ TENDER
def tender():
    """About 40 m, bow toward -X, docking collar on the near (-Y) side at the origin's height."""
    def hullring(x):
        keys = [(-19, 1.2, .9, -.3), (-17, 2.8, 2.2, -.2), (-12, 4.2, 3.2, 0), (-4, 4.6, 3.5, 0), (9, 4.6, 3.5, 0), (13, 4.0, 3.2, .2), (15, 3.4, 2.8, .2)]
        for (x0, *a), (x1, *b) in zip(keys, keys[1:]):
            if x0 <= x <= x1:
                t = (x - x0) / (x1 - x0); w, h, z = (i + (j - i) * t for i, j in zip(a, b)); break
        out = []
        for i in range(20):
            a = TAU * (i + .5) / 20; c, s = math.cos(a), math.sin(a)
            out.append((w * math.copysign(abs(c) ** .6, c), z + h * math.copysign(abs(s) ** .6, s)))
        return out
    p = [loft([-19, -18, -17, -15, -12, -8, -4, 2, 9, 11, 13, 15], hullring, "cream_clean", .08)]
    def band(x0, x1, mat, k=1.012):
        return loft(span(x0, x1, 3), lambda x: [(y * k, z * k) for y, z in hullring(x)], mat, .03)
    p += [band(-11.6, -9.6, "orange_paint"), band(6.0, 8.6, "orange_paint"), band(-4.2, -3.9, "dark_steel", 1.02), band(2.2, 2.5, "dark_steel", 1.02), band(12.0, 12.5, "dark_steel", 1.02)]
    # belly skid, dorsal spine, hatches
    for z, s in ((-3.6, 1), (3.62, 0)):
        p.append(box((22, 2.6, .5), (-1, 0, z), mat="dark_enamel" if s else "cream_enamel", bevel=.18))
    for y in (-2.6, 2.6):
        p.append(tube([(-13, y, -3.0), (-11, y * 1.2, -4.4), (9, y * 1.2, -4.4), (11, y, -3.0)], .22, "orange_paint", 10))
        for x in (-8, -1, 6): p.append(rod((x, y * .9, -3.0), (x, y * 1.2, -4.3), .16, "dark_steel", 8, .02))
    # cockpit: brow and warm windows
    p.append(box((4.2, 6.0, 1.7), (-13.6, 0, 2.5), mat="cream_clean", bevel=.6, segments=3, taper=(.7, .85)))
    for i, x in enumerate((-14.7, -13.7, -12.7)):
        for s in (-1, 1):
            p.append(box((.86, .14, .72), (x, s * 2.78, 2.55), (s * -10, 0, 0), "dark_steel", .06))
            p.append(box((.68, .1, .54), (x, s * 2.86, 2.55), (s * -10, 0, 0), "window_glow", .08))
    for y in (-1.7, -.57, .57, 1.7):
        p.append(box((.14, .95, .72), (-15.55, y, 2.5), (0, 24, 0), "window_glow", .05))
        p.append(box((.1, 1.06, .84), (-15.48, y, 2.5), (0, 24, 0), "dark_steel", .03))
    for y in (-1.14, 0, 1.14): p.append(box((.2, .12, .8), (-15.62, y, 2.5), (0, 24, 0), "dark_steel", .02))
    # docking collar facing -Y
    cy = -4.55
    p.append(cyl(2.15, 1.3, (0, cy - .4, 0), FWD, "orange_paint", .12, 40))
    p.append(lathe([(1.45, 0), (1.5, .5), (1.95, .55), (2.05, .3), (2.0, 0)], (0, cy - 1.0, 0), FWD, "gun_steel", 40, bevel=.03))
    p.append(torus(1.72, .14, cy - 1.56, mat="rubber_black", n=48, sides=8))
    p.append(bolt_ring(20, 2.05, cy - 1.07, (0, 0), .1))
    p.append(cyl(1.45, .1, (0, cy - 1.06, 0), FWD, "dark_enamel", sides=40))
    p.append(torus(.55, .07, cy - 1.16, mat="brushed_steel", n=24))
    p.append(box((.55, .06, .35), (0, cy - 1.14, .85), mat="window_glow", bevel=.1))
    for a in (45, 135, 225, 315):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        p.append(box((.4, .9, .65), (2.1 * c, cy - .9, 2.1 * s), (0, 90 - a, 0), "yellow_paint", .08))
        p.append(sphere(.14, (2.1 * c, cy - 1.42, 2.1 * s), mat="lamp_amber", rings=6))
    p.append(text("RESCUE", 1.05, (-6.8, -4.585, .75), mat="sign_red", name="t"))
    p.append(text("MRT-7   LIFT HERE", .36, (-6.8, -4.585, -.5), mat="sign_dark", name="t"))
    p.append(text("RESCUE", 1.05, (-6.8, 4.585, .75), (90, 0, 180), mat="sign_red", name="t"))
    # armour strakes, hull plates with fasteners, bow bumper cage, hazard chevrons at the collar
    for s in (-1, 1):
        for z in (-1.95, 1.85):
            p.append(box((21, .22, .3), (-.5, s * 4.45, z), mat="gun_steel", bevel=.06))
        for x in (-10.6, -3.0, 4.6, 10.2):
            for z, h in ((-1.05, 1.3), (1.05, .9)):
                if x == -3.0 and z > 0 or x == -10.6: continue
                p.append(box((1.5, .1, h), (x, s * 4.56, z), mat="cream_enamel", bevel=.035, segments=1))
                p.append(bolts([(x + dx, s * 4.61, z + dz) for dx in (-.62, .62) for dz in (-h * .36, h * .36)], .06, .04, (0, s, 0)))
    for k in range(24):
        a = TAU * k / 24
        if k % 6 in (2, 3, 4): p.append(box((.3, .06, .3), (2.02 * math.cos(a), cy - 1.06, 2.02 * math.sin(a)), (0, -math.degrees(a), 0), "yellow_paint" if k % 2 else "dark_enamel", .015, 1))
    for z in (-1.7, .1):
        p.append(tube([(-15.5, -3.1, z), (-18.4, -2.0, z), (-19.8, 0, z), (-18.4, 2.0, z), (-15.5, 3.1, z)], .16, "dark_steel", 8, smooth=4))
    for y in (-2.0, 0, 2.0): p.append(rod((-18.4 if y else -19.8, y, -1.7), (-18.4 if y else -19.8, y, .1), .12, "dark_steel", 8, .02))
    # small cabin ports, handrails, hazard rungs
    for x in (3.6, 4.9, 9.6):
        for s in (-1, 1):
            p.append(torus(.42, .09, s * 4.58, (x, .7), "gun_steel", 20, 6))
            p.append(cyl(.38, .08, (x, s * 4.56, .7), FWD, "window_glow", sides=20))
    for s in (-1, 1):
        p.append(tube([(-10, s * 4.2, 2.55), (10, s * 4.2, 2.55)], .07, "yellow_paint", 6))
        for x in span(-10, 10, 10): p.append(rod((x, s * 3.9, 2.3), (x, s * 4.2, 2.55), .06, "yellow_paint", 6, .01))
        for x in (-2.9, 3.0 - 6.0 + 8.0):
            for k in range(8): p.append(box((.55, .1, .08), (x - .2, s * 4.64, -1.5 + k * .42), mat="gun_steel", bevel=.02, segments=1))
    # engines
    for y in (-2.3, 2.3):
        for z in (-1.2, 1.7):
            p.append(lathe([(1.0, 0), (1.15, .6), (.95, 1.4), (1.35, 3.0), (1.22, 3.02), (.8, 1.6), (0, 1.5)], (14.6, y, z), (0, 90, 0), "dark_steel", 28, bevel=.02))
            for d in (.25, .75): p.append(cyl(1.18, .16, (14.6 + d, y, z), (0, 90, 0), "gun_steel", sides=28))
            p.append(cyl(.75, .05, (16.2, y, z), (0, 90, 0), "lamp_cold", sides=24))
    p.append(box((1.6, 7.0, 5.6), (14.6, 0, .25), mat="dark_enamel", bevel=.4))
    # thruster quads, antennae, searchlights, beacons
    for x in (-10.5, 10.5):
        for s in (-1, 1):
            for z in (-2.3, 2.6):
                p.append(box((1.1, .7, .7), (x, s * 4.1, z), mat="dark_steel", bevel=.12))
                for dx, dz in ((-.62, 0), (.62, 0), (0, .42)): p.append(lathe([(.1, 0), (.24, .28), (.18, .28)], (x + dx, s * 4.1, z + dz), (0, -90 if dx < 0 else 90 if dx > 0 else 0, 0), "gun_steel", 10))
    p.append(cyl(.12, 3.0, (6, 0, 5.2), mat="brushed_steel", sides=8))
    p.append(sphere(.25, (6, 0, 6.8), mat="lamp_red", rings=6))
    p.append(lathe([(0, 0), (1.3, .35), (1.35, .42), (0, .15)], (1.5, 0, 4.6), (0, 25, 0), "cream_clean", 24))
    p.append(rod((1.5, 0, 3.8), (1.5, 0, 4.65), .14, "dark_steel", 8, .02))
    for x in (-15.5, -2.0):
        p.append(cyl(.35, .6, (x, -1.9 if x < -10 else -4.4, 3.35 if x < -10 else 2.9), (0, 90, 0) if x < -10 else FWD, "gun_steel", .06, 20))
    p.append(sphere(.2, (-19.1, 0, -.3), mat="lamp_amber", rings=6))
    root = join("tender", p)
    socket("socket_dock", (0, cy - 1.62, 0), to=root)
    return root


# ================================================================ STATION TRUSS
def truss():
    """20 m dark lattice arm along X: triangular chords, diagonals, conduits, a docking ring stub."""
    p = []
    ch = [(0, -1.5, -.9), (0, 1.5, -.9), (0, 0, 1.6)]
    for c in ch:
        p.append(rod((-10, c[1], c[2]), (10, c[1], c[2]), .17, "dark_steel", 10, .02))
        for x in span(-10, 10, 8): p.append(cyl(.26, .3, (min(max(x, -9.85), 9.85), c[1], c[2]), (0, 90, 0), "gun_steel", .03, 12))
    xs = span(-10, 10, 8)
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        for k in range(3):
            u, v = ch[k], ch[(k + 1) % 3]
            if i % 2: u, v = v, u
            p.append(rod((a, u[1], u[2]), (b, v[1], v[2]), .08, "dark_steel", 8, .01))
    for x in xs:
        for k in range(3):
            u, v = ch[k], ch[(k + 1) % 3]; p.append(rod((min(max(x, -9.95), 9.95), u[1], u[2]), (min(max(x, -9.95), 9.95), v[1], v[2]), .09, "dark_steel", 8, .01))
    for y, z, r in ((-.5, -.95, .11), (-.15, -.95, .07), (.35, -.95, .14)): p.append(rod((-10, y, z), (10, y, z), r, "gun_steel", 8, .02))
    p.append(box((20, .9, .06), (0, .7, -.82), mat="service_grate", bevel=.01, segments=1))
    for x in (-6, 1, 7):
        p.append(box((1.8, 1.5, 1.2), (x, 0, -.2), mat="dark_enamel", bevel=.18))
        p.append(box((.5, .05, .12), (x, -.77, .1), mat="lamp_amber", bevel=.01, segments=1))
    for x in (-6, 1, 7):
        for k in range(5): p.append(box((1.0, .04, .05), (x - .25, -.77, -.62 + k * .13), mat="gun_steel", bevel=.008, segments=1))
        for dx in (-.8, .8): p.append(box((.1, 1.6, 1.3), (x + dx, 0, -.2), mat="dark_steel", bevel=.025, segments=1))
        p.append(cyl(.28, .5, (x, 0, .65), mat="gun_steel", bevel=.04, sides=16))
    for x in (-3.4, 4.2):
        p.append(rod((x, -.4, .5), (x, -1.9, 1.3), .06, "gun_steel", 8, .01))
        p.append(lathe([(0, .02), (.45, .1), (.75, .3), (.72, .32), (.4, .14), (0, .08)], (x, -1.9, 1.3), (60, 0, 0), "cream_enamel", 24))
    for k in range(48): p.append(rod((-9.6 + k * .4, -.3, 1.62), (-9.6 + k * .4, .3, 1.62), .02, "gun_steel", 6, 0))
    for y in (-.3, .3): p.append(rod((-10, y, 1.62), (10, y, 1.62), .03, "gun_steel", 6, 0))
    for x in (-9.8, -3, 4, 9.8): p.append(sphere(.14, (x, 0, 1.85), mat="lamp_red", rings=5))
    for R, r in ((2.6, .22), (2.1, .1)): p.append(torus_x(R, r, (9.0, 0, 0), "dark_steel"))
    for a in range(0, 360, 45):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        p.append(rod((9, 0, 0), (9, 2.6 * c, 2.6 * s), .09, "gun_steel", 6, .01))
    return join("station_truss_20m", p)


# ================================================================ THE MERIDIAN
def plan(x0, x1, yf, yb, rf, rb=None, n=10):
    """Plan outline of a deck: front edge at yf, back at yb, rounded ends of radius rf (fore) / rb (aft)."""
    rb = rf if rb is None else rb; out = []
    for cx, cy, r, a in ((x1 - rb, yb - rb, rb, 0), (x0 + rf, yb - rf, rf, 90), (x0 + rf, yf + rf, rf, 180), (x1 - rb, yf + rb, rb, 270)):
        out += [(cx + r * math.cos(math.radians(a + 90 * i / n)), cy + r * math.sin(math.radians(a + 90 * i / n))) for i in range(n + 1)]
    return out


def slab(outline, z0, z1, mat, inset=0):
    n = len(outline); verts = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return mesh_obj("slab", verts, faces, mat, 30)


# The three window bays of setpieces/look_* that open into her side: (bx, by, bz) of each opening's bottom centre in this
# model. With the hull at (60, -4, 40) yaw -90 a bay sits at engine (60 + by, bz - 4, 40 + bx), yaw -90.
BAYS = ((-47.5, 2.6, 2.45),        # arrivals, flush with the dark plating, under the sheer line
        (-35.5, 4.0, 9.6),         # garden, in the plane of the deck edges
        (-26.0, 4.0, 13.6))        # muster

def in_bay(x0, x1, z0, z1):
    """Does a patch of wall reach into any bay's frame (4.78 x 2.80 round a 4.2 x 2.4 opening)?"""
    return any(x1 > bx - 2.39 and x0 < bx + 2.39 and z1 > bz - .2 and z0 < bz + 2.6 for bx, by, bz in BAYS)


def cut_bays(parts):
    """Take out of the hull everything inside a bay's room and frame, from in front of it to behind the room."""
    bpy.context.view_layer.update()
    for o in parts:
        for bx, by, bz in BAYS:
            P = [o.matrix_world @ Vector(c) for c in o.bound_box]
            lo = [min(p[i] for p in P) for i in range(3)]; hi = [max(p[i] for p in P) for i in range(3)]
            if hi[0] < bx - 2.31 or lo[0] > bx + 2.31 or hi[1] < by - 3 or lo[1] > by + 3.3 or hi[2] < bz - .17 or lo[2] > bz + 2.57: continue
            tool = prism(hc.rounded_rect(4.62, 2.74, .2, 5, (bx, bz + 1.2)), 6.3, (0, by + .15, 0), mat=o.data.materials[0].name, bevel=0)
            hc.cut(o, tool)
            if lo[1] < by - .02:        # what stands proud of the face stops at the frame's outer edge, not inside it
                front = prism(hc.rounded_rect(4.76, 2.80, .36, 6, (bx, bz + 1.2)), 3.0, (0, by - 1.505, 0), mat=o.data.materials[0].name, bevel=0)
                hc.cut(o, front)


def bay_housings():
    """The boxed surround that closes the hull up to each frame: from the frame's back to the plating behind it."""
    out = []
    for bx, by, bz in BAYS:
        ring = hc.rounded_rect(4.70, 2.78, .24, 5, (bx, bz + 1.2)); n = len(ring)
        back = by + (.55 if bz < 6 else 1.75)
        v = [(x, by + .02, z) for x, z in ring] + [(x, back, z) for x, z in ring]
        f = []
        for i in range(n):
            j = (i + 1) % n; q = (i, j, j + n, i + n)
            a, b, c = (Vector(v[k]) for k in q[:3]); out_ = Vector(((v[i][0] + v[j][0]) / 2 - bx, 0, (v[i][2] + v[j][2]) / 2 - bz - 1.2))
            f.append(q if (b - a).cross(c - a).dot(out_) > 0 else q[::-1])
        out.append(mesh_obj("housing", v, f, "cream_enamel", 40))
    return out


def liner_hull():
    """The Meridian from outside. Origin at the docking port on her near (-Y) side; bow toward -X."""
    static = []; recess = []; wins = {k: [] for k in ["a", "b", "c", "d", "e", "f", "arrivals"]}; R = random.Random(2416)

    def windows(outline, z, w, h, step, lit=.62, skip_back=True):
        """Flat panes just proud of the deck walls, grouped into circuits by position."""
        n = len(outline)
        for i in range(n):
            a = Vector((*outline[i], 0)); b = Vector((*outline[(i + 1) % n], 0)); d = b - a; L = d.length
            if L < .5: continue
            t = d / L; nrm = Vector((t.y, -t.x, 0))
            if skip_back and nrm.y > .75: continue
            count = max(int(L // step), 1)
            for k in range(count):
                c = a + t * (L * (k + .5) / count) + nrm * .12
                ww0 = min(w, L * .8); o0 = c - nrm * .08
                reach = ww0 / 2 + .18
                opened = c.y < 8 and in_bay(c.x - reach, c.x + reach, z - h / 2 - .18, z + h / 2 + .18)      # a pane a bay would half cover goes whole
                if not opened: recess.append([o0 - t * (ww0 / 2 + .18) + Vector((0, 0, z - h / 2 - .18)), o0 + t * (ww0 / 2 + .18) + Vector((0, 0, z - h / 2 - .18)), o0 + t * (ww0 / 2 + .18) + Vector((0, 0, z + h / 2 + .18)), o0 - t * (ww0 / 2 + .18) + Vector((0, 0, z + h / 2 + .18))])
                if R.random() > lit: continue
                if opened: continue
                if -9 < c.x < 9 and -1 < z < 8 and c.y < 6: continue
                key = "arrivals" if (-70 < c.x < -12 and 6 < z < 17 and c.y < 14) else "abcdef"[min(max(int((c.x + 190) / 380 * 6), 0), 5)]
                ww = min(w, L * .8)
                wins[key].append([c - t * ww / 2 + Vector((0, 0, z - h / 2)), c + t * ww / 2 + Vector((0, 0, z - h / 2)), c + t * ww / 2 + Vector((0, 0, z + h / 2)), c - t * ww / 2 + Vector((0, 0, z + h / 2))])

    def rail(outline, z, step=3.2):
        front = [(x, y) for x, y in outline]
        static.append(tube([(x, y, z + 1.15) for x, y in front], .09, "brushed_steel", 3, closed=True))
        n = len(front)
        for i in range(n):
            a = Vector((*front[i], z)); b = Vector((*front[(i + 1) % n], z)); L = (b - a).length
            if (b - a).x == 0 and a.y > 30: continue
            for k in range(int(L // step)):
                c = a.lerp(b, k / max(int(L // step), 1))
                if c.y < 30: static.append(box((.14, .14, 1.15), (c.x, c.y, z + .57), mat="brushed_steel", bevel=0))

    # hull: dark, deep, raked bow, rounded stern; lofted along X
    def hr(x):
        keys = [(-192, .5, 2, 7), (-182, 9, -8, 7.4), (-165, 17, -19, 7), (-135, 24, -27, 6), (-60, 27, -30, 6), (90, 27, -30, 6), (150, 25, -27, 6), (176, 20, -20, 6.4), (188, 11, -10, 6.4)]
        for (x0, *a), (x1, *b) in zip(keys, keys[1:]):
            if x0 <= x <= x1:
                t = (x - x0) / (x1 - x0); hw, zb, zt = (i + (j - i) * t for i, j in zip(a, b)); break
        cy = 30
        return [(cy - hw, zt), (cy - hw * 1.04, zt - 9 if zt - 9 > zb else zb + .5), (cy - hw * .8, zb + 6 if zb + 6 < zt else zt - .5), (cy - hw * .45, zb), (cy + hw * .45, zb), (cy + hw * .8, zb + 6 if zb + 6 < zt else zt - .5), (cy + hw * 1.04, zt - 9 if zt - 9 > zb else zb + .5), (cy + hw, zt)]
    hx = [-192, -187, -182, -174, -165, -150, -135, -110, -85, -60, -30, 0, 30, 60, 90, 120, 150, 164, 176, 183, 188]
    static.append(loft(hx, hr, "navy_paint", .5))
    for dz, mat, r in ((0, "cream_enamel", .9), (-4.2, "brass", .28), (-12.5, "red_paint", .7)):
        for side in (0, -1):
            static.append(tube([(x, hr(x)[side][0] + (-.2 if side == 0 else .2) if dz > -5 else hr(x)[1 if side == 0 else -2][0], hr(x)[0][1] + dz) for x in hx[2:-1]], r, mat, 6))
    # plate frames and portholes down the near side
    for x in span(-156, 168, 54):
        a, b, c = hr(x)[0], hr(x)[1], hr(x)[2]
        if abs(x) > 12: static.append(tube([(x, a[0] - .15, a[1]), (x, b[0] - .15, b[1]), (x, c[0] - .1, c[1])], .28, "navy_paint", 4))
    for row, z in enumerate((1.6, -1.7)):
        for x in span(-160, 170, 132):
            a, b = hr(x)[0], hr(x)[1]; t = (a[1] - z) / max(a[1] - b[1], .1); y = a[0] + (b[0] - a[0]) * t - .22
            if abs(x) < 11 or -142 < x < -88 or R.random() > .55: continue
            if in_bay(x - .45, x + .45, z - .45, z + .45): continue
            key = "abcdef"[min(max(int((x + 190) / 380 * 6), 0), 5)]
            wins[key].append([Vector((x - .45, y, z - .45)), Vector((x + .45, y, z - .45)), Vector((x + .45, y, z + .45)), Vector((x - .45, y, z + .45))])
    # stacked cream decks: (x0, x1, front y, back y, end radius, floor z, floors)
    decks = [(-160, 170, 4.0, 56, 20, 6.4, 3), (-142, 158, 6.5, 53.5, 18, 18.4, 3), (-118, 140, 9.5, 50.5, 16, 30.4, 2), (-96, 112, 13, 47, 15, 38.4, 2), (-70, 62, 17, 43, 12, 46.4, 1)]
    for x0, x1, yf, yb, rr, z, floors in decks:
        H = 4.0
        for f in range(floors):
            z0 = z + f * H; inset = 1.6
            static.append(slab(plan(x0 + inset, x1 - inset, yf + inset, yb - inset, rr - inset), z0, z0 + H - .7, "cream_enamel"))
            lip = plan(x0, x1, yf, yb, rr)
            static.append(slab(lip, z0 + H - .7, z0 + H, "cream_clean"))
            static.append(tube([(x, y, z0 + H - .72) for x, y in lip], .16, "dark_steel", 3, closed=True))
            wall = plan(x0 + inset, x1 - inset, yf + inset, yb - inset, rr - inset, n=12)
            windows(wall, z0 + 1.75, 1.5 if f else 1.9, 1.7, 3.0 if f else 3.6, .5)
            # sweeping cream ribs climbing the side, a tier at a time
            for x in (-137, -92, -47, 34, 79, 124):
                if x0 + rr < x < x1 - rr: static.append(box((1.3, 2.3, H + .25), (x, yf + .65, z0 + H / 2), mat="cream_enamel", bevel=.3, segments=1))
            # mullion fins between cabin bays
            for x in span(x0 + rr, x1 - rr, int((x1 - x0 - 2 * rr) // 9)):
                if abs(x) < 9 and z0 < 8: continue
                static.append(box((.5, 1.7, H - .7), (x, yf + .95, z0 + (H - .7) / 2), mat="cream_clean", bevel=0))
        rail(plan(x0 + .6, x1 - .6, yf + .6, yb - .6, rr - .6, n=8), z + floors * H)
    # the great observation lounges: tall glazed bays two decks high
    for x0, x1, yf, z in ((-132, -96, 4.6, 10.6), (96, 140, 4.6, 10.6), (-56, -18, 9.8, 28.6)):
        static.append(slab(plan(x0, x1, yf - 1.2, yf + 6, 3.5), z - 4.0, z - 3.0, "cream_clean")); static.append(slab(plan(x0, x1, yf - 1.2, yf + 6, 3.5), z + 3.3, z + 4.4, "cream_clean"))
        static.append(slab(plan(x0 + 1.2, x1 - 1.2, yf, yf + 5, 3), z - 3.0, z + 3.3, "screen_dark"))
        n = int((x1 - x0 - 6) // 2.6)
        for k in range(n + 1):
            x = x0 + 3 + (x1 - x0 - 6) * k / n
            static.append(box((.3, .5, 6.3), (x, yf - .25, z + .15), mat="cream_clean", bevel=0))
            if k < n:
                key = "arrivals" if -70 < x < -12 and z < 17 else "abcdef"[min(max(int((x + 190) / 380 * 6), 0), 5)]
                a, b = x + .25, x + (x1 - x0 - 6) / n - .25
                wins[key].append([Vector((a, yf - .15, z - 2.6)), Vector((b, yf - .15, z - 2.6)), Vector((b, yf - .15, z + 2.9)), Vector((a, yf - .15, z + 2.9))])
    # her name along the bow
    for i, ch in enumerate("MERIDIAN"):
        x = -138 + i * 6.2
        static.append(text(ch, 4.2, (x, hr(x)[1][0] - .45, -.6), mat="sign_paint", depth=.3, name="t"))
    # bridge: the curved wheelhouse high at the bow end of the decks
    for z0, x0, x1, yf, mat in ((50.4, -74, -40, 12, "navy_paint"),):
        static.append(slab(plan(x0, x1, yf, 40, 12), z0, z0 + 1.2, "cream_clean"))
        static.append(slab(plan(x0 + 2, x1 - 2, yf + 2, 38, 11), z0 + 1.2, z0 + 4.6, mat))
        static.append(slab(plan(x0 + .5, x1 - .5, yf + .5, 39, 12), z0 + 4.6, z0 + 5.6, "cream_clean"))
        windows(plan(x0 + 2, x1 - 2, yf + 2, 38, 11, n=14), z0 + 3.1, 1.7, 1.5, 2.1, .7)
    # two funnels raked aft, with bands
    for x, h in ((8, 15), (44, 13)):
        def fr(k, x=x, h=h): return [(x + k * 5 + 7.5 * math.cos(TAU * i / 24), 30 + 5 * math.sin(TAU * i / 24)) for i in range(24)]
        zs = [50.4, 50.4 + h * .55, 50.4 + h * .7, 50.4 + h * .86, 50.4 + h]
        for i, mat in enumerate(("cream_enamel", "orange_paint", "cream_clean", "navy_paint")):
            a = fr((zs[i] - 50.4) / h, x); b = fr((zs[i + 1] - 50.4) / h, x); n = 24
            static.append(mesh_obj("f", [(px, py, zs[i]) for px, py in a] + [(px, py, zs[i + 1]) for px, py in b], [(j, (j + 1) % n, (j + 1) % n + n, j + n) for j in range(n)], mat, 40))
        static.append(slab(fr(1, x), 50.4 + h - .4, 50.4 + h - .2, "screen_dark"))
        for dy in (-2, 2): static.append(rod((x + 5, 30 + dy, 50.4 + h - 1), (x + 8, 30 + dy, 50.4 + h + 3), .5, "dark_steel", 8, 0))
    # masts and antennae
    for x, z, h in ((-58, 56, 18), (-20, 50.4, 12), (82, 46.4, 16), (128, 38.4, 14), (-106, 38.4, 12)):
        static.append(cyl(.55, h, (x, 30, z + h / 2), mat="brushed_steel", r2=.15, sides=8, bevel=0))
        for k, w in ((.55, 6), (.75, 3.5)): static.append(rod((x - w / 2, 30, z + h * k), (x + w / 2, 30, z + h * k), .14, "brushed_steel", 5, 0))
        static.append(sphere(.45, (x, 30, z + h), mat="lamp_red", rings=5))
    # boat deck: rescue pods in davits along the first terrace
    for x in span(-128, 140, 15):
        if -30 < x < 14: continue
        for y in (7.6,):
            static.append(lathe([(0, -4.4), (1.2, -3.9), (1.65, -2.5), (1.65, 2.5), (1.2, 3.9), (0, 4.4)], (x, 4.6, 19.9), (0, 90, 0), "orange_paint", 14))
            static.append(box((5.0, .3, .55), (x, 2.9, 20.3), mat="screen_dark", bevel=0))
            for dx in (-3.2, 3.2): static.append(tube([(x + dx, 8.5, 18.4), (x + dx, 7.4, 22.2), (x + dx, 4.6, 22.4), (x + dx, 4.6, 21.4)], .2, "cream_clean", 5))
    # stern drive housings
    for y in (18, 42):
        for z in (-14, -1):
            static.append(lathe([(4.2, 0), (5, 3), (4.2, 6), (5.8, 13), (5.2, 13.1), (3, 7)], (180, y, z), (0, 90, 0), "dark_steel", 24))
            static.append(cyl(3.6, .3, (188, y, z), (0, 90, 0), "lamp_cold", sides=24))
    # the docking port: collar, braced vestibule back to the hull, clamps, amber lamps
    static.append(box((15, 7, 10), (0, 7.0, 2.6), mat="dark_enamel", bevel=.8))
    static.append(slab(plan(-10, 10, 2.0, 10, 3), 7.6, 8.8, "cream_clean"))
    static.append(prism([(-5.2, -.2), (-5.2, 4.4), (-3.6, 6.0), (3.6, 6.0), (5.2, 4.4), (5.2, -.2)], 4.0, (0, 2.2, 0), mat="dark_steel", bevel=.35, holes=[[(x, z) for x, z in ARCH]]))
    static.append(box((6.2, .3, 3.3), (0, 3.4, 1.6), mat="panel_brown", bevel=.05))
    static.append(tube([(x * 1.12, .15, z * 1.12) for x, z in ARCH], .22, "brushed_steel", 8))
    for x in (-4.4, 4.4):
        for z in (1.0, 2.8, 4.4):
            static.append(box((.6, .3, .35), (x, .1, z), mat="lamp_amber", bevel=.06))
    for x in (-7.5, 7.5): static.append(beam((x, 6, -4), (x * .66, 1.0, 0), 1.0, 1.2, "dark_steel", .2))
    windows(plan(-10, 10, 2.0, 10, 3), 9.6, 1.2, 1.0, 2.2, .6)
    cut_bays(static)
    static += bay_housings()
    verts = [v for q in recess for v in q]
    o = mesh_obj("recess", verts, [tuple(range(i * 4, i * 4 + 4)) for i in range(len(recess))], "screen_dark", 0)
    for poly in o.data.polygons:
        c = poly.center
        if poly.normal.y > .05 or (abs(poly.normal.y) <= .05 and poly.normal.x * c.x < 0): poly.flip()
    static.append(o)
    root = join("liner_hull", static)
    for k, quads in wins.items():
        if not quads: continue
        verts = [v for q in quads for v in q]; faces = [tuple(range(i * 4, i * 4 + 4)) for i in range(len(quads))]
        o = mesh_obj(f"windows_{k}", verts, faces, "window_glow", 0)
        for poly in o.data.polygons:        # face outward
            c = poly.center
            if poly.normal.y > .05 or (abs(poly.normal.y) <= .05 and poly.normal.x * (c.x) < 0): poly.flip()
        hc.parent(o, root)
    hc.finish(root, ao_dist=5.0, rays=10, grime=.7)
    for c in root.children: hc.finish(c, ao=False, wear=0, grime=0)
    return root


def liner_views():
    return [((-230, -330, 70), (-10, 20, 8), 45), ((0, -600, 40), (0, 20, 10), 38), ((24, -40, 8), (-10, 6, 12), 75), ((-260, -90, 90), (-80, 30, 20), 45)]


# ================================================================ PREVIEW RIGS
def light(kind, loc, energy, color, size=1.0, at=None):
    l = bpy.data.lights.new("pv", kind); l.energy = energy; l.color = color
    if kind == "AREA": l.size = size
    elif kind == "POINT": l.shadow_soft_size = size
    elif kind == "SUN": l.angle = .1
    o = bpy.data.objects.new("pv", l); bpy.context.scene.collection.objects.link(o); o.location = loc
    if kind == "POINT": l.use_shadow = energy > 100
    if at is not None: o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def render(path, eye, at, fov, size):
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("pv"); cam.clip_start = .02; cam.clip_end = 3000; co = bpy.data.objects.new("pv", cam); sc.collection.objects.link(co); sc.camera = co
    co.location = eye; co.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler(); cam.angle = math.radians(fov)
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.filepath = path; bpy.ops.render.render(write_still=True)


def studio(exposure=0.0, bg=(.008, .011, .018)):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("pv"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (*bg, 1); sc.world = w
    sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.eevee.taa_render_samples = 24; sc.eevee.use_raytracing = True
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = exposure


def prep():
    for o in list(bpy.context.scene.objects):
        if o.type != "MESH": continue
        if "masks" not in o.data.color_attributes: hc.finish(o, rays=12)
        for m in o.data.materials: hc._nodes(m)


def clone(root, loc):
    """A linked copy of a model tree, for set dressing."""
    out = []
    def go(o, par):
        c = o.copy(); bpy.context.scene.collection.objects.link(c)
        if par: c.parent = par
        out.append(c)
        for k in o.children: go(k, c)
    go(root, None); out[0].location = loc; return out[0]


def hero(views):
    """The reference composition, plus close-ups, under dock lighting."""
    hc.reset(); random.seed(5)
    captain()
    deck = gangway()
    for i in range(1, 3): clone(deck, (0, -10 * i, 0))
    deck.location = (0, -30, 0)
    d2 = return_drive("02"); d2.location = (-2.25, -17.8, 0)
    d1 = return_drive("01"); d1.location = (-1.1, -10.6, 0)
    t = transfer_tube(); t.rotation_euler = (0, 0, 0); t.location = (-12.5, -8, .3)
    clone(t, (-12.5, 2, .3))
    prep(); studio(.25)
    light("SUN", (0, 0, 20), 1.3, (.55, .68, 1.0), at=(-12, 4, 14))
    light("AREA", (-16, -20, 12), 1800, (1.0, .72, .45), 6, at=(0, -4, 4))
    light("AREA", (14, -14, 9), 1100, (.45, .62, 1.0), 5, at=(2, -4, 4))
    for y in (-22, -13): light("AREA", (0, y, 5), 90, (1.0, .7, .5), 4, at=(0, y + 2, 0))
    light("AREA", (0, -15, 13), 500, (1.0, .85, .68), 8, at=(0, 0, 5))
    light("POINT", (0, -1.9, LZ - .6), 200, (1.0, .08, .03), 1.2)
    light("POINT", (0, -2.0, 2.3), 140, (1.0, .06, .03), .8)
    light("POINT", (0, 4.5, 2.0), 260, (1.0, .07, .03), .6)
    for x in (-3.55, 3.55): light("POINT", (x, -.6, 2.4), 45, (1.0, .55, .18), .2)
    for x in (-5.0, 5.0): light("POINT", (x, -.5, 3.45), 40, (1.0, .55, .18), .2)
    for y in (-27.5, -22.5, -17.5, -12.5, -7.5, -2.5):
        for x in (-3.6, 3.6): light("POINT", (x, y, .68), 14, (1.0, .52, .16), .08)
    light("POINT", (-2.2, -19.6, 1.9), 30, (1.0, .7, .42), .3)
    for y in (-13, -5): light("POINT", (-12.5, y, 2.4), 130, (1.0, .6, .25), .3)
    cams = {
        "ref": ((-1.4, -22.0, 1.65), (-1.4, 0, 1.32), 80, (1672, 941)),
        "lens": ((-1.2, -10.5, 3.6), (0, 0, 5.2), 52, (1100, 820)),
        "crest": ((-1.0, -11.0, 7.0), (0, -1.5, 9.3), 46, (1100, 620)),
        "bridge": ((-7.5, -17, 5.5), (0, -1, 8.2), 52, (1200, 700)),
        "cuff": ((1.6, -16.0, 3.4), (4.8, -8.5, 4.2), 50, (900, 1000)),
        "cuff_r": ((-2.0, -16.0, 2.6), (-5.9, -8.5, 3.6), 50, (900, 1000)),
        "jaw": ((3.0, -15.0, 2.0), (5.8, -10.0, 2.6), 42, (1000, 900)),
        "side": ((19, -20, 9), (0, -3, 4.5), 55, (1200, 800)),
        "drive": ((-1.4, -22.0, 1.65), (-1.55, -17.8, .55), 36, (1200, 800)),
        "under": ((-2.5, -8.0, 1.7), (0, 0, 3.0), 75, (1100, 800)),
        "closed": ((-3.0, -12.0, 3.0), (0, 0, 5.0), 50, (1100, 800)),
    }
    os.makedirs(os.path.join(hc.ROOT, "tmp", "captain"), exist_ok=True)
    for v in views:
        eye, at, fov, size = cams[v]
        for n, a in (("shutter_u", 90), ("shutter_l", -90)): bpy.data.objects[n].rotation_euler.x = math.radians(a) if v == "closed" else 0
        render(os.path.join(hc.ROOT, "tmp", "captain", f"h_{v}.png"), eye, at, fov, size)
        print("SHOT", v, flush=True)
    sheets(views)


def pixels(path, size):
    im = bpy.data.images.load(path); im.scale(*size); a = np.zeros(size[0] * size[1] * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(size[1], size[0], 4)


def save(a, name):
    im = bpy.data.images.new(name, a.shape[1], a.shape[0]); a[..., 3] = 1; im.pixels.foreach_set(a.ravel()); im.filepath_raw = os.path.join(hc.PREVIEWS, name + ".png"); im.file_format = "PNG"; im.save(); print("PREVIEW", im.filepath_raw, flush=True)


def sheets(views):
    """evidence/previews: the reference above our frame, and the close-ups on one sheet."""
    os.makedirs(hc.PREVIEWS, exist_ok=True); tmp = os.path.join(hc.ROOT, "tmp", "captain")
    if "ref" in views:
        ref = glob.glob(os.path.join(hc.ROOT, "*", "*", "references", "The Captain*.png"))[0]
        save(np.concatenate([pixels(os.path.join(tmp, "h_ref.png"), (1672, 941)), pixels(ref, (1672, 941))], 0), "machines_captain_vs_reference")
    close = [v for v in views if v != "ref"]
    if len(close) > 1:
        tiles = [pixels(os.path.join(tmp, f"h_{v}.png"), (800, 600)) for v in close]
        tiles += [np.zeros((600, 800, 4), np.float32)] * (len(tiles) % 2)
        save(np.concatenate([np.concatenate(tiles[i:i + 2], 1) for i in range(0, len(tiles), 2)][::-1], 0), "machines_captain")


def shots(name, fn, views, size=(1000, 700), exposure=0.3, sun=True, lights=()):
    """Contact sheet for the other models with lights sized to the subject."""
    hc.reset(); random.seed(name); root = fn(); hc.export(name, root)
    prep(); studio(exposure, (.012, .016, .024))
    meshes = [o for o in hc.family(root) if o.type == "MESH"]; bpy.context.view_layer.update()
    P = np.array([o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]); lo, hi = P.min(0), P.max(0); c = Vector((lo + hi) / 2); R = float(np.linalg.norm(hi - lo)) / 2
    k = R * R
    light("AREA", c + Vector((-1.6, -2.0, 1.8)) * R, 60 * k, (1, .74, .48), R, at=c)
    light("AREA", c + Vector((2.2, -.6, 1.2)) * R, 40 * k, (.55, .72, 1), R, at=c)
    light("AREA", c + Vector((.5, 2.0, 1.8)) * R, 50 * k, (.55, .72, 1), R, at=c)
    if sun: light("SUN", c + Vector((0, 0, R)), .8, (1, .9, .8), at=c + Vector((.4, .7, -.5 * 0)) if False else c)
    if R < 12:
        me = bpy.data.meshes.new("fl"); z = lo[2] - .002; e = R * 14
        me.from_pydata([(c.x - e, c.y - e, z), (c.x + e, c.y - e, z), (c.x + e, c.y + e, z), (c.x - e, c.y + e, z)], [], [(0, 1, 2, 3)])
        m = bpy.data.materials.new("fl"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.035, .035, .038, 1); b.inputs["Roughness"].default_value = .45; me.materials.append(m)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("fl", me))
    tiles = []
    for i, (eye, at, fov) in enumerate(views):
        path = os.path.join(hc.ROOT, "tmp", "captain", f"s_{i}_{os.getpid()}.png"); render(path, eye, at, fov, size)
        im = bpy.data.images.load(path); a = np.zeros(size[0] * size[1] * 4, np.float32); im.pixels.foreach_get(a); tiles.append(a.reshape(size[1], size[0], 4)); bpy.data.images.remove(im); os.remove(path)
    cols = min(2, len(tiles)); rows = -(-len(tiles) // cols); sheet = np.zeros((rows * size[1], cols * size[0], 4), np.float32); sheet[..., 3] = 1
    for i, t in enumerate(tiles): y = (rows - 1 - i // cols) * size[1]; x = (i % cols) * size[0]; sheet[y:y + size[1], x:x + size[0]] = t
    im = bpy.data.images.new("sheet", cols * size[0], rows * size[1]); im.pixels.foreach_set(sheet.ravel())
    out = os.path.join(hc.PREVIEWS, name.replace("/", "_") + ".png"); os.makedirs(hc.PREVIEWS, exist_ok=True); im.filepath_raw = out; im.file_format = "PNG"; im.save(); print("PREVIEW", out, flush=True)


MODELS = {
    "machines/captain": (captain, None),
    "machines/return_drive": (lambda: return_drive("02"), return_views("02")),
    "machines/return_drive_01": (lambda: return_drive("01"), return_views("01")),
    "machines/gangway_brake": (gangway_brake, [((-2.0, -2.9, 2.0), (0, 0, .75), 42), ((3.1, -1.5, 1.6), (.1, 0, .75), 42), ((0, -3.3, 1.1), (0, 0, .8), 42), ((-1.8, 2.4, 1.9), (0, 0, .7), 42)]),
    "machines/sun_winch": (lambda: gangway_brake("sun_winch", "GARDEN SUN", "PIN AT THE HOUR WANTED"), None),
    "exterior/liner_hull": (liner_hull, liner_views()),
    "exterior/transfer_tube_10m": (transfer_tube, [((8, -9, 3), (0, 0, 1), 50), ((.5, -6.5, 1.65), (0, 2, 1.3), 75), ((11, 0, 1.2), (0, 0, 1), 55), ((-3, -8, 6), (0, 0, 1), 50)]),
    "exterior/gangway_10m": (gangway, [((-1.4, -8.0, 1.65), (.2, 3, .2), 80), ((-9, -9, 5), (0, 0, 0), 48), ((-.6, -.3, 1.3), (-3.9, 1.6, .6), 60), ((-12, -9, .9), (0, 0, -.2), 45)]),
    "exterior/windbreak": (windbreak, [((-3.2, -5.6, 2.2), (0, 0, 1), 48), ((0, -6.5, 1.65), (0, 0, 1.1), 45), ((4, 4.2, 2.6), (0, 0, 1), 48), ((2.4, -2.0, .8), (.9, 0, .45), 45)]),
    "exterior/tender": (tender, [((-34, -38, 14), (0, 0, 0), 45), ((0, -55, 3), (0, 0, 0), 45), ((38, -26, 12), (4, 0, 0), 45), ((-8, -17, 1.5), (-3, -4, 0), 55)]),
    "exterior/station_truss_20m": (truss, [((-18, -20, 8), (0, 0, 0), 45), ((0, -28, 1), (0, 0, 0), 45), ((17, -8, 4), (7, 0, 0), 45), ((-12, -5, 3), (-5, 0, 0), 50)]),
}


def main():
    want = [a for a in hc.ARGS if not a.startswith("--") and "/" in a]
    views = next((a.split("=", 1)[1].split(",") for a in hc.ARGS if a.startswith("--views=")), ["ref"])
    if "--hero" in hc.ARGS: hero(views); return
    for name, (fn, cams) in MODELS.items():
        if want and name not in want: continue
        if "--preview" in hc.ARGS and cams: shots(name, fn, cams, exposure=.9 if name.endswith("liner_hull") else .3); continue
        hc.reset(); random.seed(name); root = fn(); hc.export(name, root)
        if "--preview" in hc.ARGS: hero(["ref", "lens", "crest", "cuff", "cuff_r", "jaw", "drive", "side"])


main()
