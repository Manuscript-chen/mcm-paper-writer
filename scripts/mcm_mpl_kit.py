"""Publication-grade 600-DPI Matplotlib theme and Track A–F signature plot kit.

Part of the mcm-paper-writer skill.
Provides:
  - Cohesive track-specific muted academic color palettes (zero neon RGB)
  - Print-width geometry enforcement (min >= 7.5pt fonts at 15.8cm / 6.2in width)
  - Clean despine, crisp grids, automatic 600-DPI color + grayscale twin export
  - Signature multi-panel plot builders tailored to Tracks A–F
"""

import os
import warnings
from typing import Dict, List, Optional, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.gridspec import GridSpec
from matplotlib.ticker import MaxNLocator
from mpl_toolkits.mplot3d import proj3d
import numpy as np
from PIL import Image


def _register_matte_colormaps() -> None:
    """Register strictly non-neon (0% HSV neon) matte academic colormaps with clean grayscale steps."""
    specs = {
        "mcm_cividis": ["#1B3252", "#3F5B73", "#6B7C7E", "#999A7E", "#C4B48C", "#E2D5B5"],
        "mcm_teal_seq": ["#EEF3F2", "#C9DDD9", "#93BDB8", "#589594", "#2E6D75", "#1C4352"],
        "mcm_earth_div": ["#9C4A3B", "#BF7D69", "#DEBAAC", "#F2F0EB", "#B9D1C2", "#6A9B82", "#265947"],
        "mcm_rdbu_div": ["#214266", "#587EA1", "#A8C0D6", "#F2F3F5", "#DBB2AA", "#B3685B", "#8A352C"],
        "mcm_amber_seq": ["#F3EFE6", "#DECAA8", "#C49F6E", "#A37245", "#854B33", "#5E2B22"],
    }
    for name, colors in specs.items():
        cmap = LinearSegmentedColormap.from_list(name, colors, N=256)
        try:
            if name not in matplotlib.colormaps:
                matplotlib.colormaps.register(cmap, name=name)
        except Exception:
            try:
                plt.register_cmap(name=name, cmap=cmap)
            except Exception:
                pass


_register_matte_colormaps()

# ---------------------------------------------------------------------------
# Calibrated Academic Track Palettes (Muted Inks with Distinct Grayscale Steps)
# ---------------------------------------------------------------------------
TRACK_PALETTES: Dict[str, Dict[str, str]] = {
    "A": {
        "name": "mineral_mechanics",
        "primary": "#1D3557",     # Deep Slate Navy
        "secondary": "#457B9D",   # Steel Blue
        "accent": "#B54A3E",      # Muted Rust Brick
        "warm": "#C99A6B",        # Mineral Sand
        "neutral": "#5C6B73",     # Cool Slate
        "light": "#EBF0F5",       # Soft Ground
        "cmap_div": "mcm_rdbu_div",
        "cmap_seq": "mcm_cividis",
    },
    "B": {
        "name": "eco_governance",
        "primary": "#264653",     # Deep Slate Teal
        "secondary": "#2A6F4E",   # Forest Pine
        "accent": "#9C743C",      # Muted Matte Ochre
        "warm": "#B3583F",        # Muted Terracotta
        "neutral": "#6E947A",     # Soft Sage
        "light": "#F1F5F2",       # Soft Sage Tint
        "cmap_div": "mcm_earth_div",
        "cmap_seq": "mcm_teal_seq",
    },
    "C": {
        "name": "quantitative_editorial",
        "primary": "#1B3B6F",     # Oxford Navy
        "secondary": "#2E7D96",   # Muted Teal
        "accent": "#B08535",      # Antique Brass (non-neon)
        "warm": "#9E3B3B",        # Muted Crimson
        "positive": "#2E7454",    # Deep Sage (Delta +)
        "neutral": "#5B6770",     # Charcoal Slate
        "light": "#EEF2F7",       # Soft Blue-Gray
        "cmap_div": "mcm_rdbu_div",
        "cmap_seq": "mcm_teal_seq",
    },
    "D": {
        "name": "urban_infrastructure",
        "primary": "#1F3A52",     # Asphalt Navy
        "secondary": "#2A7F8E",   # Civic Teal
        "accent": "#9E6C38",      # Muted Signal Ochre
        "warm": "#A23B32",        # Alert Rust
        "neutral": "#7A8694",     # Concrete Gray
        "light": "#EDF1F5",       # Soft Concrete Tint
        "cmap_div": "mcm_rdbu_div",
        "cmap_seq": "mcm_amber_seq",
    },
    "E": {
        "name": "botanical_sustainability",
        "primary": "#1E4D3B",     # Deep Forest Pine
        "secondary": "#3D7A5E",   # Moss Sage
        "accent": "#9C713A",      # Matte Earth Ochre
        "warm": "#A84638",        # Clay Rust
        "neutral": "#586660",     # Cool Mineral Slate
        "light": "#EDF3EF",       # Soft Botanical Tint
        "cmap_div": "mcm_earth_div",
        "cmap_seq": "YlGn",
    },
    "F": {
        "name": "policy_governance",
        "primary": "#1B365D",     # Diplomatic Navy
        "secondary": "#3A6B8C",   # Policy Slate
        "accent": "#9E763B",      # Matte Institutional Amber
        "warm": "#9B3B48",        # Policy Burgundy
        "neutral": "#5A6570",     # Charcoal Parchment
        "light": "#F4F3EF",       # Warm Ivory Tint
        "cmap_div": "mcm_rdbu_div",
        "cmap_seq": "mcm_teal_seq",
    },
}


def get_palette(track: str) -> Dict[str, str]:
    key = track.strip().upper()
    if key not in TRACK_PALETTES:
        raise ValueError(f"Unknown track '{track}'. Expected A, B, C, D, E, or F.")
    return TRACK_PALETTES[key]


def hatch_negative_cells(
    ax: plt.Axes,
    data: np.ndarray,
    threshold: float = 0.0,
    hatch: str = "///",
    edgecolor: str = "#1A2228",
    alpha: float = 0.28,
) -> None:
    """Overlay crisp diagonal hatching on negative diverging-heatmap tiles for B&W grayscale clarity."""
    arr = np.asarray(data, dtype=float)
    nrows, ncols = arr.shape
    for r in range(nrows):
        for c in range(ncols):
            if np.isfinite(arr[r, c]) and arr[r, c] < threshold:
                rect = mpatches.Rectangle(
                    (c - 0.5, r - 0.5), 1.0, 1.0,
                    facecolor="none", edgecolor=edgecolor, hatch=hatch,
                    linewidth=0.35, alpha=alpha, zorder=4,
                )
                ax.add_patch(rect)


def apply_mcm_style(track: str = "A") -> Dict[str, str]:
    """Configure Matplotlib rcParams for crisp 600-DPI LaTeX publication figures."""
    _register_matte_colormaps()
    pal = get_palette(track)
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif", "Liberation Serif"],
        "mathtext.fontset": "stix",
        "font.size": 10.5,
        "axes.titlesize": 11.5,
        "axes.titleweight": "bold",
        "axes.titlepad": 7,
        "axes.labelsize": 10.5,
        "axes.labelcolor": "#1A2228",
        "axes.edgecolor": "#3C4650",
        "axes.linewidth": 0.85,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": "#8E99A4",
        "grid.linestyle": "--",
        "grid.linewidth": 0.55,
        "grid.alpha": 0.25,
        "xtick.labelsize": 9.8,
        "ytick.labelsize": 9.8,
        "xtick.color": "#2A323B",
        "ytick.color": "#2A323B",
        "xtick.direction": "out",
        "ytick.direction": "out",
        "legend.fontsize": 9.6,
        "legend.frameon": True,
        "legend.facecolor": "#FFFFFF",
        "legend.edgecolor": "#D0D7DE",
        "legend.framealpha": 0.92,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
        "svg.fonttype": "none",
        "savefig.dpi": 600,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.24,
    })
    return pal


