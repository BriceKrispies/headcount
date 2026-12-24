"""Chapter 4: laundry overlook, stair, cabin corridor, wayfinding hall, bridge lobby, lifeboat gallery, muster station. North is -Z."""
from lv import *

L = Level("ch4", "Muster", 4)
F, UP = 8, 13  # hall floor and laundry floor


def put(model, x, z, yaw=0, solid=None, y=F, **kw):
    """A piece from furnishings.py; solid is its collider (width, height, depth) before the yaw."""
    L.prop("furniture/" + model, (x, y, z), yaw, solid=solid, **kw)


def fern(x, z, yaw=0, y=F):
    put("planter_low", x, z, yaw, solid=(.7, .6, .7), y=y)


POSTERS = ("furniture/wall_panel_poster", "setpieces/poster_b", "setpieces/poster_c", "setpieces/poster_d", "setpieces/poster_e")
hung = [0]


def poster(x, y, z, yaw):
    """The line's posters, taken in turn so that no two neighbours are alike."""
    L.prop(POSTERS[hung[0] % 5], (x, y, z), yaw)
    hung[0] += 1


def notices(x, y, z, yaw):
    put("notice_board", x, z, yaw, y=y)


def lantern(x, z, yaw=0, y=F):
    put("paper_lantern", x, z, yaw, y=y)
    L.lamp((x, y + .3, z), [1, .55, .22], 1.2, 2.5, radius=.1)


