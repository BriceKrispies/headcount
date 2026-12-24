// Opaque and glass geometry. Concatenated after common.wgsl.
struct Instance {
    @location(5) r0: vec4f, @location(6) r1: vec4f, @location(7) r2: vec4f,
    @location(8) p0: vec4f, @location(9) p1: vec4f, @location(10) p2: vec4f,
    @location(11) data: vec4u, // material, joint base + 1 (0: rigid), previous joint base + 1, flags (1 first person, 2 own textures)
    @location(12) extra: vec4f, // emissive scale, highlight, cut fade, seed
};
struct VIn { @location(0) pos: vec3f, @location(1) normal: vec4f, @location(2) uv: vec2f, @location(3) color: vec4f, @location(4) joints: vec4u, @location(13) weights: vec4f };
struct VOut {
    @builtin(position) clip: vec4f,
    @location(0) world: vec3f, @location(1) normal: vec3f, @location(2) uv: vec2f, @location(3) masks: vec4f,
    @location(4) @interpolate(flat) data: vec4u, @location(5) @interpolate(flat) extra: vec4f,
    @location(6) now: vec4f, @location(7) before: vec4f, @location(8) local: vec3f,
};
@group(1) @binding(0) var own_color: texture_2d<f32>;
@group(1) @binding(1) var own_normal: texture_2d<f32>;
@group(1) @binding(2) var own_orm: texture_2d<f32>;
@group(2) @binding(0) var scene_depth: texture_depth_2d;
@group(2) @binding(1) var ao_tex: texture_2d<f32>;
@group(2) @binding(2) var ssr_tex: texture_2d<f32>;
@group(2) @binding(3) var fog_tex: texture_3d<f32>;

fn skin_of(base: u32, v: VIn) -> mat4x4f {
    let j = v.joints + vec4u(base); return joints[j.x] * v.weights.x + joints[j.y] * v.weights.y + joints[j.z] * v.weights.z + joints[j.w] * v.weights.w;
}
fn place(r0: vec4f, r1: vec4f, r2: vec4f, p: vec4f) -> vec3f { return vec3f(dot(r0, p), dot(r1, p), dot(r2, p)); }
fn first_person_clip(c: vec4f) -> vec4f { return vec4f(c.xy, c.z * 0.5 + c.w * 0.5, c.w); }
fn world_clip(c: vec4f) -> vec4f { return vec4f(c.xy, c.z * 0.5, c.w); }

@vertex fn vs(v: VIn, i: Instance) -> VOut {
    var o: VOut; var p = vec4f(v.pos, 1.0); var n = vec4f(v.normal.xyz, 0.0); var q = p;
    if (i.data.y > 0u) { let m = skin_of(i.data.y - 1u, v); q = skin_of(i.data.z - 1u, v) * p; p = m * p; n = m * n; p.w = 1.0; q.w = 1.0; }
    o.world = place(i.r0, i.r1, i.r2, p); o.normal = place(i.r0, i.r1, i.r2, vec4f(n.xyz, 0.0));
    let w = vec4f(o.world, 1.0); let b = vec4f(place(i.p0, i.p1, i.p2, q), 1.0);
    if ((i.data.w & 1u) != 0u) { o.clip = first_person_clip(F.fp_view_proj * w); o.now = F.clean_fp_view_proj * w; o.before = F.prev_fp_view_proj * b; }
    else { o.clip = world_clip(F.view_proj * w); o.now = F.clean_view_proj * w; o.before = F.prev_view_proj * b; }
    o.uv = v.uv; o.masks = v.color; o.data = i.data; o.extra = i.extra; o.local = v.pos; return o;
}
@vertex fn vs_shadow(v: VIn, i: Instance, @builtin(instance_index) k: u32) -> @builtin(position) vec4f {
    var p = vec4f(v.pos, 1.0); if (i.data.y > 0u) { p = skin_of(i.data.y - 1u, v) * p; p.w = 1.0; }
    return shadow_views[u32(i.extra.w)].m * vec4f(place(i.r0, i.r1, i.r2, p), 1.0);
}

struct Surface { base: vec3f, metal: f32, rough: f32, n: vec3f, ng: vec3f, ao: f32, emit: vec3f, cls: u32, opacity: f32, wet: f32 };

