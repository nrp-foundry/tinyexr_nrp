---
name: git-pr-workflow
description: Use when committing changes, splitting atomic Conventional Commits, stacking PRs, or opening a Draft PR on GitHub via gh CLI.
---

# Git & Pull Request Workflow

Produce clean, bisectable commit histories and fast-to-review Draft PRs that maximize reviewer clarity.

## Steps

1. **Verify branch & isolation:**
   - Run `git branch --show-current` and `git status --short`.
   - Confirm you are on a short-lived feature branch (`feat/`, `fix/`, `refactor/`, `chore/`)—not `main` (unless the user explicitly instructed a direct push).
2. **Split into atomic Conventional Commits:**
   - Review `git diff --stat`. If the diff mixes multiple logical concerns (e.g., a refactor + a bug fix, or two independent features), stage and commit them separately using explicit paths (`git add <files>`).
   - Commit pure mechanical refactors (`refactor:`) *before* behavioral changes (`feat:` / `fix:`).
   - Keep each code change paired with its corresponding test in the same commit, and verify each commit compiles and passes targeted tests on its own.
   - Inspect `git diff --cached --stat` before committing to ensure no secrets, scratch files, or `.agents/handoff.md` are staged.
   - Write a Conventional Commit subject (`<type>(<scope>): <imperative summary <=72 chars>`) plus a brief *why* body for non-trivial changes. Never use `--no-verify`.
3. **Check PR size ceiling & scope isolation (`<= 400` LOC rule):**
   - Run `python .agents/interlinked.py pr-check --target .` and `git diff --stat origin/main...HEAD` before opening a Draft PR to verify the non-lockfile LOC budget (`<= 400` LOC) and scope isolation (no mixed `.github/workflows/*` edits, mixed pure renames/pin bumps, mixed test deletions/quarantines, or modified committed migrations alongside behavioral changes).
   - If hand-written logic exceeds ~400 lines or mixes isolated concerns, propose splitting into dedicated or **Stacked PRs** along vertical slices (e.g., PR 1: schema/types → PR 2: core logic + tests → PR 3: UI/CLI wiring) rather than opening a monster PR.
4. **Push & open a Draft PR:**
   - Push the feature branch (`git push -u origin <branch>`).
   - Open a **Draft PR** (`gh pr create --draft`) with a Conventional Commit title and this 5-section reviewer-first body (matching `.github/pull_request_template.md`):
     1. **What & Why** (2–3 sentences + issue link `Closes #<id>`).
     2. **Summary of Changes** (3–5 behavioral bullets, not a raw file dump).
     3. **Blast Radius & Risk** (downstream callers/APIs/schemas touched, rollback note if Tier 3).
     4. **Verification Evidence** (explicit **`Checks Ran`** with exact commands and observed results vs. **`Checks Not Run (reason)`**—never omit skipped checks or imply they passed).
     5. **Reviewer Focus Areas** (explicitly point to the 1–3 trickiest lines/decisions needing human judgment).
5. **Hand off to human review:**
   - If waiting on CI, use a single `gh pr checks --watch --interval 60` (never tight polling loops; stop on rate limits), then share the PR URL, CI status, and Reviewer Focus Areas. Never mark ready or merge autonomously unless explicitly instructed.
