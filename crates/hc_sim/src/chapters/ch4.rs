//! Muster: laundry overlook, wayfinding hall, passenger cabins, lifeboat gallery, muster station.

use crate::DT;
use crate::kit::Weapon;
use crate::sim::Sim;
use crate::state::Action;
use glam::Vec3;

/// The pin in the bar of cabin C12.
const BAR: &str = "far:c12_bar";
const MARA: &str = "people/mara";
/// The woman who answers twice.
const RUTH: (&str, &str) = ("c4_ruth", "people/survivor_h");
/// The three wards: key, leader first, then who follows.
const GROUPS: [(&str, &[(&str, &str)]); 3] = [
    ("a", &[("c4_sato_girl", "people/survivor_a"), ("c4_sato_boy", "people/survivor_a")]),
    (
        "b",
        &[
            ("c4_choir_1", "people/survivor_c"),
            ("c4_choir_2", "people/survivor_d"),
            ("c4_choir_3", "people/survivor_e"),
        ],
    ),
    ("c", &[("c4_cook_1", "people/survivor_f"), ("c4_cook_2", "people/survivor_g")]),
];
/// Already through, waiting by the boats: Howell, who would not lie down.
const WAITING: [(&str, &str, &str, &str); 1] = [("c4_howell", "people/survivor_b", "wait_1", "sit")];
/// Seconds a ward takes to get up off its bench, and how far forward that brings it.
const RISE: f32 = 0.8;
const STEP: f32 = 0.8;
/// How far the younger Sato's smaller legs leave him to be lifted onto the bench.
const PERCH: f32 = 0.08;
/// The three leads under the muster desk, in the salon board's colours; the yellow one feeds the loudspeaker.
const LEADS: [&str; 3] = ["blue", "yellow", "red"];
/// Seconds a wrong lead stays out, and the quiet the voice leaves before it answers again.
const LEAD_BACK: f32 = 5.0;
const AGAIN: f32 = 3.0;
/// The lines with a name in them, at which the seven look up, and how long their heads stay up.
const NAMES: [&str; 3] = ["c4_roll_ruth", "c4_roll_again", "c4_roll_eli"];
const HEADS_UP: f32 = 2.5;

/// Where each ward comes to a stop until Jo does something about it.
const STALLS: [u8; 3] = [D2, D3, X2S];
/// The boarding hall's own pipe over the south lane, for a level that has not drawn `orderly_hall`.
const HALL_PIPE: [Vec3; 4] = [
    Vec3::new(30.0, 10.7, -3.6),
    Vec3::new(52.0, 10.7, -3.6),
    Vec3::new(52.0, 10.7, -8.6),
    Vec3::new(30.0, 10.7, -8.6),
];

// Where a ward can be, or be heading.
const START: u8 = 0;
const D1: u8 = 1;
const X1: u8 = 2;
const D2: u8 = 3;
const X2S: u8 = 4;
const X2N: u8 = 5;
const D3: u8 = 6;
const LOBBY: u8 = 7;
const LINEN: u8 = 8;
const CARDS: u8 = 9;

/// Where a ward goes from `node` with the drums and the fire doors as they are; `None` is waiting.
fn next(group: usize, node: u8, drums: [u8; 3], door: u8) -> Option<u8> {
    match node {
        START => Some([D1, D2, X2S][group]),
        D1 => Some([LINEN, X1, START][drums[0] as usize]),
        X1 => (door == 1).then_some(D2),
        X2S => (door == 2).then_some(D2),
        D2 => Some([D3, X2N, LINEN][drums[1] as usize]),
        X2N => (door == 2).then_some(CARDS),
        D3 => Some([LOBBY, CARDS, LINEN][drums[2] as usize]),
        _ => None,
    }
}

fn mark_of(group: usize, node: u8) -> String {
    let g = GROUPS[group].0;
    match node {
        START => format!("start_{g}"),
        D1 => "n_d1".into(),
        X1 => "n_x1".into(),
        D2 => "n_d2".into(),
        X2S => "n_x2s".into(),
        X2N => "n_x2n".into(),
        D3 => "n_d3".into(),
        LOBBY => format!("lobby_{g}"),
        LINEN => format!("linen_{g}"),
        _ => format!("cards_{g}"),
    }
}

