//! The winter garden's sun: a lamp that rides round the dial and throws the rocket's shadow on the hour.

use crate::stage::{Stage, key};
use glam::Vec3;
use hc_render::{Light, Scene};
use hc_sim::Sim;

pub fn draw(_stage: &mut Stage, sim: &Sim, scene: &mut Scene) {
    if sim.level.id != "ch2" {
        return;
    }
    let Some((i, p)) = sim.level.props.iter().enumerate().find(|(_, p)| p.id == "sun_lamp") else { return };
    let out = sim.is("ch2_sun_out");
    if out && let Some(d) = scene.draws.iter_mut().find(|d| d.key == key(1, &format!("{}{i}", p.id))) {
        d.glow = 0.0;
    }
    if out {
        return;
    }
    let far = sim.mech("garden_sun");
    let a = 30f32.to_radians();
    let from = sim.prop_matrix(p).transform_point3(Vec3::new(2.6 * a.sin(), 3.33, 2.6 * a.cos()));
    let dial = p.at + Vec3::Y * 0.8;
    let way = (dial - from).normalize();
    scene.lights.push(Light {
        pos: from + way * 0.16,
        // It reddens as it goes over.
        color: Vec3::new(1.0, 0.72, 0.42).lerp(Vec3::new(1.0, 0.42, 0.16), far) * 120.0,
        range: 8.0,
        radius: 0.03,
        spot: Some((way, 0.93, 0.86)),
        shadow: 2,
        fog: 0.5,
    });
}
