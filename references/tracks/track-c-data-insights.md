# Track C Profile: Data Insights, Statistical Modeling, ML Bake-Offs, and Inference

Load this profile alongside `references/sections/` for **MCM Problem C** across any contest year (large empirical datasets, exploratory distribution/temporal diagnosis, predictive model benchmarking, uncertainty quantification, latent-effect or hypothesis testing, clustering/classification, and data-driven strategic recommendations).

## 1. Track C Modeling Narrative Arc and Empirical Style

1. **Exploratory Diagnosis Driving Model Choice (Never Arbitrary Black Boxes)**: Immediately after cleaning and feature engineering, run an **Exploratory Data Analysis (EDA)** diagnosing concrete empirical structures—skewness, heavy tails, zero-inflation, temporal autocorrelation, latent regimes, or class imbalance. Cite those exact statistical diagnostics to justify why the chosen model family fits better than generic defaults.
2. **Mandatory Quantitative Model Bake-Off & Grounded Scope**: Benchmark the proposed model against **2–4 credible baselines** (e.g., OLS/Logistic, Poisson/Negative Binomial, ARIMA/SARIMAX, Random Forest, XGBoost/LightGBM, MLP/GRU) on identical out-of-sample or temporal validation splits whenever baseline metrics are available. Report a booktabs benchmark table (`RMSE`, `MAE`, `R^2`, `AUC/F1`, and **95% prediction/credible interval coverage**) explaining *why* the winning formulation excels; when input records supply only pooled intervals across entities, report them explicitly as pooled bounds rather than duplicating one range across individual columns.
3. **Calibrated Uncertainty Quantification**: Never report bare point estimates alone. Pair key forecasts and probabilities with calibrated **95% prediction or credible intervals** (`[Lower, Upper]`) and explicit directional deltas relative to baseline periods.
4. **Rigorous Hypothesis Testing & Latent-Effect Identification**: For open-ended analytical questions (e.g., testing whether an unobserved effect exists, detecting structural turning points, or quantifying attribute/intervention impact), pair formal statistical tests (runs/permutation tests, Bayesian Change-Point Detection, CUSUM, Granger/2SLS/IV, DID, LASSO/SHAP) with concrete empirical case studies.
5. **Cross-Domain Generalization & Stakeholder Insights (+ Prompt-Triggered Letter/Memo)**: Evaluate model portability to related datasets/settings when prompted, and distill concrete data-backed guidance for decision-makers (with a standalone 1-page Letter/Memo if requested by the prompt).
6. **Target Quantitative Density**: **Highest table density (`8–14` crisp booktabs tables)** and **highest figure density (`14–22` statistical visuals)**, paired with `12–24` clean probabilistic/statistical equations.

## 2. Track C Unified Academic Palette (`quantitative_editorial`)

Apply one crisp quantitative-journal palette across all figures (calibrated to stay strictly non-neon):
- **Primary Ink (Oxford Navy)**: `#1B3B6F` (primary model forecasts, key trajectories, focal headers)
- **Secondary Ink (Muted Teal)**: `#2E7D96` (baseline comparisons, historical curves, secondary series)
- **Highlight Ink (Antique Brass)**: `#B08535` (featured class/top-tier bars, tenure/event highlights)
- **Contrast Ink (Muted Crimson)**: `#9E3B3B` (negative deltas, breakpoint lines, anomaly flags)
- **Positive Delta Ink (Deep Sage)**: `#2E7454` (positive delta annotations, lift arrows)
- **Neutral Slate**: `#495057` / `#C4CED8` (CI shading, hatched bands, neutral fills).

## 3. Track C Master Workflow and Signature Figure Taxonomy

| Paper Location | Figure Role & Non-Color Archetype | Toolkit Function |
| :--- | :--- | :--- |
| **Section 1.1 (`Background`)** | **Sourced Domain Exemplar Graphic / Context Photo or Regional Map**: Cited authentic domain image (e.g., game UI screenshot, open-license photo of modeled physical products/venues, or country-level thematic map) grounding the dataset context immediately when tangible items or regions are modeled. | `mcm_media_and_map_kit.py`: `frame_context_photo()`, `plot_geo_basemap()` |
| **Section 1.4 (`Our Work`)** | **Pure-2D Data-to-Inference Dual-Engine Grid (SVG)**: Top row pairs Assumption circles with pure-2D Data Ledger (`add_data_stack()`) + EDA micro-chart + Feature Matrix; middle splits into Prediction Engine and Effect/Attribution Engine; bottom chains Sensitivity -> Task 3 Insights & Decision Brief with zero dead ends (compare `variant=1` grid vs `variant=2` horizontal spine). | `mcm_svg_kit.py`: `build_track_c_workflow()` |
| **EDA / Data Prep (Sec 4)** | **Empirical Distribution & Temporal Diagnostic (Matplotlib)**: Side-by-side distribution skew/zero-inflation or class/time-series diagnostic justifying feature transformations and count/temporal models. | `mcm_mpl_kit.py`: `plot_track_c_eda_diagnostic()` |
| **Validation Bake-Off** | **2x2 Multi-Model Actual-vs-Predicted Parity Grid (Matplotlib)**: Four-model parity scatter grid with 45-degree identity line and clean `RMSE` / `R^2` callout badges proving superior calibration over baselines. | `mcm_mpl_kit.py`: `plot_track_c_model_bakeoff()` |
| **Core Predictions** | **Ranked Forecast Bar + Hatched 95% CI Band + Delta Annotations (Matplotlib)**: Signature Track C visualization pairing grouped/stacked forecast bars, hatched `95%` uncertainty band, and `+k` / `-k` change labels. | `mcm_mpl_kit.py`: `plot_track_c_forecast_ci()` |
| **Effect / Attribution** | **Change-Point / Event-Study Trajectory + Feature/Entity Heatmap (Matplotlib)**: Left panel tracks raw vs. smoothed series across an intervention/event window with detected breakpoint; right panel displays a clean entity-by-attribute importance heatmap. | `mcm_mpl_kit.py`: `plot_track_c_changepoint_and_heatmap()` |

## 4. Track C Required Booktabs Table Schemas

1. **Table 1 (`Notations`)** + **Table 2 (`Descriptive Statistics & Feature Engineering Summary`)**: `Variable | Mean | SD | Min | Median | Max`.
2. **Model Performance Bake-Off Table**: Baselines above `\midrule`, proposed model bolded at bottom (`RMSE ($\downarrow$) | MAE ($\downarrow$) | $R^2$ ($\uparrow$) | 95% CI Coverage ($\uparrow$)` or `AUC / F1`).
3. **Ranked Forecasts / Classifications with 95% CI Table**: Multi-level `\cmidrule` headers reporting point estimate, `[Lower, Upper]` interval, and delta.
4. **Statistical Test / Effect Attribution Table**: `Factor / Predictor | Estimate | Std. Error | 95% CI / $p$-value | Significance` (`*p<0.1, **p<0.05, ***p<0.01`).

## 5. Track C Visual Clearance and Positive vs. Prohibited Craft

- **Callout Clearance Rule**: On change-point or event-study panels, park annotation boxes cleanly in open canvas quadrants via `place_callout_clear()` and use `label_bars_clear()` near threshold lines.
- **Positive Track C Exemplar**: *"Because 55.7% of panel observations equal zero and positive counts exhibit severe overdispersion (variance-to-mean ratio 18.4; Figure 2), we replace ordinary regression with a two-stage Hurdle-Tobit ensemble that reduces holdout RMSE by 48.3% (Table 2)."*
