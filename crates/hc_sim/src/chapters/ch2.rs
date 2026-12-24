//! Promenade: winter garden, dining salon, projection booth, electrical gallery, service lift.

use crate::DT;
use crate::kit::Weapon;
use crate::machines::usher::Mode;
use crate::sim::Sim;
use glam::Vec3;

const FEEDS: [&str; 3] = ["a", "b", "c"];
const USHER: &str = "usher1";
/// The attendant on the salon floor, which the booth's follow lamp leads about.
const FOLLOWER: &str = "usher2";
/// How much of its arc the follow lamp swings in a second, and how near the plate's middle counts as on it.
const SWING: f32 = 0.18;
const ON_PLATE: f32 = 0.8;
/// The argument at the empty table, as the Host keeps it running.
const ARGUMENT: [&str; 4] = ["ch2_arg1", "ch2_arg2", "ch2_arg3", "ch2_arg4"];

pub fn enter(s: &mut Sim) {
    s.set_mech("speakers", 1.0);
    for beam in ["light:beam1", "light:beam2", "light:beam3", "usher1_cart", "usher1_lamp_on", "panel"] {
        s.set_mech(beam, 0.0);
    }
    for f in FEEDS {
        s.set_mech(&format!("cut_{f}_live"), 0.0);
    }
    s.place_actor("ivo", "people/ivo", "ivo_table");
    s.say("ch2_mara_hear");
    s.start_usher(USHER, "usher_seat");
    for still in ["booth_swing", "usher2_lamp_on", "light:lock_green"] {
        s.set_mech(still, 0.0);
    }
    s.set_mech("usher2_onto", 1.0);
    s.set_mech("garden_sun", 0.0);
    s.task("Find Ivo in the dining salon", &["The salon is through the doors at the north end of the winter garden."]);
}

pub fn step(s: &mut Sim) {
    // The grilles lie flush: they are seen and not walked into.
    let level = s.level.clone();
    for g in level.solids.iter().filter(|g| g.id.starts_with("grate_")) {
        s.phys.set_solid(&g.id, false);
    }
    garden(s);
    sundial(s);
    salon(s);
    feeds(s);
    spool(s);
    booth(s);
    follow_lamp(s);
    gallery(s);
    lift(s);
}

fn garden(s: &mut Sim) {
    if s.within("garden") && s.set("ch2_out") {
        s.checkpoint("Promenade");
    }
    let out = s.since("ch2_out");
    if out > 1.0 {
        s.host("ch2_host_seat", 25.0);
    }
    if out > 8.0 && !s.is("ch2_eli") && !s.within("salon") && s.mech("garden_sun") < 0.1 {
        s.say_once("ch2_mara_rest");
    }
    if s.is("ch2_out") && (out > 15.0 || s.is("ch2_dinner")) && s.set("ch2_trees") {
        s.say("ch2_eli_trees");
        s.say("ch2_mara_stay");
    }
    if s.is("ch2_dinner") && s.set("ch2_eli") {
        for l in ["ch2_eli_booth", "ch2_eli_door"] {
            s.say(l);
        }
        if !s.is("ch2_met_ivo") {
            s.task(
                "Find Eli's booth",
                &[
                    "From his seat he could see the film window and the clock over the kitchen.",
                    "The booth has been taken out. Look at the floor for where the carpet changes.",
                    "The newer patch of carpet is beside the table with the speaker. Stand on it, then go to the man at that table.",
                ],
            );
        }
    }
}

/// How far over the sun must be for the rocket's shadow to lie on the cell at DINNER.
const EVENING: f32 = 0.97;

