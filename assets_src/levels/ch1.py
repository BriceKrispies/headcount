"""Chapter 1: night cabin, service passage, Gate 12, baggage workshop, Arrivals 03, maintenance lift. North is -Z."""
import math, json, os
from lv import *

L = Level("ch1", "Arrivals", 1)

# ---- night cabin
L.room("cabin", "Night cabin", (-17, -11), (0, 2.6), (0, 4.4), "cabin", "carpet",
       [("w", 2.0, 2.6, 1.3, dict(sill=.85, glass=True)), ("e", 3.2, 1.1, 2.2)], amb="amb_cabin")
L.mark("start", -14.6, 0, 1.6, -90)
L.lamp((-15.9, 1.2, 3.9), WARM, 3.2, 5, radius=.08, shadow=1)
L.prop("props/desk_lamp", (-16.2, .76, 3.85), 140)
L.solid((-15.6, 0, 3.95), (2.2, .76, .8), mat="")
L.prop("setpieces/cabin_writing_desk", (-15.6, 0, 3.95), 180)
L.solid((-13.2, 0, .55), (2.1, .5, 1.0), mat="")
L.prop("setpieces/cabin_bunk_couch", (-13.2, 0, .55), 0)
L.solid((-11.45, 0, 1.2), (.7, 2.0, 1.4), mat="")
L.prop("setpieces/cabin_shower_cubicle", (-11.45, 0, 1.2), -90)
L.pickup("work_order", "note:work_order", (-15.3, .77, 3.75), yaw=160)
L.pickup("cabin_medkit", "medkit", (-14.8, .77, 3.95))
L.lamp((-17.6, 2.2, 2.0), COLD, 14, 8, aim=(-13.5, .3, 2.2), cone=[24, 40], radius=.3, shadow=1, fog=.5)
L.door("cabin_door", "hinge", "props/door_service", (-10.9, 0, 3.2), 90, 1.1, 2.2)

# ---- service passage and the luggage tunnel
L.room("passage", "Service passage", (-10.8, -7.8), (0, 2.8), (-4, 6), "service", "metal",
       [("w", 3.2, 1.1, 2.2), ("e", -1.8, 1.4, 2.3), ("n", -9.3, 1.9, 1.95)], amb="amb_cabin")
L.room("tunnel", "Luggage tunnel", (-10.25, -8.35), (0, 2.0), (-13.5, -4.2), "tunnel", "rubber", [("s", -9.3, 1.9, 1.95)], amb="amb_workshop")
L.zone("tunnel", (-10.3, -.2, -13.6), (-8.3, 2, -4.6))
L.ceiling(-9.3, 2.75, 4.2, 0, power=16, range=7, shadow=1, flicker=.15)
L.lamp((-8.05, 2.35, -1.8), RED, 2.2, 4, radius=.05)
# a foot lamp in the near half, so that the floor and both walls can be told apart
L.prop("props/bulkhead_lamp", (-7.84, .42, 1.4), -90)
L.lamp((-8.05, .45, 1.4), WARM, 3.4, 5, radius=.06)
L.prop("props/bulkhead_lamp", (-10.76, .42, -2.6), 90)
L.lamp((-10.55, .45, -2.6), WARM, 2.2, 4, radius=.06)
L.lamp((-9.3, 1.6, -9.0), WARM, 5, 9, radius=.1, group="tunnel")
L.prop("props/locker", (-10.5, 0, .6), 90, solid=(.5, 1.9, .6))
L.pickup("flare_pistol", "flare_pistol", (-10.05, 1.02, 1.55), yaw=70)
L.pickup("flares_1", "flare", (-10.1, 1.02, 1.95), count=5)
L.solid((-10.35, 0, 1.7), (.8, 1.0, 1.0), mat="")
L.prop("setpieces/emergency_locker_bench", (-10.35, 0, 1.7), 90)
L.point("dynamo", "use", (-8.0, 1.25, -3.3), "Wind the lamp", r=.28)
L.prop("props/dynamo_lamp", (-7.86, 1.25, -3.3), -90)
L.prop("machinery/pull_cable", (-9.3, 0, -13.2), 0, moves=[dict(node="handle", by="cable", shift=[0, -.35, 0])])
L.point("gate_cable", "use", (-9.3, 1.2, -13.2), "Pull hand release", r=.35, off=True)
L.sign("12", (13.97, 2.6, -3.6), -90, 1.9, bold=True, color=[.035, .032, .03])
L.lamp((11.6, 4.6, -3.6), WARM, 15, 7, aim=(14, 3.2, -3.6), cone=[30, 52], radius=.12, fog=.4)
L.sign("GATE 12", (-7.82, 2.52, -1.8), -90, .2)
L.sign("HAND RELEASE   IN TUNNEL", (-9.3, 2.2, -3.98), 0, .11, color=[1, .75, .2])
L.sign("BOARDING HEAT SENSOR\nAS FITTED TO RESCUE CRADLES", (-10.78, 1.75, -1.6), 90, .06)
L.door("gate_door", "slide", "props/door_slide", (-7.7, 0, -1.8), 90, 1.4, 2.3, locked=True, why="The gate has shut its own door. There is a hand release.")

