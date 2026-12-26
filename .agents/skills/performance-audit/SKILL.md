---
name: performance-audit
description: Use when auditing latency, throughput, memory, or hotspots to enforce isolated statistical, responsiveness, and counter baselines before optimizing.
---

# Measure-First Performance Audit

Improve real efficiency using empirical baselines—never trade correctness, security, or clarity for unmeasured micro-tweaks.

## Ground Rules

- **No Measurement, No Optimization:** Do not rewrite hot paths based on intuition alone unless fixing an unmistakable unbounded algorithmic or I/O defect (e.g., $O(n^2)$ on unbounded input, N+1 database queries, unbounded memory growth, or blocking I/O on an async executor).
- **Idiomatic & Data-Oriented Over Code-Golfing:** Shorter source code does not mean fewer CPU instructions. Prefer optimal algorithms, flat contiguous data structures, and clean idiomatic loops that optimizing compilers (`-O3`/LTO/LLVM/JIT) can inline and vectorize; inspect generated IR/assembly (`cargo-asm`, Compiler Explorer) only on profiled hotspots.
- **Zero-Findings Permission:** If profiling and complexity inspection show no meaningful bottleneck against latency/memory targets, report **`0 actionable bottlenecks`** and stop.

## Steps

1. **Define Target, Workload & Benchmark Isolation:**
   - Identify the exact bottleneck metric (p95/p99 latency, throughput, startup time, peak RSS/allocations, bundle size, query count) and realistic input scale.
   - **Benchmark Feature Isolation:** Strictly separate `bench-support` from `test-support`—verify via dependency/feature graph inspection (e.g., `cargo tree -e normal,build,dev,features`) so test fakes, mocks, or deterministic clocks never silently contaminate benchmark binaries.
   - **Shared Determinism Parameters:** Share canonical `SEED` and `ITERATIONS` constants between correctness tests and benchmarks so both exercise identical workloads.
   - **Timing vs. Profiling-Attribution Builds:** Take wall-clock numbers strictly from clean release **timing builds**. Run symbol/flamegraph attribution on separate **profiling-attribution builds** (e.g., debug symbols enabled, `-Wl,-no_deduplicate`, `codegen-units=1` so identical functions stay distinct); summarize hotspot tables rather than dumping raw `.trace`/XML profiles into context.
2. **Capture Statistical, Responsiveness & Hardware Counter Baselines First:**
   - Run interleaved A/B benchmarks with warmup cycles and statistical significance / confidence intervals (`criterion`, `hyperfine`, `benchstat`) rather than single noisy wall-clock timings.
   - **Responsiveness + Throughput Dual Benchmarking:** On interactive or event-loop systems, pair completion throughput with a competing foreground UI/event-loop signal measuring p95/p99/max poll latency and frame-budget overruns so throughput gains do not hide stalls.
   - For p99/p99.9 latency, avoid **Coordinated Omission**: drive open-loop arrival schedules and record HDR Histograms rather than closed-loop request-wait loops.
   - **Foreground-Thread Hardware Counters & Zero-Variance Proxies:** In noisy runners and UI/worker loops, pair timings with deterministic proxies: `foreground-instructions`, `IPC = instructions/cycles` (falling IPC with flat instructions exposes cache-miss or branch-misprediction regressions), `foreground-allocations`, and `foreground context switches` (catches lock/channel waits that instruction counts miss), alongside Callgrind/Iai reads, DB/RPC round-trips, or SQL `EXPLAIN (ANALYZE, BUFFERS)` page reads.
3. **Hunt High-Leverage Bottlenecks (In Priority Order):**
   - **Constant-Wave ($O(1)$) I/O & DB Round-Trip Budgets:** Enforce batched wave execution (1 read wave + 1 write wave with a small constant round-trip ceiling, e.g., `<= 20` DB/RPC round-trips regardless of item count `N`)—never query inside an item loop (N+1), keep slow external network calls strictly outside DB transactions, check missing indexes/caching/streaming, and avoid blocking calls inside async event loops.
   - **Algorithmic Complexity:** Nested scans ($O(n^2)$) over unbounded collections, repeated full-payload parsing/cloning inside loops.
   - **Memory & Concurrency:** Unbounded buffers/queues, retained references/leaks, coarse lock contention across I/O boundaries, excessive allocations in tight loops.
4. **Optimize Minimal Scope:**
   - Apply one focused optimization at a time without weakening security checks, bounds, or error handling.
5. **Re-Measure & Verify Correctness:**
   - Re-run the exact interleaved statistical baseline and report **Before vs. After** delta with confidence bounds (plus responsiveness percentiles and deterministic instruction/IPC/allocation/context-switch counters).
   - Run the full test suite from `AGENTS.md` to confirm zero behavioral regressions.
   - If the change delivers negligible measurable gain while hurting readability, revert it.
