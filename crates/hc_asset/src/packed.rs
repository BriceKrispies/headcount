//! All models in one compact file, for the browser version.
//!
//! Numbers are kept as differences between neighbours, split into planes of like bytes, which a general compressor
//! then shrinks well. Pictures stay the JPEG or PNG files they are.

use crate::*;
use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize)]
struct Head {
    /// Without vertices, indices and clips.
    model: Model,
    vertices: usize,
    indices: usize,
    clips: Vec<ClipHead>,
    /// Steps per metre of stored positions.
    grain: f32,
}

#[derive(Serialize, Deserialize)]
struct ClipHead {
    name: String,
    duration: f32,
    /// Node, then how many times, translations and rotations.
    tracks: Vec<[usize; 4]>,
}

const UV: f32 = 8192.0;
const TIME: f32 = 6000.0;
const SHIFT: f32 = 16384.0;
const TURN: f32 = 32000.0;

fn put(out: &mut Vec<u8>, values: impl Iterator<Item = i32>) {
    let mut last = 0i32;
    let d: Vec<[u8; 4]> = values
        .map(|v| {
            let d = v.wrapping_sub(last);
            last = v;
            ((d << 1) ^ (d >> 31)).to_le_bytes()
        })
        .collect();
    for plane in 0..4 {
        out.extend(d.iter().map(|b| b[plane]));
    }
}

fn get(rest: &mut &[u8], n: usize) -> Result<Vec<i32>> {
    ensure!(rest.len() / 4 >= n, "the models are cut short");
    let (b, r) = rest.split_at(n * 4);
    *rest = r;
    let mut last = 0i32;
    Ok((0..n)
        .map(|i| {
            let z = u32::from_le_bytes([b[i], b[n + i], b[2 * n + i], b[3 * n + i]]);
            last = last.wrapping_add((z >> 1) as i32 ^ -((z & 1) as i32));
            last
        })
        .collect())
}

fn step(v: f32, grain: f32) -> i32 {
    (v * grain).round() as i32
}

pub fn write(models: &[impl std::borrow::Borrow<Model>]) -> Result<Vec<u8>> {
    let heads: Vec<Head> = models
        .iter()
        .map(|m| {
            let m: &Model = m.borrow();
            Head {
                model: Model {
                    name: m.name.clone(),
                    nodes: m.nodes.clone(),
                    primitives: m.primitives.clone(),
                    joints: m.joints.clone(),
                    textured: m.textured.clone(),
                    vertices: vec![],
                    indices: vec![],
                    clips: vec![],
                    min: m.min,
                    max: m.max,
                },
                vertices: m.vertices.len(),
                indices: m.indices.len(),
                clips: m
                    .clips
                    .iter()
                    .map(|c| ClipHead {
                        name: c.name.clone(),
                        duration: c.duration,
                        tracks: c
                            .tracks
                            .iter()
                            .map(|t| [t.node, t.times.len(), t.translations.len(), t.rotations.len()])
                            .collect(),
                    })
                    .collect(),
                // Things held close to the eye need the finer steps.
                grain: if (m.max - m.min).max_element() < 6.0 { 32768.0 } else { 8192.0 },
            }
        })
        .collect();
    let head = bincode::serde::encode_to_vec(&heads, bincode::config::standard())?;
    let mut out = (head.len() as u32).to_le_bytes().to_vec();
    out.extend(head);
    for (m, h) in models.iter().zip(&heads) {
        let m: &Model = m.borrow();
        let v = &m.vertices;
        for c in 0..3 {
            put(&mut out, v.iter().map(|v| step(v.position[c], h.grain)));
        }
        for c in 0..2 {
            put(&mut out, v.iter().map(|v| step(v.uv[c], UV)));
        }
        for f in [
            |v: &Vertex| v.normal.map(|n| n as u8),
            |v: &Vertex| v.color,
            |v: &Vertex| v.joints,
            |v: &Vertex| v.weights,
        ] {
            for c in 0..4 {
                out.extend(v.iter().map(|v| f(v)[c]));
            }
        }
        put(&mut out, m.indices.iter().map(|i| *i as i32));
        for t in m.clips.iter().flat_map(|c| &c.tracks) {
            put(&mut out, t.times.iter().map(|v| step(*v, TIME)));
            for c in 0..3 {
                put(&mut out, t.translations.iter().map(|v| step(v[c], SHIFT)));
            }
            for c in 0..4 {
                put(&mut out, t.rotations.iter().map(|q| step(q.to_array()[c], TURN)));
            }
        }
    }
    Ok(out)
}

