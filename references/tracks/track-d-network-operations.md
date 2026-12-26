# Track D Profile: ICM Operations Research, Multi-Layer Networks, and System Resilience

Load this profile alongside `references/sections/` for **ICM Problem D** across any contest year (multi-layer infrastructure networks, multi-agent interaction graphs, enterprise/organizational governance systems, disruption and shock propagation, optimal network control or upgrade allocation, multi-stakeholder equity, and executive memos/letters).

## 1. Track D System Scope Matrix and Modeling Narrative Arc

Track D spans three structural system archetypes—match the mathematical tuple to the prompt without forcing urban-transport jargon onto non-transport problems:

| Track D Archetype | Representative Domains | Canonical Graph / System Formulation |
| :--- | :--- | :--- |
| **Physical Infrastructure Networks** | Urban transport, bridges, transit hubs, multi-lake waterways, power grids | Weighted directed/multi-layer graph $\mathcal{G}_M = (\mathcal{N}, \mathcal{E}, \mathcal{M})$ with Wardrop/BPR/shortest-path or reservoir flow conservation |
| **Multi-Agent Interaction Graphs** | Sports passing networks, supply chains, trade/SDG indicator webs | Directed weighted passing/dependency graph $W_{ij}$ with centrality, clustering, Markov transition matrices, and motif/triad tests |
| **Organizational & Governance Systems** | Enterprise data maturity, port/hospital information architecture, multi-pillar prioritization | Hierarchical indicator-pillar network (AHP-EWM-TOPSIS) coupled with budget-constrained LP/MIP, System Dynamics causal loops, and rule mining (Apriori) |

1. **Formal System & Flow Formulation**: Represent the physical, interactive, or organizational system cleanly via the matching tuple above. Ground weights, flow balances, or maturity scores in canonical operations-research equations.
2. **Shock / Disruption or Deficit Diagnosis**: Evaluate system vulnerability or capability gaps explicitly—either by severing/perturbing critical edges/nodes (infrastructure collapse, inflow shock, tactical switch) or by benchmarking pillar deficits against target maturity tiers. Quantify concrete cascade metrics (`+%` rerouted surge, `\Delta E` network efficiency loss, deficit gap, or transition entropy).
3. **Optimal Intervention & Control Design**: Formulate a concrete network-level upgrade, routing/control algorithm, or budget-constrained priority allocation (e.g., spatial clustering + MST hub placement, multimodal corridor optimization, dynamic reservoir control, or LP/MIP pillar upgrade), accounting explicitly for transient implementation costs or constraints.
4. **Explicit Multi-Stakeholder Disaggregation**: Disaggregate benefits, costs, and distributional equity (e.g., Gini coefficient, accessibility index, user/sector/role impact) across every key stakeholder group named in the prompt rather than reporting only aggregate averages.
5. **Resilience / Cross-Scale Validation & Prompt-Triggered Executive Deliverable**: Test robustness across scale/speed/threshold perturbations, and close with a standalone 1-page **Executive Memorandum or Stakeholder Letter** whenever requested by the prompt.
6. **Target Quantitative Density**: `15–38` network/control/optimization equations, `8–16` clean 2D spatial/network/governance/equity visuals (zero distorted 3D extruded bar charts!), `4–7` crisp booktabs tables, plus Memo/Letter when triggered.

## 2. Track D Unified Academic Palette (`urban_infrastructure`)

Apply one crisp operations-and-infrastructure palette across all figures (strictly muted, non-neon):
- **Primary Ink (Asphalt Navy)**: `#1F3A52` (baseline network, pre-intervention benchmarks, structural frames)
- **Secondary Ink (Civic Teal)**: `#2A7F8E` (proposed network upgrades, control stabilization, equity gains)
- **Warning Ink (Muted Signal Ochre)**: `#B8742A` (rerouted corridors, transient construction/shock zones)
- **Critical Ink (Alert Rust)**: `#A23B32` (severed link, critical bottleneck, high-risk hotspots)
- **Neutral Concrete**: `#7A8694` / `#E9EEF2` (secondary background web, reference axes)
- **Network Criticality Colormap**: `YlOrRd` or `cividis` (sequential edge load/criticality encoding).

