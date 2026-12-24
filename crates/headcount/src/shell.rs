//! Turns the rooms of a level file into architecture: walls with their openings, ribs, windows, floors, stairs.

use glam::{Quat, Vec2, Vec3};
use hc_asset::{MaterialRef, Materials, Model, Node, Primitive, Vertex};
use hc_sim::level::{Level, Room, Wall};
use std::collections::BTreeMap;

/// Triangles collected by material.
struct Mesh<'a> {
    mats: &'a Materials,
    parts: BTreeMap<u32, (Vec<Vertex>, Vec<u32>)>,
}

#[derive(Clone, Copy)]
struct Shade {
    occ: f32,
    wear: f32,
    grime: f32,
}
const CLEAN: Shade = Shade { occ: 1.0, wear: 0.0, grime: 0.12 };

impl Mesh<'_> {
    fn mat(&self, name: &str) -> u32 {
        self.mats.index(name).unwrap_or_else(|| {
            log::error!("no material '{name}'");
            0
        })
    }

    /// Corners run anticlockwise seen from the front. `uv` in metres.
    fn quad(&mut self, mat: &str, p: [Vec3; 4], uv: [Vec2; 4], s: [Shade; 4]) {
        let n = (p[1] - p[0]).cross(p[3] - p[0]).normalize_or(Vec3::Y);
        self.quad_n(mat, p, [n; 4], uv, s);
    }

    fn quad_n(&mut self, mat: &str, p: [Vec3; 4], n: [Vec3; 4], uv: [Vec2; 4], s: [Shade; 4]) {
        let m = self.mat(mat);
        let (v, i) = self.parts.entry(m).or_default();
        let b = v.len() as u32;
        for k in 0..4 {
            let q = |x: f32| (x.clamp(-1.0, 1.0) * 127.0) as i8;
            let c = |x: f32| (x.clamp(0.0, 1.0) * 255.0) as u8;
            v.push(Vertex {
                position: p[k].into(),
                normal: [q(n[k].x), q(n[k].y), q(n[k].z), 0],
                uv: uv[k].into(),
                color: [c(s[k].occ), c(s[k].wear), c(s[k].grime), 255],
                joints: [0; 4],
                weights: [0; 4],
            });
        }
        i.extend([0, 1, 2, 0, 2, 3].map(|k| b + k));
    }

    /// A box with bevelled edges, turned about its middle.
    fn block(&mut self, mat: &str, c: Vec3, size: Vec3, rot: Quat, bevel: f32) {
        let h = size * 0.5;
        let b = bevel.min(h.min_element() * 0.45);
        for axis in 0..3 {
            for sign in [-1.0f32, 1.0] {
                let mut n = Vec3::ZERO;
                n[axis] = sign;
                let (u, w) = ((axis + 1) % 3, (axis + 2) % 3);
                let at = |su: f32, sw: f32| {
                    let mut p = Vec3::ZERO;
                    p[axis] = sign * h[axis];
                    p[u] = su * (h[u] - b);
                    p[w] = sw * (h[w] - b);
                    p
                };
                let f = if sign > 0.0 {
                    [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
                } else {
                    [(-1.0, -1.0), (-1.0, 1.0), (1.0, 1.0), (1.0, -1.0)]
                };
                let p = f.map(|(a, d)| at(a, d));
                let uv = p.map(|p| {
                    if axis == 1 {
                        Vec2::new(p.x, p.z)
                    } else if axis == 0 {
                        Vec2::new(p.z, p.y)
                    } else {
                        Vec2::new(p.x, p.y)
                    }
                });
                self.quad(mat, p.map(|p| c + rot * p), uv, [CLEAN; 4]);
                // Bevels toward the next axis; every edge is met once this way.
                for su in [-1.0f32, 1.0] {
                    let mut m = Vec3::ZERO;
                    m[u] = su;
                    let e = |on_u: bool, sw: f32| {
                        let mut p = Vec3::ZERO;
                        p[axis] = sign * (h[axis] - if on_u { b } else { 0.0 });
                        p[u] = su * (h[u] - if on_u { 0.0 } else { b });
                        p[w] = sw * (h[w] - b);
                        p
                    };
                    let mut p = [e(false, -1.0), e(true, -1.0), e(true, 1.0), e(false, 1.0)];
                    let mut ns = [n, m, m, n];
                    if (p[1] - p[0]).cross(p[3] - p[0]).dot(n + m) < 0.0 {
                        p.reverse();
                        ns.reverse();
                    }
                    let uv = p.map(|p| Vec2::new(p[w], p[axis] + p[u]));
                    let worn = Shade { occ: 1.0, wear: 0.75, grime: 0.1 };
                    self.quad_n(mat, p.map(|p| c + rot * p), ns.map(|n| rot * n), uv, [worn; 4]);
                }
            }
        }
    }

    /// A round bar between two points.
    fn pipe(&mut self, mat: &str, a: Vec3, b: Vec3, r: f32) {
        let d = (b - a).normalize_or(Vec3::Y);
        let u = d.any_orthonormal_vector();
        let w = d.cross(u);
        let l = (b - a).length();
        const N: usize = 10;
        for i in 0..N {
            let q = |k: usize| {
                let a = k as f32 / N as f32 * std::f32::consts::TAU;
                u * a.cos() + w * a.sin()
            };
            let (n0, n1) = (q(i), q(i + 1));
            let s = |k: usize| k as f32 / N as f32 * std::f32::consts::TAU * r;
            self.quad_n(
                mat,
                [a + n0 * r, a + n1 * r, b + n1 * r, b + n0 * r],
                [n0, n1, n1, n0],
                [Vec2::new(s(i), 0.0), Vec2::new(s(i + 1), 0.0), Vec2::new(s(i + 1), l), Vec2::new(s(i), l)],
                [CLEAN; 4],
            );
        }
    }

    /// A band of width `w` following points in the plane of `side`, thickness `t` inward: the ribs.
    fn rib(&mut self, mat: &str, pts: &[(Vec3, Vec3)], side: Vec3, w: f32, t: f32) {
        let mut l = 0.0;
        for k in 1..pts.len() {
            let ((a, na), (b, nb)) = (pts[k - 1], pts[k]);
            let step = (b - a).length();
            let (h, bev) = (side * w * 0.5, side * (w * 0.5 - 0.03));
            let (v0, v1) = (l, l + step);
            let grime = |p: Vec3| Shade { grime: (0.45 - p.y * 0.25).clamp(0.08, 0.5), ..CLEAN };
            let g = [grime(a), grime(a), grime(b), grime(b)];
            let mut put = |p: [Vec3; 4], n: [Vec3; 4], u: (f32, f32), s: [Shade; 4]| {
                let uv = [Vec2::new(u.0, v0), Vec2::new(u.1, v0), Vec2::new(u.1, v1), Vec2::new(u.0, v1)];
                let flip = (p[1] - p[0]).cross(p[3] - p[0]).dot(n[0] + n[2]) < 0.0;
                if flip {
                    self.quad_n(
                        mat,
                        [p[3], p[2], p[1], p[0]],
                        [n[3], n[2], n[1], n[0]],
                        [uv[3], uv[2], uv[1], uv[0]],
                        [s[3], s[2], s[1], s[0]],
                    );
                } else {
                    self.quad_n(mat, p, n, uv, s);
                }
            };
            put(
                [a + na * t - bev, a + na * t + bev, b + nb * t + bev, b + nb * t - bev],
                [na, na, nb, nb],
                (0.0, w),
                g,
            );
            let worn = g.map(|s| Shade { wear: 0.7, ..s });
            for q in [-1.0f32, 1.0] {
                let (e, f) = (h * q, bev * q);
                let (ta, tb) = (na * (t - 0.03), nb * (t - 0.03));
                put(
                    [a + na * t + f, a + ta + e, b + tb + e, b + nb * t + f],
                    [na, side * q, side * q, nb],
                    (0.0, 0.04),
                    worn,
                );
                put([a + ta + e, a + e, b + e, b + tb + e], [side * q; 4], (0.0, t), g);
            }
            l += step;
        }
    }
}

