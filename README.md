# mcm-paper-writer (v9.5)

Year-agnostic, COMAP Outstanding-grade Agent Skill for end-to-end MCM/ICM mathematical modeling, scientific visualization, canonical `mcmthesis` LaTeX typesetting, editable native-OMML Word draft export, and automated judge-perspective verification across Problems A, B, C, D, E, and F.

## End-to-End 7-Stage Pipeline

1. **Stage 1 — Primary Literature & Pre-Contest Temporal Grounding (`verified_refs.json`)**: Zero fabricated citations, explicit `knowledge_gaps[]`, `key_fact_verified` per source, and automated `--contest-year` + `--contest-month` temporal & event-date attribution checks so post-contest same-year releases are never cited.
2. **Stage 2 — Deep Problem Analysis (`artifacts/02_problem_analysis.md`)**: Subtask dependency DAG, implicit constraints, data-structure audit, and anti-leakage rules before equations or code.
3. **Stage 3 — Mathematical Modeling & Symbol Registry (`artifacts/symbol_registry.json`)**: Paired assumptions, globally unique notation, base-rate and conserved-domain continuation compatibility, inverse-scale physical mapping for normalized states, zero orphaned equations, and explicit parameterization of regime-separating constants.
4. **Stage 4 — Reproducible Solver, Signed KPI Verification & Solver-Parity Sensitivity (`results.json`)**: Fixed RNG seed, `empirical | simulated | projected` provenance tags, signed `expected_sign` (`"+" | "-"`) downstream-KPI `verification_checks`, AST tautology checks, structurally independent validation simulators, cross-sweep solver parity (`dt`, CFL `< 1`, `t_max`, `>= 95%` completion), and empirically verified MC switch boundaries (`P(challenger_wins | claimed_region) > 50%`).
5. **Stage 5 — Dual-Track Visuals (`auto` & `human` Modes)**:
   - **Track A (Data Plots, Quantitative 3D & True 3D Physical Scenes)**: 600-DPI color and grayscale Matplotlib plots via `scripts/mcm_mpl_kit.py` + native vector `.svg`/`.pptx` bundles via `scripts/export_editable_bundle.py`, combining quantitative 3D data plots (`plot_3d_surface_with_contours()`, `plot_3d_segmented_layers()`, `plot_3d_pareto_with_projections()`—never decorative fake-3D pies or extruded 2D bars) with true shaded 3D physical object, cutaway & motion-field scenes via `scripts/mcm_3d_scene_kit.py` (`Scene3DBuilder`: directional `LightSource` shading, `add_revolved_body()`, `add_cutaway_cylinder()`, `add_swept_airfoil()`, `add_vertical_fin()`, `add_3d_field_slice()`, `add_motion_streamline()`, `add_helical_vortex()`, `add_force_vector()`, `add_3d_particles()`, `add_frameless_callout()`), calm frameless side notes (`place_callout_clear(..., framed=False)` / `add_frameless_note()` with zero sudden bright-red boxes), `<= 100%` bounded percentage y-axes, `>= 3 px` bar-label wall clearance, inner-axis text containment, and full multi-year seasonal band shading.
   - **Track B (Clean Flat-2D Multi-Shape Workflows & Scoped Spatial Strata)**: Crisp **flat-2D** SVG methodology workflows via `scripts/mcm_svg_kit.py` (never forcing artificial 3D styling onto standard workflows) enforcing role-matched semantic geometry (`add_ellipse()`, `add_stadium()`, `add_diamond()`, `add_hexagon()`, `add_parallelogram()`, `add_cylinder_3d()`, `add_circle()`, `add_ring_hub()`, `add_chevron_stage()`—banning all-rectangle monotony), frameless side notes (`add_callout_note()`), separated opposing ports, invisible zero-radius ray waypoints, circular-node rim clearance, 2.5D isometric matte strata (`add_iso_slab()`, `add_iso_prism()`, `build_isometric_layered_architecture()`) reserved strictly for multi-layer physical or cyber-physical spatial systems, and read-only `SciFigureStudio` catalog curation (`templates_pub.json`, `lucide_pro.json`, `specimens_pro.json`, `photos_cc0.json`) with cryptographic `drafts/refs/ref_provenance.json` (zero fake local stubs).
   - **Judge-Eye Visual Auditor**: `scripts/render_and_audit_figure.py` catches legend-over-curve/bar/scatter occlusion, grouped-bar value-label grazing/overflow, text-vs-spine/tick collisions, schematic arrow-rim pileups, font-floor violations (`>= 7.0 pt`), and grayscale contrast collapse.