def save_mcm_figure(
    fig: plt.Figure,
    out_png: str,
    gray_out: Optional[str] = None,
    dpi: int = 600,
    editable_dir: Optional[str] = None,
    export_editable: bool = True,
) -> Tuple[str, str]:
    """Save 600-DPI color PNG, grayscale twin, and editable SVG + PPTX bundle.

    When `export_editable` is True and `editable_dir` is omitted, automatically places
    editable `<stem>.svg` (live non-outlined text) and `<stem>.pptx` into the sibling
    `../editable/` directory whenever `out_png` resides under a `final/` folder.
    """
    abs_png = os.path.abspath(out_png)
    os.makedirs(os.path.dirname(abs_png), exist_ok=True)
    # 1. Draw FIRST so lazily-instantiated tick & colorbar Text artists exist in fig.findobj(Text)
    try:
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        tb = fig.get_tightbbox(renderer)
        tight_w_in = float(tb.width) if tb is not None and tb.width > 0 else float(fig.get_figwidth())
    except Exception:
        tight_w_in = float(fig.get_figwidth())

    has_3d_axes = any(getattr(ax_i, "name", "") == "3d" for ax_i in fig.axes)
    png_pad_in = 0.36 if has_3d_axes else 0.22
    svg_pad_extra = 0.36 if has_3d_axes else 0.24

    # Account for tight bbox_inches padding plus SVG viewBox padding (32 pt / 72 in)
    svg_pad_in = 2.0 * svg_pad_extra + (32.0 / 72.0)
    print_pt_w = (15.8 / 2.54) * 72.0
    is_wide_canvas = max(tight_w_in + svg_pad_in, float(fig.get_figwidth())) > 10.5
    if is_wide_canvas:
        warnings.warn(
            f"Figure canvas width ({max(tight_w_in + svg_pad_in, float(fig.get_figwidth())):.2f} in) exceeds 10.5 in; "
            "narrow figsize to <= 9.5 in for balanced LaTeX print proportions at 15.8 cm.",
            RuntimeWarning,
            stacklevel=2,
        )

    def _apply_font_floor(eff_w_in: float) -> bool:
        fig_w_cm = eff_w_in * 2.54
        print_scale = min(1.0, 15.8 / max(fig_w_cm, 1.0))
        min_req_pt = round(7.35 / max(print_scale, 0.25), 2)
        legend_cap_pt = 12.8 if is_wide_canvas else 15.5
        legend_texts = set()
        for ax_i in fig.axes:
            try:
                leg = ax_i.get_legend()
            except Exception:
                leg = None
            if leg is not None:
                for lt in leg.get_texts():
                    legend_texts.add(id(lt))
                if leg.get_title() is not None:
                    legend_texts.add(id(leg.get_title()))
        changed = False
        for txt_artist in fig.findobj(matplotlib.text.Text):
            if not txt_artist.get_visible() or not txt_artist.get_text().strip():
                continue
            try:
                cur_fs = float(txt_artist.get_fontsize())
                target_fs = min(min_req_pt, legend_cap_pt) if id(txt_artist) in legend_texts else min(min_req_pt, 16.0)
                if cur_fs < target_fs:
                    txt_artist.set_fontsize(target_fs)
                    changed = True
            except Exception:
                pass
        return changed

    if _apply_font_floor(tight_w_in + svg_pad_in):
        try:
            fig.canvas.draw()
            renderer2 = fig.canvas.get_renderer()
            tb2 = fig.get_tightbbox(renderer2)
            tight_w_in2 = float(tb2.width) if tb2 is not None and tb2.width > 0 else tight_w_in
            if tight_w_in2 > tight_w_in:
                _apply_font_floor(tight_w_in2 + svg_pad_in)
        except Exception:
            pass

    fig.savefig(abs_png, dpi=dpi, bbox_inches="tight", pad_inches=png_pad_in, facecolor="white")

    # Universal editable delivery for ALL self-made Matplotlib plots, maps, and annotated photos
    if export_editable:
        parent_dir = os.path.dirname(abs_png)
        stem_name = os.path.splitext(os.path.basename(abs_png))[0]
        if editable_dir is None and os.path.basename(parent_dir).lower() == "final":
            editable_dir = os.path.join(os.path.dirname(parent_dir), "editable")
        if editable_dir:
            os.makedirs(editable_dir, exist_ok=True)
            svg_out = os.path.join(editable_dir, f"{stem_name}.svg")
            pptx_out = os.path.join(editable_dir, f"{stem_name}.pptx")
            svg_ok = False
            try:
                import re as _re

                def _write_padded_svg() -> float:
                    fig.savefig(svg_out, format="svg", bbox_inches="tight", pad_inches=svg_pad_extra, facecolor="white")
                    raw_svg = open(svg_out, encoding="utf-8").read()
                    m_vb = _re.search(r'viewBox="([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)"', raw_svg)
                    if m_vb:
                        x0, y0, vw, vh = [float(v) for v in m_vb.groups()]
                        pad = 16.0
                        nx0, ny0, nvw, nvh = x0 - pad, y0 - pad, vw + 2 * pad, vh + 2 * pad
                        raw_svg = raw_svg.replace(m_vb.group(0), f'viewBox="{nx0:.2f} {ny0:.2f} {nvw:.2f} {nvh:.2f}"', 1)
                        raw_svg = _re.sub(r'width="[\d.]+pt"', f'width="{nvw:.2f}pt"', raw_svg, count=1)
                        raw_svg = _re.sub(r'height="[\d.]+pt"', f'height="{nvh:.2f}pt"', raw_svg, count=1)
                        open(svg_out, "w", encoding="utf-8").write(raw_svg)
                        return nvw
                    return 0.0

                nvw_pt = _write_padded_svg()
                if nvw_pt > 0.0:
                    exact_req_pt = round(7.25 * (nvw_pt / print_pt_w), 2)
                    if _apply_font_floor(nvw_pt / 72.0):
                        fig.savefig(abs_png, dpi=dpi, bbox_inches="tight", pad_inches=png_pad_in, facecolor="white")
                        _write_padded_svg()
                svg_ok = os.path.exists(svg_out)
            except Exception:
                pass
            try:
                from export_editable_bundle import export_plot_editable_pptx
                import matplotlib.image as _mimg
                import matplotlib.text as _mtext
                import matplotlib.lines as _mlines
                import matplotlib.patches as _mpatches
                import matplotlib.collections as _mcoll
                import matplotlib.legend as _mleg
                has_raster_bg = any(
                    getattr(im_a, "get_array", lambda: None)() is not None
                    and getattr(im_a.get_array(), "ndim", 0) == 3
                    for im_a in fig.findobj(_mimg.AxesImage)
                )
                bg_png_for_pptx = abs_png
                tmp_bg_png = None
                if has_raster_bg:
                    # Render a clean UNANNOTATED raster background layer so PPTX overlays are 100% editable
                    hidden = []
                    for artist in fig.findobj(
                        lambda o: isinstance(o, (_mtext.Text, _mlines.Line2D, _mpatches.Patch, _mcoll.Collection, _mleg.Legend))
                    ):
                        if artist.get_visible():
                            # Keep figure/axes patch backgrounds intact; hide annotation overlays
                            if artist is fig.patch or any(artist is ax.patch for ax in fig.axes):
                                continue
                            artist.set_visible(False)
                            hidden.append(artist)
                    for ax_i in fig.axes:
                        if getattr(ax_i, "name", "") == "3d":
                            for axis_3d in (ax_i.xaxis, ax_i.yaxis, ax_i.zaxis):
                                try:
                                    for tk in axis_3d.get_major_ticks():
                                        for sub in (tk.tick1line, tk.tick2line, tk.label1, tk.label2):
                                            if sub.get_visible():
                                                sub.set_visible(False)
                                                hidden.append(sub)
                                except Exception:
                                    pass
                            continue
                        for sp in getattr(ax_i, "spines", {}).values():
                            if sp.get_visible():
                                sp.set_visible(False)
                                hidden.append(sp)
                        for tk in list(ax_i.xaxis.get_major_ticks()) + list(ax_i.yaxis.get_major_ticks()):
                            for sub in (tk.tick1line, tk.tick2line, tk.label1, tk.label2):
                                if sub.get_visible():
                                    sub.set_visible(False)
                                    hidden.append(sub)
                    tmp_bg_png = os.path.join(editable_dir, f"._{stem_name}_clean_bg.png")
                    fig.savefig(tmp_bg_png, dpi=min(dpi, 300), bbox_inches="tight", pad_inches=0.22, facecolor="white")
                    for artist in hidden:
                        artist.set_visible(True)
                    bg_png_for_pptx = tmp_bg_png
                try:
                    export_plot_editable_pptx(
                        bg_png_for_pptx, pptx_out, fig=fig,
                        svg_path=svg_out if svg_ok else None,
                        is_raster_bg=has_raster_bg,
                    )
                finally:
                    if tmp_bg_png and os.path.exists(tmp_bg_png):
                        os.remove(tmp_bg_png)
            except Exception:
                pass

    plt.close(fig)
    if gray_out is None:
        stem, ext = os.path.splitext(abs_png)
        gray_out = f"{stem}_gray{ext}"
    os.makedirs(os.path.dirname(os.path.abspath(gray_out)), exist_ok=True)
    im = Image.open(abs_png).convert("L")
    im.save(gray_out, dpi=(dpi, dpi))
    return out_png, gray_out


# ===========================================================================
# TRACK A SIGNATURE BUILDERS (Continuous Physics & Mechanics)
# ===========================================================================
def plot_track_a_surface_evolution(
    X: np.ndarray,
    Y: np.ndarray,
    Z_list: Sequence[np.ndarray],
    panel_titles: Sequence[str],
    xlabel: str = "Step Length x (cm)",
    ylabel: str = "Step Depth y (cm)",
    cbar_label: str = "Wear Depth W (cm)",
    out_png: str = "fig_a_surface.png",
) -> Tuple[str, str]:
    """2x2 continuous contour-filled spatial field evolution with shared colorbar."""
    pal = apply_mcm_style("A")
    fig, axes = plt.subplots(2, 2, figsize=(6.3, 4.9), sharex=True, sharey=True)
    vmin = min(float(np.min(z)) for z in Z_list)
    vmax = max(float(np.max(z)) for z in Z_list)
    levels = np.linspace(vmin, vmax, 18)

    cf = None
    for idx, (ax, Z, title) in enumerate(zip(axes.flat, Z_list, panel_titles)):
        ax.spines["top"].set_visible(True)
        ax.spines["right"].set_visible(True)
        cf = ax.contourf(X, Y, Z, levels=levels, cmap=pal["cmap_seq"])
        cs = ax.contour(X, Y, Z, levels=6, colors="#1D3557", linewidths=0.55, alpha=0.55)
        ax.clabel(cs, inline=True, fontsize=7.2, fmt="%.1f")
        ax.set_title(title, fontsize=9.8, color=pal["primary"])
        if idx >= 2:
            ax.set_xlabel(xlabel)
        if idx % 2 == 0:
            ax.set_ylabel(ylabel)
        ax.grid(False)

    fig.subplots_adjust(right=0.86, wspace=0.14, hspace=0.26)
    cax = fig.add_axes([0.89, 0.14, 0.025, 0.72])
    cb = fig.colorbar(cf, cax=cax)
    cb.set_label(cbar_label, fontsize=9.2)
    cb.ax.tick_params(labelsize=8.2)
    return save_mcm_figure(fig, out_png)


