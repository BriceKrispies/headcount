"""The Host: the calm face on the split-flap boards. Reference 01. Renders gray portraits, 192 x 108, to assets/textures/host.

gaze_<x>_<y>.png: x 0..8 from the left edge of the picture to the right, y 0..4 from looking up to looking down; only the eyes move."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from people import *

W, H, K = 192, 108, 8
OUT = os.path.join(hc.ROOT, "assets", "textures", "host")


def sculpt():
    s = Sculpt("female")
    # Neither man nor woman, neither young nor old: a longer nose, a straight wide mouth, a squarer jaw, smooth planes.
    s.push((0, -.1675, 1.503), (.010, .014, .012), (0, -.0012, -.0022), False); s.push((0, -.152, 1.530), (.008, .02, .020), (0, -.0016, 0), False); s.push((.0150, -.145, 1.499), (.0065, .014, .008), (.0006, 0, 0))
    s.push((.026, -.140, 1.4672), (.010, .02, .007), (.0024, 0, .0003)); s.push((0, -.153, 1.4745), (.022, .012, .0055), (0, -.0008, -.0002), False); s.push((0, -.152, 1.4610), (.018, .012, .0055), (0, -.0012, -.0006), False)
    s.push((.050, -.075, 1.455), (.018, .03, .014), (.0030, -.0010, 0)); s.push((.052, -.100, 1.515), (.016, .03, .012), (.0016, -.0012, 0)); s.push((.046, -.100, 1.480), (.014, .03, .014), (-.0020, .0010, 0)); s.push((0, -.146, 1.440), (.018, .02, .010), (0, -.0014, -.0010), False)
    s.scale((.0329, -.1209, 1.5344), (.020, .03, .013), (1.06, 1, 1.05)); s.push((.034, -.128, 1.556), (.024, .02, .008), (0, -.0018, -.0014)); return s


def build():
    B = Body("female", sculpt(), height=1.70); low = low_region(B, "head"); skin = Skin(B, "tex_host_skin").bake("head", face_painter((.76, .70, .66), .25, .35, .15, (.56, .46, .43), .7, under_eye=.6, seed=12, brow=((.13, .11, .10), 1.0), sweat=.05), low[:4]); eye = eye_texture("tex_host_eye", (.10, .09, .085), (.80, .78, .75), 1024, .40).name
    parts = [Part(low[0], low[1], skin.name, low[4], low[3])]
    for s in SIDES: parts += [eyeball(B, s, eye), *as_list(lashes(B, s, (.0070, .0032), (60, 30)))]
    return B, assemble("host", parts + as_list(brow_hairs(B, 420, .0078)) + as_list(teeth(B)), B.J)


def as_list(q): return q if isinstance(q, (list, tuple)) else [q]


def stage(B, rig):
    """Soft light from above, a trace from below, black everywhere else."""
    sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.eevee.taa_render_samples = 48; sc.eevee.use_shadows = True; sc.eevee.use_raytracing = True; sc.render.resolution_x, sc.render.resolution_y = W * K, H * K; sc.view_settings.view_transform = "Standard"; sc.render.image_settings.file_format = "PNG"
    for o in hc.family(rig):
        if o.type == "MESH":
            for m in o.data.materials: hc._nodes(m)
    w = bpy.data.worlds.new("host"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1); sc.world = w; k = B.size; c = (B.J["eye_l"] + B.J["eye_r"]) / 2 + A(0, -.01, -.0300) * k; cam = bpy.data.cameras.new("host"); co = bpy.data.objects.new("host", cam); sc.collection.objects.link(co); sc.camera = co; co.location = c + A(0, -1.5, -.03); co.rotation_euler = (Vector(c) - co.location).to_track_quat("-Z", "Y").to_euler(); cam.angle = 2 * math.atan(.110 * k * W / H / 2 / 1.5)
    for at, e, size, to in (((-.12, -.50, .66), 7.5, .42, 0), ((.10, -.9, -.30), .8, .6, 0), ((0, -1.4, .10), .4, .25, 0)): l = bpy.data.lights.new("host", "AREA"); l.energy = e; l.size = size; o = bpy.data.objects.new("host", l); sc.collection.objects.link(o); o.location = c + A(*at); o.rotation_euler = (Vector(c) - o.location).to_track_quat("-Z", "Y").to_euler()


def shoot(rig, pose):
    apply_pose(rig, pose); sc = bpy.context.scene; tmp = os.path.join(CACHE, f"host_{os.getpid()}.png"); sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(tmp); a = np.zeros(W * K * H * K * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(H * K, W * K, 4)[..., :3] @ A(.3, .59, .11)


def finish(g):
    """To the board: average down, sharpen, spread the tones, and let the temples fall away."""
    g = g.reshape(H, K, W, K).mean((1, 3)); y, x = np.mgrid[0:H, 0:W]; u = (x / (W - 1) - .5) * 2; v = (y / (H - 1) - .5) * 2; soft = blur(g[..., None], 5)[..., 0] if g.ndim == 2 else g; near = blur(g[..., None], 1)[..., 0]; g = g + .30 * (g - near) + .40 * (g - soft); lo, hi = LEVELS; g = np.clip((g - lo) / (hi - lo), 0, 1); g = g ** .95; g = g * g * (3 - 2 * g) * .5 + g * .5; return np.clip(g * (1 - ramp(np.abs(u + .02), .40, .70) ** 1.0 * .97) * (1 - .25 * ramp(np.abs(v), .8, 1.05)), 0, 1)


LEVELS = (.03, .66)


def save(name, g): im = bpy.data.images.new(name, W, H); im.colorspace_settings.name = "Non-Color"; a = np.ones((H, W, 4), np.float32); a[..., :3] = np.round(g * 255)[..., None] / 255; im.pixels.foreach_set(a.ravel()); sc = bpy.context.scene; s = sc.render.image_settings; s.file_format, s.color_mode, s.color_depth = "PNG", "BW", "8"; path = os.path.join(OUT, name + ".png"); im.save_render(path, scene=sc); s.color_mode = "RGB"; bpy.data.images.remove(im)


if __name__ == "__main__":
    hc.reset(); os.makedirs(OUT, exist_ok=True); B, rig = build(); stage(B, rig); calm = lambda x=4, y=2, lids=10, smile=.45, **k: Pose(B).eyes(yaw=(x - 4) * 6.8, pitch=(y - 2) * 9.0, lids=lids).face(smile=smile, **k); quick = "draft" in hc.ARGS; made = {}
    raw = shoot(rig, calm()); print("tones", np.round(np.percentile(raw, (1, 25, 50, 75, 95, 99)), 3), flush=True); LEVELS = (np.percentile(raw, 20) * .9, np.percentile(raw, 99.7) * 1.04)
    def put(name, p): made[name] = finish(shoot(rig, p)); save(name, made[name])
    for x in (range(9) if not quick else (0, 4, 8)):
        for y in (range(5) if not quick else (0, 2, 4)): put(f"gaze_{x}_{y}", calm(x, y))
    for i, l in ((1, 20), (2, 31), (3, 41)): put(f"blink_{i}", calm(lids=l))
    put("closed", calm(lids=47)); put("brow_down", calm(lids=15, frown=1.0, smile=.05)); put("smile", calm(lids=15, smile=1.5))
    for i, (j, sm, pu) in enumerate(((3.5, .4, 0), (8.5, .2, .1), (5.5, .9, 0), (4.0, .1, .9))): put(f"speak_{i + 1}", calm(jaw=j, smile=sm, purse=pu))
    r = np.random.default_rng(7); save("blank", np.full((H, W), .02)); save("noise", np.clip(r.random((H, W)) ** 1.6, 0, 1))
    names = [n for n in ("gaze_0_0", "gaze_4_0", "gaze_8_0", "gaze_0_2", "gaze_4_2", "gaze_8_2", "gaze_0_4", "gaze_4_4", "gaze_8_4", "blink_1", "blink_2", "blink_3", "closed", "brow_down", "smile", "speak_1", "speak_2", "speak_3", "speak_4")]; cols = 5; rows = -(-len(names) // cols); sheet = np.zeros((rows * H * 3, cols * W * 3, 4), np.float32); sheet[..., 3] = 1
    for i, n in enumerate(names): y = (rows - 1 - i // cols) * H * 3; x = i % cols * W * 3; sheet[y:y + H * 3, x:x + W * 3, :3] = np.kron(made[n], np.ones((3, 3)))[..., None]
    im = bpy.data.images.new("sheet", cols * W * 3, rows * H * 3); im.pixels.foreach_set(sheet.ravel()); im.filepath_raw = os.path.join(hc.PREVIEWS, "host_face.png"); im.file_format = "PNG"; im.save(); print("PREVIEW", im.filepath_raw)
