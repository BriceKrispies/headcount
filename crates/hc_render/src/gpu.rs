use anyhow::{Context, Result};
use std::sync::{Arc, OnceLock};
use wgpu::*;

pub struct Gpu {
    pub instance: Instance,
    pub adapter: Adapter,
    pub device: Device,
    pub queue: Queue,
    pub timestamps: bool,
    /// The first thing that went wrong with the device, for a window's owner to act on.
    failed: Arc<OnceLock<String>>,
}

impl Gpu {
    pub fn instance() -> Instance {
        let backends = match std::env::var("HC_BACKEND").as_deref() {
            Ok("dx12") => Backends::DX12,
            _ if cfg!(target_arch = "wasm32") => Backends::BROWSER_WEBGPU,
            _ => Backends::VULKAN | Backends::DX12,
        };
        Instance::new(InstanceDescriptor { backends, ..InstanceDescriptor::new_without_display_handle() })
    }

    /// The fastest adapter that can draw to the surface. A browser offers only one.
    async fn choose(instance: &Instance, surface: Option<&Surface<'_>>) -> Result<Adapter> {
        if cfg!(target_arch = "wasm32") {
            let wish = RequestAdapterOptions {
                power_preference: PowerPreference::HighPerformance,
                compatible_surface: surface,
                ..Default::default()
            };
            return instance.request_adapter(&wish).await.context("no usable graphics adapter");
        }
        let mut found: Vec<_> = instance
            .enumerate_adapters(Backends::all())
            .await
            .into_iter()
            .filter(|a| surface.is_none_or(|s| a.is_surface_supported(s)))
            .collect();
        found.sort_by_key(|a| {
            let i = a.get_info();
            let kind = match i.device_type {
                DeviceType::DiscreteGpu => 0,
                DeviceType::IntegratedGpu => 1,
                _ => 2,
            };
            (kind, i.backend != Backend::Vulkan)
        });
        found.into_iter().next().context("no usable graphics adapter")
    }

    /// Waits for the device, which a browser does not allow; use `open` there.
    pub fn new(instance: Instance, surface: Option<&Surface<'_>>) -> Result<Gpu> {
        pollster::block_on(Gpu::open(instance, surface))
    }

    pub async fn open(instance: Instance, surface: Option<&Surface<'_>>) -> Result<Gpu> {
        let windowed = surface.is_some();
        let adapter = Gpu::choose(&instance, surface).await?;
        let info = adapter.get_info();
        log::info!("adapter {} ({:?})", info.name, info.backend);
        let have = adapter.features();
        let timestamps = have.contains(Features::TIMESTAMP_QUERY) && cfg!(not(target_arch = "wasm32"));
        let limits = adapter.limits();
        let (device, queue) = adapter
            .request_device(&DeviceDescriptor {
                label: Some("device"),
                required_features: if timestamps { Features::TIMESTAMP_QUERY } else { Features::empty() },
                required_limits: Limits {
                    max_texture_dimension_2d: 8192,
                    max_storage_buffer_binding_size: (512 << 20).min(limits.max_storage_buffer_binding_size),
                    max_buffer_size: (1 << 30).min(limits.max_buffer_size),
                    ..Default::default()
                },
                ..Default::default()
            })
            .await?;
        // With a window the game must get the chance to save first. Without one a fault still stops the program.
        let failed = Arc::new(OnceLock::new());
        if windowed {
            let note = failed.clone();
            device.set_device_lost_callback(move |reason, message| {
                log::error!("graphics device lost ({reason:?}): {message}");
                let _ = note.set(format!("the device was lost: {message}"));
            });
            let note = failed.clone();
            device.on_uncaptured_error(Arc::new(move |e: Error| {
                log::error!("graphics: {e}");
                let _ = note.set(e.to_string());
            }));
        }
        Ok(Gpu { instance, adapter, device, queue, timestamps, failed })
    }

    /// Why the device can no longer be drawn with, once it cannot.
    pub fn failure(&self) -> Option<&str> {
        self.failed.get().map(String::as_str)
    }