fn surface(in: VOut, front: bool) -> Surface {
    var s: Surface; let m = materials[in.data.x]; var ng = normalize(in.normal); if (!front) { ng = -ng; }
    s.ng = ng; s.cls = m.cls; s.opacity = m.opacity; s.ao = in.masks.r; s.wet = 0.0;
    let own = (in.data.w & 2u) != 0u;
    var tc: vec3f; var tn: vec3f; var orm: vec3f; let uv = select(in.uv * m.uv, in.uv, own);
    let gx = dpdx(uv); let gy = dpdy(uv);
    if (own) {
        tc = textureSampleGrad(own_color, smp, uv, gx, gy).rgb; tn = textureSampleGrad(own_normal, smp, uv, gx, gy).xyz * 2.0 - 1.0; orm = textureSampleGrad(own_orm, smp, uv, gx, gy).rgb;
        s.base = tc; s.metal = orm.b; s.rough = orm.g;
    } else {
        tc = textureSampleGrad(tex_color, smp, uv, m.layer, gx, gy).rgb; tn = textureSampleGrad(tex_normal, smp, uv, m.layer, gx, gy).xyz * 2.0 - 1.0; orm = textureSampleGrad(tex_normal, smp, uv, m.layer + textureNumLayers(tex_color), gx, gy).rgb;
        s.base = tc * m.tint; s.metal = m.metal * mix(1.0, max(orm.b, 0.6), m.metal); s.rough = orm.g * m.rough.x + m.rough.y;
    }
    // A second, larger and turned read of the noise hides the tiling and gives slow variation over big walls.
    let big = fbm(in.local * 0.9 + in.extra.w); let fine = fbm(in.local * 21.0 + 3.0);
    if (!own) { s.base *= 0.80 + 0.42 * big; s.rough = s.rough * (0.86 + 0.3 * vnoise(in.local * 5.3)); }
    if (m.has_under > 0.5) {
        // Paint goes at edges and near the floor, hardly ever in the middle of a panel.
        let chip = smoothstep(0.86, 0.90, fine * 1.06 + in.masks.g * 0.33 + in.masks.b * 0.22 + (big - 0.5) * 0.18);
        s.base = mix(s.base, m.under, chip); s.rough = mix(s.rough, m.under_rough, chip); s.metal = mix(s.metal, m.under_metal, chip);
        tn = mix(tn, tn * vec3f(1.5, 1.5, 1.0), chip);
        // Years of damp have run down what stands upright. Each run bleeds from a rusted fixing, thins as it falls and stops;
        // most of a wall is plain paint.
        if (abs(ng.y) < 0.4) {
            let along = in.local.x + in.local.z + floor(in.extra.w * 64.0) * 3.7; let y = in.local.y; let cell = floor(along / 0.37); let storey = floor(y / 2.6);
            let h = hash21(vec2f(cell + storey * 17.0, floor(in.extra.w * 64.0) + 5.0)); let h2 = hash21(vec2f(cell + 31.0 + storey * 7.0, floor(in.extra.w * 64.0) + 11.0));
            if (h < 0.2) {
                let head = storey * 2.6 + 1.5 + 1.05 * h2; let fall = head - y; let long = 0.3 + 6.0 * h;
                let wander = 0.02 * (vnoise(vec3f(cell, y * 1.7, 2.0)) - 0.5);
                let off = abs((along / 0.37 - cell - 0.5) * 0.37 + wander); let t = saturate(fall / long);
                let wide = mix(0.011, 0.026, t) * (0.7 + 0.6 * vnoise(vec3f(cell * 3.0, y * 9.0, 7.0)));
                let run = smoothstep(wide, wide * 0.25, off) * step(0.0, fall) * (1.0 - t) * (1.0 - t * 0.4);
                let spot = smoothstep(0.013, 0.009, length(vec2f(off, fall))); let bloom = smoothstep(0.05, 0.0, length(vec2f(off, fall * 0.7)));
                let rust = saturate(run * 0.75 + bloom * 0.5);
                s.base = mix(s.base, s.base * vec3f(0.42, 0.24, 0.13), rust); s.base = mix(s.base, vec3f(0.05, 0.03, 0.02), spot);
                s.rough = mix(s.rough, 0.8, max(rust * 0.5, spot));
            }
            // Soot in broad soft patches, not in stripes.
            let soot = smoothstep(0.52, 0.80, fbm(vec3f(along * 0.55, y * 0.6, 17.0)));
            s.base *= 1.0 - soot * 0.22; s.rough = mix(s.rough, 0.85, soot * 0.35);
        }
    }
    let dirt = saturate(in.masks.b * (0.45 + 0.9 * big) * 0.85); s.base = mix(s.base, s.base * vec3f(0.16, 0.13, 0.10), dirt); s.rough = mix(s.rough, 0.9, dirt * 0.6);
    // Wet floors: water fills the lows of a slow noise, flattens the relief and darkens what is under it.
    if (m.wet > 0.0 && ng.y > 0.7) {
        let w = fbm(vec3f(in.world.x * 0.55, 3.0, in.world.z * 0.55)) + 0.25 * (fbm(vec3f(in.world.x * 2.3, 9.0, in.world.z * 2.3)) - 0.5);
        let film = smoothstep(0.62 - 0.34 * F.params.z, 0.70 - 0.30 * F.params.z, w) * m.wet * saturate(F.params.z * 2.0);
        s.wet = film; s.base *= mix(1.0, 0.55, film); s.rough = mix(s.rough * mix(1.0, 0.72, F.params.z * m.wet), 0.06, film); tn = normalize(mix(tn, vec3f(0.0, 0.0, 1.0), film * 0.88));
    }
    let k = m.nrm; tn = normalize(vec3f(tn.xy * k, tn.z));
    s.n = normalize(cotangent(ng, in.world, in.uv) * tn);
    if (dot(s.n, s.n) < 0.5 || s.n.x != s.n.x) { s.n = ng; }
    // Specular antialiasing: normals that change within a pixel act as roughness.
    let dn = fwidth(s.n); let v = min(dot(dn, dn) * 0.35, 0.22); s.rough = clamp(sqrt(s.rough * s.rough * s.rough * s.rough + v * v), 0.0, 1.0); s.rough = clamp(sqrt(s.rough), 0.045, 1.0);
    s.emit = select(vec3f(0.0), m.tint * m.emit * in.extra.x, m.emit > 0.0) + vec3f(1.0, 0.52, 0.12) * in.extra.y * (0.012 + 0.22 * pow(1.0 - saturate(dot(s.n, normalize(F.eye.xyz - in.world))), 2.5));
    if (m.cls == EMISSIVE) { s.base = m.tint * 0.35; }
    return s;
}

