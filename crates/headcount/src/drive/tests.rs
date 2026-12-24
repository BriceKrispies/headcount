use super::*;
use glam::Vec3;

fn content() -> Arc<Content> {
    // The tests run in the crate's directory.
    Arc::new(Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../assets")).unwrap())
}

fn quiet(level: &str) -> Driver {
    let mut d = Driver::new(content(), level);
    d.loud = false;
    d
}

/// Every input of a whole chapter, then the same from a save taken at several moments: the end must be the same.
#[test]
fn a_save_at_any_moment_goes_on_as_if_never_made() {
    let mut d = quiet("ch1");
    let log = std::rc::Rc::new(std::cell::RefCell::new(Vec::<(Input, u64)>::new()));
    let sink = log.clone();
    d.watch = Some(Box::new(move |s, _| sink.borrow_mut().push((s.last.clone(), s.s.tick))));
    d.chapter1().unwrap();
    let log = log.borrow();
    let n = log.iter().position(|(_, t)| *t + 30 > d.sim.s.tick).unwrap();
    let run = |cuts: &[usize]| {
        let mut s = Sim::new_game(d.content.clone(), "ch1");
        for (k, (i, _)) in log[..n].iter().enumerate() {
            if cuts.contains(&k) {
                let bytes = serde_json::to_vec(&s.s).unwrap();
                let last = s.last.clone();
                s = Sim::load(d.content.clone(), serde_json::from_slice(&bytes).unwrap());
                s.last = last;
            }
            s.step(i);
        }
        s
    };
    let whole = run(&[]);
    for k in 1..=6 {
        let again = run(&[n * k / 7]);
        let gap = (whole.s.player.pos - again.s.player.pos).length();
        assert!(gap < 0.02, "cut at {k}/7: the player ends {gap:.3} m away");
        assert_eq!(whole.s.flags, again.s.flags, "cut at {k}/7");
    }
}

fn at_the_porter() -> Driver {
    let mut d = quiet("ch1");
    d.to_arrivals().unwrap();
    d
}

/// Someone who freezes is tagged, warned, carried and hurt, but not killed at once.
#[test]
fn the_porter_gives_time_to_understand_it() {
    let mut d = at_the_porter();
    d.walk(Vec3::new(5.0, 0.0, -36.0), 0.8).unwrap();
    let start = d.sim.s.tick;
    let (mut tagged, mut hurt) = (None, None);
    for _ in 0..60 * 120 {
        let hp = d.sim.s.player.hp;
        if d.tick(Input::default()).is_err() {
            break;
        }
        let t = (d.sim.s.tick - start) as f32 / 60.0;
        if d.sim.s.player.tagged && tagged.is_none() {
            tagged = Some(t);
        }
        if d.sim.s.player.hp < hp && hurt.is_none() {
            hurt = Some(t);
        }
    }
    let end = (d.sim.s.tick - start) as f32 / 60.0;
    println!(
        "tagged {tagged:?}, first hurt {hurt:?}, end {end:.1} s, dead {:?}, hp {:.0}",
        d.sim.s.dead, d.sim.s.player.hp
    );
    assert!(tagged.is_some(), "never tagged");
    assert!(hurt.unwrap() - tagged.unwrap() > 1.5, "hurt too soon after the tag");
    assert!(end > 12.0, "over too fast");
}

#[test]
fn dying_leads_back_to_just_before() {
    let mut d = at_the_porter();
    let saved = d.saved.clone().unwrap();
    d.walk(Vec3::new(5.0, 0.0, -36.0), 0.8).unwrap();
    d.sim.s.player.hp = 1.0;
    while d.tick(Input::default()).is_ok() {
        assert!(d.sim.s.tick < 60 * 60 * 8, "one hit from death and never hit");
    }
    d.saved = Some(saved);
    d.reload().unwrap();
    assert!(d.sim.s.dead.is_none() && d.sim.s.player.hp > 50.0);
    d.finish_arrivals().unwrap();
}

/// The clamp's latch lets the first capture go, and a bolt through it holds the second.
#[test]
fn the_porter_is_held_only_once_the_latch_is_bolted() {
    let mut d = at_the_porter();
    d.walk(Vec3::new(2.4, 0.0, -24.0), 0.6).unwrap();
    d.until("the Host", 20.0, |s| s.said("host_all_accounted")).unwrap();
    d.first_pass().unwrap();
    assert!(d.sim.is("porter_clamped") && d.sim.is("porter_broke_free") && !d.sim.is("porter_trapped"));
    let nearest = std::rc::Rc::new(std::cell::Cell::new(f32::MAX));
    let sink = nearest.clone();
    d.watch = Some(Box::new(move |s, _| {
        if let Some((at, _)) = s.porter_place() {
            let away = (s.s.player.pos - at) * Vec3::new(1.0, 0.0, 1.0);
            sink.set(sink.get().min(away.length()));
        }
    }));
    d.second_pass().unwrap();
    assert!(d.sim.pinned("clamp_pin") && d.sim.is("porter_down"));
    assert!(nearest.get() < 2.75, "never within grab range: {:.2} m", nearest.get());
}

/// Without bolts, flares or the tag in hand the way on must still be open.
#[test]
fn an_empty_driver_does_not_end_the_game() {
    let mut d = at_the_porter();
    d.sim.s.kit.loaded = [0; 3];
    let n = d.sim.s.kit.count(Kind::Bolt);
    d.sim.s.kit.take(Kind::Bolt, n);
    d.use_point("supply_workshop").unwrap();
    assert!(d.sim.s.kit.count(Kind::Bolt) >= 2, "no bolts to be had");
    d.fill().unwrap();
    d.finish_arrivals().unwrap();
}

/// Straight to the workshop door: it keeps shut until the Porter has taken the case behind whoever stands there.
#[test]
fn the_porters_pass_is_not_missed_at_the_workshop_door() {
    let mut d = quiet("ch1");
    d.sim.set("entered_gate");
    d.sim.set("has_tag");
    d.sim.lock("workshop_door", false);
    d.sim.s.player.pos = Vec3::new(-3.0, 0.05, -4.0);
    d.walk(Vec3::new(-3.0, 0.0, -7.6), 0.4).unwrap();
    d.wait(0.5).unwrap();
    assert!(d.sim.is("gate_porter") && d.sim.s.doors["workshop_door"].locked);
    d.until("the case taken", 6.0, |s| s.is("gate_porter_takes")).unwrap();
    d.until("the door", 3.0, |s| !s.s.doors["workshop_door"].locked).unwrap();
    d.door("workshop_door").unwrap();
}

/// Points bolted open with nothing to fetch: it stops there, works the bolt out, and lets go when hit in the wrist.
#[test]
fn the_porter_draws_a_bolt_left_in_its_points() {
    for hit in [false, true] {
        let mut d = at_the_porter();
        d.pin_lever("switch_lever", "switch_pin").unwrap();
        d.walk(Vec3::new(0.0, 0.0, -29.0), 0.8).unwrap();
        let from = d.sim.s.tick;
        while !d.sim.is("porter_at_bolt") {
            d.tick(Input::default()).unwrap();
            assert!(d.sim.s.tick < from + 60 * 60, "it never came to its points");
        }
        if hit {
            let p = d.sim.s.porter.as_mut().unwrap();
            (p.mode, p.t) = (hc_sim::porter::Mode::Stun, 0);
        }
        d.wait(8.0).unwrap();
        assert_eq!(d.sim.pinned("switch_pin"), hit, "hit in the wrist: {hit}");
    }
}

/// Nobody strolls past the machines: the straight way on, without a lure, is caught by each of them.
#[test]
fn walking_straight_past_the_machines_is_caught() {
    let content = content();
    let start = |level: &str, at: Vec3| {
        let mut d = Driver::new(content.clone(), level);
        d.loud = false;
        hc_sim::chapters::equip_for(&mut d.sim);
        d.tick(Input::default()).unwrap();
        d.sim.s.player.pos = at;
        d
    };
    // The Usher, at the lift.
    let mut d = start("ch2", Vec3::new(20.5, 14.0, -44.0));
    d.sim.set("ch2_gallery_open");
    d.walk(Vec3::new(20.5, 14.0, -43.0), 0.5).unwrap();
    d.use_point("lift_call").unwrap();
    d.wait(6.0).unwrap();
    assert!(d.sim.s.stats.contains_key("seated"), "the Usher never caught someone waiting for the lift");
    // The Orderly, in the ward.
    let mut d = start("ch3", Vec3::new(23.7, 24.0, -64.5));
    d.until("the tray", 8.0, |s| s.is("c3_tray")).unwrap();
    d.walk(Vec3::new(38.0, 24.0, -70.0), 0.4).unwrap();
    let _ = d.sever("door_tape");
    assert!(d.sim.is("ward_caught"), "the Orderly never caught someone walking to the plant door");
}

/// The oxygen plant: the Orderly sleeps until a selector rings, comes to it, and a bolt in a far tank takes it away.
#[test]
fn a_selector_draws_the_orderly_and_a_bolt_draws_it_off() {
    let mut d = quiet("ch3");
    hc_sim::chapters::equip_for(&mut d.sim);
    d.tick(Input::default()).unwrap();
    d.sim.s.player.pos = Vec3::new(53.3, 24.0, -71.0);
    d.wait(2.0).unwrap();
    let place = |d: &Driver| d.sim.orderly_voice("plant").map(|o| (o.0, o.2)).unwrap();
    assert_eq!(place(&d).1, "asleep", "it woke before any selector was touched");
    d.use_point("valve_2").unwrap();
    d.creep(Vec3::new(50.5, 24.0, -69.0), 0.4).unwrap();
    d.until("the Orderly to reach the selector", 20.0, |s| {
        s.orderly_voice("plant").is_some_and(|o| o.2 == "listen" && o.0.x > 53.0 && (o.0.z + 71.0).abs() < 0.5)
    })
    .unwrap();
    d.draw_off().unwrap();
    assert!(place(&d).0.distance(Vec3::new(53.5, place(&d).0.y, -71.0)) > 5.0, "the bolt did not take it away");
    assert!(!d.sim.is("plant_caught"), "caught while keeping quiet");
    // Quiet settles it, line restored or not: back to its berth, and saving works again.
    d.until("the Orderly to fold up again", 35.0, |s| s.orderly_voice("plant").is_some_and(|o| o.2 == "asleep"))
        .unwrap();
    d.wait(0.1).unwrap();
    let berth = d.sim.level.mark("orderly_berth").0;
    let off = place(&d).0 - berth;
    assert!(Vec3::new(off.x, 0.0, off.z).length() < 0.1 && d.sim.s.safe, "not settled at its berth");
    // A step near it is enough now.
    d.walk(Vec3::new(48.5, 24.0, -69.5), 0.4).unwrap();
    d.until("the Orderly to wake", 2.0, |s| s.orderly_voice("plant").is_some_and(|o| o.2 != "asleep")).unwrap();
}

/// The simulation times people by a table of clip lengths; the models say what they really are.
#[test]
fn clips_are_as_long_as_the_game_thinks() {
    let assets = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../assets");
    let mut found = std::collections::BTreeSet::new();
    for e in std::fs::read_dir(assets.join("models/people")).unwrap() {
        let path = e.unwrap().path();
        let file = gltf::Gltf::open(&path).unwrap();
        for a in file.animations() {
            let name = a.name().unwrap().to_string();
            let end = a
                .channels()
                .filter_map(|c| c.reader(|_| file.blob.as_deref()).read_inputs()?.last())
                .fold(0.0f32, f32::max);
            if let Some(l) = hc_sim::actors::once(&name) {
                assert!((end - l).abs() < 0.06, "{name} in {} lasts {end:.2} s, not {l}", path.display());
            }
            found.insert(name);
        }
    }
    for (name, _) in hc_sim::actors::ONCE {
        assert!(found.contains(name), "nobody has the clip '{name}'");
    }
}

/// Everything a level or a chapter calls by name is there: models, materials, sounds, lines, marks, zones and points.
#[test]
fn every_name_leads_to_something() {
    let c = content();
    let assets = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../assets");
    let read =
        |p: &str| -> serde_json::Value { serde_json::from_slice(&std::fs::read(assets.join(p)).unwrap()).unwrap() };
    let (sounds, materials) = (read("data/sounds.json"), read("data/materials.json"));
    let materials = materials.get("materials").unwrap_or(&materials);
    let mut missing = vec![];
    let mut need = |ok: bool, what: String| {
        if !ok {
            missing.push(what);
        }
    };
    for (id, l) in &c.levels {
        for m in l.props.iter().map(|p| &p.model).chain(l.doors.iter().map(|d| &d.model)) {
            need(m == "none" || assets.join(format!("models/{m}.glb")).exists(), format!("{id}: model {m}"));
        }
        for s in &l.solids {
            need(s.mat.is_empty() || materials.get(&s.mat).is_some(), format!("{id}: material {}", s.mat));
        }
        for s in &l.sounds {
            need(sounds.get(&s.sound).is_some(), format!("{id}: sound {}", s.sound));
        }
        for p in &l.pickups {
            let ok = match p.item.split_once(':') {
                Some(("recording", r)) => c.recordings.contains_key(r),
                Some((_, n)) => c.notes.contains_key(n),
                None => hc_sim::player::kind_named(&p.item).is_some(),
            };
            need(ok, format!("{id}: item {}", p.item));
        }
        let file = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("../hc_sim/src/chapters/{id}.rs"));
        let code = std::fs::read_to_string(file).unwrap();
        let mut each = |call: &str, ok: &dyn Fn(&str) -> bool| {
            for part in code.split(&format!(".{call}(\"")).skip(1) {
                let name = part.split('"').next().unwrap_or_default();
                need(ok(name), format!("{id}: {call} {name}"));
            }
        };
        let point = |n: &str| l.points.iter().any(|p| p.id == n);
        for call in ["point", "point_pos", "point_on", "struck"] {
            each(call, &point);
        }
        each("used", &|n| n.contains(':') || point(n));
        each("mark", &|n| l.marks.contains_key(n));
        each("within", &|n| l.zones.contains_key(n));
        each("sound", &|n| sounds.get(n).is_some());
        for call in ["say", "say_once", "answer", "moot", "host", "interrupt"] {
            each(call, &|n| c.lines.contains_key(n));
        }
        for call in ["open_door", "shut_door", "lock"] {
            each(call, &|n| l.doors.iter().any(|d| d.id == n));
        }
    }
    assert!(missing.is_empty(), "{}", missing.join("\n"));
}

