//! A walking grid over one level, and shortest ways across it.

use crate::level::Level;
use crate::physics::Physics;
use glam::Vec3;
use std::cmp::Reverse;
use std::collections::{BinaryHeap, HashMap};

const CELL: f32 = 0.4;

pub struct Nav {
    /// Standing height of each walkable cell.
    cells: HashMap<(i32, i32, i32), f32>,
}

type Key = (i32, i32, i32);

fn storey(y: f32) -> i32 {
    (y / 2.0).floor() as i32
}

impl Nav {
    pub fn new(level: &Level, physics: &Physics, radius: f32) -> Nav {
        let mut nav = Nav { cells: HashMap::new() };
        nav.fill(level, physics, radius, Vec3::MIN, Vec3::MAX);
        nav
    }

    /// Look again at what can be walked on between two corners, after something heavy has moved there.
    pub fn fill(&mut self, level: &Level, physics: &Physics, radius: f32, lo: Vec3, hi: Vec3) {
        let cells = &mut self.cells;
        cells.retain(|k, _| {
            let (x, z) = (k.0 as f32 * CELL, k.2 as f32 * CELL);
            x < lo.x || x > hi.x || z < lo.z || z > hi.z
        });
        let mut ranges: Vec<(Vec3, Vec3)> = level.rooms.iter().map(|r| (r.min, r.max)).collect();
        // Doorways lie between rooms.
        ranges.extend(level.doors.iter().map(|d| (d.at - Vec3::new(1.2, 0.1, 1.2), d.at + Vec3::new(1.2, 1.0, 1.2))));
        for (a, b) in ranges {
            let (a, b) = (Vec3::new(a.x.max(lo.x), a.y, a.z.max(lo.z)), Vec3::new(b.x.min(hi.x), b.y, b.z.min(hi.z)));
            for i in (a.x / CELL).floor() as i32 - 1..=(b.x / CELL).ceil() as i32 + 1 {
                for k in (a.z / CELL).floor() as i32 - 1..=(b.z / CELL).ceil() as i32 + 1 {
                    let (x, z) = (i as f32 * CELL, k as f32 * CELL);
                    if x < lo.x || x > hi.x || z < lo.z || z > hi.z {
                        continue;
                    }
                    let mut top = b.y.min(a.y + 6.0);
                    // A column may be walkable on several levels (under and on a gallery).
                    for _ in 0..24 {
                        let from = Vec3::new(i as f32 * CELL, top - 0.05, k as f32 * CELL);
                        let Some(h) = physics.ray(from, Vec3::NEG_Y, top - a.y + 0.5) else { break };
                        // Still inside the wall over a doorway: start again lower down.
                        if h.dist <= 0.01 {
                            top -= 0.4;
                            if top < a.y + 0.2 {
                                break;
                            }
                            continue;
                        }
                        if h.dist > 0.01 && h.normal.y > 0.6 && physics.fits(h.at + Vec3::Y * 0.1, 1.7, radius) {
                            cells.insert((i, storey(h.at.y + 0.2), k), h.at.y);
                        }
                        top = h.at.y - 0.4;
                        if top < a.y + 0.2 {
                            break;
                        }
                    }
                }
            }
        }
    }

    fn nearest(&self, p: Vec3) -> Option<Key> {
        let (x, z) = ((p.x / CELL).round() as i32, (p.z / CELL).round() as i32);
        let mut best = None;
        for r in 0..7i32 {
            for i in -r..=r {
                for k in -r..=r {
                    if i.abs().max(k.abs()) != r {
                        continue;
                    }
                    for s in storey(p.y) - 1..=storey(p.y) + 1 {
                        if let Some(y) = self.cells.get(&(x + i, s, z + k)) {
                            let d = (i * i + k * k) as f32 + (y - p.y).abs() * 8.0;
                            if best.is_none_or(|(b, _)| d < b) {
                                best = Some((d, (x + i, s, z + k)));
                            }
                        }
                    }
                }
            }
            if best.is_some_and(|b: (f32, Key)| b.0 < 6.0 + (r * r) as f32) {
                break;
            }
        }
        best.map(|b| b.1)
    }

    pub fn can_stand(&self, p: Vec3) -> bool {
        self.nearest(p)
            .is_some_and(|k| (Vec3::new(k.0 as f32 * CELL, p.y, k.2 as f32 * CELL) - p).length() < CELL * 1.5)
    }

    /// Way points from `a` to `b`, corners only. Empty when there is no way. `open` refuses cells (closed doors).
    pub fn path(&self, a: Vec3, b: Vec3, open: impl Fn(Vec3) -> bool) -> Vec<Vec3> {
        let (Some(s), Some(g)) = (self.nearest(a), self.nearest(b)) else { return vec![] };
        let at = |k: Key| Vec3::new(k.0 as f32 * CELL, self.cells[&k], k.2 as f32 * CELL);
        let h = |k: Key| {
            let (dx, dz) = ((k.0 - g.0).abs(), (k.2 - g.2).abs());
            (dx.max(dz) * 10 + dx.min(dz) * 4) as u32
        };
        let mut cost: HashMap<Key, u32> = HashMap::from([(s, 0)]);
        let mut from: HashMap<Key, Key> = HashMap::new();
        let mut heap = BinaryHeap::from([(Reverse(h(s)), s)]);
        // A table top or a shelf cannot be stood on by walking there: then the nearest place beside it will do.
        let mut close = (f32::MAX, s);
        let mut end = None;
        while let Some((_, k)) = heap.pop() {
            let far = (at(k) - b) * Vec3::new(1.0, 0.5, 1.0);
            if far.length() < close.0 {
                close = (far.length(), k);
            }
            if k == g {
                end = Some(k);
                break;
            }
            let here = cost[&k];
            let y = self.cells[&k];
            for (dx, dz) in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)] {
                let step = |dx: i32, dz: i32| {
                    (k.1 - 1..=k.1 + 1)
                        .map(|s| (k.0 + dx, s, k.2 + dz))
                        .filter(|n| self.cells.get(n).is_some_and(|v| (v - y).abs() < 0.45))
                        .min_by(|a, b| (self.cells[a] - y).abs().total_cmp(&(self.cells[b] - y).abs()))
                };
                let Some(n) = step(dx, dz) else { continue };
                if dx != 0 && dz != 0 && (step(dx, 0).is_none() || step(0, dz).is_none()) {
                    continue;
                }
                if !open(at(n)) {
                    continue;
                }
                let c = here + if dx != 0 && dz != 0 { 14 } else { 10 };
                if cost.get(&n).is_none_or(|o| c < *o) {
                    cost.insert(n, c);
                    from.insert(n, k);
                    heap.push((Reverse(c + h(n)), n));
                }
            }
        }
        let Some(k) = end.or((close.0 < 1.9).then_some(close.1)) else { return vec![] };
        let mut way = vec![k];
        while let Some(p) = from.get(&way[way.len() - 1]) {
            way.push(*p);
        }
        way.reverse();
        // Not back to the middle of the cell one stands in.
        let mut out = vec![];
        for i in 1..way.len().saturating_sub(1) {
            let d = |a: Key, b: Key| (b.0 - a.0, b.2 - a.2);
            if d(way[i - 1], way[i]) != d(way[i], way[i + 1]) {
                out.push(at(way[i]));
            }
        }
        out.push(if end.is_some() { Vec3::new(b.x, at(k).y, b.z) } else { at(k) });
        out
    }
}
