---
name: orient-codebase
description: Use at session start, from a handoff, or on unfamiliar repos to map ready tasks, security posture, and active code slices fast.
---

# Orient Codebase

Build an accurate mental model quickly—especially on large codebases—without dumping unnecessary files into context.

## Steps

1. **Check active handoff, orchestration queue & defensive security posture first:**
   - If `.agents/handoff.md` exists, read it immediately to pick up verified facts, ruled-out hypotheses, and the exact next command.
   - If `.agents/tasks.json` exists, run `python .agents/interlinked.py orchestrate status --target .` (or `python .agents/interlinked.py tasks ready --target .`) to inspect active worker leases, shard progress, and the exact unblocked task queue before picking work.
   - If `.agents/interlinked.lock.json` exists, note `multiAgentDefault` (default `true` — Tier 2/3 tasks route through `agent-orchestration` Conductor → parallel disjoint Workers → Two-Stage Verifier whenever subagents are supported) alongside its `posture` field (`standard`, `raised`, or `locked`):
     - **`standard`:** Normal `AGENTS.md` Boundaries apply.
     - **`raised`:** High-assurance mode—ask before adding dependencies, modifying auth/crypto/build/CI/persistence boundaries, or making external network calls; require a fresh-context Verifier on Tier 2+.
     - **`locked`:** Read-only audit / untrusted PR triage mode—**zero file writes, zero commits, zero mutating shell commands, and zero outbound network calls**; inspect and report only.
2. **Read high-signal entry points:**
   - Read root `AGENTS.md` (note **Canonical Examples**, **Legacy Quarantine**, and **Known Landmines**) and `docs/architecture.md` (if present).
   - Read `docs/decisions/TOMBSTONES.md` (if present) alongside `AGENTS.md` / `.agents/handoff.md` so ruled-out designs and failed optimizations are never repeated.
   - Check if any subdirectory/package you plan to edit contains a local sharded `AGENTS.md` and read it.
   - Scan filenames in `docs/decisions/` only if relevant to your task.
3. **Prefer structural navigation over blind grep:**
   - Read the primary workspace/package manifest (`Cargo.toml`, `package.json`, `pnpm-workspace.yaml`, `pyproject.toml`, `go.mod`, `CMakeLists.txt`).
   - Use structural queries first when tracing symbols or dependencies: LSP (`go-to-definition`, `find-references`, call hierarchy), workspace graph commands (`cargo tree`, `nx graph`, `go list -deps`), or local AST/code-graph MCP tools if installed. When LSP or code-graph MCP tools are unavailable, run `python .agents/interlinked.py map --target . --max-tokens 1500` (adding `--changed` when resuming dirty work) for a fast zero-dependency PageRank structural symbol map, falling back to targeted `ripgrep` only for literal lookups.
   - Skip generated, vendored, and build-artifact directories (respect `.gitignore` / `.cursorignore`). Prefer `git ls-files` or depth-1 directory listings before recursing *(in Windows PowerShell 5.1, `Get-ChildItem -Recurse -Exclude` does not prune excluded directories)*.
4. **Check recent git momentum:**
   - Run `git status --short` and `git log -n 10 --oneline` to see active work and conventions.
5. **Jump straight to the active slice:**
   - Open the relevant Canonical Example file from `AGENTS.md` and the specific source/test files for the task—never recursively dump large directory trees.
6. **Flag stale context & upstream `interlinked` updates:**
   - If `AGENTS.md` commands, canonical examples, quarantine rules, or landmines are out of date, note the drift (or run `audit-context` if widespread).
   - **Non-blocking upstream version check:** If `.agents/interlinked.lock.json` exists and network access is available, compare its `interlinkedVersion` against `upstreamManifestUrl` (default `https://raw.githubusercontent.com/SamKeightley/interlinked/main/manifest.json`, or run `python .agents/interlinked.py check-update --target .`). If a newer upstream release is available, mention it briefly and offer a **Mode 3 non-destructive upgrade** (`upgrade --dry-run`)—never auto-upgrade mid-task without user approval, and skip silently when offline.