# ---- Gate 12
L.room("gate12", "Gate 12", (-7.6, 14), (0, 6.2), (-9, 9), "gate", "wet",
       [("w", -1.8, 1.4, 2.3), ("s", 2.5, 19, 5.3, dict(sill=.7, glass=True, lean=2.0)), ("n", -3.0, 1.3, 2.2), ("n", 10.5, 1.8, 2.4)], amb="amb_gate", look=dict(planet_dir=[.52, .1, .85], sun_dir=[-.75, .35, -.45], planet_size=.42))
L.zone("gate12", (-7.6, -.5, -9), (14, 6, 9))
C = (8.0, 0, 1.0)  # carousel; its mouth is in the east wall
L.prop("gate12/carousel", C, 0, id="carousel")
L.prop("gate12/tunnel_arch", (C[0] + 4.6, 0, C[2]), -90)
# the arch's own light over the number, and its amber marker
L.lamp((12.05, 2.62, C[2]), WARM, 7, 3.5, radius=.06)
L.lamp((12.2, 1.48, C[2] - .8), AMBER, .7, 1.6, radius=.02)
L.solid((C[0], 0, C[2]), (4.6, .8, 5.0))
L.solid((C[0] - 2.4, 0, C[2]), (3.4, .8, 3.4), 45)
L.solid((C[0] + 3.6, 0, C[2]), (4.4, .8, 5.0))
path = json.load(open(os.path.join(ROOT, "assets", "data", "carousel_path.json")))["points"]
L.d["paths"]["carousel"] = [r3([p[0] + C[0], p[1], p[2] + C[2]]) for p in path]
L.prop("luggage/suitcase_eli", (6, .6, 3), 0, id="case_eli", gone=("tag", "flag:has_tag"))
L.point("eli_tag", "use", (6, .8, 3), "Take luggage tag", r=.42, on="case_eli", off=True)
# her hands reach the lip 0.30 m ahead of her and the case 0.90 m ahead; she sets it down at her left
# at the near end of the belt: whoever comes in along the north side has her face, the case and the planet in one view
L.mark("mara_rail", 3.416, 0, 1.94, 110)
L.by("case_aside", "mara_rail", .60, .10, 90)
# the lamp at the head of the belt, on her face from the side one comes in by
L.globe(2.0, -2.2, power=4, range=7)
L.lamp((2.1, 1.8, -2.0), WARM, 22, 7, aim=(3.7, 1.25, 2.0), cone=[22, 42], shadow=1, radius=.18)
for x in (-4.5, .5, 5.5, 10.5):
    L.bench(x, 7.6, 180)
for x in (-7.0, -2.0, 3.0, 8.0, 13.2):
    L.globe(x, 7.7, power=4.5, range=6, fog=.4)
L.rail((-7.4, 8.6), (13.8, 8.6))
for x in (-3, 4, 11):
    L.ceiling(x, 5.9, -3.5, 0, power=26, range=10, cone=(8, 56), shadow=1 if x == 4 else 0, fog=.6)
