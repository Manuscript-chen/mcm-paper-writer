r"""Universal MCM/ICM LaTeX and Compiled PDF Automated Auditor (Problems A-F).

Enforces three-tier constraints grounded in multi-year O-prize empirical statistics:
  TIER 1 (Hard Errors -> non-zero exit code):
    1. Main solution page count <= 25 (excluding post-cap References & Report on Use of AI)
    2. Page 1 Summary Sheet single-page integrity (supports mcm_paper.tex and mcmthesis)
    3. Generally-not-standalone chapters forbidden (standalone Future Work, Ethics, Body Executive Summary)
    4. Unresolved references ('??', 'Equation ()', undefined \ref/\eqref/\cite) & \label{LastMainPage} order
    5. Verified reference manifest check (--verified-refs verified_refs.json: zero unverified refs)
    6. Bidirectional Notations Table <-> Body Display Equations symbol consistency & duplicate check
       + flattened subscripts/superscripts outside math mode (m2, km2, CO2, R2 =)
    7. Six-dimension table rules (zero vertical bars '|', caption ABOVE table, zero empty cells)
       and figure caption BELOW \includegraphics
    8. Figure source, universal editable delivery manifest & Dual-Mode (human|auto) pre-drawing gate
    9. Prompt-triggered closing deliverable (--expect-memo: Memo / Letter / Magazine Article)
       and mandatory Sensitivity Analysis & Strengths/Weaknesses sections
   10. Optional single-source numerical parity check (--results results.json via verify_numeric_consistency)
   11. Anti-AI-ese & De-Chinglish Gate: Tier-1 banned words/phrases, extreme Tier-2 density,
       prose em-dash > 14, and standard method/uncountable misspellings

  TIER 2 (Empirical Reference-Range Reminders -> warnings, exit code 0):
    - Summary Sheet word range (380-600 words), caption length reminder (>22 w single / >30 w multi-panel),
      sparse body pages (45%-58% vertical fill), Tier-2 AI-prone & Chinglish soft caps, em-dashes (9-14),
      overlong prose table cells (>26 w), inconsistent numeric column decimals, uncited bibliography entries,
      and multi-letter italic variable names inside math mode.

Usage:
    python audit_mcm_paper.py <paper.tex> [--pdf <paper.pdf>] [--track A|B|C|D|E|F]
                              [--expect-memo] [--results results.json]
                              [--verified-refs verified_refs.json]
                              [--figure-manifest figure_manifest.json]
                              [--contest-year YYYY] [--docx paper_draft.docx]
"""

import argparse
import hashlib
import json
import os
import re
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from typing import Dict, List, Optional, Set, Tuple

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
try:
    from render_and_audit_figure import audit_svg_font_floor_fast
except Exception:
    audit_svg_font_floor_fast = None
try:
    from sync_results_to_latex import verify_numeric_consistency
except Exception:
    verify_numeric_consistency = None

COMMON_TYPOS = [
    (r"\bMont\s+Carlo\b", "Mont Carlo -> Monte Carlo"),
    (r"\bPerson\s+correlation\b", "Person correlation -> Pearson correlation"),
    (r"\bXGboost\b", "XGboost -> XGBoost"),
    (r"\bRamdom\s+Forest\b", "Ramdom Forest -> Random Forest"),
    (r"\bConlusion\b", "Conlusion -> Conclusion"),
    (r"\bAnalsis\b", "Analsis -> Analysis"),
    (r"\badapation\b", "adapation -> adaptation"),
    (r"\bDouble-Eged\b", "Double-Eged -> Double-Edged"),
    (r"\bdatas\b", "datas -> data (uncountable)"),
    (r"\bmodelings\b", "modelings -> modeling (uncountable)"),
    (r"\binformations\b", "informations -> information (uncountable)"),
    (r"\bevidences\b", "evidences -> evidence (uncountable)"),
]

CONTRACTIONS = re.compile(
    r"\b(don't|doesn't|didn't|won't|can't|isn't|aren't|wasn't|weren't|haven't|hasn't|it's|we're|they're|that's)\b",
    re.I,
)

# All literal AI-ese & Chinglish interception rules live strictly in this script (never listed inside Skill Markdown)
AI_TIER1_WORDS = re.compile(
    r"\b("
    r"delve\w*|underscor\w*|bolster\w*|foster\w*|harness\w*|spearhead\w*|garner\w*|"
    r"unveil\w*|unravel\w*|elucidat\w*|catalyz\w*|elevat(?:e|es|ing)|"
    r"streamlin(?:e|es|ing)|orchestrat\w*|redefin\w*|"
    r"pivotal|paramount|seamless\w*|meticulous\w*|intricate|nuanced|multifaceted|"
    r"holistic|burgeoning|unprecedented|ever-evolving|groundbreaking|cutting-edge|"
    r"transformative|profound\w*|remarkable|remarkably|formidable|indispensable|"
    r"tapestry|cornerstone|linchpin|myriad|plethora|endeavor\w*|testament|hallmark|"
    r"empower\w*|vibrant|showcase\w*|flywheel|north\s+star|"
    r"game-?changer|mind-?blowing|jaw-?dropping|supercharge|unleash|silver\s+bullet|magic\s+wand"
    r")\b",
    re.I,
)
AI_TIER1_PHRASES = re.compile(
    r"\b("
    r"in\s+today'?s|in\s+the\s+realm\s+of|it\s+is\s+worth\s+noting|paving\s+the\s+way|"
    r"thereby\s+ensuring|highlighting\s+the\s+importance|serving\s+as\s+a\s+testament|"
    r"not\s+merely|"
    r"with\s+the\s+(?:rapid\s+)?development\s+of|"
    r"in\s+recent\s+years,?\s+with\s+the|"
    r"plays?\s+an?\s+(?:increasingly\s+)?(?:pivotal|vital|crucial|important|key|significant|indispensable)\s+role|"
    r"as\s+we\s+all\s+know|as\s+is\s+(?:well\s+)?known\s+to\s+all|it\s+is\s+(?:well|universally|widely)\s+(?:known|acknowledged)\s+that|"
    r"needless\s+to\s+say|it\s+goes\s+without\s+saying|"
    r"it\s+is\s+(?:important|crucial|essential|imperative)\s+to\s+note\s+that|"
    r"has\s+(?:attracted|drawn)\s+widespread\s+attention|"
    r"in\s+summary,\s+our\s+model\s+is\s+(?:very\s+)?(?:effective|excellent|accurate|reliable)|"
    r"our\s+model\s+is\s+very\s+(?:effective|excellent|accurate|reliable)|"
    r"shows?\s+(?:the\s+)?strong\s+robustness\s+of\s+our\s+model|"
    r"let\s+us\s+(?:delve|explore|embark)|unlock(?:s|ing)?\s+the\s+(?:full\s+)?potential|"
    r"more\s+and\s+more"
    r")\b",
    re.I,
)
CHINGLISH_SOFT_PHRASES = re.compile(
    r"\b("
    r"was\s+put\s+forward|put\s+forward\s+a|in\s+a\s+word|all\s+in\s+all|to\s+sum\s+up|"
    r"a\s+lot\s+of|lots\s+of|obviously|undoubtedly"
    r")\b",
    re.I,
)
AI_TIER2_CAPS = [
    ("robust/robustness", re.compile(r"\brobust\w*\b", re.I), 3, 6),
    ("crucial/vital", re.compile(r"\b(?:crucial|vital)\b", re.I), 2, 5),
    ("comprehensive", re.compile(r"\bcomprehensive\b", re.I), 2, 5),
    ("leverage/utilize", re.compile(r"(?<!-)\b(?:leverag\w*|utiliz(?:e|es|ed|ing))\b", re.I), 2, 5),
    ("notably/importantly", re.compile(r"\b(?:notably|importantly|intriguingly)\b", re.I), 2, 5),
    ("interplay/synergy/paradigm/encompass", re.compile(r"\b(?:interplay|synerg\w*|paradigm|encompass\w*)\b", re.I), 2, 5),
]
PROSE_CRAFT_CHECKS = [
    ("false contrast ('not just/merely ... but')", re.compile(r"\bnot\s+(?:just|merely|simply)\b[^.\n]{1,65}\bbut\s+(?:also\s+|rather\s+)?", re.I), 1, 4),
    ("trailing empty -ing participial fluff", re.compile(r",\s+(?:highlighting|ensuring|underscoring|demonstrating|reflecting|showcasing|fostering|enabling|facilitating|paving)\s+(?:the|its|their|a|how|that)\b", re.I), 3, 8),
    ("stiff copula wrapper ('serves as / stands as / boasts')", re.compile(r"\b(?:serves?\s+as\s+a|stands?\s+as\s+a|boasts?\s+a)\b", re.I), 2, 6),
    ("De-Chinglish nominalization wrapper ('conduct an analysis of')", re.compile(r"\b(?:conduct|perform|carry\s+out|make)\s+an?\s+(?:comprehensive\s+|detailed\s+|thorough\s+|in-depth\s+)?(?:analysis|study|investigation|evaluation|calculation|comparison|discussion)\s+(?:of|on)\b", re.I), 2, None),
    ("wordy purpose frame ('in order to' -> 'to')", re.compile(r"\bin\s+order\s+to\b", re.I), 3, None),
    ("abstract metaphor buzzword ('scaffolding/nexus/ratchet')", re.compile(r"\b(?:scaffolding|nexus|ratchet)\b", re.I), 0, 2),
    ("mechanical additive opener ('Additionally,/Moreover,/Furthermore,')", re.compile(r"(?:^|[.!?]\s+)(?:Additionally|Moreover|Furthermore),"), 5, 10),
    ("uncited vague attribution ('experts believe / studies have shown')", re.compile(r"\b(?:experts?\s+(?:believe|agree|suggest)|studies\s+have\s+shown|researchers?\s+(?:generally\s+)?agree|many\s+scholars?\s+(?:point\s+out|argue))\b(?!\s*\\cite)", re.I), 0, None),
    ("bold-label self-restatement ('\\textbf{Word:} Word ...')", re.compile(r"\\textbf\{([A-Za-z]{4,20}):?\}\s*:?\s*\1\b", re.I), 0, None),
    ("rebuttal/marketing tic ('Candidly,/quantitative guardrail/decision-ready/metaphorical unlock')", re.compile(r"(?:\bCandidly,|\bquantitative\s+guardrails?\b|\bdecision-ready\b|\bphantom\s+(?:savings?|concrete\s+savings?)\b|\bunlock(?:s|ed|ing)?\s+(?:new|full|strong|significant|substantial|hidden|massive|unprecedented|super-additive|synerg\w*|value|growth|potential|efficiency|gains?|benefits?|savings?|opportunities|\+\d))", re.I), 1, 3),
]

FORBIDDEN_STANDALONE_SECTIONS = re.compile(
    r"\\section\*?\{\s*(?:Future\s+Work|Ethics|Ethical\s+Considerations?|Executive\s+Summary|Methodology\s+Overview)\s*\}",
    re.I,
)

# Flattened chemical/unit/stat subscripts or superscripts outside LaTeX math
FLATTENED_SUBSUP = re.compile(
    r"(?<![\\A-Za-z0-9_])(?:m2|km2|cm2|mm2|m3|km3|CO2|NO2|SO2|H2O|R2\s*=|chi2)(?![A-Za-z0-9_])"
)

# Hard-error meta-pipeline / self-auditing leakage forbidden anywhere in judge-facing text (excluding bibliography)
META_PIPELINE_LEAK_RE = re.compile(
    r"(?:"
    r"\bexclude(?:d|s|ing)?\s+(?:all\s+)?post-(?:19|20)\d\d\s+(?:publications?|papers?|sources?|reports?|literature|data)\b|"
    r"\bpublication\s+year\s*\$?\s*(?:<=|\\le|\\leq|\u2264)\s*(?:19|20)\d\d\s*\$?|"
    r"\bStage(?:~|\s+)[1-7]\s+(?:Monte\s+Carlo|solver|pipeline|artifact|audit|verification|sensitivity)\b|"
    r"\bverbatim\s+inside\s+our\s+solver\b|"
    r"\binterior\s+identifiability\s+audit\b|"
    r"\bzero\s+dead[- ]code\b|"
    r"\bdead[- ]code\s+parameters?\b|"
    r"\borphaned\s+equations?\b|"
    r"\bzero\s+unused\s+terms\b|"
    r"\bexecutable\s+solver\s+dependencies\s+verbatim\b|"
    r"\bartificial\s+100\\?%\s+invariance\b|"
    r"\bProvenance\s+Hygiene\b|"
    r"(?:\d+\.\d+(?:\\?%)?|\d+\\?%)\s*\[\s*\d+(?:\.\d+)?(?:\\?%)?\s*\]"
    r")",
    re.I,
)

# Internal workflow artifact filenames & pipeline-stage jargon forbidden in judge-facing prose/AI reports
INTERNAL_PIPELINE_JARGON_RE = re.compile(
    r"(?:"
    r"\bresults\.json\b|"
    r"\bresults\\?_macros\.tex\b|"
    r"\bverified\\?_refs\.json\b|"
    r"\bfigure\\?_manifest\.json\b|"
    r"\baudit\\?_mcm\\?_paper\.py\b|"
    r"\bscifigure\\?_bridge\.py\b|"
    r"\bvalidate\\?_stage\\?_artifacts\.py\b|"
    r"\bsync\\?_results\\?_to\\?_latex\.py\b|"
    r"\bcode/[A-Za-z0-9_.-]+\.py\b|"
    r"\b(?:identified|documented|verified|grounded|computed|produced)\s+in\s+Stage(?:~|\s+)[1-6]\b|"
    r"\bAudit\s+Link\s*:|"
    r"\bzero\s+dead\s+code\b|"
    r"\bAnti-Leakage\s+Hygiene\b|"
    r"\bisolated\s+(?:execution\s+)?(?:runtime|workspace)\b|"
    r"\bfour-site\s+consistency\b"
    r")",
    re.I,
)

# Standard math commands & dummy indices never flagged as missing from Notations Table
MATH_COMMANDS_IGNORE = {
    "frac", "dfrac", "tfrac", "sum", "prod", "int", "iint", "oint", "lim", "log", "ln", "exp",
    "sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh",
    "max", "min", "arg", "argmax", "argmin", "sup", "inf", "det", "tr", "diag", "sgn", "sign",
    "sqrt", "left", "right", "big", "Big", "bigg", "Bigg", "cdot", "cdots", "ldots", "dots", "times",
    "div", "pm", "mp", "le", "leq", "ge", "geq", "ne", "neq", "approx", "equiv", "sim", "propto",
    "in", "notin", "subset", "subseteq", "cup", "cap", "forall", "exists", "to", "rightarrow",
    "leftarrow", "Rightarrow", "Leftrightarrow", "iff", "partial", "nabla", "infty", "emptyset",
    "text", "mathrm", "mathbf", "boldsymbol", "bm", "mathcal", "mathbb", "mathit", "operatorname",
    "hat", "bar", "tilde", "vec", "overline", "underline", "dot", "ddot", "quad", "qquad",
    "label", "eqref", "ref", "notag", "nonumber", "begin", "end", "aligned", "cases", "pmatrix",
    "bmatrix", "vmatrix", "array", "displaystyle", "textstyle", "scriptstyle", "mbox", "hbox",
    "mid", "vert", "Vert", "langle", "rangle", "lfloor", "rfloor", "lceil", "rceil", "circ",
    "prime", "ast", "star", "oplus", "otimes", "setminus", "land", "lor", "neg", "implies",
    "Pr", "mathbb", "Var", "Cov", "Corr", "RMSE", "MAE", "MAPE", "MSE", "BIC", "AIC",
}
DUMMY_SINGLE_LETTERS = set("ijkmnq")
GREEK_SYMBOLS = {
    "alpha", "beta", "gamma", "delta", "epsilon", "varepsilon", "zeta", "eta", "theta", "vartheta",
    "iota", "kappa", "lambda", "mu", "nu", "xi", "pi", "rho", "varrho", "sigma", "tau", "upsilon",
    "phi", "varphi", "chi", "psi", "omega", "Gamma", "Delta", "Theta", "Lambda", "Xi", "Pi",
    "Sigma", "Upsilon", "Phi", "Psi", "Omega",
}


