"""Export an MCMDiagramCanvas into cleanly separated final/ and editable/ directories.

Directory structure:
  <out_dir>/
    final/
      <stem>.png            - 600-DPI color PNG (audited via render_and_audit_figure.py)
      <stem>_gray.png       - 600-DPI B&W print verification PNG
    editable/
      <stem>.pptx           - Native editable PowerPoint/WPS 2-slide workbench
                              (Slide 1: assembled editable diagram; Slide 2: detachable parts & 5-tier arrows)
      <stem>.drawio         - Native Draw.io XML with bound auto-following arrows
      <stem>.svg            - Component-grouped SVG (shape + text bound in one <g>)
"""

import os
from html import escape
from typing import Dict, List, Optional, Tuple

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from mcm_svg_kit import ARROW_TIERS, MCMDiagramCanvas
from render_and_audit_figure import render_svg_to_png

SLIDE_W = 13.333
SLIDE_H = 7.5


def _rgb(hex_c: str) -> RGBColor:
    c = (hex_c or "#1D3557").strip().lstrip("#")
    if len(c) != 6:
        return RGBColor(0x1D, 0x35, 0x57)
    return RGBColor(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def _unicode_math_text(s: str) -> str:
    """Convert raw ASCII math operators and numeric/alphabetic sub/superscripts cleanly to Unicode for PPTX/Draw.io."""
    import re
    out = s.replace("<=", "≤").replace(">=", "≥").replace("!=", "≠").replace("->", "→").replace("+-", "±")
    sub_map = str.maketrans(
        "0123456789aehijklmnoprstuvx",
        "₀₁₂₃₄₅₆₇₈₉ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ",
    )
    sup_map = str.maketrans("0123456789+-*", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻*")

    def _fmt_sub(m) -> str:
        base, sub = m.group(1), m.group(2)
        if all(ch in "0123456789aehijklmnoprstuvx" for ch in sub):
            return base + sub.translate(sub_map)
        # Compact superscript-free fallback for uppercase/unmapped subscripts (e.g. β_LA -> β(LA))
        return f"{base}({sub})"

    out = re.sub(r"([A-Za-z\u0370-\u03FF])_([A-Za-z0-9]{1,4})(?![A-Za-z0-9])", _fmt_sub, out)
    out = re.sub(r"([A-Za-z\u0370-\u03FF\u2080-\u209C\)])\^([0-9+-]+|\*)(?![A-Za-z0-9])", lambda m: m.group(1) + m.group(2).translate(sup_map), out)
    return out


def _shade_hex(hex_c: str, factor: float = 0.88) -> str:
    """Return a slightly darker or lighter flat-matte shade of a hex color."""
    c = (hex_c or "#DCE6F2").strip().lstrip("#")
    if len(c) != 6:
        return "#CBD5E1"
    r = max(0, min(255, int(round(int(c[0:2], 16) * factor))))
    g = max(0, min(255, int(round(int(c[2:4], 16) * factor))))
    b = max(0, min(255, int(round(int(c[4:6], 16) * factor))))
    return f"#{r:02X}{g:02X}{b:02X}"


def _build_pptx_freeform(s1, pts_in: List[Tuple[float, float]], fill_hex: Optional[str], stroke_hex: Optional[str],
                         stroke_pt: float = 1.0, dashed: bool = False):
    """Build a closed native PowerPoint freeform polygon from slide-inch coordinates."""
    fb = s1.shapes.build_freeform(Inches(pts_in[0][0]), Inches(pts_in[0][1]))
    fb.add_line_segments([(Inches(px), Inches(py)) for px, py in pts_in[1:]], close=True)
    shp = fb.convert_to_shape()
    shp.shadow.inherit = False
    if fill_hex and fill_hex != "none":
        shp.fill.solid()
        shp.fill.fore_color.rgb = _rgb(fill_hex)
    else:
        shp.fill.background()
    if stroke_hex and stroke_hex != "none" and stroke_pt > 0.0:
        shp.line.color.rgb = _rgb(stroke_hex)
        shp.line.width = Pt(max(0.6, stroke_pt))
        if dashed:
            shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    else:
        shp.line.fill.background()
    return shp


def _export_pptx(canvas: MCMDiagramCanvas, pptx_path: str, title: str = "") -> None:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    # Slide 1: Assembled Editable Diagram
    s1 = prs.slides.add_slide(blank)
    margin = 0.55
    usable_w = SLIDE_W - 2 * margin
    usable_h = SLIDE_H - 2 * margin - (0.45 if title else 0.0)
    scale = min(usable_w / canvas.width, usable_h / canvas.height)
    ox = (SLIDE_W - canvas.width * scale) / 2.0
    oy = margin + (0.45 if title else 0.0) + (usable_h - canvas.height * scale) / 2.0

    if title:
        tb = s1.shapes.add_textbox(Inches(margin), Inches(0.18), Inches(usable_w), Inches(0.4))
        p = tb.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = title
        r.font.name = "Times New Roman"
        r.font.size = Pt(15)
        r.font.bold = True
        r.font.color.rgb = _rgb(canvas.theme["primary"])

    shape_map = {}
    for rec in canvas.records:
        x = Inches(ox + rec["x"] * scale)
        y = Inches(oy + rec["y"] * scale)
        w = Inches(max(0.15, rec["w"] * scale))
        h = Inches(max(0.15, rec["h"] * scale))
        kind = rec["kind"]
        lines = [rec["title"]] if (kind == "zone" and rec.get("title")) else rec.get("lines", [])
        txt_col = rec.get("text_color", "#141C24")
        fsize = max(8.0, rec.get("font_size", 11.0) * scale * 58.0)

        # Frameless direct callout note -> clean borderless textbox (zero enclosing card)
        if kind == "callout_note":
            tb = s1.shapes.add_textbox(x, y, w, h)
            tf = tb.text_frame
            tf.word_wrap = True
            tf.margin_left = tf.margin_right = Pt(2)
            tf.margin_top = tf.margin_bottom = Pt(1)
            align_key = str(rec.get("align", "left")).lower()
            p_align = PP_ALIGN.CENTER if align_key == "center" else (PP_ALIGN.RIGHT if align_key == "right" else PP_ALIGN.LEFT)
            note_col = rec.get("text_color", rec.get("color", "#2B3640"))
            for i, line in enumerate(lines):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.alignment = p_align
                r = p.add_run()
                r.text = _unicode_math_text(line)
                r.font.name = "Times New Roman"
                r.font.size = Pt(min(13.5, fsize if i == 0 else max(7.8, fsize - 0.8)))
                r.font.bold = (i == 0 and bool(rec.get("bold_first", False)))
                r.font.color.rgb = _rgb(note_col)
            shape_map[rec["id"]] = tb
            continue

        # 3D isometric slabs / prisms: native freeform vector faces when poly_pts provided
        if kind in ("iso_slab", "iso_prism") and rec.get("poly_pts"):
            poly_pts = rec["poly_pts"]
            base_fill = rec.get("fill", "#DCE6F2")
            base_stroke = None if (rec.get("borderless") or rec.get("stroke") == "none") else rec.get("stroke", "#1D3557")
            sw_pt = max(0.75, rec.get("stroke_w", 1.2) * 0.75)
            primary_shp = None

            if isinstance(poly_pts, dict):
                face_order = [
                    ("side", _shade_hex(base_fill, 0.82)),
                    ("right", _shade_hex(base_fill, 0.82)),
                    ("front", _shade_hex(base_fill, 0.90)),
                    ("left", _shade_hex(base_fill, 0.90)),
                    ("top", base_fill),
                ]
                seen_faces = set()
                for fname, f_col in face_order:
                    pts_raw = poly_pts.get(fname)
                    if pts_raw and len(pts_raw) >= 3:
                        pts_in = [(ox + float(px) * scale, oy + float(py) * scale) for px, py in pts_raw]
                        f_override = rec.get(f"{fname}_fill", f_col)
                        primary_shp = _build_pptx_freeform(s1, pts_in, f_override, base_stroke, sw_pt, bool(rec.get("dashed")))
                        seen_faces.add(fname)
                for fname, pts_raw in poly_pts.items():
                    if fname not in seen_faces and isinstance(pts_raw, (list, tuple)) and len(pts_raw) >= 3:
                        pts_in = [(ox + float(px) * scale, oy + float(py) * scale) for px, py in pts_raw]
                        primary_shp = _build_pptx_freeform(s1, pts_in, base_fill, base_stroke, sw_pt, bool(rec.get("dashed")))
            elif isinstance(poly_pts, (list, tuple)) and len(poly_pts) >= 1 and isinstance(poly_pts[0], dict):
                for face_d in poly_pts:
                    pts_raw = face_d.get("pts", [])
                    if len(pts_raw) >= 3:
                        pts_in = [(ox + float(px) * scale, oy + float(py) * scale) for px, py in pts_raw]
                        f_col = face_d.get("fill", base_fill)
                        s_col = face_d.get("stroke", base_stroke)
                        primary_shp = _build_pptx_freeform(s1, pts_in, f_col, s_col, sw_pt, bool(rec.get("dashed")))
            elif isinstance(poly_pts, (list, tuple)) and len(poly_pts) >= 3:
                pts_in = [(ox + float(px) * scale, oy + float(py) * scale) for px, py in poly_pts]
                primary_shp = _build_pptx_freeform(s1, pts_in, base_fill, base_stroke, sw_pt, bool(rec.get("dashed")))

            if lines:
                tb = s1.shapes.add_textbox(x, y, w, h)
                tf = tb.text_frame
                tf.word_wrap = True
                tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                for i, line in enumerate(lines):
                    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                    p.alignment = PP_ALIGN.CENTER
                    r = p.add_run()
                    r.text = _unicode_math_text(line)
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(min(14.0, fsize if i == 0 else max(7.5, fsize - 1.0)))
                    r.font.bold = (i == 0)
                    r.font.color.rgb = _rgb(txt_col)
                if primary_shp is None:
                    primary_shp = tb
            if primary_shp is not None:
                shape_map[rec["id"]] = primary_shp
                continue

        if kind in ("circle", "ellipse"):
            shp = s1.shapes.add_shape(MSO_SHAPE.OVAL, x, y, w, h)
        elif kind == "stadium":
            try:
                shp = s1.shapes.add_shape(MSO_SHAPE.FLOWCHART_TERMINATOR, x, y, w, h)
            except Exception:
                shp = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
                try:
                    shp.adjustments[0] = 0.5
                except Exception:
                    pass
        elif kind == "diamond":
            shp = s1.shapes.add_shape(MSO_SHAPE.DIAMOND, x, y, w, h)
        elif kind == "hexagon":
            shp = s1.shapes.add_shape(MSO_SHAPE.HEXAGON, x, y, w, h)
        elif kind == "parallelogram":
            shp = s1.shapes.add_shape(MSO_SHAPE.PARALLELOGRAM, x, y, w, h)
        elif kind == "cylinder":
            shp = s1.shapes.add_shape(MSO_SHAPE.CAN, x, y, w, h)
        elif kind == "chevron":
            shp = s1.shapes.add_shape(MSO_SHAPE.CHEVRON, x, y, w, h)
        elif kind == "iso_prism":
            shp = s1.shapes.add_shape(MSO_SHAPE.CUBE, x, y, w, h)
        elif kind == "iso_slab":
            shp = s1.shapes.add_shape(MSO_SHAPE.PARALLELOGRAM, x, y, w, h)
        else:
            shp = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
            try:
                shp.adjustments[0] = 0.05
            except Exception:
                pass
        shp.shadow.inherit = False
        if rec.get("fill") and rec["fill"] != "none":
            shp.fill.solid()
            shp.fill.fore_color.rgb = _rgb(rec["fill"])
        else:
            shp.fill.background()
        if rec.get("borderless") or rec.get("stroke") == "none":
            shp.line.fill.background()
        else:
            shp.line.color.rgb = _rgb(rec.get("stroke", "#1D3557"))
            shp.line.width = Pt(max(0.75, rec.get("stroke_w", 1.2) * 0.75))
            if rec.get("dashed"):
                shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH

        tf = shp.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.TOP if kind == "zone" else MSO_ANCHOR.MIDDLE
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = _unicode_math_text(line)
            r.font.name = "Times New Roman"
            r.font.size = Pt(min(14.0, fsize if i == 0 else max(7.5, fsize - 1.0)))
            r.font.bold = (i == 0)
            r.font.color.rgb = _rgb(txt_col)
        shape_map[rec["id"]] = shp

    for ed in canvas.edges:
        c = s1.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Inches(ox + ed["x1"] * scale), Inches(oy + ed["y1"] * scale),
            Inches(ox + ed["x2"] * scale), Inches(oy + ed["y2"] * scale),
        )
        c.line.color.rgb = _rgb(ed["color"])
        c.line.width = Pt(max(0.8, ed["width"] * 0.75))
        if ed.get("dash"):
            c.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        ln = c.line._get_or_add_ln()
        tail = etree.SubElement(ln, qn("a:tailEnd"))
        tail.set("type", "triangle"); tail.set("w", "med"); tail.set("len", "med")
        ed_lbl = _unicode_math_text((ed.get("label") or "").strip())
        if ed_lbl:
            mx = ox + 0.5 * (ed["x1"] + ed["x2"]) * scale
            my = oy + 0.5 * (ed["y1"] + ed["y2"]) * scale - 0.16
            lw = max(0.55, min(2.4, len(ed_lbl) * 0.085 + 0.22))
            tb = s1.shapes.add_textbox(Inches(max(0.1, mx - lw / 2.0)), Inches(max(0.1, my)), Inches(lw), Inches(0.24))
            tf = tb.text_frame
            tf.word_wrap = False
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = ed_lbl
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.5)
            r.font.bold = True
            r.font.color.rgb = _rgb(ed["color"])

    rendered_keys = set()
    for rec in canvas.records:
        lines_rec = [rec["title"]] if (rec["kind"] == "zone" and rec.get("title")) else rec.get("lines", [])
        for ln_r in lines_rec:
            nrm = _unicode_math_text(str(ln_r)).strip()
            if nrm:
                rendered_keys.add(nrm)
    for ed in canvas.edges:
        el = _unicode_math_text((ed.get("label") or "").strip())
        if el:
            rendered_keys.add(el)

    # Serialize any raw <text> annotations appended directly to canvas.labels_svg (e.g. custom cross-sections)
    import re as _re
    import xml.etree.ElementTree as _ET
    for raw_lbl in getattr(canvas, "labels_svg", []):
        if not raw_lbl or "<text" not in raw_lbl:
            continue
        try:
            wrap = _ET.fromstring(f'<g xmlns="http://www.w3.org/2000/svg">{raw_lbl}</g>')
        except Exception:
            continue
        for t_el in wrap.iter():
            if t_el.tag.split("}")[-1] != "text":
                continue
            role = t_el.attrib.get("data-role", "")
            # Reconstruct text including <tspan baseline-shift="sub"/"super"> cleanly
            parts: List[str] = []
            if t_el.text:
                parts.append(t_el.text)
            for ch in t_el:
                ctag = ch.tag.split("}")[-1]
                ctxt = "".join(ch.itertext())
                if ctag == "tspan":
                    bs = ch.attrib.get("baseline-shift", "")
                    if bs == "sub":
                        parts.append("_" + ctxt)
                    elif bs == "super":
                        parts.append("^" + ctxt)
                    else:
                        parts.append(ctxt)
                else:
                    parts.append(ctxt)
                if ch.tail:
                    parts.append(ch.tail)
            full_txt = _unicode_math_text(_re.sub(r"\s{2,}", " ", "".join(parts)).strip())
            if not full_txt:
                continue
            if role in ("node", "arrow-label", "zone") and full_txt in rendered_keys:
                continue
            if full_txt in rendered_keys:
                continue
            rendered_keys.add(full_txt)
            try:
                tx = float(t_el.attrib.get("x", "0"))
                ty = float(t_el.attrib.get("y", "0"))
            except ValueError:
                continue
            fs_raw = float(_re.sub(r"[^0-9.]", "", t_el.attrib.get("font-size", "15.5")) or 15.5)
            fs_pt = max(8.0, min(14.5, fs_raw * scale * 58.0))
            anc = t_el.attrib.get("text-anchor", "middle").lower()
            bold = t_el.attrib.get("font-weight", "") in ("bold", "700", "800")
            fill_c = t_el.attrib.get("fill", "#141C24")
            lw = max(0.45, min(3.8, len(full_txt) * 0.088 + 0.24))
            lh = max(0.22, fs_pt / 48.0 + 0.06)
            sx = ox + tx * scale
            sy = oy + ty * scale - lh * 0.72
            if anc == "middle":
                sx -= lw / 2.0
            elif anc == "end":
                sx -= lw
            tb = s1.shapes.add_textbox(
                Inches(max(0.08, min(SLIDE_W - lw - 0.08, sx))),
                Inches(max(0.08, min(SLIDE_H - lh - 0.08, sy))),
                Inches(lw),
                Inches(lh),
            )
            tf = tb.text_frame
            tf.word_wrap = False
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if anc == "start" else (PP_ALIGN.RIGHT if anc == "end" else PP_ALIGN.CENTER)
            r = p.add_run()
            r.text = full_txt
            r.font.name = "Times New Roman"
            r.font.size = Pt(fs_pt)
            r.font.bold = bold
            r.font.color.rgb = _rgb(fill_c)

    # Slide 2: Reusable Detachable Parts & 5-Tier Arrow Kit
    s2 = prs.slides.add_slide(blank)
    hdr = s2.shapes.add_textbox(Inches(0.5), Inches(0.25), Inches(12.3), Inches(0.45))
    hp = hdr.text_frame.paragraphs[0]
    hr = hp.add_run()
    hr.text = f"Track {canvas.track} Detachable Component & 5-Tier Arrow Library (Editable in PowerPoint / WPS)"
    hr.font.name = "Times New Roman"; hr.font.size = Pt(15); hr.font.bold = True
    hr.font.color.rgb = _rgb(canvas.theme["primary"])

    part_specs = [
        (MSO_SHAPE.ROUNDED_RECTANGLE, "Primary Module", canvas.theme["primary_fill"], canvas.theme["primary"]),
        (MSO_SHAPE.ROUNDED_RECTANGLE, "Secondary Module", canvas.theme["secondary_fill"], canvas.theme["secondary"]),
        (MSO_SHAPE.DIAMOND, "Decision Gate", canvas.theme["accent_fill"], canvas.theme["accent"]),
        (MSO_SHAPE.HEXAGON, "Core Solver", canvas.theme["primary_fill"], canvas.theme["primary"]),
        (MSO_SHAPE.OVAL, "Trigger / State", "#FFFFFF", canvas.theme["primary"]),
        (MSO_SHAPE.CAN, "Dataset", canvas.theme["neutral_fill"], canvas.theme["neutral"]),
        (MSO_SHAPE.PARALLELOGRAM, "Data I/O", canvas.theme["secondary_fill"], canvas.theme["secondary"]),
        (MSO_SHAPE.CHEVRON, "Pipeline Stage", canvas.theme["primary_fill"], canvas.theme["primary"]),
        (MSO_SHAPE.FLOWCHART_TERMINATOR, "Start / Terminal", "#FFFFFF", canvas.theme["secondary"]),
        (MSO_SHAPE.CUBE, "3D Layer Slab", canvas.theme["neutral_fill"], canvas.theme["primary"]),
    ]
    for i, (mshape, lbl, fl, st) in enumerate(part_specs):
        row = i // 5
        col_i = i % 5
        sh = s2.shapes.add_shape(
            mshape,
            Inches(0.6 + col_i * 2.45),
            Inches(0.95 + row * 1.15),
            Inches(2.1),
            Inches(0.88),
        )
        sh.shadow.inherit = False
        sh.fill.solid(); sh.fill.fore_color.rgb = _rgb(fl)
        sh.line.color.rgb = _rgb(st); sh.line.width = Pt(1.25)
        sh.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = sh.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = lbl; r.font.name = "Times New Roman"; r.font.size = Pt(10.5); r.font.bold = True
        r.font.color.rgb = _rgb("#141C24")

    for i, (tier, cfg) in enumerate(ARROW_TIERS.items()):
        yy = Inches(3.55 + i * 0.62)
        tb = s2.shapes.add_textbox(Inches(0.6), yy - Inches(0.14), Inches(2.2), Inches(0.3))
        r = tb.text_frame.paragraphs[0].add_run()
        r.text = f"Arrow Tier: {tier}"
        r.font.name = "Arial"; r.font.size = Pt(10.5); r.font.bold = True
        r.font.color.rgb = _rgb(cfg["color"])
        cn = s2.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(3.0), yy, Inches(6.8), yy)
        cn.line.color.rgb = _rgb(cfg["color"])
        cn.line.width = Pt(cfg["width"] * 0.85)
        if cfg["dash"]:
            cn.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        ln = cn.line._get_or_add_ln()
        tail = etree.SubElement(ln, qn("a:tailEnd"))
        tail.set("type", "triangle"); tail.set("w", "med"); tail.set("len", "med")

    prs.save(pptx_path)