struct Pre { @location(0) normal: vec4f, @location(1) velocity: vec2f };
@fragment fn fs_pre(in: VOut, @builtin(front_facing) front: bool) -> Pre {
    let s = surface(in, front); let a = in.now.xy / in.now.w; let b = in.before.xy / in.before.w;
    var o: Pre; o.normal = vec4f(s.n * 0.5 + 0.5, s.rough); o.velocity = vec2f(a.x - b.x, b.y - a.y) * 0.5; return o;
}

fn ggx(n: vec3f, v: vec3f, l: vec3f, rough: f32, f0: vec3f) -> vec3f {
    let h = normalize(v + l); let nh = saturate(dot(n, h)); let nv = max(dot(n, v), 1e-3); let nl = saturate(dot(n, l)); let vh = saturate(dot(v, h));
    let a = rough * rough; let a2 = a * a; let d = nh * nh * (a2 - 1.0) + 1.0; let D = a2 / (PI * d * d);
    let V = 0.5 / (nl * sqrt(nv * nv * (1.0 - a2) + a2) + nv * sqrt(nl * nl * (1.0 - a2) + a2) + 1e-5);
    return D * V * (f0 + (1.0 - f0) * pow(1.0 - vh, 5.0));
}
// March toward the light in the depth buffer: the thin shadows under feet, handles and trims that a shadow map loses.
fn contact(p: vec3f, l: vec3f, noise: f32, reach: f32) -> f32 {
    for (var i = 0; i < 8; i++) {
        let q = p + l * reach * (f32(i) + 0.3 + noise * 0.7) / 8.0; let c = F.view_proj * vec4f(q, 1.0); let uv = vec2f(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5);
        if (any(uv < vec2f(0.0)) || any(uv > vec2f(1.0))) { return 1.0; }
        let d = textureLoad(scene_depth, vec2i(uv * F.size.xy), 0); if (d > 0.5) { continue; }
        let gap = c.w - linear_depth(d); if (gap > 0.004 + c.w * 0.001 && gap < 0.09) { return 0.0; }
    }
    return 1.0;
}

