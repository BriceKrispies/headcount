//! Infirmary: service lift, decontamination lock, broken tube, ward, oxygen plant, surgical rotunda.

use crate::Event;
use crate::sim::Sim;
use glam::Vec3;

/// The symbols a port can be turned to, and what each line that reaches it carries.
const SYMBOLS: [&str; 3] = ["+", "O", "="];
const LINES: [usize; 3] = [1, 2, 0];

pub fn enter(s: &mut Sim) {
    for group in ["c3_vent", "c3_sedate", "c3_exit", "c3_sleepers"] {
        s.lights(group, 0.0, 0.02);
        s.set_mech(&format!("light:{group}"), 0.0);
    }
    let berth = s.level.mark("orderly_berth").0;
    s.start_orderly_asleep("plant", "plant_pipe", berth);
    for k in 1..=3 {
        s.board(&format!("port_{k}"), SYMBOLS[0]);
    }
    s.place_actor("howell", "people/survivor_b", "howell");
    s.actor("howell").look = "player".into();
    for (n, model) in ["a", "c", "d", "e", "f"].iter().enumerate() {
        let id = format!("sleeper_{}", n + 1);
        s.place_actor(&id, &format!("people/survivor_{model}"), &id);
        let a = s.actor(&id);
        a.rest = "sleep".into();
        a.play("sleep");
    }
    s.task(
        "Cross to the recovery ward",
        &[
            "The lock opens onto the transfer tube. The far door is in sight.",
            "The far door's seal is dead. Hold the pump lever beside it.",
        ],
    );
}

pub fn step(s: &mut Sim) {
    decon(s);
    ward(s);
    plant(s);
    rotunda(s);
}

fn decon(s: &mut Sim) {
    if s.within("tube") && s.set("c3_air_taught") {
        s.say("c3_mara_gauge");
    }
    if s.since("c3_air_taught") > 9.0 {
        s.host("c3_host_breathe", 40.0);
    }
    if s.used("tube_pump") && s.set("c3_pumped") {
        let at = s.point_pos("tube_pump").unwrap_or_default();
        s.sound("air_equalise", at);
        s.lock("tube_out", false);
        s.open_door("tube_out");
        s.progress();
    }
    s.point("tube_pump", !s.is("c3_pumped"));
    if s.used("short_release") && s.set("c3_short") {
        s.sound("relay_click", s.point_pos("short_release").unwrap_or_default());
        s.lock("short_gate", false);
        s.open_door("short_gate");
    }
}

fn ward(s: &mut Sim) {
    if s.within("ward_in") && s.set("c3_in_ward") {
        s.start_orderly("ward", "ward_pipe");
        s.task(
            "Get through the ward to the oxygen plant",
            &[
                "The thing on the ceiling pipes cannot see. It goes to what it hears, and then it stands and listens.",
                "Put a bolt into the far wall, away from the plant door. While it listens over there, walk.",
                "Crouched steps are too soft for it, but the cutter is not. Shoot the west wall, wait for it to stop there, creep to the east door and cut the tape.",
            ],
        );
        s.checkpoint("The ward");
    }
    if s.after("c3_in_ward", 1.2, "c3_tray") {
        let at = s.level.mark("tray").0;
        s.sound("item_drop", at);
        s.sound("cutlery", at);
        s.noise(at, 22.0);
    }
    if s.after("c3_tray", 1.0, "c3_orderly_warned") {
        s.say("c3_mara_still");
    }
    s.nudge("c3_orderly_warned", 40.0, s.is("c3_tape_cut"), "c3_mara_still_plain");
    if s.since("c3_tray") > 16.0 && s.within("ward_in") {
        s.host("c3_host_howell", 30.0);
    }
    // Bed 7 answers over the ward speaker as Jo goes by the glass, asked or not.
    let by_glass = s.is("c3_orderly_warned") && s.within("ward_in") && s.s.player.pos.x > 29.0;
    if by_glass && s.say_once("c3_howell_fine") {
        s.say("c3_mara_howell");
        s.set("c3_heard_howell");
    }
    s.step_orderly("ward");
    if s.is_cut("door_tape") && s.set("c3_tape_cut") {
        s.sound("tag_tear", s.point_pos("door_tape").unwrap_or_default());
        s.lock("plant_door", false);
        s.open_door("plant_door");
    }
    s.point("door_tape", !s.is("c3_tape_cut"));
    if s.is("ward_caught") {
        s.say_once("c3_mara_tape");
        s.nudge("ward_caught", 4.0, s.is("c3_tape_cut"), "c3_mara_still_plain");
    }
    if s.used("terminal") {
        s.sound("radio_open", s.point_pos("terminal").unwrap_or_default());
        if s.say_once("c3_howell_fine") {
            s.say("c3_mara_howell");
            s.set("c3_heard_howell");
        } else if !s.s.talk.busy() {
            s.say("c3_howell_again");
        }
    }
    if s.used("took:c3_chart") {
        s.set("c3_read_chart");
    }
    if s.struck("iso_release", crate::Weapon::Driver) && s.set("c3_iso_open") {
        s.sound("relay_click", s.point_pos("iso_release").unwrap_or_default());
        s.lock("iso_door", false);
        s.open_door("iso_door");
        s.progress();
    }
    s.point("iso_release", !s.is("c3_iso_open"));
    if s.within("ward_in") {
        s.s.safe = false;
    } else if s.within("plant_in") {
        s.s.safe = s.orderly_voice("plant").is_none_or(|o| matches!(o.2, "asleep" | "jammed"));
    }
}

