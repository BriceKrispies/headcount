//! The Captain: the docking machinery. It shuts its rescue shutters unless it feels heat, blasts the bridge with
//! pressure, lets its gangway out and hauls it back, and strikes at whoever works within reach of its clamps.

use crate::DT;
use crate::sim::{Event, Sim};
use glam::Vec3;
use serde::{Deserialize, Serialize};

/// Where it stands: the deck under the lens, facing north up the bridge.
pub const AT: Vec3 = Vec3::new(30.0, 0.0, 78.0);
/// The three rescue sensors: the customs shutter's, the bridge shutter's and its own.
pub const SENSOR_CUSTOMS: Vec3 = Vec3::new(31.9, 1.3, 13.1);
pub const SENSOR_POST: Vec3 = Vec3::new(33.0, 1.1, 40.9);
pub const SENSOR_HULL: Vec3 = Vec3::new(33.62, 1.65, 77.55);
/// Where its right jaw holds the rail once the brake is pinned.
pub const BITE: Vec3 = Vec3::new(33.75, 1.0, 72.5);

/// One pressure pulse: calm, then a warning, then the blast.
pub const CYCLE: f32 = 7.0;
pub const WARN: f32 = 4.5;
pub const BLOW: f32 = 6.0;
/// The windbreaks have finished sliding by this far into the calm.
pub const SETTLED: f32 = 2.0;
/// The clamp hangs this long over the place before it falls.
pub const WIND: f32 = 1.3;
pub const SLAM_RADIUS: f32 = 1.5;
pub const WINDBREAKS: [(&str, f32); 4] = [("wb0", 37.0), ("wb1", 49.0), ("wb2", 55.0), ("wb3", BAR.z)];
/// Where its last arm lies across the deck: the one lane beside the windbreak that does not move.
pub const BAR: Vec3 = Vec3::new(31.8, 0.6, 62.8);

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Captain {
    /// Seconds into the present pulse, and how many have gone.
    pub clock: f32,
    pub cycle: u32,
    /// Seconds into a strike; below zero between them.
    pub slam: f32,
    pub target: Vec3,
    /// Seconds someone has stood within reach.
    pub near: f32,
    /// Seconds of being pushed by a blast.
    pub push: f32,
    /// Seconds into letting out and hauling back the gangway.
    pub gang: f32,
    /// The horn has sounded for the blast that is coming.
    pub warned: bool,
}

impl Captain {
    pub fn new() -> Captain {
        Captain { slam: -1.0, ..Default::default() }
    }
    /// Whether the clamp is on its way down at a place.
    pub fn threatens(&self, p: Vec3) -> bool {
        self.slam >= 0.0
            && self.slam < WIND + 0.1
            && Vec3::new(p.x - self.target.x, 0.0, p.z - self.target.z).length() < SLAM_RADIUS + 0.7
    }
}

/// The middle of a windbreak that has slid to `at`.
pub fn windbreak_x(at: f32) -> f32 {
    AT.x - 4.0 + 8.0 * at
}

/// The north ends of the two return drives: the housing breaks the blast for whoever gets down behind it.
pub const HOUSINGS: [Vec3; 2] = [Vec3::new(30.85, 0.0, 65.45), Vec3::new(32.55, 0.0, 58.25)];

impl Sim {
    /// Whether the blast from the south would pass over a place.
    pub fn sheltered(&self, p: Vec3) -> bool {
        let lee = |z: f32| z - p.z > 0.0 && z - p.z < 4.2;
        let shut = self.s.doors.get("emergency_shutter").is_none_or(|d| d.at < 0.4);
        WINDBREAKS.iter().any(|(n, z)| lee(*z) && (p.x - windbreak_x(self.mech(n))).abs() < 3.8)
            || shut && lee(44.0)
            || HOUSINGS.iter().any(|h| (0.0..2.4).contains(&(h.z - p.z)) && (p.x - h.x).abs() < 1.0)
    }

    /// A rescue cup takes a flare that comes near it, and keeps it.
    fn catch_flares(&mut self) {
        for f in &mut self.s.flares {
            for c in [SENSOR_CUSTOMS, SENSOR_POST, SENSOR_HULL] {
                let cup = c + Vec3::Y * 0.05;
                if f.on.is_none() && (f.pos - cup).length() < 1.8 && f.pos != cup {
                    (f.pos, f.vel, f.rest) = (cup, Vec3::ZERO, true);
                }
            }
        }
    }

    pub fn step_captain(&mut self) {
        self.catch_flares();
        let Some(mut c) = self.machine::<Captain>("captain") else { return };
        if !self.is("bridge_reached") {
            return;
        }
        let dead = self.is("captain_dead");
        let hot = self.heat(SENSOR_HULL, 0.5).is_some();
        let open = if hot { 1.0 } else { 0.0 };
        if !dead && self.s.mechs.get("shutters").is_some_and(|m| m.to != open) {
            self.drive("shutters", open, 1.4);
            self.sound("captain_shutter", AT + Vec3::Y * 5.4);
        }
        if dead {
            self.drive("bar", 0.0, 0.5);
            self.set_machine("captain", &c);
            return;
        }
        self.pulse(&mut c);
        self.gangway(&mut c, hot);
        self.strike(&mut c);
        self.bar(&c);
        self.set_machine("captain", &c);
    }