L.lamp((6.4, 4.8, -1.4), WARM, 60, 11, aim=(3.9, 1.0, 1.75), cone=[15, 28], radius=.12, shadow=2, fog=.4)
# from the window side, on her face and hands
L.ceiling(5.6, 5.9, 4.9, 90, power=0, range=1)
# Off the lit belt and up into her face as she bends over it.
L.lamp((5.1, 1.7, 2.7), WARM, 9, 4, aim=(3.8, 1.45, 1.85), cone=[13, 27], radius=.2)
L.lamp((5.6, 5.7, 4.9), WARM, 62, 9, aim=(3.6, 1.2, 2.0), cone=[13, 26], radius=.15, shadow=1)
L.lamp((3.0, 6.5, 12.5), COLD, 120, 20, aim=(4, 0, 0), cone=[34, 56], radius=.6, shadow=2, fog=.35)
L.prop("props/sign_gate12", (10.2, 3.1, 1.4), -115)
L.board("gate_name", (10.057, 3.49, 1.499), -115, 14, 1, [.1, .17], text="ELI VALE", glow=.5)
L.board("gate_state", (10.057, 3.29, 1.499), -115, 18, 1, [.085, .13], text="GATE 12 BOARDING", glow=.5, color=AMBER)
L.sign("BAGGAGE WORKSHOP   STAFF", (-3.0, 2.45, -8.98), 0, .14)
L.prop("props/sign_plate_hung", (-6.0, 2.9, 8.72), 180)
L.sign("TRANSFER BRIDGE", (-6.0, 2.9, 8.7), 180, .2, color=[1, .75, .2], glow=.3)
L.door("workshop_door", "hinge", "props/door_service", (-3.0, 0, -9.1), 0, 1.1, 2.2, locked=True, why="Mara has the key.")
L.pickup("gate_bolts", "bolt", (12.6, .02, -6.8), count=4)
L.prop("luggage/red_shoe", (1.2, 0, 1.9), 40)
L.prop("props/pa_speaker", (13.9, 3.6, -5), -90)
L.sound("carousel_loop", (C[0], .5, C[2]), 1, when="belt")
L.sound("fan_loop", (0, 5.8, -6), .4)

# the luggage run behind a grille in the dark side of the hall: the Porter's round, seen with nothing to fear
RUN_Z = -7.6
L.d["paths"]["rail_gate"] = [r3([.4, 4.95, RUN_Z]), r3([3.2, 4.95, RUN_Z]), r3([7.85, 4.95, RUN_Z])]
for x in (.2, 2.2, 4.2, 6.2, 7.6):
    L.prop("machines/porter_rail_straight", (x, 4.95, RUN_Z), 90)
    L.prop("machinery/rail_hanger", (x, 5.4, RUN_Z), 90)
# where it comes from and where it goes: closed bays either end of the grille
for x, w in ((.35, 2.5), (7.85, 2.9)):
    L.solid((x, 0, -6.5), (w, 6.2, .1), mat="dark_steel")
for x in (-.85, 9.25):
    L.solid((x, 0, -7.75), (.1, 6.2, 2.4), mat="dark_steel")
for k in range(18):
    L.solid((1.85 + .25 * k, 0, -6.5), (.03, 6.2, .03), mat="dark_steel")
for y in (2.4, 4.3):
    L.solid((4.0, y, -6.5), (4.8, .07, .06), mat="dark_steel")
L.sign("LUGGAGE RUN", (7.85, 2.5, -6.44), 0, .13)
# the shelf, the case with a tag and the case without one, and the one lamp that shows them
L.prop("setpieces/parts_bench_1m5", (3.9, 0, -6.85), 0)
L.prop("luggage/case_a", (3.5, 1.2, -6.85), 0, id="gate_case", when="!flag:gate_porter_gone")
L.prop("machinery/baggage_tag_big", (3.5, 1.57, -6.72), 0, id="gate_tag", when="!flag:gate_porter_gone")
L.prop("luggage/case_b", (4.3, 1.2, -6.85), 0)
L.prop("props/bulkhead_lamp", (3.9, 2.435, -6.53), 180)
L.lamp((3.9, 2.4, -6.68), WARM, 14, 5, aim=(3.9, 1.3, -6.9), cone=[40, 68], radius=.06, shadow=1, fog=.5)
# and one under the rail, so that whatever hangs there has a coat and a face
L.prop("props/bulkhead_lamp", (5.3, 4.2, -6.56), 180)
L.lamp((5.3, 4.15, -6.72), WARM, 70, 7, aim=(3.2, 3.3, -7.9), cone=[34, 62], radius=.08, shadow=1, fog=.6)
L.lamp((1.75, 3.0, -8.2), COLD, 16, 4, aim=(3.4, 3.2, -7.6), cone=[30, 60], radius=.1)
L.sound("porter_rail_loop", (3.2, 4.9, RUN_Z), .6, when="gate_rail")

# ---- baggage workshop
L.room("workshop", "Baggage workshop", (-7, 6.4), (0, 3.7), (-21, -9.2), "workshop", "metal",
       [("s", -3.0, 1.3, 2.2), ("n", 2.4, 2.6, 2.7)], amb="amb_workshop")
