---
name: audit-context
description: Use periodically or when agent context feels stale to audit AGENTS.md commands, links, expiring landmines, and token budget.
---

# Audit Context Health

Treat repository agent instructions like production code: test them for drift, bloat, and broken references.

## Checks to Run

1. **Line & Token-Rent Budget:**
   - Count lines in root `AGENTS.md`. Flag if it exceeds **100 lines**.
   - Run `python .agents/interlinked.py budget --target .` (and `python .agents/interlinked.py doctor --target .` for full harness health) to measure exact lines, bytes, and estimated tokens across the **always-loaded floor** (root `AGENTS.md` + active always-applied shims + `SKILL.md` frontmatter metadata) vs. on-demand rules and skill bodies; flag verbose `SKILL.md` descriptions (>160 chars) or bloated sharded `AGENTS.md` files (>40 lines).
   - Check that all tool shims (`CLAUDE.md`, `GEMINI.md`, `.cursor/rules/agents.mdc`, `.github/copilot-instructions.md`) remain tiny pointers with zero duplicated rules.
2. **Executable Command Accuracy & Host-OS Portability:**
   - Cross-check every command in `AGENTS.md` (Install, Dev, Single Test, Full Test, Lint, Typecheck, Build) against the repo's real scripts/manifests (`package.json`, `pyproject.toml`, `Cargo.toml`, `Makefile`, etc.). Flag missing, broken, or shell/OS-incompatible commands (e.g., bash-only `&&` chains on Windows PowerShell 5.1, or OS store-alias stubs like `python3` when `python` is the active interpreter).
3. **Link, Index & Canonical Example Integrity:**
   - Verify every relative path in `AGENTS.md`, sharded `AGENTS.md` files, `.agents/INDEX.md`, `.agents/rules/`, and `.agents/skills/` exists on disk with exact filename casing (for case-sensitive CI filesystems).
   - Confirm every installed rule and skill under `.agents/` is registered in `.agents/INDEX.md` (and none are listed inline in root `AGENTS.md`).
   - Confirm every file in the **Canonical Examples** table still exists and still reflects current best practice.
4. **Bloat, Expiry & Memory Metabolism Audit:**
   - Flag generic engineering advice that adds no repo-specific signal, and strip volatile discoverable metrics (file counts, LOC totals, mutable module line counts) from root and sharded `AGENTS.md` files so routine code edits never trigger constitution churn.
   - Flag prose rules that are already enforced by linters, formatters, or typecheckers (candidates to delete), and recurring prose rules that *should* graduate into `.agents/fitness.json` or `python .agents/interlinked.py guard --target .`.
   - Flag expired or satisfied `[retire-when: ...]` landmines/tombstones (surfaced as `[EXPIRED]` by `python .agents/interlinked.py check --target .`) and contradictory rules across `AGENTS.md`, `.agents/rules/`, `docs/decisions/TOMBSTONES.md`, and sharded subdirectory `AGENTS.md` files (enforcing Declared-over-Observed precedence).
5. **Ephemeral Hygiene:**
   - Check whether `.agents/handoff.md` is gitignored and whether a stale handoff file from an old completed task should be deleted.
6. **Upstream `interlinked` Version Freshness:**
   - Compare `.agents/interlinked.lock.json` (`interlinkedVersion` / `interlinkedCommit`) against `upstreamManifestUrl` (`https://raw.githubusercontent.com/SamKeightley/interlinked/main/manifest.json`) or run `python .agents/interlinked.py check-update --target .` (skip gracefully if offline).
   - Flag version drift (or pre-lockfile `.agents/` installs lacking `.agents/interlinked.lock.json`) and recommend a **Mode 3 non-destructive upgrade** (`upgrade --dry-run`) so the repository stays aligned with the latest upstream rules and skills.

## Output

Present a concise health report grouped into **Broken / Stale**, **Delete or Graduate**, and **Recommended Edits**. Wait for user confirmation before deleting project-specific rules unless asked to clean up directly.
