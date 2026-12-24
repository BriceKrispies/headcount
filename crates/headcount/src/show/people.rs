//! People: their clips blended into one another, their gaze and speech, and what they carry.

use crate::stage::{Stage, at, key, yaw};
use glam::{Mat4, Quat, Vec2, Vec3};
use hc_asset::{Model, Pose};
use hc_render::{Draw, Scene};
use hc_sim::Sim;
use hc_sim::actors::{Actor, once};
use std::collections::HashMap;
use std::sync::Arc;

/// Seconds one clip takes to pass into the next.
const BLEND: f32 = 0.4;
/// From the wrist to the underside of the case whose handle it holds, and the wrist's place when it hangs at the side.
const CASE_BELOW: Vec3 = Vec3::new(0.022, -0.364, -0.013);
const AT_SIDE: Vec3 = Vec3::new(0.33, 0.80, 0.03);
/// A moment of the lift at which the left hand has the case hanging upright beside her.
const GRIP_T: f32 = 1.6;

/// How far a clip lets the head and the eyes follow something else than what the clip has them do.
fn freedom(clip: &str) -> (f32, f32) {
    match clip {
        "sleep" | "wake" | "wake_glass" | "grief" | "carousel_reach" | "kneel_work" | "pull_release" | "look_up"
        | "look_back" | "turn_look" => (0.0, 0.0),
        // A receiver is held to the ear, a paper is being read.
        "radio_listen" | "hold_receiver" | "roll_call" | "carousel_lift_case" => (0.0, 1.0),
        "sit" | "sit_exhausted" | "wait_huddle" | "radio_hold" => (0.6, 1.0),
        _ => (1.0, 1.0),
    }
}

fn clip_time(a: &Actor, clip: &str, t: f32, offset: f32) -> f32 {
    match clip {
        "walk" => t * a.speed / (1.2 * a.scale),
        _ if once(clip).is_some() => t,
        _ => t + offset,
    }
}

fn play(pose: &mut Pose, m: &Model, a: &Actor, clip: &str, t: f32, offset: f32, w: f32) {
    if let Some(c) = m.clip(clip) {
        pose.apply(m, c, clip_time(a, clip, t, offset), once(clip).is_none(), w);
    }
}

/// Turn a node by `q` given in the model's axes.
fn turn(pose: &mut Pose, m: &Model, node: usize, q: Quat) {
    let parent = m.nodes[node].parent.map_or(Quat::IDENTITY, |p| pose.world[p].to_scale_rotation_translation().1);
    pose.turn(node, parent.inverse() * q * parent);
}

struct Posed {
    base: Mat4,
    pose: Pose,
    /// Where the prop in the hand is, if the hand has it.
    held: Option<Mat4>,
}

fn pose(stage: &mut Stage, sim: &Sim, id: &str, a: &Actor, m: &Model, dt: f32) -> Posed {
    let base = at(a.pos, yaw(a.yaw)) * Mat4::from_scale(Vec3::splat(a.scale));
    let mut pose = Pose::rest(m);
    // Two people with the same clip do not move as one.
    let offset = id.bytes().fold(0u32, |h, b| h.wrapping_mul(31).wrapping_add(b as u32)) as f32 % 700.0 * 0.01;
    let k = (a.mix / BLEND).clamp(0.0, 1.0);
    let k = k * k * (3.0 - 2.0 * k);
    if k < 1.0 && !a.was.is_empty() {
        play(&mut pose, m, a, &a.was, a.was_t, offset, 1.0);
        play(&mut pose, m, a, &a.clip, a.clip_t, offset, k);
    } else {
        play(&mut pose, m, a, &a.clip, a.clip_t, offset, 1.0);
    }
    pose.solve(m);

    let speaking = sim.speaker() == Some(id);
    if let Some(j) = m.node("jaw").filter(|_| speaking || a.clip.starts_with("talk_")) {
        let t = sim.s.talk.t;
        let open = if speaking {
            ((t * 17.0).sin() * 0.5 + (t * 10.3 + 1.0).sin() * 0.5 + 0.25).clamp(0.0, 1.0) * 0.13
        } else {
            0.0
        };
        pose.local[j].1 = Quat::from_rotation_x(open) * m.nodes[j].rotation;
        pose.solve(m);
    }

    let goal = match a.look.as_str() {
        "" => None,
        "player" => Some(sim.s.player.eye()),
        mark => sim.level.marks.get(mark).map(|m| Vec3::new(m[0], m[1] + 0.4, m[2])),
    };
    let (head_free, eyes_free) = freedom(&a.clip);
    let mut want = Vec2::ZERO;
    if let (Some(g), Some(h)) = (goal, m.node("head")) {
        let local = base.inverse().transform_point3(g) - pose.world[h].w_axis.truncate() - Vec3::Y * 0.08;
        let d = local.normalize_or(Vec3::Z);
        // Nobody wrings their neck to look behind them.
        if d.z > -0.35 {
            want = Vec2::new(d.x.atan2(d.z).clamp(-1.35, 1.35), (-d.y).asin().clamp(-0.6, 0.7));
        }
    }
    let seen = stage.gaze.entry(id.to_string()).or_insert((Vec2::ZERO, 0.0));
    let ease = 1.0 - (-dt * 4.5).exp();
    seen.0 += (want - seen.0) * ease;
    seen.1 += (head_free - seen.1) * ease;
    let (look, free) = *seen;
    if look.length() > 0.002 {
        let mut left = look;
        for (name, share) in [("chest", 0.12), ("neck", 0.26), ("head", 0.4)] {
            if let Some(n) = m.node(name) {
                let q = look * share * free;
                left -= q;
                turn(&mut pose, m, n, Quat::from_rotation_y(q.x) * Quat::from_rotation_x(q.y));
                pose.solve(m);
            }
        }
        let e = (left * eyes_free).clamp(Vec2::new(-0.5, -0.3), Vec2::new(0.5, 0.35));
        for name in ["eye_l", "eye_r"] {
            if let Some(n) = m.node(name) {
                turn(&mut pose, m, n, Quat::from_rotation_y(e.x) * Quat::from_rotation_x(e.y));
            }
        }
        pose.solve(m);
    }
    let held = hold(a, m, &mut pose, base);
    Posed { base, pose, held }
}

