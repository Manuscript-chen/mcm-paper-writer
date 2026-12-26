#!/usr/bin/env python3
"""Stage 1-4 Analytical Pipeline Artifact Validator for mcm-paper-writer.

Validates pre-writing deliverables produced across Stages 1 through 4 using
Python 3.9+ standard library only:
  - Stage 1: verified_refs.json (primary-source schema, verified_via, anti-fabrication,
    explicit knowledge_gaps[])
  - Stage 3: artifacts/symbol_registry.json (unique symbol IDs, non-empty meaning & unit,
    bare-versus-subscript collision check)
  - Stage 4: results.json (valid JSON, finite numeric metrics, explicit provenance tags
    separating empirical/simulated/projected, fixed RNG seed, populated sensitivity section)
  - Full Pipeline (--strict-all): Stage 1-4 markdown briefs, figure_requests.json,
    verification_checks with downstream KPI linkage, and code/solve_all.py syntax, seed,
    and AST tautology verification.

Usage:
    python scripts/validate_stage_artifacts.py [project_dir] [--strict-all] [--contest-year YYYY] [--contest-month M]
    python scripts/validate_stage_artifacts.py --refs verified_refs.json [--contest-year YYYY] [--contest-month M]
    python scripts/validate_stage_artifacts.py --symbols artifacts/symbol_registry.json
    python scripts/validate_stage_artifacts.py --results results.json [--strict-all]
    python scripts/validate_stage_artifacts.py --solver code/solve_all.py
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import os
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

PathLike = Union[str, os.PathLike]

ALLOWED_PROVENANCE = {"empirical", "simulated", "projected"}

PLACEHOLDER_SUBSTR_RE = re.compile(
    r"(?:"
    r"\b(?:tbd|todo|fake|placeholder|lorem|ipsum|dummy|"
    r"hallucinated|mock_ref|insert\s+here|pending\s+verification)\b"
    r"|example\.(?:com|org|net)\b"
    r"|doi\.org/10\.0000/"
    r"|\b10\.1234/"
    r"|\bxxx+\b"
    r"|\?\?+"
    r"|\[(?:todo|tbd|pending|fill\s+in)\]"
    r")",
    re.I,
)

REQUIRED_VERIFICATION_GROUPS = (
    "active_parameter_tests",
    "physical_invariants",
    "solver_convergence",
)

YEAR_IN_TEXT_RE = re.compile(r"\b(1[89]\d{2}|2[01]\d{2})\b")
PROJECTION_CUE_RE = re.compile(
    r"(?:forecast|project|scenario|target|horizon|until|through|by\s+$|future|rcp|ssp|trajector)",
    re.I,
)

ACTIVE_PARAM_DELTA_KEYS = (
    "kpi_delta",
    "output_delta",
    "delta",
    "output_change",
    "rel_delta_pct",
    "shift_pct",
    "abs_delta",
    "max_diff",
    "max_abs_diff",
    "abs_response",
    "abs_output_delta",
    "max_abs_response",
)

EXPECTED_SIGN_POS = frozenset({"+", "positive", "pos", "increase", "up"})
EXPECTED_SIGN_NEG = frozenset({"-", "negative", "neg", "decrease", "down"})
EXPECTED_SIGN_ANY = frozenset({"nonzero", "non-zero", "any", "!=", "+/-", "\u00b1"})

REGIME_SWITCH_BLOCK_KEYS = frozenset({
    "regime_switch",
    "regime_switches",
    "switch_boundaries",
    "regime_switch_thresholds",
    "switch_verification",
    "switch_grid",
})

MONTH_NAME_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

MONTH_NAME_RE = re.compile(
    r"\b(" + "|".join(sorted(MONTH_NAME_MAP.keys(), key=len, reverse=True)) + r")\.?\b",
    re.I,
)

ACTIVE_PARAM_KPI_KEYS = (
    "downstream_kpi",
    "kpi",
    "target_kpi",
    "target_metric",
    "metric",
    "output_metric",
    "headline_kpi",
)

RANK_INV_KEY_RE = re.compile(
    r"(?:^rank_invariance_pct$|^mc_rank_inv_pct$|^rank_inv_pct$|"
    r"^winner_retention_pct$|^top_rank_stability_pct$|"
    r"^spearman_min$|^kendall_min$|"
    r"^pct_[a-z0-9_]+_beats_[a-z0-9_]+$|"
    r"rank_invar|rank_stabil|winner_retent|beats_[a-z0-9_]+_pct$)",
    re.I,
)

POLICY_MULT_KEY_RE = re.compile(
    r"(?:regime|policy|mult|weight|gamma_reg|tier|dividend|carveout|exog|"
    r"penalty|compliance|efficiency|share|subsidy|tariff|cap_rate|w_\d)",
    re.I,
)

KPI_UNIT_STOP_TOKENS = frozenset({
    "usd", "eur", "gbp", "bn", "b", "m", "k", "pct", "percent", "yr", "yrs",
    "year", "years", "rec", "per", "avg", "tot", "total", "abs", "rel",
    "max", "min", "mean", "std", "emp", "sim", "proj", "p", "num",
})

STATEFUL_CALL_NAMES = frozenset({
    "random", "rand", "randn", "randint", "uniform", "normal", "choice",
    "shuffle", "sample", "gauss", "exponential", "poisson", "binomial",
    "next", "pop", "popitem", "input", "time", "monotonic", "perf_counter",
})

EXACT_EMPTY_MARKER_RE = re.compile(
    r"^(?:n/?a|none|null|unknown|missing|none\s+yet|-+|_+|\.+)$",
    re.I,
)

NONFINITE_STR_RE = re.compile(
    r"^(?:nan|[+-]?inf(?:inity)?|none|null|tbd|todo|placeholder)$",
    re.I,
)

GREEK_MACROS = {
    "alpha", "beta", "gamma", "delta", "epsilon", "varepsilon", "zeta", "eta",
    "theta", "vartheta", "iota", "kappa", "lambda", "mu", "nu", "xi", "pi",
    "rho", "varrho", "sigma", "tau", "upsilon", "phi", "varphi", "chi", "psi",
    "omega", "Gamma", "Delta", "Theta", "Lambda", "Xi", "Pi", "Sigma",
    "Upsilon", "Phi", "Psi", "Omega",
}

REQUIRED_REF_FIELDS = (
    "authors",
    "title",
    "venue",
    "year",
    "url_or_doi",
    "verified_via",
    "used_for",
)

STAGE_MARKDOWN_DELIVERABLES = (
    ("Stage 1 literature brief", "artifacts/01_literature_brief.md"),
    ("Stage 2 problem analysis", "artifacts/02_problem_analysis.md"),
    ("Stage 3 model specification", "artifacts/03_model_spec.md"),
    ("Stage 4 results summary", "artifacts/04_results_summary.md"),
)


def _load_json_file(path: PathLike, label: str) -> Tuple[Optional[Any], List[str]]:
    p = pathlib.Path(path)
    if not p.is_file():
        return None, [f"{label} file not found: {p}"]
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as exc:
        return None, [f"Failed reading {label} ({p}): {exc}"]
    if not raw.strip():
        return None, [f"{label} file is empty: {p}"]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"Invalid JSON in {label} ({p}): line {exc.lineno}, col {exc.colno}: {exc.msg}"]
    return data, []


def _has_placeholder(text: str, check_exact_empty: bool = True) -> Optional[str]:
    cleaned = text.strip()
    if not cleaned:
        return "empty string"
    if check_exact_empty and EXACT_EMPTY_MARKER_RE.match(cleaned):
        return f"placeholder marker '{cleaned}'"
    m = PLACEHOLDER_SUBSTR_RE.search(cleaned)
    if m:
        return f"fabricated/placeholder marker '{m.group(0)}'"
    return None


def _parse_year(val: Any) -> Optional[int]:
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, str) and re.fullmatch(r"\d{4}", val.strip()):
        return int(val.strip())
    return None


def _parse_month(val: Any) -> Optional[int]:
    """Parse month integer (1-12) from int, month name, or ISO/text date string."""
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val if 1 <= val <= 12 else None
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        if re.fullmatch(r"0?[1-9]|1[0-2]", s):
            return int(s)
        iso_m = re.search(r"\b\d{4}[-/](0?[1-9]|1[0-2])(?:[-/]\d{1,2})?\b", s)
        if iso_m:
            return int(iso_m.group(1))
        name_m = MONTH_NAME_RE.search(s)
        if name_m:
            return MONTH_NAME_MAP[name_m.group(1).lower()]
    return None


def _scan_claim_date_anachronisms(text: str, ref_year: int) -> List[int]:
    """Return 4-digit years in claim text that post-date ref_year without projection cues."""
    bad_years: List[int] = []
    if not isinstance(text, str) or not text.strip():
        return bad_years
    for m in YEAR_IN_TEXT_RE.finditer(text):
        y2 = int(m.group(1))
        if not (ref_year < y2 <= ref_year + 8):
            continue
        pre_ctx = text[max(0, m.start() - 45):m.start()]
        if PROJECTION_CUE_RE.search(pre_ctx):
            continue
        # Exempt explicit multi-decade projection spans like y2-y3 where y3 > ref_year + 8
        post_ctx = text[m.end():m.end() + 12]
        rng_m = re.match(r"^\s*(?:-|–|—|--)\s*(1[89]\d{2}|2[01]\d{2})\b", post_ctx)
        if rng_m and int(rng_m.group(1)) > ref_year + 8:
            continue
        if y2 not in bad_years:
            bad_years.append(y2)
    return bad_years


def validate_verified_refs(
    path: PathLike,
    contest_year: Optional[int] = None,
    contest_month: Optional[int] = None,
) -> Tuple[List[str], List[str]]:
    """Validate Stage 1 verified_refs.json manifest for schema, provenance, anti-fabrication, and temporal integrity."""
    errors: List[str] = []
    warnings: List[str] = []

    data, load_errs = _load_json_file(path, "verified_refs.json")
    if load_errs:
        return load_errs, warnings

    if not isinstance(data, dict):
        return ["verified_refs.json root must be a JSON object with 'references' and 'knowledge_gaps'"], warnings

    effective_contest_year = _parse_year(contest_year) if contest_year is not None else _parse_year(data.get("contest_year"))
    if contest_year is not None and effective_contest_year is None:
        errors.append(f"Invalid contest_year argument: {contest_year!r}")

    effective_contest_month = (
        _parse_month(contest_month) if contest_month is not None else _parse_month(data.get("contest_month"))
    )
    if contest_month is not None and effective_contest_month is None:
        errors.append(f"Invalid contest_month argument: {contest_month!r} (expected integer 1-12)")

    # Locate references array (canonical 'references', with warning fallback for legacy 'refs')
    if "references" in data:
        refs = data["references"]
        key_field = "cite_key"
    elif "refs" in data:
        refs = data["refs"]
        key_field = "cite_key"
        warnings.append("verified_refs.json uses legacy 'refs' key; migrate to canonical 'references' + 'cite_key'")
    else:
        errors.append("verified_refs.json missing required 'references' list")
        refs = None
        key_field = "cite_key"

    if refs is not None and not isinstance(refs, list):
        errors.append("verified_refs.json 'references' field must be a list")
        refs = None

    # Explicit knowledge_gaps[] presence is mandatory
    if "knowledge_gaps" not in data:
        errors.append("verified_refs.json missing mandatory 'knowledge_gaps' field (use [] if none)")
        gaps: List[Any] = []
    elif not isinstance(data["knowledge_gaps"], list):
        errors.append("verified_refs.json 'knowledge_gaps' field must be a list")
        gaps = []
    else:
        gaps = data["knowledge_gaps"]
        for idx, g in enumerate(gaps):
            if isinstance(g, str):
                hit = _has_placeholder(g, check_exact_empty=True)
                if hit:
                    errors.append(f"knowledge_gaps[{idx}] contains {hit}")
            elif isinstance(g, dict):
                if not g:
                    errors.append(f"knowledge_gaps[{idx}] is an empty object")
                for gk, gv in g.items():
                    if isinstance(gv, str):
                        hit = _has_placeholder(gv, check_exact_empty=True)
                        if hit:
                            errors.append(f"knowledge_gaps[{idx}].{gk} contains {hit}")
            else:
                errors.append(f"knowledge_gaps[{idx}] must be a non-empty string or object")

    if refs is None:
        return errors, warnings

    if len(refs) == 0:
        if len(gaps) == 0:
            errors.append("verified_refs.json has empty 'references' and empty 'knowledge_gaps'")
        else:
            warnings.append("verified_refs.json has 0 verified references (only knowledge_gaps logged)")

    seen_keys: Set[str] = set()
    missing_kfv: List[str] = []
    for idx, entry in enumerate(refs):
        prefix = f"references[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be a JSON object")
            continue

        raw_key = entry.get(key_field)
        if raw_key is None and "key" in entry:
            raw_key = entry.get("key")
            warnings.append(f"{prefix} uses legacy 'key'; rename to 'cite_key'")

        if not isinstance(raw_key, str) or not raw_key.strip():
            errors.append(f"{prefix} missing non-empty 'cite_key'")
            ckey = f"<missing_{idx}>"
        else:
            ckey = raw_key.strip()
            hit = _has_placeholder(ckey, check_exact_empty=True)
            if hit:
                errors.append(f"{prefix}.cite_key ('{ckey}') contains {hit}")
            if ckey in seen_keys:
                errors.append(f"Duplicate cite_key in verified_refs.json: '{ckey}'")
            seen_keys.add(ckey)

        ref_year: Optional[int] = None
        for field in REQUIRED_REF_FIELDS:
            if field not in entry or entry[field] is None:
                errors.append(f"{prefix} ('{ckey}') missing required field '{field}'")
                continue

            val = entry[field]
            if field == "year":
                yr = _parse_year(val)
                if yr is None or yr < 1700 or yr > 2100:
                    errors.append(f"{prefix} ('{ckey}').year invalid value: {val!r}")
                else:
                    ref_year = yr
                continue

            if field == "authors" and isinstance(val, list):
                joined = ", ".join(str(x).strip() for x in val if str(x).strip())
                if not joined:
                    errors.append(f"{prefix} ('{ckey}').authors list is empty")
                else:
                    hit = _has_placeholder(joined, check_exact_empty=True)
                    if hit:
                        errors.append(f"{prefix} ('{ckey}').authors contains {hit}")
                continue

            if not isinstance(val, str) or not val.strip():
                errors.append(f"{prefix} ('{ckey}').{field} must be a non-empty string")
                continue

            hit = _has_placeholder(val, check_exact_empty=True)
            if hit:
                errors.append(f"{prefix} ('{ckey}').{field} contains {hit}")

            if field == "verified_via" and re.search(r"\bunverified\b", val, re.I):
                errors.append(f"{prefix} ('{ckey}').verified_via contains forbidden 'unverified' status: '{val}'")

            if field == "url_or_doi":
                u = val.strip()
                looks_valid = bool(
                    re.match(r"^(?:https?://\S+|doi:\s*10\.\d{4,9}/\S+|10\.\d{4,9}/\S+|arxiv:\s*\S+|isbn[:\s]+\S+)", u, re.I)
                )
                if not looks_valid:
                    warnings.append(f"{prefix} ('{ckey}').url_or_doi does not look like a URL, DOI, arXiv, or ISBN: '{u}'")

        # Optional verbatim primary-fact verification field
        kfv = entry.get("key_fact_verified")
        if kfv is None or (isinstance(kfv, str) and not kfv.strip()):
            missing_kfv.append(ckey)
        elif not isinstance(kfv, str):
            errors.append(f"{prefix} ('{ckey}').key_fact_verified must be a non-empty string when present")
        else:
            kfv_hit = _has_placeholder(kfv, check_exact_empty=True)
            if kfv_hit:
                errors.append(f"{prefix} ('{ckey}').key_fact_verified contains {kfv_hit}")

        # Temporal anachronism vs contest_year/contest_month AND claim-vs-publication-date anachronism
        if ref_year is not None:
            if effective_contest_year is not None and ref_year > effective_contest_year:
                errors.append(
                    f"Temporal anachronism: reference '{ckey}' published in {ref_year} > contest_year {effective_contest_year}"
                )
            elif (
                effective_contest_year is not None
                and effective_contest_month is not None
                and ref_year == effective_contest_year
            ):
                ref_month: Optional[int] = None
                for mkey in ("month", "published_month", "date", "published_date", "pub_date"):
                    if mkey in entry and entry[mkey] is not None:
                        parsed_m = _parse_month(entry[mkey])
                        if parsed_m is not None:
                            ref_month = parsed_m
                            break
                if ref_month is not None and ref_month > effective_contest_month:
                    errors.append(
                        f"Pre-contest month anachronism: ref '{ckey}' published in month {ref_month} "
                        f"> contest_month {effective_contest_month} of {effective_contest_year}"
                    )
            claim_texts = [entry.get("used_for", ""), entry.get("key_fact_verified", "")]
            reported_y2: Set[int] = set()
            for ct in claim_texts:
                if isinstance(ct, str):
                    for y2 in _scan_claim_date_anachronisms(ct, ref_year):
                        if y2 not in reported_y2:
                            reported_y2.add(y2)
                            errors.append(
                                f"Source-claim date anachronism in '{ckey}': attributes {y2} event/fact to earlier {ref_year} source"
                            )

    if missing_kfv:
        sample = ", ".join(missing_kfv[:5])
        warnings.append(
            f"{len(missing_kfv)} reference(s) omit 'key_fact_verified' verbatim primary-fact log (e.g., {sample})"
        )

    return errors, warnings


def _extract_symbol_base_and_sub(raw_symbol: str) -> Tuple[str, Optional[str], bool]:
    """Return (normalized_symbol, base_token, has_subscript) for a symbol string."""
    s = raw_symbol.strip().strip("$").strip()
    norm = re.sub(r"\s+", "", s)
    # Remove outer style wrappers while preserving the wrapped symbol
    unwrapped = re.sub(
        r"\\(?:mathbf|bm|boldsymbol|mathcal|mathbb|hat|bar|tilde|vec|overline|dot|ddot|mathrm)\{([^{}]+)\}",
        r"\1",
        norm,
    )
    has_sub = "_" in unwrapped
    base_part = unwrapped.split("_", 1)[0].split("^", 1)[0]

    greek_m = re.match(r"^\\([A-Za-z]+)$", base_part)
    if greek_m and greek_m.group(1) in GREEK_MACROS:
        return norm, "\\" + greek_m.group(1), has_sub

    latin_m = re.match(r"^([A-Za-z])$", base_part)
    if latin_m:
        return norm, latin_m.group(1), has_sub

    return norm, base_part if base_part else None, has_sub


def validate_symbol_registry(path: PathLike) -> Tuple[List[str], List[str]]:
    """Validate Stage 3 artifacts/symbol_registry.json for uniqueness, units, and bare/subscript collisions."""
    errors: List[str] = []
    warnings: List[str] = []

    data, load_errs = _load_json_file(path, "symbol_registry.json")
    if load_errs:
        return load_errs, warnings

    if isinstance(data, dict):
        if "symbols" not in data or not isinstance(data["symbols"], list):
            return ["symbol_registry.json must contain a 'symbols' list"], warnings
        entries = data["symbols"]
    elif isinstance(data, list):
        warnings.append("symbol_registry.json is a bare list; wrap inside {'symbols': [...]} for schema consistency")
        entries = data
    else:
        return ["symbol_registry.json root must be a JSON object with 'symbols' list"], warnings

    if not entries:
        return ["symbol_registry.json 'symbols' list is empty"], warnings

    seen_norms: Dict[str, int] = {}
    seen_ids: Dict[str, int] = {}
    bare_bases: Dict[str, str] = {}
    sub_bases: Dict[str, List[str]] = {}

    for idx, item in enumerate(entries):
        prefix = f"symbols[{idx}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be a JSON object")
            continue

        sym_raw = item.get("symbol")
        if not isinstance(sym_raw, str) or not sym_raw.strip():
            errors.append(f"{prefix} missing non-empty 'symbol'")
            continue
        sym_hit = _has_placeholder(sym_raw, check_exact_empty=True)
        if sym_hit:
            errors.append(f"{prefix}.symbol ('{sym_raw}') contains {sym_hit}")

        norm, base_tok, has_sub = _extract_symbol_base_and_sub(sym_raw)
        if norm in seen_norms:
            errors.append(f"Duplicate symbol '{norm}' at {prefix} (first declared at symbols[{seen_norms[norm]}])")
        else:
            seen_norms[norm] = idx

        # Optional explicit symbol id uniqueness
        if "id" in item and item["id"] is not None:
            sid = str(item["id"]).strip()
            if not sid:
                errors.append(f"{prefix}.id is empty")
            elif sid in seen_ids:
                errors.append(f"Duplicate symbol id '{sid}' at {prefix} (first at symbols[{seen_ids[sid]}])")
            else:
                seen_ids[sid] = idx

        # Meaning validation
        meaning = item.get("meaning")
        if not isinstance(meaning, str) or not meaning.strip():
            errors.append(f"{prefix} ('{norm}') missing non-empty 'meaning'")
        else:
            m_hit = _has_placeholder(meaning, check_exact_empty=True)
            if m_hit:
                errors.append(f"{prefix} ('{norm}').meaning contains {m_hit}")

        # Unit validation (accept 'units' canonical or 'unit' alias)
        unit_val = item.get("units") if "units" in item else item.get("unit")
        if not isinstance(unit_val, str) or not unit_val.strip():
            errors.append(f"{prefix} ('{norm}') missing non-empty 'units'/'unit' (use 'dimensionless' or '1' if unitless)")
        else:
            u_hit = _has_placeholder(unit_val, check_exact_empty=True)
            if u_hit:
                errors.append(f"{prefix} ('{norm}').units contains {u_hit}")

        # Recommended dimensional and scope metadata
        if "dimension" in item and item["dimension"] is not None:
            if not isinstance(item["dimension"], str) or not item["dimension"].strip():
                errors.append(f"{prefix} ('{norm}').dimension must be a non-empty string when present")
            else:
                d_hit = _has_placeholder(item["dimension"], check_exact_empty=True)
                if d_hit:
                    errors.append(f"{prefix} ('{norm}').dimension contains {d_hit}")
        else:
            warnings.append(f"{prefix} ('{norm}') omits 'dimension' check metadata")

        if "scope" not in item or not isinstance(item.get("scope"), str) or not item["scope"].strip():
            warnings.append(f"{prefix} ('{norm}') omits 'scope' metadata")

        if base_tok:
            if has_sub:
                sub_bases.setdefault(base_tok, []).append(norm)
            else:
                bare_bases[base_tok] = norm

    # Flag bare-versus-subscript collisions (e.g. bare 'a' alongside 'a_{acc}' or 'a_i')
    for base_tok, bare_sym in sorted(bare_bases.items()):
        if base_tok in sub_bases:
            colliding = ", ".join(sub_bases[base_tok][:4])
            errors.append(
                f"Bare/subscript symbol collision on base '{base_tok}': bare '{bare_sym}' collides with [{colliding}]"
            )

    return errors, warnings


def _check_provenance_value(val: Any, path_str: str, errors: List[str]) -> bool:
    """Validate a provenance/source_type value; return True if at least one valid tag was seen."""
    if isinstance(val, str):
        norm = val.strip().lower()
        if norm in ALLOWED_PROVENANCE:
            return True
        errors.append(
            f"Invalid provenance/source_type '{val}' at {path_str} (expected one of {sorted(ALLOWED_PROVENANCE)})"
        )
        return False
    if isinstance(val, list) and val:
        ok = True
        for i, item in enumerate(val):
            if not isinstance(item, str) or item.strip().lower() not in ALLOWED_PROVENANCE:
                errors.append(
                    f"Invalid provenance/source_type {item!r} at {path_str}[{i}] "
                    f"(expected one of {sorted(ALLOWED_PROVENANCE)})"
                )
                ok = False
        return ok
    errors.append(f"Invalid provenance/source_type {val!r} at {path_str}")
    return False


def _walk_results_node(
    node: Any,
    path_str: str,
    in_numeric_section: bool,
    inherited_prov: bool,
    errors: List[str],
    state: Dict[str, Any],
) -> None:
    if isinstance(node, dict):
        local_prov = inherited_prov
        for pkey in ("provenance", "source_type"):
            if pkey in node:
                if _check_provenance_value(node[pkey], f"{path_str}.{pkey}" if path_str else pkey, errors):
                    state["valid_prov_count"] += 1
                    local_prov = True

        # Check if this dict holds direct scalar metric fields (not just nested sub-blocks)
        has_metric_val = any(
            k in node and not isinstance(node[k], (dict, list))
            for k in ("value", "mean", "median", "rmse", "mae", "mape", "r2", "score", "ci_low", "ci_high")
        )
        if in_numeric_section and has_metric_val and not local_prov:
            state["untagged_metrics"].append(path_str or "<root>")

        for k, v in node.items():
            child_path = f"{path_str}.{k}" if path_str else str(k)
            k_low = str(k).lower()
            if k_low == "verification_checks":
                _walk_results_node(v, child_path, False, True, errors, state)
                continue
            child_numeric = in_numeric_section or k_low in {
                "metrics", "results", "models", "benchmarks", "sensitivity",
                "sensitivity_analysis", "robustness", "tasks", "summary",
            }
            if k_low in ("provenance", "source_type"):
                continue
            _walk_results_node(v, child_path, child_numeric, local_prov, errors, state)

    elif isinstance(node, list):
        for i, item in enumerate(node):
            _walk_results_node(item, f"{path_str}[{i}]", in_numeric_section, inherited_prov, errors, state)

    elif node is None:
        if in_numeric_section:
            errors.append(f"Null (None) value in results metric/section at {path_str}")

    elif isinstance(node, bool):
        return

    elif isinstance(node, (int, float)):
        if not math.isfinite(node):
            errors.append(f"Non-finite numeric value ({node}) at {path_str}")
        elif in_numeric_section:
            state["finite_num_count"] += 1

    elif isinstance(node, str):
        if in_numeric_section and NONFINITE_STR_RE.match(node.strip()):
            errors.append(f"Non-finite or placeholder string '{node}' at {path_str}")
        else:
            hit = PLACEHOLDER_SUBSTR_RE.search(node)
            if hit:
                errors.append(f"Placeholder marker '{hit.group(0)}' at {path_str}")


def _extract_seed(data: Dict[str, Any]) -> Tuple[bool, Any]:
    if "seed" in data:
        return True, data["seed"]
    for container in ("metadata", "reproducibility", "config", "environment"):
        sub = data.get(container)
        if isinstance(sub, dict) and "seed" in sub:
            return True, sub["seed"]
    return False, None


def _norm_kpi_id(text: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(text).strip())
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_").lower()
    return s


def _kpi_semantic_tokens(text: str) -> Set[str]:
    norm = _norm_kpi_id(text)
    toks: Set[str] = set()
    for part in norm.split("_"):
        if not part:
            continue
        if part in KPI_UNIT_STOP_TOKENS:
            continue
        if part.isdigit() and len(part) <= 2:
            continue
        toks.add(part)
    return toks


def _collect_headline_kpi_pool(data: Dict[str, Any]) -> Tuple[Set[str], List[Set[str]]]:
    """Collect decision/headline KPI identifiers from headline_metrics, metrics, tables, regimes, scenarios, and MC."""
    exact_pool: Set[str] = set()
    token_pool: List[Set[str]] = []

    meta_skip = {
        "value", "unit", "units", "decimals", "provenance", "source_type",
        "in_summary", "required", "label", "aliases", "formatted",
        "ci_low", "ci_high", "mean", "std", "median", "n_draws",
        "perturbation_band_pct", "mc_keys", "perturbed_params",
        "exogenous_multipliers_perturbed", "kkt_residual", "max_residual",
        "domain", "id", "x", "t_start",
    }

    def _add_label(raw: str) -> None:
        nk = _norm_kpi_id(raw)
        if not nk or nk in meta_skip:
            return
        exact_pool.add(nk)
        toks = _kpi_semantic_tokens(nk)
        if toks:
            token_pool.append(toks)
            stripped = "_".join(sorted(toks))
            if stripped:
                exact_pool.add(stripped)

    def _walk_metric_dict(obj: Any, depth: int = 0) -> None:
        if depth > 4:
            return
        if isinstance(obj, dict):
            for k, v in obj.items():
                kl = str(k).lower()
                if kl in meta_skip:
                    continue
                _add_label(str(k))
                if isinstance(v, dict):
                    if isinstance(v.get("label"), str):
                        _add_label(v["label"])
                    if not ("value" in v and not isinstance(v["value"], (dict, list))):
                        _walk_metric_dict(v, depth + 1)
        elif isinstance(obj, list):
            for item in obj:
                if isinstance(item, dict):
                    _walk_metric_dict(item, depth + 1)

    for top_k in ("headline_metrics", "metrics", "summary_metrics", "summary", "decision_metrics", "policy_metrics", "kpis"):
        if top_k in data:
            _walk_metric_dict(data[top_k])

    tables = data.get("tables")
    if isinstance(tables, dict):
        for tkey, tval in tables.items():
            _add_label(str(tkey))
            if isinstance(tval, list):
                for row in tval:
                    if isinstance(row, dict):
                        for col_k, col_v in row.items():
                            _add_label(str(col_k))
                            if isinstance(col_v, str) and len(col_v) <= 64:
                                _add_label(col_v)
            elif isinstance(tval, dict):
                for row_k, row_v in tval.items():
                    _add_label(str(row_k))
                    if isinstance(row_v, dict):
                        for col_k in row_v.keys():
                            _add_label(str(col_k))

    # Extract decision-level scenario / regime / intervention output keys (not arbitrary internal model intermediates)
    decision_containers = {
        "scenarios", "regimes", "regime_eval", "policy_regimes",
        "interventions", "policies", "portfolios", "totals",
    }

    def _walk_decision_blocks(node: Any, depth: int = 0) -> None:
        if depth > 6 or not isinstance(node, dict):
            return
        for k, v in node.items():
            kl = str(k).lower()
            if kl == "verification_checks":
                continue
            if kl in decision_containers and isinstance(v, (dict, list)):
                _walk_metric_dict(v, 0)
            elif isinstance(v, dict):
                _walk_decision_blocks(v, depth + 1)

    _walk_decision_blocks(data, 0)

    for skey in ("sensitivity", "sensitivity_analysis"):
        sens = data.get(skey)
        if isinstance(sens, dict):
            mc = sens.get("monte_carlo")
            if isinstance(mc, dict):
                for mk in mc.keys():
                    mkl = str(mk).lower()
                    if mkl not in meta_skip and not mkl.startswith("pct_"):
                        _add_label(str(mk))

    return exact_pool, token_pool


def _kpi_links_to_headline_pool(
    kpi_raw: str,
    param_raw: str,
    exact_pool: Set[str],
    token_pool: List[Set[str]],
) -> Tuple[bool, str]:
    """Verify downstream_kpi links to a real decision/headline KPI rather than a self-referential/orphaned index."""
    kpi_norm = _norm_kpi_id(kpi_raw)
    param_norm = _norm_kpi_id(param_raw)
    if not kpi_norm:
        return False, "empty KPI identifier"

    kpi_toks = _kpi_semantic_tokens(kpi_norm)
    param_toks = _kpi_semantic_tokens(param_norm)

    # Check exact or stripped-unit match in headline/decision KPI pool
    kpi_stripped = "_".join(sorted(kpi_toks))
    in_exact = (kpi_norm in exact_pool) or (bool(kpi_stripped) and kpi_stripped in exact_pool)
    if not in_exact and len(kpi_norm) >= 6:
        for pk in exact_pool:
            if len(pk) >= 6 and (kpi_norm == pk or pk in kpi_norm or kpi_norm in pk):
                # Avoid weak single-word substring collision when multi-token
                if len(kpi_toks) <= 1 or len(_kpi_semantic_tokens(pk) & kpi_toks) >= 2:
                    in_exact = True
                    break

    # Self-referential check: testing parameter X only against X without touching a headline KPI
    if (kpi_norm == param_norm or (kpi_toks and kpi_toks == param_toks)) and not in_exact:
        return False, f"self-referential target '{kpi_raw}' mirrors parameter '{param_raw}'"

    if in_exact:
        return True, ""

    if not exact_pool:
        return True, ""

    # Token-overlap check against any single headline/table/scenario/regime/MC KPI
    if len(kpi_toks) >= 2:
        for ptoks in token_pool:
            if len(kpi_toks & ptoks) >= 2:
                return True, ""
    elif len(kpi_toks) == 1:
        tok_only = next(iter(kpi_toks))
        for ptoks in token_pool:
            if ptoks == {tok_only}:
                return True, ""

    return False, f"'{kpi_raw}' does not match any headline, table, scenario, regime, or Monte Carlo decision KPI"


def _validate_active_parameter_tests(
    apt: Any,
    data: Dict[str, Any],
    strict_all: bool,
    errors: List[str],
    warnings: List[str],
) -> None:
    """Enforce non-zero numeric output delta and downstream headline/decision KPI linkage."""
    exact_pool, token_pool = _collect_headline_kpi_pool(data)

    entries: List[Tuple[str, Dict[str, Any]]] = []
    if isinstance(apt, dict):
        for k, v in apt.items():
            if isinstance(v, dict):
                entries.append((str(k), v))
            else:
                errors.append(f"active_parameter_tests.{k} must be a JSON object")
    elif isinstance(apt, list):
        for idx, item in enumerate(apt):
            if isinstance(item, dict):
                label = str(item.get("name") or item.get("parameter") or f"[{idx}]")
                entries.append((label, item))
            else:
                errors.append(f"active_parameter_tests[{idx}] must be a JSON object")

    signed_assertion_count = 0

    for test_name, item in entries:
        param_name = str(item.get("parameter") or item.get("param") or test_name)

        # 1. Explicit numeric output delta check (dead/zero-effect parameter rejection)
        found_delta = False
        delta_val: Optional[float] = None
        delta_key_used: str = ""
        for dkey in ACTIVE_PARAM_DELTA_KEYS:
            if dkey in item and item[dkey] is not None and not isinstance(item[dkey], bool):
                if isinstance(item[dkey], (int, float)):
                    found_delta = True
                    delta_val = float(item[dkey])
                    delta_key_used = dkey
                    break
        if not found_delta:
            errors.append(
                f"active_parameter_tests.{test_name} missing explicit numeric output delta "
                f"(expected one of {', '.join(ACTIVE_PARAM_DELTA_KEYS[:6])})"
            )
        elif delta_val is None or not math.isfinite(delta_val) or abs(delta_val) == 0.0:
            errors.append(
                f"Dead parameter or zero-effect test at active_parameter_tests.{test_name} (delta={delta_val})"
            )

        # 1b. Optional expected_sign physical monotonicity enforcement
        raw_exp_sign = item.get("expected_sign")
        if raw_exp_sign is not None:
            if not isinstance(raw_exp_sign, str) or not raw_exp_sign.strip():
                errors.append(
                    f"active_parameter_tests[{test_name}].expected_sign must be a non-empty string ('+', '-', or 'nonzero')"
                )
            else:
                norm_sign = raw_exp_sign.strip().lower()
                if norm_sign in EXPECTED_SIGN_POS or norm_sign in EXPECTED_SIGN_NEG:
                    signed_assertion_count += 1
                    # Normalize response sign relative to perturbation direction if provided
                    p_sign = 1.0
                    raw_ps = item.get("perturbation_sign")
                    raw_dp = item.get("delta_param")
                    if raw_ps is not None:
                        if isinstance(raw_ps, bool):
                            errors.append(f"active_parameter_tests[{test_name}].perturbation_sign cannot be boolean")
                        elif isinstance(raw_ps, (int, float)):
                            if not math.isfinite(raw_ps) or raw_ps == 0:
                                errors.append(f"active_parameter_tests[{test_name}].perturbation_sign must be non-zero")
                            else:
                                p_sign = 1.0 if raw_ps > 0 else -1.0
                        elif isinstance(raw_ps, str):
                            ps_low = raw_ps.strip().lower()
                            if ps_low in EXPECTED_SIGN_POS:
                                p_sign = 1.0
                            elif ps_low in EXPECTED_SIGN_NEG:
                                p_sign = -1.0
                            else:
                                errors.append(
                                    f"Invalid perturbation_sign '{raw_ps}' at active_parameter_tests[{test_name}]"
                                )
                    elif raw_dp is not None and not isinstance(raw_dp, bool) and isinstance(raw_dp, (int, float)):
                        if not math.isfinite(raw_dp) or raw_dp == 0:
                            errors.append(f"active_parameter_tests[{test_name}].delta_param must be finite and non-zero")
                        else:
                            p_sign = 1.0 if raw_dp > 0 else -1.0

                    if found_delta and delta_val is not None and math.isfinite(delta_val):
                        eff_delta = delta_val * p_sign
                        if norm_sign in EXPECTED_SIGN_POS and eff_delta <= 0.0:
                            errors.append(
                                f"Physical sign inversion in active_parameter_tests[{test_name}]: "
                                f"expected_sign='{raw_exp_sign}' requires positive response, "
                                f"got {delta_key_used}={delta_val:g} (perturbation_sign={p_sign:+g})"
                            )
                        elif norm_sign in EXPECTED_SIGN_NEG and eff_delta >= 0.0:
                            errors.append(
                                f"Physical sign inversion in active_parameter_tests[{test_name}]: "
                                f"expected_sign='{raw_exp_sign}' requires negative response, "
                                f"got {delta_key_used}={delta_val:g} (perturbation_sign={p_sign:+g})"
                            )
                elif norm_sign not in EXPECTED_SIGN_ANY:
                    errors.append(
                        f"Invalid expected_sign '{raw_exp_sign}' at active_parameter_tests[{test_name}] "
                        "(expected '+', '-', or 'nonzero')"
                    )

        # 2. Downstream headline/decision KPI linkage check
        kpi_val: Optional[str] = None
        for kkey in ACTIVE_PARAM_KPI_KEYS:
            raw_kv = item.get(kkey)
            if raw_kv is not None:
                if isinstance(raw_kv, str) and raw_kv.strip():
                    kpi_val = raw_kv.strip()
                else:
                    errors.append(f"active_parameter_tests.{test_name}.{kkey} must be a non-empty string")
                    kpi_val = ""
                break

        if kpi_val is None:
            msg = (
                f"active_parameter_tests.{test_name} omits 'downstream_kpi' naming a headline/decision KPI"
            )
            if strict_all:
                errors.append(msg + " (required under --strict-all)")
            else:
                warnings.append(msg)
        elif kpi_val:
            ph = _has_placeholder(kpi_val, check_exact_empty=True)
            if ph:
                errors.append(f"active_parameter_tests.{test_name}.downstream_kpi contains {ph}")
            else:
                linked, reason = _kpi_links_to_headline_pool(kpi_val, param_name, exact_pool, token_pool)
                if not linked:
                    errors.append(
                        f"Orphaned/unlinked parameter test at active_parameter_tests.{test_name}: "
                        f"parameter '{param_name}' tests {reason}"
                    )

    if strict_all and entries and signed_assertion_count == 0:
        warnings.append(
            "No active_parameter_tests entry declares a directional 'expected_sign' ('+'/'-'); "
            "add signed physical monotonicity assertions to catch silent sign inversions"
        )


def _validate_mc_rank_invariance(data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Detect suspicious 100% Monte Carlo rank invariance lacking exogenous/policy multiplier perturbation."""
    errors: List[str] = []
    warnings: List[str] = []

    sens_root = data.get("sensitivity") if isinstance(data.get("sensitivity"), dict) else data.get("sensitivity_analysis")
    if not isinstance(sens_root, dict):
        return errors, warnings

    # 1. Extract Monte Carlo draw count N
    n_draws = 0
    draw_keys = {"n_draws", "n_mc", "n_mc_ensembles", "mc_draws", "num_draws", "n_samples", "draws", "simulations"}

    def _find_draws(node: Any) -> None:
        nonlocal n_draws
        if isinstance(node, dict):
            for k, v in node.items():
                if str(k).lower() in draw_keys and isinstance(v, (int, float)) and not isinstance(v, bool):
                    n_draws = max(n_draws, int(v))
                elif isinstance(v, dict):
                    _find_draws(v)

    _find_draws(sens_root)
    if isinstance(data.get("metadata"), dict):
        _find_draws(data["metadata"])

    if n_draws < 50:
        return errors, warnings

    # 2. Scan sensitivity & headline metrics for >=99.9% (or >=0.999) rank invariance / dominance retention
    inv_hits: List[str] = []

    def _scan_inv(node: Any, prefix: str = "") -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                kl = str(k).lower()
                path_k = f"{prefix}.{k}" if prefix else str(k)
                if RANK_INV_KEY_RE.search(kl):
                    num_v: Optional[float] = None
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        num_v = float(v)
                    elif isinstance(v, dict) and isinstance(v.get("value"), (int, float)) and not isinstance(v.get("value"), bool):
                        num_v = float(v["value"])
                    if num_v is not None and math.isfinite(num_v):
                        is_unit_corr = ("spearman" in kl or "kendall" in kl) or (0.0 <= num_v <= 1.0 and "pct" not in kl)
                        if (is_unit_corr and num_v >= 0.999) or (not is_unit_corr and num_v >= 99.9):
                            inv_hits.append(f"{path_k}={num_v}")
                if isinstance(v, dict):
                    _scan_inv(v, path_k)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                if isinstance(item, dict):
                    _scan_inv(item, f"{prefix}[{idx}]")

    _scan_inv(sens_root, "sensitivity")
    for hkey in ("headline_metrics", "metrics"):
        if isinstance(data.get(hkey), dict):
            _scan_inv(data[hkey], hkey)

    if not inv_hits:
        return errors, warnings

    # 3. Inspect perturbed parameter lists & exogenous multiplier flag
    explicit_mc_params: List[str] = []
    oat_params: List[str] = []
    exog_flag = False

    def _collect_pert_info(node: Any) -> None:
        nonlocal exog_flag
        if isinstance(node, dict):
            if node.get("exogenous_multipliers_perturbed") is True:
                exog_flag = True
            for pkey in ("perturbed_params", "mc_keys", "mc_params", "parameters", "swept_params"):
                pv = node.get(pkey)
                if isinstance(pv, list):
                    explicit_mc_params.extend(str(x) for x in pv if str(x).strip())
                elif isinstance(pv, dict):
                    explicit_mc_params.extend(str(x) for x in pv.keys() if str(x).strip())
            for okey in ("oat", "oat_local", "oat_sweeps", "oat_parameters"):
                ov = node.get(okey)
                if isinstance(ov, dict):
                    oat_params.extend(str(x) for x in ov.keys() if str(x).lower() not in {"provenance", "source_type"})
                elif isinstance(ov, list):
                    oat_params.extend(str(x.get("parameter") or x.get("name") or i) for i, x in enumerate(ov) if isinstance(x, dict))
            for v in node.values():
                if isinstance(v, dict):
                    _collect_pert_info(v)

    _collect_pert_info(sens_root)

    # 4. Detect whether results.json compares multiple policy regimes / options
    has_multiple_regimes = False
    regime_keys = {"regime_eval", "regimes", "policy_regimes", "policy_options", "interventions", "governance_regimes", "portfolios"}

    def _detect_regimes(node: Any, depth: int = 0) -> None:
        nonlocal has_multiple_regimes
        if has_multiple_regimes or depth > 6:
            return
        if isinstance(node, dict):
            for k, v in node.items():
                kl = str(k).lower()
                if kl == "verification_checks":
                    continue
                if kl in regime_keys and isinstance(v, (dict, list)) and len(v) >= 2:
                    has_multiple_regimes = True
                    return
                if kl.startswith("pct_") and "_beats_" in kl:
                    has_multiple_regimes = True
                    return
                if isinstance(v, dict):
                    _detect_regimes(v, depth + 1)

    _detect_regimes(data, 0)

    mc_distinct = set(explicit_mc_params)
    all_distinct = mc_distinct if mc_distinct else set(oat_params)
    exog_in_mc_keys = len(mc_distinct) >= 5 and any(POLICY_MULT_KEY_RE.search(p) for p in mc_distinct)
    exog_covered = exog_flag or exog_in_mc_keys

    if len(all_distinct) < 5 or (has_multiple_regimes and not exog_covered):
        sample_hits = ", ".join(inv_hits[:3])
        errors.append(
            f"Suspicious 100% Monte Carlo rank invariance ({sample_hits}, N={n_draws}) without full "
            "exogenous/policy multiplier perturbation — expand MC/OAT to include all regime-differentiating "
            "multipliers and composite weights"
        )

    return errors, warnings


