# Tombstone Ledger — Ruled-Out Designs & Optimizations

> Counterfactual failure memory. Record failed optimizations, rejected architectures, and rolled-back refactors here with concrete evidence so future sessions never waste turns re-trying dead ends.

## Entry Rules

- Record any design, optimization, or refactor that was tried, failed against measurable evidence, and rolled back.
- Keep each entry to **1 concise row** with observed evidence (benchmark, profile, error, or invariant failure) and a falsifiable **Revisit Only If** trigger (optionally append `[retire-when: YYYY-MM-DD]` for time-bound constraints so `interlinked.py check` flags expired entries automatically).
- Consult this file during `orient-codebase` and `systematic-debug` before proposing alternatives in the same subsystem.

## Ruled-Out Approaches

| Date | Ruled-Out Design / Optimization | Context / Constraint | Observed Failure Evidence | Revisit Only If |
| :--- | :--- | :--- | :--- | :--- |
| _YYYY-MM-DD_ | _Example: Custom lock-free ring buffer_ | _Multi-producer log batcher_ | _Benchmarked 14% slower than bounded channel under contention; failed concurrency stress test_ | _Producer count exceeds 64 threads and channel shows >10% CPU in profile_ |
