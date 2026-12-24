//! Developer commands: light baking, and pictures of any place or moment taken from the game's own state.

use crate::drive::Driver;
use crate::ui::kit::KitInput;
use crate::ui::settings::Settings;
use crate::view::View;
use crate::{bake, drive};
use anyhow::{Context, Result};
use glam::{Vec2, Vec3};
use hc_render::{Gpu, Library, Scene};
use hc_sim::{Content, Input, Sim};
use std::cell::RefCell;
use std::path::Path;
use std::rc::Rc;

const SIZE: (u32, u32) = (1920, 1080);

fn view() -> Result<View> {
    View::new(
        Path::new("assets"),
        Gpu::new(Gpu::instance(), None)?,
        &Settings::default(),
        wgpu::TextureFormat::Rgba8Unorm,
    )
}

/// Let the picture settle, then keep it.
fn shoot(v: &mut View, out: &str, scene: impl FnMut(&mut View) -> Scene) -> Result<()> {
    shoot_at(v, out, SIZE, scene)
}

fn shoot_at(v: &mut View, out: &str, size: (u32, u32), mut scene: impl FnMut(&mut View) -> Scene) -> Result<()> {
    v.stage.cut();
    // Past the fade in from black that a level opens with.
    v.stage.fade = 0.0;
    for _ in 0..30 {
        scene(v);
    }
    v.stage.cut();
    let mut px = vec![];
    for _ in 0..14 {
        let s = scene(v);
        px = v.renderer.picture(&s, &mut v.fonts, size, 1)?;
    }
    image::save_buffer(out, &px, size.0, size.1, image::ColorType::Rgba8).with_context(|| out.to_string())?;
    let s = &v.renderer.stats;
    println!(
        "{out}  record {:.1} ms  draws {} tris {} lights {} shadows {}  gpu {:.1} ms {:.1?}",
        s.record_ms,
        s.draws,
        s.triangles,
        s.lights,
        s.shadow_views,
        s.gpu_total(),
        s.gpu_ms
    );
    Ok(())
}

/// `record <out.mp4> [first level] [last level]`: the self-player's run as it looks to the player, 1280x720, 30 pictures a
/// second, with the score of its sound beside it (`tools/soundtrack.py` turns that into sound).
pub fn record(args: &[String]) -> Result<()> {
    use std::io::Write;
    const SIZE: (u32, u32) = (1280, 720);
    let out = args[0].clone();
    let first = args.get(1).map_or("ch1", String::as_str);
    let last = args.get(2).or(args.get(1)).map_or("ch5", String::as_str);
    let mut v = view()?;
    let mut d = Driver::new(v.content.clone(), first);
    if first != "ch1" {
        hc_sim::chapters::equip_for(&mut d.sim);
    }
    d.loud = false;
    let mut ff = std::process::Command::new("ffmpeg")
        .args([
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            "1280x720",
            "-r",
            "30",
            "-i",
            "-",
        ])
        .args([
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-threads", "6", "-maxrate", "4M", "-bufsize", "8M",
        ])
        .args(["-pix_fmt", "yuv420p", "-movflags", "+faststart", &out])
        .stdin(std::process::Stdio::piped())
        .spawn()
        .context("ffmpeg")?;
    let mut pipe = std::io::BufWriter::with_capacity(4 << 20, ff.stdin.take().context("ffmpeg")?);
    let mut score = std::io::BufWriter::new(std::fs::File::create(format!("{out}.score"))?);
    let settings = Settings::default();
    let (mut audio, mut sounds) = (hc_audio::Audio::paper(Path::new("assets")), crate::sounds::Sounds::new());
    let volumes = hc_audio::Volumes::default();
    let mut events: Vec<hc_sim::Event> = vec![];
    d.watch = Some(Box::new(move |sim, new| {
        events.extend_from_slice(new);
        if sim.s.tick % 2 != 0 {
            return;
        }
        let t = sim.s.tick as f32 * hc_sim::DT;
        v.hud.close_page();
        v.light(sim);
        v.events(&events, sim, &settings, t);
        let p = &sim.s.player;
        let input = KitInput { mouse: Vec2::splat(-1.0), dt: 1.0 / 30.0, ..Default::default() };
        let scene = v.game(sim, p.eye(), Vec2::new(p.yaw, p.pitch), &settings, &input, SIZE, t).0;
        sounds.frame(&mut audio, sim, &events, p.eye(), scene.camera.forward, 1.0 / 30.0, &volumes);
        events.clear();
        match v.renderer.picture(&scene, &mut v.fonts, SIZE, 1) {
            Ok(px) => {
                let _ = pipe.write_all(&px);
            }
            Err(e) => log::error!("{e:#}"),
        }
        for l in audio.take_score() {
            let _ = writeln!(score, "{l}");
        }
    }));
    let order = hc_sim::chapters::ORDER;
    let place = |l: &str| order.iter().position(|o| *o == l).unwrap_or(0);
    let r = order[place(first)..=place(last)].iter().try_for_each(|l| drive::chapter(&mut d, l));
    d.watch = None;
    ff.wait()?;
    r
}

