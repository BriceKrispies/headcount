//! Moving, breathing, using things.

use crate::DT;
use crate::input::Input;
use crate::kit::{Kind, Weapon};
use crate::level::PointKind;
use crate::physics::Tag;
use crate::sim::{Event, Sim};
use crate::state::Action;
use glam::Vec3;

/// How near the middle of another person one can stand.
const ROOM: f32 = 0.8;
pub const RADIUS: f32 = 0.3;
/// How far a hand reaches from the eye.
pub const REACH: f32 = 2.1;

/// What the use key would do now.
#[derive(Clone, Debug, PartialEq)]
pub enum Focus {
    Point(String),
    Door(String),
    Pickup(String),
    Drop(u32),
    Pin(usize),
    Tag,
}

impl Sim {
    pub(crate) fn step_player(&mut self, i: &Input) {
        self.look(i);
        self.walk(i);
        self.breathe();
        self.touch(i);
        let p = &mut self.s.player;
        p.hurt = (p.hurt - DT * 0.8).max(0.0);
        p.kick = p.kick.map(|k| k * 0.86);
    }

    fn look(&mut self, i: &Input) {
        let p = &mut self.s.player;
        if let Some(ahead) = p.viewer {
            // Slow and heavy on its pivot, and it only turns so far.
            let tau = std::f32::consts::TAU;
            let off = (p.yaw - ahead + tau * 1.5).rem_euclid(tau) - tau * 0.5;
            p.yaw = (ahead + (off + i.turn[0] * 0.3).clamp(-0.72, 0.72)).rem_euclid(tau);
            p.pitch = (p.pitch + i.turn[1] * 0.3).clamp(-0.35, 0.6);
            // Let go near a window, it settles on it by its own weight.
            if i.turn[0].abs() + i.turn[1].abs() < 0.0015 {
                let eye = p.eye();
                let near = self.level.paths.iter().filter(|(name, _)| name.starts_with("look_")).map(|(_, at)| {
                    let d = (at[0] - eye).normalize_or(Vec3::NEG_Z);
                    let yaw = (-d.x).atan2(-d.z) - p.yaw;
                    let yaw = (yaw + tau * 1.5).rem_euclid(tau) - tau * 0.5;
                    glam::Vec2::new(yaw, d.y.asin() - p.pitch)
                });
                if let Some(off) = near.min_by(|a, b| a.length().total_cmp(&b.length())).filter(|o| o.length() < 0.3) {
                    p.yaw = (p.yaw + off.x * 0.05).rem_euclid(tau);
                    p.pitch += off.y * 0.05;
                }
            }
            return;
        }
        p.yaw = (p.yaw + i.turn[0]).rem_euclid(std::f32::consts::TAU);
        p.pitch = (p.pitch + i.turn[1]).clamp(-1.5, 1.5);
    }

    /// People take up room: nobody is walked into, and whoever is too close is stepped back from.
    fn past_people(&self, at: Vec3, mut vel: Vec3) -> Vec3 {
        for a in self.s.actors.values().filter(|a| a.shown && (a.pos.y - at.y).abs() < 1.2) {
            let away = Vec3::new(at.x - a.pos.x, 0.0, at.z - a.pos.z);
            let far = away.length();
            if (0.01..ROOM).contains(&far) {
                let n = away / far;
                let least = ((ROOM - far) * 4.0).min(1.2);
                vel += n * (least - vel.dot(n)).max(0.0);
            }
        }
        vel
    }

