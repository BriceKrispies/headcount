//! What is seen of a game in progress: the place, the hands, the field kit and the readouts, put together.

use crate::show::Portrait;
use crate::stage::{Comfort, Stage};
use crate::ui::hud::{Hud, draw_hud};
use crate::ui::kit::{KitInput, KitView};
use crate::ui::settings::Settings;
use crate::{bake, shell};
use anyhow::Result;
use glam::{Vec2, Vec3};
use hc_render::{EnvPoint, Fonts, Gpu, Library, Renderer, Scene};
use hc_sim::{Content, Event, KitOp, Sim};
use std::path::{Path, PathBuf};
use std::sync::Arc;

pub struct View {
    pub assets: PathBuf,
    pub content: Arc<Content>,
    pub lib: Arc<Library>,
    pub fonts: Fonts,
    pub renderer: Renderer,
    pub stage: Stage,
    pub hud: Hud,
    pub kit: KitView,
    /// The level whose light is loaded.
    lit: String,
    kit_was_open: bool,
    /// How much of the case lid\'s shadow still lies over the picture after opening or closing it.
    lid: f32,
}

impl View {
    pub fn new(assets: &Path, gpu: Gpu, settings: &Settings, format: wgpu::TextureFormat) -> Result<View> {
        let content = Arc::new(Content::load(assets)?);
        let mut lib = Library::load(assets)?;
        for l in content.levels.values() {
            for m in shell::build(l, &lib.materials) {
                lib.add(m);
            }
        }
        let lib = Arc::new(lib);
        let mut fonts = Fonts::load(assets)?;
        let renderer = Renderer::new(gpu, lib.clone(), &mut fonts, assets, settings.quality, format)?;
        Ok(View {
            assets: assets.to_path_buf(),
            content,
            fonts,
            renderer,
            stage: {
                let mut stage = Stage::new(lib.clone());
                stage.portrait = Some(Portrait::load(&assets.join("textures/host"))?);
                stage
            },
            hud: Hud::default(),
            kit: KitView::new(assets),
            lib,
            lit: String::new(),
            kit_was_open: false,
            lid: 0.0,
        })
    }

    /// Load the baked light of the level the game is in, if it is not the one loaded.
    pub fn light(&mut self, sim: &Sim) {
        if self.lit == sim.level.id {
            return;
        }
        self.lit = sim.level.id.clone();
        match bake::load(&self.assets.join(format!("data/baked/{}.light", self.lit))) {
            Ok(v) => self.renderer.set_volumes(&v),
            Err(e) => log::warn!("{e:#}"),
        }
        let points: Vec<EnvPoint> = sim
            .level
            .rooms
            .iter()
            .map(|r| {
                let mid = (r.min + r.max) * 0.5;
                let up = ((r.max.y - r.min.y) * 0.5).clamp(1.2, 2.6);
                EnvPoint { pos: Vec3::new(mid.x, r.min.y + up, mid.z), min: r.min, max: r.max }
            })
            .collect();
        // Rooms are photographed with every lamp lit.
        let mut lit = Sim::load(sim.content.clone(), sim.s.clone());
        for (_, m) in lit.s.mechs.iter_mut().filter(|m| m.0.starts_with("light:")) {
            m.at = m.at.max(1.0);
        }
        let scene = self.stage.frame(&lit, &mut self.fonts, Vec3::ZERO, Vec2::ZERO, &Comfort::default(), 0.0);
        self.renderer.capture_rooms(&scene, &points);
        self.stage.cut();
    }

    pub fn events(&mut self, events: &[Event], sim: &Sim, settings: &Settings, t: f32) {
        self.stage.react(events);
        self.hud.events(events, sim, &settings.binds, t);
    }

    pub fn world(&mut self, sim: &Sim, eye: Vec3, look: Vec2, settings: &Settings, dt: f32) -> Scene {
        let comfort = Comfort {
            fov: settings.fov_vertical().to_degrees(),
            bob: settings.bob(),
            shake: settings.shake(),
            flash: settings.flashing,
            brightness: settings.brightness,
            contrast: settings.high_contrast,
        };
        self.stage.frame(sim, &mut self.fonts, eye, look, &comfort, dt)
    }

    /// The whole picture. Returns what was asked for in the field kit.
    #[allow(clippy::too_many_arguments)]
    pub fn game(
        &mut self,
        sim: &Sim,
        eye: Vec3,
        look: Vec2,
        settings: &Settings,
        input: &KitInput,
        size: (u32, u32),
        t: f32,
    ) -> (Scene, Vec<KitOp>) {
        let mut scene = self.world(sim, eye, look, settings, input.dt);
        let mut ops = vec![];
        if sim.s.kit_open {
            ops = self.kit.frame(sim, &self.lib, &mut self.fonts, input, size, settings, &mut scene);
        }
        if sim.s.kit_open != self.kit_was_open {
            self.kit_was_open = sim.s.kit_open;
            scene.cut = true;
            self.lid = 1.0;
        }
        // The lid's shadow passes over the picture, so neither way is a hard cut.
        scene.fade = scene.fade.max(self.lid * 0.85);
        self.lid = (self.lid - input.dt * 5.0).max(0.0);
        draw_hud(&mut self.hud, &mut scene.ui, &mut self.fonts, size, sim, settings, &settings.binds, t);
        (scene, ops)
    }
}