/// `score <out.score> [first level] [last level]`: only what would be heard on the self-player's run, without pictures.
pub fn score(args: &[String]) -> Result<()> {
    use std::io::Write;
    let out = args.first().context("score <out.score> [first] [last]")?;
    let first = args.get(1).map_or("ch1", String::as_str);
    let last = args.get(2).or(args.get(1)).map_or("ch5", String::as_str);
    let mut d = Driver::new(std::sync::Arc::new(hc_sim::Content::load(Path::new("assets"))?), first);
    if first != "ch1" {
        hc_sim::chapters::equip_for(&mut d.sim);
    }
    d.loud = false;
    let mut file = std::io::BufWriter::new(std::fs::File::create(out)?);
    let (mut audio, mut sounds) = (hc_audio::Audio::paper(Path::new("assets")), crate::sounds::Sounds::new());
    let volumes = hc_audio::Volumes::default();
    let mut events: Vec<hc_sim::Event> = vec![];
    d.watch = Some(Box::new(move |sim, new| {
        events.extend_from_slice(new);
        if sim.s.tick % 2 != 0 {
            return;
        }
        let p = &sim.s.player;
        sounds.frame(&mut audio, sim, &events, p.eye(), p.forward(), 1.0 / 30.0, &volumes);
        events.clear();
        for l in audio.take_score() {
            let _ = writeln!(file, "{l}");
        }
    }));
    let order = hc_sim::chapters::ORDER;
    let place = |l: &str| order.iter().position(|o| *o == l).unwrap_or(0);
    let r = order[place(first)..=place(last)].iter().try_for_each(|l| drive::chapter(&mut d, l));
    d.watch = None;
    r
}