def plot_track_a_fit_and_selection(
    x_obs: np.ndarray,
    y_obs: np.ndarray,
    x_fit: np.ndarray,
    y_fit: np.ndarray,
    y_low: np.ndarray,
    y_high: np.ndarray,
    k_vals: Sequence[int],
    bic_vals: Sequence[float],
    opt_k: int,
    left_labels: Tuple[str, str, str] = ("Cross-Section x (cm)", "Wear Depth (cm)", "(a) Empirical Profile & Model Fit"),
    right_labels: Tuple[str, str, str] = ("Number of Mixture Components k", "BIC Score", "(b) Model Complexity Selection"),
    out_png: str = "fig_a_fit_bic.png",
) -> Tuple[str, str]:
    """Dual-panel observed-vs-fitted physical profile + BIC/error selection curve."""
    pal = apply_mcm_style("A")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.85))

    ax1.scatter(x_obs, y_obs, s=22, color=pal["neutral"], alpha=0.72, label="Observed Data", zorder=3)
    ax1.plot(x_fit, y_fit, color=pal["primary"], lw=2.0, label="Fitted Model", zorder=4)
    ax1.fill_between(x_fit, y_low, y_high, color=pal["secondary"], alpha=0.22, label="95% Confidence Band")
    ax1.set_xlabel(left_labels[0])
    ax1.set_ylabel(left_labels[1])
    ax1.set_title(left_labels[2], color=pal["primary"])
    ax1.legend(loc="best", frameon=True)

    ax2.plot(k_vals, bic_vals, "-o", color=pal["secondary"], lw=1.8, ms=5.0, markerfacecolor="white", markeredgewidth=1.5)
    opt_idx = list(k_vals).index(opt_k)
    ax2.scatter([opt_k], [bic_vals[opt_idx]], s=80, color=pal["accent"], zorder=5, label=f"Optimal k = {opt_k}")
    ax2.axvline(opt_k, color=pal["accent"], ls="--", lw=1.1, alpha=0.75)
    ax2.set_xlabel(right_labels[0])
    ax2.set_ylabel(right_labels[1])
    ax2.set_title(right_labels[2], color=pal["primary"])
    ax2.legend(loc="best", frameon=True)

    fig.tight_layout(w_pad=2.0)
    return save_mcm_figure(fig, out_png)


def plot_track_a_mc_and_sensitivity(
    mc_samples: np.ndarray,
    ci_bounds: Tuple[float, float],
    sweep_x: np.ndarray,
    sweep_curves: Dict[str, np.ndarray],
    left_labels: Tuple[str, str, str] = ("Estimated Age (Years)", "Density", "(a) Monte Carlo Posterior Distribution"),
    right_labels: Tuple[str, str, str] = ("Lateral Position y (cm)", "Wear Depth (cm)", "(b) Parameter Sensitivity Sweep"),
    out_png: str = "fig_a_mc_sens.png",
) -> Tuple[str, str]:
    """Dual-panel Monte Carlo histogram with 95% CI + smooth physical parameter sweep."""
    pal = apply_mcm_style("A")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.85))

    mean_v = float(np.mean(mc_samples))
    ax1.hist(mc_samples, bins=28, density=True, color=pal["secondary"], alpha=0.58, edgecolor="white", lw=0.6)
    ax1.axvline(mean_v, color=pal["primary"], lw=2.0, label=f"Mean = {mean_v:.1f}")
    ax1.axvline(ci_bounds[0], color=pal["accent"], lw=1.3, ls="--", label=f"95% CI [{ci_bounds[0]:.1f}, {ci_bounds[1]:.1f}]")
    ax1.axvline(ci_bounds[1], color=pal["accent"], lw=1.3, ls="--")
    ax1.set_xlabel(left_labels[0])
    ax1.set_ylabel(left_labels[1])
    ax1.set_title(left_labels[2], color=pal["primary"])
    ax1.legend(loc="upper right", fontsize=7.8)

    line_styles = ["-", "--", "-.", ":"]
    colors = [pal["primary"], pal["secondary"], pal["accent"], pal["warm"]]
    for idx, (lbl, curve) in enumerate(sweep_curves.items()):
        ax2.plot(sweep_x, curve, ls=line_styles[idx % len(line_styles)], color=colors[idx % len(colors)], lw=1.8, label=lbl)
    ax2.set_xlabel(right_labels[0])
    ax2.set_ylabel(right_labels[1])
    ax2.set_title(right_labels[2], color=pal["primary"])
    ax2.legend(loc="best", fontsize=7.8)

    fig.tight_layout(w_pad=2.0)
    return save_mcm_figure(fig, out_png)


# ===========================================================================
# TRACK B SIGNATURE BUILDERS (Discrete Multi-Objective Optimization & Policy)
# ===========================================================================
def plot_track_b_pareto_frontier(
    obj_econ: np.ndarray,
    obj_env: np.ndarray,
    obj_soc: np.ndarray,
    opt_idx: int,
    labels: Tuple[str, str, str] = ("Economic Benefit (M USD)", "Environmental Index", "Social Welfare Score"),
    out_png: str = "fig_b_pareto.png",
) -> Tuple[str, str]:
    """1x2 crisp Pareto frontier panels color-coded by 3rd objective with knee star."""
    pal = apply_mcm_style("B")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.95))

    sc1 = ax1.scatter(obj_econ, obj_env, c=obj_soc, cmap=pal["cmap_seq"], s=26, alpha=0.88, edgecolors="none")
    ax1.scatter([obj_econ[opt_idx]], [obj_env[opt_idx]], s=130, marker="*", color=pal["warm"], edgecolors="#1A2228", lw=0.8, zorder=6, label="Pareto Knee Optimum")
    ax1.set_xlabel(labels[0])
    ax1.set_ylabel(labels[1])
    ax1.set_title("(a) Economic vs. Environmental Trade-Off", color=pal["primary"])
    ax1.legend(loc="best", fontsize=7.8)
    cb1 = fig.colorbar(sc1, ax=ax1, pad=0.03, fraction=0.05)
    cb1.set_label(labels[2], fontsize=8.0)
    cb1.ax.tick_params(labelsize=7.5)

    sc2 = ax2.scatter(obj_soc, obj_env, c=obj_econ, cmap="mcm_cividis", s=26, alpha=0.88, edgecolors="none")
    ax2.scatter([obj_soc[opt_idx]], [obj_env[opt_idx]], s=130, marker="*", color=pal["warm"], edgecolors="#1A2228", lw=0.8, zorder=6, label="Pareto Knee Optimum")
    ax2.set_xlabel(labels[2])
    ax2.set_ylabel(labels[1])
    ax2.set_title("(b) Social vs. Environmental Trade-Off", color=pal["primary"])
    ax2.legend(loc="best", fontsize=7.8)
    cb2 = fig.colorbar(sc2, ax=ax2, pad=0.03, fraction=0.05)
    cb2.set_label(labels[0], fontsize=8.0)
    cb2.ax.tick_params(labelsize=7.5)

    fig.tight_layout(w_pad=1.8)
    return save_mcm_figure(fig, out_png)


def plot_track_b_policy_dashboard(
    years: Sequence[str],
    visitors: Sequence[float],
    alloc_dict: Dict[str, Sequence[float]],
    env_idx: Sequence[float],
    sat_idx: Sequence[float],
    visitor_cap: Optional[float] = None,
    out_png: str = "fig_b_dashboard.png",
) -> Tuple[str, str]:
    """2x2 zero-collision policy trajectory & stacked fiscal expenditure dashboard."""
    pal = apply_mcm_style("B")
    fig, axes = plt.subplots(2, 2, figsize=(6.4, 4.7))
    x = np.arange(len(years))

    # (a) Visitors vs Carrying Cap
    ax = axes[0, 0]
    ax.plot(x, visitors, "-o", color=pal["primary"], lw=2.0, ms=5.5, label="Optimized Visitors")
    if visitor_cap is not None:
        ax.axhline(visitor_cap, color=pal["warm"], ls="--", lw=1.3, label=f"Cap = {visitor_cap:.2f}M")
    ax.set_xticks(x); ax.set_xticklabels(years)
    ax.set_ylabel("Annual Visitors (Millions)")
    ax.set_title("(a) Controlled Visitor Trajectory", color=pal["primary"])
    ax.legend(loc="best", fontsize=7.8)

    # (b) Stacked Fiscal Expenditure Allocation
    ax = axes[0, 1]
    colors = [pal["secondary"], pal["primary"], pal["accent"], pal["neutral"]]
    bottom = np.zeros(len(years))
    for i, (cat, vals) in enumerate(alloc_dict.items()):
        arr = np.asarray(vals, dtype=float)
        ax.bar(x, arr, bottom=bottom, width=0.56, color=colors[i % len(colors)], edgecolor="white", lw=0.6, label=cat)
        bottom += arr
    ax.set_xticks(x); ax.set_xticklabels(years)
    ax.set_ylabel("Expenditure (Million USD)")
    ax.set_title("(b) Fiscal Reinvestment Allocation", color=pal["primary"])
    ax.legend(loc="upper left", fontsize=7.3, ncol=2)

    # (c) Environmental Quality Index
    ax = axes[1, 0]
    ax.bar(x, env_idx, width=0.52, color=pal["secondary"], alpha=0.85, edgecolor=pal["primary"], lw=0.7)
    for xi, v in zip(x, env_idx):
        ax.text(xi, v + 0.015 * max(env_idx), f"{v:.3f}", ha="center", va="bottom", fontsize=7.6, color="#1A2228")
    ax.set_xticks(x); ax.set_xticklabels(years)
    ax.set_ylabel("Environmental Quality Index")
    ax.set_ylim(0, max(env_idx) * 1.18)
    ax.set_title("(c) Ecological Recovery Trajectory", color=pal["primary"])

    # (d) Resident Satisfaction
    ax = axes[1, 1]
    ax.plot(x, sat_idx, "-s", color=pal["accent"], lw=2.0, ms=5.5)
    ax.fill_between(x, min(sat_idx) * 0.96, sat_idx, color=pal["accent"], alpha=0.14)
    ax.set_xticks(x); ax.set_xticklabels(years)
    ax.set_ylabel("Resident Satisfaction Index")
    ax.set_title("(d) Community Satisfaction Trend", color=pal["primary"])

    fig.tight_layout(h_pad=1.5, w_pad=1.6)
    return save_mcm_figure(fig, out_png)