def strip_comments(tex: str) -> str:
    return re.sub(r"(?<!\\)%.*$", "", tex, flags=re.M)


def _extract_base_tokens_from_math(math_str: str) -> List[str]:
    """Extract normalized governing mathematical base symbols from a LaTeX math snippet."""
    # Strip equation labels first so \label{eq:j_safe} never leaks phantom symbols
    cleaned = re.sub(r"\\label\{[^}]*\}", " ", math_str)
    # Remove text/operator wrappers whose interiors are prose words, not variable symbols
    cleaned = re.sub(r"\\(?:text|mathrm|operatorname|mbox)\{[^}]*\}", " ", cleaned)
    # Strip style wrappers while preserving the wrapped symbol (\mathbf{W} -> W, \hat{\beta} -> \beta)
    cleaned = re.sub(r"\\(?:mathbf|bm|boldsymbol|mathcal|mathbb|hat|bar|tilde|vec|overline|dot|ddot)\{([^{}]+)\}", r" \1 ", cleaned)
    tokens: List[str] = []
    # Greek macros
    for g in re.findall(r"\\([A-Za-z]+)", cleaned):
        if g in GREEK_SYMBOLS:
            tokens.append("\\" + g)
    # Remove remaining LaTeX macros before scanning Latin letters
    no_cmd = re.sub(r"\\[A-Za-z]+", " ", cleaned)
    # Remove subscript/superscript interiors so we inspect the base variable symbol
    base_only = re.sub(r"[_^](?:\{[^{}]*\}|[A-Za-z0-9])", " ", no_cmd)
    for tok in re.findall(r"\b([A-Za-z])\b", base_only):
        tokens.append(tok)
    return tokens


def _split_top_level_commas(s: str) -> List[str]:
    """Split a math string on commas outside {...} braces so multi-index symbols like z_{k,h} stay intact."""
    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    for idx, ch in enumerate(s):
        if ch == "{" and (idx == 0 or s[idx - 1] != "\\"):
            depth += 1
            buf.append(ch)
        elif ch == "}" and (idx == 0 or s[idx - 1] != "\\"):
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def _audit_notations_and_symbols(tex: str) -> Tuple[List[str], List[str]]:
    """Bidirectional consistency check between Notations table and body equations."""
    errors: List[str] = []
    warnings: List[str] = []

    # Locate Notations table block
    notat_blk = None
    notat_span = None
    for tm in re.finditer(r"\\begin\{table\}.*?\\end\{table\}", tex, flags=re.S):
        blk = tm.group(0)
        if re.search(r"(?i)(?:tab:notat|notations?|symbol\s*\}\s*&\s*\\textbf\{(?:definition|meaning|description))", blk):
            notat_blk = blk
            notat_span = tm.span()
            break

    if notat_blk is None:
        warnings.append("Could not isolate Notations table for bidirectional symbol verification")
        return errors, warnings

    # Parse first column of Notations table rows
    tbody = re.search(r"\\midrule(.*?)\\bottomrule", notat_blk, flags=re.S)
    if not tbody:
        return errors, warnings

    declared_raw: List[str] = []
    declared_bases: Set[str] = set()
    bare_declared: Set[str] = set()
    sub_declared: Set[str] = set()
    dup_seen: Set[str] = set()
    dups: List[str] = []

    for row in tbody.group(1).split("\\\\"):
        r = re.sub(r"\\(?:midrule|hline)\b", " ", row)
        r = re.sub(r"\\cmidrule(?:\([^)]*\))?\{[^}]*\}", " ", r)
        r = re.sub(r"\\addlinespace(?:\[[^\]]*\])?", " ", r).strip()
        if not r or "&" not in r or "\\multicolumn" in r:
            continue
        first_cell = r.split("&")[0].strip()
        # Extract each math span in the first column
        math_spans = re.findall(r"(?<!\\)\$([^$]+)(?<!\\)\$", first_cell)
        if not math_spans:
            continue
        cell_key = re.sub(r"\s+", "", "".join(math_spans))
        if cell_key in dup_seen:
            dups.append(cell_key)
        dup_seen.add(cell_key)
        for ms in math_spans:
            # Handle comma-separated symbol lists like "$x, y$" without splitting inside "$z_{k,h}$"
            for part in _split_top_level_commas(ms):
                p_clean = part.strip()
                toks = _extract_base_tokens_from_math(p_clean)
                if toks:
                    declared_raw.append(p_clean)
                    declared_bases.add(toks[0])
                    if "_" in p_clean:
                        sub_declared.add(toks[0])
                    elif re.match(r"^[A-Za-z]$", toks[0]):
                        bare_declared.add(toks[0])

    if dups:
        errors.append(f"Duplicate symbol definition(s) inside Notations table: {dups[:5]}")

    # Build body math corpus excluding Notations table and Bibliography
    body_tex = tex[:notat_span[0]] + "\n" + tex[notat_span[1]:]
    body_tex = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", "", body_tex, flags=re.S)
    # Neutralize escaped currency signs (\$10,000) so prose between two \$ never turns into inline math
    body_tex_no_esc_dollar = re.sub(r"(?<!\\)((?:\\\\)*)\\\$", r"\1 ", body_tex)

    # All math spans (inline + display) for checking declared -> used
    all_math_blocks = (
        re.findall(r"\$\$(.*?)\$\$", body_tex, flags=re.S)
        + re.findall(r"\\\[(.*?)\\\]", body_tex, flags=re.S)
        + re.findall(r"\\begin\{(?:equation|align|gather|multline)\*?\}(.*?)\\end\{(?:equation|align|gather|multline)\*?\}", body_tex, flags=re.S)
        + re.findall(r"(?<!\\)(?<!\$)\$(?!\$)([^$\n]+?)(?<!\\)(?<!\$)\$(?!\$)", body_tex_no_esc_dollar)
    )
    used_all_bases: Set[str] = set()
    for mb in all_math_blocks:
        used_all_bases.update(_extract_base_tokens_from_math(mb))

    unused = sorted(sym for sym in declared_bases if sym not in used_all_bases)
    if unused:
        errors.append(f"Notations table defines unused symbol(s) never appearing in body math: {unused[:8]}")

    # Display equations only: single equation/aligned blocks count as 1 equation; only top-level align/gather split per line
    single_disp_blocks = (
        re.findall(r"\$\$(.*?)\$\$", body_tex, flags=re.S)
        + re.findall(r"\\\[(.*?)\\\]", body_tex, flags=re.S)
        + re.findall(r"\\begin\{(?:equation|multline)\*?\}(.*?)\\end\{(?:equation|multline)\*?\}", body_tex, flags=re.S)
    )
    multi_disp_blocks = re.findall(
        r"\\begin\{(?:align|gather)\*?\}(.*?)\\end\{(?:align|gather)\*?\}", body_tex, flags=re.S
    )
    disp_blocks: List[str] = list(single_disp_blocks)
    for db in multi_disp_blocks:
        # Split standalone multi-equation align/gather blocks without splitting inside nested environments
        if re.search(r"\\begin\{(?:cases|bmatrix|pmatrix|vmatrix|aligned|split|array)\}", db):
            disp_blocks.append(db)
        else:
            parts = [p.strip() for p in re.split(r"\\\\(?:\[[^\]]*\])?", db) if p.strip()]
            disp_blocks.extend(parts if parts else [db])

    disp_counter: Counter = Counter()
    sub_param_counter: Counter = Counter()
    for db in disp_blocks:
        # Count distinct equation appearances (not repeats inside one line)
        eq_syms = set(_extract_base_tokens_from_math(db))
        for s in eq_syms:
            disp_counter[s] += 1
        # Track subscripted single-letter parameter families (e.g. m_R, k_H) after stripping \label{...}
        cleaned_db = re.sub(r"\\label\{[^}]*\}", " ", db)
        cleaned_db = re.sub(r"\\(?:text|mathrm|operatorname|mbox)\{[^}]*\}", " ", cleaned_db)
        for ch in set(re.findall(r"(?<![A-Za-z\\])([a-z])_(?:\{[^{}]+\}|[A-Za-z0-9])", cleaned_db)):
            sub_param_counter[ch] += 1

    missing_high_freq = []
    for sym, cnt in disp_counter.most_common():
        if cnt < 3:
            continue
        if sym in declared_bases:
            continue
        # Exempt bare loop/coordinate dummies ONLY when not used as a subscripted physical parameter family
        if len(sym) == 1 and sym in DUMMY_SINGLE_LETTERS and sub_param_counter.get(sym, 0) < 3:
            continue
        if sym in ("\\pi", "O", "I"):
            continue
        missing_high_freq.append(f"{sym}({cnt} eqs)")

    if missing_high_freq:
        errors.append(
            f"High-frequency display-equation symbol(s) missing from Notations table: {missing_high_freq[:8]}"
        )

    # Check declared bare scalar symbol colliding with undeclared multi-letter text subscript (e.g. 'a' vs 'a_{\mathrm{acc}}')
    sub_coll_re = re.compile(r"(?<![A-Za-z\\])([A-Za-z])_\{?\\(?:mathrm|text)\{([A-Za-z]{2,12})\}\}?")
    sub_collisions = set()
    skip_subs = {"max", "min", "opt", "tot", "total", "init", "end", "avg", "mean", "obs", "pred", "ref", "base", "new", "old", "tr", "val", "test"}
    for db in disp_blocks:
        db_no_lbl = re.sub(r"\\label\{[^}]*\}", " ", db)
        for base_ch, sub_word in sub_coll_re.findall(db_no_lbl):
            if base_ch in bare_declared and base_ch not in sub_declared and sub_word.lower() not in skip_subs:
                sub_collisions.add(f"{base_ch}_{{\\mathrm{{{sub_word}}}}}")
    if sub_collisions:
        errors.append(
            f"Symbol subscript collision on bare-declared Table 1 base symbol(s) (declare distinct symbol): {sorted(sub_collisions)[:6]}"
        )

    # Multi-letter italic variable check inside math spans (strip \label{...} first so \label{eq:demand} never triggers)
    multi_var_re = re.compile(
        r"(?<!\\)\b(cost|profit|speed|demand|supply|price|score|error|loss|weight|volume|height|depth|length)\b"
    )
    bad_mv = set()
    for mb in all_math_blocks:
        stripped = re.sub(r"\\label\{[^}]*\}", " ", mb)
        stripped = re.sub(r"\\(?:text|mathrm|operatorname|mbox)\{[^}]*\}", " ", stripped)
        for m in multi_var_re.findall(stripped):
            bad_mv.add(m)
    if bad_mv:
        warnings.append(f"Multi-letter italic word(s) inside math mode (wrap in \\mathrm or use compact symbol): {sorted(bad_mv)[:6]}")

    return errors, warnings


YEAR_4DIGIT_RE = re.compile(r"\b(19\d{2}|2[01]\d{2})\b")
DOCX_BLUE_XML_RE = re.compile(
    r'(?:w:val|w:color|w:fill|color)="#?(1B365D|1D3557|2B579A|4472C4|2F5496|0563C1)"',
    re.I,
)
DOCX_TEX_ACCENT_LEAK_RE = re.compile(
    r"""\\(?:"|'|\^|~|`|c\{|v\{|r\{|=)[A-Za-z{]|\\(?:aa|AA|o|O|ae|AE|oe|OE|ss)(?![A-Za-z])"""
)
DOCX_VALID_CURRENCY_RE = re.compile(
    r"(?:\(\$\)|\b(?:US|CA|AU|HK|NZ)\$|\$(?:\d[\d,.]*|(?:M|B|K|k|bn|mn|USD)(?![a-z])|/))"
)
PROHIBITED_REF_ORIGIN_RE = re.compile(r"(?:synthetic|wireframe|fallback)", re.I)


def _detect_document_year(tex: str) -> Optional[int]:
    """Auto-detect numeric contest/memo 4-digit year from \\ContestYear or memo Date:."""
    years: List[int] = []
    for m in re.finditer(r"\\(?:re)?newcommand\{\\ContestYear\}\{([^}]*)\}", tex):
        ym = YEAR_4DIGIT_RE.search(m.group(1))
        if ym:
            years.append(int(ym.group(1)))
    memo_blocks = (
        re.findall(r"\\begin\{mcmmemo\}\{[^}]*\}(.*?)\\end\{mcmmemo\}", tex, flags=re.S)
        + re.findall(r"\\begin\{memo\}(?:\[[^\]]*\])?(.*?)\\end\{memo\}", tex, flags=re.S)
    )
    for mb in memo_blocks:
        for dm in re.finditer(r"(?:\\textbf\{)?Date\s*:?\}?\s*:?\s*([^\n\\]{1,40})", mb, flags=re.I):
            ym = YEAR_4DIGIT_RE.search(dm.group(1))
            if ym:
                years.append(int(ym.group(1)))
    plausible = [y for y in years if 1900 <= y <= 2100]
    return min(plausible) if plausible else None


