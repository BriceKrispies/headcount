//! What is on screen while playing: health and air, the reticle, the prompt, captions, brief notices and pages.

use super::binds::{Act, Binds};
use super::settings::Settings;
use super::{AMBER, CREAM, PANEL, RED, alpha, wrap_chars};
use glam::Vec2;
use hc_render::{Align, FontId, Fonts, Rgba, Ui};
use hc_sim::{Event, Kind, Sim};
use std::f32::consts::TAU;

const TASK_SECS: f32 = 7.0;

/// A page held up to read: a note, or a recording's transcript.
#[derive(Clone, Debug, PartialEq)]
pub struct Page {
    pub title: String,
    pub who: String,
    pub text: Vec<String>,
}

/// Notices that outlive the tick that caused them.
#[derive(Debug, Default)]
pub struct Hud {
    message: Option<(String, f32)>,
    received: Vec<(String, f32)>,
    task: String,
    task_at: f32,
    page: Option<Page>,
    /// Keys already taught in this game.
    taught: Vec<&'static str>,
}

fn cue_text(cue: &str, sim: &Sim, binds: &Binds) -> Option<(String, f32)> {
    let short = |s: &str| Some((s.to_string(), 3.5));
    match cue {
        "full" | "kit_NoRoom" => short("Kit full"),
        "kit_Essential" => short("You will need that."),
        "kit_SocketTaken" => short("That socket is taken."),
        "kit_WrongPart" => short("It does not fit."),
        "needs_locking_head" => short("A plain bolt will not hold it. It needs a locking head."),
        "needs_bypass" => short("It needs the current bridged. A bypass module would do it."),
        "needs_spool" => short("Pull a bolt out by hand, or fit a return spool."),
        "no_pins" => short("No bolt is holding anything."),
        "far_pin" => short("Aim straight at the pin, with nothing in between."),
        "far_needs_spool" => short("A hand won't reach that pin. A return spool on the driver would."),
        "needs_cap" => short("It drops off. With an impact cap fitted it would stay where it hits."),
        "no_socket" => short("Nothing here to bridge."),
        "overheated" => short("Cutter too hot. Let it cool."),
        "no_bolts" => short("No bolts left."),
        "no_flares" => short("No flares left."),
        "sprung" => {
            let kit = &sim.s.kit;
            let how = if !kit.has(Kind::BoltDriver) {
                "Something would have to hold it down."
            } else if !kit.is_fitted(Kind::LockingHead) {
                "A bolt in the joint under it would hold it, with a locking head fitted to the driver."
            } else {
                "Throw it again, then fire a bolt into the joint under it before it goes back."
            };
            Some((format!("The lever is on a spring. {how}"), 7.0))
        }
        "pinned" => short("A bolt holds it. Pull the bolt to free it."),
        "unsaved" => Some(("The autosave could not be written. Try saving from the pause menu.".into(), 8.0)),
        "supplied" => short("Restocked."),
        "supply_empty" => short("Nothing more here for now."),
        "healed" => short("Wounds dressed."),
        "air_low" => short("Air low."),
        "hint_offer" => Some((format!("[{}]  Ask for help", binds.name(Act::Hint)), 8.0)),
        "hint" => {
            let t = &sim.s.task;
            t.hints.get(t.shown.checked_sub(1)?).map(|h| (h.clone(), 10.0))
        }
        "kit_Nothing" => short("Nothing to do there now."),
        c if c.starts_with("locked:") => short(&c[7..]),
        _ => None,
    }
}

