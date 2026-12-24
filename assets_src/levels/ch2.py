"""Chapter 2: the maintenance lift again, winter garden, dining salon, projection booth, electrical gallery, service lift. North is -Z.

The floor is y = 14. The winter garden's well looks down into Arrivals 03. The service lift shaft (x 44.2..47.4, z -48..-44.8) is where chapter 3 should begin."""
import math
from lv import *

L = Level("ch2", "Promenade", 2)
Y = 14
G = 11.6  # electrical gallery floor
LEAF, BLUE = "leaf", "blue_paint"


def box(at, size, mat, yaw=0, id=""):
    L.solid(at, size, yaw, mat, id)


def put(model, x, z, yaw=0, solid=None, y=Y, **kw):
    """A piece from furnishings.py; solid is its collider (width, height, depth) before the yaw."""
    L.prop("furniture/" + model, (x, y, z), yaw, solid=solid, **kw)


def chair(x, z, yaw, solid=True):
    put("dining_chair", x, z, yaw, solid=(.44, .9, .46) if solid else None)


def fern(x, z, yaw=0):
    put("planter_low", x, z, yaw, solid=(.7, .6, .7))


POSTERS = ("furniture/wall_panel_poster", "setpieces/poster_b", "setpieces/poster_c", "setpieces/poster_d", "setpieces/poster_e")
hung = [0]


def poster(x, y, z, yaw):
    """The line's posters, taken in turn so that no two neighbours are alike."""
    L.prop(POSTERS[hung[0] % 5], (x, y, z), yaw)
    hung[0] += 1


# ---- the lift from Arrivals
L.room("lift", "Maintenance lift", (14.2, 17.4), (Y, Y + 2.8), (-29.1, -25.9), "lift", "metal", [("w", -27.5, 2.2, 2.5)], amb="lift_loop")
L.mark("start", 15.9, Y, -27.5, -90)
L.zone("lift", (14.2, Y - .5, -29.1), (17.4, Y + 3, -25.9))
L.door("arrive_door", "slide", "props/door_slide", (14.1, Y, -27.5), 90, 2.0, 2.4, auto=True)
L.lamp((15.8, Y + 2.6, -27.5), WARM, 9, 6, radius=.2)

# ---- winter garden
L.room("garden", "Winter garden", (-12, 14), (Y, Y + 6), (-42, -18), "garden", "tile", look=dict(planet_dir=[.3, .06, .95], sun_dir=[-.75, .35, -.45], planet_size=.36, bounce=.55), openings=
       [("e", -27.5, 2.2, 2.5), ("n", 6, 2.4, 2.6), ("s", 1, 18, 4.0, dict(sill=.9, glass=True)),
        ("floor", -1, 8, 6, dict(at2=-32, glass=True))], amb="amb_garden")
L.door("dining_door", "slide", "props/door_slide", (6, Y, -42.1), 0, 2.4, 2.6, locked=True, why="It opens at dinner. The dial says six in the morning.")
L.zone("garden", (-12, Y - .5, -42), (14, Y + 6, -18))
L.rail((-5, -35.1), (3, -35.1), Y)
L.rail((-5, -28.9), (3, -28.9), Y)
L.rail((-5.1, -35), (-5.1, -29), Y)
L.rail((3.1, -35), (3.1, -29), Y)
L.sign("ARRIVALS 03\nVIEWING WELL", (-1, Y + .75, -28.82), 0, .09)
# stagnant trees in their planters: the four of the plan and two in the far corners
for x, z, k, yaw in ((-8.5, -38, .95, 0), (-8.5, -24, .9, 90), (8.5, -38.5, .98, 270), (9, -22.5, 1.0, 0), (-10.7, -20.2, .92, 180), (12.4, -40.3, .9, 270)):
    put("planter_tree", x, z, yaw, solid=(1.6, .55, 1.6), scale=k)
    L.solid((x, Y + .55, z), (.22, 2.4, .22), 20, "")
for x, z, yaw in ((-7.5, -18.8, 0), (-1.2, -18.8, 80), (8.2, -18.8, 200), (-10.9, -41.1, 40), (1.4, -41.1, 150),
                  (-5.9, -35.9, 10), (3.9, -35.9, 100), (-5.9, -28.1, 220), (3.9, -28.1, 320)):
    fern(x, z, yaw)
# what has run wild: thick round the table by the well, thinner towards the walk
for x, z, yaw in ((-8.6, -29.2, 20), (-9.3, -30.6, 75), (-8.9, -31.7, 140), (-9.7, -29.6, 260), (-6.1, -33.2, 190),
                  (-7.0, -28.6, 310), (-10.6, -28.2, 35), (-10.9, -33.8, 110), (-9.6, -36.6, 220), (-7.3, -37.0, 15),
                  (-9.8, -24.9, 85), (-7.4, -22.9, 160), (9.5, -27.6, 50), (9.1, -24.7, 230), (8.6, -40.2, 120)):
    fern(x, z, yaw)
for x, z, yaw in ((-8.5, -35.9, 0), (-8.5, -26.1, 180), (8.6, -36.2, 0)):
    L.bench(x, z, yaw, Y)
