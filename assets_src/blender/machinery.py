"""Props and machines of Chapters 1 and 3: sorting arm, pane, luggage tag, pull cable, lever post, carriage clamp, rail
hanger, recall box, the rescue tender as seen from a window, the workshop and the infirmary.

    python tools/blend.py assets_src/blender/machinery.py [names...] [--preview] [--no-export]

Authoring space: metres, Z up, front faces -Y, origin on the floor under the piece unless it hangs or is mounted.
Every moving part is a child node whose origin is its hinge. Sockets are empties named socket_*.
In the engine Blender's (x, y, z) is (x, z, -y): a hinge about Blender Y is a turn about engine Z, with the same sign.
"""
import math, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, bpy
import hc
from mathutils import Matrix, Vector

V = Vector
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


# ---------------------------------------------------------------- small helpers
def box(size, loc=(0, 0, 0), mat="cream_enamel", bevel=.005, rot=(0, 0, 0), seg=2, name="box", taper=(1, 1)):
    return hc.box(size, loc, rot, mat, bevel, seg, name, taper)


def rod(a, b, r, mat="brushed_steel", sides=12, bevel=.002, name="rod"):
    """Cylinder from a to b."""
    a, b = V(a), V(b); d = b - a; o = hc.cyl(r, d.length, mat=mat, sides=sides, bevel=bevel, name=name)
    o.data.transform(Matrix.Translation((a + b) / 2) @ Z.rotation_difference(d.normalized()).to_matrix().to_4x4()); return o


def bar(a, b, w, d, mat="dark_steel", bevel=.005, name="bar"):
    """Square bar from a to b, w across and d deep."""
    a, b = V(a), V(b); v = b - a; o = hc.box((w, d, v.length), mat=mat, bevel=bevel, segments=1, name=name)
    o.data.transform(Matrix.Translation((a + b) / 2) @ Z.rotation_difference(v.normalized()).to_matrix().to_4x4()); return o


def tube(points, r, mat="brushed_steel", sides=10, smooth=0, closed=False, name="tube"):
    return hc.tube(points, r, mat, sides=sides, smooth=smooth, closed=closed, name=name)


def disc(c, axis, r, h, mat="dark_steel", sides=20, bevel=.003, name="disc"):
    a = V(axis).normalized() * h / 2; return rod(V(c) - a, V(c) + a, r, mat, sides, bevel, name)


def ring(c, axis, R, r, mat="brushed_steel", n=32, sides=8, name="ring"):
    q = Z.rotation_difference(V(axis).normalized())
    return tube([V(c) + q @ V((R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n), 0)) for i in range(n)], r, mat, sides, closed=True, name=name)


def bolts(points, axis=(0, -1, 0), r=.008, h=.006, mat="gun_steel"):
    return hc.bolts([V(p) for p in points], r, h, axis, mat, name="bolts")


def node(name, parts, pivot=(0, 0, 0), up=None):
    o = hc.join(name, parts, origin=tuple(pivot))
    if up: hc.parent(o, up)
    return o


def sock(name, loc, to, rot=(0, 0, 0)):
    return hc.socket(name, loc, rot, to)


def rotate(parts, deg, about, axis="Z"):
    M = Matrix.Translation(about) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-V(about))
    for p in parts: p.data.transform(M)
    return parts


def label(s, size, loc, mat="sign_dark", rot=(90, 0, 0)):
    return hc.text(s, size, loc, rot, mat)


# ================================================================ Chapter 1
SHOULDER = V((0, -.06, 2.36)); LINK = .60; A0 = math.radians(70)


def sorting_arm():
    """A small cousin of the Porter: a gantry on two legs, a carriage, a folding arm whose wrist stays under the
    shoulder, two claws, two shelves and a steel tray."""
    f = []
    for s in (-1, 1):
        x = s * 1.95
        f += [box((.09, .09, 2.56), (x, .28, 1.29), "cream_enamel", .012), box((.30, .46, .025), (x, .16, .0125), "dark_steel", .006),
              bolts([(x + a * .11, .16 + b * .19, .025) for a in (-1, 1) for b in (-1, 1)], (0, 0, 1), .014, .012),
              bar((x, .28, 2.18), (x - s * .34, .24, 2.56), .045, .05, "dark_steel"), box((.13, .16, .12), (x, .25, 2.60), "gun_steel", .015),
              box((.13, .13, .05), (x, .28, .05), "gun_steel", .008)]
        # shelf carried by the leg
        cx = s * 1.35
        f += [box((.86, .62, .035), (cx, -.03, .882), "cream_enamel", .008), box((.86, .03, .055), (cx, -.34, .895), "brushed_steel", .008),
              bar((x, .28, .85), (cx - s * .38, .24, .85), .05, .04), bar((x, .28, .52), (cx, .22, .85), .04, .04),
              bar((cx + s * .36, .26, .855), (cx + s * .36, -.30, .855), .045, .035), bar((cx - s * .36, .26, .855), (cx - s * .36, -.30, .855), .045, .035),
              box((.80, .025, .12), (cx, .27, .96), "cream_enamel", .006), box((.86, .56, .025), (cx, -.0, .38), "dark_enamel", .006),
              bar((cx + s * .40, .24, .38), (x, .28, .38), .04, .04)]
        for px in (cx - s * .40, cx + s * .40):
            f += [rod((px, -.26, 0), (px, -.26, .87), .022, "brushed_steel"), disc((px, -.26, .012), Z, .035, .024, "rubber_black", 14)]
    f += [box((4.0, .09, .12), (0, .22, 2.60), "cream_enamel", .012), box((3.9, .02, .035), (0, .165, 2.635), "brushed_steel", .004),
          box((3.9, .02, .035), (0, .165, 2.565), "brushed_steel", .004), box((3.7, .012, .022), (0, .162, 2.60), "dark_steel", .002)]
    f += [box((.014, .012, .03), (-1.84 + .08 * i, .152, 2.60), "gun_steel", .002, seg=1) for i in range(47)]
    for s in (-1, 1): f.append(box((.06, .12, .16), (s * 1.62, .18, 2.60), "rubber_black", .012))
    f.append(tube([(-1.9, .28, 2.66), (-1.2, .30, 2.74), (-.4, .27, 2.66), (.5, .30, 2.75), (1.3, .27, 2.66), (1.9, .28, 2.68)], .016, "cable_black", 8, 6))
    # the tray on its pedestal
    f += [box((.72, .50, .018), (0, -.05, .888), "brushed_steel", .006), box((.74, .02, .035), (0, -.30, .91), "brushed_steel", .006),
          box((.74, .02, .035), (0, .20, .91), "brushed_steel", .006), box((.02, .50, .035), (-.37, -.05, .91), "brushed_steel", .006),
          box((.02, .50, .035), (.37, -.05, .91), "brushed_steel", .006), box((.20, .20, .84), (0, .02, .45), "cream_enamel", .02, taper=(.85, .85)),
          box((.46, .42, .03), (0, -.02, .015), "dark_steel", .006), box((.30, .30, .03), (0, -.02, .865), "gun_steel", .008),
          box((.15, .012, .09), (0, -.098, .55), "dark_enamel", .004), label("SORT 3", .03, (0, -.106, .55), "sign_paint")]
    root = node("sorting_arm", f)
    # scanner on its own post behind the tray
    sc = [rod((.30, .27, .88), (.30, .27, 1.72), .018, "brushed_steel"), tube([(.30, .27, 1.72), (.29, .26, 1.82), (.21, .22, 1.83), (.15, .19, 1.76)], .016, "brushed_steel", 10, 6),
          box((.12, .10, .08), (.30, .25, .92), "gun_steel", .012),
          hc.lathe([(.022, .07), (.04, .055), (.075, -.02), (.082, -.035), (.070, -.035), (.035, .03)], (.13, .175, 1.73), (-35, -18, 0), "cream_enamel", 28),
          hc.cyl(.052, .008, (.118, .161, 1.707), (-35, -18, 0), "lamp_amber", .001, 24)]
    node("scanner", sc, (.30, .27, 1.72), root)
    sock("socket_scan", (.11, .15, 1.69), root); sock("socket_light", (.10, .14, 1.66), root)
    # carriage
    c = [box((.30, .05, .27), (0, .125, 2.60), "cream_enamel", .014), box((.20, .15, .06), (0, .10, 2.725), "cream_enamel", .012),
         box((.16, .07, .20), (.0, .06, 2.60), "dark_enamel", .016), box((.14, .14, .045), (0, .0, 2.49), "gun_steel", .01)]
    for x in (-.10, .10):
        for z in (2.70, 2.51): c.append(disc((x, .165, z), Y, .032, .03, "gun_steel", 18))
        c.append(bolts([(x, .10, 2.53), (x, .10, 2.68)], (0, -1, 0), .011, .008))
    c += [bar((0, .09, 2.51), (0, -.0, 2.46), .08, .05, "gun_steel"), box((.09, .17, .04), (0, -.03, 2.455), "gun_steel", .008)]
    for y in (-.115, .005): c.append(box((.075, .018, .14), (0, y, 2.39), "gun_steel", .006))
    c.append(disc((0, .025, 2.64), Y, .045, .03, "brass", 20))
    car = node("carriage", c, (0, 0, 2.52), root)
    elbow = SHOULDER + V((math.sin(A0), 0, -math.cos(A0))) * LINK
    wrist = elbow + V((-math.sin(A0), 0, -math.cos(A0))) * LINK
    u = [disc(SHOULDER, Y, .052, .105, "dark_steel"), disc(SHOULDER, Y, .02, .15, "brass", 6)]
    for dy in (-.042, .042):
        u += [bar(SHOULDER + V((0, dy, 0)), elbow + V((0, dy, 0)), .055, .016, "cream_enamel", .005), disc(SHOULDER + V((0, dy, 0)), Y, .055, .018, "cream_enamel"),
              disc(elbow + V((0, dy, 0)), Y, .048, .018, "cream_enamel")]
    u += [rod(SHOULDER.lerp(elbow, .25) + V((0, -.04, 0)), SHOULDER.lerp(elbow, .25) + V((0, .04, 0)), .012, "brushed_steel"),
          rod(SHOULDER.lerp(elbow, .75) + V((0, -.04, 0)), SHOULDER.lerp(elbow, .75) + V((0, .04, 0)), .012, "brushed_steel")]
    up = node("arm_upper", u, SHOULDER, car)
    lo = [disc(elbow, Y, .038, .115, "dark_steel"), disc(elbow, Y, .016, .16, "brass", 6), bar(elbow, wrist, .05, .05, "gun_steel", .01),
          bar(elbow.lerp(wrist, .18), elbow.lerp(wrist, .82), .062, .056, "cream_enamel", .012), disc(wrist, Y, .034, .06, "gun_steel"),
          tube([elbow + V((.02, -.05, .03)), elbow.lerp(wrist, .5) + V((.03, -.075, .02)), wrist + V((.03, -.045, .04))], .007, "cable_black", 6, 8)]
    low = node("arm_lower", lo, elbow, up)
    wz = wrist.z
    wp = [disc(wrist, Y, .045, .045, "cream_enamel"), disc(wrist, Y, .016, .10, "brass", 6), box((.055, .055, .075), (wrist.x, wrist.y, wz - .045), "gun_steel", .012),
          box((.17, .07, .032), (wrist.x, wrist.y, wz - .09), "dark_steel", .008), disc((wrist.x, wrist.y - .04, wz - .045), Y, .022, .014, "lamp_amber", 14)]
    wr = node("wrist", wp, wrist, low)
    for s, name in ((-1, "claw_l"), (1, "claw_r")):
        piv = V((wrist.x + s * .06, wrist.y, wz - .095))
        path = [piv, piv + V((s * .048, 0, -.045)), piv + V((s * .058, 0, -.105)), piv + V((s * .038, 0, -.150)), piv + V((s * -.002, 0, -.168))]
        cl = [hc.sweep(path, hc.rounded_rect(.02, .06, .007, 2), "chrome", up=(0, 1, 0), smooth=40, name="finger"),
              disc(piv, Y, .017, .085, "brass", 14), box((.016, .058, .03), path[-1] + V((-s * .004, 0, 0)), "rubber_black", .005)]
        node(name, cl, piv, wr)
    sock("socket_grip", (wrist.x, wrist.y, wz - .24), wr)
    sock("socket_tray", (0, -.06, .90), root)
    sock("socket_shelf_l", (-1.35, -.06, .90), root); sock("socket_shelf_r", (1.35, -.06, .90), root)
    return root


def _pane_frame():
    """Posts, feet, rails and gaskets of the 4 x 2.4 m pane, without its glass."""
    p = []
    for x in (-1.97, -.67, .67, 1.97):
        end = abs(x) > 1
        p.append(box((.06 if end else .034, .07 if end else .045, 2.40), (x, 0, 1.20), "dark_steel", .008))
        p.append(box((.14, .30, .02), (x, 0, .01), "dark_steel", .005))
        p.append(bolts([(x + a * .045, b * .11, .02) for a in (-1, 1) for b in (-1, 1)], (0, 0, 1), .01, .008))
        p.append(bolts([(x, -.036 if end else -.024, z) for z in (.22, .62, 1.3, 1.9, 2.3)], (0, -1, 0), .008, .006, "brushed_steel"))
    p += [box((3.94, .07, .07), (0, 0, 2.365), "dark_steel", .01), box((3.94, .07, .09), (0, 0, .085), "dark_steel", .01),
          box((3.90, .012, .018), (0, -.038, .11), "brushed_steel", .003), box((3.88, .03, .014), (0, 0, 2.325), "rubber_black", .003),
          box((3.88, .03, .014), (0, 0, .137), "rubber_black", .003)]
    return p


def _pane_notice():
    return [box((.20, .006, .07), (-1.75, -.008, 2.20), "sign_paint", .002), label("SAFETY GLASS", .016, (-1.75, -.013, 2.20))]