def _validate_verification_checks(
    data: Dict[str, Any],
    strict_all: bool = False,
    require_verification: bool = False,
) -> Tuple[List[str], List[str]]:
    """Validate Stage 4 verification_checks invariant ledger and downstream KPI linkage."""
    errors: List[str] = []
    warnings: List[str] = []

    if "verification_checks" not in data:
        msg = (
            "results.json omits 'verification_checks' invariant ledger "
            "(required: active_parameter_tests, physical_invariants, solver_convergence)"
        )
        if strict_all or require_verification:
            errors.append(msg)
        else:
            warnings.append(msg)
        return errors, warnings

    vc = data["verification_checks"]
    if not isinstance(vc, dict) or not vc:
        errors.append("results.json 'verification_checks' must be a non-empty JSON object")
        return errors, warnings

    for group in REQUIRED_VERIFICATION_GROUPS:
        gval = vc.get(group)
        if not isinstance(gval, (dict, list)) or len(gval) == 0:
            msg = f"results.json 'verification_checks' missing non-empty '{group}' block"
            if strict_all:
                errors.append(msg + " (required under --strict-all when verification_checks is present)")
            else:
                warnings.append(msg)

    checks_found = 0

    def _walk_vc(node: Any, path_str: str) -> None:
        nonlocal checks_found
        if isinstance(node, dict):
            if "passed" in node:
                checks_found += 1
                pval = node["passed"]
                if not isinstance(pval, bool):
                    errors.append(
                        f"verification_checks.{path_str}.passed must be boolean true/false, got {pval!r}"
                    )
                elif pval is False:
                    detail = node.get("detail") or node.get("message") or node.get("reason") or ""
                    suffix = f" ({detail})" if detail else ""
                    errors.append(f"Stage 4 verification check FAILED at verification_checks.{path_str}{suffix}")
                return
            for k, v in node.items():
                sub_p = f"{path_str}.{k}" if path_str else str(k)
                _walk_vc(v, sub_p)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                label = ""
                if isinstance(item, dict) and item.get("name"):
                    label = f"[{item['name']}]"
                else:
                    label = f"[{idx}]"
                _walk_vc(item, f"{path_str}{label}")

    _walk_vc(vc, "")
    if checks_found == 0:
        errors.append(
            "results.json 'verification_checks' contains zero check items with boolean 'passed' status"
        )

    # Enforce active_parameter_tests non-zero output delta & downstream KPI linkage whenever present
    apt = vc.get("active_parameter_tests")
    if isinstance(apt, (dict, list)) and len(apt) > 0:
        _validate_active_parameter_tests(apt, data, strict_all, errors, warnings)

    return errors, warnings