/// `bake <level> [rays]`
/// Play the campaign and draw two pictures a second of it at full size, timing each: `bench [w]x[h] [first] [last]`.
pub fn bench(args: &[String]) -> Result<()> {
    use hc_render::STAGE_NAMES;
    use std::collections::BTreeMap;
    use std::time::Instant;
    #[derive(Default, Clone)]
    struct Shot {
        room: String,
        at: String,
        build: f32,
        step: f32,
        gpu: Vec<f32>,
    }
    let (w, h) = args.first().and_then(|a| a.split_once('x')).unwrap_or(("1920", "1080"));
    let size: (u32, u32) = (w.parse()?, h.parse()?);
    let first = args.get(1).map_or("ch1", String::as_str);
    let last = args.get(2).or(args.get(1)).map_or("ch5", String::as_str);
    let mut v = view()?;
    let mut d = Driver::new(v.content.clone(), first);
    if first != "ch1" {
        hc_sim::chapters::equip_for(&mut d.sim);
    }
    d.loud = false;
    let settings = Settings::default();
    let shots = std::rc::Rc::new(std::cell::RefCell::new(Vec::<Shot>::new()));
    let log = shots.clone();
    let mut events: Vec<hc_sim::Event> = vec![];
    let mut left = Instant::now();
    let mut step = 0.0f32;
    d.watch = Some(Box::new(move |sim, new| {
        step = step.max(left.elapsed().as_secs_f32() * 1e3);
        events.extend_from_slice(new);
        if sim.s.tick % 30 == 0 {
            let t = sim.s.tick as f32 * hc_sim::DT;
            let p = &sim.s.player;
            let input = KitInput { mouse: Vec2::splat(-1.0), dt: 0.5, ..Default::default() };
            let began = Instant::now();
            v.hud.close_page();
            v.light(sim);
            v.events(&events, sim, &settings, t);
            let scene = v.game(sim, p.eye(), Vec2::new(p.yaw, p.pitch), &settings, &input, size, t).0;
            let build = began.elapsed().as_secs_f32() * 1e3;
            events.clear();
            if let Err(e) = v.renderer.picture(&scene, &mut v.fonts, size, 1) {
                log::error!("{e:#}");
            }
            let secs = t as u32;
            log.borrow_mut().push(Shot {
                room: format!("{}:{}", sim.level.id, sim.room()),
                at: format!("{}:{:02}", secs / 60, secs % 60),
                build,
                step,
                gpu: v.renderer.stats.gpu_ms.to_vec(),
            });
            step = 0.0;
        }
        left = Instant::now();
    }));
    let order = hc_sim::chapters::ORDER;
    let place = |l: &str| order.iter().position(|o| *o == l).unwrap_or(0);
    let r = order[place(first)..=place(last)].iter().try_for_each(|l| drive::chapter(&mut d, l));
    d.watch = None;
    let shots = shots.borrow();
    let at = |mut v: Vec<f32>, q: f32| {
        v.sort_by(f32::total_cmp);
        v.get(((v.len().max(1) - 1) as f32 * q) as usize).copied().unwrap_or(0.0)
    };
    let line = |name: &str, list: &[&Shot]| {
        let gpu: Vec<f32> = list.iter().map(|s| s.gpu.iter().sum()).collect();
        let build: Vec<f32> = list.iter().map(|s| s.build).collect();
        println!(
            "{name:<18} {:>6} pictures  gpu {:5.1} median {:5.1} p95 {:5.1} p99 {:5.1} max   build {:4.1} p95 {:4.1} max",
            list.len(),
            at(gpu.clone(), 0.5),
            at(gpu.clone(), 0.95),
            at(gpu.clone(), 0.99),
            at(gpu, 1.0),
            at(build.clone(), 0.95),
            at(build, 1.0)
        );
    };
    println!("{}x{} {}", size.0, size.1, STAGE_NAMES.join(" "));
    line("all", &shots.iter().collect::<Vec<_>>());
    let mut rooms = BTreeMap::<&str, Vec<&Shot>>::new();
    for s in shots.iter() {
        rooms.entry(&s.room).or_default().push(s);
    }
    for (name, list) in &rooms {
        line(name, list);
    }
    let step: Vec<f32> = shots.iter().map(|s| s.step).collect();
    println!(
        "one step of the game and its self-player: {:.2} median of the worst in each half second, {:.2} p99",
        at(step.clone(), 0.5),
        at(step, 0.99)
    );
    let mut worst: Vec<&Shot> = shots.iter().collect();
    worst.sort_by(|a, b| b.gpu.iter().sum::<f32>().total_cmp(&a.gpu.iter().sum()));
    for s in worst.iter().take(12) {
        let parts: Vec<String> = s.gpu.iter().map(|x| format!("{x:.1}")).collect();
        println!("{} {:<16} {:5.1} = {}", s.at, s.room, s.gpu.iter().sum::<f32>(), parts.join(" "));
    }
    r
}

pub fn bake_level(args: &[String]) -> Result<()> {
    let assets = Path::new("assets");
    let content = Content::load(assets)?;
    let lib = Library::load(assets)?;
    let rays = args.get(1).and_then(|r| r.parse().ok()).unwrap_or(192);
    let t = std::time::Instant::now();
    let v = bake::bake(content.levels.get(&args[0]).context("no such level")?, &lib, assets, rays);
    println!("{} rooms, {} probes, {:.1?}", v.len(), v.iter().map(|v| v.data.len()).sum::<usize>(), t.elapsed());
    bake::save(&assets.join(format!("data/baked/{}.light", args[0])), &v)
}

