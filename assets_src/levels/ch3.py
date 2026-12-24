"""Chapter 3: service lift, decontamination lock, broken tube, ward, oxygen plant, surgical rotunda. North is -Z."""
import math
from lv import *

L = Level("ch3", "Infirmary", 3)
F = 24
CRADLE, SCREEN = "machines/cradle", "machines/surgical_screen"


def cradle(id, k, x, z, yaw=0, moves=()):
    L.prop(CRADLE, (x, F, z), yaw, solid=(1.9, .55, 3.0), id=id,
           moves=[dict(node="clasp_l", by="clasp_" + k, turn=[0, 0, -50]), dict(node="clasp_r", by="clasp_" + k, turn=[0, 0, 50]),
                  dict(node="cover", by="cover_" + k, turn=[110, 0, 0])] + list(moves))


def local(x, y, z, at, yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return (at[0] + x * c + z * s, F + y, at[1] - x * s + z * c)


# Colliders under the models are unseen solids.
def bed(x, z, yaw=0, sleeper=True):
    L.solid((x, F, z), (.9, .6, 2.1), yaw)
    if sleeper:
        L.solid((x, F + .6, z + .1), (.72, .2, 1.5), yaw)
        L.solid((x, F + .6, z - .82), (.3, .2, .3), yaw)
    mach("hospital_bed_asleep" if sleeper else "hospital_bed", x, z, yaw)


def mach(model, x, z, yaw=0, y=0, **kw):
    L.prop("machinery/" + model, (x, F + y, z), yaw, **kw)


def y(a=0, b=3):
    return (F + a, F + b)


# ---- the service lift
L.room("lift", "Service lift", (22, 25.4), y(0, 2.8), (-44, -40.6), "lift", "metal", [("n", 23.7, 2.0, 2.4)], amb="lift_loop")
L.mark("start", 23.7, F, -41.6, 180)
L.door("lift_door", "slide", "props/door_slide", (23.7, F, -44.1), 0, 2.0, 2.4, auto=True)
L.lamp((23.7, F + 2.6, -42.3), WARM, 8, 5, radius=.2)

# ---- decontamination lock
L.room("decon", "Decontamination lock", (21, 27), y(), (-50, -44.2), "infirmary", "tile",
       [("s", 23.7, 2.0, 2.4), ("n", 23.7, 1.4, 2.3), ("e", -47.7, 1.4, 2.3)], amb="amb_infirmary")
L.ceiling(24, F + 2.95, -47, 0, color=MINT, power=12, range=7, shadow=1)
L.lamp((22.4, F + 2.3, -49.6), RED, 3, 4, radius=.05)
L.prop("props/bulkhead_lamp", (22.4, F + 2.3, -49.9), 0)
L.door("lock_door", "pressure", "props/door_pressure", (23.7, F, -50.1), 0, 1.4, 2.3)
L.sign("TRANSFER TUBE\nNO PRESSURE", (25.6, F + 2.0, -49.98), 0, .13, color=[1, .25, .12], glow=.6)
L.board("lock_gauge", (25.6, F + 1.55, -49.97), 0, 12, 1, [.075, .12], text="TUBE  0 KPA", glow=.6, color=AMBER)
L.prop("props/o2_station", (21.5, F, -48.8), 90, solid=(.3, 1.2, .3))
L.point("air_station_lock", "use", (21.65, F + 1.1, -48.8), "Fill air", r=.3)
L.sign("AIR", (21.02, F + 1.7, -48.8), 90, .12)
L.prop("props/supply_cabinet", (26.55, F, -45.4), -90, solid=(.8, 1.8, .4))
L.point("supply_lock", "use", (26.2, F + 1.2, -45.4), "Take supplies", r=.4)
L.prop("props/bench4", (25.4, F, -44.75), 180, solid=(2.5, .5, .85))
L.prop("luggage/red_shoe", (26, F, -46), 110)
L.door("short_gate", "slide", "props/door_slide", (27.1, F, -47.7), 90, 1.4, 2.3, locked=True)

# ---- the broken tube
L.room("tube", "Transfer tube", (22.6, 24.8), y(0, 2.6), (-62, -50.2), "tube", "grate",
       [("s", 23.7, 1.4, 2.3), ("n", 23.7, 1.4, 2.3), ("w", -56, 3.2, 1.5, dict(sill=.8, glass=True))], air=False, amb="amb_exterior")
L.zone("tube", (22.6, F - .5, -62), (24.8, F + 3, -50.6))
L.door("tube_out", "pressure", "props/door_pressure", (23.7, F, -62.1), 0, 1.4, 2.3, locked=True)
L.point("tube_pump", "use", (24.62, F + 1.15, -60.9), "Pump the door seal", r=.32, secs=2.0)
mach("valve_wheel", 24.8, -60.9, -90, y=1.15, id="seal_pump", moves=[dict(node="wheel", by="flag:c3_pumped", turn=[0, 0, -200])])
L.sign("SEAL PUMP\nHOLD", (24.78, F + 1.9, -60.9), -90, .07, color=[1, .75, .2])
L.solid((22.9, F, -54.5), (.5, 1.1, .8), 20, mat="")
L.prop("setpieces/tube_wreck_a", (22.9, F, -54.5), 20)
L.solid((24.5, F, -58.3), (.5, .7, 1.1), -15, mat="")
L.prop("setpieces/tube_wreck_b", (24.5, F, -58.3), -15)
L.lamp((23.7, F + 2.4, -61.3), AMBER, 7, 6, radius=.08)
L.prop("props/bulkhead_lamp", (23.7, F + 2.45, -61.9), 0)
L.lamp((17, F + 3, -56), COLD, 120, 14, aim=(24, F, -56), cone=[20, 36], radius=.6, shadow=1, fog=.5)
# foot lamps along the dark side
for z in (-52.2, -57.6):
    L.prop("props/bulkhead_lamp", (22.64, F + .45, z), 90)
    L.lamp((22.9, F + .5, z), WARM, 3.2, 4.5, radius=.06)
L.emit("steam", (24.75, F + 1.9, -53), (-1, 0, 0), size=.8)
L.emit("sparks", (22.7, F + 2.45, -57.5), (1, -1, 0), rate=.3)
L.sound("air_leak_loop", (24.8, F + 1.9, -53), .8)

# ---- recovery ward
L.room("ward", "Recovery ward", (21, 39), y(0, 3.4), (-78, -62.2), "infirmary", "tile", look=dict(bounce=.55, planet_dir=[-.95, .08, .1], sun_dir=[.35, .45, .8], planet_size=.3), openings=[("s", 23.7, 1.4, 2.3), ("w", -69, 5.0, 1.5, dict(sill=.95, glass=True)), ("e", -70, 1.6, 2.4), ("n", 29.6, 1.3, 2.2), ("n", 33, 4.0, 1.6, dict(sill=.9, glass=True))], amb="amb_infirmary")
L.zone("ward_in", (21, F - .5, -77.9), (38.9, F + 3, -62.8))
L.mark("ward_door", 23.7, F, -63.8, 180)
L.mark("tray", 36.5, F + .9, -76.4)
L.d["paths"]["ward_pipe"] = [r3(p) for p in ((28, F + 3.3, -67), (37.6, F + 3.3, -67), (37.6, F + 3.3, -74.5), (28, F + 3.3, -74.5))]
for a, b in (((28, -67), (37.6, -67)), ((37.6, -67), (37.6, -74.5)), ((37.6, -74.5), (28, -74.5)), ((28, -74.5), (28, -67))):
    L.solid(((a[0] + b[0]) / 2, F + 3.31, (a[1] + b[1]) / 2), (abs(b[0] - a[0]) + .08, .08, abs(b[1] - a[1]) + .08))
mach("ward_pipe", 32.8, -70.75)
for x in (25.5, 27.5, 33.5, 37):
    bed(x, -76.6, 0, x != 37)
for x in (27.5, 32):
    bed(x, -63.6, 90, False)
# the cabinet by bed 7's intercom: the tray stands on it until it goes over
L.solid((36.375, F, -76.6), (.25, .9, .45))
mach("bedside_cabinet", 36.25, -76.6)
mach("instrument_tray", 36.13, -76.5, 12, y=.9, when="!flag:c3_tray")
mach("dropped_tray", 36.1, -75.7, 20, when="flag:c3_tray")
for x in (28.2, 34.3):
    L.solid((x, F, -77.65), (.5, .9, .45))
    mach("bedside_cabinet", x, -77.65)
for x, z in ((24.85, -77.2), (28.15, -76.7), (34.2, -76.7)):
    mach("iv_stand", x, z, 30)
L.solid((26.5, F, -76.8), (.2, 1.75, 1.5))
mach("privacy_screen", 26.5, -76.8, 90)
L.solid((38.75, F, -74.6), (.4, 1.75, .9))
mach("instrument_cabinet", 38.76, -74.6, -90)
L.solid((36.3, F, -64.5), (.7, 1.0, .8))
mach("wheelchair", 36.3, -64.5, 25)
mach("restraint_tape", 29.6, -77.93, when="!flag:c3_iso_open")
L.prop("props/stool", (31.5, F, -76), 30, solid=(.4, .7, .4))
L.prop("luggage/teddy", (27.4, F + .6, -63.6), 30)
L.prop("luggage/child_drawing", (26.6, F, -76), 60)
L.prop("setpieces/ward_curtain_bay", (22.5, F, -74.2), 0)
for x in (26, 29, 34):
    L.prop("setpieces/ward_curtain_bay", (x, F, -65.2), 0)
L.lamp((25.2, F + 3.0, -69.6), WARM, 26, 7, aim=(24.4, F + 1.2, -74.2), cone=[30, 54], radius=.12)
# pools over the beds, dark between them; the lamp over the plant door leads on
L.ceiling(24, F + 3.35, -65, 0, color=MINT, power=5, range=6, flicker=.3)
L.ceiling(31.5, F + 3.35, -76, 90, color=MINT, power=3, range=6)
for x, color, power in ((25.5, WARM, 46), (33.5, MINT, 26), (36.6, WARM, 26)):
    L.lamp((x, F + 3.2, -75.6), color, power, 5.5, aim=(x, F, -76.7), cone=[18, 40], radius=.15, shadow=1, fog=.5)
L.emit("fog", (30, F + .2, -70), rate=.5, size=3)
L.prop("props/wall_lamp", (38.95, F + 2.75, -70), -90)
# cold light through the ward's window and the tube's
L.lamp((13.5, F + 6.0, -68.0), COLD, 420, 24, aim=(27, F, -70), cone=[18, 34], radius=.8, shadow=2, fog=.5)
L.lamp((17.5, F + 4.6, -56), COLD, 170, 14, aim=(23.6, F, -56), cone=[24, 40], radius=.4, shadow=2, fog=.7)
L.lamp((38.4, F + 2.7, -70), WARM, 34, 8, aim=(37.2, F, -70), cone=[40, 66], radius=.07, shadow=1)
L.lamp((21.4, F + 2.2, -74), WARM, 4, 5, radius=.07)
L.sign("OXYGEN PLANT", (38.97, F + 2.95, -70), -90, .16)
L.door("plant_door", "slide", "props/door_slide", (39.1, F, -70), 90, 1.6, 2.4, locked=True, why="It has taped the door shut. The cutter will go through it.")
mach("restraint_tape", 38.93, -70, -90, when="!flag:c3_tape_cut")
L.point("door_tape", "cut", (38.9, F + 1.2, -70), r=.3, secs=2.6)
L.board("bed_list", (25.6, F + 2.3, -77.96), 0, 24, 2, [.085, .13], text="BED 7  HOWELL S\nASLEEP  PEACEFULLY", glow=.6, color=AMBER)
mach("wall_intercom", 36, -77.99, y=1.45)
L.point("terminal", "use", (36, F + 1.45, -77.78), "Call bed 7", r=.3)
L.sign("BED 7\nINTERCOM", (36, F + 1.9, -77.97), 0, .08)
L.door("iso_door", "slide", "props/door_slide", (29.6, F, -78.1), 0, 1.3, 2.2, locked=True)
L.point("iso_release", "shoot", (38.9, F + 2.9, -77.4), r=.2)
L.solid((38.93, F + 2.8, -77.4), (.12, .2, .2), mat="red_paint")
L.sign("ISOLATION DOOR RELEASE\nOUT OF PATIENT REACH", (38.97, F + 2.45, -77.2), -90, .065, color=[1, .75, .2])
L.sound("far_pipe", (33, F + 1.4, -78.6), .7, every=7)

# ---- the isolation booth behind the glass
L.room("booth", "Isolation booth", (27, 35.2), y(0, 2.8), (-82, -78.2), "infirmary", "tile",
       [("s", 29.6, 1.3, 2.2), ("s", 33, 4.0, 1.6, dict(sill=.9, glass=True))], amb="amb_infirmary")
bed(33.6, -80.6, 90, False)
L.solid((27.5, F, -81.4), (.5, .9, .45))
mach("bedside_cabinet", 27.5, -81.4)
L.mark("howell", 33, F, -79.0, 0)
L.pickup("c3_impact_cap", "impact_cap", (27.5, F + .92, -81.4), yaw=30)
L.lamp((32.6, F + 2.6, -80), WARM, 9, 5, radius=.1, shadow=1)
L.lamp((33.9, F + 2.5, -78.5), WARM, 11, 4, aim=(33, F + 1.5, -79.1), cone=[26, 46], radius=.1, shadow=1)

# ---- oxygen plant
L.room("plant", "Oxygen plant", (39.2, 55), y(0, 5), (-78, -62.2), "plant", "grate",
       [("w", -70, 1.6, 2.4), ("n", 49, 2.0, 2.6), ("s", 41.5, 1.4, 2.3)], amb="amb_oxygen")
L.zone("plant_in", (39.6, F - .5, -77.9), (54.9, F + 4, -62.3))
# three pipes from the tanks on the south wall to the ports on the east wall, crossing on the way
for n, (src, sym, port, h) in enumerate(((44, "O", -74, 3.3), (47, "+", -68, 3.75), (50, "=", -71, 4.2))):
    L.solid((src, F, -62.7), (.8, 1.7, .8))
    mach("oxygen_tank_rack", src, -62.7, 180)
    L.solid((src, F + 1.7, -62.7), (.16, h - 1.7, .16))
    L.solid((src, F + h, (port - 62.7) / 2), (.16, .16, abs(port + 62.7) + .16))
    L.solid(((src + 54.8) / 2, F + h, port), (54.8 - src, .16, .16))
    L.sign(sym, (src, F + 1.25, -63.12), 180, .42, bold=True, color=[1, .75, .2])
mach("plant_lines", 47, -70)
for n, z in enumerate((-74, -71, -68)):
    k = n + 1
    mach("valve_wheel", 55, z, -90, y=1.35, id=f"valve_box_{k}", moves=[dict(node="wheel", by=f"valve_{k}_turn", turn=[0, 0, -160])])
    L.point(f"valve_{k}", "use", (54.55, F + 1.35, z), "Turn port selector", r=.32)
    L.board(f"port_{k}", (54.96, F + 2.2, z), -90, 1, 1, [.3, .42], text="+", glow=.9, color=AMBER)
    L.sign(f"PORT {k}", (54.97, F + 1.85, z), -90, .08)
L.prop("props/o2_station", (54.4, F, -65.5), -90, id="line_gauge", solid=(.3, 1.2, .3),
       moves=[dict(node="needle", by="pressure", turn=[0, 0, -220]), dict(node="needle.001", by="pressure", turn=[0, 0, -220])])
L.board("gauge", (54.96, F + 2.0, -65.5), -90, 16, 1, [.1, .15], text="LINE  1 OF 3", glow=.8, color=AMBER)
L.sign("MATCH EACH PORT TO ITS LINE", (54.97, F + 2.7, -71), -90, .12)
L.point("air_station_plant", "use", (54.2, F + 1.1, -65.5), "Fill air", r=.3)
# the cradle test stand
cradle("cradle_demo", "demo", 45, -73.5)
L.sign("CRADLE TEST STAND\nWARMTH HELD 14 SECONDS SECURES\nTHEATRE DOOR RELEASES ON A PASS", (44.6, F + 2.3, -77.97), 0, .11, color=[1, .75, .2])
L.solid((39.85, F, -75.5), (.5, .9, 2.0))
mach("workbench", 39.68, -75.5, 90)
L.pickup("c3_long_burn", "long_burn", (39.9, F + .92, -75.2), yaw=40, when="c3_line")
L.pickup("c3_flares_plant", "flare", (39.9, F + .92, -76.1), count=3)
L.pickup("c3_rec_fitter", "recording:plant_fitter", (51.5, F + .52, -77.5), yaw=-20)
L.prop("props/tool_chest", (51.5, F, -77.5), 0, solid=(.9, .5, .5))
L.prop("props/stool", (52.8, F, -76.4), 70, solid=(.4, .7, .4))
L.prop("props/supply_cabinet", (52.5, F, -62.65), 180, solid=(.8, 1.8, .4))
L.point("supply_plant", "use", (52.5, F + 1.2, -63.0), "Take supplies", r=.4)
L.solid((50.9, F, -76.0), (1.1, 1.9, 1.7))
mach("compressor", 50.9, -76.0, -90, moves=[dict(node="flywheel", by="pressure", turn=[0, 0, 1080])])
mach("tool_wall", 41.4, -77.99)
L.solid((39.46, F, -64.6), (.5, 1.9, 2.0))
mach("parts_shelf", 39.46, -64.6, 90)
L.ceiling(44, F + 4.9, -71, 0, power=34, range=10, shadow=1)
L.ceiling(52, F + 4.9, -68, 90, power=18, range=9)
L.lamp((49.6, F + 4.6, -74.2), WARM, 55, 8, aim=(51, F + .8, -76.2), cone=[20, 38], radius=.2, shadow=1, fog=.5)
L.lamp((47, F + 3.4, -65.2), AMBER, 20, 6, aim=(47, F + .9, -62.8), cone=[36, 58], radius=.15, fog=.3)
L.lamp((40.0, F + 1.75, -75.9), WARM, 4, 3.5, radius=.08)
L.lamp((53.6, F + 3.0, -71), WARM, 30, 8, aim=(55, F + 1.5, -71), cone=[40, 62], radius=.2, shadow=1)
L.lamp((49, F + 3.1, -77.4), WARM, 8, 6, radius=.07)
L.prop("props/wall_lamp", (49, F + 3.1, -77.95), 0)
L.lamp((47, F + 4.2, -65), COLD, 26, 10, aim=(47, F, -64), cone=[30, 52], radius=.3, fog=.6)
L.emit("steam", (50.4, F + 1.7, -62.9), (0, 1, -.3), rate=.5)
L.sound("pump_loop", (47, F + .5, -62.7), .7)
L.sign("SURGICAL THEATRE", (49, F + 2.9, -77.97), 0, .15)
L.door("rotunda_door", "slide", "props/door_slide", (49, F, -78.1), 0, 2.0, 2.6, locked=True)
# the Orderly's rail: slung under the tank pipes, round past the three selectors, clear of the walls
RY, RX, RZ = F + 3.14, (47.5, 53.5), (-75, -65)
corners = [(RX[0], RZ[1]), (RX[1], RZ[1]), (RX[1], RZ[0]), (RX[0], RZ[0])]
L.d["paths"]["plant_pipe"] = [r3((x, RY, z)) for x, z in corners]
for (ax, az), (bx, bz) in zip(corners, corners[1:] + corners[:1]):
    L.solid(((ax + bx) / 2, RY, (az + bz) / 2), (abs(bx - ax) + .06, .06, abs(bz - az) + .06), mat="dark_steel")
for x, z in corners + [(50.5, -65), (50.5, -75), (47.5, -70), (53.5, -69.5), (53.5, -72.5)]:
    L.solid((x, RY + .06, z), (.04, F + 5 - RY - .06, .04), mat="dark_steel")
# it sleeps where the ward door looks straight at it, one lamp on it, ticking to itself
L.mark("orderly_berth", 47.5, F, -69.5, 0)
L.lamp((45.6, F + 3.9, -69.5), WARM, 32, 6, aim=(47.5, F + 3.0, -69.5), cone=[20, 38], radius=.08, shadow=1, fog=.4)
L.sound("orderly_listen", (47.5, F + 2.7, -69.5), .5, every=6, when="plant_asleep")

# ---- the way round: linen passage back to the lock
L.room("sluice", "Sluice", (40, 43), y(0, 2.8), (-62, -49.6), "service", "metal",
       [("n", 41.5, 1.4, 2.3), ("s", 41.5, 1.4, 2.3)], amb="amb_workshop")
L.room("linen", "Linen passage", (27.2, 43), y(0, 2.8), (-49.4, -46), "service", "metal",
       [("n", 41.5, 1.4, 2.3), ("w", -47.7, 1.4, 2.3)], amb="amb_workshop")
L.ceiling(41.5, F + 2.75, -56, 90, power=7, range=8, flicker=.5)
L.ceiling(33, F + 2.75, -47.7, 0, power=7, range=8)
L.solid((36, F, -46.4), (2.1, .9, .7))
mach("hospital_bed", 36, -46.47, 90)
L.point("short_release", "use", (27.35, F + 1.3, -46.6), "Release the gate", r=.3)
L.prop("props/wall_switch", (27.22, F + 1.3, -46.6), 90)

# ---- surgical rotunda
M = (56, F + 7, -91)
L.room("rotunda", "Surgery 03", (40, 72), y(0, 10), (-97, -78.2), "rotunda", "wet",
       [("s", 49, 2.0, 2.6), ("s", 62, 1.8, 2.4), ("e", -87, 2.0, 2.4),
        ("n", 56, 16, 2.6, dict(sill=.9, glass=True)), ("w", -87.5, 14, 7, dict(sill=1.0, glass=True))], amb="amb_rotunda")
L.zone("rotunda_in", (40, F - .5, -96.9), (72, F + 4, -79.6))
L.mark("matron", M[0], M[1], M[2], 0)
cradle("cradle_a", "a", 54.88, -89.98, -38)
cradle("cradle_b", "b", 60.6, -84.4, 0, [dict(by="trolley_b", shift=[0, 0, -7.6])])
for x in (59.85, 61.35):
    L.solid((x, F, -88.2), (.09, .05, 11.0), mat="dark_steel")
for x in (-.65, .65):
    a, b = local(x, 0, 2.4, (54.88, -89.98), -38), local(x, 0, -2.4, (54.88, -89.98), -38)
    L.solid(((a[0] + b[0]) / 2, F, (a[2] + b[2]) / 2), (.09, .04, 4.8), -38, mat="dark_steel")
# the screen swings from her side to stand across the sight of the far half
S0, S1, Y0, Y1 = (58.3, -89.06), (58.6, -92.4), -27, 40
dx, dz = S1[0] - S0[0], S1[1] - S0[1]
c, s = math.cos(math.radians(Y0)), math.sin(math.radians(Y0))
L.prop(SCREEN, (S0[0], F, S0[1]), Y0, solid=(1.3, 2.4, .16), id="screen",
       moves=[dict(by="screen_across", shift=r3([dx * c - dz * s, 0, dx * s + dz * c]), turn=[0, Y1 - Y0, 0])])
# what the screen strikes when it swings: the theatre's own purge valve, which only this room has
mach("valve_post", 59.4, -93.05, 40, solid=(.3, 1.0, .3))
L.sign("THEATRE PURGE\nOPENS TO SPACE   KEEP CLEAR", (59.52, F + .62, -92.9), 40, .05, color=[1, .3, .2])
for dy, d in ((1.0, (-.3, 1, .2)), (.8, (.6, .5, .6))):
    L.emit("steam", (59.4, F + dy, -93.05), dir=d, rate=2.2, size=1.6, when="flag:c3_purging")
# latch and feeds
L.point("latch_a", "pin", (55.83, F + 1.39, -89.92), r=.19, holds="arm_a", off=True)
feed_a = local(-.25, .97, -1.5, (54.88, -89.98), -38)
L.point("feed_a", "cut", feed_a, r=.3, secs=2.4, off=True)
feed_b = (60.35, F + .97, -85.9)
L.point("feed_b", "cut", feed_b, r=.3, secs=2.4, off=True, on="cradle_b")
# the winch that draws the second cradle up its track
# turned to face the way Jo comes to it, so the ringed socket is in sight
L.solid((64, F, -83), (.3, .9, .3))
mach("lever_post", 64, -83, 180, id="winch_box", moves=[dict(node="lever", by="winch", turn=[50, 0, 0])])
L.point("winch", "use", (64, F + 1.2, -83), "Throw winch", r=.32, off=True)
L.point("winch_pin", "pin", (64, F + .85, -83.17), r=.17, holds="winch")
mach("sign_stand", 64.85, -83, 180)
L.sign("CRADLE WINCH\nRUNS UNDER PRESSURE ONLY", (64.85, F + .62, -83.012), 180, .045)
# pressure valve, behind where the screen comes to stand
L.solid((66, F, -96.6), (.6, 1.0, .5))
mach("valve_post", 66, -96.6, moves=[dict(node="wheel", by="flag:c3_air_back", turn=[0, 0, -220])])
L.prop("props/o2_station", (66.7, F, -96.6), 0, id="hall_gauge", solid=(.3, 1.2, .3),
       moves=[dict(node="needle", by="hall_needle", turn=[0, 0, 220]), dict(node="needle.001", by="hall_needle", turn=[0, 0, 220])])
L.point("air_valve", "use", (66, F + 1.2, -96.3), "Open the pressure valve", r=.35, secs=3.0, off=True)
L.sign("THEATRE PRESSURE\nHAND VALVE", (66, F + 2.2, -96.97), 0, .13, color=[1, .75, .2])
L.lamp((66, F + 2.8, -96.2), AMBER, 8, 6, radius=.07)
L.board("hall_gauge_text", (40.04, F + 2.4, -80.5), 90, 18, 1, [.12, .18], text="THEATRE  101 KPA", glow=.8, color=AMBER)
L.board("hall_gauge_east", (71.96, F + 3.3, -83.5), -90, 18, 1, [.12, .18], text="THEATRE  101 KPA", glow=.8, color=AMBER)
for k in range(8):
    L.prop("setpieces/gallery_ring_segment", (42 + 4 * k, F + 5.2, -96.98), 0)
    L.prop("setpieces/gallery_ring_segment", (42 + 4 * k, F + 5.2, -78.22), 180)
    if k % 2:
        for z, s in ((-96, 1), (-79.2, -1)):
            L.lamp((42 + 4 * k, F + 4.7, z), MINT, 6, 6, aim=(42 + 4 * k, F, z), cone=[40, 66], radius=.1)
L.sign("+\nSURGERY 03", (71.97, F + 5.0, -90.6), -90, 1.0, bold=True, color=[.75, .12, .08])
L.sign("AIR LOCK", (62, F + 2.75, -78.23), 180, .18)
# high on the north wall over the gallery, one bay each between the ribs: the theatre's number, and who watches in it
L.sign("+\nSURGERY 03", (69.85, F + 8.3, -96.96), 0, .9, bold=True, color=[.75, .12, .08])
L.lamp((69.3, F + 9.3, -94.6), WARM, 16, 5, aim=(69.85, F + 7.9, -96.96), cone=[30, 50], radius=.06)
L.board("face", (66, F + 8.1, -96.9), 0, 40, 28, [.082, .082], portrait=True, glow=.2)
for x in (42.5, 46, 49.5, 69.5):
    bed(x, -94.5, 0, False)
for x, z in ((43, -82), (69, -92)):
    bed(x, z, 90, False)
for x, z in ((44.2, -93.6), (48.0, -93.6), (44.4, -82.9), (70.8, -93.4)):
    mach("iv_stand", x, z, 60)
for x, z in ((40.9, -84.6), (71.1, -94.6)):
    L.solid((x, F, z), (.3, 1.75, 1.6))
    mach("privacy_screen", x, z, 90)
L.solid((41.0, F, -95.6), (.7, 1.0, .8))
mach("wheelchair", 41.0, -95.6, 140)
# the bays stand in their own small pools
for x, z in ((46, -94.5), (43, -82), (69.5, -93.5)):
    L.lamp((x, F + 3.8, z + .8), WARM, 16, 7, aim=(x, F, z), cone=[24, 46], radius=.2, fog=.4)
L.lamp((56, F + 8.5, -86), WARM, 110, 16, aim=(55.5, F, -89.5), cone=[24, 44], radius=.4, shadow=2, fog=.6)
L.lamp((35, F + 9, -88), COLD, 420, 34, aim=(57, F, -88), cone=[24, 40], radius=1.2, shadow=2, fog=.7)
L.lamp((70.2, F + 4.4, -92.5), MINT, 9, 9, radius=.2)
L.lamp((69.6, F + 6.6, -89.4), WARM, 16, 5, aim=(71.97, F + 5.0, -90.6), cone=[26, 46], radius=.06)
L.lamp((44, F + 4, -82), MINT, 9, 12, radius=.2)
L.lamp((62, F + 2.9, -79), AMBER, 10, 6, radius=.07)
L.lamp((55, F + 3, -82), RED, 40, 18, radius=.1, group="c3_vent")
L.lamp((56, F + 6.4, -92.4), RED, 30, 9, radius=.1, group="c3_sedate")
L.lamp((71.4, F + 2.8, -87), WARM, 16, 9, radius=.08, group="c3_exit")
L.prop("props/wall_lamp", (71.95, F + 2.8, -87), -90)
L.emit("fog", (50, F + .4, -90), rate=.8, size=4)
L.emit("fog", (64, F + .4, -85), rate=.8, size=3)
# a low drift off the floor round the cradle, faint and wide
for x, z in ((55.4, -88.4), (57.2, -90.4)):
    L.emit("fog", (x, F + .1, z), rate=.35, size=2.8)
L.emit("steam", (71.5, F + .2, -81), (-1, .5, 0), rate=.4)
L.prop("props/supply_cabinet", (40.5, F, -90), 90, solid=(.8, 1.8, .4))
L.point("supply_rotunda", "use", (40.85, F + 1.2, -90), "Take supplies", r=.4)

# ---- behind the glass: the sleepers
L.room("sleepers", "Recovery bays", (47, 65), y(0, 3), (-99.8, -97.2), "infirmary", "tile",
       [("s", 56, 16, 2.6, dict(sill=.9, glass=True))], amb="amb_infirmary")
for n, x in enumerate((49.5, 53, 56.5, 60, 63)):
    bed(x, -98.6, 90, False)
    L.mark(f"sleeper_{n + 1}", x, F + .6, -98.6, 90)
    L.lamp((x, F + 2.6, -98.3), WARM, 5, 4, radius=.08, group="c3_sleepers")
L.lamp((56, F + 2.8, -98), MINT, 4, 8, radius=.2)
L.mark("waker_glass", 56.5, F, -97.62, 0)

# ---- the air lock off the theatre
L.room("lockbay", "Theatre air lock", (59.6, 64.4), y(0, 2.8), (-78, -74), "infirmary", "tile", [("n", 62, 1.8, 2.4)], amb="amb_infirmary")
L.door("lockbay_door", "slide", "props/door_slide", (62, F, -78.1), 0, 1.8, 2.4, auto=True)
L.ceiling(62, F + 2.75, -76, 0, power=9, range=6)
L.prop("props/o2_station", (60.0, F, -76.6), 90, solid=(.3, 1.2, .3))
L.point("air_station_lockbay", "use", (60.15, F + 1.1, -76.6), "Fill air", r=.3)
L.prop("props/supply_cabinet", (63.95, F, -75.6), -90, solid=(.8, 1.8, .4))
L.point("supply_lockbay", "use", (63.6, F + 1.2, -75.6), "Take supplies", r=.4)
L.pickup("c3_medkit", "medkit", (61, F + .03, -74.4), yaw=20)

# ---- the way on
L.room("exit", "Theatre gallery", (72.2, 76), y(0, 2.8), (-89, -85), "service", "metal", [("w", -87, 2.0, 2.4)], amb="amb_workshop")
L.zone("exit", (73.2, F - .5, -89), (76, F + 3, -85))
L.door("exit_door", "slide", "props/door_slide", (72.1, F, -87), 90, 2.0, 2.4, locked=True)
L.lamp((75, F + 2.6, -87), WARM, 10, 6, radius=.2)
L.sign("MUSTER DECKS", (75.97, F + 2.0, -87), -90, .18)
L.sign("STORES CAR\nDOWN AND AFT TO LAUNDRY", (75.97, F + 1.72, -87), -90, .09)

# ---- the rest of the things left behind
L.pickup("c3_rec_nurse", "recording:ward_round", (36.36, F + .92, -76.7), yaw=10)
L.pickup("c3_chart", "note:bed_chart", (31.5, F + .78, -76), yaw=60)
L.pickup("c3_ward_bolts", "bolt", (22, F + .03, -68), count=5)
L.prop("props/lever_box", (54.95, F + .95, -76), -90, id="line_lever_box", moves=[dict(node="lever", by="line_lever", turn=[50, 0, 0])])
L.point("line_lever", "use", (54.55, F + 1.35, -76), "Test the line", r=.3, off=True)
L.sign("TEST THE LINE", (54.97, F + 1.85, -76), -90, .1, color=[1, .75, .2])
L.save()
