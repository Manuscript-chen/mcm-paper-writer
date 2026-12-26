#!/usr/bin/env python3
"""One-Click MCM/ICM Paper Build, Figure Injection, Contact Sheet & Gate Runner.

Uses Python 3.9+ standard library for pipeline orchestration (lazy-imports
`pymupdf` / `PIL` only inside `render_contact_sheet()`).

Pipeline stages:
  1. Stage artifact validation (`validate_stage_artifacts.py --strict-all` + auto-detected `--contest-year`)
  2. Results-to-LaTeX macro synchronization (`sync_results_to_latex.py` if present, else built-in fallback)
  3. Registered figure audit (`figure_manifest.json` + `render_and_audit_figure.py` on BOTH schematic & data_plot SVGs + PNGs)
  4. Figure-to-LaTeX include verification (`sync_figure_includes()` -> zero dangling paths)
  5. Dual-pass LaTeX compilation (`compile_latex_twice()` -> canonical `mcmthesis` default, `article` fallback)
  6. Visual inspection contact sheet (`render_contact_sheet()` -> `paper_contact.png`)
  7. Full paper & PDF audit (`audit_mcm_paper.py` with `--contest-year`)
  8. Editable Word (.docx) draft export + native OMML & pure-black verification gate (`8_docx_draft`)

Usage:
    python scripts/build_mcm_paper.py --workdir <dir> --tex paper.tex --track A \
        [--template mcmthesis|article] [--figure-mode auto|human] \
        [--results results.json] [--contest-year YYYY] [--expect-memo] [--skip-compile]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
YEAR_4DIGIT_RE = re.compile(r"\b(19\d{2}|2[01]\d{2})\b")


def _strip_tex_comments(tex: str) -> str:
    return re.sub(r"(?<!\\)%.*$", "", tex, flags=re.M)


def _detect_contest_year_from_tex(tex_file: Optional[pathlib.Path]) -> Optional[int]:
    """Auto-parse numeric 4-digit contest/memo year from paper.tex (\\ContestYear or memo Date:)."""
    if tex_file is None or not tex_file.is_file():
        return None
    tex = _strip_tex_comments(tex_file.read_text(encoding="utf-8", errors="ignore"))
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


def _tex_has_display_equations(tex_file: Optional[pathlib.Path]) -> bool:
    if tex_file is None or not tex_file.is_file():
        return False
    tex = _strip_tex_comments(tex_file.read_text(encoding="utf-8", errors="ignore"))
    return bool(re.search(r"\\begin\{(?:equation|align|gather|multline)\*?\}|\\\[|\$\$", tex))


def _read_json(path: pathlib.Path) -> Tuple[Optional[Any], Optional[str]]:
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, json.JSONDecodeError) as exc:
        return None, str(exc)


def _resolve_in_workdir(workdir: pathlib.Path, raw_path: Optional[str], default_name: str = "") -> Optional[pathlib.Path]:
    if raw_path:
        p = pathlib.Path(raw_path)
        return p.resolve() if p.is_absolute() else (workdir / p).resolve()
    if default_name:
        cand = (workdir / default_name).resolve()
        if cand.exists():
            return cand
    return None


def _run_stage_script_adaptive(
    script_path: pathlib.Path,
    workdir: pathlib.Path,
    extra_paths: Dict[str, Optional[pathlib.Path]],
    timeout_sec: int = 90,
) -> subprocess.CompletedProcess:
    """Invoke an optional sibling pipeline script by matching its declared CLI flags."""
    help_proc = subprocess.run(
        [sys.executable, str(script_path), "--help"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    help_txt = (help_proc.stdout or "") + "\n" + (help_proc.stderr or "")
    cmd = [sys.executable, str(script_path)]

    if "--workdir" in help_txt:
        cmd.extend(["--workdir", str(workdir)])
    for flag, pval in extra_paths.items():
        if pval is not None and flag in help_txt:
            cmd.extend([flag, str(pval)])

    # Fallback to positional first path if script accepts no matching flags
    if len(cmd) == 2:
        first_valid = next((p for p in extra_paths.values() if p is not None), workdir)
        cmd.append(str(first_valid))

    return subprocess.run(
        cmd,
        cwd=str(workdir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_sec,
    )


def _flatten_numeric_scalars(obj: Any, prefix: str = "") -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            clean_k = re.sub(r"[^A-Za-z0-9]", "", str(k).title())
            out.extend(_flatten_numeric_scalars(v, prefix + clean_k))
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        if prefix:
            val_str = f"{obj}" if isinstance(obj, int) else f"{obj:.4g}"
            out.append((prefix, val_str))
    elif isinstance(obj, str) and prefix and len(obj) <= 32 and re.match(r"^[+-]?\d+(?:\.\d+)?%?$", obj.strip()):
        out.append((prefix, obj.strip()))
    return out


def _sync_results_builtin(results_path: pathlib.Path, out_macros: pathlib.Path) -> Dict[str, Any]:
    data, err = _read_json(results_path)
    if err or data is None:
        return {"ok": False, "hook": "builtin_fallback", "errors": [f"Invalid results.json: {err}"]}
    scalars = _flatten_numeric_scalars(data)
    seen = set()
    lines = ["% Auto-generated numerical macros from results.json (single source of truth)"]
    for macro_tail, val in scalars:
        # LaTeX macro names accept ASCII letters only
        alpha_tail = re.sub(r"[^A-Za-z]", "", macro_tail)
        if not alpha_tail or alpha_tail in seen:
            continue
        seen.add(alpha_tail)
        escaped_val = val.replace("%", r"\%")
        lines.append(f"\\providecommand{{\\Res{alpha_tail}}}{{{escaped_val}}}")
    out_macros.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "hook": "builtin_fallback",
        "macros_path": str(out_macros),
        "macro_count": len(seen),
        "errors": [],
    }


def _resolve_graphic_path(tex_dir: pathlib.Path, raw_inc: str) -> Optional[pathlib.Path]:
    inc = raw_inc.strip()
    cand = (tex_dir / inc)
    if cand.is_file():
        return cand.resolve()
    if not cand.suffix:
        for ext in (".png", ".pdf", ".jpg", ".jpeg"):
            c_ext = tex_dir / (inc + ext)
            if c_ext.is_file():
                return c_ext.resolve()
    return None


def sync_figure_includes(
    workdir: str,
    tex_path: str,
    figure_manifest_path: Optional[str] = None,
    figure_mode: str = "auto",
) -> Dict[str, Any]:
    """Verify every \\includegraphics in paper.tex resolves cleanly under figures/final/ and matches manifest."""
    root = pathlib.Path(workdir).resolve()
    tex_file = _resolve_in_workdir(root, tex_path)
    assert tex_file is not None
    if not tex_file.is_file():
        return {"ok": False, "errors": [f"TeX source not found: {tex_file}"], "warnings": [], "includes": []}

    raw_tex = _strip_tex_comments(tex_file.read_text(encoding="utf-8", errors="ignore"))
    tex_dir = tex_file.parent
    final_dir = (root / "figures" / "final").resolve()

    errors: List[str] = []
    warnings: List[str] = []
    includes: List[Dict[str, Any]] = []

    matches = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", raw_tex)
    seen_basenames: set[str] = set()
    for raw_inc in matches:
        resolved = _resolve_graphic_path(tex_dir, raw_inc)
        in_final = False
        if resolved is None:
            errors.append(f"Dangling \\includegraphics path (file missing): '{raw_inc}'")
        else:
            try:
                resolved.relative_to(final_dir)
                in_final = True
            except ValueError:
                in_final = False
                warnings.append(
                    f"Included figure '{raw_inc}' resides outside figures/final/ ({resolved.name})"
                )
            seen_basenames.add(resolved.name.lower())
        includes.append({
            "raw": raw_inc,
            "resolved": str(resolved) if resolved else "",
            "exists": resolved is not None,
            "in_final_dir": in_final,
        })

    # Cross-check against figure_manifest.json + human approval lock
    man_file = _resolve_in_workdir(root, figure_manifest_path, "figure_manifest.json")
    manifest_entries: List[Dict[str, Any]] = []
    if man_file and man_file.is_file():
        mdata, merr = _read_json(man_file)
        if merr:
            errors.append(f"Corrupt figure_manifest.json: {merr}")
        else:
            raw_entries = mdata.get("figures", mdata) if isinstance(mdata, dict) else mdata
            if isinstance(raw_entries, list):
                manifest_entries = [e for e in raw_entries if isinstance(e, dict)]

        manifest_bases = {os.path.basename(str(e.get("file", ""))).lower() for e in manifest_entries if e.get("file")}
        unregistered = sorted(b for b in seen_basenames if b not in manifest_bases)
        unused = sorted(b for b in manifest_bases if b not in seen_basenames)
        if unregistered:
            errors.append(f"TeX includes figure(s) missing from figure_manifest.json: {unregistered}")
        if unused:
            warnings.append(f"figure_manifest.json lists figure(s) not included in TeX: {unused}")

        if figure_mode == "human":
            has_core_svg = any(
                e.get("source_type") == "schematic_svg" and e.get("core_schematic", True) is not False
                for e in manifest_entries
            )
            if has_core_svg:
                sel_file = root / "drafts" / "refs" / "user_selection.md"
                if not sel_file.is_file() or "awaiting_user_selection" in sel_file.read_text(encoding="utf-8", errors="ignore").lower():
                    errors.append(
                        "Human figure mode requires approved drafts/refs/user_selection.md before build."
                    )

    return {
        "ok": len(errors) == 0,
        "include_count": len(includes),
        "includes": includes,
        "errors": errors,
        "warnings": warnings,
    }


def compile_latex_twice(
    workdir: str,
    tex_path: str,
    template: str = "mcmthesis",
    timeout_sec: int = 120,
) -> Dict[str, Any]:
    """Compile paper.tex twice with `pdflatex -interaction=nonstopmode` and inspect .log."""
    root = pathlib.Path(workdir).resolve()
    tex_file = _resolve_in_workdir(root, tex_path)
    assert tex_file is not None
    if not tex_file.is_file():
        return {"ok": False, "errors": [f"TeX source not found: {tex_file}"], "warnings": [], "pdf_path": ""}

    pdflatex_exe = shutil.which("pdflatex")
    if not pdflatex_exe:
        return {"ok": False, "errors": ["pdflatex executable not found on PATH"], "warnings": [], "pdf_path": ""}

    warnings: List[str] = []
    errors: List[str] = []

    if template == "mcmthesis":
        local_cls = tex_file.parent / "mcmthesis.cls"
        kpse = shutil.which("kpsewhich")
        has_cls = local_cls.is_file()
        if not has_cls and kpse:
            kp = subprocess.run([kpse, "mcmthesis.cls"], capture_output=True, text=True, timeout=15)
            has_cls = kp.returncode == 0 and bool(kp.stdout.strip())
        if not has_cls:
            raw_src = _strip_tex_comments(tex_file.read_text(encoding="utf-8", errors="ignore"))
            if re.search(r"\\documentclass(?:\[[^\]]*\])?\{mcmthesis\}", raw_src):
                errors.append(
                    "Template 'mcmthesis' required by paper.tex but mcmthesis.cls was not found via kpsewhich or workdir "
                    "(install mcmthesis or explicitly use --template article fallback)."
                )
            else:
                warnings.append("Template 'mcmthesis' requested but mcmthesis.cls was not located via kpsewhich or local directory.")

    pass_results: List[Dict[str, Any]] = []
    for run_idx in (1, 2):
        t0 = time.monotonic()
        proc = subprocess.run(
            [pdflatex_exe, "-interaction=nonstopmode", tex_file.name],
            cwd=str(tex_file.parent),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
        )
        pass_results.append({
            "pass": run_idx,
            "returncode": proc.returncode,
            "duration_ms": int((time.monotonic() - t0) * 1000),
        })
        if proc.returncode != 0:
            errors.append(f"pdflatex pass {run_idx} exited with code {proc.returncode}")

    pdf_file = tex_file.with_suffix(".pdf")
    log_file = tex_file.with_suffix(".log")
    if not pdf_file.is_file() or pdf_file.stat().st_size == 0:
        errors.append(f"Expected compiled PDF missing or empty: {pdf_file}")

    severe_overfull: List[str] = []
    moderate_overfull: List[str] = []
    fatal_lines: List[str] = []
    if log_file.is_file():
        log_txt = log_file.read_text(encoding="utf-8", errors="ignore")
        for ln in log_txt.splitlines():
            if ln.startswith("! ") or "Emergency stop" in ln or "Fatal error occurred" in ln:
                fatal_lines.append(ln.strip())
        for om in re.finditer(r"Overfull \\hbox \((\d+(?:\.\d+)?)pt too wide\).*?lines?\s+(\d+(?:--\d+)?)", log_txt):
            pts = float(om.group(1))
            lno = om.group(2)
            if pts > 12.0:
                severe_overfull.append(f"{pts:.1f}pt@L{lno}")
            elif pts > 4.0:
                moderate_overfull.append(f"{pts:.1f}pt@L{lno}")
        if re.search(r"LaTeX Warning: Reference .* undefined", log_txt):
            errors.append("LaTeX log reports undefined cross-reference(s) after second pass.")
        if re.search(r"LaTeX Warning: Citation .* undefined", log_txt):
            errors.append("LaTeX log reports undefined citation(s) after second pass.")

    if fatal_lines:
        errors.append(f"Fatal LaTeX log error(s): {fatal_lines[:4]}")
    if severe_overfull:
        errors.append(f"Severe Overfull \\hbox (>12pt): {severe_overfull[:6]}")
    if moderate_overfull:
        warnings.append(f"Moderate Overfull \\hbox (4-12pt): {moderate_overfull[:6]}")

    return {
        "ok": len(errors) == 0,
        "template": template,
        "passes": pass_results,
        "pdf_path": str(pdf_file) if pdf_file.is_file() else "",
        "pdf_bytes": pdf_file.stat().st_size if pdf_file.is_file() else 0,
        "log_path": str(log_file) if log_file.is_file() else "",
        "severe_overfull": severe_overfull,
        "moderate_overfull": moderate_overfull,
        "errors": errors,
        "warnings": warnings,
    }


def render_contact_sheet(
    pdf_path: str,
    out_png: str,
    cols: int = 5,
    thumb_dpi: int = 72,
) -> Dict[str, Any]:
    """Render every page of the compiled PDF into a numbered thumbnail grid (`paper_contact.png`)."""
    pdf_file = pathlib.Path(pdf_path)
    if not pdf_file.is_file():
        return {"ok": False, "error": f"PDF not found for contact sheet: {pdf_file}", "out_png": ""}

    try:
        try:
            import pymupdf  # type: ignore
        except ImportError:
            import fitz as pymupdf  # type: ignore
        from PIL import Image, ImageDraw
    except ImportError as exc:
        return {"ok": False, "error": f"Missing pymupdf/Pillow dependency: {exc}", "out_png": ""}

    doc = pymupdf.open(str(pdf_file))
    n_pages = len(doc)
    if n_pages == 0:
        doc.close()
        return {"ok": False, "error": "Compiled PDF contains zero pages.", "out_png": ""}

    thumbs: List[Any] = []
    for idx in range(n_pages):
        pix = doc[idx].get_pixmap(dpi=thumb_dpi)
        mode = "RGBA" if pix.alpha else "RGB"
        img = Image.frombytes(mode, (pix.width, pix.height), pix.samples).convert("RGB")
        thumbs.append(img)
    doc.close()

    eff_cols = max(1, min(cols, n_pages))
    rows = int(math.ceil(n_pages / float(eff_cols)))
    cell_w = max(im.width for im in thumbs)
    cell_h = max(im.height for im in thumbs)
    pad = 16
    hdr_h = 24
    sheet_w = eff_cols * (cell_w + pad) + pad
    sheet_h = rows * (cell_h + hdr_h + pad) + pad

    sheet = Image.new("RGB", (sheet_w, sheet_h), (242, 245, 249))
    draw = ImageDraw.Draw(sheet)

    for idx, thumb in enumerate(thumbs):
        r, c = divmod(idx, eff_cols)
        x0 = pad + c * (cell_w + pad)
        y0 = pad + r * (cell_h + hdr_h + pad)
        draw.rectangle([x0 - 1, y0 + hdr_h - 1, x0 + cell_w + 1, y0 + hdr_h + cell_h + 1], outline=(148, 163, 184), width=1)
        draw.text((x0 + 4, y0 + 5), f"Page {idx + 1}", fill=(30, 58, 95))
        sheet.paste(thumb, (x0, y0 + hdr_h))

    out_file = pathlib.Path(out_png)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(str(out_file), format="PNG")

    return {
        "ok": True,
        "page_count": n_pages,
        "grid": f"{rows}x{eff_cols}",
        "dimensions_px": [sheet_w, sheet_h],
        "out_png": str(out_file),
    }


def _audit_registered_figures(
    root: pathlib.Path,
    man_file: Optional[pathlib.Path],
) -> Dict[str, Any]:
    if not man_file or not man_file.is_file():
        return {
            "ok": True,
            "status": "skipped_no_manifest",
            "audited": [],
            "errors": [],
            "warnings": ["figure_manifest.json not present; figure audit skipped."],
            "remediation_hints": [],
        }

    mdata, merr = _read_json(man_file)
    if merr or mdata is None:
        return {
            "ok": False,
            "status": "corrupt_manifest",
            "audited": [],
            "errors": [f"Cannot parse figure_manifest.json: {merr}"],
            "warnings": [],
            "remediation_hints": [],
        }

    entries = mdata.get("figures", mdata) if isinstance(mdata, dict) else mdata
    if not isinstance(entries, list):
        entries = []

    audit_script = SCRIPT_DIR / "render_and_audit_figure.py"
    audited: List[Dict[str, Any]] = []
    errors: List[str] = []
    remediation_hints: List[Dict[str, Any]] = []

    for ent in entries:
        if not isinstance(ent, dict) or not ent.get("file"):
            continue
        rel_f = str(ent["file"])
        stype = str(ent.get("source_type", "data_plot"))
        out_png = (root / rel_f).resolve() if not os.path.isabs(rel_f) else pathlib.Path(rel_f)
        ed_files = ent.get("editable_files") or []
        svg_src: Optional[pathlib.Path] = None
        for ef in ed_files:
            if str(ef).lower().endswith(".svg"):
                cand_svg = pathlib.Path(ef) if os.path.isabs(str(ef)) else (root / str(ef))
                if cand_svg.is_file():
                    svg_src = cand_svg.resolve()
                    break

        def _invoke_fig_audit(src_p: pathlib.Path, dst_p: pathlib.Path, gray_p: Optional[pathlib.Path] = None) -> Tuple[bool, List[str], str]:
            cmd = [sys.executable, str(audit_script), str(src_p), str(dst_p), "--print-cm", "15.8"]
            if gray_p is not None:
                cmd.extend(["--gray-out", str(gray_p)])
            proc = subprocess.run(
                cmd,
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            combined_txt = (proc.stdout + "\n" + proc.stderr).strip()
            fail_lines = [ln.strip() for ln in combined_txt.splitlines() if "[FAIL]" in ln]
            return proc.returncode == 0, fail_lines, combined_txt

        fails: List[str] = []
        last_combined = ""
        audited_svg = False

        if stype == "schematic_svg" and svg_src is not None:
            audited_svg = True
            ok_fig, fails, last_combined = _invoke_fig_audit(svg_src, out_png)
        elif stype == "data_plot" and svg_src is not None:
            audited_svg = True
            if out_png.is_file():
                tmp_png = out_png.parent / f"._{out_png.stem}_svgaudit.png"
                tmp_gray = out_png.parent / f"._{out_png.stem}_svgaudit_gray.png"
                try:
                    svg_ok, svg_fails, svg_comb = _invoke_fig_audit(svg_src, tmp_png, gray_p=tmp_gray)
                finally:
                    for tp in (tmp_png, tmp_gray):
                        if tp.is_file():
                            try:
                                tp.unlink()
                            except OSError:
                                pass
                png_ok, png_fails, png_comb = _invoke_fig_audit(out_png, out_png)
                ok_fig = svg_ok and png_ok
                fails = svg_fails + png_fails
                last_combined = (svg_comb + "\n" + png_comb).strip()
            else:
                ok_fig, fails, last_combined = _invoke_fig_audit(svg_src, out_png)
        else:
            if not out_png.is_file():
                msg = f"Registered figure file missing: {out_png}"
                errors.append(msg)
                audited.append({"file": rel_f, "source_type": stype, "audited_svg": False, "ok": False, "failures": [msg]})
                remediation_hints.append({
                    "file": rel_f,
                    "root_cause_bucket": "E",
                    "action": "Regenerate missing figure from script or update figure_manifest.json.",
                })
                continue
            ok_fig, fails, last_combined = _invoke_fig_audit(out_png, out_png)

        audited.append({"file": rel_f, "source_type": stype, "audited_svg": audited_svg, "ok": ok_fig, "failures": fails})
        if not ok_fig:
            errors.append(f"Figure audit failed for {rel_f}: {fails[:3] or [last_combined[-160:]]}")
            remediation_hints.append({
                "file": rel_f,
                "root_cause_bucket": "D",
                "defects": fails,
                "action": "Run 6-question defect-attribution remediation and patch generator script (never relax thresholds).",
            })

    return {
        "ok": len(errors) == 0,
        "status": "passed" if not errors else "failed",
        "audited_count": len(audited),
        "audited": audited,
        "errors": errors,
        "warnings": [],
        "remediation_hints": remediation_hints,
    }


def build_paper_pipeline(
    workdir: str,
    tex_path: str,
    track: str = "A",
    template: str = "mcmthesis",
    figure_mode: str = "auto",
    results_path: Optional[str] = None,
    verified_refs_path: Optional[str] = None,
    figure_manifest_path: Optional[str] = None,
    contest_year: Optional[int] = None,
    contest_month: Optional[int] = None,
    max_main_pages: int = 25,
    expect_memo: bool = False,
    skip_compile: bool = False,
    audit_figures: bool = True,
    emit_docx: bool = True,
    out_report: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute all 8 build, injection, visual contact-sheet, audit, and Word OMML gate stages."""
    t_start = time.monotonic()
    root = pathlib.Path(workdir).resolve()
    tex_file = _resolve_in_workdir(root, tex_path)
    assert tex_file is not None
    res_file = _resolve_in_workdir(root, results_path, "results.json")
    vref_file = _resolve_in_workdir(root, verified_refs_path, "verified_refs.json")
    fman_file = _resolve_in_workdir(root, figure_manifest_path, "figure_manifest.json")
    resolved_contest_year = (
        contest_year
        if (isinstance(contest_year, int) and not isinstance(contest_year, bool))
        else _detect_contest_year_from_tex(tex_file)
    )

    stages: Dict[str, Dict[str, Any]] = {}
    hard_errors: List[str] = []

    # Stage 1: validate_stage_artifacts.py (--strict-all + auto-detected --contest-year)
    t1 = time.monotonic()
    val_script = SCRIPT_DIR / "validate_stage_artifacts.py"
    if res_file or vref_file:
        if val_script.is_file():
            sym_file = _resolve_in_workdir(root, None, "artifacts/symbol_registry.json") or _resolve_in_workdir(root, None, "symbol_registry.json")
            default_res = (root / "results.json").resolve()
            default_vref = (root / "verified_refs.json").resolve()
            using_default_paths = (
                (res_file is None or res_file == default_res)
                and (vref_file is None or vref_file == default_vref)
            )
            cmd1 = [sys.executable, str(val_script)]
            if using_default_paths:
                cmd1.append(str(root))
            else:
                if res_file:
                    cmd1.extend(["--results", str(res_file)])
                if vref_file:
                    cmd1.extend(["--refs", str(vref_file)])
                if sym_file:
                    cmd1.extend(["--symbols", str(sym_file)])
                solver_cand = root / "code" / "solve_all.py"
                if solver_cand.is_file():
                    cmd1.extend(["--solver", str(solver_cand)])
            cmd1.append("--strict-all")
            if resolved_contest_year is not None:
                cmd1.extend(["--contest-year", str(resolved_contest_year)])
            if contest_month is not None:
                cmd1.extend(["--contest-month", str(contest_month)])
            p1 = subprocess.run(
                cmd1,
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=90,
            )
            st1_ok = p1.returncode == 0
            out1 = ((p1.stdout or "") + "\n" + (p1.stderr or "")).strip()
            fails1 = [ln.strip() for ln in out1.splitlines() if "[FAIL]" in ln]
            st1_errs = [] if st1_ok else (fails1 or [out1[-350:]])
            stages["1_stage_artifacts"] = {
                "ok": st1_ok,
                "hook": "validate_stage_artifacts.py",
                "strict_all": True,
                "contest_year": resolved_contest_year,
                "contest_month": contest_month,
                "stdout_tail": (p1.stdout or "").strip()[-240:],
                "duration_ms": int((time.monotonic() - t1) * 1000),
                "errors": st1_errs,
            }
        else:
            st1_errs = []
            checked = []
            for lbl, fp in (("results.json", res_file), ("verified_refs.json", vref_file)):
                if fp and fp.is_file():
                    val, err = _read_json(fp)
                    checked.append(lbl)
                    if err or val is None:
                        st1_errs.append(f"{lbl} invalid JSON: {err}")
            stages["1_stage_artifacts"] = {
                "ok": len(st1_errs) == 0,
                "hook": "builtin_fallback",
                "checked": checked,
                "duration_ms": int((time.monotonic() - t1) * 1000),
                "errors": st1_errs,
            }
    else:
        stages["1_stage_artifacts"] = {
            "ok": True,
            "status": "skipped_no_artifacts",
            "duration_ms": int((time.monotonic() - t1) * 1000),
            "errors": [],
        }
    if not stages["1_stage_artifacts"]["ok"]:
        hard_errors.extend(stages["1_stage_artifacts"].get("errors", []))

    # Stage 2: sync_results_to_latex.py (or built-in results_macros.tex fallback)
    t2 = time.monotonic()
    sync_script = SCRIPT_DIR / "sync_results_to_latex.py"
    macros_out = root / "results_macros.tex"
    if res_file and res_file.is_file():
        if sync_script.is_file():
            p2 = _run_stage_script_adaptive(
                sync_script,
                root,
                {
                    "--results": res_file,
                    "--emit-macros": macros_out,
                    "--check-tex": tex_file if tex_file.is_file() else None,
                    "--out": macros_out,
                    "--output": macros_out,
                },
            )
            st2_ok = p2.returncode == 0
            st2_errs = [] if st2_ok else [((p2.stdout or "") + "\n" + (p2.stderr or "")).strip()[-350:]]
            stages["2_sync_results"] = {
                "ok": st2_ok,
                "hook": "sync_results_to_latex.py",
                "macros_path": str(macros_out) if macros_out.is_file() else "",
                "stdout_tail": (p2.stdout or "").strip()[-240:],
                "duration_ms": int((time.monotonic() - t2) * 1000),
                "errors": st2_errs,
            }
        else:
            st2 = _sync_results_builtin(res_file, macros_out)
            st2["duration_ms"] = int((time.monotonic() - t2) * 1000)
            stages["2_sync_results"] = st2
    else:
        stages["2_sync_results"] = {
            "ok": True,
            "status": "skipped_no_results",
            "duration_ms": int((time.monotonic() - t2) * 1000),
            "errors": [],
        }
    if not stages["2_sync_results"]["ok"]:
        hard_errors.extend(stages["2_sync_results"].get("errors", []))

    # Stage 3: Figure audit via render_and_audit_figure.py
    t3 = time.monotonic()
    if audit_figures:
        st3 = _audit_registered_figures(root, fman_file)
    else:
        st3 = {"ok": True, "status": "skipped_by_flag", "errors": [], "warnings": []}
    st3["duration_ms"] = int((time.monotonic() - t3) * 1000)
    stages["3_figure_audit"] = st3
    if not st3["ok"]:
        hard_errors.extend(st3.get("errors", []))

    # Stage 4: Verify all \includegraphics paths exist in figures/final/
    t4 = time.monotonic()
    st4 = sync_figure_includes(
        workdir=str(root),
        tex_path=str(tex_file),
        figure_manifest_path=str(fman_file) if fman_file else None,
        figure_mode=figure_mode,
    )
    st4["duration_ms"] = int((time.monotonic() - t4) * 1000)
    stages["4_sync_includes"] = st4
    if not st4["ok"]:
        hard_errors.extend(st4.get("errors", []))

    # Stage 5: Dual-pass pdflatex compile
    t5 = time.monotonic()
    pdf_path = ""
    if skip_compile:
        cand_pdf = tex_file.with_suffix(".pdf")
        pdf_path = str(cand_pdf) if cand_pdf.is_file() else ""
        st5 = {"ok": True, "status": "skipped_by_flag", "pdf_path": pdf_path, "errors": [], "warnings": []}
    else:
        st5 = compile_latex_twice(str(root), str(tex_file), template=template)
        pdf_path = st5.get("pdf_path", "")
    st5["duration_ms"] = int((time.monotonic() - t5) * 1000)
    stages["5_compile_latex"] = st5
    if not st5["ok"]:
        hard_errors.extend(st5.get("errors", []))

    # Stage 6: Contact sheet rendering
    t6 = time.monotonic()
    if pdf_path and pathlib.Path(pdf_path).is_file():
        st6 = render_contact_sheet(pdf_path, str(root / "paper_contact.png"))
    else:
        st6 = {"ok": True, "status": "skipped_no_pdf", "out_png": ""}
    st6["duration_ms"] = int((time.monotonic() - t6) * 1000)
    stages["6_contact_sheet"] = st6
    if not st6["ok"]:
        hard_errors.append(st6.get("error", "Contact sheet generation failed"))

    # Stage 7: Full paper & PDF audit via audit_mcm_paper.py
    t7 = time.monotonic()
    audit_paper_py = SCRIPT_DIR / "audit_mcm_paper.py"
    audit_cmd = [sys.executable, str(audit_paper_py), str(tex_file), "--track", track.upper()]
    if pdf_path and pathlib.Path(pdf_path).is_file():
        audit_cmd.extend(["--pdf", pdf_path])
    if expect_memo:
        audit_cmd.append("--expect-memo")
    if res_file and res_file.is_file():
        audit_cmd.extend(["--results", str(res_file)])
    if vref_file and vref_file.is_file():
        audit_cmd.extend(["--verified-refs", str(vref_file)])
    if fman_file and fman_file.is_file():
        audit_cmd.extend(["--figure-manifest", str(fman_file)])
    if resolved_contest_year is not None:
        audit_cmd.extend(["--contest-year", str(resolved_contest_year)])
    audit_cmd.extend(["--max-main-pages", str(max_main_pages)])

    p7 = subprocess.run(
        audit_cmd,
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    out7 = (p7.stdout + "\n" + p7.stderr).strip()
    fails7 = [ln.strip() for ln in out7.splitlines() if "[FAIL]" in ln]
    warns7 = [ln.strip() for ln in out7.splitlines() if "[WARN]" in ln]
    st7 = {
        "ok": p7.returncode == 0,
        "returncode": p7.returncode,
        "contest_year": resolved_contest_year,
        "fail_count": len(fails7),
        "warn_count": len(warns7),
        "errors": fails7,
        "warnings": warns7,
        "duration_ms": int((time.monotonic() - t7) * 1000),
    }
    stages["7_paper_audit"] = st7
    if not st7["ok"]:
        hard_errors.extend(fails7 or [f"audit_mcm_paper.py exited {p7.returncode}"])

    # Stage 8 (Default-On Pass/Fail Gate): Editable Word (.docx) draft + OMML & pure-black check
    t8 = time.monotonic()
    docx_path = ""
    docx_script = SCRIPT_DIR / "export_docx_draft.py"
    if emit_docx and docx_script.is_file() and tex_file.is_file():
        aux_cand = tex_file.with_suffix(".aux")
        cmd8 = [sys.executable, str(docx_script), str(tex_file)]
        if aux_cand.is_file():
            cmd8.extend(["--aux", str(aux_cand)])
        p8 = subprocess.run(cmd8, cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
        cand_docx = tex_file.with_name(f"{tex_file.stem}_draft.docx")
        docx_path = str(cand_docx) if cand_docx.is_file() else ""
        st8_errs: List[str] = []
        st8_warns: List[str] = []
        omml_stats: Dict[str, Any] = {}
        if p8.returncode != 0 or not docx_path:
            st8_errs.append(((p8.stdout or "") + "\n" + (p8.stderr or "")).strip()[-350:] or "export_docx_draft.py failed")
        else:
            if str(SCRIPT_DIR) not in sys.path:
                sys.path.insert(0, str(SCRIPT_DIR))
            try:
                from audit_mcm_paper import audit_docx_draft
                expect_disp = _tex_has_display_equations(tex_file)
                de, dw, omml_stats = audit_docx_draft(docx_path, expect_display_eqs=expect_disp)
                st8_errs.extend(de)
                st8_warns.extend(dw)
            except Exception as exc:
                st8_errs.append(f"Failed running audit_docx_draft on {docx_path}: {exc}")
        st8_ok = (p8.returncode == 0 and bool(docx_path) and len(st8_errs) == 0)
        st8 = {
            "ok": st8_ok,
            "docx_path": docx_path,
            "omml_stats": omml_stats,
            "stdout_tail": (p8.stdout or "").strip()[-240:],
            "errors": st8_errs,
            "warnings": st8_warns,
            "duration_ms": int((time.monotonic() - t8) * 1000),
        }
        if not st8_ok:
            hard_errors.extend(st8_errs)
    elif emit_docx and tex_file.is_file() and not docx_script.is_file():
        st8 = {
            "ok": False,
            "docx_path": "",
            "errors": [f"export_docx_draft.py missing: {docx_script}"],
            "warnings": [],
            "duration_ms": int((time.monotonic() - t8) * 1000),
        }
        hard_errors.extend(st8["errors"])
    else:
        st8 = {"ok": True, "status": "skipped", "docx_path": "", "errors": [], "warnings": [], "duration_ms": 0}
    stages["8_docx_draft"] = st8

    passed = all(st.get("ok", False) for st in stages.values())
    report = {
        "passed": passed,
        "exit_code": 0 if passed else 1,
        "workdir": str(root),
        "tex_path": str(tex_file),
        "pdf_path": pdf_path,
        "docx_draft_path": docx_path,
        "contact_sheet": st6.get("out_png", ""),
        "track": track.upper(),
        "template": template,
        "contest_year": resolved_contest_year,
        "contest_month": contest_month,
        "max_main_pages": max_main_pages,
        "figure_mode": figure_mode,
        "total_duration_ms": int((time.monotonic() - t_start) * 1000),
        "error_count": len(hard_errors),
        "hard_errors": hard_errors,
        "stages": stages,
    }

    report_file = _resolve_in_workdir(root, out_report) if out_report else (root / "artifacts" / "build_report.json")
    assert report_file is not None
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["report_path"] = str(report_file)
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="One-click MCM/ICM paper build, figure verification, and gate runner.")
    ap.add_argument("--workdir", required=True, help="Paper project directory")
    ap.add_argument("--tex", default="paper.tex", help="LaTeX entry file (relative to workdir or absolute)")
    ap.add_argument("--track", default="A", choices=["A", "B", "C", "D", "E", "F"], help="MCM/ICM Problem Track")
    ap.add_argument("--template", default="mcmthesis", choices=["mcmthesis", "article"], help="LaTeX template class (default: mcmthesis; article fallback)")
    ap.add_argument("--figure-mode", default="auto", choices=["auto", "human"], help="Figure workflow mode")
    ap.add_argument("--results", default=None, help="Path to results.json")
    ap.add_argument("--verified-refs", default=None, help="Path to verified_refs.json")
    ap.add_argument("--figure-manifest", default=None, help="Path to figure_manifest.json")
    ap.add_argument("--contest-year", type=int, default=None, help="Optional 4-digit contest/manuscript year (auto-detected from paper.tex if omitted)")
    ap.add_argument("--contest-month", type=int, default=None, help="Optional contest month (1-12) for same-year pre-contest temporal gating")
    ap.add_argument("--max-main-pages", type=int, default=25, help="Maximum allowed main solution pages excluding post-cap References/AI Report (default: 25)")
    ap.add_argument("--expect-memo", action="store_true", help="Require standalone Memo/Letter/Article")
    ap.add_argument("--skip-compile", action="store_true", help="Skip pdflatex compilation")
    ap.add_argument("--skip-figure-audit", action="store_true", help="Skip per-figure render_and_audit_figure.py pass")
    ap.add_argument("--no-docx", action="store_true", help="Skip generating editable Word (.docx) draft")
    ap.add_argument("--report", default=None, help="Optional build report output path (default artifacts/build_report.json)")
    args = ap.parse_args()

    report = build_paper_pipeline(
        workdir=args.workdir,
        tex_path=args.tex,
        track=args.track,
        template=args.template,
        figure_mode=args.figure_mode,
        results_path=args.results,
        verified_refs_path=args.verified_refs,
        figure_manifest_path=args.figure_manifest,
        contest_year=args.contest_year,
        contest_month=args.contest_month,
        max_main_pages=args.max_main_pages,
        expect_memo=args.expect_memo,
        skip_compile=args.skip_compile,
        audit_figures=not args.skip_figure_audit,
        emit_docx=not args.no_docx,
        out_report=args.report,
    )

    print(
        f"[BUILD PIPELINE] track={report['track']} template={report['template']} "
        f"mode={report['figure_mode']} passed={report['passed']} "
        f"duration={report['total_duration_ms']}ms report={report['report_path']}"
    )
    for st_name, st_val in report["stages"].items():
        status_str = "PASS" if st_val.get("ok") else "FAIL"
        print(f"  [{status_str}] {st_name} ({st_val.get('duration_ms', 0)}ms)")
        for err in st_val.get("errors", [])[:4]:
            print(f"         ERR: {err}")
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
