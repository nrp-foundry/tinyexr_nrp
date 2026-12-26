# Architecture Overview — tinyexr_nrp

> Keep this document concise and high-signal so any engineer or coding agent can understand the system in one read. Update it when boundaries or data flows change.

## System Summary

Complete OpenEXR container and codec library in Safe Rust: `parts.rs`/`chunk.rs` validate headers and offsets, `decode.rs`/`encode.rs`/`deep.rs`/`stream.rs` handle scanline, tiled, multipart, deep, and band-streamed I/O, and `piz.rs`/`pxr24.rs`/`b44.rs`/`zip_rle.rs`/`zfp.rs` pair with `miniz_nrp` and `openexr_nrp`.

## Components & Boundaries

| Component | Location | Responsibility |
| :--- | :--- | :--- |
| _TBD_ | _TBD_ | _Populate as core modules are created._ |

## Key Invariants & Contracts

Only sister `*_nrp` dependencies, `#![forbid(unsafe_code)]`, `#![no_std]` + `alloc` support, thread-count-invariant deterministic `.exr` output, strict bounds checking on hostile chunk tables, and byte-for-byte parity with `tinyexr` v3.4.0.

## External Integrations & Data Stores

- _List external APIs, databases, queues, or third-party services as they are added._

## Decision History

Significant architectural choices are recorded in [`docs/decisions/`](./decisions/0000-template.md).