pub fn read(bytes: &[u8]) -> Result<Vec<Model>> {
    let n = u32::from_le_bytes(bytes.get(..4).context("no models")?.try_into()?) as usize;
    let head = bytes.get(4..4 + n).context("the models are cut short")?;
    let (heads, _): (Vec<Head>, _) = bincode::serde::decode_from_slice(head, bincode::config::standard())?;
    let mut rest = &bytes[4 + n..];
    let rest = &mut rest;
    let mut models = Vec::with_capacity(heads.len());
    for h in heads {
        let n = h.vertices;
        let p = [get(rest, n)?, get(rest, n)?, get(rest, n)?];
        let uv = [get(rest, n)?, get(rest, n)?];
        ensure!(rest.len() / 16 >= n, "the models are cut short");
        let (b, r) = rest.split_at(n * 16);
        *rest = r;
        let four = |k: usize, i: usize| [0, 1, 2, 3].map(|c| b[(k * 4 + c) * n + i]);
        let mut m = h.model;
        m.vertices = (0..n)
            .map(|i| Vertex {
                position: [0, 1, 2].map(|c| p[c][i] as f32 / h.grain),
                uv: [0, 1].map(|c| uv[c][i] as f32 / UV),
                normal: four(0, i).map(|v| v as i8),
                color: four(1, i),
                joints: four(2, i),
                weights: four(3, i),
            })
            .collect();
        m.indices = get(rest, h.indices)?.into_iter().map(|i| i as u32).collect();
        ensure!(m.indices.iter().all(|i| (*i as usize) < n), "{}: a corner is missing", m.name);
        for c in h.clips {
            let mut tracks = Vec::with_capacity(c.tracks.len());
            for [node, times, shifts, turns] in c.tracks {
                ensure!(node < m.nodes.len(), "{}: a part is missing", m.name);
                let times = get(rest, times)?.into_iter().map(|v| v as f32 / TIME).collect();
                let t = [get(rest, shifts)?, get(rest, shifts)?, get(rest, shifts)?];
                let q = [get(rest, turns)?, get(rest, turns)?, get(rest, turns)?, get(rest, turns)?];
                tracks.push(Track {
                    node,
                    times,
                    translations: (0..shifts).map(|i| Vec3::from([0, 1, 2].map(|c| t[c][i] as f32 / SHIFT))).collect(),
                    rotations: (0..turns)
                        .map(|i| Quat::from_array([0, 1, 2, 3].map(|c| q[c][i] as f32)).normalize())
                        .collect(),
                });
            }
            m.clips.push(Clip { name: c.name, duration: c.duration, tracks });
        }
        models.push(m);
    }
    Ok(models)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_figure_survives_packing() {
        let assets = std::path::Path::new("../../assets");
        let materials = Materials::load(&assets.join("data/materials.json")).unwrap();
        let m = load_model(&assets.join("models/people/ivo.glb"), "ivo", &materials).unwrap();
        let bytes = write(std::slice::from_ref(&m)).unwrap();
        let r = &read(&bytes).unwrap()[0];
        assert_eq!((&m.indices, m.joints.len(), m.clips.len()), (&r.indices, r.joints.len(), r.clips.len()));
        let far = |a: [f32; 3], b: [f32; 3]| (Vec3::from(a) - Vec3::from(b)).length();
        assert!(m.vertices.iter().zip(&r.vertices).all(|(a, b)| far(a.position, b.position) < 1e-4));
        for (a, b) in m.clips.iter().zip(&r.clips) {
            for (a, b) in a.tracks.iter().zip(&b.tracks) {
                assert!(a.rotations.iter().zip(&b.rotations).all(|(a, b)| a.dot(*b).abs() > 0.99999));
            }
        }
        assert!(read(&bytes[..bytes.len() - 1]).is_err());
    }
}
