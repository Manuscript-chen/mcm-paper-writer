"""Universal flat-matte publication-grade SVG diagram kit for MCM/ICM papers.

Enforces academic visual restraint and print-width legibility by construction:
  - Calibrated 960x480 user-unit coordinate frame with >=15.5px labels (>=7.2pt at 15.8cm print width)
  - Strict 4-layer z-order: Zones -> Primitives/Icons/Nodes -> Arrows -> Text
  - Zero gradients, zero drop shadows, zero decorative side stripes, zero pill spam
  - 5-tier tonal arrows (primary, accent, normal, substep, feedback) with clean straight/orthogonal channels
  - Rich semantic geometric primitives: circles, ellipses, diamonds, flat-top hexagons, parallelograms,
    semicircular stadiums, flat-matte 3D cylinders, interlocking stage chevrons, frameless side callouts,
    radial ring hubs, pure-2D data stacks, borderless plates, micro-charts, polarized causal arcs,
    2.5D segmented isometric 3D slabs/prisms, and cross-year universal monochrome domain icons
  - Ready-to-use Track A..F Master Workflows, Causal Loop, Physical Schematic & Isometric Layered builders
"""

from dataclasses import dataclass, field
from html import escape
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _format_svg_math_inline(text: str) -> str:
    """Escape text for SVG while upgrading raw ASCII math operators, combining diacritics, and sub/superscripts."""
    s = text
    s = s.replace("<=", "\u2264").replace(">=", "\u2265").replace("!=", "\u2260")
    s = s.replace("->", "\u2192").replace("+-", "\u00b1")
    s = re.sub(r"\s+in\s+\[", " \u2208 [", s)
    s = re.sub(r"\s+~\s+", " \u2248 ", s)
    if re.search(r"https?://|\.(?:png|svg|csv|tsv|json|tex|pdf)\b", s, flags=re.I):
        return escape(s)
    # Match Latin/Greek/accented base (including Unicode combining diacritics such as p\u0302)
    # followed by sub+optional sup, OR sup+optional sub, OR closing ')' followed by sup.
    pat = re.compile(
        r"([A-Za-z\u00C0-\u024F\u0370-\u03FF][\u0300-\u036F]*)"
        r"(?:"
        r"(?:_\{([^}]{1,12})\}|_([A-Za-z0-9]{1,5})(?![A-Za-z0-9_]))"
        r"(?:\^\{([^}]{1,10})\}|\^([A-Za-z0-9*+-]{1,4})(?![A-Za-z0-9]))?"
        r"|"
        r"(?:\^\{([^}]{1,10})\}|\^([A-Za-z0-9*+-]{1,4})(?![A-Za-z0-9]))"
        r"(?:_\{([^}]{1,12})\}|_([A-Za-z0-9]{1,5})(?![A-Za-z0-9_]))?"
        r")"
        r"|"
        r"(\))(?:\^\{([^}]{1,10})\}|\^([A-Za-z0-9*+-]{1,4})(?![A-Za-z0-9]))"
    )
    out: List[str] = []
    pos = 0
    for m in pat.finditer(s):
        out.append(escape(s[pos:m.start()]))
        if m.group(10) is not None:
            sup_p = m.group(11) or m.group(12)
            out.append(f')<tspan baseline-shift="super" font-size="74%">{escape(sup_p)}</tspan>')
        else:
            base = escape(m.group(1))
            sub1 = m.group(2) or m.group(3)
            sup1 = m.group(4) or m.group(5)
            sup2 = m.group(6) or m.group(7)
            sub2 = m.group(8) or m.group(9)
            parts = [base]
            if sub1 is not None:
                parts.append(f'<tspan baseline-shift="sub" font-size="74%">{escape(sub1)}</tspan>')
                if sup1 is not None:
                    parts.append(f'<tspan baseline-shift="super" font-size="74%">{escape(sup1)}</tspan>')
            elif sup2 is not None:
                parts.append(f'<tspan baseline-shift="super" font-size="74%">{escape(sup2)}</tspan>')
                if sub2 is not None:
                    parts.append(f'<tspan baseline-shift="sub" font-size="74%">{escape(sub2)}</tspan>')
            out.append("".join(parts))
        pos = m.end()
    out.append(escape(s[pos:]))
    return "".join(out)

TRACK_SVG_THEMES: Dict[str, Dict[str, str]] = {
    "A": {
        "primary": "#1D3557", "primary_fill": "#DCE6F2", "primary_tint": "#F4F7FB",
        "secondary": "#457B9D", "secondary_fill": "#E2EFF5", "secondary_tint": "#F5FAFC",
        "accent": "#A64438", "accent_fill": "#F3E2DF", "accent_tint": "#FBF6F5",
        "neutral": "#4A5560", "neutral_fill": "#EAEFF3", "zone_stroke": "#6B7C8C",
    },
    "B": {
        "primary": "#264653", "primary_fill": "#D8E7EC", "primary_tint": "#F3F8F9",
        "secondary": "#2A6F4E", "secondary_fill": "#DCEEE4", "secondary_tint": "#F4FAF6",
        "accent": "#9E6E28", "accent_fill": "#F4EAD8", "accent_tint": "#FCF9F2",
        "neutral": "#4E5B62", "neutral_fill": "#ECEFF1", "zone_stroke": "#657B83",
    },
    "C": {
        "primary": "#1B3B6F", "primary_fill": "#DBE5F4", "primary_tint": "#F4F7FC",
        "secondary": "#2E758A", "secondary_fill": "#DCF0F3", "secondary_tint": "#F4FAFB",
        "accent": "#9C732C", "accent_fill": "#F4ECD8", "accent_tint": "#FCF9F3",
        "neutral": "#495057", "neutral_fill": "#ECEFF2", "zone_stroke": "#697785",
    },
    "D": {
        "primary": "#1F3A52", "primary_fill": "#DAE4EE", "primary_tint": "#F4F7FA",
        "secondary": "#2A7886", "secondary_fill": "#DCEFF2", "secondary_tint": "#F4FAFB",
        "accent": "#A36024", "accent_fill": "#F4E5D6", "accent_tint": "#FCF7F2",
        "neutral": "#55626E", "neutral_fill": "#ECEFF2", "zone_stroke": "#6C7A86",
    },
    "E": {
        "primary": "#1E4D3B", "primary_fill": "#D8EAE2", "primary_tint": "#F2F7F4",
        "secondary": "#3D7A5E", "secondary_fill": "#E0EFE7", "secondary_tint": "#F5FAF7",
        "accent": "#A84638", "accent_fill": "#F3E1DD", "accent_tint": "#FBF6F5",
        "neutral": "#586660", "neutral_fill": "#EBEFED", "zone_stroke": "#697B73",
    },
    "F": {
        "primary": "#1B365D", "primary_fill": "#DCE4F0", "primary_tint": "#F4F6FA",
        "secondary": "#3A6B8C", "secondary_fill": "#DFECF4", "secondary_tint": "#F5F9FC",
        "accent": "#9B3B48", "accent_fill": "#F2DFE2", "accent_tint": "#FBF5F6",
        "neutral": "#5A6570", "neutral_fill": "#ECEEF1", "zone_stroke": "#6B7682",
    },
}

ARROW_TIERS = {
    "primary":  {"width": 2.8, "color": "#141D26", "dash": ""},
    "accent":   {"width": 2.5, "color": "#7E4A3E", "dash": ""},
    "normal":   {"width": 1.9, "color": "#374754", "dash": ""},
    "substep":  {"width": 1.5, "color": "#5C6B78", "dash": ""},
    "feedback": {"width": 1.4, "color": "#74828E", "dash": "5,4"},
}

ARROW_TIER_ALIASES: Dict[str, str] = {
    "focal": "primary",
    "main": "primary",
    "key": "primary",
    "highlight": "accent",
    "emphasis": "accent",
    "secondary": "normal",
    "default": "normal",
    "auxiliary": "substep",
    "aux": "substep",
    "minor": "substep",
    "return": "feedback",
    "loop": "feedback",
}


def _resolve_arrow_tier(tier: str) -> Tuple[str, Dict[str, Any]]:
    key = (tier or "normal").strip().lower()
    resolved = key if key in ARROW_TIERS else ARROW_TIER_ALIASES.get(key, "normal")
    return resolved, ARROW_TIERS[resolved]


def _blend_hex(hex_a: str, hex_b: str, t: float) -> str:
    """Linearly blend two #RRGGBB colors in flat sRGB space (t=0 -> hex_a, t=1 -> hex_b)."""
    a = (hex_a or "#DCE6F2").strip().lstrip("#")
    b = (hex_b or "#FFFFFF").strip().lstrip("#")
    if len(a) != 6 or len(b) != 6:
        return hex_a or "#DCE6F2"
    clamped = max(0.0, min(1.0, float(t)))
    r = int(round(int(a[0:2], 16) * (1.0 - clamped) + int(b[0:2], 16) * clamped))
    g = int(round(int(a[2:4], 16) * (1.0 - clamped) + int(b[2:4], 16) * clamped))
    bl = int(round(int(a[4:6], 16) * (1.0 - clamped) + int(b[4:6], 16) * clamped))
    return f"#{r:02X}{g:02X}{bl:02X}"


def _ray_poly_exit(cx: float, cy: float, dx: float, dy: float, pts: Sequence[Tuple[float, float]]) -> Tuple[float, float]:
    """Intersect ray (cx, cy) + t*(dx, dy) (t > 0) with closed polygon edges."""
    best_t: Optional[float] = None
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        denom = dx * ey - dy * ex
        if abs(denom) < 1e-9:
            continue
        rx, ry = ax - cx, ay - cy
        t = (rx * ey - ry * ex) / denom
        u = (rx * dy - ry * dx) / denom
        if t > 0.0 and -1e-6 <= u <= 1.0 + 1e-6:
            if best_t is None or t < best_t:
                best_t = t
    if best_t is None:
        return (cx, cy)
    return (cx + best_t * dx, cy + best_t * dy)


@dataclass
class NodeRef:
    node_id: str
    kind: str
    x: float
    y: float
    w: float
    h: float
    lines: List[str] = field(default_factory=list)
    fill: str = "#FFFFFF"
    stroke: str = "#1D3557"
    stroke_w: float = 1.5
    dashed: bool = False
    font_size: float = 16.5
    bold_first: bool = True
    meta: Dict[str, Any] = field(default_factory=dict)

    @property
    def cx(self) -> float:
        return self.x + self.w / 2.0

    @property
    def cy(self) -> float:
        return self.y + self.h / 2.0

    def iso_pt(self, u: float, v: float) -> Tuple[float, float]:
        """Map normalized (u, v) in [0, 1]x[0, 1] onto an isometric slab/prism top face."""
        corners = self.meta.get("iso_corners")
        if corners and len(corners) == 4:
            p_bl, p_br, p_tr, p_tl = corners
            uu, vv = float(u), float(v)
            x = (1.0 - uu) * (1.0 - vv) * p_bl[0] + uu * (1.0 - vv) * p_br[0] + uu * vv * p_tr[0] + (1.0 - uu) * vv * p_tl[0]
            y = (1.0 - uu) * (1.0 - vv) * p_bl[1] + uu * (1.0 - vv) * p_br[1] + uu * vv * p_tr[1] + (1.0 - uu) * vv * p_tl[1]
            return (x, y)
        return (self.x + float(u) * self.w, self.y + (1.0 - float(v)) * self.h)

    def ray_port(self, tx: float, ty: float) -> Tuple[float, float]:
        """Return exact boundary intersection along ray from node center toward (tx, ty)."""
        cx, cy = self.cx, self.cy
        dx, dy = float(tx) - cx, float(ty) - cy
        mag = math.hypot(dx, dy)
        if mag < 1e-6 or self.w <= 0.0 or self.h <= 0.0:
            return (cx, cy)
        ux, uy = dx / mag, dy / mag
        if self.kind == "circle":
            r = self.w / 2.0
            return (cx + r * ux, cy + r * uy)
        if self.kind == "ellipse":
            rx, ry = self.w / 2.0, self.h / 2.0
            scale = 1.0 / max(1e-6, math.hypot(ux / rx, uy / ry))
            return (cx + scale * ux, cy + scale * uy)
        pts = self.meta.get("points")
        if pts:
            return _ray_poly_exit(cx, cy, ux, uy, pts)
        rect_pts = [
            (self.x, self.y),
            (self.x + self.w, self.y),
            (self.x + self.w, self.y + self.h),
            (self.x, self.y + self.h),
        ]
        return _ray_poly_exit(cx, cy, ux, uy, rect_pts)

    def port(self, side: str = "center", offset: float = 0.0) -> Tuple[float, float]:
        """Return (x, y) port on a node face with exact perimeter projection."""
        cx, cy = self.cx, self.cy
        off = float(offset)
        if side == "center":
            if self.kind in ("iso_slab", "iso_prism") and "iso_corners" in self.meta:
                return self.iso_pt(0.5, 0.5)
            return (cx, cy)

        if self.kind == "circle" and self.w > 0.0:
            r = self.w / 2.0
            clamped = max(-r * 0.92, min(r * 0.92, off))
            chord = math.sqrt(max(0.0, r * r - clamped * clamped))
            if side == "top":
                return (cx + clamped, cy - chord)
            if side == "bottom":
                return (cx + clamped, cy + chord)
            if side == "left":
                return (cx - chord, cy + clamped)
            if side == "right":
                return (cx + chord, cy + clamped)
            return (cx, cy)

        if self.kind == "ellipse" and self.w > 0.0 and self.h > 0.0:
            rx, ry = self.w / 2.0, self.h / 2.0
            if side in ("top", "bottom"):
                clamped = max(-rx * 0.90, min(rx * 0.90, off))
                chord_y = ry * math.sqrt(max(0.0, 1.0 - (clamped / rx) ** 2))
                return (cx + clamped, cy - chord_y if side == "top" else cy + chord_y)
            if side in ("left", "right"):
                clamped = max(-ry * 0.90, min(ry * 0.90, off))
                chord_x = rx * math.sqrt(max(0.0, 1.0 - (clamped / ry) ** 2))
                return (cx - chord_x if side == "left" else cx + chord_x, cy + clamped)
            return (cx, cy)

        if self.kind == "diamond" and self.w > 0.0 and self.h > 0.0:
            hw, hh = self.w / 2.0, self.h / 2.0
            if side in ("top", "bottom"):
                dx = max(-hw * 0.88, min(hw * 0.88, off))
                dy = hh * (1.0 - abs(dx) / hw)
                return (cx + dx, cy - dy if side == "top" else cy + dy)
            if side in ("left", "right"):
                dy = max(-hh * 0.88, min(hh * 0.88, off))
                dx = hw * (1.0 - abs(dy) / hh)
                return (cx - dx if side == "left" else cx + dx, cy + dy)
            return (cx, cy)

        if self.kind == "hexagon" and self.w > 0.0 and self.h > 0.0:
            indent = float(self.meta.get("indent", min(self.w * 0.16, self.h * 0.42)))
            flat_half = max(1.0, self.w / 2.0 - indent)
            if side in ("top", "bottom"):
                clamped = max(-self.w * 0.48, min(self.w * 0.48, off))
                if abs(clamped) <= flat_half:
                    return (cx + clamped, self.y if side == "top" else self.y + self.h)
                frac = (abs(clamped) - flat_half) / max(1.0, indent)
                dy = frac * (self.h / 2.0)
                return (cx + clamped, self.y + dy if side == "top" else self.y + self.h - dy)
            if side in ("left", "right"):
                dy = max(-self.h * 0.46, min(self.h * 0.46, off))
                frac = abs(dy) / max(1.0, self.h / 2.0)
                dx_in = frac * indent
                return (self.x + dx_in if side == "left" else self.x + self.w - dx_in, cy + dy)
            return (cx, cy)

        if self.kind == "parallelogram" and self.w > 0.0 and self.h > 0.0:
            skew = float(self.meta.get("skew", min(18.0, self.w * 0.14)))
            if side == "top":
                px = max(self.x + skew + 2.0, min(self.x + self.w - 2.0, cx + off))
                return (px, self.y)
            if side == "bottom":
                px = max(self.x + 2.0, min(self.x + self.w - skew - 2.0, cx + off))
                return (px, self.y + self.h)
            if side == "left":
                dy = max(-self.h * 0.46, min(self.h * 0.46, off))
                t = 0.5 + dy / self.h
                return (self.x + skew * (1.0 - t), cy + dy)
            if side == "right":
                dy = max(-self.h * 0.46, min(self.h * 0.46, off))
                t = 0.5 + dy / self.h
                return (self.x + self.w - skew * t, cy + dy)
            return (cx, cy)

        if self.kind == "stadium" and self.w > 0.0 and self.h > 0.0:
            r = min(self.h / 2.0, self.w / 2.0)
            flat_half = max(0.0, self.w / 2.0 - r)
            if side in ("top", "bottom"):
                clamped = max(-self.w * 0.48, min(self.w * 0.48, off))
                if abs(clamped) <= flat_half:
                    return (cx + clamped, self.y if side == "top" else self.y + self.h)
                ex = abs(clamped) - flat_half
                chord_y = math.sqrt(max(0.0, r * r - ex * ex))
                return (cx + clamped, cy - chord_y if side == "top" else cy + chord_y)
            if side in ("left", "right"):
                dy = max(-r * 0.90, min(r * 0.90, off))
                chord_x = math.sqrt(max(0.0, r * r - dy * dy))
                return ((self.x + r) - chord_x if side == "left" else (self.x + self.w - r) + chord_x, cy + dy)
            return (cx, cy)

        if self.kind == "chevron" and self.w > 0.0 and self.h > 0.0:
            tip = float(self.meta.get("tip", 14.0))
            first = bool(self.meta.get("first", False))
            if side == "right":
                return (self.x + self.w, cy)
            if side == "left":
                return (self.x if first else self.x + tip, cy)
            if side == "top":
                return (max(self.x, min(self.x + self.w - tip, cx + off)), self.y)
            if side == "bottom":
                return (max(self.x, min(self.x + self.w - tip, cx + off)), self.y + self.h)
            return (cx, cy)

        if self.kind == "cylinder" and self.w > 0.0 and self.h > 0.0:
            ry = float(self.meta.get("cap_ry", min(11.0, max(6.0, self.h * 0.14))))
            rx = self.w / 2.0
            if side == "top":
                clamped = max(-rx * 0.88, min(rx * 0.88, off))
                dy = ry * math.sqrt(max(0.0, 1.0 - (clamped / rx) ** 2))
                return (cx + clamped, self.y + ry - dy)
            if side == "bottom":
                clamped = max(-rx * 0.88, min(rx * 0.88, off))
                dy = ry * math.sqrt(max(0.0, 1.0 - (clamped / rx) ** 2))
                return (cx + clamped, self.y + self.h - ry + dy)
            if side == "left":
                py = max(self.y + ry, min(self.y + self.h - ry, cy + off))
                return (self.x, py)
            if side == "right":
                py = max(self.y + ry, min(self.y + self.h - ry, cy + off))
                return (self.x + self.w, py)
            return (cx, cy)

        if self.kind in ("iso_slab", "iso_prism") and "iso_corners" in self.meta:
            du = off / max(1.0, self.w * 0.66)
            dv = off / max(1.0, self.h)
            if side == "top":
                return self.iso_pt(max(0.1, min(0.9, 0.5 + du)), 1.0)
            if side == "bottom":
                return self.iso_pt(max(0.1, min(0.9, 0.5 + du)), 0.0)
            if side == "left":
                return self.iso_pt(0.0, max(0.1, min(0.9, 0.5 - dv)))
            if side == "right":
                return self.iso_pt(1.0, max(0.1, min(0.9, 0.5 - dv)))
            return self.iso_pt(0.5, 0.5)

        if side == "top":
            return (cx + off, self.y)
        if side == "bottom":
            return (cx + off, self.y + self.h)
        if side == "left":
            return (self.x, cy + off)
        if side == "right":
            return (self.x + self.w, cy + off)
        return (cx, cy)

    def anchor(self, side: str = "center", offset: float = 0.0) -> Tuple[float, float]:
        return self.port(side, offset=offset)


