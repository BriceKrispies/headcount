"""Luggage: the yellow case of reference 03 (suitcase_eli) and the mid-century variety, traces of people.

python tools/blend.py assets_src/blender/luggage.py [names...] [--preview] [--no-export]
Authoring space: metres, Z up, front faces -Y. Origin on the floor under the case.
"""
import math, os, random, sys
import bmesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hc
from mathutils import Matrix, Vector

# ---- suitcase_eli: closed size 0.62 long (X), 0.24 deep (Y), 0.30 tall with the handle (Z) ----
L, D, HB = 0.62, 0.24, 0.22        # body length, depth, body height (base to lid rim)
HD = D / 2
SEAM = HB / 2                      # clamshell split, lying on its base
HANDLE_BASE = HB + 0.014           # top of the steel brackets
TAG_PIVOT = (0.10, 0.0, 0.272)     # where the tag string is tied to the handle


def _rivet(x, y, z, r=.0028, h=.0035, mat="brushed_steel"):
    return hc.cyl(r, h, (x, y, z), (0, 0, 0), mat, r * .3, 10, name="rivet")


def suitcase_shell():
    p = []
    p.append(hc.box((L, D, HB), (0, 0, HB / 2), mat="yellow_paint", bevel=.016, segments=3, name="shell"))
    # dark seam bead round the clamshell split, slightly proud of both shells
    for y in (-HD, HD):
        p.append(hc.box((L - .10, .005, .006), (0, y + .0015 * math.copysign(1, y), SEAM), mat="dark_steel", bevel=.0015, name="seam"))
    for x in (-L / 2, L / 2):
        p.append(hc.box((.005, D - .10, .006), (x + .0015 * math.copysign(1, x), 0, SEAM), mat="dark_steel", bevel=.0015, name="seam"))
    # moulded ribs: two long ribs per face and two upright ribs near each end
    for y in (-HD, HD):
        for z in (.035, HB - .035):
            p.append(hc.box((L - .12, .006, .010), (0, y - .002 * math.copysign(1, y), z), mat="yellow_paint", bevel=.002, name="rib"))
        for x in (-L / 2 + .04, L / 2 - .04):
            p.append(hc.box((.010, .006, HB - .08), (x, y - .002 * math.copysign(1, y), HB / 2), mat="yellow_paint", bevel=.002, name="rib"))
    # chrome corner caps: a plate over each corner of the lid and base, one on each adjacent face, a rivet on each
    C = .056
    for sx in (-1, 1):
        for sy in (-1, 1):
            for z, k in ((HB, 1), (0.0, -1)):
                cx, cy = sx * (L / 2 - C / 2), sy * (HD - C / 2)
                p.append(hc.box((C, C, .005), (cx, cy, z + .0025 * k), mat="chrome", bevel=.0015, name="cap"))
                p.append(hc.box((C, .005, C / 2), (cx, sy * (HD + .0005), z - k * C / 4), mat="chrome", bevel=.0015, name="cap"))
                p.append(hc.box((.005, C, C / 2), (sx * (L / 2 + .0005), cy, z - k * C / 4), mat="chrome", bevel=.0015, name="cap"))
                p.append(_rivet(cx, cy, z + .0055 * k, .0028, .0035))
    # two chrome latches on the front, over the seam
    for x in (-.16, .16):
        p.append(hc.box((.078, .006, .040), (x, -HD - .002, SEAM), mat="chrome", bevel=.0025, name="latch_plate"))
        p.append(hc.box((.050, .010, .014), (x, -HD - .006, SEAM + .002), mat="chrome", bevel=.003, name="latch_bar"))
        for dx in (-.031, .031):
            for dz in (-.013, .013):
                p.append(_rivet(x + dx, -HD - .0055, SEAM + dz, .0022, .002, "brushed_steel"))
    # piano hinge along the back seam: a flange plate and knuckles
    p.append(hc.box((L - .12, .004, .022), (0, HD + .002, SEAM), mat="brushed_steel", bevel=.0015, name="hinge_plate"))
    n = 12
    for i in range(n):
        x = -L / 2 + .06 + i * (L - .12) / n
        p.append(hc.cyl(.0055, (L - .12) / n - .002, (x, HD + .004, SEAM), (0, 90, 0), "chrome", .0008, 10, name="knuckle"))
    # steel brackets on the lid for the handle
    for sx in (-1, 1):
        bx = sx * .12
        p.append(hc.box((.050, .052, .016), (bx, 0, HB + .008), mat="brushed_steel", bevel=.0035, name="bracket"))
        for dx in (-.015, .015):
            for dy in (-.018, .018):
                p.append(_rivet(bx + dx, dy, HB + .0165, .0024, .0025, "brushed_steel"))
    return p