fn with_part(d: &mut Driver, part: Kind, on: Weapon, fitted: bool) {
    let kit = &mut d.sim.s.kit;
    if fitted && !kit.is_fitted(part) {
        kit.add(part, 1);
        kit.fit(part).unwrap();
    } else if !fitted && kit.is_fitted(part) {
        kit.strip(on, part.fits().unwrap().1).unwrap();
    }
    assert_eq!(kit.is_fitted(part), fitted);
}

/// A flare on the sensor by the ceiling opens the stores in C16 with the impact cap and not without it.
#[test]
fn only_a_flare_that_sticks_opens_the_stores() {
    for cap in [true, false] {
        let mut d = quiet("ch4");
        hc_sim::chapters::equip_for(&mut d.sim);
        d.tick(Input::default()).unwrap();
        with_part(&mut d, Kind::ImpactCap, Weapon::Flare, cap);
        d.sim.s.player.pos = Vec3::new(67.0, 8.0, -31.2);
        let sensor = d.sim.point_pos("c16_sensor").unwrap();
        d.shoot(Weapon::Flare, sensor).unwrap();
        d.wait(4.0).unwrap();
        assert_eq!(d.sim.is("c4_locker_open"), cap, "cap fitted: {cap}");
    }
}

/// The pin in the bar of C12 answers to a spool aimed at it through the vent, and to nothing else.
#[test]
fn only_a_spool_at_the_vent_draws_the_bar() {
    let vent = Vec3::new(57.6, 8.0, -28.4);
    for (spool, stand, opens) in [(true, vent, true), (false, vent, false), (true, Vec3::new(60.0, 8.0, -26.0), false)]
    {
        let mut d = quiet("ch4");
        hc_sim::chapters::equip_for(&mut d.sim);
        d.tick(Input::default()).unwrap();
        with_part(&mut d, Kind::ReturnSpool, Weapon::Driver, spool);
        d.sim.s.player.pos = stand;
        let bar = d.sim.point_pos("c12_bar").unwrap();
        d.equip(Weapon::Driver).unwrap();
        d.look(bar, 0.5).unwrap();
        d.tick(Input { tool: true, ..Default::default() }).unwrap();
        d.wait(0.5).unwrap();
        assert_eq!(d.sim.is("c4_c12_open"), opens, "spool fitted: {spool}, from {stand}");
    }
}

