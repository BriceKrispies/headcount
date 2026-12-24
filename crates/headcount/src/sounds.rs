//! What is heard: the simulation's events, and everything continuous read off its state each frame.

use glam::Vec3;
use hc_audio::{Audio, Key, Volumes};
use hc_sim::level::{BoardDef, DoorKind, Room};
use hc_sim::porter::{Mode, Rail};
use hc_sim::state::Action;
use hc_sim::{Event, Sim, Weapon};
use std::collections::{HashMap, HashSet};

/// How a machine is voiced: its running loop and a sound for each state it can enter.
pub struct Machine {
    pub key: &'static str,
    pub run: &'static str,
    /// Loop gain when still, and the speed (m/s) at which it is full.
    pub idle: f32,
    pub full: f32,
    pub enter: &'static [(&'static str, &'static str)],
}

// Later chapters: one row each, voiced by calling `Sounds::machine` every frame.
pub const USHER: Machine = Machine {
    key: "usher",
    run: "usher_roll_loop",
    idle: 0.35,
    full: 2.5,
    enter: &[
        ("search", "usher_hood"),
        ("alert", "usher_alert"),
        ("grab", "usher_grab"),
        ("jam", "usher_jam"),
        ("die", "usher_die"),
    ],
};
pub const ORDERLY: Machine = Machine {
    key: "orderly",
    run: "orderly_crawl_loop",
    idle: 0.25,
    full: 1.8,
    enter: &[
        ("turn", "orderly_ear"),
        ("listen", "orderly_listen"),
        ("tape", "orderly_tape"),
        ("drop", "orderly_drop"),
        ("die", "orderly_die"),
    ],
};
pub const MATRON: Machine = Machine {
    key: "matron",
    run: "matron_hum_loop",
    idle: 0.5,
    full: 1.5,
    enter: &[
        ("move", "matron_servo"),
        ("clasp", "matron_clasp"),
        ("needle", "matron_needle"),
        ("screen", "matron_screen"),
        ("vent", "matron_vent"),
        ("feed_cut", "matron_feed_cut"),
        ("die", "matron_die"),
    ],
};
/// Mechanisms that are heard while they move: name prefix, loop, start and stop.
const MOVING: &[(&str, &str, &str, &str)] = &[
    ("trolley", "trolley_roll_loop", "", ""),
    ("recall", "lift_loop", "lift_start", "lift_stop"),
    ("gangway", "trolley_roll_loop", "", "relay_click"),
    ("wb", "trolley_roll_loop", "", ""),
    ("winch", "trolley_roll_loop", "", ""),
    ("screen_across", "trolley_roll_loop", "", ""),
];

/// Occlusion rays allowed in one frame, and how many frames an answer stays good.
const RAYS: u32 = 6;
const FRESH: u64 = 12;

/// Interface sounds: a short word, or any sound name.
pub fn ui(audio: &mut Audio, what: &str) {
    let name = match what {
        "tick" | "move" => "ui_tick",
        "tab" => "ui_tab",
        "deny" => "ui_deny",
        "open" => "case_open",
        "close" => "case_close",
        "pick" => "item_pick",
        "drop" => "item_drop",
        "rotate" => "item_rotate",
        other => other,
    };
    audio.play(name, None, 1.0, 0.0);
}

fn hash(s: &str) -> u32 {
    s.bytes().fold(0x811C_9DC5, |h, b| (h ^ b as u32).wrapping_mul(0x0100_0193))
}

#[derive(Default)]
struct PorterEar {
    dir: Vec3,
    hands: [Vec3; 2],
    turn: f32,
    fast: f32,
    squeal: f32,
    servo: f32,
}

