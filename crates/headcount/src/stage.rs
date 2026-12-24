//! What the simulation looks like: turns one state of the game into a scene for the renderer.

use crate::show::Portrait;
use glam::{EulerRot, Mat4, Quat, Vec2, Vec3, Vec4};
use hc_asset::Pose;
use hc_render::{Align, Board, Camera, Draw, Flap, FontId, Fonts, Library, Light, Look, Particle, Puff, Scene};
use hc_sim::level::DoorKind;
use hc_sim::porter::{Mode, Porter};
use hc_sim::sim::Event;
use hc_sim::state::Action;
use hc_sim::{Kind, Sim, Weapon};
use std::collections::HashMap;
use std::sync::Arc;

/// Wishes of the player about how the picture moves.
#[derive(Clone, Copy)]
pub struct Comfort {
    pub fov: f32,
    pub bob: f32,
    pub shake: f32,
    pub flash: f32,
    pub brightness: f32,
    pub contrast: bool,
}

impl Default for Comfort {
    fn default() -> Self {
        Comfort { fov: 58.7, bob: 1.0, shake: 1.0, flash: 1.0, brightness: 1.0, contrast: false }
    }
}

struct Tiles {
    flaps: Vec<Flap>,
    /// Ticks each tile still waits before it turns.
    wait: Vec<f32>,
}

struct Spark {
    p: Particle,
    life: f32,
    span: f32,
    fall: f32,
}

pub struct Stage {
    pub lib: Arc<Library>,
    /// Where each person's eyes have got to, and how free the head is.
    pub(crate) gaze: HashMap<String, (Vec2, f32)>,
    /// What is in somebody's hands, by the prop's name.
    held: HashMap<String, Mat4>,
    level: String,
    tiles: HashMap<String, Tiles>,
    sparks: Vec<Spark>,
    pub portrait: Option<Portrait>,
    /// The camera is nobody's eyes: no hands in front of it.
    pub free: bool,
    /// Bolts that hit something: where, and which way the surface faced.
    bolts: Vec<(Vec3, Vec3)>,
    run: f32,
    busy: f32,
    pub time: f32,
    seed: u32,
    bob: f32,
    sway: Vec2,
    last_look: Vec2,
    shake: f32,
    flash: f32,
    look: Look,
    cut: bool,
    pub fade: f32,
    /// Extra darkness asked for from outside: level changes, menus.
    pub dim: f32,
}

pub fn key(kind: u64, s: &str) -> u64 {
    let h = s.bytes().fold(0xcbf2_9ce4_8422_2325u64, |h, b| (h ^ b as u64).wrapping_mul(0x100_0000_01b3));
    (h << 4 | kind) | 1 << 63
}

pub fn at(p: Vec3, q: Quat) -> Mat4 {
    Mat4::from_rotation_translation(q, p)
}

pub fn yaw(deg: f32) -> Quat {
    Quat::from_rotation_y(deg.to_radians())
}

impl Stage {
    pub fn new(lib: Arc<Library>) -> Stage {
        Stage {
            lib,
            gaze: HashMap::new(),
            held: HashMap::new(),
            level: String::new(),
            tiles: HashMap::new(),
            sparks: vec![],
            portrait: None,
            free: false,
            bolts: vec![],
            run: 0.0,
            busy: 0.0,
            time: 0.0,
            seed: 1,
            bob: 0.0,
            sway: Vec2::ZERO,
            last_look: Vec2::ZERO,
            shake: 0.0,
            flash: 0.0,
            look: Look::default(),
            cut: true,
            fade: 1.0,
            dim: 0.0,
        }
    }

    pub fn rand(&mut self) -> f32 {
        self.seed = self.seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (self.seed >> 8) as f32 / (1 << 24) as f32
    }
    pub fn spread(&mut self) -> Vec3 {
        Vec3::new(self.rand() - 0.5, self.rand() - 0.5, self.rand() - 0.5) * 2.0
    }

    /// Answer what happened since the last picture.
    pub fn react(&mut self, events: &[Event]) {
        for e in events {
            match e {
                Event::Shot(w) => {
                    self.flash = if *w == Weapon::Flare { 1.0 } else { 0.7 };
                    self.shake = self.shake.max(0.1);
                }
                Event::Impact { at, normal, what } => {
                    if what == "metal" || what == "soft" {
                        if self.bolts.len() >= 24 {
                            self.bolts.remove(0);
                        }
                        self.bolts.push((*at, *normal));
                    }
                    let n = if what == "arc" { 26 } else { 14 };
                    for _ in 0..n {
                        let v = (*normal + self.spread() * 0.8) * (1.5 + 3.5 * self.rand());
                        let span = 0.15 + 0.35 * self.rand();
                        let color =
                            if what == "arc" { Vec4::new(4.0, 7.0, 16.0, 1.0) } else { Vec4::new(14.0, 6.5, 1.8, 1.0) };
                        self.sparks.push(Spark {
                            p: Particle { pos: *at, size: 0.006, color, vel: v, kind: 1.0 },
                            life: span,
                            span,
                            fall: 9.0,
                        });
                    }
                }
                Event::Quake(k) => self.shake = self.shake.max(*k),
                Event::Hurt(_) => self.shake = self.shake.max(0.45),
                Event::Level(_) => {
                    self.cut = true;
                    self.bolts.clear();
                }
                _ => {}
            }
        }
    }

    pub fn cut(&mut self) {
        self.cut = true;
    }

    /// `eye` is the interpolated eye position; `look` the live yaw and pitch.
    pub fn frame(&mut self, sim: &Sim, fonts: &mut Fonts, eye: Vec3, look: Vec2, comfort: &Comfort, dt: f32) -> Scene {
        if self.level != sim.level.id {
            self.level = sim.level.id.clone();
            self.tiles.clear();
            self.sparks.clear();
            self.gaze.clear();
            self.cut = true;
        }
        self.time += dt;
        let mut sc = Scene { time: self.time, cut: std::mem::take(&mut self.cut), ..Default::default() };
        self.camera(sim, eye, look, comfort, dt, &mut sc);
        self.air(sim, dt, comfort, &mut sc);
        self.held = crate::show::people(self, sim, dt, &mut sc);
        self.place(sim, fonts, comfort, &mut sc);
        self.boards(sim, dt, &mut sc);
        self.porter(sim, &mut sc);
        crate::show::draw(self, sim, &mut sc);
        self.hands(sim, fonts, comfort, dt, &mut sc);
        self.particles(sim, dt, &mut sc);
        let goal = if sim.s.dead.is_some() { 0.85 } else { 0.0 };
        self.fade += (goal - self.fade).clamp(-dt * 0.9, dt * 0.5);
        sc.fade = self.fade.max(self.dim);
        sc.hurt = (sim.s.player.hurt * 0.8 + ((35.0 - sim.s.player.hp) / 35.0).max(0.0) * 0.4).min(1.0);
        sc.blur = if sim.s.player.air < 15.0 { 1.5 } else { 0.0 };
        sc
    }

