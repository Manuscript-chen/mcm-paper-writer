#!/usr/bin/env python3
"""SciFigureStudio Bridge for MCM/ICM Track B Schematics (Dual-Mode: auto | human).

Provides read-only integration with SciFigureStudio (`app/style_profiles/mcm.json`
and asset catalogs when available via `--studio-dir` or `SCIFIGURE_STUDIO_DIR`),
clean built-in canonical fallback tokens when running headless, 4-step pre-drawing
documentation (`01/02/03`), SciFigureStudio-compatible canvas specs
(`drafts/studio_specs/<stem>.studio.json`), strict human-mode hard stops,
deterministic unattended auto-selection, 600-DPI audit checks, and
`figure_manifest.json` registration.

Usage:
    python scripts/scifigure_bridge.py --workdir <dir> --fig-stem fig_workflow \
        --title "Coupled Modeling Architecture" --track A --mode human --stage plan

    python scripts/scifigure_bridge.py --workdir <dir> --fig-stem fig_workflow \
        --title "Coupled Modeling Architecture" --track A --mode auto --stage full \
        --build-schematic
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
from html import escape
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent

CANONICAL_MCM_PROFILE: Dict[str, Any] = {
    "id": "mcm",
    "label": "MCM/ICM English Figures",
    "shortLabel": "MCM",
    "language": "en",
    "description": (
        "Outstanding MCM/ICM English figures: serif/sans hierarchy, "
        "2-3 muted inks, composite data/maps."
    ),
    "preferredFonts": {
        "heading": "Times New Roman",
        "body": "Arial",
        "math": "Times New Roman",
    },
    "palette": {
        "primary": "#1e3a5f",
        "secondary": "#2f6f7e",
        "accent": "#c05621",
        "neutral": "#475569",
        "bgTint": "#f8fafc",
        "ratio": "76% white/neutral, 16% primary+secondary, 8% accent",
    },
    "preferredAspect": "1.45:1 ~ 1.80:1",
    "densityLimit": {
        "maxWordsPerBox": 14,
        "minWhitespacePct": 24,
        "maxBorderedBoxes": 6,
    },
    "searchJournalHints": [
        "Nature Communications",
        "Science Advances",
        "PLOS ONE",
        "PNAS",
    ],
    "rules": [
        "Use concise academic English (Sentence case); omit top titles already in the LaTeX caption.",
        "Mark composite panels with (a), (b), (c) and align paired panels on shared baselines.",
        "Distinguish observations, simulations, and policy scenarios via line style, markers, and grayscale contrast.",
        "Use real map_tile basemaps for spatial problems and unify crop/tone across photo insets.",
    ],
    "pitfalls": [
        "Keep palettes muted and grayscale-clear.",
        "Use map_tile for geographic basemaps.",
    ],
}

PAPER_DIR_WORDS_RE = re.compile(
    r"\b(?:on\s+the\s+(?:left|right|top|bottom)|left[- ]side|right[- ]side|"
    r"top[- ]left|top[- ]right|bottom[- ]left|bottom[- ]right|upper[- ]left|lower[- ]right)\b",
    re.I,
)

BUILTIN_VISUAL_TOKENS: List[Dict[str, str]] = [
    {"asset_id": "mcm_tok:data_stack", "source_lib": "mcm_svg_kit", "name": "Data Stack Ledger", "category": "data", "recommended_size": "64x52 px", "color_semantic": "neutral"},
    {"asset_id": "mcm_tok:gear_solver", "source_lib": "mcm_svg_kit", "name": "Solver Mechanism Gear", "category": "solver", "recommended_size": "48x48 px", "color_semantic": "primary"},
    {"asset_id": "mcm_tok:wave_field", "source_lib": "mcm_svg_kit", "name": "Continuous Field Profile", "category": "physics", "recommended_size": "68x44 px", "color_semantic": "secondary"},
    {"asset_id": "mcm_tok:network_graph", "source_lib": "mcm_svg_kit", "name": "Coupled Network Topology", "category": "network", "recommended_size": "60x48 px", "color_semantic": "primary"},
    {"asset_id": "mcm_tok:balance_tradeoff", "source_lib": "mcm_svg_kit", "name": "Multi-Objective Tradeoff Scale", "category": "decision", "recommended_size": "54x48 px", "color_semantic": "accent"},
    {"asset_id": "mcm_tok:shield_policy", "source_lib": "mcm_svg_kit", "name": "Constraint Governance Shield", "category": "policy", "recommended_size": "46x52 px", "color_semantic": "secondary"},
]

TRACK_DEFAULTS: Dict[str, List[str]] = {
    "A": ["Physical Inputs -> Governing PDE/ODE Solver -> Spatial-Temporal Field", "Spatial-Temporal Field -> Residual Calibration -> Parameter Update"],
    "B": ["Decision Space -> Integer/Combinatorial Optimizer -> Allocation Schedule", "Allocation Schedule -> Constraint Audit -> Feasibility Feedback"],
    "C": ["Raw Empirical Panel -> Feature Engineering -> Predictive Ensemble", "Predictive Ensemble -> Out-of-Sample Validation -> Policy Insight"],
    "D": ["Network Topology -> Flow-Capacity Optimizer -> Routing Resilience", "Routing Resilience -> Disruption Stress Test -> Bottleneck Mitigation"],
    "E": ["Ecological Indicators -> Coupled Sustainability Index -> Intervention Plan", "Intervention Plan -> Stakeholder Equity Check -> Adaptive Adjustment"],
    "F": ["Policy Levers -> Institutional Simulation -> Impact Scorecard", "Impact Scorecard -> Sensitivity Stress Test -> Governance Memo"],
}

LIFE_SCIENCE_TOKENS = frozenset({
    "cell", "cells", "gene", "genes", "genetic", "dna", "rna", "protein", "proteins",
    "fungi", "fungus", "bacteria", "bacterial", "virus", "viral", "species", "ecology",
    "ecological", "ecosystem", "ecosystems", "leaf", "leaves", "forest", "forests",
    "crop", "crops", "fish", "bird", "birds", "animal", "animals", "human", "humans",
    "brain", "heart", "blood", "neuron", "neurons", "clinic", "clinical", "vaccine",
    "hospital", "food", "soil", "ocean", "reef", "insect", "insects", "arthropod",
    "wildlife", "habitat", "biome", "trophic", "predator", "prey", "biology",
    "biological", "biomedical", "organism", "medical", "disease", "epidemic",
})

NON_BIO_BLOCK_RE = re.compile(
    r"(?:^bio_|_bio_|biofull:|biohazard|dna|rna|microscope|antibody|isotope|"
    r"skeleton|bone|forearm|organ|cell|virus|bacteria|fungi|neuron|beaker)",
    re.I,
)

VALID_SOURCE_TYPES = frozenset({
    "prompt_original",
    "real_photo",
    "real_map",
    "data_plot",
    "schematic_svg",
})

SOURCE_TYPE_ALIASES: Dict[str, str] = {
    "matplotlib_plot": "data_plot",
    "mpl_plot": "data_plot",
    "plot_mpl": "data_plot",
    "matplotlib": "data_plot",
    "plot": "data_plot",
    "chart": "data_plot",
    "figure_plot": "data_plot",
    "svg": "schematic_svg",
    "schematic": "schematic_svg",
    "diagram": "schematic_svg",
    "diagram_svg": "schematic_svg",
    "photo": "real_photo",
    "photograph": "real_photo",
    "map": "real_map",
    "georeferenced_map": "real_map",
    "prompt_figure": "prompt_original",
    "original": "prompt_original",
}


def _normalize_source_type(source_type: str) -> str:
    raw = str(source_type or "").strip().lower()
    norm = SOURCE_TYPE_ALIASES.get(raw, raw)
    if norm not in VALID_SOURCE_TYPES:
        raise ValueError(
            f"Unknown source_type '{source_type}'. Expected one of {sorted(VALID_SOURCE_TYPES)}."
        )
    return norm


STUDIO_SCAN_SKIP_DIRS = frozenset({
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "appdata",
    "$recycle.bin",
    ".gemini",
    ".vscode",
    "dist",
    "build",
})

TRACK_TEMPLATE_AFFINITY: Dict[str, Tuple[str, ...]] = {
    "A": (
        "mcm_ode_sir_compart", "vis_iso_3deck", "vis_material_cutaway", "vis_sankey_energy",
        "lens_multi_scale", "path_sensor_daq", "iso_remote_sensing_inv", "flow_kalman_recursive",
        "mcm_cld_feedback", "vis_zoom_lens", "mcm_4q_master_framework",
    ),
    "B": (
        "flow_nsga2_pareto", "flow_ga_evolution", "flow_pso_swarm", "flow_dp_bellman",
        "flow_sa_tabu_hybrid", "mcm_lrp_spatial", "mcm_moo_tradeoff", "mcm_disaster_dispatch",
        "vis_pareto_quadrant", "mcm_4q_master_framework", "flow_cumcm_6step",
    ),
    "C": (
        "flow_data_fe_pipeline", "flow_bayesian_infer", "flow_active_learning", "flow_monte_carlo_sim",
        "arch_transformer_encdec", "arch_gnn_message_pass", "lens_black_white_box", "lens_causal_window",
        "diag_causal_dag", "mcm_topsis_entropy", "mcm_4q_master_framework",
    ),
    "D": (
        "mcm_supply_chain_net", "mcm_traffic_congestion", "mcm_ies_cchp_topo", "iso_v2x_smart_traffic",
        "iso_sagin_coverage", "iso_urban_microgrid_3d", "arch_gnn_message_pass", "arch_microservice_bus",
        "rad_hub_spoke_star", "vis_dual_track_braid", "mcm_4q_master_framework",
    ),
    "E": (
        "mcm_carbon_scenarios", "mcm_eco_water_alloc", "mcm_cld_feedback", "rad_eco_symbiosis",
        "vis_sankey_energy", "iso_urban_microgrid_3d", "iso_remote_sensing_inv", "flow_cellular_automata",
        "mcm_moo_tradeoff", "vis_before_after", "mcm_4q_master_framework",
    ),
    "F": (
        "mcm_evo_game_stackelberg", "rad_dual_ring_gov", "lens_gov_mirror", "mcm_ahp_hierarchy",
        "mcm_topsis_entropy", "flow_monte_carlo_sim", "diag_causal_dag", "lens_causal_window",
        "mcm_4q_master_framework", "rad_pentagon_web", "diag_pyramid_4tier",
    ),
}

BIO_TEMPLATE_IDS = frozenset({
    "vis_gene_circuit",
    "vis_clinical_cohort",
    "vis_screening_funnel",
    "vis_lab_pathway",
    "arch_fed_medical_privacy",
    "path_microscopy_seg",
    "path_hci_crossover",
})

TEMPLATE_CAT_METADATA: Dict[str, Tuple[str, str, str, bool]] = {
    "mcm_cumcm": (
        "Multi-stage mathematical modeling workflow with structured equation and evaluation corridors",
        "Mode 1 (thin stage dividers) + Mode 2 (whitespace alignment)",
        "Flat-matte execution nodes, orthogonal 5-tier connectors, compact metric callouts",
        True,
    ),
    "flowchart": (
        "Directional algorithmic pipeline with explicit convergence test and iterative return lane",
        "Mode 1 (thin vertical partitions) + outer dashed feedback return channel",
        "Rounded process blocks, decision diamonds, solid primary flow + dashed feedback arrows",
        True,
    ),
    "architecture": (
        "Layered system architecture linking input encoders, governing core, and output decoders",
        "Mode 2 (frameless horizontal bands) + Mode 4 (companion validation strip)",
        "Modular subsystem blocks, bus connectors, aligned port anchors, crisp parameter badges",
        True,
    ),
    "isometric": (
        "Multi-tier spatial stratum diagram coupling physical/macro layers to model abstractions",
        "Mode 3 (thin strata dividers + edge strip) + aligned vertical projection leaders",
        "Stratified planes, planar vector devices, vertical inter-layer transfer arrows",
        False,
    ),
    "radial": (
        "Central governing hub radiating coupled drivers, constraints, and evaluation sectors",
        "Mode 2 (frameless radial symmetry) + Mode 4 (outer quantitative indicator ring)",
        "Focal core hub, radial orthogonal spokes, balanced outer domain modules",
        True,
    ),
    "pathway": (
        "Coupled transfer pathway tracking conserved flows, bottlenecks, and stage outputs",
        "Mode 1 (sequential stage rules) + proportional channel bands",
        "Directional transfer lanes, junction nodes, quantitative state markers",
        True,
    ),
    "lens": (
        "Comparative side-by-side or macro-to-micro zoom partition isolating focal mechanism",
        "Mode 3 (split comparison divider) + Mode 5 (external local zoom inset)",
        "Split baseline/intervention panels, dashed magnification leaders, focal inset",
        False,
    ),
    "diagram": (
        "Hierarchical conceptual taxonomy and causal dependency graph with crisp tiers",
        "Mode 2 (whitespace tiering) + minimal structural connectors",
        "Ordered hierarchy nodes, directed causal arcs, non-overlapping tier labels",
        False,
    ),
    "roadmap": (
        "Phased validation roadmap connecting theoretical formulation to empirical stress tests",
        "Mode 1 (milestone columns) + horizontal phase progression rail",
        "Aligned phase lanes, deliverable checkpoints, cross-stage verification arrows",
        True,
    ),
}

TRACK_SPECIMEN_CATS: Dict[str, Tuple[str, ...]] = {
    "A": ("climate_sci", "energy_city", "hardware", "spatial_air"),
    "B": ("ai_algo", "hardware", "energy_city", "cs_edge_ai"),
    "C": ("ai_algo", "cs_edge_ai", "hardware", "hci_home"),
    "D": ("energy_city", "spatial_air", "hardware", "cs_edge_ai"),
    "E": ("climate_sci", "energy_city", "spatial_air", "hardware"),
    "F": ("ai_algo", "energy_city", "hci_home", "cs_edge_ai"),
}

ACRONYM_MAP: Dict[str, str] = {
    "mcm": "MCM",
    "cumcm": "CUMCM",
    "ode": "ODE",
    "pde": "PDE",
    "sir": "SIR",
    "cld": "CLD",
    "ahp": "AHP",
    "topsis": "TOPSIS",
    "ies": "IES",
    "cchp": "CCHP",
    "lrp": "LRP",
    "moo": "MOO",
    "ga": "GA",
    "pso": "PSO",
    "nsga2": "NSGA-II",
    "sa": "SA",
    "rl": "RL",
    "dp": "DP",
    "fe": "FE",
    "gnn": "GNN",
    "vlm": "VLM",
    "rag": "RAG",
    "vla": "VLA",
    "ha": "HA",
    "iot": "IoT",
    "v2x": "V2X",
    "sagin": "SAGIN",
    "nn": "NN",
    "dag": "DAG",
    "daq": "DAQ",
    "wbs": "WBS",
    "nsfc": "NSFC",
    "hci": "HCI",
    "4q": "Four-Quadrant",
    "3d": "3D",
    "3deck": "Three-Tier",
    "3tier": "Three-Tier",
    "4stage": "Four-Stage",
    "4tier": "Four-Tier",
    "5layer": "Five-Layer",
    "6step": "Six-Step",
    "2axis": "Dual-Axis",
    "3col": "Three-Column",
    "gov": "Governance",
    "evo": "Evolutionary",
    "eco": "Ecological",
    "alloc": "Allocation",
    "topo": "Topology",
    "compart": "Compartmental",
    "infer": "Inference",
    "sim": "Simulation",
    "encdec": "Encoder-Decoder",
    "orch": "Orchestration",
    "distill": "Distillation",
    "inv": "Inversion",
    "net": "Network",
    "mat": "Materials",
    "synth": "Synthesis",
    "char": "Characterization",
    "seg": "Segmentation",
    "uni": "Unimodal",
    "multi": "Multimodal",
    "fedavg": "FedAvg",
    "fed": "Federated",
    "dtclain": "Digital-Twin",
    "microgrid": "Microgrid",
    "hetero": "Heterogeneous",
    "lowlatency": "Low-Latency",
}


def _discover_studio_dir(studio_dir: Optional[str] = None) -> Optional[pathlib.Path]:
    """Locate SciFigureStudio read-only directory without hardcoded private paths."""
    if studio_dir is not None and str(studio_dir).strip() != "":
        resolved = pathlib.Path(studio_dir).expanduser().resolve()
        return resolved if (resolved / "app" / "style_profiles" / "mcm.json").is_file() else None

    env_dir = os.environ.get("SCIFIGURE_STUDIO_DIR", "").strip()
    if env_dir:
        resolved = pathlib.Path(env_dir).expanduser().resolve()
        return resolved if (resolved / "app" / "style_profiles" / "mcm.json").is_file() else None

    # Bounded relative ancestor sibling discovery up to 3 ancestor levels and 2 subdir levels
    ancestors: List[pathlib.Path] = []
    cur = SKILL_ROOT
    for _ in range(3):
        nxt = cur.parent
        if nxt == cur or len(nxt.parts) <= 2:
            break
        ancestors.append(nxt)
        cur = nxt

    visited: set[pathlib.Path] = set()
    for anc in ancestors:
        if not anc.is_dir():
            continue
        try:
            children = sorted(anc.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for child in children:
            if not child.is_dir() or child.name.lower() in STUDIO_SCAN_SKIP_DIRS or child.name.startswith("."):
                continue
            c_res = child.resolve()
            if c_res in visited:
                continue
            visited.add(c_res)
            if (c_res / "app" / "style_profiles" / "mcm.json").is_file():
                return c_res
            # Level-2 subdir scan (e.g., ancestor/<group>/<studio>)
            try:
                subs = sorted(c_res.iterdir(), key=lambda p: p.name.lower())
            except OSError:
                continue
            for sub in subs:
                if not sub.is_dir() or sub.name.lower() in STUDIO_SCAN_SKIP_DIRS or sub.name.startswith("."):
                    continue
                s_res = sub.resolve()
                if s_res in visited:
                    continue
                visited.add(s_res)
                if (s_res / "app" / "style_profiles" / "mcm.json").is_file():
                    return s_res
    return None


def _read_json_safe(path: pathlib.Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _scan_studio_catalog_counts(studio_root: pathlib.Path) -> Dict[str, int]:
    assets_dir = studio_root / "app" / "web" / "assets"
    counts: Dict[str, int] = {}
    for key, fname in (
        ("templates_pub", "templates_pub.json"),
        ("bioicons_index", "bioicons_index.json"),
        ("bioicons_pro", "bioicons_pro.json"),
        ("specimens_pro", "specimens_pro.json"),
        ("lucide_pro", "lucide_pro.json"),
        ("photos_cc0", "photos_cc0.json"),
        ("templates_benchmark", "templates_benchmark.json"),
    ):
        p = assets_dir / fname
        if p.is_file():
            raw = _read_json_safe(p)
            if isinstance(raw, list):
                counts[key] = len(raw)
            elif isinstance(raw, dict) and isinstance(raw.get("items"), list):
                counts[key] = len(raw["items"])
    return counts


def load_mcm_style_profile(studio_dir: Optional[str] = None) -> Dict[str, Any]:
    """Load SciFigureStudio's `mcm.json` dynamically (read-only) with clean fallback tokens."""
    profile = json.loads(json.dumps(CANONICAL_MCM_PROFILE))
    studio_root = _discover_studio_dir(studio_dir)
    if studio_root is None:
        profile["_bridge_meta"] = {
            "source": "embedded_canonical_fallback",
            "studio_detected": False,
            "catalog_counts": {},
        }
        return profile

    mcm_file = studio_root / "app" / "style_profiles" / "mcm.json"
    loaded = _read_json_safe(mcm_file)
    if isinstance(loaded, dict):
        for field in (
            "id",
            "language",
            "description",
            "preferredFonts",
            "palette",
            "preferredAspect",
            "densityLimit",
            "searchJournalHints",
            "rules",
            "pitfalls",
        ):
            if field in loaded:
                profile[field] = loaded[field]
        profile["_bridge_meta"] = {
            "source": "studio_mcm_json",
            "studio_detected": True,
            "profile_file": str(mcm_file),
            "catalog_counts": _scan_studio_catalog_counts(studio_root),
        }
    else:
        profile["_bridge_meta"] = {
            "source": "embedded_canonical_fallback",
            "studio_detected": False,
            "catalog_counts": {},
        }
    return profile


