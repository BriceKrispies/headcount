//! Plays the game by itself, through the same input a person has, and keeps a trace. Fails when it gets stuck.

mod ch1;
mod ch2;
mod ch3;
mod ch4;
mod ch5;
#[cfg(test)]
mod tests;

use anyhow::{Context, Result, bail};
use glam::{Vec2, Vec3};
use hc_sim::player::Focus;
use hc_sim::sim::Event;
use hc_sim::{Content, Input, Kind, KitOp, Sim, Weapon};
use std::path::Path;
use std::sync::Arc;

pub struct Driver {
    pub sim: Sim,
    pub content: Arc<Content>,
    pub trace: Vec<String>,
    /// The state at the last checkpoint, as it would be written to disk.
    pub saved: Option<Vec<u8>>,
    pub loud: bool,
    /// Called after every tick, for filming.
    pub watch: Option<Box<dyn FnMut(&Sim, &[Event])>>,
    way: Vec<Vec3>,
    way_to: Vec3,
    way_age: u32,
    stuck: u32,
}

impl Driver {
    pub fn new(content: Arc<Content>, level: &str) -> Driver {
        let sim = Sim::new_game(content.clone(), level);
        Driver {
            sim,
            content,
            trace: vec![],
            saved: None,
            loud: true,
            watch: None,
            way: vec![],
            way_to: Vec3::ZERO,
            way_age: 999,
            stuck: 0,
        }
    }

    fn clock(&self) -> String {
        let s = self.sim.s.stats.get("secs").copied().unwrap_or(0.0);
        format!("{:>2}:{:04.1}", (s / 60.0) as u32, s % 60.0)
    }

    pub fn note(&mut self, s: impl Into<String>) {
        let l = format!("{} {:<4} {:<10} {}", self.clock(), self.sim.level.id, self.sim.room(), s.into());
        if self.loud {
            println!("{l}");
        }
        self.trace.push(l);
    }

    /// One tick of the game, noting what matters.
    pub fn tick(&mut self, i: Input) -> Result<()> {
        self.sim.step(&i);
        let events = std::mem::take(&mut self.sim.events);
        for e in &events {
            match e {
                Event::Line(l) => {
                    let t = self.content.lines.get(l).map(|l| format!("{}: {}", l.who, l.text)).unwrap_or_default();
                    let waited = self.sim.s.talk.waited;
                    self.note(format!(
                        "“{t}”{}",
                        if waited > 3.0 { format!("   LATE {waited:.1} {l}") } else { String::new() }
                    ));
                }
                Event::Flag(f) => self.note(format!("flag {f}")),
                Event::Got(k, n) => self.note(format!("got {n} {}", k.name())),
                Event::Found { what, name } => self.note(format!("found {what} {name}")),
                Event::Hurt(n) => self.note(format!("hurt {n:.0}, health {:.0}", self.sim.s.player.hp)),
                Event::Level(l) => self.note(format!("---- {l}")),
                Event::Checkpoint(c) => {
                    self.note(format!("checkpoint {c}"));
                    self.saved = Some(serde_json::to_vec(&self.sim.s)?);
                }
                Event::Ended => self.note("the end"),
                _ => {}
            }
        }
        if let Some(w) = &mut self.watch {
            w(&self.sim, &events);
        }
        if let Some(d) = &self.sim.s.dead {
            bail!("{} died of {d} in {}", self.clock(), self.sim.room());
        }
        Ok(())
    }

    /// Go back to the last checkpoint the way the game does.
    #[cfg(test)]
    pub fn reload(&mut self) -> Result<()> {
        let s: hc_sim::State = serde_json::from_slice(self.saved.as_ref().context("nothing saved")?)?;
        self.sim = Sim::load(self.content.clone(), s);
        self.way.clear();
        self.note("reloaded");
        Ok(())
    }

