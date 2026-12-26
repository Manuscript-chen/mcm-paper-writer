# Global LaTeX Typography, Dual Templates, Block Sync, and Symbol Discipline

All MCM/ICM papers across Problems A–F share one unified publication typography standard delivered through **two fixed, audit-verified LaTeX templates** plus programmatic numerical macro synchronization.

## 1. Canonical Primary Template (`mcmthesis`) & Option 1 Pure-Black Typography

| Template File | Document Class & Setup | Role & Use Case | Shared Invariants |
| :--- | :--- | :--- | :--- |
| [mcm_paper_mcmthesis.tex](../templates/mcm_paper_mcmthesis.tex) *(Canonical Primary)* | `\documentclass{mcmthesis}` with `\mcmsetup{CTeX=false, tcn=..., problem=..., sheet=true, titleinsheet=true, keywordsinsheet=true, titlepage=false, abstract=true}`. Overrides `\headset` (`\ContestYear`) and `\rhead` (`\pageref{LastMainPage}`) so page counts exclude post-cap References/AI Report, adds `\setcounter{page}{2}` after `\maketitle`, and pairs `newtxtext`/`newtxmath` (`\let\Bbbk\relax\let\openbox\relax`), `booktabs`, and `mcmmemo`. | **Default canonical template across all MCM/ICM Tracks A–F**, matching official `mcmthesis.cls` COMAP Summary Sheet layout while preserving full `audit_mcm_paper.py` compliance. | Page 1 `\thispagestyle{empty}` Summary Sheet -> Page 2 `Contents` -> Pages `3..N` (`N <= 25`) Body + Memo -> `\phantomsection\label{LastMainPage}` -> post-cap `References` & `Report on Use of AI`. |
| [mcm_paper.tex](../templates/mcm_paper.tex) *(Offline Fallback Only)* | `\documentclass[11pt,letterpaper]{article}` with self-contained 3-column COMAP Summary Sheet header, `newtxtext`/`newtxmath`, `microtype`, `booktabs`, `tabularx` (`L` column), `algorithm2e`, and `mcmmemo`. | **Strict offline fallback only** when `mcmthesis.cls` cannot be installed or resolved in an air-gapped TeX runtime. | Identical section arc, Option 1 pure-black styling, `booktabs` tables, `mcmmemo` container, `\InputIfFileExists{results_macros.tex}{}{}`, float fractions, and post-cap `References` / `Report on Use of AI` separation. |

**Option 1 Pure-Black Academic Typography (Mandatory Default)**:
- Render paper titles, section headings, table headers, borders, running rules, and display equations strictly in **pure black (`#000000`)** (or neutral charcoal `#1A1A1A` where legacy `TrackPrimary` aliases appear); prohibit colored section banners, tinted body stripes, or multi-color callout frames.
- Reserve **`ComapRed` (`#C62828`) strictly for Page 1 Problem Chosen and Team Control Number (`TCN`)** identifiers inside the official COMAP Summary Sheet header. Keep body pages strictly monochrome outside scientific figures.

## 2. Hard Layout and 25-Page Main-Solution Constraints (`Tier 1`)

1. **Strict 25-Page Main-Solution Ceiling**:
   - Pages `1` through `<= 25` contain the Summary Sheet (Page 1), Table of Contents (Page 2), all body sections, tables, figures, and any prompt-triggered Memo, Letter, or Magazine Article.
   - Place `\phantomsection\label{LastMainPage}` at the end of the final main-solution page **strictly before** `\clearpage` and `\begin{thebibliography}{99}`. Switch the right running header to `References` (and `Report on Use of AI` on the following `\clearpage` when AI tools are used) so post-cap pages stay outside the 25-page counter and never print `Page 26 of 25`.
   - Target **21–25 main pages**; cut redundant prose before shrinking body font size or line spacing.