def _tokenize_en(text: str) -> List[str]:
    return list(dict.fromkeys(re.findall(r"[a-z]{3,}", text.lower())))


def _derive_ascii_asset_name(raw_name: str, raw_id: str) -> str:
    ascii_name = re.sub(r"[^A-Za-z0-9 _\-/]", " ", raw_name).strip()
    ascii_name = re.sub(r"\s{2,}", " ", ascii_name)
    if len(re.findall(r"[A-Za-z]", ascii_name)) >= 2:
        return ascii_name[:44]
    cleaned_id = re.sub(r"^(?:lu|sp_hw|sp_ai|sp_sci|sp_nat|sp_en|sp|ph|bio)_[a-z0-9]{0,2}_?", "", raw_id, flags=re.I)
    if not re.search(r"[A-Za-z]{2,}", cleaned_id):
        cleaned_id = re.sub(r"^(?:lu|sp|ph|bio)_", "", raw_id, flags=re.I)
    cleaned_id = re.sub(r"[^A-Za-z0-9]+", " ", cleaned_id).strip().title()
    return (cleaned_id or raw_id)[:44]


def _load_ref_provenance(workdir: pathlib.Path) -> Dict[str, Any]:
    prov_path = workdir / "drafts" / "refs" / "ref_provenance.json"
    data = _read_json_safe(prov_path) if prov_path.is_file() else None
    if isinstance(data, dict) and isinstance(data.get("entries"), list):
        return data
    return {"schema": "mcm-ref-provenance-v1", "entries": []}


def _used_catalog_ids_for_other_figs(
    workdir: Optional[pathlib.Path],
    fig_stem: str,
    role: str,
) -> set[str]:
    if workdir is None:
        return set()
    prov = _load_ref_provenance(workdir)
    used: set[str] = set()
    for ent in prov.get("entries", []):
        if not isinstance(ent, dict):
            continue
        if ent.get("fig_stem") != fig_stem and ent.get("role") == role:
            cid = str(ent.get("catalog_id") or "").strip()
            if cid:
                used.add(cid)
    return used


def _upsert_ref_provenance(
    workdir: pathlib.Path,
    fig_stem: str,
    new_entries: Sequence[Dict[str, Any]],
) -> pathlib.Path:
    prov_path = workdir / "drafts" / "refs" / "ref_provenance.json"
    prov_path.parent.mkdir(parents=True, exist_ok=True)
    prov = _load_ref_provenance(workdir)
    kept = [
        ent for ent in prov.get("entries", [])
        if isinstance(ent, dict) and ent.get("fig_stem") != fig_stem
    ]
    kept.extend(new_entries)
    kept.sort(key=lambda e: (str(e.get("fig_stem", "")), str(e.get("role", "")), str(e.get("file", ""))))
    payload = {
        "schema": "mcm-ref-provenance-v1",
        "entries": kept,
    }
    prov_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return prov_path


def _clean_template_venue(raw_venue: str, cat: str) -> str:
    parts = [p.strip() for p in re.split(r"[/|]+", str(raw_venue or ""))]
    ascii_parts: List[str] = []
    for p in parts:
        cleaned = re.sub(r"[^A-Za-z0-9 .\-+&]", " ", p)
        cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" .-+")
        if len(re.findall(r"[A-Za-z]", cleaned)) >= 2:
            ascii_parts.append(cleaned)
    if ascii_parts:
        return " / ".join(dict.fromkeys(ascii_parts))[:48]
    if cat == "mcm_cumcm":
        return "MCM/ICM Benchmark Exemplar"
    return "Peer-Reviewed Scientific Publication"


def _clean_template_name(tpl_id: str, cat: str) -> str:
    raw = re.sub(r"^(?:vis|iso|flow|arch|mcm|road|rad|path|lens|diag|pub)_", "", tpl_id, flags=re.I)
    tokens = [t for t in re.split(r"[_\-\s]+", raw) if t]
    words: List[str] = []
    for tok in tokens:
        low = tok.lower()
        if low in ACRONYM_MAP:
            words.append(ACRONYM_MAP[low])
        else:
            words.append(tok.capitalize())
    label = " ".join(words).strip() or tpl_id
    cat_suffix = {
        "mcm_cumcm": "Modeling Framework",
        "flowchart": "Algorithm Pipeline",
        "architecture": "System Architecture",
        "isometric": "Layered Spatial Architecture",
        "radial": "Radial Mechanism Diagram",
        "pathway": "Coupled Pathway Diagram",
        "lens": "Comparative Zoom Layout",
        "diagram": "Structural Diagram",
        "roadmap": "Validation Roadmap",
    }.get(cat, "Publication Layout")
    if len(words) <= 2:
        return f"{label} {cat_suffix}"[:64]
    return label[:64]


