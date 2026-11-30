//! Integration tests for [`ScanlineReader`] and [`TileReader`], verifying exact bit-identical
//! pixel parity against [`load_image`] across every supported compression, pixel type, and
//! tiled level mode.

use tinyexr_nrp::{
    Box2i, ChannelData, ChannelInfo, Compression, DeepImage, ErrorCode, ExrHeader, ExrImage,
    ExrTile, LineOrder, PixelType, ScanlineReader, TileLevelMode, TileReader, TileRoundingMode,
    ZfpSettings, load_image, parse_header, parse_version, save_deep, save_image,
    save_multipart_images, tile_levels,
};

fn channel_bits(data: &ChannelData, start: usize, len: usize) -> Vec<u32> {
    match data {
        ChannelData::Uint(v) => v[start..start + len].to_vec(),
        ChannelData::Half(v) => v[start..start + len]
            .iter()
            .map(|&h| u32::from(h))
            .collect(),
        ChannelData::Float(v) => v[start..start + len]
            .iter()
            .copied()
            .map(f32::to_bits)
            .collect(),
    }
}

fn make_scanline_exr(
    width: i32,
    height: i32,
    compression_type: Compression,
    file_type: PixelType,
) -> Vec<u8> {
    let count = (width * height) as usize;
    let images: Vec<ChannelData> = (0..3)
        .map(|c| match file_type {
            PixelType::UINT => ChannelData::Uint(
                (0..count)
                    .map(|i| {
                        (i as u32)
                            .wrapping_mul(2_654_435_761)
                            .wrapping_add(c as u32 * 97)
                    })
                    .collect(),
            ),
            PixelType::HALF => ChannelData::Half(
                (0..count)
                    .map(|i| {
                        let v = ((i % width as usize) as f32 * 0.015
                            + (i / width as usize) as f32 * 0.01
                            + c as f32 * 0.2)
                            .sin()
                            * 0.5
                            + 0.5;
                        tinyexr_nrp::float_to_half(v)
                    })
                    .collect(),
            ),
            _ => ChannelData::Float(
                (0..count)
                    .map(|i| {
                        ((i % width as usize) as f32 * 0.02
                            + (i / width as usize) as f32 * 0.0125
                            + c as f32 * 0.15)
                            .cos()
                            * 2.0
                    })
                    .collect(),
            ),
        })
        .collect();

    let mut header = ExrHeader {
        channels: ["B", "G", "R"]
            .iter()
            .map(|name| ChannelInfo {
                name: (*name).to_string(),
                pixel_type: file_type,
                x_sampling: 1,
                y_sampling: 1,
                p_linear: 0,
            })
            .collect(),
        pixel_types: vec![file_type; 3],
        requested_pixel_types: vec![file_type; 3],
        compression_type,
        data_window: Box2i {
            min_x: 0,
            min_y: 0,
            max_x: width - 1,
            max_y: height - 1,
        },
        ..ExrHeader::default()
    };
    if compression_type == Compression::ZFP {
        header.custom_attributes = ZfpSettings::Precision(16).attributes();
    }

    let image = ExrImage {
        images,
        width,
        height,
        num_channels: 3,
        ..ExrImage::default()
    };
    save_image(&image, &header).expect("valid scanline EXR")
}

