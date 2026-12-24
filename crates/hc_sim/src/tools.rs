//! The three tools in the hand, what they send out, and the open field kit.

use crate::DT;
use crate::input::{Input, KitOp};
use crate::kit::{Denied, Kind, Weapon};
use crate::level::PointKind;
use crate::physics::Tag;
use crate::sim::{Event, Sim};
use crate::state::{Action, Flare};
use glam::Vec3;

const RAISE: u32 = 20;
const LOWER: u32 = 14;
const BOLT_CYCLE: u32 = 30;
const FLARE_CYCLE: u32 = 24;
const RELOAD: [(u32, u32); 3] = [(112, 74), (84, 56), (0, 0)];
/// Seconds of cutting from a full cell, and to refill it.
const CELL: f32 = 6.0;
const RECHARGE: f32 = 5.0;

/// Pins that were there before Jo, out of a hand's reach: only a spool aimed at them winds them back.
pub const FAR: &str = "far:";

impl Sim {
    pub fn want_weapon(&mut self, w: Option<Weapon>) {
        let p = &mut self.s.player;
        if p.weapon == w && !matches!(p.action, Action::Lower(_)) {
            return;
        }
        p.t = 0;
        p.action = if p.weapon.is_some() { Action::Lower(w) } else { Action::Raise(w) };
        if p.weapon.is_none() {
            p.weapon = w;
        }
    }

    pub(crate) fn step_tools(&mut self, i: &Input) {
        let press = |now: bool, was: bool| now && !was;
        let last = self.last.clone();
        if let Some(n) = i.weapon.filter(|n| last.weapon != Some(*n)) {
            if let Some(w) = Weapon::ALL.get(n as usize) {
                if self.s.kit.has(w.kind()) {
                    let same = self.s.player.weapon == Some(*w);
                    self.want_weapon(if same { None } else { Some(*w) });
                }
            }
        }
        // A press made a moment too early counts as soon as the hands are free.
        for (k, now) in
            [press(i.fire, last.fire), press(i.reload, last.reload), press(i.tool, last.tool)].into_iter().enumerate()
        {
            let w = &mut self.s.player.want[k];
            // While the hands are on something else the press waits for them.
            let busy =
                matches!(self.s.player.action, Action::Lever | Action::Give | Action::Raise(_) | Action::Lower(_));
            *w = if now { 14 } else { w.saturating_sub(!busy as u8) };
        }
        let want = self.s.player.want.map(|w| w > 0);
        self.s.player.t += 1;
        let (t, act, weapon) = (self.s.player.t, self.s.player.action, self.s.player.weapon);
        let done = |s: &mut Sim| {
            s.s.player.action = Action::Idle;
            s.s.player.t = 0;
        };
        // The cell fills whenever it is not being spent.
        let long = self.s.kit.is_fitted(Kind::InsulatedGrip);
        let cutting = act == Action::Cut && i.fire;
        if !cutting {
            let p = &mut self.s.player;
            p.cell = (p.cell + DT * 100.0 / RECHARGE).min(100.0);
            if p.overheated && p.cell > 45.0 {
                p.overheated = false;
            }
        }
        match act {
            Action::Lower(next) => {
                if t >= LOWER {
                    self.s.player.weapon = next;
                    self.s.player.action = Action::Raise(next);
                    self.s.player.t = 0;
                }
                return;
            }
            Action::Raise(_) => {
                if t >= RAISE {
                    done(self);
                }
                return;
            }
            Action::Fire => {
                let n = if weapon == Some(Weapon::Driver) { BOLT_CYCLE } else { FLARE_CYCLE };
                if t >= n {
                    done(self);
                }
                return;
            }
            Action::Reload => {
                let w = weapon.unwrap_or(Weapon::Driver);
                let (len, give) = RELOAD[w as usize];
                if t == give {
                    self.s.kit.reload(w, 99);
                }
                if t >= len {
                    done(self);
                } else if want[0] && t != give && self.s.kit.loaded[w as usize] > 0 {
                    done(self); // break off to shoot what is loaded
                } else {
                    return;
                }
            }
            Action::Heal | Action::Give | Action::Lever => {
                let len = match act {
                    Action::Heal => 110,
                    Action::Give => 70,
                    _ => 44,
                };
                if act == Action::Heal && t == 70 && self.s.kit.take(Kind::Medkit, 1) == 1 {
                    self.s.player.hp = (self.s.player.hp + 50.0).min(100.0);
                    self.emit(Event::Cue("healed".into()));
                }
                if t >= len {
                    done(self);
                }
                return;
            }
            Action::Inspect => {
                if t > 150 || i.fire || i.reload {
                    done(self);
                }
                return;
            }
            Action::Tear => return,
            Action::Bridge => {
                if !i.tool || t > 90 {
                    done(self);
                }
                return;
            }
            Action::Idle | Action::Cut => {}
        }
        let Some(w) = weapon else { return };
        if self.s.player.viewer.is_some() {
            return;
        }
        if self.s.player.held {
            // Held fast: only a point-blank shot is possible.
            if !(w == Weapon::Driver && want[0]) {
                return;
            }
        }
        if press(i.inspect, last.inspect) && act == Action::Idle {
            (self.s.player.action, self.s.player.t) = (Action::Inspect, 0);
            return;
        }
        let loaded = self.s.kit.loaded[w as usize];
        if want[1] && w.ammo().is_some_and(|a| self.s.kit.count(a) > 0) && loaded < w.magazine() {
            self.s.player.want = [0; 3];
            (self.s.player.action, self.s.player.t) = (Action::Reload, 0);
            let at = self.s.player.pos;
            self.sound(if w == Weapon::Driver { "bolt_mag_out" } else { "flare_open" }, at);
            return;
        }
        if want[0] || want[2] {
            self.s.player.want = [0; 3];
        }
        match w {
            Weapon::Driver => {
                if want[0] {
                    if loaded == 0 { self.dry(w) } else { self.shoot_bolt() }
                } else if want[2] {
                    self.recall();
                }
            }
            Weapon::Flare => {
                if want[0] {
                    if loaded == 0 { self.dry(w) } else { self.shoot_flare(22.0) }
                } else if want[2] && loaded > 0 {
                    self.shoot_flare(4.0); // dropped at the feet
                }
            }
            Weapon::Cutter => {
                if i.fire && !self.s.player.overheated {
                    if act != Action::Cut {
                        (self.s.player.action, self.s.player.t) = (Action::Cut, 0);
                    }
                    self.cut(if long { CELL * 2.0 } else { CELL });
                } else {
                    if act == Action::Cut {
                        done(self);
                    }
                    if want[2] {
                        self.bridge();
                    }
                }
            }
        }
    }

