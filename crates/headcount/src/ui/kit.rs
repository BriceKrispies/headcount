//! The field kit: the case model open on a seat, seen from above, with what is really in it lying in the foam.
//!
//! Lettering is laid out in the pixels of the design's inventory picture (1672 x 941) and projected from the fixed
//! viewpoint onto the case's own surfaces, so it stays in place on every screen shape.

use super::binds::Act;
use super::settings::Settings;
use super::{AMBER, CREAM, RED, alpha};
use glam::{Mat4, Quat, Vec2, Vec2Swizzles, Vec3, Vec3Swizzles};
use hc_asset::Pose;
use hc_render::{Align, Camera, Draw, FontId, Fonts, Library, Light, Look, ModelId, Rgba, Scene, WorldUi};
use hc_sim::kit::{COLUMNS, Item, ROWS};
use hc_sim::{Kind, Kit, KitOp, Sim, Weapon};
use serde::Deserialize;
use std::collections::BTreeMap;
use std::f32::consts::FRAC_PI_2;
use std::path::Path;
use std::sync::Arc;
use winit::keyboard::KeyCode;

/// Far from the ship, so that no room's baked light or reflections reach the case.
const ORIGIN: Vec3 = Vec3::new(0.0, -300.0, 0.0);
const REF: (u32, u32) = (1672, 941);
const CELL: f32 = 0.08;
/// Where the case model's sockets are, used when the model is absent and for picking without one.
const TRAY: Vec3 = Vec3::new(-0.15, 0.06, -0.03);
const READER: Vec3 = Vec3::new(0.29, 0.071, -0.03);
const KEYS: Vec3 = Vec3::new(0.285, 0.0836, 0.207);
const TABS: Vec3 = Vec3::new(0.0, 0.095, -0.296);
const TAB_X: [(Tab, &str, f32); 3] =
    [(Tab::Inventory, "INVENTORY", 730.0), (Tab::Plan, "DECK PLAN", 994.0), (Tab::Recordings, "RECORDINGS", 1294.0)];
const INK: Rgba = [0.055, 0.05, 0.045, 1.0];

/// The fixed view of the case. The whole case is seen on every screen: wider ones see more beside it, narrower ones more above and below.
pub fn case_layout(size: (u32, u32)) -> Camera {
    let aspect = size.0 as f32 / size.1.max(1) as f32;
    let half_width = 6f32.to_radians().tan();
    let tall = (half_width * REF.1 as f32 / REF.0 as f32).max(half_width / aspect);
    let target = ORIGIN + Vec3::new(0.0241, 0.065, -0.0088);
    let tilt = 17f32.to_radians();
    let eye = target + Vec3::new(0.0, tilt.cos(), tilt.sin()) * (0.54 / half_width);
    Camera { eye, forward: (target - eye).normalize(), up: Vec3::NEG_Z, fov: 2.0 * tall.atan(), fp_fov: 0.9 }
}

fn basis(c: &Camera) -> (Vec3, Vec3) {
    let right = c.forward.cross(c.up).normalize();
    (right, right.cross(c.forward))
}

fn ray(c: &Camera, size: (u32, u32), px: Vec2) -> Vec3 {
    let (w, h) = (size.0 as f32, size.1 as f32);
    let (right, up) = basis(c);
    let t = (c.fov * 0.5).tan();
    let (x, y) = (px.x / w * 2.0 - 1.0, 1.0 - px.y / h * 2.0);
    (c.forward + right * x * t * (w / h) + up * y * t).normalize()
}

fn project(c: &Camera, size: (u32, u32), p: Vec3) -> Vec2 {
    let (w, h) = (size.0 as f32, size.1 as f32);
    let (right, up) = basis(c);
    let v = p - c.eye;
    let z = v.dot(c.forward) * (c.fov * 0.5).tan();
    Vec2::new((v.dot(right) / (z * w / h) + 1.0) * 0.5 * w, (1.0 - v.dot(up) / z) * 0.5 * h)
}

/// The point under a pixel on the level plane `y` metres above the case's floor, relative to the case.
fn on_height(c: &Camera, size: (u32, u32), px: Vec2, y: f32) -> Vec3 {
    let d = ray(c, size, px);
    c.eye + d * ((ORIGIN.y + y - c.eye.y) / d.y) - ORIGIN
}

/// A screen pixel as the same spot in the design picture's pixels.
fn to_ref(px: Vec2, size: (u32, u32)) -> Vec2 {
    let k = (case_layout(size).fov * 0.5).tan() / (case_layout(REF).fov * 0.5).tan();
    let mid = |s: (u32, u32)| Vec2::new(s.0 as f32, s.1 as f32) * 0.5;
    (px - mid(size)) * (REF.1 as f32 / size.1 as f32) * k + mid(REF)
}

/// Position in the tray in cells, fractions included; outside 0..7 x 0..5 is off the tray.
fn cell_at(px: Vec2, size: (u32, u32), tray: Vec3) -> Vec2 {
    let p = on_height(&case_layout(size), size, px, tray.y + 0.02);
    let corner = Vec2::new(tray.x, tray.z) - Vec2::new(COLUMNS as f32, ROWS as f32) * CELL * 0.5;
    (p.xz() - corner) / CELL
}

fn whole(c: Vec2) -> Option<(u8, u8)> {
    let inside = c.x >= 0.0 && c.y >= 0.0 && c.x < COLUMNS as f32 && c.y < ROWS as f32;
    inside.then_some((c.x as u8, c.y as u8))
}

/// The tray cell under a pixel.
#[cfg(test)]
pub fn pick_cell(px: Vec2, size: (u32, u32)) -> Option<(u8, u8)> {
    whole(cell_at(px, size, TRAY))
}

#[derive(Clone, Debug, Default)]
pub struct KitInput {
    pub mouse: Vec2,
    /// The left button is held.
    pub down: bool,
    /// The left and right buttons went down this frame.
    pub clicked: bool,
    pub right_clicked: bool,
    /// Notches, positive away from the player.
    pub wheel: f32,
    /// Keys that went down this frame.
    pub keys: Vec<KeyCode>,
    pub shift: bool,
    pub dt: f32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Tab {
    #[default]
    Inventory,
    Plan,
    Recordings,
}

#[derive(Clone, Copy, Debug)]
struct Drag {
    id: u32,
    /// Where in the footprint the item was taken hold of, in cells.
    grab: Vec2,
    turned: bool,
    from: Vec2,
    moved: bool,
}

#[derive(Deserialize)]
struct Drawing {
    h: f32,
    lines: Vec<[f32; 4]>,
    parts: BTreeMap<String, Vec<usize>>,
}

#[derive(Default)]
pub struct KitView {
    /// 0 shut .. 1 open.
    open: f32,
    fresh: bool,
    started: bool,
    tab: Tab,
    cursor: (u8, u8),
    selected: Option<u32>,
    drag: Option<Drag>,
    /// Highlighted row of the fit and strip choice, when it is up.
    menu: Option<usize>,
    record: usize,
    scroll: usize,
    play: Option<String>,
    drawings: [Option<Drawing>; 3],
}

/// Where the case's surfaces are this frame, relative to the case.
struct Rig {
    model: Option<ModelId>,
    pose: Option<Pose>,
    tray: Vec3,
    reader: Vec3,
    keys: Vec3,
    tabs: Mat4,
    /// Where the tab strip ends up with the lid laid back; its lettering is laid out there.
    tabs_open: Mat4,
}

fn flat(y: f32) -> Mat4 {
    Mat4::from_translation(ORIGIN + Vec3::Y * y) * Mat4::from_rotation_x(-FRAC_PI_2)
}

fn rig(lib: &Library, open: f32) -> Rig {
    let mut r = Rig {
        model: lib.id("kit/case"),
        pose: None,
        tray: TRAY,
        reader: READER,
        keys: KEYS,
        tabs: flat(TABS.y) * Mat4::from_translation(Vec3::new(0.0, -TABS.z, 0.0)),
        tabs_open: flat(TABS.y) * Mat4::from_translation(Vec3::new(0.0, -TABS.z, 0.0)),
    };
    let Some(id) = r.model else { return r };
    let m = lib.model(id);
    let mut pose = Pose::rest(m);
    let ease = open * open * (3.0 - 2.0 * open);
    for (name, degrees) in [("lid", -176.0f32), ("latch_l", 104.0), ("latch_r", 104.0)] {
        if let Some(n) = m.node(name) {
            pose.turn(n, Quat::from_rotation_x((degrees * ease).to_radians()));
        }
    }
    pose.solve(m);
    let at = |name: &str, d: Vec3| m.node(name).map_or(d, |n| pose.world[n].w_axis.truncate());
    (r.tray, r.reader, r.keys) = (at("socket_tray", TRAY), at("socket_reader", READER), at("socket_keys", KEYS));
    if let Some(n) = m.node("socket_tabs") {
        // Proud of the strip's frame, which would otherwise cut the lettering.
        r.tabs = Mat4::from_translation(ORIGIN)
            * pose.world[n]
            * Mat4::from_rotation_x(-FRAC_PI_2)
            * Mat4::from_translation(Vec3::Z * 0.0045);
    }
    r.pose = Some(pose);
    r.tabs_open = if open < 1.0 { rig(lib, 1.0).tabs } else { r.tabs };
    r
}

/// Draws on one surface of the case in design-picture pixels.
struct Pen<'a> {
    ui: &'a mut WorldUi,
    fonts: &'a mut Fonts,
    cam: Camera,
    m: Mat4,
    /// Where it is drawn, when that is not where it was laid out.
    on: Mat4,
    /// Metres on the surface to one picture pixel.
    k: f32,
    /// The interface text size setting.
    size: u8,
}

