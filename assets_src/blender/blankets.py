"""The blankets the three wards wear: for each body one hung for the huddle, one for the bench and one for walking.

python tools/blend.py assets_src/blender/blankets.py [names...] [--preview] [--no-export]
Reads assets/models/people/survivor_<letter>.glb, so raise the people first. A blanket's vertices are in the frame of
that person's chest joint: the game draws it at the joint, and it leans and turns with whoever wears it.

The cloth is laid taut from the neck over whatever stands furthest out on the way down, and hangs straight from there,
so it rests on the shoulders and no pose it was cut for reaches through it. Folds and thickness only add outward.
"""
import json, math, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import hc
import numpy as np

# Who wears one (Ruth's is part of her) and in what colour.
LETTERS = {"a": "cloth_oxblood", "c": "cloth_blanket", "d": "cloth_canvas", "e": "cloth_blanket", "f": "cloth_canvas",
           "g": "cloth_oxblood"}
# For each way of wearing it: the clips it is seen in, how far below the hips it falls (metres, negative is above),
# how far below the neck the hands draw it together, and how far each front edge has parted at the hem (degrees).
CUTS = {"": (("wait_huddle",), .27, .23, 24), "_sit": (("sit",), .07, .17, 62),
        "_walk": (("walk", "look_back", "idle"), .14, .2, 34)}
ACROSS, DOWN = 96, 34
CLEAR, THICK, NECK_OPEN = .012, .016, 38.0