    fn camera(&mut self, sim: &Sim, eye: Vec3, look: Vec2, c: &Comfort, dt: f32, sc: &mut Scene) {
        let p = &sim.s.player;
        let speed = Vec2::new(p.vel.x, p.vel.z).length();
        self.bob += (if p.grounded { (speed / 3.0).min(1.3) } else { 0.0 } - self.bob) * (dt * 7.0).min(1.0);
        let turn = look - self.last_look;
        self.last_look = look;
        let turn =
            Vec2::new((turn.x + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU) - std::f32::consts::PI, turn.y);
        self.sway = (self.sway + turn * 0.35) * (-dt * 9.0).exp();
        self.sway = self.sway.clamp_length_max(0.07);
        self.shake = (self.shake - dt * 1.4).max(0.0);
        let phase = p.stride * std::f32::consts::PI;
        // Lowest as the foot comes down.
        let lift = -(phase * 2.0).cos() * 0.016 * self.bob * c.bob;
        let side = phase.sin() * 0.011 * self.bob * c.bob;
        let k = self.shake.powf(1.2) * c.shake;
        let j = Vec3::new((self.time * 61.0).sin(), (self.time * 73.0).cos(), (self.time * 47.0).sin()) * k * 0.09;
        let rot = Quat::from_euler(
            EulerRot::YXZ,
            look.x + j.x * 0.4,
            look.y + p.kick[1] + j.y * 0.4,
            -p.lean * 0.14 + side * 0.3 + j.z * 0.5,
        );
        let run = if speed > 4.0 && p.grounded { 1.0 } else { 0.0 };
        self.run += (run - self.run) * (dt * 6.0).min(1.0);
        let zoom = 1.0 - 0.2 * p.aim + 0.06 * self.run * c.bob;
        let fov = if p.viewer.is_some() {
            let k = sim.mech("lens_in");
            (11.5 - 6.3 * k * k * (3.0 - 2.0 * k)).to_radians()
        } else {
            c.fov.to_radians() * zoom
        };
        sc.camera = Camera {
            eye: eye + rot * Vec3::new(side, 0.0, 0.0) + Vec3::Y * (lift - k * 0.035),
            forward: rot * Vec3::NEG_Z,
            up: rot * Vec3::Y,
            fov,
            fp_fov: 0.92 - 0.12 * p.aim,
        };
    }

    /// The grade and air of the room, blended as the player goes from one to the next.
    fn air(&mut self, sim: &Sim, dt: f32, c: &Comfort, sc: &mut Scene) {
        let mut v = serde_json::to_value(Look::default()).unwrap_or_default();
        if let Some(r) = sim.level.room_at(sc.camera.eye) {
            for (k, x) in &r.look {
                v[k] = x.clone();
            }
        }
        // For tuning a room without rebuilding its level: HC_LOOK='{"fog":0.01}'.
        if let Ok(Ok(serde_json::Value::Object(o))) = std::env::var("HC_LOOK").map(|t| serde_json::from_str(&t)) {
            for (k, x) in o {
                v[k] = x;
            }
        }
        let to: Look = serde_json::from_value(v).unwrap_or_default();
        let k = if sc.cut { 1.0 } else { (dt * 1.6).min(1.0) };
        let l = &mut self.look;
        let mix = |a: &mut f32, b: f32| *a += (b - *a) * k;
        mix(&mut l.exposure, to.exposure);
        mix(&mut l.fog, to.fog);
        mix(&mut l.wet, to.wet);
        mix(&mut l.bounce, to.bounce);
        mix(&mut l.desaturate, to.desaturate);
        for i in 0..3 {
            mix(&mut l.ambient[i], to.ambient[i]);
            mix(&mut l.fog_color[i], to.fog_color[i]);
            mix(&mut l.tint[i], to.tint[i]);
        }
        *l = Look {
            exposure: l.exposure,
            fog: l.fog,
            wet: l.wet,
            bounce: l.bounce,
            desaturate: l.desaturate,
            ambient: l.ambient,
            fog_color: l.fog_color,
            tint: l.tint,
            ..to
        };
        sc.look = *l;
        sc.look.exposure *= c.brightness;
    }

    fn draw(&self, name: &str, m: Mat4) -> Option<Draw> {
        self.lib.id(name).map(|id| Draw::new(id, m))
    }

