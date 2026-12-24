//! Owns the GPU resources and records a frame.

use crate::library::{Buffers, Library, ModelId};
use crate::lights::{self, ATLAS, GpuLight, MAX_LIGHTS, MAX_VIEWS, ShadowPass, ShadowView};
use crate::pipelines::{Layouts, Pipelines, bind};
use crate::targets::{DEPTH, HDR, Targets, texture};
use crate::ui::{self, Fonts, UiVertex};
use crate::{Camera, EnvPoint, Gpu, Particle, ProbeVolume, Puff, Quality, Scene};
use anyhow::Result;
use bytemuck::{Pod, Zeroable};
use glam::{Mat4, UVec4, Vec2, Vec3, Vec4};
use hc_asset::{Class, MaterialRef, Pose};
use std::collections::HashMap;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use web_time::Instant;
use wgpu::*;

const NEAR: f32 = 0.05;
const MAX_INSTANCES: u64 = 24_000;
const MAX_JOINTS: usize = 4096;
const MAX_PARTICLES: usize = 6000;
const MAX_PUFFS: usize = 32;
const MAX_CELLS: usize = 40_000;
const MAX_BOARDS: usize = 48;
const MAX_UI: u64 = 150_000;
const ENV_SIDE: u32 = 128;
const ENV_MIPS: u32 = 7;
const MAX_ENV: u32 = 32;
const FOG: (u32, u32, u32) = (160, 90, 64);
const STAGES: usize = 8;
pub const STAGE_NAMES: [&str; STAGES] =
    ["shadows", "prepass", "occlusion", "reflections", "haze", "scene", "resolve", "post"];

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Frame {
    view_proj: Mat4,
    fp_view_proj: Mat4,
    prev_view_proj: Mat4,
    prev_fp_view_proj: Mat4,
    clean_view_proj: Mat4,
    clean_fp_view_proj: Mat4,
    inv_view_proj: Mat4,
    view: Mat4,
    eye: Vec4,
    size: Vec4,
    jitter: Vec4,
    params: Vec4,
    fog: Vec4,
    fog2: Vec4,
    planet: Vec4,
    planet2: Vec4,
    ring: Vec4,
    ambient: Vec4,
    counts: UVec4,
    flash: Vec4,
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Instance {
    now: [Vec4; 3],
    before: [Vec4; 3],
    data: [u32; 4],
    extra: [f32; 4],
}
pub const INSTANCE_SIZE: u64 = size_of::<Instance>() as u64;

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct GpuVolume {
    min: Vec4,
    max: Vec4,
    dims: Vec4,
    offset: Vec4,
}
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct GpuEnv {
    pos: Vec4,
    min: Vec4,
    max: Vec4,
}
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct GpuBoard {
    m: Mat4,
    grid: Vec4,
    look: Vec4,
    tint: Vec4,
}
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Post {
    exposure: f32,
    bloom: f32,
    vignette: f32,
    grain: f32,
    time: f32,
    fade: f32,
    hurt: f32,
    sharpen: f32,
    tint: Vec4,
    desat: f32,
    warp: f32,
    aspect: f32,
    blur: f32,
}
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct UiUniform {
    view_proj: Mat4,
    screen: Vec4,
}

/// A run of equal primitives in the instance buffer.
#[derive(Clone, Copy)]
struct Batch {
    model: ModelId,
    prim: u32,
    first: u32,
    count: u32,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Stats {
    pub record_ms: f32,
    pub gpu_ms: [f32; STAGES],
    pub draws: u32,
    pub instances: u32,
    pub triangles: u32,
    pub lights: u32,
    pub shadow_views: u32,
}

impl Stats {
    pub fn gpu_total(&self) -> f32 {
        self.gpu_ms.iter().sum()
    }
}

struct Timer {
    set: QuerySet,
    resolve: Buffer,
    slots: Vec<(Buffer, Arc<AtomicBool>, bool)>,
    next: usize,
    period: f32,
}

struct View {
    camera: Camera,
    aspect: f32,
    jitter: Vec2,
    mirror: bool,
}

pub struct Renderer {
    pub gpu: Gpu,
    pub library: Arc<Library>,
    pub quality: Quality,
    pub stats: Stats,
    output: TextureFormat,
    layouts: Layouts,
    pipelines: Pipelines,
    buffers: Buffers,
    rest: Vec<Vec<Mat4>>,
    frame_buf: Buffer,
    light_buf: Buffer,
    cluster_buf: Buffer,
    shadow_buf: Buffer,
    joint_buf: Buffer,
    instance_buf: Buffer,
    volume_buf: Buffer,
    env_buf: Buffer,
    particle_buf: Buffer,
    puff_buf: Buffer,
    board_buf: Buffer,
    cell_buf: Buffer,
    glyph_buf: Buffer,
    post_buf: Buffer,
    ui_buf: Buffer,
    ui_uniforms: [Buffer; 3],
    samplers: [Sampler; 3],
    shadow_atlas: TextureView,
    probe_tex: [TextureView; 3],
    env_tex: Texture,
    env_view: TextureView,
    env_blank: TextureView,
    volume_count: u32,
    env_count: u32,
    fog_tex: [TextureView; 3],
    glyph_tex: Texture,
    own_groups: HashMap<(u32, u32), BindGroup>,
    plain_group: BindGroup,
    frame_groups: Option<[BindGroup; 2]>,
    targets: Option<Targets>,
    frame: u32,
    before: HashMap<u64, (Mat4, Arc<Vec<Mat4>>)>,
    prev: [Mat4; 2],
    prev_jitter: Vec2,
    timer: Option<Timer>,
    glyph_boxes: Vec<[[f32; 4]; 2]>,
}

fn color(view: &TextureView, clear: bool) -> Option<RenderPassColorAttachment<'_>> {
    let load = if clear { LoadOp::Clear(Color::TRANSPARENT) } else { LoadOp::Load };
    Some(RenderPassColorAttachment {
        view,
        depth_slice: None,
        resolve_target: None,
        ops: Operations { load, store: StoreOp::Store },
    })
}
fn depth(view: &TextureView, clear: Option<f32>) -> RenderPassDepthStencilAttachment<'_> {
    let depth_ops = clear.map(|c| Operations { load: LoadOp::Clear(c), store: StoreOp::Store });
    RenderPassDepthStencilAttachment { view, depth_ops, stencil_ops: None }
}
fn whole(b: &Buffer) -> BindingResource<'_> {
    b.as_entire_binding()
}
fn half(v: f32) -> u16 {
    let b = v.to_bits();
    let (s, e, m) = ((b >> 16 & 0x8000) as u16, (b >> 23 & 0xff) as i32 - 112, b >> 13 & 0x3ff);
    if e <= 0 {
        s
    } else if e >= 31 {
        s | 0x7bff
    } else {
        s | (e as u16) << 10 | m as u16
    }
}

