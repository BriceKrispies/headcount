//! One tick of the game.

use crate::input::Input;
use crate::kit::{Kind, Weapon};
use crate::level::{Level, PointKind};
use crate::nav::Nav;
use crate::physics::Physics;
use crate::player::{Focus, RADIUS};
use crate::state::State;
use crate::talk::Lines;
use crate::{DT, chapters};
use anyhow::{Context, Result};
use glam::{Mat4, Vec3};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;
use std::sync::Arc;

/// Something heard, read or replayed from the collection.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Record {
    pub title: String,
    #[serde(default)]
    pub who: String,
    pub text: Vec<String>,
}

#[derive(Default)]
pub struct Content {
    pub levels: BTreeMap<String, Arc<Level>>,
    pub lines: Lines,
    pub recordings: BTreeMap<String, Record>,
    pub notes: BTreeMap<String, Record>,
}

impl Content {
    pub fn load(assets: &Path) -> Result<Content> {
        let mut c = Content::default();
        let files = |dir: &str| hc_files::list(&assets.join(dir), "json");
        for f in files("data/levels")? {
            let l: Level = serde_json::from_slice(&hc_files::read(&f)?).with_context(|| f.display().to_string())?;
            let faults = l.faults();
            anyhow::ensure!(faults.is_empty(), "{}:\n  {}", f.display(), faults.join("\n  "));
            c.levels.insert(l.id.clone(), Arc::new(l));
        }
        for f in files("data/dialogue")? {
            let more: Lines = serde_json::from_slice(&hc_files::read(&f)?).with_context(|| f.display().to_string())?;
            for (k, v) in more {
                anyhow::ensure!(c.lines.insert(k.clone(), v).is_none(), "line '{k}' is written twice");
            }
        }
        for (name, to) in [("recordings", &mut c.recordings), ("notes", &mut c.notes)] {
            let f = assets.join(format!("data/{name}.json"));
            if hc_files::exists(&f) {
                *to = serde_json::from_slice(&hc_files::read(&f)?).with_context(|| f.display().to_string())?;
            }
        }
        Ok(c)
    }
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub enum Event {
    Sound {
        name: String,
        at: Vec3,
        gain: f32,
    },
    /// A moment the presentation has its own answer to.
    Cue(String),
    Line(String),
    Flag(String),
    Got(Kind, u32),
    Found {
        what: String,
        name: String,
    },
    Shot(Weapon),
    Impact {
        at: Vec3,
        normal: Vec3,
        what: String,
    },
    Hurt(f32),
    Died(String),
    Quake(f32),
    Room(String),
    Checkpoint(String),
    Level(String),
    Ended,
}

/// A part of a moving machine that tools can work on this tick.
#[derive(Clone, Debug)]
pub struct Target {
    pub id: String,
    pub at: Vec3,
    pub r: f32,
    pub kind: PointKind,
}

pub struct Sim {
    pub content: Arc<Content>,
    pub level: Arc<Level>,
    pub phys: Physics,
    pub nav: Nav,
    pub s: State,
    pub last: Input,
    pub focus: Option<Focus>,
    /// The point whose key is being held, and how far along.
    pub hold: (String, f32),
    pub used: BTreeSet<String>,
    pub hits: Vec<(String, Weapon)>,
    pub noises: Vec<(Vec3, f32)>,
    pub arcs: Vec<Vec3>,
    pub targets: Vec<Target>,
    pub events: Vec<Event>,
    /// Props placed by game logic rather than by their mechanisms.
    pub carried: BTreeMap<String, Mat4>,
    room: String,
    /// Heavy things on the move: where each set out from and where it was last.
    pub(crate) moving: BTreeMap<String, (glam::Vec3, glam::Vec3)>,
}

impl Sim {
    pub fn new_game(content: Arc<Content>, level: &str) -> Sim {
        let mut s = Sim::load(content, State::new(level));
        chapters::enter(&mut s);
        s
    }

    /// Take up a saved state.
    pub fn load(content: Arc<Content>, s: State) -> Sim {
        let level = content.levels.get(&s.level).unwrap_or_else(|| panic!("no level '{}'", s.level)).clone();
        let mut phys = Physics::new(&level);
        // Ways are found through doorways; whether a door is locked is asked when a way is wanted.
        for d in &level.doors {
            phys.set_door(&d.id, false);
        }
        phys.refresh();
        let nav = Nav::new(&level, &phys, RADIUS);
        let mut sim = Sim {
            content,
            level,
            phys,
            nav,
            s,
            last: Input::default(),
            focus: None,
            hold: (String::new(), 0.0),
            used: BTreeSet::new(),
            hits: vec![],
            noises: vec![],
            arcs: vec![],
            targets: vec![],
            events: vec![],
            carried: BTreeMap::new(),
            room: String::new(),
            moving: BTreeMap::new(),
        };
        // One pass settles doors and moving props where the state says they are, and takes nothing any further.
        let mechs = sim.s.mechs.clone();
        sim.s.mechs.values_mut().for_each(|m| m.speed = 0.0);
        sim.step_mechs();
        sim.s.mechs = mechs;
        sim.phys.refresh();
        sim
    }

