use crate::targets::{DEPTH, HDR, VELOCITY};
use hc_asset::Vertex;
use wgpu::*;

pub struct Layouts {
    pub frame: BindGroupLayout,
    pub own: BindGroupLayout,
    pub passes: BindGroupLayout,
    pub flap: BindGroupLayout,
    pub screen: BindGroupLayout,
    pub fog: BindGroupLayout,
    pub particles: BindGroupLayout,
    pub post: BindGroupLayout,
    pub ui: BindGroupLayout,
}

pub struct Pipelines {
    pub shadow: RenderPipeline,
    pub pre: RenderPipeline,
    pub solid: RenderPipeline,
    pub glass: RenderPipeline,
    pub flap_pre: RenderPipeline,
    pub flap: RenderPipeline,
    pub sky: RenderPipeline,
    pub ao: RenderPipeline,
    pub ao_blur: RenderPipeline,
    pub ssr: RenderPipeline,
    pub ssr_blur: RenderPipeline,
    pub taa: RenderPipeline,
    pub down: RenderPipeline,
    pub up: RenderPipeline,
    pub particles: RenderPipeline,
    pub fog_inject: ComputePipeline,
    pub fog_integrate: ComputePipeline,
    pub post: RenderPipeline,
    pub ui: RenderPipeline,
    pub ui_world: RenderPipeline,
}

fn entry(binding: u32, ty: BindingType) -> BindGroupLayoutEntry {
    let written = matches!(ty, BindingType::StorageTexture { .. });
    let visibility =
        if written { ShaderStages::COMPUTE } else { ShaderStages::VERTEX_FRAGMENT | ShaderStages::COMPUTE };
    BindGroupLayoutEntry { binding, visibility, ty, count: None }
}
fn buffer(ty: BufferBindingType) -> BindingType {
    BindingType::Buffer { ty, has_dynamic_offset: false, min_binding_size: None }
}
fn tex(view_dimension: TextureViewDimension) -> BindingType {
    BindingType::Texture {
        sample_type: TextureSampleType::Float { filterable: true },
        view_dimension,
        multisampled: false,
    }
}
const DEPTH_TEX: BindingType = BindingType::Texture {
    sample_type: TextureSampleType::Depth,
    view_dimension: TextureViewDimension::D2,
    multisampled: false,
};
const FILTER: BindingType = BindingType::Sampler(SamplerBindingType::Filtering);

impl Layouts {
    pub fn new(d: &Device) -> Layouts {
        use TextureViewDimension::{CubeArray, D2, D2Array, D3};
        let u = buffer(BufferBindingType::Uniform);
        let s = buffer(BufferBindingType::Storage { read_only: true });
        // Browsers promise 16 textures and 8 storage buffers to a stage, so what only one stage reads is kept from
        // the other.
        let only = |label, list: &[BindingType], limits: &[(usize, ShaderStages)]| {
            let mut entries: Vec<_> = list.iter().enumerate().map(|(i, t)| entry(i as u32, *t)).collect();
            for (i, stage) in limits {
                entries[*i].visibility = *stage;
            }
            d.create_bind_group_layout(&BindGroupLayoutDescriptor { label: Some(label), entries: &entries })
        };
        let make = |label, list: &[BindingType]| only(label, list, &[]);
        let cmp = BindingType::Sampler(SamplerBindingType::Comparison);
        let out =
            BindingType::StorageTexture { access: StorageTextureAccess::WriteOnly, format: HDR, view_dimension: D3 };
        Layouts {
            frame: only(
                "frame",
                &[
                    u,
                    s,
                    s,
                    s,
                    s,
                    s,
                    FILTER,
                    FILTER,
                    cmp,
                    tex(D2Array),
                    tex(D2Array),
                    DEPTH_TEX,
                    tex(D3),
                    tex(D3),
                    tex(D3),
                    s,
                    tex(CubeArray),
                    u,
                    tex(D2),
                    tex(D2),
                ],
                &[(5, ShaderStages::VERTEX)],
            ),
            own: make("own textures", &[tex(D2); 3]),
            passes: make("scene inputs", &[DEPTH_TEX, tex(D2), tex(D2), tex(D3)]),
            flap: only("flaps", &[s, s, s, tex(D2)], &[(2, ShaderStages::FRAGMENT)]),
            screen: make("screen", &[DEPTH_TEX, tex(D2), tex(D2), tex(D2), tex(D2)]),
            fog: make("fog", &[out, tex(D3), tex(D3), s]),
            particles: make("particles", &[s, DEPTH_TEX]),
            post: make("post", &[u, tex(D2), tex(D2), FILTER]),
            ui: make("ui", &[u, tex(D2), FILTER]),
        }
    }
}

