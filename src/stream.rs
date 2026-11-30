//! Streaming and on-demand region/tile decoders ([`ScanlineReader`] and [`TileReader`]) for
//! single-part OpenEXR images in memory.
//!
//! Both readers parse the version header, image header, and chunk offset table once in `new()`
//! without allocating or decompressing pixel buffers, then reuse internal codec scratch
//! buffers across subsequent `read_*` calls.

use alloc::{format, vec::Vec};

use super::chunk::{
    DIMENSION_THRESHOLD, EXR_VERSION_SIZE, MAX_TILED_IMAGE_BYTES, OffsetData, TileLevel,
    decode_one_tile, finish_tiled_level, is_any_offsets_are_invalid, level_index,
    num_scanline_blocks, precalculate_tile_info, read_offset, reconstruct_line_offsets,
    reconstruct_tile_offsets, tile_levels, tile_offsets_shape,
};
use super::decode::{
    ChannelViewMut, DecodeScratch, allocate_image, compute_channel_layout,
    decode_pixel_data_with_scratch, decoded_bytes_per_pixel,
};
use super::zfp::ZfpParam;
#[cfg(feature = "zfp")]
use super::zfp::find_zfp_compression_param;
use super::{
    ChannelData, Compression, ErrorCode, ExrError, ExrHeader, ExrTile, LineOrder, PixelType,
    parse_header, parse_version,
};

/// Decoded scanlines returned by [`ScanlineReader::read_block`] or [`ScanlineReader::read_rows`].
#[derive(Clone, Debug, PartialEq)]
pub struct ScanlineBlock {
    /// Zero-based starting row index from the top of `data_window` (`0..height`).
    pub y_start: u32,
    /// Width of each scanline in pixels.
    pub width: u32,
    /// Number of scanlines in this block (`0..=height`).
    pub row_count: u32,
    /// Decoded channel planes in [`ExrHeader::channels`] order, each holding `width * row_count`
    /// values.
    pub channels: Vec<ChannelData>,
}

/// Validated scanline chunk span inside `bytes`.
#[derive(Clone, Copy)]
struct ScanlineChunkSpan {
    y_start: u32,
    row_count: u32,
    block_index: usize,
    data_ptr: usize,
    data_len: usize,
}

/// On-demand scanline block and row-window reader for single-part scanline `.exr` files.
///
/// Parses the 8-byte version header, [`ExrHeader`], and scanline chunk offset table once on
/// construction without decoding any pixel data, and reuses internal codec scratch contexts
/// across [`read_block`](Self::read_block) and [`read_rows`](Self::read_rows) calls.
pub struct ScanlineReader<'a> {
    bytes: &'a [u8],
    header: ExrHeader,
    width: u32,
    height: u32,
    lines_per_block: u32,
    offsets: Vec<u64>,
    channel_offset_list: Vec<usize>,
    pixel_data_size: usize,
    zfp: Option<ZfpParam>,
    scratch: DecodeScratch,
    block_scratch: Vec<ChannelData>,
}

impl core::fmt::Debug for ScanlineReader<'_> {
    fn fmt(&self, f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        f.debug_struct("ScanlineReader")
            .field("width", &self.width)
            .field("height", &self.height)
            .field("lines_per_block", &self.lines_per_block)
            .field("num_blocks", &self.offsets.len())
            .finish_non_exhaustive()
    }
}

