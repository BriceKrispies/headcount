//! Arrivals: night cabin, Gate 12, baggage workshop, Arrivals 03, maintenance lift.

use crate::Event;
use crate::kit::{Kind, Weapon};
use crate::sim::Sim;
use glam::{Mat4, Quat, Vec3};

pub fn enter(s: &mut Sim) {
    s.lights("tunnel", 0.0, 0.05);
    s.lights("arrivals_board", 0.0, 0.05);
    s.lights("lift", 0.0, 0.05);
    s.lights("clamp_fault", 0.0, 0.05);
    s.set_mech("light:clamp_fault", 0.0);
    s.set_mech("light:tunnel", 0.0);
    s.set_mech("light:arrivals_board", 0.0);
    s.set_mech("light:lift", 0.0);
    s.set_mech("belt", 1.0);
    s.place_actor("mara", "people/mara", "mara_rail");
    let m = s.actor("mara");
    m.rest = "carousel_reach".into();
    m.play("carousel_reach");
    s.task(
        "Open the manual transfer bridge at Gate 12",
        &["The work order by your bunk says how to get there: through the service passage."],
    );
}

/// Where the belt has carried the case, as a distance round the carousel.
fn belt(s: &Sim) -> (Vec3, f32) {
    let path = &s.level.paths["carousel"];
    let rail = crate::porter::Rail { pts: path.clone(), closed: true };
    let (p, d) = rail.at(s.count("belt"));
    (p, d.x.atan2(d.z))
}

pub fn step(s: &mut Sim) {
    cabin(s);
    gate(s);
    gate_round(s);
    workshop(s);
    arrivals(s);
}

fn cabin(s: &mut Sim) {
    if s.used("took:work_order") {
        s.set("read_order");
    }
    if s.used("took:flare_pistol") {
        s.task(
            "Get the gate door open",
            &[
                "The door's release has failed. The sign says there is a hand release in the luggage tunnel.",
                "The tunnel is too dark to work in. A flare would light it. So would the crank lamp on the wall.",
                "Fire a flare into the tunnel, then pull the red cable at the far end.",
            ],
        );
        s.say_once("jo_flare");
    }
    if s.used("tried:gate_door") {
        if s.set("gate_refused") {
            s.say("host_gate_closed");
            s.task(
                "Get the gate door open",
                &[
                    "The door's release has failed. The sign says there is a hand release in the luggage tunnel.",
                    "The tunnel is too dark to work in. Emergency flares are kept in the red locker opposite.",
                    "Fire a flare into the tunnel, then pull the red cable at the far end.",
                ],
            );
        }
    }
    if s.used("dynamo") {
        s.count_to("dynamo", 16.0);
        s.sound("dynamo_crank_loop", s.point_pos("dynamo").unwrap_or_default());
        s.lights("tunnel", 1.0, 0.8);
    }
    let left = (s.count("dynamo") - crate::DT).max(0.0);
    s.count_to("dynamo", left);
    if left == 0.0 && s.lamp("tunnel") > 0.9 {
        s.lights("tunnel", 0.0, 2.5);
    }
    let (z0, z1) = (s.level.zones["tunnel"][0], s.level.zones["tunnel"][1]);
    let lit = left > 0.0 || s.s.flares.iter().any(|f| f.pos.cmpge(z0.min(z1)).all() && f.pos.cmple(z0.max(z1)).all());
    if s.is("gate_released") {
        s.moot("jo_cable");
    }
    if lit && s.set("tunnel_lit") {
        s.progress();
        s.say_once("jo_cable");
    }
    // Once seen, the cable can be found again in the dark.
    let on = s.is("tunnel_lit") && !s.is("gate_released");
    s.point("gate_cable", on);
    if s.used("gate_cable") && s.set("gate_released") {
        s.drive("cable", 1.0, 3.0);
        s.sound("cable_release", s.point_pos("gate_cable").unwrap_or_default());
        s.lock("gate_door", false);
        s.open_door("gate_door");
        s.task("Go through to Gate 12", &["The gate door is open now."]);
    }
    if s.after("gate_released", 1.6, "host_saw_cable") {
        s.host("host_not_by_me", 25.0);
    }
}

