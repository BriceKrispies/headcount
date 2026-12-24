//! Bounced light, worked out ahead of time: paths are traced from a grid of points in every room.

use crate::shell;
use anyhow::{Context, Result};
use glam::{Mat4, Vec3};
use hc_asset::{Class, MaterialRef, Model, Pose};
use hc_render::{Library, ProbeVolume};
use hc_sim::Level;
use hc_sim::level::yaw_quat;
use rayon::prelude::*;
use std::collections::HashMap;
use std::path::Path;

struct Tri {
    a: Vec3,
    e1: Vec3,
    e2: Vec3,
    n: Vec3,
    color: Vec3,
}

struct Node {
    min: Vec3,
    max: Vec3,
    /// A leaf holds `count` triangles from `first`; otherwise the children are at `first` and `first + 1`.
    first: u32,
    count: u32,
}

struct World {
    tris: Vec<Tri>,
    nodes: Vec<Node>,
}

struct Lamp {
    pos: Vec3,
    color: Vec3,
    range: f32,
    spot: Option<(Vec3, f32, f32)>,
}

impl World {
    fn new(mut tris: Vec<Tri>) -> World {
        let mut nodes = vec![Node { min: Vec3::ZERO, max: Vec3::ZERO, first: 0, count: tris.len() as u32 }];
        let mut todo = vec![0usize];
        while let Some(i) = todo.pop() {
            let (f, c) = (nodes[i].first as usize, nodes[i].count as usize);
            let part = &mut tris[f..f + c];
            let (mut lo, mut hi, mut cl, mut ch) = (Vec3::MAX, Vec3::MIN, Vec3::MAX, Vec3::MIN);
            for t in part.iter() {
                for p in [t.a, t.a + t.e1, t.a + t.e2] {
                    lo = lo.min(p);
                    hi = hi.max(p);
                }
                let m = t.a + (t.e1 + t.e2) / 3.0;
                cl = cl.min(m);
                ch = ch.max(m);
            }
            (nodes[i].min, nodes[i].max) = (lo, hi);
            if c <= 4 {
                continue;
            }
            let d = ch - cl;
            let axis = if d.x > d.y && d.x > d.z {
                0
            } else if d.y > d.z {
                1
            } else {
                2
            };
            part.select_nth_unstable_by(c / 2, |a, b| {
                (a.a + (a.e1 + a.e2) / 3.0)[axis].total_cmp(&(b.a + (b.e1 + b.e2) / 3.0)[axis])
            });
            let k = nodes.len();
            nodes.push(Node { min: lo, max: hi, first: f as u32, count: (c / 2) as u32 });
            nodes.push(Node { min: lo, max: hi, first: (f + c / 2) as u32, count: (c - c / 2) as u32 });
            (nodes[i].first, nodes[i].count) = (k as u32, 0);
            todo.extend([k, k + 1]);
        }
        World { tris, nodes }
    }

    /// Nearest hit, or any hit when `any`.
    fn hit(&self, o: Vec3, d: Vec3, max: f32, any: bool) -> Option<(f32, &Tri)> {
        let inv = d.recip();
        let mut best = (max, None);
        let mut stack = [0u32; 48];
        let mut n = 1;
        while n > 0 {
            n -= 1;
            let q = &self.nodes[stack[n] as usize];
            let (t0, t1) = ((q.min - o) * inv, (q.max - o) * inv);
            if t0.min(t1).max_element().max(0.0) > t0.max(t1).min_element().min(best.0) {
                continue;
            }
            if q.count == 0 {
                (stack[n], stack[n + 1]) = (q.first, q.first + 1);
                n += 2;
                continue;
            }
            for t in &self.tris[q.first as usize..(q.first + q.count) as usize] {
                let p = d.cross(t.e2);
                let det = t.e1.dot(p);
                if det.abs() < 1e-9 {
                    continue;
                }
                let s = o - t.a;
                let u = s.dot(p) / det;
                let r = s.cross(t.e1);
                let v = d.dot(r) / det;
                let k = t.e2.dot(r) / det;
                if u >= 0.0 && v >= 0.0 && u + v <= 1.0 && k > 1e-4 && k < best.0 {
                    best = (k, Some(t));
                    if any {
                        return best.1.map(|t| (k, t));
                    }
                }
            }
        }
        best.1.map(|t| (best.0, t))
    }
}

struct Rng(u32);
impl Rng {
    fn f(&mut self) -> f32 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 17;
        self.0 ^= self.0 << 5;
        (self.0 >> 8) as f32 / (1 << 24) as f32
    }
    fn dir(&mut self) -> Vec3 {
        let z = self.f() * 2.0 - 1.0;
        let a = self.f() * std::f32::consts::TAU;
        let r = (1.0 - z * z).max(0.0).sqrt();
        Vec3::new(r * a.cos(), z, r * a.sin())
    }
}

