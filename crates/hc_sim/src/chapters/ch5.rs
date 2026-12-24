//! Departure: customs hall, the transfer bridge and the Captain, the tender, the bell and the last board.

use crate::machines::captain::{AT, BITE, Captain, SENSOR_CUSTOMS, SENSOR_HULL, SENSOR_POST};
use crate::porter::Rail;
use crate::sim::{Event, Sim};
use glam::{Mat4, Quat, Vec3};

/// Those crossing by the tube while the player fights for the deck beside it.
const CROSSING: usize = 12;
const TUBE_X: f32 = 40.2;
const TUBE_Y: f32 = 2.7;
/// The deck viewer faces the ship, to the east.
const VIEWER_FACES: f32 = -std::f32::consts::FRAC_PI_2;
/// East of this a case on the claim belt is out from under the hood.
const SHOWS: f32 = 23.1;

pub fn enter(s: &mut Sim) {
    for m in [
        "gangway",
        "gap_rail",
        "cover01",
        "cover02",
        "wb0",
        "wb1",
        "wb2",
        "wb3",
        "bar",
        "shutters",
        "release",
        "tube_in",
        "captain_run",
        "bite",
        "light:pulse",
        "belt",
        "peek",
        "sink",
        "swap",
        "slide",
        "light:claim",
        "light:drift_lamp",
    ] {
        s.set_mech(m, 0.0);
    }
    s.set_mech("light:eye", 1.0);
    s.set_machine("captain", &Captain::new());
    s.s.player.radio = false;
    s.place_actor("mara", "people/mara", "mara_customs");
    s.place_actor("ivo", "people/ivo", "ivo_window");
    s.actor("mara").look = "player".into();
    s.actor("mara").holds = "case_eli".into();
    s.task("Get onto the transfer bridge", &["Mara and Ivo are in the customs hall, through the doors ahead."]);
}

pub fn step(s: &mut Sim) {
    customs(s);
    count(s);
    own_case(s);
    s.step_captain();
    bridge(s);
    drives(s);
    crossing(s);
    boarding(s);
    suitcase(s);
}