fn gate(s: &mut Sim) {
    let running = s.mech("belt");
    let at = s.count("belt");
    s.count_to("belt", at + 0.42 * running * crate::DT);
    let (p, yaw) = belt(s);
    // Its front, with the rocket and the tag, toward the lip and whoever stands there.
    let on_belt = Mat4::from_rotation_translation(Quat::from_rotation_y(yaw - std::f32::consts::FRAC_PI_2), p);
    let aside = s.level.mark("case_aside");
    let resting = Mat4::from_rotation_translation(crate::level::yaw_quat(aside.1), aside.0);
    let moved = s.is("case_moved") && !s.is("case_returned");
    s.carried.insert("case_eli".into(), if moved { resting } else { on_belt });

    if s.within("gate12") && s.set("entered_gate") {
        s.task("Go to the woman at the carousel", &["She is standing by the belt. She has not looked up."]);
        s.checkpoint("Gate 12");
    }
    let (mara, facing) = (s.actor("mara").pos, s.actor("mara").yaw);
    // Before her hands: how far the case still has to come, along the lip from her left to her right.
    let ahead = crate::level::yaw_quat(-facing) * (p - mara);
    let to_hand = ahead.z > 0.0 && ahead.length() < 1.5 && (-0.25..0.18).contains(&ahead.x);
    let case = s.point_pos("eli_tag").unwrap_or_default();
    if s.is("entered_gate") && !s.is("noticed_case") {
        let close = (s.s.player.pos - mara).length() < 3.6;
        let n = if s.sees(case, 6.5, 16.0) || close && s.sees(case, 9.0, 34.0) {
            s.count("notice") + crate::DT
        } else {
            s.count("notice")
        };
        s.count_to("notice", n);
        if n > 0.9 && s.mech("belt") > 0.0 {
            s.set("noticed_case");
            s.say("mara_six_weeks");
            s.progress();
        }
    }
    let began = s.is("noticed_case") && s.since("noticed_case") > 0.8;
    s.point("eli_tag", began && !s.is("has_tag"));
    if began && !s.is("has_tag") {
        s.task(
            "Take the tag from the yellow suitcase",
            &[
                "There is a paper tag on the handle. She is not going to touch it.",
                "The case stops in front of her each time round. Take the tag then.",
            ],
        );
        // It waits for her hand, as it does every time.
        s.drive("belt", if to_hand { 0.0 } else { 1.0 }, 1.2);
    }
    if s.used("eli_tag") && s.set("has_tag") {
        s.s.kit.add(Kind::TagGate12, 1);
        s.sound("tag_tear", case);
        s.s.host.memory.insert("took_tag".into());
        s.say("mara_take_it");
        s.say("mara_bridge");
        s.say("mara_workshop");
        s.say("mara_radio");
        s.lock("workshop_door", false);
        s.task(
            "Reach the maintenance lift, past Arrivals 03",
            &["The baggage workshop is through the grey door beside the tunnel."],
        );
    }
    if s.is("has_tag") && !s.is("mara_lifts") {
        s.drive("belt", if to_hand { 0.0 } else { 1.0 }, 1.2);
    }
    if s.is("has_tag") && s.since("has_tag") > 1.4 && to_hand && s.mech("belt") < 0.01 && s.set("mara_lifts") {
        let m = s.actor("mara");
        m.rest = "idle".into();
        m.play("carousel_lift_case");
        m.look = "case_aside".into();
    }
    if s.after("mara_lifts", 1.8, "case_moved") {
        s.drive("belt", 1.0, 0.8);
        s.sound("item_drop", aside.0);
    }
    if s.after("case_moved", 2.0, "mara_turns") {
        s.actor("mara").look = "player".into();
    }
    // Later the case is on the belt again. Mara could not leave it on the floor.
    if s.is("entered_workshop") && !s.within("gate12") && s.since("entered_workshop") > 5.0 {
        s.set("case_returned");
    }
    if s.is("case_returned") && s.within("gate12") && s.sees(p + Vec3::Y * 0.2, 14.0, 20.0) && s.set("saw_case_return")
    {
        s.host("host_mislaid", 30.0);
        s.say_once("mara_put_back");
        s.s.host.memory.insert("went_back".into());
    }
    // The belt runs with a catch in it once a lap; its sound is placed by the presentation.
}

