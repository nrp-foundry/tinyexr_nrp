---
description: Technical documentation standards combining Diataxis lanes, anti-AI-slop craft, concession-first negative scope, stable anchors, AI reference headers, publication visuals, and same-PR parity.
---

# Documentation, Visual Craft & Parity Standards

- **Same-PR Code-to-Docs Parity (mandatory):** Any change to public APIs, CLI flags, config keys, env vars, schemas, or user-visible behavior is incomplete until matching docs and visuals are updated in the **same PR**. Delete obsolete docs immediately when features are removed so outdated notes never mislead humans or agents.
- **Diátaxis lane separation:** Never mix learning, doing, lookup, and theory on one page. Keep **Tutorials** (guided learning to one guaranteed outcome), **How-To Guides** (task recipes), **Reference** (accurate lookup dictionary), and **Explanation** (architecture/trade-offs) distinct.
- **Voice, tone & read-aloud test:** Write peer-to-peer, direct, second-person (*"you"*), active voice, present tense, and imperative steps (*"Run `X`"*). Read prose aloud before committing; cut any sentence that sounds padded, marketing-heavy, or condescending.
- **Typography, stable anchors & cognitive ergonomics:** Design for F-pattern scanning: front-load key terms on the left, cap paragraphs at **2–4 lines**, keep unbroken heading hierarchy (`H1 → H2 → H3`) with explicit `{#stable-anchor}` IDs on H2/H3 so links survive renames, use aligned tables, monospace strictly for code/identifiers/flags, sparse non-stacked alerts (`NOTE`/`TIP`/`WARNING`), and Inverted Pyramid ordering (working command or answer first).
- **Concession-first credibility & negative-scope symmetry:** Pair *"What X includes"* with *"What X does NOT guarantee"*, partial-failure states, and OS/platform support matrices. State **Prerequisites**, **Expected Output** (*"Verify: running `Y` prints `Z`"*), verbatim error strings in troubleshooting tables, and **Terminology Tables** (`Use | Meaning | Avoid`) for overloaded terms.
- **AI-facing reference headers & executable truth:** Begin `llms.txt` and single-file AI references with an **Anti-Prompt Boundary** (reference data only, not agent instructions) and **Release Scope** (version, date, or commit). Prefer auto-generated reference docs (OpenAPI, Rustdoc, TypeDoc, `--help`) and compiled/tested examples over hand-copied snippets.
- **Publication-grade charts, diagrams & images (Dual Coding + Tufte):** Match diagram type to intent (flow, sequence, state, XY/bar/line); maximize data-ink ratio (no 3D, chartjunk, or misleading truncated axes); label series directly with units, captions, descriptive `alt` text, and colorblind-safe palettes (Okabe-Ito/Viridis, >= 3:1 contrast); prefer text-backed visuals (Mermaid, SVG, chart scripts).

## Anti-AI-Slop Writing Table (Apply the Read-Aloud Test)

| Pattern to Cut | Replace With |
|---|---|
| Em dashes joining independent clauses | Period, colon, or parentheses |
| `"seamless"`, `"robust"`, `"powerful"`, `"simply"`, `"actually"` | Concrete behavior (what really happens) |
| `"Not X, but Y"` contrast padding | State `Y` directly |
| Filler rule-of-three lists | Only the items that materially matter |
| Bold lead-in before every bullet | Plain bullets or a structured table |
| Generic `"Overview"` headings or closing summaries | Name the specific topic; stop when content ends |
