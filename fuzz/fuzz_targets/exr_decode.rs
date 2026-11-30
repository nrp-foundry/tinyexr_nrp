#![no_main]
#![forbid(unsafe_code)]

use libfuzzer_sys::fuzz_target;
use tinyexr_nrp::{
    ExrHeader, ScanlineReader, TileReader, is_exr, load_deep, load_image, load_image_as_tinyexr,
    load_multipart_images, load_multipart_part, load_rgba, parse_header, parse_multipart_headers,
    parse_version,
};

const MAX_FUZZ_PIXELS: i64 = 1 << 20;

fn header_within_fuzz_budget(header: &ExrHeader) -> bool {
    let w = i64::from(header.data_window.max_x) - i64::from(header.data_window.min_x) + 1;
    let h = i64::from(header.data_window.max_y) - i64::from(header.data_window.min_y) + 1;
    if w <= 0 || h <= 0 || w * h > MAX_FUZZ_PIXELS || header.channels.len() > 16 {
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

fuzz_target!(|data: &[u8]| {
    let _ = is_exr(data);
    let _ = load_deep(data);

    let Ok(version) = parse_version(data) else {
        return;
    };

    if version.multipart {
        if let Ok(mut headers) = parse_multipart_headers(version, data)
            && headers.len() <= 8
            && headers.iter().all(header_within_fuzz_budget)
        {
            let mut single = headers.clone();
            let _ = load_multipart_part(&mut single, 0, data);
            let _ = load_multipart_images(&mut headers, data);
        }
        return;
    }

    if let Ok(mut header) = parse_header(version, data)
        && header_within_fuzz_budget(&header)
    {
        let mut hdr_tiny = header.clone();
        let _ = load_image(&mut header, data);
        let _ = load_image_as_tinyexr(&mut hdr_tiny, data);
        let _ = load_rgba(data);

        if let Ok(mut sr) = ScanlineReader::new(data) {
            let _ = sr.read_block(0);
            let rows = sr.height().min(4);
            let _ = sr.read_rows(0, rows);
        }
        if let Ok(mut tr) = TileReader::new(data) {
            let _ = tr.read_tile(0);
            let _ = tr.read_tile_at(0, 0, 0, 0);
        }
    }
});
