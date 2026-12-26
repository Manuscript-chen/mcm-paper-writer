# Track B Profile: Discrete Modeling, Multi-Objective Optimization, and Operational Strategy

Load this profile alongside `references/sections/` for **MCM Problem B** across any contest year (constrained discrete optimization, operational planning and resource allocation, search-and-rescue or scheduling logistics, multi-pillar policy systems, cross-context model generalization, and executive decision memos).

## 1. Track B Modeling Narrative Arc and Decision-System Style

1. **Multi-Criteria Decision Coupling**: Frame the core challenge explicitly as a structured trade-off across competing operational or societal criteria (e.g., **Cost / Economic Return**, **Safety / Operational Effectiveness**, and **Environmental / Social Sustainability**). Capture nonlinear diminishing returns, resource ceilings, spatial/temporal constraints, or probabilistic uncertainty explicitly.
2. **Canonical Optimization & Decision Formulation**:
   - Present the unified optimization or decision model in clean canonical form (`\max / \min \mathbf{F}(\mathbf{x})` subject to explicit budget, capacity, probability, or operational constraints), naming the exact solver (e.g., SLSQP Pareto scalarization, NSGA-II, Dynamic Programming, Integer/Linear Programming, Bayesian Grid Search, or Coupled System Dynamics + L-BFGS-B).
   - Weight multi-criteria indicators transparently (e.g., AHP with Consistency Ratio `CR < 0.1`, Entropy Weight Method, TOPSIS) and report exact weight tables verifying `\sum w_i = 1.000`.
3. **Operational / Fiscal Allocation Schedule**: Translate mathematical optima (`\mathbf{x}^*`) into concrete, actionable deployment schedules, equipment selections, tax/reinvestment shares, or phased operational plans.
4. **Model Generalization & Adaptability Section**: Most Track B prompts test transferability to a **contrasting second setting** (e.g., a second destination, different ocean/terrain, multi-unit scaling, or alternate budget regime). Explicitly distinguish invariant structural equations from recalibrated local parameters, supported by a side-by-side comparison table.
5. **Prompt-Triggered 1-Page Executive Memo**: When the prompt requests communicating recommendations to authorities or stakeholders, close with a standalone 1-page non-technical **Memorandum** featuring baseline risk, 3–4 concrete measures, and exact quantified outcomes.
6. **Target Quantitative Density**: `18–32` numbered equations, `12–16` trade-off/allocation/sensitivity visuals, `4–7` structured tables, plus Executive Memo when triggered.

## 2. Track B Unified Academic Palette (`eco_governance`)

Apply one muted analytical-governance palette across all figures (never clashing neon purple/lime):
- **Primary Ink (Deep Slate Teal)**: `#264653` (total utility, primary schedules, structural borders)
- **Secondary Ink (Forest Pine)**: `#2A6F4E` (sustainability/effectiveness metrics, optimal feasible regions)
- **Emphasis Ink (Muted Matte Ochre)**: `#9C743C` (fiscal/cost trajectories, economic levers)
- **Risk Ink (Muted Terracotta)**: `#B3583F` (constraint ceilings, risk exposure, inaction baseline)
- **Soft Neutral (Sage Gray)**: `#6E947A` (auxiliary allocations, reference bands)
- **Continuous Colormaps**: `mcm_teal_seq` / `mcm_cividis` (matte non-neon sequential scales registered by `mcm_mpl_kit.py`) and `mcm_earth_div` (diverging trade-off heatmaps paired with hatching on negative tiles).

## 3. Track B Master Workflow and Signature Figure Taxonomy

| Paper Location | Figure Role & Non-Color Archetype | Toolkit Function |
| :--- | :--- | :--- |
| **Section 1.1 (`Background`) / Site** | **Real Study-Area Locator + Detail Map or Sourced Site Photo**: Georeferenced 1x2 regional locator + city/coast/basin map OR cited real-world site/structure photograph. | `mcm_media_and_map_kit.py`: `plot_locator_and_detail_map()`, `plot_geo_basemap()`, `frame_context_photo()` |
| **Section 1.4 (`Our Work`)** | **Tri-Pillar Convergence Bus (SVG)**: Three parallel objective/module columns feeding into a horizontal Optimizer/Decision Bus, flanked by Sensitivity and converging onto Generalization + Executive Memo. | `mcm_svg_kit.py`: `build_track_b_workflow()` |
| **System Mechanism (Sec 3)** | **Causal Loop / Operational Feedback Diagram (SVG)**: Polarized reinforcing (`+`) and balancing (`-`) feedback arcs connecting decision levers, system state, cost/risk, and performance (circles + curved arcs, zero grid boxes). | `mcm_svg_kit.py`: `build_causal_loop_diagram()` |
| **Optimization Core** | **1x2 Pareto Trade-Off Frontier Panel (Matplotlib)**: Pairwise objective trade-off scatters color-encoded by the third criterion with a crisp star marker highlighting the chosen knee optimum (minimum 8pt tick labels). | `mcm_mpl_kit.py`: `plot_track_b_pareto_frontier()` |
| **Multi-Period / Allocation Plan** | **2x2 Operational Trajectory & Stacked Allocation Dashboard (Matplotlib)**: Clean aligned panels showing state trajectory vs. constraint cap, stacked budget/equipment allocation, and key performance indices with zero label collisions. | `mcm_mpl_kit.py`: `plot_track_b_policy_dashboard()` |
| **Sensitivity & Generalization** | **2D Lever Synergy / Probability Heatmap + Sensitivity Tornado (Matplotlib)**: Left panel displays a 2D contour heatmap of interacting levers (or spatial search probability); right panel ranks parameter elasticities cleanly. | `mcm_mpl_kit.py`: `plot_track_b_synergy_and_tornado()` |

## 4. Track B Required Booktabs Table Schemas

1. **Table 1 (`Notations`)**: Grouped cleanly by sub-model/criterion with exact units.
2. **Data Sources & Criteria Weights Table**: Indicators, weighting outputs (`\sum w_i = 1.000`), or candidate equipment/policy specifications.
3. **Optimal Operational / Multi-Period Schedule Table**: Exact decision variables and predicted outcomes per period or scenario (strict uniform decimal precision per column).
4. **Generalization / Scenario Comparison Table**: Structured `2 : 4 : 4` table contrasting baseline context vs. generalized setting (`Dimension | Baseline Case | Extended Case`).

## 5. Track B Visual Clearance and Positive vs. Prohibited Craft

- **Curved-Arrow Clearance Rule**: Use `build_causal_loop_diagram()` so feedback polarity symbols (`+`/`-`) and labels sit cleanly offset along the outward Bézier normal with automatic node-collision avoidance.
- **Positive Track B Exemplar**: *"Table 4 contrasts the coastal port equilibrium against an inland reserve transfer: identical structural utility equations shift optimal conservation reinvestment from 54.3% to 66.7% due to higher ecological marginal returns."*
