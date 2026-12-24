use crate::stage::{Stage, at, key, yaw};
use glam::{Mat4, Quat, Vec3};
use hc_asset::Pose;
use hc_render::{Draw, Light, Particle, Scene};
use hc_sim::Sim;
use hc_sim::machines::usher::Mode;
use std::sync::Arc;

const WHEEL: f32 = 0.44;

pub fn draw(stage: &mut Stage, sim: &Sim, scene: &mut Scene) {
    for name in sim.s.machines.keys() {
        let Some(id) = name.strip_prefix("usher:") else { continue };
        carried_lamp(sim, id, scene);
        let (Some(u), Some(model)) = (sim.usher(id), stage.lib.id("machines/usher")) else { continue };
        let lib = stage.lib.clone();
        let m = lib.model(model);
        let base = at(u.pos, yaw(u.yaw));
        let mut pose = Pose::rest(&m);
        let t = stage.time;
        let down = u.mode == Mode::Down;
        let slack = if down { (u.t as f32 / 90.0).min(1.0) } else { 0.0 };
        let jammed = u.mode == Mode::Jammed;
        // A held wheel is still being driven.
        let strain = if jammed { (t * 31.0).sin() * 0.025 } else { 0.0 };
        for (node, q) in [
            (
                "torso",
                Quat::from_rotation_z(strain + (t * 1.1).sin() * 0.008 * (1.0 - slack))
                    * Quat::from_rotation_x(u.speed * 0.04 + slack * 0.16),
            ),
            ("wheel", Quat::from_rotation_x(u.roll / WHEEL + strain * 3.0)),
            ("caster_l", Quat::from_rotation_y((t * 3.0).sin() * 0.12 * u.speed)),
            ("caster_r", Quat::from_rotation_y((t * 2.6).cos() * 0.12 * u.speed)),
            ("hood", Quat::from_rotation_y((u.hood - u.yaw).to_radians() + strain)),
            ("lens", Quat::from_rotation_x(u.pitch)),
        ] {
            if let Some(k) = m.node(node) {
                pose.turn(k, q);
            }
        }
        // Once cut, the cable lies where it fell.
        if let Some(k) = m.node("tether")
            && sim.is(&format!("{id}_down"))
        {
            pose.shift(k, Vec3::new(0.0, -0.55, -0.18));
            pose.turn(k, Quat::from_rotation_x(1.2));
        }
        pose.solve(&m);
        let wind = match u.mode {
            Mode::Windup => (u.t as f32 / 20.0).min(1.0),
            Mode::Grab => 1.0,
            _ => 0.0,
        };
        let offering = match u.mode {
            Mode::Follow if !u.person => 0.6,
            Mode::Follow => 0.35,
            _ => 0.0,
        };
        for (side, k) in [("l", 1.0f32), ("r", -1.0)] {
            let n = |i: usize| m.node(&format!("arm_{side}{i}"));
            let (Some(up), Some(fore), Some(wrist)) = (n(0), n(1), n(2)) else { continue };
            let rest = pose.world[wrist].w_axis.truncate();
            let open = Vec3::new(k * 0.62, 1.45, 0.42);
            let shut = Vec3::new(k * 0.16, 1.25, 0.66);
            let target = if u.mode == Mode::Grab {
                open.lerp(shut, (u.t as f32 / 8.0).min(1.0))
            } else if wind > 0.0 {
                rest.lerp(open, wind)
            } else {
                rest.lerp(Vec3::new(k * 0.28, 1.16, 0.55), offering)
            };
            if wind > 0.0 || offering > 0.0 {
                pose.reach(&m, up, fore, wrist, target, Vec3::new(k * 1.6, 0.8, -0.6));
            }
        }
        let lens = m.node("socket_beam").map_or(base.transform_point3(Vec3::new(0.0, 1.72, 0.3)), |k| {
            base.transform_point3(pose.world[k].w_axis.truncate())
        });
        let glow = 1.0 - slack;
        if glow > 0.02 {
            let color = match u.mode {
                Mode::Windup | Mode::Grab => Vec3::new(1.0, 0.14, 0.05),
                Mode::Notice | Mode::Follow if u.person => Vec3::new(1.0, 0.3, 0.08),
                _ => Vec3::new(1.0, 0.78, 0.45),
            };
            let flash = if u.mode == Mode::Windup && (u.t / 9) % 2 == 0 { 2.2 } else { 1.0 };
            let ahead = Quat::from_rotation_y(u.hood.to_radians()) * Quat::from_rotation_x(u.pitch) * Vec3::Z;
            scene.lights.push(Light {
                pos: lens + ahead * 0.06,
                color: color * 34.0 * glow * flash,
                range: 11.0,
                radius: 0.04,
                spot: Some((ahead, 0.97, 0.9)),
                shadow: 3,
                fog: 2.4,
            });
            scene.particles.push(Particle {
                pos: lens + ahead * 0.02,
                size: 0.035,
                color: (color * 7.0 * glow * flash).extend(1.0),
                vel: Vec3::ZERO,
                kind: 2.0,
            });
        }
        scene.draws.push(Draw { nodes: Some(Arc::new(pose.world)), key: key(7, name), glow, ..Draw::new(model, base) });
    }
}

/// The lamp a level has sent out on something that moves.
fn carried_lamp(sim: &Sim, id: &str, scene: &mut Scene) {
    let Some(p) = sim.level.prop(&format!("{id}_lamp")) else { return };
    let base: Mat4 = sim.prop_matrix(p);
    let pos = base.transform_point3(Vec3::Y * 1.1);
    let on = sim.mech(&format!("{id}_lamp_on")) > 0.5;
    // Thrown from across a room: a narrow spot from `<id>_beam` onto the floor under the lamp's place.
    if let Some(from) = sim.level.prop(&format!("{id}_beam")) {
        let d = base.w_axis.truncate() - from.at;
        let far = d.length().max(0.1);
        if on {
            scene.lights.push(Light {
                pos: from.at,
                color: Vec3::new(1.0, 0.86, 0.6) * 1.8 * far * far,
                range: far * 1.8,
                radius: 0.04,
                spot: Some((d / far, (0.7 / far).atan().cos(), (1.25 / far).atan().cos())),
                shadow: 2,
                fog: 1.6,
            });
        }
        return;
    }
    let k = if on { 1.0 } else { 0.03 };
    scene.lights.push(Light {
        pos,
        color: Vec3::new(1.0, 0.72, 0.36) * 45.0 * k,
        range: 12.0,
        radius: 0.08,
        spot: None,
        shadow: if on { 2 } else { 0 },
        fog: 1.6,
    });
    scene.particles.push(Particle {
        pos,
        size: 0.07,
        color: (Vec3::new(9.0, 6.0, 2.8) * k).extend(1.0),
        vel: Vec3::ZERO,
        kind: 2.0,
    });
}
