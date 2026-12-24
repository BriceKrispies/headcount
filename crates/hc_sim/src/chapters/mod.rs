//! What each part of the ship does. One function per level, run every tick; everything it remembers is in the state.

use crate::sim::Sim;

mod ch1;
mod ch2;
mod ch3;
mod ch4;
mod ch5;

use crate::kit::{Kind, Weapon};

pub const ORDER: [&str; 5] = ["ch1", "ch2", "ch3", "ch4", "ch5"];

/// Called when a level is entered for the first time.
pub fn enter(s: &mut Sim) {
    let (p, yaw) = s.level.mark("start");
    s.s.player.pos = p;
    // Marks face +Z at 0; the player's yaw is 0 facing -Z.
    s.s.player.yaw = (yaw + 180.0).to_radians();
    for d in s.level.clone().doors.iter() {
        s.lock(&d.id, d.locked);
    }
    for b in s.level.clone().boards.iter().filter(|b| !b.portrait) {
        s.s.boards.insert(b.id.clone(), b.text.clone());
    }
    (s.s.host.face, s.s.host.want) = (0.0, 0.0);
    s.unset("host_eyes_shut");
    match s.level.id.as_str() {
        "ch1" => ch1::enter(s),
        "ch2" => ch2::enter(s),
        "ch3" => ch3::enter(s),
        "ch4" => ch4::enter(s),
        "ch5" => ch5::enter(s),
        _ => {}
    }
    s.checkpoint("start");
}

pub fn step(s: &mut Sim) {
    s.targets.clear();
    match s.level.id.as_str() {
        "ch1" => ch1::step(s),
        "ch2" => ch2::step(s),
        "ch3" => ch3::step(s),
        "ch4" => ch4::step(s),
        "ch5" => ch5::step(s),
        _ => {}
    }
}

/// What a player would be carrying by a level: for chapter replay and for trying a level on its own.
pub fn equip_for(s: &mut Sim) {
    let n = s.level.chapter;
    let mut k = crate::Kit::default();
    let mut give = |kind: Kind, count: u32| {
        k.add(kind, count);
    };
    if n >= 2 {
        for (kind, count) in [
            (Kind::BoltDriver, 1),
            (Kind::FlarePistol, 1),
            (Kind::Bolt, 14),
            (Kind::Flare, 4),
            (Kind::Medkit, 1),
            (Kind::LockingHead, 1),
        ] {
            give(kind, count);
        }
    }
    if n >= 3 {
        give(Kind::ArcCutter, 1);
        give(Kind::ReturnSpool, 1);
    }
    if n >= 4 {
        give(Kind::LongBurn, 1);
        give(Kind::ImpactCap, 1);
    }
    if n >= 5 {
        give(Kind::Bypass, 1);
        give(Kind::InsulatedGrip, 1);
    }
    for part in
        [Kind::LockingHead, Kind::ReturnSpool, Kind::LongBurn, Kind::ImpactCap, Kind::Bypass, Kind::InsulatedGrip]
    {
        let _ = k.fit(part);
    }
    k.reload(Weapon::Driver, 6);
    k.reload(Weapon::Flare, 1);
    s.s.kit = k;
    if n >= 2 {
        s.want_weapon(Some(Weapon::Driver));
    }
}
