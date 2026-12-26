# Section 5: Non-Technical Closing Deliverable, References, and Report on Use of AI

> **Scope**: Closing deliverables covering (1) prompt-triggered standalone **Executive Memo, Stakeholder Letter, or Non-Technical Magazine Article / Practical Guide** (`62%` observed rate), (2) mandatory verified **IEEE References** (`92%`), and (3) trigger-based **Report on Use of AI** (strictly post-25-page appendix).

## 1. Role, Judge Effect, and Boundary Contract

- **Core Role**: Translate quantitative optima into plain, decision-ready actions tailored to the prompt's non-technical audience (when requested), verify scholarly provenance via authentic IEEE references, and satisfy COMAP AI disclosure rules cleanly.
- **Intended Judge Effect**: Judges immediately spot teams that paste raw equations or variable symbols into a requested Memo, Letter, or Magazine Article. A clean standalone page written in the recipient's register whose headline numbers match the body verbatim demonstrates complete practical command.
- **Deliberate Omissions**: Keep display equations, Greek/indexed symbols, and solver jargon strictly out of non-technical deliverables; exclude every unverified citation outside `verified_refs.json`; place `Report on Use of AI` strictly after `\label{LastMainPage}`.

## 2. Inbound and Outbound Handoffs

- **Inbound (from Sections 3 & 4)**: Imports finalized optimal policies, risk baselines, and sensitivity monitoring margins verbatim from Section 3 tables and Section 4 Sensitivity.
- **Outbound (to Final Compilation)**: Verifies `100%` of `\bibitem` entries exist in `verified_refs.json` and are cited in body prose, and confirms `\label{LastMainPage}` sits on or before Page 25.

## 3. Three Empirically Observed Non-Technical Formats (`Trigger-Based`)

Include a standalone non-technical deliverable **only when requested by the contest prompt**, and pass `--expect-memo` to `audit_mcm_paper.py`. Match the exact audience format requested:

| Format Archetype | Target Audience | Layout & Structural Blueprint |
| :--- | :--- | :--- |
| **1. Executive Memorandum** | Municipal council, mayor, commission, or regulatory agency | Standalone 1-page `mcmmemo` (`82%–95%` fill): Header (`To:`, `From: Team #`, `Date:`, `Subject:` + hairline rule) -> Quantified Risk Baseline (`60–90 w`) -> `3–4` numbered bold Action Measures (`Concrete Lever -> Exact Model Impact`) -> Phased Rollout & Sign-Off. |
| **2. Formal Stakeholder Letter** | Corporate director, federation committee, industry users, coaches, or publication editor | Standalone 1-page formal letter (`82%–95%` fill): Date & Salutation (`Dear [Recipient],`) -> Context & Headline Finding (`65–90 w`) -> `3–4` tailored recommendations anchored in exact body metrics -> Adoption Benefits/Caveat & Formal Sign-Off. |
| **3. Non-Technical Magazine Article / Practical Guide** | General readers, trade-magazine audience, athletes, or race directors | Standalone `1–2` pages (`85%–95%` fill): Clean editorial masthead & subtitle -> Engaging plain-language lead -> `3–4` scannable bold subheadings with quantified rules of thumb + compact quick-reference table or concise field-reference visual (when space allows) -> Practical Takeaway. |

> **Factual Accuracy Gate in Closing Deliverables**: Verify every corpus descriptor (e.g., total cleaned records vs. verified subset), hazard/turn coordinate, and split-time baseline inside the Memo, Letter, or Guide matches Section 3 and the source facts verbatim without silent relabeling.

## 4. Language Style Profile

| Dimension | Section 5 Target Standard |
| :--- | :--- |
| **Register & Tone** | **Memo/Letter**: Respectful, concise, decision-oriented civic/executive prose. **Magazine Article / Guide**: Accessible, concrete journalism or coaching prose—vivid yet strictly grounded in computed facts. |
| **Person & Tense** | Direct audience address (`your committee`, `operators should`, `builders can`) paired with first-person plural (`our analysis shows`, `we recommend`); **present and modal future tense** (`reduces`, `will protect`, `should phase in`). |
| **Sentence Structure** | Action-first imperative headers (`1. Enforce a Peak Daily Cap of 13,993 Visitors:`) paired directly with plain-language quantified outcomes; zero equation dumps. |
| **Positive Vocabulary** | *prioritize, phase in, reduce peak risk by X%, protect, actionable threshold, operational margin*. |

## 5. Cross-Topic Positive Exemplar

> ***1. Enforce a Peak-Season Daily Cap of 13,993 Visitors:*** *Coordinated berth scheduling trims peak daily loads by 37.3% below unconstrained demand, raising ecological resilience by 34.8% while sustaining \$195,600 per day in surcharge revenue for habitat maintenance.*

## 6. Verified IEEE References, AI Report, and Binary Checkable Audit Checklist

- **References (`0.7–1.2 pages`, Mandatory Core)**: `8–18` authentic IEEE-numbered entries (`[1] A.~Author, ``Title,'' \textit{Journal}, vol.~V, no.~N, pp.~P1--P2, Year.`). Record every source (including external photo credits and cartographic basemap credits) in `verified_refs.json` so `audit_mcm_paper.py` verifies `100%` provenance and `100%` in-text citation coverage.
- **Report on Use of AI (`Trigger-Based`, Post-25-Page Appendix)**: If generative AI tools were used, start on a fresh page strictly **after** `\label{LastMainPage}`, disclosing tool name/version, concise query purpose, and independent verification performed. Omit cleanly when no AI tools were used.

- [ ] Non-technical deliverable matches the exact prompt format (Memo, Letter, or Magazine Article / Practical Guide), sits inside Page 25, and fills `82%–95%` cleanly with zero display equations.
- [ ] Every headline metric in the closing deliverable matches Section 3 and Page 1 verbatim.
- [ ] `References` contains `8–18` authentic IEEE entries with `100%` coverage in `verified_refs.json` and `100%` in-text citation (`0` undefined `\cite`, `0` uncited `\bibitem`).
- [ ] `\label{LastMainPage}` marks Page `<= 25`, and `Report on Use of AI` (if applicable) starts strictly after `\label{LastMainPage}`.