2. **Page Geometry and Running Headers**:
   - US Letter (`8.5 x 11 in`), single-column, `0.88 in` margins, `headheight=15pt`, academic serif (`newtxtext` + `newtxmath`), `\linespread{1.12}`, `microtype` enabled.
   - **Page 1 (`Summary Sheet`)**: Zero running header or page number; zero spillover onto Page 2; mandatory `Summary` heading and `Keywords:` line.
   - **Pages 2 to `LastMainPage`**: Running header `Team # XXXXXXX` left and `Page \thepage\ of \pageref{LastMainPage}` right above a `0.5 pt` rule; empty footer.
3. **Float Packing, Captions, and Algorithms**:
   - **Caption Placement (Inviolable)**: **Table captions centered ABOVE tables**; **Figure captions centered BELOW figures**.
   - Keep float fractions (`\topfraction=0.90`, `\bottomfraction=0.80`, `\textfraction=0.08`, `\floatpagefraction=0.75`) so tall floats do not create `< 58%` filled body pages (`< 45%` triggers a Tier-1 script error).
   - Wrap iterative solvers in `algorithm2e` ruled pseudocode blocks (`8–15` lines, explicit Input/Output).

## 3. Precise Mathematical Symbol Hierarchy and Consistency (`Tier 1`)

| Mathematical Category | Required LaTeX Convention | Positive Example |
| :--- | :--- | :--- |
| **Scalar Variables & Parameters** | Single italic Latin or Greek letter (`$v$`, `$\alpha$`, `$\kappa$`) | `$T_i$`, `$\lambda_k$`, `$C_e$` |
| **Vectors & Matrices** | Bold upright lowercase (vectors) / uppercase (matrices) | `$\mathbf{x}$`, `$\mathbf{W}$`, `$\bm{\theta}$` |
| **Sets, Graphs & Spaces** | Calligraphic or blackboard uppercase | `$\mathcal{G} = (\mathcal{V}, \mathcal{E})$`, `$\mathbb{R}^n$` |
| **Descriptive Subscripts & Units** | Upright roman (`\mathrm{...}` or `\text{...}`) | `$C_{\mathrm{tot}}$`, `$v_{\max}$`, `$\mathrm{km}^2$`, `$\mathrm{CO}_2$` |
| **Standard Operators & Metrics** | Upright roman operators | `$\max$`, `$\min$`, `$\exp$`, `$\mathrm{RMSE}$`, `$\mathrm{MAPE}$` |

1. **Bidirectional `Table 1` <-> Body Display Equations Parity (Tier-1 Error)**: Every global symbol in `Table 1` must appear in body math; every governing symbol appearing in `>= 3` display equations (excluding bare loop dummies `i, j, k, m, n, q`) must be declared in `Table 1`.
2. **Zero Conflicting Symbol Reuse**: Never reuse one base symbol for two distinct quantities across sections, never duplicate rows in `Table 1`, and never collide a bare-declared symbol with an undeclared multi-letter text subscript.
3. **Clean Math Typesetting**: Never flatten `m2`, `km2`, `CO2`, or `R2 =` outside math mode; never open a sentence with a bare math symbol; number every referenced equation (`Equation~\eqref{eq:...}`), punctuate equations grammatically, define new local variables directly below, and wrap multi-letter words in `\mathrm{...}`.

## 4. Programmatic Numerical Macro Injection (`sync_results_to_latex.py`)

Eliminate manual copy-paste drift between solver outputs and LaTeX prose by driving scalar metrics directly from `results.json`:
```bash
python scripts/sync_results_to_latex.py --results results.json --emit-macros results_macros.tex --check-tex paper.tex
```
- `generate_latex_macros()` flattens scalar metrics in `results.json` into ASCII-safe `\newcommand{\Res<Key>}{...}` definitions written to `results_macros.tex` (auto-loaded via `\InputIfFileExists{results_macros.tex}{}{}` in both templates).
- `verify_numeric_consistency()` expands `\Res...` macros, rejects stale `results_macros.tex` definitions, compares structured table cells in `paper.tex` against `results.json` within strict rounding bounds, flags labeled contradictions (`RMSE = X` vs. `results.json`), and checks Summary Sheet / Memo cross-site alignment.