    fn place(&mut self, sim: &Sim, fonts: &mut Fonts, c: &Comfort, sc: &mut Scene) {
        let level = sim.level.clone();
        for r in &level.rooms {
            sc.draws.extend(self.draw(&format!("shell/{}/{}", level.id, r.id), Mat4::IDENTITY));
        }
        let mark = if c.contrast { 1.0 } else { 0.35 };
        let focus = match &sim.focus {
            Some(hc_sim::player::Focus::Pickup(id)) => id.as_str(),
            _ => "",
        };
        for (i, p) in level.props.iter().enumerate() {
            if !p.when.is_empty() && sim.mech(&p.when) < 0.5 {
                continue;
            }
            let Some(id) = self.lib.id(&p.model) else { continue };
            let mut d = Draw::new(
                id,
                self.held.get(&p.id).copied().unwrap_or_else(|| sim.prop_matrix(p))
                    * Mat4::from_scale(Vec3::splat(p.scale)),
            );
            if !p.moves.is_empty() || !p.id.is_empty() {
                d.key = key(1, &format!("{}{i}", p.id));
            }
            if p.moves.iter().any(|m| !m.node.is_empty()) {
                let m = self.lib.model(id);
                let mut pose = Pose::rest(m);
                for q in p.moves.iter().filter(|q| !q.node.is_empty()) {
                    if let Some(n) = m.node(&q.node) {
                        let (_, r, t) = sim.move_matrix(q).to_scale_rotation_translation();
                        pose.turn(n, r);
                        pose.shift(n, t);
                    }
                }
                pose.solve(m);
                d.nodes = Some(Arc::new(pose.world));
            }
            d.glow = sim.lamp(&p.group);
            if let Some((node, by)) = &p.gone
                && (by.is_empty() || sim.mech(by) > 0.5)
                && let Some(n) = self.lib.model(id).node(node)
            {
                d.hidden = 1 << n;
            }
            sc.draws.push(d);
        }
        for d in &level.doors {
            let s = sim.s.doors.get(&d.id).copied().unwrap_or_default();
            let Some(id) = self.lib.id(&d.model) else { continue };
            let m = self.lib.model(id);
            let mut pose = Pose::rest(m);
            let k = s.at * s.at * (3.0 - 2.0 * s.at);
            let mut slide = |n: &str, by: Vec3| {
                if let Some(n) = m.node(n) {
                    pose.shift(n, by);
                }
            };
            slide("leaf_l", Vec3::X * -k * d.w * 0.48);
            slide("leaf_r", Vec3::X * k * d.w * 0.48);
            if let Some(n) = m.node("leaf") {
                match d.kind {
                    DoorKind::Slide | DoorKind::Shutter => pose.shift(n, Vec3::Y * k * d.h * 0.92),
                    _ => pose.turn(n, yaw(-96.0 * k)),
                }
            }
            if let Some(n) = m.node("wheel") {
                pose.turn(n, Quat::from_rotation_z(k * 7.0));
            }
            pose.solve(m);
            // The wheel and the gauge's needle sit on the leaf, though the model keeps them beside it.
            if let Some(leaf) = m.node("leaf") {
                let mut rest = Pose::rest(m);
                rest.solve(m);
                let carried = pose.world[leaf] * rest.world[leaf].inverse();
                for n in ["wheel", "needle.001"].iter().filter_map(|n| m.node(n)) {
                    pose.world[n] = carried * pose.world[n];
                }
            }
            // Doors are modelled at one size; openings differ a little.
            let size = m.max - m.min;
            let fit = Vec3::new((d.w / size.x).clamp(0.6, 1.8), (d.h / size.y).clamp(0.7, 1.4), 1.0);
            sc.draws.push(Draw {
                nodes: Some(Arc::new(pose.world)),
                key: key(2, &d.id),
                ..Draw::new(id, at(d.at, yaw(d.yaw)) * Mat4::from_scale(fit))
            });
        }
        for p in level.pickups.iter().filter(|p| sim.pickup_here(p)) {
            let (name, scale) = match p.item.split_once(':') {
                Some(("recording", _)) => ("items/recorder", 1.0),
                Some(_) => ("items/work_order", 1.0),
                None => (hc_sim::player::kind_named(&p.item).map_or("", Kind::model), 1.0),
            };
            let Some(id) = self.lib.id(name) else { continue };
            let m = self.lib.model(id);
            let hot = focus == p.id;
            let glow = if hot { mark + 0.4 } else { mark * (0.5 + 0.3 * (self.time * 2.0).sin()) };
            let weapon = name.starts_with("weapons/");
            let n = match p.item.as_str() {
                "bolt" => p.count.min(6),
                "flare" => p.count.min(5),
                _ => 1,
            };
            for k in 0..n {
                let off = Vec3::new((k % 3) as f32 * 0.035 - 0.035, 0.0, (k / 3) as f32 * 0.09);
                // Weapons lie on their side.
                let lay = if weapon { Quat::from_rotation_z(-std::f32::consts::FRAC_PI_2) } else { Quat::IDENTITY };
                let low = if weapon { -m.min.x.min(-m.max.x) } else { -m.min.y };
                let t = at(p.at, yaw(p.yaw))
                    * at(off + Vec3::Y * low.abs().min(0.2), lay)
                    * Mat4::from_scale(Vec3::splat(scale));
                sc.draws.push(Draw { highlight: glow, ..Draw::new(id, t) });
            }
        }
        for d in &sim.s.drops {
            if let Some(mut q) = self.draw(d.kind.model(), at(d.pos + Vec3::Y * 0.02, yaw(d.id as f32 * 77.0))) {
                q.highlight = mark;
                sc.draws.push(q);
            }
        }
        for p in &sim.s.pins {
            // A bolt driven to its collar.
            let q = Quat::from_rotation_arc(Vec3::Z, p.dir.normalize_or(Vec3::Z));
            if let Some(mut d) =
                self.draw("items/bolt", at(p.pos - p.dir * 0.05, q) * Mat4::from_scale(Vec3::splat(1.5)))
            {
                d.highlight = 0.25;
                sc.draws.push(d);
            }
        }
        for (p, n) in &self.bolts {
            let q = Quat::from_rotation_arc(Vec3::Z, -n.normalize_or(Vec3::Y));
            sc.draws.extend(self.draw("items/bolt", at(*p + *n * 0.03, q) * Mat4::from_scale(Vec3::splat(1.3))));
        }
        for (i, l) in level.lamps.iter().enumerate() {
            let mut k = sim.lamp(&l.group);
            if l.flicker > 0.0 {
                let t = self.time * 9.0 + i as f32 * 17.0;
                let n = (t.sin() * (t * 2.7).sin() + (t * 0.37).sin()) * 0.5;
                k *= 1.0 - l.flicker * c.flash * if n > 0.55 { 0.85 } else { 0.12 * (t * 5.0).sin().abs() };
            }
            if k < 0.004 {
                continue;
            }
            sc.lights.push(Light {
                pos: l.at,
                color: l.color * l.power * k,
                range: l.range,
                radius: l.radius,
                spot: l.aim.map(|a| {
                    ((a - l.at).normalize_or(Vec3::NEG_Y), l.cone[0].to_radians().cos(), l.cone[1].to_radians().cos())
                }),
                shadow: l.shadow,
                fog: l.fog,
            });
        }
        for f in &sim.s.flares {
            let t = self.time * 21.0 + f.id as f32;
            let k = (f.left / 2.0).min(1.0) * (0.88 + 0.12 * (t.sin() + (t * 2.3).sin()) * 0.5 * c.flash);
            // Down in a cradle the padded sides keep most of it in.
            let walled =
                ["cradle_a", "cradle_b"].iter().any(|c| sim.cradle_plate(c).is_some_and(|p| p.distance(f.pos) < 0.7));
            let shield = if walled { 0.15 } else { 1.0 };
            sc.lights.push(Light {
                pos: f.pos + Vec3::Y * 0.3,
                color: Vec3::new(1.0, 0.15, 0.055) * 19.0 * k * shield,
                range: 13.0,
                radius: 0.3,
                spot: None,
                shadow: 3,
                fog: 0.45,
            });
            let glow = |size: f32, c: Vec3| Particle {
                pos: f.pos + Vec3::Y * 0.03,
                size,
                color: c.extend(1.0),
                vel: Vec3::ZERO,
                kind: 2.0,
            };
            sc.particles.push(glow(0.09, Vec3::new(9.0, 3.4, 1.8) * k));
            sc.particles.push(glow(0.42, Vec3::new(0.7, 0.09, 0.03) * k));
            sc.puffs.push(Puff { pos: f.pos + Vec3::Y * 0.7, radius: 1.3, amount: 0.08, pad: [0.0; 3] });
            sc.puffs.push(Puff { pos: f.pos + Vec3::Y * 0.35, radius: 0.45, amount: 0.9 * k, pad: [0.0; 3] });
            // It spits: a handful of sparks always in the air, each on its own short arc.
            for n in 0..14 {
                let turn = self.time * (1.5 + 0.11 * n as f32) + n as f32 * 0.618;
                let (u, round) = (turn.fract(), turn.floor());
                let a = (round * 12.9 + n as f32 * 78.2 + f.id as f32).sin() * 43.7;
                let out = Vec3::new(a.sin(), 0.0, a.cos()) * (0.35 + 0.3 * (a * 3.1).sin().abs());
                let up = 3.0 + 0.9 * (a * 1.7).sin();
                let s = u * 0.75;
                sc.particles.push(Particle {
                    pos: f.pos + Vec3::Y * 0.04 + out * s + Vec3::Y * (up * s - 4.9 * s * s),
                    size: 0.011,
                    color: (Vec3::new(22.0, 9.0, 2.6) * k * (1.0 - u)).extend(1.0),
                    vel: out + Vec3::Y * (up - 9.8 * s),
                    kind: 1.0,
                });
            }
            if let Some(d) =
                self.draw("items/flare_shell", at(f.pos, Quat::from_euler(EulerRot::YXZ, f.id as f32, 1.5, 0.0)))
            {
                sc.draws.push(Draw { shadow: false, ..d });
            }
        }
        // Painted lettering takes the light that falls on it, flares included.
        for s in &level.signs {
            let on = at(s.at, yaw(s.yaw));
            let f = if s.bold { FontId::SignBold } else { FontId::Sign };
            let paint = Vec3::from(s.color);
            let lit =
                paint * (light_on(&sc.lights, s.at, on.transform_vector3(Vec3::Z)) + Vec3::splat(0.03 + s.glow * 2.0));
            let color = [lit.x, lit.y, lit.z, 0.92];
            let mut y = 0.0;
            for (i, line) in s.text.split('\n').enumerate() {
                let size = if s.bold && i > 0 { s.size * 0.42 } else { s.size };
                y -= if i > 0 { size * 1.25 } else { 0.0 };
                sc.world_ui.text(fonts, on, f, size, size * 0.06, Vec2::new(0.0, y), Align::Center, color, line);
            }
        }
        for a in &sim.arcs {
            sc.lights.push(Light {
                pos: *a,
                color: Vec3::new(0.35, 0.6, 1.4) * 2.2,
                range: 4.5,
                radius: 0.06,
                spot: None,
                shadow: 0,
                fog: 0.15,
            });
        }
        for e in level.emitters.iter().filter(|e| e.kind == "fog") {
            sc.puffs.push(Puff { pos: e.at, radius: e.size, amount: 0.05 * e.rate, pad: [0.0; 3] });
        }
    }