    fn walk(&mut self, i: &Input) {
        let p = self.s.player.clone();
        let want_low = i.crouch || !self.phys.fits(p.pos, 1.72, RADIUS) && p.stand < 0.9;
        let stand = (p.stand + if want_low { -DT * 5.5 } else { DT * 4.5 }).clamp(0.0, 1.0);
        let height = 1.12 + 0.62 * stand;
        // Leaning stops short of a wall.
        let mut lean = i.lean.clamp(-1.0, 1.0);
        let head = p.pos + Vec3::Y * (0.98 + 0.66 * p.stand);
        if lean != 0.0 {
            if let Some(h) = self.phys.ray(head, p.right() * lean, 0.62) {
                lean *= ((h.dist - 0.2) / 0.42).clamp(0.0, 1.0);
            }
        }
        let lean = p.lean + (lean - p.lean) * 0.18;
        let mut w = glam::Vec2::from(i.walk).clamp_length_max(1.0);
        if p.held || p.viewer.is_some() {
            w = glam::Vec2::ZERO;
        }
        let running =
            i.sprint && w.y > 0.3 && stand > 0.6 && !i.aim && !matches!(p.action, Action::Reload | Action::Cut);
        let mut speed = if running { 5.1 } else { 3.05 };
        speed *= 0.55 + 0.45 * stand;
        if i.aim {
            speed *= 0.62;
        }
        if !p.carrying.is_empty() {
            speed *= 0.8;
        }
        if w.y < 0.0 {
            speed *= 0.8;
        }
        let fwd = Vec3::new(-p.yaw.sin(), 0.0, -p.yaw.cos());
        let goal = (fwd * w.y + p.right() * w.x) * speed;
        let flat = Vec3::new(p.vel.x, 0.0, p.vel.z);
        let rate = if goal.length_squared() > flat.length_squared() { 11.0 } else { 14.0 };
        let flat = flat + (goal - flat) * (1.0 - (-rate * DT).exp());
        let fall = if p.grounded { -0.6 } else { (p.vel.y - 18.0 * DT).max(-30.0) };
        let flat = self.past_people(p.pos, flat);
        let by = Vec3::new(flat.x, fall, flat.z) * DT;
        let (pos, grounded) = self.phys.walk(p.pos, height, RADIUS, by);
        let moved = (pos - p.pos) / DT;
        let landed = grounded && !p.grounded && p.vel.y < -4.0;
        let went = Vec3::new(moved.x, 0.0, moved.z).length();
        let q = &mut self.s.player;
        (q.pos, q.grounded, q.stand, q.lean) = (pos, grounded, stand, lean);
        // Something in the way takes the speed over a few steps, not in one: a single short step is not a wall.
        let kept = flat.lerp(Vec3::new(moved.x, 0.0, moved.z), 0.35).clamp_length_max(8.0);
        q.vel = Vec3::new(kept.x, if grounded { 0.0 } else { fall }, kept.z);
        let aim = if i.aim && q.weapon.is_some() && !running { 1.0 } else { 0.0 };
        q.aim += (aim - q.aim) * 0.2;
        let before = q.stride;
        if grounded {
            q.stride += went * DT / if running { 1.75 } else { 1.35 };
        }
        if q.stride.floor() > before.floor() {
            let loud = if running { 1.0 } else { 0.55 } * (0.35 + 0.65 * stand);
            let surface = self.phys.ground(pos);
            let known = ["rubber", "metal", "carpet", "tile", "grate", "wet"];
            let s = if known.contains(&surface.as_str()) { surface } else { "metal".into() };
            self.emit(Event::Sound { name: format!("step_{s}"), at: pos, gain: loud });
            self.noise(pos, loud * if s == "carpet" { 2.5 } else { 6.0 });
        }
        if landed {
            self.sound("land", pos);
            self.noise(pos, 7.0);
            let v = -p.vel.y;
            if v > 9.0 {
                self.hurt((v - 9.0) * 9.0, "a fall");
            }
        }
    }

    /// Whether the air where the player stands has gone.
    pub fn airless(&self) -> bool {
        self.air_loss() > 0.0
    }

    /// What the air here costs, in hundredths of a tank a second. A room open to space takes far more than one that only
    /// lost its air long ago.
    fn air_loss(&self) -> f32 {
        let Some(r) = self.level.room_at(self.s.player.pos + Vec3::Y) else { return 0.0 };
        match self.s.counts.get(&format!("air:{}", r.id)) {
            Some(v) if *v < 0.5 => 4.4,
            None if !r.air => 1.15,
            _ => 0.0,
        }
    }

    fn breathe(&mut self) {
        let loss = self.air_loss();
        let out = loss > 0.0;
        let p = &mut self.s.player;
        let was = p.air;
        p.air = (p.air + if out { -DT * loss } else { DT * 9.0 }).clamp(0.0, 100.0);
        if out && p.air <= 0.0 {
            self.hurt(DT * 9.0, "no air");
        }
        if out && was > 25.0 && self.s.player.air <= 25.0 {
            self.emit(Event::Cue("air_low".into()));
        }
    }