for x, z in ((-10.8, -31), (-3, -20), (6, -20), (11.5, -31), (3.5, -40.5), (9, -40.8)):
    L.globe(x, z, y=Y, power=4, range=7, fog=.5)
# two tables laid for people who never came: one chair pushed back, one over
for x, z in ((-7, -30.5), (7.5, -26)):
    put("dining_table_round", x, z, 0, solid=(.95, .74, .95))
chair(-7.84, -30.5, 90)
chair(-6.05, -30.25, -112)
chair(6.66, -26, 90)
put("chair_fallen", 8.75, -25.5, 60)
put("serving_cart", -9.9, -32.6, 25, solid=(.8, .95, .5))
put("paper_lantern", -5.9, -31.6, 20)
put("paper_lantern", 8.0, -36.9, 140)
L.lamp((-5.9, Y + .3, -31.6), [1, .55, .22], 1.2, 2.5, radius=.1)
# carpet from the lift to the salon door, and the painted line that runs beside it
for x, z, yaw in ((11.9, -27.5, 0), (7.9, -27.5, 0), (6, -30.6, 90), (6, -34.6, 90), (6, -39.9, 90)):
    put("carpet_runner", x, z, yaw, y=Y + .001 * (z < -28))
L.d["paths"]["stripe_salon"] = [r3(q) for q in ((13.6, Y, -29.2), (8.6, Y, -29.2), (7.5, Y, -30.4), (7.5, Y, -41.6))]
# the liner's posters on the two long walls, and lamp rings over the well and the walk
for x, z, yaw in ((-11.96, -26, 90), (-11.96, -33.5, 90), (13.96, -33.5, -90), (13.96, -38, -90)):
    poster(x, Y + 2.0, z, yaw)
put("chandelier_ring", -1, -32, y=Y + 6)
put("chandelier_ring", 9.5, -31.5, y=Y + 6)
L.lamp((-1, Y + 4.55, -32), WARM, 14, 9, aim=(-1, Y, -32), cone=[34, 62], radius=.4, fog=.5)
L.lamp((9.5, Y + 4.55, -31.5), WARM, 12, 8, aim=(9.5, Y, -31.5), cone=[34, 60], radius=.4, fog=.4)
L.prop("luggage/child_drawing", (-7, Y + .755, -30.8), 25)
L.prop("luggage/umbrella", (-9.4, Y, -26.6), 70)
# sunrise lamps: low and orange from the south-east, one large cold window behind
L.lamp((12.5, Y + 4.6, -19.5), [1, .55, .22], 190, 24, aim=(-4, Y, -36), cone=[30, 52], radius=.5, shadow=2, fog=.6, group="g_morning")
L.lamp((-11, Y + 5.2, -20), [1, .62, .3], 90, 18, aim=(-4, Y, -34), cone=[28, 48], radius=.4, shadow=1, fog=.5, group="g_morning")
L.lamp((2, Y + 5.5, -15), COLD, 80, 18, aim=(0, Y, -28), cone=[34, 58], radius=.6, fog=.3)
L.lamp((6, Y + 3.4, -40.2), WARM, 16, 9, aim=(6, Y, -40.8), cone=[40, 62], radius=.15, shadow=1, fog=.7)
L.emit("dust", (-6, Y + 2.5, -30), rate=.6, size=3)
# the garden's own sun: it hangs on a rail round the dial, and the dining doors go by where the shadow lies
DIAL = (10.8, Y, -34)
L.prop("furniture/sundial", DIAL)
for turn in (0, 45):
    L.solid(DIAL, (1.75, .72, 1.75), turn, "")
L.solid((DIAL[0], Y + .72, DIAL[2]), (.16, .62, .16), mat="")
L.prop("furniture/sun_rail", DIAL)
L.prop("furniture/sun_lamp", DIAL, id="sun_lamp", moves=[dict(by="garden_sun", turn=[0, 120, 0])])
a = math.radians(30)
L.point("sun_shot", "shoot", (DIAL[0] + 2.6 * math.sin(a), Y + 3.35, DIAL[2] + 2.6 * math.cos(a)), r=.3, on="sun_lamp")
L.prop("machines/sun_winch", (8.75, Y, -34.9), -90, id="sun_winch", moves=[dict(node="lever", by="garden_sun", turn=[20, 0, 0]), dict(node="drum", by="garden_sun", turn=[180, 0, 0])])
L.solid((9.2, Y, -34.9), (.6, .9, 1.1), mat="")
L.point("sun_crank", "use", (8.65, Y + 1.5, -34.47), "Hold to wind the sun on", r=.26, secs=6)
L.point("sun_pin", "pin", (8.66, Y + .98, -34.47), r=.2, holds="garden_sun")
L.sign("DINNER AT NINETEEN O'CLOCK\nBY THE GARDEN DIAL", (4.0, Y + 1.75, -41.96), 0, .075)
L.sound("drip", (8.5, Y + 1, -38.5), .6, every=9)
L.sign("PROMENADE", (13.96, Y + 3.3, -27.5), -90, .34, bold=True)
L.sign("DINING SALON", (6, Y + 3.0, -41.96), 0, .2)
L.sign("SALON PLAN   FIRST SEASON\nTABLE 7: BY THE PROJECTION WINDOW\nTHROUGH THE ROUND DOOR BY THE KITCHEN", (11, Y + 1.7, -41.96), 0, .062)
L.prop("props/supply_cabinet", (13.6, Y, -22), -90, solid=(.8, 1.8, .4))
L.point("supply_garden", "use", (13.2, Y + 1.2, -22), "Take supplies", r=.4)
L.pickup("rec_garden", "recording:ch2_gardener", (-8.5, Y + .5, -25.9), yaw=20)
L.pickup("salon_plan", "note:ch2_plan", (7.5, Y + .76, -26), yaw=-20)