    fn boards(&mut self, sim: &Sim, dt: f32, sc: &mut Scene) {
        let dt = dt * 60.0;
        for b in &sim.level.boards {
            let n = (b.columns * b.rows) as usize;
            let blank = if b.portrait { 14 } else { 0 };
            let mut want = vec![blank as u32; n];
            if b.portrait {
                if let Some(p) = &self.portrait {
                    let (face, now) = (sim.s.host.face, p.now(sim));
                    for (i, w) in want.iter_mut().enumerate() {
                        let (x, y) = (i as u32 % b.columns, i as u32 / b.columns);
                        // The face comes in tile by tile rather than fading.
                        let order = ((x * 73 + y * 151) % 97) as f32 / 97.0;
                        if order < face * 1.02 {
                            *w = p.at(now, x, y, b.columns, b.rows) as u32;
                        }
                    }
                }
            } else {
                let text = sim.s.boards.get(&b.id).map_or(b.text.as_str(), String::as_str).to_uppercase();
                for (row, line) in text.split('\n').take(b.rows as usize).enumerate() {
                    let l = line.chars().count().min(b.columns as usize);
                    let from = (b.columns as usize - l) / 2;
                    for (k, ch) in line.chars().take(l).enumerate() {
                        want[row * b.columns as usize + from + k] = if ch == ' ' { 0 } else { ch as u32 };
                    }
                }
            }
            let key = b.id.clone();
            if self.tiles.get(&key).is_none_or(|t| t.flaps.len() != n) {
                let flaps = want.iter().map(|w| Flap { from: *w, to: *w, turn: 1.0, pad: 0.0 }).collect();
                self.tiles.insert(key.clone(), Tiles { flaps, wait: vec![0.0; n] });
            }
            let mut seed = self.seed;
            let Some(t) = self.tiles.get_mut(&key) else { continue };
            for i in 0..n {
                seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                let r = (seed >> 8) as f32 / (1 << 24) as f32;
                let f = &mut t.flaps[i];
                if f.turn < 1.0 {
                    f.turn = (f.turn + dt * 0.14).min(1.0);
                    if f.turn >= 1.0 {
                        f.from = f.to;
                    }
                } else {
                    let far = if b.portrait { (f.to as i32 - want[i] as i32).abs() > 7 } else { f.to != want[i] };
                    if far {
                        if t.wait[i] <= 0.0 {
                            // Letters settle from the left, so that a line can be read as it comes in.
                            let column = (i as u32 % b.columns) as f32;
                            t.wait[i] = 1.0 + if b.portrait { r * 26.0 } else { column * 0.9 + r * 6.0 };
                        }
                        t.wait[i] -= dt;
                        if t.wait[i] <= 0.0 {
                            // Letters run through a few others before they stop.
                            let pass = !b.portrait && r > 0.62;
                            f.from = f.to;
                            f.to = if pass { 65 + (seed >> 9) % 26 } else { want[i] };
                            f.turn = 0.0;
                            t.wait[i] = if pass { 1.0 } else { 0.0 };
                        }
                    }
                }
            }
            self.seed = seed;
            let mut transform = at(b.at, yaw(b.yaw));
            if let Some(p) = sim.level.prop(&b.on).filter(|_| !b.on.is_empty()) {
                transform = sim.prop_matrix(p) * at(p.at, yaw(p.yaw)).inverse() * transform;
            }
            sc.boards.push(Board {
                transform,
                columns: b.columns,
                rows: b.rows,
                tile: (b.tile[0], b.tile[1]),
                gap: b.tile[0] * 0.035,
                glow: b.glow,
                letters: !b.portrait,
                tint: b.color.into(),
                flaps: t.flaps.clone(),
            });
        }
    }

