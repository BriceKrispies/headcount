use crate::kit::{Kind, Weapon};
use serde::{Deserialize, Serialize};

/// One tick of what the player asks for. Buttons are held states; the simulation finds the presses.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Input {
    /// Right and forward, each -1..1.
    pub walk: [f32; 2],
    /// Turn to the left and up, in radians, this tick.
    pub turn: [f32; 2],
    pub sprint: bool,
    pub crouch: bool,
    /// -1 left, 1 right.
    pub lean: f32,
    pub fire: bool,
    pub aim: bool,
    pub tool: bool,
    pub use_key: bool,
    pub reload: bool,
    pub inspect: bool,
    /// Ask for a hint.
    pub hint: bool,
    pub weapon: Option<u8>,
    /// Toggles the field kit.
    pub kit: bool,
    pub ops: Vec<KitOp>,
}

/// Things done inside the open field kit.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum KitOp {
    Shift {
        id: u32,
        x: u8,
        y: u8,
        turned: bool,
    },
    Rotate {
        id: u32,
    },
    Use {
        id: u32,
    },
    Equip {
        weapon: Weapon,
    },
    Fit {
        part: Kind,
    },
    Strip {
        weapon: Weapon,
        socket: u8,
    },
    Unload {
        weapon: Weapon,
    },
    Drop {
        id: u32,
    },
    Pack,
    /// Take something out of the overflow sleeve if there is room.
    FromSleeve {
        index: u8,
    },
}
