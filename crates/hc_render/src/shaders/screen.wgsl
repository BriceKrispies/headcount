// Full-screen passes that read the prepass. Concatenated after common.wgsl.
@group(1) @binding(0) var g_depth: texture_depth_2d;
@group(1) @binding(1) var g_normal: texture_2d<f32>;
@group(1) @binding(2) var g_velocity: texture_2d<f32>;
@group(1) @binding(3) var src_a: texture_2d<f32>;
@group(1) @binding(4) var src_b: texture_2d<f32>;
struct FS { @builtin(position) clip: vec4f, @location(0) uv: vec2f };
fn full_tri(i: u32) -> FS { let p = vec2f(f32((i << 1u) & 2u), f32(i & 2u)); var o: FS; o.clip = vec4f(p.x * 2.0 - 1.0, 1.0 - p.y * 2.0, 0.0, 1.0); o.uv = p; return o; }
@vertex fn vs_full(@builtin(vertex_index) i: u32) -> FS { return full_tri(i); }
fn depth_at(uv: vec2f) -> f32 { return textureLoad(g_depth, clamp(vec2i(uv * F.size.xy), vec2i(0), vec2i(F.size.xy) - 1), 0); }

@fragment fn fs_ao(i: FS) -> @location(0) vec4f {
    let d = depth_at(i.uv); if (d <= 0.0 || d > 0.5) { return vec4f(1.0); }
    let p = world_at(i.uv, d); let z = linear_depth(d); let n = normalize(textureLoad(g_normal, vec2i(i.uv * F.size.xy), 0).xyz * 2.0 - 1.0); let v = normalize(F.eye.xyz - p);
    let radius = 0.85; let px = clamp(radius / z * F.size.y * 0.75, 6.0, F.size.y * 0.18); let noise = ign(i.clip.xy); var occ = 0.0;
    for (var a = 0; a < 3; a++) {
        let ang = (f32(a) + noise) / 3.0 * PI; let dir = vec2f(cos(ang), sin(ang));
        for (var side = -1.0; side < 2.0; side += 2.0) {
            var h = 0.0;
            for (var k = 0; k < 5; k++) {
                let r = pow((f32(k) + fract(noise * 7.3 + f32(k) * 0.37)) / 5.0 + 0.02, 1.6) * px; let uv = i.uv + dir * side * r * F.size.zw; if (any(uv < vec2f(0.0)) || any(uv > vec2f(1.0))) { continue; }
                let q = depth_at(uv); if (q <= 0.0 || q > 0.5) { continue; }
                let w = world_at(uv, q) - p; let l = length(w); let fall = saturate(1.0 - l * l / (radius * radius)); h = max(h, (dot(w / max(l, 1e-4), n) - 0.06) * fall);
            }
            occ += h;
        }
    }
    let ao = saturate(1.0 - occ / 6.0 * 1.65); return vec4f(ao * ao * 0.35 + ao * 0.65, z, 0.0, 1.0);
}
// Edge-aware blur; src_a holds (value, depth).
@fragment fn fs_ao_blur(i: FS) -> @location(0) vec4f {
    let s = vec2f(textureDimensions(src_a)); let c = textureSampleLevel(src_a, smp_clamp, i.uv, 0.0); var sum = 0.0; var w = 0.0;
    for (var y = -2; y <= 2; y++) { for (var x = -2; x <= 2; x++) {
        let q = textureSampleLevel(src_a, smp_clamp, i.uv + vec2f(f32(x), f32(y)) / s, 0.0); let k = exp(-abs(q.g - c.g) * 9.0 / max(c.g * 0.25, 0.2)); sum += q.r * k; w += k;
    } } return vec4f(sum / max(w, 1e-4), c.g, 0.0, 1.0);
}