/// The dining doors go by the dial, the dial by a lamp on a rail, and the lamp by a winch that the Host lets run back.
/// Hold the winch with a bolt, or have no sun at all.
fn sundial(s: &mut Sim) {
    let dial = Vec3::new(10.8, 14.8, -34.0);
    if s.struck("sun_shot", Weapon::Driver) && s.set("ch2_sun_out") {
        s.sound("bolt_impact_metal", dial + Vec3::Y * 2.5);
        s.sound("plate", dial);
        s.point("sun_shot", false);
        s.point("sun_crank", false);
        s.lights("g_morning", 0.12, 0.6);
    }
    let out = s.is("ch2_sun_out");
    let held = s.pinned("sun_pin");
    let turning = s.winding("sun_crank") > 0.0;
    if !out {
        let rest = if turning { 1.6 } else { (s.count("ch2_sun_rest") - DT).max(0.0) };
        s.count_to("ch2_sun_rest", rest);
        let far = s.mech("garden_sun");
        if turning {
            s.drive("garden_sun", 1.0, 1.0 / 6.0);
            let n = s.count("ch2_sun_click") + DT;
            s.count_to("ch2_sun_click", if n > 0.55 { 0.0 } else { n });
            if n > 0.55 {
                s.sound(if held { "ui_deny" } else { "wheel_turn" }, dial - Vec3::X * 2.0);
            }
            if held && n > 0.55 {
                s.emit(crate::sim::Event::Cue("pinned".into()));
            }
        } else if rest == 0.0 && far > 0.0 && !held {
            if s.set("ch2_sun_back") {
                s.say("ch2_host_early");
            }
            if s.mech("garden_sun") > 0.9 && s.count("ch2_sun_let") == 0.0 {
                s.sound("lever_return", dial - Vec3::X * 2.0);
                s.count_to("ch2_sun_let", 1.0);
            }
            s.drive("garden_sun", 0.0, 1.0 / 3.0);
        }
        if far < 0.5 {
            s.count_to("ch2_sun_let", 0.0);
        }
        s.lights("g_morning", 1.0 - 0.75 * far, 0.3);
    }
    let shade = out || s.mech("garden_sun") >= EVENING;
    let kept = if shade { s.count("ch2_shade") + DT } else { 0.0 };
    s.count_to("ch2_shade", kept);
    if kept > 0.6 && s.set("ch2_dinner") {
        s.sound("relay_click", dial);
        s.moot("ch2_host_seat");
        s.say(if out { "ch2_host_dark" } else { "ch2_host_dinner" });
        s.progress();
    }
    // Once Jo has been through they are of no more interest to the Host.
    let open = kept > 0.6 || s.is("ch2_in_salon");
    if open != s.is("ch2_doors") {
        s.lock("dining_door", !open);
        if open {
            s.set("ch2_doors");
            s.open_door("dining_door");
        } else {
            s.unset("ch2_doors");
            s.shut_door("dining_door");
        }
    }
    if s.since("ch2_out") > 4.0 && !s.is("ch2_dinner") && s.set("ch2_dial_task") {
        s.task(
            "Make it dinner time",
            &[
                "The doors to the salon keep the hours of the dial by the walk, and the dial goes by its lamp.",
                "The winch beside the dial winds the lamp along its rail. The doors stay open only while the shadow lies on DINNER.",
                "It runs back when you let go. Wind it to the end and put a bolt through the winch's lever before it does. Or shoot the lamp out.",
            ],
        );
    }
}

fn argue(s: &mut Sim) {
    for l in ARGUMENT {
        s.say(l);
    }
    s.count_to("ch2_arg", 0.0);
}