    /// Turn toward a point at the speed of a hand on a mouse.
    pub fn turn_to(&self, at: Vec3) -> [f32; 2] {
        let p = &self.sim.s.player;
        let d = at - p.eye();
        let yaw = (-d.x).atan2(-d.z);
        let pitch = d.y.atan2(Vec2::new(d.x, d.z).length());
        let dy = (yaw - p.yaw + std::f32::consts::PI * 3.0).rem_euclid(std::f32::consts::TAU) - std::f32::consts::PI;
        let dp = pitch - p.pitch;
        let f = |v: f32, max: f32| (v * 0.35).clamp(-max, max);
        [f(dy, 0.11), f(dp, 0.08)]
    }

    pub fn aimed(&self, at: Vec3, tight: f32) -> bool {
        let p = &self.sim.s.player;
        (at - p.eye()).normalize_or(Vec3::Y).dot(p.forward()) > tight.to_radians().cos()
    }

    /// The step toward a place, with the look following the way.
    pub fn stride(&mut self, to: Vec3, run: bool, look: Option<Vec3>) -> Result<Input> {
        let pos = self.sim.s.player.pos;
        self.way_age += 1;
        if self.way_age > 45 || (self.way_to - to).length() > 0.5 {
            self.way = self.sim.way(pos, to);
            (self.way_to, self.way_age) = (to, 0);
            if self.way.is_empty() {
                self.way = vec![to];
            }
        }
        while self.way.len() > 1 && (self.way[0] - pos).length() < 0.45 {
            self.way.remove(0);
        }
        let next = self.way[0];
        let d = (next - pos) * Vec3::new(1.0, 0.0, 1.0);
        let dir = d.normalize_or_zero();
        let p = &self.sim.s.player;
        let fwd = Vec3::new(-p.yaw.sin(), 0.0, -p.yaw.cos());
        let walk = [dir.dot(p.right()), dir.dot(fwd)];
        let ahead = look.unwrap_or(next + Vec3::Y * 1.45);
        let turn = if d.length() > 0.3 || look.is_some() { self.turn_to(ahead) } else { [0.0; 2] };
        if Vec2::new(p.vel.x, p.vel.z).length() < 0.25 {
            self.stuck += 1
        } else {
            self.stuck = 0
        }
        let mut i = Input { walk, turn, sprint: run, ..Default::default() };
        if self.stuck > 40 {
            // Shoulder round whatever it is.
            let s = if (self.stuck / 40) % 2 == 0 { 1.0 } else { -1.0 };
            i.walk = [s, 0.2];
            self.way_age = 999;
        }
        if self.stuck > 1200 {
            bail!("{} stuck at {pos:.2} on the way to {to:.2}", self.clock());
        }
        Ok(i)
    }

    /// What any player does whatever else is going on: tear off a tag, struggle, reload.
    pub fn reflex(&self, mut i: Input) -> Input {
        let p = &self.sim.s.player;
        if p.held || p.tagged {
            i.use_key = true;
        }
        // Low and soft under the crawlers of the Muster deck.
        if self.sim.level.id == "ch4" && !self.sim.is("c4_return") && !self.sim.s.safe {
            i.crouch = true;
        }
        i
    }

    pub fn wait(&mut self, secs: f32) -> Result<()> {
        for _ in 0..(secs * 60.0) as u32 {
            let i = self.reflex(Input::default());
            self.tick(i)?;
        }
        Ok(())
    }

    /// Something to look at from here: whoever is in view, and between them the longest views.
    fn sight(&self, turn: u32) -> Option<Vec3> {
        let eye = self.sim.s.player.eye();
        let seen = |v: Vec3| v.distance(eye) < 16.0 && self.sim.phys.clear(eye, v);
        let mut people: Vec<_> = self
            .sim
            .s
            .actors
            .iter()
            .filter(|a| a.1.shown)
            .map(|a| a.1.pos + Vec3::Y * 1.5)
            .filter(|p| seen(*p))
            .collect();
        people.sort_by(|a, b| a.distance(eye).total_cmp(&b.distance(eye)));
        if turn % 2 == 0 && !people.is_empty() {
            return people.get(turn as usize / 2 % people.len()).copied();
        }
        let mut views: Vec<_> = (0..16)
            .map(|k| Vec3::new((k as f32 * 0.3927).sin(), -0.03, (k as f32 * 0.3927).cos()))
            .map(|d| (self.sim.phys.ray(eye, d, 30.0).map_or(30.0, |h| (h.at - eye).length()), d))
            .collect();
        views.sort_by(|a, b| b.0.total_cmp(&a.0));
        views.get(turn as usize % 4).map(|(l, d)| eye + *d * *l)
    }