pub fn enter(s: &mut Sim) {
    s.lights("c4_red", 0.0, 0.05);
    s.lights("c4_exit", 0.0, 0.05);
    s.set_mech("light:c4_red", 0.0);
    s.set_mech("light:c4_exit", 0.0);
    // Where the Host has left the drums.
    for (name, at) in [("drum1", 0.0), ("drum2", 1.0), ("drum3", 1.0)] {
        s.set_mech(name, at);
    }
    for (key, people) in GROUPS {
        for (k, (id, model)) in people.iter().enumerate() {
            s.place_actor(id, model, &format!("seat_{key}{k}"));
            pose(s, id, "sit", "wait_huddle");
            s.actor(id).speed = 1.6;
        }
    }
    // The younger one, a head shorter than his sister.
    let boy = s.actor("c4_sato_boy");
    boy.scale = 0.82;
    boy.pos.y += PERCH;
    for (id, model, mark, clip) in WAITING {
        s.place_actor(id, model, mark);
        let a = s.actor(id);
        a.rest = clip.into();
        a.play(clip);
    }
    s.place_actor("mara", MARA, "mara4");
    pose(s, "mara", "roll_call", "roll_call");
    s.place_actor(RUTH.0, RUTH.1, "ruth");
    pose(s, RUTH.0, "wait_huddle", "wait_huddle");
    if let Some(at) = s.point_pos("c12_bar") {
        s.s.pins.push(crate::state::Pin { point: BAR.into(), pos: at, dir: Vec3::NEG_Z });
    }
    s.say("c4_ivo_free");
    s.say("c4_mara_below");
    s.task("Look over the boarding hall", &["The laundry is open to the hall on its far side."]);
}

fn pose(s: &mut Sim, id: &str, clip: &str, rest: &str) {
    let a = s.actor(id);
    a.rest = rest.into();
    a.play(clip);
}

pub fn step(s: &mut Sim) {
    let level = s.level.clone();
    for lead in level.solids.iter().filter(|g| g.id.starts_with("lead_")) {
        s.phys.set_solid(&lead.id, false);
    }
    laundry(s);
    cabins(s);
    fire_doors(s);
    drums(s);
    // Once they have been brought up to muster there is nowhere further to send them.
    if !s.is("c4_gathered") {
        wards(s);
    }
    boards(s);
    on_the_pipes(s);
    way_back(s);
    muster(s);
    after_a_stall(s);
}

/// What was only named when it mattered is said outright, once, to whoever is still stuck on it.
fn after_a_stall(s: &mut Sim) {
    if !s.is("c4_return") && s.within("hall") {
        s.set("c4_in_hall");
    }
    let live = s.is("c4_drum3_live");
    s.nudge("c4_dead_tried", 8.0, live, "c4_ivo_bypass_plain");
    s.nudge("c4_in_hall", 60.0, live, "c4_ivo_bypass_plain");
    let held = s.pinned("drum1_pin") && s.pinned("drum2_pin") || s.is("c4_all_in");
    s.nudge("c4_turned_back", 40.0, held, "c4_mara_turned_plain");
    for (key, line) in [("a", "c4_sato_stop_plain"), ("b", "c4_choir_stop_plain"), ("c", "c4_cook_stop_plain")] {
        let moved = s.is(&format!("c4_moved_{key}"));
        s.nudge(&format!("c4_stall_{key}"), 40.0, moved, line);
    }
    s.nudge("c4_at_linen", 40.0, false, "c4_mara_linen_plain");
    s.nudge("c4_at_cards", 40.0, false, "c4_mara_cards_plain");
    // The crawlers: said again in full to whoever is caught by one, or lingers under it.
    let back = s.is("c4_return");
    if s.s.player.held && !back {
        if s.within("corridor") {
            s.set("c4_caught_pipe");
        } else if s.within("hall") {
            s.set("c4_caught_gantry");
        }
    }
    let out = back || !s.within("corridor");
    s.nudge("c4_saw_crawler", 20.0, out, "c4_mara_pipe_plain");
    s.nudge("c4_caught_pipe", 2.0, back, "c4_mara_pipe_plain");
    let all = s.is("c4_all_in");
    s.nudge("c4_gantry", 45.0, all, "c4_mara_gantry_plain");
    s.nudge("c4_caught_gantry", 2.0, all, "c4_mara_gantry_plain");
}