/// What was true last frame, so that changes can be heard.
#[derive(Default)]
struct Past {
    action: Option<Action>,
    t: u32,
    tagged: bool,
    radio: bool,
    tape: bool,
    doors: HashMap<String, bool>,
    boards: HashMap<String, u64>,
    /// Boards still turning, and for how long.
    turning: Vec<(String, f32)>,
    face: f32,
    moving: HashSet<u32>,
    belt_on: bool,
    lap: f32,
    belt_len: f32,
    porter: Option<PorterEar>,
    machines: HashMap<(&'static str, u32), &'static str>,
    every: Vec<f32>,
    /// Where each person was, and how far they have walked since their last step.
    steps: HashMap<String, (Vec3, f32)>,
}

pub struct Sounds {
    /// Set while the recordings menu plays one.
    pub playing_tape: bool,
    level: String,
    tick: u64,
    frame: u64,
    past: Past,
    hidden: HashMap<[i32; 3], (bool, u64)>,
    rays: u32,
    far: f32,
    heart: f32,
    face_tick: f32,
    seed: u32,
}

impl Default for Sounds {
    fn default() -> Self {
        Sounds {
            playing_tape: false,
            level: String::new(),
            tick: 0,
            frame: 0,
            past: Past::default(),
            hidden: HashMap::new(),
            rays: 0,
            far: 20.0,
            heart: 0.0,
            face_tick: 2.0,
            seed: 0x51F1_5EED,
        }
    }
}

impl Sounds {
    pub fn new() -> Sounds {
        Sounds::default()
    }

    /// Forget what was last heard: call after loading a save or leaving for the menu.
    pub fn reset(&mut self) {
        self.level.clear();
    }

    fn random(&mut self) -> f32 {
        self.seed ^= self.seed << 13;
        self.seed ^= self.seed >> 17;
        self.seed ^= self.seed << 5;
        (self.seed >> 8) as f32 / (1u32 << 24) as f32
    }

    /// 1 when something solid is between the ear and a place. Answers are cached and rays rationed.
    fn hidden(&mut self, sim: &Sim, eye: Vec3, at: Vec3) -> f32 {
        let d = at - eye;
        if d.length() < 2.0 || d.length() > 70.0 {
            return 0.0;
        }
        let cell = (at * 2.0).round().as_ivec3().to_array();
        let known = self.hidden.get(&cell).copied();
        let blocked = match known {
            Some((b, when)) if self.frame - when < FRESH => b,
            _ if self.rays < RAYS => {
                self.rays += 1;
                // Stop short, so that a thing does not hide its own sound.
                let b = !sim.phys.clear(eye, at - d.normalize() * 0.5);
                if self.hidden.len() > 512 {
                    self.hidden.clear();
                }
                self.hidden.insert(cell, (b, self.frame));
                b
            }
            _ => known.is_some_and(|k| k.0),
        };
        blocked as u8 as f32
    }

    fn shot(&mut self, audio: &mut Audio, sim: &Sim, eye: Vec3, name: &str, at: Vec3, gain: f32) {
        let occlusion = self.hidden(sim, eye, at);
        audio.play(name, Some(at), gain, occlusion);
    }

    #[allow(clippy::too_many_arguments)]
    fn looped(&mut self, audio: &mut Audio, sim: &Sim, eye: Vec3, key: Key, name: &str, at: Vec3, mix: [f32; 2]) {
        audio.hold(key, name, Some(at), mix[0], mix[1]);
        let occlusion = self.hidden(sim, eye, at);
        audio.occlude(key, occlusion);
    }

    /// Voice a machine from its table row: call each frame it exists with where it is, how fast and what it is doing.
    #[allow(clippy::too_many_arguments)]
    pub fn machine(
        &mut self,
        audio: &mut Audio,
        sim: &Sim,
        row: &Machine,
        id: u32,
        at: Vec3,
        speed: f32,
        state: &'static str,
    ) {
        let eye = sim.s.player.eye();
        let k = (speed.abs() / row.full).min(1.0);
        if state != "die" {
            let gain = row.idle + (1.0 - row.idle) * k;
            self.looped(audio, sim, eye, (row.key, id), row.run, at, [gain, 0.85 + 0.3 * k]);
        }
        if self.past.machines.insert((row.key, id), state) != Some(state)
            && let Some((_, sound)) = row.enter.iter().find(|e| e.0 == state)
        {
            self.shot(audio, sim, eye, sound, at, 1.0);
        }
    }

    fn ushers(&mut self, audio: &mut Audio, sim: &Sim) {
        for name in sim.s.machines.keys() {
            let Some(u) = name.strip_prefix("usher:").and_then(|id| sim.usher(id)) else { continue };
            self.machine(audio, sim, &USHER, hash(name), u.pos + Vec3::Y, u.speed, u.voice());
        }
    }