    fn porter(&mut self, sim: &Sim, sc: &mut Scene) {
        if let (Some(p), Some((place, dir))) = (&sim.s.porter, sim.porter_place()) {
            self.porter_at(sim, p, place, dir, "porter", sc);
        }
        if let Some((p, place, dir, _)) = sim.gate_porter() {
            self.porter_at(sim, &p, place, dir, "gate_porter", sc);
        }
    }

    fn porter_at(&mut self, sim: &Sim, p: &Porter, place: Vec3, dir: Vec3, name: &str, sc: &mut Scene) {
        let Some(id) = self.lib.id("machines/porter") else { return };
        let lib = self.lib.clone();
        let m = lib.model(id);
        let base = at(place + Vec3::Y * (1.0 - p.low) * 7.0, Quat::from_rotation_y(dir.x.atan2(dir.z)));
        let inv = base.inverse();
        let mut pose = Pose::rest(m);
        let n = |s: &str| m.node(s);
        let t = self.time;
        let to = inv.transform_point3(p.beam);
        let face = to.x.atan2(to.z);
        let trapped = matches!(p.mode, Mode::Trapped | Mode::Strain);
        let struggle = if trapped { (t * 19.0).sin() * 0.12 } else { 0.0 };
        let lean = (-p.v * 0.035 + (t * 1.3).sin() * 0.03).clamp(-0.3, 0.3);
        let down = if p.mode == Mode::Down { (p.t as f32 / 240.0).min(1.0) } else { 0.0 };
        if let Some(k) = n("turret") {
            pose.turn(k, Quat::from_rotation_y(face + struggle));
        }
        // It leans its whole hanging weight toward what it reaches for.
        let hands = p.hands.map(|h| inv.transform_point3(h));
        let mid = (hands[0] + hands[1]) * 0.5;
        let out = Vec2::new(mid.x, mid.z).length();
        let tilt = ((out - 0.5) * 0.22).clamp(0.0, 0.42);
        for (name, q) in [
            ("mast0", Quat::from_rotation_x(-tilt - lean)),
            ("mast1", Quat::from_rotation_z(struggle * 1.5 + (t * 0.9).sin() * 0.03)),
            ("mast2", Quat::from_rotation_x(-tilt * 0.5 + down * 0.3)),
            (
                "torso",
                Quat::from_rotation_z((t * 1.1).sin() * 0.03 * (1.0 - down) + struggle + down * 0.2)
                    * Quat::from_rotation_x(down * 0.3),
            ),
            (
                "head",
                Quat::from_rotation_x(down * 0.75 + (t * 0.7).sin() * 0.04 * (1.0 - down))
                    * Quat::from_rotation_z(down * 0.35),
            ),
            ("leg_l", Quat::from_rotation_x(tilt + lean * 2.0 + (t * 1.7).sin() * 0.06)),
            ("leg_r", Quat::from_rotation_x(tilt + lean * 1.6 + (t * 1.5 + 1.0).sin() * 0.07)),
        ] {
            if let Some(k) = n(name) {
                pose.turn(k, q);
            }
        }
        pose.solve(m);
        let open = match p.mode {
            Mode::Windup | Mode::Tagging => 0.55,
            Mode::Strike if p.t < 9 => 0.7,
            Mode::Strike | Mode::Carry => -0.05,
            _ => 0.12,
        };
        for (side, prefix) in ["l", "r"].into_iter().enumerate() {
            let g = |s: &str| n(&format!("{prefix}_{s}"));
            let (Some(up), Some(fore), Some(wrist)) = (g("upper"), g("fore"), g("wrist")) else { continue };
            // Which hand goes where depends on which way the turret faces.
            let sh = |k: usize| pose.world[k].w_axis.truncate();
            let near = usize::from((sh(up) - hands[0]).length() > (sh(up) - hands[1]).length());
            let pick = if (hands[0] - hands[1]).length() < 0.3 { side } else { near };
            let grip = hands[pick];
            let shoulder = sh(up);
            let along = (grip - shoulder).normalize_or(Vec3::NEG_Y);
            let aim = grip - (along * 0.6 + Vec3::NEG_Y * 0.4).normalize() * 0.72;
            let out = if side == 0 { 1.0 } else { -1.0 };
            let turned = Quat::from_rotation_y(face);
            pose.reach(m, up, fore, wrist, aim, shoulder + turned * Vec3::new(out * 1.6, -0.6, -0.8));
            let w = pose.world[wrist];
            let tip = w.transform_point3(Vec3::new(0.0, -0.75, 0.0));
            pose.aim(m, wrist, tip, grip);
            for (name, s) in [("tong_a", 1.0f32), ("tong_b", -1.0)] {
                if let Some(k) = g(name) {
                    pose.turn(k, Quat::from_rotation_z(open * s));
                }
            }
        }
        for k in 0..4 {
            if let Some(k) = n(&format!("wheel_{k}")) {
                pose.turn(k, Quat::from_rotation_x((p.s + p.spur) / 0.095));
            }
        }
        if let Some(k) = n("beam") {
            let o = pose.world[k].w_axis.truncate();
            let d = to - o;
            pose.turn(k, Quat::from_rotation_x((-d.y).atan2(Vec2::new(d.x, d.z).length()).clamp(-0.3, 1.3)));
        }
        pose.solve(m);
        let lens =
            n("socket_beam").map_or(place - Vec3::Y * 0.7, |k| base.transform_point3(pose.world[k].w_axis.truncate()));
        let hunting =
            sim.s.player.tagged || p.rage > 0.0 || matches!(p.mode, Mode::Windup | Mode::Tagging | Mode::Strike);
        let glow = if p.mode == Mode::Down { 1.0 - down } else { 1.0 };
        if glow > 0.02 {
            sc.lights.push(Light {
                pos: lens,
                color: if hunting { Vec3::new(1.0, 0.16, 0.05) } else { Vec3::new(1.0, 0.72, 0.36) } * 90.0 * glow,
                range: 14.0,
                radius: 0.05,
                spot: Some(((p.beam - lens).normalize_or(Vec3::NEG_Y), 0.985, 0.955)),
                shadow: 3,
                fog: 3.0,
            });
        }
        sc.draws.push(Draw { nodes: Some(Arc::new(pose.world)), key: key(4, name), glow, ..Draw::new(id, base) });
    }

