//! End-user example demonstrating on-demand streaming decoding with [`ScanlineReader`] and
//! [`TileReader`].
//!
//! ```sh
//! cargo run --example stream_exr
//! cargo run --example stream_exr -- path/to/image.exr
//! ```

use tinyexr_nrp::{
    Box2i, ChannelData, ChannelInfo, Compression, ExrHeader, ExrImage, ExrTile, PixelType,
    ScanlineReader, TileLevelMode, TileReader, save_floats, save_image, tile_levels,
};

fn inspect_file(bytes: &[u8]) {
    if let Ok(mut sr) = ScanlineReader::new(bytes) {
        let crop_y = sr.height() / 4;
        let crop_h = (sr.height() - crop_y).min(16);
        let band = sr.read_rows(crop_y, crop_h).expect("valid scanline band");
        println!(
            "Scanline EXR: {}x{} ({:?}, {} lines/block, {} blocks) -> streamed rows {}..{} ({} channels)",
            sr.width(),
            sr.height(),
            sr.header().compression_type,
            sr.lines_per_block(),
            sr.num_blocks(),
            band.y_start,
            band.y_start + band.row_count,
            band.channels.len(),
        );
    } else if let Ok(mut tr) = TileReader::new(bytes) {
        let (w0, h0) = tr.level_dimensions(0, 0).expect("level 0");
        let tile = tr.read_tile_at(0, 0, 0, 0).expect("top-left tile");
        println!(
            "Tiled EXR: {}x{} ({:?}, {} total tiles across {} levels) -> streamed tile (0, 0) = {}x{}",
            w0,
            h0,
            tr.header().compression_type,
            tr.num_tiles(),
            tr.levels().len(),
            tile.width,
            tile.height,
        );
    } else {
        eprintln!("Provided file is not a single-part scanline or tiled EXR image.");
    }
}

fn demo_scanline_roi() {
    // Stream a 12-row region of interest out of a 128x96 ZIP-compressed scanline EXR
    // without decompressing the remaining scanline blocks.
    let (width, height) = (128, 96);
    let rgba: Vec<f32> = (0..(width * height * 4) as usize)
        .map(|i| ((i % 512) as f32) / 512.0)
        .collect();
    let scanline_exr = save_floats(&rgba, width, height, 4, true).expect("encode scanline EXR");

    let mut scan_reader = ScanlineReader::new(&scanline_exr).expect("open ScanlineReader");
    scan_reader
        .set_requested_pixel_types(vec![PixelType::FLOAT; scan_reader.header().channels.len()])
        .expect("request float channels");
    let roi = scan_reader
        .read_rows(28, 12)
        .expect("decode intersecting scanline blocks");
    let first_sample = roi.channels[0].as_f32_slice().expect("float slice")[0];
    println!(
        "ScanlineReader: {}x{} ({} blocks of {} lines) -> decoded ROI y={}..{} ({} values/channel, sample[0]={:.4})",
        scan_reader.width(),
        scan_reader.height(),
        scan_reader.num_blocks(),
        scan_reader.lines_per_block(),
        roi.y_start,
        roi.y_start + roi.row_count,
        roi.channels[0].len(),
        first_sample,
    );
}

fn demo_tile_mipmap() {
    // Fetch a single mipmap tile on demand from level (2, 2) of a 64x64 tiled EXR.
    let tiled_header = ExrHeader {
        data_window: Box2i {
            min_x: 0,
            min_y: 0,
            max_x: 63,
            max_y: 63,
        },
        tiled: true,
        tile_size_x: 16,
        tile_size_y: 16,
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
        compression_type: Compression::PIZ,
        ..ExrHeader::default()
    };
    let lvls = tile_levels(&tiled_header).expect("mipmap levels");
    let tiled_img = lvls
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
                        width: 16.min(l.width - ox * 16),
                        height: 16.min(l.height - oy * 16),
                        images: vec![ChannelData::Half(vec![0x3800; 256])],
                    }
                })
                .collect(),
            ..ExrImage::default()
        })
        .collect::<Vec<_>>()
        .into_iter()
        .rev()
        .reduce(|next, mut cur| {
            cur.next_level = Some(Box::new(next));
            cur
        })
        .expect("at least one level");
    let tiled_exr = save_image(&tiled_img, &tiled_header).expect("encode tiled EXR");

    let mut tile_reader = TileReader::new(&tiled_exr).expect("open TileReader");
    let (mip_w, mip_h) = tile_reader.level_dimensions(2, 2).expect("mip level 2");
    let mip_tile = tile_reader
        .read_tile_at(0, 0, 2, 2)
        .expect("decode single mip tile");
    println!(
        "TileReader: {} total tiles across {} mip levels -> level (2, 2) is {}x{}, tile (0, 0) is {}x{}",
        tile_reader.num_tiles(),
        tile_reader.levels().len(),
        mip_w,
        mip_h,
        mip_tile.width,
        mip_tile.height,
    );
}

fn main() {
    if let Some(path) = std::env::args().nth(1) {
        let bytes = std::fs::read(&path).expect("failed to read .exr file");
        inspect_file(&bytes);
    } else {
        demo_scanline_roi();
        demo_tile_mipmap();
    }
}