def _extract_finite_number(val: Any) -> Optional[float]:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)) and math.isfinite(val):
        return float(val)
    if isinstance(val, dict) and "value" in val:
        inner = val["value"]
        if not isinstance(inner, bool) and isinstance(inner, (int, float)) and math.isfinite(inner):
            return float(inner)
    return None


def _norm_unit_rate(val: float, is_pct_key: bool = False) -> Optional[float]:
    """Normalize a probability/rate in [0, 1] or [0, 100] into [0, 1]."""
    if not math.isfinite(val) or val < 0.0:
        return None
    if is_pct_key:
        return val / 100.0 if val <= 100.0 else None
    if val <= 1.0:
        return val
    if val <= 100.0:
        return val / 100.0
    return None


def _validate_regime_switch_verification(data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Verify claimed regime-switch regions actually invert the winner and do not hide Rank-1."""
    errors: List[str] = []
    warnings: List[str] = []

    def _check_switch_grid(
        grid_node: Any,
        path_str: str,
        parent_sp: Optional[float] = None,
        parent_pair: Optional[Sequence[Any]] = None,
    ) -> None:
        sp: Optional[float] = parent_sp
        claimed_pair: Optional[Sequence[Any]] = parent_pair
        grid_x: List[float] = []
        top1_seq: List[str] = []

        if isinstance(grid_node, dict):
            for spk in ("switch_point", "crossover_value", "threshold", "switch_value"):
                cand_sp = _extract_finite_number(grid_node.get(spk))
                if cand_sp is not None:
                    sp = cand_sp
                    break
            for pk in ("claimed_pair", "switch_pair", "pair", "policies"):
                pv = grid_node.get(pk)
                if isinstance(pv, list) and len(pv) >= 2:
                    claimed_pair = pv
                    break
            raw_top1 = None
            for tk in ("top1", "winner", "winners", "best_policy", "best_policies"):
                if isinstance(grid_node.get(tk), list):
                    raw_top1 = grid_node[tk]
                    break
            raw_x = None
            for xk in ("values", "param_values", "grid", "x", "weights", "points"):
                if isinstance(grid_node.get(xk), list):
                    raw_x = grid_node[xk]
                    break
            if isinstance(raw_top1, list):
                top1_seq = [str(w).strip().lower() for w in raw_top1 if str(w).strip()]
            if isinstance(raw_x, list) and len(raw_x) == len(top1_seq):
                parsed_x = [_extract_finite_number(xv) for xv in raw_x]
                if all(px is not None for px in parsed_x):
                    grid_x = [float(px) for px in parsed_x if px is not None]
        elif isinstance(grid_node, list):
            for row in grid_node:
                if not isinstance(row, dict):
                    continue
                w_val = None
                for tk in ("top1", "winner", "best_policy"):
                    if row.get(tk) is not None and str(row.get(tk)).strip():
                        w_val = str(row[tk]).strip().lower()
                        break
                if w_val is None:
                    continue
                top1_seq.append(w_val)
                x_val = None
                for xk in ("value", "param", "param_value", "x", "weight", "point"):
                    cand_x = _extract_finite_number(row.get(xk))
                    if cand_x is not None:
                        x_val = cand_x
                        break
                if x_val is not None:
                    grid_x.append(x_val)
            if len(grid_x) != len(top1_seq):
                grid_x = []

        if not top1_seq or sp is None or not claimed_pair:
            return
        claimed_set = {str(p).strip().lower() for p in claimed_pair if str(p).strip()}
        if not claimed_set:
            return

        if grid_x and len(grid_x) == len(top1_seq):
            left_side = [w for xv, w in zip(grid_x, top1_seq) if xv < sp]
            right_side = [w for xv, w in zip(grid_x, top1_seq) if xv >= sp]
            left_dom = bool(left_side) and (sum(1 for w in left_side if w in claimed_set) > len(left_side) / 2.0)
            right_dom = bool(right_side) and (sum(1 for w in right_side if w in claimed_set) > len(right_side) / 2.0)
            if not (left_dom or right_dom):
                errors.append(
                    f"Hidden Rank-1 dominance in {path_str}: claimed_pair {list(claimed_pair)} "
                    f"does not dominate either side of switch_point={sp:g} in top1 sequence"
                )
        else:
            if not any(w in claimed_set for w in top1_seq):
                errors.append(
                    f"Hidden Rank-1 dominance in {path_str}: claimed_pair {list(claimed_pair)} "
                    f"never appears as top1 winner around switch_point={sp:g}"
                )

    def _inspect_switch_node(node: Any, path_str: str) -> None:
        if isinstance(node, dict):
            # 1. Challenger win probability in claimed switch region must exceed 0.50
            for pkey in (
                "alt_win_prob_in_switch_region",
                "alt_win_prob_in_switch_region_pct",
                "challenger_win_prob",
                "challenger_win_prob_pct",
            ):
                if pkey in node and node[pkey] is not None:
                    raw_num = _extract_finite_number(node[pkey])
                    if raw_num is not None:
                        prob = _norm_unit_rate(raw_num, is_pct_key=pkey.endswith("_pct"))
                        if prob is None:
                            errors.append(f"Out-of-range switch probability at {path_str}.{pkey}={raw_num}")
                        elif prob <= 0.50:
                            errors.append(
                                f"Claimed regime-switch region does not invert the winner at {path_str}.{pkey}: "
                                f"challenger win prob {prob:.3f} <= 0.50"
                            )

            # 2. Slice must include baseline vector
            if node.get("slice_contains_baseline") is False:
                errors.append(f"Parametric switch slice omits the baseline weight/parameter vector at {path_str}")

            # 3. Crossing must compare Rank-1 vs challenger (never hidden-Rank-1 Rank-2 vs Rank-3)
            if node.get("compares_rank1_vs_challenger") is False:
                errors.append(
                    f"Switch crossing compares non-Rank-1 alternatives while hiding the dominant Rank-1 policy at {path_str}"
                )

            # 4. Grid top1 dominance verification
            node_sp: Optional[float] = None
            for spk in ("switch_point", "crossover_value", "threshold", "switch_value"):
                cand_sp = _extract_finite_number(node.get(spk))
                if cand_sp is not None:
                    node_sp = cand_sp
                    break
            node_pair: Optional[Sequence[Any]] = None
            for pk in ("claimed_pair", "switch_pair", "pair", "policies"):
                pv = node.get(pk)
                if isinstance(pv, list) and len(pv) >= 2:
                    node_pair = pv
                    break

            _check_switch_grid(node, path_str, parent_sp=node_sp, parent_pair=node_pair)
            if "switch_grid" in node and isinstance(node["switch_grid"], (dict, list)):
                _check_switch_grid(
                    node["switch_grid"],
                    f"{path_str}.switch_grid",
                    parent_sp=node_sp,
                    parent_pair=node_pair,
                )

            for k, v in node.items():
                if k == "switch_grid":
                    continue
                if isinstance(v, (dict, list)):
                    _inspect_switch_node(v, f"{path_str}.{k}")
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                if isinstance(item, (dict, list)):
                    _inspect_switch_node(item, f"{path_str}[{idx}]")

    def _find_switch_blocks(node: Any, prefix: str, depth: int = 0) -> None:
        if depth > 6 or not isinstance(node, dict):
            return
        for k, v in node.items():
            kl = str(k).lower()
            child_p = f"{prefix}.{k}" if prefix else str(k)
            if kl in REGIME_SWITCH_BLOCK_KEYS and isinstance(v, (dict, list)):
                _inspect_switch_node(v, child_p)
            elif isinstance(v, dict):
                _find_switch_blocks(v, child_p, depth + 1)

    for root_k in ("sensitivity", "sensitivity_analysis", "verification_checks"):
        sub = data.get(root_k)
        if isinstance(sub, dict):
            _find_switch_blocks(sub, root_k, 0)
    for top_k, top_v in data.items():
        if str(top_k).lower() in REGIME_SWITCH_BLOCK_KEYS and isinstance(top_v, (dict, list)):
            _inspect_switch_node(top_v, str(top_k))

    return errors, warnings


def _validate_solver_parity(data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Enforce cross-sweep CFL stability, simulation completion rate, horizon parity, and timestep checks."""
    errors: List[str] = []
    warnings: List[str] = []

    def _inspect_parity_dict(node: Dict[str, Any], path_str: str, parent_ctx: Dict[str, Any]) -> None:
        merged_ctx = dict(parent_ctx)
        for k, v in node.items():
            if not isinstance(v, (dict, list)):
                merged_ctx[str(k).lower()] = v

        # 1. CFL stability gate
        for ckey in ("mc_cfl", "oat_cfl", "cfl_number", "main_cfl", "max_cfl"):
            if ckey in node and node[ckey] is not None:
                cval = _extract_finite_number(node[ckey])
                if cval is not None and cval >= 1.0:
                    errors.append(
                        f"CFL stability violation in solver sweep at {path_str}.{ckey}={cval:g} (>= 1.0)"
                    )

        # 2. Completion rate gate (< 0.95 -> hard error)
        for rkey in ("mc_completion_rate", "oat_completion_rate", "mc_completion_rate_pct", "oat_completion_rate_pct"):
            if rkey in node and node[rkey] is not None:
                rval = _extract_finite_number(node[rkey])
                if rval is not None:
                    rate = _norm_unit_rate(rval, is_pct_key=rkey.endswith("_pct"))
                    if rate is None:
                        errors.append(f"Out-of-range completion rate at {path_str}.{rkey}={rval:g}")
                    elif rate < 0.95:
                        errors.append(
                            f"Incomplete simulation horizon truncation in OAT/MC sweep at {path_str}.{rkey}: "
                            f"completion rate {rate * 100.0:.1f}% < 95%"
                        )

        # 3. Horizon parity gate (oat/mc horizon < 99% of main horizon -> hard error)
        main_h: Optional[float] = None
        main_h_key = ""
        for mh_k in ("main_horizon", "main_t_max"):
            cand = _extract_finite_number(merged_ctx.get(mh_k))
            if cand is not None and cand > 0.0:
                main_h = cand
                main_h_key = mh_k
                break
        if main_h is not None:
            for sh_k in ("oat_horizon", "oat_t_max", "mc_horizon", "mc_t_max"):
                if sh_k in node and node[sh_k] is not None:
                    sh_val = _extract_finite_number(node[sh_k])
                    if sh_val is not None and sh_val < main_h * 0.99:
                        errors.append(
                            f"Silent OAT/MC horizon truncation below main simulation horizon at {path_str}: "
                            f"{sh_k}={sh_val:g} < 0.99 * {main_h_key}={main_h:g}"
                        )

        # 4. Timestep coarsening warning (mc_dt / oat_dt > 1.01 * main_dt without coarsening_validated)
        main_dt = _extract_finite_number(merged_ctx.get("main_dt"))
        coarsening_ok = (node.get("coarsening_validated") is True) or (merged_ctx.get("coarsening_validated") is True)
        if main_dt is not None and main_dt > 0.0 and not coarsening_ok:
            for dt_k in ("mc_dt", "oat_dt"):
                if dt_k in node and node[dt_k] is not None:
                    dt_val = _extract_finite_number(node[dt_k])
                    if dt_val is not None and dt_val > main_dt * 1.01:
                        warnings.append(
                            f"Unvalidated solver timestep coarsening at {path_str}: "
                            f"{dt_k}={dt_val:g} > main_dt={main_dt:g} without 'coarsening_validated': true"
                        )

        for k, v in node.items():
            if isinstance(v, dict):
                _inspect_parity_dict(v, f"{path_str}.{k}", merged_ctx)
            elif isinstance(v, list):
                for idx, item in enumerate(v):
                    if isinstance(item, dict):
                        _inspect_parity_dict(item, f"{path_str}.{k}[{idx}]", merged_ctx)

    def _walk_parity_target(target: Any, path_str: str) -> None:
        if isinstance(target, dict):
            _inspect_parity_dict(target, path_str, {})
        elif isinstance(target, list):
            for idx, item in enumerate(target):
                if isinstance(item, dict):
                    _inspect_parity_dict(item, f"{path_str}[{idx}]", {})

    vc = data.get("verification_checks")
    if isinstance(vc, dict):
        if "solver_convergence" in vc:
            _walk_parity_target(vc["solver_convergence"], "verification_checks.solver_convergence")
        if "solver_parity" in vc:
            _walk_parity_target(vc["solver_parity"], "verification_checks.solver_parity")

    for skey in ("sensitivity", "sensitivity_analysis"):
        sens = data.get(skey)
        if isinstance(sens, dict) and "solver_parity" in sens:
            _walk_parity_target(sens["solver_parity"], f"{skey}.solver_parity")

    if "solver_parity" in data:
        _walk_parity_target(data["solver_parity"], "solver_parity")

    return errors, warnings


def _validate_mc_heavy_tail_dispersion(data: Dict[str, Any]) -> List[str]:
    """Emit diagnostic warning when Monte Carlo summary statistics exhibit extreme heavy-tail/bifurcation skew."""
    warnings: List[str] = []
    seen_paths: Set[str] = set()

    def _scan_mc(node: Any, path_str: str, in_mc_scope: bool) -> None:
        if isinstance(node, dict):
            if in_mc_scope and "mean" in node and "median" in node and ("std" in node or "sd" in node):
                mean_v = _extract_finite_number(node.get("mean"))
                med_v = _extract_finite_number(node.get("median"))
                std_v = _extract_finite_number(node.get("std") if "std" in node else node.get("sd"))
                if (
                    mean_v is not None
                    and med_v is not None
                    and std_v is not None
                    and abs(med_v) > 1e-6
                    and (std_v / abs(med_v)) > 5.0
                    and (abs(mean_v - med_v) / abs(med_v)) > 1.0
                    and path_str not in seen_paths
                ):
                    seen_paths.add(path_str)
                    warnings.append(
                        f"Heavy-tail or bifurcation dispersion at {path_str} "
                        f"(mean={mean_v:.4g}, median={med_v:.4g}, std={std_v:.4g}); "
                        "disclose tail quantiles explicitly and verify RK4-vs-RK45 adaptive stability"
                    )
            for k, v in node.items():
                kl = str(k).lower()
                if kl == "verification_checks":
                    continue
                child_scope = in_mc_scope or kl in {"sensitivity", "sensitivity_analysis", "monte_carlo"}
                child_p = f"{path_str}.{k}" if path_str else str(k)
                if isinstance(v, (dict, list)):
                    _scan_mc(v, child_p, child_scope)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                if isinstance(item, (dict, list)):
                    _scan_mc(item, f"{path_str}[{idx}]", in_mc_scope)

    _scan_mc(data, "", False)
    return warnings


def validate_results_json(
    path: PathLike,
    strict_all: bool = False,
    require_verification: bool = False,
) -> Tuple[List[str], List[str]]:
    """Validate Stage 4 results.json for finite metrics, provenance tags, seed, sensitivity, and verification checks."""
    errors: List[str] = []
    warnings: List[str] = []

    data, load_errs = _load_json_file(path, "results.json")
    if load_errs:
        return load_errs, warnings

    if not isinstance(data, dict):
        return ["results.json root must be a JSON object"], warnings

    if not data:
        return ["results.json is empty"], warnings

    # 1. Fixed RNG seed check
    found_seed, seed_val = _extract_seed(data)
    if not found_seed:
        errors.append("results.json missing reproducible RNG 'seed' (place at root or inside metadata/reproducibility)")
    elif isinstance(seed_val, bool) or not isinstance(seed_val, int):
        errors.append(f"results.json 'seed' must be an integer, got {seed_val!r}")

    # 2. Sensitivity section check
    sens_key = "sensitivity" if "sensitivity" in data else ("sensitivity_analysis" if "sensitivity_analysis" in data else None)
    if sens_key is None:
        errors.append("results.json missing mandatory 'sensitivity' section")
    else:
        sens_val = data[sens_key]
        if not isinstance(sens_val, (dict, list)) or len(sens_val) == 0:
            errors.append(f"results.json '{sens_key}' section must be a non-empty object or list")

    # 3. Recursive walk for finite numbers, None rejection, placeholders, and provenance tags
    state: Dict[str, Any] = {
        "valid_prov_count": 0,
        "finite_num_count": 0,
        "untagged_metrics": [],
    }
    _walk_results_node(data, "", False, False, errors, state)

    if state["valid_prov_count"] == 0:
        errors.append(
            "results.json missing 'provenance' or 'source_type' tags separating empirical, simulated, and projected values"
        )
    if state["untagged_metrics"]:
        sample = ", ".join(state["untagged_metrics"][:5])
        errors.append(f"Untagged metric block(s) lacking provenance/source_type: {sample}")
    if state["finite_num_count"] == 0:
        warnings.append("results.json contains no finite numeric values inside recognized metric/sensitivity sections")

    # 4. Stage 4 verification_checks invariant ledger & downstream KPI linkage validation
    vc_e, vc_w = _validate_verification_checks(data, strict_all=strict_all, require_verification=require_verification)
    errors.extend(vc_e)
    warnings.extend(vc_w)

    # 5. Anti-fake-100%-invariance & policy-multiplier coverage gate
    mc_e, mc_w = _validate_mc_rank_invariance(data)
    errors.extend(mc_e)
    warnings.extend(mc_w)

    # 6. Regime-switch statistical & hidden-Rank-1 verification gate
    sw_e, sw_w = _validate_regime_switch_verification(data)
    errors.extend(sw_e)
    warnings.extend(sw_w)

    # 7. Cross-sweep solver parity, CFL stability, and completion horizon gate
    sp_e, sp_w = _validate_solver_parity(data)
    errors.extend(sp_e)
    warnings.extend(sp_w)

    # 8. Heavy-tail / bifurcation dispersion diagnostic warning for MC summaries
    warnings.extend(_validate_mc_heavy_tail_dispersion(data))

    return errors, warnings


def _validate_figure_requests(path: pathlib.Path) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    data, load_errs = _load_json_file(path, "figure_requests.json")
    if load_errs:
        return load_errs, warnings

    items = data.get("figures") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        return ["artifacts/figure_requests.json must contain a non-empty list of figure requests"], warnings

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"figure_requests[{idx}] must be a JSON object")
            continue
        fid = item.get("figure_id") or item.get("id")
        if not isinstance(fid, str) or not fid.strip():
            errors.append(f"figure_requests[{idx}] missing non-empty 'figure_id'/'id'")
        q = item.get("question") or item.get("purpose")
        if not isinstance(q, str) or not q.strip():
            errors.append(f"figure_requests[{idx}] missing non-empty 'question'/'purpose'")
        src = item.get("data_source") or item.get("results_key")
        if not isinstance(src, str) or not src.strip():
            warnings.append(f"figure_requests[{idx}] omits 'data_source'/'results_key' traceability link")
    return errors, warnings