def _extract_thumb_image_spec(thumb: str) -> Tuple[str, Optional[bytes]]:
    """Inspect a template thumb string and return ('png'|'jpg'|'webp'|'svg'|'', raw_bytes)."""
    raw = str(thumb or "").strip()
    if not raw:
        return "", None
    m = re.search(r"data:image/(png|jpeg|jpg|webp);base64,([A-Za-z0-9+/=\s]+)", raw, flags=re.I)
    if m:
        subtype = m.group(1).lower()
        b64_payload = re.sub(r"\s+", "", m.group(2))
        try:
            decoded = base64.b64decode(b64_payload, validate=False)
        except Exception:
            return "", None
        if len(decoded) < 128:
            return "", None
        ext = "jpg" if subtype in ("jpeg", "jpg") else subtype
        return ext, decoded
    if "<svg" in raw.lower():
        n_prims = len(re.findall(r"<(?:path|circle|ellipse|polygon|polyline|line)\b", raw, flags=re.I))
        if n_prims >= 4 and len(raw.encode("utf-8")) > 500:
            return "svg", raw.encode("utf-8")
    return "", None


def _query_studio_structure_templates(
    studio_root: Optional[pathlib.Path],
    fig_stem: str,
    title: str,
    logic_chains: Sequence[str],
    track: str,
    entities: Sequence[str],
    has_feedback: bool,
    no_bioicons: bool = False,
    workdir: Optional[pathlib.Path] = None,
    limit: int = 3,
) -> List[Dict[str, Any]]:
    """Select genuine publication templates from SciFigureStudio templates_pub.json."""
    if studio_root is None:
        return []
    tp_path = studio_root / "app" / "web" / "assets" / "templates_pub.json"
    if not tp_path.is_file():
        return []
    raw_list = _read_json_safe(tp_path)
    if not isinstance(raw_list, list):
        return []

    trk = track.strip().upper()
    query_text = " ".join([fig_stem.replace("_", " "), title, " ".join(logic_chains)])
    query_tokens = set(_tokenize_en(query_text))
    allow_bio = (not no_bioicons) and bool(query_tokens & LIFE_SCIENCE_TOKENS)
    used_ids = _used_catalog_ids_for_other_figs(workdir, fig_stem, "structure")
    affinities = TRACK_TEMPLATE_AFFINITY.get(trk, ())
    affinity_rank = {tid: (len(affinities) - idx) for idx, tid in enumerate(affinities)}

    scored: List[Tuple[float, Dict[str, Any]]] = []
    for tpl in raw_list:
        if not isinstance(tpl, dict):
            continue
        tid = str(tpl.get("id") or "").strip()
        if not tid:
            continue
        ext, raw_bytes = _extract_thumb_image_spec(str(tpl.get("thumb") or ""))
        if not ext or not raw_bytes:
            continue
        if not allow_bio and tid in BIO_TEMPLATE_IDS:
            continue

        cat = str(tpl.get("cat") or tpl.get("layoutCat") or "flowchart").strip().lower()
        venue_clean = _clean_template_venue(str(tpl.get("venue") or ""), cat)
        name_clean = _clean_template_name(tid, cat)
        hay_ascii = " ".join([
            tid.replace("_", " "),
            cat,
            venue_clean,
            name_clean,
            re.sub(r"[^A-Za-z0-9 ]+", " ", str(tpl.get("desc") or "")),
        ]).lower()
        hay_tokens = set(re.findall(r"[a-z]{3,}", hay_ascii))

        score = 10.0
        if tid in affinity_rank:
            score += 6.0 + affinity_rank[tid] * 1.4
        score += sum(3.2 for tok in query_tokens if tok in hay_tokens)
        cat_meta = TEMPLATE_CAT_METADATA.get(cat, TEMPLATE_CAT_METADATA["flowchart"])
        if has_feedback and cat_meta[3]:
            score += 4.0
        if cat in ("mcm_cumcm", "flowchart", "architecture"):
            score += 2.0
        if tid in used_ids:
            score -= 65.0

        # Deterministic per-figure jitter so distinct fig_stems vary naturally even in standalone calls
        jitter_hex = hashlib.sha256(f"{fig_stem}|{tid}".encode("utf-8")).hexdigest()
        score += (int(jitter_hex[:4], 16) / 65535.0) * 1.6

        scored.append((score, {
            "tpl": tpl,
            "tid": tid,
            "cat": cat,
            "venue": venue_clean,
            "name": name_clean,
            "cat_meta": cat_meta,
            "score": round(score, 2),
        }))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["tid"]))
    chosen: List[Dict[str, Any]] = []
    seen_cats: set[str] = set()
    # First pass: encourage distinct layout categories across S1..S3
    for _, item in scored:
        if item["cat"] in seen_cats and len(scored) >= limit * 3:
            continue
        seen_cats.add(item["cat"])
        chosen.append(item)
        if len(chosen) >= limit:
            break
    # Second pass: backfill if category diversity left slots open
    chosen_ids = {c["tid"] for c in chosen}
    for _, item in scored:
        if len(chosen) >= limit:
            break
        if item["tid"] not in chosen_ids:
            chosen_ids.add(item["tid"])
            chosen.append(item)

    anchor_pool = list(entities) if entities else ["Core Model", "Input Drivers", "Validation Outputs"]
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(chosen):
        tpl = item["tpl"]
        cat = item["cat"]
        skeleton_desc, contain_mode, prim_desc, fb_ready = item["cat_meta"]
        tw = int(float(tpl.get("width") or 960))
        th = int(float(tpl.get("height") or 540))
        anchor_ent = anchor_pool[min(idx, len(anchor_pool) - 1)]
        out.append({
            "id": f"S{idx + 1}",
            "catalog_id": item["tid"],
            "name": f"{item['name']} ({item['venue']})",
            "venue": item["venue"],
            "category": cat,
            "source_origin": "scifigure_studio:templates_pub.json",
            "skeleton": f"{skeleton_desc} (exemplar canvas {tw}x{th}, category={cat})",
            "containment_mode": contain_mode,
            "primary_anchor": anchor_ent,
            "primitives": prim_desc,
            "rationale": (
                f"Real publication exemplar `{item['tid']}` ({item['venue']}, `{cat}`) aligns with "
                f"'{title}' ({len(anchor_pool)} core modules, track {trk}) while preserving clear "
                f"reading flow around `{anchor_ent}`."
            ),
            "fit_signals": {
                "feedback_ready": fb_ready,
                "max_boxes": min(6, max(3, len(anchor_pool))),
                "match_score": item["score"],
            },
        })
    return out


def _query_studio_assets_readonly(
    studio_root: Optional[pathlib.Path],
    keywords: Sequence[str],
    limit: int = 6,
    track: str = "A",
    no_bioicons: bool = False,
    geometric_only: bool = False,
    fig_stem: str = "",
    workdir: Optional[pathlib.Path] = None,
) -> List[Dict[str, str]]:
    """Query SciFigureStudio read-only asset JSON packs (real graphic payloads only) with domain gating."""
    if studio_root is None or geometric_only:
        return []
    assets_dir = studio_root / "app" / "web" / "assets"
    tokens = [t.lower() for t in keywords if len(t) >= 3]
    token_set = set(tokens)
    allow_bioicons = (not no_bioicons) and bool(token_set & LIFE_SCIENCE_TOKENS)
    used_ids = _used_catalog_ids_for_other_figs(workdir, fig_stem, "visual")
    trk = track.strip().upper()
    pref_sp_cats = set(TRACK_SPECIMEN_CATS.get(trk, ()))

    if allow_bioicons:
        sources = [
            ("bioicons_pro.json", "bioicons_pro", "64x64 px", "primary", 0.5),
            ("specimens_pro.json", "specimens_pro", "68x54 px", "secondary", 0.35),
            ("lucide_pro.json", "lucide_icons", "36x36 px", "neutral", 0.25),
            ("photos_cc0.json", "photos_cc0", "180x120 px", "primary", 0.15),
        ]
    else:
        sources = [
            ("lucide_pro.json", "lucide_icons", "36x36 px", "neutral", 0.45),
            ("specimens_pro.json", "specimens_pro", "68x54 px", "secondary", 0.35),
            ("photos_cc0.json", "photos_cc0", "180x120 px", "primary", 0.15),
        ]

    matched: List[Tuple[float, Dict[str, str]]] = []
    backfill: List[Tuple[float, Dict[str, str]]] = []

    for fname, lib_name, rec_size, color_sem, lib_bonus in sources:
        p = assets_dir / fname
        if not p.is_file():
            continue
        raw = _read_json_safe(p)
        items = raw if isinstance(raw, list) else (raw.get("items", []) if isinstance(raw, dict) else [])
        for it in items:
            if not isinstance(it, dict):
                continue
            raw_id = str(it.get("id") or "").strip()
            name = str(it.get("name") or it.get("n") or "").strip()
            if not raw_id:
                continue
            # Ensure item actually carries a real extractable graphic payload
            if fname == "lucide_pro.json" and not (isinstance(it.get("p"), str) and len(it["p"]) > 20):
                continue
            if fname in ("specimens_pro.json", "bioicons_pro.json") and not (
                isinstance(it.get("b"), str) and len(it["b"]) > 30 and str(it.get("vb") or "").strip()
            ):
                continue
            if fname == "photos_cc0.json" and not (
                isinstance(it.get("dataUri"), str) and "base64," in it["dataUri"]
            ):
                continue

            cat = str(it.get("category") or it.get("cat") or it.get("c") or "general").strip()
            tags = str(it.get("tags") or it.get("k") or "").strip()
            lic = str(it.get("lic") or it.get("license") or ("ISC" if fname == "lucide_pro.json" else "CC0")).strip()
            aid = raw_id

            if not allow_bioicons:
                if raw_id.lower().startswith("bio_") or NON_BIO_BLOCK_RE.search(f"{aid} {cat} {name} {tags}"):
                    continue

            clean_name = _derive_ascii_asset_name(name, aid)
            if not re.search(r"[A-Za-z]{2,}", clean_name):
                continue

            hay_words = set(re.findall(r"[a-z]+", f"{aid.replace('_', ' ')} {clean_name} {cat} {tags}".lower()))
            kw_score = sum(2.0 for tok in tokens if tok in hay_words)
            cat_bonus = 0.6 if cat in pref_sp_cats else 0.0
            reuse_pen = -30.0 if aid in used_ids else 0.0
            jitter_hex = hashlib.sha256(f"{fig_stem}|{aid}".encode("utf-8")).hexdigest()
            jitter = (int(jitter_hex[:4], 16) / 65535.0) * 0.45

            entry = {
                "asset_id": aid,
                "catalog_id": aid,
                "catalog_file": fname,
                "source_lib": lib_name,
                "source_origin": f"scifigure_studio:{fname}",
                "license": lic,
                "name": clean_name[:44],
                "category": re.sub(r"[^A-Za-z0-9 _\-]", "", cat)[:28] or "general",
                "recommended_size": rec_size,
                "color_semantic": color_sem,
            }
            if kw_score > 0:
                matched.append((kw_score + lib_bonus + cat_bonus + reuse_pen + jitter, entry))
            elif fname in ("lucide_pro.json", "specimens_pro.json"):
                backfill.append((lib_bonus + cat_bonus + reuse_pen + jitter, entry))

    matched.sort(key=lambda pair: (-pair[0], pair[1]["asset_id"]))
    backfill.sort(key=lambda pair: (-pair[0], pair[1]["asset_id"]))

    picked: List[Dict[str, str]] = []
    seen_ids: set[str] = set()
    # Select balanced mix from keyword matches first, then backfill from track-aligned real studio items
    for pool in (matched, backfill):
        for _, item in pool:
            if item["asset_id"] in seen_ids:
                continue
            seen_ids.add(item["asset_id"])
            picked.append(item)
            if len(picked) >= limit:
                return picked
    return picked