/// The dark side of the hall, on the way to the workshop: the Porter's round seen from safety, so that its rule and
/// the two clicks before its tongs are known before they are meant for anyone.
fn gate_round(s: &mut Sim) {
    let p = s.s.player.pos;
    if s.is("has_tag") && s.within("gate12") && p.z < -1.0 {
        s.set("crossed_gate");
    }
    let shelf = s.level.prop("gate_case").map_or(Vec3::ZERO, |c| c.at);
    // It waits until Mara has finished and the player looks that way, or is at the workshop's door, right beside it.
    let quiet = !s.s.talk.busy() && s.said("mara_radio");
    let at_door = p.z < -6.8;
    if s.is("crossed_gate") && !s.is("gate_porter") && (quiet && s.sees(shelf, 16.0, 35.0) || at_door) {
        s.set("gate_porter");
        // Whoever is at the door already hears it behind them, and the door keeps shut while the rail is in use.
        if at_door {
            s.lock("workshop_door", true);
            s.set("workshop_door_waits");
        }
        s.sound("porter_rail_squeal", s.level.paths["rail_gate"][0]);
    }
    let t = s.since("gate_porter");
    let moving = (0.0..2.8).contains(&t) || (6.0..9.2).contains(&t);
    s.set_mech("gate_rail", moving as u8 as f32);
    if s.after("gate_porter", 2.8, "gate_porter_reaches") {
        s.sound("porter_servo", shelf);
    }
    if s.is("workshop_door_waits") && t > 5.4 {
        s.unset("workshop_door_waits");
        s.lock("workshop_door", false);
    }
    if s.after("gate_porter", 4.0, "gate_porter_takes") {
        s.sound("porter_clamp", shelf);
    }
    for (at, flag) in [(4.7, "gate_porter_click"), (5.3, "gate_porter_clicks")] {
        if s.after("gate_porter", at, flag) {
            s.sound("porter_click", shelf + Vec3::Y);
        }
    }
    if let Some((_, _, _, case)) = s.gate_porter() {
        s.carried.insert("gate_case".into(), Mat4::from_translation(case));
        s.carried.insert("gate_tag".into(), Mat4::from_translation(case + Vec3::new(0.0, 0.37, 0.13)));
    }
    s.after("gate_porter", crate::porter::GATE_ROUND, "gate_porter_gone");
}

/// A value that runs through (seconds, value) in straight lines.
fn track(t: f32, keys: &[(f32, f32)]) -> f32 {
    let k = keys.partition_point(|k| k.0 <= t);
    if k == 0 || k == keys.len() {
        return keys[k.min(keys.len() - 1)].1;
    }
    let ((t0, a), (t1, b)) = (keys[k - 1], keys[k]);
    let u = (t - t0) / (t1 - t0);
    a + (b - a) * u * u * (3.0 - 2.0 * u)
}

