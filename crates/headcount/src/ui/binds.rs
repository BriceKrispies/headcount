//! What each key does, and the keys held right now.

use super::settings::Settings;
use hc_sim::Input;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashSet};
use winit::event::MouseButton;
use winit::keyboard::KeyCode;

/// In a browser Ctrl and W together would close the page.
const CROUCH: KeyCode = if cfg!(target_arch = "wasm32") { KeyCode::KeyX } else { KeyCode::ControlLeft };

macro_rules! acts {
    ($($v:ident, $id:literal, $label:literal, $key:expr;)*) => {
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
        pub enum Act { $($v),* }
        impl Act {
            pub const ALL: &[Act] = &[$(Act::$v),*];
            fn id(self) -> &'static str { match self { $(Act::$v => $id),* } }
            pub fn label(self) -> &'static str { match self { $(Act::$v => $label),* } }
            fn default_key(self) -> Key { match self { $(Act::$v => $key),* } }
        }
    };
}

const fn code(c: KeyCode) -> Key {
    Key::Code(c)
}

acts! {
    Forward, "forward", "Walk forward", code(KeyCode::KeyW);
    Back, "back", "Walk back", code(KeyCode::KeyS);
    Left, "left", "Step left", code(KeyCode::KeyA);
    Right, "right", "Step right", code(KeyCode::KeyD);
    Sprint, "sprint", "Sprint", code(KeyCode::ShiftLeft);
    Crouch, "crouch", "Crouch", code(CROUCH);
    LeanLeft, "lean_left", "Lean left", code(KeyCode::KeyZ);
    LeanRight, "lean_right", "Lean right", code(KeyCode::KeyC);
    Use, "use", "Interact", code(KeyCode::KeyE);
    Fire, "fire", "Fire", Key::Mouse(MouseButton::Left);
    Aim, "aim", "Aim", Key::Mouse(MouseButton::Right);
    Tool, "tool", "Tool action", code(KeyCode::KeyF);
    Reload, "reload", "Reload", code(KeyCode::KeyR);
    Inspect, "inspect", "Inspect", code(KeyCode::KeyV);
    Weapon1, "weapon1", "Bolt driver", code(KeyCode::Digit1);
    Weapon2, "weapon2", "Flare pistol", code(KeyCode::Digit2);
    Weapon3, "weapon3", "Arc cutter", code(KeyCode::Digit3);
    Kit, "kit", "Field kit", code(KeyCode::Tab);
    Plan, "plan", "Deck plan", code(KeyCode::KeyM);
    Hint, "hint", "Ask for a hint", code(KeyCode::KeyH);
    Pause, "pause", "Pause", code(KeyCode::Escape);
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Key {
    Code(KeyCode),
    Mouse(MouseButton),
}

macro_rules! names {
    ($($c:ident $n:literal),* $(,)?) => {
        const NAMES: &[(KeyCode, &str)] = &[$((KeyCode::$c, $n)),*];
    };
}

names! {
    KeyA "A", KeyB "B", KeyC "C", KeyD "D", KeyE "E", KeyF "F", KeyG "G", KeyH "H", KeyI "I", KeyJ "J", KeyK "K",
    KeyL "L", KeyM "M", KeyN "N", KeyO "O", KeyP "P", KeyQ "Q", KeyR "R", KeyS "S", KeyT "T", KeyU "U", KeyV "V",
    KeyW "W", KeyX "X", KeyY "Y", KeyZ "Z", Digit0 "0", Digit1 "1", Digit2 "2", Digit3 "3", Digit4 "4", Digit5 "5",
    Digit6 "6", Digit7 "7", Digit8 "8", Digit9 "9", ShiftLeft "L SHIFT", ShiftRight "R SHIFT", ControlLeft "L CTRL",
    ControlRight "R CTRL", AltLeft "L ALT", AltRight "R ALT", Space "SPACE", Tab "TAB", Escape "ESC", Enter "ENTER",
    Backspace "BACKSPACE", CapsLock "CAPS", ArrowUp "UP", ArrowDown "DOWN", ArrowLeft "LEFT", ArrowRight "RIGHT",
    Insert "INSERT", Delete "DELETE", Home "HOME", End "END", PageUp "PAGE UP", PageDown "PAGE DOWN", Minus "-",
    Equal "=", BracketLeft "[", BracketRight "]", Backslash "\\", Semicolon ";", Quote "'", Comma ",", Period ".",
    Slash "/", Backquote "`", F1 "F1", F2 "F2", F3 "F3", F4 "F4", F5 "F5", F6 "F6", F7 "F7", F8 "F8", F9 "F9",
    F10 "F10", F11 "F11", F12 "F12", Numpad0 "NUM 0", Numpad1 "NUM 1", Numpad2 "NUM 2", Numpad3 "NUM 3",
    Numpad4 "NUM 4", Numpad5 "NUM 5", Numpad6 "NUM 6", Numpad7 "NUM 7", Numpad8 "NUM 8", Numpad9 "NUM 9",
    NumpadEnter "NUM ENTER", NumpadAdd "NUM +", NumpadSubtract "NUM -",
}

const BUTTONS: &[(MouseButton, &str)] = &[
    (MouseButton::Left, "LMB"),
    (MouseButton::Right, "RMB"),
    (MouseButton::Middle, "MMB"),
    (MouseButton::Back, "MOUSE 4"),
    (MouseButton::Forward, "MOUSE 5"),
];

impl Key {
    /// The words shown in prompts, also the form kept on disk.
    pub fn name(self) -> &'static str {
        let found = match self {
            Key::Code(c) => NAMES.iter().find(|n| n.0 == c).map(|n| n.1),
            Key::Mouse(b) => BUTTONS.iter().find(|n| n.0 == b).map(|n| n.1),
        };
        found.unwrap_or("?")
    }
    pub fn named(s: &str) -> Option<Key> {
        let code = NAMES.iter().find(|n| n.1 == s).map(|n| Key::Code(n.0));
        code.or_else(|| BUTTONS.iter().find(|n| n.1 == s).map(|n| Key::Mouse(n.0)))
    }
    /// Only keys with a name can be bound.
    pub fn bindable(self) -> bool {
        self.name() != "?"
    }
}

