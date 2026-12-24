use crate::*;
use anyhow::{Context, Result, bail};
use gltf::animation::util::ReadOutputs;
use std::path::Path;

pub fn load_model(path: &Path, name: &str, materials: &Materials) -> Result<Model> {
    read(path, name, materials).with_context(|| path.display().to_string())
}

fn read(path: &Path, name: &str, materials: &Materials) -> Result<Model> {
    let file = gltf::Gltf::open(path)?;
    let blob = file.blob.as_deref().context("no binary chunk")?;
    let doc = &file.document;
    // Nodes in an order where a parent precedes its children; `slot` maps the file's index to ours.
    let mut slot = vec![usize::MAX; doc.nodes().count()];
    let mut nodes = Vec::new();
    let mut sources = Vec::new();
    let mut todo: Vec<(gltf::Node, Option<usize>)> = Vec::new();
    for s in doc.scenes() {
        todo.extend(s.nodes().map(|n| (n, None)));
    }
    todo.reverse();
    while let Some((n, parent)) = todo.pop() {
        let (t, r, s) = n.transform().decomposed();
        slot[n.index()] = nodes.len();
        nodes.push(Node {
            name: n.name().unwrap_or("").to_string(),
            parent,
            translation: t.into(),
            rotation: Quat::from_array(r),
            scale: s.into(),
        });
        let me = nodes.len() - 1;
        todo.extend(n.children().map(|c| (c, Some(me))));
        sources.push(n);
    }
    let mut m = Model {
        name: name.to_string(),
        nodes,
        primitives: vec![],
        vertices: vec![],
        indices: vec![],
        joints: vec![],
        clips: vec![],
        textured: vec![],
        min: Vec3::splat(f32::MAX),
        max: Vec3::splat(f32::MIN),
    };
    let rest = Pose::rest(&m);
    for (i, n) in sources.iter().enumerate() {
        let Some(mesh) = n.mesh() else { continue };
        for p in mesh.primitives() {
            primitive(&mut m, &p, i, n.skin().is_some(), blob, materials, &rest)?;
        }
    }
    if m.primitives.is_empty() {
        (m.min, m.max) = (Vec3::ZERO, Vec3::ZERO);
    }
    if let Some(skin) = doc.skins().next() {
        let r = skin.reader(|_| Some(blob));
        let bind: Vec<Mat4> = r
            .read_inverse_bind_matrices()
            .map(|b| b.map(|b| Mat4::from_cols_array_2d(&b)).collect())
            .unwrap_or_default();
        m.joints = skin
            .joints()
            .enumerate()
            .map(|(k, j)| Joint { node: slot[j.index()], inverse_bind: bind.get(k).copied().unwrap_or(Mat4::IDENTITY) })
            .collect();
        if m.joints.len() > 255 {
            bail!("{} joints; the limit is 255", m.joints.len());
        }
    }
    m.clips = doc.animations().map(|a| clip(&a, blob, &slot)).collect();
    Ok(m)
}