struct Style {
    low: &'static str,
    high: &'static str,
    ceiling: &'static str,
    rib: &'static str,
    trim: &'static str,
    frame: &'static str,
    /// Height of the lower panel, distance between ribs, their width, depth and the radius of the knee.
    dado: f32,
    step: f32,
    rib_w: f32,
    rib_t: f32,
    knee: f32,
    /// Width of the wall panels, and what every other one is made of when not the same as the rest.
    panel: f32,
    bay: Option<&'static str>,
    pipes: bool,
}

fn style(name: &str) -> Style {
    let s = Style {
        low: "panel_brown",
        high: "cream_enamel",
        ceiling: "dark_enamel",
        rib: "cream_enamel",
        trim: "brushed_steel",
        frame: "dark_steel",
        dado: 1.0,
        step: 3.0,
        rib_w: 0.34,
        rib_t: 0.2,
        knee: 0.6,
        panel: 1.6,
        bay: None,
        pipes: false,
    };
    match name {
        "cabin" => Style {
            low: "wood_walnut",
            high: "cream_clean",
            ceiling: "cream_clean",
            rib_t: 0.08,
            rib_w: 0.16,
            step: 2.0,
            knee: 0.35,
            dado: 0.8,
            panel: 2.0,
            bay: Some("wood_walnut"),
            ..s
        },
        "service" => Style {
            low: "dark_enamel",
            high: "service_green",
            rib: "dark_steel",
            step: 1.8,
            rib_w: 0.14,
            rib_t: 0.1,
            knee: 0.15,
            pipes: true,
            panel: 0.9,
            ..s
        },
        "tunnel" => Style {
            low: "dark_steel",
            high: "dark_steel",
            ceiling: "dark_steel",
            rib: "rusty_steel",
            step: 1.2,
            rib_w: 0.1,
            rib_t: 0.06,
            knee: 0.25,
            dado: 0.3,
            ..s
        },
        "gate" => Style { step: 4.6, rib_w: 0.6, rib_t: 0.42, knee: 2.2, panel: 4.6, ..s },
        "workshop" => Style {
            low: "dark_enamel",
            high: "panel_brown",
            rib: "dark_steel",
            step: 2.6,
            rib_w: 0.18,
            rib_t: 0.16,
            knee: 0.2,
            pipes: true,
            panel: 1.3,
            ..s
        },
        "arrivals" => {
            Style { high: "dark_enamel", step: 6.8, rib_w: 1.0, rib_t: 0.75, knee: 3.6, dado: 1.1, panel: 3.4, ..s }
        }
        "lounge" => Style {
            high: "panel_brown",
            step: 4.6,
            rib_w: 0.5,
            rib_t: 0.35,
            knee: 1.2,
            panel: 2.3,
            bay: Some("wood_walnut"),
            ..s
        },
        "lift" => Style {
            low: "brushed_steel",
            high: "panel_brown",
            rib: "brushed_steel",
            ceiling: "brushed_steel",
            step: 1.6,
            rib_w: 0.1,
            rib_t: 0.05,
            knee: 0.1,
            ..s
        },
        "garden" => Style {
            low: "wood_walnut",
            high: "cream_enamel",
            step: 4.2,
            rib_w: 0.4,
            rib_t: 0.45,
            knee: 2.6,
            panel: 2.1,
            ..s
        },
        "salon" => Style {
            low: "wood_walnut",
            high: "cream_enamel",
            ceiling: "cream_enamel",
            step: 3.6,
            rib_w: 0.4,
            rib_t: 0.3,
            knee: 1.4,
            panel: 1.8,
            bay: Some("wood_walnut"),
            ..s
        },
        "infirmary" => Style {
            low: "mint_paint",
            high: "porcelain",
            ceiling: "porcelain",
            rib: "porcelain",
            step: 2.8,
            rib_w: 0.3,
            rib_t: 0.16,
            knee: 0.8,
            trim: "chrome",
            panel: 2.8,
            ..s
        },
        "plant" => Style {
            low: "mint_paint",
            high: "service_green",
            rib: "dark_steel",
            step: 2.6,
            rib_w: 0.2,
            rib_t: 0.2,
            pipes: true,
            panel: 1.3,
            ..s
        },
        "rotunda" => Style {
            low: "porcelain",
            high: "mint_paint",
            rib: "porcelain",
            step: 4.0,
            rib_w: 0.6,
            rib_t: 0.5,
            knee: 2.4,
            trim: "chrome",
            panel: 4.0,
            ..s
        },
        "tube" => Style {
            low: "dark_enamel",
            high: "cream_enamel",
            rib: "brushed_steel",
            step: 1.5,
            rib_w: 0.16,
            rib_t: 0.12,
            knee: 0.9,
            panel: 1.5,
            ..s
        },
        "exterior" => Style {
            low: "rusty_steel",
            high: "dark_steel",
            ceiling: "dark_steel",
            rib: "dark_steel",
            step: 3.0,
            rib_w: 0.3,
            rib_t: 0.3,
            ..s
        },
        _ => s,
    }
}

