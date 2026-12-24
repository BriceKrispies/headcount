"""Furniture and fittings of the liner: benches, lamps, levers, railings, doors, hatches, sign, trolley, clamp, bell, O2.

python tools/blend.py assets_src/blender/fittings.py [names...] [--preview] [--no-export]
Authoring space: metres, Z up, front faces -Y, origin on the floor under the centre unless the piece hangs or pivots.
Every moving part is a child node whose origin is its pivot. Sockets are empties named socket_*.
"""
import math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hc
from mathutils import Matrix, Vector


def ch(points, r=.012, mat="chrome", smooth=0, name="tube", sides=10):
    """Round chrome (or other) tube through points."""
    return hc.tube(points, r, mat, sides=sides, smooth=smooth, name=name)


def sock(name, loc, rot=(0, 0, 0), to=None):
    return hc.socket(name, loc, rot, to)


def node(name, parts, pivot, root):
    """Join parts into one moving node whose origin is pivot, and parent it to root."""
    n = hc.join(name, parts, origin=pivot)
    hc.parent(n, root)
    return n


def finish_root(name, parts):
    return hc.join(name, parts, origin=(0, 0, 0))


def screws(points, axis=(0, -1, 0), r=.0035, h=.003, mat="brushed_steel"):
    return hc.bolts(points, r, h, axis, mat, name="screws")


# ---------------------------------------------------------------- benches and seating
def bench4():
    """Four corduroy seats on a chrome frame. Reference 01 and 03: burnt-orange cord, tubular chrome arms."""
    parts = []
    arms = [-1.25 + .625 * i for i in range(5)]
    for y in (-.36, .40):
        parts.append(ch([(-1.25, y, .03), (1.25, y, .03)], .014, name="runner"))
    for x in arms:
        parts.append(ch([(x, -.36, .03), (x, -.36, .62), (x, .40, .62), (x, .40, .03)], .014, smooth=3, name="arm"))
        parts.append(ch([(x, .40, .62), (x, .40, .92)], .014, name="back_post"))
        parts.append(hc.cyl(.018, .006, (x, -.36, .0), (0, 0, 0), "rubber_black", .002, 10, name="foot"))
        parts.append(hc.cyl(.018, .006, (x, .40, .0), (0, 0, 0), "rubber_black", .002, 10, name="foot"))
    parts.append(ch([(-1.25, .40, .92), (1.25, .40, .92)], .016, name="top_rail"))
    parts.append(ch([(-1.25, -.36, .30), (1.25, -.36, .30)], .010, name="seat_rail"))
    for sx in (-.9375, -.3125, .3125, .9375):
        parts.append(hc.box((.58, .53, .14), (sx, -.085, .355), mat="upholstery_orange", bevel=.025, segments=3, name="seat"))
        parts.append(hc.box((.58, .14, .44), (sx, .26, .64), mat="upholstery_orange", bevel=.03, segments=3, name="back"))
        for dx in (-.22, 0, .22):
            parts.append(hc.sphere(.009, (sx + dx, .33, .66), mat="upholstery_oxblood", rings=6, name="button"))
    return finish_root("props/bench4", parts)


# ---------------------------------------------------------------- lamps
def globe_lamp():
    parts = [hc.cyl(.15, .025, (0, 0, .0125), mat="brushed_steel", bevel=.004, name="foot"),
             hc.cyl(.02, 1.22, (0, 0, .025 + .61), mat="brushed_steel", bevel=.002, name="post"),
             hc.cyl(.034, .03, (0, 0, 1.25), mat="brushed_steel", bevel=.003, name="collar"),
             hc.cyl(.06, .02, (0, 0, .82), mat="brushed_steel", bevel=.003, sides=24, name="ring"),
             hc.sphere(.12, (0, 0, 1.38), mat="lamp_globe", rings=18, name="globe")]
    root = finish_root("props/globe_lamp", parts)
    sock("socket_light", (0, 0, 1.38), to=root)
    return root


def wall_lamp():
    parts = [hc.box((.14, .02, .20), (0, .01, .10), mat="cream_enamel", bevel=.006, name="plate"),
             ch([(0, -.02, .20), (0, -.07, .22), (0, -.10, .24)], .008, name="arm", smooth=2),
             hc.cyl(.09, .05, (0, -.12, .24), (90, 0, 0), "cream_enamel", .006, 28, name="housing"),
             hc.cyl(.075, .012, (0, -.148, .24), (90, 0, 0), "lamp_warm", .002, 28, name="glass")]
    root = finish_root("props/wall_lamp", parts)
    sock("socket_light", (0, -.16, .24), to=root)
    return root


def ceiling_strip():
    parts = [hc.box((1.24, .14, .06), (0, 0, 0), mat="cream_clean", bevel=.008, name="housing"),
             hc.box((1.12, .06, .02), (0, 0, -.034), mat="lamp_cold", bevel=.002, name="tube")]
    for x in (-.6, .6):
        parts.append(hc.box((.02, .15, .07), (x, 0, 0), mat="brushed_steel", bevel=.002, name="end"))
    root = finish_root("props/ceiling_strip", parts)
    sock("socket_light", (0, 0, -.045), to=root)
    return root


def bulkhead_lamp():
    """Caged bulkhead lamp of reference 05: a cream can with a wire cage."""
    parts = [hc.box((.12, .03, .16), (0, .015, 0), mat="cream_enamel", bevel=.005, name="mount"),
             hc.cyl(.085, .14, (0, -.05, 0), (90, 0, 0), "cream_enamel", .006, 28, name="can"),
             hc.cyl(.072, .012, (0, -.122, 0), (90, 0, 0), "lamp_warm", .002, 28, name="glass")]
    for i in range(6):
        a = math.radians(i * 60)
        parts.append(ch([(.088 * math.cos(a), -.13, .088 * math.sin(a)), (.085 * math.cos(a), -.06, .085 * math.sin(a))], .0045, name="cage_bar", sides=6))
    parts.append(ch([(.088, -.13, 0), (0, -.13, .088), (-.088, -.13, 0), (0, -.13, -.088), (.088, -.13, 0)], .0045, name="cage_ring", sides=6, smooth=0))
    root = finish_root("props/bulkhead_lamp", parts)
    sock("socket_light", (0, -.13, 0), to=root)
    return root


def desk_lamp():
    parts = [hc.cyl(.07, .02, (0, 0, .01), mat="brass", bevel=.004, name="base"),
             ch([(0, 0, .02), (0, 0, .30), (.02, -.02, .48)], .010, mat="brass", smooth=3, name="arm"),
             hc.cyl(.16, .12, (.03, -.05, .52), (0, 0, 0), "cloth_oxblood", .004, 30, r2=.06, name="shade"),
             hc.sphere(.03, (.03, -.05, .49), mat="lamp_warm", rings=8, name="bulb")]
    root = finish_root("props/desk_lamp", parts)
    sock("socket_light", (.03, -.05, .49), to=root)
    return root


def dynamo_lamp():
    """Wall hand crank lamp: the crank turns, a lamp sits above it."""
    parts = [hc.box((.22, .08, .26), (0, .04, 0), mat="cream_enamel", bevel=.008, name="housing"),
             hc.cyl(.07, .02, (0, -.005, .10), (90, 0, 0), "brass", .003, 28, name="collar"),
             hc.sphere(.05, (0, -.07, .10), (1, .6, 1), mat="lamp_warm", rings=8, name="lamp")]
    root = finish_root("props/dynamo_lamp", parts)
    crank = [hc.cyl(.035, .012, (0, -.07, 0), (90, 0, 0), "brass", .003, 24, name="disc"),
             ch([(0, -.08, 0), (0, -.13, 0), (0, -.13, .09)], .009, mat="brass", smooth=0, name="handle")]
    node("crank", crank, (0, -.07, 0), root)
    sock("socket_light", (0, -.09, .10), to=root)
    return root


def wall_switch():
    """Yellow wall switch with a red ball lever (reference 01, right wall). The lever pivots about X."""
    parts = [hc.box((.14, .02, .22), (0, .01, 0), mat="cream_enamel", bevel=.005, name="plate"),
             hc.box((.10, .07, .16), (0, -.045, 0), mat="yellow_paint", bevel=.008, name="housing"),
             hc.box((.08, .01, .12), (0, -.083, 0), mat="dark_enamel", bevel=.003, name="face")]
    for dz in (-.085, .085):
        parts.append(hc.sphere(.004, (0, -.088, dz), mat="brushed_steel", rings=5, name="screw"))
    root = finish_root("props/wall_switch", parts)
    pivot = (0, -.045, .09)
    lever = [hc.cyl(.012, .02, (0, -.045, .09), (90, 0, 0), "brushed_steel", .002, 12, name="boss"),
             ch([(0, -.045, .09), (0, -.045, .14), (0, -.045, .20)], .0045, mat="brass", smooth=0, name="stick"),
             hc.sphere(.018, (0, -.045, .215), mat="red_paint", rings=10, name="ball")]
    node("lever", lever, pivot, root)
    return root


