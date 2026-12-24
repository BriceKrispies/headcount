//! Even motion and a steady frame rate: how long a frame is taken to last, and how fine a picture the card can keep up.

/// A frame should come at least this often, in seconds.
const WANTED: f32 = 1.0 / 60.0;
/// The most pixels drawn at first, before anything is known about the card. A browser draws more slowly.
const START: f32 = if cfg!(target_arch = "wasm32") { 1.8e6 } else { 3.7e6 };
/// Fewer than this are not worth looking at.
const LEAST: f32 = 0.9e6;
const WINDOW: usize = 40;

pub struct Pace {
    /// The last frames' lengths as measured, newest last.
    recent: Vec<f32>,
    drift: f32,
    size: (u32, u32),
    /// Part of the asked resolution scale that is used.
    pub scale: f32,
    /// Frames since the scale last changed.
    settled: usize,
    /// Mean length before the last reduction, and how many in a row have not helped.
    before: f32,
    vain: u8,
    /// Seconds of keeping up, and how many are wanted before a finer picture is tried again.
    good: f32,
    patience: f32,
    tried: bool,
}

impl Default for Pace {
    fn default() -> Pace {
        Pace {
            recent: vec![],
            drift: 0.0,
            size: (0, 0),
            scale: 1.0,
            settled: 0,
            before: 0.0,
            vain: 0,
            good: 0.0,
            patience: 12.0,
            tried: false,
        }
    }
}

fn mean(v: &[f32]) -> f32 {
    v.iter().sum::<f32>() / v.len().max(1) as f32
}

impl Pace {
    /// The length to move things by. Frames are shown at the screen's even beat, but the clock is read at uneven
    /// moments between; moving by the clock would make a steady walk jerk. What the beat leaves over is made up in
    /// small parts.
    pub fn even(&mut self, dt: f32) -> f32 {
        self.recent.push(dt);
        if self.recent.len() > 240 {
            self.recent.remove(0);
        }
        let last = &self.recent[self.recent.len().saturating_sub(31)..];
        let mut v = last.to_vec();
        v.sort_by(f32::total_cmp);
        let beat = v[v.len() / 2];
        if last.len() < 31 || !(0.003..0.06).contains(&beat) || dt > 0.09 {
            self.drift = 0.0;
            return dt;
        }
        let n = (dt / beat).round().max(1.0);
        self.drift += dt - n * beat;
        if self.drift.abs() > 1.5 * beat {
            self.drift = 0.0;
            return dt;
        }
        let part = self.drift.clamp(-0.04 * beat, 0.04 * beat);
        self.drift -= part;
        n * beat + part
    }

    fn start(&self) -> f32 {
        (START / (self.size.0 as f32 * self.size.1 as f32)).sqrt().min(1.0)
    }

    /// Choose how fine to draw at `size` after another frame of play.
    pub fn judge(&mut self, size: (u32, u32)) {
        if self.size != size {
            *self = Pace { size, recent: std::mem::take(&mut self.recent), ..Pace::default() };
            self.scale = self.start();
        }
        self.settled += 1;
        if self.vain >= 3 || self.settled < WINDOW + 20 || self.recent.len() < WINDOW {
            return;
        }
        let now = mean(&self.recent[self.recent.len() - WINDOW..]);
        if now > WANTED * 1.12 {
            // Three coarser pictures that were no faster: it is not the card, so the picture need not suffer for it.
            self.vain = if self.before > 0.0 && now > self.before * 0.97 { self.vain + 1 } else { 0 };
            if self.vain >= 3 {
                self.scale = self.start();
                return;
            }
            if self.tried {
                self.patience *= 4.0;
                self.tried = false;
            }
            let least = (LEAST / (size.0 as f32 * size.1 as f32)).sqrt().min(1.0);
            let next = (self.scale * (WANTED / now).sqrt().clamp(0.8, 0.94)).max(least);
            if next < self.scale {
                (self.scale, self.before, self.settled) = (next, now, 0);
            }
            self.good = 0.0;
        } else {
            (self.before, self.vain) = (0.0, 0);
            self.good += self.recent[self.recent.len() - 1];
            if self.good > self.patience && self.scale < 1.0 {
                (self.scale, self.settled, self.good) = ((self.scale * 1.08).min(1.0), 0, 0.0);
                self.tried = true;
            }
        }
    }

    /// Frames a second, and the longest frame, over the last few seconds.
    pub fn told(&self) -> (f32, f32) {
        (1.0 / mean(&self.recent).max(1e-4), self.recent.iter().fold(0.0, |a: f32, b| a.max(*b)) * 1000.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_uneven_clock_gives_an_even_beat_and_the_same_time() {
        let mut p = Pace::default();
        let (mut clock, mut moved, mut worst) = (0.0, 0.0, 0.0f32);
        let mut late = 0.0;
        for k in 0..2000 {
            // Shown every 16.68 ms, read up to 4 ms late.
            let next = [0.0, 0.004, 0.001, 0.003, 0.0005][k * 7 % 5];
            let dt = 0.01668 + next - late;
            late = next;
            let even = p.even(dt);
            clock += dt;
            moved += even;
            if k > 200 {
                worst = worst.max((even - 0.01668).abs());
            }
        }
        assert!(worst < 0.0025, "a step differs by {worst}");
        assert!((clock - moved as f32).abs() < 0.03f32, "{clock} against {moved}");
    }

    #[test]
    fn a_slow_card_gets_a_coarser_picture_and_a_slow_program_does_not() {
        let size = (5120, 1440);
        let run = |cost: &dyn Fn(f32) -> f32| {
            let mut p = Pace::default();
            for _ in 0..6000 {
                let dt = cost(p.scale);
                p.even(dt);
                p.judge(size);
            }
            p.scale
        };
        let card = run(&|k| (k * k * 0.1).max(1.0 / 60.0));
        assert!((0.35..0.45).contains(&card), "{card}");
        let start = Pace { size, ..Pace::default() }.start();
        assert!((run(&|_| 0.03) - start).abs() < 0.01);
        assert_eq!(run(&|_| 1.0 / 60.0), 1.0);
    }
}
