//! The game in a web page: called by `web/index.html` once the data pack has arrived.

use crate::app::{Page, run};
use anyhow::{Context, Result};
use hc_render::Gpu;
use wasm_bindgen::prelude::*;

#[wasm_bindgen]
extern "C" {
    /// The page's own way to say that the game has stopped.
    #[wasm_bindgen(js_namespace = globalThis, js_name = headcountStopped)]
    fn tell(why: &str);
    /// Called once the first picture is drawn.
    #[wasm_bindgen(js_namespace = globalThis, js_name = headcountReady)]
    pub fn ready();
}

pub fn stopped(e: &anyhow::Error) {
    log::error!("{e:#}");
    tell(&format!("{e:#}"));
}

#[wasm_bindgen]
pub async fn play(canvas: web_sys::HtmlCanvasElement, pack: Vec<u8>) -> Result<(), JsValue> {
    std::panic::set_hook(Box::new(|p| {
        console_error_panic_hook::hook(p);
        tell(&p.to_string());
    }));
    let _ = console_log::init_with_level(log::Level::Warn);
    start(canvas, pack).await.map_err(|e| JsValue::from_str(&format!("{e:#}")))
}

async fn start(canvas: web_sys::HtmlCanvasElement, pack: Vec<u8>) -> Result<()> {
    hc_files::mount(hc_files::Pack::open(pack)?);
    let instance = Gpu::instance();
    let surface =
        instance.create_surface(wgpu::SurfaceTarget::Canvas(canvas.clone())).context("the page cannot be drawn to")?;
    let gpu = Gpu::open(instance, Some(&surface)).await?;
    run("assets".as_ref(), Page { canvas, surface, gpu })
}