fn salon(s: &mut Sim) {
    let inside = s.within("salon");
    let near = (s.actor("ivo").pos - s.s.player.pos).length() < 3.2;
    if inside && s.set("ch2_in_salon") {
        s.say("ch2_ivo_please");
        argue(s);
        s.checkpoint("The salon");
    }
    let live = s.mech("speakers") > 0.5;
    if near {
        // Not over Ivo: the two at the table take it up again when Jo moves away.
        for l in ARGUMENT {
            s.moot(l);
        }
        s.count_to("ch2_arg", 26.0);
    } else if inside && live && !s.s.talk.busy() {
        let n = s.count("ch2_arg") + DT;
        s.count_to("ch2_arg", n);
        if n > 30.0 {
            argue(s);
        }
    }
    // It is the same fork every time, on the table and on the spool.
    if s.s.talk.t < 0.01 && matches!(s.s.talk.now.as_deref(), Some("ch2_arg4" | "ch2_ivo_ask")) {
        let at = s.level.mark("ivo_table").0 + glam::Vec3::new(1.5, 0.8, 0.0);
        s.sound("fork_drop", at);
    }
    if inside && s.is("ch2_eli") && !s.is("ch2_seat") && s.set("ch2_wall") {
        s.say("ch2_eli_was");
    }
    s.nudge("ch2_wall", 40.0, s.is("ch2_seat"), "ch2_eli_was_plain");
    if s.within("seat") && s.set("ch2_seat") {
        s.progress();
        // Whoever comes straight here still hears him found before he says which seat was his, and no directions to it.
        for l in ["ch2_eli_trees", "ch2_mara_stay"] {
            if s.s.talk.queue.iter().any(|q| q == l) {
                s.moot(l);
                s.answer(l);
            }
        }
        for l in ["ch2_eli_booth", "ch2_eli_door", "ch2_eli_was", "ch2_eli_was_plain"] {
            s.moot(l);
        }
        s.answer("ch2_jo_patch");
        s.answer("ch2_eli_seat");
        s.answer("ch2_eli_bag");
        s.checkpoint("Table seven");
    }
    if inside && near && s.set("ch2_met_ivo") {
        s.moot("ch2_ivo_please");
        // What Eli remembers waits until there is quiet for it; the carpet is no longer underfoot.
        s.moot("ch2_jo_patch");
        for l in ["ch2_eli_seat", "ch2_eli_bag"] {
            if s.s.talk.queue.iter().any(|q| q == l) {
                s.moot(l);
                s.set(&format!("{l}_held"));
            }
        }
        s.answer("ch2_ivo_hello");
        s.answer("ch2_ivo_cutter");
        s.actor("ivo").look = "player".into();
        s.task("Take the arc cutter", &["Ivo has put it on the table, beside the speaker."]);
    }
    if s.used("took:arc_cutter") && s.set("ch2_has_cutter") {
        s.moot("ch2_ivo_cutter");
        s.answer("ch2_ivo_feeds");
        s.checkpoint("The arc cutter");
        s.task(
            "Silence the speakers and keep the service lift powered",
            &[
                "Follow each coloured lead under the grille, from the junction board on the west wall to what it feeds.",
                "Blue goes to the lamps, red to the service lift, yellow to the speaker on the arguing table.",
                "Cut C, the yellow one, and leave B whole. If you cut the wrong one, clip the jumper under it.",
            ],
        );
    }
    s.nudge("ch2_has_cutter", 90.0, s.is("ch2_feeds_done"), "ch2_ivo_feeds_plain");
    // What Ivo does with his hands.
    let speaking =
        s.s.talk.now.as_deref().is_some_and(|l| l.starts_with("ch2_ivo") && s.content.lines[l].from == "ivo");
    let clip = if s.is("ch2_reveal") {
        None
    } else if s.is("ch2_spool_out") {
        Some("hold_receiver")
    } else if s.is("ch2_spool_fetch") {
        Some("kneel_work")
    } else {
        Some(if speaking { "talk_a" } else { "idle" })
    };
    if let Some(c) = clip {
        s.actor("ivo").play(c);
    }
}

fn feeds(s: &mut Sim) {
    for f in FEEDS {
        let cut_id = format!("cut_{f}");
        let jumper = format!("jumper_{f}");
        let jumped = format!("ch2_jumped_{f}");
        if s.used(&jumper) && s.s.cuts.remove(&cut_id).is_some() {
            s.set(&jumped);
            s.progress();
            s.sound("bypass_connect", s.point_pos(&jumper).unwrap_or_default());
        }
        let cut = s.is_cut(&cut_id);
        let warned = format!("ch2_warned_{f}");
        if cut {
            s.unset(&jumped);
            if s.set(&warned) {
                s.sound("breaker_throw", s.point_pos(&cut_id).unwrap_or_default());
                match f {
                    "a" => s.say("ch2_ivo_lamps"),
                    "b" => {
                        s.say_once("ch2_ivo_lift");
                    }
                    _ => {}
                }
                // A wrong lead: now he says the whole of it.
                if f != "c" && s.is("ch2_has_cutter") && !s.is("ch2_feeds_done") {
                    s.say_once("ch2_ivo_feeds_plain");
                }
            }
        } else {
            s.unset(&warned);
            match f {
                "a" => s.moot("ch2_ivo_lamps"),
                "b" => s.moot("ch2_ivo_lift"),
                _ => {}
            }
        }
        s.point(&jumper, cut);
        s.lights(&format!("feed_{f}"), if cut { 0.0 } else { 1.0 }, 0.3);
        s.set_mech(&format!("cut_{f}_live"), cut as u8 as f32);
    }
    let silent = s.is_cut("cut_c");
    s.set_mech("speakers", if silent { 0.0 } else { 1.0 });
    if silent {
        s.s.talk.queue.retain(|l| !ARGUMENT.contains(&l.as_str()));
        if s.s.talk.now.as_deref().is_some_and(|l| ARGUMENT.contains(&l)) {
            s.s.talk.now = None;
        }
    }
    s.board("lift_state", if s.is_cut("cut_b") { "NO POWER" } else { "SERVICE LIFT READY" });
    if s.is("ch2_has_cutter") && silent && !s.is_cut("cut_b") && s.set("ch2_feeds_done") {
        s.progress();
        s.moot("ch2_ivo_feeds");
        s.moot("ch2_ivo_feeds_plain");
        s.say("ch2_ivo_quiet");
        s.checkpoint("The feeds");
        s.task("Stay with Ivo", &["He is at the arguing table in the salon. Let him finish."]);
    }
}

