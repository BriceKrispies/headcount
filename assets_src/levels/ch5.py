"""Chapter 5: bridge lobby, customs hall, the transfer bridge and the Captain, gangway tube, tender. North is -Z; the bridge runs south."""
import math

from lv import *

L = Level("ch5", "Departure", 5)
X, Z = 30.0, 78.0  # the bridge's centre line, and the Captain's origin under its lens
# the sky outside: the planet low on the screen's right as one looks down the bridge
OUT = dict(planet_dir=[-.78, -.08, .62], planet_size=.66, sun_dir=[.35, .45, -.5], fog=.012, fog_color=[.02, .025, .04], fog_far=140, ring=[0.18, 0.93, 0.32, 0.16])

# ---- bridge lobby, where the groups from Muster wait no longer
L.room("lobby", "Bridge lobby", (27, 33), (0, 3), (-8, -4), "lift", "metal", [("s", 30, 2.4, 2.6)], amb="amb_customs")
L.mark("start", 30, 0, -6.6, 0)
L.ceiling(30, 2.95, -6, 0, power=7, range=6)
L.prop("luggage/teddy", (27.5, 0, -7.4), 40)
L.door("lobby_door", "slide", "props/door_slide", (30, 0, -4), 0, 2.4, 2.6, auto=True)

# ---- customs hall
L.room("customs", "Customs hall", (18, 42), (0, 6), (-4, 14), "gate", "rubber",
       [("n", 30, 2.4, 2.6), ("s", 30, 2.4, 2.6), ("s", 26.1, 4.6, 2.6, dict(sill=.9, glass=True)), ("e", 4, 13, 4.2, dict(sill=.9, glass=True))],
       amb="amb_customs")
L.zone("customs", (18, -.5, -4), (42, 6, 14))
L.mark("mara_customs", 32.6, 0, 6.4, -150)
L.mark("ivo_window", 26.6, 0, 12.6, 20)
# light on the faces of the two who wait here, from the side Jo comes from
L.lamp((31.4, 4.4, 3.6), WARM, 46, 8, aim=(32.6, 1.3, 6.4), cone=[18, 32], radius=.2, shadow=1, fog=.3)
L.lamp((28.4, 4.2, 9.8), WARM, 40, 8, aim=(26.6, 1.3, 12.6), cone=[18, 32], radius=.2, shadow=1, fog=.3)
for x in (23.5, 36.5):
    for z in (1.5, 6.5):
        L.solid((x, 0, z), (5.0, 1.0, 1.1))
        L.prop("setpieces/customs_bench", (x, 0, z), 180)
        L.lamp((x, 4.4, z - .4), WARM, 30, 7, aim=(x, .9, z), cone=[26, 46], radius=.15, shadow=1 if z > 5 else 0, fog=.4)
    L.globe(x, 4.0, power=5, range=7, fog=.4)
L.sign("NOTHING TO DECLARE", (30, 3.3, -3.98), 0, .2)
L.sign("TRANSFER BRIDGE\nRESCUE TENDER", (30, 3.5, 13.98), 180, .26, bold=True)
L.board("departures", (30, 4.7, 13.94), 180, 26, 2, [.2, .3], text="MERIDIAN\nARRIVED", glow=.6, color=AMBER)
L.board("gate_display", (18.06, 2.6, 4), 90, 22, 2, [.16, .24], text="PLEASE TAKE\nYOUR SEATS", glow=.5, color=AMBER)
L.prop("props/pa_speaker", (18.2, 3.6, -1), 90)
L.prop("props/supply_cabinet", (18.3, 0, 9.5), 90, solid=(.8, 1.8, .4))
L.point("supply_customs", "use", (18.65, 1.2, 9.5), "Take supplies", r=.4)
L.pickup("customs_medkit", "medkit", (23.0, 1.02, 6.5), yaw=25)
L.pickup("customs_flares", "flare", (24.6, 1.02, 6.5), count=2)
L.pickup("release_card", "note:release_card", (35.2, 1.02, 6.5), yaw=170)
L.pickup("rec_8", "recording:ground_crew", (37.4, 1.02, 6.5), yaw=200)
L.solid((27.9, 0, -.5), (.5, 1.05, .9), mat="")
L.prop("setpieces/manifest_lectern", (27.9, 0, -.5), -90)
L.point("manual_post", "use", (27.9, 1.15, -.5), "Sign the manifest", r=.3)
L.sign("MANUAL CHECKPOINT\nSIGN BEFORE BOARDING", (27.62, .72, -.5), -90, .05)
# the claim belt, a short run of Gate 12's own: Jo's case comes out of the hood on it once Mara has asked
CX, CZ, HALF, RUN = 23.8, -1.9, 1.0, .9  # middle of the oval, half its straights, radius of the line the cases ride
L.prop("setpieces/customs_belt", (CX, 0, CZ), 0)
L.solid((CX, 0, CZ), (2.6, .8, 3.1), mat="")
L.solid((CX + 1.9, 0, CZ), (1.25, .8, 2.3), mat="")
L.solid((CX - 1.86, 0, CZ), (1.52, 1.6, 3.2), mat="")