fn floor_mat(name: &str) -> &str {
    match name {
        "wet" | "rubber" => "rubber_floor",
        "metal" => "floor_smooth",
        "carpet" => "carpet_oxblood",
        "tile" => "floor_porcelain",
        "grate" => "service_grate",
        other => other,
    }
}

/// A wall seen from inside: origin at its lower left corner, `u` to the right, `n` into the room.
struct Face {
    o: Vec3,
    u: Vec3,
    n: Vec3,
    w: f32,
    h: f32,
}

impl Face {
    fn at(&self, u: f32, v: f32, d: f32) -> Vec3 {
        self.o + self.u * u + Vec3::Y * v + self.n * d
    }
}

fn face(r: &Room, w: Wall) -> Face {
    let (a, b) = (r.min, r.max);
    let h = b.y - a.y;
    match w {
        Wall::N => Face { o: Vec3::new(a.x, a.y, a.z), u: Vec3::X, n: Vec3::Z, w: b.x - a.x, h },
        Wall::S => Face { o: Vec3::new(b.x, a.y, b.z), u: Vec3::NEG_X, n: Vec3::NEG_Z, w: b.x - a.x, h },
        Wall::W => Face { o: Vec3::new(a.x, a.y, b.z), u: Vec3::NEG_Z, n: Vec3::X, w: b.z - a.z, h },
        _ => Face { o: Vec3::new(b.x, a.y, a.z), u: Vec3::Z, n: Vec3::NEG_X, w: b.z - a.z, h },
    }
}

