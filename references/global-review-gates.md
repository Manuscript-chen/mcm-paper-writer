# Global Review Gates, COMAP Red-Team Rubric, and Independent Verification

Execute all four verification stages before declaring any MCM/ICM paper submission-ready. Mechanical audits run strictly in Python scripts; independent red-team reviewers evaluate modeling soundness, numerical honesty, visual craft, and persuasive clarity.

## Stage 1: Automated Script Audits (Zero Errors Required)

1. **Figure Rendering, Geometry & Style Check** (every `.svg` and `.png` figure):
   ```bash
   python scripts/render_and_audit_figure.py <input.svg|png> <out.png> --print-cm 15.8 --gray-out <out_gray.png>
   ```
   Enforces zero gradients/shadows, zero pill-boxes, zero tilted arrows (`1.5°–18°`), zero disconnected arrows or unlinked nodes, zero flow backtracking, zero placeholder UI icons, zero raw ASCII math, `<= 6` dashed enclosures, zero clipped/overlapping text, minimum print font `>= 7.0 pt`, `neon_pct <= 1.5%`, and zero border clipping.
2. **LaTeX Source, Dual-Template, Numerical Parity, Dual-Mode Pre-Drawing & PDF Audit**:
   ```bash
   python scripts/audit_mcm_paper.py paper.tex --pdf paper.pdf --track <A|B|C|D|E|F> \
     [--results results.json] [--max-main-pages <N>] [--contest-month <1-12>] [--expect-memo]
   ```
   Supports canonical primary [mcm_paper_mcmthesis.tex](../templates/mcm_paper_mcmthesis.tex) and offline fallback [mcm_paper.tex](../templates/mcm_paper.tex) with zero false positives:
   - **Tier 1 (Hard Errors, `exit 1`)**: Main pages `<= max_main_pages` (default `25`, tightened via `--max-main-pages` whenever a prompt specifies a sub-25 limit) excluding post-cap `References` and `Report on Use of AI` (verifying `\label{LastMainPage}` source order AND exact `paper.aux` `\newlabel{LastMainPage}` vs. PDF `main_pages` parity); single-page Page 1 (`Summary` + `Keywords`, Option 1 pure-black styling, zero `mcmthesis` demo residue); zero forbidden standalone sections (`Future Work`, `Ethics`, body `Executive Summary`); zero unresolved `\ref`/`\eqref`/`\cite`/`??` or inverted `\eqref` ranges; zero severe `.log` `Overfull \hbox (>12pt)`; rendered PDF **equation-tag wrap check** and **non-float body-prose float-only page detector**; zero straight ASCII double quotes, zero raw Markdown backticks in LaTeX prose, zero math-corrupted English words (`da$m$`) in prose/tables, and **Zero Meta-Pipeline Leakage Gate** (the entire contest manuscript — body prose, figure captions, table footnotes, and `Report on Use of AI` — must read 100% in-character as a contest team on contest weekend: NEVER mention internal workflow stage numbers, script/manifest filenames, post-contest temporal exclusion rules, dead-code checks, or audit-pacifying bracket hacks); mandatory `verified_refs.json` (`100%` bibliography coverage, zero post-`contest_year`/`contest_month` citations); bidirectional `Table 1` Notations <-> display-equation parity + zero duplicate/subscript collisions + zero flattened `m2`/`CO2`/`R2`; booktabs compliance (zero `|`, caption above, zero empty cells, exact Subtotal/Total sums); `--results results.json` numerical consistency via `verify_numeric_consistency()` (fresh signed `\Res...` & unsigned `\Res...Abs` macros, table cell parity including internal `\midrule` and 2-row headers, required headline metrics, zero labeled contradictions, zero double-negative sign-verb collisions); mandatory `figure_manifest.json` + external attributions + live `<text>` `.svg` (`>= 7.0 pt`, zero legend-over-curve occlusion, zero raw Greek ASCII) + native-vector `.pptx` (`pic=0` on plots/schematics with `QuadMesh`/`AxesImage` preserved, `<= 1` pic + `>= 6` native overlays on maps/photos) + `.drawio` edges; Dual-Mode pre-drawing gate with authentic `ref_provenance.json` (zero synthetic 2 KB wireframe stubs or cross-schematic duplicates); substantive `drafts/visual_audit_log.md`; `--expect-memo`; zero Tier-1 banned AI-ese/Chinglish fillers, extreme Tier-2 density, excessive em-dashes (`> 14`), or method/uncountable typos.
   - **Tier 2 (Empirical Reminders, `exit 0`)**: Summary Sheet `380–600 w` (measured after expanding `results_macros.tex`), caption lengths (`<= 22 w` single / `<= 30 w` multi-panel), body fill `>= 58%` (`< 45%` Tier-1 error), back-to-back figures lacking prose transition, PDF float-only pages (`>= 2` float captions with minimal non-float body prose), academic `\cite` or internal `\ref` leakage inside standalone `mcmmemo`, informal exclamation marks or unrounded `6+`-sig-fig dumps, em-dashes (`<= 8`), Tier-2 & Chinglish soft caps, sentence cadence (`median <= 26 w`), opener diversity, `.log` `Underfull \hbox` / `hyperref` warnings, unreferenced equations, uniform numeric decimals, homogeneous columns, cell lengths (`<= 26 w`), and uncited floats/citations.
