# Global Figure Rules: Grammar, Routing & 4-Step Protocol

> **Core (`<= 4,000` chars)**. Load [Craft](./figure-craft-and-delivery.md) (Stage 5 craft/remediation/build) & [Maps](./global-visual-sourcing-and-maps.md) on demand.

## 1. Positive Visual Grammar (Always-On)

### 1.1 Containment, Semantic Shapes & Frameless Notes
- **Five Modes & Limit**: Pick one: (1) H/V rules; (2) whitespace grouping (intra `1/2–1/3` inter); (3) `0.5–0.75 pt` gray dividers + `2–4 px` edge strips; (4) panels (`A`, `B`, `C`); (5) local zoom via leaders. **Limit**: `<= 1` stroked container layer; plates carry zero inner borders.
- **Zero Box Monotony (Track B)**: Ban uniform all-rectangle flowcharts. Match `mcm_svg_kit.py` shapes to role: `add_ellipse()`/`add_stadium()` (triggers/inputs/states/deliverables), `add_diamond()` (gates/switches), `add_hexagon()` (solvers/operators), `add_parallelogram()` (data streams), `add_cylinder_3d()` (matte datasets/reservoirs), `add_circle()`/`add_ring_hub()` (feedback/actors), `add_chevron_stage()` (stage headers). Vary adjacent schematics (radial hub, isometric 3D stack, causal loop, mixed-primitive flow; never two rectangle grids back to back).
- **Frameless Notes & Restraint**: Keep side notes bare on open canvas (`add_callout_note()`; `place_callout_clear(..., framed=False)` / `add_frameless_note()`) with `0.85–1.0 px` gray leaders—never box prose. Hold a calm `2–3` tone desaturated palette; never pop bright-red boxes/borders onto text (reserve muted terracotta/rust strictly for one critical threshold, bifurcation, or tipping point).

### 1.2 Purposeful 3D, Micro-Ruler & 200% Zoom
1. **Purposeful 3D vs. Decorative Ban**: Use true 3D when a 3rd dimension is substantive (`z = f(x, y)` surfaces, 3-objective Pareto, topography/depth, multi-layer segmentation, coupled strata): Track A (`plot_3d_surface_with_contours()`, `plot_3d_segmented_layers()`, `plot_3d_pareto_with_projections()`); Track B flat-matte 2.5D stacks (`add_iso_slab()`, `add_iso_prism()`, `build_isometric_layered_architecture()`). Ban decorative fake-3D bars, pies, or tables.
2. **Micro-Ruler & Four-Track Media** (`89/154/183 mm`): `<= 3` type tiers (`>= 6 pt`, MCM `>= 7.5 pt`, ticks `>= 5 pt`), `3` stroke tiers (`>= 0.25 pt`), Regular weight (bold panel letters only), neutral `#FFFFFF/#F5F7FA` modules. Ground visuals in (1) real 3D/spatial coords & GIS maps, (2) single-family icon/bio assets (verify visual identity), (3) three-layer cross-sections, (4) `< 25 mm` badges.
3. **Macro-First & 200% Zoom**: Build macro layout/plots first, refine hero regions, crop `2–3` regions at `>= 200%` for depth/icons/grazes, critique vs. journal originals, then run `1` surgical fix.

## 2. Dual-Track Routing & 4-Step Protocol (`auto | human`)

- **Track A (Plots)**: `results.json` -> `mcm_mpl_kit.py` (`save_mcm_figure()`), 12-family routing, DPI/font/contrast gates, grid split, stdlib fallback.
- **Track B (Schematics)**: SciFigureStudio (`mcm` pack + `scifigure_bridge.py` + MCP `canvas_inspect`/`canvas_apply_ops`) + `mcm_svg_kit.py` (`export_diagram_bundle()`). Fix generator on failure—never relax gates.
- **4-Step Protocol**: (1) **Plan** (`stage="plan"`): `1–3` frameworks + `2–3` scholarly refs; write Docs `01`/`03` (4-col logic table, 3-tier hierarchy) + `drafts/studio_specs/<stem>.studio.json`. (2) **Retrieve** (`stage="retrieve"`): `>= 4` SciFigureStudio/open assets/panel + `ref_provenance.json`; write Doc `02`. (3) **Select**: `human` presents Docs `01–03` + reply template and **HARD STOPS** (`AWAITING_USER_SELECTION`) until locked in `drafts/refs/user_selection.md`; `auto` locks `"mode": "auto"`, exports bundles, passes `render_and_audit_figure.py`, runs `build_mcm_paper.py`. (4) **Deliver**: separate `figures/final/`, `figures/editable/` (`.svg`, `pic=0` `.pptx`, `.drawio`), `drafts/`; register in `figure_manifest.json`, pass `audit_mcm_paper.py`.
