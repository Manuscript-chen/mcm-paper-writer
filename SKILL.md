---
name: mcm-paper-writer
description: >-
  Year-agnostic Outstanding-level English MCM/ICM workflow (A–F,
  通用美赛O奖全流程自动化建模、求解、双轨配图与LaTeX成稿技能): verified refs, DAG analysis,
  modeling, Dual-Track visuals, mcmthesis + OMML Word, Stage 7 audit.
---

# MCM/ICM Pipeline

## Index

- **Global**: [Stages 1–4](./references/pipeline-stages-1-to-4.md) | [Arch](./references/global-paper-architecture.md) | [Style](./references/global-language-and-style.md) | [LaTeX](./references/global-latex-typography.md) | [Figs](./references/global-figure-rules.md) | [Craft](./references/figure-craft-and-delivery.md) | [Maps](./references/global-visual-sourcing-and-maps.md) | [Tables](./references/global-table-rules.md) | [Review](./references/global-review-gates.md) | [Notes](./references/observation-notes.md) | [Log](./references/validation-record.md)
- **Sections**: [0](./references/sections/00-summary-sheet-and-toc.md) | [1](./references/sections/01-introduction-and-workflow.md) | [2](./references/sections/02-assumptions-notations-data.md) | [3](./references/sections/03-core-modeling-and-results.md) | [4](./references/sections/04-sensitivity-evaluation-conclusion.md) | [5](./references/sections/05-memo-references-ai-report.md)
- **Tracks**: [A](./references/tracks/track-a-continuous-physics.md) | [B](./references/tracks/track-b-discrete-optimization.md) | [C](./references/tracks/track-c-data-insights.md) | [D](./references/tracks/track-d-network-operations.md) | [E](./references/tracks/track-e-sustainability.md) | [F](./references/tracks/track-f-policy.md)
- **Templates**: [mcmthesis](./templates/mcm_paper_mcmthesis.tex) (primary) | [article](./templates/mcm_paper.tex) (fallback)
- **Scripts**: [validate](./scripts/validate_stage_artifacts.py) | [sync](./scripts/sync_results_to_latex.py) | [studio](./scripts/scifigure_bridge.py) | [build](./scripts/build_mcm_paper.py) | [docx](./scripts/export_docx_draft.py) | [mpl](./scripts/mcm_mpl_kit.py) | [3d-scene](./scripts/mcm_3d_scene_kit.py) | [maps](./scripts/mcm_media_and_map_kit.py) | [svg](./scripts/mcm_svg_kit.py) | [bundle](./scripts/export_editable_bundle.py) | [fig-audit](./scripts/render_and_audit_figure.py) | [paper-audit](./scripts/audit_mcm_paper.py) | [purity](./scripts/audit_skill_purity.py)

## Six Habits

1. **Align**: Lock track, `contest_year`/`contest_month`, `max_main_pages`, `figure_mode` (`human`|`auto`), `mcmthesis`, data scope.
2. **Evidence**: Anchor claims in `results.json` or `verified_refs.json`; zero filler.
3. **Grammar**: Draw only where prose/tables fall short; flat-2D multi-shape workflows, shaded 3D physical cutaways/flow fields & 3D data, frameless notes (`Figs`).
4. **Logic**: Direction-free logic, 4-col map, 3-tier hierarchy; verify via blind readback.
5. **Critique**: Zoom-check color+gray figures, run Stage 7; cut prose before shrinking type.
6. **Honesty**: Zero fake data, post-dated cites, or stubs; log `ref_provenance.json`; stop in `human` mode.

## 7-Stage Workflow

Dirs: `artifacts/`, `code/`, `figures/{final,editable}/`, `drafts/` (`01..03`, `studio_specs/`, `refs/`, `visual_audit_log.md`).

### Stages 1–4 (`Stages 1–4`)
1. **S1**: Primary refs (`<= contest_year`/`contest_month`, event vs. pub date) -> `01_literature_brief.md`, `verified_refs.json`.
2. **S2**: Track A–F, restate, DAG, anti-leakage (`>= 3` forbidden ops), metrics -> `02_problem_analysis.md` (no math/code).
3. **S3**: Base-rate/conserved-domain primary+baseline models (0 orphaned eqs; explicit multipliers; inverse-scale checks), `4–7` Assumptions, `12–24` symbols -> `03_model_spec.md`, `symbol_registry.json`.
4. **S4**: Fixed-seed `code/solve_all.py` (stdlib fallback), solver-parity OAT/MC sweeps (verified switch boundaries), signed `expected_sign` KPI checks -> `results.json`, `04_results_summary.md`, `figure_requests.json`; `validate_stage_artifacts.py --strict-all`.

### Stage 5: Visuals (`auto|human`; `Figs`, `Craft`, `Maps`)
- **Track A (Plots & 3D Scenes)**: `results.json` -> `mcm_mpl_kit.py` (`save_mcm_figure()`, `plot_3d_*`; no fake-3D pies/bars); 3D bodies/cutaways/flow fields -> `mcm_3d_scene_kit.py` (`Scene3DBuilder`); frameless notes (`framed=False`/`add_frameless_note()`/`add_frameless_callout()`), no red boxes.
- **Track B (Flat-2D Workflows)**: Keep workflows **flat 2D** in `mcm_svg_kit.py` (no artificial 3D), role-matched shapes (ellipse, diamond, hexagon, parallelogram, cylinder, ring hub, chevron) + `add_callout_note()`; `build_isometric_layered_architecture()` ONLY for physical/cyber-physical strata. `scifigure_bridge.py` (`mcm`, MCP `canvas_inspect`/`canvas_apply_ops`, `ref_provenance.json`, no stubs):
  - **`human`**: Emit `01..03*.md`, `studio_specs/*.studio.json`, reply template -> **STOP** (`AWAITING_USER_SELECTION`).
  - **`auto`**: Emit `01..03`+spec, lock `user_selection.md` (`auto`), `export_diagram_bundle()`, zoom-check color/gray, pass `render_and_audit_figure.py`, update `figure_manifest.json`.

### Stage 6: `mcmthesis`, OMML Word & Build (`Arch`, `Style`, `LaTeX`)
1. Use `mcm_paper_mcmthesis.tex` (`mcm_paper.tex` fallback), pure-black body (`ComapRed` P1 Problem/TCN only), 0 meta-leakage. Sync `results_macros.tex` (`sync_results_to_latex.py`); body first, **Title & Summary LAST** (`<= max_main_pages`, default `25`; Refs/AI after `\label{LastMainPage}`).
2. Run `build_mcm_paper.py --workdir <dir> --tex paper.tex --track <A-F> --figure-mode <auto|human> --results results.json [--max-main-pages N] [--contest-month M] [--expect-memo]` -> `pdflatex` x2, `paper_contact.png`, OMML `paper_draft.docx`, `audit_mcm_paper.py` (`exit 0`).

### Stage 7: Red-Team Audit & Repair (`Review`)
Pass 1 `exit 0` is only the floor. Spot-check printed eqs vs. solver outputs, signed monotonicity, switch bounds, temporal bounds, 0 meta-leakage, zoomed color+gray figures, `ref_provenance.json`, OMML `.docx`; fix High/Med defects at owning stage (`1–6`) and rebuild.
