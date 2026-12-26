# Empirical Observation Record (Multi-Year MCM/ICM Outstanding Winners, Tracks A–F)

> This document is the fixed Stage 1–2 empirical observation record for `mcm-paper-writer`. All section boundaries, length ranges, visual sourcing proportions, concrete scene techniques, and table conventions below were induced directly from page-by-page functional audits of multi-year Outstanding Winner PDFs without relying on tables of contents.

## 1. Corpus Inventory and Strict Three-Way Split

All 54 observation exemplars come strictly from 2023–2025 COMAP Outstanding Winners; zero observation papers appear in regression or unseen generalization tests. All six MCM/ICM tracks (`A`–`F`) have dedicated empirical observation sets (`n = 6` to `12` per track); no contest track is omitted or fabricated without real exemplars.

| Track | Observation Set (2023–2025 Induction Only, `n=54`) | Held-Out Same-Problem Regression (2024–2025, `n=12`) | Untouched Unseen-Problem Generalization (2020 & 2022) |
| :--- | :--- | :--- | :--- |
| **A (Continuous)** | `2500836`, `2501567`, `2501909`, `2400996`, `2405424`, `2300336`, `2300661` (`n=7`) | `2504218`, `2407093` | `A2209466`, `2002354` |
| **B (Discrete / Opt.)** | `2502617`, `2503268`, `2504448`, `2509557`, `2407038`, `2411570`, `2300136`, `2315379` (`n=8`) | `2501687`, `2419984` | `2211922`, `2013836` |
| **C (Data Insights)** | `2501869`, `2503389`, `2507817`, `2513314`, `2521556`, `2401298`, `2401445`, `2300348`, `2301192` (`n=9`) | `2516695`, `2401919` | `2204883`, `2003717` |
| **D (ICM Networks)** | `2507692`, `2516219`, `2417004`, `2417831`, `2300229`, `2303967` (`n=6`) | `2519935`, `2419588` | `2215444`, `2015044` |
| **E (ICM Sustainability)** | `2502355`, `2508861`, `2515136`, `2400860`, `2401102`, `2407414`, `2410578`, `2410889`, `2301428`, `2305598`, `2307336`, `2308000` (`n=12`) | `2517273`, `2413552` | `2202838`, `2203489`, `2008521` |
| **F (ICM Policy)** | `2504223`, `2507789`, `2513705`, `2517199`, `2409949`, `2413565`, `2417340`, `2422054`, `2305794`, `2311258`, `2311517`, `2315018` (`n=12`) | `2521039`, `2426941` | `2005623`, 2022 F set |

## 2. Page-by-Page Functional Block Census and Three-Tier Constraint Classification

Measured directly by turning every page of the observation PDFs (`n=30` deep block census on Tracks A–D plus `n=24` full functional audit on Tracks E–F; total `n=54` across 2023–2025):