struct Lit { diffuse: vec3f, spec: vec3f };
fn light_all(s: Surface, p: vec3f, v: vec3f, frag: vec2f, fp: bool) -> Lit {
    var o: Lit; o.diffuse = vec3f(0.0); o.spec = vec3f(0.0); let f0 = mix(vec3f(0.04), s.base, s.metal); let noise = ign(frag);
    let z = max(-(F.view * vec4f(p, 1.0)).z, 0.1); let c = cluster_of(frag * F.size.zw, z); let count = clusters[c]; let nv = max(dot(s.n, v), 1e-3);
    for (var i = 0u; i < count; i++) {
        let l = lights[clusters[c + 1u + i]]; let d = l.pos - p; let dist = length(d); let dir = d / dist; var a = attenuation(l, p); if (a <= 1e-5) { continue; }
        let nl = dot(s.n, dir); let wrap = select(0.0, 0.35, s.cls == SKIN || s.cls == HAIR || s.cls == FOLIAGE); let facing = saturate((nl + wrap) / (1.0 + wrap));
        if (facing <= 0.0) { continue; }
        let sh = shadow_soft(l, p, s.ng, noise); if (sh <= 0.0) { continue; } a *= sh;
        if ((F.counts.w & 8u) != 0u && l.shadow >= 0 && !fp) { a *= contact(p + s.ng * 0.004, dir, noise, min(0.22, dist * 0.3)); }
        let e = l.color * a;
        var kd = vec3f(facing);
        if (s.cls == SKIN) { // light bleeds red across the terminator
            let t = saturate((vec3f(nl) + vec3f(0.42, 0.20, 0.12)) / (1.0 + vec3f(0.42, 0.20, 0.12))); kd = mix(vec3f(saturate(nl)), t * t, 0.75);
        }
        o.diffuse += e * kd / PI;
        // A lamp has size: aim the highlight at its nearest point and widen the lobe to match.
        let r = reflect(-v, s.n); let off = dot(d, r) * r - d; let near = d + off * saturate(l.radius / max(length(off), 1e-4)); let ls = normalize(near); let rg = clamp(s.rough + l.radius / (dist * 3.0), 0.0, 1.0); let norm = pow(s.rough / max(rg, 1e-3), 2.0);
        if (s.cls == HAIR) {
            let t = normalize(cross(s.n, vec3f(0.13, 0.98, 0.1))); let h = normalize(v + dir); let th = dot(t, h); let k = sqrt(max(1.0 - th * th, 0.0));
            o.spec += e * facing * (pow(k, 90.0) * 0.16 + pow(k, 14.0) * 0.05) * vec3f(1.0, 0.85, 0.7);
        } else { o.spec += e * saturate(dot(s.n, ls)) * ggx(s.n, v, ls, rg, f0) * norm; }
        if (s.cls == CLOTH) { let h = normalize(v + dir); let g = 1.0 - saturate(dot(s.n, h)); o.spec += e * saturate(nl) * pow(1.0 - nv, 3.0) * 0.10 * (s.base + 0.04) + e * saturate(nl) * g * g * 0.015; }
        if (s.cls == FOLIAGE) { o.diffuse += e * saturate(-nl) * 0.25 / PI; }
    }
    return o;
}

fn fog_at(uv: vec2f, z: f32) -> vec4f { return textureSampleLevel(fog_tex, smp_clamp, vec3f(uv, pow(saturate(z / F.fog2.z), 0.5)), 0.0); }

@fragment fn fs(in: VOut, @builtin(front_facing) front: bool) -> @location(0) vec4f {
    let s = surface(in, front); let v = normalize(F.eye.xyz - in.world); let fp = (in.data.w & 1u) != 0u; let uv = in.clip.xy * F.size.zw; let nv = max(dot(s.n, v), 1e-3);
    if (s.cls == SCREEN) { let r = reflect(-v, s.n); return vec4f(s.base + env_reflect(in.world, r, 0.1) * 0.04, 1.0); }
    var ao = s.ao; var ssao = vec4f(1.0); if (!fp) { ssao = textureSampleLevel(ao_tex, smp_clamp, uv, 0.0); ao = min(ao, 1.0) * ssao.r; }
    let lit = light_all(s, in.world, v, in.clip.xy, fp); let f0 = mix(vec3f(0.04), s.base, s.metal);
    let bent = irradiance(in.world, s.n); let kd = s.base * (1.0 - s.metal);
    // Colour picked up between surfaces keeps occluded paint from going grey.
    let aoc = max(vec3f(ao), ((ao * 2.0404 * kd - 0.3324) * ao + (-4.7951 * kd + 0.6417)) * ao + (2.7552 * kd + 0.6903) * ao);
    var c = kd * (lit.diffuse * mix(1.0, ao, 0.35) + bent * aoc);
    let r = reflect(-v, s.n); var env = env_reflect(in.world, mix(r, s.n, s.rough * s.rough * 0.5), s.rough);
    let own_occ = saturate(pow(nv + ao, exp2(-16.0 * s.rough - 1.0)) - 1.0 + ao); let horizon = saturate(1.0 + dot(r, s.ng)); env *= own_occ * horizon * horizon;
    // Never brighter than the light around it: a probe in the middle of a hall would otherwise light its dark corners.
    let here = max(dot(bent, vec3f(0.33)), 1e-4); env *= mix(1.0, saturate(here * 6.0 + 0.15), 0.7);
    if (!fp && (F.counts.w & 1u) != 0u) { let q = textureSampleLevel(ssr_tex, smp_clamp, uv, 0.0); env = mix(env, q.rgb, q.a); }
    c += env * env_brdf(f0, s.rough, nv) + lit.spec + s.emit;
    if (s.cls == EYE) { c += env * 0.05; }
    let z = -(F.view * vec4f(in.world, 1.0)).z; if (!fp) { let f = fog_at(uv, z); c = c * f.a + f.rgb; }
    return vec4f(min(c, vec3f(200.0)), 1.0);
}