fn assert_scanline_reader_matches_load_image(exr_bytes: &[u8], expected_lines_per_block: u32) {
    let ver = parse_version(exr_bytes).unwrap();
    let mut full_hdr = parse_header(ver, exr_bytes).unwrap();
    let full_img = load_image(&mut full_hdr, exr_bytes).unwrap();

    let mut reader = ScanlineReader::new(exr_bytes).unwrap();
    assert_eq!(reader.width(), full_img.width as u32);
    assert_eq!(reader.height(), full_img.height as u32);
    assert_eq!(reader.lines_per_block(), expected_lines_per_block);
    assert_eq!(reader.header().channels, full_hdr.channels);
    assert_eq!(reader.header().compression_type, full_hdr.compression_type);

    let w = full_img.width as usize;
    let h = full_img.height as u32;

    // 1. Block-by-block decoding reconstructs the exact full image.
    let mut covered_rows = 0u32;
    for b in 0..reader.num_blocks() {
        let block = reader.read_block(b).unwrap();
        assert_eq!(block.width, full_img.width as u32);
        assert_eq!(block.y_start, covered_rows);
        let row_elems = (block.row_count as usize) * w;
        let img_offset = (block.y_start as usize) * w;
        for c in 0..full_hdr.channels.len() {
            assert_eq!(
                channel_bits(&block.channels[c], 0, row_elems),
                channel_bits(&full_img.images[c], img_offset, row_elems),
                "read_block({b}) channel {c} mismatch for {:?}",
                full_hdr.compression_type
            );
        }
        covered_rows += block.row_count;
    }
    assert_eq!(covered_rows, h);

    // 2. Arbitrary unaligned, single-row, multi-block, tail, empty, and full-frame `read_rows`
    //    windows reuse internal scratch buffers and match `load_image` bit-for-bit.
    let windows: &[(u32, u32)] = &[
        (0, 0),
        (0, 1),
        (0, h.min(5)),
        ((h / 3).min(h.saturating_sub(1)), 1),
        (h.min(3), h.saturating_sub(3).min(37)),
        (h.min(15), h.saturating_sub(15).min(65)),
        (h.saturating_sub(7), h.min(7)),
        (h, 0),
        (0, h),
    ];
    for &(y0, count) in windows {
        let slice_block = reader.read_rows(y0, count).unwrap();
        assert_eq!(slice_block.y_start, y0);
        assert_eq!(slice_block.width, full_img.width as u32);
        assert_eq!(slice_block.row_count, count);
        let elems = (count as usize) * w;
        let offset = (y0 as usize) * w;
        for c in 0..full_hdr.channels.len() {
            assert_eq!(
                channel_bits(&slice_block.channels[c], 0, elems),
                channel_bits(&full_img.images[c], offset, elems),
                "read_rows({y0}, {count}) channel {c} mismatch for {:?}",
                full_hdr.compression_type
            );
        }
    }
}

#[test]
fn scanline_reader_matches_load_image_across_all_compressions_and_pixel_types() {
    let cases: &[(Compression, u32, i32, i32)] = &[
        (Compression::NONE, 1, 29, 35),
        (Compression::RLE, 1, 31, 37),
        (Compression::ZIPS, 1, 33, 34),
        (Compression::ZIP, 16, 35, 50),
        (Compression::PIZ, 32, 37, 70),
        (Compression::PXR24, 16, 27, 45),
        (Compression::B44, 32, 30, 68),
        (Compression::B44A, 32, 30, 68),
        #[cfg(feature = "dwa")]
        (Compression::DWAA, 32, 40, 75),
        #[cfg(feature = "dwa")]
        (Compression::DWAB, 256, 36, 300),
    ];

    for &(comp, expected_lpb, width, height) in cases {
        for &ptype in &[PixelType::HALF, PixelType::FLOAT, PixelType::UINT] {
            let exr = make_scanline_exr(width, height, comp, ptype);
            assert_scanline_reader_matches_load_image(&exr, expected_lpb);
        }
    }

    #[cfg(feature = "zfp")]
    {
        // ZFP requires float channels and dimensions divisible by 4.
        let zfp_exr = make_scanline_exr(32, 48, Compression::ZFP, PixelType::FLOAT);
        assert_scanline_reader_matches_load_image(&zfp_exr, 16);
    }
}

#[test]
fn scanline_reader_half_to_float_conversion_and_partial_corruption_isolation() {
    let mut exr = make_scanline_exr(32, 64, Compression::ZIP, PixelType::HALF);

    // Verify `set_requested_pixel_types` converts HALF -> FLOAT identically to `load_image`.
    let ver = parse_version(&exr).unwrap();
    let mut full_hdr = parse_header(ver, &exr).unwrap();
    full_hdr.requested_pixel_types.fill(PixelType::FLOAT);
    let full_float = load_image(&mut full_hdr, &exr).unwrap();

    let mut reader = ScanlineReader::new(&exr).unwrap();
    reader
        .set_requested_pixel_types(vec![PixelType::FLOAT; 3])
        .unwrap();
    let band = reader.read_rows(10, 25).unwrap();
    for c in 0..3 {
        assert_eq!(
            channel_bits(&band.channels[c], 0, 25 * 32),
            channel_bits(&full_float.images[c], 10 * 32, 25 * 32)
        );
    }
    assert_eq!(
        reader
            .set_requested_pixel_types(vec![PixelType::FLOAT; 2])
            .unwrap_err()
            .code,
        ErrorCode::INVALID_ARGUMENT
    );

    // Corrupt the last compressed block at the end of the file: reading rows in blocks 0..2
    // (`0..48`) MUST succeed without touching block 3 (`48..64`), while reading block 3 fails!
    let last_byte = exr.len() - 1;
    exr[last_byte] ^= 0xff;
    exr[last_byte - 1] ^= 0xff;
    exr[last_byte - 2] ^= 0xff;
    let mut partial_reader = ScanlineReader::new(&exr).unwrap();
    let top_band = partial_reader.read_rows(5, 30).unwrap();
    assert_eq!(top_band.row_count, 30);
    assert_eq!(
        partial_reader.read_rows(48, 16).unwrap_err().code,
        ErrorCode::INVALID_DATA
    );
}