| Functional Block | Observed Rate (A–D / E / F) | Standalone vs. Merged | Empirical Page & Word Span | Constraint Tier & Basis |
| :--- | :---: | :--- | :--- | :--- |
| **Summary Sheet (Page 1)** | `100% / 100% / 100%` | Standalone Page 1 | `1.0 p` exact (`374–560 w`, med `460 w`, `85%–95%` fill) | **Tier 1 (Hard)**: COMAP rule + 100% single-page convergence; `380–600 w` Tier-2 reminder |
| **Table of Contents (Page 2)** | `89% / 92% / 83%` | Standalone Page 2 | `1.0 p` (`depth=2`) | **Tier 1 (Core Structure)** when multi-section paper; never spills onto Page 3 |
| **1.1 Background & 1.2 Restatement** | `100% / 100% / 100%` | Subsections of Sec 1 | `0.8–1.5 p` combined (`280–500 w`) | **Tier 1 (Mandatory Core)**; exact paragraph split is **Tier 3 (Free Space)** |
| **1.3 Literature Context** | `31% / 33% / 8%` | Subsection of Sec 1 | `0.4–0.7 p` (`130–220 w`, `4–8` cites) | **Tier 2 (Trigger-Based)**: include only when contrasting prior paradigms; skip on first-principles tasks |
| **1.4 Our Work + Workflow Figure** | `92% / 92% / 92%` | Subsection of Sec 1 | `0.5–0.8 p` + 1 Master Workflow SVG | **Tier 1 (Mandatory Core)**; visual topology (`v1` vs `v2`) is **Tier 3 (Free Space)** |
| **Assumptions & Justifications** | `100% / 100% / 100%` | Standalone Sec 2.1 or Sec 2 | `0.6–1.2 p` (`4–7` paired items) | **Tier 1 (Mandatory Core)**; item count `4–7` is **Tier 2 (Reference Range)** |
| **Notations (`Table 1`)** | `96% / 92% / 92%` | Standalone Sec 2.2 or Sec 3 | `0.5–0.9 p` (`12–24` global symbols) | **Tier 1 (Mandatory Core)**; bidirectional symbol parity is **Tier 1 (Hard)** |
| **Data / Model Preparation** | `81% / 83% / 83%` | Standalone or Sec 3.1 | `0.5–1.8 p` (+ diagnostic table/plot) | **Tier 1 (Core)** when empirical/spatial data supplied |
| **Core Modeling & Results** | `100% / 100% / 100%` | `2–4` numbered chapters | `11.0–15.0 p` (`48%–60%` of paper) | **Tier 1 (Mandatory Core)**; internal sub-sectioning is **Tier 3 (Free Space)** |
| **Sensitivity Analysis** | `100% / 100% / 92%` | Standalone chapter or Sec 4.1 | `1.0–2.2 p` (med `1.5 p`) | **Tier 1 (Mandatory Core)** |
| **Strengths & Weaknesses** | `100% / 100% / 100%` | Standalone `Model Evaluation` | `0.8–1.5 p` (med `1.0 p`) | **Tier 1 (Mandatory Core)**; exclusively owns Future Improvements |
| **Conclusion** | `46% / 25% / 33%` | Optional closing section | `0.3–0.6 p` (`120–220 w`) | **Tier 2 (Trigger-Based)**: include when no closing Memo exists or `>=3` sub-models need synthesis |
| **Memo / Letter / Article** | `62% / 50% / 83%` | Standalone `1–2 p` inside cap | `1.0–2.0 p` (`82%–95%` fill) | **Tier 1 (Prompt-Triggered)**: mandatory whenever requested by contest prompt |
| **References (IEEE)** | `92% / 100% / 100%` | End of main solution | `0.7–1.2 p` (`8–18` entries) | **Tier 1 (Mandatory Core)**; `100%` verified & cited |
| **Report on Use of AI** | `23% / 25% / 25%` | Strictly post-25p appendix | `0.5–1.5 p` after `\label{LastMainPage}` | **Tier 1 (COMAP Rule)** if AI tools used; excluded from 25-page cap |
| **Standalone Future Work / Ethics / Body Executive Summary** | `0% / 0% / 0%` | **Never standalone** | Folded into Evaluation / Modeling / Page 1 | **Tier 1 (Forbidden Standalone)**: blocked by `audit_mcm_paper.py` |
| **Total Main Page Count** | `22–25 p` (med `25 p`) | Main solution through Refs | `21–25 p` target (`<= 25 p` hard cap) | **Tier 1 (Hard Cap `<= 25 p`)**; `>= 58%` page fill Tier-2 (`< 45%` Tier-1) |
| **Figure / Table Captions** | Med `5–6 w`, `p90 = 9–11 w` | Below figs / Above tables | Single `4–16 w`, Multi `8–22 w` | **Tier 1 (Placement)**; length `<= 22 w` / `<= 30 w` **Tier 2 (Reference Reminder)** |

## 3. Block-by-Block Deep Prose Observations (De-Themed for Cross-Topic Generalization)

