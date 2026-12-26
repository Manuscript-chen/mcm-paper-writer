# Stage 5 Figure Craft, Dual-Track Tooling, Remediation & One-Click Build

Load this module during **Stage 5** alongside [global-figure-rules.md](./global-figure-rules.md) and [global-visual-sourcing-and-maps.md](./global-visual-sourcing-and-maps.md).

## 1. Track A: Quantitative Data Plots (`results.json` -> Publication Bundle)

1. **Chart-Type Routing (12 Analytical Families)**: Map each modeling claim directly from `results.json` to its analytical family (clustering/reduction, comparison/ranking, composite evaluation, distribution/uncertainty, multi-panel report, network/flow, optimization/decision, prediction/evaluation, relationship/correlation, sensitivity/robustness, spatial/geographic, trend/time-series). Preserve exact numerical fidelity and exclude negative chart constraints (e.g., avoid 3D pies or cluttered radar charts).
2. **Unified Export, Ensemble Parity & Anti-Crowding Order**: Configure Matplotlib via `apply_mcm_style()` (`>= 5.2 in` normal canvas, `svg.fonttype = 'none'`). Whenever plotting trajectories alongside multi-replicate summary tables, plot ensemble means with shaded `95% CI` ribbons (never a single realization `rep == 0`) and verify terminal points match table columns verbatim. Resolve crowding strictly in order (shorten/tidy axis labels -> `place_callout_clear()` / `label_bars_clear()` -> move legend clear of plotted curves -> local zoom inset -> split into independent figures), apply `hatch_negative_cells()` plus line/marker double encoding for grayscale clarity, and export via `save_mcm_figure()` (600-DPI color/gray PNG, live-text `.svg` `>= 7.0 pt`, `pic=0` native `.pptx` preserving `QuadMesh`/`AxesImage` heatmaps).
3. **Multi-Panel Grid Splitting (`figure-grid-split` Protocol)**: When separating composite `(a)-(d)` grids into standalone figures for slides or single-column reuse: (a) inspect layout and composite RGBA transparency onto solid white first; (b) detect white seams within `+-6%` of equal partitions; (c) if cross-panel annotations overlap seams, crop with overlap padding and mask encroaching fragments cleanly to white; (d) split sibling `.svg` by updating `viewBox` ratios without redrawing; (e) write `<stem>_a.png` into `figures/single/` without overwriting originals and inspect every edge at 100% zoom.
4. **Offline Pure-Stdlib Vector Fallback**: When third-party plotting libraries cannot be installed in a restricted runtime, parse tabular inputs with `zipfile` + `xml.etree.ElementTree`, run numerical routines with Python `math`, and emit self-contained SVG or minimal PDF vector streams (`m/l/S` paths, `re f` bars, absolute `Tm` text positioning, exact `/Length` headers) verified directly by `pdflatex`.

## 2. Track B: Schematics, SciFigureStudio Alignment & Live MCP Co-Editing

1. **SciFigureStudio `mcm` Style Profile Alignment**: Align every schematic with SciFigureStudio `app/style_profiles/mcm.json` via `load_mcm_style_profile()`:
   - **Typography**: `Times New Roman` (headings & math), `Arial` (body/annotations), Sentence case, zero top title banners duplicating LaTeX captions.
   - **Palette & Aspect**: Primary `#1e3a5f`, Secondary `#2f6f7e`, Accent `#c05621`, Neutral `#475569`, Background tint `#f8fafc` (`76%` white/neutral, `16%` primary+secondary, `8%` accent; `neon_pct <= 1.5%`); preferred aspect `1.45:1 ~ 1.80:1`.
   - **Density Floor**: `<= 14` words/box, `>= 24%` whitespace, `<= 6` bordered boxes, `<= 1` container border layer, crisp `3–5 px` radii, muted charcoal text (`#2B3036`–`#3E3E3E`).