impl Hud {
    /// Take in the simulation's events; call with every tick's before drawing.
    pub fn events(&mut self, events: &[Event], sim: &Sim, binds: &Binds, t: f32) {
        for e in events {
            match e {
                Event::Cue(c) => {
                    if let Some((text, secs)) = cue_text(c, sim, binds) {
                        self.message = Some((text, t + secs));
                    }
                }
                Event::Got(kind, n) => {
                    let lesson = match kind {
                        Kind::FlarePistol => Some((
                            "fire",
                            format!(
                                "[{}]  Fire     [{}]  Drop a flare at your feet",
                                binds.name(Act::Fire),
                                binds.name(Act::Tool)
                            ),
                        )),
                        k if k.fits().is_some() => {
                            Some(("kit", format!("[{}]  Open the field kit", binds.name(Act::Kit))))
                        }
                        _ => None,
                    };
                    if let Some((id, text)) = lesson.filter(|l| !self.taught.contains(&l.0)) {
                        self.taught.push(id);
                        self.message = Some((text, t + 7.0));
                    }
                    self.received.push((received(*kind, *n), t + 3.5));
                }
                Event::Found { what, name } => {
                    let content = &sim.content;
                    if what == "note" {
                        self.open_page(sim, what, name);
                    } else if let Some(r) = content.recordings.get(name) {
                        self.received.push((format!("Recording: {}", r.title), t + 4.0));
                        self.message = Some((format!("[{}]  Listen in the field kit", binds.name(Act::Kit)), t + 5.0));
                    }
                }
                Event::Level(_) => self.clear(),
                _ => {}
            }
        }
        let extra = self.received.len().saturating_sub(4);
        self.received.drain(..extra);
    }

    pub fn open_page(&mut self, sim: &Sim, what: &str, name: &str) {
        let list = if what == "note" { &sim.content.notes } else { &sim.content.recordings };
        self.page = list.get(name).map(|r| Page { title: r.title.clone(), who: r.who.clone(), text: r.text.clone() });
    }
    /// While a page is up the game should wait, and use or escape should close it.
    pub fn reading(&self) -> bool {
        self.page.is_some()
    }
    pub fn close_page(&mut self) {
        self.page = None;
    }
    /// For a new or loaded game.
    pub fn clear(&mut self) {
        *self = Hud::default();
    }
}

fn received(kind: Kind, n: u32) -> String {
    if n > 1 { format!("{}  \u{d7}{n}", kind.name()) } else { kind.name().to_string() }
}

/// Text with a soft shadow so that it reads over anything.
#[allow(clippy::too_many_arguments)]
fn say(ui: &mut Ui, f: &mut Fonts, font: FontId, px: f32, spacing: f32, at: Vec2, align: Align, c: Rgba, s: &str) {
    let off = Vec2::splat((px / 18.0).round().max(1.0));
    ui.text(f, font, px, spacing, at + off, align, alpha([0.0; 4], 0.75 * c[3]), s);
    ui.text(f, font, px, spacing, at, align, c, s);
}

fn arc(ui: &mut Ui, o: Vec2, r: f32, k: f32, width: f32, c: Rgba) {
    let n = (48.0 * k).ceil().max(1.0) as usize;
    let at = |i: usize| o + Vec2::from_angle(i as f32 / n as f32 * k * TAU - TAU * 0.25) * r;
    let points: Vec<Vec2> = (0..=n).map(at).collect();
    ui.poly(&points, width, false, c);
}