# ---- Arrivals 03, seen from above through the well
L.room("well", "Arrivals 03", (-14, 14), (0, 13.6), (-55, -21), "lounge", "wet", no_walls=["ceiling"])
for x, z, w, desk in ((0, -40, 5.5, "ticket_desk_5m5"), (0, -34.5, 3.2, "ticket_desk_3m2"), (0, -27, 3.2, "ticket_desk_3m2")):
    L.solid((x, 0, z), (w, 1.25, 1.1), mat="")
    L.prop("setpieces/" + desk, (x, 0, z), 0)
L.prop("luggage/case_open", (-2.4, 0, -31), 30)
L.prop("luggage/red_shoe", (.6, 0, -30), -50)
L.prop("luggage/case_d", (1.8, 0, -33), 10)
for x in (-6.5, 6.5):
    for z in range(-47, -26, 2):
        L.prop("machines/porter_rail_straight", (x, 4.95, z))
L.lamp((-2, 11, -30), [.8, .86, 1], 150, 18, aim=(0, 0, -33), cone=[20, 36], radius=.3, shadow=2, fog=1.2)
L.lamp((5, 6, -37), WARM, 40, 11, aim=(1, 0, -32), cone=[24, 44], radius=.12, fog=.6)

# ---- dining salon
L.room("salon", "Dining salon", (-12, 18), (Y, Y + 4.5), (-62, -42.2), "salon", "carpet", look=dict(bounce=.55, planet_dir=[-.95, .10, .22], sun_dir=[.35, .45, .8], planet_size=.34), openings=[("s", 6, 2.6, 2.7), ("w", -48.4, 3.6, 2.5, dict(sill=.9, glass=True)), ("e", -53, .6, .5, dict(sill=1.3, glass=True)), ("e", -59, 1.1, 2.2), ("e", -44, 1.4, 2.4), ("e", -55.6, 2.8, 1.2, dict(sill=1.0, glass=True)), ("n", 11.6, 1.5, 2.4)],
       amb="amb_salon")
L.zone("salon", (-12, Y - .5, -62), (18, Y + 4.5, -42.6))
L.zone("seat", (8.2, Y - .5, -48.8), (9.8, Y + 2, -47.2))


def table(x, z):
    put("dining_table_round", x, z, 90, solid=(.96, .74, .96))


for x in (-7.5, -2, 3.5, 13):
    table(x, -58)
for x, z in ((-7.5, -44.6), (-2, -44.2), (13, -50.5), (-5.5, -53), (13, -55)):
    table(x, z)
# chairs: pushed in, pushed back where someone rose, or over
for x, z, yaw in ((-7.5, -58.84, 0), (-7.45, -57.1, 176), (-2, -58.84, 0), (-1.6, -57.0, 155), (3.5, -58.84, 0), (3.5, -57.16, 180),
                  (13, -58.84, 0), (-7.5, -45.44, 0), (-7.5, -43.76, 180), (-2, -45.04, 0), (-2.05, -43.36, 184),
                  (13, -51.34, 0), (12.8, -49.5, 196), (-5.5, -53.84, 0), (-5.2, -52.0, 162), (13, -55.84, 0), (13.2, -54.1, 172)):
    chair(x, z, yaw)
for x, z, yaw in ((14.2, -57.2, 40), (.4, -53.6, 250), (10.6, -46.9, 120)):
    put("chair_fallen", x, z, yaw)
# the arguing table, with its own speaker
put("dining_table_seven", 4, -50, 0, solid=(1.5, .74, .96))
chair(4, -50.86, 0)
chair(5.28, -50.05, -88)
chair(4.75, -48.95, 148, solid=False)
L.prop("props/speaker_horn", (4, Y + .88, -50.25), 0)
L.lamp((4.0, Y + 1.0, -50.05), AMBER, .8, 1.6, radius=.02, group="feed_c")
L.sign("SPEAKERS", (4, Y + .45, -49.48), 0, .06, color=[1, .8, .15])
L.mark("ivo_table", 2.5, Y, -50, 90)
# a lamp off the edge of the table, so that Ivo has a face
L.lamp((3.9, Y + 2.3, -48.6), WARM, 15, 5, aim=(2.5, Y + 1.5, -50), cone=[22, 40], radius=.12, shadow=1)
L.pickup("arc_cutter", "arc_cutter", (4.45, Y + .76, -49.7), yaw=60, when="ch2_met_ivo")
L.point("spool_play", "use", (3.7, Y + .84, -49.8), "Play the spool", r=.2, off=True)
L.prop("items/recorder", (3.7, Y + .755, -49.8), 20, when="flag:ch2_spool_out")
L.prop("items/memory_spool", (3.95, Y + .755, -49.75), 0, when="flag:ch2_spool_out")
# where table seven stood: a newer patch of carpet and four bolt holes
box((9, Y, -48), (1.5, .006, 1.15), "carpet_ochre")
for dx in (-.6, .6):
    for dz in (-.42, .42):
        box((9 + dx, Y + .006, -48 + dz), (.07, .006, .07), "ink_black")