L.zone("workshop", (-7, -.5, -21), (6.4, 4, -9.4))
L.ceiling(-3, 3.6, -12.5, 0, power=34, range=10, shadow=1)
L.ceiling(2.4, 3.6, -17.5, 90, power=34, range=10, shadow=1, flicker=.1)
for z in (-13.7, -11.5):
    L.lamp((5.55, 2.1, z), MINT, 9, 4.5, radius=.08, shadow=1)
L.solid((-5.9, 0, -13.5), (1.1, .9, 4.2), mat="")
L.prop("setpieces/workbench_wall_4m2", (-5.9, 0, -13.5), 90)
L.prop("props/tool_chest", (-6.4, 0, -17.2), 90, solid=(.9, 1.0, .5))
L.prop("props/ceiling_strip", (-5.55, 2.2, -13.5), 0)
for z in (-14.3, -12.7):
    L.solid((-5.55, 2.22, z), (.02, 1.48, .02), mat="dark_steel")
L.lamp((-5.5, 2.1, -13.5), WARM, 17, 5, aim=(-5.75, .9, -13.5), cone=[38, 62], radius=.1, shadow=1)
# a lamp high on the wall at the dark end of the bench
L.prop("props/bulkhead_lamp", (-6.96, 2.45, -17.2), 90)
L.lamp((-6.7, 2.4, -17.2), WARM, 7, 5.5, radius=.07, fog=.4)
L.prop("props/pa_speaker", (-6.9, 2.75, -11.2), 90)
L.lamp((-6.2, 3.2, -11.6), COLD, 6, 5, radius=.1)
L.pickup("bolt_driver", "bolt_driver", (-5.8, .92, -13.0), yaw=80)
L.pickup("locking_head", "locking_head", (-5.8, .92, -14.2), yaw=20)
L.pickup("bolts_1", "bolt", (-5.7, .92, -14.8), count=12)
# the trolley stands in the shutter's way and runs west along its rails
L.prop("props/trolley", (2.4, 0, -19.6), 90, solid=(1.6, 1.5, 1.6), id="trolley", moves=[dict(by="trolley", shift=[0, 0, -5.4])])
L.prop("luggage/trunk", (2.4, .5, -19.6), 80, id="trolley_load", moves=[dict(by="trolley", shift=[-5.32, 0, -.94])])
L.solid((4.9, 0, -19.6), (2.6, 1.2, 1.6), mat="")
L.prop("setpieces/workbench_heavy_2m6", (4.9, 0, -19.6), 0)
L.solid((.1, 0, -20.7), (1.5, 1.2, .4), mat="")
L.prop("setpieces/parts_bench_1m5", (.1, 0, -20.7), 0)
L.mark("trolley_end", -3.0, .5, -19.6)
L.prop("machinery/lever_post", (.2, 0, -17.0), 0, solid=(.36, .9, .34), id="junction_box", group="junction_armed", moves=[dict(node="lever", by="junction", turn=[50, 0, 0])])
L.point("junction_lever", "use", (.2, 1.25, -17.0), "Throw lever", r=.32)
L.point("junction_pin", "pin", (.2, .85, -16.845), r=.17, holds="junction")
# sorting arm behind glass
L.solid((5.95, 0, -12.6), (.8, .9, 4.2), mat="")
L.prop("machinery/sorting_arm", (5.95, 0, -12.6), -90, id="sorting_arm", moves=[
    dict(node="carriage", by="sort_x", shift=[1.35, 0, 0]),
    dict(node="arm_upper", by="sort_down", turn=[0, 0, -24.4]), dict(node="arm_lower", by="sort_down", turn=[0, 0, 48.8]), dict(node="wrist", by="sort_down", turn=[0, 0, -24.4]),
    dict(node="claw_l", by="sort_grip", turn=[0, 0, 18]), dict(node="claw_r", by="sort_grip", turn=[0, 0, -18])])
L.prop("machinery/pane_4m_claim", (5.35, 0, -12.6), -90)
for z, w, y, h in ((-13.8, 1.6, 0, 2.4), (-11.4, 1.6, 0, 2.4), (-12.6, .8, 0, 1.0), (-12.6, .8, 1.55, .85)):
    L.solid((5.35, y, z), (.1, h, w), mat="")
