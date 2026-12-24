//! The words chapter logic is written in: flags, lines, mechanisms, boards, tasks.

use crate::DT;
use crate::kit::Weapon;
use crate::level::{Move, Prop};
use crate::sim::{Event, Sim};
use crate::state::{Mech, Pin, Task};
use glam::{EulerRot, Mat4, Quat, Vec3};

impl Sim {
    /// How far a held point has been worked, 0 to 1, while the player is at it.
    pub fn winding(&self, id: &str) -> f32 {
        if self.hold.0 == id { self.hold.1 } else { 0.0 }
    }

    pub fn is(&self, flag: &str) -> bool {
        self.s.flags.contains_key(flag)
    }
    /// True the first time only.
    pub fn set(&mut self, flag: &str) -> bool {
        if self.is(flag) {
            return false;
        }
        self.s.flags.insert(flag.to_string(), self.s.tick);
        self.emit(Event::Flag(flag.to_string()));
        true
    }
    pub fn unset(&mut self, flag: &str) {
        self.s.flags.remove(flag);
    }
    /// Seconds since a flag was set; -1 when it is not.
    pub fn since(&self, flag: &str) -> f32 {
        self.s.flags.get(flag).map_or(-1.0, |t| (self.s.tick - t) as f32 * DT)
    }
    /// Once, `secs` after `flag` was set.
    pub fn after(&mut self, flag: &str, secs: f32, then: &str) -> bool {
        self.since(flag) >= secs && self.set(then)
    }
    /// Says outright what the player has not worked out: once, and only when `secs` have gone by since `flag`
    /// and it is still not `done`. Until then a line names the thing and leaves the rest to be found. The long
    /// waits are for a player who is stuck: anything got done in the meantime starts them again. The short ones
    /// follow a failure.
    pub fn nudge(&mut self, flag: &str, secs: f32, done: bool, line: &str) {
        let stuck = secs < 15.0 || self.s.idle as f32 * DT >= secs;
        if !done && stuck && self.since(flag) >= secs && !self.s.talk.busy() {
            self.say_once(line);
        }
    }
    pub fn count(&self, name: &str) -> f32 {
        self.s.counts.get(name).copied().unwrap_or(0.0)
    }
    pub fn count_to(&mut self, name: &str, v: f32) {
        self.s.counts.insert(name.to_string(), v);
    }
    /// Whether a use point, door or pickup was used this tick.
    pub fn used(&self, id: &str) -> bool {
        self.used.contains(id)
    }
    /// Whether something was struck this tick by that weapon.
    pub fn struck(&self, id: &str, w: Weapon) -> bool {
        self.hits.iter().any(|h| h.0 == id && h.1 == w)
    }
    pub fn pinned(&self, point: &str) -> bool {
        self.s.pins.iter().any(|p| p.point == point)
    }
    pub fn is_cut(&self, id: &str) -> bool {
        self.s.cuts.get(id).is_some_and(|c| *c >= 1.0)
    }
    pub fn near(&self, mark: &str, r: f32) -> bool {
        (self.level.mark(mark).0 - self.s.player.pos).length() < r
    }
    pub fn within(&self, zone: &str) -> bool {
        self.level.in_zone(zone, self.s.player.pos + Vec3::Y * 0.2)
    }
    /// Whether the player is looking at a point, unobstructed.
    pub fn sees(&self, at: Vec3, within: f32, degrees: f32) -> bool {
        let e = self.s.player.eye();
        let d = at - e;
        d.length() < within
            && d.normalize_or(Vec3::Y).dot(self.s.player.forward()) > degrees.to_radians().cos()
            && self.phys.clear(e, at)
    }

    pub fn emit(&mut self, e: Event) {
        self.events.push(e);
    }
    pub fn sound(&mut self, name: &str, at: Vec3) {
        self.emit(Event::Sound { name: name.into(), at, gain: 1.0 });
    }
    /// Something loud enough to be heard `reach` metres off.
    pub fn noise(&mut self, at: Vec3, reach: f32) {
        self.noises.push((at, reach));
    }

