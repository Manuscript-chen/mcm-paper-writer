# Global Language Style, Rhythm, and Discourse Transitions

This module governs English academic prose craft across Sections 0 through 5 of any MCM/ICM paper. Mechanical interception of banned expressions, filler phrases, and excessive em-dashes runs automatically in `scripts/audit_mcm_paper.py` so this guide stays focused on positive, high-craft scientific writing.

## 1. Positive Register, Rhythm, Voice, and Typography

1. **Direct, Evidence-First English and Honest Boundaries**: State mechanisms, modeling simplifications, numerical outcomes, and limitations plainly in authentic contest-team voice across all prose, captions, and table notes. Build analytical weight through concrete scales, trade-offs, and quantitative bounds rather than adjectives or coined jargon. Anchor every numerical claim in one verified computation source (`results.json` or solver tables) paired with an uncertainty bound (`95% CI`, `RMSE`, `MAPE`, or perturbation range), distinguishing explicitly between `empirical` observations, `simulated` runs, and `projected` plans. When an external raw asset is unavailable, place one clean placeholder note instead of embedding drawing instructions or writing invented commentary.
2. **Natural Human Sentence Rhythm (Empirical O-Prize Target)**:
   - Multi-year O-prize prose exhibits brisk sentence-length variance (`p25 = 14 w`, `median = 21 w`, `p75 = 29 w`, `std ~ 11 w`): interleave decisive `10--15 word` verdict sentences with `18--26 word` derivation or comparison clauses so median length stays near `19--24 words` and sentences `>= 30 words` stay below `35%`.
   - Keep body paragraphs focused at **70--135 words (3--6 sentences)** with a claim-first topic sentence and an analytical closing bridge.
   - Express one clear proposition per sentence; split any sentence a reader must parse twice, and cap trailing subordinate clauses at one per sentence.
3. **Punctuation, Em-Dash Restraint, Numeric Precision, and Units**:
   - Authentic O-prize papers average `0--2` prose em-dashes per paper. Keep prose em-dashes sparse (**Tier-2 reminder `> 8`**, **Tier-1 error `> 14`**); use periods, commas, parentheses, or colons (before lists or examples, never as mid-sentence connectors). Omit informal exclamation marks (`!`) from prose, captions, headings, and memos (reserve `!` strictly for mathematical factorials inside `$...$`).
   - Use American English spelling (`modeling`, `optimization`, `analyze`, `behavior`), LaTeX typographic quotes (`` ``...'' ``) inside `.tex` sources, and en-dashes (`--`) for numeric ranges (`3.2%--5.0%`). Never leave raw Markdown inline-code backticks inside `.tex` prose; wrap literal tokens in `\texttt{...}` and variables in `$...$`.
   - Report numbers to physically meaningful precision (`2--4` significant digits or uniform table column decimals matching calibration accuracy) rather than pasting raw `6+`-significant-figure floating-point solver dumps into prose or tables. Insert one space between numerals and physical units (`4.87 cm`, `1.32 million`) and zero space before `%` (`18.7%`). Spell out integers one through nine in running prose; use numerals for measurements, indices, and integers `>= 10`.
   - Reserve **bold** for compact inline item headers (`\textbf{Assumption 1:}`) and Page 1 headline numbers; avoid bolding ordinary acronyms or proper nouns inside running text.
4. **Voice, Tense, and Claim-Calibration Matrix**:
   - **Present tense**: Governing equations, conservation laws, figure/table citations, and enduring properties (*"Equation (4) balances..."*, *"Table 3 compares..."*).
   - **Past tense**: Completed data cleaning, solver runs, calibration experiments, and historical records (*"We excluded 142 incomplete records..."*).
   - **Voice Balance (Empirical O-Prize Mix)**: Alternate active third-person mathematical subjects (`~55%`, *"The solver converges..."*), active first-person plural (`~25%`, *"We formulate..."*), and concise passive voice (`~15%--20%`) with zero contractions.
   - **Claim Strength Matching (Zero Epistemic Overclaiming)**: Align every analytical verb strictly with its proof level; never claim an assumption-bound or simulated model *"proves mathematically"* or *"guarantees real-world optimality"*—reserve proof verbs strictly for algebraic identities:

