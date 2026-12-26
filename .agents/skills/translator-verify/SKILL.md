---
name: translator-verify
description: Use after changing parsers, codecs, compilers, formatters, or provers to verify fail-closed errors, round-trip laws, and fuzz safety.
---

# Translator, Parser & Prover Verification Suite

Prove soundness, algebraic laws, deterministic output, and crash-free error handling across parsers, codecs, compilers, and verifiers.

## Ground Rules

- **Soundness First:** A false-positive verification pass, silent miscompilation, or silent data corruption in a codec is a **Blocker**.
- **Honest Stage/Backend Reporting:** Explicitly state which stages, backends, or format profiles were tested—never extrapolate one backend's results to another.

## Checks

1. **Fail-Closed Soundness, Injection & Negative Corpus:**
   - Run must-reject negative tests (ill-typed inputs, policy/effect/region violations, overflow traps, unprovable obligations, truncated/corrupted binary streams) and confirm every one fails closed with a clean diagnostic—and verify no unimplemented policy/security attribute can emit a false `PROVEN` verdict.
   - Test multiline/special-character AST strings (descriptions, identifiers, comments, paths) against solver emitters, codegen directives, and doc generators to verify **zero comment/directive/script injection**.
   - Run fuzz or malformed-input corpus tests to confirm **0 panics / ICEs / unbounded allocations**.
2. **Algebraic Laws (Apply What Matches):**
   - *Codecs/Serializers:* Run round-trip property tests (`decode(encode(x)) == x`) and bit-exact reference oracle comparisons.
   - *Formatters/Normalizers:* Confirm `fmt --check` and idempotency (`fmt(fmt(x)) == fmt(x)`).
   - *Self-hosting / multi-stage compilers:* Run the 3-stage bootstrap and confirm bit-exact fixpoint (`stage2 == stage3`) plus explicit Stage 0 vs. Stage 1 parity status.
3. **Differential & Determinism Checks:**
   - Compare outputs/exit codes across backends or against a reference interpreter/oracle.
   - Run two independent builds/encodes of identical inputs and verify bit-identical output hashes.
4. **Verdict:** Summarize exact commands, verified laws/stages, any open parity gaps, and issue **`PASS`** or **`BLOCKED`**.
