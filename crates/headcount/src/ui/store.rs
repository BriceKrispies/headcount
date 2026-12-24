//! Saved games. Every write goes to a temporary file first, and the last good copy is kept beside it.

use anyhow::{Context, Result};
use hc_sim::State;
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};
use web_time::{SystemTime, UNIX_EPOCH};

#[cfg(not(target_arch = "wasm32"))]
pub mod disk {
    use std::fs;
    pub use std::fs::read;
    use std::io::Write;
    use std::path::Path;

    pub fn put(to: &Path, bytes: &[u8]) -> std::io::Result<()> {
        if let Some(dir) = to.parent() {
            fs::create_dir_all(dir)?;
        }
        let tmp = to.with_extension("tmp");
        let mut f = fs::File::create(&tmp)?;
        f.write_all(bytes)?;
        f.sync_all()?;
        drop(f);
        fs::rename(tmp, to)
    }
}

/// The browser's own store for this site. Everything the game keeps is text.
#[cfg(target_arch = "wasm32")]
pub mod disk {
    use anyhow::{Context, Result, anyhow};
    use std::path::Path;

    fn shelf() -> Result<web_sys::Storage> {
        let w = web_sys::window().and_then(|w| w.local_storage().ok().flatten());
        w.context("this browser keeps no data for the page")
    }

    fn key(p: &Path) -> String {
        format!("headcount/{}", p.to_string_lossy().replace('\\', "/"))
    }

    pub fn read(path: &Path) -> Result<Vec<u8>> {
        Ok(shelf()?.get_item(&key(path)).ok().flatten().context("no such file")?.into_bytes())
    }

    pub fn put(to: &Path, bytes: &[u8]) -> Result<()> {
        let text = std::str::from_utf8(bytes)?;
        shelf()?.set_item(&key(to), text).map_err(|_| anyhow!("the browser's store is full or closed"))
    }

    pub fn remove(p: &Path) {
        if let Ok(s) = shelf() {
            let _ = s.remove_item(&key(p));
        }
    }
}

const VERSION: u32 = 1;
pub const AUTOSAVES: u8 = 3;
pub const SLOTS: u8 = 8;
pub const CHAPTERS: [&str; 5] = ["Arrivals", "Promenade", "Infirmary", "Muster", "Departure"];