#[allow(clippy::too_many_arguments)]
pub fn draw_hud(
    hud: &mut Hud,
    ui: &mut Ui,
    fonts: &mut Fonts,
    size: (u32, u32),
    sim: &Sim,
    settings: &Settings,
    binds: &Binds,
    t: f32,
) {
    let (w, h) = (size.0 as f32, size.1 as f32);
    let s = h / 1080.0;
    let centre = Vec2::new(w * 0.5, h * 0.5).round();
    // The last view is only a view.
    if sim.is("released") {
        subtitles(ui, fonts, size, sim, settings);
        return;
    }
    if let Some(page) = &hud.page {
        draw_page(ui, fonts, size, page, settings, binds);
        subtitles(ui, fonts, size, sim, settings);
        return;
    }
    if sim.s.player.viewer.is_some() {
        eyepieces(ui, centre, w, h);
        subtitles(ui, fonts, size, sim, settings);
        let words = format!("[{}]  Step back", binds.name(Act::Use));
        say(
            ui,
            fonts,
            FontId::Ui,
            settings.text(24.0) * s,
            0.0,
            Vec2::new(w - 60.0 * s, 64.0 * s),
            Align::Right,
            CREAM,
            &words,
        );
        return;
    }
    subtitles(ui, fonts, size, sim, settings);
    if sim.s.dead.is_some() {
        return;
    }
    // Notices show over the open kit too: that is where its refusals happen.
    let y = if sim.s.kit_open { h - 150.0 * s } else { centre.y + 150.0 * s };
    if !sim.s.kit_open
        && let Some((text, until)) = &hud.message
        && *until > t
    {
        let a = (until - t).min(1.0);
        let px = settings.text(27.0);
        for (i, l) in wrap_chars(text, 52).iter().enumerate() {
            let at = Vec2::new(centre.x, y + (px + 7.0) * i as f32 * s);
            say(ui, fonts, FontId::Ui, px * s, 0.0, at, Align::Center, alpha(CREAM, a), l);
        }
    }
    if sim.s.kit_open {
        return;
    }
    vitals(ui, fonts, h, sim, settings, t);
    reticle(ui, centre, s, sim);
    prompt(ui, fonts, centre, s, sim, settings, binds);

    if hud.task != sim.s.task.text {
        hud.task = sim.s.task.text.clone();
        hud.task_at = t;
        for (id, text) in [
            ("plan", format!("[{}]  Deck plan and present task", binds.name(Act::Plan))),
            ("help", format!("[{}]  Ask for help", binds.name(Act::Hint))),
        ] {
            if hud.message.is_none() && !hud.taught.contains(&id) {
                hud.taught.push(id);
                hud.message = Some((text, t + 6.0));
                break;
            }
        }
    }
    let age = t - hud.task_at;
    if !hud.task.is_empty() && (0.0..TASK_SECS).contains(&age) {
        let a = (age * 3.0).min(1.0) * (TASK_SECS - age).min(1.0);
        let at = Vec2::new(72.0, 90.0) * s;
        let (head, px) = (settings.text(20.0), settings.text(27.0));
        let k = px / 27.0;
        // The same soft dark as behind the captions, so that it can be read over bars and bright walls.
        let lines = wrap_chars(&hud.task, 44);
        let wide = lines.iter().map(|l| l.chars().count()).max().unwrap_or(0) as f32 * px * 0.47;
        let (from, to) =
            (at + Vec2::new(-14.0, -16.0) * s, at + Vec2::new(wide, (12.0 + 32.0 * lines.len() as f32) * k) * s);
        for g in 0..14 {
            let g = Vec2::new(2.6, 1.8) * (g as f32 * s);
            ui.rect(from - g, to + g, [0.0, 0.0, 0.0, 0.05 * a]);
        }
        ui.rect(at + Vec2::new(-18.0, -22.0) * s, at + Vec2::new(-12.0, 46.0 * k) * s, alpha(AMBER, a));
        say(ui, fonts, FontId::SignBold, head * s, 4.0 * s, at, Align::Left, alpha(AMBER, a), "NEW TASK");
        for (i, l) in lines.iter().enumerate() {
            let p = at + Vec2::new(0.0, (36.0 + 32.0 * i as f32) * k) * s;
            say(ui, fonts, FontId::Ui, px * s, 0.0, p, Align::Left, alpha(CREAM, a), l);
        }
    }

    hud.received.retain(|r| r.1 > t);
    for (i, (text, until)) in hud.received.iter().rev().enumerate() {
        let px = settings.text(26.0);
        let at = Vec2::new(w - 72.0 * s, h - (80.0 + (px + 10.0) * i as f32) * s);
        say(ui, fonts, FontId::Ui, px * s, 0.0, at, Align::Right, alpha(CREAM, (until - t).min(1.0)), text);
    }
}