    fn dry(&mut self, w: Weapon) {
        let at = self.s.player.eye();
        self.sound(if w == Weapon::Flare { "flare_dry" } else { "bolt_dry" }, at);
        if self.s.kit.count(w.ammo().unwrap_or(Kind::Bolt)) > 0 {
            (self.s.player.action, self.s.player.t) = (Action::Reload, 0);
            self.sound(if w == Weapon::Driver { "bolt_mag_out" } else { "flare_open" }, at);
        } else {
            self.emit(Event::Cue(if w == Weapon::Driver { "no_bolts" } else { "no_flares" }.into()));
        }
    }

    /// The nearest target a ray passes, before any wall.
    fn target_on(&self, from: Vec3, dir: Vec3, max: f32, kinds: &[PointKind]) -> Option<(String, Vec3, PointKind)> {
        let wall = self.phys.ray(from, dir, max).map_or(max, |h| h.dist);
        let mut best: Option<(f32, (String, Vec3, PointKind))> = None;
        let mut offer = |id: &str, at: Vec3, r: f32, kind: PointKind| {
            let along = (at - from).dot(dir);
            // A marked joint may sit slightly inside the thing it belongs to.
            if !kinds.contains(&kind) || along < 0.0 || along > max || along > wall + r + 0.25 {
                return;
            }
            let off = (at - from - dir * along).length();
            if off < r + along * 0.006 && best.as_ref().is_none_or(|b| off / r < b.0) {
                best = Some((off / r, (id.to_string(), at, kind)));
            }
        };
        for p in self.level.points.iter().filter(|p| self.point_on(&p.id)) {
            if let Some(at) = self.point_pos(&p.id) {
                offer(&p.id, at, p.r, p.kind);
            }
        }
        for t in &self.targets {
            offer(&t.id, t.at, t.r, t.kind);
        }
        best.map(|b| b.1)
    }