/// Replace `path` with `bytes`. What was there stays as `.bak` when `good` accepts it.
pub fn write_atomic(path: &Path, bytes: &[u8], good: impl Fn(&[u8]) -> bool) -> Result<()> {
    if let Ok(old) = disk::read(path)
        && good(&old)
    {
        let kept = disk::put(&path.with_extension("bak"), &old).with_context(|| path.display().to_string());
        // A browser's store may have no room for a second copy. It replaces a value whole or not at all, so the
        // save itself is safe without one.
        if !cfg!(target_arch = "wasm32") {
            kept?;
        }
    }
    let done = disk::put(path, bytes);
    #[cfg(target_arch = "wasm32")]
    let done = done.or_else(|_| {
        disk::remove(&path.with_extension("bak"));
        disk::put(path, bytes)
    });
    done.with_context(|| path.display().to_string())
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SaveId {
    Auto(u8),
    Manual(u8),
}

impl SaveId {
    fn file(self) -> String {
        match self {
            SaveId::Auto(n) => format!("auto{n}.json"),
            SaveId::Manual(n) => format!("slot{n}.json"),
        }
    }
    pub fn label(self) -> String {
        match self {
            SaveId::Auto(_) => "Autosave".into(),
            SaveId::Manual(n) => format!("Slot {}", n + 1),
        }
    }
    fn all() -> impl Iterator<Item = SaveId> {
        (0..AUTOSAVES).map(SaveId::Auto).chain((0..SLOTS).map(SaveId::Manual))
    }
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Meta {
    pub chapter: u32,
    pub checkpoint: String,
    pub play_secs: f32,
    /// Milliseconds since 1970, UTC.
    pub saved_at: u64,
}

impl Meta {
    pub fn play_time(&self) -> String {
        let s = self.play_secs.max(0.0) as u64;
        format!("{}:{:02}:{:02}", s / 3600, s / 60 % 60, s % 60)
    }
    /// `2026-12-23  14:05`, UTC.
    pub fn date(&self) -> String {
        let secs = self.saved_at / 1000;
        let (y, m, d) = civil((secs / 86_400) as i64);
        format!("{y}-{m:02}-{d:02}  {:02}:{:02}", secs / 3600 % 24, secs / 60 % 60)
    }
    pub fn chapter_name(&self) -> &'static str {
        CHAPTERS.get((self.chapter as usize).wrapping_sub(1)).copied().unwrap_or("Aboard")
    }
}

/// Days since 1970 as year, month, day.
fn civil(days: i64) -> (i64, i64, i64) {
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    (yoe + era * 400 + i64::from(m <= 2), m, d)
}

#[derive(Clone, Debug)]
pub struct SaveInfo {
    pub id: SaveId,
    pub meta: Meta,
    /// The newest copy was unreadable and this is the one before it.
    pub from_backup: bool,
    /// Neither copy can be read: only the date in `meta` means anything.
    pub damaged: bool,
}

#[derive(Serialize, Deserialize)]
struct File {
    version: u32,
    #[serde(default)]
    meta: Meta,
    state: State,
}

fn parse(bytes: &[u8]) -> Option<File> {
    mended(bytes).filter(|f| f.version == VERSION)
}

/// A number that is not finite is written as `null`, which would not read back. Such numbers come back as zero.
fn mended(bytes: &[u8]) -> Option<File> {
    let mut bytes = bytes.to_vec();
    for _ in 0..256 {
        let e = match serde_json::from_slice::<File>(&bytes) {
            Ok(f) => return Some(f),
            Err(e) => e,
        };
        // Saves are one line, so the column is where the `null` ends.
        let end = e.column();
        let number = e.line() == 1 && e.to_string().starts_with("invalid type: null, expected f");
        if !number || end < 4 || bytes.get(end - 4..end) != Some(b"null".as_slice()) {
            break;
        }
        bytes.splice(end - 4..end, *b"0.0");
    }
    None
}

/// When an unreadable save was written: what it says if that much can be made out, or else the file's own date.
fn damaged_date(path: &Path) -> u64 {
    let said = disk::read(path)
        .ok()
        .and_then(|b| serde_json::from_slice::<serde_json::Value>(&b).ok())
        .and_then(|v| v["meta"]["saved_at"].as_u64());
    let filed = || {
        let t = std::fs::metadata(path).and_then(|m| m.modified()).ok()?;
        Some(t.duration_since(std::time::UNIX_EPOCH).ok()?.as_millis() as u64)
    };
    said.or_else(filed).unwrap_or(0)
}

#[derive(Default, Serialize, Deserialize)]
struct Completed {
    finished: bool,
}

#[derive(Clone, Debug)]
pub struct Store {
    dir: PathBuf,
}

impl Store {
    pub fn open(dir: impl Into<PathBuf>) -> Store {
        Store { dir: dir.into() }
    }

    fn path(&self, id: SaveId) -> PathBuf {
        self.dir.join("saves").join(id.file())
    }

    fn read(&self, id: SaveId) -> Option<(File, bool)> {
        let path = self.path(id);
        let one = |p: &Path| disk::read(p).ok().and_then(|b| parse(&b));
        match one(&path) {
            Some(f) => Some((f, false)),
            None => one(&path.with_extension("bak")).map(|f| (f, true)),
        }
    }

    fn info(&self, id: SaveId) -> Option<SaveInfo> {
        if let Some((f, from_backup)) = self.read(id) {
            return Some(SaveInfo { id, meta: f.meta, from_backup, damaged: false });
        }
        let path = self.path(id);
        let found = [path.clone(), path.with_extension("bak")].into_iter().find(|p| disk::read(p).is_ok())?;
        let meta = Meta { saved_at: damaged_date(&found), ..Default::default() };
        Some(SaveInfo { id, meta, from_backup: false, damaged: true })
    }

    /// Every save there is, readable or not, newest first.
    pub fn list(&self) -> Vec<SaveInfo> {
        let mut v: Vec<_> = SaveId::all().filter_map(|id| self.info(id)).collect();
        v.sort_by_key(|s| std::cmp::Reverse(s.meta.saved_at));
        v
    }

    /// The newest save that can be read.
    pub fn latest(&self) -> Option<SaveInfo> {
        self.list().into_iter().find(|s| !s.damaged)
    }

    pub fn load(&self, id: SaveId) -> Result<State> {
        let (f, backup) = self.read(id).with_context(|| format!("{} cannot be read", id.label()))?;
        if backup {
            log::warn!("{}: the newest copy is damaged; loading the one before", id.label());
        }
        Ok(f.state)
    }

    fn write(&self, id: SaveId, chapter: u32, checkpoint: &str, state: &State) -> Result<()> {
        // Later saves always sort later, even within a millisecond or after the clock was set back.
        let now = SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_millis() as u64);
        let saved_at = self.latest().map_or(now, |s| now.max(s.meta.saved_at + 1));
        let play_secs = state.stats.get("secs").copied().unwrap_or(0.0);
        let meta = Meta { chapter, checkpoint: checkpoint.into(), play_secs, saved_at };
        let file = File { version: VERSION, meta, state: state.clone() };
        write_atomic(&self.path(id), &serde_json::to_vec(&file)?, |b| parse(b).is_some())
    }

    /// The first empty slot of a kind, or else the one written longest ago. A slot that cannot be read is kept for
    /// as long as there is any other to use.
    fn next(&self, ids: impl Iterator<Item = SaveId>) -> SaveId {
        let have = self.list();
        let age = |id: &SaveId| {
            have.iter().find(|s| s.id == *id).map_or((0, 0), |s| (1 + u8::from(s.damaged), s.meta.saved_at))
        };
        ids.min_by_key(age).expect("there is always a slot")
    }

    pub fn autosave(&self, chapter: u32, checkpoint: &str, state: &State) -> Result<SaveId> {
        let id = self.next((0..AUTOSAVES).map(SaveId::Auto));
        self.write(id, chapter, checkpoint, state)?;
        Ok(id)
    }

    pub fn save_manual(&self, chapter: u32, checkpoint: &str, state: &State) -> Result<SaveId> {
        let id = self.next((0..SLOTS).map(SaveId::Manual));
        self.write(id, chapter, checkpoint, state)?;
        Ok(id)
    }

    /// Whether the game has been finished once, which opens the chapters.
    pub fn completed(&self) -> bool {
        let read = |p: PathBuf| disk::read(&p).ok().and_then(|b| serde_json::from_slice::<Completed>(&b).ok());
        let p = self.dir.join("completed.json");
        read(p.clone()).or_else(|| read(p.with_extension("bak"))).is_some_and(|c| c.finished)
    }

    pub fn mark_completed(&self) -> Result<()> {
        let bytes = serde_json::to_vec(&Completed { finished: true })?;
        write_atomic(&self.dir.join("completed.json"), &bytes, |b| serde_json::from_slice::<Completed>(b).is_ok())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn a_damaged_save_falls_back_to_the_one_before() {
        let dir = std::env::temp_dir().join(format!("headcount-store-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let store = Store::open(&dir);
        let mut state = State::new("ch1");
        state.tick = 1;
        let id = store.save_manual(1, "first", &state).unwrap();
        state.tick = 2;
        store.write(id, 1, "second", &state).unwrap();
        assert_eq!(store.load(id).unwrap().tick, 2);
        fs::write(store.path(id), b"{\"version\":1,\"meta\":").unwrap();
        assert_eq!(store.load(id).unwrap().tick, 1);
        assert!(store.latest().unwrap().from_backup);
        // Writing over a damaged file must not replace the good backup with it.
        state.tick = 3;
        store.write(id, 1, "third", &state).unwrap();
        fs::write(store.path(id), b"junk").unwrap();
        assert_eq!(store.load(id).unwrap().tick, 1);
        let _ = fs::remove_dir_all(dir);
    }

    #[test]
    fn a_save_outlives_new_fields_and_a_damaged_slot_is_kept() {
        let dir = std::env::temp_dir().join(format!("headcount-tolerant-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let store = Store::open(&dir);
        let mut state = State::new("ch1");
        state.player.hp = f32::NAN;
        state.player.pos.x = f32::INFINITY;
        let old = store.save_manual(1, "old", &state).unwrap();
        let mut json: serde_json::Value = serde_json::from_slice(&fs::read(store.path(old)).unwrap()).unwrap();
        json["state"].as_object_mut().unwrap().remove("rooms_seen");
        json["state"]["player"].as_object_mut().unwrap().remove("air");
        fs::write(store.path(old), serde_json::to_vec(&json).unwrap()).unwrap();
        let back = store.load(old).unwrap();
        assert_eq!((back.level.as_str(), back.player.air, back.player.hp, back.player.pos.x), ("ch1", 100.0, 0.0, 0.0));
        let bad = store.save_manual(1, "bad", &state).unwrap();
        fs::write(store.path(bad), b"junk").unwrap();
        assert!(store.list().iter().any(|s| s.id == bad && s.damaged && s.meta.saved_at > 0));
        assert!(store.load(bad).is_err());
        assert!(!store.latest().unwrap().damaged);
        // The empty slots go first, then the good ones; the damaged one stays.
        for _ in 0..SLOTS {
            assert_ne!(store.save_manual(1, "more", &state).unwrap(), bad);
        }
        assert_eq!(fs::read(store.path(bad)).unwrap(), b"junk");
        let _ = fs::remove_dir_all(dir);
    }

    #[test]
    fn autosaves_rotate_and_dates_read() {
        let dir = std::env::temp_dir().join(format!("headcount-rotate-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let store = Store::open(&dir);
        let state = State::new("ch1");
        let ids: Vec<_> = (0..4).map(|n| store.autosave(1, &n.to_string(), &state).unwrap()).collect();
        assert_eq!(ids[3], ids[0]);
        assert_eq!(store.list().iter().map(|s| s.meta.checkpoint.clone()).collect::<Vec<_>>(), ["3", "2", "1"]);
        let meta = Meta { chapter: 1, checkpoint: String::new(), play_secs: 3725.0, saved_at: 951_827_700_000 };
        assert_eq!((meta.date().as_str(), meta.play_time().as_str()), ("2000-02-29  12:35", "1:02:05"));
        let _ = fs::remove_dir_all(dir);
    }
}