/// Ivo pulls out what was under the table, Jo plays it, and the radio answers him.
///
/// A level with the use point `spool_play` on the receiver leaves the playing to Jo; without it Ivo does it.
fn spool(s: &mut Sim) {
    if s.after("ch2_feeds_done", 3.0, "ch2_spool_fetch") {
        s.say("ch2_ivo_spool");
    }
    let by_hand = s.level.point("spool_play").is_some();
    if s.since("ch2_spool_fetch") > 3.0 && s.said("ch2_ivo_spool") && s.set("ch2_spool_out") && by_hand {
        s.task("Play the spool", &["Ivo's receiver is on the arguing table. Press play."]);
    }
    let ready = s.is("ch2_spool_out") && !s.is("ch2_spool_play");
    if by_hand {
        s.point("spool_play", ready);
    }
    if ready && (!by_hand || s.used("spool_play")) && s.set("ch2_spool_play") {
        s.progress();
        for l in ["ch2_spool1", "ch2_spool2", "ch2_spool_boy"] {
            s.say(l);
        }
    }
    if s.said("ch2_spool_boy") && s.set("ch2_spool_done") {
        s.say("ch2_ivo_ask");
        s.say("ch2_eli_answer");
        // The spool has stopped, and the Host looks to see who heard it.
        s.s.host.want = 1.0;
    }
    if s.said("ch2_ivo_hand") && s.set("ch2_face_gone") {
        s.s.host.want = 0.0;
    }
    if s.said("ch2_eli_answer") && s.set("ch2_reveal") {
        let ivo = s.actor("ivo");
        ivo.play("reaction_still");
        ivo.look = "player".into();
        s.s.host.memory.insert("heard_the_spool".into());
    }
    if s.after("ch2_reveal", 3.0, "ch2_record") {
        s.say("ch2_ivo_hand");
        s.say("ch2_mara_record");
        s.say("ch2_mara_go");
    }
    // The way on opens while she is still speaking, so there is walking to do.
    if s.said("ch2_mara_record") && s.set("ch2_gallery_open") {
        s.say("ch2_ivo_gallery");
        s.sound(
            "door_slide_open",
            s.level.doors.iter().find(|d| d.id == "gallery_door").map_or_else(Default::default, |d| d.at),
        );
        s.checkpoint("The record");
        s.task(
            "Go through to the electrical gallery",
            &["The door on the east wall of the salon, under the sign SERVICE LIFT READY."],
        );
    }
    if s.since("ch2_gallery_open") > 6.0 {
        s.host("ch2_host_table", 30.0);
    }
    let shut = !s.is("ch2_gallery_open");
    s.lock("gallery_door", shut);
}

