---
name: numerical-audit
description: Use when modifying numerical solvers, shaders, simulations, or DSP kernels to audit IEEE 754 traps, cancellation, drift, and stability.
---

# Convergent Numerical & DSP Audit

Verify floating-point soundness, numerical conditioning, cross-ISA reproducibility, and DSP signal stability using Quote-First evidence (`file:line` + verbatim snippet) and concrete reachability.

## Ground Rules

- **Zero-Findings Permission:** If all numerical edge cases, conditioning invariants, determinism boundaries, and DSP stability checks pass, issue **`PASS — Numerical & DSP Invariants Verified`**.
- **Quote-First Evidence Only:** Every finding must cite exact `file:line`, verbatim code, concrete triggering input (e.g., `NaN`, `-0.0`, subnormal decay, ill-conditioned matrix, Nyquist-exceeding cutoff), and observable failure mode.

## Checks

1. **IEEE 754 Edge Inputs & Subnormal Safety:**
   - Verify behavior on `NaN`, `+Inf`, `-Inf`, `-0.0`, `±FLT_MIN` (subnormal threshold), and `±FLT_MAX`.
   - Inspect `.clamp()`, `min`/`max`, equality checks (`==`), and serialization/hashing paths for silent `NaN` propagation or `-0.0` divergence.
   - In real-time audio/DSP loops, confirm `FTZ`/`DAZ` flags or denormal-flushing guards prevent CPU spikes during silent decay tails.
2. **Conditioning & Catastrophic Cancellation:**
   - Scan long reductions, variance/covariance calculators, softmax/log-likelihood math, and linear solvers for uncompensated summation, naive `E[X^2] - E[X]^2`, unshifted exponentials, or unpivoted inversions.
   - Verify compensated summation (Kahan/Neumaier), Welford's algorithm, `log-sum-exp`, or double-precision/pivoted intermediates where condition numbers degrade accuracy.
3. **Cross-ISA Determinism (Where Required):**
   - For lockstep simulations, physics, or bit-exact replays, flag unpinned `libm` transcendentals (`sin`/`cos`/`exp`/`pow`) and unconstrained FMA contraction; verify fixed-point (`Q16.16`/`Q32.32`) or pinned deterministic LUTs/polynomials.
4. **DSP Stability, Aliasing & Reconstruction:**
   - Verify filter cutoff/resonance clamping keeps poles strictly inside `|z| < 1` across all sample rates and parameter modulations (preferring Direct Form II Transposed / Cytomic SVF).
   - Confirm anti-aliasing around nonlinearities/resampling, finite bounded output guards (preventing speaker-damaging `NaN`/`Inf` blowups), and STFT COLA unity-gain reconstruction tests.
5. **Verdict:** Record tested edge inputs, tolerances, and commands in `docs/assurance-ledger.md`, and issue **`PASS`** or **`BLOCKED`**.
