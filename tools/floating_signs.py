"""List lettering that has nothing behind it: no wall, solid, door or model within a hand's breadth."""
import glob, json, math, os, struct
from functools import lru_cache

HAND = .12


@lru_cache(None)
def parts(model):
    """Every mesh of a model as (world matrix, low, high) at rest."""
    path = f"assets/models/{model}.glb"
    if not os.path.exists(path): return []
    b = open(path, "rb").read(); j = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
    out = []

    def rot(q, v):
        x, y, z, w = q; t = [2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])]
        return [v[0] + w * t[0] + y * t[2] - z * t[1], v[1] + w * t[1] + z * t[0] - x * t[2], v[2] + w * t[2] + x * t[1] - y * t[0]]

    def walk(n, chain):
        n = j["nodes"][n]; chain = [(n.get("translation", [0, 0, 0]), n.get("rotation", [0, 0, 0, 1]), n.get("scale", [1, 1, 1]))] + chain
        if "mesh" in n:
            for p in j["meshes"][n["mesh"]]["primitives"]:
                a = j["accessors"][p["attributes"]["POSITION"]]; c = []
                for k in range(8):
                    v = [a["max" if k >> i & 1 else "min"][i] for i in range(3)]
                    for t, q, s in chain: v = [x + y for x, y in zip(rot(q, [x * y for x, y in zip(v, s)]), t)]
                    c.append(v)
                out.append(([min(v[i] for v in c) for i in range(3)], [max(v[i] for v in c) for i in range(3)]))
        for k in n.get("children", []): walk(k, chain)
    for r in j["scenes"][0]["nodes"]: walk(r, [])
    return out


def local(p, at, yaw):
    a = math.radians(yaw); x, z = p[0] - at[0], p[2] - at[2]
    return [x * math.cos(a) - z * math.sin(a), p[1] - at[1], x * math.sin(a) + z * math.cos(a)]


def near(p, lo, hi, m): return all(lo[i] - m <= p[i] <= hi[i] + m for i in range(3))


for path in sorted(glob.glob("assets/data/levels/ch*.json")):
    d = json.load(open(path, encoding="utf8"))
    for s in d["signs"]:
        a = math.radians(s["yaw"]); p = [s["at"][0] - math.sin(a) * HAND / 2, s["at"][1], s["at"][2] - math.cos(a) * HAND / 2]
        m = HAND / 2
        walled = any(r["style"] != "none" and any(abs(s["at"][i] - r[e][i]) < HAND for e in ("min", "max") for i in (0, 2))
                     and near(s["at"], r["min"], r["max"], HAND) for r in d["rooms"])
        solid = any(o["mat"] and near(local(p, o["at"], o["yaw"]), [-o["size"][0] / 2, 0, -o["size"][2] / 2], [o["size"][0] / 2, o["size"][1], o["size"][2] / 2], m) for o in d["solids"])
        door = any(near(local(p, o["at"], o["yaw"]), [-o["w"] / 2 - .5, 0, -.3], [o["w"] / 2 + .5, o["h"] + .6, .3], m) for o in d["doors"])
        prop = any(near(q, lo, hi, m) for o in d["props"] for q in [local(p, o["at"], o["yaw"])] for lo, hi in parts(o["model"]))
        if not (walled or solid or door or prop): print(d["id"], repr(s["text"]), s["at"], s["yaw"])
