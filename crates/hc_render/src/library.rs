//! Every model and texture on the GPU: one vertex buffer, one index buffer, three texture arrays.

use crate::Gpu;
use anyhow::{Context, Result};
use bytemuck::{Pod, Zeroable};
use hc_asset::{Material, MaterialRef, Materials, Model, load_model, packed};
use rayon::prelude::*;
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use wgpu::util::DeviceExt;
use wgpu::*;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct ModelId(pub u32);

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct GpuMaterial {
    tint: [f32; 3],
    emit: f32,
    rough: [f32; 2],
    metal: f32,
    uv: f32,
    under: [f32; 3],
    under_rough: f32,
    under_metal: f32,
    has_under: f32,
    nrm: f32,
    opacity: f32,
    cls: u32,
    layer: u32,
    wet: f32,
    pad: f32,
}

/// CPU side, shared with whoever poses the models.
pub struct Library {
    pub models: Vec<Arc<Model>>,
    pub names: HashMap<String, ModelId>,
    pub materials: Materials,
}

impl Library {
    /// Load every GLB under `assets/models`. Broken files are reported and left out.
    pub fn load(assets: &Path) -> Result<Library> {
        let materials = Materials::load(&assets.join("data/materials.json"))?;
        let prepared = assets.join("models.bin");
        if hc_files::exists(&prepared) {
            let models: Vec<_> = packed::read(&hc_files::read(&prepared)?)?.into_iter().map(Arc::new).collect();
            return Ok(Library { names: names(&models), models, materials });
        }
        let root = assets.join("models");
        let mut files = Vec::new();
        collect(&root, &mut files)?;
        files.sort();
        let loaded: Vec<_> = files
            .par_iter()
            .map(|p| {
                let name = p.strip_prefix(&root).unwrap_or(p).with_extension("").to_string_lossy().replace('\\', "/");
                load_model(p, &name, &materials)
            })
            .collect();
        let mut models = Vec::new();
        for m in loaded {
            match m {
                Ok(m) => models.push(Arc::new(m)),
                Err(e) => log::error!("model left out: {e:#}"),
            }
        }
        Ok(Library { names: names(&models), models, materials })
    }
    /// Take in a model made at run time, before the renderer is created.
    pub fn add(&mut self, model: Model) -> ModelId {
        let id = ModelId(self.models.len() as u32);
        self.names.insert(model.name.clone(), id);
        self.models.push(Arc::new(model));
        id
    }
    pub fn id(&self, name: &str) -> Option<ModelId> {
        self.names.get(name).copied()
    }
    pub fn model(&self, id: ModelId) -> &Arc<Model> {
        &self.models[id.0 as usize]
    }
}

fn names(models: &[Arc<Model>]) -> HashMap<String, ModelId> {
    models.iter().enumerate().map(|(i, m)| (m.name.clone(), ModelId(i as u32))).collect()
}

fn collect(dir: &Path, out: &mut Vec<PathBuf>) -> Result<()> {
    for e in std::fs::read_dir(dir).with_context(|| dir.display().to_string())? {
        let p = e?.path();
        if p.is_dir() {
            collect(&p, out)?;
        } else if p.extension().is_some_and(|x| x == "glb") {
            out.push(p);
        }
    }
    Ok(())
}

pub(crate) struct Buffers {
    pub vertices: Buffer,
    pub indices: Buffer,
    /// Per model: first index and base vertex.
    pub ranges: Vec<(u32, i32)>,
    pub materials: Buffer,
    pub color: TextureView,
    /// The normals of every set, then their occlusion, roughness and metal.
    pub normal: TextureView,
    pub planet: TextureView,
    pub stars: TextureView,
    /// Per model, per own material: base colour, normal, roughness.
    pub own: Vec<Vec<[TextureView; 3]>>,
    pub plain: [TextureView; 3],
}

