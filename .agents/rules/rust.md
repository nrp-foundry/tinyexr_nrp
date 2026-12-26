---
description: High-assurance Rust standards covering deterministic gates (Clippy, Miri, cargo-audit), compiler-assisted change design, ownership/callback/async cancellation safety, workspace lint inheritance and unsafe quarantine, fast dev profiles, benchmark feature isolation, single-binary integration tests, and fuzz/PBT testing.
---

# Rust Assurance Standards

## Deterministic Gates (Run Before Semantic Audit)
- **Compiler & Linter:** `cargo clippy --all-targets --all-features -- -D warnings` and `cargo fmt --all -- --check`.
- **Supply Chain:** `cargo audit` and `cargo deny check` (vulnerabilities, yanked crates, licenses). In offline/read-only sandboxes, run `cargo deny --offline check bans licenses sources`; note that `[bans] allow-wildcard-paths = true` only covers `publish = false` workspace crates (publishable members need explicit `version = "..."`).
- **Undefined Behavior:** Run `cargo +nightly miri test` on any crate containing `unsafe` or FFI code.
- **Fast Iteration & Baseline Sweeps:** Use `cargo test <test_name> -- --nocapture` during iteration, `--no-fail-fast` on workspace-wide baseline runs (so one failing crate does not mask others), and consider `cargo test --release` on compute-heavy crypto/ZK/simulation suites when `[profile.release] overflow-checks = true`.

## Rust Kill-List (Forbid in Production Paths)
- **Panic-free production code:** Never use `.unwrap()`, `.expect()`, `panic!()`, `todo!()`, or unchecked slice indexing (`arr[i]`) on untrusted or runtime-derived data; propagate typed errors via `?` and `.get(...)`.
- **Workspace lint inheritance & `unsafe` quarantine:** Inherit `[lints] workspace = true` across every workspace member with `unsafe_code = "forbid"` by default; isolate unavoidable FFI, OS, or benchmarked hot-path `unsafe` to explicitly designated crates or modules where every `unsafe` block carries a `// SAFETY:` comment proving the exact preconditions upheld by callers.
- **Checked arithmetic & conversions:** Never use lossy `as` casts on untrusted sizes/indices; use `TryFrom`/`TryInto` and `.checked_*` / `.saturating_*` arithmetic.
- **Async executor hygiene:** Never hold a `std::sync::Mutex` guard across an `.await` point, and never run blocking filesystem/CPU/network calls directly on an async worker thread (offload via `spawn_blocking`).
- **Path & command safety:** Canonicalize untrusted paths against an allowed base directory (`canonicalize` + `starts_with`), and pass arguments separately to `std::process::Command` (never shell-concatenate).
- **No silent lint suppressions:** Prefer `#[expect(lint, reason = "...")]` over `#[allow(...)]` so stale suppressions fail automatically when fixed. Do not slap `#[allow(clippy::too_many_lines)]`, `#[allow(dead_code)]`, or broad `#[allow(...)]` onto new/modified code just to pass `-D warnings`—extract a helper or remove dead code instead.

## Designing for Compiler-Assisted Change
- **Exhaustive domain matching:** Prefer exhaustive `match` on internal domain enums—avoid `matches!`, `if let`, or wildcard `_` arms wherever adding a new variant requires an explicit decision.
- **Whole-struct destructuring:** Destructure every field explicitly (`field: _`, never `..`) in handwritten `PartialEq`, `Hash`, cache keys, conversions, and diffs so adding a field causes a compile error at every site that must account for it.
- **Required internal trait methods & exhaustive `cfg_select!`:** Prefer required trait methods over silent default `None` implementations on internal traits so new implementors cannot forget overrides; use `cfg_select!` with an explicit `_` fallback arm instead of parallel `#[cfg(...)]` + `#[cfg(not(any(...)))]` blocks.

## Ownership, Callbacks & Async Cancellation Safety
- **Narrow helper capabilities:** Pass only the exact bounds, values, or sub-handles a helper needs rather than threading broad mutable contexts (`&mut Window`, `&mut App`) through leaf logic.
- **Re-entrancy-safe callbacks & state transitions:** Finish all state transitions and drop `RefCell` borrows or lock guards before invoking user/observer callbacks; avoid `Option::take()` + later restore patterns whenever an early return or re-entrant callback could observe the empty slot.
- **Async generation/request-ID fencing:** Tag concurrent or replaceable async requests with monotonic generation/request IDs verified after `.await` so stale completions cannot overwrite newer state—explicitly test both *cancel-A-while-B-pending* and *A-finishes-after-B*.
- **Soundness & release-build parity:** Never put required side effects or invariant-maintaining work inside `debug_assert!`, and do not mark a function `unsafe fn` solely because its body contains an `unsafe` block—mark `unsafe fn` only when callers must uphold extra safety preconditions.

## Verification, Fitness Functions & Efficiency
- **Architectural Fitness Functions:** Enforce module/layer boundaries via workspace crate DAGs in `Cargo.toml`, `[workspace.lints]` (`clippy::unwrap_used`, `unsafe_code`), `clippy.toml` `disallowed-types` (e.g., banning `HashMap`/`HashSet` in deterministic crates), and `cargo-deny` crate bans; inspect blast radius with `cargo tree -i <crate>` and iterate via `cargo test -p <crate>` before full workspace runs.
- **Windows & Sandbox Execution Hygiene:** If host `CARGO_TARGET_DIR` or `TMP`/`TEMP` fail with `Access is denied`, redirect them into a gitignored workspace folder. When invoking MSVC `vcvars64.bat` via `cmd /c`, always quote `set "VAR=VAL"` (prevents trailing-space corruption before `&&`), never chain `&&` after `if not exist` inside `cmd /c` (create dirs first), and run `cargo fmt` without `vcvars64.bat`.
- **Fast dev profiles & benchmark feature isolation:** Speed dev builds with `split-debuginfo = "unpacked"`, `debug = "limited"` (keeping full symbols in a separate `[profile.dbg]`), and `[profile.dev.package]` `opt-level = 3` for heavy proc-macro or parsing dependencies. Strictly isolate `bench-support` from `test-support` features and verify zero leakage via `cargo tree -e normal,build,dev,features`.
- **Single integration-test binary (`tests/it/main.rs`):** Consolidate crate integration tests under a single `tests/it/main.rs` entry point (with submodules) instead of many top-level `tests/*.rs` files so Cargo compiles and links one test binary per crate (5–10x faster link times and far lower `target/` disk usage).
- **Fuzz & Property-Based Testing:** Use `proptest` for parsers, codecs, and state machines, and `cargo-fuzz` (`libFuzzer`) on any parser consuming untrusted bytes.
- **Measure before optimizing:** Avoid premature `clone()` micro-elimination that complicates lifetimes; profile first (`cargo bench` / `criterion` / flamegraph) and focus on algorithmic complexity, lock contention, and unbounded allocations (`Vec::with_capacity` with explicit caps on untrusted lengths).
