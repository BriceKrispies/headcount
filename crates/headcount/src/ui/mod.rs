//! Everything the player reads and operates: the in-play readouts, the field kit, menus, settings and saves.

pub mod binds;
pub mod hud;
pub mod kit;
pub mod menus;
pub mod settings;
pub mod store;

use hc_render::Rgba;

pub const CREAM: Rgba = [0.93, 0.89, 0.80, 1.0];
pub const AMBER: Rgba = [1.0, 0.56, 0.14, 1.0];
pub const PANEL: Rgba = [0.035, 0.032, 0.028, 0.93];
pub const RED: Rgba = [0.86, 0.22, 0.16, 1.0];

pub const fn alpha(c: Rgba, a: f32) -> Rgba {
    [c[0], c[1], c[2], a]
}

/// Break at about `max` characters, without splitting words.
pub fn wrap_chars(text: &str, max: usize) -> Vec<String> {
    let mut lines: Vec<String> = Vec::new();
    for word in text.split_whitespace() {
        match lines.last_mut() {
            Some(l) if l.chars().count() + 1 + word.chars().count() <= max => {
                l.push(' ');
                l.push_str(word);
            }
            _ => lines.push(word.to_string()),
        }
    }
    lines
}
