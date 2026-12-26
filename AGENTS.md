# tinyexr_nrp

> Pure, safe `#![no_std]`-ready Rust port of Syoyo Fujita's `tinyexr` v3.4.0 plus OpenEXR 3.5 DWAA/DWAB and ZFP compression, supporting scanlines, tiles, mip/rip levels, multipart, deep images, and streaming readers.

- **Stack:** Rust 2024 (MSRV 1.100, `#![no_std]` + `alloc`, `#![forbid(unsafe_code)]`, sister `miniz_nrp`, `openexr_nrp`, and optional `zfp_nrp` only)
- **Single Source of Truth:** This file and `.agents/` govern all coding agents. Check `.agents/handoff.md` (if present) and any local `AGENTS.md` in subdirectories you touch.

## Commands

| Task | Command |
| :--- | :--- |
| Install | `cargo fetch` |
| Dev | `cargo test --lib` |
| Single Test | `cargo test --test golden <test_name> -- --nocapture` |
| Affected / Package Test | `cargo test --lib` |
| Full Test | `cargo test --all-features && cargo test --no-default-features && cargo test --release --all-features` |
| Lint / Format | `cargo fmt --check && cargo clippy --all-targets --all-features -- -D warnings && cargo clippy --all-targets --no-default-features -- -D warnings && cargo doc --no-deps --all-features` |
| Typecheck | `cargo check --no-default-features --target thumbv7em-none-eabihf && cargo check --no-default-features --target wasm32-unknown-unknown && cargo check --no-default-features --features dwa,zfp` |
| Build | `cargo build --release` |

## Boundaries

| Policy | Scope |
| :--- | :--- |
| **Do freely** | Read code, trace callers/graphs, run local tests/linters/builds, make focused edits on a feature branch, and execute approved plans continuously to completion without pausing between subtasks (recording reversible `[ASSUMPTION]` defaults for optional user override instead of stalling). |
| **Ask first** | *(Unless already covered by an approved plan)* Add/upgrade dependencies, alter public APIs or DB schemas, rename/delete shared modules, change CI/infra, edit `AGENTS.md` or `.agents/`, merge PRs, or do broad refactors. |
| **Never do** | Push directly to `main`, pass `--no-verify`, force-push shared branches, commit secrets/env files, run unapproved destructive resets (`reset --hard`, `DROP`), weaken checks/characterization tests, imitate quarantined legacy code, or guess past 2 failed bug hypotheses. |

## Task-Tier Routing

| Tier | Scope | Required Rigor |
| :--- | :--- | :--- |
| **Tier 1** | Localized fix / 1–2 files | Edit directly, run single test + lint, atomic commit, report concisely. No ceremony. |
| **Tier 2** | Multi-file feature or refactor | **Multi-Agent Default (`agent-orchestration`):** Conductor freezes contracts (`orchestrate plan`) → parallel disjoint-lease Workers → `orchestrate verify` + Fresh-Context Two-Stage Verifier, affected suite, `sync-docs` if public surface changed, Draft PR *(phase-isolated sequential fallback if single-agent runtime)*. |
| **Tier 3** | Schema, auth, infra, architecture | Explicit approval upfront + **Mandatory Multi-Agent Pipeline:** `spec-feature`/`threat-model` + Wave 0 contracts → parallel isolated Workers (or Clean-Room Specifier/Builder) → `orchestrate verify` + Fresh-Context Two-Stage Verifier, full suite, `sync-docs`, Draft PR, log ADR (`record-decision`). |

## Canonical Examples vs. Legacy Quarantine

| Pattern | Canonical Reference (Mirror This) |
| :--- | :--- |
| Full-frame, multipart & deep `.exr` decoder/encoder | [`src/decode.rs`](./src/decode.rs) · [`src/encode.rs`](./src/encode.rs) · [`src/deep.rs`](./src/deep.rs) |
| PIZ, PXR24, B44/B44A & ZFP block codecs | [`src/piz.rs`](./src/piz.rs) · [`src/b44.rs`](./src/b44.rs) · [`src/zfp.rs`](./src/zfp.rs) |
| Streaming `ScanlineReader` & `TileReader` | [`src/stream.rs`](./src/stream.rs) |
| Golden parity & streaming test suites | [`tests/golden.rs`](./tests/golden.rs) · [`tests/stream.rs`](./tests/stream.rs) |

- **Legacy Quarantine (Do Not Imitate):** None (clean-room `#![forbid(unsafe_code)]` Rust 2024 port; keep `compare/` C/C++ reference harnesses strictly out of the published library crate).

## Known Landmines & Non-Obvious Rules

- **Bit-Identical Upstream Parity:** Output and damaged-input refusals must match `tinyexr` v3.4.0 (and OpenEXR 3.5 for DWAA/DWAB) byte-for-byte, while safely rejecting truncated/out-of-bounds files across golden corpora (`tests/`) and differential harnesses (`compare/`).
- **Strict `#![forbid(unsafe_code)]` & `#![no_std]`:** Enforced across library, tests, examples, and fuzz targets, and verified on `thumbv7em-none-eabihf` and `wasm32-unknown-unknown`. Deliberate C-matching narrowing casts are explicitly allowed in `Cargo.toml`—never replace codec arithmetic blindly without re-running golden tests.
- **Crate & Feature Discipline:** Keep parallel `std` encode/decode (`*_parallel`) byte-for-byte identical to single-threaded execution, restrict dependencies strictly to sister `*_nrp` crates, and test `--no-default-features`, `--features dwa`, `--features zfp`, and `--all-features`.

## On-Demand Context Hub

- **Rules & Skills Catalog:** [`.agents/INDEX.md`](./.agents/INDEX.md) *(skills under `.agents/skills/` are auto-discovered natively; read `INDEX.md` for all installed core, stack, and domain packs)*
- **Project Docs:** [`docs/architecture.md`](./docs/architecture.md) · [`docs/assurance-ledger.md`](./docs/assurance-ledger.md) · [`docs/decisions/`](./docs/decisions/0000-template.md) · [`.github/pull_request_template.md`](./.github/pull_request_template.md)