#[derive(Clone, Copy)]
struct Hole {
    u0: f32,
    u1: f32,
    v0: f32,
    v1: f32,
    glass: bool,
    clear: bool,
    lean: f32,
}

fn holes(r: &Room, w: Wall, f: &Face) -> Vec<Hole> {
    let mut v: Vec<Hole> = r
        .openings
        .iter()
        .filter(|o| o.wall == w)
        .map(|o| {
            let p = match w {
                Wall::N => o.at - r.min.x,
                Wall::S => r.max.x - o.at,
                Wall::W => r.max.z - o.at,
                _ => o.at - r.min.z,
            };
            Hole {
                u0: (p - o.w * 0.5).max(0.0),
                u1: (p + o.w * 0.5).min(f.w),
                v0: o.sill,
                v1: (o.sill + o.h).min(f.h),
                glass: o.glass,
                clear: o.clear,
                lean: o.lean,
            }
        })
        .collect();
    v.sort_by(|a, b| a.u0.total_cmp(&b.u0));
    v
}

fn wall(m: &mut Mesh<'_>, r: &Room, w: Wall, s: &Style) {
    let f = face(r, w);
    let hs = holes(r, w, &f);
    // Cut the wall into columns at the openings' sides, each column into bands.
    let mut us = vec![0.0, f.w];
    us.extend(hs.iter().flat_map(|h| [h.u0, h.u1]));
    let panels = (f.w / s.panel).round().max(1.0);
    us.extend((1..panels as i32).map(|k| f.w * k as f32 / panels));
    us.sort_by(f32::total_cmp);
    us.dedup_by(|a, b| (*a - *b).abs() < 0.004);
    let dado = s.dado.min(f.h * 0.5);
    for k in 1..us.len() {
        let (u0, u1) = (us[k - 1], us[k]);
        let mid = (u0 + u1) * 0.5;
        let hole = hs.iter().find(|h| mid > h.u0 && mid < h.u1);
        let mut vs = vec![0.0, dado * 0.5, dado, (dado + f.h) * 0.5, f.h - 0.35, f.h];
        vs.extend(hole.iter().flat_map(|h| [h.v0, h.v1]));
        vs.retain(|v| (0.0..=f.h).contains(v));
        vs.sort_by(f32::total_cmp);
        vs.dedup_by(|a, b| (*a - *b).abs() < 0.004);
        for j in 1..vs.len() {
            let (v0, v1) = (vs[j - 1], vs[j]);
            let vm = (v0 + v1) * 0.5;
            if hole.is_some_and(|h| vm > h.v0 && vm < h.v1) {
                continue;
            }
            let shade = |u: f32, v: f32| {
                let corner = (u.min(f.w - u) / 0.5).min(v / 0.4).min((f.h - v) / 0.5).clamp(0.0, 1.0);
                Shade { occ: 0.5 + 0.5 * corner, wear: 0.0, grime: (0.6 - v * 0.45).max(0.12) + 0.2 * (1.0 - corner) }
            };
            let c = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)];
            let odd = (mid / f.w * (f.w / s.panel).round().max(1.0)) as i32 % 2 == 1;
            let mat = match s.bay {
                _ if vm < dado => s.low,
                Some(b) if odd && vm < f.h - 0.35 => b,
                _ => s.high,
            };
            m.quad(mat, c.map(|(u, v)| f.at(u, v, 0.0)), c.map(|(u, v)| Vec2::new(u, v)), c.map(|(u, v)| shade(u, v)));
        }
    }
    let rot = Quat::from_mat3(&glam::Mat3::from_cols(f.u, Vec3::Y, f.n));
    // Skirting, dado rail and panel joints, broken at openings.
    let run = |v: f32, h: f32, t: f32, mat: &str, m: &mut Mesh<'_>| {
        let mut from = 0.0;
        let mut spans = Vec::new();
        for o in hs.iter().filter(|o| o.v0 < v + h && o.v1 > v) {
            spans.push((from, o.u0 - 0.09));
            from = o.u1 + 0.09;
        }
        spans.push((from, f.w));
        for (a, b) in spans.into_iter().filter(|(a, b)| b - a > 0.05) {
            m.block(mat, f.at((a + b) * 0.5, v + h * 0.5, t * 0.5), Vec3::new(b - a, h, t), rot, 0.008);
        }
    };
    run(0.0, 0.14, 0.035, "rubber_black", m);
    run(dado - 0.03, 0.06, 0.045, s.trim, m);
    let joints = (f.w / s.panel).round().max(1.0);
    for k in 1..joints as i32 {
        let u = f.w * k as f32 / joints;
        let top = f.h - 0.05;
        if hs.iter().any(|h| u > h.u0 - 0.1 && u < h.u1 + 0.1) {
            continue;
        }
        m.block(s.frame, f.at(u, (dado + top) * 0.5, 0.002), Vec3::new(0.018, top - dado - 0.1, 0.012), rot, 0.002);
    }
    for h in &hs {
        // The reveal through the wall's thickness, and a frame round it.
        let top = if h.glass { 0.24 } else { 0.11 };
        let deep = |v: f32| top + h.lean * (1.0 - (v - h.v0) / (h.v1 - h.v0));
        let d = top;
        let c = [(h.u0, h.v0), (h.u1, h.v0), (h.u1, h.v1), (h.u0, h.v1)];
        for k in 0..4 {
            let ((ua, va), (ub, vb)) = (c[k], c[(k + 1) % 4]);
            if k == 0 && h.v0 < 0.02 {
                let p = [f.at(ua, va, 0.0), f.at(ub, vb, 0.0), f.at(ub, vb, -d), f.at(ua, va, -d)];
                m.quad(
                    "brushed_steel",
                    p,
                    [Vec2::new(ua, 0.0), Vec2::new(ub, 0.0), Vec2::new(ub, d), Vec2::new(ua, d)],
                    [CLEAN; 4],
                );
                continue;
            }
            let l = (ub - ua).abs() + (vb - va).abs();
            let p = [f.at(ua, va, 0.0), f.at(ub, vb, 0.0), f.at(ub, vb, -deep(vb)), f.at(ua, va, -deep(va))];
            m.quad(
                s.frame,
                p,
                [Vec2::ZERO, Vec2::new(l, 0.0), Vec2::new(l, deep(vb)), Vec2::new(0.0, deep(va))],
                [CLEAN; 4],
            );
        }
        let big = h.glass && h.u1 - h.u0 > 6.0;
        let (fw, ft) = if big { (0.22, 0.14) } else { (0.09, 0.055) };
        let (cu, cv) = ((h.u0 + h.u1) * 0.5, (h.v0 + h.v1) * 0.5);
        let (w, ht) = (h.u1 - h.u0, h.v1 - h.v0);
        for (u, v, sw, sh) in [
            (h.u0 - fw * 0.5, cv, fw, ht),
            (h.u1 + fw * 0.5, cv, fw, ht),
            (cu, h.v1 + fw * 0.5, w + fw * 2.0, fw),
            (cu, h.v0 - fw * 0.5, w + fw * 2.0, fw),
        ] {
            if v > 0.0 && u > 0.0 && u < f.w {
                m.block(s.frame, f.at(u, v, ft * 0.5), Vec3::new(sw, sh, ft), rot, 0.012);
            }
        }
        if h.glass {
            let p = [(h.u0, h.v0), (h.u1, h.v0), (h.u1, h.v1), (h.u0, h.v1)];
            m.quad(
                "glass_clear",
                p.map(|(u, v)| f.at(u, v, 0.07 - deep(v))),
                p.map(|(u, v)| Vec2::new(u, v)),
                [CLEAN; 4],
            );
            let panes =
                ((w / if big { 2.3 } else { 1.4 }).round() as i32, (ht / if big { 2.4 } else { 1.5 }).round() as i32);
            let (nu, nv) = if h.clear { (1, 1) } else { panes };
            // Everything in the frame follows the lean of the glass.
            let up = (Vec3::Y * ht + f.n * h.lean).normalize();
            let rot = Quat::from_mat3(&glam::Mat3::from_cols(f.u, up, f.u.cross(up)));
            let ht = ht.hypot(h.lean);
            if h.lean > 0.0 {
                // Posts of the hall's own ribs carry it.
                let posts = (f.w / s.step).round().max(1.0) as i32;
                for u in (0..=posts).map(|k| (f.w * k as f32 / posts as f32).clamp(s.rib_w * 0.5, f.w - s.rib_w * 0.5))
                {
                    if u < h.u0 || u > h.u1 {
                        continue;
                    }
                    m.block(
                        s.rib,
                        f.at(u, cv, s.rib_t * 0.5 - deep(cv)),
                        Vec3::new(s.rib_w, ht + 0.3, s.rib_t),
                        rot,
                        0.04,
                    );
                }
            }
            for k in 1..nu {
                let heavy = big && h.lean == 0.0 && k % 3 == 0;
                let u = h.u0 + w * k as f32 / nu as f32;
                m.block(
                    s.frame,
                    f.at(u, cv, 0.14 - deep(cv)),
                    Vec3::new(if heavy { 0.24 } else { 0.1 }, ht, if heavy { 0.3 } else { 0.16 }),
                    rot,
                    0.012,
                );
            }
            for k in 1..nv {
                let v = h.v0 + ht * k as f32 / nv as f32;
                m.block(s.frame, f.at(cu, v, 0.13 - deep(v)), Vec3::new(w, 0.08, 0.13), rot, 0.01);
            }
        }
    }
}

