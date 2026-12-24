//! People: where they stand, where they are going, what they are doing with their body.

use crate::DT;
use crate::sim::Sim;
use glam::Vec3;
use serde::{Deserialize, Serialize};

/// Clips that play once and their length in seconds; every other clip loops. A test holds this against the model files.
pub const ONCE: [(&str, f32); 12] = [
    ("carousel_lift_case", 3.2),
    ("turn_look", 3.4),
    ("radio_receive", 2.8),
    ("look_up", 4.0),
    ("wave_on", 3.6),
    ("reaction_still", 5.0),
    ("point", 2.8),
    ("pull_release", 3.4),
    ("throw_breaker", 2.2),
    ("wake", 3.4),
    ("wake_glass", 4.0),
    ("look_back", 3.4),
];

pub fn once(clip: &str) -> Option<f32> {
    ONCE.iter().find(|c| c.0 == clip).map(|c| c.1)
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default)]
pub struct Actor {
    pub model: String,
    pub pos: Vec3,
    /// Degrees, 0 faces +Z.
    pub yaw: f32,
    pub clip: String,
    pub clip_t: f32,
    /// The clip before this one, which it is blended from, and where that had got to.
    #[serde(default)]
    pub was: String,
    #[serde(default)]
    pub was_t: f32,
    /// Seconds since the clip changed.
    #[serde(default)]
    pub mix: f32,
    /// A prop carried in the left hand.
    #[serde(default)]
    pub holds: String,
    #[serde(default = "full")]
    pub scale: f32,
    /// What to fall back to when a clip that plays once has ended.
    pub rest: String,
    pub way: Vec<Vec3>,
    pub speed: f32,
    /// Yaw to settle at on arrival.
    pub face: Option<f32>,
    /// Eyes and head follow: `player`, a mark, or nothing.
    pub look: String,
    pub shown: bool,
}

fn full() -> f32 {
    1.0
}

impl Default for Actor {
    fn default() -> Actor {
        Actor::new("", Vec3::ZERO, 0.0)
    }
}

impl Actor {
    pub fn new(model: &str, pos: Vec3, yaw: f32) -> Actor {
        Actor {
            model: model.to_string(),
            pos,
            yaw,
            clip: "idle".into(),
            clip_t: 0.0,
            was: String::new(),
            was_t: 0.0,
            mix: 9.0,
            holds: String::new(),
            scale: 1.0,
            rest: "idle".into(),
            way: vec![],
            speed: 1.2,
            face: None,
            look: String::new(),
            shown: true,
        }
    }
    pub fn play(&mut self, clip: &str) {
        if self.clip != clip {
            self.was = std::mem::replace(&mut self.clip, clip.to_string());
            self.was_t = std::mem::replace(&mut self.clip_t, 0.0);
            self.mix = 0.0;
        }
    }
    pub fn walking(&self) -> bool {
        !self.way.is_empty()
    }
    fn step(&mut self) {
        self.clip_t += DT;
        self.was_t += DT;
        self.mix += DT;
        // What plays once goes back to rest; someone who has woken stays sitting until sent somewhere.
        if once(&self.clip).is_some_and(|l| self.clip_t >= l) && self.clip != "wake" {
            let rest = self.rest.clone();
            self.play(&rest);
        }
        let turn = |yaw: &mut f32, to: f32, rate: f32| {
            let d = (to - *yaw + 540.0).rem_euclid(360.0) - 180.0;
            *yaw += d.clamp(-rate * DT, rate * DT);
        };
        if let Some(&to) = self.way.first() {
            let d = to - self.pos;
            let flat = Vec3::new(d.x, 0.0, d.z);
            let go = self.speed * DT;
            if flat.length() <= go {
                self.pos = to;
                self.way.remove(0);
                if self.way.is_empty() {
                    let rest = self.rest.clone();
                    self.play(&rest);
                }
            } else {
                self.play("walk");
                self.pos += flat.normalize() * go;
                self.pos.y += (d.y).clamp(-go * 1.2, go * 1.2);
                turn(&mut self.yaw, flat.x.atan2(flat.z).to_degrees(), 260.0);
            }
        } else if let Some(f) = self.face {
            turn(&mut self.yaw, f, 95.0);
        }
    }
}

impl Sim {
    pub fn actor(&mut self, id: &str) -> &mut Actor {
        self.s.actors.get_mut(id).unwrap_or_else(|| panic!("no actor '{id}'"))
    }
    /// Put an actor at a mark, making them if needed.
    pub fn place_actor(&mut self, id: &str, model: &str, mark: &str) {
        let (p, yaw) = self.level.mark(mark);
        let a = self.s.actors.entry(id.to_string()).or_insert_with(|| Actor::new(model, p, yaw));
        (a.pos, a.yaw, a.shown) = (p, yaw, true);
        a.way.clear();
        a.face = Some(yaw);
    }
    /// Walk to a mark round whatever is in the way. False when no way is open.
    pub fn walk_to(&mut self, id: &str, mark: &str) -> bool {
        let (to, yaw) = self.level.mark(mark);
        let from = self.actor(id).pos;
        if (to - from).length() < 0.15 {
            return true;
        }
        let way = self.way(from, to);
        if way.is_empty() {
            return false;
        }
        let a = self.actor(id);
        a.way = way;
        a.face = Some(yaw);
        true
    }
    /// The actor whose line is being spoken now.
    pub fn speaker(&self) -> Option<&str> {
        self.s.talk.caption(&self.content.lines).map(|l| l.from.as_str()).filter(|f| self.s.actors.contains_key(*f))
    }
    pub fn way(&self, from: Vec3, to: Vec3) -> Vec<Vec3> {
        let shut: Vec<Vec3> = self
            .level
            .doors
            .iter()
            .filter(|d| self.s.doors.get(&d.id).is_some_and(|s| s.locked && s.at < 0.5))
            .map(|d| d.at)
            .collect();
        self.nav.path(from, to, |p| shut.iter().all(|d| (p - *d).length_squared() > 0.7))
    }
    pub(crate) fn step_actors(&mut self) {
        let speaker = self.speaker().map(str::to_string);
        let eye = self.s.player.eye();
        for (id, a) in self.s.actors.iter_mut() {
            a.step();
            // Nobody talks to Jo over their shoulder: they turn round when the neck will not do.
            let to = eye - a.pos;
            if a.look == "player"
                && !a.walking()
                && to.with_y(0.0).length() < 5.0
                && matches!(a.clip.as_str(), "idle" | "talk_a" | "talk_b" | "hold_receiver" | "radio_hold")
            {
                let there = to.x.atan2(to.z).to_degrees();
                let off = (there - a.yaw + 540.0).rem_euclid(360.0) - 180.0;
                if off.abs() > 55.0 {
                    a.face = Some(there - off.signum() * 20.0);
                }
            }
            // Hands go with the words, and stop when the words do.
            let speaking = speaker.as_deref() == Some(id);
            if speaking && a.clip == "idle" && !a.walking() {
                a.play("talk_a");
            } else if !speaking && a.clip.starts_with("talk_") && a.clip_t > 0.5 {
                let rest = a.rest.clone();
                a.play(&rest);
            }
        }
        // They open what is not locked.
        let walkers: Vec<Vec3> = self.s.actors.values().filter(|a| a.shown && a.walking()).map(|a| a.pos).collect();
        let level = self.level.clone();
        for d in level.doors.iter().filter(|d| walkers.iter().any(|w| (*w - d.at).length() < 1.3)) {
            if self.s.doors.get(&d.id).is_some_and(|s| !s.locked && !s.open) {
                self.open_door(&d.id);
            }
        }
    }
}
