//! The Porter: a luggage handler on an overhead rail.
//!
//! It serves, in order, a tagged passenger, tagged luggage nobody has claimed, and its rounds. It senses only what its
//! beam can reach from the rail, and it cannot leave the rail.

use crate::DT;
use crate::kit::Weapon;
use crate::level::PointKind;
use crate::sim::{Event, Sim, Target};
use crate::state::Action;
use glam::Vec3;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum Mode {
    /// Coming down out of the dark.
    #[default]
    Drop,
    Rounds,
    /// Reaching out to tag someone who has none.
    Tagging,
    /// Two clicks, then the tongs.
    Windup,
    Strike,
    Recover,
    Carry,
    Stun,
    /// On the maintenance spur.
    Spur,
    /// Backing out again: the points were not held, or the clamp was not.
    Back,
    /// In the clamp with the motor straining against its latch.
    Strain,
    Trapped,
    Down,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum Wants {
    #[default]
    Passenger,
    Lure,
    Nothing,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Porter {
    pub mode: Mode,
    /// Ticks in this mode.
    pub t: u32,
    /// Metres along the loop, and along the spur when on it.
    pub s: f32,
    pub spur: f32,
    pub v: f32,
    pub wants: Wants,
    /// 1 hanging at working height, 0 drawn up into the ceiling.
    pub low: f32,
    pub hands: [Vec3; 2],
    /// Where the strike is going to land; fixed shortly before it does.
    pub aim: Vec3,
    pub captures: u32,
    pub struggle: f32,
    /// Where the beam points.
    pub beam: Vec3,
    pub laps: u32,
    pub cooldown: u32,
    /// Where it last saw its passenger, and for how long it has not.
    #[serde(default)]
    pub seen: Vec3,
    #[serde(default)]
    pub lost: f32,
    /// Seconds it has been working at the bolt in its points.
    #[serde(default)]
    pub pull: f32,
    /// Seconds it goes on hunting after being let out of the clamp.
    #[serde(default)]
    pub rage: f32,
}

const REACH: f32 = 2.75;
/// Seconds the clamp's motor strains before an unheld latch gives, and how long the anger lasts after: one round.
const STRAIN: f32 = 2.0;
const RAGE: f32 = 16.0;
/// Seconds of the round seen from behind the grille at Gate 12.
pub const GATE_ROUND: f32 = 9.6;

fn smooth(t: f32, from: f32, to: f32) -> f32 {
    let k = ((t - from) / (to - from)).clamp(0.0, 1.0);
    k * k * (3.0 - 2.0 * k)
}

pub struct Rail {
    pub pts: Vec<Vec3>,
    pub closed: bool,
}

impl Rail {
    pub fn length(&self) -> f32 {
        let n = self.pts.len();
        (0..n - !self.closed as usize).map(|i| (self.pts[(i + 1) % n] - self.pts[i]).length()).sum()
    }
    /// Position and direction at a distance along.
    pub fn at(&self, s: f32) -> (Vec3, Vec3) {
        let n = self.pts.len();
        let len = self.length();
        let mut left = if self.closed { s.rem_euclid(len) } else { s.clamp(0.0, len) };
        for i in 0..n - !self.closed as usize {
            let (a, b) = (self.pts[i], self.pts[(i + 1) % n]);
            let l = (b - a).length();
            if left <= l {
                return (a + (b - a) * (left / l.max(1e-5)), (b - a).normalize_or(Vec3::Z));
            }
            left -= l;
        }
        let (a, b) = (self.pts[n - 2], self.pts[n - 1]);
        (b, (b - a).normalize_or(Vec3::Z))
    }
    pub fn nearest(&self, p: Vec3) -> f32 {
        let (mut best, mut s0) = ((f32::MAX, 0.0), 0.0);
        let n = self.pts.len();
        for i in 0..n - !self.closed as usize {
            let (a, b) = (self.pts[i], self.pts[(i + 1) % n]);
            let ab = b - a;
            let k = ((p - a).dot(ab) / ab.length_squared().max(1e-6)).clamp(0.0, 1.0);
            let d = (p - (a + ab * k)) * Vec3::new(1.0, 0.0, 1.0);
            if d.length() < best.0 {
                best = (d.length(), s0 + ab.length() * k);
            }
            s0 += ab.length();
        }
        best.1
    }
}

impl Sim {
    pub fn rails(&self) -> (Rail, Rail) {
        let get = |n: &str, closed| Rail { pts: self.level.paths.get(n).cloned().unwrap_or_default(), closed };
        (get("rail_loop", true), get("rail_spur", false))
    }

    pub fn start_porter(&mut self, at: Vec3) {
        let s = self.rails().0.nearest(at);
        let hang = self.rails().0.at(s).0 - Vec3::Y * 4.0;
        self.s.porter = Some(Porter {
            mode: Mode::Drop,
            t: 0,
            s,
            spur: 0.0,
            v: 0.0,
            wants: Wants::Nothing,
            low: 0.0,
            hands: [hang; 2],
            aim: hang,
            captures: 0,
            struggle: 0.0,
            beam: hang,
            laps: 0,
            cooldown: 0,
            seen: at,
            lost: 0.0,
            pull: 0.0,
            rage: 0.0,
        });
    }

    /// The Porter on its round behind the grille at Gate 12, before it is ever anyone's trouble: the same machine,
    /// worked out from the time alone. It stops at the shelf, takes the case with a tag on it, leaves the one without,
    /// and goes. With it, where its carriage is, which way it runs, and where the case it takes now is.
    pub fn gate_porter(&self) -> Option<(Porter, Vec3, Vec3, Vec3)> {
        let t = self.since("gate_porter");
        let (path, case) = (self.level.paths.get("rail_gate")?, self.level.prop("gate_case")?.at);
        if !(0.0..GATE_ROUND).contains(&t) {
            return None;
        }
        let x = |t: f32| {
            path[0].x + (path[1].x - path[0].x) * smooth(t, 0.0, 2.8) + (path[2].x - path[1].x) * smooth(t, 6.0, 9.2)
        };
        let here = Vec3::new(x(t), path[0].y, path[0].z);
        // Both hands ride high enough to pass over what is on the shelf.
        let rest = [0.62, -0.62].map(|k| Vec3::new(here.x + k, here.y - 2.85, case.z - 0.6));
        let handle = case + Vec3::Y * 0.43;
        let held = Vec3::new(here.x + 0.55, handle.y + 0.95, handle.z);
        let (reach, lift) = (smooth(t, 2.8, 4.0), smooth(t, 4.2, 5.4));
        let hand = rest[0].lerp(handle, reach).lerp(held, lift);
        let porter = Porter {
            mode: if t < 4.0 { Mode::Rounds } else { Mode::Carry },
            t: (t / DT) as u32,
            s: here.x,
            v: (x(t + DT) - here.x) / DT * 0.4,
            low: 1.0,
            hands: [hand, rest[1]],
            beam: Vec3::new(here.x, case.y, case.z).lerp(handle, reach).lerp(held, lift),
            ..Default::default()
        };
        let taken = if t < 4.0 { case } else { hand - Vec3::Y * 0.43 };
        Some((porter, here, Vec3::X, taken))
    }

    /// Where the carriage is and which way it runs.
    pub fn porter_place(&self) -> Option<(Vec3, Vec3)> {
        let p = self.s.porter.as_ref()?;
        let (rail, spur) = self.rails();
        Some(if p.spur > 0.0 { spur.at(p.spur) } else { rail.at(p.s) })
    }

    pub(crate) fn step_porter(&mut self) {
        let Some(mut p) = self.s.porter.take() else { return };
        let (rail, spur) = self.rails();
        let len = rail.length();
        let me = self.s.player.pos;
        let chest = me + Vec3::Y * (0.7 + 0.5 * self.s.player.stand);
        let (at, dir) = if p.spur > 0.0 { spur.at(p.spur) } else { rail.at(p.s) };
        let body = at - Vec3::Y * 2.0;
        let flat = |v: Vec3| Vec3::new(v.x, 0.0, v.z);
        let away = flat(me - at).length();
        let clear = self.phys.clear(body, chest) && self.s.dead.is_none();
        let lure = self.is("lure_set").then(|| self.point_pos("spur_case")).flatten();
        let go = |p: &mut Porter, m: Mode| {
            p.mode = m;
            p.t = 0;
        };
        p.t += 1;
        p.cooldown = p.cooldown.saturating_sub(1);
        // Struck in the wrist it lets go of whatever it was doing.
        let wrist = self.struck("porter_wrist_l", Weapon::Driver) || self.struck("porter_wrist_r", Weapon::Driver);
        let bulk = self.struck("porter_body", Weapon::Driver);
        if !matches!(p.mode, Mode::Drop | Mode::Trapped | Mode::Down | Mode::Spur | Mode::Back | Mode::Strain) {
            if wrist {
                if p.mode == Mode::Carry {
                    self.release_player();
                    p.cooldown = 150;
                }
                go(&mut p, Mode::Stun);
                self.sound("porter_servo", p.hands[0]);
                self.set("hit_porter_wrist");
            } else if bulk {
                // It rocks on its rail; a grab under way is thrown off for a moment.
                p.v *= -0.35;
                for h in &mut p.hands {
                    *h += (body - me).normalize_or_zero() * 0.5 + Vec3::Y * 0.25;
                }
                self.sound("porter_servo", body);
            }
            if bulk && matches!(p.mode, Mode::Windup | Mode::Tagging) && p.t < 40 {
                p.t = p.t.saturating_sub(18);
            }
        }
        p.wants = if self.s.player.tagged {
            Wants::Passenger
        } else if lure.is_some() {
            Wants::Lure
        } else {
            Wants::Nothing
        };
        if clear {
            (p.seen, p.lost) = (me, 0.0);
        } else {
            p.lost += DT;
        }
        // Let out of the clamp it hunts for one round, lure or no lure; a tag of its own ends that.
        if matches!(p.mode, Mode::Rounds | Mode::Tagging | Mode::Recover | Mode::Stun) {
            p.rage = (p.rage - DT).max(0.0);
        }
        let angry = p.rage > 0.0 && p.wants != Wants::Passenger;
        let hunting = angry || p.wants == Wants::Passenger;
        let mut speed = 0.0;
        let rest = [-1.0f32, 1.0].map(|k| at - Vec3::Y * 3.75 + dir.cross(Vec3::Y) * k * 0.7 + dir * p.v * 0.05);
        let mut goal = rest;
        match p.mode {
            Mode::Drop => {
                p.low = (p.t as f32 / 100.0).min(1.0);
                p.low = p.low * p.low * (3.0 - 2.0 * p.low);
                if p.t == 96 {
                    self.sound("porter_boots", at - Vec3::Y * 4.0);
                    self.emit(Event::Quake(0.6));
                }
                if p.t > 190 {
                    go(&mut p, Mode::Rounds);
                }
            }
            Mode::Rounds => {
                let junction = rail.nearest(spur.pts.first().copied().unwrap_or(at));
                speed = match p.wants {
                    _ if hunting => 4.5,
                    Wants::Lure => 3.6,
                    // It slows to look at whoever is near the rail.
                    Wants::Nothing if away < 6.0 && clear => 1.3,
                    _ => 2.3,
                };
                p.beam = p.beam.lerp(
                    match p.wants {
                        _ if hunting && clear => chest,
                        _ if hunting => p.seen + Vec3::Y * 0.8 + dir.cross(Vec3::Y) * (p.t as f32 * 0.05).sin() * 2.0,
                        Wants::Lure => lure.unwrap_or(at),
                        Wants::Nothing if away < 6.0 && clear => chest,
                        _ => at + dir * 5.0 - Vec3::Y * 4.8 + dir.cross(Vec3::Y) * (p.t as f32 * 0.03).sin() * 2.5,
                    },
                    0.08,
                );
                if hunting {
                    // Out of its sight one is only where one was last seen; after that it searches.
                    let to = if p.lost < 5.0 { rail.nearest(p.seen) } else { p.s + 3.0 };
                    if p.lost >= 5.0 {
                        speed = 2.6;
                    }
                    let d = (to - p.s + len * 1.5).rem_euclid(len) - len * 0.5;
                    // Slows into the stop rather than running past.
                    speed = (d * 1.6).clamp(-speed, speed);
                    if p.wants == Wants::Passenger {
                        if away < REACH && clear && p.cooldown == 0 {
                            go(&mut p, Mode::Windup);
                        }
                    } else if away < 2.6 && clear && p.cooldown == 0 && !self.s.player.held {
                        go(&mut p, Mode::Tagging);
                    }
                } else if away < 2.6 && clear && p.cooldown == 0 && !self.s.player.held {
                    go(&mut p, Mode::Tagging);
                } else if p.wants == Wants::Lure {
                    let before = (junction - p.s).rem_euclid(len);
                    if before < 6.0 && before > 0.4 {
                        goal[1] = goal[1].lerp(lure.unwrap_or(at), 0.35); // reaches ahead for the case
                    }
                    if before < speed * DT * 1.5 {
                        if self.mech("switch") > 0.5 {
                            p.spur = 0.02;
                            go(&mut p, Mode::Spur);
                            self.sound("porter_rail_squeal", at);
                        } else {
                            p.laps += 1;
                            self.sound("porter_clamp", at - Vec3::Y * 3.0);
                            self.set("porter_missed_lure");
                        }
                    }
                }
                // Points set against it stop it, unless there is luggage to fetch at the end of the spur.
                let before = (junction - p.s).rem_euclid(len);
                if p.wants != Wants::Lure && before < 1.6 && self.mech("switch") > 0.5 && speed > 0.0 {
                    speed = 0.0;
                    p.beam = p.beam.lerp(self.point_pos("switch_lever").unwrap_or(at), 0.15);
                    if self.set("porter_balked") {
                        self.sound("porter_clamp", at - Vec3::Y * 3.0);
                    }
                    // A bolt in its points is a fault to be put right, unless it is made to let go.
                    let pin = self.s.pins.iter().position(|q| q.point == "switch_pin").filter(|_| !angry);
                    if let (Some(k), Mode::Rounds) = (pin, p.mode) {
                        let bolt = self.s.pins[k].pos;
                        goal[1] = bolt + Vec3::Y * (0.08 + 0.05 * (p.pull * 9.0).sin());
                        p.beam = p.beam.lerp(bolt, 0.2);
                        if (p.pull * 1.2).fract() + DT * 1.2 >= 1.0 {
                            self.sound("porter_servo", bolt);
                        }
                        p.pull += DT;
                        self.set("porter_at_bolt");
                        if p.pull > 6.0 {
                            self.s.pins.remove(k);
                            self.drop_at(crate::Kind::Bolt, 1, Vec3::new(bolt.x, me.y, bolt.z) - Vec3::X * 0.7);
                            self.sound("porter_clamp", bolt);
                            self.emit(Event::Quake(0.2));
                            self.set("porter_drew_bolt");
                            p.pull = 0.0;
                        }
                    }
                } else {
                    p.pull = 0.0;
                }
            }
            Mode::Tagging => {
                if p.t == 6 {
                    self.sound("porter_click", p.hands[1]);
                }
                p.beam = p.beam.lerp(chest, 0.2);
                if p.t < 27 {
                    p.aim = chest;
                    goal[1] = at - Vec3::Y * 2.2 + flat(chest - at).normalize_or(dir) * 1.0;
                } else {
                    goal[1] = p.aim;
                }
                if p.t == 27 {
                    self.sound("porter_click", p.hands[1]);
                }
                if p.t == 54 {
                    if clear && away < REACH && (chest - p.aim).length() < 0.75 && !self.s.player.held {
                        self.s.player.tagged = true;
                        self.s.player.tear = 0.0;
                        self.sound("tag_attach", chest);
                        self.set("was_tagged");
                        self.emit(Event::Cue("tagged".into()));
                        self.emit(Event::Quake(0.55));
                        p.rage = 0.0;
                        self.s.player.hurt = 0.7;
                        self.s.tally("tagged", 1.0);
                    }
                    p.cooldown = 70;
                    go(&mut p, Mode::Recover);
                }
            }
            Mode::Windup => {
                p.beam = p.beam.lerp(chest, 0.3);
                if p.t == 2 || p.t == 28 {
                    self.sound("porter_click", p.hands[1]);
                }
                if p.t < 42 {
                    p.aim = chest;
                }
                let back = flat(p.aim - at).normalize_or(dir);
                goal = [-1.0f32, 1.0].map(|k| at - Vec3::Y * 2.0 - back * 0.4 + back.cross(Vec3::Y) * k * 1.3);
                if !self.s.player.tagged {
                    go(&mut p, Mode::Recover);
                } else if p.t > 56 {
                    go(&mut p, Mode::Strike);
                }
            }
            Mode::Strike => {
                goal = [p.aim; 2];
                if p.t == 9 {
                    self.sound("porter_clamp", p.aim);
                    self.emit(Event::Quake(0.6));
                    self.noise(p.aim, 14.0);
                    if (chest - p.aim).length() < 0.95 && self.phys.clear(body, chest) {
                        p.captures += 1;
                        p.struggle = 0.0;
                        self.s.player.held = true;
                        self.s.player.action = Action::Idle;
                        self.hurt(if p.captures == 1 { 14.0 } else { 24.0 }, "the Porter");
                        self.set("captured_once");
                        self.s.tally("captures", 1.0);
                        go(&mut p, Mode::Carry);
                    }
                }
                if p.t > 24 && p.mode == Mode::Strike {
                    p.cooldown = 50;
                    go(&mut p, Mode::Recover);
                }
            }
            Mode::Recover => {
                if p.t > 60 {
                    go(&mut p, Mode::Rounds);
                }
            }
            Mode::Carry => {
                speed = 3.2;
                goal = [-1.0f32, 1.0].map(|k| at - Vec3::Y * 2.5 + dir * 0.7 + dir.cross(Vec3::Y) * k * 0.28);
                let hang = at - Vec3::Y * 4.05 + dir * 0.75;
                let k = (p.t as f32 / 24.0).min(1.0);
                self.s.player.pos = self.s.player.pos.lerp(hang, 0.08 + 0.4 * k);
                self.s.player.vel = Vec3::ZERO;
                if self.last.use_key {
                    p.struggle += DT / 1.6;
                }
                let limit = if p.captures == 1 { 6.5 } else { 4.0 };
                if p.struggle >= 1.0 {
                    self.set("broke_free");
                    self.release_player();
                    p.cooldown = 120;
                    go(&mut p, Mode::Recover);
                } else if p.t as f32 * DT > limit {
                    self.release_player();
                    self.hurt(if p.captures == 1 { 30.0 } else { 80.0 }, "the Porter");
                    p.cooldown = 120;
                    go(&mut p, Mode::Recover);
                }
                self.count_to("struggle", if p.mode == Mode::Carry { p.struggle } else { 0.0 });
            }
            Mode::Stun => {
                let k = (p.t as f32 * 0.4).sin() * 0.15;
                goal = [rest[0] + Vec3::Y * (0.5 + k), rest[1] + Vec3::Y * (0.2 - k)];
                if p.t > 170 {
                    go(&mut p, Mode::Rounds);
                }
            }
            Mode::Spur => {
                let end = spur.length();
                p.spur = (p.spur + 2.4 * DT).min(end);
                p.v = if p.spur < end { 2.4 } else { 0.0 };
                p.beam = p.beam.lerp(lure.unwrap_or(at), 0.1);
                if let Some(l) = lure {
                    goal[1] = goal[1].lerp(l + Vec3::Y * 0.2, (p.spur / end).powi(2));
                }
                if p.spur >= end {
                    if self.pinned("switch_pin") && self.mech("switch") > 0.5 {
                        go(&mut p, Mode::Strain);
                        self.drive("clamp", 1.0, 5.0);
                        // The motor re-seats the latch as the jaws close, unless a bolt holds it where it is.
                        self.drive("clamp_latch", 0.0, 6.0);
                        self.sound("trolley_impact", at);
                        self.emit(Event::Quake(0.95));
                        self.set("porter_clamped");
                        if !self.pinned("clamp_pin") {
                            self.sound("porter_servo", at);
                            self.say_once("mara_strain");
                        }
                    } else if p.t as f32 * DT > end / 2.4 + 0.5 {
                        // The spring has thrown the points back, so the clamp is not armed: it returns for another round.
                        go(&mut p, Mode::Back);
                        self.sound("porter_rail_squeal", at);
                        self.set("porter_backed_out");
                    }
                }
            }
            Mode::Back => {
                p.spur -= 2.6 * DT;
                p.v = -2.6;
                if p.spur <= 0.0 {
                    p.spur = 0.0;
                    p.s = (rail.nearest(spur.pts[0]) + 0.6).rem_euclid(len);
                    p.laps += 1;
                    // Out of the clamp it pulls up short of the points to look about, rather than rolling back.
                    if p.rage > 0.0 {
                        p.v = 0.0;
                    }
                    go(&mut p, Mode::Rounds);
                }
            }
            Mode::Strain | Mode::Trapped => {
                p.v = 0.0;
                let k = (p.t as f32 * 0.9).sin();
                goal = [-1.0f32, 1.0].map(|s| {
                    at - Vec3::Y * (2.6 + 0.5 * (k * s)) + dir.cross(Vec3::Y) * s * (1.2 + 0.3 * k) + dir * 0.8
                });
                if p.t % 50 == 10 {
                    self.emit(Event::Quake(0.18));
                }
                if p.mode == Mode::Strain {
                    if p.t as f32 * DT >= STRAIN {
                        if self.pinned("clamp_pin") {
                            go(&mut p, Mode::Trapped);
                            self.sound("porter_clamp", at);
                            self.set("porter_trapped");
                        } else {
                            // The spring latch gives: the jaws fly open and it comes out looking for whoever did that.
                            self.drive("clamp_latch", 1.0, 14.0);
                            self.drive("clamp", 0.0, 6.0);
                            self.sound("porter_clamp", at);
                            self.sound("lever_return", self.point_pos("clamp_pin").unwrap_or(at));
                            self.emit(Event::Quake(0.8));
                            self.set("porter_broke_free");
                            (p.rage, p.cooldown) = (RAGE, 60);
                            go(&mut p, Mode::Back);
                        }
                    }
                } else if p.t > 290 {
                    go(&mut p, Mode::Down);
                    self.sound("porter_die", at);
                    self.set("porter_down");
                }
            }
            Mode::Down => {
                p.v = 0.0;
                p.beam = p.beam.lerp(at - Vec3::Y * 4.9, 0.02);
                p.low = 1.0;
                // Slack: straight down from the shoulders, one lower than the other.
                goal = [-1.0f32, 1.0]
                    .map(|s| at - Vec3::Y * (4.05 + 0.2 * s) + dir.cross(Vec3::Y) * s * 0.62 + dir * 0.12);
            }
        }
        if p.spur <= 0.0 {
            p.v += (speed - p.v).clamp(-5.5 * DT, 5.5 * DT);
            let was = p.s;
            p.s = (p.s + p.v * DT).rem_euclid(len);
            if p.v > 0.0 && p.s < was {
                self.s.tally("porter_laps", 1.0);
            }
        }
        let quick = match p.mode {
            Mode::Strike => 0.42,
            Mode::Tagging if p.t >= 27 => 0.24,
            Mode::Down => 0.02,
            _ => 0.085,
        };
        for (h, g) in p.hands.iter_mut().zip(goal) {
            *h = h.lerp(g, quick);
        }
        if p.mode != Mode::Down && p.low > 0.9 {
            for (id, h) in ["porter_wrist_l", "porter_wrist_r"].into_iter().zip(p.hands) {
                self.targets.push(Target { id: id.into(), at: h + Vec3::Y * 0.45, r: 0.3, kind: PointKind::Shoot });
            }
            self.targets.push(Target { id: "porter_body".into(), at: body, r: 0.55, kind: PointKind::Shoot });
        }
        self.s.porter = Some(p);
    }

    fn release_player(&mut self) {
        let p = &mut self.s.player;
        p.held = false;
        p.tagged = false;
        p.tear = 0.0;
        p.grounded = false;
        p.vel = Vec3::ZERO;
        self.count_to("struggle", 0.0);
        let at = self.s.player.pos;
        self.sound("tag_tear", at);
    }
}
