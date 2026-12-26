# mcm-paper-writer

Year-agnostic, COMAP Outstanding-grade Agent Skill for end-to-end MCM/ICM mathematical modeling, scientific visualization, LaTeX typesetting, editable native-OMML Word draft export, and automated judge-perspective verification across Problems A, B, C, D, E, and F.

## End-to-End 7-Stage Pipeline

1. **Stage 1 — Primary Literature & Temporal Grounding (`verified_refs.json`)**: Zero fabricated citations, explicit `knowledge_gaps[]`, `key_fact_verified` per source, and automated `contest_year` temporal & event-date attribution checks.
2. **Stage 2 — Deep Problem Analysis (`artifacts/02_problem_analysis.md`)**: Subtask dependency DAG, implicit constraints, data-structure audit, and anti-leakage rules before equations or code.
3. **Stage 3 — Mathematical Modeling & Symbol Registry (`artifacts/symbol_registry.json`)**: Paired assumptions, globally unique notation, base-rate/denominator compatibility checks, zero orphaned equations, and explicit parameterization of regime-separating constants.
4. **Stage 4 — Reproducible Solver, Downstream-KPI Verification & Honest Sensitivity (`results.json`)**: Fixed RNG seed, `empirical | simulated | projected` provenance tags, `verification_checks` linking active parameters to downstream headline KPIs, AST tautology checks, and full exogenous-multiplier OAT & Monte Carlo sweeps.
5. **Stage 5 — Dual-Track Visuals (`auto` & `human` Modes)**:
   - **Track A (Data Plots)**: 600-DPI color and grayscale Matplotlib plots via `scripts/mcm_mpl_kit.py` + native vector `.svg`/`.pptx` bundles via `scripts/export_editable_bundle.py`.
   - **Track B (Schematics)**: Flat-matte SVG workflows via `scripts/mcm_svg_kit.py` and read-only `SciFigureStudio` catalog curation (`templates_pub.json`, `lucide_pro.json`, `specimens_pro.json`, `photos_cc0.json`) with cryptographic `drafts/refs/ref_provenance.json` (zero fake local stubs).
   - **Judge-Eye Visual Auditor**: `scripts/render_and_audit_figure.py` catches legend-over-curve/bar/scatter occlusion, grouped-bar value-label grazing/overflow, text-vs-spine/tick collisions, schematic arrow-rim pileups, font-floor violations (`>= 7.0 pt`), and grayscale contrast collapse.
6. **Stage 6 — Fixed-Template LaTeX/PDF + Native-OMML Editable Word Draft**:
   - Canonical official template: `templates/mcm_paper_mcmthesis.tex` (`mcmthesis`, Option 1 pure-black typography with COMAP red strictly on Page 1 Problem & Team Control Number; `templates/mcm_paper.tex` kept as offline fallback).
   - Automated macro sync (`scripts/sync_results_to_latex.py`) locks numbers across Summary Sheet, Body/Tables, Figures, and Closing Memo.
   - Native Word `.docx` draft (`scripts/export_docx_draft.py` + `scripts/latex_to_omml.py`) emits editable ECMA-376 `<m:oMathPara>` display equations and inline `<m:oMath>` equations in pure black (`0` blue XML theme colors).
7. **Stage 7 — Mandatory Adversarial Self-Audit & Revision Loop**: Pre-submission audit checking code-to-equation parity, base-rate integrity, temporal bounds, zoomed color/grayscale visual inspection, and native OMML XML before final delivery.

## Quick Start Commands

```bash
# 1. Validate Stages 1-4 structured artifacts, downstream KPIs, AST tautologies, and temporal bounds
python scripts/validate_stage_artifacts.py <project_dir> --strict-all --contest-year <YYYY>

# 2. Plan & curate authentic Track B schematic references (auto | human mode)
python scripts/scifigure_bridge.py --workdir <project_dir> --fig-stem fig1_workflow \
  --title "System Modeling Architecture" --track A --mode auto --stage plan \
  --logic "Inputs -> Core Model -> Validation"

# 3. Render & audit any SVG or PNG figure at 600 DPI (color + grayscale twin)
python scripts/render_and_audit_figure.py figures/editable/fig1.svg figures/final/fig1.png --print-cm 15.8

# 4. One-click build: validate -> macro sync -> SVG/PNG audit -> pdflatex (x2) -> contact sheet -> full audit -> OMML .docx
python scripts/build_mcm_paper.py --workdir <project_dir> --tex paper.tex --track A \
  --template mcmthesis --figure-mode auto --results results.json --expect-memo

# 5. Audit skill purity (zero CJK, zero leaked years/paths, doc-length caps, API integrity)
python scripts/audit_skill_purity.py .
```

## Directory Structure

- `SKILL.md`: Compact entry specification and routing contract.
- `references/`: Modular architecture, typography, language/anti-AI-slop, figure-craft, pre-writing Stages 1–4, review gates, track guides (`tracks/track-a` through `track-f`), empirical `observation-notes.md`, and `validation-record.md`.
- `templates/`: Official `mcm_paper_mcmthesis.tex` (primary) and `mcm_paper.tex` (offline fallback).
- `scripts/`: Complete Python 3.9+ automation toolchain (`validate_stage_artifacts.py`, `sync_results_to_latex.py`, `mcm_mpl_kit.py`, `mcm_svg_kit.py`, `scifigure_bridge.py`, `export_editable_bundle.py`, `render_and_audit_figure.py`, `latex_to_omml.py`, `export_docx_draft.py`, `audit_mcm_paper.py`, `build_mcm_paper.py`, `audit_skill_purity.py`).

## License

MIT License. See [LICENSE](LICENSE).