def pane_4m():
    """Framed safety glass 4 x 2.4 m: two slim mullions clear of the tray and the shelves' middles."""
    p = _pane_frame()
    p.append(box((3.88, .008, 2.19), (0, 0, 1.23), "glass_clear", .001, seg=1))
    return node("pane_4m", p + _pane_notice())


def pane_4m_claim():
    """pane_4m with a claim window in the centre bay: a real opening 0.80 wide from 1.00 to 1.55 m."""
    p = _pane_frame()
    # glass everywhere but the window and its frame (x +-.45, z .95 to 1.60)
    for w, h, x, z in ((1.49, 2.19, -1.195, 1.23), (1.49, 2.19, 1.195, 1.23), (.90, .815, 0, .5425), (.90, .725, 0, 1.9625)):
        p.append(box((w, .008, h), (x, 0, z), "glass_clear", .001, seg=1))
    for z in (.925, 1.625):          # transoms carry the window between the mullions
        p.append(box((1.31, .045, .05), (0, 0, z), "dark_steel", .008))
    for x in (-.425, .425):
        p.append(box((.05, .075, .60), (x, 0, 1.30), "yellow_paint", .012))
        p.append(bolts([(x, -.0375, z) for z in (1.06, 1.28, 1.50)], (0, -1, 0), .009, .006, "brushed_steel"))
    p.append(box((.90, .075, .05), (0, 0, 1.575), "yellow_paint", .012))
    p.append(box((.90, .075, .03), (0, 0, .965), "yellow_paint", .008))
    p.append(box((.80, .17, .02), (0, 0, .99), "brushed_steel", .006))          # the sill, its top at 1.00
    for x in (-.30, .30):
        for s in (-1, 1):
            p.append(bar((x, s * .02, .90), (x, s * .075, .982), .016, .012, "dark_steel", .003))
    # CLAIMS over the window, read from either side
    p.append(box((.56, .02, .15), (0, 0, 1.73), "yellow_paint", .006))
    p.append(box((.03, .014, .06), (-.2, 0, 1.63), "dark_steel", .003)); p.append(box((.03, .014, .06), (.2, 0, 1.63), "dark_steel", .003))
    p.append(label("CLAIMS", .08, (0, -.0115, 1.73), "ink_black"))
    p.append(label("CLAIMS", .08, (0, .0115, 1.73), "ink_black", (90, 0, 180)))
    for x in (-.255, .255):
        p.append(bolts([(x, -.01, z) for z in (1.685, 1.775)], (0, -1, 0), .007, .004, "brushed_steel"))
    return node("pane_4m_claim", p + _pane_notice())


def lockout_hasp():
    """A red lock-out hasp clamped on lever_post's lever, padlocked, with its card. Origin and facing as lever_post.

    Everything stays above the top plate and left of x = -0.10, well clear of the pin socket at (0, -.155, .85)."""
    Zh = 1.075                                   # height on the lever rod (pivot .99, ball 1.245)
    p = [ring((0, 0, Zh), Z, .0185, .0075, "red_paint", 24, 10),
         box((.19, .034, .008), (-.108, 0, Zh + .006), "red_paint", .003), box((.19, .034, .008), (-.108, 0, Zh - .006), "red_paint", .003),
         disc((-.035, 0, Zh), Z, .006, .03, "brushed_steel", 10)]
    for x in (-.135, -.165, -.19):               # the row of padlock holes
        p.append(disc((x, 0, Zh), Z, .0075, .022, "ink_black", 10, 0))
    # the stay down to the top plate
    p += [box((.012, .03, .13), (-.105, 0, 1.012), "red_paint", .003), box((.045, .05, .012), (-.11, 0, .956), "dark_steel", .003),
          bolts([(-.122, y, .962) for y in (-.015, .015)], (0, 0, 1), .006, .005)]
    # padlock hung through the last hole
    px = -.19
    p.append(tube([(px - .016, 0, 1.045), (px - .016, 0, 1.078), (px - .009, 0, 1.091), (px, 0, 1.095), (px + .009, 0, 1.091), (px + .016, 0, 1.078), (px + .016, 0, 1.045)], .0048, "brushed_steel", 10, 4))
    p += [box((.058, .03, .052), (px, 0, 1.022), "red_paint", .009, seg=3), box((.05, .032, .006), (px, 0, 1.042), "brass", .002),
          disc((px, -.016, 1.018), Y, .008, .003, "brass", 14, 0), box((.003, .003, .012), (px, -.018, 1.016), "ink_black", 0)]
    # string and card
    cx, cy, top = -.228, -.022, .968
    w, h = .150, .118
    for dx in (-.02, .02):
        p.append(tube([(px, 0, .997), (cx + dx, cy, top - .012)], .0012, "rope", 5))
    p += [box((w, .003, h), (cx, cy, top - h / 2), "sign_paint", .001, seg=1),
          box((w, .001, .032), (cx, cy - .002, top - .030), "sign_red", 0),
          label("LOCKED OFF", .0165, (cx, cy - .0032, top - .030), "sign_paint"),
          label("KEY: CASE 44", .0145, (cx, cy - .0022, top - .066), "ink_black"),
          label("LOST PROPERTY", .012, (cx, cy - .0022, top - .096), "ink_black")]
    for dx in (-.02, .02):
        p.append(ring((cx + dx, cy - .002, top - .011), Y, .0045, .0012, "brass", 12, 5))
    return node("lockout_hasp", p)


