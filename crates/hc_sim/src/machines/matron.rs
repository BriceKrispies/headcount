//! The surgical gantry of the rotunda, and the rescue cradles she serves.
//!
//! She feels warmth in a cradle and nothing outside one: she brings her arm down over it, secures what is in it, and
//! sedates on a slow count. A secured cradle stands with its needle feed bare. A bolt through the latch keeps her there.

use crate::DT;
use crate::sim::Sim;
use glam::Vec3;
use serde::{Deserialize, Serialize};

/// The cradle's heat plate, in the cradle's own space.
const PLATE: Vec3 = Vec3::new(-0.046, 0.644, -0.575);
/// Seconds of unbroken warmth before a cradle counts its patient secured: longer than a plain flare burns.
pub const DWELL: f32 = 14.0;
/// A flare this near the plate comes to rest in the cushions.
const CATCH: f32 = 1.1;
/// The sedation count: the needle is drawn back from `WIND` and falls at `FALL`.
const WIND: f32 = 2.0;
const FALL: f32 = 3.5;
const CYCLE: f32 = 8.0;
/// Everything this near the plate is under the needle carriage.
const NEEDLE: f32 = 1.9;

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Matron {
    /// How far round the ring has turned, radians.
    pub ring: f32,
    /// Seconds into the sedation count.
    pub count: f32,
    /// Which cradle the needle is meant for: 0 the first, 1 the second.
    pub serves: u8,
    /// Seconds she keeps her arm up, having dosed a cradle nothing held her to.
    #[serde(default)]
    pub lift: f32,
}

impl Sim {
    pub fn cradle_plate(&self, prop: &str) -> Option<Vec3> {
        Some(self.prop_matrix(self.level.prop(prop)?).transform_point3(PLATE))
    }

    /// One cradle: it takes in a flare, counts the warmth, shuts its clasps and bares its feed. `key` names its
    /// mechanisms, `counting` whether it stands where it can secure, `held` whether it stays secured with no warmth.
    /// Returns whether it is warm and whether it is secured.
    pub(crate) fn step_cradle(&mut self, prop: &str, key: &str, counting: bool, held: bool) -> (bool, bool) {
        let Some(m) = self.level.prop(prop).map(|p| self.prop_matrix(p)) else { return (false, false) };
        let plate = m.transform_point3(PLATE);
        let into = m.inverse();
        for f in &mut self.s.flares {
            if f.on.is_none() && (f.pos - plate).length() < CATCH {
                let off = into.transform_point3(f.pos);
                let off = Vec3::new(off.x.clamp(-0.3, 0.3), PLATE.y, off.z.clamp(PLATE.z - 0.3, PLATE.z + 0.5));
                (f.on, f.pos, f.vel) = (Some((prop.to_string(), off)), m.transform_point3(off), Vec3::ZERO);
            }
        }
        let warm = self.s.flares.iter().any(|f| f.on.as_ref().is_some_and(|o| o.0 == prop));
        let name = format!("warm:{key}");
        let was = self.count(&name);
        let now = if warm && counting {
            (was + DT).min(DWELL)
        } else if held && was >= DWELL {
            was
        } else {
            0.0
        };
        self.count_to(&name, now);
        if was < DWELL && now >= DWELL {
            self.sound("matron_clasp", plate);
        }
        if was == 0.0 && now > 0.0 {
            self.sound("relay_click", plate);
        }
        self.drive(&format!("clasp_{key}"), (now / (DWELL * 0.6)).min(1.0), 0.7);
        self.drive(&format!("cover_{key}"), if now >= DWELL { 1.0 } else { 0.0 }, 0.8);
        (warm, now >= DWELL)
    }

    pub fn start_matron(&mut self) {
        self.set_machine("matron", &Matron::default());
    }

