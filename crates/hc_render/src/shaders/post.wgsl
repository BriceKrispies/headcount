struct Post { exposure: f32, bloom: f32, vignette: f32, grain: f32, time: f32, fade: f32, hurt: f32, sharpen: f32, tint: vec4f, desat: f32, warp: f32, aspect: f32, blur: f32 };
@group(0) @binding(0) var<uniform> P: Post;
@group(0) @binding(1) var hdr: texture_2d<f32>;
@group(0) @binding(2) var bloom: texture_2d<f32>;
@group(0) @binding(3) var smp: sampler;
struct FS { @builtin(position) clip: vec4f, @location(0) uv: vec2f };
@vertex fn vs(@builtin(vertex_index) i: u32) -> FS { let p = vec2f(f32((i << 1u) & 2u), f32(i & 2u)); var o: FS; o.clip = vec4f(p.x * 2.0 - 1.0, 1.0 - p.y * 2.0, 0.0, 1.0); o.uv = p; return o; }
fn curve(x: vec3f) -> vec3f { // filmic: long toe for readable blacks, soft shoulder for lamps
    let a = 2.51; let b = 0.03; let c = 2.43; let d = 0.59; let e = 0.14; return saturate((x * (a * x + b)) / (x * (c * x + d) + e));
}
fn hash(p: vec2f) -> f32 { var q = fract(vec3f(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
@fragment fn fs(i: FS) -> @location(0) vec4f {
    let c0 = i.uv - 0.5; var uv = i.uv; uv += c0 * dot(c0, c0) * P.warp; let t = 1.0 / vec2f(textureDimensions(hdr));
    var c = textureSampleLevel(hdr, smp, uv, 0.0).rgb;
    if (P.blur > 0.0) { var s = c; for (var k = 0; k < 16; k++) { let a = f32(k) * 2.399963; let r = sqrt(f32(k) + 0.5) * P.blur * 4.0; s += textureSampleLevel(hdr, smp, uv + vec2f(cos(a), sin(a)) * r * t, 0.0).rgb; } c = s / 17.0; }
    else { let n = (textureSampleLevel(hdr, smp, uv + vec2f(t.x, 0.0), 0.0).rgb + textureSampleLevel(hdr, smp, uv - vec2f(t.x, 0.0), 0.0).rgb + textureSampleLevel(hdr, smp, uv + vec2f(0.0, t.y), 0.0).rgb + textureSampleLevel(hdr, smp, uv - vec2f(0.0, t.y), 0.0).rgb) * 0.25; let hi = max(c, n) * 1.6; c = clamp(c + (c - n) * P.sharpen, vec3f(0.0), hi + 0.001); }
    c = mix(c, textureSampleLevel(bloom, smp, uv, 0.0).rgb * 0.2, P.bloom); c *= P.exposure; c *= P.tint.rgb;
    let v = dot(c0 * vec2f(P.aspect * 0.62, 1.0), c0 * vec2f(P.aspect * 0.62, 1.0)); c *= 1.0 - saturate(v * P.vignette);
    c = curve(c); let l = dot(c, vec3f(0.2126, 0.7152, 0.0722)); c = mix(c, vec3f(l), P.desat); c = mix(c, c * vec3f(1.0, 0.25, 0.18) , P.hurt * smoothstep(0.05, 0.5, v));
    // A touch of blue in the shadows against the amber lamps.
    c += vec3f(-0.002, 0.0, 0.006) * (1.0 - l) * (1.0 - l); c = pow(max(c, vec3f(0.0)), vec3f(1.0 / 2.2));
    c += (hash(i.clip.xy + fract(P.time * 13.7) * 311.0) - 0.5) * P.grain * (1.0 - l * 0.6); return vec4f(c * (1.0 - P.fade), 1.0);
}