/// The left hand closed on a handle: hanging at the side, or wherever the lift has it.
fn hold(a: &Actor, m: &Model, pose: &mut Pose, base: Mat4) -> Option<Mat4> {
    if a.holds.is_empty() {
        return None;
    }
    let (up, fore, hand) = (m.node("upper_l")?, m.node("fore_l")?, m.node("hand_l")?);
    let below = Mat4::from_rotation_translation(yaw(90.0), CASE_BELOW);
    if a.clip != "carousel_lift_case" {
        let lift = m.clip("carousel_lift_case")?;
        let mut grip = Pose::rest(m);
        grip.apply(m, lift, GRIP_T, false, 1.0);
        grip.solve(m);
        for (i, n) in m.nodes.iter().enumerate() {
            if n.name.ends_with("_l")
                && ["thumb", "index", "middle", "ring", "pinky"].iter().any(|f| n.name.starts_with(f))
            {
                pose.local[i] = grip.local[i];
            }
        }
        pose.reach(m, up, fore, hand, AT_SIDE, Vec3::new(0.6, 0.9, -1.0));
        let was = pose.world[hand].to_scale_rotation_translation().1;
        turn(pose, m, hand, grip.world[hand].to_scale_rotation_translation().1 * was.inverse());
        pose.solve(m);
    }
    let wrist = pose.world[hand].w_axis.truncate();
    Some(base * Mat4::from_translation(wrist) * below)
}

/// The case on its way from the belt to the floor: it follows the clip's own bone.
fn lifted(sim: &Sim, a: &Actor, m: &Model, p: &Posed) -> Option<(String, Mat4)> {
    if a.clip != "carousel_lift_case" || !a.holds.is_empty() || a.clip_t > 1.8 || sim.is("case_moved") {
        return None;
    }
    let from = *sim.carried.get("case_eli")?;
    let bone = p.pose.world[m.node("case")?] * Mat4::from_rotation_x(std::f32::consts::FRAC_PI_2);
    let to = p.base * bone;
    // The belt never brings it to quite the same place; her hand settles on it before it leaves.
    let k = (a.clip_t / 0.55).clamp(0.0, 1.0);
    let ((_, qa, pa), (_, qb, pb)) = (from.to_scale_rotation_translation(), to.to_scale_rotation_translation());
    Some(("case_eli".into(), Mat4::from_rotation_translation(qa.slerp(qb, k), pa.lerp(pb, k))))
}

/// Draws everybody; returns where the props in their hands are.
pub fn draw(stage: &mut Stage, sim: &Sim, dt: f32, sc: &mut Scene) -> HashMap<String, Mat4> {
    let lib = stage.lib.clone();
    let mut hands = HashMap::new();
    for (id, a) in sim.s.actors.iter().filter(|(_, a)| a.shown) {
        let Some(mid) = lib.id(&a.model) else { continue };
        let m = lib.model(mid);
        let p = pose(stage, sim, id, a, m, dt);
        if let Some(q) = p.held {
            hands.insert(a.holds.clone(), q);
        }
        hands.extend(lifted(sim, a, m, &p));
        sc.draws.push(Draw { nodes: Some(Arc::new(p.pose.world)), key: key(3, id), ..Draw::new(mid, p.base) });
    }
    hands
}
