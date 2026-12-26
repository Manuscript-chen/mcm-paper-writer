# Section 4: Sensitivity Analysis, Strengths & Weaknesses, and Conclusion

> **Scope**: Occupies **2.5–4.0 pages (`10%–16%` of main paper)**. Verifies quantitative stability, audits strengths and structural boundaries candidly (housing Future Improvements inside Weaknesses), and closes with a trigger-based synthesis.

## 1. Role, Judge Effect, and Boundary Contract

- **Core Role**: Test whether key conclusions survive parameter and structural perturbations, evaluate methodological merits and boundaries transparently, and (when triggered) synthesize overarching impact.
- **Intended Judge Effect**: Quantified perturbation envelopes prove conclusions are structural properties rather than fragile parameter tuning; assumption-linked weaknesses paired with concrete technical upgrades prove mature modeling judgment.
- **Deliberate Omissions**: **Never create a standalone top-level `Future Work` or `Ethics` chapter** (`0%` in empirical O-prize corpus; script Tier-1 error). Fold future upgrades directly inside `Weaknesses and Future Improvements`. Never copy sentences verbatim from Page 1 Summary Sheet.

## 2. Inbound and Outbound Handoffs

- **Inbound (from Sections 2 & 3)**: Imports calibrated baseline parameters and headline metrics from Section 3 for perturbation; maps every Weakness back to a numbered Section 2 Assumption or data constraint.
- **Outbound (to Section 5 & Page 1)**: Exports the exact stability envelope and highest-leverage sensitivity parameter to the Page 1 Summary Sheet closing paragraph and any closing Memo/Letter/Article risk note.

## 3. Subsection Specifications and Trigger Rules

### 4.1 Sensitivity Analysis (`100%` Mandatory Core; `1.0–2.2 pages`, median `1.5 p`)
- **Local Perturbation (Mandatory)**: Perturb `3–5` governing parameters across `±5%`, `±10%`, or `±20%` and compute normalized elasticity $S_p = (\Delta Y / Y_0) / (\Delta p / p_0)$ or signed percentage output drift directly in the sensitivity table. State executed solver perturbations and closed-form kernel scaling properties plainly in authentic contest-team voice, comparing parameters on a shared downstream output metric whenever ranking relative sensitivity.
- **Global / Structural Test (Strongly Recommended)**: Add one multi-parameter or structural test—2D interacting-lever contour (Track B), classifier/noise or feature-importance perturbation (Track C), nonlinear regime sweep (Track A), or scale/threshold/sampling shock test (Track D).
- **Visual + Table Pairing**: Pair `1–2` clean 600-DPI Matplotlib sensitivity charts (tornado/elasticity bar + contour/sweep/envelope using `place_callout_clear()` and `label_bars_clear()`) with a compact booktabs table when reporting `>= 4` parameters.
- **Analytical Verdict**: Name both the single highest-leverage parameter (linking it to calibration or operational priority) and the quantitative stability envelope preserving qualitative policy rankings.

### 4.2 Strengths and Weaknesses (`100%` Mandatory Core; `0.8–1.5 pages`, median `1.0 p`)
- **Strengths (`3–4` items, `40–60 words` each)**: Open with a concise bold label (`\textbf{Calibrated Interval Coverage:}`) backed by exact Section 3 metrics (`NRMSE = 0.07`, `MAPE = 7.6%`, `88.6%` CI coverage).
- **Weaknesses and Future Improvements (`2–3` items, `45–65 words` each)**: Trace each boundary directly to a Section 2 Assumption (`Assumption 3`) or empirical data constraint, report any known calibration discrepancies or deferred extensions candidly inside Weaknesses, and pair each boundary immediately with a specific mathematical upgrade (e.g., volume-delay impedance, dynamic state-space filter, coupled finite-element mesh).

### 4.3 Conclusion (`46%` Trigger-Based; `0.3–0.6 pages`, `120–220 words`)
- **Trigger Condition**: Include a concise numbered `Conclusion` (`4–6` sentences) whenever `>= 3` coupled models are built and page flow permits (especially when no closing Memo synthesizes the paper, or when Strengths/Weaknesses ends with room before the Memo); omit only if a separate Conclusion would push the paper past Page 25 or create a `< 58%` stub page.
- Synthesize methodological contribution, verified task outcomes, and broader transferability cleanly in `2–3` paragraphs without repeating Page 1 verbatim.

## 4. Language Style Profile

| Dimension | Section 4 Target Standard |
| :--- | :--- |
| **Register & Tone** | Diagnostic, balanced, and self-critical; pairs verified numerical stability bounds with candid structural boundaries. |
| **Tense** | **Past tense** for executed perturbation runs (*"We perturbed $\kappa$ across $\pm 20\%$..."*); **present tense** for elasticity behavior, strengths/weaknesses, and concluding takeaways. |
| **Sentence Structure** | Sensitivity: `[Perturbation] -> [Quantified Drift] -> [Invariance Verdict]`. Weaknesses: `[Assumption/Gap] -> [Omitted Effect] -> [Specific Technical Upgrade]`. |
| **Observed Transitions** | `Based on`, `However`, `Therefore`, `In addition`, `Specifically`, `Consequently`. |

## 5. Cross-Topic Positive Exemplar

> ***Static Travel-Speed Approximation (Assumption 1):*** *Assigning fixed speed limits by road class omits congestion-induced speed decay during peak demand. Incorporating Bureau of Public Roads volume-delay impedances into the shortest-path edge weights would capture transient bottleneck elasticity.*

## 6. Binary Checkable Audit Checklist

- [ ] Sensitivity Analysis perturbs `3–5` parameters quantitatively (elasticity or signed `%` drift) plus at least one global/structural/regime test.
- [ ] Sensitivity identifies both the highest-leverage parameter and the quantitative stability envelope, backed by `1–2` audited 600-DPI figures.
- [ ] Strengths (`3–4` items) cite exact Section 3 metrics; Weaknesses (`2–3` items) trace back to Section 2 Assumptions and include concrete technical upgrades (zero standalone `Future Work` chapter).
- [ ] Conclusion (when triggered, `120–220 w`) avoids copying Page 1 verbatim, introduces zero unverified numbers, and leaves zero `< 58%` stub pages.
