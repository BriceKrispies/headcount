//! The machines of chapters two to five. Each keeps its state in `State::machines` under its own name.

use crate::sim::Sim;
use serde::{Serialize, de::DeserializeOwned};

pub mod captain;
pub mod matron;
pub mod orderly;
pub mod usher;

impl Sim {
    /// The saved state of a machine, or `None` when it is not about.
    pub fn machine<T: DeserializeOwned>(&self, name: &str) -> Option<T> {
        self.s.machines.get(name).and_then(|v| serde_json::from_value(v.clone()).ok())
    }
    pub fn set_machine<T: Serialize>(&mut self, name: &str, m: &T) {
        if let Ok(v) = serde_json::to_value(m) {
            self.s.machines.insert(name.to_string(), v);
        }
    }
}