    pub fn say(&mut self, line: &str) {
        assert!(self.content.lines.contains_key(line), "no line '{line}'");
        self.s.talk.push(line);
    }
    /// Said next, before lines that were already waiting: a reaction to what the player just did.
    pub fn answer(&mut self, line: &str) {
        assert!(self.content.lines.contains_key(line), "no line '{line}'");
        self.s.talk.answer(line);
    }
    pub fn say_once(&mut self, line: &str) -> bool {
        let t = &self.s.talk;
        let first = !t.missed.contains(line) && !t.heard.iter().chain(&t.queue).any(|l| l == line);
        if first {
            self.say(line);
        }
        first
    }
    pub fn said(&self, line: &str) -> bool {
        let t = &self.s.talk;
        t.heard.iter().any(|l| l == line) && t.now.as_deref() != Some(line) && !t.queue.iter().any(|l| l == line)
    }
    /// What the line was about is over.
    pub fn moot(&mut self, line: &str) {
        self.s.talk.moot(line);
    }
    /// The Host speaks only once per line, never over anyone, and then keeps quiet for a while.
    pub fn host(&mut self, line: &str, quiet: f32) -> bool {
        if self.s.host.said.contains_key(line) || self.s.talk.busy() || self.s.tick < self.s.host.quiet_until {
            return false;
        }
        self.s.host.said.insert(line.to_string(), self.s.tick);
        self.s.host.quiet_until = self.s.tick + (quiet * 60.0) as u64;
        self.say(line);
        true
    }

    /// Move a mechanism toward a value at a rate per second.
    pub fn drive(&mut self, name: &str, to: f32, speed: f32) {
        let m = self.s.mechs.entry(name.to_string()).or_default();
        (m.to, m.speed) = (to, speed);
    }
    pub fn mech(&self, name: &str) -> f32 {
        if let Some(f) = name.strip_prefix('!') {
            return 1.0 - self.mech(f);
        }
        if let Some(f) = name.strip_prefix("flag:") {
            return self.is(f) as u8 as f32;
        }
        if let Some(d) = name.strip_prefix("door:") {
            return self.s.doors.get(d).map_or(0.0, |d| d.at);
        }
        self.s.mechs.get(name).map_or(0.0, |m| m.at)
    }
    pub fn set_mech(&mut self, name: &str, at: f32) {
        self.s.mechs.insert(name.to_string(), Mech { at, to: at, speed: 1.0, pinned: false, strain: 0.0 });
    }
    pub fn lamp(&self, group: &str) -> f32 {
        if group.is_empty() { 1.0 } else { self.s.mechs.get(&format!("light:{group}")).map_or(1.0, |m| m.at) }
    }
    pub fn lights(&mut self, group: &str, to: f32, secs: f32) {
        let n = format!("light:{group}");
        self.s.mechs.entry(n.clone()).or_insert(Mech { at: 1.0, to: 1.0, speed: 1.0, pinned: false, strain: 0.0 });
        self.drive(&n, to, 1.0 / secs.max(0.02));
    }

    pub fn open_door(&mut self, id: &str) {
        let at = self.level.doors.iter().find(|d| d.id == id).map(|d| (d.at, d.kind));
        let d = self.s.doors.entry(id.to_string()).or_default();
        if !d.open {
            d.open = true;
            if let Some((at, kind)) = at {
                use crate::level::DoorKind::*;
                self.sound(
                    match kind {
                        Pressure => "door_pressure_open",
                        Hinge => "door_hinge_open",
                        _ => "door_slide_open",
                    },
                    at + Vec3::Y,
                );
            }
        }
    }
    pub fn shut_door(&mut self, id: &str) {
        self.s.doors.entry(id.to_string()).or_default().open = false;
    }
    pub fn lock(&mut self, id: &str, locked: bool) {
        self.s.doors.entry(id.to_string()).or_default().locked = locked;
    }
    pub fn point(&mut self, id: &str, on: bool) {
        self.s.points.insert(id.to_string(), on);
    }
    pub fn board(&mut self, id: &str, text: &str) {
        if self.s.boards.get(id).map(String::as_str) != Some(text) {
            self.s.boards.insert(id.to_string(), text.to_string());
            let at = self.level.boards.iter().find(|b| b.id == id).map(|b| b.at);
            if let Some(at) = at {
                self.sound("flap_settle", at);
            }
        }
    }
    pub fn task(&mut self, text: &str, hints: &[&str]) {
        if self.s.task.text != text {
            let hints = hints.iter().map(|h| h.to_string()).collect();
            self.s.task = Task { text: text.into(), hints, shown: 0, since: self.s.tick };
            self.progress();
        }
    }
    pub fn progress(&mut self) {
        self.s.idle = 0;
    }
    pub fn checkpoint(&mut self, name: &str) {
        self.emit(Event::Checkpoint(name.into()));
    }
    pub fn pin(&mut self, point: &str, pos: Vec3, dir: Vec3) {
        if !self.pinned(point) {
            self.s.pins.push(Pin { point: point.into(), pos, dir });
            self.sound("bolt_pin", pos);
        }
    }
    /// Take a pin back; the bolt is kept.
    pub fn pull_pin(&mut self, k: usize) {
        if k < self.s.pins.len() {
            let p = self.s.pins.remove(k);
            if self.s.kit.add(crate::Kind::Bolt, 1) > 0 {
                self.drop_at(crate::Kind::Bolt, 1, self.s.player.pos);
            }
            self.sound("spool_reel", p.pos);
            self.used.insert(format!("unpinned:{}", p.point));
        }
    }