    fn hands(&mut self, sim: &Sim, fonts: &mut Fonts, c: &Comfort, dt: f32, sc: &mut Scene) {
        self.flash = (self.flash - dt * 9.0).max(0.0);
        let p = &sim.s.player;
        let cam = &sc.camera;
        let rot = Quat::from_mat3(&glam::Mat3::from_cols(cam.forward.cross(cam.up), cam.up, -cam.forward));
        let shown = match p.action {
            Action::Raise(w) => w,
            Action::Lower(_) => p.weapon,
            _ => p.weapon,
        };
        if self.free || sim.is("released") || p.viewer.is_some() {
            return;
        }
        let empty = self.empty_hands(p, sc);
        let cam = &sc.camera;
        let Some(w) = shown else { return };
        let Some(id) = self.lib.id(w.kind().model()) else { return };
        let lib = self.lib.clone();
        let m = lib.model(id);
        let t = p.t as f32;
        let ease = |x: f32| {
            let x = x.clamp(0.0, 1.0);
            x * x * (3.0 - 2.0 * x)
        };
        let away = match p.action {
            Action::Raise(_) => 1.0 - ease(t / 20.0),
            Action::Lower(_) => ease(t / 14.0),
            _ => 0.0,
        };
        let busy = match p.action {
            Action::Heal => t < 98.0,
            Action::Give => t < 60.0,
            Action::Lever => t < 34.0,
            Action::Tear => true,
            _ => false,
        };
        self.busy += (busy as u8 as f32 - self.busy) * (dt * 13.0).min(1.0);
        let away = away.max(self.busy);
        let kick = if p.action == Action::Fire { (-t * 0.22).exp() * (t * 0.7 + 0.2).min(1.0) } else { 0.0 };
        let (hip, sight, power) = match w {
            Weapon::Driver => (Vec3::new(0.19, -0.15, -0.44), Vec3::new(0.0, -0.115, -0.36), 1.0),
            Weapon::Flare => (Vec3::new(0.16, -0.15, -0.44), Vec3::new(0.0, -0.085, -0.4), 1.4),
            Weapon::Cutter => (Vec3::new(0.17, -0.18, -0.4), Vec3::new(0.08, -0.15, -0.38), 0.0),
        };
        let mut o = hip.lerp(sight, ease(p.aim));
        let calm = 1.0 - 0.75 * p.aim;
        let phase = p.stride * std::f32::consts::PI;
        o += Vec3::new(phase.sin() * 0.012, -(phase * 2.0).cos() * 0.006, 0.0) * self.bob * calm * c.bob.max(0.3);
        o += Vec3::new(self.sway.x, -self.sway.y, 0.0) * 0.35 * calm;
        o += Vec3::new(0.0, (self.time * 1.3).sin() * 0.0016, 0.0);
        o += Vec3::new(0.02, -0.32, 0.08) * away + Vec3::new(0.0, 0.012, 0.065) * kick * power;
        o += Vec3::new(-0.05, -0.055, 0.05) * self.run;
        let reload = if p.action == Action::Reload {
            (t / if w == Weapon::Driver { 112.0 } else { 84.0 }).min(1.0)
        } else {
            0.0
        };
        let dip = (reload * std::f32::consts::PI).sin();
        o += Vec3::new(-0.03, -0.05, 0.03) * dip;
        let inspect = if p.action == Action::Inspect { ease(t / 25.0) * ease((150.0 - t) / 25.0) } else { 0.0 };
        let r = Quat::from_euler(
            EulerRot::YXZ,
            0.05 * (1.0 - p.aim) + self.sway.x * 1.2 * calm + inspect * 0.9 + self.run * 0.42,
            kick * 0.13 * power - self.sway.y * 1.0 * calm - away * 0.7 + dip * 0.22 + inspect * 0.12 - self.run * 0.16,
            -0.02 - dip * 0.35 - inspect * 0.25,
        );
        // Models face +Z; the hand holds them pointing along the view.
        let base = at(cam.eye + rot * o, rot * r * yaw(180.0));
        let mut pose = Pose::rest(m);
        if let Some(k) = m.node("trigger") {
            pose.turn(k, Quat::from_rotation_x(if kick > 0.2 { -0.3 } else { 0.0 }));
        }
        match w {
            Weapon::Driver => {
                if let Some(k) = m.node("bolt_carrier") {
                    pose.shift(k, Vec3::NEG_Z * 0.05 * kick.max(if (0.7..0.85).contains(&reload) { 1.0 } else { 0.0 }));
                }
                if let Some(k) = m.node("magazine") {
                    let out = ease((reload - 0.12) / 0.14) * (1.0 - ease((reload - 0.45) / 0.2));
                    pose.shift(k, Vec3::NEG_Y * 0.35 * out);
                }
            }
            Weapon::Flare => {
                if let Some(k) = m.node("barrel") {
                    pose.turn(
                        k,
                        Quat::from_rotation_x(0.95 * ease(reload / 0.2) * (1.0 - ease((reload - 0.75) / 0.2))),
                    );
                }
            }
            Weapon::Cutter => {
                let on = p.action == Action::Cut;
                let close = if on { 0.12 + (self.time * 50.0).sin() * 0.01 } else { 0.0 };
                for (n, s) in [("prong_upper", 1.0f32), ("prong_lower", -1.0)] {
                    if let Some(k) = m.node(n) {
                        pose.turn(k, Quat::from_rotation_x(close * s));
                    }
                }
            }
        }
        pose.solve(m);
        let socket = |s: &str| m.node(s).map(|k| base * pose.world[k]);
        for (i, part) in w.sockets().into_iter().enumerate() {
            if sim.s.kit.fitted[w as usize].mods[i] {
                if let (Some(q), Some(mut d)) =
                    (socket(["socket_mod_a", "socket_mod_b"][i]), self.draw(part.model(), Mat4::IDENTITY))
                {
                    d.transform = q;
                    d.first_person = true;
                    d.shadow = false;
                    d.key = key(6, part.model());
                    sc.draws.push(d);
                }
            }
        }
        if let (Weapon::Driver, Some(q)) = (w, socket("socket_display")) {
            let (n, r) = (sim.s.kit.loaded[0], sim.s.kit.count(Kind::Bolt));
            let amber = if n == 0 { [1.0, 0.16, 0.05, 1.0] } else { [1.0, 0.5, 0.1, 1.0] };
            sc.fp_ui.gain = 2.2;
            sc.fp_ui.text(
                fonts,
                q,
                FontId::SignBold,
                0.021,
                0.001,
                Vec2::new(-0.004, -0.0075),
                Align::Center,
                amber,
                &format!("{n:02}"),
            );
            sc.fp_ui.text(
                fonts,
                q,
                FontId::Sign,
                0.012,
                0.0005,
                Vec2::new(0.018, -0.0075),
                Align::Center,
                [0.9, 0.42, 0.09, 1.0],
                &r.min(99).to_string(),
            );
        }
        if let (Weapon::Cutter, Some(q)) = (w, socket("socket_display")) {
            let hot = p.overheated;
            for k in 0..5 {
                let on = p.cell > k as f32 * 20.0 + 2.0;
                let x = -0.02 + k as f32 * 0.009;
                let col = if hot { [1.0, 0.12, 0.04, 1.0] } else { [0.35, 0.75, 1.0, 1.0] };
                let col = if on { col } else { [0.05, 0.06, 0.08, 1.0] };
                sc.fp_ui.rect(q, Vec2::new(x, 0.006), Vec2::new(x + 0.006, -0.006), col);
            }
        }
        if let (Action::Cut, Some(a), Some(b)) = (p.action, socket("socket_arc_a"), socket("socket_arc_b")) {
            let (a, b) = (a.w_axis.truncate(), b.w_axis.truncate());
            let end = sim.arcs.first().copied().unwrap_or((a + b) * 0.5 + cam.forward * 0.05);
            for from in [a, b, a] {
                let mut p0 = from;
                for k in 1..=5 {
                    let q = from.lerp(end, k as f32 / 5.0) + if k < 5 { self.spread() * 0.012 } else { Vec3::ZERO };
                    sc.particles.push(Particle {
                        pos: p0,
                        size: 0.0035,
                        color: Vec4::new(6.0, 11.0, 26.0, 1.0),
                        vel: q - p0,
                        kind: 4.0,
                    });
                    p0 = q;
                }
            }
            sc.lights.push(Light {
                pos: (a + b) * 0.5,
                color: Vec3::new(0.3, 0.55, 1.5) * 0.32,
                range: 4.0,
                radius: 0.04,
                spot: None,
                shadow: 0,
                fog: 0.15,
            });
        }
        if let (true, Some(q)) = (self.flash > 0.01, socket("socket_muzzle")) {
            let col = if w == Weapon::Flare { Vec3::new(1.0, 0.3, 0.1) } else { Vec3::new(1.0, 0.72, 0.4) };
            let pos = q.w_axis.truncate();
            let k = self.flash * c.flash.max(0.25);
            sc.lights.push(Light {
                pos,
                color: col * 26.0 * k,
                range: 8.0,
                radius: 0.04,
                spot: None,
                shadow: 0,
                fog: 1.0,
            });
            sc.particles.push(Particle {
                pos: pos + cam.forward * 0.06,
                size: 0.09,
                color: (col * 9.0 * k).extend(1.0),
                vel: Vec3::ZERO,
                kind: 2.0,
            });
        }
        if !empty {
            let (clip, at) = match (w, p.action) {
                (Weapon::Driver, Action::Fire) => ("bolt_fire", t / 60.0),
                (Weapon::Driver, Action::Reload) => ("bolt_reload", t / 60.0),
                (Weapon::Driver, _) => ("bolt_idle", self.time),
                (Weapon::Flare, Action::Fire) => ("flare_fire", t / 60.0),
                (Weapon::Flare, Action::Reload) => ("flare_reload", t / 60.0),
                (Weapon::Flare, _) => ("flare_idle", self.time),
                (Weapon::Cutter, Action::Cut | Action::Bridge) => ("cutter_use", self.time),
                (Weapon::Cutter, _) => ("cutter_idle", self.time),
            };
            self.arms(clip, at, Some(base), sc);
        }
        sc.draws.push(Draw {
            nodes: Some(Arc::new(pose.world)),
            key: key(5, w.kind().model()),
            first_person: true,
            shadow: false,
            ..Draw::new(id, base)
        });
    }