6. **Stage 6 — Canonical `mcmthesis` LaTeX/PDF + Clean Native-OMML Word Draft**:
   - Canonical official template: `templates/mcm_paper_mcmthesis.tex` (`mcmthesis`, Option 1 pure-black typography with COMAP red strictly on Page 1 Problem & Team Control Number; `templates/mcm_paper.tex` kept as offline fallback) with `--max-main-pages` sub-25 cap support, rendered PDF equation-tag wrap and non-float body-prose float-only page detectors, and a Tier-1 **Zero Meta-Pipeline Leakage Gate** enforcing 100% in-character contest-weekend voice.
   - Automated macro sync (`scripts/sync_results_to_latex.py`) locks numbers across Summary Sheet, Body/Tables, Figures, and Closing Memo.
   - Clean native Word `.docx` draft (`scripts/export_docx_draft.py` + `scripts/latex_to_omml.py`) emits editable ECMA-376 `<m:oMathPara>` display equations and inline `<m:oMath>` equations in pure black (`blue_xml = 0`, zero title color-arg leaks, decoded European/Scandinavian TeX diacritics, and math-safe `algorithm2e` splits).
7. **Stage 7 — Mandatory Two-Pass Adversarial Self-Audit & Repair Loop**: Direct numerical spot-check of printed LaTeX equations against executed solver outputs, verbatim code-to-manuscript parameter/matrix/bound audit, signed monotonicity & switch-boundary audit, temporal bounds, zoomed color+grayscale figure inspection, and native OMML XML verification before final delivery.

## Blind Validation Benchmark (27 Unique Unseen Problems, Tracks A–F)

Every blind validation paper is scored independently by a blind COMAP Red-Team reviewer across four weighted dimensions (Problem Fidelity `0.25`, Mathematical Rigor `0.35`, Numerical & Visual Integrity `0.25`, Persuasive Clarity `0.15`); any unresolved High defect blocks `PASS`.

| Blind Cohort | Scope & Tracks | Build & Native OMML (`blue_xml = 0`) | Blind Red-Team Verdict | Mean Score (`/ 100`) |
| :--- | :--- | :---: | :--- | :---: |
| **Prior Unseen Waves** | `n = 15` unseen problems across Tracks A–F (v8.1–v8.2) | `14 / 15` Build + `.docx` | `14` `CONDITIONAL_PASS`, `1` `FAIL` | `73.11 -> 77.94` |
| **Batch 3A (v9.0 Remediation)** | `n = 4` (Tracks A, C, E, F; `mcmthesis` migration) | **`4 / 4 (100%)`** (`14–29 oMathPara`, `423–1,015 oMath`) | **`4 / 4 (100%) PASS`** (`0` High; **`+16.94 pts`** vs. prior `74.26 / 0% PASS`) | **`91.20`** |
| **Batch 3B (v9.0 Brand-New Unseen)** | `n = 8` (Tracks A, B, C×2, D×2, E, F; initial v9.0) | **`8 / 8 (100%)`** (`13–22 oMathPara`, `434–744 oMath`) | **`3 / 8 (37.5%)` Immediate `PASS`** (`0` High: A `90.55`, C `90.15`, F `89.80`); `5 / 8` `CONDITIONAL_PASS`; **`0` `FAIL`** | **`84.54`** |
| **Batch 3C (v9.1 Gates Verified)** | `n = 8` (same 8 unseen A–F after v9.1 gates on the 5 `COND` cases) | **`8 / 8 (100%)`** (`blue=0, blk=0, acc=0, str$=0`) | **`7 / 8 (87.5%) PASS`** (`0` High: C `93.60`, B `91.15`, A `90.55`, C `90.15`, D `89.80`, F `89.80`, E `89.10`); `1` `CONDITIONAL_PASS` (D `81.80`); **`0` `FAIL`** | **`89.49`** |
| **Combined v9.0/v9.1 Cohort** | **`n = 12`** (`27` cumulative unique unseen A–F problems) | **`12 / 12 (100%)`** | **`11 / 12 (91.7%) PASS`**, `1` `CONDITIONAL_PASS`, **`0` `FAIL`** | **`90.06`** |

### v9.5 High-Contrast 3D CFD Fluid Bundles & Flow-Density Decoupling
- **Decoupled Fluid Density vs. Sparse Arrowheads (`mcm_3d_scene_kit.py`)**: Added `add_fluid_stream_bundle()` (multi-strand alpha-tapered flow fields + translucent 3D stream-ribbon sheets), `add_vortex_bundle()` (braided 4-strand helical vortex tubes), and `add_convective_eddy_bundle()` (nested concentric 3D thermal circulation loops) backed by deepened zero-neon CFD colormaps (`mcm_aero_speed`, `mcm_convect_div`, `mcm_thermal_matte`). Produces lush 20–36 strand continuous fluid motion while keeping directional 3D cones sparse and strictly de-overlapped (`arrowhead_overlaps = 0`, `callout_crossings = 0`, `neon_pct = 0.0%`, verified on `ex_21` and `ex_22`).