    /// Where a prop is now, with whatever moves it.
    pub fn prop_matrix(&self, p: &Prop) -> Mat4 {
        if let Some(m) = self.carried.get(&p.id) {
            return *m;
        }
        let rot = Quat::from_euler(EulerRot::YXZ, p.yaw.to_radians(), p.pitch.to_radians(), p.roll.to_radians());
        let base = Mat4::from_rotation_translation(rot, p.at);
        p.moves.iter().filter(|m| m.node.is_empty()).fold(base, |b, m| b * self.move_matrix(m))
    }
    pub fn move_matrix(&self, m: &Move) -> Mat4 {
        let k = self.mech(&m.by);
        let t = m.turn * k;
        let r = Quat::from_euler(EulerRot::YXZ, t.y.to_radians(), t.x.to_radians(), t.z.to_radians());
        Mat4::from_rotation_translation(r, m.shift * k)
    }

    pub(crate) fn step_mechs(&mut self) {
        let mut stopped: Vec<String> = self
            .level
            .points
            .iter()
            .filter(|p| !p.holds.is_empty() && self.pinned(&p.id))
            .map(|p| p.holds.clone())
            .collect();
        stopped.extend(self.s.pins.iter().map(|p| p.point.clone()));
        for (name, m) in &mut self.s.mechs {
            m.pinned = stopped.contains(name);
            if m.pinned {
                m.strain = if (m.to - m.at).abs() > 1e-4 { m.strain + DT } else { 0.0 };
                continue;
            }
            m.strain = 0.0;
            m.at += (m.to - m.at).clamp(-m.speed * DT, m.speed * DT);
        }
        let near = self.s.player.pos;
        let mut shut = Vec::new();
        for d in &self.level.doors {
            let s = self
                .s
                .doors
                .entry(d.id.clone())
                .or_insert(crate::state::Door { locked: d.locked, ..Default::default() });
            if d.auto && !s.locked {
                let away = (near - d.at).length();
                let someone = away < 2.4 || self.s.actors.values().any(|a| a.shown && (a.pos - d.at).length() < 2.0);
                if someone && !s.open {
                    s.open = true;
                    shut.push((d.at, true));
                } else if !someone && s.open && away > 3.2 {
                    s.open = false;
                    shut.push((d.at, false));
                }
            }
            let rate = if d.kind == crate::level::DoorKind::Slide { 2.4 } else { 1.5 };
            // Never close on the player.
            let blocked = !s.open && s.at > 0.3 && (near - d.at).length() < d.w * 0.5 + 0.45;
            if !blocked {
                s.at = (s.at + if s.open { DT * rate } else { -DT * rate }).clamp(0.0, 1.0);
            }
            self.phys.set_door(&d.id, s.at < 0.6);
        }
        for (at, open) in shut {
            self.sound(if open { "door_slide_open" } else { "door_slide_close" }, at + Vec3::Y);
        }
        let level = self.level.clone();
        for p in level.props.iter().filter(|p| p.solid.is_some() && !p.id.is_empty()) {
            let on = p.when.is_empty() || self.mech(&p.when) > 0.5;
            let m = self.prop_matrix(p);
            self.phys.move_prop(&p.id, m, on);
            let here = m.w_axis.truncate();
            let (from, was) = *self.moving.entry(p.id.clone()).or_insert((here, here));
            if (here - was).length() > 1e-4 {
                self.moving.insert(p.id.clone(), (from, here));
            } else if (here - from).length() > 0.5 {
                self.moving.insert(p.id.clone(), (here, here));
                for d in &level.doors {
                    self.phys.set_door(&d.id, false);
                }
                self.phys.refresh();
                self.nav.fill(&level, &self.phys, crate::player::RADIUS, from.min(here) - 3.0, from.max(here) + 3.0);
            }
        }
    }
}
