//! Collision only: walls, solids, doors and moving props, and the questions asked of them.

use crate::level::{Level, Wall};
use glam::{Mat4, Quat, Vec3};
use rapier3d::control::{CharacterAutostep, CharacterLength, KinematicCharacterController};
use rapier3d::prelude::*;
use std::collections::BTreeMap;

pub const THICK: f32 = 0.2;

#[derive(Clone, Debug, PartialEq)]
pub enum Tag {
    Ground(String),
    Wall,
    Glass,
    Solid(String),
    Prop(String),
    Door(String),
}

pub struct Physics {
    bodies: RigidBodySet,
    colliders: ColliderSet,
    islands: IslandManager,
    broad: BroadPhaseBvh,
    narrow: NarrowPhase,
    pipeline: CollisionPipeline,
    tags: Vec<Tag>,
    pub doors: BTreeMap<String, ColliderHandle>,
    pub props: BTreeMap<String, (ColliderHandle, Vec3)>,
    solids: BTreeMap<String, ColliderHandle>,
}

#[derive(Clone, Debug)]
pub struct Hit {
    pub at: Vec3,
    pub normal: Vec3,
    pub dist: f32,
    pub tag: Tag,
}

impl Physics {
    pub fn new(level: &Level) -> Physics {
        let mut p = Physics {
            bodies: RigidBodySet::new(),
            colliders: ColliderSet::new(),
            islands: IslandManager::new(),
            broad: BroadPhaseBvh::new(),
            narrow: NarrowPhase::new(),
            pipeline: CollisionPipeline::new(),
            tags: vec![],
            doors: BTreeMap::new(),
            props: BTreeMap::new(),
            solids: BTreeMap::new(),
        };
        for (min, max, tag) in shell(level) {
            p.slab(min, max, Quat::IDENTITY, tag);
        }
        for s in &level.solids {
            let c = s.at + Vec3::Y * s.size.y * 0.5;
            let tag = if s.id.is_empty() { Tag::Ground("metal".into()) } else { Tag::Solid(s.id.clone()) };
            let h = p.slab(c - s.size * 0.5, c + s.size * 0.5, crate::level::yaw_quat(s.yaw), tag);
            if !s.id.is_empty() {
                p.solids.insert(s.id.clone(), h);
            }
        }
        for r in &level.ramps {
            let d = r.to - r.from;
            let flat = Vec3::new(d.x, 0.0, d.z);
            let side = flat.normalize_or(Vec3::Z).cross(Vec3::Y) * r.width * 0.5;
            let mut pts = Vec::new();
            for e in [r.from, r.to] {
                for s in [side, -side] {
                    pts.push(e + s);
                    pts.push(e + s - Vec3::Y * 0.3);
                }
            }
            if let Some(c) = ColliderBuilder::convex_hull(&pts) {
                p.insert(c, Tag::Ground("metal".into()));
            }
        }
        for q in &level.props {
            let Some(size) = q.solid else { continue };
            let off = Vec3::Y * size.y * 0.5;
            let c = q.at + off;
            let tag = Tag::Prop(q.id.clone());
            let h = p.slab(c - size * 0.5, c + size * 0.5, crate::level::yaw_quat(q.yaw), tag);
            if !q.id.is_empty() {
                p.props.insert(q.id.clone(), (h, off));
            }
        }
        for d in &level.doors {
            let half = Vec3::new(d.w * 0.5, d.h * 0.5, 0.06);
            let c = d.at + Vec3::Y * half.y;
            let h = p.slab(c - half, c + half, crate::level::yaw_quat(d.yaw), Tag::Door(d.id.clone()));
            p.doors.insert(d.id.clone(), h);
        }
        p.refresh();
        p
    }

    fn insert(&mut self, c: ColliderBuilder, tag: Tag) -> ColliderHandle {
        self.tags.push(tag);
        self.colliders.insert(c.user_data(self.tags.len() as u128 - 1))
    }

    fn slab(&mut self, min: Vec3, max: Vec3, rot: Quat, tag: Tag) -> ColliderHandle {
        let h = ((max - min) * 0.5).max(Vec3::splat(0.005));
        self.insert(ColliderBuilder::cuboid(h.x, h.y, h.z).position(Pose::from_parts((min + max) * 0.5, rot)), tag)
    }

