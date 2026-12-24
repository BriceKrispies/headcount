"""The Orderly (machines/orderly): a ceiling crawler about 1.6 m end to end.

Porcelain shell like a hospital bath turned over, chipped, with a red cross on its underside; four long jointed legs
that hook over ceiling pipes; two brass and cream ear trumpets that swivel; a blank speaker-cloth face; a reel of white
restraint tape with feed rollers and a cutter under the belly.

Authoring space: Blender, Z up, front -Y. Origin: the ceiling contact point under the centre (the ceiling is the plane
z = 0). The body hangs below it. The ceiling pipes the hooks grip are environment, not modelled: each hook wraps a virtual
pipe whose centre is 0.02 above the ceiling plane.

    python tools/blend.py assets_src/blender/orderly.py machines/orderly --preview
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Vector

import hc
from hc import box, cyl, lathe, sphere, tube, join, parent, socket, sweep, from_bmesh

ZTOP = -0.30                    # the rim of the shell: the body hangs this far below the ceiling
LEG_ROOTS = {"fl": (1, -1), "fr": (-1, -1), "bl": (1, 1), "br": (-1, 1)}   # (x: +1 = left, y: -1 = front)
EARS = {"l": (.19, -.575, -.40), "r": (-.19, -.575, -.40)}
REEL = (0, .02, -.78)
TAPE_EXIT = (0, -.265, -.80)

# shell: (y, half width, half height) of the bottom half-superellipse section, rim at ZTOP
SHELL = [(-.585, .15, .24), (-.56, .22, .27), (-.45, .28, .30), (-.25, .31, .33), (0, .31, .34), (.25, .31, .33),
         (.45, .28, .30), (.56, .22, .27), (.585, .15, .24)]


# ---- helpers ----
def dir_rot(d):
    q = Vector((0, 0, 1)).rotation_difference(Vector(d).normalized())
    return [math.degrees(a) for a in q.to_euler()]


def dome(sections, mat, name, n=44, e=2.6):
    """Loft of half-superellipse sections along Y. Each section hangs from the rim line at ZTOP and is closed by it."""
    bm = bmesh.new(); rows = []
    for y, hx, hz in sections:
        row = []
        for j in range(n + 1):
            t = math.pi * j / n; c, s = math.cos(t), math.sin(t)
            row.append(bm.verts.new((hx * math.copysign(abs(c) ** (2 / e), c), y, ZTOP - hz * abs(s) ** (2 / e))))
        rows.append(row)
    m = n + 1
    for a, b in zip(rows, rows[1:]):
        for j in range(m - 1):
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
        bm.faces.new((a[m - 1], a[0], b[0], b[m - 1]))
    bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1])
    return from_bmesh(bm, name, mat, smooth=35)


def leg_points(sx, sy):
    """Hip, knee, and the hook arc that wraps the virtual pipe (the ankle is the arc's first point)."""
    H = (sx * .22, sy * .36, -.26)
    K = (sx * .40, sy * .58, -.10)
    P = (sx * .48, sy * .78, .02)
    arc = [(P[0], P[1] + sy * .034 * math.cos(math.radians(200 + 140 * i / 8)), P[2] + .034 * math.sin(math.radians(200 + 140 * i / 8))) for i in range(9)]
    return H, K, arc[0], arc


def horn(M, sign_x, name):
    """Ear trumpet: yaw base at the mount M, horn flaring toward the front (-Y). Built in world coordinates."""
    px, py, pz = M
    parts = [cyl(.040, .03, loc=(px, py, pz), mat="brass", bevel=.004, name="ear_base")]
    prof = [(.012, 0), (.018, .0), (.022, .03), (.036, .12), (.072, .22), (.104, .28), (.112, .296)]
    parts.append(lathe(prof, loc=(px, py, pz), rot=(90, 0, 0), mat="cream_clean", sides=40, name="horn"))
    parts.append(ring_lip(M, .112, .296, "brass"))
    parts.append(cyl(.100, .004, loc=(px, py - .292, pz), rot=(90, 0, 0), mat="dark_steel", name="horn_mouth"))
    parts.append(lathe([(.020, .02), (.024, .02), (.024, .06), (.020, .06)], loc=(px, py, pz), rot=(90, 0, 0), mat="brass", sides=24, name="collar"))
    return join(name, parts, origin=M)


def ring_lip(M, r, z, mat):
    px, py, pz = M
    return cyl(r + .004, .010, loc=(px, py - z, pz), rot=(90, 0, 0), mat=mat, bevel=.002, sides=40, name="lip")


def build_orderly():
    shell_parts = []
    # body: the dome, two raised seam bands, a red cross underneath, two chips at the flank edges
    shell = dome(SHELL, "porcelain", "shell")
    bands = [dome([(-.23, .322, .342), (-.20, .322, .342)], "porcelain", "seam_f"),
             dome([(.20, .322, .342), (.23, .322, .342)], "porcelain", "seam_r")]
    cross = [box((.07, .26, .022), loc=(0, 0, -.64), mat="red_paint", bevel=.003, name="cross_v"),
             box((.26, .07, .022), loc=(0, 0, -.64), mat="red_paint", bevel=.003, name="cross_h")]
    chips = [sphere(.040, loc=(.31, .10, -.44), mat="porcelain", rings=12, name="chip_a"),
             sphere(.034, loc=(-.31, -.30, -.42), mat="porcelain", rings=12, name="chip_b"),
             sphere(.030, loc=(.12, -.58, -.31), mat="porcelain", rings=12, name="chip_c")]
    shell = hc.cut(shell, *chips)   # the chips are boolean tools: bites out of the flank edges
    body_parts = [shell] + bands + cross
    # the front face: blank speaker cloth in a chrome bezel
    fy, fz = -.595, -.46
    body_parts.append(cyl(.12, .016, loc=(0, fy, fz), rot=(90, 0, 0), mat="cloth_dark", bevel=.002, sides=40, name="speaker_cloth"))
    body_parts.append(lathe([(.118, 0), (.130, 0), (.130, .02), (.118, .02)], loc=(0, fy, fz), rot=(90, 0, 0), mat="chrome", sides=40, name="face_bezel"))
    # feed rollers and the cutter under the belly
    for z in (-.84, -.88):
        body_parts.append(cyl(.020, .07, loc=(0, -.14, z), rot=(0, 90, 0), mat="rubber_black", sides=24, name="feed_roller"))
    body_parts.append(box((.04, .03, .22), loc=(0, -.14, -.72), mat="dark_steel", name="roller_bracket"))
    body_parts.append(box((.08, .06, .05), loc=(0, -.27, -.64), mat="dark_enamel", bevel=.004, name="cutter_housing"))
    body_parts.append(box((.07, .004, .03), loc=(0, -.27, -.715), mat="gun_steel", bevel=.001, name="cutter_blade"))
    # reel brackets under the belly
    for s in (-1, 1):
        body_parts.append(box((.018, .06, .16), loc=(s * .062, REEL[1], -.69), mat="dark_steel", bevel=.003, name="reel_bracket"))
    shell_root = join("shell", body_parts, origin=(0, 0, 0))

    # legs
    legs = {}
    for tag, (sx, sy) in LEG_ROOTS.items():
        H, K, A, arc = leg_points(sx, sy)
        l0 = [sphere(.040, loc=H, mat="dark_steel", rings=12, name="hip"),
              tube([H, K], .028, "brushed_steel", 12, 0, False, "thigh")]
        l1 = [sphere(.034, loc=K, mat="dark_steel", rings=12, name="knee"),
              tube([K, A], .022, "brushed_steel", 12, 0, False, "shin")]
        l2 = [sphere(.024, loc=A, mat="dark_steel", rings=10, name="ankle"),
              tube(arc, .0095, "chrome", 8, 0, False, "hook")]
        legs[f"leg_{tag}0"] = join(f"leg_{tag}0", l0, origin=H)
        legs[f"leg_{tag}1"] = join(f"leg_{tag}1", l1, origin=K)
        legs[f"leg_{tag}2"] = join(f"leg_{tag}2", l2, origin=A)

    # ears
    ears = {f"ear_{k}": horn(M, 1 if k == "l" else -1, f"ear_{k}") for k, M in EARS.items()}

    # reel: a drum on an X axle, the tape wound on it and running to the cutter
    rparts = [cyl(.095, .10, loc=REEL, rot=(0, 90, 0), mat="tape_white", bevel=.004, sides=40, name="reel_tape"),
              cyl(.104, .006, loc=(REEL[0] + .052, REEL[1], REEL[2]), rot=(0, 90, 0), mat="chrome", sides=40, name="flange_r"),
              cyl(.104, .006, loc=(REEL[0] - .052, REEL[1], REEL[2]), rot=(0, 90, 0), mat="chrome", sides=40, name="flange_l"),
              cyl(.030, .12, loc=REEL, rot=(0, 90, 0), mat="dark_steel", sides=20, name="reel_core")]
    tape = [(0, REEL[1], REEL[2] - .095), (0, -.08, -.885), (0, -.14, -.88), (0, -.20, -.85), (0, TAPE_EXIT[1], TAPE_EXIT[2])]
    rparts.append(sweep(tape, [(-.025, -.0015), (.025, -.0015), (.025, .0015), (-.025, .0015)], "tape_white", False, "tape", up=(0, 0, 1)))
    reel = join("reel", rparts, origin=REEL)

    # hierarchy
    parent(reel, shell_root)
    for k in legs:
        parent(legs[k], shell_root if k.endswith("0") else legs[k[:-1] + str(int(k[-1]) - 1)])
    for e in ears.values():
        parent(e, shell_root)
    socket("socket_tape", TAPE_EXIT, to=shell_root)

    objs = {"shell": shell_root, "reel": reel}
    objs.update(legs); objs.update(ears)
    rig_dump(objs)
    camera = [((0, -5.0, -.95), (0, 0, -.35), 46), ((0, -1.3, -.30), (0, -.45, -.30), 34), ((.9, -.4, -.45), (.05, -.05, -.45), 36),
              ((.5, -.5, .02), (.5, -.80, .0), 30), ((.35, -.6, -.95), (0, 0, -.62), 40), ((1.0, -.9, -.45), (.19, -.6, -.42), 40)]
    return shell_root, {"camera": camera, "columns": 3, "samples": 16, "floor": False}


# ---- rig ----
def rig_dump(objs):
    """Write docs/rigs/orderly.json: pivots in engine space (Y up, front +Z), read from the built scene."""
    def eng(v): return [round(float(v.x), 4), round(float(v.z), 4), round(float(-v.y), 4)]
    def eaxis(a): return [a[0], a[2], -a[1]]
    pos = {k: objs[k].matrix_world.translation for k in objs}
    nodes = [{"name": "shell", "parent": None, "pivot_m": eng(pos["shell"]), "note": "root: the body, origin at the ceiling contact under the centre"}]
    X, Z = (1, 0, 0), (0, 0, 1)
    for tag in LEG_ROOTS:
        names = [f"leg_{tag}0", f"leg_{tag}1", f"leg_{tag}2"]
        spec = [
            ([(X, [-60, 40]), (Z, [-30, 30])], "hip: pitch and splay; the leg swings in the plane of its own length"),
            ([(X, [0, 130])], "knee: bends the leg up over the pipe"),
            ([(X, [-60, 60])], "ankle: rolls the hook on and off the pipe"),
        ]
        for i, (nm, (axes, note)) in enumerate(zip(names, spec)):
            parent_name = "shell" if i == 0 else names[i - 1]
            n = {"name": nm, "parent": parent_name, "pivot_m": eng(pos[nm]),
                 "axes": [{"axis": eaxis(a), "range_deg": r} for a, r in axes], "note": note}
            if i < 2:
                n["segment_m"] = round((pos[names[i + 1]] - pos[nm]).length, 4)
            else:
                n["segment_m"] = round(sum((Vector(p) - Vector(q)).length for p, q in zip(LEG_ARC[tag][:-1], LEG_ARC[tag][1:])), 4)
                n["segment_note"] = "hook arc length around the virtual pipe"
            nodes.append(n)
    for k in ("l", "r"):
        nodes.append({"name": f"ear_{k}", "parent": "shell", "pivot_m": eng(pos[f"ear_{k}"]),
                      "axes": [{"axis": eaxis(Z), "range_deg": [-120, 120]}], "note": "ear trumpet yaw; horn points forward at rest"})
    nodes.append({"name": "reel", "parent": "shell", "pivot_m": eng(pos["reel"]), "axes": [{"axis": eaxis(X), "range_deg": "continuous"}],
                  "note": "tape reel, rolls as tape is paid out to socket_tape"})
    out = {"model": "machines/orderly", "frame": "engine: Y up, front +Z, metres; origin at the ceiling contact under the centre; the body hangs below (y < 0)",
           "length_m": 1.62, "nodes": nodes, "sockets": [{"name": "socket_tape", "parent": "shell"}]}
    path = os.path.join(hc.ROOT, "docs", "rigs", "orderly.json"); os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(out, open(path, "w"), indent=1); print("RIG", path, len(nodes), "nodes", flush=True)


LEG_ARC = {}
for _tag, (_sx, _sy) in LEG_ROOTS.items():
    LEG_ARC[_tag] = leg_points(_sx, _sy)[3]

hc.main({"machines/orderly": build_orderly})