    fn shoot_bolt(&mut self) {
        let (eye, dir) = (self.s.player.eye(), self.s.player.forward());
        self.s.kit.loaded[0] -= 1;
        let p = &mut self.s.player;
        (p.action, p.t, p.kick) = (Action::Fire, 0, [0.0, 0.035]);
        self.s.tally("bolts", 1.0);
        self.emit(Event::Shot(Weapon::Driver));
        self.sound("bolt_fire", eye);
        self.noise(eye, 16.0);
        let head = self.s.kit.is_fitted(Kind::LockingHead);
        let found = self.target_on(eye, dir, 60.0, &[PointKind::Pin, PointKind::Shoot]);
        let wall = self.phys.ray(eye, dir, 60.0);
        match found {
            Some((id, at, kind)) => {
                self.hits.push((id.clone(), Weapon::Driver));
                self.emit(Event::Impact {
                    at,
                    normal: -dir,
                    what: if kind == PointKind::Pin { "metal" } else { "struck" }.into(),
                });
                if kind == PointKind::Shoot {
                    self.sound("bolt_impact_metal", at);
                }
                if kind == PointKind::Pin {
                    if head {
                        self.pin(&id, at, dir);
                    } else {
                        self.sound("bolt_impact_metal", at);
                        self.emit(Event::Cue("needs_locking_head".into()));
                    }
                }
                self.noise(at, 22.0);
            }
            None => {
                if let Some(h) = wall {
                    let soft = matches!(&h.tag, Tag::Ground(g) if g == "carpet");
                    self.emit(Event::Impact {
                        at: h.at,
                        normal: h.normal,
                        what: if soft { "soft" } else { "metal" }.into(),
                    });
                    self.sound("bolt_impact_metal", h.at);
                    self.noise(h.at, 24.0);
                }
            }
        }
    }

    fn shoot_flare(&mut self, speed: f32) {
        let (eye, dir) = (self.s.player.eye(), self.s.player.forward());
        self.s.kit.loaded[1] -= 1;
        let p = &mut self.s.player;
        (p.action, p.t, p.kick) = (Action::Fire, 0, [0.0, if speed > 10.0 { 0.03 } else { 0.0 }]);
        self.s.tally("flares", 1.0);
        self.emit(Event::Shot(Weapon::Flare));
        self.sound("flare_fire", eye);
        self.noise(eye, 12.0);
        let id = self.fresh_id();
        let left = if self.s.kit.is_fitted(Kind::LongBurn) { 48.0 } else { 12.0 };
        let start = self.phys.ray(eye, dir, 0.5).map_or(eye + dir * 0.4 - Vec3::Y * 0.06, |h| h.at - dir * 0.06);
        self.s.flares.push(Flare {
            id,
            pos: start,
            vel: dir * speed + Vec3::Y * 0.8,
            left,
            rest: false,
            stuck: false,
            on: None,
        });
        if self.s.flares.len() > 5 {
            self.s.flares.remove(0);
        }
    }

    /// The cutter's reach is an arm and a tool.
    fn cut(&mut self, secs: f32) {
        let (eye, dir) = (self.s.player.eye(), self.s.player.forward());
        let p = &mut self.s.player;
        p.cell -= DT * 100.0 / secs;
        if p.cell <= 0.0 {
            (p.cell, p.overheated, p.action, p.t) = (0.0, true, Action::Idle, 0);
            self.sound("cutter_empty", eye);
            self.emit(Event::Cue("overheated".into()));
            return;
        }
        if p.t % 30 == 1 {
            self.noise(eye, 9.0);
        }
        let Some((id, at, _)) = self.target_on(eye, dir, 2.3, &[PointKind::Cut]) else { return };
        let secs = self.level.point(&id).map_or(0.0, |p| p.secs);
        let secs = if secs > 0.0 { secs } else { 1.6 };
        let c = self.s.cuts.entry(id.clone()).or_default();
        if *c >= 1.0 {
            return;
        }
        *c += DT / secs;
        let through = *c >= 1.0;
        self.arcs.push(at);
        if through {
            self.hits.push((id.clone(), Weapon::Cutter));
            self.used.insert(format!("cut:{id}"));
            self.sound("cutter_stop", at);
            self.emit(Event::Impact { at, normal: -dir, what: "arc".into() });
            self.progress();
        }
    }