def _validate_markdown_deliverable(path: pathlib.Path, label: str) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    if not path.is_file():
        return [f"Missing required {label}: {path}"], warnings
    txt = path.read_text(encoding="utf-8", errors="replace")
    non_empty_lines = [ln for ln in txt.splitlines() if ln.strip()]
    if len(txt.strip()) < 40 or len(non_empty_lines) < 3:
        errors.append(f"{label} is too short or empty ({len(non_empty_lines)} non-empty lines): {path}")
        return errors, warnings
    hit = PLACEHOLDER_SUBSTR_RE.search(txt)
    if hit:
        errors.append(f"{label} contains unresolved placeholder '{hit.group(0)}': {path}")
    return errors, warnings


def _is_deterministic_nonconst_expr(node: ast.AST) -> bool:
    """Return True if expr is non-constant and contains no stateful/RNG call."""
    if isinstance(node, ast.Constant):
        return False
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            fn = sub.func
            fname = ""
            if isinstance(fn, ast.Name):
                fname = fn.id.lower()
            elif isinstance(fn, ast.Attribute):
                fname = fn.attr.lower()
            if fname in STATEFUL_CALL_NAMES:
                return False
    return True


def _referenced_names(node: ast.AST) -> Set[str]:
    return {sub.id for sub in ast.walk(node) if isinstance(sub, ast.Name)}


