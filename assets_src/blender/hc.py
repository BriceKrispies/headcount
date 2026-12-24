"""Shared modelling library for every HEADCOUNT asset script. Runs inside Blender 4.5 (see tools/blend.py).

Authoring space is Blender's: metres, Z up, a model's FRONT faces -Y. The GLB exporter turns that into the engine's
Y up, front +Z. Origins sit where the engine places the model: on the floor under it, or at a pivot.

A model is a tree of objects. Every object becomes a named node the game can move (a lever, a jaw, a wheel), so set an
object's origin at its pivot. Empties made with `socket` become named attachment points.

Vertex colour carries masks, not colour: R = occlusion, G = edge wear (reveals the material's `under`), B = grime,
A = tint strength (1 = the material's own colour). `finish` fills them. Materials are named from
assets/data/materials.json; textures tile in metres through box-projected UVs.
"""
import json, math, os, random, sys
import bmesh, bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector, noise
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MATERIALS = json.load(open(os.path.join(ROOT, "assets", "data", "materials.json")))
MODELS = os.path.join(ROOT, "assets", "models"); PREVIEWS = os.path.join(ROOT, "evidence", "previews"); FONTS = os.path.join(ROOT, "assets", "fonts")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name):
    if name not in MATERIALS and not name.startswith("tex_"): raise KeyError(f"material '{name}' is not in materials.json")
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def _rot(r): return Euler([math.radians(a) for a in r]).to_matrix().to_4x4()


def from_bmesh(bm, name, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=35, recalc=True):
    """recalc=False for open sheets: Blender guesses their outside, and can guess wrong."""
    me = bpy.data.meshes.new(name)
    if recalc: bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free(); me.materials.append(material(mat))
    me.transform(Matrix.Translation(loc) @ _rot(rot)); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    me.shade_smooth()
    if smooth: me.set_sharp_from_angle(angle=math.radians(smooth))
    return o


def _bevel(bm, width, segments=2, angle=30):
    if width <= 0: return
    edges = [e for e in bm.edges if e.calc_face_angle(0) > math.radians(angle)]
    r = bmesh.ops.bevel(bm, geom=edges, offset=width, segments=segments, affect="EDGES", profile=.5, clamp_overlap=True)


