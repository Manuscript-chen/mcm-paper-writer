# Global Academic Table Standards (Six-Dimension Checklist)

Tables deliver exact quantitative lookup and structured multi-criteria comparison across all MCM/ICM tracks. Track-specific table schemas live in `references/tracks/`.

## 1. Dimension 1: Use-Table Decision Boundary

| Content Pattern | Representation Decision | Recommended Structure |
| :--- | :--- | :--- |
| Global variables, definitions, and physical units | **Use Table (`Table 1`)** | 3-column booktabs `Symbol \| Definition \| Unit` (`c X c`) |
| Multi-model validation benchmark (`RMSE`, `MAE`, `$R^2$`, CI coverage) | **Use Table** | Models in rows (baselines above `\midrule`, proposed model bolded at bottom), metrics in columns |
| Ranked forecasts with 95% CIs, regression estimates, KPI deltas | **Use Table** | Multi-level `\cmidrule(lr){...}` booktabs with uniform decimal precision |
| Cross-site or cross-scenario structured comparison | **Use Table** | Weighted `tabularx` columns (`2 : 4 : 4`) ordered by modeling logic |
| Causal feedback loops, workflows, or continuous curves | **Use Figure** | Pure-2D vector SVG or 600-DPI Matplotlib chart |
| Two to three sequential qualitative strengths or policy points | **Use Prose / List** | Cohesive paragraphs or concise bold-headed items |

## 2. Dimensions 2–4: Orientation, Compression, Precision, and Three-Line Layout

1. **Row/Column Orientation & Column-Width Gravity**: Place methods, entities, or regimes in rows and evaluation metrics in columns; sort text comparison rows in logical modeling order and allocate wider `X` columns to high-information descriptions rather than equal-width cramped columns.
2. **Three-Line Booktabs Only (`Tier 1` Script Error)**: Use `\toprule`, `\midrule`, `\cmidrule(lr){...}`, and `\bottomrule` with **zero vertical bars (`|`)** and **zero empty cells** (mark missing/not-applicable entries with `---` and explain in `\tabnote{}`).
3. **Caption & Footnote Placement (`Tier 1` Script Error)**: Center `\caption{...}` **ABOVE** `tabular`/`tabularx` (`4–16 words` Tier-2 empirical target); place compact italicized `\tabnote{...}` **BELOW** `\bottomrule`.
4. **In-Cell Compression, Alignment, and Numeric Accuracy**:
   - Lift shared units (`\mathrm{km}`, `%`, `USD`) and optimization arrows (`$\uparrow$`, `$\downarrow$`) into column headers or `\tabnote{}`.
   - Enforce **uniform decimal places within each numeric column** (`Tier-2` script check), **generate multi-row numerical LaTeX table rows programmatically directly from `results.json`** (never hand-transcribe computed tables), and verify every subtotal, total, and weight sum (`\sum w_i = 1.000`) to exact arithmetic consistency (enforced as a Tier-1 script error in `audit_mcm_paper.py`).
   - Left-align text (`l`/`L`, where `L` is the ragged-right `tabularx` column defined in `mcm_paper.tex` to eliminate narrow-column justification gaps), center short codes/units (`c`), right-align numbers (`r`). Keep structured-text cells telegraphic (`<= 15 words`, script warns above `26 words`).
   - Bold **only** winning benchmark cells (optionally highlight the proposed model row with `\rowcolor{SoftTint}`). Repeat header rows across multi-page tables (`longtable`) with a `(continued)` cue when spanning pages.

## 3. Dimensions 5–6: Table-Prose Interplay & Automated Verification

- **Pre-Table Lead-In**: Introduce the comparison dimension and cite `Table~\ref{tab:...}` naturally before the float (*"To benchmark holdout calibration across four count and ensemble models, Table 2 reports error magnitude and 95% interval coverage."*).
- **Post-Table Analytical Synthesis**: Distill `2–3` structural takeaways explaining *why* patterns emerge—quantifying key margins, regime shifts, or winning mechanisms without reciting every row sequentially.
- **Script Verification**: `audit_mcm_paper.py` automatically verifies zero vertical bars, caption-above placement, zero empty cells, uniform column decimals, cell-length limits, caption-length range, and zero orphan uncited tables.