fn laundry(s: &mut Sim) {
    if s.within("overlook") && s.set("c4_saw_hall") {
        s.say("c4_mara_wards");
        s.task(
            "Bring the three wards to the bridge lobby",
            &[
                "Look down from the rail. A drum sends whoever reaches it where its arm points. The call post on each ward's screen, at the west end, calls them on.",
                "A drum with power swings back when you leave it: a bolt with the locking head holds it. The dead one needs the bypass on your cutter. Only one fire door opens at a time.",
                "Turn the first drum to door one and the second to the bridge, and pin both. Feed the third and turn it to the bridge. Door one for Ward One, door two for the galley. Ward Two can go whenever you like.",
            ],
        );
    }
    if s.after("c4_saw_hall", 9.0, "c4_host_saw") {
        s.host("c4_host_seats", 25.0);
    }
    if s.used("took:c4_bypass") && s.set("c4_has_bypass") {
        s.say("c4_ivo_bypass");
        s.checkpoint("The laundry");
    }
}

/// The electrician's cabin is shut; its release can be seen, and hit, through the vent.
fn cabins(s: &mut Sim) {
    if s.struck("c14_release", Weapon::Driver) && s.set("c4_c14_open") {
        s.lock("cabin_b_door", false);
        s.open_door("cabin_b_door");
        s.sound("cable_release", s.point_pos("c14_release").unwrap_or_default());
        s.point("c14_release", false);
        s.progress();
    }
    // Next door the bar is held by a pin nobody can reach; a return spool winds it out through the vent.
    if s.used(&format!("unpinned:{BAR}")) && s.set("c4_c12_open") {
        s.lock("cabin_a_door", false);
        s.open_door("cabin_a_door");
        s.sound("cable_release", s.point_pos("c12_bar").unwrap_or_default());
        s.progress();
    }
    // The emergency locker in the last cabin opens to heat that stays on its sensor, high up: a flare has to stick there.
    let Some(sensor) = s.point_pos("c16_sensor") else { return };
    if !s.s.kit.is_fitted(crate::Kind::ImpactCap) && s.heat(sensor, 0.6).is_some() && s.set("c4_cap_cue") {
        s.emit(crate::sim::Event::Cue("needs_cap".into()));
    }
    let held = if s.heat(sensor, 0.4).is_some_and(|f| f.stuck) { s.count("c4_locker_heat") + crate::DT } else { 0.0 };
    s.count_to("c4_locker_heat", held);
    if held > 1.5 && s.set("c4_locker_open") {
        s.sound("relay_click", sensor);
        s.progress();
    }
}

/// One hydraulic pump, one fire door: a safety interlock the Host has no part in.
fn fire_doors(s: &mut Sim) {
    let was = s.count("c4_door") as u8;
    let mut now = was;
    for (k, lever) in [(1, "cross_a_lever"), (2, "cross_b_lever")] {
        if s.used(lever) {
            now = if now == k { 0 } else { k };
            s.sound("lever_throw", s.point_pos(lever).unwrap_or_default());
        }
    }
    if now == was {
        return;
    }
    s.count_to("c4_door", now as f32);
    for (k, door, lever) in [(1, "cross_a", "cross_a_lever"), (2, "cross_b", "cross_b_lever")] {
        s.drive(lever, (now == k) as u8 as f32, 3.0);
        s.lock(door, now != k);
        if now == k {
            s.open_door(door);
        } else {
            s.shut_door(door);
        }
    }
}

fn drum_at(s: &Sim, n: usize) -> u8 {
    (s.mech(["drum1", "drum2", "drum3"][n]) * 2.0).round() as u8
}