    /// Take the new place as it is, without a sound for anything already so.
    fn settle(&mut self, audio: &mut Audio, sim: &Sim) {
        audio.stop_all();
        self.hidden.clear();
        let mut past = Past {
            tagged: sim.s.player.tagged,
            action: Some(sim.s.player.action),
            t: sim.s.player.t,
            face: sim.s.host.face,
            every: vec![0.0; sim.level.sounds.len()],
            ..Past::default()
        };
        past.doors = sim.s.doors.iter().map(|(k, d)| (k.clone(), d.open)).collect();
        past.boards = sim.s.boards.iter().map(|(k, t)| (k.clone(), hash(t) as u64)).collect();
        if let Some(path) = sim.level.paths.get("carousel") {
            past.belt_len = Rail { pts: path.clone(), closed: true }.length();
            past.lap = (sim.count("belt") / past.belt_len).floor();
        }
        past.belt_on = sim.s.mechs.get("belt").is_some_and(|m| m.to > 0.01);
        for (every, def) in past.every.iter_mut().zip(&sim.level.sounds) {
            *every = def.every * self.random();
        }
        for room in &sim.level.rooms {
            audio.preload(&room.amb);
        }
        self.past = past;
        self.level = sim.s.level.clone();
        self.far = 15.0 + 15.0 * self.random();
    }

    /// Call once a frame with the events drained since the last one.
    #[allow(clippy::too_many_arguments)]
    pub fn frame(
        &mut self,
        audio: &mut Audio,
        sim: &Sim,
        events: &[Event],
        eye: Vec3,
        forward: Vec3,
        dt: f32,
        volumes: &Volumes,
    ) {
        if self.level != sim.s.level || sim.s.tick < self.tick {
            self.settle(audio, sim);
        }
        self.tick = sim.s.tick;
        self.frame += 1;
        self.rays = 0;
        let hush = sim.is("quiet") || sim.is("hush") && !sim.said("eli_mom");
        audio.set_volumes(*volumes);
        audio.set_listener(eye, forward);
        audio.set_muffle(if sim.airless() { 1.0 } else { 0.0 });
        audio.set_hush(hush);
        audio.set_duck(sim.s.talk.caption(&sim.content.lines).is_some());

        self.events(audio, sim, events, eye);
        self.room(audio, sim, eye, dt, hush);
        self.fixtures(audio, sim, eye, dt);
        self.mechanisms(audio, sim, eye);
        self.carousel(audio, sim, eye);
        self.boards(audio, sim, eye, dt, hush);
        self.porter(audio, sim, eye, dt);
        self.ushers(audio, sim);
        self.infirmary(audio, sim);
        self.body(audio, sim, dt);
        self.walkers(audio, sim, eye);
        self.tools(audio, sim);
        self.voices(audio, sim);
        audio.update(dt);
    }

    fn events(&mut self, audio: &mut Audio, sim: &Sim, events: &[Event], eye: Vec3) {
        let soft = events.iter().find_map(|e| match e {
            Event::Impact { at, what, .. } if what == "soft" => Some(*at),
            _ => None,
        });
        for e in events {
            match e {
                Event::Sound { name, at, gain } => match name.as_str() {
                    // Held from state instead; the board's clack waits for its tiles to finish turning.
                    "dynamo_crank_loop" | "flap_settle" => {}
                    "bolt_impact_metal" if soft == Some(*at) => {
                        self.shot(audio, sim, eye, "bolt_impact_soft", *at, *gain);
                    }
                    _ => self.shot(audio, sim, eye, name, *at, *gain),
                },
                Event::Cue(cue) => match cue.as_str() {
                    "flap_storm" => {
                        let boards = &sim.level.boards;
                        if let Some(b) = boards.iter().find(|b| b.portrait).or(boards.first()) {
                            self.shot(audio, sim, eye, "flap_storm", b.at, 1.0);
                        }
                    }
                    "hint" => ui(audio, "tab"),
                    "hint_offer" => ui(audio, "tick"),
                    "supplied" => ui(audio, "equip"),
                    "healed" => ui(audio, "cloth_move"),
                    "full" | "supply_empty" | "air_low" => ui(audio, "deny"),
                    c if c.starts_with("needs_") => ui(audio, "deny"),
                    _ => {}
                },
                Event::Line(id) => {
                    if sim.content.lines.get(id).is_some_and(|l| l.from == "pa") {
                        audio.play("pa_chime", None, 0.8, 0.0);
                    }
                }
                Event::Hurt(amount) => audio.play("hurt", None, (0.5 + amount / 40.0).min(1.0), 0.0),
                Event::Died(by) => {
                    if by == "no air" {
                        audio.play("choke", None, 1.0, 0.0);
                    }
                    audio.play("death", None, 1.0, 0.0);
                }
                Event::Ended => audio.play("wheel_seam", None, 1.0, 0.0),
                _ => {}
            }
        }
    }