def read(path):
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    doc, blob = json.loads(raw[20:20 + n]), raw[28 + n:]

    def array(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a["componentType"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        step = view.get("byteStride", 0) or wide * np.dtype(kind).itemsize
        rows = [np.frombuffer(blob, kind, wide, start + k * step) for k in range(a["count"])]
        out = np.array(rows, np.float64)
        return out / np.iinfo(kind).max if a.get("normalized") else out

    return doc, array


def matrix(t, r, s):
    x, y, z, w = np.array(r) / np.linalg.norm(r)
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(s)
    m[:3, 3] = t
    return m


def person(letter):
    """The node names, the world matrices and skinned points of a person at any moment of a clip."""
    doc, array = read(os.path.join(hc.MODELS, "people", f"survivor_{letter}.glb"))
    nodes = doc["nodes"]
    names = [n.get("name", "") for n in nodes]
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    skin = doc["skins"][0]
    joints = skin["joints"]
    bind = array(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    points, bones, weights = [], [], []
    for n in nodes:
        if "mesh" in n and "skin" in n:
            for p in doc["meshes"][n["mesh"]]["primitives"]:
                a = p["attributes"]
                points.append(array(a["POSITION"]))
                bones.append(array(a["JOINTS_0"]).astype(int))
                weights.append(array(a["WEIGHTS_0"]))
    points, bones, weights = np.concatenate(points), np.concatenate(bones), np.concatenate(weights)
    points = np.c_[points, np.ones(len(points))]
    # The head is left out: a blanket goes round the shoulders under it.
    above = [k for k, j in enumerate(joints) if names[j].split("_")[0] in ("head", "jaw", "eye", "lid", "brow", "mouth")]
    body = (weights * np.isin(bones, above)).sum(1) < .5
    clips = {}
    for c in doc["animations"]:
        clips[c["name"]] = [(ch["target"]["node"], ch["target"]["path"], array(c["samplers"][ch["sampler"]]["input"])[:, 0],
                             array(c["samplers"][ch["sampler"]]["output"])) for ch in c["channels"]]

    def at(clip, share):
        pose = [[n.get("translation", [0, 0, 0]), n.get("rotation", [0, 0, 0, 1]), n.get("scale", [1, 1, 1])] for n in nodes]
        end = max(times[-1] for _, _, times, _ in clips[clip])
        for node, path, times, values in clips[clip]:
            k = {"translation": 0, "rotation": 1, "scale": 2}.get(path)
            if k is None:
                continue
            t = share * end
            j = int(np.clip(np.searchsorted(times, t, "right") - 1, 0, len(times) - 1))
            a, b = values[j], values[min(j + 1, len(times) - 1)]
            u = 0.0 if j + 1 >= len(times) else float(np.clip((t - times[j]) / (times[j + 1] - times[j]), 0, 1))
            if k == 1 and np.dot(a, b) < 0:
                b = -b
            pose[node][k] = a + (b - a) * u
        world = {}

        def solve(i):
            if i not in world:
                m = matrix(*pose[i])
                world[i] = solve(parent[i]) @ m if i in parent else m
            return world[i]

        for i in range(len(nodes)):
            solve(i)
        mats = np.array([world[j] for j in joints]) @ bind
        skinned = np.zeros((len(points), 3))
        for s in range(4):
            skinned += weights[:, s:s + 1] * np.einsum("nij,nj->ni", mats[bones[:, s]], points)[:, :3]
        return world, skinned[body]

    return names, at


def over(d, r, start, grid):
    """Cloth let fall from (0, start) past the points (d below the neck, r out): how far out it is at each grid depth."""
    hull = [(0.0, start)]
    for x, y in sorted(zip(d, r)):
        if x < 0 or y <= hull[-1][1]:
            continue
        while len(hull) > 1:
            (ax, ay), (bx, by) = hull[-2], hull[-1]
            if (by - ay) * (x - ax) <= (y - ay) * (bx - ax):
                hull.pop()
            else:
                break
        hull.append((x, y))
    xs, ys = zip(*hull)
    return np.interp(grid, xs, ys)


def blanket(letter, cut):
    clips, below, clasp, parted = CUTS[cut]
    names, at = person(letter)
    chest, neck, hips = (names.index(n) for n in ("chest", "neck", "hips"))
    world, _ = at(clips[0], 0.0)
    held = world[chest]
    top, low = world[neck][1, 3] + .012, world[hips][1, 3] - below
    middle = held[[0, 2], 3]
    cloud = []
    for clip in clips:
        for share in np.linspace(0, .97, 12):
            w, points = at(clip, share)
            # Everything as it lies against the chest, set back in the pose the blanket is cut in.
            m = held @ np.linalg.inv(w[chest])
            cloud.append(points @ m[:3, :3].T + m[:3, 3])
    p = np.concatenate(cloud)
    p = p[(p[:, 1] < top + .02) & (p[:, 1] > low - .07)]
    d = p[:, [0, 2]] - middle
    out = np.hypot(d[:, 0], d[:, 1]) + CLEAR
    # Straight behind is zero; the person faces +Z. Depth is measured down from the top of the neck.
    round_ = np.arctan2(d[:, 0], -d[:, 1])
    deep = np.maximum(top - p[:, 1], 0)
    depths = np.linspace(0, top - low + .08, 90)
    bearings = np.linspace(-math.pi, math.pi, 73)
    field = np.zeros((len(bearings), len(depths)))
    for i, g in enumerate(bearings):
        near = np.abs((round_ - g + math.pi) % (2 * math.pi) - math.pi) < .13
        collar = out[near & (deep < .03)]
        field[i] = over(deep[near], out[near], min(max(collar.max(initial=0), .07), .15), depths)
    # Drawn taut sideways as well: hollows between one bearing and the next are bridged, never cut into.
    clear = field.copy()
    for _ in range(14):
        side = (np.roll(field[:-1], 1, 0) + np.roll(field[:-1], -1, 0)) / 2
        field[:-1] = np.maximum(clear[:-1], (field[:-1] + side) / 2)
        field[-1] = field[0]
    seed = ord(letter)

    def radius(g, depth):
        g = (g + math.pi) % (2 * math.pi) - math.pi
        x = (g + math.pi) / (2 * math.pi) * (len(bearings) - 1)
        i = min(int(x), len(bearings) - 2)
        a, b = (np.interp(depth, depths, field[k]) for k in (i, i + 1))
        return a + (b - a) * (x - i)

    middle_layer = np.zeros((DOWN + 1, ACROSS + 1, 3))
    for i in range(ACROSS + 1):
        u = 2 * i / ACROSS - 1
        g = u * math.pi
        # An uneven hem, and the two front corners hanging lower than the rest.
        hem = (top - low) + .028 * math.sin(3 * g + seed) + .016 * math.sin(7 * g + 2 * seed) + .055 * abs(u) ** 6
        line = np.linspace(0, hem, 120)
        out_ = np.array([radius(g, x) for x in line])
        # Rows are spaced along the cloth, not by height, so that it has as many on the shoulders as it needs.
        long = np.concatenate([[0], np.cumsum(np.hypot(np.diff(line), np.diff(out_)))])
        for j in range(DOWN + 1):
            depth = float(np.interp(long[-1] * j / DOWN, long, line))
            if depth < clasp:
                open_ = NECK_OPEN * (1 - depth / clasp) ** 1.2
            else:
                open_ = parted * min((depth - clasp) / max(hem - clasp, .01), 1) ** .8
            # Where the hands have it the edges pass one another.
            a = u * math.radians(180 + 3 - open_)
            r0 = radius(a, depth)
            # The way out of the cloth here: square to the line it falls along.
            slope = (radius(a, depth + .02) - radius(a, max(depth - .02, 0))) / (.02 + min(depth, .02))
            n_out, n_up = 1 / math.hypot(1, slope), slope / math.hypot(1, slope)
            fall = min(depth / hem, 1)
            # Folds run down and forward from the two shoulder points; a few soft ones hang down the back.
            lean = abs(a) - 1.6
            ridge = (.5 + .5 * math.sin(8 * lean + 5 * fall * math.copysign(1, a) * math.copysign(1, lean) + seed)) ** 2
            small = .5 + .5 * math.sin(19 * a + 3 * math.sin(2 * a + seed) + 4 * fall)
            fold = (.052 * ridge + .012 * small) * min(max(depth - .05, 0) / .25, 1)
            # One front edge lies over the other.
            lap = .014 * max(u, 0) ** 8
            r = r0 + (fold + lap) * n_out
            y = top - depth + (fold + lap) * n_up
            middle_layer[j, i] = (middle[0] + r * math.sin(a), y, middle[1] - r * math.cos(a))
    # The sheet's own outward direction, to give it thickness.
    along = np.gradient(middle_layer, axis=0)
    across = np.gradient(middle_layer, axis=1)
    normal = np.cross(across, along)
    normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-9)
    outward = middle_layer - np.array([middle[0], top - .3, middle[1]])
    normal *= np.sign((normal * outward).sum(2).mean())
    # The edges are turned over and lie thicker than the middle.
    thick = np.full((DOWN + 1, ACROSS + 1, 1), THICK)
    thick[-2:, :] = thick[:, :2] = thick[:, -2:] = THICK * 1.5
    back = np.linalg.inv(held)
    verts = []
    for sheet_ in (middle_layer + normal * thick, middle_layer):
        for q in sheet_.reshape(-1, 3):
            v = back @ np.array([*q, 1])
            # Blender's Z up and front -Y from the engine's Y up and front +Z.
            verts.append((v[0], -v[2], v[1]))
    row, sheet = ACROSS + 1, (DOWN + 1) * (ACROSS + 1)
    bm = bmesh.new()
    made = [bm.verts.new(v) for v in verts]

    def face(*k):
        bm.faces.new([made[i] for i in k])

    for j in range(DOWN):
        for i in range(ACROSS):
            a = j * row + i
            face(a, a + row, a + row + 1, a + 1)
            face(sheet + a, sheet + a + 1, sheet + a + row + 1, sheet + a + row)
    for i in range(ACROSS):
        for j, turn in ((0, False), (DOWN, True)):
            a = j * row + i
            k = (a, a + 1, sheet + a + 1, sheet + a)
            face(*(k[::-1] if turn else k))
    for j in range(DOWN):
        for i, turn in ((0, True), (ACROSS, False)):
            a = j * row + i
            k = (a, a + row, sheet + a + row, sheet + a)
            face(*(k[::-1] if turn else k))
    o = hc.from_bmesh(bm, f"blanket_{letter}{cut}", LETTERS[letter], smooth=70, recalc=False)
    return hc.join(f"furniture/blanket_{letter}{cut}", [o])


BUILDERS = {f"furniture/blanket_{c}{k}": (lambda c=c, k=k: blanket(c, k)) for c in LETTERS for k in CUTS}

if __name__ == "__main__":
    hc.main(BUILDERS)