# ---------------------------------------------------------------- railings
def _railing(length, name):
    parts = []
    n = max(2, round(length / .5))
    xs = [-length / 2 + length * i / n for i in range(n + 1)]
    parts.append(ch([(-length / 2, 0, 1.05), (length / 2, 0, 1.05)], .024, name="handrail"))
    parts.append(ch([(-length / 2, 0, .60), (length / 2, 0, .60)], .014, name="midrail"))
    parts.append(hc.box((length - .06, .02, .40), (0, 0, .25), mat="cream_enamel", bevel=.006, name="panel"))
    parts.append(hc.box((length, .05, .06), (0, 0, .03), mat="dark_steel", bevel=.006, name="kick"))
    for x in xs:
        parts.append(hc.cyl(.024, 1.05, (x, 0, .525), (0, 0, 0), "brushed_steel", .003, 16, name="post"))
        parts.append(hc.cyl(.034, .006, (x, 0, .003), (0, 0, 0), "brushed_steel", .002, 16, name="foot"))
    for x in [-length / 2 + .08 + i * (length - .16) / max(1, round(length / .25)) for i in range(round(length / .25) + 1)]:
        parts.append(hc.sphere(.0045, (x, -.012, .52), mat="brushed_steel", rings=5, name="rivet"))
    return finish_root(name, parts)


def railing_2m():
    return _railing(2.0, "props/railing_2m")


def railing_1m():
    return _railing(1.0, "props/railing_1m")


def railing_end():
    parts = [ch([(0, 0, 1.05), (.3, 0, 1.05), (.3, .25, 1.05)], .024, smooth=0, name="handrail"),
             hc.cyl(.024, 1.05, (0, 0, .525), (0, 0, 0), "brushed_steel", .003, 16, name="post"),
             hc.sphere(.035, (0, 0, 1.08), mat="brushed_steel", rings=10, name="cap"),
             hc.box((.02, .30, .40), (0, .15, .25), mat="cream_enamel", bevel=.006, name="panel"),
             hc.box((.06, .30, .06), (0, .15, .03), mat="dark_steel", bevel=.006, name="kick")]
    return finish_root("props/railing_end", parts)


# ---------------------------------------------------------------- doors and hatches
def door_service():
    """1.1 x 2.2 service door. Frame static, leaf hinged at its left edge, wired glass slot, push plate, lever."""
    frame = [hc.box((.05, .10, 2.2), (-.525, 0, 1.1), mat="cream_enamel", bevel=.008, name="jamb"),
             hc.box((.05, .10, 2.2), (.525, 0, 1.1), mat="cream_enamel", bevel=.008, name="jamb"),
             hc.box((1.1, .10, .05), (0, 0, 2.175), mat="cream_enamel", bevel=.008, name="head"),
             hc.box((1.1, .14, .03), (0, 0, .015), mat="dark_steel", bevel=.004, name="sill")]
    for z in (.2, 1.0, 1.9):
        frame.append(hc.sphere(.0045, (-.5, -.052, z), mat="brushed_steel", rings=5, name="hinge_bolt"))
    root = finish_root("props/door_service", frame)
    pivot = (-.475, 0, 0)
    leaf = [hc.box((.95, .05, 2.05), (0, 0, 1.075), mat="cream_clean", bevel=.006, name="slab"),
            hc.box((.30, .01, .38), (.0, -.03, 1.42), mat="glass_wired", bevel=0, name="pane"),
            hc.box((.34, .006, .02), (0, -.031, 1.23), mat="dark_steel", bevel=.001, name="bezel"),
            hc.box((.34, .006, .02), (0, -.031, 1.61), mat="dark_steel", bevel=.001, name="bezel"),
            hc.box((.02, .006, .40), (-.16, -.031, 1.42), mat="dark_steel", bevel=.001, name="bezel"),
            hc.box((.02, .006, .40), (.16, -.031, 1.42), mat="dark_steel", bevel=.001, name="bezel"),
            hc.box((.20, .008, .08), (.22, -.031, .95), mat="brushed_steel", bevel=.003, name="push"),
            hc.cyl(.012, .14, (.38, -.10, .95), (90, 0, 0), "brass", .003, 12, name="handle"),
            hc.cyl(.012, .04, (.38, -.03, .95), (90, 0, 0), "brass", .002, 12, name="rose"),
            hc.cyl(.012, .22, (-.475, -.03, .45), (0, 0, 0), "brushed_steel", .002, 12, name="knuckle"),
            hc.cyl(.012, .22, (-.475, -.03, 1.65), (0, 0, 0), "brushed_steel", .002, 12, name="knuckle")]
    for z in (.5, 1.0, 1.6):
        leaf.append(hc.box((.005, .012, .002), (-.2 + .0, -.03, z), mat="dark_steel", bevel=0, name="wire"))
    for i in range(-3, 4):
        leaf.append(hc.box((.30, .004, .002), (0, -.036, 1.42 + i * .05), mat="dark_steel", bevel=0, name="wire"))
        leaf.append(hc.box((.002, .004, .38), (i * .05, -.036, 1.42), mat="dark_steel", bevel=0, name="wire"))
    node("leaf", leaf, pivot, root)
    return root


def crew_gate():
    """Waist-high gate 1.8 x 1.15 for a gap in the lane dividers: two barred leaves on a floor track that slide along the dividers."""
    root = finish_root("props/crew_gate", [hc.box((1.8, .05, .012), (0, -.10, .006), mat="dark_steel", bevel=.002, name="track")])

    def leaf(side):
        cx = side * .45
        p = [hc.box((.88, .03, .30), (cx, -.10, .80), mat="yellow_paint", bevel=.006, name="plate"),
             hc.box((.88, .03, .14), (cx, -.10, .13), mat="dark_steel", bevel=.006, name="kick")]
        for x in (-.42, .42):
            p.append(hc.cyl(.02, 1.09, (cx + x, -.10, .585), (0, 0, 0), "brushed_steel", .003, 14, name="stile"))
        for z in (.36, .52, 1.12):
            p.append(hc.cyl(.015, .86, (cx, -.10, z), (0, 90, 0), "brushed_steel", .002, 12, name="bar"))
        for y, turn in ((-.1165, 0), (-.0835, 180)):
            p.append(hc.text("CREW", .17, (cx, y, .80), (90, 0, turn), "ink_black", name="word"))
        return p
    node("leaf_l", leaf(-1), (-.45, 0, 0), root)
    node("leaf_r", leaf(1), (.45, 0, 0), root)
    return root


def door_slide():
    """Public door 2.0 x 2.4: two glazed leaves that slide apart on a head track."""
    frame = [hc.box((.08, .14, 2.4), (-1.0 + .04, 0, 1.2), mat="dark_steel", bevel=.008, name="jamb"),
             hc.box((.08, .14, 2.4), (1.0 - .04, 0, 1.2), mat="dark_steel", bevel=.008, name="jamb"),
             hc.box((2.0, .16, .18), (0, 0, 2.31), mat="cream_enamel", bevel=.01, name="head"),
             hc.box((2.0, .18, .10), (0, 0, .05), mat="dark_steel", bevel=.006, name="sill"),
             hc.box((1.92, .05, .05), (0, .08, 2.18), mat="dark_steel", bevel=.004, name="track")]
    root = finish_root("props/door_slide", frame)

    def leaf_parts(side):
        cx = side * .475
        p = [hc.box((.94, .05, 2.2), (cx, 0, 1.1), mat="brushed_steel", bevel=.006, name="slab"),
             hc.box((.82, .01, 1.46), (cx, -.03, 1.36), mat="glass_clear", bevel=0, name="glass"),
             hc.box((.02, .02, .08), (cx - side * .40, -.04, 1.1), mat="chrome", bevel=.003, name="pull"),
             hc.box((.02, .02, .08), (cx + side * .40, -.04, 1.1), mat="chrome", bevel=.003, name="pull"),
             hc.box((.94, .006, .02), (cx, -.035, .82), mat="cream_enamel", bevel=.002, name="band"),
             hc.box((.94, .006, .02), (cx, -.035, 2.04), mat="cream_enamel", bevel=.002, name="band")]
        return p
    node("leaf_l", leaf_parts(-1), (-.475, 0, 0), root)
    node("leaf_r", leaf_parts(1), (.475, 0, 0), root)
    return root


def door_pressure():
    """1.4 x 2.3 pressure hatch: a leaf hinged at the left, a spoked wheel on its face, and a gauge on the leaf."""
    frame = [hc.box((.12, .24, 2.3), (-.66, 0, 1.15), mat="rusty_steel", bevel=.012, name="jamb"),
             hc.box((.12, .24, 2.3), (.66, 0, 1.15), mat="rusty_steel", bevel=.012, name="jamb"),
             hc.box((1.4, .24, .12), (0, 0, 2.24), mat="rusty_steel", bevel=.012, name="head"),
             hc.box((1.4, .26, .10), (0, 0, .05), mat="dark_steel", bevel=.008, name="sill")]
    for z in (.35, 1.1, 1.9):
        frame.append(hc.sphere(.008, (.66, -.13, z), mat="brushed_steel", rings=6, name="bolt"))
    root = finish_root("props/door_pressure", frame)
    pivot = (-.6, 0, 0)
    leaf = [hc.box((1.2, .10, 2.16), (0, 0, 1.08), mat="dark_steel", bevel=.01, name="slab"),
            hc.box((1.0, .004, .14), (0, -.052, 1.7), mat="yellow_paint", bevel=.002, name="stripe")]
    for x, z in ((-.5, .15), (.5, .15), (-.5, 2.0), (.5, 2.0)):
        leaf.append(hc.sphere(.008, (x, -.052, z), mat="brushed_steel", rings=6, name="bolt"))
    leaf.append(hc.cyl(.03, .02, (.45, -.06, 1.80), (90, 0, 0), "brushed_steel", .004, 24, name="gauge_bezel"))
    leaf.append(hc.cyl(.058, .006, (.45, -.075, 1.80), (90, 0, 0), "cream_clean", .002, 32, name="gauge_face"))
    node("leaf", leaf, pivot, root)
    wc = (0, -.07, 1.05)
    wparts = [hc.lathe([(.16 + .012 * math.cos(a), .012 * math.sin(a)) for a in [i * 2 * math.pi / 20 for i in range(21)]], wc, (90, 0, 0), "brass", 24, name="rim", smooth=35),
              hc.cyl(.03, .05, wc, (90, 0, 0), "brass", .004, 16, name="hub")]
    for a in (0, 60, 120):
        wparts.append(hc.box((.30, .018, .018), wc, (0, a, 0), mat="brass", bevel=.003, name="spoke"))
    node("wheel", wparts, wc, root)
    node("needle", [hc.box((.004, .004, .04), (.45, -.09, 1.82), (0, 0, 0), mat="red_paint", bevel=0, name="needle")], (.45, -.09, 1.80), root)
    return root