fn customs(s: &mut Sim) {
    if s.within("customs") && s.set("entered_customs") {
        s.say("mara_here");
        s.say("mara_short");
        s.say("ivo_viewer");
        s.checkpoint("Customs hall");
        s.task(
            "Look for the last passenger",
            &[
                "Mara's count is one short. There is a deck viewer at the long window, facing the ship.",
                "Look through it at the three big windows: low on the left, in the middle, and high on the right.",
                "When all three have been searched, step back and speak for yourself: the manifest is on the lectern by the door you came in by.",
            ],
        );
    }
    // Once everyone is on paper, or once the player has gone ahead without that, the way out is the matter.
    if (s.is("signed_manifest") || s.is("lamp_shown")) && s.is("entered_customs") && s.set("way_out") {
        s.say("ivo_window");
        s.say("ivo_lamp");
        let lamp = s.point_pos("ground_lamp").unwrap_or_default() - s.actor("ivo").pos;
        let ivo = s.actor("ivo");
        ivo.face = Some(lamp.x.atan2(lamp.z).to_degrees());
        ivo.play("point");
        s.task(
            "Open the shutter to the bridge",
            &[
                "The shutter has a yellow rescue sensor beside it. The ground crew's lamp stands under it, on a yellow stand.",
                "Heat opens it, and it shuts again when the sensor cools. Strike the lamp and walk through.",
                "Press the lamp by the shutter, then go through while it is open. A flare at the sensor does the same.",
            ],
        );
    }
    // The paper takes no name from someone without a tag.
    if s.used("manual_post") {
        if s.is("jo_tag_taken") {
            if s.set("signed_manifest") {
                s.answer("mara_signed");
                s.progress();
            }
            s.sound("paper", s.point_pos("manual_post").unwrap_or_default());
            s.checkpoint("The manifest");
        } else if !s.s.talk.busy() {
            s.say("jo_no_tag");
        }
    }
    if s.used("plate_brake") && s.set("read_brake") {
        s.say("jo_plate_brake");
        s.progress();
    }
    if s.used("plate_drive") && s.set("read_drive") {
        s.say("jo_plate_drive");
        s.progress();
    }
    // What she carries, told to whoever comes near enough to look at it.
    let by_mara = (s.s.player.pos - s.actor("mara").pos).length() < 4.5;
    if s.is("way_out") && by_mara && !s.is("bridge_reached") && !s.s.talk.busy() {
        s.say_once("mara_case");
    }
    // The Host, from the windows and the gate display, ever more politely.
    let fighting = s.is("entered_customs") && !s.is("captain_dead");
    if fighting && s.is("way_out") && s.since("way_out") > 9.0 && s.host("host_seats_1", 12.0) {
        s.board("departures", "PLEASE RETURN\nTO YOUR SEATS");
    }
    if fighting && s.is("way_out") && s.since("way_out") > 15.0 && !s.is("named_memory") {
        let memory = &s.s.host.memory;
        let line = if memory.contains("went_back") {
            Some("host_mem_back")
        } else {
            memory.contains("used_the_tag").then_some("host_mem_tag")
        };
        if line.is_some_and(|l| s.host(l, 25.0)) {
            s.set("named_memory");
            s.board("gate_display", "JO MERCER\nSEAT IS WAITING");
        }
    }
    // The demonstration: a lamp that burns hot for a few seconds.
    if s.used("ground_lamp") {
        s.count_to("lamp_hot", 9.0);
        s.sound("breaker_throw", s.point_pos("ground_lamp").unwrap_or_default());
        s.progress();
    }
    let left = (s.count("lamp_hot") - crate::DT).max(0.0);
    s.count_to("lamp_hot", left);
    s.set_mech("lamp", (left > 0.0) as u8 as f32);
    let hot = left > 0.0 || s.heat(SENSOR_CUSTOMS, 0.5).is_some();
    if shutter(s, "bridge_door", hot) && hot && s.set("lamp_shown") {
        s.moot("ivo_window");
        s.moot("ivo_lamp");
        s.moot("ivo_window_plain");
        s.moot("ivo_lamp_plain");
        s.answer("ivo_opens");
        if !s.is("signed_manifest") {
            s.say("mara_sign_first");
        }
    }
    if s.is("lamp_shown") && !hot && !s.is("bridge_reached") && s.set("lamp_cooled") {
        s.say("ivo_cools");
    }
    // Said outright only to someone who has not made anything of the short of it.
    if s.used("tried:bridge_door") && s.is("way_out") {
        s.set("tried_shutter");
    }
    if !s.is("bridge_reached") {
        s.nudge("entered_customs", 45.0, s.is("viewed"), "ivo_viewer_plain");
        s.nudge("way_out", 45.0, s.is("lamp_shown"), "ivo_window_plain");
        s.nudge("tried_shutter", 0.0, s.is("lamp_shown"), "ivo_lamp_plain");
        s.nudge("way_out", 55.0, s.is("lamp_shown"), "ivo_lamp_plain");
        s.nudge("lamp_cooled", 30.0, false, "ivo_cools_plain");
    }
    if s.s.player.pos.z > 15.0 && s.set("bridge_reached") {
        s.s.safe = false;
        s.drive("captain_run", 1.0, 0.5);
        s.actor("mara").shown = false;
        s.actor("ivo").shown = false;
        for l in [
            "ivo_viewer_plain",
            "ivo_window",
            "ivo_window_plain",
            "ivo_lamp",
            "ivo_lamp_plain",
            "ivo_opens",
            "ivo_cools",
            "ivo_cools_plain",
            "mara_case",
            "mara_sign_first",
        ] {
            s.moot(l);
        }
        s.say("mara_horn");
        s.checkpoint("The bridge");
        s.task(
            "Force the emergency shutter",
            &[
                "The Captain keeps it shut. There is a yellow rescue sensor on the right of the bridge, short of the shutter.",
                "It opens to heat, as the one in customs did. When the horn sounds, stand behind a windbreak.",
                "Fire a flare at the sensor, wait for the blast to pass, and go through the shutter.",
            ],
        );
    }
}

