const PI: f32 = 3.14159265;

struct Frame {
    view_proj: mat4x4f,        // jittered, reversed depth, world part of the depth range is 0..0.5
    fp_view_proj: mat4x4f,     // first-person objects: own field of view, depth 0.5..1
    prev_view_proj: mat4x4f,   // unjittered
    prev_fp_view_proj: mat4x4f,
    clean_view_proj: mat4x4f,
    clean_fp_view_proj: mat4x4f,
    inv_view_proj: mat4x4f,    // of the jittered matrix, from the full 0..1 depth before halving
    view: mat4x4f,
    eye: vec4f,                // w: seconds
    size: vec4f,               // render width, height, 1/w, 1/h
    jitter: vec4f,             // xy: this frame in uv, zw: last frame
    params: vec4f,             // near, exposure, wetness, frame index
    fog: vec4f,                // rgb in-scatter colour of the ambient, density
    fog2: vec4f,               // height falloff, base height, far, anisotropy
    planet: vec4f,             // direction to the centre, angular radius
    planet2: vec4f,            // sun direction, brightness
    ring: vec4f,               // ring plane normal, opacity
    ambient: vec4f,            // fallback ambient where no probe volume covers, w: indirect scale
    counts: vec4u,             // lights, volumes, env probes, quality flags (1 ssr, 2 ao, 4 fog, 8 contact shadows)
    flash: vec4f,              // spare
};

struct Material {
    tint: vec3f, emit: f32,
    rough: vec2f, metal: f32, uv: f32,
    under: vec3f, under_rough: f32,
    under_metal: f32, has_under: f32, nrm: f32, opacity: f32,
    cls: u32, layer: u32, wet: f32, pad: f32,
};
const STANDARD = 0u; const CLOTH = 1u; const SKIN = 2u; const HAIR = 3u; const EYE = 4u;
const FOLIAGE = 5u; const EMISSIVE = 6u; const GLASS = 7u; const SCREEN = 8u;

struct Light {
    pos: vec3f, range: f32,
    color: vec3f, radius: f32,
    dir: vec3f, cos_outer: f32,
    cos_inner: f32, shadow: i32, kind: u32, fog: f32, // kind 0 point, 1 spot
};
struct ShadowView { m: mat4x4f, rect: vec4f, info: vec4f }; // rect: offset and scale in the atlas; info: texel world size at 1 m, near
struct Volume { min: vec4f, max: vec4f, dims: vec4f, offset: vec4f }; // dims.w scale, offset in atlas texels
struct EnvProbe { pos: vec4f, min: vec4f, max: vec4f };               // pos.w intensity

@group(0) @binding(0) var<uniform> F: Frame;
@group(0) @binding(1) var<storage, read> materials: array<Material>;
@group(0) @binding(2) var<storage, read> lights: array<Light>;
@group(0) @binding(3) var<storage, read> clusters: array<u32>;
@group(0) @binding(4) var<storage, read> shadow_views: array<ShadowView>;
@group(0) @binding(5) var<storage, read> joints: array<mat4x4f>;
@group(0) @binding(6) var smp: sampler;           // trilinear, repeat, anisotropic
@group(0) @binding(7) var smp_clamp: sampler;
@group(0) @binding(8) var smp_shadow: sampler_comparison;
@group(0) @binding(9) var tex_color: texture_2d_array<f32>;
@group(0) @binding(10) var tex_normal: texture_2d_array<f32>;    // normals of every set, then their occlusion, roughness and metal
@group(0) @binding(11) var shadow_atlas: texture_depth_2d;
@group(0) @binding(12) var probes_r: texture_3d<f32>;
@group(0) @binding(13) var probes_g: texture_3d<f32>;
@group(0) @binding(14) var probes_b: texture_3d<f32>;
@group(0) @binding(15) var<storage, read> volumes: array<Volume>;
@group(0) @binding(16) var env_maps: texture_cube_array<f32>;
@group(0) @binding(17) var<uniform> env_probes: array<EnvProbe, 32>;
@group(0) @binding(18) var planet_tex: texture_2d<f32>;
@group(0) @binding(19) var stars_tex: texture_2d<f32>;

const CX = 16u; const CY = 9u; const CZ = 24u; const PER_CLUSTER = 24u;