    fn bridge(&mut self) {
        let (eye, dir) = (self.s.player.eye(), self.s.player.forward());
        let Some((id, at, _)) = self.target_on(eye, dir, 2.3, &[PointKind::Bridge]) else {
            self.sound("ui_deny", eye);
            self.emit(Event::Cue("no_socket".into()));
            return;
        };
        if !self.s.kit.is_fitted(Kind::Bypass) {
            self.sound("ui_deny", at);
            self.emit(Event::Cue("needs_bypass".into()));
            return;
        }
        (self.s.player.action, self.s.player.t) = (Action::Bridge, 0);
        self.hits.push((id.clone(), Weapon::Cutter));
        self.used.insert(format!("bridge:{id}"));
        self.sound("bypass_connect", at);
        self.emit(Event::Impact { at, normal: -dir, what: "arc".into() });
        self.progress();
    }

    /// Wind back the pin the player looks at, or the last one placed.
    fn recall(&mut self) {
        let (eye, dir) = (self.s.player.eye(), self.s.player.forward());
        let own = self.s.pins.iter().any(|p| !p.point.starts_with(FAR));
        // Looking toward a far pin means it, however far off; close by with nothing else to pull, so does any look.
        let far = self.s.pins.iter().filter(|p| p.point.starts_with(FAR)).any(|p| {
            let to = p.pos - eye;
            to.normalize_or(Vec3::Y).dot(dir) > 0.94 && to.length() < 80.0 || !own && to.length() < 9.0
        });
        if !self.s.kit.is_fitted(Kind::ReturnSpool) || self.s.pins.is_empty() {
            self.sound("ui_deny", eye);
            let why = match (far, own) {
                (true, _) => "far_needs_spool",
                (false, true) => "needs_spool",
                _ => "no_pins",
            };
            self.emit(Event::Cue(why.into()));
            return;
        }
        let seen = |p: &crate::state::Pin| {
            let to = p.pos - eye;
            let clear =
                || self.phys.ray(eye, to.normalize_or(Vec3::Y), to.length()).is_none_or(|h| h.dist > to.length() - 0.3);
            to.normalize_or(Vec3::Y).dot(dir) > 0.995 && (!p.point.starts_with(FAR) || clear())
        };
        let looked = self.s.pins.iter().position(seen);
        match looked.or_else(|| self.s.pins.iter().rposition(|p| !far && !p.point.starts_with(FAR))) {
            Some(k) => self.pull_pin(k),
            None => {
                self.sound("ui_deny", eye);
                self.emit(Event::Cue(if far { "far_pin" } else { "no_pins" }.into()));
            }
        }
    }

    pub(crate) fn step_flares(&mut self) {
        let mut flares = std::mem::take(&mut self.s.flares);
        let sticky = self.s.kit.is_fitted(Kind::ImpactCap);
        for f in &mut flares {
            f.left -= DT;
            if let Some((id, off)) = &f.on {
                if let Some(p) = self.level.prop(id) {
                    f.pos = self.prop_matrix(p).transform_point3(*off);
                }
                continue;
            }
            if f.rest {
                // Whatever it lay on may have gone.
                if !f.stuck && f.left % 0.5 < DT && self.phys.ray(f.pos + Vec3::Y * 0.05, Vec3::NEG_Y, 0.25).is_none() {
                    f.rest = false;
                }
                continue;
            }
            f.vel.y -= 9.0 * DT;
            let step = f.vel * DT;
            match self.phys.ray(f.pos, step, step.length() + 0.04) {
                Some(h) => {
                    f.pos = h.at + h.normal * 0.045;
                    if let Tag::Prop(id) = &h.tag {
                        let floor = h.normal.y > 0.7 && f.vel.length() < 9.0;
                        if let Some(p) = self.level.prop(id).filter(|_| sticky || floor) {
                            f.on = Some((id.clone(), self.prop_matrix(p).inverse().transform_point3(f.pos)));
                            f.vel = Vec3::ZERO;
                        }
                        self.hits.push((id.clone(), Weapon::Flare));
                    }
                    if sticky {
                        f.rest = f.on.is_none();
                        f.stuck = f.rest;
                        f.vel = Vec3::ZERO;
                    } else if f.on.is_none() {
                        let n = h.normal;
                        f.vel = (f.vel - n * f.vel.dot(n) * 1.35) * 0.52;
                        if f.vel.length() < 1.1 && n.y > 0.6 {
                            f.rest = true;
                        }
                    }
                    self.emit(Event::Sound { name: "flare_land".into(), at: h.at, gain: 0.6 });
                    self.noise(h.at, 6.0);
                }
                None => f.pos += step,
            }
        }
        flares.retain(|f| f.left > 0.0 && f.pos.y > -200.0);
        self.s.flares = flares;
    }

