---
description: Universal standards for parsers, codecs, DSLs, query engines, static analyzers, formatters, policy engines, compilers, and formal provers—enforcing fail-closed soundness, differential oracles, round-trip/idempotency/fixpoint laws, deterministic output, and zero-crash fuzzing.
---

# Parsers, Codecs, Compilers & Provers Standards

- **Fail-closed soundness & claimed-vs-enforced policy integrity (non-negotiable):** Any type checker, static analyzer, policy/access evaluator, schema validator, overflow guard, or formal/SMT prover must **fail closed**. Unimplemented, undecidable, or unrecognized constructs must emit a hard rejection—never silently return `true`/`Ok`, skip a check, or certify a security/policy attribute (e.g., constant-time, memory-safety, capability ceilings) as `PROVEN` unless a real analysis/lowering actually enforces it.
- **Solver, codegen & directive injection safety:** Whenever untrusted AST strings (identifiers, claim descriptions, doc comments, file paths) are interpolated into solver scripts (e.g., SMT-LIB2), `#line` directives, generated comments, or HTML/JSON docs, strictly sanitize all line breaks (`\r`, `\n`, Unicode line/paragraph separators) and format delimiters so text cannot break out into injected commands or directives.
- **Differential & oracle verification:** Test compilers, query planners, optimizers, and clean-room binary/media codecs differentially against a simple reference interpreter, reference decoder, or alternate backend across edge cases (overflow/underflow, signed/unsigned bounds, alignment, ABI/calling conventions, malformed streams).
- **Algebraic laws (round-trip, idempotency, fixpoint):**
  - *Encoders/Decoders:* Prove lossless round-trip (`decode(encode(x)) == x`) and canonical rejection of malformed inputs.
  - *Formatters/Normalizers:* Prove idempotency (`fmt(fmt(x)) == fmt(x)`).
  - *Multi-stage / self-hosting pipelines:* Verify bit-exact fixpoint convergence (`sha256(stage2) == sha256(stage3)`) and report stage-to-stage feature parity honestly.
- **100% deterministic artifacts:** Generated ASTs, IR, code, binaries, schemas, or encoded streams must be bit-identical across runs—forbid hash-seed iteration order, pointer addresses, or ambient timestamps in output generation.
- **Safe binary formats & clean-room ingestion:** Use cursor-based bounds-checked readers with explicit endianness conversions (never unaligned raw struct casts or pointer-aliasing UB), checked 32/64-bit `offset + size` arithmetic, and hard decompression-ratio and nesting/recursion ceilings (preventing zip/entity-expansion bombs). For clean-room formats/codecs/emulators, validate via black-box differential testing against reference outputs without proprietary source contamination.
- **Zero-crash / zero-ICE error recovery & fuzzing:** Arbitrary or hostile input to any parser, lexer, or decoder must always produce structured, spanned diagnostics with stable error codes—never a panic, stack overflow, OOM, or internal compiler error (fuzz every untrusted parser/decoder).
- **Spec-to-implementation parity:** Keep normative grammar, format spec, diagnostic-code index, and CLI docs synchronized with the implementation in the same PR (`sync-docs`).