    pub fn until(&mut self, what: &str, limit: f32, done: impl Fn(&Sim) -> bool) -> Result<()> {
        let mut gaze = None;
        for k in 0..(limit * 60.0) as u32 {
            if done(&self.sim) {
                return Ok(());
            }
            // Nobody waits staring at a wall.
            if k >= 120 && k % 300 == 120 {
                gaze = self.sight(k / 300);
            }
            let mut i = Input::default();
            if let Some(at) = gaze {
                i.turn = self.turn_to(at).map(|a| (a * 0.08).clamp(-0.02, 0.02));
            }
            let i = self.reflex(i);
            self.tick(i)?;
        }
        let people: Vec<_> = self
            .sim
            .s
            .actors
            .iter()
            .filter(|a| a.1.shown)
            .map(|(n, a)| format!("{n} {} at {:.1}, {} to go", a.clip, a.pos, a.way.len()))
            .collect();
        bail!(
            "{} waited {limit} s for {what}\n  {}\n  flags {:?}",
            self.clock(),
            people.join("\n  "),
            self.sim.s.flags.iter().map(|f| format!("{f:?}")).collect::<Vec<_>>().join(" ")
        )
    }

    pub fn walk(&mut self, to: Vec3, within: f32) -> Result<()> {
        self.go(to, within, false)
    }

    pub fn go(&mut self, to: Vec3, within: f32, run: bool) -> Result<()> {
        self.way_age = 999;
        self.stuck = 0;
        let level = self.sim.level.id.clone();
        for _ in 0..60 * 120 {
            if self.sim.level.id != level {
                return Ok(());
            }
            let d = (to - self.sim.s.player.pos) * Vec3::new(1.0, 0.3, 1.0);
            if d.length() < within {
                return Ok(());
            }
            // Open doors in the way as a person would.
            if let Some(Focus::Door(id)) = &self.sim.focus {
                if !self.sim.s.doors.get(id).is_some_and(|d| d.locked || d.open) && !self.sim.last.use_key {
                    self.tick(Input { use_key: true, ..Default::default() })?;
                    continue;
                }
            }
            let i = self.stride(to, run, None)?;
            let i = self.reflex(i);
            self.tick(i)?;
        }
        bail!("{} never reached {to:.1} from {:.1}", self.clock(), self.sim.s.player.pos)
    }

    /// Crouched all the way.
    pub fn creep(&mut self, to: Vec3, within: f32) -> Result<()> {
        self.way_age = 999;
        self.stuck = 0;
        for _ in 0..60 * 60 {
            if ((to - self.sim.s.player.pos) * Vec3::new(1.0, 0.0, 1.0)).length() < within {
                return Ok(());
            }
            let i = self.stride(to, false, None)?;
            let i = self.reflex(Input { crouch: true, ..i });
            self.tick(i)?;
        }
        bail!("{} never crept to {to:.1}", self.clock())
    }

    pub fn look(&mut self, at: Vec3, tight: f32) -> Result<()> {
        for _ in 0..240 {
            if self.aimed(at, tight) {
                return Ok(());
            }
            let turn = self.turn_to(at);
            self.tick(Input { turn, ..Default::default() })?;
        }
        bail!("{} could not turn to {at:.1}", self.clock())
    }

