//! The docking engine at the end of the bridge, posed from the Captain's state: lens, shutters and the two clamps.

use crate::stage::{Stage, at, key, yaw};
use glam::{Quat, Vec3};
use hc_asset::{Model, Pose};
use hc_render::{Draw, Light, Particle, Scene};
use hc_sim::Sim;
use hc_sim::machines::captain::{AT, BAR, BITE, BLOW, Captain, SLAM_RADIUS, WARN, WIND};
use std::f32::consts::{FRAC_PI_2, PI};
use std::sync::Arc;

/// Segment lengths: upper arm, forearm, wrist to the tip of the jaw.
const UPPER: f32 = 5.8;
const FORE: f32 = 3.1;
const HAND: f32 = 3.1;

/// The shoulders ride out along the bridge on booms, drawing in a little to clear the passengers' tube.
const RUN: Vec3 = Vec3::new(-0.066, 0.0, 0.998);
const RUN_MAX: f32 = 12.5;
/// How far from its shoulder an arm likes to work.
const EASY: f32 = 7.6;

/// At rest its right clamp has its teeth over the handrail and grinds there; its left hangs open over the side.
const GRIND: Vec3 = Vec3::new(-3.86, 0.95, 6.9);
const HANG: Vec3 = Vec3::new(3.6, 3.1, 6.8);
/// The top of that handrail.
const RAIL_Y: f32 = 1.24;
/// Where the open jaws turn their flat toward: a man's eyes further up the bridge.
const ONLOOKER: Vec3 = Vec3::new(-1.5, 1.6, 16.0);

/// How an arm's elbow and jaws are carried, apart from where its tip is.
#[derive(Clone, Copy)]
struct Carry {
    /// The way the elbow bends.
    pole: Vec3,
    /// How far the wrist rolls to show both jaws to someone coming up the bridge.
    show: f32,
}

impl Carry {
    fn rest(side: f32) -> Carry {
        let pole = if side > 0.0 { Vec3::new(1.6, 0.7, -0.6) } else { Vec3::new(-0.1, 1.0, -0.2) };
        Carry { pole, show: 1.0 }
    }
    /// Toward the plain working carriage: what a strike and a fallen arm use.
    fn work(self, side: f32, k: f32) -> Carry {
        // The elbow beside the passengers' tube goes up, not out.
        let plain = Vec3::new(if side > 0.0 { 0.5 } else { -0.1 }, 1.0, -0.2);
        Carry { pole: self.pole.lerp(plain, k), show: self.show * (1.0 - k) }
    }
}

/// How far out a shoulder must ride for the wrist to be within easy reach.
fn run_out(v: Vec3, dir: Vec3) -> f32 {
    let along = v.dot(dir);
    let aside = (v.length_squared() - along * along).max(0.0);
    (along - (EASY * EASY - aside).max(0.0).sqrt()).clamp(0.0, RUN_MAX)
}

/// The machine faces north, so its own +X is west.
fn local(world: Vec3) -> Vec3 {
    Vec3::new(AT.x - world.x, world.y, AT.z - world.z)
}

fn ease(x: f32) -> f32 {
    let x = x.clamp(0.0, 1.0);
    x * x * (3.0 - 2.0 * x)
}

/// Put a jaw's tip at a place, pointing a way, both in the machine's frame.
fn arm(m: &Model, pose: &mut Pose, side: &str, tip: Vec3, dir: Vec3, open: f32, carry: Carry) {
    let node = |n: &str| m.node(&format!("{side}{n}"));
    let (Some(n0), Some(n1), Some(n2), Some(n3)) = (node("0"), node("1"), node("2"), node("3")) else { return };
    let rest = pose.world[n0].w_axis.truncate();
    let d = dir.normalize();
    let along = Vec3::new(RUN.x * if side == "l" { 1.0 } else { -1.0 }, 0.0, RUN.z);
    let out = run_out(tip - d * HAND - rest, along);
    let shoulder = rest + along * out;
    pose.local[n0].0 += along * out;
    for k in 1..=3 {
        if let Some(n) = node(&format!("_boom{k}")) {
            pose.local[n].0 += along * out * k as f32 / 3.0;
            pose.local[n].1 = Quat::from_rotation_arc(Vec3::Z, along);
        }
    }
    let to = tip - d * HAND - shoulder;
    let len = to.length().clamp(UPPER - FORE + 0.01, UPPER + FORE - 0.01);
    let u = to.normalize_or(Vec3::Z);
    let bend = (carry.pole - u * carry.pole.dot(u)).normalize_or(Vec3::Y);
    let x = (UPPER * UPPER - FORE * FORE + len * len) / (2.0 * len);
    let elbow = u * x + bend * (UPPER * UPPER - x * x).max(0.0).sqrt();
    // Yaw, then pitch, takes a link's +Z to the way it should point.
    let angles = |v: Vec3| (v.x.atan2(v.z), -v.y.clamp(-1.0, 1.0).asin());
    let turn = |(y, p): (f32, f32)| Quat::from_rotation_y(y) * Quat::from_rotation_x(p);
    let (y, p) = angles(elbow / UPPER);
    pose.local[n0].1 = Quat::from_rotation_y(y);
    pose.local[n1].1 = Quat::from_rotation_x(p);
    let upper = turn((y, p));
    let fore = turn(angles(upper.inverse() * (u * len - elbow).normalize()));
    pose.local[n2].1 = fore;
    let hand = turn(angles((upper * fore).inverse() * d));
    // The jaws part along the wrist's X, so both are seen when its Y looks at the onlooker.
    let face = (upper * fore * hand).inverse() * (ONLOOKER - tip);
    let mut roll = (-face.x).atan2(face.y);
    if roll.abs() > FRAC_PI_2 {
        roll -= PI.copysign(roll);
    }
    pose.local[n3].1 = hand * Quat::from_rotation_z(roll * carry.show);
    for (jaw, s) in [("_jaw_a", 1.0), ("_jaw_b", -1.0)] {
        if let Some(k) = node(jaw) {
            pose.local[k].1 = Quat::from_rotation_y(open * s);
        }
    }
}

