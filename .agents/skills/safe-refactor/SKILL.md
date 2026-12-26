---
name: safe-refactor
description: Use when refactoring legacy or high-blast-radius code to map impact, lock behavior with characterization tests, and slice safely.
---

# Safe Brownfield Refactoring

Modernize large or legacy codebases incrementally without breaking undocumented behavior that downstream callers rely on.

## Ground Rules

- **Never refactor untested legacy code blind:** Pin observed behavior *before* editing production logic.
- **Immutable Characterization Gate:** Once characterization tests pass against the *unmodified* code, never weaken or edit their assertions to force a refactor to pass. Any divergence requires explicit user review.
- **No Big-Bang Rewrites:** Extract and replace one vertical slice at a time (Strangler Fig pattern).

## Steps

1. **Map Blast Radius & Hidden Contracts (Structural First):**
   - Run `python .agents/interlinked.py impact --target . --files <csv>` alongside LSP (`find-references`, call hierarchy), workspace dependency tools (`cargo tree`, `nx graph`, `go list -deps`), or code-graph MCP tools (falling back to targeted `ripgrep`) to list reverse dependents, historical co-change partners, affected test files, trait/interface impls, serialized schemas, and side effects of the target module.
   - Check `AGENTS.md` for **Legacy Quarantine** notes and the target **Canonical Example** pattern.
2. **Write Characterization Tests Against Unmodified Code:**
   - Before touching production code, write focused characterization / golden-master tests covering normal inputs, boundary values, error returns, and existing quirks of the untouched module.
   - Run them using the **Single Test** command and verify 100% pass on the unmodified code.
3. **Isolate One Vertical Slice (Strangler Fig):**
   - Introduce a narrow seam, interface, facade, or feature flag isolating one clean slice.
   - Implement the modernized slice mirroring the repo's Canonical Example rather than adjacent legacy code.
4. **Verify Against the Immutable Gate & Affected Graph:**
   - Run the untouched characterization tests against the new implementation.
   - Run the **Affected / Package Test** command (plus lint/typecheck) to confirm zero downstream breakage across dependent modules.
5. **Fresh-Context Diff Review & Cutover:**
   - For multi-file or shared-interface refactors, have an isolated read-only verifier subagent (or fresh session) audit `git diff` against caller contracts.
   - Only remove the superseded legacy code path once all callers and characterization checks are green.