pub fn bind(d: &Device, layout: &BindGroupLayout, list: &[BindingResource<'_>]) -> BindGroup {
    let entries: Vec<_> =
        list.iter().enumerate().map(|(i, r)| BindGroupEntry { binding: i as u32, resource: r.clone() }).collect();
    d.create_bind_group(&BindGroupDescriptor { label: None, layout, entries: &entries })
}

/// Built-in shader text, or the file of that name under `HC_SHADERS` so shaders can be edited without rebuilding.
fn source(name: &str, builtin: &str) -> String {
    let dir = std::env::var_os("HC_SHADERS").map(std::path::PathBuf::from);
    dir.and_then(|d| std::fs::read_to_string(d.join(name)).ok()).unwrap_or_else(|| builtin.into())
}

const VERTEX: &[VertexAttribute] =
    &vertex_attr_array![0 => Float32x3, 1 => Snorm8x4, 2 => Float32x2, 3 => Unorm8x4, 4 => Uint8x4, 13 => Unorm8x4];
const INSTANCE: &[VertexAttribute] = &vertex_attr_array![5 => Float32x4, 6 => Float32x4, 7 => Float32x4, 8 => Float32x4,
    9 => Float32x4, 10 => Float32x4, 11 => Uint32x4, 12 => Float32x4];
const UI: &[VertexAttribute] = &vertex_attr_array![0 => Float32x3, 1 => Float32x2, 2 => Float32x4];

struct Spec<'a> {
    label: &'a str,
    layout: &'a PipelineLayout,
    module: &'a ShaderModule,
    vs: &'a str,
    fs: Option<&'a str>,
    buffers: &'a [Option<VertexBufferLayout<'static>>],
    targets: &'a [Option<ColorTargetState>],
    depth: Option<(CompareFunction, bool)>,
    bias: DepthBiasState,
}

fn build(d: &Device, s: Spec<'_>) -> RenderPipeline {
    d.create_render_pipeline(&RenderPipelineDescriptor {
        label: Some(s.label),
        layout: Some(s.layout),
        vertex: VertexState {
            module: s.module,
            entry_point: Some(s.vs),
            compilation_options: Default::default(),
            buffers: s.buffers,
        },
        primitive: Default::default(),
        depth_stencil: s.depth.map(|(cmp, write)| DepthStencilState {
            format: DEPTH,
            depth_write_enabled: Some(write),
            depth_compare: Some(cmp),
            stencil: Default::default(),
            bias: s.bias,
        }),
        multisample: Default::default(),
        fragment: s.fs.map(|fs| FragmentState {
            module: s.module,
            entry_point: Some(fs),
            compilation_options: Default::default(),
            targets: s.targets,
        }),
        multiview_mask: None,
        cache: None,
    })
}