3. **Stage 4 Code-to-Equation & Signed `verification_checks` Audit**:
   ```bash
   python scripts/validate_stage_artifacts.py <project_dir> --strict-all [--contest-year YYYY] [--contest-month M]
   ```
   Verifies `verified_refs.json` (including pre-contest month cutoff), `artifacts/symbol_registry.json`, and `results.json` (`verification_checks`: signed `expected_sign` `active_parameter_tests`, non-tautological `physical_invariants`, and cross-sweep parity `solver_convergence`), failing immediately if any invariant check records `"passed": false`.
4. **Native-OMML DOCX Cleanliness Audit (`export_docx_draft.py` + `latex_to_omml.py`)**:
   Verifies every exported `paper_draft.docx` contains genuine editable Word OMML equations (`<m:oMathPara>` + `<m:oMath>`), `blue_xml = 0` pure-black styling, zero color-argument leaks in the document title, full Unicode decoding of European/Scandinavian TeX diacritics, math-safe `algorithm2e` line splitting (no broken `\;` splits inside math spans), and zero raw `\cmd` leaks.
5. **Dual-Mode Figure Pre-Drawing Gate (`figure_mode = human | auto`)**:
   Whenever self-drawn core schematics exist, `audit_mcm_paper.py` requires `drafts/01_structure_reference_gallery.md`, `drafts/02_visual_reference_gallery.md`, `drafts/03_figure_logic_and_spatial_plan.md`, real external images under `drafts/refs/<stem>/{structure,visual}/` (SHA-256 checked against `examples/`), and `drafts/refs/user_selection.md`:
   - **`"mode": "human"`** *(default interactive)*: User reviews the three pre-drawing docs and confirms chosen skeleton/visual assets in `user_selection.md`.
   - **`"mode": "auto"`** *(explicitly authorized unattended AI run)*: Agent STILL generates all three pre-drawing docs, real external reference images, and `user_selection.md` explicitly recording `"mode": "auto"`, authorization basis, and per-figure selection rationale (`>= 40` chars). Missing docs, empty stubs, or unauthorized silent self-selection remain Tier-1 errors.

## Stage 2: Visual Four-Check Self-Audit, Grayscale Review & Walkthrough

Inspect `paper_contact.png` and every figure in color and grayscale side by side, recording concrete defects fixed in `drafts/visual_audit_log.md`:
1. **Cover-Text Semantic Check**: Mask text to confirm visual hierarchy, actor shapes, or restrained module flow communicate mechanism cleanly.
2. **Scene Coherence or Icon-Free Restraint**: Confirm authentic domain grounding or clean icon-free geometry with zero placeholder icons.
3. **Start-to-Finish Arrow Path & Diversity**: Verify zero outer-vs-inner reversal, zero decorative clutter, structural diversity across sections, and grayscale-legible hatching.
4. **Side-by-Side Exemplar Critique & Standalone Walkthrough**: Fix template-like flaws even after scripts pass; read Figures 1..N without prose to confirm an unbroken visual narrative.

## Stage 3: Four-Site Fact, Simulation Boundary & Provenance Cross-Check

1. **Four-Site Numerical Lock (`results.json` <-> Summary <-> Body/Tables <-> Figures & Memo)**: Exact headline metrics, units, subtotals, and CIs match verbatim (`--results results.json`).
2. **Empirical vs. Simulation Boundary Honesty**: Separate real measurements, model simulations, and proposed rollouts explicitly; never extrapolate silently over missing records or fabricate inputs.
3. **Symbol & Unit Alignment**: `Table 1`, display equations, and figure axes match in case, subscript, bold vector weight, and physical units.
4. **Media Provenance**: Every external photo or basemap is watermark-free, attributed in caption and `verified_refs.json`, and verified to match its claim.