impl<'a> Pen<'a> {
    fn new(ui: &'a mut WorldUi, fonts: &'a mut Fonts, m: Mat4) -> Pen<'a> {
        let mut p = Pen { ui, fonts, cam: case_layout(REF), m, on: m, k: 1.0, size: 0 };
        let mid = project(&p.cam, REF, m.w_axis.truncate());
        p.k = (p.at(mid + Vec2::X * 100.0) - p.at(mid)).length() / 100.0;
        p
    }
    fn sized(mut self, size: u8) -> Pen<'a> {
        self.size = size;
        self
    }
    /// The height of capitals asked for, at the chosen text size. A cap of 15 is 16 pixels of type at 720 high.
    fn cap(&self, cap: f32) -> f32 {
        match self.size {
            0 => cap,
            1 => (cap * 1.15).max(15.0),
            _ => (cap * 1.3).max(17.5),
        }
    }
    /// The picture pixel that the surface's origin appears at.
    fn home(&self) -> Vec2 {
        project(&self.cam, REF, self.m.w_axis.truncate())
    }
    fn at(&self, r: Vec2) -> Vec2 {
        let (d, n) = (ray(&self.cam, REF, r), self.m.z_axis.truncate().normalize());
        let t = (self.m.w_axis.truncate() - self.cam.eye).dot(n) / d.dot(n);
        self.m.inverse().transform_point3(self.cam.eye + d * t).truncate()
    }
    /// Width in picture pixels of a line with capitals `cap` high.
    fn width(&self, f: FontId, cap: f32, spacing: f32, s: &str) -> f32 {
        self.fonts.width(f, self.cap(cap) / 0.7, spacing, s)
    }
    #[allow(clippy::too_many_arguments)]
    fn text(&mut self, f: FontId, cap: f32, spacing: f32, at: (f32, f32), align: Align, c: Rgba, s: &str) -> f32 {
        self.exact(f, self.cap(cap), spacing, at, align, c, s)
    }
    /// Text at exactly this height of capitals.
    #[allow(clippy::too_many_arguments)]
    fn exact(&mut self, f: FontId, cap: f32, spacing: f32, at: (f32, f32), align: Align, c: Rgba, s: &str) -> f32 {
        let p = self.at(Vec2::new(at.0, at.1));
        self.ui.text(self.fonts, self.on, f, cap / 0.7 * self.k, spacing * self.k, p, align, c, s);
        self.fonts.width(f, cap / 0.7, spacing, s)
    }
    /// Shrinks the line until it is no wider than `max`; at the larger text sizes it is cut short rather than made
    /// smaller than the smallest size.
    #[allow(clippy::too_many_arguments)]
    fn fit(&mut self, f: FontId, cap: f32, spacing: f32, max: f32, at: (f32, f32), align: Align, c: Rgba, s: &str) {
        let full = self.cap(cap);
        let wide = self.width(f, cap, spacing, s).max(1.0);
        let k = (max / wide).min(1.0).max(self.cap(0.0) / full);
        let mut line = s.to_string();
        if wide * k > max + 0.5 {
            let mut kept = s.to_string();
            while kept.pop().is_some() && self.fonts.width(f, full * k / 0.7, spacing * k, &line) > max {
                line = format!("{}\u{2026}", kept.trim_end());
            }
        }
        self.exact(f, full * k, spacing * k, at, align, c, &line);
    }
    fn wrap(&self, f: FontId, cap: f32, max: f32, s: &str) -> Vec<String> {
        self.fonts.wrap(f, self.cap(cap) / 0.7, max, s)
    }
    fn rect(&mut self, a: (f32, f32), b: (f32, f32), c: Rgba) {
        let (p, q) = (self.at(a.into()), self.at(b.into()));
        self.ui.rect(self.on, p, q, c);
    }
    fn line(&mut self, a: (f32, f32), b: (f32, f32), width: f32, c: Rgba) {
        let (p, q) = (self.at(a.into()), self.at(b.into()));
        self.ui.line(self.on, p, q, width * self.k, c);
    }
    fn poly(&mut self, points: &[(f32, f32)], width: f32, c: Rgba) {
        for i in 0..points.len() {
            self.line(points[i], points[(i + 1) % points.len()], width, c);
        }
    }
}

/// How an item lies in the foam, and its size there against life.
fn lie(kind: Kind) -> (Quat, f32) {
    use Kind::*;
    let y = Quat::from_rotation_y;
    // On its side, muzzle to the left (the cutter to the right), upper side toward the back of the case.
    let weapon = Quat::from_mat3(&glam::Mat3::from_cols(Vec3::Y, Vec3::NEG_Z, Vec3::NEG_X));
    let cutter = Quat::from_mat3(&glam::Mat3::from_cols(Vec3::NEG_Y, Vec3::NEG_Z, Vec3::X));
    match kind {
        BoltDriver => (weapon, 0.653),
        FlarePistol => (weapon, 0.651),
        ArcCutter => (cutter, 0.589),
        Bolt => (y(FRAC_PI_2), 0.78),
        Flare => (Quat::IDENTITY, 1.14),
        Medkit => (Quat::IDENTITY, 0.9),
        LockingHead | LongBurn | ImpactCap | InsulatedGrip => (y(-FRAC_PI_2), 0.95),
        ReturnSpool => (Quat::from_rotation_x(-FRAC_PI_2), 0.95),
        TagGate12 => (Quat::IDENTITY, 1.19),
        _ => (Quat::IDENTITY, 1.0),
    }
}

fn corners(min: Vec3, max: Vec3) -> [Vec3; 8] {
    std::array::from_fn(|c| {
        Vec3::new(
            if c & 1 == 0 { min.x } else { max.x },
            if c & 2 == 0 { min.y } else { max.y },
            if c & 4 == 0 { min.z } else { max.z },
        )
    })
}

/// A transform that turns a shape by `q` and rests its lowest point, centred, on `at`, no larger than `room`.
fn settle(points: &[Vec3], q: Quat, scale: f32, room: Vec2, at: Vec3) -> Mat4 {
    let (mut min, mut max) = (Vec3::splat(f32::MAX), Vec3::splat(f32::MIN));
    for p in points {
        let p = q * *p;
        (min, max) = (min.min(p), max.max(p));
    }
    let size = max - min;
    let s = scale.min(room.x / size.x.max(1e-4)).min(room.y / size.z.max(1e-4));
    let mid = (min + max) * 0.5;
    let to = ORIGIN + at - Vec3::new(mid.x, min.y, mid.z) * s;
    Mat4::from_scale_rotation_translation(Vec3::splat(s), q, to)
}

/// One model of `kind`, with the parts fitted to it, settled in a box. Returns the model's own transform.
#[allow(clippy::too_many_arguments)]
fn put_model(
    scene: &mut Scene,
    lib: &Library,
    kit: &Kit,
    kind: Kind,
    (q, scale): (Quat, f32),
    room: Vec2,
    at: Vec3,
    key: u64,
) -> Option<(Mat4, Pose)> {
    let id = lib.id(kind.model())?;
    let model = lib.model(id);
    let pose = Pose::rest(model);
    let mut points = corners(model.min, model.max).to_vec();
    let mut parts = Vec::new();
    if let Some(w) = kind.weapon() {
        for (s, socket) in ["socket_mod_a", "socket_mod_b"].iter().enumerate() {
            let part = w.sockets()[s];
            let (Some(n), Some(mid), true) = (model.node(socket), lib.id(part.model()), kit.is_fitted(part)) else {
                continue;
            };
            let p = lib.model(mid);
            points.extend(corners(p.min, p.max).map(|c| pose.world[n].transform_point3(c)));
            parts.push((mid, pose.world[n]));
        }
    }
    let m = settle(&points, q, scale, room, at);
    scene.draws.push(Draw { key, ..Draw::new(id, m) });
    for (i, (part, local)) in parts.into_iter().enumerate() {
        scene.draws.push(Draw { key: key + 1 + i as u64, ..Draw::new(part, m * local) });
    }
    Some((m, pose))
}

/// The amber digits of the bolt driver's counter, on a plane at its `socket_display`.
pub fn counter(ui: &mut WorldUi, fonts: &mut Fonts, on: Mat4, loaded: u32, reserve: u32) {
    let on = on * Mat4::from_translation(Vec3::Z * 0.0015);
    let big = format!("{loaded:02}");
    let small = format!("{reserve:02}");
    ui.text(fonts, on, FontId::SignBold, 0.021, 0.0, Vec2::new(0.006, -0.0075), Align::Right, AMBER, &big);
    ui.text(fonts, on, FontId::SignBold, 0.0125, 0.0, Vec2::new(0.009, -0.0075), Align::Left, AMBER, &small);
}