fn plant(s: &mut Sim) {
    if s.within("plant_in") && s.set("c3_in_plant") {
        s.task(
            "Restore the oxygen line",
            &[
                "Three lines leave the tanks on the south wall. Each is stamped with a symbol, and each ends at a numbered port.",
                "Follow each pipe overhead from its tank to its port, then turn that port's selector to the same symbol.",
                "Every selector rings through the pipes. Get low and move off, or take it away with a bolt into a far tank.",
                "Port 1 takes O, port 2 takes =, port 3 takes +.",
            ],
        );
        s.checkpoint("The oxygen plant");
        s.say("c3_ivo_feet");
        if s.orderly_voice("plant").is_some_and(|o| o.2 == "asleep") {
            s.say("c3_jo_asleep");
        }
    }
    let mut right = 0;
    for k in 0..3 {
        let turns = format!("valve_{}", k + 1);
        let mut at = s.count(&turns) as usize % 3;
        if s.used(&turns) && !s.is("c3_line") {
            at = (at + 1) % 3;
            s.count_to(&turns, at as f32);
            s.board(&format!("port_{}", k + 1), SYMBOLS[at]);
            let p = s.point_pos(&turns).unwrap_or_default();
            s.sound("valve_turn", p);
            s.drive(&format!("{turns}_turn"), 1.0, 5.0);
            // The turn rings down the line, and whoever hangs over it hears.
            s.wake_orderly("plant");
            s.sound("far_pipe", p);
            s.noise(p, 30.0);
            if s.set("c3_plant_woke") {
                s.say("c3_mara_heard");
            }
        } else if s.mech(&format!("{turns}_turn")) >= 1.0 {
            s.drive(&format!("{turns}_turn"), 0.0, 3.0);
        }
        right += (at == LINES[k]) as usize;
    }
    s.step_orderly("plant");
    // It ticks to itself whenever it is folded up.
    let folded = s.orderly_voice("plant").is_some_and(|o| o.2 == "asleep");
    s.set_mech("plant_asleep", folded as u8 as f32);
    s.nudge("c3_plant_woke", 40.0, s.is("c3_line"), "c3_mara_heard_plain");
    if s.is("plant_caught") {
        s.say_once("c3_mara_tape");
        s.nudge("plant_caught", 4.0, s.is("c3_line"), "c3_mara_heard_plain");
    }
    // A level with the master lever `line_lever` tells nothing until it is pulled.
    let by_lever = s.level.point("line_lever").is_some();
    if !s.is("c3_line") {
        if by_lever {
            s.point("line_lever", true);
            if s.used("line_lever") {
                s.sound("lever_throw", s.point_pos("line_lever").unwrap_or_default());
                s.drive("line_lever", 1.0, 5.0);
                s.count_to("line_shown", right as f32);
                s.board("gauge", &format!("LINE  {right} OF 3"));
                s.progress();
            } else if s.mech("line_lever") >= 1.0 {
                s.drive("line_lever", 0.0, 2.0);
            }
        } else {
            s.count_to("line_shown", right as f32);
            s.board("gauge", &format!("LINE  {right} OF 3"));
        }
        let shown = s.count("line_shown");
        s.drive("pressure", shown / 3.0, 0.35);
        if shown >= 3.0 && right == 3 && s.set("c3_line") {
            if by_lever {
                s.point("line_lever", false);
            }
            let at = s.point_pos("air_station_plant").unwrap_or_default();
            s.sound("air_equalise", at);
            s.board("gauge", "LINE  EQUAL");
            s.say("c3_mara_line");
            s.task(
                "Pass the cradle test to open the theatre",
                &[
                    "The bench drawer by the test stand has come open. What is in it goes on the flare pistol.",
                    "A plain flare burns out before the cradle is satisfied. Fit the long-burn sleeve first.",
                    "Fit the sleeve in the field kit and fire a flare into the test cradle. Wait until its cover opens.",
                ],
            );
            s.checkpoint("The line restored");
        }
    }
    let (warm, secured) = s.step_cradle("cradle_demo", "demo", true, s.is("c3_demo_bared"));
    if warm {
        s.set("c3_demo_tried");
    }
    // While the cradle warms there is nothing to do but listen.
    if s.after("c3_demo_tried", 2.0, "c3_eli") {
        s.say("c3_eli_bed");
        s.say("c3_mara_bed");
    }
    if s.is("c3_demo_tried") && !warm && !s.is("c3_demo_bared") && s.set("c3_demo_short") {
        s.say("c3_jo_short");
    }
    if secured && s.set("c3_demo_bared") {
        s.moot("c3_jo_short");
        s.say("c3_jo_bared");
        s.progress();
    }
    if s.is("c3_line") && s.is("c3_demo_bared") && s.set("c3_theatre_open") {
        s.lock("rotunda_door", false);
        s.open_door("rotunda_door");
        s.task(
            "Go into Surgery 03",
            &["The theatre door on the north wall of the plant is open. Fill your flare pistol first."],
        );
    }
}