/// The attendant on the salon floor goes where the booth's lamp throws its light, and the panel's lock answers
/// only to it standing on the plate.
#[test]
fn the_attendant_follows_the_booth_lamp_onto_its_plate() {
    let mut d = quiet("ch2");
    hc_sim::chapters::equip_for(&mut d.sim);
    d.tick(Input::default()).unwrap();
    d.sim.set("ch2_in_salon");
    d.sim.s.player.pos = Vec3::new(19.9, 14.0, -55.6);
    let at = |d: &Driver| d.sim.usher("usher2").unwrap().pos;
    d.wait(1.5).unwrap();
    assert!(d.sim.usher("usher2").unwrap().mode != hc_sim::machines::usher::Mode::Seated, "no answer in two seconds");
    d.wait(4.0).unwrap();
    assert!((at(&d).z + 59.5).abs() < 0.4, "not at the pool: {}", at(&d));
    assert!(!d.sim.is("ch2_interlock"), "released with nothing on the plate");

    d.swing_lamp(1.0).unwrap();
    d.wait(3.0).unwrap();
    assert!((at(&d).z + 51.5).abs() < 0.4, "not led past the plate: {}", at(&d));
    assert!(!d.sim.is("ch2_interlock"), "released by walking over the plate");

    d.swing_lamp(0.7).unwrap();
    d.wait(3.0).unwrap();
    assert!(d.sim.is("ch2_interlock"), "stood at {} and still locked", at(&d));
}