fn hash21(p: vec2f) -> f32 { var q = fract(vec3f(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
fn ign(p: vec2f) -> f32 { return fract(52.9829189 * fract(dot(p + 5.588238 * f32(u32(F.params.w) % 64u), vec2f(0.06711056, 0.00583715)))); }
fn vnoise(p: vec3f) -> f32 {
    let i = floor(p); let f = fract(p); let u = f * f * (3.0 - 2.0 * f);
    let n = i.x + i.y * 57.0 + i.z * 113.0;
    let h = fract(sin(vec4f(n, n + 1.0, n + 57.0, n + 58.0)) * 43758.5453);
    let g = fract(sin(vec4f(n + 113.0, n + 114.0, n + 170.0, n + 171.0)) * 43758.5453);
    let a = mix(mix(h.x, h.y, u.x), mix(h.z, h.w, u.x), u.y);
    let b = mix(mix(g.x, g.y, u.x), mix(g.z, g.w, u.x), u.y);
    return mix(a, b, u.z);
}
fn fbm(p: vec3f) -> f32 { return vnoise(p) * 0.5 + vnoise(p * 2.03 + 7.1) * 0.25 + vnoise(p * 4.01 + 3.7) * 0.125 + vnoise(p * 8.05) * 0.0625 + 0.03; }

// Depth buffer value of a world pixel to a world position.
fn world_at(uv: vec2f, depth: f32) -> vec3f {
    let p = F.inv_view_proj * vec4f(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, depth * 2.0, 1.0);
    return p.xyz / p.w;
}
fn linear_depth(depth: f32) -> f32 { return F.params.x / max(depth * 2.0, 1e-6); }

fn cluster_of(uv: vec2f, z: f32) -> u32 {
    let s = u32(clamp(log2(max(z, 0.1) / 0.1) / log2(1200.0) * f32(CZ), 0.0, f32(CZ) - 1.0));
    let c = min(vec2u(uv * vec2f(f32(CX), f32(CY))), vec2u(CX - 1u, CY - 1u));
    return (s * CX * CY + c.y * CX + c.x) * (PER_CLUSTER + 1u);
}

// Shadow test of light `l` at world point p.
fn shadow_view_of(l: Light, p: vec3f) -> u32 {
    if (l.kind == 1u) { return u32(l.shadow); }
    let d = p - l.pos; let a = abs(d);
    var f = 0u;
    if (a.x >= a.y && a.x >= a.z) { f = select(1u, 0u, d.x > 0.0); }
    else if (a.y >= a.z) { f = select(3u, 2u, d.y > 0.0); }
    else { f = select(5u, 4u, d.z > 0.0); }
    return u32(l.shadow) + f;
}
fn shadow_coord(v: ShadowView, p: vec3f) -> vec3f {
    let c = v.m * vec4f(p, 1.0); let n = c.xyz / c.w;
    return vec3f(clamp(vec2f(n.x * 0.5 + 0.5, 0.5 - n.y * 0.5), vec2f(0.003), vec2f(0.997)) * v.rect.zw + v.rect.xy, n.z);
}
fn shadow_one(l: Light, p: vec3f) -> f32 {
    if (l.shadow < 0) { return 1.0; }
    let c = shadow_coord(shadow_views[shadow_view_of(l, p)], p);
    return textureSampleCompareLevel(shadow_atlas, smp_shadow, c.xy, c.z);
}
fn shadow_soft(l: Light, p: vec3f, n: vec3f, noise: f32) -> f32 {
    if (l.shadow < 0) { return 1.0; }
    let v = shadow_views[shadow_view_of(l, p)];
    let dist = length(l.pos - p); let texel = v.info.x * dist;
    let nl = saturate(dot(n, normalize(l.pos - p)));
    let q = p + n * texel * (1.0 + 2.5 * (1.0 - nl));
    let c = shadow_coord(v, q);
    let spread = clamp(l.radius * 6.0, 1.2, 4.5) / 4096.0;
    let lo = v.rect.xy + vec2f(0.0006); let hi = v.rect.xy + v.rect.zw - vec2f(0.0006);
    var s = 0.0; let a = noise * 2.0 * PI;
    for (var i = 0; i < 8; i++) {
        let r = sqrt((f32(i) + 0.5) / 8.0); let t = a + f32(i) * 2.399963;
        s += textureSampleCompareLevel(shadow_atlas, smp_shadow, clamp(c.xy + vec2f(cos(t), sin(t)) * r * spread, lo, hi), c.z);
    }
    return s / 8.0;
}
fn attenuation(l: Light, p: vec3f) -> f32 {
    let d = l.pos - p; let d2 = dot(d, d);
    let w = saturate(1.0 - pow(d2 / (l.range * l.range), 2.0));
    var a = w * w / max(d2, max(0.01, l.radius * l.radius));
    if (l.kind == 1u) { a *= smoothstep(l.cos_outer, l.cos_inner, dot(l.dir, -normalize(d))); }
    return a;
}

// Baked bounce light arriving at p on a surface facing n.
fn volume_of(p: vec3f) -> i32 {
    for (var i = 0u; i < F.counts.y; i++) { let v = volumes[i]; if (all(p >= v.min.xyz) && all(p <= v.max.xyz)) { return i32(i); } }
    return -1;
}
fn irradiance(p: vec3f, n: vec3f) -> vec3f {
    let i = volume_of(p + n * 0.05);
    if (i < 0) { return F.ambient.rgb; }
    let v = volumes[i];
    let g = clamp((p + n * 0.25 - v.min.xyz) / (v.max.xyz - v.min.xyz), vec3f(0.0), vec3f(1.0)) * (v.dims.xyz - 1.0) + 0.5;
    let uvw = (v.offset.xyz + g) / vec3f(textureDimensions(probes_r));
    let r = textureSampleLevel(probes_r, smp_clamp, uvw, 0.0); let gg = textureSampleLevel(probes_g, smp_clamp, uvw, 0.0); let b = textureSampleLevel(probes_b, smp_clamp, uvw, 0.0);
    // L1 band against a cosine lobe, in Geomerics' non-linear form so that it never goes negative.
    return vec3f(sh_eval(r, n), sh_eval(gg, n), sh_eval(b, n)) * v.dims.w * F.ambient.w;
}
fn sh_eval(s: vec4f, n: vec3f) -> f32 {
    let r0 = max(s.x, 1e-5); let r1 = 0.5 * s.yzw; let len = max(length(r1), 1e-6);
    // Rounding can take this just below zero, and a power of that is no number.
    let q = saturate(0.5 * (1.0 + dot(r1 / len, n))); let k = min(len / r0, 0.98); let pw = 1.0 + 2.0 * k; let a = (1.0 - k) / (1.0 + k);
    return r0 * (a + (1.0 - a) * (pw + 1.0) * pow(q, pw));
}

fn grain(x: f32) -> f32 {
    let i = floor(x); let f = x - i; let a = fract(sin(i * 12.9898) * 43758.547); let b = fract(sin((i + 1.0) * 12.9898) * 43758.547);
    return mix(a, b, f * f * (3.0 - 2.0 * f));
}

// Sky: stars, the planet with its lit rim, its ring. `d` is a unit direction.
fn sky(d: vec3f) -> vec3f {
    let st = vec2f(atan2(d.x, d.z) / (2.0 * PI) + 0.5, acos(clamp(d.y, -1.0, 1.0)) / PI);
    var c = pow(textureSampleLevel(stars_tex, smp, st, 0.0).rgb, vec3f(3.0)) * 0.6;
    let axis = normalize(F.planet.xyz); let ang = acos(clamp(dot(d, axis), -1.0, 1.0)); let r = F.planet.w;
    // A sphere of angular radius r: solve in the plane of the ray.
    let sr = sin(r); let s = sin(ang) / sr; let sun = normalize(F.planet2.xyz);
    if (s < 1.0 && dot(d, axis) > 0.0) {
        let b = dot(d, axis); let t = b - sqrt(max(sr * sr - (1.0 - b * b), 0.0)); let n = normalize(d * t - axis);
        let spin = F.eye.w * 0.0006;
        let uv = vec2f(atan2(n.x, n.z) / (2.0 * PI) + spin, acos(clamp(n.y, -1.0, 1.0)) / PI);
        let nl = saturate(dot(n, sun) * 1.1 + 0.04); let rim = pow(1.0 - saturate(dot(n, -d)), 3.2);
        let ground = mix(textureSampleLevel(planet_tex, smp, uv, 1.0).rgb, textureSampleLevel(planet_tex, smp, uv, 5.0).rgb, 0.45);
        let cool = mix(ground, vec3f(0.55, 0.80, 1.15) * dot(ground, vec3f(0.2126, 0.7152, 0.0722)), 0.6);
        c = cool * nl * F.planet2.w * 0.55 + vec3f(0.24, 0.50, 1.0) * rim * (nl + 0.03) * F.planet2.w * 1.3;
    } else if (dot(d, axis) > 0.0) {
        let edge = normalize(normalize(d - axis * dot(d, axis))); let lit = saturate(dot(edge, sun) + 0.25);
        c += vec3f(0.22, 0.5, 1.0) * exp(-(s - 1.0) * 26.0) * lit * F.planet2.w * 0.9;
    }
    if (F.ring.w > 0.0) {
        let n = normalize(F.ring.xyz); let den = dot(d, n); let t = dot(axis, n) / select(den, 1e-5, abs(den) < 1e-5);
        if (t > 0.0) {
            let q = length(d * t - axis) / sr;
            let behind = s < 1.0 && dot(d, axis) > 0.0 && t > dot(d, axis);
            if (q > 1.35 && q < 2.35 && !behind) {
                let k = (q - 1.35); // Fine grooves in a few broad bands with one dark gap; no groove is ever quite black or quite white.
                let wide = grain(q * 9.0); let fine = grain(q * 47.0) * 0.6 + grain(q * 131.0) * 0.4;
                let gap = 1.0 - 0.85 * smoothstep(0.035, 0.015, abs(k - 0.62));
                // The planet's own shadow lies across it.
                let at = d * t - axis; let along = dot(at, sun); let dark = smoothstep(0.72, 1.35, length(at - sun * along) / sr + step(0.0, along) * 9.0);
                let broad = grain(q * 23.0 + 5.0); let foot = 0.0009 * t / max(abs(den), 0.02) / sr; // how much ring one pixel covers: a groove finer than that is left out
                var ringlets = 0.0; var weight = 0.0; var f = 90.0; var a = 1.0;
                for (var o = 0; o < 6; o++) { let w = a * saturate(1.5 - f * foot * 2.0); ringlets += (grain(q * f + f32(o) * 7.3) - 0.5) * w; weight += a; f *= 2.3; a *= 0.85; }
                let cut = 1.0 + 2.6 * ringlets / weight; let bands = saturate(cut) * (0.05 + 0.62 * wide * wide * (0.35 + 0.65 * broad) + 0.34 * broad * broad + 0.16 * fine) * gap * (0.14 + 0.86 * dark);
                c += vec3f(0.62, 0.70, 0.80) * saturate(bands) * smoothstep(0.0, 0.06, k) * smoothstep(1.0, 0.8, k) * F.ring.w * F.planet2.w * 0.35;
            }
        }
    }
    return c;
}

fn cotangent(n: vec3f, p: vec3f, uv: vec2f) -> mat3x3f {
    let dp1 = dpdx(p); let dp2 = dpdy(p); let du1 = dpdx(uv); let du2 = dpdy(uv);
    let a = cross(dp2, n); let b = cross(n, dp1);
    let t = a * du1.x + b * du2.x; let s = a * du1.y + b * du2.y;
    let k = inverseSqrt(max(max(dot(t, t), dot(s, s)), 1e-20));
    return mat3x3f(t * k, -s * k, n);
}
fn env_brdf(f0: vec3f, rough: f32, nv: f32) -> vec3f {
    let c0 = vec4f(-1.0, -0.0275, -0.572, 0.022); let c1 = vec4f(1.0, 0.0425, 1.04, -0.04);
    let r = rough * c0 + c1; let a = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y; let ab = vec2f(-1.04, 1.04) * a + r.zw;
    return f0 * ab.x + ab.y;
}
// Room reflection in direction r, corrected for the room's walls.
fn env_reflect(p: vec3f, r: vec3f, rough: f32) -> vec3f {
    var best = -1; var bd = 1e9;
    for (var i = 0u; i < F.counts.z; i++) {
        let e = env_probes[i]; let q = max(max(e.min.xyz - p, p - e.max.xyz), vec3f(0.0)); let d = dot(q, q) * 100.0 + distance(p, e.pos.xyz) * 0.01;
        if (d < bd) { bd = d; best = i32(i); }
    }
    if (best < 0) { return F.ambient.rgb; }
    let e = env_probes[best]; let q = clamp(p, e.min.xyz + 0.01, e.max.xyz - 0.01);
    let t1 = (e.max.xyz - q) / r; let t2 = (e.min.xyz - q) / r; let t3 = max(t1, t2); let t = min(min(t3.x, t3.y), t3.z);
    let d = (q + r * t - e.pos.xyz) * vec3f(1.0, 1.0, -1.0); // captures are stored mirrored in z
    return textureSampleLevel(env_maps, smp_clamp, d, best, sqrt(rough) * 6.0).rgb * e.pos.w;
}
