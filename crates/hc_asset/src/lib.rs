//! GLB files to flat runtime data: a tree of named nodes, primitives hung on them, an optional skin and clips.

mod load;
mod material;
pub mod packed;
mod pose;

pub use load::load_model;
pub use material::{Class, Material, Materials, Under};
pub use pose::Pose;

use bytemuck::{Pod, Zeroable};
use glam::{Mat4, Quat, Vec3};
use serde::{Deserialize, Serialize};

#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub struct Vertex {
    pub position: [f32; 3],
    pub normal: [i8; 4],
    pub uv: [f32; 2],
    /// Masks: occlusion, edge wear, grime, tint strength.
    pub color: [u8; 4],
    pub joints: [u8; 4],
    pub weights: [u8; 4],
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Node {
    pub name: String,
    pub parent: Option<usize>,
    pub translation: Vec3,
    pub rotation: Quat,
    pub scale: Vec3,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Primitive {
    pub node: usize,
    pub skinned: bool,
    /// Index into the material table, or into `Model::textured` for materials that carry their own images.
    pub material: MaterialRef,
    pub first_index: u32,
    pub index_count: u32,
    pub min: Vec3,
    pub max: Vec3,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum MaterialRef {
    Shared(u32),
    Own(u32),
}

/// A material whose images are baked into the model file (faces, posters).
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Textured {
    pub name: String,
    pub color: Option<Image>,
    pub normal: Option<Image>,
    pub orm: Option<Image>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Image {
    /// The picture file, decoded only when it goes to the graphics card.
    pub file: Vec<u8>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Joint {
    pub node: usize,
    pub inverse_bind: Mat4,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct Track {
    pub node: usize,
    pub times: Vec<f32>,
    pub translations: Vec<Vec3>,
    pub rotations: Vec<Quat>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Clip {
    pub name: String,
    pub duration: f32,
    pub tracks: Vec<Track>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Model {
    pub name: String,
    /// Parents always come before their children.
    pub nodes: Vec<Node>,
    pub primitives: Vec<Primitive>,
    #[serde(skip)]
    pub vertices: Vec<Vertex>,
    #[serde(skip)]
    pub indices: Vec<u32>,
    pub joints: Vec<Joint>,
    #[serde(skip)]
    pub clips: Vec<Clip>,
    pub textured: Vec<Textured>,
    pub min: Vec3,
    pub max: Vec3,
}

impl Model {
    pub fn node(&self, name: &str) -> Option<usize> {
        self.nodes.iter().position(|n| n.name == name)
    }
    pub fn clip(&self, name: &str) -> Option<usize> {
        self.clips.iter().position(|c| c.name == name)
    }
}