def _export_drawio(canvas: MCMDiagramCanvas, drawio_path: str) -> None:
    cells = [
        '<mxCell id="0"/>',
        '<mxCell id="1" parent="0"/>',
    ]
    id_map: Dict[str, str] = {}
    cid = 2
    for rec in canvas.records:
        cur_id = str(cid); cid += 1
        id_map[rec["id"]] = cur_id
        kind = rec["kind"]
        lbl = escape(_unicode_math_text(rec["title"])) if kind == "zone" else escape("<br/>".join(_unicode_math_text(ln) for ln in rec.get("lines", [])))
        if kind == "callout_note":
            note_col = rec.get("text_color", rec.get("color", "#2B3640"))
            style = f"text;strokeColor=none;fillColor=none;align=left;fontColor={note_col};html=1;whiteSpace=wrap;fontFamily=Times New Roman;"
        else:
            fl = rec.get("fill", "#FFFFFF")
            st = "none" if (rec.get("borderless") or rec.get("stroke") == "none") else rec.get("stroke", "#1D3557")
            style_parts = [f"fillColor={fl}", f"strokeColor={st}", "html=1", "whiteSpace=wrap", "fontFamily=Times New Roman"]
            if kind in ("circle", "ellipse"):
                style_parts.append("ellipse")
            elif kind == "stadium":
                style_parts.append("rounded=1;arcSize=50")
            elif kind == "diamond":
                style_parts.append("rhombus")
            elif kind == "hexagon":
                style_parts.append("shape=hexagon;perimeter=hexagonPerimeter2;size=0.16")
            elif kind == "parallelogram":
                style_parts.append("shape=parallelogram;perimeter=parallelogramPerimeter;size=0.14")
            elif kind == "cylinder":
                style_parts.append("shape=cylinder3;size=12")
            elif kind == "chevron":
                style_parts.append("shape=step;perimeter=stepPerimeter;size=14")
            elif kind in ("iso_slab", "iso_prism"):
                style_parts.append("shape=cube;size=12")
            else:
                style_parts.append("rounded=1;arcSize=6")
            if rec.get("dashed"):
                style_parts.append("dashed=1")
            if kind == "zone":
                style_parts.append("verticalAlign=top;fontStyle=1")
            style = ";".join(style_parts) + ";"
        cells.append(
            f'<mxCell id="{cur_id}" value="{lbl}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{rec["x"]:.1f}" y="{rec["y"]:.1f}" width="{rec["w"]:.1f}" height="{rec["h"]:.1f}" as="geometry"/>'
            f'</mxCell>'
        )
    for ed in canvas.edges:
        cur_id = str(cid); cid += 1
        s_id = id_map.get(ed["src"], "")
        d_id = id_map.get(ed["dst"], "")
        dash = "dashed=1;" if ed.get("dash") else ""
        style = f"edgeStyle=orthogonalEdgeStyle;rounded=0;strokeColor={ed['color']};strokeWidth={ed['width']};{dash}endArrow=block;endFill=1;html=1;"
        cells.append(
            f'<mxCell id="{cur_id}" value="{escape(_unicode_math_text(ed.get("label", "")))}" style="{style}" edge="1" parent="1" source="{s_id}" target="{d_id}">'
            f'<mxGeometry relative="1" as="geometry"/></mxCell>'
        )
    xml = (
        '<mxfile host="mcm-paper-writer"><diagram name="Diagram">'
        f'<mxGraphModel dx="{int(canvas.width)}" dy="{int(canvas.height)}" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{int(canvas.width)}" pageHeight="{int(canvas.height)}">'
        '<root>\n' + "\n".join(cells) + '\n</root></mxGraphModel></diagram></mxfile>\n'
    )
    with open(drawio_path, "w", encoding="utf-8") as f:
        f.write(xml)