# the kitchen hatch and the clock over it
box((-6.25, Y + 1.0, -61.95), (2.4, .9, .08), "")
box((-6.25, Y, -61.7), (2.8, 1.0, .5), "")
L.prop("setpieces/kitchen_hatch", (-6.25, Y, -61.7), 0)
L.board("salon_clock", (-6.25, Y + 2.55, -61.9), 0, 5, 1, [.2, .3], text="19:40", glow=.6, color=AMBER)
L.sign("KITCHEN", (-6.25, Y + 2.15, -61.96), 0, .14)
# the bar, the carts left in the aisles, and the screen the last reel was shown on
put("bar_counter_3m", 8.6, -61.45, 0, solid=(3.0, 1.1, .7))
L.lamp((8.6, Y + 2.9, -60.0), WARM, 11, 6, aim=(8.6, Y + .9, -61.6), cone=[36, 60], radius=.15, fog=.4)
put("serving_cart", 1.0, -55.7, 24, solid=(.8, .95, .5))
put("serving_cart", 15.6, -47.6, -62, solid=(.8, .95, .5))
# the screen the last reel was shown on, turned to the arguing table: the Host's face is set in its frame
SCREEN, SCREEN_YAW = (-3.9, -56.4), 45
put("projection_screen_frame", *SCREEN, SCREEN_YAW, solid=(3.2, 2.5, .2))
ahead = (math.sin(math.radians(SCREEN_YAW)), math.cos(math.radians(SCREEN_YAW)))
L.board("salon_face", (SCREEN[0] + .045 * ahead[0], Y + 1.54, SCREEN[1] + .045 * ahead[1]), SCREEN_YAW, 44, 28, [.064, .064], portrait=True, glow=.25)
for x, z, yaw in ((-2.15, -55.75, -135), (-3.25, -54.65, -130), (-4.1, -53.8, -140)):
    chair(x, z, yaw, solid=False)
for x, z, yaw in ((-11.3, -61.2, 0), (17.3, -61.2, 70), (3.9, -43.0, 140), (8.1, -43.0, 250), (-11.3, -42.9, 30), (17.3, -47.6, 310)):
    fern(x, z, yaw)
for x, y, z, yaw in ((-10.2, 1.9, -61.96, 0), (15.9, 1.9, -61.96, 0),
                     (17.96, 1.9, -50.0, -90), (-10.2, 1.9, -42.24, 180), (-2.6, 1.9, -42.24, 180), (12.4, 1.9, -42.24, 180)):
    poster(x, Y + y, z, yaw)
L.prop("setpieces/mural_8x2m6", (3.0, Y + 2.6, -61.62), 0)
for x in (.6, 5.4):
    L.lamp((x, Y + 4.1, -59.6), WARM, 26, 6, aim=(x, Y + 2.5, -62), cone=[34, 58], radius=.12, group="feed_a")
L.sign("PROJECTION", (17.96, Y + 2.15, -53), -90, .09)
L.sign("BOOTH   STAFF", (17.96, Y + 2.45, -59), -90, .12)
L.sign("ELECTRICAL GALLERY", (17.96, Y + 2.75, -44), -90, .14)
L.board("lift_state", (17.9, Y + 3.15, -44), -90, 18, 1, [.11, .17], text="SERVICE LIFT READY", glow=.8, color=AMBER)
L.lamp((17.0, Y + 3.0, -45.6), MINT, 1.6, 3.5, radius=.05, group="feed_b")
L.sign("LIFT", (17.96, Y + .5, -45.6), -90, .08, color=[1, .3, .2])
L.door("gallery_door", "slide", "props/door_slide", (18.1, Y, -44), 90, 1.4, 2.4, locked=True, auto=True)
# A: the salon's own lamps
box((-5, Y, -60.6), (.3, .3, .3), "brass")
L.prop("props/globe_lamp", (-5, Y, -60.6), 0, solid=(.2, 1.5, .2), group="feed_a")
L.lamp((-5, Y + 1.42, -60.6), WARM, 9, 8, radius=.13, group="feed_a", fog=.5)
L.sign("LAMPS", (-5, Y + .5, -60.42), 0, .08, color=[.35, .6, 1])
for x in (-7.5, -2, 3.5, 13):
    put("chandelier_ring", x, -55, y=Y + 4.5, group="feed_a")
    # down on the tables: the ceiling stays darker than the cloth
    L.lamp((x, Y + 3.25, -55), WARM, 34, 7, aim=(x, Y, -55), cone=[38, 64], radius=.3, group="feed_a", fog=.3)
    L.lamp((x, Y + 3.7, -55), WARM, 1.6, 4, radius=.2, group="feed_a")
for x, z in ((-5, -45.5), (8, -53)):
    L.ceiling(x, Y + 4.4, z, 0, power=11, range=9, shadow=1, group="feed_a")
