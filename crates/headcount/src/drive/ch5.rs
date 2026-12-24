use super::Driver;
use anyhow::{Result, bail};
use glam::{Vec2, Vec3};
use hc_sim::machines::captain::{BLOW, Captain, HOUSINGS, SENSOR_HULL, SENSOR_POST, SETTLED, WARN};
use hc_sim::{Input, Kind, Weapon};

fn deck(x: f32, z: f32) -> Vec3 {
    Vec3::new(x, 0.0, z)
}

impl Driver {
    pub fn chapter5(&mut self) -> Result<()> {
        self.customs()?;
        self.shutter()?;
        self.windbreaks()?;
        self.brake()?;
        self.drive_one()?;
        self.drive_two()?;
        self.aboard()
    }

    /// One is missing: hold each of the three windows in the viewer until it has been searched.
    pub(super) fn search_the_decks(&mut self) -> Result<()> {
        self.use_point("deck_viewer")?;
        for mark in ["look_arrivals", "look_garden", "look_muster"] {
            let at = self.sim.level.paths[mark][0];
            let seen = format!("{mark}_seen");
            for _ in 0..60 * 30 {
                // Over the empty seats of Arrivals something comes to look back: stay until it has been and gone.
                let gone = mark != "look_arrivals" || self.sim.count("face") >= 5.6;
                if self.sim.is(&seen) && gone {
                    break;
                }
                let turn = self.turn_to(at);
                self.tick(Input { turn, ..Default::default() })?;
            }
            if mark == "look_garden" {
                self.until("the table to fill", 4.0, |s| s.is("garden_seated"))?;
                self.wait(3.0)?;
            }
        }
        self.until("the search to end", 25.0, |s| s.is("searched") && !s.s.talk.busy())?;
        self.tick(Input { use_key: true, ..Default::default() })?;
        self.wait(0.2)
    }
    /// Stand by the claim belt until her own case stops there, and take the tag off it.
    pub(super) fn take_tag(&mut self) -> Result<()> {
        self.steer(deck(29.0, -2.2), false)?;
        self.steer(deck(26.9, -1.9), false)?;
        self.until("the case to stop by her", 30.0, |s| s.point_on("jo_tag"))?;
        self.use_point("jo_tag")?;
        self.until("the tag to come off", 1.0, |s| s.is("jo_tag_taken"))?;
        self.steer(deck(29.0, -2.2), false)?;
        self.steer(deck(29.0, -0.5), false)
    }
    fn customs(&mut self) -> Result<()> {
        self.steer(deck(29.0, -0.5), false)?;
        self.until("the customs hall", 3.0, |s| s.is("entered_customs"))?;
        self.steer(deck(38.9, 4.0), false)?;
        self.search_the_decks()?;
        self.steer(deck(29.0, -0.5), false)?;
        self.take_tag()?;
        self.use_point("manual_post")?;
        // What lies on the counters is not needed; a full case may refuse it.
        self.steer(deck(27.0, 4.0), false)?;
        self.steer(deck(23.0, 5.2), false)?;
        let _ = self.take("customs_medkit");
        self.steer(deck(35.2, 5.2), false)?;
        let _ = self.take("release_card");
        self.steer(deck(37.4, 5.2), false)?;
        let _ = self.take("rec_8");
        self.steer(deck(31.0, 5.2), false)?;
        self.steer(deck(31.0, 9.5), false)?;
        if self.low() {
            self.restock("supply_customs", deck(19.6, 9.5))?;
            self.steer(deck(31.0, 9.5), false)?;
        }
        self.steer(deck(32.8, 10.0), false)?;
        self.fill()?;
        self.use_point("ground_lamp")?;
        self.until("the shutter to lift", 4.0, |s| s.s.doors.get("bridge_door").is_some_and(|d| d.at > 0.9))?;
        self.steer(deck(30.0, 12.8), false)?;
        self.steer(deck(30.0, 17.0), false)?;
        self.until("the bridge", 2.0, |s| s.is("bridge_reached"))
    }

    fn low(&self) -> bool {
        let k = &self.sim.s.kit;
        k.count(Kind::Flare) + k.loaded[1] < 2 || k.count(Kind::Bolt) + k.loaded[0] < 1
    }