fn drums(s: &mut Sim) {
    let done = s.is("c4_all_in");
    for (n, name, lever, pin) in [
        (0, "drum1", "drum1_lever", "drum1_pin"),
        (1, "drum2", "drum2_lever", "drum2_pin"),
        (2, "drum3", "drum3_lever", ""),
    ] {
        let at = s.point_pos(lever).unwrap_or_default();
        let to = (s.s.mechs.get(name).map_or(0.0, |m| m.to) * 2.0).round() as u8;
        if s.used(lever) {
            if n == 2 && !s.is("c4_drum3_live") {
                s.sound("door_locked", at);
                s.say_once("c4_jo_dead");
                s.set("c4_dead_tried");
            } else if !pin.is_empty() && s.pinned(pin) {
                s.sound("door_locked", at);
            } else {
                s.drive(name, ((to + 1) % 3) as f32 * 0.5, 1.4);
                s.sound("relay_click", at);
                s.progress();
            }
            continue;
        }
        // A powered drum goes back to the Host's choosing once nobody is by it. The third is on Jo's own cell.
        if n == 2 {
            continue;
        }
        let host = [0, 2][n];
        let d = (at - s.s.player.pos) * Vec3::new(1.0, 0.3, 1.0);
        let key = format!("c4_away{n}");
        if done || d.length() < 5.5 || to == host || s.pinned(pin) {
            s.count_to(&key, 0.0);
            continue;
        }
        let t = s.count(&key) + crate::DT;
        s.count_to(&key, t);
        if t > 1.5 {
            s.drive(name, host as f32 * 0.5, 0.7);
            s.sound("lever_return", at);
            s.host("c4_host_signs", 30.0);
            if s.set("c4_turned_back") {
                s.say("c4_mara_turned");
            }
            for (key, people) in GROUPS {
                for (id, _) in people {
                    if s.is(&format!("c4_up_{key}")) && !s.actor(id).walking() {
                        pose(s, id, "look_back", "wait_huddle");
                    }
                }
            }
        }
    }
    if s.used("bridge:drum3_socket") && s.set("c4_drum3_live") {
        s.point("drum3_socket", false);
        s.say("c4_ivo_live");
    }
}

