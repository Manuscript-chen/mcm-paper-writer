---
name: mcm-paper-writer
description: >-
  Year-agnostic Outstanding-level English MCM/ICM workflow for Problems A–F
  (通用美赛O奖全流程自动化建模、求解、双轨科研配图与LaTeX成稿技能): verified literature,
  DAG analysis, modeling, Dual-Track visuals, canonical mcmthesis + OMML Word
  drafts, and Stage 7 red-team revision.
---

# MCM/ICM Modeling, Visual & LaTeX Pipeline

## Progressive Disclosure Index

- **Global**: [Stages 1–4](./references/pipeline-stages-1-to-4.md) | [Arch](./references/global-paper-architecture.md) | [Style](./references/global-language-and-style.md) | [LaTeX](./references/global-latex-typography.md) | [Figs](./references/global-figure-rules.md) | [Craft](./references/figure-craft-and-delivery.md) | [Maps](./references/global-visual-sourcing-and-maps.md) | [Tables](./references/global-table-rules.md) | [Review](./references/global-review-gates.md) | [Notes](./references/observation-notes.md) | [Log](./references/validation-record.md)
- **Sections**: [0](./references/sections/00-summary-sheet-and-toc.md) | [1](./references/sections/01-introduction-and-workflow.md) | [2](./references/sections/02-assumptions-notations-data.md) | [3](./references/sections/03-core-modeling-and-results.md) | [4](./references/sections/04-sensitivity-evaluation-conclusion.md) | [5](./references/sections/05-memo-references-ai-report.md)
- **Tracks**: [A](./references/tracks/track-a-continuous-physics.md) | [B](./references/tracks/track-b-discrete-optimization.md) | [C](./references/tracks/track-c-data-insights.md) | [D](./references/tracks/track-d-network-operations.md) | [E](./references/tracks/track-e-sustainability.md) | [F](./references/tracks/track-f-policy.md)
- **Templates**: [mcmthesis](./templates/mcm_paper_mcmthesis.tex) *(primary)* | [article](./templates/mcm_paper.tex) *(offline fallback)*
- **Scripts**: [validate](./scripts/validate_stage_artifacts.py) | [sync](./scripts/sync_results_to_latex.py) | [studio](./scripts/scifigure_bridge.py) | [build](./scripts/build_mcm_paper.py) | [docx](./scripts/export_docx_draft.py) | [mpl](./scripts/mcm_mpl_kit.py) | [maps](./scripts/mcm_media_and_map_kit.py) | [svg](./scripts/mcm_svg_kit.py) | [bundle](./scripts/export_editable_bundle.py) | [fig-audit](./scripts/render_and_audit_figure.py) | [paper-audit](./scripts/audit_mcm_paper.py) | [purity](./scripts/audit_skill_purity.py)

## Six Active Habits

1. **Align First**: Lock track, `contest_year`, `figure_mode` (`human`|`auto`), `mcmthesis` template, and empirical/simulated scope.
2. **Evidence Only**: Anchor claims in `results.json` or `verified_refs.json`; omit filler.
3. **Positive Grammar**: Draw only when prose or booktabs falls short (`Figs`).
4. **Logic First**: Draft direction-free logic, 4-col map, and 3-tier hierarchy first; verify via blind readback.
5. **Judge Critique**: Zoom-inspect color + gray figures and run Stage 7 revision; cut prose before shrinking type.
6. **Honesty & Provenance**: Zero fabricated data, post-dated cites, or fake stubs; log `ref_provenance.json`; pause in `human` mode.

## Seven-Stage Workflow

Separate `artifacts/`, `code/`, `figures/{final,editable}/`, `drafts/` (`01..03`, `studio_specs/`, `refs/`, `visual_audit_log.md`).

### Stages 1–4: Research, Analysis, Modeling & Solving (`Stages 1–4`)
1. **Stage 1**: Verify primary sources (`<= contest_year`, event vs. pub date) -> `01_literature_brief.md`, `verified_refs.json`.
2. **Stage 2**: Track A–F, restate, DAG, anti-leakage (`>= 3` forbidden ops), metrics -> `02_problem_analysis.md` (no math/code).
3. **Stage 3**: Base-rate-compatible primary + baseline models (zero orphaned equations; explicit policy multipliers), `4–7` Assumptions, `12–24` symbols -> `03_model_spec.md`, `symbol_registry.json`.
4. **Stage 4**: Fixed-seed `code/solve_all.py` (stdlib fallback), benchmarks, OAT/MC sweeps (all policy multipliers), downstream-KPI `verification_checks` -> `results.json`, `04_results_summary.md`, `figure_requests.json`; `validate_stage_artifacts.py --strict-all`.

### Stage 5: Dual-Track Visuals (`auto|human`; `Figs`, `Craft`, `Maps`)
- **Track A (Plots)**: Plot from `results.json` via `mcm_mpl_kit.py` (`save_mcm_figure()`).
- **Track B (Schematics)**: Run `scifigure_bridge.py` (`mcm` pack + MCP `canvas_inspect`/`canvas_apply_ops`) with real `SciFigureStudio` catalogs or external refs in `ref_provenance.json` (**zero fake reference stubs**):
  - **`human`**: Emit `01..03*.md`, `studio_specs/*.studio.json`, reply template -> **HARD STOP** (`AWAITING_USER_SELECTION`).
  - **`auto`**: Emit `01..03` + spec, lock `user_selection.md` (`"mode": "auto"`), `export_diagram_bundle()`, zoom-check color/gray, pass `render_and_audit_figure.py`, update `figure_manifest.json`.

### Stage 6: Canonical `mcmthesis`, OMML Word & Build (`Arch`, `Style`, `LaTeX`)
1. Use `templates/mcm_paper_mcmthesis.tex` as **primary canonical template** across Tracks A–F (`templates/mcm_paper.tex` fallback only if `mcmthesis.cls` absent), with **Option 1 pure-black typography** (`ComapRed` only on Page 1 Problem & TCN). Sync `results_macros.tex` (`sync_results_to_latex.py`); draft body first, **Title & Summary LAST** (`<= 25` main pages; Refs/AI after `\label{LastMainPage}`).
2. Run `build_mcm_paper.py --workdir <dir> --tex paper.tex --track <A-F> --figure-mode <auto|human> --results results.json [--expect-memo]` -> `pdflatex` x2, `paper_contact.png`, mandatory **native-OMML Word draft** (`paper_draft.docx`: `<m:oMath>`/`<m:oMathPara>`), `audit_mcm_paper.py` (`exit 0`).

### Stage 7: Mandatory Adversarial Self-Audit & Revision Loop (`Review`)
Never submit an unreviewed first pass (`exit 0` is only the floor). Audit code-to-equation parity, base-rate math, temporal citation consistency, zoomed inspection of every figure (color + gray), `ref_provenance.json`, and OMML Word draft; fix every High/Medium defect at its owning stage (`1–6`), re-run scripts, and re-build.