fn direct(w: &World, lamps: &[Lamp], p: Vec3, n: Vec3) -> Vec3 {
    let mut e = Vec3::ZERO;
    for l in lamps {
        let d = l.pos - p;
        let d2 = d.length_squared();
        if d2 > l.range * l.range {
            continue;
        }
        let dist = d2.sqrt();
        let dir = d / dist;
        let nl = n.dot(dir);
        if nl <= 0.0 {
            continue;
        }
        let k = (1.0 - (d2 / (l.range * l.range)).powi(2)).max(0.0);
        let mut a = k * k / d2.max(0.05);
        if let Some((axis, inner, outer)) = l.spot {
            let x = ((-dir.dot(axis) - outer) / (inner - outer)).clamp(0.0, 1.0);
            a *= x * x * (3.0 - 2.0 * x);
        }
        // The lamp's own housing is close about it and must not black it out.
        if a > 1e-5 && w.hit(p, dir, (dist - 0.3).max(0.0), true).is_none() {
            e += l.color * a * nl;
        }
    }
    e / std::f32::consts::PI
}

fn trace(w: &World, lamps: &[Lamp], o: Vec3, d: Vec3, rng: &mut Rng, back: &mut u32) -> Vec3 {
    const SKY: Vec3 = Vec3::new(0.012, 0.018, 0.034);
    let (mut o, mut d, mut through, mut sum) = (o, d, Vec3::ONE, Vec3::ZERO);
    for bounce in 0..4 {
        let Some((t, tri)) = w.hit(o, d, 200.0, false) else { return sum + through * SKY };
        let facing = tri.n.dot(d) < 0.0;
        if bounce == 0 && !facing {
            *back += 1;
        }
        let n = if facing { tri.n } else { -tri.n };
        let p = o + d * t + n * 0.004;
        through *= tri.color;
        sum += through * direct(w, lamps, p, n);
        d = (n + rng.dir()).normalize_or(n);
        o = p;
    }
    sum
}

/// Mean colour of each texture set, in linear light.
fn means(assets: &Path, lib: &Library) -> HashMap<String, Vec3> {
    let sets: std::collections::BTreeSet<_> = lib.materials.list.iter().map(|m| m.tex.clone()).collect();
    sets.into_par_iter()
        .map(|s| {
            let mean = image::open(assets.join("textures").join(&s).join("color.jpg")).map_or(Vec3::ONE, |i| {
                let i = i.thumbnail_exact(16, 16).to_rgb8();
                i.pixels().map(|p| Vec3::from(p.0.map(|c| (c as f32 / 255.0).powf(2.2)))).sum::<Vec3>() / 256.0
            });
            (s, mean)
        })
        .collect()
}

pub fn bake(level: &Level, lib: &Library, assets: &Path, rays: u32) -> Vec<ProbeVolume> {
    let means = means(assets, lib);
    let color = |m: MaterialRef| match m {
        MaterialRef::Own(_) => Some(Vec3::splat(0.3)),
        MaterialRef::Shared(i) => {
            let m = &lib.materials.list[i as usize];
            let c = Vec3::from(m.tint) * means.get(&m.tex).copied().unwrap_or(Vec3::ONE);
            (!matches!(m.cls, Class::Glass | Class::Emissive)).then_some(c.min(Vec3::splat(0.85)))
        }
    };
    let mut tris = Vec::new();
    let mut put = |m: &Model, at: Mat4| {
        let rest = Pose::rest(m).world;
        for p in &m.primitives {
            let Some(c) = color(p.material) else { continue };
            let t = at * rest[p.node];
            for k in m.indices[p.first_index as usize..(p.first_index + p.index_count) as usize].as_chunks::<3>().0 {
                let [a, b, c2] = k.map(|i| t.transform_point3(m.vertices[i as usize].position.into()));
                let n = (b - a).cross(c2 - a);
                if n.length_squared() > 1e-12 {
                    tris.push(Tri { a, e1: b - a, e2: c2 - a, n: n.normalize(), color: c });
                }
            }
        }
    };
    for m in shell::build(level, &lib.materials) {
        put(&m, Mat4::IDENTITY);
    }
    for p in level.props.iter().filter(|p| p.moves.is_empty()) {
        if let Some(id) = lib.id(&p.model) {
            let m = lib.model(id);
            // Small and lacy things cost much and shade little.
            if (m.max - m.min).max_element() * p.scale > 0.5 && !p.model.contains("rail") {
                put(m, Mat4::from_scale_rotation_translation(Vec3::splat(p.scale), yaw_quat(p.yaw), p.at));
            }
        }
    }
    for d in &level.doors {
        if let Some(id) = lib.id(&d.model) {
            put(lib.model(id), Mat4::from_rotation_translation(yaw_quat(d.yaw), d.at));
        }
    }
    let world = World::new(tris);
    let lamps: Vec<Lamp> = level
        .lamps
        .iter()
        .filter(|l| l.group.is_empty())
        .map(|l| Lamp {
            pos: l.at,
            color: l.color * l.power,
            range: l.range,
            spot: l.aim.map(|a| {
                ((a - l.at).normalize_or(Vec3::NEG_Y), l.cone[0].to_radians().cos(), l.cone[1].to_radians().cos())
            }),
        })
        .collect();
    level.rooms.iter().map(|r| room(&world, &lamps, r.min, r.max, rays)).collect()
}

