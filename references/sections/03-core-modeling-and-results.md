# Section 3: Core Mathematical Modeling, Calibration, and Results

> **Scope**: Occupies **46%–60% of the main paper (`11.0–15.0 pages`)** across `2–4` major numbered sections (one per task or coupled modeling stage). Always pair this module with the single matching track profile in `references/tracks/`.

## 1. Role, Judge Effect, and Boundary Contract

- **Core Role**: Deliver formal mathematical derivations, solver transparency, empirical or benchmark validation, and quantified analytical answers for every task declared in `1.2 Restatement`.
- **Intended Judge Effect**: Separates Honorable Mention from Outstanding Winner. Judges check whether governing equations arise cleanly from physical or empirical mechanisms, whether parameters are calibrated transparently, whether baselines are compared fairly, and whether figures explain *why* results occur.
- **Deliberate Omissions**: Skip textbook proofs of well-known standard formulas, omit cell-by-cell recitation of table values, and defer global sensitivity sweeps and overall weakness lists to Section 4.

## 2. Inbound, Inter-Task, and Outbound Handoffs

- **Inbound (from Section 2)**: Reuse exact symbols and units from `Table 1`, invoke Assumptions 1–$k$ explicitly (`By Assumption 2, ...`), and ingest cleaned data from Data Preparation.
- **Inter-Task Chaining**: Begin each subsequent modeling section by naming the calibrated state or metric carried forward from the prior section (*"Carrying forward the equilibrium flows $f_e^*$ from Section 5, ..."*).
- **Outbound (to Sections 4, 5, and 0)**: Close each major task section with a crisp 2–3 sentence synthesis directly answering its `1.2 Restatement` bullet with the exact rounded headline figures copied verbatim into Page 1 Summary and any closing Memo/Article.

## 3. Mandatory Four-Step Modeling Cycle Per Task Section

1. **Mechanism Rationale (`70–110 words`, 1 paragraph)**: Identify the mathematical structure of the sub-problem (coupled ODE/PDE, constrained Pareto optimization, zero-inflated panel, directed multi-layer graph, or hierarchical LP/SD) and explain why it addresses the empirical or physical mechanism directly.
2. **Formal Mathematical Formulation (Equations + Pseudocode)**:
   - Derive governing laws, objectives, constraints, or likelihoods as right-numbered display equations (`Equation~\eqref{eq:...}`), punctuated grammatically as part of the sentence.
   - Define every newly introduced local variable immediately below its equation in a compact *"where ..."* clause, followed by one sentence explaining physical, economic, or statistical meaning.
   - Encapsulate nontrivial iterative algorithms (DP, PSO, GA, MCMC, NSGA-II, EM, Dijkstra, Apriori) in clean `algorithm2e` ruled pseudocode blocks (`8–15` lines, explicit Input/Output).
3. **Calibration, Validation, and Solver Transparency**:
   - Write every simulated differential-equation system, optimization objective, and Monte Carlo perturbation loop explicitly in the manuscript—never apply undisclosed per-regime post-hoc scaling multipliers to match external targets, never simulate a "Monte Carlo" distribution with standalone random draws outside the governing solver, and never present a target-fitted scaling constant as a forward empirical ratio.
   - Report calibrated constants in compact three-line booktabs tables (`caption ABOVE`, generated programmatically from `results.json`), verify dimensional consistency across every term, document solver settings (grid step, iterations, convergence tolerance, exact number of calibrated parameters), and validate against empirical holdouts or competing baselines (`RMSE`, `MAE`, `$R^2$`, `MAPE`, 95% CI coverage).
4. **Quantitative Results, Four-Media Visuals, and Analytical Synthesis**:
   - Pair `1–2` track-signature 600-DPI visuals (real georeferenced maps via `plot_geo_basemap()` for spatial outputs; clean Matplotlib plots via `mcm_mpl_kit.py` using `place_callout_clear()` and `label_bars_clear()`; pure-2D SVGs via `mcm_svg_kit.py` using `add_curved_arrow()`) with `1–2` three-line tables, maintaining `<= 2` consecutive pages between visuals/tables.
   - Follow every figure and table with `2–3` analytical takeaway sentences explaining the governing mechanism and key margins.

## 4. Language Style Profile

| Dimension | Section 3 Target Standard |
| :--- | :--- |
| **Register & Voice** | Direct, transparent scientific English combining mathematical subjects (`~55%`), active first-person plural (`~25%`), and concise passive voice (`~20%`). |
| **Tense** | **Present tense** for governing laws, solver structure, and figure/table analysis; **past tense** for completed training, fitting, and holdout experiments. |
| **Sentence Rhythm & Micro-Grammar** | Mix `10–15 word` diagnostic verdicts with `20–28 word` derivations; never start sentences with bare math symbols; keep figure/table captions concise (`4–16 w` single, `8–22 w` multi-panel). |
| **Observed Transitions** | `Based on`, `Therefore`, `According to`, `As shown in Figure/Table ...`, `However`, `Specifically`, `In contrast`. |

## 5. Cross-Topic Positive Exemplar

> *Carrying forward the calibrated baseline flows $f_e^*$ from Section 5, we isolate all corridors exceeding 85% capacity utilization to anchor candidate transfer hubs in Equation (14). As shown in Table 4, the coupled two-stage solver lowers peak holdout RMSE by 48.3% relative to single-stage regression while raising 95% interval coverage from 79.2% to 88.6%.*

## 6. Binary Checkable Audit Checklist

- [ ] Every task section completes the 4-step cycle: Mechanism Rationale -> Equations/Algorithm -> Calibration/Validation -> Results & Analytical Synthesis.
- [ ] Every display equation is right-numbered, punctuated grammatically, introduced by prose, and followed by local variable definitions (zero sentences opening with bare math symbols).
- [ ] Every spatial result uses real georeferenced cartography (`plot_geo_basemap()`) with scale bar and north arrow; every self-made figure has verified `.svg`/`.pptx` editable files in `figure_manifest.json` and passes `render_and_audit_figure.py` (exit 0).
- [ ] All tables obey six-dimension booktabs discipline (zero `|`, zero empty cells, caption ABOVE, uniform decimals, analytical post-table prose).
- [ ] Visual cadence maintains `>= 1` figure, table, or algorithm every `<= 2` consecutive body pages (`0` sparse pages `< 58%` fill).
