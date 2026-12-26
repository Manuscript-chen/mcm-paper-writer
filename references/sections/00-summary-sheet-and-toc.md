# Section 0: Page 1 Summary Sheet and Page 2 Contents

> **Scope**: Applies solely to Page 1 (`Summary Sheet`) and Page 2 (`Contents`). **Draft Page 1 LAST** after all body models, tables, sensitivity bounds, and closing deliverables are locked.

## 1. Role, Judge Effect, and Boundary Contract

- **Core Role**: Deliver a self-contained executive summary of the complete modeling framework and exact quantitative answers on Page 1, followed by a symmetrical single-page Table of Contents on Page 2.
- **Intended Judge Effect**: Triage judges inspect Page 1 within 30–60 seconds to decide whether a paper merits deep reading. Exact method names paired with bolded headline numbers, uncertainty bounds, and sensitivity intervals prove immediate rigor and complete prompt coverage.
- **Deliberate Omissions**: Omit display equation blocks, figures, tables, bibliographic citations, background trivia, and derivations; use inline math sparingly for headline numbers (`$R^2 = 0.85$`).

## 2. Inbound and Outbound Handoffs

- **Inbound (from Sections 1–5)**: Copy exact task sequence from `1.2 Restatement`, exact model names and rounded headline outcomes/CIs from Section 3 tables, perturbation bounds from Section 4 Sensitivity, and closing deliverable scope from Section 5.
- **Outbound (to Page 2 Contents & Section 1)**: Title, model names, and task order on Page 1 match Page 2 `Contents` and `1.2 Restatement` verbatim.

## 3. Structure, Empirical Budgets, and Multi-Pattern Titles

1. **Single-Page Fill (`Tier 1` Hard Constraint)**: Page 1 must never spill onto Page 2 (`0` overflow lines) and must display the official 3-column COMAP control header (`Problem Chosen` | `\ContestYear / MCM/ICM / Summary Sheet` | `Team Control Number`) with `\thispagestyle{empty}` and a closing `Keywords:` line.
2. **Empirical Word & Fill Range (`Tier 2` Reference Range)**: `400–560 words` across `4–6` tight paragraphs filling **85%–95%** of Page 1 (`audit_mcm_paper.py` reminds below `360 w` or above `620 w`).
3. **Three Observed Title Patterns (`Tier 3` Free Choice)**:
   - **Direct Methodological**: *"[Domain Focus] Based on [Core Method A] and [Core Method B]"* (clear, neutral, formal).
   - **Theme + Method Colon**: *"[Concise Domain Theme]: [Exact Mathematical Framework]"* (compact and memorable).
   - **Acronym / Conceptual**: *"[Model Acronym]: [Concise Functional Scope]"* (suited to unified multi-stage indices).

| Paragraph Slot | Empirical Range | Rhetorical Function & Adaptable Stem |
| :--- | :---: | :--- |
| **Title** | `6–15 words` | Match one of the three patterns above; name core mechanism and domain clearly. |
| **P1: Frame** | `65–85 words` | State the governing tension and unified architecture: *"Balancing [tension A] against [tension B] requires [mechanism]. We formulate a coupled framework combining **[Model I]**, **[Model II]**, and **[Model III]**..."* |
| **P2–P4/5: Tasks** | `85–115 words` each | One paragraph per core task: *"To solve **Task k**, we construct **[Model Name]** grounded in [principle]. Calibrated on [data], the solver yields **[exact metric & CI/error]**..."* |
| **Final P: Audit & Close** | `60–85 words` | Report sensitivity bounds (`$\pm k\%$ perturbation alters output by ...`), transferability (if prompted), and Memo/Letter/Article delivery (if triggered). |
| **Keywords** | `4–6 terms` | `\noindent\textbf{Keywords:} Term 1, Term 2, Term 3, Term 4, Term 5` (no trailing period). |

## 4. Language Style Profile

| Dimension | Section 0 Target Standard |
| :--- | :--- |
| **Register & Voice** | Dense, evidence-first executive academic prose; active first-person plural (`We construct`, `Our model yields`) alternating with direct mathematical subjects. |
| **Tense** | **Present tense** for model formulations and structural results; **past tense** for completed historical calibration or filtering steps. |
| **Sentence & Paragraph Rhythm** | Concise `16–24 word` clauses pairing `[Method/Input] -> [Exact Quantified Metric + CI/Error]`; highlight `10–16` short bold spans (model names and headline numbers only). |
| **Positive Vocabulary** | *formulate, couple, calibrate, estimate, yield, reduce error by X%, remain invariant within ±Y%*. |

## 5. Cross-Topic Positive Exemplar

> *To quantify post-disruption rerouting (**Task 1**), we represent the regional transport corridor as a 39-node weighted graph and split historical traffic into commuter and non-commuter flows. Removing the severed crossing reduces peripheral closeness centrality by **35.7%** and shifts **+14.0%** commuter volume onto the adjacent tunnel while lowering discretionary trips by **25.0%**.*

## 6. Page 2 Contents and Binary Checkable Audit Checklist

Start Page 2 (`\clearpage`, `\setcounter{page}{2}`, `\setcounter{tocdepth}{2}`) with running header `Team # XXXXXXX | Page 2 of \pageref{LastMainPage}`, fit the complete TOC on Page 2 alone, then `\clearpage` into Section 1 on Page 3.

- [ ] Page 1 fills `85%–95%` cleanly (`400–560 words`) with zero overflow onto Page 2.
- [ ] COMAP 3-column header displays exact `\ContestYear`, `\ProblemChosen`, and `\TeamNumber` with `\thispagestyle{empty}`.
- [ ] Every prompt task receives its exact method name and exact body-matched numerical outcome/CI.
- [ ] `10–16` concise spans are bolded (zero bold full sentences); `Keywords:` lists `4–6` terms with no trailing period.
- [ ] Page 2 contains the entire Table of Contents on one clean page.