## Stage 4: COMAP Judge Red-Team Audit Rubric & Defect-Layer Attribution

Never let the drafting agent self-certify a submission. Run an **independent blind red-team reviewer** (different model preferred; zero author/institution identifiers) scoring four evidence-backed dimensions (`0–100` each; weighted total computed deterministically, never guessed):

| Dimension | Weight | Scoring Evidence & Hard Cap Rules |
| :--- | :---: | :--- |
| **1. Problem Fidelity & Task Coverage** | `0.25` | Complete task decomposition, non-copied restatement, justified assumptions explicitly invoked inside derivations, and all prompt constraints encoded. |
| **2. Mathematical Rigor & Verification** | `0.35` | Sound formulation, dimensional/symbol consistency, verbatim Code-to-Equation fidelity (printed formulas numerically spot-checked against solver outputs; baseline parameter vectors/matrices, regime flags, MC bounds, `min` vs. `max`, unit factors, spatial footprints), signed active-parameter & independent physical invariant checks (`verification_checks`), cross-sweep solver parity, verified switch boundaries & conserved-domain accounting, explicit solver convergence & multi-baseline benchmarks, and multi-parameter sensitivity/ablation sweeps. **Hard Cap**: Missing quantitative sensitivity analysis caps this dimension at `70`. |
| **3. Numerical & Visual Integrity** | `0.25` | Zero 4-site numeric drift (`--results`), programmatically generated tables without dominated-cell bolding, honest empirical/simulation boundaries, inverse-mapped physical plausibility across all scenarios, zero fabricated data/citations, high-craft figures with native editable delivery, and clean page-capped typography (`--max-main-pages`, `paper.aux` `LastMainPage` parity, zero float-only pages or wrapped equation tags). |
| **4. Persuasive Clarity & Stakeholder Memo** | `0.15` | High-impact 1-page Summary Sheet with exact metrics & sensitivity bounds, crisp 100% in-character contest-weekend English (zero meta-pipeline leakage, backtick/jargon leaks, or informal exclamation marks), and plain-language audience-matched Memo/Letter/Article free of academic citation brackets when requested. **Hard Cap**: Missing or unquantified Summary Sheet caps overall score at `60`. |

**Open-Problem Calibration & Code-to-Equation Checks**: Verify `>= 2` reasonable baselines, active-parameter perturbation response (zero dead-code parameters), physical/resource invariants, extreme-value/boundary sanity tests, cross-method triangulation, and explicit validity boundaries (zero overclaiming).

### Defect-Layer Attribution & Back-Routing Protocol
Grade every defect into **High** (blocks PASS; must fix at root stage and re-verify until `0` High remain), **Medium** (fix before submission; recurring Medium escalates to High), or **Low** (log candidly). Route every fix strictly to its originating stage—never mask upstream errors with prose edits:

| Root Defect Class | Attribution Layer | Mandatory Fix Action |
| :--- | :---: | :--- |
| Unverified/fabricated citation, missing domain baseline, unlogged gap | **Stage 1** (Literature) | Verify primary source or log in `knowledge_gaps[]`; update `verified_refs.json`. |
| Misread requirement, missing constraint, uncleaned raw data, broken DAG | **Stage 2** (Problem Analysis) | Revise problem scope/data audit; re-run downstream modeling & solver. |
| Causal/temporal leakage, dimensional error, flawed objective/assumption | **Stage 3** (Modeling) | Fix equations/assumptions/symbols at model level (prose patches forbidden). |
| Non-convergent solver, code-to-equation divergence, failed `verification_checks`, missing baseline/sweep, `results.json` error | **Stage 4** (Code & Validation) | Align solver verbatim with Stage 3 equations, pass all `verification_checks`, regenerate `results.json`, `results_macros.tex`, and tables. |
| Label overlap, flow backtrack, cloned box schematic, hollow PPTX/SVG | **Stage 5** (Visualization) | Redraw/re-export native editable bundle and re-pass figure auditor. |
| Transcription drift, Summary overflow, `LastMainPage` spill, backtick/math-word/jargon leak, Chinglish/AI-ese, booktabs error | **Stage 6** (Drafting & LaTeX) | Sync macros, place `LastMainPage` inside final memo line, rewrite/typeset cleanly, recompile twice, re-pass `audit_mcm_paper.py`. |

## Stage 7: Mandatory Two-Pass Adversarial Self-Audit & Revision Loop

