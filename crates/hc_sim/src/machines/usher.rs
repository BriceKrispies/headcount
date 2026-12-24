//! The seating machine that follows light.
//!
//! It turns its hood to the brightest thing near, goes to it, and when there is nothing goes back to its seat number.
//! It hears nothing and climbs nothing. A bolt through its wheel holds it; cutting its charging tether ends it.
//!
//! A level gives each one `<id>`: an undrawn prop `<id>` (solid `when` `<id>_solid`), points `<id>_wheel` (pin) and
//! `<id>_tether` (cut) riding on it, and a zone `<id>_range` it never leaves. Optional: zones `<id>_lit*` where a
//! standing person counts as a light, and a prop `<id>_lamp` that is a light while mechanism `<id>_lamp_on` is up.
//! While mechanism `<id>_onto` is up it stands on a light's own place instead of stopping short of it.

use crate::DT;
use crate::level::yaw_quat;
use crate::sim::Sim;
use glam::{Mat4, Vec3};
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum Mode {
    #[default]
    Seated,
    /// The hood has found something.
    Notice,
    Follow,
    /// Arms wide: the warning.
    Windup,
    Grab,
    Search,
    Return,
    Jammed,
    Down,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Usher {
    pub mode: Mode,
    /// Ticks in this mode.
    pub t: u32,
    pub pos: Vec3,
    /// Degrees, 0 faces +Z: the body, and the hood in the world.
    pub yaw: f32,
    pub hood: f32,
    /// Lens pitch in radians, downward positive.
    pub pitch: f32,
    /// Its seat number: place and yaw.
    pub home: [f32; 4],
    /// The last light it had.
    pub seen: Vec3,
    /// Whether that light is a person.
    pub person: bool,
    /// Ticks since it last had a light.
    pub lost: u32,
    pub way: Vec<Vec3>,
    /// Metres rolled, and metres a second.
    pub roll: f32,
    pub speed: f32,
    /// Ticks for which it takes no notice of people.
    pub cooldown: u32,
}

impl Usher {
    /// The name of its state for the soundscape.
    pub fn voice(&self) -> &'static str {
        match self.mode {
            Mode::Notice => "alert",
            Mode::Search => "search",
            Mode::Windup | Mode::Grab => "grab",
            Mode::Jammed => "jam",
            Mode::Down => "die",
            Mode::Seated | Mode::Follow | Mode::Return => "",
        }
    }
    pub fn threatens(&self) -> bool {
        self.person && matches!(self.mode, Mode::Notice | Mode::Follow | Mode::Windup | Mode::Grab)
    }
}

/// Ticks its arms are up before they close: long enough to step back from.
const WINDUP: u32 = 42;
const EYE: f32 = 1.72;
const FOLLOW: f32 = 2.1;
/// After a person it hurries: faster than a walk, slower than a run.
const CHASE: f32 = 3.4;
const HOME: f32 = 1.2;

fn angle(from: f32, to: f32) -> f32 {
    (to - from + 540.0).rem_euclid(360.0) - 180.0
}

fn heading(d: Vec3) -> f32 {
    d.x.atan2(d.z).to_degrees()
}

impl Sim {
    pub fn usher(&self, id: &str) -> Option<Usher> {
        self.machine(&format!("usher:{id}"))
    }

    pub fn start_usher(&mut self, id: &str, mark: &str) {
        let name = format!("usher:{id}");
        if self.s.machines.contains_key(&name) {
            return;
        }
        let (pos, yaw) = self.level.mark(mark);
        let u = Usher {
            mode: Mode::Seated,
            t: 0,
            pos,
            yaw,
            hood: yaw,
            pitch: 0.0,
            home: [pos.x, pos.y, pos.z, yaw],
            seen: pos,
            person: false,
            lost: 0,
            way: vec![],
            roll: 0.0,
            speed: 0.0,
            cooldown: 0,
        };
        self.set_machine(&name, &u);
    }

