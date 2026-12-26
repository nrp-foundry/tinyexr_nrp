---
description: Delta-only structural health and Day-1 Quality Ratchet standards extending core engineering.md with Parnas/Connascence file splitting, pattern selection, cognitive complexity caps, clone detection, and dead-code elimination.
---

# Architecture Health & Day-1 Quality Ratchet

> Extends core [`engineering.md`](./engineering.md) (deep modules, Functional Core / Imperative Shell, Knowledge-DRY vs. Rule of Three, and unrepresentable illegal states) with concrete modularization and quantitative ratchet gates.

- **Scientific file splitting (Parnas + Connascence):** Split files by distinct *design secrets* (independent change axes, trust/I/O/`unsafe` boundaries, or disjoint parallel ownership)—never by arbitrary line counts, and never when splitting forces private internals `pub` or breaks a single change vector. Refactor strongest dynamic connascence down to weakest static connascence (`design-and-modularize`).
- **Right pattern for the problem shape:** Match the paradigm to the domain (ADTs/Typestate for finite states, Sans-I/O for protocols, Functional Core/Imperative Shell for apps, Data-Oriented/SoA for hot loops, Bounded Channels/Actors for concurrency, Immutable Pipelines for translators) via `design-and-modularize`.
- **Day-1 Quality Ratchet (One-Way Gate):** Configure automated baselines on Commit #1 (or baseline current brownfield debt) so no PR may ever regress:
  - **Cognitive Complexity:** Keep functions `<= 10–15` (Clippy, ESLint/SonarJS, Ruff `C901`, `gocognit`, `clang-tidy`).
  - **Duplication / Clone Ceiling:** Track real copy-paste duplication mechanically with `jscpd` while respecting **Knowledge-DRY** and **Rule of Three**.
  - **Zero Dead Code & Suppression Ratchet:** Eliminate unused files, exports, branches, and dependencies (`knip`, `cargo-udeps`/`dead_code`, `vulture`, `deadcode`), and enforce a one-way downward cap on lint suppressions.
  - **Architectural Fitness Functions:** Enforce module/layer import directions mechanically in CI.