# the case nobody tagged, and what gets it fetched
L.prop("machinery/baggage_tag_big", (5.76, 1.34, -11.25), -90, id="key_tag", when="flag:key_case_tagged", moves=[dict(by="bag_a", shift=[-1.35, 0, 0]), dict(by="bag_a_up", shift=[0, .43, 0])])
L.point("key_case", "use", (5.9, 1.2, -10.95), "Tie on blank tag", r=.4, off=True)
L.point("claim_key", "use", (5.45, 1.25, -12.6), "Take key from case 44", r=.4, off=True)
L.prop("machinery/tag_dispenser", (-5.75, .9, -12.0), 90)
L.point("blank_tags", "use", (-5.7, 1.0, -12.0), "Take blank luggage tag", r=.28)
L.prop("machinery/lockout_hasp", (.2, 0, -17.0), 0, when="!flag:junction_unlocked")
L.sign("44", (6.38, 1.62, -11.25), -90, .26, bold=True)
L.sign("43", (6.38, 1.62, -13.95), -90, .26, bold=True)
L.prop("luggage/case_a", (5.89, .9, -11.25), 90, id="sort_a", moves=[dict(by="bag_a", shift=[1.35, 0, 0]), dict(by="bag_a_up", shift=[0, .43, 0])])
L.prop("luggage/case_b", (5.89, .9, -13.95), 90, id="sort_b", moves=[dict(by="bag_b", shift=[-1.35, 0, 0]), dict(by="bag_b_up", shift=[0, .43, 0])])
# the same moves seen from a tag that faces the other way
L.prop("machinery/baggage_tag_big", (5.76, 1.34, -13.95), -90, id="sort_tag", moves=[dict(by="bag_b", shift=[1.35, 0, 0]), dict(by="bag_b_up", shift=[0, .43, 0])])
L.sign("TAGGED   FIRST", (6.38, 2.1, -12.6), -90, .13)
L.sign("UNCLAIMED TAGGED ITEMS ARE COLLECTED BEFORE ROUNDS", (6.38, 1.85, -12.6), -90, .055)
L.prop("props/supply_cabinet", (-6.7, 0, -19.6), 90, solid=(.8, 1.8, .4))
L.point("supply_workshop", "use", (-6.4, 1.2, -19.6), "Take supplies", r=.4)
L.door("arrivals_shutter", "shutter", "props/door_slide", (2.4, 0, -21.1), 0, 2.2, 2.5, locked=True, why="The trolley is standing against it.")
L.sign("SHUTTER OPENS ON TROLLEY LIMIT SWITCH", (2.4, 2.78, -20.96), 0, .085, color=[1, .75, .2])

# ---- Arrivals 03
L.room("arrivals", "Arrivals 03", (-10, 14), (0, 12), (-55, -21.2), "arrivals", "wet",
       [("s", 2.4, 2.6, 2.7), ("s", 10.5, 1.8, 2.4), ("w", -38, 27, 9.6, dict(sill=.7, glass=True, lean=3.4)), ("e", -27.5, 2.2, 2.5),
        ("n", -5.6, 7.4, 3.9), ("n", 2.6, 7.4, 3.9), ("n", 10.2, 5.6, 3.9)], amb="amb_arrivals", look=dict(planet_dir=[-.86, -.31, -.41], sun_dir=[.1, .75, -.3], planet_size=.52))
L.room("lounge", "Arrivals lounge", (-10, 14), (0, 4.2), (-64, -55.2), "lounge", "wet",
       [("s", -5.6, 7.4, 3.9), ("s", 2.6, 7.4, 3.9), ("s", 10.2, 5.6, 3.9)], amb="amb_arrivals")
L.zone("arrivals_door", (.8, -.5, -22.6), (4, 3, -21.2))
L.zone("arrivals", (-14, -.5, -64), (14, 12, -23))
L.zone("porter_cue", (-14, -.5, -64), (14, 4, -31))
RAIL = 4.95
L.d["paths"]["rail_loop"] = rounded_loop(-6.5, 6.5, -51, -29, 3, RAIL)
L.d["paths"]["rail_spur"] = [r3([6.5, RAIL, -32]), r3([6.5, RAIL, -30]), r3([6.5, RAIL, -28]), r3([6.5, RAIL, -26]), r3([6.5, RAIL, -24.6])]
for z in range(-47, -32, 2):
    L.prop("machines/porter_rail_straight", (-6.5, RAIL, z))
    if z != -31:
        L.prop("machines/porter_rail_straight", (6.5, RAIL, z))
for x in (-2.5, -.8, .8, 2.5):
    L.prop("machines/porter_rail_straight", (x, RAIL, -51), 90)
    L.prop("machines/porter_rail_straight", (x, RAIL, -29), 90)
for x, z, yaw in ((3.5, -29, 90), (6.5, -48, 180), (-3.5, -51, 270), (-6.5, -32, 0)):
    L.prop("machines/porter_rail_curve", (x, RAIL, z), yaw)
