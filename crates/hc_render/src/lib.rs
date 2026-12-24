//! Forward renderer for one particular ship: shadowed lamps, baked bounce, wet floors, haze.

mod gpu;
mod library;
mod lights;
mod pipelines;
mod renderer;
mod scene;
mod targets;
mod ui;

pub use gpu::Gpu;
pub use library::{Library, ModelId};
pub use renderer::{Renderer, STAGE_NAMES, Stats};
pub use scene::*;
pub use ui::{Align, FontId, Fonts, Rgba, Ui, WorldUi};
