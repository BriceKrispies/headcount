//! The window and everything that happens around the simulation: input, pace, menus, saves, sound.

use crate::sounds::{self, Sounds};
use crate::ui::binds::{Act, Held, Key};
use crate::ui::kit::{KitInput, Tab};
use crate::ui::menus::{Command, MenuInput, Menus};
use crate::ui::settings::{Settings, WindowMode, data_dir};
use crate::ui::store::{SaveId, Store};
use crate::view::View;
use anyhow::{Context, Result};
use glam::{Vec2, Vec3};
use hc_audio::{Audio, Volumes};
use hc_render::Gpu;
use hc_sim::{Event, Input, KitOp, Sim, State, chapters};
use std::collections::VecDeque;
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::thread::JoinHandle;
use web_time::Instant;
use wgpu::{CurrentSurfaceTexture as Got, PresentMode, Surface, SurfaceConfiguration, TextureFormat};
use winit::application::ApplicationHandler;
use winit::dpi::PhysicalSize;
use winit::event::{DeviceEvent, DeviceId, ElementState, MouseButton, MouseScrollDelta, WindowEvent};
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop};
use winit::keyboard::{KeyCode, PhysicalKey};
use winit::window::{CursorGrabMode, Fullscreen, Window, WindowId};

const TITLE_EYE: Vec3 = Vec3::new(1.6, 1.55, 6.4);
const TITLE_LOOK: Vec2 = Vec2::new(-1.02, -0.05);

struct Game {
    sim: Sim,
    /// Where the eye was one tick ago.
    eye: Vec3,
    checkpoint: String,
    /// The game as it was at the last checkpoint, or as it was begun or loaded.
    back: (State, String),
    /// Told of the death already.
    mourned: bool,
}

impl Game {
    fn new(sim: Sim) -> Game {
        let eye = sim.s.player.eye();
        let back = (sim.s.clone(), "Aboard".to_string());
        Game { sim, eye, checkpoint: "Aboard".into(), back, mourned: false }
    }
}

struct Open {
    window: Arc<Window>,
    surface: Surface<'static>,
    config: SurfaceConfiguration,
    view: View,
    title: Sim,
    grabbed: bool,
    /// Whether the mouse was last asked for; a browser may refuse it.
    #[cfg(target_arch = "wasm32")]
    wanted: bool,
    /// Whether a picture has been drawn yet.
    #[cfg(target_arch = "wasm32")]
    shown: bool,
    /// Window mode, size and pacing as last asked for.
    asked: Option<(WindowMode, [u32; 2], bool)>,
}

/// Hands that follow a script, to try the window without a person.
#[derive(Default)]
struct Script {
    lines: VecDeque<String>,
    until: f32,
    release: Vec<KeyCode>,
    let_go: bool,
    shot: Option<String>,
}

/// What must exist before the event loop starts: a browser hands out its graphics card only to code that can wait.
#[cfg(target_arch = "wasm32")]
pub struct Page {
    pub canvas: web_sys::HtmlCanvasElement,
    pub surface: Surface<'static>,
    pub gpu: Gpu,
}

struct App {
    #[cfg(target_arch = "wasm32")]
    page: Option<Page>,
    script: Option<Script>,
    assets: PathBuf,
    dir: PathBuf,
    settings: Settings,
    store: Store,
    open: Option<Open>,
    game: Option<Game>,
    menus: Menus,
    audio: Audio,
    sounds: Sounds,
    held: Held,
    menu_in: MenuInput,
    kit_in: KitInput,
    ops: Vec<KitOp>,
    turn: Vec2,
    focused: bool,
    last: Instant,
    owed: f32,
    time: f32,
    saving: Option<JoinHandle<()>>,
    /// Set where a save was written in vain; the player is told once for each.
    unsaved: Arc<std::sync::atomic::AtomicBool>,
    pace: crate::pace::Pace,
    /// The kit key is to be pressed for the player on the next tick.
    press_kit: bool,
    quit: bool,
    failed: Option<anyhow::Error>,
}

#[cfg(not(target_arch = "wasm32"))]
pub fn run(assets: &Path, script: Option<String>) -> Result<()> {
    let events = EventLoop::new()?;
    events.set_control_flow(ControlFlow::Poll);
    let mut app = App::new(assets, script);
    events.run_app(&mut app)?;
    app.settle_save();
    app.failed.map_or(Ok(()), Err)
}

/// Returns at once; the browser calls the game from then on.
#[cfg(target_arch = "wasm32")]
pub fn run(assets: &Path, page: Page) -> Result<()> {
    use winit::platform::web::EventLoopExtWebSys;
    let events = EventLoop::new()?;
    events.set_control_flow(ControlFlow::Wait);
    let mut app = App::new(assets, None);
    app.page = Some(page);
    events.spawn_app(app);
    Ok(())
}

