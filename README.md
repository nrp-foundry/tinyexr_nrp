# tinyexr_nrp

**OpenEXR files read and written in pure, safe Rust, bit-identical to tinyexr.**

**Overview** · [Guide](docs/guide.md) · [Verification](docs/verification.md) · [Performance](docs/performance.md)

---

tinyexr_nrp is a native Rust port of Syoyo Fujita's
[tinyexr](https://github.com/syoyo/tinyexr) v3.4.0. It writes the `.exr` files tinyexr
writes, byte for byte, reads the values tinyexr reads, and refuses the files tinyexr refuses,
with the same code and message. It also reads and writes DWAA and DWAB, which tinyexr does
not support, as OpenEXR does.

## Highlights

- **Every compression.** None, RLE, ZIPS, ZIP, PIZ, PXR24, B44 and B44A as tinyexr has them;
  DWAA and DWAB as OpenEXR 3.5 has them
  ([openexr_nrp](https://github.com/nrp-foundry/openexr_nrp), which also supplies the shared
  half-float, RLE and ZIP byte-predictor/interleave codecs); and the ZFP compression tinyexr
  adds with `TINYEXR_USE_ZFP` ([zfp_nrp](https://github.com/nrp-foundry/zfp_nrp)).

- **Every layout, full-frame or streamed.** Scanlines and tiles with mip and rip levels,
  files of several parts (`load_multipart_part` for selective single-part decoding), and deep
  images (`load_deep` and `save_deep`); halves, floats and 32-bit integers.
  `ScanlineReader` and `TileReader` decode arbitrary scanline bands or individual mip/rip
  tiles on demand while reusing internal scratch buffers.

- **Multi-threaded when wanted, `no_std + alloc` when needed.** With the default `std`
  feature, `load_rgba_parallel`, `load_image_parallel`, `save_floats_parallel` and
  `save_image_parallel` scale across threads while producing byte-for-byte identical `.exr`
  files. Disable default features for bare-metal `no_std + alloc` and WebAssembly targets.

- **Damaged files refused safely.** Where tinyexr would read past the end of a damaged file
  or stop, tinyexr_nrp refuses it.

- **Its own dependencies only:** [miniz_nrp](https://github.com/nrp-foundry/miniz_nrp) for
  zlib, [openexr_nrp](https://github.com/nrp-foundry/openexr_nrp), and optional
  [zfp_nrp](https://github.com/nrp-foundry/zfp_nrp). No C compiler, no build script.

- **No `unsafe` code.** Enforced by `#![forbid(unsafe_code)]`.

## Installation

```toml
[dependencies]
tinyexr_nrp = "0.5"
```

## Quick start

```rust
use tinyexr_nrp::{ScanlineReader, load_rgba, save_floats};

// An image of 16 by 16 pixels of RGBA floats.
let (width, height) = (16, 16);
let rgba: Vec<f32> = (0..width * height * 4).map(|i| i as f32 / 64.0).collect();

// Saved as floats (true would store halves), as tinyexr's SaveEXRToMemory writes it.
let file = save_floats(&rgba, width, height, 4, false).unwrap();
assert_eq!(&file[..4], &[0x76, 0x2f, 0x31, 0x01]);

// Read back as RGBA floats, or stream just a horizontal row window on demand.
let image = load_rgba(&file).unwrap();
assert_eq!((image.width, image.height), (width, height));
assert_eq!(image.data, rgba);

let mut reader = ScanlineReader::new(&file).unwrap();
let band = reader.read_rows(4, 6).unwrap();
assert_eq!((band.width, band.row_count), (16, 6));
```

`parse_version`, `parse_header` and `load_image` give the header and then every channel as
it is stored, or every tile of every level; `save_image` writes an image the same way, and
`ScanlineReader` and `TileReader` read individual blocks, row slices, or tiles without
decoding the whole image. The [Guide](docs/guide.md) covers these, files of several parts,
deep images and the compressions' settings.

## Cargo features

| Feature | Default | Description |
|---|---|---|
| `std` | Yes | File/stream helpers (`load_rgba_file`, `save_floats_file`, `read_from`, `write_to`) and deterministic multi-threaded chunk codecs (`*_parallel`). Disable for `no_std + alloc`. |
| `dwa` | Yes | DreamWorks Animation's lossy DWAA and DWAB codecs via `openexr_nrp/dwa`. |
| `zfp` | Yes | ZFP float block compression (`Compression::ZFP`, `ZfpSettings`) via `zfp_nrp`. |

## Licence

BSD 3-Clause, as tinyexr is; see [`LICENSE`](LICENSE), which keeps tinyexr's copyright
notices and those of the OpenEXR code it contains.

Bug reports and contributions are welcome, above all any file that tinyexr_nrp reads or
writes differently from tinyexr.
