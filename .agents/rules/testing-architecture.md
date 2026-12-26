---
description: Anti-theater testing standards enforcing spec-first Red-Green TDD, relational assertions, mutation testing, deterministic test doubles, hostile-corpus graduation, dedicated test-cut PRs, and 4-quadrant coverage.
---

# Testing Architecture Standards

- **Kill test quality theater:** Line coverage alone proves nothing. Never write assertion-free smoke tests (*"does not throw"*), weak assertions (`is not null`), or tautological tests derived from already-written buggy code.
- **Strict Red → Green → Refactor:** Derive tests from the **specification and acceptance criteria** *before* implementation, run them, and observe them fail for the expected reason before writing production code.
- **Test public behavior, not internal wiring:** Assert observable outputs, state transitions, and side effects across public contracts. Avoid asserting private method call counts or internal helper order.
- **Relational assertions over arbitrary magic values:** Assert behavioral relations, ordering, conservation laws, and bounds (*inside*, *wider than*, *monotonic*, *lossless round-trip*) rather than fragile arbitrary magic numbers or wall-clock sleeps/timings.
- **Real fakes at boundaries over brittle mocks:** Keep pure business logic in a mock-free Functional Core. At I/O boundaries, prefer real in-memory fakes or ephemeral test containers over mocking internal modules (never write mock-echo tests that only verify what the mock was configured to return).
- **100% deterministic tests:** Inject clocks, random seeds, UUID generators, and temporary directories; forbid arbitrary `sleep()` waits, shared mutable global state, or live third-party network calls.
- **4-quadrant coverage + adversarial attack suites:** Cover (1) happy paths, (2) empty/boundary/extreme inputs, (3) error/failure paths, and (4) concurrency/idempotency. For security-, auth-, or value-critical invariants, write dedicated **adversarial attack-test suites** (`*_attack_tests`) actively trying to break trust boundaries, conservation laws, or privilege checks. Use property-based testing (`proptest`, `fast-check`, `Hypothesis`, `go test -fuzz`), differential oracles, and mutation testing (`cargo-mutants`, `Stryker`, `mutmut`, `gremlins`, `Mull`) on core logic.
- **Crash-to-hostile-corpus graduation & external `corpus.lock`:** Graduate every crash, panic, or parser bug fix into the module's permanent hostile-input sweep; keep large binary test corpora out of primary Git history via external corpus mounts (`*_CORPUS_DIR`) or checksum-pinned `corpus.lock` manifests.
- **Dedicated test-cut & quarantine PRs:** Never delete, skip, or `#[ignore]` existing tests inside a feature or fix PR—any test removal or quarantine must ship in a dedicated PR listing every removed test and its justification.