@fragment fn fs_glass(in: VOut, @builtin(front_facing) front: bool) -> @location(0) vec4f {
    let s = surface(in, front); let v = normalize(F.eye.xyz - in.world); let nv = max(dot(s.n, v), 1e-3); let uv = in.clip.xy * F.size.zw; let fp = (in.data.w & 1u) != 0u;
    let lit = light_all(s, in.world, v, in.clip.xy, true); let fres = 0.04 + 0.96 * pow(1.0 - nv, 5.0); let r = reflect(-v, s.n);
    // Streaks and dust catch the light on otherwise clear panes.
    let streak = fbm(vec3f(in.world.x * 9.0 + in.world.z * 9.0, in.world.y * 0.9, 1.0)); let dust = smoothstep(0.45, 0.8, streak) * 0.10 * F.params.z;
    let trans = irradiance(in.world, -s.n) + irradiance(in.world, s.n); let a = saturate(s.opacity + fres * 0.7 + dust);
    var c = s.base * (lit.diffuse + trans * 0.5) * (s.opacity + dust) + env_reflect(in.world, r, s.rough) * fres + lit.spec + s.emit;
    let z = -(F.view * vec4f(in.world, 1.0)).z; if (!fp) { let f = fog_at(uv, z); c = c * f.a + f.rgb * a; }
    return vec4f(min(c, vec3f(200.0)), a);
}