    pub fn hurt(&mut self, amount: f32, by: &str) {
        if self.s.dead.is_some() || amount <= 0.0 {
            return;
        }
        let p = &mut self.s.player;
        p.hp -= amount;
        p.hurt = (p.hurt + amount * 0.03).min(1.0);
        let gone = p.hp <= 0.0;
        self.s.tally("damage", amount);
        if amount > 2.0 {
            self.emit(Event::Hurt(amount));
        }
        if gone {
            self.s.player.hp = 0.0;
            self.s.dead = Some(by.to_string());
            self.s.tally("deaths", 1.0);
            self.emit(Event::Died(by.to_string()));
        }
    }

    /// Where a point is now, following the prop it rides on.
    pub fn point_pos(&self, id: &str) -> Option<Vec3> {
        let p = self.level.point(id)?;
        if p.on.is_empty() {
            return Some(p.at);
        }
        let q = self.level.prop(&p.on)?;
        let rest = glam::Mat4::from_rotation_translation(crate::level::yaw_quat(q.yaw), q.at);
        Some((self.prop_matrix(q) * rest.inverse()).transform_point3(p.at))
    }
    pub fn point_on(&self, id: &str) -> bool {
        match (self.s.points.get(id), self.level.point(id)) {
            (Some(on), _) => *on,
            (None, Some(p)) => !p.off,
            _ => false,
        }
    }

    /// The thing under the crosshair within reach.
    pub fn find_focus(&self) -> Option<Focus> {
        let p = &self.s.player;
        if p.held || p.viewer.is_some() {
            return None;
        }
        let (eye, dir) = (p.eye(), p.forward());
        let mut best: Option<(f32, Focus)> = None;
        let wall = self.phys.ray(eye, dir, REACH + 0.6).map_or(REACH + 0.6, |h| h.dist);
        let mut offer = |at: Vec3, r: f32, f: Focus| {
            let d = at - eye;
            let along = d.dot(dir);
            if along < -0.1 || d.length() > REACH + r * 0.5 || along > wall + r + 0.35 {
                return;
            }
            let off = (d - dir * along).length();
            // A little help: things further from the crosshair still count when they are close.
            let slack = r.max(0.16) + 0.05 * along.max(0.0);
            if off <= slack {
                let score = off / slack + d.length() * 0.15;
                if best.as_ref().is_none_or(|b| score < b.0) {
                    best = Some((score, f));
                }
            }
        };
        for q in self.level.points.iter().filter(|q| q.kind == PointKind::Use && self.point_on(&q.id)) {
            if let Some(at) = self.point_pos(&q.id) {
                offer(at, q.r, Focus::Point(q.id.clone()));
            }
        }
        for q in self.level.pickups.iter().filter(|q| self.pickup_here(q)) {
            offer(q.at + Vec3::Y * 0.05, 0.2, Focus::Pickup(q.id.clone()));
        }
        for q in &self.s.drops {
            offer(q.pos + Vec3::Y * 0.05, 0.2, Focus::Drop(q.id));
        }
        for (k, q) in self.s.pins.iter().enumerate().filter(|p| !p.1.point.starts_with(crate::tools::FAR)) {
            offer(q.pos, 0.14, Focus::Pin(k));
        }
        for d in self.level.doors.iter().filter(|d| !d.auto) {
            let s = self.s.doors.get(&d.id).copied().unwrap_or_default();
            if s.at < 0.05 {
                offer(d.at + Vec3::Y * 1.1, 0.55, Focus::Door(d.id.clone()));
            }
        }
        best.map(|b| b.1)
    }

    pub fn pickup_here(&self, q: &crate::level::PickupDef) -> bool {
        !self.s.taken.contains(&q.id) && (q.when.is_empty() || self.is(&q.when))
    }

    /// Words for the present focus.
    pub fn prompt(&self) -> Option<String> {
        Some(match self.focus.as_ref()? {
            Focus::Point(id) => self.level.point(id)?.prompt.clone(),
            Focus::Door(id) => {
                if self.s.doors.get(id).is_some_and(|d| d.locked) {
                    "Try door".into()
                } else {
                    "Open".into()
                }
            }
            Focus::Pickup(id) => {
                let q = self.level.pickups.iter().find(|q| q.id == *id)?;
                match q.item.split_once(':') {
                    Some(("recording", _)) => "Take recording".into(),
                    Some(("note", _)) => "Read".into(),
                    _ => format!("Take {}", item_name(&q.item, q.count)),
                }
            }
            Focus::Drop(id) => {
                let d = self.s.drops.iter().find(|d| d.id == *id)?;
                format!("Take {}", d.kind.name().to_lowercase())
            }
            Focus::Pin(_) => "Pull out pin".into(),
            Focus::Tag => "Tear off tag".into(),
        })
    }

