use super::Driver;
use anyhow::{Context, Result, bail};
use glam::Vec3;
use hc_sim::machines::usher::Mode;
use hc_sim::{Input, Kind, KitOp, Weapon};

impl Driver {
    pub fn chapter2(&mut self) -> Result<()> {
        self.walk(Vec3::new(11.0, 14.0, -27.5), 0.5)?;
        self.until("the garden", 3.0, |s| s.is("ch2_out"))?;
        self.sundial()?;
        self.walk(Vec3::new(6.0, 14.0, -44.0), 0.5)?;
        // Table seven, then the man at the next one.
        self.walk(Vec3::new(9.0, 14.0, -48.0), 0.3)?;
        self.until("the seat", 3.0, |s| s.is("ch2_seat"))?;
        self.walk(Vec3::new(3.0, 14.0, -48.6), 0.4)?;
        self.until("Ivo", 3.0, |s| s.is("ch2_met_ivo"))?;
        self.take("arc_cutter")?;
        self.until("the feeds", 3.0, |s| s.is("ch2_has_cutter"))?;
        self.spool_in_booth()?;
        self.feeds()?;
        if self.sim.level.point("spool_play").is_some() {
            self.until("the spool", 40.0, |s| s.point_on("spool_play"))?;
            self.use_point("spool_play")?;
        }
        self.until("the record", 120.0, |s| s.is("ch2_gallery_open"))?;
        self.walk(Vec3::new(20.5, 14.0, -44.0), 0.5)?;
        self.until("the balcony", 5.0, |s| s.is("ch2_balcony"))?;
        // Watch it follow the lamp and go home.
        self.until("the lamp cart", 40.0, |s| s.is("ch2_cart_sent") && s.count("ch2_cart") == 0.0)?;
        self.until("the Usher to sit", 60.0, |s| s.usher("usher1").is_some_and(|u| u.mode == Mode::Seated))?;
        self.usher()?;
        self.use_point("lift_call")?;
        self.until("the lift to come", 10.0, |s| s.is("ch2_lift_here"))?;
        self.walk(Vec3::new(43.0, 11.6, -46.4), 0.5)?;
        self.walk(Vec3::new(46.0, 11.6, -46.4), 0.5)?;
        self.until("the service lift", 60.0, |s| s.level.id != "ch2")
    }

    /// Wind the garden's sun to evening and bolt the winch before it runs back.
    pub(super) fn sundial(&mut self) -> Result<()> {
        self.walk(Vec3::new(7.9, 14.0, -34.3), 0.2)?;
        self.equip(Weapon::Driver)?;
        for _ in 0..3 {
            self.use_point("sun_crank")?;
            let pin = self.sim.point_pos("sun_pin").context("no pin")?;
            for _ in 0..80 {
                if self.sim.pinned("sun_pin") {
                    break;
                }
                let turn = self.turn_to(pin);
                let fire = self.aimed(pin, 0.6) && !self.sim.last.fire;
                self.tick(Input { turn, fire, ..Default::default() })?;
            }
            if self.sim.pinned("sun_pin") && self.sim.mech("garden_sun") > 0.97 {
                return self.until("the dining doors", 5.0, |s| s.is("ch2_doors"));
            }
            if self.sim.pinned("sun_pin") {
                self.pull("sun_pin")?;
            }
            self.until("the sun to run back", 6.0, |s| s.mech("garden_sun") < 0.01)?;
        }
        bail!("{} could not pin the sun", self.clock())
    }

    /// Turn the projectionist's lamp, look from table seven, take what it shows.
    fn spool_in_booth(&mut self) -> Result<()> {
        self.walk(Vec3::new(19.4, 14.0, -58.8), 0.4)?;
        for _ in 0..3 {
            self.use_point("booth_lamp")?;
            self.wait(0.4)?;
        }
        self.walk(Vec3::new(9.0, 14.0, -48.0), 0.3)?;
        let panel = self.sim.point_pos("booth_panel").context("no panel")?;
        self.look(panel, 1.0)?;
        self.until("the panel", 3.0, |s| s.is("ch2_saw_panel"))?;
        self.lead_attendant()?;
        self.walk(Vec3::new(20.8, 14.0, -55.4), 0.4)?;
        self.use_point("booth_panel")?;
        self.wait(0.8)?;
        self.take("return_spool")?;
        self.kit(&[KitOp::Fit { part: Kind::ReturnSpool }])
    }