### v9.4 Implicit Anti-Overlap Arrow, Anti-Border-Jam & Clean Pointer Constraints
- **3D Horizontal-First Monotonic Non-Crossing Pointer Solver & Arrowhead De-Overlapping (`mcm_3d_scene_kit.py`)**: Automatically projects 3D meshes and force vectors before save, assigns callouts strictly to the same outer side, applies L2-optimal monotonic vertical separation for short pure-horizontal hairlines (`callout_crossings = 0`, max angle `<= 4.5°`), and defers/filters 3D flow-trajectory cones against projected screen distance (`min_arrow_sep = 0.048`, `arrowhead_overlaps = 0`).
- **2D Auto-Port-Spread, Border Kiss-Padding & Four New Auditor Gates (`mcm_svg_kit.py` + `render_and_audit_figure.py`)**: Replaces bloated markers with sleek tapered arrowheads (`1.8 px` border kiss pullback), automatically spreads duplicate ports (`±14/±26 px`), widens workflow/hub shafts (`>= 26 px`), and permanently enforces `jammed_short_arrow`, `arrow_overlap`, `arrow_grazes_border`, and `leader_crossing` in `audit_svg_static()` (`11/11` showcase SVGs pass).

### v9.3 True 3D Physical Cutaways, Motion-Field Scenes & Clear 2D-vs-3D Routing
- **Clean Flat-2D Workflows vs. True 3D Physical Scenes**: Clarifies routing unambiguously across all docs—standard methodology flowcharts stay clean **flat 2D** in `scripts/mcm_svg_kit.py` using role-matched semantic geometry and calm frameless side notes (never forcing artificial 3D onto routine workflows), reserving `build_isometric_layered_architecture()` strictly for multi-layer physical or cyber-physical spatial systems.
- **True Shaded 3D Physical Modeling & Flow-Field Toolkit (`scripts/mcm_3d_scene_kit.py`)**: Adds `Scene3DBuilder` with directional `LightSource` shading, axisymmetric revolved bodies (`add_revolved_body()`), finite-wall 90-degree cutaway vessels (`add_cutaway_cylinder()`), 3D swept airfoils/fins (`add_swept_airfoil()`, `add_vertical_fin()`), interior 3D scalar field slices (`add_3d_field_slice()`), directional 3D flow/convection curves (`add_motion_streamline()`), helical vortices (`add_helical_vortex()`), 6-DOF force vectors (`add_force_vector()`), suspended particulates (`add_3d_particles()`), and bare frameless annotations (`add_frameless_callout()`).
- **New v9.3 3D Physical Showcase Examples (`examples/ex_21`–`ex_22`)**: Adds 600-DPI color and grayscale verified reference scenes `examples/ex_21_3d_aircraft_airflow.png` (`build_3d_aircraft_aerodynamics_scene()`: 3D aircraft body + airflow trajectories + helical wingtip vortices + 6-DOF force vectors) and `examples/ex_22_3d_furnace_cutaway_motion.png` (`build_3d_furnace_cutaway_motion_scene()`: 3D quarter-cutaway thermal furnace + interior temperature slice + 3D convective loops and plume motion).

### v9.2 Visual Craft, Anti-Monotony & Purposeful 3D Upgrades
- **Break Flowchart Box Monotony (Semantic Geometric Diversity)**: Bans uniform all-rectangle flowcharts in Track B; matches `mcm_svg_kit.py` primitives strictly to semantic role (ellipses/stadiums, diamonds, hexagons, parallelograms, flat-matte cylinders, circular/radial hubs, interlocking chevrons) and enforces structural variety across adjacent schematics (radial hub, isometric 3D stack, causal loop, mixed-primitive workflow).
- **Purposeful 3D Visualization & 3D Segmented Layering**: Replaces timid blanket 2D preference with a constructive 3D criterion—using true quantitative 3D (`plot_3d_surface_with_contours()`, `plot_3d_segmented_layers()`, `plot_3d_pareto_with_projections()`) and flat-matte 2.5D isometric stacks (`add_iso_slab()`, `add_iso_prism()`, `build_isometric_layered_architecture()`) whenever a 3rd dimension is substantive, while still banning decorative fake-3D extrusion of 1D/2D bars, pies, or tables.
- **Calm Frameless Side Annotations & Color Restraint**: Defaults explanatory side notes and parameter callouts to bare frameless text on open canvas (`add_callout_note()` in SVG; `place_callout_clear(..., framed=False)` / `add_frameless_note()` in Matplotlib) with `0.85–1.0 px` muted-gray leaders; bans sudden bright-red callout boxes or borders on prose, reserving muted terracotta/rust ink strictly for a single critical mathematical threshold, bifurcation, or tipping point.
- **New v9.2 Visual Showcase Examples (`examples/ex_17`–`ex_20`)**: Refreshed all six Track A–F workflows (`ex_01`, `ex_03`, `ex_05`, `ex_06`, `ex_14`, `ex_15`) with role-matched semantic primitives and added four verified 600-DPI color + grayscale showcase bundles (`ex_17_isometric_3d_layers`, `ex_18_3d_surface_contour`, `ex_19_3d_segmented_slices`, `ex_20_multishape_semantic_flow`) demonstrating 2.5D isometric 3D segmentation, quantitative 3D surfaces with floor contours, 3D segmented multi-layer strata, and an 8-primitive semantic workflow under calm frameless styling.

