---
name: garbage-collect
description: Use periodically or post-release to sweep entropy via doctor, retiring expired landmines, dead links, and stale assurance SHAs.
---

# Garbage Collect (Entropy Sweeps & Doc-Gardening)

Keep code, docs, and agent context crisp through small, low-ceremony periodic maintenance sweeps rather than letting drift accumulate into painful rewrites.

## Steps

1. **Run Full Harness Health Diagnostics:**
   - Execute `python .agents/interlinked.py doctor --target .` and `python .agents/interlinked.py budget --target .` (combining `check`, `verify`, `budget`, `scan-skills`, and `guard`) to surface a prioritized Harness Health Score, context token floor, and concrete findings.
2. **Sweep & Reconcile Bounded Entropy:**
   - **Retire expired landmines & tombstones:** Delete or resolve `[retire-when: ...]` items whose trigger date or version has passed across `AGENTS.md`, sharded `AGENTS.md`, `.agents/rules/`, and `docs/decisions/TOMBSTONES.md`.
   - **Roll up pending fragments:** Consolidate pending `docs/fragments/` entries into their target changelog or decision document via `python .agents/interlinked.py fragment rollup --target . --into <doc.md>`.
   - **Refresh stale assurance evidence:** Update drifted commit SHAs or stale entries in `docs/assurance-ledger.md` only after re-verifying the affected checks.
   - **Prune dead surfaces:** Fix or remove broken internal doc links, orphaned references, unused exports, or obsolete prose rules already enforced by linters or `.agents/fitness.json`.
   - **Reconcile Declared-vs-Observed drift:** Align drifted commands, paths, or canonical examples with the current repository while preserving human-declared contracts (ask before altering declared policies).
3. **Ship a Strictly Scoped Cleanup Draft PR:**
   - Keep the sweep strictly bounded (**`<= 200` LOC** net diff, **zero** unrelated behavioral changes or opportunistic refactors).
   - Run the full applicable test/lint suite (e.g., via `python .agents/interlinked.py run --target . -- <cmd>`) and confirm `python .agents/interlinked.py doctor --target .` improves with zero regressions.
   - Open a concise cleanup Draft PR summarizing retired items, health score delta, and verification evidence.