def hatch_floor():
    """0.9 square floor hatch, cover hinged on its back edge."""
    frame = [hc.box((.98, .08, .03), (0, .46, .015), mat="dark_steel", bevel=.004, name="frame"),
             hc.box((.98, .08, .03), (0, -.46, .015), mat="dark_steel", bevel=.004, name="frame"),
             hc.box((.08, .9, .03), (-.46, 0, .015), mat="dark_steel", bevel=.004, name="frame"),
             hc.box((.08, .9, .03), (.46, 0, .015), mat="dark_steel", bevel=.004, name="frame")]
    root = finish_root("props/hatch_floor", frame)
    cover = [hc.box((.88, .88, .03), (0, 0, .015), mat="service_grate", bevel=.004, name="cover")]
    for x in (-.25, 0, .25):
        cover.append(hc.box((.2, .03, .006), (x, -.2, .034), mat="dark_steel", bevel=0, name="grip"))
    node("cover", cover, (0, .44, .015), root)
    return root


def vent_cover():
    """Wall grille with a louvred cover hinged on its top edge."""
    frame = [hc.box((.5, .03, .04), (0, -.015, .28), mat="cream_clean", bevel=.004, name="frame"),
             hc.box((.5, .03, .04), (0, -.015, -.28), mat="cream_clean", bevel=.004, name="frame"),
             hc.box((.04, .03, .6), (-.23, -.015, 0), mat="cream_clean", bevel=.004, name="frame"),
             hc.box((.04, .03, .6), (.23, -.015, 0), mat="cream_clean", bevel=.004, name="frame")]
    root = finish_root("props/vent_cover", frame)
    louv = [hc.box((.42, .02, .52), (0, -.02, 0), mat="cream_clean", bevel=.003, name="panel")]
    for i in range(9):
        louv.append(hc.box((.42, .012, .010), (0, -.036, -.2 + i * .05), mat="cream_clean", bevel=.002, name="louvre"))
    node("cover", louv, (0, -.012, .26), root)
    return root


def junction_box():
    frame = [hc.box((.30, .12, .40), (0, .06, .20), mat="cream_enamel", bevel=.008, name="box"),
             hc.cyl(.02, .04, (-.09, -.005, .04), (90, 0, 0), "brass", .002, 14, name="gland"),
             hc.cyl(.02, .04, (.0, -.005, .04), (90, 0, 0), "brass", .002, 14, name="gland"),
             hc.cyl(.02, .04, (.09, -.005, .04), (90, 0, 0), "brass", .002, 14, name="gland")]
    for x in (-.13, .13):
        for z in (.05, .35):
            frame.append(hc.sphere(.007, (x, -.005, z), mat="brushed_steel", rings=5, name="screw"))
    root = finish_root("props/junction_box", frame)
    door = [hc.box((.26, .014, .34), (0, -.007, .20), mat="cream_clean", bevel=.004, name="door"),
            hc.box((.06, .02, .14), (.11, -.02, .20), mat="dark_steel", bevel=.003, name="catch")]
    node("cover", door, (-.13, -.014, .20), root)
    return root


def fuse_panel():
    frame = [hc.box((.50, .10, .60), (0, .05, .30), mat="panel_brown", bevel=.008, name="panel")]
    for r in range(4):
        for c in range(6):
            frame.append(hc.box((.05, .02, .07), (-.2 + c * .08, -.012, .12 + r * .13), mat="dark_enamel", bevel=.004, name="fuse"))
    root = finish_root("props/fuse_panel", frame)
    cover = [hc.box((.46, .014, .56), (0, -.007, .30), mat="yellow_paint", bevel=.005, name="cover"),
             hc.box((.30, .02, .06), (0, -.02, .30), mat="dark_steel", bevel=.004, name="window")]
    node("cover", cover, (0, -.014, .58), root)
    return root


def speaker_horn():
    """Cream horn speaker on a brass bracket, mouth facing -Y."""
    parts = [hc.box((.08, .04, .10), (0, .02, 0), mat="cream_enamel", bevel=.004, name="bracket"),
             hc.cyl(.045, .16, (0, -.08, 0), (90, 0, 0), "cream_enamel", .004, 24, r2=.11, name="horn"),
             hc.cyl(.12, .015, (0, -.16, 0), (90, 0, 0), "brass", .004, 28, name="mouth")]
    root = finish_root("props/speaker_horn", parts)
    sock("socket_sound", (0, -.17, 0), to=root)
    return root


def pa_speaker():
    parts = [hc.box((.30, .10, .40), (0, .05, 0), mat="cream_enamel", bevel=.01, name="box")]
    for i in range(12):
        parts.append(hc.box((.24, .01, .008), (0, -.052, -.16 + i * .03), mat="dark_steel", bevel=.001, name="slat"))
    for x in (-.12, .12):
        for z in (-.17, .17):
            parts.append(hc.sphere(.006, (x, -.052, z), mat="brushed_steel", rings=5, name="screw"))
    return finish_root("props/pa_speaker", parts)


def camera_eye():
    """Ceiling camera: a bracket, a dark ball that turns, and a red lens."""
    base = [hc.box((.12, .03, .12), (0, .015, 0), mat="dark_enamel", bevel=.004, name="mount"),
            hc.cyl(.02, .12, (0, -.03, .0), (90, 0, 0), "dark_steel", .003, 12, name="arm")]
    root = finish_root("props/camera_eye", base)
    ball = [hc.sphere(.05, (0, -.08, 0), mat="dark_enamel", rings=14, name="ball"),
            hc.cyl(.02, .02, (0, -.13, 0), (90, 0, 0), "plastic_black", .002, 16, name="lens_barrel"),
            hc.sphere(.008, (0, -.145, 0), mat="lens_red", rings=6, name="lens")]
    node("ball", ball, (0, -.08, 0), root)
    sock("socket_beam", (0, -.15, 0), to=root)
    return root


# ---------------------------------------------------------------- cabinets and furniture
def trash_bin():
    body = [hc.cyl(.20, .60, (0, 0, .30), (0, 0, 0), "dark_steel", .008, 28, r2=.17, name="bin")]
    body.append(hc.cyl(.02, .02, (.0, -.20, .30), (0, 0, 0), "brushed_steel", .003, 12, name="band"))
    root = finish_root("props/trash_bin", body)
    lid = [hc.cyl(.215, .03, (0, 0, .615), (0, 0, 0), "dark_steel", .006, 28, name="lid"),
           hc.cyl(.04, .02, (0, 0, .64), (0, 0, 0), "brushed_steel", .003, 12, name="knob")]
    node("door", lid, (0, .21, .615), root)
    return root


def stool():
    parts = [hc.cyl(.02, .66, (0, 0, .36), (0, 0, 0), "chrome", .003, 14, name="post"),
             hc.cyl(.18, .02, (0, 0, .02), (0, 0, 0), "chrome", .004, 32, name="foot"),
             hc.cyl(.20, .08, (0, 0, .72), (0, 0, 0), "leather_black", .02, 32, name="seat"),
             hc.cyl(.05, .04, (0, 0, .69), (0, 0, 0), "chrome", .004, 20, name="collar")]
    return finish_root("props/stool", parts)


def tool_chest():
    body = [hc.box((.80, .42, .40), (0, .21, .20), mat="red_paint", bevel=.012, name="chest"),
            hc.box((.80, .006, .04), (0, -.003, .08), mat="dark_steel", bevel=.003, name="band"),
            hc.box((.20, .02, .08), (0, -.012, .20), mat="brushed_steel", bevel=.004, name="handle_plate")]
    root = finish_root("props/tool_chest", body)
    lid = [hc.box((.80, .42, .03), (0, .21, .415), mat="red_paint", bevel=.01, name="lid"),
           hc.box((.22, .03, .04), (0, .42, .40), mat="dark_steel", bevel=.004, name="hinge"),
           hc.box((.12, .03, .05), (0, .035, .40), mat="brushed_steel", bevel=.003, name="latch")]
    node("door", lid, (0, .42, .40), root)
    return root


