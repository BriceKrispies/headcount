"""The Usher (machines/usher): a wheeled theatre attendant, 1.9 m tall.

Reference finish: the Porter and the Matron (HEADCOUNT-brief/references). Oxblood tailcoat with gold piping over a steel
spine, a brass optical hood like a stage follow-spot, white-gloved padded clamps, a charging tether from the lower back.

Authoring space: Blender, Z up, front -Y, origin on the floor under the centre (the wheel's contact point).

    python tools/blend.py assets_src/blender/usher.py machines/usher --preview
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Vector

import hc
from hc import cyl, box, lathe, prism, sphere, tube, join, parent, socket, rounded_rect, from_bmesh

WHEEL_AXLE = (0, 0, 0.44)     # wheel axis along X, rim touches the floor at z = 0
HOOD_PIVOT = (0, 0, 1.60)     # yaw
LENS_PIVOT = (0, 0, 1.72)     # pitch about X, front of the lens points to -Y
SHOULDER_Z = 1.40
ARMS = {
    "l": dict(S=(0.21, 0.00, SHOULDER_Z), E=(0.46, -0.10, 1.24), W=(0.68, -0.34, 1.16), T=(0.76, -0.46, 1.14)),   # +X, extended "this way"
    "r": dict(S=(-0.21, 0.00, SHOULDER_Z), E=(-0.33, -0.12, 1.12), W=(-0.27, -0.40, 1.18), T=(-0.23, -0.50, 1.22)),  # -X, presenting at the chest
}
TETHER = [(0, 0.09, 0.92), (0, 0.30, 0.92), (0, 0.52, 0.80), (0, 0.66, 0.55), (0, 0.72, 0.25), (0, 0.74, 0.03)]
SPOKE_GAP_DEG = 90        # the spoke removed at the top of the wheel: the open gap where a bolt jams the hub


# ---- helpers ----
def dir_rot(d):
    """Degrees that turn local +Z onto direction d."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(d).normalized())
    return [math.degrees(a) for a in q.to_euler()]