/// An arm behind glass carries tagged bags from shelf to tray and back for ever. A bag without a tag is never touched,
/// so whoever wants what is in one has to give it a tag; then it is fetched next, and waits at the window for its owner.
fn sorting(s: &mut Sim) {
    const ROUND: f32 = 11.0;
    const AT_WINDOW: f32 = 5.5;
    let tagged = s.is("key_case_tagged");
    let waiting = tagged && !s.is("junction_key");
    let mut side = if s.count("sort_side") > 0.0 { 1.0 } else { -1.0 };
    let mut u = s.count("sort_t");
    if !(waiting && side > 0.0 && u >= AT_WINDOW) {
        u += crate::DT;
    }
    if u >= ROUND {
        u = 0.0;
        side = if tagged && (side < 0.0 || waiting) { 1.0 } else { -1.0 };
    }
    s.count_to("sort_t", u);
    s.count_to("sort_side", side);
    s.point("blank_tags", !s.is("blank_tag"));
    s.point("key_case", s.is("blank_tag") && !tagged);
    s.point("claim_key", waiting && side > 0.0 && u >= AT_WINDOW);
    if s.used("blank_tags") && s.set("blank_tag") {
        s.sound("paper", s.point_pos("blank_tags").unwrap_or_default());
        s.progress();
    }
    if s.used("key_case") && s.set("key_case_tagged") {
        s.sound("tag_attach", s.point_pos("key_case").unwrap_or_default());
        s.progress();
    }
    if s.used("claim_key") && s.set("junction_key") {
        let at = s.point_pos("claim_key").unwrap_or_default();
        s.sound("case_open", at);
        s.sound("pickup", at);
        s.moot("jo_locked");
        s.answer("jo_reads");
        s.task(
            "Move the trolley out of the way",
            &[
                "The key opens the lock on the junction lever by the rails.",
                "The lever springs back before the trolley gets clear. Something has to hold it.",
                "Fit the locking head to the bolt driver in the field kit, throw the lever, then put a bolt through its marked joint.",
            ],
        );
    }
    let away =
        track(u, &[(0.0, 0.0), (1.0, 1.0), (2.5, 1.0), (3.5, 0.0), (7.5, 0.0), (8.5, 1.0), (10.0, 1.0), (11.0, 0.0)]);
    let down = track(
        u,
        &[
            (1.0, 0.0),
            (1.6, 1.0),
            (1.9, 1.0),
            (2.5, 0.0),
            (3.5, 0.0),
            (4.1, 1.0),
            (4.4, 1.0),
            (5.0, 0.0),
            (6.0, 0.0),
            (6.6, 1.0),
            (6.9, 1.0),
            (7.5, 0.0),
            (8.5, 0.0),
            (9.1, 1.0),
            (9.4, 1.0),
            (10.0, 0.0),
        ],
    );
    let grip =
        track(u, &[(1.6, 0.0), (1.9, 1.0), (4.1, 1.0), (4.4, 0.0), (6.6, 0.0), (6.9, 1.0), (9.1, 1.0), (9.4, 0.0)]);
    let bag = track(u, &[(2.5, 0.0), (3.5, 1.0), (7.5, 1.0), (8.5, 0.0)]);
    let up =
        track(u, &[(1.9, 0.0), (2.5, 1.0), (3.5, 1.0), (4.1, 0.0), (6.9, 0.0), (7.5, 1.0), (8.5, 1.0), (9.1, 0.0)]);
    s.set_mech("sort_x", side * away);
    s.set_mech("sort_down", down);
    s.set_mech("sort_grip", grip);
    let (b, a) = if side < 0.0 { ((bag, up), (0.0, 0.0)) } else { ((0.0, 0.0), (bag, up)) };
    for (n, v) in [("bag_a", a.0), ("bag_a_up", a.1), ("bag_b", b.0), ("bag_b_up", b.1)] {
        s.set_mech(n, v);
    }
    let lit = if s.mech("junction") > 0.6 { 1.0 } else { 0.0 };
    s.lights("junction_armed", lit, 0.1);
    let lit = if s.mech("switch") > 0.5 { 1.0 } else { 0.0 };
    s.lights("points_armed", lit, 0.1);
}