class MCMDiagramCanvas:
    """Clean 4-layer flat-matte SVG canvas calibrated for >=7.5pt print legibility."""

    def __init__(self, width: float = 960, height: float = 490, track: str = "A", font_family: str = "Times New Roman, Georgia, serif"):
        self.width = float(width)
        self.height = float(height)
        self.track = track.upper()
        self.theme = TRACK_SVG_THEMES[self.track]
        self.font_family = font_family
        self.sans_family = "Arial, Helvetica, sans-serif"

        self.zones_svg: List[str] = []
        self.nodes_svg: List[str] = []
        self.arrows_svg: List[str] = []
        self.labels_svg: List[str] = []
        self.grouped_svg: List[str] = []

        self.nodes: Dict[str, NodeRef] = {}
        self.records: List[Dict[str, Any]] = []
        self.edges: List[Dict[str, Any]] = []
        self._id_seq = 0

    def _next_id(self, prefix: str) -> str:
        self._id_seq += 1
        return f"{prefix}_{self._id_seq}"

    def _min_svg_px(self) -> float:
        """Dynamic SVG px floor ensuring >= 7.35 pt printed text at 15.8 cm width on wide canvases."""
        print_pt_w = (15.8 / 2.54) * 72.0
        return max(15.6, round(7.35 * (self.width / print_pt_w), 1))

    def _svg_text_lines(self, cx: float, cy: float, lines: Sequence[str], font_size: float,
                        color: str = "#141C24", bold_first: bool = True, sans: bool = False,
                        line_gap: float = 1.24, role: str = "node", anchor: str = "middle",
                        halo: bool = False) -> str:
        if not lines:
            return ""
        flat_lines = [sub for ln in lines for sub in str(ln).split("\n")]
        formatted = [_format_svg_math_inline(line) for line in flat_lines]
        fam = self.sans_family if sans else self.font_family
        n = len(flat_lines)
        min_px = self._min_svg_px()
        eff_base = max(min_px, float(font_size))
        f_sizes = [max(min_px, eff_base if i == 0 else eff_base - 0.8) for i in range(n)]

        # Compute per-line vertical step, adding clearance when subscript/superscript spans sit between lines
        ys: List[float] = [0.0]
        for i in range(n - 1):
            has_sub = 'baseline-shift="sub"' in formatted[i]
            next_sup = 'baseline-shift="super"' in formatted[i + 1]
            gap_mult = max(line_gap, 1.42 if (has_sub or next_sup) else line_gap)
            ys.append(ys[-1] + max(f_sizes[i], f_sizes[i + 1]) * gap_mult)
        span_h = ys[-1]
        start_y = cy - span_h / 2.0 + eff_base * 0.34
        halo_attr = ' stroke="#FFFFFF" stroke-width="3.2" paint-order="stroke"' if halo else ""
        out = []
        for i, fmt_line in enumerate(formatted):
            fw = "700" if (i == 0 and bold_first) else "400"
            fs = f_sizes[i]
            out.append(
                f'<text x="{cx:.1f}" y="{start_y + ys[i]:.1f}" text-anchor="{anchor}" '
                f'font-family="{fam}" font-size="{fs:.1f}" font-weight="{fw}" '
                f'fill="{color}"{halo_attr} data-role="{role}">{fmt_line}</text>'
            )
        return "\n".join(out)

    def _resolve_tone(self, tone: str) -> Tuple[str, str]:
        if tone == "primary":
            return self.theme["primary_fill"], self.theme["primary"]
        if tone == "secondary":
            return self.theme["secondary_fill"], self.theme["secondary"]
        if tone == "accent":
            return self.theme["accent_fill"], self.theme["accent"]
        if tone == "neutral":
            return self.theme["neutral_fill"], self.theme["neutral"]
        return "#FFFFFF", self.theme["primary"]

    # --- Layer 1: Zones & Borderless Soft Plates ---
    def add_zone(self, x: float, y: float, w: float, h: float, title: str = "",
                 fill: Optional[str] = None, stroke: Optional[str] = None,
                 dashed: bool = True, borderless: bool = False, title_align: str = "center") -> NodeRef:
        nid = self._next_id("zone")
        fl = fill or self.theme["primary_tint"]
        st = "none" if borderless else (stroke or self.theme["zone_stroke"])
        da = ' stroke-dasharray="6,4"' if (dashed and not borderless) else ""
        sw = 0.0 if borderless else 1.3
        zone_fs = max(self._min_svg_px(), 16.8)
        rect = f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="{fl}" stroke="{st}" stroke-width="{sw:.1f}"{da}/>'
        txt = ""
        if title:
            tx = x + w / 2.0 if title_align == "center" else x + 12.0
            anc = "middle" if title_align == "center" else "start"
            txt = (
                f'<text x="{tx:.1f}" y="{y + 24.0:.1f}" text-anchor="{anc}" '
                f'font-family="{self.sans_family}" font-size="{zone_fs:.1f}" font-weight="700" '
                f'fill="{self.theme["primary"]}" data-role="zone">{_format_svg_math_inline(title)}</text>'
            )
        grp = f'<g id="{nid}" data-kind="zone">\n{rect}\n{txt}\n</g>'
        self.zones_svg.append(grp)
        self.grouped_svg.append(grp)
        ref = NodeRef(nid, "plate" if borderless else "rect", x, y, w, h, [title] if title else [], fl, st, sw, dashed, 16.8, True)
        self.nodes[nid] = ref
        self.records.append({"id": nid, "kind": "zone", "x": x, "y": y, "w": w, "h": h, "title": title, "fill": fl, "stroke": st, "dashed": dashed, "borderless": borderless})
        return ref

    # --- Layer 2: Functional Nodes & Non-Box Primitives ---
    def add_node(self, x: float, y: float, w: float, h: float, lines: Sequence[str],
                 tone: str = "white", emphasis: str = "normal", font_size: float = 16.4,
                 sans: bool = False, rx: float = 3.0) -> NodeRef:
        nid = self._next_id("node")
        rx = min(rx, 5.0)
        if tone == "primary":
            fl, st = self.theme["primary_fill"], self.theme["primary"]
        elif tone == "secondary":
            fl, st = self.theme["secondary_fill"], self.theme["secondary"]
        elif tone == "accent":
            fl, st = self.theme["accent_fill"], self.theme["accent"]
        elif tone == "neutral":
            fl, st = self.theme["neutral_fill"], self.theme["neutral"]
        else:
            fl, st = "#FFFFFF", self.theme["primary"]

        sw = 2.2 if emphasis == "focal" else 1.4
        shape = f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="{fl}" stroke="{st}" stroke-width="{sw:.1f}"/>'
        txt = self._svg_text_lines(x + w / 2.0, y + h / 2.0, lines, font_size, color="#141C24", bold_first=True, sans=sans)
        self.nodes_svg.append(shape)
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="node">\n{shape}\n{txt}\n</g>')
        ref = NodeRef(nid, "rect", x, y, w, h, list(lines), fl, st, sw, False, font_size, True)
        self.nodes[nid] = ref
        self.records.append({"id": nid, "kind": "rect", "x": x, "y": y, "w": w, "h": h, "lines": list(lines), "fill": fl, "stroke": st, "stroke_w": sw, "font_size": font_size})
        return ref

    def add_circle(self, cx: float, cy: float, r: float, lines: Sequence[str],
                   tone: str = "white", emphasis: str = "normal", font_size: float = 15.8) -> NodeRef:
        nid = self._next_id("circ")
        fl = "#FFFFFF" if tone == "white" else self.theme.get(f"{tone}_fill", "#EEF2F6")
        st = self.theme.get(tone, self.theme["primary"]) if tone != "white" else self.theme["primary"]
        sw = 2.2 if emphasis == "focal" else 1.5
        shape = f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fl}" stroke="{st}" stroke-width="{sw:.1f}"/>'
        txt = self._svg_text_lines(cx, cy, lines, font_size, color="#141C24", bold_first=True, sans=False)
        self.nodes_svg.append(shape)
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="circle">\n{shape}\n{txt}\n</g>')
        ref = NodeRef(nid, "circle", cx - r, cy - r, 2 * r, 2 * r, list(lines), fl, st, sw, False, font_size, True)
        self.nodes[nid] = ref
        self.records.append({"id": nid, "kind": "circle", "x": cx - r, "y": cy - r, "w": 2 * r, "h": 2 * r, "lines": list(lines), "fill": fl, "stroke": st, "stroke_w": sw, "font_size": font_size})
        return ref

    def add_data_stack(self, x: float, y: float, w: float, h: float, lines: Sequence[str],
                       tone: str = "neutral", font_size: float = 16.0) -> NodeRef:
        """Pure 2D orthographic dataset/ledger card (preserves strict 2D perspective consistency)."""
        nid = self._next_id("data")
        fl = self.theme.get(f"{tone}_fill", "#EAEFF3")
        st = self.theme.get(tone, self.theme["primary"])
        hdr_h = min(14.0, h * 0.20)
        body = (
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3.0" fill="{fl}" stroke="{st}" stroke-width="1.5"/>'
            f'<g data-role="graphic">'
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{hdr_h:.1f}" rx="2.0" fill="{st}" stroke="none"/>'
            f'<line x1="{x + 10:.1f}" y1="{y + hdr_h + 7:.1f}" x2="{x + w - 10:.1f}" y2="{y + hdr_h + 7:.1f}" stroke="{st}" stroke-width="0.9" opacity="0.35"/>'
            f'</g>'
        )
        txt = self._svg_text_lines(x + w / 2.0, y + hdr_h + (h - hdr_h) / 2.0 + 2.0, lines, font_size, color="#141C24", bold_first=True, sans=False)
        self.nodes_svg.append(body)
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="data_stack">\n{body}\n{txt}\n</g>')
        ref = NodeRef(nid, "rect", x, y, w, h, list(lines), fl, st, 1.5, False, font_size, True)
        self.nodes[nid] = ref
        self.records.append({"id": nid, "kind": "rect", "x": x, "y": y, "w": w, "h": h, "lines": list(lines), "fill": fl, "stroke": st, "stroke_w": 1.5, "font_size": font_size})
        return ref

    def add_cylinder_3d(self, x: float, y: float, w: float, h: float, lines: Sequence[str],
                        tone: str = "neutral", font_size: float = 15.8) -> NodeRef:
        """Flat-matte geometric database/reservoir cylinder (curved body + lighter top cap, zero gradients)."""
        nid = self._next_id("cyl")
        fl, st = self._resolve_tone(tone)
        top_fl = _blend_hex(fl, "#FFFFFF", 0.42)
        rx = w / 2.0
        ry = min(10.5, max(6.0, h * 0.13))
        cx = x + rx
        cy_top = y + ry
        cy_bot = y + h - ry
        body_path = (
            f'<path d="M {x:.1f},{cy_top:.1f} L {x:.1f},{cy_bot:.1f} '
            f'A {rx:.1f},{ry:.1f} 0 0,0 {x + w:.1f},{cy_bot:.1f} '
            f'L {x + w:.1f},{cy_top:.1f} Z" fill="{fl}" stroke="{st}" stroke-width="1.5"/>'
        )
        cap_el = (
            f'<ellipse cx="{cx:.1f}" cy="{cy_top:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" '
            f'fill="{top_fl}" stroke="{st}" stroke-width="1.5"/>'
        )
        shape_grp = f'<g id="{nid}" data-kind="cylinder">\n{body_path}\n{cap_el}\n</g>'
        txt_cy = y + h / 2.0 + ry * 0.65
        txt = self._svg_text_lines(cx, txt_cy, lines, font_size, color="#141C24", bold_first=True, sans=False)
        self.nodes_svg.append(shape_grp)
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="cylinder">\n{body_path}\n{cap_el}\n{txt}\n</g>')
        ref = NodeRef(
            nid, "cylinder", x, y, w, h, list(lines), fl, st, 1.5, False, font_size, True,
            meta={"cap_ry": ry},
        )
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "cylinder", "x": x, "y": y, "w": w, "h": h,
            "lines": list(lines), "fill": fl, "stroke": st, "stroke_w": 1.5, "font_size": font_size,
        })
        return ref

    def add_cylinder(self, x: float, y: float, w: float, h: float, lines: Sequence[str],
                     tone: str = "neutral", font_size: float = 15.8) -> NodeRef:
        """Crisp flat-matte database/reservoir cylinder primitive."""
        return self.add_cylinder_3d(x, y, w, h, lines, tone=tone, font_size=font_size)

    def add_ellipse(self, cx: float, cy: float, rx: float, ry: float, lines: Sequence[str],
                    tone: str = "white", emphasis: str = "normal", font_size: float = 15.8,
                    sans: bool = False) -> NodeRef:
        """Elliptical node for triggers, external forcings, equilibria, or global constraints."""
        nid = self._next_id("ell")
        fl, st = self._resolve_tone(tone)
        sw = 2.2 if emphasis == "focal" else 1.5
        el = f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fl}" stroke="{st}" stroke-width="{sw:.1f}"/>'
        txt = self._svg_text_lines(cx, cy, lines, font_size, color="#141C24", bold_first=True, sans=sans)
        self.nodes_svg.append(f'<g id="{nid}" data-kind="ellipse">{el}</g>')
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="ellipse">\n{el}\n{txt}\n</g>')
        ref = NodeRef(nid, "ellipse", cx - rx, cy - ry, 2.0 * rx, 2.0 * ry, list(lines), fl, st, sw, False, font_size, True)
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "ellipse", "x": cx - rx, "y": cy - ry, "w": 2.0 * rx, "h": 2.0 * ry,
            "lines": list(lines), "fill": fl, "stroke": st, "stroke_w": sw, "font_size": font_size,
        })
        return ref

    def add_stadium(self, x: float, y: float, w: float, h: float, lines: Sequence[str],
                    tone: str = "primary", emphasis: str = "normal", font_size: float = 16.0,
                    sans: bool = False) -> NodeRef:
        """True semicircular-end stadium terminal (<path>) for start/end deliverables or policy briefs."""
        nid = self._next_id("stad")
        fl, st = self._resolve_tone(tone)
        sw = 2.2 if emphasis == "focal" else 1.5
        r = min(h / 2.0, w / 2.0)
        x_l = x + r
        x_r = x + w - r
        path_d = (
            f"M {x_l:.1f},{y:.1f} L {x_r:.1f},{y:.1f} "
            f"A {r:.1f},{r:.1f} 0 0,1 {x_r:.1f},{y + h:.1f} "
            f"L {x_l:.1f},{y + h:.1f} "
            f"A {r:.1f},{r:.1f} 0 0,1 {x_l:.1f},{y:.1f} Z"
        )
        shape = f'<path d="{path_d}" fill="{fl}" stroke="{st}" stroke-width="{sw:.1f}"/>'
        txt = self._svg_text_lines(x + w / 2.0, y + h / 2.0, lines, font_size, color="#141C24", bold_first=True, sans=sans)
        self.nodes_svg.append(f'<g id="{nid}" data-kind="stadium">{shape}</g>')
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="stadium">\n{shape}\n{txt}\n</g>')
        ref = NodeRef(nid, "stadium", x, y, w, h, list(lines), fl, st, sw, False, font_size, True)
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "stadium", "x": x, "y": y, "w": w, "h": h,
            "lines": list(lines), "fill": fl, "stroke": st, "stroke_w": sw, "font_size": font_size,
        })
        return ref

    def add_diamond(self, cx: float, cy: float, w: float, h: float, lines: Sequence[str],
                    tone: str = "secondary", emphasis: str = "normal", font_size: float = 15.6,
                    sans: bool = False) -> NodeRef:
        """Rhombus decision/convergence gate auto-sized cleanly so centered text never clips slanted sides."""
        nid = self._next_id("diam")
        fl, st = self._resolve_tone(tone)
        sw = 2.2 if emphasis == "focal" else 1.5
        eff_fs = max(self._min_svg_px(), float(font_size))
        flat = [sub for ln in lines for sub in str(ln).split("\n")] if lines else []
        eff_w, eff_h = float(w), float(h)
        if flat:
            max_ch = max(len(s) for s in flat)
            est_tw = max_ch * eff_fs * 0.62 + 12.0
            est_th = len(flat) * eff_fs * 1.28 + 6.0
            norm_sum = (est_tw / max(1.0, eff_w)) + (est_th / max(1.0, eff_h))
            if norm_sum > 0.80:
                scale = norm_sum / 0.78
                eff_w = round(eff_w * scale, 1)
                eff_h = round(eff_h * scale, 1)
        x = cx - eff_w / 2.0
        y = cy - eff_h / 2.0
        pts = [(cx, y), (x + eff_w, cy), (cx, y + eff_h), (x, cy)]
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        shape = f'<polygon points="{pts_str}" fill="{fl}" stroke="{st}" stroke-width="{sw:.1f}"/>'
        txt = self._svg_text_lines(cx, cy, lines, font_size, color="#141C24", bold_first=True, sans=sans)
        self.nodes_svg.append(f'<g id="{nid}" data-kind="diamond">{shape}</g>')
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="diamond">\n{shape}\n{txt}\n</g>')
        ref = NodeRef(
            nid, "diamond", x, y, eff_w, eff_h, list(lines), fl, st, sw, False, font_size, True,
            meta={"points": pts},
        )
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "diamond", "x": x, "y": y, "w": eff_w, "h": eff_h,
            "lines": list(lines), "fill": fl, "stroke": st, "stroke_w": sw, "font_size": font_size,
        })
        return ref

    def add_hexagon(self, cx: float, cy: float, w: float, h: float, lines: Sequence[str],
                    tone: str = "primary", emphasis: str = "focal", font_size: float = 15.8,
                    sans: bool = False) -> NodeRef:
        """Flat-top hexagonal core for optimization engines, coupled dynamical solvers, or operators."""
        nid = self._next_id("hex")
        fl, st = self._resolve_tone(tone)
        sw = 2.2 if emphasis == "focal" else 1.5
        eff_w, eff_h = float(w), float(h)
        indent = min(eff_w * 0.16, eff_h * 0.42)
        x = cx - eff_w / 2.0
        y = cy - eff_h / 2.0
        pts = [
            (x + indent, y),
            (x + eff_w - indent, y),
            (x + eff_w, cy),
            (x + eff_w - indent, y + eff_h),
            (x + indent, y + eff_h),
            (x, cy),
        ]
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        shape = f'<polygon points="{pts_str}" fill="{fl}" stroke="{st}" stroke-width="{sw:.1f}"/>'
        txt = self._svg_text_lines(cx, cy, lines, font_size, color="#141C24", bold_first=True, sans=sans)
        self.nodes_svg.append(f'<g id="{nid}" data-kind="hexagon">{shape}</g>')
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="hexagon">\n{shape}\n{txt}\n</g>')
        ref = NodeRef(
            nid, "hexagon", x, y, eff_w, eff_h, list(lines), fl, st, sw, False, font_size, True,
            meta={"indent": indent, "points": pts},
        )
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "hexagon", "x": x, "y": y, "w": eff_w, "h": eff_h,
            "lines": list(lines), "fill": fl, "stroke": st, "stroke_w": sw, "font_size": font_size,
        })
        return ref

    def add_parallelogram(self, x: float, y: float, w: float, h: float, lines: Sequence[str],
                          skew: float = 16.0, tone: str = "neutral", emphasis: str = "normal",
                          font_size: float = 15.8, sans: bool = False) -> NodeRef:
        """Slanted parallelogram for data streams, feature pipelines, or input/output transformations."""
        nid = self._next_id("para")
        fl, st = self._resolve_tone(tone)
        sw = 2.2 if emphasis == "focal" else 1.5
        eff_skew = min(float(skew), w * 0.14)
        pts = [
            (x + eff_skew, y),
            (x + w, y),
            (x + w - eff_skew, y + h),
            (x, y + h),
        ]
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        shape = f'<polygon points="{pts_str}" fill="{fl}" stroke="{st}" stroke-width="{sw:.1f}"/>'
        txt = self._svg_text_lines(x + w / 2.0, y + h / 2.0, lines, font_size, color="#141C24", bold_first=True, sans=sans)
        self.nodes_svg.append(f'<g id="{nid}" data-kind="parallelogram">{shape}</g>')
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="parallelogram">\n{shape}\n{txt}\n</g>')
        ref = NodeRef(
            nid, "parallelogram", x, y, w, h, list(lines), fl, st, sw, False, font_size, True,
            meta={"skew": eff_skew, "points": pts},
        )
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "parallelogram", "x": x, "y": y, "w": w, "h": h,
            "lines": list(lines), "fill": fl, "stroke": st, "stroke_w": sw, "font_size": font_size,
        })
        return ref

    def add_chevron_stage(self, x: float, y: float, w: float, h: float, title: str,
                          tone: str = "primary", tip: float = 14.0, first: bool = False,
                          font_size: float = 16.8) -> NodeRef:
        """Interlocking horizontal chevron arrow-polygon for clean multi-stage headers."""
        nid = self._next_id("chev")
        fl = self.theme[tone] if tone in ("primary", "secondary") else self.theme["primary_fill"]
        txt_c = "#FFFFFF" if tone in ("primary", "secondary") else "#141C24"
        st = self.theme["primary"]
        eff_tip = min(float(tip), w * 0.18, h * 0.55)
        cy = y + h / 2.0
        if first:
            pts = [(x, y), (x + w - eff_tip, y), (x + w, cy), (x + w - eff_tip, y + h), (x, y + h)]
            txt_cx = x + (w - eff_tip * 0.45) / 2.0
        else:
            pts = [(x, y), (x + w - eff_tip, y), (x + w, cy), (x + w - eff_tip, y + h), (x, y + h), (x + eff_tip, cy)]
            txt_cx = x + w / 2.0 + eff_tip * 0.12
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        shape = f'<polygon points="{pts_str}" fill="{fl}" stroke="{st}" stroke-width="1.3" data-role="banner"/>'
        txt = self._svg_text_lines(txt_cx, cy, [title], font_size, color=txt_c, bold_first=True, sans=True)
        self.nodes_svg.append(f'<g id="{nid}" data-kind="chevron">{shape}</g>')
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="chevron">\n{shape}\n{txt}\n</g>')
        ref = NodeRef(
            nid, "chevron", x, y, w, h, [title], fl, st, 1.3, False, font_size, True,
            meta={"tip": eff_tip, "first": first, "points": pts},
        )
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "chevron", "x": x, "y": y, "w": w, "h": h,
            "lines": [title], "fill": fl, "stroke": st, "stroke_w": 1.3, "font_size": font_size, "text_color": txt_c,
        })
        return ref

    def add_callout_note(self, x: float, y: float, lines: Sequence[str],
                         target_pt: Optional[Tuple[float, float]] = None,
                         align: str = "left", color: str = "#3A4652",
                         font_size: float = 15.6, sans: bool = True) -> NodeRef:
        """Frameless calm side annotation (bare slate text + optional hairline leader with tiny dot anchor)."""
        nid = self._next_id("note")
        flat = [sub for ln in lines for sub in str(ln).split("\n")] if lines else []
        eff_fs = max(self._min_svg_px(), float(font_size))
        anc = "start" if align == "left" else ("end" if align == "right" else "middle")
        est_w = max(44.0, max((len(s) for s in flat), default=4) * eff_fs * 0.54)
        est_h = max(eff_fs * 1.25, len(flat) * eff_fs * 1.26)
        if align == "left":
            bx = float(x)
        elif align == "right":
            bx = float(x) - est_w
        else:
            bx = float(x) - est_w / 2.0
        by = float(y) - est_h / 2.0

        leader_svg = ""
        if target_pt is not None:
            tx, ty = float(target_pt[0]), float(target_pt[1])
            if tx < bx:
                sx, sy = bx - 6.0, float(y)
            elif tx > bx + est_w:
                sx, sy = bx + est_w + 6.0, float(y)
            elif ty < by:
                sx, sy = bx + est_w / 2.0, by - 4.0
            else:
                sx, sy = bx + est_w / 2.0, by + est_h + 4.0
            leader_svg = (
                f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" '
                f'stroke="#64748B" stroke-width="1.0" data-role="leader"/>'
                f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="2.5" fill="#64748B" data-role="graphic"/>'
            )
            self.arrows_svg.append(leader_svg)

        txt = self._svg_text_lines(
            float(x), float(y), flat, eff_fs, color=color, bold_first=True,
            sans=sans, role="callout", anchor=anc,
        )
        self.labels_svg.append(f'<g id="{nid}" data-kind="callout_note">\n{txt}\n</g>')
        self.grouped_svg.append(f'<g id="{nid}" data-kind="callout_note">\n{leader_svg}\n{txt}\n</g>')
        ref = NodeRef(nid, "callout_note", bx, by, est_w, est_h, flat, "none", "none", 0.0, False, eff_fs, True)
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "callout_note", "x": bx, "y": by, "w": est_w, "h": est_h,
            "lines": flat, "fill": "none", "stroke": "none", "stroke_w": 0.0,
            "borderless": True, "font_size": eff_fs, "text_color": color,
        })
        return ref

    def add_ring_hub(self, cx: float, cy: float, r_center: float, r_orbit: float,
                     center_lines: Sequence[str], spoke_items: Sequence[Any],
                     tone: str = "primary") -> Tuple[NodeRef, List[NodeRef]]:
        """Radial hub-and-spoke ring architecture (hairline orbit + central focal hexagon + geometric spokes)."""
        orbit_svg = (
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_orbit:.1f}" fill="none" '
            f'stroke="{self.theme["zone_stroke"]}" stroke-width="1.2" stroke-dasharray="5,4" data-role="graphic"/>'
        )
        self.zones_svg.append(orbit_svg)
        self.grouped_svg.append(orbit_svg)

        eff_fs = max(self._min_svg_px(), 15.6)
        c_flat = [sub for ln in center_lines for sub in str(ln).split("\n")]
        c_max_ch = max((len(s) for s in c_flat), default=4)
        hub_w = max(r_center * 2.15, c_max_ch * eff_fs * 0.64 + 34.0)
        hub_h = max(r_center * 1.50, len(c_flat) * eff_fs * 1.38 + 20.0)
        hub = self.add_hexagon(cx, cy, hub_w, hub_h, c_flat, tone=tone, emphasis="focal", font_size=eff_fs)

        n = len(spoke_items)
        preset_angles: Dict[int, List[float]] = {
            1: [-90.0],
            2: [180.0, 0.0],
            3: [-90.0, 30.0, 150.0],
            4: [-90.0, 0.0, 90.0, 180.0],
            5: [-90.0, -24.0, 42.0, 138.0, 204.0],
            6: [-90.0, -30.0, 30.0, 90.0, 150.0, 210.0],
            8: [-90.0, -45.0, 0.0, 45.0, 90.0, 135.0, 180.0, 225.0],
        }
        if n in preset_angles:
            angles_deg = preset_angles[n]
        else:
            angles_deg = []
            for i in range(n):
                a = -90.0 + (360.0 * i) / max(1, n)
                mod90 = abs(a) % 90.0
                if 1.5 < mod90 < 18.5:
                    a += 20.0 - mod90
                elif 71.5 < mod90 < 88.5:
                    a -= mod90 - 70.0
                angles_deg.append(a)

        default_shapes = ("ellipse", "hexagon", "circle")
        default_tones = ("white", "secondary", "neutral")
        spokes: List[NodeRef] = []
        for idx, item in enumerate(spoke_items):
            if isinstance(item, dict):
                s_lines = item.get("lines", ["Node"])
                s_shape = item.get("shape", default_shapes[idx % len(default_shapes)])
                s_tone = item.get("tone", default_tones[idx % len(default_tones)])
                s_dir = item.get("direction", "out")
            elif isinstance(item, str):
                s_lines = item.split("\n")
                s_shape = default_shapes[idx % len(default_shapes)]
                s_tone = default_tones[idx % len(default_tones)]
                s_dir = "out"
            else:
                s_lines = list(item)
                s_shape = default_shapes[idx % len(default_shapes)]
                s_tone = default_tones[idx % len(default_tones)]
                s_dir = "out"

            s_flat = [sub for ln in s_lines for sub in str(ln).split("\n")]
            max_ch = max((len(s) for s in s_flat), default=4)
            est_w = max_ch * eff_fs * 0.58 + 16.0
            est_h = len(s_flat) * eff_fs * 1.32 + 12.0
            ang = math.radians(angles_deg[idx])
            sx = cx + r_orbit * math.cos(ang)
            sy = cy + r_orbit * math.sin(ang)

            if s_shape == "circle":
                rad = max(36.0, math.hypot(est_w / 2.0, est_h / 2.0) + 6.0)
                node = self.add_circle(sx, sy, rad, s_flat, tone=s_tone, font_size=eff_fs)
            elif s_shape == "hexagon":
                hw = max(108.0, est_w + 34.0)
                hh = max(56.0, est_h + 14.0)
                node = self.add_hexagon(sx, sy, hw, hh, s_flat, tone=s_tone, emphasis="normal", font_size=eff_fs)
            else:
                rx = max(56.0, est_w * 0.76)
                ry = max(32.0, est_h * 0.80)
                node = self.add_ellipse(sx, sy, rx, ry, s_flat, tone=s_tone, font_size=eff_fs)
            spokes.append(node)

            if s_dir == "in":
                p1 = node.ray_port(hub.cx, hub.cy)
                p2 = hub.ray_port(node.cx, node.cy)
                self.add_arrow_pts(p1, p2, tier="normal", src_id=node.node_id, dst_id=hub.node_id)
            else:
                p1 = hub.ray_port(node.cx, node.cy)
                p2 = node.ray_port(hub.cx, hub.cy)
                self.add_arrow_pts(p1, p2, tier="normal", src_id=hub.node_id, dst_id=node.node_id)
        return hub, spokes

    def add_iso_slab(self, cx: float, cy: float, w: float = 380.0, d: float = 112.0,
                     thickness: float = 12.0, title: str = "", tone: str = "primary",
                     segments: Optional[Sequence[Tuple[float, float, float, float, str, str]]] = None,
                     grid_divisions: Optional[Tuple[int, int]] = (3, 2),
                     label_side: str = "left", font_size: float = 16.0) -> NodeRef:
        """Flat-matte 2.5D isometric horizontal slab with optional top-face grid, segments, and calm side label."""
        nid = self._next_id("slab")
        base_fl, st = self._resolve_tone(tone)
        top_fl = _blend_hex(base_fl, "#FFFFFF", 0.34)
        front_fl = _blend_hex(base_fl, st, 0.20)
        right_fl = _blend_hex(base_fl, st, 0.42)

        p_bl = (cx - w * 0.50, cy + d * 0.50)
        p_br = (cx + w * 0.16, cy + d * 0.50)
        p_tr = (cx + w * 0.50, cy - d * 0.50)
        p_tl = (cx - w * 0.16, cy - d * 0.50)
        corners = (p_bl, p_br, p_tr, p_tl)

        def _iso_xy(u: float, v: float) -> Tuple[float, float]:
            px = (1.0 - u) * (1.0 - v) * p_bl[0] + u * (1.0 - v) * p_br[0] + u * v * p_tr[0] + (1.0 - u) * v * p_tl[0]
            py = (1.0 - u) * (1.0 - v) * p_bl[1] + u * (1.0 - v) * p_br[1] + u * v * p_tr[1] + (1.0 - u) * v * p_tl[1]
            return (px, py)

        def _poly_str(pts: Sequence[Tuple[float, float]]) -> str:
            return " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)

        t = float(thickness)
        front_pts = [p_bl, p_br, (p_br[0], p_br[1] + t), (p_bl[0], p_bl[1] + t)]
        right_pts = [p_br, p_tr, (p_tr[0], p_tr[1] + t), (p_br[0], p_br[1] + t)]
        top_pts = [p_bl, p_br, p_tr, p_tl]

        parts = [
            f'<polygon points="{_poly_str(front_pts)}" fill="{front_fl}" stroke="{st}" stroke-width="1.3" data-kind="iso_side"/>',
            f'<polygon points="{_poly_str(right_pts)}" fill="{right_fl}" stroke="{st}" stroke-width="1.3" data-kind="iso_side"/>',
            f'<polygon points="{_poly_str(top_pts)}" fill="{top_fl}" stroke="{st}" stroke-width="1.5" data-role="iso_top"/>',
        ]
        if grid_divisions:
            nx, ny = int(grid_divisions[0]), int(grid_divisions[1])
            for i in range(1, nx):
                a, b = _iso_xy(i / float(nx), 0.0), _iso_xy(i / float(nx), 1.0)
                parts.append(
                    f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
                    f'stroke="{st}" stroke-width="0.75" opacity="0.30" data-role="graphic"/>'
                )
            for j in range(1, ny):
                a, b = _iso_xy(0.0, j / float(ny)), _iso_xy(1.0, j / float(ny))
                parts.append(
                    f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
                    f'stroke="{st}" stroke-width="0.75" opacity="0.30" data-role="graphic"/>'
                )

        seg_labels: List[str] = []
        seg_fs = max(self._min_svg_px(), float(font_size) - 0.4)
        if segments:
            for seg in segments:
                u0, v0, u1, v1, seg_label, seg_tone = seg
                pu = min(0.025, (u1 - u0) * 0.06)
                pv = min(0.04, (v1 - v0) * 0.08)
                s_pts = [
                    _iso_xy(u0 + pu, v0 + pv),
                    _iso_xy(u1 - pu, v0 + pv),
                    _iso_xy(u1 - pu, v1 - pv),
                    _iso_xy(u0 + pu, v1 - pv),
                ]
                s_fl, s_st = self._resolve_tone(seg_tone)
                parts.append(
                    f'<polygon points="{_poly_str(s_pts)}" fill="{s_fl}" stroke="{s_st}" '
                    f'stroke-width="1.15" data-role="graphic"/>'
                )
                if seg_label:
                    scx, scy = _iso_xy(0.5 * (u0 + u1), 0.5 * (v0 + v1))
                    seg_labels.append(
                        self._svg_text_lines(
                            scx, scy, seg_label.split("\n"), seg_fs, color="#141C24",
                            bold_first=True, sans=True, role="node", halo=True,
                        )
                    )

        leader_parts: List[str] = []
        title_svg = ""
        if title:
            title_lines = title.split("\n")
            if label_side == "right":
                edge_pt = _iso_xy(1.0, 0.5)
                tx = cx + w * 0.50 + 22.0
                leader_parts.append(
                    f'<line x1="{edge_pt[0]:.1f}" y1="{edge_pt[1]:.1f}" x2="{tx - 8.0:.1f}" y2="{edge_pt[1]:.1f}" '
                    f'stroke="#64748B" stroke-width="1.0" data-role="leader"/>'
                    f'<circle cx="{edge_pt[0]:.1f}" cy="{edge_pt[1]:.1f}" r="2.5" fill="{st}" data-role="graphic"/>'
                )
                title_svg = self._svg_text_lines(
                    tx, edge_pt[1], title_lines, font_size, color=st, bold_first=True,
                    sans=True, role="callout", anchor="start",
                )
            else:
                edge_pt = _iso_xy(0.0, 0.5)
                tx = cx - w * 0.50 - 22.0
                leader_parts.append(
                    f'<line x1="{tx + 8.0:.1f}" y1="{edge_pt[1]:.1f}" x2="{edge_pt[0]:.1f}" y2="{edge_pt[1]:.1f}" '
                    f'stroke="#64748B" stroke-width="1.0" data-role="leader"/>'
                    f'<circle cx="{edge_pt[0]:.1f}" cy="{edge_pt[1]:.1f}" r="2.5" fill="{st}" data-role="graphic"/>'
                )
                title_svg = self._svg_text_lines(
                    tx, edge_pt[1], title_lines, font_size, color=st, bold_first=True,
                    sans=True, role="callout", anchor="end",
                )

        geom_str = "\n".join(parts + leader_parts)
        lbl_str = "\n".join([s for s in seg_labels + ([title_svg] if title_svg else []) if s])
        self.nodes_svg.append(f'<g id="{nid}" data-kind="iso_slab">\n{geom_str}\n</g>')
        if lbl_str:
            self.labels_svg.append(lbl_str)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="iso_slab">\n{geom_str}\n{lbl_str}\n</g>')

        bx = cx - w * 0.50
        by = cy - d * 0.50
        bh = d + t
        ref = NodeRef(
            nid, "iso_slab", bx, by, w, bh, title.split("\n") if title else [],
            top_fl, st, 1.5, False, font_size, True,
            meta={"iso_corners": corners, "thickness": t, "points": top_pts},
        )
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "iso_slab", "x": bx, "y": by, "w": w, "h": bh,
            "lines": title.split("\n") if title else [], "fill": top_fl, "stroke": st,
            "stroke_w": 1.5, "font_size": font_size,
        })
        return ref

    def add_iso_prism(self, slab: NodeRef, u: float, v: float, du: float = 0.16, dv: float = 0.22,
                      h_px: float = 24.0, label: str = "", tone: str = "secondary") -> NodeRef:
        """Extrude a crisp flat-matte 3D isometric prism standing on slab's top face at (u, v)."""
        nid = self._next_id("prism")
        base_fl, st = self._resolve_tone(tone)
        top_fl = _blend_hex(base_fl, "#FFFFFF", 0.26)
        front_fl = _blend_hex(base_fl, st, 0.24)
        right_fl = _blend_hex(base_fl, st, 0.48)

        u0 = max(0.02, float(u) - float(du) / 2.0)
        u1 = min(0.98, float(u) + float(du) / 2.0)
        v0 = max(0.02, float(v) - float(dv) / 2.0)
        v1 = min(0.98, float(v) + float(dv) / 2.0)
        b_bl = slab.iso_pt(u0, v0)
        b_br = slab.iso_pt(u1, v0)
        b_tr = slab.iso_pt(u1, v1)
        b_tl = slab.iso_pt(u0, v1)
        hp = float(h_px)
        t_bl = (b_bl[0], b_bl[1] - hp)
        t_br = (b_br[0], b_br[1] - hp)
        t_tr = (b_tr[0], b_tr[1] - hp)
        t_tl = (b_tl[0], b_tl[1] - hp)

        def _poly_str(pts: Sequence[Tuple[float, float]]) -> str:
            return " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)

        front_pts = [b_bl, b_br, t_br, t_bl]
        right_pts = [b_br, b_tr, t_tr, t_br]
        top_pts = [t_bl, t_br, t_tr, t_tl]
        geom = "\n".join([
            f'<polygon points="{_poly_str(front_pts)}" fill="{front_fl}" stroke="{st}" stroke-width="1.2" data-kind="iso_side"/>',
            f'<polygon points="{_poly_str(right_pts)}" fill="{right_fl}" stroke="{st}" stroke-width="1.2" data-kind="iso_side"/>',
            f'<polygon points="{_poly_str(top_pts)}" fill="{top_fl}" stroke="{st}" stroke-width="1.3" data-role="iso_top"/>',
        ])

        all_pts = [b_bl, b_br, b_tr, b_tl, t_bl, t_br, t_tr, t_tl]
        min_x = min(p[0] for p in all_pts)
        max_x = max(p[0] for p in all_pts)
        min_y = min(p[1] for p in all_pts)
        max_y = max(p[1] for p in all_pts)
        top_cx = 0.25 * (t_bl[0] + t_br[0] + t_tr[0] + t_tl[0])

        txt = ""
        p_fs = max(self._min_svg_px(), 15.6)
        if label:
            txt = self._svg_text_lines(
                top_cx, min_y - 9.0, label.split("\n"), p_fs, color="#141C24",
                bold_first=True, sans=True, role="callout", halo=True,
            )

        self.nodes_svg.append(f'<g id="{nid}" data-kind="iso_prism">\n{geom}\n</g>')
        if txt:
            self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="iso_prism">\n{geom}\n{txt}\n</g>')
        ref = NodeRef(
            nid, "iso_prism", min_x, min_y, max_x - min_x, max_y - min_y,
            label.split("\n") if label else [], top_fl, st, 1.3, False, p_fs, True,
            meta={"iso_corners": (t_bl, t_br, t_tr, t_tl), "base_corners": (b_bl, b_br, b_tr, b_tl), "points": top_pts},
        )
        self.nodes[nid] = ref
        self.records.append({
            "id": nid, "kind": "iso_prism", "x": min_x, "y": min_y, "w": max_x - min_x, "h": max_y - min_y,
            "lines": label.split("\n") if label else [], "fill": top_fl, "stroke": st,
            "stroke_w": 1.3, "font_size": p_fs,
        })
        return ref

    def add_banner(self, x: float, y: float, w: float, h: float, title: str,
                   tone: str = "primary", font_size: float = 17.5) -> NodeRef:
        nid = self._next_id("banner")
        fl = self.theme[tone] if tone in ("primary", "secondary") else self.theme["primary_fill"]
        txt_c = "#FFFFFF" if tone in ("primary", "secondary") else "#141C24"
        st = self.theme["primary"]
        shape = f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3" fill="{fl}" stroke="{st}" stroke-width="1.4" data-role="banner"/>'
        txt = self._svg_text_lines(x + w / 2.0, y + h / 2.0, [title], font_size, color=txt_c, bold_first=True, sans=True)
        self.nodes_svg.append(shape)
        self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="banner">\n{shape}\n{txt}\n</g>')
        ref = NodeRef(nid, "rect", x, y, w, h, [title], fl, st, 1.4, False, font_size, True)
        self.nodes[nid] = ref
        self.records.append({"id": nid, "kind": "banner", "x": x, "y": y, "w": w, "h": h, "lines": [title], "fill": fl, "stroke": st, "stroke_w": 1.4, "font_size": font_size, "text_color": txt_c})
        return ref

    def add_micro_chart(self, x: float, y: float, w: float, h: float, kind: str = "bars", caption: str = "") -> NodeRef:
        nid = self._next_id("micro")
        st, sc, ac = self.theme["primary"], self.theme["secondary"], self.theme["accent"]
        parts = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3" fill="#FFFFFF" stroke="{st}" stroke-width="1.3"/>']
        gx, gy, gw, gh = x + 12, y + 8, w - 24, h - (28 if caption else 16)
        parts.append(f'<polyline points="{gx:.1f},{gy:.1f} {gx:.1f},{gy+gh:.1f} {gx+gw:.1f},{gy+gh:.1f}" fill="none" stroke="#33414E" stroke-width="1.3" data-role="graphic"/>')
        if kind == "bars":
            heights = [0.90, 0.66, 0.44, 0.28, 0.17, 0.10]
            bw = gw / (len(heights) * 1.48)
            for i, hr in enumerate(heights):
                bx = gx + 4 + i * bw * 1.42
                bh = gh * hr
                parts.append(f'<rect x="{bx:.1f}" y="{gy+gh-bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{ac if i == 0 else sc}" data-role="graphic"/>')
        elif kind == "curve":
            pts, pts2 = [], []
            for i in range(16):
                t = i / 15.0
                px = gx + 3 + t * (gw - 6)
                pts.append(f"{px:.1f},{gy + gh * (0.85 - 0.72 * math.exp(-((t - 0.42) ** 2) / 0.06)):.1f}")
                pts2.append(f"{px:.1f},{gy + gh * (0.85 - 0.48 * math.exp(-((t - 0.56) ** 2) / 0.11)):.1f}")
            parts.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{st}" stroke-width="2.1" data-role="graphic"/>')
            parts.append(f'<polyline points="{" ".join(pts2)}" fill="none" stroke="{ac}" stroke-width="1.6" stroke-dasharray="4,2" data-role="graphic"/>')
        txt = ""
        mc_fs = max(self._min_svg_px(), 15.6)
        if caption:
            txt = f'<text x="{x+w/2:.1f}" y="{y+h-6:.1f}" text-anchor="middle" font-family="{self.sans_family}" font-size="{mc_fs:.1f}" font-weight="700" fill="{st}">{_format_svg_math_inline(caption)}</text>'
        self.nodes_svg.append("\n".join(parts))
        if txt:
            self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="micro">\n' + "\n".join(parts) + f'\n{txt}\n</g>')
        ref = NodeRef(nid, "rect", x, y, w, h, [caption] if caption else [], "#FFFFFF", st, 1.3, False, 15.6, True)
        self.nodes[nid] = ref
        self.records.append({"id": nid, "kind": "rect", "x": x, "y": y, "w": w, "h": h, "lines": [caption] if caption else [], "fill": "#FFFFFF", "stroke": st, "stroke_w": 1.3, "font_size": 15.6})
        return ref

    def add_icon_badge(self, cx: float, cy: float, r: float, icon: str, caption: str = "", caption_pos: str = "bottom") -> NodeRef:
        """Universal cross-year monochrome silhouettes: geometry, wave, stair, balance, gear, globe, network, bridge, bus, person, shield, document."""
        nid = self._next_id("icon")
        st, fl = self.theme["primary"], self.theme["primary_fill"]
        parts = [f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fl}" stroke="{st}" stroke-width="1.6"/>']
        s = r * 0.54
        if icon == "geometry":
            parts.append(f'<path d="M {cx-s*0.65:.1f},{cy+s*0.45:.1f} L {cx-s*0.65:.1f},{cy-s*0.65:.1f} M {cx-s*0.65:.1f},{cy+s*0.45:.1f} L {cx+s*0.7:.1f},{cy+s*0.45:.1f} M {cx-s*0.65:.1f},{cy+s*0.45:.1f} L {cx+s*0.35:.1f},{cy-s*0.35:.1f}" fill="none" stroke="{st}" stroke-width="1.9" data-role="graphic"/>')
        elif icon == "wave":
            parts.append(f'<path d="M {cx-s*0.75:.1f},{cy:.1f} Q {cx-s*0.35:.1f},{cy-s*0.8:.1f} {cx:.1f},{cy:.1f} T {cx+s*0.75:.1f},{cy:.1f}" fill="none" stroke="{st}" stroke-width="2.0" data-role="graphic"/>')
        elif icon == "stair":
            parts.append(f'<polyline points="{cx-s*0.7:.1f},{cy+s*0.55:.1f} {cx-s*0.2:.1f},{cy+s*0.55:.1f} {cx-s*0.2:.1f},{cy+s*0.1:.1f} {cx+s*0.25:.1f},{cy+s*0.1:.1f} {cx+s*0.25:.1f},{cy-s*0.35:.1f} {cx+s*0.7:.1f},{cy-s*0.35:.1f}" fill="none" stroke="{st}" stroke-width="2.0" data-role="graphic"/>')
        elif icon == "network":
            pts = [(cx - s * 0.6, cy - s * 0.4), (cx + s * 0.6, cy - s * 0.35), (cx, cy + s * 0.55), (cx - s * 0.55, cy + s * 0.45)]
            for a, b in [(0, 1), (0, 2), (1, 2), (0, 3), (2, 3)]:
                parts.append(f'<line x1="{pts[a][0]:.1f}" y1="{pts[a][1]:.1f}" x2="{pts[b][0]:.1f}" y2="{pts[b][1]:.1f}" stroke="{st}" stroke-width="1.4" data-role="graphic"/>')
            for px, py in pts:
                parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.2" fill="{st}" data-role="graphic"/>')
        elif icon == "bridge":
            parts.append(f'<path d="M {cx-s:.1f},{cy+s*0.35:.1f} L {cx+s:.1f},{cy+s*0.35:.1f} M {cx-s*0.6:.1f},{cy+s*0.35:.1f} L {cx-s*0.6:.1f},{cy-s*0.55:.1f} M {cx+s*0.6:.1f},{cy+s*0.35:.1f} L {cx+s*0.6:.1f},{cy-s*0.55:.1f} M {cx-s:.1f},{cy+s*0.35:.1f} Q {cx:.1f},{cy-s*0.6:.1f} {cx+s:.1f},{cy+s*0.35:.1f}" fill="none" stroke="{st}" stroke-width="1.8" data-role="graphic"/>')
        elif icon in ("bus", "transit"):
            parts.append(f'<rect x="{cx-s*0.72:.1f}" y="{cy-s*0.48:.1f}" width="{s*1.44:.1f}" height="{s*0.86:.1f}" rx="2" fill="none" stroke="{st}" stroke-width="1.7" data-role="graphic"/>')
            parts.append(f'<line x1="{cx-s*0.72:.1f}" y1="{cy:.1f}" x2="{cx+s*0.72:.1f}" y2="{cy:.1f}" stroke="{st}" stroke-width="1.2" data-role="graphic"/>')
            parts.append(f'<circle cx="{cx-s*0.38:.1f}" cy="{cy+s*0.48:.1f}" r="{s*0.18:.1f}" fill="{st}" data-role="graphic"/>')
            parts.append(f'<circle cx="{cx+s*0.38:.1f}" cy="{cy+s*0.48:.1f}" r="{s*0.18:.1f}" fill="{st}" data-role="graphic"/>')
        elif icon == "person":
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy-s*0.36:.1f}" r="{s*0.3:.1f}" fill="none" stroke="{st}" stroke-width="1.8" data-role="graphic"/>')
            parts.append(f'<path d="M {cx-s*0.55:.1f},{cy+s*0.62:.1f} Q {cx:.1f},{cy-s*0.05:.1f} {cx+s*0.55:.1f},{cy+s*0.62:.1f}" fill="none" stroke="{st}" stroke-width="1.8" data-role="graphic"/>')
        elif icon == "shield":
            parts.append(f'<path d="M {cx:.1f},{cy-s*0.68:.1f} L {cx+s*0.58:.1f},{cy-s*0.4:.1f} L {cx+s*0.5:.1f},{cy+s*0.2:.1f} L {cx:.1f},{cy+s*0.7:.1f} L {cx-s*0.5:.1f},{cy+s*0.2:.1f} L {cx-s*0.58:.1f},{cy-s*0.4:.1f} Z" fill="none" stroke="{st}" stroke-width="1.7" data-role="graphic"/>')
        elif icon == "globe":
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s*0.68:.1f}" fill="none" stroke="{st}" stroke-width="1.6" data-role="graphic"/>')
            parts.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{s*0.32:.1f}" ry="{s*0.68:.1f}" fill="none" stroke="{st}" stroke-width="1.3" data-role="graphic"/>')
            parts.append(f'<line x1="{cx-s*0.68:.1f}" y1="{cy:.1f}" x2="{cx+s*0.68:.1f}" y2="{cy:.1f}" stroke="{st}" stroke-width="1.3" data-role="graphic"/>')
        else:  # document / default
            parts.append(f'<rect x="{cx-s*0.52:.1f}" y="{cy-s*0.62:.1f}" width="{s*1.04:.1f}" height="{s*1.24:.1f}" rx="1.5" fill="#FFFFFF" stroke="{st}" stroke-width="1.6" data-role="graphic"/>')
            parts.append(f'<line x1="{cx-s*0.3:.1f}" y1="{cy-s*0.18:.1f}" x2="{cx+s*0.3:.1f}" y2="{cy-s*0.18:.1f}" stroke="{st}" stroke-width="1.4" data-role="graphic"/>')
            parts.append(f'<line x1="{cx-s*0.3:.1f}" y1="{cy+s*0.18:.1f}" x2="{cx+s*0.3:.1f}" y2="{cy+s*0.18:.1f}" stroke="{st}" stroke-width="1.4" data-role="graphic"/>')
        txt = ""
        ic_fs = max(self._min_svg_px(), 15.6)
        if caption:
            ty = (cy - r - 8.0) if caption_pos == "top" else (cy + r + 18.0)
            txt = f'<text x="{cx:.1f}" y="{ty:.1f}" text-anchor="middle" font-family="{self.sans_family}" font-size="{ic_fs:.1f}" font-weight="700" fill="#16202A">{_format_svg_math_inline(caption)}</text>'
        self.nodes_svg.append("\n".join(parts))
        if txt:
            self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="icon">\n' + "\n".join(parts) + f'\n{txt}\n</g>')
        ref = NodeRef(nid, "circle", cx - r, cy - r, 2 * r, 2 * r, [caption] if caption else [], fl, st, 1.6, False, 15.6, True)
        self.nodes[nid] = ref
        self.records.append({"id": nid, "kind": "circle", "x": cx - r, "y": cy - r, "w": 2 * r, "h": 2 * r, "lines": [caption] if caption else [], "fill": fl, "stroke": st, "stroke_w": 1.6, "font_size": 15.6})
        return ref

    def add_scene_field(self, x: float, y: float, w: float, h: float, style: str = "grid", title: str = "") -> NodeRef:
        """Muted domain-grounded spatial scene backdrop (court, pitch, corridor, basin, grid) in pure 2D."""
        nid = self._next_id("scene")
        pal_bg = {
            "court": ("#F5EFE4", "#C8B89E"),    # muted hardwood court tone
            "pitch": ("#EAF2EC", "#8DAA96"),    # muted turf pitch tone
            "corridor": ("#EEF2F6", "#8B9AA8"), # muted transit/road corridor
            "basin": ("#EBF3F7", "#7D9FB3"),    # muted hydrologic basin
            "grid": ("#F6F8FA", "#B8C4CE"),     # clean coordinate grid
        }
        bg, line_c = pal_bg.get(style, pal_bg["grid"])
        parts = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="{bg}" stroke="{self.theme["primary"]}" stroke-width="1.3"/>']
        top_pad = 30.0 if title else 10.0
        fx, fy, fw, fh = x + 12.0, y + top_pad, w - 24.0, h - top_pad - 12.0
        parts.append(f'<rect x="{fx:.1f}" y="{fy:.1f}" width="{fw:.1f}" height="{fh:.1f}" fill="none" stroke="{line_c}" stroke-width="1.1" data-role="graphic"/>')
        if style == "court":
            mx, my = fx + fw / 2.0, fy + fh / 2.0
            parts.append(f'<line x1="{mx:.1f}" y1="{fy:.1f}" x2="{mx:.1f}" y2="{fy+fh:.1f}" stroke="{line_c}" stroke-width="1.1" data-role="graphic"/>')
            parts.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{min(fw, fh)*0.16:.1f}" fill="none" stroke="{line_c}" stroke-width="1.1" data-role="graphic"/>')
            kw, kh = fw * 0.19, fh * 0.38
            parts.append(f'<rect x="{fx:.1f}" y="{my-kh/2:.1f}" width="{kw:.1f}" height="{kh:.1f}" fill="none" stroke="{line_c}" stroke-width="1.0" data-role="graphic"/>')
            parts.append(f'<rect x="{fx+fw-kw:.1f}" y="{my-kh/2:.1f}" width="{kw:.1f}" height="{kh:.1f}" fill="none" stroke="{line_c}" stroke-width="1.0" data-role="graphic"/>')
            arc_r = fh * 0.36
            parts.append(f'<path d="M {fx:.1f},{my-arc_r:.1f} A {arc_r:.1f},{arc_r:.1f} 0 0,1 {fx:.1f},{my+arc_r:.1f}" fill="none" stroke="{line_c}" stroke-width="1.0" stroke-dasharray="4,3" data-role="graphic"/>')
            parts.append(f'<path d="M {fx+fw:.1f},{my-arc_r:.1f} A {arc_r:.1f},{arc_r:.1f} 0 0,0 {fx+fw:.1f},{my+arc_r:.1f}" fill="none" stroke="{line_c}" stroke-width="1.0" stroke-dasharray="4,3" data-role="graphic"/>')
        elif style == "pitch":
            mx, my = fx + fw / 2.0, fy + fh / 2.0
            parts.append(f'<line x1="{mx:.1f}" y1="{fy:.1f}" x2="{mx:.1f}" y2="{fy+fh:.1f}" stroke="{line_c}" stroke-width="1.1" data-role="graphic"/>')
            parts.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{min(fw, fh)*0.17:.1f}" fill="none" stroke="{line_c}" stroke-width="1.1" data-role="graphic"/>')
            bw, bh = fw * 0.15, fh * 0.54
            parts.append(f'<rect x="{fx:.1f}" y="{my-bh/2:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="none" stroke="{line_c}" stroke-width="1.0" data-role="graphic"/>')
            parts.append(f'<rect x="{fx+fw-bw:.1f}" y="{my-bh/2:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="none" stroke="{line_c}" stroke-width="1.0" data-role="graphic"/>')
        elif style == "corridor":
            for frac in (0.33, 0.67):
                ly = fy + fh * frac
                parts.append(f'<line x1="{fx:.1f}" y1="{ly:.1f}" x2="{fx+fw:.1f}" y2="{ly:.1f}" stroke="{line_c}" stroke-width="1.0" stroke-dasharray="6,4" data-role="graphic"/>')
        elif style == "basin":
            for frac in (0.28, 0.56, 0.80):
                ly = fy + fh * frac
                parts.append(f'<path d="M {fx:.1f},{ly:.1f} Q {fx+fw*0.35:.1f},{ly-8:.1f} {fx+fw*0.65:.1f},{ly+6:.1f} T {fx+fw:.1f},{ly-2:.1f}" fill="none" stroke="{line_c}" stroke-width="1.1" data-role="graphic"/>')
        else:
            for frac in (0.25, 0.50, 0.75):
                parts.append(f'<line x1="{fx+fw*frac:.1f}" y1="{fy:.1f}" x2="{fx+fw*frac:.1f}" y2="{fy+fh:.1f}" stroke="{line_c}" stroke-width="0.8" stroke-dasharray="3,3" data-role="graphic"/>')
                parts.append(f'<line x1="{fx:.1f}" y1="{fy+fh*frac:.1f}" x2="{fx+fw:.1f}" y2="{fy+fh*frac:.1f}" stroke="{line_c}" stroke-width="0.8" stroke-dasharray="3,3" data-role="graphic"/>')
        txt = ""
        sc_fs = max(self._min_svg_px(), 16.4)
        if title:
            txt = f'<text x="{x+w/2:.1f}" y="{y+22:.1f}" text-anchor="middle" font-family="{self.sans_family}" font-size="{sc_fs:.1f}" font-weight="700" fill="{self.theme["primary"]}" data-role="zone">{_format_svg_math_inline(title)}</text>'
        grp = f'<g id="{nid}" data-kind="zone">\n' + "\n".join(parts) + f'\n{txt}\n</g>'
        self.zones_svg.append(grp)
        self.grouped_svg.append(grp)
        ref = NodeRef(nid, "rect", x, y, w, h, [title] if title else [], bg, self.theme["primary"], 1.3, False, 16.4, True)
        self.nodes[nid] = ref
        self.records.append({"id": nid, "kind": "zone", "x": x, "y": y, "w": w, "h": h, "title": title, "fill": bg, "stroke": self.theme["primary"], "dashed": False, "borderless": False})
        return ref

    def add_actor_token(self, cx: float, cy: float, r: float = 18.0, kind: str = "figure",
                        label: str = "", tone: str = "primary") -> NodeRef:
        """Pure-2D domain actor token (figure, vehicle, vessel, facility) replacing anonymous trajectory dots."""
        nid = self._next_id("actor")
        fl = self.theme.get(f"{tone}_fill", "#DCE6F2") if tone != "white" else "#FFFFFF"
        st = self.theme.get(tone, self.theme["primary"]) if tone != "white" else self.theme["primary"]
        parts = [f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fl}" stroke="{st}" stroke-width="1.8"/>']
        s = r * 0.56
        if kind == "figure":
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy-s*0.42:.1f}" r="{s*0.30:.1f}" fill="{st}" data-role="graphic"/>')
            parts.append(f'<path d="M {cx-s*0.58:.1f},{cy+s*0.64:.1f} Q {cx:.1f},{cy-s*0.08:.1f} {cx+s*0.58:.1f},{cy+s*0.64:.1f} Z" fill="{st}" data-role="graphic"/>')
        elif kind == "vehicle":
            parts.append(f'<rect x="{cx-s*0.72:.1f}" y="{cy-s*0.38:.1f}" width="{s*1.44:.1f}" height="{s*0.68:.1f}" rx="2" fill="none" stroke="{st}" stroke-width="1.7" data-role="graphic"/>')
            parts.append(f'<circle cx="{cx-s*0.40:.1f}" cy="{cy+s*0.42:.1f}" r="{s*0.18:.1f}" fill="{st}" data-role="graphic"/>')
            parts.append(f'<circle cx="{cx+s*0.40:.1f}" cy="{cy+s*0.42:.1f}" r="{s*0.18:.1f}" fill="{st}" data-role="graphic"/>')
        elif kind == "vessel":
            parts.append(f'<polygon points="{cx-s*0.80:.1f},{cy+s*0.15:.1f} {cx+s*0.80:.1f},{cy+s*0.15:.1f} {cx+s*0.50:.1f},{cy+s*0.56:.1f} {cx-s*0.50:.1f},{cy+s*0.56:.1f}" fill="{st}" data-role="graphic"/>')
            parts.append(f'<rect x="{cx-s*0.32:.1f}" y="{cy-s*0.45:.1f}" width="{s*0.64:.1f}" height="{s*0.56:.1f}" fill="none" stroke="{st}" stroke-width="1.5" data-role="graphic"/>')
        else:  # facility
            parts.append(f'<polygon points="{cx:.1f},{cy-s*0.68:.1f} {cx+s*0.65:.1f},{cy-s*0.10:.1f} {cx+s*0.65:.1f},{cy+s*0.62:.1f} {cx-s*0.65:.1f},{cy+s*0.62:.1f} {cx-s*0.65:.1f},{cy-s*0.10:.1f}" fill="none" stroke="{st}" stroke-width="1.7" data-role="graphic"/>')
        txt = ""
        act_fs = max(self._min_svg_px(), 15.6)
        if label:
            txt = (
                f'<text x="{cx:.1f}" y="{cy+r+16.0:.1f}" text-anchor="middle" '
                f'font-family="{self.sans_family}" font-size="{act_fs:.1f}" font-weight="700" '
                f'fill="#141C24" stroke="#FFFFFF" stroke-width="3.2" paint-order="stroke" '
                f'data-role="node">{_format_svg_math_inline(label)}</text>'
            )
        self.nodes_svg.append("\n".join(parts))
        if txt:
            self.labels_svg.append(txt)
        self.grouped_svg.append(f'<g id="{nid}" data-kind="node">\n' + "\n".join(parts) + f'\n{txt}\n</g>')
        ref = NodeRef(nid, "circle", cx - r, cy - r, 2 * r, 2 * r, [label] if label else [], fl, st, 1.8, False, 15.6, True)
        self.nodes[nid] = ref
        self.records.append({"id": nid, "kind": "circle", "x": cx - r, "y": cy - r, "w": 2 * r, "h": 2 * r, "lines": [label] if label else [], "fill": fl, "stroke": st, "stroke_w": 1.8, "font_size": 15.6})
        return ref

    def add_waypoint(self, x: float, y: float, name: str = "") -> NodeRef:
        """Zero-radius invisible routing/ray-tip anchor emitting NO visible <circle> or <rect>."""
        fx, fy = float(x), float(y)
        nid = name.strip() if (name and name.strip()) else self._next_id("wp")
        marker = f'<g id="{escape(nid)}" data-kind="waypoint" data-cx="{fx:.1f}" data-cy="{fy:.1f}"/>'
        self.nodes_svg.append(marker)
        self.grouped_svg.append(marker)
        ref = NodeRef(nid, "waypoint", fx, fy, 0.0, 0.0, [], "none", "none", 0.0, False, 0.0, False)
        self.nodes[nid] = ref
        return ref

    # --- Layer 3: Center-Aligned Straight / Orthogonal / Curved Arrows ---
    def add_arrow_pts(self, p1: Tuple[float, float], p2: Tuple[float, float], tier: str = "normal",
                      label: str = "", label_offset: Tuple[float, float] = (0.0, -8.0),
                      src_id: str = "", dst_id: str = "", label_anchor: str = "middle") -> None:
        x1, y1 = p1; x2, y2 = p2
        eff_tier, cfg = _resolve_arrow_tier(tier)
        col, sw, da = cfg["color"], cfg["width"], cfg["dash"]
        dash_attr = f' stroke-dasharray="{da}"' if da else ""
        path = f'<path d="M {x1:.1f},{y1:.1f} L {x2:.1f},{y2:.1f}" fill="none" stroke="{col}" stroke-width="{sw:.1f}"{dash_attr} marker-end="url(#arrow_{eff_tier})"/>'
        self.arrows_svg.append(path)
        self.grouped_svg.append(path)
        lbl_fs = max(self._min_svg_px(), 15.5)
        if label:
            lx = (x1 + x2) / 2.0 + label_offset[0]
            ly = (y1 + y2) / 2.0 + label_offset[1]
            lbl = (
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{label_anchor}" '
                f'font-family="{self.sans_family}" font-size="{lbl_fs:.1f}" font-weight="700" '
                f'fill="{col}" stroke="#FFFFFF" stroke-width="3.6" paint-order="stroke" '
                f'data-role="arrow-label">{_format_svg_math_inline(label)}</text>'
            )
            self.labels_svg.append(lbl)
            self.grouped_svg.append(lbl)
        self.edges.append({"src": src_id, "dst": dst_id, "x1": x1, "y1": y1, "x2": x2, "y2": y2,
                           "tier": eff_tier, "color": col, "width": sw, "dash": da, "label": label})

    def add_arrow(self, src: NodeRef, dst: NodeRef, src_side: str = "right", dst_side: str = "left",
                  tier: str = "normal", label: str = "", elbow: Optional[str] = None,
                  label_offset: Tuple[float, float] = (0.0, -8.0),
                  src_offset: float = 0.0, dst_offset: float = 0.0) -> None:
        x1, y1 = src.port(src_side, offset=src_offset)
        x2, y2 = dst.port(dst_side, offset=dst_offset)
        if elbow is None:
            self.add_arrow_pts((x1, y1), (x2, y2), tier=tier, label=label, label_offset=label_offset, src_id=src.node_id, dst_id=dst.node_id)
            return
        eff_tier, cfg = _resolve_arrow_tier(tier)
        col, sw, da = cfg["color"], cfg["width"], cfg["dash"]
        dash_attr = f' stroke-dasharray="{da}"' if da else ""
        if elbow == "hv":
            d = f"M {x1:.1f},{y1:.1f} L {x2:.1f},{y1:.1f} L {x2:.1f},{y2:.1f}"
            lx, ly = (x1 + x2) / 2.0 + label_offset[0], y1 + label_offset[1]
        else:
            d = f"M {x1:.1f},{y1:.1f} L {x1:.1f},{y2:.1f} L {x2:.1f},{y2:.1f}"
            lx, ly = x1 + label_offset[0], (y1 + y2) / 2.0 + label_offset[1]
        path = f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{sw:.1f}"{dash_attr} marker-end="url(#arrow_{eff_tier})"/>'
        self.arrows_svg.append(path)
        self.grouped_svg.append(path)
        lbl_fs = max(self._min_svg_px(), 15.5)
        if label:
            lbl = (
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" '
                f'font-family="{self.sans_family}" font-size="{lbl_fs:.1f}" font-weight="700" '
                f'fill="{col}" stroke="#FFFFFF" stroke-width="3.6" paint-order="stroke" '
                f'data-role="arrow-label">{_format_svg_math_inline(label)}</text>'
            )
            self.labels_svg.append(lbl)
            self.grouped_svg.append(lbl)
        self.edges.append({"src": src.node_id, "dst": dst.node_id, "x1": x1, "y1": y1, "x2": x2, "y2": y2,
                           "tier": eff_tier, "color": col, "width": sw, "dash": da, "label": label})

    def add_curved_arrow(self, p1: Tuple[float, float], p2: Tuple[float, float], ctrl: Tuple[float, float],
                         tier: str = "normal", polarity: str = "", label: str = "",
                         src_id: str = "", dst_id: str = "") -> None:
        eff_tier, cfg = _resolve_arrow_tier(tier)
        col, sw, da = cfg["color"], cfg["width"], cfg["dash"]
        dash_attr = f' stroke-dasharray="{da}"' if da else ""
        path = f'<path d="M {p1[0]:.1f},{p1[1]:.1f} Q {ctrl[0]:.1f},{ctrl[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="none" stroke="{col}" stroke-width="{sw:.1f}"{dash_attr} marker-end="url(#arrow_{eff_tier})"/>'
        self.arrows_svg.append(path)
        self.grouped_svg.append(path)
        lbl_fs = max(self._min_svg_px(), 15.5)
        pol_fs = max(self._min_svg_px(), 18.0)
        # Exact quadratic Bezier midpoint & outward normal offset so labels NEVER sit on top of curve shafts
        mx = 0.25 * p1[0] + 0.5 * ctrl[0] + 0.25 * p2[0]
        my = 0.25 * p1[1] + 0.5 * ctrl[1] + 0.25 * p2[1]
        chord_mx, chord_my = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
        ox, oy = mx - chord_mx, my - chord_my
        olen = math.hypot(ox, oy)
        if olen > 1.0:
            ux, uy = ox / olen, oy / olen
        else:
            tx, ty = p2[0] - p1[0], p2[1] - p1[1]
            tlen = max(1.0, math.hypot(tx, ty))
            ux, uy = ty / tlen, -tx / tlen
            if uy > 0.2:  # keep straight-line labels cleanly above the shaft
                ux, uy = -ux, -uy
        if label:
            # Bounding-box-aware outward clearance prevents diagonal/vertical labels from grazing the arc
            hw = max(16.0, len(label) * 4.6)
            hh = 10.0
            dist = 12.0 + abs(ux) * hw + abs(uy) * hh

            def _hits_node(cx_t: float, cy_t: float) -> bool:
                for nd in self.nodes.values():
                    if nd.kind in ("plate", "waypoint"):
                        continue
                    if (cx_t + hw > nd.x - 4.0 and cx_t - hw < nd.x + nd.w + 4.0 and
                            cy_t + hh > nd.y - 4.0 and cy_t - hh < nd.y + nd.h + 4.0):
                        return True
                return False

            side = 1.0
            cand_x = min(max(mx + ux * dist, hw + 8.0), self.width - hw - 8.0)
            cand_y = min(max(my + uy * dist + 5.0, 22.0), self.height - 12.0)
            if _hits_node(cand_x, cand_y):
                alt_x = min(max(mx - ux * dist, hw + 8.0), self.width - hw - 8.0)
                alt_y = min(max(my - uy * dist + 5.0, 22.0), self.height - 12.0)
                if not _hits_node(alt_x, alt_y):
                    side = -1.0
                    cand_x, cand_y = alt_x, alt_y
            lx, ly = cand_x, cand_y
            lbl = (
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" '
                f'font-family="{self.sans_family}" font-size="{lbl_fs:.1f}" font-weight="700" '
                f'fill="{col}" stroke="#FFFFFF" stroke-width="4.2" paint-order="stroke" '
                f'data-role="arrow-label">{_format_svg_math_inline(label)}</text>'
            )
            self.labels_svg.append(lbl)
            self.grouped_svg.append(lbl)
        else:
            side = 1.0
        if polarity:
            pcol = self.theme["secondary"] if polarity == "+" else self.theme["accent"]
            px = min(max(mx - side * ux * 18.0, 18.0), self.width - 18.0)
            py = min(max(my - side * uy * 18.0 + 5.0, 22.0), self.height - 12.0)
            pl = (
                f'<text x="{px:.1f}" y="{py:.1f}" text-anchor="middle" '
                f'font-family="{self.sans_family}" font-size="{pol_fs:.1f}" font-weight="700" '
                f'fill="{pcol}" stroke="#FFFFFF" stroke-width="3.6" paint-order="stroke" '
                f'data-role="arrow-label">{escape(polarity)}</text>'
            )
            self.labels_svg.append(pl)
            self.grouped_svg.append(pl)
        edge_lbl = f"{label} ({polarity})" if (label and polarity) else (label or polarity)
        self.edges.append({
            "src": src_id, "dst": dst_id, "x1": p1[0], "y1": p1[1], "x2": p2[0], "y2": p2[1],
            "tier": eff_tier, "color": col, "width": sw, "dash": da, "label": edge_lbl, "curved": True,
        })

    def to_svg(self, grouped: bool = False) -> str:
        body = "\n".join(self.grouped_svg) if grouped else "\n".join(
            self.zones_svg + self.nodes_svg + self.arrows_svg + self.labels_svg
        )
        defs = ['<defs>']
        emitted_markers = set()
        for name, cfg in ARROW_TIERS.items():
            emitted_markers.add(name)
            defs.append(
                f'<marker id="arrow_{name}" viewBox="0 0 10 10" refX="8.5" refY="5" '
                f'markerWidth="6.2" markerHeight="6.2" orient="auto-start-reverse">'
                f'<path d="M 0,1.2 L 9.2,5 L 0,8.8 z" fill="{cfg["color"]}"/></marker>'
            )
        for alias_tier in sorted(set(re.findall(r'marker-(?:end|start)="url\(#arrow_([A-Za-z0-9_-]+)\)"', body))):
            if alias_tier not in emitted_markers and alias_tier in ARROW_TIER_ALIASES:
                canon = ARROW_TIER_ALIASES[alias_tier]
                cfg = ARROW_TIERS[canon]
                emitted_markers.add(alias_tier)
                defs.append(
                    f'<marker id="arrow_{alias_tier}" viewBox="0 0 10 10" refX="8.5" refY="5" '
                    f'markerWidth="6.2" markerHeight="6.2" orient="auto-start-reverse">'
                    f'<path d="M 0,1.2 L 9.2,5 L 0,8.8 z" fill="{cfg["color"]}"/></marker>'
                )
        defs.append('</defs>')
        return (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{int(self.width)}" height="{int(self.height)}" '
            f'viewBox="0 0 {int(self.width)} {int(self.height)}">\n'
            f'<rect width="{int(self.width)}" height="{int(self.height)}" fill="#FFFFFF"/>\n'
            + "\n".join(defs) + "\n" + body + "\n</svg>\n"
        )


# ===========================================================================
# UNIVERSAL TRACK WORKFLOW & CONCEPTUAL SCHEMATIC TEMPLATES (>=7.5pt PRINT!)
# ===========================================================================
def build_track_a_workflow(
    prep_steps: Sequence[Sequence[str]],
    model1_title: str,
    model1_items: Sequence[Sequence[str]],
    model2_title: str,
    model2_items: Sequence[Sequence[str]],
    sens_items: Sequence[Sequence[str]],
    setup_icon: str = "geometry",
    setup_caption: str = "System Frame",
    bridge_label: str = "Calibrated State",
    variant: int = 1,
) -> MCMDiagramCanvas:
    """Track A 3-Stage Continuous-Pipeline Spine with interlocking chevrons and semantic shapes."""
    c = MCMDiagramCanvas(960, 510, track="A")
    c.add_chevron_stage(16, 14, 222, 36, "Stage I: Setup", tone="primary", tip=14.0, first=True)
    c.add_chevron_stage(232, 14, 496, 36, "Stage II: Governing Models", tone="primary", tip=14.0, first=False)
    c.add_chevron_stage(722, 14, 222, 36, "Stage III: Audit", tone="secondary", tip=14.0, first=False)

    z_p = c.add_zone(16, 66, 210, 428, title="Data & Frame", dashed=(variant == 1), borderless=(variant == 2))
    ic = c.add_icon_badge(121, 144, 20, setup_icon, setup_caption, caption_pos="top")
    p_nodes = [ic]
    y_cur = 186
    for idx, lines in enumerate(prep_steps[:3]):
        if idx == 0:
            n = c.add_cylinder_3d(32, y_cur, 178, 76, lines, tone="neutral")
        elif idx == 1:
            n = c.add_parallelogram(28, y_cur, 186, 68, lines, skew=14.0, tone="white")
        else:
            n = c.add_stadium(28, y_cur, 186, 66, lines, tone="primary", font_size=15.6)
        if idx == 0:
            c.add_arrow_pts((121, 164), n.port("top"), tier="substep", src_id=ic.node_id, dst_id=n.node_id)
        else:
            c.add_arrow(p_nodes[-1], n, "bottom", "top", tier="substep")
        p_nodes.append(n)
        y_cur += 98

    z_m1 = c.add_zone(254, 66, 468, 190, title=model1_title, fill=c.theme["secondary_tint"], dashed=True)
    m1_list = list(model1_items[:3])
    n1 = len(m1_list)
    if n1 == 3:
        widths1 = [126.0, 150.0, 126.0]
    else:
        w1 = (434.0 - 16.0 * max(0, n1 - 1)) / max(1, n1)
        widths1 = [w1] * n1
    m1_nodes = []
    cur_x = 271.0
    for i, lines in enumerate(m1_list):
        wi = widths1[i]
        is_focal = (n1 == 1) or (n1 == 2 and i == 1) or (n1 == 3 and i == 1)
        if is_focal:
            n = c.add_hexagon(cur_x + wi / 2.0, 174.0, wi, 122.0, lines, tone="primary", emphasis="focal")
        elif i == 0:
            n = c.add_parallelogram(cur_x, 114.0, wi, 120.0, lines, skew=12.0, tone="white")
        else:
            n = c.add_node(cur_x, 114.0, wi, 120.0, lines, tone="white")
        m1_nodes.append(n)
        if i > 0:
            c.add_arrow(m1_nodes[i - 1], n, "right", "left", tier="normal")
        cur_x += wi + 16.0

    z_m2 = c.add_zone(254, 304, 468, 190, title=model2_title, fill=c.theme["primary_tint"], dashed=True)
    m2_list = list(model2_items[:3])
    n2 = len(m2_list)
    if n2 == 3:
        widths2 = [150.0, 126.0, 126.0]
    else:
        w2 = (434.0 - 16.0 * max(0, n2 - 1)) / max(1, n2)
        widths2 = [w2] * n2
    m2_nodes = []
    cur_x = 271.0
    for i, lines in enumerate(m2_list):
        wi = widths2[i]
        if i == 0:
            n = c.add_hexagon(cur_x + wi / 2.0, 412.0, wi, 122.0, lines, tone="secondary", emphasis="focal")
        elif i == n2 - 1 and n2 >= 2:
            n = c.add_parallelogram(cur_x, 352.0, wi, 120.0, lines, skew=12.0, tone="white")
        else:
            n = c.add_node(cur_x, 352.0, wi, 120.0, lines, tone="white")
        m2_nodes.append(n)
        if i > 0:
            c.add_arrow(m2_nodes[i - 1], n, "right", "left", tier="normal")
        cur_x += wi + 16.0

    c.add_arrow_pts((226, 160), (254, 160), tier="primary", src_id=z_p.node_id, dst_id=z_m1.node_id)
    c.add_arrow_pts((226, 400), (254, 400), tier="normal", src_id=z_p.node_id, dst_id=z_m2.node_id)
    c.add_arrow_pts((488, 256), (488, 304), tier="primary", label=bridge_label, label_offset=(12, 5), label_anchor="start", src_id=z_m1.node_id, dst_id=z_m2.node_id)

    z_s = c.add_zone(750, 66, 194, 428, title="Sensitivity", fill=c.theme["neutral_fill"], dashed=False, borderless=(variant == 2))
    mc = c.add_micro_chart(764, 108, 166, 102, kind="curve", caption="Param Sweep")
    s_prev = mc
    ys = 240
    s_list = list(sens_items[:2])
    for idx, lines in enumerate(s_list):
        if idx == len(s_list) - 1:
            sn = c.add_stadium(760, ys, 174, 92, lines, tone="secondary", font_size=15.6)
        else:
            sn = c.add_node(764, ys, 166, 98, lines, tone="white")
        c.add_arrow(s_prev, sn, "bottom", "top", tier="normal")
        s_prev = sn
        ys += 134
    c.add_arrow_pts((722, 160), (750, 160), tier="normal", src_id=z_m1.node_id, dst_id=z_s.node_id)
    c.add_arrow_pts((722, 400), (750, 400), tier="accent", src_id=z_m2.node_id, dst_id=z_s.node_id)
    return c


def build_track_b_workflow(
    pillars: Sequence[Tuple[str, Sequence[str], Sequence[str]]],
    optimizer_label: str,
    sens_lines: Sequence[Sequence[str]],
    transfer_label: str,
    memo_label: str,
    banner_title: str = "Multi-Objective Optimization & Decision Framework",
    transfer_subtitle: str = "Perturbation & Robustness Audit",
    memo_subtitle: str = "Quantified Action Plan",
    variant: int = 1,
) -> MCMDiagramCanvas:
    """Track B Tri-Pillar Convergence Bus with hexagonal optimizer core and stadium deliverable."""
    c = MCMDiagramCanvas(960, 520, track="B")
    c.add_banner(16, 12, 928, 36, banner_title, tone="primary")

    p_tones = ["neutral", "primary", "secondary"]
    p_tints = [c.theme["neutral_fill"], c.theme["primary_tint"], c.theme["secondary_tint"]]
    bottom_nodes = []
    for i, (ptitle, top_lines, bot_lines) in enumerate(pillars[:3]):
        px = 16 + i * 234
        c.add_zone(px, 62, 220, 250, title=ptitle, fill=p_tints[i], dashed=(variant == 1), borderless=(variant == 2))
        if i == 0:
            n_top = c.add_cylinder_3d(px + 14, 100, 192, 82, top_lines, tone="neutral")
            n_bot = c.add_parallelogram(px + 10, 212, 200, 82, bot_lines, skew=14.0, tone="white")
        elif i == 1:
            n_top = c.add_node(px + 14, 100, 192, 82, top_lines, tone="white")
            n_bot = c.add_hexagon(px + 110, 253, 196, 82, bot_lines, tone="primary", emphasis="focal")
        else:
            n_top = c.add_parallelogram(px + 10, 100, 200, 82, top_lines, skew=14.0, tone="white")
            n_bot = c.add_node(px + 14, 212, 192, 82, bot_lines, tone="secondary", emphasis="focal")
        c.add_arrow(n_top, n_bot, "bottom", "top", tier="normal")
        bottom_nodes.append(n_bot)

    bus = c.add_hexagon(360.0, 366.0, 688.0, 46.0, [optimizer_label], tone="secondary", emphasis="focal", font_size=16.4, sans=True)
    for bn in bottom_nodes:
        bx = bn.cx
        c.add_arrow_pts((bx, bn.y + bn.h), (bx, bus.y), tier="primary", src_id=bn.node_id, dst_id=bus.node_id)

    z_sens = c.add_zone(726, 62, 218, 326, title="Sensitivity", fill=c.theme["primary_tint"], dashed=True)
    prev_s = None
    ys = 100
    for idx, sl in enumerate(sens_lines[:3]):
        if idx == 1:
            sn = c.add_parallelogram(736, ys, 198, 74, sl, skew=14.0, tone="white")
        else:
            sn = c.add_node(740, ys, 190, 74, sl, tone="white")
        if prev_s is not None:
            c.add_arrow(prev_s, sn, "bottom", "top", tier="substep")
        prev_s = sn
        ys += 98
    c.add_arrow_pts(bus.port("right"), (726, 366), tier="normal", src_id=bus.node_id, dst_id=z_sens.node_id)

    tr_node = c.add_node(16, 424, 448, 76, [transfer_label, transfer_subtitle], tone="primary")
    mm_node = c.add_stadium(496, 424, 448, 76, [memo_label, memo_subtitle], tone="secondary", emphasis="focal")
    c.add_arrow_pts((240, bus.y + bus.h), (240, 424), tier="primary", src_id=bus.node_id, dst_id=tr_node.node_id)
    c.add_arrow_pts((600, bus.y + bus.h), (600, 424), tier="primary", src_id=bus.node_id, dst_id=mm_node.node_id)
    c.add_arrow_pts((835, 388), (835, 424), tier="accent", src_id=z_sens.node_id, dst_id=mm_node.node_id)
    return c


def build_track_c_workflow(
    assumptions: Sequence[str],
    eda_caption: str,
    task1_nodes: Sequence[Sequence[str]],
    task2_nodes: Sequence[Sequence[str]],
    insights: Sequence[str],
    brief_caption: str = "Brief",
    variant: int = 1,
) -> MCMDiagramCanvas:
    """Track C Data-to-Inference Dual-Engine workflow with semantic geometric variety."""
    c = MCMDiagramCanvas(960, 530, track="C")
    if variant == 2:
        z_l = c.add_zone(16, 14, 212, 502, title="Data & Assumptions", fill=c.theme["primary_tint"], dashed=False)
        ds = c.add_cylinder_3d(30, 54, 184, 86, ["Raw Dataset", "Cleaning & Audit"], tone="neutral")
        mc = c.add_micro_chart(30, 166, 184, 102, kind="bars", caption=eda_caption)
        c.add_arrow(ds, mc, "bottom", "top", tier="substep")
        prev_l = mc
        for idx, a_txt in enumerate(assumptions[:2]):
            if idx == 0:
                an = c.add_parallelogram(26, 294 + idx * 108, 192, 86, a_txt.split("\n"), skew=14.0, tone="white", font_size=15.6)
            else:
                an = c.add_node(30, 294 + idx * 108, 184, 86, a_txt.split("\n"), tone="white", font_size=15.6)
            c.add_arrow(prev_l, an, "bottom", "top", tier="substep")
            prev_l = an

        z_t1 = c.add_zone(256, 14, 456, 236, title="Engine I: Prediction & Validation", fill=c.theme["secondary_tint"], dashed=True)
        t1_refs = []
        w1 = (424.0 - 14.0 * 2) / 3.0
        for i, lines in enumerate(task1_nodes[:3]):
            nx = 272.0 + i * (w1 + 14.0)
            if i == 1:
                n = c.add_hexagon(nx + w1 / 2.0, 104.0, w1, 96.0, lines, tone="primary", emphasis="focal")
            else:
                n = c.add_node(nx, 56.0, w1, 96.0, lines, tone="white")
            t1_refs.append(n)
            if i > 0:
                c.add_arrow(t1_refs[i - 1], n, "right", "left", tier="normal")
        b1 = c.add_node(272, 178, 424, 54, ["Model Bake-Off: RMSE, MAE, R^2 & 95% CI"], tone="secondary")
        c.add_arrow_pts((t1_refs[-1].cx, 152), (t1_refs[-1].cx, 178), tier="primary", src_id=t1_refs[-1].node_id, dst_id=b1.node_id)

        z_t2 = c.add_zone(256, 278, 456, 238, title="Engine II: Effect & Attribution", fill=c.theme["primary_tint"], dashed=True)
        t2_refs = []
        w2 = (424.0 - 18.0) / 2.0
        for i, lines in enumerate(task2_nodes[:2]):
            nx = 272.0 + i * (w2 + 18.0)
            if i == 1:
                n = c.add_hexagon(nx + w2 / 2.0, 368.0, w2, 96.0, lines, tone="secondary", emphasis="focal")
            else:
                n = c.add_parallelogram(nx, 320.0, w2, 96.0, lines, skew=14.0, tone="white")
            t2_refs.append(n)
        if len(t2_refs) == 2:
            c.add_arrow(t2_refs[0], t2_refs[1], "right", "left", tier="primary")
        b2 = c.add_node(272, 442, 424, 56, ["Empirical Validation & Diagnostics"], tone="white")
        c.add_arrow_pts((t2_refs[-1].cx, 416), (t2_refs[-1].cx, 442), tier="normal", src_id=t2_refs[-1].node_id, dst_id=b2.node_id)

        c.add_arrow_pts((228, 132), (256, 132), tier="primary", src_id=z_l.node_id, dst_id=z_t1.node_id)
        c.add_arrow_pts((228, 396), (256, 396), tier="primary", src_id=z_l.node_id, dst_id=z_t2.node_id)

        z_r = c.add_zone(740, 14, 204, 502, title="Audit & Brief", fill=c.theme["neutral_fill"], dashed=False)
        sn = c.add_node(754, 58, 176, 146, ["Sensitivity &", "Robustness", "Sweep & Stability"], tone="white")
        ins = c.add_node(754, 248, 176, 150, ["Decision Insights"] + list(insights[:2]), tone="primary", emphasis="focal")
        br = c.add_stadium(750, 430, 184, 70, [brief_caption, "Actionable Memo"], tone="secondary", font_size=15.6)
        c.add_arrow(sn, ins, "bottom", "top", tier="normal")
        c.add_arrow(ins, br, "bottom", "top", tier="primary")
        c.add_arrow_pts((712, 132), (740, 132), tier="normal", src_id=z_t1.node_id, dst_id=z_r.node_id)
        c.add_arrow_pts((712, 396), (740, 396), tier="accent", src_id=z_t2.node_id, dst_id=z_r.node_id)
        return c

    # Variant 1: Clean 3-Tier Top-Down Dual-Engine Grid (ellipses, 3D cylinder, parallelogram, hexagons, stadium)
    z_a = c.add_zone(16, 14, 368, 140, title="Modeling Assumptions", fill=c.theme["primary_tint"], dashed=False)
    for i, a_txt in enumerate(assumptions[:3]):
        c.add_ellipse(78 + i * 122, 96, 54, 42, a_txt.split("\n"), tone="white", font_size=15.6)

    z_e = c.add_zone(404, 14, 540, 140, title="Data Prep & Exploratory Diagnostics", fill=c.theme["secondary_tint"], dashed=False)
    ds = c.add_cylinder_3d(418, 52, 136, 86, ["Raw Dataset", "Audit & Hygiene"], tone="neutral")
    mc = c.add_micro_chart(574, 50, 176, 90, kind="bars", caption=eda_caption)
    fe = c.add_parallelogram(770, 52, 162, 86, ["Feature Matrix", "Quality Filter"], skew=14.0, tone="white")
    c.add_arrow(ds, mc, "right", "left", tier="substep")
    c.add_arrow(mc, fe, "right", "left", tier="substep")

    z_t1 = c.add_zone(16, 186, 514, 214, title="Task 1: Prediction & Uncertainty", fill=c.theme["primary_tint"], dashed=True)
    t1_refs = []
    t1_list = list(task1_nodes[:3])
    t1_widths = [142.0, 166.0, 142.0] if len(t1_list) == 3 else [152.0] * len(t1_list)
    rx = 30.0
    for i, lines in enumerate(t1_list):
        wi = t1_widths[i]
        if i == 1:
            n = c.add_hexagon(rx + wi / 2.0, 266.0, wi, 78.0, lines, tone="primary", emphasis="focal")
        else:
            n = c.add_node(rx, 228.0, wi, 76.0, lines, tone="white")
        t1_refs.append(n)
        if i > 0:
            c.add_arrow(t1_refs[i - 1], n, "right", "left", tier="normal")
        rx += wi + 18.0
    bench = c.add_node(30, 328, 486, 56, ["Model Bake-Off: RMSE, MAE, R^2 & 95% CI"], tone="secondary")
    c.add_arrow_pts((t1_refs[-1].cx, 304), (t1_refs[-1].cx, 328), tier="primary", src_id=t1_refs[-1].node_id, dst_id=bench.node_id)

    z_t2 = c.add_zone(552, 186, 392, 214, title="Task 2: Effect & Attribution", fill=c.theme["secondary_tint"], dashed=True)
    t2_refs = []
    for i, lines in enumerate(task2_nodes[:2]):
        tx = 568 + i * 188
        if i == 0:
            n = c.add_parallelogram(tx - 4, 228, 176, 76, lines, skew=14.0, tone="white")
        else:
            n = c.add_hexagon(tx + 86.0, 266.0, 178.0, 78.0, lines, tone="primary", emphasis="focal")
        t2_refs.append(n)
    if len(t2_refs) == 2:
        c.add_arrow(t2_refs[0], t2_refs[1], "right", "left", tier="primary")
    case_box = c.add_node(568, 328, 360, 56, ["Empirical Validation & Case Studies"], tone="white")
    c.add_arrow_pts((t2_refs[-1].cx, 305), (t2_refs[-1].cx, 328), tier="normal", src_id=t2_refs[-1].node_id, dst_id=case_box.node_id)

    c.add_arrow_pts((196, 154), (196, 186), tier="substep", src_id=z_a.node_id, dst_id=z_t1.node_id)
    c.add_arrow_pts((470, 154), (470, 186), tier="primary", src_id=z_e.node_id, dst_id=z_t1.node_id)
    c.add_arrow_pts((748, 154), (748, 186), tier="primary", src_id=z_e.node_id, dst_id=z_t2.node_id)

    sens = c.add_node(16, 434, 412, 80, ["Sensitivity & Robustness", "Parameter Sweep & Interval Stability"], tone="neutral")
    ins = c.add_stadium(466, 434, 478, 80, [f"Task 3: {brief_caption} & Insights"] + list(insights[:2]), tone="primary", emphasis="focal")
    c.add_arrow_pts((222, 400), (222, 434), tier="normal", src_id=z_t1.node_id, dst_id=sens.node_id)
    c.add_arrow(sens, ins, "right", "left", tier="accent")
    c.add_arrow_pts((512, 400), (512, 434), tier="substep", src_id=z_t1.node_id, dst_id=ins.node_id)
    c.add_arrow_pts((748, 400), (748, 434), tier="primary", src_id=z_t2.node_id, dst_id=ins.node_id)
    return c


def build_track_d_workflow(
    stages: Sequence[Tuple[str, str, Sequence[Sequence[str]]]],
    icons: Sequence[str] = (),
    transitions: Sequence[str] = ("Shock", "Upgrade", "Policy"),
    variant: int = 1,
) -> MCMDiagramCanvas:
    """Track D 4-Stage Continuous Cascade with semantic shapes and zero snake-flow backtracking.

    v1: 2x2 continuous snake-flow where top row (I -> II) flows left-to-right and bottom row
        (III -> IV) flows strictly right-to-left BOTH outside and inside each stage box.
    v2: 4-column left-to-right horizontal cascade with interlocking chevron stage headers.
    """
    c = MCMDiagramCanvas(960, 520, track="D")
    if variant == 2:
        col_w = 178
        gap = 72
        z_refs = []
        for idx, (title, _unused_cap, boxes) in enumerate(stages[:4]):
            x = 16 + idx * (col_w + gap)
            tint = c.theme["primary_tint"] if idx % 2 == 0 else c.theme["secondary_tint"]
            numeral = ("I", "II", "III", "IV")[idx]
            c.add_chevron_stage(
                16 + idx * 232, 12, 234 if idx < 3 else 232, 34,
                f"Stage {numeral}: {title}",
                tone="primary" if idx < 3 else "secondary",
                tip=12.0, first=(idx == 0), font_size=15.6,
            )
            z = c.add_zone(x, 58, col_w, 446, title="", fill=tint, dashed=(idx in (1, 2)))
            z_refs.append(z)
            prev = None
            for j, blines in enumerate(boxes[:2]):
                by = 82 + j * 214
                if idx == 0 and j == 0:
                    bn = c.add_cylinder_3d(x + 10, by, col_w - 20, 162, blines, tone="neutral")
                elif idx == 1 and j == 0:
                    bn = c.add_parallelogram(x + 8, by, col_w - 16, 162, blines, skew=12.0, tone="white")
                elif idx == 2 and j == 0:
                    bn = c.add_hexagon(x + col_w / 2.0, by + 81.0, col_w - 14, 162, blines, tone="primary", emphasis="focal")
                elif idx == 3 and j == 1:
                    bn = c.add_stadium(x + 8, by + 18, col_w - 16, 126, blines, tone="secondary", emphasis="focal")
                else:
                    bn = c.add_node(x + 10, by, col_w - 20, 162, blines, tone="white")
                if prev is not None:
                    c.add_arrow(prev, bn, "bottom", "top", tier="substep")
                prev = bn
        for i in range(3):
            lbl = transitions[i] if i < len(transitions) else ""
            c.add_arrow(z_refs[i], z_refs[i + 1], "right", "left", tier="primary" if i < 2 else "normal", label=lbl, label_offset=(0, -14))
        return c

    # Variant 1: Zero-Backtracking 2x2 Continuous Snake-Flow (top row L->R; bottom row R->L!)
    coords = [
        (16, 16, 424, 214, "Stage I", False),
        (520, 16, 424, 214, "Stage II", False),
        (520, 290, 424, 214, "Stage III", True),
        (16, 290, 424, 214, "Stage IV", True),
    ]
    z_refs = []
    for idx, ((x, y, w, h, numeral, rtl), (title, _unused_cap, boxes)) in enumerate(zip(coords, stages[:4])):
        tint = c.theme["primary_tint"] if idx in (0, 2) else c.theme["secondary_tint"]
        z = c.add_zone(x, y, w, h, title=f"{numeral}: {title}", fill=tint, dashed=(idx in (1, 2)))
        z_refs.append(z)
        items = list(boxes[:2])
        nb = len(items)
        pad_x = 18
        gap_x = 28
        bw = (w - 2 * pad_x - gap_x * max(0, nb - 1)) / max(1, nb)
        nodes_stage = []
        for j, blines in enumerate(items):
            slot = (nb - 1 - j) if rtl else j
            bx = x + pad_x + slot * (bw + gap_x)
            if idx == 0 and j == 0:
                bn = c.add_cylinder_3d(bx, y + 60, bw, 130, blines, tone="neutral")
            elif (idx == 0 and j == 1) or (idx == 1 and j == 0):
                bn = c.add_parallelogram(bx, y + 60, bw, 130, blines, skew=14.0, tone="white")
            elif idx == 2 and j == 0:
                bn = c.add_hexagon(bx + bw / 2.0, y + 125.0, bw + 6.0, 130.0, blines, tone="primary", emphasis="focal")
            elif idx == 3 and j == nb - 1:
                bn = c.add_stadium(bx, y + 68, bw, 114, blines, tone="secondary", emphasis="focal")
            else:
                bn = c.add_node(bx, y + 60, bw, 130, blines, tone="white")
            nodes_stage.append(bn)
        if len(nodes_stage) == 2:
            if rtl:
                c.add_arrow(nodes_stage[0], nodes_stage[1], "left", "right", tier="substep")
            else:
                c.add_arrow(nodes_stage[0], nodes_stage[1], "right", "left", tier="substep")

    c.add_arrow(z_refs[0], z_refs[1], "right", "left", tier="primary", label=transitions[0], label_offset=(0, -12))
    c.add_arrow(z_refs[1], z_refs[2], "bottom", "top", tier="primary", label=transitions[1], label_offset=(48, 4))
    c.add_arrow(z_refs[2], z_refs[3], "left", "right", tier="accent", label=transitions[2], label_offset=(0, -12))
    return c


def build_track_e_workflow(
    drivers: Sequence[Sequence[str]],
    dynamics_nodes: Sequence[Sequence[str]],
    scoring_nodes: Sequence[Sequence[str]],
    scenarios: Sequence[Sequence[str]],
    brief_title: str = "Site Transfer & Action Brief",
    scoring_title: str = "2B. Evaluation & Decision Layer",
    scoring_zone_title: str = "Stage II-B: Sustainability & Stability Index",
    baseline_caption: str = "",
    variant: int = 1,
) -> MCMDiagramCanvas:
    """Track E Sustainability 3-Tier Coupling Workflow with semantic shapes and calm tones."""
    c = MCMDiagramCanvas(960, 520, track="E")
    if variant == 2:
        z1 = c.add_zone(16, 16, 218, 488, title="1. Drivers & Data", fill=c.theme["primary_tint"], dashed=False)
        ds = c.add_cylinder_3d(30, 56, 190, 92, drivers[0] if drivers else ["Ecological &", "Hazard Data"], tone="neutral")
        prev = ds
        for idx, lines in enumerate(drivers[1:3]):
            if idx == 0:
                n = c.add_parallelogram(26, 184 + idx * 146, 198, 112, lines, skew=14.0, tone="white")
            else:
                n = c.add_node(30, 184 + idx * 146, 190, 112, lines, tone="white")
            c.add_arrow(prev, n, "bottom", "top", tier="substep")
            prev = n
        z2 = c.add_zone(264, 16, 444, 232, title="2A. Coupled Dynamics Engine", fill=c.theme["secondary_tint"], dashed=True)
        d_refs = []
        w2 = (412.0 - 20.0) / 2.0
        for i, lines in enumerate(dynamics_nodes[:2]):
            nx = 280.0 + i * (w2 + 20.0)
            if i == 1:
                n = c.add_hexagon(nx + w2 / 2.0, 144.0, w2, 164.0, lines, tone="primary", emphasis="focal")
            else:
                n = c.add_node(nx, 62.0, w2, 164.0, lines, tone="white")
            d_refs.append(n)
            if i > 0:
                c.add_arrow(d_refs[i - 1], n, "right", "left", tier="normal")
        z3 = c.add_zone(264, 272, 444, 232, title=scoring_title, fill=c.theme["primary_tint"], dashed=True)
        s_refs = []
        for i, lines in enumerate(scoring_nodes[:2]):
            nx = 280.0 + i * (w2 + 20.0)
            if i == 1:
                n = c.add_hexagon(nx + w2 / 2.0, 400.0, w2, 164.0, lines, tone="secondary", emphasis="focal")
            else:
                n = c.add_parallelogram(nx, 318.0, w2, 164.0, lines, skew=14.0, tone="white")
            s_refs.append(n)
            if i > 0:
                c.add_arrow(s_refs[i - 1], n, "right", "left", tier="normal")
        c.add_arrow_pts((234, 132), (264, 132), tier="primary", src_id=z1.node_id, dst_id=z2.node_id)
        c.add_arrow_pts((234, 388), (264, 388), tier="primary", src_id=z1.node_id, dst_id=z3.node_id)
        c.add_arrow_pts((486, 248), (486, 272), tier="substep", src_id=z2.node_id, dst_id=z3.node_id)
        z4 = c.add_zone(738, 16, 206, 488, title="3. Action & Audit", fill=c.theme["neutral_fill"], dashed=False)
        sc = c.add_node(752, 62, 178, 180, scenarios[0] if scenarios else ["Scenario &", "Bifurcation Sweep"], tone="white")
        br = c.add_stadium(748, 304, 186, 168, [brief_title] + list(scenarios[1][:2] if len(scenarios) > 1 else ["Phased Controls"]), tone="secondary", emphasis="focal")
        c.add_arrow(sc, br, "bottom", "top", tier="primary")
        c.add_arrow_pts((708, 132), (738, 132), tier="normal", src_id=z2.node_id, dst_id=z4.node_id)
        c.add_arrow_pts((708, 388), (738, 388), tier="accent", src_id=z3.node_id, dst_id=z4.node_id)
        return c

    z_top = c.add_zone(16, 14, 928, 134, title="Stage I: Environmental, Climate & Human Drivers", fill=c.theme["primary_tint"], dashed=False)
    ds = c.add_cylinder_3d(32, 52, 248, 82, drivers[0] if drivers else ["Field & Remote", "Sensing Data"], tone="neutral")
    d2 = c.add_parallelogram(314, 52, 290, 82, drivers[1] if len(drivers) > 1 else ["Exposure & Carrying", "Capacity Calibration"], skew=16.0, tone="white")
    if baseline_caption:
        d3 = c.add_micro_chart(638, 50, 290, 86, kind="curve", caption=baseline_caption)
    elif len(drivers) > 2:
        d3 = c.add_node(638, 52, 290, 82, drivers[2], tone="white")
    else:
        d3 = c.add_micro_chart(638, 50, 290, 86, kind="curve", caption="Baseline Trajectory")
    c.add_arrow(ds, d2, "right", "left", tier="substep")
    c.add_arrow(d2, d3, "right", "left", tier="substep")

    z_dyn = c.add_zone(16, 182, 462, 204, title="Stage II-A: Coupled Dynamical System", fill=c.theme["secondary_tint"], dashed=True)
    dn = []
    for i, lines in enumerate(dynamics_nodes[:2]):
        if i == 1:
            n = c.add_hexagon(356.0, 297.0, 208.0, 138.0, lines, tone="primary", emphasis="focal")
        else:
            n = c.add_node(32, 228, 204, 138, lines, tone="white")
        dn.append(n)
        if i > 0:
            c.add_arrow(dn[0], dn[1], "right", "left", tier="primary")

    z_sc = c.add_zone(506, 182, 438, 204, title=scoring_zone_title, fill=c.theme["primary_tint"], dashed=True)
    sn = []
    for i, lines in enumerate(scoring_nodes[:2]):
        if i == 0:
            n = c.add_parallelogram(520, 228, 198, 138, lines, skew=14.0, tone="white")
        else:
            n = c.add_hexagon(831.0, 297.0, 196.0, 138.0, lines, tone="secondary", emphasis="focal")
        sn.append(n)
        if i > 0:
            c.add_arrow(sn[0], sn[1], "right", "left", tier="primary")

    c.add_arrow_pts((248, 148), (248, 182), tier="primary", src_id=z_top.node_id, dst_id=z_dyn.node_id)
    c.add_arrow_pts((724, 148), (724, 182), tier="primary", src_id=z_top.node_id, dst_id=z_sc.node_id)
    c.add_arrow_pts((478, 284), (506, 284), tier="normal", src_id=z_dyn.node_id, dst_id=z_sc.node_id)

    sc_box = c.add_node(16, 422, 444, 82, scenarios[0] if scenarios else ["Sensitivity & Bifurcation Audit", "Tipping-Point & Regime Sweep"], tone="neutral")
    br_box = c.add_stadium(492, 422, 452, 82, [brief_title] + list(scenarios[1][:2] if len(scenarios) > 1 else ["Phased Sustainable Strategy"]), tone="secondary", emphasis="focal")
    c.add_arrow_pts((238, 386), (238, 422), tier="normal", src_id=z_dyn.node_id, dst_id=sc_box.node_id)
    c.add_arrow_pts((724, 386), (724, 422), tier="primary", src_id=z_sc.node_id, dst_id=br_box.node_id)
    c.add_arrow(sc_box, br_box, "right", "left", tier="accent")
    return c


def build_track_f_workflow(
    diag_nodes: Sequence[Sequence[str]],
    causal_nodes: Sequence[Sequence[str]],
    roadmap_nodes: Sequence[Sequence[str]],
    memo_title: str = "Executive Policy Memorandum",
    variant: int = 1,
) -> MCMDiagramCanvas:
    """Track F Policy Design & Governance 3-Stage Workflow with semantic shapes and calm tones."""
    c = MCMDiagramCanvas(960, 520, track="F")
    if variant == 2:
        c.add_chevron_stage(16, 14, 308, 36, "Stage I: Cross-Region Diagnosis", tone="primary", tip=14.0, first=True)
        c.add_chevron_stage(318, 14, 318, 36, "Stage II: Policy Causal Proof", tone="primary", tip=14.0, first=False)
        c.add_chevron_stage(630, 14, 314, 36, "Stage III: Roadmap & Memo", tone="secondary", tip=14.0, first=False)
        cols = [
            (16, c.theme["primary_tint"], diag_nodes, "white"),
            (336, c.theme["secondary_tint"], causal_nodes, "primary"),
            (656, c.theme["neutral_fill"], roadmap_nodes, "secondary"),
        ]
        z_refs = []
        for idx, (cx, tint, items, hi_tone) in enumerate(cols):
            z = c.add_zone(cx, 66, 288, 438, title="", fill=tint, dashed=(idx == 1))
            z_refs.append(z)
            prev = None
            item_list = list(items[:3])
            for j, lines in enumerate(item_list):
                by = 84 + j * 140
                if idx == 0 and j == 0:
                    n = c.add_cylinder_3d(cx + 16, by, 256, 108, lines, tone="neutral")
                elif idx == 0 and j == 1:
                    n = c.add_parallelogram(cx + 12, by, 264, 108, lines, skew=14.0, tone="white")
                elif idx == 1 and j == 1:
                    n = c.add_hexagon(cx + 144.0, by + 54.0, 260.0, 108.0, lines, tone="primary", emphasis="focal")
                elif idx == 2 and j == len(item_list) - 1:
                    n = c.add_stadium(cx + 12, by + 8, 264, 92, lines, tone="secondary", emphasis="focal")
                else:
                    tone = hi_tone if (j == 2) else "white"
                    n = c.add_node(cx + 16, by, 256, 108, lines, tone=tone, emphasis="focal" if tone != "white" else "normal")
                if prev is not None:
                    c.add_arrow(prev, n, "bottom", "top", tier="substep")
                prev = n
        c.add_arrow_pts((304, 284), (336, 284), tier="primary", src_id=z_refs[0].node_id, dst_id=z_refs[1].node_id)
        c.add_arrow_pts((624, 284), (656, 284), tier="normal", src_id=z_refs[1].node_id, dst_id=z_refs[2].node_id)
        return c

    z_d = c.add_zone(16, 14, 928, 134, title="Stage I: Cross-Jurisdiction Empirical Diagnosis", fill=c.theme["primary_tint"], dashed=False)
    ds = c.add_cylinder_3d(32, 52, 260, 82, diag_nodes[0] if diag_nodes else ["Global Policy &", "Socioeconomic Data"], tone="neutral")
    d2 = c.add_parallelogram(326, 52, 280, 82, diag_nodes[1] if len(diag_nodes) > 1 else ["Clustering &", "Capability Scoring"], skew=16.0, tone="white")
    mc = c.add_micro_chart(640, 50, 288, 86, kind="bars", caption="Regional Disparity Profile")
    c.add_arrow(ds, d2, "right", "left", tier="substep")
    c.add_arrow(d2, mc, "right", "left", tier="substep")

    z_c = c.add_zone(16, 182, 468, 204, title="Stage II-A: Causal & Econometric Evaluation", fill=c.theme["secondary_tint"], dashed=True)
    cn = []
    for i, lines in enumerate(causal_nodes[:2]):
        if i == 1:
            n = c.add_hexagon(360.0, 297.0, 210.0, 138.0, lines, tone="primary", emphasis="focal")
        else:
            n = c.add_node(32, 228, 208, 138, lines, tone="white")
        cn.append(n)
        if i > 0:
            c.add_arrow(cn[0], cn[1], "right", "left", tier="primary")

    z_r = c.add_zone(512, 182, 432, 204, title="Stage II-B: Institutional Roadmap & Incentives", fill=c.theme["primary_tint"], dashed=True)
    rn = []
    for i, lines in enumerate(roadmap_nodes[:2]):
        if i == 0:
            n = c.add_parallelogram(526, 228, 196, 138, lines, skew=14.0, tone="white")
        else:
            n = c.add_hexagon(832.0, 297.0, 194.0, 138.0, lines, tone="secondary", emphasis="focal")
        rn.append(n)
        if i > 0:
            c.add_arrow(rn[0], rn[1], "right", "left", tier="primary")

    c.add_arrow_pts((250, 148), (250, 182), tier="primary", src_id=z_d.node_id, dst_id=z_c.node_id)
    c.add_arrow_pts((728, 148), (728, 182), tier="primary", src_id=z_d.node_id, dst_id=z_r.node_id)
    c.add_arrow_pts((484, 284), (512, 284), tier="normal", src_id=z_c.node_id, dst_id=z_r.node_id)

    sens = c.add_node(16, 422, 444, 82, ["Robustness & Shock Audit", "Placebo, Sensitivity & Regime Stress"], tone="neutral")
    memo = c.add_stadium(492, 422, 452, 82, [memo_title, "Prioritized Targets, Budget & Phased Rollout"], tone="primary", emphasis="focal")
    c.add_arrow_pts((238, 386), (238, 422), tier="normal", src_id=z_c.node_id, dst_id=sens.node_id)
    c.add_arrow_pts((728, 386), (728, 422), tier="primary", src_id=z_r.node_id, dst_id=memo.node_id)
    c.add_arrow(sens, memo, "right", "left", tier="accent")
    return c


def build_causal_loop_diagram(
    nodes_spec: Sequence[Tuple[str, float, float, str]],
    links_spec: Sequence[Tuple[int, int, str, str, float]],
    track: str = "B",
) -> MCMDiagramCanvas:
    """Polarized Causal Loop / Feedback Dynamics diagram (circles + curved +/- arcs)."""
    c = MCMDiagramCanvas(860, 440, track=track)
    refs = []
    for label, cx, cy, tone in nodes_spec:
        refs.append(c.add_circle(cx, cy, 58, label.split("\n"), tone=tone, emphasis="focal" if tone == "primary" else "normal", font_size=15.8))
    for i_src, i_dst, pol, lbl, bend in links_spec:
        s, d = refs[i_src], refs[i_dst]
        sx, sy = s.anchor("center"); dx, dy = d.anchor("center")
        dist = max(1.0, math.hypot(dx - sx, dy - sy))
        ang = math.atan2(dy - sy, dx - sx)
        r = s.w / 2.0 + 4.0
        fan = math.copysign(min(0.28, abs(bend) / max(120.0, dist) * 0.72), bend) if abs(bend) > 4.0 else 0.0
        p1 = (sx + r * math.cos(ang + fan), sy + r * math.sin(ang + fan))
        p2 = (dx + r * math.cos(ang + math.pi - fan), dy + r * math.sin(ang + math.pi - fan))
        mx, my = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
        nx, ny = -(p2[1] - p1[1]), (p2[0] - p1[0])
        L = max(1.0, math.hypot(nx, ny))
        ctrl = (mx + bend * nx / L, my + bend * ny / L)
        c.add_curved_arrow(p1, p2, ctrl, tier="primary" if pol == "+" else "accent", polarity=pol, label=lbl, src_id=s.node_id, dst_id=d.node_id)
    return c


def build_physical_coordinate_schematic(
    domain_title: str = "(a) 3D Continuous Domain & Axes",
    mechanism_title: str = "(b) Force / State Profile Decomposition",
    x_label: str = "x (Width W)",
    y_label: str = "y (Depth D)",
    z_label: str = "z (Field h)",
    field_label: str = "h(x, y, t)",
    mode_a: Tuple[str, str] = ("Regime A", "Primary Load"),
    mode_b: Tuple[str, str] = ("Regime B", "Secondary Load"),
    curve_title: str = "Transverse Field Distribution",
    track: str = "A",
) -> MCMDiagramCanvas:
    """Track A 2-panel 3D isometric coordinate domain + continuous mechanism schematic (non-box visual)."""
    c = MCMDiagramCanvas(960, 460, track=track)
    st, sc, ac = c.theme["primary"], c.theme["secondary"], c.theme["accent"]

    # Panel (a) borderless soft ground + 3D axonometric slab + grid + coordinate axes + depression ellipse
    c.add_zone(14, 14, 456, 432, title=domain_title, fill=c.theme["primary_tint"], borderless=True)
    geom = [
        '<g data-role="graphic">',
        # Front face & top face of isometric domain slab
        f'<polygon points="74,264 354,264 422,172 142,172" fill="#FFFFFF" stroke="{st}" stroke-width="1.8"/>',
        f'<polygon points="74,264 354,264 354,322 74,322" fill="{c.theme["primary_fill"]}" stroke="{st}" stroke-width="1.6"/>',
        f'<polygon points="354,264 422,172 422,230 354,322" fill="#E8EEF5" stroke="{st}" stroke-width="1.6"/>',
    ]
    # Subtle mesh lines on top plane
    for frac in (0.25, 0.50, 0.75):
        x_f = 74 + frac * 280
        geom.append(f'<line x1="{x_f:.1f}" y1="264" x2="{x_f+68:.1f}" y2="172" stroke="#9AA8B6" stroke-width="0.8"/>')
        y_f = 264 - frac * 92
        dx_f = frac * 68
        geom.append(f'<line x1="{74+dx_f:.1f}" y1="{y_f:.1f}" x2="{354+dx_f:.1f}" y2="{y_f:.1f}" stroke="#9AA8B6" stroke-width="0.8"/>')
    # Active contour ellipses & depth vector
    geom.extend([
        f'<ellipse cx="248" cy="218" rx="92" ry="30" fill="{c.theme["secondary_fill"]}" fill-opacity="0.55" stroke="{sc}" stroke-width="1.6"/>',
        f'<ellipse cx="248" cy="218" rx="50" ry="15" fill="{c.theme["accent_fill"]}" fill-opacity="0.72" stroke="{ac}" stroke-width="1.6"/>',
        # Coordinate axes O -> x, y, z (tagged data-role="axis" so flowchart connector audit distinguishes physical axes)
        f'<line x1="74" y1="264" x2="74" y2="86" stroke="{ac}" stroke-width="2.4" data-role="axis" marker-end="url(#arrow_accent)"/>',
        f'<line x1="74" y1="264" x2="412" y2="264" stroke="#141D26" stroke-width="2.4" data-role="axis" marker-end="url(#arrow_primary)"/>',
        f'<line x1="74" y1="264" x2="154" y2="156" stroke="#141D26" stroke-width="2.4" data-role="axis" marker-end="url(#arrow_primary)"/>',
        # Depth drop vector & front cross-section trough
        f'<line x1="248" y1="218" x2="248" y2="286" stroke="{ac}" stroke-width="2.2" data-role="axis" marker-end="url(#arrow_accent)"/>',
        f'<path d="M 118,264 Q 186,294 248,284 Q 308,294 344,264" fill="none" stroke="{ac}" stroke-width="2.2"/>',
        '</g>',
    ])
    c.nodes_svg.append("\n".join(geom))
    c.grouped_svg.append("\n".join(geom))
    labels = [
        f'<text x="74" y="76" text-anchor="middle" font-family="{c.sans_family}" font-size="16.0" font-weight="700" fill="{ac}">{escape(z_label)}</text>',
        f'<text x="196" y="150" text-anchor="middle" font-family="{c.sans_family}" font-size="16.0" font-weight="700" fill="#141D26">{escape(y_label)}</text>',
        f'<text x="242" y="346" text-anchor="middle" font-family="{c.sans_family}" font-size="16.0" font-weight="700" fill="#141D26">{escape(x_label)}</text>',
        f'<text x="304" y="250" text-anchor="middle" font-family="{c.sans_family}" font-size="15.8" font-weight="700" fill="{ac}" stroke="#FFFFFF" stroke-width="3.2" paint-order="stroke">{escape(field_label)}</text>',
    ]
    c.labels_svg.extend(labels)
    c.grouped_svg.extend(labels)
    # Bottom pipeline input strip inside Panel (a)
    n_in = c.add_node(34, 372, 186, 56, ["Measurement", "Point Cloud"], tone="white", font_size=15.6)
    n_gr = c.add_node(260, 372, 186, 56, ["Discrete Grid", "Boundary Frame"], tone="primary", font_size=15.6)
    c.add_arrow(n_in, n_gr, "right", "left", tier="normal")

    # Panel (b): Mode cards feeding cleanly into continuous bimodal vs unimodal profile schematic
    c.add_zone(490, 14, 456, 432, title=mechanism_title, fill=c.theme["secondary_tint"], borderless=True)
    m_a = c.add_node(510, 62, 200, 118, [mode_a[0], mode_a[1]], tone="white", font_size=16.0)
    m_b = c.add_node(726, 62, 200, 118, [mode_b[0], mode_b[1]], tone="accent", font_size=16.0)
    p_box = c.add_node(510, 214, 416, 214, [], tone="white")
    c.add_arrow_pts((610, 180), (610, 214), tier="normal", src_id=m_a.node_id, dst_id=p_box.node_id)
    c.add_arrow_pts((826, 180), (826, 214), tier="accent", src_id=m_b.node_id, dst_id=p_box.node_id)
    c.labels_svg.append(f'<text x="718" y="242" text-anchor="middle" font-family="{c.sans_family}" font-size="16.2" font-weight="700" fill="{st}">{escape(curve_title)}</text>')
    prof = [
        '<g data-role="graphic">',
        f'<line x1="538" y1="382" x2="898" y2="382" stroke="#2A323B" stroke-width="1.6"/>',
        f'<line x1="718" y1="264" x2="718" y2="382" stroke="#8C99A6" stroke-width="1.2" stroke-dasharray="4,3"/>',
        f'<path d="M 552,382 C 598,382 622,290 676,294 C 702,296 710,318 718,318 C 726,318 734,296 760,294 C 814,290 838,382 884,382" fill="none" stroke="{st}" stroke-width="2.6"/>',
        f'<path d="M 544,382 C 584,312 632,312 666,356 C 696,382 740,382 770,356 C 804,312 852,312 892,382" fill="none" stroke="{ac}" stroke-width="2.2" stroke-dasharray="6,4"/>',
        '</g>',
    ]
    c.nodes_svg.append("\n".join(prof))
    c.grouped_svg.append("\n".join(prof))
    plbls = [
        f'<text x="614" y="278" text-anchor="middle" font-family="{c.sans_family}" font-size="15.6" font-weight="700" fill="{st}">Primary Mode</text>',
        f'<text x="830" y="294" text-anchor="middle" font-family="{c.sans_family}" font-size="15.6" font-weight="700" fill="{ac}">Coupled Mode</text>',
        f'<text x="550" y="408" text-anchor="middle" font-family="{c.sans_family}" font-size="15.6" fill="#2A323B">0</text>',
        f'<text x="718" y="408" text-anchor="middle" font-family="{c.sans_family}" font-size="15.6" fill="#2A323B">W/2</text>',
        f'<text x="886" y="408" text-anchor="middle" font-family="{c.sans_family}" font-size="15.6" fill="#2A323B">W</text>',
    ]
    c.labels_svg.extend(plbls)
    c.grouped_svg.extend(plbls)
    return c


def build_isometric_layered_architecture(
    layer_specs: Sequence[Dict[str, Any]],
    couplings: Sequence[Any] = (),
    track: str = "D",
    width: float = 960,
    height: float = 540,
    title: str = "",
) -> MCMDiagramCanvas:
    """Publication builder for 3-to-4-layer 2.5D segmented isometric architecture with vertical piercing arrows."""
    c = MCMDiagramCanvas(width, height, track=track)
    specs = list(layer_specs)
    n = max(1, len(specs))
    top_margin = 48.0 if title else 24.0
    bot_margin = 26.0
    usable_h = max(180.0, float(height) - top_margin - bot_margin)
    slab_w = min(404.0, float(width) * 0.42)
    slab_d = min(104.0, usable_h / max(2.2, n * 1.52))
    thickness = 12.0
    cx = float(width) * 0.50

    if title:
        title_fs = max(c._min_svg_px(), 18.0)
        t_svg = c._svg_text_lines(cx, 24.0, [title], title_fs, color=c.theme["primary"], bold_first=True, sans=True, role="zone")
        c.labels_svg.append(t_svg)
        c.grouped_svg.append(t_svg)

    if n == 1:
        cys = [top_margin + usable_h / 2.0]
    else:
        first_cy = top_margin + slab_d * 0.58 + 14.0
        last_cy = float(height) - bot_margin - slab_d * 0.55 - thickness
        step = (last_cy - first_cy) / float(n - 1)
        cys = [first_cy + i * step for i in range(n)]

    default_tones = ("primary", "secondary", "neutral", "primary")
    slabs: List[Optional[NodeRef]] = [None] * n
    # Draw bottom-to-top so upper layers sit naturally over lower-layer extrusions in 2.5D depth
    for idx in range(n - 1, -1, -1):
        spec = specs[idx]
        lbl_side = spec.get("label_side", "left")
        tone = spec.get("tone", default_tones[idx % len(default_tones)])
        slab = c.add_iso_slab(
            cx=cx,
            cy=cys[idx],
            w=float(spec.get("w", slab_w)),
            d=float(spec.get("d", slab_d)),
            thickness=float(spec.get("thickness", thickness)),
            title=spec.get("title", f"Layer {idx + 1}"),
            tone=tone,
            segments=spec.get("segments"),
            grid_divisions=spec.get("grid_divisions", (3, 2)),
            label_side=lbl_side,
            font_size=float(spec.get("font_size", 16.0)),
        )
        slabs[idx] = slab

        for pr in spec.get("prisms", ()):
            if isinstance(pr, dict):
                c.add_iso_prism(
                    slab,
                    u=float(pr.get("u", 0.5)),
                    v=float(pr.get("v", 0.5)),
                    du=float(pr.get("du", 0.16)),
                    dv=float(pr.get("dv", 0.22)),
                    h_px=float(pr.get("h_px", 22.0)),
                    label=str(pr.get("label", "")),
                    tone=str(pr.get("tone", "secondary")),
                )
            else:
                pu, pv, pdu, pdv, ph, plbl, ptone = pr
                c.add_iso_prism(slab, float(pu), float(pv), float(pdu), float(pdv), float(ph), str(plbl), str(ptone))

        note_val = spec.get("note")
        if note_val:
            note_lines = note_val.split("\n") if isinstance(note_val, str) else list(note_val)
            opp_side = "right" if lbl_side == "left" else "left"
            if opp_side == "right":
                nx = cx + float(spec.get("w", slab_w)) * 0.50 + 22.0
                tpt = slab.iso_pt(1.0, 0.5)
                c.add_callout_note(nx, cys[idx], note_lines, target_pt=tpt, align="left")
            else:
                nx = cx - float(spec.get("w", slab_w)) * 0.50 - 22.0
                tpt = slab.iso_pt(0.0, 0.5)
                c.add_callout_note(nx, cys[idx], note_lines, target_pt=tpt, align="right")

    for cp in couplings:
        if isinstance(cp, dict):
            s_i = int(cp["src"])
            d_i = int(cp["dst"])
            u_s = float(cp.get("u", 0.5))
            v_s = float(cp.get("v", 0.5))
            u_d = float(cp.get("u_dst", u_s))
            v_d = float(cp.get("v_dst", v_s))
            lbl = str(cp.get("label", ""))
            tier = str(cp.get("tier", "primary"))
            lbl_side = str(cp.get("label_side", "right" if u_s >= 0.5 else "left"))
            lbl_off = cp.get("label_offset")
        else:
            s_i, d_i, u_s, v_s, lbl, tier = cp
            u_d, v_d = float(u_s), float(v_s)
            lbl_side = "right" if float(u_s) >= 0.5 else "left"
            lbl_off = None

        src_slab = slabs[int(s_i)]
        dst_slab = slabs[int(d_i)]
        if src_slab is None or dst_slab is None:
            continue
        p1 = src_slab.iso_pt(float(u_s), float(v_s))
        p2 = dst_slab.iso_pt(float(u_d), float(v_d))
        eff_tier, cfg = _resolve_arrow_tier(tier)
        dot_svg = f'<circle cx="{p1[0]:.1f}" cy="{p1[1]:.1f}" r="3.0" fill="{cfg["color"]}" data-role="graphic"/>'
        c.arrows_svg.append(dot_svg)
        c.grouped_svg.append(dot_svg)
        if lbl_off is None:
            offset_pair = (12.0, 4.0) if lbl_side == "right" else (-12.0, 4.0)
        else:
            offset_pair = (float(lbl_off[0]), float(lbl_off[1]))
        anchor_mode = "start" if lbl_side == "right" else "end"
        c.add_arrow_pts(
            p1, p2, tier=eff_tier, label=lbl, label_offset=offset_pair,
            src_id=src_slab.node_id, dst_id=dst_slab.node_id, label_anchor=anchor_mode,
        )
    return c
