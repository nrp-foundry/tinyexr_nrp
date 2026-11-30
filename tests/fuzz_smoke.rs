//! Deterministic in-tree fuzz-smoke tests exercising untrusted EXR decoding, streaming
//! readers, multipart/deep loaders, and half-conversion parity across 600+ mutated,
//! truncated, adversarial, and pseudo-random inputs.

use tinyexr_nrp::{
    Box2i, ChannelData, ChannelInfo, Compression, DeepImage, ExrHeader, ExrImage, ExrTile,
    PixelType, ScanlineReader, TileLevelMode, TileReader, ZfpSettings, float_to_half,
    half_to_float, is_exr, load_deep, load_image, load_image_as_tinyexr, load_multipart_images,
    load_multipart_part, load_rgba, parse_header, parse_multipart_headers, parse_version,
    save_deep, save_floats, save_image, save_multipart_images, tile_levels,
};

struct Rng(u64);

impl Rng {
    const fn new(seed: u64) -> Self {
        Self(seed)
    }

    fn next_u64(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        x
    }

    fn next_u32(&mut self) -> u32 {
        (self.next_u64() >> 32) as u32
    }

    fn next_u8(&mut self) -> u8 {
        self.next_u64() as u8
    }

    fn fill(&mut self, buf: &mut [u8]) {
        for b in buf {
            *b = self.next_u8();
        }
    }
}

/// Reference port of tinyexr v3.4.0's scalar `float_to_half` to cross-check our `openexr_nrp`
/// delegation on ties, subnormals, infinities, and NaNs.
fn reference_tinyexr_float_to_half(f: f32) -> u16 {
    let bits = f.to_bits();
    let f_mantissa = bits & 0x007f_ffff;
    let f_exponent = (bits >> 23) & 0xff;
    let f_sign = bits >> 31;
    let mut o: u16 = 0;
    let set = |o: &mut u16, exponent: u32, mantissa: u32| {
        *o = (*o & 0x8000) | (((exponent & 0x1f) as u16) << 10) | (mantissa & 0x3ff) as u16;
    };

    if f_exponent == 0 {
        set(&mut o, 0, 0);
    } else if f_exponent == 255 {
        set(&mut o, 31, if f_mantissa != 0 { 0x200 } else { 0 });
    } else {
        let newexp = f_exponent as i32 - 127 + 15;
        if newexp >= 31 {
            set(&mut o, 31, 0);
        } else if newexp <= 0 {
            if (14 - newexp) <= 24 {
                let mant = f_mantissa | 0x0080_0000;
                set(&mut o, 0, mant >> (14 - newexp));
                if (mant >> (13 - newexp)) & 1 != 0 {
                    o = o.wrapping_add(1);
                }
            }
        } else {
            set(&mut o, newexp as u32, f_mantissa >> 13);
            if f_mantissa & 0x1000 != 0 {
                o = o.wrapping_add(1);
            }
        }
    }

    (o & 0x7fff) | ((f_sign as u16) << 15)
}

fn within_test_budget(header: &ExrHeader) -> bool {
    let w = i64::from(header.data_window.max_x) - i64::from(header.data_window.min_x) + 1;
    let h = i64::from(header.data_window.max_y) - i64::from(header.data_window.min_y) + 1;
    if w <= 0 || h <= 0 || w * h > (1 << 20) || header.channels.len() > 16 {
        return false;
    }
    if header.tiled {
        let tx = i64::from(header.tile_size_x);
        let ty = i64::from(header.tile_size_y);
        if tx <= 0 || ty <= 0 || tx * ty > (1 << 16) {
            return false;
        }
    } else if header.chunk_count > (1 << 16) {
        return false;
    }
    true
}

fn exercise_all_decoders(data: &[u8]) {
    let _ = is_exr(data);
    let _ = load_deep(data);

    let Ok(version) = parse_version(data) else {
        return;
    };

    if version.multipart {
        if let Ok(mut headers) = parse_multipart_headers(version, data)
            && headers.len() <= 8
            && headers.iter().all(within_test_budget)
        {
            let mut single = headers.clone();
            let _ = load_multipart_part(&mut single, 0, data);
            let _ = load_multipart_images(&mut headers, data);
        }
        return;
    }

    if let Ok(mut header) = parse_header(version, data)
        && within_test_budget(&header)
    {
        let mut hdr_tiny = header.clone();
        let _ = load_image(&mut header, data);
        let _ = load_image_as_tinyexr(&mut hdr_tiny, data);
        let _ = load_rgba(data);

        if let Ok(mut sr) = ScanlineReader::new(data) {
            let _ = sr.read_block(0);
            let rows = sr.height().min(6);
            let _ = sr.read_rows(0, rows);
        }
        if let Ok(mut tr) = TileReader::new(data) {
            let _ = tr.read_tile(0);
            let _ = tr.read_tile_at(0, 0, 0, 0);
        }
    }
}

