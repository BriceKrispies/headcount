//! Everything that is saved. Whatever is not here is rebuilt from the level.

use crate::actors::Actor;
use crate::kit::{Kit, Weapon};
use crate::porter::Porter;
use crate::talk::Talk;
use glam::Vec3;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default)]
pub struct State {
    pub level: String,
    pub tick: u64,
    pub seed: u64,
    pub player: Player,
    pub kit: Kit,
    pub kit_open: bool,
    /// Named moments: the tick at which each came true.
    pub flags: BTreeMap<String, u64>,
    pub counts: BTreeMap<String, f32>,
    pub mechs: BTreeMap<String, Mech>,
    pub doors: BTreeMap<String, Door>,
    /// Points switched on or off against what the level file says.
    pub points: BTreeMap<String, bool>,
    pub cuts: BTreeMap<String, f32>,
    pub pins: Vec<Pin>,
    pub flares: Vec<Flare>,
    pub drops: Vec<Drop>,
    pub taken: BTreeSet<String>,
    pub actors: BTreeMap<String, Actor>,
    pub boards: BTreeMap<String, String>,
    pub talk: Talk,
    pub host: Host,
    pub task: Task,
    pub rooms_seen: BTreeSet<String>,
    pub recordings: Vec<String>,
    pub notes: Vec<String>,
    pub porter: Option<Porter>,
    /// Which chapter-specific machine is running, with its own state, by name.
    pub machines: BTreeMap<String, serde_json::Value>,
    pub safe: bool,
    pub dead: Option<String>,
    pub finished: bool,
    pub stats: BTreeMap<String, f32>,
    /// Ticks since anything moved the story on.
    pub idle: u64,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default)]
pub struct Player {
    pub pos: Vec3,
    pub vel: Vec3,
    pub yaw: f32,
    pub pitch: f32,
    pub hp: f32,
    pub air: f32,
    /// 1 standing, 0 crouched.
    pub stand: f32,
    pub lean: f32,
    pub grounded: bool,
    pub weapon: Option<Weapon>,
    pub action: Action,
    /// Ticks spent in the present action.
    pub t: u32,
    pub aim: f32,
    pub cell: f32,
    pub overheated: bool,
    pub stride: f32,
    /// A held moment (captured, pulling a lever): the player cannot walk.
    pub held: bool,
    /// Looking through a viewer: which way it faces. The player stands still and the view is narrow.
    pub viewer: Option<f32>,
    pub tagged: bool,
    pub tear: f32,
    pub kick: [f32; 2],
    pub carrying: String,
    pub hurt: f32,
    /// Whether the player has the radio handset.
    pub radio: bool,
    /// Ticks for which an early press of fire, reload and the tool key is still good.
    pub want: [u8; 3],
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Action {
    Idle,
    Raise(Option<Weapon>),
    Lower(Option<Weapon>),
    Fire,
    Reload,
    Cut,
    Bridge,
    Heal,
    Lever,
    Tear,
    Give,
    Inspect,
}

impl Default for Player {
    fn default() -> Self {
        Player {
            pos: Vec3::ZERO,
            vel: Vec3::ZERO,
            yaw: 0.0,
            pitch: 0.0,
            hp: 100.0,
            air: 100.0,
            stand: 1.0,
            lean: 0.0,
            grounded: true,
            weapon: None,
            action: Action::Idle,
            t: 0,
            aim: 0.0,
            cell: 100.0,
            overheated: false,
            stride: 0.0,
            held: false,
            viewer: None,
            tagged: false,
            tear: 0.0,
            kick: [0.0; 2],
            carrying: String::new(),
            hurt: 0.0,
            radio: true,
            want: [0; 3],
        }
    }
}

impl Player {
    pub fn forward(&self) -> Vec3 {
        let (sy, cy) = self.yaw.sin_cos();
        let (sp, cp) = self.pitch.sin_cos();
        Vec3::new(-sy * cp, sp, -cy * cp)
    }
    pub fn right(&self) -> Vec3 {
        let (s, c) = self.yaw.sin_cos();
        Vec3::new(c, 0.0, -s)
    }
    pub fn eye(&self) -> Vec3 {
        let h = 0.98 + 0.66 * self.stand - self.lean.abs() * 0.07;
        // At a viewer the eye is where its front lenses are, out against the glass.
        let lens = self.viewer.map_or(Vec3::ZERO, |yaw| Vec3::new(-yaw.sin(), 0.0, -yaw.cos()) * 1.95);
        self.pos + Vec3::Y * h + self.right() * self.lean * 0.42 + lens
    }
}

/// A named moving part between 0 and 1. A pin through it stops it where it is.
#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Mech {
    pub at: f32,
    pub to: f32,
    /// Change per second.
    pub speed: f32,
    pub pinned: bool,
    /// Seconds since it was stopped by a pin while it wanted to move.
    pub strain: f32,
}

#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Door {
    pub at: f32,
    pub open: bool,
    pub locked: bool,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Pin {
    pub point: String,
    pub pos: Vec3,
    pub dir: Vec3,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Flare {
    pub id: u32,
    pub pos: Vec3,
    pub vel: Vec3,
    /// Seconds left to burn.
    pub left: f32,
    pub rest: bool,
    /// Held by the impact cap to whatever it struck, wall or ceiling.
    pub stuck: bool,
    /// Rides on this prop at this offset.
    pub on: Option<(String, Vec3)>,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Drop {
    pub id: u32,
    pub kind: crate::kit::Kind,
    pub count: u32,
    pub pos: Vec3,
}

/// The ship's voice: what it has said and when it may speak again.
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Host {
    pub said: BTreeMap<String, u64>,
    pub quiet_until: u64,
    /// Face on the boards: 0 absent .. 1 present.
    pub face: f32,
    pub want: f32,
    pub gaze: [f32; 2],
    pub mood: String,
    /// Things the player did that it may bring up later.
    pub memory: BTreeSet<String>,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Task {
    pub text: String,
    pub hints: Vec<String>,
    pub shown: usize,
    pub since: u64,
}

/// What a save lacks, as when a later build has added it, is taken from a new game.
impl Default for State {
    fn default() -> Self {
        State::new("")
    }
}

impl State {
    pub fn new(level: &str) -> State {
        State {
            level: level.to_string(),
            tick: 0,
            seed: 0x9E37_79B9_7F4A_7C15,
            player: Player::default(),
            kit: Kit::default(),
            kit_open: false,
            flags: BTreeMap::new(),
            counts: BTreeMap::new(),
            mechs: BTreeMap::new(),
            doors: BTreeMap::new(),
            points: BTreeMap::new(),
            cuts: BTreeMap::new(),
            pins: vec![],
            flares: vec![],
            drops: vec![],
            taken: BTreeSet::new(),
            actors: BTreeMap::new(),
            boards: BTreeMap::new(),
            talk: Talk::default(),
            host: Host::default(),
            task: Task::default(),
            rooms_seen: BTreeSet::new(),
            recordings: vec![],
            notes: vec![],
            porter: None,
            machines: BTreeMap::new(),
            safe: true,
            dead: None,
            finished: false,
            stats: BTreeMap::new(),
            idle: 0,
        }
    }
    pub fn rand(&mut self) -> f32 {
        self.seed ^= self.seed << 13;
        self.seed ^= self.seed >> 7;
        self.seed ^= self.seed << 17;
        (self.seed >> 40) as f32 / (1u64 << 24) as f32
    }
    pub fn tally(&mut self, what: &str, by: f32) {
        *self.stats.entry(what.to_string()).or_default() += by;
    }
}
