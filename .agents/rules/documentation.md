---
description: Professional technical documentation standards combining Diataxis structure, Google Developer Style Guide tone, typography/spacing craft, publication-grade charts/visuals, cognitive ergonomics, and same-PR code-to-docs parity.
---

# Documentation, Visual Craft & Parity Standards

- **Same-PR Code-to-Docs Parity (mandatory):** Any change to public APIs, CLI flags, config keys, env vars, schemas, or user-visible behavior is incomplete until matching docs and visuals are updated in the **same PR**. Delete obsolete docs immediately when features are removed—outdated docs poison both humans and agents.
- **Diátaxis lane separation:** Never mix learning, doing, lookup, and theory on one page. Keep **Tutorials** (guided learning to one guaranteed outcome), **How-To Guides** (task recipes), **Reference** (accurate lookup dictionary), and **Explanation** (architecture/trade-offs) distinct.
- **Voice & tone (Google Style Guide):** Write peer-to-peer, polite, warm-neutral, and direct using second-person (*"you"*), active voice, present tense, and imperative steps (*"Run `X`"*). Never use condescension/friction words (*"simply"*, *"just"*, *"obviously"*, *"easily"*).
- **Typography, spacing & cognitive ergonomics:** Design for F-pattern scanning—front-load key terms on the left of headings, bullets, and tables; cap paragraphs at **2–4 lines**; use clean unbroken heading hierarchy (`H1 → H2 → H3`), generous vertical whitespace, aligned tables, monospace strictly for code/identifiers/flags, and sparse non-stacked callout alerts (`NOTE`/`TIP`/`WARNING`). Put the working command or answer first (**Inverted Pyramid**).
- **Publication-grade charts, diagrams & images (Dual Coding + Tufte):** Pair complex architecture, flows, and quantitative benchmarks with purposeful visuals—never decorative clutter:
  - Choose diagram by intent: flowcharts (decisions), sequence diagrams (protocols/handshakes), state diagrams (lifecycles), and clean XY/bar/line charts (benchmarks/metrics).
  - Maximize **data-ink ratio** (zero 3D effects, zero chartjunk, zero misleading truncated axes); label series directly with explicit units, captions, descriptive `alt` text, and colorblind-safe high-contrast palettes (Okabe-Ito/Viridis, >= 3:1 graphical contrast).
  - Prefer **version-controlled, text-backed visuals** (Mermaid, clean vector SVG, or reproducible chart scripts) over static unmaintained screenshots so visuals stay in sync with code.
- **Eliminate the Curse of Knowledge:** State explicit **Prerequisites**, **Expected Output** (*"Verify: running `Y` prints `Z`"*), and **"When NOT to Use"** boundaries. Index verbatim error strings in troubleshooting tables.
- **Executable & generated truth:** Prefer auto-generated reference docs (OpenAPI, Rustdoc, TypeDoc, `--help`) and runnable doctests over hand-copied snippets so CI catches doc drift automatically.