def partition(x0, x1, z):
    """A run of lane divider: one collider, filled edge to edge with bays of 2.0, 2.2 and 2.4 m."""
    L.solid(((x0 + x1) / 2, F, z), (x1 - x0, 1.4, .2))
    units = round((x1 - x0) * 5)  # fifths of a metre: bays are 10, 11 or 12 of them
    n = -(-units // 12)
    x = x0
    for i in range(n):
        u = units // n + (i < units % n)
        put("lane_partition_" + {10: "2m", 11: "2m2", 12: "2m4"}[u], x + u / 10, z)
        x += u / 5


# ---- lift down from the infirmary deck
L.room("lift4", "Service lift", (20, 23.8), (UP, 15.8), (-32.6, -29.4), "lift", "metal", [("e", -31, 2.2, 2.4)], amb="lift_loop")
L.mark("start", 21.4, UP, -31, 90)
L.sign("STORES CAR\nLAUNDRY   MUSTER DECKS", (21.9, UP + 1.9, -29.43), 180, .1)
L.lamp((21.6, 15.5, -31), WARM, 8, 5, radius=.2)

# ---- the laundry and its overlook
L.room("laundry", "Laundry overlook", (24, 40), (UP, 17), (-36, -24), "workshop", "tile",
       [("w", -31, 2.2, 2.4), ("e", -31, 1.6, 2.3), ("s", 32, 14, 3.4)], amb="amb_workshop")
L.zone("overlook", (24, UP - .5, -28), (40, 16, -24))
L.mark("overlook", 32, UP, -25.2, 0)
L.rail((25, -24.25), (39, -24.25), y=UP)
for x in (27, 31, 35):
    for dx in (-.6, .6):
        put("washing_machine", x + dx, -35.2, 0, solid=(1.2, 1.1, 1.0), y=UP)
put("folding_table", 29.5, -30.8, 0, solid=(2.6, .9, 1.1), y=UP)
put("laundry_boiler", 37.6, -34, 0, solid=(1.4, 1.9, 1.4), y=UP)
put("laundry_line_4m", 35, -28.4, y=UP)
for x in (33.6, 36.4):
    L.solid((x, UP + 1.0, -28.4), (1.6, 1.5, .06))
L.solid((35, UP + 2.5, -28.4), (5.0, .03, .03))
put("laundry_line_4m", 27.2, -33.0, 4, y=UP)
for x, z, yaw in ((33.1, -33.6, 20), (38.9, -32.4, 140), (25.0, -33.9, 250)):
    put("laundry_basket", x, z, yaw, solid=(.6, .6, .6), y=UP)
notices(30.6, UP + 2.1, -35.97, 0)
poster(33.6, UP + 2.1, -35.97, 0)
L.prop("props/trolley", (26.2, UP, -27), 20, solid=(1.6, 1.0, .9))
L.prop("luggage/duffel", (28.0, UP, -27.6), 55)
L.prop("luggage/teddy", (30.2, UP + .9, -30.6), -30)
L.pickup("c4_bypass", "bypass", (29.0, UP + .92, -30.6), yaw=40)
L.pickup("c4_note_fire", "note:c4_fire_order", (30.0, UP + .92, -30.9), yaw=-15)
L.pickup("c4_rec_purser", "recording:c4_purser", (27.0, UP + 1.12, -35.0), yaw=30)
L.pickup("c4_flares", "flare", (31.0, UP + 1.12, -35.0), count=3)
L.prop("props/supply_cabinet", (39.6, UP, -27), -90, solid=(.8, 1.8, .4))
L.point("supply_laundry", "use", (39.3, UP + 1.2, -27), "Take supplies", r=.4)
L.sign("BOARDING HALL BELOW", (32, 16.7, -24.05), 180, .2)
L.sign("STAIRS", (39.96, UP + 2.5, -31), -90, .16)
L.ceiling(27, 16.9, -30, 0, power=18, range=8, shadow=1)
L.ceiling(36, 16.9, -31, 0, power=16, range=8, flicker=.2)
L.lamp((38.7, 15.8, -31), WARM, 7, 6, radius=.07, shadow=1)
L.lamp((32, 16.5, -25), WARM, 20, 9, aim=(32, F, -17), cone=[40, 62], radius=.3, fog=.5)
L.emit("steam", (37.6, UP + 1.9, -34), rate=.3)

# ---- the stair down
L.room("stair", "Laundry stair", (40.2, 53), (F, 17), (-32.6, -29.4), "service", "metal",
       [("w", -31, 1.6, 2.3, dict(sill=5)), ("s", 51.6, 2.0, 2.4)], amb="amb_workshop")
L.solid((41.45, UP - .2, -31), (3.1, .2, 3.2), mat="service_grate")
L.ramp((50, F, -31), (43, UP, -31), 3.2)
L.ceiling(42, 16.9, -31, 90, power=10, range=8)
L.lamp((51.8, 10.6, -31), WARM, 9, 7, radius=.08, shadow=1)

# ---- cabin corridor and three cabins
L.room("corridor", "Passenger cabins", (41, 69.8), (F, 11), (-29.2, -24), "cabin", "carpet",
       [("n", 51.6, 2.0, 2.4), ("n", 57.6, .8, .6, dict(sill=1.35)), ("n", 56, 1.2, 2.2), ("n", 61.3, 1.2, 2.2), ("n", 63.2, .8, .6, dict(sill=1.35)), ("n", 67.6, 1.2, 2.2),
        ("s", 49, 1.8, 2.4), ("e", -26.6, 2.4, 2.6)], amb="amb_cabins")
L.zone("corridor", (53, F - .5, -29.2), (69.8, 11, -24))
L.zone("usher4_range", (53.5, F - .5, -29), (69.4, 11, -24.2))
L.mark("usher4_start", 64.0, F, -26.6, -90)
# the shutter to the lifeboats is wound up by hand, under the one lamp still lit
L.zone("usher4_lit", (66.2, F - .4, -29), (69.6, F + 2.5, -24.2))
L.lamp((68.6, 10.7, -25.4), WARM, 26, 6, aim=(68.8, F, -25.0), cone=[30, 50], radius=.12, shadow=1, fog=.6)
L.prop("props/lever_box", (69.72, F + 1.0, -24.75), -90, id="shutter_crank", moves=[dict(node="lever", by="gallery4_wind", turn=[-60, 0, 0])])
L.point("gallery4_crank", "use", (69.5, F + 1.3, -24.75), "Hold to wind the shutter", r=.34, off=True, secs=3.5)
L.sign("SHUTTER   BY HAND", (69.76, F + 1.9, -24.75), -90, .1, color=[1, .75, .2])
L.d["paths"]["orderly4"] = [r3(p) for p in ((54.5, 10.7, -25), (68.5, 10.7, -25), (68.5, 10.7, -28.2), (54.5, 10.7, -28.2))]
for x in (46, 53.5, 59, 65):
    L.ceiling(x, 10.95, -26.6, 90, power=9, range=7, group="c4_cabins")
for x in (55, 66):
    L.lamp((x, 10.7, -26.6), RED, 6, 8, radius=.06, group="c4_red")
L.lamp((49, 10.6, -25.1), WARM, 5, 5, radius=.06, shadow=1)
L.prop("luggage/case_a", (44, F, -28.6), 30)
L.prop("luggage/red_shoe", (58.6, F, -24.8), 70)
L.prop("luggage/child_drawing", (64.6, F, -28.7), 10)
L.prop("luggage/duffel", (65.4, F, -24.6), 100)
for x in (46.1, 54.35, 60.5, 66.7):
    poster(x, F + 1.6, -24.03, 180)
L.sign("BOARDING HALL", (49, 10.65, -24.04), 180, .18)
L.sign("C12", (56, 10.5, -29.16), 0, .14)
L.sign("C14  ELECTRICIAN", (61.3, 10.5, -29.16), 0, .11)
L.sign("C16", (67.6, 10.5, -29.16), 0, .14)
L.sign("DOOR RELEASE\nINSIDE", (62.2, 9.9, -29.16), 0, .055)
L.sign("MUSTER STATION  >", (69.76, 10.7, -26.6), -90, .14)
L.prop("props/supply_cabinet", (43, F, -24.35), 180, solid=(.8, 1.8, .4))
L.point("supply_cabins", "use", (43, F + 1.2, -24.6), "Take supplies", r=.4)
L.door("hall_door", "slide", "props/door_slide", (49, F, -23.9), 0, 1.8, 2.4)
L.door("gallery4_door", "shutter", "props/door_slide", (69.9, F, -26.6), 90, 2.4, 2.6, locked=True)

for rid, name, x, door, extra in (("cabin_a", "Cabin C12", (54, 58.4), 56, [("s", 57.6, .8, .6, dict(sill=1.35))]), ("cabin_b", "Cabin C14", (58.6, 64.4), 61.3, [("s", 63.2, .8, .6, dict(sill=1.35))]),
                                  ("cabin_c", "Cabin C16", (64.6, 69.8), 67.6, [])):
    L.room(rid, name, x, (F, 10.6), (-34, -29.4), "cabin", "carpet", [("s", door, 1.2, 2.2)] + extra, amb="amb_cabins")
    L.door(rid + "_door", "hinge", "props/door_service", (door, F, -29.3), 0, 1.2, 2.2, locked=rid != "cabin_c", why={"cabin_a": "Barred from inside. The pin shows through the vent: a job for a return spool."}.get(rid, ""))
    put("cabin_berth", x[0] + 1.1, -33.4, 0, solid=(2.0, .5, 1.0))
    L.lamp(((x[0] + x[1]) / 2, 10.3, -32), WARM, 4, 5, radius=.08, shadow=1)
L.prop("props/desk_lamp", (54.88, F + .76, -30.72), 60)
put("cabin_desk", 55.0, -31.0, 90, solid=(.9, .76, .6))
L.pickup("c4_rec_ruth", "recording:c4_ruth", (55.05, F + .78, -31.0), yaw=20)
put("cabin_table", 63.6, -33.4, 0, solid=(1.2, .76, .8))
L.pickup("c4_grip", "insulated_grip", (63.4, F + .78, -33.3), yaw=60)
L.point("c14_release", "shoot", (63.2, F + 1.65, -33.94), r=.18)
L.prop("props/wall_switch", (63.2, F + 1.65, -33.95), 0)
L.lamp((63.2, F + 2.2, -33.3), AMBER, 3, 3, radius=.04)
L.pickup("c4_medkit", "medkit", (66.0, F + .52, -33.4))
L.prop("luggage/case_open", (67.2, F, -33.3), 130)
# C12: the bar's pin, in sight through the vent and out of reach
L.sign("DOOR BAR INSIDE", (57.6, F + 1.12, -29.16), 0, .055, glow=.25)
L.point("c12_bar", "use", (57.6, F + 1.65, -33.9), "", r=.05, off=True)
L.solid((57.6, F + 1.56, -33.94), (.62, .06, .06), mat="brass")
L.solid((57.6, F + 1.5, -33.97), (.14, .3, .05), mat="dark_steel")
L.lamp((57.6, F + 2.2, -33.3), AMBER, 3, 3, radius=.04)
L.pickup("c4_c12_bolts", "bolt", (55.1, F + .78, -31.35), count=4)
# C16: the emergency locker, whose sensor is up by the ceiling
L.solid((69.35, F, -31.2), (.8, .95, 1.0), mat="")
L.prop("setpieces/emergency_locker_bench", (69.35, F, -31.2), -90, id="c16_locker", moves=[dict(node="lid", by="flag:c4_locker_open", turn=[-70, 0, 0])])
L.solid((69.74, F + 2.12, -31.2), (.1, .3, .36), mat="red_paint")
L.solid((69.67, F + 2.2, -31.2), (.05, .14, .2), mat="ink_black")
L.point("c16_sensor", "use", (69.62, F + 2.27, -31.2), "", r=.05, off=True)
L.sign("EMERGENCY STORES\nOPEN WHILE HEAT STAYS ON THE SENSOR", (69.76, F + 1.75, -31.2), -90, .07, color=[1, .75, .2], glow=.12)
L.lamp((69.2, F + 2.4, -31.2), AMBER, 1.2, 2.5, radius=.05)
L.pickup("c4_locker_med", "medkit", (69.3, F + .97, -31.5), when="c4_locker_open", yaw=-80)
L.pickup("c4_locker_flares", "flare", (69.3, F + .97, -30.95), when="c4_locker_open", count=4)

# ---- wayfinding hall
L.room("hall", "Boarding hall", (24, 56), (F, 17), (-23.8, -2), "gate", "tile",
       [("n", 32, 14, 3.4, dict(sill=5)), ("n", 49, 1.8, 2.4), ("e", -20.7, 1.8, 2.4), ("e", -13.8, 3.0, 2.6), ("e", -5, 1.8, 2.4), ("s", 39, 22, 4.0, dict(sill=3.5, glass=True))], amb="amb_arrivals", look=dict(planet_dir=[.12, .3, .94], sun_dir=[-.75, .35, -.45], planet_size=.42))
L.lamp((39, 19, 7), COLD, 420, 34, aim=(38, F, -14), cone=[30, 48], radius=.8, shadow=2, fog=.4)
L.zone("hall", (24, F - .5, -23.8), (56, 12, -2))
# partitions between the three lanes, with the two fire doors and the open archways
for x0, x1 in ((24, 33.2), (34.8, 43.2), (45.0, 49.6), (51.4, 56)):
    partition(x0, x1, -17.5)
for x0, x1 in ((24, 39.2), (40.8, 49.6), (51.4, 56)):
    partition(x0, x1, -10.1)
# the open archways are the crew's: passengers go where the drums and doors send them
for k, (x, z) in enumerate(((44.1, -17.5), (50.5, -17.5), (50.5, -10.1))):
    L.door(f"crew_gate_{k}", "slide", "props/crew_gate", (x, F, z), 0, 1.8, 1.14, auto=True)
L.door("cross_a", "slide", "props/door_slide", (34, F, -17.5), 0, 1.6, 2.2, locked=True)
L.door("cross_b", "slide", "props/door_slide", (40, F, -10.1), 0, 1.6, 2.2, locked=True)
for lid, x, z in (("cross_a_lever", 35.6, -16.8), ("cross_b_lever", 41.6, -9.4)):
    put("lever_post", x, z, 0, solid=(.4, .9, .4))
    L.prop("props/lever_box", (x, F + .9, z), 0, id=lid + "_box", moves=[dict(node="lever", by=lid, turn=[50, 0, 0])])
    L.point(lid, "use", (x, F + 1.3, z), "Throw fire door lever", r=.32)
    L.lamp((x, F + 2.6, z), AMBER, 4, 4, radius=.05)
# a header plate over each door carries its number, on both sides
for no, x, z in ((1, 34, -17.5), (2, 40, -10.1)):
    L.solid((x, F + 2.3, z), (2.2, .62, .16), mat="")
    L.prop("setpieces/fire_door_header", (x, F + 2.3, z), 0)
    for dz, yaw in ((.085, 0), (-.085, 180)):
        side = 1 if yaw == 0 else -1
        L.sign(str(no), (x - .8 * side, F + 2.5, z + dz), yaw, .46, bold=True, color=[1, .75, .2], glow=.3)
        L.sign("FIRE DOOR\nONE OPEN AT A TIME", (x + .25 * side, F + 2.61, z + dz), yaw, .12, color=[1, .75, .2], glow=.3)
# the three drums: pointer arm and flap board drawn above each post
DRUMS = ((34, -20.7), (40, -14.4), (48, -14.4))
for n, (x, z) in enumerate(DRUMS, 1):
    # the mast with its turning head (node `head`); the pedestal in front of it carries the lever box
    L.solid((x, F, z), (.4, .9, .4))
    L.solid((x, F, z - .24), (.08, 2.4, .08))
    put("wayfinding_drum", x, z - .24, 0, id=f"drum{n}_mast")
    L.prop("props/lever_box", (x, F + .9, z), 0, id=f"drum{n}_box", moves=[dict(node="lever", by=f"drum{n}", turn=[50, 0, 0])])
    L.point(f"drum{n}_lever", "use", (x, F + 1.3, z), "Turn the drum", r=.3)
    for side, yaw, dz in (("", 180, -.3), ("_s", 0, -.18)):
        L.board(f"drum{n}{side}", (x, F + 2.75, z + dz), yaw, 7, 1, [.17, .26], text="", glow=.8, color=AMBER)
    L.lamp((x, F + 4.2, z + .6), WARM, 22, 7, aim=(x, F, z), cone=[30, 46], radius=.2, shadow=1, fog=.5)
    if n < 3:
        L.point(f"drum{n}_pin", "pin", (x, F + 1.14, z + .2), r=.17, holds=f"drum{n}")
L.point("drum3_socket", "bridge", (48, F + .6, -14.18), r=.17)
L.prop("props/junction_box", (48, F + .5, -14.19), 0)
L.sign("NO FEED", (48, F + .28, -14.17), 0, .07, color=[1, .3, .2])
# Each ward waits in a bay at the west end of its lane, behind a screen with a serving hatch. The call post is on the
# screen, so whoever works it looks straight in; the way round is past the screen's open end.
SCREEN = 28.6
for g, name, (z0, z1), (h0, h1), zp, bench in (("a", "WARD ONE", (-23.8, -19.9), (-23.0, -20.5), -20.2, -21.7),
                                              ("b", "WARD TWO", (-17.4, -13.2), (-16.5, -13.85), -13.55, -15.2),
                                              ("c", "GALLEY", (-10.0, -5.9), (-9.3, -6.6), -6.3, -8.6)):
    mid = (h0 + h1) / 2
    L.solid((SCREEN, F, (z0 + z1) / 2), (.16, .95, z1 - z0), mat="cream_enamel")
    for a, b in ((z0, h0), (h1, z1)):
        L.solid((SCREEN, F + .95, (a + b) / 2), (.16, 1.2, b - a), mat="cream_enamel")
    L.solid((SCREEN, F + 2.15, (z0 + z1) / 2), (.16, .28, z1 - z0), mat="cream_enamel")
    L.solid((SCREEN, F + .95, mid), (.34, .04, h1 - h0), mat="wood_walnut")
    L.sign(name, (SCREEN + .09, F + 2.235, mid), 90, .17, bold=True, color=[.03, .028, .025])
    L.solid((SCREEN + .09, F + .4, mid), (.02, .42, 2.0), mat="dark_enamel")
    for words, y, size in (("CALL POST", .57, .13), ("SPEAK AND THE WARD COMES ON", .38, .105)):
        L.sign(words, (SCREEN + .105, F + y, mid), 90, size, bold=True, color=[.93, .88, .74], glow=.22)
    L.prop("props/speaker_horn", (SCREEN + .08, F + 1.9, zp), 90)
    L.prop("props/wall_switch", (SCREEN + .08, F + 1.3, zp), 90)
    L.point(f"tell_{g}", "use", (SCREEN + .15, F + 1.3, zp), "Call them on", r=.34)
    L.lamp((SCREEN + 1.3, F + 3.3, zp), WARM, 8, 5, aim=(SCREEN, F + 1.5, zp), cone=[26, 44], radius=.1, fog=.3)
    L.bench(25.2, bench, 90, y=F)
    L.lamp((27.8, F + 3.1, mid), WARM, 22, 7, aim=(25.4, F + .8, bench), cone=[30, 50], radius=.2, fog=.3)
    L.mark(f"start_{g}", 26.6, F, mid, 90)
for g, seats in (("a", (-21.2, -22.2)), ("b", (-15.2, -16.1, -14.3)), ("c", (-8.2, -9.1))):
    for k, z in enumerate(seats):
        L.mark(f"seat_{g}{k}", 25.2, F, z, 90)
# the galley's trolley, parked by their bench, and again by them at muster
L.mark("trolley_bay", 25.4, F, -7.15, 90)
L.d["paths"]["orderly_hall"] = [r3(p) for p in ((30, 10.7, -3.6), (52, 10.7, -3.6), (52, 10.7, -8.6), (30, 10.7, -8.6))]
for x, z, sx, sz in ((41, -3.6, 22.1, .1), (41, -8.6, 22.1, .1), (30, -6.1, .1, 5.1), (52, -6.1, .1, 5.1)):
    L.solid((x, 10.7, z), (sx, .1, sz), mat="copper")
for x in range(31, 52, 4):
    for z in (-3.6, -8.6):
        L.solid((x, 10.8, z), (.04, 6.2, .04), mat="")
        L.prop("setpieces/truss_hanger", (x, 10.8, z), 0)
for x in (28.5, 37, 45):
    L.bench(x, -2.6, 180, y=F)
L.globe(31, -8.8, y=F, power=5, range=7, fog=.4, group="c4_galley")
for x, z in ((31, -22.8), (31, -16.4), (53.5, -22.8), (53.5, -3.2)):
    L.globe(x, z, y=F, power=5, range=7, fog=.4)
for x in (30, 44):
    L.ceiling(x, 16.9, -12, 0, power=24, range=13, cone=(36, 58), shadow=1 if x == 30 else 0, fog=.5)
# rings of cream glass under the high ceiling, each with its own pool on the floor
for x, z in ((37, -6), (37, -20.6), (51, -6.2)):
    g = "c4_galley" if z > -10 else ""
    put("chandelier_ring", x, z, y=17, scale=1.4, group=g)
    L.lamp((x, 15.2, z), WARM, 36, 11, aim=(x, F, z), cone=[26, 46], radius=.6, fog=.4, group=g)
L.lamp((54.6, 11.8, -13.8), WARM, 12, 10, radius=.15, fog=.8)
# the departure board, hung on rods from the ceiling and turned to the laundry overlook
L.prop("setpieces/departure_board_frame", (41, 14.175, -11), 180)
L.board("hall_departures", (41, 14.175, -11), 180, 22, 2, [.28, .5], text="MERIDIAN\nBOARDING", glow=.8, color=AMBER)
L.sign("BRIDGE LOBBY", (55.96, 11.2, -13.8), -90, .28, glow=.3)
L.sign("LINEN STORE", (55.96, 10.8, -20.7), -90, .16)
L.sign("CARD ROOM", (55.96, 10.8, -5), -90, .16)
L.sign("CABINS", (49, 10.7, -23.76), 0, .18)
L.prop("luggage/hatbox", (31, F, -3.4), 25)
L.prop("luggage/umbrella", (46, F, -22.6), 80)
L.prop("props/supply_cabinet", (25.5, F, -2.4), 180, solid=(.8, 1.8, .4))
L.point("supply_hall", "use", (25.5, F + 1.2, -2.7), "Take supplies", r=.4)
L.prop("props/pa_speaker", (55.9, 13.6, -9), -90)
# painted lines: one along the outer lanes, a double one down the middle to the bridge lobby
for name, z, x1 in (("stripe_a", -19.6, 53), ("stripe_b", -12.5, 55.6), ("stripe_b2", -12.9, 55.6), ("stripe_c", -5.6, 55.6)):
    L.d["paths"][name] = [r3((25.0, F, z)), r3((40.0, F, z)), r3((x1, F, z))]
for x, z, yaw in ((30, -3.6, 0), (37, -3.6, 0), (44.5, -3.6, 0), (53.6, -13.8, 0), (49, -21.8, 90)):
    put("carpet_runner", x, z, yaw)
for x, z, yaw in ((26.3, -2.04, 180), (30.8, -2.04, 180), (40, -2.04, 180), (53.7, -2.04, 180)):
    poster(x, F + 2.2, z, yaw)
notices(35.4, F + 2.1, -2.03, 180)
for x in (26.3, 53.7):
    poster(x, F + 2.2, -23.76, 0)
notices(44.6, F + 1.9, -23.77, 0)
for x, z, yaw in ((27.9, -23.3, 0), (55.5, -23.3, 100), (24.5, -11.2, 200), (55.5, -8.6, 300), (55.4, -2.6, 60)):
    fern(x, z, yaw)
# places the groups walk between
L.mark("n_d1", 33, F, -20.0, 90)
L.mark("n_x1", 34, F, -18.4, 0)
L.mark("n_d2", 39, F, -13.2, 90)
L.mark("n_x2s", 40, F, -9.0, 180)
L.mark("n_x2n", 40, F, -11.2, 0)
L.mark("n_d3", 47, F, -13.2, 90)

# ---- where a wrong turn ends: safe, and plainly not the bridge
L.room("linen", "Linen store", (56.2, 60.6), (F, 11), (-23.8, -17.6), "service", "metal", [("w", -20.7, 1.8, 2.4)])
L.room("cards", "Card room", (56.2, 62), (F, 11), (-8, -2), "cabin", "carpet", [("w", -5, 1.8, 2.4)])
L.ceiling(58.4, 10.95, -20.7, 0, power=8, range=6, flicker=.3)
L.ceiling(59, 10.95, -5, 0, power=9, range=6)
L.solid((60.1, F, -20.7), (.8, 2.2, 5.6))
for z in (-22.8, -21.4, -20.0, -18.6):
    put("linen_shelves", 60.1, z, -90)
put("dining_table_round", 60.4, -5, 90, solid=(1.0, .76, 1.0))
put("dining_chair", 60.4, -5.9, 0)
put("dining_chair", 60.5, -4.05, 172)
L.prop("props/stool", (59.2, F, -4.2), 0)
L.point("fetch_linen", "use", (57.3, F + 1.3, -17.68), "Lead them back", r=.34, off=True)
L.point("fetch_cards", "use", (57.3, F + 1.3, -2.08), "Lead them back", r=.34, off=True)
L.prop("props/wall_switch", (57.3, F + 1.3, -17.65), 180)
L.prop("props/wall_switch", (57.3, F + 1.3, -2.05), 180)
for g, x, z in (("a", 58.0, -22.2), ("b", 58.4, -20.4), ("c", 58.0, -19.0)):
    L.mark(f"linen_{g}", x, F, z, -90)
for g, x, z in (("a", 58.0, -6.4), ("b", 58.6, -4.6), ("c", 59.2, -3.4)):
    L.mark(f"cards_{g}", x, F, z, -90)

# ---- bridge lobby
L.room("lobby", "Bridge lobby", (56.2, 65.8), (F, 12), (-17.4, -8.2), "lounge", "wet", [("w", -13.8, 3.0, 2.6)], amb="amb_gate")
L.zone("lobby", (56.2, F - .5, -17.4), (65.8, 12, -8.2))
L.board("lobby_count", (65.7, 10.8, -12.8), -90, 16, 2, [.22, .32], text="", glow=.9, color=AMBER)
L.sign("TRANSFER BRIDGE", (65.76, 11.7, -12.8), -90, .24, glow=.4)
for z in (-16, -9.6):
    L.globe(64.8, z, y=F, power=6, range=7, fog=.5)
    L.bench(62, z, 0 if z < -12 else 180, y=F)
put("chandelier_ring", 60.6, -12.8, y=12)
L.lamp((60.6, 10.7, -12.8), WARM, 14, 7, aim=(60.6, F, -12.8), cone=[34, 58], radius=.4, fog=.4)
put("carpet_runner", 58.3, -13.8, 0)
for x, z, yaw in ((57, -16.6, 0), (57, -9.0, 140)):
    fern(x, z, yaw)
for x in (58.5, 63.4):
    poster(x, F + 2.0, -17.36, 0)
    poster(x, F + 2.0, -8.24, 180)
L.lamp((64, 11.6, -12.8), WARM, 30, 11, aim=(60, F, -12.8), cone=[40, 62], radius=.4, shadow=2, fog=.7)
for g, x, z in (("a", 62.4, -15.0), ("b", 63.2, -12.6), ("c", 62.4, -10.6)):
    L.mark(f"lobby_{g}", x, F, z, -90)

# ---- lifeboat gallery
L.room("lifeboat", "Lifeboat gallery", (70, 80), (F, 12.6), (-29.2, -12), "lounge", "rubber", look=dict(planet_dir=[.93, .12, .3], sun_dir=[-.55, .35, .75], planet_size=.66), openings=[("w", -26.6, 2.4, 2.6), ("e", -24, 6, 2.6, dict(sill=1.0, glass=True)), ("e", -16, 5, 2.6, dict(sill=1.0, glass=True)), ("s", 74, 3, 2.8)],
       amb="amb_lifeboat")
L.zone("lifeboat", (70.4, F - .5, -29.2), (80, 12, -12))
L.lamp((84, 13, -20), COLD, 120, 22, aim=(72, F, -18), cone=[34, 54], radius=.8, shadow=2, fog=.6)
L.lamp((74, 11.8, -13.7), WARM, 9, 8, radius=.15, fog=.6)
L.rail((79.4, -28.6), (79.4, -12.6), y=F)
for z in (-23, -17):
    L.bench(71.4, z, 90, y=F)
L.sign("LIFEBOATS  4 - 9\nSTOWED", (70.04, 11.2, -20), 90, .2)
L.sign("MUSTER STATION", (74, 11.4, -12.04), 180, .24)
L.prop("luggage/trunk", (78.2, F, -27.4), 20)
# the boats' round hatches in the west wall, the davits that stand ready by the windows
for z in (-19.4, -14.1):
    put("lifeboat_door", 70.0, z, 90)
for z in (-27.9, -20.4, -12.9):
    put("davit", 78.6, z, 90, solid=(.56, 2.4, .56))
lantern(72.3, -22.2, 30)
lantern(72.1, -17.4, 200)
L.mark("wait_1", 71.4, F, -17.3, 90)

# ---- manual muster station
L.room("muster", "Muster station", (68, 80), (F, 12), (-11.8, 3), "lounge", "rubber", [("n", 74, 3, 2.8), ("s", 74, 2, 2.4), ("e", -6.9, 3.4, 1.9, dict(sill=.95, glass=True))], amb="amb_gallery", look=dict(planet_dir=[.93, .12, .3], sun_dir=[-.55, .35, .75], planet_size=.66))
L.lamp((85, F + 4.5, -5.6), COLD, 160, 18, aim=(73, F, -7.2), cone=[22, 38], radius=.5, shadow=2, fog=.5)
for z in (-9.4, -3.6, .6):
    L.lamp((69.6, 11.5, z), WARM, 11, 5, aim=(68, F + 1.6, z), cone=[34, 58], radius=.1)
L.zone("muster", (68, F - .5, -10), (80, 12, 3))
L.mark("mara4", 73.4, F, -3.6, 180)
L.mark("ruth", 76.4, F, -4.6, -110)
L.mark("muster_stand", 73.4, F, -5.6, 0)
put("muster_desk", 72.2, -3.2, 0, solid=(1.4, .9, .8), group="c4_desk")
L.pickup("c4_manifest", "note:c4_manifest", (72.3, F + .92, -3.3), yaw=8)
L.point("give_radio", "use", (73.4, F + 1.2, -3.75), "Give her the radio", r=.42, off=True)
# the loudspeaker on its stand, and the muster count over the stair door
L.solid((71.25, F, -3.45), (.07, 1.6, .07), mat="dark_steel")
L.prop("props/pa_speaker", (71.25, F + 1.78, -3.5), 180)
L.board("muster_count", (74, 11.2, 2.94), 180, 14, 1, [.15, .24], text="ABOARD 2416", glow=.9, color=AMBER)
L.lamp((71.7, F + 1.3, -3.4), WARM, 3, 2.5, radius=.05, group="c4_desk")
L.lamp((72.2, F + 1.35, -4.3), WARM, 7, 4, aim=(72.2, F + .5, -3.55), cone=[36, 58], radius=.08, group="c4_desk")


def lead(mat, points):
    """A lead from one point to the next, along one axis at a time."""
    for a, b in zip(points, points[1:]):
        lead.n += 1
        L.solid(((a[0] + b[0]) / 2, min(a[1], b[1]) - .0125, (a[2] + b[2]) / 2),
                [abs(b[i] - a[i]) + .025 for i in range(3)], mat=mat, id=f"lead_{lead.n}")


lead.n = 0
# Three leads out of one box under the desk, in the salon board's colours, up the back of the desk: blue to its lamp,
# yellow along the top to the loudspeaker, red away over the floor to the board above the stair door.
FACE, FOOT = -3.575, F + .02
L.solid((72.2, F, -3.66), (1.0, .09, .16), mat="dark_enamel")
L.solid((72.2, F + .09, -3.66), (.9, .012, .12), mat="brass")
lead("blue_paint", [(71.8, F + .09, FACE), (71.8, F + .84, FACE), (71.8, F + .84, -3.615), (71.8, F + .915, -3.615),
                    (71.8, F + .915, -3.36), (71.75, F + .915, -3.36)])
lead("yellow_paint", [(72.2, F + .09, FACE), (72.2, F + .84, FACE), (71.25, F + .84, FACE),
                            (71.25, F + .84, -3.5), (71.25, F + 1.6, -3.5)])
lead("red_paint", [(72.6, F + .09, FACE), (72.6, F + .76, FACE), (73.0, F + .76, FACE), (73.0, FOOT, FACE),
                         (73.0, FOOT, -2.3), (75.2, FOOT, -2.3), (75.2, FOOT, 2.96), (75.2, F + 3.2, 2.96),
                         (75.0, F + 3.2, 2.96)])
for colour, x in (("blue", 71.8), ("yellow", 72.2), ("red", 72.6)):
    L.point(f"lead_{colour}", "cut", (x, F + .52, FACE - .03), r=.12, off=True, secs=1.2)
    L.emit("sparks", (x, F + .52, FACE - .03), dir=(0, 0, -1), rate=.2, when=f"c4_cut_{colour}")
# the Host's face, on the wall behind where she stands
L.board("c4_face", (70.9, F + 2.5, 2.93), 180, 40, 28, [.09, .09], portrait=True, glow=.25)
# the seven from the wards, behind her for the roll in two loose knots, clear of her and of the way to the stair:
# x, z and which way each is turned
for g, spots in (("a", ((69.35, -.77, 108), (70.24, -.74, -100))), ("b", ((70.13, .82, -155), (75.62, 1.25, 171), (75.84, -.12, -100))),
                 ("c", ((76.95, .55, 172), (77.19, -.57, -68)))):
    for k, (x, z, turn) in enumerate(spots):
        L.mark(f"muster_{g}{k}", x, F, z, turn)
L.mark("trolley_muster", 78.5, F, -1.3, 180)
# where they look when a name is read
L.mark("names", 73.0, F + 3.0, -1.8)
for x, aim in ((70.8, 70.1), (75.6, 76.4)):
    L.lamp((x, F + 3.3, -1.9), WARM, 22, 6, aim=(aim, F + 1.0, .1), cone=[30, 46], radius=.2, fog=.3)
L.sign("MANUAL MUSTER\nNO POWER NEEDED", (68.04, 10.8, -4), 90, .18)
put("chandelier_ring", 73, -4, y=12)
L.lamp((73, 10.7, -4), WARM, 42, 9, aim=(73, F, -4), cone=[34, 58], shadow=1, radius=.4, fog=.5)
# chairs set out in rows for a roll call, one of them over
for z in (-8.4, -7.0):
    for x, turn in ((69.9, 3), (70.7, -2), (71.5, 1)):
        put("dining_chair", x, z, turn, solid=(.44, .9, .46))
put("chair_fallen", 75.6, -7.6, 75)
put("carpet_runner", 73.6, -5.4, 90)
lantern(75.9, -3.9, 80)
# the lamp she reads by: it lights her face, and Ruth's, from the side a visitor stands on
L.globe(75.1, -6.3, y=F, power=4, range=6)
L.lamp((75.0, F + 1.75, -6.2), WARM, 26, 7, aim=(73.6, F + 1.45, -3.6), cone=[26, 48], shadow=1, radius=.18)
L.lamp((74.6, F + 1.75, -6.1), WARM, 16, 6, aim=(76.4, F + 1.4, -4.6), cone=[24, 44], radius=.18)
for z, yaw in ((-9.4, 90), (.5, 90)):
    notices(68.03, F + 1.9, z, yaw)
for z in (-9.4, .5):
    poster(79.96, F + 2.1, z, -90)
fern(68.7, -11.1)
fern(79.3, -11.1, 120)
L.lamp((79.4, 10.4, -2.6), RED, .9, 2.4, radius=.04)
for z in (-9, 1.6):
    L.globe(69.6, z, y=F, power=3, range=6)
L.bench(77.8, -8, -90, y=F)
L.prop("props/locker", (68.3, F, 2.2), 90, solid=(.5, 1.9, .6))

# ---- the stair to customs
L.room("exit4", "Customs stair", (72, 76), (F, 11), (3.2, 7.8), "lift", "metal", [("n", 74, 2, 2.4)], amb="lift_loop")
L.zone("exit4", (72, F - .5, 5), (76, 11, 7.8))
L.door("customs_door", "slide", "props/door_slide", (74, F, 3.1), 0, 2.0, 2.4, locked=True)
L.lamp((74, 10.7, 6.3), WARM, 10, 7, radius=.15, group="c4_exit")
L.sign("CUSTOMS STAIR   DOWN TO BRIDGE LOBBY", (74, 10.6, 3.07), 180, .12)
L.save()