# ---------------------------------------------------------------- trolley
def trolley():
    """Flat baggage trolley on rail wheels. Four wheels, each a node that turns on its axle."""
    deck = [hc.box((1.6, .9, .035), (0, 0, .33), mat="dark_steel", bevel=.005, name="deck")]
    for x in (-.7, -.35, 0, .35, .7):
        deck.append(hc.box((.03, .86, .02), (x, 0, .355), mat="dark_steel", bevel=.002, name="slat"))
    for y in (-.42, .42):
        deck.append(ch([(-.78, y, .34), (.78, y, .34)], .018, mat="brushed_steel", name="rail_side", smooth=0))
    for x in (-.78, .78):
        deck.append(ch([(x, -.42, .34), (x, .42, .34)], .018, mat="brushed_steel", name="rail_end", smooth=0))
        deck.append(ch([(x, -.42, .34), (x, -.42, .10)], .016, mat="dark_steel", name="leg", smooth=0))
        deck.append(ch([(x, .42, .34), (x, .42, .10)], .016, mat="dark_steel", name="leg", smooth=0))
    deck.append(ch([(-.78, -.42, .10), (.78, -.42, .10)], .014, mat="dark_steel", name="axle_rail", smooth=0))
    deck.append(ch([(-.78, .42, .10), (.78, .42, .10)], .014, mat="dark_steel", name="axle_rail", smooth=0))
    deck.append(hc.box((.10, .10, .06), (.80, 0, .36), mat="yellow_paint", bevel=.01, name="handle"))
    root = finish_root("props/trolley", deck)
    for i, (x, y) in enumerate([(-.62, -.36), (-.62, .36), (.62, -.36), (.62, .36)]):
        c = (x, y, .075)
        w = [hc.cyl(.075, .045, c, (90, 0, 0), "dark_steel", .006, 28, name="tyre"),
             hc.cyl(.03, .06, c, (90, 0, 0), "brushed_steel", .003, 16, name="hub")]
        node(f"wheel_{i}", w, c, root)
    sock("socket_load", (0, 0, .39), to=root)
    return root


# ---------------------------------------------------------------- stores: cabinet, locker (front at y = 0, body behind)
def _cross(at, s, rot_z=0, mat="red_paint", t=.004):
    """A stencilled cross facing -Y, turned rot_z about the vertical."""
    return [hc.box((s, t, s * .34), at, (0, 0, rot_z), mat, .001, 1, name="cross"),
            hc.box((s * .34, t + .0006, s), at, (0, 0, rot_z), mat, .001, 1, name="cross")]


def _louvres(x, y, z, w, n, mat, rot_z=0, step=.035):
    """A pressed louvre bank: a dark slot under each proud lip."""
    out = []
    a = math.radians(rot_z)
    fx, fy = math.sin(a), -math.cos(a)           # the outward normal
    for i in range(n):
        zz = z + i * step
        out.append(hc.box((w, .004, .014), (x + fx * .001, y + fy * .001, zz - .008), (0, 0, rot_z), "ink_black", .001, 1, name="slot"))
        out.append(hc.box((w + .016, .010, .012), (x + fx * .004, y + fy * .004, zz + .004), (0, 0, rot_z), mat, .004, 2, name="louvre"))
    return out


def _rivets(points, axis):
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix().to_4x4()
    out = []
    for p in points:
        o = hc.cyl(.008, .008, (0, 0, 0), mat="brushed_steel", bevel=0, sides=6, r2=.006, name="rivet")
        o.data.transform(Matrix.Translation(p) @ q)
        out.append(o)
    return hc.join("rivets", out)


def supply_cabinet():
    """Where supplies are taken. Cream enamel, a red band with SUPPLIES, a red cross, on every side that can be seen."""
    W, D, H = .87, .435, 1.60
    body = [hc.box((W, D, H - .17), (0, D / 2, .14 + (H - .17) / 2), mat="cream_enamel", bevel=.022, name="cabinet"),
            hc.box((W - .03, D - .03, .14), (0, D / 2, .07), mat="dark_steel", bevel=.008, name="plinth"),
            hc.box((.90, D + .008, .045), (0, D / 2 + .004, H - .0225), mat="dark_steel", bevel=.012, name="cornice")]
    for s in (-1, 1):
        x = s * (W / 2 + .004)
        side = 90 * s
        body.append(hc.box((.008, D - .04, .22), (x, D / 2, 1.27), mat="red_paint", bevel=.002, name="band"))
        body += _cross((x + s * .001, D / 2, .84), .22, side)
        body += _louvres(x, D / 2, .28, .24, 5, "cream_enamel", side)
        body += _louvres(x, D / 2, 1.43, .24, 2, "cream_enamel", side)
        body.append(hc.box((.010, D - .02, .12), (x, D / 2, .08), mat="brushed_steel", bevel=.002, name="kick"))
        body.append(_rivets([(s * (W / 2 + .006), y, z) for y in (.045, D - .045) for z in (.2, .55, .9, 1.11, 1.43)], (s, 0, 0)))
    # the back: a band with the name again, a pressed panel, vents and a conduit
    body += [hc.box((W - .04, .008, .22), (0, D + .003, 1.27), mat="red_paint", bevel=.002, name="band"),
             hc.text("SUPPLIES", .10, (0, D + .009, 1.27), (90, 0, 180), "cream_clean", "sign_bold.ttf"),
             hc.box((.70, .010, .84), (0, D + .003, .65), mat="cream_enamel", bevel=.005, name="panel")]
    body += _cross((0, D + .011, .83), .26, 180)
    body += _louvres(0, D + .006, .30, .46, 5, "cream_enamel", 180)
    body.append(ch([(.40, D + .006, .14), (.40, D + .006, 1.55)], .009, "dark_steel", name="conduit"))
    body.append(_rivets([(x, D + .008, z) for x in (-.32, 0, .32) for z in (.27, 1.04)], (0, 1, 0)))
    body.append(_rivets([(x, D + .009, z) for x in (-.39, .39) for z in (1.19, 1.35)], (0, 1, 0)))
    root = finish_root("props/supply_cabinet", body)
    # the door and all it carries
    door = [hc.box((.84, .022, 1.40), (0, -.011, .85), mat="cream_enamel", bevel=.009, name="door"),
            hc.box((.835, .006, .24), (0, -.024, 1.27), mat="red_paint", bevel=.002, name="band"),
            hc.text("SUPPLIES", .11, (0, -.028, 1.27), (90, 0, 0), "cream_clean", "sign_bold.ttf"),
            hc.box((.40, .004, .40), (-.03, -.023, .86), mat="cream_clean", bevel=.002, name="cross_field")]
    door += _cross((-.03, -.026, .86), .34)
    door += _louvres(-.03, -.022, .30, .44, 5, "cream_enamel")
    door += _louvres(-.03, -.022, 1.44, .44, 2, "cream_enamel")
    door += [hc.box((.82, .006, .12), (0, -.024, .215), mat="brushed_steel", bevel=.002, name="kick"),
             hc.box((.10, .006, .30), (.34, -.025, .86), mat="dark_steel", bevel=.002, name="escutcheon"),
             ch([(.34, -.025, .975), (.34, -.037, .975), (.34, -.037, .775), (.34, -.025, .775)], .009, "chrome", name="handle"),
             hc.cyl(.016, .012, (.34, -.031, .735), (90, 0, 0), "brass", .002, 16, name="lock"),
             hc.box((.004, .002, .014), (.34, -.0375, .735), mat="ink_black", bevel=0, name="keyway")]
    for z in (.33, .86, 1.39):
        door += [hc.cyl(.012, .11, (-.428, -.024, z), (0, 0, 0), "dark_steel", .002, 12, name="knuckle"),
                 hc.box((.055, .005, .09), (-.40, -.0245, z), mat="dark_steel", bevel=.0015, name="leaf")]
    door.append(_rivets([(x, -.022, z) for x in (-.39, .39) for z in (.17, .50, 1.08, 1.50)], (0, -1, 0)))
    node("door", door, (-.42, -.01, .80), root)
    return root


