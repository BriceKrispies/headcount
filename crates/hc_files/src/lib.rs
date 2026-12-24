//! Reads the game's data from a folder, or from one pack held in memory, as in a browser.

use anyhow::{Context, Result, ensure};
use std::borrow::Cow;
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::OnceLock;

static PACK: OnceLock<Pack> = OnceLock::new();

/// Files by path, with forward slashes.
#[derive(Default)]
pub struct Pack {
    bytes: Vec<u8>,
    at: BTreeMap<String, std::ops::Range<usize>>,
}

impl Pack {
    pub fn open(bytes: Vec<u8>) -> Result<Pack> {
        fn take<'a>(rest: &mut &'a [u8], n: usize) -> Result<&'a [u8]> {
            ensure!(rest.len() >= n, "the data pack is cut short");
            let (a, b) = rest.split_at(n);
            *rest = b;
            Ok(a)
        }
        let mut rest = &bytes[..];
        let mut at = BTreeMap::new();
        while !rest.is_empty() {
            let head = take(&mut rest, 8)?;
            let n = |i: usize| u32::from_le_bytes([head[i], head[i + 1], head[i + 2], head[i + 3]]) as usize;
            let name = std::str::from_utf8(take(&mut rest, n(0))?)?.to_string();
            let start = bytes.len() - rest.len();
            take(&mut rest, n(4))?;
            at.insert(name, start..start + n(4));
        }
        Ok(Pack { bytes, at })
    }

    /// The form `open` reads.
    pub fn write<'a>(files: impl IntoIterator<Item = (&'a str, &'a [u8])>) -> Vec<u8> {
        let mut out = vec![];
        for (name, data) in files {
            out.extend((name.len() as u32).to_le_bytes());
            out.extend((data.len() as u32).to_le_bytes());
            out.extend(name.as_bytes());
            out.extend(data);
        }
        out
    }

    fn get(&self, path: &Path) -> Option<&[u8]> {
        self.at.get(&key(path)).map(|r| &self.bytes[r.clone()])
    }
}

fn key(p: &Path) -> String {
    p.to_string_lossy().replace('\\', "/")
}

/// From here on everything is read from `pack`.
pub fn mount(pack: Pack) {
    let _ = PACK.set(pack);
}

pub fn read(path: &Path) -> Result<Cow<'static, [u8]>> {
    match PACK.get() {
        Some(p) => p.get(path).map(Cow::Borrowed).context("not in the data pack"),
        None => std::fs::read(path).map(Cow::Owned).map_err(Into::into),
    }
    .with_context(|| path.display().to_string())
}

pub fn exists(path: &Path) -> bool {
    match PACK.get() {
        Some(p) => p.get(path).is_some(),
        None => path.is_file(),
    }
}

/// Length in bytes, or nothing if there is no such file.
pub fn size(path: &Path) -> u64 {
    match PACK.get() {
        Some(p) => p.get(path).map_or(0, |b| b.len() as u64),
        None => std::fs::metadata(path).map_or(0, |m| m.len()),
    }
}

/// Files directly in `dir` with this extension, in name order.
pub fn list(dir: &Path, extension: &str) -> Result<Vec<PathBuf>> {
    let mut found: Vec<PathBuf> = match PACK.get() {
        Some(p) => p.at.keys().map(PathBuf::from).filter(|f| f.parent() == Some(dir)).collect(),
        None => std::fs::read_dir(dir)
            .with_context(|| dir.display().to_string())?
            .filter_map(|e| Some(e.ok()?.path()))
            .collect(),
    };
    found.retain(|p| p.extension().is_some_and(|x| x == extension));
    found.sort();
    Ok(found)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_pack_gives_back_its_files_and_refuses_damage() {
        let bytes = Pack::write([("assets/a.png", &b"one"[..]), ("assets/b/c.ogg", b"")]);
        let p = Pack::open(bytes.clone()).unwrap();
        assert_eq!(p.get(Path::new("assets/a.png")), Some(&b"one"[..]));
        assert_eq!(p.get(Path::new("assets/b/c.ogg")), Some(&b""[..]));
        assert_eq!(p.get(Path::new("assets/x")), None);
        assert!(Pack::open(bytes[..bytes.len() - 9].to_vec()).is_err());
    }
}
