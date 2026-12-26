---
name: mutation-tdd
description: Use when building logic or hardening tests via spec-first Red-Green TDD, mutation testing, property invariants, and metamorphic oracles.
---

# Spec-First TDD & Mutation Hardening

Prove that tests actually catch real bugs rather than merely executing lines.

## Workflow A: Building New Logic (Strict Red -> Green -> Refactor)

1. **Write Executable Acceptance Criteria First:** List concrete input -> expected output and error cases from requirements (not from implementation details).
2. **Observe Red:** Write focused failing tests covering all 4 quadrants (happy, boundary/empty, error, idempotency/concurrency). Run the **Single Test** command and verify the test fails for the exact expected reason.
3. **Implement Minimal Green:** Write the cleanest implementation that satisfies the spec without altering test intent.
4. **Add Invariant / Oracle Proof:**
   - **Property-Based & Differential Oracles:** For parsers, codecs, state machines, or financial/security logic, add property-based checks or differential tests against a simple reference implementation.
   - **Metamorphic Oracles (No Closed-Form Expected Output):** When exact ground-truth outputs are infeasible or ambiguous (compilers, search/ranking, ML inference, physics simulations, DSP/audio/image filters), test **metamorphic relations**—invariant relationships between outputs under controlled input transforms:
     - *Permutations & Equivalence:* Input reordering, dead-code/alpha-renaming in compilers, or equivalent query rewrites preserve semantics/ranking invariants.
     - *Scaling, Shifting & Rotation:* Scaling/offsetting signals, rotating geometry, or unit conversions produce predictably scaled/invariant outputs within explicit tolerances.
     - *Monotonicity & Filtering:* Tightening a search filter or adding a constraint yields a subset of prior results; increasing input energy/weight respects monotonic bounds.

## Workflow B: Proving Existing Tests Have Teeth (Mutation Audit)

1. **Run Mutation Testing on the Target Slice:**
   - Rust: `cargo mutants --in-diff <diff>` or `cargo mutants --file <path>`
   - TypeScript/JS: `npx stryker run --incremental`
   - Python: `mutmut run --paths-to-mutate <path>`
   - Go: `gremlins unleash` · C/C++: `mull-runner`
   - **Zero-Tool Isolated Fallback (if dedicated runners are unavailable):** Create a detached `git worktree` or gitignored scratch copy (including required sibling fixture dirs), point the build cache to a **fresh target directory inside that isolated copy** *(never reuse a build dir across moved paths where compile-time manifest paths are baked in)*, apply 10-20 compile-safe semantic mutants against critical boundary/validation/soundness guards, record killed vs. surviving counts, and remove the isolated copy afterward.
2. **Triage Every Surviving Mutant:**
   - **Equivalent mutant** (semantically identical behavior): document and skip.
   - **Real survivor** (fault went undetected): exposed test blind spot!
3. **Kill Survivors Without Touching Production Code:**
   - Add or tighten assertions in the test suite until every real survivor is killed (unless a survivor exposes genuine dead/redundant production code—remove dead code cleanly).
4. **Report Objective Score:** State total mutants, killed count, equivalent count, and surviving count (target: `0` unexplained survivors on core domain logic).