def handle():
    """Leather grip on an ellipse: feet in the brackets, crown at z 0.296."""
    base, a, b = HANDLE_BASE + .004, .125, .058
    pts = []
    for i in range(13):
        t = math.pi * i / 12
        pts.append((-a * math.cos(t), 0, base + b * math.sin(t)))
    ring = [(.0075 * math.cos(2 * math.pi * k / 10), .0135 * math.sin(2 * math.pi * k / 10)) for k in range(10)]
    return hc.sweep(pts, ring, "leather_brown", up=(0, 1, 0), smooth=0, name="handle")


def sticker():
    """Cream rocket on the front face, proud by 2 mm, tilted within the face."""
    y = -HD - .0005                    # depth .003 centred here: 2 mm proud, 1 mm bedded
    nose = [(0, .074), (.007, .062), (.013, .036), (.014, .0), (.011, -.024), (0, -.030), (-.011, -.024), (-.014, .0), (-.013, .036), (-.007, .062)]
    parts = [hc.prism(nose, .003, (0, y, 0), mat="card_cream", bevel=.0006, name="rocket")]
    parts.append(hc.prism([(.013, -.004), (.040, -.040), (.013, -.030)], .003, (0, y, 0), mat="card_cream", bevel=.0006, name="fin"))
    parts.append(hc.prism([(-.013, -.004), (-.040, -.040), (-.013, -.030)], .003, (0, y, 0), mat="card_cream", bevel=.0006, name="fin"))
    parts.append(hc.prism([(-.007, -.030), (0, -.058), (.007, -.030)], .003, (0, y, 0), mat="card_cream", bevel=.0006, name="flame"))
    parts.append(hc.cyl(.0058, .003, (0, y - .0002, .026), (90, 0, 0), "ink_black", .0008, 20, name="porthole"))
    root = hc.join("rocket_sticker", parts, origin=(0, 0, 0))
    root.data.transform(Matrix.Rotation(math.radians(34), 4, "Y"))
    hc.move(root, loc=(-.085, 0, .145))
    return root


def tag():
    """Luggage tag on a string. Node `tag`, pivot at the handle tie."""
    tx, tz = TAG_PIVOT[0], .178
    y = -HD - .025                     # the tag hangs proud of the front
    outline = hc.rounded_rect(.058, .096, .007, n=5, at=(tx, tz))
    hole = [(tx + .0065 * math.cos(a), .192 + .0065 * math.sin(a)) for a in [i * math.pi / 8 for i in range(16)]]
    card = hc.prism(outline, .0024, (0, y, 0), mat="card_cream", bevel=.0006, name="tag_card", holes=[hole])
    txt = hc.text("GATE 12", .0175, (tx, y - .0016, tz - .012), (90, 0, 0), mat="ink_black", depth=.0004, name="tag_text")
    rnd = random.Random(12)
    bars = []
    x = tx - .022
    while x < tx + .022:
        w = rnd.choice((.0006, .0009, .0013))
        bars.append(hc.box((w, .0008, .018), (x + w / 2, y - .0013, tz - .030), mat="ink_black", bevel=0, name="bar"))
        x += w + rnd.choice((.0007, .0011, .0015))
    string_pts = [(tx, 0.0, TAG_PIVOT[2]), (tx, -.06, TAG_PIVOT[2] - .004), (tx, -.12, TAG_PIVOT[2] - .022), (tx, y, .192)]
    string = hc.tube(string_pts, .0013, "rope", sides=6, smooth=4, name="string")
    return [card, txt, string] + bars