/// Ribs cross the room's short way: up one wall, round the knee, over the ceiling and down again.
fn ribs(m: &mut Mesh<'_>, r: &Room, s: &Style) {
    let size = r.max - r.min;
    let across_x = size.x <= size.z;
    let (span, run) = if across_x { (size.x, size.z) } else { (size.z, size.x) };
    let (wa, wb) = if across_x { (Wall::W, Wall::E) } else { (Wall::N, Wall::S) };
    let n = (run / s.step).round().max(1.0) as i32;
    let knee = s.knee.min(span * 0.4).min(size.y * 0.6);
    let side = if across_x { Vec3::Z } else { Vec3::X };
    let cross = if across_x { Vec3::X } else { Vec3::Z };
    for k in 0..=n {
        let t = (run * k as f32 / n as f32).clamp(s.rib_w * 0.5, run - s.rib_w * 0.5);
        let base = r.min + side * t;
        // From which height each leg stands: above a doorway or window in its way it starts at the head of the opening.
        let foot = |w: Wall| {
            if r.no_walls.contains(&w) {
                return None;
            }
            let f = face(r, w);
            let u = (base - f.o).dot(f.u);
            let hit = holes(r, w, &f)
                .into_iter()
                .filter(|h| u + s.rib_w * 0.5 > h.u0 && u - s.rib_w * 0.5 < h.u1)
                .map(|h| h.v1)
                .reduce(f32::max);
            Some(hit.unwrap_or(0.0))
        };
        let (fa, fb) = (foot(wa), foot(wb));
        let mut pts: Vec<(Vec3, Vec3)> = Vec::new();
        // The knee, but only what of it is above the opening the leg stands on.
        let arc = |c: Vec3, from: f32, flip: f32, above: f32, pts: &mut Vec<(Vec3, Vec3)>| {
            for i in 0..=8 {
                let a = from + flip * std::f32::consts::FRAC_PI_2 * i as f32 / 8.0;
                let d = cross * a.cos() + Vec3::Y * a.sin();
                let q = c + d * knee;
                if q.y >= r.min.y + above - 0.02 {
                    pts.push((q, -d));
                }
            }
        };
        if let Some(v) = fa {
            if v < size.y - knee - 0.05 {
                pts.push((base + Vec3::Y * v, cross));
            }
            arc(base + cross * knee + Vec3::Y * (size.y - knee), std::f32::consts::PI, -1.0, v, &mut pts);
        } else {
            pts.push((base + Vec3::Y * size.y, Vec3::NEG_Y));
        }
        if let Some(v) = fb {
            arc(
                base + cross * (span - knee) + Vec3::Y * (size.y - knee),
                std::f32::consts::FRAC_PI_2,
                -1.0,
                v,
                &mut pts,
            );
            if v < size.y - knee - 0.05 {
                pts.push((base + cross * span + Vec3::Y * v, -cross));
            }
        } else {
            pts.push((base + cross * span + Vec3::Y * size.y, Vec3::NEG_Y));
        }
        m.rib(s.rib, &pts, side, s.rib_w, s.rib_t);
    }
}

