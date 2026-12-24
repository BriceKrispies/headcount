//! Sorts lamps into view clusters and hands out room in the shadow atlas.

use crate::Light;
use bytemuck::{Pod, Zeroable};
use glam::{Mat4, Vec3, Vec4};

pub const CLUSTERS: usize = 16 * 9 * 24;
pub const PER_CLUSTER: usize = 24;
pub const MAX_LIGHTS: usize = 256;
pub const ATLAS: u32 = 4096;
pub const MAX_VIEWS: usize = 64;

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
pub struct GpuLight {
    pos: Vec3,
    range: f32,
    color: Vec3,
    radius: f32,
    dir: Vec3,
    cos_outer: f32,
    cos_inner: f32,
    shadow: i32,
    kind: u32,
    fog: f32,
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
pub struct ShadowView {
    pub m: Mat4,
    pub rect: Vec4,
    pub info: Vec4,
}

pub struct ShadowPass {
    pub view: ShadowView,
    pub tile: (u32, u32, u32),
    pub center: Vec3,
    pub range: f32,
    pub dir: Vec3,
    /// Cosine of the half-angle of a cone that holds the whole view.
    pub cone: f32,
}

/// Lamps that can be seen, nearest and strongest first, and the shadow views they were given.
pub fn prepare(lights: &[Light], eye: Vec3, forward: Vec3, budget: u32) -> (Vec<GpuLight>, Vec<ShadowPass>) {
    let mut order: Vec<(f32, &Light)> = lights
        .iter()
        .filter(|l| l.color.max_element() > 1e-4 && l.range > 0.0)
        .filter(|l| (l.pos - eye).dot(forward) > -l.range - 2.0)
        .map(|l| ((l.pos - eye).length() - l.range, l))
        .collect();
    order.sort_by(|a, b| a.0.total_cmp(&b.0));
    order.truncate(MAX_LIGHTS);
    let mut rank: Vec<usize> = (0..order.len()).filter(|&i| order[i].1.shadow > 0).collect();
    rank.sort_by(|&a, &b| {
        let k = |i: usize| order[i].0.max(0.0) - order[i].1.shadow as f32 * 8.0;
        k(a).total_cmp(&k(b))
    });
    let mut shadow = vec![-1i32; order.len()];
    let mut passes = Vec::new();
    // The atlas is a grid of 1024 squares; an all-round lamp takes two of them as six 512 tiles.
    let mut square = 0u32;
    let at = |s: u32| (s % 4 * 1024, s / 4 * 1024);
    for &i in rank.iter().take(budget as usize) {
        let l = order[i].1;
        let first = passes.len() as i32;
        if let Some((dir, _, outer)) = l.spot {
            if square >= 16 {
                break;
            }
            let (x, y) = at(square);
            square += 1;
            let half = outer.clamp(-0.9, 0.9999).acos().min(1.45) + 0.02;
            passes.push(pass(l, dir, half * 2.0, (x, y, 1024), half.cos()));
        } else {
            if square + 2 > 16 || square % 4 == 3 {
                continue;
            }
            let (x, y) = at(square);
            square += 2;
            for (k, d) in [Vec3::X, Vec3::NEG_X, Vec3::Y, Vec3::NEG_Y, Vec3::Z, Vec3::NEG_Z].into_iter().enumerate() {
                let t = (x + k as u32 % 4 * 512, y + k as u32 / 4 * 512, 512);
                passes.push(pass(l, d, std::f32::consts::FRAC_PI_2 + 0.02, t, 0.57));
            }
        }
        shadow[i] = first;
    }
    let out = order
        .iter()
        .zip(shadow)
        .map(|((_, l), shadow)| {
            let (dir, inner, outer) = l.spot.unwrap_or((Vec3::NEG_Y, -1.0, -1.0));
            GpuLight {
                pos: l.pos,
                range: l.range,
                color: l.color,
                radius: l.radius,
                dir,
                cos_outer: outer,
                cos_inner: inner.max(outer + 1e-3),
                shadow,
                kind: l.spot.is_some() as u32,
                fog: l.fog,
            }
        })
        .collect();
    (out, passes)
}

fn pass(l: &Light, dir: Vec3, fov: f32, tile: (u32, u32, u32), cone: f32) -> ShadowPass {
    let up = if dir.y.abs() > 0.95 { Vec3::X } else { Vec3::Y };
    let near = 0.06;
    let m = glam::camera::rh::proj::directx::perspective(fov, 1.0, near, l.range.max(0.5))
        * glam::camera::rh::view::look_to_mat4(l.pos, dir, up);
    let k = 1.0 / ATLAS as f32;
    let rect = Vec4::new(tile.0 as f32 * k, tile.1 as f32 * k, tile.2 as f32 * k, tile.2 as f32 * k);
    let info = Vec4::new(2.0 * (fov * 0.5).tan() / tile.2 as f32, near, 0.0, 0.0);
    ShadowPass { view: ShadowView { m, rect, info }, tile, center: l.pos, range: l.range, dir, cone }
}

/// For each cluster a count and the lamps whose reach touches it.
pub fn cluster(lights: &[GpuLight], view: Mat4, fov: f32, aspect: f32, out: &mut Vec<u32>) {
    out.clear();
    out.resize(CLUSTERS * (PER_CLUSTER + 1), 0);
    let (ty, tx) = ((fov * 0.5).tan(), (fov * 0.5).tan() * aspect);
    let edge = |k: usize| 0.1 * 1200f32.powf(k as f32 / 24.0);
    for (i, l) in lights.iter().enumerate() {
        let (mut c, mut r) = (view.transform_point3(l.pos), l.range);
        if l.kind == 1 && l.cos_outer > 0.0 {
            // A narrow cone fits a smaller sphere than its reach.
            let d = view.transform_vector3(l.dir);
            let h = if l.cos_outer > 0.707 { r / (2.0 * l.cos_outer) } else { r * l.cos_outer };
            r = if l.cos_outer > 0.707 { h } else { r * (1.0 - l.cos_outer * l.cos_outer).sqrt() };
            c += d * h;
        }
        let z = -c.z;
        for s in 0..24 {
            let (zn, zf) = (if s == 0 { 0.0 } else { edge(s) }, edge(s + 1));
            let gap = (zn - z).max(z - zf).max(0.0);
            if gap >= r {
                continue;
            }
            let q = (r * r - gap * gap).sqrt();
            let span = |v: f32, t: f32, n: f32| {
                let lo = v - q;
                let hi = v + q;
                let a = (lo / (t * zf)).min(lo / (t * zn.max(0.05)));
                let b = (hi / (t * zf)).max(hi / (t * zn.max(0.05)));
                (((a * 0.5 + 0.5) * n).floor().max(0.0), ((b * 0.5 + 0.5) * n).floor().min(n - 1.0))
            };
            let (x0, x1) = span(c.x, tx, 16.0);
            let (y0, y1) = span(-c.y, ty, 9.0);
            if x1 < x0 || y1 < y0 {
                continue;
            }
            for y in y0 as usize..=y1 as usize {
                for x in x0 as usize..=x1 as usize {
                    let at = (s * 144 + y * 16 + x) * (PER_CLUSTER + 1);
                    let n = out[at] as usize;
                    if n < PER_CLUSTER {
                        out[at + 1 + n] = i as u32;
                        out[at] += 1;
                    }
                }
            }
        }
    }
}