    /// What the hands do without a tool. True while they are at it.
    fn empty_hands(&self, p: &hc_sim::state::Player, sc: &mut Scene) -> bool {
        let t = p.t as f32 / 60.0;
        let (clip, at) = match p.action {
            Action::Heal => ("heal", t),
            Action::Give => ("radio_give", t),
            // Quicker than it was drawn, so that the player is not kept waiting.
            Action::Lever => ("pull_lever", t * 1.6),
            Action::Tear => ("tear_tag", p.tear * 1.2),
            _ => return false,
        };
        self.arms(clip, at, None, sc);
        true
    }

    /// The player's own arms: at the tool, so that the hands stay on it however it moves, or at the camera.
    fn arms(&self, clip: &str, time: f32, on: Option<Mat4>, sc: &mut Scene) {
        let Some(id) = self.lib.id("player/arms") else { return };
        let m = self.lib.model(id);
        let Some(c) = m.clip(clip) else { return };
        let mut pose = Pose::rest(m);
        pose.apply(m, c, time, clip.ends_with("_idle") || clip == "cutter_use", 1.0);
        pose.solve(m);
        let grip = m
            .joints
            .iter()
            .find(|j| m.nodes[j.node].name == "weapon")
            .map_or(Mat4::IDENTITY, |j| pose.world[j.node] * j.inverse_bind);
        let base = match on {
            Some(tool) => tool * grip.inverse(),
            None => self.camera_base(sc),
        };
        sc.draws.push(Draw {
            nodes: Some(Arc::new(pose.world)),
            key: key(8, "arms"),
            first_person: true,
            shadow: false,
            ..Draw::new(id, base)
        });
    }

