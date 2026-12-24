//! Text and flat shapes, on the screen or on a surface in the world.

use anyhow::Result;
use bytemuck::{Pod, Zeroable};
use glam::{Mat4, Vec2, Vec3};
use std::collections::HashMap;
use std::path::Path;

pub type Rgba = [f32; 4];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum FontId {
    Sign,
    SignBold,
    Ui,
    Mono,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Align {
    Left,
    Center,
    Right,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub(crate) struct UiVertex {
    pub pos: Vec3,
    pub uv: Vec2,
    pub color: [f32; 4],
}

#[derive(Clone, Copy)]
struct Glyph {
    uv: [f32; 4],
    /// Offset of the bitmap from the pen on the baseline, and its size, in pixels.
    at: Vec2,
    size: Vec2,
}

pub const ATLAS: u32 = 2048;

/// Fonts and the picture their glyphs are drawn into as they are first used.
pub struct Fonts {
    fonts: Vec<fontdue::Font>,
    glyphs: HashMap<(FontId, char, u32), Glyph>,
    pub(crate) pixels: Vec<u8>,
    pub(crate) dirty: bool,
    pen: (u32, u32),
    row: u32,
}

impl Fonts {
    pub fn load(assets: &Path) -> Result<Fonts> {
        let fonts = ["sign", "sign_bold", "ui", "mono"]
            .iter()
            .map(|f| {
                let p = assets.join("fonts").join(f).with_extension("ttf");
                let data = hc_files::read(&p)?;
                fontdue::Font::from_bytes(&data[..], Default::default())
                    .map_err(|e| anyhow::anyhow!("{}: {e}", p.display()))
            })
            .collect::<Result<Vec<_>>>()?;
        let pixels = vec![0; (ATLAS * ATLAS) as usize];
        Ok(Fonts { fonts, glyphs: HashMap::new(), pixels, dirty: true, pen: (2, 2), row: 0 })
    }

    fn font(&self, f: FontId) -> &fontdue::Font {
        &self.fonts[f as usize]
    }

    /// Width of a line of text in pixels at `px` high type with `spacing` extra pixels between letters.
    pub fn width(&self, f: FontId, px: f32, spacing: f32, s: &str) -> f32 {
        let font = self.font(f);
        let w: f32 = s.chars().map(|c| font.metrics(c, px).advance_width + spacing).sum();
        (w - spacing).max(0.0)
    }

    /// Break text into lines no wider than `max` pixels.
    pub fn wrap(&self, f: FontId, px: f32, max: f32, s: &str) -> Vec<String> {
        let mut out = Vec::new();
        for para in s.split('\n') {
            let mut line = String::new();
            for word in para.split(' ') {
                let next = if line.is_empty() { word.to_string() } else { format!("{line} {word}") };
                if self.width(f, px, 0.0, &next) > max && !line.is_empty() {
                    out.push(std::mem::replace(&mut line, word.to_string()));
                } else {
                    line = next;
                }
            }
            out.push(line);
        }
        out
    }

    fn glyph(&mut self, f: FontId, c: char, px: u32) -> Glyph {
        if let Some(g) = self.glyphs.get(&(f, c, px)) {
            return *g;
        }
        let (m, bits) = self.fonts[f as usize].rasterize(c, px as f32);
        let (w, h) = (m.width as u32, m.height as u32);
        if self.pen.0 + w + 2 > ATLAS {
            self.pen = (2, self.pen.1 + self.row + 2);
            self.row = 0;
        }
        if self.pen.1 + h + 2 > ATLAS {
            log::warn!("glyph atlas full; starting over");
            self.glyphs.clear();
            self.pixels.fill(0);
            self.pen = (2, 2);
            self.row = 0;
        }
        let (x, y) = self.pen;
        for r in 0..h {
            let to = ((y + r) * ATLAS + x) as usize;
            self.pixels[to..to + w as usize].copy_from_slice(&bits[(r * w) as usize..((r + 1) * w) as usize]);
        }
        self.pen.0 += w + 2;
        self.row = self.row.max(h);
        self.dirty = true;
        let k = 1.0 / ATLAS as f32;
        let g = Glyph {
            uv: [x as f32 * k, y as f32 * k, (x + w) as f32 * k, (y + h) as f32 * k],
            at: Vec2::new(m.xmin as f32, -(m.ymin as f32) - h as f32),
            size: Vec2::new(w as f32, h as f32),
        };
        self.glyphs.insert((f, c, px), g);
        g
    }

    /// Where character `c` sits in a split-flap tile of the given width to height ratio: atlas corners, and a box in the tile.
    pub(crate) fn tile(&mut self, c: char, ratio: f32) -> [[f32; 4]; 2] {
        let px = 72;
        let g = self.glyph(FontId::Sign, c, px);
        let cap = self.fonts[FontId::Sign as usize].metrics('H', px as f32).height as f32;
        let unit = cap / 0.72;
        let size = g.size / Vec2::new(unit * ratio, unit);
        let top = 0.14 + (g.at.y + cap) / unit;
        [g.uv, [0.5 - size.x * 0.5, top, size.x.max(1e-4), size.y.max(1e-4)]]
    }

    fn text(
        &mut self,
        f: FontId,
        px: f32,
        spacing: f32,
        s: &str,
        color: Rgba,
        mut put: impl FnMut(Vec2, Vec2, [f32; 4], Rgba),
    ) {
        // Rasterise at whole pixel sizes so small text stays crisp.
        let size = px.round().max(6.0) as u32;
        let k = px / size as f32;
        let mut x = 0.0;
        for c in s.chars() {
            let adv = self.font(f).metrics(c, size as f32).advance_width;
            if c != ' ' {
                let g = self.glyph(f, c, size);
                let a = Vec2::new(x, 0.0) + g.at * k;
                put(a, a + g.size * k, g.uv, color);
            }
            x += adv * k + spacing;
        }
    }
}

fn quad(out: &mut Vec<UiVertex>, p: [Vec3; 4], uv: [Vec2; 4], c: Rgba) {
    for i in [0, 1, 2, 0, 2, 3] {
        out.push(UiVertex { pos: p[i], uv: uv[i], color: c });
    }
}

const FILL: Vec2 = Vec2::new(-1.0, 1.0);
const EDGE: Vec2 = Vec2::new(-1.0, 0.0);

/// Shapes in screen pixels, y down.
#[derive(Clone, Debug, Default)]
pub struct Ui {
    pub(crate) v: Vec<UiVertex>,
}

impl Ui {
    /// `at` is the baseline point the text is aligned to. Returns the width.
    #[allow(clippy::too_many_arguments)]
    pub fn text(
        &mut self,
        fonts: &mut Fonts,
        f: FontId,
        px: f32,
        spacing: f32,
        at: Vec2,
        align: Align,
        c: Rgba,
        s: &str,
    ) -> f32 {
        let w = fonts.width(f, px, spacing, s);
        let x = at.x - w * [0.0, 0.5, 1.0][align as usize];
        let o = Vec2::new(x, at.y).round();
        let v = &mut self.v;
        fonts.text(f, px, spacing, s, c, |a, b, uv, c| {
            let (a, b) = ((a + o).round(), (b + o).round());
            let p = [a, Vec2::new(b.x, a.y), b, Vec2::new(a.x, b.y)].map(|q| q.extend(0.0));
            let u =
                [Vec2::new(uv[0], uv[1]), Vec2::new(uv[2], uv[1]), Vec2::new(uv[2], uv[3]), Vec2::new(uv[0], uv[3])];
            quad(v, p, u, c);
        });
        w
    }

    pub fn rect(&mut self, a: Vec2, b: Vec2, c: Rgba) {
        let p = [a, Vec2::new(b.x, a.y), b, Vec2::new(a.x, b.y)].map(|q| q.extend(0.0));
        quad(&mut self.v, p, [FILL; 4], c);
    }

    /// A line with soft edges.
    pub fn line(&mut self, a: Vec2, b: Vec2, width: f32, c: Rgba) {
        let n = (b - a).perp().normalize_or_zero();
        let (h, e) = (width * 0.5, width * 0.5 + 0.8);
        let p = |q: Vec2| q.extend(0.0);
        quad(&mut self.v, [p(a + n * h), p(b + n * h), p(b - n * h), p(a - n * h)], [FILL; 4], c);
        quad(&mut self.v, [p(a + n * e), p(b + n * e), p(b + n * h), p(a + n * h)], [EDGE, EDGE, FILL, FILL], c);
        quad(&mut self.v, [p(a - n * h), p(b - n * h), p(b - n * e), p(a - n * e)], [FILL, FILL, EDGE, EDGE], c);
    }

    pub fn poly(&mut self, points: &[Vec2], width: f32, closed: bool, c: Rgba) {
        for i in 1..points.len() {
            self.line(points[i - 1], points[i], width, c);
        }
        if closed && points.len() > 2 {
            self.line(points[points.len() - 1], points[0], width, c);
        }
    }

    pub fn disc(&mut self, o: Vec2, r: f32, c: Rgba) {
        let p = |a: f32, r: f32| (o + Vec2::from_angle(a) * r).extend(0.0);
        for i in 0..24 {
            let (a, b) = (i as f32 / 24.0 * std::f32::consts::TAU, (i + 1) as f32 / 24.0 * std::f32::consts::TAU);
            for (q, u) in [(o.extend(0.0), FILL), (p(a, r), FILL), (p(b, r), FILL)] {
                self.v.push(UiVertex { pos: q, uv: u, color: c });
            }
            quad(&mut self.v, [p(a, r), p(b, r), p(b, r + 1.0), p(a, r + 1.0)], [FILL, FILL, EDGE, EDGE], c);
        }
    }

    pub fn is_empty(&self) -> bool {
        self.v.is_empty()
    }
}

/// Shapes on planes in the world. Each plane's matrix maps metres right and up to world space; +Z is toward the reader.
#[derive(Clone, Debug)]
pub struct WorldUi {
    pub(crate) v: Vec<UiVertex>,
    /// Brightness of full white, in scene light units.
    pub gain: f32,
}

impl Default for WorldUi {
    fn default() -> Self {
        WorldUi { v: vec![], gain: 1.0 }
    }
}

impl WorldUi {
    /// `size` is the type size in metres.
    #[allow(clippy::too_many_arguments)]
    pub fn text(
        &mut self,
        fonts: &mut Fonts,
        on: Mat4,
        f: FontId,
        size: f32,
        spacing: f32,
        at: Vec2,
        align: Align,
        c: Rgba,
        s: &str,
    ) -> f32 {
        const PX: f32 = 56.0;
        let k = size / PX;
        let w = fonts.width(f, PX, spacing / k, s) * k;
        let x = at.x - w * [0.0, 0.5, 1.0][align as usize];
        let v = &mut self.v;
        fonts.text(f, PX, spacing / k, s, c, |a, b, uv, c| {
            let (a, b) = (a * k, b * k);
            let q = |px: f32, py: f32| on.transform_point3(Vec3::new(x + px, at.y - py, 0.0));
            let u =
                [Vec2::new(uv[0], uv[1]), Vec2::new(uv[2], uv[1]), Vec2::new(uv[2], uv[3]), Vec2::new(uv[0], uv[3])];
            quad(v, [q(a.x, a.y), q(b.x, a.y), q(b.x, b.y), q(a.x, b.y)], u, c);
        });
        w
    }

    pub fn rect(&mut self, on: Mat4, a: Vec2, b: Vec2, c: Rgba) {
        let q = |x, y| on.transform_point3(Vec3::new(x, y, 0.0));
        quad(&mut self.v, [q(a.x, a.y), q(b.x, a.y), q(b.x, b.y), q(a.x, b.y)], [FILL; 4], c);
    }

    pub fn line(&mut self, on: Mat4, a: Vec2, b: Vec2, width: f32, c: Rgba) {
        let n = (b - a).perp().normalize_or_zero() * width * 0.5;
        let q = |p: Vec2| on.transform_point3(p.extend(0.0));
        quad(&mut self.v, [q(a + n), q(b + n), q(b), q(a)], [EDGE, EDGE, FILL, FILL], c);
        quad(&mut self.v, [q(a), q(b), q(b - n), q(a - n)], [FILL, FILL, EDGE, EDGE], c);
    }

    pub fn is_empty(&self) -> bool {
        self.v.is_empty()
    }
}