    pub(crate) fn step_matron(&mut self) {
        let Some(mut g) = self.machine::<Matron>("matron") else { return };
        let down = self.is("c3_matron_down");
        let (fed_a, fed_b) = (!self.is("c3_feed_a"), !self.is("c3_feed_b"));

        // The first cradle: her arm comes down over warmth, and only then does the count run.
        let latched = self.pinned("latch_a");
        let over = self.mech("arm_a") > 0.99;
        let (warm, secured) = self.step_cradle("cradle_a", "a", over && fed_a, latched);
        g.lift = if latched { 0.0 } else { (g.lift - DT).max(0.0) };
        self.drive("arm_a", if fed_a && g.lift == 0.0 && (warm || latched) { 1.0 } else { 0.0 }, 0.4);
        if warm && over && fed_a {
            self.set("c3_matron_reaching");
        } else {
            self.unset("c3_matron_reaching");
        }
        let bare_a = fed_a && secured && over;
        if bare_a {
            self.set("c3_secured_a");
        }
        self.point("latch_a", fed_a && over);
        self.point("feed_a", bare_a);
        if bare_a && self.used("cut:feed_a") {
            self.cut_feed("feed_a", "c3_feed_a");
        }

        // The second rides up its track and counts only at the far end.
        let there = self.mech("trolley_b") > 0.99;
        let (_, secured) = self.step_cradle("cradle_b", "b", there && !fed_a && fed_b, false);
        let bare_b = !fed_a && fed_b && secured && there;
        if bare_b {
            self.set("c3_secured_b");
        }
        self.point("feed_b", bare_b);
        if bare_b && self.used("cut:feed_b") {
            self.cut_feed("feed_b", "c3_feed_b");
        }

        // Sedation: the needle is drawn back where all can see it, then falls into the cradle.
        if (bare_a || bare_b) && !down {
            g.serves = bare_b as u8;
            // The needle is already drawn when the cover opens: nobody cuts in one go.
            if g.count == 0.0 {
                g.count = WIND - DT;
            }
            g.count += DT;
            if g.count >= CYCLE {
                g.count = 0.0;
            }
        } else {
            g.count = 0.0;
        }
        let prop = if g.serves == 1 { "cradle_b" } else { "cradle_a" };
        let plate = self.cradle_plate(prop).unwrap_or_default();
        if g.count >= WIND && g.count - DT < WIND {
            self.sound("matron_needle", plate + Vec3::Y * 2.0);
        }
        if g.count >= FALL && g.count - DT < FALL {
            let d = self.s.player.pos - plate;
            self.sound("bolt_impact_soft", plate);
            if Vec3::new(d.x, 0.0, d.z).length() < NEEDLE && d.y.abs() < 2.0 {
                self.hurt(45.0, "the Matron");
            }
            if bare_a && !latched {
                g.lift = 4.0;
            }
        }
        let wind = g.count >= WIND && g.count < FALL;
        let fall = g.count >= FALL && g.count < FALL + 0.9;
        self.drive("needle_wind", wind as u8 as f32, 1.4);
        self.drive("needle_down", fall as u8 as f32, if fall { 7.0 } else { 1.2 });
        self.lights("c3_sedate", if wind || fall { 1.0 } else { 0.0 }, 0.3);
        self.drive("slack", down as u8 as f32, 0.35);

        // The ring turns to face what she is working on.
        let face = if !fed_a && self.mech("trolley_b") > 0.3 && !down {
            self.level
                .marks
                .get("matron")
                .map_or(0.0, |m| (plate.x - m[0]).atan2(plate.z - m[2] + 8.0))
                .clamp(-0.9, 0.9)
        } else {
            0.0
        };
        g.ring += (face - g.ring).clamp(-0.4 * DT, 0.4 * DT);
        self.set_machine("matron", &g);
    }

    /// Whether the needle is drawn back and about to fall.
    pub fn needle_due(&self) -> bool {
        self.machine::<Matron>("matron").is_some_and(|g| g.count >= WIND - 0.1 && g.count < FALL + 0.3)
    }

    fn cut_feed(&mut self, point: &str, flag: &str) {
        if self.set(flag) {
            let at = self.point_pos(point).unwrap_or_default();
            self.sound("matron_feed_cut", at);
            self.emit(crate::Event::Quake(0.4));
            self.progress();
        }
    }

    /// Where her hum comes from and the word her sounds are chosen by.
    pub fn matron_voice(&self) -> Option<(Vec3, &'static str)> {
        self.machine::<Matron>("matron")?;
        let m = self.level.marks.get("matron")?;
        let at = Vec3::new(m[0], m[1] - 3.0, m[2]);
        let moving = |n: &str| self.s.mechs.get(n).is_some_and(|m| !m.pinned && (m.to - m.at).abs() > 0.01);
        let word = if self.is("c3_matron_down") {
            "die"
        } else if moving("screen_across") {
            "screen"
        } else if self.airless() && self.since("c3_vented") < 3.0 {
            "vent"
        } else if moving("arm_a") {
            "move"
        } else {
            "idle"
        };
        Some((at, word))
    }
}
