//! Spatial one-shots and held loops over a fixed pool of voices.
//!
//! Every voice slot is its own mixer track with a low-pass and a route to one shared reverb. Buses, muffling, occlusion,
//! distance and panning are worked out here and written to the voice. Without a device everything is a silent no-op.

mod bank;
pub mod rules;

pub use bank::Bus;
use bank::{Bank, Info};
use glam::Vec3;
use kira::effect::compressor::CompressorBuilder;
use kira::effect::filter::{FilterBuilder, FilterHandle};
use kira::effect::reverb::{ReverbBuilder, ReverbHandle};
use kira::sound::PlaybackState;
use kira::sound::static_sound::StaticSoundHandle;
use kira::track::{MainTrackBuilder, SendTrackBuilder, SendTrackHandle, TrackBuilder, TrackHandle};
use kira::{AudioManager, AudioManagerSettings, Decibels, DefaultBackend, Mix, Tween};
use std::collections::HashMap;
use std::path::Path;
use std::time::Duration;

/// The total voice budget.
const VOICES: usize = 40;
/// Open cutoff of the voice filters.
const OPEN: f32 = 18_000.0;

/// What holds a loop: any fixed word and a number.
pub type Key = (&'static str, u32);

#[derive(Clone, Copy, Debug)]
pub struct Volumes {
    pub master: f32,
    pub machines: f32,
    pub voices: f32,
    pub ambience: f32,
    pub interface: f32,
}

impl Default for Volumes {
    fn default() -> Self {
        Volumes { master: 1.0, machines: 1.0, voices: 1.0, ambience: 1.0, interface: 1.0 }
    }
}

#[derive(Clone, Copy)]
struct Env {
    eye: Vec3,
    forward: Vec3,
    volumes: Volumes,
    muffle: f32,
    hush: f32,
    /// Room made for someone speaking.
    duck: f32,
}

/// What a voice should sound like.
#[derive(Clone, Copy)]
struct Source {
    at: Option<Vec3>,
    gain: f32,
    pitch: f32,
    occlusion: f32,
}

#[derive(Clone, Copy, PartialEq)]
struct Params {
    amp: f32,
    pan: f32,
    cutoff: f32,
    rate: f32,
}

impl Env {
    fn params(&self, i: &Info, s: &Source) -> Params {
        let v = &self.volumes;
        let bus = match i.bus {
            Bus::Machines => v.machines,
            Bus::Voices => v.voices,
            Bus::Ambience => v.ambience,
            Bus::Interface => v.interface,
        };
        let mut amp = s.gain * i.gain * bus * v.master;
        let (mut pan, mut cut) = (0.0, OPEN);
        if let (Some(at), Some((min, max))) = (s.at, i.dist) {
            let d = (at - self.eye).length();
            let behind;
            (pan, behind) = rules::bearing(self.eye, self.forward, at);
            amp *= rules::distance_gain(d, min, max);
            // The head shades what is behind it, and air takes the top off what is far.
            cut = rules::cutoff(OPEN, 4_500.0, behind * 0.8).min(rules::cutoff(OPEN, 5_000.0, d / max.max(1.0)));
        }
        // Under a voice the background steps back; a single sound that means something only a little.
        amp *= 1.0
            - self.duck
                * match i.bus {
                    Bus::Ambience => 0.55,
                    Bus::Machines if i.looped => 0.45,
                    Bus::Machines => 0.15,
                    _ => 0.0,
                };
        amp *= 1.0 - 0.7 * s.occlusion;
        cut = cut.min(rules::cutoff(OPEN, 650.0, s.occlusion));
        if !i.dry {
            amp *= 1.0 - 0.55 * self.muffle;
            cut = cut.min(rules::cutoff(OPEN, 320.0, self.muffle));
            if i.bus == Bus::Ambience || i.bus == Bus::Machines && i.looped {
                amp *= 1.0 - 0.985 * self.hush;
            }
        }
        Params { amp, pan, cutoff: cut, rate: s.pitch.clamp(0.1, 4.0) }
    }
}

fn db(amp: f32) -> Decibels {
    Decibels(if amp <= 0.001 { -60.0 } else { 20.0 * amp.log10() })
}

fn tween(secs: f32) -> Tween {
    Tween { duration: Duration::from_secs_f32(secs), ..Default::default() }
}

struct Voice {
    handle: StaticSoundHandle,
    sound: usize,
    source: Source,
    /// Extra pitch variation chosen at the start.
    detune: f32,
    key: Option<Key>,
    born: u64,
    now: Params,
}

impl Voice {
    fn apply(&mut self, p: Params, filter: &mut FilterHandle) {
        let t = tween(0.05);
        if (p.amp - self.now.amp).abs() > self.now.amp * 0.03 + 0.0005 {
            self.handle.set_volume(db(p.amp), t);
            self.now.amp = p.amp;
        }
        if (p.pan - self.now.pan).abs() > 0.02 {
            self.handle.set_panning(p.pan, t);
            self.now.pan = p.pan;
        }
        if (p.cutoff - self.now.cutoff).abs() > self.now.cutoff * 0.03 {
            filter.set_cutoff(p.cutoff as f64, t);
            self.now.cutoff = p.cutoff;
        }
        if (p.rate - self.now.rate).abs() > 0.005 {
            self.handle.set_playback_rate(p.rate as f64, t);
            self.now.rate = p.rate;
        }
    }
}

struct Slot {
    track: TrackHandle,
    filter: FilterHandle,
    voice: Option<Voice>,
}

struct Device {
    // Dropped after the tracks that belong to it.
    slots: Vec<Slot>,
    send: SendTrackHandle,
    reverb: ReverbHandle,
    _manager: AudioManager<DefaultBackend>,
}

impl Device {
    fn open() -> anyhow::Result<Device> {
        // Many things at once are held under full scale rather than cut off by the sound card.
        let limit = CompressorBuilder::new()
            .threshold(-7.0)
            .ratio(8.0)
            .attack_duration(Duration::from_millis(2))
            .release_duration(Duration::from_millis(140));
        let settings = AudioManagerSettings {
            main_track_builder: MainTrackBuilder::new().with_effect(limit),
            ..Default::default()
        };
        let mut manager = AudioManager::<DefaultBackend>::new(settings).map_err(|e| anyhow::anyhow!("{e}"))?;
        let mut builder = SendTrackBuilder::new().volume(Decibels::SILENCE);
        let reverb = builder.add_effect(ReverbBuilder::new().feedback(0.6).damping(0.4).mix(Mix::WET));
        let send = manager.add_send_track(builder)?;
        let mut slots = Vec::with_capacity(VOICES);
        for _ in 0..VOICES {
            let mut builder = TrackBuilder::new().sound_capacity(8).with_send(&send, Decibels::IDENTITY);
            let filter = builder.add_effect(FilterBuilder::new().cutoff(OPEN as f64));
            slots.push(Slot { track: manager.add_sub_track(builder)?, filter, voice: None });
        }
        Ok(Device { slots, send, reverb, _manager: manager })
    }
}

struct Loop {
    sound: usize,
    source: Source,
    /// Fade, 0..1.
    level: f32,
    renewed: bool,
    slot: Option<usize>,
}

pub struct Audio {
    bank: Bank,
    device: Option<Device>,
    loops: HashMap<Key, Loop>,
    env: Env,
    muffle_to: f32,
    hush_to: f32,
    duck_to: f32,
    room: (f32, f32),
    born: u64,
    seed: u32,
    clock: f32,
    /// What would have been heard, written down instead of played.
    score: Option<Vec<String>>,
}

/// Give the sound a voice slot, stopping what was there.
#[allow(clippy::too_many_arguments)]
fn start(
    device: &mut Device,
    loops: &mut HashMap<Key, Loop>,
    bank: &mut Bank,
    env: &Env,
    sound: usize,
    source: Source,
    level: f32,
    key: Option<Key>,
    born: u64,
    r: u32,
) -> Option<usize> {
    let info = bank.sounds[sound].info;
    let mut p = env.params(&info, &source);
    let loud = p.amp;
    if loud <= 0.001 {
        return None;
    }
    // A name at its own limit gives up its oldest voice; otherwise the budget decides.
    let same = device
        .slots
        .iter()
        .enumerate()
        .filter_map(|(i, s)| s.voice.as_ref().filter(|v| v.sound == sound && v.key.is_none()).map(|v| (v.born, i)));
    let (count, oldest) =
        same.fold((0, None), |(n, o): (usize, Option<(u64, usize)>), x| (n + 1, Some(o.map_or(x, |o| o.min(x)))));
    let slot = match oldest {
        Some((_, i)) if key.is_none() && count >= info.limit => i,
        _ => {
            let held =
                device.slots.iter().map(|s| s.voice.as_ref().map(|v| (bank.sounds[v.sound].info.priority, v.now.amp)));
            rules::steal(held, info.priority, loud)?
        }
    };
    let s = &mut bank.sounds[sound];
    let k = rules::variant(s.data.len(), s.last, r);
    let data = s.data[k].as_ref()?;
    s.last = Some(k);
    p.amp *= s.levels.get(k).copied().unwrap_or(1.0);
    let detune = 1.0 + info.pitch_var * ((r >> 8) as f32 / (1u32 << 23) as f32 - 1.0);
    p.amp *= level;
    p.rate *= detune;
    let mut data = data.volume(db(p.amp)).panning(p.pan).playback_rate(p.rate as f64);
    if key.is_some() {
        data = data.loop_region(..);
    }
    let target = &mut device.slots[slot];
    if let Some(mut old) = target.voice.take() {
        old.handle.stop(tween(0.015));
        if let Some(l) = old.key.and_then(|k| loops.get_mut(&k)) {
            l.slot = None;
        }
    }
    target.filter.set_cutoff(p.cutoff as f64, tween(0.0));
    let wet = if info.dry { Decibels::SILENCE } else { Decibels::IDENTITY };
    let _ = target.track.set_send(&device.send, wet, tween(0.0));
    let handle = target.track.play(data).ok()?;
    target.voice = Some(Voice { handle, sound, source, detune, key, born, now: p });
    Some(slot)
}

impl Audio {
    /// Never fails: with no device or missing files it says so once and is silent.
    pub fn new(assets: &Path) -> Audio {
        let device = Device::open().map_err(|e| log::warn!("audio: no output ({e}); the game will be silent")).ok();
        let bank = Bank::new(assets, device.is_some());
        let env = Env {
            eye: Vec3::ZERO,
            forward: Vec3::NEG_Z,
            volumes: Volumes::default(),
            muffle: 0.0,
            hush: 0.0,
            duck: 0.0,
        };
        Audio {
            bank,
            device,
            loops: HashMap::new(),
            env,
            muffle_to: 0.0,
            hush_to: 0.0,
            duck_to: 0.0,
            room: (-1.0, -1.0),
            born: 0,
            seed: 0x02F6_E2B1,
            clock: 0.0,
            score: None,
        }
    }

    /// Plays nothing and keeps a score: `p` lines for single sounds, `h` lines for every update of a loop.
    pub fn paper(assets: &Path) -> Audio {
        let bank = Bank::new(assets, false);
        let env = Env {
            eye: Vec3::ZERO,
            forward: Vec3::NEG_Z,
            volumes: Volumes::default(),
            muffle: 0.0,
            hush: 0.0,
            duck: 0.0,
        };
        Audio {
            bank,
            device: None,
            loops: HashMap::new(),
            env,
            muffle_to: 0.0,
            hush_to: 0.0,
            duck_to: 0.0,
            room: (-1.0, -1.0),
            born: 0,
            seed: 0x02F6_E2B1,
            clock: 0.0,
            score: Some(vec![]),
        }
    }

    pub fn take_score(&mut self) -> Vec<String> {
        self.score.as_mut().map(std::mem::take).unwrap_or_default()
    }

    fn random(&mut self) -> u32 {
        self.seed ^= self.seed << 13;
        self.seed ^= self.seed >> 17;
        self.seed ^= self.seed << 5;
        self.seed
    }

    pub fn set_volumes(&mut self, volumes: Volumes) {
        self.env.volumes = volumes;
    }

    pub fn set_listener(&mut self, eye: Vec3, forward: Vec3) {
        (self.env.eye, self.env.forward) = (eye, forward);
    }

    /// 1 is near-vacuum: all but breath, suit and interface is low-passed.
    pub fn set_muffle(&mut self, muffle: f32) {
        self.muffle_to = muffle.clamp(0.0, 1.0);
    }

    /// While set, ambience and machine loops sink to near nothing.
    pub fn set_hush(&mut self, on: bool) {
        self.hush_to = on as u8 as f32;
    }

    /// While set, someone is speaking, and the background makes room.
    pub fn set_duck(&mut self, on: bool) {
        self.duck_to = on as u8 as f32;
    }

    /// The reverb of the present room: size and amount, 0..1, crossfaded.
    pub fn set_room(&mut self, size: f32, mix: f32) {
        if (size - self.room.0).abs() < 0.01 && (mix - self.room.1).abs() < 0.01 {
            return;
        }
        self.room = (size, mix);
        if let Some(d) = &mut self.device {
            let t = tween(1.2);
            d.reverb.set_feedback(0.3 + 0.62 * size.clamp(0.0, 1.0) as f64, t);
            d.reverb.set_damping(0.65 - 0.4 * size.clamp(0.0, 1.0) as f64, t);
            d.send.set_volume(db(mix), t);
        }
    }

    /// Start decoding a long loop before it is needed.
    pub fn preload(&mut self, name: &str) {
        if let Some(i) = self.device.as_ref().and_then(|_| self.bank.find(name)) {
            self.bank.soon(i);
        }
    }

    /// One play of a random variant. `at` is ignored by sounds without a distance range.
    pub fn play(&mut self, name: &str, at: Option<Vec3>, gain: f32, occlusion: f32) {
        let r = self.random();
        let Some(sound) = self.bank.find(name) else { return };
        if let Some(score) = &mut self.score {
            let row = &mut self.bank.sounds[sound];
            let k = rules::variant(row.files.len(), row.last, r);
            row.last = Some(k);
            let info = &row.info;
            let mut p = self.env.params(info, &Source { at, gain, pitch: 1.0, occlusion });
            p.amp *= row.levels.get(k).copied().unwrap_or(1.0);
            let rate = p.rate * (1.0 + info.pitch_var * ((r >> 8) as f32 / (1u32 << 23) as f32 - 1.0));
            if p.amp > 0.001 {
                score.push(format!(
                    "p {:.3} {name} {:.4} {:.3} {rate:.4} {:.0} {}",
                    self.clock, p.amp, p.pan, p.cutoff, k
                ));
            }
            return;
        }
        self.bank.want(sound);
        let Some(device) = &mut self.device else { return };
        self.born += 1;
        let source = Source { at, gain, pitch: 1.0, occlusion };
        start(device, &mut self.loops, &mut self.bank, &self.env, sound, source, 1.0, None, self.born, r);
    }

    /// Keep a loop going; call every frame. One not renewed before [`Audio::update`] fades away.
    pub fn hold(&mut self, key: Key, name: &str, at: Option<Vec3>, gain: f32, pitch: f32) {
        let Some(sound) = self.bank.find(name) else { return };
        let source = Source { at, gain, pitch, occlusion: 0.0 };
        match self.loops.get_mut(&key) {
            Some(l) if l.sound == sound => {
                l.source = Source { occlusion: l.source.occlusion, ..source };
                l.renewed = true;
            }
            _ => {
                self.stop(key);
                self.bank.want(sound);
                self.loops.insert(key, Loop { sound, source, level: 0.0, renewed: true, slot: None });
            }
        }
    }

    /// How hidden a held loop is, 0..1; smoothed.
    pub fn occlude(&mut self, key: Key, amount: f32) {
        if let Some(l) = self.loops.get_mut(&key) {
            // A new loop starts where it is rather than sweeping there.
            let step = if l.level == 0.0 { 1.0 } else { 0.08 };
            l.source.occlusion = rules::approach(l.source.occlusion, amount, step);
        }
    }

    fn stop(&mut self, key: Key) {
        let Some(l) = self.loops.remove(&key) else { return };
        if let (Some(slot), Some(d)) = (l.slot, &mut self.device)
            && let Some(mut v) = d.slots[slot].voice.take()
        {
            v.handle.stop(tween(0.1));
        }
    }

    /// Cut every sound, for loading and returning to the menu.
    pub fn stop_all(&mut self) {
        self.loops.clear();
        for s in self.device.iter_mut().flat_map(|d| &mut d.slots) {
            if let Some(mut v) = s.voice.take() {
                v.handle.stop(tween(0.1));
            }
        }
    }

    /// Once a frame, after the holds.
    pub fn update(&mut self, dt: f32) {
        self.bank.poll();
        // The hush settles over seconds; the world comes back a little quicker.
        let rate = if self.hush_to > self.env.hush { 1.0 / 3.5 } else { 1.0 / 2.0 };
        self.env.hush = rules::approach(self.env.hush, self.hush_to, dt * rate);
        let rate = if self.duck_to > self.env.duck { 1.0 / 0.25 } else { 1.0 / 0.9 };
        self.env.duck = rules::approach(self.env.duck, self.duck_to, dt * rate);
        self.env.muffle = rules::approach(self.env.muffle, self.muffle_to, dt / 0.6);
        self.clock += dt;
        if let Some(score) = &mut self.score {
            self.loops.retain(|key, l| {
                let info = self.bank.sounds[l.sound].info;
                let fade = if info.bus == Bus::Ambience { 1.8 } else { 0.25 };
                l.level = rules::approach(l.level, l.renewed as u8 as f32, dt / fade);
                let gone = !l.renewed && l.level <= 0.0;
                l.renewed = false;
                let p = self.env.params(&info, &l.source);
                score.push(format!(
                    "h {:.3} {}/{}/{} {:.4} {:.3} {:.4} {:.0}",
                    self.clock,
                    key.0,
                    key.1,
                    self.bank.name(l.sound),
                    p.amp * l.level,
                    p.pan,
                    p.rate,
                    p.cutoff
                ));
                !gone
            });
            return;
        }
        let r = self.random();
        let Some(device) = &mut self.device else { return };
        for s in &mut device.slots {
            let Some(v) = &mut s.voice else { continue };
            if v.handle.state() == PlaybackState::Stopped {
                s.voice = None;
            } else if v.key.is_none() {
                let mut p = self.env.params(&self.bank.sounds[v.sound].info, &v.source);
                p.rate *= v.detune;
                v.apply(p, &mut s.filter);
            }
        }
        let mut waiting = [None; 8];
        let mut n = 0;
        self.loops.retain(|key, l| {
            let info = self.bank.sounds[l.sound].info;
            let fade = if info.bus == Bus::Ambience { 1.8 } else { 0.25 };
            l.level = rules::approach(l.level, l.renewed as u8 as f32, dt / fade);
            let gone = !l.renewed && l.level <= 0.0;
            l.renewed = false;
            let mut p = self.env.params(&info, &l.source);
            // Out of earshot a loop gives its voice back but is remembered.
            let silent = p.amp <= 0.001;
            p.amp *= l.level;
            if let Some(i) = l.slot {
                let s = &mut device.slots[i];
                match &mut s.voice {
                    Some(v) if v.key == Some(*key) && !gone && !silent => {
                        p.rate *= v.detune;
                        v.apply(p, &mut s.filter);
                    }
                    Some(v) if v.key == Some(*key) => {
                        v.handle.stop(tween(0.05));
                        s.voice = None;
                        l.slot = None;
                    }
                    _ => l.slot = None,
                }
            } else if !gone && !silent && l.level > 0.0 && n < waiting.len() {
                waiting[n] = Some(*key);
                n += 1;
            }
            !gone
        });
        for (k, key) in waiting.into_iter().flatten().enumerate() {
            let Some(l) = self.loops.get(&key) else { continue };
            let (sound, source, level) = (l.sound, l.source, l.level);
            self.born += 1;
            let slot = start(
                device,
                &mut self.loops,
                &mut self.bank,
                &self.env,
                sound,
                source,
                level,
                Some(key),
                self.born,
                r.rotate_left(k as u32),
            );
            if let Some(l) = self.loops.get_mut(&key) {
                l.slot = slot;
            }
        }
    }
}