impl Pipelines {
    pub fn new(d: &Device, l: &Layouts, output: TextureFormat) -> Pipelines {
        let common = source("common.wgsl", include_str!("shaders/common.wgsl"));
        let module = |name: &str, text: &str, shared: bool| {
            let body = source(name, text);
            let src = if shared { format!("{common}\n{body}") } else { body };
            d.create_shader_module(ShaderModuleDescriptor { label: Some(name), source: ShaderSource::Wgsl(src.into()) })
        };
        let scene = module("scene.wgsl", include_str!("shaders/scene.wgsl"), true);
        let screen = module("screen.wgsl", include_str!("shaders/screen.wgsl"), true);
        let fog = module("fog.wgsl", include_str!("shaders/fog.wgsl"), true);
        let parts = module("particles.wgsl", include_str!("shaders/particles.wgsl"), true);
        let post = module("post.wgsl", include_str!("shaders/post.wgsl"), false);
        let ui = module("ui.wgsl", include_str!("shaders/ui.wgsl"), false);
        let pl = |groups: &[&BindGroupLayout]| {
            let g: Vec<_> = groups.iter().map(|g| Some(*g)).collect();
            d.create_pipeline_layout(&PipelineLayoutDescriptor {
                label: None,
                bind_group_layouts: &g,
                immediate_size: 0,
            })
        };
        let main = pl(&[&l.frame, &l.own, &l.passes]);
        let pre = pl(&[&l.frame, &l.own]);
        let flap = pl(&[&l.frame, &l.flap, &l.passes]);
        let full = pl(&[&l.frame, &l.screen]);
        let fogl = pl(&[&l.frame, &l.fog]);
        let partl = pl(&[&l.frame, &l.particles]);
        let postl = pl(&[&l.post]);
        let uil = pl(&[&l.ui]);
        let vb =
            |stride, step_mode, attributes| Some(VertexBufferLayout { array_stride: stride, step_mode, attributes });
        let mesh = [
            vb(size_of::<Vertex>() as u64, VertexStepMode::Vertex, VERTEX),
            vb(super::renderer::INSTANCE_SIZE, VertexStepMode::Instance, INSTANCE),
        ];
        let uiv = [vb(size_of::<crate::ui::UiVertex>() as u64, VertexStepMode::Vertex, UI)];
        let color = |format, blend| Some(ColorTargetState { format, blend, write_mask: ColorWrites::ALL });
        let hdr = [color(HDR, None)];
        let hdr_blend = [color(HDR, Some(BlendState::ALPHA_BLENDING))];
        let hdr_pre = [color(HDR, Some(BlendState::PREMULTIPLIED_ALPHA_BLENDING))];
        let gbuf = [color(HDR, None), color(VELOCITY, None)];
        let near = Some((CompareFunction::Greater, true));
        let same = Some((CompareFunction::GreaterEqual, false));
        let base = Spec {
            label: "",
            layout: &main,
            module: &scene,
            vs: "vs",
            fs: None,
            buffers: &mesh,
            targets: &hdr,
            depth: near,
            bias: Default::default(),
        };
        let cast = DepthBiasState { constant: 2, slope_scale: 1.6, clamp: 0.0 };
        let screen_pass = |label, fs, format| {
            let targets = &[color(format, None)];
            build(
                d,
                Spec {
                    label,
                    layout: &full,
                    module: &screen,
                    vs: "vs_full",
                    fs: Some(fs),
                    buffers: &[],
                    targets,
                    depth: None,
                    ..base
                },
            )
        };
        let add = BlendComponent {
            src_factor: BlendFactor::One,
            dst_factor: BlendFactor::One,
            operation: BlendOperation::Add,
        };
        let compute = |entry| {
            d.create_compute_pipeline(&ComputePipelineDescriptor {
                label: Some(entry),
                layout: Some(&fogl),
                module: &fog,
                entry_point: Some(entry),
                compilation_options: Default::default(),
                cache: None,
            })
        };
        let shadow_depth = Some((CompareFunction::LessEqual, true));
        Pipelines {
            shadow: build(
                d,
                Spec {
                    label: "shadow",
                    layout: &pre,
                    vs: "vs_shadow",
                    targets: &[],
                    depth: shadow_depth,
                    bias: cast,
                    ..base
                },
            ),
            pre: build(d, Spec { label: "prepass", layout: &pre, fs: Some("fs_pre"), targets: &gbuf, ..base }),
            solid: build(d, Spec { label: "solid", fs: Some("fs"), depth: same, ..base }),
            glass: build(d, Spec { label: "glass", fs: Some("fs_glass"), targets: &hdr_blend, depth: same, ..base }),
            flap_pre: build(
                d,
                Spec {
                    label: "flap prepass",
                    layout: &flap,
                    vs: "vs_flap",
                    fs: Some("fs_flap_pre"),
                    buffers: &[],
                    targets: &gbuf,
                    ..base
                },
            ),
            flap: build(
                d,
                Spec {
                    label: "flap",
                    layout: &flap,
                    vs: "vs_flap",
                    fs: Some("fs_flap"),
                    buffers: &[],
                    depth: same,
                    ..base
                },
            ),
            sky: build(
                d,
                Spec {
                    label: "sky",
                    layout: &full,
                    module: &screen,
                    vs: "vs_sky",
                    fs: Some("fs_sky"),
                    buffers: &[],
                    depth: same,
                    ..base
                },
            ),
            ao: screen_pass("ao", "fs_ao", VELOCITY),
            ao_blur: screen_pass("ao blur", "fs_ao_blur", VELOCITY),
            ssr: screen_pass("ssr", "fs_ssr", HDR),
            ssr_blur: screen_pass("ssr blur", "fs_ssr_blur", HDR),
            taa: screen_pass("taa", "fs_taa", HDR),
            down: screen_pass("down", "fs_down", HDR),
            up: build(
                d,
                Spec {
                    label: "up",
                    layout: &full,
                    module: &screen,
                    vs: "vs_full",
                    fs: Some("fs_up"),
                    buffers: &[],
                    targets: &[color(HDR, Some(BlendState { color: add, alpha: add }))],
                    depth: None,
                    ..base
                },
            ),
            particles: build(
                d,
                Spec {
                    label: "particles",
                    layout: &partl,
                    module: &parts,
                    fs: Some("fs"),
                    buffers: &[],
                    targets: &hdr_pre,
                    depth: same,
                    ..base
                },
            ),
            fog_inject: compute("inject"),
            fog_integrate: compute("integrate"),
            post: build(
                d,
                Spec {
                    label: "post",
                    layout: &postl,
                    module: &post,
                    fs: Some("fs"),
                    buffers: &[],
                    targets: &[color(output, None)],
                    depth: None,
                    ..base
                },
            ),
            ui: build(
                d,
                Spec {
                    label: "ui",
                    layout: &uil,
                    module: &ui,
                    fs: Some("fs"),
                    buffers: &uiv,
                    targets: &[color(output, Some(BlendState::PREMULTIPLIED_ALPHA_BLENDING))],
                    depth: None,
                    ..base
                },
            ),
            ui_world: build(
                d,
                Spec {
                    label: "world ui",
                    layout: &uil,
                    module: &ui,
                    vs: "vs_world",
                    fs: Some("fs_world"),
                    buffers: &uiv,
                    targets: &hdr_pre,
                    depth: same,
                    ..base
                },
            ),
        }
    }
}