impl<'a> ScanlineReader<'a> {
    /// Parses the version, scanline header, and chunk offset table of `bytes` without decoding
    /// pixels.
    ///
    /// # Errors
    ///
    /// - [`ErrorCode::INVALID_ARGUMENT`] if `bytes` has a tiled, deep (`non_image`), or
    ///   multipart header.
    /// - Any [`ExrError`] returned by [`parse_version`], [`parse_header`], or offset-table
    ///   validation on damaged or unsupported headers.
    pub fn new(bytes: &'a [u8]) -> Result<Self, ExrError> {
        let version = parse_version(bytes).map_err(|code| {
            ExrError::new(
                code,
                format!("Failed to parse EXR version. code({})", code.0),
            )
        })?;
        if version.tiled || version.non_image || version.multipart {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "ScanlineReader requires a single-part scanline EXR file.\n",
            ));
        }

        let header = parse_header(version, bytes)?;
        if header.tiled || header.non_image || header.multipart {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "ScanlineReader requires a single-part scanline EXR file.\n",
            ));
        }
        if bytes.len() <= EXR_VERSION_SIZE {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Insufficient data size in offset table.",
            ));
        }

        let (width, height) = validate_data_window(&header)?;
        let num_channels = header.channels.len() as u64;
        let total_samples = u64::from(width)
            .wrapping_mul(u64::from(height))
            .wrapping_mul(num_channels);
        if total_samples == 0 || total_samples >= 0x0040_0000_0000 {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                format!(
                    "Image data size is zero or too large: width = {width}, height = {height}, channels = {num_channels}\n"
                ),
            ));
        }

        let Some((channel_offset_list, pixel_data_size)) = compute_channel_layout(&header.channels)
        else {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Failed to compute channel layout.\n",
            ));
        };
        if decoded_bytes_per_pixel(&header.channels, &header.requested_pixel_types).is_none() {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Invalid channel or requested pixel types.\n",
            ));
        }

        let zfp = resolve_zfp_param(&header)?;
        let lines_per_block = num_scanline_blocks(header.compression_type, false) as u32;

        let Some(mut marker) = (header.header_len as usize).checked_add(EXR_VERSION_SIZE) else {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Insufficient data size in offset table.",
            ));
        };
        let num_blocks = if header.chunk_count > 0 {
            header.chunk_count as usize
        } else {
            (height as usize).div_ceil(lines_per_block as usize)
        };

        let mut offsets = Vec::new();
        for _ in 0..num_blocks {
            offsets.push(read_offset(bytes, &mut marker)?);
        }
        if offsets.iter().any(|&offset| offset as i64 <= 0)
            && !reconstruct_line_offsets(&mut offsets, bytes, marker)
        {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Cannot reconstruct lineOffset table in DecodeEXRImage.",
            ));
        }

        Ok(Self {
            bytes,
            header,
            width,
            height,
            lines_per_block,
            offsets,
            channel_offset_list,
            pixel_data_size: pixel_data_size as usize,
            zfp,
            scratch: DecodeScratch::default(),
            block_scratch: Vec::new(),
        })
    }

    /// Borrows the parsed [`ExrHeader`] of this scanline image.
    #[must_use]
    pub fn header(&self) -> &ExrHeader {
        &self.header
    }

    /// Updates the output [`PixelType`] requested for each channel (for example, converting
    /// stored [`PixelType::HALF`] channels to [`PixelType::FLOAT`] on decode).
    ///
    /// # Errors
    ///
    /// Returns [`ErrorCode::INVALID_ARGUMENT`] if `requested_pixel_types.len()` does not match
    /// `self.header().channels.len()` or asks for an unsupported conversion.
    pub fn set_requested_pixel_types(
        &mut self,
        requested_pixel_types: Vec<PixelType>,
    ) -> Result<(), ExrError> {
        if decoded_bytes_per_pixel(&self.header.channels, &requested_pixel_types).is_none() {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "Invalid requested_pixel_types for header channels.\n",
            ));
        }
        self.header.pixel_types.clone_from(&requested_pixel_types);
        self.header.requested_pixel_types = requested_pixel_types;
        self.block_scratch.clear();
        Ok(())
    }

    /// Width of the image's `data_window` in pixels.
    #[must_use]
    pub fn width(&self) -> u32 {
        self.width
    }

    /// Height of the image's `data_window` in pixels.
    #[must_use]
    pub fn height(&self) -> u32 {
        self.height
    }

    /// Maximum number of scanlines stored per compressed chunk for this header's compression.
    #[must_use]
    pub fn lines_per_block(&self) -> u32 {
        self.lines_per_block
    }

    /// Total number of scanline chunks in the offset table.
    #[must_use]
    pub fn num_blocks(&self) -> usize {
        self.offsets.len()
    }

    /// Decodes the single scanline chunk at `block_index` (`0..self.num_blocks()`).
    ///
    /// # Errors
    ///
    /// - [`ErrorCode::INVALID_ARGUMENT`] if `block_index >= self.num_blocks()`.
    /// - [`ErrorCode::INVALID_DATA`] if the chunk header or compressed pixel payload is
    ///   corrupted or out of bounds.
    pub fn read_block(&mut self, block_index: usize) -> Result<ScanlineBlock, ExrError> {
        if block_index >= self.offsets.len() {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "Scanline block index out of range.\n",
            ));
        }
        let span = self.parse_block_span(block_index)?;
        let Some(mut channels) = allocate_image(
            &self.header.channels,
            &self.header.requested_pixel_types,
            self.width as i32,
            span.row_count as i32,
        ) else {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Failed to allocate memory for scanline block.\n",
            ));
        };
        if !self.decode_span_into(&span, &mut channels) {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Invalid/Corrupted data found when decoding pixels.\n",
            ));
        }
        Ok(ScanlineBlock {
            y_start: span.y_start,
            width: self.width,
            row_count: span.row_count,
            channels,
        })
    }

    /// Decodes only the scanline chunks intersecting `y_start..y_start + row_count` (`0`-based
    /// from the top of `data_window`) and returns the exact `row_count` scanlines across all
    /// channels, reusing internal codec scratch buffers.
    ///
    /// # Errors
    ///
    /// - [`ErrorCode::INVALID_ARGUMENT`] if `y_start + row_count` overflows or exceeds
    ///   [`height()`](Self::height).
    /// - [`ErrorCode::INVALID_DATA`] if any intersecting scanline chunk is damaged or cannot
    ///   be allocated.
    pub fn read_rows(&mut self, y_start: u32, row_count: u32) -> Result<ScanlineBlock, ExrError> {
        let Some(y_end) = y_start
            .checked_add(row_count)
            .filter(|&end| end <= self.height)
        else {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "Requested scanline row range exceeds image height.\n",
            ));
        };

        let Some(mut out_channels) = allocate_image(
            &self.header.channels,
            &self.header.requested_pixel_types,
            self.width as i32,
            row_count as i32,
        ) else {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Failed to allocate memory for requested scanline rows.\n",
            ));
        };

        if row_count == 0 {
            return Ok(ScanlineBlock {
                y_start,
                width: self.width,
                row_count: 0,
                channels: out_channels,
            });
        }

        let spans = self.collect_intersecting_spans(y_start, y_end)?;
        let can_direct_band = self
            .header
            .channels
            .iter()
            .all(|ch| ch.x_sampling <= 1 && ch.y_sampling <= 1);

        for span in spans {
            self.decode_span_into_band(&span, y_start, y_end, can_direct_band, &mut out_channels)?;
        }

        Ok(ScanlineBlock {
            y_start,
            width: self.width,
            row_count,
            channels: out_channels,
        })
    }

    fn decode_span_into_band(
        &mut self,
        span: &ScanlineChunkSpan,
        y_start: u32,
        y_end: u32,
        can_direct_band: bool,
        out_channels: &mut [ChannelData],
    ) -> Result<(), ExrError> {
        let width_usize = self.width as usize;
        let span_end = span.y_start + span.row_count;
        if can_direct_band && span.y_start >= y_start && span_end <= y_end {
            // Entire block falls inside `[y_start, y_end)`: decode straight into the
            // target slice of `out_channels` with zero intermediate copy.
            let dst_y0 = (span.y_start - y_start) as usize;
            let elem_start = dst_y0 * width_usize;
            let elem_len = (span.row_count as usize) * width_usize;
            let mut views: Vec<ChannelViewMut<'_>> = out_channels
                .iter_mut()
                .map(|ch| slice_channel_view_mut(ch, elem_start, elem_len))
                .collect();
            if !decode_pixel_data_with_scratch(
                &mut views,
                &self.header.requested_pixel_types,
                &self.bytes[span.data_ptr..],
                span.data_len,
                self.header.compression_type,
                LineOrder::INCREASING_Y,
                self.width as i32,
                span.row_count as i32,
                self.width as i32,
                0,
                0,
                span.row_count as i32,
                self.pixel_data_size,
                &self.header.channels,
                &self.channel_offset_list,
                self.zfp.as_ref(),
                false,
                &mut self.scratch,
            ) {
                return Err(ExrError::new(
                    ErrorCode::INVALID_DATA,
                    "Invalid/Corrupted data found when decoding pixels.\n",
                ));
            }
            return Ok(());
        }

        // Partial boundary block (or subsampled channel): decode into reusable
        // `self.block_scratch` and copy the overlapping row slice.
        self.prepare_block_scratch(span.row_count)?;
        let mut tmp = core::mem::take(&mut self.block_scratch);
        let ok = self.decode_span_into(span, &mut tmp);
        if !ok {
            self.block_scratch = tmp;
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Invalid/Corrupted data found when decoding pixels.\n",
            ));
        }
        let clip_y0 = span.y_start.max(y_start);
        let clip_y1 = span_end.min(y_end);
        let src_row0 = (clip_y0 - span.y_start) as usize;
        let dst_row0 = (clip_y0 - y_start) as usize;
        let copy_rows = (clip_y1 - clip_y0) as usize;
        copy_channel_rows(
            &tmp,
            out_channels,
            width_usize,
            src_row0,
            dst_row0,
            copy_rows,
        );
        self.block_scratch = tmp;
        Ok(())
    }

    fn parse_block_span(&self, block_index: usize) -> Result<ScanlineChunkSpan, ExrError> {
        let invalid = || {
            ExrError::new(
                ErrorCode::INVALID_DATA,
                "Invalid/Corrupted data found when decoding pixels.\n",
            )
        };
        let size = self.bytes.len();
        let offset = self.offsets[block_index];
        if offset.checked_add(8).is_none_or(|end| end > size as u64) {
            return Err(invalid());
        }
        let ptr = offset as usize;
        let raw_line_no = i32::from_le_bytes([
            self.bytes[ptr],
            self.bytes[ptr + 1],
            self.bytes[ptr + 2],
            self.bytes[ptr + 3],
        ]);
        let data_len = i32::from_le_bytes([
            self.bytes[ptr + 4],
            self.bytes[ptr + 5],
            self.bytes[ptr + 6],
            self.bytes[ptr + 7],
        ]);
        let data_size = size - (ptr + 8);
        if data_len <= 0
            || (data_len as usize) > data_size
            || !(-(2 << 20)..=(2 << 20)).contains(&raw_line_no)
        {
            return Err(invalid());
        }
        let end_line_no = raw_line_no
            .wrapping_add(self.lines_per_block as i32)
            .min(self.header.data_window.max_y.wrapping_add(1));
        let num_lines = end_line_no.wrapping_sub(raw_line_no);
        if num_lines <= 0 {
            return Err(invalid());
        }
        let lno = i64::from(raw_line_no) - i64::from(self.header.data_window.min_y);
        if lno < 0 || lno > i64::from(i32::MAX) {
            return Err(invalid());
        }
        let y_start = if self.header.compression_type == Compression::NONE {
            let Ok(y_u32) = u32::try_from(block_index) else {
                return Err(invalid());
            };
            y_u32
        } else {
            lno as u32
        };
        let row_count = num_lines as u32;
        if y_start
            .checked_add(row_count)
            .is_none_or(|end| end > self.height)
        {
            return Err(invalid());
        }
        Ok(ScanlineChunkSpan {
            y_start,
            row_count,
            block_index,
            data_ptr: ptr + 8,
            data_len: data_len as usize,
        })
    }

    fn collect_intersecting_spans(
        &self,
        y_start: u32,
        y_end: u32,
    ) -> Result<Vec<ScanlineChunkSpan>, ExrError> {
        if self.offsets.is_empty() {
            return Ok(Vec::new());
        }

        // Fast O(intersecting_blocks) direct indexing for Compression::NONE (1 row per chunk
        // indexed directly by chunk slot) and standard INCREASING_Y scanline files.
        if self.header.compression_type == Compression::NONE {
            let b0 = y_start as usize;
            let b1 = (y_end as usize).min(self.offsets.len());
            let mut spans = Vec::with_capacity(b1.saturating_sub(b0));
            for b in b0..b1 {
                spans.push(self.parse_block_span(b)?);
            }
            return Ok(spans);
        }

        let expected_blocks = (self.height as usize).div_ceil(self.lines_per_block as usize);
        if self.header.line_order == LineOrder::INCREASING_Y
            && self.offsets.len() == expected_blocks
        {
            let b0 = (y_start / self.lines_per_block) as usize;
            let b1 = ((y_end - 1) / self.lines_per_block) as usize;
            let mut spans = Vec::with_capacity(b1 - b0 + 1);
            let mut sequential = true;
            for b in b0..=b1 {
                let span = self.parse_block_span(b)?;
                let expected_y = (b as u32) * self.lines_per_block;
                let expected_rows = self.lines_per_block.min(self.height - expected_y);
                if span.y_start != expected_y || span.row_count != expected_rows {
                    sequential = false;
                    break;
                }
                spans.push(span);
            }
            if sequential {
                return Ok(spans);
            }
        }

        // General path (`DECREASING_Y`, `RANDOM_Y`, or non-sequential chunk layouts): inspect
        // the 8-byte chunk headers without decompressing non-intersecting blocks.
        let mut spans = Vec::new();
        for b in 0..self.offsets.len() {
            let span = self.parse_block_span(b)?;
            if span.y_start < y_end && span.y_start + span.row_count > y_start {
                spans.push(span);
            }
        }
        Ok(spans)
    }

    fn prepare_block_scratch(&mut self, row_count: u32) -> Result<(), ExrError> {
        let Some(needed) = (self.width as usize).checked_mul(row_count as usize) else {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Scanline block dimensions overflow.\n",
            ));
        };
        if self.block_scratch.len() != self.header.channels.len() {
            let Some(fresh) = allocate_image(
                &self.header.channels,
                &self.header.requested_pixel_types,
                self.width as i32,
                row_count as i32,
            ) else {
                return Err(ExrError::new(
                    ErrorCode::INVALID_DATA,
                    "Failed to allocate memory for scanline block.\n",
                ));
            };
            self.block_scratch = fresh;
            return Ok(());
        }
        for ch in &mut self.block_scratch {
            match ch {
                ChannelData::Uint(v) => {
                    v.clear();
                    v.try_reserve(needed).map_err(|_| {
                        ExrError::new(
                            ErrorCode::INVALID_DATA,
                            "Failed to allocate memory for scanline block.\n",
                        )
                    })?;
                    v.resize(needed, 0);
                }
                ChannelData::Half(v) => {
                    v.clear();
                    v.try_reserve(needed).map_err(|_| {
                        ExrError::new(
                            ErrorCode::INVALID_DATA,
                            "Failed to allocate memory for scanline block.\n",
                        )
                    })?;
                    v.resize(needed, 0);
                }
                ChannelData::Float(v) => {
                    v.clear();
                    v.try_reserve(needed).map_err(|_| {
                        ExrError::new(
                            ErrorCode::INVALID_DATA,
                            "Failed to allocate memory for scanline block.\n",
                        )
                    })?;
                    v.resize(needed, 0.0);
                }
            }
        }
        Ok(())
    }

    fn decode_span_into(&mut self, span: &ScanlineChunkSpan, dst: &mut [ChannelData]) -> bool {
        let _ = span.block_index;
        let mut views: Vec<ChannelViewMut<'_>> =
            dst.iter_mut().map(ChannelData::as_view_mut).collect();
        decode_pixel_data_with_scratch(
            &mut views,
            &self.header.requested_pixel_types,
            &self.bytes[span.data_ptr..],
            span.data_len,
            self.header.compression_type,
            LineOrder::INCREASING_Y,
            self.width as i32,
            span.row_count as i32,
            self.width as i32,
            0,
            0,
            span.row_count as i32,
            self.pixel_data_size,
            &self.header.channels,
            &self.channel_offset_list,
            self.zfp.as_ref(),
            false,
            &mut self.scratch,
        )
    }
}