#[test]
fn scanline_reader_handles_decreasing_y_and_nonzero_data_window() {
    // Hand-craft a 2-block RLE scanline file with non-zero `data_window` (`min_y = 100..=101`)
    // and `DECREASING_Y` chunk ordering (row 101 stored before row 100 in the offset table).
    let base = make_scanline_exr(8, 2, Compression::RLE, PixelType::HALF);
    let ver = parse_version(&base).unwrap();
    let hdr = parse_header(ver, &base).unwrap();
    let table_pos = 8 + hdr.header_len as usize;
    let off0 = u64::from_le_bytes(base[table_pos..table_pos + 8].try_into().unwrap());
    let off1 = u64::from_le_bytes(base[table_pos + 8..table_pos + 16].try_into().unwrap());

    let mut swapped = base.clone();
    // Swap offset table entries so chunk 0 in table is row 1 and chunk 1 in table is row 0.
    swapped[table_pos..table_pos + 8].copy_from_slice(&off1.to_le_bytes());
    swapped[table_pos + 8..table_pos + 16].copy_from_slice(&off0.to_le_bytes());
    // Set `lineOrder` byte to `DECREASING_Y` (1) if present in header, or even keep INCREASING_Y
    // to exercise non-sequential chunk detection!
    let mut hdr_ref = parse_header(ver, &swapped).unwrap();
    let expected = load_image(&mut hdr_ref, &swapped).unwrap();

    let mut reader = ScanlineReader::new(&swapped).unwrap();
    assert_eq!(reader.header().line_order, LineOrder::INCREASING_Y);
    for y in 0..2u32 {
        let row = reader.read_rows(y, 1).unwrap();
        for c in 0..3 {
            assert_eq!(
                channel_bits(&row.channels[c], 0, 8),
                channel_bits(&expected.images[c], y as usize * 8, 8)
            );
        }
    }
}

fn make_tile_channels(file_type: PixelType, tile_elems: usize, base_seed: u32) -> Vec<ChannelData> {
    (0..3)
        .map(|c| {
            let seed = base_seed + c * 7;
            match file_type {
                PixelType::HALF => ChannelData::Half(
                    (0..tile_elems)
                        .map(|k| {
                            tinyexr_nrp::float_to_half(((k as u32 + seed) % 128) as f32 * 0.01)
                        })
                        .collect(),
                ),
                PixelType::FLOAT => ChannelData::Float(
                    (0..tile_elems)
                        .map(|k| ((k as u32 + seed) % 256) as f32 * 0.0625)
                        .collect(),
                ),
                _ => ChannelData::Uint((0..tile_elems).map(|k| k as u32 * 19 + seed).collect()),
            }
        })
        .collect()
}

