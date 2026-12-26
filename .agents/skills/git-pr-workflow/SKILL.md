---
name: git-pr-workflow
description: Use when committing changes, splitting atomic Conventional Commits, stacking PRs, or opening a Draft PR on GitHub via gh CLI.
---

# Git & Pull Request Workflow

Produce clean, bisectable commit histories and fast-to-review Draft PRs that maximize reviewer clarity.

## Steps

1. **Verify VCS, remotes & branch isolation:**
   - Detect `.jj` (Jujutsu) vs. standard Git, pass `--no-pager`, and discover upstream/fork remotes dynamically (`git remote -v` or `jj git remote list`) rather than assuming `origin`.
   - Run `git branch --show-current` and `git status --short` (or `jj status` / `jj bookmark list`).
   - Confirm you are on a short-lived feature branch/bookmark (`feat/`, `fix/`, `refactor/`, `chore/`)—not `main` (unless the user explicitly instructed a direct push).
2. **Split into atomic Conventional Commits:**
   - Review `git diff --stat`. If the diff mixes multiple logical concerns (e.g., a refactor + a bug fix, or two independent features), stage and commit them separately using explicit paths (`git add <files>`). Remember `.gitignore` does not protect already-tracked files.
   - Commit pure mechanical refactors (`refactor:`) *before* behavioral changes (`feat:` / `fix:`).
   - Keep each code change paired with its corresponding test in the same commit, and verify each commit compiles and passes targeted tests on its own.
   - Inspect `git diff --cached --stat` before committing to ensure no secrets, scratch files, or `.agents/handoff.md` are staged.
   - Write a Conventional Commit subject (`<type>(<scope>): <imperative summary <=72 chars>`) plus a brief *why* body for non-trivial changes. Never use `--no-verify`.
3. **Check PR scope isolation & invariant review cost (`<= 400` LOC heuristic):**
   - Run `python .agents/interlinked.py pr-check --target .` and `git diff --stat <upstream-default>...HEAD` before opening a Draft PR to verify scope isolation (no mixed `.github/workflows/*` edits, mixed pure renames/pin bumps, mixed test deletions/quarantines, or modified committed migrations alongside behavioral changes) and the non-lockfile LOC heuristic (`<= 400` LOC).
   - Frame true review cost by **invariant and reasoning complexity** (state machines, concurrency, auth/data boundaries) rather than raw LOC alone. If logic exceeds ~400 lines, packs multiple tricky invariants, or mixes isolated concerns, split into dedicated or **Stacked PRs** along vertical slices (e.g., PR 1: schema/types → PR 2: core logic + tests → PR 3: UI/CLI wiring).
4. **Push & open a Draft PR (Change Guide format):**
   - Push to the discovered fork/target remote (`git push -u <remote> <branch>` or `jj git push -b <bookmark>`).
   - Open a **Draft PR** (`gh pr create --draft`) with a Conventional Commit title and this 5-section reviewer-first body (matching `.github/pull_request_template.md`):
     1. **What & Why** (2–3 sentences + issue link `Closes #<id>`).
     2. **Change Guide** (narrative walkthrough in **comprehension order** with focused inline diffs, deduplicating already-landed commits/base work—never a raw alphabetical file dump).
     3. **Blast Radius, Invariants & Risk** (downstream callers/APIs/schemas touched, key invariants/reasoning complexity, rollback note if Tier 3).
     4. **Verification Evidence** (explicit **`Checks Ran`** with exact commands and observed results vs. **`Checks Not Run (reason)`**—never omit skipped checks or imply they passed).
     5. **Reviewer Focus Areas** (explicitly point to the 1–3 trickiest invariants/decisions needing human judgment).
5. **Hand off to human review & CI/merge etiquette:**
   - Avoid the `gh pr checks --required --watch` race right after push (required check runs may not be registered yet): watch all checks first (`gh pr checks --watch --interval 60`; stop on rate limits), then verify `--required` on the exact pushed commit SHA (`git rev-parse HEAD`).
   - Share the PR URL, CI status, and Reviewer Focus Areas. Never mark ready or merge autonomously unless explicitly instructed; when a maintainer explicitly asks to enqueue in a merge queue, lock the commit SHA (`expectedHeadOid`) so unreviewed pushes cannot slip in.