/// On-demand single-tile and mip/rip-level reader for single-part tiled `.exr` files.
///
/// Parses the tiled header, level dimensions, and chunk offset table once on construction
/// without decoding all tiles, and reuses internal codec scratch contexts across
/// [`read_tile`](Self::read_tile) and [`read_tile_at`](Self::read_tile_at) calls.
pub struct TileReader<'a> {
    bytes: &'a [u8],
    header: ExrHeader,
    levels: Vec<TileLevel>,
    level_chunk_starts: Vec<usize>,
    total_tiles: usize,
    offset_data: OffsetData,
    channel_offset_list: Vec<usize>,
    pixel_data_size: i32,
    bytes_per_tile: usize,
    zfp: Option<ZfpParam>,
    scratch: DecodeScratch,
}

impl core::fmt::Debug for TileReader<'_> {
    fn fmt(&self, f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        f.debug_struct("TileReader")
            .field("levels", &self.levels.len())
            .field("num_tiles", &self.total_tiles)
            .finish_non_exhaustive()
    }
}

impl<'a> TileReader<'a> {
    /// Parses the version, tiled header, level dimensions, and tile offset table of `bytes`
    /// without decoding tiles.
    ///
    /// # Errors
    ///
    /// - [`ErrorCode::INVALID_ARGUMENT`] if `bytes` is a scanline, deep (`non_image`), or
    ///   multipart `.exr` file.
    /// - Any [`ExrError`] returned by [`parse_version`], [`parse_header`], or tile/offset-table
    ///   validation on damaged or unsupported headers.
    pub fn new(bytes: &'a [u8]) -> Result<Self, ExrError> {
        let version = parse_version(bytes).map_err(|code| {
            ExrError::new(
                code,
                format!("Failed to parse EXR version. code({})", code.0),
            )
        })?;
        if !version.tiled || version.non_image || version.multipart {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "TileReader requires a single-part tiled EXR file.\n",
            ));
        }

        let header = parse_header(version, bytes)?;
        if !header.tiled || header.non_image || header.multipart {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "TileReader requires a single-part tiled EXR file.\n",
            ));
        }
        if bytes.len() <= EXR_VERSION_SIZE {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Insufficient data size in offset table.",
            ));
        }

        let _ = validate_data_window(&header)?;
        validate_tile_dimensions(&header)?;

        let Some((channel_offset_list, pixel_data_size)) = compute_channel_layout(&header.channels)
        else {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Failed to compute channel layout.\n",
            ));
        };
        let Some(bytes_per_tile) = compute_bytes_per_tile(&header, &header.requested_pixel_types)
        else {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Invalid tile dimensions or channel pixel types.\n",
            ));
        };

        let zfp = resolve_zfp_param(&header)?;
        let (levels, offset_data) = load_tile_levels_and_offsets(bytes, &header)?;
        let (level_chunk_starts, total_tiles) = compute_level_chunk_starts(&levels)?;

        Ok(Self {
            bytes,
            header,
            levels,
            level_chunk_starts,
            total_tiles,
            offset_data,
            channel_offset_list,
            pixel_data_size,
            bytes_per_tile,
            zfp,
            scratch: DecodeScratch::default(),
        })
    }

    /// Borrows the parsed [`ExrHeader`] of this tiled image.
    #[must_use]
    pub fn header(&self) -> &ExrHeader {
        &self.header
    }

    /// Updates the output [`PixelType`] requested for each channel (for example, converting
    /// stored [`PixelType::HALF`] channels to [`PixelType::FLOAT`] on decode).
    ///
    /// # Errors
    ///
    /// Returns [`ErrorCode::INVALID_ARGUMENT`] if `requested_pixel_types.len()` does not match
    /// `self.header().channels.len()` or asks for an unsupported conversion.
    pub fn set_requested_pixel_types(
        &mut self,
        requested_pixel_types: Vec<PixelType>,
    ) -> Result<(), ExrError> {
        let Some(bytes_per_tile) = compute_bytes_per_tile(&self.header, &requested_pixel_types)
        else {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "Invalid requested_pixel_types for header channels.\n",
            ));
        };
        self.header.pixel_types.clone_from(&requested_pixel_types);
        self.header.requested_pixel_types = requested_pixel_types;
        self.bytes_per_tile = bytes_per_tile;
        Ok(())
    }

    /// Returns the precomputed [`TileLevel`] descriptors of this tiled image in level order.
    #[must_use]
    pub fn levels(&self) -> &[TileLevel] {
        &self.levels
    }

    /// Total number of tiles across all mip or rip levels in the offset table.
    #[must_use]
    pub fn num_tiles(&self) -> usize {
        self.total_tiles
    }

    /// Returns the `(width, height)` pixel dimensions of mip/rip level `(lx, ly)`, or `None`
    /// if `(lx, ly)` is not a valid level of this image.
    #[must_use]
    pub fn level_dimensions(&self, lx: i32, ly: i32) -> Option<(u32, u32)> {
        let lvl = self
            .levels
            .iter()
            .find(|l| l.level_x == lx && l.level_y == ly)?;
        Some((lvl.width as u32, lvl.height as u32))
    }

    /// Decodes the single tile at flat offset-table `chunk_index` (`0..self.num_tiles()`).
    ///
    /// # Errors
    ///
    /// - [`ErrorCode::INVALID_ARGUMENT`] if `chunk_index >= self.num_tiles()`.
    /// - [`ErrorCode::INVALID_DATA`] if the tile's chunk header or compressed payload is
    ///   corrupted or exceeds the single-tile memory bound.
    pub fn read_tile(&mut self, chunk_index: usize) -> Result<ExrTile, ExrError> {
        if chunk_index >= self.total_tiles {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "Tile chunk index out of range.\n",
            ));
        }
        let lvl_pos = self
            .level_chunk_starts
            .partition_point(|&start| start <= chunk_index)
            - 1;
        let local_idx = (chunk_index - self.level_chunk_starts[lvl_pos]) as i32;
        self.decode_level_slot(lvl_pos, local_idx)
    }

    /// Decodes only the single tile at `(tile_x, tile_y)` within mip/rip level
    /// `(level_x, level_y)`.
    ///
    /// # Errors
    ///
    /// - [`ErrorCode::INVALID_ARGUMENT`] if `(level_x, level_y)` is not a valid level or
    ///   `(tile_x, tile_y)` is outside `0..num_x_tiles` / `0..num_y_tiles` for that level.
    /// - [`ErrorCode::INVALID_DATA`] if the tile cannot be located in the level or its payload
    ///   is damaged.
    pub fn read_tile_at(
        &mut self,
        tile_x: i32,
        tile_y: i32,
        level_x: i32,
        level_y: i32,
    ) -> Result<ExrTile, ExrError> {
        let Some(lvl_pos) = self
            .levels
            .iter()
            .position(|l| l.level_x == level_x && l.level_y == level_y)
        else {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "Tile level coordinates out of range.\n",
            ));
        };
        let lvl = self.levels[lvl_pos];
        if tile_x < 0 || tile_x >= lvl.num_x_tiles || tile_y < 0 || tile_y >= lvl.num_y_tiles {
            return Err(ExrError::new(
                ErrorCode::INVALID_ARGUMENT,
                "Tile coordinates out of range for level.\n",
            ));
        }

        let level_idx = level_index(
            level_x,
            level_y,
            self.header.tile_level_mode,
            self.offset_data.num_x_levels,
        );
        let Some(level_offsets) = self.offset_data.offsets.get(level_idx as usize) else {
            return Err(ErrorCode::INVALID_DATA.into());
        };

        let direct_slot = tile_y * lvl.num_x_tiles + tile_x;
        let slot = if self.slot_matches_coords(
            level_offsets,
            lvl.num_x_tiles,
            direct_slot,
            tile_x,
            tile_y,
        ) {
            direct_slot
        } else if let Some(found) = self.find_slot_in_level(
            level_offsets,
            lvl.num_x_tiles,
            lvl.num_y_tiles,
            tile_x,
            tile_y,
        ) {
            found
        } else {
            // Fall through to `decode_level_slot` on `direct_slot` if truncated, otherwise
            // report missing tile coordinates.
            if level_offsets
                .get(tile_y as usize)
                .and_then(|r| r.get(tile_x as usize))
                .is_some_and(|&off| {
                    off.checked_add(20)
                        .is_none_or(|end| end > self.bytes.len() as u64)
                })
            {
                direct_slot
            } else {
                return Err(ExrError::new(
                    ErrorCode::INVALID_DATA,
                    "Failed to decode tile data.\n",
                ));
            }
        };

        self.decode_level_slot(lvl_pos, slot)
    }

    fn slot_matches_coords(
        &self,
        level_offsets: &[Vec<u64>],
        num_x_tiles: i32,
        slot: i32,
        tile_x: i32,
        tile_y: i32,
    ) -> bool {
        let sx = (slot % num_x_tiles) as usize;
        let sy = (slot / num_x_tiles) as usize;
        let Some(&offset) = level_offsets.get(sy).and_then(|row| row.get(sx)) else {
            return false;
        };
        if offset
            .checked_add(20)
            .is_none_or(|end| end > self.bytes.len() as u64)
        {
            return false;
        }
        let at = offset as usize;
        let tx = i32::from_le_bytes([
            self.bytes[at],
            self.bytes[at + 1],
            self.bytes[at + 2],
            self.bytes[at + 3],
        ]);
        let ty = i32::from_le_bytes([
            self.bytes[at + 4],
            self.bytes[at + 5],
            self.bytes[at + 6],
            self.bytes[at + 7],
        ]);
        tx == tile_x && ty == tile_y
    }

    fn find_slot_in_level(
        &self,
        level_offsets: &[Vec<u64>],
        num_x_tiles: i32,
        num_y_tiles: i32,
        tile_x: i32,
        tile_y: i32,
    ) -> Option<i32> {
        let count = num_x_tiles.checked_mul(num_y_tiles)?;
        (0..count).find(|&slot| {
            self.slot_matches_coords(level_offsets, num_x_tiles, slot, tile_x, tile_y)
        })
    }

    fn decode_level_slot(&mut self, lvl_pos: usize, slot: i32) -> Result<ExrTile, ExrError> {
        if self.bytes_per_tile > MAX_TILED_IMAGE_BYTES {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Tiled image data size is too large.\n",
            ));
        }
        let lvl = self.levels[lvl_pos];
        let level_idx = level_index(
            lvl.level_x,
            lvl.level_y,
            self.header.tile_level_mode,
            self.offset_data.num_x_levels,
        );
        let Some(level_offsets) = self.offset_data.offsets.get(level_idx as usize) else {
            return Err(ErrorCode::INVALID_DATA.into());
        };
        let (tile, error_flag) = decode_one_tile(
            slot,
            lvl.num_x_tiles,
            lvl.level_x,
            lvl.level_y,
            lvl.width,
            lvl.height,
            true,
            &self.header,
            level_offsets,
            &self.channel_offset_list,
            self.pixel_data_size,
            self.bytes,
            self.zfp.as_ref(),
            false,
            &mut self.scratch,
        );
        finish_tiled_level(error_flag)?;
        Ok(tile)
    }
}

