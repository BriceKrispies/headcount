//! What a level file says: rooms, solids, props, lamps, doors and the named points the game's logic refers to.
//!
//! Engine axes: metres, Y up. Yaw in degrees, 0 faces +Z, positive turns toward +X.

use glam::{Quat, Vec3};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Level {
    pub id: String,
    pub title: String,
    pub chapter: u32,
    pub rooms: Vec<Room>,
    #[serde(default)]
    pub solids: Vec<Solid>,
    #[serde(default)]
    pub ramps: Vec<Ramp>,
    #[serde(default)]
    pub props: Vec<Prop>,
    #[serde(default)]
    pub lamps: Vec<Lamp>,
    #[serde(default)]
    pub doors: Vec<DoorDef>,
    #[serde(default)]
    pub zones: BTreeMap<String, [Vec3; 2]>,
    /// Places: x, y, z, yaw.
    #[serde(default)]
    pub marks: BTreeMap<String, [f32; 4]>,
    #[serde(default)]
    pub paths: BTreeMap<String, Vec<Vec3>>,
    #[serde(default)]
    pub points: Vec<Point>,
    #[serde(default)]
    pub signs: Vec<Sign>,
    #[serde(default)]
    pub boards: Vec<BoardDef>,
    /// Steam, dust and drips that belong to the place.
    #[serde(default)]
    pub emitters: Vec<Emitter>,
    #[serde(default)]
    pub sounds: Vec<SoundDef>,
    #[serde(default)]
    pub pickups: Vec<PickupDef>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Wall {
    N,
    S,
    E,
    W,
    Floor,
    Ceiling,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Opening {
    /// n is -Z, s is +Z, e is +X, w is -X.
    pub wall: Wall,
    /// World x (n, s) or z (e, w) of the middle; for floor and ceiling the middle x.
    pub at: f32,
    #[serde(default)]
    pub at2: f32,
    pub w: f32,
    pub h: f32,
    #[serde(default)]
    pub sill: f32,
    /// Closed to walking by glass.
    #[serde(default)]
    pub glass: bool,
    /// Glass in one sheet, without glazing bars, so that what is outside is seen whole.
    #[serde(default)]
    pub clear: bool,
    /// How far outside the wall the foot of the glass stands; the panes lean in to meet the wall at the top.
    #[serde(default)]
    pub lean: f32,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Room {
    pub id: String,
    pub name: String,
    pub min: Vec3,
    pub max: Vec3,
    /// Which set of architecture the shell is built from.
    pub style: String,
    /// rubber, metal, carpet, tile, grate, wet
    pub floor: String,
    #[serde(default)]
    pub openings: Vec<Opening>,
    #[serde(default = "yes")]
    pub air: bool,
    #[serde(default)]
    pub amb: String,
    /// Overrides of the level's look, by field name.
    #[serde(default)]
    pub look: BTreeMap<String, serde_json::Value>,
    /// Leave out walls (letters) that open entirely on another room.
    #[serde(default)]
    pub no_walls: Vec<Wall>,
}

fn yes() -> bool {
    true
}
fn one() -> f32 {
    1.0
}

/// A box standing on `at`.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Solid {
    pub at: Vec3,
    pub size: Vec3,
    #[serde(default)]
    pub yaw: f32,
    /// Material when the shell should show it; empty for an invisible wall.
    #[serde(default)]
    pub mat: String,
    #[serde(default)]
    pub id: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Ramp {
    /// Middle of the lower and of the upper edge.
    pub from: Vec3,
    pub to: Vec3,
    pub width: f32,
    #[serde(default = "yes")]
    pub stairs: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Prop {
    pub model: String,
    pub at: Vec3,
    #[serde(default)]
    pub yaw: f32,
    #[serde(default)]
    pub pitch: f32,
    #[serde(default)]
    pub roll: f32,
    #[serde(default = "one")]
    pub scale: f32,
    #[serde(default)]
    pub id: String,
    /// Width, height, depth of a box collider; absent for none.
    #[serde(default)]
    pub solid: Option<Vec3>,
    /// Parts driven by mechanisms.
    #[serde(default)]
    pub moves: Vec<Move>,
    /// Lamp group whose brightness its lamps follow.
    #[serde(default)]
    pub group: String,
    /// Shown only while this mechanism is above a half.
    #[serde(default)]
    pub when: String,
    /// A part that is gone once a mechanism is above a half, or from the start if none is named.
    #[serde(default)]
    pub gone: Option<(String, String)>,
}

/// `node` follows mechanism `by`: from rest at 0 to `turn` degrees about X, Y, Z and `shift` metres at 1.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Move {
    /// Empty for the whole prop.
    #[serde(default)]
    pub node: String,
    pub by: String,
    #[serde(default)]
    pub turn: Vec3,
    #[serde(default)]
    pub shift: Vec3,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Lamp {
    pub at: Vec3,
    pub color: Vec3,
    /// Candela-like: brightness one metre away.
    pub power: f32,
    pub range: f32,
    #[serde(default = "small")]
    pub radius: f32,
    /// Point the cone is aimed at, with inner and outer angles in degrees from the axis.
    #[serde(default)]
    pub aim: Option<Vec3>,
    #[serde(default)]
    pub cone: [f32; 2],
    #[serde(default)]
    pub shadow: u8,
    #[serde(default)]
    pub fog: f32,
    /// Lamps of a group are dimmed together by mechanism `light:<group>` (1 when absent).
    #[serde(default)]
    pub group: String,
    /// 0 steady, 1 a tired tube.
    #[serde(default)]
    pub flicker: f32,
}
fn small() -> f32 {
    0.08
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum DoorKind {
    Slide,
    Hinge,
    Pressure,
    Shutter,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DoorDef {
    pub id: String,
    pub kind: DoorKind,
    pub model: String,
    /// Middle of the threshold.
    pub at: Vec3,
    #[serde(default)]
    pub yaw: f32,
    pub w: f32,
    pub h: f32,
    #[serde(default)]
    pub locked: bool,
    /// Opens by itself for anyone near.
    #[serde(default)]
    pub auto: bool,
    /// Shown when it is tried while locked: what holds it.
    #[serde(default)]
    pub why: String,
    /// Said when it is tried while locked.
    #[serde(default)]
    pub refuse: String,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum PointKind {
    /// Pressed with the use key.
    Use,
    /// Takes a bolt that then holds mechanism `holds` still.
    Pin,
    /// Severed by the arc cutter.
    Cut,
    /// Bridged by the cutter's bypass module.
    Bridge,
    /// Reacts to any hit.
    Shoot,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Point {
    pub id: String,
    pub kind: PointKind,
    pub at: Vec3,
    #[serde(default = "reach")]
    pub r: f32,
    #[serde(default)]
    pub prompt: String,
    #[serde(default)]
    pub holds: String,
    /// Moves with this prop (its whole-prop movement and `at` relative to nothing: the offset is kept).
    #[serde(default)]
    pub on: String,
    #[serde(default)]
    pub off: bool,
    /// Seconds of cutting, or of holding the key.
    #[serde(default)]
    pub secs: f32,
}
fn reach() -> f32 {
    0.3
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Sign {
    pub at: Vec3,
    pub yaw: f32,
    pub size: f32,
    pub text: String,
    #[serde(default = "cream")]
    pub color: [f32; 3],
    #[serde(default)]
    pub glow: f32,
    #[serde(default)]
    pub bold: bool,
}
fn cream() -> [f32; 3] {
    [0.82, 0.76, 0.62]
}

/// A split-flap board. Its text is set by the game's logic under its id.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BoardDef {
    pub id: String,
    pub at: Vec3,
    pub yaw: f32,
    pub columns: u32,
    pub rows: u32,
    pub tile: [f32; 2],
    /// portrait shows the Host; otherwise letters.
    #[serde(default)]
    pub portrait: bool,
    #[serde(default)]
    pub text: String,
    #[serde(default)]
    pub glow: f32,
    #[serde(default = "cream")]
    pub color: [f32; 3],
    /// The prop the board is fixed to: it goes wherever that prop is moved from where the level put it.
    #[serde(default)]
    pub on: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Emitter {
    /// steam, dust, drip, sparks, fog
    pub kind: String,
    pub at: Vec3,
    #[serde(default)]
    pub dir: Vec3,
    #[serde(default = "one")]
    pub rate: f32,
    #[serde(default = "one")]
    pub size: f32,
    #[serde(default)]
    pub when: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SoundDef {
    pub sound: String,
    pub at: Vec3,
    #[serde(default = "one")]
    pub gain: f32,
    #[serde(default)]
    pub when: String,
    /// Loops when 0; otherwise a one-shot about every this many seconds.
    #[serde(default)]
    pub every: f32,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PickupDef {
    /// Stable id: once taken it never comes back.
    pub id: String,
    /// An item kind (`bolt`, `flare`, `medkit`, ...) or `recording:<id>` / `note:<id>`.
    pub item: String,
    #[serde(default = "one_u")]
    pub count: u32,
    pub at: Vec3,
    #[serde(default)]
    pub yaw: f32,
    #[serde(default)]
    pub when: String,
}
fn one_u() -> u32 {
    1
}

impl Level {
    pub fn mark(&self, name: &str) -> (Vec3, f32) {
        match self.marks.get(name) {
            Some(m) => (Vec3::new(m[0], m[1], m[2]), m[3]),
            None => panic!("level '{}' has no mark '{name}'", self.id),
        }
    }
    pub fn room_at(&self, p: Vec3) -> Option<&Room> {
        let inside = |r: &&Room| p.cmpge(r.min - Vec3::splat(0.2)).all() && p.cmple(r.max + Vec3::splat(0.2)).all();
        self.rooms.iter().filter(inside).min_by(|a, b| {
            let v = |r: &Room| (r.max - r.min).element_product();
            v(a).total_cmp(&v(b))
        })
    }
    pub fn in_zone(&self, zone: &str, p: Vec3) -> bool {
        self.zones.get(zone).is_some_and(|z| p.cmpge(z[0].min(z[1])).all() && p.cmple(z[0].max(z[1])).all())
    }
    pub fn point(&self, id: &str) -> Option<&Point> {
        self.points.iter().find(|p| p.id == id)
    }
    pub fn prop(&self, id: &str) -> Option<&Prop> {
        self.props.iter().find(|p| p.id == id)
    }

    /// Every fault that would only show while playing: doubled ids, points on missing props, marks inside walls.
    pub fn faults(&self) -> Vec<String> {
        let mut out = Vec::new();
        let mut seen = std::collections::BTreeSet::new();
        let ids = self.points.iter().map(|p| ("point", &p.id));
        let ids =
            ids.chain(self.doors.iter().map(|d| ("door", &d.id))).chain(self.pickups.iter().map(|p| ("pickup", &p.id)));
        for (k, id) in ids.chain(self.rooms.iter().map(|r| ("room", &r.id))) {
            if !seen.insert((k, id.clone())) {
                out.push(format!("{k} id '{id}' is used twice"));
            }
        }
        for p in self.points.iter().filter(|p| !p.on.is_empty() && self.prop(&p.on).is_none()) {
            out.push(format!("point '{}' rides on '{}', which is not a prop", p.id, p.on));
        }
        for (n, m) in &self.marks {
            if self.room_at(Vec3::new(m[0], m[1] + 0.1, m[2])).is_none() {
                out.push(format!("mark '{n}' is in no room"));
            }
        }
        for r in &self.rooms {
            for o in &r.openings {
                let (lo, hi) = match o.wall {
                    Wall::N | Wall::S | Wall::Floor | Wall::Ceiling => (r.min.x, r.max.x),
                    _ => (r.min.z, r.max.z),
                };
                if o.at - o.w * 0.5 < lo - 0.01 || o.at + o.w * 0.5 > hi + 0.01 {
                    out.push(format!("room '{}': an opening at {} reaches past its wall", r.id, o.at));
                }
            }
        }
        out
    }
}

pub fn yaw_quat(deg: f32) -> Quat {
    Quat::from_rotation_y(deg.to_radians())
}