def plot_track_b_synergy_and_tornado(
    x_grid: np.ndarray,
    y_grid: np.ndarray,
    Z_matrix: np.ndarray,
    param_names: Sequence[str],
    low_deltas: Sequence[float],
    high_deltas: Sequence[float],
    hm_labels: Tuple[str, str, str] = ("Tax Rate (%)", "Env. Investment Share", "Composite Utility"),
    out_png: str = "fig_b_synergy_tornado.png",
) -> Tuple[str, str]:
    """2D policy lever synergy heatmap + OAT sensitivity tornado bar chart."""
    pal = apply_mcm_style("B")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.95), gridspec_kw={"width_ratios": [1.15, 1.0]})

    ax1.spines["top"].set_visible(True); ax1.spines["right"].set_visible(True)
    im = ax1.contourf(x_grid, y_grid, Z_matrix, levels=14, cmap=pal["cmap_seq"])
    cs = ax1.contour(x_grid, y_grid, Z_matrix, levels=6, colors="#1A2228", linewidths=0.55, alpha=0.6)
    ax1.clabel(cs, inline=True, fontsize=7.2, fmt="%.2f")
    ax1.set_xlabel(hm_labels[0]); ax1.set_ylabel(hm_labels[1])
    ax1.set_title("(a) Policy Lever Synergy Surface", color=pal["primary"])
    ax1.grid(False)
    cb = fig.colorbar(im, ax=ax1, pad=0.03, fraction=0.05)
    cb.set_label(hm_labels[2], fontsize=8.0)
    cb.ax.tick_params(labelsize=7.5)

    y_pos = np.arange(len(param_names))
    ax2.barh(y_pos, high_deltas, height=0.52, color=pal["secondary"], label="+10% Perturbation")
    ax2.barh(y_pos, low_deltas, height=0.52, color=pal["warm"], label="-10% Perturbation")
    ax2.plot([0, 0], [-0.45, len(param_names) - 0.55], color="#1A2228", lw=0.9)
    ax2.set_yticks(y_pos); ax2.set_yticklabels(param_names)
    ax2.set_ylim(-0.6, len(param_names) + 0.55)
    ax2.set_xlabel("Output Change (%)")
    ax2.set_title("(b) Local Sensitivity Tornado", color=pal["primary"])
    ax2.legend(loc="upper center", ncol=2, fontsize=7.6, columnspacing=0.9, handlelength=1.4)

    fig.tight_layout(w_pad=1.8)
    return save_mcm_figure(fig, out_png)


# ===========================================================================
# TRACK C SIGNATURE BUILDERS (Data Insights, Forecasting, Causal Inference)
# ===========================================================================
def plot_track_c_eda_diagnostic(
    values: np.ndarray,
    group_labels: Sequence[str],
    group_counts: Sequence[float],
    left_labels: Tuple[str, str, str] = ("Target Metric Value", "Frequency", "(a) Empirical Skewness & Tail"),
    right_labels: Tuple[str, str, str] = ("Regime / Category", "Share (%)", "(b) Structural Zero / Class Share"),
    out_png: str = "fig_c_eda.png",
) -> Tuple[str, str]:
    """Dual-panel EDA distribution & structural imbalance diagnostic."""
    pal = apply_mcm_style("C")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.85))
    ax1.hist(values, bins=24, color=pal["primary"], alpha=0.78, edgecolor="white", lw=0.6)
    ax1.axvline(float(np.median(values)), color=pal["accent"], ls="--", lw=1.6, label=f"Median = {np.median(values):.1f}")
    ax1.axvline(float(np.mean(values)), color=pal["warm"], ls="-.", lw=1.6, label=f"Mean = {np.mean(values):.1f}")
    ax1.set_xlabel(left_labels[0]); ax1.set_ylabel(left_labels[1])
    ax1.set_title(left_labels[2], color=pal["primary"])
    ax1.legend(loc="upper right", fontsize=7.8)

    x = np.arange(len(group_labels))
    bar_cols = [pal["primary"], pal["secondary"], pal["accent"], pal["neutral"]]
    bars = ax2.bar(x, group_counts, width=0.54, color=[bar_cols[i % len(bar_cols)] for i in range(len(x))], edgecolor="white")
    for b, v in zip(bars, group_counts):
        ax2.text(b.get_x() + b.get_width() / 2.0, v + max(group_counts) * 0.025, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax2.set_xticks(x); ax2.set_xticklabels(group_labels, fontsize=8.2)
    ax2.set_ylim(0, max(group_counts) * 1.18)
    ax2.set_xlabel(right_labels[0]); ax2.set_ylabel(right_labels[1])
    ax2.set_title(right_labels[2], color=pal["primary"])
    fig.tight_layout(w_pad=1.8)
    return save_mcm_figure(fig, out_png)


def plot_track_c_forecast_ci(
    entities: Sequence[str],
    gold_pred: Sequence[float],
    other_pred: Sequence[float],
    ci_low: Sequence[float],
    ci_high: Sequence[float],
    deltas: Sequence[int],
    title: str = "Projected Medal Counts with 95% Credible Intervals",
    out_png: str = "fig_c_forecast_ci.png",
) -> Tuple[str, str]:
    """Signature Track C ranked forecast bar + hatched 95% CI band + delta annotations."""
    pal = apply_mcm_style("C")
    fig, ax = plt.subplots(figsize=(6.4, 3.4))

    x = np.arange(len(entities))
    g = np.asarray(gold_pred, dtype=float)
    o = np.asarray(other_pred, dtype=float)
    tot = g + o

    ax.bar(x, g, width=0.58, color=pal["accent"], edgecolor="white", lw=0.5, label="Gold Medals")
    ax.bar(x, o, bottom=g, width=0.58, color="#B8C4D0", edgecolor="white", lw=0.5, label="Silver & Bronze")
    ax.fill_between(x, ci_low, ci_high, color=pal["primary"], alpha=0.14, hatch="///", edgecolor=pal["primary"], lw=0.4, label="95% Credible Interval")
    ax.plot(x, tot, "-o", color=pal["primary"], lw=1.7, ms=3.8, label="Total Forecast")

    ymax = max(ci_high) * 1.18
    for xi, hi, d in zip(x, ci_high, deltas):
        if d > 0:
            col, txt = pal["positive"], f"+{d}"
        elif d < 0:
            col, txt = pal["warm"], f"{d}"
        else:
            col, txt = pal["neutral"], "0"
        ax.text(xi, hi + ymax * 0.025, txt, ha="center", va="bottom", fontsize=7.6, fontweight="bold", color=col)

    ax.set_xticks(x)
    ax.set_xticklabels(entities, rotation=32, ha="right", fontsize=8.2)
    ax.set_ylabel("Projected Medal Count")
    ax.set_ylim(0, ymax)
    ax.set_title(title, color=pal["primary"])
    ax.legend(loc="upper right", ncol=2, fontsize=7.8)
    fig.tight_layout()
    return save_mcm_figure(fig, out_png)


def plot_track_c_model_bakeoff(
    y_true: np.ndarray,
    preds_dict: Dict[str, np.ndarray],
    metrics_dict: Dict[str, Tuple[float, float]],
    out_png: str = "fig_c_bakeoff.png",
) -> Tuple[str, str]:
    """2x2 actual-vs-predicted model bake-off parity grid with RMSE and R^2 badges."""
    pal = apply_mcm_style("C")
    names = list(preds_dict.keys())[:4]
    fig, axes = plt.subplots(2, 2, figsize=(6.3, 4.7), sharex=True, sharey=True)
    lim = max(float(np.max(y_true)), max(float(np.max(v)) for v in preds_dict.values())) * 1.06

    colors = [pal["neutral"], pal["secondary"], pal["accent"], pal["primary"]]
    for idx, (ax, name) in enumerate(zip(axes.flat, names)):
        yp = preds_dict[name]
        rmse, r2 = metrics_dict[name]
        ax.plot([0, lim], [0, lim], "--", color="#6C757D", lw=1.0, alpha=0.8)
        ax.scatter(y_true, yp, s=22, color=colors[idx % len(colors)], alpha=0.78, edgecolors="white", lw=0.4)
        add_frameless_note(
            ax, 0.05, 0.94,
            f"RMSE = {rmse:.2f}\n$R^2$ = {r2:.3f}",
            color="#2B3640", fontsize=8.3, ha="left", va="top",
        )
        ax.set_title(f"({chr(97+idx)}) {name}", color=pal["primary"], fontsize=9.8)
        ax.set_xlim(0, lim); ax.set_ylim(0, lim)
        if idx >= 2:
            ax.set_xlabel("Actual Count")
        if idx % 2 == 0:
            ax.set_ylabel("Predicted Count")

    fig.tight_layout(h_pad=1.2, w_pad=1.2)
    return save_mcm_figure(fig, out_png)


def plot_track_c_changepoint_and_heatmap(
    years: Sequence[int],
    raw_series: Sequence[float],
    smooth_series: Sequence[float],
    cp_year: int,
    tenure_span: Tuple[int, int],
    heat_matrix: np.ndarray,
    row_labels: Sequence[str],
    col_labels: Sequence[str],
    out_png: str = "fig_c_cp_heatmap.png",
) -> Tuple[str, str]:
    """Dual-panel Bayesian change-point trajectory + Country x Sport RCA heatmap."""
    pal = apply_mcm_style("C")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.95), gridspec_kw={"width_ratios": [1.1, 1.0]})

    ax1.axvspan(tenure_span[0], tenure_span[1], color=pal["accent"], alpha=0.16, label="Coach Tenure")
    ax1.plot(years, raw_series, "--o", color=pal["neutral"], lw=1.2, ms=3.5, alpha=0.75, label="Observed Score")
    ax1.plot(years, smooth_series, "-s", color=pal["primary"], lw=2.0, ms=4.2, label="Smoothed Series")
    ax1.axvline(cp_year, color=pal["warm"], ls="-.", lw=1.5, label=f"Change-Point ({cp_year})")
    ax1.set_xlabel("Olympic Year"); ax1.set_ylabel("Weighted Medal Score")
    ax1.set_title("(a) Bayesian Change-Point Detection", color=pal["primary"])
    ax1.legend(loc="upper left", fontsize=7.4)

    ax2.spines["top"].set_visible(True); ax2.spines["right"].set_visible(True)
    im = ax2.imshow(heat_matrix, cmap=pal["cmap_seq"], aspect="auto")
    ax2.set_xticks(np.arange(len(col_labels)))
    ax2.set_xticklabels(col_labels, rotation=30, ha="right", fontsize=7.8)
    ax2.set_yticks(np.arange(len(row_labels)))
    ax2.set_yticklabels(row_labels, fontsize=8.0)
    for r in range(heat_matrix.shape[0]):
        for c in range(heat_matrix.shape[1]):
            v = heat_matrix[r, c]
            txt_c = "white" if v > 0.65 * np.max(heat_matrix) else "#1A2228"
            ax2.text(c, r, f"{v:.2f}", ha="center", va="center", fontsize=7.2, color=txt_c)
    ax2.set_title("(b) Sport Comparative Advantage (RCA)", color=pal["primary"])
    ax2.grid(False)
    cb = fig.colorbar(im, ax=ax2, pad=0.03, fraction=0.05)
    cb.ax.tick_params(labelsize=7.5)

    fig.tight_layout(w_pad=1.6)
    return save_mcm_figure(fig, out_png)


