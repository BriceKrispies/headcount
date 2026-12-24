use super::Driver;
use anyhow::{Context, Result, bail};
use glam::Vec3;
use hc_sim::{Input, Kind, KitOp, Weapon};

impl Driver {
    pub fn chapter3(&mut self) -> Result<()> {
        // The lock and the tube.
        self.door("lock_door")?;
        self.walk(Vec3::new(23.7, 24.0, -58.0), 0.6)?;
        self.use_point("tube_pump")?;
        self.wait(1.5)?;
        self.walk(Vec3::new(23.7, 24.0, -64.0), 0.5)?;
        self.sneak_ward()?;
        self.plant()?;
        self.matron()
    }

    /// The tray brings it out; a bolt in the far wall takes it away from the plant door.
    fn sneak_ward(&mut self) -> Result<()> {
        self.until("the tray", 8.0, |s| s.is("c3_tray"))?;
        self.until("the Orderly to reach the tray", 25.0, |s| {
            s.orderly_voice("ward").is_some_and(|o| o.2 == "listen")
        })?;
        self.shoot(Weapon::Driver, Vec3::new(21.02, 25.6, -74.0))?;
        self.until("the Orderly to be drawn away", 25.0, |s| {
            s.orderly_voice("ward").is_some_and(|o| o.2 == "listen" && o.0.x < 30.0)
        })?;
        self.creep(Vec3::new(36.0, 24.0, -72.0), 0.4)?;
        // The isolation booth's release, up on the far wall, and the cap inside.
        let release = self.sim.point_pos("iso_release").context("no release")?;
        self.shoot(Weapon::Driver, release)?;
        self.until("the isolation booth", 3.0, |s| s.is("c3_iso_open"))?;
        self.creep(Vec3::new(29.6, 24.0, -77.2), 0.4)?;
        self.take("c3_impact_cap")?;
        self.creep(Vec3::new(29.6, 24.0, -77.2), 0.4)?;
        self.creep(Vec3::new(38.0, 24.0, -70.0), 0.4)?;
        self.sever("door_tape")?;
        self.walk(Vec3::new(41.0, 24.0, -70.0), 0.6)?;
        self.until("the plant", 3.0, |s| s.is("c3_in_plant"))
    }

    fn plant(&mut self) -> Result<()> {
        self.ring_the_line()?;
        if self.sim.level.point("line_lever").is_some() {
            self.wait(0.6)?;
            self.quietly_use("line_lever", Vec3::new(53.3, 24.0, -76.0))?;
        }
        self.until("the line", 5.0, |s| s.is("c3_line"))?;
        self.creep(Vec3::new(41.0, 24.0, -75.2), 0.3)?;
        self.take("c3_long_burn")?;
        self.kit(&[KitOp::Fit { part: Kind::LongBurn }])?;
        self.take("c3_flares_plant")?;
        // Off the Orderly's rail, so the shot brings it nowhere near.
        self.creep(Vec3::new(45.0, 24.0, -70.0), 0.5)?;
        self.flare_into("cradle_demo")?;
        self.until("the test stand", 25.0, |s| s.is("c3_theatre_open"))?;
        self.quietly_use("supply_plant", Vec3::new(52.5, 24.0, -63.6))?;
        self.fill()?;
        self.wait(2.0)?;
        self.creep(Vec3::new(49.0, 24.0, -76.5), 0.5)?;
        self.creep(Vec3::new(49.0, 24.0, -80.5), 0.5)
    }

    /// Creep to within reach, so that nothing but the thing itself is heard.
    fn quietly_use(&mut self, id: &str, from: Vec3) -> Result<()> {
        self.creep(from, 0.3)?;
        self.use_point(id)
    }

    /// Each turn brings the Orderly; a bolt into a far tank takes it off again before the next on the same spot.
    fn ring_the_line(&mut self) -> Result<()> {
        let clear = Vec3::new(50.5, 24.0, -69.0);
        self.quietly_use("valve_1", Vec3::new(53.3, 24.0, -74.0))?;
        self.creep(clear, 0.4)?;
        self.quietly_use("valve_2", Vec3::new(53.3, 24.0, -71.0))?;
        self.creep(clear, 0.4)?;
        self.draw_off()?;
        self.quietly_use("valve_2", Vec3::new(53.3, 24.0, -71.0))?;
        self.creep(clear, 0.4)
    }

    /// A bolt into the oxygen tank furthest from the selectors, and a wait until the Orderly is listening there.
    pub(super) fn draw_off(&mut self) -> Result<()> {
        self.shoot(Weapon::Driver, Vec3::new(44.0, 25.0, -63.1))?;
        self.until("the Orderly to be drawn to the tank", 20.0, |s| {
            s.orderly_voice("plant").is_some_and(|o| o.2 == "listen" && o.0.x < 49.0)
        })
    }

