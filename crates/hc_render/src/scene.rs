use crate::{ModelId, Ui, WorldUi};
use bytemuck::{Pod, Zeroable};
use glam::{Mat4, Vec3, Vec4};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

#[derive(Clone, Copy, Debug)]
pub struct Camera {
    pub eye: Vec3,
    pub forward: Vec3,
    pub up: Vec3,
    /// Vertical field of view in radians.
    pub fov: f32,
    /// Field of view of first-person objects.
    pub fp_fov: f32,
}

impl Default for Camera {
    fn default() -> Self {
        Camera { eye: Vec3::ZERO, forward: Vec3::NEG_Z, up: Vec3::Y, fov: 1.0, fp_fov: 0.9 }
    }
}

impl Camera {
    pub fn view(&self) -> Mat4 {
        glam::camera::rh::view::look_to_mat4(self.eye, self.forward, self.up)
    }
}

/// One model to draw.
#[derive(Clone, Debug)]
pub struct Draw {
    pub model: ModelId,
    pub transform: Mat4,
    /// Node matrices in model space; absent for the rest pose.
    pub nodes: Option<Arc<Vec<Mat4>>>,
    /// The same key next frame means the same object, which gives it motion vectors. 0 for things that never move.
    pub key: u64,
    pub first_person: bool,
    pub shadow: bool,
    /// Multiplies the emission of its lamps.
    pub glow: f32,
    /// Amber outline light for things that can be used.
    pub highlight: f32,
    /// Bit i hides node i with everything on it.
    pub hidden: u64,
}

impl Draw {
    pub fn new(model: ModelId, transform: Mat4) -> Draw {
        Draw {
            model,
            transform,
            nodes: None,
            key: 0,
            first_person: false,
            shadow: true,
            glow: 1.0,
            highlight: 0.0,
            hidden: 0,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Light {
    pub pos: Vec3,
    pub color: Vec3,
    pub range: f32,
    /// Radius of the glowing part: softens shadows and widens highlights.
    pub radius: f32,
    /// Direction and the cosines of the inner and outer cone angles; None shines all round.
    pub spot: Option<(Vec3, f32, f32)>,
    /// 0 casts no shadow; higher wins the shadow budget first.
    pub shadow: u8,
    /// How strongly it lights the haze.
    pub fog: f32,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct Particle {
    pub pos: Vec3,
    pub size: f32,
    pub color: Vec4,
    pub vel: Vec3,
    /// 0 lit smoke, 1 spark streak, 2 glow, 3 dust, 4 arc segment from pos to pos + vel.
    pub kind: f32,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct Puff {
    pub pos: Vec3,
    pub radius: f32,
    pub amount: f32,
    pub pad: [f32; 3],
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, Pod, Zeroable)]
pub struct Flap {
    /// What the tile shows now and what it is turning to: a grey level 0..255 or a character code.
    pub from: u32,
    pub to: u32,
    /// 0 shows `from`, 1 shows `to`.
    pub turn: f32,
    pub pad: f32,
}

#[derive(Clone, Debug)]
pub struct Board {
    /// Centre of the board; tiles face +Z.
    pub transform: Mat4,
    pub columns: u32,
    pub rows: u32,
    pub tile: (f32, f32),
    pub gap: f32,
    pub glow: f32,
    pub letters: bool,
    pub tint: Vec3,
    pub flaps: Vec<Flap>,
}

/// Air, sky and grade of the place the camera is in.
#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
#[serde(default)]
pub struct Look {
    pub exposure: f32,
    pub wet: f32,
    pub fog: f32,
    pub fog_color: [f32; 3],
    pub fog_height: f32,
    pub fog_floor: f32,
    pub fog_far: f32,
    pub ambient: [f32; 3],
    pub bounce: f32,
    pub planet_dir: [f32; 3],
    pub planet_size: f32,
    pub sun_dir: [f32; 3],
    pub sun: f32,
    pub ring: [f32; 4],
    pub bloom: f32,
    pub vignette: f32,
    pub grain: f32,
    pub tint: [f32; 3],
    pub desaturate: f32,
}

impl Default for Look {
    fn default() -> Self {
        Look {
            exposure: 2.0,
            wet: 0.85,
            fog: 0.005,
            fog_color: [0.0; 3],
            fog_height: 0.12,
            fog_floor: 0.0,
            fog_far: 70.0,
            ambient: [0.007, 0.008, 0.011],
            bounce: 0.8,
            planet_dir: [-0.55, 0.05, -0.8],
            planet_size: 0.62,
            sun_dir: [0.4, 0.75, 0.35],
            sun: 1.0,
            ring: [0.18, 0.93, 0.32, 0.8],
            bloom: 0.055,
            vignette: 0.85,
            grain: 0.028,
            tint: [1.0; 3],
            desaturate: 0.12,
        }
    }
}

#[derive(Clone, Debug, Default)]
pub struct Scene {
    pub camera: Camera,
    pub time: f32,
    pub draws: Vec<Draw>,
    pub lights: Vec<Light>,
    pub boards: Vec<Board>,
    pub particles: Vec<Particle>,
    pub puffs: Vec<Puff>,
    pub look: Look,
    pub world_ui: WorldUi,
    pub fp_ui: WorldUi,
    pub ui: Ui,
    /// 0..1 darkens to black; 0..1 reddens the edges; pixels of blur; lens distortion.
    pub fade: f32,
    pub hurt: f32,
    pub blur: f32,
    pub warp: f32,
    /// A jump of the camera: do not blend with the last frame.
    pub cut: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Quality {
    /// Fraction of the output resolution the world is drawn at.
    pub scale: f32,
    pub reflections: bool,
    pub occlusion: bool,
    pub haze: bool,
    pub contact: bool,
    /// Lamps with shadows: 4, 8 or 16 thousandths of the atlas each.
    pub shadow_lamps: u32,
}

impl Default for Quality {
    fn default() -> Self {
        Quality { scale: 1.0, reflections: true, occlusion: true, haze: true, contact: true, shadow_lamps: 12 }
    }
}

/// Baked light of one room: a grid of first-order spherical harmonics.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ProbeVolume {
    pub min: Vec3,
    pub max: Vec3,
    pub dims: [u32; 3],
    pub scale: f32,
    /// Per probe: red (L0, L1x, L1y, L1z), then green, then blue.
    pub data: Vec<[[f32; 4]; 3]>,
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
pub struct EnvPoint {
    pub pos: Vec3,
    pub min: Vec3,
    pub max: Vec3,
}