def _parse_logic_chains(logic_chains: Sequence[str], track: str) -> List[Tuple[str, str, str]]:
    """Parse `Source -> Action/Payload -> Target` chains cleanly and strip paper-direction words."""
    raw_chains = list(logic_chains) if logic_chains else list(TRACK_DEFAULTS.get(track.upper(), TRACK_DEFAULTS["A"]))
    parsed: List[Tuple[str, str, str]] = []
    for ch in raw_chains:
        cleaned = PAPER_DIR_WORDS_RE.sub("", str(ch)).strip()
        cleaned = re.sub(r"\s{2,}", " ", cleaned)
        parts = [p.strip() for p in re.split(r"\s*(?:->|\u2192)\s*", cleaned) if p.strip()]
        if len(parts) >= 3:
            parsed.append((parts[0], parts[1], parts[2]))
        elif len(parts) == 2:
            parsed.append((parts[0], "transforms into", parts[1]))
        elif len(parts) == 1:
            parsed.append((parts[0], "drives", "Core Model Output"))
    return parsed


def _relation_and_spatial_rule(
    idx: int,
    src: str,
    action: str,
    dst: str,
    entity_order: Optional[Dict[str, int]] = None,
) -> Tuple[str, str, str]:
    low_act = f"{action}".lower()
    is_back_edge = (
        entity_order is not None
        and src in entity_order
        and dst in entity_order
        and entity_order[dst] <= entity_order[src]
    )
    if is_back_edge or any(k in low_act for k in ("feedback", "loop", "return", "re-enter")):
        return (
            "Feedback loop",
            "Outer bottom orthogonal dashed return corridor",
            "Separates iterative correction cleanly from the forward spine without crossing primary nodes",
        )
    low = f"{src} {action} {dst}".lower()
    if any(k in low for k in ("parallel", "compare", "scenario", "branch", "equity", "sensitivity")):
        return (
            "Comparative / parallel branch",
            "Vertically stacked companion lanes with aligned left/right edges",
            "Enables instant visual comparison across scenarios on a shared axis",
        )
    if idx == 0:
        return (
            "Primary sequential spine",
            "Left-to-right main axis with solid primary-weight straight arrows",
            "Matches natural academic reading order and anchors the reader at the model core",
        )
    return (
        "Downstream causal coupling",
        "Horizontal continuation or aligned companion panel with orthogonal connectors",
        "Preserves flow monotonicity (zero flow backtrack) while grouping coupled modules",
    )


