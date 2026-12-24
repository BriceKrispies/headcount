"""The winter garden's sundial, the rail its sun runs on, and the sun.

python tools/blend.py assets_src/blender/garden.py [names...] [--preview]
Authoring space as in fittings.py: metres, Z up, front faces -Y. All three share one origin, on the floor under the
middle of the dial, so that the sun turns about it. A way `a` is in the engine's degrees: 0 is its +Z, 90 its +X.
"""
import math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hc
from furnishings import box, cyl, lathe, tube, one, cam

TOP = .74       # the plate
HOURS = {6: 210, 19: 330}   # where the shadow lies
RAIL_R, RAIL_Z = 2.6, 3.35


def way(a, r, z=0.0):
    a = math.radians(a)
    return (r * math.sin(a), -r * math.cos(a), z)


def hour(h): return HOURS[6] + (HOURS[19] - HOURS[6]) * (h - 6) / 13


def sundial():
    p = [lathe([(0, 0), (.62, 0), (.64, .03), (.6, .07), (.46, .1), (.3, .17), (.22, .3), (.21, .5), (.3, .62), (.52, .67), (0, .67)], mat="dark_enamel", sides=64),
         lathe([(.215, .3), (.25, .32), (.215, .34)], mat="brass", sides=48), lathe([(.225, .5), (.255, .52), (.225, .54)], mat="brass", sides=48),
         lathe([(0, .66), (1.02, .66), (1.13, .68), (1.15, .705), (1.15, .73), (1.12, .755), (1.08, .752), (1.06, TOP), (0, TOP)], mat="brass", sides=96),
         lathe([(1.005, TOP), (1.0, TOP + .004), (.985, TOP + .004), (.98, TOP)], mat="dark_enamel", sides=96),
         lathe([(.355, TOP), (.35, TOP + .004), (.342, TOP + .004), (.337, TOP)], mat="dark_enamel", sides=96)]
    for h in range(6, 20):
        a = hour(h)
        p.append(box((.012, .1 if h not in (7, 12, 16, 19) else .16, .004), way(a, .93 if h not in (7, 12, 16, 19) else .9, TOP + .002), "dark_enamel", 0, (0, 0, a)))
        p.append(hc.text(str(h), .05, way(a, 1.035, TOP + .001), (0, 0, a), "dark_enamel", name="t"))
    for h, word in ((7, "BREAKFAST"), (12, "LUNCH"), (16, "TEA"), (19, "DINNER")):
        a = hour(h)
        plate = "red_paint" if h == 19 else "dark_enamel"
        p.append(box((.33, .1, .012), way(a, .76, TOP + .006), plate, .004, (0, 0, a)))
        p.append(hc.text(word, .043, way(a, .76, TOP + .0125), (0, 0, a), "sign_paint", name="t"))
    # the cell that the dining doors listen to
    p += [lathe([(.062, TOP), (.06, TOP + .014), (.046, TOP + .016), (.044, TOP + .006)], way(hour(19), .6), "brushed_steel", 32),
          lathe([(0, TOP + .012), (.03, TOP + .011), (.045, TOP + .006)], way(hour(19), .6), "glass_amber", 28)]
    p.append(hc.text("THE DOORS KEEP THE HOURS OF THE DIAL", .038, way(270, .47, TOP + .001), (0, 0, 270), "dark_enamel", name="t"))
    # a rocket for a gnomon
    p += [lathe([(0, TOP), (.17, TOP), (.18, TOP + .012), (.12, TOP + .03), (0, TOP + .03)], mat="dark_enamel", sides=40),
          lathe([(.03, TOP + .05), (.055, TOP + .075), (.05, TOP + .1), (.07, TOP + .2), (.078, TOP + .32), (.068, TOP + .45), (.042, TOP + .56), (.012, TOP + .64), (0, TOP + .65)], mat="brass", sides=40),
          lathe([(.072, TOP + .2), (.079, TOP + .21), (.081, TOP + .235), (.076, TOP + .245)], mat="red_paint", sides=40),
          lathe([(0, 0), (.02, 0), (.022, .006), (.016, .012), (0, .012)], (0, -.077, TOP + .36), "dark_enamel", 24, (90, 0, 0))]
    for k in range(3):
        a = 90 + 120 * k
        fin = hc.prism([(.045, .22), (.075, .2), (.14, .06), (.14, .02), (.115, .02), (.05, .1)], .012, (0, 0, TOP), (0, 0, a - 90), "red_paint", .003, 1)
        p.append(fin)
    return hc.join("furniture/sundial", p)


def sun_rail():
    a0, a1 = HOURS[6] - 180 - 12, HOURS[19] - 180 + 12
    arc = [way(a0 + (a1 - a0) * i / 40, RAIL_R, RAIL_Z + .16) for i in range(41)]
    p = [tube(arc, .035, "brass", 12), tube([(x * .955, y * .955, z + .02) for x, y, z in arc], .012, "dark_steel", 8)]
    for i in (0, 10, 20, 30, 40):
        x, y, z = arc[i]
        p += [tube([(x, y, z), (x, y, 6.0)], .014, "dark_steel", 8), cyl(.07, .02, (x, y, 5.99), "brass"), cyl(.05, .08, (x, y, z), "brass")]
    for i in (0, 40):
        x, y, z = arc[i]
        p.append(hc.sphere(.055, (x, y, z), mat="brass", rings=10))
    return hc.join("furniture/sun_rail", p)


def sun_lamp():
    """At rest it hangs where the morning puts it; the level turns it about the dial."""
    a = HOURS[6] - 180
    x, y, z = way(a, RAIL_R, RAIL_Z)
    down = math.degrees(math.atan2(RAIL_Z - TOP, RAIL_R))
    # a shade that opens toward the dial: built along -Y, dipped, then turned
    q = [lathe([(.02, -.2), (.09, -.19), (.13, -.12), (.24, .06), (.25, .075), (.235, .075), (.12, -.1), (0, -.13)], (0, 0, 0), "brass", 48, (90, 0, 0)),
         lathe([(0, .055), (.12, .045), (.2, .02), (.222, .0)], (0, 0, 0), "lamp_amber", 40, (90, 0, 0)),
         cyl(.05, .1, (0, .22, 0), "dark_enamel", (90, 0, 0))]
    for k in range(4):
        t = math.tau * k / 4
        q.append(tube([(.235 * math.cos(t), -.07, .235 * math.sin(t)), (0, -.1, 0)], .006, "dark_steel", 6))
    lamp = hc.join("lamp", q)
    # its mouth looks along -Y; the dial lies the other way from `a`
    hc.move(lamp, (x, y, z), (down, 0, a + 180))
    p = [lamp, box((.16, .1, .07), (x, y, z + .2), "dark_enamel", .012, (0, 0, a)), tube([(x, y, z + .17), (x, y, z + .02)], .018, "dark_steel", 8)]
    for s in (-1, 1):
        d = way(a + 90, .06 * s)
        p.append(cyl(.035, .02, (x + d[0], y + d[1], z + .205), "brushed_steel", (90, 0, a)))
    root = hc.join("furniture/sun_lamp", p)
    return root


BUILDERS = {
    "furniture/sundial": one(sundial, cam(2.6, 1.9, .5), ((-1.7, -.7, 2.0), (0, 0, .7), 42)),
    "furniture/sun_rail": one(sun_rail, ((-3.5, -5, 1.6), (.8, 0, 3.6), 50), floor=False),
    "furniture/sun_lamp": one(sun_lamp, ((-.6, 1.2, 2.2), (1.3, -2.25, 3.35), 42), floor=False),
}

if __name__ == "__main__":
    hc.main(BUILDERS)