    /// Walk up to something and press the use key on it.
    pub fn press(&mut self, at: impl Fn(&Sim) -> Option<Vec3>, want: Focus, secs: f32) -> Result<()> {
        self.way_age = 999;
        self.stuck = 0;
        let mut tries = 0;
        for _ in 0..60 * 90 {
            let Some(to) = at(&self.sim) else { bail!("{} {want:?} is gone", self.clock()) };
            if let Focus::Door(id) = &want {
                // Opened on the way up to it.
                if self.sim.s.doors.get(id).is_some_and(|d| d.open) {
                    return Ok(());
                }
            }
            let p = &self.sim.s.player;
            // Within arm's length, unless something low stands between: then go round to it.
            let near = (to - p.eye()).length() < if tries > 150 { 1.0 } else { 1.75 };
            tries += near as u32;
            if self.sim.focus.as_ref() == Some(&want) && near {
                let turn = self.turn_to(to);
                if secs > 0.0 {
                    for _ in 0..(secs * 60.0) as u32 + 8 {
                        let turn = at(&self.sim).map_or([0.0; 2], |t| self.turn_to(t));
                        self.tick(Input { turn, use_key: true, ..Default::default() })?;
                    }
                } else {
                    self.tick(Input { turn, use_key: true, ..Default::default() })?;
                }
                self.tick(Input::default())?;
                return Ok(());
            }
            let i = if near {
                let mut i = Input { turn: self.turn_to(to), ..Default::default() };
                self.stuck += 1;
                if self.stuck > 60 {
                    // Not quite in reach or behind an edge: shift about.
                    i.walk = [((self.stuck / 30) as f32).sin(), 0.6];
                }
                i
            } else {
                if let Some(Focus::Door(id)) = &self.sim.focus {
                    if !self.sim.s.doors.get(id).is_some_and(|d| d.locked || d.open) && !self.sim.last.use_key {
                        self.tick(Input { use_key: true, ..Default::default() })?;
                        continue;
                    }
                }
                let close = (to - p.eye()).length() < 2.6;
                self.stride(to, false, close.then_some(to))?
            };
            let i = self.reflex(i);
            self.tick(i)?;
        }
        bail!("{} could not use {want:?} from {:.2}", self.clock(), self.sim.s.player.pos)
    }

    pub fn use_point(&mut self, id: &str) -> Result<()> {
        let secs = self.sim.level.point(id).with_context(|| format!("no point {id}"))?.secs;
        if !self.sim.point_on(id) {
            bail!("{} '{id}' is not usable yet", self.clock());
        }
        self.note(format!("use {id}"));
        self.press(|s| s.point_pos(id), Focus::Point(id.into()), secs)
    }

    pub fn take(&mut self, id: &str) -> Result<()> {
        let at = self.sim.level.pickups.iter().find(|p| p.id == id).with_context(|| format!("no pickup {id}"))?.at;
        self.press(|_| Some(at + Vec3::Y * 0.05), Focus::Pickup(id.into()), 0.0)?;
        if !self.sim.s.taken.contains(id) {
            bail!("{} did not take {id}", self.clock());
        }
        Ok(())
    }

    pub fn door(&mut self, id: &str) -> Result<()> {
        let at = self.sim.level.doors.iter().find(|d| d.id == id).with_context(|| format!("no door {id}"))?.at;
        self.press(|_| Some(at + Vec3::Y * 1.1), Focus::Door(id.into()), 0.0)
    }

    /// Open the case, do things in it, close it.
    pub fn kit(&mut self, ops: &[KitOp]) -> Result<()> {
        self.tick(Input { kit: true, ..Default::default() })?;
        for op in ops {
            self.tick(Input { ops: vec![*op], ..Default::default() })?;
        }
        self.tick(Input { kit: true, ..Default::default() })?;
        self.tick(Input::default())
    }

    /// Badly hurt and with a medkit to hand, use it, as anyone would once behind something.
    pub fn mend(&mut self) -> Result<()> {
        if self.sim.s.player.hp > 60.0 {
            return Ok(());
        }
        let Some(id) = self.sim.s.kit.items.iter().find(|i| i.kind == Kind::Medkit).map(|i| i.id) else {
            return Ok(());
        };
        self.tick(Input { kit: true, ..Default::default() })?;
        self.tick(Input::default())?;
        // Using it closes the case.
        self.tick(Input { ops: vec![KitOp::Use { id }], ..Default::default() })?;
        self.wait(2.6)
    }

