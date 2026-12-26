---
name: architecture-review
description: Use on new or brownfield repos to audit cognitive complexity, duplication, dead code, module depth, and layer boundary ratchets.
---

# Objective Architecture & Health Review

Replace vague "is the code clean?" impressions with measured structural evidence and actionable ratchet thresholds.

## Ground Rules

- **Zero-Findings Permission:** If deterministic structural metrics pass thresholds and boundaries are clean, report **`PASS — Healthy Architecture`** without inventing stylistic churn.
- **No Unjustified Abstractions:** Never recommend splitting clean cohesive code into shallow wrappers or forcing premature DRY across <3 unrelated sites.

## Steps

1. **Run Objective Health Scanners:**
   - **Cognitive Complexity:** Run the stack's complexity linter (Clippy, ESLint/SonarJS, Ruff `C901`, `gocognit`, `clang-tidy`) and list functions exceeding `15`.
   - **Clone / Duplication Detection:** Run `npx jscpd .` (respecting `.gitignore`) to locate genuine copy-paste blocks vs. coincidental boilerplate. If `jscpd` or complexity scanners are unavailable, run a read-only local measurement script separating production vs. test LOC, counting lint suppressions (`#[allow(...)]`, `eslint-disable`, `# noqa`), and detecting sliding-window clones rather than skipping objective metrics.
   - **Dead Code & Unused Dependencies:** Run `knip` (TS/JS), `cargo clippy` / `cargo-udeps` (Rust), `vulture` (Python), or `deadcode` (Go).
   - **Boundary Fitness Check:** Run existing import/layer checks or inspect workspace dependency graphs (`cargo tree`, `nx graph`, `go list -deps`) for circular or inverted dependencies (e.g., core domain importing UI/DB).
2. **Inspect Structural Depth & Agent Token-Economy (Targeted Sample):**
   - Check recently changed or hotspot modules for: (a) mixed I/O inside pure business logic (violating Functional Core / Imperative Shell), (b) shallow pass-through wrapper chains, (c) flag-heavy premature abstractions, and (d) duplicated business rules.
   - **Token-Economy Audit (`agent-legibility.md`):** Flag public contracts buried at the bottom of large files (violating Inverted-Pyramid File Anatomy), dynamic string-assembled symbol lookups breaking literal grep-ability, junk-drawer `utils`/`helpers` dumping grounds, and commented-out dead code inflating context reads.
3. **Deliver Ratchet Action Plan:**
   - Group findings strictly into **Structural Blockers** (layer inversions, circular deps, extreme complexity >25), **Ratchet Cleanup** (dead code, confirmed rule duplication, lint-suppression debt), and **CI Ratchet Config** (one-way downward thresholds on complexity, clones, and lint suppressions so metrics never regress).