def locker():
    """A crew locker: tall, narrow, green, numbered, with a name card and a padlocked hasp. Nothing like the store cabinet."""
    body = [hc.box((.386, .385, 1.66), (0, .1925, .92), mat="mint_paint", bevel=.016, name="cabinet"),
            hc.box((.40, .39, .03), (0, .195, 1.755), mat="dark_steel", bevel=.008, name="cap"),
            hc.prism([(.0, 1.762), (.39, 1.762), (.39, 1.80), (.0, 1.774)], .386, rot=(0, 0, 90), mat="mint_paint", bevel=.004, name="sloped_top")]
    for x in (-.155, .155):
        for y in (.05, .34):
            body.append(hc.box((.045, .045, .10), (x, y, .05), mat="dark_steel", bevel=.006, name="leg"))
    for s in (-1, 1):
        x = s * .196
        body.append(hc.box((.006, .30, .065), (x, .19, 1.55), mat="yellow_paint", bevel=.0015, name="stripe"))
        body.append(hc.box((.008, .29, 1.02), (x, .19, .78), mat="mint_paint", bevel=.006, name="pressing"))
        body += _louvres(s * .191, .19, 1.34, .18, 4, "mint_paint", 90 * s) + _louvres(s * .191, .19, .34, .18, 4, "mint_paint", 90 * s)
        body.append(hc.cyl(.075, .002, (s * .2005, .19, 1.10), (0, 90, 0), "cream_clean", .001, 32, name="roundel"))
        body.append(hc.text("14", .072, (s * .2025, .19, 1.10), (90, 0, 90 * s), "ink_black", "sign_bold.ttf"))
        body.append(_rivets([(s * .197, y, z) for y in (.022, .363) for z in (.14, .52, .9, 1.28, 1.70)], (s, 0, 0)))
    body += [hc.box((.34, .006, .065), (0, .388, 1.55), mat="yellow_paint", bevel=.0015, name="stripe"),
             hc.box((.29, .008, 1.02), (0, .389, .78), mat="mint_paint", bevel=.006, name="pressing"),
             hc.cyl(.085, .004, (0, .395, 1.10), (90, 0, 0), "cream_clean", .001, 32, name="roundel"),
            hc.text("14", .085, (0, .399, 1.10), (90, 0, 180), "ink_black", "sign_bold.ttf")]
    body += _louvres(0, .386, 1.34, .22, 4, "mint_paint", 180) + _louvres(0, .392, .34, .20, 4, "mint_paint", 180)
    root = finish_root("props/locker", body)
    door = [hc.box((.352, .022, 1.60), (0, -.011, .92), mat="mint_paint", bevel=.008, name="door"),
            hc.box((.35, .005, .065), (0, -.024, 1.55), mat="yellow_paint", bevel=.0015, name="stripe"),
            hc.cyl(.092, .004, (-.005, -.023, 1.14), (90, 0, 0), "cream_clean", .001, 32, name="roundel"),
            hc.text("14", .095, (-.005, -.027, 1.14), (90, 0, 0), "ink_black", "sign_bold.ttf"),
            hc.box((.17, .005, .075), (-.005, -.0245, .975), mat="brass", bevel=.0015, name="plate"),
            hc.box((.145, .002, .052), (-.005, -.028, .975), mat="card_cream", bevel=0, name="card"),
            hc.text("CREW", .028, (-.005, -.0295, .975), (90, 0, 0), "ink_black", "mono.ttf")]
    door += _louvres(-.005, -.022, 1.32, .22, 5, "mint_paint") + _louvres(-.005, -.022, 1.62, .22, 1, "mint_paint")
    door += _louvres(-.005, -.022, .22, .22, 6, "mint_paint")
    door += [hc.box((.042, .008, .19), (.115, -.025, .80), mat="brushed_steel", bevel=.002, name="hasp_plate"),
             ch([(.115, -.023, .86), (.115, -.030, .85), (.115, -.030, .79), (.115, -.023, .78)], .006, "chrome", smooth=3, name="handle"),
             ch([(.102, -.029, .742), (.102, -.029, .766), (.128, -.029, .766), (.128, -.029, .742)], .0045, "chrome", smooth=4, name="shackle"),
             hc.box((.046, .016, .042), (.115, -.030, .722), mat="brass", bevel=.006, name="padlock")]
    for z in (.30, .92, 1.54):
        door.append(hc.cyl(.008, .10, (-.182, -.020, z), (0, 0, 0), "dark_steel", .0015, 10, name="knuckle"))
    door.append(_rivets([(x, -.022, z) for x in (-.155, .155) for z in (.16, .66, 1.20, 1.68)], (0, -1, 0)))
    node("door", door, (-.18, -.01, .90), root)
    return root


# ---------------------------------------------------------------- clamp, bell, O2
def _jaw(s, px, pz):
    """One cast jaw of the clamp: a heavy hooked bell crank with a toothed face. s: -1 left, 1 right."""
    at = lambda u, w: (px + s * u, pz + w)
    outline = [(-.045, .03), (-.01, .075), (.05, .135), (.125, .135), (.135, .085), (.085, .015), (.19, -.14), (.285, -.33), (.285, -.50), (.21, -.595), (.06, -.60), (.02, -.555), (.045, -.515),
               (.135, -.49), (.15, -.40), (.085, -.275), (-.045, -.075)]
    parts = [hc.prism([at(*p) for p in (outline if s > 0 else outline[::-1])], .13, (0, 0, 0), mat="yellow_paint", bevel=.016, name="jaw")]
    for y in (-.070, .070):          # raised cast ribs along the back of the jaw
        parts.append(ch([(px + s * u, y, pz + w) for u, w in ((.05, -.04), (.14, -.18), (.225, -.36), (.23, -.47), (.17, -.545), (.09, -.555))], .020, "yellow_paint", smooth=3, name="rib", sides=8))
    face = [(-.045, -.075), (.085, -.275), (.15, -.40), (.135, -.49), (.05, -.515)]
    for (u0, w0), (u1, w1), n in zip(face[1:], face[2:], (3, 2, 2)):
        d = Vector((u1 - u0, w1 - w0)); t = d.normalized(); inward = Vector((t.y, -t.x))
        if inward.x > 0 and inward.y > -.9: inward = -inward
        for k in range(n):
            c = Vector((u0, w0)) + d * ((k + .5) / n)
            tri = [c - t * d.length / n * .46, c + inward * .045, c + t * d.length / n * .46]
            pts = [at(p.x, p.y) for p in tri]
            parts.append(hc.prism(pts, .11, mat="gun_steel", bevel=.004, segments=1, name="tooth"))
    for y in (-.085, .085):
        parts.append(hc.cyl(.066, .045, (px, y, pz), (90, 0, 0), "yellow_paint", .008, 24, name="boss"))
    for y in (-.135, .135):
        parts.append(hc.cyl(.036, .022, (px, y, pz), (90, 0, 0), "brushed_steel", .006, 20, name="pin"))
        parts.append(hc.cyl(.012, .012, (px, y * 1.11, pz), (90, 0, 0), "brass", .002, 6, name="nut"))
    parts.append(hc.cyl(.030, .15, (px + s * .09, 0, pz + .11), (90, 0, 0), "brushed_steel", .004, 16, name="ram_pin"))
    return parts


def service_clamp():
    """Floor-mounted clamp that catches the Porter. Two jaws pivot about Y on the head; one socket for a pin."""
    post = [hc.box((.9, .9, .05), (0, 0, .025), mat="dark_steel", bevel=.012, name="base"),
            hc.cyl(.17, .06, (0, 0, .08), (0, 0, 0), "dark_steel", .012, 32, name="flange"),
            hc.cyl(.115, 1.18, (0, 0, .70), (0, 0, 0), "yellow_paint", .012, 32, name="column"),
            hc.box((.20, .21, .20), (0, 0, 1.28), mat="yellow_paint", bevel=.025, name="neck")]
    for a in range(4):
        r = math.radians(a * 90 + 45)
        g = hc.prism([(.09, .05), (.40, .05), (.10, .46)], .045, mat="yellow_paint", bevel=.008, name="gusset")
        g.data.transform(Matrix.Rotation(r, 4, "Z")); post.append(g)
    for y in (-.112, .112):          # the head: two cheek plates, the jaws between them
        post.append(hc.prism([(-.10, 1.20), (.10, 1.20), (.225, 1.42), (.20, 1.50), (-.20, 1.50), (-.225, 1.42)], .022, (0, y, 0), mat="dark_steel", bevel=.006, name="cheek"))
    for z in (.34, .44, .54):
        post.append(hc.cyl(.118, .045, (0, 0, z), (0, 0, 0), "ink_black", .002, 32, name="hazard"))
    post += [hc.box((.16, .09, .10), (0, -.155, 1.30), mat="dark_steel", bevel=.014, name="pin_block"),
             hc.cyl(.028, .012, (0, -.201, 1.30), (90, 0, 0), "brass", .002, 20, name="pin_bush"),
             hc.cyl(.014, .004, (0, -.208, 1.30), (90, 0, 0), "ink_black", .001, 16, name="pin_hole"),
             hc.box((.20, .08, .24), (0, .15, .95), mat="dark_enamel", bevel=.016, name="valve_block"),
             hc.cyl(.045, .025, (0, .20, 1.0), (90, 0, 0), "brushed_steel", .004, 24, name="gauge"),
             hc.cyl(.038, .004, (0, .214, 1.0), (90, 0, 0), "cream_clean", .001, 24, name="dial"),
             _wrap_at(hc.text("CLAMP", .046, (0, 0, 0), (90, 0, 0), "ink_black", "sign_bold.ttf"), .115, .82)]
    for x in (-.06, .06):
        post.append(ch([(x, .17, 1.07), (x * 1.6, .21, 1.30), (x * 2.2, .15, 1.53), (x * 2.4, .03, 1.555)], .016, "rubber_black", smooth=6, name="hose", sides=8))
    post.append(hc.bolts([Vector((x, y, .05)) for x in (-.35, .35) for y in (-.35, .35)], .032, .024, (0, 0, 1), "brushed_steel", name="anchor"))
    post.append(hc.bolts([Vector((x, -.123, z)) for x, z in ((-.07, 1.24), (.07, 1.24), (0, 1.46))], .016, .012, (0, -1, 0), "brushed_steel", name="stud"))
    post.append(hc.bolts([Vector((x, .123, z)) for x, z in ((-.07, 1.24), (.07, 1.24), (0, 1.46))], .016, .012, (0, 1, 0), "brushed_steel", name="stud"))
    root = finish_root("props/service_clamp", post)
    for side, name in ((-1, "jaw_l"), (1, "jaw_r")):
        parts = _jaw(side, side * .14, 1.44)
        if side < 0:     # the ram lies across the two tails and travels with the left jaw: barrel here, rod to the right
            parts += [hc.cyl(.050, .25, (-.105, 0, 1.545), (0, 90, 0), "dark_enamel", .008, 24, name="barrel"),
                      hc.cyl(.058, .03, (.02, 0, 1.545), (0, 90, 0), "brushed_steel", .005, 24, name="gland"),
                      hc.cyl(.058, .03, (-.225, 0, 1.545), (0, 90, 0), "brushed_steel", .005, 24, name="cap")]
        else:
            parts.append(hc.cyl(.026, .22, (.13, 0, 1.545), (0, 90, 0), "chrome", .003, 20, name="rod"))
        node(name, parts, (side * .14, 0, 1.44), root)
    sock("socket_pin", (0, -.15, 1.30), (0, 0, 0), to=root)
    return root