/// The lamp in the booth shows a panel; only table seven's chair looks straight at it through the port.
fn booth(s: &mut Sim) {
    if s.used("booth_lamp") {
        let aim = (s.count("booth_aim") as u32 + 1) % 4;
        s.count_to("booth_aim", aim as f32);
        for k in 1..4 {
            s.lights(&format!("beam{k}"), (k == aim) as u8 as f32, 0.15);
        }
        s.sound("relay_click", s.point_pos("booth_lamp").unwrap_or_default());
    }
    let panel = s.point_pos("booth_panel").unwrap_or_default();
    if !s.is("ch2_saw_panel") && s.count("booth_aim") == 3.0 && s.within("seat") && s.sees(panel, 20.0, 8.0) {
        s.set("ch2_saw_panel");
        s.progress();
        s.say("ch2_jo_panel");
    }
    if s.is("ch2_panel_open") {
        s.moot("ch2_jo_panel");
        s.moot("ch2_jo_panel_plain");
    }
    let held = !s.is("ch2_interlock");
    if s.used("booth_panel") && s.is("ch2_saw_panel") {
        if held {
            s.set("ch2_locked");
            s.sound("ui_deny", panel);
            if !s.s.talk.busy() {
                s.say("ch2_jo_locked");
            }
        } else if s.set("ch2_panel_open") {
            s.drive("panel", 1.0, 2.0);
            s.sound("hatch_open", panel);
        }
    }
    // Lit but not yet seen from the chair, it answers a touch by asking where it is seen from.
    if s.used("booth_panel") && !s.is("ch2_saw_panel") && !s.s.talk.busy() {
        s.set("ch2_which");
        s.say("ch2_jo_which");
    }
    s.nudge("ch2_which", 35.0, s.is("ch2_saw_panel"), "ch2_jo_which_plain");
    s.nudge("ch2_saw_panel", 45.0, s.is("ch2_panel_open"), "ch2_jo_panel_plain");
    s.nudge("ch2_locked", 35.0, !held, "ch2_jo_locked_plain");
    let lit = s.count("booth_aim") == 3.0;
    let shut = (lit || s.is("ch2_saw_panel")) && !s.is("ch2_panel_open");
    s.point("booth_panel", shut);
}

/// The lamp at the booth's window throws a pool on the salon floor, and an attendant comes out to stand in it.
/// Stood on its plate, it holds the lock off the booth's panel.
fn follow_lamp(s: &mut Sim) {
    let lit = s.is("ch2_in_salon") && s.within("booth");
    if lit && s.set("ch2_follow") {
        s.start_usher(FOLLOWER, "usher2_bay");
    }
    if lit != (s.mech("usher2_lamp_on") > 0.5) {
        s.sound("relay_click", s.point_pos("booth_swing_l").unwrap_or_default());
    }
    s.set_mech("usher2_lamp_on", lit as u8 as f32);
    let at = s.mech("booth_swing");
    let to = if s.winding("booth_swing_l") > 0.0 {
        1.0
    } else if s.winding("booth_swing_r") > 0.0 {
        0.0
    } else {
        at
    };
    s.drive("booth_swing", to, SWING);
    let free = s.is("ch2_interlock");
    s.lights("lock_red", !free as u8 as f32, 0.2);
    s.lights("lock_green", free as u8 as f32, 0.2);

    let Some(mut u) = s.usher(FOLLOWER) else { return };
    // It is behind glass to be watched: it is never after anyone.
    u.cooldown = 2;
    s.set_machine(&format!("usher:{FOLLOWER}"), &u);
    s.step_usher(FOLLOWER);
    let Some(u) = s.usher(FOLLOWER) else { return };
    if lit && u.mode == Mode::Follow {
        if s.set("ch2_attendant_named") {
            // Over anything but his own word about the feeds, which the player needs whole.
            if s.s.talk.now.as_deref() == Some("ch2_ivo_feeds") {
                s.answer("ch2_ivo_attendant");
            } else {
                s.s.talk.interrupt("ch2_ivo_attendant");
            }
        }
    }
    if s.since("ch2_panel_open") > 3.0 && !s.s.talk.busy() {
        for l in ["ch2_eli_seat", "ch2_eli_bag"] {
            if s.is(&format!("{l}_held")) {
                s.say_once(l);
            }
        }
    }
    if lit || u.mode != Mode::Seated || s.within("usherbay") {
        s.open_door("usher_bay_door");
    } else {
        s.shut_door("usher_bay_door");
    }
    // Solid to walk into while the lamp is out. While it is lit Jo is behind glass, and a collider of its own
    // would stand between its eye and the light at its feet.
    let flat = |v: Vec3| Vec3::new(v.x, 0.0, v.z).length();
    let solid = !lit && flat(u.pos - s.s.player.pos) > 1.0;
    s.set_mech("usher2_solid", solid as u8 as f32);
    let plate = s.level.mark("usher2_plate").0;
    let on = lit && u.mode == Mode::Follow && u.speed == 0.0 && flat(u.pos - plate) < ON_PLATE;
    let kept = if on { s.count("ch2_plate") + DT } else { 0.0 };
    s.count_to("ch2_plate", kept);
    if kept > 0.5 && s.set("ch2_interlock") {
        s.sound("bypass_connect", plate);
        s.sound("relay_click", s.point_pos("booth_panel").unwrap_or_default());
        s.progress();
        s.moot("ch2_jo_locked");
        s.moot("ch2_jo_locked_plain");
        s.answer("ch2_jo_released");
    }
}