def suitcase_eli():
    body_parts = suitcase_shell() + [handle(), sticker()]
    body = hc.join("suitcase_eli", body_parts, origin=(0, 0, 0))
    tg = hc.join("tag", tag(), origin=TAG_PIVOT)
    hc.parent(tg, body)
    return body


# ---- the rest of the luggage: mid-century variety and traces of people ----
def case(L, D, H, body, trim, handle_mat="leather_brown", latches=2, grip=.20):
    """A closed hard case standing on its base: clamshell seam, trim corners, two latches, a handle on brackets."""
    p = []
    p.append(hc.box((L, D, H), (0, 0, H / 2), mat=body, bevel=.014, segments=3, name="shell"))
    for y in (-D / 2, D / 2):
        p.append(hc.box((L - .10, .005, .006), (0, y + .0015 * math.copysign(1, y), H / 2), mat="dark_steel", bevel=.0015, name="seam"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            for z, k in ((H, 1), (0, -1)):
                cx, cy = sx * (L / 2 - .03), sy * (D / 2 - .03)
                p.append(hc.sphere(.026, (cx, cy, z - k * .011), (1, 1, .42), mat=trim, rings=8, name="cap"))
    for x in (-L * .27, L * .27):
        p.append(hc.box((.07, .006, .036), (x, -D / 2 - .002, H / 2), mat=trim, bevel=.002, name="latch"))
    hz = H + .014
    for sx in (-1, 1):
        p.append(hc.box((.045, .05, .014), (sx * grip / 2, 0, hz - .006), mat=trim, bevel=.003, name="bracket"))
    p.append(hc.sweep([(-grip / 2, 0, hz + .002), (-grip / 2 - .01, 0, hz + .03), (-grip / 2 + .03, 0, hz + .058),
                       (0, 0, hz + .066), (grip / 2 - .03, 0, hz + .058), (grip / 2 + .01, 0, hz + .03), (grip / 2, 0, hz + .002)],
                      [(.0075 * math.cos(2 * math.pi * k / 10), .0135 * math.sin(2 * math.pi * k / 10)) for k in range(10)],
                      handle_mat, up=(0, 1, 0), smooth=0, name="handle"))
    return hc.join("case", p, origin=(0, 0, 0))


def case_variant(name, L, D, H, body, trim, handle_mat="leather_brown", grip=.20):
    return (lambda: (case(L, D, H, body, trim, handle_mat, grip=grip), {"camera": [
        ((-.9, -1.4, .55), (0, 0, H / 2), 40), ((-.6, -.6, .4), (0, -.05, H / 2), 40)]}))


def trunk():
    """Steamer trunk: walnut boards, brass straps and corners, a label card on the front."""
    L, D, H = .92, .50, .52
    p = [hc.box((L, D, H - .08), (0, 0, (H - .08) / 2 + .0), mat="wood_walnut", bevel=.012, segments=3, name="body"),
         hc.box((L + .02, D + .02, .10), (0, 0, H - .05), mat="wood_walnut", bevel=.012, segments=3, name="lid")]
    for x in (-.31, .31):
        p.append(hc.box((.03, D + .02, H - .04), (x, 0, H / 2 - .02), mat="brass", bevel=.004, name="strap"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(hc.box((.06, .06, .10), (sx * (L / 2 - .02), sy * (D / 2 - .02), H - .05), mat="brass", bevel=.005, name="corner"))
    p.append(hc.box((.18, .004, .10), (-.12, -D / 2 - .002, H / 2 - .06), mat="card_tag", bevel=.002, name="label"))
    p.append(hc.text("ELI VALE", .03, (-.12, -D / 2 - .007, H / 2 - .06), (90, 0, 0), mat="ink_black", depth=.0006, name="label_text"))
    for x in (-.40, .40):
        p.append(hc.cyl(.012, .02, (x, D / 2 + .005, H - .14), (90, 0, 0), "brass", .003, 14, name="handle_bolt"))
    return hc.join("trunk", p, origin=(0, 0, 0))


def case_open():
    """An open case with the lid thrown back and shirts spilling out of it onto the belt floor."""
    L, D, H = .62, .40, .14
    base = [hc.box((L, D, .04), (0, 0, .02), mat="yellow_paint", bevel=.01, name="floor"),
            hc.box((L, .02, H), (0, -D / 2 + .01, H / 2), mat="yellow_paint", bevel=.008, name="wall"),
            hc.box((L, .02, H), (0, D / 2 - .01, H / 2), mat="yellow_paint", bevel=.008, name="wall"),
            hc.box((.02, D, H), (-L / 2 + .01, 0, H / 2), mat="yellow_paint", bevel=.008, name="wall"),
            hc.box((.02, D, H), (L / 2 - .01, 0, H / 2), mat="yellow_paint", bevel=.008, name="wall")]
    root = hc.join("case_open", base, origin=(0, 0, 0))
    lid = [hc.box((L, .02, D), (0, 0, D / 2), mat="yellow_paint", bevel=.008, name="lid")]
    lid = hc.join("lid", lid, origin=(0, D / 2 - .01, .0))
    hc.parent(lid, root)
    lid.rotation_euler = (math.radians(118), 0, 0)
    lid.location = (0, D / 2 - .01, H)
    import bpy as _bpy; _bpy.context.view_layer.update()
    cloth = []
    rnd = random.Random(7)
    pts = [(-.10 + i * .045, .02 * math.sin(i * 1.3) - .03 * (i % 2), .012 + .004 * rnd.random()) for i in range(10)]
    cloth.append(hc.sweep(pts, [(-.035, -.012), (.035, -.012), (.035, .012), (-.035, .012)], "cloth_shirt", up=(0, 0, 1), smooth=10, name="shirt"))
    cloth.append(hc.sweep([(.05, .08, .01), (.14, .12, .02), (.20, .10, .025), (.27, .15, .012)], [(-.03, -.01), (.03, -.01), (.03, .01), (-.03, .01)], "cloth_white", up=(0, 0, 1), smooth=10, name="sleeve"))
    for c in cloth: hc.parent(c, root)
    return root


def hatbox():
    body = hc.cyl(.17, .26, (0, 0, .13), (0, 0, 0), "card_tag", .006, 40, name="body")
    lid = hc.cyl(.175, .05, (0, 0, .285), (0, 0, 0), "cloth_oxblood", .008, 40, name="lid")
    band = hc.cyl(.172, .03, (0, 0, .03), (0, 0, 0), "cloth_oxblood", .004, 40, name="band")
    return hc.join("hatbox", [body, lid, band], origin=(0, 0, 0))


def duffel():
    body = hc.sphere(.16, (0, 0, .16), (2.1, 1, 1), mat="cloth_canvas", rings=18, name="body")
    strap = [hc.cyl(.02, .02, (x, 0, .30), (0, 0, 0), "leather_brown", .004, 16, name="end") for x in (-.32, .32)]
    handle = hc.sweep([(-.10, 0, .30), (-.05, 0, .36), (0, 0, .38), (.05, 0, .36), (.10, 0, .30)], [(-.008, -.02), (.008, -.02), (.008, .02), (-.008, .02)], "leather_brown", up=(0, 1, 0), smooth=0, name="handle")
    zip_ = hc.box((.56, .005, .006), (0, -.158, .24), mat="brass", bevel=.001, name="zip")
    return hc.join("duffel", [body, handle, zip_] + strap, origin=(0, 0, 0))


def red_shoe():
    """A woman's court shoe, lying on its side, lacquered red (reference 01)."""
    parts = [hc.box((.22, .08, .012), (0, 0, .018), mat="red_paint", bevel=.004, name="sole"),
             hc.sphere(.05, (-.04, 0, .05), (1.8, .75, .55), mat="red_paint", rings=14, name="upper"),
             hc.sphere(.04, (.07, 0, .06), (1.2, .62, .6), mat="red_paint", rings=12, name="toe"),
             hc.cyl(.009, .06, (.10, 0, .028), (0, -18, 0), "red_paint", .002, 12, name="heel")]
    return hc.join("red_shoe", parts, origin=(0, 0, 0))


def teddy():
    """A worn plush bear lying on its back: traces of a child."""
    fur = "cloth_canvas"
    parts = [hc.sphere(.09, (0, 0, .08), (1, .9, 1.1), mat=fur, rings=14, name="body"),
             hc.sphere(.07, (0, 0, .18), mat=fur, rings=12, name="head")]
    for x in (-.04, .04):
        parts.append(hc.sphere(.025, (x * 1.5, .0, .025), (1.1, 1.2, .7), mat=fur, rings=8, name="foot"))
        parts.append(hc.sphere(.02, (x * 2.4, -.04, .09), (.8, .6, 1.7), mat=fur, rings=8, name="arm"))
        parts.append(hc.sphere(.03, (x * 1.4, .07, .18), mat=fur, rings=8, name="ear"))
    parts.append(hc.sphere(.012, (-.02, -.06, .2), mat="ink_black", rings=6, name="eye"))
    parts.append(hc.sphere(.012, (.02, -.06, .2), mat="ink_black", rings=6, name="eye"))
    parts.append(hc.sphere(.018, (0, -.07, .17), (1.2, .6, .8), mat="cloth_dark", rings=8, name="snout"))
    return hc.join("teddy", parts, origin=(0, 0, 0))


def child_drawing():
    """A crayon drawing on a card: a rocket and two figures made of thin coloured strips."""
    sheet = hc.box((.30, .004, .21), (0, 0, .002), mat="paper", bevel=.001, name="paper")
    parts = [sheet]
    y = -.003
    for (x, z, w, h, m) in [(-.02, .02, .010, .10, "red_paint"), (.02, .02, .010, .10, "red_paint"), (.0, .02, .016, .12, "orange_paint"),
                             (.0, .09, .04, .006, "red_paint"), (-.07, .02, .010, .08, "blue_paint"), (.07, .02, .010, .08, "mint_paint"),
                             (-.07, .08, .028, .010, "blue_paint"), (.07, .08, .028, .010, "mint_paint"), (-.07, .12, .012, .014, "ink_black"),
                             (.07, .12, .012, .014, "ink_black"), (0, -.06, .26, .006, "yellow_paint")]:
        parts.append(hc.box((w, .002, h), (x, y, z + .004), mat=m, bevel=.0005, name="crayon"))
    return hc.join("child_drawing", parts, origin=(0, 0, 0))


def umbrella():
    """A furled umbrella lying where it was dropped, along X: folded cloth in a strap, a wooden crook, a steel ferrule."""
    R = .036
    shaft = hc.cyl(.006, .9, (.03, 0, R), (0, 90, 0), "brushed_steel", .002, 12, name="shaft")
    def ring(r, n=8, m=48):     # the folds: eight pleats wound the same way
        return [(r * (1 - .2 * ((k * n / m) % 1) ** 2) * math.cos(math.tau * k / m), r * (1 - .2 * ((k * n / m) % 1) ** 2) * math.sin(math.tau * k / m)) for k in range(m)]
    parts, rows = [shaft], [(-.30, .010), (-.28, .026), (-.2, .034), (-.05, .034), (.15, .028), (.32, .019), (.42, .010)]
    bm = bmesh.new(); loops = []
    for k, (x, r) in enumerate(rows):
        t = k * .22; loops.append([bm.verts.new((x, a * math.cos(t) - b * math.sin(t), R + a * math.sin(t) + b * math.cos(t))) for a, b in ring(r)])
    for a, b in zip(loops, loops[1:]):
        for k in range(len(a)): bm.faces.new((a[k], a[k - 1], b[k - 1], b[k]))
    bm.faces.new(loops[0]); bm.faces.new(loops[-1][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    parts.append(hc.from_bmesh(bm, "canopy", "cloth_navy", smooth=50))
    parts.append(hc.cyl(.0355, .016, (-.1, 0, R), (0, 90, 0), "cloth_navy", .003, 24, name="strap"))
    bend = [(-.40 - .045 * math.sin(a), .045 - .045 * math.cos(a), .014 + .022 * (1 - min(a / 1.6, 1))) for a in [math.pi * k / 12 for k in range(14)]]
    parts.append(hc.tube([(-.32, 0, R), (-.37, 0, R)] + bend, .0105, "wood_walnut", 14, name="crook"))
    parts.append(hc.cyl(.0125, .02, (-.33, 0, R), (0, 90, 0), "brass", .002, 16, name="collar"))
    parts.append(hc.cyl(.007, .05, (.49, 0, R * .9), (0, 90, 0), "brass", .002, 12, name="ferrule"))
    return hc.join("umbrella", parts, origin=(0, 0, 0))


BUILDERS = {
    "luggage/suitcase_eli": lambda: (suitcase_eli(), {"camera": [
        ((-.15, -1.05, .34), (0, 0, .13), 40),
        ((.02, -.42, .30), (.12, -.13, .19), 26),
        ((.9, .3, .4), (0, 0, .12), 36),
        ((-.42, -.3, .9), (0, 0, .12), 40)]}),
    "luggage/case_a": case_variant("case_a", .56, .22, .36, "leather_brown", "brass", "leather_black"),
    "luggage/case_b": case_variant("case_b", .60, .24, .38, "navy_paint", "chrome", "leather_black"),
    "luggage/case_c": case_variant("case_c", .52, .20, .34, "cream_clean", "red_paint", "leather_brown"),
    "luggage/case_d": case_variant("case_d", .64, .26, .40, "blue_paint", "brushed_steel", "leather_black"),
    "luggage/case_e": case_variant("case_e", .58, .23, .36, "cloth_canvas", "brass", "leather_brown"),
    "luggage/case_f": case_variant("case_f", .50, .21, .33, "red_paint", "chrome", "leather_black"),
    "luggage/trunk": lambda: (trunk(), {"camera": [((-1.4, -1.9, .8), (0, 0, .3), 44)]}),
    "luggage/case_open": lambda: (case_open(), {"camera": [((-.5, -.6, .6), (0, 0, .05), 44)]}),
    "luggage/hatbox": lambda: (hatbox(), {"camera": [((-.6, -.6, .4), (0, 0, .15), 40)]}),
    "luggage/duffel": lambda: (duffel(), {"camera": [((-.8, -1.0, .5), (0, 0, .15), 40)]}),
    "luggage/red_shoe": lambda: (red_shoe(), {"camera": [((-.3, -.4, .2), (0, 0, .03), 36)]}),
    "luggage/teddy": lambda: (teddy(), {"camera": [((-.4, -.5, .3), (0, 0, .08), 36)]}),
    "luggage/child_drawing": lambda: (child_drawing(), {"camera": [((-.3, -.4, .4), (0, 0, .0), 36)]}),
    "luggage/umbrella": lambda: (umbrella(), {"camera": [((-.4, -.9, .6), (0, 0, .02), 45), ((-.7, -.3, .25), (-.35, .02, .02), 35)]}),
}

if __name__ == "__main__":
    hc.main(BUILDERS)
