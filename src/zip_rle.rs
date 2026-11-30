//! The ZIP and RLE compression of OpenEXR: a port of `CompressZip`, `DecompressZip`,
//! `CompressRle` and `DecompressRle` of tinyexr v3.4.0 (`tinyexr.h`), delegating byte
//! reordering, `+128` delta prediction, and RLE run coding to `openexr_nrp` while keeping
//! `miniz_nrp` for zlib compression.
//!
//! Both reorder the bytes of a block first (every other byte to the front, the rest behind)
//! and store each byte as its difference from the one before, which is what makes smooth
//! pictures compress; a block that does not come out smaller is stored as it is.

use alloc::vec::Vec;
use miniz_nrp as miniz;
use openexr_nrp::{rle, zip};

/// Splits `src` into even-indexed and odd-indexed halves in `tmp_buf` and applies OpenEXR's
/// `+128` delta predictor via [`openexr_nrp::zip::predict_and_interleave`].
pub(crate) fn reorder_and_predict_into(src: &[u8], tmp_buf: &mut Vec<u8>) {
    tmp_buf.clear();
    tmp_buf.resize(src.len(), 0);
    zip::predict_and_interleave(src, tmp_buf);
}

/// The reordering and the differences that both compressors start with.
#[cfg(test)]
fn reorder_and_predict(src: &[u8]) -> Vec<u8> {
    let mut tmp_buf = Vec::new();
    reorder_and_predict_into(src, &mut tmp_buf);
    tmp_buf
}

/// What both decompressors end with: the differences summed up, and the bytes put back in
/// their order, into `dst`, via [`openexr_nrp::zip::deinterleave_and_reconstruct`].
pub(crate) fn unpredict_and_reorder(dst: &mut [u8], tmp_buf: &[u8]) {
    let size = tmp_buf.len();
    zip::deinterleave_and_reconstruct(tmp_buf, &mut dst[..size]);
}

/// `CompressZip` appending directly into `out_data`, reusing `tmp_buf` and `compressor` across
/// chunks.
pub(crate) fn compress_zip_into(
    src: &[u8],
    tmp_buf: &mut Vec<u8>,
    compressor: &mut miniz::Compressor,
    out_data: &mut Vec<u8>,
) {
    reorder_and_predict_into(src, tmp_buf);
    compressor.reset_with(&miniz::Options::default());
    compressor
        .compress(tmp_buf, miniz::Flush::Finish)
        .expect("freshly reset compressor");
    let compressed = compressor.output();
    // Use uncompressed data when compressed data is larger than uncompressed (Issue 40).
    if compressed.len() >= src.len() {
        out_data.extend_from_slice(src);
    } else {
        out_data.extend_from_slice(compressed);
    }
}

/// `DecompressZip` reusing `tmp_buf` across chunks.
pub(crate) fn decompress_zip_with_scratch(
    dst: &mut [u8],
    src: &[u8],
    tmp_buf: &mut Vec<u8>,
) -> Option<usize> {
    if dst.len() == src.len() {
        // Data is not compressed (Issue 40).
        dst.copy_from_slice(src);
        return Some(src.len());
    }
    miniz::decompress_into(src, miniz::Format::Zlib, dst.len(), tmp_buf).ok()?;
    unpredict_and_reorder(dst, tmp_buf);
    Some(tmp_buf.len())
}

/// `DecompressZip`: a block of as many bytes as `dst` holds into `dst`. The answer is how many
/// it held: a stream that holds fewer is taken, as the original takes it, and the rest of
/// `dst` is left as it was.
pub(crate) fn decompress_zip(dst: &mut [u8], src: &[u8]) -> Option<usize> {
    let mut tmp_buf = Vec::new();
    decompress_zip_with_scratch(dst, src, &mut tmp_buf)
}

/// `CompressRle` appending into `out_data`, reusing `tmp_buf`. Returns `false` where the
/// original fails (a block of no bytes).
pub(crate) fn compress_rle_into(src: &[u8], tmp_buf: &mut Vec<u8>, out_data: &mut Vec<u8>) -> bool {
    if src.is_empty() {
        return false;
    }
    reorder_and_predict_into(src, tmp_buf);
    let compressed = rle::compress(tmp_buf);
    if compressed.is_empty() {
        return false;
    }
    if compressed.len() >= src.len() {
        out_data.extend_from_slice(src);
    } else {
        out_data.extend_from_slice(&compressed);
    }
    true
}

/// `CompressRle`: a block run-length coded, or as it is if that is not smaller. `None` where
/// the original fails (a block of no bytes).
#[allow(dead_code)]
pub(crate) fn compress_rle(src: &[u8]) -> Option<Vec<u8>> {
    let mut tmp_buf = Vec::new();
    let mut out = Vec::new();
    compress_rle_into(src, &mut tmp_buf, &mut out).then_some(out)
}

/// `DecompressRle` reusing `tmp_buf` across chunks.
pub(crate) fn decompress_rle_with_scratch(
    dst: &mut [u8],
    uncompressed_size: usize,
    src: &[u8],
    tmp_buf: &mut Vec<u8>,
) -> bool {
    if uncompressed_size == src.len() {
        // Data is not compressed (Issue 40).
        dst[..src.len()].copy_from_slice(src);
        return true;
    }

    // Workaround for issue #112.
    if src.len() <= 2 {
        return false;
    }

    tmp_buf.clear();
    tmp_buf.resize(uncompressed_size, 0);
    if rle::decompress(src, tmp_buf).is_err() {
        return false;
    }
    unpredict_and_reorder(dst, tmp_buf);
    true
}

/// `DecompressRle`: a block of `uncompressed_size` bytes into `dst`.
pub(crate) fn decompress_rle(dst: &mut [u8], uncompressed_size: usize, src: &[u8]) -> bool {
    let mut tmp_buf = Vec::new();
    decompress_rle_with_scratch(dst, uncompressed_size, src, &mut tmp_buf)
}

#[cfg(test)]
mod tests {
    use super::*;
    use alloc::vec;

    #[test]
    fn vectorized_reorder_and_predict_round_trips_all_tail_lengths() {
        for len in [0, 1, 2, 3, 15, 16, 17, 31, 32, 33, 63, 64, 65, 129, 513] {
            let data: Vec<u8> = (0..len).map(|i| (i * 37 + 11) as u8).collect();
            let packed = reorder_and_predict(&data);
            let mut back = vec![0u8; len];
            unpredict_and_reorder(&mut back, &packed);
            assert_eq!(back, data, "len {len}");
        }
    }
}