    /// The room's air, its reverberation, and things happening somewhere else aboard.
    fn room(&mut self, audio: &mut Audio, sim: &Sim, eye: Vec3, dt: f32, hush: bool) {
        let room: Option<&Room> = sim.level.room_at(sim.s.player.pos + Vec3::Y);
        if let Some(r) = room {
            let size = ((r.max - r.min).element_product().max(1.0).cbrt() / 16.0).min(1.0);
            let soft = if r.floor == "carpet" { 0.45 } else { 1.0 };
            let mix = if sim.airless() { 0.0 } else { (0.12 + 0.35 * size) * soft };
            audio.set_room(size, mix);
            if !r.amb.is_empty() {
                let first = sim.level.rooms.iter().position(|o| o.amb == r.amb).unwrap_or(0) as u32;
                let gain = if r.amb.starts_with("amb_") { 1.0 } else { 0.35 };
                audio.hold(("amb", sim.level.chapter * 100 + first), &r.amb, None, gain, 1.0);
            }
        }
        if !hush && sim.s.talk.busy() {
            return;
        }
        self.far -= dt;
        if self.far > 0.0 {
            return;
        }
        // In the quiet only the hull is left, barely.
        let wet = room.is_some_and(|r| r.floor == "wet");
        let names = ["hull_groan", "far_clank", "far_door", "far_pipe", "drip"];
        let n = if hush { 1 } else { names.len() - !wet as usize };
        let name = names[(self.random() * n as f32) as usize % n];
        let angle = self.random() * std::f32::consts::TAU;
        let reach = if name == "drip" { 6.0 } else { 18.0 } + 14.0 * self.random();
        let at = eye + Vec3::new(angle.cos() * reach, 5.0 * self.random() - 1.0, angle.sin() * reach);
        audio.play(name, Some(at), if hush { 0.15 } else { 0.8 }, 0.0);
        self.far = if hush { 8.0 + 8.0 * self.random() } else { 18.0 + 35.0 * self.random() };
    }

    /// What the level file places, what burns, and the crank lamp.
    fn fixtures(&mut self, audio: &mut Audio, sim: &Sim, eye: Vec3, dt: f32) {
        for (i, def) in sim.level.sounds.iter().enumerate() {
            if def.sound == "carousel_loop" {
                continue;
            }
            let on = if def.when.is_empty() { 1.0 } else { sim.mech(&def.when).clamp(0.0, 1.0) };
            if on <= 0.05 {
                continue;
            }
            if def.every <= 0.0 {
                self.looped(audio, sim, eye, ("level", i as u32), &def.sound, def.at, [def.gain * on, 1.0]);
            } else if let Some(left) = self.past.every.get(i).map(|t| t - dt) {
                let next = if left <= 0.0 { def.every * (0.7 + 0.6 * self.random()) } else { left };
                self.past.every[i] = next;
                if left <= 0.0 {
                    self.shot(audio, sim, eye, &def.sound, def.at, def.gain);
                }
            }
        }
        for f in &sim.s.flares {
            let gain = (f.left / 2.5).clamp(0.0, 1.0);
            self.looped(audio, sim, eye, ("flare", f.id), "flare_burn_loop", f.pos, [gain, 1.0]);
        }
        // A few seconds of cranking; the charge lasts longer than the noise.
        if sim.count("dynamo") > 13.0
            && let Some(at) = sim.point_pos("dynamo")
        {
            self.looped(audio, sim, eye, ("dynamo", 0), "dynamo_crank_loop", at, [1.0, 1.0]);
        }
    }