fn gallery(s: &mut Sim) {
    if s.within("balcony") && s.is("ch2_gallery_open") && s.set("ch2_balcony") {
        s.say("ch2_ivo_usher");
        s.checkpoint("The gallery");
        s.task(
            "Reach the service lift",
            &[
                "The Usher turns to the brightest light near it, and when there is none it goes back to its seat.",
                "A flare is brighter than you are. It cannot see you out of the lit floor, and a bolt will hold its wheel.",
                "Fire a flare well away from the lift, bolt its wheel while it stands there, then cut the cable on its back. Then hold the call lever beside the lift until it answers.",
            ],
        );
    }
    // The lamp on the cart goes down the gallery and comes back.
    let mut cart = s.count("ch2_cart");
    let called = s.used("cart_call") || s.since("ch2_balcony") > 3.0 && s.set("ch2_cart_sent");
    if called && cart == 0.0 {
        cart = DT;
        s.say_once("ch2_ivo_cart");
    }
    if cart > 0.0 {
        cart += DT;
        s.drive("usher1_cart", if cart < 9.0 { 1.0 } else { 0.0 }, 0.125);
        if cart > 17.0 {
            cart = 0.0;
            s.say_once("ch2_ivo_home");
        }
    }
    s.count_to("ch2_cart", cart);
    // It burns on the way out only: coming home the cart runs dark.
    s.set_mech("usher1_lamp_on", (cart > 0.0 && cart < 9.0) as u8 as f32);
    s.point("cart_call", cart == 0.0);

    s.step_usher(USHER);
    let threat = s.usher(USHER).is_some_and(|u| u.threatens());
    s.s.safe = !threat;
    if threat {
        s.host("ch2_host_usher", 20.0);
    }
    if s.is("usher1_jammed") && !s.is("usher1_down") {
        s.say_once("ch2_ivo_jam");
    }
    if s.is("usher1_down") {
        s.moot("ch2_ivo_jam");
        s.moot("ch2_ivo_jam_plain");
    }
    s.nudge("usher1_jammed", 18.0, s.is("usher1_down"), "ch2_ivo_jam_plain");
    let got_it = s.is("usher1_jammed") || s.is("usher1_down");
    s.nudge("ch2_balcony", 60.0, got_it, "ch2_ivo_usher_plain");
    s.nudge("ch2_balcony", 70.0, got_it, "ch2_ivo_cart_plain");
    s.nudge("ch2_balcony", 80.0, got_it, "ch2_ivo_home_plain");
}

fn lift(s: &mut Sim) {
    let dead = s.is_cut("cut_b");
    let gone = s.is("ch2_in_lift");
    if s.used("lift_call") && s.set("ch2_lift_called") {
        s.sound("lever_throw", s.point_pos("lift_call").unwrap_or_default());
        s.lights("lift_call", 1.0, 1.0);
    }
    // It has some way to come: long enough to be seen waiting for it.
    if s.after("ch2_lift_called", 5.0, "ch2_lift_here") {
        s.sound("lift_stop", s.point_pos("lift_call").unwrap_or_default());
        s.progress();
    }
    s.point("lift_call", !dead && s.is("ch2_gallery_open") && !s.is("ch2_lift_called"));
    s.set_mech("lift_call", s.is("ch2_lift_called") as u8 as f32);
    s.lock("service_door", dead || gone || !s.is("ch2_lift_here"));
    let door = s.level.doors.iter().find(|d| d.id == "service_door").map_or_else(Default::default, |d| d.at);
    if dead && (s.s.player.pos - door).length() < 2.5 {
        s.host("ch2_host_lift", 25.0);
    }
    if !dead && s.is("ch2_gallery_open") && s.within("svclift") && s.set("ch2_in_lift") {
        s.shut_door("service_door");
        s.say("ch2_mara_up");
        s.checkpoint("The service lift");
    }
    if s.is("ch2_in_lift")
        && s.said("ch2_mara_up")
        && s.since("ch2_in_lift") > 3.0
        && !s.s.talk.busy()
        && s.set("ch2_done")
    {
        s.go_to("ch3");
    }
}