# ---- parts: each returns a new object. Join them with `join`. rot is XYZ degrees. ----
def box(size, loc=(0, 0, 0), rot=(0, 0, 0), mat="cream_enamel", bevel=.004, segments=2, name="box", taper=(1, 1)):
    """Bevelled box centred on loc. taper scales the top face in x, y. Always bevel: a sharp edge catches no light."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        k = taper if v.co.z > 0 else (1, 1); v.co = Vector((v.co.x * size[0] * k[0], v.co.y * size[1] * k[1], v.co.z * size[2]))
    _bevel(bm, min(bevel, min(size) * .45), segments); return from_bmesh(bm, name, mat, loc, rot)


def cyl(r, h, loc=(0, 0, 0), rot=(0, 0, 0), mat="brushed_steel", bevel=.003, sides=32, r2=None, name="cyl"):
    """Cylinder or cone along local Z, centred on loc."""
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r, radius2=r if r2 is None else r2, depth=h)
    _bevel(bm, min(bevel, h * .45, max(r, .0001) * .4), 2, 40); return from_bmesh(bm, name, mat, loc, rot)


def sphere(r, loc=(0, 0, 0), scale=(1, 1, 1), mat="lamp_globe", rings=20, name="sphere", rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=rings * 2, v_segments=rings, radius=r); bmesh.ops.scale(bm, vec=scale, verts=bm.verts); return from_bmesh(bm, name, mat, loc, rot, 0)


def lathe(profile, loc=(0, 0, 0), rot=(0, 0, 0), mat="brushed_steel", sides=40, name="lathe", smooth=35, bevel=0, arc=360):
    """Revolve [(radius, z), ...] round Z."""
    bm = bmesh.new(); full = abs(arc) >= 360; n = sides if full else sides + 1; rows = []
    for r, z in profile: rows.append([bm.verts.new((max(r, 0) * math.cos(a), max(r, 0) * math.sin(a), z)) for a in (math.radians(arc) * i / sides for i in range(n))])
    for a, b in zip(rows, rows[1:]):
        for i in range(sides): j = (i + 1) % n; bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bmesh.ops.dissolve_degenerate(bm, dist=1e-7, edges=bm.edges)
    if bevel: _bevel(bm, bevel, 2)
    return from_bmesh(bm, name, mat, loc, rot, smooth)


def prism(points, depth, loc=(0, 0, 0), rot=(0, 0, 0), mat="cream_enamel", bevel=.004, segments=2, name="prism", holes=()):
    """Extrude a 2D outline [(x, z), ...] drawn in the XZ plane, centred on its depth along Y. holes: list of outlines."""
    bm = bmesh.new()
    def loop(pts): vs = [bm.verts.new((x, -depth / 2, z)) for x, z in pts]; return [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    edges = loop(points)
    for h in holes: edges += loop(h)
    f = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=True, edges=edges)["geom"] if holes else [bm.faces.new([e.verts[0] for e in edges])]
    faces = [g for g in f if isinstance(g, bmesh.types.BMFace)]; ext = bmesh.ops.extrude_face_region(bm, geom=faces)
    bmesh.ops.translate(bm, vec=(0, depth, 0), verts=[g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    _bevel(bm, bevel, segments); return from_bmesh(bm, name, mat, loc, rot)


def rounded_rect(w, h, r, n=6, at=(0, 0)):
    """Outline for `prism`."""
    out = []
    for cx, cz, a in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        out += [(at[0] + cx + r * math.cos(math.radians(a + 90 * i / n)), at[1] + cz + r * math.sin(math.radians(a + 90 * i / n))) for i in range(n + 1)]
    return out


def smooth_path(points, per=8):
    """Catmull-Rom through points."""
    p = [Vector(q) for q in points]; p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]; out = []
    for i in range(1, len(p) - 2):
        for k in range(per): t = k / per; out.append(.5 * ((2 * p[i]) + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t * t + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t ** 3))
    return out + [p[-2]]


def tube(points, r, mat="brushed_steel", sides=12, smooth=0, closed=False, name="tube", radii=None):
    """Round tube through 3D points. smooth > 0 rounds the path with that many steps per span. radii: per-point scale."""
    pts = smooth_path(points, smooth) if smooth else [Vector(p) for p in points]; return sweep(pts, [(r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides)) for i in range(sides)], mat, closed, name, radii)


def sweep(points, outline, mat="brushed_steel", closed=False, name="sweep", radii=None, up=None, smooth=40):
    """Sweep a closed 2D outline [(side, up), ...] along points. Give `up` for rails and beams that must not roll."""
    pts = [Vector(p) for p in points]; n = len(pts); bm = bmesh.new(); rows = []; last = Vector(up) if up else None
    for i, p in enumerate(pts):
        a, b = (pts[i - 1], pts[(i + 1) % n]) if closed else (pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]); t = (b - a).normalized()
        u = last if last is not None else (Vector((0, 0, 1)) if abs(t.z) < .95 else Vector((1, 0, 0))); s = t.cross(u).normalized(); u = s.cross(t).normalized(); k = radii[min(i * len(radii) // n, len(radii) - 1)] if radii else 1
        if not up: last = u
        rows.append([bm.verts.new(p + s * x * k + u * y * k) for x, y in outline])
    m = len(outline); spans = list(zip(rows, rows[1:])) + ([(rows[-1], rows[0])] if closed else [])
    for a, b in spans:
        for i in range(m): j = (i + 1) % m; bm.faces.new((a[i], a[j], b[j], b[i]))
    if not closed: bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1])
    return from_bmesh(bm, name, mat, smooth=smooth)


def coil(r, pitch, turns, wire, loc=(0, 0, 0), rot=(0, 0, 0), mat="dark_steel", name="coil"):
    """Spring or ribbed hose round local Z."""
    n = int(turns * 16); o = tube([(r * math.cos(i / 16 * 2 * math.pi), r * math.sin(i / 16 * 2 * math.pi), i / 16 * pitch) for i in range(n + 1)], wire, mat, 8, name=name); o.data.transform(Matrix.Translation(loc) @ _rot(rot)); return o


def hose(points, r, mat="rubber_black", ribs=None, name="hose"):
    """Corrugated hose through points; ribs per metre."""
    pts = smooth_path(points, 10); L = sum((b - a).length for a, b in zip(pts, pts[1:])); n = max(int(L * (ribs or .55 / r)) * 4, 8); fine = []; acc = 0; k = 0; seg = [(b - a).length for a, b in zip(pts, pts[1:])]
    for i in range(n + 1):
        want = L * i / n
        while k < len(seg) - 1 and acc + seg[k] < want: acc += seg[k]; k += 1
        fine.append(pts[k].lerp(pts[k + 1], min((want - acc) / max(seg[k], 1e-6), 1)))
    return tube(fine, r, mat, 14, name=name, radii=[1, 1.0, .84, .84] * (n // 4) + [1])


def bolts(positions, r=.006, h=.004, axis=(0, 0, 1), mat="gun_steel", name="bolts"):
    """Hex bolt heads standing on `positions` along `axis`."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix().to_4x4(); parts = []
    for i, p in enumerate(positions): o = cyl(r, h, (0, 0, h / 2), (0, 0, i * 23), mat, r * .2, 6); o.data.transform(Matrix.Translation(p) @ q); parts.append(o)
    return join(name, parts)


