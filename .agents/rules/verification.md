---
description: Evidence-based verification, single/affected/full test progression, test integrity, and the 2-hypothesis stop condition.
---

# Verification Standards

- **No unverified or false-green claims:** Never claim code builds, passes tests, or fixes a bug unless you ran the exact verification command *after* your final edit and observed the output. **Exit code `0` with empty stdout is NEVER proof tests ran**—require observed runner summary lines (e.g., `N passed, 0 failed`) before claiming pass.
- **No placeholder or stub-success lies:** Never return `Ok`/fake success payloads, silent no-ops, or hardcoded mock data on unimplemented paths—surface explicit `Unsupported` / `NotImplemented` errors across UI, CLI, and automation interfaces.
- **Single → Affected → Full progression:** Iterate with fast format + compile checks (`fmt` / typecheck), `python .agents/interlinked.py verify --target . --changed` for fast inner-loop fitness checks, and the **Single Test** command (reading callee signatures first to avoid blind compile retries); verify downstream callers with **Affected / Package Test**, and run full baseline suites with non-fail-fast flags (e.g., `--no-fail-fast`) so one early failure does not mask other packages.
- **Context-Efficient Backpressure:** Wrap noisy test, lint, or build suites with `python .agents/interlinked.py run --target . -- <cmd>` (Silent Pass / Loud Fail with automatic stuck-loop detection) so green runs emit compact summaries without polluting context while failures surface full diagnostics.
- **Reproduce before fixing:** For bugs, reproduce the failure (ideally with a focused failing test) before editing code, then verify the test passes afterward.
- **2-Hypothesis Stop Condition:** If two targeted hypotheses fail to resolve a bug or failing test, **stop making speculative edits**. Summarize verified facts, ruled-out causes, and invoke `systematic-debug` or escalate to the user.
- **Protect test integrity:** Never weaken assertions, edit passing characterization tests to force a refactor green, delete failing tests, add blanket linter ignores, or mock away the behavior under test.
- **Be explicit about gaps & sandbox limits:** If a check cannot run or fails due to sandbox/OS constraints (missing credentials, read-only caches, blocked DACL/symlink syscalls), classify environment-blocked failures separately from code regressions and state clearly what was *not* verified and why.
- **Explicit `Ran` vs. `Not Run` honesty & red-`main` triage:** Report exact checks executed (with observed pass/fail results) vs. checks *not* run (with reason)—never claim an unexecuted check passed. If a failure reproduces identically on unmodified `main`, cite the `main` failure and stop rather than hacking unrelated modules.
- **Approval-Friendly Command Shapes:** When running commands that may prompt for user approval, prefer clean, single, prefix-matchable commands (`git pull`, `git merge`, `cargo test ...`) over chained (`&&`/`;`), wrapped (`bash -c`, `env`, `xargs`), or `$(...)`-substituted strings so clicking **"Always Allow"** generalizes to the whole action family (or register families per-repo via `python .agents/interlinked.py autonomy allow "<family>"`).
- **Visible Proof-of-Use Receipt (Tier 2/3):** On Tier 2/3 tasks, end your final summary with the compact 1-line receipt from `python .agents/interlinked.py receipt --target .` (e.g., `interlinked v17.0.0 · autonomy=L2(standard) · hooks=antigravity · ran: impact, verify, guard`) so the user can verify immediately which gates ran.

## Anti-Rationalization Table ("Iron Laws")

| Excuse | Reality |
| :--- | :--- |
| "Too simple to need a failing test first" | Trivial edits cause silent regressions; reproduce the failure or contract boundary before claiming a fix. |
| "Tests passed before my last 1-line tweak" | Any edit invalidates prior runs—re-run the verification command *after* the final edit. |
| "I'll add tests / verify after finishing" | Unverified code compounds bugs across steps; verify incrementally (`Single → Affected → Full`) as you go. |
| "The linter warning is harmless—let me suppress it" | Blanket ignores hide real defects; fix the root cause or document a narrow, justified rule exception. |
| "One more quick try after 2 failed hypotheses" | Speculative thrashing burns context and corrupts diffs—stop at 2 and switch to `systematic-debug`. |
| "Let me pause after Step 2 and ask if I should continue the approved plan" | Unnecessary mid-plan polling wastes user turns; execute approved plans continuously to completion unless hit by a hard blocker. |
| "Let me stall the entire plan waiting for a minor clarification" | Never stall progress on reversible choices—run unblocked work immediately, proceed with a clean isolated `[ASSUMPTION]` default, and give the user the option to override non-blockingly. |
| "Looks good / should work now" | Confidence is not evidence; require fresh terminal output with observed runner summary lines. |
