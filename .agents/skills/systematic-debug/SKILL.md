---
name: systematic-debug
description: Use on unclear bugs, flaky tests, or failures surviving 2 hypotheses to reproduce, binary-bisect root causes, and lock a test.
---

# Systematic Debug

Isolate root causes methodically without thrashing or introducing speculative patches.

## Phase 1: Reproduce Reliably

1. Capture the exact failure signal (error message, exit code, stack trace, or failing assertion).
2. Create or run the smallest possible reproducer—ideally using the **Single Test** command from `AGENTS.md`.
3. Do not edit production code until you can reliably observe the failure.

## Phase 2: Bayesian Maximum-Entropy-Split Isolation

1. Read the failing code path and surrounding boundary inputs/state—do not assume what a helper returns without inspecting it.
2. **Bisect, never linearly guess:** Every diagnostic probe must split the remaining causal search space roughly in half (maximizing Shannon information gain):
   - *Temporal split:* Run `git bisect` to pinpoint the exact introducing commit.
   - *Seam binary search:* Probe the midpoint boundary (API edge, parser output, state transition) to rule out half the call path per check.
   - *Input shrinking (Zeller's `ddmin`):* Delta-debug or binary-shrink failing inputs/configs to the minimal reproducer.
3. Check `AGENTS.md` **Known Landmines** and `docs/decisions/TOMBSTONES.md` (if present) to avoid re-exploring already ruled-out branches.

## Phase 3: Falsifiable Hypotheses (2-Cycle Stop Rule)

1. State one clear, falsifiable hypothesis that maximizes information gain across remaining suspects: *"If X is the root cause, then probing/changing Y will produce Z (eliminating half the search space)."*
2. Test that single hypothesis cleanly (never bundle three speculative fixes at once).
3. **Stop Condition:** If **two consecutive hypotheses fail**, stop editing. Summarize:
   - What is verified true,
   - Which hypotheses were ruled out and why,
   - The most likely remaining suspects or missing diagnostic info—and ask the user before continuing.

## Phase 4: Minimal Fix & Regression Lock

1. Fix the underlying root cause (not just the symptom) with the smallest clean diff.
2. Add or keep a focused regression test that fails without the fix and passes with it.
3. Run the full relevant verification suite from `AGENTS.md`.
4. If the bug stemmed from a non-obvious environment, API, or architecture trap, invoke `compound-and-prune` to prevent future sessions from hitting it again.