/// Each ram's two halves look at one another.
fn rams(m: &Model, pose: &mut Pose) {
    pose.solve(m);
    for (a, b) in [("l_ram_a", "l_ram_b"), ("r_ram_a", "r_ram_b")] {
        let (Some(a), Some(b)) = (m.node(a), m.node(b)) else { continue };
        let (pa, pb) = (pose.world[a].w_axis.truncate(), pose.world[b].w_axis.truncate());
        for (n, to) in [(a, pb - pa), (b, pa - pb)] {
            let parent = m.nodes[n].parent.map_or(Quat::IDENTITY, |p| pose.world[p].to_scale_rotation_translation().1);
            pose.local[n].1 = parent.inverse() * Quat::from_rotation_arc(Vec3::Z, to.normalize_or(Vec3::Z));
        }
    }
    pose.solve(m);
}

/// A repeatable scatter in 0..1.
fn hash(n: u32) -> f32 {
    let n = n.wrapping_mul(0x9E37_79B9);
    ((n ^ (n >> 15)).wrapping_mul(0x85EB_CA6B) >> 8) as f32 / (1 << 24) as f32
}

/// The shower where teeth drag on the rail, and the light it throws. `at` is in the world.
fn grind(scene: &mut Scene, at: Vec3, t: f32, strength: f32) {
    // It bites in fits.
    let fit = (0.55 + 0.45 * (t * 2.3).sin() * (t * 3.7 + 1.0).sin()) * strength;
    for i in 0..46u32 {
        let span = 0.18 + 0.34 * hash(i);
        let turn = t / span + hash(i + 101);
        let (age, n) = (turn.fract() * span, i + 977 * turn.floor() as u32);
        if hash(n + 5) > fit + 0.25 {
            continue;
        }
        // Thrown up and inward over the deck.
        let v = Vec3::new(-0.6 - 2.6 * hash(n + 1), 0.4 + 3.2 * hash(n + 2), 4.0 * hash(n + 3) - 2.0);
        let fade = 1.0 - age / span;
        scene.particles.push(Particle {
            pos: at + v * age - Vec3::Y * 4.5 * age * age,
            size: 0.008,
            color: glam::Vec4::new(14.0, 6.5, 1.8, 1.0) * fade,
            vel: v - Vec3::Y * 9.0 * age,
            kind: 1.0,
        });
    }
    scene.particles.push(Particle {
        pos: at,
        size: 0.09 + 0.07 * hash((t * 30.0) as u32),
        color: glam::Vec4::new(9.0, 4.2, 1.2, 1.0) * fit,
        vel: Vec3::ZERO,
        kind: 2.0,
    });
    scene.lights.push(Light {
        pos: at + Vec3::new(-0.3, 0.3, 0.0),
        color: Vec3::new(1.0, 0.5, 0.16) * 14.0 * fit * (0.6 + 0.4 * hash((t * 24.0) as u32 + 7)),
        range: 6.0,
        radius: 0.1,
        spot: None,
        shadow: 0,
        fog: 0.6,
    });
}