# what stays when the lamps go: the hatch, the table's candle light, the cold window glow of the port
L.lamp((-4, Y + 1.9, -60.5), WARM, 5, 8, radius=.2, fog=.4)
L.lamp((4.2, Y + 2.9, -49.4), WARM, 42, 7, aim=(4, Y, -50), cone=[26, 46], radius=.1, shadow=1, fog=.5)
L.lamp((13, Y + 3.8, -45), COLD, 12, 9, radius=.3)
L.sound("radio_static_loop", (4, Y + 1, -50.2), .25, when="speakers")
L.sound("cutlery", (4, Y + .8, -50), .7, every=11, when="speakers")
L.prop("luggage/teddy", (-7.5, Y + .76, -44.6), 130)
L.prop("luggage/hatbox", (12.2, Y, -49.3), 15)
L.prop("props/supply_cabinet", (-11.6, Y, -45), 90, solid=(.8, 1.8, .4))
L.point("supply_salon", "use", (-11.2, Y + 1.2, -45), "Take supplies", r=.4)

# the junction board on the west wall, and the three feeds under the floor grille
box((-11.95, Y + .7, -52), (.1, 1.2, 2.0), "")
L.prop("setpieces/junction_board", (-12.0, Y, -52), 90)
L.sign("JUNCTION", (-11.89, Y + 2.1, -52), 90, .13, bold=True, color=[.03, .028, .025])
FEEDS = (("a", -52.6, BLUE, [(-11.8, -52.6), (-7, -52.6), (-7, -49.6), (-4.6, -49.6), (-4.6, -60.6), (-4.85, -60.6)]),
         ("b", -52.0, "red_paint", [(-11.8, -52.0), (-9, -52.0), (-9, -56), (8, -56), (8, -45.6), (17.9, -45.6)]),
         ("c", -51.4, "yellow_paint", [(-11.8, -51.4), (-10.2, -51.4), (-10.2, -47), (1, -47), (1, -50), (3.3, -50)]))
n = 0
for k, (f, z, mat, way) in enumerate(FEEDS):
    lift = .004 * k  # crossing feeds do not fight for the same plane
    for (x0, z0), (x1, z1) in zip(way, way[1:]):
        along = abs(x1 - x0) > abs(z1 - z0)
        length = abs(x1 - x0) if along else abs(z1 - z0)
        mid = ((x0 + x1) / 2, Y, (z0 + z1) / 2)
        box(mid, (length + .3, .006 + lift, .3) if along else (.3, .006 + lift, length + .3), "dark_enamel", id=f"grate_{n}")
        box(mid, (length + .07, .018 + lift, .07) if along else (.07, .018 + lift, length + .07), mat, id=f"grate_{n + 1}")
        n += 2
        bars = max(1, int(length / .55))
        for i in range(bars):
            t = (i + .5) / bars
            at = (x0 + (x1 - x0) * t, Y + .022 + lift, z0 + (z1 - z0) * t)
            box(at, (.035, .008, .3) if along else (.3, .008, .035), "dark_steel", id=f"grate_{n}")
            n += 1
    box((-11.86, Y, z), (.05, 1.35, .06), "")
    L.point(f"cut_{f}", "cut", (-11.8, Y + 1.38, z), r=.13)
    L.point(f"jumper_{f}", "use", (-11.82, Y + .98, z), "Clip the jumper across", r=.14, off=True)
    L.lamp((-11.62, Y + 1.66, z), AMBER, .35, 1.4, radius=.015, group=f"feed_{f}")
    L.sign(f.upper(), (-11.89, Y + 1.8, z), 90, .13, bold=True, color=[.95, .88, .7])
    L.prop("items/fuse", (-11.84, Y + 1.05, z), 90, when=f"flag:ch2_jumped_{f}")
    L.emit("sparks", (-11.82, Y + 1.38, z), dir=(1, 0, 0), rate=.12, when=f"cut_{f}_live")
L.lamp((-10.2, Y + 2.8, -52), WARM, 6, 5, radius=.06, shadow=1)

# ---- projection booth
L.room("booth", "Projection booth", (18.2, 22.2), (Y, Y + 2.9), (-60, -50.2), "cabin", "carpet",
       [("w", -53, .6, .5, dict(sill=1.3, glass=True)), ("w", -59, 1.1, 2.2), ("w", -55.6, 2.8, 1.2, dict(sill=1.0, glass=True))], amb="amb_cabins")
L.zone("booth", (18.2, Y - .5, -60), (22.2, Y + 3, -50.2))
put("projector", 19.3, -53, -90, solid=(.5, 1.2, .5))
put("reel_rack", 19.3, -53.55, 0, solid=(.45, 1.5, .35))
put("pedestal_stand", 20.2, -57.2, 0, solid=(.45, .95, .45))
put("reel_rack", 21.85, -50.6, -90, solid=(.45, 1.5, .35))
chair(21.35, -56.3, -35, solid=False)
L.prop("props/desk_lamp", (20.2, Y + .95, -57.2), 40)
L.point("booth_lamp", "use", (20.2, Y + 1.15, -57.2), "Turn the lamp", r=.3)
PANELS = (-55.25, -53.0, -51.0)
for z in PANELS:
    L.prop("props/vent_cover", (22.18, Y + 1.55, z), -90, **(dict(id="panel_cover", moves=[dict(node="cover", by="panel", turn=[-100, 0, 0])]) if z == PANELS[0] else {}))