## 5. Label-Based Safe Block Synchronization Between Template Variants

When porting a table, figure, or equation block between `mcm_paper.tex`, `mcm_paper_mcmthesis.tex`, or parallel draft copies, never overwrite blindly by line number:
1. **Diff Before Copying**: Inspect the structural diff (`difflib`) between source and target first; import only the requested formatting block and never revert unrelated terminology, unit, or equation fixes already applied in the target file.
2. **Pair Strictly by `\label{...}` with Content-Fingerprint Guards**: Match source and target environments solely by `\label{tab:...}` / `\label{fig:...}` / `\label{eq:...}`. Before replacing a table, verify that the sorted numeric token sets match (allowing column reordering); before replacing a figure, verify matching image basenames. Abort on fingerprint mismatch to prevent importing stale numbers.
3. **Preserve Target Content & Verify Visually**: Keep the target `\caption{...}` by default (caption is content; column layout is form), apply multi-block replacements in reverse offset order (bottom-up), recompile twice (`pdflatex`), inspect rendered PNG pages, and compare `.log` `Overfull`/`Underfull` warnings against the pre-edit baseline.

## 6. Mandatory Native-OMML Editable Word (`.docx`) Draft Parity (`export_docx_draft.py`)

Every canonical `mcmthesis` PDF delivery MUST ship a synchronized, fully editable **`paper_draft.docx`** alongside `paper.pdf` for collaborative team review in Microsoft Word or WPS Office. `scripts/build_mcm_paper.py` generates it automatically via `scripts/export_docx_draft.py` (`export_latex_to_docx()`; `--no-docx` is permitted only for intermediate smoke compiles, never final delivery):
```bash
python scripts/export_docx_draft.py paper.tex [--out paper_draft.docx] [--aux paper.aux]
```
- **Native Word OMML Equations Required**: Every inline equation must compile into a native Office Math Markup Language `<m:oMath>` object, and every display equation into a native `<m:oMathPara>` equation block (never raw unparsed TeX strings, lossy plain-text approximations, or rasterized equation screenshots).
- **Full Structural & Typography Parity**: The exporter supports both `mcmthesis` (primary) and `article` (fallback) sources, auto-expands `results_macros.tex` for verbatim numeric parity with `paper.pdf`, resolves `\ref`/`\eqref`/`\cite` via `paper.aux`, mirrors Option 1 pure-black typography (`ComapRed` strictly on Page 1 COMAP Problem & TCN IDs), and builds Heading 1–3 outlines, three-line Word tables, embedded 600-DPI figures, bordered Memo boxes, IEEE References, and Report on Use of AI.

## 7. Empirical Page-Allocation Reference Envelope (`Tier 2`)

| Functional Block | Empirical Reference Span | Share of Main 25p |
| :--- | :---: | :---: |
| Summary Sheet (P1) + Contents (P2) | `2.0 p` | `8%` |
| Section 1: Introduction, Restatement, Triggered Literature, Our Work | `1.8–2.6 p` | `8%–10%` |
| Sections 2–4: Assumptions, Notations, Data/Model Preparation | `2.0–3.2 p` | `8%–13%` |
| Core Modeling, Solvers, Quantitative Results & Visuals | `11.0–15.0 p` | `46%–60%` |
| Validation, Sensitivity Analysis, Strengths & Weaknesses, Triggered Conclusion | `2.5–4.0 p` | `10%–16%` |
| Prompt-Triggered Memo / Letter / Non-Technical Article | `1.0–2.0 p` | `4%–8%` |
| Post-Cap IEEE References + Triggered Report on Use of AI (`> LastMainPage`) | `1.0–2.5 p` | Excluded from 25p cap |