def belt_path(step=.1):
    """From the far end, under the hood, round the way the belt runs: eastwards along the side toward the hall."""
    quarter, straight = math.pi / 2 * RUN, 2 * HALF
    pts, n = [], round((4 * quarter + 2 * straight) / step)
    for i in range(n):
        d = i * (4 * quarter + 2 * straight) / n
        if d < quarter:
            a = math.pi + d / RUN
            x, y = -HALF + RUN * math.cos(a), RUN * math.sin(a)
        elif d < quarter + straight:
            x, y = -HALF + d - quarter, -RUN
        elif d < 3 * quarter + straight:
            a = -math.pi / 2 + (d - quarter - straight) / RUN
            x, y = HALF + RUN * math.cos(a), RUN * math.sin(a)
        elif d < 3 * quarter + 2 * straight:
            x, y = HALF - (d - 3 * quarter - straight), RUN
        else:
            a = math.pi / 2 + (d - 3 * quarter - 2 * straight) / RUN
            x, y = -HALF + RUN * math.cos(a), RUN * math.sin(a)
        pts.append(r3([CX + x, .61, CZ - y]))
    return pts


L.d["paths"]["carousel"] = belt_path()
REST = (CX - HALF - RUN, .61, CZ)
L.prop("luggage/case_c", REST, 0, id="case_jo")
L.prop("setpieces/jo_tag", (REST[0], REST[1] + .43, REST[2] - .05), 180, id="jo_tag", when="!flag:jo_tag_taken")
L.point("jo_tag", "use", (REST[0], REST[1] + .52, REST[2] - .05), "Take the tag", r=.4, off=True, on="case_jo")
L.sound("carousel_loop", (CX, .5, CZ), .7, when="belt")
L.lamp((24.6, 3.4, -1.2), WARM, 26, 6, aim=(25.0, .8, -1.9), cone=[28, 48], radius=.1, group="claim")
# the look back: a viewer at the long window, and three bays in the ship's side across the gap
L.solid((41.1, 0, 4), (.5, 1.5, .5), mat="")
L.prop("props/deck_viewer", (41.1, 0, 4), 90, when="!viewing")
L.point("deck_viewer", "use", (41.0, 1.45, 4), "Look through the deck viewer", r=.4)
L.mark("at_viewer", 40.45, 0, 4, 90)
for name, x, y, z in (("arrivals", 62.6, -1.55, -7.5), ("garden", 64.0, 5.6, 4.5), ("muster", 64.0, 9.6, 14.0)):
    L.d["paths"][f"look_{name}"] = [r3([x, y + 1.2, z])]
    L.prop(f"setpieces/look_{name}", (x, y, z), -90, group=f"look_{name}")
    L.lamp((x + 1.6, y + 2.1, z), WARM, 9 if name != "muster" else 4, 5, radius=.15, group=f"look_{name}")
# from just inside the glass, on the faces that turn to it
L.lamp((64.35, 7.5, 4.5), WARM, 5, 4, aim=(65.8, 6.7, 4.5), cone=[40, 66], radius=.15, group="look_garden")
# four at table seven; the child's head turns to whoever is looking
L.prop("setpieces/look_seated", (64.0, 5.6, 4.5), -90, when="flag:garden_seated",
       moves=[dict(node="turn_head", by="peek", turn=[0, -112, 0])])
