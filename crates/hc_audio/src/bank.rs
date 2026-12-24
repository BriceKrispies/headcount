//! The sound table and the decoded files behind it.

use kira::sound::static_sound::StaticSoundData;
use std::collections::{BTreeMap, HashMap};
use std::path::{Path, PathBuf};
use std::sync::mpsc::{Receiver, Sender, channel};

/// Loops whose files are bigger than this are decoded in the background when first wanted.
const LAZY_BYTES: u64 = 150_000;

#[derive(serde::Deserialize)]
struct Row {
    files: Vec<String>,
    /// How loud each file is played, so that they match.
    #[serde(default)]
    levels: Vec<f32>,
    gain: f32,
    pitch_var: f32,
    #[serde(rename = "loop")]
    looped: bool,
    min_dist: Option<f32>,
    max_dist: Option<f32>,
    bus: String,
    priority: u8,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Bus {
    Machines,
    Voices,
    Ambience,
    Interface,
}

#[derive(Clone, Copy)]
pub(crate) struct Info {
    pub gain: f32,
    pub pitch_var: f32,
    pub looped: bool,
    pub dist: Option<(f32, f32)>,
    pub bus: Bus,
    pub priority: u8,
    /// Heard inside the suit: never muffled, never reverberant.
    pub dry: bool,
    pub limit: usize,
}

pub(crate) struct Sound {
    pub info: Info,
    pub files: Vec<PathBuf>,
    pub levels: Vec<f32>,
    pub data: Vec<Option<StaticSoundData>>,
    lazy: bool,
    asked: bool,
    pub last: Option<usize>,
}

type Loaded = (usize, usize, Option<StaticSoundData>);

pub(crate) struct Bank {
    pub sounds: Vec<Sound>,
    names: HashMap<String, usize>,
    unknown: Vec<String>,
    tx: Sender<Loaded>,
    rx: Receiver<Loaded>,
    /// What a browser, which has one thread here, still has to decode between frames.
    todo: Vec<(usize, usize)>,
}

fn decode(path: &Path) -> Option<StaticSoundData> {
    let data = hc_files::read(path).map(std::io::Cursor::new);
    match data.and_then(|d| Ok(StaticSoundData::from_cursor(d)?)) {
        Ok(d) => Some(d),
        Err(e) => {
            log::warn!("audio: {}: {e:#}", path.display());
            None
        }
    }
}

fn info(name: &str, r: &Row) -> Info {
    let bus = match r.bus.as_str() {
        "voice" => Bus::Voices,
        "ambience" => Bus::Ambience,
        "ui" => Bus::Interface,
        _ => Bus::Machines,
    };
    let inside = ["breath_", "radio_", "heartbeat", "hurt", "choke", "death", "vacuum_"];
    Info {
        gain: r.gain,
        pitch_var: r.pitch_var,
        looped: r.looped,
        dist: r.min_dist.zip(r.max_dist),
        bus,
        priority: r.priority,
        dry: bus == Bus::Interface || inside.iter().any(|p| name.starts_with(p)),
        limit: if name.starts_with("step_") || name.contains("impact") { 3 } else { 4 },
    }
}

impl Bank {
    /// Reads `data/sounds.json` and, when `load` is set, decodes every short sound across the cores.
    pub fn new(assets: &Path, load: bool) -> Bank {
        let table = assets.join("data/sounds.json");
        let rows: BTreeMap<String, Row> = match hc_files::read(&table).and_then(|b| Ok(serde_json::from_slice(&b)?)) {
            Ok(r) => r,
            Err(e) => {
                log::warn!("audio: {}: {e}; the game will be silent", table.display());
                BTreeMap::new()
            }
        };
        let (tx, rx) = channel();
        let mut bank = Bank { sounds: vec![], names: HashMap::new(), unknown: vec![], tx, rx, todo: vec![] };
        for (name, row) in rows {
            let files: Vec<PathBuf> = row.files.iter().map(|f| assets.join("sounds").join(f)).collect();
            let lazy = row.looped && files.iter().any(|f| hc_files::size(f) > LAZY_BYTES);
            bank.names.insert(name.clone(), bank.sounds.len());
            let data = files.iter().map(|_| None).collect();
            bank.sounds.push(Sound {
                info: info(&name, &row),
                files,
                levels: row.levels.clone(),
                data,
                lazy,
                asked: false,
                last: None,
            });
        }
        if load {
            bank.load_short();
        }
        bank
    }