fn validate_tile_dimensions(header: &ExrHeader) -> Result<(), ExrError> {
    if header.tile_size_x < 0 {
        return Err(ExrError::new(
            ErrorCode::INVALID_HEADER,
            format!("Invalid tile size x : {}\n", header.tile_size_x),
        ));
    }
    if header.tile_size_y < 0 {
        return Err(ExrError::new(
            ErrorCode::INVALID_HEADER,
            format!("Invalid tile size y : {}\n", header.tile_size_y),
        ));
    }
    if i64::from(header.tile_size_x) > DIMENSION_THRESHOLD {
        return Err(ExrError::new(
            ErrorCode::INVALID_DATA,
            "tile width too large.",
        ));
    }
    if i64::from(header.tile_size_y) > DIMENSION_THRESHOLD {
        return Err(ExrError::new(
            ErrorCode::INVALID_DATA,
            "tile height too large.",
        ));
    }
    Ok(())
}

fn load_tile_levels_and_offsets(
    bytes: &[u8],
    header: &ExrHeader,
) -> Result<(Vec<TileLevel>, OffsetData), ExrError> {
    let Some((num_x_tiles, num_y_tiles)) = precalculate_tile_info(header) else {
        return Err(ExrError::new(
            ErrorCode::INVALID_DATA,
            "Failed to precalculate tile info.",
        ));
    };
    let Some(levels) = tile_levels(header) else {
        return Err(ExrError::new(
            ErrorCode::INVALID_DATA,
            "Failed to precalculate tile info.",
        ));
    };
    if levels
        .iter()
        .any(|l| l.width < 1 || l.height < 1 || l.num_x_tiles < 1 || l.num_y_tiles < 1)
    {
        return Err(ExrError::new(
            ErrorCode::INVALID_DATA,
            "Invalid tile level dimensions.",
        ));
    }

    let mut offset_data = OffsetData::default();
    let (shape, num_blocks) =
        tile_offsets_shape(&mut offset_data, header, &num_x_tiles, &num_y_tiles);
    if num_blocks <= 0 || (header.chunk_count > 0 && header.chunk_count != num_blocks) {
        return Err(ExrError::new(
            ErrorCode::INVALID_DATA,
            "Invalid offset table size.",
        ));
    }

    let Some(mut marker) = (header.header_len as usize).checked_add(EXR_VERSION_SIZE) else {
        return Err(ExrError::new(
            ErrorCode::INVALID_DATA,
            "Insufficient data size in offset table.",
        ));
    };
    for &(rows, columns) in &shape {
        let mut level = Vec::new();
        for _dy in 0..rows {
            let mut row = Vec::new();
            for _dx in 0..columns {
                row.push(read_offset(bytes, &mut marker)?);
            }
            level.push(row);
        }
        offset_data.offsets.push(level);
    }
    if is_any_offsets_are_invalid(&offset_data)
        && !reconstruct_tile_offsets(&mut offset_data, header, bytes, marker, false, false)
    {
        return Err(ExrError::new(
            ErrorCode::INVALID_DATA,
            "Invalid Tile Offsets data.",
        ));
    }
    Ok((levels, offset_data))
}