# the lamp's three turns: the last is the one that can be seen from table seven
for k, z in enumerate((PANELS[1], PANELS[2], PANELS[0])):
    L.lamp((20.2, Y + 1.5, -57.2), [1, .85, .6], 30, 7, aim=(22.2, Y + 1.55, z), cone=[7, 12], radius=.04, group=f"beam{k + 1}", fog=1.6, shadow=1)
L.point("booth_panel", "use", (22.08, Y + 1.55, PANELS[0]), "Open the panel", r=.25, off=True)
L.pickup("return_spool", "return_spool", (22.07, Y + 1.3, PANELS[0]), yaw=90, when="ch2_panel_open")
L.lamp((19, Y + 2.7, -58.5), WARM, 4, 5, radius=.05, flicker=.3)
L.lamp((21.4, Y + 2.6, -52), WARM, 3, 4, radius=.05)
L.pickup("rec_booth", "recording:ch2_projectionist", (20.2, Y + .02, -56.4), yaw=50)
L.pickup("booth_medkit", "medkit", (19.3, Y + 1.56, -53.55))
L.prop("luggage/duffel", (21.5, Y, -59.3), 60)
L.sign("REEL 7   LAST SHOWING", (18.24, Y + 1.9, -51.5), 90, .07)

# ---- the follow lamp at the booth's window, and the attendant it brings out onto the salon floor
FOLLOW = (18.75, Y, -55.6)
put("pedestal_stand", FOLLOW[0], FOLLOW[2], solid=(.45, .95, .45))
L.prop("props/bulkhead_lamp", (FOLLOW[0], Y + 1.02, FOLLOW[2]), -117, moves=[dict(by="booth_swing", turn=[0, 56, 0])])
# its two handles, on a bar across the near side
box((19.0, Y + .9, FOLLOW[2]), (.04, .42, .04), "dark_steel")
box((19.02, Y + 1.3, FOLLOW[2]), (.035, .035, .8), "brass")
for name, z, way in (("booth_swing_l", -55.22, "left"), ("booth_swing_r", -55.98, "right")):
    box((19.02, Y + 1.28, z), (.07, .08, .08), "brass")
    L.point(name, "use", (19.075, Y + 1.3, z), f"Hold to swing the lamp {way}", r=.14, secs=60)
# where its pool lands: from before the attendants' door (swing 0) down the clear lane to the south (swing 1)
POOL, ARC = (11.45, Y, -59.5), 8.0
L.prop("none", POOL, 0, id="usher2_lamp", moves=[dict(by="booth_swing", shift=[0, 0, ARC])])
L.prop("none", (18.45, Y + 1.45, FOLLOW[2]), 0, id="usher2_beam")
# the attendants' cupboard behind the north wall
L.room("usherbay", "Attendants", (10.6, 12.6), (Y, Y + 2.7), (-64.4, -62.2), "cabin", "metal", [("s", 11.6, 1.5, 2.4)])
L.zone("usherbay", (10.6, Y - .5, -64.4), (12.6, Y + 2.7, -62.0))
L.door("usher_bay_door", "slide", "props/door_slide", (11.6, Y, -62.1), 0, 1.5, 2.4, locked=True, why="Attendants only.")
L.sign("ATTENDANTS", (11.6, Y + 2.65, -61.96), 0, .11)
L.mark("usher2_bay", 11.45, Y, -63.2, 0)
L.zone("usher2_range", (11.0, Y - .5, -63.6), (12.2, Y + 2.4, -51.0))
L.prop("none", (11.45, Y, -63.2), 0, solid=(.5, 1.8, .5), id="usher2", when="usher2_solid")
# the plate that holds the panel's lock: a brass square let into the carpet, and its cable to the booth wall
PLATE = (11.45, Y, -53.9)
L.mark("usher2_plate", *PLATE)
box(PLATE, (1.3, .008, 1.3), "dark_steel")
for k in (-1, 1):
    box((PLATE[0] + k * .68, Y, PLATE[2]), (.07, .014, 1.43), "brass")
    box((PLATE[0], Y, PLATE[2] + k * .68), (1.29, .014, .07), "brass")
    # a painted border, wide enough to be found from the booth
    box((PLATE[0] + k * .95, Y, PLATE[2]), (.2, .006, 2.1), "yellow_paint")
    box((PLATE[0], Y, PLATE[2] + k * .95), (1.7, .006, .2), "yellow_paint")
box(((PLATE[0] + 1.05 + 18) / 2, Y, PLATE[2]), (18 - PLATE[0] - 1.05, .012, .12), "yellow_paint")
L.sign("BOOTH LOCK", (17.96, Y + .55, PLATE[2]), -90, .08, color=[1, .8, .15])
L.sign("PANEL LOCK\nATTENDANT PLATE", (18.24, Y + 2.48, FOLLOW[2]), 90, .075)
# red while the lock holds, green when it has let go: over the plate, and over the panel it keeps shut
for group, colour in (("lock_red", RED), ("lock_green", MINT)):
    L.lamp((PLATE[0], Y + .25, PLATE[2]), colour, 2.2, 2.2, radius=.04, group=group)
    L.lamp((22.0, Y + 2.05, PANELS[0]), colour, .7, 1.6, radius=.02, group=group)