/// The dining doors go by the garden's sun: they open for a pinned evening or for no sun, and not for one let go.
#[test]
fn the_salon_opens_at_dinner_or_in_the_dark() {
    let garden = || {
        let mut d = quiet("ch2");
        hc_sim::chapters::equip_for(&mut d.sim);
        d.tick(Input::default()).unwrap();
        d.sim.s.player.pos = Vec3::new(7.9, 14.0, -34.3);
        d.wait(0.5).unwrap();
        d
    };
    let doors = |d: &Driver| d.sim.s.doors["dining_door"].open;

    let mut d = garden();
    assert!(!doors(&d), "it is six in the morning");
    d.use_point("sun_crank").unwrap();
    d.wait(1.0).unwrap();
    assert!(doors(&d), "wound over");
    d.wait(6.0).unwrap();
    assert!(!doors(&d) && d.sim.mech("garden_sun") < 0.01, "the sun runs back and the doors with it");

    let mut d = garden();
    d.sundial().unwrap();
    d.wait(12.0).unwrap();
    assert!(doors(&d), "pinned at dinner");

    let mut d = garden();
    let sun = d.sim.point_pos("sun_shot").unwrap();
    d.shoot(Weapon::Driver, sun).unwrap();
    d.wait(8.0).unwrap();
    assert!(d.sim.is("ch2_sun_out") && doors(&d), "no sun at all");
}