pub fn draw(stage: &mut Stage, sim: &Sim, scene: &mut Scene) {
    if sim.level.id != "ch5" {
        return;
    }
    let (Some(c), Some(id)) = (sim.machine::<Captain>("captain"), stage.lib.id("machines/captain")) else { return };
    let lib = stage.lib.clone();
    let m = lib.model(id);
    let mut pose = Pose::rest(&m);
    let t = sim.s.tick as f32 / 60.0;
    let dead = sim.is("captain_dead");
    let eye = sim.lamp("eye");
    let warning = !dead && sim.is("bridge_reached") && c.clock >= WARN && c.clock < BLOW;

    if let Some(k) = m.node("lens") {
        pose.turn(k, Quat::from_rotation_z(if dead { 0.0 } else { t * if warning { 2.4 } else { 0.3 } }));
    }
    if let Some(k) = m.node("lens_core") {
        let s = if warning { 1.0 + 0.25 * ((c.clock - WARN) / (BLOW - WARN)) } else { 0.6 + 0.4 * eye };
        pose.local[k].2 = Vec3::splat(s);
    }
    let shut = 1.0 - sim.mech("shutters");
    for (name, sign) in [("shutter_u", 1.0), ("shutter_l", -1.0)] {
        if let Some(k) = m.node(name) {
            pose.local[k].1 = Quat::from_rotation_x(sign * shut * FRAC_PI_2);
        }
    }

    // Where the right clamp's teeth are on the rail, while they are.
    let mut grinding = None;
    pose.solve(&m);
    {
        let target = local(c.target) + Vec3::Y * 0.3;
        // The arm on the far side of the deck from its grip does the striking.
        let striker = if sim.is("s2_done") || target.x >= 0.0 { "l" } else { "r" };
        for side in ["l", "r"] {
            let x = if side == "l" { 1.0 } else { -1.0 };
            let breathe = Vec3::Y * (t * 0.7 + x).sin() * 0.15;
            let mut carry = Carry::rest(x);
            let (mut tip, mut dir, mut open);
            if side == "l" {
                (tip, dir, open) = (HANG + breathe, Vec3::new(-0.24, -0.84, 0.48), 0.42);
                // Across the lane, its jaw over the far rail.
                let k = ease(sim.mech("bar"));
                tip = tip.lerp(local(BAR + Vec3::new(1.75, 0.45, 0.0)), k);
                dir = dir.lerp(Vec3::new(-0.97, -0.12, 0.2), k);
                open += (0.2 - open) * k;
                carry = Carry { show: carry.show, ..carry.work(x, k) };
            } else {
                let worry = Vec3::Z * (t * 9.0).sin() * 0.035;
                (tip, dir, open) = (GRIND + worry, Vec3::new(0.0, -0.85, 0.53), 0.24);
                // It draws off over the side rather than close on somebody standing at that rail.
                let p = local(sim.s.player.pos);
                let off = 1.0 - ease((Vec3::new(p.x - GRIND.x, 0.0, p.z - GRIND.z).length() - 1.5) / 2.0);
                tip.x -= 2.0 * off;
                // The brake pinned, it takes hold further along.
                let k = ease(sim.mech("bite"));
                tip = tip.lerp(local(BITE), k);
                dir = dir.lerp(Vec3::new(0.0, -0.99, 0.1), k);
                open += (0.2 - open) * k;
                if off * (1.0 - k) < 0.3 {
                    grinding = Some((Vec3::new(GRIND.x, RAIL_Y, tip.z), 1.0));
                }
            }
            if side == "r" && sim.is("one_arm") && !dead {
                // Dead, it slumps where it was biting.
                let k = ease(sim.since("one_arm") / 2.0);
                tip = tip.lerp(GRIND + Vec3::Z * 0.1, k);
                dir = dir.lerp(Vec3::new(0.0, -0.92, 0.4), k);
                open += (0.3 - open) * k;
                // Its torn drive still spits where it lies.
                grinding = Some((Vec3::new(GRIND.x, RAIL_Y, GRIND.z + 0.1), 0.4));
            }
            if side == striker && c.slam >= 0.0 {
                let above = target + Vec3::Y * 4.5;
                let (lift, fall, back) = (
                    ease(c.slam / (WIND - 0.35)),
                    ease((c.slam - WIND + 0.22) / 0.22),
                    ease((c.slam - WIND - 0.7) / 0.8),
                );
                let struck = tip.lerp(above, lift).lerp(target, fall);
                dir = dir.lerp(Vec3::new(0.0, -0.95, 0.3), lift * (1.0 - back));
                open = (0.55 * (1.0 - fall) - 0.1 * fall) * (1.0 - back) + open * back;
                tip = struck.lerp(tip, back);
                carry = carry.work(x, lift * (1.0 - back));
                if side == "r" {
                    grinding = None;
                }
            }
            if dead {
                let k = ease(sim.since("captain_dead") / 3.0);
                let fallen = Vec3::new(5.8 * x, 0.6, 9.5);
                // An arm that died with its drive has long lain where it is.
                let already = side == "r" && sim.is("one_arm");
                if !already {
                    tip = tip.lerp(fallen, k);
                    dir = dir.lerp(Vec3::new(0.0, -0.9, 0.4), k);
                    open += (0.34 - open) * k;
                    carry = Carry { show: 1.0, ..carry.work(x, k) };
                } else {
                    (tip, dir, open) = (GRIND + Vec3::Z * 0.1, Vec3::new(0.0, -0.92, 0.4), 0.3);
                }
                if side == "r" {
                    grinding = None;
                }
            }
            arm(&m, &mut pose, side, tip, dir, open, carry);
        }
    }
    rams(&m, &mut pose);
    let base = at(AT, yaw(180.0));
    scene.draws.push(Draw {
        nodes: Some(Arc::new(pose.world)),
        key: key(4, "captain"),
        glow: eye,
        ..Draw::new(id, base)
    });

    // The gold crest over the bridge windows has its own lamp, as on any proud ship.
    let from = AT + Vec3::new(0.0, 8.0, -5.4);
    scene.lights.push(Light {
        pos: from,
        color: Vec3::new(1.0, 0.72, 0.4) * 60.0 * if dead { 0.3 } else { 1.0 },
        range: 7.0,
        radius: 0.1,
        spot: Some((Vec3::new(0.0, 1.5, 2.8).normalize(), 0.9, 0.74)),
        shadow: 0,
        fog: 0.2,
    });
    // Deck floods from below pick out the gold bands of both arms, and the planet's cold light their outer edges.
    let floods = [
        (Vec3::new(1.6, 0.9, 11.5), Vec3::new(3.9, 4.8, 6.4), Vec3::new(1.0, 0.66, 0.34) * 85.0),
        (Vec3::new(-1.4, 0.9, 11.5), Vec3::new(-3.6, 4.6, 6.4), Vec3::new(1.0, 0.66, 0.34) * 60.0),
        (Vec3::new(10.0, 6.0, 7.5), Vec3::new(3.8, 4.4, 6.6), Vec3::new(0.5, 0.72, 1.0) * 150.0),
    ];
    for (from, to, color) in floods {
        let (from, to) = (base.transform_point3(from), base.transform_point3(to));
        scene.lights.push(Light {
            pos: from,
            color: color * if dead { 0.4 } else { 1.0 },
            range: 13.0,
            radius: 0.12,
            spot: Some(((to - from).normalize(), 0.93, 0.8)),
            shadow: 0,
            fog: 0.1,
        });
    }
    if let Some((at, strength)) = grinding {
        grind(scene, Vec3::new(AT.x - at.x, at.y, AT.z - at.z), t, strength);
    }

    let lens = AT + Vec3::new(0.0, 5.4, -1.2);
    if eye > 0.02 {
        let flare = if warning { 2.6 + 1.2 * (t * 14.0).sin() } else { 1.0 };
        scene.lights.push(Light {
            pos: lens,
            color: Vec3::new(1.0, 0.13, 0.04) * 90.0 * eye * flare * (0.35 + 0.65 * sim.mech("captain_run").max(0.3)),
            range: 26.0,
            radius: 0.4,
            spot: Some((Vec3::new(0.0, -0.28, -1.0).normalize(), 0.93, 0.76)),
            shadow: 2,
            fog: 1.3,
        });
    }
    // Where the clamp will fall is lit before it does.
    if !dead && c.slam >= 0.0 && c.slam < WIND {
        let over = c.target + Vec3::Y * 4.0;
        scene.lights.push(Light {
            pos: over,
            color: Vec3::new(1.0, 0.1, 0.03) * 70.0 * (0.6 + 0.4 * (c.slam * 16.0).sin()),
            range: 7.0,
            radius: 0.1,
            spot: Some((Vec3::NEG_Y, (SLAM_RADIUS / 4.0).atan().cos(), (SLAM_RADIUS * 1.3 / 4.0).atan().cos())),
            shadow: 0,
            fog: 2.0,
        });
    }
    // The blast is seen as what it carries past.
    if !dead && sim.is("bridge_reached") && c.clock >= BLOW {
        for _ in 0..24 {
            let s = stage.spread();
            let pos = scene.camera.eye + Vec3::new(s.x * 4.0, s.y * 1.6, s.z * 8.0 + 2.0);
            scene.particles.push(Particle {
                pos,
                size: 0.008,
                color: glam::Vec4::new(0.8, 0.85, 1.0, 0.5),
                vel: Vec3::NEG_Z * 22.0,
                kind: 1.0,
            });
        }
    }
}
