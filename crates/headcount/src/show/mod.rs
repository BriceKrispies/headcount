//! How the people and the machines of the later chapters are posed and lit from their simulated state.

use crate::stage::Stage;
use hc_render::Scene;
use hc_sim::Sim;

mod captain;
mod garden;
mod matron;
mod muster;
mod orderly;
mod people;
mod portrait;
mod usher;

pub use people::draw as people;
pub use portrait::Portrait;

pub fn draw(stage: &mut Stage, sim: &Sim, scene: &mut Scene) {
    garden::draw(stage, sim, scene);
    usher::draw(stage, sim, scene);
    orderly::draw(stage, sim, scene);
    matron::draw(stage, sim, scene);
    captain::draw(stage, sim, scene);
    muster::draw(stage, sim, scene);
}