    /// Bring the search tree up to date with whatever moved.
    pub fn refresh(&mut self) {
        self.pipeline.step(
            0.002,
            &mut self.islands,
            &mut self.broad,
            &mut self.narrow,
            &mut self.bodies,
            &mut self.colliders,
            &(),
            &(),
        );
    }

    pub fn set_door(&mut self, id: &str, blocked: bool) {
        if let Some(c) = self.doors.get(id).and_then(|h| self.colliders.get_mut(*h)) {
            if c.is_enabled() != blocked {
                c.set_enabled(blocked);
            }
        }
    }
    pub fn set_solid(&mut self, id: &str, on: bool) {
        if let Some(c) = self.solids.get(id).and_then(|h| self.colliders.get_mut(*h)) {
            if c.is_enabled() != on {
                c.set_enabled(on);
            }
        }
    }
    pub fn move_prop(&mut self, id: &str, m: Mat4, on: bool) {
        if let Some((h, off)) = self.props.get(id) {
            if let Some(c) = self.colliders.get_mut(*h) {
                let (_, r, t) = m.to_scale_rotation_translation();
                let to = t + r * *off;
                if (c.position().translation - to).length_squared() > 1e-8
                    || c.position().rotation.dot(r).abs() < 0.999_999
                {
                    c.set_position(Pose::from_parts(to, r));
                }
                if c.is_enabled() != on {
                    c.set_enabled(on);
                }
            }
        }
    }

    fn query<'a>(&'a self, filter: QueryFilter<'a>) -> QueryPipeline<'a> {
        self.broad.as_query_pipeline(self.narrow.query_dispatcher(), &self.bodies, &self.colliders, filter)
    }

    pub fn ray(&self, from: Vec3, dir: Vec3, max: f32) -> Option<Hit> {
        self.ray_if(from, dir, max, |_| true)
    }

    pub fn ray_if(&self, from: Vec3, dir: Vec3, max: f32, want: impl Fn(&Tag) -> bool) -> Option<Hit> {
        let dir = dir.normalize_or(Vec3::NEG_Y);
        let pass = |_: ColliderHandle, c: &Collider| want(&self.tags[c.user_data as usize]);
        let q = self.query(QueryFilter::new().predicate(&pass));
        let (h, r) = q.cast_ray_and_get_normal(&Ray::new(from, dir), max, true)?;
        let dist = r.time_of_impact;
        Some(Hit {
            at: from + dir * dist,
            normal: r.normal,
            dist,
            tag: self.tags[self.colliders[h].user_data as usize].clone(),
        })
    }

    /// Nothing solid between two points; glass does not hide.
    pub fn clear(&self, a: Vec3, b: Vec3) -> bool {
        let d = b - a;
        self.ray_if(a, d, d.length() - 0.02, |t| *t != Tag::Glass).is_none()
    }

    /// Whether an upright capsule fits standing at `foot`.
    pub fn fits(&self, foot: Vec3, height: f32, radius: f32) -> bool {
        let half = (height * 0.5 - radius).max(0.01);
        let shape = Capsule::new_y(half, radius - 0.02);
        let pos = Pose::from_translation(foot + Vec3::Y * (height * 0.5 + 0.03));
        self.query(QueryFilter::default()).intersect_shape(pos, &shape).next().is_none()
    }

