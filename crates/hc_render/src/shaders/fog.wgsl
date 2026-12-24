// Lit haze in a frustum-shaped grid. Concatenated after common.wgsl.
@group(1) @binding(0) var out_tex: texture_storage_3d<rgba16float, write>;
@group(1) @binding(1) var in_tex: texture_3d<f32>;
@group(1) @binding(2) var old_tex: texture_3d<f32>;
struct Puff { pos: vec3f, radius: f32, amount: f32, p0: f32, p1: f32, p2: f32 };
@group(1) @binding(3) var<storage, read> puffs: array<Puff>;
fn cell_pos(uv: vec2f, z: f32) -> vec3f { let q = world_at(uv, 0.5 * F.params.x / z); return q; }
@compute @workgroup_size(4, 4, 4) fn inject(@builtin(global_invocation_id) id: vec3u) {
    let dim = vec3f(textureDimensions(out_tex)); if (any(vec3f(id) >= dim)) { return; }
    let j = fract(ign(vec2f(id.xy) + f32(id.z) * 5.3)); let uv = (vec2f(id.xy) + 0.5) / dim.xy; let k = (f32(id.z) + j) / dim.z; let z = max(k * k * F.fog2.z, 0.05); let p = cell_pos(uv, z); let v = normalize(F.eye.xyz - p);
    var dens = F.fog.a * exp(-max(p.y - F.fog2.y, 0.0) * F.fog2.x) * (0.55 + 0.9 * fbm(p * 0.35 + vec3f(F.eye.w * 0.03, -F.eye.w * 0.012, F.eye.w * 0.02)));
    for (var i = 0u; i < arrayLength(&puffs); i++) { let q = puffs[i]; if (q.amount <= 0.0) { continue; } let d = distance(p, q.pos) / q.radius; if (d < 1.0) { let s = 1.0 - d * d; dens += q.amount * s * s * (0.3 + 1.4 * fbm(p * 1.1 + vec3f(F.eye.w * 0.05, F.eye.w * 0.08, 0.0))); } }
    var L = irradiance(p, v) * 0.5 + F.fog.rgb; let c = cluster_of(uv, z); let n = clusters[c]; let g = F.fog2.w;
    for (var i = 0u; i < n; i++) { let l = lights[clusters[c + 1u + i]]; if (l.fog <= 0.0) { continue; } let a = attenuation(l, p) * l.fog; if (a < 1e-5) { continue; } let ct = dot(normalize(l.pos - p), -v); let ph = (1.0 - g * g) / (4.0 * PI * pow(1.0 + g * g + 2.0 * g * ct, 1.5)); L += l.color * min(a, 4.0) * shadow_one(l, p) * ph * 2.5; }
    var r = vec4f(L * dens, dens); let b = F.prev_view_proj * vec4f(cell_pos(uv, max(pow((f32(id.z) + 0.5) / dim.z, 2.0) * F.fog2.z, 0.05)), 1.0); let ou = vec3f(b.x / b.w * 0.5 + 0.5, 0.5 - b.y / b.w * 0.5, sqrt(saturate(b.w / F.fog2.z)));
    if (F.params.w >= 1.0 && all(ou >= vec3f(0.0)) && all(ou <= vec3f(1.0))) { r = mix(textureSampleLevel(old_tex, smp_clamp, ou, 0.0), r, 0.12); }
    textureStore(out_tex, id, clamp(r, vec4f(0.0), vec4f(4000.0)));
}
@compute @workgroup_size(8, 8, 1) fn integrate(@builtin(global_invocation_id) id: vec3u) {
    let dim = textureDimensions(out_tex); if (any(id.xy >= dim.xy)) { return; } var sum = vec3f(0.0); var tr = 1.0; var last = 0.0;
    for (var z = 0u; z < dim.z; z++) { let k = (f32(z) + 1.0) / f32(dim.z); let far = k * k * F.fog2.z; let dz = far - last; last = far; let s = textureLoad(in_tex, vec3u(id.xy, z), 0); let t = exp(-s.a * dz); sum += tr * s.rgb * (1.0 - t) / max(s.a, 1e-6); tr *= t; textureStore(out_tex, vec3u(id.xy, z), vec4f(sum, tr)); }
}
