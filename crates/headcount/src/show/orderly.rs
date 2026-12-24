//! The Orderly on its pipe: a gait that follows the distance crawled, ears that turn to what it heard, and the drop.

use crate::stage::{Stage, at, key};
use glam::{Quat, Vec3};
use hc_asset::Pose;
use hc_render::{Draw, Light, Scene};
use hc_sim::Sim;
use hc_sim::machines::orderly::Mode;

pub fn draw(stage: &mut Stage, sim: &Sim, scene: &mut Scene) {
    for name in sim.s.machines.keys() {
        if let Some(id) = name.strip_prefix("orderly:") {
            one(stage, sim, scene, id);
        }
    }
}

fn one(stage: &mut Stage, sim: &Sim, scene: &mut Scene, id: &str) {
    let Some((place, dir, o)) = sim.orderly(id) else { return };
    let ease = |x: f32| {
        let x = x.clamp(0.0, 1.0);
        x * x * (3.0 - 2.0 * x)
    };
    let t = o.t as f32 / 60.0;
    let drop = match o.mode {
        Mode::Strike => ease(t / 0.45),
        Mode::Hold => 1.0,
        Mode::Recover => 1.0 - ease(t / 1.2),
        _ => 0.0,
    };
    let time = stage.time;
    let twitch = if o.mode == Mode::Jammed { (time * 23.0).sin() * 0.06 } else { 0.0 };
    let asleep = o.mode == Mode::Asleep;
    let breath = 0.5 + 0.5 * (time * 1.3).sin();
    let base = at(place - Vec3::Y * drop * 0.55, Quat::from_rotation_y(dir.x.atan2(dir.z) + twitch));
    // It is blind and says where it is: a small lamp under the shell.
    let alarm = matches!(o.mode, Mode::Turn | Mode::Strike | Mode::Hold);
    scene.lights.push(Light {
        pos: base.transform_point3(Vec3::new(0.0, -0.7, 0.55)),
        color: if alarm {
            Vec3::new(1.0, 0.2, 0.06) * 6.0
        } else if asleep {
            Vec3::new(1.0, 0.55, 0.2) * (0.3 + 0.9 * breath)
        } else {
            Vec3::new(1.0, 0.7, 0.35) * 2.0
        },
        range: 4.0,
        radius: 0.03,
        spot: None,
        shadow: 0,
        fog: 1.0,
    });
    let Some(mid) = stage.lib.id("machines/orderly") else { return };
    let lib = stage.lib.clone();
    let m = lib.model(mid);
    let mut pose = Pose::rest(&m);
    let moving = o.v.abs() > 0.05;
    let phase = o.s / 0.45 * std::f32::consts::TAU;
    for (leg, off) in [("leg_fl", 0.0), ("leg_fr", 0.5), ("leg_bl", 0.5), ("leg_br", 0.0)] {
        let p = phase + off * std::f32::consts::TAU;
        let (swing, lift) = if moving { (p.sin() * 0.3, p.cos().max(0.0) * 0.45) } else { (0.0, 0.0) };
        // Asleep it has its legs drawn up.
        let slack = if asleep { 0.3 } else { drop * 0.5 };
        for (k, angle) in [(0, swing - slack), (1, lift + slack), (2, -swing * 0.5)] {
            if let Some(n) = m.node(&format!("{leg}{k}")) {
                pose.turn(n, Quat::from_rotation_x(angle + twitch * (k as f32 + 1.0)));
            }
        }
    }
    let to = base.inverse().transform_point3(o.heard);
    let toward = match o.mode {
        Mode::Asleep => 0.0,
        Mode::Round | Mode::Home => (time * 0.8).sin() * 0.7,
        _ => to.x.atan2(to.z).clamp(-2.0, 2.0),
    };
    for (ear, k) in [("ear_l", 1.0f32), ("ear_r", -1.0)] {
        if let Some(n) = m.node(ear) {
            let still = if o.mode == Mode::Listen { (time * 1.7 * k).sin() * 0.35 } else { 0.0 };
            // Folded back along the shell while it sleeps.
            let folded = if asleep { k * (1.4 + 0.08 * breath) } else { 0.0 };
            pose.turn(n, Quat::from_rotation_y(toward + still + folded));
        }
    }
    if let Some(n) = m.node("reel") {
        pose.turn(n, Quat::from_rotation_x(drop * 14.0));
    }
    pose.solve(&m);
    scene.draws.push(Draw { nodes: Some(std::sync::Arc::new(pose.world)), key: key(4, id), ..Draw::new(mid, base) });
}