fn mutate_adversarial(rng: &mut Rng, src: &[u8], iter: usize) -> Vec<u8> {
    if src.is_empty() {
        return vec![rng.next_u8(); iter % 48];
    }
    let mut buf = src.to_vec();
    match iter % 8 {
        // Truncate stream at an arbitrary offset.
        0 => {
            let cut = (rng.next_u32() as usize) % buf.len();
            buf.truncate(cut);
        }
        // Single or multi bit-flip.
        1 => {
            for _ in 0..=iter % 3 {
                let idx = (rng.next_u32() as usize) % buf.len();
                buf[idx] ^= 1u8 << (rng.next_u8() & 7);
            }
        }
        // Overwrite a 4-byte / 8-byte window with extreme integer values.
        2 => {
            let extremes: [u8; 8] = [0xff, 0xff, 0xff, 0x7f, 0x00, 0x00, 0x00, 0x80];
            let pos = (rng.next_u32() as usize) % buf.len();
            for (dst, &ext) in buf[pos..].iter_mut().zip(&extremes) {
                *dst = ext;
            }
        }
        // Zero out a region (such as chunk offset table or header terminator).
        3 => {
            let start = (rng.next_u32() as usize) % buf.len();
            let end = (start + 1 + (rng.next_u8() as usize % 24)).min(buf.len());
            buf[start..end].fill(0);
        }
        // Append trailing garbage.
        4 => {
            let extra = 1 + (rng.next_u8() as usize % 32);
            for _ in 0..extra {
                buf.push(rng.next_u8());
            }
        }
        // Purely random payload with EXR magic prefix.
        5 => {
            let len = 8 + (rng.next_u32() as usize % 160);
            buf.resize(len, 0);
            rng.fill(&mut buf);
            buf[..5].copy_from_slice(&[0x76, 0x2f, 0x31, 0x01, 2]);
        }
        // Purely random bytes without EXR magic.
        6 => {
            let len = (rng.next_u32() as usize) % 128;
            buf.resize(len, 0);
            rng.fill(&mut buf);
        }
        // Byte swaps near header / offset table.
        _ => {
            let a = (rng.next_u32() as usize) % buf.len();
            let b = (rng.next_u32() as usize) % buf.len();
            buf.swap(a, b);
        }
    }
    buf
}

fn build_scanline_seeds() -> Vec<Vec<u8>> {
    let mut seeds = Vec::new();
    let compressions = [
        Compression::NONE,
        Compression::RLE,
        Compression::ZIPS,
        Compression::ZIP,
        Compression::PIZ,
        Compression::PXR24,
        Compression::B44,
        Compression::B44A,
        #[cfg(feature = "dwa")]
        Compression::DWAA,
        #[cfg(feature = "dwa")]
        Compression::DWAB,
        #[cfg(feature = "zfp")]
        Compression::ZFP,
    ];
    for comp in compressions {
        let ptype = if comp == Compression::ZFP {
            PixelType::FLOAT
        } else {
            PixelType::HALF
        };
        let mut header = ExrHeader {
            channels: ["B", "G", "R"]
                .iter()
                .map(|name| ChannelInfo {
                    name: (*name).to_string(),
                    pixel_type: ptype,
                    x_sampling: 1,
                    y_sampling: 1,
                    p_linear: 0,
                })
                .collect(),
            pixel_types: vec![PixelType::FLOAT; 3],
            requested_pixel_types: vec![ptype; 3],
            compression_type: comp,
            data_window: Box2i {
                min_x: 0,
                min_y: 0,
                max_x: 15,
                max_y: 19,
            },
            ..ExrHeader::default()
        };
        if comp == Compression::ZFP {
            header.custom_attributes = ZfpSettings::default().attributes();
        }
        let img = ExrImage {
            images: (0..3)
                .map(|c| {
                    ChannelData::Float(
                        (0..16 * 20)
                            .map(|i| ((i * 17 + c * 5) % 64) as f32 * 0.031_25)
                            .collect(),
                    )
                })
                .collect(),
            width: 16,
            height: 20,
            num_channels: 3,
            ..ExrImage::default()
        };
        seeds.push(save_image(&img, &header).unwrap());
    }
    seeds
}

