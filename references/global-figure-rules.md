# Global Figure Rules: Grammar, Routing & 4-Step Protocol

> **Core (`<= 4,000` chars)**. Load [Craft](./figure-craft-and-delivery.md) & [Maps](./global-visual-sourcing-and-maps.md) on demand.

## 1. Positive Visual Grammar (Always-On)

### 1.1 Containment, Flat-2D Workflows & Frameless Notes
- **Five Modes & Limit**: Pick one: (1) H/V rules; (2) whitespace (`1/2–1/3` intra/inter); (3) `0.5–0.75 pt` gray dividers + `2–4 px` strips; (4) panels (`A`, `B`, `C`); (5) leader zoom. **Limit**: `<= 1` stroked container; zero inner plate borders.
- **Flat-2D Multi-Shape Workflows (Track B)**: Keep methodology flowcharts clean **flat 2D** in `mcm_svg_kit.py`—never force artificial 3D onto workflows, and ban all-rectangle grids. Match shapes to role: `add_ellipse()`/`add_stadium()` (inputs/states/outputs), `add_diamond()` (gates), `add_hexagon()` (solvers), `add_parallelogram()` (data), `add_cylinder_3d()` (datasets/reservoirs), `add_circle()`/`add_ring_hub()` (feedback/actors), `add_chevron_stage()` (stages). Reserve `build_isometric_layered_architecture()` strictly for multi-layer physical/cyber-physical spatial systems. Vary adjacent topologies.
- **Frameless Notes & Restraint**: Keep notes bare (`add_callout_note()`, `add_frameless_callout()`, `place_callout_clear(..., framed=False)`, `add_frameless_note()`) with `0.85–1.0 px` gray leaders—never box prose. Use a calm `2–3` tone palette; never pop bright-red boxes/borders (reserve muted terracotta/rust for one critical threshold/tipping point).

### 1.2 True 3D Scenes/Plots, Micro-Ruler & 200% Zoom
1. **3D Physical Scenes & Quantitative 3D vs. Decorative Ban**: For 3D objects, engineering cutaways, or motion/flow fields (aircraft airflow/vortices, furnace convection), render shaded 3D via `mcm_3d_scene_kit.py` (`Scene3DBuilder`: `add_revolved_body()`, `add_cutaway_cylinder()`, `add_swept_airfoil()`, `add_3d_field_slice()`, `add_motion_streamline()`, `add_helical_vortex()`, `add_force_vector()`). For quantitative 3D (`z = f(x, y)`, 3-objective Pareto, depth/strata), use `mcm_mpl_kit.py` (`plot_3d_surface_with_contours()`, `plot_3d_segmented_layers()`, `plot_3d_pareto_with_projections()`). Ban fake-3D pies or extruded 2D bars.
2. **Micro-Ruler & Four-Track Media** (`89/154/183 mm`): `<= 3` type tiers (`>= 6 pt`, MCM `>= 7.5 pt`, ticks `>= 5 pt`), `3` stroke tiers (`>= 0.25 pt`), Regular weight (bold panel letters only), `#FFFFFF/#F5F7FA` modules. Ground visuals in (1) 3D/GIS coords, (2) single-family icons, (3) 3-layer sections, (4) `< 25 mm` badges.
3. **Macro-First & 200% Zoom**: Build macro layout first, refine hero regions, crop `2–3` regions at `>= 200%` for depth/icons/grazes vs. journal refs, then apply `1` surgical fix.

## 2. Dual-Track Routing & 4-Step Protocol (`auto | human`)

- **Track A (Plots & 3D Scenes)**: `results.json` -> `mcm_mpl_kit.py` (`save_mcm_figure()`, 12 families, DPI/font/contrast, grid split, stdlib fallback) + `mcm_3d_scene_kit.py` (3D bodies/cutaways/flow fields).
- **Track B (Flat-2D Schematics)**: SciFigureStudio (`mcm` + `scifigure_bridge.py` + MCP `canvas_inspect`/`canvas_apply_ops`) + `mcm_svg_kit.py` (`export_diagram_bundle()`). Fix generator—never relax gates.
- **4-Step Protocol**: (1) **Plan** (`stage="plan"`): `1–3` frameworks + `2–3` refs; write Docs `01`/`03` (4-col logic, 3-tier hierarchy) + `drafts/studio_specs/<stem>.studio.json`. (2) **Retrieve** (`stage="retrieve"`): `>= 4` SciFigureStudio/open assets/panel + `ref_provenance.json`; write Doc `02`. (3) **Select**: `human` shows Docs `01–03` + template & **HARD STOPS** (`AWAITING_USER_SELECTION`) until `drafts/refs/user_selection.md` locks; `auto` locks `"mode": "auto"`, exports, passes `render_and_audit_figure.py`, runs `build_mcm_paper.py`. (4) **Deliver**: `figures/final/`, `figures/editable/` (`.svg`, `pic=0` `.pptx`, `.drawio`), `drafts/`; log `figure_manifest.json`, pass `audit_mcm_paper.py`.
