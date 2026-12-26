# Section 1: Introduction, Problem Restatement, and Our Work

> **Scope**: Applies solely to Section 1 (**Pages 3–4/5; empirical span `1.8–2.6 pages`**). Establishes verifiable domain stakes, distills contest requirements into numbered modeling tasks, optionally contrasts prior literature, and anchors the paper with a pure-2D Master Workflow diagram.

## 1. Role, Judge Effect, and Boundary Contract

- **Core Role**: Convert an open-ended contest brief into a disciplined mathematical problem specification and visual architecture roadmap.
- **Intended Judge Effect**: Signals immediately that the team understood every primary and secondary prompt requirement (including sensitivity, cross-context transfer, or stakeholder deliverables) and designed an interlocked framework rather than isolated ad-hoc pieces.
- **Deliberate Omissions**: Defer formal assumptions (`Section 2`), notation tables (`Section 3`), governing equations, calibrated parameter values, and final numerical findings (`Section 3+` and Page 1 Summary).

## 2. Inbound and Outbound Handoffs

- **Inbound (from Page 1–2)**: Opens Page 3 cleanly after `Contents`, preserving identical model names and task order.
- **Outbound (to Sections 2–5)**: Every numbered item in `1.2 Restatement` becomes an exact heading contract for Core Modeling sections and closing deliverables; every stage drawn in `Our Work` maps 1-to-1 onto downstream section order.

## 3. Subsection Specifications, Empirical Triggers, and Visual Rules

### 1.1 Problem Background (`100%` Mandatory Core; `160–280 words`, 2–3 paragraphs)
- Ground urgency in concrete, verifiable empirical facts from the prompt or verified public statistics (incident counts, capacity deficits, ecological thresholds, dataset scope).
- **Sourced Context Visual (`0–1` Figure, Strongly Recommended for Tangible/Spatial Topics)**: When the prompt involves a physical object, biological species, geographic basin, urban site, or platform interface, embed one authentic cited real-world photograph, platform exemplar, or regional locator+detail map (`0.42–0.65\textwidth`) using `frame_context_photo()` or `plot_locator_and_detail_map()`. Register in `figure_manifest.json` with `[k]` citation in caption and `verified_refs.json`.

### 1.2 Restatement of the Problem (`96%` Mandatory Core; `120–220 words`)
- Paraphrase (never copy verbatim) every contest requirement into a 1-sentence lead-in followed by **3–5 bold-titled numbered deliverables** mapping 1-to-1 onto Sections 3–5, explicitly capturing generalization, sensitivity, and Memo/Letter/Article tasks when prompted.

### 1.3 Literature Context (`31%` Trigger-Based; `130–220 words`)
- **Selection Condition**: Include when contrasting `2–3` established modeling paradigms directly justifies your framework; omit cleanly on pure first-principles physical derivations where background physics suffices.
- Cite `4–8` verified entries from `verified_refs.json` using the concise stem: **`[Prior paradigm/authors] + [method] + [capability] + [unaddressed gap resolved here]`**.

### 1.4 (or 1.3) Our Work + Master Workflow (`92%` Mandatory Core; `120–180 words` + Workflow SVG)
- Trace how data inputs, core sub-models, validation checks, and closing deliverables interlock sequentially without prematurely revealing numerical answers.
- **Master Workflow Figure**: Run dual-track reference search (structure + visual/icon references cached in `drafts/refs/<fig_stem>/`, pausing for user choice unless unattended mode is explicitly authorized), write the direction-free pure logic list in `drafts/visual_audit_log.md`, build `2–3` structural candidates via the matching pure-2D track builder (`build_track_a_workflow()`, `build_track_b_workflow()`, `build_track_c_workflow()`, `build_track_d_workflow()`, `build_track_e_workflow()`, or `build_track_f_workflow()`), compare in grayscale, log all four visual self-checks in `drafts/visual_audit_log.md`, export `.svg`/`.pptx`/`.drawio` via `export_diagram_bundle()`, and verify exit code 0 via `render_and_audit_figure.py`.

## 4. Language Style Profile

| Dimension | Section 1 Target Standard |
| :--- | :--- |
| **Register & Person** | Objective third-person framing in `1.1` and `1.3`; active first-person plural (`We decompose`, `Figure 2 outlines`) in `1.2` and `1.4`. |
| **Tense** | **Present tense** for enduring domain realities and paper roadmap; **past tense** for historical events and prior published studies. |
| **Sentence & Paragraph Rhythm** | Funnel progression in `1.1` (concrete empirical fact -> core tension -> modeling need); parallel active verb phrases across `1.2` items (`Formulate...`, `Optimize...`, `Validate...`). |
| **Observed Transitions** | `However`, `To address`, `According to`, `Based on`, `Specifically`, `As shown in Figure ...`. |

## 5. Cross-Topic Positive Exemplar

> *Empirical records document 38 deep-water vessel incidents since the turn of the century, illustrating the narrow survival window during underwater search operations [1]. Because ocean currents vary spatially and vessel endurance degrades rapidly, rescue teams must couple drift forecasting with constrained search allocation. To address this operational challenge, we decompose the problem into four coupled tasks.*

## 6. Binary Checkable Audit Checklist

- [ ] `1.1 Problem Background` opens with verified empirical facts (`160–280 w`) and embeds a cited real photo, exemplar, or real geographic map when the topic is tangible or spatial.
- [ ] `1.2 Restatement` distills every contest requirement into `3–5` parallel numbered deliverables matching downstream headings 1-to-1.
- [ ] `1.3 Literature Context` (if triggered) cites `4–8` verified sources and clarifies the exact gap bridged.
- [ ] The Master Workflow completes dual-track reference caching (`drafts/refs/`), compares `2–3` pure-2D structural candidates logged in `drafts/visual_audit_log.md`, ships `.svg`/`.pptx`/`.drawio`, passes `render_and_audit_figure.py` (exit 0), and uses direction-free analytical prose afterward.
- [ ] Zero assumptions, symbol tables, equations, or final numerical outcomes leak into Section 1.