fn vitals(ui: &mut Ui, fonts: &mut Fonts, h: f32, sim: &Sim, settings: &Settings, t: f32) {
    let s = h / 1080.0;
    let p = &sim.s.player;
    let y = h - 80.0 * s;
    let px = |v: f32| (v * s).round();
    let health = if p.hp <= 30.0 { RED } else { CREAM };
    shade(ui, Vec2::new(px(58.0), y - px(12.0)), Vec2::new(px(438.0), y + px(12.0)), s);
    let (cx, arm, thick) = (px(69.0), px(11.0), px(3.5).max(1.0));
    ui.rect(Vec2::new(cx - arm, y - thick), Vec2::new(cx + arm, y + thick), health);
    ui.rect(Vec2::new(cx - thick, y - arm), Vec2::new(cx + thick, y + arm), health);
    let base = y + px(10.0);
    say(
        ui,
        fonts,
        FontId::Ui,
        30.0 * s,
        0.0,
        Vec2::new(px(98.0), base),
        Align::Left,
        health,
        &format!("{:.0}", p.hp.ceil()),
    );
    if p.tagged {
        // The tag, for as long as it hangs there.
        let (x, top) = (px(56.0), y - px(66.0));
        let tag = settings.text(21.0);
        ui.rect(Vec2::new(x, top), Vec2::new(x + px(188.0 * tag / 21.0), top + px(34.0)), alpha(RED, 0.85));
        ui.disc(Vec2::new(x + px(16.0), top + px(17.0)), px(5.0), [0.05, 0.04, 0.03, 1.0]);
        ui.text(
            fonts,
            FontId::SignBold,
            tag * s,
            3.0 * s,
            Vec2::new(x + px(32.0), top + px(25.0)),
            Align::Left,
            CREAM,
            "TAGGED",
        );
    }
    let lit = (p.hp / 100.0 * 16.0).ceil() as usize;
    for i in 0..16 {
        let x = px(154.0 + 9.5 * i as f32);
        let c = if i < lit { health } else { alpha(CREAM, 0.25) };
        ui.rect(Vec2::new(x, y - px(9.0)), Vec2::new(x + px(4.0).max(1.0), y + px(9.0)), c);
    }
    let low = p.air < 30.0;
    let dim = if sim.airless() || low { 1.0 } else { 0.62 };
    let pulse = if low && !settings.reduced_motion { 0.75 + 0.25 * (t * 3.0).sin() } else { 1.0 };
    let number = if low { alpha(AMBER, pulse) } else { alpha(CREAM, dim) };
    let label = alpha(CREAM, dim);
    let o = px(328.0);
    say(ui, fonts, FontId::Ui, 28.0 * s, 0.0, Vec2::new(o, base), Align::Left, label, "O");
    let sub = Vec2::new(o + fonts.width(FontId::Ui, 28.0 * s, 0.0, "O"), base + px(4.0));
    say(ui, fonts, FontId::Ui, settings.text(17.0) * s, 0.0, sub, Align::Left, label, "2");
    say(
        ui,
        fonts,
        FontId::Ui,
        30.0 * s,
        0.0,
        Vec2::new(px(368.0), base),
        Align::Left,
        number,
        &format!("{:.0}%", p.air),
    );
}

/// A soft shade behind words, so that they read on pale ground.
fn shade(ui: &mut Ui, a: Vec2, b: Vec2, s: f32) {
    for k in 0..6 {
        let g = Vec2::splat(4.0 * s * k as f32);
        ui.rect(a - g, b + g * Vec2::new(1.0, 0.8), [0.0, 0.0, 0.0, 0.075]);
    }
}

/// The dark round the two round fields of a deck viewer, where they overlap into one.
fn eyepieces(ui: &mut Ui, c: Vec2, w: f32, h: f32) {
    let (r, apart) = (h * 0.47, h * 0.27);
    let black = [0.004, 0.004, 0.005, 1.0];
    let edge = |y: f32| apart + (r * r - (y - c.y).powi(2)).max(0.0).sqrt();
    let step = 2.0;
    let mut y = 0.0;
    while y < h {
        let half = if (y - c.y).abs() < r { edge(y) } else { 0.0 };
        // Between the circles the notch at top and bottom is dark as well.
        let notch = apart - (r * r - (y - c.y).powi(2)).max(0.0).sqrt();
        ui.rect(Vec2::new(0.0, y), Vec2::new(c.x - half, y + step), black);
        ui.rect(Vec2::new(c.x + half, y), Vec2::new(w, y + step), black);
        if notch > 0.0 && half > 0.0 {
            ui.rect(Vec2::new(c.x - notch, y), Vec2::new(c.x + notch, y + step), black);
        }
        y += step;
    }
    for x in [-apart, apart] {
        for (k, a) in [(1.0, 0.5), (0.985, 0.3), (0.965, 0.15)] {
            let n = 96;
            let o = c + Vec2::X * x;
            let at = |i: usize| o + Vec2::from_angle(i as f32 / n as f32 * TAU) * r * k;
            // Only the outer side of each circle has an edge to soften.
            for i in 0..n {
                let (p, q) = (at(i), at(i + 1));
                if (p.x - c.x) * x > 0.0 {
                    ui.line(p, q, h * 0.02, [0.0, 0.0, 0.0, a]);
                }
            }
        }
    }
}