fn build_seed_corpus() -> Vec<Vec<u8>> {
    let mut seeds = build_scanline_seeds();

    // 2. Mipmapped tiled EXR seed.
    let tiled_hdr = ExrHeader {
        data_window: Box2i {
            min_x: 0,
            min_y: 0,
            max_x: 19,
            max_y: 19,
        },
        tiled: true,
        tile_size_x: 8,
        tile_size_y: 8,
        tile_level_mode: TileLevelMode::MIPMAP_LEVELS,
        channels: vec![ChannelInfo {
            name: "R".to_string(),
            pixel_type: PixelType::HALF,
            x_sampling: 1,
            y_sampling: 1,
            p_linear: 0,
        }],
        pixel_types: vec![PixelType::HALF],
        requested_pixel_types: vec![PixelType::HALF],
        compression_type: Compression::ZIP,
        ..ExrHeader::default()
    };
    let lvls = tile_levels(&tiled_hdr).unwrap();
    let mut level_imgs: Vec<ExrImage> = lvls
        .iter()
        .map(|l| ExrImage {
            level_x: l.level_x,
            level_y: l.level_y,
            width: l.width,
            height: l.height,
            num_channels: 1,
            tiles: (0..l.num_x_tiles * l.num_y_tiles)
                .map(|t| {
                    let ox = t % l.num_x_tiles;
                    let oy = t / l.num_x_tiles;
                    ExrTile {
                        offset_x: ox,
                        offset_y: oy,
                        level_x: l.level_x,
                        level_y: l.level_y,
                        width: 8.min(l.width - ox * 8),
                        height: 8.min(l.height - oy * 8),
                        images: vec![ChannelData::Half(vec![0x3c00; 64])],
                    }
                })
                .collect(),
            ..ExrImage::default()
        })
        .collect();
    let tiled_img = level_imgs
        .drain(..)
        .rev()
        .reduce(|next, mut cur| {
            cur.next_level = Some(Box::new(next));
            cur
        })
        .unwrap();
    seeds.push(save_image(&tiled_img, &tiled_hdr).unwrap());

    // 3. Multipart EXR seed + Deep EXR seed + `save_floats` seed.
    let small_floats = save_floats(&[0.25f32; 8 * 8 * 4], 8, 8, 4, true).unwrap();
    let ver = parse_version(&small_floats).unwrap();
    let mut part_hdr = parse_header(ver, &small_floats).unwrap();
    let part_img = load_image(&mut part_hdr, &small_floats).unwrap();
    let mut p0 = part_hdr.clone();
    p0.name = "beauty".to_string();
    let mut p1 = part_hdr;
    p1.name = "albedo".to_string();
    seeds.push(small_floats);
    seeds.push(save_multipart_images(&[(&part_img, &p0), (&part_img, &p1)]).unwrap());
    seeds.push(
        save_deep(&DeepImage {
            channel_names: vec!["A".to_string(), "Z".to_string()],
            image: vec![
                vec![vec![0.5, 1.0], vec![0.8]],
                vec![vec![1.2, 3.4], vec![2.0]],
            ],
            offset_table: vec![vec![1, 2, 2, 2], vec![0, 0, 1, 1]],
            num_channels: 2,
            width: 4,
            height: 2,
        })
        .unwrap(),
    );

    // 4. Hand-crafted adversarial raw inputs.
    seeds.extend([
        Vec::new(),
        vec![0x76, 0x2f, 0x31, 0x01],
        vec![0x76, 0x2f, 0x31, 0x01, 2, 0, 0, 0],
        vec![0x76, 0x2f, 0x31, 0x01, 2, 0x02, 0, 0, 0],
        vec![0x76, 0x2f, 0x31, 0x01, 2, 0x08, 0, 0, 0],
        vec![0x76, 0x2f, 0x31, 0x01, 2, 0x10, 0, 0, 0],
        vec![0xffu8; 64],
    ]);

    seeds
}

#[test]
fn fuzz_smoke_600_deterministic_exr_inputs_and_half_parity() {
    let mut rng = Rng::new(0x9e37_79b9_7f4a_7c15);

    // Verify `float_to_half` matches tinyexr's exact tie/subnormal/NaN rules on targeted edge
    // patterns and 4,096 pseudo-random `u32` bit patterns, and every finite half round-trips.
    for h in 0..=u16::MAX {
        let f = half_to_float(h);
        if (h & 0x7c00) != 0x7c00 {
            assert_eq!(float_to_half(f), h, "half 0x{h:04x}");
        }
    }
    let tricky_bits: &[u32] = &[
        0x0000_0000,
        0x8000_0000,
        0x3300_0000, // exact subnormal 0/1 tie
        0x3300_0001,
        0x3380_0000, // subnormal even tie
        0x3880_1000, // normal even tie
        0x3880_3000, // normal odd tie
        0x477f_efff,
        0x477f_f000,
        0x4780_0000,
        0x7f80_0000,
        0xff80_0000,
        0x7f80_0001, // signalling NaN with tiny payload
        0x7fc0_1234, // quiet NaN with payload
        0xffe0_abcd, // negative NaN
    ];
    for &bits in tricky_bits {
        let f = f32::from_bits(bits);
        assert_eq!(
            float_to_half(f),
            reference_tinyexr_float_to_half(f),
            "bits 0x{bits:08x}"
        );
    }
    for _ in 0..4096 {
        let bits = rng.next_u32();
        let f = f32::from_bits(bits);
        assert_eq!(
            float_to_half(f),
            reference_tinyexr_float_to_half(f),
            "random bits 0x{bits:08x}"
        );
    }

    let seeds = build_seed_corpus();
    for seed in &seeds {
        exercise_all_decoders(seed);
    }

    // 640 deterministic adversarial mutations across all seeds and decoder entry points.
    for iter in 0..640usize {
        let base = &seeds[iter % seeds.len()];
        let mutated = mutate_adversarial(&mut rng, base, iter);
        exercise_all_decoders(&mutated);
    }
}