def _assigned_root_names(target: ast.AST) -> Set[str]:
    names: Set[str] = set()
    if isinstance(target, ast.Name):
        names.add(target.id)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            names.update(_assigned_root_names(elt))
    elif isinstance(target, (ast.Subscript, ast.Attribute)):
        cur: ast.AST = target
        while isinstance(cur, (ast.Subscript, ast.Attribute)):
            cur = cur.value
        if isinstance(cur, ast.Name):
            names.add(cur.id)
    return names


def _check_ast_tautologies(tree: ast.AST, fname: str) -> List[str]:
    """Detect tautological subtractions (x - x) and comparisons (x == x), including direct local aliases."""
    errors: List[str] = []
    seen_lines: Set[Tuple[int, str]] = set()

    def _report(lineno: int, kind: str, detail: str) -> None:
        key = (lineno, kind)
        if key not in seen_lines:
            seen_lines.add(key)
            errors.append(f"Tautological {kind} in {fname}:L{lineno} ({detail})")

    def _equiv_pair(lhs: ast.AST, rhs: ast.AST, aliases: Dict[str, Tuple[str, Set[str]]]) -> Optional[str]:
        if not (_is_deterministic_nonconst_expr(lhs) and _is_deterministic_nonconst_expr(rhs)):
            return None
        d_l = ast.dump(lhs)
        d_r = ast.dump(rhs)
        if d_l == d_r:
            return "identical operands"
        if isinstance(rhs, ast.Name) and rhs.id in aliases and aliases[rhs.id][0] == d_l:
            return f"right operand '{rhs.id}' is a direct alias of left expression"
        if isinstance(lhs, ast.Name) and lhs.id in aliases and aliases[lhs.id][0] == d_r:
            return f"left operand '{lhs.id}' is a direct alias of right expression"
        return None

    def _scan_expr(expr: ast.AST, aliases: Dict[str, Tuple[str, Set[str]]]) -> None:
        for sub in ast.walk(expr):
            if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.Sub):
                reason = _equiv_pair(sub.left, sub.right, aliases)
                if reason:
                    _report(getattr(sub, "lineno", 0), "subtraction check", reason)
            elif isinstance(sub, ast.Compare):
                prev = sub.left
                for op, comp in zip(sub.ops, sub.comparators):
                    if isinstance(op, (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Is, ast.IsNot)):
                        reason = _equiv_pair(prev, comp, aliases)
                        if reason:
                            _report(getattr(sub, "lineno", 0), "comparison check", reason)
                    prev = comp

    def _invalidate(mutated: Set[str], aliases: Dict[str, Tuple[str, Set[str]]]) -> None:
        if not mutated:
            return
        for k in list(aliases.keys()):
            if k in mutated or (aliases[k][1] & mutated):
                del aliases[k]

    def _walk_stmt_list(stmts: Sequence[ast.stmt], parent_aliases: Dict[str, Tuple[str, Set[str]]]) -> None:
        aliases = dict(parent_aliases)
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                _walk_stmt_list(stmt.body, {})
                continue
            if isinstance(stmt, ast.Assign):
                _scan_expr(stmt.value, aliases)
                mutated: Set[str] = set()
                for tgt in stmt.targets:
                    mutated.update(_assigned_root_names(tgt))
                _invalidate(mutated, aliases)
                if (
                    len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                    and _is_deterministic_nonconst_expr(stmt.value)
                ):
                    ref_n = _referenced_names(stmt.value)
                    if stmt.targets[0].id not in ref_n:
                        aliases[stmt.targets[0].id] = (ast.dump(stmt.value), ref_n)
                continue
            if isinstance(stmt, ast.AnnAssign):
                if stmt.value is not None:
                    _scan_expr(stmt.value, aliases)
                mutated = _assigned_root_names(stmt.target)
                _invalidate(mutated, aliases)
                if (
                    stmt.value is not None
                    and isinstance(stmt.target, ast.Name)
                    and _is_deterministic_nonconst_expr(stmt.value)
                ):
                    ref_n = _referenced_names(stmt.value)
                    if stmt.target.id not in ref_n:
                        aliases[stmt.target.id] = (ast.dump(stmt.value), ref_n)
                continue
            if isinstance(stmt, ast.AugAssign):
                _scan_expr(stmt.value, aliases)
                _invalidate(_assigned_root_names(stmt.target), aliases)
                continue
            if isinstance(stmt, ast.If):
                _scan_expr(stmt.test, aliases)
                _walk_stmt_list(stmt.body, aliases)
                _walk_stmt_list(stmt.orelse, aliases)
                continue
            if isinstance(stmt, (ast.For, ast.AsyncFor)):
                _scan_expr(stmt.iter, aliases)
                loop_aliases = dict(aliases)
                _invalidate(_assigned_root_names(stmt.target), loop_aliases)
                _walk_stmt_list(stmt.body, loop_aliases)
                _walk_stmt_list(stmt.orelse, aliases)
                continue
            if isinstance(stmt, ast.While):
                _scan_expr(stmt.test, aliases)
                _walk_stmt_list(stmt.body, {})
                _walk_stmt_list(stmt.orelse, aliases)
                continue
            if isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    _scan_expr(item.context_expr, aliases)
                _walk_stmt_list(stmt.body, aliases)
                continue
            if isinstance(stmt, ast.Try):
                _walk_stmt_list(stmt.body, aliases)
                for h in stmt.handlers:
                    _walk_stmt_list(h.body, aliases)
                _walk_stmt_list(stmt.orelse, aliases)
                _walk_stmt_list(stmt.finalbody, aliases)
                continue
            _scan_expr(stmt, aliases)

    if isinstance(tree, ast.Module):
        _walk_stmt_list(tree.body, {})
    return errors


