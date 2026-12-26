---
name: record-decision
description: Use on major architecture, data, or dependency choices to write an ADR in docs/decisions/ or log rollbacks in TOMBSTONES.md.
---

# Record Architectural Decision (ADR)

Capture the *why* behind important technical decisions so future agents and teammates do not accidentally undo them.

## When to Use

- Choosing or replacing a core library, framework, database, or runtime.
- Establishing a cross-cutting pattern (auth, state management, error handling, API contract).
- Making a deliberate trade-off that looks non-obvious from the code alone.

## Steps

1. **Check existing ADRs:**
   - List `docs/decisions/` to find the next sequential 4-digit number (e.g., `0001`, `0002`).
   - Check if an older ADR is being superseded so you can cross-link it.
2. **Create the ADR file:**
   - Copy the structure from `docs/decisions/0000-template.md` into `docs/decisions/<NNNN>-<short-kebab-title>.md`.
   - Keep it concise (under ~40 lines): focus on **Context**, **Decision**, **Alternatives Considered**, and **Consequences**.
3. **Cross-reference if needed:**
   - If the decision establishes a recurring invariant or guardrail, add a 1-line pointer in `docs/architecture.md` (or `AGENTS.md` only if it applies to nearly every task).

## Failed Experiments & Rollbacks (Tombstone Ledger)

When an optimization, refactor, or architecture experiment fails and is rolled back, do **not** write a full ADR—append a **1-row entry** to `docs/decisions/TOMBSTONES.md` capturing:
- Date, ruled-out design/optimization, and context/constraint.
- **Concrete failure evidence** (benchmark delta, profile hotspot, invariant/test failure, or platform blocker).
- A falsifiable **Revisit Only If** trigger so future sessions neither repeat the dead end nor treat it as permanent dogma.