    fn flare_into(&mut self, cradle: &str) -> Result<()> {
        let at = self.sim.cradle_plate(cradle).context("no cradle")?;
        self.equip(Weapon::Flare)?;
        if self.sim.s.kit.loaded[Weapon::Flare as usize] == 0 {
            bail!("{} no flare left for {cradle}", self.clock());
        }
        self.shoot(Weapon::Flare, at + Vec3::Y * 0.2)
    }

    /// Hold the cutter on a feed until it parts.
    pub(super) fn sever(&mut self, id: &str) -> Result<()> {
        self.equip(Weapon::Cutter)?;
        let at = self.sim.point_pos(id).with_context(|| format!("no point {id}"))?;
        self.look(at, 1.5)?;
        let stand = self.sim.s.player.pos;
        for _ in 0..60 * 25 {
            if self.sim.is_cut(id) {
                return Ok(());
            }
            // Away from the needle, and back once it has fallen.
            let off = (self.sim.s.player.pos - stand).length();
            let plates: Vec<Vec3> = ["cradle_a", "cradle_b"].iter().filter_map(|c| self.sim.cradle_plate(c)).collect();
            let near =
                plates.iter().copied().min_by(|a, b| a.distance(stand).total_cmp(&b.distance(stand))).unwrap_or(stand);
            if id.starts_with("feed") && self.sim.needle_due() {
                let away = (stand - near) * Vec3::new(1.0, 0.0, 1.0);
                let i = if off < 0.9 {
                    self.stride(stand + away.normalize_or(Vec3::NEG_Z) * 1.4, false, Some(at))?
                } else {
                    Input::default()
                };
                self.tick(i)?;
                continue;
            }
            if off > 0.3 {
                let i = self.stride(stand, false, Some(at))?;
                self.tick(i)?;
                continue;
            }
            let turn = self.turn_to(at);
            self.tick(Input { turn, fire: true, ..Default::default() })?;
        }
        bail!("{} could not cut {id}", self.clock())
    }

    fn matron(&mut self) -> Result<()> {
        self.walk(Vec3::new(55.2, 24.0, -86.6), 0.4)?;
        self.until("the Matron", 40.0, |s| s.said("c3_mara_feeds"))?;
        self.flare_into("cradle_a")?;
        self.until("her arm", 8.0, |s| s.mech("arm_a") > 0.99)?;
        self.equip(Weapon::Driver)?;
        let latch = self.sim.point_pos("latch_a").context("no latch")?;
        self.look(latch, 0.5)?;
        self.tick(Input { fire: true, ..Default::default() })?;
        self.wait(0.5)?;
        if !self.sim.pinned("latch_a") {
            bail!("{} missed the latch", self.clock());
        }
        self.until("the first feed", 20.0, |s| s.is("c3_secured_a"))?;
        // Round to the head end, out of the needle's way.
        self.walk(Vec3::new(57.3, 24.0, -91.0), 0.5)?;
        self.walk(Vec3::new(56.1, 24.0, -91.95), 0.35)?;
        self.sever("feed_a")?;
        self.until("the air to go", 15.0, |s| s.is("c3_vented"))?;
        // The valve first: nothing runs without pressure.
        // North of the screen, which now stands across the straight way.
        self.go(Vec3::new(56.6, 24.0, -94.8), 0.6, true)?;
        self.go(Vec3::new(63.0, 24.0, -94.8), 0.7, true)?;
        self.walk(Vec3::new(65.8, 24.0, -95.2), 0.5)?;
        self.use_point("air_valve")?;
        self.until("the air", 6.0, |s| s.is("c3_air_back"))?;
        self.walk(Vec3::new(62.0, 24.0, -76.0), 0.6)?;
        self.use_point("supply_lockbay")?;
        self.use_point("air_station_lockbay")?;
        self.fill()?;
        self.walk(Vec3::new(63.0, 24.0, -84.4), 0.4)?;
        self.flare_into("cradle_b")?;
        self.pin_lever("winch", "winch_pin")?;
        self.until("the second feed", 40.0, |s| s.is("c3_secured_b"))?;
        self.walk(Vec3::new(63.0, 24.0, -94.6), 0.5)?;
        self.walk(Vec3::new(60.4, 24.0, -94.7), 0.35)?;
        self.sever("feed_b")?;
        self.until("the ward to wake", 8.0, |s| s.is("c3_waking"))?;
        self.wait(3.0)?;
        self.walk(Vec3::new(70.5, 24.0, -87.0), 0.6)?;
        self.walk(Vec3::new(74.5, 24.0, -87.0), 0.5)
            .or_else(|e| if self.sim.level.id == "ch3" { Err(e) } else { Ok(()) })?;
        self.until("Chapter 4", 30.0, |s| s.level.id != "ch3")
    }
}