    /// Walk to a cabinet and take what it will give.
    fn restock(&mut self, cabinet: &str, stand: Vec3) -> Result<()> {
        self.steer(stand, false)?;
        self.use_point(cabinet)?;
        self.fill()
    }

    fn captain(&self) -> Captain {
        self.sim.machine::<Captain>("captain").unwrap_or_default()
    }

    /// Wait for the windbreaks to stop after a blast.
    fn calm(&mut self) -> Result<()> {
        for _ in 0..60 * 20 {
            let c = self.captain().clock;
            if (SETTLED..SETTLED + 0.3).contains(&c) {
                return Ok(());
            }
            self.tick(Input::default())?;
        }
        bail!("no calm")
    }

    fn shutter(&mut self) -> Result<()> {
        self.mend()?;
        if self.low() {
            self.restock("supply_bridge1", deck(27.6, 31.0))?;
        }
        self.steer(deck(28.5, 34.5), false)?;
        self.heat(SENSOR_POST)?;
        self.until("the emergency shutter", 4.0, |s| s.s.doors.get("emergency_shutter").is_some_and(|d| d.at > 0.9))
    }

    /// Fire a flare in an arc that comes down on a sensor.
    fn heat(&mut self, sensor: Vec3) -> Result<()> {
        for _ in 0..3 {
            if self.sim.s.kit.loaded[1] == 0 && self.sim.s.kit.count(Kind::Flare) == 0 {
                bail!("{} no flares left", self.clock());
            }
            self.equip(Weapon::Flare)?;
            let eye = self.sim.s.player.eye();
            let d = sensor + Vec3::Y * 0.2 - eye;
            let flat = Vec2::new(d.x, d.z).length();
            let mut pitch = (d.y / flat).atan();
            for _ in 0..8 {
                let t = flat / (22.0 * pitch.cos());
                pitch = ((d.y - 0.8 * t + 4.5 * t * t) / flat).atan();
            }
            let along = Vec3::new(d.x, 0.0, d.z).normalize() * pitch.cos() + Vec3::Y * pitch.sin();
            self.shoot(Weapon::Flare, eye + along * 10.0)?;
            for _ in 0..150 {
                if self.sim.heat(sensor, 0.5).is_some() {
                    return Ok(());
                }
                self.tick(Input::default())?;
            }
        }
        bail!("{} could not heat the sensor at {sensor:.1}", self.clock())
    }

    /// From shelter to shelter between the blasts.
    fn windbreaks(&mut self) -> Result<()> {
        let lee = |at: f32| if at < 0.5 { 28.4 } else { 31.6 };
        let open = |at: f32| if at < 0.5 { 31.7 } else { 28.3 };
        self.calm()?;
        let one = self.sim.mech("wb1");
        self.steer(deck(30.7, 36.0), true)?;
        self.steer(deck(30.7, 38.2), true)?;
        self.steer(deck(30.0, 43.0), true)?;
        self.steer(deck(30.0, 45.0), true)?;
        self.steer(deck(lee(one), 47.3), true)?;
        self.until("past the shutter", 2.0, |s| s.is("s1_done"))?;
        self.mend()?;
        self.calm()?;
        let (one, two) = (self.sim.mech("wb1"), self.sim.mech("wb2"));
        self.steer(deck(open(one), 47.5), true)?;
        self.steer(deck(open(one), 50.3), true)?;
        self.steer(deck(lee(two), 53.3), true)?;
        self.calm()?;
        let two = self.sim.mech("wb2");
        self.steer(deck(open(two), 53.6), true)?;
        self.steer(deck(open(two), 56.6), true)?;
        self.steer(deck(29.2, 59.3), true)?;
        self.steer(deck(30.9, 61.2), true)?;
        self.steer(deck(30.9, 64.0), true)
    }

