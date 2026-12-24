//! Lines of dialogue: a queue, one voice at a time, with captions timed to be read.
//!
//! A queued line has a shelf life: what waits longer than that is dropped, unless it is marked `keep`, which is only
//! ever delayed. A warning cuts off whatever is being said. Ambient lines are spoken when nothing else is waiting.

use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet, VecDeque};

/// Seconds a line may wait when its file does not say.
const SHELF: f32 = 6.0;
const SHELF_WARN: f32 = 3.0;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Pri {
    #[default]
    Normal,
    /// About a danger that is here now: it interrupts.
    Warn,
    /// Talk in the background: heard when there is nothing else.
    Ambient,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Line {
    pub who: String,
    pub text: String,
    /// Seconds on screen; worked out from the length when absent.
    #[serde(default)]
    pub secs: f32,
    /// Silence after it.
    #[serde(default)]
    pub pause: f32,
    /// radio, pa, or the id of an actor or board that speaks.
    #[serde(default)]
    pub from: String,
    #[serde(default)]
    pub pri: Pri,
    /// The story needs it: never dropped, only delayed.
    #[serde(default)]
    pub keep: bool,
    /// Seconds it may wait to be said; the usual when absent.
    #[serde(default)]
    pub shelf: f32,
}

impl Line {
    pub fn length(&self) -> f32 {
        if self.secs > 0.0 { self.secs } else { (1.1 + self.text.chars().count() as f32 * 0.052).clamp(1.8, 7.5) }
    }
    fn shelf_life(&self) -> f32 {
        match self.pri {
            _ if self.shelf > 0.0 => self.shelf,
            Pri::Warn => SHELF_WARN,
            _ => SHELF,
        }
    }
}

pub type Lines = BTreeMap<String, Line>;

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Talk {
    pub queue: VecDeque<String>,
    pub now: Option<String>,
    pub t: f32,
    /// Everything heard, newest last, for the transcript.
    pub heard: Vec<String>,
    /// Seconds each queued line has waited.
    #[serde(default)]
    pub ages: BTreeMap<String, f32>,
    /// Lines that waited too long and will not be asked for again.
    #[serde(default)]
    pub missed: BTreeSet<String>,
    /// A queued line that is to cut in.
    #[serde(default)]
    pub barge: Option<String>,
    /// How long the present line had waited before it was said.
    pub waited: f32,
    /// Queued lines that answer something the player just did: said before the rest, in the order asked for.
    pub answers: BTreeSet<String>,
}

impl Talk {
    pub fn busy(&self) -> bool {
        self.now.is_some() || !self.queue.is_empty()
    }
    pub fn push(&mut self, id: &str) {
        self.ages.insert(id.to_string(), 0.0);
        self.queue.push_back(id.to_string());
    }
    /// Say it as soon as the present line is over, ahead of whatever else is waiting.
    pub fn answer(&mut self, id: &str) {
        let k = self.queue.iter().take_while(|l| self.answers.contains(*l)).count();
        self.ages.insert(id.to_string(), 0.0);
        self.answers.insert(id.to_string());
        self.queue.insert(k, id.to_string());
    }
    /// Cut off whatever is being said. What the story needs is said afterwards, if it had hardly begun; the Host never says a thing twice.
    pub fn interrupt(&mut self, id: &str) {
        self.push(id);
        self.barge = Some(id.to_string());
    }
    /// What this line was about is over: forget it if it is still waiting.
    pub fn moot(&mut self, id: &str) {
        self.queue.retain(|l| l != id);
        self.answers.remove(id);
        self.ages.remove(id);
        if self.barge.as_deref() == Some(id) {
            self.barge = None;
        }
    }
    /// Drop everything that has not begun.
    pub fn hush(&mut self) {
        self.queue.clear();
        self.answers.clear();
        self.ages.clear();
        self.barge = None;
    }
    /// Advance; returns a line that begins now.
    pub fn step(&mut self, lines: &Lines, dt: f32) -> Option<String> {
        let pri = |id: &str| lines.get(id).map_or(Pri::Normal, |l| l.pri);
        // What has waited too long.
        let (ages, missed, barge) = (&mut self.ages, &mut self.missed, &self.barge);
        self.queue.retain(|id| {
            let age = ages.entry(id.clone()).or_insert(0.0);
            *age += dt;
            let stale = lines.get(id).is_some_and(|l| !l.keep && l.pri != Pri::Ambient && *age > l.shelf_life());
            if stale && barge.as_deref() != Some(id.as_str()) {
                missed.insert(id.clone());
                return false;
            }
            true
        });
        // A warning, or a line told to cut in, does not wait for the present one.
        let urgent = self.barge.take().or_else(|| {
            let speaking_warning = self.now.as_deref().is_some_and(|n| pri(n) == Pri::Warn);
            if speaking_warning { None } else { self.queue.iter().find(|id| pri(id) == Pri::Warn).cloned() }
        });
        if urgent.is_some()
            && let Some(cut) = self.now.take()
            && lines.get(&cut).is_some_and(|l| l.keep && l.from != "pa" && self.t < l.length() * 0.35)
        {
            self.ages.insert(cut.clone(), 0.0);
            self.queue.push_front(cut);
        }
        if let Some(id) = &self.now {
            self.t += dt;
            let (len, pause) = lines.get(id).map_or((0.0, 0.0), |l| (l.length(), l.pause));
            if self.t < len + pause + 0.25 {
                return None;
            }
            self.now = None;
        }
        let k = urgent
            .and_then(|u| self.queue.iter().position(|l| *l == u))
            .or_else(|| self.queue.iter().position(|l| pri(l) == Pri::Warn))
            .or_else(|| self.queue.iter().position(|l| pri(l) != Pri::Ambient))
            .unwrap_or(0);
        let id = self.queue.remove(k)?;
        self.waited = self.ages.remove(&id).unwrap_or(0.0);
        self.answers.remove(&id);
        self.t = 0.0;
        self.now = Some(id.clone());
        if self.heard.last() != Some(&id) {
            self.heard.push(id.clone());
        }
        Some(id)
    }
    /// The caption to show, if the present line is still being spoken.
    pub fn caption<'a>(&self, lines: &'a Lines) -> Option<&'a Line> {
        let l = lines.get(self.now.as_ref()?)?;
        (self.t < l.length()).then_some(l)
    }
}