impl App {
    fn new(assets: &Path, script: Option<String>) -> App {
        let dir = data_dir();
        let mut menus = Menus::new(assets);
        menus.open_title();
        let script = script.map(|s| Script { lines: s.lines().map(String::from).collect(), ..Default::default() });
        App {
            #[cfg(target_arch = "wasm32")]
            page: None,
            script,
            assets: assets.to_path_buf(),
            settings: Settings::load(&dir),
            store: Store::open(&dir),
            dir,
            open: None,
            game: None,
            menus,
            audio: Audio::new(assets),
            sounds: Sounds::new(),
            held: Held::default(),
            menu_in: MenuInput::default(),
            kit_in: KitInput::default(),
            ops: vec![],
            turn: Vec2::ZERO,
            focused: true,
            last: Instant::now(),
            owed: 0.0,
            time: 0.0,
            saving: None,
            unsaved: Default::default(),
            pace: Default::default(),
            press_kit: false,
            quit: false,
            failed: None,
        }
    }
}

/// Whether the browser currently gives the mouse to the game.
#[cfg(target_arch = "wasm32")]
fn mouse_is_held() -> bool {
    web_sys::window().and_then(|w| w.document()).is_some_and(|d| d.pointer_lock_element().is_some())
}

fn fullscreen(m: WindowMode, window: &Window) -> Option<Fullscreen> {
    match m {
        WindowMode::Windowed => None,
        WindowMode::Borderless => Some(Fullscreen::Borderless(None)),
        WindowMode::Fullscreen => window
            .current_monitor()
            .and_then(|m| {
                let size = m.size();
                m.video_modes().filter(|v| v.size() == size).max_by_key(|v| v.refresh_rate_millihertz())
            })
            .map(Fullscreen::Exclusive)
            .or(Some(Fullscreen::Borderless(None))),
    }
}

fn present_mode(vsync: bool, has: &[PresentMode]) -> PresentMode {
    let want: &[PresentMode] =
        if vsync { &[PresentMode::Fifo] } else { &[PresentMode::Immediate, PresentMode::Mailbox] };
    want.iter().copied().find(|m| has.contains(m)).unwrap_or(PresentMode::Fifo)
}