fn wards(s: &mut Sim) {
    let drums = [drum_at(s, 0), drum_at(s, 1), drum_at(s, 2)];
    let door = s.count("c4_door") as u8;
    let (mut linen, mut cards) = (false, false);
    for (g, (key, people)) in GROUPS.iter().enumerate() {
        let lead = people[0].0;
        let (sent, at_key, pause_key, inside) =
            (format!("c4_sent_{key}"), format!("c4_node_{key}"), format!("c4_pause_{key}"), format!("c4_in_{key}"));
        let tell = format!("tell_{key}");
        if s.used(&tell) && !s.is(&sent) && !s.is(&inside) {
            s.set(&sent);
            s.sound("pa_chime", s.point_pos(&tell).unwrap_or_default());
            s.say(["c4_sato_go", "c4_choir_go", "c4_cook_go"][g]);
            s.progress();
        }
        let call_again = g == 1 && s.is("c4_stall_b") && !s.is("c4_moved_b");
        s.point(&tell, call_again || !s.is(&sent) && !s.is(&inside));
        // Off the bench before anybody takes a step.
        let up = format!("c4_up_{key}");
        if s.is(&sent) && s.set(&up) {
            for (id, _) in *people {
                pose(s, id, "wait_huddle", "wait_huddle");
            }
        }
        if (0.0..RISE).contains(&s.since(&up)) {
            for (id, _) in *people {
                let a = s.actor(id);
                a.pos.x += STEP * DT / RISE;
                if *id == "c4_sato_boy" {
                    a.pos.y -= PERCH * DT / RISE;
                }
            }
            continue;
        }
        follow(s, people);
        let node = s.count(&at_key) as u8;
        if s.actor(lead).walking() {
            continue;
        }
        if node == LINEN || node == CARDS {
            let (flag, fetch) = if node == LINEN { (&mut linen, "fetch_linen") } else { (&mut cards, "fetch_cards") };
            *flag = true;
            s.say_once(if node == LINEN { "c4_mara_linen" } else { "c4_mara_cards" });
            if s.used(fetch) {
                for line in ["c4_mara_linen", "c4_mara_cards", "c4_mara_linen_plain", "c4_mara_cards_plain"] {
                    s.moot(line);
                }
                s.count_to(&at_key, START as f32);
                s.unset(&sent);
                let to = mark_of(g, START);
                s.walk_to(lead, &to);
                s.progress();
            }
            continue;
        }
        if node == LOBBY {
            if s.set(&inside) {
                s.say(["c4_sato_in", "c4_choir_in", "c4_cook_in"][g]);
                s.progress();
                s.checkpoint("Across");
            }
            continue;
        }
        if !s.is(&sent) {
            continue;
        }
        if node == STALLS[g] && stalled(s, g) {
            continue;
        }
        // Frightened people stop and look before each turn.
        let pause = s.count(&pause_key) + crate::DT;
        s.count_to(&pause_key, pause);
        if pause < 0.5 {
            continue;
        }
        if next(g, node, drums, door).is_some() {
            s.moot(["c4_sato_wait", "c4_choir_wait", "c4_cook_wait"][g]);
        }
        match next(g, node, drums, door) {
            // Somebody standing in the way: look again in half a second.
            Some(_) if s.s.tick % 30 != g as u64 * 10 => {}
            Some(to) => {
                let mark = mark_of(g, to);
                if s.walk_to(lead, &mark) {
                    s.count_to(&at_key, to as f32);
                    s.count_to(&pause_key, 0.0);
                    // Only the first drum points back the way they came.
                    if to == START {
                        s.unset(&sent);
                        s.say_once("c4_sato_back");
                    }
                }
            }
            None => {
                if pause > 3.0 {
                    s.say_once(["c4_sato_wait", "c4_choir_wait", "c4_cook_wait"][g]);
                }
                if pause > 40.0 {
                    s.s.host.memory.insert("left_waiting".into());
                    s.host("c4_host_waiting", 30.0);
                }
            }
        }
    }
    s.point("fetch_linen", linen);
    s.point("fetch_cards", cards);
    for (there, flag) in [(linen, "c4_at_linen"), (cards, "c4_at_cards")] {
        if there {
            s.set(flag);
        } else {
            s.unset(flag);
        }
    }
    if GROUPS.iter().all(|(k, _)| s.is(&format!("c4_in_{k}"))) && s.set("c4_all_in") {
        s.say("c4_mara_all_in");
    }
}

/// A ward that will not go on. True until Jo has answered: the children want to see Jo, the choir want to hear the call
/// again, the galley want light or company.
fn stalled(s: &mut Sim, g: usize) -> bool {
    let (key, lead) = (GROUPS[g].0, GROUPS[g].1[0].0);
    let (stall, moved) = (format!("c4_stall_{key}"), format!("c4_moved_{key}"));
    if s.is(&moved) {
        return false;
    }
    if s.set(&stall) {
        let lines: &[&str] = match g {
            0 => &["c4_sato_stop"],
            1 => &["c4_host_choir", "c4_choir_stop"],
            _ => &["c4_host_dim", "c4_cook_stop"],
        };
        for l in lines {
            s.say(l);
        }
        if g == 2 {
            s.lights("c4_galley", 0.08, 0.5);
        }
        pose(s, lead, "look_back", "wait_huddle");
    }
    let at = s.actor(lead).pos;
    let to = s.s.player.pos - at;
    let beside = Vec3::new(to.x, 0.0, to.z).length() < 2.8 && to.y.abs() < 1.2;
    let answered = match g {
        0 => beside,
        1 => s.used("tell_b"),
        _ => beside || s.heat(at, 5.0).is_some(),
    };
    if answered {
        s.set(&moved);
        for l in ["c4_sato_stop", "c4_host_choir", "c4_choir_stop", "c4_host_dim", "c4_cook_stop"] {
            if l.contains(["sato", "choir", "cook"][g]) || l == ["", "c4_host_choir", "c4_host_dim"][g] {
                s.moot(l);
            }
        }
        s.moot(["c4_sato_stop_plain", "c4_choir_stop_plain", "c4_cook_stop_plain"][g]);
        s.say(["c4_sato_ok", "c4_choir_ok", "c4_cook_ok"][g]);
        if g == 2 {
            s.lights("c4_galley", 1.0, 0.5);
        }
        s.progress();
    }
    !answered
}