def text(s, size, loc=(0, 0, 0), rot=(90, 0, 0), mat="sign_paint", font="sign.ttf", depth=.0012, align="CENTER", spacing=1.0, name="text"):
    """Lettering as geometry. Default rot stands it upright reading from -Y (the front). size = cap-height-ish in metres."""
    cu = bpy.data.curves.new(name, "FONT"); cu.body = s; cu.size = size * 1.4; cu.align_x = align; cu.align_y = "CENTER"; cu.extrude = depth / 2; cu.space_character = spacing; cu.resolution_u = 4
    path = os.path.join(FONTS, font)
    if os.path.exists(path): cu.font = bpy.data.fonts.load(path, check_existing=True)
    o = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(o); me = bpy.data.meshes.new_from_object(o); bpy.data.objects.remove(o); me.materials.clear(); me.materials.append(material(mat)); me.transform(Matrix.Translation(loc) @ _rot(rot)); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


# ---- operations ----
def move(o, loc=(0, 0, 0), rot=(0, 0, 0), scale=1):
    """Transform the mesh data itself (the origin stays)."""
    o.data.transform(Matrix.Translation(loc) @ _rot(rot) @ (Matrix.Scale(scale, 4) if isinstance(scale, (int, float)) else Matrix.Diagonal((*scale, 1))));
    if not isinstance(scale, (int, float)) and np.prod(scale) < 0: o.data.flip_normals()
    return o


def copy(o, loc=(0, 0, 0), rot=(0, 0, 0), name=None):
    c = o.copy(); c.data = o.data.copy(); c.name = name or o.name; bpy.context.scene.collection.objects.link(c); return move(c, loc, rot)


def mirror(o, axis=0, name=None):
    """A mirrored copy across the plane where that axis is zero."""
    c = copy(o, name=name); s = [1, 1, 1]; s[axis] = -1; c.data.transform(Matrix.Diagonal((*s, 1))); c.data.flip_normals(); return c


def cut(o, *tools):
    """Boolean-subtract tools (consumed) from o."""
    for t in tools:
        m = o.modifiers.new("cut", "BOOLEAN"); m.object = t; m.solver = "EXACT"; apply(o); bpy.data.objects.remove(t)
    o.data.set_sharp_from_angle(angle=math.radians(35)); return o


def apply(o):
    """Bake modifiers into the mesh."""
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); o.modifiers.clear(); o.data = me; return o