impl Open {
    #[cfg(target_arch = "wasm32")]
    fn new(events: &ActiveEventLoop, assets: &Path, s: &Settings, page: Page) -> Result<Open> {
        use winit::platform::web::WindowAttributesExtWebSys;
        let attr = Window::default_attributes().with_canvas(Some(page.canvas));
        Open::with(Arc::new(events.create_window(attr)?), page.surface, page.gpu, assets, s)
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn new(events: &ActiveEventLoop, assets: &Path, s: &Settings, active: bool) -> Result<Open> {
        let [w, h] = if s.resolution[0] >= 640 && s.resolution[1] >= 360 { s.resolution } else { [1600, 900] };
        let attr = Window::default_attributes()
            .with_active(active)
            .with_title("HEADCOUNT")
            .with_inner_size(PhysicalSize::new(w, h));
        let icon = image::load_from_memory(include_bytes!("../../../assets_src/icon/icon.png"))?.into_rgba8();
        let (iw, ih) = icon.dimensions();
        let attr = attr.with_window_icon(winit::window::Icon::from_rgba(icon.into_raw(), iw, ih).ok());
        let window = Arc::new(events.create_window(attr)?);
        window.set_fullscreen(fullscreen(s.window, &window));
        let instance = Gpu::instance();
        let surface = instance.create_surface(window.clone())?;
        let gpu = Gpu::new(instance, Some(&surface))?;
        Open::with(window, surface, gpu, assets, s)
    }

    fn with(window: Arc<Window>, surface: Surface<'static>, gpu: Gpu, assets: &Path, s: &Settings) -> Result<Open> {
        let caps = surface.get_capabilities(&gpu.adapter);
        // The renderer encodes its own output.
        let format = [TextureFormat::Bgra8Unorm, TextureFormat::Rgba8Unorm]
            .into_iter()
            .find(|f| caps.formats.contains(f))
            .context("the screen takes none of the picture formats this game makes")?;
        let size = window.inner_size();
        let mut config = surface
            .get_default_config(&gpu.adapter, size.width.max(1), size.height.max(1))
            .context("no way to draw to this window")?;
        config.format = format;
        config.view_formats = vec![];
        config.present_mode = present_mode(s.vsync, &caps.present_modes);
        config.desired_maximum_frame_latency = 1;
        surface.configure(&gpu.device, &config);
        let view = View::new(assets, gpu, s, format)?;
        let mut title = Sim::new_game(view.content.clone(), "ch1");
        title.s.player.weapon = None;
        Ok(Open {
            window,
            surface,
            config,
            view,
            title,
            grabbed: false,
            #[cfg(target_arch = "wasm32")]
            wanted: false,
            #[cfg(target_arch = "wasm32")]
            shown: false,
            asked: Some((s.window, s.resolution, s.vsync)),
        })
    }

    fn resize(&mut self, w: u32, h: u32) {
        if w > 0 && h > 0 && (w, h) != (self.config.width, self.config.height) {
            (self.config.width, self.config.height) = (w, h);
            self.surface.configure(&self.view.renderer.gpu.device, &self.config);
        }
    }

    /// True when the browser has taken the mouse back, as it does on Escape without telling the game of the key.
    #[cfg(target_arch = "wasm32")]
    fn grab(&mut self, on: bool, click: bool) -> bool {
        let held = mouse_is_held();
        if on && self.grabbed && !held {
            (self.grabbed, self.wanted) = (false, false);
            return true;
        }
        if on && !held && (!self.wanted || click) {
            let _ = self.window.set_cursor_grab(CursorGrabMode::Locked);
        } else if !on && held {
            let _ = self.window.set_cursor_grab(CursorGrabMode::None);
        }
        if self.wanted != on {
            self.window.set_cursor_visible(!on);
        }
        (self.wanted, self.grabbed) = (on, held && on);
        false
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn grab(&mut self, on: bool, _click: bool) -> bool {
        if self.grabbed != on {
            self.grabbed = on;
            let w = &self.window;
            let r = if on {
                w.set_cursor_grab(CursorGrabMode::Locked).or_else(|_| w.set_cursor_grab(CursorGrabMode::Confined))
            } else {
                w.set_cursor_grab(CursorGrabMode::None)
            };
            if let Err(e) = r {
                log::warn!("cursor: {e}");
            }
            w.set_cursor_visible(!on);
        }
        false
    }

    fn apply(&mut self, s: &Settings) {
        self.view.renderer.quality = s.quality;
        let ask = Some((s.window, s.resolution, s.vsync));
        if std::mem::replace(&mut self.asked, ask) == ask {
            return;
        }
        let gpu = &self.view.renderer.gpu;
        self.config.present_mode = present_mode(s.vsync, &self.surface.get_capabilities(&gpu.adapter).present_modes);
        self.surface.configure(&gpu.device, &self.config);
        self.window.set_fullscreen(fullscreen(s.window, &self.window));
        if cfg!(not(target_arch = "wasm32")) && s.window == WindowMode::Windowed && s.resolution[0] >= 640 {
            let _ = self.window.request_inner_size(PhysicalSize::new(s.resolution[0], s.resolution[1]));
        }
    }
}

impl App {
    fn volumes(&self) -> Volumes {
        let s = &self.settings;
        Volumes {
            master: s.master,
            machines: s.machines,
            voices: s.voices,
            ambience: s.ambience,
            interface: s.interface,
        }
    }

    fn settle_save(&mut self) {
        if let Some(t) = self.saving.take() {
            let _ = t.join();
        }
    }

    /// Writing happens beside the game, one save after the other.
    fn autosave(&mut self) {
        self.settle_save();
        let Some(g) = &self.game else { return };
        let (store, state, chapter, name) =
            (self.store.clone(), g.sim.s.clone(), g.sim.level.chapter, g.checkpoint.clone());
        let unsaved = self.unsaved.clone();
        let write = move || {
            if let Err(e) = store.autosave(chapter, &name, &state) {
                log::error!("autosave: {e:#}");
                unsaved.store(true, std::sync::atomic::Ordering::Relaxed);
            }
        };
        if cfg!(target_arch = "wasm32") {
            write();
        } else {
            self.saving = Some(std::thread::spawn(write));
        }
    }

    /// The graphics device is gone: put the game in an autosave slot, or the checkpoint if this moment cannot be
    /// saved, and say what became of it.
    fn rescue(&mut self) -> &'static str {
        self.settle_save();
        let Some(g) = &self.game else { return "No game was in progress." };
        let (state, name) = if g.sim.can_save() { (&g.sim.s, &g.checkpoint) } else { (&g.back.0, &g.back.1) };
        match self.store.autosave(g.sim.level.chapter, name, state) {
            Ok(_) => "Your game has been saved: start again and choose Continue.",
            Err(e) => {
                log::error!("autosave: {e:#}");
                "Your game could not be saved now; the last checkpoint is still there."
            }
        }
    }

    fn begin(&mut self, sim: Sim, name: Option<String>) {
        let mut g = Game::new(sim);
        if let Some(n) = name {
            g.checkpoint = n.clone();
            g.back.1 = n;
        }
        self.game = Some(g);
        self.menus.close();
        self.held.reset();
        self.sounds.reset();
        self.audio.stop_all();
        (self.turn, self.owed) = (Vec2::ZERO, 0.0);
        if let Some(o) = &mut self.open {
            o.view.hud.clear();
            o.view.stage.cut();
        }
    }

    fn load(&mut self, id: SaveId) {
        self.settle_save();
        let Some(o) = &self.open else { return };
        let name = self.store.list().into_iter().find(|s| s.id == id).map(|s| s.meta.checkpoint);
        match self.store.load(id) {
            Ok(s) if o.view.content.levels.contains_key(&s.level) => {
                let sim = Sim::load(o.view.content.clone(), s);
                self.begin(sim, name);
            }
            Ok(s) => self.refuse(&format!("That save is from an unknown part of the ship, '{}'.", s.level)),
            Err(e) => {
                log::error!("load: {e:#}");
                self.refuse("That save cannot be read.");
            }
        }
    }

    /// A command that came to nothing: back to where it was given, with the reason.
    fn refuse(&mut self, why: &str) {
        match &self.game {
            None => self.menus.open_title(),
            Some(g) if g.sim.s.dead.is_some() => self.menus.open_death(g.sim.s.dead.as_deref().unwrap_or_default()),
            Some(g) => self.menus.open_pause(&g.sim),
        }
        self.menus.say(why);
    }

    fn command(&mut self, c: Command) {
        let Some(o) = &mut self.open else { return };
        let content = o.view.content.clone();
        match c {
            Command::NewGame => {
                let mut sim = Sim::new_game(content, "ch1");
                let first = std::mem::take(&mut sim.events);
                self.begin(sim, None);
                self.heed(&first);
            }
            Command::Chapter(n) => {
                let Some(level) = chapters::ORDER.get((n as usize).wrapping_sub(1)) else { return };
                let mut sim = Sim::new_game(content, level);
                chapters::equip_for(&mut sim);
                self.begin(sim, None);
            }
            Command::Continue => {
                self.settle_save();
                match self.store.latest() {
                    Some(s) => self.load(s.id),
                    None => self.refuse("There is no save that can be read."),
                }
            }
            Command::Restart => {
                // From memory: this run's own checkpoint, whatever lies on the disk.
                if let Some((s, name)) = self.game.as_ref().map(|g| g.back.clone()) {
                    let mut sim = Sim::load(content, s);
                    // Another try is not made with what a bad one left over.
                    let p = &mut sim.s.player;
                    (p.hp, p.air) = (p.hp.max(60.0), p.air.max(60.0));
                    self.begin(sim, Some(name));
                }
            }
            Command::Load(id) => self.load(id),
            Command::Save => {
                self.settle_save();
                if let Some(g) = &self.game {
                    match self.store.save_manual(g.sim.level.chapter, &g.checkpoint, &g.sim.s) {
                        Ok(_) => self.menus.say("Saved."),
                        Err(e) => {
                            log::error!("save: {e:#}");
                            self.menus.say("The game could not be saved. Is the disk full, or the folder locked?");
                        }
                    }
                }
            }
            Command::Resume => {
                self.menus.close();
                self.held.clear();
            }
            Command::ToTitle => {
                self.game = None;
                self.sounds.reset();
                self.audio.stop_all();
                o.view.hud.clear();
                o.view.stage.cut();
                self.menus.open_title();
            }
            Command::Quit => self.quit = true,
            Command::SettingsChanged => {
                o.apply(&self.settings);
                if let Err(e) = self.settings.save(&self.dir) {
                    log::error!("settings: {e:#}");
                    self.menus.say("These settings could not be kept. They last until you leave.");
                }
            }
            Command::Play(id) => sounds::ui(&mut self.audio, &id),
        }
    }

    /// What the simulation reports that concerns saves and menus.
    fn heed(&mut self, events: &[Event]) {
        for e in events {
            match e {
                Event::Checkpoint(name) => {
                    if let Some(g) = &mut self.game {
                        g.checkpoint = if name == "start" { g.sim.level.title.clone() } else { name.clone() };
                        g.back = (g.sim.s.clone(), g.checkpoint.clone());
                    }
                    self.autosave();
                }
                Event::Ended => {
                    if let Err(e) = self.store.mark_completed() {
                        log::error!("{e:#}");
                    }
                    self.menus.open_credits();
                }
                _ => {}
            }
        }
    }

    fn frame(&mut self) -> Result<()> {
        if let Some(why) = self.open.as_ref().and_then(|o| o.view.renderer.gpu.failure()) {
            let why = why.to_string();
            let kept = self.rescue();
            anyhow::bail!("The graphics device stopped working. {kept}\n\n{why}");
        }
        let now = Instant::now();
        let dt = (now - self.last).as_secs_f32().min(0.1);
        self.last = now;
        let shown = self.menus.is_open() && self.game.is_some();
        // The numbers on the pause screen are those of the game, not of the pause.
        let dt = if shown { dt } else { self.pace.even(dt) };
        if let Some(o) = &mut self.open {
            let size = (o.config.width, o.config.height);
            if !shown && self.focused {
                self.pace.judge(size);
            }
            let k = if self.settings.adapt { self.pace.scale } else { 1.0 };
            o.view.renderer.quality.scale = self.settings.quality.scale * k;
        }
        if shown && self.menus.whereabouts.is_empty() {
            self.menus.whereabouts = self.whereabouts();
        } else if !shown {
            self.menus.whereabouts.clear();
        }
        self.time += dt;
        self.hands()?;
        let playing = self.game.is_some() && !self.menus.is_open();
        let b = self.settings.binds.clone();
        let mut events = vec![];

        if playing {
            let reading = self.open.as_ref().is_some_and(|o| o.view.hud.reading());
            let kit_open = self.game.as_ref().is_some_and(|g| g.sim.s.kit_open);
            if self.held.pressed(&b, Act::Pause) {
                if reading {
                    self.close_page();
                } else if kit_open {
                    self.press_kit = true;
                } else if let Some(g) = &self.game {
                    self.menus.open_pause(&g.sim);
                    self.held.clear();
                    // The press that opens the menu is not also a press in it.
                    self.menu_in = MenuInput { mouse: self.menu_in.mouse, ..Default::default() };
                }
            } else if reading {
                if self.held.pressed(&b, Act::Use) || self.held.pressed(&b, Act::Fire) {
                    self.close_page();
                }
                self.held.clear();
            } else {
                events = self.play(dt, kit_open);
            }
        }
        self.heed(&events);

        let volumes = self.volumes();
        let Some(o) = &mut self.open else { return Ok(()) };
        let size = (o.config.width, o.config.height);
        let menu = self.menus.is_open();
        self.kit_in.dt = dt;
        self.menu_in.dt = dt;
        let mut scene = if let Some(g) = &mut self.game {
            let now = g.sim.s.player.eye();
            o.view.light(&g.sim);
            o.view.events(&events, &g.sim, &self.settings, self.time);
            let k = (self.owed / hc_sim::DT).clamp(0.0, 1.0);
            let eye = if (now - g.eye).length() > 0.7 { now } else { g.eye.lerp(now, k) };
            let p = &g.sim.s.player;
            if o.view.hud.reading() {
                self.turn = Vec2::ZERO;
            }
            let free = !g.sim.s.kit_open && !p.held;
            let ahead = if free { self.turn } else { Vec2::ZERO };
            let look = Vec2::new(p.yaw + ahead.x, (p.pitch + ahead.y).clamp(-1.5, 1.5));
            let still = menu || o.view.hud.reading();
            let step = if still { 0.0 } else { dt };
            let input = KitInput { dt: step, ..self.kit_in.clone() };
            let (scene, ops) = o.view.game(&g.sim, eye, look, &self.settings, &input, size, self.time);
            if !still {
                self.ops.extend(ops);
            }
            if let Some(id) = o.view.kit.take_play() {
                sounds::ui(&mut self.audio, &id);
            }
            if still {
                self.audio.update(dt);
            } else {
                self.sounds.frame(&mut self.audio, &g.sim, &events, eye, scene.camera.forward, dt, &volumes);
            }
            if g.sim.s.dead.is_some() && !g.mourned && !menu {
                g.mourned = true;
                self.menus.open_death(g.sim.s.dead.as_deref().unwrap_or_default());
                self.menu_in = MenuInput { mouse: self.menu_in.mouse, ..Default::default() };
            }
            scene
        } else {
            // Behind the title the case goes round, and she waits for it.
            self.owed = (self.owed + dt).min(0.1);
            let mut events = vec![];
            while self.owed >= hc_sim::DT {
                self.owed -= hc_sim::DT;
                o.title.step(&Input::default());
                events.append(&mut o.title.events);
            }
            o.view.light(&o.title);
            o.view.stage.dim = 0.0;
            let scene = o.view.world(&o.title, TITLE_EYE, TITLE_LOOK, &self.settings, dt);
            self.sounds.frame(&mut self.audio, &o.title, &events, TITLE_EYE, scene.camera.forward, dt, &volumes);
            scene
        };
        let commands =
            self.menus.frame(&mut scene.ui, &mut o.view.fonts, size, &self.menu_in, &mut self.settings, &self.store);
        for c in &commands {
            sounds::ui(&mut self.audio, if matches!(c, Command::Resume) { "close" } else { "tick" });
        }

        let kit = self.game.as_ref().is_some_and(|g| g.sim.s.kit_open);
        let click = self.menu_in.clicked;
        let want = self.script.is_none() && self.game.is_some() && self.focused && !self.menus.is_open() && !kit;
        if o.grab(want, click)
            && let Some(g) = &self.game
        {
            self.menus.open_pause(&g.sim);
            self.held.clear();
        }
        if let Some(file) = self.script.as_mut().and_then(|h| h.shot.take()) {
            let px = o.view.renderer.picture(&scene, &mut o.view.fonts, size, 1)?;
            image::save_buffer(file, &px, size.0, size.1, image::ColorType::Rgba8)?;
        }
        let tex = match o.surface.get_current_texture() {
            Got::Success(t) | Got::Suboptimal(t) => Some(t),
            Got::Outdated => {
                o.surface.configure(&o.view.renderer.gpu.device, &o.config);
                None
            }
            Got::Lost => {
                // The old surface is dropped before the new one is configured; a window takes only one at a time.
                match o.view.renderer.gpu.instance.create_surface(o.window.clone()) {
                    Ok(s) => {
                        o.surface = s;
                        o.surface.configure(&o.view.renderer.gpu.device, &o.config);
                    }
                    Err(e) => log::warn!("surface: {e}"),
                }
                None
            }
            _ => None,
        };
        if let Some(t) = tex {
            // wgpu can still panic on a device that dies in the middle of a frame: catch that and save.
            let drawn = catch_unwind(AssertUnwindSafe(|| {
                o.view.renderer.render(&scene, &mut o.view.fonts, &t.texture.create_view(&Default::default()), size);
                o.window.pre_present_notify();
                o.view.renderer.gpu.queue.present(t);
            }));
            #[cfg(target_arch = "wasm32")]
            if !std::mem::replace(&mut o.shown, true) {
                crate::web::ready();
            }
            if drawn.is_err() {
                // The panic hook has already shown what happened.
                log::error!("{}", self.rescue());
                self.quit = true;
                return Ok(());
            }
        } else {
            // Nothing to show, as when minimised: do not spin.
            #[cfg(not(target_arch = "wasm32"))]
            std::thread::sleep(std::time::Duration::from_millis(15));
        }
        self.menu_in = MenuInput { mouse: self.menu_in.mouse, down: self.menu_in.down, ..Default::default() };
        self.kit_in = KitInput {
            mouse: self.kit_in.mouse,
            down: self.kit_in.down,
            shift: self.kit_in.shift,
            ..Default::default()
        };
        for c in commands {
            self.command(c);
        }
        Ok(())
    }

    fn close_page(&mut self) {
        if let Some(o) = &mut self.open {
            o.view.hud.close_page();
        }
        self.held.clear();
    }

    /// Run the ticks that are due.
    fn play(&mut self, dt: f32, kit_open: bool) -> Vec<Event> {
        let b = self.settings.binds.clone();
        let plan = self.held.pressed(&b, Act::Plan);
        if !kit_open && (plan || self.held.down(&b, Act::Kit)) {
            if let Some(o) = &mut self.open {
                o.view.kit.open(if plan { Tab::Plan } else { Tab::Inventory });
            }
        }
        self.press_kit |= plan && !kit_open;
        let mut events = vec![];
        self.owed += dt;
        let Some(g) = &mut self.game else { return events };
        let mut n = 0;
        while self.owed >= hc_sim::DT {
            self.owed -= hc_sim::DT;
            n += 1;
            if n > 6 {
                // Too slow to keep up: let the game slow down rather than spiral.
                self.owed = 0.0;
                break;
            }
            let turn = std::mem::take(&mut self.turn);
            let mut i = self.held.input(&self.settings, turn.into());
            if std::mem::take(&mut self.press_kit) {
                i.kit = true;
            }
            i.ops = std::mem::take(&mut self.ops);
            g.eye = g.sim.s.player.eye();
            g.sim.step(&i);
            events.append(&mut g.sim.events);
            if self.unsaved.swap(false, std::sync::atomic::Ordering::Relaxed) {
                events.push(Event::Cue("unsaved".into()));
            }
        }
        events
    }
}

/// What the hands do, whether a person's or a script's.
impl App {
    fn key(&mut self, c: KeyCode, on: bool) {
        if on {
            self.menu_in.keys.push(c);
            // In the kit the keys for use, tool and reload do the same work wherever they were moved.
            let same = [(Act::Use, KeyCode::KeyE), (Act::Tool, KeyCode::KeyF), (Act::Reload, KeyCode::KeyR)];
            let moved = same.iter().find(|(a, _)| self.settings.binds.key(*a) == Key::Code(c)).map(|m| m.1);
            self.kit_in.keys.push(moved.unwrap_or(c));
        }
        if matches!(c, KeyCode::ShiftLeft | KeyCode::ShiftRight) {
            self.kit_in.shift = on;
        }
        if !on || !self.menus.is_open() {
            self.held.key(c, on);
        }
    }