L.sign("ARRIVALS", (62.6 + 2.98, .76, -7.5), -90, .18, color=[1, .7, .2], glow=.4)
# the portrait board over the empty seats, dark until it has been looked at
L.board("face", (65.67, .1, -7.5), -90, 38, 20, [.05, .05], portrait=True, glow=.25)
# the ground crew's lamp, on its stand, facing the shutter's sensor
L.solid((33.9, 0, 11.3), (.4, 1.1, .4), mat="")
L.prop("setpieces/ground_lamp_stand", (33.9, 0, 11.3), -130)
L.prop("props/bulkhead_lamp", (33.9, 1.3, 11.3), -130)
L.point("ground_lamp", "use", (33.65, 1.2, 11.1), "Strike the ground lamp", r=.3)
L.solid((31.9, 0, 13.2), (.5, 1.2, .5), mat="")
L.prop("setpieces/heat_sensor_stand", (31.9, 0, 13.2), 180)
L.prop("props/camera_eye", (31.9, 1.3, 13.15), 180)
L.sign("HEAT OPENS", (31.9, 1.0, 12.93), 180, .08, color=[1, .75, .2])
# the release plates, copied where ground crew can read them
L.point("plate_brake", "use", (20.0, 1.5, 13.8), "Read the brake plate", r=.35)
L.sign("GANGWAY BRAKE\nPIN ONLY AT FULL EXTENSION", (20.0, 1.55, 13.96), 180, .085)
L.point("plate_drive", "use", (22.4, 1.5, 13.8), "Read the drive plate", r=.35)
L.sign("RETURN DRIVES 01 AND 02\nBRIDGE THE LAMPS, THEN CUT", (22.4, 1.55, 13.96), 180, .085)
L.prop("luggage/case_open", (38.5, 0, 10.0), 40)
L.prop("luggage/child_drawing", (23.9, 1.02, 1.5), 15)
L.prop("luggage/red_shoe", (33.2, 0, 2.4), -70)
L.bench(38.5, -2.8, 0)
L.ceiling(24, 5.9, 2, 0, power=52, range=10, cone=(34, 56), shadow=1, fog=.5)
L.ceiling(36, 5.9, 2, 0, power=52, range=10, cone=(34, 56), shadow=1, fog=.5)
for x in (20, 25, 35, 40):
    L.lamp((x, 3.6, 12.2), WARM, 16, 6, aim=(x, 1.6, 14), cone=[36, 60], radius=.1)
L.lamp((46, 9, 5), COLD, 260, 28, aim=(30, 0, 4), cone=[24, 40], radius=.6, shadow=2, fog=.4)
L.lamp((30, 4.2, 10.5), WARM, 30, 9, aim=(30, 0, 13.6), cone=[20, 36], radius=.2, shadow=2, fog=.6)
L.lamp((31.9, 2.3, 12.6), RED, 2.4, 4, radius=.05)
L.lamp((48, 9, 2), COLD, 300, 30, aim=(32, 0, 4), cone=[26, 42], radius=.9, shadow=2, fog=.5)
L.door("bridge_door", "shutter", "props/door_slide", (30, 0, 14), 0, 2.4, 2.6, locked=True)

# ---- the transfer bridge: open to the sky, the shell is the gangway models
L.room("bridge", "Transfer bridge", (26.2, 33.8), (0, 16), (14, 79), "none", "grate",
       [("n", 30, 2.4, 2.6), ("s", 30, 2.4, 2.6)], amb="amb_exterior", look=OUT)
L.zone("bridge", (26.2, -.5, 14.6), (33.8, 8, 79))
for z in (19, 29, 39, 49, 59):
    L.prop("exterior/gangway_10m", (X, -.004, z), 0)
L.prop("exterior/gangway_10m", (X, -.01, 65), 0)
L.prop("exterior/gangway_10m", (X, -.004, 75), 0, id="gangway_end", moves=[dict(by="!gangway", shift=[0, 0, 8])])
for z in (24, 44, 64):
    L.prop("exterior/station_truss_20m", (X, -3.6, z), 90)
L.mark("captain", X, 0, Z, 180)
# the rails that stay up until the gangway is held out
for k, x in enumerate((27.15, 29.05, 30.95, 32.85)):
    L.prop("props/railing_2m", (x, 0, 70.2), 0, solid=(1.9, 1.05, .12), id=f"gap_rail{k}", moves=[dict(by="gap_rail", shift=[0, -1.12, 0])])
# the Gate 12 end of the ship, behind and to the right
L.solid((18.6, -3, 27), (1.0, 11, 24), mat="")
L.prop("setpieces/gate12_exterior", (19.1, 0, 27), 90)
for z in (19, 23, 27, 31, 35):
    L.solid((19.15, 1.6, z), (.12, 2.2, 2.8), mat="")
    L.lamp((19.9, 2.6, z), WARM, 5, 6, radius=.1, group="liner")
