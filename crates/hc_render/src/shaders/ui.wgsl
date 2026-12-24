struct U { view_proj: mat4x4f, screen: vec4f }; // screen: 2/w, 2/h, world gain, 0
@group(0) @binding(0) var<uniform> G: U;
@group(0) @binding(1) var atlas: texture_2d<f32>;
@group(0) @binding(2) var smp: sampler;
struct V { @location(0) pos: vec3f, @location(1) uv: vec2f, @location(2) color: vec4f }; // uv.x < 0: plain fill, uv.y the edge coverage
struct O { @builtin(position) clip: vec4f, @location(0) uv: vec2f, @location(1) color: vec4f };
@vertex fn vs(v: V) -> O { var o: O; o.clip = vec4f(v.pos.x * G.screen.x - 1.0, 1.0 - v.pos.y * G.screen.y, 0.0, 1.0); o.uv = v.uv; o.color = v.color; return o; }
@vertex fn vs_world(v: V) -> O { var o: O; o.clip = G.view_proj * vec4f(v.pos, 1.0); o.uv = v.uv; o.color = v.color; return o; }
fn cover(i: O) -> f32 { let s = textureSample(atlas, smp, max(i.uv, vec2f(0.0))).r; return select(s, clamp(i.uv.y, 0.0, 1.0), i.uv.x < 0.0); }
@fragment fn fs(i: O) -> @location(0) vec4f { let a = i.color.a * cover(i); return vec4f(i.color.rgb * a, a); }
@fragment fn fs_world(i: O) -> @location(0) vec4f { let a = i.color.a * cover(i); return vec4f(pow(i.color.rgb, vec3f(2.2)) * G.screen.z * a, a); }