    /// The brightest thing it can see, and whether that is a person.
    fn usher_light(&self, u: &Usher, id: &str) -> Option<(Vec3, bool)> {
        let eye = u.pos + Vec3::Y * EYE;
        // Its own collider must not be in the way of its eye.
        let see = |at: Vec3| self.phys.clear(eye + (at - eye).normalize_or(Vec3::Y) * 0.45, at);
        let near = |at: Vec3, r: f32| (at - eye).length() < r && see(at);
        let mut best: Option<(f32, Vec3, bool)> = None;
        let mut offer = |score: f32, at: Vec3, person: bool| {
            if best.is_none_or(|b| score > b.0) {
                best = Some((score, at, person));
            }
        };
        for f in &self.s.flares {
            if near(f.pos + Vec3::Y * 0.25, 16.0) {
                offer(10.0 - (f.pos - u.pos).length() * 0.05, f.pos, false);
            }
        }
        let lamp = format!("{id}_lamp");
        if self.mech(&format!("{id}_lamp_on")) > 0.5
            && let Some(p) = self.level.prop(&lamp)
        {
            let at = self.prop_matrix(p).transform_point3(Vec3::Y * 1.1);
            if near(at, 18.0) {
                offer(8.0, at, false);
            }
        }
        // A cutting arc is brighter than any person.
        for a in &self.arcs {
            if near(*a, 8.0) {
                offer(6.0, *a, false);
            }
        }
        let me = self.s.player.pos;
        let chest = me + Vec3::Y * (0.6 + 0.5 * self.s.player.stand);
        if u.cooldown == 0 && self.s.dead.is_none() {
            let prefix = format!("{id}_lit");
            let lit =
                self.level.zones.keys().any(|z| z.starts_with(&prefix) && self.level.in_zone(z, me + Vec3::Y * 0.2));
            // At arm's length its own hood lamp is enough.
            let close = (chest - eye).length() < 2.8
                && angle(u.hood, heading(me - u.pos)).abs() < 40.0
                && (me.y - u.pos.y).abs() < 1.0;
            if (lit && near(chest, 19.0)) || (close && see(chest)) {
                offer(4.0, me, true);
            }
        }
        best.map(|b| (b.1, b.2))
    }

