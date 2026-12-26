#!/usr/bin/env python3
"""Programmatic Results-to-LaTeX Macro Generator and Numeric Consistency Verifier.

Bridges a single numerical source of truth (`results.json`) with `paper.tex` across
all four anchor sites (Summary Sheet, Body Prose/Tables, Figures, and Closing Memo):
  1. `generate_latex_macros()`: emits `results_macros.tex` containing safe
     `\\newcommand{\\Res<Key>}{...}` definitions for scalar metrics in `results.json`.
  2. `verify_numeric_consistency()`: checks macro freshness, structured table cell
     parity, required headline metrics, labeled contradiction drift, and Summary/Memo
     vs. Body cross-site numeric alignment.

Stdlib-only (Python 3.9+). Zero hardcoded years, topics, or private paths.

Usage:
    python scripts/sync_results_to_latex.py --results results.json \\
        [--emit-macros results_macros.tex] [--check-tex paper.tex] [--strict]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

DIGIT_WORDS = {
    "0": "Zero",
    "1": "One",
    "2": "Two",
    "3": "Three",
    "4": "Four",
    "5": "Five",
    "6": "Six",
    "7": "Seven",
    "8": "Eight",
    "9": "Nine",
}

RESERVED_TOP_KEYS = {
    "metadata", "meta", "notes", "description", "schema_version", "generated_by",
    "plot_series", "series", "trajectories", "grid_values", "verification_checks",
}
GENERIC_SHORT_KEYS = {"cv", "bcr", "id", "no", "n", "k", "p", "r", "t"}
SPEC_WRAPPER_KEYS = {
    "value", "formatted", "unit", "units", "decimals", "label", "aliases",
    "required", "in_summary", "scope", "provenance", "source_type",
}


def _strip_tex_comments(tex: str) -> str:
    return re.sub(r"(?<!\\)%.*$", "", tex, flags=re.M)


def _escape_latex_value(raw: str) -> str:
    """Escape unescaped LaTeX special characters inside scalar metric display strings."""
    s = str(raw)
    s = re.sub(r"(?<!\\)%", r"\\%", s)
    s = re.sub(r"(?<!\\)&", r"\\&", s)
    s = re.sub(r"(?<!\\)#", r"\\#", s)
    if "$" not in s:
        s = re.sub(r"(?<!\\)_", r"\\_", s)
    return s


def to_latex_macro_name(key_path: str, prefix: str = "Res") -> str:
    """Convert an arbitrary metric key path into an ASCII-letter-only LaTeX macro name."""
    parts = re.split(r"[^A-Za-z0-9]+", str(key_path))
    out_chunks: List[str] = []
    for part in parts:
        if not part:
            continue
        buf = []
        for ch in part:
            if ch in DIGIT_WORDS:
                buf.append(DIGIT_WORDS[ch])
            elif ch.isascii() and ch.isalpha():
                buf.append(ch)
        token = "".join(buf)
        if token:
            out_chunks.append(token[0].upper() + token[1:])
    stem = "".join(out_chunks) or "Value"
    clean_prefix = "".join(ch for ch in prefix if ch.isascii() and ch.isalpha()) or "Res"
    return clean_prefix + stem


def _is_metric_spec_dict(obj: Any) -> bool:
    return isinstance(obj, dict) and "value" in obj and set(obj.keys()).issubset(SPEC_WRAPPER_KEYS | {"note", "source"})


def _format_scalar(val: Any, spec: Optional[dict] = None) -> str:
    if spec and spec.get("formatted") is not None:
        return _escape_latex_value(str(spec["formatted"]))
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        if (
            spec
            and isinstance(spec.get("decimals"), int)
            and not isinstance(spec.get("decimals"), bool)
            and spec["decimals"] >= 0
        ):
            return f"{val:.{spec['decimals']}f}"
        if val == 0.0:
            return "0"
        av = abs(val)
        if av < 1e-3 or av >= 1e7:
            return f"{val:.3g}"
        if av >= 100.0:
            s = f"{val:.2f}"
        elif av >= 1.0:
            s = f"{val:.3f}"
        else:
            s = f"{val:.4f}"
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s
    return _escape_latex_value(str(val))


def _collect_scalar_entries(data: Any) -> List[dict]:
    """Flatten `results.json` into normalized metric records for macro emission and parity auditing."""
    entries: List[dict] = []

    def _walk(node: Any, path_parts: List[str], section_tag: str) -> None:
        if _is_metric_spec_dict(node):
            val = node["value"]
            if isinstance(val, (int, float, str, bool)) and not isinstance(val, bool):
                key_str = ".".join(path_parts)
                entries.append(
                    {
                        "key": key_str,
                        "value": val,
                        "formatted": _format_scalar(val, node),
                        "label": node.get("label") or (path_parts[-1] if path_parts else key_str),
                        "aliases": list(node.get("aliases") or []),
                        "required": bool(
                            node.get("required", section_tag in ("headline_metrics", "summary_metrics"))
                        ),
                        "in_summary": bool(node.get("in_summary", section_tag == "summary_metrics")),
                        "section": section_tag,
                    }
                )
            return

        if isinstance(node, dict):
            for k, v in node.items():
                if not path_parts and k in RESERVED_TOP_KEYS:
                    continue
                if not path_parts and k == "tables":
                    continue
                sub_tag = k if not path_parts and k in ("headline_metrics", "summary_metrics", "metrics") else section_tag
                next_parts = path_parts if (not path_parts and k in ("headline_metrics", "summary_metrics", "metrics")) else path_parts + [str(k)]
                _walk(v, next_parts, sub_tag)
        elif isinstance(node, list):
            if len(node) > 12 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in node):
                return
            for idx, item in enumerate(node):
                if isinstance(item, dict) and ("key" in item or "name" in item) and "value" in item:
                    item_key = str(item.get("key") or item.get("name"))
                    _walk(item, path_parts + [item_key], section_tag)
                elif isinstance(item, (int, float)) and not isinstance(item, bool):
                    _walk(item, path_parts + [str(idx + 1)], section_tag)
        elif isinstance(node, (int, float)) and not isinstance(node, bool):
            key_str = ".".join(path_parts)
            entries.append(
                {
                    "key": key_str,
                    "value": node,
                    "formatted": _format_scalar(node),
                    "label": path_parts[-1] if path_parts else key_str,
                    "aliases": [],
                    "required": section_tag in ("headline_metrics", "summary_metrics"),
                    "in_summary": section_tag == "summary_metrics",
                    "section": section_tag,
                }
            )
        elif isinstance(node, str) and re.search(r"\d", node):
            key_str = ".".join(path_parts)
            entries.append(
                {
                    "key": key_str,
                    "value": node,
                    "formatted": _format_scalar(node),
                    "label": path_parts[-1] if path_parts else key_str,
                    "aliases": [],
                    "required": section_tag in ("headline_metrics", "summary_metrics"),
                    "in_summary": section_tag == "summary_metrics",
                    "section": section_tag,
                }
            )

    _walk(data, [], "root")
    return entries


def generate_latex_macros(results_path: str, out_tex_path: str, prefix: str = "Res") -> Dict[str, str]:
    """Read scalar metrics from `results.json` and emit `\\newcommand{\\Res<Key>}{...}` macros."""
    with open(results_path, encoding="utf-8") as fh:
        data = json.load(fh)

    entries = _collect_scalar_entries(data)
    macros: Dict[str, str] = {}
    used_names: Dict[str, int] = {}

    for ent in entries:
        base_name = to_latex_macro_name(ent["key"], prefix=prefix)
        name = base_name
        if name in used_names:
            used_names[name] += 1
            suffix_word = "".join(DIGIT_WORDS[c] for c in str(used_names[name]))
            name = base_name + "Var" + suffix_word
        else:
            used_names[name] = 1
        macros[name] = ent["formatted"]
        # Emit unsigned magnitude companion macro (\Res<Key>Abs) for negative deltas to prevent double-negative prose
        num_v, num_d = _parse_numeric_string(str(ent["formatted"]))
        if num_v is not None and num_v < 0:
            abs_fmt = str(ent["formatted"]).lstrip()
            if abs_fmt.startswith("-"):
                abs_fmt = abs_fmt[1:]
            elif abs_fmt.startswith("\u2212"):
                abs_fmt = abs_fmt[1:]
            macros[name + "Abs"] = abs_fmt
        # Emit comma-grouped display macro (\Res<Key>Fmt) for large magnitudes without thousands separators
        if num_v is not None and abs(num_v) >= 1000.0 and "," not in str(ent["formatted"]):
            macros[name + "Fmt"] = f"{num_v:,.{num_d}f}" if num_d > 0 else f"{int(round(num_v)):,d}"
            if num_v < 0:
                macros[name + "AbsFmt"] = f"{abs(num_v):,.{num_d}f}" if num_d > 0 else f"{int(round(abs(num_v))):,d}"

    lines = [
        "% Auto-generated by scripts/sync_results_to_latex.py from results.json.",
        "% Do not edit scalar values by hand; re-run the sync script after model updates.",
    ]
    for m_name, m_val in macros.items():
        lines.append(f"\\newcommand{{\\{m_name}}}{{{m_val}}}")

    out_dir = os.path.dirname(os.path.abspath(out_tex_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_tex_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")

    return macros


def load_latex_macros(macros_path: str) -> Dict[str, str]:
    """Parse `\\newcommand` / `\\providecommand` scalar definitions from a macro file."""
    macros: Dict[str, str] = {}
    if not macros_path or not os.path.isfile(macros_path):
        return macros
    raw = _strip_tex_comments(open(macros_path, encoding="utf-8", errors="ignore").read())
    for m in re.finditer(r"\\(?:new|provide|renew)command\{\\([A-Za-z]+)\}\{([^{}]*)\}", raw):
        macros[m.group(1)] = m.group(2)
    return macros


def expand_result_macros(tex: str, macros: Dict[str, str]) -> str:
    """Expand generated result macros inside a LaTeX string for numeric consistency verification."""
    if not macros:
        return tex
    out = tex
    for name in sorted(macros.keys(), key=len, reverse=True):
        val = macros[name]
        out = re.sub(rf"\\{re.escape(name)}(?:\{{\}}|(?![A-Za-z]))", lambda _, v=val: v, out)
    return out


def _parse_numeric_string(raw: str) -> Tuple[Optional[float], int]:
    """Parse a numeric token into (float_value, decimal_places)."""
    s = re.sub(r"\\(?:textbf|textit|mathrm|text|num)\{([^}]*)\}", r"\1", str(raw))
    s = s.replace("{,}", "")
    s = s.replace("\\$", "").replace("$", "").replace("\\%", "").replace("%", "")
    s = s.replace(",", "").replace("+", "").replace("\u2212", "-").strip()
    m = re.match(r"^(-?\d+(?:\.\d+)?)$", s)
    if not m:
        return None, 0
    num_s = m.group(1)
    dec = len(num_s.split(".")[1]) if "." in num_s else 0
    return float(num_s), dec


_SCALE_SUFFIXES: Dict[str, Tuple[float, int]] = {
    "k": (1e3, 3),
    "M": (1e6, 6),
    "B": (1e9, 9),
}


def _numbers_match(reported_val: float, reported_dec: int, target_val: float) -> bool:
    """Strict rounding-aware equality: reported value must match target rounded to `reported_dec`."""
    # Prevent scaled tokens (e.g. 0.0k) from falsely matching small unscaled metrics
    if reported_dec < 0 and abs(target_val) < 100.0:
        return False
    # Prevent bare prose integers (e.g. 'Section 4' or '0') from false-matching non-integer decimal metrics
    if reported_dec == 0 and abs(target_val) < 100.0 and abs(target_val - round(target_val)) > 1e-3:
        return False
    bound = 0.5 * (10.0 ** (-reported_dec)) + 1e-9
    return abs(reported_val - target_val) <= bound


def _extract_numeric_tokens(text: str) -> List[Tuple[float, int, str]]:
    """Extract numeric tokens (value, decimals, raw) from LaTeX prose/table text, including k/M/B scaling."""
    cleaned = re.sub(r"\\(?:fontsize|setlength|addtolength|rule)\*?(?:\[[^\]]*\])?\{[^}]*\}\{[^}]*\}", " ", text)
    cleaned = re.sub(
        r"\\(?:label|ref|eqref|cite|includegraphics|definecolor|geometry|fontsize|vspace|hspace|setlength|linespread|needspace)\*?(?:\[[^\]]*\])?\{[^}]*\}",
        " ",
        cleaned,
    )
    cleaned = re.sub(r"\\begin\{(?:tabularx|minipage)\}(?:\[[^\]]*\])?\{[^}]*\}", " ", cleaned)
    cleaned = re.sub(r"(?<![A-Za-z0-9_.])-?\d+(?:\.\d+)?(?:pt|em|ex|bp|sp)\b", " ", cleaned)
    cleaned = re.sub(r"(?<![A-Za-z0-9_.])-?\d+(?:\.\d+)?\\(?:line|text|column|paper)width\b", " ", cleaned)
    cleaned = re.sub(r"\\(?:textbf|textit|mathrm|text)\{([^}]*)\}", r"\1", cleaned)
    cleaned = cleaned.replace("\\%", "%").replace("\\$", "$")
    # Normalize LaTeX math-mode {,} thousands grouping before range splitting and numeric parsing
    cleaned = re.sub(r"(?<=\d)\{,\}(?=\d)", ",", cleaned)
    # Neutralize em-dashes and split en-dash numeric ranges so endpoints stay positive (not -b)
    cleaned = cleaned.replace("---", " ").replace(chr(8212), " ")
    en_dash = chr(8211)
    for _ in range(2):
        cleaned = re.sub(rf"(\d%?\$?)\s*(?:--|{en_dash})\s*(\$?\d)", r"\1 \2", cleaned)
    found: List[Tuple[float, int, str]] = []
    token_re = re.compile(
        r"(?<![A-Za-z0-9_.])(-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)(%|(?:[kMB])(?![A-Za-z0-9_]))?"
    )
    for m in token_re.finditer(cleaned):
        raw_num = m.group(1)
        suffix = m.group(2) or ""
        val, dec = _parse_numeric_string(raw_num)
        if val is not None:
            if suffix in _SCALE_SUFFIXES:
                mult, exp = _SCALE_SUFFIXES[suffix]
                found.append((val * mult, dec - exp, raw_num + suffix))
            else:
                found.append((val, dec, raw_num + suffix))
    return found


def _extract_summary_and_body(tex: str) -> Tuple[str, str, str]:
    """Split a LaTeX source into (summary_text, body_text, memo_text) for both templates."""
    doc_body = tex.split("\\begin{document}", 1)[-1]
    doc_body = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", "", doc_body, flags=re.S)

    summary_txt = ""
    abs_m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", doc_body, flags=re.S)
    if abs_m:
        summary_txt = re.sub(r"\\begin\{keywords\}.*?\\end\{keywords\}", "", abs_m.group(1), flags=re.S)
    else:
        sum_m = re.search(r"Summary\s*\\par\}?(.*?)\\textbf\{Keywords", doc_body, flags=re.S | re.I)
        if sum_m:
            summary_txt = sum_m.group(1)

    memo_parts = re.findall(r"\\begin\{mcmmemo\}\{[^}]*\}(.*?)\\end\{mcmmemo\}", doc_body, flags=re.S)
    memo_parts += re.findall(r"\\begin\{memo\}(?:\[[^\]]*\])?(.*?)\\end\{memo\}", doc_body, flags=re.S)
    memo_txt = "\n".join(memo_parts)

    sec_pos = doc_body.find("\\section")
    body_txt = doc_body[sec_pos:] if sec_pos != -1 else doc_body
    body_no_memo = re.sub(r"\\begin\{mcmmemo\}\{[^}]*\}.*?\\end\{mcmmemo\}", "", body_txt, flags=re.S)
    body_no_memo = re.sub(r"\\begin\{memo\}(?:\[[^\]]*\])?.*?\\end\{memo\}", "", body_no_memo, flags=re.S)
    return summary_txt, body_no_memo, memo_txt


def _norm_key(s: str) -> str:
    s = re.sub(r"\\(?:rowcolor|cellcolor)(?:\[[^\]]*\])?\{[^}]*\}", " ", s)
    s = re.sub(r"\\multirow(?:\[[^\]]*\])?\{[^}]*\}\{[^}]*\}\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\(?:textbf|textit|mathrm|text|mathbf|boldsymbol|bm)\{([^}]*)\}", r"\1", s)
    s = s.replace("\u2212", "-")
    # Preserve sign polarity before digits so '-10%' and '+10%' rows never collide
    s = re.sub(r"(?<![A-Za-z0-9])-\s*(\d)", r"neg\1", s)
    s = re.sub(r"(?<![A-Za-z0-9])\+\s*(\d)", r"pos\1", s)
    # Preserve Greek symbol names (e.g. \Phi -> phi, \Delta -> delta) before stripping macros
    s = re.sub(
        r"\\(alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|vartheta|iota|kappa|lambda|mu|nu|xi|pi|rho|sigma|tau|upsilon|phi|varphi|chi|psi|omega)\b",
        r"\1",
        s,
        flags=re.I,
    )
    s = re.sub(r"\\[A-Za-z]+", "", s)
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _split_table_cells(row_str: str) -> List[str]:
    """Split a LaTeX table row on unescaped column separators '&' (preserving '\\&')."""
    return re.split(r"(?<!\\)&", row_str)


def _expand_header_row(row_str: str) -> List[str]:
    """Split a LaTeX header row into per-column labels, expanding \\multicolumn spans."""
    cleaned = re.sub(r"\\cmidrule(?:\([^)]*\))?\{[^}]*\}", " ", row_str)
    cleaned = re.sub(r"\\addlinespace(?:\[[^\]]*\])?", " ", cleaned).strip()
    cols: List[str] = []
    for cell in _split_table_cells(cleaned):
        c = cell.strip()
        mc = re.match(r"\\multicolumn\{(\d+)\}\{[^}]*\}\{(.*)\}$", c, flags=re.S)
        if mc:
            span = max(1, int(mc.group(1)))
            cols.extend([mc.group(2).strip()] * span)
        else:
            cols.append(c)
    return cols


def _normalize_table_rows(rows_obj: Any) -> Dict[str, Dict[str, Any]]:
    """Normalize dict-of-dicts or list-of-dicts table row payloads into {row_key: {col: val}}."""
    out: Dict[str, Dict[str, Any]] = {}
    if isinstance(rows_obj, dict):
        if "rows" in rows_obj and isinstance(rows_obj["rows"], (dict, list)):
            return _normalize_table_rows(rows_obj["rows"])
        for rk, rv in rows_obj.items():
            if isinstance(rv, dict):
                out[str(rk)] = rv
    elif isinstance(rows_obj, list):
        for idx, item in enumerate(rows_obj):
            if not isinstance(item, dict):
                continue
            row_key = None
            for cand_k in ("row", "name", "label", "model", "scenario", "case", "id"):
                if isinstance(item.get(cand_k), str) and item[cand_k].strip():
                    row_key = item[cand_k].strip()
                    break
            if row_key is None:
                for val in item.values():
                    if isinstance(val, str) and val.strip():
                        nv, _ = _parse_numeric_string(val)
                        if nv is None:
                            row_key = val.strip()
                            break
            out[row_key or f"row_{idx + 1}"] = item
    return out


def _audit_structured_tables(tables_spec: Any, tex: str) -> Tuple[List[str], List[str], int, int]:
    """Compare structured `tables` entries in `results.json` against matching LaTeX tables."""
    errors: List[str] = []
    warnings: List[str] = []
    tables_checked = 0
    cells_checked = 0

    if not tables_spec:
        return errors, warnings, tables_checked, cells_checked

    # Normalize into {label: {row_key: {col_key: val}}}
    spec_map: Dict[str, Dict[str, Dict[str, Any]]] = {}
    if isinstance(tables_spec, dict):
        for t_lbl, t_rows in tables_spec.items():
            norm_rows = _normalize_table_rows(t_rows)
            if norm_rows:
                spec_map[str(t_lbl)] = norm_rows
    elif isinstance(tables_spec, list):
        for item in tables_spec:
            if isinstance(item, dict) and item.get("label"):
                norm_rows = _normalize_table_rows(item.get("rows"))
                if norm_rows:
                    spec_map[str(item["label"])] = norm_rows

    if not spec_map:
        warnings.append(
            "results.json contains a non-empty 'tables' block whose schema yielded 0 auditable rows "
            "(expected {label: {row_name: {col: val}}} or {label: [{row_col: ..., num_col: ...}]})"
        )
        return errors, warnings, tables_checked, cells_checked

    # Index LaTeX table environments by \label{...}
    tex_tables: Dict[str, str] = {}
    for tm in re.finditer(r"\\begin\{table\}.*?\\end\{table\}", tex, flags=re.S):
        blk = tm.group(0)
        for lm in re.finditer(r"\\label\{([^}]+)\}", blk):
            tex_tables[lm.group(1)] = blk

    for t_lbl, expected_rows in spec_map.items():
        blk = tex_tables.get(t_lbl)
        if blk is None:
            errors.append(f"Table '{t_lbl}' declared in results.json not found in paper.tex")
            continue
        tables_checked += 1
        head_m = re.search(r"\\toprule(.*?)\\midrule", blk, flags=re.S)
        body_m = re.search(r"\\midrule(.*?)\\bottomrule", blk, flags=re.S)
        if not head_m or not body_m:
            warnings.append(f"Table '{t_lbl}' lacks standard \\toprule/\\midrule/\\bottomrule structure")
            continue

        # Combine 2-row booktabs headers (metric name on row 1 + unit row 2) when column counts align
        head_rows = [r.strip() for r in head_m.group(1).split("\\\\") if "&" in r]
        if not head_rows:
            continue
        bot_cols = _expand_header_row(head_rows[-1])
        bot_norm = [_norm_key(c) for c in bot_cols]
        top_norm: List[str] = []
        if len(head_rows) >= 2:
            top_cols = _expand_header_row(head_rows[-2])
            if len(top_cols) == len(bot_cols):
                top_norm = [_norm_key(c) for c in top_cols]
                norm_cols = [_norm_key(f"{a} {b}".strip()) for a, b in zip(top_cols, bot_cols)]
            else:
                norm_cols = bot_norm
        else:
            norm_cols = bot_norm

        parsed_rows: Dict[str, List[str]] = {}
        for r in body_m.group(1).split("\\\\"):
            rs = re.sub(r"\\(?:midrule|hline)\b", " ", r)
            rs = re.sub(r"\\cmidrule(?:\([^)]*\))?\{[^}]*\}", " ", rs)
            rs = re.sub(r"\\addlinespace(?:\[[^\]]*\])?", " ", rs).strip()
            if not rs or "&" not in rs or "\\multicolumn" in rs:
                continue
            cells = [c.strip() for c in _split_table_cells(rs)]
            parsed_rows[_norm_key(cells[0])] = cells

        for row_name, cols_dict in expected_rows.items():
            rk = _norm_key(row_name)
            row_cells = parsed_rows.get(rk)
            if row_cells is None:
                # Boundary-safe fallback match (prevents e.g. 'n1' matching 'n12')
                def _safe_sub(a: str, b: str) -> bool:
                    if not a or len(a) < 2 or a not in b:
                        return False
                    pos = b.find(a)
                    end = pos + len(a)
                    if a[-1].isdigit() and end < len(b) and b[end].isdigit():
                        return False
                    if a[0].isdigit() and pos > 0 and b[pos - 1].isdigit():
                        return False
                    return True
                for pk, pcells in parsed_rows.items():
                    if _safe_sub(rk, pk) or _safe_sub(pk, rk):
                        row_cells = pcells
                        break
            if row_cells is None:
                errors.append(f"Table '{t_lbl}' missing expected row '{row_name}' from results.json")
                continue

            for col_name, exp_raw in cols_dict.items():
                exp_val, _ = _parse_numeric_string(str(exp_raw))
                if exp_val is None:
                    continue
                ck = _norm_key(col_name)
                col_idx = None
                for cand_norms in (norm_cols, bot_norm, top_norm):
                    if not cand_norms:
                        continue
                    for idx, nc in enumerate(cand_norms):
                        if nc == ck:
                            col_idx = idx
                            break
                    if col_idx is not None:
                        break
                if col_idx is None:
                    for idx, nc in enumerate(norm_cols):
                        if ck and nc and (ck in nc or nc in ck):
                            col_idx = idx
                            break
                if col_idx is None or col_idx >= len(row_cells):
                    warnings.append(f"Table '{t_lbl}' column '{col_name}' could not be aligned with LaTeX header")
                    continue
                rep_val, rep_dec = _parse_numeric_string(row_cells[col_idx])
                if rep_val is None:
                    errors.append(
                        f"Table '{t_lbl}' row '{row_name}' col '{col_name}' non-numeric cell '{row_cells[col_idx]}' vs results.json {exp_raw}"
                    )
                    continue
                cells_checked += 1
                if not _numbers_match(rep_val, rep_dec, exp_val):
                    errors.append(
                        f"Table '{t_lbl}' row '{row_name}' col '{col_name}' numeric drift: "
                        f"paper reports {row_cells[col_idx]} vs results.json {exp_raw}"
                    )

    return errors, warnings, tables_checked, cells_checked


def verify_numeric_consistency(
    results_path: str,
    tex_path: str,
    macros_path: Optional[str] = None,
    strict: bool = False,
) -> Tuple[List[str], List[str], dict]:
    """Verify numeric parity between `results.json`, `results_macros.tex`, and `paper.tex`."""
    errors: List[str] = []
    warnings: List[str] = []

    if not os.path.isfile(results_path):
        return [f"Results JSON file not found: {results_path}"], warnings, {}
    if not os.path.isfile(tex_path):
        return [f"LaTeX source file not found: {tex_path}"], warnings, {}

    with open(results_path, encoding="utf-8") as fh:
        data = json.load(fh)
    raw_tex = open(tex_path, encoding="utf-8", errors="ignore").read()
    tex_dir = os.path.dirname(os.path.abspath(tex_path))

    # Inline local \input{...} fragments (such as externalized tables) while skipping results_macros.tex
    def _inline_input(match: re.Match) -> str:
        rel = match.group(1).strip()
        if os.path.basename(rel).lower() in ("results_macros", "results_macros.tex"):
            return match.group(0)
        cand_paths = [os.path.join(tex_dir, rel)]
        if not rel.lower().endswith(".tex"):
            cand_paths.append(os.path.join(tex_dir, rel + ".tex"))
        for cp in cand_paths:
            if os.path.isfile(cp):
                return open(cp, encoding="utf-8", errors="ignore").read()
        return match.group(0)

    raw_tex = re.sub(r"\\input\{([^}]+)\}", _inline_input, raw_tex)
    tex = _strip_tex_comments(raw_tex)

    # Locate optional results_macros.tex
    if macros_path is None:
        cand = os.path.join(tex_dir, "results_macros.tex")
        if os.path.isfile(cand):
            macros_path = cand

    loaded_macros = load_latex_macros(macros_path) if macros_path else {}
    macros_checked = 0

    # 1. Macro freshness check against results.json
    entries = _collect_scalar_entries(data)
    expected_macro_map: Dict[str, str] = {}
    used_names: Dict[str, int] = {}
    for ent in entries:
        base_name = to_latex_macro_name(ent["key"], prefix="Res")
        name = base_name
        if name in used_names:
            used_names[name] += 1
            suffix_word = "".join(DIGIT_WORDS[c] for c in str(used_names[name]))
            name = base_name + "Var" + suffix_word
        else:
            used_names[name] = 1
        expected_macro_map[name] = ent["formatted"]
        num_v, num_d = _parse_numeric_string(str(ent["formatted"]))
        if num_v is not None and num_v < 0:
            abs_fmt = str(ent["formatted"]).lstrip()
            if abs_fmt.startswith("-") or abs_fmt.startswith("\u2212"):
                abs_fmt = abs_fmt[1:]
            expected_macro_map[name + "Abs"] = abs_fmt
        if num_v is not None and abs(num_v) >= 1000.0 and "," not in str(ent["formatted"]):
            expected_macro_map[name + "Fmt"] = f"{num_v:,.{num_d}f}" if num_d > 0 else f"{int(round(num_v)):,d}"
            if num_v < 0:
                expected_macro_map[name + "AbsFmt"] = f"{abs(num_v):,.{num_d}f}" if num_d > 0 else f"{int(round(abs(num_v))):,d}"

    for m_name, m_val in loaded_macros.items():
        if m_name in expected_macro_map:
            macros_checked += 1
            if m_val.strip() != expected_macro_map[m_name].strip():
                errors.append(
                    f"Stale macro '\\{m_name}' in {os.path.basename(macros_path or '')}: "
                    f"defines '{m_val}' vs results.json '{expected_macro_map[m_name]}'"
                )

    expanded_tex = expand_result_macros(tex, loaded_macros)
    summary_txt, body_txt, memo_txt = _extract_summary_and_body(expanded_tex)

    full_tokens = _extract_numeric_tokens(summary_txt + "\n" + body_txt + "\n" + memo_txt)
    summary_tokens = _extract_numeric_tokens(summary_txt)
    body_tokens = _extract_numeric_tokens(body_txt)
    memo_tokens = _extract_numeric_tokens(memo_txt)

    # 2. Structured table cell-by-cell parity check
    t_err, t_warn, tables_checked, cells_checked = _audit_structured_tables(data.get("tables"), expanded_tex)
    errors.extend(t_err)
    warnings.extend(t_warn)

    # 3. Scalar metrics presence & labeled contradiction check
    label_allowed_vals: Dict[str, List[float]] = {}
    numeric_entries: List[dict] = []
    for ent in entries:
        v_num, _ = _parse_numeric_string(str(ent["value"]))
        if v_num is None:
            v_num, _ = _parse_numeric_string(str(ent["formatted"]))
        if v_num is None:
            continue
        ent["_num"] = v_num
        numeric_entries.append(ent)
        seen_alias_norm: Set[str] = set()
        for alias in [ent["label"]] + list(ent["aliases"]):
            a_clean = str(alias).strip()
            a_norm = _norm_key(a_clean)
            if len(a_clean) >= 2 and a_norm and a_norm not in seen_alias_norm:
                seen_alias_norm.add(a_norm)
                vals = label_allowed_vals.setdefault(a_norm, [])
                if v_num not in vals:
                    vals.append(v_num)

    # Also register table column values under their normalized column names (e.g., baseline RMSE / R^2)
    tables_obj = data.get("tables")
    if isinstance(tables_obj, dict):
        for rows_obj in tables_obj.values():
            if isinstance(rows_obj, dict):
                for row_obj in rows_obj.values():
                    if isinstance(row_obj, dict):
                        for col_k, cell_v in row_obj.items():
                            nv, _ = _parse_numeric_string(str(cell_v))
                            ck_norm = _norm_key(str(col_k))
                            if nv is not None and ck_norm:
                                vals = label_allowed_vals.setdefault(ck_norm, [])
                                if nv not in vals:
                                    vals.append(nv)

    def _unscaled_token(traw: str) -> Optional[Tuple[float, int]]:
        if traw and traw[-1] in _SCALE_SUFFIXES:
            uv, ud = _parse_numeric_string(traw[:-1])
            if uv is not None:
                return uv, ud
        return None

    def _present_in(target_val: float, token_list: List[Tuple[float, int, str]]) -> bool:
        for tv, td, traw in token_list:
            if _numbers_match(tv, td, target_val):
                return True
            if target_val < 0 and _numbers_match(tv, td, abs(target_val)):
                return True
            unsc = _unscaled_token(traw)
            if unsc is not None:
                uv, ud = unsc
                if _numbers_match(uv, ud, target_val) or (target_val < 0 and _numbers_match(uv, ud, abs(target_val))):
                    return True
        return False

    matched_count = 0
    missing_flat: List[str] = []
    for ent in numeric_entries:
        tval = ent["_num"]
        in_paper = _present_in(tval, full_tokens)
        if in_paper:
            matched_count += 1
        else:
            if ent["required"] or strict:
                errors.append(
                    f"Required metric '{ent['key']}' (results.json={ent['formatted']}) missing or altered in paper.tex"
                )
            else:
                missing_flat.append(f"{ent['key']}={ent['formatted']}")

        if ent["in_summary"] and summary_txt and not _present_in(tval, summary_tokens):
            errors.append(
                f"Summary Sheet missing required metric '{ent['key']}' (results.json={ent['formatted']})"
            )

    if numeric_entries and matched_count == 0 and not any("missing or altered" in e for e in errors):
        errors.append(
            f"None of the {len(numeric_entries)} numeric metric(s) in results.json were found in paper.tex"
        )
    elif missing_flat:
        warnings.append(f"Unreported results.json metric(s) not detected in paper.tex: {missing_flat[:6]}")

    # Labeled contradiction check: unwrap math styling so `\mathrm{RMSE} = 2.45` and `$R^2 = 0.750$` match cleanly
    raw_search_prose = summary_txt + "\n" + body_txt + "\n" + memo_txt
    search_prose = re.sub(
        r"\\(?:mathrm|text|textbf|textit|operatorname|mathit)\{([^}]*)\}", r"\1", raw_search_prose
    )
    search_prose = re.sub(r"(?<=\d)\{,\}(?=\d)", ",", search_prose)
    checked_labels: Set[str] = set()
    for ent in numeric_entries:
        explicit_scope = bool(ent["aliases"]) or ent["section"] in ("headline_metrics", "summary_metrics")
        raw_aliases = [ent["label"]] + list(ent["aliases"])
        for alias in raw_aliases:
            a_str = str(alias).strip()
            a_norm = _norm_key(a_str)
            if len(a_str) < 2 or not a_norm or a_norm in checked_labels:
                continue
            # Skip ultra-generic 1-3 letter keys unless explicitly aliased or declared as headline/summary metric
            if a_norm in GENERIC_SHORT_KEYS and not explicit_scope:
                continue
            # Only apply automatic inline `Label = Value` drift check on explicit metric identifiers
            if not re.match(r"^[A-Za-z][A-Za-z0-9^_\\ -]{1,24}$", a_str):
                continue
            checked_labels.add(a_norm)
            allowed = label_allowed_vals.get(a_norm, [])
            esc = re.escape(a_str).replace(r"\ ", r"\s+")
            pat = re.compile(
                rf"(?<![A-Za-z0-9_\\])\$?{esc}\$?\s*(?:=|is|of|:)\s*\$?(-?\d{{1,3}}(?:,\d{{3}})*(?:\.\d+)?|-?\d+(?:\.\d+)?)\$?",
                re.I,
            )
            for m in pat.finditer(search_prose):
                rep_v, rep_d = _parse_numeric_string(m.group(1))
                if rep_v is None:
                    continue
                if not any(_numbers_match(rep_v, rep_d, av) for av in allowed):
                    errors.append(
                        f"Labeled metric contradiction for '{a_str}': paper reports {m.group(1)} "
                        f"vs results.json {allowed[:4]}"
                    )

    # 4. Cross-site 4-anchor check: Summary Sheet & Memo significant numbers must exist in Body or results.json
    all_res_vals = [ent["_num"] for ent in numeric_entries]
    if isinstance(data.get("tables"), dict):
        for rows_obj in data["tables"].values():
            if isinstance(rows_obj, dict):
                for row_obj in rows_obj.values():
                    if isinstance(row_obj, dict):
                        for cell_v in row_obj.values():
                            nv, _ = _parse_numeric_string(str(cell_v))
                            if nv is not None:
                                all_res_vals.append(nv)

    def _is_significant_metric(val: float, dec: int, raw: str) -> bool:
        if dec >= 1 or raw.endswith("%") or (raw and raw[-1] in _SCALE_SUFFIXES):
            return True
        if abs(val) >= 100 and not (1900 <= val <= 2100):
            return True
        return False

    def _backed_by_results(val: float, dec: int, raw: str = "") -> bool:
        if any(
            _numbers_match(val, dec, rv) or (rv < 0 and _numbers_match(val, dec, abs(rv)))
            for rv in all_res_vals
        ):
            return True
        unsc = _unscaled_token(raw)
        if unsc is not None:
            uv, ud = unsc
            if any(
                _numbers_match(uv, ud, rv) or (rv < 0 and _numbers_match(uv, ud, abs(rv)))
                for rv in all_res_vals
            ):
                return True
        return False

    def _backed_by_body(val: float, dec: int, raw: str = "") -> bool:
        if _present_in(val, body_tokens):
            return True
        if any(_numbers_match(val, dec, bv) or (bv < 0 and _numbers_match(val, dec, abs(bv))) for bv, _, _ in body_tokens):
            return True
        unsc = _unscaled_token(raw)
        if unsc is not None:
            uv, ud = unsc
            if _present_in(uv, body_tokens) or any(_numbers_match(uv, ud, bv) for bv, _, _ in body_tokens):
                return True
        return False

    unbacked_summary: List[str] = []
    if summary_txt and body_tokens:
        for sv, sd, sraw in summary_tokens:
            if not _is_significant_metric(sv, sd, sraw):
                continue
            in_body = _backed_by_body(sv, sd, sraw)
            in_res = _backed_by_results(sv, sd, sraw)
            if not in_body and not in_res:
                unbacked_summary.append(sraw)
    if unbacked_summary:
        warnings.append(
            f"Summary Sheet reports metric(s) absent from both Body and results.json (check 4-site lock): {sorted(set(unbacked_summary))[:6]}"
        )

    unbacked_memo: List[str] = []
    if memo_txt and body_tokens:
        for mv, md, mraw in memo_tokens:
            if not _is_significant_metric(mv, md, mraw):
                continue
            in_body = _backed_by_body(mv, md, mraw)
            in_res = _backed_by_results(mv, md, mraw)
            if not in_body and not in_res:
                unbacked_memo.append(mraw)
    if unbacked_memo:
        warnings.append(
            f"Closing Memo/Letter reports metric(s) absent from both Body and results.json: {sorted(set(unbacked_memo))[:6]}"
        )

    report = {
        "metrics_checked": len(numeric_entries),
        "metrics_matched": matched_count,
        "tables_checked": tables_checked,
        "cells_checked": cells_checked,
        "macros_checked": macros_checked,
        "summary_tokens": len(summary_tokens),
    }
    return errors, warnings, report


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Emit LaTeX scalar metric macros from results.json and verify paper.tex numeric parity."
    )
    ap.add_argument("--results", required=True, help="Path to results.json")
    ap.add_argument("--emit-macros", default=None, help="Optional output path for results_macros.tex")
    ap.add_argument("--check-tex", default=None, help="Optional path to paper.tex to verify consistency")
    ap.add_argument("--macros", default=None, help="Optional existing results_macros.tex path for expansion")
    ap.add_argument("--prefix", default="Res", help="LaTeX macro prefix (default: Res)")
    ap.add_argument("--strict", action="store_true", help="Treat every unreported flat metric as an error")
    args = ap.parse_args()

    if args.emit_macros:
        emitted = generate_latex_macros(args.results, args.emit_macros, prefix=args.prefix)
        print(f"[SYNC] Emitted {len(emitted)} macro(s) to {args.emit_macros}")

    if args.check_tex:
        mpath = args.macros or args.emit_macros
        errs, warns, rep = verify_numeric_consistency(
            args.results, args.check_tex, macros_path=mpath, strict=args.strict
        )
        print(f"[NUMERIC PARITY] {os.path.basename(args.check_tex)} | {rep}")
        for w in warns:
            print(f"  [WARN] {w}")
        for e in errs:
            print(f"  [FAIL] {e}")
        if errs:
            print(f"[RESULT] FAILED with {len(errs)} error(s) and {len(warns)} warning(s).")
            return 1
        print(f"[RESULT] PASSED with 0 errors and {len(warns)} warning(s).")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
