// Soft billboards: smoke, steam, sparks, dust, arcs. Concatenated after common.wgsl.
struct Particle { pos: vec3f, size: f32, color: vec4f, vel: vec3f, kind: f32 }; // kind 0 smoke (lit), 1 spark (streak along vel, additive), 2 glow (additive), 3 dust, 4 arc segment (pos to pos+vel)
@group(1) @binding(0) var<storage, read> parts: array<Particle>;
@group(1) @binding(1) var scene_depth: texture_depth_2d;
struct VO { @builtin(position) clip: vec4f, @location(0) q: vec2f, @location(1) @interpolate(flat) color: vec4f, @location(2) world: vec3f, @location(3) @interpolate(flat) kind: f32, @location(4) @interpolate(flat) seed: f32, @location(5) z: f32 };
@vertex fn vs(@builtin(vertex_index) v: u32, @builtin(instance_index) i: u32) -> VO {
    let p = parts[i]; let c = array<vec2f, 6>(vec2f(-1.0, -1.0), vec2f(1.0, -1.0), vec2f(1.0, 1.0), vec2f(-1.0, -1.0), vec2f(1.0, 1.0), vec2f(-1.0, 1.0))[v]; let to = normalize(F.eye.xyz - p.pos);
    var right = normalize(cross(vec3f(0.0, 1.0, 0.0), to)); var up = cross(to, right); var w = p.pos;
    if (p.kind == 1.0 || p.kind == 4.0) { let a = normalize(p.vel + vec3f(1e-5)); let len = select(p.size * 1.5 + length(p.vel) * 0.022, length(p.vel) * 0.5, p.kind == 4.0); right = normalize(cross(a, to)); let mid = select(p.pos, p.pos + p.vel * 0.5, p.kind == 4.0); w = mid + right * c.x * p.size + a * c.y * len; }
    else { let a = hash21(vec2f(f32(i), 1.7)) * 6.28; let r = vec2f(cos(a), sin(a)); let e = vec2f(c.x * r.x - c.y * r.y, c.x * r.y + c.y * r.x); w += (right * e.x + up * e.y) * p.size; }
    var o: VO; let k = F.view_proj * vec4f(w, 1.0); o.clip = vec4f(k.xy, k.z * 0.5, k.w); o.q = c; o.color = p.color; o.world = w; o.kind = p.kind; o.seed = p.color.a * 7.0 + p.size; o.z = k.w; return o;
}
@fragment fn fs(i: VO) -> @location(0) vec4f {
    let r = dot(i.q, i.q); let d = textureLoad(scene_depth, vec2i(i.clip.xy), 0); let gap = select(linear_depth(d) - i.z, 1.0, d <= 0.0);
    if (i.kind == 1.0 || i.kind == 4.0) { if (d > 0.5) { discard; } let k = select(exp(-i.q.x * i.q.x * 6.0) * smoothstep(1.0, 0.2, abs(i.q.y)), exp(-i.q.x * i.q.x * 9.0), i.kind == 4.0); return vec4f(i.color.rgb * i.color.a * k, 0.0); }
    if (d > 0.5 || r > 1.0) { discard; } let soft = saturate(gap / 0.35);
    if (i.kind == 2.0) { let k = pow(1.0 - r, 3.0); return vec4f(i.color.rgb * i.color.a * k * saturate(gap / 0.05 + 0.4), 0.0); }
    if (i.kind == 3.0) { return vec4f(i.color.rgb * i.color.a * (1.0 - r), 0.0); }
    let n = fbm(vec3f(i.q * 1.6, i.seed + F.eye.w * 0.25)); let a = saturate((1.0 - r) * 1.3) * smoothstep(0.28, 0.75, n + (1.0 - r) * 0.25) * i.color.a * soft; if (a < 0.003) { discard; }
    var L = irradiance(i.world, vec3f(0.0, 1.0, 0.0)) * 0.6; let uv = i.clip.xy * F.size.zw; let c = cluster_of(uv, i.z); for (var k = 0u; k < clusters[c]; k++) { let l = lights[clusters[c + 1u + k]]; L += l.color * min(attenuation(l, i.world), 6.0) * shadow_one(l, i.world) * 0.16; }
    return vec4f(i.color.rgb * L * a, a);
}