    pub fn step_usher(&mut self, id: &str) {
        let name = format!("usher:{id}");
        let Some(mut u) = self.usher(id) else { return };
        let zone = self.level.zones[&format!("{id}_range")];
        let (lo, hi) = (zone[0].min(zone[1]), zone[0].max(zone[1]));
        let clamp = |p: Vec3, y: f32| Vec3::new(p.x.clamp(lo.x, hi.x), y, p.z.clamp(lo.z, hi.z));
        let go = |u: &mut Usher, m: Mode| {
            u.mode = m;
            u.t = 0;
            u.way.clear();
        };
        u.t += 1;
        u.cooldown = u.cooldown.saturating_sub(1);

        let down = format!("{id}_down");
        if self.is_cut(&format!("{id}_tether")) && self.set(&down) {
            self.sound("cutter_stop", u.pos + Vec3::Y);
            self.progress();
        }
        let jammed = self.pinned(&format!("{id}_wheel"));
        let flag = format!("{id}_jammed");
        if jammed {
            if self.set(&flag) {
                self.progress();
            }
        } else {
            self.unset(&flag);
        }
        if self.is(&down) {
            if u.mode != Mode::Down {
                go(&mut u, Mode::Down);
            }
        } else if jammed {
            if u.mode != Mode::Jammed {
                go(&mut u, Mode::Jammed);
            }
        } else if u.mode == Mode::Jammed {
            u.seen = u.pos;
            go(&mut u, Mode::Search);
        }

        let light = if u.mode == Mode::Down { None } else { self.usher_light(&u, id) };
        match light {
            Some((at, person)) => {
                (u.seen, u.person, u.lost) = (at, person, 0);
            }
            None => u.lost += 1,
        }

        let flat = |v: Vec3| Vec3::new(v.x, 0.0, v.z);
        // Where it wants to be, and how near that is near enough.
        let mut goal: Option<(Vec3, f32, f32)> = None;
        let mut face: Option<f32> = None;
        match u.mode {
            Mode::Seated => {
                face = Some(u.home[3]);
                if light.is_some() {
                    go(&mut u, Mode::Notice);
                }
            }
            Mode::Notice => {
                if u.t > 40 {
                    go(&mut u, Mode::Follow);
                }
            }
            Mode::Follow => {
                let stop = if u.person {
                    0.95
                } else if self.mech(&format!("{id}_onto")) > 0.5 {
                    0.15
                } else {
                    1.2
                };
                goal = Some((clamp(u.seen, u.pos.y), stop, if u.person { CHASE } else { FOLLOW }));
                face = Some(heading(u.seen - u.pos));
                if u.lost > 30 {
                    go(&mut u, Mode::Search);
                } else if u.person && flat(u.seen - u.pos).length() < 1.35 {
                    go(&mut u, Mode::Windup);
                }
            }
            Mode::Windup => {
                face = Some(heading(u.seen - u.pos));
                if u.t == WINDUP {
                    let me = self.s.player.pos;
                    if flat(me - u.pos).length() < 1.7 && (me.y - u.pos.y).abs() < 0.8 {
                        go(&mut u, Mode::Grab);
                        self.hurt(30.0, "an Usher");
                        self.emit(crate::Event::Quake(0.3));
                        self.s.tally("seated", 1.0);
                    } else {
                        go(&mut u, Mode::Follow);
                    }
                }
            }
            Mode::Grab => {
                // Having shown you to your seat, it goes back to its own.
                if u.t > 50 {
                    u.cooldown = 420;
                    u.person = false;
                    go(&mut u, Mode::Return);
                }
            }
            Mode::Search => {
                let at = clamp(u.seen, u.pos.y);
                if flat(at - u.pos).length() > 1.0 && u.t < 360 {
                    goal = Some((at, 0.9, HOME));
                }
                face = Some(heading(u.seen - u.pos) + (u.t as f32 * 0.045).sin() * 110.0);
                if light.is_some() {
                    go(&mut u, Mode::Follow);
                } else if u.t > 300 {
                    u.person = false;
                    go(&mut u, Mode::Return);
                }
            }
            Mode::Return => {
                let home = Vec3::new(u.home[0], u.home[1], u.home[2]);
                goal = Some((home, 0.15, HOME));
                if light.is_some() {
                    go(&mut u, Mode::Notice);
                } else if flat(home - u.pos).length() <= 0.15 {
                    go(&mut u, Mode::Seated);
                }
            }
            Mode::Jammed => face = light.map(|(at, _)| heading(at - u.pos)),
            Mode::Down => {}
        }

        let mut speed = 0.0;
        if let Some((to, stop, pace)) = goal
            && flat(to - u.pos).length() > stop
        {
            if u.way.is_empty() || u.t % 24 == 1 {
                u.way = self.way(u.pos, to);
                if u.way.is_empty() {
                    u.way = vec![to];
                } else if u.way.len() > 1 {
                    // The first is the ground under it.
                    u.way.remove(0);
                }
            }
            while u.way.len() > 1 && flat(u.way[0] - u.pos).length() < 0.45 {
                u.way.remove(0);
            }
            let next = u.way.first().copied().unwrap_or(to);
            let d = flat(next - u.pos);
            let want = heading(d);
            u.yaw += angle(u.yaw, want).clamp(-150.0 * DT, 150.0 * DT);
            if angle(u.yaw, want).abs() < 70.0 {
                let step = (pace * DT).min(d.length());
                u.pos = clamp(u.pos + d.normalize_or_zero() * step, u.pos.y);
                u.roll += step;
                speed = step / DT;
            }
        } else if u.mode == Mode::Seated {
            u.yaw += angle(u.yaw, u.home[3]).clamp(-90.0 * DT, 90.0 * DT);
        } else if matches!(u.mode, Mode::Notice | Mode::Follow | Mode::Windup | Mode::Search)
            && let Some(f) = face
        {
            u.yaw += angle(u.yaw, f).clamp(-70.0 * DT, 70.0 * DT);
        }
        u.speed = speed;
        if u.mode != Mode::Down {
            let want = face.unwrap_or(u.yaw);
            u.hood += angle(u.hood, want).clamp(-200.0 * DT, 200.0 * DT);
            // The hood turns only so far past the shoulders.
            u.hood = u.yaw + angle(u.yaw, u.hood).clamp(-150.0, 150.0);
            let d = u.seen - (u.pos + Vec3::Y * EYE);
            let down = if light.is_some() { (-d.y).atan2(flat(d).length()).clamp(-0.4, 0.43) } else { 0.0 };
            u.pitch += (down - u.pitch) * 0.1;
        } else {
            u.pitch += (0.43 - u.pitch) * 0.02;
            self.point(&format!("{id}_tether"), false);
        }
        self.set_mech(&format!("{id}_solid"), matches!(u.mode, Mode::Jammed | Mode::Down) as u8 as f32);
        self.carried.insert(id.to_string(), Mat4::from_rotation_translation(yaw_quat(u.yaw), u.pos));
        self.set_machine(&name, &u);
    }
}