/// One key for every action, and never one key for two.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(from = "BTreeMap<String, String>", into = "BTreeMap<String, String>")]
pub struct Binds {
    keys: Vec<Key>,
}

impl Default for Binds {
    fn default() -> Self {
        Binds { keys: Act::ALL.iter().map(|a| a.default_key()).collect() }
    }
}

impl From<BTreeMap<String, String>> for Binds {
    fn from(m: BTreeMap<String, String>) -> Binds {
        let mut b = Binds::default();
        for a in Act::ALL {
            if let Some(k) = m.get(a.id()).and_then(|n| Key::named(n)) {
                b.rebind(*a, k);
            }
        }
        b
    }
}

impl From<Binds> for BTreeMap<String, String> {
    fn from(b: Binds) -> Self {
        Act::ALL.iter().map(|a| (a.id().to_string(), b.key(*a).name().to_string())).collect()
    }
}

impl Binds {
    pub fn key(&self, a: Act) -> Key {
        self.keys[a as usize]
    }
    pub fn name(&self, a: Act) -> &'static str {
        self.key(a).name()
    }
    pub fn act(&self, k: Key) -> Option<Act> {
        Act::ALL.iter().copied().find(|a| self.key(*a) == k)
    }
    /// Give `a` the key. If another action had it, the two trade, and the other action is returned.
    pub fn rebind(&mut self, a: Act, k: Key) -> Option<Act> {
        let other = self.act(k).filter(|o| *o != a);
        if let Some(o) = other {
            self.keys[o as usize] = self.key(a);
        }
        self.keys[a as usize] = k;
        other
    }
}

/// Keys and buttons as the window reports them, turned into the simulation's input once a tick.
#[derive(Debug, Default)]
pub struct Held {
    down: HashSet<Key>,
    /// Pressed since the last tick, so that a tap shorter than a tick is not lost.
    tapped: HashSet<Key>,
    crouched: bool,
    sprinting: bool,
}