// ---- split-flap boards: every tile is two fixed halves and one falling leaf ----
struct Board { m: mat4x4f, grid: vec4f, look: vec4f, tint: vec4f }; // grid: columns, rows, tile w, tile h; look: first cell, gap, glow, kind
struct Cell { a: u32, b: u32, t: f32, pad: f32 };                   // a -> b; kind 0 grey level, kind 1 glyph index
struct Glyph { uv: vec4f, box: vec4f };
@group(1) @binding(0) var<storage, read> boards: array<Board>;
@group(1) @binding(1) var<storage, read> cells: array<Cell>;
@group(1) @binding(2) var<storage, read> glyphs: array<Glyph>;
@group(1) @binding(3) var glyph_tex: texture_2d<f32>;
struct FOut { @builtin(position) clip: vec4f, @location(0) world: vec3f, @location(1) normal: vec3f, @location(2) q: vec2f, @location(3) @interpolate(flat) id: vec4u, @location(4) now: vec4f, @location(5) before: vec4f };
@vertex fn vs_flap(@builtin(vertex_index) k: u32, @builtin(instance_index) i: u32) -> FOut {
    // instance_index carries the board in its top bits: board << 20 | cell
    let bi = i >> 20u; let ci = i & 0xfffffu; let b = boards[bi]; let cell = cells[u32(b.look.x) + ci]; let cols = u32(b.grid.x);
    let col = f32(ci % cols); let row = f32(ci / cols); let part = k / 6u; let corner = array<vec2f, 6>(vec2f(0.0, 0.0), vec2f(1.0, 0.0), vec2f(1.0, 1.0), vec2f(0.0, 0.0), vec2f(1.0, 1.0), vec2f(0.0, 1.0))[k % 6u];
    let w = b.grid.z; let h = b.grid.w; let g = b.look.y; let half = h * 0.5 - g * 0.5; let t = cell.t;
    var y = 0.0; var z = 0.0; var n = vec3f(0.0, 0.0, 1.0); var face = 0u; var v = 0.0; // face 0: shows a, 1: shows b
    if (part == 0u) { y = corner.y * half; v = 0.5 + corner.y * 0.5; face = 1u; }                    // upper fixed half already shows the next tile
    else if (part == 1u) { y = -half + corner.y * half; v = corner.y * 0.5; face = select(0u, 1u, t >= 1.0); }
    else { let ang = clamp(t, 0.0, 1.0) * PI; let dy = corner.y * half; y = dy * cos(ang); z = dy * sin(ang) + 0.0006; n = vec3f(0.0, -sin(ang), cos(ang));
        if (t < 0.5) { v = 0.5 + corner.y * 0.5; face = 0u; } else { v = 0.5 - corner.y * 0.5; face = 1u; n = -n; } if (t >= 1.0 || t <= 0.0) { z = -0.002; } }
    let tilt = (hash21(vec2f(col, row)) - 0.5) * 0.05; n = normalize(n + vec3f((hash21(vec2f(row, col + 9.0)) - 0.5) * 0.04, tilt, 0.0));
    let lp = vec4f((col - b.grid.x * 0.5 + 0.5) * w + (corner.x - 0.5) * (w - g), (b.grid.y * 0.5 - 0.5 - row) * h + y, z, 1.0);
    var o: FOut; let p = b.m * lp; o.world = p.xyz; o.normal = (b.m * vec4f(n, 0.0)).xyz; o.clip = world_clip(F.view_proj * p); o.now = F.clean_view_proj * p; o.before = F.prev_view_proj * p; o.q = vec2f(corner.x, v); o.id = vec4u(bi, u32(b.look.x) + ci, face, part); return o;
}
fn flap_ink(o: FOut) -> f32 {
    let b = boards[o.id.x]; let c = cells[o.id.y]; let val = select(c.a, c.b, o.id.z == 1u);
    if (b.look.w < 0.5) { return pow(f32(val & 255u) / 255.0, 2.2); }
    if (val == 0u) { return 0.0; } let g = glyphs[val]; let q = (vec2f(o.q.x, 1.0 - o.q.y) - g.box.xy) / g.box.zw; if (any(q < vec2f(0.0)) || any(q > vec2f(1.0))) { return 0.0; }
    return textureSampleLevel(glyph_tex, smp_clamp, mix(g.uv.xy, g.uv.zw, q), 0.0).r;
}
@fragment fn fs_flap_pre(o: FOut) -> Pre { var r: Pre; let a = o.now.xy / o.now.w; let b = o.before.xy / o.before.w; r.normal = vec4f(normalize(o.normal) * 0.5 + 0.5, 0.5); r.velocity = vec2f(a.x - b.x, b.y - a.y) * 0.5; return r; }
@fragment fn fs_flap(o: FOut) -> @location(0) vec4f {
    // Seen from behind there are only the blank backs of the leaves.
    let behind = dot(boards[o.id.x].m[2].xyz, F.eye.xyz - o.world) < 0.0;
    let b = boards[o.id.x]; let ink = select(flap_ink(o), 0.0, behind); var s: Surface; s.n = normalize(o.normal); s.ng = s.n; s.cls = STANDARD; s.metal = 0.0; s.rough = 0.42; s.ao = 1.0;
    let grain = 0.86 + 0.28 * hash21(vec2f(f32(o.id.y), 3.0)); let edge = smoothstep(0.0, 0.06, o.q.x) * smoothstep(1.0, 0.94, o.q.x); s.base = mix(vec3f(0.018, 0.017, 0.016), b.tint.rgb * 0.75, ink) * grain * (0.6 + 0.4 * edge);
    let v = normalize(F.eye.xyz - o.world); let lit = light_all(s, o.world, v, o.clip.xy, false); let uv = o.clip.xy * F.size.zw; let ao = textureSampleLevel(ao_tex, smp_clamp, uv, 0.0).r;
    var c = s.base * (lit.diffuse + irradiance(o.world, s.n) * ao) + lit.spec * 0.6 + env_reflect(o.world, reflect(-v, s.n), 0.42) * 0.03 * ao + b.tint.rgb * ink * b.look.z * grain;
    let f = fog_at(uv, -(F.view * vec4f(o.world, 1.0)).z); return vec4f(c * f.a + f.rgb, 1.0);
}