/// A recall that looks toward the bar and misses it says so, and leaves the player's own bolt where it is.
#[test]
fn a_missed_bar_does_not_cost_another_pin() {
    let mut d = quiet("ch4");
    hc_sim::chapters::equip_for(&mut d.sim);
    d.tick(Input::default()).unwrap();
    with_part(&mut d, Kind::ReturnSpool, Weapon::Driver, true);
    let mut own = d.sim.s.pins[0].clone();
    (own.point, own.pos) = ("own".into(), Vec3::new(60.0, 9.0, -20.0));
    d.sim.s.pins.push(own);
    d.sim.s.player.pos = Vec3::new(60.0, 8.0, -26.0);
    let bar = d.sim.point_pos("c12_bar").unwrap();
    d.equip(Weapon::Driver).unwrap();
    d.look(bar, 0.5).unwrap();
    d.tick(Input { tool: true, ..Default::default() }).unwrap();
    d.wait(0.5).unwrap();
    assert_eq!(d.sim.s.pins.len(), 2, "both pins stay");
}

/// At muster the loudspeaker goes on answering until its own lead is cut; the other two come back and nothing is lost.
#[test]
fn only_the_yellow_lead_silences_the_second_ruth() {
    let mut d = quiet("ch4");
    hc_sim::chapters::equip_for(&mut d.sim);
    d.tick(Input::default()).unwrap();
    d.sim.set("c4_past");
    d.sim.s.player.pos = Vec3::new(73.4, 8.0, -5.6);
    d.until("the two answers", 70.0, |s| s.point_on("lead_yellow")).unwrap();
    let answers = |s: &Sim| s.s.talk.now.as_deref() == Some("c4_ruth_pa");
    for wrong in ["blue", "red"] {
        d.cut_lead(wrong).unwrap();
        d.wait(1.0).unwrap();
        assert!(!d.sim.is("c4_pa_cut"), "{wrong} is not the speakers");
        assert_eq!(d.sim.lamp("c4_desk") < 0.5, wrong == "blue", "the desk lamp with {wrong} cut");
        assert_eq!(d.sim.s.boards["muster_count"].is_empty(), wrong == "red", "the board with {wrong} cut");
        d.wait(6.0).unwrap();
        assert!(!d.sim.is_cut(&format!("lead_{wrong}")), "{wrong} did not come back");
        assert!(d.sim.lamp("c4_desk") > 0.5 && !d.sim.s.boards["muster_count"].is_empty());
        d.until("it answering again", 20.0, answers).unwrap();
    }
    assert!(d.sim.s.host.want > 0.5, "no face while it answers");
    d.cut_lead("yellow").unwrap();
    d.tick(Input::default()).unwrap();
    assert!(d.sim.is("c4_pa_cut") && d.sim.s.host.want == 0.0);
    for _ in 0..60 * 12 {
        d.tick(Input::default()).unwrap();
        assert!(!answers(&d.sim), "it answered with its lead cut");
    }
    d.until("her asking", 100.0, |s| s.point_on("give_radio")).unwrap();
}