/// Where a footprint lies, as x0, z0, x1, z1 relative to the case.
fn footprint(tray: Vec3, x: f32, y: f32, size: (u8, u8)) -> [f32; 4] {
    let x0 = tray.x - COLUMNS as f32 * CELL * 0.5 + x * CELL;
    let z0 = tray.z - ROWS as f32 * CELL * 0.5 + y * CELL;
    [x0, z0, x0 + size.0 as f32 * CELL, z0 + size.1 as f32 * CELL]
}

/// The moulded place an item lies in: a darker floor, the near wall in shadow and a raised lip catching the light.
fn recess(ui: &mut WorldUi, on: Mat4, [x0, z0, x1, z1]: [f32; 4]) {
    let (x0, z0, x1, z1) = (x0 + 0.002, z0 + 0.002, x1 - 0.002, z1 - 0.002);
    let p = |x: f32, z: f32| Vec2::new(x, -z);
    ui.rect(on, p(x0, z0), p(x1, z1), [0.0, 0.0, 0.0, 0.45]);
    let (shade, lit) = ([0.0, 0.0, 0.0, 0.85], alpha(CREAM, 0.32));
    ui.line(on, p(x0, z0), p(x1, z0), 0.0028, shade);
    ui.line(on, p(x0, z0), p(x0, z1), 0.0028, shade);
    ui.line(on, p(x0, z1), p(x1, z1), 0.0022, lit);
    ui.line(on, p(x1, z0), p(x1, z1), 0.0022, lit);
}

/// The selection outline with its cut corner, lying in the tray.
fn outline(ui: &mut WorldUi, on: Mat4, [x0, z0, x1, z1]: [f32; 4], c: Rgba, width: f32) {
    let (x0, z0, x1, z1) = (x0 + 0.003, z0 + 0.003, x1 - 0.003, z1 - 0.003);
    let cut = 0.016;
    let p = |x: f32, z: f32| Vec2::new(x, -z);
    let points = [p(x0, z0), p(x1 - cut, z0), p(x1, z0 + cut), p(x1, z1), p(x0, z1)];
    for i in 0..points.len() {
        let (a, b) = (points[i], points[(i + 1) % points.len()]);
        ui.line(on, a, b, width * 3.0, alpha(c, c[3] * 0.16));
        ui.line(on, a, b, width, c);
    }
    for k in 1..6 {
        let d = cut * k as f32 / 6.0;
        ui.line(on, p(x1 - d, z0), p(x1, z0 + d), width, c);
    }
}

/// What can be done with an item, for the choice on the reader.
fn choices(kit: &Kit, item: &Item) -> Vec<(String, Option<KitOp>)> {
    let mut v = Vec::new();
    if let Some(w) = item.kind.weapon() {
        v.push(("Equip".to_string(), Some(KitOp::Equip { weapon: w })));
        for (socket, part) in w.sockets().into_iter().enumerate() {
            if kit.is_fitted(part) {
                v.push((
                    format!("Remove {}", part.name().to_lowercase()),
                    Some(KitOp::Strip { weapon: w, socket: socket as u8 }),
                ));
            } else if kit.count(part) > 0 {
                v.push((format!("Fit {}", part.name().to_lowercase()), Some(KitOp::Fit { part })));
            }
        }
        if w.ammo().is_some() && kit.loaded[w as usize] > 0 {
            v.push(("Unload".to_string(), Some(KitOp::Unload { weapon: w })));
        }
    } else if let Some((w, s)) = item.kind.fits() {
        if !kit.fitted[w as usize].mods[s] && kit.count(w.kind()) > 0 {
            v.push((format!("Fit to {}", w.kind().name().to_lowercase()), Some(KitOp::Fit { part: item.kind })));
        }
    } else if matches!(item.kind, Kind::Medkit | Kind::O2Tank) {
        v.push(("Use".to_string(), Some(KitOp::Use { id: item.id })));
    }
    if !item.kind.essential() {
        v.push(("Drop".to_string(), Some(KitOp::Drop { id: item.id })));
    }
    v.push(("Back".to_string(), None));
    v
}

/// Where a dragged item would land.
fn landing(cell: Vec2, grab: Vec2, size: (u8, u8)) -> Option<(u8, u8)> {
    let slack = Vec2::splat(0.6);
    let grid = Vec2::new(COLUMNS as f32, ROWS as f32);
    if cell.cmplt(-slack).any() || cell.cmpgt(grid + slack).any() {
        return None;
    }
    let p = (cell - grab).round().max(Vec2::ZERO);
    Some(((p.x as u8).min(COLUMNS.saturating_sub(size.0)), (p.y as u8).min(ROWS.saturating_sub(size.1))))
}

fn sleeve_slot(i: usize) -> [f32; 4] {
    let x = -0.33 + 0.093 * i as f32;
    [x, 0.187, x + 0.089, 0.222]
}

/// Recordings then notes: the key, the record and whether it can be played.
fn records(sim: &Sim) -> Vec<(&str, &hc_sim::sim::Record, bool)> {
    let c = &sim.content;
    let heard = sim.s.recordings.iter().filter_map(|n| Some((n.as_str(), c.recordings.get(n)?, true)));
    heard.chain(sim.s.notes.iter().filter_map(|n| Some((n.as_str(), c.notes.get(n)?, false)))).collect()
}

impl KitView {
    pub fn new(assets: &Path) -> KitView {
        let drawings = ["bolt_driver", "flare_pistol", "arc_cutter"].map(|n| {
            let p = assets.join("data/drawings").join(n).with_extension("json");
            let read = hc_files::read(&p).ok().and_then(|b| serde_json::from_slice(&b).ok());
            if read.is_none() {
                log::warn!("no drawing {}", p.display());
            }
            read
        });
        KitView { drawings, ..Default::default() }
    }

    /// Call when the kit is opened: the lid swings up again.
    pub fn open(&mut self, tab: Tab) {
        (self.open, self.tab, self.drag, self.menu, self.fresh) = (0.0, tab, None, None, true);
    }
    /// A recording the player asked to hear, by id.
    pub fn take_play(&mut self) -> Option<String> {
        self.play.take()
    }

    #[allow(clippy::too_many_arguments)]
    pub fn frame(
        &mut self,
        sim: &Sim,
        lib: &Library,
        fonts: &mut Fonts,
        input: &KitInput,
        size: (u32, u32),
        settings: &Settings,
        scene: &mut Scene,
    ) -> Vec<KitOp> {
        self.open = if settings.reduced_motion { 1.0 } else { (self.open + input.dt * 3.2).min(1.0) };
        let rig = rig(lib, self.open);
        let mut ops = Vec::new();
        self.follow(sim);
        self.keys(sim, input, &mut ops);
        self.mouse(sim, input, size, rig.tray, &mut ops);
        self.follow(sim);
        self.stage(scene, lib, &rig, size, settings);
        scene.cut = std::mem::take(&mut self.fresh);
        match self.tab {
            Tab::Inventory => {
                self.tray(sim, lib, fonts, &rig, input, size, settings, scene);
                self.reader(sim, lib, fonts, &rig, settings, scene);
            }
            Tab::Plan => plan(sim, fonts, settings, &mut scene.world_ui),
            Tab::Recordings => self.recordings(sim, fonts, settings, &mut scene.world_ui),
        }
        self.strips(sim, fonts, &rig, settings, &mut scene.world_ui);
        ops
    }

    fn select(&mut self, item: &Item) {
        (self.selected, self.cursor) = (Some(item.id), (item.x, item.y));
    }

    /// Keep the selection on its item wherever the simulation has put it.
    fn follow(&mut self, sim: &Sim) {
        let kit = &sim.s.kit;
        if !self.started {
            self.started = true;
            let held = sim.s.player.weapon.map(Weapon::kind);
            if let Some(i) = kit.items.iter().find(|i| Some(i.kind) == held).or_else(|| kit.items.first()) {
                self.select(i);
            }
        }
        match self.selected.and_then(|id| kit.item(id)) {
            Some(i) if !i.covers(self.cursor.0, self.cursor.1) => self.cursor = (i.x, i.y),
            Some(_) => {}
            None => self.selected = kit.at(self.cursor.0, self.cursor.1).map(|i| i.id),
        }
    }