impl Renderer {
    pub fn new(
        gpu: Gpu,
        library: Arc<Library>,
        fonts: &mut Fonts,
        assets: &Path,
        quality: Quality,
        output: TextureFormat,
    ) -> Result<Renderer> {
        let d = &gpu.device;
        let layouts = Layouts::new(d);
        let pipelines = Pipelines::new(d, &layouts, output);
        let buffers = Buffers::new(&gpu, &library, assets)?;
        let make = |label, size: u64, usage| {
            d.create_buffer(&BufferDescriptor {
                label: Some(label),
                size: size.next_multiple_of(16),
                usage: usage | BufferUsages::COPY_DST,
                mapped_at_creation: false,
            })
        };
        let (st, un) = (BufferUsages::STORAGE, BufferUsages::UNIFORM);
        let sampler = |mode, aniso, compare| {
            d.create_sampler(&SamplerDescriptor {
                address_mode_u: mode,
                address_mode_v: mode,
                address_mode_w: mode,
                mag_filter: FilterMode::Linear,
                min_filter: FilterMode::Linear,
                mipmap_filter: MipmapFilterMode::Linear,
                anisotropy_clamp: aniso,
                compare,
                ..Default::default()
            })
        };
        let volume = |label, (w, h, z): (u32, u32, u32), usage| {
            d.create_texture(&TextureDescriptor {
                label: Some(label),
                size: Extent3d { width: w, height: h, depth_or_array_layers: z },
                mip_level_count: 1,
                sample_count: 1,
                dimension: TextureDimension::D3,
                format: HDR,
                usage: usage | TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST,
                view_formats: &[],
            })
            .create_view(&Default::default())
        };
        let cube = |layers, mips| {
            d.create_texture(&TextureDescriptor {
                label: Some("room reflections"),
                size: Extent3d { width: ENV_SIDE, height: ENV_SIDE, depth_or_array_layers: layers },
                mip_level_count: mips,
                sample_count: 1,
                dimension: TextureDimension::D2,
                format: HDR,
                usage: TextureUsages::TEXTURE_BINDING | TextureUsages::RENDER_ATTACHMENT,
                view_formats: &[],
            })
        };
        let cubes = |t: &Texture| {
            t.create_view(&TextureViewDescriptor {
                dimension: Some(TextureViewDimension::CubeArray),
                ..Default::default()
            })
        };
        let env_tex = cube(6 * MAX_ENV, ENV_MIPS);
        let glyph_tex = d.create_texture(&TextureDescriptor {
            label: Some("glyphs"),
            size: Extent3d { width: ui::ATLAS, height: ui::ATLAS, depth_or_array_layers: 1 },
            mip_level_count: 1,
            sample_count: 1,
            dimension: TextureDimension::D2,
            format: TextureFormat::R8Unorm,
            usage: TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST,
            view_formats: &[],
        });
        let glyph_boxes: Vec<_> =
            (0..256u32).map(|c| if c > 32 { fonts.tile(char::from(c as u8), 0.62) } else { [[0.0; 4]; 2] }).collect();
        let glyph_buf = make("tile glyphs", 32 * 256, st);
        gpu.queue.write_buffer(&glyph_buf, 0, bytemuck::cast_slice(&glyph_boxes));
        let timer = gpu.timestamps.then(|| Timer {
            set: d.create_query_set(&QuerySetDescriptor {
                label: None,
                ty: QueryType::Timestamp,
                count: 2 * STAGES as u32,
            }),
            resolve: make("timestamps", 256, BufferUsages::QUERY_RESOLVE | BufferUsages::COPY_SRC),
            slots: (0..4)
                .map(|_| {
                    (make("timestamps read", 16 * STAGES as u64, BufferUsages::MAP_READ), Default::default(), false)
                })
                .collect(),
            next: 0,
            period: gpu.queue.get_timestamp_period(),
        });
        let plain_group = bind(d, &layouts.own, &buffers.plain.each_ref().map(BindingResource::TextureView));
        let rest = library.models.iter().map(|m| Pose::rest(m).world).collect();
        let fog_usage = TextureUsages::STORAGE_BINDING;
        Ok(Renderer {
            frame_buf: make("frame", size_of::<Frame>() as u64, un),
            light_buf: make("lights", (size_of::<GpuLight>() * MAX_LIGHTS) as u64, st),
            cluster_buf: make("clusters", (lights::CLUSTERS * (lights::PER_CLUSTER + 1) * 4) as u64, st),
            shadow_buf: make("shadow views", (size_of::<ShadowView>() * MAX_VIEWS) as u64, st),
            joint_buf: make("joints", 64 * MAX_JOINTS as u64, st),
            instance_buf: make("instances", INSTANCE_SIZE * MAX_INSTANCES, BufferUsages::VERTEX),
            volume_buf: make("probe volumes", 64 * 64, st),
            env_buf: make("reflection probes", 48 * MAX_ENV as u64, un),
            particle_buf: make("particles", (size_of::<Particle>() * MAX_PARTICLES) as u64, st),
            puff_buf: make("puffs", (size_of::<Puff>() * MAX_PUFFS) as u64, st),
            board_buf: make("boards", (size_of::<GpuBoard>() * MAX_BOARDS) as u64, st),
            cell_buf: make("tiles", 16 * MAX_CELLS as u64, st),
            glyph_buf,
            post_buf: make("post", size_of::<Post>() as u64, un),
            ui_buf: make("ui", size_of::<UiVertex>() as u64 * MAX_UI, BufferUsages::VERTEX),
            ui_uniforms: [0; 3].map(|_| make("ui uniform", 80, un)),
            samplers: [
                sampler(AddressMode::Repeat, 8, None),
                sampler(AddressMode::ClampToEdge, 1, None),
                sampler(AddressMode::ClampToEdge, 1, Some(CompareFunction::LessEqual)),
            ],
            shadow_atlas: texture(&gpu, "shadow atlas", (ATLAS, ATLAS), DEPTH, TextureUsages::empty()),
            probe_tex: [0; 3].map(|_| volume("probes", (1, 1, 1), TextureUsages::empty())),
            env_view: cubes(&env_tex),
            env_blank: cubes(&cube(6, 1)),
            env_tex,
            volume_count: 0,
            env_count: 0,
            fog_tex: [0; 3].map(|_| volume("haze", FOG, fog_usage)),
            glyph_tex,
            own_groups: HashMap::new(),
            plain_group,
            frame_groups: None,
            targets: None,
            frame: 0,
            before: HashMap::new(),
            prev: [Mat4::IDENTITY; 2],
            prev_jitter: Vec2::ZERO,
            timer,
            glyph_boxes,
            stats: Stats::default(),
            rest,
            buffers,
            pipelines,
            layouts,
            output,
            quality,
            library,
            gpu,
        })
    }