    /// Step out from under a falling clamp. True while doing so.
    fn dodge(&mut self) -> Result<bool> {
        let c = self.captain();
        let p = self.sim.s.player.pos;
        if !c.threatens(p) {
            // The blast: down behind the nearer housing until it has gone over.
            if !self.sim.is("s2_done") || self.sim.is("captain_dead") || !(WARN..BLOW + 0.1).contains(&c.clock) {
                return Ok(false);
            }
            let lees = HOUSINGS.map(|h| h - Vec3::Z * 0.8).into_iter().chain([deck(29.2, 61.6)]);
            // The windbreak only helps from its north side.
            let to = lees
                .filter(|l| (l.z < 62.8) == (p.z < 62.8))
                .min_by(|a, b| a.distance(p).total_cmp(&b.distance(p)))
                .unwrap_or(p);
            let i = if (to - p).length() > 0.3 { self.toward(to, true) } else { Input::default() };
            self.tick(i)?;
            return Ok(true);
        }
        let i = self.toward(deck(p.x, c.target.z - 2.8), true);
        self.tick(i)?;
        Ok(true)
    }

    fn brake(&mut self) -> Result<()> {
        let stand = deck(29.0, 65.57);
        if self.low() {
            self.steer(deck(30.9, 61.2), false)?;
            self.restock("supply_bridge2", deck(27.6, 58.2))?;
            self.steer(deck(29.2, 59.3), false)?;
            self.steer(deck(30.9, 61.2), false)?;
            self.steer(deck(30.9, 64.0), false)?;
        }
        self.heat(SENSOR_HULL)?;
        self.equip(Weapon::Driver)?;
        for _ in 0..60 * 120 {
            if self.sim.is("s2_done") {
                return Ok(());
            }
            if self.sim.pinned("brake_pin") && self.sim.mech("gangway") < 0.999 {
                self.pull("brake_pin")?;
                continue;
            }
            if self.dodge()? {
                continue;
            }
            if (self.sim.s.player.pos - stand).length() > 0.4 {
                let i = self.toward(stand, false);
                self.tick(i)?;
                continue;
            }
            if self.sim.heat(SENSOR_HULL, 0.5).is_none() {
                self.heat(SENSOR_HULL)?;
                self.equip(Weapon::Driver)?;
                continue;
            }
            if self.sim.s.kit.loaded[0] == 0 {
                self.equip(Weapon::Driver)?;
                continue;
            }
            let Some(pin) = self.sim.point_pos("brake_pin") else { bail!("no brake pin") };
            let turn = self.turn_to(pin);
            let fire = self.sim.mech("gangway") >= 0.999 && self.aimed(pin, 0.5) && !self.sim.last.fire;
            self.tick(Input { turn, fire, ..Default::default() })?;
        }
        bail!("{} could not pin the brake", self.clock())
    }

    /// Bridge a drive's lamps with the bypass from where the player stands.
    fn lamps(&mut self, point: &str, flag: &str, stand: Vec3) -> Result<()> {
        self.equip(Weapon::Cutter)?;
        for _ in 0..60 * 30 {
            if self.sim.is(flag) {
                return Ok(());
            }
            if self.dodge()? {
                continue;
            }
            if (self.sim.s.player.pos - stand).length() > 0.35 {
                let i = self.toward(stand, false);
                self.tick(i)?;
                continue;
            }
            let Some(at) = self.sim.point_pos(point) else { bail!("no point {point}") };
            let turn = self.turn_to(at);
            let tool = self.aimed(at, 2.0) && !self.sim.last.tool;
            self.tick(Input { turn, tool, ..Default::default() })?;
        }
        bail!("{} could not bridge {point}", self.clock())
    }

    fn cut(&mut self, point: &str, stand: Vec3) -> Result<()> {
        for _ in 0..60 * 90 {
            if self.sim.is_cut(point) {
                return self.wait(0.3);
            }
            if self.dodge()? {
                continue;
            }
            if (self.sim.s.player.pos - stand).length() > 0.35 {
                let i = self.toward(stand, false);
                self.tick(i)?;
                continue;
            }
            if self.sim.heat(SENSOR_HULL, 0.5).is_none() && !self.sim.point_on(point) {
                self.heat(SENSOR_HULL)?;
                self.equip(Weapon::Cutter)?;
                continue;
            }
            let Some(at) = self.sim.point_pos(point) else { bail!("no point {point}") };
            let turn = self.turn_to(at);
            let fire = self.sim.point_on(point) && self.aimed(at, 2.0) && !self.sim.s.player.overheated;
            self.tick(Input { turn, fire, ..Default::default() })?;
        }
        bail!("{} could not cut {point}", self.clock())
    }