// src_a: last frame's resolved colour.
@fragment fn fs_ssr(i: FS) -> @location(0) vec4f {
    let d = depth_at(i.uv); if (d <= 0.0 || d > 0.5) { return vec4f(0.0); }
    let g = textureLoad(g_normal, vec2i(i.uv * F.size.xy), 0); let rough = g.a; if (rough > 0.55) { return vec4f(0.0); }
    let p = world_at(i.uv, d); let v = normalize(p - F.eye.xyz); var n = normalize(g.xyz * 2.0 - 1.0);
    let u1 = ign(i.clip.xy); let u2 = ign(i.clip.xy + 37.7); let a = rough * rough; let ct = sqrt((1.0 - u1) / (1.0 + (a * a - 1.0) * u1)); let st = sqrt(max(1.0 - ct * ct, 0.0)) * 0.7; let ph = 2.0 * PI * u2;
    let tx = normalize(cross(n, select(vec3f(0.0, 1.0, 0.0), vec3f(1.0, 0.0, 0.0), abs(n.y) > 0.9))); let ty = cross(n, tx); let h = normalize(tx * cos(ph) * st + ty * sin(ph) * st + n * ct);
    var r = reflect(v, h); if (dot(r, n) < 0.0) { r = reflect(v, n); }
    let z0 = linear_depth(d); var t = 0.03 + z0 * 0.004; var step = 0.05 + z0 * 0.012; var hit = false; var last = 0.0; var uv = i.uv;
    for (var k = 0; k < 72; k++) {
        let q = p + r * t; let c = F.view_proj * vec4f(q, 1.0); if (c.w < 0.05) { break; } uv = vec2f(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5);
        if (any(uv < vec2f(0.0)) || any(uv > vec2f(1.0))) { break; }
        let s = depth_at(uv); if (s <= 0.5 && s > 0.0) { let gap = c.w - linear_depth(s); if (gap > 0.0 && gap < step * 1.8 + 0.06) { hit = true; break; } }
        last = t; t += step * (0.75 + 0.5 * u2); step *= 1.07; if (t > 60.0) { break; }
    }
    if (!hit) { return vec4f(0.0); }
    var lo = last; var hi = t;
    for (var k = 0; k < 6; k++) { let m = (lo + hi) * 0.5; let c = F.view_proj * vec4f(p + r * m, 1.0); let q = vec2f(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5); let s = depth_at(q); if (s > 0.0 && s <= 0.5 && c.w > linear_depth(s)) { hi = m; uv = q; } else { lo = m; } }
    let hp = p + r * hi; let hn = textureLoad(g_normal, vec2i(uv * F.size.xy), 0).xyz * 2.0 - 1.0; if (dot(hn, r) > 0.25) { return vec4f(0.0); }
    let b = F.prev_view_proj * vec4f(hp, 1.0); let pu = vec2f(b.x / b.w * 0.5 + 0.5, 0.5 - b.y / b.w * 0.5); if (any(pu < vec2f(0.0)) || any(pu > vec2f(1.0))) { return vec4f(0.0); }
    let e = min(min(pu.x, 1.0 - pu.x), min(pu.y, 1.0 - pu.y)); let fade = smoothstep(0.0, 0.07, e) * smoothstep(0.55, 0.36, rough) * smoothstep(60.0, 30.0, hi);
    var col = clamp(textureSampleLevel(src_a, smp_clamp, pu, rough * 3.0).rgb, vec3f(0.0), vec3f(24.0));
    // Lamps light the floor with a highlight of their own. The march steps over things as thin as a lamp tube, so the few
    // rays that do meet one may not outshine the rest.
    let most = mix(0.8, 0.4, smoothstep(0.07, 0.3, rough)); let top = max(col.r, max(col.g, col.b)); if (top > most) { col *= most / top; }
    return vec4f(col, fade);
}
@fragment fn fs_ssr_blur(i: FS) -> @location(0) vec4f {
    let s = vec2f(textureDimensions(src_a)); let g = textureSampleLevel(g_normal, smp_clamp, i.uv, 0.0); let c0 = linear_depth(depth_at(i.uv)); var sum = vec4f(0.0); var w = 0.0; let k = 0.6 + g.a * 5.0;
    for (var y = -1; y <= 1; y++) { for (var x = -1; x <= 1; x++) {
        let uv = i.uv + vec2f(f32(x), f32(y)) * k / s; let q = textureSampleLevel(src_a, smp_clamp, uv, 0.0); let z = linear_depth(depth_at(uv)); let l = max(q.r, max(q.g, q.b));
        let m = exp(-abs(z - c0) * 4.0 / max(c0 * 0.2, 0.2)) / (1.0 + l * 0.5); sum += vec4f(q.rgb * q.a, q.a) * m; w += m;
    } }
    return vec4f(sum.rgb / max(sum.a, 1e-4), sum.a / max(w, 1e-4));
}

@fragment fn fs_sky(i: FS) -> @location(0) vec4f {
    let near = F.inv_view_proj * vec4f(i.uv.x * 2.0 - 1.0, 1.0 - i.uv.y * 2.0, 0.5, 1.0); let d = normalize(near.xyz / near.w - F.eye.xyz); return vec4f(sky(d), 1.0);
}
// Fragment depth 0 is the far plane in reversed depth; drawn where nothing else was.
@vertex fn vs_sky(@builtin(vertex_index) i: u32) -> FS { var o = full_tri(i); o.clip.z = 0.0; return o; }

