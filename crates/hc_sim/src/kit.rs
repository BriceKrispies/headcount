//! The field kit: a 7 x 5 foam tray, what fits in it, and what the weapons carry.

use serde::{Deserialize, Serialize};

pub const COLUMNS: u8 = 7;
pub const ROWS: u8 = 5;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Kind {
    BoltDriver,
    FlarePistol,
    ArcCutter,
    #[default]
    Bolt,
    Flare,
    Medkit,
    O2Tank,
    LockingHead,
    ReturnSpool,
    LongBurn,
    ImpactCap,
    Bypass,
    InsulatedGrip,
    TagGate12,
    Fuse,
    Spool,
}
use Kind::*;

impl Kind {
    pub const ALL: [Kind; 16] = [
        BoltDriver,
        FlarePistol,
        ArcCutter,
        Bolt,
        Flare,
        Medkit,
        O2Tank,
        LockingHead,
        ReturnSpool,
        LongBurn,
        ImpactCap,
        Bypass,
        InsulatedGrip,
        TagGate12,
        Fuse,
        Spool,
    ];
    /// Cells across and down before turning.
    pub fn cells(self) -> (u8, u8) {
        match self {
            BoltDriver => (7, 2),
            ArcCutter => (5, 1),
            O2Tank => (1, 2),
            Flare | Fuse => (1, 1),
            _ => (2, 1),
        }
    }
    pub fn stack(self) -> u32 {
        match self {
            Bolt => 18,
            Flare => 6,
            _ => 1,
        }
    }
    pub fn name(self) -> &'static str {
        match self {
            BoltDriver => "Bolt driver",
            FlarePistol => "Flare pistol",
            ArcCutter => "Arc cutter",
            Bolt => "Bolts",
            Flare => "Flares",
            Medkit => "Medical kit",
            O2Tank => "Oxygen tank",
            LockingHead => "Locking head",
            ReturnSpool => "Return spool",
            LongBurn => "Long-burn sleeve",
            ImpactCap => "Impact cap",
            Bypass => "Bypass module",
            InsulatedGrip => "Insulated grip",
            TagGate12 => "Luggage tag",
            Fuse => "Fuse",
            Spool => "Memory spool",
        }
    }
    pub fn about(self) -> &'static str {
        match self {
            BoltDriver => "Drives a steel bolt into anything softer than steel.",
            FlarePistol => "Lights a room. Burns hot enough to pass for a person.",
            ArcCutter => "Cuts restraints and live conductors.",
            Bolt => "Steel bolts for the driver.",
            Flare => "Red flares. Each burns for a while.",
            Medkit => "Closes wounds. Restores half your health.",
            O2Tank => "Refills your air in one go.",
            LockingHead => "Pins moving parts in place.",
            ReturnSpool => "Winds a placed pin back from a distance.",
            LongBurn => "A flare burns four times as long.",
            ImpactCap => "Flares stick to whatever they hit.",
            Bypass => "Bridges marked sockets with live current.",
            InsulatedGrip => "The cutter runs twice as long before it overheats.",
            TagGate12 => "ELI VALE. GATE 12. Someone has kept the string from fraying.",
            Fuse => "A ceramic fuse for a service panel.",
            Spool => "Six weeks old, by the date on the rim.",
        }
    }
    pub fn model(self) -> &'static str {
        match self {
            BoltDriver => "weapons/bolt_driver",
            FlarePistol => "weapons/flare_pistol",
            ArcCutter => "weapons/arc_cutter",
            Bolt => "items/bolt",
            Flare => "items/flare_shell",
            Medkit => "items/medkit",
            O2Tank => "items/o2_tank",
            LockingHead => "mods/locking_head",
            ReturnSpool => "mods/return_spool",
            LongBurn => "mods/long_burn_sleeve",
            ImpactCap => "mods/impact_cap",
            Bypass => "mods/bypass_module",
            InsulatedGrip => "mods/insulated_grip",
            TagGate12 => "items/tag_gate12",
            Fuse => "items/fuse",
            Spool => "items/memory_spool",
        }
    }
    pub fn weapon(self) -> Option<Weapon> {
        match self {
            BoltDriver => Some(Weapon::Driver),
            FlarePistol => Some(Weapon::Flare),
            ArcCutter => Some(Weapon::Cutter),
            _ => None,
        }
    }
    /// The weapon and socket a part belongs to.
    pub fn fits(self) -> Option<(Weapon, usize)> {
        match self {
            LockingHead => Some((Weapon::Driver, 0)),
            ReturnSpool => Some((Weapon::Driver, 1)),
            LongBurn => Some((Weapon::Flare, 0)),
            ImpactCap => Some((Weapon::Flare, 1)),
            Bypass => Some((Weapon::Cutter, 0)),
            InsulatedGrip => Some((Weapon::Cutter, 1)),
            _ => None,
        }
    }
    /// Cannot be thrown away.
    pub fn essential(self) -> bool {
        self.weapon().is_some() || self.fits().is_some() || matches!(self, TagGate12 | Fuse | Spool)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Weapon {
    Driver,
    Flare,
    Cutter,
}

impl Weapon {
    pub const ALL: [Weapon; 3] = [Weapon::Driver, Weapon::Flare, Weapon::Cutter];
    pub fn kind(self) -> Kind {
        [BoltDriver, FlarePistol, ArcCutter][self as usize]
    }
    pub fn magazine(self) -> u32 {
        [6, 1, 100][self as usize]
    }
    pub fn ammo(self) -> Option<Kind> {
        [Some(Bolt), Some(Flare), None][self as usize]
    }
    pub fn sockets(self) -> [Kind; 2] {
        [[LockingHead, ReturnSpool], [LongBurn, ImpactCap], [Bypass, InsulatedGrip]][self as usize]
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct Item {
    pub id: u32,
    pub kind: Kind,
    pub count: u32,
    pub x: u8,
    pub y: u8,
    pub turned: bool,
}

impl Item {
    pub fn size(&self) -> (u8, u8) {
        let (w, h) = self.kind.cells();
        if self.turned { (h, w) } else { (w, h) }
    }
    pub fn covers(&self, x: u8, y: u8) -> bool {
        let (w, h) = self.size();
        x >= self.x && x < self.x + w && y >= self.y && y < self.y + h
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct Fitted {
    pub mods: [bool; 2],
}

/// Tray, sleeve and the state of each weapon. Weapons keep their load and parts whether in the hand or in the foam.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct Kit {
    pub items: Vec<Item>,
    /// Essential things that found no room.
    pub sleeve: Vec<(Kind, u32)>,
    pub loaded: [u32; 3],
    pub fitted: [Fitted; 3],
    next: u32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Denied {
    NoRoom,
    WrongPart,
    SocketTaken,
    Essential,
    Nothing,
}

impl Kit {
    pub fn fits(&self, kind: Kind, turned: bool, x: u8, y: u8, except: Option<u32>) -> bool {
        let probe = Item { id: 0, kind, count: 1, x, y, turned };
        let (w, h) = probe.size();
        if x + w > COLUMNS || y + h > ROWS {
            return false;
        }
        !self.items.iter().filter(|i| Some(i.id) != except).any(|i| {
            let (iw, ih) = i.size();
            x < i.x + iw && i.x < x + w && y < i.y + ih && i.y < y + h
        })
    }

    pub fn spot(&self, kind: Kind) -> Option<(u8, u8, bool)> {
        let (w, h) = kind.cells();
        for turned in [false, true] {
            if turned && w == h {
                break;
            }
            for y in 0..ROWS {
                for x in 0..COLUMNS {
                    if self.fits(kind, turned, x, y, None) {
                        return Some((x, y, turned));
                    }
                }
            }
        }
        None
    }

    fn put(&mut self, kind: Kind, count: u32, x: u8, y: u8, turned: bool) -> u32 {
        self.next += 1;
        self.items.push(Item { id: self.next, kind, count, x, y, turned });
        self.next
    }

    /// Place an item at a cell if it fits there.
    pub fn place(&mut self, kind: Kind, count: u32, x: u8, y: u8, turned: bool) -> Result<u32, Denied> {
        if !self.fits(kind, turned, x, y, None) {
            return Err(Denied::NoRoom);
        }
        Ok(self.put(kind, count.min(kind.stack()), x, y, turned))
    }

    /// Take something in: top up stacks, then free cells, then repack, then the sleeve for essentials.
    /// Returns how many could not be taken.
    pub fn add(&mut self, kind: Kind, mut count: u32) -> u32 {
        for i in self.items.iter_mut().filter(|i| i.kind == kind) {
            let n = count.min(kind.stack() - i.count);
            i.count += n;
            count -= n;
        }
        while count > 0 {
            let n = count.min(kind.stack());
            if let Some((x, y, t)) = self.spot(kind) {
                self.put(kind, n, x, y, t);
            } else if self.pack_with(Some((kind, n))) {
                // placed by the repack
            } else if kind.essential() {
                self.sleeve.push((kind, n));
            } else {
                return count;
            }
            count -= n;
        }
        0
    }

    pub fn count(&self, kind: Kind) -> u32 {
        self.items.iter().filter(|i| i.kind == kind).map(|i| i.count).sum::<u32>()
            + self.sleeve.iter().filter(|s| s.0 == kind).map(|s| s.1).sum::<u32>()
    }

    pub fn has(&self, kind: Kind) -> bool {
        self.count(kind) > 0 || kind.fits().is_some_and(|(w, s)| self.fitted[w as usize].mods[s])
    }

    /// Remove `n` of a kind, smallest stacks first. Returns how many were removed.
    pub fn take(&mut self, kind: Kind, mut n: u32) -> u32 {
        let want = n;
        while n > 0 {
            if let Some(i) = self.items.iter_mut().filter(|i| i.kind == kind).min_by_key(|i| i.count) {
                let k = n.min(i.count);
                i.count -= k;
                n -= k;
                self.items.retain(|i| i.count > 0);
            } else if let Some(s) = self.sleeve.iter_mut().find(|s| s.0 == kind) {
                let k = n.min(s.1);
                s.1 -= k;
                n -= k;
                self.sleeve.retain(|s| s.1 > 0);
            } else {
                break;
            }
        }
        want - n
    }

    pub fn item(&self, id: u32) -> Option<&Item> {
        self.items.iter().find(|i| i.id == id)
    }
    pub fn at(&self, x: u8, y: u8) -> Option<&Item> {
        self.items.iter().find(|i| i.covers(x, y))
    }

    /// Move an item, merging into a stack of its kind or trading places with a single item it lands on.
    pub fn shift(&mut self, id: u32, x: u8, y: u8, turned: bool) -> Result<(), Denied> {
        let me = *self.item(id).ok_or(Denied::Nothing)?;
        if self.fits(me.kind, turned, x, y, Some(id)) {
            let i = self.items.iter_mut().find(|i| i.id == id).expect("just read");
            (i.x, i.y, i.turned) = (x, y, turned);
            return Ok(());
        }
        let probe = Item { x, y, turned, ..me };
        let (w, h) = probe.size();
        if x + w > COLUMNS || y + h > ROWS {
            return Err(Denied::NoRoom);
        }
        let under: Vec<Item> = self
            .items
            .iter()
            .filter(|i| i.id != id && (x..x + w).any(|cx| (y..y + h).any(|cy| i.covers(cx, cy))))
            .copied()
            .collect();
        let [other] = under[..] else { return Err(Denied::NoRoom) };
        if other.kind == me.kind && me.kind.stack() > 1 {
            let n = me.count.min(me.kind.stack() - other.count);
            if n == 0 {
                return Err(Denied::NoRoom);
            }
            self.items.iter_mut().find(|i| i.id == other.id).expect("listed").count += n;
            self.items.iter_mut().find(|i| i.id == id).expect("listed").count -= n;
            self.items.retain(|i| i.count > 0);
            return Ok(());
        }
        // Trade places: the other goes where this one was, either way round.
        let keep = self.items.clone();
        self.items.retain(|i| i.id != id && i.id != other.id);
        for t in [other.turned, !other.turned] {
            let fits_there = self.fits(other.kind, t, me.x, me.y, None);
            if fits_there && self.fits(me.kind, turned, x, y, None) {
                self.items.push(Item { x: me.x, y: me.y, turned: t, ..other });
                if self.fits(me.kind, turned, x, y, None) {
                    self.items.push(probe);
                    return Ok(());
                }
                self.items.pop();
            }
        }
        self.items = keep;
        Err(Denied::NoRoom)
    }

    pub fn rotate(&mut self, id: u32) -> Result<(), Denied> {
        let me = *self.item(id).ok_or(Denied::Nothing)?;
        let t = !me.turned;
        let (w, h) = Item { turned: t, ..me }.size();
        // Try to keep the grip point, then slide back inside the tray.
        for (x, y) in [(me.x, me.y), (me.x.min(COLUMNS - w.min(COLUMNS)), me.y.min(ROWS - h.min(ROWS)))] {
            if self.fits(me.kind, t, x, y, Some(id)) {
                return self.shift(id, x, y, t);
            }
        }
        Err(Denied::NoRoom)
    }

    /// Repack everything, largest first; sleeve items are taken into the tray when they fit.
    pub fn pack(&mut self) -> bool {
        self.pack_with(None)
    }

    fn pack_with(&mut self, extra: Option<(Kind, u32)>) -> bool {
        let before = self.clone();
        let mut todo: Vec<(Kind, u32, Option<u32>)> =
            self.items.iter().map(|i| (i.kind, i.count, Some(i.id))).collect();
        todo.extend(extra.map(|(k, n)| (k, n, None)));
        todo.sort_by_key(|(k, n, _)| {
            let (w, h) = k.cells();
            (std::cmp::Reverse(w as u32 * h as u32), std::cmp::Reverse(h), *k, std::cmp::Reverse(*n))
        });
        self.items.clear();
        for (kind, count, id) in todo {
            let Some((x, y, turned)) = self.spot(kind) else {
                *self = before;
                return false;
            };
            let id = id.unwrap_or_else(|| {
                self.next += 1;
                self.next
            });
            self.items.push(Item { id, kind, count, x, y, turned });
        }
        for (kind, n) in std::mem::take(&mut self.sleeve) {
            match self.spot(kind) {
                Some((x, y, t)) => {
                    self.put(kind, n, x, y, t);
                }
                None => self.sleeve.push((kind, n)),
            }
        }
        true
    }

    /// Fit a loose part to its weapon.
    pub fn fit(&mut self, part: Kind) -> Result<(Weapon, usize), Denied> {
        let (w, s) = part.fits().ok_or(Denied::WrongPart)?;
        if self.count(part) == 0 || self.count(w.kind()) == 0 {
            return Err(Denied::Nothing);
        }
        if self.fitted[w as usize].mods[s] {
            return Err(Denied::SocketTaken);
        }
        self.take(part, 1);
        self.fitted[w as usize].mods[s] = true;
        Ok((w, s))
    }

    /// Take a part off; it needs room in the foam or goes to the sleeve.
    pub fn strip(&mut self, w: Weapon, socket: usize) -> Result<Kind, Denied> {
        if !std::mem::take(&mut self.fitted[w as usize].mods[socket]) {
            return Err(Denied::Nothing);
        }
        let part = w.sockets()[socket];
        self.add(part, 1);
        Ok(part)
    }

    pub fn is_fitted(&self, part: Kind) -> bool {
        part.fits().is_some_and(|(w, s)| self.fitted[w as usize].mods[s])
    }

    /// Load from the tray. Returns the number of rounds moved.
    pub fn reload(&mut self, w: Weapon, up_to: u32) -> u32 {
        let Some(ammo) = w.ammo() else { return 0 };
        let n = (w.magazine() - self.loaded[w as usize].min(w.magazine())).min(up_to);
        let got = self.take(ammo, n);
        self.loaded[w as usize] += got;
        got
    }

    /// Put loaded rounds back in the tray; what does not fit stays loaded.
    pub fn unload(&mut self, w: Weapon) -> u32 {
        let Some(ammo) = w.ammo() else { return 0 };
        let n = self.loaded[w as usize];
        let left = self.add(ammo, n);
        self.loaded[w as usize] = left;
        n - left
    }

    /// Drop a whole stack onto the floor.
    pub fn drop(&mut self, id: u32) -> Result<(Kind, u32), Denied> {
        let i = *self.item(id).ok_or(Denied::Nothing)?;
        if i.kind.essential() {
            return Err(Denied::Essential);
        }
        self.items.retain(|k| k.id != id);
        Ok((i.kind, i.count))
    }

    /// The tray shown in the design's inventory picture.
    pub fn pictured() -> Kit {
        let mut k = Kit { loaded: [6, 1, 100], ..Default::default() };
        k.fitted[0].mods[0] = true;
        for (kind, n, x, y) in [
            (BoltDriver, 1, 0, 0),
            (FlarePistol, 1, 0, 2),
            (ArcCutter, 1, 2, 2),
            (Bolt, 18, 0, 3),
            (Flare, 2, 2, 3),
            (Medkit, 1, 3, 3),
            (O2Tank, 1, 6, 3),
            (ReturnSpool, 1, 0, 4),
            (TagGate12, 1, 2, 4),
        ] {
            k.place(kind, n, x, y, false).expect("the pictured tray fits");
        }
        k
    }
}