fn workshop(s: &mut Sim) {
    if s.within("workshop") && s.set("entered_workshop") {
        s.task("Find a way past the trolley", &[
            "The shutter to Arrivals is behind a loaded trolley. The lever by the rails runs it, but it is locked off. Its key is in case 44.",
            "Case 44 is on the shelf behind the glass. The arm only ever fetches cases that have a tag.",
            "Take a blank tag from the long bench, reach round the end of the glass and tie it to case 44. Then take the key at the claims window.",
        ]);
    }
    if s.used("took:bolt_driver") {
        s.say_once("mara_driver");
    }
    if s.within("workshop") && s.is("entered_workshop") && s.since("entered_workshop") > 3.0 {
        s.host("host_unattended", 20.0);
    }
    sorting(s);

    // The cabin locker may have been passed by; there is another pistol on the bench then.
    if s.is("entered_workshop") && !s.s.kit.has(Kind::FlarePistol) && s.used("took:bolt_driver") {
        s.set("no_pistol");
    }
    if s.used("junction_lever") && s.is("junction_key") && s.set("junction_unlocked") {
        s.sound("case_latch", s.point_pos("junction_lever").unwrap_or_default());
    }
    if s.used("junction_lever") && !s.is("junction_unlocked") {
        s.sound("door_locked", s.point_pos("junction_lever").unwrap_or_default());
        s.say_once("jo_locked");
        s.set("junction_refused");
    }
    s.nudge("junction_refused", 40.0, s.is("junction_key"), "jo_locked_plain");
    if s.used("junction_lever") && s.is("junction_unlocked") && !s.pinned("junction_pin") {
        s.drive("junction", 1.0, 5.0);
        s.count_to("junction_t", 0.0);
        s.sound("lever_throw", s.point_pos("junction_lever").unwrap_or_default());
        s.set("threw_junction");
    }
    if s.mech("junction") >= 1.0 && !s.pinned("junction_pin") {
        let t = s.count("junction_t") + crate::DT;
        s.count_to("junction_t", t);
        if t > 4.0 {
            s.drive("junction", 0.0, 1.6);
            s.sound("lever_return", s.point_pos("junction_lever").unwrap_or_default());
            s.set("junction_sprang");
            s.emit(Event::Cue("sprung".into()));
        }
    }
    if s.is("junction_sprang") && !s.is("trolley_clear") {
        s.say_once("jo_spring");
    }
    s.nudge("junction_sprang", 6.0, s.pinned("junction_pin") || s.is("trolley_clear"), "mara_driver_plain");
    if s.is("trolley_clear") {
        s.moot("jo_spring");
        s.moot("mara_driver");
        s.moot("mara_driver_plain");
    }
    // A pin through a lever at rest holds it at rest.
    let powered = s.mech("junction") > 0.6;
    if !s.is("trolley_clear") {
        s.drive("trolley", if powered { 1.0 } else { 0.0 }, if powered { 0.19 } else { 0.3 });
        if s.mech("trolley") >= 1.0 {
            s.set("trolley_clear");
            s.sound("trolley_impact", s.level.mark("trolley_end").0);
            s.lock("arrivals_shutter", false);
            s.open_door("arrivals_shutter");
            s.task(
                "Go through Arrivals 03 to the maintenance lift",
                &["The shutter behind the trolley is open. The lift is on the right-hand side of the hall."],
            );
            s.checkpoint("The workshop");
        }
    }
}

/// The clamp's spring latch: out of reach of a bolt while the jaws are shut on a carriage, and the thing to hold once
/// it has let one go.
fn latch(s: &mut Sim) {
    use crate::porter::Mode;
    let shut = s.s.porter.as_ref().is_some_and(|p| matches!(p.mode, Mode::Strain | Mode::Trapped | Mode::Down));
    s.point("clamp_pin", !shut);
    if s.is("porter_broke_free") && !s.is("porter_trapped") && s.set("latch_shown") {
        s.lights("clamp_fault", 1.0, 0.1);
        s.s.talk.interrupt("mara_angry");
        s.say("mara_latch");
        s.task(
            "Make the clamp hold the Porter",
            &[
                "The clamp had it and let go. Look at the column: what sprang open there has a marked joint, like the points.",
                "It is hunting. Stay back from the rail until it goes to its rounds again; the case is still on the spur.",
                "Put a bolt through the joint of the clamp's latch, keep the points pinned, and let it come for the case.",
            ],
        );
    }
    let held = s.pinned("clamp_pin") || s.is("porter_trapped");
    s.nudge("porter_broke_free", 20.0, held, "mara_latch_plain");
}

