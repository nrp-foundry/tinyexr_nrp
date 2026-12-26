---
description: Git and GitHub workflow standards covering protected main, worktree isolation, parallel agent disjoint ownership, atomic Conventional Commits, zero AI co-author trailers, risk-stratified history alignment, and Draft PRs.
---

# Git & GitHub Workflow Standards

- **Protect `main` (trunk-based flow):** Never push directly to `main`, `master`, or release branches, and never self-merge PRs unless the user explicitly overrides this policy. Work on short-lived branches (`feat/<slug>`, `fix/<slug>`, `refactor/<slug>`, `chore/<slug>`) targeting <48h lifetimes.
- **Worktrees & parallel agent coordination:** Follow `1 task = 1 branch = 1 worktree` (`git worktree add ../wt-<task> -b <branch> main`) and never run raw `git checkout`/`git switch` inside a worktree. When multiple agents run in parallel, assign **disjoint file ownership** upfront and land shared schema/interface/lockfile changes first before parallel consumers build on them.
- **Atomic commits (pass the "And" test):** One logical concern per commit. Never mix mechanical refactors or formatting with behavioral fixes/features—commit `refactor:` first, then `feat:`/`fix:`. Pair each code change with its matching test so every commit builds and passes targeted tests independently.
- **Conventional Commits (explain *why*, not *what*):**
  - Subject (`<= 72` chars, imperative, no trailing period): `<type>(<optional-scope>): <summary>` (`feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `chore`, `ci`, `build`; add `!` for breaking changes).
  - Body (for non-trivial commits): state *why* and key trade-offs—never narrate the diff line by line.
- **Zero AI attribution trailers:** Never append `Co-Authored-By:` for an AI model/agent or *"Generated with / Pulled by <Agent>"* footers to commits or PRs—human authors hold sole legal, copyright, and maintenance responsibility. Only include an explicit `Assisted-by:` trailer if a specific external upstream project mandates it.
- **Risk-stratified history alignment (present pros/cons, get explicit approval):**
  - *Solo / private / pre-public repos (0 external forks, 0 active collaborators):* Controlled history rewrite (`git filter-repo` or `rebase -i --root`) or a clean launch squash is valid—always create a full `git bundle` backup first, strip AI trailers/WIP noise, re-verify tests, re-sign if enabled, and push via `--force-with-lease`.
  - *Active team / public / pinned repos:* Never rewrite published history—tag `archive/pre-standards`, isolate mass formatting sweeps in `.git-blame-ignore-revs`, and enforce standards strictly forward via CI.
  - *Leaked secrets (any repo):* Rotate/revoke credentials first, then scrub history with `git filter-repo` + `--force-with-lease`.
- **Explicit staging & Draft PRs:** Stage exact file paths (`git add <paths>`) and inspect `git diff --cached --stat` before committing. Open Draft PRs (`gh pr create --draft`) sized under ~200–400 lines of logic (slice larger features into stacked vertical PRs).
- **PR scope isolation:** Isolate CI workflow changes (`.github/workflows/*`), pure file moves/renames, dependency pin bumps, and test cuts/quarantines into dedicated PRs separate from behavioral feature/fix changes (verified via `python .agents/interlinked.py pr-check --target .`).
- **Conflict-free fragments & CI/review etiquette:** In parallel/multi-agent repos, write one fragment file per change (`python .agents/interlinked.py fragment new`) rather than editing shared append-only logs; wait on CI with a single `gh pr checks --watch --interval 60` (never tight polling loops; stop on rate limits), and avoid gratuitous `main` merges/rebases into open PRs unless requested or required.
- **Forbidden Git flags & optional deterministic gate:** Never pass `--no-verify`, never use bare `--force` on shared branches (only `--force-with-lease` with explicit approval), and never commit secrets or `.agents/handoff.md`. Optionally enforce these mechanically via `interlinked.py guard` or opt-in `interlinked.py install-hooks --agent git`.
