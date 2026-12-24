use super::Driver;
use anyhow::{Context, Result, bail};
use glam::Vec3;
use hc_sim::porter::Mode;
use hc_sim::{Input, Kind, KitOp, Weapon};

impl Driver {
    pub fn chapter1(&mut self) -> Result<()> {
        self.to_arrivals()?;
        self.finish_arrivals()?;
        self.leave_arrivals()
    }

    pub fn to_arrivals(&mut self) -> Result<()> {
        self.take("work_order")?;
        self.take("cabin_medkit")?;
        self.take("flare_pistol")?;
        self.take("flares_1")?;
        self.door("gate_door")?;
        self.wait(3.0)?;
        // Light the tunnel, find the cable.
        self.walk(Vec3::new(-9.3, 0.0, -2.6), 0.4)?;
        self.shoot(Weapon::Flare, Vec3::new(-9.3, 0.4, -10.0))?;
        self.until("light in the tunnel", 6.0, |s| s.is("tunnel_lit"))?;
        self.use_point("gate_cable")?;
        self.walk(Vec3::new(-6.0, 0.0, -1.8), 0.6)?;
        self.until("the gate", 3.0, |s| s.is("entered_gate"))?;
        // Look at the case until Mara speaks.
        self.walk(Vec3::new(2.7, 0.0, 1.1), 0.4)?;
        for _ in 0..60 * 60 {
            if self.sim.is("noticed_case") {
                break;
            }
            let at = self.sim.point_pos("eli_tag").unwrap_or_default();
            let turn = self.turn_to(at);
            self.tick(Input { turn, ..Default::default() })?;
        }
        self.until("Mara", 12.0, |s| s.point_on("eli_tag"))?;
        self.use_point("eli_tag")?;
        self.until("the workshop to be unlocked", 30.0, |s| s.is("mara_turns") && !s.s.talk.busy())?;
        // On the way across the dark side of the hall, stop and watch what goes by behind the grille.
        self.walk(Vec3::new(-2.6, 0.0, -3.0), 0.5)?;
        self.look(Vec3::new(3.6, 1.8, -6.85), 8.0)?;
        self.until("the Porter's round", 20.0, |s| s.is("gate_porter_gone"))?;
        self.take("bolt_driver")?;
        self.take("locking_head")?;
        self.take("bolts_1")?;
        self.kit(&[KitOp::Fit { part: Kind::LockingHead }])?;
        self.use_point("blank_tags")?;
        self.walk(Vec3::new(5.0, 0.0, -9.9), 0.3)?;
        self.use_point("key_case")?;
        self.until("case 44 at the window", 25.0, |s| s.point_on("claim_key"))?;
        self.walk(Vec3::new(4.5, 0.0, -12.6), 0.3)?;
        self.use_point("claim_key")?;
        self.pin_lever("junction_lever", "junction_pin")?;
        self.until("the trolley", 15.0, |s| s.is("trolley_clear"))?;
        self.pull("junction_pin")?;
        self.fill()?;
        Ok(())
    }

    pub fn finish_arrivals(&mut self) -> Result<()> {
        self.walk(Vec3::new(2.4, 0.0, -24.0), 0.6)?;
        self.until("the Host", 20.0, |s| s.said("host_all_accounted"))?;
        self.porter()
    }

    fn leave_arrivals(&mut self) -> Result<()> {
        self.until("the boy", 25.0, |s| s.is("eli_calls"))?;
        self.wait(4.0)?;
        self.use_point("lift_recall")?;
        self.until("the lift's doors", 8.0, |s| s.is("lift_free"))?;
        self.walk(Vec3::new(16.0, 0.0, -27.5), 0.5)?;
        self.until("the lift", 25.0, |s| s.level.id != "ch1")
    }

    fn porter(&mut self) -> Result<()> {
        self.first_pass()?;
        self.second_pass()
    }

    /// Tie the tag to the case, hold the points, and see the clamp let it go.
    pub fn first_pass(&mut self) -> Result<()> {
        self.walk(Vec3::new(3.0, 0.0, -27.0), 0.6)?;
        self.use_point("spur_case")?;
        // Wait by the lever, out of reach of the rail.
        self.go(Vec3::new(10.9, 0.0, -31.2), 0.4, true)?;
        self.equip(Weapon::Driver)?;
        let (rail, spur) = self.sim.rails();
        let junction = rail.nearest(spur.pts[0]);
        let len = rail.length();
        for _ in 0..60 * 120 {
            let Some(p) = &self.sim.s.porter else {
                self.tick(Input::default())?;
                continue;
            };
            let before = (junction - p.s).rem_euclid(len);
            if self.sim.is("porter_broke_free") {
                return Ok(());
            }
            if p.mode == Mode::Rounds && before < 13.0 && before > 8.5 && !self.sim.pinned("switch_pin") {
                // The lever is within its reach: throw, get back, and pin it from there.
                self.use_point("switch_lever")?;
                self.go(Vec3::new(10.9, 0.0, -31.2), 0.7, true)?;
                let at = self.sim.point_pos("switch_pin").unwrap_or_default();
                self.shoot(Weapon::Driver, at)?;
            }
            self.watch_porter()?;
        }
        bail!("the clamp never had the Porter")
    }

    /// Go where the latch can be seen, bolt it, and let the case bring the Porter back.
    pub fn second_pass(&mut self) -> Result<()> {
        self.walk(Vec3::new(8.3, 0.0, -29.8), 0.25)?;
        let latch = self.sim.point_pos("clamp_pin").context("no latch")?;
        for _ in 0..4 {
            if self.sim.pinned("clamp_pin") {
                break;
            }
            self.shoot(Weapon::Driver, latch)?;
        }
        let mut caught = false;
        for _ in 0..60 * 120 {
            if self.sim.s.porter.as_ref().is_some_and(|p| matches!(p.mode, Mode::Trapped | Mode::Down)) {
                break;
            }
            let p = &self.sim.s.player;
            if p.tagged || p.held {
                caught = true;
            } else if std::mem::take(&mut caught) {
                // Once loose again, out of reach of the rail.
                self.go(Vec3::new(10.9, 0.0, -31.2), 0.7, true)?;
            }
            self.watch_porter()?;
        }
        self.until("the Porter to stop", 12.0, |s| s.is("porter_down"))
    }

    fn watch_porter(&mut self) -> Result<()> {
        let look = self.sim.porter_place().map_or(Vec3::ZERO, |p| p.0 - Vec3::Y * 2.0);
        let turn = self.turn_to(look);
        let i = self.reflex(Input { turn, ..Default::default() });
        self.tick(i)
    }
}