    /// Doors shutting, and trolleys and lifts under way.
    fn mechanisms(&mut self, audio: &mut Audio, sim: &Sim, eye: Vec3) {
        for d in &sim.level.doors {
            let open = sim.s.doors.get(&d.id).is_some_and(|s| s.open);
            let was = match self.past.doors.get_mut(&d.id) {
                Some(w) => std::mem::replace(w, open),
                None => {
                    self.past.doors.insert(d.id.clone(), open);
                    open
                }
            };
            // Doors that open by themselves are already announced by the simulation.
            if was && !open && !d.auto {
                let name = match d.kind {
                    DoorKind::Pressure => "door_pressure_close",
                    DoorKind::Hinge => "door_hinge_close",
                    _ => "door_slide_close",
                };
                self.shot(audio, sim, eye, name, d.at + Vec3::Y, 1.0);
            }
        }
        for (name, m) in &sim.s.mechs {
            let Some(&(_, run, begin, end)) = MOVING.iter().find(|r| name.starts_with(r.0)) else { continue };
            let id = hash(name);
            let moving = !m.pinned && (m.to - m.at).abs() > 1e-3;
            let was = self.past.moving.contains(&id);
            if !moving && !was {
                continue;
            }
            let prop = sim.level.props.iter().find(|p| p.moves.iter().any(|v| v.by.trim_start_matches('!') == name));
            let at = prop.map_or(sim.s.player.pos, |p| sim.prop_matrix(p).transform_point3(Vec3::ZERO));
            if moving {
                self.looped(audio, sim, eye, ("move", id), run, at, [1.0, 1.0]);
            }
            if moving != was {
                let edge = if moving { begin } else { end };
                if !edge.is_empty() {
                    self.shot(audio, sim, eye, edge, at, 1.0);
                }
                if moving {
                    self.past.moving.insert(id);
                } else {
                    self.past.moving.remove(&id);
                }
            }
        }
    }

    /// The belt, and the one wheel that catches on the seam every time the yellow case comes past it.
    fn carousel(&mut self, audio: &mut Audio, sim: &Sim, eye: Vec3) {
        let Some(&seam) = sim.level.paths.get("carousel").and_then(|p| p.first()) else { return };
        let def = sim.level.sounds.iter().find(|d| d.sound == "carousel_loop");
        let (at, level) = def.map_or((seam, 1.0), |d| (d.at, d.gain));
        let belt = sim.mech("belt").clamp(0.0, 1.0);
        if belt > 0.02 {
            let mix = [level * belt, 0.65 + 0.35 * belt];
            self.looped(audio, sim, eye, ("belt", 0), "carousel_loop", at, mix);
        }
        let on = sim.s.mechs.get("belt").is_some_and(|m| m.to > 0.01);
        if on != self.past.belt_on {
            self.past.belt_on = on;
            self.shot(audio, sim, eye, if on { "carousel_start" } else { "carousel_stop" }, at, level);
        }
        if self.past.belt_len > 0.0 {
            let lap = (sim.count("belt") / self.past.belt_len).floor();
            if lap > self.past.lap {
                self.shot(audio, sim, eye, "carousel_seam", seam, level);
            }
            self.past.lap = lap;
        }
    }

    fn boards(&mut self, audio: &mut Audio, sim: &Sim, eye: Vec3, dt: f32, hush: bool) {
        for (id, text) in &sim.s.boards {
            let now = hash(text) as u64;
            if self.past.boards.get(id) == Some(&now) {
                continue;
            }
            self.past.boards.insert(id.clone(), now);
            let secs = (text.chars().count() as f32 * 0.06).clamp(0.5, 2.2);
            self.past.turning.retain(|t| t.0 != *id);
            self.past.turning.push((id.clone(), secs));
        }
        let board = |id: &str| -> Option<&BoardDef> { sim.level.boards.iter().find(|b| b.id == id) };
        let mut turning = std::mem::take(&mut self.past.turning);
        turning.retain_mut(|(id, left)| {
            let Some(b) = board(id) else { return false };
            *left -= dt;
            if *left > 0.0 {
                self.looped(audio, sim, eye, ("flap", hash(id)), "flap_run_loop", b.at, [0.8, 1.0]);
            } else {
                self.shot(audio, sim, eye, "flap_settle", b.at, 1.0);
            }
            *left > 0.0
        });
        self.past.turning = turning;

        // The face is made of tiles too: they chatter as it forms and now and then as it watches.
        let face = sim.s.host.face;
        let changing = (face - self.past.face).abs() > 1e-4;
        self.past.face = face;
        let Some(b) = sim.level.boards.iter().find(|b| b.portrait) else { return };
        if changing {
            self.looped(audio, sim, eye, ("face", 0), "flap_run_loop", b.at, [1.0, 0.85]);
        }
        self.face_tick -= dt;
        if self.face_tick <= 0.0 {
            if face > 0.3 && !hush {
                self.shot(audio, sim, eye, "flap_tick", b.at, 0.7);
            }
            self.face_tick = 0.6 + 3.5 * self.random();
        }
    }