fn slab(m: &mut Mesh<'_>, r: &Room, top: bool, mat: &str) {
    let w = if top { Wall::Ceiling } else { Wall::Floor };
    if r.no_walls.contains(&w) {
        return;
    }
    let cut: Vec<_> = r.openings.iter().filter(|o| o.wall == w).collect();
    let axis = |lo: f32, hi: f32, extra: Vec<f32>| {
        let n = ((hi - lo) / 1.5).ceil() as i32;
        let mut v: Vec<f32> =
            (0..=n).map(|k| lo + (hi - lo) * k as f32 / n as f32).chain([lo + 0.4, hi - 0.4]).chain(extra).collect();
        v.retain(|x| *x >= lo && *x <= hi);
        v.sort_by(f32::total_cmp);
        v.dedup_by(|a, b| (*a - *b).abs() < 0.004);
        v
    };
    let xs = axis(r.min.x, r.max.x, cut.iter().flat_map(|o| [o.at - o.w * 0.5, o.at + o.w * 0.5]).collect());
    let zs = axis(r.min.z, r.max.z, cut.iter().flat_map(|o| [o.at2 - o.h * 0.5, o.at2 + o.h * 0.5]).collect());
    let y = if top { r.max.y } else { r.min.y };
    for i in 1..xs.len() {
        for k in 1..zs.len() {
            let (x0, x1, z0, z1) = (xs[i - 1], xs[i], zs[k - 1], zs[k]);
            let (xm, zm) = ((x0 + x1) * 0.5, (z0 + z1) * 0.5);
            if cut.iter().any(|o| (xm - o.at).abs() < o.w * 0.5 && (zm - o.at2).abs() < o.h * 0.5) {
                continue;
            }
            let c =
                if top { [(x0, z0), (x1, z0), (x1, z1), (x0, z1)] } else { [(x0, z1), (x1, z1), (x1, z0), (x0, z0)] };
            let shade = |x: f32, z: f32| {
                let e = ((x - r.min.x).min(r.max.x - x).min(z - r.min.z).min(r.max.z - z) / 0.4).clamp(0.0, 1.0);
                Shade { occ: 0.5 + 0.5 * e, wear: 0.0, grime: 0.55 - 0.35 * e }
            };
            m.quad(
                mat,
                c.map(|(x, z)| Vec3::new(x, y, z)),
                c.map(|(x, z)| Vec2::new(x, z)),
                c.map(|(x, z)| shade(x, z)),
            );
        }
    }
}