box((22.18, Y + 1.98, PANELS[0]), (.04, .09, .09), "brass")

# ---- electrical gallery: a balcony at salon height, the floor 2.4 m below
L.room("gallery", "Electrical gallery", (18.2, 44), (G, G + 7), (-50, -30), "plant", "grate",
       [("w", -44, 1.4, 2.4, dict(sill=Y - G)), ("e", -46.4, 2.0, 2.4)], amb="amb_gallery")
box((20.2, G, -42), (4.0, Y - G, 12), "")
L.prop("setpieces/balcony_switch_housing", (20.2, G, -42), 90)
L.zone("balcony", (18.2, Y - .4, -48), (22.2, Y + 2.5, -36))
L.rail((18.2, -36.05), (22.15, -36.05), Y)
L.rail((18.2, -47.95), (22.15, -47.95), Y)
L.rail((22.15, -48), (22.15, -38.1), Y)
L.ramp((26.8, G, -37.2), (22.15, Y, -37.2), 1.6)
# cold light off the planet, through the garden's glass and the salon's west window
L.lamp((3, Y + 8.5, -10), COLD, 700, 34, aim=(-3, Y, -31), cone=[22, 40], radius=1.0, shadow=2, fog=.5)
L.lamp((-20, Y + 6.5, -46.5), COLD, 420, 26, aim=(-6, Y, -49.5), cone=[20, 36], radius=.8, shadow=2, fog=.6)
L.sign("ELECTRICAL GALLERY\nNO NAKED LIGHTS", (18.24, Y + 2.9, -44), 90, .16)
L.point("cart_call", "use", (22.0, Y + 1.15, -41), "Send the lamp cart", r=.25)
box((22.0, Y, -41), (.2, 1.05, .2), "")
L.prop("setpieces/lift_call_post", (22.0, Y, -41), -90)
L.prop("props/supply_cabinet", (18.6, Y, -38.5), 90, solid=(.8, 1.8, .4))
L.point("supply_gallery", "use", (19.0, Y + 1.2, -38.5), "Take supplies", r=.4)
L.pickup("gallery_flares", "flare", (19.4, Y + .03, -46.6), count=3)
L.lamp((19.5, Y + 2.6, -42), WARM, 8, 6, radius=.08)
# the cart that carries the lamp
L.prop("furniture/lamp_cart", (30, G, -32), 0, id="usher1_lamp", moves=[dict(by="usher1_cart", shift=[0, 0, -15])])
for x in (29.6, 30.4):
    box((x, G, -39.5), (.07, .012, 17), "brushed_steel", id=f"grate_{n}")
    n += 1
# transformer cabinets: cover, and the hum of the deck
for x, z, w, d in ((34, -35.4, 1.4, 3.0), (36.4, -48.2, 2.4, 1.2), (28.5, -47.5, 1.4, 1.4), (41.5, -38, 1.2, 3.2)):
    box((x, G, z), (w, 2.0, d), "")
    for dz in ((-.8, .8) if d > 2 else (0,)):
        L.prop("setpieces/transformer", (x, G, z + dz), -90 if d > 2 else 0)
    L.lamp((x - w / 2 - .25, G + 1.7, z), AMBER, 7, 5, radius=.03)
    L.lamp((x - w / 2 - 1.5, G + 4.2, z), WARM, 46, 7, aim=(x, G + 1.0, z), cone=[16, 30], radius=.15, shadow=1, fog=.5)
    L.sound("transformer_loop", (x, G + 1, z), .5)
for x in (26, 34, 42):
    box((x, G + 4.6, -40), (.12, .12, 19), "dark_steel")
for x, z in ((43.9, -34), (43.9, -40)):
    L.prop("props/fuse_panel", (x, G + 1.5, z), -90)
L.lamp((24, G + 4.3, -31.5), COLD, 170, 18, aim=(29, G, -37), cone=[22, 34], radius=.5, shadow=2, fog=.6)
L.lamp((36, G + 4.3, -31.5), COLD, 120, 14, aim=(38, G, -36), cone=[22, 36], radius=.4, fog=.5)
# bus bars from the transformers to the lift, at head height and over, and the cables that feed them
for y, z in ((3.15, -48.9), (3.35, -48.9), (3.55, -48.9)):
    box((34.4, G + y, z), (18.6, .09, .16), "brass" if y < 3.3 else "dark_steel")
for x in (26.4, 30.6, 34.8, 39.0, 42.6):
    box((x, G + 2.95, -49.2), (.1, .95, .9), "dark_steel")
L.lamp((31, G + 2.7, -47.4), WARM, 26, 7, aim=(33, G + 3.4, -49.4), cone=[34, 60], radius=.1)
# the lit floor before the service lift: an Usher sees whoever stands in it
L.zone("usher1_lit", (38.4, G - .4, -49.6), (43.9, G + 2.5, -43.4))
L.lamp((41, G + 5.2, -46.4), WARM, 95, 12, aim=(41, G, -46.4), cone=[24, 36], radius=.3, shadow=2, fog=1.0)
L.zone("usher1_range", (27.2, G - .4, -49.6), (43.6, G + 2.4, -30.6))
L.mark("usher_seat", 41.4, G, -42.2, -90)
SEAT, SEAT_YAW = (41.4, G, -42.2), -90


