---
name: design-and-modularize
description: Use when designing subsystems, picking architecture patterns, or splitting large files via Parnas information hiding and deep modules.
---

# Design Pattern Selection & Scientific File Splitting

Pick the right paradigm from line 1 and split source files by real architectural boundaries—never by arbitrary line counts or cargo-cult OOP patterns.

## Part 1: Software Pattern Selection Matrix

Match the problem shape to its highest-leverage pattern *before* writing code:

| Problem Shape | Optimal Pattern | Avoid Using |
| :--- | :--- | :--- |
| Finite states, protocol steps, error variants | **Algebraic Data Types (Enums/Sum Types) + Exhaustive Match / Typestate** | Deep OOP inheritance hierarchies or stringly-typed flags |
| Network protocols, consensus, storage/WAL engines | **Sans-I/O State Machine + Explicit Effect Queue** | Tangled async callbacks invoking sockets/clocks directly |
| Business domain rules + external DB/HTTP/UI | **Functional Core, Imperative Shell (Hexagonal / Ports & Adapters)** | Active-record models doing I/O inside domain methods |
| Thousands of homogeneous entities / real-time hot paths | **Data-Oriented Design / ECS / Struct-of-Arrays (SoA) + Generational Handles** | Pointer-chasing OOP object graphs with per-object heap allocs |
| Concurrent subsystems with isolated mutable state | **Message Passing / Actor / Bounded Channels (CSP)** | Webs of shared `Arc<Mutex<T>>` locks across threads |
| Compilers, parsers, codecs, ETL, query planners | **Immutable Multi-Pass Pipeline** (`Parse → Validate → Transform → Emit`) | Mutating one giant shared God-struct in place |
| Evolving product features & external SDKs | **Vertical Slice Architecture + Anti-Corruption Layer** | Anemic horizontal `controllers/services/managers` layers |
| Replacing risky legacy subsystems | **Strangler Fig + Immutable Characterization Tests** | Big-bang rewrites |

## Part 2: When to Split Source Files (Parnas + Connascence)

Evaluate every split decision against these exact criteria—never split purely to chase an arbitrary line count:

### Split When (Any of These Hold)
1. **Distinct Design Secrets (Parnas's Criterion):** Two regions change for *different reasons* (e.g., wire framing vs. business rules vs. disk persistence vs. UI rendering).
2. **Information Leakage / Strong Connascence (Page-Jones Refactoring Ladder):** Changing an internal data structure or call order forces edits across unrelated code—encapsulate that secret behind a narrow interface and refactor down the Connascence strength ladder:
   - *Dynamic (strongest — eliminate or localize first):* **Identity** (shared mutable instance) → **Value** (coupled runtime values) → **Timing** (order-dependent concurrency) → **Execution** (must call A before B) → **Algorithm** (matching encode/decode math).
   - *Static (weakest — preferred across module boundaries):* **Position** (argument order) → **Meaning** (magic numbers) → **Type** → **Name** (explicit named fields/types).
3. **Trust, Safety, or Dependency Boundary:** Separating `unsafe`/FFI, OS/socket I/O, platform backends, or adversarial `*_attack_tests` from pure safe/Sans-I/O cores.
4. **Independent Reasoning & Parallel Ownership:** Distinct domain sub-capabilities (e.g., `handshake` vs. `eclipse_guard` vs. `kademlia_table`) that engineers or parallel agents should own without merge collisions.

### Keep Together (Do NOT Split) When
1. **Single Change Vector:** Two types/functions *always* change together in lockstep—splitting them causes shotgun surgery.
2. **Forced Visibility Expansion:** Splitting forces you to mark private helpers or internal fields `pub` purely to satisfy cross-file access.
3. **Shallow Pass-Through Wrappers:** The new file's public API is nearly as complex as its implementation (violating Ousterhout's Deep Modules).

## Steps When Splitting an Existing File

1. Identify the distinct **design secrets** and verify splitting will *shrink* (not widen) visibility and connascence.
2. Pin behavior first with existing or characterization tests (`safe-refactor`).
3. Extract one cohesive vertical slice at a time in a dedicated `refactor:` commit (zero behavioral changes mixed in), keeping `lib.rs`/`mod.rs` as a clean facade.
4. Re-run `Single → Affected` tests, complexity/dead-code checks, and verify zero circular dependencies.