def _clean_mpl_text_for_pptx(raw: str) -> str:
    """Convert Matplotlib TeX math strings cleanly into readable Unicode while preserving currency '$'."""
    import re
    s = raw.strip().replace("\n", " ")
    # Protect literal currency tokens (\$29.7B or $580) before stripping paired TeX math delimiters
    s = s.replace(r"\$", "\x00DOLLAR\x00")
    s = re.sub(r"\$(?=\s*\d)", "\x00DOLLAR\x00", s)
    repl = {
        r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ", r"\Delta": "Δ",
        r"\eta": "η", r"\theta": "θ", r"\Theta": "Θ", r"\lambda": "λ", r"\Lambda": "Λ",
        r"\mu": "μ", r"\rho": "ρ", r"\sigma": "σ", r"\Sigma": "Σ", r"\tau": "τ",
        r"\phi": "φ", r"\Phi": "Φ", r"\Pi": "Π", r"\Gamma": "Γ", r"\Psi": "Ψ",
        r"\chi": "χ", r"\omega": "ω", r"\Omega": "Ω",
        r"\pm": "±", r"\times": "×", r"\le": "≤", r"\leq": "≤", r"\ge": "≥", r"\geq": "≥",
        r"\approx": "≈", r"\to": "→", r"\rightarrow": "→", r"\in": "∈", r"\circ": "°",
        r"\propto": "∝", r"\star": "*", r"\cdot": "·", r"\infty": "∞",
        r"\min": "min", r"\max": "max", r"\log": "log", r"\ln": "ln", r"\exp": "exp",
        r"\sin": "sin", r"\cos": "cos", r"\ ": " ", r"\,": " ", r"\;": " ", r"\:": " ", r"\!": "",
    }
    s = re.sub(r"\^\s*\\circ\b", "°", s)
    for k, v in repl.items():
        s = s.replace(k, v)
    s = s.replace("^°", "°")
    s = re.sub(r"\\(?:mathrm|text|mathbf|boldsymbol|mathit|mathcal|mathbb|operatorname)\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)
    s = re.sub(r"\$([^$]+)\$", r"\1", s)
    s = s.replace("{", "").replace("}", "").replace("\\", "")
    s = s.replace("^°", "°")
    s = _unicode_math_text(s)
    s = s.replace("\x00DOLLAR\x00", "$")
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def _extract_mpl_fig_text_nodes(fig) -> List[Dict[str, object]]:
    """Extract crisp, non-garbled positioned text labels directly from a live Matplotlib Figure."""
    import matplotlib.text as mtext
    import matplotlib.colors as mcolors

    nodes: List[Dict[str, object]] = []
    try:
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        inv_fig = fig.transFigure.inverted()
    except Exception:
        return nodes

    seen = set()
    for t in fig.findobj(mtext.Text):
        if not t.get_visible():
            continue
        txt = _clean_mpl_text_for_pptx(t.get_text())
        if not txt:
            continue
        try:
            bbox = t.get_window_extent(renderer=renderer)
            if bbox.width <= 0 or bbox.height <= 0:
                continue
            (x0, y0), (x1, y1) = inv_fig.transform([[bbox.x0, bbox.y0], [bbox.x1, bbox.y1]])
            fig_margin = 0.05
            if x1 < -fig_margin or x0 > 1.0 + fig_margin or y1 < -fig_margin or y0 > 1.0 + fig_margin:
                continue
            fx = max(0.0, min(0.95, float(x0)))
            fy = max(0.0, min(0.95, 1.0 - float(y1)))
            fw = max(0.04, min(1.0 - fx, float(x1 - x0) + 0.02))
            fh = max(0.03, min(1.0 - fy, float(y1 - y0) + 0.015))
            key = (txt, round(fx, 2), round(fy, 2))
            if key in seen:
                continue
            seen.add(key)
            col_hex = mcolors.to_hex(t.get_color())
            fs = float(t.get_fontsize())
            bold = str(t.get_fontweight()) in ("bold", "700", "800", "semibold")
            nodes.append({"text": txt, "fx": fx, "fy": fy, "fw": fw, "fh": fh, "fs": fs, "bold": bold, "color": col_hex})
        except Exception:
            continue
    return nodes


def _extract_svg_text_nodes(svg_path: str) -> Tuple[float, float, List[Dict[str, object]]]:
    """Fallback SVG text extractor preserving contiguous tspan runs without character splitting."""
    import re
    import xml.etree.ElementTree as ET

    root = ET.parse(svg_path).getroot()
    vb = root.attrib.get("viewBox", "")
    if vb:
        parts = [float(x) for x in vb.split()]
        vw, vh = parts[2], parts[3]
    else:
        vw = float(re.sub(r"[^0-9.]", "", root.attrib.get("width", "640")) or 640)
        vh = float(re.sub(r"[^0-9.]", "", root.attrib.get("height", "420")) or 420)

    nodes: List[Dict[str, object]] = []

    def _walk(elem, tx: float = 0.0, ty: float = 0.0) -> None:
        tag = elem.tag.split("}")[-1]
        if tag == "defs":
            return
        tr = elem.attrib.get("transform", "")
        dx, dy = 0.0, 0.0
        tm = re.search(r"translate\(\s*([-\d.]+)(?:[\s,]+([-\d.]+))?\s*\)", tr)
        if tm:
            dx = float(tm.group(1))
            dy = float(tm.group(2) or 0.0)
        cx, cy = tx + dx, ty + dy
        if tag == "text":
            # Join tspan text directly without inserting spaces between single-char STIX spans
            raw_joined = "".join(s.replace("\n", "").replace("\r", "") for s in elem.itertext())
            txt = re.sub(r" {2,}", " ", raw_joined).strip()
            if txt and not re.search(r"(?:^| )[A-Za-z] [A-Za-z] [A-Za-z] [A-Za-z](?: |$)", txt):
                x = float(elem.attrib.get("x", "0")) + cx
                y = float(elem.attrib.get("y", "0")) + cy
                style = elem.attrib.get("style", "")
                fs_m = re.search(r"font(?:-size)?:\s*(?:bold\s+|italic\s+)*(\d+(?:\.\d+)?)\s*(?:px|pt)", style)
                fs = float(fs_m.group(1)) if fs_m else float(re.sub(r"[^0-9.]", "", elem.attrib.get("font-size", "10")) or 10)
                bold = ("bold" in style.lower()) or (elem.attrib.get("font-weight", "") in ("bold", "700"))
                col_m = re.search(r"fill:\s*(#[0-9A-Fa-f]{6})", style)
                col = col_m.group(1) if col_m else elem.attrib.get("fill", "#1A2228")
                if not col.startswith("#") or len(col) != 7:
                    col = "#1A2228"
                nodes.append({"text": txt, "x": x, "y": y, "fs": fs, "bold": bold, "color": col})
            return
        for ch in elem:
            _walk(ch, cx, cy)

    _walk(root)
    return max(vw, 1.0), max(vh, 1.0), nodes


def _apply_solid_fill_rgba(shp, hex_c: str, alpha: float = 1.0) -> None:
    """Apply solid fill color with optional XML alpha transparency (0..1) on a PowerPoint shape."""
    shp.fill.solid()
    shp.fill.fore_color.rgb = _rgb(hex_c)
    if alpha < 0.99:
        try:
            solid_fill = shp.fill._xPr.find(qn("a:solidFill"))
            if solid_fill is not None:
                srgb = solid_fill.find(qn("a:srgbClr"))
                if srgb is not None:
                    for old in list(srgb.findall(qn("a:alpha"))):
                        srgb.remove(old)
                    a_el = etree.SubElement(srgb, qn("a:alpha"))
                    a_el.set("val", str(max(5000, min(99000, int(round(alpha * 100000))))))
        except Exception:
            pass


def _render_mpl_vectors_to_slide(s1, fig, left_in: float, top_y: float, w_in: float, h_in: float) -> Tuple[int, int]:
    """Convert live Matplotlib axes, bars, heatmap cells, contourf/fill_between polygons, boxplots, polylines, markers, and text into native PowerPoint vector shapes."""
    import matplotlib.colors as mcolors
    import matplotlib.patches as mpatches
    import matplotlib.lines as mlines
    import matplotlib.collections as mcoll
    import matplotlib.image as mimg
    import numpy as np

    geom_count = 0
    try:
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        inv_fig = fig.transFigure.inverted()
    except Exception:
        return 0, 0

    def _to_slide(px: float, py: float) -> Tuple[float, float]:
        fx, fy = inv_fig.transform([px, py])
        sx = left_in + max(0.0, min(1.0, float(fx))) * w_in
        sy = top_y + max(0.0, min(1.0, 1.0 - float(fy))) * h_in
        return sx, sy

    def _rgba_hex_alpha(c_val, default="#1D3557", artist_alpha: Optional[float] = None) -> Tuple[Optional[str], float]:
        try:
            rgba = mcolors.to_rgba(c_val)
            a = float(rgba[3])
            if artist_alpha is not None and a >= 0.99:
                a = float(artist_alpha)
            if a <= 0.02:
                return None, 0.0
            return mcolors.to_hex(rgba[:3]), a
        except Exception:
            return default, 1.0

    def _rgba_hex(c_val, default="#1D3557") -> Optional[str]:
        hx, _ = _rgba_hex_alpha(c_val, default=default)
        return hx

    def _add_freeform_poly(pts_slide: List[Tuple[float, float]], fc: Optional[str], fc_a: float,
                           ec: Optional[str], lw_pt: float) -> bool:
        if len(pts_slide) < 3:
            return False
        xs = [p[0] for p in pts_slide]
        ys = [p[1] for p in pts_slide]
        if (max(xs) - min(xs)) < 0.015 and (max(ys) - min(ys)) < 0.015:
            return False
        if len(pts_slide) > 44:
            idx = np.linspace(0, len(pts_slide) - 1, 44).astype(int)
            pts_slide = [pts_slide[k] for k in idx]
        fb = s1.shapes.build_freeform(Inches(pts_slide[0][0]), Inches(pts_slide[0][1]))
        fb.add_line_segments([(Inches(px), Inches(py)) for px, py in pts_slide[1:]], close=True)
        fshp = fb.convert_to_shape()
        fshp.shadow.inherit = False
        if fc:
            _apply_solid_fill_rgba(fshp, fc, fc_a)
        else:
            fshp.fill.background()
        if ec and lw_pt > 0.0:
            fshp.line.color.rgb = _rgb(ec)
            fshp.line.width = Pt(max(0.45, lw_pt))
        else:
            fshp.line.fill.background()
        return True

    drawn_axes_bboxes: List[Tuple[float, float, float, float]] = []

    # 1. Axes frames + 2D scalar heatmap tiles + PolyCollection/contourf + 3D vectors + patches + lines + scatter
    try:
        from mpl_toolkits.mplot3d import proj3d as _proj3d
        from mpl_toolkits.mplot3d.art3d import (
            Poly3DCollection as _Poly3DCol,
            Line3DCollection as _Line3DCol,
            Path3DCollection as _Path3DCol,
        )
    except Exception:
        _proj3d = None
        _Poly3DCol = ()
        _Line3DCol = ()
        _Path3DCol = ()

    def _add_polyline(pts_slide: List[Tuple[float, float]], lc: str, lw_pt: float, dashed: bool = False) -> bool:
        if len(pts_slide) < 2:
            return False
        if len(pts_slide) == 2:
            cn = s1.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT,
                Inches(pts_slide[0][0]), Inches(pts_slide[0][1]),
                Inches(pts_slide[1][0]), Inches(pts_slide[1][1]),
            )
            cn.line.color.rgb = _rgb(lc)
            cn.line.width = Pt(lw_pt)
            if dashed:
                cn.line.dash_style = MSO_LINE_DASH_STYLE.DASH
            return True
        fb = s1.shapes.build_freeform(Inches(pts_slide[0][0]), Inches(pts_slide[0][1]))
        fb.add_line_segments([(Inches(px), Inches(py)) for px, py in pts_slide[1:]], close=False)
        fshp = fb.convert_to_shape()
        fshp.shadow.inherit = False
        fshp.fill.background()
        fshp.line.color.rgb = _rgb(lc)
        fshp.line.width = Pt(lw_pt)
        if dashed:
            fshp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        return True

    for ax in fig.axes:
        if not ax.get_visible():
            continue
        is_3d = (getattr(ax, "name", "") == "3d")
        try:
            ab = ax.get_window_extent(renderer=renderer)
            ax0, ay1 = _to_slide(ab.x0, ab.y0)
            ax1, ay0 = _to_slide(ab.x1, ab.y1)
            aw, ah = max(0.08, ax1 - ax0), max(0.08, ay1 - ay0)
            area_cur = aw * ah
            overlaps_earlier = False
            for ex0, ey0, ex1, ey1 in drawn_axes_bboxes:
                ix = max(0.0, min(ax1, ex1) - max(ax0, ex0))
                iy = max(0.0, min(ay1, ey1) - max(ay0, ey0))
                inter = ix * iy
                e_area = max(1e-6, (ex1 - ex0) * (ey1 - ey0))
                if inter / min(area_cur, e_area) > 0.65:
                    overlaps_earlier = True
                    break
            frame_fn = getattr(ax, "get_frame_on", None)
            patch_vis = ax.patch.get_visible() and (bool(frame_fn()) if callable(frame_fn) else True)
            p_alpha = ax.patch.get_alpha()
            try:
                fc_rgba = mcolors.to_rgba(ax.patch.get_facecolor())
                fc_alpha = float(fc_rgba[3])
                ax_fc_hex = mcolors.to_hex(fc_rgba[:3])
            except Exception:
                fc_alpha, ax_fc_hex = 1.0, "#FFFFFF"
            is_transparent_overlay = (
                is_3d
                or overlaps_earlier
                or (not patch_vis)
                or (p_alpha is not None and float(p_alpha) <= 0.05)
                or (fc_alpha <= 0.05)
            )
            if not is_transparent_overlay:
                box = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(ax0), Inches(ay0), Inches(aw), Inches(ah))
                box.shadow.inherit = False
                box.fill.solid()
                box.fill.fore_color.rgb = _rgb(ax_fc_hex)
                box.line.color.rgb = RGBColor(60, 70, 80)
                box.line.width = Pt(0.8)
                drawn_axes_bboxes.append((ax0, ay0, ax1, ay1))
                geom_count += 1
        except Exception:
            continue

        # Native 3D back panes & 3D axis spines when Axes3D
        if is_3d:
            for axis_3d in (ax.xaxis, ax.yaxis, ax.zaxis):
                try:
                    pane = axis_3d.pane
                    if pane.get_visible() and getattr(pane, "fill", True):
                        p_xy = np.asarray(pane.get_xy(), dtype=float)
                        if p_xy.ndim == 2 and len(p_xy) >= 3:
                            p_disp = pane.get_transform().transform(p_xy)
                            p_slide = [_to_slide(float(px), float(py)) for px, py in p_disp]
                            p_fc, p_fa = _rgba_hex_alpha(pane.get_facecolor(), default="#F8FAFC")
                            p_ec, _ = _rgba_hex_alpha(pane.get_edgecolor(), default="#D6DEE6")
                            if _add_freeform_poly(p_slide, p_fc, min(p_fa, 0.72), p_ec, 0.55):
                                geom_count += 1
                except Exception:
                    pass
            for axis_3d in (ax.xaxis, ax.yaxis, ax.zaxis):
                try:
                    ax_ln = axis_3d.line
                    if ax_ln.get_visible():
                        lx = np.asarray(ax_ln.get_xdata(), dtype=float)
                        ly = np.asarray(ax_ln.get_ydata(), dtype=float)
                        if len(lx) >= 2 and np.all(np.isfinite(lx)) and np.all(np.isfinite(ly)):
                            ld = ax_ln.get_transform().transform(np.column_stack([lx, ly]))
                            l_slide = [_to_slide(float(px), float(py)) for px, py in ld]
                            lc_ax = _rgba_hex(ax_ln.get_color(), "#4A5568") or "#4A5568"
                            if _add_polyline(l_slide, lc_ax, 0.75, dashed=False):
                                geom_count += 1
                except Exception:
                    pass

        # Scalar 2D heatmap images (AxesImage) -> native vector grid cells (downsampled cleanly if >20x20)
        for im_a in ax.images:
            arr = im_a.get_array()
            if arr is None or getattr(arr, "ndim", 0) != 2:
                continue
            nr, nc = arr.shape
            step_r = max(1, int(np.ceil(nr / 20.0)))
            step_c = max(1, int(np.ceil(nc / 20.0)))
            sub_arr = arr[::step_r, ::step_c]
            sr, sc = sub_arr.shape
            cmap = im_a.cmap
            norm = im_a.norm
            origin_lower = (getattr(im_a, "origin", "upper") == "lower")
            cw, ch = aw / max(sc, 1), ah / max(sr, 1)
            for ri in range(sr):
                for ci in range(sc):
                    val = sub_arr[ri, ci]
                    if not np.isfinite(val):
                        continue
                    hx = _rgba_hex(cmap(norm(val)), "#DCE6F2")
                    y_slot = (sr - 1 - ri) if origin_lower else ri
                    cell = s1.shapes.add_shape(
                        MSO_SHAPE.RECTANGLE,
                        Inches(ax0 + ci * cw), Inches(ay0 + y_slot * ch),
                        Inches(max(0.02, cw)), Inches(max(0.02, ch)),
                    )
                    cell.shadow.inherit = False
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = _rgb(hx or "#DCE6F2")
                    cell.line.fill.background()
                    geom_count += 1

        # QuadMesh (pcolormesh) -> native vector grid cells
        for col in ax.collections:
            if not col.get_visible() or not isinstance(col, mcoll.QuadMesh):
                continue
            try:
                arr = col.get_array()
                if arr is None:
                    continue
                arr2d = np.asarray(arr)
                if arr2d.ndim == 1:
                    coords = getattr(col, "_coordinates", None)
                    if coords is not None and coords.ndim == 3:
                        arr2d = arr2d.reshape(coords.shape[0] - 1, coords.shape[1] - 1)
                    else:
                        continue
                if arr2d.ndim != 2 or arr2d.size == 0:
                    continue
                nr, nc = arr2d.shape
                step_r = max(1, int(np.ceil(nr / 20.0)))
                step_c = max(1, int(np.ceil(nc / 20.0)))
                sub_arr = arr2d[::step_r, ::step_c]
                sr, sc = sub_arr.shape
                cmap = col.cmap
                norm = col.norm
                cw, ch = aw / max(sc, 1), ah / max(sr, 1)
                for ri in range(sr):
                    for ci in range(sc):
                        val = sub_arr[ri, ci]
                        if not np.isfinite(val):
                            continue
                        hx = _rgba_hex(cmap(norm(val)), "#DCE6F2")
                        y_slot = sr - 1 - ri
                        cell = s1.shapes.add_shape(
                            MSO_SHAPE.RECTANGLE,
                            Inches(ax0 + ci * cw), Inches(ay0 + y_slot * ch),
                            Inches(max(0.02, cw)), Inches(max(0.02, ch)),
                        )
                        cell.shadow.inherit = False
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = _rgb(hx or "#DCE6F2")
                        cell.line.fill.background()
                        geom_count += 1
            except Exception:
                continue

        # PolyCollection / Poly3DCollection (3D surfaces, trisurfs, CI ribbons) & QuadContourSet(3D) -> native Freeforms
        poly_budget = 380 if is_3d else 80
        ordered_cols = sorted(ax.collections, key=lambda c: float(getattr(c, "get_zorder", lambda: 0)()))
        for col in ordered_cols:
            if poly_budget <= 0:
                break
            if not col.get_visible():
                continue
            cname = type(col).__name__
            is_poly3d = bool(_Poly3DCol) and isinstance(col, _Poly3DCol)
            is_poly_col = isinstance(col, mcoll.PolyCollection)
            is_contour_cls = cname in ("QuadContourSet", "QuadContourSet3D")
            is_filled_contour = is_contour_cls and bool(getattr(col, "filled", True))
            is_line_contour = is_contour_cls and not bool(getattr(col, "filled", True))
            is_line3d_col = bool(_Line3DCol) and isinstance(col, _Line3DCol)

            if is_line_contour or is_line3d_col:
                try:
                    paths = col.get_paths()
                    ecs = col.get_edgecolor()
                    lws = col.get_linewidth()
                    tf = col.get_transform()
                    line_cap = 45
                    if paths:
                        p_idxs = np.linspace(0, len(paths) - 1, min(len(paths), line_cap)).astype(int)
                        for pi in p_idxs:
                            arr_v = np.asarray(paths[pi].vertices, dtype=float)
                            if arr_v.ndim != 2 or len(arr_v) < 2:
                                continue
                            mask = np.isfinite(arr_v[:, 0]) & np.isfinite(arr_v[:, 1])
                            arr_v = arr_v[mask]
                            if len(arr_v) < 2:
                                continue
                            if len(arr_v) > 40:
                                arr_v = arr_v[np.linspace(0, len(arr_v) - 1, 40).astype(int)]
                            disp = tf.transform(arr_v)
                            pts_slide = [_to_slide(float(px), float(py)) for px, py in disp]
                            ec_raw = ecs[pi % len(ecs)] if len(ecs) else "#334155"
                            lw_raw = float(lws[pi % len(lws)]) if len(lws) else 0.75
                            ec_hx = _rgba_hex(ec_raw, "#334155") or "#334155"
                            if _add_polyline(pts_slide, ec_hx, max(0.5, lw_raw * 0.75), dashed=False):
                                geom_count += 1
                    elif is_line3d_col and _proj3d is not None and hasattr(col, "_segments3d"):
                        segs = list(col._segments3d)[:line_cap]
                        for si, seg in enumerate(segs):
                            s_arr = np.asarray(seg, dtype=float)
                            if s_arr.ndim != 2 or s_arr.shape[1] < 3 or len(s_arr) < 2:
                                continue
                            x2, y2, _ = _proj3d.proj_transform(s_arr[:, 0], s_arr[:, 1], s_arr[:, 2], ax.get_proj())
                            disp = ax.transData.transform(np.column_stack([x2, y2]))
                            pts_slide = [_to_slide(float(px), float(py)) for px, py in disp]
                            ec_raw = ecs[si % len(ecs)] if len(ecs) else "#334155"
                            lw_raw = float(lws[si % len(lws)]) if len(lws) else 0.9
                            ec_hx = _rgba_hex(ec_raw, "#334155") or "#334155"
                            if _add_polyline(pts_slide, ec_hx, max(0.55, lw_raw * 0.8), dashed=False):
                                geom_count += 1
                except Exception:
                    pass
                continue

            if not (is_poly_col or is_poly3d or is_filled_contour):
                continue
            try:
                paths = col.get_paths()
                if not paths:
                    continue
                fcs = col.get_facecolor()
                ecs = col.get_edgecolor()
                lws = col.get_linewidth()
                c_alpha = col.get_alpha()
                tf = col.get_transform()
                if is_poly3d and len(paths) > poly_budget:
                    p_iter = [int(i) for i in np.linspace(0, len(paths) - 1, poly_budget).astype(int)]
                else:
                    p_iter = list(range(len(paths)))
                for pi in p_iter:
                    if poly_budget <= 0:
                        break
                    path_obj = paths[pi]
                    fc_raw = fcs[pi % len(fcs)] if len(fcs) else None
                    ec_raw = ecs[pi % len(ecs)] if len(ecs) else None
                    lw_raw = float(lws[pi % len(lws)]) if len(lws) else 0.0
                    fc_hx, fc_a = _rgba_hex_alpha(fc_raw, default=None, artist_alpha=c_alpha) if fc_raw is not None else (None, 0.0)
                    ec_hx, _ = _rgba_hex_alpha(ec_raw, default=None, artist_alpha=c_alpha) if ec_raw is not None else (None, 0.0)
                    if not fc_hx and not ec_hx:
                        continue
                    try:
                        rings = path_obj.to_polygons(closed_only=False)
                    except Exception:
                        rings = [path_obj.vertices]
                    for ring in rings:
                        if poly_budget <= 0:
                            break
                        arr_v = np.asarray(ring, dtype=float)
                        if arr_v.ndim != 2 or len(arr_v) < 3:
                            continue
                        mask = np.isfinite(arr_v[:, 0]) & np.isfinite(arr_v[:, 1])
                        arr_v = arr_v[mask]
                        if len(arr_v) < 3:
                            continue
                        disp = tf.transform(arr_v)
                        pts_slide = [_to_slide(float(px), float(py)) for px, py in disp]
                        if _add_freeform_poly(pts_slide, fc_hx, fc_a, ec_hx, lw_raw * 0.75):
                            geom_count += 1
                            poly_budget -= 1
            except Exception:
                continue

        # Bars, Rectangles, PathPatch (boxplot IQR boxes), Polygon, Circle/Ellipse (per-axes budget!)
        patch_budget = 120
        for p in ax.patches:
            if patch_budget <= 0:
                break
            if not p.get_visible():
                continue
            try:
                p_alpha = p.get_alpha()
                fc, fc_a = _rgba_hex_alpha(p.get_facecolor(), default=None, artist_alpha=p_alpha)
                ec, _ = _rgba_hex_alpha(p.get_edgecolor(), default=None, artist_alpha=p_alpha)
                lw_pt = max(0.5, float(p.get_linewidth() or 0.75) * 0.75) if ec else 0.0
                if not fc and not ec:
                    continue

                if isinstance(p, (mpatches.Rectangle, mpatches.FancyBboxPatch)):
                    pb = p.get_window_extent(renderer=renderer)
                    if pb.width < 1.5 or pb.height < 1.5:
                        continue
                    px0, py1 = _to_slide(pb.x0, pb.y0)
                    px1, py0 = _to_slide(pb.x1, pb.y1)
                    pw, ph = max(0.02, px1 - px0), max(0.02, py1 - py0)
                    m_kind = MSO_SHAPE.ROUNDED_RECTANGLE if isinstance(p, mpatches.FancyBboxPatch) else MSO_SHAPE.RECTANGLE
                    shp = s1.shapes.add_shape(m_kind, Inches(px0), Inches(py0), Inches(pw), Inches(ph))
                    shp.shadow.inherit = False
                    if fc:
                        _apply_solid_fill_rgba(shp, fc, fc_a)
                    else:
                        shp.fill.background()
                    if ec:
                        shp.line.color.rgb = _rgb(ec)
                        shp.line.width = Pt(lw_pt)
                    else:
                        shp.line.fill.background()
                    geom_count += 1
                    patch_budget -= 1
                elif isinstance(p, (mpatches.Circle, mpatches.Ellipse)):
                    pb = p.get_window_extent(renderer=renderer)
                    if pb.width < 1.5 or pb.height < 1.5:
                        continue
                    px0, py1 = _to_slide(pb.x0, pb.y0)
                    px1, py0 = _to_slide(pb.x1, pb.y1)
                    shp = s1.shapes.add_shape(
                        MSO_SHAPE.OVAL,
                        Inches(px0), Inches(py0),
                        Inches(max(0.02, px1 - px0)), Inches(max(0.02, py1 - py0)),
                    )
                    shp.shadow.inherit = False
                    if fc:
                        _apply_solid_fill_rgba(shp, fc, fc_a)
                    else:
                        shp.fill.background()
                    if ec:
                        shp.line.color.rgb = _rgb(ec)
                        shp.line.width = Pt(lw_pt)
                    else:
                        shp.line.fill.background()
                    geom_count += 1
                    patch_budget -= 1
                elif isinstance(p, (mpatches.PathPatch, mpatches.Polygon)):
                    path_obj = p.get_path()
                    tf = p.get_transform()
                    try:
                        rings = path_obj.to_polygons(closed_only=False)
                    except Exception:
                        rings = [path_obj.vertices]
                    for ring in rings:
                        if patch_budget <= 0:
                            break
                        arr_v = np.asarray(ring, dtype=float)
                        if arr_v.ndim != 2 or len(arr_v) < 3:
                            continue
                        mask = np.isfinite(arr_v[:, 0]) & np.isfinite(arr_v[:, 1])
                        arr_v = arr_v[mask]
                        if len(arr_v) < 3:
                            continue
                        disp = tf.transform(arr_v)
                        pts_slide = [_to_slide(float(px), float(py)) for px, py in disp]
                        if _add_freeform_poly(pts_slide, fc, fc_a, ec, lw_pt):
                            geom_count += 1
                            patch_budget -= 1
            except Exception:
                continue

        # Data curve polylines (2D Line2D and 3D Line3D) -> native PowerPoint Freeform or Straight Connectors
        for ln in ax.lines[:50]:
            if not ln.get_visible():
                continue
            try:
                if is_3d and _proj3d is not None and hasattr(ln, "_verts3d"):
                    x3, y3, z3 = ln._verts3d
                    xa = np.asarray(x3, dtype=float)
                    ya = np.asarray(y3, dtype=float)
                    za = np.asarray(z3, dtype=float)
                    mask = np.isfinite(xa) & np.isfinite(ya) & np.isfinite(za)
                    xa, ya, za = xa[mask], ya[mask], za[mask]
                    if len(xa) < 2:
                        continue
                    if len(xa) > 48:
                        idx = np.linspace(0, len(xa) - 1, 48).astype(int)
                        xa, ya, za = xa[idx], ya[idx], za[idx]
                    x2, y2, _ = _proj3d.proj_transform(xa, ya, za, ax.get_proj())
                    disp = ax.transData.transform(np.column_stack([x2, y2]))
                else:
                    xd = np.asarray(ln.get_xdata(orig=False), dtype=float)
                    yd = np.asarray(ln.get_ydata(orig=False), dtype=float)
                    mask = np.isfinite(xd) & np.isfinite(yd)
                    xd, yd = xd[mask], yd[mask]
                    if len(xd) < 2:
                        continue
                    if len(xd) > 48:
                        idx = np.linspace(0, len(xd) - 1, 48).astype(int)
                        xd, yd = xd[idx], yd[idx]
                    disp = ln.get_transform().transform(np.column_stack([xd, yd]))
                pts = [_to_slide(float(px), float(py)) for px, py in disp]
                lc = _rgba_hex(ln.get_color(), "#1D3557") or "#1D3557"
                lw = max(0.75, min(3.0, float(ln.get_linewidth() or 1.4) * 0.85))
                is_dash = ln.get_linestyle() in ("--", "-.", ":")
                if _add_polyline(pts, lc, lw, dashed=is_dash):
                    geom_count += 1
            except Exception:
                continue

        # Scatter collections (2D PathCollection and 3D Path3DCollection) -> native oval tokens
        for col in ax.collections[:16]:
            if not col.get_visible():
                continue
            is_path3d = bool(_Path3DCol) and isinstance(col, _Path3DCol)
            if not (isinstance(col, mcoll.PathCollection) or is_path3d):
                continue
            try:
                if is_3d and _proj3d is not None and hasattr(col, "_offsets3d"):
                    x3, y3, z3 = col._offsets3d
                    xa = np.asarray(x3, dtype=float)
                    ya = np.asarray(y3, dtype=float)
                    za = np.asarray(z3, dtype=float)
                    mask = np.isfinite(xa) & np.isfinite(ya) & np.isfinite(za)
                    xa, ya, za = xa[mask], ya[mask], za[mask]
                    if len(xa) == 0:
                        continue
                    orig_idxs = np.arange(len(xa))
                    if len(xa) > 56:
                        sel = np.linspace(0, len(xa) - 1, 56).astype(int)
                        xa, ya, za, orig_idxs = xa[sel], ya[sel], za[sel], orig_idxs[sel]
                    x2, y2, _ = _proj3d.proj_transform(xa, ya, za, ax.get_proj())
                    disp = ax.transData.transform(np.column_stack([x2, y2]))
                else:
                    offs = np.asarray(col.get_offsets(), dtype=float)
                    if offs.ndim != 2 or len(offs) == 0:
                        continue
                    orig_idxs = np.arange(len(offs))
                    if len(offs) > 48:
                        sel = np.linspace(0, len(offs) - 1, 48).astype(int)
                        offs, orig_idxs = offs[sel], orig_idxs[sel]
                    disp = col.get_offset_transform().transform(offs)
                fcs = col.get_facecolors()
                ecs = col.get_edgecolors()
                c_alpha = col.get_alpha()
                sizes = col.get_sizes()
                for di, (px, py) in enumerate(disp):
                    oi = int(orig_idxs[di])
                    fc_raw = fcs[oi % len(fcs)] if len(fcs) else None
                    ec_raw = ecs[oi % len(ecs)] if len(ecs) else None
                    fc_hx, fc_a = _rgba_hex_alpha(fc_raw, default=None, artist_alpha=c_alpha) if fc_raw is not None else (None, 0.0)
                    ec_hx, _ = _rgba_hex_alpha(ec_raw, default=None, artist_alpha=c_alpha) if ec_raw is not None else (None, 0.0)
                    if not fc_hx and not ec_hx:
                        continue
                    sz_v = float(sizes[oi % len(sizes)]) if len(sizes) else 36.0
                    dot_r = max(0.032, min(0.085, 0.030 + 0.0045 * (sz_v ** 0.5)))
                    sx, sy = _to_slide(float(px), float(py))
                    dot = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(sx - dot_r), Inches(sy - dot_r), Inches(2 * dot_r), Inches(2 * dot_r))
                    dot.shadow.inherit = False
                    if fc_hx:
                        _apply_solid_fill_rgba(dot, fc_hx, fc_a)
                    else:
                        dot.fill.background()
                    if ec_hx:
                        dot.line.color.rgb = _rgb(ec_hx)
                        dot.line.width = Pt(0.65)
                    else:
                        dot.line.color.rgb = RGBColor(255, 255, 255)
                        dot.line.width = Pt(0.4)
                    geom_count += 1
            except Exception:
                continue

    # 2. Native editable Text boxes directly from live Matplotlib Text artists
    mpl_nodes = _extract_mpl_fig_text_nodes(fig)
    txt_count = 0
    for nd in mpl_nodes[:120]:
        txt = str(nd["text"])
        nx = left_in + float(nd["fx"]) * w_in
        ny = top_y + float(nd["fy"]) * h_in
        bw = max(0.38, min(w_in - (nx - left_in), float(nd["fw"]) * w_in + 0.14))
        bh = max(0.20, float(nd["fh"]) * h_in + 0.05)
        tb = s1.shapes.add_textbox(Inches(nx), Inches(ny), Inches(bw), Inches(bh))
        tf = tb.text_frame
        tf.word_wrap = False
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = txt
        r.font.name = "Times New Roman"
        r.font.size = Pt(max(8.0, min(18.0, float(nd["fs"]) * 0.92)))
        r.font.bold = bool(nd["bold"])
        r.font.color.rgb = _rgb(str(nd["color"]))
        txt_count += 1
    return geom_count, txt_count