    /// Read an RGBA8 texture back to memory.
    pub fn read_texture(&self, tex: &Texture) -> Result<Vec<u8>> {
        let size = tex.size();
        let stride = (size.width * 4).next_multiple_of(256);
        let buf = self.device.create_buffer(&BufferDescriptor {
            label: Some("readback"),
            size: (stride * size.height) as u64,
            usage: BufferUsages::COPY_DST | BufferUsages::MAP_READ,
            mapped_at_creation: false,
        });
        let mut enc = self.device.create_command_encoder(&Default::default());
        enc.copy_texture_to_buffer(
            tex.as_image_copy(),
            TexelCopyBufferInfo {
                buffer: &buf,
                layout: TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(stride), rows_per_image: None },
            },
            size,
        );
        self.queue.submit([enc.finish()]);
        buf.slice(..).map_async(MapMode::Read, |r| r.expect("map readback"));
        self.device.poll(PollType::wait_indefinitely())?;
        let data = buf.slice(..).get_mapped_range()?;
        Ok(data.chunks_exact(stride as usize).flat_map(|r| r[..(size.width * 4) as usize].to_vec()).collect())
    }

    pub(crate) fn write(&self, tex: &Texture, mip: u32, layer: u32, (w, h): (u32, u32), data: &[u8]) {
        self.queue.write_texture(
            TexelCopyTextureInfo {
                texture: tex,
                mip_level: mip,
                origin: Origin3d { x: 0, y: 0, z: layer },
                aspect: TextureAspect::All,
            },
            data,
            TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(data.len() as u32 / h), rows_per_image: Some(h) },
            Extent3d { width: w, height: h, depth_or_array_layers: 1 },
        );
    }

    /// Halve an RGBA8 image until one texel is left.
    pub(crate) fn mips(base: Vec<u8>, w: u32, h: u32) -> Vec<(u32, u32, Vec<u8>)> {
        let mut out = vec![(w, h, base)];
        while out.last().is_some_and(|m| m.0 > 1 || m.1 > 1) {
            let (w, h, src) = out.last().expect("not empty");
            let (w, h) = (*w as usize, *h as usize);
            let (nw, nh) = ((w / 2).max(1), (h / 2).max(1));
            let mut dst = vec![0u8; nw * nh * 4];
            for y in 0..nh {
                for x in 0..nw {
                    let (x1, y1) = ((x * 2 + 1).min(w - 1), (y * 2 + 1).min(h - 1));
                    for c in 0..4 {
                        let at = |i: usize, j: usize| src[(j * w + i) * 4 + c] as u32;
                        let s = at(x * 2, y * 2) + at(x1, y * 2) + at(x * 2, y1) + at(x1, y1);
                        dst[(y * nw + x) * 4 + c] = ((s + 2) / 4) as u8;
                    }
                }
            }
            out.push((nw as u32, nh as u32, dst));
        }
        out
    }

    pub(crate) fn image(&self, label: &str, format: TextureFormat, w: u32, h: u32, rgba: Vec<u8>) -> TextureView {
        self.image_of(label, format, Gpu::mips(rgba, w, h))
    }

    pub(crate) fn image_of(&self, label: &str, format: TextureFormat, mips: Vec<(u32, u32, Vec<u8>)>) -> TextureView {
        let (w, h) = (mips[0].0, mips[0].1);
        let tex = self.device.create_texture(&TextureDescriptor {
            label: Some(label),
            size: Extent3d { width: w, height: h, depth_or_array_layers: 1 },
            mip_level_count: mips.len() as u32,
            sample_count: 1,
            dimension: TextureDimension::D2,
            format,
            usage: TextureUsages::TEXTURE_BINDING | TextureUsages::COPY_DST,
            view_formats: &[],
        });
        for (i, (w, h, d)) in mips.iter().enumerate() {
            self.write(&tex, i as u32, 0, (*w, *h), d);
        }
        tex.create_view(&Default::default())
    }
}