/// The look back. Mara is one short, and the player searches the decks for the one who is missing.
fn count(s: &mut Sim) {
    if s.is("bridge_reached") {
        s.set_mech("viewing", 0.0);
        s.s.host.want = 0.0;
        return;
    }
    if s.used("deck_viewer") && s.is("entered_customs") {
        let (at, _) = s.level.mark("at_viewer");
        let p = &mut s.s.player;
        (p.pos.x, p.pos.z, p.vel) = (at.x, at.z, Vec3::ZERO);
        (p.viewer, p.yaw, p.pitch) = (Some(VIEWER_FACES), VIEWER_FACES, 0.12);
        s.sound("case_latch", at + Vec3::Y);
        s.set("viewed");
        s.moot("ivo_viewer");
        s.moot("ivo_viewer_plain");
        if s.s.talk.queue.iter().any(|l| l == "mara_short") {
            s.moot("mara_short");
            s.answer("mara_short");
        }
        s.progress();
    }
    let viewing = s.s.player.viewer.is_some();
    s.set_mech("viewing", viewing as u8 as f32);
    // Each window has to be held in view, not swept past, and the last one spoken of first.
    let quiet = viewing && !s.s.talk.busy();
    let held = |s: &Sim, mark: &str| {
        let (eye, ahead) = (s.s.player.eye(), s.s.player.forward());
        (s.level.paths[mark][0] - eye).normalize_or(Vec3::Y).dot(ahead) > 4.0f32.to_radians().cos()
    };
    for (mark, line) in
        [("look_arrivals", "jo_look_arrivals"), ("look_garden", "jo_look_garden"), ("look_muster", "jo_look_muster")]
    {
        let on = quiet && held(s, mark);
        let n = if on { s.count(mark) + crate::DT } else { s.count(mark) };
        s.count_to(mark, n);
        if n > 0.9 && s.set(&format!("{mark}_seen")) {
            s.progress();
            if mark != "look_garden" {
                s.answer(line);
            }
        }
    }
    // The table is empty. The lamp goes out, and when it comes back every chair is taken.
    if s.after("look_garden_seen", 0.7, "garden_out") {
        s.set_mech("light:look_garden", 0.0);
        s.sound("breaker_throw", s.level.paths["look_garden"][0]);
    }
    if s.after("garden_out", 1.1, "garden_seated") {
        s.set_mech("light:look_garden", 1.0);
        s.answer("host_there");
        s.say("jo_look_garden");
    }
    // The lens draws in on the table for as long as it is held on it.
    let near = viewing && s.is("garden_seated") && held(s, "look_garden");
    s.drive("lens_in", near as u8 as f32, if near { 0.22 } else { 1.5 });
    // A moment after they are all there and she is looking, the child turns its head to the lens.
    if viewing && s.is("garden_seated") && held(s, "look_garden") {
        let n = s.count("peek") + crate::DT;
        s.count_to("peek", n);
        if n > 1.8 && s.set("child_looks") {
            s.drive("peek", 1.0, 1.6);
        }
    }
    // Once she has seen that Arrivals is empty, a face comes up on the board over its seats: once, for as long as it
    // takes to be sure of it.
    if viewing && s.is("look_arrivals_seen") && held(s, "look_arrivals") {
        let n = s.count("face") + crate::DT;
        s.count_to("face", n);
    }
    let face = s.count("face");
    s.s.host.want = (face > 0.6 && face < 5.6) as u8 as f32;
    let all = s.is("look_arrivals_seen") && s.is("garden_seated") && s.is("look_muster_seen");
    if all && !s.s.talk.busy() && s.set("searched") {
        s.say("jo_nobody");
        s.say("mara_who");
        s.task(
            "Sign the manifest",
            &[
                "The one who is missing never signed. The paper is on the lectern by the lobby door.",
                "It wants a tag. The claim belt beside the lectern is for those who have one coming.",
                "Stand by the belt until your case comes round and stops, take its tag, then sign on the lectern.",
            ],
        );
    }
}