# ===========================================================================
# TRACK D SIGNATURE BUILDERS (Multi-Layer Networks, Disruption & Equity)
# ===========================================================================
def plot_track_d_network_disruption(
    pos: Dict[int, Tuple[float, float]],
    edges: Sequence[Tuple[int, int]],
    load_pre: Sequence[float],
    load_post: Sequence[float],
    severed_edge: Tuple[int, int],
    node_labels: Optional[Dict[int, str]] = None,
    out_png: str = "fig_d_network.png",
) -> Tuple[str, str]:
    """Side-by-side Pre- vs Post-Disruption weighted spatial traffic network map."""
    pal = apply_mcm_style("D")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 3.05))
    cmap = plt.get_cmap(pal["cmap_seq"])
    vmax = max(max(load_pre), max(load_post), 1.0)

    for panel_idx, (ax, loads, title) in enumerate([
        (ax1, load_pre, "(a) Baseline Network Load"),
        (ax2, load_post, "(b) Post-Disruption Flow Redistribution"),
    ]):
        ax.set_facecolor("#F7F9FB")
        ax.spines["top"].set_visible(True); ax.spines["right"].set_visible(True)
        ax.grid(False)
        for (u, v), w in zip(edges, loads):
            x1, y1 = pos[u]; x2, y2 = pos[v]
            if panel_idx == 1 and ((u, v) == severed_edge or (v, u) == severed_edge):
                ax.plot([x1, x2], [y1, y2], ls=":", color=pal["warm"], lw=2.0, zorder=2)
                mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
                ax.scatter([mx], [my], marker="x", s=70, color=pal["warm"], lw=2.2, zorder=5)
                continue
            norm_w = np.clip(w / vmax, 0.08, 1.0)
            ax.plot([x1, x2], [y1, y2], color=cmap(norm_w), lw=1.0 + 3.2 * norm_w, solid_capstyle="round", zorder=2)
        xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
        ax.scatter(xs, ys, s=42, color=pal["primary"], edgecolors="white", lw=0.8, zorder=4)
        if node_labels:
            for nid, lbl in node_labels.items():
                px, py = pos[nid]
                ax.text(px, py + 0.04 * (max(ys) - min(ys) + 1e-6), lbl, fontsize=7.4, ha="center", color="#1A2228", fontweight="bold")
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(title, color=pal["primary"], fontsize=9.8)

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0, vmax=vmax))
    sm.set_array([])
    fig.subplots_adjust(right=0.88, wspace=0.10)
    cax = fig.add_axes([0.90, 0.16, 0.022, 0.68])
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label("Utilization Ratio (f/C)", fontsize=8.5)
    cb.ax.tick_params(labelsize=7.8)
    return save_mcm_figure(fig, out_png)


def plot_track_d_equity_and_impact(
    kpis: Sequence[str],
    pre_vals: Sequence[float],
    post_vals: Sequence[float],
    pct_deltas: Sequence[float],
    pop_share: np.ndarray,
    lorenz_pre: np.ndarray,
    lorenz_post: np.ndarray,
    gini_pre: float,
    gini_post: float,
    out_png: str = "fig_d_equity_impact.png",
) -> Tuple[str, str]:
    """Dual-panel Pre/Post KPI horizontal bar deltas + Lorenz-Gini equity curve."""
    pal = apply_mcm_style("D")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.95), gridspec_kw={"width_ratios": [1.15, 1.0]})

    y = np.arange(len(kpis))
    h = 0.34
    # Normalize each KPI to Pre = 100 for clean cross-unit visual comparison while labeling exact delta %
    pre_norm = np.ones(len(kpis)) * 100.0
    post_norm = [100.0 * (po / pr) if pr != 0 else 100.0 for pr, po in zip(pre_vals, post_vals)]
    ax1.barh(y + h / 2, pre_norm, height=h, color=pal["primary"], alpha=0.85, label="Pre-Intervention")
    ax1.barh(y - h / 2, post_norm, height=h, color=pal["secondary"], alpha=0.90, label="Post-Intervention")
    xmax = max(max(post_norm), 115.0) * 1.24
    for yi, pn, dp in zip(y, post_norm, pct_deltas):
        sign = "+" if dp > 0 else ""
        ax1.text(pn + 2.5, yi - h / 2, f"{sign}{dp:.1f}%", va="center", fontsize=7.8, fontweight="bold", color=pal["primary"])
    ax1.set_yticks(y); ax1.set_yticklabels(kpis, fontsize=8.3)
    ax1.set_xlim(0, xmax)
    ax1.set_xlabel("Relative Index (Baseline = 100)")
    ax1.set_title("(a) Multimodal KPI Impact", color=pal["primary"])
    ax1.legend(loc="lower right", fontsize=7.6)

    ax2.plot([0, 1], [0, 1], "--", color="#6C757D", lw=1.0, label="Perfect Equity")
    ax2.plot(pop_share, lorenz_pre, color=pal["warm"], lw=1.8, label=f"Pre (Gini = {gini_pre:.2f})")
    ax2.plot(pop_share, lorenz_post, color=pal["secondary"], lw=2.0, label=f"Post (Gini = {gini_post:.2f})")
    ax2.fill_between(pop_share, lorenz_pre, lorenz_post, color=pal["secondary"], alpha=0.16)
    ax2.set_xlabel("Cumulative Population Share")
    ax2.set_ylabel("Cumulative Accessibility Share")
    ax2.set_title("(b) Accessibility Equity Improvement", color=pal["primary"])
    ax2.legend(loc="upper left", fontsize=7.6)

    fig.tight_layout(w_pad=1.6)
    return save_mcm_figure(fig, out_png)