def join(name, parts, origin=(0, 0, 0)):
    """Merge parts into one object whose origin (pivot) is `origin`; the geometry stays where it is."""
    parts = [p for p in parts if p]; bm = bmesh.new(); mats = []; me = bpy.data.meshes.new(name)
    for p in parts:
        k = {i: (mats.index(m.name) if m.name in mats else (mats.append(m.name) or len(mats) - 1)) for i, m in enumerate(p.data.materials)}; t = p.data.copy(); t.transform(p.matrix_world)
        idx = np.zeros(len(t.polygons), int); t.polygons.foreach_get("material_index", idx); t.polygons.foreach_set("material_index", [k.get(int(i), 0) for i in idx]); bm.from_mesh(t); bpy.data.meshes.remove(t)
    bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(material(m))
    me.transform(Matrix.Translation(-Vector(origin))); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = origin
    for p in parts: bpy.data.objects.remove(p)
    bpy.context.view_layer.update(); return o


def parent(child, to):
    """Make child move with `to`, keeping its place."""
    bpy.context.view_layer.update(); w = child.matrix_world.copy(); child.parent = to; child.matrix_parent_inverse = Matrix.Identity(4); child.matrix_local = to.matrix_world.inverted() @ w; bpy.context.view_layer.update(); return child


def socket(name, loc, rot=(0, 0, 0), to=None):
    """A named attachment point. Its -Y axis is 'forward', +Z is up (in the engine: +Z forward, +Y up)."""
    e = bpy.data.objects.new(name, None); e.empty_display_size = .05; bpy.context.scene.collection.objects.link(e); e.location = loc; e.rotation_euler = [math.radians(a) for a in rot]; bpy.context.view_layer.update(); return parent(e, to) if to else e


def dent(o, amount=.002, scale=6, seed=0):
    """Nudge vertices with noise so hand-used things are not perfect. Needs some vertices to push."""
    for v in o.data.vertices: v.co += noise.noise_vector(v.co * scale + Vector((seed * 7.3, 0, 0))) * amount
    return o


# ---- finishing ----
def finish(o, ao=True, wear=1.0, grime=1.0, ao_dist=.6, uv=True, rays=20, others=()):
    """UVs in metres, occlusion, wear and grime masks. Call once per object, last, before export."""
    me = o.data; n = len(me.vertices); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bm.to_mesh(me); bm.normal_update(); bm.verts.ensure_lookup_table(); w = np.zeros(n)
    if wear:
        for v in bm.verts:
            fs = v.link_faces
            if len(fs) < 2: continue
            # Only the crest of a bevel wears: every face round the vertex is a narrow strip of similar width. A vertex that
            # also borders the flat would smear the wear across the whole panel.
            ed = max((e.calc_face_angle_signed(0) for e in v.link_edges if len(e.link_faces) == 2), default=0); hs = [f.calc_area() / max(max(e.calc_length() for e in f.edges), 1e-9) for f in fs]
            w[v.index] = np.clip((ed - .2) / .35, 0, 1) if max(hs) < 2.5 * max(min(hs), 1e-9) and max(hs) < .03 else 0
    bm.free(); a = np.ones(n)
    if ao and n:
        trees = [BVHTree.FromPolygons([o.matrix_world @ v.co for v in q.data.vertices], [p.vertices[:] for p in q.data.polygons]) for q in (o, *others)]; r = random.Random(1); dirs = []
        for i in range(rays): z = (i + .5) / rays; t = i * 2.399963; s = math.sqrt(1 - z); dirs.append(Vector((s * math.cos(t), s * math.sin(t), math.sqrt(z))))
        k = min(1, 60000 / n); R = o.matrix_world.to_3x3()
        few = dirs[::1 if k > .5 else 2]

        def open_sky(p, nn):
            q = Vector((0, 0, 1)).rotation_difference(nn); hit = 0
            for d in few:
                e = q @ d
                for t in trees:
                    h = t.ray_cast(p, e, ao_dist)
                    if h[0]: hit += 1 - h[3] / ao_dist; break
            return 1 - hit / len(few)
        faces = [[] for _ in range(n)]
        for f in me.polygons:
            for i in f.vertices: faces[i].append(f)
        for v in me.vertices:
            a[v.index] = open_sky(o.matrix_world @ v.co + (R @ v.normal).normalized() * .0015, (R @ v.normal).normalized())
            # A corner under a cap or a bracket is dark, but the panel it belongs to is not: a big face takes what its own
            # middle sees, or the corner would blacken all of it.
            big = [f for f in faces[v.index] if f.area > .004] if a[v.index] < .6 else []
            if big:
                got = [(f.area, open_sky(o.matrix_world @ v.co.lerp(f.center, .4) + (R @ f.normal).normalized() * .0015, (R @ f.normal).normalized())) for f in big]
                a[v.index] = max(a[v.index], sum(x * y for x, y in got) / sum(x for x, _ in got))
    g = np.clip((1 - a) * 1.3, 0, 1) * grime
    for c in list(me.color_attributes):
        if c.name != "tint": me.color_attributes.remove(c)
    tint = me.color_attributes.get("tint"); al = np.ones(n)
    at = me.color_attributes.new("masks", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", np.stack([np.clip(a, 0, 1), w * wear, g, al], 1).astype(np.float32).ravel()); me.color_attributes.active_color = at
    if uv and "keep_uv" not in o: box_uv(o)
    return o


def box_uv(o):
    me = o.data; lay = me.uv_layers.active or me.uv_layers.new(name="UVMap"); M = o.matrix_world
    nl = len(me.loops); vi = np.zeros(nl, int); me.loops.foreach_get("vertex_index", vi); co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)[vi]; uv = np.zeros((nl, 2))
    for p in me.polygons:
        ax = max(range(3), key=lambda i: abs(p.normal[i])); s = slice(p.loop_start, p.loop_start + p.loop_total); uv[s] = co[s][:, {0: [1, 2], 1: [0, 2], 2: [0, 1]}[ax]]
    lay.data.foreach_set("uv", uv.astype(np.float32).ravel()); return o