/// Jo's own case. Once Mara has asked who wrote her down, the belt starts, the case comes round, and it waits where
/// she is until she has taken the tag off it.
fn own_case(s: &mut Sim) {
    if !s.is("bridge_reached") && s.is("searched") && s.said("mara_who") && s.set("own_case") {
        s.lights("claim", 1.0, 0.6);
        s.sound("breaker_throw", Vec3::new(22.7, 1.4, -1.9));
        s.progress();
    }
    let rail = Rail { pts: s.level.paths["carousel"].clone(), closed: true };
    let at = s.count("belt");
    let (p, along) = rail.at(at);
    let waiting = s.is("own_case") && !s.is("jo_tag_taken") && !s.is("bridge_reached");
    if waiting {
        let player = s.s.player.pos;
        let off = |v: Vec3| Vec3::new(v.x - player.x, 0.0, v.z - player.z).length();
        // Beside her already, or arriving at the place on the belt that is nearest to where she stands.
        let beside = p.x >= SHOWS && off(p) < 1.7;
        let spot = rail.pts.iter().filter(|q| q.x >= SHOWS).copied().min_by(|a, b| off(*a).total_cmp(&off(*b)));
        let arrived = spot.filter(|q| off(*q) < 9.0).is_some_and(|q| {
            let len = rail.length();
            (rail.nearest(q) - at + 0.5).rem_euclid(len) - 0.5 < 0.15
        });
        s.drive("belt", if beside || arrived { 0.0 } else { 1.0 }, 1.2);
    }
    let speed = s.mech("belt");
    s.count_to("belt", at + 0.55 * speed * crate::DT);
    let yaw = Quat::from_rotation_y(along.x.atan2(along.z) + std::f32::consts::FRAC_PI_2);
    let case = Mat4::from_rotation_translation(yaw, p);
    s.carried.insert("case_jo".into(), case);
    let tag = Mat4::from_rotation_translation(Quat::from_rotation_y(std::f32::consts::PI), Vec3::new(0.0, 0.43, -0.05));
    s.carried.insert("jo_tag".into(), case * tag);
    s.point("jo_tag", waiting && p.x >= SHOWS && speed < 0.05);
    if s.used("jo_tag") && s.set("jo_tag_taken") {
        s.point("jo_tag", false);
        s.sound("tag_tear", p + Vec3::Y * 0.5);
        s.progress();
    }
    if !waiting {
        s.drive("belt", 0.0, 1.2);
    }
}

/// An emergency shutter is open exactly while its sensor is hot. True when it is.
fn shutter(s: &mut Sim, id: &str, hot: bool) -> bool {
    let open = s.s.doors.get(id).is_some_and(|d| d.open);
    if hot != open {
        s.lock(id, !hot);
        if hot {
            s.open_door(id);
        } else {
            s.shut_door(id);
        }
        let at = s.level.doors.iter().find(|d| d.id == id).map(|d| d.at).unwrap_or_default();
        s.sound("captain_shutter", at + Vec3::Y);
    }
    hot
}

