# Assurance Ledger — tinyexr_nrp

> Finite coverage record for bounded, convergent security and fault audits (`convergent-audit`). Keep this file concise: agents skip `Accepted Risk` entries and unchanged `Verified` surfaces instead of re-auditing from scratch.

## Threat Model & Severity Floor

- **Trust Boundaries:** _List what is untrusted (e.g., public HTTP input, local files, IPC messages, third-party APIs) vs. trusted (e.g., OS kernel, verified internal DB)._
- **Out of Scope / Attacker Assumptions:** _e.g., Local root compromise or physical hardware access is out of scope._
- **Release Gate:** `0 open Blocker / High findings`, deterministic gates green, convergence delta `= 0`.

## Attack-Surface & Invariant Coverage Matrix

| Surface / Invariant | Location | Lane | Status | Verified Commit | Notes / Proof |
| :--- | :--- | :--- | :--- | :--- | :--- |
| _Example: Auth token verification_ | _TBD_ | Security | Pending | — | _Populate as surfaces are built_ |

> Allowed statuses: `Pending` · `Verified (Tool + Test)` · `Verified (Audit + Retraction)` · `Accepted Risk` · `Open Finding`

## Accepted Risks (Do Not Re-Report Unless Assumptions Change)

| ID | Risk Summary | Rationale / Compensating Control | Approved By & Date |
| :--- | :--- | :--- | :--- |
| _None yet_ | — | — | — |

## Audit Sign-Off History

| Date | Commit | Scope | Deterministic Gate | Confirmed Blocker/High | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `<YYYY-MM-DD>` | `<sha>` | Initial setup | Pending | — | Pending |