/// `look <level> <out prefix> x,y,z,yaw,pitch ...`: pictures of a level as it is when it begins.
pub fn look(args: &[String]) -> Result<()> {
    let mut v = view()?;
    let mut sim = Sim::new_game(v.content.clone(), &args[0]);
    for _ in 0..30 {
        sim.step(&Input::default());
    }
    sim.s.player.weapon = None;
    v.light(&sim);
    let settings = Settings::default();
    for (i, a) in args[2..].iter().enumerate() {
        let c: Vec<f32> = a.split(',').map(|x| x.parse().unwrap_or(0.0)).collect();
        anyhow::ensure!(c.len() == 5, "expected x,y,z,yaw,pitch in '{a}'");
        let (eye, turn) = (Vec3::new(c[0], c[1], c[2]), Vec2::new(c[3].to_radians(), c[4].to_radians()));
        shoot(&mut v, &format!("{}{i}.png", args[1]), |v| v.world(&sim, eye, turn, &settings, 1.0 / 60.0))?;
    }
    Ok(())
}

/// `pages <level> <out prefix> <width>x<height> <text size 0-2> <saves folder> <page>[:<keys>] ...`: the field kit
/// and the menus as they stand after those keys (u d l r arrows, e Enter, [ ]). Pages: `kit`, `plan`, `recordings`, `title`, `pause`.
pub fn pages(args: &[String]) -> Result<()> {
    use crate::ui::{kit::Tab, menus, store::Store};
    anyhow::ensure!(args.len() > 5, "pages <level> <out prefix> <w>x<h> <text size> <saves folder> <page>...");
    let mut v = view()?;
    let mut sim = Sim::new_game(v.content.clone(), &args[0]);
    hc_sim::chapters::equip_for(&mut sim);
    for _ in 0..90 {
        sim.step(&Input::default());
    }
    v.light(&sim);
    let (w, h) = args[2].split_once('x').context("size as 1280x720")?;
    let size = (w.parse()?, h.parse()?);
    let mut settings = Settings { text_size: args[3].parse()?, ..Default::default() };
    let store = Store::open(&args[4]);
    for (i, page) in args[5..].iter().enumerate() {
        let (name, keys) = page.split_once(':').unwrap_or((page, ""));
        let mut keys = keys.chars().filter_map(|k| {
            use winit::keyboard::KeyCode::*;
            Some(match k {
                'u' => ArrowUp,
                'd' => ArrowDown,
                'l' => ArrowLeft,
                'r' => ArrowRight,
                'e' => Enter,
                '[' => BracketLeft,
                ']' => BracketRight,
                _ => return None,
            })
        });
        let mut menus = menus::Menus::new(Path::new("assets"));
        sim.s.kit_open = matches!(name, "kit" | "plan" | "recordings");
        match name {
            "kit" => v.kit.open(Tab::Inventory),
            "plan" => v.kit.open(Tab::Plan),
            "recordings" => v.kit.open(Tab::Recordings),
            "title" => menus.open_title(),
            _ => menus.open_pause(&sim),
        }
        let (eye, turn) = (sim.s.player.eye(), Vec2::new(sim.s.player.yaw, sim.s.player.pitch));
        shoot_at(&mut v, &format!("{}{i}.png", args[1]), size, |v| {
            let (dt, mouse) = (1.0 / 60.0, Vec2::splat(-1.0));
            let pressed: Vec<_> = keys.next().into_iter().collect();
            let input = KitInput { mouse, dt, keys: pressed.clone(), ..Default::default() };
            let (mut scene, _) = v.game(&sim, eye, turn, &settings, &input, size, 1.5);
            let input = menus::MenuInput { mouse, dt, keys: pressed, ..Default::default() };
            menus.frame(&mut scene.ui, &mut v.fonts, size, &input, &mut settings, &store);
            scene
        })?;
    }
    Ok(())
}