fn bridge(s: &mut Sim) {
    if !s.is("bridge_reached") {
        return;
    }
    let hot = s.heat(SENSOR_POST, 0.5).is_some();
    if shutter(s, "emergency_shutter", hot) && s.set("forced_shutter") {
        s.progress();
    }
    // The Host asks on the way out, before anyone on the radio has more to say.
    if s.since("bridge_reached") > 3.0 && !s.is("captain_dead") && s.set("asked_to_sit") {
        s.moot("host_seats_1");
        s.s.host.said.insert("host_seats_1".into(), s.s.tick);
        s.say("host_seats_2");
        s.s.host.said.insert("host_seats_2".into(), s.s.tick);
        s.board("bridge_display", "KINDLY TAKE YOUR SEATS");
    }
    if s.since("s1_done") > 20.0 && !s.is("captain_dead") && s.set("asked_again") {
        s.board("gate_display", "PLEASE\nJUST SIT WITH US");
        s.board("bridge_display", "PLEASE SIT WITH US");
    }
    if s.is("blown") {
        s.say_once("mara_behind");
    }
    let p = s.s.player.pos;
    if p.z > 45.0 && s.set("s1_done") {
        s.checkpoint("The shutter");
        s.say("ivo_brake");
        s.task(
            "Pin the gangway brake at full extension",
            &[
                "The brake is on the left of the far end. The gangway only comes out while the rescue sensor under the Captain's lens is hot, on its right.",
                "Move from windbreak to windbreak between blasts. Heat the sensor, and watch the brake drum: it runs out, stops, and starts back.",
                "Fire a flare at the sensor under the lens. With the locking head fitted, bolt the brake lever while the gangway is stopped all the way out.",
            ],
        );
    }
    if s.is("saw_clamp") {
        s.say_once("mara_clamp");
    }
    let pinned = s.pinned("brake_pin");
    let out = s.mech("gangway") >= 0.999;
    if pinned && !out && !s.is("captain_dead") {
        s.say_once("ivo_short");
        s.set("pinned_short");
    }
    let held = pinned && out;
    if held && s.is("s1_done") && s.set("s2_done") {
        s.drive("bite", 1.0, 0.8);
        s.sound("captain_slam", BITE);
        s.emit(Event::Quake(0.7));
        s.say("ivo_drives");
        s.say("mara_crossing");
        s.count_to("aboard", 164.0);
        s.checkpoint("The brake");
        s.task(
            "Cut both return drives",
            &[
                "Each drive has a lamp socket beside it. The boarding lights run through it, and people are crossing by them.",
                "The drive covers open only while the sensor under the lens is hot. Bridge the lamp socket with the bypass, then cut the copper.",
                "Heat the sensor. At each drive, bridge the socket with the tool key, then hold the cutter on the copper. One is cut from each side. When the horn sounds, get down behind the north end of a drive housing.",
            ],
        );
    }
    let holding = held || s.is("captain_dead");
    if s.is("s2_done") && !holding {
        s.say_once("ivo_repin");
        s.set("slipped");
        s.nudge("slipped", 20.0, false, "ivo_repin_plain");
    } else {
        s.moot("ivo_repin");
        s.moot("ivo_repin_plain");
    }
    if out || s.is("captain_dead") {
        s.moot("ivo_short");
        s.moot("ivo_short_plain");
    }
    // What has to be done, said outright to someone who has been at it a while.
    if !s.is("captain_dead") {
        let pinned_home = s.is("s2_done");
        let bridged = s.is("bridged01") || s.is("bridged02");
        s.nudge("s1_done", 35.0, pinned_home, "ivo_brake_plain");
        s.nudge("pinned_short", 20.0, pinned_home || out, "ivo_short_plain");
        s.nudge("s2_done", 30.0, bridged, "ivo_drives_plain");
        s.nudge("went_dark", 6.0, bridged, "ivo_drives_plain");
        if s.is("read_brake") {
            s.nudge("s1_done", 55.0, pinned_home, "jo_plate_brake_plain");
        }
        if s.is("read_drive") {
            s.nudge("s2_done", 45.0, bridged, "jo_plate_drive_plain");
        }
    }
    // The rails never come up under anyone, nor behind them.
    let lowered = if holding { 1.0 } else { 0.0 };
    let at = s.mech("gap_rail");
    s.drive("gap_rail", if !holding && s.s.player.pos.z > 69.3 { at } else { lowered }, 0.8);
}