    /// Swing the booth's follow lamp by its handle until the pool is this far along its arc, then let go.
    pub(super) fn swing_lamp(&mut self, to: f32) -> Result<()> {
        let handle = if to > self.sim.mech("booth_swing") { "booth_swing_l" } else { "booth_swing_r" };
        let left = handle == "booth_swing_l";
        let at = self.sim.point_pos(handle).with_context(|| format!("no point {handle}"))?;
        self.walk(Vec3::new(19.9, 14.0, -55.6), 0.25)?;
        self.look(at, 0.5)?;
        for _ in 0..60 * 12 {
            let swing = self.sim.mech("booth_swing");
            if (left && swing >= to) || (!left && swing <= to) {
                return self.tick(Input::default());
            }
            let turn = self.turn_to(at);
            self.tick(Input { turn, use_key: true, ..Default::default() })?;
        }
        bail!("{} the follow lamp would not swing to {to}", self.clock())
    }

    /// Lead the attendant on the salon floor onto the plate that holds the panel's lock.
    fn lead_attendant(&mut self) -> Result<()> {
        self.swing_lamp(0.7)?;
        self.until("the panel's lock to let go", 10.0, |s| s.is("ch2_interlock"))
    }

    /// Hold the cutter on a marked point until it parts.
    fn sever_lead(&mut self, id: &str) -> Result<()> {
        self.equip(Weapon::Cutter)?;
        let at = self.sim.point_pos(id).with_context(|| format!("no point {id}"))?;
        self.look(at, 0.5)?;
        for _ in 0..60 * 5 {
            if self.sim.is_cut(id) {
                return self.wait(0.3);
            }
            let turn = self.turn_to(at);
            self.tick(Input { turn, fire: true, ..Default::default() })?;
        }
        bail!("{id} did not part")
    }

    /// Every lead is tried and the wrong ones mended, then the right one is left cut.
    fn feeds(&mut self) -> Result<()> {
        self.walk(Vec3::new(-10.6, 14.0, -52.6), 0.3)?;
        for f in ["a", "b"] {
            self.sever_lead(&format!("cut_{f}"))?;
            self.wait(3.0)?;
            self.use_point(&format!("jumper_{f}"))?;
            self.wait(1.0)?;
            if self.sim.is_cut(&format!("cut_{f}")) {
                bail!("the jumper did not mend {f}");
            }
        }
        // The speakers and the lift together: not enough until the lift is mended.
        self.sever_lead("cut_b")?;
        self.sever_lead("cut_c")?;
        self.wait(2.0)?;
        if self.sim.is("ch2_feeds_done") {
            bail!("finished with the lift dead");
        }
        self.use_point("jumper_c")?;
        self.wait(1.0)?;
        self.use_point("jumper_b")?;
        self.wait(1.0)?;
        self.sever_lead("cut_c")?;
        self.until("quiet", 3.0, |s| s.is("ch2_feeds_done"))
    }

    /// A flare to draw it, a bolt through its wheel, the cutter on its tether.
    fn usher(&mut self) -> Result<()> {
        self.walk(Vec3::new(21.4, 14.0, -37.2), 0.4)?;
        self.walk(Vec3::new(27.8, 11.6, -37.2), 0.5)?;
        for _ in 0..3 {
            self.shoot(Weapon::Flare, Vec3::new(31.0, 11.6, -42.0))?;
            self.until("the Usher at the flare", 12.0, |s| {
                s.usher("usher1").is_some_and(|u| {
                    u.mode == Mode::Follow
                        && !u.person
                        && u.speed == 0.0
                        && (u.pos - Vec3::new(u.home[0], u.home[1], u.home[2])).length() > 2.0
                })
            })?;
            let at = self.sim.point_pos("usher1_wheel").context("no wheel")?;
            self.shoot(Weapon::Driver, at)?;
            if self.sim.pinned("usher1_wheel") {
                break;
            }
            self.note("missed the wheel");
            self.wait(12.0)?;
        }
        if !self.sim.pinned("usher1_wheel") {
            bail!("could not bolt the Usher's wheel");
        }
        let u = self.sim.usher("usher1").context("no usher")?;
        let (sin, cos) = u.yaw.to_radians().sin_cos();
        let (ahead, side) = (Vec3::new(sin, 0.0, cos), Vec3::new(cos, 0.0, -sin));
        self.walk(u.pos + side * 1.6, 0.4)?;
        self.walk(u.pos - ahead * 1.25, 0.3)?;
        self.sever_lead("usher1_tether")?;
        self.until("the Usher to stop for good", 3.0, |s| s.is("usher1_down"))
    }
}
