---
name: threat-model
description: Use before coding Tier 3 features, auth/crypto/API edges, or MCP tools to map STRIDE/LINDDUN threats to tests and fitness gates.
---

# Shift-Left Threat Model

Design out high-impact security, privacy, and abuse failures *before* implementation—when architectural fixes cost minutes instead of incidents.

## 1. Trigger & Scope Gate

- **Run before coding** for Tier 3 features or any change introducing/altering: AuthN/AuthZ/tenancy, cryptography/keys, external HTTP/RPC/IPC/file-parser boundaries, PII flows, or agent/tool/MCP integrations.
- **Skip** for Tier 1 localized fixes and pure internal refactors that cross zero trust boundaries.
- State **In-Scope** components and **Out-of-Scope** attacker assumptions explicitly (matching `docs/assurance-ledger.md`).

## 2. Assets & Trust Boundaries

1. **Crown-Jewel Assets:** List what must be protected (credentials, signing keys, tenant data, PII, funds/quotas, privileged tool capabilities, service availability).
2. **Actors:** Identify every caller class (unauthenticated, authenticated user, cross-tenant peer, admin, third-party webhook, autonomous agent/LLM).
3. **Trust-Boundary Dataflow:** Trace each untrusted entry point through validation/auth gates to state mutations and sensitive sinks (`Entry -> AuthN/AuthZ -> Core State -> Sink`).

## 3. STRIDE, LINDDUN & Attack-Tree Enumeration

Enumerate concrete, reachable attack paths across four lenses:
- **STRIDE (Security):** Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege.
- **LINDDUN (Privacy):** Linkability, Identifiability, Detectability, Disclosure, and PII minimization/retention/log redaction.
- **Core Attack Trees:**
  - *AuthZ & Tenant Isolation:* IDOR/BOLA, mass assignment, confused-deputy calls, token replay, or scope/privilege escalation.
  - *Key & Secret Lifecycles:* Generation entropy, storage isolation, rotation, revocation, zeroization, and algorithm/version downgrade.
  - *DoS & Amplification:* Algorithmic complexity (`O(n^2)`), decompression/parser bombs, ReDoS, unbounded queues/allocations, and retry or fan-out amplification.
- **Agent / MCP Prompt-Injection & Lethal Trifecta:** Never combine **(1) untrusted external content + (2) private data/secrets + (3) state-changing or exfiltrating tools** in one unisolated context. Break the trifecta via privilege separation, deterministic capability tokens, strict allowlists, and explicit user approval gates.

## 4. Invisible Failure-Mode Kill-List

Explicitly verify the design eliminates silent failure modes before coding:
- **Fail-open defaults:** Auth checks, rate limits, parser errors, or dependency timeouts silently allowing access.
- **TOCTOU & race windows:** Non-atomic check-then-act on quotas, balances, permissions, or filesystem/symlink paths.
- **Partial-failure amplification:** Non-idempotent writes or unbounded retries turning transient faults into duplicate actions or cascading outages.
- **Side-channel & telemetry leaks:** Non-constant-time secret comparisons, verbose error bodies, or secrets/PII leaking into logs, metrics, or traces.
- **Transitive sink exposure:** Untrusted payloads reaching dynamic deserializers, template engines, shells, or SSRF-reachable internal addresses.

## 5. Mitigations -> Tests, Fitness Gates & Ledger

Every confirmed threat MUST map to a concrete control—never vague prose:
1. **Proof-Carrying Design:** Prefer compile-time or boundary enforcement (typestates, unforgeable capability tokens, strict schemas, decidable parsers per `engineering.md`).
2. **Verification Binding:** Map each mitigation to an automated negative test, property/fuzz invariant, or deterministic check in `.agents/fitness.json` / SAST config.
3. **Assurance Ledger Entry:** Register each new attack surface, invariant, and any user-approved `Accepted Risk` in `docs/assurance-ledger.md` so post-build `convergent-audit` verifies coverage cleanly.

## 6. Hard Exit Verdict

Emit one explicit verdict before handing off to `plan-and-verify`:
- **`READY_TO_BUILD`**: Trust boundaries mapped, reachable attack trees and invisible failure modes mitigated, every mitigation bound to a concrete test/fitness gate, and new surfaces registered in `docs/assurance-ledger.md`.
- **`BLOCKED`**: List exact unresolved `Blocker` / `High` architectural risks, unmitigated Lethal Trifecta paths, or pending user sign-off on `Accepted Risk`—do not start implementation until resolved.
