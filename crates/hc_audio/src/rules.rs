//! The arithmetic of the mix, free of any device.

use glam::Vec3;

/// Gain by distance: 1 up to `min`, falling roughly as 1/d, exactly 0 from `max` on.
pub fn distance_gain(d: f32, min: f32, max: f32) -> f32 {
    let (min, max) = (min.max(0.1), max.max(min + 0.1));
    if d <= min {
        return 1.0;
    }
    if d >= max {
        return 0.0;
    }
    let t = (d - min) / (max - min);
    (min / d).powf(0.8) * (1.0 - t * t)
}

/// Which of `n` variants to play, never `last` again when there is a choice. `r` is any random number.
pub fn variant(n: usize, last: Option<usize>, r: u32) -> usize {
    match last {
        Some(last) if n > 1 && last < n => {
            let k = r as usize % (n - 1);
            k + (k >= last) as usize
        }
        _ => r as usize % n.max(1),
    }
}

/// The voice slot a new sound of this priority and loudness may take: a free one, else the least important and quietest
/// voice, if that one matters less than the newcomer.
pub fn steal(slots: impl Iterator<Item = Option<(u8, f32)>>, priority: u8, loud: f32) -> Option<usize> {
    let mut worst: Option<(usize, u8, f32)> = None;
    for (i, s) in slots.enumerate() {
        let Some((p, l)) = s else { return Some(i) };
        if worst.is_none_or(|w| (p, l) < (w.1, w.2)) {
            worst = Some((i, p, l));
        }
    }
    worst.filter(|w| (w.1, w.2) < (priority, loud)).map(|w| w.0)
}

/// Stereo position (-1 left, 1 right) and how far behind (0..1) a place is for a listener.
pub fn bearing(eye: Vec3, forward: Vec3, at: Vec3) -> (f32, f32) {
    let flat = |v: Vec3| Vec3::new(v.x, 0.0, v.z).normalize_or_zero();
    let f = flat(forward);
    let right = f.cross(Vec3::Y);
    let d = at - eye;
    let dir = flat(d);
    // Something underfoot or overhead has no side.
    let spread = (Vec3::new(d.x, 0.0, d.z).length() / 1.2).min(1.0);
    (dir.dot(right) * 0.85 * spread, (-dir.dot(f)).max(0.0) * spread)
}

/// Between two cutoff frequencies, evenly to the ear.
pub fn cutoff(open: f32, shut: f32, k: f32) -> f32 {
    open * (shut / open).powf(k.clamp(0.0, 1.0))
}

pub fn approach(v: f32, to: f32, step: f32) -> f32 {
    v + (to - v).clamp(-step, step)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_full_budget_keeps_the_higher_priority() {
        let full = [Some((90, 0.1)), Some((40, 0.9)), Some((60, 0.5))];
        assert_eq!(steal(full.into_iter(), 50, 1.0), Some(1));
        assert_eq!(steal(full.into_iter(), 30, 1.0), None);
        // Equal priority: only a louder sound displaces, so two loops cannot trade a slot for ever.
        assert_eq!(steal(full.into_iter(), 40, 0.9), None);
        assert_eq!(steal([Some((90, 1.0)), None].into_iter(), 1, 0.0), Some(1));
    }

    #[test]
    fn a_variant_never_follows_itself() {
        for n in 2..7 {
            let mut last = None;
            let mut seen = vec![false; n];
            for r in 0..500u32 {
                let k = variant(n, last, r.wrapping_mul(2_654_435_761) >> 7);
                assert!(k < n && Some(k) != last);
                seen[k] = true;
                last = Some(k);
            }
            assert!(seen.iter().all(|s| *s));
        }
        assert_eq!(variant(1, Some(0), 7), 0);
    }

    #[test]
    fn distance_falls_from_full_to_nothing() {
        assert_eq!(distance_gain(0.0, 2.0, 30.0), 1.0);
        assert_eq!(distance_gain(2.0, 2.0, 30.0), 1.0);
        assert_eq!(distance_gain(30.0, 2.0, 30.0), 0.0);
        assert_eq!(distance_gain(80.0, 2.0, 30.0), 0.0);
        let g: Vec<f32> = (2..=30).map(|d| distance_gain(d as f32, 2.0, 30.0)).collect();
        assert!(g.windows(2).all(|w| w[1] < w[0]), "{g:?}");
        assert!(distance_gain(10.0, 2.0, 30.0) > 0.15);
    }
}