/// `snap <level> <out prefix> <moment> ...`: play the level by ordinary input and take the player's own view at each
/// moment. A moment is a flag, `line:<id>`, or a time in seconds; `+<seconds>` after it waits that much longer,
/// and `@x,y,z,yaw,pitch` looks from there instead of from the player's eyes, without hands or readouts;
/// `#x,y,z,yaw,pitch` does the same with them.
pub fn snap(args: &[String]) -> Result<()> {
    let v = Rc::new(RefCell::new(view()?));
    let mut d = Driver::new(v.borrow().content.clone(), &args[0]);
    if args[0] != "ch1" {
        hc_sim::chapters::equip_for(&mut d.sim);
    }
    d.loud = false;
    let mut left: Vec<(usize, String, f32, Option<f32>, Vec<f32>)> = args[2..]
        .iter()
        .enumerate()
        .map(|(i, m)| {
            let hands = m.contains('#');
            let (m, from) = m.split_once(['@', '#']).unwrap_or((m, ""));
            let mut from: Vec<f32> = from.split(',').filter_map(|n| n.parse().ok()).collect();
            if hands {
                from.push(1.0);
            }
            let (name, more) = m.split_once('+').unwrap_or((m, "0"));
            (i, name.to_string(), more.parse().unwrap_or(0.0), None, from)
        })
        .collect();
    let settings = Settings::default();
    let out = args[1].clone();
    d.watch = Some(Box::new(move |sim, events| {
        let v = &mut *v.borrow_mut();
        let t = sim.s.tick as f32 * hc_sim::DT;
        // Whoever plays by ordinary input reads fast.
        v.hud.close_page();
        v.events(events, sim, &settings, t);
        left.retain_mut(|(i, name, more, due, from)| {
            let came = name
                .parse::<f32>()
                .map_or_else(|_| name.strip_prefix("line:").map_or_else(|| sim.is(name), |l| sim.said(l)), |s| t >= s);
            if came && due.is_none() {
                *due = Some(t + *more);
            }
            if due.is_none_or(|d| t < d) {
                return true;
            }
            v.light(sim);
            let p = &sim.s.player;
            let (eye, turn) = (p.eye(), Vec2::new(p.yaw, p.pitch));
            let input = KitInput { mouse: Vec2::splat(-1.0), dt: 1.0 / 60.0, ..Default::default() };
            let file = format!("{out}{i}.png");
            println!(
                "{file} {t:.1}s from {:.2},{:.2},{:.2},{:.0},{:.0}",
                eye.x,
                eye.y,
                eye.z,
                turn.x.to_degrees(),
                turn.y.to_degrees()
            );
            let shot = if let [x, y, z, yaw, pitch] = from[..] {
                v.stage.free = true;
                let turn = Vec2::new(yaw.to_radians(), pitch.to_radians());
                let r = shoot(v, &file, |v| v.world(sim, glam::Vec3::new(x, y, z), turn, &settings, 1.0 / 60.0));
                v.stage.free = false;
                r
            } else {
                let (eye, turn) = match from[..] {
                    [x, y, z, yaw, pitch, _] => {
                        (glam::Vec3::new(x, y, z), Vec2::new(yaw.to_radians(), pitch.to_radians()))
                    }
                    _ => (eye, turn),
                };
                shoot(v, &file, |v| v.game(sim, eye, turn, &settings, &input, SIZE, t).0)
            };
            if let Err(e) = shot {
                eprintln!("{file}: {e:#}");
            }
            false
        });
    }));
    drive::chapter(&mut d, &args[0])
}

/// Everything the browser version needs, in one file, with the models already prepared.
pub fn pack(assets: &std::path::Path, out: &str) -> Result<()> {
    let library = hc_render::Library::load(assets)?;
    let mut files = vec![("assets/models.bin".to_string(), hc_asset::packed::write(&library.models)?)];
    let mut dirs = vec!["", "fonts", "data", "data/levels", "data/dialogue", "data/drawings", "data/baked", "sounds"]
        .into_iter()
        .map(String::from)
        .collect::<Vec<_>>();
    dirs.extend(["host", "space"].map(|d| format!("textures/{d}")));
    let mut sets: Vec<_> = library.materials.list.iter().map(|m| format!("textures/{}", m.tex)).collect();
    sets.sort();
    sets.dedup();
    dirs.extend(sets);
    for d in dirs {
        let Ok(found) = std::fs::read_dir(assets.join(&d)) else { continue };
        let mut found: Vec<_> = found.filter_map(|e| Some(e.ok()?.path())).filter(|p| p.is_file()).collect();
        found.sort();
        for p in found {
            let name = p.file_name().unwrap_or_default().to_string_lossy();
            let at = if d.is_empty() { format!("assets/{name}") } else { format!("assets/{d}/{name}") };
            files.push((at, std::fs::read(&p)?));
        }
    }
    std::fs::write(out, hc_files::Pack::write(files.iter().map(|(n, b)| (n.as_str(), b.as_slice()))))?;
    Ok(())
}
