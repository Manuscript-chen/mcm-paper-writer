# Global Figure Rules: Positive Grammar, Dual-Track Routing & 4-Step Protocol

> **Core (`<= 4,000` chars)**. Load [Craft](./figure-craft-and-delivery.md) (Stage 5 craft, remediation, build) & [Maps](./global-visual-sourcing-and-maps.md) (photos/maps) on demand.

## 1. Positive Visual Grammar (Always-On)

### 1.1 Five Containment Modes & Hard Limit
Match logic to **one** mode: (1) H/V order or thin rules; (2) frameless whitespace grouping (intra-group `1/2–1/3` of inter-group); (3) `0.5–0.75 pt` gray dividers + `2–4 px` edge strips; (4) companion panels (`A`, `B`, `C`); (5) external local zoom via thin leaders. **Hard Limit**: `<= 1` stroked container layer; plates carry zero inner borders.

### 1.2 Micro-Scale Craft, Four-Track Media & 200% Zoom Audit
1. **Print & Micro-Ruler** (`89/154/183 mm`): lock `<= 3` type tiers (`>= 6 pt`, MCM `>= 7.5 pt`, ticks `>= 5 pt`), `3` stroke tiers (`>= 0.25 pt`), unified tone; draw fine vectors as paths.
2. **Four-Track Media + Identity Check**: (1) real 3D/spatial coords & GIS maps; (2) single-family bio/icon assets (verify visual identity, not filename); (3) **three-layer anatomy** for mechanistic cross-sections (boundary + sub-compartments + active interface); (4) simplified `< 25 mm` badges (externalize detail via Modes 4–5).
3. **Macro-First & 200% Zoom Audit**: build macro layout/plots first, refine hero regions in batches, crop `2–3` regions at `>= 200%` for depth/icons/grazes, then run `1` surgical fix pass.

### 1.3 Six Core Positive Principles
1. Single visual anchor & concrete artifacts (zero dummy wireframes). 2. Achromatic ink-first canvas (bare text on white, neutral `#FFFFFF/#F5F7FA` modules, `2–3` high-contrast semantic inks only on data/flows — zero pastel UI cards). 3. Credible continuous data textures. 4. Unified style & Regular type (bold panel letters only). 5. Whitespace as grouping. 6. Human-eye critique against real top-journal originals before mechanical green lights.

## 2. Dual-Track Visual Routing

- **Track A (Data Plots)**: Plot from `results.json` via `mcm_mpl_kit.py` (`save_mcm_figure()`), ModelViz routing, DPI/font/contrast gates, grid splitting, and offline stdlib fallback.
- **Track B (Schematics)**: Route via SciFigureStudio (`mcm` pack + `scifigure_bridge.py` + live MCP `canvas_inspect`/`canvas_apply_ops`) and `mcm_svg_kit.py` (`export_diagram_bundle()`). On failure, run the 6-question remediation loop and fix the generator script—never relax gates.

## 3. SciFigureStudio 4-Step Protocol & Dual-Mode Switch

1. **Plan (`stage="plan"`)**: Propose `1–3` frameworks + `2–3` scholarly images (SHA-256 vs. `examples/`) in `drafts/refs/<stem>/structure/`; write `drafts/01_structure_reference_gallery.md`, `drafts/03_figure_logic_and_spatial_plan.md` (pure logic, 4-col table, 3-tier hierarchy), and `drafts/studio_specs/<stem>.studio.json`.
2. **Retrieve (`stage="retrieve"`)**: Query SciFigureStudio libraries (Bioicons, specimens, Lucide, CC0, basemaps) per panel (`>= 4` items in `drafts/refs/<stem>/visual/`); write `drafts/02_visual_reference_gallery.md`.
3. **Dual-Mode Switch (`figure_mode = auto | human`)**:
   - **`human`**: Present Docs 1–3 + reply template (`Fig 1: S2+V1, approved`) + studio spec and **HARD STOP** (`AWAITING_USER_SELECTION`) for user pick or MCP edits; lock JSON (`"mode": "human"`) in `drafts/refs/user_selection.md`, then build.
   - **`auto`**: Generate Docs 1–3 + studio spec, lock deterministic rationale (`"mode": "auto"`, `"authorization": "unattended"`) in `drafts/refs/user_selection.md`, export bundles, pass `render_and_audit_figure.py`, and run `build_mcm_paper.py`.
4. **Delivery**: Separate `figures/final/`, `figures/editable/` (`.svg`, `pic=0` `.pptx`, `.drawio`), and `drafts/`; register in `figure_manifest.json` and pass `audit_mcm_paper.py`.