fn arrivals(s: &mut Sim) {
    if s.is("trolley_clear") && s.within("arrivals_door") && s.set("before_porter") {
        s.checkpoint("Arrivals 03");
    }
    if s.within("arrivals") && s.set("entered_arrivals") {
        s.s.host.want = 1.0;
        s.lights("arrivals_board", 1.0, 3.0);
        s.emit(crate::Event::Cue("flap_storm".into()));
    }
    if s.after("entered_arrivals", 2.2, "host_greets") {
        s.board("arrivals_line", "ALL 2,416 PASSENGERS ACCOUNTED FOR");
        s.say("host_all_accounted");
        s.s.host.quiet_until = s.s.tick + 60 * 20;
    }
    // It comes when the player is well into the hall, or has stood there long enough.
    if s.is("host_greets")
        && s.said("host_all_accounted")
        && (s.within("porter_cue") || s.since("host_greets") > 14.0)
        && s.set("porter_comes")
    {
        let at = s.level.mark("porter_drop").0;
        s.start_porter(at);
        s.sound("porter_rail_squeal", at);
        s.s.safe = false;
    }
    if s.after("porter_comes", 1.6, "mara_warns") {
        s.s.talk.interrupt("mara_tag_you");
        s.task(
            "Reach the maintenance lift",
            &[
                "The lift's own recall is dead while the Porter is on the main rail. It only ever goes where its rail goes.",
                "It collects tagged luggage nobody has claimed, just as the arm in the workshop did. There is an empty case on the maintenance spur.",
                "Tie Eli's tag to the case on the spur. When the Porter comes for it, throw the points lever and pin it before it springs back.",
            ],
        );
    }
    s.step_porter();
    let up = s.s.porter.is_some() && !s.is("porter_down");
    if up {
        s.s.safe = !s.level.in_zone("arrivals", s.s.player.pos + Vec3::Y * 0.2);
    }
    if s.is("was_tagged") {
        s.say_once("mara_tear");
    }
    if s.is("captured_once") && s.s.player.held {
        s.say_once(if s.s.player.weapon == Some(Weapon::Driver) { "mara_fight" } else { "mara_fight_hands" });
    }
    s.point("spur_case", s.is("has_tag") && !s.is("lure_set") && s.is("entered_arrivals"));
    if s.used("spur_case") && s.s.kit.take(Kind::TagGate12, 1) == 1 {
        s.set("lure_set");
        s.sound("tag_attach", s.point_pos("spur_case").unwrap_or_default());
        s.progress();
        s.s.host.memory.insert("used_the_tag".into());
    }
    if s.is("lure_set") && s.since("mara_warns") > 5.0 && !s.is("porter_clamped") {
        s.say_once("mara_lure");
        s.set("lure_seen");
    }
    s.nudge("lure_seen", 30.0, s.is("porter_clamped"), "mara_lure_plain");
    // The points: a sprung lever.
    if s.used("switch_lever") && !s.pinned("switch_pin") {
        s.drive("switch", 1.0, 6.0);
        s.count_to("switch_t", 0.0);
        s.sound("lever_throw", s.point_pos("switch_lever").unwrap_or_default());
    }
    for (lever, pin) in [("switch_lever", "switch_pin"), ("junction_lever", "junction_pin")] {
        if s.used(lever) && s.pinned(pin) {
            s.sound("door_locked", s.point_pos(lever).unwrap_or_default());
            s.emit(Event::Cue("pinned".into()));
        }
    }
    if s.struck("switch_pin", Weapon::Driver) && !s.s.kit.is_fitted(Kind::LockingHead) {
        s.progress();
    }
    if s.mech("switch") >= 1.0 && !s.pinned("switch_pin") {
        let t = s.count("switch_t") + crate::DT;
        s.count_to("switch_t", t);
        if t > 3.2 {
            s.drive("switch", 0.0, 1.8);
            s.sound("lever_return", s.point_pos("switch_lever").unwrap_or_default());
            s.emit(Event::Cue("sprung".into()));
        }
    }
    if s.is("porter_balked") && !s.is("lure_set") {
        s.host("host_empty_siding", 25.0);
    }
    if s.is("porter_at_bolt") && !s.is("porter_trapped") {
        s.say_once("mara_at_bolt");
    }
    if s.after("porter_drew_bolt", 0.6, "told_of_bolt") {
        s.host("host_drew_bolt", 5.0);
    }
    if s.is("porter_missed_lure") && !s.is("porter_trapped") {
        s.say_once("mara_points");
        let held = s.pinned("switch_pin") || s.is("porter_clamped");
        s.nudge("porter_missed_lure", 20.0, held, "mara_points_plain");
    }
    if s.is("porter_backed_out") && !s.is("porter_trapped") {
        s.say_once("mara_hold_points");
        let held = s.pinned("switch_pin") || s.is("porter_clamped");
        s.nudge("porter_backed_out", 15.0, held, "mara_hold_points_plain");
    }
    latch(s);
    if s.is("porter_trapped") {
        for l in [
            "mara_tear",
            "mara_fight",
            "mara_fight_hands",
            "mara_at_bolt",
            "mara_lure",
            "mara_points",
            "mara_hold_points",
            "mara_lure_plain",
            "mara_points_plain",
            "mara_hold_points_plain",
            "mara_angry",
            "mara_latch",
            "mara_latch_plain",
        ] {
            s.moot(l);
        }
        s.s.player.tagged = false;
        s.point("switch_lever", false);
    }
    // Quiet, for as long as it takes to notice it.
    if s.is("porter_down") {
        s.s.safe = true;
        s.s.host.want = 0.0;
        s.lights("clamp_fault", 0.0, 1.0);
    }
    if s.after("porter_down", 1.0, "hush") {
        s.s.talk.hush();
        s.lights("arrivals_board", 0.12, 5.0);
        s.board("arrivals_line", "");
        s.task(
            "Throw the lift's manual recall",
            &[
                "The Host was holding the lift. The recall beside its doors is wired straight to the car.",
                "The recall was isolated while the carriage was on the main rail. Now it is in the clamp.",
                "The yellow lever is on the right-hand wall of the hall, beside the lift doors.",
            ],
        );
    }
    // Wired to the car, not to the Host; its interlock wants the main rail empty where it passes the shaft.
    if s.used("lift_recall") && !s.is("lift_free") {
        let at = s.point_pos("lift_recall").unwrap_or_default();
        if s.is("porter_down") {
            s.set("lift_called");
            s.point("lift_recall", false);
            s.drive("recall", 1.0, 3.0);
            s.sound("lever_throw", at);
            s.progress();
        } else {
            s.sound("door_locked", at);
            s.say_once("jo_recall");
            s.set("recall_refused");
        }
    }
    s.nudge("recall_refused", 40.0, s.is("porter_down"), "jo_recall_plain");
    if s.after("lift_called", 2.0, "lift_free") {
        s.task("Take the maintenance lift", &["Its doors are open, on the right-hand side of the hall."]);
        s.sound("lift_stop", s.point_pos("lift_recall").unwrap_or_default());
        s.lights("lift", 1.0, 0.8);
        s.lock("lift_door", false);
        s.open_door("lift_door");
        s.lock("gallery_door", false);
    }
    if s.after("porter_down", 13.0, "eli_calls") {
        s.s.talk.interrupt("eli_mom");
        s.checkpoint("After the Porter");
    }
    if s.used("tried:lift_door") && !s.is("lift_free") {
        s.host("host_lift", 25.0);
    }
    if s.is("lift_free") && s.within("lift") {
        if s.set("in_lift") {
            // The boy is heard before the doors close, whatever the player does.
            if !s.is("eli_calls") {
                s.set("eli_calls");
                s.s.talk.interrupt("eli_mom");
            }
            s.shut_door("lift_door");
        }
    }
    if s.is("in_lift") && s.said("eli_mom") && s.since("in_lift") > 3.0 && !s.s.talk.busy() && s.set("ch1_done") {
        s.s.host.memory.insert("kept_quiet".into());
        s.go_to("ch2");
    }
}