/// The two return drives: covers that open to heat, a lamp socket to bridge, a conductor to cut.
fn drives(s: &mut Sim) {
    if !s.is("s2_done") {
        return;
    }
    let hot = s.heat(SENSOR_HULL, 0.5).is_some();
    let mut dark = false;
    let mut cut = 0;
    for (n, cover, point, lamps, done, bridged) in [
        (1, "cover01", "cut_01", "lamps_01", "cut01_done", "bridged01"),
        (2, "cover02", "cut_02", "lamps_02", "cut02_done", "bridged02"),
    ] {
        let through = s.is_cut(point);
        let open = if hot || through { 1.0 } else { 0.0 };
        if s.mech(cover) != open && s.s.mechs.get(cover).is_some_and(|m| m.to != open) {
            s.sound("captain_shutter", s.point_pos(point).unwrap_or_default());
        }
        s.drive(cover, open, 1.2);
        s.point(point, s.mech(cover) > 0.8 && !through);
        if s.used(&format!("bridge:{lamps}")) && s.set(bridged) {
            s.say_once("mara_holding");
        }
        s.point(lamps, !s.is(bridged));
        if through && s.set(done) {
            s.sound("captain_drive_cut", s.point_pos(point).unwrap_or_default());
            s.emit(Event::Quake(0.6));
            s.progress();
            if s.set("one_arm") {
                s.say(if n == 1 { "ivo_one" } else { "ivo_two" });
                s.say("ivo_arm");
                s.drive("bite", 0.0, 0.5);
                s.checkpoint("One drive");
                s.task(
                    "Cut the other return drive",
                    &[
                        "One of its arms died with the drive. The other has come down across the deck, between you and the drive that is left.",
                        "It has only one arm to do everything with. To strike, it has to lift.",
                        "Wait near the arm until it lifts to strike, step out from under it, and run through the lane beside the windbreak.",
                    ],
                );
            } else {
                s.say("ivo_both");
            }
        }
        dark |= through && !s.is(bridged);
        cut += through as u8;
    }
    // The picture: the second drive under the cutter while people cross.
    if !s.is_cut("cut_02")
        && s.s.cuts.get("cut_02").is_some_and(|c| *c >= 0.35)
        && !s.arcs.is_empty()
        && s.set("return02_cutting")
    {
        s.say("captain_never");
    }
    if !s.is("released") {
        s.lights("boarding", if dark { 0.0 } else { 1.0 }, 0.4);
    }
    if dark {
        s.say_once("mara_dark");
        s.set("went_dark");
    }
    if cut == 2 && s.set("captain_dead") {
        for l in [
            "host_seats_1",
            "host_seats_2",
            "host_mem_back",
            "host_mem_tag",
            "mara_behind",
            "mara_clamp",
            "ivo_arm",
            "ivo_brake_plain",
            "ivo_drives_plain",
            "jo_plate_brake_plain",
            "jo_plate_drive_plain",
        ] {
            s.moot(l);
        }
        s.s.safe = true;
        s.drive("captain_run", 0.0, 0.4);
        // With nothing left to haul it, a gangway that was not pinned runs out under its own weight.
        s.drive("gangway", 1.0, 0.25);
        s.lights("eye", 0.15, 4.0);
        s.lights("pulse", 0.0, 0.5);
        s.sound("captain_die", AT + Vec3::Y * 5.4);
        s.emit(Event::Quake(0.9));
        s.checkpoint("Drives cut");
    }
    if s.is("captain_dead") && !s.is("rung") {
        if dark {
            s.task(
                "Bring back the boarding lights",
                &[
                    "A drive was cut before its lamp socket was bridged.",
                    "Bridge the lamp socket beside each drive with the bypass.",
                ],
            );
        } else {
            s.task(
                "Ring the departure bell",
                &["The brass bell on the left of the bridge, past the brake.", "Hold the use key on the bell rope."],
            );
            if s.say_once("ivo_bell") {
                s.say("mara_bell");
            }
        }
        // It was to be his: the rope is not to be had before she has said so.
        let hers = s.said("mara_bell");
        s.point("bell_rope", !dark && hers);
    }
    if s.used("bell_rope") && s.set("rung") {
        s.point("bell_rope", false);
        // Nothing is said from the bell to her last line.
        s.s.talk.hush();
        let at = s.point_pos("bell_rope").unwrap_or_default();
        s.sound("bell_rope", at);
        s.sound("bell_ring", at + Vec3::Y * 0.4);
        s.checkpoint("The bell");
        s.task(
            "Let the last of them cross",
            &["The count is at the tender's end of the tube. The door under the lens is opening."],
        );
    }
}

