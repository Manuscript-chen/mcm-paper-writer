#!/usr/bin/env python3
"""Export an MCM/ICM LaTeX paper (article or mcmthesis) into an editable Word (.docx) draft.

Designed so human team members can open, review, comment, and revise prose,
Summary Sheet wording, equations, tables, and stakeholder memos directly in
Microsoft Word or WPS Office without wrestling with raw LaTeX syntax.

Features:
  - Supports both `templates/mcm_paper.tex` (`article`) and `templates/mcm_paper_mcmthesis.tex` (`mcmthesis`)
  - Expands local `\\input{...}` fragments, `results_macros.tex` scalar macros, and preamble metadata macros
  - Resolves `\\ref` / `\\eqref` / `\\cite` via `paper.aux`
  - Converts EVERY display equation (`equation`, `align`, `gather`, `multline`, `\\[...\\]`, `$$...$$`)
    into native editable Word OMML (`<m:oMathPara><m:oMath>...</m:oMath></m:oMathPara>`) with
    right-aligned equation numbers inside borderless 2-column tables
  - Converts EVERY inline math expression (`$...$`, `\\(...\\)`) across body prose, Summary Sheet,
    Memo boxes, list items, table cells, figure/table captions, and algorithms into native `<m:oMath>`
    while keeping escaped currency (`\\$10,000`) strictly as plain text
  - Enforces Option 1 classic pure-black typography (`0` blue XML hits across `document.xml` and `styles.xml`)
  - Builds official 3-column COMAP Page 1 Summary Sheet header, running Team # header (Pages 2+),
    Word Heading 1/2/3 outline navigation, true three-line booktabs Word tables (caption above +
    italic footnote below), embedded 600-DPI figures (caption below), bordered Memo/Letter/Article
    callout boxes (including nested `memotable`), IEEE References, and Report on Use of AI

Requires Python 3.9+, `python-docx`, and `lxml` only. Zero hardcoded years or private paths.

Usage:
    python scripts/export_docx_draft.py <paper.tex> [--out paper_draft.docx] [--aux paper.aux]
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from typing import Dict, List, Optional, Set, Tuple

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from latex_to_omml import (  # noqa: E402
    MATH_NS,
    latex_to_omath,
    latex_to_omath_para,
    split_display_equations,
)

try:
    from sync_results_to_latex import expand_result_macros, load_latex_macros
except Exception:
    expand_result_macros = None
    load_latex_macros = None


_DOLLAR_SENTINEL = "\x00DOLLAR\x00"
_BULLET = chr(8226)
_EN_DASH = chr(8211)
_EM_DASH = chr(8212)
_LDQUO = chr(8220)
_RDQUO = chr(8221)

_KNOWN_OFFICE_BLUES = {
    "4F81BD", "365F91", "243F60", "17365D", "1F497D", "2F5496", "4472C4",
    "1B365D", "31849B", "348DA5", "0563C1", "0000FF", "4BACC6", "205867",
    "276A7C", "2C4C74", "A5D5E2", "A7BFDE", "B6DDE8", "B8CCE4", "D2EAF1",
    "D3DFEE", "DAEEF3", "DBE5F1", "EDF2F8", "EDF6F9", "475569",
}


def _strip_comments(tex: str) -> str:
    return re.sub(r"(?<!\\)%.*$", "", tex, flags=re.M)


def _extract_braced(s: str, pos: int) -> Tuple[str, int]:
    if pos >= len(s) or s[pos] != "{":
        return "", pos
    depth = 0
    start = pos + 1
    i = pos
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return s[start:i], i + 1
        i += 1
    return s[start:], n


def _protect_escaped_dollars(s: str) -> str:
    """Replace escaped currency `\\$` with a sentinel while preserving `\\\\$` (newline + math)."""
    out: List[str] = []
    i = 0
    n = len(s)
    while i < n:
        if s[i] == "\\" and i + 1 < n:
            nxt = s[i + 1]
            if nxt == "\\":
                out.append("\\\\")
                i += 2
                continue
            if nxt == "$":
                out.append(_DOLLAR_SENTINEL)
                i += 2
                continue
        out.append(s[i])
        i += 1
    return "".join(out)


def _expand_local_inputs(
    tex: str,
    tex_dir: str,
    visited: Optional[Set[str]] = None,
    depth: int = 0,
) -> str:
    """Inline local `\\input{...}` / `\\include{...}` fragments (skipping `results_macros`)."""
    if depth >= 6:
        return tex
    seen = set(visited) if visited is not None else set()

    def _replace_input(m: re.Match) -> str:
        raw_target = m.group(1).strip()
        if not raw_target:
            return ""
        base_stem = os.path.splitext(os.path.basename(raw_target))[0].lower()
        if base_stem == "results_macros":
            return ""
        cand = raw_target if os.path.isabs(raw_target) else os.path.join(tex_dir, raw_target)
        if not os.path.isfile(cand) and os.path.isfile(cand + ".tex"):
            cand = cand + ".tex"
        if not os.path.isfile(cand):
            return ""
        real = os.path.abspath(cand)
        if real in seen:
            return ""
        seen.add(real)
        try:
            content = _strip_comments(open(real, encoding="utf-8", errors="ignore").read())
            return _expand_local_inputs(content, os.path.dirname(real), seen, depth + 1)
        except Exception:
            return ""

    return re.sub(r"\\(?:input|include)\{([^}]+)\}", _replace_input, tex)


def _load_fallback_macros(macros_path: str) -> Dict[str, str]:
    """Parse `\\newcommand`/`\\providecommand`/`\\renewcommand` scalar definitions."""
    macros: Dict[str, str] = {}
    if not macros_path or not os.path.isfile(macros_path):
        return macros
    raw = _strip_comments(open(macros_path, encoding="utf-8", errors="ignore").read())
    for m in re.finditer(r"\\(?:new|provide|renew)command\*?\{\\([A-Za-z]+)\}\{", raw):
        val, _ = _extract_braced(raw, m.end() - 1)
        macros[m.group(1)] = val
    return macros


def _expand_macros_dict(tex: str, macros: Dict[str, str]) -> str:
    if not macros:
        return tex
    out = tex
    for name in sorted(macros.keys(), key=len, reverse=True):
        val = macros[name]
        out = re.sub(rf"\\{re.escape(name)}(?:\{{\}}|(?![A-Za-z]))", lambda _, v=val: v, out)
    return out


def _parse_aux_labels(aux_path: Optional[str]) -> Tuple[Dict[str, str], Dict[str, str]]:
    labels: Dict[str, str] = {}
    cites: Dict[str, str] = {}
    if not aux_path or not os.path.isfile(aux_path):
        return labels, cites
    raw = open(aux_path, encoding="utf-8", errors="ignore").read()
    for m in re.finditer(r"\\newlabel\{([^}]+)\}\{\{([^}]*)\}", raw):
        labels[m.group(1)] = m.group(2)
    for m in re.finditer(r"\\bibcite\{([^}]+)\}\{([^}]*)\}", raw):
        cites[m.group(1)] = m.group(2)
    return labels, cites


def _unwrap_cmd_two_args(text: str, cmd_name: str, keep_arg: int) -> str:
    """Replace `\\cmd{arg1}{arg2}` with arg1 (keep_arg=1) or arg2 (keep_arg=2), brace-balanced."""
    pat = re.compile(rf"\\{cmd_name}\{{")
    out: List[str] = []
    pos = 0
    while pos < len(text):
        m = pat.search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos : m.start()])
        a1, p1 = _extract_braced(text, m.end() - 1)
        while p1 < len(text) and text[p1].isspace():
            p1 += 1
        if p1 < len(text) and text[p1] == "{":
            a2, p2 = _extract_braced(text, p1)
            out.append(a1 if keep_arg == 1 else a2)
            pos = p2
        else:
            out.append(a1)
            pos = p1
    return "".join(out)


def _unwrap_multicolumn_multirow(row_src: str) -> str:
    """Unwrap `\\multicolumn{k}{align}{body}` and `\\multirow{k}{w}{body}` with nested braces."""
    s = row_src
    for cmd in ("multicolumn", "multirow"):
        pat = re.compile(rf"\\{cmd}\{{")
        out: List[str] = []
        pos = 0
        while pos < len(s):
            m = pat.search(s, pos)
            if not m:
                out.append(s[pos:])
                break
            out.append(s[pos : m.start()])
            _, p1 = _extract_braced(s, m.end() - 1)
            while p1 < len(s) and s[p1].isspace():
                p1 += 1
            _, p2 = _extract_braced(s, p1)
            while p2 < len(s) and s[p2].isspace():
                p2 += 1
            body, p3 = _extract_braced(s, p2)
            out.append(body)
            pos = p3
        s = "".join(out)
    return s


def _preprocess_inline_wrappers(text: str) -> str:
    """Unwrap lightweight LaTeX link/PDF-string wrappers while preserving math and formatting."""
    s = _unwrap_cmd_two_args(text, "texorpdfstring", keep_arg=1)
    s = _unwrap_cmd_two_args(s, "href", keep_arg=2)
    s = _unwrap_cmd_two_args(s, "textcolor", keep_arg=2)
    s = re.sub(r"\\(?:page)?color(?:\[[^\]]*\])?\{[^}]*\}", "", s)
    # Convert \url{...} to inner URL text
    pat_url = re.compile(r"\\url\{")
    out: List[str] = []
    pos = 0
    while pos < len(s):
        m = pat_url.search(s, pos)
        if not m:
            out.append(s[pos:])
            break
        out.append(s[pos : m.start()])
        inner, p1 = _extract_braced(s, m.end() - 1)
        out.append(inner)
        pos = p1
    s = "".join(out)
    # Convert \footnote{...} to parenthetical note cleanly
    pat_fn = re.compile(r"\\footnote\{")
    out = []
    pos = 0
    while pos < len(s):
        m = pat_fn.search(s, pos)
        if not m:
            out.append(s[pos:])
            break
        out.append(s[pos : m.start()])
        inner, p1 = _extract_braced(s, m.end() - 1)
        out.append(f" ({inner.strip()})")
        pos = p1
    return "".join(out)


_LATEX_ACCENT_MAPS: Dict[str, Dict[str, str]] = {
    '"': {
        "a": "\u00e4", "e": "\u00eb", "i": "\u00ef", "o": "\u00f6", "u": "\u00fc", "y": "\u00ff",
        "A": "\u00c4", "E": "\u00cb", "I": "\u00cf", "O": "\u00d6", "U": "\u00dc", "Y": "\u0178",
    },
    "'": {
        "a": "\u00e1", "e": "\u00e9", "i": "\u00ed", "o": "\u00f3", "u": "\u00fa", "y": "\u00fd",
        "c": "\u0107", "n": "\u0144", "s": "\u015b", "z": "\u017a",
        "A": "\u00c1", "E": "\u00c9", "I": "\u00cd", "O": "\u00d3", "U": "\u00da", "Y": "\u00dd",
        "C": "\u0106", "N": "\u0143", "S": "\u015a", "Z": "\u0179",
    },
    "`": {
        "a": "\u00e0", "e": "\u00e8", "i": "\u00ec", "o": "\u00f2", "u": "\u00f9",
        "A": "\u00c0", "E": "\u00c8", "I": "\u00cc", "O": "\u00d2", "U": "\u00d9",
    },
    "^": {
        "a": "\u00e2", "e": "\u00ea", "i": "\u00ee", "o": "\u00f4", "u": "\u00fb",
        "A": "\u00c2", "E": "\u00ca", "I": "\u00ce", "O": "\u00d4", "U": "\u00db",
    },
    "~": {
        "a": "\u00e3", "n": "\u00f1", "o": "\u00f5",
        "A": "\u00c3", "N": "\u00d1", "O": "\u00d5",
    },
    "=": {
        "a": "\u0101", "e": "\u0113", "i": "\u012b", "o": "\u014d", "u": "\u016b",
        "A": "\u0100", "E": "\u0112", "I": "\u012a", "O": "\u014c", "U": "\u016a",
    },
}
_LATEX_LETTER_ACCENT_MAPS: Dict[str, Dict[str, str]] = {
    "c": {"c": "\u00e7", "C": "\u00c7", "s": "\u015f", "S": "\u015e", "t": "\u0163", "T": "\u0162"},
    "v": {
        "c": "\u010d", "C": "\u010c", "s": "\u0161", "S": "\u0160", "z": "\u017e", "Z": "\u017d",
        "r": "\u0159", "R": "\u0158", "e": "\u011b", "E": "\u011a", "n": "\u0148", "N": "\u0147",
    },
    "r": {"a": "\u00e5", "A": "\u00c5", "u": "\u016f", "U": "\u016e"},
}
_LATEX_SPECIAL_LETTERS: Dict[str, str] = {
    "aa": "\u00e5", "AA": "\u00c5",
    "o": "\u00f8", "O": "\u00d8",
    "ae": "\u00e6", "AE": "\u00c6",
    "oe": "\u0153", "OE": "\u0152",
    "ss": "\u00df",
    "l": "\u0142", "L": "\u0141",
}
_ACCENT_SYM_RE = re.compile(r'(?<!\\)\\(["\'`^~=])(?:\{\\i\}|\\i(?![A-Za-z])|\{([A-Za-z])\}|([A-Za-z]))')
_ACCENT_LET_RE = re.compile(r"(?<!\\)\\([cvr])(?:\{([A-Za-z])\}|[ \t]+([A-Za-z]))")
_SPECIAL_LET_RE = re.compile(r"(?<!\\)\\(aa|AA|o|O|ae|AE|oe|OE|ss|l|L)(?:\{\}|[ \t]+|(?![A-Za-z]))")


def _decode_latex_accents(text: str) -> str:
    """Decode standard LaTeX text diacritics and Scandinavian/European letters into Unicode."""
    def _rep_sym(m: re.Match) -> str:
        acc = m.group(1)
        ch = m.group(2) or m.group(3) or "i"
        return _LATEX_ACCENT_MAPS.get(acc, {}).get(ch, m.group(0))

    def _rep_let(m: re.Match) -> str:
        cmd = m.group(1)
        ch = m.group(2) or m.group(3) or ""
        return _LATEX_LETTER_ACCENT_MAPS.get(cmd, {}).get(ch, m.group(0))

    s = _ACCENT_SYM_RE.sub(_rep_sym, text)
    s = _ACCENT_LET_RE.sub(_rep_let, s)
    s = _SPECIAL_LET_RE.sub(lambda m: _LATEX_SPECIAL_LETTERS[m.group(1)], s)
    return s


def _clean_plain_segment(
    text: str,
    labels: Dict[str, str],
    cites: Dict[str, str],
    bib_order: Dict[str, int],
    strip_edges: bool = False,
) -> str:
    """Clean non-math LaTeX prose into pure readable text with zero raw `\\cmd` leaks."""
    s = text
    s = re.sub(r"\\(?:page)?color(?:\[[^\]]*\])?\{[^}]*\}", "", s)
    s = re.sub(r"\\(?:begin|end)\{(?:center|flushleft|flushright|quote|minipage)\}(?:\[[^\]]*\])?(?:\{[^}]*\})?", " ", s)
    s = re.sub(r"\\phantomsection\b", "", s)
    s = re.sub(r"\\label\{[^}]*\}", "", s)
    s = re.sub(r"\\(?:vspace|hspace|setlength|addtolength|needspace)\*?\{[^}]*\}(?:\{[^}]*\})?", " ", s)
    s = re.sub(r"\\rule(?:\[[^\]]*\])?\{[^}]*\}\{[^}]*\}", "", s)
    s = re.sub(
        r"\\(?:noindent|centering|raggedright|raggedleft|small|footnotesize|scriptsize|tiny|"
        r"normalsize|large|Large|LARGE|huge|Huge|bfseries|itshape|mdseries|rmfamily|sffamily|"
        r"ttfamily|upshape|slshape|scshape|hfill|vfill|clearpage|newpage|FloatBarrier|"
        r"tableofcontents|maketitle|protect|relax|arraybackslash)\b",
        "",
        s,
    )
    # Resolve cross-references and citations
    def _rep_ref(m: re.Match) -> str:
        cmd, key = m.group(1), m.group(2).strip()
        val = labels.get(key, key)
        if cmd == "eq":
            return f"({val})"
        return str(val)

    s = re.sub(r"\\(eq|auto|page|c|C)?ref\{([^}]+)\}", _rep_ref, s)

    def _rep_cite(m: re.Match) -> str:
        keys = [k.strip() for k in m.group(1).split(",") if k.strip()]
        nums = [cites.get(k) or str(bib_order.get(k, k)) for k in keys]
        return "[" + ", ".join(nums) + "]"

    s = re.sub(r"\\cite[a-z]*(?:\[[^\]]*\])*\{([^}]+)\}", _rep_cite, s)

    # Unwrap any remaining lightweight text wrappers
    for _ in range(3):
        s = re.sub(r"\\(?:textbf|textit|emph|underline|texttt|textsf|textrm|mathrm|text|textsc|mbox|hbox)\{([^{}]*)\}", r"\1", s)

    # Decode LaTeX text diacritics & European letters BEFORE converting ~ or stripping unknown macros
    s = _decode_latex_accents(s)

    # Convert TeX punctuation, spacing commands, and escapes
    s = re.sub(r"(?<!\\)\\ ", " ", s)
    s = s.replace(r"\,", " ").replace(r"\;", " ").replace(r"\:", " ").replace(r"\!", "")
    s = s.replace(r"\quad", "  ").replace(r"\qquad", "    ")
    s = s.replace("~", " ").replace(r"\%", "%").replace(r"\&", "&").replace(r"\_", "_").replace(r"\#", "#")
    s = s.replace(r"\{", "{").replace(r"\}", "}")
    s = s.replace("{,}", ",")
    s = s.replace("``", _LDQUO).replace("''", _RDQUO).replace("---", _EM_DASH).replace("--", _EN_DASH)
    s = re.sub(r"\\(?:par|newline)\b", " ", s)
    s = re.sub(r"\\\\\*?(?:\[[^\]]*\])?", " ", s)

    # Drop any residual unknown LaTeX commands so zero \cmd leaks into <w:t>
    s = re.sub(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?", "", s)
    s = s.replace("{", "").replace("}", "")
    s = s.replace("\\", "")
    s = s.replace(_DOLLAR_SENTINEL, "$")
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip() if strip_edges else s


def _clean_inline_latex(
    text: str,
    labels: Dict[str, str],
    cites: Dict[str, str],
    bib_order: Dict[str, int],
    strip_edges: bool = True,
) -> str:
    """Clean inline LaTeX into a plain string (used for metadata/headings fallback)."""
    s = _protect_escaped_dollars(_preprocess_inline_wrappers(text))
    s = re.sub(r"(?<!\\)\\\((.+?)(?<!\\)\\\)", lambda m: m.group(1), s, flags=re.S)
    s = re.sub(r"(?<!\$)\$(?!\$)(.+?)(?<!\$)\$(?!\$)", lambda m: m.group(1), s, flags=re.S)
    return _clean_plain_segment(s, labels, cites, bib_order, strip_edges=strip_edges)


_INLINE_MATH_DOLLAR_RE = re.compile(r"(?<!\$)\$(?!\$)(.+?)(?<!\$)\$(?!\$)", flags=re.S)
_INLINE_MATH_PAREN_RE = re.compile(r"(?<!\\)\\\((.+?)(?<!\\)\\\)", flags=re.S)
_FMT_CMD_RE = re.compile(r"\\(textbf|textit|emph|texttt|underline)\{")


def _add_rich_runs(
    paragraph,
    raw_text: str,
    labels: Dict[str, str],
    cites: Dict[str, str],
    bib_order: Dict[str, int],
    font_size_pt: float = 10.5,
    bold: bool = False,
    italic: bool = False,
    color_rgb: Tuple[int, int, int] = (0x00, 0x00, 0x00),
) -> None:
    """Append formatted Word runs and native inline `<m:oMath>` preserving spaces and `\\$` currency."""
    from docx.shared import Pt, RGBColor

    normalized = re.sub(r"\s*\n\s*", " ", raw_text)
    prepared = _protect_escaped_dollars(_preprocess_inline_wrappers(normalized))
    rgb = RGBColor(*color_rgb)
    emitted_any = False

    def _append_text_run(txt: str, is_bold: bool, is_italic: bool, is_mono: bool, is_under: bool) -> None:
        nonlocal emitted_any
        if not txt:
            return
        r = paragraph.add_run(txt)
        r.font.name = "Courier New" if is_mono else "Times New Roman"
        r.font.size = Pt(font_size_pt - 0.5 if is_mono else font_size_pt)
        r.bold = is_bold
        r.italic = is_italic
        if is_under:
            r.underline = True
        r.font.color.rgb = rgb
        emitted_any = True

    def _emit_segment(
        seg: str,
        is_bold: bool,
        is_italic: bool,
        is_mono: bool,
        is_under: bool,
        strip_leading: bool,
        strip_trailing: bool,
    ) -> None:
        nonlocal emitted_any
        pos = 0
        n = len(seg)
        while pos < n:
            m_dol = _INLINE_MATH_DOLLAR_RE.search(seg, pos)
            m_par = _INLINE_MATH_PAREN_RE.search(seg, pos)
            m_fmt = _FMT_CMD_RE.search(seg, pos)

            candidates: List[Tuple[int, str, re.Match]] = []
            if m_dol:
                candidates.append((m_dol.start(), "dollar", m_dol))
            if m_par:
                candidates.append((m_par.start(), "paren", m_par))
            if m_fmt:
                candidates.append((m_fmt.start(), "fmt", m_fmt))

            if not candidates:
                tail = _clean_plain_segment(seg[pos:], labels, cites, bib_order, strip_edges=False)
                if strip_leading and not emitted_any:
                    tail = tail.lstrip()
                if strip_trailing:
                    tail = tail.rstrip()
                _append_text_run(tail, is_bold, is_italic, is_mono, is_under)
                break

            candidates.sort(key=lambda item: item[0])
            start_idx, kind, match = candidates[0]

            if start_idx > pos:
                pre = _clean_plain_segment(seg[pos:start_idx], labels, cites, bib_order, strip_edges=False)
                if strip_leading and not emitted_any:
                    pre = pre.lstrip()
                _append_text_run(pre, is_bold, is_italic, is_mono, is_under)

            if kind in ("dollar", "paren"):
                expr_raw = match.group(1).replace(_DOLLAR_SENTINEL, r"\$")
                # Resolve \ref/\eqref if embedded inside \text{...} in math
                expr_raw = re.sub(
                    r"\\(eq)?ref\{([^}]+)\}",
                    lambda rm: f"({labels.get(rm.group(2).strip(), rm.group(2).strip())})"
                    if rm.group(1) == "eq"
                    else str(labels.get(rm.group(2).strip(), rm.group(2).strip())),
                    expr_raw,
                )
                omath = latex_to_omath(expr_raw)
                paragraph._p.append(omath)
                emitted_any = True
                pos = match.end()
            else:
                cmd = match.group(1)
                inner, end_pos = _extract_braced(seg, match.end() - 1)
                _emit_segment(
                    inner,
                    is_bold=(is_bold or cmd == "textbf"),
                    is_italic=(is_italic or cmd in ("textit", "emph")),
                    is_mono=(is_mono or cmd == "texttt"),
                    is_under=(is_under or cmd == "underline"),
                    strip_leading=(strip_leading and not emitted_any),
                    strip_trailing=(strip_trailing and end_pos >= n),
                )
                pos = end_pos

    _emit_segment(
        prepared,
        is_bold=bold,
        is_italic=italic,
        is_mono=False,
        is_under=False,
        strip_leading=True,
        strip_trailing=True,
    )


def _set_cell_borders(cell, top=None, bottom=None, left=None, right=None) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.first_child_found_in("w:tcBorders")
    if tcBorders is None:
        tcBorders = OxmlElement("w:tcBorders")
        tcPr.append(tcBorders)
    for side, spec in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        if spec is None:
            continue
        el = tcBorders.find(qn(f"w:{side}"))
        if el is None:
            el = OxmlElement(f"w:{side}")
            tcBorders.append(el)
        el.set(qn("w:val"), spec.get("val", "single"))
        if "sz" in spec:
            el.set(qn("w:sz"), str(spec["sz"]))
        el.set(qn("w:space"), "0")
        if "color" in spec:
            el.set(qn("w:color"), spec["color"])


def _set_table_borderless(table) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tblPr = table._tbl.tblPr
    tblBorders = tblPr.first_child_found_in("w:tblBorders")
    if tblBorders is None:
        tblBorders = OxmlElement("w:tblBorders")
        tblPr.append(tblBorders)
    for side in ("top", "bottom", "left", "right", "insideH", "insideV"):
        el = tblBorders.find(qn(f"w:{side}"))
        if el is None:
            el = OxmlElement(f"w:{side}")
            tblBorders.append(el)
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        el.set(qn("w:space"), "0")


def _set_cell_width_twips(cell, twips: int) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tcPr = cell._tc.get_or_add_tcPr()
    tcW = tcPr.first_child_found_in("w:tcW")
    if tcW is None:
        tcW = OxmlElement("w:tcW")
        tcPr.append(tcW)
    tcW.set(qn("w:w"), str(twips))
    tcW.set(qn("w:type"), "dxa")


def _shade_cell(cell, fill_hex: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex.lstrip("#"))
    tcPr.append(shd)


def _is_blue_hex(hex_val: str) -> bool:
    hv = hex_val.strip().lstrip("#").upper()
    if len(hv) != 6 or not all(c in "0123456789ABCDEF" for c in hv):
        return False
    if hv in _KNOWN_OFFICE_BLUES:
        return True
    r = int(hv[0:2], 16)
    g = int(hv[2:4], 16)
    b = int(hv[4:6], 16)
    return (b > r + 12 and b >= g) or (b > r + 20 and g > r + 15)


def _enforce_pure_black_styles(doc) -> None:
    """Enforce Option 1 pure-black Times New Roman styles and eliminate default blue theme XML."""
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    for style_name, sz_pt, is_bold, is_italic in (
        ("Normal", 10.5, False, False),
        ("Heading 1", 13.5, True, False),
        ("Heading 2", 11.5, True, False),
        ("Heading 3", 10.5, True, True),
    ):
        try:
            st = doc.styles[style_name]
            st.font.name = "Times New Roman"
            st.font.size = Pt(sz_pt)
            st.font.bold = is_bold
            st.font.italic = is_italic
            st.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        except Exception:
            pass

    # Sanitize any inherited Office blue theme colors/fills in styles.xml so blue_xml = 0
    styles_el = doc.styles.element
    for el in styles_el.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "color":
            val = el.get(qn("w:val")) or ""
            theme = el.get(qn("w:themeColor")) or ""
            if _is_blue_hex(val) or theme in ("accent1", "accent5", "hyperlink", "followedHyperlink"):
                el.set(qn("w:val"), "000000")
                for attr in ("w:themeColor", "w:themeShade", "w:themeTint"):
                    el.attrib.pop(qn(attr), None)
        elif tag == "shd":
            fill = el.get(qn("w:fill")) or ""
            theme_f = el.get(qn("w:themeFill")) or ""
            if _is_blue_hex(fill) or theme_f in ("accent1", "accent5"):
                el.set(qn("w:fill"), "F2F2F2")
                for attr in ("w:themeFill", "w:themeFillShade", "w:themeFillTint"):
                    el.attrib.pop(qn(attr), None)
        elif tag in ("top", "bottom", "left", "right", "insideH", "insideV"):
            col = el.get(qn("w:color")) or ""
            theme_c = el.get(qn("w:themeColor")) or ""
            if _is_blue_hex(col) or theme_c in ("accent1", "accent5"):
                el.set(qn("w:color"), "333333")
                for attr in ("w:themeColor", "w:themeShade", "w:themeTint"):
                    el.attrib.pop(qn(attr), None)


def _extract_metadata(tex: str) -> Dict[str, str]:
    meta = {"year": "YYYY", "problem": "A", "tcn": "0000000", "title": "MCM/ICM Solution Draft"}
    is_mcmthesis = bool(re.search(r"\\documentclass(?:\[[^\]]*\])?\{mcmthesis\}", tex))

    def _find_macro(name: str) -> Optional[str]:
        m = re.search(rf"\\(?:re|provide)?newcommand\*?\{{\\{name}\}}\{{", tex)
        if not m:
            return None
        val, _ = _extract_braced(tex, m.end() - 1)
        return val.strip()

    yr = _find_macro("ContestYear")
    if yr:
        meta["year"] = yr
    pr = _find_macro("ProblemChosen")
    if pr:
        meta["problem"] = pr
    tn = _find_macro("TeamNumber")
    if tn:
        meta["tcn"] = tn
    pt = _find_macro("PaperTitle")
    if pt:
        meta["title"] = pt

    if is_mcmthesis:
        setup_m = re.search(r"\\mcmsetup\{", tex)
        if setup_m:
            setup_body, _ = _extract_braced(tex, setup_m.end() - 1)
            tcn_m = re.search(r"tcn\s*=\s*([A-Za-z0-9]+)", setup_body)
            prob_m = re.search(r"problem\s*=\s*([A-Fa-f]+)", setup_body)
            if tcn_m:
                meta["tcn"] = tcn_m.group(1)
            if prob_m:
                meta["problem"] = prob_m.group(1).upper()
        title_m = re.search(r"\\title\{", tex)
        if title_m:
            t_val, _ = _extract_braced(tex, title_m.end() - 1)
            if t_val.strip():
                meta["title"] = t_val.strip()

    meta["is_mcmthesis"] = "1" if is_mcmthesis else "0"
    return meta


def _render_display_equations(doc, block: str, eq_n: int) -> int:
    """Render display equation block as native OMML `<m:oMathPara><m:oMath>`."""
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    lines = split_display_equations(block)
    if not lines:
        return eq_n

    no_border = {"val": "none"}
    # Usable body width: 8.5 - 2 * 0.88 = 6.74 inches = 9706 twips (88% / 12% split)
    total_twips = 9706
    left_twips = 8542
    right_twips = 1164

    for line_latex, is_numbered in lines:
        omath_para = latex_to_omath_para(line_latex)
        if is_numbered:
            eq_n += 1
            tbl = doc.add_table(rows=1, cols=2)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            tbl.autofit = False
            _set_table_borderless(tbl)

            tblPr = tbl._tbl.tblPr
            tblW = tblPr.first_child_found_in("w:tblW")
            if tblW is None:
                tblW = OxmlElement("w:tblW")
                tblPr.append(tblW)
            tblW.set(qn("w:w"), str(total_twips))
            tblW.set(qn("w:type"), "dxa")
            tblLayout = OxmlElement("w:tblLayout")
            tblLayout.set(qn("w:type"), "fixed")
            tblPr.append(tblLayout)

            c_eq = tbl.rows[0].cells[0]
            c_num = tbl.rows[0].cells[1]
            c_eq.width = Inches(5.93)
            c_num.width = Inches(0.81)
            _set_cell_width_twips(c_eq, left_twips)
            _set_cell_width_twips(c_num, right_twips)
            c_eq.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            c_num.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_borders(c_eq, top=no_border, bottom=no_border, left=no_border, right=no_border)
            _set_cell_borders(c_num, top=no_border, bottom=no_border, left=no_border, right=no_border)

            p_eq = c_eq.paragraphs[0]
            p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_eq.paragraph_format.space_before = Pt(3)
            p_eq.paragraph_format.space_after = Pt(3)
            p_eq._p.append(omath_para)

            p_num = c_num.paragraphs[0]
            p_num.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p_num.paragraph_format.space_before = Pt(3)
            p_num.paragraph_format.space_after = Pt(3)
            r_num = p_num.add_run(f"({eq_n})")
            r_num.font.name = "Times New Roman"
            r_num.font.size = Pt(10.5)
            r_num.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        else:
            p_eq = doc.add_paragraph()
            p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_eq.paragraph_format.space_before = Pt(4)
            p_eq.paragraph_format.space_after = Pt(4)
            p_eq._p.append(omath_para)

    return eq_n


def _render_tabular_into_container(
    container,
    tab_src: str,
    labels: Dict[str, str],
    cites: Dict[str, str],
    bib_order: Dict[str, int],
    font_size_pt: float = 9.0,
) -> None:
    """Parse tabular/tabularx/memotable body and emit a booktabs Word table with OMML cells."""
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    begin_m = re.match(r"\\begin\{(tabularx?|memotable)\}", tab_src)
    if not begin_m:
        return
    env_kind = begin_m.group(1)
    pos = begin_m.end()
    # Optional [t]/[b]/[c] placement
    while pos < len(tab_src) and tab_src[pos].isspace():
        pos += 1
    if pos < len(tab_src) and tab_src[pos] == "[":
        end_br = tab_src.find("]", pos)
        if end_br != -1:
            pos = end_br + 1
    if env_kind == "tabularx":
        while pos < len(tab_src) and tab_src[pos].isspace():
            pos += 1
        _, pos = _extract_braced(tab_src, pos)
    while pos < len(tab_src) and tab_src[pos].isspace():
        pos += 1
    _, pos = _extract_braced(tab_src, pos)
    inner = tab_src[pos:]
    inner = re.sub(rf"\\end\{{{env_kind}\}}\s*$", "", inner)

    inner = inner.replace(r"\toprule", "").replace(r"\bottomrule", "")
    parts = re.split(r"\\midrule", inner, maxsplit=1)
    head_raw = parts[0] if len(parts) == 2 else ""
    body_raw = parts[1] if len(parts) == 2 else parts[0]

    def _parse_rows(chunk: str) -> List[Tuple[bool, List[str]]]:
        rows: List[Tuple[bool, List[str]]] = []
        for raw_r in re.split(r"\\\\\*?(?:\[[^\]]*\])?", chunk):
            rs = re.sub(
                r"\\(?:midrule|hline|cmidrule(?:\([^)]*\))?\{[^}]*\}|cline\{[^}]*\}|addlinespace(?:\[[^\]]*\])?)",
                "",
                raw_r,
            ).strip()
            if not rs or not re.search(r"(?<!\\)&", rs):
                continue
            shaded = bool(re.search(r"\\rowcolor(?:\[[^\]]*\])?\{", rs))
            rs = re.sub(r"\\rowcolor(?:\[[^\]]*\])?\{[^}]*\}", "", rs)
            rs = _unwrap_multicolumn_multirow(rs)
            # Split strictly on unescaped & so escaped \& never splits table columns
            cells = [c.strip() for c in re.split(r"(?<!\\)&", rs)]
            rows.append((shaded, cells))
        return rows

    h_rows = _parse_rows(head_raw)
    b_rows = _parse_rows(body_raw)
    all_rows = h_rows + b_rows
    if not all_rows:
        return
    ncols = max(len(r[1]) for r in all_rows)
    w_tbl = container.add_table(rows=len(all_rows), cols=ncols)
    w_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    no_border = {"val": "none"}
    thick_rule = {"val": "single", "sz": 12, "color": "000000"}
    thin_rule = {"val": "single", "sz": 6, "color": "333333"}
    n_head = len(h_rows)

    for ri, (is_shaded, cells) in enumerate(all_rows):
        row = w_tbl.rows[ri]
        is_header = ri < n_head
        for ci in range(ncols):
            cell = row.cells[ci]
            raw_cell = cells[ci] if ci < len(cells) else ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else WD_ALIGN_PARAGRAPH.CENTER
            _add_rich_runs(
                p,
                raw_cell,
                labels,
                cites,
                bib_order,
                font_size_pt=font_size_pt,
                bold=(is_header or is_shaded),
                color_rgb=(0x00, 0x00, 0x00),
            )
            if is_shaded:
                _shade_cell(cell, "F2F2F2")
            top_b = thick_rule if ri == 0 else no_border
            bot_b = (
                thin_rule
                if (n_head > 0 and ri == n_head - 1)
                else (thick_rule if ri == len(all_rows) - 1 else no_border)
            )
            _set_cell_borders(cell, top=top_b, bottom=bot_b, left=no_border, right=no_border)


def _render_booktabs_table(
    doc,
    tbl_block: str,
    table_num: int,
    labels: Dict[str, str],
    cites: Dict[str, str],
    bib_order: Dict[str, int],
) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    cap_m = re.search(r"\\caption(?:\[[^\]]*\])?\{", tbl_block)
    cap_raw = ""
    if cap_m:
        cap_raw, _ = _extract_braced(tbl_block, cap_m.end() - 1)

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(8)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.keep_with_next = True
    r_lbl = p_cap.add_run(f"Table {table_num}: ")
    r_lbl.bold = True
    r_lbl.font.name = "Times New Roman"
    r_lbl.font.size = Pt(9.5)
    r_lbl.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    if cap_raw.strip():
        _add_rich_runs(p_cap, cap_raw, labels, cites, bib_order, font_size_pt=9.5, color_rgb=(0x00, 0x00, 0x00))
    else:
        r_cap = p_cap.add_run("Summary Table")
        r_cap.font.name = "Times New Roman"
        r_cap.font.size = Pt(9.5)
        r_cap.font.color.rgb = RGBColor(0x00, 0x00, 0x00)

    tab_m = re.search(r"\\begin\{tabularx?\}.*?\\end\{tabularx?\}", tbl_block, flags=re.S)
    if tab_m:
        _render_tabular_into_container(doc, tab_m.group(0), labels, cites, bib_order, font_size_pt=9.0)

    tn_m = re.search(r"\\tabnote\{", tbl_block)
    if tn_m:
        tn_raw, _ = _extract_braced(tbl_block, tn_m.end() - 1)
        if tn_raw.strip():
            p_tn = doc.add_paragraph()
            p_tn.paragraph_format.space_before = Pt(2)
            p_tn.paragraph_format.space_after = Pt(8)
            r_tn = p_tn.add_run("Note: ")
            r_tn.italic = True
            r_tn.font.name = "Times New Roman"
            r_tn.font.size = Pt(8.5)
            r_tn.font.color.rgb = RGBColor(0x4A, 0x4A, 0x4A)
            _add_rich_runs(
                p_tn,
                tn_raw,
                labels,
                cites,
                bib_order,
                font_size_pt=8.5,
                italic=True,
                color_rgb=(0x4A, 0x4A, 0x4A),
            )


def _render_figure(
    doc,
    fig_block: str,
    fig_num: int,
    tex_dir: str,
    labels: Dict[str, str],
    cites: Dict[str, str],
    bib_order: Dict[str, int],
) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor

    imgs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", fig_block)
    for raw_img in imgs:
        cand = raw_img.strip()
        full_p = cand if os.path.isabs(cand) else os.path.join(tex_dir, cand)
        if not os.path.isfile(full_p) and not os.path.splitext(full_p)[1]:
            for ext in (".png", ".jpg", ".jpeg"):
                if os.path.isfile(full_p + ext):
                    full_p += ext
                    break
        if os.path.isfile(full_p) and os.path.splitext(full_p)[1].lower() in (".png", ".jpg", ".jpeg", ".bmp"):
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_before = Pt(8)
            p_img.paragraph_format.space_after = Pt(3)
            p_img.paragraph_format.keep_with_next = True
            width_in = 5.9 if len(imgs) == 1 else 2.9
            p_img.add_run().add_picture(full_p, width=Inches(width_in))

    cap_m = re.search(r"\\caption(?:\[[^\]]*\])?\{", fig_block)
    cap_raw = ""
    if cap_m:
        cap_raw, _ = _extract_braced(fig_block, cap_m.end() - 1)

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(8)
    r_lbl = p_cap.add_run(f"Figure {fig_num}: ")
    r_lbl.bold = True
    r_lbl.font.name = "Times New Roman"
    r_lbl.font.size = Pt(9.5)
    r_lbl.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    if cap_raw.strip():
        _add_rich_runs(p_cap, cap_raw, labels, cites, bib_order, font_size_pt=9.5, color_rgb=(0x00, 0x00, 0x00))
    else:
        r_cap = p_cap.add_run("Figure")
        r_cap.font.name = "Times New Roman"
        r_cap.font.size = Pt(9.5)
        r_cap.font.color.rgb = RGBColor(0x00, 0x00, 0x00)


def _render_memo_box(
    doc,
    title: str,
    body: str,
    labels: Dict[str, str],
    cites: Dict[str, str],
    bib_order: Dict[str, int],
) -> None:
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.shared import Inches, Pt, RGBColor

    doc.add_page_break()
    tbl = doc.add_table(rows=2, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    border_black = {"val": "single", "sz": 8, "color": "1A1A1A"}
    hdr_cell = tbl.rows[0].cells[0]
    _shade_cell(hdr_cell, "222222")
    _set_cell_borders(hdr_cell, top=border_black, bottom=border_black, left=border_black, right=border_black)
    hp = hdr_cell.paragraphs[0]
    hp.paragraph_format.space_before = Pt(4)
    hp.paragraph_format.space_after = Pt(4)
    hr = hp.add_run(_clean_inline_latex(title, labels, cites, bib_order))
    hr.bold = True
    hr.font.name = "Times New Roman"
    hr.font.size = Pt(12)
    hr.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    body_cell = tbl.rows[1].cells[0]
    _set_cell_borders(body_cell, top=border_black, bottom=border_black, left=border_black, right=border_black)

    # Split body around embedded memotable / tabularx / tabular blocks
    memo_tab_re = re.compile(
        r"(\\begin\{memotable\}.*?\\end\{memotable\}|\\begin\{tabularx?\}.*?\\end\{tabularx?\})",
        flags=re.S,
    )
    first_para_used = False

    def _emit_memo_prose(chunk: str) -> None:
        nonlocal first_para_used
        clean_body = re.sub(r"\\begin\{(?:itemize|enumerate)\}(?:\[[^\]]*\])?", "\n", chunk)
        clean_body = re.sub(r"\\end\{(?:itemize|enumerate)\}", "\n", clean_body)
        clean_body = re.sub(r"\\item\b", "\n" + _BULLET + " ", clean_body)
        # Preserve explicit header line breaks (To: / From: / Subject:)
        clean_body = re.sub(r"\\\\\*?(?:\[[^\]]*\])?", "\n\n", clean_body)
        paras = [p.strip() for p in re.split(r"\n\s*\n+", clean_body) if p.strip()]
        for para in paras:
            lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
            if not lines:
                continue
            bullet_pfx = _BULLET + " "
            sub_items = lines if any(ln.startswith(bullet_pfx) for ln in lines) else [" ".join(lines)]
            for item in sub_items:
                if len(_clean_inline_latex(item, labels, cites, bib_order)) < 2:
                    continue
                if not first_para_used:
                    p = body_cell.paragraphs[0]
                    first_para_used = True
                else:
                    p = body_cell.add_paragraph()
                if item.startswith(bullet_pfx):
                    p.paragraph_format.left_indent = Inches(0.22)
                p.paragraph_format.space_before = Pt(3)
                p.paragraph_format.space_after = Pt(4)
                _add_rich_runs(p, item, labels, cites, bib_order, font_size_pt=10.0)

    pos = 0
    for tm in memo_tab_re.finditer(body):
        if tm.start() > pos:
            _emit_memo_prose(body[pos : tm.start()])
        _render_tabular_into_container(body_cell, tm.group(0), labels, cites, bib_order, font_size_pt=8.5)
        first_para_used = True
        pos = tm.end()
    if pos < len(body):
        _emit_memo_prose(body[pos:])


def _split_algo_statements(chunk: str) -> List[str]:
    """Split algorithm2e statements on `\\;` or `\\n` strictly outside `$...$` and `\\(...\\)` math spans."""
    stmts: List[str] = []
    buf: List[str] = []
    in_dollar = False
    in_paren_math = False
    i = 0
    n = len(chunk)
    while i < n:
        ch = chunk[i]
        if ch == "\\" and i + 1 < n:
            nxt = chunk[i + 1]
            if nxt in ("\\", "$"):
                buf.append(chunk[i : i + 2])
                i += 2
                continue
            if nxt == "(" and not in_dollar and not in_paren_math:
                in_paren_math = True
                buf.append(r"\(")
                i += 2
                continue
            if nxt == ")" and in_paren_math:
                in_paren_math = False
                buf.append(r"\)")
                i += 2
                continue
            if nxt == ";" and not in_dollar and not in_paren_math:
                st = "".join(buf).strip()
                if st:
                    stmts.append(st)
                buf = []
                i += 2
                continue
            buf.append(chunk[i : i + 2])
            i += 2
            continue
        if ch == "$" and not in_paren_math:
            if i + 1 < n and chunk[i + 1] == "$":
                in_dollar = not in_dollar
                buf.append("$$")
                i += 2
                continue
            in_dollar = not in_dollar
            buf.append("$")
            i += 1
            continue
        if ch == "\n" and not in_dollar and not in_paren_math:
            st = "".join(buf).strip()
            if st:
                stmts.append(st)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def _parse_algorithm_lines(src: str, indent: int = 0) -> List[Tuple[int, str]]:
    """Flatten algorithm2e block commands into `(indent_level, raw_line)` tuples preserving math."""
    out: List[Tuple[int, str]] = []
    # Strip outer algorithm wrapper, placement, label, caption, sizing
    s = re.sub(r"^\\begin\{algorithm\}(?:\[[^\]]*\])?", "", src.strip())
    s = re.sub(r"\\end\{algorithm\}\s*$", "", s).strip()
    s = re.sub(r"\\label\{[^}]*\}", "", s)
    s = re.sub(r"\\(?:small|footnotesize|normalsize|SetAlgoLined|DontPrintSemicolon|LinesNumbered)\b", "", s)

    # Remove \caption{...} cleanly (handled separately)
    cap_m = re.search(r"\\caption(?:\[[^\]]*\])?\{", s)
    if cap_m:
        _, end_c = _extract_braced(s, cap_m.end() - 1)
        s = s[: cap_m.start()] + s[end_c:]

    ctrl_two_arg = {
        "For": "for",
        "ForEach": "for each",
        "ForAll": "for all",
        "While": "while",
        "If": "if",
        "uIf": "if",
        "ElseIf": "else if",
        "uElseIf": "else if",
        "lIf": "if",
    }
    ctrl_one_arg = {
        "KwIn": "Input:",
        "KwOut": "Output:",
        "KwData": "Data:",
        "KwResult": "Result:",
        "Return": "return",
        "Else": "else",
        "uElse": "else",
        "tcp": "//",
        "tcc": "//",
    }

    cmd_re = re.compile(
        r"\\(ForEach|ForAll|For|While|uElseIf|ElseIf|uIf|lIf|If|uElse|Else|KwIn|KwOut|KwData|KwResult|Return|tcp|tcc)(?:\[[^\]]*\])?\{"
    )

    def _flush_plain(chunk: str, lvl: int) -> None:
        # Split statements on algorithm2e line terminator \; strictly outside math spans
        for st in _split_algo_statements(chunk):
            out.append((lvl, st))

    def _walk(chunk: str, lvl: int) -> None:
        pos = 0
        while pos < len(chunk):
            m = cmd_re.search(chunk, pos)
            if not m:
                _flush_plain(chunk[pos:], lvl)
                break
            if m.start() > pos:
                _flush_plain(chunk[pos : m.start()], lvl)
            cmd = m.group(1)
            arg1, p1 = _extract_braced(chunk, m.end() - 1)
            if cmd in ctrl_two_arg:
                kw = ctrl_two_arg[cmd]
                while p1 < len(chunk) and chunk[p1].isspace():
                    p1 += 1
                if p1 < len(chunk) and chunk[p1] == "{":
                    body, p2 = _extract_braced(chunk, p1)
                    out.append((lvl, f"\\textbf{{{kw}}} {arg1.strip()}:"))
                    _walk(body, lvl + 1)
                    pos = p2
                else:
                    out.append((lvl, f"\\textbf{{{kw}}} {arg1.strip()}"))
                    pos = p1
            elif cmd in ("Else", "uElse"):
                out.append((lvl, r"\textbf{else:}"))
                _walk(arg1, lvl + 1)
                pos = p1
            else:
                lbl = ctrl_one_arg[cmd]
                if cmd in ("tcp", "tcc"):
                    out.append((lvl, f"{lbl} {arg1.strip()}"))
                else:
                    out.append((lvl, f"\\textbf{{{lbl}}} {arg1.strip()}"))
                pos = p1

    _walk(s, indent)
    return out


def _render_algorithm(
    doc,
    alg_block: str,
    alg_num: int,
    labels: Dict[str, str],
    cites: Dict[str, str],
    bib_order: Dict[str, int],
) -> None:
    from docx.shared import Inches, Pt, RGBColor

    cap_m = re.search(r"\\caption(?:\[[^\]]*\])?\{", alg_block)
    cap_raw = ""
    if cap_m:
        cap_raw, _ = _extract_braced(alg_block, cap_m.end() - 1)

    p_hdr = doc.add_paragraph()
    p_hdr.paragraph_format.space_before = Pt(6)
    p_hdr.paragraph_format.space_after = Pt(2)
    p_hdr.paragraph_format.keep_with_next = True
    r_h = p_hdr.add_run(f"Algorithm {alg_num}: ")
    r_h.bold = True
    r_h.font.name = "Times New Roman"
    r_h.font.size = Pt(9.5)
    r_h.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    if cap_raw.strip():
        _add_rich_runs(p_hdr, cap_raw, labels, cites, bib_order, font_size_pt=9.5, bold=True)

    for lvl, line in _parse_algorithm_lines(alg_block):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.25 + 0.2 * lvl)
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(1.5)
        _add_rich_runs(p, line, labels, cites, bib_order, font_size_pt=9.0)


def _extract_heading_title(tok: str) -> Tuple[int, bool, str]:
    """Return (level, is_starred, title_raw) for a \\section/\\subsection/\\subsubsection token."""
    m = re.match(r"\\((?:sub){0,2})section(\*?)(?:\[[^\]]*\])?\{", tok)
    if not m:
        return 1, False, ""
    lvl = 1 + (len(m.group(1)) // 3)
    is_star = bool(m.group(2))
    title_raw, _ = _extract_braced(tok, m.end() - 1)
    return lvl, is_star, title_raw


def export_latex_to_docx(
    tex_path: str,
    out_docx: Optional[str] = None,
    aux_path: Optional[str] = None,
) -> Dict[str, object]:
    """Convert an MCM/ICM LaTeX file into an editable Word (.docx) draft with native OMML math."""
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor

    tex_abs = os.path.abspath(tex_path)
    tex_dir = os.path.dirname(tex_abs)
    if out_docx is None:
        stem = os.path.splitext(os.path.basename(tex_abs))[0]
        out_docx = os.path.join(tex_dir, f"{stem}_draft.docx")
    if aux_path is None:
        cand_aux = os.path.splitext(tex_abs)[0] + ".aux"
        if os.path.isfile(cand_aux):
            aux_path = cand_aux

    raw_tex = open(tex_abs, encoding="utf-8", errors="ignore").read()
    tex = _strip_comments(raw_tex)

    # Expand local \input{...} fragments (externalized tables/sections) before macro expansion
    tex = _expand_local_inputs(tex, tex_dir, visited={tex_abs})

    # Extract metadata BEFORE expanding macros in body so preamble macro values are captured cleanly
    meta = _extract_metadata(tex)

    # Expand results_macros.tex scalar macros across entire document (including inputs)
    macros_file = os.path.join(tex_dir, "results_macros.tex")
    if os.path.isfile(macros_file):
        if load_latex_macros and expand_result_macros:
            tex = expand_result_macros(tex, load_latex_macros(macros_file))
        else:
            tex = _expand_macros_dict(tex, _load_fallback_macros(macros_file))

    # Re-extract metadata in case title/macros referenced results macros, and expand metadata macros in body
    meta = _extract_metadata(tex)
    meta_macros = {
        "TeamNumber": meta["tcn"],
        "ContestYear": meta["year"],
        "ProblemChosen": meta["problem"],
        "PaperTitle": meta["title"],
    }

    labels, cites = _parse_aux_labels(aux_path)

    doc_body = tex.split(r"\begin{document}", 1)[-1]
    doc_body = doc_body.split(r"\end{document}", 1)[0]
    doc_body = _expand_macros_dict(doc_body, meta_macros)

    # Pre-index bibliography entries for citation numbering fallback
    bib_entries: List[Tuple[str, str]] = []
    bib_order: Dict[str, int] = {}
    bib_m = re.search(r"\\begin\{thebibliography\}\{[^}]*\}(.*?)\\end\{thebibliography\}", doc_body, flags=re.S)
    if bib_m:
        for bm in re.finditer(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}(.*?)(?=\\bibitem|\Z)", bib_m.group(1), flags=re.S):
            k = bm.group(1).strip()
            bib_order[k] = len(bib_entries) + 1
            bib_entries.append((k, bm.group(2).strip()))

    doc = Document()
    _enforce_pure_black_styles(doc)

    sec0 = doc.sections[0]
    sec0.page_width = Inches(8.5)
    sec0.page_height = Inches(11.0)
    sec0.top_margin = Inches(0.88)
    sec0.bottom_margin = Inches(0.88)
    sec0.left_margin = Inches(0.88)
    sec0.right_margin = Inches(0.88)
    sec0.different_first_page_header_footer = True

    # Running Header (Pages 2+) in neutral dark gray (zero blue)
    hdr = sec0.header
    hp = hdr.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    hr = hp.add_run(f"Team # {meta['tcn']}    |    MCM/ICM Editable Word Draft (Problem {meta['problem']})")
    hr.font.name = "Arial"
    hr.font.size = Pt(9.0)
    hr.font.color.rgb = RGBColor(0x4A, 0x4A, 0x4A)

    # Page 1: Official 3-Column COMAP Summary Sheet Header
    hdr_tbl = doc.add_table(rows=2, cols=3)
    hdr_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    no_b = {"val": "none"}
    bot_rule = {"val": "single", "sz": 10, "color": "1A1A1A"}
    row0_txts = ["Problem Chosen", f"{meta['year']} MCM/ICM", "Team Control Number"]
    row1_txts = [meta["problem"], "Summary Sheet", meta["tcn"]]
    for ci in range(3):
        c0 = hdr_tbl.rows[0].cells[ci]
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r0 = p0.add_run(row0_txts[ci])
        r0.bold = True
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(10.5)
        r0.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        _set_cell_borders(c0, top=no_b, bottom=no_b, left=no_b, right=no_b)

        c1 = hdr_tbl.rows[1].cells[ci]
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r1 = p1.add_run(row1_txts[ci])
        r1.bold = True
        r1.font.name = "Times New Roman"
        if ci in (0, 2):
            r1.font.size = Pt(18.0)
            r1.font.color.rgb = RGBColor(0xC6, 0x28, 0x28)
        else:
            r1.font.size = Pt(11.0)
            r1.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        _set_cell_borders(c1, top=no_b, bottom=bot_rule, left=no_b, right=no_b)

    # Title & Summary Heading
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(10)
    p_title.paragraph_format.space_after = Pt(6)
    _add_rich_runs(p_title, meta["title"], labels, cites, bib_order, font_size_pt=15.5, bold=True)

    p_sum_h = doc.add_paragraph()
    p_sum_h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sum_h.paragraph_format.space_before = Pt(2)
    p_sum_h.paragraph_format.space_after = Pt(6)
    rsh = p_sum_h.add_run("Summary")
    rsh.bold = True
    rsh.font.name = "Times New Roman"
    rsh.font.size = Pt(12.0)
    rsh.font.color.rgb = RGBColor(0x00, 0x00, 0x00)

    # Extract Summary Sheet body + Keywords
    sum_raw = ""
    kw_raw = ""
    if meta["is_mcmthesis"] == "1":
        abs_m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", doc_body, flags=re.S)
        if abs_m:
            kw_m = re.search(r"\\begin\{keywords\}(.*?)\\end\{keywords\}", abs_m.group(1), flags=re.S)
            if kw_m:
                kw_raw = kw_m.group(1)
                sum_raw = re.sub(r"\\begin\{keywords\}.*?\\end\{keywords\}", "", abs_m.group(1), flags=re.S)
            else:
                sum_raw = abs_m.group(1)
    else:
        sum_m = re.search(r"Summary\s*\\par\}?(.*?)\\textbf\{Keywords:?\}([^\n]*)", doc_body, flags=re.S | re.I)
        if sum_m:
            sum_raw = sum_m.group(1)
            kw_raw = sum_m.group(2)

    for para in [p.strip() for p in re.split(r"\n\s*\n+", sum_raw) if p.strip()]:
        if para.startswith("\\vspace") or para.startswith("\\noindent\\rule"):
            continue
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.12
        _add_rich_runs(p, para, labels, cites, bib_order, font_size_pt=10.5)

    if kw_raw.strip():
        p_kw = doc.add_paragraph()
        p_kw.paragraph_format.space_before = Pt(4)
        rk1 = p_kw.add_run("Keywords: ")
        rk1.bold = True
        rk1.font.name = "Times New Roman"
        rk1.font.size = Pt(10.5)
        rk1.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        _add_rich_runs(p_kw, kw_raw, labels, cites, bib_order, font_size_pt=10.5)

    doc.add_page_break()

    # Main body starting from first \section
    sec_start = doc_body.find(r"\section")
    main_stream = doc_body[sec_start:] if sec_start != -1 else doc_body
    ai_m = re.search(r"\\section\*?\{Report\s+on\s+Use\s+of\s+AI\}(.*)\Z", main_stream, flags=re.S | re.I)
    ai_body = ai_m.group(1) if ai_m else ""
    if ai_m:
        main_stream = main_stream[: ai_m.start()]
    main_stream = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", "", main_stream, flags=re.S)

    # Tokenize structured blocks sequentially in document order
    block_pat = re.compile(
        r"(\\begin\{table\*?\}.*?\\end\{table\*?\}"
        r"|\\begin\{figure\*?\}.*?\\end\{figure\*?\}"
        r"|\\begin\{mcmmemo\}\{[^}]*\}.*?\\end\{mcmmemo\}"
        r"|\\begin\{memo\}(?:\[[^\]]*\])?.*?\\end\{memo\}"
        r"|\\begin\{(?:equation|align|gather|multline|eqnarray)\*?\}.*?\\end\{(?:equation|align|gather|multline|eqnarray)\*?\}"
        r"|(?<!\\)\\\[.*?(?<!\\)\\\]"
        r"|(?<!\\)\$\$.*?(?<!\\)\$\$"
        r"|\\begin\{algorithm\}.*?\\end\{algorithm\}"
        r"|\\(?:sub){0,2}section\*?(?:\[[^\]]*\])?\{(?:[^{}]|\{[^{}]*\})+\})",
        flags=re.S,
    )

    sec_n = sub_n = ssub_n = 0
    fig_n = tab_n = eq_n = alg_n = 0
    memo_count = 0

    def _emit_prose_chunk(chunk: str) -> None:
        cleaned = re.sub(r"\\begin\{(?:itemize|enumerate)\}(?:\[[^\]]*\])?", "\n", chunk)
        cleaned = re.sub(r"\\end\{(?:itemize|enumerate)\}", "\n", cleaned)
        cleaned = re.sub(r"\\item(?:\[[^\]]*\])?\b", "\n" + _BULLET + " ", cleaned)
        cleaned = re.sub(r"\\(?:clearpage|newpage|FloatBarrier|phantomsection|tableofcontents|maketitle)\b", "\n", cleaned)
        cleaned = re.sub(r"\\(?:setcounter|pagenumbering|fancyhead|renewcommand|setlength|label)\{[^}]*\}(?:\{[^}]*\})?", "", cleaned)
        bullet_pfx = _BULLET + " "
        for para in re.split(r"\n\s*\n+", cleaned):
            lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
            if not lines:
                continue
            if any(ln.startswith(bullet_pfx) for ln in lines):
                for ln in lines:
                    if len(_clean_inline_latex(ln, labels, cites, bib_order)) < 2:
                        continue
                    p = doc.add_paragraph()
                    p.paragraph_format.left_indent = Inches(0.25 if ln.startswith(bullet_pfx) else 0.0)
                    p.paragraph_format.space_before = Pt(2)
                    p.paragraph_format.space_after = Pt(3)
                    p.paragraph_format.line_spacing = 1.12
                    _add_rich_runs(p, ln, labels, cites, bib_order)
            else:
                joined = " ".join(lines)
                plain_chk = _clean_inline_latex(joined, labels, cites, bib_order)
                if len(plain_chk) < 2:
                    continue
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(5)
                p.paragraph_format.line_spacing = 1.12
                _add_rich_runs(p, joined, labels, cites, bib_order)

    pos = 0
    for m in block_pat.finditer(main_stream):
        if m.start() > pos:
            _emit_prose_chunk(main_stream[pos : m.start()])
        tok = m.group(0)

        if tok.startswith(r"\section") or tok.startswith(r"\subsection") or tok.startswith(r"\subsubsection"):
            lvl, is_star, t_raw = _extract_heading_title(tok)
            if lvl == 1:
                if not is_star:
                    sec_n += 1
                    sub_n = ssub_n = 0
                    pfx = f"{sec_n}  "
                else:
                    pfx = ""
                sz_pt, is_it = 13.5, False
            elif lvl == 2:
                if not is_star:
                    sub_n += 1
                    ssub_n = 0
                    pfx = f"{sec_n}.{sub_n}  "
                else:
                    pfx = ""
                sz_pt, is_it = 11.5, False
            else:
                if not is_star:
                    ssub_n += 1
                    pfx = f"{sec_n}.{sub_n}.{ssub_n}  "
                else:
                    pfx = ""
                sz_pt, is_it = 10.5, True

            h = doc.add_heading("", level=lvl)
            if pfx:
                rp = h.add_run(pfx)
                rp.font.name = "Times New Roman"
                rp.font.size = Pt(sz_pt)
                rp.bold = True
                rp.italic = is_it
                rp.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
            _add_rich_runs(h, t_raw, labels, cites, bib_order, font_size_pt=sz_pt, bold=True, italic=is_it)

        elif tok.startswith(r"\begin{table"):
            tab_n += 1
            _render_booktabs_table(doc, tok, tab_n, labels, cites, bib_order)

        elif tok.startswith(r"\begin{figure"):
            fig_n += 1
            _render_figure(doc, tok, fig_n, tex_dir, labels, cites, bib_order)

        elif tok.startswith(r"\begin{mcmmemo}"):
            memo_count += 1
            mm = re.match(r"\\begin\{mcmmemo\}\{([^}]*)\}(.*)\\end\{mcmmemo\}", tok, flags=re.S)
            if mm:
                _render_memo_box(doc, mm.group(1), mm.group(2), labels, cites, bib_order)

        elif tok.startswith(r"\begin{memo}"):
            memo_count += 1
            mm = re.match(r"\\begin\{memo\}(?:\[([^\]]*)\])?(.*)\\end\{memo\}", tok, flags=re.S)
            if mm:
                _render_memo_box(doc, mm.group(1) or "MEMORANDUM", mm.group(2), labels, cites, bib_order)

        elif tok.startswith(r"\begin{algorithm}"):
            alg_n += 1
            _render_algorithm(doc, tok, alg_n, labels, cites, bib_order)

        else:
            # Display equation (equation, align, gather, multline, eqnarray, \[...\], $$...$$)
            eq_n = _render_display_equations(doc, tok, eq_n)

        pos = m.end()

    if pos < len(main_stream):
        _emit_prose_chunk(main_stream[pos:])

    # Post-Cap IEEE References
    if bib_entries:
        doc.add_page_break()
        h_ref = doc.add_heading("References", level=1)
        for r in h_ref.runs:
            r.font.name = "Times New Roman"
            r.font.size = Pt(13.5)
            r.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        for idx, (_, ref_raw) in enumerate(bib_entries, 1):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.32)
            p.paragraph_format.first_line_indent = Inches(-0.32)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(3)
            r_num = p.add_run(f"[{idx}] ")
            r_num.font.name = "Times New Roman"
            r_num.font.size = Pt(9.5)
            r_num.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
            _add_rich_runs(p, ref_raw, labels, cites, bib_order, font_size_pt=9.5)

    # Post-Cap Report on Use of AI
    if ai_body.strip():
        doc.add_page_break()
        h_ai = doc.add_heading("Report on Use of AI", level=1)
        for r in h_ai.runs:
            r.font.name = "Times New Roman"
            r.font.size = Pt(13.5)
            r.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        _emit_prose_chunk(ai_body)

    # Ground-truth OMML XML element counts from document tree
    omath_count = len(doc.element.findall(f".//{{{MATH_NS}}}oMath"))
    omath_para_count = len(doc.element.findall(f".//{{{MATH_NS}}}oMathPara"))
    if eq_n > 0 and omath_para_count == 0:
        raise RuntimeError(
            f"OMML export integrity failure: equations={eq_n} but omath_para_count=0"
        )

    os.makedirs(os.path.dirname(os.path.abspath(out_docx)), exist_ok=True)
    doc.save(out_docx)
    return {
        "ok": True,
        "docx_path": os.path.abspath(out_docx),
        "size_bytes": os.path.getsize(out_docx),
        "sections": sec_n,
        "tables": tab_n,
        "figures": fig_n,
        "equations": eq_n,
        "omath_count": omath_count,
        "omath_para_count": omath_para_count,
        "memos": memo_count,
        "references": len(bib_entries),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export an MCM/ICM LaTeX manuscript into an editable Word (.docx) draft."
    )
    parser.add_argument("tex_path", help="Path to paper.tex")
    parser.add_argument("--out", default=None, help="Output .docx path (default: <stem>_draft.docx)")
    parser.add_argument("--aux", default=None, help="Optional paper.aux path for resolving cross-references")
    args = parser.parse_args(argv)

    if not os.path.isfile(args.tex_path):
        print(f"ERROR: LaTeX file not found: {args.tex_path}", file=sys.stderr)
        return 1

    res = export_latex_to_docx(args.tex_path, out_docx=args.out, aux_path=args.aux)
    print(
        f"[DOCX DRAFT] Saved {res['docx_path']} ({res['size_bytes']:,} bytes) | "
        f"sections={res['sections']} tables={res['tables']} figures={res['figures']} "
        f"equations={res['equations']} omath={res['omath_count']} omath_para={res['omath_para_count']} "
        f"memos={res['memos']} refs={res['references']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