def ring(profile, mat, loc=(0, 0, 0), rot=(0, 0, 0), sides=48, name="ring", smooth=30):
    """Closed solid of revolution about local Z. profile: closed loop of (radius, z) points."""
    bm = bmesh.new(); m = len(profile); rows = []
    for j in range(sides):
        a = 2 * math.pi * j / sides
        rows.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in profile])
    for j in range(sides):
        j2 = (j + 1) % sides
        for i in range(m):
            i2 = (i + 1) % m
            bm.faces.new((rows[j][i], rows[j][i2], rows[j2][i2], rows[j2][i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    return from_bmesh(bm, name, mat, loc, rot, smooth)


def loft(sections, mat, name="loft", n=40, e=2.6):
    """Superellipse sections (z, cx, cy, hx, hy), closed at both ends."""
    bm = bmesh.new(); rows = []
    for z, cx, cy, hx, hy in sections:
        row = []
        for j in range(n):
            t = 2 * math.pi * j / n; c, s = math.cos(t), math.sin(t)
            row.append(bm.verts.new((cx + hx * math.copysign(abs(c) ** (2 / e), c), cy + hy * math.copysign(abs(s) ** (2 / e), s), z)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for j in range(n):
            k = (j + 1) % n
            bm.faces.new((a[j], a[k], b[k], b[j]))
    bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1])
    return from_bmesh(bm, name, mat, smooth=35)


def seg(points, r, mat, name="seg", sides=12, smooth=0):
    return tube(points, r, mat, sides, smooth, False, name)


def band(p0, p1, at, r, h, mat, name="band"):
    """A short ring of cylinder laid across a cable at fraction `at` between p0 and p1."""
    p = Vector(p0).lerp(Vector(p1), at); d = (Vector(p1) - Vector(p0)).normalized()
    return cyl(r, h, loc=tuple(p), rot=dir_rot(d), mat=mat, bevel=.002, sides=24, name=name)


def sphere_at(r, p, mat, scale=(1, 1, 1), name="knuckle"):
    return sphere(r, loc=tuple(p), scale=scale, mat=mat, rings=12, name=name)


def lens_box(size, c, mat, name="door"):
    """Box in the lens frame: x across, y up (radial), z along the beam (forward is -Y in the world)."""
    px, py, pz = LENS_PIVOT
    return box(size, loc=(px + c[0], py - c[2], pz + c[1]), rot=(90, 0, 0), mat=mat, name=name, bevel=.002)


# ---- parts ----
def torso_parts():
    parts = []
    # fork: two arms out to the wheel hub, a crossbar over the wheel top, axle stubs inside the hub
    for s in (-1, 1):
        parts.append(seg([(s * .10, 0, .44), (s * .13, 0, 1.00)], .017, "dark_steel", "fork_arm"))
        parts.append(cyl(.020, .042, loc=(s * .08, 0, .44), rot=(0, 90, 0), mat="dark_steel", name="axle_stub"))
        parts.append(seg([(s * .10, 0, .44), (s * .19, -.26, .12)], .018, "dark_steel", "caster_leg"))
    # steel back plate between the tails, seen through the gap
    parts.append(prism(rounded_rect(.06, .36, .014, 4, at=(0, .80)), .02, loc=(0, .10, 0), mat="dark_steel", name="back_plate"))
    # the coat: a superellipse body from the belt down to the short front skirt
    parts.append(loft([
        (.96, 0, -.02, .165, .100), (1.00, 0, 0, .170, .110), (1.08, 0, 0, .182, .116),
        (1.20, 0, 0, .198, .126), (1.32, 0, 0, .208, .130), (1.42, 0, 0, .215, .118),
        (1.47, 0, 0, .180, .100), (1.50, 0, 0, .090, .070)], "cloth_oxblood", "coat"))
    parts.append(loft([(.985, 0, 0, .178, .118), (1.035, 0, 0, .176, .116)], "leather_black", "belt"))
    # tails: two sheets hanging behind, ragged hems, folds
    hem = [(-.02, 1.02), (-.02, .66), (-.04, .57), (-.065, .63), (-.08, .54), (-.11, .61), (-.125, .50), (-.15, .58), (-.17, .47), (-.19, .57), (-.205, .60), (-.215, .92), (-.20, 1.02)]
    for s in (-1, 1):
        outline = [(s * abs(x), z) for x, z in hem]
        parts.append(prism(outline, .03, loc=(0, .125, 0), mat="cloth_oxblood", name="tail"))
        for fx in (-.06, -.11, -.16):
            pts = [(s * abs(fx), 1.00, .140), (s * (abs(fx) + .012), .86, .148), (s * (abs(fx) - .010), .72, .152), (s * (abs(fx) + .010), .60, .144), (s * (abs(fx) + .004), .53, .138)]
            parts.append(tube(pts, .014, "cloth_oxblood", 10, 6, False, "fold"))
        parts.append(tube([(s * abs(x), .143, z) for x, z in hem[1:-1]], .0045, "gold_trim", 6, 0, False, "hem_piping"))
    # white shirt front, brass studs, gold lapel piping
    parts.append(prism(rounded_rect(.12, .40, .03, 4, at=(0, 1.24)), .012, loc=(0, -.128, 0), mat="cloth_white", name="shirt"))
    for z in (1.32, 1.24, 1.16):
        parts.append(cyl(.0095, .008, loc=(0, -.144, z), rot=(90, 0, 0), mat="brass", name="stud"))
    for s in (-1, 1):
        parts.append(tube([(s * .07, -.134, 1.44), (s * .05, -.136, 1.24), (s * .03, -.130, 1.04)], .0045, "gold_trim", 6, 6, False, "lapel_piping"))
    # service badge on the left lapel, brass with a red enamel boss
    parts.append(cyl(.030, .006, loc=(.064, -.146, 1.30), rot=(90, 0, 0), mat="brass", bevel=.002, name="badge"))
    parts.append(cyl(.018, .004, loc=(.064, -.150, 1.30), rot=(90, 0, 0), mat="red_paint", bevel=.001, name="badge_boss"))
    # collar and neck
    parts.append(ring([(.058, 1.46), (.076, 1.46), (.078, 1.52), (.058, 1.52)], "cloth_white", sides=36, name="collar"))
    parts.append(cyl(.040, .14, loc=(0, 0, 1.53), mat="dark_steel", name="neck"))
    # waist tray with ticket stubs, on brass brackets
    parts.append(box((.30, .12, .010), loc=(0, -.23, .935), mat="brushed_steel", name="tray"))
    for s in (-1, 1):
        parts.append(seg([(s * .10, -.09, .99), (s * .10, -.20, .945)], .0065, "brass", "tray_bracket"))
    stubs = [(-.09, -.20, 8), (-.03, -.25, -5), (.04, -.21, 14), (.10, -.26, -10), (.01, -.29, 3)]
    for x, y, a in stubs:
        parts.append(box((.08, .048, .0028), loc=(x, y, .9490), rot=(0, 0, a), mat="card_cream", name="stub", bevel=.0006))
    return parts


def wheel_parts():
    parts = []
    # tyre: rounded section, 0.88 m across
    parts.append(ring(rounded_rect(.124, .12, .03, 4, at=(.38, 0)), "rubber_black", loc=WHEEL_AXLE, rot=(0, 90, 0), sides=80, name="tyre"))
    # hub
    parts.append(cyl(.105, .12, loc=WHEEL_AXLE, rot=(0, 90, 0), mat="brushed_steel", name="hub"))
    # spokes: eight of nine, the one at the top removed to leave the open gap
    for k in range(1, 9):
        phi = math.radians(SPOKE_GAP_DEG + 40 * k)
        parts.append(box((.05, .034, .24), loc=(0, .22 * math.cos(phi), .44 + .22 * math.sin(phi)), rot=(math.degrees(phi) - 90, 0, 0), mat="dark_steel", name="spoke", bevel=.003))
    # the gap: a yellow band round the hub marks the jam point; the slot sits on top of the hub, in the open gap
    parts.append(ring([(.104, -.008), (.112, -.008), (.112, .008), (.104, .008)], "yellow_paint", loc=WHEEL_AXLE, rot=(0, 90, 0), sides=56, name="jam_band"))
    parts.append(box((.030, .030, .022), loc=(0, 0, .44 + .112), mat="gun_steel", bevel=.003, name="jam_slot"))
    return parts


def caster(s):
    px, py, pz = s * .20, -.28, .10
    parts = [box((.026, .03, .05), loc=(px, py, pz - .025), mat="dark_steel", name="yoke"),
             ring(rounded_rect(.015, .024, .005, 3, at=(.0275, 0)), "rubber_black", loc=(px, py, .035), rot=(0, 90, 0), sides=28, name="caster_wheel")]
    return join("caster_l" if s < 0 else "caster_r", parts, origin=(px, py, pz))


def hood_parts():
    px, py, pz = 0, 0, HOOD_PIVOT[2]
    parts = [lathe([(0, 1.60), (.085, 1.60), (.088, 1.615), (.085, 1.63), (0, 1.63)], mat="brass", name="turntable")]
    for s in (-1, 1):
        parts.append(box((.022, .036, .10), loc=(s * .10, 0, 1.67), mat="brass", name="post"))
        parts.append(cyl(.11, .022, loc=(s * .10, 0, LENS_PIVOT[2]), rot=(0, 90, 0), mat="brass", name="trunnion"))
    parts.append(box((.22, .10, .012), loc=(0, 0, 1.824), mat="brass", name="bridge"))
    parts.append(lathe([(.090, 1.835), (.091, 1.845), (.090, 1.850), (.0, 1.850)], mat="gold_trim", name="cap_band"))
    parts.append(cyl(.090, .05, loc=(0, 0, 1.86), mat="cloth_oxblood", bevel=.004, name="cap"))
    return join("hood", parts, origin=HOOD_PIVOT)


def lens_parts():
    px, py, pz = LENS_PIVOT
    parts = []
    # barrel: a lathe along the beam axis (local Z maps to world -Y)
    parts.append(lathe([(0, -.15), (.095, -.15), (.100, -.13), (.100, .02), (.090, .02), (.090, .20), (.092, .22), (.092, .30), (.092, .31), (0, .31)],
                       loc=LENS_PIVOT, rot=(90, 0, 0), mat="brass", sides=48, name="barrel"))
    parts.append(ring([(.090, .29), (.104, .29), (.104, .316), (.090, .316)], "brass", loc=LENS_PIVOT, rot=(90, 0, 0), sides=48, name="bezel"))
    for z in (-.14, -.11, -.08, -.05, -.02, .01):
        parts.append(ring([(.088, z), (.124, z), (.126, z + .005), (.124, z + .010), (.088, z + .010)], "brass", loc=LENS_PIVOT, rot=(90, 0, 0), sides=48, name="fin"))
    parts.append(cyl(.080, .004, loc=(px, py - .313, pz), rot=(90, 0, 0), mat="glass_clear", name="lens_glass"))
    parts.append(cyl(.050, .003, loc=(px, py - .305, pz), rot=(90, 0, 0), mat="lamp_warm", name="lens_core"))
    # barn doors: four flaps at the front rim
    parts.append(lens_box((.15, .008, .066), (0, .104, .342), "dark_steel", "barn_top"))
    parts.append(lens_box((.15, .008, .066), (0, -.104, .342), "dark_steel", "barn_bottom"))
    parts.append(lens_box((.008, .15, .066), (-.104, 0, .342), "dark_steel", "barn_left"))
    parts.append(lens_box((.008, .15, .066), (.104, 0, .342), "dark_steel", "barn_right"))
    return join("lens", parts, origin=LENS_PIVOT)


def arm(side, A):
    S, E, W, T = (Vector(A[k]) for k in "SEWT")
    sleeve = "cloth_oxblood"
    nodes = {}
    # node 0: shoulder, epaulette, upper sleeve
    p0 = [sphere(.092, loc=tuple(S), scale=(1, 1, .62), mat=sleeve, rings=14, name="epaulette"),
          seg([tuple(S), tuple(E)], .052, sleeve, "upper_sleeve", 14)]
    nodes[f"arm_{side}0"] = join(f"arm_{side}0", p0, origin=tuple(S))
    # node 1: elbow, forearm sleeve
    p1 = [sphere_at(.052, E, "dark_steel", name="elbow"),
          seg([tuple(E), tuple(W)], .046, sleeve, "fore_sleeve", 14),
          ring([(.040, 0), (.044, 0), (.044, .006), (.040, .006)], "brass", loc=tuple(E), rot=dir_rot(W - E), sides=28, name="elbow_ring")]
    nodes[f"arm_{side}1"] = join(f"arm_{side}1", p1, origin=tuple(E))
    # node 2: wrist cuff, white glove, padded clamp
    d = (T - W).normalized(); perp = d.cross(Vector((0, 0, 1))).normalized()
    p2 = [cyl(.058, .036, loc=tuple(W), rot=dir_rot(W - E), mat="gold_trim", bevel=.002, sides=28, name="cuff"),
          seg([tuple(W), tuple(T)], .040, "cloth_white", "glove", 12),
          box((.034, .060, .070), loc=tuple(T + perp * .050), rot=dir_rot(d), mat="cloth_white", bevel=.011, segments=3, name="pad_a"),
          box((.034, .060, .070), loc=tuple(T - perp * .050), rot=dir_rot(d), mat="cloth_white", bevel=.011, segments=3, name="pad_b"),
          cyl(.012, .11, loc=tuple(T), rot=dir_rot(d), mat="dark_steel", name="clamp_yoke")]
    nodes[f"arm_{side}2"] = join(f"arm_{side}2", p2, origin=tuple(W))
    return nodes


def build_usher():
    # static body
    torso = join("torso", torso_parts(), origin=(0, 0, 0))
    wheel = join("wheel", wheel_parts(), origin=WHEEL_AXLE)
    casters = [caster(-1), caster(1)]
    hood = hood_parts()
    lens = lens_parts()
    arms = {}
    for side, A in ARMS.items():
        arms.update(arm(side, A))
    # tether: cable from the lower back to the floor, amber bands, brass connector
    tpts = TETHER
    tether_parts = [tube(tpts, .015, "cable_black", 12, 6, False, "cable")]
    for i, at in ((1, .5), (2, .5), (3, .5)):
        tether_parts.append(band(tpts[i], tpts[i + 1], .35, .0205, .032, "yellow_paint", "amber_band"))
    tether_parts.append(cyl(.021, .075, loc=(0, .78, .03), rot=(90, 0, 0), mat="brass", bevel=.003, name="connector"))
    tether = join("tether", tether_parts, origin=TETHER[0])

    # hierarchy
    parent(wheel, torso)
    for c in casters:
        parent(c, torso)
    parent(hood, torso); parent(lens, hood)
    parent(tether, torso)
    for side in "lr":
        parent(arms[f"arm_{side}0"], torso)
        parent(arms[f"arm_{side}1"], arms[f"arm_{side}0"])
        parent(arms[f"arm_{side}2"], arms[f"arm_{side}1"])
    socket("socket_beam", (0, -.33, LENS_PIVOT[2]), to=lens)
    socket("socket_tether", TETHER[0], rot=(0, 0, 180), to=torso)
    socket("socket_jam", (0, 0, .44 + .13), to=wheel)
    socket("socket_tray", (0, -.23, .95), to=torso)

    objs = {"torso": torso, "wheel": wheel, "caster_l": casters[0], "caster_r": casters[1], "hood": hood, "lens": lens, "tether": tether}
    objs.update(arms)
    rig_dump(objs)
    camera = [((0, -5.0, 1.65), (0, 0, 1.00), 46), ((0, -15.0, 1.2), (0, 0, .95), 22),
              ((1.2, 1.6, .9), (0, .3, .8), 40), ((0, -1.1, 1.7), (0, 0, 1.68), 32), ((.55, .15, .62), (.06, 0, .50), 28), ((-.7, -1.0, 1.3), (-.25, -.5, 1.2), 30)]
    return torso, {"camera": camera, "columns": 3, "samples": 16}


# ---- rig ----
RIG = [
    # name, parent, axes [(axis, [lo, hi] degrees)], joint it drives next (for segment length), note
    ("torso", None, [], None, "root: static body, origin on the floor under the centre"),
    ("wheel", "torso", [((1, 0, 0), None)], None, "rolling wheel on the axle, continuous; socket_jam = the open spoke gap"),
    ("caster_l", "torso", [((0, 0, 1), [-180, 180])], None, "swivel caster, left (+X side of the model is the character's left)"),
    ("caster_r", "torso", [((0, 0, 1), [-180, 180])], None, "swivel caster, right"),
    ("hood", "torso", [((0, 0, 1), [-150, 150])], None, "optical hood yaw"),
    ("lens", "hood", [((1, 0, 0), [-25, 25])], None, "lens pitch; socket_beam at the lens front"),
    ("arm_l0", "torso", [((1, 0, 0), [-60, 120]), ((0, 0, 1), [-80, 60])], "arm_l1", "left shoulder: pitch and yaw"),
    ("arm_l1", "arm_l0", [((1, 0, 0), [0, 140])], "arm_l2", "left elbow"),
    ("arm_l2", "arm_l1", [((1, 0, 0), [-70, 70])], None, "left wrist, clamp"),
    ("arm_r0", "torso", [((1, 0, 0), [-60, 120]), ((0, 0, 1), [-80, 60])], "arm_r1", "right shoulder: pitch and yaw"),
    ("arm_r1", "arm_r0", [((1, 0, 0), [0, 140])], "arm_r2", "right elbow"),
    ("arm_r2", "arm_r1", [((1, 0, 0), [-70, 70])], None, "right wrist, clamp"),
    ("tether", "torso", [], None, "cable from socket_tether to the floor connector; cuttable, no joints"),
]
def rig_dump(objs):
    """Write docs/rigs/usher.json: pivots in engine space (Y up, front +Z), read from the built scene."""
    def eng(v): return [round(float(v.x), 4), round(float(v.z), 4), round(float(-v.y), 4)]
    def eaxis(a): return [a[0], a[2], -a[1]]
    pos = {k: objs[k].matrix_world.translation for k in objs}
    nodes = []
    for name, par, axes, nxt, note in RIG:
        n = {"name": name, "parent": par, "pivot_m": eng(pos[name])}
        if axes:
            n["axes"] = [{"axis": eaxis(a), "range_deg": r if r else "continuous"} for a, r in axes]
        if nxt:
            n["segment_m"] = round((pos[nxt] - pos[name]).length, 4)
        if name.startswith("arm_") and name.endswith("2"):
            n["segment_m"] = round((Vector(ARMS[name[4]]["T"]) - pos[name]).length, 4)
            n["segment_note"] = "wrist to the clamp tip"
        if name == "wheel":
            n["radius_m"] = 0.44
        n["note"] = note
        nodes.append(n)
    sockets = [{"name": s, "parent": p} for s, p in (("socket_beam", "lens"), ("socket_tether", "torso"), ("socket_jam", "wheel"), ("socket_tray", "torso"))]
    out = {"model": "machines/usher", "frame": "engine: Y up, front +Z, metres; origin on the floor under the centre; pivot = mechanical axis",
           "height_m": 1.9, "nodes": nodes, "sockets": sockets}
    path = os.path.join(hc.ROOT, "docs", "rigs", "usher.json"); os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(out, open(path, "w"), indent=1); print("RIG", path, len(nodes), "nodes", flush=True)


hc.main({"machines/usher": build_usher})