/// People in the tube along the liner's side, and the count at the tender's end of it.
fn crossing(s: &mut Sim) {
    if !s.is("s2_done") {
        return;
    }
    if s.is("released") {
        // Nobody is left in a tube that is no longer there.
        for k in 0..CROSSING {
            if let Some(a) = s.s.actors.get_mut(&format!("crossing{k}")) {
                a.shown = false;
            }
        }
        return;
    }
    let dark = s.lamp("boarding") < 0.5;
    let rung = s.is("rung");
    let mut n = s.count("aboard");
    let top = if rung { 209.0 } else { 197.0 };
    if !dark && n < top {
        let t = s.count("crossing_t") + crate::DT;
        let every = if rung { 0.25 } else { 1.6 };
        s.count_to("crossing_t", if t >= every { 0.0 } else { t });
        if t >= every {
            n += 1.0;
            s.count_to("aboard", n);
            s.board("aboard", &format!("ABOARD {n:3}"));
        }
    }
    let last = rung && n >= 209.0;
    for k in 0..CROSSING {
        let id = format!("crossing{k}");
        let model = format!("people/survivor_{}", (b'a' + (k % 8) as u8) as char);
        let start = Vec3::new(TUBE_X + if k % 2 == 0 { -0.4 } else { 0.4 }, TUBE_Y, 14.0);
        let a = s.s.actors.entry(id).or_insert_with(|| {
            let mut a = crate::actors::Actor::new(&model, start + Vec3::Z * (k as f32 * 5.5), 0.0);
            a.speed = 1.3 + 0.07 * (k % 3) as f32;
            a
        });
        if !a.shown {
            continue;
        }
        if dark {
            a.way.clear();
            a.rest = "wait_huddle".into();
            a.play("wait_huddle");
        } else if !a.walking() {
            if a.pos.z >= 80.0 {
                if rung {
                    a.shown = false;
                    continue;
                }
                a.pos.z = start.z;
            }
            a.rest = "idle".into();
            a.way = vec![Vec3::new(a.pos.x, TUBE_Y, 81.0)];
        } else if rung {
            // The bell means now.
            a.speed = a.speed.max(1.95);
        }
    }
    // The last of them is through: the deck goes quiet.
    if last && s.since("rung") >= 8.0 && s.set("crossed") {
        s.set("quiet");
    }
}

