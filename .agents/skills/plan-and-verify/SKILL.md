---
name: plan-and-verify
description: Use on Tier 2 multi-file and Tier 3 architectural tasks to map blast radius, plan upfront, verify incrementally, and review.
---

# Plan and Verify

Execute non-trivial changes reliably on both small and large codebases without over-engineering simple edits.

## Steps

1. **Confirm tier, scope, and blast radius:**
   - Identify the user goal, acceptance criteria, and likely files affected.
   - Check Canonical Examples, **Legacy Quarantine**, and any sharded subdirectory `AGENTS.md`.
   - **Deterministic Blast-Radius & Co-Change Impact:** Run `python .agents/interlinked.py impact --target . --files <csv>` (alongside LSP `find-references` or workspace dep-graphs) to deterministically find reverse dependents, historical co-change partners, and affected test files so producers, callers, and tests update atomically.
   - Surface ambiguous requirements or risky trade-offs *before* editing.
2. **Draft a compact plan & partition worker shards:**
   - Outline 3–6 ordered steps, target files, blast radius, and exact verification commands (single → affected → full).
   - **Default-On Multi-Agent Sharding (`agent-orchestration`):** When `multiAgentDefault` is enabled (the default) and the task spans `>= 2` independent modules/files, run `python .agents/interlinked.py orchestrate plan --target . --goal "<goal>" --files <csv> --write-tasks` to partition co-change-safe disjoint worker leases and freeze Wave 0 shared contracts first.
   - **Subtractive-LOC & Complexity Delta:** Identify dead code, obsolete flags, or redundant wrappers that can be deleted in the same change, and verify planned edits do not inflate cognitive complexity without justification.
   - For Tier 3 changes (schema, public API, auth, infra, new dependencies), obtain a single upfront approval on the plan before editing—once approved, every planned action inside that scope is pre-authorized.
   - If refactoring legacy or under-tested code, invoke `safe-refactor` to add characterization tests *before* editing production code.
3. **Execute continuously to completion (Approve Once + Non-Blocking Clarification):**
   - **No mid-plan polling:** Once the plan is defined or approved, execute every step and wave continuously through Step 5 (Two-Stage Verifier) and Step 6 (Evidence Report) without pausing between subtasks to ask *"should I continue?"*. Emit brief non-blocking progress updates between phases and immediately keep working.
   - **Non-blocking clarification on reversible ambiguities:** If a subtask needs clarification on a reversible decision, **never stall progress**—(a) continue executing all unblocked sibling tasks immediately, (b) proceed optimistically using the cleanest, narrowest recommended default isolated behind a clear constant/config/boundary, log it as `[ASSUMPTION]`, and (c) surface the optional clarification in your progress/final summary so the user can override it at any time without blocking delivery.
   - **Only 3 hard-blocker stop conditions** justify halting execution: (1) an *unplanned* irreversible/destructive action or constitution edit outside the approved plan, (2) a missing secret, credential, or external access you cannot resolve locally, or (3) hitting the **2-hypothesis stop condition** (even then, finish independent unblocked steps first).
   - For multi-shard Tier 2/3 tasks, dispatch Wave 1 implementation shards in parallel via isolated Worker subagents (or `.claude/agents/interlinked-worker.md`) strictly within their leased globs—falling back to phase-isolated sequential execution only when subagents are unavailable in the runtime.
   - Make focused edits mirroring Canonical Examples; never copy patterns from Legacy Quarantine or bundle drive-by refactors.
4. **Run verification & deterministic fan-in progression:**
   - Iterate with **Single Test**, then **Affected / Package Test** (on monorepos/workspaces), then run `python .agents/interlinked.py orchestrate verify --target .` (when orchestrated) and the full applicable check suite (tests, lint, typecheck, build) after final edits.
   - If two hypotheses fail on a stubborn error, stop guessing and switch to `systematic-debug`.
5. **Fresh-Context Two-Stage Verifier review (Two Mandatory Stages):**
   - For Tier 2/3 changes, spawn an independent read-only **Fresh-Context Two-Stage Verifier subagent** (or `.claude/agents/interlinked-verifier.md`, given only `git diff`, `AGENTS.md`, and the spec/acceptance criteria—falling back to a self-handoff fresh review pass only when subagents are unavailable in the runtime) to eliminate builder confirmation bias. Execute both stages strictly in order:
     - **Stage 1 — Spec Compliance (Binary `PASS` / `FAIL`):** Verify every requirement, acceptance criterion, and edge case against the spec/prompt with zero assumptions. If *any* requirement is missing, partial, or silently altered, **STOP and route back to the owning worker shard**—do not proceed to Stage 2.
     - **Stage 2 — Engineering, Security & Architecture Quality:** Only after Stage 1 passes, inspect `git diff` and `git diff --stat` to audit modularity, security boundaries, test oracle strength, stray debug logs, unintended edits, and invariant/complexity cleanliness. Enforce **diff-attributed reporting**: strictly separate **PR/Change findings** (verified against the base diff; blocking) from **Pre-existing issues** (logged strictly as follow-ups that never block sign-off).
   - If you hit a non-obvious trap or made a Tier 3 choice, invoke `compound-and-prune` or `record-decision`.
6. **Report with evidence (Change Guide style):**
   - For multi-file changes, present a comprehension-ordered **Change Guide** (narrative walkthrough of how and why changes connect, deduplicating already-landed work, rather than an alphabetical file dump), alongside blast radius checked, exact commands run with pass/fail status, and any open risks or non-blocking follow-ups.
