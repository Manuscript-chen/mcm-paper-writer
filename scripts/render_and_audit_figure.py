"""Render SVG to 600-DPI PNG via Playwright and enforce automated visual & geometric gates.

Supports BOTH:
  - SVG inputs (.svg): Static XML + vector geometry gates (zero gloss/gradients, zero pill boxes,
    zero 4-side decorative stripes, zero slightly tilted arrows, zero disconnected arrow endpoints,
    zero isolated unlinked nodes, <= 6 dashed enclosures) + live Chromium DOM checks (zero clipped
    text, zero overlapping text, zero straight connectors crossing text, min print font >= 7.0 pt)
    + 600-DPI color and grayscale PNG export.
  - Raster PNG inputs (.png): Resolution, anti-neon HSV ratio, whitespace balance, border clipping,
    and grayscale contrast checks + grayscale twin export.

Usage:
    python render_and_audit_figure.py <input.svg|png> <output.png> [--print-cm 15.8] [--gray-out gray.png]
"""

import argparse
import colorsys
import math
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image


def find_browser_exe() -> Optional[str]:
    """Locate Chromium/Edge cross-platform via PATH first, then standard system locations."""
    for name in ("msedge", "chrome", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/usr/bin/chromium",
        "/usr/bin/google-chrome",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def _is_chromatic_hex(color: str) -> bool:
    c = (color or "").strip().lower()
    if not re.match(r"^#[0-9a-f]{6}$", c):
        return False
    r, g, b = int(c[1:3], 16) / 255.0, int(c[3:5], 16) / 255.0, int(c[5:7], 16) / 255.0
    _, s, v = colorsys.rgb_to_hsv(r, g, b)
    return s > 0.14 and v < 0.98


def _dist_pt_to_bbox(px: float, py: float, x: float, y: float, w: float, h: float) -> float:
    dx = max(x - px, 0.0, px - (x + w))
    dy = max(y - py, 0.0, py - (y + h))
    return math.hypot(dx, dy)


def _dist_pt_to_rect_border(px: float, py: float, x: float, y: float, w: float, h: float) -> float:
    """Distance from point (px, py) to the perimeter of rectangle (x, y, w, h)."""
    if x <= px <= x + w and y <= py <= y + h:
        return min(px - x, (x + w) - px, py - y, (y + h) - py)
    return _dist_pt_to_bbox(px, py, x, y, w, h)


def _dist_pt_to_circle_border(px: float, py: float, cx: float, cy: float, r: float) -> float:
    return abs(math.hypot(px - cx, py - cy) - r)


def _dist_pt_to_segment(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    seg_sq = dx * dx + dy * dy
    if seg_sq < 1e-9:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _point_in_polygon(px: float, py: float, pts: List[Tuple[float, float]]) -> bool:
    inside = False
    n = len(pts)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _dist_pt_to_polygon_border(px: float, py: float, pts: List[Tuple[float, float]]) -> float:
    if len(pts) < 2:
        return 9999.0
    best = 9999.0
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        d = _dist_pt_to_segment(px, py, ax, ay, bx, by)
        if d < best:
            best = d
    return best


def _dist_pt_to_ellipse_border(px: float, py: float, cx: float, cy: float, rx: float, ry: float) -> float:
    if rx <= 1e-6 or ry <= 1e-6:
        return math.hypot(px - cx, py - cy)
    samples = 64
    step = (2.0 * math.pi) / samples
    best_a = 0.0
    best_d = 9999.0
    for k in range(samples):
        ang = k * step
        d = math.hypot(px - (cx + rx * math.cos(ang)), py - (cy + ry * math.sin(ang)))
        if d < best_d:
            best_d = d
            best_a = ang
    lo, hi = best_a - step, best_a + step
    for _ in range(10):
        m1 = lo + (hi - lo) / 3.0
        m2 = hi - (hi - lo) / 3.0
        d1 = math.hypot(px - (cx + rx * math.cos(m1)), py - (cy + ry * math.sin(m1)))
        d2 = math.hypot(px - (cx + rx * math.cos(m2)), py - (cy + ry * math.sin(m2)))
        if d1 < d2:
            hi = m2
            best_d = min(best_d, d1)
        else:
            lo = m1
            best_d = min(best_d, d2)
    return best_d


def _dist_pt_to_stadium_border(px: float, py: float, x: float, y: float, w: float, h: float) -> float:
    r = min(w / 2.0, h / 2.0)
    cy = y + h / 2.0
    return abs(_dist_pt_to_segment(px, py, x + r, cy, x + w - r, cy) - r)


def _parse_polygon_pts(points_str: str) -> List[Tuple[float, float]]:
    nums = [float(v) for v in re.findall(r"[-+]?\d*\.?\d+", points_str or "")]
    return [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]


def _parse_closed_path_bbox(d_str: str) -> Optional[Tuple[float, float, float, float]]:
    """Compute exact bounding box for closed SVG shape paths (M/L/H/V/A/Q/C/Z), including semicircular arcs."""
    tokens = re.findall(r"[A-Za-z]|[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", d_str or "")
    xs: List[float] = []
    ys: List[float] = []
    cx = cy = 0.0
    i = 0
    cmd = ""
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd in ("Z", "z"):
                continue
        if cmd in ("M", "L", "T") and i + 1 < len(tokens):
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            xs.append(cx); ys.append(cy)
            i += 2
            if cmd == "M":
                cmd = "L"
        elif cmd == "H" and i < len(tokens):
            cx = float(tokens[i])
            xs.append(cx); ys.append(cy)
            i += 1
        elif cmd == "V" and i < len(tokens):
            cy = float(tokens[i])
            xs.append(cx); ys.append(cy)
            i += 1
        elif cmd == "Q" and i + 3 < len(tokens):
            qx, qy, nx, ny = float(tokens[i]), float(tokens[i + 1]), float(tokens[i + 2]), float(tokens[i + 3])
            xs.extend([qx, nx]); ys.extend([qy, ny])
            cx, cy = nx, ny
            i += 4
        elif cmd == "C" and i + 5 < len(tokens):
            vals = [float(tokens[i + k]) for k in range(6)]
            xs.extend([vals[0], vals[2], vals[4]]); ys.extend([vals[1], vals[3], vals[5]])
            cx, cy = vals[4], vals[5]
            i += 6
        elif cmd == "A" and i + 6 < len(tokens):
            rx = abs(float(tokens[i]))
            ry = abs(float(tokens[i + 1]))
            sweep = int(float(tokens[i + 4]))
            nx, ny = float(tokens[i + 5]), float(tokens[i + 6])
            if abs(cx - nx) < 1.0:
                sign = (1.0 if ny > cy else -1.0) * (1.0 if sweep == 1 else -1.0)
                xs.append(cx + sign * rx)
                ys.append(0.5 * (cy + ny))
            elif abs(cy - ny) < 1.0:
                sign = (1.0 if nx > cx else -1.0) * (-1.0 if sweep == 1 else 1.0)
                xs.append(0.5 * (cx + nx))
                ys.append(cy + sign * ry)
            xs.append(nx); ys.append(ny)
            cx, cy = nx, ny
            i += 7
        else:
            i += 1
    if not xs or not ys:
        return None
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    return (min_x, min_y, max_x - min_x, max_y - min_y)


def _is_loud_red_hex(color: str) -> bool:
    c = (color or "").strip().lower()
    if not re.match(r"^#[0-9a-f]{6}$", c):
        return False
    r, g, b = int(c[1:3], 16) / 255.0, int(c[3:5], 16) / 255.0, int(c[5:7], 16) / 255.0
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    is_red_hue = (h <= 0.06) or (h >= 0.94)
    return is_red_hue and s > 0.45 and v > 0.55


def audit_svg_diagnostics(svg_content: str) -> Dict[str, object]:
    """Compute soft geometry-diversity and palette-restraint diagnostics (never breaks clean figures)."""
    if "matplotlib" in svg_content[:1500].lower():
        return {}
    root = ET.fromstring(svg_content)
    vb = root.attrib.get("viewBox", "")
    if vb:
        _, _, vw, vh = [float(x) for x in vb.split()]
    else:
        vw = float(re.sub(r"[^0-9.]", "", root.attrib.get("width", "1000")))
        vh = float(re.sub(r"[^0-9.]", "", root.attrib.get("height", "500")))

    shape_kinds: set = set()
    func_count = 0
    loud_red_boxes = 0

    def _walk_diag(elem, in_graphic: bool = False, parent_kind: str = "") -> None:
        nonlocal func_count, loud_red_boxes
        tag = elem.tag.split("}")[-1]
        if tag == "defs":
            return
        is_graphic = in_graphic or (elem.attrib.get("data-role") in ("graphic", "leader", "axis"))
        dkind = elem.attrib.get("data-kind", parent_kind)
        if tag == "g" and not is_graphic:
            if dkind in ("cylinder", "stadium", "diamond", "hexagon", "parallelogram", "ellipse",
                         "iso_slab", "iso_prism", "chevron", "data_stack", "micro", "icon"):
                shape_kinds.add(dkind)
                if dkind not in ("chevron", "iso_prism"):
                    func_count += 1
        elif not is_graphic:
            fill_val = elem.attrib.get("fill", "none").strip()
            if tag == "rect":
                try:
                    w = float(elem.attrib.get("width", "0"))
                    h = float(elem.attrib.get("height", "0"))
                    is_bg = (w >= vw * 0.96 and h >= vh * 0.96)
                    if not is_bg and dkind not in ("zone", "banner", "data_stack", "micro", "callout_note"):
                        if w >= 36.0 and h >= 24.0 and elem.attrib.get("data-role", "") not in ("legend", "banner"):
                            shape_kinds.add("rect")
                            func_count += 1
                            if _is_loud_red_hex(fill_val) and (w * h >= 1200.0):
                                loud_red_boxes += 1
                except ValueError:
                    pass
            elif tag == "circle":
                try:
                    r = float(elem.attrib.get("r", "0"))
                    if r >= 12.0 and dkind not in ("icon", "callout_note"):
                        shape_kinds.add("circle")
                        func_count += 1
                        if _is_loud_red_hex(fill_val):
                            loud_red_boxes += 1
                except ValueError:
                    pass
            elif tag == "ellipse":
                try:
                    rx = float(elem.attrib.get("rx", "0"))
                    ry = float(elem.attrib.get("ry", "0"))
                    if rx >= 18.0 and ry >= 12.0 and dkind not in ("cylinder", "callout_note"):
                        shape_kinds.add("ellipse")
                        if dkind != "ellipse":
                            func_count += 1
                        if _is_loud_red_hex(fill_val):
                            loud_red_boxes += 1
                except ValueError:
                    pass
            elif tag == "polygon":
                if dkind not in ("zone", "banner", "chevron", "iso_side", "iso_slab", "iso_prism",
                                 "diamond", "hexagon", "parallelogram", "callout_note"):
                    pts = _parse_polygon_pts(elem.attrib.get("points", ""))
                    if len(pts) == 6:
                        shape_kinds.add("hexagon")
                        func_count += 1
                    elif len(pts) == 4:
                        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                        if (max(xs) - min(xs)) >= 36.0 and (max(ys) - min(ys)) >= 24.0:
                            shape_kinds.add("polygon")
                            func_count += 1
                if dkind not in ("zone", "banner", "chevron", "iso_side") and _is_loud_red_hex(fill_val):
                    loud_red_boxes += 1
        for ch in elem:
            _walk_diag(ch, is_graphic, dkind)

    _walk_diag(root)
    diag_warnings: List[str] = []
    if func_count >= 5 and len(shape_kinds) <= 1:
        diag_warnings.append("geometry_monotony: all functional nodes use a single shape kind; consider semantic variety")
    if loud_red_boxes >= 2:
        diag_warnings.append(f"loud_red_boxes: {loud_red_boxes} routine shapes use saturated red fill")
    return {
        "shape_kinds": sorted(shape_kinds),
        "shape_diversity_count": len(shape_kinds),
        "loud_red_boxes": loud_red_boxes,
        "diagnostic_warnings": diag_warnings,
    }


def audit_svg_font_floor_fast(svg_path: str, print_cm: float = 15.8, min_print_pt: float = 7.0) -> Tuple[float, Optional[str]]:
    """Fast XML check verifying every non-empty <text> outside <defs> meets min_print_pt at print_cm."""
    raw = open(svg_path, encoding="utf-8", errors="ignore").read()
    root = ET.fromstring(raw)
    vb = root.attrib.get("viewBox", "")
    if vb:
        _, _, vw, _ = [float(x) for x in vb.split()]
    else:
        vw = float(re.sub(r"[^0-9.]", "", root.attrib.get("width", "1000")) or 1000.0)
    pt_per_unit = ((print_cm / 2.54) * 72.0) / max(vw, 1.0)
    min_pt = 999.0

    def _walk(el, scale_acc: float = 1.0) -> None:
        nonlocal min_pt
        tag = el.tag.split("}")[-1]
        if tag == "defs":
            return
        tr = el.attrib.get("transform", "")
        sm = re.search(r"scale\(\s*([-\d.]+)(?:[\s,]+([-\d.]+))?\s*\)", tr)
        sc = scale_acc * (abs(float(sm.group(2) or sm.group(1))) if sm else 1.0)
        if tag == "text":
            txt = "".join(el.itertext()).strip()
            if txt:
                style = el.attrib.get("style", "")
                fs_m = re.search(r"font(?:-size)?:\s*(?:bold\s+|italic\s+)*(\d+(?:\.\d+)?)\s*(?:px|pt)", style)
                if fs_m:
                    fs = float(fs_m.group(1))
                else:
                    fs_attr = el.attrib.get("font-size", "")
                    m_num = re.search(r"(\d+(?:\.\d+)?)", fs_attr)
                    fs = float(m_num.group(1)) if m_num else 12.0
                eff_pt = fs * sc * pt_per_unit
                if eff_pt < min_pt:
                    min_pt = eff_pt
            return
        for ch in el:
            _walk(ch, sc)

    _walk(root)
    if min_pt < 999.0 and min_pt < min_print_pt:
        return round(min_pt, 2), f"SVG printed font {min_pt:.2f}pt < {min_print_pt:.1f}pt at {print_cm}cm ({os.path.basename(svg_path)})"
    return (round(min_pt, 2) if min_pt < 999.0 else 0.0), None


def _segments_strictly_cross(
    a1: Tuple[float, float], a2: Tuple[float, float],
    b1: Tuple[float, float], b2: Tuple[float, float],
) -> bool:
    """Return True if two 2D segments intersect strictly in their interiors (0.05 < t, u < 0.95)."""
    dax, day = a2[0] - a1[0], a2[1] - a1[1]
    dbx, dby = b2[0] - b1[0], b2[1] - b1[1]
    denom = dax * dby - day * dbx
    if abs(denom) < 1e-9:
        return False
    rx, ry = b1[0] - a1[0], b1[1] - a1[1]
    t = (rx * dby - ry * dbx) / denom
    u = (rx * day - ry * dax) / denom
    return (0.05 < t < 0.95) and (0.05 < u < 0.95)


def _arrow_polyline(pts: List[Tuple[float, float]], is_curved: bool) -> List[Tuple[float, float]]:
    if not is_curved or len(pts) < 3:
        return pts
    out: List[Tuple[float, float]] = []
    steps = 16
    if len(pts) == 3:
        p0, p1, p2 = pts
        for k in range(steps + 1):
            t = k / float(steps)
            mt = 1.0 - t
            out.append((mt * mt * p0[0] + 2.0 * mt * t * p1[0] + t * t * p2[0],
                        mt * mt * p0[1] + 2.0 * mt * t * p1[1] + t * t * p2[1]))
        return out
    if len(pts) == 4:
        p0, p1, p2, p3 = pts
        for k in range(steps + 1):
            t = k / float(steps)
            mt = 1.0 - t
            out.append((mt**3 * p0[0] + 3.0 * mt**2 * t * p1[0] + 3.0 * mt * t**2 * p2[0] + t**3 * p3[0],
                        mt**3 * p0[1] + 3.0 * mt**2 * t * p1[1] + 3.0 * mt * t**2 * p2[1] + t**3 * p3[1]))
        return out
    return pts


def _polyline_segments(poly: List[Tuple[float, float]]) -> List[Tuple[Tuple[float, float], Tuple[float, float], float, float, float]]:
    segs: List[Tuple[Tuple[float, float], Tuple[float, float], float, float, float]] = []
    for a, b in zip(poly[:-1], poly[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        seg_len = math.hypot(dx, dy)
        if seg_len > 1e-6:
            segs.append((a, b, dx / seg_len, dy / seg_len, seg_len))
    return segs


def _sample_polyline_fracs(
    segs: List[Tuple[Tuple[float, float], Tuple[float, float], float, float, float]],
    total_len: float,
    fracs: List[float],
) -> List[Tuple[float, float, float, float]]:
    if not segs or total_len <= 1e-6:
        return []
    out: List[Tuple[float, float, float, float]] = []
    for f in fracs:
        target = f * total_len
        acc = 0.0
        for a, b, ux, uy, sl in segs:
            if acc + sl >= target or a == segs[-1][0]:
                rem = max(0.0, min(sl, target - acc))
                out.append((a[0] + ux * rem, a[1] + uy * rem, ux, uy))
                break
            acc += sl
    return out


def _point_strictly_inside_node(
    px: float, py: float, sk: str,
    nx: float, ny: float, nw: float, nh: float,
    extra: object, inset: float = 3.0,
) -> bool:
    if sk == "circle":
        cx, cy, r = extra  # type: ignore[misc]
        return r > inset and math.hypot(px - cx, py - cy) <= (r - inset)
    if sk == "ellipse":
        cx, cy, rx, ry = extra  # type: ignore[misc]
        if rx <= inset or ry <= inset:
            return False
        return ((px - cx) / (rx - inset)) ** 2 + ((py - cy) / (ry - inset)) ** 2 <= 1.0
    if sk == "polygon":
        pts = extra  # type: ignore[assignment]
        return _point_in_polygon(px, py, pts) and _dist_pt_to_polygon_border(px, py, pts) >= inset
    return (nx + inset <= px <= nx + nw - inset) and (ny + inset <= py <= ny + nh - inset)


def audit_svg_static(svg_content: str, max_words_per_node: int = 12, max_arrow_words: int = 4) -> Dict[str, List[str]]:
    if "matplotlib" in svg_content[:1500].lower():
        return {}
    root = ET.fromstring(svg_content)
    vb = root.attrib.get("viewBox", "")
    if vb:
        _, _, vw, vh = [float(x) for x in vb.split()]
    else:
        vw = float(re.sub(r"[^0-9.]", "", root.attrib.get("width", "1000")))
        vh = float(re.sub(r"[^0-9.]", "", root.attrib.get("height", "500")))

    issues: Dict[str, List[str]] = {
        "gloss_gradients": [],
        "pill_boxes": [],
        "decorative_stripes": [],
        "long_arrow_labels": [],
        "long_text_lines": [],
        "dashed_excess": [],
        "tilted_arrows": [],
        "disconnected_endpoints": [],
        "isolated_nodes": [],
        "raw_ascii_math": [],
        "flow_backtrack": [],
        "decorative_placeholder_icon": [],
        "undefined_markers": [],
        "arrow_pileup": [],
        "jammed_short_arrow": [],
        "arrow_overlap": [],
        "arrow_grazes_border": [],
        "leader_crossing": [],
    }
    defined_markers = set()
    for el in root.iter():
        if el.tag.split("}")[-1] == "marker":
            mid = el.attrib.get("id", "").strip()
            if mid:
                defined_markers.add(mid)
    seen_undef_markers = set()
    dashed_count = 0
    stadium_rect_count = 0
    shapes = []           # (kind, x, y, w, h, cx, cy, r, extra)
    zones = []            # (x, y, w, h)
    func_nodes = []       # (id_or_label, x, y, w, h)
    grazing_nodes = []    # (id_or_label, shape_kind, x, y, w, h, extra) — non-container functional nodes
    icon_nodes = []       # (id_or_label, cx, cy, r)
    arrows = []           # (p1, p2, all_pts, is_curved, is_dashed)
    leaders: List[List[Tuple[float, float]]] = []

    def _parse_path_pts(d_str: str) -> Tuple[List[Tuple[float, float]], bool]:
        is_curved = bool(re.search(r"[QqCcAaSsTt]", d_str))
        nums = [float(v) for v in re.findall(r"[-+]?\d*\.?\d+", d_str)]
        pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
        return pts, is_curved

    def walk(elem, in_graphic=False, parent_kind="", parent_id=""):
        nonlocal dashed_count, stadium_rect_count
        tag = elem.tag.split("}")[-1]
        if tag == "defs":
            return
        is_graphic = in_graphic or (elem.attrib.get("data-role") == "graphic")
        dkind = elem.attrib.get("data-kind", parent_kind)
        gid = elem.attrib.get("id", parent_id)

        # Tier-1 check: every marker-end / marker-start / marker-mid url(#id) must resolve in <defs>
        for m_attr in ("marker-end", "marker-start", "marker-mid"):
            m_val = elem.attrib.get(m_attr, "")
            if m_val:
                for ref_id in re.findall(r"url\(\s*#([A-Za-z0-9_.:-]+)\s*\)", m_val):
                    if ref_id not in defined_markers and ref_id not in seen_undef_markers:
                        seen_undef_markers.add(ref_id)
                        issues["undefined_markers"].append(f"url(#{ref_id})")
        st_val = elem.attrib.get("style", "")
        if "marker" in st_val and "url(" in st_val:
            for ref_id in re.findall(r"marker-(?:end|start|mid)\s*:\s*url\(\s*#([A-Za-z0-9_.:-]+)\s*\)", st_val):
                if ref_id not in defined_markers and ref_id not in seen_undef_markers:
                    seen_undef_markers.add(ref_id)
                    issues["undefined_markers"].append(f"url(#{ref_id})")

        if tag in ("radialGradient", "linearGradient", "feDropShadow"):
            issues["gloss_gradients"].append(f"<{tag}>")
        elif tag == "g" and dkind == "waypoint":
            try:
                wcx = float(elem.attrib.get("data-cx", "0"))
                wcy = float(elem.attrib.get("data-cy", "0"))
                shapes.append(("circle", wcx, wcy, 0.0, 0.0, wcx, wcy, 0.0, None))
            except ValueError:
                pass
        elif tag == "g" and dkind == "cylinder" and not is_graphic:
            # Compute unified cylinder bounding box from body <path> and top-cap <ellipse>
            min_x = min_y = 1e9
            max_x = max_y = -1e9
            for ch in elem:
                ctag = ch.tag.split("}")[-1]
                if ctag == "path":
                    bb = _parse_closed_path_bbox(ch.attrib.get("d", ""))
                    if bb:
                        min_x = min(min_x, bb[0]); min_y = min(min_y, bb[1])
                        max_x = max(max_x, bb[0] + bb[2]); max_y = max(max_y, bb[1] + bb[3])
                elif ctag == "ellipse":
                    try:
                        ecx = float(ch.attrib.get("cx", "0"))
                        ecy = float(ch.attrib.get("cy", "0"))
                        erx = float(ch.attrib.get("rx", "0"))
                        ery = float(ch.attrib.get("ry", "0"))
                        min_x = min(min_x, ecx - erx); min_y = min(min_y, ecy - ery)
                        max_x = max(max_x, ecx + erx); max_y = max(max_y, ecy + ery)
                    except ValueError:
                        pass
            if max_x > min_x and max_y > min_y:
                bw, bh = max_x - min_x, max_y - min_y
                shapes.append(("rect", min_x, min_y, bw, bh, min_x + bw / 2.0, min_y + bh / 2.0, 0.0, None))
                if bw >= 36.0 and bh >= 24.0:
                    cid = gid or f"cyl@{int(min_x)},{int(min_y)}"
                    func_nodes.append((cid, min_x, min_y, bw, bh))
                    grazing_nodes.append((cid, "rect", min_x, min_y, bw, bh, None))
        elif tag == "rect" and not is_graphic:
            try:
                x = float(elem.attrib.get("x", "0"))
                y = float(elem.attrib.get("y", "0"))
                w = float(elem.attrib.get("width", "0"))
                h = float(elem.attrib.get("height", "0"))
                rx = float(elem.attrib.get("rx", "0"))
                fill_val = elem.attrib.get("fill", "none").strip().lower()
                is_bg = (w >= vw * 0.96 and h >= vh * 0.96)
                if not is_bg:
                    shapes.append(("rect", x, y, w, h, x + w / 2, y + h / 2, 0.0, None))
                    if dkind == "zone":
                        zones.append((x, y, w, h))
                    elif dkind in ("node", "data_stack", "micro", "stadium", ""):
                        if w >= 40 and h >= 28 and elem.attrib.get("data-role", "") not in ("legend", "banner"):
                            rid = elem.attrib.get("id", gid or f"rect@{int(x)},{int(y)}")
                            func_nodes.append((rid, x, y, w, h))
                            grazing_nodes.append((rid, "rect", x, y, w, h, None))
                    if rx >= 10.0 and h <= 56.0:
                        if dkind == "stadium":
                            stadium_rect_count += 1
                            if stadium_rect_count > 2:
                                issues["pill_boxes"].append(f"rect(rx={rx:g}, h={h:g})")
                        else:
                            issues["pill_boxes"].append(f"rect(rx={rx:g}, h={h:g})")
                    if elem.attrib.get("stroke-dasharray", "").strip():
                        dashed_count += 1
                    # 4-side decorative thick accent strip check (left, right, top, bottom)
                    if fill_val not in ("none", "#ffffff", "white", "transparent"):
                        if (1.5 <= w <= 12.0 and h >= 32.0) or (1.5 <= h <= 10.0 and w >= 44.0):
                            issues["decorative_stripes"].append(f"stripe({w:g}x{h:g}@{int(x)},{int(y)})")
            except ValueError:
                pass
        elif tag == "circle" and not is_graphic:
            try:
                cx = float(elem.attrib.get("cx", "0"))
                cy = float(elem.attrib.get("cy", "0"))
                r = float(elem.attrib.get("r", "0"))
                if r >= 3.0:
                    shapes.append(("circle", cx - r, cy - r, 2 * r, 2 * r, cx, cy, r, None))
                if r >= 10.0 and dkind != "callout_note":
                    if dkind == "icon":
                        icon_nodes.append((elem.attrib.get("id", gid or f"icon@{int(cx)},{int(cy)}"), cx, cy, r))
                    if dkind in ("circle", "icon", ""):
                        cid = elem.attrib.get("id", gid or f"circ@{int(cx)},{int(cy)}")
                        func_nodes.append((cid, cx - r, cy - r, 2 * r, 2 * r))
                        grazing_nodes.append((cid, "circle", cx - r, cy - r, 2 * r, 2 * r, (cx, cy, r)))
            except ValueError:
                pass
        elif tag == "ellipse" and not is_graphic:
            try:
                cx = float(elem.attrib.get("cx", "0"))
                cy = float(elem.attrib.get("cy", "0"))
                rx = float(elem.attrib.get("rx", "0"))
                ry = float(elem.attrib.get("ry", "0"))
                if rx >= 3.0 and ry >= 3.0:
                    shapes.append(("ellipse", cx - rx, cy - ry, 2 * rx, 2 * ry, cx, cy, 0.0, (rx, ry)))
                if (rx >= 18.0 and ry >= 12.0
                        and dkind not in ("zone", "banner", "iso_side", "cylinder", "callout_note")
                        and elem.attrib.get("data-role", "") not in ("legend", "banner", "graphic")):
                    eid = elem.attrib.get("id", gid or f"ell@{int(cx)},{int(cy)}")
                    func_nodes.append((eid, cx - rx, cy - ry, 2 * rx, 2 * ry))
                    grazing_nodes.append((eid, "ellipse", cx - rx, cy - ry, 2 * rx, 2 * ry, (cx, cy, rx, ry)))
            except ValueError:
                pass
        elif tag == "polygon" and not is_graphic:
            pts = _parse_polygon_pts(elem.attrib.get("points", ""))
            if len(pts) >= 3:
                xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                bx, by = min(xs), min(ys)
                bw, bh = max(xs) - bx, max(ys) - by
                poly_role = elem.attrib.get("data-role", "")
                poly_dk = elem.attrib.get("data-kind", dkind)
                if poly_dk in ("iso_slab", "iso_prism") and poly_dk != "iso_side" and poly_role == "iso_top":
                    shapes.append(("iso_surface", bx, by, bw, bh, bx + bw / 2.0, by + bh / 2.0, 0.0, pts))
                else:
                    shapes.append(("polygon", bx, by, bw, bh, bx + bw / 2.0, by + bh / 2.0, 0.0, pts))
                if (bw >= 36.0 and bh >= 24.0
                        and poly_dk not in ("zone", "banner", "chevron", "iso_side", "iso_prism", "callout_note")
                        and poly_role not in ("legend", "banner", "graphic")):
                    pid = elem.attrib.get("id", gid or f"poly@{int(bx)},{int(by)}")
                    func_nodes.append((pid, bx, by, bw, bh))
                    if poly_dk != "iso_slab":
                        grazing_nodes.append((pid, "polygon", bx, by, bw, bh, pts))
        elif tag == "line" and elem.attrib.get("data-role") == "leader":
            try:
                lp1 = (float(elem.attrib.get("x1", "0")), float(elem.attrib.get("y1", "0")))
                lp2 = (float(elem.attrib.get("x2", "0")), float(elem.attrib.get("y2", "0")))
                leaders.append([lp1, lp2])
            except ValueError:
                pass
        elif tag == "path" and elem.attrib.get("data-role") == "leader":
            lpts, _ = _parse_path_pts(elem.attrib.get("d", ""))
            if len(lpts) >= 2:
                leaders.append(lpts)
        elif tag == "path" and elem.attrib.get("marker-end") and elem.attrib.get("data-role") not in ("axis", "leader"):
            d_str = elem.attrib.get("d", "")
            pts, is_curved = _parse_path_pts(d_str)
            is_dash = bool(elem.attrib.get("stroke-dasharray", "").strip())
            if len(pts) >= 2:
                arrows.append((pts[0], pts[-1], pts, is_curved, is_dash))
                # Check straight segments for slight accidental tilt (1.5..18 deg off horizontal/vertical)
                if not is_curved:
                    for a, b in zip(pts[:-1], pts[1:]):
                        dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
                        if math.hypot(dx, dy) >= 20.0:
                            ang = math.degrees(math.atan2(dy, dx))
                            if (1.5 < ang < 18.0) or (72.0 < ang < 88.5):
                                issues["tilted_arrows"].append(f"angle={ang:.1f}deg ({int(a[0])},{int(a[1])}->{int(b[0])},{int(b[1])})")
        elif tag == "path" and not is_graphic and not elem.attrib.get("marker-end") and dkind in ("stadium", "cylinder"):
            bb = _parse_closed_path_bbox(elem.attrib.get("d", ""))
            if bb:
                bx, by, bw, bh = bb
                if dkind == "stadium":
                    shapes.append(("stadium", bx, by, bw, bh, bx + bw / 2.0, by + bh / 2.0, 0.0, None))
                    if bw >= 36.0 and bh >= 24.0:
                        sid = elem.attrib.get("id", gid or f"stad@{int(bx)},{int(by)}")
                        func_nodes.append((sid, bx, by, bw, bh))
                        grazing_nodes.append((sid, "rect", bx, by, bw, bh, None))
                else:
                    shapes.append(("rect", bx, by, bw, bh, bx + bw / 2.0, by + bh / 2.0, 0.0, None))
        elif tag == "line" and elem.attrib.get("marker-end") and elem.attrib.get("data-role") not in ("axis", "leader"):
            try:
                p1 = (float(elem.attrib.get("x1", "0")), float(elem.attrib.get("y1", "0")))
                p2 = (float(elem.attrib.get("x2", "0")), float(elem.attrib.get("y2", "0")))
                is_dash = bool(elem.attrib.get("stroke-dasharray", "").strip())
                arrows.append((p1, p2, [p1, p2], False, is_dash))
                dx, dy = abs(p2[0] - p1[0]), abs(p2[1] - p1[1])
                if math.hypot(dx, dy) >= 20.0:
                    ang = math.degrees(math.atan2(dy, dx))
                    if (1.5 < ang < 18.0) or (72.0 < ang < 88.5):
                        issues["tilted_arrows"].append(f"angle={ang:.1f}deg ({int(p1[0])},{int(p1[1])}->{int(p2[0])},{int(p2[1])})")
            except ValueError:
                pass
        elif tag == "text":
            txt = " ".join("".join(elem.itertext()).split())
            role = elem.attrib.get("data-role", "")
            words = txt.split()
            if role == "arrow-label" and len(words) > max_arrow_words:
                issues["long_arrow_labels"].append(f"'{txt}' ({len(words)} words)")
            elif role == "node" and len(words) > max_words_per_node:
                issues["long_text_lines"].append(f"'{txt}' ({len(words)} words)")
            if not re.search(r"https?://|\.(?:png|svg|csv|tsv|json|tex|pdf)\b", txt, flags=re.I):
                if re.search(
                    r"<=|>=|!=|(?<![A-Za-z0-9/\\])[A-Za-z]_[A-Za-z0-9]{1,5}\b|"
                    r"(?<![A-Za-z0-9/\\])(?:CO2|NO2|SO2|H2O)(?![A-Za-z0-9])|"
                    r"[\(,=]\s*(?:alpha|beta|gamma|delta|theta|lambda|sigma|omega|kappa|tau|rho|phi|psi|xi)\b",
                    txt,
                ):
                    issues["raw_ascii_math"].append(f"'{txt[:36]}'")
        for ch in elem:
            walk(ch, is_graphic, dkind, gid)

    walk(root)
    if dashed_count > 6:
        issues["dashed_excess"].append(f"{dashed_count} dashed boxes (>6)")

    # Endpoint attachment check: each arrow start/end must land near a shape border (or on an iso_surface)
    if shapes and arrows:
        for p1, p2, _, _, _ in arrows:
            for tag_pt, pt, lim in (("start", p1, 22.0), ("end", p2, 16.0)):
                best_d = 9999.0
                for sk, x, y, w, h, cx, cy, r, extra in shapes:
                    if sk == "circle":
                        d = _dist_pt_to_circle_border(pt[0], pt[1], cx, cy, r)
                    elif sk == "ellipse":
                        erx, ery = extra
                        d = _dist_pt_to_ellipse_border(pt[0], pt[1], cx, cy, erx, ery)
                    elif sk == "polygon":
                        d = _dist_pt_to_polygon_border(pt[0], pt[1], extra)
                    elif sk == "iso_surface":
                        d = 0.0 if _point_in_polygon(pt[0], pt[1], extra) else _dist_pt_to_polygon_border(pt[0], pt[1], extra)
                    elif sk == "stadium":
                        d = _dist_pt_to_stadium_border(pt[0], pt[1], x, y, w, h)
                    else:
                        d = _dist_pt_to_rect_border(pt[0], pt[1], x, y, w, h)
                    if d < best_d:
                        best_d = d
                if best_d > lim:
                    issues["disconnected_endpoints"].append(f"{tag_pt}({int(pt[0])},{int(pt[1])}) dist={best_d:.0f}px")

    # Isolated node check: standalone functional nodes outside a connected zone must touch >=1 arrow
    if len(arrows) >= 2 and func_nodes:
        all_endpts = [pt for p1, p2, _, _, _ in arrows for pt in (p1, p2)]
        connected_zones = []
        for zx, zy, zw, zh in zones:
            if any(_dist_pt_to_bbox(px, py, zx, zy, zw, zh) <= 24.0 for px, py in all_endpts):
                connected_zones.append((zx, zy, zw, zh))
        for nid, nx, ny, nw, nh in func_nodes:
            touches_arrow = any(_dist_pt_to_bbox(px, py, nx, ny, nw, nh) <= 26.0 for px, py in all_endpts)
            in_conn_zone = any(
                (nx >= zx - 6 and ny >= zy - 6 and nx + nw <= zx + zw + 6 and ny + nh <= zy + zh + 6)
                for zx, zy, zw, zh in connected_zones
            )
            if not touches_arrow and not in_conn_zone:
                issues["isolated_nodes"].append(nid)

        # Disconnected decorative placeholder icon check (fails Text-Mask & visual-weight tests)
        for iid, cx, cy, r in icon_nodes:
            touches_icon = any(_dist_pt_to_circle_border(px, py, cx, cy, r) <= 26.0 for px, py in all_endpts)
            if not touches_icon:
                issues["decorative_placeholder_icon"].append(f"{iid}@{int(cx)},{int(cy)} (disconnected non-flow icon)")

    # Outer-vs-Inner snake-flow direction alignment check (zero backtracking inside RTL lower-row zones)
    if zones and arrows:
        for zx, zy, zw, zh in zones:
            in_right = False
            out_left = False
            in_left = False
            out_right = False
            inner_horiz = []
            for p1, p2, _, is_curved, is_dash in arrows:
                if is_curved or is_dash:
                    continue
                p1_in = (zx + 2 <= p1[0] <= zx + zw - 2 and zy + 2 <= p1[1] <= zy + zh - 2)
                p2_in = (zx + 2 <= p2[0] <= zx + zw - 2 and zy + 2 <= p2[1] <= zy + zh - 2)
                if p1_in and p2_in:
                    if abs(p2[0] - p1[0]) >= 12.0 and abs(p2[1] - p1[1]) <= 10.0:
                        inner_horiz.append((p1, p2))
                else:
                    # Check outer arrows crossing/touching left or right vertical walls
                    if abs(p2[0] - (zx + zw)) <= 12.0 and zy <= p2[1] <= zy + zh and p1[0] > zx + zw + 10.0:
                        in_right = True
                    if abs(p1[0] - zx) <= 12.0 and zy <= p1[1] <= zy + zh and p2[0] < zx - 10.0:
                        out_left = True
                    if abs(p2[0] - zx) <= 12.0 and zy <= p2[1] <= zy + zh and p1[0] < zx - 10.0:
                        in_left = True
                    if abs(p1[0] - (zx + zw)) <= 12.0 and zy <= p1[1] <= zy + zh and p2[0] > zx + zw + 10.0:
                        out_right = True
            is_rtl_zone = (in_right or out_left) and not (in_left or out_right)
            if is_rtl_zone:
                for p1, p2 in inner_horiz:
                    if p2[0] > p1[0] + 12.0:
                        issues["flow_backtrack"].append(
                            f"RTL zone({int(zx)},{int(zy)}) contains L->R arrow ({int(p1[0])},{int(p1[1])}->{int(p2[0])},{int(p2[1])})"
                        )

    # Arrow-rim pileup check: >= 3 distinct arrows terminating within 10.0 px of each other
    if len(arrows) >= 3:
        end_pts = [p2 for _, p2, _, _, _ in arrows]
        visited_idx: set[int] = set()
        for i in range(len(end_pts)):
            if i in visited_idx:
                continue
            comp = [i]
            visited_idx.add(i)
            queue = [i]
            while queue:
                u = queue.pop()
                for v in range(len(end_pts)):
                    if v not in visited_idx and math.hypot(end_pts[u][0] - end_pts[v][0], end_pts[u][1] - end_pts[v][1]) <= 10.0:
                        visited_idx.add(v)
                        comp.append(v)
                        queue.append(v)
            if len(comp) >= 3:
                cx = sum(end_pts[k][0] for k in comp) / len(comp)
                cy = sum(end_pts[k][1] for k in comp) / len(comp)
                issues["arrow_pileup"].append(f"{len(comp)} arrows terminate within 10px near ({int(cx)},{int(cy)})")

    # Implicit anti-jam & anti-overlap geometry gates for schematic arrows and callout leaders
    if arrows:
        arrow_geom = []
        fracs_9 = [0.10 * k for k in range(1, 10)]
        fracs_5 = [0.22, 0.38, 0.50, 0.62, 0.78]
        for p1, p2, all_pts, is_curved, _ in arrows:
            poly = _arrow_polyline(all_pts, is_curved)
            segs = _polyline_segments(poly)
            tot_len = sum(s[4] for s in segs)
            # 1. Jammed short arrow gate (< 18.0 px total connector path length)
            if tot_len < 18.0:
                issues["jammed_short_arrow"].append(
                    f"len={tot_len:.1f}px ({int(p1[0])},{int(p1[1])}->{int(p2[0])},{int(p2[1])})"
                )
            samples_9 = _sample_polyline_fracs(segs, tot_len, fracs_9)
            end_dir = (segs[-1][2], segs[-1][3]) if segs else (0.0, 0.0)
            arrow_geom.append((p1, p2, is_curved, segs, tot_len, samples_9, end_dir))

            # 3. Arrow grazes / cuts strictly inside an unrelated non-container functional node
            if (not is_curved) and grazing_nodes and segs:
                samples_5 = _sample_polyline_fracs(segs, tot_len, fracs_5)
                for nid, sk, nx, ny, nw, nh, extra in grazing_nodes:
                    if (_dist_pt_to_bbox(p1[0], p1[1], nx, ny, nw, nh) <= 20.0 or
                            _dist_pt_to_bbox(p2[0], p2[1], nx, ny, nw, nh) <= 20.0):
                        continue
                    inside_hits = sum(
                        1 for (px, py, _, _) in samples_5
                        if _point_strictly_inside_node(px, py, sk, nx, ny, nw, nh, extra, inset=3.0)
                    )
                    if inside_hits >= 2:
                        issues["arrow_grazes_border"].append(
                            f"arrow({int(p1[0])},{int(p1[1])}->{int(p2[0])},{int(p2[1])}) cuts {nid}"
                        )
                        break

        # 2. Arrow-to-arrow shaft coincidence or overlapping arrowhead termination gate
        n_ar = len(arrow_geom)
        for i in range(n_ar):
            p1_i, p2_i, _, segs_i, len_i, samp_i, dir_i = arrow_geom[i]
            if not segs_i:
                continue
            for j in range(i + 1, n_ar):
                p1_j, p2_j, _, segs_j, len_j, samp_j, dir_j = arrow_geom[j]
                if not segs_j:
                    continue
                shorter_samps, other_segs = (samp_i, segs_j) if len_i <= len_j else (samp_j, segs_i)
                coinc_hits = 0
                for px, py, ux, uy in shorter_samps:
                    best_d = 9999.0
                    best_dot = 0.0
                    for a_pt, b_pt, oux, ouy, _ in other_segs:
                        d = _dist_pt_to_segment(px, py, a_pt[0], a_pt[1], b_pt[0], b_pt[1])
                        if d < best_d:
                            best_d = d
                            best_dot = abs(ux * oux + uy * ouy)
                    if best_d < 4.5 and best_dot > 0.85:
                        coinc_hits += 1
                if coinc_hits >= 3:
                    issues["arrow_overlap"].append(
                        f"coincident shafts ({int(p1_i[0])},{int(p1_i[1])}->{int(p2_i[0])},{int(p2_i[1])}) & "
                        f"({int(p1_j[0])},{int(p1_j[1])}->{int(p2_j[0])},{int(p2_j[1])})"
                    )
                    continue
                end_dist = math.hypot(p2_i[0] - p2_j[0], p2_i[1] - p2_j[1])
                dot_end = dir_i[0] * dir_j[0] + dir_i[1] * dir_j[1]
                if end_dist < 9.0 and dot_end > 0.70:
                    issues["arrow_overlap"].append(
                        f"overlapping tips ({int(p2_i[0])},{int(p2_i[1])}) dist={end_dist:.1f}px"
                    )

    # 4. Callout pointer crossing gate (strict interior intersection between distinct data-role="leader" lines/paths)
    if len(leaders) >= 2:
        for i in range(len(leaders)):
            for j in range(i + 1, len(leaders)):
                crossed = False
                for a1, a2 in zip(leaders[i][:-1], leaders[i][1:]):
                    for b1, b2 in zip(leaders[j][:-1], leaders[j][1:]):
                        if _segments_strictly_cross(a1, a2, b1, b2):
                            mx = int(0.5 * (a1[0] + a2[0]))
                            my = int(0.5 * (a1[1] + a2[1]))
                            issues["leader_crossing"].append(f"leader_{i} x leader_{j} near ({mx},{my})")
                            crossed = True
                            break
                    if crossed:
                        break

    return issues


def audit_png_image(png_path: str, max_neon_pct: float = 1.5) -> Tuple[Dict[str, float], List[str]]:
    im = Image.open(png_path).convert("RGB")
    arr = np.asarray(im, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    cmax = arr.max(axis=2)
    cmin = arr.min(axis=2)
    delta = cmax - cmin
    sat = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0)
    val = cmax
    neon_mask = (sat > 0.72) & (val > 0.68)
    neon_pct = 100.0 * float(np.mean(neon_mask))

    gray = np.asarray(im.convert("L"), dtype=np.float32)
    non_white = gray < 248
    ink_ratio = 100.0 * float(np.mean(non_white))
    gray_std = float(np.std(gray[non_white])) if np.any(non_white) else 0.0

    border_ink = bool(
        np.any(gray[:2, :] < 235) or np.any(gray[-2:, :] < 235) or
        np.any(gray[:, :2] < 235) or np.any(gray[:, -2:] < 235)
    )

    metrics = {
        "width_px": float(w),
        "height_px": float(h),
        "neon_pct": round(neon_pct, 3),
        "ink_pct": round(ink_ratio, 2),
        "gray_contrast_std": round(gray_std, 2),
        "border_clip": float(1 if border_ink else 0),
    }
    failures: List[str] = []
    if w < 1000:
        failures.append(f"Low horizontal resolution ({w}px < 1000px for crisp print)")
    if neon_pct > max_neon_pct:
        failures.append(f"High-saturation neon pixel ratio {neon_pct:.2f}% exceeds {max_neon_pct:.2f}%")
    if ink_ratio < 1.5:
        failures.append(f"Nearly blank image (ink ratio {ink_ratio:.2f}%)")
    if np.any(non_white) and gray_std < 12.0:
        failures.append(f"Low grayscale contrast (non-white luminance std {gray_std:.2f} < 12.0)")
    if border_ink:
        failures.append("Ink touches outer 2px image edge (potential label clipping)")
    return metrics, failures


def render_svg_to_png(
    svg_path: str,
    out_png: str,
    print_cm: float = 15.8,
    dpi: int = 600,
    min_print_pt: float = 7.0,
) -> Tuple[Dict[str, object], List[str]]:
    from playwright.sync_api import sync_playwright

    svg_content = open(svg_path, encoding="utf-8").read()
    static_issues = audit_svg_static(svg_content)
    diag_metrics = audit_svg_diagnostics(svg_content)
    failures: List[str] = []
    for k, vals in static_issues.items():
        if vals:
            failures.append(f"{k}: {', '.join(vals[:4])}")

    root = ET.fromstring(svg_content)
    vb = root.attrib.get("viewBox", "")
    if vb:
        _, _, vw, vh = [float(x) for x in vb.split()]
    else:
        vw = float(re.sub(r"[^0-9.]", "", root.attrib.get("width", "1000")))
        vh = float(re.sub(r"[^0-9.]", "", root.attrib.get("height", "500")))

    target_px_w = max(1400, int(round((print_cm / 2.54) * dpi)))
    scale = target_px_w / max(vw, 1.0)
    dsf = min(4.0, max(2.0, scale))
    vp_w = int(round(target_px_w / dsf))
    vp_h = int(round((vh * scale) / dsf))

    html = (
        f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
        f'html,body{{margin:0;padding:0;background:#fff;overflow:hidden;}}'
        f'svg{{display:block;width:{vp_w}px;height:{vp_h}px;}}'
        f'</style></head><body>{svg_content}</body></html>'
    )

    exe = find_browser_exe()
    if not exe:
        raise RuntimeError("No Chromium/Edge executable found for Playwright SVG rendering.")

    is_mpl_svg = ("matplotlib" in svg_content[:1500].lower())
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe)
        page = browser.new_page(viewport={"width": vp_w, "height": vp_h}, device_scale_factor=dsf)
        page.set_content(html, wait_until="load")

        dom_audit = page.evaluate(
            """({printCm, vw, isMplSvg}) => {
                const svg = document.querySelector('svg');
                const sRect = svg.getBoundingClientRect();
                const texts = Array.from(svg.querySelectorAll('text')).filter(t => !t.closest('defs'));
                const boxes = [];
                const clipped = [];
                let minPrintPt = 999;
                const ptPerCssPx = ((printCm / 2.54) * 72.0) / Math.max(sRect.width, 1);
                for (const t of texts) {
                    const txt = (t.textContent || '').trim();
                    if (!txt) continue;
                    const r = t.getBoundingClientRect();
                    if (r.width <= 0 || r.height <= 0) continue;
                    const styleFs = parseFloat(getComputedStyle(t).fontSize || t.getAttribute('font-size') || '12');
                    const ctm = t.getScreenCTM ? t.getScreenCTM() : null;
                    const scaleY = ctm ? Math.hypot(ctm.c, ctm.d) : (sRect.width / Math.max(vw, 1));
                    const effPt = styleFs * scaleY * ptPerCssPx;
                    if (effPt > 0.5 && effPt < minPrintPt) minPrintPt = effPt;
                    const tol = 1.0;
                    if (r.left < sRect.left - tol || r.right > sRect.right + tol || r.top < sRect.top - tol || r.bottom > sRect.bottom + tol) {
                        clipped.push(txt);
                    }
                    const pGroup = t.closest('g');
                    const idGroup = t.closest('g[id]');
                    const axGroup = t.closest('g[id^="axes_"]');
                    const trAttr = (t.getAttribute('transform') || '') + ' ' + (pGroup ? (pGroup.getAttribute('transform') || '') : '');
                    const rotM = trAttr.match(/rotate\\s*\\(\\s*([-+]?\\d*\\.?\\d+)/i);
                    const rotDeg = rotM ? (Math.abs(parseFloat(rotM[1])) % 360) : 0;
                    const isRot = (rotDeg > 5 && rotDeg < 355);
                    const gid = idGroup ? (idGroup.getAttribute('id') || '') : '';
                    const axId = axGroup ? (axGroup.getAttribute('id') || '') : '';
                    const inTick = Boolean(t.closest('g[id*="tick"]'));
                    const inLegend = Boolean(t.closest('g[id^="legend_"]'));
                    const cleanTxt = txt.replace(/\\s+/g, ' ').trim();
                    boxes.push({txt: cleanTxt, role: t.getAttribute('data-role') || '', gid, axId, inTick, inLegend, isRot, l: r.left, r: r.right, t: r.top, b: r.bottom});
                }
                const overlaps = [];
                const lineHits = [];
                const zoneBorderHits = [];
                const barLabelHits = [];
                const spineHits = [];
                const axisIssues = [];
                const portCollisions = [];
                const circleRimHits = [];
                const shapeRimHits = [];
                if (!isMplSvg) {
                    for (let i = 0; i < boxes.length; i++) {
                        for (let j = i + 1; j < boxes.length; j++) {
                            const a = boxes[i], b = boxes[j];
                            const ox = Math.min(a.r, b.r) - Math.max(a.l, b.l);
                            const oy = Math.min(a.b, b.b) - Math.max(a.t, b.t);
                            if (ox > 2.5 && oy > 2.5) {
                                overlaps.push(`${a.txt} <-> ${b.txt}`);
                            }
                        }
                    }
                    const arrows = Array.from(svg.querySelectorAll('path[marker-end], line[marker-end]'));
                    const svgCtm = svg.getScreenCTM();
                    for (const ar of arrows) {
                        const aRole = ar.getAttribute('data-role') || '';
                        if (aRole === 'axis' || aRole === 'leader') continue;
                        const pr = ar.getBoundingClientRect();
                        const isHoriz = (pr.height <= 6 && pr.width >= 12);
                        const isVert = (pr.width <= 6 && pr.height >= 12);
                        if (isHoriz || isVert) {
                            for (const b of boxes) {
                                if (b.role === 'arrow-label') continue;
                                const hits = (pr.right > b.l + 3 && pr.left < b.r - 3 && pr.bottom > b.t + 3 && pr.top < b.b - 3);
                                if (hits) lineHits.push(b.txt);
                            }
                        } else if (ar.tagName.toLowerCase() === 'path' && ar.getTotalLength && svgCtm) {
                            // Sample curved Bezier/diagonal connector paths to catch arrows slicing through labels
                            const tlen = ar.getTotalLength();
                            const elCtm = ar.getScreenCTM ? ar.getScreenCTM() : svgCtm;
                            for (let k = 1; k <= 14; k++) {
                                const pt = ar.getPointAtLength((tlen * k) / 15.0);
                                const sx = pt.x * elCtm.a + pt.y * elCtm.c + elCtm.e;
                                const sy = pt.x * elCtm.b + pt.y * elCtm.d + elCtm.f;
                                for (const b of boxes) {
                                    if (sx > b.l + 3 && sx < b.r - 3 && sy > b.t + 3 && sy < b.b - 3) {
                                        lineHits.push(b.txt);
                                    }
                                }
                            }
                        }
                    }
                    // Opposing-arrow / enter-vs-exit identical-port collision check
                    const connEls = Array.from(svg.querySelectorAll('path[marker-end], path[marker-start], line[marker-end], line[marker-start]'))
                        .filter(el => !el.closest('defs') && el.getAttribute('data-role') !== 'axis' && el.getAttribute('data-role') !== 'leader');
                    const conns = [];
                    for (const el of connEls) {
                        const ctm = el.getScreenCTM ? el.getScreenCTM() : svgCtm;
                        if (!ctm) continue;
                        const toScr = (x, y) => [x * ctm.a + y * ctm.c + ctm.e, x * ctm.b + y * ctm.d + ctm.f];
                        let p0 = null, p1 = null, t0 = null, t1 = null;
                        if (el.tagName.toLowerCase() === 'line') {
                            const x1 = parseFloat(el.getAttribute('x1') || '0');
                            const y1 = parseFloat(el.getAttribute('y1') || '0');
                            const x2 = parseFloat(el.getAttribute('x2') || '0');
                            const y2 = parseFloat(el.getAttribute('y2') || '0');
                            p0 = toScr(x1, y1);
                            p1 = toScr(x2, y2);
                            const L = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
                            if (L < 4.0) continue;
                            t0 = [(p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L];
                            t1 = t0;
                        } else if (el.getTotalLength) {
                            const L = el.getTotalLength();
                            if (L < 4.0) continue;
                            const step = Math.min(3.0, L * 0.2);
                            const s0 = el.getPointAtLength(0);
                            const s0b = el.getPointAtLength(step);
                            const s1a = el.getPointAtLength(Math.max(0, L - step));
                            const s1 = el.getPointAtLength(L);
                            p0 = toScr(s0.x, s0.y);
                            const p0b = toScr(s0b.x, s0b.y);
                            const p1a = toScr(s1a.x, s1a.y);
                            p1 = toScr(s1.x, s1.y);
                            const l0 = Math.hypot(p0b[0] - p0[0], p0b[1] - p0[1]) || 1.0;
                            const l1 = Math.hypot(p1[0] - p1a[0], p1[1] - p1a[1]) || 1.0;
                            t0 = [(p0b[0] - p0[0]) / l0, (p0b[1] - p0[1]) / l0];
                            t1 = [(p1[0] - p1a[0]) / l1, (p1[1] - p1a[1]) / l1];
                        } else {
                            continue;
                        }
                        conns.push({
                            p0, p1, t0, t1,
                            hasStart: Boolean(el.getAttribute('marker-start')),
                            hasEnd: Boolean(el.getAttribute('marker-end')),
                        });
                    }
                    for (let i = 0; i < conns.length; i++) {
                        for (let j = i + 1; j < conns.length; j++) {
                            const a = conns[i], b = conns[j];
                            const dAEBS = Math.hypot(a.p1[0] - b.p0[0], a.p1[1] - b.p0[1]);
                            if (dAEBS <= 4.0) {
                                const dot = a.t1[0] * b.t0[0] + a.t1[1] * b.t0[1];
                                if (dot < -0.5 || dot <= 0.35) {
                                    portCollisions.push(`opposing_port_collision(${Math.round(a.p1[0])},${Math.round(a.p1[1])})`);
                                }
                            }
                            const dBEAS = Math.hypot(b.p1[0] - a.p0[0], b.p1[1] - a.p0[1]);
                            if (dBEAS <= 4.0) {
                                const dot = b.t1[0] * a.t0[0] + b.t1[1] * a.t0[1];
                                if (dot < -0.5 || dot <= 0.35) {
                                    portCollisions.push(`opposing_port_collision(${Math.round(b.p1[0])},${Math.round(b.p1[1])})`);
                                }
                            }
                            if ((a.hasStart || b.hasStart) && Math.hypot(a.p0[0] - b.p0[0], a.p0[1] - b.p0[1]) <= 4.0) {
                                const dot = a.t0[0] * b.t0[0] + a.t0[1] * b.t0[1];
                                if (dot < -0.5) {
                                    portCollisions.push(`opposing_port_collision(${Math.round(a.p0[0])},${Math.round(a.p0[1])})`);
                                }
                            }
                        }
                    }
                    // Circular-node tight rim clearance check
                    const circles = Array.from(svg.querySelectorAll('circle'))
                        .filter(c => !c.closest('defs') && c.getAttribute('data-role') !== 'graphic');
                    for (const c of circles) {
                        const rAttr = parseFloat(c.getAttribute('r') || '0');
                        if (rAttr < 18.0) continue;
                        const st = getComputedStyle(c);
                        if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity || '1') <= 0.05) continue;
                        const cr = c.getBoundingClientRect();
                        const rad = cr.width / 2.0;
                        if (rad < 12.0) continue;
                        const ccx = (cr.left + cr.right) / 2.0;
                        const ccy = (cr.top + cr.bottom) / 2.0;
                        for (const tb of boxes) {
                            const tcx = (tb.l + tb.r) / 2.0;
                            const tcy = (tb.t + tb.b) / 2.0;
                            if (Math.hypot(tcx - ccx, tcy - ccy) >= rad * 0.75) continue;
                            const vIn = Math.min(2.5, (tb.b - tb.t) * 0.22);
                            const cornerDist = Math.max(
                                Math.hypot(tb.l - ccx, (tb.t + vIn) - ccy),
                                Math.hypot(tb.r - ccx, (tb.t + vIn) - ccy),
                                Math.hypot(tb.l - ccx, (tb.b - vIn) - ccy),
                                Math.hypot(tb.r - ccx, (tb.b - vIn) - ccy),
                            );
                            if (tb.l < cr.left + 2.5 || tb.r > cr.right - 2.5 || cornerDist > rad - 0.5) {
                                circleRimHits.push(`circle_rim_clip(${tb.txt.slice(0, 20)})`);
                            }
                        }
                    }
                    // Ellipse text containment check (excludes cylinder top caps & decorative graphics)
                    const ellipses = Array.from(svg.querySelectorAll('ellipse'))
                        .filter(el => !el.closest('defs') && !el.closest('[data-role="graphic"]') && !el.closest('g[data-kind="cylinder"]'));
                    for (const el of ellipses) {
                        const rxAttr = parseFloat(el.getAttribute('rx') || '0');
                        const ryAttr = parseFloat(el.getAttribute('ry') || '0');
                        if (rxAttr < 18.0 || ryAttr < 12.0) continue;
                        const st = getComputedStyle(el);
                        if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity || '1') <= 0.05) continue;
                        const er = el.getBoundingClientRect();
                        const erx = er.width / 2.0, ery = er.height / 2.0;
                        if (erx < 12.0 || ery < 8.0) continue;
                        const ecx = (er.left + er.right) / 2.0, ecy = (er.top + er.bottom) / 2.0;
                        for (const tb of boxes) {
                            if (tb.role === 'zone' || tb.role === 'arrow-label' || tb.role === 'callout') continue;
                            const tcx = (tb.l + tb.r) / 2.0, tcy = (tb.t + tb.b) / 2.0;
                            const centerNorm = Math.pow((tcx - ecx) / erx, 2) + Math.pow((tcy - ecy) / ery, 2);
                            if (centerNorm >= 0.64) continue;
                            const vIn = Math.min(2.5, (tb.b - tb.t) * 0.22);
                            const corners = [
                                [tb.l + 1.0, tb.t + vIn], [tb.r - 1.0, tb.t + vIn],
                                [tb.l + 1.0, tb.b - vIn], [tb.r - 1.0, tb.b - vIn],
                            ];
                            const maxNorm = Math.max(...corners.map(([x, y]) => Math.pow((x - ecx) / erx, 2) + Math.pow((y - ecy) / ery, 2)));
                            if (maxNorm > 1.0) {
                                shapeRimHits.push(`ellipse_rim_clip(${tb.txt.slice(0, 20)})`);
                            }
                        }
                    }
                    // Diamond & hexagon slanted-edge text containment check
                    const ptInPoly = (px, py, poly) => {
                        let inside = false;
                        for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
                            const xi = poly[i][0], yi = poly[i][1];
                            const xj = poly[j][0], yj = poly[j][1];
                            if (((yi > py) !== (yj > py)) && (px < (xj - xi) * (py - yi) / ((yj - yi) || 1e-12) + xi)) {
                                inside = !inside;
                            }
                        }
                        return inside;
                    };
                    const polyEls = Array.from(svg.querySelectorAll('g[data-kind="diamond"] polygon, g[data-kind="hexagon"] polygon'))
                        .filter(el => !el.closest('defs') && !el.closest('[data-role="graphic"]'));
                    for (const pl of polyEls) {
                        const st = getComputedStyle(pl);
                        if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity || '1') <= 0.05) continue;
                        const ctm = pl.getScreenCTM ? pl.getScreenCTM() : svgCtm;
                        if (!ctm) continue;
                        const nums = (pl.getAttribute('points') || '').match(/[-+]?\\d*\\.?\\d+/g);
                        if (!nums || nums.length < 6) continue;
                        const polyPts = [];
                        for (let k = 0; k < nums.length - 1; k += 2) {
                            const ux = parseFloat(nums[k]), uy = parseFloat(nums[k + 1]);
                            polyPts.push([ux * ctm.a + uy * ctm.c + ctm.e, ux * ctm.b + uy * ctm.d + ctm.f]);
                        }
                        const kindTag = pl.closest('g[data-kind]') ? pl.closest('g[data-kind]').getAttribute('data-kind') : 'polygon';
                        for (const tb of boxes) {
                            if (tb.role === 'zone' || tb.role === 'arrow-label' || tb.role === 'callout') continue;
                            const tcx = (tb.l + tb.r) / 2.0, tcy = (tb.t + tb.b) / 2.0;
                            if (!ptInPoly(tcx, tcy, polyPts)) continue;
                            const vIn = Math.min(2.5, (tb.b - tb.t) * 0.22);
                            const corners = [
                                [tb.l + 1.0, tb.t + vIn], [tb.r - 1.0, tb.t + vIn],
                                [tb.l + 1.0, tb.b - vIn], [tb.r - 1.0, tb.b - vIn],
                            ];
                            if (corners.some(([x, y]) => !ptInPoly(x, y, polyPts))) {
                                shapeRimHits.push(`${kindTag}_rim_clip(${tb.txt.slice(0, 20)})`);
                            }
                        }
                    }
                    // Check non-zone-title labels straddling vertical zone frame borders
                    const zones = Array.from(svg.querySelectorAll('g[data-kind="zone"] > rect:not([data-role="graphic"])'));
                    for (const zrEl of zones) {
                        const sw = parseFloat(zrEl.getAttribute('stroke-width') || '0');
                        if (sw <= 0 || zrEl.getAttribute('stroke') === 'none') continue;
                        const zr = zrEl.getBoundingClientRect();
                        for (const b of boxes) {
                            if (b.role === 'zone') continue;
                            if (b.b <= zr.top + 4 || b.t >= zr.bottom - 4) continue;
                            const crossesLeft = (b.l < zr.left - 4 && b.r > zr.left + 4);
                            const crossesRight = (b.l < zr.right - 4 && b.r > zr.right + 4);
                            if (crossesLeft || crossesRight) {
                                zoneBorderHits.push(b.txt);
                            }
                        }
                    }
                } else {
                    // Check horizontal callout/bar/scatter/legend/title overlaps AND cross-axes rotated overlaps
                    for (let i = 0; i < boxes.length; i++) {
                        for (let j = i + 1; j < boxes.length; j++) {
                            const a = boxes[i], b = boxes[j];
                            if (a.gid && b.gid && a.gid === b.gid) continue;
                            if (a.inLegend && b.inLegend) continue;
                            const ox = Math.min(a.r, b.r) - Math.max(a.l, b.l);
                            const oy = Math.min(a.b, b.b) - Math.max(a.t, b.t);
                            if (a.isRot && b.isRot) {
                                if (a.inTick || b.inTick) continue;
                                if (a.axId && b.axId && a.axId === b.axId) continue;
                                if (ox > 2.5 && oy > 4.0) {
                                    overlaps.push(`${a.txt.slice(0, 26)} <-> ${b.txt.slice(0, 26)}`);
                                }
                                continue;
                            }
                            if (a.isRot || b.isRot) {
                                const rotBox = a.isRot ? a : b;
                                const othBox = a.isRot ? b : a;
                                if (!rotBox.inTick && othBox.inTick && ox > 4.5 && oy > 4.5) {
                                    overlaps.push(`${rotBox.txt.slice(0, 26)} <-> ${othBox.txt.slice(0, 26)}`);
                                }
                                continue;
                            }
                            if (a.inTick || b.inTick) continue;
                            // Tight check for same-axes non-tick, non-legend labels including >=2-char bar/scatter values
                            if (!a.inLegend && !b.inLegend && a.axId && a.axId === b.axId && a.txt.length >= 2 && b.txt.length >= 2) {
                                const vIn = Math.min(2.0, Math.min(a.b - a.t, b.b - b.t) * 0.14);
                                const oyInk = Math.min(a.b - vIn, b.b - vIn) - Math.max(a.t + vIn, b.t + vIn);
                                if (ox > 2.5 && oyInk > 2.5) {
                                    overlaps.push(`${a.txt.slice(0, 26)} <-> ${b.txt.slice(0, 26)}`);
                                }
                                continue;
                            }
                            if (a.txt.length < 2 && b.txt.length < 2) continue;
                            if (ox > 5.0 && oy > 5.0) {
                                overlaps.push(`${a.txt.slice(0, 26)} <-> ${b.txt.slice(0, 26)}`);
                            }
                        }
                    }

                    // Helper: Liang-Barsky segment-vs-rectangle intersection length
                    const svgCtm = svg.getScreenCTM();
                    const segIntersectsRect = (x0, y0, x1, y1, rl, rr, rt, rb) => {
                        if (rr <= rl || rb <= rt) return 0.0;
                        let t0 = 0.0, t1 = 1.0;
                        const dx = x1 - x0, dy = y1 - y0;
                        const checks = [
                            [-dx, x0 - rl], [dx, rr - x0],
                            [-dy, y0 - rt], [dy, rb - y0],
                        ];
                        for (const [p, q] of checks) {
                            if (Math.abs(p) < 1e-9) {
                                if (q < 0) return 0.0;
                            } else {
                                const r = q / p;
                                if (p < 0) {
                                    if (r > t1) return 0.0;
                                    if (r > t0) t0 = r;
                                } else {
                                    if (r < t0) return 0.0;
                                    if (r < t1) t1 = r;
                                }
                            }
                        }
                        if (t1 <= t0) return 0.0;
                        return Math.hypot((t1 - t0) * dx, (t1 - t0) * dy);
                    };

                    // Helper: distinguish true bar/boxplot rectangles from map polygons or curved arrows
                    const isAxisAlignedRectPath = (dStr) => {
                        if (!dStr || /[QqCcAaSsTt]/.test(dStr) || !/[Zz]\\s*$/.test(dStr.trim())) return false;
                        const nums = dStr.match(/[-+]?\\d*\\.?\\d+(?:[eE][-+]?\\d+)?/g);
                        if (!nums || nums.length < 8 || nums.length > 12 || nums.length % 2 !== 0) return false;
                        const pts = [];
                        for (let i = 0; i < nums.length; i += 2) {
                            pts.push([parseFloat(nums[i]), parseFloat(nums[i + 1])]);
                        }
                        for (let i = 0; i < pts.length; i++) {
                            const pa = pts[i], pb = pts[(i + 1) % pts.length];
                            if (Math.abs(pa[0] - pb[0]) > 0.5 && Math.abs(pa[1] - pb[1]) > 0.5) return false;
                        }
                        return true;
                    };

                    const pctIncRe = /\\(%\\)|\\b(?:percent|percentage|share|rate|coverage|retention|proportion|unlocked)\\b/i;
                    const pctExcRe = /\\b(?:change|gain|growth|increase|reduction|improvement|ratio|index|relative|elasticity|multiplier|diff|delta|sroi|roi)\\b/i;

                    const axGroups = Array.from(svg.querySelectorAll('g[id^="axes_"]'));
                    for (const axGroup of axGroups) {
                        const axId = axGroup.getAttribute('id') || '';
                        const bgPatch = axGroup.querySelector('g[id^="patch_"]');
                        const ar = bgPatch ? bgPatch.getBoundingClientRect() : axGroup.getBoundingClientRect();
                        if (ar.width < 30 || ar.height < 30) continue;

                        // 0. Bounded percentage y-axis exceeding 100% check
                        const yAxisLabels = boxes.filter(b => b.axId === axId && b.isRot && ((b.l + b.r) / 2.0 < ar.left + 8.0));
                        let pctLabelTxt = yAxisLabels.map(b => b.txt).join(' ').trim();
                        if (!pctLabelTxt) {
                            const titleBoxes = boxes.filter(b => b.axId === axId && !b.inTick && !b.inLegend && !b.isRot && b.b <= ar.top + 6.0);
                            pctLabelTxt = titleBoxes.map(b => b.txt).join(' ').trim();
                        }
                        if (pctLabelTxt && pctIncRe.test(pctLabelTxt) && !pctExcRe.test(pctLabelTxt)) {
                            const yTickVals = boxes
                                .filter(b => b.axId === axId && b.inTick && ((b.l + b.r) / 2.0 < ar.left + 8.0))
                                .map(b => parseFloat(b.txt.replace(/[,%\\s]/g, '').replace(/\\u2212/g, '-')))
                                .filter(v => Number.isFinite(v));
                            if (yTickVals.length >= 2) {
                                const minTick = Math.min(...yTickVals);
                                const maxTick = Math.max(...yTickVals);
                                if (minTick >= 0 && maxTick > 105 && maxTick <= 200) {
                                    axisIssues.push(`pct_axis_exceeds_100(${axId}: tick=${maxTick})`);
                                }
                            }
                        }

                        const dataPaths = Array.from(axGroup.querySelectorAll('g[id^="line2d_"] path')).filter(p => {
                            if (p.closest('defs') || p.closest('g[id^="legend_"]') || p.closest('g[id*="tick"]')) return false;
                            if (!p.getTotalLength || p.getTotalLength() < 18) return false;
                            const st = getComputedStyle(p);
                            if (st.stroke === 'none') return false;
                            const sw = parseFloat(st.strokeWidth || '1');
                            const op = parseFloat(st.strokeOpacity || '1') * parseFloat(st.opacity || '1');
                            return sw >= 0.8 && op >= 0.35;
                        });

                        // Identify filled rectangular bar/box patches AND visible spines in this axes
                        const barPatches = [];
                        const spines = {left: null, right: null, top: null, bottom: null};
                        for (const pg of axGroup.querySelectorAll('g[id^="patch_"]')) {
                            if (pg.closest('g[id^="legend_"]') || pg.closest('g[id^="text_"]') || pg.closest('g[id*="tick"]')) continue;
                            const path = pg.querySelector('path');
                            if (!path) continue;
                            const pr = pg.getBoundingClientRect();
                            const st = getComputedStyle(path);
                            const fill = (st.fill || 'none').trim().toLowerCase();
                            const stroke = (st.stroke || 'none').trim().toLowerCase();
                            const fop = parseFloat(st.fillOpacity || '1') * parseFloat(st.opacity || '1');

                            if (fill === 'none' && stroke !== 'none') {
                                if (pr.width <= 2.5 && pr.height >= ar.height * 0.85) {
                                    if (Math.abs(pr.left - ar.left) <= 3.0) spines.left = pr.left;
                                    if (Math.abs(pr.right - ar.right) <= 3.0) spines.right = pr.right;
                                }
                                if (pr.height <= 2.5 && pr.width >= ar.width * 0.85) {
                                    if (Math.abs(pr.top - ar.top) <= 3.0) spines.top = pr.top;
                                    if (Math.abs(pr.bottom - ar.bottom) <= 3.0) spines.bottom = pr.bottom;
                                }
                                continue;
                            }
                            if (fill === 'none' || fill === 'transparent' || fill === 'rgba(0, 0, 0, 0)') continue;
                            if (fill === 'rgb(255, 255, 255)' && stroke === 'none') continue;
                            if (fop < 0.40) continue;
                            if (pr.width < 2.0 || pr.height < 2.0) continue;
                            if (pr.width >= ar.width * 0.85 && pr.height >= ar.height * 0.85) continue;
                            if (pr.width >= ar.width * 0.98 || pr.height >= ar.height * 0.98) continue;
                            if (isAxisAlignedRectPath(path.getAttribute('d') || '')) {
                                barPatches.push({id: pg.getAttribute('id') || '', l: pr.left, r: pr.right, t: pr.top, b: pr.bottom, w: pr.width, h: pr.height});
                            }
                        }

                        // Collect visible scatter markers (PathCollection) inside this axes
                        const scatterPts = [];
                        for (const el of axGroup.querySelectorAll('g[id^="PathCollection_"] use, g[id^="PathCollection_"] path')) {
                            if (el.closest('defs') || el.closest('g[id^="legend_"]')) continue;
                            const sr = el.getBoundingClientRect();
                            if (sr.width <= 0 || sr.height <= 0) continue;
                            if (sr.width > ar.width * 0.25 || sr.height > ar.height * 0.25) continue;
                            const scx = (sr.left + sr.right) / 2.0, scy = (sr.top + sr.bottom) / 2.0;
                            if (scx >= ar.left && scx <= ar.right && scy >= ar.top && scy <= ar.bottom) {
                                scatterPts.push({cx: scx, cy: scy});
                            }
                        }

                        // 1. Legend-over-data occlusion (curves, bars/boxes, scatter markers) clipped to axes box
                        const legends = Array.from(axGroup.querySelectorAll('g[id^="legend_"]'));
                        for (const lg of legends) {
                            const lrect = lg.getBoundingClientRect();
                            if (lrect.width < 20 || lrect.height < 14) continue;
                            const lid = lg.getAttribute('id') || 'legend';
                            const pad = 2.0;
                            const ll = Math.max(lrect.left + pad, ar.left);
                            const lrr = Math.min(lrect.right - pad, ar.right);
                            const lt = Math.max(lrect.top + pad, ar.top);
                            const lb = Math.min(lrect.bottom - pad, ar.bottom);
                            if (lrr <= ll || lb <= lt) continue;

                            // 1a. Legend vs plotted curves (Liang-Barsky + 64 samples)
                            for (const dp of dataPaths) {
                                const dpr = dp.getBoundingClientRect();
                                if (dpr.right < ll || dpr.left > lrr || dpr.bottom < lt || dpr.top > lb) continue;
                                const tlen = dp.getTotalLength();
                                const elCtm = dp.getScreenCTM ? dp.getScreenCTM() : svgCtm;
                                let hitLen = 0.0;
                                let insideHits = 0;
                                let prev = null;
                                const samples = 64;
                                for (let k = 0; k <= samples; k++) {
                                    const pt = dp.getPointAtLength((tlen * k) / samples);
                                    const sx = pt.x * elCtm.a + pt.y * elCtm.c + elCtm.e;
                                    const sy = pt.x * elCtm.b + pt.y * elCtm.d + elCtm.f;
                                    if (sx > ll && sx < lrr && sy > lt && sy < lb) {
                                        insideHits++;
                                    }
                                    if (prev !== null) {
                                        hitLen += segIntersectsRect(prev[0], prev[1], sx, sy, ll, lrr, lt, lb);
                                    }
                                    prev = [sx, sy];
                                }
                                if (hitLen >= 3.0 || insideHits >= 1) {
                                    lineHits.push(`legend_occludes_curve(${lid})`);
                                    break;
                                }
                            }

                            // 1b. Legend vs filled bar/box patches
                            for (const bp of barPatches) {
                                const ox = Math.min(lrr, bp.r) - Math.max(ll, bp.l);
                                const oy = Math.min(lb, bp.b) - Math.max(lt, bp.t);
                                if (ox > 2.0 && oy > 2.0) {
                                    lineHits.push(`legend_occludes_bar(${lid})`);
                                    break;
                                }
                            }

                            // 1c. Legend vs scatter markers
                            for (const sp of scatterPts) {
                                if (sp.cx > ll && sp.cx < lrr && sp.cy > lt && sp.cy < lb) {
                                    lineHits.push(`legend_occludes_scatter(${lid})`);
                                    break;
                                }
                            }
                        }

                        // 2. Inner ax.text() checks: bar-label collisions, curve/reference-line slicing, spine & tick collisions
                        const innerTexts = boxes.filter(b => {
                            if (b.axId !== axId) return false;
                            if (b.inTick || b.inLegend || b.isRot) return false;
                            if (b.txt.length < 2) return false;
                            const cx = (b.l + b.r) / 2.0, cy = (b.t + b.b) / 2.0;
                            return (cx > ar.left - 8 && cx < ar.right + 8 && cy > ar.top - 4 && cy < ar.bottom + 4);
                        });
                        const axTicks = boxes.filter(b => b.axId === axId && b.inTick);

                        for (const tb of innerTexts) {
                            const cx = (tb.l + tb.r) / 2.0, cy = (tb.t + tb.b) / 2.0;
                            const vIn = Math.min(2.5, (tb.b - tb.t) * 0.16);

                            // 2a. Bar-value label grazing neighboring bar OR overflowing own narrow bar
                            for (const bp of barPatches) {
                                const centeredInBar = (cx >= bp.l && cx <= bp.r && cy >= bp.t && cy <= bp.b);
                                const oy = Math.min(tb.b - vIn, bp.b) - Math.max(tb.t + vIn, bp.t);
                                if (oy <= 0) continue;
                                const oxRaw = Math.min(tb.r, bp.r) - Math.max(tb.l, bp.l);
                                if (centeredInBar) {
                                    if (oxRaw > 0 && (tb.l < bp.l - 2.5 || tb.r > bp.r + 2.5)) {
                                        barLabelHits.push(`bar_label_overflows_bar(${tb.txt.slice(0, 20)})`);
                                        break;
                                    }
                                    continue;
                                }
                                const sitsBesideBar = (oy > 2.0 && (tb.b - vIn > bp.t + 2.0));
                                const oxAdj = sitsBesideBar ? (Math.min(tb.r + 1.5, bp.r) - Math.max(tb.l - 1.5, bp.l)) : oxRaw;
                                if ((oxRaw > 1.5 && oy > 1.5) || (sitsBesideBar && oxAdj > 1.5)) {
                                    barLabelHits.push(`bar_label_hits_bar(${tb.txt.slice(0, 20)})`);
                                    break;
                                }
                            }

                            // 2b. Inner text sliced by plotted line2d_ data/reference curves
                            const rl = Math.max(tb.l + 2.0, ar.left);
                            const rr = Math.min(tb.r - 2.0, ar.right);
                            const rt = Math.max(tb.t + 2.0, ar.top);
                            const rb = Math.min(tb.b - 2.0, ar.bottom);
                            if (rr > rl && rb > rt) {
                                for (const dp of dataPaths) {
                                    const dpr = dp.getBoundingClientRect();
                                    if (dpr.right < rl || dpr.left > rr || dpr.bottom < rt || dpr.top > rb) continue;
                                    const tlen = dp.getTotalLength();
                                    const elCtm = dp.getScreenCTM ? dp.getScreenCTM() : svgCtm;
                                    const samples = 64;
                                    let hitLen = 0.0;
                                    let prev = null;
                                    for (let k = 0; k <= samples; k++) {
                                        const pt = dp.getPointAtLength((tlen * k) / samples);
                                        const sx = pt.x * elCtm.a + pt.y * elCtm.c + elCtm.e;
                                        const sy = pt.x * elCtm.b + pt.y * elCtm.d + elCtm.f;
                                        if (prev !== null) {
                                            hitLen += segIntersectsRect(prev[0], prev[1], sx, sy, rl, rr, rt, rb);
                                        }
                                        prev = [sx, sy];
                                    }
                                    if (hitLen >= 4.0) {
                                        lineHits.push(`callout_over_curve(${tb.txt.slice(0, 26)})`);
                                        break;
                                    }
                                }
                            }

                            // 2c. Inner text crossing or straddling visible axes spines
                            if (tb.b - vIn > ar.top + 1.5 && tb.t + vIn < ar.bottom - 1.5) {
                                if (spines.left !== null && tb.l < spines.left + 1.5 && tb.r > spines.left - 1.5) {
                                    spineHits.push(`text_hits_spine(${tb.txt.slice(0, 22)})`);
                                } else if (spines.right !== null && tb.l < spines.right + 1.5 && tb.r > spines.right - 1.5) {
                                    spineHits.push(`text_hits_spine(${tb.txt.slice(0, 22)})`);
                                }
                            }
                            if (tb.r > ar.left + 1.5 && tb.l < ar.right - 1.5) {
                                if (spines.top !== null && tb.t + vIn < spines.top + 1.5 && tb.b - vIn > spines.top - 1.5) {
                                    spineHits.push(`text_hits_spine(${tb.txt.slice(0, 22)})`);
                                } else if (spines.bottom !== null && tb.t + vIn < spines.bottom + 1.5 && tb.b - vIn > spines.bottom - 1.5) {
                                    spineHits.push(`text_hits_spine(${tb.txt.slice(0, 22)})`);
                                }
                            }

                            // 2d. Inner text colliding with tick labels
                            for (const tk of axTicks) {
                                const ox = Math.min(tb.r, tk.r) - Math.max(tb.l, tk.l);
                                const oy = Math.min(tb.b - vIn, tk.b - 1.5) - Math.max(tb.t + vIn, tk.t + 1.5);
                                if (ox > 2.5 && oy > 2.5) {
                                    overlaps.push(`text_hits_tick(${tb.txt.slice(0, 18)} <-> ${tk.txt.slice(0, 12)})`);
                                    break;
                                }
                            }
                        }
                        // 2e. Plot-anchored non-tick/non-legend text overflowing left/right axes boundaries (including severe overflow)
                        for (const tb of boxes) {
                            if (tb.axId !== axId || tb.inTick || tb.inLegend || tb.isRot || tb.txt.length < 2) continue;
                            const cy = (tb.t + tb.b) / 2.0;
                            if (cy >= ar.top + 2.0 && cy <= ar.bottom - 2.0 && tb.l < ar.right - 2.0 && tb.r > ar.left + 2.0) {
                                if (tb.r > ar.right + 4.5 || tb.l < ar.left - 4.5) {
                                    axisIssues.push(`text_overflows_axes(${tb.txt.slice(0, 24)})`);
                                }
                            }
                        }
                    }
                }
                return {
                    textCount: boxes.length,
                    clipped,
                    overlaps: [...new Set(overlaps)],
                    lineHits: [...new Set(lineHits)],
                    zoneBorderHits: [...new Set(zoneBorderHits)],
                    barLabelHits: [...new Set(barLabelHits)],
                    spineHits: [...new Set(spineHits)],
                    axisIssues: [...new Set(axisIssues)],
                    portCollisions: [...new Set(portCollisions)],
                    circleRimHits: [...new Set(circleRimHits)],
                    shapeRimHits: [...new Set(shapeRimHits)],
                    minPrintPt: minPrintPt < 999 ? minPrintPt : 0,
                };
            }""",
            {"printCm": print_cm, "vw": vw, "isMplSvg": is_mpl_svg},
        )
        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        page.screenshot(path=out_png, type="png")
        browser.close()

    if dom_audit["clipped"]:
        failures.append(f"Clipped SVG text: {dom_audit['clipped'][:4]}")
    if dom_audit["overlaps"]:
        failures.append(f"Overlapping SVG text: {dom_audit['overlaps'][:4]}")
    if dom_audit["lineHits"]:
        failures.append(f"Connector line crosses text: {dom_audit['lineHits'][:4]}")
    if dom_audit.get("zoneBorderHits"):
        failures.append(f"Label crosses zone border: {dom_audit['zoneBorderHits'][:4]}")
    if dom_audit.get("barLabelHits"):
        failures.append(f"Bar label collision/bleeding: {dom_audit['barLabelHits'][:4]}")
    if dom_audit.get("spineHits"):
        failures.append(f"Text hits axes spine: {dom_audit['spineHits'][:4]}")
    if dom_audit.get("axisIssues"):
        failures.append(f"Axes scale/bounds issue: {dom_audit['axisIssues'][:4]}")
    if dom_audit.get("portCollisions"):
        failures.append(f"Opposing port collision: {dom_audit['portCollisions'][:4]}")
    if dom_audit.get("circleRimHits"):
        failures.append(f"Circle rim text clip: {dom_audit['circleRimHits'][:4]}")
    if dom_audit.get("shapeRimHits"):
        failures.append(f"Shape rim text clip: {dom_audit['shapeRimHits'][:4]}")
    if dom_audit["textCount"] > 0 and dom_audit["minPrintPt"] < min_print_pt:
        failures.append(f"Minimum printed font {dom_audit['minPrintPt']:.2f}pt < {min_print_pt:.1f}pt at {print_cm}cm")

    im = Image.open(out_png)
    im.save(out_png, dpi=(dpi, dpi))
    px_metrics, px_fails = audit_png_image(out_png)
    failures.extend(px_fails)
    report = {**dom_audit, **px_metrics, **diag_metrics}
    return report, failures


def main() -> int:
    ap = argparse.ArgumentParser(description="Render & audit MCM/ICM SVG or PNG figures at 600 DPI.")
    ap.add_argument("input_path", help="Input .svg or .png file")
    ap.add_argument("output_png", help="Output 600-DPI color PNG file")
    ap.add_argument("--print-cm", type=float, default=15.8, help="Target LaTeX print width in cm")
    ap.add_argument("--gray-out", type=str, default=None, help="Output grayscale PNG path")
    ap.add_argument("--min-print-pt", type=float, default=7.0, help="Minimum printed font size in pt")
    ap.add_argument("--max-neon-pct", type=float, default=1.5, help="Maximum neon pixel percentage")
    args = ap.parse_args()

    ext = os.path.splitext(args.input_path)[1].lower()
    if ext == ".svg":
        report, failures = render_svg_to_png(args.input_path, args.output_png, args.print_cm, 600, args.min_print_pt)
    else:
        if os.path.abspath(args.input_path) != os.path.abspath(args.output_png):
            os.makedirs(os.path.dirname(os.path.abspath(args.output_png)), exist_ok=True)
            Image.open(args.input_path).save(args.output_png, dpi=(600, 600))
        report, failures = audit_png_image(args.output_png, args.max_neon_pct)

    gray_out = args.gray_out or (os.path.splitext(args.output_png)[0] + "_gray.png")
    os.makedirs(os.path.dirname(os.path.abspath(gray_out)), exist_ok=True)
    Image.open(args.output_png).convert("L").save(gray_out, dpi=(600, 600))

    print(f"[AUDIT] {os.path.basename(args.input_path)} -> {report}")
    for note in report.get("diagnostic_warnings", []) or []:
        print(f"  [NOTE] {note}")
    if failures:
        for f in failures:
            print(f"  [FAIL] {f}")
        return 1
    print("  [PASS] All visual restraint, geometry, and typography gates satisfied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