    fn touch(&mut self, i: &Input) {
        if self.s.player.viewer.is_some() {
            // The key again, or walking off, leaves the eyepieces.
            let away = i.walk != [0.0; 2] && self.last.walk == [0.0; 2];
            if away || i.use_key && !self.last.use_key {
                (self.s.player.viewer, self.s.player.pitch) = (None, 0.0);
                self.sound("case_latch", self.s.player.eye());
            }
            self.focus = None;
            return;
        }
        self.focus = self.find_focus();
        // A tag on the back is torn off by holding the key, wherever the player looks.
        // Only a thing to be worked comes before it, and nothing once the tearing has begun.
        let tearing = self.s.player.action == Action::Tear && i.use_key;
        if self.s.player.tagged && !self.s.player.held && (tearing || !matches!(self.focus, Some(Focus::Point(_)))) {
            self.focus = Some(Focus::Tag);
        }
        if self.s.player.action == Action::Tear && self.focus != Some(Focus::Tag) {
            (self.s.player.action, self.s.player.tear) = (Action::Idle, 0.0);
        }
        let pressed = i.use_key && !self.last.use_key;
        if self.focus == Some(Focus::Tag) {
            let p = &mut self.s.player;
            if i.use_key {
                if p.tear == 0.0 {
                    p.action = Action::Tear;
                    p.t = 0;
                }
                p.tear += DT / 1.5;
                if p.tear >= 1.0 {
                    (p.tagged, p.tear, p.action) = (false, 0.0, Action::Idle);
                    let at = p.pos;
                    self.sound("tag_tear", at);
                    self.set("tore_tag");
                }
            } else {
                p.tear = 0.0;
                if p.action == Action::Tear {
                    p.action = Action::Idle;
                }
            }
            return;
        }
        // Points that ask for the key to be held.
        if let Some(Focus::Point(id)) = self.focus.clone() {
            let secs = self.level.point(&id).map_or(0.0, |p| p.secs);
            if secs > 0.0 {
                let k = if i.use_key { (self.hold.1 + DT / secs).min(1.0) } else { 0.0 };
                let same = self.hold.0 == id;
                self.hold = (id.clone(), if same { k } else { 0.0 });
                if same && k >= 1.0 {
                    self.hold.1 = 0.0;
                    self.use_point(id);
                }
                return;
            }
        }
        self.hold = (String::new(), 0.0);
        if !pressed {
            return;
        }
        match self.focus.clone() {
            Some(Focus::Point(id)) => self.use_point(id),
            Some(Focus::Door(id)) => self.try_door(&id),
            Some(Focus::Pickup(id)) => self.take_pickup(&id),
            Some(Focus::Drop(id)) => {
                if let Some(k) = self.s.drops.iter().position(|d| d.id == id) {
                    let d = self.s.drops[k].clone();
                    let left = self.s.kit.add(d.kind, d.count);
                    if left == 0 {
                        self.s.drops.remove(k);
                    } else {
                        self.s.drops[k].count = left;
                        self.emit(Event::Cue("full".into()));
                    }
                    self.sound("pickup", d.pos);
                }
            }
            Some(Focus::Pin(k)) => self.pull_pin(k),
            _ => {}
        }
    }

    fn use_point(&mut self, id: String) {
        self.s.tally("uses", 1.0);
        self.used.insert(id.clone());
        if self.s.player.action == Action::Idle {
            let give = id.starts_with("give") || id == "spur_case";
            (self.s.player.action, self.s.player.t) = (if give { Action::Give } else { Action::Lever }, 0);
        }
        if id.starts_with("supply") {
            self.supply();
        }
        if id.starts_with("air_station") {
            self.s.player.air = 100.0;
            let at = self.s.player.pos;
            self.sound("air_equalise", at);
        }
    }

