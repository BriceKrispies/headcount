//! Player settings, kept as JSON in the per-user data directory.

use super::binds::Binds;
use super::store::{disk, write_atomic};
use hc_render::Quality;
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};

/// Where this user's settings and saves live. `HC_DATA` overrides the platform's place.
pub fn data_dir() -> PathBuf {
    let var = |n: &str| std::env::var_os(n).filter(|v| !v.is_empty()).map(PathBuf::from);
    if let Some(d) = var("HC_DATA") {
        return d;
    }
    if cfg!(windows) {
        return var("APPDATA").unwrap_or_default().join("Headcount");
    }
    var("XDG_DATA_HOME").or_else(|| var("HOME").map(|h| h.join(".local/share"))).unwrap_or_default().join("headcount")
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Preset {
    Low,
    Medium,
    High,
    Custom,
}

impl Preset {
    pub const ALL: [Preset; 4] = [Preset::Low, Preset::Medium, Preset::High, Preset::Custom];
    pub fn quality(self) -> Option<Quality> {
        let low =
            Quality { scale: 0.67, reflections: false, occlusion: false, haze: true, contact: false, shadow_lamps: 4 };
        match self {
            Preset::Low => Some(low),
            Preset::Medium => Some(Quality { scale: 0.85, occlusion: true, shadow_lamps: 8, ..low }),
            Preset::High => Some(Quality::default()),
            Preset::Custom => None,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum WindowMode {
    Windowed,
    Borderless,
    Fullscreen,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Settings {
    /// Horizontal field of view in degrees on a 16:9 screen.
    pub fov: f32,
    pub sensitivity: f32,
    pub invert_y: bool,
    pub master: f32,
    pub machines: f32,
    /// Voices and radio.
    pub voices: f32,
    pub ambience: f32,
    pub interface: f32,
    /// 0 small, 1 medium, 2 large.
    pub subtitle_size: u8,
    pub subtitle_plate: bool,
    /// Interface text: 0 normal, 1 large, 2 larger.
    pub text_size: u8,
    pub high_contrast: bool,
    pub reduced_motion: bool,
    pub camera_shake: f32,
    pub head_bob: f32,
    pub flashing: f32,
    pub toggle_crouch: bool,
    pub toggle_sprint: bool,
    pub preset: Preset,
    pub quality: Quality,
    pub window: WindowMode,
    /// Width and height; zero for the desktop's own.
    pub resolution: [u32; 2],
    pub vsync: bool,
    /// Draw fewer pixels where the graphics card cannot keep up.
    pub adapt: bool,
    pub brightness: f32,
    pub binds: Binds,
}

impl Default for Settings {
    fn default() -> Self {
        Settings {
            fov: 90.0,
            sensitivity: 1.0,
            invert_y: false,
            master: 0.8,
            machines: 1.0,
            voices: 1.0,
            ambience: 0.9,
            interface: 0.8,
            subtitle_size: 1,
            subtitle_plate: false,
            text_size: 0,
            high_contrast: false,
            reduced_motion: false,
            camera_shake: 1.0,
            head_bob: 1.0,
            flashing: 1.0,
            toggle_crouch: false,
            toggle_sprint: false,
            preset: Preset::High,
            quality: Quality::default(),
            window: if cfg!(target_arch = "wasm32") { WindowMode::Windowed } else { WindowMode::Borderless },
            resolution: [0, 0],
            vsync: true,
            adapt: true,
            brightness: 1.0,
            binds: Binds::default(),
        }
    }
}

impl Settings {
    /// The stored settings, or the defaults when there are none or they cannot be read.
    pub fn load(dir: &Path) -> Settings {
        let path = dir.join("settings.json");
        let read = |p: &Path| disk::read(p).ok().and_then(|b| serde_json::from_slice::<Settings>(&b).ok());
        let mut s = read(&path).or_else(|| read(&path.with_extension("bak"))).unwrap_or_else(|| {
            if path.exists() {
                log::warn!("{} cannot be read; using the defaults", path.display());
            }
            Settings::default()
        });
        s.sanitise();
        s
    }

    pub fn save(&self, dir: &Path) -> anyhow::Result<()> {
        let good = |b: &[u8]| serde_json::from_slice::<Settings>(b).is_ok();
        write_atomic(&dir.join("settings.json"), &serde_json::to_vec_pretty(self)?, good)
    }

    pub fn sanitise(&mut self) {
        let fix = |v: &mut f32, lo: f32, hi: f32, d: f32| *v = if v.is_finite() { v.clamp(lo, hi) } else { d };
        fix(&mut self.fov, 70.0, 110.0, 90.0);
        fix(&mut self.sensitivity, 0.2, 3.0, 1.0);
        for v in [&mut self.master, &mut self.machines, &mut self.voices, &mut self.ambience, &mut self.interface] {
            fix(v, 0.0, 1.0, 1.0);
        }
        for v in [&mut self.camera_shake, &mut self.head_bob, &mut self.flashing] {
            fix(v, 0.0, 1.0, 1.0);
        }
        fix(&mut self.brightness, 0.6, 1.5, 1.0);
        fix(&mut self.quality.scale, 0.5, 1.0, 1.0);
        self.quality.shadow_lamps = self.quality.shadow_lamps.clamp(0, 16);
        self.subtitle_size = self.subtitle_size.min(2);
        self.text_size = self.text_size.min(2);
    }

    /// A size of lettering, in pixels of a 1080-high screen, at the chosen interface text size. The larger settings
    /// have a floor: 24 is 16 pixels on a 720-high screen.
    pub fn text(&self, px: f32) -> f32 {
        match self.text_size {
            0 => px,
            1 => (px * 1.2).max(24.0),
            _ => (px * 1.4).max(28.0),
        }
    }

    /// The camera's vertical field of view in radians.
    pub fn fov_vertical(&self) -> f32 {
        2.0 * ((self.fov.to_radians() * 0.5).tan() * 9.0 / 16.0).atan()
    }
    pub fn shake(&self) -> f32 {
        if self.reduced_motion { 0.0 } else { self.camera_shake }
    }
    pub fn bob(&self) -> f32 {
        if self.reduced_motion { 0.0 } else { self.head_bob }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ui::binds::{Act, Key};
    use winit::keyboard::KeyCode;

    fn scratch(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("headcount-{name}-{}", std::process::id()));
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    #[test]
    fn settings_come_back_and_a_broken_file_gives_defaults() {
        let dir = scratch("settings");
        let mut s = Settings { fov: 103.0, subtitle_plate: true, preset: Preset::Custom, ..Default::default() };
        s.quality.reflections = false;
        s.binds.rebind(Act::Use, Key::Code(KeyCode::KeyF));
        s.save(&dir).unwrap();
        assert_eq!(Settings::load(&dir), s);
        std::fs::write(dir.join("settings.json"), "{\"fov\": ").unwrap();
        let _ = std::fs::remove_file(dir.join("settings.bak"));
        assert_eq!(Settings::load(&dir), Settings::default());
        std::fs::write(dir.join("settings.json"), "{\"fov\": 500, \"not_a_setting\": 1}").unwrap();
        assert_eq!(Settings::load(&dir).fov, 110.0);
        let _ = std::fs::remove_dir_all(dir);
    }
}