    fn item<'a>(&self, sim: &'a Sim) -> Option<&'a Item> {
        sim.s.kit.item(self.selected?)
    }

    fn switch(&mut self, tab: Tab) {
        (self.tab, self.drag, self.menu, self.scroll) = (tab, None, None, 0);
    }

    fn choose(&mut self, sim: &Sim, row: usize, ops: &mut Vec<KitOp>) {
        if let Some(i) = self.item(sim) {
            ops.extend(choices(&sim.s.kit, i).into_iter().nth(row).and_then(|c| c.1));
        }
        self.menu = None;
    }

    fn step_cursor(&mut self, sim: &Sim, dx: i8, dy: i8) {
        let (x, y) = self.cursor;
        let (ix, iy, w, h) = match sim.s.kit.at(x, y) {
            Some(i) => (i.x, i.y, i.size().0, i.size().1),
            None => (x, y, 1, 1),
        };
        let go = |d: i8, now: u8, from: u8, len: u8, end: u8| match d {
            1 if from + len < end => from + len,
            -1 if from > 0 => from - 1,
            _ => now,
        };
        self.cursor = (go(dx, x, ix, w, COLUMNS), go(dy, y, iy, h, ROWS));
        self.selected = sim.s.kit.at(self.cursor.0, self.cursor.1).map(|i| i.id);
    }

    fn keys(&mut self, sim: &Sim, input: &KitInput, ops: &mut Vec<KitOp>) {
        use KeyCode::{ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Backspace, BracketLeft, BracketRight, Enter};
        use KeyCode::{KeyE, KeyF, KeyG, KeyP, KeyR, KeyX, NumpadEnter};
        for &key in &input.keys {
            let tab = TAB_X.iter().position(|t| t.0 == self.tab).unwrap_or(0);
            match key {
                BracketLeft => self.switch(TAB_X[(tab + 2) % 3].0),
                BracketRight => self.switch(TAB_X[(tab + 1) % 3].0),
                _ => {}
            }
            let arrow = match key {
                ArrowLeft => Some((-1, 0)),
                ArrowRight => Some((1, 0)),
                ArrowUp => Some((0, -1)),
                ArrowDown => Some((0, 1)),
                _ => None,
            };
            let confirm = matches!(key, KeyE | Enter | NumpadEnter);
            match self.tab {
                Tab::Plan => {}
                Tab::Recordings => {
                    let list = records(sim);
                    if let Some((_, dy)) = arrow {
                        let n = list.len() as i32;
                        self.record = (self.record as i32 + dy as i32).clamp(0, (n - 1).max(0)) as usize;
                        self.scroll = 0;
                    }
                    if confirm && let Some(r) = list.get(self.record).filter(|r| r.2) {
                        self.play = Some(r.0.to_string());
                    }
                }
                Tab::Inventory if self.menu.is_some() => {
                    let n = self.item(sim).map_or(1, |i| choices(&sim.s.kit, i).len());
                    let row = self.menu.unwrap_or(0).min(n - 1);
                    match (key, arrow) {
                        (KeyF | Backspace, _) => self.menu = None,
                        (_, Some((_, dy))) => self.menu = Some((row + n).saturating_add_signed(dy as isize) % n),
                        _ if confirm => self.choose(sim, row, ops),
                        _ => {}
                    }
                }
                Tab::Inventory => {
                    if let Some((dx, dy)) = arrow {
                        match self.item(sim).filter(|_| input.shift) {
                            Some(i) => {
                                let (x, y) = (i.x.checked_add_signed(dx), i.y.checked_add_signed(dy));
                                if let (Some(x), Some(y)) = (x, y) {
                                    ops.push(KitOp::Shift { id: i.id, x, y, turned: i.turned });
                                }
                            }
                            None => self.step_cursor(sim, dx, dy),
                        }
                        continue;
                    }
                    if key == KeyP {
                        ops.push(KitOp::Pack);
                    }
                    if key == KeyR
                        && let Some(d) = &mut self.drag
                    {
                        (d.turned, d.grab) = (!d.turned, d.grab.yx());
                        continue;
                    }
                    let Some(i) = self.item(sim) else { continue };
                    match key {
                        KeyR => ops.push(KitOp::Rotate { id: i.id }),
                        KeyF => self.menu = Some(0),
                        KeyG => ops.push(KitOp::Drop { id: i.id }),
                        KeyX => {
                            if let Some(weapon) = i.kind.weapon() {
                                ops.push(KitOp::Unload { weapon });
                            }
                        }
                        _ if confirm => {
                            let usable = i.kind.weapon().is_some() || i.kind.fits().is_some();
                            if usable || matches!(i.kind, Kind::Medkit | Kind::O2Tank) {
                                ops.push(KitOp::Use { id: i.id });
                            }
                        }
                        _ => {}
                    }
                }
            }
        }
    }

    fn mouse(&mut self, sim: &Sim, input: &KitInput, size: (u32, u32), tray: Vec3, ops: &mut Vec<KitOp>) {
        let r = to_ref(input.mouse, size);
        if input.clicked
            && r.y < 90.0
            && let Some(t) = TAB_X.iter().find(|t| (r.x - t.2).abs() < 110.0)
        {
            self.switch(t.0);
            return;
        }
        if self.tab == Tab::Recordings {
            self.scroll = self.scroll.saturating_add_signed(-input.wheel.round() as isize * 2);
            if input.clicked && (140.0..540.0).contains(&r.x) {
                let row = ((r.y - 205.0) / 46.0).floor();
                if row >= 0.0 && (row as usize) < records(sim).len() {
                    (self.record, self.scroll) = (row as usize, 0);
                }
            }
            return;
        }
        if self.tab != Tab::Inventory {
            return;
        }
        let kit = &sim.s.kit;
        let cell = cell_at(input.mouse, size, tray);
        if let Some(mut d) = self.drag {
            d.moved |= input.mouse.distance(d.from) > 6.0 * size.1 as f32 / 1080.0;
            if input.right_clicked {
                (d.turned, d.grab) = (!d.turned, d.grab.yx());
            }
            self.drag = Some(d);
            if !input.down {
                self.drag = None;
                if let Some(i) = kit.item(d.id).filter(|_| d.moved) {
                    let dim = Item { turned: d.turned, ..*i }.size();
                    if let Some((x, y)) = landing(cell, d.grab, dim) {
                        ops.push(KitOp::Shift { id: d.id, x, y, turned: d.turned });
                    }
                }
            }
            return;
        }
        let under = whole(cell).and_then(|(x, y)| kit.at(x, y));
        if input.right_clicked {
            if let Some(i) = under {
                self.select(i);
                self.menu = Some(0);
            } else {
                self.menu = None;
            }
        }
        if input.wheel != 0.0 && !kit.items.is_empty() {
            let at = kit.items.iter().position(|i| Some(i.id) == self.selected).unwrap_or(0);
            let next = at as isize - input.wheel.signum() as isize;
            self.select(&kit.items[next.rem_euclid(kit.items.len() as isize) as usize]);
            self.menu = None;
        }
        if !input.clicked {
            return;
        }
        let on_reader = (1040.0..1470.0).contains(&r.x);
        if self.menu.is_some() {
            let row = ((r.y - 450.0) / 46.0).floor();
            if on_reader && row >= 0.0 {
                self.choose(sim, row as usize, ops);
                return;
            }
            self.menu = None;
        }
        if let Some((x, y)) = whole(cell) {
            (self.cursor, self.selected) = ((x, y), under.map(|i| i.id));
            if let Some(i) = under {
                let grab = cell - Vec2::new(i.x as f32, i.y as f32);
                self.drag = Some(Drag { id: i.id, grab, turned: i.turned, from: input.mouse, moved: false });
            }
            return;
        }
        let low = on_height(&case_layout(size), size, input.mouse, 0.0835);
        let in_slot = |i: &usize| {
            let [x0, z0, x1, z1] = sleeve_slot(*i);
            (x0..x1).contains(&low.x) && (z0..z1).contains(&low.z)
        };
        if let Some(index) = (0..kit.sleeve.len()).find(in_slot) {
            ops.push(KitOp::FromSleeve { index: index as u8 });
            return;
        }
        let Some(w) = self.item(sim).and_then(|i| i.kind.weapon()) else { return };
        let socket = match r.y {
            y if (505.0..610.0).contains(&y) => 0,
            y if (615.0..715.0).contains(&y) => 1,
            _ => return,
        };
        let part = w.sockets()[socket];
        if !on_reader {
        } else if kit.is_fitted(part) {
            ops.push(KitOp::Strip { weapon: w, socket: socket as u8 });
        } else if kit.count(part) > 0 {
            ops.push(KitOp::Fit { part });
        }
    }

    /// Camera, light, seat and case.
    fn stage(&self, scene: &mut Scene, lib: &Library, rig: &Rig, size: (u32, u32), settings: &Settings) {
        scene.camera = case_layout(size);
        scene.draws.clear();
        scene.lights.clear();
        scene.boards.clear();
        scene.particles.clear();
        scene.puffs.clear();
        scene.world_ui = WorldUi::default();
        scene.world_ui.gain = 1.15;
        scene.fp_ui = WorldUi::default();
        (scene.fade, scene.hurt, scene.blur, scene.warp) = (0.0, 0.0, 0.0, 0.0);
        scene.look = Look {
            exposure: settings.brightness,
            wet: 0.0,
            fog: 0.0,
            ambient: [0.055, 0.05, 0.05],
            planet_size: 0.0,
            sun: 0.0,
            bloom: 0.035,
            vignette: 0.5,
            grain: 0.018,
            ..Default::default()
        };
        if let Some(id) = lib.id("props/bench4") {
            // Turned so its back is at the left, and deepened to fill the view; the case rests on the seat at y 0.
            // A second one lower and further left stops the gap between seat and back from showing the sky.
            for by in [Vec3::ZERO, Vec3::new(-0.25, -0.14, 0.0)] {
                let m = Mat4::from_translation(ORIGIN + by + Vec3::new(-0.03, -0.427, 0.43))
                    * Mat4::from_rotation_y(FRAC_PI_2)
                    * Mat4::from_scale(Vec3::new(1.5, 1.0, 2.5));
                scene.draws.push(Draw::new(id, m));
            }
        }
        if let (Some(id), Some(pose)) = (rig.model, &rig.pose) {
            let m = Mat4::from_translation(ORIGIN);
            let nodes = Some(Arc::new(pose.world.clone()));
            scene.draws.push(Draw { nodes, key: 0x4B17_0000, ..Draw::new(id, m) });
        }
        let lamp = |at: Vec3, color: Vec3, spot: bool, shadow: u8| Light {
            pos: ORIGIN + at,
            color,
            range: 6.0,
            radius: 0.12,
            spot: spot.then(|| (-at.normalize(), 0.93, 0.80)),
            shadow,
            fog: 0.0,
        };
        scene.lights.push(lamp(Vec3::new(-0.85, 1.5, 0.55), Vec3::new(1.0, 0.76, 0.5) * 7.5, true, 3));
        scene.lights.push(lamp(Vec3::new(0.95, 0.55, -0.75), Vec3::new(0.4, 0.58, 1.0) * 3.0, false, 0));
        scene.lights.push(lamp(Vec3::new(0.45, 1.6, 0.9), Vec3::new(1.0, 0.92, 0.82) * 2.2, false, 0));
    }

    /// The items in the foam, the selection, the counts, the drag ghost and the overflow sleeve.
    #[allow(clippy::too_many_arguments)]
    fn tray(
        &self,
        sim: &Sim,
        lib: &Library,
        fonts: &mut Fonts,
        rig: &Rig,
        input: &KitInput,
        size: (u32, u32),
        settings: &Settings,
        scene: &mut Scene,
    ) {
        let kit = &sim.s.kit;
        let floor = rig.tray.y + 0.0034;
        let on = flat(floor);
        let labels = flat(floor + 0.004);
        let dragged = self.drag.filter(|d| d.moved);
        let cell = cell_at(input.mouse, size, rig.tray);
        let lay = |item: Item, x: f32, y: f32, lift: f32, scene: &mut Scene, fonts: &mut Fonts| {
            let dim = item.size();
            let [x0, z0, x1, z1] = footprint(rig.tray, x, y, dim);
            let mid = Vec3::new((x0 + x1) * 0.5, rig.tray.y + 0.0016 + lift, (z0 + z1) * 0.5);
            let turn = Quat::from_rotation_y(if item.turned { -FRAC_PI_2 } else { 0.0 });
            let (q, scale) = lie(item.kind);
            let key = 0x4B17_1000 + item.id as u64 * 32;
            let across = |dx: f32, dy: f32, dz: f32| turn * Vec3::new(dx, 0.0, dz) + Vec3::Y * dy;
            match item.kind {
                Kind::Bolt => {
                    for n in 0..item.count.min(6) {
                        let at = mid + across(if n < 3 { -0.035 } else { 0.035 }, 0.0, (n % 3) as f32 * 0.025 - 0.025);
                        let room = Vec2::splat(0.07);
                        put_model(scene, lib, kit, item.kind, (turn * q, scale), room, at, key + n as u64);
                    }
                }
                Kind::Flare => {
                    // Toward the back of the cell and never turned, which leaves the front of it to the count.
                    let n = item.count.min(6);
                    for i in 0..n {
                        let row = n.min(3);
                        let dx = ((i % 3) as f32 - (row - 1) as f32 * 0.5) * 0.026;
                        let at = mid + Vec3::new(dx, (i / 3) as f32 * 0.016, -0.013);
                        put_model(scene, lib, kit, item.kind, (q, scale), Vec2::new(0.075, 0.048), at, key + i as u64);
                    }
                }
                _ => {
                    let room = Vec2::new(x1 - x0, z1 - z0) - Vec2::splat(0.01);
                    let placed = put_model(scene, lib, kit, item.kind, (turn * q, scale), room, mid, key);
                    let Some((m, pose)) = placed else { return };
                    let Some(w) = item.kind.weapon() else { return };
                    let display = lib.id(item.kind.model()).and_then(|id| lib.model(id).node("socket_display"));
                    let Some(n) = display else { return };
                    let at = m * pose.world[n];
                    match w {
                        Weapon::Driver => {
                            counter(&mut scene.world_ui, fonts, at, kit.loaded[0], kit.count(Kind::Bolt));
                        }
                        Weapon::Cutter => {
                            for bar in 0..5 {
                                let x = -0.02 + bar as f32 * 0.009;
                                let lit = sim.s.player.cell > bar as f32 * 20.0;
                                let c = if lit { AMBER } else { alpha(AMBER, 0.15) };
                                let at = at * Mat4::from_translation(Vec3::Z * 0.0015);
                                scene.world_ui.rect(at, Vec2::new(x, -0.007), Vec2::new(x + 0.006, 0.007), c);
                            }
                        }
                        Weapon::Flare => {}
                    }
                }
            }
        };
        let hollow = flat(floor - 0.0006);
        for item in &kit.items {
            let place = footprint(rig.tray, item.x as f32, item.y as f32, item.size());
            recess(&mut scene.world_ui, hollow, place);
            if dragged.is_some_and(|d| d.id == item.id) {
                continue;
            }
            lay(*item, item.x as f32, item.y as f32, 0.0, scene, fonts);
            if item.kind.stack() > 1 {
                let [_, _, x1, z1] = footprint(rig.tray, item.x as f32, item.y as f32, item.size());
                // Held above whatever lies in this cell or the next, at the same spot on the screen.
                let (cam, high) = (case_layout(REF), floor + 0.05);
                let spot = project(&cam, REF, ORIGIN + Vec3::new(x1 - 0.008, floor, z1 - 0.008));
                let q = on_height(&cam, REF, spot, high);
                let at = Vec2::new(q.x, -q.z);
                let n = item.count.to_string();
                let wide = fonts.width(FontId::Sign, 0.021, 0.0, &n);
                let tag = flat(high);
                let (a, b) = (at + Vec2::new(-wide - 0.004, -0.004), at + Vec2::new(0.004, 0.019));
                scene.world_ui.rect(tag, a, b, alpha(INK, 0.9));
                scene.world_ui.text(fonts, tag, FontId::Sign, 0.021, 0.0, at, Align::Right, CREAM, &n);
            }
        }
        if let Some(d) = dragged {
            if let Some(i) = kit.item(d.id) {
                let held = Item { turned: d.turned, ..*i };
                let dim = held.size();
                if let Some((x, y)) = landing(cell, d.grab, dim) {
                    let fits = kit.clone().shift(d.id, x, y, d.turned).is_ok();
                    let c = if fits { CREAM } else { RED };
                    let [x0, z0, x1, z1] = footprint(rig.tray, x as f32, y as f32, dim);
                    scene.world_ui.rect(on, Vec2::new(x0, -z0), Vec2::new(x1, -z1), alpha(c, 0.14));
                    outline(&mut scene.world_ui, on, [x0, z0, x1, z1], c, 0.0022);
                    if !fits {
                        // A shape as well as a colour.
                        let (l, r) = (x0 + 0.012, x1 - 0.012);
                        let (near, far) = (-(z1 - 0.012), -(z0 + 0.012));
                        scene.world_ui.line(labels, Vec2::new(l, near), Vec2::new(r, far), 0.005, c);
                        scene.world_ui.line(labels, Vec2::new(l, far), Vec2::new(r, near), 0.005, c);
                    }
                }
                let at = cell - d.grab;
                lay(held, at.x, at.y, 0.035, scene, fonts);
            }
        } else if let Some(i) = self.item(sim) {
            let f = footprint(rig.tray, i.x as f32, i.y as f32, i.size());
            outline(&mut scene.world_ui, on, f, AMBER, 0.0024);
        } else {
            let f = footprint(rig.tray, self.cursor.0 as f32, self.cursor.1 as f32, (1, 1));
            outline(&mut scene.world_ui, on, f, alpha(CREAM, 0.55), 0.0016);
        }
        if kit.sleeve.is_empty() {
            return;
        }
        let ui = &mut scene.world_ui;
        let m = flat(0.0835);
        let title = Vec2::new(-0.385, -0.209);
        // World metres: 0.0135 of type is 16 pixels at 720 high.
        let least: f32 = [0.0, 0.0137, 0.0155][settings.text_size.min(2) as usize];
        ui.text(fonts, m, FontId::SignBold, least.max(0.0125), 0.001, title, Align::Center, AMBER, "OVERFLOW");
        for (i, (kind, n)) in kit.sleeve.iter().enumerate().take(5) {
            let [x0, z0, x1, z1] = sleeve_slot(i);
            ui.rect(m, Vec2::new(x0, -z0), Vec2::new(x1, -z1), alpha(INK, 0.95));
            let name = if *n > 1 { format!("{} \u{d7}{n}", kind.name()) } else { kind.name().to_string() };
            let size = 0.012f32.min(0.012 * 0.082 / fonts.width(FontId::Ui, 0.012, 0.0, &name).max(1e-3)).max(least);
            // At the smallest size a long name takes two lines.
            let lines = if least > 0.0 { fonts.wrap(FontId::Ui, size, 0.086, &name) } else { vec![name] };
            let top = -(z0 + z1) * 0.5 - size * 0.3 + (lines.len() - 1) as f32 * size * 0.5;
            for (n, line) in lines.iter().enumerate() {
                let at = Vec2::new((x0 + x1) * 0.5, top - n as f32 * size);
                ui.text(fonts, m, FontId::Ui, size, 0.0, at, Align::Center, CREAM, line);
            }
        }
    }

    /// The equipment screen to the right of the tray.
    fn reader(&self, sim: &Sim, lib: &Library, fonts: &mut Fonts, rig: &Rig, settings: &Settings, scene: &mut Scene) {
        let kit = &sim.s.kit;
        let item = self.item(sim).copied();
        let cam = case_layout(REF);
        let shelf = rig.reader.y + 0.0008;
        // A small model standing on the glass at a picture position.
        let show = |scene: &mut Scene, kind: Kind, at: (f32, f32), room: (f32, f32), scale: f32, key: u64| {
            let p = on_height(&cam, REF, at.into(), shelf);
            let mut bare = kit.clone();
            bare.fitted = Default::default();
            let k = 0.54 / REF.0 as f32 * 2.0;
            let room = Vec2::new(room.0, room.1) * k;
            put_model(scene, lib, &bare, kind, (lie(kind).0, scale), room, p, key);
        };
        let mut ui = std::mem::take(&mut scene.world_ui);
        let mut pen = Pen::new(&mut ui, fonts, flat(shelf)).sized(settings.text_size);
        let large = settings.text_size > 0;
        let muted = alpha(CREAM, 0.6);
        let Some(item) = item else {
            pen.text(FontId::SignBold, 17.0, 2.0, (1052.0, 205.0), Align::Left, muted, "NOTHING SELECTED");
            scene.world_ui = ui;
            return;
        };
        let weapon = item.kind.weapon();
        let head = match weapon {
            Some(w) => {
                let state = if sim.s.player.weapon == Some(w) { "EQUIPPED" } else { "STOWED" };
                format!("{:02}  /  {state}", w as usize + 1)
            }
            None if item.kind.stack() > 1 => format!("CARRIED  /  {}", item.count),
            None => "CARRIED".to_string(),
        };
        pen.text(FontId::SignBold, 17.0, 1.5, (1052.0, 205.0), Align::Left, AMBER, &head);
        let name = item.kind.name().to_uppercase();
        pen.fit(FontId::SignBold, 41.0, 2.0, 400.0, (1049.0, 270.0), Align::Left, CREAM, &name);
        let rule = alpha(CREAM, 0.45);
        pen.line((1050.0, 432.0), (1456.0, 432.0), 1.5, rule);
        let mut icons = Vec::new();
        if let Some(w) = weapon {
            if let Some(d) = &self.drawings[w as usize] {
                let (bw, bh) = (400.0, 122.0);
                let k = f32::min(bw, bh / d.h.max(0.01));
                let o = Vec2::new(1252.0 - k * 0.5, 355.0 - k * d.h * 0.5);
                let parts: Vec<(bool, &Vec<usize>)> = ["mod_a", "mod_b"]
                    .iter()
                    .enumerate()
                    .filter_map(|(s, n)| Some((kit.is_fitted(w.sockets()[s]), d.parts.get(*n)?)))
                    .collect();
                for (i, l) in d.lines.iter().enumerate() {
                    let part = parts.iter().find(|p| p.1.contains(&i));
                    let (c, width) = match part {
                        Some((false, _)) => continue,
                        Some((true, _)) => (AMBER, 2.0),
                        None => ([0.85, 0.68, 0.45, 1.0], 1.1),
                    };
                    let a = o + Vec2::new(l[0], l[1]) * k;
                    let b = o + Vec2::new(l[2], l[3]) * k;
                    pen.line(a.into(), b.into(), width, c);
                }
            }
        } else {
            icons.push((item.kind, (1252.0, 350.0), (300.0, 130.0), 1.8, 0x4B17_2000));
        }
        if let Some(row) = self.menu {
            for (i, (label, _)) in choices(kit, &item).iter().enumerate() {
                let y = 450.0 + 46.0 * i as f32;
                let on = i == row;
                if on {
                    pen.rect((1048.0, y + 3.0), (1456.0, y + 43.0), alpha(AMBER, 0.16));
                    pen.rect((1048.0, y + 3.0), (1053.0, y + 43.0), AMBER);
                }
                let c = if on { AMBER } else { CREAM };
                pen.fit(FontId::Ui, 17.0, 0.0, 380.0, (1070.0, y + 30.0), Align::Left, c, label);
            }
        } else if let Some(w) = weapon {
            if w.ammo().is_some() {
                let loaded = format!("{:02}", kit.loaded[w as usize]);
                let reserve = format!("{:02}", kit.count(w.ammo().expect("just checked")));
                pen.text(FontId::SignBold, 16.0, 1.5, (1052.0, 472.0), Align::Left, CREAM, "LOADED");
                pen.text(FontId::SignBold, 25.0, 1.0, (1185.0, 477.0), Align::Left, AMBER, &loaded);
                pen.text(FontId::SignBold, 16.0, 1.5, (1282.0, 472.0), Align::Left, CREAM, "RESERVE");
                pen.text(FontId::SignBold, 25.0, 1.0, (1452.0, 477.0), Align::Right, AMBER, &reserve);
            } else {
                let cell = format!("{:.0}%", sim.s.player.cell);
                pen.text(FontId::SignBold, 16.0, 1.5, (1052.0, 472.0), Align::Left, CREAM, "CELL");
                pen.text(FontId::SignBold, 25.0, 1.0, (1185.0, 477.0), Align::Left, AMBER, &cell);
            }
            pen.line((1050.0, 497.0), (1456.0, 497.0), 1.5, rule);
            pen.line((1050.0, 612.0), (1456.0, 612.0), 1.5, rule);
            for (s, part) in w.sockets().into_iter().enumerate() {
                let y = 505.0 + 112.0 * s as f32;
                pen.line((1152.0, y + 14.0), (1152.0, y + 92.0), 1.5, rule);
                if kit.is_fitted(part) {
                    // Larger lettering needs the room: the name in amber says that the part is fitted.
                    let (name_y, name_c, first, step) = if large {
                        (y + 23.0, AMBER, y + 48.0, 26.0)
                    } else {
                        pen.text(FontId::SignBold, 13.0, 1.0, (1172.0, y + 25.0), Align::Left, AMBER, "FITTED");
                        (y + 51.0, CREAM, y + 76.0, 19.0)
                    };
                    pen.fit(FontId::Ui, 17.0, 0.0, 280.0, (1172.0, name_y), Align::Left, name_c, part.name());
                    let about = pen.wrap(FontId::Ui, 12.0, 284.0, part.about());
                    for (i, l) in about.iter().take(if large { 3 } else { 2 }).enumerate() {
                        let at = (1172.0, first + step * i as f32);
                        pen.text(FontId::Ui, 12.0, 0.0, at, Align::Left, alpha(CREAM, 0.85), l);
                    }
                    icons.push((part, (1098.0, y + 54.0), (82.0, 64.0), 1.0, 0x4B17_2100 + s as u64 * 8));
                } else {
                    let (cx, cy, r, c) = (1098.0, y + 54.0, 29.0, 12.0);
                    let octagon = [
                        (cx - r + c, cy - r),
                        (cx + r - c, cy - r),
                        (cx + r, cy - r + c),
                        (cx + r, cy + r - c),
                        (cx + r - c, cy + r),
                        (cx - r + c, cy + r),
                        (cx - r, cy + r - c),
                        (cx - r, cy - r + c),
                    ];
                    pen.poly(&octagon, 2.0, rule);
                    pen.text(FontId::Ui, 16.0, 0.0, (1172.0, y + 60.0), Align::Left, CREAM, "Empty socket");
                }
            }
        } else {
            let mut y = 478.0;
            for l in pen.wrap(FontId::Ui, 17.0, 396.0, item.kind.about()) {
                pen.text(FontId::Ui, 17.0, 0.0, (1052.0, y), Align::Left, CREAM, &l);
                y += 31.0 * pen.cap(17.0) / 17.0;
            }
            if let Some((w, _)) = item.kind.fits() {
                let fits = format!("Fits the {}", w.kind().name().to_lowercase());
                pen.text(FontId::Ui, 15.0, 0.0, (1052.0, y + 18.0), Align::Left, AMBER, &fits);
            }
        }
        scene.world_ui = ui;
        for (kind, at, room, scale, key) in icons {
            show(scene, kind, at, room, scale, key);
        }
    }

    fn recordings(&self, sim: &Sim, fonts: &mut Fonts, settings: &Settings, ui: &mut WorldUi) {
        let mut pen = Pen::new(ui, fonts, flat(0.0835)).sized(settings.text_size);
        pen.rect((122.0, 148.0), (1488.0, 722.0), INK);
        let list = records(sim);
        let muted = alpha(CREAM, 0.55);
        pen.text(FontId::SignBold, 17.0, 3.0, (148.0, 186.0), Align::Left, AMBER, "RECORDINGS AND NOTES");
        if list.is_empty() {
            pen.text(FontId::Ui, 18.0, 0.0, (148.0, 240.0), Align::Left, muted, "Nothing found yet.");
            return;
        }
        let chosen = self.record.min(list.len() - 1);
        let first = chosen.saturating_sub(10);
        for (i, (_, r, playable)) in list.iter().enumerate().skip(first).take(11) {
            let y = 205.0 + 46.0 * (i - first) as f32;
            if i == chosen {
                pen.rect((140.0, y), (540.0, y + 42.0), alpha(AMBER, 0.16));
                pen.rect((140.0, y), (145.0, y + 42.0), AMBER);
            }
            let kind = if *playable { "TAPE" } else { "NOTE" };
            pen.text(FontId::Mono, 11.0, 0.0, (158.0, y + 27.0), Align::Left, muted, kind);
            let c = if i == chosen { AMBER } else { CREAM };
            let x = if settings.text_size > 0 { 232.0 } else { 214.0 };
            pen.fit(FontId::Ui, 16.0, 0.0, 534.0 - x, (x, y + 28.0), Align::Left, c, &r.title);
        }
        pen.line((566.0, 170.0), (566.0, 700.0), 1.5, alpha(CREAM, 0.35));
        let (_, r, playable) = list[chosen];
        pen.fit(FontId::SignBold, 30.0, 2.0, 860.0, (600.0, 208.0), Align::Left, CREAM, &r.title.to_uppercase());
        pen.text(FontId::Ui, 15.0, 0.0, (600.0, 242.0), Align::Left, muted, &r.who);
        let lines: Vec<String> = r
            .text
            .iter()
            .flat_map(|p| pen.wrap(FontId::Ui, 18.0, 850.0, p).into_iter().chain([String::new()]))
            .collect();
        let step = 33.0 * pen.cap(18.0) / 18.0;
        let fits = (363.0 / step) as usize + 1;
        let skip = self.scroll.min(lines.len().saturating_sub(fits));
        for (i, l) in lines.iter().skip(skip).take(fits).enumerate() {
            pen.text(FontId::Ui, 18.0, 0.0, (600.0, 292.0 + step * i as f32), Align::Left, CREAM, l);
        }
        if playable {
            pen.text(FontId::SignBold, 15.0, 1.5, (1460.0, 702.0), Align::Right, AMBER, "[E]  PLAY");
        }
    }

    /// The tab strip inside the lid and the key legend on the lower lip.
    fn strips(&self, sim: &Sim, fonts: &mut Fonts, rig: &Rig, settings: &Settings, ui: &mut WorldUi) {
        let mut pen = Pen::new(ui, fonts, rig.tabs_open).sized(settings.text_size);
        pen.on = rig.tabs;
        let y = pen.home().y + 9.0;
        pen.line((244.0, y), (255.0, y - 19.0), 4.0, CREAM);
        pen.line((258.0, y), (269.0, y - 19.0), 4.0, CREAM);
        pen.text(FontId::SignBold, 19.0, 4.0, (300.0, y), Align::Left, CREAM, "FIELD KIT");
        for x in [571.0, 865.0, 1133.0] {
            pen.line((x, y - 23.0), (x, y + 4.0), 1.5, alpha(CREAM, 0.4));
        }
        for (tab, label, x) in TAB_X {
            let on = tab == self.tab;
            let w = pen.text(FontId::SignBold, 19.0, 3.0, (x, y), Align::Center, if on { AMBER } else { CREAM }, label);
            if on {
                pen.line((x - w * 0.5 - 10.0, y + 13.0), (x + w * 0.5 + 10.0, y + 13.0), 3.5, AMBER);
            }
        }
        let [use_key, tool, turn] = [Act::Use, Act::Tool, Act::Reload].map(|a| format!("[{}]", settings.binds.name(a)));
        let close = format!("[{}]", settings.binds.name(Act::Kit));
        let mut keys: Vec<(&str, &str)> = match (self.tab, self.item(sim).map(|i| i.kind)) {
            (Tab::Inventory, Some(k)) if k.weapon().is_some() => vec![(&*tool, "Modify"), (&*turn, "Rotate")],
            (Tab::Inventory, Some(k)) if k.fits().is_some() => vec![(&*tool, "Fit"), (&*turn, "Rotate")],
            (Tab::Inventory, Some(Kind::Medkit | Kind::O2Tank)) => vec![(&*use_key, "Use"), (&*turn, "Rotate")],
            (Tab::Inventory, Some(k)) if !k.essential() => vec![(&*turn, "Rotate"), ("[G]", "Drop")],
            (Tab::Inventory, _) => vec![(&*turn, "Rotate"), ("[P]", "Pack")],
            _ => vec![("[ / ]", "Tabs")],
        };
        keys.push((&close, "Close"));
        let lip = Mat4::from_translation(ORIGIN + rig.keys + Vec3::Y * 0.0012) * Mat4::from_rotation_x(-FRAC_PI_2);
        let mut pen = Pen::new(ui, fonts, lip).sized(settings.text_size);
        let mid = pen.home();
        let (space, between) = (8.0, 34.0);
        let one = |p: &Pen, k: &(&str, &str)| {
            p.width(FontId::SignBold, 15.0, 1.0, k.0) + space + p.width(FontId::Ui, 14.0, 0.0, k.1)
        };
        let total: f32 = keys.iter().map(|k| one(&pen, k)).sum::<f32>() + between * (keys.len() - 1) as f32;
        let fit = (378.0 / total).min(1.0);
        let (key_cap, word_cap) = (pen.cap(15.0) * fit, pen.cap(14.0) * fit);
        let mut x = mid.x - total * fit * 0.5;
        let y = mid.y + 7.0;
        for (i, k) in keys.iter().enumerate() {
            if i > 0 {
                pen.line(
                    (x - between * fit * 0.5, y - 19.0),
                    (x - between * fit * 0.5, y + 5.0),
                    1.2,
                    alpha(CREAM, 0.4),
                );
            }
            let w = pen.exact(FontId::SignBold, key_cap, fit, (x, y), Align::Left, AMBER, k.0);
            pen.exact(FontId::Ui, word_cap, 0.0, (x + w + space * fit, y), Align::Left, CREAM, k.1);
            x += (one(&pen, k) + between) * fit;
        }
    }
}