def plot_track_d_threshold_and_recovery(
    ratio_x: np.ndarray,
    delay_y: np.ndarray,
    crit_x: float,
    months: np.ndarray,
    eff_curve: np.ndarray,
    out_png: str = "fig_d_threshold_recovery.png",
) -> Tuple[str, str]:
    """Dual-panel congestion phase-transition curve + post-disruption recovery trajectory."""
    pal = apply_mcm_style("D")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.85))

    ax1.plot(ratio_x, delay_y, color=pal["primary"], lw=2.1)
    ax1.axvline(crit_x, color=pal["warm"], ls="--", lw=1.4, label=f"Critical Threshold ({crit_x:.2f})")
    ax1.axvspan(crit_x, float(np.max(ratio_x)), color=pal["warm"], alpha=0.12, label="Congestion Regime")
    ax1.set_xlabel("Capacity Utilization / Lane Share")
    ax1.set_ylabel("Marginal Travel Delay Factor")
    ax1.set_title("(a) Nonlinear Phase Transition", color=pal["primary"])
    ax1.legend(loc="upper left", fontsize=7.6)

    ax2.plot(months, eff_curve, "-o", color=pal["secondary"], lw=2.0, ms=4.2)
    ax2.axhline(1.0, color=pal["neutral"], ls=":", lw=1.1, label="Pre-Disruption Baseline")
    ax2.fill_between(months, eff_curve, 1.0, where=(eff_curve < 1.0), color=pal["accent"], alpha=0.16, label="Temporary Deficit")
    ax2.set_xlabel("Months After Intervention Start")
    ax2.set_ylabel("Normalized Network Efficiency")
    ax2.set_title("(b) Construction & Recovery Dynamics", color=pal["primary"])
    ax2.legend(loc="lower right", fontsize=7.6)

    fig.tight_layout(w_pad=1.8)
    return save_mcm_figure(fig, out_png)


def plot_track_d_cluster_and_bars(
    coords: np.ndarray,
    cluster_ids: Sequence[int],
    hub_indices: Sequence[int],
    categories: Sequence[str],
    pre_counts: Sequence[float],
    post_counts: Sequence[float],
    left_title: str = "(a) Spatial Hub Clustering & Priority Nodes",
    right_title: str = "(b) Pre- vs. Post-Upgrade Corridor Metrics",
    right_xlabel: str = "Conflict / Delay Metric",
    out_png: str = "fig_d_cluster_bars.png",
) -> Tuple[str, str]:
    """Track D spatial cluster scatter with highlighted priority hubs + clean 2D horizontal paired bars."""
    pal = apply_mcm_style("D")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 2.95), gridspec_kw={"width_ratios": [1.05, 1.05]})

    cl_colors = [pal["primary"], pal["secondary"], pal["accent"], pal["warm"], pal["neutral"]]
    uniq = sorted(set(cluster_ids))
    c_arr = np.asarray(cluster_ids)
    for idx, cid in enumerate(uniq):
        m = c_arr == cid
        ax1.scatter(coords[m, 0], coords[m, 1], s=24, color=cl_colors[idx % len(cl_colors)], alpha=0.78, edgecolors="white", lw=0.4, label=f"Cluster {cid + 1}")
    hub_pts = coords[list(hub_indices)]
    ax1.scatter(hub_pts[:, 0], hub_pts[:, 1], s=115, marker="*", color=pal["warm"], edgecolors="#1A2228", lw=0.7, zorder=6, label="Priority Hubs")
    ax1.set_xlabel("Spatial Easting (km)"); ax1.set_ylabel("Spatial Northing (km)")
    ax1.set_title(left_title, color=pal["primary"])
    ax1.legend(loc="upper left", fontsize=7.4, ncol=1, framealpha=0.92)

    y = np.arange(len(categories))
    h = 0.35
    ax2.barh(y + h / 2, pre_counts, height=h, color=pal["primary"], alpha=0.86, label="Pre-Upgrade")
    ax2.barh(y - h / 2, post_counts, height=h, color=pal["secondary"], alpha=0.90, label="Post-Upgrade")
    xmax = max(max(pre_counts), max(post_counts)) * 1.28
    for yi, pv in zip(y, post_counts):
        ax2.text(pv + xmax * 0.02, yi - h / 2, f"{pv:.1f}", va="center", fontsize=7.8, fontweight="bold", color=pal["primary"])
    ax2.set_yticks(y); ax2.set_yticklabels(categories, fontsize=8.2)
    ax2.set_xlim(0, xmax)
    ax2.set_xlabel(right_xlabel)
    ax2.set_title(right_title, color=pal["primary"])
    ax2.legend(loc="upper right", fontsize=7.6)

    fig.tight_layout(w_pad=1.6)
    return save_mcm_figure(fig, out_png)


def place_callout_clear(
    ax: plt.Axes,
    text: str,
    xy: Tuple[float, float],
    xytext: Tuple[float, float],
    color: str = "#2B3640",
    framed: bool = False,
    ha: str = "left",
    va: str = "center",
    fontsize: float = 8.4,
) -> None:
    """Place an offset annotation cleanly in open whitespace with a subtle slate leader.

    Defaults to frameless direct text (`framed=False`) without an enclosing rectangle.
    When `framed=True` is explicitly requested, draws a whisper-quiet slate hairline card.
    """
    bbox_kw = (
        dict(boxstyle="round,pad=0.28", fc="#FFFFFF", ec="#CBD5E1", lw=0.65, alpha=0.92)
        if framed
        else None
    )
    ax.annotate(
        text,
        xy=xy,
        xytext=xytext,
        textcoords="axes fraction",
        fontsize=fontsize,
        fontweight="semibold",
        color=color,
        ha=ha,
        va=va,
        bbox=bbox_kw,
        arrowprops=dict(arrowstyle="->", color="#4A5568", lw=0.85, shrinkA=2, shrinkB=4),
        zorder=8,
    )


def add_frameless_note(
    ax: plt.Axes,
    x: float,
    y: float,
    text: str,
    color: str = "#334155",
    fontsize: float = 8.2,
    ha: str = "left",
    va: str = "top",
) -> None:
    """Place brief contextual equations or statistics directly in open axes whitespace without a box."""
    if getattr(ax, "name", "") == "3d":
        ax.text2D(
            x, y, text,
            transform=ax.transAxes,
            fontsize=fontsize,
            color=color,
            ha=ha,
            va=va,
            zorder=8,
        )
    else:
        ax.text(
            x, y, text,
            transform=ax.transAxes,
            fontsize=fontsize,
            color=color,
            ha=ha,
            va=va,
            zorder=8,
        )


# ===========================================================================
# QUANTITATIVE 3D PUBLICATION BUILDERS (Matte Surfaces, Strata & Pareto)
# ===========================================================================
def _style_3d_axes(ax, elev: float = 26, azim: float = -52) -> None:
    """Apply quiet academic 3D pane, grid, spine, and tick styling."""
    ax.view_init(elev=elev, azim=azim)
    ax.set_facecolor("#FFFFFF")
    pane_fc = (0.98, 0.985, 0.99, 0.65)
    pane_ec = (0.84, 0.87, 0.90, 0.85)
    for axis_obj in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis_obj.pane.fill = True
        axis_obj.pane.set_facecolor(pane_fc)
        axis_obj.pane.set_edgecolor(pane_ec)
        axis_obj._axinfo["grid"]["color"] = (0.55, 0.60, 0.66, 0.25)
        axis_obj._axinfo["grid"]["linewidth"] = 0.55
        axis_obj._axinfo["grid"]["linestyle"] = "--"
        axis_obj.line.set_color("#4A5568")
        axis_obj.line.set_linewidth(0.85)
        axis_obj.set_major_locator(MaxNLocator(nbins=5))
    ax.tick_params(axis="x", labelsize=8.8, pad=1.5, colors="#2A323B")
    ax.tick_params(axis="y", labelsize=8.8, pad=1.5, colors="#2A323B")
    ax.tick_params(axis="z", labelsize=8.8, pad=3.0, colors="#2A323B")