fn reticle(ui: &mut Ui, c: Vec2, s: f32, sim: &Sim) {
    let aim = sim.s.player.aim;
    ui.disc(c, 3.2 * s, [0.0, 0.0, 0.0, 0.4]);
    ui.disc(c, 2.0 * s, CREAM);
    if aim > 0.3 {
        for d in [Vec2::X, Vec2::NEG_X, Vec2::Y, Vec2::NEG_Y] {
            ui.line(c + d * 17.0 * s, c + d * 29.0 * s, (1.6 * s).max(1.0), alpha(CREAM, 0.45 * aim));
        }
    }
}

fn prompt(ui: &mut Ui, fonts: &mut Fonts, c: Vec2, s: f32, sim: &Sim, settings: &Settings, binds: &Binds) {
    let p = &sim.s.player;
    let struggle = sim.s.counts.get("struggle").copied().unwrap_or(0.0);
    let progress = sim.hold.1.max(p.tear).max(struggle);
    if progress > 0.0 {
        arc(ui, c, 26.0 * s, 1.0, 3.0 * s, alpha(CREAM, 0.18));
        arc(ui, c, 26.0 * s, progress.min(1.0), 3.5 * s, AMBER);
    }
    let words = if p.held { Some("Struggle free".to_string()) } else { sim.prompt() };
    let hold = p.held
        || matches!(sim.focus, Some(hc_sim::Focus::Tag))
        || matches!(&sim.focus, Some(hc_sim::Focus::Point(id)) if sim.level.point(id).is_some_and(|q| q.secs > 0.0));
    if hold && progress <= 0.0 {
        arc(ui, c, 26.0 * s, 1.0, 3.0 * s, alpha(CREAM, 0.3));
    }
    let Some(words) = words.filter(|w| !w.is_empty()) else { return };
    let key = format!("{}[{}]", if hold { "HOLD " } else { "" }, binds.name(Act::Use));
    let big = if settings.high_contrast { 1.2 } else { 1.0 };
    let px = settings.text(27.0 * big) * s;
    let gap = 14.0 * s;
    let kw = fonts.width(FontId::SignBold, px, s, &key);
    let total = kw + gap + fonts.width(FontId::Ui, px, 0.0, &words);
    let at = Vec2::new(c.x - total * 0.5, c.y + 92.0 * s).round();
    if settings.high_contrast {
        let (a, b) = (at + Vec2::new(-16.0 * s, -px), at + Vec2::new(total + 16.0 * s, px * 0.45));
        ui.rect(a, b, PANEL);
        ui.poly(&[a, Vec2::new(b.x, a.y), b, Vec2::new(a.x, b.y)], 2.0 * s, true, AMBER);
    } else {
        shade(ui, at + Vec2::new(-2.0 * s, -px * 0.75), at + Vec2::new(total + 2.0 * s, px * 0.2), s);
    }
    say(ui, fonts, FontId::SignBold, px, s, at, Align::Left, AMBER, &key);
    say(ui, fonts, FontId::Ui, px, 0.0, at + Vec2::new(kw + gap, 0.0), Align::Left, CREAM, &words);
}