fn compute_level_chunk_starts(levels: &[TileLevel]) -> Result<(Vec<usize>, usize), ExrError> {
    let mut level_chunk_starts = Vec::with_capacity(levels.len());
    let mut total_tiles = 0usize;
    for lvl in levels {
        level_chunk_starts.push(total_tiles);
        let Some(level_count) = (lvl.num_x_tiles as usize)
            .checked_mul(lvl.num_y_tiles as usize)
            .and_then(|n| total_tiles.checked_add(n))
        else {
            return Err(ExrError::new(
                ErrorCode::INVALID_DATA,
                "Invalid offset table size.",
            ));
        };
        total_tiles = level_count;
    }
    Ok((level_chunk_starts, total_tiles))
}

fn validate_data_window(header: &ExrHeader) -> Result<(u32, u32), ExrError> {
    let fail = |message: &str| Err(ExrError::new(ErrorCode::INVALID_DATA, message));
    if header.data_window.max_x < header.data_window.min_x
        || header
            .data_window
            .max_x
            .wrapping_sub(header.data_window.min_x)
            == i32::MAX
    {
        return fail("Invalid data width value");
    }
    let data_width = i64::from(header.data_window.max_x) - i64::from(header.data_window.min_x) + 1;
    if data_width <= 0 {
        return fail("Invalid data window width value");
    }
    if header.data_window.max_y < header.data_window.min_y
        || header
            .data_window
            .max_y
            .wrapping_sub(header.data_window.min_y)
            == i32::MAX
    {
        return fail("Invalid data height value");
    }
    let data_height = i64::from(header.data_window.max_y) - i64::from(header.data_window.min_y) + 1;
    if data_height <= 0 {
        return fail("Invalid data window height value");
    }
    if data_width > DIMENSION_THRESHOLD {
        return fail("data width too large.");
    }
    if data_height > DIMENSION_THRESHOLD {
        return fail("data height too large.");
    }
    Ok((data_width as u32, data_height as u32))
}