def _validate_solver_script(path: pathlib.Path) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    if not path.is_file():
        return [f"Missing Stage 4 entry script: {path}"], warnings
    src = path.read_text(encoding="utf-8", errors="replace")
    if not src.strip():
        return [f"Stage 4 entry script is empty: {path}"], warnings
    tree: Optional[ast.AST] = None
    try:
        tree = ast.parse(src, filename=str(path))
    except SyntaxError as exc:
        errors.append(f"Syntax error in {path}: line {exc.lineno}: {exc.msg}")
    if tree is not None:
        errors.extend(_check_ast_tautologies(tree, path.name))
    if "seed" not in src.lower():
        warnings.append(f"Stage 4 solver script {path} does not mention 'seed' for RNG reproducibility")
    return errors, warnings


def validate_stage_pipeline(
    project_dir: PathLike,
    strict_all: bool = False,
    require_verification: bool = False,
    contest_year: Optional[int] = None,
    contest_month: Optional[int] = None,
) -> Tuple[List[str], List[str]]:
    """Validate Stage 1-4 structured artifacts (and Markdown/code deliverables under strict_all)."""
    root = pathlib.Path(project_dir)
    errors: List[str] = []
    warnings: List[str] = []

    if not root.is_dir():
        return [f"Project directory does not exist: {root}"], warnings

    refs_path = root / "verified_refs.json"
    if not refs_path.is_file() and (root / "artifacts" / "verified_refs.json").is_file():
        refs_path = root / "artifacts" / "verified_refs.json"

    sym_path = root / "artifacts" / "symbol_registry.json"
    if not sym_path.is_file() and (root / "symbol_registry.json").is_file():
        sym_path = root / "symbol_registry.json"

    res_path = root / "results.json"
    if not res_path.is_file() and (root / "artifacts" / "results.json").is_file():
        res_path = root / "artifacts" / "results.json"

    e_ref, w_ref = validate_verified_refs(refs_path, contest_year=contest_year, contest_month=contest_month)
    errors.extend(e_ref)
    warnings.extend(w_ref)

    e_sym, w_sym = validate_symbol_registry(sym_path)
    errors.extend(e_sym)
    warnings.extend(w_sym)

    e_res, w_res = validate_results_json(res_path, strict_all=strict_all, require_verification=require_verification)
    errors.extend(e_res)
    warnings.extend(w_res)

    solver_path = root / "code" / "solve_all.py"
    if strict_all:
        for label, rel in STAGE_MARKDOWN_DELIVERABLES:
            e, w = _validate_markdown_deliverable(root / rel, label)
            errors.extend(e)
            warnings.extend(w)

        fe, fw = _validate_figure_requests(root / "artifacts" / "figure_requests.json")
        errors.extend(fe)
        warnings.extend(fw)

        ce, cw = _validate_solver_script(solver_path)
        errors.extend(ce)
        warnings.extend(cw)
    elif solver_path.is_file():
        ce, cw = _validate_solver_script(solver_path)
        errors.extend(ce)
        warnings.extend(cw)

    return errors, warnings


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate Stage 1-4 analytical pipeline artifacts for mcm-paper-writer."
    )
    parser.add_argument(
        "project_dir",
        nargs="?",
        default=None,
        help="Project directory containing verified_refs.json, artifacts/, code/, and results.json",
    )
    parser.add_argument(
        "--strict-all",
        action="store_true",
        help="Require all Stage 1-4 Markdown deliverables, verification_checks, downstream_kpi, figure_requests.json, and code/solve_all.py",
    )
    parser.add_argument(
        "--require-verification",
        action="store_true",
        help="Promote missing results.json verification_checks block from warning to hard error",
    )
    parser.add_argument(
        "--contest-year",
        type=int,
        default=None,
        help="Optional contest/manuscript 4-digit year for reference temporal anachronism checks",
    )
    parser.add_argument(
        "--contest-month",
        type=int,
        default=None,
        help="Optional contest month (1-12) for sub-year pre-contest reference anachronism checks",
    )
    parser.add_argument("--refs", default=None, help="Validate a single verified_refs.json file")
    parser.add_argument("--symbols", default=None, help="Validate a single symbol_registry.json file")
    parser.add_argument("--results", default=None, help="Validate a single results.json file")
    parser.add_argument("--solver", default=None, help="Validate a single Stage 4 solver script (syntax, seed, AST tautology)")
    args = parser.parse_args(argv)

    errors: List[str] = []
    warnings: List[str] = []
    ran_any = False

    if args.refs:
        ran_any = True
        e, w = validate_verified_refs(args.refs, contest_year=args.contest_year, contest_month=args.contest_month)
        errors.extend(e)
        warnings.extend(w)
    if args.symbols:
        ran_any = True
        e, w = validate_symbol_registry(args.symbols)
        errors.extend(e)
        warnings.extend(w)
    if args.results:
        ran_any = True
        e, w = validate_results_json(args.results, strict_all=args.strict_all, require_verification=args.require_verification)
        errors.extend(e)
        warnings.extend(w)
    if args.solver:
        ran_any = True
        e, w = _validate_solver_script(pathlib.Path(args.solver))
        errors.extend(e)
        warnings.extend(w)
    if args.project_dir:
        ran_any = True
        e, w = validate_stage_pipeline(
            args.project_dir,
            strict_all=args.strict_all,
            require_verification=args.require_verification,
            contest_year=args.contest_year,
            contest_month=args.contest_month,
        )
        errors.extend(e)
        warnings.extend(w)

    if not ran_any:
        ran_any = True
        e, w = validate_stage_pipeline(
            ".",
            strict_all=args.strict_all,
            require_verification=args.require_verification,
            contest_year=args.contest_year,
            contest_month=args.contest_month,
        )
        errors.extend(e)
        warnings.extend(w)

    for w in warnings:
        print(f"  [WARN] {w}")
    for e in errors:
        print(f"  [FAIL] {e}")

    if errors:
        print(f"[STAGE VALIDATION] FAILED with {len(errors)} error(s) and {len(warnings)} warning(s).")
        return 1
    print(f"[STAGE VALIDATION] PASSED with 0 errors and {len(warnings)} warning(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