def _wrap(o, r_of_z, turn=0.0, lift=.0009):
    """Bend upright lettering (in XZ, facing -Y) round a turned surface of radius r_of_z."""
    for v in o.data.vertices:
        x, y, z = v.co
        r = r_of_z(z) + lift - y
        a = x / r_of_z(z) + turn
        v.co = (r * math.sin(a), -r * math.cos(a), z)
    return o


def _wrap_at(o, r, z):
    _wrap(o, lambda _: r, 0.0, .001)
    o.data.transform(Matrix.Translation((0, 0, z)))
    return o


def _plait(path, r, mat="rope"):
    """Three strands laid round a path."""
    pts = hc.smooth_path(path, 40)
    out, run = [], [0.0]
    for a, b in zip(pts, pts[1:]): run.append(run[-1] + (b - a).length)
    for k in range(3):
        strand = []
        for i, p in enumerate(pts[::2]):
            a = run[i * 2] / .045 * math.tau + k * math.tau / 3
            strand.append(p + Vector((math.cos(a) * r * .75, math.sin(a) * r * .75, 0)))
        out.append(hc.tube(strand, r * .68, mat, 5, name="strand"))
    return out


def bell():
    """The departure bell: a ship's bell on a yoke, its clapper worked by a plaited lanyard. MERIDIAN round the waist."""
    px, z0 = -.12, 1.50
    post = [hc.lathe([(0, 0), (.060, 0), (.060, .018), (.045, .03), (.034, .055), (.030, .09), (.022, .12), (.022, .98), (.027, .99), (.027, 1.005), (.022, 1.015),
                      (.022, 1.20), (.027, 1.21), (.027, 1.225), (.022, 1.235), (.022, 1.70), (.028, 1.715), (.028, 1.76), (.018, 1.772), (0, 1.776)], (0, 0, 0), mat="brass", sides=24, name="post"),
            ch([(0, 0, 1.752), (px - .045, 0, 1.752)], .011, mat="brass", name="arm"),
            hc.sphere(.015, (px - .05, 0, 1.752), mat="brass", rings=8, name="knob"),
            ch([(-.018, 0, 1.60), (-.032, 0, 1.68), (-.060, 0, 1.742)], .007, mat="brass", smooth=6, name="scroll", sides=8)]
    for y in (-.036, .036):          # the bracket the headstock turns in
        post.append(hc.prism([(px - .020, 1.752), (px - .014, 1.708), (px, 1.700), (px + .014, 1.708), (px + .020, 1.752)], .008, (0, y, 0), mat="brass", bevel=.002, name="cheek"))
    root = finish_root("props/bell", post)

    outer = [(0, .172), (.022, .170), (.040, .163), (.050, .150), (.054, .143), (.059, .140), (.059, .133), (.054, .130), (.055, .115), (.058, .085), (.064, .060), (.072, .040),
             (.079, .030), (.083, .030), (.083, .024), (.086, .020), (.095, .012), (.097, .005), (.094, 0)]
    inner = [(.084, .001), (.078, .014), (.064, .040), (.052, .075), (.047, .12), (.040, .145), (.022, .155), (0, .157)]
    r_at = lambda z: next((r1 + (r0 - r1) * (z - h1) / max(h0 - h1, 1e-6) for (r0, h0), (r1, h1) in zip(outer[7:], outer[8:]) if h1 <= z <= h0), .06)
    bell_parts = [hc.lathe(outer + inner, (px, 0, z0), (0, 0, 0), "brass", 48, name="bell", smooth=40)]
    for turn in (0.0, math.pi):
        t = hc.text("MERIDIAN", .0185, (0, 0, 0), (90, 0, 0), "ink_black", "sign_bold.ttf", depth=.0006)
        t.data.transform(Matrix.Translation((0, 0, .085)))
        _wrap(t, r_at, turn, .0015)
        t.data.transform(Matrix.Translation((px, 0, z0)))
        bell_parts.append(t)
    bell_parts += [ch([(px - .024, 0, z0 + .165), (px - .022, 0, z0 + .197), (px, 0, z0 + .210), (px + .022, 0, z0 + .197), (px + .024, 0, z0 + .165)], .0085, mat="brass", smooth=5, name="crown", sides=10),
                   hc.cyl(.011, .050, (px, 0, z0 + .19), (0, 0, 0), "brass", .002, 12, name="cannon"),
                   hc.cyl(.0105, .092, (px, 0, 1.72), (90, 0, 0), "brushed_steel", .002, 12, name="axle"),
                   ch([(px, 0, z0 + .15), (px, 0, z0 - .006)], .006, mat="dark_steel", name="clapper_stem", sides=8),
                   hc.lathe([(0, -.040), (.012, -.036), (.022, -.022), (.023, -.010), (.014, .004), (.006, .012), (0, .014)], (px, 0, z0 - .004), mat="dark_steel", sides=20, name="clapper"),
                   ch([(px - .009, 0, z0 - .040), (px - .011, 0, z0 - .056), (px, 0, z0 - .064), (px + .011, 0, z0 - .056), (px + .009, 0, z0 - .040)], .0035, mat="brass", smooth=4, name="eye", sides=8)]
    node("bell", bell_parts, (px, 0, 1.72), root)
    path = [(px, 0, z0 - .062), (px, -.008, 1.30), (px + .006, -.035, 1.08), (px + .002, -.04, .99)]
    rope = _plait(path, .0095)
    rope += [hc.lathe([(0, .026), (.012, .022), (.016, .012), (.012, .0), (.018, -.010), (.019, -.022), (.012, -.034), (.008, -.040)], (px + .002, -.04, .985), mat="rope", sides=14, name="rope"),
             hc.cyl(.011, .016, (px, 0, z0 - .078), (0, 0, 0), "rope", .003, 12, name="whip")]
    for i in range(12):
        a = i * math.tau / 12
        rope.append(ch([(px + .002 + .006 * math.cos(a), -.04 + .006 * math.sin(a), .948), (px + .002 + .019 * math.cos(a), -.04 + .019 * math.sin(a), .862 + .008 * (i % 3))], .0032, mat="rope", name="tassel", sides=5))
    node("rope", rope, (px + .08, 0, 1.56), root)
    _hand_wear(root, px, z0)
    return root


def _hand_wear(root, px, z0):
    """Bright patches where hands have been: the front of the lip and waist, the post at hand height."""
    meshes = hc.family(root)
    for o in meshes:
        hc.finish(o, others=[q for q in meshes if q is not o], ao_dist=.2)
        col = o.data.color_attributes["masks"]
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            w = 0.0
            if o.name.startswith("bell") and p.z < z0 + .035:
                d = math.atan2(p.x - px, -p.y)
                w = max(0, 1 - abs(d - .5) / 1.3)
            elif o is root and 1.0 < p.z < 1.22:
                w = .9
            if w > 0:
                c = list(col.data[v.index].color)
                c[1] = max(c[1], w); c[2] *= 1 - w
                col.data[v.index].color = c