def stats(objs): return sum(len(p.vertices) - 2 for o in objs if o.type == "MESH" for p in o.data.polygons)


def family(root): return [root] + [c for k in root.children for c in family(k)]


def export(name, roots, finish_all=True, animations=False, **kw):
    """Finish every mesh under roots and write assets/models/<name>.glb. name may contain a folder."""
    roots = roots if isinstance(roots, (list, tuple)) else [roots]; objs = [o for r in roots for o in family(r)]; meshes = [o for o in objs if o.type == "MESH"]
    if finish_all:
        for o in meshes:
            if "masks" not in o.data.color_attributes: finish(o, others=[q for q in meshes if q is not o] if len(meshes) < 24 else (), **kw)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    path = os.path.join(MODELS, name + ".glb"); os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False, export_texcoords=True, export_normals=True, export_tangents=False, export_materials="EXPORT", export_image_format="AUTO", export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_animations=animations, export_animation_mode="ACTIONS", export_force_sampling=True, export_optimize_animation_size=True, export_extras=True, export_skins=True, export_def_bones=False, export_influence_nb=4, export_morph=False)
    print(f"BUILT {name} {stats(meshes)} triangles, {len(objs)} nodes, {os.path.getsize(path) // 1024} KB", flush=True); return path


# ---- preview ----
def _nodes(m):
    """Build a preview material close to the engine's: tiling set, tint, wear revealing `under`, grime."""
    d = MATERIALS.get(m.name)
    if not d or m.get("previewed"): return
    m["previewed"] = 1; m.use_nodes = True; t = m.node_tree; N, L = t.nodes, t.links; b = N["Principled BSDF"]; tint = (*d["tint"], 1)
    if d["emit"]: b.inputs["Emission Color"].default_value = tint; b.inputs["Emission Strength"].default_value = d["emit"]
    b.inputs["Base Color"].default_value = tint; b.inputs["Metallic"].default_value = d["metal"]; b.inputs["Roughness"].default_value = min(.6 * d["rough"][0] + d["rough"][1], 1)
    if d["cls"] == "glass": b.inputs["Alpha"].default_value = d.get("opacity", .3); b.inputs["Roughness"].default_value = d["rough"][0]; m.surface_render_method = "BLENDED"; return
    base = os.path.join(ROOT, "assets", "textures", d["tex"]); col = N.new("ShaderNodeVertexColor"); col.layer_name = "masks"; sep = N.new("ShaderNodeSeparateColor"); L.new(col.outputs[0], sep.inputs[0])
    def mix(a, c, f, kind="RGBA", blend="MIX"):
        x = N.new("ShaderNodeMix"); x.data_type = kind; i = {"RGBA": (6, 7, 2), "FLOAT": (2, 3, 0)}[kind]
        if kind == "RGBA": x.blend_type = blend
        for s, q in ((i[0], a), (i[1], c), (0, f)):
            if hasattr(q, "links"): L.new(q, x.inputs[s])
            else: x.inputs[s].default_value = q
        return x.outputs[i[2]]
    c, r, height = tint, b.inputs["Roughness"].default_value, None
    if os.path.exists(os.path.join(base, "color.jpg")):
        uv = N.new("ShaderNodeUVMap"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (d["uv"],) * 3; L.new(uv.outputs[0], mp.inputs[0])
        def img(f, data):
            i = N.new("ShaderNodeTexImage"); i.image = bpy.data.images.load(os.path.join(base, f), check_existing=True); i.image.colorspace_settings.name = "Non-Color" if data else "sRGB"; L.new(mp.outputs[0], i.inputs[0]); return i.outputs[0]
        k = img("color.jpg", False); c = mix(k, tint, 1.0, blend="MULTIPLY"); height = k; o = N.new("ShaderNodeSeparateColor"); L.new(img("orm.jpg", True), o.inputs[0]); mt = N.new("ShaderNodeMath"); mt.operation = "MULTIPLY_ADD"; mt.use_clamp = True; L.new(o.outputs[1], mt.inputs[0]); mt.inputs[1].default_value, mt.inputs[2].default_value = d["rough"]; r = mt.outputs[0]
        nm = N.new("ShaderNodeNormalMap"); nm.inputs[0].default_value = d["nrm"]; L.new(img("normal.jpg", True), nm.inputs[1]); L.new(nm.outputs[0], b.inputs["Normal"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 28; nz.inputs["Detail"].default_value = 8; co = N.new("ShaderNodeTexCoord"); L.new(co.outputs["Object"], nz.inputs["Vector"])
    if d["under"]:
        s = N.new("ShaderNodeMath"); s.operation = "ADD"; ws = N.new("ShaderNodeMath"); ws.operation = "MULTIPLY"; ws.inputs[1].default_value = .27; L.new(sep.outputs[1], ws.inputs[0]); L.new(ws.outputs[0], s.inputs[0]); L.new(nz.outputs[0], s.inputs[1]); rp = N.new("ShaderNodeMapRange"); rp.inputs[1].default_value, rp.inputs[2].default_value = .72, .80; L.new(s.outputs[0], rp.inputs[0]); f = rp.outputs[0]; u = d["under"]
        c = mix(c, (*u["tint"], 1), f); r = mix(r, u["rough"], f, "FLOAT"); L.new(mix(d["metal"], u["metal"], f, "FLOAT"), b.inputs["Metallic"])
    g = N.new("ShaderNodeMath"); g.operation = "MULTIPLY"; L.new(sep.outputs[2], g.inputs[0]); g.inputs[1].default_value = .75; c = mix(c, (.02, .015, .01, 1), g.outputs[0]); L.new(c, b.inputs["Base Color"])
    if hasattr(r, "links"): L.new(r, b.inputs["Roughness"])


VIEWS = {"front": (0, -1, .15), "three": (-.75, -1, .45), "side": (1, 0, .12), "back": (.6, 1, .4), "top": (0, -.15, 1), "low": (-.6, -1, -.12)}


def preview(name, roots, views=("three", "front", "side", "back"), size=(800, 600), focus=None, radius=None, camera=None, dark=True, samples=24, columns=2, floor=True):
    """Render a contact sheet to evidence/previews/<name>.png with the reference's lighting: warm key, cold rim, dark room.

    camera: optional list of (eye, target, fov degrees) that replaces `views`. Look at the result before calling it done.
    """
    sc = bpy.context.scene; roots = roots if isinstance(roots, (list, tuple)) else [roots]; keep = {o for r in roots for o in family(r)}; meshes = [o for o in keep if o.type == "MESH"]
    for o in sc.objects: o.hide_render = o not in keep
    for o in meshes:
        if "masks" not in o.data.color_attributes: finish(o)
        for m in o.data.materials: _nodes(m)
    bpy.context.view_layer.update(); P = np.array([o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]); lo, hi = P.min(0), P.max(0); c = Vector(focus or ((lo + hi) / 2)); R = radius or float(np.linalg.norm(hi - lo)) / 2; made = []
    def lamp(kind, d, power, color, s):
        l = bpy.data.lights.new("pv", kind); l.energy = power * R * R; l.color = color; l.size = s * R; o = bpy.data.objects.new("pv", l); sc.collection.objects.link(o); o.location = c + Vector(d) * R; o.rotation_euler = (c - o.location).to_track_quat("-Z", "Y").to_euler(); made.append(o)
    lamp("AREA", (-2.2, -2.4, 2.6), 90, (1, .72, .45), 1.2); lamp("AREA", (2.6, 1.6, 2.0), 70, (.55, .72, 1), 1.6); lamp("AREA", (1.5, -3, .6), 18, (1, .85, .7), 2.5)
    if floor: pl = bpy.data.meshes.new("pv"); z = lo[2] - .002; k = R * 12; pl.from_pydata([(c.x - k, c.y - k, z), (c.x + k, c.y - k, z), (c.x + k, c.y + k, z), (c.x - k, c.y + k, z)], [], [(0, 1, 2, 3)]); mt = bpy.data.materials.new("pv_floor"); mt.use_nodes = True; mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.04, .04, .042, 1); mt.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .4; pl.materials.append(mt); f = bpy.data.objects.new("pv", pl); sc.collection.objects.link(f); made.append(f)
    w = bpy.data.worlds.new("pv"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.035, .042, .05, 1) if dark else (.4, .4, .42, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1; sc.world = w
    sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.eevee.taa_render_samples = samples; sc.eevee.use_raytracing = True; sc.render.resolution_x, sc.render.resolution_y = size; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    cam = bpy.data.cameras.new("pv"); cam.clip_start = .005; co = bpy.data.objects.new("pv", cam); sc.collection.objects.link(co); sc.camera = co; made.append(co); shots = camera or [(tuple(c + Vector(VIEWS[v]).normalized() * R * 2.9), tuple(c), 42) for v in views]; tiles = []; tmp = os.path.join(ROOT, "tmp", f"pv_{os.getpid()}.png")
    for eye, at, fov in shots:
        co.location = eye; co.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler(); cam.angle = math.radians(fov); sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(tmp); a = np.zeros(size[0] * size[1] * 4, np.float32); im.pixels.foreach_get(a); tiles.append(a.reshape(size[1], size[0], 4)); bpy.data.images.remove(im)
    cols = min(columns, len(tiles)); rows = -(-len(tiles) // cols); sheet = np.zeros((rows * size[1], cols * size[0], 4), np.float32); sheet[..., 3] = 1
    for i, t in enumerate(tiles): y = (rows - 1 - i // cols) * size[1]; x = (i % cols) * size[0]; sheet[y:y + size[1], x:x + size[0]] = t
    im = bpy.data.images.new("sheet", cols * size[0], rows * size[1]); im.pixels.foreach_set(sheet.ravel()); out = os.path.join(PREVIEWS, name.replace("/", "_") + ".png"); im.filepath_raw = out; im.file_format = "PNG"; im.save(); os.remove(tmp)
    for o in made: bpy.data.objects.remove(o)
    for o in sc.objects: o.hide_render = False
    print("PREVIEW", out, flush=True)


def main(builders):
    """builders: {name: function returning (roots)}. Command line: [names or prefixes...] [--preview] [--no-export]."""
    want = [a for a in ARGS if not a.startswith("--")]
    for name, fn in builders.items():
        if want and not any(name.startswith(w) for w in want): continue
        reset(); random.seed(name); r = fn(); r, opts = r if isinstance(r, tuple) else (r, {})
        if "--no-export" not in ARGS: export(name, r, animations=opts.get("animations", False))
        if "--preview" in ARGS: preview(name, r, **{k: v for k, v in opts.items() if k != "animations"})
