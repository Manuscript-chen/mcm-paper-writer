# Section 2: Assumptions, Notations, and Data Preparation

> **Scope**: Applies to `Assumptions and Justifications`, `Notations` (`Table 1`), and `Data / Model Preparation` (**empirical span `2.0–3.2 pages`**). Every condition, global symbol, and cleaned input declared here must be actively invoked in Section 3+ derivations.

## 1. Role, Judge Effect, and Boundary Contract

- **Core Role**: Define the mathematical abstraction boundary, establish one authoritative global symbol dictionary, and verify empirical/spatial input preparation before equations begin.
- **Intended Judge Effect**: Separates rigorous mathematical modelers from ad-hoc coders—judges verify whether each assumption genuinely simplifies an equation, whether notation units remain dimensionally consistent, and whether raw datasets were audited honestly before fitting.
- **Deliberate Omissions**: Omit empty truisms (*"supplied data are accurate"*), one-off local dummy indices (defined inline below their equation), and final model forecasts.

## 2. Inbound and Outbound Handoffs

- **Inbound (from Section 1)**: Operationalizes the exact modeling stages previewed in `1.4 Our Work`.
- **Outbound (to Sections 3 & 4)**: Every Assumption $k$ is explicitly invoked inside Section 3 (`By Assumption k...`) and revisited candidly in Section 4 Weaknesses; every symbol in `Table 1` is verified bidirectionally against Section 3–4 display equations by `audit_mcm_paper.py`.

## 3. Structural Blueprint and Precise Symbol Rules

### 2.1 Assumptions and Justifications (`100%` Mandatory Core; `4–7` Paired Items, `220–400 words`)
- **Inclusion Filter**: Include an assumption ONLY when it eliminates a specific higher-order term, fixes a boundary condition, or defines a statistical independence/stationarity condition invoked in Section 3.
- **Paired Format**: `\textbf{Assumption k (Short Label):}` (one falsifiable modeling claim) + `\textbf{Justification:}` (`2–3` sentences covering: empirical/physical realism at modeled scale, exact equation simplification enabled, and a forward link to Section 4 Weaknesses where appropriate).

### 2.2 Notations (`96%` Mandatory Core; `Table 1`, Three-Line Booktabs)
- **Layout**: `tabularx` (`0.94\textwidth`, `c X c`, zero vertical bars `|`) with headers `Symbol | Definition | Unit`, concise caption **ABOVE** (`4–14 words`), and `\tabnote{Local auxiliary indices are defined upon first use in their respective sections.}` **BELOW**.
- **Precise Symbol Discipline (`Tier 1` Script-Audited)**:
  - Declare **12–24 global variables/parameters** (group with italicized `\multicolumn{3}{l}{...}` sub-headers when `>= 16` symbols).
  - Follow `global-latex-typography.md`: single italic Latin/Greek scalars, bold vectors/matrices, upright descriptive subscripts (`\mathrm{max}`), zero duplicate symbol rows, and consistent `---` or `Dimensionless` units.
  - **Bidirectional Audit**: Every symbol in `Table 1` must appear in body math, and every high-frequency governing symbol (`>= 3` display equations) must be declared in `Table 1`.

### 2.3 Data / Model Preparation (`81%` Mandatory Core; Standalone Section or Sec 4.1, `0.5–1.8 pages`)
- **Placement**: Standalone section for large empirical/spatial datasets (Tracks C, D, and data-heavy A/B); may merge as opening subsection of Model I when calibration inputs are compact.
- **Three Required Components**:
  1. **Data Sources Booktabs Table (`Table 2`)**: `Dataset | Source / Coverage | Granularity | Modeling Role` (`<= 6` rows, zero empty cells).
  2. **Quantitative Cleaning / Calibration Protocol**: Exact filtered/imputed record counts, explicit mathematical outlier threshold (`3\sigma`, IQR, continuity rule), entity harmonization, and scaling equation.
  3. **Diagnostic Setup Visual**: Select the natural medium—empirical distribution/skewness EDA (`plot_track_c_eda_diagnostic()`), real geographic basin/network map (`plot_geo_basemap()`), real-photo-to-model comparison (`frame_context_photo(..., arrow_between=True)`), or physical coordinate/force schematic (`build_physical_coordinate_schematic()`).

## 4. Language Style Profile

| Dimension | Section 2 Target Standard |
| :--- | :--- |
| **Register & Tone** | Falsifiable, contract-like mathematical precision; candid about abstraction scope. |
| **Tense** | **Present tense** for assumptions, physical properties, and symbol definitions; **past tense** for executed data cleaning, imputation, and filtering runs. |
| **Sentence Rhythm** | Concise two-part paired declarations (`Claim` + `Justification`); telegraphic noun phrases (no trailing periods) inside `Table 1` and `Table 2` cells. |
| **Observed Transitions** | `According to`, `Based on`, `Therefore`, `Specifically`, `As shown in Table ...`. |

## 5. Cross-Topic Positive Exemplar

> ***Assumption 2 (Static Link Capacity Under Short-Term Disruption):*** *Corridor capacities $C_e$ remain fixed during immediate post-shock rerouting.* ***Justification:*** *Physical capacity expansion requires multi-year construction cycles, so holding $C_e$ fixed isolates pure equilibrium flow redistribution in Equation (8). Adaptive signal retiming is examined under Section 9.2.*

## 6. Binary Checkable Audit Checklist

- [ ] Each assumption (`4–7` items) simplifies a specific Section 3 equation/boundary and carries an explicit 2–3 sentence Justification.
- [ ] `Table 1` uses three-line booktabs (zero `|`, zero empty cells, caption ABOVE, `\tabnote` BELOW) with `12–24` non-duplicated global symbols.
- [ ] `audit_mcm_paper.py` passes bidirectional `Table 1` <-> body-equation symbol parity with zero unused or missing high-frequency governing symbols.
- [ ] Data/Model Preparation states exact cleaning/calibration counts, `Table 2`, and a domain-matched diagnostic visual registered in `figure_manifest.json`.
