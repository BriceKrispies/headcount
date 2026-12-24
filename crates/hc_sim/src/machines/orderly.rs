//! The Orderly: a crawler on a closed run of ceiling pipe.
//!
//! It is blind. It goes to the last sharp sound it could hear, stops there to listen, and takes up its round again.
//! One that sleeps folded at a berth hears nothing until something in its room has woken it.
//! A noise right under it while it listens brings the tape down; a bolt through its joint holds it where it is.

use crate::DT;
use crate::level::PointKind;
use crate::porter::Rail;
use crate::sim::{Sim, Target};
use glam::Vec3;
use serde::{Deserialize, Serialize};

/// Softer than this, in metres of reach, is not a sharp sound: a crouched step is the only thing the player makes below it.
const SHARP: f32 = 2.0;
/// How near under it a sound must be for it to strike, and how near the body must still be when the tape lands.
const UNDER: f32 = 1.3;
const CATCH: f32 = 1.6;
/// Along the pipe to a sound: a little faster than a person walks.
const HASTE: f32 = 3.4;
/// Ticks from the first drop of the tape to its landing.
const DROP: u32 = 27;
/// One with a berth makes for it after this many ticks with nothing heard, and folds up there.
const SETTLE: u32 = 660;
const HOMEWARD: f32 = 2.0;
/// Once folded up again, how near along the floor a sharp sound must be to wake it.
const WAKE: f32 = 4.0;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum Mode {
    #[default]
    Round,
    /// Ears coming round.
    Turn,
    Go,
    Listen,
    /// Coming down with the tape.
    Strike,
    Hold,
    Recover,
    Jammed,
    /// Folded up at its berth, hearing nothing until it is woken.
    Asleep,
    /// Crawling back to its berth.
    Home,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Orderly {
    pub path: String,
    pub mode: Mode,
    /// Ticks in this mode.
    pub t: u32,
    /// Metres along the pipe, and where along it the sound was.
    pub s: f32,
    pub to: f32,
    pub v: f32,
    pub heard: Vec3,
    pub struggle: f32,
    pub cooldown: u32,
    /// Its pipe, when the level has none by that name.
    #[serde(default)]
    pub pts: Vec<Vec3>,
    /// Metres along the pipe to where it sleeps; one without a berth keeps its round.
    #[serde(default)]
    pub berth: Option<f32>,
    /// Ticks since it last heard anything.
    #[serde(default)]
    pub quiet: u32,
    /// It has been up once, and a sound near it is enough to wake it.
    #[serde(default)]
    pub light: bool,
}

fn flat(v: Vec3) -> f32 {
    Vec3::new(v.x, 0.0, v.z).length()
}

impl Sim {
    pub fn start_orderly(&mut self, id: &str, path: &str) {
        self.start_orderly_or(id, path, &[]);
    }

    /// As `start_orderly`, running on `pts` while the level has not drawn that pipe.
    pub fn start_orderly_or(&mut self, id: &str, path: &str, pts: &[Vec3]) {
        let o = Orderly {
            pts: if self.level.paths.contains_key(path) { vec![] } else { pts.to_vec() },
            berth: None,
            quiet: 0,
            light: false,
            path: path.into(),
            mode: Mode::Round,
            t: 0,
            s: 0.0,
            to: 0.0,
            v: 0.0,
            heard: Vec3::ZERO,
            struggle: 0.0,
            cooldown: 0,
        };
        self.set_machine(&format!("orderly:{id}"), &o);
    }

    /// As `start_orderly`, asleep on the pipe at the point nearest `berth`.
    pub fn start_orderly_asleep(&mut self, id: &str, path: &str, berth: Vec3) {
        self.start_orderly(id, path);
        let name = format!("orderly:{id}");
        if let Some(mut o) = self.machine::<Orderly>(&name) {
            let at = self.orderly_rail(&o).nearest(berth);
            (o.mode, o.s, o.berth) = (Mode::Asleep, at, Some(at));
            self.set_machine(&name, &o);
        }
    }

    /// Ends the sleep; true only for one that was asleep.
    pub fn wake_orderly(&mut self, id: &str) -> bool {
        let name = format!("orderly:{id}");
        let Some(mut o) = self.machine::<Orderly>(&name).filter(|o| o.mode == Mode::Asleep) else { return false };
        (o.mode, o.t, o.quiet) = (Mode::Round, 0, 0);
        self.set_machine(&name, &o);
        true
    }

    fn orderly_rail(&self, o: &Orderly) -> Rail {
        let pts =
            if o.pts.is_empty() { self.level.paths.get(&o.path).cloned().unwrap_or_default() } else { o.pts.clone() };
        Rail { pts, closed: true }
    }

    /// Its contact with the pipe, the way it faces, and its state.
    pub fn orderly(&self, id: &str) -> Option<(Vec3, Vec3, Orderly)> {
        let o: Orderly = self.machine(&format!("orderly:{id}"))?;
        let rail = self.orderly_rail(&o);
        if rail.pts.len() < 2 {
            return None;
        }
        let (at, dir) = rail.at(o.s);
        Some((at, dir, o))
    }

    /// Where it is, how fast, and the word its sounds are chosen by.
    pub fn orderly_voice(&self, id: &str) -> Option<(Vec3, f32, &'static str)> {
        let (at, _, o) = self.orderly(id)?;
        let word = match o.mode {
            Mode::Round | Mode::Home => "round",
            Mode::Turn => "turn",
            Mode::Go => "go",
            Mode::Listen => "listen",
            Mode::Strike => "tape",
            Mode::Hold => "drop",
            Mode::Recover => "recover",
            Mode::Jammed => "jammed",
            Mode::Asleep => "asleep",
        };
        Some((at, o.v, word))
    }

    pub fn step_orderly(&mut self, id: &str) {
        let name = format!("orderly:{id}");
        let joint = format!("{id}_joint");
        let Some(mut o) = self.machine::<Orderly>(&name) else { return };
        let rail = self.orderly_rail(&o);
        if rail.pts.len() < 2 {
            return;
        }
        let len = rail.length();
        let (at, _) = rail.at(o.s);
        let go = |o: &mut Orderly, m: Mode| {
            o.mode = m;
            o.t = 0;
        };
        o.t += 1;
        o.quiet = o.quiet.saturating_add(1);
        o.cooldown = o.cooldown.saturating_sub(1);
        o.v = 0.0;
        let pinned = self.pinned(&joint);
        if pinned && o.mode != Mode::Jammed {
            if o.mode == Mode::Hold {
                self.s.player.held = false;
            }
            go(&mut o, Mode::Jammed);
            self.set(&format!("{id}_jammed"));
            self.sound("usher_jam", at);
        } else if !pinned && o.mode == Mode::Jammed {
            go(&mut o, Mode::Listen);
            self.unset(&format!("{id}_jammed"));
        }
        // The last thing it could hear this tick.
        let body = at - Vec3::Y * 0.6;
        let room = self.level.room_at(body).map(|r| r.id.clone());
        let heard = self.noises.iter().rev().find(|(from, reach)| {
            let same = self.level.room_at(*from + Vec3::Y * 0.05).map(|r| &r.id) == room.as_ref();
            *reach >= SHARP && flat(*from - at) <= *reach && (same || self.phys.clear(body, *from + Vec3::Y * 0.2))
        });
        if let Some(&(from, _)) = heard {
            o.quiet = 0;
            match o.mode {
                Mode::Listen | Mode::Go if flat(from - at) < UNDER && o.cooldown == 0 => {
                    (o.heard, o.to) = (from, rail.nearest(from));
                    go(&mut o, Mode::Strike);
                }
                Mode::Asleep if o.light && flat(from - at) < WAKE => {
                    (o.heard, o.to) = (from, rail.nearest(from));
                    go(&mut o, Mode::Turn);
                }
                Mode::Round | Mode::Listen | Mode::Home => {
                    (o.heard, o.to) = (from, rail.nearest(from));
                    go(&mut o, Mode::Turn);
                }
                Mode::Turn | Mode::Go | Mode::Strike => (o.heard, o.to) = (from, rail.nearest(from)),
                _ => {}
            }
        }
        match o.mode {
            Mode::Round => {
                o.v = 0.7;
                if o.berth.is_some() && o.quiet > SETTLE {
                    go(&mut o, Mode::Home);
                }
            }
            Mode::Home => {
                let home = o.berth.unwrap_or(o.s);
                let d = (home - o.s + len * 1.5).rem_euclid(len) - len * 0.5;
                if d.abs() <= HOMEWARD * DT {
                    (o.s, o.v, o.light) = (home, 0.0, true);
                    go(&mut o, Mode::Asleep);
                } else {
                    o.v = HOMEWARD * d.signum();
                }
            }
            Mode::Turn => {
                if o.t > 36 {
                    go(&mut o, Mode::Go);
                }
            }
            Mode::Go => {
                let d = (o.to - o.s + len * 1.5).rem_euclid(len) - len * 0.5;
                if d.abs() <= HASTE * DT {
                    o.s = o.to;
                    go(&mut o, Mode::Listen);
                } else {
                    o.v = HASTE * d.signum();
                }
            }
            Mode::Listen => {
                if o.t > 330 {
                    go(&mut o, Mode::Round);
                }
            }
            Mode::Strike => {
                // It keeps over whoever goes on making a noise.
                let d = (o.to - o.s + len * 1.5).rem_euclid(len) - len * 0.5;
                if o.t < DROP {
                    o.v = (d / DT).clamp(-HASTE, HASTE);
                }
                if o.t == DROP {
                    let p = &self.s.player;
                    if flat(p.pos - at) < CATCH && !p.held && at.y - p.pos.y < 4.0 {
                        o.struggle = 0.0;
                        self.s.player.held = true;
                        self.hurt(16.0, "the Orderly");
                        self.set(&format!("{id}_caught"));
                        self.sound("orderly_tape", at - Vec3::Y * 1.2);
                        go(&mut o, Mode::Hold);
                    } else {
                        go(&mut o, Mode::Recover);
                    }
                }
            }
            Mode::Hold => {
                if self.last.use_key {
                    o.struggle += DT / 1.4;
                }
                if o.struggle >= 1.0 || o.t > 210 {
                    self.s.player.held = false;
                    self.sound("tag_tear", self.s.player.pos);
                    o.cooldown = 360;
                    go(&mut o, Mode::Recover);
                }
            }
            Mode::Recover => {
                if o.t > 100 {
                    go(&mut o, Mode::Round);
                }
            }
            Mode::Jammed | Mode::Asleep => {}
        }
        o.s = (o.s + o.v * DT).rem_euclid(len);
        if o.mode != Mode::Jammed {
            self.targets.push(Target { id: joint, at: rail.at(o.s).0 - Vec3::Y * 0.45, r: 0.32, kind: PointKind::Pin });
        }
        self.set_machine(&name, &o);
    }
}