def riding(local):
    a = math.radians(SEAT_YAW)
    x, y, z = local
    return (SEAT[0] + x * math.cos(a) + z * math.sin(a), SEAT[1] + y, SEAT[2] - x * math.sin(a) + z * math.cos(a))


# nothing is drawn for this prop: it carries the two marked points, and is solid once the thing stands still
L.prop("none", SEAT, SEAT_YAW, solid=(.5, 1.8, .5), id="usher1", when="usher1_solid")
L.point("usher1_wheel", "pin", riding((0, .57, 0)), r=.3, on="usher1")
L.point("usher1_tether", "cut", riding((0, .65, -.42)), r=.2, on="usher1")
L.sign("ATTENDANT 1008\nPLEASE REMAIN SEATED", (43.96, G + 2.6, -42.2), -90, .11, color=[.95, .88, .7])
L.prop("luggage/red_shoe", (37, G, -43.5), 20)

# stores along the edges of the floor, out of the seat's lane
L.prop("machinery/parts_shelf", (32.6, G, -49.5), 0, solid=(1.6, 2.0, .6))
L.prop("machinery/parts_shelf", (25.2, G, -30.5), 180, solid=(1.6, 2.0, .6))
L.prop("props/tool_chest", (34.6, G, -49.4), 6, solid=(1.0, .9, .6))
L.prop("props/trolley", (37.2, G, -31.3), 96, solid=(1.7, .9, .9))
L.prop("props/tool_chest", (39.4, G, -30.8), 180, solid=(1.0, .9, .6))
L.prop("props/bench4", (24.6, G, -48.9), 0, solid=(2.5, .5, .85))
# the floor says what the room is for: a painted bay round each transformer, and its cables running to the bars on the wall
for x, z, w, d in ((34, -35.4, 2.5, 4.1), (36.4, -47.9, 3.5, 2.6), (28.5, -47.4, 2.6, 2.6), (41.5, -38, 2.3, 4.3)):
    for sx in (-1, 1):
        box((x + sx * w / 2, G, z), (.09, .006, d), "yellow_paint")
        box((x, G, z + sx * d / 2), (w + .09, .006, .09), "yellow_paint")
for x, z0, z1 in ((34, -36.9, -49.7), (40.6, -39.7, -49.7)):
    for k in (-.14, 0, .14):
        box((x + k, G, (z0 + z1) / 2), (.07, .035, abs(z1 - z0)), "cable_black")
    z = z0 - .9
    while z > z1:
        box((x, G, z), (.46, .045, .07), "dark_steel")
        z -= 1.7
# a covered trench down the middle, lit from below where the inspection lamps were left on
for i in range(7):
    box((25.4 + i * 1.15, G, -43.2), (1.09, .01, .72), "gun_steel")
for x in (27.7, 31.15):
    L.lamp((x, G + .3, -43.2), AMBER, 1.6, 3, radius=.2)
L.prop("props/hatch_floor", (31.8, G, -43.2), 90)
# a standing lamp at the foot of the stair, and a cold graze down the far wall, to tell floor, rail and wall apart
L.globe(26.9, -35.8, y=G, power=11, range=8, fog=.35)
for x in (22.0, 27.5):
    L.lamp((x, G + 5.6, -30.6), COLD, 55, 9, aim=(x, G, -30.05), cone=[40, 68], radius=.25, fog=.15)
# the attendant sits against his own light
L.lamp((43.3, G + 2.35, -42.2), WARM, 9, 4.5, aim=(43.96, G + 1.3, -42.2), cone=[40, 70], radius=.06, fog=.4)
# ---- the service lift
L.room("svclift", "Service lift", (44.2, 47.4), (G, G + 2.8), (-48, -44.8), "lift", "metal", [("w", -46.4, 2.0, 2.4)], amb="lift_loop")
L.zone("svclift", (45.0, G - .5, -48), (47.4, G + 3, -44.8))
L.door("service_door", "slide", "props/door_slide", (44.1, G, -46.4), 90, 2.0, 2.4, locked=True, auto=True)
L.lamp((45.8, G + 2.6, -46.4), WARM, 10, 6, radius=.2, group="feed_b")
L.lamp((43.0, G + 3.0, -44.6), MINT, 2.6, 5, radius=.06, group="feed_b")
L.prop("props/lever_box", (43.95, G + 1.0, -48.7), -90, id="lift_call_box", moves=[dict(node="lever", by="lift_call", turn=[50, 0, 0])])
L.point("lift_call", "use", (43.75, G + 1.3, -48.7), "Hold to call the lift", r=.34, secs=2.0)
L.sign("CALL", (43.96, G + 1.75, -48.7), -90, .16, color=[.95, .88, .7], glow=.3)
L.lamp((43.6, G + 2.2, -48.7), AMBER, 3, 3, radius=.04)
L.sign("SERVICE LIFT", (43.96, G + 2.75, -46.4), -90, .24, bold=True, color=[.95, .88, .7], glow=.3)
L.save()