    /// The hottest burning flare within `r` of a point.
    pub fn heat(&self, at: Vec3, r: f32) -> Option<&Flare> {
        self.s.flares.iter().filter(|f| (f.pos - at).length() < r).max_by(|a, b| a.left.total_cmp(&b.left))
    }

    pub(crate) fn kit_op(&mut self, op: KitOp) {
        let at = self.s.player.eye();
        let r: Result<&str, Denied> = match op {
            KitOp::Shift { id, x, y, turned } => self.s.kit.shift(id, x, y, turned).map(|_| "item_drop"),
            KitOp::Rotate { id } => self.s.kit.rotate(id).map(|_| "item_rotate"),
            KitOp::Use { id } => match self.s.kit.item(id).map(|i| i.kind) {
                Some(Kind::Medkit) if self.s.player.hp < 100.0 => {
                    self.s.kit_open = false;
                    (self.s.player.action, self.s.player.t) = (Action::Heal, 0);
                    Ok("medkit_use")
                }
                Some(Kind::O2Tank) if self.s.player.air < 100.0 => {
                    self.s.player.air = 100.0;
                    self.s.kit.take(Kind::O2Tank, 1);
                    Ok("air_equalise")
                }
                Some(k) if k.weapon().is_some() => {
                    self.want_weapon(k.weapon());
                    Ok("item_pick")
                }
                Some(k) if k.fits().is_some() => self.s.kit.fit(k).map(|_| "mod_fit"),
                _ => Err(Denied::Nothing),
            },
            KitOp::Equip { weapon } => {
                if self.s.kit.has(weapon.kind()) {
                    self.want_weapon(Some(weapon));
                }
                Ok("item_pick")
            }
            KitOp::Fit { part } => self.s.kit.fit(part).map(|_| "mod_fit"),
            KitOp::Strip { weapon, socket } => self.s.kit.strip(weapon, socket.min(1) as usize).map(|_| "mod_remove"),
            KitOp::Unload { weapon } => {
                if self.s.kit.unload(weapon) > 0 {
                    Ok("item_pick")
                } else {
                    Err(Denied::Nothing)
                }
            }
            KitOp::Drop { id } => match self.s.kit.drop(id) {
                Ok((k, n)) => {
                    let near = self.s.player.pos + self.s.player.forward() * Vec3::new(0.7, 0.0, 0.7);
                    self.drop_at(k, n, near);
                    Ok("item_drop")
                }
                Err(e) => Err(e),
            },
            KitOp::Pack => {
                if self.s.kit.pack() {
                    Ok("item_drop")
                } else {
                    Err(Denied::NoRoom)
                }
            }
            KitOp::FromSleeve { index } => match self.s.kit.sleeve.get(index as usize).copied() {
                Some((k, n)) => match self.s.kit.spot(k) {
                    Some((x, y, t)) => {
                        self.s.kit.sleeve.remove(index as usize);
                        self.s.kit.place(k, n, x, y, t).map(|_| "item_drop")
                    }
                    None => Err(Denied::NoRoom),
                },
                None => Err(Denied::Nothing),
            },
        };
        match r {
            Ok(s) => {
                if s == "mod_fit" {
                    self.set("fitted_a_part");
                }
                self.sound(s, at)
            }
            Err(e) => {
                self.sound("ui_deny", at);
                self.emit(Event::Cue(format!("kit_{e:?}")));
            }
        }
    }
}