L.sign("GATE 12", (19.25, 4.2, 27), 90, .9, bold=True, glow=.2)
# the transfer tube along the liner's side, where the living cross
for z in (19, 29, 39, 49, 59, 69, 79):
    # cast off, it telescopes back to the ship and clears the tender's window; behind those crossing, a lit wall, so
    # that from the bridge they are dark shapes of people against it
    for model in ("exterior/transfer_tube_10m", "setpieces/tube_backlight"):
        L.prop(model, (40.2, 2.7, z), 0, group="boarding", moves=[dict(by="tube_in", shift=[0, 0, -(z - 19) * .97])])
for z in range(18, 80, 8):
    L.lamp((40.2, 5.2, z), WARM, 3, 6, radius=.1, group="boarding")
# boarding lights along the rails
for z in range(18, 70, 8):
    for x, yaw in ((26.35, 90), (33.65, -90)):
        L.prop("props/bulkhead_lamp", (x, .55, z), yaw, group="boarding")
        L.lamp((x + (.25 if yaw > 0 else -.25), .8, z), WARM, 3.5, 5, radius=.05, group="boarding")
# first shelter and the emergency shutter
L.prop("exterior/windbreak", (X - 4.0, 0, 37), 0, solid=(7.6, 2.25, .4), id="wb0")
for x in (27.5, 32.5):
    L.solid((x, 0, 44), (2.6, 2.8, .4), mat="")
L.solid((X, 2.8, 44), (7.6, .45, .4), mat="")
L.prop("setpieces/shutter_frame", (X, 0, 44), 180)
L.door("emergency_shutter", "shutter", "props/door_slide", (X, 0, 44), 0, 2.4, 2.8, locked=True)
L.sign("EMERGENCY SHUTTER\nOPENS TO HEAT", (27.5, 2.2, 43.78), 180, .15, color=[1, .75, .2], glow=.12)
L.board("bridge_display", (X, 3.55, 43.75), 180, 24, 1, [.2, .28], text="PLEASE RETURN", glow=.7, color=AMBER)
L.solid((33.0, 0, 41), (.5, 1.0, .5), mat="")
L.prop("setpieces/rescue_sensor_stand", (33.0, 0, 41), 180)
L.prop("props/camera_eye", (33.0, 1.1, 40.95), 180)
L.sign("RESCUE\nSENSOR", (33.0, .7, 40.73), 180, .08, color=[1, .75, .2])
L.lamp((33.0, 2.1, 40.4), AMBER, 3, 4, radius=.05)
L.lamp((X, 4.0, 42), WARM, 22, 8, aim=(X, 0, 44), cone=[22, 40], radius=.15, shadow=1, fog=.7)
# windbreaks that slide from side to side
for name, z in (("wb1", 49), ("wb2", 55)):
    L.prop("exterior/windbreak", (X - 4.0, 0, z), 0, solid=(7.6, 2.25, .4), id=name, moves=[dict(by=name, shift=[8, 0, 0])])
    L.lamp((X, 3.4, z - 1), RED, 7, 7, radius=.08, group="pulse")
# one that stays where it is, and the lane beside it that the last arm can lie across
L.prop("exterior/windbreak", (X - 4.0, 0, 62.8), 0, solid=(7.6, 2.25, .4), id="wb3")
L.prop("none", (31.9, 0, 62.8), 0, solid=(3.8, 1.25, .7), id="captain_bar", when="bar")
L.lamp((31.9, 4.2, 61.6), AMBER, 14, 6, aim=(31.9, 0, 62.8), cone=[24, 44], radius=.1, shadow=1, fog=.6)
L.lamp((X, 3.4, 36), RED, 7, 7, radius=.08, group="pulse")
# supplies on both sides of the shutter
for i, (x, z, yaw) in enumerate(((26.45, 31, 90), (26.45, 58, 90))):
    L.prop("props/supply_cabinet", (x, 0, z), yaw, solid=(.8, 1.8, .4))
    L.point(f"supply_bridge{i + 1}", "use", (x + .35, 1.2, z), "Take supplies", r=.4)
L.pickup("bridge_medkit", "medkit", (27.0, .03, 46.5), yaw=40)
L.pickup("bridge_medkit2", "medkit", (27.0, .03, 59.5), yaw=-20)
# the return drives, one to each side; the housing is solid, the conductor stands clear of it
for n, x, z, turn, sx in (("01", 31.1, 67.4, -100, 31.76), ("02", 32.25, 60.2, 100, 31.59)):
    L.prop(f"machines/return_drive{'_01' if n == '01' else ''}", (x, 0, z), 180, id=f"drive{n}",
           moves=[dict(node="cover", by=f"cover{n}", turn=[0, 0, turn])])