| Evidence Basis | Calibrated Academic Verbs |
| :--- | :--- |
| **Algebraic Proof / Identity** | implies, yields, guarantees, bounds, determines |
| **Formal Hypothesis Test (`p < 0.05`)** | indicates, supports, rejects, confirms |
| **Holdout Calibration / Simulation** | attains, estimates, recovers, reduces error by, suggests |
| **Modeling Assumption / Simplification** | treats, approximates, restricts, assumes quasi-stationarity |

## 2. Direct Scientific English (Eliminating Translationese)

Write directly in idiomatic mathematical English rather than translating Chinese essay structures word for word:

1. **Claim-First Openings**: Start every section and paragraph with the concrete physical mechanism, modeling choice, or numerical result instead of broad societal warm-ups.
2. **Active Mathematical Verbs over Nominalization Chains**: Carry action in plain verbs (*solves, bounds, couples, lowers, diverges*) rather than heavy verb-noun wrappers.
3. **Plain Copulas and Lean Purpose Clauses**: Prefer *is*, *has*, *equals*, *uses*, and *to* over padded prepositional frames or theatrical linking verbs.
4. **Consistent Naming and Concrete Actors**: Assign one exact name to each model, variable, or regime and repeat it consistently; name the concrete actor executing each step.
5. **Quantified Precision over Subjective Modifiers**: Replace vague qualitative praise or intensity adverbs with exact values, error bounds, or sensitivity intervals traced to `results.json`.

| Translationese Pattern | Direct Scientific English Practice |
| :--- | :--- |
| Broad socio-historical warm-up sentence | Open on the concrete empirical bottleneck with one cited number and unit. |
| Abstract noun stacks with weak dummy verbs | Put the variable or model in subject position with one direct action verb. |
| Padded purpose and causal frames | Tighten to direct *To*, *Because*, *When*, or *Under* clauses. |
| Empty passive announcements of procedure | State *"We calibrate $\theta$ on the training split..."* or *"Equation (5) couples..."*. |
| Unbounded qualifiers (*greatly*, *obviously*) | Report exact deltas (*"reduces peak delay by 14.2%, 95% CI [11.8%, 16.5%]"*). |
| Cycling synonyms for the same sub-model | Repeat the canonical model label (`Model II`) so readers track state handoffs instantly. |

## 3. Eliminating Synthetic Prose Habits

Adopt six disciplined habits that distinguish authentic contest-team writing from synthetic prose:

1. **State Mechanisms Straight**: Write what the model computes, why that structure fits the system, and where it fails. Contrast two approaches directly on named holdout metrics instead of framing ideas through empty rhetorical negations.
2. **Evidence-Driven Grouping**: List the exact count of factors, regimes, or constraints dictated by the derivation (`2`, `4`, or `5`) rather than forcing every claim into symmetrical three-item adjective lists.
3. **Literal Domain Terms over Figurative Nouns**: Refer to matrices, queues, constraints, objective weights, and feedback loops by their mathematical names; restrict uncertainty hedges to one calibrated word (*may* or *approximately*) when reporting projections.
4. **Zero Throat-Clearing and Zero Self-Praise**: Omit meta-commentary announcing that a result is important, and let holdout errors, ablation gains, and perturbation envelopes carry the evaluation.
5. **Concrete Clause Endings and True Scales**: End sentences on a variable, physical law, or verified metric rather than appending empty participial summaries; use *"from X to Y"* strictly across ordered numeric or physical scales.
6. **Non-Redundant Lead-Ins and Clean Headings**: Write crisp headings and ensure every inline bold lead-in supplies distinct content rather than echoing the noun immediately following it.
7. **In-Character Contest Voice (Zero Meta-Pipeline Leakage) & Varied Discourse Framing**: Write the entire manuscript — body prose, figure captions, table footnotes, and stakeholder deliverables — 100% in-character as a contest team on contest weekend. Never disclose internal workflow stage numbers, script or manifest filenames, post-contest temporal exclusion disclaimers, dead-code verification remarks, or audit-pacifying bracket hacks; describe modeling, coding, and editing roles inside `Report on Use of AI` strictly in plain academic terms. Avoid repetitive *"First, ... Second, ... Third, ..."* crutches across consecutive paragraphs; vary transitions with direct causal clauses, named model states, or compact parallel lists.

