# Track A Profile: Continuous Modeling (Physics, Mechanics, and Dynamical Ecosystems)

Load this profile alongside `references/sections/` for **MCM Problem A** across any contest year (continuous physical mechanics, differential-equation ecosystems, continuum wear/diffusion/thermal/fluid fields, and stability or inverse physical inference).

## 1. Track A Modeling Narrative Arc and Mathematical Style

1. **First-Principles Governing Equations First**: Anchor every core sub-model in an explicit continuous law—such as coupled ODEs (Lotka-Volterra, logistic/ecological succession, population sex-ratio feedback), PDEs (diffusion, advection-continuity, heat/stress), continuum mechanics (wear laws, constitutive damage/fatigue), or energy/force conservation—before introducing empirical modulation terms.
2. **Dimensional Rigor, Geometry, and Stability Analysis**:
   - Establish an explicit spatial coordinate frame or compartment state diagram early so every derivative, spatial integral, boundary condition, and flux term is unambiguous.
   - Enforce strict SI or domain-standard physical unit consistency throughout `Table 1` and derivations; verify dimensional homogeneity explicitly when coupling physical laws with empirical functions.
   - Analyze mathematical behavior deeply: equilibrium points, Jacobian stability / phase portraits, convergence rates, or numerical discretization (RK4, finite difference, FEM, Monte Carlo bounds).
3. **Forward Simulation to Diagnostic / Inverse Inference**: Progress cleanly from **Physical / Biological Forward Formulation** -> **Parameter Calibration & Numerical Solution** (fitting, PSO/EM/BIC, ODE/PDE integration) -> **Scenario / Inverse Diagnostics** (long-horizon stability, environmental stress regimes, lifespan or historical inference, perturbation sensitivity).
4. **Target Quantitative Density**: Highest display-equation density across all tracks (`25–45` numbered equations), `12–18` physics/dynamics figures, `3–7` compact parameter/calibration/validation tables, and Memo only if explicitly requested by the prompt.

## 2. Track A Unified Academic Palette (`mineral_mechanics`)

Apply one consistent muted palette across all SVG and Matplotlib figures (zero default neon RGB):
- **Primary Ink (Deep Slate Navy)**: `#1D3557` (governing trajectories, primary fields, focal titles)
- **Secondary Ink (Steel Blue)**: `#457B9D` (secondary states, fitted profiles, confidence bands)
- **Emphasis Ink (Muted Rust Brick)**: `#B54A3E` (coordinate axes, critical thresholds, stability bifurcations)
- **Warm Neutral (Mineral Sand)**: `#B88A58` (auxiliary curves, environmental stress bands)
- **Neutral Slate**: `#5C6B73` (gridlines, reference asymptotes, secondary dashed paths)
- **Continuous Colormaps**: `coolwarm` / `RdBu_r` (diverging fields) and `cividis` / `viridis` (monotonic scalar fields).

## 3. Track A Master Workflow and Signature Figure Taxonomy

Ensure cross-section visual diversity in grayscale by pairing these five distinct visual archetypes:

| Paper Location | Figure Role & Non-Color Archetype | Toolkit Function |
| :--- | :--- | :--- |
| **Section 1.1 (`Background`) / Data** | **Sourced Physical / Species Context Photo or Real Basin Map**: Cited real-world artifact/organism photo OR georeferenced ocean/terrain basemap with scale bar & north arrow. | `mcm_media_and_map_kit.py`: `fetch_inaturalist_photo()`, `frame_context_photo()`, `plot_geo_basemap()` |
| **Section 1.4 (`Our Work`)** | **3-Stage Continuous-Pipeline Spine (SVG)**: Top 3-phase stage strip over a 3-column physical/dynamical architecture (System Geometry/Setup -> Forward Governing Equations & Inverse/Scenario Diagnostics -> Sensitivity Loop with embedded micro-curve glyph). | `mcm_svg_kit.py`: `build_track_a_workflow()` |
| **Model Setup (Sec 3/4)** | **3D Isometric Domain & Mechanism Schematic (SVG)**: Clean axonometric domain with axes $(x,y,z)$, active field contours, and dual-mode transverse density profile (zero uniform card grids). | `mcm_svg_kit.py`: `build_physical_coordinate_schematic()` |
| **Spatial / Phase Field Results** | **2x2 Continuous Field / Contour / Phase-Plane Evolution (Matplotlib)**: Time-indexed or regime-indexed continuous 2D/3D spatial fields or parameter-space response contours sharing one colorbar and uniform axis limits. | `mcm_mpl_kit.py`: `plot_track_a_surface_evolution()` |
| **Calibration & Model Selection** | **Empirical Profile Fit + Complexity/Error Selection Curve (Matplotlib)**: Dual-panel layout pairing observed scatter + governing curve + shaded `95%` band alongside a BIC/error-vs-complexity elbow or residual check. | `mcm_mpl_kit.py`: `plot_track_a_fit_and_selection()` |
| **Uncertainty & Sensitivity** | **Monte Carlo Posterior / Time-Series Envelope + Parameter Sweep (Matplotlib)**: Left panel displays stochastic distribution with `95% CI` bounds (or state trajectories under stress); right panel displays smooth multi-curve ODE/PDE parameter sweeps. | `mcm_mpl_kit.py`: `plot_track_a_mc_and_sensitivity()` |

## 4. Track A Required Booktabs Table Schemas

1. **Table 1 (`Notations`)**: `Symbol | Definition | Physical Unit` (`c X c`), strict dimensional verification.
2. **Physical / Biological Parameter Table**: `Parameter | Symbol | Calibrated Value | Source / Range` (compact rows, uniform decimal precision).
3. **Validation & Diagnostic Summary Table**: Compares model predictions against empirical measurements, historical benchmarks, or regime thresholds (`Regime / Quantity | Observed / Benchmark | Model Prediction | Relative Error (%)`).

## 5. Track A Figure Cadence and Positive vs. Prohibited Craft

- **Visual Cadence Rule**: Across a 21–25 page Track A paper, include **8–12 distinct figures** (mixing sourced physical/species photos or real basin maps, pure-2D vector schematics, and 6–9 Matplotlib field contours, profile fits, MC posteriors, and sensitivity sweeps) so consecutive pure-text/equation stretches never exceed 2 pages.
- **Positive Track A Exemplar**: *"Coupling the continuum sliding law with a Beta(4,4) lateral load distribution yields the 2D evolution PDE in Equation (9). Figure 4 maps predicted depth contours across sparse versus dense occupancy regimes, revealing a 14.2 cm outward shift in peak curvature under parallel transit."*