L.prop("machines/rail_switch", (6.5, RAIL, -31), 180, moves=[dict(node="blade", by="!switch", turn=[0, 12, 0])])
for z in (-29, -27, -25.4):
    L.prop("machines/porter_rail_straight", (6.5, RAIL, z))
# the winter garden's glass floor-well, from below: the same opening Promenade looks down through
L.solid((-1, 11.86, -32), (8.0, .06, 6.0), mat="glass_mint")
for x, w, z, d in ((-1, 8.5, -35.12, .24), (-1, 8.5, -28.88, .24), (-5.12, .24, -32, 6.0), (3.12, .24, -32, 6.0), (-1, .12, -32, 6.0)):
    L.solid((x, 11.7, z), (w, .28, d), mat="dark_steel")
L.solid((-1, 11.8, -32), (8.0, .12, .12), mat="dark_steel")
L.lamp((-1, 10.6, -32), WARM, 3, 4, radius=.4)
L.lamp((-1, 11.5, -32), WARM, 40, 13, aim=(-1, 0, -32), cone=[24, 46], radius=.8, fog=.5)
# a work lamp on the near run of the rail: what comes round it is seen coming
L.lamp((3.6, 6.4, -36.5), WARM, 105, 11, aim=(6.5, 2.6, -42.0), cone=[20, 38], radius=.12, shadow=1, fog=.15)
L.lamp((4.6, 4.2, -31.5), [.9, .92, .95], 9, 7, radius=.3)
# what holds the rail up
for z in range(-47, -32, 2):
    for d in (-.5, .5):
        L.prop("machinery/rail_hanger", (-6.5, RAIL + .45, z + d))
        L.prop("machinery/rail_hanger", (6.5, RAIL + .45, z + d))
for x in (-2.5, 2.5):
    for z in (-51, -29):
        L.prop("machinery/rail_hanger", (x, RAIL + .45, z), 90)
for z in (-29, -27, -25.4):
    L.prop("machinery/rail_hanger", (6.5, RAIL + .45, z))
for cx, cz, a in ((-3.5, -48, 225), (3.5, -48, 135), (3.5, -32, 45), (-3.5, -32, 315)):
    for d in (-24, 24):
        t = math.radians(a + d)
        L.prop("machinery/rail_hanger", (cx + 3 * math.sin(t), RAIL + .45, cz + 3 * math.cos(t)), a + d - 90)
L.mark("porter_drop", 0, RAIL, -51)
L.board("face", (0, 8.72, -54.7), 0, 108, 72, [.09, .09], portrait=True, glow=.25)
L.board("arrivals_line", (0, 4.52, -54.6), 0, 36, 1, [.3, .42], text="", glow=1.0, color=AMBER)
L.prop("luggage/case_c", (6.5, 0, -23.0), 15, id="spur_case")
L.prop("machinery/baggage_tag_big", (6.42, .37, -23.13), 195, scale=1.25, when="flag:lure_set")
L.lamp((6.3, 1.7, -24.1), WARM, 5, 2.6, aim=(6.45, .3, -23.05), cone=[16, 30], radius=.05)
L.point("spur_case", "use", (6.5, .35, -23.0), "Tie on Eli's tag", r=.42, on="spur_case", off=True)
L.prop("machinery/carriage_clamp", (6.5, 0, -24.6), 180, id="clamp", group="points_armed",
       moves=[dict(node="jaw_l", by="clamp", turn=[0, 28, 0]), dict(node="jaw_r", by="clamp", turn=[0, -28, 0])])
