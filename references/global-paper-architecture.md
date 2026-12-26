# Global Paper Architecture, MCM-Exclusive Rules, and Three-Tier Constraint Map

This module separates the **Shared 6-Stage Modeling Core** from **MCM/ICM-Exclusive Rules** and maps the complete COMAP narrative arc across Problems A–F.

## 1. Shared 6-Stage Modeling Core vs. MCM-Exclusive Rules

| Layer | Scope & Ownership | Non-Negotiable Contract |
| :--- | :--- | :--- |
| **Shared 6-Stage Core** | **Stage 1** Literature & Background (`verified_refs.json`) -> **Stage 2** Problem Analysis & DAG -> **Stage 3** Mathematical Modeling & Symbols -> **Stage 4** Code, Solving, Validation & `results.json` -> **Stage 5** Dual-Track Visualization (`auto` / `human`) -> **Stage 6** Fixed-Template Drafting, Audit & Red-Team Review | Grounded in executable calculations, honest empirical vs. simulation boundaries, and verifiable provenance across all scientific modeling genres. |
| **MCM-Exclusive 1** | **Mandatory 1-Page Summary Sheet (Drafted LAST)** | Official 3-column COMAP control header (`\thispagestyle{empty}`, zero header/page number), `400–560 w`, `85%–95%` single-page fill, `0` overflow onto Page 2. Opens directly with problem framing, method chain, exact headline numbers with units/deltas/CIs, sensitivity bounds, and `Keywords:`. |
| **MCM-Exclusive 2** | **25-Page Main-Solution Pacing** | Pages `1–25` cover Summary Sheet, TOC, Body, Tables, Figures, and any prompt-triggered Memo/Letter/Article (target `21–25` main pages). Place **References** and **Report on Use of AI** strictly after `\label{LastMainPage}` outside the 25-page main cap per COMAP policy. |
| **MCM-Exclusive 3** | **English Publication Prose & IEEE Provenance** | Direct scientific English (zero CJK, zero Chinglish fillers, zero banned AI cliches, typographic quotes) with IEEE numbered citations `100%` backed by `verified_refs.json`. |
| **MCM-Exclusive 4** | **Prompt-Triggered Non-Technical Deliverable** | Standalone Executive Memo, Stakeholder Letter, or Magazine Article/Guide (`1–2 p` inside Page 25) tailored to the requested audience with exact body numbers and zero display equations (`--expect-memo`). |
| **MCM-Exclusive 5** | **Post-Cap Report on Use of AI** | Required when generative AI tools are used; starts on a fresh page after `\label{LastMainPage}` and References, logging tool versions, query scope, and human verification. |

## 2. Full-Paper COMAP Narrative Arc

Follow the canonical sequence: `Summary Sheet -> Contents -> Problem Restatement -> Assumptions & Justifications -> Notations -> Data/Model Preparation -> Core Modeling & Results -> Validation & Sensitivity -> Strengths & Weaknesses -> (Trigger-Based) Conclusion -> (Prompt-Triggered) Memo/Letter/Article -> [LastMainPage] -> References -> Report on Use of AI`.

| Order & Canonical Block | Rate | Tier | Span / Length | Core Function & Judge Effect | Upstream -> Downstream Handoff |
| :--- | :---: | :--- | :---: | :--- | :--- |
| **0.1 Summary Sheet** | `100%` | **Mandatory Core** (LAST) | `1.0 p` exact (`400–560 w`) | 30–60 s triage filter proving complete task coverage and exact quantitative answers. | Pulls finalized methods, metrics, CIs, and sensitivity bounds verbatim from `results.json` & Sec 3–4. |
| **0.2 Contents** | `89%` | **Mandatory Core** | `1.0 p` (`depth=2`, Page 2) | Instant structural navigation to every prompt sub-task. | Mirrors exact Section 1–8 numbering; Page 3 opens Section 1 cleanly. |
| **1.1–1.2 Background & Restatement** | `100%` | **Mandatory Core** | `0.8–1.5 p` | Anchors physical/empirical stakes and distills prompt requirements into `3–5` numbered deliverables without copying prompt text. | Locks 1-to-1 mapping with Core Modeling headings and closing deliverables. |
| **1.3 Literature Context** | `31%` | **Trigger-Based** | `0.4–0.7 p` (`4–8` cites) | Contrasts `2–3` prior paradigms to justify model selection; omit on pure first-principles setups. | Identifies the exact modeling gap solved in `1.4 Our Work`. |
| **1.4 Our Work** | `92%` | **Mandatory Core** | `0.5–0.8 p` (+ Workflow SVG) | Maps inputs, sub-model coupling, validation, and outputs visually without spoiling final numbers. | Hands pipeline modules to Sections 2 and 3. |
| **2 Assumptions & Justifications** | `100%` | **Mandatory Core** | `0.6–1.2 p` (`4–7` pairs) | States tractable mathematical simplifications paired with empirical or physical justification. | Cited inside derivations (`By Assumption k...`) and audited in Weaknesses. |
| **3 Notations** | `96%` | **Mandatory Core** (`Table 1`) | `0.5–0.9 p` (`12–24` symbols) | Single authoritative contract for symbols, definitions, and physical units. | Audited bidirectionally against display equations by `audit_mcm_paper.py`. |
| **4 Data / Model Preparation** | `81%` | **Mandatory Core** | `0.5–1.8 p` (`Table 2` + visual) | Verifies data hygiene, filtering counts, and spatial/statistical diagnostics motivating Model I. | Passes cleaned datasets, calibrated parameters, and empirical baselines to Core Models. |
| **5–7 Core Modeling & Results** | `100%` | **Mandatory Core** | `11.0–15.0 p` (`48%–60%`) | Delivers mechanism rationale, numbered equations, solvers, baseline validation, and findings. | Chains outputs (`Model I -> II -> III`), exporting headline numbers to `results.json`. |
| **8 Validation & Sensitivity** | `100%` | **Mandatory Core** | `1.0–2.2 p` (median `1.5 p`) | Tests local parameter elasticities (`±5%..±20%`), regime stress, and extreme-value sanity. | Supplies stability envelope and highest-leverage parameters to Evaluation and Memo. |
| **9 Strengths & Weaknesses** | `100%` | **Mandatory Core** | `0.8–1.5 p` (median `1.0 p`) | Pairs metric-backed Strengths with Assumption-linked Weaknesses and concrete Future Improvements. | **Exclusively owns Future Improvements**; transitions cleanly to Conclusion or Memo. |
| **10 Conclusion** | `46%` | **Trigger-Based** | `0.3–0.6 p` (`120–220 w`) | Synthesizes cross-model contribution when no Memo closes the paper or `>= 3` models need integration. | Flows directly after Weaknesses with zero stub pages; never repeats Summary Sheet verbatim. |
| **11 Memo / Letter / Article** | `62%` | **Trigger-Based** | `1.0–2.0 p` (`<= Page 25`) | Translates quantitative optima into audience-ready actions with zero display equations. | Mirrors headline numbers verbatim; closes main solution right before `\label{LastMainPage}`. |
| **References** | `92%` | **Mandatory Core** (IEEE) | `0.7–1.2 p` (post-cap) | `8–18` verified IEEE entries (`100%` in `verified_refs.json` and cited in body). | Placed on a fresh page immediately after `\label{LastMainPage}`. |
| **Report on Use of AI** | `23%` | **Trigger-Based** | `0.5–1.5 p` (post-cap) | Discloses AI tools, versions, query scope, and human verification per COMAP policy. | Placed strictly after `\label{LastMainPage}` and References. |

