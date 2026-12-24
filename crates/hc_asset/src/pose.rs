use crate::{Model, Track};
use glam::{Mat4, Quat, Vec3};

/// Local transforms of every node of a model, and the matrices they add up to.
#[derive(Clone, Debug)]
pub struct Pose {
    pub local: Vec<(Vec3, Quat, Vec3)>,
    pub world: Vec<Mat4>,
}

impl Pose {
    pub fn rest(model: &Model) -> Pose {
        let local: Vec<_> = model.nodes.iter().map(|n| (n.translation, n.rotation, n.scale)).collect();
        let mut p = Pose { world: vec![Mat4::IDENTITY; local.len()], local };
        p.solve(model);
        p
    }

    pub fn reset(&mut self, model: &Model) {
        for (l, n) in self.local.iter_mut().zip(&model.nodes) {
            *l = (n.translation, n.rotation, n.scale);
        }
    }

    /// Blend a clip over the current pose. `weight` 1 replaces it.
    pub fn apply(&mut self, model: &Model, clip: usize, time: f32, looping: bool, weight: f32) {
        self.apply_where(model, clip, time, looping, |_| weight);
    }

    pub fn apply_where(&mut self, m: &Model, clip: usize, time: f32, looping: bool, weight: impl Fn(usize) -> f32) {
        let Some(c) = m.clips.get(clip) else { return };
        let t = if looping && c.duration > 0.0 { time.rem_euclid(c.duration) } else { time.clamp(0.0, c.duration) };
        for tr in &c.tracks {
            let w = weight(tr.node);
            if w <= 0.0 {
                continue;
            }
            let (a, b, k) = span(tr, t);
            let l = &mut self.local[tr.node];
            if !tr.translations.is_empty() {
                l.0 = l.0.lerp(tr.translations[a].lerp(tr.translations[b], k), w);
            }
            if !tr.rotations.is_empty() {
                l.1 = l.1.slerp(tr.rotations[a].slerp(tr.rotations[b], k), w).normalize();
            }
        }
    }

    /// Turn a node by `q`, in its parent's axes, on top of its present rotation.
    pub fn turn(&mut self, node: usize, q: Quat) {
        self.local[node].1 = (q * self.local[node].1).normalize();
    }

    pub fn shift(&mut self, node: usize, by: Vec3) {
        self.local[node].0 += by;
    }

    /// Recompute the matrices from the local transforms.
    pub fn solve(&mut self, model: &Model) {
        for i in 0..self.local.len() {
            self.world[i] = self.place(model, i);
        }
    }

    fn place(&self, model: &Model, i: usize) -> Mat4 {
        let (t, r, s) = self.local[i];
        let m = Mat4::from_scale_rotation_translation(s, r, t);
        model.nodes[i].parent.map_or(m, |p| self.world[p] * m)
    }

    /// Two-bone reach: turns `upper` and `lower` so that `tip` comes to `target` (model space), elbow toward `pole`.
    /// Leaves the matrices solved. Returns how far short the reach falls.
    pub fn reach(&mut self, model: &Model, upper: usize, lower: usize, tip: usize, target: Vec3, pole: Vec3) -> f32 {
        self.solve(model);
        let at = |p: &Pose, n: usize| p.world[n].w_axis.truncate();
        let (a, b, c) = (at(self, upper), at(self, lower), at(self, tip));
        let (la, lb) = ((b - a).length(), (c - b).length());
        let to = target - a;
        let d = to.length().clamp((la - lb).abs() + 1e-3, la + lb - 1e-3);
        let dir = to.normalize_or(Vec3::NEG_Y);
        let side = (pole - a - dir * (pole - a).dot(dir)).normalize_or(dir.any_orthonormal_vector());
        let x = (la * la - lb * lb + d * d) / (2.0 * d);
        let elbow = a + dir * x + side * (la * la - x * x).max(0.0).sqrt();
        self.aim(model, upper, b, elbow);
        let c = at(self, tip);
        self.aim(model, lower, c, a + dir * d);
        (target - at(self, tip)).length()
    }

    /// Turn `node` about its own origin so that the point now at `from` lies along the way to `to` (model space).
    pub fn aim(&mut self, model: &Model, node: usize, from: Vec3, to: Vec3) {
        let o = self.world[node].w_axis.truncate();
        let (f, t) = ((from - o).normalize_or_zero(), (to - o).normalize_or_zero());
        if f == Vec3::ZERO || t == Vec3::ZERO {
            return;
        }
        let parent =
            model.nodes[node].parent.map_or(Quat::IDENTITY, |p| self.world[p].to_scale_rotation_translation().1);
        self.turn(node, parent.inverse() * Quat::from_rotation_arc(f, t) * parent);
        self.solve(model);
    }
}

fn span(t: &Track, time: f32) -> (usize, usize, f32) {
    let i = t.times.partition_point(|&x| x <= time);
    if i == 0 {
        return (0, 0, 0.0);
    }
    if i >= t.times.len() {
        return (t.times.len() - 1, t.times.len() - 1, 0.0);
    }
    (i - 1, i, (time - t.times[i - 1]) / (t.times[i] - t.times[i - 1]).max(1e-6))
}
