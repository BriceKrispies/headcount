//! The Host's face for the boards: small grey pictures, one for each place its eyes can rest.

use anyhow::{Context, Result};
use hc_sim::Sim;
use std::collections::HashMap;
use std::path::Path;

pub struct Portrait {
    size: (u32, u32),
    faces: HashMap<String, Vec<u8>>,
}

impl Portrait {
    pub fn load(dir: &Path) -> Result<Portrait> {
        let mut p = Portrait { size: (0, 0), faces: HashMap::new() };
        for path in hc_files::list(dir, "png")? {
            let img = image::load_from_memory(&hc_files::read(&path)?)
                .with_context(|| path.display().to_string())?
                .to_luma8();
            p.size = img.dimensions();
            let name = path.file_stem().unwrap_or_default().to_string_lossy().into_owned();
            p.faces.insert(name, img.into_raw());
        }
        anyhow::ensure!(p.faces.contains_key("gaze_4_2"), "no face in {}", dir.display());
        Ok(p)
    }

    /// The picture for this moment.
    pub fn now(&self, sim: &Sim) -> &[u8] {
        let t = sim.s.tick as f32 / 60.0;
        let voice = sim.s.talk.caption(&sim.content.lines).is_some_and(|l| l.who == "The Host")
            // The Ruth that answers from the loudspeaker is this mouth too.
            || sim.s.talk.now.as_deref() == Some("c4_ruth_pa");
        let hunting = sim.s.player.tagged;
        let blink = (t % 6.3) / 0.12;
        let name = if sim.is("host_eyes_shut") {
            "blink_3".to_string()
        } else if voice {
            // Changes slower than the flaps take to turn, or the mouth would never be read.
            format!("speak_{}", 1 + [0, 2, 1, 3, 1, 0, 3, 2][(t * 2.6) as usize % 8])
        } else if blink < 5.0 && !hunting {
            ["blink_1", "blink_2", "blink_3", "blink_2", "blink_1"][blink as usize].to_string()
        } else {
            let g = sim.s.host.gaze;
            let (x, y) = ((4.0 + 4.0 * g[0]).round().clamp(0.0, 8.0), (2.0 - 2.0 * g[1]).round().clamp(0.0, 4.0));
            format!("gaze_{x}_{y}")
        };
        self.faces.get(&name).unwrap_or(&self.faces["gaze_4_2"])
    }

    /// Mean grey under one tile of a board. Tiles are square, so the picture is cut to the board's shape.
    pub fn at(&self, face: &[u8], x: u32, y: u32, columns: u32, rows: u32) -> u8 {
        let (w, h) = (self.size.0 as f32, self.size.1 as f32);
        let step = (w / columns as f32).min(h / rows as f32);
        let (left, top) = ((w - step * columns as f32) * 0.5, (h - step * rows as f32) * 0.5);
        let (x0, y0) = ((left + x as f32 * step) as u32, (top + y as f32 * step) as u32);
        let n = (step.round() as u32).max(1);
        let (mut sum, mut count) = (0u32, 0);
        for v in y0..(y0 + n).min(self.size.1) {
            for u in x0..(x0 + n).min(self.size.0) {
                sum += face[(v * self.size.0 + u) as usize] as u32;
                count += 1;
            }
        }
        (sum / count.max(1)) as u8
    }
}