2. **Authentic Reference Sourcing, `ref_provenance.json` & Bridge Workflow (`scripts/scifigure_bridge.py`)**:
   - **Zero Synthetic Reference Stubs**: Explicitly **forbid synthetic 2 KB wireframe stubs** inside `drafts/refs/`. Every structural and visual reference staged before drawing MUST come from either (a) real read-only `SciFigureStudio` publication, icon, and specimen catalogs (`Bioicons`, `specimens`, `Lucide`, `CC0`, and curated visual exemplars when `--studio-dir` or `SCIFIGURE_STUDIO_DIR` is set), or (b) verified external scholarly imagery downloaded with open licensing. Record every staged reference's origin, catalog path or URL, license, and SHA-256 hash inside `drafts/refs/ref_provenance.json`.
   - `plan_schematic_candidates()`: Builds `3` distinct structural candidates (`S1–S3`), `>= 4` authentic visual/icon candidates (`V1–V6` curated read-only from `SciFigureStudio` catalogs or verified external scholarly imagery, logged to `ref_provenance.json`), and Doc 3 logic/spatial mapping data.
   - `export_studio_canvas_spec()`: Writes `drafts/studio_specs/<stem>.studio.json` matching `sci-figure-studio-scene-v1` plus a replayable `mcpOps` list.
   - `prepare_human_selection_pack()` (`--mode human --stage plan`): Writes Docs `01/02/03`, authentic candidate previews + `ref_provenance.json`, studio spec, and reply template, then exits with `AWAITING_USER_SELECTION` (**Hard Stop**). Running `--stage finalize` before user approval in `drafts/refs/user_selection.md` exits non-zero (`BLOCKED_UNAPPROVED`).
   - `auto_select_and_lock()` (`--mode auto`): Writes Docs `01/02/03`, `ref_provenance.json`, and studio spec, scores candidates deterministically against `mcm` density limits, locks `drafts/refs/user_selection.md` (`"mode": "auto"`, `"authorization": "unattended"`), and advances to synthesis and verification.
   - `verify_and_register_figure()`: Runs `render_and_audit_figure.py` (600-DPI color/gray PNG + DOM/pixel gates) and upserts the figure into `figure_manifest.json` only after both color and grayscale twins pass Judge-Eye inspection.
3. **Live MCP Co-Editing (Optional Desktop Studio)**: When SciFigureStudio is open locally, call `canvas_inspect` to read live element bboxes, human locks, and collision diagnostics, then apply batched atomic edits (`move`, `place_near`, `resize`, `edit_text`, `add_shape`, `add_connector`, `align_distribute`, `swap_asset`, `restyle`, `rollback`) via `canvas_apply_ops` without overwriting human-locked elements.

## 3. Images as 2D Text, Visual Self-Checks & Human-Craft Assembly

1. **Direction-Free Logic & 4-Column Mapping (Doc 3)**: List entities and `Source -> Action/Payload -> Target` chains free of paper-direction words (`top/bottom/left/right`), then map every dependency in a 4-column Markdown table (`Text Logic Relation | Relation Type | Spatial Layout & Connector | Rationale`). Split multi-clause nodes into `2–4` chained steps or move prose back to text.
2. **Mandatory Judge-Eye Visual Inspection of BOTH Color PNG & Grayscale Twin (`drafts/visual_audit_log.md`)**: Before registering any figure in `figure_manifest.json` or promoting it to `figures/final/`, inspect **both `<fig>.png` (color) AND `<fig>_gray.png` (grayscale twin)** at 100% and 200% zoom, logging every defect found and fixed:
   - **Five Zero-Tolerance Judge-Eye Visual Gates**:
     1. **Zero legend-over-curve or legend-over-bar occlusion**: Place legends strictly in clear whitespace or dedicated outside bands; never let a legend box graze curves, CI ribbons, error bars, or bar tops.
     2. **Zero grouped-bar label grazing**: Every bar-top numeric label must clear adjacent bars, error caps, and panel borders cleanly (rotate, stagger, raise y-limits, or use `label_bars_clear()`).
     3. **Zero heatmap or text-over-spine clipping**: Keep colorbar ticks, matrix cell numbers, axis labels, and callouts strictly inside axis spines and canvas margins.
     4. **Zero 3-arrow rim pileups**: Never terminate or launch three or more arrows at one shared node edge point; distribute ports across distinct anchors or outer corridors.
     5. **Clean grayscale tonal separation**: Confirm in `<fig>_gray.png` that adjacent series, grouped bars, heatmap cells, and CI bands stay legible through luminance contrast plus line/marker/hatching double encoding (`hatch_negative_cells()`).
   - **25% Thumbnail & Subtraction Pass**: Verify flat academic restraint; delete redundant borders, fills, icons, and badges.
   - **Type-Aware Cover-Text Check & Blind Reverse Readback**: Mask text to verify domain or hierarchy clarity; translate finished figure back into direction-free text and verify against Doc 3 (`flow_backtrack = 0`).
   - **Human-Craft Floor**: Single-silhouette contours for curved hero parts, `35–85 px` crisp tokens (`add_scene_field()`, `add_actor_token()`, `add_data_stack()`, `add_curved_arrow()`), `>= 60%` visual weight grounded in photos/maps/normal-canvas plots, underlay wire nets, outer-corridor feedback routing, and `200%` micro-zoom inspection of `2–3` hero crops.
   - **Visual Consistency & Diversity**: Lock 2D geometry, unified icon/stroke/type tiers, grayscale contrast, and 3D boundaries (prefer 2D contours/facets; compare `2–3` angles with base contours if 3D is essential). Vary adjacent sections across skeleton, primitives, connector topology, containment mode, and density.