    fn button(&mut self, button: MouseButton, on: bool) {
        if button == MouseButton::Left {
            (self.menu_in.down, self.kit_in.down) = (on, on);
            self.menu_in.clicked |= on;
            self.kit_in.clicked |= on;
        }
        if button == MouseButton::Right {
            self.kit_in.right_clicked |= on;
        }
        if on {
            self.menu_in.buttons.push(button);
        }
        let kit = self.game.as_ref().is_some_and(|g| g.sim.s.kit_open);
        if !on || !self.menus.is_open() && !kit {
            self.held.mouse(button, on);
        }
    }

    fn point(&mut self, at: Vec2) {
        (self.menu_in.mouse, self.kit_in.mouse) = (at, at);
    }

    fn moved(&mut self, x: f32, y: f32) {
        // Slower while aiming, in step with the narrower view.
        let aim = self.game.as_ref().map_or(0.0, |g| g.sim.s.player.aim);
        self.turn += Vec2::from(Held::mouse_turn(x, y, &self.settings)) * (1.0 - 0.3 * aim);
    }

    /// What to read out when something is wrong: the version, the place, what happened last, and how it runs.
    fn whereabouts(&self) -> Vec<String> {
        let (Some(g), Some(o)) = (&self.game, &self.open) else { return vec![] };
        let (sim, p) = (&g.sim, &g.sim.s.player);
        let room = sim.level.room_at(p.pos + Vec3::Y).map_or("outside", |r| r.id.as_str());
        let secs = sim.s.tick / 60;
        let mut last: Vec<_> = sim.s.flags.iter().map(|(name, at)| (*at, name.as_str())).collect();
        last.sort();
        let last: Vec<_> = last.iter().rev().take(4).map(|f| f.1).collect();
        let weapon = p.weapon.map_or("none".into(), |w| format!("{w:?}"));
        let (fps, worst) = self.pace.told();
        let (w, h) = (o.config.width, o.config.height);
        let k = o.view.renderer.quality.scale;
        let i = o.view.renderer.gpu.adapter.get_info();
        let card = i.name;
        vec![
            format!(
                "HEADCOUNT {}  {}",
                env!("CARGO_PKG_VERSION"),
                if cfg!(target_arch = "wasm32") { "web" } else { "desktop" }
            ),
            format!(
                "{} / {room}   {:.1} {:.1} {:.1}   facing {:.0} {:.0}",
                sim.s.level,
                p.pos.x,
                p.pos.y,
                p.pos.z,
                p.yaw.to_degrees().rem_euclid(360.0),
                p.pitch.to_degrees()
            ),
            format!("{}:{:02} in   checkpoint {}   in hand {weapon}", secs / 60, secs % 60, g.checkpoint),
            format!("last {}", last.join(", ")),
            format!("{fps:.0} fps   longest frame {worst:.0} ms   {w}x{h} drawn at {:.0}%", k * 100.0),
            if card.is_empty() { "graphics card not named by the browser".into() } else { card },
        ]
    }