fn room(w: &World, lamps: &[Lamp], min: Vec3, max: Vec3, rays: u32) -> ProbeVolume {
    let size = max - min;
    let step = if size.max_element() > 16.0 { 1.7 } else { 1.0 };
    let dims = (size / step).ceil().max(Vec3::ONE).as_uvec3() + 1;
    // Probes at the very edge would sit in the walls.
    let inset = Vec3::splat(0.12);
    let near: Vec<Lamp> = lamps
        .iter()
        .filter(|l| (l.pos.clamp(min - 12.0, max + 12.0) - l.pos).length() < l.range)
        .map(|l| Lamp { ..*l })
        .collect();
    let count = (dims.x * dims.y * dims.z) as usize;
    let mut probes: Vec<([[f32; 4]; 3], bool)> = (0..count as u32)
        .into_par_iter()
        .map(|i| {
            let g = Vec3::new((i % dims.x) as f32, (i / dims.x % dims.y) as f32, (i / (dims.x * dims.y)) as f32);
            let p = (min + size * g / (dims.as_vec3() - 1.0)).clamp(min + inset, max - inset);
            let mut rng = Rng(i.wrapping_mul(2_654_435_761) ^ 0x5bd1_e995 | 1);
            let mut back = 0;
            let mut sh = [Vec3::ZERO; 4];
            for _ in 0..rays {
                let d = rng.dir();
                let l = trace(w, &near, p, d, &mut rng, &mut back).min(Vec3::splat(6.0));
                sh[0] += l;
                sh[1] += l * d.x;
                sh[2] += l * d.y;
                sh[3] += l * d.z;
            }
            let k = 1.0 / rays as f32;
            let mut out = [[0.0; 4]; 3];
            for c in 0..3 {
                out[c] = [sh[0][c] * k, sh[1][c] * 2.0 * k, sh[2][c] * 2.0 * k, sh[3][c] * 2.0 * k];
            }
            (out, back * 3 < rays)
        })
        .collect();
    // Points inside furniture take the light of their free neighbours.
    for _ in 0..3 {
        let was = probes.clone();
        for i in 0..count {
            if was[i].1 {
                continue;
            }
            let (x, y, z) = (
                i as i32 % dims.x as i32,
                i as i32 / dims.x as i32 % dims.y as i32,
                i as i32 / (dims.x * dims.y) as i32,
            );
            let mut sum = [[0.0; 4]; 3];
            let mut n = 0.0;
            for (dx, dy, dz) in [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)] {
                let (a, b, c) = (x + dx, y + dy, z + dz);
                if a < 0 || b < 0 || c < 0 || a >= dims.x as i32 || b >= dims.y as i32 || c >= dims.z as i32 {
                    continue;
                }
                let q = &was[((c * dims.y as i32 + b) * dims.x as i32 + a) as usize];
                if q.1 {
                    n += 1.0;
                    for (s, v) in sum.iter_mut().flatten().zip(q.0.iter().flatten()) {
                        *s += v;
                    }
                }
            }
            if n > 0.0 {
                sum.iter_mut().flatten().for_each(|s| *s /= n);
                probes[i] = (sum, true);
            }
        }
    }
    ProbeVolume { min, max, dims: dims.into(), scale: 1.0, data: probes.into_iter().map(|p| p.0).collect() }
}

pub fn save(path: &Path, v: &[ProbeVolume]) -> Result<()> {
    let mut out: Vec<u8> = Vec::new();
    out.extend((v.len() as u32).to_le_bytes());
    for q in v {
        for f in q.min.to_array().into_iter().chain(q.max.to_array()) {
            out.extend(f.to_le_bytes());
        }
        out.extend(q.dims.iter().flat_map(|d| d.to_le_bytes()));
        out.extend(q.data.iter().flatten().flatten().flat_map(|f| f.to_le_bytes()));
    }
    std::fs::create_dir_all(path.parent().context("no directory")?)?;
    std::fs::write(path, out).with_context(|| path.display().to_string())
}

pub fn load(path: &Path) -> Result<Vec<ProbeVolume>> {
    let d = hc_files::read(path)?;
    let mut at = 0;
    let mut word = || -> Result<[u8; 4]> {
        at += 4;
        d.get(at - 4..at).and_then(|s| s.try_into().ok()).context("baked light is cut short")
    };
    let n = u32::from_le_bytes(word()?);
    let mut out = Vec::new();
    for _ in 0..n {
        let mut f = || -> Result<f32> { Ok(f32::from_le_bytes(word()?)) };
        let (min, max) = (Vec3::new(f()?, f()?, f()?), Vec3::new(f()?, f()?, f()?));
        let dims = [u32::from_le_bytes(word()?), u32::from_le_bytes(word()?), u32::from_le_bytes(word()?)];
        let mut data = Vec::new();
        for _ in 0..dims.iter().product::<u32>() {
            let mut p = [[0.0; 4]; 3];
            for v in p.iter_mut().flatten() {
                *v = f32::from_le_bytes(word()?);
            }
            data.push(p);
        }
        out.push(ProbeVolume { min, max, dims, scale: 1.0, data });
    }
    Ok(out)
}