impl Buffers {
    pub fn new(gpu: &Gpu, lib: &Library, assets: &Path) -> Result<Buffers> {
        let d = &gpu.device;
        let (mut v, mut i, mut ranges) = (Vec::<u8>::new(), Vec::<u32>::new(), Vec::new());
        let mut base = 0i32;
        for m in &lib.models {
            ranges.push((i.len() as u32, base));
            v.extend_from_slice(bytemuck::cast_slice(&m.vertices));
            i.extend_from_slice(&m.indices);
            base += m.vertices.len() as i32;
        }
        let buf = |label, contents: &[u8], usage| {
            d.create_buffer_init(&util::BufferInitDescriptor { label: Some(label), contents, usage })
        };
        let mut sets: Vec<&str> = lib.materials.list.iter().map(|m| m.tex.as_str()).collect();
        sets.sort();
        sets.dedup();
        let mats: Vec<GpuMaterial> = lib.materials.list.iter().map(|m| pack(m, &sets)).collect();
        let one = |c: [u8; 4], f| gpu.image("plain", f, 1, 1, c.to_vec());
        let picture = |p: &str, f, c: [u8; 4]| match open(&assets.join("textures/space").join(p)) {
            Ok(i) => {
                let i = i.to_rgba8();
                gpu.image(p, f, i.width(), i.height(), i.into_raw())
            }
            Err(_) => one(c, f),
        };
        let (srgb, unorm) = (TextureFormat::Rgba8UnormSrgb, TextureFormat::Rgba8Unorm);
        // Pictures are decoded by every core, a few at a time, and handed to the card by this thread.
        let own = lib.models.iter().flat_map(|m| m.textured.iter().map(|t| (&t.name, [&t.color, &t.normal, &t.orm])));
        let own: Vec<_> = own.collect();
        let mut views = Vec::with_capacity(own.len());
        for some in own.chunks(8) {
            let read = |i: &Option<hc_asset::Image>| {
                let i = image::load_from_memory(&i.as_ref()?.file).ok()?.into_rgba8();
                let (w, h) = i.dimensions();
                Some(Gpu::mips(i.into_raw(), w, h))
            };
            let made: Vec<_> = some.par_iter().map(|(_, three)| three.map(read)).collect();
            for ((name, _), [c, n, o]) in some.iter().zip(made) {
                let up = |m: Option<_>, f, plain| m.map_or_else(|| one(plain, f), |m| gpu.image_of(name, f, m));
                views.push([
                    up(c, srgb, [200; 4]),
                    up(n, unorm, [128, 128, 255, 255]),
                    up(o, unorm, [255, 140, 0, 255]),
                ]);
            }
        }
        let mut views = views.into_iter();
        let own = lib.models.iter().map(|m| views.by_ref().take(m.textured.len()).collect()).collect();
        Ok(Buffers {
            vertices: buf("vertices", &v, BufferUsages::VERTEX),
            indices: buf("indices", bytemuck::cast_slice(&i), BufferUsages::INDEX),
            ranges,
            materials: buf("materials", bytemuck::cast_slice(&mats), BufferUsages::STORAGE),
            color: layers(gpu, assets, &sets, &[("color.jpg", [255; 4])], srgb),
            normal: layers(
                gpu,
                assets,
                &sets,
                &[("normal.jpg", [128, 128, 255, 255]), ("orm.jpg", [255, 150, 0, 255])],
                unorm,
            ),
            planet: picture("planet_color.jpg", srgb, [40, 80, 130, 255]),
            stars: picture("stars.jpg", srgb, [0, 0, 0, 255]),
            own,
            plain: [one([255; 4], srgb), one([128, 128, 255, 255], unorm), one([255, 150, 0, 255], unorm)],
        })
    }

    pub fn own_views(&self, model: ModelId, mat: MaterialRef) -> &[TextureView; 3] {
        match mat {
            MaterialRef::Own(k) => &self.own[model.0 as usize][k as usize],
            MaterialRef::Shared(_) => &self.plain,
        }
    }
}

fn pack(m: &Material, sets: &[&str]) -> GpuMaterial {
    GpuMaterial {
        tint: m.tint,
        emit: m.emit,
        rough: m.rough,
        metal: m.metal,
        uv: m.uv,
        under: m.under.as_ref().map_or([0.0; 3], |u| u.tint),
        under_rough: m.under.as_ref().map_or(0.0, |u| u.rough),
        under_metal: m.under.as_ref().map_or(0.0, |u| u.metal),
        has_under: if m.under.is_some() { 1.0 } else { 0.0 },
        nrm: m.nrm,
        opacity: m.opacity,
        cls: m.cls as u32,
        layer: sets.binary_search(&m.tex.as_str()).unwrap_or(0) as u32,
        wet: m.wet,
        pad: 0.0,
    }
}

const SIDE: u32 = 1024;

fn open(p: &Path) -> Result<image::DynamicImage> {
    Ok(image::load_from_memory(&hc_files::read(p)?)?)
}

/// One picture of every set after another, for each kind of picture.
fn layers(gpu: &Gpu, assets: &Path, sets: &[&str], kinds: &[(&str, [u8; 4])], format: TextureFormat) -> TextureView {
    let jobs: Vec<_> = kinds.iter().flat_map(|k| sets.iter().map(move |s| (*s, *k))).collect();
    let tex = gpu.device.create_texture(&TextureDescriptor {
        label: Some(kinds[0].0),
        size: Extent3d { width: SIDE, height: SIDE, depth_or_array_layers: jobs.len() as u32 },
        mip_level_count: SIDE.ilog2() + 1,
        sample_count: 1,
        dimension: TextureDimension::D2,
        format,
        usage: TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST,
        view_formats: &[],
    });
    let read = |(set, (file, plain)): &(&str, (&str, [u8; 4]))| {
        let rgba = match open(&assets.join("textures").join(set).join(file)) {
            Ok(i) if i.width() == SIDE && i.height() == SIDE => i.into_rgba8().into_raw(),
            Ok(i) => {
                image::imageops::resize(&i.to_rgba8(), SIDE, SIDE, image::imageops::FilterType::Triangle).into_raw()
            }
            Err(_) => plain.repeat((SIDE * SIDE) as usize),
        };
        Gpu::mips(rgba, SIDE, SIDE)
    };
    for (k, some) in jobs.chunks(8).enumerate() {
        let made: Vec<_> = some.par_iter().map(read).collect();
        for (l, mips) in made.iter().enumerate() {
            for (m, (w, h, data)) in mips.iter().enumerate() {
                gpu.write(&tex, m as u32, (k * 8 + l) as u32, (*w, *h), data);
            }
        }
    }
    tex.create_view(&TextureViewDescriptor { dimension: Some(TextureViewDimension::D2Array), ..Default::default() })
}