    pub fn equip(&mut self, w: Weapon) -> Result<()> {
        if self.sim.s.player.weapon != Some(w) {
            self.tick(Input { weapon: Some(w as u8), ..Default::default() })?;
            self.wait(0.8)?;
        }
        if w.ammo().is_some_and(|a| self.sim.s.kit.count(a) > 0) && self.sim.s.kit.loaded[w as usize] == 0 {
            self.tick(Input { reload: true, ..Default::default() })?;
            self.wait(2.1)?;
        }
        Ok(())
    }

    pub fn shoot(&mut self, w: Weapon, at: Vec3) -> Result<()> {
        self.equip(w)?;
        self.look(at, if w == Weapon::Flare { 2.0 } else { 0.5 })?;
        self.tick(Input { fire: true, ..Default::default() })?;
        self.wait(0.8)
    }

    /// Throw a sprung lever and put a bolt through its joint before it goes back.
    pub fn pin_lever(&mut self, lever: &str, pin: &str) -> Result<()> {
        for _ in 0..4 {
            self.equip(Weapon::Driver)?;
            self.use_point(lever)?;
            let at = self.sim.point_pos(pin).context("no pin point")?;
            self.look(at, 0.6)?;
            self.tick(Input { fire: true, ..Default::default() })?;
            self.wait(0.7)?;
            if self.sim.pinned(pin) {
                self.note(format!("pinned {pin}"));
                return Ok(());
            }
        }
        bail!("{} could not pin {pin}", self.clock())
    }

    /// Take a pin back by hand.
    pub fn pull(&mut self, pin: &str) -> Result<()> {
        let k = self.sim.s.pins.iter().position(|p| p.point == pin).with_context(|| format!("{pin} is not pinned"))?;
        let at = self.sim.s.pins[k].pos;
        self.press(|_| Some(at), Focus::Pin(k), 0.0)
    }

    pub fn fill(&mut self) -> Result<()> {
        for w in [Weapon::Flare, Weapon::Driver] {
            if self.sim.s.kit.has(w.kind())
                && self.sim.s.kit.loaded[w as usize] < w.magazine()
                && self.sim.s.kit.count(w.ammo().unwrap_or(Kind::Bolt)) > 0
            {
                self.equip(w)?;
                self.tick(Input { reload: true, ..Default::default() })?;
                self.wait(2.1)?;
            }
        }
        Ok(())
    }
}

pub fn chapter(d: &mut Driver, level: &str) -> Result<()> {
    match level {
        "ch1" => d.chapter1(),
        "ch2" => d.chapter2(),
        "ch3" => d.chapter3(),
        "ch4" => d.chapter4(),
        "ch5" => d.chapter5(),
        _ => bail!("no level '{level}'"),
    }
}

/// `play [level] [last level]`: play from there on, by ordinary input only, printing the trace.
/// Without arguments: New Game to the credits.
pub fn play(args: &[String]) -> Result<()> {
    let content = Arc::new(Content::load(Path::new("assets"))?);
    let first = args.first().map_or("ch1", String::as_str);
    let last = args.get(1).or(args.first()).map_or("ch5", String::as_str);
    let mut d = Driver::new(content, first);
    if first != "ch1" {
        hc_sim::chapters::equip_for(&mut d.sim);
    }
    let order = hc_sim::chapters::ORDER;
    let place = |l: &str| order.iter().position(|o| *o == l).unwrap_or(0);
    let r = order[place(first)..=place(last)].iter().try_for_each(|l| chapter(&mut d, l));
    let mut s: Vec<_> = d.sim.s.stats.iter().collect();
    s.sort_by(|a, b| a.0.cmp(b.0));
    println!("{}", s.iter().map(|(k, v)| format!("{k} {v:.0}")).collect::<Vec<_>>().join(", "));
    r
}
