//! What the hall needs that no model moves by itself: the drums' arms, the paper lantern, the galley's trolley, the
//! blankets on the wards.

use crate::stage::{Stage, at, key, yaw};
use glam::{Vec3, Vec4};
use hc_asset::Pose;
use hc_render::{Draw, Light, Particle, Scene};
use hc_sim::Sim;

/// The size of the Sato girl's lantern against those that stand about.
const LANTERN: f32 = 0.8;

pub fn draw(stage: &mut Stage, sim: &Sim, scene: &mut Scene) {
    if sim.level.id != "ch4" {
        return;
    }
    // Where each drum's three settings point: degrees from +Z toward +X.
    let ways = [("drum1", [90.0f32, 0.0, -90.0]), ("drum2", [90.0, 0.0, 180.0]), ("drum3", [90.0, 0.0, 180.0])];
    if let Some(id) = stage.lib.id("furniture/wayfinding_drum") {
        let lib = stage.lib.clone();
        let m = lib.model(id);
        for (mech, to) in ways {
            let mast = format!("{mech}_mast");
            let Some((i, p)) = sim.level.props.iter().enumerate().find(|(_, p)| p.id == mast) else { continue };
            let k = (sim.mech(mech) * 2.0).clamp(0.0, 2.0);
            let j = (k as usize).min(1);
            let mut pose = Pose::rest(&m);
            if let Some(n) = m.node("head") {
                pose.turn(n, yaw(to[j] + (to[j + 1] - to[j]) * (k - j as f32)));
            }
            pose.solve(&m);
            if let Some(d) = scene.draws.iter_mut().find(|d| d.key == key(1, &format!("{}{i}", p.id))) {
                d.nodes = Some(std::sync::Arc::new(pose.world));
            }
        }
    }
    if let Some(a) = sim.s.actors.get("c4_sato_girl").filter(|a| a.shown) {
        // Her paper lantern stands beside her while she waits and hangs from her hand while she walks.
        // On the seat beside her while she sits.
        let beside = if a.clip == "sit" { Vec3::new(0.5, 0.47, 0.0) } else { Vec3::new(0.34, 0.0, 0.24) };
        let floor = a.pos + yaw(a.yaw) * beside;
        let mut foot = floor;
        let lib = stage.lib.clone();
        if let (Some(d), Some(hand)) = (
            scene.draws.iter().find(|d| d.key == key(3, "c4_sato_girl")),
            lib.id(&a.model).and_then(|m| lib.model(m).node("hand_l")),
        ) {
            let fist = d.nodes.as_ref().map(|n| (d.transform * n[hand]).transform_point3(Vec3::ZERO));
            let k = (a.mix / 0.3).clamp(0.0, 1.0);
            let up = if a.clip == "walk" { k } else { 1.0 - k };
            if let Some(f) = fist.filter(|_| a.clip == "walk" || a.was == "walk") {
                foot = floor.lerp(f - Vec3::Y * (0.08 + 0.332 * LANTERN), up);
            }
        }
        if let Some(id) = lib.id("furniture/paper_lantern") {
            let m = at(foot, yaw(a.yaw)) * glam::Mat4::from_scale(Vec3::splat(LANTERN));
            scene.draws.push(Draw { key: key(7, "c4_lantern"), glow: 0.35, ..Draw::new(id, m) });
        }
        let p = foot + Vec3::Y * 0.17 * LANTERN;
        scene.lights.push(Light {
            pos: p,
            color: Vec3::new(1.0, 0.55, 0.22) * 2.4,
            range: 5.0,
            radius: 0.09,
            spot: None,
            shadow: 0,
            fog: 1.0,
        });
        scene.particles.push(Particle {
            pos: p,
            size: 0.1,
            color: Vec4::new(1.6, 0.8, 0.28, 1.0),
            vel: Vec3::ZERO,
            kind: 2.0,
        });
    }
    if let (Some(a), Some(id)) = (sim.s.actors.get("c4_cook_1").filter(|a| a.shown), stage.lib.id("props/trolley")) {
        let turn = yaw(a.yaw);
        let mut here = a.pos + turn * Vec3::Z * 0.75;
        let mut facing = turn;
        let parked = |mark: &str| sim.level.marks.get(mark).map(|m| (Vec3::new(m[0], m[1], m[2]), yaw(m[3])));
        if sim.is("c4_gathered") {
            (here, facing) = parked("trolley_muster").unwrap_or((here, facing));
        } else if let (Some((bay, way)), Some(seat)) = (parked("trolley_bay"), sim.level.marks.get("seat_c0")) {
            // It comes out from beside the bench as he gets up.
            let k = if sim.is("c4_up_c") { ((a.pos.x - seat[0]) / 0.8).clamp(0.0, 1.0) } else { 0.0 };
            (here, facing) = (bay.lerp(here, k), way.slerp(facing, k));
        }
        let m = at(here, facing * yaw(90.0)) * glam::Mat4::from_scale(Vec3::splat(0.6));
        scene.draws.push(Draw { key: key(7, "c4_bread"), ..Draw::new(id, m) });
    }
    blankets(stage, sim, scene);
}

/// Each of the seven wears the blanket cut for their body and for what they are doing, hung on the chest joint.
fn blankets(stage: &Stage, sim: &Sim, scene: &mut Scene) {
    let wards = ["c4_sato", "c4_choir", "c4_cook"];
    let lib = stage.lib.clone();
    for (name, a) in sim.s.actors.iter().filter(|(n, a)| a.shown && wards.iter().any(|w| n.starts_with(w))) {
        let Some(letter) = a.model.rsplit('_').next() else { continue };
        // Not yet the new clip while the body is still mostly in the old one.
        let clip = if a.mix < 0.2 && !a.was.is_empty() { &a.was } else { &a.clip };
        let cut = match clip.as_str() {
            "sit" => "_sit",
            "walk" | "look_back" | "idle" => "_walk",
            _ => "",
        };
        let (Some(body), Some(blanket)) = (lib.id(&a.model), lib.id(&format!("furniture/blanket_{letter}{cut}")))
        else {
            continue;
        };
        let worn = scene.draws.iter().find(|d| d.key == key(3, name)).and_then(|d| {
            let chest = lib.model(body).node("chest")?;
            d.nodes.as_ref().map(|n| d.transform * n[chest])
        });
        if let Some(m) = worn {
            scene.draws.push(Draw { key: key(7, &format!("blanket_{name}")), ..Draw::new(blanket, m) });
        }
    }
}