    fn pulse(&mut self, c: &mut Captain) {
        let was = c.clock;
        c.clock += DT;
        if c.clock >= CYCLE {
            c.clock -= CYCLE;
            // With one drive gone it no longer waits its turn.
            if self.is_cut("cut_01") || self.is_cut("cut_02") {
                c.clock += 1.5;
            }
            c.cycle += 1;
        }
        let passed = |t: f32| was < t && c.clock >= t;
        // The moving windbreaks change sides in the calm, and stop short of anyone standing in the way.
        for (k, (name, z)) in WINDBREAKS.iter().enumerate().skip(1).take(2) {
            let p = self.s.player.pos;
            let inway = (p.z - z).abs() < 0.8 && (26.0..34.0).contains(&p.x);
            let goal = ((c.cycle as usize + k) % 2) as f32;
            let at = self.mech(name);
            self.drive(name, if inway { at } else { goal }, 0.6);
        }
        let z = self.s.player.pos.z;
        let exposed = (26.0..43.8).contains(&z) || (44.6..if self.is("s2_done") { 70.0 } else { 57.5 }).contains(&z);
        if passed(WARN) && exposed {
            self.sound("captain_pulse_warn", AT + Vec3::Y * 5.4);
            self.sound("captain_horn", AT + Vec3::Y * 8.0);
            c.warned = true;
        }
        self.drive("light:pulse", if c.clock >= WARN && c.clock < BLOW + 1.0 { 1.0 } else { 0.0 }, 6.0);
        // Nobody is hit by a blast that was not announced to them.
        if passed(BLOW) && std::mem::take(&mut c.warned) && exposed {
            self.sound("captain_pulse", AT + Vec3::Y * 5.4);
            self.emit(Event::Quake(0.5));
            if !self.sheltered(self.s.player.pos) {
                c.push = 0.8;
                self.set("blown");
                self.hurt(14.0, "the pressure");
            }
        }
        if c.push > 0.0 {
            c.push -= DT;
            let (pos, _) = self.phys.walk(self.s.player.pos, 1.7, 0.3, Vec3::new(0.0, -0.01, -3.0 * DT));
            self.s.player.pos = pos;
        }
    }

    /// Hot, it lets the gangway out, holds it a moment and begins to haul it back. A pin stops it where it is.
    fn gangway(&mut self, c: &mut Captain, hot: bool) {
        if !self.is("s1_done") || self.pinned("brake_pin") {
            c.gang = 0.0;
            return;
        }
        if !hot {
            c.gang = 0.0;
            self.drive("gangway", 0.0, 0.45);
            return;
        }
        c.gang = (c.gang + DT) % 7.0;
        let (to, speed) = if c.gang < 4.8 { (1.0, 0.33) } else { (0.3, 0.45) };
        self.drive("gangway", to, speed);
    }

    /// With one drive cut, one arm is dead. The other lies across the deck, and has to be lifted to strike.
    fn bar(&mut self, c: &Captain) {
        let one = self.is_cut("cut_01") != self.is_cut("cut_02");
        let p = self.s.player.pos;
        // It does not come down on anyone who is already in the lane.
        let inway = (p.z - BAR.z).abs() < 0.66 && p.x > 29.6;
        let lying = self.s.mechs.get("bar").is_some_and(|m| m.to > 0.5);
        let down = one && c.slam < 0.0 && (!inway || lying && self.mech("bar") > 0.5);
        if down != lying {
            self.sound(if down { "captain_slam" } else { "captain_arm" }, BAR);
            if down {
                self.emit(Event::Quake(0.4));
            }
        }
        self.drive("bar", down as u8 as f32, if down { 1.6 } else { 3.0 });
    }

    fn strike(&mut self, c: &mut Captain) {
        let p = self.s.player.pos;
        let within = self.is("s1_done")
            && (if self.is("s2_done") { 56.0 } else { 61.8 }..70.0).contains(&p.z)
            && (26.0..34.0).contains(&p.x);
        if c.slam < 0.0 {
            c.near = if within { c.near + DT } else { 0.0 };
            // One arm doing two arms' work is slower to come back for more.
            let patience = match (self.is("one_arm"), self.is("s2_done")) {
                (true, _) => 3.6,
                (_, true) => 2.4,
                _ => 3.0,
            };
            if c.near > patience {
                (c.slam, c.near, c.target) = (0.0, 0.0, Vec3::new(p.x, 0.0, p.z));
                // The horn belongs to the blast alone. A strike is heard as the arm itself.
                self.sound("captain_arm", c.target + Vec3::Y * 4.0);
                self.set("saw_clamp");
            }
            return;
        }
        let was = c.slam;
        c.slam += DT;
        if was < WIND && c.slam >= WIND {
            self.sound("captain_slam", c.target);
            self.emit(Event::Quake(0.8));
            self.emit(Event::Impact { at: c.target + Vec3::Y * 0.1, normal: Vec3::Y, what: "metal".into() });
            self.noise(c.target, 30.0);
            if Vec3::new(p.x - c.target.x, 0.0, p.z - c.target.z).length() < SLAM_RADIUS {
                self.hurt(25.0, "the clamp");
            }
        }
        if c.slam > WIND + 1.6 {
            c.slam = -1.0;
        }
    }
}