/// The paper on the lectern takes no signature until Jo has taken the tag off her own case.
#[test]
fn the_manifest_waits_for_the_tag() {
    let mut d = quiet("ch5");
    hc_sim::chapters::equip_for(&mut d.sim);
    d.tick(Input::default()).unwrap();
    let lectern = Vec3::new(29.0, 0.0, -0.5);
    d.steer(lectern, false).unwrap();
    d.use_point("manual_post").unwrap();
    d.wait(0.5).unwrap();
    assert!(!d.sim.is("signed_manifest"), "signed on walking in");
    d.steer(Vec3::new(38.9, 0.0, 4.0), false).unwrap();
    d.search_the_decks().unwrap();
    d.steer(lectern, false).unwrap();
    d.use_point("manual_post").unwrap();
    d.wait(0.5).unwrap();
    assert!(!d.sim.is("signed_manifest"), "signed before the tag was taken");
    d.take_tag().unwrap();
    d.use_point("manual_post").unwrap();
    d.wait(0.5).unwrap();
    assert!(d.sim.is("signed_manifest"), "the paper still refuses her with her tag in hand");
}

/// Walking on in one direction over open floor never catches: a step that falls below two fifths of the last one's length, with
/// at least another metre walked straight on right after it, had nothing in its way.
#[test]
fn walking_does_not_catch_on_open_floor() {
    let mut caught = vec![];
    let mut steps = 0;
    for level in ["ch1", "ch2", "ch3", "ch4", "ch5"] {
        let d = quiet(level);
        for room in &d.sim.level.rooms {
            let (a, b) = (room.min, room.max);
            let mid = Vec3::new((a.x + b.x) * 0.5, a.y + 0.05, (a.z + b.z) * 0.5);
            for way in 0..8 {
                let mut sim = quiet(level).sim;
                sim.s.player.pos = mid;
                sim.s.player.yaw = way as f32 * std::f32::consts::FRAC_PI_4 + 0.1;
                let fwd = Vec3::new(-sim.s.player.yaw.sin(), 0.0, -sim.s.player.yaw.cos());
                let (mut went, mut free) = (vec![], vec![]);
                for k in 0..150 {
                    let was = sim.s.player.pos;
                    // Nothing that a body could touch: from ankle to shoulder, ahead and to both sides of ahead.
                    free.push([0.06, 0.3, 0.6, 1.0, 1.4].iter().all(|h| {
                        [-1.3f32, -0.9, -0.5, 0.0, 0.5, 0.9, 1.3].iter().all(|a| {
                            let dir = glam::Quat::from_rotation_y(*a) * fwd;
                            sim.phys.ray(was + Vec3::Y * *h, dir, 0.5).is_none()
                        })
                    }));
                    sim.step(&Input { walk: [0.0, 1.0], sprint: way % 2 == 0 && k > 10, ..Default::default() });
                    went.push((sim.s.player.pos - was).dot(fwd));
                }
                steps += went.len();
                for k in 20..went.len() - 40 {
                    if free[k]
                        && went[k] < went[k - 1] * 0.4
                        && went[k - 1] > 0.03
                        && went[k..k + 40].iter().sum::<f32>() > 1.0
                    {
                        caught.push(format!(
                            "{level} {} way {way} step {k}: {:.3} after {:.3}",
                            room.id,
                            went[k],
                            went[k - 1]
                        ));
                    }
                }
            }
        }
    }
    assert!(steps > 10_000);
    assert!(caught.is_empty(), "{} of {steps} steps caught:\n{}", caught.len(), caught.join("\n"));
}