fn rotunda(s: &mut Sim) {
    if s.within("rotunda_in") && s.set("c3_matron_start") {
        s.checkpoint("Before the Matron");
        s.start_matron();
        s.s.host.want = 1.0;
        s.emit(crate::Event::Cue("flap_storm".into()));
    }
    s.step_matron();
    if !s.is("c3_matron_start") {
        return;
    }
    let down = s.is("c3_matron_down");
    s.s.safe = down;
    if s.after("c3_matron_start", 1.0, "c3_greeted") {
        s.say("c3_host_matron");
        s.say("c3_mara_feeds");
        s.task(
            "Stop the Matron putting the ward under",
            &[
                "She only feels warmth in a cradle, as the test stand did. The empty cradle under her has a yellow latch.",
                "Put a long-burning flare in the near cradle. When her arm is down over it, bolt the latch and wait for the cover.",
                "Fire a flare into the cradle, bolt the yellow latch, and once the feed is bare cut it from the head end, clear of the needle.",
            ],
        );
    }
    if s.is("c3_matron_reaching") && s.say_once("c3_matron_awake") {
        s.progress();
    }
    if s.is("c3_secured_a") {
        s.say_once("c3_mara_needle");
    }
    s.nudge("c3_greeted", 40.0, s.is("c3_feed_a"), "c3_mara_feeds_plain");
    // What the test stand showed, said outright to whoever has not yet held her down.
    s.nudge("c3_matron_start", 30.0, s.is("c3_secured_a"), "c3_jo_bared_plain");
    second_half(s);
    finish(s);
}