/// The crawlers on the way out: one in the cabins on Jo's first time through, one over the boarding hall for the last
/// ward. Levers ring up the pipes.
fn on_the_pipes(s: &mut Sim) {
    if s.is("c4_saw_hall") && !s.is("c4_return") && s.set("c4_cabin_crawler") {
        s.start_orderly("orderly4", "orderly4");
    }
    let across = GROUPS.iter().filter(|(k, _)| s.is(&format!("c4_in_{k}"))).count();
    if across == 2 && s.set("c4_gantry") {
        s.start_orderly_or("orderly_hall", "orderly_hall", &HALL_PIPE);
        s.say("c4_mara_gantry");
        s.checkpoint("The last ward");
    }
    if s.is("c4_gantry") {
        for lever in ["cross_a_lever", "cross_b_lever", "drum1_lever", "drum2_lever", "drum3_lever"] {
            if s.used(lever) {
                let at = s.point_pos(lever).unwrap_or_default();
                s.noise(at, 20.0);
            }
        }
        s.step_orderly("orderly_hall");
    }
    if s.is("c4_cabin_crawler") && !s.is("c4_return") {
        s.step_orderly("orderly4");
        if s.within("corridor") && s.set("c4_saw_crawler") {
            s.say("c4_mara_pipe");
        }
    }
    if !s.is("c4_return") {
        let hunted = s.within("corridor") && s.is("c4_cabin_crawler") || s.within("hall") && s.is("c4_gantry");
        s.s.safe = !hunted;
    }
}

/// The others keep behind the one in front, by whatever way is open.
fn follow(s: &mut Sim, people: &[(&str, &str)]) {
    if s.s.tick % 15 != 0 {
        return;
    }
    for k in 1..people.len() {
        let ahead = s.actor(people[k - 1].0).pos;
        let pos = s.actor(people[k].0).pos;
        let gap = (ahead - pos) * Vec3::new(1.0, 0.0, 1.0);
        if gap.length() > 1.3 {
            let way = s.way(pos, ahead - gap.normalize_or_zero() * 0.9);
            let a = s.actor(people[k].0);
            (a.way, a.face, a.speed) = (way, None, 1.75);
        } else if gap.length() < 1.0 && s.actor(people[k].0).walking() {
            s.actor(people[k].0).way.clear();
            pose(s, people[k].0, "wait_huddle", "wait_huddle");
        }
    }
}

fn boards(s: &mut Sim) {
    const SAY: [[&str; 3]; 3] =
        [["LINEN", "DOOR 1", "BACK"], ["BRIDGE", "DOOR 2", "LINEN"], ["BRIDGE", "CARDS", "LINEN"]];
    for (n, id) in ["drum1", "drum2", "drum3"].into_iter().enumerate() {
        let text = if n == 2 && !s.is("c4_drum3_live") { "" } else { SAY[n][drum_at(s, n) as usize] };
        s.board(id, text);
        s.board(&format!("{id}_s"), text);
    }
    let there: usize = GROUPS.iter().filter(|(k, _)| s.is(&format!("c4_in_{k}"))).map(|(_, p)| p.len()).sum();
    s.board("lobby_count", &format!("AT THE BRIDGE\n{there}"));
}

