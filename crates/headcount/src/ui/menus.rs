//! Title, pause, death, settings, saved games, chapters, transcript and credits.

use super::binds::{Act, Binds, Key};
use super::settings::{Preset, Settings, WindowMode};
use super::store::{CHAPTERS, SaveId, SaveInfo, Store};
use super::{AMBER, CREAM, PANEL, alpha, wrap_chars};
use glam::Vec2;
use hc_render::{Align, FontId, Fonts, Ui};
use hc_sim::Sim;
use serde::Deserialize;
use std::path::Path;
use winit::event::MouseButton;
use winit::keyboard::KeyCode;

#[derive(Clone, Debug, PartialEq)]
pub enum Command {
    NewGame,
    Continue,
    Load(SaveId),
    Save,
    Chapter(u32),
    Resume,
    Restart,
    ToTitle,
    Quit,
    SettingsChanged,
    /// Speak a line or recording again.
    Play(String),
}

#[derive(Clone, Debug, Default)]
pub struct MenuInput {
    pub mouse: Vec2,
    /// The left button is held.
    pub down: bool,
    /// The left button went down this frame.
    pub clicked: bool,
    /// Notches, positive away from the player.
    pub wheel: f32,
    /// Keys and buttons that went down this frame.
    pub keys: Vec<KeyCode>,
    pub buttons: Vec<MouseButton>,
    pub dt: f32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Ask {
    Quit,
    Restart,
    ToTitle,
}

#[derive(Clone, Debug, PartialEq)]
enum Screen {
    Title,
    Pause,
    Death(String),
    Settings,
    Load,
    Chapters,
    Credits,
    Transcript,
    Confirm(Ask),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Sheet {
    Game,
    Display,
    Graphics,
    Audio,
    Access,
    Controls,
}

const SHEETS: [(Sheet, &str); 6] = [
    (Sheet::Game, "GAME"),
    (Sheet::Display, "DISPLAY"),
    (Sheet::Graphics, "GRAPHICS"),
    (Sheet::Audio, "SOUND"),
    (Sheet::Access, "ACCESSIBILITY"),
    (Sheet::Controls, "CONTROLS"),
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Opt {
    Fov,
    Sensitivity,
    InvertY,
    ToggleCrouch,
    ToggleSprint,
    Window,
    Resolution,
    Vsync,
    Adapt,
    Brightness,
    Preset,
    Scale,
    Reflections,
    Occlusion,
    Haze,
    Contact,
    Shadows,
    Master,
    Machines,
    Voices,
    Ambience,
    Interface,
    TextSize,
    SubtitleSize,
    SubtitlePlate,
    Contrast,
    Motion,
    Shake,
    Bob,
    Flashing,
}

impl Sheet {
    fn options(self) -> &'static [Opt] {
        use Opt::*;
        match self {
            Sheet::Game => &[Fov, Sensitivity, InvertY, ToggleCrouch, ToggleSprint],
            Sheet::Display => &[Window, Resolution, Vsync, Adapt, Brightness],
            Sheet::Graphics => &[Preset, Scale, Reflections, Occlusion, Haze, Contact, Shadows],
            Sheet::Audio => &[Master, Machines, Voices, Ambience, Interface],
            Sheet::Access => &[TextSize, SubtitleSize, SubtitlePlate, Contrast, Motion, Shake, Bob, Flashing],
            Sheet::Controls => &[],
        }
    }
}

const RESOLUTIONS: [[u32; 2]; 9] = [
    [0, 0],
    [1280, 720],
    [1600, 900],
    [1920, 1080],
    [1920, 1200],
    [2560, 1080],
    [2560, 1440],
    [3440, 1440],
    [3840, 2160],
];

/// A slider's value, limits and step.
fn number(s: &mut Settings, o: Opt) -> Option<(&mut f32, f32, f32, f32)> {
    use Opt::*;
    Some(match o {
        Fov => (&mut s.fov, 70.0, 110.0, 2.0),
        Sensitivity => (&mut s.sensitivity, 0.2, 3.0, 0.1),
        Brightness => (&mut s.brightness, 0.6, 1.5, 0.05),
        Scale => (&mut s.quality.scale, 0.5, 1.0, 0.05),
        Master => (&mut s.master, 0.0, 1.0, 0.1),
        Machines => (&mut s.machines, 0.0, 1.0, 0.1),
        Voices => (&mut s.voices, 0.0, 1.0, 0.1),
        Ambience => (&mut s.ambience, 0.0, 1.0, 0.1),
        Interface => (&mut s.interface, 0.0, 1.0, 0.1),
        Shake => (&mut s.camera_shake, 0.0, 1.0, 0.1),
        Bob => (&mut s.head_bob, 0.0, 1.0, 0.1),
        Flashing => (&mut s.flashing, 0.0, 1.0, 0.1),
        _ => return None,
    })
}

fn flag(s: &mut Settings, o: Opt) -> Option<&mut bool> {
    use Opt::*;
    Some(match o {
        InvertY => &mut s.invert_y,
        ToggleCrouch => &mut s.toggle_crouch,
        ToggleSprint => &mut s.toggle_sprint,
        Vsync => &mut s.vsync,
        Adapt => &mut s.adapt,
        Reflections => &mut s.quality.reflections,
        Occlusion => &mut s.quality.occlusion,
        Haze => &mut s.quality.haze,
        Contact => &mut s.quality.contact,
        SubtitlePlate => &mut s.subtitle_plate,
        Contrast => &mut s.high_contrast,
        Motion => &mut s.reduced_motion,
        _ => return None,
    })
}

fn cycle(n: usize, at: usize, by: i32) -> usize {
    (at as i32 + by).rem_euclid(n as i32) as usize
}

/// One step of a setting to the left or right.
fn step(s: &mut Settings, o: Opt, by: i32) {
    let graphics = Sheet::Graphics.options().contains(&o) && o != Opt::Preset;
    if let Some((v, lo, hi, d)) = number(s, o) {
        *v = (((*v + d * by as f32) / d).round() * d).clamp(lo, hi);
    } else if let Some(v) = flag(s, o) {
        *v = !*v;
    } else {
        match o {
            Opt::Window => {
                let all = [WindowMode::Windowed, WindowMode::Borderless, WindowMode::Fullscreen];
                let at = all.iter().position(|m| *m == s.window).unwrap_or(0);
                s.window = all[cycle(3, at, by)];
            }
            Opt::Resolution => {
                let at = RESOLUTIONS.iter().position(|r| *r == s.resolution).unwrap_or(0);
                s.resolution = RESOLUTIONS[cycle(RESOLUTIONS.len(), at, by)];
            }
            Opt::Preset => {
                let at = Preset::ALL.iter().position(|p| *p == s.preset).unwrap_or(0);
                s.preset = Preset::ALL[cycle(4, at, by)];
                if let Some(q) = s.preset.quality() {
                    s.quality = q;
                }
            }
            Opt::Shadows => {
                let at = (s.quality.shadow_lamps / 4) as usize;
                s.quality.shadow_lamps = cycle(5, at.min(4), by) as u32 * 4;
            }
            Opt::TextSize => s.text_size = cycle(3, s.text_size as usize, by) as u8,
            Opt::SubtitleSize => s.subtitle_size = cycle(3, s.subtitle_size as usize, by) as u8,
            _ => {}
        }
    }
    if graphics {
        s.preset = Preset::Custom;
    }
}

/// Label, shown value and, for sliders, how far along.
fn describe(s: &Settings, o: Opt) -> (&'static str, String, Option<f32>) {
    use Opt::*;
    let label = match o {
        Fov => "Field of view",
        Sensitivity => "Mouse sensitivity",
        InvertY => "Invert vertical look",
        ToggleCrouch => "Crouch stays on",
        ToggleSprint => "Sprint stays on",
        Window => "Window",
        Resolution => "Resolution",
        Vsync => "Wait for vertical sync",
        Adapt => "Adapt resolution to keep up",
        Brightness => "Brightness",
        Preset => "Quality",
        Scale => "Resolution scale",
        Reflections => "Reflections",
        Occlusion => "Ambient occlusion",
        Haze => "Haze",
        Contact => "Contact shadows",
        Shadows => "Lamps with shadows",
        Master => "Overall volume",
        Machines => "Machines",
        Voices => "Voices and radio",
        Ambience => "Ambience",
        Interface => "Interface",
        TextSize => "Interface text size",
        SubtitleSize => "Subtitle size",
        SubtitlePlate => "Subtitle background",
        Contrast => "High contrast interactions",
        Motion => "Reduced motion",
        Shake => "Camera shake",
        Bob => "Head bob",
        Flashing => "Flashing intensity",
    };
    let mut copy = s.clone();
    if let Some((v, lo, hi, _)) = number(&mut copy, o) {
        let frac = (*v - lo) / (hi - lo);
        let text = match o {
            Fov => format!("{:.0}\u{b0}", *v),
            Sensitivity => format!("{:.1}", *v),
            _ => format!("{:.0}%", *v * 100.0),
        };
        return (label, text, Some(frac.clamp(0.0, 1.0)));
    }
    if let Some(v) = flag(&mut copy, o) {
        return (label, if *v { "On" } else { "Off" }.to_string(), None);
    }
    let value = match o {
        Window => match s.window {
            WindowMode::Windowed => "Windowed".into(),
            WindowMode::Borderless => "Borderless".into(),
            WindowMode::Fullscreen => "Full screen".into(),
        },
        Resolution if s.resolution == [0, 0] => "Desktop".into(),
        Resolution => format!("{} \u{d7} {}", s.resolution[0], s.resolution[1]),
        Preset => format!("{:?}", s.preset),
        Shadows => s.quality.shadow_lamps.to_string(),
        TextSize => ["Normal", "Large", "Larger"][s.text_size.min(2) as usize].into(),
        SubtitleSize => ["Small", "Medium", "Large"][s.subtitle_size.min(2) as usize].into(),
        _ => String::new(),
    };
    (label, value, None)
}

/// Put one page back to how it shipped.
fn reset(s: &mut Settings, sheet: Sheet) {
    let fresh = Settings::default();
    if sheet == Sheet::Controls {
        s.binds = Binds::default();
    }
    for &o in sheet.options() {
        let mut from = fresh.clone();
        if let Some((v, ..)) = number(&mut from, o) {
            let v = *v;
            if let Some((to, ..)) = number(s, o) {
                *to = v;
            }
        } else if let Some(v) = flag(&mut from, o) {
            let v = *v;
            if let Some(to) = flag(s, o) {
                *to = v;
            }
        }
        match o {
            Opt::Window => s.window = fresh.window,
            Opt::Resolution => s.resolution = fresh.resolution,
            Opt::Preset => (s.preset, s.quality) = (fresh.preset, fresh.quality),
            Opt::TextSize => s.text_size = fresh.text_size,
            Opt::SubtitleSize => s.subtitle_size = fresh.subtitle_size,
            _ => {}
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
enum Id {
    New,
    Continue,
    Load,
    Chapters,
    Settings,
    Credits,
    Quit,
    Resume,
    Save,
    Restart,
    Transcript,
    ToTitle,
    Retry,
    Slot(SaveId),
    Chapter(u32),
    Line(String),
    Set(Opt),
    Bind(Act),
    Reset,
    Yes,
    Back,
}

struct Row {
    id: Id,
    label: String,
    value: String,
    frac: Option<f32>,
    enabled: bool,
}

fn row(id: Id, label: impl Into<String>) -> Row {
    Row { id, label: label.into(), value: String::new(), frac: None, enabled: true }
}

/// Rows of the current screen: where the first starts, their width, pitch and how many show at once.
struct Layout {
    left: f32,
    top: f32,
    width: f32,
    pitch: f32,
    visible: usize,
}

fn layout(screen: &Screen, size: (u32, u32)) -> Layout {
    let (w, h) = (size.0 as f32, size.1 as f32);
    let s = h / 1080.0;
    let at = |left: f32, top: f32, width: f32, pitch: f32, visible| Layout {
        left: left.round(),
        top: (top * s).round(),
        width: (width * s).round(),
        pitch: (pitch * s).round(),
        visible,
    };
    let centred = |width: f32| (w - width * s) * 0.5;
    match screen {
        Screen::Title => at(120.0 * s, 450.0, 480.0, 58.0, 8),
        Screen::Pause => at(120.0 * s, 330.0, 480.0, 58.0, 8),
        Screen::Death(_) => at(centred(440.0), 580.0, 440.0, 60.0, 4),
        Screen::Confirm(_) => at(centred(440.0), 540.0, 440.0, 60.0, 2),
        Screen::Credits => at(centred(300.0), 990.0, 300.0, 52.0, 1),
        Screen::Settings => at(centred(1040.0), 262.0, 1040.0, 46.0, 15),
        _ => at(centred(1180.0), 220.0, 1180.0, 54.0, 13),
    }
}

impl Layout {
    fn rect(&self, slot: usize) -> (Vec2, Vec2) {
        let a = Vec2::new(self.left, self.top + self.pitch * slot as f32);
        (a, a + Vec2::new(self.width, self.pitch - 4.0))
    }
    /// The track of a slider in a row.
    fn track(&self, slot: usize) -> (f32, f32) {
        let (a, _) = self.rect(slot);
        (a.x + self.width * 0.52, a.x + self.width * 0.82)
    }
}

/// `size`, or less where the line would be wider than `room`, but never under `floor`.
fn fitted(fonts: &Fonts, font: FontId, size: f32, spacing: f32, room: f32, floor: f32, text: &str) -> f32 {
    let wide = fonts.width(font, size, spacing, text);
    if wide > room { (size * room / wide).max(floor.min(size)) } else { size }
}

fn within(p: Vec2, (a, b): (Vec2, Vec2)) -> bool {
    p.cmpge(a).all() && p.cmplt(b).all()
}

fn sheet_tab(size: (u32, u32), i: usize) -> (Vec2, Vec2) {
    let s = size.1 as f32 / 1080.0;
    let x = size.0 as f32 * 0.5 + (-520.0 + 173.4 * i as f32) * s;
    (Vec2::new(x, 190.0 * s), Vec2::new(x + 172.0 * s, 236.0 * s))
}

#[derive(Deserialize)]
struct Section {
    heading: String,
    lines: Vec<String>,
}

#[derive(Deserialize, Default)]
struct CreditsFile {
    sections: Vec<Section>,
    assets_heading: String,
}

#[derive(Deserialize)]
struct Asset {
    #[serde(default)]
    title: String,
    #[serde(default)]
    creator: String,
    #[serde(default)]
    license: String,
    #[serde(default)]
    files: Vec<String>,
}

/// Credit lines as (heading?, words), with every shipped asset from the provenance records.
fn credits(assets: &Path) -> Vec<(bool, String)> {
    let file: CreditsFile = hc_files::read(&assets.join("data/credits.json"))
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or_default();
    let mut out = Vec::new();
    for s in file.sections {
        out.push((true, s.heading));
        out.extend(s.lines.into_iter().map(|l| (false, l)));
    }
    let mut records = hc_files::list(assets, "json").unwrap_or_default();
    records.retain(|p| p.file_name().is_some_and(|n| n.to_string_lossy().starts_with("provenance")));
    let mut lines: Vec<String> = records
        .iter()
        .filter_map(|p| serde_json::from_slice::<Vec<Asset>>(&hc_files::read(p).ok()?).ok())
        .flatten()
        .filter(|a| !a.files.is_empty())
        .map(|a| format!("{}  \u{b7}  {}  \u{b7}  {}", a.title, a.creator, a.license))
        .collect();
    lines.sort();
    lines.dedup();
    if !lines.is_empty() {
        out.push((true, file.assets_heading));
        out.extend(lines.into_iter().map(|l| (false, l)));
    }
    out
}

fn cause(by: &str) -> String {
    match by {
        "no air" => "The air ran out.".into(),
        "a fall" => "It was a long way down.".into(),
        "" => "Jo Mercer did not arrive.".into(),
        other => {
            let mut c = other.chars();
            let first: String = c.next().into_iter().flat_map(char::to_uppercase).collect();
            format!("{first}{} has collected Jo Mercer.", c.as_str())
        }
    }
}

pub struct Menus {
    screen: Option<Screen>,
    /// The screens under this one, each with its highlighted row.
    under: Vec<(Screen, usize)>,
    focus: usize,
    scroll: usize,
    sheet: Sheet,
    saves: Option<Vec<SaveInfo>>,
    completed: bool,
    can_save: bool,
    /// Line id, speaker and words.
    transcript: Vec<(String, String, String)>,
    capture: Option<Act>,
    /// The action that traded keys in the last rebinding, and words about it.
    clash: Option<(Act, String)>,
    note: String,
    /// Where the player is and how the game runs, for whoever reports a fault.
    pub whereabouts: Vec<String>,
    credits: Vec<(bool, String)>,
    /// Pixels at 1080 that the credits have rolled.
    roll: f32,
    from_end: bool,
    mouse: Vec2,
    sliding: Option<Opt>,
}

impl Menus {
    pub fn new(assets: &Path) -> Menus {
        Menus {
            screen: None,
            under: vec![],
            focus: 0,
            scroll: 0,
            sheet: Sheet::Game,
            saves: None,
            completed: false,
            can_save: false,
            transcript: vec![],
            capture: None,
            clash: None,
            note: String::new(),
            whereabouts: vec![],
            credits: credits(assets),
            roll: 0.0,
            from_end: false,
            mouse: Vec2::splat(-1.0),
            sliding: None,
        }
    }

    fn open(&mut self, screen: Screen) {
        self.screen = Some(screen);
        self.under.clear();
        (self.focus, self.scroll, self.capture, self.clash, self.saves) = (0, 0, None, None, None);
        self.sliding = None;
        self.note.clear();
    }
    pub fn open_title(&mut self) {
        self.open(Screen::Title);
    }
    pub fn open_pause(&mut self, sim: &Sim) {
        self.open(Screen::Pause);
        self.can_save = sim.can_save();
        self.transcript = sim
            .s
            .talk
            .heard
            .iter()
            .filter_map(|id| sim.content.lines.get(id).map(|l| (id.clone(), l.who.clone(), l.text.clone())))
            .collect();
    }
    pub fn open_death(&mut self, by: &str) {
        self.open(Screen::Death(by.to_string()));
    }
    /// The credits after the ending; leaving them goes to the title.
    pub fn open_credits(&mut self) {
        self.open(Screen::Credits);
        (self.roll, self.from_end) = (0.0, true);
    }
    /// One line under the menu's title about what just happened.
    pub fn say(&mut self, text: &str) {
        self.note = text.to_string();
    }
    pub fn close(&mut self) {
        self.screen = None;
        self.under.clear();
        self.capture = None;
    }
    pub fn is_open(&self) -> bool {
        self.screen.is_some()
    }
    fn push(&mut self, screen: Screen) {
        if let Some(now) = self.screen.replace(screen) {
            self.under.push((now, self.focus));
        }
        (self.focus, self.scroll, self.clash, self.sliding) = (0, 0, None, None);
    }

    fn back(&mut self, out: &mut Vec<Command>) {
        self.clash = None;
        self.sliding = None;
        if let Some((screen, focus)) = self.under.pop() {
            (self.screen, self.focus, self.scroll) = (Some(screen), focus, 0);
            return;
        }
        match self.screen {
            Some(Screen::Pause) => {
                out.push(Command::Resume);
                self.close();
            }
            Some(Screen::Credits) => {
                out.push(Command::ToTitle);
                self.open_title();
            }
            _ => {}
        }
    }

    fn rows(&self, settings: &Settings) -> Vec<Row> {
        let Some(screen) = &self.screen else { return vec![] };
        let saves = self.saves.as_deref().unwrap_or_default();
        match screen {
            Screen::Title => {
                let mut v = vec![row(Id::New, "New Game")];
                v.push(Row { enabled: saves.iter().any(|s| !s.damaged), ..row(Id::Continue, "Continue") });
                v.push(Row { enabled: !saves.is_empty(), ..row(Id::Load, "Load") });
                if self.completed {
                    v.push(row(Id::Chapters, "Chapters"));
                }
                v.extend([row(Id::Settings, "Settings"), row(Id::Credits, "Credits"), row(Id::Quit, "Quit")]);
                v
            }
            Screen::Pause => {
                let note = if self.can_save { "" } else { "Not while in danger" };
                vec![
                    row(Id::Resume, "Resume"),
                    Row { enabled: self.can_save, value: note.into(), ..row(Id::Save, "Save") },
                    Row { enabled: !saves.is_empty(), ..row(Id::Load, "Load") },
                    row(Id::Restart, "Restart from checkpoint"),
                    row(Id::Settings, "Settings"),
                    Row { enabled: !self.transcript.is_empty(), ..row(Id::Transcript, "Transcript") },
                    row(Id::ToTitle, "Quit to title"),
                ]
            }
            Screen::Death(_) => vec![
                row(Id::Retry, "Try again"),
                Row { enabled: !saves.is_empty(), ..row(Id::Load, "Load") },
                row(Id::ToTitle, "Quit to title"),
            ],
            Screen::Confirm(_) => vec![row(Id::Back, "No"), row(Id::Yes, "Yes")],
            Screen::Credits => vec![row(Id::Back, "Back")],
            Screen::Load => {
                let mut v: Vec<Row> = saves
                    .iter()
                    .map(|s| {
                        if s.damaged {
                            let label = format!("{}  \u{b7}  Cannot be read", s.id.label());
                            return Row { value: s.meta.date(), enabled: false, ..row(Id::Slot(s.id), label) };
                        }
                        let mut name = s.meta.checkpoint.clone();
                        if let Some(c) = name.get_mut(0..1) {
                            c.make_ascii_uppercase();
                        }
                        let older = if s.from_backup { "  (earlier copy)" } else { "" };
                        let label = format!("{}  \u{b7}  {}: {name}{older}", s.id.label(), s.meta.chapter_name());
                        let value = format!("{}    {}", s.meta.play_time(), s.meta.date());
                        Row { value, ..row(Id::Slot(s.id), label) }
                    })
                    .collect();
                v.push(row(Id::Back, "Back"));
                v
            }
            Screen::Chapters => {
                let chapters = CHAPTERS.iter().zip(1u32..);
                let mut v: Vec<Row> = chapters.map(|(name, n)| row(Id::Chapter(n), format!("{n}.  {name}"))).collect();
                v.push(row(Id::Back, "Back"));
                v
            }
            Screen::Transcript => {
                let mut v: Vec<Row> = self
                    .transcript
                    .iter()
                    .flat_map(|(id, who, text)| {
                        let across = (74.0 * 26.0 / settings.text(26.0)) as usize;
                        wrap_chars(text, across).into_iter().enumerate().map(move |(i, l)| {
                            let who = if i == 0 { who.to_uppercase() } else { String::new() };
                            Row { value: who, ..row(Id::Line(id.clone()), l) }
                        })
                    })
                    .collect();
                v.push(row(Id::Back, "Back"));
                v
            }
            Screen::Settings => {
                let mut v: Vec<Row> = if self.sheet == Sheet::Controls {
                    Act::ALL
                        .iter()
                        .map(|&a| {
                            let waiting = self.capture == Some(a);
                            let name = if waiting { "Press a key\u{2026}" } else { settings.binds.name(a) };
                            Row { value: name.into(), ..row(Id::Bind(a), a.label()) }
                        })
                        .collect()
                } else {
                    let options = self.sheet.options().iter();
                    options
                        .map(|&o| {
                            let (label, value, frac) = describe(settings, o);
                            Row { value, frac, ..row(Id::Set(o), label) }
                        })
                        .collect()
                };
                v.push(row(Id::Reset, "Restore this page's defaults"));
                v.push(row(Id::Back, "Back"));
                v
            }
        }
    }

    fn activate(&mut self, id: Id, settings: &mut Settings, out: &mut Vec<Command>) {
        let mut leave = |c: Command, menus: &mut Menus| {
            out.push(c);
            menus.close();
        };
        match id {
            Id::New => leave(Command::NewGame, self),
            Id::Continue => leave(Command::Continue, self),
            Id::Resume => leave(Command::Resume, self),
            Id::Retry => leave(Command::Restart, self),
            Id::Slot(s) => leave(Command::Load(s), self),
            Id::Chapter(n) => leave(Command::Chapter(n), self),
            Id::Load => self.push(Screen::Load),
            Id::Chapters => self.push(Screen::Chapters),
            Id::Settings => self.push(Screen::Settings),
            Id::Transcript => {
                self.push(Screen::Transcript);
                (self.focus, self.scroll) = (usize::MAX, usize::MAX);
            }
            Id::Credits => {
                self.push(Screen::Credits);
                (self.roll, self.from_end) = (0.0, false);
            }
            Id::Quit => self.push(Screen::Confirm(Ask::Quit)),
            Id::Restart => self.push(Screen::Confirm(Ask::Restart)),
            Id::ToTitle => self.push(Screen::Confirm(Ask::ToTitle)),
            Id::Save => {
                out.push(Command::Save);
                self.saves = None;
            }
            Id::Line(line) => out.push(Command::Play(line)),
            Id::Set(o) => {
                step(settings, o, 1);
                out.push(Command::SettingsChanged);
            }
            Id::Bind(a) => (self.capture, self.clash) = (Some(a), None),
            Id::Reset => {
                reset(settings, self.sheet);
                self.clash = None;
                out.push(Command::SettingsChanged);
            }
            Id::Yes => match self.screen {
                Some(Screen::Confirm(Ask::Quit)) => out.push(Command::Quit),
                Some(Screen::Confirm(Ask::Restart)) => leave(Command::Restart, self),
                Some(Screen::Confirm(Ask::ToTitle)) => {
                    out.push(Command::ToTitle);
                    self.open_title();
                }
                _ => {}
            },
            Id::Back => self.back(out),
        }
    }

    fn rebind(&mut self, act: Act, input: &MenuInput, settings: &mut Settings, out: &mut Vec<Command>) {
        if input.keys.contains(&KeyCode::Escape) {
            self.capture = None;
            return;
        }
        let keys = input.keys.iter().map(|k| Key::Code(*k));
        let mut pressed = keys.chain(input.buttons.iter().map(|b| Key::Mouse(*b)));
        let Some(k) = pressed.find(|k| k.bindable()) else { return };
        self.capture = None;
        self.clash = settings.binds.rebind(act, k).map(|other| {
            let now = settings.binds.name(other);
            (other, format!("{} was on \u{201c}{}\u{201d}, which is now on {now}.", k.name(), other.label()))
        });
        out.push(Command::SettingsChanged);
    }

    fn turn_sheet(&mut self, to: usize) {
        (self.sheet, self.focus, self.scroll, self.clash) = (SHEETS[to % SHEETS.len()].0, 0, 0, None);
    }

    fn control(&mut self, size: (u32, u32), input: &MenuInput, settings: &mut Settings, out: &mut Vec<Command>) {
        if let Some(act) = self.capture {
            self.rebind(act, input, settings, out);
            self.mouse = input.mouse;
            return;
        }
        for &key in &input.keys {
            let Some(screen) = self.screen.clone() else { return };
            let rows = self.rows(settings);
            let n = rows.len();
            let visible = layout(&screen, size).visible;
            self.focus = self.focus.min(n.saturating_sub(1));
            use KeyCode::*;
            let vertical = match key {
                ArrowUp | KeyW => -1,
                ArrowDown | KeyS => 1,
                _ => 0,
            };
            let sideways = match key {
                ArrowLeft | KeyA => -1,
                ArrowRight | KeyD => 1,
                _ => 0,
            };
            if screen == Screen::Credits && vertical != 0 {
                self.roll = (self.roll + 120.0 * vertical as f32).max(0.0);
            } else if vertical != 0 && n > 0 {
                for _ in 0..n {
                    self.focus = cycle(n, self.focus, vertical);
                    if rows[self.focus].enabled {
                        break;
                    }
                }
                self.scroll = self.scroll.clamp((self.focus + 1).saturating_sub(visible), self.focus);
            } else if sideways != 0 {
                match rows.get(self.focus).map(|r| &r.id) {
                    Some(&Id::Set(o)) => {
                        step(settings, o, sideways);
                        out.push(Command::SettingsChanged);
                    }
                    _ if matches!(screen, Screen::Confirm(_)) => self.focus = cycle(n, self.focus, sideways),
                    _ => {}
                }
            }
            if screen == Screen::Settings {
                let at = SHEETS.iter().position(|s| s.0 == self.sheet).unwrap_or(0);
                match key {
                    BracketLeft | KeyQ => self.turn_sheet(at + SHEETS.len() - 1),
                    BracketRight | KeyE | Tab => self.turn_sheet(at + 1),
                    _ => {}
                }
            }
            match key {
                Enter | NumpadEnter | Space => {
                    if let Some(r) = rows.into_iter().nth(self.focus).filter(|r| r.enabled) {
                        self.activate(r.id, settings, out);
                    }
                }
                Escape | Backspace => self.back(out),
                _ => {}
            }
        }
        self.pointer(size, input, settings, out);
    }

    fn pointer(&mut self, size: (u32, u32), input: &MenuInput, settings: &mut Settings, out: &mut Vec<Command>) {
        let moved = input.mouse != self.mouse;
        self.mouse = input.mouse;
        let Some(screen) = self.screen.clone() else { return };
        let rows = self.rows(settings);
        let lay = layout(&screen, size);
        let max_scroll = rows.len().saturating_sub(lay.visible);
        if screen == Screen::Credits {
            self.roll = (self.roll - input.wheel * 90.0).max(0.0);
        } else if input.wheel != 0.0 {
            self.scroll = self.scroll.saturating_add_signed(-input.wheel.round() as isize * 2);
        }
        self.scroll = self.scroll.min(max_scroll);
        if screen == Screen::Settings
            && input.clicked
            && let Some(i) = (0..SHEETS.len()).find(|&i| within(input.mouse, sheet_tab(size, i)))
        {
            self.turn_sheet(i);
            return;
        }
        if !input.down {
            self.sliding = None;
        }
        if let Some(o) = self.sliding {
            let found = rows.iter().position(|r| r.id == Id::Set(o));
            if let Some(slot) = found.and_then(|i| i.checked_sub(self.scroll)) {
                let (x0, x1) = lay.track(slot);
                let frac = ((input.mouse.x - x0) / (x1 - x0)).clamp(0.0, 1.0);
                if let Some((v, lo, hi, d)) = number(settings, o) {
                    let to = (((lo + (hi - lo) * frac) / d).round() * d).clamp(lo, hi);
                    if (*v - to).abs() > 1e-5 {
                        *v = to;
                        if o == Opt::Scale {
                            settings.preset = Preset::Custom;
                        }
                        out.push(Command::SettingsChanged);
                    }
                }
            }
            return;
        }
        let shown = rows.iter().enumerate().skip(self.scroll).take(lay.visible);
        let over = shown.enumerate().find(|(slot, (_, r))| r.enabled && within(input.mouse, lay.rect(*slot)));
        let Some((slot, (i, r))) = over else { return };
        if moved || input.clicked {
            self.focus = i;
        }
        if !input.clicked {
            return;
        }
        match r.id {
            Id::Set(o) if r.frac.is_some() => {
                let (x0, x1) = lay.track(slot);
                if (x0 - 12.0..x1 + 12.0).contains(&input.mouse.x) {
                    self.sliding = Some(o);
                }
            }
            // The left part of a row's value steps back, the rest steps on.
            Id::Set(o) => {
                let x = input.mouse.x - lay.left;
                step(settings, o, if (0.5..0.75).contains(&(x / lay.width)) { -1 } else { 1 });
                out.push(Command::SettingsChanged);
            }
            _ => self.activate(r.id.clone(), settings, out),
        }
    }

    /// Handle this frame's input and draw what is open into `ui`.
    pub fn frame(
        &mut self,
        ui: &mut Ui,
        fonts: &mut Fonts,
        size: (u32, u32),
        input: &MenuInput,
        settings: &mut Settings,
        store: &Store,
    ) -> Vec<Command> {
        let mut out = Vec::new();
        if self.screen.is_none() {
            return out;
        }
        if self.saves.is_none() {
            (self.saves, self.completed) = (Some(store.list()), store.completed());
        }
        if self.screen == Some(Screen::Credits) {
            self.roll += input.dt * 55.0;
        }
        self.control(size, input, settings, &mut out);
        self.draw(ui, fonts, size, settings);
        out
    }

    fn draw(&mut self, ui: &mut Ui, fonts: &mut Fonts, size: (u32, u32), settings: &Settings) {
        let Some(screen) = self.screen.clone() else { return };
        let (w, h) = (size.0 as f32, size.1 as f32);
        let s = h / 1080.0;
        let t = |px: f32| settings.text(px) * s;
        let floor = settings.text(0.0) * s;
        let rows = self.rows(settings);
        let lay = layout(&screen, size);
        self.focus = self.focus.min(rows.len().saturating_sub(1));
        self.scroll = self.scroll.min(rows.len().saturating_sub(lay.visible));
        let dim = |ui: &mut Ui, a: f32| ui.rect(Vec2::ZERO, Vec2::new(w, h), [0.008, 0.007, 0.006, a]);
        let mid = w * 0.5;
        let title = |ui: &mut Ui, f: &mut Fonts, text: &str, y: f32| {
            ui.text(f, FontId::SignBold, 54.0 * s, 8.0 * s, Vec2::new(mid, y * s), Align::Center, CREAM, text);
            let (a, b) = (mid - 520.0 * s, mid + 520.0 * s);
            ui.rect(Vec2::new(a, (y + 22.0) * s), Vec2::new(b, (y + 22.0) * s + (2.0 * s).max(1.0)), AMBER);
            ui.rect(Vec2::new(a, (y + 29.0) * s), Vec2::new(b, (y + 29.0) * s + 1.0), alpha(CREAM, 0.35));
        };
        if !self.note.is_empty() {
            let on = Vec2::new(size.0 as f32 * 0.5, size.1 as f32 - 70.0 * s);
            ui.text(fonts, FontId::Ui, t(28.0), 0.0, on, Align::Center, AMBER, &self.note);
        }
        match &screen {
            Screen::Title => {
                for i in 0..120 {
                    let x = 6.0 * i as f32 * s;
                    let a = 0.86 * (1.0 - (i as f32 / 120.0).powi(2));
                    ui.rect(Vec2::new(x, 0.0), Vec2::new(x + 6.0 * s, h), [0.008, 0.007, 0.006, a]);
                }
                let x = 120.0 * s;
                let at = Vec2::new(x, 290.0 * s);
                ui.text(fonts, FontId::SignBold, 124.0 * s, 9.0 * s, at, Align::Left, CREAM, "HEADCOUNT");
                ui.rect(Vec2::new(x, 318.0 * s), Vec2::new(x + 96.0 * s, 324.0 * s), AMBER);
                let line = "PASSENGER LINER MERIDIAN";
                let at = Vec2::new(x, 366.0 * s);
                ui.text(fonts, FontId::Sign, t(24.0), 7.0 * s, at, Align::Left, alpha(CREAM, 0.7), line);
            }
            Screen::Pause => {
                dim(ui, 0.66);
                let at = Vec2::new(120.0 * s, 260.0 * s);
                ui.text(fonts, FontId::SignBold, 72.0 * s, 10.0 * s, at, Align::Left, CREAM, "PAUSED");
                ui.rect(Vec2::new(at.x, 286.0 * s), Vec2::new(at.x + 96.0 * s, 291.0 * s), AMBER);
                let px = 19.0 * s;
                for (k, line) in self.whereabouts.iter().enumerate() {
                    let up = (self.whereabouts.len() - k) as f32;
                    let at = Vec2::new(w - 60.0 * s, h - 40.0 * s - (up - 1.0) * 27.0 * s);
                    ui.text(fonts, FontId::Mono, px, 0.0, at, Align::Right, alpha(CREAM, 0.72), line);
                }
            }
            Screen::Death(by) => {
                dim(ui, 0.84);
                let at = Vec2::new(mid, 420.0 * s);
                ui.text(fonts, FontId::Ui, 42.0 * s, 0.0, at, Align::Center, CREAM, &cause(by));
                ui.rect(Vec2::new(mid - 48.0 * s, 462.0 * s), Vec2::new(mid + 48.0 * s, 466.0 * s), AMBER);
            }
            Screen::Confirm(ask) => {
                dim(ui, 0.8);
                let (question, note) = match ask {
                    Ask::Quit => ("Leave the game?", "Anything since the last save will be lost."),
                    Ask::Restart => ("Go back to the checkpoint?", "What happened since then will be undone."),
                    Ask::ToTitle => ("Return to the title?", "Anything since the last save will be lost."),
                };
                ui.text(
                    fonts,
                    FontId::SignBold,
                    46.0 * s,
                    3.0 * s,
                    Vec2::new(mid, 420.0 * s),
                    Align::Center,
                    CREAM,
                    question,
                );
                let at = Vec2::new(mid, 466.0 * s);
                ui.text(fonts, FontId::Ui, t(26.0), 0.0, at, Align::Center, alpha(CREAM, 0.7), note);
            }
            Screen::Credits => {
                dim(ui, 0.92);
                let mut y = h + (-self.roll + 40.0) * s;
                // Start with the first lines already on screen.
                y -= h * 0.45;
                for (heading, text) in &self.credits {
                    y += if *heading { 108.0 } else { settings.text(25.0) + 15.0 } * s;
                    if y < -40.0 * s || y > h - 110.0 * s {
                        continue;
                    }
                    let at = Vec2::new(mid, y);
                    if *heading {
                        let text = text.to_uppercase();
                        ui.text(fonts, FontId::SignBold, t(34.0), 6.0 * s, at, Align::Center, AMBER, &text);
                    } else {
                        ui.text(fonts, FontId::Ui, t(25.0), 0.0, at, Align::Center, CREAM, text);
                    }
                }
                // Hold on the last lines rather than rolling into nothing.
                if y < h * 0.45 {
                    self.roll -= (h * 0.45 - y) / s;
                }
            }
            _ => {
                dim(ui, 0.78);
                ui.rect(Vec2::new(mid - 620.0 * s, 60.0 * s), Vec2::new(mid + 620.0 * s, h - 60.0 * s), PANEL);
                let name = match screen {
                    Screen::Settings => "SETTINGS",
                    Screen::Load => "LOAD",
                    Screen::Chapters => "CHAPTERS",
                    _ => "TRANSCRIPT",
                };
                title(ui, fonts, name, 142.0);
            }
        }
        if screen == Screen::Settings {
            for (i, (sheet, label)) in SHEETS.iter().enumerate() {
                let (a, b) = sheet_tab(size, i);
                let on = *sheet == self.sheet;
                let c = if on { AMBER } else { alpha(CREAM, 0.7) };
                let at = Vec2::new((a.x + b.x) * 0.5, a.y + 31.0 * s);
                // The longer names are set closer, then smaller, to stay inside their tab.
                let room = b.x - a.x - 4.0 * s;
                let wide = fonts.width(FontId::SignBold, t(23.0), 2.0 * s, label);
                let spacing = if wide > room { 0.0 } else { 2.0 * s };
                let px = fitted(fonts, FontId::SignBold, t(23.0), spacing, room, floor, label);
                ui.text(fonts, FontId::SignBold, px, spacing, at, Align::Center, c, label);
                if on {
                    ui.rect(Vec2::new(a.x + 18.0 * s, b.y - 4.0 * s), Vec2::new(b.x - 18.0 * s, b.y), AMBER);
                }
            }
        }
        let menu = matches!(screen, Screen::Title | Screen::Pause | Screen::Death(_) | Screen::Confirm(_));
        for (slot, (i, r)) in rows.iter().enumerate().skip(self.scroll).take(lay.visible).enumerate() {
            let (a, b) = lay.rect(slot);
            let on = i == self.focus;
            let c = if !r.enabled {
                // A damaged save is there to be read about, so it is less faint than a choice that is not open.
                alpha(CREAM, if matches!(r.id, Id::Slot(_)) { 0.55 } else { 0.28 })
            } else if on {
                AMBER
            } else {
                CREAM
            };
            let base = ((a.y + b.y) * 0.5 + 10.0 * s).round();
            if on {
                if !menu {
                    ui.rect(a, b, alpha(AMBER, 0.12));
                }
                for k in [0.0, 11.0] {
                    let x = a.x - (if menu { 40.0 } else { -6.0 } - k) * s;
                    ui.line(Vec2::new(x, base + s), Vec2::new(x + 9.0 * s, base - 22.0 * s), 4.0 * s, AMBER);
                }
            }
            if menu {
                let centred = matches!(screen, Screen::Death(_) | Screen::Confirm(_));
                let (x, align) = if centred { ((a.x + b.x) * 0.5, Align::Center) } else { (a.x, Align::Left) };
                let label = r.label.to_uppercase();
                let wide = ui.text(fonts, FontId::SignBold, t(33.0), 4.0 * s, Vec2::new(x, base), align, c, &label);
                if !r.value.is_empty() {
                    let at = Vec2::new(x + wide + 24.0 * s, base);
                    ui.text(fonts, FontId::Ui, t(22.0), 0.0, at, Align::Left, alpha(CREAM, 0.55), &r.value);
                }
                continue;
            }
            let indent = a.x + 36.0 * s;
            if screen == Screen::Transcript {
                ui.text(
                    fonts,
                    FontId::SignBold,
                    t(22.0),
                    2.0 * s,
                    Vec2::new(indent, base),
                    Align::Left,
                    AMBER,
                    &r.value,
                );
                let at = Vec2::new(indent + 190.0 * settings.text(22.0) / 22.0 * s, base);
                ui.text(fonts, FontId::Ui, t(26.0), 0.0, at, Align::Left, c, &r.label);
                continue;
            }
            let value = fonts.width(FontId::SignBold, t(26.0), s, &r.value);
            let room =
                if r.frac.is_some() { lay.track(slot).0 - 14.0 * s - indent } else { b.x - 44.0 * s - value - indent };
            let px = fitted(fonts, FontId::Ui, t(26.0), 0.0, room, floor, &r.label);
            ui.text(fonts, FontId::Ui, px, 0.0, Vec2::new(indent, base), Align::Left, c, &r.label);
            if let Some(frac) = r.frac {
                let (x0, x1) = lay.track(slot);
                let y = (a.y + b.y) * 0.5;
                ui.rect(Vec2::new(x0, y - 2.0 * s), Vec2::new(x1, y + 2.0 * s), alpha(CREAM, 0.25));
                let x = x0 + (x1 - x0) * frac;
                ui.rect(Vec2::new(x0, y - 2.0 * s), Vec2::new(x, y + 2.0 * s), c);
                ui.rect(Vec2::new(x - 4.0 * s, y - 11.0 * s), Vec2::new(x + 4.0 * s, y + 11.0 * s), c);
            }
            let clashed = matches!((&r.id, &self.clash), (Id::Bind(a), Some((other, _))) if a == other);
            let vc = if clashed { AMBER } else { c };
            let at = Vec2::new(b.x - 24.0 * s, base);
            ui.text(fonts, FontId::SignBold, t(26.0), s, at, Align::Right, vc, &r.value);
        }
        if rows.len() > lay.visible && !menu {
            let (top, _) = lay.rect(0);
            let (_, bottom) = lay.rect(lay.visible - 1);
            let span = bottom.y - top.y;
            let y = top.y + span * self.scroll as f32 / rows.len() as f32;
            let x = lay.left + lay.width + 10.0 * s;
            let long = span * lay.visible as f32 / rows.len() as f32;
            ui.rect(Vec2::new(x, y), Vec2::new(x + 4.0 * s, y + long), alpha(CREAM, 0.4));
        }
        if let Some((_, words)) = &self.clash {
            ui.text(fonts, FontId::Ui, t(24.0), 0.0, Vec2::new(mid, h - 108.0 * s), Align::Center, AMBER, words);
        }
        if !matches!(screen, Screen::Title | Screen::Credits) && !menu {
            let hint = if screen == Screen::Settings {
                "ENTER  Select      LEFT  RIGHT  Adjust      Q  E  Page      ESC  Back"
            } else {
                "ENTER  Select      ESC  Back"
            };
            let at = Vec2::new(mid, h - 74.0 * s);
            ui.text(fonts, FontId::Sign, t(22.0), 2.0 * s, at, Align::Center, alpha(CREAM, 0.5), hint);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn touching_a_graphics_option_makes_the_preset_custom() {
        let mut s = Settings::default();
        step(&mut s, Opt::Preset, 1);
        assert_eq!(s.preset, Preset::Custom);
        step(&mut s, Opt::Preset, 1);
        assert_eq!((s.preset, s.quality.shadow_lamps), (Preset::Low, 4));
        step(&mut s, Opt::Reflections, 1);
        assert_eq!((s.preset, s.quality.reflections), (Preset::Custom, true));
        reset(&mut s, Sheet::Graphics);
        assert_eq!(s, Settings::default());
    }
}