    fn drive_one(&mut self) -> Result<()> {
        self.steer(deck(29.2, 64.0), false)?;
        self.steer(deck(32.8, 64.0), false)?;
        self.lamps("lamps_01", "bridged01", deck(32.8, 65.9))?;
        self.cut("cut_01", deck(32.85, 67.23))
    }

    /// Its last arm bars the lane. Stand in reach until it lifts to strike, then run under it.
    fn past_the_arm(&mut self) -> Result<()> {
        let (wait, far) = (deck(31.4, 64.6), deck(30.6, 60.6));
        for _ in 0..60 * 40 {
            let p = self.sim.s.player.pos;
            if p.z < 61.2 {
                return Ok(());
            }
            let up = self.captain().slam >= 0.0 && self.sim.mech("bar") < 0.4;
            let lane = deck(30.9, 62.8);
            let to = match up {
                false => wait,
                true if p.z > 62.9 && (p.x - lane.x).abs() > 0.4 => deck(lane.x, p.z.min(64.2)),
                true => far,
            };
            let i = if (to - p).length() > 0.25 { self.toward(to, true) } else { Input::default() };
            self.tick(i)?;
        }
        bail!("{} never got past the arm", self.clock())
    }

    fn drive_two(&mut self) -> Result<()> {
        self.mend()?;
        self.steer(deck(32.8, 64.0), false)?;
        self.past_the_arm()?;
        self.mend()?;
        self.lamps("lamps_02", "bridged02", deck(30.4, 58.6))?;
        self.cut("cut_02", deck(30.4, 60.03))?;
        self.until("the Captain to stop", 3.0, |s| s.is("captain_dead"))
    }

    fn aboard(&mut self) -> Result<()> {
        self.steer(deck(30.9, 61.2), false)?;
        self.steer(deck(30.9, 64.0), false)?;
        self.steer(deck(29.0, 64.0), false)?;
        self.steer(deck(28.4, 69.0), false)?;
        self.until("the bell to be free", 15.0, |s| s.point_on("bell_rope"))?;
        self.use_point("bell_rope")?;
        self.until("the hatch", 10.0, |s| s.is("hatch_open"))?;
        self.steer(deck(30.0, 69.5), false)?;
        self.steer(deck(30.0, 77.0), false)?;
        self.until("the last of them", 60.0, |s| s.is("friends_counted"))?;
        self.steer(deck(30.0, 81.0), false)?;
        self.steer(deck(30.0, 88.0), false)?;
        self.until("Mara", 20.0, |s| s.said("mara_bag") && s.is("bag_down"))?;
        self.steer(deck(30.0, 93.5), false)?;
        self.steer(deck(34.0, 95.0), false)?;
        self.until("to be aboard", 3.0, |s| s.is("boarded"))?;
        self.steer(deck(38.0, 95.4), false)?;
        for _ in 0..60 * 60 {
            if self.sim.s.finished {
                return Ok(());
            }
            let turn = self.turn_to(Vec3::new(36.9, 4.05, 83.65));
            self.tick(Input { turn, ..Default::default() })?;
        }
        bail!("{} the ship never let go", self.clock())
    }

    /// One tick's step straight toward a place on the deck.
    fn toward(&self, to: Vec3, run: bool) -> Input {
        let p = &self.sim.s.player;
        let d = (to - p.pos) * Vec3::new(1.0, 0.0, 1.0);
        let dir = d.normalize_or_zero() * (d.length() * 2.0).min(1.0);
        let fwd = Vec3::new(-p.yaw.sin(), 0.0, -p.yaw.cos());
        let turn = if d.length() > 0.8 { self.turn_to(Vec3::new(to.x, p.eye().y, to.z)) } else { [0.0; 2] };
        self.reflex(Input { walk: [dir.dot(p.right()), dir.dot(fwd)], turn, sprint: run, ..Default::default() })
    }

    /// Straight there. The deck moves under the walking grid's feet, so it is not used here.
    pub(super) fn steer(&mut self, to: Vec3, run: bool) -> Result<()> {
        for _ in 0..60 * 40 {
            if ((to - self.sim.s.player.pos) * Vec3::new(1.0, 0.0, 1.0)).length() < 0.3 {
                return Ok(());
            }
            let i = self.toward(to, run);
            self.tick(i)?;
        }
        bail!("{} never reached {to:.1} from {:.1}", self.clock(), self.sim.s.player.pos)
    }
}