    fn load_short(&mut self) {
        let jobs: Vec<(usize, usize, &Path)> = self
            .sounds
            .iter()
            .enumerate()
            .filter(|(_, s)| !s.lazy)
            .flat_map(|(i, s)| s.files.iter().enumerate().map(move |(k, f)| (i, k, f.as_path())))
            .collect();
        if cfg!(target_arch = "wasm32") {
            self.todo = jobs.iter().rev().map(|&(i, k, _)| (i, k)).collect();
            return;
        }
        let cores = std::thread::available_parallelism().map_or(4, |n| n.get());
        let done: Vec<Loaded> = std::thread::scope(|scope| {
            let workers: Vec<_> = jobs
                .chunks(jobs.len().div_ceil(cores).max(1))
                .map(|c| scope.spawn(move || c.iter().map(|&(i, k, f)| (i, k, decode(f))).collect::<Vec<_>>()))
                .collect();
            workers.into_iter().flat_map(|w| w.join().unwrap_or_default()).collect()
        });
        for (i, k, d) in done {
            self.sounds[i].data[k] = d;
        }
    }

    /// The index of a name; an unknown one is reported once.
    pub fn name(&self, i: usize) -> &str {
        self.names.iter().find(|n| *n.1 == i).map_or("", |n| n.0)
    }
    pub fn find(&mut self, name: &str) -> Option<usize> {
        let found = self.names.get(name).copied();
        if found.is_none() && !self.names.is_empty() && !self.unknown.iter().any(|u| u == name) {
            log::warn!("audio: no sound named '{name}'");
            self.unknown.push(name.to_string());
        }
        found
    }

    /// Start decoding a long sound if nobody has yet.
    pub fn want(&mut self, i: usize) {
        let s = &mut self.sounds[i];
        if cfg!(target_arch = "wasm32") {
            for (d, f) in s.data.iter_mut().zip(&s.files).filter(|_| !s.asked) {
                *d = d.take().or_else(|| decode(f));
            }
            s.asked = true;
            return;
        }
        if !s.lazy || s.asked {
            return;
        }
        s.asked = true;
        let (files, tx) = (s.files.clone(), self.tx.clone());
        std::thread::spawn(move || {
            for (k, f) in files.iter().enumerate() {
                let _ = tx.send((i, k, decode(f)));
            }
        });
    }

    /// The same without holding up the frame: where there are no threads its files are next, one a frame.
    pub fn soon(&mut self, i: usize) {
        if cfg!(target_arch = "wasm32") {
            self.todo.extend((0..self.sounds[i].files.len()).map(|k| (i, k)));
        } else {
            self.want(i);
        }
    }

    pub fn poll(&mut self) {
        if let Some((i, k)) = self.todo.pop() {
            let s = &mut self.sounds[i];
            if s.data[k].is_none() && !s.asked {
                s.data[k] = decode(&s.files[k]);
            }
        }
        while let Ok((i, k, d)) = self.rx.try_recv() {
            self.sounds[i].data[k] = d;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_file_in_the_table_can_be_played() {
        let mut bank = Bank::new(Path::new("../../assets"), false);
        for s in &mut bank.sounds {
            s.lazy = false;
        }
        bank.load_short();
        let bad: Vec<_> = bank
            .sounds
            .iter()
            .flat_map(|s| s.files.iter().zip(&s.data))
            .filter(|(_, d)| d.is_none())
            .map(|(f, _)| f)
            .collect();
        assert!(!bank.sounds.is_empty() && bad.is_empty(), "cannot be decoded: {bad:?}");
    }
}