def _extract_bibitem_years(tex: str) -> Dict[str, int]:
    """Extract publication year per \\bibitem{key} outside URLs, DOIs, and quoted titles."""
    out: Dict[str, int] = {}
    for bblk in re.findall(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", tex, flags=re.S):
        matches = list(re.finditer(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}", bblk))
        for idx, m in enumerate(matches):
            ckey = m.group(1).strip()
            start = m.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(bblk)
            entry_txt = bblk[start:end]
            # Strip URLs, DOIs, quoted titles, and page/volume ranges so titles mentioning future years never false-trigger
            cleaned = re.sub(r"\\(?:url|href)\{[^}]*\}", " ", entry_txt)
            cleaned = re.sub(r"https?://\S+", " ", cleaned)
            cleaned = re.sub(r"\b10\.\d{4,9}/\S+", " ", cleaned)
            cleaned = re.sub(r"``.*?''", " ", cleaned, flags=re.S)
            cleaned = re.sub(r'"[^"]*"', " ", cleaned)
            cleaned = re.sub(r"\bpp\.?~?\s*\d+(?:--|-)\d+", " ", cleaned, flags=re.I)
            cleaned = re.sub(r"\b(?:vol|no)\.?~?\s*\d+", " ", cleaned, flags=re.I)
            # Prefer trailing publication year or parenthesized APA year, else last remaining 4-digit year
            tail_m = re.search(r",\s*(19\d{2}|2[01]\d{2})\s*\.?\s*(?:\\end\{thebibliography\})?\s*$", cleaned)
            if tail_m:
                out[ckey] = int(tail_m.group(1))
                continue
            paren_m = re.search(r"\((19\d{2}|2[01]\d{2})\)", cleaned)
            if paren_m:
                out[ckey] = int(paren_m.group(1))
                continue
            all_y = YEAR_4DIGIT_RE.findall(cleaned)
            if all_y:
                out[ckey] = int(all_y[-1])
    return out


def _is_fake_wireframe_svg(raw_svg: str) -> bool:
    """Detect self-generated synthetic wireframe SVG stubs in drafts/refs/."""
    low = raw_svg.lower()
    if "data-fig-stem=" in low or "data-sig=" in low:
        return True
    if "mcm wireframe" in low or "embedded_canonical_fallback" in low:
        return True
    if "module 1" in low and "module 2" in low:
        return True
    return False


def _load_ref_provenance_index(refs_root: str) -> Tuple[Optional[Set[str]], List[str], List[str]]:
    """Inspect drafts/refs/ref_provenance.json; return (verified_paths_or_none, errors, warnings)."""
    prov_path = os.path.join(refs_root, "ref_provenance.json")
    errors: List[str] = []
    warnings: List[str] = []
    if not os.path.isfile(prov_path):
        warnings.append(
            "drafts/refs/ref_provenance.json absent (log external or SciFigureStudio catalog provenance for schematic references)"
        )
        return None, errors, warnings

    try:
        pdata = json.load(open(prov_path, encoding="utf-8"))
    except Exception as exc:
        errors.append(f"Corrupt drafts/refs/ref_provenance.json: {exc}")
        return set(), errors, warnings

    verified_ids: Set[str] = set()

    def _inspect_item(item: dict, fallback_id: str) -> None:
        item_id = str(item.get("file") or item.get("path") or item.get("filename") or item.get("stem") or fallback_id)
        origin = str(item.get("source_origin") or item.get("origin") or item.get("source") or "").strip()
        if origin and PROHIBITED_REF_ORIGIN_RE.search(origin):
            errors.append(
                f"drafts/refs/ref_provenance.json records prohibited synthetic/wireframe/fallback origin '{origin}' for '{item_id}'"
            )
        elif origin:
            verified_ids.add(os.path.basename(item_id).lower())
            verified_ids.add(item_id.replace("\\", "/").lower())

    if isinstance(pdata, list):
        for idx, it in enumerate(pdata):
            if isinstance(it, dict):
                _inspect_item(it, f"item[{idx}]")
    elif isinstance(pdata, dict):
        handled_list = False
        for list_k in ("references", "items", "files", "figures", "entries"):
            if isinstance(pdata.get(list_k), list):
                handled_list = True
                for idx, it in enumerate(pdata[list_k]):
                    if isinstance(it, dict):
                        _inspect_item(it, f"{list_k}[{idx}]")
        if not handled_list:
            for k, v in pdata.items():
                if isinstance(v, dict):
                    _inspect_item(v, str(k))
                elif isinstance(v, list):
                    for idx, it in enumerate(v):
                        if isinstance(it, dict):
                            _inspect_item(it, f"{k}[{idx}]")

    return verified_ids, errors, warnings


def _tex_has_display_equations(tex: str) -> bool:
    return bool(
        re.search(
            r"\\begin\{(?:equation|align|gather|multline)\*?\}|\\\[|\$\$",
            tex,
        )
    )


def audit_docx_draft(docx_path: str, expect_display_eqs: bool = True) -> Tuple[List[str], List[str], dict]:
    """Audit exported Word (.docx) draft for native OMML equations, pure-black XML, and unexpanded \\Res macros."""
    errors: List[str] = []
    warnings: List[str] = []
    if not os.path.isfile(docx_path):
        return [f"Word draft not found: {docx_path}"], warnings, {"docx_path": docx_path}

    try:
        with zipfile.ZipFile(docx_path, "r") as zf:
            names = set(zf.namelist())
            if "word/document.xml" not in names:
                return [f"Corrupt Word draft '{docx_path}': missing word/document.xml"], warnings, {"docx_path": docx_path}
            doc_xml = zf.read("word/document.xml").decode("utf-8", errors="ignore")
            styles_xml = zf.read("word/styles.xml").decode("utf-8", errors="ignore") if "word/styles.xml" in names else ""
    except Exception as exc:
        return [f"Failed reading Word draft '{docx_path}': {exc}"], warnings, {"docx_path": docx_path}

    omath_para_count = len(re.findall(r"<m:oMathPara\b", doc_xml))
    omath_count = len(re.findall(r"<m:oMath\b", doc_xml))
    if expect_display_eqs and omath_para_count == 0:
        errors.append(
            "Word draft contains zero native OMML display equations (<m:oMathPara>=0); equations degraded to plain text"
        )

    blue_hits = sorted(set(m.upper() for m in DOCX_BLUE_XML_RE.findall(doc_xml + "\n" + styles_xml)))
    if blue_hits:
        errors.append(
            f"Word draft contains prohibited blue XML color(s) (violates classic pure-black typography): {blue_hits[:6]}"
        )

    res_leaks = sorted(set(re.findall(r"\\Res[A-Za-z]+", doc_xml)))
    if res_leaks:
        errors.append(
            f"Word draft contains unexpanded LaTeX result macro(s): {res_leaks[:6]}"
        )

    # Parse paragraph <w:t> runs (excluding OMML <m:t>) for title/heading color leaks, TeX accent leaks, and stray '$'
    black_prefix_hits: List[str] = []
    tex_accent_hits: List[str] = []
    stray_dollar_hits: List[str] = []
    try:
        root_el = ET.fromstring(doc_xml.encode("utf-8"))
        w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        m_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"

        def _collect_wt_non_math(node: ET.Element, buf: List[str]) -> None:
            if node.tag.startswith(m_ns):
                return
            if node.tag == f"{w_ns}t" and node.text:
                buf.append(node.text)
            for child in node:
                _collect_wt_non_math(child, buf)

        for p_el in root_el.iter(f"{w_ns}p"):
            parts: List[str] = []
            _collect_wt_non_math(p_el, parts)
            p_txt = "".join(parts).strip()
            if not p_txt:
                continue
            if re.match(r"^black\s+[A-Z]", p_txt):
                black_prefix_hits.append(p_txt[:60])
            for am in DOCX_TEX_ACCENT_LEAK_RE.finditer(p_txt):
                tex_accent_hits.append(am.group(0))
            if "$" in p_txt:
                cleaned_cur = DOCX_VALID_CURRENCY_RE.sub("", p_txt)
                if "$" in cleaned_cur:
                    stray_dollar_hits.append(p_txt[:70])
    except Exception:
        pass

    if black_prefix_hits:
        errors.append(
            f"Word draft leaks raw '\\color{{black}}' prefix ('black ...') in title/heading paragraph(s): {black_prefix_hits[:3]}"
        )
    if tex_accent_hits:
        errors.append(
            f"Word draft leaks raw LaTeX text accent escape(s) in <w:t>: {sorted(set(tex_accent_hits))[:6]}"
        )
    if stray_dollar_hits:
        errors.append(
            f"Word draft contains unbalanced/stray math '$' character(s) outside currency: {stray_dollar_hits[:4]}"
        )

    stats = {
        "docx_path": docx_path,
        "omath_para_count": omath_para_count,
        "omath_count": omath_count,
        "blue_color_count": len(blue_hits),
        "unexpanded_res_count": len(res_leaks),
        "black_prefix_count": len(black_prefix_hits),
        "tex_accent_leak_count": len(tex_accent_hits),
        "stray_dollar_count": len(stray_dollar_hits),
    }
    return errors, warnings, stats


def _audit_manifests(
    tex: str,
    tex_path: str,
    bib_keys: Set[str],
    verified_refs_path: Optional[str],
    figure_manifest_path: Optional[str],
    doc_year: Optional[int] = None,
    reported_anachronism_keys: Optional[Set[str]] = None,
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    paper_dir = os.path.dirname(os.path.abspath(tex_path))

    # Auto-discover manifests next to paper.tex if not explicitly passed; BOTH are mandatory by default!
    if verified_refs_path is None:
        auto_vr = os.path.join(paper_dir, "verified_refs.json")
        if os.path.exists(auto_vr):
            verified_refs_path = auto_vr
    if figure_manifest_path is None:
        auto_fm = os.path.join(paper_dir, "figure_manifest.json")
        if os.path.exists(auto_fm):
            figure_manifest_path = auto_fm

    # 1. Verified references manifest check (mandatory by default; zero silent skip)
    if not verified_refs_path:
        errors.append("Mandatory verified_refs.json manifest missing (place next to paper.tex or pass --verified-refs)")
    elif not os.path.exists(verified_refs_path):
        errors.append(f"Verified references manifest not found: {verified_refs_path}")
    else:
        vdata = json.load(open(verified_refs_path, encoding="utf-8"))
        allowed_keys: Set[str] = set()
        ref_years_manifest: Dict[str, int] = {}
        if isinstance(vdata, dict):
            ref_list = None
            if "references" in vdata and isinstance(vdata["references"], list):
                ref_list = vdata["references"]
            elif "refs" in vdata and isinstance(vdata["refs"], list):
                ref_list = vdata["refs"]
            if ref_list is not None:
                for item in ref_list:
                    if isinstance(item, dict):
                        k_val = item.get("cite_key") or item.get("key")
                        if k_val:
                            ks = str(k_val)
                            allowed_keys.add(ks)
                            yr_raw = item.get("year")
                            if isinstance(yr_raw, int) and not isinstance(yr_raw, bool):
                                ref_years_manifest[ks] = yr_raw
                            elif isinstance(yr_raw, str) and re.fullmatch(r"\d{4}", yr_raw.strip()):
                                ref_years_manifest[ks] = int(yr_raw.strip())
                    elif isinstance(item, str):
                        allowed_keys.add(item)
            else:
                allowed_keys.update(str(k) for k in vdata.keys())
        elif isinstance(vdata, list):
            for item in vdata:
                if isinstance(item, dict):
                    k_val = item.get("cite_key") or item.get("key")
                    if k_val:
                        ks = str(k_val)
                        allowed_keys.add(ks)
                        yr_raw = item.get("year")
                        if isinstance(yr_raw, int) and not isinstance(yr_raw, bool):
                            ref_years_manifest[ks] = yr_raw
                        elif isinstance(yr_raw, str) and re.fullmatch(r"\d{4}", yr_raw.strip()):
                            ref_years_manifest[ks] = int(yr_raw.strip())
                elif isinstance(item, str):
                    allowed_keys.add(item)
        unverified = sorted(k for k in bib_keys if k not in allowed_keys)
        if unverified:
            errors.append(f"Unverified/unlisted bibliography key(s) absent from verified_refs.json: {unverified[:6]}")
        if doc_year is not None:
            already = reported_anachronism_keys if reported_anachronism_keys is not None else set()
            for rkey, ryr in sorted(ref_years_manifest.items()):
                if ryr > doc_year and rkey not in already:
                    already.add(rkey)
                    errors.append(
                        f"Temporal anachronism: bibliography entry '{rkey}' ({ryr}) post-dates manuscript/memo date ({doc_year})"
                    )

    # 2. Figure source & universal editable delivery manifest check (mandatory by default; zero silent skip)
    if not figure_manifest_path:
        errors.append("Mandatory figure_manifest.json manifest missing (place next to paper.tex or pass --figure-manifest)")
    elif not os.path.exists(figure_manifest_path):
        errors.append(f"Figure manifest not found: {figure_manifest_path}")
    else:
        fdata = json.load(open(figure_manifest_path, encoding="utf-8"))
        entries = fdata.get("figures", fdata) if isinstance(fdata, dict) else fdata
        by_file: Dict[str, dict] = {}
        for e in entries:
            if isinstance(e, dict) and e.get("file"):
                norm = os.path.basename(e["file"]).lower()
                by_file[norm] = e

        valid_types = {"prompt_original", "real_photo", "real_map", "data_plot", "schematic_svg"}
        # Extract every figure block to check includegraphics + caption attribution
        for fm in re.finditer(r"\\begin\{figure\}.*?\\end\{figure\}", tex, flags=re.S):
            blk = fm.group(0)
            cap_m = re.search(r"\\caption(?:\[[^\]]*\])?\{(.*?)\}\s*(?:\\label|\\end)", blk, flags=re.S)
            cap_txt = cap_m.group(1) if cap_m else ""
            for gm in re.finditer(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", blk):
                img_base = os.path.basename(gm.group(1).strip()).lower()
                if not os.path.splitext(img_base)[1]:
                    img_base += ".png"
                rec = by_file.get(img_base)
                if not rec:
                    errors.append(f"Figure '{img_base}' not registered in figure_manifest.json")
                    continue
                stype = rec.get("source_type", "")
                if stype not in valid_types:
                    errors.append(f"Invalid source_type '{stype}' for '{img_base}' in figure_manifest.json")
                # External media must declare source_citation and cite it in caption
                if stype in ("real_photo", "prompt_original", "real_map"):
                    if not rec.get("source_citation"):
                        errors.append(f"External figure '{img_base}' ({stype}) missing source_citation in manifest")
                    if not re.search(r"(?:\\cite\{|Source:|Basemap:|Imagery:)", cap_txt, flags=re.I):
                        errors.append(f"External figure '{img_base}' ({stype}) caption lacks \\cite{{...}} or source attribution")
                # Universal editable delivery check for ALL self-made figures
                needs_editable = stype in ("schematic_svg", "data_plot", "real_map") or bool(rec.get("annotated"))
                if needs_editable:
                    ed_files = rec.get("editable_files") or []
                    ed_exts = {os.path.splitext(p)[1].lower() for p in ed_files}
                    if ".svg" not in ed_exts or ".pptx" not in ed_exts:
                        errors.append(f"Self-made figure '{img_base}' ({stype}) must provide both .svg and .pptx editable files")
                    if stype == "schematic_svg" and ".drawio" not in ed_exts:
                        errors.append(f"Schematic diagram '{img_base}' missing .drawio editable file")
                    svg_has_arrows = False
                    svg_text_count = 0
                    for ef in ed_files:
                        if ef.lower().endswith(".svg"):
                            p_svg = ef if os.path.isabs(ef) else os.path.join(paper_dir, ef)
                            if os.path.exists(p_svg):
                                raw_svg_ef = open(p_svg, encoding="utf-8", errors="ignore").read()
                                if "marker-end" in raw_svg_ef:
                                    svg_has_arrows = True
                                svg_text_count = len(re.findall(r"<text\b", raw_svg_ef))
                    for ef in ed_files:
                        full_ef = ef if os.path.isabs(ef) else os.path.join(paper_dir, ef)
                        if not os.path.exists(full_ef) or os.path.getsize(full_ef) == 0:
                            errors.append(f"Missing or empty editable file for '{img_base}': {ef}")
                            continue
                        ext_ef = os.path.splitext(full_ef)[1].lower()
                        if ext_ef == ".pptx":
                            try:
                                with zipfile.ZipFile(full_ef, "r") as zf:
                                    slide_names = sorted(n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n))
                                    if not slide_names:
                                        errors.append(f"Corrupt editable PPTX '{ef}' for '{img_base}': zero slides")
                                        continue
                                    s1_xml = zf.read(slide_names[0]).decode("utf-8", errors="ignore")
                                    all_slides_xml = [zf.read(sn).decode("utf-8", errors="ignore") for sn in slide_names]
                                    total_pics = sum(len(re.findall(r"<p:pic\b", sx)) for sx in all_slides_xml)
                                    s1_sps = re.findall(r"<p:sp\b.*?</p:sp>", s1_xml, flags=re.S)
                                    s1_cxns = len(re.findall(r"<p:cxnSp\b", s1_xml))
                                    s1_geom = s1_cxns + sum(1 for sp in s1_sps if 'txBox="1"' not in sp)
                                    t_runs = re.findall(r"<a:t[^>]*>([^<]+)</a:t>", s1_xml)

                                    if not s1_sps or not t_runs:
                                        errors.append(f"Editable PPTX '{ef}' for '{img_base}' contains raster-only slide (zero editable text/shape nodes)")
                                    else:
                                        if stype == "data_plot":
                                            if total_pics > 0:
                                                errors.append(f"Editable data_plot PPTX '{ef}' for '{img_base}' embeds {total_pics} raster <p:pic> image(s) (must be pure native vectors with 0 embedded PNGs)")
                                            if s1_geom < 3 or len(t_runs) < 3:
                                                errors.append(f"Editable data_plot PPTX '{ef}' for '{img_base}' lacks native plot vector geometry/text (geom={s1_geom}, text_runs={len(t_runs)})")
                                        elif stype == "schematic_svg":
                                            if total_pics > 0:
                                                errors.append(f"Editable schematic PPTX '{ef}' for '{img_base}' embeds raster <p:pic> image(s) instead of pure native shapes")
                                            if svg_has_arrows and s1_cxns == 0:
                                                errors.append(f"Editable schematic PPTX '{ef}' for '{img_base}' omits all connector arrows (<p:cxnSp>=0)")
                                            if svg_text_count >= 12 and len(t_runs) < int(0.68 * svg_text_count):
                                                errors.append(f"Editable schematic PPTX '{ef}' for '{img_base}' drops core SVG text ({len(t_runs)} runs vs {svg_text_count} SVG texts)")
                                        elif stype in ("real_map", "real_photo"):
                                            if total_pics > 1:
                                                errors.append(f"Editable {stype} PPTX '{ef}' for '{img_base}' embeds {total_pics} raster images (>1 allowed basemap/photo layer)")
                                            if (len(s1_sps) + s1_cxns) < 6 or len(t_runs) < 4:
                                                errors.append(f"Editable {stype} PPTX '{ef}' for '{img_base}' resembles a pasted PNG + title box (shapes={len(s1_sps)+s1_cxns}, text_runs={len(t_runs)}; need >=6 native overlays)")

                                        garbled = [t for t in t_runs if re.search(r"(?:^| )[A-Za-z] [A-Za-z] [A-Za-z] [A-Za-z](?: |$)", t)]
                                        if garbled:
                                            errors.append(f"Editable PPTX '{ef}' for '{img_base}' has character-spaced garbled math text: {garbled[:2]}")
                                        raw_tex = [t for t in t_runs if re.search(r"\\[A-Za-z]{2,}", t)]
                                        if raw_tex:
                                            errors.append(f"Editable PPTX '{ef}' for '{img_base}' leaks raw LaTeX command(s): {raw_tex[:2]}")
                                        raw_ascii = [t for t in t_runs if re.search(r"[A-Za-z\u0370-\u03FF](?:_[A-Za-z0-9]|\^[0-9*+-])", t)]
                                        if raw_ascii:
                                            errors.append(f"Editable PPTX '{ef}' for '{img_base}' leaks raw ASCII math sub/superscripts: {raw_ascii[:2]}")
                            except Exception as ex:
                                errors.append(f"Corrupt editable PPTX '{ef}' for '{img_base}': {ex}")
                        elif ext_ef == ".drawio":
                            raw_dio = open(full_ef, encoding="utf-8", errors="ignore").read()
                            if stype == "schematic_svg" and svg_has_arrows and ('edge="1"' not in raw_dio):
                                errors.append(f"Editable Draw.io '{ef}' for '{img_base}' omits all connector edges (edge=1 count=0)")
                        elif ext_ef == ".svg":
                            raw_svg_chk = open(full_ef, encoding="utf-8", errors="ignore").read()
                            svg_no_defs = re.sub(r"<defs\b.*?</defs>", "", raw_svg_chk, flags=re.S)
                            live_texts = len(re.findall(r"<text\b", svg_no_defs))
                            if stype in ("data_plot", "schematic_svg") and live_texts == 0:
                                errors.append(f"Editable SVG '{ef}' for '{img_base}' has zero live <text> elements (outlined-path fake vector; set svg.fonttype='none')")
                            elif audit_svg_font_floor_fast is not None:
                                try:
                                    _, font_err = audit_svg_font_floor_fast(full_ef, print_cm=15.8, min_print_pt=7.0)
                                    if font_err:
                                        errors.append(f"Editable SVG font floor violation for '{img_base}': {font_err}")
                                except Exception:
                                    pass

        # 3. Pre-drawing 3 documents, user selection confirmation lock, real external image refs (anti-self-copy),
        #    and visual_audit_log.md verification (Universal Baseline Rules 8, 9, 12)
        core_schematics = [
            e for e in entries
            if isinstance(e, dict) and e.get("source_type") == "schematic_svg" and e.get("core_schematic", True) is not False
        ]
        if core_schematics:
            drafts_dir = os.path.join(paper_dir, "drafts")
            # 3a. Three mandatory pre-drawing user-facing documents + user_selection.md lock
            doc1 = os.path.join(drafts_dir, "01_structure_reference_gallery.md")
            doc2 = os.path.join(drafts_dir, "02_visual_reference_gallery.md")
            doc3 = os.path.join(drafts_dir, "03_figure_logic_and_spatial_plan.md")
            sel_doc = os.path.join(drafts_dir, "refs", "user_selection.md")

            for d_label, d_path, r_pat in (
                (
                    "drafts/01_structure_reference_gallery.md",
                    doc1,
                    r"(?:rationale|reason|why|selected|fits|match|chosen|adopt|"
                    "\u7406\u7531|\u9009\u5165|\u501f\u9274|\u5951\u5408|\u5bf9\u5e94)",
                ),
                (
                    "drafts/02_visual_reference_gallery.md",
                    doc2,
                    r"(?:rationale|reason|why|selected|style|match|chosen|adopt|"
                    "\u7406\u7531|\u9009\u5165|\u753b\u6cd5|\u98ce\u683c|\u91c7\u7528)",
                ),
            ):
                if not os.path.isfile(d_path):
                    errors.append(f"Mandatory pre-drawing selection doc missing: {d_label}")
                else:
                    dt = open(d_path, encoding="utf-8", errors="ignore").read()
                    if len(dt.strip()) < 80 or not re.search(r"(!\[|\.(?:png|jpg|jpeg|webp|svg|pdf)|refs/)", dt, re.I):
                        errors.append(f"Pre-drawing selection doc '{d_label}' lacks real image previews or reference paths")
                    elif not re.search(r_pat, dt, re.I):
                        errors.append(f"Pre-drawing selection doc '{d_label}' missing retrieval/selection rationale under candidate image(s)")

            if not os.path.isfile(doc3):
                errors.append(
                    "Mandatory drafts/03_figure_logic_and_spatial_plan.md missing "
                    "(must provide direction-free pure logic text and text-logic to spatial-logic mapping table before drawing)"
                )
            else:
                d3 = open(doc3, encoding="utf-8", errors="ignore").read()
                d3_low = d3.lower()
                has_logic = bool(re.search(r"(?:pure\s+logic|logic\s+list|logic\s+chain|\u7eaf\u903b\u8f91)", d3_low))
                has_spatial = bool(re.search(
                    r"(?:spatial\s+logic|spatial\s+layout|spatial\s+mapping|text\s+logic|"
                    "\u7a7a\u95f4\u903b\u8f91|\u7a7a\u95f4\u6392\u5e03)",
                    d3_low,
                ))
                has_table = bool(re.search(r"(?m)^\|.*\|.*\|", d3))
                if len(d3.strip()) < 120 or not (has_logic and has_spatial and has_table):
                    errors.append(
                        "drafts/03_figure_logic_and_spatial_plan.md incomplete: must include direction-free pure logic text "
                        "AND an explicit Markdown text-logic to spatial-logic mapping table"
                    )

            if not os.path.isfile(sel_doc):
                errors.append(
                    "Mandatory drafts/refs/user_selection.md missing "
                    "(must record user confirmation in human mode or authorized rationale in auto mode before drawing)"
                )
            else:
                stxt = open(sel_doc, encoding="utf-8", errors="ignore").read()
                stxt_low = stxt.lower()
                mode_m = re.search(r'(?:"mode"|mode)\s*:\s*"?([a-zA-Z0-9_-]+)"?', stxt_low)
                sel_mode = mode_m.group(1) if mode_m else None
                if sel_mode is not None and sel_mode not in ("human", "auto"):
                    errors.append(
                        f"Invalid figure selection mode '{sel_mode}' in drafts/refs/user_selection.md (must be 'human' or 'auto')"
                    )
                elif len(stxt.strip()) < 20:
                    errors.append("drafts/refs/user_selection.md is empty or lacks substantive confirmation")
                elif sel_mode == "auto":
                    has_auth = bool(re.search(
                        r"(?:unattended|authorized|authorization|isolated\s+blind|explicit\s+user\s+waiver|"
                        r"figure_mode|auto\s+mode|"
                        "\u65e0\u4eba\u9694\u79bb\u76f2\u6d4b|\u660e\u786e\u6388\u6743)",
                        stxt_low,
                    ))
                    has_rationale = bool(re.search(
                        r"(?:rationale|reason|selected|chosen|asset_id|s\d+\s*\+\s*v\d+|"
                        "\u7406\u7531|\u9009\u62e9)",
                        stxt_low,
                    ))
                    if len(stxt.strip()) < 40 or not has_auth or not has_rationale:
                        errors.append(
                            "drafts/refs/user_selection.md in 'auto' mode must document explicit unattended authorization "
                            "and concrete per-figure selection rationale (>= 40 chars)"
                        )
                elif re.search(
                    r"(?:auto[- ]?selected\s+without\s+user|agent\s+self[- ]?selected|default\s+agent\s+choice|"
                    "\u4ee3\u7406\u9ed8\u8ba4\u4ee3\u9009|\u81ea\u52a8\u66ff\u7528\u6237\u9009\u62e9)",
                    stxt_low,
                ) and not re.search(
                    r"(?:unattended|isolated\s+blind|explicit\s+user\s+waiver|skip\s+reference\s+selection|"
                    "\u65e0\u4eba\u9694\u79bb\u76f2\u6d4b|\u660e\u786e\u6388\u6743)",
                    stxt_low,
                ):
                    errors.append(
                        "drafts/refs/user_selection.md records unauthorized agent self-selection without explicit user waiver or unattended blind-test authorization"
                    )

            # 3b. Visual audit log & anti-handwaving check
            log_path = os.path.join(drafts_dir, "visual_audit_log.md")
            if not os.path.exists(log_path) or os.path.getsize(log_path) < 120:
                errors.append("Mandatory drafts/visual_audit_log.md missing or empty (required whenever paper contains self-drawn schematics)")
            else:
                log_txt = open(log_path, encoding="utf-8", errors="ignore").read()
                log_low = log_txt.lower()
                if re.search(
                    r"(?:side[- ]by[- ]side|exemplar|comparison|gap|\u5e76\u6392\u6311\u9519|\u6311\u9519)"
                    "[^\n.\u3002]{0,25}"
                    r"(?:no\s+major\s+issues?|looks?\s+good\s+overall|no\s+obvious\s+flaws?|"
                    "\u6ca1\u5927\u95ee\u9898|\u65e0\u660e\u663e\u95ee\u9898)",
                    log_low,
                ):
                    errors.append("drafts/visual_audit_log.md uses superficial 'no major issues' handwaving instead of concrete side-by-side gap findings")
                if not (
                    re.search(r"structure|\u7ed3\u6784\u53c2\u8003|01_structure_reference_gallery", log_low)
                    and re.search(r"visual|icon|\u56fe\u50cf\u53c2\u8003|02_visual_reference_gallery", log_low)
                ):
                    errors.append("drafts/visual_audit_log.md missing dual-track reference selection record (both structure and visual/icon references required)")
                if not re.search(
                    r"(?:user\s+confirm|user_selection|unattended|isolated\s+blind|auto\s+mode|figure_mode|\"mode\"\s*:\s*\"(?:auto|human)\"|"
                    "\u7528\u6237\u786e\u8ba4|\u65e0\u4eba\u6a21\u5f0f|\u65e0\u4eba\u9694\u79bb\u76f2\u6d4b)",
                    log_low,
                ):
                    errors.append("drafts/visual_audit_log.md missing user-confirmation or unattended-mode authorization status")
                if not re.search(r"(?:logic|readback|\u7eaf\u903b\u8f91|\u53cd\u5411.*\u8fd8\u539f|\u8bd1\u56de)", log_low):
                    errors.append("drafts/visual_audit_log.md missing direction-free pure logic list / reverse text readback")
                if not re.search(r"(?:cover[- ]?text|text[- ]?mask|\u906e\u53bb\u6587\u5b57|\u906e\u5b57)", log_low):
                    errors.append("drafts/visual_audit_log.md missing cover-text semantic check record")
                if not re.search(r"(?:scene|concrete|domain|restraint|minimalist|\u5177\u8c61|\u771f\u5b9e\u573a\u666f|\u6574\u4f53\u611f|\u514b\u5236)", log_low):
                    errors.append("drafts/visual_audit_log.md missing real-scene grounding or minimalist restraint check record")
                if not re.search(r"(?:arrow[- ]?path|flow[- ]?path|start[- ]to[- ]finish|\u9605\u8bfb\u8def\u5f84|\u8d77\u70b9\u5230\u7ec8\u70b9|\u987a\u7bad\u5934)", log_low):
                    errors.append("drafts/visual_audit_log.md missing start-to-finish arrow-path & placement check record")
                if not re.search(r"(?:side[- ]by[- ]side|exemplar|\u5e76\u6392|\u8303\u56fe)", log_low):
                    errors.append("drafts/visual_audit_log.md missing side-by-side exemplar comparison record")
                if not re.search(r"(?:grayscale|standalone|\u9ed1\u767d|\u79bb\u6587\u8bfb\u56fe|\u906e\u4f4f\u6b63\u6587)", log_low):
                    errors.append("drafts/visual_audit_log.md missing final grayscale & standalone-figure walkthrough record")

            # 3c. Real external image files + SHA-256 anti-self-copy against skill examples/
            refs_root = os.path.join(drafts_dir, "refs")
            img_exts = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".pdf"}
            skill_examples_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")
            example_hashes = set()
            if os.path.isdir(skill_examples_dir):
                for dp, _, fns in os.walk(skill_examples_dir):
                    for fn in fns:
                        if os.path.splitext(fn)[1].lower() in img_exts:
                            try:
                                example_hashes.add(hashlib.sha256(open(os.path.join(dp, fn), "rb").read()).hexdigest())
                            except Exception:
                                pass

            if not os.path.isdir(refs_root):
                errors.append("Mandatory drafts/refs/ reference cache directory missing for self-drawn core schematic(s)")
            else:
                prov_verified, prov_errs, prov_warns = _load_ref_provenance_index(refs_root)
                errors.extend(prov_errs)
                warnings.extend(prov_warns)
                raster_exts = {".png", ".jpg", ".jpeg", ".webp", ".pdf"}
                seen_struct_sets: Dict[Tuple[str, ...], str] = {}
                for sc in core_schematics:
                    stem = os.path.splitext(os.path.basename(str(sc.get("file", ""))))[0]
                    s_dir = os.path.join(refs_root, stem, "structure")
                    v_dir = os.path.join(refs_root, stem, "visual")
                    s_imgs = [
                        os.path.join(s_dir, f)
                        for f in (os.listdir(s_dir) if os.path.isdir(s_dir) else [])
                        if os.path.isfile(os.path.join(s_dir, f))
                        and os.path.splitext(f)[1].lower() in img_exts
                        and os.path.getsize(os.path.join(s_dir, f)) > 32
                    ]
                    v_imgs = [
                        os.path.join(v_dir, f)
                        for f in (os.listdir(v_dir) if os.path.isdir(v_dir) else [])
                        if os.path.isfile(os.path.join(v_dir, f))
                        and os.path.splitext(f)[1].lower() in img_exts
                        and os.path.getsize(os.path.join(v_dir, f)) > 32
                    ]
                    if not s_imgs or not v_imgs:
                        errors.append(
                            f"Core schematic '{stem}' missing real external image files (.png/.jpg/.webp/.svg/.pdf, >32B) "
                            f"under drafts/refs/{stem}/structure/ (found={len(s_imgs)}) and visual/ (found={len(v_imgs)}); "
                            f"JSON/text-only metadata stubs are rejected"
                        )
                    s_hashes: List[str] = []
                    degenerate_stubs = 0
                    fake_wireframes: List[str] = []
                    genuine_struct_count = 0
                    for sp in s_imgs:
                        try:
                            raw_b = open(sp, "rb").read()
                            fsize = len(raw_b)
                            ext_sp = os.path.splitext(sp)[1].lower()
                            s_hashes.append(hashlib.sha256(raw_b).hexdigest())
                            rel_sp = os.path.relpath(sp, paper_dir).replace("\\", "/").lower()
                            base_sp = os.path.basename(sp).lower()
                            in_prov = bool(prov_verified and (base_sp in prov_verified or rel_sp in prov_verified))
                            if ext_sp == ".svg":
                                raw_s = raw_b.decode("utf-8", errors="ignore")
                                is_stub = _is_fake_wireframe_svg(raw_s)
                                if is_stub:
                                    fake_wireframes.append(os.path.relpath(sp, refs_root).replace("\\", "/"))
                                else:
                                    if fsize >= 2500 or in_prov:
                                        genuine_struct_count += 1
                                n_rects = len(re.findall(r"<rect\b", raw_s))
                                n_other = len(re.findall(r"<(?:path|circle|ellipse|polygon|polyline|line)\b", raw_s))
                                if n_rects <= 4 and n_other == 0:
                                    degenerate_stubs += 1
                            elif ext_sp in raster_exts and (fsize >= 2000 or in_prov):
                                genuine_struct_count += 1
                        except Exception:
                            pass
                    for vp in v_imgs:
                        if vp.lower().endswith(".svg"):
                            try:
                                raw_v = open(vp, "r", encoding="utf-8", errors="ignore").read()
                                if _is_fake_wireframe_svg(raw_v):
                                    fake_wireframes.append(os.path.relpath(vp, refs_root).replace("\\", "/"))
                            except Exception:
                                pass
                    if fake_wireframes:
                        errors.append(
                            f"Fake self-generated wireframe stub detected in drafts/refs/ for '{stem}' "
                            f"({fake_wireframes[:4]}) (must use genuine external or SciFigureStudio catalog references)"
                        )
                    if s_imgs and genuine_struct_count == 0:
                        errors.append(
                            f"Core schematic '{stem}' structure references fail authenticity floor "
                            f"(need raster >= 2000B, non-stub SVG >= 2500B, or verified entry in drafts/refs/ref_provenance.json)"
                        )
                    if s_imgs and degenerate_stubs == len(s_imgs):
                        errors.append(
                            f"Core schematic '{stem}' structure references are degenerate box-only stubs (0 paths/lines/circles); "
                            f"stage authentic scholarly figures or distinct topology wireframes"
                        )
                    if len(s_hashes) >= 2:
                        sig = tuple(sorted(s_hashes))
                        if sig in seen_struct_sets:
                            errors.append(
                                f"Duplicate identical structure reference set copied verbatim across schematics "
                                f"'{seen_struct_sets[sig]}' and '{stem}'"
                            )
                        else:
                            seen_struct_sets[sig] = stem
                    for cand_p in s_imgs + v_imgs:
                        try:
                            if hashlib.sha256(open(cand_p, "rb").read()).hexdigest() in example_hashes:
                                errors.append(
                                    f"Self-copied built-in skill example detected in drafts/refs/: '{os.path.relpath(cand_p, paper_dir)}' "
                                    f"matches mcm-paper-writer/examples/ by SHA-256"
                                )
                        except Exception:
                            pass

    return errors, warnings


def audit_tex_source(
    tex_path: str,
    track: str,
    expect_memo: bool = False,
    verified_refs_path: Optional[str] = None,
    figure_manifest_path: Optional[str] = None,
    results_path: Optional[str] = None,
    contest_year: Optional[int] = None,
) -> Tuple[List[str], List[str]]:
    raw = open(tex_path, encoding="utf-8", errors="ignore").read()
    tex = strip_comments(raw)
    errors: List[str] = []
    warnings: List[str] = []
    is_mcmthesis = bool(re.search(r"\\documentclass(?:\[[^\]]*\])?\{mcmthesis\}", tex))
    doc_yr = (
        contest_year
        if (isinstance(contest_year, int) and not isinstance(contest_year, bool) and 1700 <= contest_year <= 2100)
        else _detect_document_year(tex)
    )

    # 0. Dual-template structural & LastMainPage placement checks
    if is_mcmthesis:
        setup_m = re.search(r"\\mcmsetup\{([^}]*)\}", tex, flags=re.S)
        if not setup_m:
            errors.append("mcmthesis template missing \\mcmsetup{...} block")
        else:
            sbody = setup_m.group(1)
            if re.search(r"sheet\s*=\s*false", sbody, re.I):
                errors.append("mcmthesis \\mcmsetup must keep sheet=true for the mandatory Page 1 Summary Sheet")
            if re.search(r"titlepage\s*=\s*true", sbody, re.I):
                errors.append("mcmthesis \\mcmsetup must set titlepage=false so Page 2 opens directly on Contents")
            if re.search(r"keywordsinsheet\s*=\s*false", sbody, re.I):
                errors.append("mcmthesis \\mcmsetup must set keywordsinsheet=true for Page 1 Keywords")
        if re.search(r"\\lipsum\b|SHUMOJIAYOUZHAN|\\subsection\{Other Assumptions\}|\\section\{First appendix\}", tex):
            errors.append("Leftover mcmthesis-demo placeholder/lipsum content detected in source")
    else:
        if "Summary Sheet" in tex and "\\thispagestyle{empty}" not in tex:
            errors.append("Page 1 Summary Sheet missing \\thispagestyle{empty} (running header/page number must be suppressed on Page 1)")

    if "\\pageref{LastMainPage}" in tex:
        if "\\label{LastMainPage}" not in tex:
            errors.append("Header references \\pageref{LastMainPage} but \\label{LastMainPage} is missing")
        else:
            lmp_pos = tex.find("\\label{LastMainPage}")
            post_lmp = tex[lmp_pos:]
            # Ensure no main body section or closing memo sits after \label{LastMainPage}
            for sm in re.finditer(r"\\section\*?\{([^}]+)\}", post_lmp):
                stitle = sm.group(1).strip()
                if not re.match(r"(?i)^(?:references|report\s+on\s+use\s+of\s+ai|appendi(?:x|ces).*)$", stitle):
                    errors.append(
                        f"Main section '{stitle}' appears AFTER \\label{{LastMainPage}} (place \\label{{LastMainPage}} after body/Memo and before References)"
                    )
                    break
            if re.search(r"\\begin\{(?:mcmmemo|memo)\}", post_lmp):
                errors.append("Closing Memo/Letter appears AFTER \\label{LastMainPage} (must sit inside the 25-page main solution)")

    # 1. Forbidden generally-not-standalone sections (0% in empirical observation corpus)
    forbid_m = FORBIDDEN_STANDALONE_SECTIONS.findall(tex)
    if forbid_m:
        errors.append(f"Forbidden standalone section (generally not standalone in MCM/ICM): {forbid_m[:3]}")

    # 2. Broken empty refs or literal ??
    for m in re.finditer(r"(Equation|Figure|Table|Section)\s*\(\s*\)", tex):
        errors.append(f"Empty reference parenthesis: '{m.group(0)}'")
    if "??" in tex:
        errors.append("Literal '??' unresolved reference marker found in source")

    # 3. Check all \label / \ref / \eqref consistency + orphan floats
    labels = set(re.findall(r"\\label\{([^}]+)\}", tex))
    refs = set(re.findall(r"\\(?:eq)?ref\{([^}]+)\}", tex))
    missing_labels = sorted(r for r in refs if r not in labels and r != "LastMainPage")
    if missing_labels:
        errors.append(f"Undefined \\ref/\\eqref targets: {missing_labels[:6]}")
    orphan_floats = sorted(lb for lb in labels if lb.startswith(("fig:", "tab:")) and lb not in refs)
    if orphan_floats:
        warnings.append(f"Uncited figure/table label(s): {orphan_floats[:5]}")

    # 3b. Inverted equation reference ranges (e.g. \eqref{eq:22}--\eqref{eq:21})
    eq_order: Dict[str, int] = {}
    eq_idx = 0
    for em in re.finditer(r"\\begin\{(?:equation|align|gather|multline)\}(.*?)\\end\{(?:equation|align|gather|multline)\}", tex, flags=re.S):
        for lb in re.findall(r"\\label\{([^}]+)\}", em.group(1)):
            eq_idx += 1
            eq_order[lb] = eq_idx
    for rm in re.finditer(r"\\eqref\{([^}]+)\}\s*--\s*\\eqref\{([^}]+)\}", tex):
        a, b = rm.group(1), rm.group(2)
        if a in eq_order and b in eq_order:
            if eq_order[a] >= eq_order[b]:
                errors.append(f"Inverted equation reference range: \\eqref{{{a}}}--\\eqref{{{b}}} (Eq. {eq_order[a]}--{eq_order[b]})")
            else:
                for lb_k, idx_k in eq_order.items():
                    if eq_order[a] <= idx_k <= eq_order[b]:
                        refs.add(lb_k)

    unref_eqs = sorted(lb for lb in eq_order if lb not in refs)
    if unref_eqs:
        warnings.append(f"Unreferenced numbered equation label(s) ({len(unref_eqs)}): {unref_eqs[:5]}")

    # 3c. LaTeX .log Overfull \hbox & Underfull \hbox (badness 10000) check
    log_path = os.path.splitext(os.path.abspath(tex_path))[0] + ".log"
    if os.path.exists(log_path):
        log_txt = open(log_path, encoding="utf-8", errors="ignore").read()
        severe_overfull = []
        mild_overfull = []
        for om in re.finditer(r"Overfull \\hbox \((\d+(?:\.\d+)?)pt too wide\).*?lines?\s+(\d+(?:--\d+)?)", log_txt):
            pts = float(om.group(1))
            ln = om.group(2)
            if pts > 12.0:
                severe_overfull.append(f"{pts:.1f}pt@L{ln}")
            elif pts > 4.0:
                mild_overfull.append(f"{pts:.1f}pt@L{ln}")
        if severe_overfull:
            errors.append(f"Severe LaTeX Overfull \\hbox (>12pt margin clip) in build log: {severe_overfull[:6]}")
        if mild_overfull:
            warnings.append(f"Moderate LaTeX Overfull \\hbox (4-12pt) in build log: {mild_overfull[:6]}")
        uf_10k = re.findall(r"Underfull \\hbox \(badness 10000\)", log_txt)
        if len(uf_10k) >= 4:
            warnings.append(f"Frequent Underfull \\hbox (badness 10000) warnings ({len(uf_10k)}x; use ragged-right L columns in narrow tables)")
        if "Token not allowed in a PDF string" in log_txt:
            warnings.append("Hyperref math-in-heading warning in build log (wrap math in \\texorpdfstring{...}{...})")

    # 4. Bibliography citations
    bib_keys = set(re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}", tex))
    cited_keys = set()
    for grp in re.findall(r"\\cite(?:\[[^\]]*\])?\{([^}]+)\}", tex):
        for k in grp.split(","):
            if k.strip():
                cited_keys.add(k.strip())
    if bib_keys:
        uncited = sorted(bib_keys - cited_keys)
        if uncited:
            warnings.append(f"Uncited bibliography entries ({len(uncited)}): {uncited[:5]}")
        missing_bib = sorted(cited_keys - bib_keys)
        if missing_bib:
            errors.append(f"Undefined citation keys: {missing_bib[:5]}")
    else:
        warnings.append("No \\bibitem entries found")

    # 4b. Temporal anachronism check on \bibitem entries against contest/memo year
    reported_anachronism_keys: Set[str] = set()
    if doc_yr is not None:
        bib_years = _extract_bibitem_years(tex)
        for bkey, byr in sorted(bib_years.items()):
            if byr > doc_yr:
                reported_anachronism_keys.add(bkey)
                errors.append(
                    f"Temporal anachronism: bibliography entry '{bkey}' ({byr}) post-dates manuscript/memo date ({doc_yr})"
                )

    # 5. Bidirectional Notations Table <-> Display Equations symbol consistency
    sym_e, sym_w = _audit_notations_and_symbols(tex)
    errors.extend(sym_e)
    warnings.extend(sym_w)

    # 6. Verified References & Figure-Source / Editable Manifest checks
    man_e, man_w = _audit_manifests(
        tex,
        tex_path,
        bib_keys,
        verified_refs_path,
        figure_manifest_path,
        doc_year=doc_yr,
        reported_anachronism_keys=reported_anachronism_keys,
    )
    errors.extend(man_e)
    warnings.extend(man_w)

    # 7. Six-dimension table audit & figure caption checks
    for m in re.finditer(r"\\begin\{tabularx?\}(?:\{[^}]*\})?\{([^}]+)\}", tex):
        colspec = m.group(1)
        if "|" in colspec:
            errors.append(f"Vertical bar '|' in table column spec '{colspec}' violates three-line booktabs rule")

    for tm in re.finditer(r"\\begin\{table\}.*?\\end\{table\}", tex, flags=re.S):
        blk = tm.group(0)
        c_pos = blk.find("\\caption")
        t_pos = blk.find("\\begin{tabular")
        if c_pos != -1 and t_pos != -1 and c_pos > t_pos:
            errors.append("Table \\caption placed BELOW tabular environment (must be ABOVE)")
        cap_m = re.search(r"\\caption(?:\[[^\]]*\])?\{([^}]+)\}", blk)
        if cap_m:
            cw = len(re.findall(r"[A-Za-z]+", re.sub(r"\\[a-zA-Z]+(?:\{[^}]*\})?", " ", cap_m.group(1))))
            if cw > 24:
                warnings.append(f"Long table caption ({cw} words; empirical O-prize norm is 4-16 words)")
        tab_body = re.search(r"\\midrule(.*?)\\bottomrule", blk, flags=re.S)
        if tab_body:
            rows = [r.strip() for r in tab_body.group(1).split("\\\\") if "&" in r]
            col_decs: Dict[int, Set[int]] = {}
            col_num_cnt: Dict[int, int] = {}
            col_qual_cnt: Dict[int, int] = {}
            for r in rows:
                rs = re.sub(r"\\(?:midrule|hline)\b", " ", r)
                rs = re.sub(r"\\cmidrule(?:\([^)]*\))?\{[^}]*\}", " ", rs)
                rs = re.sub(r"\\addlinespace(?:\[[^\]]*\])?", " ", rs).strip()
                if not rs or "&" not in rs or "\\multicolumn" in rs:
                    continue
                cells = [c.strip() for c in re.split(r"(?<!\\)&", rs)]
                for ci, cell in enumerate(cells):
                    if cell == "":
                        errors.append(f"Empty table cell detected in column {ci + 1} (use '---' with footnote instead)")
                    plain_words = len(re.findall(r"[A-Za-z]+", re.sub(r"\\[a-zA-Z]+", " ", cell)))
                    if plain_words > 26:
                        warnings.append(f"Overlong prose table cell ({plain_words} words > 26 w target) in column {ci + 1}")
                    clean_c = re.sub(r"\\textbf\{([^}]*)\}", r"\1", cell)
                    clean_c = re.sub(r"[\$%+\-\s]", "", clean_c)
                    if re.match(r"^\d+\.\d+$", clean_c):
                        nd = len(clean_c.split(".")[1])
                        col_decs.setdefault(ci, set()).add(nd)
                    num_probe = re.sub(r"[_^](?:\{[^{}]*\}|[+-]?\d+)", "", cell)
                    num_probe = re.sub(r"\(\s*(?:19|20)\d\d\s*\)", "", num_probe)
                    num_probe = re.sub(
                        r"\b(?:19|20)\d\d\s*(?:USD|EUR|GBP|CAD|AUD|CNY|constant|dollars?)\b",
                        "",
                        num_probe,
                        flags=re.I,
                    )
                    if re.search(r"\d", num_probe) and plain_words <= 2:
                        col_num_cnt[ci] = col_num_cnt.get(ci, 0) + 1
                    elif not re.search(r"\d", num_probe) and plain_words >= 3:
                        col_qual_cnt[ci] = col_qual_cnt.get(ci, 0) + 1
            for ci, decs in col_decs.items():
                if len(decs) > 1:
                    warnings.append(f"Inconsistent decimal places {sorted(decs)} in table column {ci + 1}")
            for ci in set(col_num_cnt) & set(col_qual_cnt):
                if col_num_cnt[ci] >= 2 and col_qual_cnt[ci] >= 1:
                    warnings.append(f"Mixed numeric and qualitative prose cells in table column {ci + 1} (keep column types homogeneous)")
            # Arithmetic verification on Subtotal / Total rows (Rule 13: exact summary addition)
            def _parse_num_cell(c_raw: str) -> Tuple[Optional[float], int]:
                c_s = re.sub(r"\\(?:textbf|textit|mathrm)\{([^}]*)\}", r"\1", c_raw)
                c_s = c_s.replace("$", "").replace("\\$", "").replace(",", "").replace("%", "").replace("+", "").strip()
                c_s = c_s.replace("−", "-").replace("--", "-")
                if re.match(r"^-?\d+(?:\.\d+)?$", c_s):
                    dec = len(c_s.split(".")[1]) if "." in c_s else 0
                    return float(c_s), dec
                return None, 0

            block_vals: Dict[int, List[Tuple[float, int]]] = {}
            all_sub_vals: Dict[int, List[Tuple[float, int]]] = {}
            for r in rows:
                rs = re.sub(r"\\(?:midrule|hline)\b", " ", r)
                rs = re.sub(r"\\cmidrule(?:\([^)]*\))?\{[^}]*\}", " ", rs)
                rs = re.sub(r"\\addlinespace(?:\[[^\]]*\])?", " ", rs).strip()
                if not rs or "&" not in rs or "\\multicolumn" in rs:
                    continue
                cells = [c.strip() for c in re.split(r"(?<!\\)&", rs)]
                lbl_clean = re.sub(r"\\[a-zA-Z]+\{([^}]*)\}", r"\1", cells[0]).strip().lower()
                is_sub = bool(re.search(r"\bsubtotal\b", lbl_clean))
                is_tot = bool(
                    re.search(
                        r"^(?:grand\s+|top-\d+\s+|overall\s+|combined\s+)?total(?:\s*(?:\(|:|all\b|sum\b|score\b|cost\b|count\b|budget\b|rows?\b|$))",
                        lbl_clean,
                    )
                )
                if is_sub or is_tot:
                    src_map = all_sub_vals if (is_tot and all_sub_vals) else block_vals
                    for ci in range(1, len(cells)):
                        v_rep, d_rep = _parse_num_cell(cells[ci])
                        items = src_map.get(ci, [])
                        if v_rep is not None and len(items) >= 2:
                            calc_sum = sum(x[0] for x in items)
                            max_dec = max(d_rep, max(x[1] for x in items))
                            # Strict rounding bound: 0.5 * 10^(-d) per summed row (zero artificial slack)
                            round_bound = 0.5 * (10.0 ** (-max_dec)) * len(items) + 1e-6
                            if abs(calc_sum - v_rep) > round_bound:
                                errors.append(
                                    f"Table '{cells[0][:28]}' column {ci + 1} arithmetic mismatch: reported {v_rep} vs row sum {calc_sum:.4f}"
                                )
                        if is_sub and v_rep is not None:
                            all_sub_vals.setdefault(ci, []).append((v_rep, d_rep))
                    if is_sub:
                        block_vals = {}
                else:
                    for ci in range(1, len(cells)):
                        v_c, d_c = _parse_num_cell(cells[ci])
                        if v_c is not None:
                            block_vals.setdefault(ci, []).append((v_c, d_c))

    for fm in re.finditer(r"\\begin\{figure\}.*?\\end\{figure\}", tex, flags=re.S):
        blk = fm.group(0)
        c_pos = blk.rfind("\\caption")
        g_pos = blk.find("\\includegraphics")
        if c_pos != -1 and g_pos != -1 and c_pos < g_pos and "\\begin{subfigure}" not in blk[:c_pos]:
            errors.append("Figure \\caption placed ABOVE \\includegraphics (must be BELOW)")
        cap_m = re.search(r"\\caption(?:\[[^\]]*\])?\{(.*?)\}\s*(?:\\label|\\end)", blk, flags=re.S)
        if cap_m:
            raw_cap = cap_m.group(1)
            cw = len(re.findall(r"[A-Za-z]+", re.sub(r"\\[a-zA-Z]+(?:\{[^}]*\})?", " ", raw_cap)))
            cap_limit = 30 if "(a)" in raw_cap else 22
            if cw > cap_limit:
                warnings.append(f"Long figure caption ({cw} words > {cap_limit} w reference range; move explanation to body prose)")

    # Load optional results_macros.tex once for Summary Sheet word count and sign-verb expansion
    loaded_macros: Dict[str, str] = {}
    _expand_macros_fn = None
    try:
        from sync_results_to_latex import load_latex_macros, expand_result_macros
        cand_macros = os.path.join(os.path.dirname(os.path.abspath(tex_path)), "results_macros.tex")
        if os.path.isfile(cand_macros):
            loaded_macros = load_latex_macros(cand_macros)
            _expand_macros_fn = expand_result_macros
    except Exception:
        pass

    # 8. Summary Sheet word budget check (supports both mcm_paper.tex and mcm_paper_mcmthesis.tex)
    sum_raw = None
    if is_mcmthesis:
        abs_m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, flags=re.S)
        if abs_m:
            sum_raw = re.sub(r"\\begin\{keywords\}.*?\\end\{keywords\}", " ", abs_m.group(1), flags=re.S)
            if not re.search(r"\\begin\{keywords\}.*?\\end\{keywords\}", tex, flags=re.S):
                errors.append("mcmthesis Summary Sheet missing \\begin{keywords}...\\end{keywords}")
    else:
        sum_m = re.search(r"Summary\s*\\par\}?(.*?)\\textbf\{Keywords", tex, flags=re.S | re.I)
        if sum_m:
            sum_raw = sum_m.group(1)

    if sum_raw is not None:
        sum_expanded = _expand_macros_fn(sum_raw, loaded_macros) if (_expand_macros_fn and loaded_macros) else sum_raw
        sum_txt = sum_expanded
        for _ in range(2):
            sum_txt = re.sub(r"\\(?:textbf|textit|emph|underline|mathrm|text)\{([^{}]*)\}", r"\1", sum_txt)
        sum_txt = re.sub(r"\\[a-zA-Z]+(?:\[[^\]]*\])?(?:\{[^}]*\})?", " ", sum_txt)
        sum_words = len(re.findall(r"[A-Za-z0-9]+(?:[.,'-][A-Za-z0-9]+)*", sum_txt))
        if sum_words < 360:
            warnings.append(f"Summary Sheet short ({sum_words} words; empirical O-prize range 400-560 words)")
        elif sum_words > 620:
            warnings.append(f"Summary Sheet long ({sum_words} words; risk of spilling onto Page 2)")
    else:
        warnings.append("Could not isolate Summary Sheet body (check Summary/Keywords or mcmthesis abstract block)")

    # 9. Prompt-triggered and mandatory core section checks
    if expect_memo:
        if not re.search(
            r"(?i)(memorandum|mcmmemo|\\begin\{memo\}|letter\s+to|race\s+guidance|practical\s+guide|magazine\s+article|non-technical\s+article|policy\s+brief|\\section\*?\{[^}]*(?:memo|letter|article|guidance|guide|brief))",
            tex,
        ):
            errors.append("Prompt expects a standalone Memo/Letter/Non-Technical Article (--expect-memo), none detected")
    if not re.search(r"(?i)sensitivity", tex):
        errors.append("Missing Sensitivity Analysis section")
    if not re.search(r"(?i)(strength|weakness|limitation)", tex):
        errors.append("Missing Strengths and Weaknesses / Model Evaluation section")

    # 9b. Optional single-source numerical consistency check (--results results.json)
    if results_path:
        if verify_numeric_consistency is None:
            errors.append("Cannot run --results check: scripts/sync_results_to_latex.py failed to import")
        else:
            r_err, r_warn, _ = verify_numeric_consistency(results_path, tex_path)
            errors.extend(r_err)
            warnings.extend(r_warn)

    # 10. Prose typos, flattened subscripts/superscripts, contractions & Anti-AI-ese Gate
    prose_tex = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", "", tex, flags=re.S)
    prose_no_tables = re.sub(r"\\begin\{tabularx?\}.*?\\end\{tabularx?\}", "", prose_tex, flags=re.S)
    prose_no_math = re.sub(
        r"\$\$.*?\$\$|\\\[.*?\\\]|\\begin\{(?:equation|align|gather|multline)\*?\}.*?\\end\{(?:equation|align|gather|multline)\*?\}|(?<!\\)(?<!\$)\$(?!\$)(?:\\\$|[^$\n])+?(?<!\\)(?<!\$)\$(?!\$)",
        " ",
        prose_no_tables,
        flags=re.S,
    )

    flat_hits = sorted(set(FLATTENED_SUBSUP.findall(prose_no_math)))
    if flat_hits:
        errors.append(f"Flattened subscript/superscript outside math mode (use proper LaTeX math): {flat_hits[:6]}")

    # Math-corrupted English words inside prose/tables (e.g. unanchored replace producing 'da$m$', 'Zambez$i$')
    doc_prose_tex = prose_tex.split("\\begin{document}", 1)[-1]
    math_corrupt_hits = re.findall(r"(?<![\\A-Za-z])([A-Za-z]{2,}\$[A-Za-z]\$)", doc_prose_tex)
    if math_corrupt_hits:
        errors.append(
            f"Math-corrupted English word(s) in prose/tables (unanchored replacement bug): {sorted(set(math_corrupt_hits))[:6]}"
        )

    for pat, msg in COMMON_TYPOS:
        if re.search(pat, prose_tex):
            errors.append(f"Spelling/capitalization error: {msg}")
    contr = CONTRACTIONS.findall(prose_tex)
    if contr:
        warnings.append(f"Informal English contractions found: {sorted(set(contr))[:5]}")

    t1_words = sorted(set(w.lower() for w in AI_TIER1_WORDS.findall(prose_tex)))
    if t1_words:
        errors.append(f"Tier-1 banned AI-ese vocabulary found ({len(t1_words)}): {t1_words[:8]}")
    t1_phrases = sorted(set(p.lower() for p in AI_TIER1_PHRASES.findall(prose_tex)))
    if t1_phrases:
        errors.append(f"Banned AI-ese / Chinglish filler phrases found: {t1_phrases[:6]}")

    ch_soft = sorted(set(p.lower() for p in CHINGLISH_SOFT_PHRASES.findall(prose_no_math)))
    if ch_soft:
        warnings.append(f"Informal or Chinglish-leaning phrasing detected (prefer direct academic wording): {ch_soft[:6]}")

    for lbl, pat, w_cap, e_cap in AI_TIER2_CAPS:
        cnt = len(pat.findall(prose_tex))
        if cnt > e_cap:
            errors.append(f"Excessive AI-prone term '{lbl}' ({cnt} uses > hard cap {e_cap})")
        elif cnt > w_cap:
            warnings.append(f"High density of AI-prone term '{lbl}' ({cnt} uses > target {w_cap}; prefer direct terms)")

    for lbl, pat, w_cap, e_cap in PROSE_CRAFT_CHECKS:
        cnt = len(pat.findall(prose_no_math))
        if e_cap is not None and cnt > e_cap:
            errors.append(f"Excessive synthetic/De-Chinglish pattern '{lbl}' ({cnt} uses > hard cap {e_cap})")
        elif cnt > w_cap:
            warnings.append(f"Synthetic/De-Chinglish prose pattern '{lbl}' ({cnt} uses > target {w_cap})")

    # Double-negative sign-verb collision check (expand results_macros.tex first so macro-backed negative deltas are caught too!)
    sign_check_text = _expand_macros_fn(prose_no_math, loaded_macros) if (_expand_macros_fn and loaded_macros) else prose_no_math
    sign_verb_hits = re.findall(
        r"\b(?:drops?|declines?|decreases?|falls?|reduces?|lowers?|shrinks?|cuts?|pulls\s+\w+\s+back)\s+(?:by\s+)?-\s*\d+(?:\.\d+)?",
        sign_check_text,
        flags=re.I,
    )
    if sign_verb_hits:
        errors.append(
            f"Double-negative sign-verb collision (use unsigned \\Res...Abs magnitude after decrease verb): {sign_verb_hits[:4]}"
        )

    # Check tabularx environments carry at least one flexible X/L/R/C column (balanced-brace parser handles @{} safely)
    def _extract_braced(s: str, pos: int) -> Tuple[str, int]:
        if pos >= len(s) or s[pos] != "{":
            return "", pos
        depth = 0
        start = pos + 1
        for idx in range(pos, len(s)):
            if s[idx] == "{" and (idx == 0 or s[idx - 1] != "\\"):
                depth += 1
            elif s[idx] == "}" and (idx == 0 or s[idx - 1] != "\\"):
                depth -= 1
                if depth == 0:
                    return s[start:idx], idx + 1
        return "", pos

    for txm in re.finditer(r"\\begin\{tabularx\}", tex):
        p0 = txm.end()
        while p0 < len(tex) and tex[p0].isspace():
            p0 += 1
        _, p1 = _extract_braced(tex, p0)
        while p1 < len(tex) and tex[p1].isspace():
            p1 += 1
        col_spec, _ = _extract_braced(tex, p1)
        if col_spec:
            stripped_spec = re.sub(r"[>@<!]\{[^{}]*\}", "", col_spec)
            if not re.search(r"[XLRC]", stripped_spec):
                warnings.append(
                    f"tabularx column spec '{{{col_spec.strip()}}}' lacks a flexible X/L/R/C column (causes Underfull \\hbox badness 10000)"
                )

    em_dashes = prose_no_tables.count("---") + prose_no_tables.count(chr(8212))
    if em_dashes > 14:
        errors.append(f"Excessive prose em-dashes ({em_dashes} > hard cap 14; empirical human norm 0-2, target <= 8)")
    elif em_dashes > 8:
        warnings.append(f"High prose em-dash count ({em_dashes} > target 8; prefer commas, colons, or split sentences)")

    not_only_cnt = len(re.findall(r"\bnot\s+only\b", prose_tex, flags=re.I))
    if not_only_cnt > 1:
        warnings.append(f"Overused 'not only ... but also' pattern ({not_only_cnt} uses > target 1)")

    # 10b. Straight ASCII double quotes & raw Markdown backticks in LaTeX body prose
    doc_body = prose_no_math.split("\\begin{document}", 1)[-1]
    doc_body = re.sub(r"\\begin\{(?:verbatim|lstlisting|algorithm)\}.*?\\end\{(?:verbatim|lstlisting|algorithm)\}", " ", doc_body, flags=re.S)
    straight_q = re.findall(r'(?<![\\=\w])"([A-Za-z][^"\n]{1,40})"', doc_body)
    if straight_q:
        errors.append(f"Straight ASCII double quotes in LaTeX prose (use ``...'' instead): {straight_q[:4]}")

    backtick_hits = re.findall(
        r"(?<!\\)(?<!`)`([A-Za-z0-9_](?:[^`'\n]{0,46}[^\s`'\n])?)`(?!`)",
        doc_body,
    )
    if backtick_hits:
        errors.append(
            f"Raw Markdown backtick token(s) in LaTeX prose (use \\texttt{{...}} or math mode): {backtick_hits[:6]}"
        )

    md_italic_hits = re.findall(
        r"(?<![A-Za-z0-9\\*])\*([A-Za-z](?:[A-Za-z0-9' -]{0,36}[A-Za-z0-9])?)\*(?![A-Za-z0-9*])",
        doc_body,
    )
    if md_italic_hits:
        errors.append(
            f"Raw Markdown asterisk emphasis in LaTeX prose (use \\textit{{...}} or \\emph{{...}}): {md_italic_hits[:6]}"
        )

    # 10b-2. Meta-pipeline / self-auditing leakage (Tier-1 HARD ERROR across all judge-facing text)
    doc_after_begin = tex.split("\\begin{document}", 1)[-1]
    judge_facing_no_bib = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", " ", doc_after_begin, flags=re.S)
    meta_leaks = sorted(set(m.group(0).strip() for m in META_PIPELINE_LEAK_RE.finditer(judge_facing_no_bib)))
    if meta_leaks:
        errors.append(
            f"Meta-pipeline or self-auditing leakage in judge-facing manuscript text: {meta_leaks[:6]}"
        )

    # Informal exclamation marks inside academic body prose (Tier-2 warning; excludes math, algorithms, verbatim, \!, n!, colors/resizebox)
    excl_body = re.sub(
        r"\\begin\{(?:verbatim|lstlisting|algorithm|equation|align|gather|multline)\*?\}.*?\\end\{(?:verbatim|lstlisting|algorithm|equation|align|gather|multline)\*?\}",
        " ",
        judge_facing_no_bib,
        flags=re.S,
    )
    excl_body = re.sub(
        r"\$\$.*?\$\$|\\\[.*?\\\]|(?<!\\)(?<!\$)\$(?!\$)(?:\\\$|[^$\n])+?(?<!\\)(?<!\$)\$(?!\$)|(?<!\\)\\\(.*?(?<!\\)\\\)",
        " ",
        excl_body,
        flags=re.S,
    )
    excl_body = re.sub(r"\\!|\\resizebox\{[^}]*\}\{!\}", " ", excl_body)
    excl_body = re.sub(r"\\(?:rowcolor|cellcolor|color|textcolor)(?:\[[^\]]*\])?\{[^}]*\}", " ", excl_body)
    excl_hits = sorted(set(re.findall(r"[A-Za-z]{2,}!(?!\d)", excl_body)))
    if excl_hits:
        warnings.append(
            f"Informal exclamation mark(s) in academic prose (replace with neutral period): {excl_hits[:6]}"
        )

    # 10b-2b. Internal agent/pipeline jargon leak in judge-facing manuscript (Tier-2) and Report on Use of AI (Tier-1)
    ai_sec_m = re.search(r"\\section\*?\{[^}]*Report\s+on\s+Use\s+of\s+AI[^}]*\}(.*)", doc_after_begin, flags=re.S | re.I)
    ai_sec_txt = ai_sec_m.group(0) if ai_sec_m else ""
    main_judge_txt = doc_after_begin[:ai_sec_m.start()] if ai_sec_m else doc_after_begin
    main_judge_txt = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", " ", main_judge_txt, flags=re.S)

    ai_jargon = sorted(set(INTERNAL_PIPELINE_JARGON_RE.findall(ai_sec_txt)))
    if ai_jargon:
        errors.append(
            f"Internal pipeline/script filename(s) leaked in Report on Use of AI (use plain judge-facing wording): {ai_jargon[:6]}"
        )
    main_jargon = sorted(set(INTERNAL_PIPELINE_JARGON_RE.findall(main_judge_txt)))
    if main_jargon:
        warnings.append(
            f"Internal pipeline/workflow jargon leaked in judge-facing manuscript prose: {main_jargon[:6]}"
        )

    # 10b-3. Academic citation brackets or internal body \ref{...} leaking into standalone mcmmemo
    memo_blocks = (
        re.findall(r"\\begin\{mcmmemo\}\{[^}]*\}(.*?)\\end\{mcmmemo\}", doc_after_begin, flags=re.S)
        + re.findall(r"\\begin\{memo\}(?:\[[^\]]*\])?(.*?)\\end\{memo\}", doc_after_begin, flags=re.S)
    )
    memo_leaks: List[str] = []
    for mb in memo_blocks:
        memo_leaks.extend(re.findall(r"\\cite(?:\[[^\]]*\])?\{[^}]+\}", mb))
        memo_leaks.extend(re.findall(r"(?<=\s)\[\d+(?:\s*,\s*\d+|\s*--\s*\d+)*\]", mb))
        memo_leaks.extend(re.findall(r"(?:Table|Figure|Section|Equation)~?\\(?:eq)?ref\{[^}]+\}", mb))
        memo_leaks.extend(re.findall(r"\\(?:eq)?ref\{(?:tab|fig|sec|eq):[^}]+\}", mb))
    if memo_leaks:
        warnings.append(
            f"Academic citation or internal body cross-reference leaked inside standalone mcmmemo: {sorted(set(memo_leaks))[:6]}"
        )

    # 10c. Running prose sentence-length cadence & repetitive section-opener check (Tier-2)
    intro_pos = doc_body.find("\\section{")
    if intro_pos != -1:
        run_body = doc_body[intro_pos:]
        run_body = re.sub(r"\\begin\{(?:figure|table|mcmmemo|algorithm)\}.*?\\end\{(?:figure|table|mcmmemo|algorithm)\}", " ", run_body, flags=re.S)
        # Opener diversity across \section and \subsection
        opener_cnt: Counter = Counter()
        for om in re.finditer(r"\\(?:sub)?section\*?\{[^}]+\}\s*(?:\\label\{[^}]+\}\s*)*([A-Za-z]+)\s+([A-Za-z]+)", run_body):
            stem2 = f"{om.group(1).lower()} {om.group(2).lower()}"
            if stem2 not in ("in this", "the following", "to address", "we next"):
                opener_cnt[stem2] += 1
        rep_openers = [f"'{k}' ({v}x)" for k, v in opener_cnt.items() if v >= 3]
        if rep_openers:
            warnings.append(f"Repetitive section-opening stem(s) (vary transitions across sections): {rep_openers[:4]}")

        as_shown_cnt = len(re.findall(r"(?:^|\n)\s*As\s+shown\s+in\s+Figure", doc_body))
        if as_shown_cnt >= 5:
            warnings.append(f"Repetitive post-figure opener 'As shown in Figure' ({as_shown_cnt}x >= 5; vary lead-in syntax)")

        # Sentence length median & >=30w share
        plain_body = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?(?:\{[^}]*\})?", " ", run_body)
        plain_body = re.sub(r"\s+", " ", plain_body)
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", plain_body) if len(re.findall(r"[A-Za-z]+", s)) >= 5]
        if len(sents) >= 20:
            lens = [len(re.findall(r"[A-Za-z0-9]+", s)) for s in sents]
            med_len = statistics.median(lens)
            long_pct = 100.0 * sum(1 for L in lens if L >= 30) / len(lens)
            if med_len > 26.0 or long_pct > 40.0:
                warnings.append(
                    f"Heavy uniform sentence cadence (median={med_len:.1f}w, >=30w share={long_pct:.0f}%; O-prize norm median ~21w)"
                )

    # 10d. Back-to-back figures without intervening prose transition (Rule 7)
    for b2b in re.finditer(r"\\end\{figure\}([\s\S]*?)\\begin\{figure\}", doc_body):
        gap = re.sub(r"\\(?:clearpage|FloatBarrier|newpage|vspace\{[^}]*\}|noindent)\b", "", b2b.group(1)).strip()
        if len(gap) < 20:
            warnings.append("Back-to-back figure environments with no intervening prose transition")
            break

    return errors, warnings