/// The same cabins, with the lights down and two machines in them.
fn way_back(s: &mut Sim) {
    if s.after("c4_all_in", 5.0, "c4_return") {
        s.checkpoint("Back through the cabins");
        s.lights("c4_cabins", 0.12, 1.5);
        s.lights("c4_red", 1.0, 1.5);
        s.point("gallery4_crank", true);
        s.start_usher("usher4", "usher4_start");
        // The one from before is still on its pipe, unless this level was entered past it.
        if s.orderly("orderly4").is_none() {
            s.start_orderly("orderly4", "orderly4");
        }
        s.host("c4_host_dark", 30.0);
        s.say("c4_mara_come");
        s.task(
            "Get to the muster station, through the cabins",
            &[
                "Two of them are in the corridor. One turns to light, one to noise. Neither has to be fought.",
                "A flare thrown into an open cabin keeps the tall one busy. A bolt into a far wall draws the one on the ceiling.",
                "Put a bolt through the tall one's wheel, or cut its tether. Strike the west end to move the ceiling one, then hold the crank beside the shutter at the east end until it opens.",
            ],
        );
    }
    if !s.is("c4_return") {
        return;
    }
    s.step_usher("usher4");
    s.step_orderly("orderly4");
    // The crank is loud, and it stands under the only lamp.
    let crank = s.level.point("gallery4_crank").map(|p| p.at).unwrap_or_default();
    let wound = s.winding("gallery4_crank");
    if wound > 0.0 && (wound * 210.0) as u32 % 40 == 1 {
        s.noise(crank, 12.0);
        s.sound("relay_click", crank);
    }
    if !s.is("c4_wound") {
        s.set_mech("gallery4_wind", wound);
    }
    if s.used("gallery4_crank") && s.set("c4_wound") {
        s.point("gallery4_crank", false);
        s.lock("gallery4_door", false);
        s.open_door("gallery4_door");
        s.progress();
        gather(s);
    }
    if s.within("lifeboat") && s.set("c4_past") {
        s.s.host.memory.insert("came_back".into());
        s.checkpoint("Lifeboat gallery");
    }
    s.s.safe = s.is("c4_past") || !s.within("corridor");
}

fn muster(s: &mut Sim) {
    if s.is("c4_past") && s.within("muster") && s.set("c4_muster") {
        pose(s, "mara", "talk_a", "roll_call");
        s.actor("mara").look = "player".into();
        s.say("c4_mara_sit");
        s.checkpoint("Muster station");
        s.task("Hear the roll", &["Mara is reading it from paper."]);
    }
    leads(s);
    if s.after("c4_muster", 4.0, "c4_call") {
        s.actor("mara").look = "ruth".into();
        for line in ["c4_mara_count", "c4_mara_count2", "c4_roll_ruth", "c4_ruth_here", "c4_ruth_pa", "c4_mara_two"] {
            s.say(line);
        }
    }
    // The Host's face comes up behind her with the roll and goes with its voice.
    s.s.host.want = (s.is("c4_call") && !s.is("c4_pa_cut")) as u8 as f32;
    look_up_at_names(s);
    if s.said("c4_mara_two") {
        s.set("c4_hunt");
    }
    if s.is("c4_hunt") && !s.is("c4_pa_cut") {
        answering_still(s);
    }
    if s.is("c4_call") && s.is("c4_pa_cut") && !s.s.talk.busy() && s.set("c4_recall") {
        for line in [
            "c4_roll_again",
            "c4_ruth_again",
            "c4_mara_one",
            "c4_roll_eli",
            "c4_eli_here",
            "c4_eli_bell",
            "c4_eli_keep",
            "c4_eli_bag",
            "c4_mara_ask",
        ] {
            s.say(line);
        }
    }
    if s.said("c4_mara_ask") && !s.is("c4_gave") {
        pose(s, "mara", "look_up", "idle");
        s.actor("mara").look = "player".into();
        s.point("give_radio", true);
        s.task("Give Mara the radio", &["She is waiting with her hand out."]);
    }
    if s.used("give_radio") && s.set("c4_gave") {
        s.point("give_radio", false);
        s.s.player.radio = false;
        (s.s.player.action, s.s.player.t) = (Action::Give, 0);
        pose(s, "mara", "radio_receive", "radio_hold");
        s.sound("radio_close", s.point_pos("give_radio").unwrap_or_default());
        s.s.host.memory.insert("gave_her_the_radio".into());
        s.progress();
    }
    if s.after("c4_gave", 5.0, "c4_quiet") {
        s.actor("mara").look = String::new();
        s.say("c4_mara_love");
    }
    if s.after("c4_gave", 12.0, "c4_open") {
        s.actor("mara").look = "player".into();
        s.say("c4_mara_go");
        s.lights("c4_exit", 1.0, 1.0);
        s.lock("customs_door", false);
        s.open_door("customs_door");
        s.task("Go down to Customs", &["The stair door behind the muster desk is open."]);
    }
    if s.is("c4_open") && s.within("exit4") && !s.s.talk.busy() && s.set("c4_done") {
        s.go_to("ch5");
    }
}