L.solid((30.85, 0, 66.95), (1.3, 1.0, 3.0))
L.solid((32.55, 0, 59.75), (1.3, 1.0, 3.0))
L.point("cut_01", "cut", (31.76, .88, 67.23), r=.24, off=True, secs=6.6)
L.point("cut_02", "cut", (31.59, .88, 59.88), r=.24, off=True, secs=6.6)
L.prop("props/junction_box", (31.55, .9, 65.9), 90)
L.prop("props/junction_box", (31.7, .9, 58.6), -90)
L.prop("setpieces/drive_post_01", (31.55, 0, 65.9), 90)
L.prop("setpieces/drive_post_02", (31.7, 0, 58.6), -90)
L.point("lamps_01", "bridge", (31.62, 1.05, 65.9), r=.24, off=True)
L.point("lamps_02", "bridge", (31.64, 1.05, 58.6), r=.24, off=True)
L.sign("LAMPS", (31.68, .74, 65.9), 90, .06, color=[1, .75, .2])
L.sign("LAMPS", (31.55, .74, 58.6), -90, .06, color=[1, .75, .2])
# the gangway brake
L.prop("machines/gangway_brake", (27.2, 0, 66), 90, id="brake",
       moves=[dict(node="lever", by="gangway", turn=[20, 0, 0]), dict(node="drum", by="gangway", turn=[180, 0, 0])])
L.solid((26.75, 0, 66), (.6, .9, 1.1))
L.point("brake_pin", "pin", (27.29, .98, 65.57), r=.2, holds="gangway")
L.prop("props/sign_plate_rail", (26.23, 1.7, 66), 90)
L.sign("GANGWAY BRAKE\nPIN AT FULL EXTENSION", (26.24, 1.7, 66), 90, .08, color=[1, .75, .2])
# the Captain's own sensor, on its rescue shutters
L.solid((33.45, 0, 77.6), (.5, 1.55, .5), mat="")
L.prop("setpieces/captain_sensor_post", (33.45, 0, 77.6), 180)
L.lamp((33.4, 2.5, 76.9), AMBER, 4, 5, radius=.05)
# the departure bell
L.prop("props/bell", (27.2, 0, 69.0), 90, id="bell")
L.point("bell_rope", "use", (27.45, 1.15, 69.0), "Pull the bell rope", r=.35, off=True, secs=1.2)
L.lamp((27.8, 2.4, 68.4), WARM, 8, 5, radius=.08, shadow=1)
# steam where the machine works
L.emit("steam", (26.3, .2, 62), (.6, .5, 0), rate=.5, size=1.6, when="captain_run")
L.emit("steam", (33.7, .2, 72), (-.6, .5, 0), rate=.5, size=1.6, when="captain_run")
L.emit("sparks", (33.7, 1.05, 72.5), (-.4, .8, -.2), rate=1.2, when="bite")
L.emit("fog", (X, .5, 74), rate=1, size=4)
L.sound("captain_drive_loop", (X, 4, 76), .8, when="captain_run")
L.sound("captain_lens_loop", (X, 5.4, 77), .7, when="captain_run")
# the liner's flank, the tender below, and the light off the planet
L.prop("exterior/liner_hull", (60, -4, 40), -90, group="liner")
L.prop("exterior/tender", (30, -9, 90), 90)
# the far end of the hull, lit so that it reads as ship against the ring
L.lamp((-20, 60, -150), COLD, 60000, 240, aim=(60, 20, -100), cone=[20, 40], radius=4)
L.lamp((8, 22, 76), COLD, 1500, 60, aim=(31, 0, 62), cone=[26, 44], radius=2, shadow=2, fog=.5)
L.lamp((14, 14, 30), COLD, 380, 40, aim=(30, 0, 36), cone=[28, 46], radius=1.5, shadow=1, fog=.4)
L.lamp((X, 9, 68), RED, 26, 18, aim=(X, 0, 67), cone=[18, 34], radius=.6, shadow=1, fog=.7, group="eye")

# ---- the way into the tender
L.room("tube", "Gangway tube", (28.2, 31.8), (0, 3), (79, 92), "tube", "rubber",
       [("n", 30, 2.4, 2.6), ("s", 30, 2.4, 2.6)], amb="amb_exterior")
L.zone("tube", (28.2, -.5, 80), (31.8, 3, 92))
for z in (82, 86.5, 90.5):
    L.ceiling(30, 2.95, z, 90, power=16, range=6)