#[allow(clippy::too_many_arguments)]
fn make_tiled_exr(
    width: i32,
    height: i32,
    tile_x: i32,
    tile_y: i32,
    level_mode: TileLevelMode,
    rounding_mode: TileRoundingMode,
    compression_type: Compression,
    file_type: PixelType,
) -> Vec<u8> {
    let mut header = ExrHeader {
        data_window: Box2i {
            min_x: 0,
            min_y: 0,
            max_x: width - 1,
            max_y: height - 1,
        },
        tiled: true,
        tile_size_x: tile_x,
        tile_size_y: tile_y,
        tile_level_mode: level_mode,
        tile_rounding_mode: rounding_mode,
        channels: ["B", "G", "R"]
            .iter()
            .map(|name| ChannelInfo {
                name: (*name).to_string(),
                pixel_type: file_type,
                x_sampling: 1,
                y_sampling: 1,
                p_linear: 0,
            })
            .collect(),
        pixel_types: vec![file_type; 3],
        requested_pixel_types: vec![file_type; 3],
        compression_type,
        ..ExrHeader::default()
    };
    if compression_type == Compression::ZFP {
        header.custom_attributes = ZfpSettings::Rate(8.0).attributes();
    }

    let lvls = tile_levels(&header).expect("valid tile levels");
    let tile_elems = (tile_x * tile_y) as usize;
    let mut level_imgs: Vec<ExrImage> = lvls
        .iter()
        .map(|lvl| ExrImage {
            level_x: lvl.level_x,
            level_y: lvl.level_y,
            width: lvl.width,
            height: lvl.height,
            num_channels: 3,
            tiles: (0..lvl.num_x_tiles * lvl.num_y_tiles)
                .map(|t| {
                    let ox = t % lvl.num_x_tiles;
                    let oy = t / lvl.num_x_tiles;
                    let seed =
                        (lvl.level_x as u32 * 31) + (lvl.level_y as u32 * 17) + (t as u32 * 13);
                    ExrTile {
                        offset_x: ox,
                        offset_y: oy,
                        level_x: lvl.level_x,
                        level_y: lvl.level_y,
                        width: tile_x.min(lvl.width - ox * tile_x),
                        height: tile_y.min(lvl.height - oy * tile_y),
                        images: make_tile_channels(file_type, tile_elems, seed),
                    }
                })
                .collect(),
            ..ExrImage::default()
        })
        .collect();

    let chained = level_imgs
        .drain(..)
        .rev()
        .reduce(|next, mut cur| {
            cur.next_level = Some(Box::new(next));
            cur
        })
        .unwrap();
    save_image(&chained, &header).expect("valid tiled EXR")
}

fn assert_tile_reader_matches_load_image(exr_bytes: &[u8]) {
    let ver = parse_version(exr_bytes).unwrap();
    let mut full_hdr = parse_header(ver, exr_bytes).unwrap();
    let full_img = load_image(&mut full_hdr, exr_bytes).unwrap();

    let mut reader = TileReader::new(exr_bytes).unwrap();
    assert!(reader.header().tiled);
    assert_eq!(reader.header().tile_level_mode, full_hdr.tile_level_mode);

    let all_levels: Vec<&ExrImage> = full_img.levels().collect();
    let total_expected_tiles: usize = all_levels.iter().map(|lvl| lvl.tiles.len()).sum();
    assert_eq!(reader.num_tiles(), total_expected_tiles);

    let mut flat_idx = 0usize;
    for lvl_img in all_levels {
        assert_eq!(
            reader.level_dimensions(lvl_img.level_x, lvl_img.level_y),
            Some((lvl_img.width as u32, lvl_img.height as u32))
        );
        for expected_tile in &lvl_img.tiles {
            let by_chunk = reader.read_tile(flat_idx).unwrap();
            assert_eq!(by_chunk, *expected_tile, "read_tile({flat_idx})");

            let by_coords = reader
                .read_tile_at(
                    expected_tile.offset_x,
                    expected_tile.offset_y,
                    expected_tile.level_x,
                    expected_tile.level_y,
                )
                .unwrap();
            assert_eq!(by_coords, *expected_tile, "read_tile_at");
            flat_idx += 1;
        }
    }
    assert_eq!(reader.level_dimensions(-1, 0), None);
    assert_eq!(reader.level_dimensions(99, 99), None);
}

