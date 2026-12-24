"""Small helpers for writing level files. A level script builds one dict and saves assets/data/levels/<id>.json."""
import json, math, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CREAM, AMBER, WARM, COLD, RED, MINT = [.82, .76, .62], [1, .56, .14], [1, .66, .36], [.55, .72, 1], [1, .18, .08], [.72, .95, .88]


def r3(v):
    return [round(float(x), 4) for x in v]


class Level:
    def __init__(self, id, title, chapter):
        self.d = dict(id=id, title=title, chapter=chapter, rooms=[], solids=[], ramps=[], props=[], lamps=[], doors=[], zones={}, marks={},
                      paths={}, points=[], signs=[], boards=[], emitters=[], sounds=[], pickups=[])

    def room(self, id, name, x, y, z, style, floor, openings=(), **kw):
        """x, y, z are (low, high). openings: (wall, at, width, height, extras)"""
        ops = []
        for o in openings:
            e = dict(wall=o[0], at=o[1], w=o[2], h=o[3])
            e.update(o[4] if len(o) > 4 else {})
            ops.append(e)
        self.d["rooms"].append(dict(id=id, name=name, min=r3([x[0], y[0], z[0]]), max=r3([x[1], y[1], z[1]]), style=style, floor=floor, openings=ops, **kw))

    def solid(self, at, size, yaw=0, mat="", id=""):
        self.d["solids"].append(dict(at=r3(at), size=r3(size), yaw=yaw, mat=mat, id=id))

    def ramp(self, a, b, width, stairs=True):
        self.d["ramps"].append({"from": r3(a), "to": r3(b), "width": width, "stairs": stairs})

    def prop(self, model, at, yaw=0, solid=None, **kw):
        self.d["props"].append(dict(model=model, at=r3(at), yaw=yaw, **({"solid": r3(solid)} if solid else {}), **kw))

    def lamp(self, at, color, power, range, aim=None, cone=None, **kw):
        e = dict(at=r3(at), color=color, power=power, range=range, **kw)
        if aim:
            e.update(aim=r3(aim), cone=cone or [28, 42])
        self.d["lamps"].append(e)

    def door(self, id, kind, model, at, yaw, w, h, **kw):
        self.d["doors"].append(dict(id=id, kind=kind, model=model, at=r3(at), yaw=yaw, w=w, h=h, **kw))

    def zone(self, id, a, b):
        self.d["zones"][id] = [r3([min(p, q) for p, q in zip(a, b)]), r3([max(p, q) for p, q in zip(a, b)])]

    def mark(self, id, x, y, z, yaw=0):
        self.d["marks"][id] = [x, y, z, yaw]

    def by(self, id, mark, dx, dz, turn=0):
        """A mark placed from another one: dx to that one's left, dz ahead of it."""
        x, y, z, a = self.d["marks"][mark]
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        self.mark(id, round(x + dx * c + dz * s, 3), y, round(z - dx * s + dz * c, 3), a + turn)

    def point(self, id, kind, at, prompt="", r=.3, **kw):
        self.d["points"].append(dict(id=id, kind=kind, at=r3(at), prompt=prompt, r=r, **kw))

    def pickup(self, id, item, at, count=1, yaw=0, **kw):
        self.d["pickups"].append(dict(id=id, item=item, at=r3(at), count=count, yaw=yaw, **kw))

    def sign(self, text, at, yaw, size, **kw):
        self.d["signs"].append(dict(text=text, at=r3(at), yaw=yaw, size=size, **kw))

    def board(self, id, at, yaw, columns, rows, tile, **kw):
        self.d["boards"].append(dict(id=id, at=r3(at), yaw=yaw, columns=columns, rows=rows, tile=tile, **kw))

    def emit(self, kind, at, dir=(0, 1, 0), **kw):
        self.d["emitters"].append(dict(kind=kind, at=r3(at), dir=r3(dir), **kw))

    def sound(self, sound, at, gain=1, **kw):
        self.d["sounds"].append(dict(sound=sound, at=r3(at), gain=gain, **kw))

    # furniture with its light and its collider
    def bench(self, x, z, yaw=0, y=0):
        self.prop("props/bench4", (x, y, z), yaw, solid=(2.5, .5, .85))

    def globe(self, x, z, y=0, power=5, range=7, **kw):
        self.prop("props/globe_lamp", (x, y, z), 0, solid=(.2, 1.5, .2), **({"group": kw["group"]} if "group" in kw else {}))
        self.lamp((x, y + 1.42, z), WARM, power, range, radius=.13, **kw)

    def ceiling(self, x, y, z, yaw=0, color=WARM, power=14, range=9, cone=(20, 74), **kw):
        self.prop("props/ceiling_strip", (x, y, z), yaw, **({"group": kw["group"]} if "group" in kw else {}))
        self.lamp((x, y - .12, z), color, power, range, aim=(x, y - 3, z), cone=list(cone), **kw)

    def rail(self, a, b, y=0):
        """A run of railing between two (x, z) points."""
        dx, dz = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dz)
        yaw = -math.degrees(math.atan2(dz, dx))
        k = max(1, round(n / 2))
        for i in range(k):
            t = (i + .5) / k
            self.prop("props/railing_2m", (a[0] + dx * t, y, a[1] + dz * t), yaw)
        self.solid(((a[0] + b[0]) / 2, y, (a[1] + b[1]) / 2), (n, 1.05, .08), yaw)

    def save(self):
        # a small light finds every supply cabinet
        for q in [q for q in self.d["points"] if q["id"].startswith("supply")]:
            self.lamp((q["at"][0], q["at"][1] + 1.05, q["at"][2]), [1, .72, .42], 3.5, 3.5, radius=.06)
        d = {k: v for k, v in self.d.items() if v or k in ("rooms",)}
        out = os.path.join(ROOT, "assets", "data", "levels", d["id"] + ".json")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        def lines(v, k):
            if isinstance(v, list) and v and isinstance(v[0], dict):
                return "[\n" + ",\n".join("  " + json.dumps(e) for e in v) + "\n]"
            if k in ("zones", "marks", "paths"):
                return "{\n" + ",\n".join("  " + json.dumps(a) + ": " + json.dumps(b) for a, b in v.items()) + "\n}"
            return json.dumps(v)
        with open(out, "w", newline="\n", encoding="utf-8") as f:
            f.write("{\n" + ",\n".join(json.dumps(k) + ": " + lines(v, k) for k, v in d.items()) + "\n}\n")
        print(d["id"], {k: len(v) for k, v in d.items() if isinstance(v, (list, dict))})


def rounded_loop(x0, x1, z0, z1, r, y, step=.4):
    """A closed rounded rectangle, starting at the north end of the east side and heading south (+z), then west."""
    out = []
    def line(a, b):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 2))
        for i in range(n):
            out.append([a[0] + (b[0] - a[0]) * i / n, y, a[1] + (b[1] - a[1]) * i / n])
    def arc(cx, cz, a0):
        n = int(r * math.pi / 2 / step)
        for i in range(n):
            a = a0 + math.pi / 2 * i / n
            out.append([cx + r * math.cos(a), y, cz + r * math.sin(a)])
    line((x1, z0 + r), (x1, z1 - r)); arc(x1 - r, z1 - r, 0)
    line((x1 - r, z1), (x0 + r, z1)); arc(x0 + r, z1 - r, math.pi / 2)
    line((x0, z1 - r), (x0, z0 + r)); arc(x0 + r, z0 + r, math.pi)
    line((x0 + r, z0), (x1 - r, z0)); arc(x1 - r, z0 + r, 1.5 * math.pi)
    return [r3(p) for p in out]