/// The seven are brought up from the bridge lobby while the shutter is still between them and Jo.
fn gather(s: &mut Sim) {
    s.set("c4_gathered");
    for (key, people) in GROUPS {
        for (k, (id, model)) in people.iter().enumerate() {
            s.place_actor(id, model, &format!("muster_{key}{k}"));
            pose(s, id, "wait_huddle", "wait_huddle");
        }
    }
}

/// Their heads come up one after another, not as one; their arms stay in their blankets.
fn look_up_at_names(s: &mut Sim) {
    if !s.is("c4_gathered") {
        return;
    }
    let t = s.s.talk.t;
    let named = t < 1.5 && s.s.talk.now.as_deref().is_some_and(|l| NAMES.contains(&l));
    let left = if named { HEADS_UP } else { (s.count("c4_heads") - DT).max(0.0) };
    s.count_to("c4_heads", left);
    for (k, (id, _)) in GROUPS.iter().flat_map(|g| g.1).enumerate() {
        let up = left > 0.0 && (!named || t >= k as f32 * 0.12);
        s.actor(id).look = if up { "names".into() } else { String::new() };
    }
}

/// The same word, the same way, until its lead is cut.
fn answering_still(s: &mut Sim) {
    s.task(
        "Find out which voice is hers",
        &[
            "One answer came from the loudspeaker by the desk. Three leads run under the desk.",
            "They are the salon's colours. Only one of them feeds a loudspeaker.",
            "Cut the yellow lead at the back of the desk with the arc cutter.",
        ],
    );
    s.nudge("c4_hunt", 40.0, false, "c4_mara_lead_plain");
    s.nudge("c4_wrong_lead", 12.0, false, "c4_mara_lead_plain");
    let quiet = if s.s.talk.busy() { 0.0 } else { s.count("c4_pa_quiet") + DT };
    s.count_to("c4_pa_quiet", quiet);
    if quiet >= AGAIN {
        s.say("c4_ruth_pa");
    }
}

/// A wrong lead takes the desk lamp or the board out for a moment and comes back by itself.
fn leads(s: &mut Sim) {
    let armed = s.is("c4_hunt") && !s.is("c4_pa_cut");
    for colour in LEADS {
        let (id, down) = (format!("lead_{colour}"), format!("c4_down_{colour}"));
        if s.is_cut(&id) && s.set(&down) {
            s.sound("breaker_throw", s.point_pos(&id).unwrap_or_default());
            if colour == "yellow" {
                silence(s);
            } else {
                s.set("c4_wrong_lead");
                s.say(&format!("c4_mara_lead_{colour}"));
            }
        }
        if colour != "yellow" && s.since(&down) >= LEAD_BACK {
            s.s.cuts.remove(&id);
            s.unset(&down);
            s.sound("relay_click", s.point_pos(&id).unwrap_or_default());
        }
        let cut = s.is_cut(&id);
        s.set_mech(&format!("c4_cut_{colour}"), cut as u8 as f32);
        s.point(&id, armed && !cut);
    }
    s.lights("c4_desk", if s.is_cut("lead_blue") { 0.0 } else { 1.0 }, 0.1);
    s.board("muster_count", if s.is_cut("lead_red") { "" } else { "ABOARD 2416" });
}

fn silence(s: &mut Sim) {
    if !s.set("c4_pa_cut") {
        return;
    }
    s.moot("c4_ruth_pa");
    s.moot("c4_mara_lead_plain");
    if s.s.talk.now.as_deref() == Some("c4_ruth_pa") {
        s.s.talk.now = None;
    }
    s.s.host.memory.insert("cut_the_speakers".into());
    s.progress();
    s.task("Hear the roll", &["Mara is reading it from paper."]);
}