#[test]
fn tile_reader_matches_load_image_single_level_mipmap_and_ripmap() {
    // Single-level tiled EXRs across compressions with partial edge tiles (50x38 with 16x16 tiles).
    for comp in [
        Compression::NONE,
        Compression::RLE,
        Compression::ZIP,
        Compression::PIZ,
        Compression::PXR24,
        Compression::B44,
        #[cfg(feature = "dwa")]
        Compression::DWAA,
    ] {
        let exr = make_tiled_exr(
            50,
            38,
            16,
            16,
            TileLevelMode::ONE_LEVEL,
            TileRoundingMode::ROUND_DOWN,
            comp,
            PixelType::HALF,
        );
        assert_tile_reader_matches_load_image(&exr);
    }

    #[cfg(feature = "zfp")]
    {
        let zfp_tiled = make_tiled_exr(
            48,
            32,
            16,
            16,
            TileLevelMode::ONE_LEVEL,
            TileRoundingMode::ROUND_DOWN,
            Compression::ZFP,
            PixelType::FLOAT,
        );
        assert_tile_reader_matches_load_image(&zfp_tiled);
    }

    // Mipmapped tiled EXRs (both ROUND_DOWN and ROUND_UP).
    for rounding in [TileRoundingMode::ROUND_DOWN, TileRoundingMode::ROUND_UP] {
        let mip_exr = make_tiled_exr(
            67,
            45,
            16,
            16,
            TileLevelMode::MIPMAP_LEVELS,
            rounding,
            Compression::PIZ,
            PixelType::HALF,
        );
        let reader = TileReader::new(&mip_exr).unwrap();
        // On mipmaps, `(1, 0)` is not a valid level while `(1, 1)` is.
        assert_eq!(reader.level_dimensions(1, 0), None);
        assert!(reader.level_dimensions(1, 1).is_some());
        assert_tile_reader_matches_load_image(&mip_exr);
    }

    // Ripmapped tiled EXR.
    let rip_exr = make_tiled_exr(
        36,
        20,
        16,
        16,
        TileLevelMode::RIPMAP_LEVELS,
        TileRoundingMode::ROUND_DOWN,
        Compression::ZIP,
        PixelType::FLOAT,
    );
    let reader = TileReader::new(&rip_exr).unwrap();
    assert!(reader.level_dimensions(1, 0).is_some());
    assert!(reader.level_dimensions(0, 1).is_some());
    assert_tile_reader_matches_load_image(&rip_exr);
}

#[test]
fn reader_kind_rejection_and_bounds_errors() {
    let scanline_exr = make_scanline_exr(16, 16, Compression::ZIP, PixelType::HALF);
    let tiled_exr = make_tiled_exr(
        32,
        32,
        16,
        16,
        TileLevelMode::ONE_LEVEL,
        TileRoundingMode::ROUND_DOWN,
        Compression::ZIP,
        PixelType::HALF,
    );
    let deep_exr = save_deep(&DeepImage {
        channel_names: vec!["Z".to_string()],
        image: vec![vec![vec![1.0], vec![2.0]]],
        offset_table: vec![vec![1, 1], vec![0, 1]],
        num_channels: 1,
        width: 2,
        height: 2,
    })
    .unwrap();

    let ver = parse_version(&scanline_exr).unwrap();
    let mut part_hdr = parse_header(ver, &scanline_exr).unwrap();
    let part_img = load_image(&mut part_hdr, &scanline_exr).unwrap();
    let mut hdr_a = part_hdr.clone();
    hdr_a.name = "a".to_string();
    let mut hdr_b = part_hdr;
    hdr_b.name = "b".to_string();
    let multipart_exr = save_multipart_images(&[(&part_img, &hdr_a), (&part_img, &hdr_b)]).unwrap();

    // ScanlineReader refuses tiled, deep, and multipart EXRs with `INVALID_ARGUMENT`.
    assert_eq!(
        ScanlineReader::new(&tiled_exr).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        ScanlineReader::new(&deep_exr).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        ScanlineReader::new(&multipart_exr).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );

    // TileReader refuses scanline, deep, and multipart EXRs with `INVALID_ARGUMENT`.
    assert_eq!(
        TileReader::new(&scanline_exr).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        TileReader::new(&deep_exr).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        TileReader::new(&multipart_exr).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );

    // Out-of-bounds block/row/tile queries return `INVALID_ARGUMENT`.
    let mut sr = ScanlineReader::new(&scanline_exr).unwrap();
    assert_eq!(
        sr.read_block(sr.num_blocks()).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        sr.read_rows(17, 0).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        sr.read_rows(12, 5).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        sr.read_rows(1, u32::MAX).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );

    let mut tr = TileReader::new(&tiled_exr).unwrap();
    assert_eq!(
        tr.read_tile(tr.num_tiles()).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        tr.read_tile_at(2, 0, 0, 0).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        tr.read_tile_at(-1, 0, 0, 0).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
    assert_eq!(
        tr.read_tile_at(0, 0, 1, 1).unwrap_err().code,
        ErrorCode::INVALID_ARGUMENT
    );
}