/// The deck drawn to scale: rooms walked through are filled, shut ways are barred, and the player is an arrow.
fn plan(sim: &Sim, fonts: &mut Fonts, settings: &Settings, ui: &mut WorldUi) {
    let mut pen = Pen::new(ui, fonts, flat(0.0835)).sized(settings.text_size);
    pen.rect((122.0, 148.0), (1488.0, 722.0), INK);
    let level = &sim.level;
    let (mut lo, mut hi) = (Vec2::splat(f32::MAX), Vec2::splat(f32::MIN));
    for r in &level.rooms {
        (lo, hi) = (lo.min(r.min.xz()), hi.max(r.max.xz()));
    }
    let span = (hi - lo).max(Vec2::ONE);
    // North is up; the long axis of a deck is turned to lie across the screen.
    let turned = span.y > span.x;
    let dir = |v: Vec2| if turned { Vec2::new(-v.y, v.x) } else { v };
    let shown = dir(span).abs();
    let (area, centre) = (Vec2::new(850.0, 480.0), Vec2::new(575.0, 440.0));
    let k = (area / shown).min_element();
    let map = |p: Vec2| -> (f32, f32) { (centre + dir(p - (lo + hi) * 0.5) * k).into() };
    let boxed = |r: &hc_sim::level::Room| {
        let (a, b) = (r.min.xz(), r.max.xz());
        [map(a), map(Vec2::new(b.x, a.y)), map(b), map(Vec2::new(a.x, b.y))]
    };
    for r in &level.rooms {
        let seen = sim.s.rooms_seen.contains(&r.id);
        let q = boxed(r);
        if seen {
            pen.rect(q[0], q[2], alpha(CREAM, 0.13));
        }
        pen.poly(&q, if seen { 2.4 } else { 1.8 }, alpha(CREAM, if seen { 0.9 } else { 0.3 }));
    }
    for d in &level.doors {
        if !sim.s.doors.get(&d.id).map_or(d.locked, |s| s.locked) {
            continue;
        }
        let (s, c) = d.yaw.to_radians().sin_cos();
        let along = Vec2::new(c, -s) * d.w * 0.5;
        let at = d.at.xz();
        pen.line(map(at - along), map(at + along), 5.0, RED);
        let m = Vec2::from(map(at));
        for off in [Vec2::new(6.0, 6.0), Vec2::new(6.0, -6.0)] {
            pen.line((m - off).into(), (m + off).into(), 2.5, RED);
        }
    }
    for p in &sim.s.pins {
        let m = Vec2::from(map(p.pos.xz()));
        let d = [(m.x, m.y - 7.0), (m.x + 7.0, m.y), (m.x, m.y + 7.0), (m.x - 7.0, m.y)];
        pen.poly(&d, 2.0, AMBER);
    }
    for r in level.rooms.iter().filter(|r| sim.s.rooms_seen.contains(&r.id)) {
        let q = boxed(r);
        let (a, b) = (Vec2::from(q[0]), Vec2::from(q[2]));
        let (mid, wide) = ((a + b) * 0.5, (b - a).abs().x);
        let name = r.name.to_uppercase();
        if settings.text_size == 0 {
            pen.fit(FontId::Sign, 13.0, 1.0, wide - 8.0, (mid.x, mid.y - 8.0), Align::Center, CREAM, &name);
            continue;
        }
        // Larger names go onto more lines instead of getting smaller.
        let lines = pen.wrap(FontId::Sign, 13.0, wide - 8.0, &name);
        let step = pen.cap(13.0) * 1.35;
        let tall = lines.len() as f32 * step;
        // In a room too small for its name, the name stands above it and leaves the arrow in sight.
        let top = if tall + 24.0 > (b - a).abs().y {
            a.y.min(b.y) - 8.0 - tall + step
        } else {
            mid.y - 8.0 - (tall - step) * 0.5
        };
        for (i, l) in lines.iter().enumerate() {
            pen.text(FontId::Sign, 13.0, 1.0, (mid.x, top + step * i as f32), Align::Center, CREAM, l);
        }
    }
    let p = &sim.s.player;
    let fwd = dir(Vec2::new(-p.yaw.sin(), -p.yaw.cos()));
    let side = fwd.perp();
    let at = Vec2::from(map(p.pos.xz()));
    let tip = at + fwd * 17.0;
    let wing = [at - fwd * 11.0 + side * 10.0, at - fwd * 4.0, at - fwd * 11.0 - side * 10.0];
    for w in wing {
        pen.line(tip.into(), w.into(), 3.0, AMBER);
    }
    pen.line(wing[0].into(), wing[1].into(), 3.0, AMBER);
    pen.line(wing[1].into(), wing[2].into(), 3.0, AMBER);

    pen.line((1032.0, 170.0), (1032.0, 700.0), 1.5, alpha(CREAM, 0.35));
    pen.fit(FontId::SignBold, 24.0, 3.0, 390.0, (1060.0, 200.0), Align::Left, CREAM, &level.title.to_uppercase());
    pen.text(FontId::SignBold, 14.0, 2.0, (1060.0, 244.0), Align::Left, AMBER, "CURRENT TASK");
    // The task and the hints already given for it, smaller if need be so that all of them fit the column.
    let task = &sim.s.task;
    let hints = &task.hints[..task.shown.min(task.hints.len())];
    let mut cap = pen.cap(17.0);
    let least = pen.cap(0.0).max(14.0);
    let (words, given, step) = loop {
        let px = cap / 0.7;
        let words = pen.fonts.wrap(FontId::Ui, px, 390.0, &task.text);
        let given: Vec<_> = hints.iter().map(|h| pen.fonts.wrap(FontId::Ui, px, 372.0, h)).collect();
        let step = cap * 1.6;
        let lines = words.len() + given.iter().map(Vec::len).sum::<usize>();
        let tall = lines as f32 * step + if given.is_empty() { 0.0 } else { 46.0 + 8.0 * given.len() as f32 };
        if tall <= 430.0 || cap <= least {
            break (words, given, step);
        }
        cap = (cap - 0.5).max(least);
    };
    let mut y = 278.0;
    for l in &words {
        pen.exact(FontId::Ui, cap, 0.0, (1060.0, y), Align::Left, CREAM, l);
        y += step;
    }
    if !given.is_empty() {
        y += 16.0;
        pen.text(FontId::SignBold, 14.0, 2.0, (1060.0, y), Align::Left, AMBER, "HINTS SO FAR");
        y += 30.0;
        for hint in &given {
            pen.rect((1060.0, y - cap * 0.6), (1070.0, y - cap * 0.6 + 3.0), AMBER);
            for l in hint {
                pen.exact(FontId::Ui, cap, 0.0, (1078.0, y), Align::Left, CREAM, l);
                y += step;
            }
            y += 8.0;
        }
    }
    if let Some(r) = level.rooms.iter().find(|r| r.id == sim.room()) {
        let w = pen.text(FontId::SignBold, 14.0, 2.0, (148.0, 186.0), Align::Left, AMBER, "YOU ARE IN");
        pen.fit(FontId::Ui, 17.0, 0.0, 560.0, (168.0 + w, 186.0), Align::Left, CREAM, &r.name);
    }
    // The key runs along the foot of the map.
    let muted = alpha(CREAM, 0.7);
    pen.line((150.0, 702.0), (184.0, 702.0), 5.0, RED);
    pen.text(FontId::Ui, 13.0, 0.0, (196.0, 708.0), Align::Left, muted, "Way shut");
    pen.rect((350.0, 691.0), (384.0, 713.0), alpha(CREAM, 0.13));
    pen.text(FontId::Ui, 13.0, 0.0, (396.0, 708.0), Align::Left, muted, "Walked");
    pen.poly(&[(557.0, 695.0), (564.0, 702.0), (557.0, 709.0), (550.0, 702.0)], 2.0, AMBER);
    pen.text(FontId::Ui, 13.0, 0.0, (576.0, 708.0), Align::Left, muted, "Pin placed");
    let north = dir(Vec2::NEG_Y);
    let o = Vec2::new(970.0, 684.0);
    pen.line((o - north * 22.0).into(), (o + north * 22.0).into(), 2.0, muted);
    pen.line((o + north * 22.0).into(), (o + north * 10.0 + north.perp() * 8.0).into(), 2.0, muted);
    pen.line((o + north * 22.0).into(), (o + north * 10.0 - north.perp() * 8.0).into(), 2.0, muted);
    let n = o + north * 38.0;
    pen.text(FontId::SignBold, 13.0, 0.0, (n.x, n.y + 6.0), Align::Center, muted, "N");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_pictured_loadout_fits() {
        let kit = Kit::pictured();
        assert_eq!(kit.items.len(), 9);
        for i in &kit.items {
            assert!(kit.fits(i.kind, i.turned, i.x, i.y, Some(i.id)), "{:?} overlaps or leaves the tray", i.kind);
        }
        assert!(kit.is_fitted(Kind::LockingHead));
        assert!(kit.items.iter().all(|i| i.kind != Kind::LockingHead));
    }

    /// Things in the design picture, moved to another screen by what stays fixed there: the middle and the height.
    fn pictured_at(rx: f32, ry: f32, size: (u32, u32)) -> Vec2 {
        let k = size.1 as f32 / REF.1 as f32;
        Vec2::new(size.0 as f32 * 0.5 + (rx - 836.0) * k, ry * k)
    }

    #[test]
    fn pixels_pick_the_pictured_cells_on_wide_screens() {
        for size in [(1920, 1080), (2560, 1080), (3440, 1440)] {
            for (at, cell) in [((160.0, 190.0), (0, 0)), ((975.0, 190.0), (6, 0)), ((920.0, 720.0), (6, 4))] {
                assert_eq!(pick_cell(pictured_at(at.0, at.1, size), size), Some(cell), "{at:?} on {size:?}");
            }
            assert_eq!(pick_cell(pictured_at(1250.0, 400.0, size), size), None, "the reader is not the tray");
        }
    }

    #[test]
    fn narrow_screens_keep_the_whole_case_in_view() {
        for size in [(1920, 1200), (1280, 960), (3440, 1440)] {
            let cam = case_layout(size);
            for x in [-0.462, 0.462] {
                for z in [-0.296, 0.27] {
                    let p = project(&cam, size, ORIGIN + Vec3::new(x, 0.095, z));
                    assert!(
                        p.x >= 0.0 && p.x <= size.0 as f32 && p.y >= 0.0 && p.y <= size.1 as f32,
                        "{p} on {size:?}"
                    );
                }
            }
        }
    }

    #[test]
    fn every_cell_round_trips_through_the_camera() {
        let size = (1920, 1200);
        let cam = case_layout(size);
        for x in 0..COLUMNS {
            for y in 0..ROWS {
                let [x0, z0, x1, z1] = footprint(TRAY, x as f32, y as f32, (1, 1));
                let mid = ORIGIN + Vec3::new((x0 + x1) * 0.5, TRAY.y + 0.02, (z0 + z1) * 0.5);
                assert_eq!(pick_cell(project(&cam, size, mid), size), Some((x, y)));
            }
        }
    }

    #[test]
    fn a_weapon_lies_on_its_side_with_the_muzzle_left() {
        let (q, _) = lie(Kind::BoltDriver);
        assert!((q * Vec3::Z).distance(Vec3::NEG_X) < 1e-5);
        assert!((q * Vec3::Y).distance(Vec3::NEG_Z) < 1e-5);
        let (q, _) = lie(Kind::ArcCutter);
        assert!((q * Vec3::Z).distance(Vec3::X) < 1e-5);
    }
}
