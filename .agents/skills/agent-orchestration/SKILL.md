---
name: agent-orchestration
description: Use on Tier 2/3 multi-file or parallel worktree tasks to run Conductor sharding, disjoint-lease Workers, and Two-Stage Verifiers.
---

# Scale-Invariant Agentic Orchestration

Apply the simplest deterministic workflow that fits the task—keep Tier 1 localized edits single-agent with zero spawn overhead, and default Tier 2 and Tier 3 tasks to structured multi-agent orchestration whenever the host supports subagents.

## Ground Rules: Workflows Before Autonomy

- Prefer **predefined, verifiable workflows** (fixed stage gates + mechanical file leases + deterministic checks) over open-ended autonomy.
- **Default-On for Tier 2/3 (`multiAgentDefault: true`):** Fan out across isolated subagents when available; degrade seamlessly to phase-isolated sequential passes on single-agent CLI runtimes.
- **Dependent-Steps Anti-Pattern:** Keep strictly sequential, tightly dependent steps inside one thread rather than paying subagent spawn and handoff overhead; fan out only when shards can progress independently.
- **No Silent Model Fallback & Invocation Gating:** When a verifier or worker role pins a specific model, fail explicitly if that model is unavailable—never silently downgrade to a weaker model. For high-stakes human-triggered skills, use optional YAML frontmatter flags `disable-model-invocation: true` and `user-invocable: true` so agents cannot self-trigger irreversible flows.
- **Approve Once, Execute Continuously (Non-Blocking Clarification):** Once a plan or task DAG is defined/approved, drive **Wave 0 → Wave 1 Workers → Fan-In Gate → Wave 2 Two-Stage Verifier → Final Verification** end-to-end without pausing between phases, waves, or DAG nodes to ask permission. If a shard hits a reversible ambiguity, never stall the pipeline: run unblocked shards immediately, proceed with an isolated `[ASSUMPTION]` recommended default, and surface optional override choices non-blockingly in the summary. Pause a shard *only* for hard blockers (unplanned irreversible/destructive scope, missing secret/access, 2-hypothesis stop, or >2 failed Verifier cycles) while finishing all unblocked shards.

## Canonical Tier 2/3 Pipeline: Conductor → Disjoint Workers → Two-Stage Gatekeeper

Runs identically across **N parallel subagents / git worktrees** OR **1 phase-isolated sequential agent**:

1. **Phase 1 — Conductor & Wave 0 Contracts:**
   - Run `python .agents/interlinked.py orchestrate plan --target . --goal "<goal>" --files <csv> --write-tasks` to partition work into non-overlapping worker glob leases (respecting `impact` + temporal `cochange` coupling so coupled files stay in the same shard).
   - Lock narrow public types/traits/schemas and Given/When/Then acceptance criteria (`spec-feature`), author red-gate spec/attack tests where applicable, and commit/land **Wave 0 shared contracts first** before fanning out so workers never fight over shared interfaces or lockfiles.
2. **Phase 2 — Wave 1 Parallel Disjoint Workers:**
   - Spawn isolated fresh-context subagents (or `.claude/agents/interlinked-worker.md`) using the generated `<25`-line Worker Briefs.
   - Each worker edits **strictly inside its leased globs** (enforced via `tasks claim --id <id> --owner <agent> --owner-pid <pid> --files "<globs>"` so process-coupled lease liveness prevents crashed workers from orphaning leases), iterates `Single → Affected` checks under backpressure via `python .agents/interlinked.py run --target . -- <cmd>`, and closes its shard with `python .agents/interlinked.py tasks done --id <id> --evidence "<commands & pass summary>"`.
   - **Parallel Build-Lock Isolation:** In compiled workspaces (Cargo, CMake, Gradle, Bazel), assign each worker a private build directory (e.g., `CARGO_TARGET_DIR=build/wN-target`) OR enforce a **Single-Writer Build Lock** (workers run format/static hygiene while the Conductor runs unified compile/test verification).
   - **Conflict-Free Parallel Recording:** Log per-shard notes or decisions via `python .agents/interlinked.py fragment new --title "..."` instead of shared append-only markdown files.
3. **Phase 3 — Explicit Merge & Deterministic Fan-In Gate:**
   - **Explicit Merge Over Auto-Merge:** For isolated worker worktrees, inspect a pre-merge diff preview (`git diff --stat` / conflict check) and explicitly merge verified shards into the integration branch—never auto-merge worker branches blindly.
   - Run `python .agents/interlinked.py orchestrate verify --target .` to mechanically enforce zero lease escapes, all worker tasks completed with evidence, `verify --changed`, `guard`, `cochange`, and `pr-check`.