### v9.1 New Deterministic Gates (Closing Batch 3B Root Causes)
- **Code-to-Equation Numerical Spot-Check**: Stage 7 evaluates printed LaTeX equations directly against executed solver outputs and verifies parameter vectors/matrices, regime flags, and MC sampling bounds verbatim.
- **Signed Physical Monotonicity & Inverse-Scale Sanity**: `active_parameter_tests` requires `expected_sign` (`"+" | "-"`); normalized `z in [0,1]` states are inverse-mapped to real-world units across all reported scenarios.
- **Cross-Sweep Solver Parity & Independent Simulators**: OAT/MC loops match main-solver `dt`, CFL `< 1`, `t_max`, and `>= 95%` completion; validation simulators prohibit topology/policy-ID branches.
- **Verified Switch Boundaries & Conserved-Domain Accounting**: Crossover rules require empirical `P(challenger_wins | claimed_region) > 50%`, baseline-simplex slices, Rank #1 vs. top-challenger plots, and continuation costs across variable-length designs.
- **Zero Meta-Pipeline Leakage, Pre-Contest Month & Sub-25 Cap**: Tier-1 enforcement of 100% in-character contest voice, `--contest-month` cutoff, `--max-main-pages` limit, clean OMML diacritics/titles/algorithms, and rendered PDF tag-wrap/float-only detectors.

## Quick Start Commands

```bash
# 1. Validate Stages 1-4 structured artifacts, signed KPIs, AST tautologies, and pre-contest temporal bounds
python scripts/validate_stage_artifacts.py <project_dir> --strict-all --contest-year <YYYY> --contest-month <1-12>

# 2. Plan & curate authentic Track B schematic references (auto | human mode)
python scripts/scifigure_bridge.py --workdir <project_dir> --fig-stem fig1_workflow \
  --title "System Modeling Architecture" --track A --mode auto --stage plan \
  --logic "Inputs -> Core Model -> Validation"

# 3. Render & audit any SVG or PNG figure at 600 DPI (color + grayscale twin)
python scripts/render_and_audit_figure.py figures/editable/fig1.svg figures/final/fig1.png --print-cm 15.8

# 4. One-click build: validate -> macro sync -> SVG/PNG audit -> pdflatex (x2) -> contact sheet -> full audit -> OMML .docx
python scripts/build_mcm_paper.py --workdir <project_dir> --tex paper.tex --track A \
  --template mcmthesis --figure-mode auto --results results.json \
  --max-main-pages 25 --contest-month <1-12> --expect-memo

# 5. Audit skill purity (zero CJK, zero leaked years/paths, doc-length caps, API integrity)
python scripts/audit_skill_purity.py .
```

## Directory Structure

- `SKILL.md`: Compact entry specification and routing contract.
- `references/`: Modular architecture, typography, language/anti-AI-slop, figure-craft, pre-writing Stages 1–4, review gates, track guides (`tracks/track-a` through `track-f`), empirical `observation-notes.md`, and `validation-record.md`.
- `templates/`: Official `mcm_paper_mcmthesis.tex` (primary) and `mcm_paper.tex` (offline fallback).
- `scripts/`: Complete Python 3.9+ automation toolchain (`validate_stage_artifacts.py`, `sync_results_to_latex.py`, `mcm_mpl_kit.py`, `mcm_3d_scene_kit.py`, `mcm_svg_kit.py`, `scifigure_bridge.py`, `export_editable_bundle.py`, `render_and_audit_figure.py`, `latex_to_omml.py`, `export_docx_draft.py`, `audit_mcm_paper.py`, `build_mcm_paper.py`, `audit_skill_purity.py`).

## License

MIT License. See [LICENSE](LICENSE).
