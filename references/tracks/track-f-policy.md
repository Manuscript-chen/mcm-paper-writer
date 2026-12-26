# Track F Profile: ICM Policy Design, Governance, Econometrics, and Strategy

Load this profile alongside `references/sections/` for **ICM Problem F** across any contest year (national or international policy evaluation, regulatory governance, institutional coordination, multi-stakeholder incentives, cross-country empirical econometrics, project/client selection, and executive policy memoranda).

## 1. Track F Modeling Narrative Arc and Empirical Style

Empirical observation of multi-year Track F Outstanding papers (`22–25` main pages, median `12–13` figures, `83.3%` closing Executive Memorandum / Policy Brief) reveals a four-stage policy arc:

1. **Global or Cross-Jurisdiction Diagnostic Mapping**: Diagnose spatial, institutional, and socioeconomic disparities upfront using empirical cross-country or cross-region datasets—pairing geographic choropleth/flow maps with clustering (`PCA`/`GMM`/hierarchical) or multi-criteria capability indices (`EWM-TOPSIS`, `GRA`, `AHP`).
2. **Causal Policy Effectiveness & Institutional Mechanism Model**: Quantify whether policies actually work and through which channels using rigorous econometric, survival, or strategic models—e.g., Multi-Period Difference-in-Differences (`DID`) with parallel-trend and placebo tests, Cox Proportional Hazards / Kaplan-Meier survival curves, Structural Equation Modeling (`SEM`), Ridge/panel regression, or game-theoretic expected-utility coordination models.
3. **Actionable Program Architecture & Phased Implementation Roadmap**: Translate quantitative findings into an executable institutional plan specifying target client/agency selection, measurable objectives (`SMART` / Logical Framework Matrix `Logframe`), resource/funding allocation, and a phased multi-year implementation timeline (`Gantt` / milestone matrix).
4. **Sensitivity, Stress Testing & High-Impact Policy Memorandum**: Test parameter stability and exogenous geopolitical/economic shocks, and close with a crisp, jargon-free 1-page **Executive Policy Memorandum or Formal Letter** (`83%` of O-prize Track F papers) tailored directly to the prompted decision-maker.
5. **Target Quantitative Density**: `12–28` econometric/utility/scoring equations, `10–16` clean policy visuals (global/regional maps, parallel-trend & placebo tests, forest/survival/radar impact plots, SEM/value-chain/problem-tree SVGs, phased Gantt roadmaps), `3–7` booktabs tables, and a standalone Policy Memo/Letter.

## 2. Track F Unified Academic Palette (`policy_governance`)

Apply one diplomatic, institutional palette across all figures (strictly muted, print-safe):
- **Primary Ink (Diplomatic Navy)**: `#1B365D` (primary policy tracks, institutional hubs, treatment cohorts)
- **Secondary Ink (Policy Slate)**: `#3A6B8C` (control baselines, international benchmarks, secondary channels)
- **Highlight Ink (Institutional Amber)**: `#B8822E` (priority funding targets, high-leverage levers, milestones)
- **Contrast Ink (Policy Burgundy)**: `#9B3B48` (risk hotspots, enforcement gaps, adverse effects)
- **Neutral Parchment**: `#5A6570` / `#F4F3EF` (neutral axes, calm institutional card tint)
- **Spatial Policy Colormaps**: `YlGnBu` / `cividis` (intensity/index choropleths), `RdBu_r` with hatched negative cells (policy treatment deltas).

## 3. Track F Master Workflow and Signature Figure Taxonomy

| Paper Location | Figure Role & Non-Color Archetype | Toolkit Function |
| :--- | :--- | :--- |
| **Section 1.1 / Diagnosis** | **Global / Regional Policy Choropleth or Cross-Border Flow Map**: Authentic Esri basemap grounding international disparities, funding flows, or incident hotspots geographically. | `mcm_media_and_map_kit.py`: `plot_geo_basemap()`, `plot_locator_and_detail_map()` |
| **Section 1.4 (`Our Work`)** | **Policy Diagnosis -> Causal Evaluation -> Roadmap Architecture (SVG)**: Pure-2D 3-stage governance workflow linking Cross-Region Diagnosis -> Causal/Strategic Engines -> Implementation Roadmap & Policy Memo. | `mcm_svg_kit.py`: `build_track_f_workflow()` |
| **Institutional Logic** | **Value Chain, Problem/Objective Tree, SEM Path Diagram, or Logframe (SVG)**: Pure-2D structural causal/institutional diagram mapping stakeholders, policy levers, and measurable outcomes (zero generic placeholder UI icons). | `mcm_svg_kit.py`: `MCMDiagramCanvas`, `add_actor_token()` |
| **Causal & Survival Proof** | **Parallel-Trend + Placebo Kernel + Forest / Kaplan-Meier Impact Grid (Matplotlib)**: Validates causal identification (`p`-values, `95% CI` bars, survival curves) with distinct markers and line patterns. | `mcm_mpl_kit.py`: `apply_mcm_style("F")`, `save_mcm_figure()` |
| **Roadmap & Client Score** | **Client/Country Ranking Bar + Phased Multi-Year Gantt / Policy Radar (Matplotlib)**: Visualizes stakeholder selection scores and concrete phased rollout windows clearly. | `mcm_mpl_kit.py`: `label_bars_clear()`, `place_callout_clear()`, `hatch_negative_cells()` |

## 4. Track F Required Booktabs Table Schemas

1. **Table 1 (`Notations`)** + **Table 2 (`Cross-Jurisdiction Policy & Socioeconomic Datasets`)**: `Source | Coverage | Key Indicators | Modeling Role`.
2. **Causal / Econometric Regression & Robustness Table**: `Policy Channel / Covariate | Coefficient | Std. Error | 95% CI | p-Value | Diagnostic`.
3. **Institutional Client Ranking / Logical Framework (`Logframe`) Table**: `Goal / Candidate | Objective Verifiable Indicator | Target Delta | Verification Channel`.

## 5. Track F Positive Craft Standard

- Separate empirical correlation from causal policy identification explicitly (reporting parallel-trend, placebo, VIF, or fit indices such as `CFI`/`RMSEA`), and keep the closing Policy Memorandum strictly free of raw equations while preserving exact target metrics.
- **Positive Track F Exemplar**: *"Multi-period DID estimation confirms that coordinated enforcement legislation cuts cross-border incident rates by 18.4% within two years (p = 0.006), surviving 500-draw placebo permutation testing (Figure 6) and guiding our phased three-year rollout memo."*