/// One model per room, in world coordinates, named `shell/<level>/<room>`.
pub fn build(level: &Level, mats: &Materials) -> Vec<Model> {
    let mut out = Vec::new();
    for (i, r) in level.rooms.iter().enumerate() {
        let mut m = Mesh { mats, parts: BTreeMap::new() };
        let s = style(&r.style);
        if r.style != "none" {
            slab(&mut m, r, false, floor_mat(&r.floor));
            slab(&mut m, r, true, s.ceiling);
            for w in [Wall::N, Wall::S, Wall::E, Wall::W] {
                if !r.no_walls.contains(&w) {
                    wall(&mut m, r, w, &s);
                }
            }
            ribs(&mut m, r, &s);
            if s.pipes {
                let long_x = r.max.x - r.min.x > r.max.z - r.min.z;
                for (k, (off, rad, mat)) in
                    [(0.35, 0.07, "rusty_steel"), (0.55, 0.045, "copper"), (0.72, 0.09, "dark_steel")]
                        .into_iter()
                        .enumerate()
                {
                    let y = r.max.y - 0.16 - 0.05 * k as f32;
                    let (a, b) = if long_x {
                        (Vec3::new(r.min.x, y, r.min.z + off), Vec3::new(r.max.x, y, r.min.z + off))
                    } else {
                        (Vec3::new(r.min.x + off, y, r.min.z), Vec3::new(r.min.x + off, y, r.max.z))
                    };
                    m.pipe(mat, a, b, rad);
                }
            }
        }
        for q in level.solids.iter().filter(|q| !q.mat.is_empty()) {
            let c = q.at + Vec3::Y * q.size.y * 0.5;
            if level.room_at(c).map(|x| &x.id) != Some(&r.id) && !(i == 0 && level.room_at(c).is_none()) {
                continue;
            }
            let rot = hc_sim::level::yaw_quat(q.yaw);
            m.block(&q.mat, c, q.size, rot, 0.02);
            if q.size.y > 0.6 && q.size.y < 2.2 && q.size.x.min(q.size.z) > 0.6 {
                // A top that overhangs and a dark plinth make a counter out of a box.
                m.block(
                    s.trim,
                    q.at + Vec3::Y * (q.size.y - 0.02),
                    Vec3::new(q.size.x + 0.06, 0.045, q.size.z + 0.06),
                    rot,
                    0.012,
                );
                m.block(
                    "rubber_black",
                    q.at + Vec3::Y * 0.05,
                    Vec3::new(q.size.x + 0.02, 0.1, q.size.z + 0.02),
                    rot,
                    0.008,
                );
            }
        }
        // Lines painted on the floor.
        for p in level
            .paths
            .iter()
            .filter(|(n, p)| {
                n.starts_with("stripe") && p.len() > 1 && level.room_at(p[0] + Vec3::Y).map(|x| &x.id) == Some(&r.id)
            })
            .map(|x| x.1)
        {
            let side = |i: usize| {
                let d = p[(i + 1).min(p.len() - 1)] - p[i.saturating_sub(1)];
                d.cross(Vec3::Y).normalize_or(Vec3::X) * 0.09
            };
            let mut l = 0.0;
            for i in 1..p.len() {
                let (a, b, n) = (p[i - 1] + Vec3::Y * 0.004, p[i] + Vec3::Y * 0.004, (p[i] - p[i - 1]).length());
                let (sa, sb) = (side(i - 1), side(i));
                let s = Shade { occ: 1.0, wear: 0.3, grime: 0.15 };
                m.quad(
                    "floor_paint",
                    [a - sa, a + sa, b + sb, b - sb],
                    [Vec2::new(0.0, l), Vec2::new(0.15, l), Vec2::new(0.15, l + n), Vec2::new(0.0, l + n)],
                    [s; 4],
                );
                l += n;
            }
        }
        for q in level.ramps.iter() {
            let mid = (q.from + q.to) * 0.5;
            if level.room_at(mid + Vec3::Y * 0.3).map(|x| &x.id) != Some(&r.id) {
                continue;
            }
            let d = q.to - q.from;
            let flat = Vec3::new(d.x, 0.0, d.z);
            let (dir, len) = (flat.normalize_or(Vec3::Z), flat.length());
            let rot = Quat::from_rotation_y(dir.x.atan2(dir.z));
            if q.stairs {
                let n = (d.y.abs() / 0.17).round().max(1.0) as i32;
                for k in 0..n {
                    let t = (k as f32 + 0.5) / n as f32;
                    let y = q.from.y + d.y * (k + 1) as f32 / n as f32;
                    let c = q.from + dir * len * t;
                    let tread = len / n as f32;
                    m.block(
                        "service_grate",
                        Vec3::new(c.x, y - 0.025, c.z),
                        Vec3::new(q.width, 0.05, tread + 0.03),
                        rot,
                        0.006,
                    );
                    m.block(
                        "dark_steel",
                        Vec3::new(c.x, y - 0.12, c.z) + dir * tread * 0.45,
                        Vec3::new(q.width, 0.17, 0.02),
                        rot,
                        0.003,
                    );
                }
            } else {
                let tilt = Quat::from_rotation_x(-(d.y / len).atan());
                m.block("service_grate", mid - Vec3::Y * 0.04, Vec3::new(q.width, 0.08, d.length()), rot * tilt, 0.01);
            }
        }
        out.push(finish(m, format!("shell/{}/{}", level.id, r.id)));
    }
    out
}

