---
name: spec-feature
description: Use before coding ambiguous or Tier 3 features to lock actors, non-goals, failure modes, and Given/When/Then criteria in 1 page.
---

# Lean Feature Spec Discovery

Eliminate silent guesswork before writing a single line of code—without heavy waterfall bureaucracy.

## When to Use

- The prompt is open-ended or under-specified (e.g., *"add role-based permissions"*, *"build sync"*).
- The task is Tier 3 (schema, auth, public API, protocol, or cross-cutting architecture).
- Skip for clear Tier 1 fixes or already-specified Tier 2 tasks.

## Steps

1. **Inspect Existing Constraints First:**
   - Check `AGENTS.md`, `docs/architecture.md`, and relevant Canonical Examples so you do not ask questions the codebase already answers.
2. **Ask 3–5 High-Leverage Clarifying Questions (Max):**
   Focus strictly on decisions that change architecture or behavior:
   - **Actors & Permissions:** Who/what triggers this and what are the trust boundaries?
   - **Non-Goals:** What is explicitly *out of scope* for this iteration?
   - **Failure & Edge Modes:** What should happen on invalid input, concurrency conflict, offline/timeout, or partial failure?
   - **Compatibility:** Does this alter any wire format, public API, CLI flag, or stored schema?
3. **Draft a Compact 1-Page Acceptance Spec (<= 35 lines):**
   - **Goal & Non-Goals** (3 bullets max)
   - **Walking-Skeleton Vertical Slice** (smallest runnable end-to-end slice crossing real layers/boundaries to prove wiring before expanding breadth)
   - **Interfaces / Contracts Touched** (API, CLI, schema, or module boundary)
   - **Executable Acceptance Criteria** (3–6 concrete `Given / When / Then` examples covering happy, boundary, and error paths)
   - **Verification Plan** (tests, PBT/mutation/audit checks)
4. **Brownfield Delta-Spec Format (`ADDED / MODIFIED / REMOVED`):**
   When changing an existing system, express exact behavioral deltas instead of rewriting whole system docs:
   - **`ADDED`:** New capabilities, endpoints, invariants, or error paths introduced by this change.
   - **`MODIFIED`:** Existing behaviors whose contract, inputs, outputs, or failure modes change (state *before → after* explicitly).
   - **`REMOVED`:** Deprecated flags, paths, or invariants being retired, plus migration/compatibility impact.
5. **Optional — Seed a Dependency-Aware Task DAG (Multi-Step Tier 2/3):**
   - For multi-slice features that span fresh sessions or parallel workers, decompose the spec into atomic tasks in `.agents/tasks.json` via `python .agents/interlinked.py tasks add --title "<slice>" --depends ...` so each slice exposes clear dependencies and unblocked execution order.
6. **Confirm & Hand Off to Continuous Execution:**
   - For Tier 3 or genuinely irreversible choices, wait for a single upfront sign-off on the acceptance criteria; for reversible details, state your `(Recommended)` default `[ASSUMPTION]` so the user can optionally override without stalling execution.
   - Once signed off (or clearly specified), that single approval authorizes continuous end-to-end execution of all defined slices through verification—do not re-pause between slices to ask permission.
   - For Tier 3 features crossing trust boundaries (auth, crypto, PII, external APIs, or agent/MCP integrations), run `threat-model` first.
   - Proceed directly to `plan-and-verify` (or `mutation-tdd` for spec-first Red-Green implementation).