    /// A cabinet gives just enough for another attempt.
    fn supply(&mut self) {
        let bolts = self.s.kit.count(Kind::Bolt) + self.s.kit.loaded[0];
        let flares = self.s.kit.count(Kind::Flare) + self.s.kit.loaded[1];
        let mut gave = false;
        for (kind, have, want, tool) in
            [(Kind::Bolt, bolts, 4, Weapon::Driver), (Kind::Flare, flares, 2, Weapon::Flare)]
        {
            if have < want && self.s.kit.has(tool.kind()) {
                let left = self.s.kit.add(kind, want - have);
                gave |= left < want - have;
            }
        }
        let at = self.s.player.pos;
        self.sound(if gave { "pickup" } else { "door_locked" }, at);
        self.emit(Event::Cue(if gave { "supplied" } else { "supply_empty" }.into()));
    }

    pub fn try_door(&mut self, id: &str) {
        let Some(def) = self.level.doors.iter().find(|d| d.id == id).cloned() else { return };
        let d = self.s.doors.entry(id.to_string()).or_default();
        if d.locked {
            self.sound("door_locked", def.at);
            self.used.insert(format!("tried:{id}"));
            let why = if self.is(&format!("{}_waits", def.id)) {
                "Held shut while the rail is running."
            } else if def.why.is_empty() {
                "Locked."
            } else {
                &def.why
            };
            self.emit(Event::Cue(format!("locked:{why}")));
            if !def.refuse.is_empty() {
                self.host(&def.refuse, 20.0);
            }
        } else {
            self.open_door(id);
        }
    }

    fn take_pickup(&mut self, id: &str) {
        let Some(q) = self.level.pickups.iter().find(|q| q.id == id).cloned() else { return };
        let at = q.at;
        if let Some((what, name)) = q.item.split_once(':') {
            let list = if what == "recording" { &mut self.s.recordings } else { &mut self.s.notes };
            if !list.contains(&name.to_string()) {
                list.push(name.to_string());
            }
            self.s.taken.insert(q.id.clone());
            self.sound(if what == "recording" { "pickup" } else { "paper" }, at);
            self.emit(Event::Found { what: what.into(), name: name.into() });
        } else {
            let Some(kind) = kind_named(&q.item) else { return };
            // The recorder of what is left behind: a full kit keeps the rest on the floor.
            let left = self.s.kit.add(kind, q.count);
            if left == q.count {
                self.emit(Event::Cue("full".into()));
                return;
            }
            self.s.taken.insert(q.id.clone());
            if left > 0 {
                self.drop_at(kind, left, at);
            }
            self.sound("pickup", at);
            if let Some(w) = kind.weapon() {
                if w == Weapon::Flare {
                    self.s.kit.loaded[1] = 1;
                }
                self.want_weapon(Some(w));
            }
            // Nobody picks up a tool and leaves it empty.
            if self.s.kit.has(Kind::BoltDriver) && self.s.kit.loaded[0] == 0 {
                self.s.kit.reload(Weapon::Driver, 6);
            }
            self.emit(Event::Got(kind, q.count - left));
        }
        self.used.insert(format!("took:{id}"));
        self.progress();
    }

    pub(crate) fn drop_at(&mut self, kind: Kind, count: u32, near: Vec3) {
        let id = self.fresh_id();
        let pos = self.phys.ray(near + Vec3::Y * 0.4, Vec3::NEG_Y, 6.0).map_or(near, |h| h.at);
        self.s.drops.push(crate::state::Drop { id, kind, count, pos });
    }

    /// Anything solid the player is looking at, for the renderer's sake.
    pub fn aim_hit(&self, max: f32) -> Option<(Vec3, Tag)> {
        let p = &self.s.player;
        self.phys.ray(p.eye(), p.forward(), max).map(|h| (h.at, h.tag))
    }
}

pub fn kind_named(s: &str) -> Option<Kind> {
    serde_json::from_value(serde_json::Value::String(s.to_string())).ok()
}

fn item_name(item: &str, count: u32) -> String {
    let n = kind_named(item).map_or(item.to_string(), |k| k.name().to_lowercase());
    if count > 1 {
        format!("{count} {n}")
    } else {
        n.trim_end_matches("bolts").to_string() + if n == "bolts" { "bolt" } else { "" }
    }
}