def o2_station():
    """O2 refill post: a real cylinder with domed ends and a valve, a gauge with a needle, a hose and a mask in its cradle."""
    cx = .046
    parts = [hc.lathe([(0, 0), (.14, 0), (.14, .016), (.125, .030), (.03, .034), (0, .034)], mat="dark_steel", sides=32, name="base"),
             hc.box((.045, .03, 1.06), (0, .112, .55), mat="brushed_steel", bevel=.006, name="post"),
             hc.box((.03, .15, .022), (0, .045, 1.055), mat="brushed_steel", bevel=.004, name="gauge_arm"),
             hc.cyl(.070, .024, (0, -.030, 1.10), (90, 0, 0), "brass", .006, 36, name="bezel"),
             hc.cyl(.060, .004, (0, -.0415, 1.10), (90, 0, 0), "cream_clean", .001, 36, name="face"),
             hc.cyl(.008, .012, (0, -.047, 1.10), (90, 0, 0), "brass", .001, 12, name="hub")]
    for i in range(9):
        a = math.radians(-135 + i * 33.75)
        parts.append(hc.box((.004, .002, .012), (math.sin(a) * .049, -.044, 1.10 + math.cos(a) * .049), (0, math.degrees(a), 0), "ink_black", 0, 1, name="tick"))
    tank = [(0, .050), (.030, .052), (.058, .062), (.074, .080), (.080, .105), (.080, .70), (.077, .735), (.066, .768), (.048, .792), (.028, .806), (.022, .812), (.022, .84), (0, .842)]
    parts.append(hc.lathe(tank, (cx, 0, 0), mat="blue_paint", sides=40, name="tank", smooth=50))
    shoulder = [(.0815, .665), (.0815, .702), (.0785, .736), (.0675, .769), (.0495, .793), (.030, .807)]
    parts.append(hc.lathe(shoulder, (cx, 0, 0), mat="cream_clean", sides=40, name="shoulder", smooth=50))
    parts.append(hc.lathe([(.079, .03), (.088, .034), (.088, .115), (.0815, .12)], (cx, 0, 0), mat="dark_steel", sides=32, name="boot"))
    for z in (.27, .60):
        parts.append(hc.lathe([(.081, -.017), (.0865, -.012), (.0865, .012), (.081, .017)], (cx, 0, z), mat="brushed_steel", sides=36, name="strap"))
        parts.append(hc.box((.06, .06, .028), (.012, .082, z), mat="brushed_steel", bevel=.004, name="standoff"))
    for turn in (0.0, math.pi / 2, math.pi):
        for ch_, size, dx, dz in (("O", .075, -.016, .46), ("2", .048, .038, .438)):
            t = hc.text(ch_, size, (0, 0, 0), (90, 0, 0), "cream_clean", "sign_bold.ttf", depth=.0006)
            t.data.transform(Matrix.Translation((dx, 0, dz)))
            _wrap(t, lambda z: .080, turn)
            t.data.transform(Matrix.Translation((cx, 0, 0)))
            parts.append(t)
    parts.append(hc.lathe([(.0806, .33), (.0806, .352)], (cx, 0, 0), mat="cream_clean", sides=40, name="ring"))
    parts += [hc.box((.046, .040, .050), (cx, 0, .866), mat="brass", bevel=.008, name="valve"),
              hc.cyl(.008, .05, (cx, 0, .91), (0, 0, 0), "brass", .001, 10, name="spindle"),
              hc.tube([(cx + .042 * math.cos(i * math.tau / 20), .042 * math.sin(i * math.tau / 20), .936) for i in range(20)], .0075, "red_paint", 8, closed=True, name="handwheel"),
              hc.box((.078, .010, .006), (cx, 0, .936), mat="red_paint", bevel=.001, name="spoke"),
              hc.box((.010, .078, .006), (cx, 0, .936), mat="red_paint", bevel=.001, name="spoke"),
              hc.cyl(.012, .04, (cx - .040, 0, .866), (0, 90, 0), "brass", .002, 6, name="union"),
              ch([(cx, 0, .895), (cx - .005, .04, .99), (.008, .03, 1.045), (.0, -.01, 1.07)], .006, mat="copper", smooth=6, name="gauge_pipe", sides=8)]
    hose = [(cx - .055, 0, .866), (-.10, -.012, .85), (-.12, -.045, .70), (-.105, -.070, .50), (-.072, -.098, .46), (-.078, -.098, .56), (-.084, -.085, .645)]
    parts.append(hc.hose(hose, .013, "rubber_black"))
    # the cradle on a bracket from the strap, and the mask sitting in it, mouth toward the wall
    parts += [ch([(cx - .082, 0, .60), (-.085, -.045, .625), (-.084, -.072, .665)], .006, mat="brushed_steel", name="bracket", sides=8),
              hc.tube([(-.084 + .047 * math.cos(i * math.tau / 20), -.078 + .047 * math.sin(i * math.tau / 20), .70) for i in range(20)], .0055, "brushed_steel", 8, closed=True, name="cradle"),
              hc.lathe([(0, -.062), (.014, -.06), (.018, -.045), (.030, -.025), (.042, .002), (.048, .022), (.053, .030), (.049, .040), (.043, .030), (0, .016)], (-.084, -.078, .708), (10, 0, 0), "yellow_paint", 24, name="mask"),
              hc.tube([(-.084 + .050 * math.cos(i * math.tau / 20), -.083 + .050 * math.sin(i * math.tau / 20), .743) for i in range(20)], .0065, "rubber_black", 8, closed=True, name="seal"),
              hc.cyl(.017, .022, (-.084, -.083, .652), (0, 0, 0), "brushed_steel", .003, 16, name="mask_valve")]
    root = finish_root("props/o2_station", parts)
    node("needle", [hc.box((.005, .003, .052), (0, -.0455, 1.121), (0, 0, 0), mat="red_paint", bevel=0, name="needle")], (0, -.046, 1.10), root)
    return root


def lever_box():
    """Cast lever box on the carousel rim (reference 03). The brass lever pivots about X inside a guard."""
    body = [hc.box((.27, .27, .030), (0, 0, .015), mat="dark_steel", bevel=.008, name="flange"),
            hc.box((.238, .232, .325), (0, 0, .19), mat="yellow_paint", bevel=.030, segments=3, name="body", taper=(.95, .95)),
            hc.box((.262, .262, .030), (0, 0, .368), mat="dark_steel", bevel=.010, name="top")]
    for s in (-1, 1):
        for y in (-.065, .065):
            body.append(hc.box((.016, .022, .29), (s * .116, y, .185), mat="yellow_paint", bevel=.006, name="rib"))
        body.append(_rivets([(s * .115, s2 * .115, .03) for s2 in (-1, 1)], (0, 0, 1)))
        # the guard: a hoop on each side of the lever's swing
        body.append(ch([(s * .098, -.10, .38), (s * .098, -.098, .45), (s * .098, -.055, .49), (s * .098, .055, .49), (s * .098, .098, .45), (s * .098, .10, .38)], .012, mat="dark_steel", smooth=5, name="guard"))
        body.append(hc.box((.014, .055, .052), (s * .036, 0, .405), mat="brass", bevel=.004, name="cheek"))
    body += [hc.box((.035, .13, .006), (0, 0, .384), mat="ink_black", bevel=.001, name="slot"),
             hc.box((.162, .008, .070), (0, -.116, .315), mat="brass", bevel=.002, name="plate"),
             hc.box((.146, .002, .054), (0, -.1205, .315), mat="cream_clean", bevel=0, name="legend"),
             hc.text("HAND CONTROL", .0125, (0, -.1222, .325), (90, 0, 0), "ink_black", "sign_bold.ttf"),
             hc.text("MERIDIAN", .010, (0, -.1222, .303), (90, 0, 0), "ink_black", "mono.ttf"),
             hc.cyl(.036, .016, (0, -.118, .24), (90, 0, 0), "dark_steel", .003, 24, name="socket_boss"),
             hc.cyl(.014, .003, (0, -.127, .24), (90, 0, 0), "ink_black", .0005, 16, name="socket_hole"),
             hc.tube([(.027 * math.cos(i * math.tau / 24), -.127, .24 + .027 * math.sin(i * math.tau / 24)) for i in range(24)], .0055, "brass", 8, closed=True, name="socket_ring"),
             hc.box((.17, .008, .10), (0, -.113, .12), mat="dark_enamel", bevel=.003, name="hatch"),
             hc.box((.17, .008, .14), (0, .114, .20), mat="dark_enamel", bevel=.003, name="hatch"),
             hc.cyl(.022, .022, (0, .123, .075), (90, 0, 0), "dark_steel", .004, 12, name="gland")]
    body.append(_rivets([(x, -.118, z) for x in (-.070, .070) for z in (.090, .150, .300, .330)], (0, -1, 0)))
    body.append(_rivets([(x, .118, z) for x in (-.070, .070) for z in (.145, .255)], (0, 1, 0)))
    body += _louvres(0, -.117, .097, .12, 2, "yellow_paint")
    for s in (-1, 1):          # the bearing cover of the lever's cross shaft
        body.append(hc.cyl(.052, .014, (s * .116, 0, .24), (0, 90, 0), "dark_steel", .004, 24, name="bearing"))
        body.append(hc.cyl(.018, .012, (s * .127, 0, .24), (0, 90, 0), "brass", .003, 12, name="hub"))
        body.append(_rivets([(s * .124, .035 * math.cos(a), .24 + .035 * math.sin(a)) for a in (.8, 2.35, 3.9, 5.5)], (s, 0, 0)))
    body += [hc.box((.10, .006, .040), (0, .119, .225), mat="cream_clean", bevel=.0015, name="maker"),
             hc.text("No. 7", .016, (0, .1228, .225), (90, 0, 180), "ink_black", "mono.ttf")]
    root = finish_root("props/lever_box", body)
    lever = [hc.cyl(.010, .056, (0, 0, .41), (0, 90, 0), "brushed_steel", .002, 12, name="pin"),
             hc.cyl(.0125, .17, (0, 0, .49), (0, 0, 0), "brass", .002, 14, name="shaft"),
             hc.lathe([(0, .0), (.019, .0), (.020, .012), (.0165, .022), (.0185, .045), (.0165, .068), (.020, .080), (.019, .092), (0, .092)], (0, 0, .545), mat="leather_black", sides=18, name="grip"),
             hc.cyl(.022, .012, (0, 0, .541), (0, 0, 0), "brass", .003, 18, name="ferrule"),
             hc.sphere(.038, (0, 0, .668), mat="glass_amber", rings=14, name="ball"),
             hc.cyl(.024, .012, (0, 0, .636), (0, 0, 0), "brass", .003, 18, name="seat")]
    node("lever", lever, (0, 0, .41), root)
    sock("socket_pin", (0, -.126, .24), (0, 0, 0), to=root)
    return root