def tag_dispenser():
    """A bench-top wire rack of blank luggage tags, 0.22 wide. Origin at the middle of its base."""
    p = [box((.22, .11, .014), (0, 0, .007), "wood_walnut", .004)]
    wire = lambda pts, r=.0035: tube(pts, r, "brushed_steel", 8)
    for x in (-.102, .102):
        p.append(wire([(x, .03, .014), (x, .022, .15), (x, .012, .172), (x, 0, .178)]))
        p.append(disc((x, .03, .017), Z, .008, .006, "brass", 12, .001))
        p.append(hc.sphere(.007, (x * 1.04, 0, .178), mat="brass", rings=6))
    p.append(wire([(-.102, 0, .178), (.102, 0, .178)], .004))
    r = random.Random(5)
    w, h = .042, .078
    for i in range(10):
        x = -.082 + .0182 * i
        top = .150 + r.uniform(-.008, .004)
        yaw = 52 + r.uniform(-7, 7)
        outline = [(-w / 2, -h), (w / 2, -h), (w / 2, -.014), (w / 4, 0), (-w / 4, 0), (-w / 2, -.014)]
        hole = [(.0035 * math.cos(a * math.pi / 4), -.009 + .0035 * math.sin(a * math.pi / 4)) for a in range(8)]
        card = hc.prism(outline, .0014, mat="card_tag", bevel=0, holes=(hole,))
        eye = ring((0, -.0012, -.009), Y, .0045, .001, "brass", 8, 4)
        string = tube([(0, -.0015, -.009), (0, -.003, .012), (0, 0, .178 - top + .005), (0, .003, .012), (0, .0015, -.009)], .0007, "rope", 4, 4)
        for o in (card, eye, string):
            o.data.transform(Matrix.Translation((x, 0, top)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")); p.append(o)
    p += [box((.15, .006, .032), (0, -.058, .022), "sign_paint", .002, seg=1), label("BLANK TAGS", .015, (0, -.0622, .022), "ink_black")]
    return node("tag_dispenser", p)


def baggage_tag_big():
    """A paper luggage tag on a string. Origin at the top of the loop; the card hangs below it."""
    w, h, top = .088, .160, -.050
    outline = [(-w / 2, top - h), (w / 2, top - h), (w / 2, top - .030), (w / 4, top), (-w / 4, top), (-w / 2, top - .030)]
    hole = [(.008 * math.cos(a * math.pi / 8), top - .018 + .008 * math.sin(a * math.pi / 8)) for a in range(16)]
    p = [hc.prism(outline, .0025, mat="card_tag", bevel=.0006, segments=1, holes=(hole,))]
    for s in (-1, 1):
        y = s * .0019; face = (90, 0, 0 if s < 0 else 180)
        p += [ring((0, y, top - .018), Y, .0105, .0022, "brass", 20, 6),
              box((w * .96, .0008, .024), (0, s * .0017, top - .051), "sign_red", 0),
              hc.text("CLAIM", .019, (0, s * .0024, top - .051), face, "sign_paint"),
              hc.text("GATE 12", .016, (0, y, top - .082), face, "ink_black")]
        x = -.033
        for i, k in enumerate((3, 1, 2, 1, 1, 3, 2, 1, 3, 1, 2)):
            p.append(box((k * .0016, .0007, .036), (x + k * .0008, y, top - .118), "ink_black", 0)); x += k * .0016 + .0032
        p.append(hc.text("A  04127", .009, (0, y, top - .146), face, "ink_black"))
    p.append(tube([(0, .002, top - .018), (-.012, .004, top + .008), (-.007, .001, -.006), (0, 0, 0), (.007, -.001, -.006), (.012, -.004, top + .008), (0, -.002, top - .018)], .0016, "rope", 6, 8))
    return node("baggage_tag_big", p)


def pull_cable():
    """Ceiling pulley, red cable, red T handle at 1.2 m. The wall is 0.30 m behind the handle."""
    W = .30
    f = [box((.20, .14, .02), (0, .05, 1.99), "dark_steel", .004), bolts([(x, .05, 1.98) for x in (-.075, .075)], (0, 0, -1), .012, .01),
         disc((0, .05, 1.915), X, .05, .022, "gun_steel", 28), ring((-.012, .05, 1.915), X, .048, .005, "gun_steel"), ring((.012, .05, 1.915), X, .048, .005, "gun_steel"),
         disc((0, .05, 1.915), X, .012, .07, "brass", 12)]
    for x in (-.028, .028): f.append(box((.008, .05, .09), (x, .05, 1.945), "dark_steel", .002))
    # the run over the pulley to the wall and down into a gland box
    f.append(tube([(0, 0, 1.87), (0, .002, 1.915), (0, .02, 1.958), (0, .05, 1.968), (0, .10, 1.955), (0, W - .03, 1.87), (0, W - .025, 1.80), (0, W - .025, 1.32)], .0065, "red_paint", 8, 6))
    f += [box((.12, .07, .15), (0, W - .035, 1.25), "cream_enamel", .012), disc((0, W - .035, 1.33), Z, .018, .025, "brass", 6),
          bolts([(x, W - .07, z) for x in (-.04, .04) for z in (1.20, 1.30)], (0, -1, 0), .007, .005, "brushed_steel")]
    # guide sleeve that swallows the cable's travel, held by a wall bracket
    f += [tube([(0, 0, 1.50), (0, 0, 1.87)], .002, "dark_steel", 6)]
    f += [hc.lathe([(.017, 1.50), (.028, 1.50), (.028, 1.53), (.021, 1.54), (.021, 1.85), (.030, 1.87), (.017, 1.87)], mat="brushed_steel", sides=24),
          box((.14, .016, .24), (0, W - .008, 1.62), "dark_steel", .004), bar((0, W - .016, 1.62), (0, .03, 1.62), .03, .035),
          bar((0, W - .016, 1.53), (0, .10, 1.61), .022, .022), ring((0, 0, 1.62), Z, .027, .008, "dark_steel", 24),
          bolts([(x, W - .016, z) for x in (-.05, .05) for z in (1.53, 1.71)], (0, -1, 0), .009, .007)]
    # sign plate beside it
    f += [box((.34, .016, .18), (.34, W - .008, 1.50), "dark_enamel", .004), box((.31, .004, .15), (.34, W - .017, 1.50), "sign_paint", .001),
          box((.31, .005, .022), (.34, W - .018, 1.556), "sign_red", .001), label("HAND RELEASE", .026, (.34, W - .021, 1.505)),
          label("PULL DOWN", .022, (.34, W - .021, 1.455)),
          bolts([(.34 + x, W - .018, 1.50 + z) for x in (-.14, .14) for z in (-.07, .07)], (0, -1, 0), .006, .004, "brushed_steel")]
    root = node("pull_cable", f)
    h = [rod((0, 0, 1.225), (0, 0, 1.86), .0075, "red_paint", 8), disc((0, 0, 1.245), Z, .019, .05, "brass", 16),
         rod((-.085, 0, 1.20), (.085, 0, 1.20), .019, "red_paint", 16, .004), disc((-.09, 0, 1.20), X, .025, .022, "red_paint", 20), disc((.09, 0, 1.20), X, .025, .022, "red_paint", 20),
         disc((0, 0, 1.215), Z, .024, .022, "red_paint", 16)]
    node("handle", h, (0, 0, 1.20), root)
    sock("socket_handle", (0, -.02, 1.20), root); sock("socket_sign", (.34, W - .024, 1.50), root)
    return root


def pin_collar(c, scale=1.0):
    """The ringed socket a bolt is fired into: white and black quarters round a raised steel collar. c is on the face."""
    c = V(c); p = [disc(c + V((0, -.002, 0)), Y, .086 * scale, .004, "sign_paint", 48, .001)]
    for q in range(4):
        a0 = math.radians(45 + 90 * q - 22.5)
        outer = [(c.x + .083 * scale * math.cos(a0 + math.radians(45) * i / 6), c.z + .083 * scale * math.sin(a0 + math.radians(45) * i / 6)) for i in range(7)]
        inner = [(c.x + .050 * scale * math.cos(a0 + math.radians(45) * i / 6), c.z + .050 * scale * math.sin(a0 + math.radians(45) * i / 6)) for i in range(7)]
        p.append(hc.prism(outer + inner[::-1], .002, (0, c.y - .0048, 0), mat="sign_dark", bevel=0))
    prof = [(.047 * scale, 0), (.046 * scale, .014), (.038 * scale, .024), (.022 * scale, .026), (.016 * scale, .018), (.015 * scale, .004)]
    p.append(hc.lathe(prof, c, (90, 0, 0), "brushed_steel", 32, smooth=40))
    p.append(disc(c + V((0, -.006, 0)), Y, .0152 * scale, .002, "ink_black", 24, 0))
    for a in range(4):
        t = math.radians(45 + 90 * a); p.append(bolts([c + V((.066 * scale * math.cos(t), -.0058, .066 * scale * math.sin(t)))], (0, -1, 0), .006, .004, "brushed_steel"))
    return p


def lever_post():
    """Floor pedestal for a sprung lever, with the ringed pin socket toward the player. Lever pivot at 0.99 m."""
    f = [box((.36, .34, .04), (0, 0, .02), "dark_steel", .01), bolts([(x, y, .04) for x in (-.14, .14) for y in (-.13, .13)], (0, 0, 1), .017, .014),
         box((.27, .25, .06), (0, 0, .07), "yellow_paint", .018), box((.21, .19, .56), (0, 0, .39), "yellow_paint", .03, seg=3, taper=(.82, .84)),
         box((.26, .23, .27), (0, 0, .80), "yellow_paint", .022, seg=3), box((.28, .25, .024), (0, 0, .938), "dark_steel", .006)]
    for x in (-.07, .07):
        f.append(bar((x, -.095, .10), (x * .82, -.08, .665), .022, .016, "yellow_paint"))
    f += [box((.21, .014, .295), (0, -.120, .8275), "brass", .004),  # hinge plate: lower edge at 0.68
          bolts([(x, -.127, z) for x in (-.09, .09) for z in (.70, .955)], (0, -1, 0), .008, .006, "brushed_steel"),
          box((.06, .06, .045), (0, 0, .972), "brass", .007), box((.012, .045, .055), (-.035, 0, .982), "brass", .003), box((.012, .045, .055), (.035, 0, .982), "brass", .003),
          disc((-.045, 0, .99), X, .012, .012, "brushed_steel", 6), disc((.045, 0, .99), X, .012, .012, "brushed_steel", 6)]
    f += pin_collar((0, -.127, .85))
    f += [disc((.095, -.085, .956), Z, .028, .014, "brushed_steel", 20), label("THROW", .034, (0, -.108, .50), "ink_black", (86, 0, 0))]
    root = node("lever_post", f)
    lever = [disc((0, 0, .99), X, .0065, .056, "brass", 12, .001), rod((0, 0, .99), (0, 0, 1.19), .0115, "brass", 14),
             disc((0, 0, 1.19), Z, .018, .04, "brass", 16), hc.sphere(.042, (0, 0, 1.245), mat="glass_amber", rings=14)]
    node("lever", lever, (0, 0, .99), root)
    arm = [hc.sphere(.024, (.095, -.085, .966), (1, 1, .9), "lamp_amber", 10)]
    arm += [tube([(.095 - .026, -.085, .962), (.095, -.085, .998), (.095 + .026, -.085, .962)], .003, "brushed_steel", 6, 6),
            tube([(.095, -.111, .962), (.095, -.085, .998), (.095, -.059, .962)], .003, "brushed_steel", 6, 6)]
    node("armed", arm, (.095, -.085, .965), root)
    sock("socket_pin", (0, -.155, .85), root); sock("socket_light", (.095, -.10, .98), root)
    return root


def chevrons(cx, y, z0, n, w, h, facing):
    """Black slanted stripes proud of a yellow face (facing is the face's outward Y or X axis)."""
    out = []
    for i in range(n):
        z = z0 + i * h * 2
        pts = [(-w / 2, z), (w / 2, z + w * .7), (w / 2, z + w * .7 + h), (-w / 2, z + h)]
        o = hc.prism(pts, .004, mat="sign_dark", bevel=0)
        if facing == "y": o.data.transform(Matrix.Translation((cx, y, 0)))
        else: o.data.transform(Matrix.Translation((cx, y, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z"))
        out.append(o)
    return out


CX, CY, JZ = -1.75, .75, 4.65


def carriage_clamp():
    """Column beside the spur and a head that closes two jaws on the Porter's carriage. Origin on the floor under the
    place the carriage stops; it comes in from the front (-Y)."""
    f = [box((.80, .80, .06), (CX, CY, .03), "dark_steel", .012), bolts([(CX + a * .31, CY + b * .31, .06) for a in (-1, 1) for b in (-1, 1)], (0, 0, 1), .032, .03),
         box((.42, .42, 5.04), (CX, CY, 2.58), "yellow_paint", .035), box((.50, .50, .07), (CX, CY, 5.065), "dark_steel", .012)]
    for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        f.append(bar((CX + a * .34, CY + b * .34, .06), (CX + a * .205, CY + b * .205, .78), .08, .08, "dark_steel", .006))
    f += chevrons(CX, CY - .212, .80, 5, .40, .085, "y")
    f += chevrons(CX + .212, CY, .80, 5, .40, .085, "x")
    f += chevrons(CX - .212, CY, .80, 5, .40, .085, "x")
    for z in (1.85, 3.1, 4.2):
        f += [box((.48, .48, .07), (CX, CY, z), "gun_steel", .008), bolts([(CX + a * .16, CY - .24, z) for a in (-1, 1)], (0, -1, 0), .016, .012)]
    # conduit down the column and the box the points' cable comes to
    f += [tube([(CX + .17, CY - .24, 4.6), (CX + .17, CY - .26, 4.2), (CX + .17, CY - .26, 1.7), (CX + .12, CY - .26, 1.45)], .022, "cable_black", 10, 6),
          box((.22, .09, .30), (CX + .03, CY - .255, 1.32), "cream_enamel", .016), disc((CX + .03, CY - .305, 1.32), Y, .045, .02, "dark_steel"),
          tube([(CX + .03, CY - .26, 1.17), (CX + .03, CY - .27, .7), (CX - .02, CY - .30, .15), (CX - .1, CY - .46, .03)], .022, "cable_black", 10, 8)]
    for z in (1.75, 2.6, 3.4, 4.05): f.append(box((.075, .08, .03), (CX + .17, CY - .235, z), "brushed_steel", .004))
    # head beam, tie rod, hinge housings and rams
    f += [box((.55 - CX, .24, .30), ((CX + .55) / 2, CY, JZ), "yellow_paint", .022), box((.58, .50, .46), (CX + .06, CY, JZ), "gun_steel", .03),
          rod((CX + .05, CY, 5.08), (-.55, CY, JZ + .12), .024, "brushed_steel", 12), disc((-.55, CY, JZ + .13), Y, .045, .06, "dark_steel"),
          box((.06, .012, .16), (.55, CY, JZ), "dark_steel", .003)]
    for i in range(6):
        x = -1.35 + .14 * i
        f.append(box((.05, .006, .24), (x, CY - .122, JZ), "sign_dark", .001, rot=(0, 28, 0), seg=1))
    for s in (-1, 1):
        hx = s * .42
        f += [box((.17, .28, .05), (hx, CY, JZ + .175), "dark_steel", .01), box((.17, .28, .05), (hx, CY, JZ - .175), "dark_steel", .01),
              disc((hx, CY, JZ), Z, .034, .44, "brushed_steel", 16), disc((hx, CY, JZ + .23), Z, .055, .05, "gun_steel", 6),
              rod((s * .95 if s > 0 else -.95, CY + .17, JZ), (s * .62, CY + .17, JZ), .055, "dark_enamel", 20, .008),
              rod((s * .62, CY + .17, JZ), (s * .44, CY + .15, JZ), .028, "chrome", 14), box((.07, .12, .09), (s * .96, CY + .13, JZ), "gun_steel", .012)]
    f.append(box((.42, .10, .12), (.70, CY + .06, JZ), "gun_steel", .012))  # carries the right ram
    f += [box((.34, .02, .13), (CX - .02, CY - .22, 2.02), "dark_enamel", .004), label("CLAMP ARMED", .034, (CX - .02, CY - .233, 2.02), "sign_paint")]
    # sprung buffer that meets the carriage's end
    f += [rod((0, CY - .1, JZ), (0, .56, JZ), .032, "chrome", 14), box((.20, .06, .14), (0, .51, JZ), "rubber_black", .02)]
    f.append(hc.coil(.05, .02, 6, .008, (0, CY - .11, JZ), (90, 0, 0), "dark_steel"))
    root = node("carriage_clamp", f)
    for s, name in ((-1, "jaw_l"), (1, "jaw_r")):
        h = V((s * .42, CY, JZ))
        path = [(s * .42, CY, JZ), (s * .425, .56, JZ), (s * .355, .41, JZ)]
        arm = hc.sweep(path, hc.rounded_rect(.085, .16, .022, 3), "yellow_paint", up=(0, 0, 1), smooth=40, name="arm")
        p = [arm, disc(h, Z, .08, .22, "gun_steel", 24, .006), box((.10, .11, .18), (s * .325, .385, JZ), "dark_steel", .014),
             box((.022, .10, .16), (s * .265, .385, JZ), "rubber_black", .006),
             bar(h, h + V((s * .02, .17, 0)), .08, .09, "gun_steel", .012), disc(h + V((s * .02, .17, 0)), Z, .032, .11, "brass", 14),
             bolts([(s * .425, .56, JZ + .081)], (0, 0, 1), .022, .014)]
        for k in range(4): p.append(box((.012, .012, .155), (s * .253, .345 + .027 * k, JZ), "gun_steel", .002, seg=1))
        rotate(p, s * 28, h)  # authored closed, exported open
        node(name, p, h, root)
    # armed lamp: big, on the column at 2.3 m, facing the way the machine comes
    f2 = [disc((CX, CY - .235, 2.30), Y, .125, .055, "dark_steel", 28), hc.sphere(.085, (CX, CY - .26, 2.30), (1, .75, 1), "lamp_amber", 12)]
    for a in range(4):
        t = math.radians(45 + 90 * a); dx, dz = .10 * math.cos(t), .10 * math.sin(t)
        f2.append(tube([(CX + dx, CY - .25, 2.30 + dz), (CX + dx * .75, CY - .335, 2.30 + dz * .75), (CX, CY - .355, 2.30)], .006, "brushed_steel", 6, 6))
    node("armed", f2, (CX, CY - .235, 2.30), root)
    sock("socket_armed", (CX, CY - .37, 2.30), root); sock("socket_cable", (CX - .1, CY - .46, .03), root)
    sock("socket_bite", (0, .385, JZ), root)
    return root


def clamp_latch():
    """The sprung catch on the clamp's column, mounted: origin is the hinge on the column's face, marked like the points' socket."""
    f = [box((.22, .028, .46), (0, -.018, .12), "gun_steel", .008), bolts([(x, -.033, z) for x in (-.088, .088) for z in (-.09, .33)], (0, -1, 0), .009, .007, "brushed_steel"),
         disc((0, -.046, .285), Y, .018, .03, "brushed_steel", 16)]  # the keeper the hook drops over
    f += pin_collar((0, -.032, 0))
    root = node("clamp_latch", f)
    arm = [ring((0, -.05, 0), Y, .098, .011, "brass"), hc.coil(.089, .007, 3, .0045, (0, -.038, 0), (90, 0, 0), "chrome"),
           bar((0, -.05, .098), (0, -.095, .098), .03, .02, "brass"), bar((0, -.095, .09), (0, -.095, .305), .045, .016, "brass"),
           box((.075, .065, .035), (0, -.07, .316), "brass", .006), hc.sphere(.026, (0, -.112, .24), mat="yellow_paint", rings=12)]
    node("latch", arm, (0, -.05, 0), root)
    sock("socket_pin", (0, -.064, 0), root)
    return root


def rail_hanger():
    """Origin at the middle of a rail yoke's cross bar (0.45 m above the running surface); 6.6 m up to the ceiling."""
    p = [box((.24, .15, .025), (0, 0, .046), "dark_steel", .006), box((.24, .15, .025), (0, 0, -.046), "dark_steel", .006),
         box((.03, .15, .07), (-.105, 0, 0), "dark_steel", .004), bolts([(x, y, .058) for x in (-.085, .085) for y in (-.055, .055)], (0, 0, 1), .012, .012),
         box((.66, .10, .03), (0, 0, .30), "dark_steel", .006), bolts([(x, 0, .315) for x in (-.29, -.21, .21, .29)], (0, 0, 1), .011, .01),
         box((.66, .28, .04), (0, 0, 6.58), "dark_steel", .008), bolts([(x, y, 6.56) for x in (-.27, .27) for y in (-.10, .10)], (0, 0, -1), .022, .018)]
    for x in (-.11, .11):
        p += [box((.04, .04, 6.51), (x, 0, 3.315), "gun_steel", .006), bar((x, 0, 6.15), (x * 2.7, 0, 6.56), .035, .035, "gun_steel"),
              bar((x, -.0, 6.2), (x, .12, 6.56), .03, .03, "gun_steel"), bar((x, 0, 6.2), (x, -.12, 6.56), .03, .03, "gun_steel")]
    n = 14
    for i in range(n):
        z0, z1 = .36 + i * 6.1 / n, .36 + (i + 1) * 6.1 / n
        s = 1 if i % 2 else -1
        p += [bar((-.11 * s, 0, z0), (.11 * s, 0, z1), .016, .016, "gun_steel", .002), box((.26, .022, .022), (0, 0, z0), "gun_steel", .004)]
    for z in (2.2, 4.4): p.append(box((.30, .07, .09), (0, 0, z), "dark_steel", .008))
    root = node("rail_hanger", p)
    sock("socket_top", (0, 0, 6.6), root)
    return root


def recall_box():
    """Yellow wall box, glass front, a hand lever at its right side. Origin on the wall behind its middle."""
    f = [box((.40, .016, .50), (0, -.008, 0), "cream_enamel", .006), box((.34, .08, .44), (0, -.056, 0), "yellow_paint", .018)]
    front = hc.rounded_rect(.34, .44, .02, 3); hole = hc.rounded_rect(.26, .19, .015, 3, (0, .075))
    f.append(hc.prism(front, .045, (0, -.118, 0), mat="yellow_paint", bevel=.006, holes=(hole,)))
    f += [box((.262, .006, .192), (0, -.099, .075), "dark_enamel", .001), ring((0, -.141, .075), Y, .001, .001, "brass", 6, 4),
          box((.272, .004, .202), (0, -.134, .075), "glass_clear", .001)]
    for x in (-.065, .065):
        f += [disc((x, -.11, .075), Z, .026, .09, "copper", 18), disc((x, -.11, .128), Z, .031, .012, "plastic_black", 18), disc((x, -.11, .022), Z, .031, .012, "plastic_black", 18)]
    f += [box((.20, .016, .014), (0, -.112, .15), "brass", .003), box((.014, .012, .07), (0, -.114, .10), "brass", .002),
          box((.05, .02, .02), (0, -.11, .02), "brushed_steel", .003)]
    f += [box((.28, .006, .11), (-.0, -.142, -.115), "dark_enamel", .003), label("LIFT RECALL", .034, (0, -.147, -.095), "sign_paint"),
          label("BY HAND", .024, (0, -.147, -.14), "sign_paint"),
          bolts([(x, -.141, z) for x in (-.14, .14) for z in (-.19, .19)], (0, -1, 0), .008, .006, "brushed_steel"),
          disc((.18, -.075, -.04), X, .045, .03, "brass", 24), disc((-.11, -.07, .232), Z, .026, .03, "brushed_steel", 18),
          hc.sphere(.022, (-.11, -.07, .256), mat="lamp_amber", rings=10),
          tube([(.11, -.06, .215), (.11, -.05, .30), (.11, -.02, .36)], .016, "cable_black", 10, 6)]
    root = node("recall_box", f)
    piv = (.21, -.075, -.04)
    lever = [disc(piv, X, .022, .032, "brass", 16), rod(piv, (.225, -.085, .15), .012, "brass", 12), disc((.225, -.085, .13), Z, .018, .03, "brass", 14),
             hc.sphere(.033, (.225, -.085, .175), mat="brass", rings=12)]
    node("lever", lever, piv, root)
    sock("socket_light", (-.11, -.09, .26), root)
    return root


def tender():
    """The rescue tender as it is seen from a window: 14 m, orange and white, lit. Nose at -Y, origin amidships."""
    def hull(profile, mat, name):
        o = hc.lathe(profile, mat=mat, sides=28, name=name, smooth=35)
        o.data.transform(Matrix.Diagonal((1.0, 1.0, .88, 1)) @ Matrix.Rotation(math.radians(90), 4, "X")); return o
    # profile z runs toward the nose
    p = [hull([(0, 7.0), (.55, 6.9), (1.15, 6.45), (1.6, 5.6), (1.82, 4.6)], "cream_clean", "nose"),
         hull([(1.82, 4.6), (1.95, 3.6), (1.95, 1.9)], "orange_paint", "fore"),
         hull([(1.95, 1.9), (1.95, -2.4)], "cream_clean", "mid"),
         hull([(1.95, -2.4), (1.93, -4.2), (1.7, -5.2)], "orange_paint", "aft"),
         hull([(1.7, -5.2), (1.35, -5.9), (1.1, -6.1), (0, -6.1)], "dark_steel", "tail")]
    for y, r in ((-4.6, 1.86), (-1.9, 1.96), (2.4, 1.96), (5.0, 1.77)):
        o = ring((0, 0, 0), Z, r, .055, "brushed_steel", 40, 6); o.data.transform(Matrix.Diagonal((1.0, 1.0, .88, 1)) @ Matrix.Rotation(math.radians(90), 4, "X")); o.data.transform(Matrix.Translation((0, -y, 0))); p.append(o)
    # cabin windows and cockpit
    for s in (-1, 1):
        for i in range(7):
            y = -1.35 + .52 * i
            p += [box((.08, .38, .46), (s * 1.925, y, .34), "dark_steel", .03, rot=(0, -s * 11, 0)), box((.08, .28, .34), (s * 1.95, y, .345), "window_glow", .02, rot=(0, -s * 11, 0))]
        p += [box((1.0, .05, .34), (s * .52, -6.5, .74), "window_glow", .02, rot=(-38, 0, s * 26)),
              box((.08, .62, .36), (s * 1.24, -5.85, .66), "window_glow", .02, rot=(0, -s * 30, -s * 28)),
              hc.text("RESCUE", .46, (s * 2.0, .45, -.52), (100, 0, s * 90), "orange_paint"),
              hc.text("07", .42, (s * 2.01, -3.2, .15), (90, 0, s * 90), "cream_clean")]
        # nacelles on stub wings
        p += [box((.9, 2.0, .24), (s * 2.25, 3.6, -.35), "cream_clean", .08), rod((s * 2.95, 2.0, -.35), (s * 2.95, 5.7, -.35), .60, "orange_paint", 24, .12),
              rod((s * 2.95, 1.7, -.35), (s * 2.95, 2.1, -.35), .46, "dark_steel", 24, .08), rod((s * 2.95, 5.7, -.35), (s * 2.95, 6.3, -.35), .42, "gun_steel", 24, .05),
              ring((s * 2.95, 6.32, -.35), Y, .40, .07, "dark_steel", 28, 8), disc((s * 2.95, 6.25, -.35), Y, .30, .08, "lamp_cold", 20),
              ring((s * 2.95, 3.1, -.35), Y, .61, .05, "cream_clean", 28, 6), ring((s * 2.95, 4.6, -.35), Y, .61, .05, "cream_clean", 28, 6)]
        for y in (-4.3, 4.3):
            p += [box((.20, .34, .28), (s * 1.62, y, -.86), "gun_steel", .05), disc((s * 1.74, y, -.86), X, .07, .10, "dark_steel", 10), disc((s * 1.62, y, -1.03), Z, .07, .10, "dark_steel", 10)]
        # docking and position lamps
        p += [disc((s * 1.92, -2.75, -.12), X, .20, .10, "dark_steel", 16), hc.sphere(.13, (s * 1.97, -2.75, -.12), (.6, 1, 1), "lamp_cold", 8),
              hc.sphere(.10, (s * 3.58, 5.2, -.35), mat="lamp_red" if s < 0 else "lamp_cold", rings=6)]
    # docking collar on top, hatch, antenna, skids
    p += [rod((0, .2, 1.55), (0, .2, 2.05), .78, "cream_clean", 28, .08), ring((0, .2, 2.06), Z, .66, .09, "dark_steel", 32, 8), disc((0, .2, 2.04), Z, .52, .06, "orange_paint", 24),
          ring((0, .2, 2.09), Z, .40, .035, "brushed_steel", 24, 6)]
    for a in range(6):
        t = math.radians(60 * a + 30); p.append(hc.sphere(.07, (.90 * math.cos(t), .2 + .90 * math.sin(t), 1.86), mat="lamp_warm", rings=5))
    p += [rod((0, 3.6, 1.65), (0, 3.9, 3.0), .035, "gun_steel", 6), disc((0, 3.9, 3.0), Y, .34, .06, "cream_clean", 18), hc.sphere(.09, (0, 3.6, 2.9), mat="lamp_red", rings=6)]
    for s in (-1, 1):
        p += [tube([(s * 1.05, -3.6, -1.45), (s * 1.3, -3.4, -2.15), (s * 1.3, 2.6, -2.15), (s * 1.05, 2.8, -1.45)], .075, "gun_steel", 8),
              rod((s * 1.27, -1.0, -2.15), (s * 1.0, -1.0, -1.45), .055, "gun_steel", 8)]
    p += [box((.5, .9, .22), (0, -3.4, -1.72), "dark_enamel", .06), disc((0, -3.9, -1.72), Y, .16, .08, "lamp_warm", 14)]
    root = node("tender", p)
    sock("socket_collar", (0, .2, 2.1), root)
    for s, n in ((-1, "socket_lamp_l"), (1, "socket_lamp_r")): sock(n, (s * 2.05, -2.75, -.12), root)
    return root


# ================================================================ workshop
def wrench(x, y, z, L=.26):
    return [box((.022, .012, L), (x, y, z), "brushed_steel", .004), ring((x, y, z + L / 2 + .022), Y, .025, .008, "brushed_steel", 16, 6),
            box((.052, .012, .03), (x, y, z - L / 2 - .008), "brushed_steel", .004), box((.018, .014, .022), (x, y, z - L / 2 - .018), "dark_enamel", 0, seg=1)]


def hammer(x, y, z):
    return [rod((x, y, z - .14), (x, y, z + .11), .014, "wood_light", 10), box((.12, .04, .04), (x, y, z + .13), "dark_steel", .01)]


def driver(x, y, z, mat="red_paint"):
    return [rod((x, y, z), (x, y, z + .10), .018, mat, 10, .006), rod((x, y, z - .12), (x, y, z), .006, "chrome", 8, .001)]


def tool_set(y, z, x0=-.6):
    """Tools hung on pegs in the plane y, centred on height z, spread from x0 over 1.2 m."""
    p = []
    for i in range(5): p += wrench(x0 + .07 * i, y, z + .02 * i, .30 - .035 * i)
    for i in range(4): p += driver(x0 + .45 + .065 * i, y, z + .03, "red_paint" if i % 2 else "dark_enamel")
    p += hammer(x0 + .80, y, z) + hammer(x0 + .93, y, z + .03)
    p += [ring((x0 + 1.12, y, z), Y, .11, .009, "cable_black", 28, 6), ring((x0 + 1.12, y - .016, z), Y, .10, .009, "cable_black", 28, 6),
          hc.prism([(x0 + .05, z - .40), (x0 + .45, z - .36), (x0 + .45, z - .30), (x0 + .05, z - .30)], .004, (0, y, 0), mat="brushed_steel", bevel=.001),
          box((.09, .025, .09), (x0 + .50, y, z - .33), "wood_walnut", .02)]
    for i in range(5): p += [ring((x0 + .68 + .09 * i, y, z - .33), Y, .030 + .003 * i, .007, "gun_steel", 16, 6)]
    for i in range(14): p.append(rod((x0 + .02 + .088 * i, y + .002, z + .19), (x0 + .02 + .088 * i, y + .03, z + .19), .006, "brass", 6, .001))
    return p


def workbench():
    """2.4 m bench with vice, drawers, pegboard and a magnifier lamp; back at y = +0.40."""
    p = [box((2.40, .80, .07), (0, 0, .865), "wood_walnut", .012), box((2.42, .03, .075), (0, -.40, .863), "brushed_steel", .006)]
    for x in (-1.14, -.30, 1.14):
        for y in (-.34, .34): p += [box((.06, .06, .83), (x, y, .415), "dark_enamel", .008), disc((x, y, .006), Z, .04, .012, "rubber_black", 12)]
    for y in (-.34, .34): p.append(box((2.28, .04, .05), (0, y, .17), "dark_enamel", .006))
    for x in (-1.14, 1.14): p.append(box((.04, .68, .05), (x, 0, .17), "dark_enamel", .006))
    p.append(box((1.38, .66, .018), (.42, 0, .205), "rusty_steel", .004))
    p += [box((.35, .30, .22), (.15, .02, .325), "blue_paint", .03), rod((.55, 0, .215), (.55, 0, .50), .09, "dark_steel", 20, .02), rod((.85, -.20, .26), (.85, .20, .26), .045, "copper", 14)]
    # drawer unit under the left half
    p.append(box((.78, .72, .60), (-.72, .0, .53), "cream_enamel", .012))
    for i, z in enumerate((.73, .55, .35)):
        p += [box((.72, .016, .17 if i < 2 else .20), (-.72, -.366, z), "cream_enamel", .006), rod((-.86, -.395, z + .02), (-.58, -.395, z + .02), .01, "chrome", 8),
              box((.10, .004, .03), (-.72, -.376, z - .04), "card_cream", .001)]
    # vice
    vx = -1.02
    p += [box((.16, .14, .05), (vx, -.30, .925), "blue_paint", .012), box((.14, .05, .10), (vx, -.34, .99), "blue_paint", .012), box((.14, .05, .10), (vx, -.43, .99), "blue_paint", .012),
          box((.14, .012, .03), (vx, -.37, 1.03), "gun_steel", .002), box((.14, .012, .03), (vx, -.40, 1.03), "gun_steel", .002), rod((vx, -.45, .97), (vx, -.52, .97), .022, "brushed_steel", 12),
          rod((vx - .10, -.52, .97), (vx + .10, -.52, .97), .008, "chrome", 8), rod((vx, -.32, .93), (vx, -.43, .94), .03, "blue_paint", 12)]
    # pegboard
    for x in (-1.16, 1.16): p.append(box((.05, .04, 1.05), (x, .37, 1.42), "dark_enamel", .006))
    p += [box((2.32, .02, .82), (0, .39, 1.50), "panel_brown", .004), box((2.40, .05, .04), (0, .37, 1.93), "dark_enamel", .006)]
    p += tool_set(.355, 1.56, -1.0) + [b for i in range(4) for b in (box((.12, .10, .08), (.45 + .17 * i, .33, 1.17), "orange_paint" if i == 1 else "blue_paint", .012),)]
    p.append(box((.80, .14, .02), (.70, .32, 1.12), "dark_steel", .004))
    # work on the bench
    p += [box((.26, .18, .012), (.02, -.08, .906), "rubber_black", .003), ring((.0, -.10, .922), Z, .055, .012, "brass", 24, 8), disc((.10, -.03, .925), Z, .03, .028, "gun_steel", 14),
          rod((-.14, -.18, .915), (.08, -.22, .915), .008, "chrome", 8), box((.16, .11, .07), (.40, .15, .935), "red_paint", .02)]
    # magnifier lamp
    base, el, head = V((1.06, .24, .90)), V((1.12, .10, 1.36)), V((.78, -.12, 1.30))
    p += [disc(base + V((0, 0, .012)), Z, .06, .025, "dark_enamel", 20)]
    for dx in (-.018, .018): p += [rod(base + V((dx, 0, 0)), el + V((dx, 0, 0)), .007, "brushed_steel", 8), rod(el + V((dx, 0, 0)), head + V((dx + .08, .03, .02)), .007, "brushed_steel", 8)]
    p += [disc(el, X, .025, .06, "brass", 12), ring(head, Z, .085, .022, "cream_enamel", 32, 8), disc(head + V((0, 0, .002)), Z, .066, .006, "glass_clear", 28, 0),
          ring(head + V((0, 0, -.018)), Z, .078, .007, "lamp_warm", 32, 6), rod(head + V((.08, .03, .01)), head + V((.10, .035, .02)), .018, "dark_enamel", 10)]
    root = node("workbench", p)
    sock("socket_light", (.78, -.12, 1.26), root); sock("socket_drawer", (-.72, -.38, .73), root)
    return root


def tool_wall():
    """A 1.5 m board of tools for a wall; origin on the floor, wall at y = 0."""
    p = [box((1.56, .025, .92), (0, -.0125, 1.55), "panel_brown", .006), box((1.60, .04, .04), (0, -.02, 2.03), "brushed_steel", .006), box((1.60, .04, .04), (0, -.02, 1.07), "brushed_steel", .006)]
    p += tool_set(-.045, 1.65, -.62)
    p.append(bolts([(x, -.025, z) for x in (-.74, .74) for z in (1.14, 1.96)], (0, -1, 0), .012, .008))
    return node("tool_wall", p)


def spare_wheel(c, r=.16):
    c = V(c)
    p = [ring(c, Y, r, .035, "rubber_black", 32, 10), disc(c, Y, r * .72, .045, "gun_steel", 28), disc(c, Y, .045, .085, "brushed_steel", 14)]
    for a in range(5):
        t = a * 2 * math.pi / 5; p.append(disc(c + V((r * .45 * math.cos(t), -.026, r * .45 * math.sin(t))), Y, .022, .006, "dark_steel", 10, 0))
    return p


def parts_shelf():
    """2 m of steel shelving with bins and spare wheels; back at y = +0.25."""
    p = []
    for x in (-.99, 0, .99):
        for y in (-.23, .23): p.append(box((.035, .035, 1.90), (x, y, .95), "dark_enamel", .005))
    for z in (.12, .62, 1.12, 1.62): p += [box((2.02, .50, .025), (0, 0, z), "rusty_steel", .004), box((2.02, .012, .04), (0, -.252, z), "brushed_steel", .002)]
    for s in (-1, 1): p.append(bar((s * .99, .24, .14), (0, .24, 1.62), .025, .008, "dark_steel", .001))
    r = random.Random(5); mats = ("blue_paint", "cream_enamel", "orange_paint", "dark_enamel")
    for z in (1.133, .633):
        x = -.95
        while x < .72:
            w = r.uniform(.19, .28); h = r.uniform(.13, .19); m = mats[r.randrange(4)]; cx = x + w / 2
            if abs(cx) < .14: x = .04; continue
            p += [box((w - .02, .38, h), (cx, -.02, z + h / 2), m, .014), box((w - .05, .34, .006), (cx, -.02, z + h + .001), "ink_black", 0),
                  box((w * .5, .006, .045), (cx, -.214, z + h * .55), "card_cream", .001)]
            for i in range(3): p.append(disc((cx + r.uniform(-.05, .05), r.uniform(-.15, .1), z + h + .012), (r.uniform(-1, 1), r.uniform(-1, 1), 1), .022, .02, "gun_steel", 8, .002))
            x += w + .02
    for x in (-.72, -.30): p += spare_wheel((x, -.02, .133 + .195))
    p += spare_wheel((.30, -.04, .133 + .195), .16) + [box((.42, .40, .28), (.72, 0, .275), "cloth_canvas", .04)]
    for i in range(3): p.append(rod((-.85, -.15 + .13 * i, 1.665), (.20, -.15 + .13 * i, 1.665), .03, ("copper", "brushed_steel", "rubber_black")[i], 12))
    p += [ring((.62, 0, 1.66), Z, .16, .022, "cable_black", 32, 8), ring((.62, 0, 1.70), Z, .15, .022, "cable_black", 32, 8)]
    return node("parts_shelf", p)


# ================================================================ infirmary
def bed_frame():
    """Tubular steel bed, 0.9 x 2.1, head at +Y, mattress top at 0.60."""
    p = []
    for x in (-.425, .425):
        for y, top in ((-1.02, .92), (1.02, 1.10)):
            p += [rod((x, y, .13), (x, y, top), .022, "chrome", 12), hc.sphere(.027, (x, y, top), mat="brass", rings=8),
                  box((.03, .06, .06), (x, y, .11), "dark_steel", .006), disc((x, y + .02, .065), X, .062, .03, "rubber_black", 18, .008), disc((x, y + .02, .065), X, .022, .042, "brushed_steel", 10)]
        p.append(rod((x, -1.02, .45), (x, 1.02, .45), .022, "cream_enamel", 12))
        p.append(tube([(x, -.20, .46), (x, -.20, .70), (x, -.16, .76), (x, .56, .76), (x, .60, .70), (x, .60, .46)], .013, "chrome", 10, 3))
        for y in (.06, .33): p.append(rod((x, y, .46), (x, y, .76), .008, "chrome", 8))
    for y, top in ((-1.02, .90), (1.02, 1.07)):
        p += [rod((-.425, y, top), (.425, y, top), .018, "chrome", 12), rod((-.425, y, .55), (.425, y, .55), .014, "chrome", 10)]
        for i in range(5): p.append(rod((-.28 + .14 * i, y, .55), (-.28 + .14 * i, y, top), .008, "chrome", 8))
    for i in range(7): p.append(box((.85, .06, .012), (0, -.85 + .283 * i, .45), "gun_steel", .002, seg=1))
    p.append(box((.82, 1.96, .13), (0, 0, .525), "cloth_white", .045, seg=3))
    for z in (.485, .565): p.append(tube([(-.405, -.975, z), (.405, -.975, z), (.405, .975, z), (-.405, .975, z)], .006, "cream_enamel", 6, closed=True))
    return p


def cushion(c, size, mat="cloth_white", sag=0.0):
    """A soft pillow: a squashed superellipsoid with a dent."""
    nu, nv = 24, 12; rows = []
    bm = bmesh.new()
    def sg(a, e): return math.copysign(abs(a) ** e, a)
    for j in range(nv + 1):
        v = -math.pi / 2 + math.pi * j / nv
        row = []
        for i in range(nu):
            u = 2 * math.pi * i / nu
            x = size[0] / 2 * sg(math.cos(v), .6) * sg(math.cos(u), .5); y = size[1] / 2 * sg(math.cos(v), .6) * sg(math.sin(u), .5); z = size[2] / 2 * sg(math.sin(v), 1.0)
            if z > 0: z -= sag * math.exp(-((x / (size[0] * .22)) ** 2 + (y / (size[1] * .28)) ** 2))
            row.append(bm.verts.new((c[0] + x, c[1] + y, c[2] + z)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(nu): bm.faces.new((a[i], a[(i + 1) % nu], b[(i + 1) % nu], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
    return hc.from_bmesh(bm, "pillow", mat, smooth=60)


def sleeper_blanket(on_side=0.0, neck=.52):
    """A blanket over a body: a height field on the mattress, falling over the edges, turned down at the neck."""
    def lump(x, y, cx, cy, rx, ry, h):
        d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
        return h * math.sqrt(1 - d) if d < 1 else 0.0
    def body(x, y):
        k = on_side
        parts = [lump(x, y, -.09 + .05 * k, -.74, .10, .14, .15), lump(x, y, .09 + .02 * k, -.72, .10, .14, .13),
                 lump(x, y, -.09 + .03 * k, -.40, .13, .48, .12), lump(x, y, .09 + .04 * k, -.38 + .08 * k, .13, .48, .12 + .04 * k),
                 lump(x, y, .02 * k, -.02, .25 - .03 * k, .34, .17 + .05 * k), lump(x, y, 0, .27, .25 - .05 * k, .36, .18 + .04 * k),
                 lump(x, y, 0, .46, .31 - .08 * k, .20, .15 + .09 * k), lump(x, y, -.25, .10, .09, .42, .09), lump(x, y, .25, .10, .09, .42, .09 * (1 - k))]
        return max(parts) * 1.22
    nx, ny = 36, 72; bm = bmesh.new(); rows = []
    for j in range(ny + 1):
        y = -.99 + (neck + .99) * j / ny; row = []
        for i in range(nx + 1):
            u = -1 + 2 * i / nx; x = u * .50
            z = .60 + .016 + sum(body(x + a, y + b) for a in (-.035, 0, .035) for b in (-.045, 0, .045)) / 9
            z += .006 * math.sin(y * 23 + x * 9) * math.sin(x * 17 - y * 6) + .004 * math.sin(x * 41 + y * 13)
            e = max(0.0, abs(x) - .385)
            if e > 0: x = math.copysign(.385 + .055 * math.sin(min(e / .115, 1) * math.pi / 2), x); z -= e * 2.1
            if y < -.93: z -= (-.93 - y) * 3.0
            row.append(bm.verts.new((x, y, z)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(nx): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    o = hc.from_bmesh(bm, "blanket", "cloth_blanket", smooth=60)
    m = o.modifiers.new("s", "SOLIDIFY"); m.thickness = .012; m.offset = 0; hc.apply(o)
    top = [rows_z for rows_z in ((-.45 + .9 * i / 24) for i in range(25))]
    fold = [(x, neck, .628 + max(body(x, neck), body(x, neck - .05)) * .8 - max(0, abs(x) - .385) * 2.1) for x in top]
    return [o, hc.sweep(fold, hc.rounded_rect(.085, .026, .012, 2), "cloth_white", up=(0, 0, 1), smooth=60, name="sheet_fold")]


def hospital_bed():
    p = bed_frame() + [cushion((0, .74, .635), (.62, .36, .14), sag=.02), box((.80, .42, .05), (0, -.70, .612), "cloth_blanket", .022, seg=3),
                       box((.80, .40, .012), (0, -.70, .64), "cloth_blanket", .006)]
    root = node("hospital_bed", p)
    sock("socket_head", (0, .74, .70), root)
    return root


def hospital_bed_occupied():
    """A sleeper's shape up to the neck. The head is the game's: socket_head is where it rests."""
    p = bed_frame() + [cushion((0, .76, .63), (.64, .38, .13), sag=.035)] + sleeper_blanket()
    p.append(cushion((0, .50, .665), (.20, .16, .12), "cloth_white"))  # collar of the gown, under the turned sheet
    root = node("hospital_bed_occupied", p)
    sock("socket_head", (0, .72, .71), root); sock("socket_neck", (0, .55, .70), root)
    return root


def hospital_bed_asleep():
    """A sleeper turned away under a blanket drawn up to the ear, a capped crown on the pillow. Needs no person model."""
    p = bed_frame() + [cushion((0, .76, .63), (.64, .38, .13), sag=.04)] + sleeper_blanket(on_side=1.0, neck=.665)
    # turned away with the blanket drawn up to the ear: only the crown shows, in a patient's gathered linen cap
    c = V((.01, .715, .715))
    cap = hc.sphere(.094, c, (.98, 1.16, .90), "cloth_white", 28)
    for v in cap.data.vertices:
        d = v.co - c; a = math.atan2(d.z, d.x)
        v.co = c + d * (1 + .035 * math.sin(a * 11 + d.y * 40) * max(0.0, min(1.0, 1 - abs(d.y - .02) / .08)) + .025 * math.sin(d.x * 70) * math.sin(d.y * 55))
    band = [c + V((.089 * math.cos(t), .050 + .012 * math.sin(t), .084 * math.sin(t))) for t in (math.pi * i / 20 for i in range(-3, 24))]
    p += [cap, tube(band, .004, "tape_white", 6)]
    root = node("hospital_bed_asleep", p)
    sock("socket_head", tuple(c), root)
    return root


def iv_stand():
    p = [rod((0, 0, .09), (0, 0, 1.80), .014, "chrome", 12), rod((0, 0, .09), (0, 0, 1.0), .019, "chrome", 12), disc((0, 0, 1.0), Z, .026, .05, "dark_enamel", 14)]
    for i in range(5):
        a = math.radians(72 * i + 10); e = V((.27 * math.cos(a), .27 * math.sin(a), .075))
        p += [bar((0, 0, .11), e, .03, .022, "dark_enamel"), rod(e, e + V((0, 0, -.03)), .012, "chrome", 8), disc(e + V((0, 0, -.045)), (-math.sin(a), math.cos(a), 0), .03, .025, "rubber_black", 14, .006)]
    for s in (-1, 1): p.append(tube([(0, 0, 1.79), (s * .09, 0, 1.81), (s * .14, 0, 1.79), (s * .14, 0, 1.75), (s * .115, 0, 1.75)], .006, "chrome", 8, 4))
    p += [box((.11, .045, .17), (-.125, 0, 1.62), "glass_clear", .02, seg=3), box((.095, .032, .09), (-.125, 0, 1.585), "glass_amber", .014, seg=2),
          box((.04, .046, .02), (-.125, 0, 1.72), "sign_paint", .004), rod((-.125, 0, 1.53), (-.125, 0, 1.48), .012, "glass_clear", 8),
          tube([(-.125, 0, 1.48), (-.15, -.02, 1.20), (-.06, -.05, .92), (.04, -.03, 1.02), (.02, -.02, 1.15)], .004, "rubber_black", 6, 8),
          box((.08, .09, .12), (0, -.035, 1.18), "cream_enamel", .012), disc((0, -.083, 1.195), Y, .022, .008, "lamp_mint", 14, 0)]
    return node("iv_stand", p)


def bedside_cabinet():
    """Mint enamel cabinet with a steel top at 0.90."""
    p = [box((.50, .45, .74), (0, 0, .49), "mint_paint", .018), box((.54, .48, .03), (0, 0, .885), "brushed_steel", .008),
         box((.54, .015, .025), (0, .232, .905), "brushed_steel", .003)]
    for x in (-.21, .21):
        for y in (-.18, .18): p += [rod((x, y, .03), (x, y, .13), .016, "chrome", 10), disc((x, y, .025), Y, .025, .025, "rubber_black", 12)]
    p += [box((.44, .014, .16), (0, -.232, .76), "mint_paint", .006), box((.44, .014, .50), (0, -.232, .40), "mint_paint", .006),
          rod((-.09, -.262, .77), (.09, -.262, .77), .009, "chrome", 8), rod((.15, -.262, .40), (.15, -.262, .56), .009, "chrome", 8),
          box((.12, .004, .05), (0, -.241, .70), "card_cream", .001)]
    for x in (-.09, .09): p.append(rod((x, -.235, .77), (x, -.262, .77), .006, "chrome", 6))
    for z in (.40, .56): p.append(rod((.15, -.235, z), (.15, -.262, z), .006, "chrome", 6))
    return node("bedside_cabinet", p)


def tray_body(c, rot=0):
    c = V(c)
    p = [box((.34, .24, .006), c + V((0, 0, .003)), "brushed_steel", .002)]
    for dx, dy, w, d in ((0, .123, .355, .012), (0, -.123, .355, .012), (.174, 0, .012, .24), (-.174, 0, .012, .24)):
        p.append(box((w, d, .03), c + V((dx, dy, .018)), "brushed_steel", .004))
    return rotate(p, rot, c)


def instrument(kind, c, a):
    """A small instrument lying flat at c, pointing along angle a."""
    c = V(c); d = V((math.cos(a), math.sin(a), 0)); n = V((-d.y, d.x, 0))
    if kind == 0:  # scalpel
        return [rod(c - d * .08, c + d * .02, .005, "brushed_steel", 8), rod(c + d * .02, c + d * .06, .0035, "chrome", 6, .001)]
    if kind == 1:  # scissors or forceps
        return [rod(c - d * .07 + n * .022, c + d * .07 - n * .006, .004, "chrome", 8), rod(c - d * .07 - n * .022, c + d * .07 + n * .006, .004, "chrome", 8),
                ring(c - d * .085 + n * .026, Z, .018, .004, "chrome", 14, 6), ring(c - d * .085 - n * .026, Z, .018, .004, "chrome", 14, 6), disc(c, Z, .007, .014, "brushed_steel", 8)]
    return [rod(c - d * .05, c + d * .04, .012, "glass_clear", 10), rod(c - d * .04, c + d * .02, .008, "glass_amber", 8), rod(c - d * .08, c - d * .05, .004, "brushed_steel", 6),
            disc(c - d * .082, d, .014, .005, "brushed_steel", 10), rod(c + d * .04, c + d * .09, .0014, "chrome", 5, 0)]


def instrument_tray():
    p = tray_body((0, 0, 0))
    for i, x in enumerate((-.12, -.07, -.01, .06, .12)): p += instrument((0, 0, 1, 1, 2)[i], (x, 0, .014), math.pi / 2)
    return node("instrument_tray", p)


def dropped_tray():
    """The tray on the floor, one edge on a dish, its instruments flung about."""
    body = tray_body((0, 0, 0), 24)
    rotate(body, 9, (0, 0, 0), "Y")
    for o in body: o.data.transform(Matrix.Translation((-.06, .04, .028)))
    p = body; r = random.Random(8)
    for i, (x, y) in enumerate(((.24, -.10), (.33, .12), (.12, -.24), (-.30, -.16), (-.16, -.28), (.42, -.04), (.02, .26), (-.34, .10))):
        p += instrument(i % 3, (x, y, .007 if i % 3 != 2 else .014), r.uniform(0, 6.28))
    p += [hc.lathe([(.05, .004), (.085, .012), (.098, .045), (.090, .046), (.076, .018), (.02, .010)], (.20, .14, 0), mat="brushed_steel", sides=28, name="dish"),
          rod((-.24, .22, .03), (-.13, .27, .03), .03, "glass_amber", 14, .008), rod((-.13, .27, .03), (-.10, .283, .03), .014, "plastic_black", 10),
          disc((.14, -.06, .0012), Z, .07, .0015, "glass_amber", 18, 0), box((.12, .08, .004), (-.06, -.14, .002), "cloth_white", .001, rot=(0, 0, 33))]
    return node("dropped_tray", p)


def spoked_wheel(c, R, mat="yellow_paint", rim=.018, spokes=4):
    """A hand wheel in the XZ plane at c."""
    c = V(c); p = [ring(c, Y, R, rim, mat, 40, 10), disc(c, Y, R * .24, .045, "brass", 18), disc(c + V((0, -.028, 0)), Y, R * .10, .02, "gun_steel", 6)]
    for i in range(spokes):
        a = math.radians(360 * i / spokes + 45); d = V((math.cos(a), 0, math.sin(a)))
        p.append(rod(c + d * R * .15, c + d * R, rim * .62, mat, 10))
    p.append(rod(c + V((R * .707, -.01, R * .707)), c + V((R * .707, -.065, R * .707)), .011, "chrome", 8))
    return p


def flange(c, axis, R, mat="gun_steel", n=6):
    c = V(c); a = V(axis).normalized(); q = Z.rotation_difference(a)
    return [disc(c, a, R, .028, mat, 24, .005), bolts([c + q @ V((R * .74 * math.cos(2 * math.pi * i / n), R * .74 * math.sin(2 * math.pi * i / n), .014)) for i in range(n)], tuple(a), R * .12, .012)]


def valve_wheel():
    """Wall valve. Origin on the wall behind the hub; the wheel stands 0.18 m proud and turns about its axis."""
    p = [rod((0, -.07, -.42), (0, -.07, .34), .040, "brushed_steel", 16), disc((0, -.07, 0), Z, .068, .17, "gun_steel", 18, .012), disc((0, -.07, 0), Y, .068, .10, "gun_steel", 18, .012)]
    for z in (-.42, .34):
        p += [tube([(0, -.07, z), (0, -.062, z + math.copysign(.045, z)), (0, -.035, z + math.copysign(.07, z)), (0, .0, z + math.copysign(.075, z))], .040, "brushed_steel", 16, 6)] + flange((0, -.014, z + math.copysign(.075, z)), Y, .075)
    for z in (-.13, .13): p += flange((0, -.07, z), Z, .062)
    p += [rod((0, -.08, 0), (0, -.20, 0), .018, "chrome", 12), disc((0, -.125, 0), Y, .038, .035, "brass", 6),
          box((.07, .03, .04), (0, -.015, .22), "dark_steel", .004), box((.07, .03, .04), (0, -.015, -.26), "dark_steel", .004)]
    root = node("valve_wheel", p)
    node("wheel", spoked_wheel((0, -.18, 0), .15), (0, -.18, 0), root)
    sock("socket_hub", (0, -.21, 0), root)
    return root


def valve_post():
    """Floor valve: a yellow pedestal with the wheel on its face 0.30 m out at 1.2 m, pipes running into the deck."""
    p = [box((.60, .46, .06), (0, 0, .03), "dark_steel", .01), bolts([(x, y, .06) for x in (-.24, .24) for y in (-.17, .17)], (0, 0, 1), .022, .018),
         box((.34, .30, .88), (0, 0, .50), "yellow_paint", .03, taper=(.9, .9)), box((.40, .36, .38), (0, 0, 1.13), "yellow_paint", .045, seg=3)]
    for x in (-.23, .23):
        p += [rod((x, .05, .06), (x, .05, .78), .048, "brushed_steel", 16), tube([(x, .05, .78), (x, .05, .86), (x * .7, .05, .90), (x * .4, .05, .90)], .048, "brushed_steel", 16, 6)]
        p += flange((x, .05, .08), Z, .08) + flange((x, .05, .60), Z, .072)
    p += chevrons(0, -.158, .14, 4, .24, .05, "y")
    p += [disc((0, -.19, 1.2), Y, .095, .04, "gun_steel", 24), rod((0, -.2, 1.2), (0, -.30, 1.2), .022, "chrome", 12), disc((0, -.235, 1.2), Y, .045, .04, "brass", 6)]
    root = node("valve_post", p)
    node("wheel", spoked_wheel((0, -.30, 1.2), .19, "red_paint", .022, 5), (0, -.30, 1.2), root)
    sock("socket_hub", (0, -.34, 1.2), root)
    return root


def gauge(c, R, a=-40):
    """A dial facing -Y."""
    c = V(c); t = math.radians(a)
    p = [disc(c, Y, R, .04, "brass", 32, .007), disc(c + V((0, -.021, 0)), Y, R * .84, .004, "sign_paint", 32, 0), ring(c + V((0, -.022, 0)), Y, R * .88, R * .07, "chrome", 32, 6),
         rod(c + V((0, -.027, 0)), c + V((R * .68 * math.sin(t), -.027, R * .68 * math.cos(t))), R * .035, "sign_dark", 6, 0), disc(c + V((0, -.028, 0)), Y, R * .10, .006, "dark_steel", 10, 0)]
    for i in range(9):
        b = math.radians(-120 + 30 * i); p.append(box((R * .06, .002, R * .16), c + V((R * .68 * math.sin(b), -.024, R * .68 * math.cos(b))), "ink_black" if i < 7 else "sign_red", 0, rot=(0, math.degrees(b), 0)))
    p.append(disc(c + V((0, -.034, 0)), Y, R * .82, .003, "glass_clear", 32, 0))
    return p


def cylinder_bottle(x, y, z0, r, h, mat="mint_paint"):
    p = [hc.lathe([(0, z0), (r - .02, z0), (r, z0 + .03), (r, z0 + h - r * .8), (r * .86, z0 + h - r * .38), (r * .45, z0 + h - r * .08), (.04, z0 + h)], (x, y, 0), mat=mat, sides=28, name="bottle"),
         rod((x, y, z0 + h - .01), (x, y, z0 + h + .05), .032, "brass", 12), disc((x, y, z0 + h + .075), Z, .05, .012, "dark_steel", 14), rod((x, y, z0 + h + .05), (x, y, z0 + h + .08), .012, "brass", 8)]
    p += [ring((x, y, z0 + h * .72), Z, r + .003, .007, "sign_paint", 28, 6)]
    return p


def oxygen_tank_rack():
    """Two oxygen bottles in a steel rack, 0.8 x 0.8, a stamp plate on the front at 1.25 m (y = -0.41), header to 1.7."""
    p = [box((.80, .80, .07), (0, 0, .035), "dark_steel", .012)]
    for x in (-.37, .37):
        for y in (-.37, .37): p.append(box((.045, .045, 1.44), (x, y, .79), "dark_enamel", .006))
    for z in (.45, 1.50):
        for y in (-.37, .37): p.append(box((.78, .035, .05), (0, y, z), "dark_enamel", .006))
        for x in (-.37, .37): p.append(box((.035, .74, .05), (x, 0, z), "dark_enamel", .006))
    for x in (-.175, .175):
        p += cylinder_bottle(x, .05, .07, .162, 1.40) + [ring((x, .05, 1.12), Z, .170, .012, "brushed_steel", 32, 6), box((.05, .20, .03), (x, .27, 1.12), "brushed_steel", .004)]
        p.append(tube([(x, .05, 1.54), (x, .05, 1.60), (x * .5, .03, 1.64), (0, 0, 1.64)], .022, "copper", 10, 6))
    p += [rod((0, 0, 1.60), (0, 0, 1.72), .075, "brass", 16, .01)] + flange((0, 0, 1.70), Z, .10) + gauge((0, -.13, 1.66), .065, 30) + [rod((0, -.11, 1.66), (0, -.02, 1.65), .016, "copper", 8)]
    p += [box((.56, .025, .50), (0, -.395, 1.25), "dark_enamel", .008), bolts([(x, -.41, z) for x in (-.245, .245) for z in (1.04, 1.46)], (0, -1, 0), .012, .008, "brass"),
          box((.56, .02, .10), (0, -.395, .52), "sign_paint", .004), label("OXYGEN", .055, (0, -.408, .52))]
    for x in (-.30, .30): p.append(box((.03, .03, .50), (x, -.375, 1.25), "dark_enamel", .004))
    return node("oxygen_tank_rack", p)


def compressor():
    """Air plant: receiver on a skid, motor, finned twin cylinders, belt-driven flywheel on the front, gauge board."""
    p = []
    for y in (-.40, .40): p.append(box((1.70, .12, .10), (0, y, .05), "dark_steel", .014))
    for x in (-.55, .55): p.append(box((.10, .90, .06), (x, 0, .09), "dark_steel", .01))
    p += [rod((-.74, 0, .46), (.74, 0, .46), .34, "mint_paint", 36, .16)]
    for x in (-.55, .55): p += [ring((x, 0, .46), X, .345, .018, "dark_steel", 40, 6), box((.14, .50, .20), (x, 0, .19), "dark_steel", .02)]
    p.append(box((1.46, .66, .05), (0, 0, .825), "dark_enamel", .012))
    # cylinder block
    p.append(box((.34, .36, .26), (-.40, .02, .98), "gun_steel", .04))
    for dx in (-.11, .11):
        c = V((-.40 + dx * 1.3, .02, 1.18)); p.append(rod(c + V((0, 0, -.12)), c + V((dx, 0, .22)), .075, "dark_steel", 20))
        for k in range(9): p.append(disc(c + V((dx * (.12 + .10 * k), 0, -.09 + .034 * k)), (dx * .9, 0, .30), .122, .009, "gun_steel", 24, .002))
        p += [box((.17, .20, .09), c + V((dx, 0, .26)), "gun_steel", .02), bolts([c + V((dx + a * .055, b * .065, .307)) for a in (-1, 1) for b in (-1, 1)], (0, 0, 1), .014, .012)]
    p.append(tube([(-.70, .02, 1.45), (-.74, -.02, 1.66), (-.40, .10, 1.78), (-.05, .12, 1.62), (-.10, .10, 1.45)], .036, "copper", 14, 8))
    p.append(tube([(-.10, .02, 1.45), (.05, .28, 1.52), (.55, .30, 1.30), (.70, .28, .80), (.68, .20, .66)], .030, "copper", 12, 8))
    # motor
    p += [rod((.26, .02, 1.07), (.66, .02, 1.07), .19, "blue_paint", 28, .04), box((.30, .30, .07), (.46, .02, .88), "blue_paint", .014), box((.14, .14, .08), (.46, .02, 1.27), "dark_enamel", .016)]
    for k in range(8): p.append(ring((.31 + .042 * k, .02, 1.07), X, .193, .006, "blue_paint", 32, 5))
    p += [disc((.46, -.21, 1.07), Y, .085, .07, "gun_steel", 24), rod((.46, -.02, 1.07), (.46, -.24, 1.07), .026, "chrome", 12),
          rod((-.40, -.14, 1.0), (-.40, -.33, 1.0), .034, "chrome", 14)]
    # belt round the motor pulley and the flywheel
    R1, R2, a, b = .365, .085, V((-.40, -.27, 1.0)), V((.46, -.27, 1.07))
    d = math.atan2(b.z - a.z, b.x - a.x); g = math.acos((R1 - R2) / (b - a).length)
    belt = [a + V((R1 * math.cos(d + t), 0, R1 * math.sin(d + t))) for t in [g + (2 * math.pi - 2 * g) * i / 24 for i in range(25)]]
    belt += [b + V((R2 * math.cos(d + t), 0, R2 * math.sin(d + t))) for t in [-g + 2 * g * i / 8 for i in range(9)]]
    p.append(hc.sweep(belt, [(-.008, -.026), (.008, -.026), (.008, .026), (-.008, .026)], "rubber_black", closed=True, up=(0, 1, 0), name="belt"))
    # gauge board above, on two posts
    for x in (.16, .70): p.append(box((.04, .04, 1.06), (x, .30, 1.36), "dark_enamel", .006))
    p += [box((.68, .03, .36), (.43, .285, 1.72), "cream_enamel", .012), label("AIR PLANT 2", .038, (.43, .268, 1.59), "sign_dark")]
    p += gauge((.24, .25, 1.75), .095, -55) + gauge((.47, .25, 1.75), .095, 10) + gauge((.66, .25, 1.73), .065, 70)
    p += [hc.sphere(.026, (.43, .26, 1.93), mat="lamp_amber", rings=8), disc((.43, .28, 1.91), Z, .034, .03, "gun_steel", 14)]
    p += flange((.80, 0, .46), X, .12) + [tube([(.80, 0, .46), (.90, 0, .46), (.93, 0, .38), (.93, 0, .02)], .055, "brushed_steel", 14, 6)] + flange((.93, 0, .02), Z, .09)
    root = node("compressor", p)
    w = [ring(a, Y, R1 - .03, .030, "gun_steel", 48, 10), ring(a + V((0, -.02, 0)), Y, R1 - .065, .012, "yellow_paint", 48, 6), disc(a, Y, .085, .09, "gun_steel", 24), disc(a + V((0, -.055, 0)), Y, .035, .03, "brass", 6)]
    for i in range(6):
        t = math.radians(60 * i); e = V((math.cos(t), 0, math.sin(t)))
        w.append(bar(a + e * .06, a + e * (R1 - .045), .048, .024, "gun_steel", .008))
    node("flywheel", w, a, root)
    sock("socket_light", (.43, .2, 1.93), root)
    return root


def wall_intercom():
    """Wall telephone set; origin on the wall behind its middle."""
    p = [box((.30, .02, .40), (0, -.01, 0), "cream_enamel", .008), box((.26, .06, .36), (0, -.05, 0), "mint_paint", .022, seg=3),
         bolts([(x, -.02, z) for x in (-.135, .135) for z in (-.185, .185)], (0, -1, 0), .008, .006, "brushed_steel")]
    for i in range(6): p.append(box((.11, .008, .008), (.045, -.082, .11 - .022 * i), "dark_steel", .002))
    p += [disc((.045, -.085, -.07), Y, .045, .014, "brass", 24), disc((.045, -.096, -.07), Y, .024, .012, "dark_enamel", 16),
          hc.sphere(.016, (.045, -.083, -.145), mat="lamp_amber", rings=7), box((.11, .004, .03), (.045, -.083, .15), "card_cream", .001), label("BED 7", .017, (.045, -.087, .15))]
    for z in (.10, -.10): p.append(box((.05, .05, .018), (-.085, -.10, z), "chrome", .005))
    p.append(tube([(-.085, -.09, -.17), (-.10, -.12, -.27), (-.04, -.10, -.33), (.03, -.07, -.25), (.03, -.06, -.175)], .009, "cable_black", 8, 8))
    p.append(hc.coil(.014, .009, 9, .003, (-.085, -.105, -.245), (0, 0, 0), "cable_black"))
    root = node("wall_intercom", p)
    h = [tube([(-.085, -.12, .13), (-.085, -.155, .09), (-.085, -.16, 0), (-.085, -.155, -.09), (-.085, -.12, -.13)], .019, "plastic_black", 12, 8),
         disc((-.085, -.105, .13), Y, .040, .045, "plastic_black", 20, .012), disc((-.085, -.105, -.13), Y, .034, .045, "plastic_black", 20, .012)]
    node("handset", h, (-.085, -.10, .10), root)
    sock("socket_light", (.045, -.10, -.145), root)
    return root


def restraint_tape():
    """Two metres of cream paper tape stuck across a doorway, sagging and twisted. Origin on the floor under its middle."""
    n = 40; path = []
    bm = bmesh.new(); rows = []
    for i in range(n + 1):
        u = i / n; x = -1 + 2 * u; z = 1.22 - .17 * (1 - x * x) - .03 * u; y = -.012 * math.sin(u * 9)
        a = .16 * math.sin(u * 7.3) * (1 - x * x)
        w = V((0, math.sin(a), math.cos(a))) * .045
        rows.append([bm.verts.new(V((x, y, z)) - w), bm.verts.new(V((x, y, z)) + w)])
        path.append((x, y, z, a))
    for a, b in zip(rows, rows[1:]): bm.faces.new((a[0], b[0], b[1], a[1]))
    o = hc.from_bmesh(bm, "tape", "card_cream", smooth=60)
    m = o.modifiers.new("s", "SOLIDIFY"); m.thickness = .0016; m.offset = 0; hc.apply(o)
    p = [o]
    for s, z in ((-1, 1.22), (1, 1.19)):
        p += [box((.11, .004, .14), (s * 1.0, .006, z), "tape_white", .001, rot=(0, s * 6, 0)), box((.075, .005, .03), (s * .99, .002, z + .03), "sign_red", .001, rot=(0, s * 14, 0))]
    for i in (9, 20, 31):
        x, y, z, a = path[i]
        p.append(hc.text("PATIENT AT REST", .026, (x, y - .006, z), (90 - math.degrees(a), -math.degrees(math.atan(.34 * x - .015)), 0), "sign_red"))
    p.append(tube([(.99, 0, 1.15), (1.03, -.02, .90), (.98, -.05, .72)], .012, "card_cream", 4, 8))
    return node("restraint_tape", p)


def privacy_screen():
    """Three cloth leaves in chrome tube on casters, zig-zagged; 1.75 m high, about 1.6 m wide."""
    pts = [V((-.80, -.06, 0)), V((-.27, .08, 0)), V((.27, -.08, 0)), V((.80, .06, 0))]; p = []
    for a, b in zip(pts, pts[1:]):
        d = (b - a).normalized(); a2, b2 = a + d * .025, b - d * .025
        p.append(tube([a2 + V((0, 0, .09)), a2 + V((0, 0, 1.70)), a2 + d * .04 + V((0, 0, 1.75)), b2 - d * .04 + V((0, 0, 1.75)), b2 + V((0, 0, 1.70)), b2 + V((0, 0, .09))], .014, "chrome", 10))
        for z in (.26, 1.66): p.append(rod(a2 + V((0, 0, z)), b2 + V((0, 0, z)), .010, "chrome", 8))
        bm = bmesh.new(); n = Z.cross(d).normalized(); rows = []
        for i in range(17):
            u = i / 16; q = a2.lerp(b2, .04 + .92 * u) + n * (.016 * math.sin(u * math.pi * 7))
            rows.append([bm.verts.new(q + V((0, 0, .27))), bm.verts.new(q + V((0, 0, .95))), bm.verts.new(q + V((0, 0, 1.655)))])
        for r0, r1 in zip(rows, rows[1:]):
            for k in range(2): bm.faces.new((r0[k], r1[k], r1[k + 1], r0[k + 1]))
        o = hc.from_bmesh(bm, "cloth", "cloth_white", smooth=60); m = o.modifiers.new("s", "SOLIDIFY"); m.thickness = .004; m.offset = 0; hc.apply(o); p.append(o)
    for q in pts:
        p += [rod(q + V((0, 0, .05)), q + V((0, 0, .12)), .012, "chrome", 8), disc(q + V((0, 0, .03)), X, .03, .025, "rubber_black", 14, .006)]
    for q in pts[1:3]:
        for z in (.5, 1.5): p.append(disc(q + V((0, 0, z)), Z, .022, .07, "brass", 12))
    return node("privacy_screen", p)


def instrument_cabinet():
    """Glass-fronted mint cabinet, 0.9 x 0.4 x 1.75."""
    p = [box((.90, .025, 1.55), (0, .1875, .975), "mint_paint", .006), box((.94, .42, .04), (0, 0, 1.765), "mint_paint", .012), box((.90, .40, .08), (0, 0, .17), "mint_paint", .012)]
    for x in (-.43, .43):
        p.append(box((.04, .40, 1.55), (x, 0, .975), "mint_paint", .01))
        for y in (-.16, .16): p.append(rod((x * .94, y, 0), (x * .94, y, .14), .020, "chrome", 10))
    p.append(box((.82, .38, .34), (0, .0, .38), "mint_paint", .01))
    for x in (-.205, .205): p += [box((.39, .012, .30), (x, -.195, .38), "mint_paint", .005), rod((x * .22, -.215, .34), (x * .22, -.215, .44), .008, "chrome", 8)]
    for z in (.56, .96, 1.36): p.append(box((.82, .36, .012), (0, 0, z), "glass_wired", .002, seg=1))
    for i in range(9): p += instrument(i % 3, (-.32 + .08 * i, -.04, .575 + (.006 if i % 3 == 2 else 0)), math.pi / 2)
    r = random.Random(2)
    for i in range(8):
        x = -.34 + .097 * i + r.uniform(-.01, .01); h = r.uniform(.10, .22); m = ("glass_amber", "porcelain", "glass_clear", "porcelain")[i % 4]
        p += [rod((x, .06, .966), (x, .06, .966 + h), .032, m, 16, .01), rod((x, .06, .966 + h), (x, .06, 1.0 + h), .016, "plastic_black", 10), box((.04, .003, .04), (x, .027, .966 + h * .5), "card_cream", .001)]
    for x in (-.24, .12): p.append(hc.lathe([(.05, 0), (.09, .008), (.11, .07), (.10, .072), (.085, .018), (.02, .012)], (x, 0, 1.366), mat="brushed_steel", sides=28))
    p += [box((.16, .14, .10), (.32, .02, 1.42), "cloth_white", .02)]
    for x in (-.205, .205):
        for dx in (-.185, .185): p.append(box((.025, .02, 1.17), (x + dx, -.195, 1.155), "cream_enamel", .004))
        for z in (.58, 1.73): p.append(box((.37, .02, .025), (x, -.195, z), "cream_enamel", .004))
        p += [box((.36, .004, 1.13), (x, -.192, 1.155), "glass_clear", .001, seg=1), rod((x * .24, -.215, 1.05), (x * .24, -.215, 1.20), .008, "chrome", 8)]
    return node("instrument_cabinet", p)


def wheelchair():
    p = [box((.46, .44, .06), (0, 0, .50), "upholstery_oxblood", .022, seg=3), box((.44, .05, .46), (0, .235, .80), "upholstery_oxblood", .022, seg=3, rot=(-7, 0, 0))]
    for s in (-1, 1):
        x = s * .245
        p += [tube([(x, .20, .18), (x, .22, .50), (x, .27, 1.02), (x, .34, 1.07), (x, .38, 1.06)], .013, "chrome", 10, 4), rod((x, .33, 1.068), (x, .40, 1.058), .019, "rubber_black", 10),
              tube([(x, .22, .46), (x, -.22, .46), (x, -.30, .42), (x, -.33, .20), (x, -.40, .11)], .013, "chrome", 10, 3), rod((x, .22, .68), (x, -.20, .68), .012, "chrome", 8),
              box((.055, .34, .03), (x, -.01, .70), "wood_walnut", .01), rod((x, -.19, .46), (x, -.19, .69), .012, "chrome", 8), rod((x, -.30, .42), (x, .20, .18), .011, "chrome", 8),
              box((.13, .15, .012), (s * .12, -.43, .10), "dark_enamel", .004), rod((x, -.40, .11), (s * .17, -.42, .10), .010, "chrome", 8)]
        # big wheel
        c = V((s * .31, .14, .30))
        p += [ring(c, X, .285, .018, "rubber_black", 48, 8), ring(c, X, .262, .010, "chrome", 48, 6), ring(c + V((s * .045, 0, 0)), X, .245, .008, "chrome", 48, 6), disc(c, X, .035, .07, "brushed_steel", 16),
              rod((s * .20, .14, .30), c, .012, "chrome", 8)]
        for i in range(12):
            a = i * math.pi / 6; d = V((0, math.cos(a), math.sin(a))); p.append(rod(c + d * .03, c + d * .262, .0035, "chrome", 5, 0))
        for i in range(4):
            a = i * math.pi / 2 + .5; d = V((0, math.cos(a), math.sin(a))); p.append(rod(c + d * .262, c + V((s * .045, 0, 0)) + d * .245, .004, "chrome", 5, 0))
        k = V((s * .24, -.30, .075))
        p += [ring(k, X, .060, .016, "rubber_black", 24, 8), disc(k, X, .048, .022, "brushed_steel", 16), bar(k, (s * .24, -.29, .19), .014, .03, "chrome"), rod((s * .24, -.29, .17), (s * .245, -.29, .30), .014, "chrome", 8)]
    p += [rod((-.245, .14, .30), (.245, .14, .30), .012, "chrome", 8), rod((-.245, .22, .50), (.245, -.22, .30), .010, "chrome", 8), rod((.245, .22, .50), (-.245, -.22, .30), .010, "chrome", 8)]
    return node("wheelchair", p)


def sign_stand():
    """A small enamel notice on a post, 0.9 x 0.3 at 0.55 m, for words that have no wall."""
    p = [disc((0, 0, .012), Z, .17, .025, "dark_steel", 28), rod((0, .02, .02), (0, .02, .52), .018, "brushed_steel", 12), box((.88, .018, .28), (0, 0, .62), "dark_enamel", .006),
         box((.90, .012, .015), (0, -.004, .762), "brushed_steel", .002), box((.90, .012, .015), (0, -.004, .478), "brushed_steel", .002), bolts([(x, -.009, z) for x in (-.41, .41) for z in (.51, .73)], (0, -1, 0), .008, .006, "brass")]
    return node("sign_stand", p)


# ---- pipe runs, built on the numbers ch3.py uses (engine metres relative to the model's place)
def pipe_run(points, r, mat, bend=.16):
    """A round pipe through engine-space corners with swept bends and flanges."""
    P = [V((x, -z, y)) for x, y, z in points]; path = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, w = (a - b).normalized(), (c - b).normalized(); k = min(bend, (a - b).length * .45, (c - b).length * .45)
        path += [b + u * k * (1 - t) ** 2 + w * k * t ** 2 for t in (i / 6 for i in range(7))]
    path.append(P[-1])
    out = [tube(path, r, mat, 14)]
    for a, b in zip(P, P[1:]):
        d = b - a; L = d.length
        if L < .5: continue
        n = max(1, int(L / 2.6))
        for i in range(n): out.append(disc(a + d * ((i + .5) / n), d, r * 1.45, .05, "gun_steel", 18, .006))
    return out


PLANT_AT = (47.0, -70.0)


def plant_lines():
    """The three oxygen lines, tank to port. Origin on the plant floor at x 47, z -70; ceiling 5 m."""
    p = []
    for n, (src, port, h) in enumerate(((44, -74, 3.3), (47, -68, 3.75), (50, -71, 4.2))):
        mat = ("copper", "brushed_steel", "rusty_steel")[n]
        x, z0, z1 = src - PLANT_AT[0], -62.7 - PLANT_AT[1], port - PLANT_AT[1]
        xe = 54.82 - PLANT_AT[0]; zd = z1 + .34
        p += pipe_run([(x, 1.70, z0), (x, h, z0), (x, h, z1), (xe, h, z1), (xe, h, zd), (xe, 1.35, zd), (55.0 - PLANT_AT[0], 1.35, zd)], .065, mat)
        p += flange((55.0 - PLANT_AT[0] - .014, -zd, 1.35), (-1, 0, 0), .11)
        for hx, hz in ((x, (z0 + z1) / 2), ((x + xe) / 2, z1), (x, z1 + .6)):
            p += [rod((hx, -hz, h + .06), (hx, -hz, 5.0), .012, "dark_steel", 8), ring((hx, -hz, h), Y if abs(hz - z1) < .01 else X, .078, .012, "dark_steel", 20, 6), box((.16, .10, .02), (hx, -hz, 4.99), "dark_steel", .004)]
    return node("plant_lines", p)


WARD_AT = (31.75, -70.75)


def ward_pipe():
    """The Orderly's ceiling loop at 3.3 m under a 3.4 m ceiling. Origin on the ward floor at x 32.8, z -70.75."""
    x, z = 4.8, 3.75
    pts = [(0, 3.3, z), (-x, 3.3, z), (-x, 3.3, -z), (x, 3.3, -z), (x, 3.3, z), (0, 3.3, z)]
    p = pipe_run(pts, .05, "copper", .22)
    for hx, hz in ((-3.0, z), (-1.0, z), (1.0, z), (3.0, z), (-3.0, -z), (-1.0, -z), (1.0, -z), (3.0, -z), (-x, -1.9), (-x, 0), (-x, 1.9), (x, -1.9), (x, 0), (x, 1.9)):
        p += [box((.035, .035, .08), (hx, -hz, 3.36), "dark_steel", .004), box((.14, .14, .015), (hx, -hz, 3.393), "dark_steel", .003)]
    return node("ward_pipe", p)


CH1 = {
    "machinery/sorting_arm": lambda: (sorting_arm(), {"camera": [((-.8, -5.4, 1.9), (0, 0, 1.45), 46), ((2.6, -3.2, 2.4), (0, 0, 1.6), 44), ((.5, -1.5, 2.1), (.3, 0, 2.0), 40), ((-3.6, -2.4, 1.6), (-.6, 0, 1.3), 46)]}),
    "machinery/pane_4m": lambda: (pane_4m(), {"camera": [((-1.5, -5.0, 1.6), (0, 0, 1.2), 46), ((-2.6, -1.2, .6), (-1.9, 0, .2), 40)]}),
    "machinery/pane_4m_claim": lambda: (pane_4m_claim(), {"camera": [((-1.5, -5.0, 1.6), (0, 0, 1.2), 46), ((-.7, -1.6, 1.55), (0, 0, 1.3), 48), ((.9, 1.5, 1.6), (0, 0, 1.3), 48)]}),
    "machinery/lockout_hasp": lambda: (lockout_hasp(), {"floor": False, "camera": [((-.25, -.65, 1.14), (-.12, 0, .99), 36), ((-.55, -.4, 1.2), (-.12, 0, .99), 36)]}),
    "machinery/tag_dispenser": lambda: (tag_dispenser(), {"camera": [((-.25, -.45, .32), (0, 0, .09), 36), ((0, -.55, .2), (0, 0, .09), 32)]}),
    "machinery/baggage_tag_big": lambda: (baggage_tag_big(), {"floor": False, "camera": [((-.03, -.42, -.09), (0, 0, -.105), 36), ((.25, -.3, -.02), (0, 0, -.1), 40)]}),
    "machinery/pull_cable": lambda: (pull_cable(), {"camera": [((-1.0, -2.6, 1.6), (.1, .1, 1.45), 42), ((-.9, -.9, 1.5), (.1, .15, 1.45), 40)]}),
    "machinery/lever_post": lambda: (lever_post(), {"camera": [((-.9, -1.6, 1.5), (0, 0, .65), 42), ((0, -.9, 1.1), (0, 0, .9), 36), ((.3, -3.0, 1.62), (0, 0, .7), 36), ((1.4, .6, 1.3), (0, 0, .75), 42)]}),
    "machinery/carriage_clamp": lambda: (carriage_clamp(), {"camera": [((-3.0, -8.0, 2.4), (-.7, 0, 2.7), 46), ((1.0, -2.0, 4.2), (-.1, .5, 4.65), 46), ((.2, -.5, 7.2), (0, .5, 4.65), 40), ((-3.4, -1.7, 1.9), (-1.7, .7, 1.6), 46)]}),
    "machinery/clamp_latch": lambda: (clamp_latch(), {"floor": False, "camera": [((-.3, -.9, .25), (0, 0, .12), 40), ((.5, -.7, .3), (0, 0, .12), 40)]}),
    "machinery/rail_hanger": lambda: (rail_hanger(), {"camera": [((-4.0, -9.0, 3.0), (0, 0, 3.3), 44), ((-.8, -1.2, .6), (0, 0, .2), 40), ((-1.0, -1.4, 5.8), (0, 0, 6.3), 40)]}),
    "machinery/recall_box": lambda: (recall_box(), {"camera": [((-.5, -1.0, .2), (0, -.05, 0), 38), ((.8, -.7, .35), (.05, -.05, 0), 40)]}),
    "machinery/tender": lambda: (tender(), {"floor": False, "camera": [((-17, -19, 7), (0, 0, 0), 40), ((30, -12, 4), (0, 0, 0), 30), ((0, -34, 12), (0, 0, 0), 30), ((-45, -20, -6), (0, 0, 0), 20)]}),
}

CH3 = {
    "machinery/workbench": lambda: (workbench(), {"camera": [((-1.6, -3.0, 2.0), (0, 0, 1.0), 46), ((.9, -1.5, 1.6), (.5, 0, 1.15), 46), ((-1.7, -1.3, 1.3), (-.9, -.2, .9), 44)]}),
    "machinery/tool_wall": lambda: (tool_wall(), {"camera": [((-.6, -2.4, 1.7), (0, 0, 1.55), 42)]}),
    "machinery/parts_shelf": lambda: (parts_shelf(), {"camera": [((-1.4, -3.0, 1.6), (0, 0, .95), 46)]}),
    "machinery/hospital_bed": lambda: (hospital_bed(), {"camera": [((-1.9, -2.3, 1.7), (0, 0, .55), 42)]}),
    "machinery/hospital_bed_occupied": lambda: (hospital_bed_occupied(), {"camera": [((-1.9, -2.3, 1.8), (0, 0, .6), 42), ((-2.6, 0, 1.0), (0, 0, .65), 42), ((0, -.4, 2.6), (0, .15, .6), 44)]}),
    "machinery/hospital_bed_asleep": lambda: (hospital_bed_asleep(), {"camera": [((-1.9, -2.3, 1.8), (0, 0, .6), 42), ((-.9, 1.6, 1.5), (0, .55, .7), 40), ((0, -1.9, 1.62), (0, .3, .6), 42), ((1.3, .6, 1.3), (0, .7, .68), 38)]}),
    "machinery/iv_stand": lambda: (iv_stand(), {"camera": [((-1.1, -2.4, 1.4), (0, 0, .95), 44)]}),
    "machinery/bedside_cabinet": lambda: (bedside_cabinet(), {"camera": [((-.9, -1.4, 1.3), (0, 0, .5), 42)]}),
    "machinery/instrument_tray": lambda: (instrument_tray(), {"camera": [((-.25, -.45, .4), (0, 0, 0), 42)]}),
    "machinery/dropped_tray": lambda: (dropped_tray(), {"camera": [((-.6, -1.0, .85), (0, 0, 0), 42)]}),
    "machinery/valve_wheel": lambda: (valve_wheel(), {"floor": False, "camera": [((-.8, -1.1, .3), (0, -.08, 0), 44), ((1.2, -.25, .15), (0, -.08, 0), 44)]}),
    "machinery/valve_post": lambda: (valve_post(), {"camera": [((-1.3, -2.0, 1.6), (0, 0, .75), 42)]}),
    "machinery/oxygen_tank_rack": lambda: (oxygen_tank_rack(), {"camera": [((-1.5, -2.4, 1.7), (0, 0, .95), 42)]}),
    "machinery/compressor": lambda: (compressor(), {"camera": [((-1.6, -3.0, 1.9), (0, 0, .95), 44), ((.3, -3.3, 1.3), (0, 0, 1.0), 40), ((2.6, -1.5, 2.0), (0, 0, 1.0), 44)]}),
    "machinery/wall_intercom": lambda: (wall_intercom(), {"floor": False, "camera": [((-.5, -.9, .15), (0, -.05, -.05), 40)]}),
    "machinery/restraint_tape": lambda: (restraint_tape(), {"camera": [((-.5, -2.6, 1.5), (0, 0, 1.0), 44), ((.1, -.8, 1.2), (.1, 0, 1.08), 40)]}),
    "machinery/privacy_screen": lambda: (privacy_screen(), {"camera": [((-1.4, -2.8, 1.6), (0, 0, .9), 44)]}),
    "machinery/instrument_cabinet": lambda: (instrument_cabinet(), {"camera": [((-1.1, -2.3, 1.5), (0, 0, .95), 44), ((.3, -1.0, 1.25), (0, 0, 1.05), 46)]}),
    "machinery/wheelchair": lambda: (wheelchair(), {"camera": [((-1.6, -1.8, 1.3), (0, 0, .5), 42), ((2.2, 0, .7), (0, 0, .55), 40)]}),
    "machinery/sign_stand": lambda: (sign_stand(), {"camera": [((-.8, -1.6, .9), (0, 0, .45), 40)]}),
    "machinery/plant_lines": lambda: (plant_lines(), {"floor": False, "camera": [((-10, -9, 9), (1, 1, 2.5), 50), ((-7.5, 0, 1.6), (6, 0, 3.0), 65)]}),
    "machinery/ward_pipe": lambda: (ward_pipe(), {"floor": False, "camera": [((-7, -8, 7), (0, 0, 3.3), 46)]}),
}

BUILDERS = {**CH1, **CH3}

if __name__ == "__main__":
    hc.main(BUILDERS)