fn primitive(
    m: &mut Model,
    p: &gltf::Primitive,
    node: usize,
    skinned: bool,
    blob: &[u8],
    materials: &Materials,
    rest: &Pose,
) -> Result<()> {
    let mat = p.material();
    let name = mat.name().context("unnamed material")?;
    let material = if name.starts_with("tex_") {
        let k = match m.textured.iter().position(|t| t.name == name) {
            Some(k) => k,
            None => {
                m.textured.push(textured(&mat, name, blob)?);
                m.textured.len() - 1
            }
        };
        MaterialRef::Own(k as u32)
    } else {
        MaterialRef::Shared(
            materials.index(name).with_context(|| format!("material '{name}' is not in the vocabulary"))?,
        )
    };
    let r = p.reader(|_| Some(blob));
    let pos: Vec<[f32; 3]> = r.read_positions().context("no positions")?.collect();
    let nrm: Vec<[f32; 3]> = r.read_normals().context("no normals")?.collect();
    let uv: Vec<[f32; 2]> = r.read_tex_coords(0).map(|u| u.into_f32().collect()).unwrap_or_default();
    let col: Vec<[u8; 4]> = r.read_colors(0).map(|c| c.into_rgba_u8().collect()).unwrap_or_default();
    let joints: Vec<[u16; 4]> = r.read_joints(0).map(|j| j.into_u16().collect()).unwrap_or_default();
    let weights: Vec<[f32; 4]> = r.read_weights(0).map(|w| w.into_f32().collect()).unwrap_or_default();
    let base = m.vertices.len() as u32;
    let (mut min, mut max) = (Vec3::splat(f32::MAX), Vec3::splat(f32::MIN));
    for i in 0..pos.len() {
        let v = Vec3::from(pos[i]);
        if !v.is_finite() {
            bail!("vertex {i} of '{name}' is not finite");
        }
        (min, max) = (min.min(v), max.max(v));
        let n = nrm[i].map(|v| (v.clamp(-1.0, 1.0) * 127.0).round() as i8);
        m.vertices.push(Vertex {
            position: pos[i],
            normal: [n[0], n[1], n[2], 0],
            uv: uv.get(i).copied().unwrap_or_default(),
            color: col.get(i).copied().unwrap_or([255, 0, 0, 255]),
            joints: joints.get(i).map_or([0; 4], |j| j.map(|v| v.min(255) as u8)),
            weights: weights.get(i).map_or([255, 0, 0, 0], quantize),
        });
    }
    let first = m.indices.len() as u32;
    m.indices.extend(r.read_indices().context("no indices")?.into_u32().map(|i| i + base));
    let world = if skinned { Mat4::IDENTITY } else { rest.world[node] };
    for c in 0..8 {
        let q = Vec3::new(
            if c & 1 == 0 { min.x } else { max.x },
            if c & 2 == 0 { min.y } else { max.y },
            if c & 4 == 0 { min.z } else { max.z },
        );
        let q = world.transform_point3(q);
        (m.min, m.max) = (m.min.min(q), m.max.max(q));
    }
    let index_count = m.indices.len() as u32 - first;
    m.primitives.push(Primitive { node, skinned, material, first_index: first, index_count, min, max });
    Ok(())
}

fn quantize(w: &[f32; 4]) -> [u8; 4] {
    let sum = w.iter().sum::<f32>().max(1e-6);
    let mut q = w.map(|v| (v / sum * 255.0).round() as i32);
    q[0] += 255 - q.iter().sum::<i32>();
    q.map(|v| v.clamp(0, 255) as u8)
}

fn textured(mat: &gltf::Material, name: &str, blob: &[u8]) -> Result<Textured> {
    let get = |t: Option<gltf::Texture>| -> Result<Option<Image>> {
        let Some(t) = t else { return Ok(None) };
        let gltf::image::Source::View { view, .. } = t.source().source() else { bail!("image outside the file") };
        let file = blob[view.offset()..view.offset() + view.length()].to_vec();
        image::guess_format(&file)?;
        Ok(Some(Image { file }))
    };
    let pbr = mat.pbr_metallic_roughness();
    Ok(Textured {
        name: name.to_string(),
        color: get(pbr.base_color_texture().map(|t| t.texture()))?,
        normal: get(mat.normal_texture().map(|t| t.texture()))?,
        orm: get(pbr.metallic_roughness_texture().map(|t| t.texture()))?,
    })
}

fn clip(a: &gltf::Animation, blob: &[u8], slot: &[usize]) -> Clip {
    let mut tracks: Vec<Track> = Vec::new();
    let mut duration = 0.0f32;
    for c in a.channels() {
        let node = slot[c.target().node().index()];
        let r = c.reader(|_| Some(blob));
        let (Some(times), Some(out)) = (r.read_inputs(), r.read_outputs()) else { continue };
        let times: Vec<f32> = times.collect();
        duration = duration.max(times.last().copied().unwrap_or(0.0));
        let mut t = Track { node, times, ..Default::default() };
        match out {
            ReadOutputs::Rotations(q) => t.rotations = q.into_f32().map(Quat::from_array).collect(),
            ReadOutputs::Translations(v) => t.translations = v.map(Vec3::from).collect(),
            _ => continue,
        }
        tracks.push(t);
    }
    Clip { name: a.name().unwrap_or("").to_string(), duration, tracks }
}