impl Held {
    pub fn key(&mut self, code: KeyCode, pressed: bool) {
        self.set(Key::Code(code), pressed);
    }
    pub fn mouse(&mut self, button: MouseButton, pressed: bool) {
        self.set(Key::Mouse(button), pressed);
    }
    fn set(&mut self, k: Key, pressed: bool) {
        if !pressed {
            self.down.remove(&k);
        } else if self.down.insert(k) {
            self.tapped.insert(k);
        }
    }
    /// Forget everything, as when the window loses focus or a menu opens.
    pub fn clear(&mut self) {
        self.down.clear();
        self.tapped.clear();
    }
    /// Also drops the toggles, for a new game or a loaded one.
    pub fn reset(&mut self) {
        *self = Held::default();
    }
    pub fn down(&self, b: &Binds, a: Act) -> bool {
        let k = b.key(a);
        self.down.contains(&k) || self.tapped.contains(&k)
    }
    /// Whether `a` was pressed since the last call or tick; takes the press.
    pub fn pressed(&mut self, b: &Binds, a: Act) -> bool {
        self.tapped.remove(&b.key(a))
    }

    /// Radians to turn (left, up) for a mouse movement in pixels.
    pub fn mouse_turn(dx: f32, dy: f32, s: &Settings) -> [f32; 2] {
        let k = 0.0022 * s.sensitivity;
        [-dx * k, if s.invert_y { dy * k } else { -dy * k }]
    }

    pub fn input(&mut self, s: &Settings, turn: [f32; 2]) -> Input {
        let b = &s.binds;
        if s.toggle_crouch && self.tapped.contains(&b.key(Act::Crouch)) {
            self.crouched = !self.crouched;
        }
        if s.toggle_sprint && self.tapped.contains(&b.key(Act::Sprint)) {
            self.sprinting = !self.sprinting;
        }
        let on = |a| self.down(b, a);
        let axis = |plus, minus| on(plus) as i8 as f32 - on(minus) as i8 as f32;
        // A toggled sprint ends when the player stops going forward.
        let sprinting = self.sprinting && on(Act::Forward);
        let input = Input {
            walk: [axis(Act::Right, Act::Left), axis(Act::Forward, Act::Back)],
            turn,
            sprint: if s.toggle_sprint { sprinting } else { on(Act::Sprint) },
            crouch: if s.toggle_crouch { self.crouched } else { on(Act::Crouch) },
            lean: axis(Act::LeanRight, Act::LeanLeft),
            fire: on(Act::Fire),
            aim: on(Act::Aim),
            tool: on(Act::Tool),
            use_key: on(Act::Use),
            reload: on(Act::Reload),
            inspect: on(Act::Inspect),
            hint: on(Act::Hint),
            weapon: [Act::Weapon1, Act::Weapon2, Act::Weapon3].iter().position(|a| on(*a)).map(|n| n as u8),
            kit: on(Act::Kit),
            ops: vec![],
        };
        self.sprinting = sprinting;
        self.tapped.clear();
        input
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn taking_a_used_key_swaps() {
        let mut b = Binds::default();
        assert_eq!(b.rebind(Act::Use, Key::Code(KeyCode::KeyR)), Some(Act::Reload));
        assert_eq!((b.name(Act::Use), b.name(Act::Reload)), ("R", "E"));
        for a in Act::ALL {
            assert_eq!(b.act(b.key(*a)), Some(*a), "{a:?} shares its key");
        }
        let back: Binds = serde_json::from_str(&serde_json::to_string(&b).unwrap()).unwrap();
        assert_eq!(back, b);
    }

    #[test]
    fn a_doubled_key_on_disk_does_not_double() {
        let b: Binds = serde_json::from_str(r#"{"use":"SPACE","reload":"SPACE","nonsense":"Q"}"#).unwrap();
        assert_eq!(b.name(Act::Reload), "SPACE");
        assert_ne!(b.key(Act::Use), b.key(Act::Reload));
    }

    #[test]
    fn a_short_tap_reaches_one_tick() {
        let s = Settings::default();
        let mut h = Held::default();
        h.key(KeyCode::KeyE, true);
        h.key(KeyCode::KeyE, false);
        assert!(h.input(&s, [0.0; 2]).use_key);
        assert!(!h.input(&s, [0.0; 2]).use_key);
    }
}