    /// Orderlies, wherever they ride, and the Matron.
    fn infirmary(&mut self, audio: &mut Audio, sim: &Sim) {
        for name in sim.s.machines.keys() {
            if let Some(id) = name.strip_prefix("orderly:")
                && let Some((at, speed, state)) = sim.orderly_voice(id)
                && state != "asleep"
            {
                self.machine(audio, sim, &ORDERLY, hash(id), at, speed, state);
            }
        }
        // The feed can be found by ear for as long as it runs.
        if sim.s.level == "ch3" && !sim.is("c3_matron_down") {
            for (i, feed) in ["feed_a", "feed_b"].into_iter().enumerate() {
                if let Some(at) = sim.point_pos(feed).filter(|_| !sim.is_cut(feed)) {
                    let eye = sim.s.player.eye();
                    self.looped(audio, sim, eye, ("feed", i as u32), "matron_feed_loop", at, [0.7, 1.0]);
                }
            }
        }
        if let Some((at, state)) = sim.matron_voice() {
            self.machine(audio, sim, &MATRON, 0, at, 0.0, state);
        }
    }

    /// The Porter, so that it can be placed by ear from behind.
    fn porter(&mut self, audio: &mut Audio, sim: &Sim, eye: Vec3, dt: f32) {
        let tagged = sim.s.player.tagged;
        let was_tagged = std::mem::replace(&mut self.past.tagged, tagged);
        let (Some(p), Some((rail, dir))) = (&sim.s.porter, sim.porter_place()) else {
            self.past.porter = None;
            return;
        };
        let at = rail - Vec3::Y * 0.8;
        if tagged && !was_tagged {
            self.shot(audio, sim, eye, "porter_tag", p.hands[1], 1.0);
        }
        let mut ear = self.past.porter.take().unwrap_or(PorterEar { dir, hands: p.hands, ..PorterEar::default() });
        let speed = p.v.abs();
        if matches!(p.mode, Mode::Trapped | Mode::Strain) {
            let pitch = 1.0 + 0.07 * (sim.s.tick as f32 * 0.11).sin();
            self.looped(audio, sim, eye, ("porter_strain", 0), "porter_strain_loop", at, [1.0, pitch]);
        } else if p.mode != Mode::Down {
            let k = (speed / 4.5).min(1.0);
            let mix = [0.2 + 0.8 * k, 0.72 + 0.11 * speed];
            self.looped(audio, sim, eye, ("porter_rail", 0), "porter_rail_loop", at, mix);
        }
        if dt > 0.0 && !matches!(p.mode, Mode::Down | Mode::Trapped | Mode::Strain) {
            ear.turn = ear.turn * (-2.0 * dt).exp() + ear.dir.angle_between(dir);
            ear.fast = if speed > 2.5 { 1.0 } else { ear.fast - dt };
            ear.squeal -= dt;
            ear.servo -= dt;
            let curve = ear.turn > 0.35 && speed > 1.5;
            let stop = ear.fast > 0.0 && speed < 0.4;
            if (curve || stop) && ear.squeal <= 0.0 {
                self.shot(audio, sim, eye, "porter_rail_squeal", at, if stop { 1.0 } else { 0.7 });
                (ear.squeal, ear.turn, ear.fast) = (2.5, 0.0, 0.0);
            }
            let quick = (0..2).find(|&i| (p.hands[i] - ear.hands[i]).length() / dt > 4.0);
            if let Some(i) = quick.filter(|_| ear.servo <= 0.0) {
                self.shot(audio, sim, eye, "porter_servo", p.hands[i], 0.9);
                ear.servo = 0.45;
            }
        }
        (ear.dir, ear.hands) = (dir, p.hands);
        self.past.porter = Some(ear);
    }