fn subtitles(ui: &mut Ui, fonts: &mut Fonts, size: (u32, u32), sim: &Sim, settings: &Settings) {
    // Speech waits while the kit is open.
    if sim.s.kit_open {
        return;
    }
    let Some(line) = sim.s.talk.caption(&sim.content.lines) else { return };
    let (w, h) = (size.0 as f32, size.1 as f32);
    let s = h / 1080.0;
    let px = settings.text([26.0, 32.0, 41.0][settings.subtitle_size.min(2) as usize]) * s;
    let lines = wrap_chars(&line.text, 46);
    let step = px * 1.28;
    let first = h - 56.0 * s - step * (lines.len() - 1) as f32;
    let who = line.who.to_uppercase();
    let name = first - px * 1.2;
    let wide = lines.iter().map(|l| fonts.width(FontId::Ui, px, 0.0, l)).fold(160.0 * s, f32::max);
    if !settings.subtitle_plate {
        // Without the plate a soft dark cloud still keeps the words off whatever pale thing passes behind them.
        let (a, b) = (w * 0.5 - wide * 0.5, w * 0.5 + wide * 0.5);
        let (top, foot) = (name - px * 0.45, first + step * (lines.len() - 1) as f32 + px * 0.1);
        for k in 0..16 {
            let g = Vec2::new(3.2, 1.7) * (k as f32 * s);
            ui.rect(Vec2::new(a, top) - g, Vec2::new(b, foot) + g, [0.0, 0.0, 0.0, 0.042]);
        }
    } else {
        let half = wide * 0.5 + 22.0 * s;
        let a = Vec2::new(w * 0.5 - half, name - px * 0.95);
        ui.rect(a, Vec2::new(w * 0.5 + half, first + step * (lines.len() - 1) as f32 + px * 0.5), alpha(PANEL, 0.78));
    }
    say(ui, fonts, FontId::SignBold, px * 0.82, 2.0 * s, Vec2::new(w * 0.5, name), Align::Center, AMBER, &who);
    for (i, l) in lines.iter().enumerate() {
        say(ui, fonts, FontId::Ui, px, 0.0, Vec2::new(w * 0.5, first + step * i as f32), Align::Center, CREAM, l);
    }
}

fn draw_page(ui: &mut Ui, fonts: &mut Fonts, size: (u32, u32), page: &Page, settings: &Settings, binds: &Binds) {
    let (w, h) = (size.0 as f32, size.1 as f32);
    let s = h / 1080.0;
    let ink: Rgba = [0.12, 0.10, 0.08, 1.0];
    let lines: Vec<String> =
        page.text.iter().flat_map(|p| wrap_chars(p, 58).into_iter().chain([String::new()])).collect();
    // The sheet grows with the lettering, as far as the screen holds it.
    let room = 1040.0 / (250.0 + lines.len() as f32 * 29.0 * 1.35);
    let k = (settings.text(29.0) / 29.0).min(room).max(1.0);
    let sized = |base: f32| (base * k).max(settings.text(0.0)) * s;
    let px = sized(29.0);
    let tall = 250.0 * k * s + lines.len() as f32 * px * 1.35;
    let half = Vec2::new(430.0 * k * s, tall.max(560.0 * s) * 0.5);
    let mid = Vec2::new(w, h) * 0.5;
    let (a, b) = ((mid - half).round(), (mid + half).round());
    ui.rect(Vec2::ZERO, Vec2::new(w, h), [0.0, 0.0, 0.0, 0.6]);
    ui.rect(a, b, CREAM);
    ui.rect(a, Vec2::new(b.x, a.y + 14.0 * s), [0.42, 0.11, 0.10, 1.0]);
    let x = a.x + 56.0 * s;
    let mut y = a.y + 82.0 * s;
    ui.text(
        fonts,
        FontId::SignBold,
        sized(44.0),
        3.0 * s,
        Vec2::new(x, y),
        Align::Left,
        ink,
        &page.title.to_uppercase(),
    );
    y += 36.0 * k * s;
    ui.text(fonts, FontId::Ui, sized(22.0), 0.0, Vec2::new(x, y), Align::Left, alpha(ink, 0.7), &page.who);
    y += 22.0 * s;
    ui.rect(Vec2::new(x, y), Vec2::new(b.x - 56.0 * s, y + (2.0 * s).max(1.0)), alpha(ink, 0.5));
    y += 52.0 * k * s;
    for l in &lines {
        ui.text(fonts, FontId::Ui, px, 0.0, Vec2::new(x, y), Align::Left, ink, l);
        y += px * 1.35;
    }
    let close = format!("[{}]  Close", binds.name(Act::Use));
    let at = Vec2::new(b.x - 56.0 * s, b.y - 34.0 * s);
    ui.text(fonts, FontId::SignBold, sized(24.0), 2.0 * s, at, Align::Right, alpha(ink, 0.85), &close);
}
