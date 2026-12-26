# Agent Rules & Skills Index

> Load only the rules and skills relevant to your current task. Keep root `AGENTS.md` strictly under 100 lines by registering all stack packs, domain packs, and new skills here instead of inline in `AGENTS.md`. Enforce zero-token mechanical checks in [`.agents/fitness.json`](./fitness.json) and log ruled-out experiments in [`docs/decisions/TOMBSTONES.md`](../docs/decisions/TOMBSTONES.md).

## Core Rules (`.agents/rules/`)

- [`engineering.md`](./rules/engineering.md) — Deep modules, Functional Core / Imperative Shell, Rule of Three vs. knowledge-DRY, build-vs-buy minimalism, & fitness functions.
- [`agent-legibility.md`](./rules/agent-legibility.md) — The 7 Laws of Dual-Sympathy (Human + Agent) Code: LoB, literal grep-ability, inverted-pyramid files, & token efficiency.
- [`verification.md`](./rules/verification.md) — Evidence-based completion, `Single → Affected → Full` test progression, immutable characterization tests, and 2-hypothesis stop rule.
- [`security.md`](./rules/security.md) — OWASP ASVS 5.0 / NIST SSDF / CWE Top 25 defaults: boundary parsing, deny-by-default auth, resource bounds, and secrets hygiene.
- [`git-workflow.md`](./rules/git-workflow.md) — Protected `main`, worktrees, parallel ownership, atomic commits, zero AI co-author trailers, `.git-blame-ignore-revs`, & Draft PRs.
- [`documentation.md`](./rules/documentation.md) — Diátaxis separation, Google Style Guide voice, cognitive ergonomics, and same-PR code-to-docs parity.

## Core On-Demand Skills (`.agents/skills/`)

| Skill | When to Use |
| :--- | :--- |
| [`orient-codebase`](./skills/orient-codebase/SKILL.md) | Cold-start orientation (LSP/dep-graph first), `.agents/handoff.md`, & Tombstone ledger scan. |
| [`spec-feature`](./skills/spec-feature/SKILL.md) | Lean 1-page Given/When/Then spec & Walking-Skeleton vertical slice before ambiguous/Tier 3 builds. |
| [`threat-model`](./skills/threat-model/SKILL.md) | Shift-left STRIDE/LINDDUN & attack-tree modeling across trust boundaries, authz, keys, & Lethal Trifecta. |
| [`agent-orchestration`](./skills/agent-orchestration/SKILL.md) | Scale-invariant Contract-First Fan-Out/Fan-In (1 or N agents) & frontier verification patterns. |
| [`plan-and-verify`](./skills/plan-and-verify/SKILL.md) | Tier 2/3 planning, blast-radius check, & fresh-context Builder/Verifier review. |
| [`safe-refactor`](./skills/safe-refactor/SKILL.md) | Legacy/brownfield refactors: characterization tests, impact map, Strangler Fig slices. |
| [`systematic-debug`](./skills/systematic-debug/SKILL.md) | 4-phase root-cause debugging for unclear bugs or failures surviving 2 hypotheses. |
| [`convergent-audit`](./skills/convergent-audit/SKILL.md) | Bounded security & fault audit with deterministic gate, retraction pass, & sign-off. |
| [`performance-audit`](./skills/performance-audit/SKILL.md) | Measure-first bottleneck, algorithmic, & data-oriented optimization. |
| [`git-pr-workflow`](./skills/git-pr-workflow/SKILL.md) | Splitting diffs into atomic commits, PR slicing/stacking, & opening Draft PRs. |
| [`sync-docs`](./skills/sync-docs/SKILL.md) | Same-PR code-to-docs parity, Diátaxis authoring, & doctest/link verification. |
| [`compound-and-prune`](./skills/compound-and-prune/SKILL.md) | Capturing landmines, graduating rules to linters/fitness functions, & pruning bloat. |
| [`garbage-collect`](./skills/garbage-collect/SKILL.md) | Periodic entropy sweeps & doc-gardening via `interlinked.py doctor`, retiring expired landmines, & small cleanup PRs. |
| [`audit-context`](./skills/audit-context/SKILL.md) | Verifying commands, links, canonical examples, `INDEX.md`, & `<100`-line root budget. |
| [`session-handoff`](./skills/session-handoff/SKILL.md) | Writing a compact gitignored `.agents/handoff.md` before context rot or tool switches. |
| [`record-decision`](./skills/record-decision/SKILL.md) | Recording concise Architecture Decision Records (ADRs) in `docs/decisions/`. |

## Installed Stack & Domain Packs

- Stack Rule: [`rust.md`](./rules/rust.md) — Rust deterministic gates (Clippy, Miri, cargo-audit), unsafe/panic kill-list, fitness functions, and fuzz/PBT standards.
- Stack Rule: [`shell-and-automation.md`](./rules/shell-and-automation.md) — Shell, PowerShell, Make/Just, and GitHub Actions gates (`shellcheck`, `shfmt`, `PSScriptAnalyzer`, `actionlint`) and injection/quoting/strict-mode kill-list.
- Rule: [`numerical-and-dsp.md`](./rules/numerical-and-dsp.md) — IEEE 754 traps, FTZ/DAZ subnormals, numerical conditioning, cross-ISA determinism, & DSP filter stability.
- Skill: [`numerical-audit`](./skills/numerical-audit/SKILL.md) — Bounded verification of IEEE 754 edge inputs, conditioning/cancellation, cross-ISA determinism, & DSP stability.
- Rule: [`parsers-compilers-and-provers.md`](./rules/parsers-compilers-and-provers.md) — Fail-closed soundness, differential oracles, round-trip/idempotency/fixpoint laws, & zero-crash fuzzing.
- Skill: [`translator-verify`](./skills/translator-verify/SKILL.md) — Verify soundness negative tests, differential equivalence, determinism, fixpoints, & parser fuzz resilience.
- Rule: [`systems-and-hardware.md`](./rules/systems-and-hardware.md) — Zero-alloc real-time paths, binary/RAM/latency budgets, unsafe/FFI HAL quarantine, & ABI layout parity.
- Skill: [`realtime-budget-audit`](./skills/realtime-budget-audit/SKILL.md) — Measure and gate allocations, binary/RAM/CPU/GPU budgets, ABI assertions, & hardware validation layers.
- Rule: [`library-and-sdk-craft.md`](./rules/library-and-sdk-craft.md) — Public-surface minimalism, SemVer/additive features, MSRV matrix, C-ABI/SONAME stability, SPDX, & doctests.
- Rule: [`testing-architecture.md`](./rules/testing-architecture.md) — Anti-theater testing, Red-Green TDD, deterministic fakes, and 4-quadrant coverage.
- Skill: [`mutation-tdd`](./skills/mutation-tdd/SKILL.md) — Prove test teeth via Red-Green spec tests, mutation testing, and property/oracle checks.
- Rule: [`architecture-health.md`](./rules/architecture-health.md) — Deep modules, Parnas file splitting, pattern selection, & Day-1 Quality Ratchets.
- Skill: [`architecture-review`](./skills/architecture-review/SKILL.md) — Objective codebase health audit (complexity, duplication, dead code, layer boundaries).
- Skill: [`design-and-modularize`](./skills/design-and-modularize/SKILL.md) — Pattern Selection Matrix & Parnas/Connascence file-splitting criteria.
