---
description: High-assurance Shell, PowerShell, Make/Just, and GitHub Actions standards covering shellcheck/shfmt/PSScriptAnalyzer/actionlint gates, quoting, strict modes, idempotency, and CI supply-chain safety.
---

# Shell & Automation Assurance Standards

## Deterministic Gates (Run Before Semantic Audit)
- **POSIX/Bash Lint & Format:** Run `shellcheck` on every shell script and `shfmt -d .` for formatting parity.
- **PowerShell Analysis:** Run `Invoke-ScriptAnalyzer -Path . -Recurse -Severity Warning,Error` (`PSScriptAnalyzer`) and `Invoke-Pester` where tests exist.
- **CI Workflows & Build Files:** Run `actionlint` on `.github/workflows/*.{yml,yaml}` and validate Make/Just recipes with `make -n <target>` / `just --dry-run <recipe>`.

## Shell & CI Kill-List
- **Strict POSIX/Bash hygiene:** Start Bash scripts with `set -euo pipefail`, double-quote every variable expansion (`"$var"`, `"$@"`), create temporary files via `mktemp` paired with `trap 'rm -rf "$tmp"' EXIT`, and never pass untrusted input to `eval`, `sh -c`, or unquoted word-splitting.
- **PowerShell 5.1/7 safety:** Enable `Set-StrictMode -Version Latest` and `$ErrorActionPreference = 'Stop'`, check `$LASTEXITCODE` after native executables, never redirect binary stdout with PowerShell `>` (UTF-16/encoding corruption—use `[System.IO.File]` or native `--output` flags), and avoid `Get-ChildItem -Recurse -Exclude` (does not prune excluded subtrees; filter directories explicitly).
- **Idempotent Make & Just targets:** Declare `.PHONY` targets explicitly, keep recipes safe to re-run without dirty leftovers, write outputs atomically (temp file + rename), and avoid silent error swallowing (`|| true` without rationale).
- **GitHub Actions supply-chain & injection safety:** Pin every third-party `uses:` action to an immutable 40-character commit SHA (with version comment), scope `permissions:` to least privilege, and never interpolate `${{ github.event.* }}` directly inside `run:` blocks (pass via `env:` and quote `"$VAR"`).

## Verification, Fitness Functions & Efficiency
- **Architectural Fitness Functions:** Enforce `shellcheck`, `shfmt -d`, `PSScriptAnalyzer`, and `actionlint` in CI pre-merge gates; centralize shared helpers rather than duplicating complex inline YAML shell scripts.
- **Automated Script Tests:** Test non-trivial Bash utilities with `bats-core` and PowerShell modules with `Pester`, exercising whitespace-containing paths, missing arguments, and non-zero exit paths.
- **Cross-platform clarity:** Never assume GNU-only flags (`sed -i`, `readlink -f`) on BSD/macOS or Bash `&&`/`||` inside Windows PowerShell 5.1; declare the required shell explicitly via shebang or `shell:` directive.