def export_plot_editable_pptx(
    png_path: str,
    pptx_path: str,
    title: str = "",
    callouts: list = None,
    primary_hex: str = "#1D3557",
    svg_path: Optional[str] = None,
    fig=None,
    is_raster_bg: bool = False,
) -> str:
    """Create a genuinely editable native-vector PowerPoint/WPS file for any Matplotlib plot, map, or annotated photo.

    - Pure data plots (`is_raster_bg=False`): Single 100% vector-native slide (0 embedded raster PNGs!)
      containing editable PowerPoint axis frames, bar/heatmap rectangles, freeform curve polylines,
      scatter markers, and Unicode text boxes extracted directly from the live Matplotlib Figure.
    - Georeferenced maps / annotated photos (`is_raster_bg=True`): Places the underlying raster basemap
      or photograph layer on Slide 1 with all native editable vector overlays and text boxes layered on top.
    """
    from PIL import Image
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)

    s1 = prs.slides.add_slide(prs.slide_layouts[6])
    margin = 0.48
    top_y = 0.64 if title else 0.36
    if title:
        tb = s1.shapes.add_textbox(Inches(margin), Inches(0.14), Inches(SLIDE_W - 2 * margin), Inches(0.40))
        p = tb.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = _unicode_math_text(title)
        r.font.name = "Times New Roman"
        r.font.size = Pt(15)
        r.font.bold = True
        r.font.color.rgb = _rgb(primary_hex)

    with Image.open(png_path) as im:
        iw, ih = im.size
    max_w = SLIDE_W - 2 * margin
    max_h = SLIDE_H - top_y - 0.42
    ar = iw / max(ih, 1)
    if max_w / max_h > ar:
        h_in = max_h
        w_in = h_in * ar
    else:
        w_in = max_w
        h_in = w_in / ar
    left_in = (SLIDE_W - w_in) / 2.0

    if is_raster_bg:
        # Maps and real photos require their authentic raster basemap/photo layer beneath native vector overlays
        s1.shapes.add_picture(png_path, Inches(left_in), Inches(top_y), width=Inches(w_in), height=Inches(h_in))
    else:
        frame = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left_in), Inches(top_y), Inches(w_in), Inches(h_in))
        frame.shadow.inherit = False
        frame.fill.solid()
        frame.fill.fore_color.rgb = RGBColor(252, 253, 254)
        frame.line.color.rgb = RGBColor(210, 218, 226)
        frame.line.width = Pt(0.75)

    geom_cnt, txt_cnt = 0, 0
    if fig is not None:
        geom_cnt, txt_cnt = _render_mpl_vectors_to_slide(s1, fig, left_in, top_y, w_in, h_in)

    if txt_cnt == 0 and svg_path and os.path.exists(svg_path):
        try:
            vw, vh, tnodes = _extract_svg_text_nodes(svg_path)
            sx = w_in / vw
            sy = h_in / vh
            for nd in tnodes[:120]:
                txt = str(nd["text"])
                nx = left_in + max(0.0, min(w_in - 0.4, float(nd["x"]) * sx - 0.15))
                ny = top_y + max(0.0, min(h_in - 0.22, float(nd["y"]) * sy - 0.14))
                bw = min(w_in - (nx - left_in), max(0.45, len(txt) * 0.085 + 0.25))
                bh = max(0.22, float(nd["fs"]) * 0.022 + 0.08)
                tb = s1.shapes.add_textbox(Inches(nx), Inches(ny), Inches(bw), Inches(bh))
                tf = tb.text_frame
                tf.word_wrap = False
                tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(0)
                p = tf.paragraphs[0]
                r = p.add_run()
                r.text = txt
                r.font.name = "Times New Roman"
                r.font.size = Pt(max(8.0, min(18.0, float(nd["fs"]) * 0.92)))
                r.font.bold = bool(nd["bold"])
                r.font.color.rgb = _rgb(str(nd["color"]))
                txt_cnt += 1
        except Exception:
            pass

    if callouts:
        for idx, note in enumerate(callouts):
            txt = note.get("text", "") if isinstance(note, dict) else str(note)
            if not txt:
                continue
            bx = Inches(0.6 + (idx % 3) * 4.1)
            by = Inches(SLIDE_H - 0.38)
            tb = s1.shapes.add_textbox(bx, by, Inches(3.8), Inches(0.32))
            p = tb.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = _unicode_math_text(txt)
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)
            r.font.color.rgb = _rgb(primary_hex)

    os.makedirs(os.path.dirname(os.path.abspath(pptx_path)), exist_ok=True)
    prs.save(pptx_path)
    return pptx_path


