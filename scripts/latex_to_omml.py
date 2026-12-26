#!/usr/bin/env python3
"""Pure-Python LaTeX Math to Microsoft Word Office Math Markup Language (OMML) Converter.

Implements a recursive-descent LaTeX math tokenizer, AST parser, and ECMA-376
compliant OMML XML builder using Python 3.9+ stdlib and `lxml` only (zero
external binaries such as Pandoc required).

Public API:
  - `MATH_NS`, `WORD_NS`
  - `latex_to_omath(expr: str) -> lxml.etree._Element`
  - `latex_to_omath_para(expr: str) -> lxml.etree._Element`
  - `split_display_equations(block: str) -> List[Tuple[str, bool]]`
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Sequence, Tuple

from lxml import etree

MATH_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"
_NSMAP = {"m": MATH_NS, "w": WORD_NS}

# Safe Unicode punctuation and prime constants via decimal chr()
_EN_DASH = chr(8211)
_EM_DASH = chr(8212)
_DOUBLE_VERT = chr(8214)
_DAGGER = chr(8224)
_DDAGGER = chr(8225)
_BULLET = chr(8226)
_ELLIPSIS = chr(8230)
_PRIME = chr(8242)
_DPRIME = chr(8243)
_TPRIME = chr(8244)
_ZWSP = "\u200b"

# Symbol map: LaTeX command -> Unicode character
SYMBOL_MAP: Dict[str, str] = {
    # Lowercase Greek
    r"\alpha": "\u03b1",
    r"\beta": "\u03b2",
    r"\gamma": "\u03b3",
    r"\delta": "\u03b4",
    r"\epsilon": "\u03f5",
    r"\varepsilon": "\u03b5",
    r"\zeta": "\u03b6",
    r"\eta": "\u03b7",
    r"\theta": "\u03b8",
    r"\vartheta": "\u03d1",
    r"\iota": "\u03b9",
    r"\kappa": "\u03ba",
    r"\varkappa": "\u03f0",
    r"\lambda": "\u03bb",
    r"\mu": "\u03bc",
    r"\nu": "\u03bd",
    r"\xi": "\u03be",
    r"\pi": "\u03c0",
    r"\varpi": "\u03d6",
    r"\rho": "\u03c1",
    r"\varrho": "\u03f1",
    r"\sigma": "\u03c3",
    r"\varsigma": "\u03c2",
    r"\tau": "\u03c4",
    r"\upsilon": "\u03c5",
    r"\phi": "\u03d5",
    r"\varphi": "\u03c6",
    r"\chi": "\u03c7",
    r"\psi": "\u03c8",
    r"\omega": "\u03c9",
    # Uppercase Greek
    r"\Gamma": "\u0393",
    r"\Delta": "\u0394",
    r"\Theta": "\u0398",
    r"\Lambda": "\u039b",
    r"\Xi": "\u039e",
    r"\Pi": "\u03a0",
    r"\Sigma": "\u03a3",
    r"\Upsilon": "\u03a5",
    r"\Phi": "\u03a6",
    r"\Psi": "\u03a8",
    r"\Omega": "\u03a9",
    # Arrows
    r"\to": "\u2192",
    r"\rightarrow": "\u2192",
    r"\gets": "\u2190",
    r"\leftarrow": "\u2190",
    r"\leftrightarrow": "\u2194",
    r"\Rightarrow": "\u21d2",
    r"\implies": "\u21d2",
    r"\Leftarrow": "\u21d0",
    r"\Leftrightarrow": "\u21d4",
    r"\iff": "\u21d4",
    r"\mapsto": "\u21a6",
    r"\longrightarrow": "\u27f6",
    r"\longleftarrow": "\u27f5",
    r"\longleftrightarrow": "\u27f7",
    r"\Longrightarrow": "\u27f9",
    r"\Longleftarrow": "\u27f8",
    r"\Longleftrightarrow": "\u27fa",
    r"\uparrow": "\u2191",
    r"\downarrow": "\u2193",
    r"\updownarrow": "\u2195",
    r"\Uparrow": "\u21d1",
    r"\Downarrow": "\u21d3",
    r"\nearrow": "\u2197",
    r"\searrow": "\u2198",
    r"\swarrow": "\u2199",
    r"\nwarrow": "\u2196",
    r"\hookrightarrow": "\u21aa",
    r"\hookleftarrow": "\u21a9",
    r"\rightharpoonup": "\u21c0",
    r"\rightharpoondown": "\u21c1",
    # Relations
    r"\le": "\u2264",
    r"\leq": "\u2264",
    r"\leqslant": "\u2264",
    r"\ge": "\u2265",
    r"\geq": "\u2265",
    r"\geqslant": "\u2265",
    r"\ne": "\u2260",
    r"\neq": "\u2260",
    r"\approx": "\u2248",
    r"\equiv": "\u2261",
    r"\sim": "\u223c",
    r"\simeq": "\u2243",
    r"\cong": "\u2245",
    r"\propto": "\u221d",
    r"\in": "\u2208",
    r"\notin": "\u2209",
    r"\ni": "\u220b",
    r"\subset": "\u2282",
    r"\subseteq": "\u2286",
    r"\supset": "\u2283",
    r"\supseteq": "\u2287",
    r"\nsubseteq": "\u2288",
    r"\ll": "\u226a",
    r"\gg": "\u226b",
    r"\prec": "\u227a",
    r"\preceq": "\u227c",
    r"\succ": "\u227b",
    r"\succeq": "\u227d",
    r"\perp": "\u22a5",
    r"\parallel": "\u2225",
    r"\mid": "\u2223",
    r"\nmid": "\u2224",
    r"\models": "\u22a8",
    r"\vdash": "\u22a2",
    r"\dashv": "\u22a3",
    r"\asymp": "\u224d",
    r"\doteq": "\u2250",
    r"\triangleq": "\u225c",
    r"\coloneqq": "\u2254",
    r"\eqqcolon": "\u2255",
    r"\bowtie": "\u22c8",
    # Binary operators and misc math symbols
    r"\pm": "\u00b1",
    r"\mp": "\u2213",
    r"\times": "\u00d7",
    r"\cdot": "\u22c5",
    r"\div": "\u00f7",
    r"\ast": "\u2217",
    r"\star": "\u22c6",
    r"\circ": "\u2218",
    r"\bullet": _BULLET,
    r"\oplus": "\u2295",
    r"\ominus": "\u2296",
    r"\otimes": "\u2297",
    r"\oslash": "\u2298",
    r"\odot": "\u2299",
    r"\dagger": _DAGGER,
    r"\ddagger": _DDAGGER,
    r"\setminus": "\u2216",
    r"\smallsetminus": "\u2216",
    r"\cup": "\u222a",
    r"\cap": "\u2229",
    r"\sqcup": "\u2294",
    r"\sqcap": "\u2293",
    r"\vee": "\u2228",
    r"\lor": "\u2228",
    r"\wedge": "\u2227",
    r"\land": "\u2227",
    r"\neg": "\u00ac",
    r"\lnot": "\u00ac",
    r"\partial": "\u2202",
    r"\nabla": "\u2207",
    r"\infty": "\u221e",
    r"\forall": "\u2200",
    r"\exists": "\u2203",
    r"\nexists": "\u2204",
    r"\emptyset": "\u2205",
    r"\varnothing": "\u2205",
    r"\aleph": "\u2135",
    r"\hbar": "\u210f",
    r"\ell": "\u2113",
    r"\imath": "\u0131",
    r"\jmath": "\u0237",
    r"\wp": "\u2118",
    r"\Re": "\u211c",
    r"\Im": "\u2111",
    r"\top": "\u22a4",
    r"\bot": "\u22a5",
    r"\angle": "\u2220",
    r"\triangle": "\u25b3",
    r"\triangledown": "\u25bd",
    r"\square": "\u25a1",
    r"\Box": "\u25a1",
    r"\diamond": "\u22c4",
    r"\prime": _PRIME,
    r"\degree": "\u00b0",
    r"\ldots": _ELLIPSIS,
    r"\dots": _ELLIPSIS,
    r"\dotsc": _ELLIPSIS,
    r"\dotsb": "\u22ef",
    r"\dotsm": "\u22ef",
    r"\cdots": "\u22ef",
    r"\vdots": "\u22ee",
    r"\ddots": "\u22f1",
    r"\because": "\u2235",
    r"\therefore": "\u2234",
    r"\surd": "\u221a",
    r"\flat": "\u266d",
    r"\natural": "\u266e",
    r"\sharp": "\u266f",
    r"\checkmark": "\u2713",
    r"\colon": ":",
    # Delimiter symbols used standalone
    r"\lceil": "\u2308",
    r"\rceil": "\u2309",
    r"\lfloor": "\u230a",
    r"\rfloor": "\u230b",
    r"\langle": "\u27e8",
    r"\rangle": "\u27e9",
    r"\lvert": "|",
    r"\rvert": "|",
    r"\vert": "|",
    r"\lVert": _DOUBLE_VERT,
    r"\rVert": _DOUBLE_VERT,
    r"\Vert": _DOUBLE_VERT,
    r"\lbrace": "{",
    r"\rbrace": "}",
    r"\backslash": "\\",
    # Escaped literals
    r"\{": "{",
    r"\}": "}",
    r"\|": _DOUBLE_VERT,
    r"\%": "%",
    r"\_": "_",
    r"\&": "&",
    r"\$": "$",
    r"\#": "#",
}

NARY_MAP: Dict[str, str] = {
    r"\sum": "\u2211",
    r"\prod": "\u220f",
    r"\coprod": "\u2210",
    r"\int": "\u222b",
    r"\iint": "\u222c",
    r"\iiint": "\u222d",
    r"\oint": "\u222e",
    r"\bigcup": "\u22c3",
    r"\bigcap": "\u22c2",
    r"\bigvee": "\u22c1",
    r"\bigwedge": "\u22c0",
    r"\bigoplus": "\u2a01",
    r"\bigotimes": "\u2a02",
    r"\bigsqcup": "\u2a06",
    r"\bigodot": "\u2a00",
}

UPRIGHT_FUNCS: Dict[str, str] = {
    r"\sin": "sin",
    r"\cos": "cos",
    r"\tan": "tan",
    r"\cot": "cot",
    r"\sec": "sec",
    r"\csc": "csc",
    r"\arcsin": "arcsin",
    r"\arccos": "arccos",
    r"\arctan": "arctan",
    r"\sinh": "sinh",
    r"\cosh": "cosh",
    r"\tanh": "tanh",
    r"\coth": "coth",
    r"\exp": "exp",
    r"\ln": "ln",
    r"\log": "log",
    r"\lg": "lg",
    r"\min": "min",
    r"\max": "max",
    r"\arg": "arg",
    r"\lim": "lim",
    r"\limsup": "lim sup",
    r"\liminf": "lim inf",
    r"\det": "det",
    r"\dim": "dim",
    r"\ker": "ker",
    r"\deg": "deg",
    r"\gcd": "gcd",
    r"\Pr": "Pr",
    r"\sup": "sup",
    r"\inf": "inf",
    r"\hom": "hom",
    r"\mod": "mod",
    r"\bmod": "mod",
    r"\diag": "diag",
    r"\sign": "sign",
    r"\tr": "tr",
    r"\rank": "rank",
    r"\Var": "Var",
    r"\Cov": "Cov",
}

LIMIT_FUNCS = {r"\lim", r"\limsup", r"\liminf", r"\min", r"\max", r"\sup", r"\inf"}

ACCENT_MAP: Dict[str, str] = {
    r"\hat": "\u0302",
    r"\widehat": "\u0302",
    r"\bar": "\u0304",
    r"\tilde": "\u0303",
    r"\widetilde": "\u0303",
    r"\vec": "\u20d7",
    r"\dot": "\u0307",
    r"\ddot": "\u0308",
    r"\check": "\u030c",
    r"\breve": "\u0306",
    r"\acute": "\u0301",
    r"\grave": "\u0300",
}

SPACE_CMDS: Dict[str, str] = {
    r"\,": " ",
    r"\;": " ",
    r"\:": " ",
    r"\ ": " ",
    r"\enspace": " ",
    r"\thinspace": " ",
    r"\medspace": " ",
    r"\thickspace": " ",
    r"\quad": "  ",
    r"\qquad": "    ",
}

STRIP_NOARG_CMDS = {
    r"\displaystyle",
    r"\textstyle",
    r"\scriptstyle",
    r"\scriptscriptstyle",
    r"\limits",
    r"\nolimits",
    r"\notag",
    r"\nonumber",
    r"\bigl",
    r"\bigr",
    r"\Bigl",
    r"\Bigr",
    r"\biggl",
    r"\biggr",
    r"\Biggl",
    r"\Biggr",
    r"\big",
    r"\Big",
    r"\bigg",
    r"\Bigg",
    r"\bigm",
    r"\Bigm",
    r"\biggm",
    r"\Biggm",
    r"\!",
    r"\allowbreak",
    r"\linebreak",
    r"\nobreak",
    r"\mathstrut",
    r"\strut",
    r"\lefteqn",
    r"\middle",
    r"\mathopen",
    r"\mathclose",
    r"\mathbin",
    r"\mathrel",
    r"\mathord",
    r"\mathop",
    r"\mathpunct",
    r"\small",
    r"\footnotesize",
    r"\normalsize",
    r"\large",
    r"\Large",
    r"\scriptsize",
    r"\tiny",
    r"\centering",
    r"\noindent",
}

DROP_ONEARG_CMDS = {
    r"\label",
    r"\tag",
    r"\phantom",
    r"\hphantom",
    r"\vphantom",
    r"\hspace",
    r"\vspace",
    r"\mspace",
    r"\color",
    r"\kern",
}

STYLE_CMDS: Dict[str, Tuple[Optional[bool], Optional[str], Optional[str]]] = {
    r"\mathrm": (True, None, None),
    r"\operatorname": (True, None, None),
    r"\mathbf": (None, None, "b"),
    r"\boldsymbol": (None, None, "b"),
    r"\bm": (None, None, "b"),
    r"\textbf": (None, None, "b"),
    r"\mathcal": (None, "script", None),
    r"\mathscr": (None, "script", None),
    r"\mathbb": (None, "double-struck", "p"),
    r"\mathfrak": (None, "fraktur", None),
    r"\mathsf": (None, "sans-serif", "p"),
    r"\textsf": (None, "sans-serif", "p"),
    r"\mathtt": (None, "monospace", "p"),
    r"\texttt": (None, "monospace", "p"),
    r"\mathit": (None, None, "i"),
    r"\textit": (None, None, "i"),
    r"\emph": (None, None, "i"),
}

TEXT_WRAPPER_CMDS = {r"\text", r"\textrm", r"\textnormal", r"\mbox", r"\hbox"}

DELIM_CHAR_MAP: Dict[str, str] = {
    "(": "(",
    ")": ")",
    "[": "[",
    "]": "]",
    "|": "|",
    "/": "/",
    ".": "",
    r"\{": "{",
    r"\}": "}",
    r"\lbrace": "{",
    r"\rbrace": "}",
    r"\|": _DOUBLE_VERT,
    r"\Vert": _DOUBLE_VERT,
    r"\lVert": _DOUBLE_VERT,
    r"\rVert": _DOUBLE_VERT,
    r"\vert": "|",
    r"\lvert": "|",
    r"\rvert": "|",
    r"\lfloor": "\u230a",
    r"\rfloor": "\u230b",
    r"\lceil": "\u2308",
    r"\rceil": "\u2309",
    r"\langle": "\u27e8",
    r"\rangle": "\u27e9",
    r"\backslash": "\\",
}

NOT_NEGATIONS: Dict[str, str] = {
    "=": "\u2260",
    "<": "\u226e",
    ">": "\u226f",
    r"\in": "\u2209",
    r"\equiv": "\u2262",
    r"\subset": "\u2284",
    r"\subseteq": "\u2288",
    r"\supset": "\u2285",
    r"\supseteq": "\u2289",
    r"\sim": "\u2241",
    r"\approx": "\u2249",
    r"\le": "\u2270",
    r"\leq": "\u2270",
    r"\ge": "\u2271",
    r"\geq": "\u2271",
    r"\parallel": "\u2226",
    r"\mid": "\u2224",
}

MATRIX_ENV_DELIMS: Dict[str, Tuple[str, str, str]] = {
    "cases": ("{", "", "left"),
    "dcases": ("{", "", "left"),
    "rcases": ("", "}", "left"),
    "pmatrix": ("(", ")", "center"),
    "bmatrix": ("[", "]", "center"),
    "Bmatrix": ("{", "}", "center"),
    "vmatrix": ("|", "|", "center"),
    "Vmatrix": (_DOUBLE_VERT, _DOUBLE_VERT, "center"),
    "matrix": ("", "", "center"),
    "smallmatrix": ("", "", "center"),
    "array": ("", "", "center"),
}

ALIGN_ENVS = {
    "aligned",
    "split",
    "gathered",
    "align",
    "align*",
    "gather",
    "gather*",
    "multline",
    "multline*",
    "eqnarray",
    "eqnarray*",
}

_NARY_STOP_CHARS = {"+", "-", "=", "<", ">", ",", ";", ")", "]", "}"}
_NARY_STOP_CMDS = {
    r"\pm",
    r"\mp",
    r"\le",
    r"\leq",
    r"\leqslant",
    r"\ge",
    r"\geq",
    r"\geqslant",
    r"\ne",
    r"\neq",
    r"\approx",
    r"\equiv",
    r"\sim",
    r"\simeq",
    r"\cong",
    r"\propto",
    r"\in",
    r"\notin",
    r"\subset",
    r"\subseteq",
    r"\supset",
    r"\supseteq",
    r"\to",
    r"\rightarrow",
    r"\leftarrow",
    r"\leftrightarrow",
    r"\Rightarrow",
    r"\Leftarrow",
    r"\Leftrightarrow",
    r"\implies",
    r"\iff",
    r"\mapsto",
    r"\ll",
    r"\gg",
    r"\right",
    r"\end",
}


# ---------------------------------------------------------------------------
# AST Node definitions
# ---------------------------------------------------------------------------

class _Node:
    pass


@dataclass
class RunNode(_Node):
    text: str
    nor: bool = False
    scr: Optional[str] = None
    sty: Optional[str] = None


@dataclass
class SeqNode(_Node):
    items: List[_Node]


@dataclass
class FracNode(_Node):
    num: _Node
    den: _Node
    no_bar: bool = False


@dataclass
class ScriptNode(_Node):
    base: _Node
    sub: Optional[_Node] = None
    sup: Optional[_Node] = None


@dataclass
class NaryNode(_Node):
    op_char: str
    sub: Optional[_Node] = None
    sup: Optional[_Node] = None
    operand: Optional[_Node] = None


@dataclass
class RadNode(_Node):
    radicand: _Node
    deg: Optional[_Node] = None


@dataclass
class DelimNode(_Node):
    beg: str
    end: str
    body: _Node


@dataclass
class MatrixNode(_Node):
    rows: List[List[_Node]]
    align: str = "center"


@dataclass
class EqArrNode(_Node):
    rows: List[_Node]


@dataclass
class AccentNode(_Node):
    chr_val: str
    base: _Node


@dataclass
class BarNode(_Node):
    pos: str
    base: _Node


@dataclass
class GroupChrNode(_Node):
    chr_val: str
    pos: str
    base: _Node


@dataclass
class LimNode(_Node):
    base: _Node
    lim: _Node
    is_upper: bool = False


@dataclass
class StyleNode(_Node):
    body: _Node
    nor: Optional[bool] = None
    scr: Optional[str] = None
    sty: Optional[str] = None


# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------

Token = Tuple[str, str]


def _tokenize(expr: str) -> List[Token]:
    """Tokenize a LaTeX math string into fine-grained parser tokens."""
    tokens: List[Token] = []
    n = len(expr)
    i = 0
    while i < n:
        ch = expr[i]
        if ch in " \t\r\n":
            j = i + 1
            while j < n and expr[j] in " \t\r\n":
                j += 1
            tokens.append(("SPACE", " "))
            i = j
            continue
        if ch == "%":
            # Strip inline LaTeX comments inside math
            j = expr.find("\n", i)
            i = n if j == -1 else j + 1
            continue
        if ch == "\\":
            if i + 1 >= n:
                i += 1
                continue
            nxt = expr[i + 1]
            if nxt == "\\":
                # Line break \\ (optionally followed by * and [spacing])
                i += 2
                if i < n and expr[i] == "*":
                    i += 1
                j = i
                while j < n and expr[j] in " \t":
                    j += 1
                if j < n and expr[j] == "[":
                    end_b = expr.find("]", j + 1)
                    if end_b != -1 and (end_b - j) <= 24:
                        i = end_b + 1
                tokens.append(("NEWLINE", r"\\"))
                continue
            if nxt.isalpha():
                j = i + 2
                while j < n and expr[j].isalpha():
                    j += 1
                tokens.append(("CMD", expr[i:j]))
                i = j
                continue
            # Single-character control symbol (\{, \}, \,, \;, \:, \!, \ , \|, \%, \_, \&, \$, \#)
            tokens.append(("CMD", "\\" + nxt))
            i += 2
            continue
        if ch == "{":
            tokens.append(("LBRACE", "{"))
        elif ch == "}":
            tokens.append(("RBRACE", "}"))
        elif ch == "_":
            tokens.append(("SUB", "_"))
        elif ch == "^":
            tokens.append(("SUP", "^"))
        elif ch == "&":
            tokens.append(("AMP", "&"))
        elif ch == "'":
            tokens.append(("PRIME", "'"))
        elif ch == "~":
            tokens.append(("CHAR", " "))
        else:
            tokens.append(("CHAR", ch))
        i += 1
    return tokens


# ---------------------------------------------------------------------------
# Recursive-Descent Parser
# ---------------------------------------------------------------------------

class _MathParser:
    def __init__(self, tokens: List[Token]) -> None:
        self.tokens = tokens
        self.pos = 0
        self.n = len(tokens)

    def _peek(self, offset: int = 0) -> Optional[Token]:
        idx = self.pos + offset
        return self.tokens[idx] if 0 <= idx < self.n else None

    def _next(self) -> Optional[Token]:
        if self.pos < self.n:
            tok = self.tokens[self.pos]
            self.pos += 1
            return tok
        return None

    def _skip_spaces(self) -> None:
        while self.pos < self.n and self.tokens[self.pos][0] == "SPACE":
            self.pos += 1

    def _peek_nonspace(self) -> Optional[Token]:
        j = self.pos
        while j < self.n and self.tokens[j][0] == "SPACE":
            j += 1
        return self.tokens[j] if j < self.n else None

    def _consume_braced_raw(self) -> str:
        """Consume a braced group {...} as literal text preserving spaces."""
        self._skip_spaces()
        tok = self._peek()
        if not tok:
            return ""
        if tok[0] != "LBRACE":
            self._next()
            return tok[1]
        self._next()  # consume '{'
        depth = 1
        parts: List[str] = []
        while self.pos < self.n and depth > 0:
            k, v = self._next()  # type: ignore[misc]
            if k == "LBRACE":
                depth += 1
                parts.append("{")
            elif k == "RBRACE":
                depth -= 1
                if depth > 0:
                    parts.append("}")
            elif k == "SPACE":
                parts.append(" ")
            else:
                parts.append(v)
        return "".join(parts)

    def _consume_optional_bracket(self) -> Optional[List[Token]]:
        """Consume an optional [...] argument if immediately present."""
        self._skip_spaces()
        tok = self._peek()
        if not tok or tok != ("CHAR", "["):
            return None
        self._next()  # consume '['
        depth = 1
        inner: List[Token] = []
        while self.pos < self.n and depth > 0:
            t = self._next()
            assert t is not None
            if t == ("CHAR", "["):
                depth += 1
                inner.append(t)
            elif t == ("CHAR", "]"):
                depth -= 1
                if depth > 0:
                    inner.append(t)
            else:
                inner.append(t)
        return inner

    def _parse_text_group(self) -> _Node:
        """Parse \\text{...} / \\mbox{...} preserving literal spacing and embedded $...$ math."""
        raw = self._consume_braced_raw()
        if not raw:
            return SeqNode([])
        # Clean TeX escapes inside text mode
        cleaned = raw.replace(r"\$", "\x00DOLLAR\x00")
        # If inline math $...$ appears inside \text{...}, split and parse both sides
        if "$" in cleaned:
            nodes: List[_Node] = []
            pieces = re.split(r"\$([^$]+)\$", cleaned)
            for idx, piece in enumerate(pieces):
                if not piece:
                    continue
                piece_restored = piece.replace("\x00DOLLAR\x00", r"\$")
                if idx % 2 == 1:
                    nodes.append(_parse_math_string(piece_restored))
                else:
                    txt = _clean_text_in_math(piece_restored)
                    if txt:
                        nodes.append(RunNode(txt, nor=True))
            return SeqNode(nodes)
        txt = _clean_text_in_math(cleaned.replace("\x00DOLLAR\x00", r"\$"))
        return RunNode(txt, nor=True) if txt else SeqNode([])

    def _parse_arg(self) -> _Node:
        """Parse a mandatory command argument: either {...} or one primary atom."""
        self._skip_spaces()
        tok = self._peek()
        if not tok:
            return SeqNode([])
        if tok[0] == "LBRACE":
            self._next()
            node = self.parse_seq(stop_on_rbrace=True)
            if self._peek() and self._peek()[0] == "RBRACE":  # type: ignore[index]
                self._next()
            return node
        return self._parse_primary()

    def parse_seq(
        self,
        stop_cmds: Sequence[str] = (),
        stop_on_rbrace: bool = False,
        stop_on_amp: bool = False,
        stop_on_nl: bool = False,
    ) -> _Node:
        items: List[_Node] = []
        while self.pos < self.n:
            self._skip_spaces()
            tok = self._peek()
            if not tok:
                break
            k, v = tok
            if stop_on_rbrace and k == "RBRACE":
                break
            if stop_on_amp and k == "AMP":
                break
            if stop_on_nl and k == "NEWLINE":
                break
            if k == "CMD" and v in stop_cmds:
                break
            if k == "RBRACE":
                # Unmatched closing brace in malformed input: consume and continue
                self._next()
                continue
            if k == "AMP":
                # Alignment marker outside matrix/cases: ignore cleanly
                self._next()
                continue
            if k == "NEWLINE":
                # Stray \\ inside single-line math: emit separator space
                self._next()
                items.append(RunNode(" "))
                continue
            node = self._parse_item()
            if node is not None:
                items.append(node)
        if len(items) == 1:
            return items[0]
        return SeqNode(items)

    def _parse_item(self) -> Optional[_Node]:
        """Parse a primary atom together with any postfix scripts (_, ^, ')."""
        self._skip_spaces()
        tok = self._peek()
        if not tok:
            return None

        # Handle leading bare subscript/superscript (e.g., CO$_2$ or $^\circ$)
        if tok[0] in ("SUB", "SUP", "PRIME"):
            base: _Node = RunNode(_ZWSP)
            return self._attach_scripts(base)

        # N-ary operators (\sum, \prod, \int, etc.) consume limits + operand
        if tok[0] == "CMD" and tok[1] in NARY_MAP:
            self._next()
            op_char = NARY_MAP[tok[1]]
            sub_node, sup_node = self._parse_script_limits()
            operand = self._parse_nary_operand()
            return NaryNode(op_char=op_char, sub=sub_node, sup=sup_node, operand=operand)

        base = self._parse_primary()
        if base is None:
            return None

        # Special limit-style operators (\lim, \min, \max, \sup, \inf) and group braces
        if isinstance(base, GroupChrNode):
            sub_node, sup_node = self._parse_script_limits()
            res: _Node = base
            if sub_node is not None:
                res = LimNode(res, sub_node, is_upper=False)
            if sup_node is not None:
                res = LimNode(res, sup_node, is_upper=True)
            return res

        return self._attach_scripts(base)

    def _parse_script_limits(self) -> Tuple[Optional[_Node], Optional[_Node]]:
        """Parse optional _sub and ^sup in either order (skipping \\limits/\\nolimits)."""
        sub_node: Optional[_Node] = None
        sup_node: Optional[_Node] = None
        while True:
            self._skip_spaces()
            tok = self._peek()
            if not tok:
                break
            if tok[0] == "CMD" and tok[1] in (r"\limits", r"\nolimits"):
                self._next()
                continue
            if tok[0] == "SUB" and sub_node is None:
                self._next()
                sub_node = self._parse_arg()
                continue
            if tok[0] == "SUP" and sup_node is None:
                self._next()
                sup_node = self._parse_arg()
                continue
            break
        return sub_node, sup_node

    def _attach_scripts(self, base: _Node) -> _Node:
        """Attach postfix _, ^, and ' (prime) scripts to a parsed base atom."""
        sub_node: Optional[_Node] = None
        sup_items: List[_Node] = []
        primes = 0

        while True:
            self._skip_spaces()
            tok = self._peek()
            if not tok:
                break
            if tok[0] == "CMD" and tok[1] in (r"\limits", r"\nolimits"):
                self._next()
                continue
            if tok[0] == "PRIME":
                self._next()
                primes += 1
                continue
            if tok[0] == "SUB":
                self._next()
                arg = self._parse_arg()
                if sub_node is None:
                    sub_node = arg
                else:
                    sub_node = SeqNode([sub_node, arg])
                continue
            if tok[0] == "SUP":
                self._next()
                arg = self._parse_arg()
                sup_items.append(arg)
                continue
            break

        sup_node: Optional[_Node] = None
        if primes > 0:
            prime_str = _PRIME if primes == 1 else (_DPRIME if primes == 2 else (_TPRIME if primes == 3 else _PRIME * primes))
            sup_items.insert(0, RunNode(prime_str))
        if len(sup_items) == 1:
            sup_node = sup_items[0]
        elif len(sup_items) > 1:
            sup_node = SeqNode(sup_items)

        if sub_node is None and sup_node is None:
            return base

        # Use <m:limLow> when a limit-style upright function (\lim, \min, \max, \inf, \sup)
        # has only a lower limit and no superscript
        if (
            sub_node is not None
            and sup_node is None
            and isinstance(base, RunNode)
            and base.nor
            and base.text in ("lim", "lim sup", "lim inf", "min", "max", "sup", "inf")
        ):
            return LimNode(base=base, lim=sub_node, is_upper=False)

        return ScriptNode(base=base, sub=sub_node, sup=sup_node)

    def _parse_nary_operand(self) -> Optional[_Node]:
        """Parse the summand/integrand term following an n-ary operator."""
        items: List[_Node] = []
        paren_depth = 0
        while self.pos < self.n:
            self._skip_spaces()
            tok = self._peek()
            if not tok:
                break
            k, v = tok
            if k in ("RBRACE", "AMP", "NEWLINE"):
                break
            if paren_depth == 0:
                if k == "CHAR" and v in _NARY_STOP_CHARS:
                    break
                if k == "CMD" and v in _NARY_STOP_CMDS:
                    break
            if k == "CHAR" and v in ("(", "["):
                paren_depth += 1
            elif k == "CHAR" and v in (")", "]"):
                if paren_depth == 0:
                    break
                paren_depth -= 1
            node = self._parse_item()
            if node is not None:
                items.append(node)
        if not items:
            return None
        return items[0] if len(items) == 1 else SeqNode(items)

    def _parse_delim_token(self) -> str:
        """Consume the delimiter token immediately following \\left or \\right."""
        self._skip_spaces()
        tok = self._peek()
        if not tok:
            return ""
        k, v = tok
        if v in DELIM_CHAR_MAP:
            self._next()
            return DELIM_CHAR_MAP[v]
        if k == "CHAR":
            self._next()
            return v
        return ""

    def _parse_environment(self, env_name: str) -> _Node:
        """Parse \\begin{env_name} ... \\end{env_name} inside math mode."""
        # Consume optional alignment [t]/[b]/[c] or mandatory {colspec} for array
        if env_name == "array":
            self._consume_optional_bracket()
            self._consume_braced_raw()
        elif env_name in ("aligned", "gathered", "cases", "dcases", "rcases"):
            self._consume_optional_bracket()

        if env_name in MATRIX_ENV_DELIMS:
            beg_c, end_c, align = MATRIX_ENV_DELIMS[env_name]
            rows = self._parse_matrix_rows(env_name)
            mat = MatrixNode(rows=rows, align=align)
            if beg_c or end_c:
                return DelimNode(beg=beg_c, end=end_c, body=mat)
            return mat

        if env_name in ALIGN_ENVS:
            rows = self._parse_eqarr_rows(env_name)
            if not rows:
                return SeqNode([])
            if len(rows) == 1:
                return rows[0]
            return EqArrNode(rows=rows)

        # Fallback: parse interior until matching \end{env_name}
        body = self.parse_seq(stop_cmds=(r"\end",))
        self._consume_end_env()
        return body

    def _consume_end_env(self) -> None:
        self._skip_spaces()
        tok = self._peek()
        if tok == ("CMD", r"\end"):
            self._next()
            self._consume_braced_raw()

    def _parse_matrix_rows(self, env_name: str) -> List[List[_Node]]:
        rows: List[List[_Node]] = []
        current_row: List[_Node] = []
        while self.pos < self.n:
            cell = self.parse_seq(stop_cmds=(r"\end",), stop_on_amp=True, stop_on_nl=True)
            current_row.append(cell)
            self._skip_spaces()
            tok = self._peek()
            if not tok:
                break
            if tok[0] == "AMP":
                self._next()
                continue
            if tok[0] == "NEWLINE":
                self._next()
                rows.append(current_row)
                current_row = []
                # Ignore trailing empty row directly before \end{...}
                nxt = self._peek_nonspace()
                if nxt == ("CMD", r"\end"):
                    break
                continue
            if tok == ("CMD", r"\end"):
                break
            # Safety guard against infinite loop on stray closing brace
            self._next()
        if current_row and any(not _is_empty_node(c) for c in current_row):
            rows.append(current_row)
        self._consume_end_env()
        return rows or [[SeqNode([])]]

    def _parse_eqarr_rows(self, env_name: str) -> List[_Node]:
        rows: List[_Node] = []
        while self.pos < self.n:
            row = self.parse_seq(stop_cmds=(r"\end",), stop_on_nl=True)
            if not _is_empty_node(row):
                rows.append(row)
            self._skip_spaces()
            tok = self._peek()
            if not tok:
                break
            if tok[0] == "NEWLINE":
                self._next()
                continue
            if tok == ("CMD", r"\end"):
                break
            self._next()
        self._consume_end_env()
        return rows

    def _parse_primary(self) -> Optional[_Node]:
        self._skip_spaces()
        tok = self._peek()
        if not tok:
            return None
        k, v = tok

        if k == "LBRACE":
            self._next()
            node = self.parse_seq(stop_on_rbrace=True)
            if self._peek() and self._peek()[0] == "RBRACE":  # type: ignore[index]
                self._next()
            return node

        if k == "CHAR":
            self._next()
            return RunNode(v)

        if k == "CMD":
            self._next()
            if v in STRIP_NOARG_CMDS:
                return None
            if v in SPACE_CMDS:
                return RunNode(SPACE_CMDS[v])
            if v in DROP_ONEARG_CMDS:
                if v == r"\tag":
                    # Support \tag*{...}
                    if self._peek() == ("CHAR", "*"):
                        self._next()
                self._consume_braced_raw()
                return None
            if v == r"\textcolor":
                self._consume_braced_raw()  # color name
                return self._parse_arg()
            if v in (r"\frac", r"\dfrac", r"\tfrac", r"\cfrac"):
                num = self._parse_arg()
                den = self._parse_arg()
                return FracNode(num=num, den=den, no_bar=False)
            if v in (r"\binom", r"\dbinom", r"\tbinom"):
                num = self._parse_arg()
                den = self._parse_arg()
                return DelimNode(beg="(", end=")", body=FracNode(num=num, den=den, no_bar=True))
            if v == r"\sqrt":
                opt_toks = self._consume_optional_bracket()
                deg_node = _MathParser(opt_toks).parse_seq() if opt_toks else None
                rad = self._parse_arg()
                return RadNode(radicand=rad, deg=deg_node)
            if v == r"\left":
                beg_c = self._parse_delim_token()
                body = self.parse_seq(stop_cmds=(r"\right",))
                end_c = ""
                if self._peek() == ("CMD", r"\right"):
                    self._next()
                    end_c = self._parse_delim_token()
                return DelimNode(beg=beg_c, end=end_c, body=body)
            if v == r"\right":
                # Unmatched \right (e.g., line split across align): consume delimiter gracefully
                delim = self._parse_delim_token()
                return RunNode(delim) if delim else None
            if v == r"\begin":
                env_name = self._consume_braced_raw().strip()
                return self._parse_environment(env_name)
            if v == r"\end":
                # Stray \end without matching \begin
                self._consume_braced_raw()
                return None
            if v in ACCENT_MAP:
                base = self._parse_arg()
                return AccentNode(chr_val=ACCENT_MAP[v], base=base)
            if v == r"\overline":
                return BarNode(pos="top", base=self._parse_arg())
            if v == r"\underline":
                return BarNode(pos="bot", base=self._parse_arg())
            if v == r"\underbrace":
                return GroupChrNode(chr_val="\u23df", pos="bot", base=self._parse_arg())
            if v == r"\overbrace":
                return GroupChrNode(chr_val="\u23de", pos="top", base=self._parse_arg())
            if v in (r"\overset", r"\stackrel"):
                top = self._parse_arg()
                base = self._parse_arg()
                return LimNode(base=base, lim=top, is_upper=True)
            if v == r"\underset":
                bot = self._parse_arg()
                base = self._parse_arg()
                return LimNode(base=base, lim=bot, is_upper=False)
            if v == r"\substack":
                self._skip_spaces()
                if self._peek() and self._peek()[0] == "LBRACE":  # type: ignore[index]
                    self._next()
                    rows: List[List[_Node]] = []
                    while self.pos < self.n:
                        row = self.parse_seq(stop_on_rbrace=True, stop_on_nl=True)
                        if not _is_empty_node(row):
                            rows.append([row])
                        self._skip_spaces()
                        nxt = self._peek()
                        if nxt and nxt[0] == "NEWLINE":
                            self._next()
                            continue
                        if nxt and nxt[0] == "RBRACE":
                            self._next()
                            break
                        break
                    return MatrixNode(rows=rows or [[SeqNode([])]], align="center")
                return self._parse_arg()
            if v == r"\xrightarrow":
                opt_toks = self._consume_optional_bracket()
                above = self._parse_arg()
                arrow: _Node = RunNode("\u2192")
                if not _is_empty_node(above):
                    arrow = LimNode(base=arrow, lim=above, is_upper=True)
                if opt_toks:
                    below = _MathParser(opt_toks).parse_seq()
                    if not _is_empty_node(below):
                        arrow = LimNode(base=arrow, lim=below, is_upper=False)
                return arrow
            if v == r"\not":
                self._skip_spaces()
                nxt = self._peek()
                if nxt and nxt[1] in NOT_NEGATIONS:
                    self._next()
                    return RunNode(NOT_NEGATIONS[nxt[1]])
                return RunNode("\u00ac")
            if v == r"\pmod":
                arg = self._parse_arg()
                return SeqNode([RunNode(" ("), RunNode("mod ", nor=True), arg, RunNode(")")])
            if v in TEXT_WRAPPER_CMDS:
                return self._parse_text_group()
            if v in STYLE_CMDS:
                if v == r"\operatorname" and self._peek() == ("CHAR", "*"):
                    self._next()
                nor, scr, sty = STYLE_CMDS[v]
                arg = self._parse_arg()
                return StyleNode(body=arg, nor=nor, scr=scr, sty=sty)
            if v in UPRIGHT_FUNCS:
                return RunNode(UPRIGHT_FUNCS[v], nor=True)
            if v in SYMBOL_MAP:
                return RunNode(SYMBOL_MAP[v])
            if v in NARY_MAP:
                return RunNode(NARY_MAP[v])
            # Safe fallback: never emit raw backslash LaTeX command into <m:t>
            bare = v.lstrip("\\")
            if bare.isalpha():
                return RunNode(bare, nor=True)
            return RunNode(bare) if bare else None

        self._next()
        return None


def _is_empty_node(node: Optional[_Node]) -> bool:
    if node is None:
        return True
    if isinstance(node, SeqNode):
        return all(_is_empty_node(c) for c in node.items)
    if isinstance(node, RunNode):
        return node.text == ""
    return False


def _clean_text_in_math(raw: str) -> str:
    """Clean LaTeX escapes and lightweight wrappers inside \\text{...}."""
    s = raw
    s = s.replace(r"\%", "%").replace(r"\_", "_").replace(r"\&", "&")
    s = s.replace(r"\$", "$").replace(r"\#", "#").replace(r"\{", "{").replace(r"\}", "}")
    s = s.replace(r"\ ", " ").replace(r"\,", " ").replace(r"\;", " ").replace(r"\:", " ").replace(r"\!", "")
    s = s.replace("~", " ").replace("---", _EM_DASH).replace("--", _EN_DASH)
    for _ in range(2):
        s = re.sub(r"\\(?:textbf|textit|emph|mathrm|text|texttt|textsf)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)
    s = s.replace("{", "").replace("}", "")
    return s


def _parse_math_string(expr: str) -> _Node:
    tokens = _tokenize(expr)
    return _MathParser(tokens).parse_seq()


# ---------------------------------------------------------------------------
# OMML XML Builder (ECMA-376 Part 1, Section 22.1)
# ---------------------------------------------------------------------------

def _m_el(tag: str, **attrs: str) -> etree._Element:
    el = etree.Element(f"{{{MATH_NS}}}{tag}")
    for k, v in attrs.items():
        el.set(f"{{{MATH_NS}}}{k}", v)
    return el


def _w_el(tag: str, **attrs: str) -> etree._Element:
    el = etree.Element(f"{{{WORD_NS}}}{tag}")
    for k, v in attrs.items():
        el.set(f"{{{WORD_NS}}}{k}", v)
    return el


def _make_math_run(
    text: str,
    nor: bool = False,
    scr: Optional[str] = None,
    sty: Optional[str] = None,
) -> etree._Element:
    r = _m_el("r")
    if nor or scr or sty:
        rPr = _m_el("rPr")
        # ECMA-376 CT_RPR strict element order: nor -> scr -> sty
        if nor:
            rPr.append(_m_el("nor"))
        if scr:
            rPr.append(_m_el("scr", val=scr))
        if sty:
            rPr.append(_m_el("sty", val=sty))
        r.append(rPr)

    wrPr = _w_el("rPr")
    wrPr.append(_w_el("rFonts", ascii="Cambria Math", hAnsi="Cambria Math"))
    wrPr.append(_w_el("color", val="000000"))
    r.append(wrPr)

    t = _m_el("t")
    if text != text.strip() or "  " in text:
        t.set(f"{{{XML_NS}}}space", "preserve")
    t.text = text
    r.append(t)
    return r


def _flatten_nodes(
    node: Optional[_Node],
    nor: bool,
    scr: Optional[str],
    sty: Optional[str],
) -> List[_Node]:
    """Flatten nested SeqNodes and resolve inherited styles onto leaf RunNodes."""
    if node is None:
        return []
    if isinstance(node, SeqNode):
        out: List[_Node] = []
        for item in node.items:
            out.extend(_flatten_nodes(item, nor, scr, sty))
        return out
    if isinstance(node, StyleNode):
        next_nor = node.nor if node.nor is not None else nor
        next_scr = node.scr if node.scr is not None else scr
        next_sty = node.sty if node.sty is not None else sty
        inner = _flatten_nodes(node.body, next_nor, next_scr, next_sty)
        wrapped: List[_Node] = []
        for item in inner:
            if isinstance(item, RunNode):
                wrapped.append(item)
            else:
                wrapped.append(StyleNode(body=item, nor=next_nor, scr=next_scr, sty=next_sty))
        return wrapped
    if isinstance(node, RunNode):
        if not node.text:
            return []
        eff_nor = node.nor or nor
        eff_scr = node.scr if node.scr is not None else scr
        eff_sty = node.sty if node.sty is not None else sty
        return [RunNode(node.text, nor=eff_nor, scr=eff_scr, sty=eff_sty)]
    return [node]


def _emit_into(
    parent: etree._Element,
    node: Optional[_Node],
    nor: bool = False,
    scr: Optional[str] = None,
    sty: Optional[str] = None,
) -> None:
    """Emit AST nodes as OMML XML children into `parent`, coalescing adjacent runs."""
    flat = _flatten_nodes(node, nor, scr, sty)
    i = 0
    while i < len(flat):
        cur = flat[i]
        if isinstance(cur, RunNode):
            buf = [cur.text]
            j = i + 1
            while j < len(flat):
                nxt = flat[j]
                if (
                    isinstance(nxt, RunNode)
                    and nxt.nor == cur.nor
                    and nxt.scr == cur.scr
                    and nxt.sty == cur.sty
                ):
                    buf.append(nxt.text)
                    j += 1
                else:
                    break
            parent.append(_make_math_run("".join(buf), nor=cur.nor, scr=cur.scr, sty=cur.sty))
            i = j
            continue

        if isinstance(cur, StyleNode):
            next_nor = cur.nor if cur.nor is not None else nor
            next_scr = cur.scr if cur.scr is not None else scr
            next_sty = cur.sty if cur.sty is not None else sty
            _emit_into(parent, cur.body, next_nor, next_scr, next_sty)
            i += 1
            continue

        if isinstance(cur, FracNode):
            f_el = _m_el("f")
            if cur.no_bar:
                fPr = _m_el("fPr")
                fPr.append(_m_el("type", val="noBar"))
                f_el.append(fPr)
            num_el = _m_el("num")
            _emit_into(num_el, cur.num, nor, scr, sty)
            den_el = _m_el("den")
            _emit_into(den_el, cur.den, nor, scr, sty)
            f_el.append(num_el)
            f_el.append(den_el)
            parent.append(f_el)

        elif isinstance(cur, ScriptNode):
            if cur.sub is not None and cur.sup is not None:
                sc = _m_el("sSubSup")
                e_el = _m_el("e")
                _emit_into(e_el, cur.base, nor, scr, sty)
                sub_el = _m_el("sub")
                _emit_into(sub_el, cur.sub, nor, scr, sty)
                sup_el = _m_el("sup")
                _emit_into(sup_el, cur.sup, nor, scr, sty)
                sc.append(e_el)
                sc.append(sub_el)
                sc.append(sup_el)
                parent.append(sc)
            elif cur.sub is not None:
                sc = _m_el("sSub")
                e_el = _m_el("e")
                _emit_into(e_el, cur.base, nor, scr, sty)
                sub_el = _m_el("sub")
                _emit_into(sub_el, cur.sub, nor, scr, sty)
                sc.append(e_el)
                sc.append(sub_el)
                parent.append(sc)
            elif cur.sup is not None:
                sc = _m_el("sSup")
                e_el = _m_el("e")
                _emit_into(e_el, cur.base, nor, scr, sty)
                sup_el = _m_el("sup")
                _emit_into(sup_el, cur.sup, nor, scr, sty)
                sc.append(e_el)
                sc.append(sup_el)
                parent.append(sc)
            else:
                _emit_into(parent, cur.base, nor, scr, sty)

        elif isinstance(cur, NaryNode):
            nary = _m_el("nary")
            naryPr = _m_el("naryPr")
            naryPr.append(_m_el("chr", val=cur.op_char))
            naryPr.append(_m_el("limLoc", val="undOvr"))
            if _is_empty_node(cur.sub):
                naryPr.append(_m_el("subHide", val="1"))
            if _is_empty_node(cur.sup):
                naryPr.append(_m_el("supHide", val="1"))
            nary.append(naryPr)

            sub_el = _m_el("sub")
            if not _is_empty_node(cur.sub):
                _emit_into(sub_el, cur.sub, nor, scr, sty)
            sup_el = _m_el("sup")
            if not _is_empty_node(cur.sup):
                _emit_into(sup_el, cur.sup, nor, scr, sty)
            e_el = _m_el("e")
            if not _is_empty_node(cur.operand):
                _emit_into(e_el, cur.operand, nor, scr, sty)
            nary.append(sub_el)
            nary.append(sup_el)
            nary.append(e_el)
            parent.append(nary)

        elif isinstance(cur, RadNode):
            rad = _m_el("rad")
            radPr = _m_el("radPr")
            if _is_empty_node(cur.deg):
                radPr.append(_m_el("degHide", val="1"))
            rad.append(radPr)
            deg_el = _m_el("deg")
            if not _is_empty_node(cur.deg):
                _emit_into(deg_el, cur.deg, nor, scr, sty)
            e_el = _m_el("e")
            _emit_into(e_el, cur.radicand, nor, scr, sty)
            rad.append(deg_el)
            rad.append(e_el)
            parent.append(rad)

        elif isinstance(cur, DelimNode):
            d_el = _m_el("d")
            dPr = _m_el("dPr")
            dPr.append(_m_el("begChr", val=cur.beg))
            dPr.append(_m_el("endChr", val=cur.end))
            d_el.append(dPr)
            e_el = _m_el("e")
            _emit_into(e_el, cur.body, nor, scr, sty)
            d_el.append(e_el)
            parent.append(d_el)

        elif isinstance(cur, MatrixNode):
            ncols = max((len(r) for r in cur.rows), default=1)
            m_el = _m_el("m")
            mPr = _m_el("mPr")
            mcs = _m_el("mcs")
            mc = _m_el("mc")
            mcPr = _m_el("mcPr")
            mcPr.append(_m_el("count", val=str(ncols)))
            mcPr.append(_m_el("mcJc", val=cur.align))
            mc.append(mcPr)
            mcs.append(mc)
            mPr.append(mcs)
            m_el.append(mPr)
            for row in cur.rows:
                mr = _m_el("mr")
                for ci in range(ncols):
                    e_el = _m_el("e")
                    if ci < len(row):
                        _emit_into(e_el, row[ci], nor, scr, sty)
                    mr.append(e_el)
                m_el.append(mr)
            parent.append(m_el)

        elif isinstance(cur, EqArrNode):
            eq_arr = _m_el("eqArr")
            for row in cur.rows:
                e_el = _m_el("e")
                _emit_into(e_el, row, nor, scr, sty)
                eq_arr.append(e_el)
            parent.append(eq_arr)

        elif isinstance(cur, AccentNode):
            acc = _m_el("acc")
            accPr = _m_el("accPr")
            accPr.append(_m_el("chr", val=cur.chr_val))
            acc.append(accPr)
            e_el = _m_el("e")
            _emit_into(e_el, cur.base, nor, scr, sty)
            acc.append(e_el)
            parent.append(acc)

        elif isinstance(cur, BarNode):
            bar = _m_el("bar")
            barPr = _m_el("barPr")
            barPr.append(_m_el("pos", val=cur.pos))
            bar.append(barPr)
            e_el = _m_el("e")
            _emit_into(e_el, cur.base, nor, scr, sty)
            bar.append(e_el)
            parent.append(bar)

        elif isinstance(cur, GroupChrNode):
            gc = _m_el("groupChr")
            gcPr = _m_el("groupChrPr")
            gcPr.append(_m_el("chr", val=cur.chr_val))
            gcPr.append(_m_el("pos", val=cur.pos))
            gcPr.append(_m_el("vertJc", val="top" if cur.pos == "bot" else "bot"))
            gc.append(gcPr)
            e_el = _m_el("e")
            _emit_into(e_el, cur.base, nor, scr, sty)
            gc.append(e_el)
            parent.append(gc)

        elif isinstance(cur, LimNode):
            tag = "limUpp" if cur.is_upper else "limLow"
            lim_el = _m_el(tag)
            e_el = _m_el("e")
            _emit_into(e_el, cur.base, nor, scr, sty)
            lim_sub = _m_el("lim")
            _emit_into(lim_sub, cur.lim, nor, scr, sty)
            lim_el.append(e_el)
            lim_el.append(lim_sub)
            parent.append(lim_el)

        i += 1


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def latex_to_omath(expr: str) -> etree._Element:
    """Convert a LaTeX math expression into a native `<m:oMath>` XML element."""
    omath = etree.Element(f"{{{MATH_NS}}}oMath", nsmap=_NSMAP)
    cleaned = expr.strip()
    if not cleaned:
        return omath
    ast = _parse_math_string(cleaned)
    _emit_into(omath, ast)
    return omath


def latex_to_omath_para(expr: str) -> etree._Element:
    """Convert a LaTeX display math expression into `<m:oMathPara><m:oMath>...</m:oMath></m:oMathPara>`."""
    omath_para = etree.Element(f"{{{MATH_NS}}}oMathPara", nsmap=_NSMAP)
    omath = etree.SubElement(omath_para, f"{{{MATH_NS}}}oMath")
    cleaned = expr.strip()
    if cleaned:
        ast = _parse_math_string(cleaned)
        _emit_into(omath, ast)
    return omath_para


def _split_top_level_newlines(body: str) -> List[str]:
    """Split LaTeX math body on top-level `\\\\` outside nested environments and braces."""
    lines: List[str] = []
    buf: List[str] = []
    env_depth = 0
    brace_depth = 0
    i = 0
    n = len(body)

    while i < n:
        if body[i] == "%":
            j = body.find("\n", i)
            i = n if j == -1 else j + 1
            continue
        if body.startswith(r"\begin{", i):
            end_b = body.find("}", i + 7)
            if end_b != -1:
                env_depth += 1
                buf.append(body[i : end_b + 1])
                i = end_b + 1
                continue
        if body.startswith(r"\end{", i):
            end_b = body.find("}", i + 5)
            if end_b != -1:
                env_depth = max(0, env_depth - 1)
                buf.append(body[i : end_b + 1])
                i = end_b + 1
                continue
        if body[i] == "\\" and i + 1 < n:
            nxt = body[i + 1]
            if nxt == "\\" and env_depth == 0 and brace_depth == 0:
                lines.append("".join(buf).strip())
                buf = []
                i += 2
                if i < n and body[i] == "*":
                    i += 1
                j = i
                while j < n and body[j] in " \t":
                    j += 1
                if j < n and body[j] == "[":
                    end_br = body.find("]", j + 1)
                    if end_br != -1 and (end_br - j) <= 24:
                        i = end_br + 1
                continue
            buf.append(body[i : i + 2])
            i += 2
            continue
        if body[i] == "{":
            brace_depth += 1
        elif body[i] == "}":
            brace_depth = max(0, brace_depth - 1)
        buf.append(body[i])
        i += 1

    tail = "".join(buf).strip()
    if tail:
        lines.append(tail)
    return lines


def split_display_equations(block: str) -> List[Tuple[str, bool]]:
    """Split a display math block into `(line_latex, is_numbered)` tuples.

    Splits multi-line `align`/`aligned`/`gather`/`multline`/`eqnarray` environments on
    top-level `\\\\` without splitting inside nested `cases`, `pmatrix`, `bmatrix`,
    `vmatrix`, `array`, or braced macros such as `\\substack{...}`.
    """
    src = block.strip()
    if not src:
        return []

    env_name: Optional[str] = None
    is_starred = False
    inner = src

    if src.startswith(r"\[") and src.endswith(r"\]"):
        env_name = "display"
        is_starred = True
        inner = src[2:-2].strip()
    elif src.startswith("$$") and src.endswith("$$") and len(src) >= 4:
        env_name = "display"
        is_starred = True
        inner = src[2:-2].strip()
    else:
        m = re.match(r"^\\begin\{([A-Za-z*]+)\}(?:\[[^\]]*\])?(.*)\\end\{\1\}$", src, flags=re.S)
        if m:
            env_name = m.group(1)
            is_starred = env_name.endswith("*")
            inner = m.group(2).strip()

    base_env = env_name.rstrip("*") if env_name else "align"

    # Single-equation environments keep nested aligned/cases intact as one equation
    if base_env in ("equation", "display"):
        has_notag = bool(re.search(r"\\(?:notag|nonumber)\b", inner))
        clean_inner = re.sub(r"\\(?:notag|nonumber)\b", "", inner).strip()
        clean_inner = re.sub(r"\\label\{[^}]*\}", "", clean_inner).strip()
        return [(clean_inner, (not is_starred) and (not has_notag))] if clean_inner else []

    raw_lines = _split_top_level_newlines(inner)
    results: List[Tuple[str, bool]] = []
    n_lines = len(raw_lines)
    for idx, ln in enumerate(raw_lines):
        has_notag = bool(re.search(r"\\(?:notag|nonumber)\b", ln))
        clean_ln = re.sub(r"\\(?:notag|nonumber)\b", "", ln).strip()
        clean_ln = re.sub(r"\\label\{[^}]*\}", "", clean_ln).strip()
        if not clean_ln:
            continue
        if base_env == "multline":
            numbered = (not is_starred) and (not has_notag) and (idx == n_lines - 1)
        else:
            numbered = (not is_starred) and (not has_notag)
        results.append((clean_ln, numbered))
    return results
