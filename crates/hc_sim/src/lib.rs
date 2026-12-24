//! The whole game as a fixed-step function of the player's input. Knows nothing of windows, files' whereabouts or time.

pub mod actors;
pub mod chapters;
pub mod input;
pub mod kit;
pub mod level;
pub mod machines;
pub mod nav;
pub mod physics;
pub mod player;
pub mod porter;
pub mod script;
pub mod sim;
pub mod state;
pub mod talk;
pub mod tools;

pub use input::{Input, KitOp};
pub use kit::{Kind, Kit, Weapon};
pub use level::Level;
pub use player::Focus;
pub use sim::{Content, Event, Sim};
pub use state::State;

pub const DT: f32 = 1.0 / 60.0;