## 4. Six-Question Defect Remediation Loop (Fix Generator, Never Relax Gates)

Whenever `render_and_audit_figure.py`, `audit_mcm_paper.py`, or visual inspection reports a defect, follow this strict sequence:
1. **Snapshot First**: Copy the affected generator script and spec into a timestamped backup under `drafts/backups/` before editing. Never hand-edit raster PNGs in `figures/final/` and never loosen gate thresholds.
2. **Six-Question Root-Cause Attribution** (in order): (Q1) Is the rule stated in references? (Q2) Does an automated checker exist? (Q3) Does the checker cover this failure variant (test positive/negative pairs)? (Q4) Is the checker wired into `build_mcm_paper.py`? (Q5) Does an outdated example propagate the bug? (Q6) Did a skip-if-exists cache block regeneration?
3. **Five Root-Cause Buckets & Surgical Fix**:
   - `A` (Missing checker) -> add deterministic check; `B` (Narrow coverage) -> widen pattern & test boundaries; `C` (Unwired) -> connect into pipeline;
   - `D` (Visual defect) -> edit generator script (`shorten text -> wrap -> move legend -> consolidate callout box -> expand axis margin -> split into two figures`), delete stale PNG/SVG, re-render;
   - `E` (Contract mismatch: naming, font floor, editable bundle, manifest) -> synchronize manifest, filenames, and LaTeX `\includegraphics` references globally.
4. **Four-Part Verification Gate**: Re-run (1) `render_and_audit_figure.py` (`exit 0`), (2) SVG live-text font floor (`>= 7.0 pt`), (3) visual PNG inspection (color + grayscale), and (4) bidirectional manifest vs. disk reconciliation.

## 5. Track Cadence, Editable Delivery & One-Click Build (`scripts/build_mcm_paper.py`)

- **Track Visual Cadence (Tracks A–F)**: Sec 1.1 (`0–1` real photo/map); Sec 1.4 (`build_track_a_workflow()`–`build_track_f_workflow()` SVG); Sec 2.3/2.4 (`1` schematic/EDA/GIS proof); Sec 3 (`4–8` figures, `<= 2` pages between visuals); Sec 4 (`1–2` sensitivity figures).
- **Native Editable Bundles (`figure_manifest.json`)**: Schematics -> `export_diagram_bundle()` (`.svg`, `pic=0` `.pptx`, `.drawio`); Plots -> `save_mcm_figure()` (`.svg`, `pic=0` `.pptx`, `.py`, data); Maps/Photos -> unannotated raster basemap (`<= 1` `<p:pic>`) + `>= 6` native overlays.
- **One-Click Build, Injection & Gate Runner**:
  ```bash
  python scripts/build_mcm_paper.py --workdir <dir> --tex paper.tex --track <A-F> \
    [--template article|mcmthesis] [--figure-mode auto|human] [--results results.json] [--expect-memo]
  ```
  `build_paper_pipeline()` executes seven deterministic stages and writes `artifacts/build_report.json`: (1) stage artifact validation (`verified_refs.json`, `results.json`), (2) `results_macros.tex` macro synchronization, (3) `figure_manifest.json` + `render_and_audit_figure.py` audit across all registered figures (with human approval guard when `--figure-mode human`), (4) `sync_figure_includes()` dangling-path check against `figures/final/`, (5) `compile_latex_twice()` (`pdflatex -interaction=nonstopmode` twice + `.log` fatal/`Overfull \hbox` check), (6) `render_contact_sheet()` (`paper_contact.png` page grid), and (7) `audit_mcm_paper.py` full paper & PDF gate. Finish with a final grayscale and standalone Figure 1-to-last walkthrough logged in `drafts/visual_audit_log.md`.
