use super::Driver;
use anyhow::{Context, Result, bail};
use glam::Vec3;
use hc_sim::{Input, Kind, KitOp, Weapon};

impl Driver {
    pub fn chapter4(&mut self) -> Result<()> {
        // The laundry: the module, fitted, and a look over the rail.
        self.take("c4_bypass")?;
        self.kit(&[KitOp::Fit { part: Kind::Bypass }])?;
        self.take("c4_note_fire")?;
        self.walk(Vec3::new(32.0, 13.0, -25.2), 0.5)?;
        self.until("the hall seen", 3.0, |s| s.is("c4_saw_hall"))?;
        self.walk(Vec3::new(41.5, 13.0, -31.0), 0.5)?;
        self.walk(Vec3::new(51.2, 8.0, -31.0), 0.5)?;
        // Cabin C12, whose bar is pinned out of reach: the spool takes the pin through the vent.
        if self.sim.s.kit.is_fitted(Kind::ReturnSpool) {
            self.walk(Vec3::new(57.6, 8.0, -28.2), 0.25)?;
            let bar = self.sim.point_pos("c12_bar").context("no bar")?;
            self.equip(Weapon::Driver)?;
            self.look(bar, 0.5)?;
            self.tick(Input { tool: true, ..Default::default() })?;
            self.until("cabin C12", 4.0, |s| s.is("c4_c12_open"))?;
        }
        // The electrician's cabin, opened through its vent.
        self.walk(Vec3::new(63.2, 8.0, -26.5), 0.25)?;
        let release = self.sim.point_pos("c14_release").context("no release")?;
        // The crawler may have hold of us; try again once it lets go.
        for _ in 0..4 {
            if self.sim.is("c4_c14_open") {
                break;
            }
            self.until("to be let go", 10.0, |s| !s.s.player.held)?;
            self.shoot(Weapon::Driver, release)?;
        }
        self.until("cabin C14", 4.0, |s| s.is("c4_c14_open"))?;
        self.wait(1.5)?;
        self.walk(Vec3::new(61.3, 8.0, -30.4), 0.4)?;
        self.take("c4_grip")?;
        self.kit(&[KitOp::Fit { part: Kind::InsulatedGrip }])?;
        self.walk(Vec3::new(61.3, 8.0, -28.0), 0.5)?;
        // Cabin C16: a flare stuck on the sensor opens the stores.
        if self.sim.s.kit.has(Kind::ImpactCap) || self.sim.s.kit.is_fitted(Kind::ImpactCap) {
            self.walk(Vec3::new(67.6, 8.0, -28.2), 0.4)?;
            self.door("cabin_c_door")?;
            self.walk(Vec3::new(67.0, 8.0, -31.2), 0.4)?;
            if !self.sim.s.kit.is_fitted(Kind::ImpactCap) {
                self.kit(&[KitOp::Fit { part: Kind::ImpactCap }])?;
            }
            let at = self.sim.point_pos("c16_sensor").context("no sensor")?;
            self.equip(Weapon::Flare)?;
            self.shoot(Weapon::Flare, at)?;
            self.until("the emergency stores", 5.0, |s| s.is("c4_locker_open"))?;
            self.take("c4_locker_flares")?;
            self.walk(Vec3::new(67.6, 8.0, -28.0), 0.5)?;
        }
        self.door("hall_door")?;
        self.walk(Vec3::new(49.0, 8.0, -22.0), 0.6)?;
        // The dead drum on our own cell, then the two it turns back, pinned.
        self.walk(Vec3::new(48.0, 8.0, -13.0), 0.3)?;
        self.equip(Weapon::Cutter)?;
        let socket = self.sim.point_pos("drum3_socket").context("no socket")?;
        self.look(socket, 1.0)?;
        self.tick(Input { tool: true, ..Default::default() })?;
        self.wait(2.0)?;
        self.until("the third drum", 3.0, |s| s.is("c4_drum3_live"))?;
        self.set_drum("drum3", 0, "")?;
        self.set_drum("drum2", 0, "drum2_pin")?;
        self.set_drum("drum1", 1, "drum1_pin")?;
        // Ward One through door one, then the galley through door two. The choir whenever.
        self.use_point("cross_a_lever")?;
        self.use_point("tell_a")?;
        self.use_point("tell_b")?;
        self.escort("Ward One and Ward Two", &["a", "b"])?;
        self.use_point("cross_b_lever")?;
        self.use_point("tell_c")?;
        self.escort("the galley", &["c"])?;
        self.fill()?;
        self.until("the way back", 20.0, |s| s.is("c4_return"))?;
        // Back through the cabins.
        self.walk(Vec3::new(49.0, 8.0, -22.0), 0.6)?;
        if self.sim.s.doors.get("hall_door").is_none_or(|d| !d.open) {
            self.door("hall_door")?;
        }
        self.walk(Vec3::new(51.0, 8.0, -26.6), 0.5)?;
        self.still("usher4_wheel", "usher4_jammed")?;
        self.still("orderly4_joint", "orderly4_jammed")?;
        self.use_point("gallery4_crank")?;
        self.until("the shutter", 5.0, |s| s.is("c4_wound"))?;
        self.wait(1.5)?;
        self.walk(Vec3::new(72.0, 8.0, -26.6), 0.6)?;
        self.walk(Vec3::new(74.0, 8.0, -13.0), 0.6)?;
        self.walk(Vec3::new(73.4, 8.0, -5.6), 0.5)?;
        self.until("the two answers", 70.0, |s| s.said("c4_mara_two"))?;
        self.until("it still answering", 20.0, |s| s.point_on("lead_yellow"))?;
        self.cut_lead("yellow")?;
        self.until("the speaker cut", 2.0, |s| s.is("c4_pa_cut"))?;
        self.walk(Vec3::new(73.4, 8.0, -5.4), 0.4)?;
        self.until("her asking", 100.0, |s| s.point_on("give_radio"))?;
        self.use_point("give_radio")?;
        self.until("the stair", 30.0, |s| s.is("c4_open"))?;
        self.walk(Vec3::new(74.0, 8.0, 1.0), 0.5)?;
        self.walk(Vec3::new(74.0, 8.0, 6.4), 0.5)
            .or_else(|e| if self.sim.level.id == "ch4" { Err(e) } else { Ok(()) })?;
        self.until("Customs", 60.0, |s| s.level.id != "ch4")
    }