## 3. Four-Site Numerical Lock (`100%` Parity)

Every headline metric, delta, confidence interval, subtotal, and sensitivity bound MUST lock across four sites with zero hand-transcription drift:
1. **Executable Source (`results.json`)** -> emits scalar LaTeX macros (`results_macros.tex`) via `generate_latex_macros()`.
2. **Page 1 Summary Sheet** -> cites finalized values verbatim (via `\Res...` macros or exact parity).
3. **Body Prose & Booktabs Tables** -> generated programmatically from `results.json` with exact subtotals.
4. **Figures & Closing Memo/Letter** -> chart annotations and stakeholder recommendations match body tables verbatim.

Enforce automatically with `scripts/sync_results_to_latex.py` (`verify_numeric_consistency()`) and `scripts/audit_mcm_paper.py --results results.json`.

## 4. Generally-Not-Standalone Blocks and Non-O Diagnostic Failure Patterns

### Forbidden Top-Level Chapters (`Tier-1` Script Error)
Do **not** create standalone top-level sections for `Future Work` (fold into `Weaknesses and Future Improvements`), `Ethics` / `Social Impact` (integrate into Core Modeling or Evaluation), body `Executive Summary` (Page 1 owns it), or `Methodology Overview` (keep in `1.4 Our Work`).

### Generic Failure Patterns Separating Non-O Papers from Outstanding Papers
1. **Weak or Non-Compliant Summary Sheet**: Under-filled Page 1 (`< 350 w`), mislabeled `"Abstract"`, missing `Keywords:`, qualitative promises lacking exact numbers/units/sensitivity bounds, leaked `Page 1 of N` header/footer on Page 1, or legacy paper-form `"For office use only"` boxes.
2. **Pagination & Structural Breakdowns**: Placing Problem Restatement after Symbols/Assumptions, unnumbered front inserts that break `Page X of Y` totals, standalone `Future Improvements` chapters, leftover template-demo headings, or sparse trailing pages (`< 45%` vertical fill).
3. **Unquantified Validation & Dismissive Evaluation**: Omitting a dedicated Sensitivity section, asserting *"our model shows strong robustness"* without perturbation numbers, or dismissing Weaknesses as *"having no significant effect"* rather than linking each limitation to an Assumption and a concrete technical upgrade.
4. **Deliverable, Citation & Encoding Defects**: Burying a requested Memo/Letter inside a technical subsection, pasting equations or filler prose into a stakeholder deliverable, mixing non-IEEE citation tags (`[J]`) into English references, or leaving garbled non-ASCII code comments in appendices.

## 5. Three-Tier Constraint Hierarchy

| Tier | Enforcement Mode | Governing Items |
| :--- | :--- | :--- |
| **Tier 1: Hard Constraints** | Script **ERROR** (`exit 1`) | `<= 25` main pages (excluding post-cap References & AI Report); single-page Page 1 with COMAP header & Keywords; no forbidden standalone sections; `\label{LastMainPage}` placement; 4-site `results.json` parity (`--results`); bidirectional Notations <-> display-equation parity; zero flattened `m2`/`CO2`/`R2`; `100%` `verified_refs.json` coverage; `figure_manifest.json` + editable sources + Dual-Mode pre-drawing gate; booktabs compliance; zero Tier-1 AI-ese/Chinglish fillers; `--expect-memo`. |
| **Tier 2: Reference Ranges** | Script **WARNING** (`exit 0`) | Summary Sheet `380–600 w`; single-panel captions `<= 22 w` (multi-panel `<= 30 w`); table cells `<= 26 w`; uniform column decimals; body fill `>= 58%`; prose em-dashes `<= 8`; Tier-2 soft caps & Chinglish reminders; uncited bibliography/floats. |
| **Tier 3: Free Choice Space** | Author judgment | Opening narrative angle, sub-model grouping, title pattern choice, natural transition syntax, and layout emphasis. |