/// The screen crosses, the air goes, and the second cradle has to be sent to her.
fn second_half(s: &mut Sim) {
    if !s.is("c3_feed_a") {
        s.point("winch", false);
        s.point("air_valve", false);
        return;
    }
    if s.after("c3_feed_a", 0.5, "c3_one_feed") {
        s.say("c3_matron_rest");
        s.checkpoint("One feed");
    }
    if s.after("c3_feed_a", 1.5, "c3_screen") {
        s.drive("screen_across", 1.0, 0.4);
    }
    if s.after("c3_feed_a", 3.0, "c3_vent_warn") {
        s.lights("c3_vent", 1.0, 0.3);
        s.set("c3_purging");
        s.sound("trolley_impact", Vec3::new(59.4, 25.0, -93.0));
        s.sound("captain_pulse_warn", Vec3::new(56.0, 27.0, -88.0));
        s.say("c3_mara_vent");
        s.task(
            "Get the air back and reach the second feed",
            &[
                "The air lock by the south door holds pressure and air. The valve is at the far end, behind the screen.",
                "Restore pressure at the hand valve. Then put a flare in the second cradle and winch it up the track.",
                "Open the valve, fire into the second cradle, throw the winch and bolt it, then cut the feed from the north end.",
            ],
        );
    }
    if s.after("c3_vent_warn", 3.0, "c3_vented") {
        s.count_to("air:rotunda", 0.0);
        s.emit(crate::Event::Quake(0.5));
        s.board("hall_gauge_text", "THEATRE    0 KPA");
        s.board("hall_gauge_east", "THEATRE    0 KPA");
    }
    s.nudge("c3_vented", 18.0, s.is("c3_air_back"), "c3_mara_vent_plain");
    let down = s.is("c3_matron_down");
    s.point("air_valve", s.is("c3_vented") && !s.is("c3_air_back") && !down);
    if s.used("air_valve") && s.set("c3_air_back") {
        restore_air(s);
        s.moot("c3_mara_interlock");
        s.moot("c3_mara_interlock_plain");
        s.moot("c3_mara_vent_plain");
        s.say("c3_mara_air");
    }
    let airless = s.is("c3_vented") && !s.is("c3_air_back") && !down;
    s.drive("hall_needle", airless as u8 as f32, 0.8);

    s.point("winch", !down);
    let lever = s.point_pos("winch").unwrap_or_default();
    if s.used("winch") {
        if s.pinned("winch_pin") {
            s.sound("door_locked", lever);
            s.emit(crate::Event::Cue("pinned".into()));
            if !s.s.talk.busy() {
                s.say("c3_jo_pinned");
            }
        } else if airless {
            s.sound("door_locked", lever);
            s.set("c3_winch_locked");
            // The second refusal gets it in full.
            if !s.say_once("c3_mara_interlock") && s.said("c3_mara_interlock") {
                s.say_once("c3_mara_interlock_plain");
            }
        } else {
            s.drive("winch", 1.0, 5.0);
            s.count_to("winch_t", 0.0);
            s.sound("lever_throw", lever);
        }
    }
    if s.mech("winch") >= 1.0 && !s.pinned("winch_pin") {
        let t = s.count("winch_t") + crate::DT;
        s.count_to("winch_t", t);
        if t > 4.0 {
            s.drive("winch", 0.0, 1.8);
            s.sound("lever_return", lever);
            s.set("c3_winch_sprang");
            s.emit(Event::Cue("sprung".into()));
        }
    }
    if s.is("c3_winch_sprang") && s.mech("trolley_b") < 0.9 {
        s.say_once("c3_jo_spring");
    }
    s.nudge("c3_winch_locked", 20.0, s.is("c3_air_back"), "c3_mara_interlock_plain");
    s.nudge("c3_winch_sprang", 20.0, s.pinned("winch_pin") || s.is("c3_secured_b"), "c3_jo_spring_plain");
    // Released, the winch lets the cradle roll home to be loaded again.
    let drawing = s.mech("winch") > 0.6 && !airless;
    s.drive("trolley_b", if drawing { 1.0 } else { 0.0 }, if drawing { 0.125 } else { 0.17 });
}

fn restore_air(s: &mut Sim) {
    s.unset("c3_purging");
    s.count_to("air:rotunda", 1.0);
    s.sound("air_equalise", s.point_pos("air_valve").unwrap_or_default());
    s.lights("c3_vent", 0.0, 1.0);
    s.board("hall_gauge_text", "THEATRE  101 KPA");
    s.board("hall_gauge_east", "THEATRE  101 KPA");
    s.progress();
}

fn finish(s: &mut Sim) {
    if s.is("c3_feed_b") && s.set("c3_matron_down") {
        restore_air(s);
        s.set("host_eyes_shut");
        s.point("winch", false);
        s.lights("c3_sleepers", 1.0, 4.0);
        s.lights("c3_exit", 1.0, 1.0);
        s.drive("screen_across", 0.0, 0.15);
        s.lock("exit_door", false);
        s.open_door("exit_door");
        s.s.host.memory.insert("woke_the_ward".into());
        s.checkpoint("The ward wakes");
    }
    if !s.is("c3_matron_down") {
        return;
    }
    if s.after("c3_matron_down", 4.0, "c3_waking") {
        let a = s.actor("sleeper_3");
        a.rest = "idle".into();
        a.play("wake");
        s.say("c3_mara_waking");
        s.task("Take the gallery down to the muster decks", &["The east door of the theatre is lit and open."]);
    }
    if s.after("c3_waking", 3.5, "c3_at_glass") {
        let (to, yaw) = s.level.mark("waker_glass");
        let a = s.actor("sleeper_3");
        a.way = vec![to];
        a.face = Some(yaw);
        a.look = "player".into();
    }
    if s.is("c3_at_glass") && !s.actor("sleeper_3").walking() && s.set("c3_palm") {
        s.actor("sleeper_3").play("wake_glass");
    }
    if s.after("c3_at_glass", 9.0, "c3_looked") {
        s.actor("sleeper_3").play("look_back");
        s.host("c3_host_unpredictable", 30.0);
    }
    if s.within("exit") && s.since("c3_matron_down") > 6.0 && !s.s.talk.busy() && s.set("ch3_done") {
        s.go_to("ch4");
    }
}