    /// Step up to the back of the muster desk and hold the cutter on one of its leads until it parts.
    pub(super) fn cut_lead(&mut self, colour: &str) -> Result<()> {
        let id = format!("lead_{colour}");
        let at = self.sim.point_pos(&id).context("no lead")?;
        self.walk(Vec3::new(at.x, 8.0, at.z - 1.1), 0.25)?;
        self.equip(Weapon::Cutter)?;
        self.look(at, 1.0)?;
        for _ in 0..60 * 4 {
            if self.sim.is_cut(&id) {
                return Ok(());
            }
            let turn = self.turn_to(at);
            self.tick(Input { turn, fire: true, ..Default::default() })?;
        }
        bail!("{} could not cut {id}", self.clock())
    }

    /// See wards across, answering each one that stops: go to the children, call the choir again, go to the galley.
    fn escort(&mut self, what: &str, wards: &[&str]) -> Result<()> {
        for _ in 0..600 {
            if wards.iter().all(|k| self.sim.is(&format!("c4_in_{k}"))) {
                return Ok(());
            }
            let stopped =
                wards.iter().find(|k| self.sim.is(&format!("c4_stall_{k}")) && !self.sim.is(&format!("c4_moved_{k}")));
            match stopped {
                Some(&"b") => {
                    if self.sim.point_on("tell_b") {
                        self.use_point("tell_b")?;
                    }
                }
                Some(&k) => {
                    let lead = if k == "a" { "c4_sato_girl" } else { "c4_cook_1" };
                    let at = self.sim.s.actors.get(lead).context("no ward leader")?.pos;
                    self.walk(at, 2.2)?;
                }
                None => {}
            }
            self.wait(0.5)?;
        }
        bail!("{} waited too long for {what}", self.clock())
    }

    /// Turn a drum to a setting and, when asked, put a bolt through its joint before stepping away.
    fn set_drum(&mut self, drum: &str, to: u8, pin: &str) -> Result<()> {
        let lever = format!("{drum}_lever");
        let at = self.sim.point_pos(&lever).context("no lever")?;
        self.walk(Vec3::new(at.x, 8.0, at.z + 1.5), 0.4)?;
        if !pin.is_empty() {
            self.equip(Weapon::Driver)?;
        }
        for _ in 0..3 {
            if (self.sim.mech(drum) * 2.0).round() as u8 == to {
                break;
            }
            self.use_point(&lever)?;
            self.wait(1.2)?;
        }
        if (self.sim.mech(drum) * 2.0).round() as u8 != to {
            bail!("{} {drum} would not turn", self.clock());
        }
        if pin.is_empty() {
            return Ok(());
        }
        for _ in 0..3 {
            let p = self.sim.point_pos(pin).context("no pin point")?;
            self.shoot(Weapon::Driver, p)?;
            if self.sim.pinned(pin) {
                self.note(format!("pinned {pin}"));
                return Ok(());
            }
        }
        bail!("{} could not pin {pin}", self.clock())
    }

    /// Put a bolt into a machine's marked part, if it shows itself.
    fn still(&mut self, target: &str, flag: &str) -> Result<()> {
        for _ in 0..4 {
            if self.sim.is(flag) {
                break;
            }
            let Some(at) = self.sim.targets.iter().find(|t| t.id == target).map(|t| t.at) else { break };
            if !self.sim.phys.clear(self.sim.s.player.eye(), at) {
                break;
            }
            self.shoot(Weapon::Driver, at)?;
        }
        self.fill()
    }
}