L.solid((8.25, 0, -23.85), (.8, 5.1, .8), mat="")
L.prop("machinery/lever_post", (8.1, 0, -31.6), -90, solid=(.36, .9, .34), id="switch_box", group="points_armed", moves=[dict(node="lever", by="switch", turn=[50, 0, 0])])
L.point("switch_lever", "use", (8.1, 1.25, -31.6), "Throw points", r=.34)
L.point("switch_pin", "pin", (7.945, .85, -31.6), r=.21, holds="switch")
L.sign("POINTS", (7.92, .5, -31.6), -90, .07)
# the sprung latch on the clamp's column, at the height of a standing shot from the points
L.prop("machinery/clamp_latch", (8.25, 1.6, -24.06), 180, moves=[dict(node="latch", by="clamp_latch", turn=[0, 0, -55])])
L.point("clamp_pin", "pin", (8.25, 1.6, -24.125), r=.21, holds="clamp_latch")
L.prop("props/bulkhead_lamp", (8.25, 2.72, -24.07), 180, group="clamp_fault")
L.lamp((8.25, 2.66, -24.34), AMBER, 5, 3, aim=(8.2, 1.63, -24.1), cone=[30, 55], radius=.05, group="clamp_fault", fog=.4)
L.sign("SERVICE CLAMP", (6.5, 2.1, -21.3), 180, .16)
# cover: ticket desks
L.solid((-3.2, 0, -31.2), (3.6, 1.25, 1.1))
L.prop("setpieces/ticket_desk_3m6", (-3.2, 0, -31.2), 0)
L.solid((0, 0, -53.4), (5.5, 1.25, 1.1))
L.prop("setpieces/ticket_desk_5m5", (0, 0, -53.4), 0)
# the way everyone used to walk: two painted lines from the shutter to the lounge
for k, off in (("a", 0), ("b", .34)):
    L.d["paths"]["stripe_" + k] = [r3([2.0 + off + max(0, (-44 - z) / 11) ** 2 * 5.5, 0, z]) for z in [-21.4 - .8 * i for i in range(42)]]
# an island of seats that looks across the hall
L.rail((-3.3, -36), (-3.3, -51.5))
for z in (-37.6, -40.3, -47.6):
    L.bench(-2.5, z, 90)
for z in (-36.0, -43.9, -51.5):
    L.globe(-3.3, z, power=6, range=7, fog=.4)
L.rail((-9.0, -25), (-9.0, -51.5))
for x, z, yaw in ((-8.2, -28.5, 90), (-8.2, -34.5, 90), (-8.2, -41, 90), (8.9, -46.2, -90), (12.9, -50, -90), (-3.2, -25, 20)):
    L.bench(x, z, yaw)
for x, z in ((-9.0, -31.5), (-9.0, -45), (9.6, -44.0), (12.9, -52.6), (12.8, -33.6)):
    L.globe(x, z, power=5, range=7, fog=.4)
# the service core: door, lever, the hall's number; a gallery runs over it
L.solid((11.3, 0, -39.1), (5.4, 5.4, 5.8), mat="")
L.solid((8.75, 0, -42.3), (.9, 5.4, .7), mat="")
L.solid((8.75, 0, -36.0), (.9, 5.4, .5), mat="")
L.prop("setpieces/arrivals_core", (8.6, 0, -39.1), -90)
L.solid((11.45, 5.4, -44.6), (5.1, .36, 20.8), mat="")
L.prop("setpieces/gallery_slab", (11.45, 5.4, -44.6), -90)
L.rail((8.95, -34.4), (8.95, -54.8), y=5.76)
for z in (-48.6, -54.0):
    L.solid((9.4, 0, z), (.7, 5.4, .7), mat="")
    L.prop("setpieces/gallery_pillar", (9.4, 0, z), -90)
for z in (-45.4, -51.2):
    L.ceiling(11.6, 5.36, z, 90, power=13, range=8)
for z in (-38, -47):
    L.prop("props/wall_lamp", (13.95, 7.9, z), -90)
    L.lamp((13.5, 7.8, z), WARM, 9, 7, radius=.1)
L.prop("props/door_service", (8.56, 0, -37.7), -90)
L.sign("03", (8.54, 2.62, -40.3), -90, .82, bold=True, color=[.86, .8, .66])
L.sign("ARRIVALS", (8.54, 1.98, -40.3), -90, .3, bold=True, color=[.86, .8, .66])
L.prop("props/ceiling_strip", (8.5, 3.85, -40.2), 90)
L.lamp((8.2, 3.75, -40.2), WARM, 22, 7, aim=(8.7, 1.6, -40.0), cone=[40, 72], radius=.15)
L.prop("props/wall_switch", (8.56, 1.35, -39.05), -90)
for x in (-6, 2.5, 9):
    L.bench(x, -62.4, 0)
    L.globe(x + 2.2, -62.4, power=4, range=6)