L.lamp((30, 2.8, 89.6), WARM, 26, 5, aim=(30, 1.2, 92), cone=[34, 56], radius=.1)
L.sign("RESCUE TENDER", (30, 2.76, 91.95), 180, .16, color=[.05, .045, .04])
L.door("tender_hatch", "pressure", "props/door_pressure", (30, 0, 79), 0, 2.4, 2.6, locked=True)

L.room("tender", "Rescue tender", (26, 40), (0, 3.2), (92, 104), "cabin", "rubber",
       [("n", 30, 2.4, 2.6), ("n", 35.8, 7.4, 2.2, dict(sill=.6, glass=True, clear=True))], amb="amb_tender")
L.zone("aboard", (26, -.5, 92.8), (40, 3, 104))
L.door("tender_door", "pressure", "props/door_pressure", (30, 0, 92), 0, 2.4, 2.6, locked=True)
L.ceiling(29, 3.15, 98.5, 0, power=40, range=9, shadow=1)
L.ceiling(36, 3.15, 98.5, 0, power=32, range=9, shadow=1)
for x in (31.5, 38):
    L.lamp((x, 2.5, 102.6), WARM, 7, 5, radius=.1)
L.lamp((42.5, 5.2, 83), COLD, 160, 20, aim=(35.5, 0, 97), cone=[14, 26], radius=.6, shadow=2, fog=.4)
L.lamp((38.05, 2.6, 93.25), WARM, 3, 4, aim=(38.05, 0, 92.85), cone=[28, 46], radius=.1, shadow=1)
L.lamp((38.25, 2.3, 92.65), WARM, 9, 3.5, aim=(38.25, 0, 92.65), cone=[22, 38], radius=.06, shadow=1)
L.board("aboard", (27.5, 1.95, 92.04), 0, 11, 1, [.17, .25], text="ABOARD 000", glow=.7, color=AMBER)
L.mark("mara_tender", 38.85, 0, 92.75, 180)  # at the window's right end, clear of the view
L.mark("ivo_tender", 30.0, 0, 101.6, 0)
L.mark("ivo_release", 27.0, 0, 97.0, -90)
L.by("case_rest", "mara_tender", .60, .10, 90)
L.prop("luggage/suitcase_eli", (38.25, 0, 92.65), 270, id="case_eli", gone=("tag", ""))
L.prop("props/lever_box", (26.15, .95, 97), 90, id="release", moves=[dict(node="lever", by="release", turn=[55, 0, 0])])
L.sign("RELEASE", (26.02, 1.75, 97), 90, .1, color=[1, .75, .2])
for x in (29.5, 34.0, 38.0):
    L.bench(x, 103.3, 180)
L.prop("luggage/duffel", (27.0, 0, 102.6), 70)

# ---- what is left: one window of the ship, and the board in it
# It burns far off down the flank until the liner is dark. Then the tender drifts: that view falls away below, and the
# same window comes by close, square to the tender's own, so that the whole of the board can be read.
NEAR, FAR = (36.9, 4.05, 83.6), (50.5, 8.0, 59.7)
YAW, FAR_YAW = 6, -16
t, d = math.radians(YAW), [b - a for a, b in zip(NEAR, FAR)]
away = r3([d[0] * math.cos(t) - d[2] * math.sin(t), d[1], d[0] * math.sin(t) + d[2] * math.cos(t)])
L.prop("setpieces/liner_window_section", NEAR, YAW, id="last_window",
       moves=[dict(by="!swap", shift=away, turn=[0, FAR_YAW - YAW, 0]), dict(by="sink", shift=[0, -30, 0]),
              dict(by="swap", shift=[30, 30, 0]), dict(by="slide", shift=[-30, 0, 0]),
              dict(node="win_dim", by="bank_2_out", shift=[0, 0, -.1]), dict(node="win_bright", by="bank_3_out", shift=[0, 0, -.1])])
L.board("last_board", (NEAR[0] + .05 * math.sin(t), NEAR[1], NEAR[2] + .05 * math.cos(t)), YAW, 22, 2, [.5, .74],
        text="ARRIVALS", glow=1.0, color=AMBER, on="last_window")
L.lamp((50.1, 11.2, 62.5), WARM, 40, 8, aim=(50.5, 8, 59.5), cone=[36, 56], radius=.4)
L.lamp((36.5, 7.25, 86.35), WARM, 50, 10, aim=(36.9, 4.0, 83.6), cone=[36, 56], radius=.4, group="drift_lamp")
L.save()