def plan_schematic_candidates(
    fig_stem: str,
    title: str,
    logic_chains: Sequence[str],
    track: str = "A",
    style_profile: Optional[Dict[str, Any]] = None,
    studio_dir: Optional[str] = None,
    visual_queries: Optional[Sequence[str]] = None,
    no_bioicons: bool = False,
    geometric_only: bool = False,
    workdir: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate 3 distinct real structural frameworks, >=4 visual candidates, and Doc 3 spatial plan."""
    trk = track.strip().upper()
    profile = style_profile or load_mcm_style_profile(studio_dir)
    studio_root = _discover_studio_dir(studio_dir)
    wd_path = pathlib.Path(workdir).resolve() if workdir else None
    parsed_chains = _parse_logic_chains(logic_chains, trk)

    entities: List[str] = []
    for s, _, d in parsed_chains:
        for ent in (s, d):
            if ent not in entities:
                entities.append(ent)

    entity_order = {ent: i for i, ent in enumerate(entities)}
    has_feedback = any(
        (entity_order.get(d, 999) <= entity_order.get(s, -1))
        or any(k in a.lower() for k in ("feedback", "loop", "return", "re-enter"))
        for s, a, d in parsed_chains
    )

    structures = _query_studio_structure_templates(
        studio_root=studio_root,
        fig_stem=fig_stem,
        title=title,
        logic_chains=logic_chains,
        track=trk,
        entities=entities,
        has_feedback=has_feedback,
        no_bioicons=no_bioicons,
        workdir=wd_path,
        limit=3,
    )
    if not structures:
        # Metadata slots for caller-supplied --structure-refs only (no synthetic wireframes ever written)
        structures = [
            {
                "id": "S1",
                "catalog_id": "external_structure_1",
                "name": "External Reference Layout 1 (Caller-Supplied)",
                "venue": "External Scholarly Exemplar",
                "category": "external",
                "source_origin": "external_caller_ref_required",
                "skeleton": "Left-to-right 3-stage pipeline with dedicated outer dashed feedback channel",
                "containment_mode": "Mode 1 (thin vertical stage dividers) + Mode 2 (whitespace grouping)",
                "primary_anchor": entities[min(1, len(entities) - 1)] if entities else "Core Solver",
                "primitives": "Flat-matte rounded execution nodes, pure-2D data stack, orthogonal 5-tier connectors",
                "rationale": "Awaiting verified external scholarly structure reference via --structure-refs.",
                "fit_signals": {"feedback_ready": True, "max_boxes": min(6, max(3, len(entities)))},
            },
            {
                "id": "S2",
                "catalog_id": "external_structure_2",
                "name": "External Reference Layout 2 (Caller-Supplied)",
                "venue": "External Scholarly Exemplar",
                "category": "external",
                "source_origin": "external_caller_ref_required",
                "skeleton": "Central governing model hub flanked by input drivers and quantitative output strip",
                "containment_mode": "Mode 2 (frameless alignment) + Mode 4 (companion output panel)",
                "primary_anchor": entities[1] if len(entities) > 1 else "Coupled Core Hub",
                "primitives": "Focal core hub, radial orthogonal channels, borderless micro-chart outputs",
                "rationale": "Awaiting verified external scholarly structure reference via --structure-refs.",
                "fit_signals": {"feedback_ready": False, "max_boxes": min(5, max(3, len(entities)))},
            },
            {
                "id": "S3",
                "catalog_id": "external_structure_3",
                "name": "External Reference Layout 3 (Caller-Supplied)",
                "venue": "External Scholarly Exemplar",
                "category": "external",
                "source_origin": "external_caller_ref_required",
                "skeleton": "Top-to-bottom macro-to-micro strata with side zoom callout linked by thin leader lines",
                "containment_mode": "Mode 3 (thin rule + edge strip) + Mode 5 (external local zoom)",
                "primary_anchor": entities[0] if entities else "Macro System Layer",
                "primitives": "Horizontal band dividers, cross-section inset, crisp numeric parameter badges",
                "rationale": "Awaiting verified external scholarly structure reference via --structure-refs.",
                "fit_signals": {"feedback_ready": True, "max_boxes": min(6, max(3, len(entities)))},
            },
        ]

    # Query studio visual catalogs read-only; only use built-in token metadata in --geometric-only planning mode
    query_words = _tokenize_en(" ".join([title, " ".join(logic_chains), " ".join(visual_queries or [])]))
    studio_hits = _query_studio_assets_readonly(
        studio_root,
        query_words,
        limit=6,
        track=trk,
        no_bioicons=no_bioicons,
        geometric_only=geometric_only,
        fig_stem=fig_stem,
        workdir=wd_path,
    )
    raw_pool = list(studio_hits)
    if geometric_only:
        raw_pool = list(BUILTIN_VISUAL_TOKENS)
    elif not raw_pool:
        raw_pool = []

    visual_pool: List[Dict[str, str]] = []
    used_ids: set[str] = set()
    for item in raw_pool:
        if item["asset_id"] in used_ids:
            continue
        used_ids.add(item["asset_id"])
        panel_idx = len(visual_pool) % 3
        panel_label = ("Panel A (Input/Context)", "Panel B (Core Mechanism)", "Panel C (Outputs/Validation)")[panel_idx]
        entry = {
            "id": f"V{len(visual_pool) + 1}",
            "asset_id": item["asset_id"],
            "catalog_id": item.get("catalog_id", item["asset_id"]),
            "catalog_file": item.get("catalog_file", ""),
            "source_lib": item["source_lib"],
            "source_origin": item.get("source_origin", "mcm_svg_kit_metadata"),
            "license": item.get("license", "CC0"),
            "name": item["name"],
            "category": item["category"],
            "target_panel": panel_label,
            "recommended_size": item["recommended_size"],
            "color_semantic": item["color_semantic"],
            "rationale": (
                f"Real `{item['source_lib']}` asset (`{item['asset_id']}`) providing a clean visual anchor "
                f"for {panel_label} aligned to MCM {item['color_semantic']} ink."
            ),
        }
        visual_pool.append(entry)
        if len(visual_pool) >= 6:
            break

    mapping_rows: List[Dict[str, str]] = []
    for idx, (src, act, dst) in enumerate(parsed_chains):
        rel_type, spatial, rationale = _relation_and_spatial_rule(idx, src, act, dst, entity_order=entity_order)
        mapping_rows.append({
            "relation": f"{src} -> {act} -> {dst}",
            "relation_type": rel_type,
            "spatial_layout": spatial,
            "rationale": rationale,
        })

    hierarchy = {
        "primary": f"Main governing engine and focal output ({entities[1] if len(entities) > 1 else title})",
        "secondary": f"Input modules and companion validation steps ({', '.join(entities[:4])})",
        "auxiliary": "Compact arrow payload labels (<= 4 words), dashed feedback corridor, subtle stage dividers",
        "subtraction_rationale": (
            "Omit nested card-in-card frames, drop top title banners duplicated in LaTeX captions, "
            "remove decorative gradient fills, and cap bordered boxes at <= 6."
        ),
    }

    return {
        "fig_stem": fig_stem,
        "title": title,
        "track": trk,
        "has_feedback": has_feedback,
        "entities": entities,
        "logic_chains": [{"source": s, "action": a, "target": d} for s, a, d in parsed_chains],
        "mapping_table": mapping_rows,
        "hierarchy": hierarchy,
        "structure_candidates": structures,
        "visual_candidates": visual_pool,
        "studio_resolved": str(studio_root) if studio_root is not None else "",
        "studio_explicit_none": bool((studio_dir is not None and str(studio_dir).strip() != "") and studio_root is None),
        "style_profile": {
            "id": profile.get("id", "mcm"),
            "palette": profile.get("palette", CANONICAL_MCM_PROFILE["palette"]),
            "preferredFonts": profile.get("preferredFonts", CANONICAL_MCM_PROFILE["preferredFonts"]),
            "preferredAspect": profile.get("preferredAspect", CANONICAL_MCM_PROFILE["preferredAspect"]),
            "densityLimit": profile.get("densityLimit", CANONICAL_MCM_PROFILE["densityLimit"]),
            "source": (profile.get("_bridge_meta") or {}).get("source", "embedded_canonical_fallback"),
        },
    }


def export_studio_canvas_spec(
    fig_stem: str,
    title: str,
    plan: Dict[str, Any],
    out_path: str,
    selected_structure: str = "S1",
    selected_visuals: Optional[Sequence[str]] = None,
    style_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Emit a SciFigureStudio-compatible scene/canvas spec JSON plus replayable MCP ops."""
    profile = style_profile or plan.get("style_profile") or CANONICAL_MCM_PROFILE
    pal = profile.get("palette") or CANONICAL_MCM_PROFILE["palette"]
    fonts = profile.get("preferredFonts") or CANONICAL_MCM_PROFILE["preferredFonts"]
    density = profile.get("densityLimit") or CANONICAL_MCM_PROFILE["densityLimit"]
    max_boxes = int(density.get("maxBorderedBoxes", 6))

    entities = list(plan.get("entities") or ["Model Inputs", "Core Formulation", "Validated Outputs"])[:max_boxes]
    if len(entities) < 2:
        entities.append("Validated Outputs")

    width, height = 960, 540
    added_items: List[Dict[str, Any]] = []
    mcp_ops: List[Dict[str, Any]] = [
        {"op": "set_canvas", "width": width, "height": height, "bg_hex": "#ffffff", "clear_added": True}
    ]

    n = len(entities)
    margin_x = 48
    gap_x = 38
    box_w = min(210, int((width - 2 * margin_x - gap_x * max(1, n - 1)) / max(1, n)))
    box_h = 92
    y_main = 190 if selected_structure != "S3" else 130

    node_ids: List[str] = []
    for idx, ent in enumerate(entities):
        nid = f"node_{idx + 1}"
        node_ids.append(nid)
        if selected_structure == "S3":
            x_pos = 140 + (idx % 2) * 360
            y_pos = 88 + (idx // 2) * 165
            w_cur, h_cur = 280, 88
        else:
            x_pos = margin_x + idx * (box_w + gap_x)
            y_pos = y_main + (0 if idx % 2 == 0 or selected_structure == "S1" else 28)
            w_cur, h_cur = box_w, box_h

        stroke_col = pal["primary"] if idx == 0 else (pal["secondary"] if idx < n - 1 else pal["accent"])
        fill_col = pal.get("bgTint", "#f8fafc")
        shape_item = {
            "id": nid,
            "isAdded": True,
            "addType": "shape",
            "kind": "module",
            "shapeType": "roundrect",
            "label": ent[:28],
            "x": x_pos,
            "y": y_pos,
            "w": w_cur,
            "h": h_cur,
            "rx": 5,
            "fillMode": "solid",
            "fillHex": fill_col,
            "fillOpacity": 1.0,
            "strokeMode": "solid",
            "strokeHex": stroke_col,
            "strokeWidth": 1.6,
            "strokeDash": "none",
            "text": ent,
            "zOffset": 6,
            "locked": False,
        }
        added_items.append(shape_item)
        mcp_ops.append({
            "op": "add_shape",
            "shape": "roundrect",
            "x": x_pos,
            "y": y_pos,
            "w": w_cur,
            "h": h_cur,
            "rx": 5,
            "fill": fill_col,
            "fill_opacity": 1.0,
            "stroke": stroke_col,
            "stroke_width": 1.6,
            "text": ent,
            "label": ent[:28],
        })

        txt_item = {
            "id": f"lbl_{idx + 1}",
            "isAdded": True,
            "addType": "text",
            "kind": "text",
            "label": ent[:24],
            "x": x_pos + 10,
            "y": y_pos + int(h_cur / 2) - 14,
            "w": w_cur - 20,
            "h": 28,
            "text": ent,
            "fontFamily": fonts.get("heading", "Times New Roman"),
            "fontSize": 14.0,
            "bold": idx == 1,
            "textAlign": "middle",
            "colorHex": "#1e293b",
            "zOffset": 20,
            "locked": False,
        }
        added_items.append(txt_item)

    # Sequential connectors between adjacent modules
    chains = plan.get("logic_chains") or []
    for idx in range(len(node_ids) - 1):
        src_item = added_items[idx * 2]
        dst_item = added_items[(idx + 1) * 2]
        x1 = src_item["x"] + src_item["w"]
        y1 = src_item["y"] + src_item["h"] / 2.0
        x2 = dst_item["x"]
        y2 = dst_item["y"] + dst_item["h"] / 2.0
        act_lbl = chains[idx]["action"][:24] if idx < len(chains) else "drives"
        conn = {
            "id": f"conn_{idx + 1}",
            "isAdded": True,
            "addType": "connector",
            "kind": "connector",
            "label": act_lbl,
            "x": x1,
            "y": y1,
            "x2": x2,
            "y2": y2,
            "strokeHex": pal["primary"],
            "strokeWidth": 1.8,
            "strokeDash": "none",
            "endMarker": "arrow",
            "zOffset": 10,
            "locked": False,
        }
        added_items.append(conn)
        mcp_ops.append({
            "op": "add_connector",
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "stroke": pal["primary"],
            "stroke_width": 1.8,
            "label": act_lbl,
        })

    # Optional outer feedback corridor connector
    if plan.get("has_feedback") and len(node_ids) >= 2:
        last_item = added_items[(len(node_ids) - 1) * 2]
        first_item = added_items[0]
        fx1 = last_item["x"] + last_item["w"] / 2.0
        fy1 = last_item["y"] + last_item["h"]
        fx2 = first_item["x"] + first_item["w"] / 2.0
        fy2 = first_item["y"] + first_item["h"]
        corridor_y = max(fy1, fy2) + 74
        fb_conn = {
            "id": "conn_feedback",
            "isAdded": True,
            "addType": "connector",
            "kind": "connector",
            "label": "Calibration Feedback",
            "x": fx1,
            "y": fy1,
            "x2": fx2,
            "y2": fy2,
            "waypoints": [[fx1, corridor_y], [fx2, corridor_y]],
            "strokeHex": pal["neutral"],
            "strokeWidth": 1.4,
            "strokeDash": "5,4",
            "endMarker": "arrow",
            "zOffset": 8,
            "locked": False,
        }
        added_items.append(fb_conn)
        mcp_ops.append({
            "op": "add_connector",
            "x1": fx1,
            "y1": fy1,
            "x2": fx2,
            "y2": fy2,
            "waypoints": [[fx1, corridor_y], [fx2, corridor_y]],
            "stroke": pal["neutral"],
            "stroke_width": 1.4,
            "dash": "5,4",
            "label": "Calibration Feedback",
        })

    spec = {
        "schema": "sci-figure-studio-scene-v1",
        "figId": fig_stem,
        "title": title,
        "styleProfile": "mcm",
        "selectedStructure": selected_structure,
        "selectedVisuals": list(selected_visuals or [v["id"] for v in (plan.get("visual_candidates") or [])[:4]]),
        "version": 1,
        "paletteId": "mcm",
        "canvasBgId": "pure_white",
        "canvas": {
            "width": width,
            "height": height,
            "viewBox": f"0 0 {width} {height}",
            "bgHex": "#ffffff",
            "preferredAspect": profile.get("preferredAspect", "1.45:1 ~ 1.80:1"),
        },
        "preferredFonts": fonts,
        "palette": pal,
        "densityLimit": density,
        "blocks": {},
        "addedItems": added_items,
        "groups": [],
        "aiRegions": [],
        "mcpOps": mcp_ops,
        "meta": {
            "bridge": "mcm-paper-writer/scifigure_bridge.py",
            "track": plan.get("track", "A"),
            "profileSource": profile.get("source", "embedded_canonical_fallback"),
        },
    }

    out_file = pathlib.Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    return spec


def _collect_example_hashes() -> set[str]:
    hashes: set[str] = set()
    ex_dir = SKILL_ROOT / "examples"
    if not ex_dir.is_dir():
        return hashes
    for p in ex_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".svg", ".pdf"}:
            try:
                hashes.add(hashlib.sha256(p.read_bytes()).hexdigest())
            except OSError:
                pass
    return hashes


def _resolve_plan_studio_root(
    plan: Dict[str, Any],
    studio_dir: Optional[str] = None,
) -> Optional[pathlib.Path]:
    """Resolve studio root consistently without bypassing an explicit nonexistent --studio-dir."""
    if studio_dir is not None and str(studio_dir).strip() != "":
        return _discover_studio_dir(studio_dir)
    if plan.get("studio_explicit_none"):
        return None
    resolved_str = str(plan.get("studio_resolved") or "").strip()
    if resolved_str:
        cand = pathlib.Path(resolved_str)
        if (cand / "app" / "style_profiles" / "mcm.json").is_file():
            return cand
    return _discover_studio_dir(None)


def _safe_filename_stem(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_\-]+", "_", str(raw or "").strip()).strip("_")
    return (cleaned or "asset")[:64]


def _decode_and_write_raster_thumb(
    dest_dir: pathlib.Path,
    stem: str,
    ext: str,
    raw_bytes: bytes,
) -> pathlib.Path:
    """Write decoded real publication preview image; convert WebP to crisp PNG when PIL is available."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    if ext == "webp":
        try:
            from PIL import Image

            im = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            dst = dest_dir / f"{stem}.png"
            im.save(dst, format="PNG")
            return dst
        except Exception:
            dst = dest_dir / f"{stem}.webp"
            dst.write_bytes(raw_bytes)
            return dst
    dst = dest_dir / f"{stem}.{ext}"
    dst.write_bytes(raw_bytes)
    return dst


def _stage_structure_refs(
    workdir: pathlib.Path,
    dest_dir: pathlib.Path,
    supplied_refs: Optional[Sequence[str]],
    candidates: List[Dict[str, Any]],
    studio_root: Optional[pathlib.Path],
    fig_stem: str,
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """Stage REAL external or SciFigureStudio publication structure exemplars (zero fake wireframes)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    blocked = _collect_example_hashes()
    staged_names: List[str] = []
    prov_entries: List[Dict[str, Any]] = []

    if supplied_refs:
        for idx, raw_p in enumerate(supplied_refs, 1):
            src = pathlib.Path(raw_p)
            if not src.is_file():
                continue
            raw_bytes = src.read_bytes()
            digest = hashlib.sha256(raw_bytes).hexdigest()
            if digest in blocked:
                raise ValueError(f"Reference image '{src}' matches built-in examples/ by SHA-256 (self-copy blocked).")
            dst = dest_dir / f"S{idx}_{src.name}"
            if src.resolve() != dst.resolve():
                shutil.copy2(src, dst)
            staged_names.append(dst.name)
            rel_file = os.path.relpath(dst, workdir).replace("\\", "/")
            prov_entries.append({
                "fig_stem": fig_stem,
                "role": "structure",
                "file": rel_file,
                "source_origin": "external_caller_ref",
                "catalog_id": src.stem,
                "venue_or_license": "external_supplied",
                "sha256": digest,
                "bytes": len(raw_bytes),
            })
        if staged_names:
            return staged_names, prov_entries

    if studio_root is not None:
        tp_path = studio_root / "app" / "web" / "assets" / "templates_pub.json"
        raw_list = _read_json_safe(tp_path) if tp_path.is_file() else None
        if isinstance(raw_list, list):
            by_id = {str(t.get("id") or ""): t for t in raw_list if isinstance(t, dict) and t.get("id")}
            for cand in candidates:
                cid = str(cand.get("catalog_id") or "").strip()
                tpl = by_id.get(cid)
                if not tpl:
                    continue
                ext, raw_bytes = _extract_thumb_image_spec(str(tpl.get("thumb") or ""))
                if not ext or not raw_bytes:
                    continue
                dst = _decode_and_write_raster_thumb(dest_dir, _safe_filename_stem(cid), ext, raw_bytes)
                written_bytes = dst.read_bytes()
                digest = hashlib.sha256(written_bytes).hexdigest()
                if digest in blocked:
                    dst.unlink(missing_ok=True)
                    raise ValueError(f"Studio template '{cid}' matches built-in examples/ by SHA-256.")
                staged_names.append(dst.name)
                rel_file = os.path.relpath(dst, workdir).replace("\\", "/")
                cand["local_path"] = rel_file
                prov_entries.append({
                    "fig_stem": fig_stem,
                    "role": "structure",
                    "file": rel_file,
                    "source_origin": "scifigure_studio:templates_pub.json",
                    "catalog_id": cid,
                    "venue_or_license": str(cand.get("venue") or "SciFigureStudio Publication Catalog"),
                    "sha256": digest,
                    "bytes": len(written_bytes),
                })

    if not staged_names:
        raise RuntimeError(
            "Real external or SciFigureStudio structure references required; synthetic wireframe stubs are disabled. "
            "Pass --structure-refs or --studio-dir / SCIFIGURE_STUDIO_DIR."
        )
    return staged_names, prov_entries


def _render_studio_visual_asset(
    item: Dict[str, Any],
    catalog_file: str,
    dest_dir: pathlib.Path,
    ink_hex: str,
) -> Optional[pathlib.Path]:
    """Extract a genuine standalone SVG or JPEG file from a SciFigureStudio catalog entry."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    raw_id = str(item.get("id") or "asset").strip()
    safe_id = _safe_filename_stem(raw_id)
    cat = re.sub(r"[^A-Za-z0-9 _\-]", "", str(item.get("c") or item.get("category") or "general")) or "general"
    tags = re.sub(r"[^A-Za-z0-9 _\-/,]", " ", str(item.get("k") or item.get("tags") or "")).strip()
    tags = re.sub(r"\s{2,}", " ", tags)[:80]
    clean_name = _derive_ascii_asset_name(str(item.get("n") or item.get("name") or ""), raw_id)
    lic = re.sub(r"[^A-Za-z0-9 .\-/+]", "", str(item.get("lic") or item.get("license") or "ISC")) or "CC0"

    if catalog_file == "lucide_pro.json":
        p_svg = str(item.get("p") or "").strip()
        if not p_svg:
            return None
        p_bound = p_svg.replace('stroke="currentColor"', f'stroke="{ink_hex}"')
        svg = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="96" height="96" '
            f'fill="none" stroke="{ink_hex}" color="{ink_hex}" '
            f'data-catalog="lucide_pro.json" data-asset-id="{escape(raw_id)}" data-license="{escape(lic)}">\n'
            f'  <title>{escape(clean_name)} ({escape(raw_id)})</title>\n'
            f'  <desc>Authentic Lucide vector icon extracted read-only from SciFigureStudio catalog '
            f'(file: lucide_pro.json, id: {escape(raw_id)}, category: {escape(cat)}, license: {escape(lic)}, '
            f'keywords: {escape(tags or clean_name)}).</desc>\n'
            f'  <metadata>source=scifigure_studio:lucide_pro.json; asset_id={escape(raw_id)}; '
            f'category={escape(cat)}; license={escape(lic)}</metadata>\n'
            f'  {p_bound}\n'
            '</svg>\n'
        )
        dst = dest_dir / f"{safe_id}.svg"
        dst.write_text(svg, encoding="utf-8")
        return dst

    if catalog_file in ("specimens_pro.json", "bioicons_pro.json"):
        body = str(item.get("b") or "").strip()
        vb = str(item.get("vb") or "0 0 120 100").strip()
        if not body:
            return None
        pref = f"sf_{safe_id}_"
        body_scoped = body.replace("__P__", pref)
        svg = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{escape(vb)}" width="240" height="200" '
            f'data-catalog="{escape(catalog_file)}" data-asset-id="{escape(raw_id)}" data-license="{escape(lic)}">\n'
            f'  <title>{escape(clean_name)} ({escape(raw_id)})</title>\n'
            f'  <desc>Authentic vector specimen extracted read-only from SciFigureStudio catalog '
            f'(file: {escape(catalog_file)}, id: {escape(raw_id)}, category: {escape(cat)}, license: {escape(lic)}, '
            f'keywords: {escape(tags or clean_name)}).</desc>\n'
            f'  <metadata>source=scifigure_studio:{escape(catalog_file)}; asset_id={escape(raw_id)}; '
            f'category={escape(cat)}; license={escape(lic)}</metadata>\n'
            f'  {body_scoped}\n'
            '</svg>\n'
        )
        dst = dest_dir / f"{safe_id}.svg"
        dst.write_text(svg, encoding="utf-8")
        return dst

    if catalog_file == "photos_cc0.json":
        data_uri = str(item.get("dataUri") or "").strip()
        m = re.search(r"data:image/(png|jpeg|jpg|webp);base64,([A-Za-z0-9+/=\s]+)", data_uri, flags=re.I)
        if not m:
            return None
        subtype = m.group(1).lower()
        ext = "jpg" if subtype in ("jpeg", "jpg") else subtype
        raw_bytes = base64.b64decode(re.sub(r"\s+", "", m.group(2)), validate=False)
        if len(raw_bytes) < 256:
            return None
        return _decode_and_write_raster_thumb(dest_dir, safe_id, ext, raw_bytes)

    return None


def _stage_visual_refs(
    workdir: pathlib.Path,
    dest_dir: pathlib.Path,
    supplied_refs: Optional[Sequence[str]],
    candidates: List[Dict[str, Any]],
    studio_root: Optional[pathlib.Path],
    palette: Dict[str, str],
    fig_stem: str,
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """Stage REAL external or SciFigureStudio visual/icon assets (distinct per candidate, zero fake stubs)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    blocked = _collect_example_hashes()
    staged_names: List[str] = []
    prov_entries: List[Dict[str, Any]] = []

    if supplied_refs:
        for idx, raw_p in enumerate(supplied_refs, 1):
            src = pathlib.Path(raw_p)
            if not src.is_file():
                continue
            raw_bytes = src.read_bytes()
            digest = hashlib.sha256(raw_bytes).hexdigest()
            if digest in blocked:
                raise ValueError(f"Reference image '{src}' matches built-in examples/ by SHA-256 (self-copy blocked).")
            dst = dest_dir / f"V{idx}_{src.name}"
            if src.resolve() != dst.resolve():
                shutil.copy2(src, dst)
            staged_names.append(dst.name)
            rel_file = os.path.relpath(dst, workdir).replace("\\", "/")
            prov_entries.append({
                "fig_stem": fig_stem,
                "role": "visual",
                "file": rel_file,
                "source_origin": "external_caller_ref",
                "catalog_id": src.stem,
                "venue_or_license": "external_supplied",
                "sha256": digest,
                "bytes": len(raw_bytes),
            })
        if staged_names:
            return staged_names, prov_entries

    if studio_root is not None:
        assets_dir = studio_root / "app" / "web" / "assets"
        catalog_cache: Dict[str, Dict[str, Dict[str, Any]]] = {}
        ink_map = {
            "primary": palette.get("primary", "#1e3a5f"),
            "secondary": palette.get("secondary", "#2f6f7e"),
            "accent": palette.get("accent", "#c05621"),
            "neutral": palette.get("neutral", "#475569"),
        }
        seen_files: set[str] = set()
        for cand in candidates:
            cfile = str(cand.get("catalog_file") or "").strip()
            cid = str(cand.get("catalog_id") or cand.get("asset_id") or "").strip()
            if not cfile or not cid:
                continue
            if cfile not in catalog_cache:
                raw_cat = _read_json_safe(assets_dir / cfile)
                items = raw_cat if isinstance(raw_cat, list) else (raw_cat.get("items", []) if isinstance(raw_cat, dict) else [])
                catalog_cache[cfile] = {str(it.get("id") or ""): it for it in items if isinstance(it, dict) and it.get("id")}
            item = catalog_cache[cfile].get(cid)
            if not item:
                continue
            ink_hex = ink_map.get(str(cand.get("color_semantic") or "primary"), palette.get("primary", "#1e3a5f"))
            dst = _render_studio_visual_asset(item, cfile, dest_dir, ink_hex)
            if dst is None or dst.name in seen_files:
                continue
            written_bytes = dst.read_bytes()
            digest = hashlib.sha256(written_bytes).hexdigest()
            if digest in blocked:
                dst.unlink(missing_ok=True)
                raise ValueError(f"Studio visual asset '{cid}' matches built-in examples/ by SHA-256.")
            seen_files.add(dst.name)
            staged_names.append(dst.name)
            rel_file = os.path.relpath(dst, workdir).replace("\\", "/")
            cand["local_path"] = rel_file
            prov_entries.append({
                "fig_stem": fig_stem,
                "role": "visual",
                "file": rel_file,
                "source_origin": f"scifigure_studio:{cfile}",
                "catalog_id": cid,
                "venue_or_license": str(cand.get("license") or item.get("lic") or "CC0"),
                "sha256": digest,
                "bytes": len(written_bytes),
            })

    if not staged_names:
        raise RuntimeError(
            "Real external or SciFigureStudio visual references required; synthetic wireframe stubs are disabled. "
            "Pass --visual-refs or --studio-dir / SCIFIGURE_STUDIO_DIR."
        )
    return staged_names, prov_entries


def _upsert_md_section(doc_path: pathlib.Path, fig_stem: str, header_title: str, section_body: str) -> None:
    """Upsert a per-figure block into a shared pre-drawing Markdown doc so multiple schematics never overwrite each other."""
    start_mark = f"<!-- FIG_START:{fig_stem} -->"
    end_mark = f"<!-- FIG_END:{fig_stem} -->"
    wrapped = f"{start_mark}\n{section_body.rstrip()}\n{end_mark}\n"
    doc_path.parent.mkdir(parents=True, exist_ok=True)
    if doc_path.is_file():
        existing = doc_path.read_text(encoding="utf-8", errors="ignore")
        if start_mark in existing and end_mark in existing:
            pat = re.compile(re.escape(start_mark) + r".*?" + re.escape(end_mark) + r"\n?", flags=re.S)
            updated = pat.sub(lambda _: wrapped, existing, count=1)
            doc_path.write_text(updated, encoding="utf-8")
            return
        if existing.strip().startswith("#"):
            doc_path.write_text(existing.rstrip() + "\n\n---\n\n" + wrapped, encoding="utf-8")
            return
    doc_path.write_text(f"# {header_title}\n\n{wrapped}", encoding="utf-8")


def prepare_human_selection_pack(
    workdir: str,
    fig_stem: str,
    title: str,
    plan: Dict[str, Any],
    style_profile: Optional[Dict[str, Any]] = None,
    studio_spec_path: Optional[str] = None,
    structure_refs: Optional[Sequence[str]] = None,
    visual_refs: Optional[Sequence[str]] = None,
    studio_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate Docs 01/02/03, real studio/external preview refs, provenance log, and human reply template."""
    root = pathlib.Path(workdir).resolve()
    drafts_dir = root / "drafts"
    refs_fig = drafts_dir / "refs" / fig_stem
    s_dir = refs_fig / "structure"
    v_dir = refs_fig / "visual"
    profile = style_profile or plan.get("style_profile") or CANONICAL_MCM_PROFILE
    pal = profile.get("palette") or CANONICAL_MCM_PROFILE["palette"]
    studio_root = _resolve_plan_studio_root(plan, studio_dir)

    s_files, s_prov = _stage_structure_refs(
        workdir=root,
        dest_dir=s_dir,
        supplied_refs=structure_refs,
        candidates=plan["structure_candidates"],
        studio_root=studio_root,
        fig_stem=fig_stem,
    )
    v_files, v_prov = _stage_visual_refs(
        workdir=root,
        dest_dir=v_dir,
        supplied_refs=visual_refs,
        candidates=plan["visual_candidates"],
        studio_root=studio_root,
        palette=pal,
        fig_stem=fig_stem,
    )
    prov_path = _upsert_ref_provenance(root, fig_stem, s_prov + v_prov)

    # Align visual_candidates to staged caller refs when external --visual-refs replaced empty studio hits
    if visual_refs and not plan["visual_candidates"]:
        for idx, fname in enumerate(v_files):
            panel_label = ("Panel A (Input/Context)", "Panel B (Core Mechanism)", "Panel C (Outputs/Validation)")[idx % 3]
            plan["visual_candidates"].append({
                "id": f"V{idx + 1}",
                "asset_id": f"ext:{pathlib.Path(fname).stem}",
                "catalog_id": pathlib.Path(fname).stem,
                "source_lib": "external_caller_ref",
                "source_origin": "external_caller_ref",
                "name": pathlib.Path(fname).stem.replace("_", " ").title()[:44],
                "category": "external",
                "target_panel": panel_label,
                "recommended_size": "96x96 px",
                "color_semantic": "primary",
                "local_path": f"drafts/refs/{fig_stem}/visual/{fname}",
                "rationale": f"Verified external visual reference staged for {panel_label}.",
            })

    spec_path = pathlib.Path(studio_spec_path) if studio_spec_path else (drafts_dir / "studio_specs" / f"{fig_stem}.studio.json")
    export_studio_canvas_spec(
        fig_stem=fig_stem,
        title=title,
        plan=plan,
        out_path=str(spec_path),
        selected_structure=plan["structure_candidates"][0]["id"],
        selected_visuals=[v["id"] for v in plan["visual_candidates"][:4]],
        style_profile=profile,
    )

    # Doc 1: Structure Reference Gallery (strict 1-to-1 with real staged files, zero duplicate cycling)
    doc1_lines = [
        f"# Structure Reference Gallery: {title} (`{fig_stem}`)",
        "",
        f"- **Track**: `{plan['track']}` | **Style Profile**: `mcm` (`{profile.get('preferredAspect', '1.45:1 ~ 1.80:1')}`)",
        f"- **Studio Spec**: `drafts/studio_specs/{fig_stem}.studio.json`",
        f"- **Provenance Log**: `drafts/refs/ref_provenance.json`",
        "",
    ]
    for idx, img_name in enumerate(s_files):
        sc = plan["structure_candidates"][idx] if idx < len(plan["structure_candidates"]) else {
            "id": f"S{idx + 1}",
            "catalog_id": pathlib.Path(img_name).stem,
            "name": f"External Structure Reference {idx + 1}",
            "venue": "External Scholarly Exemplar",
            "skeleton": "External publication reference layout",
            "containment_mode": "Matched to reference exemplar",
            "primary_anchor": (plan.get("entities") or ["Core Model"])[0],
            "rationale": "Caller-supplied verified external structure reference.",
        }
        rel_img = f"refs/{fig_stem}/structure/{img_name}"
        sc["local_path"] = f"drafts/{rel_img}"
        doc1_lines.extend([
            f"## {sc['id']}: {sc['name']}",
            f"![{sc['id']}]({rel_img})",
            f"- **Catalog ID / Venue**: `{sc.get('catalog_id', sc['id'])}` ({sc.get('venue', 'Publication Exemplar')})",
            f"- **Skeleton**: {sc['skeleton']}",
            f"- **Containment Mode**: {sc['containment_mode']}",
            f"- **Primary Anchor**: {sc['primary_anchor']}",
            f"- **Selection Rationale**: {sc['rationale']}",
            "",
        ])
    doc1_path = drafts_dir / "01_structure_reference_gallery.md"
    _upsert_md_section(doc1_path, fig_stem, "Structure Reference Gallery (All Core Schematics)", "\n".join(doc1_lines))

    # Doc 2: Visual Reference Gallery (strict 1-to-1 distinct real asset file per candidate)
    doc2_lines = [
        f"# Visual & Asset Reference Gallery: {title} (`{fig_stem}`)",
        "",
        f"- **Palette Binding**: Primary `{pal['primary']}`, Secondary `{pal['secondary']}`, Accent `{pal['accent']}`, Neutral `{pal['neutral']}`",
        f"- **Provenance Log**: `drafts/refs/ref_provenance.json`",
        "",
        "| Option | Asset ID | Source Library | Target Panel | Recommended Size | Color Semantic | Preview | Rationale |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    staged_visual_cands: List[Dict[str, Any]] = []
    for idx, img_name in enumerate(v_files):
        vc = plan["visual_candidates"][idx] if idx < len(plan["visual_candidates"]) else {
            "id": f"V{idx + 1}",
            "asset_id": f"ext:{pathlib.Path(img_name).stem}",
            "source_lib": "external_caller_ref",
            "target_panel": "Panel B (Core Mechanism)",
            "recommended_size": "96x96 px",
            "color_semantic": "primary",
            "rationale": "Verified external visual reference.",
        }
        rel_img = f"refs/{fig_stem}/visual/{img_name}"
        vc["local_path"] = f"drafts/{rel_img}"
        staged_visual_cands.append(vc)
        doc2_lines.append(
            f"| {vc['id']} | `{vc['asset_id']}` | `{vc['source_lib']}` | {vc['target_panel']} | "
            f"{vc['recommended_size']} | `{vc['color_semantic']}` | `{rel_img}` | {vc['rationale']} |"
        )
    plan["visual_candidates"] = staged_visual_cands
    doc2_lines.append("")
    doc2_path = drafts_dir / "02_visual_reference_gallery.md"
    _upsert_md_section(doc2_path, fig_stem, "Visual & Asset Reference Gallery (All Core Schematics)", "\n".join(doc2_lines))

    # Doc 3: Figure Logic and Spatial Plan
    doc3_lines = [
        f"# Figure Logic and Spatial Plan: {title} (`{fig_stem}`)",
        "",
        "## Part A: Direction-Free Pure Logic List",
        "",
        f"- **Top-Level Topic**: {title}",
        f"- **Core Entities**: {', '.join(plan['entities'])}",
        "- **Pure Logic Chains**:",
    ]
    for ch in plan["logic_chains"]:
        doc3_lines.append(f"  - `{ch['source']} -> {ch['action']} -> {ch['target']}`")
    doc3_lines.extend([
        "",
        "## Part B: Text-Logic to Spatial-Logic Mapping Table",
        "",
        "| Text Logic Relation | Relation Type | Spatial Layout & Connector | Rationale |",
        "| :--- | :--- | :--- | :--- |",
    ])
    for row in plan["mapping_table"]:
        doc3_lines.append(
            f"| {row['relation']} | {row['relation_type']} | {row['spatial_layout']} | {row['rationale']} |"
        )
    hier = plan["hierarchy"]
    doc3_lines.extend([
        "",
        "## Part C: Three-Tier Visual Hierarchy & Subtraction Rationale",
        "",
        f"- **Primary Anchor**: {hier['primary']}",
        f"- **Secondary Modules**: {hier['secondary']}",
        f"- **Auxiliary Annotations**: {hier['auxiliary']}",
        f"- **Subtraction Rationale**: {hier['subtraction_rationale']}",
        "",
    ])
    doc3_path = drafts_dir / "03_figure_logic_and_spatial_plan.md"
    _upsert_md_section(doc3_path, fig_stem, "Figure Logic and Spatial Plan (All Core Schematics)", "\n".join(doc3_lines))

    # Human reply template (does NOT auto-write drafts/refs/user_selection.md!)
    reply_template = f"Fig {fig_stem}: S1+V1,V2,V3,V4, approved"
    tpl_path = drafts_dir / "refs" / "user_selection_template.md"
    tpl_path.parent.mkdir(parents=True, exist_ok=True)
    tpl_path.write_text(
        "\n".join([
            f"# Pending User Selection for `{fig_stem}`",
            "",
            "Status: `AWAITING_USER_SELECTION`",
            "",
            "Review `drafts/01_structure_reference_gallery.md`, `drafts/02_visual_reference_gallery.md`, "
            "`drafts/03_figure_logic_and_spatial_plan.md`, and optionally edit "
            f"`drafts/studio_specs/{fig_stem}.studio.json` live in SciFigureStudio.",
            "",
            "Reply using this template to lock `drafts/refs/user_selection.md`:",
            f"```text\n{reply_template}\n```",
            "",
        ]),
        encoding="utf-8",
    )

    return {
        "status": "AWAITING_USER_SELECTION",
        "mode": "human",
        "fig_stem": fig_stem,
        "docs": {
            "doc1": str(doc1_path),
            "doc2": str(doc2_path),
            "doc3": str(doc3_path),
            "reply_template": str(tpl_path),
            "studio_spec": str(spec_path),
            "ref_provenance": str(prov_path),
        },
        "reply_prompt": reply_template,
        "structure_refs": [str(s_dir / f) for f in s_files],
        "visual_refs": [str(v_dir / f) for f in v_files],
        "provenance_count": len(s_prov) + len(v_prov),
    }


def _score_structure_candidate(cand: Dict[str, Any], plan: Dict[str, Any], max_boxes: int) -> float:
    score = 50.0
    cid = cand["id"]
    n_ent = len(plan.get("entities") or [])
    has_fb = bool(plan.get("has_feedback"))
    if has_fb and cand.get("fit_signals", {}).get("feedback_ready"):
        score += 18.0
    if cid == "S1" and n_ent >= 3:
        score += 12.0
    elif cid == "S2" and n_ent <= 4 and not has_fb:
        score += 14.0
    elif cid == "S3" and plan.get("track") in ("A", "E", "F"):
        score += 8.0
    if cand.get("fit_signals", {}).get("max_boxes", 6) <= max_boxes:
        score += 10.0
    return round(score, 2)


def auto_select_and_lock(
    workdir: str,
    fig_stem: str,
    title: str,
    plan: Dict[str, Any],
    style_profile: Optional[Dict[str, Any]] = None,
    studio_spec_path: Optional[str] = None,
    structure_refs: Optional[Sequence[str]] = None,
    visual_refs: Optional[Sequence[str]] = None,
    authorization: str = "unattended_auto_mode",
    studio_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate all 3 pre-drawing docs, score deterministically, and lock `user_selection.md` (`mode=auto`)."""
    pack = prepare_human_selection_pack(
        workdir=workdir,
        fig_stem=fig_stem,
        title=title,
        plan=plan,
        style_profile=style_profile,
        studio_spec_path=studio_spec_path,
        structure_refs=structure_refs,
        visual_refs=visual_refs,
        studio_dir=studio_dir,
    )
    profile = style_profile or plan.get("style_profile") or CANONICAL_MCM_PROFILE
    max_boxes = int((profile.get("densityLimit") or {}).get("maxBorderedBoxes", 6))

    score_rows = [
        {"id": sc["id"], "catalog_id": sc.get("catalog_id", sc["id"]), "name": sc["name"], "score": _score_structure_candidate(sc, plan, max_boxes)}
        for sc in plan["structure_candidates"]
    ]
    score_rows.sort(key=lambda r: (-r["score"], r["id"]))
    best_struct = score_rows[0]["id"]
    chosen_visuals = plan["visual_candidates"][:4]

    # Re-export studio canvas spec aligned to winning structure
    spec_path = pack["docs"]["studio_spec"]
    export_studio_canvas_spec(
        fig_stem=fig_stem,
        title=title,
        plan=plan,
        out_path=spec_path,
        selected_structure=best_struct,
        selected_visuals=[v["id"] for v in chosen_visuals],
        style_profile=profile,
    )

    selection_payload = {
        "mode": "auto",
        "authorization": authorization,
        "status": "approved",
        "fig_stem": fig_stem,
        "style_profile": "mcm",
        "selected_structure": best_struct,
        "score_breakdown": score_rows,
        "studio_spec": f"drafts/studio_specs/{fig_stem}.studio.json",
        "ref_provenance": "drafts/refs/ref_provenance.json",
        "assets": [
            {
                "asset_id": v["asset_id"],
                "source_lib": v["source_lib"],
                "target_panel": v["target_panel"],
                "recommended_size": v["recommended_size"],
                "color_semantic": v["color_semantic"],
                "local_path": v.get("local_path", ""),
            }
            for v in chosen_visuals
        ],
    }

    sel_path = pathlib.Path(workdir).resolve() / "drafts" / "refs" / "user_selection.md"
    md_text = "\n".join([
        f"## Confirmed Figure Selection (`{fig_stem}`)",
        "",
        f"- **Execution Mode**: `auto` (`unattended` deterministic scoring authorized via `--mode auto`)",
        f"- **Selected Framework**: `{best_struct}` ({score_rows[0]['name']}, score={score_rows[0]['score']})",
        f"- **Selected Visuals**: {', '.join(v['id'] for v in chosen_visuals)}",
        "- **Selection Rationale**: Ranked highest on feedback-corridor support, chain alignment, and MCM density limit compliance.",
        "",
        "```json",
        json.dumps(selection_payload, indent=2),
        "```",
        "",
    ])
    _upsert_md_section(sel_path, fig_stem, "Confirmed Figure Selections", md_text)

    return {
        "status": "LOCKED_AUTO",
        "mode": "auto",
        "fig_stem": fig_stem,
        "selected_structure": best_struct,
        "user_selection_path": str(sel_path),
        "selection": selection_payload,
        "docs": pack["docs"],
        "structure_refs": pack["structure_refs"],
        "visual_refs": pack["visual_refs"],
        "provenance_count": pack["provenance_count"],
    }


def _check_human_approval_lock(workdir: pathlib.Path, fig_stem: str) -> Tuple[bool, str]:
    sel_path = workdir / "drafts" / "refs" / "user_selection.md"
    if not sel_path.is_file():
        return False, "Missing drafts/refs/user_selection.md (user has not approved candidates yet)."
    txt = sel_path.read_text(encoding="utf-8", errors="ignore")
    low = txt.lower()
    if len(txt.strip()) < 20:
        return False, "drafts/refs/user_selection.md is empty."
    if "awaiting_user_selection" in low or "pending" in low and "approved" not in low:
        return False, "drafts/refs/user_selection.md is still marked pending."
    if not any(tok in low for tok in ("approved", '"mode": "human"', '"mode":"human"', "confirmed", fig_stem.lower())):
        return False, f"drafts/refs/user_selection.md lacks explicit approval confirmation for '{fig_stem}'."
    return True, "User selection lock verified."


def _build_schematic_from_plan(
    workdir: pathlib.Path,
    fig_stem: str,
    title: str,
    plan: Dict[str, Any],
) -> Dict[str, str]:
    """Build a valid native editable schematic bundle using mcm_svg_kit + export_editable_bundle."""
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    from mcm_svg_kit import MCMDiagramCanvas
    from export_editable_bundle import export_diagram_bundle

    track = plan.get("track", "A")
    entities = list(plan.get("entities") or ["Input Data", "Core Model", "Outputs"])[:4]
    chains = plan.get("logic_chains") or []

    canvas = MCMDiagramCanvas(width=960, height=440, track=track)
    n = max(2, len(entities))
    gap = 44
    margin = 42
    box_w = min(210, int((960 - 2 * margin - gap * (n - 1)) / n))
    box_h = 104
    y_top = 132

    refs = []
    tones = ("primary", "secondary", "accent", "neutral")
    for idx, ent in enumerate(entities):
        x = margin + idx * (box_w + gap)
        words = ent.split()
        lines = [" ".join(words[:2]), " ".join(words[2:4])] if len(words) > 2 else [ent]
        lines = [ln for ln in lines if ln]
        nd = canvas.add_node(x, y_top, box_w, box_h, lines, tone=tones[idx % len(tones)], font_size=16.5)
        refs.append(nd)

    for idx in range(len(refs) - 1):
        act = chains[idx]["action"].split()[:2] if idx < len(chains) else ["flow"]
        canvas.add_arrow(
            refs[idx],
            refs[idx + 1],
            src_side="right",
            dst_side="left",
            tier="primary",
            label=" ".join(act),
            label_offset=(0.0, -14.0),
        )

    if plan.get("has_feedback") and len(refs) >= 2:
        p1 = refs[-1].anchor("bottom")
        p2 = refs[0].anchor("bottom")
        cy = y_top + box_h + 120.0
        canvas.add_curved_arrow(
            p1,
            p2,
            ctrl=((p1[0] + p2[0]) / 2.0, cy),
            tier="feedback",
            label="Calibration Feedback",
            src_id=refs[-1].node_id,
            dst_id=refs[0].node_id,
        )

    out_dir = workdir / "figures"
    paths, failures = export_diagram_bundle(canvas, str(out_dir), fig_stem, title=title, print_cm=15.8)
    paths["export_failures"] = "; ".join(failures) if failures else ""
    return paths


def verify_and_register_figure(
    workdir: str,
    fig_stem: str,
    source_type: str = "schematic_svg",
    track: str = "A",
    final_png: Optional[str] = None,
    editable_files: Optional[Sequence[str]] = None,
    source_citation: str = "",
    core_schematic: bool = True,
    mode: str = "auto",
    run_audit: bool = True,
    print_cm: float = 15.8,
) -> Dict[str, Any]:
    """Enforce source_type enum, approval gate, SVG/PNG audit via render_and_audit_figure.py, and manifest upsert."""
    source_type = _normalize_source_type(source_type)
    root = pathlib.Path(workdir).resolve()
    if mode == "human" and source_type == "schematic_svg" and core_schematic:
        ok_lock, lock_msg = _check_human_approval_lock(root, fig_stem)
        if not ok_lock:
            return {
                "status": "BLOCKED_UNAPPROVED",
                "ok": False,
                "fig_stem": fig_stem,
                "error": lock_msg,
            }

    png_path = pathlib.Path(final_png) if final_png else (root / "figures" / "final" / f"{fig_stem}.png")
    ed_list: List[str] = []
    if editable_files:
        for p in editable_files:
            pp = pathlib.Path(p)
            if pp.is_absolute():
                try:
                    ed_list.append(os.path.relpath(pp, root).replace("\\", "/"))
                except ValueError:
                    ed_list.append(str(pp).replace("\\", "/"))
            else:
                ed_list.append(str(p).replace("\\", "/"))
    else:
        for ext in (".svg", ".pptx", ".drawio"):
            cand = root / "figures" / "editable" / f"{fig_stem}{ext}"
            if cand.is_file():
                ed_list.append(os.path.relpath(cand, root).replace("\\", "/"))

    audit_passed = True
    audit_logs: List[str] = []
    audit_failures: List[str] = []
    audited_svg = False

    if run_audit:
        audit_script = SCRIPT_DIR / "render_and_audit_figure.py"
        svg_in: Optional[pathlib.Path] = None
        for p in ed_list:
            if p.lower().endswith(".svg"):
                cand = pathlib.Path(p) if pathlib.Path(p).is_absolute() else (root / p)
                if cand.is_file():
                    svg_in = cand
                    break

        def _run_audit_cmd(in_file: pathlib.Path, out_file: pathlib.Path, gray_file: Optional[pathlib.Path] = None) -> bool:
            out_file.parent.mkdir(parents=True, exist_ok=True)
            cmd = [
                sys.executable,
                str(audit_script),
                str(in_file),
                str(out_file),
                "--print-cm",
                str(print_cm),
            ]
            if gray_file is not None:
                cmd.extend(["--gray-out", str(gray_file)])
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            log_txt = (proc.stdout + "\n" + proc.stderr).strip()
            if log_txt:
                audit_logs.append(log_txt)
            for ln in log_txt.splitlines():
                if "[FAIL]" in ln:
                    audit_failures.append(ln.strip())
            return proc.returncode == 0

        if audit_script.is_file():
            if source_type == "schematic_svg" and svg_in is not None:
                audited_svg = True
                audit_passed = _run_audit_cmd(svg_in, png_path)
            elif source_type == "data_plot" and svg_in is not None:
                audited_svg = True
                if png_path.is_file():
                    tmp_png = png_path.parent / f"._{fig_stem}_svgaudit.png"
                    tmp_gray = png_path.parent / f"._{fig_stem}_svgaudit_gray.png"
                    try:
                        svg_ok = _run_audit_cmd(svg_in, tmp_png, gray_file=tmp_gray)
                    finally:
                        for tp in (tmp_png, tmp_gray):
                            if tp.is_file():
                                try:
                                    tp.unlink()
                                except OSError:
                                    pass
                    png_ok = _run_audit_cmd(png_path, png_path)
                    audit_passed = svg_ok and png_ok
                else:
                    audit_passed = _run_audit_cmd(svg_in, png_path)
            elif png_path.is_file():
                audit_passed = _run_audit_cmd(png_path, png_path)
            else:
                audit_passed = False
                audit_failures.append(f"Figure asset missing for audit: {png_path}")

    audit_output = "\n".join(audit_logs)

    manifest_path = root / "figure_manifest.json"
    if manifest_path.is_file():
        mdata = _read_json_safe(manifest_path)
        if not isinstance(mdata, dict):
            mdata = {"figures": mdata if isinstance(mdata, list) else []}
    else:
        mdata = {"figures": []}

    rel_png = os.path.relpath(png_path, root).replace("\\", "/")
    entry: Dict[str, Any] = {
        "file": rel_png,
        "source_type": source_type,
        "track": track.upper(),
        "studio_profile": "mcm",
        "figure_mode": mode,
        "core_schematic": bool(core_schematic) if source_type == "schematic_svg" else False,
        "editable_files": ed_list,
        "audit_passed": audit_passed,
    }
    if source_citation:
        entry["source_citation"] = source_citation
    if audit_failures:
        entry["audit_failures"] = audit_failures

    figures = mdata.setdefault("figures", [])
    base_key = os.path.basename(rel_png).lower()
    updated = False
    for idx, existing in enumerate(figures):
        if isinstance(existing, dict) and os.path.basename(str(existing.get("file", ""))).lower() == base_key:
            figures[idx] = entry
            updated = True
            break
    if not updated:
        figures.append(entry)

    manifest_path.write_text(json.dumps(mdata, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": audit_passed,
        "audit_passed": audit_passed,
        "status": "REGISTERED" if audit_passed else "REGISTERED_WITH_DEFECTS",
        "fig_stem": fig_stem,
        "audited_svg": audited_svg,
        "manifest_path": str(manifest_path),
        "entry": entry,
        "audit_failures": audit_failures,
        "audit_log": audit_output,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="SciFigureStudio Bridge for MCM/ICM schematics (auto | human).")
    ap.add_argument("--workdir", required=True, help="Paper workspace directory")
    ap.add_argument("--fig-stem", required=True, help="Figure filename stem (e.g. fig_workflow)")
    ap.add_argument("--title", default="Coupled Modeling Architecture", help="Concise schematic title")
    ap.add_argument("--track", default="A", choices=["A", "B", "C", "D", "E", "F"], help="MCM/ICM track")
    ap.add_argument("--mode", default="human", choices=["auto", "human"], help="Execution mode (auto | human)")
    ap.add_argument("--stage", default=None, choices=["plan", "finalize", "full"], help="Bridge stage")
    ap.add_argument("--studio-dir", default=None, help="Optional SciFigureStudio root directory (read-only)")
    ap.add_argument("--logic", action="append", default=[], help="Direction-free chain 'A -> B -> C' (repeatable)")
    ap.add_argument("--visual-query", action="append", default=[], help="Optional visual search keywords")
    ap.add_argument("--structure-refs", nargs="*", default=None, help="External open-scholarly structure images")
    ap.add_argument("--visual-refs", nargs="*", default=None, help="External open-licensed visual/icon images")
    ap.add_argument("--build-schematic", action="store_true", help="Synthesize native SVG/PPTX/Draw.io bundle")
    ap.add_argument("--no-bioicons", action="store_true", help="Disable bioicons catalog lookup (clean non-bio mode)")
    ap.add_argument("--geometric-only", action="store_true", help="Use clean built-in geometric vector tokens only")
    ap.add_argument("--no-audit", action="store_true", help="Skip Playwright render audit during registration")
    ap.add_argument("--print-cm", type=float, default=15.8, help="Target LaTeX print width in cm")
    args = ap.parse_args()

    stage = args.stage or ("plan" if args.mode == "human" else "full")
    profile = load_mcm_style_profile(args.studio_dir)
    plan = plan_schematic_candidates(
        fig_stem=args.fig_stem,
        title=args.title,
        logic_chains=args.logic,
        track=args.track,
        style_profile=profile,
        studio_dir=args.studio_dir,
        visual_queries=args.visual_query,
        no_bioicons=args.no_bioicons,
        geometric_only=args.geometric_only,
        workdir=args.workdir,
    )

    try:
        if args.mode == "human" and stage == "plan":
            pack = prepare_human_selection_pack(
                workdir=args.workdir,
                fig_stem=args.fig_stem,
                title=args.title,
                plan=plan,
                style_profile=profile,
                structure_refs=args.structure_refs,
                visual_refs=args.visual_refs,
                studio_dir=args.studio_dir,
            )
            pack["profile_source"] = (profile.get("_bridge_meta") or {}).get("source")
            pack["catalog_counts"] = (profile.get("_bridge_meta") or {}).get("catalog_counts", {})
            print(json.dumps(pack, indent=2))
            return 0

        if args.mode == "human" and stage in ("finalize", "full"):
            root = pathlib.Path(args.workdir).resolve()
            ok_lock, msg = _check_human_approval_lock(root, args.fig_stem)
            if not ok_lock:
                out = {"status": "BLOCKED_UNAPPROVED", "ok": False, "fig_stem": args.fig_stem, "error": msg}
                print(json.dumps(out, indent=2))
                return 2
            if args.build_schematic:
                _build_schematic_from_plan(root, args.fig_stem, args.title, plan)
            reg = verify_and_register_figure(
                workdir=args.workdir,
                fig_stem=args.fig_stem,
                source_type="schematic_svg",
                track=args.track,
                mode="human",
                run_audit=not args.no_audit,
                print_cm=args.print_cm,
            )
            print(json.dumps(reg, indent=2))
            return 0 if reg.get("ok") else 1

        # Auto mode: stage=plan/full stages pre-drawing docs + lock; only audit/register when
        # --build-schematic is requested OR caller explicitly invokes --stage finalize on a ready figure.
        root = pathlib.Path(args.workdir).resolve()
        sel_file = root / "drafts" / "refs" / "user_selection.md"
        already_locked = (
            stage == "finalize"
            and sel_file.is_file()
            and f"<!-- FIG_START:{args.fig_stem} -->" in sel_file.read_text(encoding="utf-8", errors="ignore")
        )
        if already_locked:
            locked: Dict[str, Any] = {
                "status": "LOCKED_AUTO",
                "mode": "auto",
                "fig_stem": args.fig_stem,
                "user_selection_path": str(sel_file),
            }
        else:
            locked = auto_select_and_lock(
                workdir=args.workdir,
                fig_stem=args.fig_stem,
                title=args.title,
                plan=plan,
                style_profile=profile,
                structure_refs=args.structure_refs,
                visual_refs=args.visual_refs,
                studio_dir=args.studio_dir,
            )
    except RuntimeError as exc:
        err_payload = {
            "status": "MISSING_REAL_REFERENCES",
            "ok": False,
            "fig_stem": args.fig_stem,
            "error": str(exc),
        }
        print(json.dumps(err_payload, indent=2), file=sys.stderr)
        return 2

    result: Dict[str, Any] = {
        **locked,
        "profile_source": (profile.get("_bridge_meta") or {}).get("source"),
        "catalog_counts": (profile.get("_bridge_meta") or {}).get("catalog_counts", {}),
    }

    if stage == "full" and args.build_schematic:
        result["built_paths"] = _build_schematic_from_plan(root, args.fig_stem, args.title, plan)
        reg = verify_and_register_figure(
            workdir=args.workdir,
            fig_stem=args.fig_stem,
            source_type="schematic_svg",
            track=args.track,
            mode="auto",
            run_audit=not args.no_audit,
            print_cm=args.print_cm,
        )
        result["registration"] = reg
        print(json.dumps(result, indent=2))
        return 0 if reg.get("ok") else 1

    if stage == "finalize":
        if args.build_schematic:
            result["built_paths"] = _build_schematic_from_plan(root, args.fig_stem, args.title, plan)
        reg = verify_and_register_figure(
            workdir=args.workdir,
            fig_stem=args.fig_stem,
            source_type="schematic_svg",
            track=args.track,
            mode="auto",
            run_audit=not args.no_audit,
            print_cm=args.print_cm,
        )
        result["registration"] = reg
        print(json.dumps(result, indent=2))
        return 0 if reg.get("ok") else 1

    if stage == "full":
        result["registration_skipped"] = "pre_drawing_stage_only_use_stage_finalize_or_build_schematic"

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