## 3. Track D Master Workflow and Signature Figure Taxonomy

| Paper Location | Figure Role & Non-Color Archetype | Toolkit Function |
| :--- | :--- | :--- |
| **Section 1.1 (`Background`) / GIS** | **Real City / Basin / Harbor Locator + Detail Cartographic Map**: Authentic georeferenced regional locator + street/hydrologic/satellite imagery map grounding network topology in real geography. | `mcm_media_and_map_kit.py`: `plot_locator_and_detail_map()`, `plot_geo_basemap()`, `frame_context_photo()` |
| **Section 1.4 (`Our Work`)** | **4-Stage Continuous Snake-Flow Cascade (SVG)**: Four clean stage enclosures (`I -> II ↓ III -> IV`) with strictly continuous reading flow (lower-row right-to-left stages order internal sub-cards right-to-left to eliminate backtracking) and zero disconnected generic placeholder icons. | `mcm_svg_kit.py`: `build_track_d_workflow()` |
| **Network Baseline & Shock** | **Pre- vs. Post-Shock Weighted Network Topology Map (Matplotlib)**: Side-by-side spatial/topological graph encoding edge utilization via both line width and sequential `YlOrRd` ink, explicitly marking severed/shocked links and rerouted corridors. | `mcm_mpl_kit.py`: `plot_track_d_network_disruption()` |
| **Clustering & Hub Upgrade** | **Spatial Cluster + Priority Hub Scatter & 2D Paired Bars (Matplotlib)**: Left panel maps clustered nodes and priority upgrade hubs; right panel compares Pre vs. Post corridor metrics via crisp 2D horizontal bars (never 3D extruded bars). | `mcm_mpl_kit.py`: `plot_track_d_cluster_and_bars()` |
| **Interventions & Equity** | **Multi-KPI Pre/Post Delta Bars + Lorenz-Gini Equity Curve (Matplotlib)**: Left panel shows 2D horizontal paired KPI bars with exact `%` delta annotations; right panel displays Lorenz equity improvement (`Gini` contraction) or stakeholder welfare split. | `mcm_mpl_kit.py`: `plot_track_d_equity_and_impact()` |
| **Thresholds & Recovery** | **Nonlinear Capacity Phase-Transition + Transient Recovery Dynamics (Matplotlib)**: Left panel pinpoints the critical utilization/allocation threshold where congestion or risk accelerates; right panel tracks efficiency recovery `E(t)` over implementation months. | `mcm_mpl_kit.py`: `plot_track_d_threshold_and_recovery()` |

## 4. Track D Required Booktabs Table Schemas

1. **Table 1 (`Notations`)** + **Table 2 (`Network & Operational Data Sources`)**: `Dataset | Granularity | Key Fields | Modeling Role`.
2. **Pre- vs. Post-Shock Corridor / Node Impact Table**: `Node / Link | Baseline Metric | Post-Shock Metric | Utilization | $\Delta\%$`.
3. **Intervention KPI & Cost-Benefit Summary Table**: `KPI Metric | Pre-Intervention | Post-Intervention | $\Delta\%$`.
4. **Stakeholder Distributional Matrix** (optional compact summary): `Stakeholder Group | Primary Channel | Quantified Impact`.

## 5. Track D Visual Clearance and Positive vs. Prohibited Craft

- **Label Clearance Rule**: On log-scale corridor impact lollipop plots and spatial maps, pad numeric labels cleanly away from markers (`>= 7 pt` gap or log-scale multiplier), park callouts via `place_callout_clear()`, and guard threshold-adjacent bar labels via `label_bars_clear()`.
- **Positive Track D Exemplar**: *"Severing Link (37, 39) reduces regional closeness centrality by 35.7% at external Node 39 while diverting +14.0% commuter volume onto the parallel tunnel; Table 4 disaggregates these shifts across commuters, freight operators, and municipal planners."*