    /// One line on what is going on.
    fn report(&self) -> String {
        let game = self.game.as_ref().map_or("no game".to_string(), |g| {
            let p = &g.sim.s.player;
            format!(
                "{} at {:.2},{:.2} yaw {:.2} health {:.0} weapon {:?} kit {} checkpoint '{}' task '{}'",
                g.sim.s.level,
                p.pos.x,
                p.pos.z,
                p.yaw,
                p.hp,
                p.weapon,
                g.sim.s.kit_open,
                g.checkpoint,
                g.sim.s.task.text
            )
        });
        let page = self.open.as_ref().is_some_and(|o| o.view.hud.reading());
        format!("menu {} page {page} saves {} {game}", self.menus.is_open(), self.store.list().len())
    }

    /// Carry out what a script asks for up to its next wait. The commands: `wait s`, `tap Key`, `down Key`, `up Key`,
    /// `click x y`, `fire`, `turn x y` (mouse counts), `shot file.png`, `say words`, `quit`.
    fn hands(&mut self) -> Result<()> {
        let Some(h) = &mut self.script else { return Ok(()) };
        for c in std::mem::take(&mut h.release) {
            self.key(c, false);
        }
        if std::mem::take(&mut self.script.as_mut().unwrap().let_go) {
            self.button(MouseButton::Left, false);
        }
        while let Some(h) = &mut self.script {
            if self.time < h.until {
                break;
            }
            let Some(line) = h.lines.pop_front() else {
                self.quit = true;
                break;
            };
            let words: Vec<&str> = line.split_whitespace().collect();
            let num = |i: usize| -> Result<f32> { Ok(words.get(i).context("a number is missing")?.parse()?) };
            let code = || -> Result<KeyCode> {
                Ok(serde_json::from_value(serde_json::Value::String(words.get(1).context("which key?")?.to_string()))?)
            };
            match words.first().copied().unwrap_or("") {
                "wait" => h.until = self.time + num(1)?,
                "tap" => {
                    let c = code()?;
                    h.release.push(c);
                    h.until = self.time + 0.12;
                    self.key(c, true);
                }
                "down" => self.key(code()?, true),
                "up" => self.key(code()?, false),
                "click" | "fire" => {
                    if words[0] == "click" {
                        self.point(Vec2::new(num(1)?, num(2)?));
                    }
                    let h = self.script.as_mut().unwrap();
                    (h.let_go, h.until) = (true, self.time + 0.12);
                    self.button(MouseButton::Left, true);
                }
                "turn" => self.moved(num(1)?, num(2)?),
                "shot" => h.shot = words.get(1).map(|w| w.to_string()),
                "say" => println!("{}: {}", words[1..].join(" "), self.report()),
                "quit" => self.quit = true,
                "" => {}
                w => anyhow::bail!("the script says '{w}'"),
            }
            if self.script.as_ref().is_some_and(|h| h.shot.is_some()) {
                break;
            }
        }
        Ok(())
    }
}

impl ApplicationHandler for App {
    fn resumed(&mut self, events: &ActiveEventLoop) {
        if self.open.is_some() {
            return;
        }
        #[cfg(target_arch = "wasm32")]
        let opened = match self.page.take() {
            Some(p) => Open::new(events, &self.assets, &self.settings, p),
            None => return,
        };
        #[cfg(not(target_arch = "wasm32"))]
        let opened = Open::new(events, &self.assets, &self.settings, self.script.is_none());
        match opened {
            Ok(o) => {
                self.open = Some(o);
                self.last = Instant::now();
            }
            Err(e) => {
                crate::stopped(&e);
                self.failed = Some(e);
                events.exit();
            }
        }
    }