    fn camera_base(&self, sc: &Scene) -> Mat4 {
        let c = &sc.camera;
        at(c.eye, Quat::from_mat3(&glam::Mat3::from_cols(c.forward.cross(c.up), c.up, -c.forward)) * yaw(180.0))
    }

    fn particles(&mut self, sim: &Sim, dt: f32, sc: &mut Scene) {
        let eye = sc.camera.eye;
        for e in &sim.level.emitters {
            if e.kind == "fog" || (e.at - eye).length() > 30.0 || !e.when.is_empty() && sim.mech(&e.when) < 0.5 {
                continue;
            }
            let per_second = match e.kind.as_str() {
                "steam" => 26.0,
                "sparks" => 30.0,
                "drip" => 1.2,
                _ => 5.0,
            } * e.rate;
            if self.rand() > per_second * dt {
                continue;
            }
            let s = self.spread();
            let k = self.rand();
            self.sparks.push(match e.kind.as_str() {
                "steam" => Spark {
                    p: Particle {
                        pos: e.at + s * 0.05,
                        size: 0.14 * e.size,
                        color: Vec4::new(0.8, 0.84, 0.9, 0.16),
                        vel: e.dir * (1.2 + k) + s * 0.25,
                        kind: 0.0,
                    },
                    life: 1.6,
                    span: 1.6,
                    fall: -0.4,
                },
                "sparks" => Spark {
                    p: Particle {
                        pos: e.at,
                        size: 0.005,
                        color: Vec4::new(14.0, 7.0, 2.0, 1.0),
                        vel: e.dir * 1.5 + s * 1.6,
                        kind: 1.0,
                    },
                    life: 0.5,
                    span: 0.5,
                    fall: 8.0,
                },
                "drip" => Spark {
                    p: Particle {
                        pos: e.at,
                        size: 0.006,
                        color: Vec4::new(0.6, 0.7, 0.8, 0.6),
                        vel: Vec3::NEG_Y,
                        kind: 1.0,
                    },
                    life: 0.7,
                    span: 0.7,
                    fall: 9.8,
                },
                _ => Spark {
                    p: Particle {
                        pos: e.at + s * e.size,
                        size: 0.006,
                        color: Vec4::new(0.7, 0.66, 0.6, 0.35),
                        vel: s * 0.05,
                        kind: 3.0,
                    },
                    life: 7.0,
                    span: 7.0,
                    fall: 0.0,
                },
            });
        }
        for f in &sim.s.flares {
            if self.rand() < 40.0 * dt {
                let v = Vec3::Y * 1.2 + self.spread() * 1.1;
                self.sparks.push(Spark {
                    p: Particle { pos: f.pos, size: 0.005, color: Vec4::new(12.0, 3.0, 1.0, 1.0), vel: v, kind: 1.0 },
                    life: 0.4,
                    span: 0.4,
                    fall: 3.0,
                });
            }
            if self.rand() < 9.0 * dt {
                let v = Vec3::Y * 0.6 + self.spread() * 0.12;
                self.sparks.push(Spark {
                    p: Particle {
                        pos: f.pos + Vec3::Y * 0.1,
                        size: 0.1,
                        color: Vec4::new(0.5, 0.45, 0.45, 0.13),
                        vel: v,
                        kind: 0.0,
                    },
                    life: 2.4,
                    span: 2.4,
                    fall: -0.2,
                });
            }
        }
        for s in &mut self.sparks {
            s.life -= dt;
            s.p.vel.y -= s.fall * dt;
            s.p.pos += s.p.vel * dt;
            if s.p.kind == 0.0 {
                s.p.size += dt * 0.28;
                s.p.vel *= 1.0 - dt * 0.8;
            }
        }
        self.sparks.retain(|s| s.life > 0.0);
        let n = self.sparks.len().saturating_sub(3000);
        self.sparks.drain(..n);
        sc.particles.extend(self.sparks.iter().map(|s| {
            let k = (s.life / s.span).clamp(0.0, 1.0);
            let k = if s.p.kind == 0.0 || s.p.kind == 3.0 { (k * (1.0 - k) * 4.0).sqrt() } else { k };
            let mut p = s.p;
            if p.kind == 1.0 {
                p.color *= k
            } else {
                p.color.w *= k
            }
            p
        }));
    }
}

/// Light a matt white surface sends back at a place, from every lamp in front of it.
fn light_on(lights: &[Light], at: Vec3, normal: Vec3) -> Vec3 {
    let mut sum = Vec3::ZERO;
    for l in lights {
        let to = l.pos - at;
        let d2 = to.length_squared().max(l.radius * l.radius).max(1e-4);
        let dir = to / d2.sqrt();
        let edge = (1.0 - (d2 / (l.range * l.range)).powi(2)).clamp(0.0, 1.0);
        let cone = l
            .spot
            .map_or(1.0, |(axis, inner, outer)| ((-dir.dot(axis) - outer) / (inner - outer).max(1e-3)).clamp(0.0, 1.0));
        sum += l.color * (normal.dot(dir).max(0.0) * edge * edge * cone * cone / d2 / std::f32::consts::PI);
    }
    sum
}