fn boarding(s: &mut Sim) {
    if s.after("rung", 2.5, "hatch_open") {
        s.lock("tender_hatch", false);
        s.open_door("tender_hatch");
        s.lock("tender_door", false);
        s.open_door("tender_door");
        s.sound("tender_dock", Vec3::new(30.0, 1.0, 92.0));
        s.place_actor("mara", "people/mara", "mara_tender");
        s.place_actor("ivo", "people/ivo", "ivo_tender");
        for id in ["mara", "ivo"] {
            let a = s.actor(id);
            a.look = "player".into();
            a.rest = "idle".into();
            a.play("idle");
        }
    }
    if s.after("crossed", 3.0, "friends_counted") {
        s.count_to("aboard", 211.0);
        s.board("aboard", "ABOARD 211");
        s.task("Go aboard the tender", &["Through the door under the lens, and along the tube."]);
    }
    if s.is("friends_counted") && s.s.player.pos.z > 84.0 && s.set("at_threshold") {
        s.s.talk.interrupt("mara_bag");
    }
    if s.after("at_threshold", 3.0, "bag_down") {
        // The end of the movement that took it off the belt: from her side down to the floor.
        let m = s.actor("mara");
        m.play("carousel_lift_case");
        m.clip_t = 1.45;
        m.rest = "radio_hold".into();
        m.look = "case_rest".into();
    }
    if s.after("bag_down", 0.35, "bag_stands") {
        s.actor("mara").holds.clear();
        s.sound("item_drop", s.level.mark("case_rest").0);
    }
    if s.is("bag_down") && s.said("mara_bag") && s.within("aboard") && s.set("boarded") {
        s.shut_door("tender_door");
        s.lock("tender_door", true);
        s.shut_door("tender_hatch");
        s.lock("tender_hatch", true);
        s.count_to("aboard", 212.0);
        s.board("aboard", "ABOARD 212");
        s.say("ivo_count");
    }
    if s.after("boarded", 4.0, "ivo_goes") {
        let to = s.level.mark("ivo_release").0;
        let a = s.actor("ivo");
        a.way = vec![to];
        a.face = Some(-90.0);
        a.look = String::new();
    }
    if s.is("ivo_goes") && !s.actor("ivo").walking() && s.set("ivo_there") {
        s.actor("ivo").play("pull_release");
    }
    if s.after("ivo_there", 1.4, "released") {
        s.unset("quiet");
        s.drive("release", 1.0, 2.0);
        s.drive("tube_in", 1.0, 0.16);
        s.sound("lever_throw", Vec3::new(26.2, 1.3, 97.0));
        s.sound("tender_dock", Vec3::new(30.0, 0.0, 96.0));
        s.emit(Event::Quake(0.45));
        s.task("", &[]);
    }
    // Once, after the quiet, as the tender draws off.
    if s.after("released", 4.0, "asked_last") {
        s.host("host_seats_3", 40.0);
    }
    // The tender drifts: the far view falls away below, and the one lit window comes by close and square to hers.
    if s.after("released", 5.5, "sinking") {
        s.drive("sink", 1.0, 0.5);
    }
    if s.after("released", 7.5, "came_round") {
        s.set_mech("swap", 1.0);
        s.drive("slide", 1.0, 1.0 / 6.5);
        s.lights("drift_lamp", 1.0, 2.0);
    }
    // The liner goes dark, all but one window: bank by bank where a level has banks.
    for (n, at) in [(1, 3.4), (2, 4.4), (3, 5.4)] {
        if s.since("released") >= at && s.set(&format!("dark_bank_{n}")) {
            s.lights(&format!("liner_bank_{n}"), 0.0, 0.4);
            // The far flank: the dim rows go with the second bank, the bright with the third.
            s.drive(&format!("bank_{n}_out"), 1.0, 5.0);
        }
    }
    if s.after("released", 3.0, "dark_deck") {
        s.lights("boarding", 0.0, 0.6);
    }
    if s.after("released", 4.6, "dark_eye") {
        s.lights("eye", 0.0, 0.8);
    }
    if s.after("released", 6.2, "dark_liner") {
        s.lights("liner", 0.0, 1.2);
    }
    if s.after("released", 13.0, "last_turn") {
        s.board("last_board", "ALL 2,416 PASSENGERS\nACCOUNTED FOR");
    }
    if s.after("released", 22.0, "the_end") {
        s.emit(Event::Ended);
        s.s.finished = true;
    }
}

/// Mara carries the yellow suitcase until she is told she may not have to.
fn suitcase(s: &mut Sim) {
    if s.is("bag_stands") {
        let (p, yaw) = s.level.mark("case_rest");
        s.carried.insert("case_eli".into(), Mat4::from_rotation_translation(crate::level::yaw_quat(yaw), p));
        return;
    }
    let Some(a) = s.s.actors.get("mara") else { return };
    let turn = Quat::from_rotation_y(a.yaw.to_radians());
    let at = if a.shown { a.pos + turn * Vec3::new(0.34, 0.12, 0.05) } else { Vec3::new(30.0, -40.0, 0.0) };
    s.carried.insert("case_eli".into(), Mat4::from_rotation_translation(turn, at));
}