    /// The steps of other people.
    fn walkers(&mut self, audio: &mut Audio, sim: &Sim, eye: Vec3) {
        for (id, a) in &sim.s.actors {
            let (last, gone) = self.past.steps.entry(id.clone()).or_insert((a.pos, 0.0));
            let went = (a.pos - *last).length();
            *last = a.pos;
            // Put somewhere else rather than walked there.
            if went > 0.5 || !a.shown {
                *gone = 0.0;
                continue;
            }
            *gone += went;
            if *gone > 0.72 {
                *gone -= 0.72;
                let name = format!("step_{}", sim.phys.ground(a.pos));
                self.shot(audio, sim, eye, &name, a.pos, 0.4);
            }
        }
    }

    /// Breath and heart.
    fn body(&mut self, audio: &mut Audio, sim: &Sim, dt: f32) {
        let p = &sim.s.player;
        if sim.s.dead.is_some() {
            return;
        }
        let airless = sim.airless();
        if airless {
            audio.hold(("vacuum", 0), "vacuum_muffle_loop", None, 0.7, 1.0);
        }
        if airless && p.air < 35.0 || p.hp < 30.0 {
            let gain = if airless { 0.6 + 0.4 * (1.0 - p.air / 35.0).clamp(0.0, 1.0) } else { 0.5 };
            audio.hold(("breath_low", 0), "breath_low_air_loop", None, gain, 1.0);
        } else if airless || p.hp < 65.0 {
            let gain = if airless { 0.7 } else { 0.2 + 0.4 * (65.0 - p.hp) / 35.0 };
            audio.hold(("breath", 0), "breath_calm_loop", None, gain, 1.0);
        }
        let weak = ((45.0 - p.hp) / 45.0).max(if airless { (25.0 - p.air) / 25.0 } else { 0.0 });
        self.heart -= dt;
        if weak > 0.0 && self.heart <= 0.0 {
            audio.play("heartbeat", None, 0.4 + 0.6 * weak.min(1.0), 0.0);
            self.heart = 1.05 - 0.5 * weak.min(1.0);
        }
    }

    /// The cutter's noise and the handling sounds the simulation does not announce.
    fn tools(&mut self, audio: &mut Audio, sim: &Sim) {
        let p = &sim.s.player;
        let was = self.past.action.replace(p.action);
        let before = std::mem::replace(&mut self.past.t, p.t);
        let began = was != Some(p.action);
        let passed = |mark: u32| !began && before < mark && p.t >= mark;
        match p.action {
            Action::Cut => {
                if began {
                    audio.play("cutter_start", None, 1.0, 0.0);
                }
                audio.hold(("cutter", 0), "cutter_loop", None, 0.7, 1.0);
                if let Some(&at) = sim.arcs.first() {
                    audio.hold(("cutting", 0), "cutter_cut_loop", Some(at), 1.0, 1.0);
                }
            }
            Action::Reload if p.weapon == Some(Weapon::Driver) => {
                if passed(74) {
                    audio.play("bolt_mag_in", None, 1.0, 0.0);
                }
                if passed(96) {
                    audio.play("bolt_rack", None, 1.0, 0.0);
                }
            }
            Action::Reload if passed(56) => audio.play("flare_load", None, 1.0, 0.0),
            Action::Raise(Some(_)) if began => audio.play("equip", None, 0.7, 0.0),
            Action::Tear | Action::Give if began => audio.play("cloth_move", None, 1.0, 0.0),
            _ => {}
        }
        if began && was == Some(Action::Cut) && !p.overheated {
            audio.play("cutter_stop", None, 0.8, 0.0);
        }
    }

    /// The radio and the tape deck around the lines that come through them.
    fn voices(&mut self, audio: &mut Audio, sim: &Sim) {
        let from = sim.s.talk.caption(&sim.content.lines).map_or("", |l| l.from.as_str());
        let radio = from == "radio";
        if radio != self.past.radio {
            audio.play(if radio { "radio_open" } else { "radio_close" }, None, 1.0, 0.0);
            self.past.radio = radio;
        }
        if radio {
            audio.hold(("radio", 0), "radio_bed_loop", None, 0.6, 1.0);
        }
        let tape = self.playing_tape || matches!(from, "tape" | "spool");
        if tape != self.past.tape {
            audio.play(if tape { "tape_start" } else { "tape_stop" }, None, 1.0, 0.0);
            self.past.tape = tape;
        }
        if tape {
            audio.hold(("tape", 0), "tape_bed_loop", None, 0.8, 1.0);
        }
    }
}