    fn window_event(&mut self, events: &ActiveEventLoop, _: WindowId, e: WindowEvent) {
        match e {
            WindowEvent::CloseRequested => events.exit(),
            WindowEvent::Resized(s) => {
                if let Some(o) = &mut self.open {
                    o.resize(s.width, s.height);
                }
            }
            // A script neither has nor needs the person's attention, and leaves their mouse alone.
            WindowEvent::Focused(_) | WindowEvent::MouseInput { .. } | WindowEvent::CursorMoved { .. }
                if self.script.is_some() => {}
            WindowEvent::Focused(on) => {
                self.focused = on;
                if !on {
                    self.held.clear();
                    (self.menu_in.down, self.kit_in.down) = (false, false);
                    if let Some(g) = self.game.as_ref().filter(|_| !self.menus.is_open()) {
                        self.menus.open_pause(&g.sim);
                    }
                }
            }
            WindowEvent::KeyboardInput { event, .. } => {
                if let (PhysicalKey::Code(c), false) = (event.physical_key, event.repeat) {
                    self.key(c, event.state == ElementState::Pressed);
                }
            }
            WindowEvent::MouseInput { state, button, .. } => {
                self.button(button, state == ElementState::Pressed);
            }
            WindowEvent::CursorMoved { position, .. } => {
                self.point(Vec2::new(position.x as f32, position.y as f32));
            }
            WindowEvent::MouseWheel { delta, .. } => {
                let n = match delta {
                    MouseScrollDelta::LineDelta(_, y) => y,
                    MouseScrollDelta::PixelDelta(p) => p.y as f32 / 60.0,
                };
                self.menu_in.wheel += n;
                self.kit_in.wheel += n;
            }
            WindowEvent::RedrawRequested => {
                if let Err(e) = self.frame() {
                    crate::stopped(&e);
                    self.failed = Some(e);
                    events.exit();
                }
                if self.quit {
                    // Leaving means going back to the page it was started from.
                    #[cfg(target_arch = "wasm32")]
                    if let Some(w) = web_sys::window() {
                        let _ = w.location().reload();
                    }
                    events.exit();
                }
            }
            _ => {}
        }
    }

    fn device_event(&mut self, _: &ActiveEventLoop, _: DeviceId, e: DeviceEvent) {
        if let DeviceEvent::MouseMotion { delta } = e {
            if self.open.as_ref().is_some_and(|o| o.grabbed) {
                self.moved(delta.0 as f32, delta.1 as f32);
            }
        }
    }

    fn about_to_wait(&mut self, _: &ActiveEventLoop) {
        if let Some(o) = &self.open {
            o.window.request_redraw();
        }
    }
}