- **Summary Sheet (Page 1)**: Acts as a 45-second triage filter. Builds credibility through concrete quantitative contrasts (baseline vs. optimal delta, 95% confidence interval, sensitivity bound) rather than hype adjectives. Deliberately omits derivations, variable symbol dumps, and reference citations. Written **last** after freezing body tables.
- **Introduction (`1.1–1.4`)**: Establishes real-world urgency via 2–3 verifiable numbers (`1.1`), distills prompt subtasks into 3–5 numbered deliverables without copying prompt text (`1.2`), contrasts prior paradigms only when method choice needs justification (`1.3`), and previews coupled model inputs/outputs visually (`1.4`) while withholding final numerical results for Section 3.
- **Assumptions, Notations & Data Prep**: Pairs every simplification with a concrete empirical or physical justification referenced downstream (`By Assumption k...`) and revisited honestly in Weaknesses. Declares global variables once with exact symbol hierarchy (italic scalars, bold upright vectors/matrices, upright descriptive subscripts and units). Data preparation reports exact raw-to-cleaned record counts and motivates Model I directly.
- **Core Modeling & Results**: Maintains a consistent cadence per subtask—mechanism intuition -> numbered governing equations with immediate local variable definitions -> solver pseudocode or algorithm summary -> empirical calibration/benchmarking -> post-float analytical takeaways. Deliberately omits raw code dumps and intermediate algebra steps.
- **Sensitivity, Evaluation & Closing Deliverable**: Reports local elasticity bounds (`±5%..±20%`) and regime/tipping thresholds; links every weakness back to a specific modeling assumption plus a concrete technical upgrade. Closing Memo/Letter/Article translates optima into plain stakeholder directives with zero display equations while preserving exact headline metrics verbatim.
- **Prose Micro-Discipline (Verified Cross-Topic)**: Median sentence length `~21 words` (`p25 = 14 w`, `p75 = 29 w`, natural mix of short `10–15 w` verdicts and medium `18–26 w` analyses); `0–2` prose em-dashes per paper; active mathematical third-person (`~55%`) blended with first-person plural (`~25%`) and concise passive (`~20%`); zero contractions, zero flattened `CO2`/`m2`/`R2`, and zero topic-bound templates.

## 4. Visual Media Census, Scene-Grounded Craft, and Six-Dimension Table Observations

- **Four-Media Visual Census (Page-by-Page Image Inspection across Multi-Year Winners)**:
  - **Quantitative Data Plots (`~55%–65%` of figures)**: High-density multi-panel plots (contours, Pareto fronts, time-series with shaded 95% CI, grouped comparisons, diagnostic heatmaps) in muted 2–3 ink palettes.
  - **Self-Drawn Pure-2D Schematics (`~15%–25%`)**: Mandatory Master Workflow in Section 1.4 plus 1–2 mechanism/causal/coordinate diagrams; top papers align outer stage direction with inner sub-card order and avoid empty placeholder UI icons.
  - **Real Georeferenced Maps (`~10%–20%`, heavy in Tracks B, D, E, F)**: Authentic projected coastlines, basins, road/port corridors, or national choropleths with north arrow, scale bar, and explicit cartographic attribution (`[k]`).
  - **Sourced Real Photos / Domain Exemplars (`~5%–10%`, prominent in Tracks A, B, E)**: Authentic CC/public-domain photographs of physical structures, species, terrain, or products in Section 1.1–2.1 with explicit source citation (`[k]`).
- **Scene-Grounded Concretization Observed in O-Prize Winners**: Top papers ground spatial and multi-agent diagrams in recognizable domain cues—muted court/pitch/basin/corridor outlines, distinct actor silhouettes or facility/vessel tokens, physical coordinate projections, and embedded mini-curves—rather than falling back on anonymous white boxes and plain dots.
- **Six-Dimension Academic Table Norms**: (1) Use tables for symbol contracts, multi-model error benchmarks, and structured parameter/scenario lookups—never for causal loops; (2) methods/scenarios in rows (proposed method bolded on bottom row), metrics in columns, wider ragged-right columns for descriptions; (3) shared units and direction arrows (`↑`/`↓`) lifted to headers, uniform decimal precision per column, `---` for empty cells with footnote explanation, exact column/weight sums; (4) three-line `booktabs` only (zero vertical bars), caption centered above, compact `\tabnote` below, repeated headers with `(continued)` across pages; (5) natural pre-table lead-in and 2–3 structural pattern takeaways afterward without reciting every cell; (6) automated checks for bars, empty cells, captions, decimals, and orphaned citations.