fn lum(c: vec3f) -> f32 { return dot(c, vec3f(0.2126, 0.7152, 0.0722)); }
// Nothing that is not a sane colour may enter the history: it would never leave, and the glow would spread it.
fn squash(raw: vec3f) -> vec3f { let c = min(max(raw, vec3f(0.0)), vec3f(4000.0)); return c / (1.0 + lum(c)); }
fn unsquash(c: vec3f) -> vec3f { return c / max(1.0 - lum(c), 1e-3); }
// src_a: this frame, src_b: history.
@fragment fn fs_taa(i: FS) -> @location(0) vec4f {
    let px = vec2i(i.clip.xy); let hi = vec2i(F.size.xy) - 1; var best = 0.0; var at = px; var m1 = vec3f(0.0); var m2 = vec3f(0.0); var mn = vec3f(1e9); var mx = vec3f(-1e9); let c = squash(textureLoad(src_a, px, 0).rgb);
    for (var y = -1; y <= 1; y++) { for (var x = -1; x <= 1; x++) {
        let q = clamp(px + vec2i(x, y), vec2i(0), hi); let d = textureLoad(g_depth, q, 0); if (d > best) { best = d; at = q; } let s = squash(textureLoad(src_a, q, 0).rgb); m1 += s; m2 += s * s; mn = min(mn, s); mx = max(mx, s);
    } }
    var vel = textureLoad(g_velocity, at, 0).xy;
    if (best <= 0.0) { let far = F.inv_view_proj * vec4f(i.uv.x * 2.0 - 1.0, 1.0 - i.uv.y * 2.0, 1e-5, 1.0); let q = F.prev_view_proj * vec4f(far.xyz / far.w, 1.0); vel = i.uv - vec2f(q.x / q.w * 0.5 + 0.5, 0.5 - q.y / q.w * 0.5); }
    let old = i.uv - vel; if (any(old < vec2f(0.0)) || any(old > vec2f(1.0)) || F.params.w < 1.0) { return vec4f(unsquash(c), 1.0); }
    let mean = m1 / 9.0; let sd = sqrt(max(m2 / 9.0 - mean * mean, vec3f(0.0))); let lo = max(mn, mean - sd * 1.35); let up = min(mx, mean + sd * 1.35);
    var h = squash(history(old)); h = clamp(h, lo, up);
    let speed = length(vel * F.size.xy); let k = mix(0.07, 0.22, saturate(speed * 0.08)); return vec4f(max(unsquash(mix(h, c, k)), vec3f(0.0)), 1.0);
}
// Catmull-Rom in five taps keeps the history sharp.
fn history(uv: vec2f) -> vec3f {
    let s = F.size.xy; let p = uv * s; let c = floor(p - 0.5) + 0.5; let f = p - c; let w0 = f * (-0.5 + f * (1.0 - 0.5 * f)); let w1 = 1.0 + f * f * (-2.5 + 1.5 * f); let w2 = f * (0.5 + f * (2.0 - 1.5 * f)); let w3 = f * f * (-0.5 + 0.5 * f); let w12 = w1 + w2;
    let t0 = (c - 1.0) / s; let t3 = (c + 2.0) / s; let t12 = (c + w2 / w12) / s; var r = vec3f(0.0); var w = 0.0;
    let q = array<vec4f, 5>(vec4f(t12.x, t0.y, w12.x * w0.y, 0.0), vec4f(t0.x, t12.y, w0.x * w12.y, 0.0), vec4f(t12, w12.x * w12.y, 0.0), vec4f(t3.x, t12.y, w3.x * w12.y, 0.0), vec4f(t12.x, t3.y, w12.x * w3.y, 0.0));
    for (var i = 0; i < 5; i++) { r += textureSampleLevel(src_b, smp_clamp, q[i].xy, 0.0).rgb * q[i].z; w += q[i].z; } return max(r / w, vec3f(0.0));
}

@fragment fn fs_down(i: FS) -> @location(0) vec4f {
    let t = 1.0 / vec2f(textureDimensions(src_a)); var c = vec3f(0.0); var w = 0.0;
    for (var y = -1; y <= 1; y++) { for (var x = -1; x <= 1; x++) { let s = max(textureSampleLevel(src_a, smp_clamp, i.uv + vec2f(f32(x), f32(y)) * t, 0.0).rgb, vec3f(0.0)); let k = (2.0 - abs(f32(x))) * (2.0 - abs(f32(y))) / (1.0 + lum(s) * 0.15); c += min(s, vec3f(60.0)) * k; w += k; } } return vec4f(c / w, 1.0);
}
@fragment fn fs_up(i: FS) -> @location(0) vec4f {
    let t = 1.0 / vec2f(textureDimensions(src_a)); var c = vec3f(0.0);
    for (var y = -1; y <= 1; y++) { for (var x = -1; x <= 1; x++) { c += textureSampleLevel(src_a, smp_clamp, i.uv + vec2f(f32(x), f32(y)) * t, 0.0).rgb * (2.0 - abs(f32(x))) * (2.0 - abs(f32(y))) / 16.0; } } return vec4f(c, 1.0);
}