L.prop("luggage/case_open", (.1, 0, -41.7), 30)
L.prop("luggage/red_shoe", (1.2, 0, -38.4), -50)
L.prop("luggage/case_d", (1.0, 0, -48.0), 10)
L.prop("luggage/umbrella", (3.4, 0, -44), 65)
L.lamp((-22, 14, -36), COLD, 900, 42, aim=(-2, 0, -39), cone=[26, 40], radius=1.0, shadow=2, fog=.3)
L.lamp((0, 9.4, -47.0), WARM, 80, 16, aim=(0, 7.4, -54.6), cone=[42, 62], radius=.5, group="arrivals_board")
L.lamp((3, 11.4, -46), [.8, .86, 1], 90, 17, aim=(2.5, 0, -49), cone=[22, 40], radius=.3, shadow=2, fog=.4)
for x, z in ((8.5, -27), (-4, -31)):
    L.lamp((x, 6.4, z), WARM, 34, 10, aim=(x, 0, z), cone=[24, 44], radius=.12, shadow=1, fog=.6)
L.emit("fog", (2, .4, -48), rate=1, size=5)
L.emit("fog", (6, .4, -40), rate=.7, size=4)
L.prop("props/supply_cabinet", (13.8, 0, -23.6), -90, solid=(.8, 1.8, .4))
L.point("supply_arrivals", "use", (13.4, 1.2, -23.6), "Take supplies", r=.4)
L.sign("MAINTENANCE LIFT", (13.96, 2.45, -25.3), -90, .2, glow=.2, bold=True, color=[1, .55, .14])
L.prop("props/wall_lamp", (8.7, 3.5, -21.3), 180)
L.lamp((8.6, 3.6, -21.9), WARM, 60, 11, aim=(6.4, 2.4, -25.0), cone=[36, 62], radius=.12, shadow=2, fog=.35)
L.lamp((3.6, 6.0, -26.4), COLD, 45, 11, aim=(6.5, 2.4, -24.4), cone=[20, 40], radius=.2, shadow=1, fog=.3)
L.prop("props/wall_lamp", (13.95, 3.3, -26.0), -90)
L.lamp((13.6, 3.2, -26.0), WARM, 6, 6, radius=.07)
L.pickup("arrivals_bolts", "bolt", (-9.6, .03, -49), count=5)
L.pickup("arrivals_medkit", "medkit", (-3.6, 1.27, -31.2), yaw=20)
L.pickup("rec_1", "recording:arrivals_desk", (4.0, 1.22, -19.2), yaw=-30)

# the tender, waiting off the port side
L.prop("machinery/tender", (-55, 3, 2), 0)

# ---- the way back round to the gate
L.room("gallery", "Baggage gallery", (8.4, 12.6), (0, 2.9), (-21, -9.2), "service", "metal", [("n", 10.5, 1.8, 2.4), ("s", 10.5, 1.8, 2.4)], amb="amb_workshop")
L.ceiling(10.5, 2.85, -15, 90, power=8, range=8, flicker=.5)
L.door("gallery_door", "slide", "props/door_slide", (10.5, 0, -21.1), 0, 1.8, 2.4, locked=True, refuse="host_gallery", why="Held shut by the ship.")
L.door("gallery_gate", "slide", "props/door_slide", (10.5, 0, -9.1), 0, 1.8, 2.4, auto=True)
L.pickup("spare_pistol", "flare_pistol", (-5.8, .92, -15.2), yaw=70, when="no_pistol")
L.pickup("gallery_flares", "flare", (11.9, .03, -14.5), count=2)
L.prop("luggage/teddy", (9.0, 0, -12), 60)

# ---- maintenance lift
L.room("lift", "Maintenance lift", (14.2, 17.4), (0, 2.8), (-29.1, -25.9), "lift", "metal", [("w", -27.5, 2.2, 2.5)], amb="lift_loop")
L.zone("lift", (15.0, -.5, -29), (17.4, 3, -26))
L.door("lift_door", "slide", "props/door_slide", (14.1, 0, -27.5), 90, 2.0, 2.4, locked=True, why="The lift is being held.")
L.prop("machinery/recall_box", (13.98, 1.35, -25.62), -90, id="lift_recall", moves=[dict(node="lever", by="recall", turn=[100, 0, 0])])
L.point("lift_recall", "use", (13.8, 1.35, -25.62), "Throw manual recall", r=.36)
L.sign("LIFT  MANUAL RECALL", (13.97, 1.95, -25.62), -90, .09, color=[1, .75, .2])
L.sign("WIRED TO THE CAR. RUNS TO PROMENADE\nISOLATED WHILE A CARRIAGE IS ON THE MAIN RAIL", (13.97, 1.82, -25.62), -90, .036)
L.lamp((13.2, 2.6, -25.62), AMBER, 6, 3.5, aim=(13.98, 1.4, -25.62), cone=[24, 44], radius=.06)
L.lamp((15.8, 2.6, -27.5), WARM, 10, 6, radius=.2, group="lift")
L.save()