    /// Slide an upright capsule standing at `foot` by `by`. Returns the new foot, and whether it stands on something.
    pub fn walk(&self, foot: Vec3, height: f32, radius: f32, by: Vec3) -> (Vec3, bool) {
        let c = KinematicCharacterController {
            offset: CharacterLength::Absolute(0.015),
            autostep: Some(CharacterAutostep {
                max_height: CharacterLength::Absolute(0.32),
                min_width: CharacterLength::Absolute(0.18),
                include_dynamic_bodies: false,
            }),
            max_slope_climb_angle: 50f32.to_radians(),
            min_slope_slide_angle: 52f32.to_radians(),
            snap_to_ground: Some(CharacterLength::Absolute(0.3)),
            ..Default::default()
        };
        let shape = Capsule::new_y(height * 0.5 - radius, radius);
        let go = |lift: f32| {
            let pos = Pose::from_translation(foot + Vec3::Y * (height * 0.5 + lift));
            let by = by - Vec3::Y * lift;
            let m = c.move_shape(crate::DT, &self.query(QueryFilter::default()), &shape, &pos, by, |_| {});
            (foot + Vec3::Y * lift + m.translation, m.grounded)
        };
        // The floor under the feet can catch the shape for one step where nothing stands in the way. Whoever got
        // clearly less far than they walked tries again from just above it, and keeps whichever went further.
        let gone = |at: Vec3| Vec3::new(at.x - foot.x, 0.0, at.z - foot.z).dot(Vec3::new(by.x, 0.0, by.z));
        let full = by.x * by.x + by.z * by.z;
        let mut best = go(0.0);
        for lift in [0.02, 0.06] {
            if gone(best.0) >= full * 0.98 {
                break;
            }
            let next = go(lift);
            if gone(next.0) > gone(best.0) + full * 0.01 {
                best = next;
            }
        }
        best
    }

    pub fn ground(&self, foot: Vec3) -> String {
        match self.ray(foot + Vec3::Y * 0.3, Vec3::NEG_Y, 0.8).map(|h| h.tag) {
            Some(Tag::Ground(s)) => s,
            _ => "metal".into(),
        }
    }
}

/// The walls, floors and ceilings of every room as boxes.
pub fn shell(level: &Level) -> Vec<(Vec3, Vec3, Tag)> {
    let mut out = Vec::new();
    for r in &level.rooms {
        let (a, b, t) = (r.min, r.max, THICK);
        for w in [Wall::N, Wall::S, Wall::E, Wall::W, Wall::Floor, Wall::Ceiling] {
            if r.no_walls.contains(&w) {
                continue;
            }
            // u runs along the wall; v is height, or z for floor and ceiling.
            let (u0, u1, v0, v1) = match w {
                Wall::N | Wall::S => (a.x - t, b.x + t, a.y, b.y),
                Wall::E | Wall::W => (a.z - t, b.z + t, a.y, b.y),
                _ => (a.x - t, b.x + t, a.z - t, b.z + t),
            };
            let flat = matches!(w, Wall::Floor | Wall::Ceiling);
            let mut push = |u: [f32; 2], v: [f32; 2], tag: Tag| {
                if u[1] - u[0] < 0.005 || v[1] - v[0] < 0.005 {
                    return;
                }
                let (lo, hi) = match w {
                    Wall::N => (Vec3::new(u[0], v[0], a.z - t), Vec3::new(u[1], v[1], a.z)),
                    Wall::S => (Vec3::new(u[0], v[0], b.z), Vec3::new(u[1], v[1], b.z + t)),
                    Wall::W => (Vec3::new(a.x - t, v[0], u[0]), Vec3::new(a.x, v[1], u[1])),
                    Wall::E => (Vec3::new(b.x, v[0], u[0]), Vec3::new(b.x + t, v[1], u[1])),
                    Wall::Floor => (Vec3::new(u[0], a.y - 0.4, v[0]), Vec3::new(u[1], a.y, v[1])),
                    Wall::Ceiling => (Vec3::new(u[0], b.y, v[0]), Vec3::new(u[1], b.y + t, v[1])),
                };
                out.push((lo, hi, tag));
            };
            let solid = if w == Wall::Floor { Tag::Ground(r.floor.clone()) } else { Tag::Wall };
            let mut holes: Vec<_> = r.openings.iter().filter(|o| o.wall == w).collect();
            holes.sort_by(|p, q| p.at.total_cmp(&q.at));
            let mut u = u0;
            for o in holes {
                let (l, h) = (o.at - o.w * 0.5, o.at + o.w * 0.5);
                push([u, l], [v0, v1], solid.clone());
                let (lo, hi) =
                    if flat { (o.at2 - o.h * 0.5, o.at2 + o.h * 0.5) } else { (v0 + o.sill, v0 + o.sill + o.h) };
                push([l.max(u), h], [v0, lo], solid.clone());
                push([l.max(u), h], [hi, v1], solid.clone());
                if o.glass {
                    push([l.max(u), h], [lo.max(v0), hi.min(v1)], Tag::Glass);
                }
                u = u.max(h);
            }
            push([u, u1], [v0, v1], solid);
        }
    }
    out
}