4. **Phase 4 — Wave 2 Fresh-Context Two-Stage Verifier (Hard Cap `<= 2` Cycles):**
   - Spawn an independent Verifier subagent (or `.claude/agents/interlinked-verifier.md`, given *only* `git diff`, `AGENTS.md`, the contract/spec, and gate output—zero builder confirmation bias). **Honest Read-Only Boundary:** hiding `edit_file` from a Reviewer/Scout does not create a read-only sandbox while shell access is enabled—enforce read-only constraints via tool/sandbox policy, not prompt wording alone:
     - **Stage 1 — Binary Spec Compliance (`PASS` / `FAIL` per requirement):** Audit every requirement, edge case, and invariant against the spec. Stop immediately on any gap before Stage 2.
     - **Stage 2 — Engineering, Security & Diff-Attributed Quality:** Audit modularity, security boundaries, non-tautological test assertions, stray debug artifacts, and **review cost by invariant/reasoning complexity** (not raw LOC). Enforce **diff-attributed reporting**: strictly separate **Introduced by this change** findings (blocking) from **Pre-existing issues** (logged as follow-ups that never block sign-off).
   - Route any blocking defect back to the **owning worker shard** (escalate to the user if unresolved after 2 cycles). Sign off only when both stages pass, then run full suite + `sync-docs` + `compound-and-prune` before opening a Draft PR.

## Fresh-Context Iterative Loop (Beads + Ralph Pattern)

For multi-task or long-horizon work, prevent context rot by executing one atomic DAG node per clean context window—scale-invariant across **1 looping agent** or **N parallel worktree agents**:

1. **Query Unblocked Work:** Run `python .agents/interlinked.py tasks ready --target .` to list tasks in `.agents/tasks.json` whose dependencies are satisfied.
2. **Claim 1 Atomic Task & Process-Coupled Lease in a Fresh Session:** Run `python .agents/interlinked.py tasks claim --id <id> --owner <agent> --owner-pid <pid> --files "<globs>"` to enforce mechanical disjoint file leases with crash-safe liveness across parallel agents, then start a clean session (or isolated worktree) scoped strictly to that task's owned files and acceptance criteria.
3. **Implement & Verify Under Backpressure:** Implement the slice and run deterministic checks via `python .agents/interlinked.py run --target . -- <cmd>` (Silent Pass / Loud Fail + stuck-loop guard).
4. **Atomic Commit & Record Evidence:** Land one focused commit, then close the node with `python .agents/interlinked.py tasks done --id <id> --evidence "<commands & observed pass summary>"`.
5. **Repeat:** Discard the spent context window and loop from Step 1 until no ready tasks remain.

## Frontier Patterns (Use on High-Assurance & Critical Subsystems)

- **Clean-Room Blind Test vs. Implementation:** One pass/agent authors the spec + adversarial attack tests *without seeing the implementation*; a separate pass/agent implements strictly from the spec *without reading internal test assertions* (receiving only pass/fail output). Eliminates tautological AI test fraud.
- **Clean-Room Specifier / Builder Split:** When reimplementing behavior from an external, proprietary, or copyleft (`GPL`/`LGPL`/`AGPL`) system, enforce clean two-agent separation—**Specifier Agent** may read and study the reference implementation or black-box behavior to understand the underlying ideas, algorithms, invariants, and edge cases, then writes a pure behavioral specification stripping out all protected expression (zero copied code, naming layouts, control-flow quirks, assets, or verbatim wording); **Builder Agent** authors an independent, idiomatic implementation strictly from that spec (never copying, pasting, or doing literal line-by-line translations).
- **Differential Reference Oracle:** Implement critical math, crypto, codecs, or consensus twice—(a) a tiny, obviously-correct reference model and (b) the optimized production implementation—then fuzz 100k+ inputs proving **bit-exact equivalence**.
- **Mutation-Guided Convergence (`mutation-tdd`):** Feed *only* surviving mutants (`cargo-mutants`/`Stryker`/`mutmut`) to an isolated test-hardening pass (forbidding production edits) until `0` real survivors remain.
- **Seeded DST / Chaos Loop:** Drive networking, concurrency, or storage under a seeded deterministic simulator; pass any failing seed + minimal event trace directly to the fixing pass for 1-shot deterministic reproduction.