**Zero script errors (`exit 0`) alone is NOT sufficient for award-grade readiness.** A clean first pass (Pass 1) establishes only mechanical baseline eligibility. Every submission MUST execute a mandatory **Two-Pass Adversarial Self-Audit & Revision Loop** through a COMAP Judge Red-Team lens before final delivery:

```text
Pass 1 Full Build (exit 0) -> Stage 7 Judge Red-Team Audit (6 Hard Gates)
  -> Root-Cause Repair in Code / Figures / TeX -> Pass 2 Full Rebuild & Re-Audit (0 High)
```

### Six Mandatory Judge-Eye Hard Gates
1. **Temporal, Month Cutoff & In-Character Voice Integrity**: Confirm every reference in `verified_refs.json` and the bibliography respects both `contest_year` and `contest_month` (zero post-contest releases) and that `key_fact_verified` matches exact publication date against event date. Verify the manuscript (including captions and table footnotes) reads 100% in-character as a contest team on contest weekend with **zero meta-pipeline leakage** (no stage numbers, post-contest exclusion remarks, dead-code notes, or audit-pacifying bracket hacks).
2. **Code-to-Equation Numerical Spot-Check, Solver Parity & Scale Plausibility**: Evaluate printed LaTeX equation formulas directly against executed solver outputs in `code/solve_all.py`; verify all baseline parameter vectors/matrices, regime flags, MC sampling bounds, `min` vs. `max`, units, and spatial footprints verbatim between code and manuscript. Confirm base-rate compatibility, conserved-domain continuation costs across variable-length designs, exclusive-resource conservation (never double-count a claimed exclusively reserved corridor/portal at full capacity for competing flows), inverse-mapped physical/economic plausibility of any normalized `z in [0,1]` state across ALL scenarios, zero orphaned equations, cross-sweep solver parity (`dt`, CFL `< 1`, `t_max`, `>= 95%` completion), structurally independent validation simulators evaluated over active non-plateau windows, and interior calibration identifiability.
3. **Signed Downstream KPI Linkage & Verified Switch Boundaries**: Verify every `active_parameter_tests` entry checks **expected physical sign** (`expected_sign: "+" | "-"`) on a downstream headline decision KPI (`downstream_kpi`, `kpi_delta`); confirm every exogenous policy multiplier and composite weight enters OAT/Monte Carlo sweeps through the baseline weight simplex; verify `P(challenger_wins | claimed_region) > 50%` on every claimed crossover rule (never univariate conditional medians as deterministic `OR` rules), and confirm Rank #1 is always plotted against its true top challenger.
4. **Zoomed Visual Inspection of Every Figure + Grayscale Twin**: Inspect every `<fig>.png` and `<fig>_gray.png` at 100% and 200% zoom — bounded percentage y-axes capped `<= 100%`, zero legend-over-curve/bar occlusion, `>= 3 px` grouped-bar label wall clearance, inner text inside axes bounds, full multi-year seasonal band shading, zero 3-arrow rim pileups with separated opposing ports and circular-node rim clearance, and clean grayscale tonal separation.
5. **Authentic External/Catalog `ref_provenance.json`**: Verify zero synthetic 2 KB wireframe stubs exist under `drafts/refs/`; confirm every structural and visual reference traces to real read-only `SciFigureStudio` catalogs or verified external scholarly imagery in `ref_provenance.json`.
6. **Canonical `mcmthesis` PDF, Sub-25 Cap, Clean Native OMML DOCX & 4-Site Parity**: Verify canonical `mcm_paper_mcmthesis.tex` PDF typography (Option 1 pure-black body, `ComapRed` strictly on Page 1 Problem & TCN), audit `--max-main-pages` whenever a prompt imposes a sub-25 page limit, verify zero non-float body-prose float-only pages or wrapped equation tags, inspect `paper_draft.docx` for native OMML hygiene (`<m:oMath>`/`<m:oMathPara>`, `blue_xml = 0`, zero title color-arg leaks, decoded European/Scandinavian TeX diacritics, math-safe `algorithm2e` splits), and re-verify exact 4-site numeric parity (`results.json` <-> Summary <-> Body/Tables <-> Figures & Memo).

**Mandatory Repair & Re-Build Rule**: Every **High** defect uncovered in Stage 7 self-audit MUST be repaired directly in its owning source artifact (solver code, figure generator, `verified_refs.json`, or LaTeX/OMML build — never masked by prose apologies), followed by a full Pass-2 re-execution of `code/solve_all.py`, affected figure scripts, `sync_results_to_latex.py`, `export_docx_draft.py`, `pdflatex` x2, and `audit_mcm_paper.py` until `0` High defects remain.
