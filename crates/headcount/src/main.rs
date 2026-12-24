#![cfg_attr(target_arch = "wasm32", allow(dead_code))]
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
mod app;
mod bake;
#[cfg(not(target_arch = "wasm32"))]
mod dev;
#[cfg(not(target_arch = "wasm32"))]
mod drive;
mod pace;
mod shell;
mod show;
mod sounds;
mod stage;
mod ui;
mod view;
#[cfg(target_arch = "wasm32")]
mod web;

#[cfg(not(target_arch = "wasm32"))]
use std::path::PathBuf;

#[cfg(not(target_arch = "wasm32"))]
/// The assets lie beside the program, or in the directory it is run from.
fn assets() -> PathBuf {
    let beside = std::env::current_exe().ok().and_then(|p| Some(p.parent()?.join("assets"))).filter(|p| p.is_dir());
    beside.unwrap_or_else(|| "assets".into())
}

/// Tell whoever started the game from its icon why it stopped.
#[cfg(windows)]
fn tell(text: &str) {
    #[link(name = "user32")]
    unsafe extern "system" {
        fn MessageBoxW(owner: *const u8, text: *const u16, title: *const u16, kind: u32) -> i32;
    }
    let wide = |s: &str| s.encode_utf16().chain([0]).collect::<Vec<u16>>();
    let (text, title) = (wide(text), wide("HEADCOUNT"));
    // SAFETY: both strings end in a zero and outlive the call; a null owner is allowed.
    unsafe { MessageBoxW(std::ptr::null(), text.as_ptr(), title.as_ptr(), 0x10) };
}

#[cfg(not(any(windows, target_arch = "wasm32")))]
fn tell(text: &str) {
    eprintln!("{text}");
}

#[cfg(not(target_arch = "wasm32"))]
fn play() -> anyhow::Result<()> {
    let log = ui::settings::data_dir().join("headcount.log");
    let old = std::panic::take_hook();
    let shown = log.clone();
    std::panic::set_hook(Box::new(move |p| {
        log::error!("{p}");
        old(p);
        tell(&format!("The game has stopped because of a fault.\n\n{p}\n\nMore is in {}", shown.display()));
    }));
    let r = app::run(&assets(), None);
    if let Err(e) = &r {
        log::error!("{e:#}");
        tell(&format!("The game cannot go on.\n\n{e:#}\n\nMore is in {}", log.display()));
    }
    r
}

/// Told why the game cannot go on. On the desktop `play` shows it.
#[cfg(not(target_arch = "wasm32"))]
pub fn stopped(_: &anyhow::Error) {}
#[cfg(target_arch = "wasm32")]
pub use web::stopped;

/// The page calls `web::play` once its data has arrived.
#[cfg(target_arch = "wasm32")]
fn main() {}

#[cfg(not(target_arch = "wasm32"))]
fn main() -> anyhow::Result<()> {
    let playing = std::env::args().len() < 2;
    let mut logger = env_logger::Builder::from_env(env_logger::Env::default().default_filter_or(
        "info,wgpu_core=warn,wgpu_hal=warn,naga=warn,symphonia_format_ogg=warn,symphonia_core=warn",
    ));
    // Started from its icon there is no console to write to.
    if playing {
        let dir = ui::settings::data_dir();
        let _ = std::fs::create_dir_all(&dir);
        if let Ok(f) = std::fs::File::create(dir.join("headcount.log")) {
            logger.target(env_logger::Target::Pipe(Box::new(f)));
        }
    }
    logger.init();
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args.first().map(String::as_str) {
        Some("pack") => dev::pack(&assets(), args.get(1).map_or("pack.bin", String::as_str)),
        Some("bake") => dev::bake_level(&args[1..]),
        Some("play") => drive::play(&args[1..]),
        Some("record") => dev::record(&args[1..]),
        Some("score") => dev::score(&args[1..]),
        Some("hands") => {
            let file = args.get(1).ok_or_else(|| anyhow::anyhow!("hands <script>"))?;
            app::run(&assets(), Some(std::fs::read_to_string(file)?))
        }
        Some("bench") => dev::bench(&args[1..]),
        Some("look") => dev::look(&args[1..]),
        Some("snap") => dev::snap(&args[1..]),
        Some("pages") => dev::pages(&args[1..]),
        Some(other) => anyhow::bail!("no such command: {other}"),
        None => play(),
    }
}