fn finish(m: Mesh<'_>, name: String) -> Model {
    let (mut vertices, mut indices, mut primitives) = (Vec::new(), Vec::new(), Vec::new());
    let (mut lo, mut hi) = (Vec3::MAX, Vec3::MIN);
    for (mat, (v, i)) in m.parts {
        let base = vertices.len() as u32;
        let min = v.iter().fold(Vec3::MAX, |a, v| a.min(v.position.into()));
        let max = v.iter().fold(Vec3::MIN, |a, v| a.max(v.position.into()));
        primitives.push(Primitive {
            node: 0,
            skinned: false,
            material: MaterialRef::Shared(mat),
            first_index: indices.len() as u32,
            index_count: i.len() as u32,
            min,
            max,
        });
        (lo, hi) = (lo.min(min), hi.max(max));
        vertices.extend(v);
        indices.extend(i.into_iter().map(|k| k + base));
    }
    if vertices.is_empty() {
        (lo, hi) = (Vec3::ZERO, Vec3::ZERO);
    }
    let root = Node {
        name: "shell".into(),
        parent: None,
        translation: Vec3::ZERO,
        rotation: Quat::IDENTITY,
        scale: Vec3::ONE,
    };
    Model {
        name,
        nodes: vec![root],
        primitives,
        vertices,
        indices,
        joints: vec![],
        clips: vec![],
        textured: vec![],
        min: lo,
        max: hi,
    }
}