    pub fn output_format(&self) -> TextureFormat {
        self.output
    }

    /// Install a level's baked light. Smaller volumes win where they overlap.
    pub fn set_volumes(&mut self, volumes: &[ProbeVolume]) {
        let mut order: Vec<&ProbeVolume> = volumes.iter().take(64).collect();
        let size = |v: &ProbeVolume| (v.max - v.min).element_product();
        order.sort_by(|a, b| size(a).total_cmp(&size(b)));
        let w = order.iter().map(|v| v.dims[0]).max().unwrap_or(1);
        let h = order.iter().map(|v| v.dims[1]).max().unwrap_or(1);
        let z: u32 = order.iter().map(|v| v.dims[2]).sum::<u32>().max(1);
        let mut data = vec![vec![0u16; (w * h * z * 4) as usize]; 3];
        let mut at = 0;
        let mut out = Vec::new();
        for v in &order {
            let [nx, ny, nz] = v.dims;
            for k in 0..nz {
                for j in 0..ny {
                    for i in 0..nx {
                        let p = &v.data[((k * ny + j) * nx + i) as usize];
                        let to = (((at + k) * h + j) * w + i) as usize * 4;
                        for c in 0..3 {
                            for q in 0..4 {
                                data[c][to + q] = half(p[c][q]);
                            }
                        }
                    }
                }
            }
            out.push(GpuVolume {
                min: v.min.extend(0.0),
                max: v.max.extend(0.0),
                dims: Vec4::new(nx as f32, ny as f32, nz as f32, v.scale),
                offset: Vec4::new(0.0, 0.0, at as f32, 0.0),
            });
            at += nz;
        }
        let extent = Extent3d { width: w, height: h, depth_or_array_layers: z };
        for (c, d) in data.iter().enumerate() {
            let t = self.gpu.device.create_texture(&TextureDescriptor {
                label: Some("probes"),
                size: extent,
                mip_level_count: 1,
                sample_count: 1,
                dimension: TextureDimension::D3,
                format: HDR,
                usage: TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST,
                view_formats: &[],
            });
            let layout = TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(w * 8), rows_per_image: Some(h) };
            self.gpu.queue.write_texture(t.as_image_copy(), bytemuck::cast_slice(d), layout, extent);
            self.probe_tex[c] = t.create_view(&Default::default());
        }
        if !out.is_empty() {
            self.gpu.queue.write_buffer(&self.volume_buf, 0, bytemuck::cast_slice(&out));
        }
        self.volume_count = out.len() as u32;
        self.frame_groups = None;
    }

    /// Photograph each room from its probe point, for reflections. `scene` holds the level with its lamps lit.
    pub fn capture_rooms(&mut self, scene: &Scene, points: &[EnvPoint]) {
        self.env_count = 0;
        let points = &points[..points.len().min(MAX_ENV as usize)];
        let (keep, quality) = (self.targets.take(), self.quality);
        self.quality = Quality { reflections: false, occlusion: false, haze: false, contact: false, ..quality };
        let small = Targets::new(&self.gpu, (ENV_SIDE, ENV_SIDE));
        let flip = Vec3::new(1.0, 1.0, -1.0);
        for (i, p) in points.iter().enumerate() {
            let faces = [
                (Vec3::X, Vec3::Y),
                (Vec3::NEG_X, Vec3::Y),
                (Vec3::Y, Vec3::NEG_Z),
                (Vec3::NEG_Y, Vec3::Z),
                (Vec3::Z, Vec3::Y),
                (Vec3::NEG_Z, Vec3::Y),
            ];
            for (f, (dir, up)) in faces.into_iter().enumerate() {
                let camera = Camera {
                    eye: p.pos,
                    forward: dir * flip,
                    up: up * flip,
                    fov: std::f32::consts::FRAC_PI_2,
                    fp_fov: 1.0,
                };
                let view = View { camera, aspect: 1.0, jitter: Vec2::ZERO, mirror: false };
                let mut enc = self.gpu.device.create_command_encoder(&Default::default());
                self.record_world(scene, &view, &small, &mut enc, true);
                self.gpu.queue.submit([enc.finish()]);
                let mut enc = self.gpu.device.create_command_encoder(&Default::default());
                let mut from = small.hdr.clone();
                for mip in 0..ENV_MIPS {
                    let to = self.env_tex.create_view(&TextureViewDescriptor {
                        dimension: Some(TextureViewDimension::D2),
                        base_mip_level: mip,
                        mip_level_count: Some(1),
                        base_array_layer: (i * 6 + f) as u32,
                        array_layer_count: Some(1),
                        ..Default::default()
                    });
                    let group = self.screen_group(&small, &from, &from);
                    self.screen_pass(&mut enc, "room mip", &self.pipelines.down, &group, &to, true, 1, None);
                    from = to;
                }
                self.gpu.queue.submit([enc.finish()]);
            }
            self.gpu.device.poll(PollType::Poll).ok();
        }
        let list: Vec<GpuEnv> = points
            .iter()
            .map(|p| GpuEnv { pos: p.pos.extend(1.0), min: p.min.extend(0.0), max: p.max.extend(0.0) })
            .collect();
        if !list.is_empty() {
            self.gpu.queue.write_buffer(&self.env_buf, 0, bytemuck::cast_slice(&list));
        }
        self.env_count = points.len() as u32;
        (self.targets, self.quality) = (keep, quality);
        self.frame = 0;
    }

    fn screen_group(&self, t: &Targets, a: &TextureView, b: &TextureView) -> BindGroup {
        let v = [&t.depth, &t.normal, &t.velocity, a, b].map(BindingResource::TextureView);
        bind(&self.gpu.device, &self.layouts.screen, &v)
    }

    #[allow(clippy::too_many_arguments)]
    fn screen_pass(
        &self,
        enc: &mut CommandEncoder,
        label: &str,
        p: &RenderPipeline,
        group: &BindGroup,
        to: &TextureView,
        clear: bool,
        frame: usize,
        stamp: Option<RenderPassTimestampWrites<'_>>,
    ) {
        let mut pass = enc.begin_render_pass(&RenderPassDescriptor {
            label: Some(label),
            color_attachments: &[color(to, clear)],
            timestamp_writes: stamp,
            ..Default::default()
        });
        pass.set_pipeline(p);
        pass.set_bind_group(0, &self.frame_groups.as_ref().expect("made in record_world")[frame], &[]);
        pass.set_bind_group(1, group, &[]);
        pass.draw(0..3, 0..1);
    }

    fn stamp(&self, on: bool, begin: Option<usize>, end: Option<usize>) -> Option<RenderPassTimestampWrites<'_>> {
        let t = self.timer.as_ref().filter(|_| on)?;
        Some(RenderPassTimestampWrites {
            query_set: &t.set,
            beginning_of_pass_write_index: begin.map(|i| i as u32 * 2),
            end_of_pass_write_index: end.map(|i| i as u32 * 2 + 1),
        })
    }

    /// Draw `scene` into `out`.
    pub fn render(&mut self, scene: &Scene, fonts: &mut Fonts, out: &TextureView, size: (u32, u32)) {
        let started = Instant::now();
        let k = self.quality.scale.clamp(0.4, 1.5);
        let inner = (((size.0 as f32 * k) as u32).max(16), ((size.1 as f32 * k) as u32).max(16));
        if self.targets.as_ref().is_none_or(|t| t.size != inner) {
            self.targets = Some(Targets::new(&self.gpu, inner));
            self.frame = 0;
        }
        if scene.cut {
            self.frame = 0;
        }
        if fonts.dirty {
            self.gpu.write(&self.glyph_tex, 0, 0, (ui::ATLAS, ui::ATLAS), &fonts.pixels);
            fonts.dirty = false;
        }
        let t = self.targets.take().expect("made above");
        let halton = |mut i: u32, b: u32| {
            let (mut f, mut r) = (1.0, 0.0);
            while i > 0 {
                f /= b as f32;
                r += f * (i % b) as f32;
                i /= b;
            }
            r
        };
        let n = self.frame % 8 + 1;
        let jitter = Vec2::new(halton(n, 2) - 0.5, halton(n, 3) - 0.5) / Vec2::new(inner.0 as f32, inner.1 as f32);
        let view = View { camera: scene.camera, aspect: inner.0 as f32 / inner.1 as f32, jitter, mirror: false };
        let mut enc = self.gpu.device.create_command_encoder(&Default::default());
        self.record_world(scene, &view, &t, &mut enc, false);
        let (now, old) = ((self.frame % 2) as usize, (self.frame as usize + 1) % 2);
        let g = self.screen_group(&t, &t.hdr, &t.history[old]);
        self.screen_pass(
            &mut enc,
            "resolve",
            &self.pipelines.taa,
            &g,
            &t.history[now],
            true,
            0,
            self.stamp(true, Some(6), Some(6)),
        );
        self.record_post(scene, &t, now, &mut enc, out, size);
        if let Some(q) = &mut self.timer {
            enc.resolve_query_set(&q.set, 0..2 * STAGES as u32, &q.resolve, 0);
            let s = &mut q.slots[q.next];
            if !s.2 {
                enc.copy_buffer_to_buffer(&q.resolve, 0, &s.0, 0, 16 * STAGES as u64);
            }
        }
        self.gpu.queue.submit([enc.finish()]);
        self.read_timer();
        self.targets = Some(t);
        self.frame += 1;
        self.stats.record_ms = started.elapsed().as_secs_f32() * 1000.0;
    }

    fn read_timer(&mut self) {
        let Some(q) = &mut self.timer else { return };
        let s = &mut q.slots[q.next];
        if !s.2 {
            let flag = s.1.clone();
            s.0.slice(..).map_async(MapMode::Read, move |r| flag.store(r.is_ok(), Ordering::Release));
            s.2 = true;
        }
        q.next = (q.next + 1) % q.slots.len();
        self.gpu.device.poll(PollType::Poll).ok();
        for s in &mut q.slots {
            if s.2 && s.1.swap(false, Ordering::Acquire) {
                if let Ok(d) = s.0.slice(..).get_mapped_range() {
                    let v: &[u64] = bytemuck::cast_slice(&d);
                    for i in 0..STAGES {
                        self.stats.gpu_ms[i] = v[i * 2 + 1].saturating_sub(v[i * 2]) as f32 * q.period * 1e-6;
                    }
                }
                s.0.unmap();
                s.2 = false;
            }
        }
    }

    /// Everything up to the lit HDR picture in `t.hdr`.
    fn record_world(&mut self, scene: &Scene, view: &View, t: &Targets, enc: &mut CommandEncoder, probe: bool) {
        let c = &view.camera;
        let look = &scene.look;
        let v = c.view();
        let proj = |fov| glam::camera::rh::proj::directx::perspective_infinite_reverse(fov, view.aspect, NEAR);
        let (clean, clean_fp) = (proj(c.fov) * v, proj(c.fp_fov) * v);
        let shift = Mat4::from_translation(Vec3::new(view.jitter.x * 2.0, view.jitter.y * 2.0, 0.0));
        let (jit, jit_fp) = (shift * clean, shift * clean_fp);
        if self.frame == 0 && !probe {
            self.prev = [clean, clean_fp];
        }
        let q = self.quality;
        let (lights, shadows) =
            lights::prepare(&scene.lights, c.eye, c.forward, if probe { 6 } else { q.shadow_lamps });
        let mut clusters = Vec::new();
        lights::cluster(&lights, v, c.fov, view.aspect, &mut clusters);
        let flags = q.reflections as u32 | (q.occlusion as u32) << 1 | (q.haze as u32) << 2 | (q.contact as u32) << 3;
        let frame = Frame {
            view_proj: jit,
            fp_view_proj: jit_fp,
            prev_view_proj: self.prev[0],
            prev_fp_view_proj: self.prev[1],
            clean_view_proj: clean,
            clean_fp_view_proj: clean_fp,
            inv_view_proj: jit.inverse(),
            view: v,
            eye: c.eye.extend(scene.time),
            size: Vec4::new(t.size.0 as f32, t.size.1 as f32, 1.0 / t.size.0 as f32, 1.0 / t.size.1 as f32),
            jitter: Vec4::new(view.jitter.x, view.jitter.y, self.prev_jitter.x, self.prev_jitter.y),
            params: Vec4::new(NEAR, look.exposure, look.wet, self.frame as f32),
            fog: Vec3::from(look.fog_color).extend(look.fog),
            fog2: Vec4::new(look.fog_height, look.fog_floor, look.fog_far, 0.35),
            planet: Vec3::from(look.planet_dir).normalize_or(Vec3::NEG_Z).extend(look.planet_size),
            planet2: Vec3::from(look.sun_dir).normalize_or(Vec3::Y).extend(look.sun),
            ring: Vec4::from(look.ring),
            ambient: Vec3::from(look.ambient).extend(look.bounce),
            counts: UVec4::new(lights.len() as u32, self.volume_count, if probe { 0 } else { self.env_count }, flags),
            flash: Vec4::new(view.mirror as u32 as f32, 0.0, 0.0, 0.0),
        };
        let queue = self.gpu.queue.clone();
        let w = |b: &Buffer, d: &[u8]| {
            if !d.is_empty() {
                queue.write_buffer(b, 0, d);
            }
        };
        w(&self.frame_buf, bytemuck::bytes_of(&frame));
        w(&self.light_buf, bytemuck::cast_slice(&lights));
        w(&self.cluster_buf, bytemuck::cast_slice(&clusters));
        w(&self.shadow_buf, bytemuck::cast_slice(&shadows.iter().map(|s| s.view).collect::<Vec<_>>()));
        w(&self.particle_buf, bytemuck::cast_slice(&scene.particles[..scene.particles.len().min(MAX_PARTICLES)]));
        let mut puffs = vec![Puff { pos: Vec3::ZERO, radius: 1.0, amount: 0.0, pad: [0.0; 3] }; MAX_PUFFS];
        let np = scene.puffs.len().min(MAX_PUFFS);
        puffs[..np].copy_from_slice(&scene.puffs[..np]);
        w(&self.puff_buf, bytemuck::cast_slice(&puffs));
        let (mut boards, mut cells) = (Vec::new(), Vec::new());
        for b in scene.boards.iter().take(MAX_BOARDS) {
            if cells.len() + b.flaps.len() > MAX_CELLS || b.flaps.len() != (b.columns * b.rows) as usize {
                continue;
            }
            boards.push(GpuBoard {
                m: b.transform,
                grid: Vec4::new(b.columns as f32, b.rows as f32, b.tile.0, b.tile.1),
                look: Vec4::new(cells.len() as f32, b.gap, b.glow, b.letters as u32 as f32),
                tint: b.tint.extend(1.0),
            });
            cells.extend_from_slice(&b.flaps);
        }
        w(&self.board_buf, bytemuck::cast_slice(&boards));
        w(&self.cell_buf, bytemuck::cast_slice(&cells));
        let lists = self.gather(scene, c, view.aspect, &shadows, probe);
        if self.frame_groups.is_none() {
            self.frame_groups = Some([&self.env_view, &self.env_blank].map(|env| {
                use BindingResource::{Sampler as S, TextureView as T};
                let b = whole;
                let list = [
                    b(&self.frame_buf),
                    b(&self.buffers.materials),
                    b(&self.light_buf),
                    b(&self.cluster_buf),
                    b(&self.shadow_buf),
                    b(&self.joint_buf),
                    S(&self.samplers[0]),
                    S(&self.samplers[1]),
                    S(&self.samplers[2]),
                    T(&self.buffers.color),
                    T(&self.buffers.normal),
                    T(&self.shadow_atlas),
                    T(&self.probe_tex[0]),
                    T(&self.probe_tex[1]),
                    T(&self.probe_tex[2]),
                    b(&self.volume_buf),
                    T(env),
                    b(&self.env_buf),
                    T(&self.buffers.planet),
                    T(&self.buffers.stars),
                ];
                bind(&self.gpu.device, &self.layouts.frame, &list)
            }));
        }
        let which = usize::from(probe);
        let frame_group = self.frame_groups.as_ref().expect("made above")[which].clone();
        // The shadow pass writes the atlas, so it needs a frame group without it.
        let shadow_group = self.shadow_frame_group();
        let d = &self.gpu.device;
        let time = !probe;
        {
            let mut pass = enc.begin_render_pass(&RenderPassDescriptor {
                label: Some("shadows"),
                depth_stencil_attachment: Some(depth(&self.shadow_atlas, Some(1.0))),
                timestamp_writes: self.stamp(time, Some(0), Some(0)),
                ..Default::default()
            });
            pass.set_bind_group(0, &shadow_group, &[]);
            pass.set_pipeline(&self.pipelines.shadow);
            self.set_mesh(&mut pass);
            for (s, l) in shadows.iter().zip(&lists.shadows) {
                let (x, y, n) = s.tile;
                pass.set_viewport(x as f32, y as f32, n as f32, n as f32, 0.0, 1.0);
                pass.set_scissor_rect(x, y, n, n);
                self.draw(&mut pass, l);
            }
        }
        let flap_group = {
            let glyphs = self.glyph_tex.create_view(&Default::default());
            let list = [
                self.board_buf.as_entire_binding(),
                self.cell_buf.as_entire_binding(),
                self.glyph_buf.as_entire_binding(),
                BindingResource::TextureView(&glyphs),
            ];
            bind(d, &self.layouts.flap, &list)
        };
        let blank = &self.buffers.plain[0];
        let [fog_a, fog_b, fog_sum] = &self.fog_tex;
        let pass_group = |ao: &TextureView, ssr: &TextureView, dep: &TextureView, fog: &TextureView| {
            bind(d, &self.layouts.passes, &[dep, ao, ssr, fog].map(BindingResource::TextureView))
        };
        // The prepass writes the depth buffer, so its flap pipeline gets the shadow atlas in that slot.
        let pre_group = pass_group(blank, blank, &self.shadow_atlas, fog_sum);
        let flaps = |pass: &mut RenderPass<'_>| {
            pass.set_bind_group(1, &flap_group, &[]);
            for (i, b) in boards.iter().enumerate() {
                let first = (i as u32) << 20;
                pass.draw(0..18, first..first + (b.grid.x * b.grid.y) as u32);
            }
        };
        {
            let mut pass = enc.begin_render_pass(&RenderPassDescriptor {
                label: Some("prepass"),
                color_attachments: &[color(&t.normal, true), color(&t.velocity, true)],
                depth_stencil_attachment: Some(depth(&t.depth, Some(0.0))),
                timestamp_writes: self.stamp(time, Some(1), Some(1)),
                ..Default::default()
            });
            pass.set_bind_group(0, &frame_group, &[]);
            pass.set_pipeline(&self.pipelines.pre);
            self.set_mesh(&mut pass);
            self.draw(&mut pass, &lists.solid);
            pass.set_pipeline(&self.pipelines.flap_pre);
            pass.set_bind_group(2, &pre_group, &[]);
            flaps(&mut pass);
        }
        let old = &t.history[(self.frame as usize + 1) % 2];
        let p = &self.pipelines;
        if q.occlusion {
            let g = self.screen_group(t, blank, blank);
            self.screen_pass(enc, "ao", &p.ao, &g, &t.ao[0], true, which, self.stamp(time, Some(2), None));
            let g = self.screen_group(t, &t.ao[0], blank);
            self.screen_pass(enc, "ao blur", &p.ao_blur, &g, &t.ao[1], true, which, self.stamp(time, None, Some(2)));
        }
        if q.reflections {
            let g = self.screen_group(t, old, blank);
            self.screen_pass(enc, "ssr", &p.ssr, &g, &t.ssr[0], true, which, self.stamp(time, Some(3), None));
            let g = self.screen_group(t, &t.ssr[0], blank);
            self.screen_pass(enc, "ssr blur", &p.ssr_blur, &g, &t.ssr[1], true, which, self.stamp(time, None, Some(3)));
        }
        if q.haze || probe {
            let (now, was) = if self.frame % 2 == 0 { (fog_a, fog_b) } else { (fog_b, fog_a) };
            let g = |out: &TextureView, a: &TextureView, b: &TextureView| {
                let v = [
                    BindingResource::TextureView(out),
                    BindingResource::TextureView(a),
                    BindingResource::TextureView(b),
                    self.puff_buf.as_entire_binding(),
                ];
                bind(d, &self.layouts.fog, &v)
            };
            // Two groups that name a texture both as output and input would clash, so the unused slots take the other one.
            let (inject, integrate) = (g(now, was, was), g(fog_sum, now, now));
            let stamp = self.timer.as_ref().filter(|_| time).map(|t| ComputePassTimestampWrites {
                query_set: &t.set,
                beginning_of_pass_write_index: Some(8),
                end_of_pass_write_index: Some(9),
            });
            let mut pass =
                enc.begin_compute_pass(&ComputePassDescriptor { label: Some("haze"), timestamp_writes: stamp });
            pass.set_bind_group(0, &frame_group, &[]);
            pass.set_pipeline(&p.fog_inject);
            pass.set_bind_group(1, &inject, &[]);
            pass.dispatch_workgroups(FOG.0 / 4, FOG.1.div_ceil(4), FOG.2 / 4);
            pass.set_pipeline(&p.fog_integrate);
            pass.set_bind_group(1, &integrate, &[]);
            pass.dispatch_workgroups(FOG.0 / 8, FOG.1.div_ceil(8), 1);
        }
        let ao = if q.occlusion { &t.ao[1] } else { blank };
        let ssr = if q.reflections { &t.ssr[1] } else { blank };
        let scene_group = pass_group(ao, ssr, &t.depth, fog_sum);
        let sky_group = self.screen_group(t, blank, blank);
        let part_group = bind(
            d,
            &self.layouts.particles,
            &[self.particle_buf.as_entire_binding(), BindingResource::TextureView(&t.depth)],
        );
        let (wu, fu, su) = (&scene.world_ui.v, &scene.fp_ui.v, &scene.ui.v);
        let mut all = Vec::with_capacity(wu.len() + fu.len() + su.len());
        all.extend_from_slice(wu);
        all.extend_from_slice(fu);
        all.extend_from_slice(su);
        all.truncate(MAX_UI as usize);
        if !probe {
            w(&self.ui_buf, bytemuck::cast_slice(&all));
            let halve = Mat4::from_cols(Vec4::X, Vec4::Y, Vec4::new(0.0, 0.0, 0.5, 0.0), Vec4::W);
            let near = Mat4::from_cols(Vec4::X, Vec4::Y, Vec4::new(0.0, 0.0, 0.5, 0.0), Vec4::new(0.0, 0.0, 0.5, 1.0));
            let u = |m, gain| UiUniform { view_proj: m, screen: Vec4::new(0.0, 0.0, gain, 0.0) };
            w(&self.ui_uniforms[0], bytemuck::bytes_of(&u(halve * jit, scene.world_ui.gain)));
            w(&self.ui_uniforms[1], bytemuck::bytes_of(&u(near * jit_fp, scene.fp_ui.gain)));
        }
        {
            let mut pass = enc.begin_render_pass(&RenderPassDescriptor {
                label: Some("scene"),
                color_attachments: &[color(&t.hdr, true)],
                depth_stencil_attachment: Some(depth(&t.depth, None)),
                timestamp_writes: self.stamp(time, Some(5), Some(5)),
                ..Default::default()
            });
            pass.set_bind_group(0, &frame_group, &[]);
            pass.set_bind_group(2, &scene_group, &[]);
            pass.set_pipeline(&p.solid);
            self.set_mesh(&mut pass);
            self.draw(&mut pass, &lists.solid);
            pass.set_pipeline(&p.flap);
            flaps(&mut pass);
            pass.set_pipeline(&p.sky);
            pass.set_bind_group(1, &sky_group, &[]);
            pass.draw(0..3, 0..1);
            if !probe {
                self.world_ui(&mut pass, 0, 0..wu.len() as u32);
                pass.set_bind_group(0, &frame_group, &[]);
            }
            pass.set_bind_group(2, &scene_group, &[]);
            pass.set_pipeline(&p.glass);
            self.set_mesh(&mut pass);
            self.draw(&mut pass, &lists.glass);
            if !scene.particles.is_empty() && !probe {
                pass.set_pipeline(&p.particles);
                pass.set_bind_group(1, &part_group, &[]);
                pass.draw(0..6, 0..scene.particles.len().min(MAX_PARTICLES) as u32);
            }
            if !probe {
                self.world_ui(&mut pass, 1, wu.len() as u32..(wu.len() + fu.len()) as u32);
            }
        }
        self.stats.lights = lights.len() as u32;
        self.stats.shadow_views = shadows.len() as u32;
        if !probe {
            self.prev = [clean, clean_fp];
            self.prev_jitter = view.jitter;
        }
    }

    fn shadow_frame_group(&self) -> BindGroup {
        use BindingResource::{Sampler as S, TextureView as T};
        let b = whole;
        let any_depth = texture(&self.gpu, "unused depth", (1, 1), DEPTH, TextureUsages::empty());
        let list = [
            b(&self.frame_buf),
            b(&self.buffers.materials),
            b(&self.light_buf),
            b(&self.cluster_buf),
            b(&self.shadow_buf),
            b(&self.joint_buf),
            S(&self.samplers[0]),
            S(&self.samplers[1]),
            S(&self.samplers[2]),
            T(&self.buffers.color),
            T(&self.buffers.normal),
            T(&any_depth),
            T(&self.probe_tex[0]),
            T(&self.probe_tex[1]),
            T(&self.probe_tex[2]),
            b(&self.volume_buf),
            T(&self.env_blank),
            b(&self.env_buf),
            T(&self.buffers.planet),
            T(&self.buffers.stars),
        ];
        bind(&self.gpu.device, &self.layouts.frame, &list)
    }

    fn set_mesh(&self, pass: &mut RenderPass<'_>) {
        pass.set_vertex_buffer(0, self.buffers.vertices.slice(..));
        pass.set_vertex_buffer(1, self.instance_buf.slice(..));
        pass.set_index_buffer(self.buffers.indices.slice(..), IndexFormat::Uint32);
    }

    fn draw(&self, pass: &mut RenderPass<'_>, list: &[Batch]) {
        let mut bound = None;
        for b in list {
            let p = &self.library.models[b.model.0 as usize].primitives[b.prim as usize];
            let own = if let MaterialRef::Own(k) = p.material { Some((b.model.0, k)) } else { None };
            if bound != Some(own) {
                pass.set_bind_group(1, own.and_then(|k| self.own_groups.get(&k)).unwrap_or(&self.plain_group), &[]);
                bound = Some(own);
            }
            let (first, base) = self.buffers.ranges[b.model.0 as usize];
            let i = first + p.first_index;
            pass.draw_indexed(i..i + p.index_count, base, b.first..b.first + b.count);
        }
    }

    fn world_ui(&self, pass: &mut RenderPass<'_>, which: usize, range: std::ops::Range<u32>) {
        if range.is_empty() {
            return;
        }
        let g = self.ui_group(which);
        pass.set_pipeline(&self.pipelines.ui_world);
        pass.set_bind_group(0, &g, &[]);
        pass.set_vertex_buffer(0, self.ui_buf.slice(..));
        pass.draw(range, 0..1);
    }

    fn ui_group(&self, which: usize) -> BindGroup {
        let v = self.glyph_tex.create_view(&Default::default());
        let list = [
            self.ui_uniforms[which].as_entire_binding(),
            BindingResource::TextureView(&v),
            BindingResource::Sampler(&self.samplers[1]),
        ];
        bind(&self.gpu.device, &self.layouts.ui, &list)
    }

    fn record_post(
        &self,
        scene: &Scene,
        t: &Targets,
        now: usize,
        enc: &mut CommandEncoder,
        out: &TextureView,
        size: (u32, u32),
    ) {
        let p = &self.pipelines;
        let mut from = &t.history[now];
        for (i, b) in t.bloom.iter().enumerate() {
            let g = self.screen_group(t, from, from);
            let s = if i == 0 { self.stamp(true, Some(7), None) } else { None };
            self.screen_pass(enc, "bloom down", &p.down, &g, b, true, 0, s);
            from = b;
        }
        for i in (1..t.bloom.len()).rev() {
            let g = self.screen_group(t, &t.bloom[i], &t.bloom[i]);
            self.screen_pass(enc, "bloom up", &p.up, &g, &t.bloom[i - 1], false, 0, None);
        }
        let l = &scene.look;
        let post = Post {
            exposure: l.exposure,
            bloom: l.bloom,
            vignette: l.vignette,
            grain: l.grain,
            time: scene.time,
            fade: scene.fade,
            hurt: scene.hurt,
            sharpen: 0.32,
            tint: Vec3::from(l.tint).extend(1.0),
            desat: l.desaturate,
            warp: scene.warp,
            aspect: size.0 as f32 / size.1 as f32,
            blur: scene.blur,
        };
        self.gpu.queue.write_buffer(&self.post_buf, 0, bytemuck::bytes_of(&post));
        let u = UiUniform {
            view_proj: Mat4::IDENTITY,
            screen: Vec4::new(2.0 / size.0 as f32, 2.0 / size.1 as f32, 1.0, 0.0),
        };
        self.gpu.queue.write_buffer(&self.ui_uniforms[2], 0, bytemuck::bytes_of(&u));
        let list = [
            self.post_buf.as_entire_binding(),
            BindingResource::TextureView(&t.history[now]),
            BindingResource::TextureView(t.bloom.first().unwrap_or(&t.hdr)),
            BindingResource::Sampler(&self.samplers[1]),
        ];
        let g = bind(&self.gpu.device, &self.layouts.post, &list);
        let ug = self.ui_group(2);
        let mut pass = enc.begin_render_pass(&RenderPassDescriptor {
            label: Some("post"),
            color_attachments: &[color(out, true)],
            timestamp_writes: self.stamp(true, None, Some(7)),
            ..Default::default()
        });
        pass.set_pipeline(&p.post);
        pass.set_bind_group(0, &g, &[]);
        pass.draw(0..3, 0..1);
        let first = (scene.world_ui.v.len() + scene.fp_ui.v.len()) as u32;
        let last = (first + scene.ui.v.len() as u32).min(MAX_UI as u32);
        if last > first {
            pass.set_pipeline(&p.ui);
            pass.set_bind_group(0, &ug, &[]);
            pass.set_vertex_buffer(0, self.ui_buf.slice(..));
            pass.draw(first..last, 0..1);
        }
    }

    /// Cull, pose and sort everything into instance runs.
    fn gather(&mut self, scene: &Scene, cam: &Camera, aspect: f32, shadows: &[ShadowPass], probe: bool) -> Lists {
        struct Item {
            key: u64,
            depth: f32,
            inst: Instance,
        }
        let lib = self.library.clone();
        let mut joints: Vec<Mat4> = Vec::new();
        let (mut solid, mut glass) = (Vec::<Item>::new(), Vec::<Item>::new());
        let mut cast: Vec<Vec<Item>> = shadows.iter().map(|_| Vec::new()).collect();
        let mut after = HashMap::new();
        let (fwd, right) = (cam.forward.normalize(), cam.forward.cross(cam.up).normalize());
        let up = right.cross(fwd);
        let (ty, tx) = ((cam.fov * 0.5).tan(), (cam.fov * 0.5).tan() * aspect);
        let (sy, sx) = ((1.0 + ty * ty).sqrt(), (1.0 + tx * tx).sqrt());
        let seen = |c: Vec3, r: f32| {
            let d = c - cam.eye;
            let z = d.dot(fwd);
            z > -r && d.dot(right).abs() < z * tx + r * sx && d.dot(up).abs() < z * ty + r * sy
        };
        for dr in &scene.draws {
            if probe && dr.first_person {
                continue;
            }
            let m = &lib.models[dr.model.0 as usize];
            let rest = &self.rest[dr.model.0 as usize];
            let nodes: &[Mat4] = dr.nodes.as_ref().map_or(rest, |n| n.as_slice());
            let (old_t, old_n) = match self.before.get(&dr.key) {
                Some((t, n)) if dr.key != 0 && n.len() == nodes.len() => (*t, Some(n.clone())),
                _ => (dr.transform, None),
            };
            let old_nodes: &[Mat4] = old_n.as_ref().map_or(nodes, |n| n.as_slice());
            if dr.key != 0 && !probe {
                after.insert(dr.key, (dr.transform, dr.nodes.clone().unwrap_or_else(|| Arc::new(rest.clone()))));
            }
            let mut skin = (0u32, 0u32);
            let scale = dr.transform.x_axis.truncate().length();
            for (pi, p) in m.primitives.iter().enumerate() {
                if dr.hidden != 0 && hidden(m, p.node, dr.hidden) {
                    continue;
                }
                let (now, old) = if p.skinned {
                    (dr.transform, old_t)
                } else {
                    (dr.transform * nodes[p.node], old_t * old_nodes[p.node])
                };
                let (center, radius) = if p.skinned {
                    (dr.transform.transform_point3((m.min + m.max) * 0.5), (m.max - m.min).length() * 0.65 * scale)
                } else {
                    let k = now
                        .x_axis
                        .truncate()
                        .length()
                        .max(now.y_axis.truncate().length())
                        .max(now.z_axis.truncate().length());
                    (now.transform_point3((p.min + p.max) * 0.5), (p.max - p.min).length() * 0.5 * k)
                };
                let (mat, own, cls) = match p.material {
                    MaterialRef::Shared(i) => (i, 0, lib.materials.list[i as usize].cls),
                    MaterialRef::Own(k) => {
                        let id = (dr.model.0, k);
                        if !self.own_groups.contains_key(&id) {
                            let v = self
                                .buffers
                                .own_views(dr.model, p.material)
                                .each_ref()
                                .map(BindingResource::TextureView);
                            self.own_groups.insert(id, bind(&self.gpu.device, &self.layouts.own, &v));
                        }
                        (lib.materials.index("skin").unwrap_or(0), 2, Class::Skin)
                    }
                };
                let visible = dr.first_person || seen(center, radius);
                let casts = dr.shadow && !dr.first_person && cls != Class::Glass && cls != Class::Emissive;
                let near: Vec<usize> = if casts {
                    (0..shadows.len()).filter(|&s| lights(&shadows[s], center, radius)).collect()
                } else {
                    vec![]
                };
                if !visible && near.is_empty() {
                    continue;
                }
                if p.skinned && skin.0 == 0 {
                    if joints.len() + m.joints.len() * 2 > MAX_JOINTS {
                        continue;
                    }
                    skin.0 = joints.len() as u32 + 1;
                    joints.extend(m.joints.iter().map(|j| nodes[j.node] * j.inverse_bind));
                    skin.1 = joints.len() as u32 + 1;
                    joints.extend(m.joints.iter().map(|j| old_nodes[j.node] * j.inverse_bind));
                }
                let s = if p.skinned { skin } else { (0, 0) };
                let rows = |m: Mat4| [m.row(0), m.row(1), m.row(2)];
                let seed = if dr.key == 0 {
                    (now.w_axis.x * 1.37 + now.w_axis.z * 2.11).fract() * 9.0
                } else {
                    (dr.key % 97) as f32 * 0.31
                };
                let inst = Instance {
                    now: rows(now),
                    before: rows(old),
                    data: [mat, s.0, s.1, dr.first_person as u32 | own],
                    extra: [dr.glow, dr.highlight, 0.0, seed],
                };
                let key = (dr.model.0 as u64) << 20 | pi as u64;
                if visible {
                    let depth = (center - cam.eye).dot(fwd);
                    let to = if cls == Class::Glass { &mut glass } else { &mut solid };
                    to.push(Item { key, depth, inst });
                    self.stats.triangles += p.index_count / 3;
                }
                for s in near {
                    let mut inst = inst;
                    inst.extra[3] = s as f32;
                    cast[s].push(Item { key, depth: 0.0, inst });
                }
            }
        }
        solid.sort_by_key(|i| i.key);
        glass.sort_by(|a, b| b.depth.total_cmp(&a.depth));
        let mut data: Vec<Instance> = Vec::new();
        let mut pack = |items: Vec<Item>| -> Vec<Batch> {
            let mut out: Vec<(u64, Batch)> = Vec::new();
            for i in items {
                if data.len() as u64 >= MAX_INSTANCES {
                    break;
                }
                let at = data.len() as u32;
                data.push(i.inst);
                match out.last_mut() {
                    Some((k, b)) if *k == i.key => b.count += 1,
                    _ => out.push((
                        i.key,
                        Batch {
                            model: ModelId((i.key >> 20) as u32),
                            prim: (i.key & 0xfffff) as u32,
                            first: at,
                            count: 1,
                        },
                    )),
                }
            }
            out.into_iter().map(|o| o.1).collect()
        };
        let lists = Lists {
            solid: pack(solid),
            glass: pack(glass),
            shadows: cast
                .into_iter()
                .map(|mut c| {
                    c.sort_by_key(|i| i.key);
                    pack(c)
                })
                .collect(),
        };
        self.stats.draws =
            (lists.solid.len() + lists.glass.len() + lists.shadows.iter().map(Vec::len).sum::<usize>()) as u32;
        self.stats.instances = data.len() as u32;
        if !data.is_empty() {
            self.gpu.queue.write_buffer(&self.instance_buf, 0, bytemuck::cast_slice(&data));
        }
        if !joints.is_empty() {
            self.gpu.queue.write_buffer(&self.joint_buf, 0, bytemuck::cast_slice(&joints));
        }
        if !probe {
            self.before = after;
        }
        lists
    }

    /// Render `frames` frames of the same scene and return the last as RGBA.
    pub fn picture(&mut self, scene: &Scene, fonts: &mut Fonts, size: (u32, u32), frames: u32) -> Result<Vec<u8>> {
        let tex = self.gpu.device.create_texture(&TextureDescriptor {
            label: Some("picture"),
            size: Extent3d { width: size.0, height: size.1, depth_or_array_layers: 1 },
            mip_level_count: 1,
            sample_count: 1,
            dimension: TextureDimension::D2,
            format: self.output,
            usage: TextureUsages::RENDER_ATTACHMENT | TextureUsages::COPY_SRC,
            view_formats: &[],
        });
        let view = tex.create_view(&Default::default());
        for _ in 0..frames.max(1) {
            self.stats.triangles = 0;
            self.render(scene, fonts, &view, size);
        }
        let mut px = self.gpu.read_texture(&tex)?;
        if matches!(self.output, TextureFormat::Bgra8Unorm | TextureFormat::Bgra8UnormSrgb) {
            px.chunks_exact_mut(4).for_each(|p| p.swap(0, 2));
        }
        Ok(px)
    }

    pub fn has_tile_glyph(&self, c: char) -> bool {
        self.glyph_boxes.get(c as usize).is_some_and(|g| g[1][2] > 0.0)
    }
}

struct Lists {
    solid: Vec<Batch>,
    glass: Vec<Batch>,
    shadows: Vec<Vec<Batch>>,
}

fn hidden(m: &hc_asset::Model, mut node: usize, mask: u64) -> bool {
    loop {
        if node < 64 && mask >> node & 1 == 1 {
            return true;
        }
        match m.nodes[node].parent {
            Some(p) => node = p,
            None => return false,
        }
    }
}

/// Whether a sphere touches the cone of a shadow view.
fn lights(s: &ShadowPass, c: Vec3, r: f32) -> bool {
    let d = c - s.center;
    let l = d.length();
    if l > s.range + r {
        return false;
    }
    if l <= r {
        return true;
    }
    let half = s.cone.clamp(-1.0, 1.0).acos() * if s.cone > 0.56 && s.cone < 0.58 { 1.0 } else { 1.42 };
    let spread = (r / l).clamp(0.0, 1.0).asin();
    d.dot(s.dir) / l >= (half + spread).min(3.1).cos()
}