## 4. Observed Multi-Year Discourse Transitions (8 Writing Scenarios)

Empirical analysis of multi-year O-prize papers shows plain, functional connectors (`Based on`, `Therefore`, `According to`, `As shown in`, `However`, `In addition`, `Specifically`, `To address`, `Consequently`, `In contrast`) consistently outperform theatrical transitions:

| # | Writing Scenario | Natural Reusable Stems | Grounded Usage Pattern |
| :-: | :--- | :--- | :--- |
| **1** | **Summary Sheet Paragraphs** (`Frame -> Task k -> Audit`) | *To solve Task 1, we formulate...*; *Based on these baseline estimates, Task 2 couples...*; *Perturbation tests across $\pm k\%$ confirm...* | Use one distinct structural signpost per paragraph; vary openings across tasks. |
| **2** | **Introduction Subsections** (`1.1 -> 1.2 -> 1.3 -> 1.4`) | *To address this bottleneck, we decompose the task into...*; *Prior studies model X separately while omitting Y...*; *Figure 2 outlines our coupled workflow.* | End each subsection with one forward-pointing bridge sentence without repeating earlier facts. |
| **3** | **Inter-Task Chaining** (`Task k -> Task k+1`) | *Using the calibrated state $X^*$ from Section $k$, we formulate...*; *Integrating the baseline outputs above into...*; *Given the equilibrium dynamics in Section $k$, we next model...*; *Building on Equation $(m)$, we extend...* | Rotate opening stems across adjacent modeling sections while naming the exact upstream state carried forward. |
| **4** | **Pre- & Post-Equation Bridges** | *Balancing [A] against [B] gives:* -> display eq -> *where $\alpha$ denotes... Physically, the first term governs...* | Introduce every key equation in one sentence and define all new local variables immediately below. |
| **5** | **Pre- & Post-Float Synthesis** | *Figure $m$ compares [X] across regimes; Table $n$ summarizes...* -> float -> *Figure $m$ exhibits two patterns: first, ...; second, ...* | Pair every float with a concise lead-in and `2--3` analytical sentences explaining *why*; vary post-figure openers. |
| **6** | **Sensitivity -> Model Evaluation** | *Having bounded parameter drift within $\pm k\%$, we now evaluate the model's strengths and structural boundaries.* | Connect verified numerical stability directly to candid assumption review. |
| **7** | **Evaluation -> Triggered Conclusion** | *Within these defined boundaries, the coupled framework provides...*; *Combining empirical calibration, optimization, and sensitivity checks...* | Synthesize methodological contribution and practical value cleanly in `2--3` paragraphs. |
| **8** | **Technical Body -> Non-Technical Deliverable** | *Memo/Letter*: *Our quantitative analysis indicates that inaction risks [metric]; we recommend three measures...*; *Article/Guide*: *Translating our simulations into field practice yields three rules...* | Shift directly to plain stakeholder register: drop raw formulas, bracketed academic citations (`[1, 2]` / `\cite`), and internal body cross-references (`Table~\ref`), keeping exact metrics verbatim (use compact `memotable` for executive action tables). |

## 5. Empirical Caption Micro-Grammar and Automated Verification

1. **Concise Captions**: Multi-year O-prize figure and table captions stay brief (`median = 6 words`, `p90 = 11 words`), reserving mechanism analysis for post-float body prose:
   - **Single-panel caption (`4--16 words`)**: `[Exact subject/metric] + [regime or source cite]` (e.g., `Figure 1: Target species specimens from regional fisheries surveys [2].`).
   - **Multi-panel caption (`8--22 words`)**: `[Shared theme]: (a) [panel A label]; (b) [panel B label].`
   - `audit_mcm_paper.py` emits a Tier-2 reminder when captions exceed `22` words (single) or `30` words (multi-panel).
2. **Automated Hygiene Gate**: Run `scripts/audit_mcm_paper.py` after every draft pass to enforce zero meta-pipeline leakage, zero banned vocabulary or filler phrases, Tier-2 word caps, em-dash limits, zero informal exclamation marks or unrounded `6+`-sig-fig dumps, zero straight ASCII double quotes, varied section openers, natural sentence cadence, zero flattened subscripts/superscripts (`m2`, `CO2`, `R2`), zero contractions, and zero method misspellings.