fn resolve_zfp_param(header: &ExrHeader) -> Result<Option<ZfpParam>, ExrError> {
    if header.compression_type == Compression::ZFP {
        #[cfg(not(feature = "zfp"))]
        {
            Err(ExrError::new(
                ErrorCode::UNSUPPORTED_FEATURE,
                "ZFP compression requires the `zfp` Cargo feature.\n",
            ))
        }
        #[cfg(feature = "zfp")]
        {
            let param = find_zfp_compression_param(&header.custom_attributes)
                .map_err(|message| ExrError::new(ErrorCode::INVALID_HEADER, message))?;
            Ok(Some(param))
        }
    } else {
        Ok(None)
    }
}

fn compute_bytes_per_tile(header: &ExrHeader, requested: &[PixelType]) -> Option<usize> {
    let bpp = decoded_bytes_per_pixel(&header.channels, requested)?;
    let tx = usize::try_from(header.tile_size_x).ok()?;
    let ty = usize::try_from(header.tile_size_y).ok()?;
    tx.checked_mul(ty)?.checked_mul(bpp)
}

fn slice_channel_view_mut(ch: &mut ChannelData, start: usize, len: usize) -> ChannelViewMut<'_> {
    match ch {
        ChannelData::Uint(v) => ChannelViewMut::Uint(&mut v[start..start + len]),
        ChannelData::Half(v) => ChannelViewMut::Half(&mut v[start..start + len]),
        ChannelData::Float(v) => ChannelViewMut::Float(&mut v[start..start + len]),
    }
}

fn copy_channel_rows(
    src: &[ChannelData],
    dst: &mut [ChannelData],
    width: usize,
    src_row0: usize,
    dst_row0: usize,
    copy_rows: usize,
) {
    let src_start = src_row0 * width;
    let dst_start = dst_row0 * width;
    let count = copy_rows * width;
    for (s, d) in src.iter().zip(dst.iter_mut()) {
        match (s, d) {
            (ChannelData::Uint(sv), ChannelData::Uint(dv)) => {
                dv[dst_start..dst_start + count].copy_from_slice(&sv[src_start..src_start + count]);
            }
            (ChannelData::Half(sv), ChannelData::Half(dv)) => {
                dv[dst_start..dst_start + count].copy_from_slice(&sv[src_start..src_start + count]);
            }
            (ChannelData::Float(sv), ChannelData::Float(dv)) => {
                dv[dst_start..dst_start + count].copy_from_slice(&sv[src_start..src_start + count]);
            }
            _ => {}
        }
    }
}
