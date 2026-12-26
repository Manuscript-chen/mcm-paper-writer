# Track E Profile: ICM Environmental Science, Ecology, Risk, and Sustainability

Load this profile alongside `references/sections/` for **ICM Problem E** across any contest year (coupled human-natural systems, ecosystem dynamics and biodiversity, climate or disaster risk pricing, land-use transition, resource conservation, multi-criteria sustainability indices, and long-horizon intervention planning).

## 1. Track E Modeling Narrative Arc and Empirical Style

Empirical observation of multi-year Track E Outstanding papers (`24–25` main pages, median `13` figures, `4–5` tables, `50%` closing stakeholder letter/brief) reveals a four-stage sustainability arc:

1. **Ecological, Physical, or Hazard-Risk Mechanism Model**: Couple biological, climatic, or hazard drivers directly to human activity via transparent governing dynamics—e.g., Lotka-Volterra / Holling trophic food-web ODEs, hazard-exposure-vulnerability (`EAL`, `CRF`) risk models, actuarial pricing (`CAPM`/loss-distribution), or land-cover stock-flow dynamics. Include seasonality, carrying capacity, or stochastic climate shocks explicitly.
2. **Composite Sustainability & Stability Assessment**: Pair dynamical state variables with a rigorous multi-criteria evaluation layer (e.g., Entropy Weight Method `EWM-AHP`, `CRITIC-AHP`, `TOPSIS`, Shannon-Wiener diversity index, food-web connectance, or Jacobian/spectral stability $\lambda_{\max}$) that scores ecological health, economic viability, and social resilience on a unified scale.
3. **Scenario Comparison, Bifurcation, and Real-Site Case Transfer**: Benchmark baseline trajectories against `3–5` concrete intervention scenarios (e.g., phased transition, natural controls, risk pooling, preservation tiers) across long time horizons, test nonlinear tipping points or parameter bifurcations, and apply the framework to concrete real-world geographic sites or landmarks.
4. **Robustness & Prompt-Triggered Stakeholder Letter / Brief**: Run local sensitivity plus global perturbation or bifurcation sweeps, and close with a plain-language 1-page Letter or Action Brief for community leaders, land managers, farmers, or agencies whenever requested.
5. **Target Quantitative Density**: `15–34` coupled dynamical/scoring equations, `10–18` domain-grounded visuals (real satellite/aerial or landmark photos, geographic risk/site maps, trophic/coupling schematics, multi-scenario trajectories, bifurcation plots), and `4–8` crisp booktabs tables.

## 2. Track E Unified Academic Palette (`botanical_sustainability`)

Apply one earth-system muted palette across all figures (strictly non-neon, high grayscale contrast):
- **Primary Ink (Deep Forest Pine)**: `#1E4D3B` (sustainable regimes, primary ecosystems, core frames)
- **Secondary Ink (Moss Sage)**: `#3D7A5E` (recovery curves, natural interventions, positive indices)
- **Highlight Ink (Matte Earth Ochre)**: `#9C713A` (economic/agricultural layer, transitional phases)
- **Warning Ink (Clay Rust)**: `#A84638` (ecological collapse, extreme hazard zones, tipping thresholds)
- **Neutral Mineral**: `#586660` / `#EDF3EF` (baseline reference lines, subtle zone tints)
- **Spatial Risk / Ecology Colormaps**: `YlGn` / `mcm_cividis` (matte non-neon sequential resilience), `mcm_earth_div` (matte ecological vs. hazard contrast paired with hatching on negative tiles).

## 3. Track E Master Workflow and Signature Figure Taxonomy

| Paper Location | Figure Role & Non-Color Archetype | Toolkit Function |
| :--- | :--- | :--- |
| **Section 1.1 (`Background`)** | **Real Satellite / Aerial Site Photo or Regional Risk Choropleth Map**: Authentic cited imagery or Esri Physical/Imagery map grounding ecological/hazard context immediately. | `mcm_media_and_map_kit.py`: `frame_context_photo()`, `plot_geo_basemap()` |
| **Section 1.4 (`Our Work`)** | **Coupled Human-Nature 3-Tier Sustainability Pipeline (SVG)**: Links Environmental/Risk Drivers -> Coupled Dynamical & Multi-Criteria Scoring Engines -> Scenario Bifurcation, Site Transfer & Stakeholder Action Plan. | `mcm_svg_kit.py`: `build_track_e_workflow()` |
| **System Mechanism** | **Trophic Web / Stock-Flow / Risk-Transfer Schematic (SVG)**: Pure-2D domain-concretized interaction diagram using recognizable domain actor/compartment tokens (zero generic placeholder UI icons). | `mcm_svg_kit.py`: `MCMDiagramCanvas`, `add_actor_token()`, `build_causal_loop_diagram()` |
| **Dynamical Regimes** | **Multi-Scenario Trajectory & Phase-Space Grid (Matplotlib)**: Compares baseline vs. phased interventions over seasonal/multi-year cycles with distinct line styles, markers, and equilibrium bounds. | `mcm_mpl_kit.py`: `apply_mcm_style("E")`, `save_mcm_figure()` |
| **Evaluation & Bifurcation** | **Composite Index Breakdown + Parameter Bifurcation / Sensitivity Panel (Matplotlib)**: Stacked/grouped sustainability scores alongside bifurcation or sensitivity elasticity bands. | `mcm_mpl_kit.py`: `label_bars_clear()`, `place_callout_clear()`, `hatch_negative_cells()` |

## 4. Track E Required Booktabs Table Schemas

1. **Table 1 (`Notations`)** + **Table 2 (`Ecological, Climate, and Socioeconomic Data Sources`)**: `Dataset | Spatial/Temporal Scope | Key Variables | Modeling Role`.
2. **Multi-Criteria Indicator Hierarchy & Weights Table**: `Target Dimension | Indicator | Direction (+/-) | Objective Weight | Combined Weight`.
3. **Intervention Scenario & Site Comparison Table**: `Scenario / Site | Ecological Metric | Economic Metric | Composite Index | Stability Verdict`.

## 5. Track E Positive Craft Standard

- Anchor every sustainability score in physical or ecological units (biomass, loss dollars, diversity index) before normalizing, and distinguish gradual degradation from sharp bifurcation thresholds.
- **Positive Track E Exemplar**: *"Replacing broad-spectrum inputs with targeted seasonal controls lowers secondary consumer decline by 41.2% while raising the composite EWM-AHP sustainability score from 0.48 to 0.79 across five annual cycles (Table 4)."*