def sign_gate12():
    """Hanging departures board of reference 03 without its text. Origin at the bottom centre of the board; it hangs from two chains.
    socket_text: centre of the flap display, where the game draws the live lettering."""
    parts = [hc.box((2.4, .12, .6), (0, 0, .3), mat="dark_enamel", bevel=.02, segments=3, name="housing"),
             hc.box((2.22, .01, .50), (0, -.064, .30), mat="dark_steel", bevel=.004, name="bezel"),
             hc.box((2.14, .008, .44), (0, -.068, .30), mat="screen_dark", bevel=.002, name="screen")]
    for z in (.16, .30, .44):
        parts.append(hc.box((2.12, .004, .004), (0, -.073, z), mat="dark_steel", bevel=0, name="flap_row"))
    for i in range(-11, 12):
        parts.append(hc.box((.003, .004, .42), (i * .09, -.073, .30), mat="dark_steel", bevel=0, name="flap_split"))
    # pictogram: a walking figure in amber, left of the flaps: head, torso leaning forward, arms swinging, legs in stride
    px, pz = -.96, .30
    amb = "lamp_amber"
    parts += [hc.sphere(.030, (px + .02, -.074, pz + .23), mat=amb, rings=8, name="pictogram"),
              hc.box((.034, .004, .11), (px + .01, -.074, pz + .13), (0, 0, -12), mat=amb, bevel=.002, name="pictogram"),
              hc.box((.028, .004, .075), (px - .03, -.074, pz + .19), (0, 0, 35), mat=amb, bevel=.002, name="pictogram"),
              hc.box((.028, .004, .075), (px + .05, -.074, pz + .12), (0, 0, -40), mat=amb, bevel=.002, name="pictogram"),
              hc.box((.03, .004, .12), (px - .02, -.074, pz - .01), (0, 0, 12), mat=amb, bevel=.002, name="pictogram"),
              hc.box((.03, .004, .12), (px + .04, -.074, pz - .01), (0, 0, -18), mat=amb, bevel=.002, name="pictogram")]
    # camera on the top right corner
    parts += [hc.box((.12, .05, .05), (1.05, -.02, .63), mat="dark_enamel", bevel=.008, name="camera_mount"),
              hc.sphere(.03, (1.05, -.07, .63), (1, .9, 1), mat="dark_steel", rings=10, name="camera_dome"),
              hc.sphere(.008, (1.05, -.1, .63), mat="lens_red", rings=6, name="camera_lens")]
    for x in (-1.0, 1.0):
        parts.append(ch([(x, 0, .6), (x, 0, 1.8), (x, 0, 3.1)], .006, mat="dark_steel", smooth=0, name="chain"))
    root = finish_root("props/sign_gate12", parts)
    sock("socket_text", (.15, -.08, .30), to=root)
    return root


def six(z):
    """Front, side and back at 3 m (top row) and at 10 m."""
    return [((d[0] * r, d[1] * r, z + .12 * r), (0, 0, z), 52) for r in (3, 10) for d in ((-.25, -1), (1, -.1), (.35, 1))]


def near(at, r, fov=40):
    return [((at[0] + d[0] * r, at[1] + d[1] * r, at[2] + .25 * r), at, fov) for d in ((-.45, -1), (1, -.35), (.5, .9))]


def sign_plate(name, w, h, drop):
    """An enamel plate, face on y=0, held up by two bars: from below when drop is negative, from above when positive."""
    p = [hc.box((w, .024, h), (0, .012, 0), mat="dark_enamel", bevel=.008), hc.box((w - .05, .006, h - .05), (0, .001, 0), mat="sign_dark", bevel=.002)]
    for sx in (-1, 1):
        x = sx * (w / 2 - .12)
        lo, hi = (drop, h / 2 - .03) if drop < 0 else (-h / 2 + .03, drop)
        p.append(hc.box((.05, .03, hi - lo), (x, .04, (lo + hi) / 2), mat="dark_steel", bevel=.006))
        p.append(hc.box((.11, .07, .05), (x, .05, drop), mat="gun_steel", bevel=.01))
        for z in (-h / 2 + .04, h / 2 - .04): p.append(hc.cyl(.011, .012, (x, -.003, z), (90, 0, 0), "brushed_steel", sides=10))
    return finish_root(name, p)


BUILDERS = {
    "props/sign_plate_rail": lambda: (sign_plate("props/sign_plate_rail", 1.2, .34, -.72), {"camera": [((-.8, -2.0, .4), (0, 0, -.2), 42)]}),
    "props/sign_plate_hung": lambda: (sign_plate("props/sign_plate_hung", 2.6, .5, 3.28), {"camera": [((-1.2, -3.4, .1), (0, 0, .2), 42)]}),
    "props/bench4": lambda: (bench4(), {"camera": [
        ((-1.8, -2.2, .9), (0, 0, .5), 46), ((.2, -1.6, .72), (0, 0, .48), 40), ((0, -.5, 1.0), (0, 0, .6), 46)]}),
    "props/globe_lamp": lambda: (globe_lamp(), {"camera": [((-.9, -2.2, 1.1), (0, 0, .75), 42)]}),
    "props/wall_lamp": lambda: (wall_lamp(), {"camera": [((-.6, -.8, .45), (0, -.05, .22), 40)]}),
    "props/ceiling_strip": lambda: (ceiling_strip(), {"camera": [((-.9, -1.6, -.5), (0, 0, 0), 40)]}),
    "props/bulkhead_lamp": lambda: (bulkhead_lamp(), {"camera": [((-.5, -.6, .3), (0, -.05, 0), 40)]}),
    "props/desk_lamp": lambda: (desk_lamp(), {"camera": [((-.9, -1.1, .9), (0, 0, .35), 40)]}),
    "props/dynamo_lamp": lambda: (dynamo_lamp(), {"camera": [((-.6, -.9, .4), (0, -.05, .05), 40)]}),
    "props/lever_box": lambda: (lever_box(), {"camera": six(0.35) + near((0, 0, .3), 1.0), "columns": 3}),
    "props/wall_switch": lambda: (wall_switch(), {"camera": [((-.5, -.6, .3), (0, -.05, .03), 36), ((-.15, -.25, .18), (0, -.05, .1), 40)]}),
    "props/railing_2m": lambda: (railing_2m(), {"camera": [((-.6, -2.6, 1.0), (0, 0, .5), 42), ((-.9, -1.2, .8), (-.4, 0, .6), 40)]}),
    "props/railing_1m": lambda: (railing_1m(), {"camera": [((-.2, -1.9, .9), (0, 0, .5), 44)]}),
    "props/railing_end": lambda: (railing_end(), {"camera": [((-.6, -1.6, .9), (0, .1, .55), 44)]}),
    "props/door_service": lambda: (door_service(), {"camera": [((-.5, -3.2, 1.2), (0, 0, 1.1), 44), ((.2, -1.1, 1.0), (0, 0, 1.0), 40)]}),
    "props/crew_gate": lambda: (crew_gate(), {"camera": [((-1.4, -2.8, 1.5), (0, 0, .6), 42)]}),
    "props/door_slide": lambda: (door_slide(), {"camera": [((-2.2, -4.2, 1.5), (0, 0, 1.2), 46)]}),
    "props/door_pressure": lambda: (door_pressure(), {"camera": [((-1.8, -3.6, 1.4), (0, 0, 1.15), 46), ((.6, -1.4, 1.0), (.5, 0, 1.0), 40)]}),
    "props/hatch_floor": lambda: (hatch_floor(), {"camera": [((-.6, -1.2, .9), (0, 0, 0), 40)]}),
    "props/vent_cover": lambda: (vent_cover(), {"camera": [((-.5, -.9, .3), (0, -.02, 0), 40)]}),
    "props/junction_box": lambda: (junction_box(), {"camera": [((-.5, -1.0, .5), (0, 0, .2), 40)]}),
    "props/fuse_panel": lambda: (fuse_panel(), {"camera": [((-.6, -1.2, .8), (0, 0, .3), 42)]}),
    "props/speaker_horn": lambda: (speaker_horn(), {"camera": [((-.5, -.8, .3), (0, -.05, 0), 40)]}),
    "props/pa_speaker": lambda: (pa_speaker(), {"camera": [((-.6, -.9, .4), (0, 0, 0), 40)]}),
    "props/camera_eye": lambda: (camera_eye(), {"camera": [((-.5, -.8, .3), (0, -.05, 0), 40)]}),
    "props/supply_cabinet": lambda: (supply_cabinet(), {"camera": six(0.8) + near((0, 0, .95), 1.7), "columns": 3}),
    "props/locker": lambda: (locker(), {"camera": six(0.9) + near((0, 0, 1.05), 1.3), "columns": 3}),
    "props/trash_bin": lambda: (trash_bin(), {"camera": [((-.8, -1.4, .8), (0, 0, .35), 42)]}),
    "props/stool": lambda: (stool(), {"camera": [((-1.0, -1.6, .8), (0, 0, .4), 42)]}),
    "props/tool_chest": lambda: (tool_chest(), {"camera": [((-1.4, -2.0, 1.0), (0, .2, .25), 44)]}),
    "props/trolley": lambda: (trolley(), {"camera": [((-2.0, -2.6, 1.3), (0, 0, .3), 44)]}),
    "props/service_clamp": lambda: (service_clamp(), {"camera": six(0.8) + near((0, 0, 1.3), 1.6), "columns": 3}),
    "props/bell": lambda: (bell(), {"camera": six(1.0) + near((-.11, 0, 1.6), .65), "columns": 3}),
    "props/sign_gate12": lambda: (sign_gate12(), {"camera": [((-.6, -4.0, .8), (0, 0, .35), 42), ((-1.3, -1.6, .5), (-.8, -.05, .3), 40)]}),
    "props/o2_station": lambda: (o2_station(), {"camera": six(0.6) + near((0, 0, .85), 1.0), "columns": 3}),
}

if __name__ == "__main__":
    hc.main(BUILDERS)