def audit_compiled_pdf(
    pdf_path: str,
    tex_path: Optional[str] = None,
    max_main_pages: int = 25,
) -> Tuple[List[str], List[str], dict]:
    import numpy as np
    import pymupdf

    errors: List[str] = []
    warnings: List[str] = []
    doc = pymupdf.open(pdf_path)
    total_pages = len(doc)

    # Identify post-cap References and Report on Use of AI pages (excluded from 25-page main cap per COMAP policy)
    refs_start = None
    ai_start = None
    for idx in range(2, total_pages):
        pg = doc[idx]
        p_h = pg.rect.height
        blocks = sorted(pg.get_text("blocks"), key=lambda b: (b[1], b[0]))
        body_blocks = [
            b[4].strip()
            for b in blocks
            if b[1] >= p_h * 0.06 and b[4].strip() and not re.match(r"(?i)^team\s*#", b[4].strip())
        ]
        first_body = body_blocks[0] if body_blocks else ""
        if refs_start is None and re.match(r"(?i)^(?:\d+\.?\s+)?references\b", first_body):
            refs_start = idx + 1
        if ai_start is None:
            if re.match(r"(?i)^(?:[A-Z0-9.]+\s+)?report\s+on\s+use\s+of\s+ai\b", first_body):
                ai_start = idx + 1
            elif idx >= 10 and re.search(r"(?i)report\s+on\s+use\s+of\s+ai", pg.get_text("text")):
                ai_start = idx + 1

    post_cap_candidates = [p for p in (refs_start, ai_start) if p is not None]
    pdf_main_pages = (min(post_cap_candidates) - 1) if post_cap_candidates else total_pages
    main_pages = pdf_main_pages

    # Cross-check against sibling .aux LastMainPage: catch off-by-one running-header spills as Tier-1 errors
    aux_candidates = []
    if tex_path:
        aux_candidates.append(os.path.splitext(os.path.abspath(tex_path))[0] + ".aux")
    aux_candidates.append(os.path.splitext(os.path.abspath(pdf_path))[0] + ".aux")
    aux_last_main = None
    for aux_p in aux_candidates:
        if os.path.isfile(aux_p):
            aux_txt = open(aux_p, encoding="utf-8", errors="ignore").read()
            lm = re.search(r"\\newlabel\{LastMainPage\}\{\{[^}]*\}\{(\d+)\}", aux_txt)
            if lm:
                aux_last_main = int(lm.group(1))
                break
    if aux_last_main is None and pdf_main_pages >= 2:
        # Fallback when .aux has been cleaned: parse 'Page X of N' running header directly from compiled PDF
        hdr_totals = []
        for idx in range(1, min(total_pages, pdf_main_pages)):
            m_hdr = re.search(r"\bPage\s+\d+\s+of\s+(\d+)\b", doc[idx].get_text("text"))
            if m_hdr:
                hdr_totals.append(int(m_hdr.group(1)))
        if hdr_totals:
            aux_last_main = Counter(hdr_totals).most_common(1)[0][0]
    if aux_last_main is not None:
        if aux_last_main != pdf_main_pages:
            errors.append(
                f"LastMainPage running-header mismatch: header/aux records LastMainPage={aux_last_main} "
                f"vs compiled PDF main_pages={pdf_main_pages} "
                f"(place \\phantomsection\\label{{LastMainPage}} inside final line of closing mcmmemo or before \\clearpage)"
            )
        if aux_last_main > main_pages:
            main_pages = aux_last_main

    if main_pages > max_main_pages:
        errors.append(f"Main paper has {main_pages} pages, exceeding the {max_main_pages}-page MCM/ICM ceiling")

    p1_txt = doc[0].get_text("text")
    if "Summary" not in p1_txt or "Keywords" not in p1_txt:
        errors.append("Page 1 Summary Sheet missing 'Summary' or 'Keywords' (check Page 1 overflow onto Page 2)")
    if total_pages > 1:
        p2_txt = doc[1].get_text("text")
        if "Contents" not in p2_txt:
            warnings.append("Page 2 does not start with 'Contents' (verify Summary Sheet did not spill onto Page 2)")

    unresolved_pages = []
    sparse_warn = []
    sparse_err = []
    float_only_pages = []
    orphan_heading_pages = []
    eq_tag_wrap_pages = []
    cap_start_re = re.compile(r"^(?:Figure|Table|Algorithm)\s+\d+\s*:")
    tab_cap_re = re.compile(r"^Table\s+\d+\s*:")
    note_start_re = re.compile(r"(?i)^(?:Note|Notes|Source)\s*:")
    eq_tag_re = re.compile(r"^\(\d+[a-z]?\)$")
    for idx in range(total_pages):
        t = doc[idx].get_text("text")
        if "??" in t or "[?]" in t:
            unresolved_pages.append(idx + 1)
        if 2 <= idx < pdf_main_pages:
            pg = doc[idx]
            p_w, p_h = pg.rect.width, pg.rect.height
            n_imgs = len(pg.get_images())
            img_rects = []
            for im in pg.get_images():
                try:
                    img_rects.extend(pg.get_image_rects(im[0]))
                except Exception:
                    pass
            hrules_y: List[float] = []
            for drw in pg.get_drawings():
                r_box = drw.get("rect")
                if r_box and r_box.width > p_w * 0.45 and r_box.height <= 3.0 and p_h * 0.08 < r_box.y0 < p_h * 0.94:
                    hrules_y.append(float(r_box.y0))
            hrules_y.sort()

            # Extract text lines from PyMuPDF dict for accurate row merging and equation-tag geometry
            pdict = pg.get_text("dict")
            raw_lines: List[Tuple[Tuple[float, float, float, float], str, float]] = []
            for blk in pdict.get("blocks", []):
                if blk.get("type") != 0:
                    continue
                for ln in blk.get("lines", []):
                    ltxt = "".join(sp.get("text", "") for sp in ln.get("spans", [])).strip()
                    if not ltxt:
                        continue
                    bb = ln["bbox"]
                    if bb[1] < p_h * 0.06 or bb[3] > p_h * 0.94:
                        continue
                    if re.match(r"(?i)^(?:team\s*#|page\s+\d+\s+of\s+\d+)$", ltxt):
                        continue
                    max_sz = max((float(sp.get("size", 10.0)) for sp in ln.get("spans", [])), default=10.0)
                    raw_lines.append(((float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3])), ltxt, max_sz))

            # Merge lines sharing the same visual baseline row (prevents inline math fragmentation)
            body_lines = [ln for ln in raw_lines if ln[0][1] >= p_h * 0.08]
            body_lines.sort(key=lambda item: (item[0][1], item[0][0]))
            visual_rows: List[dict] = []
            for bb, ltxt, lsz in body_lines:
                cy = 0.5 * (bb[1] + bb[3])
                if visual_rows and abs(cy - visual_rows[-1]["cy"]) <= 4.0:
                    vr = visual_rows[-1]
                    vr["items"].append((bb[0], ltxt))
                    vr["x0"] = min(vr["x0"], bb[0])
                    vr["x1"] = max(vr["x1"], bb[2])
                    vr["y0"] = min(vr["y0"], bb[1])
                    vr["y1"] = max(vr["y1"], bb[3])
                    vr["sz"] = max(vr["sz"], lsz)
                else:
                    visual_rows.append(
                        {
                            "x0": bb[0],
                            "y0": bb[1],
                            "x1": bb[2],
                            "y1": bb[3],
                            "cy": cy,
                            "sz": lsz,
                            "items": [(bb[0], ltxt)],
                        }
                    )
            for vr in visual_rows:
                vr["items"].sort(key=lambda item: item[0])
                vr["text"] = " ".join(item[1] for item in vr["items"]).strip()

            # 1. Rendered equation-tag wrap / collision detector
            for i_ln, (bb, ltxt, _) in enumerate(raw_lines):
                if not eq_tag_re.match(ltxt) or bb[0] <= p_w * 0.78:
                    continue
                tag_cy = 0.5 * (bb[1] + bb[3])
                same_band_eq = False
                same_band_prose = False
                for j_ln, (b2, t2, _) in enumerate(raw_lines):
                    if j_ln == i_ln:
                        continue
                    ov = min(bb[3], b2[3]) - max(bb[1], b2[1])
                    if ov > 3.5 and b2[2] < bb[0] + 2.0 and (b2[1] - 1.5 <= tag_cy <= b2[3] + 1.5):
                        if b2[0] < p_w * 0.25 and (b2[2] - b2[0]) > p_w * 0.55 and len(re.findall(r"\b[a-z]{3,}\b", t2)) >= 4:
                            same_band_prose = True
                        else:
                            same_band_eq = True
                next_prose_rows = [
                    (vr["y0"] - bb[3], vr)
                    for vr in visual_rows
                    if vr["y0"] >= bb[1] + 2.0
                    and vr["x0"] < p_w * 0.16
                    and (
                        len(re.findall(r"\b[a-z]{3,}\b", vr["text"])) >= 3
                        or bool(
                            re.match(
                                r"^(?:where|with|and|for|subject|here|while|table|figure|algorithm|equation|in\s+which|such\s+that)\b",
                                vr["text"],
                                re.I,
                            )
                        )
                    )
                ]
                next_prose_rows.sort(key=lambda item: item[0])
                gap_below = next_prose_rows[0][0] if next_prose_rows else 999.0
                wide_above_close = any(
                    0.0 <= bb[1] - b2[3] <= 4.0 and (b2[2] - b2[0]) > p_w * 0.45
                    for j_ln, (b2, _, _) in enumerate(raw_lines)
                    if j_ln != i_ln
                )
                if (not same_band_eq and gap_below < 4.0) or (same_band_prose and wide_above_close):
                    eq_tag_wrap_pages.append(f"P{idx + 1}{ltxt}(gap={gap_below:.1f}pt)")

            # 2. Upgraded float-only page detector (distinguishes true body prose from tables, captions, and footnotes)
            float_cap_cnt = 0
            table_cap_ys: List[float] = []
            cap_or_note_rows: Set[int] = set()
            for ri, vr in enumerate(visual_rows):
                rtxt = vr["text"]
                if cap_start_re.match(rtxt):
                    float_cap_cnt += 1
                    cap_or_note_rows.add(ri)
                    if tab_cap_re.match(rtxt):
                        table_cap_ys.append(vr["y0"])
                    rj = ri + 1
                    while rj < len(visual_rows):
                        dy = visual_rows[rj]["y0"] - visual_rows[rj - 1]["y1"]
                        if dy > 6.5 or visual_rows[rj]["sz"] > vr["sz"] + 0.6:
                            break
                        if cap_start_re.match(visual_rows[rj]["text"]) or note_start_re.match(visual_rows[rj]["text"]):
                            break
                        if any(visual_rows[rj - 1]["y1"] - 1.0 <= ry <= visual_rows[rj]["y0"] + 1.0 for ry in hrules_y):
                            break
                        cap_or_note_rows.add(rj)
                        rj += 1
                elif note_start_re.match(rtxt):
                    cap_or_note_rows.add(ri)
                    rj = ri + 1
                    while rj < len(visual_rows):
                        dy = visual_rows[rj]["y0"] - visual_rows[rj - 1]["y1"]
                        if dy > 6.5 or visual_rows[rj]["sz"] > vr["sz"] + 0.6:
                            break
                        if cap_start_re.match(visual_rows[rj]["text"]):
                            break
                        cap_or_note_rows.add(rj)
                        rj += 1

            table_zones: List[Tuple[float, float]] = []
            for ty in table_cap_ys:
                cand_rules = [ry for ry in hrules_y if ry >= ty]
                if len(cand_rules) >= 2:
                    top_r = cand_rules[0]
                    next_caps = [vr["y0"] for vr in visual_rows if vr["y0"] > top_r + 10.0 and cap_start_re.match(vr["text"])]
                    cap_ceil = min(next_caps) if next_caps else p_h
                    z_rules = [ry for ry in cand_rules if ry < cap_ceil]
                    if len(z_rules) >= 2:
                        table_zones.append((top_r - 2.0, z_rules[-1] + 4.0))

            true_prose_words = 0
            for ri, vr in enumerate(visual_rows):
                if ri in cap_or_note_rows:
                    continue
                if any(z0 <= vr["cy"] <= z1 for z0, z1 in table_zones):
                    continue
                if any(
                    ir.y0 - 2.0 <= vr["cy"] <= ir.y1 + 2.0 and ir.x0 - 2.0 <= vr["x0"] and vr["x1"] <= ir.x1 + 2.0
                    for ir in img_rects
                ):
                    continue
                row_words = re.findall(r"[A-Za-z]{2,}", vr["text"])
                if len(row_words) >= 3 or (vr["x1"] - vr["x0"]) >= p_w * 0.45:
                    true_prose_words += len(row_words)

            if (float_cap_cnt >= 2 or (float_cap_cnt >= 1 and n_imgs >= 1 and len(table_zones) >= 1)) and true_prose_words < 25:
                float_only_pages.append(f"P{idx + 1}({float_cap_cnt}floats,{true_prose_words}w)")

            # 3. Orphaned bottom-of-page section/subsection heading detector
            body_blocks_sorted = []
            for blk in pg.get_text("blocks"):
                b_y0, b_y1, b_txt = blk[1], blk[3], blk[4].strip()
                if not b_txt:
                    continue
                first_ln = b_txt.splitlines()[0].strip()
                if b_y0 < p_h * 0.08 or b_y0 > p_h * 0.94 or re.match(r"(?i)^(?:team\s*#|page\s+\d+\s+of\s+\d+)$", first_ln):
                    continue
                body_blocks_sorted.append((b_y0, b_y1, b_txt))
            if body_blocks_sorted:
                body_blocks_sorted.sort(key=lambda x: x[0])
                last_y0, _, last_txt = body_blocks_sorted[-1]
                last_lines = [ln.strip() for ln in last_txt.splitlines() if ln.strip()]
                if (
                    last_y0 > p_h * 0.85
                    and len(last_lines) == 1
                    and len(last_lines[0].split()) <= 12
                    and not last_lines[0].endswith(".")
                    and re.match(r"^\d+(?:\.\d+)*\s+[A-Z][^\n]{2,70}$", last_lines[0])
                ):
                    orphan_heading_pages.append(f"P{idx + 1}('{last_lines[0][:34]}')")

            pix = doc[idx].get_pixmap(dpi=36)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            gray = arr.mean(axis=2)
            body = gray[int(pix.height * 0.10):int(pix.height * 0.92), :]
            ink_rows = np.where((body < 245).any(axis=1))[0]
            vfill = 100.0 * (ink_rows.max() / body.shape[0]) if len(ink_rows) else 0.0
            if idx < pdf_main_pages - 1:
                if vfill < 45.0:
                    sparse_err.append(f"P{idx + 1}({vfill:.0f}%)")
                elif vfill < 58.0:
                    sparse_warn.append(f"P{idx + 1}({vfill:.0f}%)")
            elif vfill < 45.0:
                sparse_warn.append(f"P{idx + 1}_final({vfill:.0f}%)")
    if unresolved_pages:
        errors.append(f"Compiled PDF contains unresolved '??' or '[?]' markers on pages: {unresolved_pages}")
    if sparse_err:
        errors.append(f"Severe sparse body page(s) (<45% vertical fill): {sparse_err}")
    if sparse_warn:
        warnings.append(f"Body pages with >42% empty bottom whitespace (tighten floats/breaks): {sparse_warn}")
    if float_only_pages:
        warnings.append(
            f"Float-only consecutive float page(s) (<25 true prose words; insert prose transition): {float_only_pages}"
        )
    if eq_tag_wrap_pages:
        warnings.append(
            f"Rendered equation tag wrapped onto dropped line crowding prose (split wide equation across 2 lines): {eq_tag_wrap_pages}"
        )
    if orphan_heading_pages:
        warnings.append(
            f"Orphaned section/subsection heading at bottom of page (add \\needspace{{4\\baselineskip}} or tighten preceding float): {orphan_heading_pages}"
        )

    doc.close()
    stats = {
        "total_pages": total_pages,
        "main_pages": pdf_main_pages,
        "max_main_pages": max_main_pages,
        "aux_last_main": aux_last_main,
        "refs_start": refs_start,
        "ai_report_start": ai_start,
        "sparse_pages": sparse_err + sparse_warn,
        "float_only_pages": float_only_pages,
        "eq_tag_wrap_pages": eq_tag_wrap_pages,
        "orphan_heading_pages": orphan_heading_pages,
    }
    return errors, warnings, stats


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit MCM/ICM LaTeX paper and compiled PDF across Problems A-F.")
    ap.add_argument("tex_path", help="Path to paper .tex source")
    ap.add_argument("--pdf", default=None, help="Optional path to compiled .pdf")
    ap.add_argument("--track", default="A", choices=["A", "B", "C", "D", "E", "F"], help="MCM/ICM Problem Track (A-F)")
    ap.add_argument("--expect-memo", action="store_true", help="Require standalone Memo/Letter/Article when prompted")
    ap.add_argument("--results", default=None, help="Optional path to results.json for numeric consistency verification")
    ap.add_argument("--verified-refs", default=None, help="Path to verified_refs.json manifest")
    ap.add_argument("--figure-manifest", default=None, help="Path to figure_manifest.json manifest")
    ap.add_argument("--contest-year", type=int, default=None, help="Optional 4-digit contest/manuscript year for temporal anachronism audit")
    ap.add_argument("--max-main-pages", type=int, default=25, help="Maximum allowed main solution pages excluding post-cap References/AI Report (default: 25)")
    ap.add_argument("--docx", default=None, help="Optional path to exported Word (.docx) draft (or 'auto' for sibling <stem>_draft.docx)")
    args = ap.parse_args()

    errors, warnings = audit_tex_source(
        args.tex_path,
        args.track,
        expect_memo=args.expect_memo,
        verified_refs_path=args.verified_refs,
        figure_manifest_path=args.figure_manifest,
        results_path=args.results,
        contest_year=args.contest_year,
    )
    pdf_stats = {}
    if args.pdf and os.path.exists(args.pdf):
        pe, pw, pdf_stats = audit_compiled_pdf(
            args.pdf,
            tex_path=args.tex_path,
            max_main_pages=args.max_main_pages,
        )
        errors.extend(pe)
        warnings.extend(pw)

    docx_stats = {}
    if args.docx:
        if args.docx.strip().lower() == "auto":
            stem_p = os.path.splitext(os.path.abspath(args.tex_path))[0]
            docx_target = f"{stem_p}_draft.docx"
        else:
            docx_target = args.docx
        raw_tex_for_docx = strip_comments(open(args.tex_path, encoding="utf-8", errors="ignore").read())
        has_disp_eqs = _tex_has_display_equations(raw_tex_for_docx)
        de, dw, docx_stats = audit_docx_draft(docx_target, expect_display_eqs=has_disp_eqs)
        errors.extend(de)
        warnings.extend(dw)

    docx_suffix = f" | DOCX={docx_stats}" if docx_stats else ""
    print(f"[PAPER AUDIT] {os.path.basename(args.tex_path)} (Track {args.track}) | PDF={pdf_stats}{docx_suffix}")
    for w in warnings:
        print(f"  [WARN] {w}")
    for e in errors:
        print(f"  [FAIL] {e}")

    if errors:
        print(f"[RESULT] FAILED with {len(errors)} error(s) and {len(warnings)} warning(s).")
        return 1
    print(f"[RESULT] PASSED with 0 errors and {len(warnings)} warning(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
