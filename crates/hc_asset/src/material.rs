use anyhow::{Context, Result};
use serde::Deserialize;
use std::collections::BTreeMap;
use std::path::Path;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Class {
    #[default]
    Standard,
    Cloth,
    Skin,
    Hair,
    Eye,
    Foliage,
    Emissive,
    Glass,
    Screen,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Under {
    pub tint: [f32; 3],
    pub rough: f32,
    pub metal: f32,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Material {
    pub tex: String,
    pub tint: [f32; 3],
    pub rough: [f32; 2],
    pub metal: f32,
    pub uv: f32,
    pub nrm: f32,
    pub under: Option<Under>,
    pub emit: f32,
    pub cls: Class,
    #[serde(default)]
    pub wet: f32,
    #[serde(default = "one")]
    pub opacity: f32,
}

fn one() -> f32 {
    1.0
}

/// The material vocabulary, in name order; an index into it is stable for one build of the assets.
pub struct Materials {
    pub names: Vec<String>,
    pub list: Vec<Material>,
}

impl Materials {
    pub fn load(path: &Path) -> Result<Materials> {
        let text = hc_files::read(path)?;
        let map: BTreeMap<String, Material> =
            serde_json::from_slice(&text).with_context(|| path.display().to_string())?;
        let (names, list) = map.into_iter().unzip();
        Ok(Materials { names, list })
    }
    pub fn index(&self, name: &str) -> Option<u32> {
        self.names.binary_search_by(|n| n.as_str().cmp(name)).ok().map(|i| i as u32)
    }
}
