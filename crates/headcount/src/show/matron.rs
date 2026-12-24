//! The Matron on her ring. Her rest pose is the reference picture: the grapple over the first cradle, the syringe
//! drawn back, the screen in her hand. Everything else is a departure from it.

use crate::stage::{Stage, at, key};
use glam::{Quat, Vec3};
use hc_asset::Pose;
use hc_render::{Draw, Light, Scene};
use hc_sim::Sim;
use hc_sim::machines::matron::Matron;

pub fn draw(stage: &mut Stage, sim: &Sim, scene: &mut Scene) {
    let (Some(g), Some(mark)) =
        (sim.machine::<Matron>("matron").or_else(|| waiting(sim)), sim.level.marks.get("matron"))
    else {
        return;
    };
    let base = at(Vec3::new(mark[0], mark[1], mark[2]), Quat::IDENTITY);
    let inv = base.inverse();
    let (down, slack) = (sim.mech("arm_a"), sim.mech("slack"));
    let (wind, fall) = (sim.mech("needle_wind"), sim.mech("needle_down"));
    let time = stage.time;
    let alive = 1.0 - slack;
    let plate = sim.cradle_plate(if g.serves == 1 { "cradle_b" } else { "cradle_a" }).unwrap_or_default();

    let head = Vec3::new(mark[0] - 0.6, mark[1] - 3.6, mark[2] + 1.2);
    let dish = if wind > 0.05 || fall > 0.05 { Vec3::new(1.0, 0.22, 0.1) } else { Vec3::new(1.0, 0.82, 0.6) };
    scene.lights.push(Light {
        pos: head,
        color: dish * 45.0 * (0.12 + 0.88 * alive),
        range: 11.0,
        radius: 0.25,
        spot: Some(((plate - head).normalize_or(Vec3::NEG_Y), 0.82, 0.6)),
        shadow: 1,
        fog: 1.2,
    });

    let Some(mid) = stage.lib.id("machines/matron") else { return };
    let lib = stage.lib.clone();
    let m = lib.model(mid);
    let mut pose = Pose::rest(&m);
    let turn = |pose: &mut Pose, name: &str, axis: Vec3, angle: f32| {
        if let Some(n) = m.node(name) {
            pose.turn(n, Quat::from_axis_angle(axis.normalize(), angle));
        }
    };
    let breathe = (time * 0.7).sin() * 0.025 * alive;
    turn(&mut pose, "ring", Vec3::Y, g.ring + breathe * 0.4);
    let eye = inv.transform_point3(sim.s.player.eye());
    turn(&mut pose, "neck1", Vec3::Y, (eye.x + 0.7).atan2(eye.z).clamp(-0.6, 0.6) * alive);
    turn(&mut pose, "neck0", Vec3::X, breathe + slack * 0.45);
    turn(&mut pose, "face", Vec3::Z, (time * 0.33).sin() * 0.07 * alive + slack * 0.3);
    let cradle_axis = Vec3::new(-0.7399, 0.0, 0.6727);
    let syringe_axis = Vec3::new(-0.9138, 0.0, -0.4061);
    turn(&mut pose, "b1", cradle_axis, (1.0 - down) * 0.87 + breathe - slack * 0.1);
    turn(&mut pose, "latch", Vec3::new(0.0188, 0.0, -0.9998), (1.0 - down) * 0.7);
    turn(&mut pose, "a1", syringe_axis, wind * 0.32 + breathe * 2.0 - slack * 0.22);
    pose.solve(&m);

    let place = |pose: &Pose, n: usize| pose.world[n].w_axis.truncate();
    if fall > 0.01
        && let (Some(up), Some(fore), Some(tip)) = (m.node("a1"), m.node("a2"), m.node("socket_needle"))
    {
        let target = place(&pose, tip).lerp(inv.transform_point3(plate + Vec3::Y * 0.1), fall);
        let pole = place(&pose, fore) + Vec3::Y * 2.0;
        pose.reach(&m, up, fore, tip, target, pole);
    }
    if let Some(n) = m.node("plunger") {
        pose.shift(n, Vec3::new(0.6394, -0.7208, 0.2674) * 0.22 * fall);
    }

    // The screen arm goes where the screen goes.
    if let Some(p) = sim.level.prop("screen") {
        let grip = Vec3::new(0.12, 2.41, 0.0);
        let rest = at(p.at, crate::stage::yaw(p.yaw)).transform_point3(grip);
        let by = sim.prop_matrix(p).transform_point3(grip) - rest;
        if by.length() > 0.01
            && let (Some(up), Some(fore), Some(hand)) = (m.node("c1"), m.node("c2"), m.node("c4"))
        {
            let target = place(&pose, hand) + by;
            let pole = place(&pose, fore) + Vec3::Y * 2.0;
            pose.reach(&m, up, fore, hand, target, pole);
        }
    }
    pose.solve(&m);
    // One warm lamp keeps her face readable whatever colour the room has gone.
    if let Some(n) = m.node("face") {
        let face = base.transform_point3(place(&pose, n));
        let from = face + Vec3::new(-2.4, 1.9, 3.6);
        scene.lights.push(Light {
            pos: from,
            color: Vec3::new(1.0, 0.8, 0.56) * 46.0 * (0.15 + 0.85 * alive),
            range: 8.0,
            radius: 0.15,
            spot: Some(((face - from).normalize(), 0.985, 0.95)),
            shadow: 1,
            fog: 0.3,
        });
    }
    scene.draws.push(Draw {
        nodes: Some(std::sync::Arc::new(pose.world)),
        key: key(4, "matron"),
        glow: 0.1 + 0.9 * alive,
        ..Draw::new(mid, base)
    });
}

/// Before the fight she hangs there already, not yet counting.
fn waiting(sim: &Sim) -> Option<Matron> {
    (sim.level.id == "ch3").then(Matron::default)
}