def plot_3d_surface_with_contours(
    X: np.ndarray,
    Y: np.ndarray,
    Z: np.ndarray,
    xlabel: str,
    ylabel: str,
    zlabel: str,
    title: str = "(a) 3D Response Surface & Floor Contours",
    opt_point: Optional[Tuple[float, float, float]] = None,
    slice_panel: bool = True,
    track: str = "A",
    elev: float = 26,
    azim: float = -52,
    out_png: str = "fig_3d_surface.png",
    editable_dir: Optional[str] = None,
) -> Tuple[str, str]:
    """Publication-grade 3D matte response surface with floor contour projection and optional 2D slices."""
    pal = apply_mcm_style(track)
    Xa = np.asarray(X, dtype=float)
    Ya = np.asarray(Y, dtype=float)
    Za = np.asarray(Z, dtype=float)
    z_min = float(np.nanmin(Za))
    z_max = float(np.nanmax(Za))
    z_span = max(z_max - z_min, 1e-6)
    z_floor = z_min - 0.34 * z_span
    z_top = z_max + 0.14 * z_span

    if opt_point is None:
        flat_idx = int(np.nanargmax(Za))
        ri, ci = np.unravel_index(flat_idx, Za.shape)
        ox, oy, oz = float(Xa[ri, ci]), float(Ya[ri, ci]), float(Za[ri, ci])
    else:
        ox, oy, oz = float(opt_point[0]), float(opt_point[1]), float(opt_point[2])

    cmap_name = pal["cmap_seq"] if pal["cmap_seq"] != "YlGn" else "mcm_teal_seq"

    if slice_panel:
        fig = plt.figure(figsize=(8.4, 3.95))
        gs = GridSpec(1, 2, figure=fig, width_ratios=[1.28, 1.0], wspace=0.30)
        ax1 = fig.add_subplot(gs[0], projection="3d")
        ax2 = fig.add_subplot(gs[1])
        cax_single = None
    else:
        fig = plt.figure(figsize=(6.5, 4.55))
        ax1 = fig.add_axes([0.04, 0.14, 0.74, 0.76], projection="3d")
        cax_single = fig.add_axes([0.85, 0.18, 0.026, 0.58])
        ax2 = None

    _style_3d_axes(ax1, elev=elev, azim=azim)
    ax1.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax1.yaxis.set_major_locator(MaxNLocator(nbins=4))
    surf = ax1.plot_surface(
        Xa, Ya, Za,
        cmap=cmap_name,
        rstride=1,
        cstride=1,
        alpha=0.90,
        edgecolor="#334155",
        linewidth=0.18,
        antialiased=True,
    )
    ax1.contourf(Xa, Ya, Za, zdir="z", offset=z_floor, levels=12, cmap=cmap_name, alpha=0.68)
    ax1.contour(Xa, Ya, Za, zdir="z", offset=z_floor, levels=6, colors="#334155", linewidths=0.45, alpha=0.52)

    # Optimal point on surface + vertical dashed drop-line + floor ring + frameless note
    ax1.plot([ox, ox], [oy, oy], [z_floor, oz], ls="--", color="#334155", lw=1.05, alpha=0.82, zorder=9)
    ax1.scatter([ox], [oy], [z_floor], s=50, facecolors="none", edgecolors=pal["accent"], linewidths=1.2, depthshade=False, zorder=9)
    ax1.scatter([ox], [oy], [oz], s=58, color=pal["accent"], edgecolors="#FFFFFF", linewidths=0.9, depthshade=False, zorder=10)
    add_frameless_note(
        ax1, 0.03, 0.96,
        f"Optimum ({ox:.2g}, {oy:.2g}, {oz:.2g})",
        color=pal["primary"], fontsize=8.8, ha="left", va="top",
    )

    ax1.set_xlabel(xlabel, labelpad=16, fontsize=9.3)
    ax1.set_ylabel(ylabel, labelpad=16, fontsize=9.3)
    ax1.set_zlabel(zlabel, labelpad=10, fontsize=9.3)
    ax1.set_zlim(z_floor, z_top)
    ax1.set_box_aspect((1.05, 1.0, 0.82))
    ax1.set_title(title, color=pal["primary"], fontsize=10.5, pad=10)
    if cax_single is not None:
        cb_s = fig.colorbar(surf, cax=cax_single)
        cb_s.set_label(zlabel, fontsize=9.1)
        cb_s.ax.tick_params(labelsize=8.6)

    if ax2 is not None:
        ny = Ya.shape[0]
        raw_idxs = [int(round(f * max(ny - 1, 0))) for f in (0.15, 0.40, 0.65, 0.88)]
        slice_idxs: List[int] = []
        for idx in raw_idxs:
            if idx not in slice_idxs:
                slice_idxs.append(idx)
        line_styles = ["-", "--", "-.", ":"]
        markers = ["o", "s", "^", "D"]
        curve_colors = [pal["primary"], pal["secondary"], pal["accent"], pal["neutral"]]
        y_short = ylabel.split("(")[0].strip()
        if len(y_short) > 10:
            y_short = "y"
        for k, yi in enumerate(slice_idxs):
            xv = Xa[yi, :]
            zv = Za[yi, :]
            yv = float(np.mean(Ya[yi, :]))
            step = max(1, len(xv) // 6)
            ax2.plot(
                xv, zv,
                ls=line_styles[k % len(line_styles)],
                marker=markers[k % len(markers)],
                markevery=step,
                ms=4.3,
                markerfacecolor="#FFFFFF",
                markeredgewidth=1.15,
                color=curve_colors[k % len(curve_colors)],
                lw=1.75,
                label=f"{y_short} = {yv:.2g}",
            )
        y_lo_2d = z_min - 0.08 * z_span
        y_hi_2d = z_max + 0.40 * z_span
        ax2.plot([ox, ox], [y_lo_2d, oz], ls=":", color=pal["neutral"], lw=1.0, alpha=0.72)
        ax2.set_ylim(y_lo_2d, y_hi_2d)
        ax2.set_xlabel(xlabel, fontsize=9.5)
        ax2.set_ylabel(zlabel, fontsize=9.5)
        ax2.set_title("(b) Cross-Section Profiles", color=pal["primary"], fontsize=10.5, pad=10)
        ax2.legend(loc="upper center", ncol=2, fontsize=8.3, columnspacing=1.0, handlelength=2.1, framealpha=0.92)
        fig.subplots_adjust(left=0.04, right=0.97, top=0.88, bottom=0.15)

    return save_mcm_figure(fig, out_png, editable_dir=editable_dir)


def plot_3d_segmented_layers(
    X: np.ndarray,
    Y: np.ndarray,
    Z_layers: Sequence[np.ndarray],
    layer_names: Sequence[str],
    z_levels: Optional[Sequence[float]] = None,
    inter_layer_links: Optional[Sequence[Tuple[Tuple[float, float, int], Tuple[float, float, int]]]] = None,
    xlabel: str = "Spatial X",
    ylabel: str = "Spatial Y",
    zlabel: str = "System Layer",
    cbar_label: str = "Intensity / Density",
    title: str = "3D Segmented Multi-Layer Field",
    track: str = "D",
    elev: float = 24,
    azim: float = -50,
    out_png: str = "fig_3d_layers.png",
    editable_dir: Optional[str] = None,
) -> Tuple[str, str]:
    """Stacked 3D stratified scalar-field planes with optional inter-layer coupling links."""
    pal = apply_mcm_style(track)
    Xa = np.asarray(X, dtype=float)
    Ya = np.asarray(Y, dtype=float)
    layers = [np.asarray(z, dtype=float) for z in Z_layers]
    n_layers = len(layers)
    z_lvls = [float(i) for i in range(n_layers)] if z_levels is None else [float(v) for v in z_levels]
    cmap_name = pal["cmap_seq"] if pal["cmap_seq"] != "YlGn" else "mcm_teal_seq"

    vmin = min(float(np.nanmin(z)) for z in layers)
    vmax = max(float(np.nanmax(z)) for z in layers)
    if vmax <= vmin:
        vmax = vmin + 1.0
    levels = np.linspace(vmin, vmax, 13)

    x_min, x_max = float(np.nanmin(Xa)), float(np.nanmax(Xa))
    y_min, y_max = float(np.nanmin(Ya)), float(np.nanmax(Ya))
    z_lo_v, z_hi_v = min(z_lvls), max(z_lvls)
    z_step = (z_hi_v - z_lo_v) / max(n_layers - 1, 1) if n_layers > 1 else 1.0
    z_pad = 0.36 * max(z_step, 0.5)

    fig = plt.figure(figsize=(6.8, 4.65))
    ax = fig.add_axes([0.03, 0.09, 0.60, 0.79], projection="3d")
    cax = fig.add_axes([0.78, 0.18, 0.025, 0.58])
    _style_3d_axes(ax, elev=elev, azim=azim)

    for k, (Zk, zk) in enumerate(zip(layers, z_lvls)):
        ax.contourf(Xa, Ya, Zk, zdir="z", offset=zk, levels=levels, cmap=cmap_name, alpha=0.82, zorder=2 + k * 2)
        ax.contour(Xa, Ya, Zk, zdir="z", offset=zk, levels=5, colors="#2B3640", linewidths=0.40, alpha=0.42, zorder=2 + k * 2)
        px_b = [x_min, x_max, x_max, x_min, x_min]
        py_b = [y_min, y_min, y_max, y_max, y_min]
        pz_b = [zk] * 5
        ax.plot(px_b, py_b, pz_b, color=pal["primary"], lw=1.15, alpha=0.88, zorder=3 + k * 2)

    if inter_layer_links:
        hub_pts: List[Tuple[float, float, float]] = []
        for p0, p1 in inter_layer_links:
            x0, y0, k0 = float(p0[0]), float(p0[1]), p0[2]
            x1, y1, k1 = float(p1[0]), float(p1[1]), p1[2]
            z0 = z_lvls[int(k0)] if (isinstance(k0, (int, np.integer)) and 0 <= int(k0) < n_layers) else float(k0)
            z1 = z_lvls[int(k1)] if (isinstance(k1, (int, np.integer)) and 0 <= int(k1) < n_layers) else float(k1)
            ax.plot([x0, x1], [y0, y1], [z0, z1], ls="--", color=pal["accent"], lw=1.45, alpha=0.92, zorder=20)
            hub_pts.append((x0, y0, z0))
            hub_pts.append((x1, y1, z1))
        if hub_pts:
            uniq_hubs = sorted(set((round(a, 5), round(b, 5), round(c, 5)) for a, b, c in hub_pts))
            ax.scatter(
                [p[0] for p in uniq_hubs],
                [p[1] for p in uniq_hubs],
                [p[2] for p in uniq_hubs],
                s=44, color=pal["primary"], edgecolors="#FFFFFF", linewidths=0.85, depthshade=False, zorder=21,
            )

    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_zlim(z_lo_v - z_pad, z_hi_v + z_pad)
    ax.set_zticks(z_lvls)
    ax.set_zticklabels([""] * n_layers)
    ax.set_xlabel(xlabel, labelpad=13, fontsize=9.4)
    ax.set_ylabel(ylabel, labelpad=13, fontsize=9.4)
    ax.set_box_aspect((1.12, 1.0, 1.05))
    ax.set_title(title, color=pal["primary"], fontsize=10.8, pad=10)

    # Project rightmost 3D plate corner of each stratum to align frameless right-side layer names
    fig.canvas.draw()
    inv_fig = fig.transFigure.inverted()
    corners_xy = [(x_min, y_min), (x_max, y_min), (x_max, y_max), (x_min, y_max)]
    proj_right: List[Tuple[float, float]] = []
    for zk in z_lvls:
        best_fx, best_fy = -1.0, 0.5
        for cx, cy in corners_xy:
            x2, y2, _ = proj3d.proj_transform(cx, cy, zk, ax.get_proj())
            disp = ax.transData.transform([x2, y2])
            fx, fy = inv_fig.transform(disp)
            if float(fx) > best_fx:
                best_fx, best_fy = float(fx), float(fy)
        proj_right.append((best_fx, best_fy))

    label_x = min(max(max(p[0] for p in proj_right) + 0.022, 0.58), 0.64)
    for k, name in enumerate(layer_names[:n_layers]):
        _, fy = proj_right[k]
        fig.text(
            label_x, fy, str(name),
            ha="left", va="center",
            fontsize=9.1, fontweight="semibold", color=pal["primary"],
        )
    if zlabel:
        top_fy = max(p[1] for p in proj_right)
        fig.text(
            label_x, min(0.91, top_fy + 0.075), zlabel,
            ha="left", va="bottom",
            fontsize=9.2, fontweight="bold", color="#334155",
        )

    sm = plt.cm.ScalarMappable(cmap=plt.get_cmap(cmap_name), norm=plt.Normalize(vmin=vmin, vmax=vmax))
    sm.set_array([])
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label(cbar_label, fontsize=9.2)
    cb.ax.tick_params(labelsize=8.6)
    return save_mcm_figure(fig, out_png, editable_dir=editable_dir)


def plot_3d_pareto_with_projections(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    opt_idx: int = 0,
    labels: Tuple[str, str, str] = ("Objective 1", "Objective 2", "Objective 3"),
    title: str = "3D Pareto Frontier with Orthogonal Projections",
    track: str = "B",
    elev: float = 25,
    azim: float = -48,
    out_png: str = "fig_3d_pareto.png",
    editable_dir: Optional[str] = None,
) -> Tuple[str, str]:
    """3D Pareto frontier surface and scatter cloud with muted orthogonal wall projections."""
    pal = apply_mcm_style(track)
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    za = np.asarray(z, dtype=float)
    cmap_name = pal["cmap_seq"] if pal["cmap_seq"] != "YlGn" else "mcm_teal_seq"

    dx = max(float(np.nanmax(xa) - np.nanmin(xa)), 1e-6)
    dy = max(float(np.nanmax(ya) - np.nanmin(ya)), 1e-6)
    dz = max(float(np.nanmax(za) - np.nanmin(za)), 1e-6)
    x_lo, x_hi = float(np.nanmin(xa)) - 0.10 * dx, float(np.nanmax(xa)) + 0.10 * dx
    y_lo, y_hi = float(np.nanmin(ya)) - 0.10 * dy, float(np.nanmax(ya)) + 0.10 * dy
    z_lo, z_hi = float(np.nanmin(za)) - 0.14 * dz, float(np.nanmax(za)) + 0.12 * dz

    fig = plt.figure(figsize=(6.5, 4.45))
    ax = fig.add_axes([0.05, 0.09, 0.74, 0.79], projection="3d")
    cax = fig.add_axes([0.84, 0.18, 0.028, 0.58])
    _style_3d_axes(ax, elev=elev, azim=azim)

    # Muted orthogonal wall projections: floor (x, y, z_lo), back-left (x_lo, y, z), back-right (x, y_hi, z)
    ax.scatter(xa, ya, np.full_like(za, z_lo), s=18, color="#8C99A6", alpha=0.44, edgecolors="none", depthshade=False, zorder=1)
    ax.scatter(np.full_like(xa, x_lo), ya, za, s=18, color="#8C99A6", alpha=0.40, edgecolors="none", depthshade=False, zorder=1)
    ax.scatter(xa, np.full_like(ya, y_hi), za, s=18, color="#8C99A6", alpha=0.40, edgecolors="none", depthshade=False, zorder=1)

    if len(xa) >= 6:
        try:
            ax.plot_trisurf(
                xa, ya, za,
                cmap=cmap_name,
                alpha=0.32,
                edgecolor="#475569",
                linewidth=0.22,
                antialiased=True,
                zorder=3,
            )
        except Exception:
            pass

    oi = int(np.clip(opt_idx, 0, len(xa) - 1))
    ox, oy, oz = float(xa[oi]), float(ya[oi]), float(za[oi])
    other_mask = np.ones(len(xa), dtype=bool)
    other_mask[oi] = False
    z_norm = plt.Normalize(vmin=float(np.nanmin(za)), vmax=float(np.nanmax(za)))
    sc = ax.scatter(
        xa[other_mask], ya[other_mask], za[other_mask],
        c=za[other_mask],
        cmap=cmap_name,
        norm=z_norm,
        s=42,
        alpha=0.92,
        edgecolors="#FFFFFF",
        linewidths=0.55,
        depthshade=False,
        zorder=6,
    )

    ax.plot([ox, ox], [oy, oy], [z_lo, oz], ls="--", color="#334155", lw=1.1, alpha=0.85, zorder=8)
    ax.scatter([ox], [oy], [z_lo], s=52, facecolors="none", edgecolors=pal["warm"], linewidths=1.2, depthshade=False, zorder=8)
    ax.scatter([ox], [oy], [oz], s=175, marker="*", color=pal["warm"], edgecolors="#1A2228", linewidths=0.85, depthshade=False, zorder=12)
    add_frameless_note(
        ax, 0.03, 0.96,
        f"Knee Optimum ({ox:.2g}, {oy:.2g}, {oz:.2g})",
        color=pal["primary"], fontsize=8.8, ha="left", va="top",
    )

    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(y_lo, y_hi)
    ax.set_zlim(z_lo, z_hi)
    ax.set_xlabel(labels[0], labelpad=13, fontsize=9.4)
    ax.set_ylabel(labels[1], labelpad=13, fontsize=9.4)
    ax.set_zlabel(labels[2], labelpad=9, fontsize=9.4)
    ax.set_box_aspect((1.05, 1.0, 0.88))
    ax.set_title(title, color=pal["primary"], fontsize=10.6, pad=10)

    cb = fig.colorbar(sc, cax=cax)
    cb.set_label(labels[2], fontsize=9.1)
    cb.ax.tick_params(labelsize=8.6)
    return save_mcm_figure(fig, out_png, editable_dir=editable_dir)


def label_bars_clear(
    ax: plt.Axes,
    bars,
    fmt: str = "{:.1f}",
    ref_lines: Sequence[float] = (),
    orientation: str = "v",
    color: str = "#1A2228",
    fontsize: float = 7.8,
) -> None:
    """Annotate vertical or horizontal bars without crossing nearby threshold/reference lines.

    When an exterior bar-tip label falls within 8% of axis span from any reference line in
    `ref_lines`, places crisp white text inside the bar tip instead of colliding with the rule.
    """
    if orientation == "v":
        lo, hi = ax.get_ylim()
        span = max(hi - lo, 1e-9)
        out_dy, in_dy = 0.025 * span, 0.045 * span
        for b in bars:
            val = b.get_height()
            cx = b.get_x() + b.get_width() / 2.0
            cand_y = val + out_dy if val >= 0 else val - out_dy
            near_ref = any(abs(cand_y - r) < 0.08 * span for r in ref_lines)
            if near_ref and abs(val) > 0.14 * span:
                in_y = val - in_dy if val >= 0 else val + in_dy
                ax.text(cx, in_y, fmt.format(val), ha="center", va="top" if val >= 0 else "bottom",
                        fontsize=fontsize, fontweight="bold", color="#FFFFFF",
                        bbox=dict(facecolor=b.get_facecolor(), edgecolor="none", pad=0.6), zorder=7)
            else:
                ax.text(cx, cand_y, fmt.format(val), ha="center", va="bottom" if val >= 0 else "top",
                        fontsize=fontsize, fontweight="bold", color=color,
                        bbox=dict(facecolor="white", edgecolor="none", pad=0.8, alpha=0.88), zorder=7)
    else:
        lo, hi = ax.get_xlim()
        span = max(hi - lo, 1e-9)
        out_dx, in_dx = 0.02 * span, 0.03 * span
        for b in bars:
            val = b.get_width()
            cy = b.get_y() + b.get_height() / 2.0
            cand_x = val + out_dx if val >= 0 else val - out_dx
            near_ref = any(abs(cand_x - r) < 0.08 * span for r in ref_lines)
            if near_ref and abs(val) > 0.16 * span:
                in_x = val - in_dx if val >= 0 else val + in_dx
                ax.text(in_x, cy, fmt.format(val), ha="right" if val >= 0 else "left", va="center",
                        fontsize=fontsize, fontweight="bold", color="#FFFFFF",
                        bbox=dict(facecolor=b.get_facecolor(), edgecolor="none", pad=0.6), zorder=7)
            else:
                ax.text(cand_x, cy, fmt.format(val), ha="left" if val >= 0 else "right", va="center",
                        fontsize=fontsize, fontweight="bold", color=color,
                        bbox=dict(facecolor="white", edgecolor="none", pad=0.8, alpha=0.88), zorder=7)
