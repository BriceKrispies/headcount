use crate::Gpu;
use wgpu::*;

pub const HDR: TextureFormat = TextureFormat::Rgba16Float;
pub const DEPTH: TextureFormat = TextureFormat::Depth32Float;
pub const VELOCITY: TextureFormat = TextureFormat::Rg16Float;

/// Everything whose size follows the resolution.
pub struct Targets {
    pub size: (u32, u32),
    pub depth: TextureView,
    pub normal: TextureView,
    pub velocity: TextureView,
    pub hdr: TextureView,
    pub ao: [TextureView; 2],
    pub ssr: [TextureView; 2],
    /// Resolved colour of this frame and the last, with mips for rough reflections.
    pub history: [TextureView; 2],
    pub bloom: Vec<TextureView>,
}

pub fn texture(gpu: &Gpu, label: &str, (w, h): (u32, u32), format: TextureFormat, usage: TextureUsages) -> TextureView {
    gpu.device
        .create_texture(&TextureDescriptor {
            label: Some(label),
            size: Extent3d { width: w.max(1), height: h.max(1), depth_or_array_layers: 1 },
            mip_level_count: 1,
            sample_count: 1,
            dimension: TextureDimension::D2,
            format,
            usage: usage | TextureUsages::RENDER_ATTACHMENT | TextureUsages::TEXTURE_BINDING,
            view_formats: &[],
        })
        .create_view(&Default::default())
}

impl Targets {
    pub fn new(gpu: &Gpu, size: (u32, u32)) -> Targets {
        let none = TextureUsages::empty();
        let half = (size.0.div_ceil(2), size.1.div_ceil(2));
        let t = |l, s, f| texture(gpu, l, s, f, none);
        let mut bloom = Vec::new();
        let mut s = half;
        while bloom.len() < 7 && s.0 > 8 && s.1 > 8 {
            bloom.push(t("bloom", s, HDR));
            s = (s.0.div_ceil(2), s.1.div_ceil(2));
        }
        Targets {
            size,
            depth: t("depth", size, DEPTH),
            normal: t("normal", size, HDR),
            velocity: t("velocity", size, VELOCITY),
            hdr: t("hdr", size, HDR),
            ao: [t("ao", half, VELOCITY), t("ao blurred", half, VELOCITY)],
            ssr: [t("ssr", half, HDR), t("ssr blurred", half, HDR)],
            history: [t("history a", size, HDR), t("history b", size, HDR)],
            bloom,
        }
    }
}