def export_diagram_bundle(
    canvas: MCMDiagramCanvas,
    out_dir: str,
    stem: str,
    title: str = "",
    print_cm: float = 15.8,
) -> Tuple[Dict[str, str], list]:
    """Export final/ (600 DPI color + gray PNG) and editable/ (pptx, drawio, grouped svg)."""
    norm_out = os.path.normpath(out_dir)
    if os.path.basename(norm_out).lower() in ("editable", "final"):
        norm_out = os.path.dirname(norm_out)
    final_dir = os.path.join(norm_out, "final")
    edit_dir = os.path.join(norm_out, "editable")
    os.makedirs(final_dir, exist_ok=True)
    os.makedirs(edit_dir, exist_ok=True)

    svg_path = os.path.join(edit_dir, f"{stem}.svg")
    pptx_path = os.path.join(edit_dir, f"{stem}.pptx")
    drawio_path = os.path.join(edit_dir, f"{stem}.drawio")
    png_path = os.path.join(final_dir, f"{stem}.png")
    gray_path = os.path.join(final_dir, f"{stem}_gray.png")

    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(canvas.to_svg(grouped=True))

    report, failures = render_svg_to_png(svg_path, png_path, print_cm=print_cm, dpi=600)
    from PIL import Image
    Image.open(png_path).convert("L").save(gray_path, dpi=(600, 600))

    _export_pptx(canvas, pptx_path, title=title)
    _export_drawio(canvas, drawio_path)

    paths = {
        "png": png_path,
        "gray_png": gray_path,
        "svg": svg_path,
        "pptx": pptx_path,
        "drawio": drawio_path,
    }
    return paths, failures