    /// Go on to another level with what the player carries and what has been said and done.
    pub fn go_to(&mut self, level: &str) {
        let old = std::mem::replace(&mut self.s, State::new(level));
        let n = &mut self.s;
        n.tick = old.tick;
        n.seed = old.seed;
        n.kit = old.kit;
        n.flags = old.flags;
        n.talk.heard = old.talk.heard;
        n.talk.missed = old.talk.missed;
        n.recordings = old.recordings;
        n.notes = old.notes;
        n.stats = old.stats;
        n.taken = old.taken;
        n.host.memory = old.host.memory;
        n.host.said = old.host.said;
        n.counts = old.counts.into_iter().filter(|(k, _)| k.starts_with("keep:")).collect();
        n.player = crate::state::Player {
            hp: old.player.hp.max(60.0),
            weapon: old.player.weapon,
            radio: old.player.radio,
            ..Default::default()
        };
        let s = std::mem::replace(&mut self.s, State::new(level));
        let events = std::mem::take(&mut self.events);
        *self = Sim::load(self.content.clone(), s);
        self.events = events;
        chapters::enter(self);
        self.emit(Event::Level(level.into()));
    }

    pub fn fresh_id(&mut self) -> u32 {
        let n = self.count("next_id") + 1.0;
        self.count_to("next_id", n);
        n as u32
    }

    pub fn step(&mut self, i: &Input) {
        self.used.clear();
        self.hits.clear();
        self.arcs.clear();
        if self.s.dead.is_some() || self.s.finished {
            return;
        }
        if i.kit && !self.last.kit && !self.s.player.held && self.s.player.viewer.is_none() {
            self.s.kit_open = !self.s.kit_open;
            self.s.tally("kit_opened", 0.5);
            let at = self.s.player.eye();
            self.sound(if self.s.kit_open { "case_open" } else { "case_close" }, at);
            if self.s.kit_open {
                self.set("opened_kit");
            }
        }
        if self.s.kit_open {
            // The world holds its breath.
            for op in &i.ops {
                self.kit_op(*op);
            }
            self.s.tally("kit_secs", DT);
            self.last = i.clone();
            return;
        }
        self.s.tick += 1;
        self.s.idle += 1;
        self.s.tally("secs", DT);
        self.step_mechs();
        self.phys.refresh();
        self.step_player(i);
        self.step_tools(i);
        self.step_flares();
        self.step_actors();
        let lines = self.content.clone();
        if let Some(id) = self.s.talk.step(&lines.lines, DT) {
            self.emit(Event::Line(id));
        }
        self.step_room();
        self.step_host();
        self.hint(i);
        chapters::step(self);
        self.noises.clear();
        self.last = i.clone();
    }

    fn step_room(&mut self) {
        let Some(id) = self.level.room_at(self.s.player.pos + Vec3::Y).map(|r| r.id.clone()) else { return };
        self.s.tally(&format!("in:{}:{id}", self.level.id), DT);
        if id != self.room {
            self.room = id.clone();
            if self.s.rooms_seen.insert(id.clone()) {
                self.progress();
            }
            self.emit(Event::Room(id));
        }
    }

    pub fn room(&self) -> &str {
        &self.room
    }

    /// The face on the boards comes and goes slowly, and its eyes rest on the player.
    fn step_host(&mut self) {
        let h = &mut self.s.host;
        h.face += (h.want - h.face).clamp(-DT * 0.6, DT * 0.6);
        if let Some(b) = self.level.boards.iter().find(|b| b.portrait) {
            let d = self.s.player.eye() - b.at;
            let local = crate::level::yaw_quat(-b.yaw) * d;
            let to = [
                (local.x / local.z.abs().max(1.0)).clamp(-1.0, 1.0),
                (local.y / local.z.abs().max(1.0)).clamp(-1.0, 1.0),
            ];
            for k in 0..2 {
                h.gaze[k] += (to[k] - h.gaze[k]) * 0.04;
            }
        }
    }

    fn hint(&mut self, i: &Input) {
        if i.hint && !self.last.hint {
            let t = &mut self.s.task;
            if !t.hints.is_empty() {
                t.shown = (t.shown + 1).min(t.hints.len());
                self.s.idle = 0;
                self.s.tally("hints", 1.0);
                self.emit(Event::Cue("hint".into()));
            }
        } else if self.s.idle == 60 * 100 && self.s.task.shown < self.s.task.hints.len() {
            self.emit(Event::Cue("hint_offer".into()));
        }
    }

    /// Manual saving is refused in danger, in mid-air and while held.
    pub fn can_save(&self) -> bool {
        self.s.safe && self.s.dead.is_none() && !self.s.player.held && !self.s.player.tagged && !self.airless()
    }
}
