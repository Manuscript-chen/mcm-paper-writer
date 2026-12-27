"""Publication-grade 3D physical modeling & motion-field rendering kit for MCM/ICM figures.

Part of the mcm-paper-writer skill.
Provides:
  - Directional 3D Lambertian + subtle specular surface shading (`_shade_surface`)
  - Reusable `Scene3DBuilder` with true depth-sorted solid meshes, finite-thickness
    cutaway vessels/domes, NACA cambered swept wings, vertical fins, interior 3D
    scalar-field slices with isotherms, colored 3D motion streamlines with solid
    conical 3D arrowheads, expanding helical vortices, force vectors, 3D tracer
    particles, depth-anchoring ground reference grids, and frameless projected callouts
  - Two signature engineering builders:
      * `build_3d_aircraft_aerodynamics_scene`
      * `build_3d_furnace_cutaway_motion_scene`
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple, Union

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, LinearSegmentedColormap, Normalize, to_rgb
from mpl_toolkits.mplot3d import proj3d
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection
import numpy as np

from mcm_mpl_kit import apply_mcm_style, get_palette, save_mcm_figure


# Module-level registry of most recent scene layout reports (preserves Tuple[str, str] return API)
LAST_LAYOUT_REPORT: Dict[str, object] = {}
_LAST_LAYOUT_REPORTS: Dict[str, Dict[str, object]] = {}


def get_last_layout_report(out_png: Optional[str] = None) -> Dict[str, object]:
    """Return the layout verification report for the last saved 3D scene (or a specific path)."""
    if out_png is not None:
        key = str(out_png)
        if key in _LAST_LAYOUT_REPORTS:
            return dict(_LAST_LAYOUT_REPORTS[key])
    return dict(LAST_LAYOUT_REPORT)


# ---------------------------------------------------------------------------
# Exact 2D Computational Geometry Helpers (Crossing & Separation Verification)
# ---------------------------------------------------------------------------
def _orient_2d(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment_2d(
    a: Tuple[float, float], b: Tuple[float, float], p: Tuple[float, float], eps: float = 1e-9
) -> bool:
    return (
        min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps
        and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps
    )


def _segments_intersect(
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    q1: Tuple[float, float],
    q2: Tuple[float, float],
    eps: float = 1e-9,
) -> bool:
    """Exact 2D closed segment-segment intersection test (handles collinear overlaps)."""
    # Bounding box quick reject
    if (
        max(p1[0], p2[0]) < min(q1[0], q2[0]) - eps
        or max(q1[0], q2[0]) < min(p1[0], p2[0]) - eps
        or max(p1[1], p2[1]) < min(q1[1], q2[1]) - eps
        or max(q1[1], q2[1]) < min(p1[1], p2[1]) - eps
    ):
        return False

    o1 = _orient_2d(p1, p2, q1)
    o2 = _orient_2d(p1, p2, q2)
    o3 = _orient_2d(q1, q2, p1)
    o4 = _orient_2d(q1, q2, p2)

    if ((o1 > eps and o2 < -eps) or (o1 < -eps and o2 > eps)) and (
        (o3 > eps and o4 < -eps) or (o3 < -eps and o4 > eps)
    ):
        return True
    if abs(o1) <= eps and _on_segment_2d(p1, p2, q1, eps):
        return True
    if abs(o2) <= eps and _on_segment_2d(p1, p2, q2, eps):
        return True
    if abs(o3) <= eps and _on_segment_2d(q1, q2, p1, eps):
        return True
    if abs(o4) <= eps and _on_segment_2d(q1, q2, p2, eps):
        return True
    return False


def _polyline_intersects_polyline(
    poly_a: Sequence[Tuple[float, float]],
    poly_b: Sequence[Tuple[float, float]],
    eps: float = 1e-9,
) -> bool:
    """Check whether any segment of polyline A intersects any segment of polyline B."""
    for i in range(len(poly_a) - 1):
        for j in range(len(poly_b) - 1):
            if _segments_intersect(poly_a[i], poly_a[i + 1], poly_b[j], poly_b[j + 1], eps=eps):
                return True
    return False


def _dist_pt_to_seg_2d(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    """Euclidean distance from 2D point (px, py) to segment [(x1, y1), (x2, y2)]."""
    dx = x2 - x1
    dy = y2 - y1
    seg_sq = dx * dx + dy * dy
    if seg_sq < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _boxes_overlap_2d(
    b1: Tuple[float, float, float, float],
    b2: Tuple[float, float, float, float],
    pad: float = 0.004,
) -> bool:
    """Test whether two 2D bounding boxes (x0, y0, x1, y1) overlap with safety pad."""
    return not (
        b1[2] + pad <= b2[0]
        or b2[2] + pad <= b1[0]
        or b1[3] + pad <= b2[1]
        or b2[3] + pad <= b1[1]
    )


def _isotonic_separate_1d(
    targets: Sequence[float],
    min_gaps: Sequence[float],
    y_min: float = 0.08,
    y_max: float = 0.87,
    forbidden_bands: Optional[Sequence[Tuple[float, float]]] = None,
) -> List[float]:
    """Minimal-shift monotonic 1D label spacing preserving horizontal alignment whenever free.

    Given ascending anchor y-coordinates `targets` and required minimum adjacent separations
    `min_gaps[i]` between item i and item i+1, solves for y positions minimizing sum (y_i - t_i)^2
    subject to y_{i+1} - y_i >= min_gaps[i], y_i in [y_min, y_max], and outside forbidden bands.
    """
    n = len(targets)
    if n == 0:
        return []
    ys = [float(np.clip(t, y_min, y_max)) for t in targets]
    bands = list(forbidden_bands or [])

    # 1. Exact Pool-Adjacent-Violators (PAVA) with variable gaps for L2-optimal separation
    # Transform y'_i = y_i - offset_i where offset_i = sum_{k<i} min_gaps[k]; then y'_{i+1} >= y'_i
    offsets = [0.0] * n
    for i in range(1, n):
        offsets[i] = offsets[i - 1] + float(min_gaps[i - 1])
    shifted = [targets[i] - offsets[i] for i in range(n)]

    # Each block is [start_idx, end_idx, sum_val, count]
    blocks: List[List[float]] = []
    for i, val in enumerate(shifted):
        blocks.append([i, i, float(val), 1.0])
        while len(blocks) >= 2 and (blocks[-2][2] / blocks[-2][3]) > (blocks[-1][2] / blocks[-1][3]):
            b_hi = blocks.pop()
            b_lo = blocks[-1]
            b_lo[1] = b_hi[1]
            b_lo[2] += b_hi[2]
            b_lo[3] += b_hi[3]

    for b in blocks:
        mean_v = b[2] / b[3]
        for idx in range(int(b[0]), int(b[1]) + 1):
            ys[idx] = mean_v + offsets[idx]

    # 2. Clamp to [y_min, y_max] and gently push clear of any same-side forbidden obstacle bands
    for _ in range(28):
        # Push out of forbidden bands (e.g. force-vector labels on same side)
        for i in range(n):
            for lo_b, hi_b in bands:
                if lo_b < ys[i] < hi_b:
                    if abs(ys[i] - lo_b) <= abs(hi_b - ys[i]):
                        ys[i] = lo_b
                    else:
                        ys[i] = hi_b
        # Forward pass: enforce minimum spacing upward
        ys[0] = max(y_min, ys[0])
        for i in range(n - 1):
            req = ys[i] + float(min_gaps[i])
            if ys[i + 1] < req:
                ys[i + 1] = req
        # Backward pass: enforce upper bound downward
        ys[-1] = min(y_max, ys[-1])
        for i in range(n - 2, -1, -1):
            lim = ys[i + 1] - float(min_gaps[i])
            if ys[i] > lim:
                ys[i] = lim
        ys[0] = max(y_min, ys[0])

    # 3. Snap back to exact anchor y if within 0.018 and snapping keeps full separation + clear of bands
    for i in range(n):
        t_i = float(targets[i])
        if y_min <= t_i <= y_max and abs(ys[i] - t_i) <= 0.018:
            ok_lo = (i == 0) or (t_i - ys[i - 1] >= float(min_gaps[i - 1]) - 1e-4)
            ok_hi = (i == n - 1) or (ys[i + 1] - t_i >= float(min_gaps[i]) - 1e-4)
            ok_band = all(not (lo_b < t_i < hi_b) for lo_b, hi_b in bands)
            if ok_lo and ok_hi and ok_band:
                ys[i] = t_i

    return ys


# ---------------------------------------------------------------------------
# Strictly Non-Neon Matte Thermal Colormap (Monotonic Grayscale Luminance)
# ---------------------------------------------------------------------------
def _register_scene3d_colormaps() -> None:
    """Register high-contrast non-neon matte thermal and CFD velocity colormaps."""
    specs = {
        "mcm_thermal_matte": [
            "#182C42",  # Deep refractory cool navy (low T)
            "#2A506D",  # Steel cobalt
            "#6E4842",  # Warm muted umber-terracotta transition
            "#A1513A",  # Rich burnt terracotta
            "#C88D4B",  # Warm mineral amber
            "#E8C788",  # Luminous warm hearth gold-ivory (high T)
        ],
        "mcm_aero_speed": [
            "#214A73",  # Slow/stagnation rich deep slate-navy (high contrast on white)
            "#246B82",  # Freestream deep ocean blue-teal
            "#2E8992",  # Accelerated leading-edge marine teal
            "#5C9884",  # Transitional mineral sea-sage
            "#C4924B",  # High-speed warm amber-ochre
            "#A5533E",  # Suction crest burnt terracotta
            "#843026",  # Peak camber speed deep vermilion-rust
        ],
        "mcm_convect_div": [
            "#266882",  # Cool descending wall boundary layer (deep ocean cobalt)
            "#3596A8",  # Cool wall & burner inlet flow (crisp matte ocean-cyan)
            "#B98D4D",  # Intermediate thermal mixing & turnaround (warm ochre)
            "#A14B3A",  # Hot combustion shell (rich burnt vermilion-rust)
            "#CA8F4E",  # Hot rising buoyant plume (glowing ember-amber)
            "#ECC880",  # Hottest central core (luminous warm gold-amber)
        ],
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


_register_scene3d_colormaps()


# ---------------------------------------------------------------------------
# Geometry & Directional 3D Shading Helpers
# ---------------------------------------------------------------------------
def _unit_vec(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    if n < 1e-12:
        return np.array([0.0, 0.0, 1.0], dtype=float)
    return v / n


def _light_dir_from_ls(ls: Optional[LightSource]) -> np.ndarray:
    """Convert a Matplotlib LightSource (azdeg, altdeg) into a unit 3D direction vector."""
    if ls is None:
        az_deg, alt_deg = 315.0, 40.0
    else:
        az_deg = float(getattr(ls, "azdeg", 315.0))
        alt_deg = float(getattr(ls, "altdeg", 40.0))
    az = math.radians(az_deg)
    alt = math.radians(alt_deg)
    return np.array(
        [math.cos(alt) * math.cos(az), math.cos(alt) * math.sin(az), math.sin(alt)],
        dtype=float,
    )


def _shade_surface(
    X: np.ndarray,
    Y: np.ndarray,
    Z: np.ndarray,
    base_rgb: Union[str, Tuple[float, float, float], np.ndarray],
    ls: Optional[LightSource] = None,
    ambient: float = 0.36,
    diffuse: float = 0.56,
    specular: float = 0.14,
    shininess: float = 20.0,
    two_sided: bool = True,
    flip_normal: bool = False,
    view_dir: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Compute directional 3D Lambertian + subtle specular RGB shading for a quad mesh.

    Parameters
    ----------
    X, Y, Z : np.ndarray of shape (M, N)
        Parametric surface coordinates.
    base_rgb : hex color string, (r, g, b) tuple, or (M-1, N-1, 3) face RGB array
        Intrinsic matte surface albedo.
    ls : matplotlib.colors.LightSource, optional
        Directional key light source (defaults to azdeg=315, altdeg=40).

    Returns
    -------
    shaded : np.ndarray of shape (M-1, N-1, 3) in [0, 1]
    """
    Xa = np.asarray(X, dtype=float)
    Ya = np.asarray(Y, dtype=float)
    Za = np.asarray(Z, dtype=float)
    m, n = Xa.shape
    nf_u, nf_v = m - 1, n - 1

    pts = np.stack([Xa, Ya, Za], axis=-1)
    d1 = pts[1:, 1:] - pts[:-1, :-1]
    d2 = pts[:-1, 1:] - pts[1:, :-1]
    normals = np.cross(d1, d2)
    lengths = np.linalg.norm(normals, axis=-1, keepdims=True)
    normals = np.divide(normals, np.maximum(lengths, 1e-12))
    if flip_normal:
        normals = -normals

    if isinstance(base_rgb, str) or (isinstance(base_rgb, (tuple, list)) and len(base_rgb) in (3, 4)):
        rgb_t = to_rgb(base_rgb)
        albedo = np.broadcast_to(np.array(rgb_t, dtype=float), (nf_u, nf_v, 3)).copy()
    else:
        arr = np.asarray(base_rgb, dtype=float)
        if arr.shape[:2] == (m, n):
            albedo = 0.25 * (arr[:-1, :-1, :3] + arr[1:, :-1, :3] + arr[1:, 1:, :3] + arr[:-1, 1:, :3])
        else:
            albedo = arr[:, :, :3].copy()

    l_key = _unit_vec(_light_dir_from_ls(ls))
    # Soft opposing fill light prevents shadowed undersides from turning muddy black
    l_fill = _unit_vec(np.array([-0.65 * l_key[0], -0.65 * l_key[1], 0.55], dtype=float))
    v_dir = _unit_vec(view_dir if view_dir is not None else np.array([0.45, -0.70, 0.55], dtype=float))

    dot_key = np.sum(normals * l_key[None, None, :], axis=-1)
    dot_fill = np.sum(normals * l_fill[None, None, :], axis=-1)

    if two_sided:
        # Align normal subtly toward key/viewer hemisphere so concave interiors keep smooth curvature
        ndotl = 0.80 * np.maximum(dot_key, 0.0) + 0.42 * np.maximum(-dot_key, 0.0)
        ndotf = 0.55 * np.abs(dot_fill)
    else:
        ndotl = np.maximum(dot_key, 0.0)
        ndotf = np.maximum(dot_fill, 0.0)

    half_vec = _unit_vec(l_key + v_dir)
    dot_h = np.sum(normals * half_vec[None, None, :], axis=-1)
    spec_base = np.abs(dot_h) if two_sided else np.maximum(dot_h, 0.0)
    spec = np.power(np.clip(spec_base, 0.0, 1.0), shininess)

    intensity = ambient + diffuse * ndotl + 0.16 * ndotf
    shaded = albedo * intensity[:, :, None] + specular * spec[:, :, None] * np.array([1.0, 0.99, 0.96])
    return np.clip(shaded, 0.0, 1.0)


def _shade_polygon_list(
    verts: List[np.ndarray],
    base_rgb: Tuple[float, float, float],
    ls: Optional[LightSource] = None,
    view_dir: Optional[np.ndarray] = None,
    ambient: float = 0.42,
    diffuse: float = 0.52,
    specular: float = 0.10,
) -> List[Tuple[float, float, float]]:
    """Shade an arbitrary list of 3D convex polygons (triangles/quads)."""
    l_key = _unit_vec(_light_dir_from_ls(ls))
    v_dir = _unit_vec(view_dir if view_dir is not None else np.array([0.45, -0.70, 0.55], dtype=float))
    h_vec = _unit_vec(l_key + v_dir)
    albedo = np.array(base_rgb[:3], dtype=float)
    out: List[Tuple[float, float, float]] = []
    for poly in verts:
        p = np.asarray(poly, dtype=float)
        if len(p) >= 3:
            n_vec = _unit_vec(np.cross(p[1] - p[0], p[2] - p[0]))
        else:
            n_vec = np.array([0.0, 0.0, 1.0])
        dk = float(np.dot(n_vec, l_key))
        ndotl = 0.82 * max(dk, 0.0) + 0.44 * max(-dk, 0.0)
        sp = (abs(float(np.dot(n_vec, h_vec))) ** 16.0) * specular
        rgb = np.clip(albedo * (ambient + diffuse * ndotl) + sp, 0.0, 1.0)
        out.append((float(rgb[0]), float(rgb[1]), float(rgb[2])))
    return out


def _quads_from_grid(X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> List[np.ndarray]:
    """Convert an (M, N) surface grid into a flat list of (4, 3) quad vertex arrays."""
    Xa = np.asarray(X, dtype=float)
    Ya = np.asarray(Y, dtype=float)
    Za = np.asarray(Z, dtype=float)
    m, n = Xa.shape
    quads: List[np.ndarray] = []
    for i in range(m - 1):
        for j in range(n - 1):
            quads.append(
                np.array(
                    [
                        [Xa[i, j], Ya[i, j], Za[i, j]],
                        [Xa[i + 1, j], Ya[i + 1, j], Za[i + 1, j]],
                        [Xa[i + 1, j + 1], Ya[i + 1, j + 1], Za[i + 1, j + 1]],
                        [Xa[i, j + 1], Ya[i, j + 1], Za[i, j + 1]],
                    ],
                    dtype=float,
                )
            )
    return quads


def _cone_mesh(
    tip: np.ndarray,
    direction: np.ndarray,
    length: float,
    radius: float,
    n_sides: int = 12,
) -> List[np.ndarray]:
    """Construct closed 3D conical arrowhead triangles pointing along `direction` ending at `tip`."""
    d_hat = _unit_vec(np.asarray(direction, dtype=float))
    ref = np.array([0.0, 0.0, 1.0]) if abs(d_hat[2]) < 0.90 else np.array([1.0, 0.0, 0.0])
    u_hat = _unit_vec(np.cross(d_hat, ref))
    v_hat = _unit_vec(np.cross(d_hat, u_hat))

    base_c = np.asarray(tip, dtype=float) - length * d_hat
    angles = np.linspace(0.0, 2.0 * math.pi, n_sides, endpoint=False)
    ring = [base_c + radius * (math.cos(a) * u_hat + math.sin(a) * v_hat) for a in angles]

    tris: List[np.ndarray] = []
    for k in range(n_sides):
        p1 = ring[k]
        p2 = ring[(k + 1) % n_sides]
        tris.append(np.array([p1, p2, tip], dtype=float))
    tris.append(np.array(ring[::-1], dtype=float))
    return tris


def _naca_cambered_profile(
    n_pts: int = 26,
    thickness_ratio: float = 0.12,
    camber: float = 0.02,
    camber_pos: float = 0.40,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate cosine-clustered upper & lower coordinates for a 4-digit cambered airfoil."""
    beta = np.linspace(0.0, math.pi, n_pts)
    xc = 0.5 * (1.0 - np.cos(beta))
    yt = 5.0 * thickness_ratio * (
        0.2969 * np.sqrt(np.maximum(xc, 0.0))
        - 0.1260 * xc
        - 0.3516 * xc**2
        + 0.2843 * xc**3
        - 0.1036 * xc**4
    )
    if abs(camber) > 1e-6 and 0.05 < camber_pos < 0.95:
        p = camber_pos
        yc = np.where(
            xc < p,
            (camber / (p**2)) * (2.0 * p * xc - xc**2),
            (camber / ((1.0 - p) ** 2)) * ((1.0 - 2.0 * p) + 2.0 * p * xc - xc**2),
        )
    else:
        yc = np.zeros_like(xc)
    return xc, yc + yt, yc - yt


# ---------------------------------------------------------------------------
# Core Reusable 3D Engineering Scene Builder
# ---------------------------------------------------------------------------
class Scene3DBuilder:
    """Modular 3D physical modeling and motion-field scene composer for MCM/ICM papers.

    Unifies all solid surface primitives into a single face-depth-sorted `Poly3DCollection`
    so complex assemblies (aircraft fuselage + swept wings + tail, quarter-cutaway furnaces
    + interior scalar slices) render with accurate 3D occlusion and smooth directional shading.
    """

    def __init__(
        self,
        track: str = "A",
        figsize: Tuple[float, float] = (7.6, 5.2),
        elev: float = 22.0,
        azim: float = -52.0,
        show_axes: bool = False,
        bg_color: str = "#FFFFFF",
        axes_rect: Optional[Tuple[float, float, float, float]] = None,
        zoom: float = 1.0,
        min_arrow_sep: float = 0.048,
    ) -> None:
        _register_scene3d_colormaps()
        self.track = track
        self.pal = apply_mcm_style(track)
        self.elev = float(elev)
        self.azim = float(azim)
        self.show_axes = bool(show_axes)
        self.bg_color = bg_color
        self.zoom = float(zoom)
        self.min_arrow_sep = float(min_arrow_sep)

        self.fig = plt.figure(figsize=figsize, facecolor=bg_color)
        rect = axes_rect if axes_rect is not None else (0.02, 0.03, 0.84, 0.88)
        self.ax = self.fig.add_axes(list(rect), projection="3d", facecolor=bg_color)
        self.ax.view_init(elev=self.elev, azim=self.azim)
        try:
            self.ax.set_proj_type("persp", focal_length=1.15)
        except Exception:
            pass
        # Deterministic painter's layering: ground -> unified face-sorted solids -> motion/vectors -> callouts
        self.ax.computed_zorder = False

        # Camera-aligned directional key light (35 deg left-above viewer) so front faces are sculpturally lit
        key_az = (self.azim + 38.0) % 360.0
        self.ls = LightSource(azdeg=key_az, altdeg=44.0)
        el_r = math.radians(self.elev)
        az_r = math.radians(self.azim)
        self._view_dir = np.array(
            [math.cos(el_r) * math.cos(az_r), math.cos(el_r) * math.sin(az_r), math.sin(el_r)],
            dtype=float,
        )

        if not self.show_axes:
            self.ax.set_axis_off()
        else:
            pane_fc = (0.975, 0.982, 0.99, 0.65)
            pane_ec = (0.84, 0.87, 0.90, 0.85)
            for axis_obj in (self.ax.xaxis, self.ax.yaxis, self.ax.zaxis):
                axis_obj.pane.fill = True
                axis_obj.pane.set_facecolor(pane_fc)
                axis_obj.pane.set_edgecolor(pane_ec)
                axis_obj._axinfo["grid"]["color"] = (0.55, 0.60, 0.66, 0.25)
                axis_obj._axinfo["grid"]["linewidth"] = 0.55
                axis_obj._axinfo["grid"]["linestyle"] = "--"
                axis_obj.line.set_color("#4A5568")
                axis_obj.line.set_linewidth(0.85)

        # Unified solid mesh face buffers
        self._solid_verts: List[np.ndarray] = []
        self._solid_fcs: List[Tuple[float, float, float, float]] = []
        self._solid_ecs: List[Tuple[float, float, float, float]] = []
        self._solid_lws: List[float] = []

        # Deferred contour/edge lines on solids, motion overlays, and 2D projected callouts
        self._solid_lines: List[Tuple[np.ndarray, str, float, float, str, int]] = []
        self._rim_segs_3d: List[Tuple[np.ndarray, np.ndarray]] = []
        self._front_polys: List[Tuple[List[np.ndarray], List[Tuple[float, float, float, float]], int]] = []
        self._pending_stream_cones: List[Dict[str, object]] = []
        self._force_vectors_3d: List[Dict[str, object]] = []
        self._stream_pts_3d: List[np.ndarray] = []
        self._callouts: List[Dict[str, object]] = []
        self._vector_labels: List[Tuple[Tuple[float, float, float], str, str, float]] = []
        self._cbar_rects: List[Tuple[float, float, float, float]] = []
        self._title_y: float = 0.96

        # Runtime 2D projection & implicit layout verification trackers
        self._placed_arrows_2d: List[Dict[str, object]] = []
        self._skipped_arrows: int = 0
        self._slid_arrows: int = 0
        self.layout_report: Dict[str, object] = {}

        # Scene bounding-box tracker
        self._bounds: Optional[List[float]] = None  # [xmin, xmax, ymin, ymax, zmin, zmax]
        self._explicit_bounds: Optional[Tuple[Tuple[float, float], Tuple[float, float], Tuple[float, float]]] = None
        self._finalized = False
        self._overlay_ax: Optional[plt.Axes] = None

    def _register_points(self, xs: np.ndarray, ys: np.ndarray, zs: np.ndarray) -> None:
        xa = np.asarray(xs, dtype=float)
        ya = np.asarray(ys, dtype=float)
        za = np.asarray(zs, dtype=float)
        if xa.size == 0:
            return
        vals = [
            float(np.nanmin(xa)), float(np.nanmax(xa)),
            float(np.nanmin(ya)), float(np.nanmax(ya)),
            float(np.nanmin(za)), float(np.nanmax(za)),
        ]
        if self._bounds is None:
            self._bounds = vals
        else:
            self._bounds[0] = min(self._bounds[0], vals[0])
            self._bounds[1] = max(self._bounds[1], vals[1])
            self._bounds[2] = min(self._bounds[2], vals[2])
            self._bounds[3] = max(self._bounds[3], vals[3])
            self._bounds[4] = min(self._bounds[4], vals[4])
            self._bounds[5] = max(self._bounds[5], vals[5])

    def set_bounds(
        self,
        xlim: Tuple[float, float],
        ylim: Tuple[float, float],
        zlim: Tuple[float, float],
    ) -> None:
        """Override automatic 3D axis limits while preserving strict equal-unit aspect ratio."""
        self._explicit_bounds = (
            (float(xlim[0]), float(xlim[1])),
            (float(ylim[0]), float(ylim[1])),
            (float(zlim[0]), float(zlim[1])),
        )

    def set_title(self, title: str, y: float = 0.96, fontsize: float = 11.4, color: Optional[str] = None) -> None:
        """Place a clean centered publication title above the 3D scene."""
        self._title_y = float(y)
        self.fig.suptitle(
            title,
            y=y,
            fontsize=fontsize,
            fontweight="bold",
            color=color or self.pal["primary"],
        )

    def add_colorbar(
        self,
        cmap_name: str,
        vmin: float,
        vmax: float,
        label: str,
        rect: Tuple[float, float, float, float] = (0.875, 0.22, 0.022, 0.56),
        ticks: Optional[Sequence[float]] = None,
    ) -> plt.Axes:
        """Attach a crisp matte scalar colorbar alongside the 3D scene."""
        self._cbar_rects.append((float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3])))
        cax = self.fig.add_axes(list(rect))
        sm = plt.cm.ScalarMappable(cmap=plt.get_cmap(cmap_name), norm=Normalize(vmin=vmin, vmax=vmax))
        sm.set_array([])
        cb = self.fig.colorbar(sm, cax=cax)
        cb.set_label(label, fontsize=9.2, color="#1F2933", labelpad=6)
        if ticks is not None:
            cb.set_ticks(list(ticks))
        cb.ax.tick_params(labelsize=8.4, colors="#2A323B")
        cb.outline.set_edgecolor("#64748B")
        cb.outline.set_linewidth(0.7)
        return cax

    def _append_shaded_grid(
        self,
        X: np.ndarray,
        Y: np.ndarray,
        Z: np.ndarray,
        base_rgb: Union[str, Tuple[float, float, float], np.ndarray],
        alpha: float = 1.0,
        ambient: float = 0.36,
        diffuse: float = 0.56,
        specular: float = 0.12,
        shininess: float = 20.0,
        two_sided: bool = True,
        flip_normal: bool = False,
        edgecolor: Optional[str] = None,
        edge_alpha: float = 0.25,
        linewidth: float = 0.0,
    ) -> None:
        """Shade a parametric quad grid and push its faces into the unified depth-sorted solid buffer."""
        self._register_points(X, Y, Z)
        shaded = _shade_surface(
            X, Y, Z, base_rgb=base_rgb, ls=self.ls,
            ambient=ambient, diffuse=diffuse, specular=specular,
            shininess=shininess, two_sided=two_sided, flip_normal=flip_normal,
            view_dir=self._view_dir,
        )
        quads = _quads_from_grid(X, Y, Z)
        ec_rgba = (*to_rgb(edgecolor), edge_alpha) if edgecolor else (0.0, 0.0, 0.0, 0.0)
        nf_u, nf_v = shaded.shape[:2]
        idx = 0
        for i in range(nf_u):
            for j in range(nf_v):
                r, g, b = shaded[i, j]
                self._solid_verts.append(quads[idx])
                self._solid_fcs.append((float(r), float(g), float(b), float(alpha)))
                self._solid_ecs.append(ec_rgba)
                self._solid_lws.append(float(linewidth))
                idx += 1

    def _append_flat_polygons(
        self,
        polys: List[np.ndarray],
        color: str,
        alpha: float = 1.0,
        edgecolor: Optional[str] = None,
        linewidth: float = 0.0,
        ambient: float = 0.44,
        diffuse: float = 0.48,
        specular: float = 0.06,
    ) -> None:
        """Shade and append arbitrary flat 3D polygons (caps, cut cross-sections) to solid buffer."""
        rgb_base = to_rgb(color)
        shaded_list = _shade_polygon_list(
            polys, rgb_base, ls=self.ls, view_dir=self._view_dir,
            ambient=ambient, diffuse=diffuse, specular=specular,
        )
        ec_rgba = (*to_rgb(edgecolor), 0.75) if edgecolor else (0.0, 0.0, 0.0, 0.0)
        for poly, rgb in zip(polys, shaded_list):
            self._register_points(poly[:, 0], poly[:, 1], poly[:, 2])
            self._solid_verts.append(poly)
            self._solid_fcs.append((rgb[0], rgb[1], rgb[2], float(alpha)))
            self._solid_ecs.append(ec_rgba)
            self._solid_lws.append(float(linewidth))

    # -----------------------------------------------------------------------
    # Ground Depth Anchor Grid
    # -----------------------------------------------------------------------
    def add_reference_grid(
        self,
        xlim: Tuple[float, float],
        ylim: Tuple[float, float],
        z_plane: float,
        n_lines: int = 7,
        line_color: str = "#CBD5E1",
        fill_color: str = "#F8FAFC",
        fill_alpha: float = 0.55,
        shadow_ellipses: Optional[Sequence[Tuple[float, float, float, float, float]]] = None,
    ) -> None:
        """Add a quiet ground shadow / reference datum plane beneath floating 3D objects."""
        x0, x1 = float(xlim[0]), float(xlim[1])
        y0, y1 = float(ylim[0]), float(ylim[1])
        z0 = float(z_plane)
        self._register_points(np.array([x0, x1]), np.array([y0, y1]), np.array([z0]))

        plate = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], dtype=float)
        poly = Poly3DCollection(
            [plate],
            facecolors=[(*to_rgb(fill_color), fill_alpha)],
            edgecolors=[(*to_rgb(line_color), 0.75)],
            linewidths=0.65,
            zorder=1,
        )
        self.ax.add_collection3d(poly)

        segs = []
        for xv in np.linspace(x0, x1, n_lines):
            segs.append(np.array([[xv, y0, z0 + 0.002], [xv, y1, z0 + 0.002]]))
        for yv in np.linspace(y0, y1, n_lines):
            segs.append(np.array([[x0, yv, z0 + 0.002], [x1, yv, z0 + 0.002]]))
        grid_lc = Line3DCollection(segs, colors=line_color, linewidths=0.55, linestyles="--", alpha=0.58, zorder=1.5)
        self.ax.add_collection3d(grid_lc)

        if shadow_ellipses:
            th = np.linspace(0.0, 2.0 * math.pi, 40)
            sh_polys = []
            sh_fcs = []
            for cx, cy, rx, ry, sh_alpha in shadow_ellipses:
                pts = np.column_stack([cx + rx * np.cos(th), cy + ry * np.sin(th), np.full_like(th, z0 + 0.006)])
                sh_polys.append(pts)
                sh_fcs.append((*to_rgb("#94A3B8"), float(sh_alpha)))
            sh_coll = Poly3DCollection(sh_polys, facecolors=sh_fcs, edgecolors="none", zorder=2)
            self.ax.add_collection3d(sh_coll)

    # -----------------------------------------------------------------------
    # Primitive 1: Smooth Revolved 3D Body (Fuselage, Nacelle, Pipe, Dome)
    # -----------------------------------------------------------------------
    def add_revolved_body(
        self,
        z_profile: Sequence[float],
        r_profile: Sequence[float],
        axis: str = "x",
        center: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        theta_range: Tuple[float, float] = (0.0, 2.0 * math.pi),
        color: str = "#8FA3B5",
        alpha: float = 1.0,
        n_theta: int = 48,
        centerline_offset: Optional[Sequence[float]] = None,
        specular: float = 0.16,
        cap_ends: bool = False,
    ) -> None:
        """Build a smoothly shaded 3D surface of revolution along 'x', 'y', or 'z'."""
        s = np.asarray(z_profile, dtype=float)
        r = np.asarray(r_profile, dtype=float)
        off = np.zeros_like(s) if centerline_offset is None else np.asarray(centerline_offset, dtype=float)
        th = np.linspace(float(theta_range[0]), float(theta_range[1]), int(n_theta))

        S, TH = np.meshgrid(s, th, indexing="ij")
        R, _ = np.meshgrid(r, th, indexing="ij")
        OFF, _ = np.meshgrid(off, th, indexing="ij")
        cx, cy, cz = float(center[0]), float(center[1]), float(center[2])

        ax_key = axis.strip().lower()
        if ax_key == "x":
            X = cx + S
            Y = cy + R * np.cos(TH)
            Z = cz + OFF + R * np.sin(TH)
        elif ax_key == "y":
            X = cx + R * np.cos(TH)
            Y = cy + S
            Z = cz + OFF + R * np.sin(TH)
        else:
            X = cx + OFF + R * np.cos(TH)
            Y = cy + R * np.sin(TH)
            Z = cz + S

        self._append_shaded_grid(X, Y, Z, base_rgb=color, alpha=alpha, specular=specular, shininess=22.0)

        if cap_ends and abs(theta_range[1] - theta_range[0]) >= 2.0 * math.pi - 1e-3:
            for idx_end in (0, -1):
                if r[idx_end] > 1e-4:
                    cap_pts = np.column_stack([X[idx_end, :-1], Y[idx_end, :-1], Z[idx_end, :-1]])
                    self._append_flat_polygons([cap_pts], color=color, alpha=alpha, specular=0.08)

    # -----------------------------------------------------------------------
    # Primitive 2: Finite-Wall-Thickness 3D Cutaway Cylinder / Vessel
    # -----------------------------------------------------------------------
    def add_cutaway_cylinder(
        self,
        r_inner: float,
        r_outer: float,
        z_min: float,
        z_max: float,
        center: Tuple[float, float] = (0.0, 0.0),
        theta_start_deg: float = 45.0,
        theta_end_deg: float = 315.0,
        outer_color: str = "#7B8794",
        inner_color: str = "#52606D",
        cut_color: str = "#CBD2D9",
        alpha: float = 1.0,
        cap_top: bool = True,
        cap_bottom: bool = True,
        n_theta: int = 56,
        n_z: int = 14,
        outline_cut: bool = True,
    ) -> None:
        """Build a finite-wall-thickness 3D cutaway cylindrical vessel with closed cut faces."""
        cx, cy = float(center[0]), float(center[1])
        ri, ro = float(r_inner), float(r_outer)
        t0 = math.radians(theta_start_deg)
        t1 = math.radians(theta_end_deg)
        th = np.linspace(t0, t1, int(n_theta))
        zv = np.linspace(float(z_min), float(z_max), int(n_z))
        TH, Z = np.meshgrid(th, zv, indexing="xy")

        # Outer curved wall
        Xo = cx + ro * np.cos(TH)
        Yo = cy + ro * np.sin(TH)
        self._append_shaded_grid(Xo, Yo, Z, base_rgb=outer_color, alpha=alpha, specular=0.14, shininess=18.0)

        # Inner curved wall (matte ceramic/refractory)
        Xi = cx + ri * np.cos(TH)
        Yi = cy + ri * np.sin(TH)
        self._append_shaded_grid(
            Xi, Yi, Z, base_rgb=inner_color, alpha=alpha,
            ambient=0.34, diffuse=0.52, specular=0.04, flip_normal=True,
        )

        # Top annular rim
        if cap_top:
            rr = np.array([ri, ro])
            R_top, TH_top = np.meshgrid(rr, th, indexing="ij")
            Xt = cx + R_top * np.cos(TH_top)
            Yt = cy + R_top * np.sin(TH_top)
            Zt = np.full_like(Xt, float(z_max))
            self._append_shaded_grid(Xt, Yt, Zt, base_rgb=cut_color, alpha=alpha, specular=0.08)

        # Bottom annular rim
        if cap_bottom:
            rr = np.array([ri, ro])
            R_bot, TH_bot = np.meshgrid(rr, th, indexing="ij")
            Xb = cx + R_bot * np.cos(TH_bot)
            Yb = cy + R_bot * np.sin(TH_bot)
            Zb = np.full_like(Xb, float(z_min))
            self._append_shaded_grid(Xb, Yb, Zb, base_rgb=cut_color, alpha=alpha, specular=0.06)

        # Two crisp flat radial cross-section cut faces closing the finite wall thickness
        if abs(theta_end_deg - theta_start_deg) < 359.5:
            r_cut = np.linspace(ri, ro, 3)
            z_cut = np.linspace(float(z_min), float(z_max), int(n_z))
            RC, ZC = np.meshgrid(r_cut, z_cut, indexing="xy")
            for ang in (t0, t1):
                Xc = cx + RC * math.cos(ang)
                Yc = cy + RC * math.sin(ang)
                self._append_shaded_grid(
                    Xc, Yc, ZC, base_rgb=cut_color, alpha=alpha,
                    ambient=0.46, diffuse=0.46, specular=0.05,
                )
                if outline_cut:
                    border = np.array([
                        [cx + ri * math.cos(ang), cy + ri * math.sin(ang), float(z_min)],
                        [cx + ro * math.cos(ang), cy + ro * math.sin(ang), float(z_min)],
                        [cx + ro * math.cos(ang), cy + ro * math.sin(ang), float(z_max)],
                        [cx + ri * math.cos(ang), cy + ri * math.sin(ang), float(z_max)],
                        [cx + ri * math.cos(ang), cy + ri * math.sin(ang), float(z_min)],
                    ], dtype=float)
                    self._solid_lines.append((border, "#334155", 0.95, 0.85, "-", 6))
                    for bi in range(len(border) - 1):
                        self._rim_segs_3d.append((border[bi], border[bi + 1]))

    def add_cutaway_revolved_shell(
        self,
        z_profile: Sequence[float],
        r_inner_profile: Sequence[float],
        r_outer_profile: Sequence[float],
        center: Tuple[float, float] = (0.0, 0.0),
        theta_start_deg: float = 0.0,
        theta_end_deg: float = 270.0,
        outer_color: str = "#7B8794",
        inner_color: str = "#52606D",
        cut_color: str = "#CBD2D9",
        alpha: float = 1.0,
        cap_top: bool = True,
        cap_bottom: bool = False,
        n_theta: int = 56,
        outline_cut: bool = True,
    ) -> None:
        """Build a finite-thickness cutaway revolved shell (domes, conical hoods, nozzles, flues)."""
        cx, cy = float(center[0]), float(center[1])
        zp = np.asarray(z_profile, dtype=float)
        ri = np.asarray(r_inner_profile, dtype=float)
        ro = np.asarray(r_outer_profile, dtype=float)
        t0 = math.radians(theta_start_deg)
        t1 = math.radians(theta_end_deg)
        th = np.linspace(t0, t1, int(n_theta))

        Z_g, TH_g = np.meshgrid(zp, th, indexing="ij")
        RO_g, _ = np.meshgrid(ro, th, indexing="ij")
        RI_g, _ = np.meshgrid(ri, th, indexing="ij")

        # Outer & inner contoured walls
        self._append_shaded_grid(cx + RO_g * np.cos(TH_g), cy + RO_g * np.sin(TH_g), Z_g, base_rgb=outer_color, alpha=alpha, specular=0.14)
        self._append_shaded_grid(
            cx + RI_g * np.cos(TH_g), cy + RI_g * np.sin(TH_g), Z_g,
            base_rgb=inner_color, alpha=alpha, ambient=0.34, diffuse=0.52, specular=0.04, flip_normal=True,
        )

        # Optional annular caps at ends
        if cap_top:
            rr = np.array([ri[-1], ro[-1]])
            R_c, TH_c = np.meshgrid(rr, th, indexing="ij")
            self._append_shaded_grid(
                cx + R_c * np.cos(TH_c), cy + R_c * np.sin(TH_c), np.full_like(R_c, zp[-1]),
                base_rgb=cut_color, alpha=alpha, specular=0.08,
            )
        if cap_bottom:
            rr = np.array([ri[0], ro[0]])
            R_c, TH_c = np.meshgrid(rr, th, indexing="ij")
            self._append_shaded_grid(
                cx + R_c * np.cos(TH_c), cy + R_c * np.sin(TH_c), np.full_like(R_c, zp[0]),
                base_rgb=cut_color, alpha=alpha, specular=0.06,
            )

        # Contoured radial cross-section cut faces
        if abs(theta_end_deg - theta_start_deg) < 359.5:
            frac = np.linspace(0.0, 1.0, 3)
            F_g, _ = np.meshgrid(frac, zp, indexing="xy")
            RI_c = np.repeat(ri[:, None], len(frac), axis=1)
            RO_c = np.repeat(ro[:, None], len(frac), axis=1)
            R_cut = RI_c + F_g * (RO_c - RI_c)
            Z_cut = np.repeat(zp[:, None], len(frac), axis=1)
            for ang in (t0, t1):
                Xc = cx + R_cut * math.cos(ang)
                Yc = cy + R_cut * math.sin(ang)
                self._append_shaded_grid(
                    Xc, Yc, Z_cut, base_rgb=cut_color, alpha=alpha,
                    ambient=0.46, diffuse=0.46, specular=0.05,
                )
                if outline_cut:
                    pts_in = np.column_stack([cx + ri * math.cos(ang), cy + ri * math.sin(ang), zp])
                    pts_out = np.column_stack([cx + ro * math.cos(ang), cy + ro * math.sin(ang), zp])[::-1]
                    border = np.vstack([pts_in, pts_out, pts_in[:1]])
                    self._solid_lines.append((border, "#334155", 0.95, 0.85, "-", 6))
                    for bi in range(len(border) - 1):
                        self._rim_segs_3d.append((border[bi], border[bi + 1]))

    # -----------------------------------------------------------------------
    # Primitive 3: 3D Swept Cambered Airfoil Wing / Tailplane / Blade
    # -----------------------------------------------------------------------
    def add_swept_airfoil(
        self,
        span_stations: Sequence[float],
        chord_stations: Sequence[float],
        x_le_stations: Sequence[float],
        z_stations: Sequence[float],
        thickness_ratio: float = 0.12,
        camber: float = 0.02,
        mirror_y: bool = True,
        color: str = "#A8B8C8",
        n_chord: int = 24,
        alpha: float = 1.0,
    ) -> None:
        """Build a shaded 3D NACA cambered swept wing with closed wingtips and optional Y-mirroring."""
        ys = np.asarray(span_stations, dtype=float)
        cs = np.asarray(chord_stations, dtype=float)
        xles = np.asarray(x_le_stations, dtype=float)
        zs = np.asarray(z_stations, dtype=float)
        xc, zu, zl = _naca_cambered_profile(n_pts=n_chord, thickness_ratio=thickness_ratio, camber=camber)

        sides = (1.0, -1.0) if mirror_y else (1.0,)
        n_sp = len(ys)
        for sign in sides:
            Xu = np.zeros((n_sp, n_chord))
            Yu = np.zeros((n_sp, n_chord))
            Zu = np.zeros((n_sp, n_chord))
            Xl = np.zeros((n_sp, n_chord))
            Yl = np.zeros((n_sp, n_chord))
            Zl = np.zeros((n_sp, n_chord))
            for i in range(n_sp):
                Xu[i, :] = xles[i] + cs[i] * xc
                Yu[i, :] = sign * ys[i]
                Zu[i, :] = zs[i] + cs[i] * zu
                Xl[i, :] = xles[i] + cs[i] * xc
                Yl[i, :] = sign * ys[i]
                Zl[i, :] = zs[i] + cs[i] * zl

            self._append_shaded_grid(Xu, Yu, Zu, base_rgb=color, alpha=alpha, specular=0.18, shininess=24.0)
            self._append_shaded_grid(Xl, Yl, Zl, base_rgb=color, alpha=alpha, specular=0.10, flip_normal=True)

            # Close outer wingtip airfoil cap cleanly
            tip_x = np.concatenate([Xu[-1, :], Xl[-1, ::-1]])
            tip_y = np.full_like(tip_x, sign * ys[-1])
            tip_z = np.concatenate([Zu[-1, :], Zl[-1, ::-1]])
            tip_poly = np.column_stack([tip_x, tip_y, tip_z])
            self._append_flat_polygons([tip_poly], color=color, alpha=alpha, specular=0.10)

    # -----------------------------------------------------------------------
    # Primitive 4: 3D Vertical Stabilizer / Fin / Keel
    # -----------------------------------------------------------------------
    def add_vertical_fin(
        self,
        z_stations: Sequence[float],
        chord_stations: Sequence[float],
        x_le_stations: Sequence[float],
        thickness_ratio: float = 0.10,
        y_center: float = 0.0,
        color: str = "#6C8299",
        n_chord: int = 20,
        alpha: float = 1.0,
    ) -> None:
        """Build a shaded 3D symmetric vertical fin / stabilizer with closed tip cap."""
        zs = np.asarray(z_stations, dtype=float)
        cs = np.asarray(chord_stations, dtype=float)
        xles = np.asarray(x_le_stations, dtype=float)
        xc, yu, yl = _naca_cambered_profile(n_pts=n_chord, thickness_ratio=thickness_ratio, camber=0.0)
        n_st = len(zs)

        Xp = np.zeros((n_st, n_chord))
        Yp = np.zeros((n_st, n_chord))
        Zp = np.zeros((n_st, n_chord))
        Xm = np.zeros((n_st, n_chord))
        Ym = np.zeros((n_st, n_chord))
        Zm = np.zeros((n_st, n_chord))
        for i in range(n_st):
            Xp[i, :] = xles[i] + cs[i] * xc
            Yp[i, :] = y_center + cs[i] * yu
            Zp[i, :] = zs[i]
            Xm[i, :] = xles[i] + cs[i] * xc
            Ym[i, :] = y_center + cs[i] * yl
            Zm[i, :] = zs[i]

        self._append_shaded_grid(Xp, Yp, Zp, base_rgb=color, alpha=alpha, specular=0.14)
        self._append_shaded_grid(Xm, Ym, Zm, base_rgb=color, alpha=alpha, specular=0.14, flip_normal=True)

        tip_x = np.concatenate([Xp[-1, :], Xm[-1, ::-1]])
        tip_y = np.concatenate([Yp[-1, :], Ym[-1, ::-1]])
        tip_z = np.full_like(tip_x, zs[-1])
        self._append_flat_polygons([np.column_stack([tip_x, tip_y, tip_z])], color=color, alpha=alpha)

    # -----------------------------------------------------------------------
    # Primitive 5: 3D Interior Scalar-Field Slice (Temperature / Pressure)
    # -----------------------------------------------------------------------
    def add_3d_field_slice(
        self,
        X: np.ndarray,
        Y: np.ndarray,
        Z: np.ndarray,
        scalars: np.ndarray,
        cmap: str = "mcm_amber_seq",
        vmin: Optional[float] = None,
        vmax: Optional[float] = None,
        alpha: float = 0.88,
        add_contours: bool = True,
        contour_levels: int = 6,
        contour_color: str = "#1F2933",
    ) -> Tuple[float, float]:
        """Paint a matte scalar physical field onto an interior 3D cutaway plane with optional isotherms."""
        Xa = np.asarray(X, dtype=float)
        Ya = np.asarray(Y, dtype=float)
        Za = np.asarray(Z, dtype=float)
        Sa = np.asarray(scalars, dtype=float)

        lo = float(np.nanmin(Sa)) if vmin is None else float(vmin)
        hi = float(np.nanmax(Sa)) if vmax is None else float(vmax)
        if hi <= lo:
            hi = lo + 1.0

        cm_obj = plt.get_cmap(cmap)
        norm = Normalize(vmin=lo, vmax=hi)
        rgb_grid = cm_obj(norm(Sa))[:, :, :3]

        # Subtle flat-dominant shading preserves exact quantitative colorbar fidelity
        self._append_shaded_grid(
            Xa, Ya, Za, base_rgb=rgb_grid, alpha=alpha,
            ambient=0.84, diffuse=0.16, specular=0.0, two_sided=True,
        )

        if add_contours:
            # Extract 2D parametric contour lines in index coordinates (u, v) and map onto (X, Y, Z)
            m, n = Sa.shape
            U, V = np.meshgrid(np.arange(n, dtype=float), np.arange(m, dtype=float))
            levels = np.linspace(lo + 0.12 * (hi - lo), hi - 0.12 * (hi - lo), int(contour_levels))
            tmp_fig, tmp_ax = plt.subplots(figsize=(2, 2))
            try:
                cs = tmp_ax.contour(U, V, Sa, levels=levels)
                all_segs = getattr(cs, "allsegs", [])
                for level_segs in all_segs:
                    for seg in level_segs:
                        if len(seg) < 2:
                            continue
                        u_s = np.clip(seg[:, 0], 0.0, n - 1.0001)
                        v_s = np.clip(seg[:, 1], 0.0, m - 1.0001)
                        j0 = np.floor(u_s).astype(int)
                        i0 = np.floor(v_s).astype(int)
                        du = u_s - j0
                        dv = v_s - i0
                        j1 = np.minimum(j0 + 1, n - 1)
                        i1 = np.minimum(i0 + 1, m - 1)

                        def _bilerp(G: np.ndarray) -> np.ndarray:
                            return (
                                (1.0 - dv) * (1.0 - du) * G[i0, j0]
                                + (1.0 - dv) * du * G[i0, j1]
                                + dv * (1.0 - du) * G[i1, j0]
                                + dv * du * G[i1, j1]
                            )

                        pts_3d = np.column_stack([_bilerp(Xa), _bilerp(Ya), _bilerp(Za)])
                        self._solid_lines.append((pts_3d, contour_color, 0.58, 0.52, "-", 5.2))
            finally:
                plt.close(tmp_fig)
        return lo, hi

    # -----------------------------------------------------------------------
    # Primitive 6: 3D Motion Streamlines with Solid 3D Conical Arrowheads
    # -----------------------------------------------------------------------
    def add_motion_streamline(
        self,
        xs: Sequence[float],
        ys: Sequence[float],
        zs: Sequence[float],
        values: Optional[Sequence[float]] = None,
        cmap: str = "mcm_teal_seq",
        color: str = "#2E6D75",
        lw: float = 2.0,
        alpha: float = 0.92,
        arrow_fracs: Sequence[float] = (0.35, 0.72),
        arrow_len: float = 0.35,
        vmin: Optional[float] = None,
        vmax: Optional[float] = None,
        halo: bool = False,
        alpha_taper: Union[bool, Tuple[float, float]] = False,
        zorder: int = 8,
    ) -> None:
        """Draw a smooth 3D motion streamline with optional scalar coloring and solid 3D cone tips."""
        xa = np.asarray(xs, dtype=float)
        ya = np.asarray(ys, dtype=float)
        za = np.asarray(zs, dtype=float)
        if len(xa) < 2:
            return
        self._register_points(xa, ya, za)
        pts = np.column_stack([xa, ya, za])
        # Subsample points for 2D silhouette tracking so callouts never collide with streamlines
        stride = max(1, len(pts) // 24)
        self._stream_pts_3d.append(pts[::stride])

        deltas = np.diff(pts, axis=0)
        seg_lens = np.linalg.norm(deltas, axis=1)
        cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
        total_len = float(cum[-1])

        # Compute optional silky upstream/downstream alpha taper (eliminates harsh truncated ends)
        n_segs = len(pts) - 1
        seg_alpha = np.full(n_segs, float(alpha), dtype=float)
        if alpha_taper and total_len > 1e-6:
            if isinstance(alpha_taper, tuple) and len(alpha_taper) == 2:
                f_in, f_out = float(alpha_taper[0]), float(alpha_taper[1])
            else:
                f_in, f_out = 0.16, 0.20
            u_mid = 0.5 * (cum[:-1] + cum[1:]) / total_len
            env = np.ones(n_segs, dtype=float)
            if f_in > 1e-4:
                m_in = u_mid < f_in
                env[m_in] *= 0.5 * (1.0 - np.cos(math.pi * (u_mid[m_in] / f_in)))
            if f_out > 1e-4:
                m_out = u_mid > (1.0 - f_out)
                env[m_out] *= 0.5 * (1.0 - np.cos(math.pi * ((1.0 - u_mid[m_out]) / f_out)))
            seg_alpha = float(alpha) * np.clip(env, 0.03, 1.0)

        if halo:
            self.ax.plot(
                xa, ya, za, color="#FFFFFF", lw=lw + 1.5, alpha=0.76,
                solid_capstyle="round", zorder=zorder - 0.3,
            )

        cm_obj = plt.get_cmap(cmap)
        norm = None
        segs = np.stack([pts[:-1], pts[1:]], axis=1)
        if values is not None:
            va = np.asarray(values, dtype=float)
            lo = float(np.nanmin(va)) if vmin is None else float(vmin)
            hi = float(np.nanmax(va)) if vmax is None else float(vmax)
            if hi <= lo:
                hi = lo + 1.0
            norm = Normalize(vmin=lo, vmax=hi)
            mid_v = 0.5 * (va[:-1] + va[1:])
            seg_cols = cm_obj(norm(mid_v))
            seg_cols[:, 3] = seg_alpha
            lc = Line3DCollection(segs, colors=seg_cols, linewidths=lw, capstyle="round", zorder=zorder)
            self.ax.add_collection3d(lc)
        else:
            va = None
            if alpha_taper:
                r_c, g_c, b_c = to_rgb(color)
                seg_cols = np.column_stack([
                    np.full(n_segs, r_c), np.full(n_segs, g_c), np.full(n_segs, b_c), seg_alpha
                ])
                lc = Line3DCollection(segs, colors=seg_cols, linewidths=lw, capstyle="round", zorder=zorder)
                self.ax.add_collection3d(lc)
            else:
                self.ax.plot(xa, ya, za, color=color, lw=lw, alpha=alpha, zorder=zorder)

        # Defer 3D cone placement until finalize() when 3D->2D projection is exact for de-overlapping
        if total_len < 1e-6 or not arrow_fracs:
            return

        for frac in arrow_fracs:
            self._pending_stream_cones.append(
                {
                    "pts": pts,
                    "cum": cum,
                    "total_len": total_len,
                    "frac": float(np.clip(frac, 0.04, 0.96)),
                    "arrow_len": float(arrow_len),
                    "values": va,
                    "cm_obj": cm_obj,
                    "norm": norm,
                    "color": color,
                    "alpha": float(alpha),
                    "zorder": int(zorder) + 1,
                }
            )

    # -----------------------------------------------------------------------
    # Primitive 7: Expanding 3D Helical Vortex Trail
    # -----------------------------------------------------------------------
    def add_helical_vortex(
        self,
        x_start: float,
        x_end: float,
        y0: float,
        z0: float,
        r_start: float = 0.08,
        r_end: float = 0.45,
        turns: float = 2.6,
        direction: int = 1,
        color: str = "#3A6B8C",
        lw: float = 1.6,
        alpha: float = 0.78,
        phase_offset: float = 0.0,
        arrow_fracs: Sequence[float] = (0.36, 0.76),
        arrow_len: float = 0.28,
        zorder: int = 8,
    ) -> None:
        """Draw an expanding 3D helical vortex filament with directional 3D arrowheads."""
        t = np.linspace(0.0, 1.0, 140)
        xs = x_start + t * (x_end - x_start)
        rad = r_start + (r_end - r_start) * np.power(t, 0.85)
        ang = phase_offset + float(direction) * 2.0 * math.pi * turns * t
        # Slight upward vortex-sheet roll-up drift + radial expansion
        ys = y0 + rad * np.cos(ang)
        zs = z0 + 0.14 * t + rad * np.sin(ang)
        self.add_motion_streamline(
            xs, ys, zs,
            color=color, lw=lw, alpha=alpha,
            arrow_fracs=arrow_fracs, arrow_len=arrow_len, zorder=zorder,
        )

    # -----------------------------------------------------------------------
    # Primitive 7b: Multi-Strand 3D CFD Fluid Streamline + Stream-Ribbon Bundle
    # -----------------------------------------------------------------------
    def add_fluid_stream_bundle(
        self,
        curves: Sequence[Tuple[Sequence[float], Sequence[float], Sequence[float]]],
        values_list: Optional[Sequence[Sequence[float]]] = None,
        cmap: str = "mcm_aero_speed",
        lw_hero: float = 2.2,
        lw_companion: float = 1.15,
        alpha_hero: float = 0.95,
        alpha_companion: float = 0.72,
        hero_indices: Sequence[int] = (),
        arrow_fracs: Union[Sequence[float], Dict[int, Sequence[float]]] = (0.55,),
        arrow_len: float = 0.34,
        ribbon_pairs: Sequence[Tuple[int, int]] = (),
        ribbon_alpha: float = 0.18,
        vmin: Optional[float] = None,
        vmax: Optional[float] = None,
        halo_hero: bool = False,
        alpha_taper: Union[bool, Tuple[float, float]] = True,
        zorder: int = 8,
    ) -> None:
        """Render a dense, silky 3D CFD fluid sheet separating strand density from cone density.

        Companion filaments carry continuous velocity/temperature coloring with ZERO arrowheads
        so the field feels genuinely fluid, while sparse `hero_indices` carry bolder weight and
        de-overlapped 3D cone arrowheads. Optional `ribbon_pairs` bridge adjacent streamlines
        with end-tapered translucent 3D stream-ribbons for true volumetric fluid-sheet depth.
        """
        n_curves = len(curves)
        if n_curves == 0:
            return

        pts_list: List[np.ndarray] = []
        vals_arr: List[Optional[np.ndarray]] = []
        all_v: List[float] = []

        for i, curve in enumerate(curves):
            xa = np.asarray(curve[0], dtype=float)
            ya = np.asarray(curve[1], dtype=float)
            za = np.asarray(curve[2], dtype=float)
            pts_list.append(np.column_stack([xa, ya, za]))
            if values_list is not None and i < len(values_list) and values_list[i] is not None:
                va = np.asarray(values_list[i], dtype=float)
                vals_arr.append(va)
                all_v.extend([float(np.nanmin(va)), float(np.nanmax(va))])
            else:
                vals_arr.append(None)

        if values_list is not None and all_v:
            lo = float(min(all_v)) if vmin is None else float(vmin)
            hi = float(max(all_v)) if vmax is None else float(vmax)
        else:
            lo = 0.0 if vmin is None else float(vmin)
            hi = 1.0 if vmax is None else float(vmax)
        if hi <= lo:
            hi = lo + 1.0

        cm_obj = plt.get_cmap(cmap)
        norm = Normalize(vmin=lo, vmax=hi)

        # 1. Optional end-tapered translucent 3D stream-ribbons bridging adjacent streamlines
        if ribbon_pairs and ribbon_alpha > 0.0:
            rib_quads: List[np.ndarray] = []
            rib_fcs: List[Tuple[float, float, float, float]] = []
            for ia, ib in ribbon_pairs:
                if not (0 <= ia < n_curves and 0 <= ib < n_curves):
                    continue
                pa = pts_list[ia]
                pb = pts_list[ib]
                if len(pa) < 2 or len(pb) < 2:
                    continue
                n_rib = min(58, max(24, min(len(pa), len(pb))))
                ua = np.linspace(0.0, 1.0, len(pa))
                ub = np.linspace(0.0, 1.0, len(pb))
                ur = np.linspace(0.0, 1.0, n_rib)
                pa_r = np.column_stack([np.interp(ur, ua, pa[:, d]) for d in range(3)])
                pb_r = np.column_stack([np.interp(ur, ub, pb[:, d]) for d in range(3)])
                va_raw = vals_arr[ia]
                vb_raw = vals_arr[ib]
                va_r = np.interp(ur, ua, va_raw) if va_raw is not None else np.full(n_rib, 0.5 * (lo + hi))
                vb_r = np.interp(ur, ub, vb_raw) if vb_raw is not None else np.full(n_rib, 0.5 * (lo + hi))

                for k in range(n_rib - 1):
                    u_mid = 0.5 * (ur[k] + ur[k + 1])
                    # Softly materialize upstream and dissolve downstream (zero blunt ribbon ends)
                    fade = float(math.sin(math.pi * u_mid) ** 0.55)
                    q_alpha = float(ribbon_alpha) * fade
                    if q_alpha < 0.012:
                        continue
                    v_mid = 0.25 * float(va_r[k] + va_r[k + 1] + vb_r[k] + vb_r[k + 1])
                    rgb = cm_obj(norm(v_mid))[:3]
                    quad = np.array([pa_r[k], pa_r[k + 1], pb_r[k + 1], pb_r[k]], dtype=float)
                    rib_quads.append(quad)
                    rib_fcs.append((float(rgb[0]), float(rgb[1]), float(rgb[2]), q_alpha))

            if rib_quads:
                rib_coll = Poly3DCollection(
                    rib_quads,
                    facecolors=rib_fcs,
                    edgecolors="none",
                    antialiaseds=True,
                    zorder=max(4.5, float(zorder) - 0.7),
                )
                self.ax.add_collection3d(rib_coll)

        # 2. Render companion fluid filaments first, then hero directional strands on top
        hero_set = set(int(h) for h in hero_indices)
        order = [i for i in range(n_curves) if i not in hero_set] + [i for i in range(n_curves) if i in hero_set]
        for i in order:
            pts = pts_list[i]
            if len(pts) < 2:
                continue
            va = vals_arr[i]
            is_hero = i in hero_set
            if is_hero:
                if isinstance(arrow_fracs, dict):
                    a_fracs = tuple(arrow_fracs.get(i, ()))
                else:
                    a_fracs = tuple(arrow_fracs)
                lw_i = float(lw_hero)
                alp_i = float(alpha_hero)
                zo_i = int(zorder)
            else:
                a_fracs = ()
                lw_i = float(lw_companion)
                alp_i = float(alpha_companion)
                zo_i = int(zorder)

            self.add_motion_streamline(
                pts[:, 0], pts[:, 1], pts[:, 2],
                values=va,
                cmap=cmap,
                lw=lw_i,
                alpha=alp_i,
                arrow_fracs=a_fracs,
                arrow_len=arrow_len,
                vmin=lo,
                vmax=hi,
                halo=(halo_hero and is_hero),
                alpha_taper=alpha_taper,
                zorder=zo_i,
            )

    # -----------------------------------------------------------------------
    # Primitive 7c: Multi-Strand Braided 3D Helical Vortex Tube
    # -----------------------------------------------------------------------
    def add_vortex_bundle(
        self,
        x_start: float,
        x_end: float,
        y0: float,
        z0: float,
        r_start: float = 0.06,
        r_end: float = 0.52,
        turns: float = 3.2,
        direction: int = 1,
        n_strands: int = 4,
        cmap: str = "mcm_aero_speed",
        lw_core: float = 1.9,
        lw_strand: float = 1.1,
        alpha: float = 0.84,
        arrow_fracs: Sequence[float] = (0.42, 0.78),
        arrow_len: float = 0.28,
        vmin: float = 0.86,
        vmax: float = 1.42,
        zorder: int = 8,
    ) -> Tuple[float, float, float]:
        """Render a braided multi-strand 3D helical vortex roll-up tube with sparse cones.

        Combines an inner vortex core filament, `n_strands` phase-shifted braided outer strands
        with radial stratification, a subtle translucent helical ribbon, and de-overlapped cones
        only on the outer hero strand. Returns an outer trailing crest point for clean callouts.
        """
        n_str = max(2, int(n_strands))
        t = np.linspace(0.0, 1.0, 170)
        xs = x_start + t * (x_end - x_start)
        rad_env = r_start + (r_end - r_start) * np.power(t, 0.82)
        y_drift = -np.sign(y0) * 0.10 * np.power(t, 0.90) if abs(y0) > 1e-3 else np.zeros_like(t)
        z_drift = 0.16 * np.power(t, 0.92)

        curves: List[Tuple[np.ndarray, np.ndarray, np.ndarray]] = []
        vals_list: List[np.ndarray] = []

        # Braided outer vortex strands (strand 0 = hero strand carrying directional cone(s))
        hero_pts: Optional[np.ndarray] = None
        for k in range(n_str):
            ph = 0.30 + (2.0 * math.pi * k) / float(n_str)
            r_scale = 0.76 + 0.38 * (k / float(max(n_str - 1, 1)))
            trn_k = float(turns) * (0.97 + 0.06 * (k % 2))
            ang = ph + float(direction) * 2.0 * math.pi * trn_k * t
            rad_k = rad_env * r_scale
            ys = y0 + y_drift + rad_k * np.cos(ang)
            zs = z0 + z_drift + rad_k * np.sin(ang)
            # High swirl speed near tight wingtip core tapering smoothly into wake
            swirl_v = (
                (1.30 - 0.03 * (k % 2))
                - 0.34 * np.power(t, 0.78)
                + 0.045 * np.sin(ang)
            )
            curves.append((xs, ys, zs))
            vals_list.append(swirl_v)
            if k == 0:
                hero_pts = np.column_stack([xs, ys, zs])

        # Subtle tight inner vortex core filament for genuine fluid roll-up density
        ang_c = 0.15 + float(direction) * 2.0 * math.pi * (1.12 * float(turns)) * t
        rad_c = 0.28 * rad_env
        ys_c = y0 + y_drift + rad_c * np.cos(ang_c)
        zs_c = z0 + z_drift + rad_c * np.sin(ang_c)
        vals_c = 1.35 - 0.36 * np.power(t, 0.76)
        curves.append((xs, ys_c, zs_c))
        vals_list.append(vals_c)

        self.add_fluid_stream_bundle(
            curves=curves,
            values_list=vals_list,
            cmap=cmap,
            lw_hero=lw_core,
            lw_companion=lw_strand,
            alpha_hero=min(1.0, alpha + 0.08),
            alpha_companion=alpha * 0.84,
            hero_indices=(0,),
            arrow_fracs={0: tuple(arrow_fracs)},
            arrow_len=arrow_len,
            ribbon_pairs=((0, 1),) if n_str >= 2 else (),
            ribbon_alpha=0.11,
            vmin=vmin,
            vmax=vmax,
            halo_hero=False,
            alpha_taper=(0.04, 0.26),
            zorder=zorder,
        )

        # Return an unobstructed outer crest anchor on the trailing segment of the hero strand
        assert hero_pts is not None
        i_anc = int(0.84 * (len(hero_pts) - 1))
        return (float(hero_pts[i_anc, 0]), float(hero_pts[i_anc, 1]), float(hero_pts[i_anc, 2]))

    # -----------------------------------------------------------------------
    # Primitive 7d: Nested Concentric 3D Convective Circulation Eddy Bundle
    # -----------------------------------------------------------------------
    def add_convective_eddy_bundle(
        self,
        loops: Sequence[Tuple[Sequence[float], Sequence[float], Sequence[float]]],
        temps_list: Sequence[Sequence[float]],
        cmap: str = "mcm_convect_div",
        lw_hero: float = 2.1,
        lw_nested: float = 1.25,
        alpha_hero: float = 0.96,
        alpha_nested: float = 0.82,
        hero_indices: Sequence[int] = (0,),
        arrow_specs: Sequence[Tuple[int, float]] = (),
        arrow_len: float = 0.27,
        vmin: float = 700.0,
        vmax: float = 1700.0,
        halo_hero: bool = False,
        zorder: int = 9,
    ) -> None:
        """Render nested concentric 3D convective eddy loops with continuous thermal gradients.

        Every loop shifts smoothly from hot buoyant rise -> cooling dome turnaround -> cool
        descending wall boundary layer -> re-heating hearth return. Sparse directional 3D cones
        are placed strictly at `arrow_specs` (`(loop_idx, frac)`) via the anti-overlap solver.
        """
        n_loops = len(loops)
        if n_loops == 0:
            return
        hero_set = set(int(h) for h in hero_indices)
        arrow_map: Dict[int, List[float]] = {}
        for l_idx, frac in arrow_specs:
            arrow_map.setdefault(int(l_idx), []).append(float(frac))

        # Draw nested companion rings first, then hero rings cleanly on top
        order = [i for i in range(n_loops) if i not in hero_set] + [i for i in range(n_loops) if i in hero_set]
        for i in order:
            xs, ys, zs = loops[i]
            temps = temps_list[i]
            is_hero = i in hero_set
            self.add_motion_streamline(
                xs, ys, zs,
                values=temps,
                cmap=cmap,
                lw=(lw_hero if is_hero else lw_nested),
                alpha=(alpha_hero if is_hero else alpha_nested),
                arrow_fracs=tuple(arrow_map.get(i, ())),
                arrow_len=arrow_len,
                vmin=vmin,
                vmax=vmax,
                halo=(halo_hero and is_hero),
                zorder=zorder,
            )

    # -----------------------------------------------------------------------
    # Primitive 8: Bold 3D Physical Force / Flux Vector
    # -----------------------------------------------------------------------
    def add_force_vector(
        self,
        origin: Sequence[float],
        vec: Sequence[float],
        color: str = "#1D3557",
        lw: float = 2.4,
        label: str = "",
        label_offset: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        arrow_ratio: float = 0.18,
        fontsize: float = 9.8,
        zorder: int = 10,
    ) -> None:
        """Draw a bold 3D physical vector with solid conical arrowhead and frameless label."""
        p0 = np.asarray(origin, dtype=float)
        dv = np.asarray(vec, dtype=float)
        mag = float(np.linalg.norm(dv))
        if mag < 1e-9:
            return
        d_hat = dv / mag
        tip = p0 + dv
        head_len = max(0.24, float(arrow_ratio) * mag)
        shaft_end = tip - 0.85 * head_len * d_hat

        self._register_points(np.array([p0[0], tip[0]]), np.array([p0[1], tip[1]]), np.array([p0[2], tip[2]]))
        self.ax.plot([p0[0], shaft_end[0]], [p0[1], shaft_end[1]], [p0[2], shaft_end[2]], color="#FFFFFF", lw=lw + 1.6, alpha=0.80, zorder=zorder - 0.2)
        self.ax.plot([p0[0], shaft_end[0]], [p0[1], shaft_end[1]], [p0[2], shaft_end[2]], color=color, lw=lw, solid_capstyle="round", zorder=zorder)

        tris = _cone_mesh(tip, d_hat, length=head_len, radius=0.34 * head_len, n_sides=12)
        shaded = _shade_polygon_list(tris, to_rgb(color), ls=self.ls, view_dir=self._view_dir, ambient=0.45, diffuse=0.50)
        self._front_polys.append((tris, [(r, g, b, 0.98) for (r, g, b) in shaded], zorder + 1))

        cone_center = tip - 0.50 * head_len * d_hat
        self._force_vectors_3d.append(
            {
                "origin": p0.copy(),
                "tip": tip.copy(),
                "cone_center": cone_center.copy(),
                "head_len": float(head_len),
            }
        )

        if label:
            lbl_pt = tip + np.asarray(label_offset, dtype=float)
            self._register_points(np.array([lbl_pt[0]]), np.array([lbl_pt[1]]), np.array([lbl_pt[2]]))
            self._vector_labels.append(((float(lbl_pt[0]), float(lbl_pt[1]), float(lbl_pt[2])), label, color, fontsize))

    # -----------------------------------------------------------------------
    # Primitive 9: Depth-Cued 3D Tracer Particles
    # -----------------------------------------------------------------------
    def add_3d_particles(
        self,
        xs: Sequence[float],
        ys: Sequence[float],
        zs: Sequence[float],
        values: Optional[Sequence[float]] = None,
        cmap: str = "mcm_amber_seq",
        color: str = "#C47D3B",
        s: float = 24.0,
        alpha: float = 0.88,
        edgecolor: str = "#334155",
        zorder: int = 9,
    ) -> None:
        """Render 3D suspended tracer particles / embers inside a flow domain."""
        xa = np.asarray(xs, dtype=float)
        ya = np.asarray(ys, dtype=float)
        za = np.asarray(zs, dtype=float)
        if xa.size == 0:
            return
        self._register_points(xa, ya, za)
        if values is not None:
            va = np.asarray(values, dtype=float)
            self.ax.scatter(
                xa, ya, za, c=va, cmap=cmap, s=s, alpha=alpha,
                edgecolors=edgecolor, linewidths=0.45, depthshade=True, zorder=zorder,
            )
        else:
            self.ax.scatter(
                xa, ya, za, color=color, s=s, alpha=alpha,
                edgecolors=edgecolor, linewidths=0.45, depthshade=True, zorder=zorder,
            )

    # -----------------------------------------------------------------------
    # Primitive 10: Frameless Projected Engineering Callout (Auto Clean Layout)
    # -----------------------------------------------------------------------
    def add_frameless_callout(
        self,
        pt_3d: Sequence[float],
        xy_text_frac: Optional[Tuple[float, float]] = None,
        text: str = "",
        color: str = "#1F2933",
        leader_color: str = "#52606D",
        ha: Optional[str] = None,
        va: str = "center",
        fontsize: float = 9.2,
        side: Optional[str] = None,
        auto_layout: bool = True,
    ) -> None:
        """Queue a bare frameless callout (no box, thin horizontal-first leader + dot anchor).

        When `auto_layout=True` (default), `xy_text_frac` is optional (used only as a soft side
        hint near the centerline); `layout_callouts()` automatically computes crisp, same-side,
        monotonic, non-crossing horizontal-first pointer coordinates outside the 3D silhouette.
        """
        norm_side: Optional[str] = None
        if side is not None:
            s_lo = str(side).strip().lower()
            if s_lo in ("left", "right"):
                norm_side = s_lo
        xy_opt = (
            (float(xy_text_frac[0]), float(xy_text_frac[1]))
            if xy_text_frac is not None
            else None
        )
        self._callouts.append(
            {
                "pt_3d": (float(pt_3d[0]), float(pt_3d[1]), float(pt_3d[2])),
                "xy_text_frac": xy_opt,
                "text": str(text),
                "color": color,
                "leader_color": leader_color,
                "ha": ha,
                "va": va,
                "fontsize": float(fontsize),
                "side": norm_side,
                "auto_layout": bool(auto_layout),
            }
        )

    # -----------------------------------------------------------------------
    # Implicit Constraint 1: 3D Arrowhead 2D-Projected De-Overlapping Registry
    # -----------------------------------------------------------------------
    def _proj_to_fig(self, pt3: Sequence[float]) -> Tuple[float, float]:
        """Project a 3D world point into 2D figure fraction coordinates [0, 1]^2."""
        x2, y2, _ = proj3d.proj_transform(float(pt3[0]), float(pt3[1]), float(pt3[2]), self.ax.get_proj())
        disp = self.ax.transData.transform([x2, y2])
        inv_fig = self.fig.transFigure.inverted()
        fx, fy = inv_fig.transform(disp)
        return float(fx), float(fy)

    def _register_3d_arrow_screen_pos(
        self,
        center_2d: Tuple[float, float],
        tip_2d: Optional[Tuple[float, float]] = None,
        kind: str = "stream",
        min_sep: Optional[float] = None,
        force_accept: bool = False,
        rim_segs_2d: Optional[Sequence[Tuple[Tuple[float, float], Tuple[float, float]]]] = None,
        force_segs_2d: Optional[Sequence[Tuple[Tuple[float, float], Tuple[float, float]]]] = None,
    ) -> bool:
        """Check 2D screen separation of a 3D arrowhead against prior cones, shafts & cutaway rims."""
        sep = float(self.min_arrow_sep if min_sep is None else min_sep)
        cx, cy = float(center_2d[0]), float(center_2d[1])
        tx, ty = (float(tip_2d[0]), float(tip_2d[1])) if tip_2d is not None else (cx, cy)

        if not force_accept:
            # 1. Check distance against every previously accepted 3D arrowhead
            for prev in self._placed_arrows_2d:
                px, py = prev["center"]
                ptx, pty = prev["tip"]
                if math.hypot(cx - px, cy - py) < sep:
                    return False
                if math.hypot(tx - ptx, ty - pty) < 0.88 * sep:
                    return False
                if math.hypot(tx - px, ty - py) < 0.86 * sep:
                    return False
                if math.hypot(cx - ptx, cy - pty) < 0.86 * sep:
                    return False

            # 2. Keep streamline/vortex cones clear of bold force-vector shafts
            if force_segs_2d:
                for (x1, y1), (x2, y2) in force_segs_2d:
                    if _dist_pt_to_seg_2d(cx, cy, x1, y1, x2, y2) < 0.030:
                        return False
                    if _dist_pt_to_seg_2d(tx, ty, x1, y1, x2, y2) < 0.024:
                        return False

            # 3. Keep streamline cones clear of cutaway solid wall rims
            if rim_segs_2d:
                for (x1, y1), (x2, y2) in rim_segs_2d:
                    if _dist_pt_to_seg_2d(cx, cy, x1, y1, x2, y2) < 0.016:
                        return False

        self._placed_arrows_2d.append({"center": (cx, cy), "tip": (tx, ty), "kind": kind})
        return True

    def _place_deferred_stream_cones(
        self,
        rim_segs_2d: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]],
        force_segs_2d: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]],
    ) -> None:
        """Resolve all deferred streamline/vortex cones with automatic sliding & overlap filtering."""
        slide_offsets = (0.0, 0.08, -0.08, 0.14, -0.14, 0.04, -0.04, 0.20, -0.20)
        for item in self._pending_stream_cones:
            pts: np.ndarray = item["pts"]  # type: ignore[assignment]
            cum: np.ndarray = item["cum"]  # type: ignore[assignment]
            total_len: float = float(item["total_len"])
            base_frac: float = float(item["frac"])
            arrow_len: float = float(item["arrow_len"])
            va = item["values"]
            cm_obj = item["cm_obj"]
            norm = item["norm"]
            color = str(item["color"])
            alpha = float(item["alpha"])
            zorder = int(item["zorder"])

            placed = False
            # Prefer candidates that are unobstructed AND not heavily foreshortened head-on into camera
            best_fallback = None
            for d_off in slide_offsets:
                cand_f = float(np.clip(base_frac + d_off, 0.06, 0.94))
                target = cand_f * total_len
                idx = int(np.searchsorted(cum, target))
                idx = max(1, min(idx, len(pts) - 1))
                t_seg = (target - cum[idx - 1]) / max(cum[idx] - cum[idx - 1], 1e-9)
                p_pos = pts[idx - 1] + t_seg * (pts[idx] - pts[idx - 1])
                i_prev = max(0, idx - 2)
                i_next = min(len(pts) - 1, idx + 1)
                tang = _unit_vec(pts[i_next] - pts[i_prev])
                tip = p_pos + 0.45 * arrow_len * tang
                cone_center = tip - 0.50 * arrow_len * tang

                c_2d = self._proj_to_fig(cone_center)
                t_2d = self._proj_to_fig(tip)
                foreshort = abs(float(np.dot(tang, self._view_dir)))
                if foreshort > 0.86 and d_off == 0.0:
                    # Save as fallback in case no less-foreshortened spot is clean
                    if best_fallback is None:
                        best_fallback = (d_off, idx, t_seg, tip, tang, c_2d, t_2d)
                    continue
                if self._register_3d_arrow_screen_pos(
                    c_2d, t_2d, kind="stream",
                    rim_segs_2d=rim_segs_2d, force_segs_2d=force_segs_2d,
                ):
                    if va is not None and norm is not None:
                        v_at = float(va[idx - 1] + t_seg * (va[idx] - va[idx - 1]))
                        a_rgb = cm_obj(norm(v_at))[:3]
                    else:
                        a_rgb = to_rgb(color)

                    tris = _cone_mesh(tip, tang, length=arrow_len, radius=0.31 * arrow_len, n_sides=10)
                    shaded = _shade_polygon_list(
                        tris, a_rgb, ls=self.ls, view_dir=self._view_dir, ambient=0.44, diffuse=0.52,
                    )
                    fcs = [(r, g, b, min(1.0, alpha + 0.05)) for (r, g, b) in shaded]
                    self._front_polys.append((tris, fcs, zorder))
                    if abs(d_off) > 1e-6:
                        self._slid_arrows += 1
                    placed = True
                    break

            if not placed and best_fallback is not None:
                d_off, idx, t_seg, tip, tang, c_2d, t_2d = best_fallback
                if self._register_3d_arrow_screen_pos(
                    c_2d, t_2d, kind="stream",
                    rim_segs_2d=rim_segs_2d, force_segs_2d=force_segs_2d,
                ):
                    if va is not None and norm is not None:
                        v_at = float(va[idx - 1] + t_seg * (va[idx] - va[idx - 1]))
                        a_rgb = cm_obj(norm(v_at))[:3]
                    else:
                        a_rgb = to_rgb(color)
                    tris = _cone_mesh(tip, tang, length=arrow_len, radius=0.31 * arrow_len, n_sides=10)
                    shaded = _shade_polygon_list(
                        tris, a_rgb, ls=self.ls, view_dir=self._view_dir, ambient=0.44, diffuse=0.52,
                    )
                    fcs = [(r, g, b, min(1.0, alpha + 0.05)) for (r, g, b) in shaded]
                    self._front_polys.append((tris, fcs, zorder))
                    placed = True

            if not placed:
                self._skipped_arrows += 1

    # -----------------------------------------------------------------------
    # Implicit Constraint 2: Horizontal-First, Monotonic Non-Crossing Callout Solver
    # -----------------------------------------------------------------------
    def layout_callouts(
        self,
        ov: plt.Axes,
        force_segs_2d: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]],
        force_label_boxes: Sequence[Tuple[float, float, float, float]],
    ) -> Dict[str, object]:
        """Compute & render clean, same-side, monotonic, non-crossing callout pointers.

        Projects all 3D solid vertices and streamlines to determine the exact silhouette
        envelope, assigns each callout strictly to its nearest side, solves minimal-shift
        monotonic vertical positions so unobstructed callouts stay 100% horizontal, draws
        crisp pure-straight hairlines, and verifies zero leader-leader / leader-vector crossings.
        """
        renderer = self.fig.canvas.get_renderer()
        inv_fig = self.fig.transFigure.inverted()

        def _measure_text(txt: str, fs: float, fw: str = "semibold") -> Tuple[float, float]:
            t_tmp = ov.text(0.5, 0.5, txt, fontsize=fs, fontweight=fw, ha="center", va="center")
            bb = t_tmp.get_window_extent(renderer).transformed(inv_fig)
            t_tmp.remove()
            return float(bb.width), float(bb.height)

        # 1. Project all 3D solid vertices (and streamlines + force tips) to build silhouette envelope
        solid_pts_2d: List[Tuple[float, float]] = []
        for poly in self._solid_verts:
            p_arr = np.asarray(poly, dtype=float)
            step = max(1, len(p_arr) // 2)
            for v in p_arr[::step]:
                solid_pts_2d.append(self._proj_to_fig(v))

        ink_pts_2d: List[Tuple[float, float]] = list(solid_pts_2d)
        for arr_pts in self._stream_pts_3d:
            for v in arr_pts:
                ink_pts_2d.append(self._proj_to_fig(v))
        for (p0, p1) in force_segs_2d:
            for t_s in (0.0, 0.35, 0.70, 1.0):
                ink_pts_2d.append((p0[0] + t_s * (p1[0] - p0[0]), p0[1] + t_s * (p1[1] - p0[1])))

        if solid_pts_2d:
            s_xs = [p[0] for p in solid_pts_2d]
            s_ys = [p[1] for p in solid_pts_2d]
            obj_x0, obj_x1 = float(min(s_xs)), float(max(s_xs))
            obj_y0, obj_y1 = float(min(s_ys)), float(max(s_ys))
        else:
            obj_x0, obj_x1, obj_y0, obj_y1 = 0.25, 0.75, 0.20, 0.80
        obj_cx = 0.5 * (obj_x0 + obj_x1)

        cbar_x0 = min((r[0] for r in self._cbar_rects), default=0.97)
        y_min = 0.085
        y_max = min(0.875, self._title_y - 0.075)

        def _local_sil_edges(y_val: float, band: float = 0.055) -> Tuple[float, float]:
            band_xs = [p[0] for p in ink_pts_2d if abs(p[1] - y_val) <= band]
            if not band_xs:
                return obj_x0, obj_x1
            return float(min(band_xs)), float(max(band_xs))

        # 2. Project callout anchors, measure exact label sizes, and assign sides
        auto_left: List[Dict[str, object]] = []
        auto_right: List[Dict[str, object]] = []
        manual_items: List[Dict[str, object]] = []

        for idx, co in enumerate(self._callouts):
            fx_p, fy_p = self._proj_to_fig(co["pt_3d"])  # type: ignore[arg-type]
            txt = str(co["text"])
            fs = float(co["fontsize"])
            tw, th = _measure_text(txt, fs, "semibold")
            n_lines = txt.count("\n") + 1
            rec: Dict[str, object] = {
                "idx": idx,
                "co": co,
                "ax_x": fx_p,
                "ax_y": fy_p,
                "tw": tw,
                "th": th,
                "n_lines": n_lines,
                "min_span": 0.095 if n_lines == 1 else 0.125,
            }
            if not bool(co.get("auto_layout", True)) and co.get("xy_text_frac") is not None:
                tx_m, ty_m = co["xy_text_frac"]  # type: ignore[misc]
                ha_m = str(co["ha"] or ("right" if tx_m < fx_p else "left"))
                rec["side"] = "left" if ha_m == "right" else "right"
                rec["tx"] = float(tx_m)
                rec["ty"] = float(ty_m)
                rec["ha"] = ha_m
                manual_items.append(rec)
                continue

            center_deadband = 0.015
            req_side = co.get("side")
            if req_side in ("left", "right"):
                chosen_side = str(req_side)
            elif fx_p < (obj_cx - center_deadband):
                chosen_side = "left"
            elif fx_p > (obj_cx + center_deadband):
                chosen_side = "right"
            else:
                xy_hint = co.get("xy_text_frac")
                if xy_hint is not None:
                    chosen_side = "left" if float(xy_hint[0]) < obj_cx else "right"
                elif co.get("ha") == "right":
                    chosen_side = "left"
                else:
                    chosen_side = "right"

            rec["side"] = chosen_side
            rec["ha"] = "right" if chosen_side == "left" else "left"
            if chosen_side == "left":
                auto_left.append(rec)
            else:
                auto_right.append(rec)

        # 3. Monotonic vertical sort + minimal-shift separation + clean x-column placement per side
        def _solve_side(items: List[Dict[str, object]], side_name: str) -> None:
            if not items:
                return
            items.sort(key=lambda r: float(r["ax_y"]))
            targets = [float(r["ax_y"]) for r in items]
            min_gaps = [
                max(0.095, 0.5 * (float(items[i]["min_span"]) + float(items[i + 1]["min_span"])))
                for i in range(len(items) - 1)
            ]

            # Build forbidden vertical bands for force-vector labels that sit on the SAME outer margin
            forb: List[Tuple[float, float]] = []
            side_margin_zone = 0.05
            force_band_pad = 0.028
            left_bound_x = obj_cx - side_margin_zone
            right_bound_x = obj_cx + side_margin_zone
            for (bx0, by0, bx1, by1) in force_label_boxes:
                b_cx = 0.5 * (bx0 + bx1)
                if side_name == "left" and b_cx < left_bound_x:
                    forb.append((by0 - force_band_pad, by1 + force_band_pad))
                elif side_name == "right" and b_cx > right_bound_x:
                    forb.append((by0 - force_band_pad, by1 + force_band_pad))

            solved_ys = _isotonic_separate_1d(
                targets, min_gaps, y_min=y_min, y_max=y_max, forbidden_bands=forb
            )

            # Determine snug clean x outside local silhouette while keeping text cleanly inside margins
            sil_pad = 0.036
            anchor_pref_pad = 0.052
            anchor_min_pad = 0.032
            cbar_pad = 0.032
            edge_pad = 0.024
            raw_xs: List[float] = []
            for r, ty in zip(items, solved_ys):
                ax_x = float(r["ax_x"])
                tw = float(r["tw"])
                sil_l, sil_r = _local_sil_edges(ty, band=0.055)
                if side_name == "left":
                    # Flush-right text at tx: text occupies [tx - tw, tx]
                    cand = min(sil_l - sil_pad, ax_x - anchor_pref_pad)
                    min_allowed = edge_pad + tw
                    tx = max(min_allowed, cand)
                    max_anchor_left = ax_x - anchor_min_pad
                    if tx > max_anchor_left:
                        tx = max(0.020 + tw, ax_x - sil_pad)
                else:
                    # Flush-left text at tx: text occupies [tx, tx + tw]
                    cand = max(sil_r + sil_pad, ax_x + anchor_pref_pad)
                    max_allowed = cbar_x0 - cbar_pad - tw
                    tx = min(max_allowed, cand)
                    min_anchor_right = ax_x + anchor_min_pad
                    if tx < min_anchor_right:
                        tx = min(cbar_x0 - edge_pad - tw, ax_x + sil_pad)
                raw_xs.append(float(tx))

            # Snap nearby x coordinates into a crisp editorial column when within 0.065 and safe
            if len(items) >= 2:
                spread = max(raw_xs) - min(raw_xs)
                col_cbar_limit = cbar_x0 - 0.030
                if spread <= 0.065:
                    if side_name == "left":
                        col_x = min(raw_xs)
                        if all((col_x - float(r["tw"]) >= 0.022) and (float(r["ax_x"]) - col_x <= 0.24) for r in items):
                            raw_xs = [col_x] * len(items)
                    else:
                        col_x = max(raw_xs)
                        if all((col_x + float(r["tw"]) <= col_cbar_limit) and (col_x - float(r["ax_x"]) <= 0.24) for r in items):
                            raw_xs = [col_x] * len(items)

            for r, tx, ty in zip(items, raw_xs, solved_ys):
                r["tx"] = float(tx)
                r["ty"] = float(ty)

        _solve_side(auto_left, "left")
        _solve_side(auto_right, "right")
        all_placed = auto_left + auto_right + manual_items

        # 4. Build pure-straight / gentle hairline leader polylines (NEVER harsh jagged elbows)
        def _build_leader(rec: Dict[str, object]) -> List[Tuple[float, float]]:
            fx_p = float(rec["ax_x"])
            fy_p = float(rec["ax_y"])
            tx = float(rec["tx"])
            ty = float(rec["ty"])
            ha = str(rec["ha"])
            gap = 0.009
            lx_end = (tx - gap) if ha == "left" else ((tx + gap) if ha == "right" else tx)
            dx = abs(lx_end - fx_p)
            dy = abs(ty - fy_p)

            if dy <= 0.018:
                # Pure horizontal straight hairline (snap endpoint y to anchor y if within snap window)
                return [(fx_p, fy_p), (lx_end, ty)]

            tick = 0.015
            ang_deg = math.degrees(math.atan2(dy, max(dx - tick, 1e-4)))
            if ang_deg <= 18.0 and dx > 0.055:
                kx = (lx_end - tick) if ha == "left" else (lx_end + tick)
                return [(fx_p, fy_p), (kx, ty), (lx_end, ty)]
            return [(fx_p, fy_p), (lx_end, ty)]

        # 5. Local crossing-repair pass ensuring ZERO leader-leader and ZERO leader-force crossings
        def _count_crossings(records: List[Dict[str, object]]) -> Tuple[int, int]:
            polys = [_build_leader(r) for r in records]
            ll = 0
            for i in range(len(polys)):
                for j in range(i + 1, len(polys)):
                    if _polyline_intersects_polyline(polys[i], polys[j]):
                        ll += 1
            lf = 0
            for poly in polys:
                for (fp0, fp1) in force_segs_2d:
                    # Shrink force segment slightly at endpoints so intentional anchor touches don't false-trigger
                    sf0 = (fp0[0] + 0.02 * (fp1[0] - fp0[0]), fp0[1] + 0.02 * (fp1[1] - fp0[1]))
                    sf1 = (fp1[0] - 0.02 * (fp1[0] - fp0[0]), fp1[1] - 0.02 * (fp1[1] - fp0[1]))
                    if _polyline_intersects_polyline(poly, [sf0, sf1]):
                        lf += 1
            return ll, lf

        for _ in range(12):
            ll_c, lf_c = _count_crossings(all_placed)
            if ll_c == 0 and lf_c == 0:
                break
            # Repair any crossing by pulling conflicting auto-placed callout y closer to its anchor
            # or stepping over the obstructing force vector
            for r in all_placed:
                if not bool(r["co"].get("auto_layout", True)):  # type: ignore[union-attr]
                    continue
                poly = _build_leader(r)
                hit_force = False
                for (fp0, fp1) in force_segs_2d:
                    if _polyline_intersects_polyline(poly, [fp0, fp1]):
                        hit_force = True
                        mid_fy = 0.5 * (fp0[1] + fp1[1])
                        repair_step = 0.055
                        shift = repair_step if float(r["ty"]) >= mid_fy else -repair_step
                        r["ty"] = float(np.clip(float(r["ty"]) + shift, y_min, y_max))
                        break
                if not hit_force:
                    # Pull slightly toward anchor y to flatten slope and unwind any crossing
                    r["ty"] = 0.5 * (float(r["ty"]) + float(r["ax_y"]))

        # 6. Render leaders, anchor dots, and bare frameless labels + compute final exact metrics
        leader_polys: List[List[Tuple[float, float]]] = []
        label_boxes: List[Tuple[float, float, float, float]] = []
        max_angle_deg = 0.0
        horiz_count = 0

        for r in all_placed:
            co = r["co"]
            fx_p = float(r["ax_x"])
            fy_p = float(r["ax_y"])
            tx = float(r["tx"])
            ty = float(r["ty"])
            ha = str(r["ha"])
            va = str(co["va"])  # type: ignore[index]
            lc = str(co["leader_color"])  # type: ignore[index]

            poly = _build_leader(r)
            leader_polys.append(poly)
            dx_total = abs(poly[-1][0] - poly[0][0])
            dy_total = abs(poly[-1][1] - poly[0][1])
            ang = math.degrees(math.atan2(dy_total, max(dx_total, 1e-5)))
            max_angle_deg = max(max_angle_deg, ang)
            if dy_total <= 0.018:
                horiz_count += 1

            pxs = [p[0] for p in poly]
            pys = [p[1] for p in poly]
            ov.plot(pxs, pys, color=lc, lw=0.85, alpha=0.86, solid_capstyle="round", zorder=21)
            ov.scatter([fx_p], [fy_p], s=12, color=lc, edgecolors="#FFFFFF", linewidths=0.55, zorder=22)
            t_artist = ov.text(
                tx, ty, str(co["text"]),  # type: ignore[index]
                fontsize=float(co["fontsize"]),  # type: ignore[index]
                fontweight="semibold",
                color=str(co["color"]),  # type: ignore[index]
                ha=ha, va=va, zorder=23,
            )
            bb = t_artist.get_window_extent(renderer).transformed(inv_fig)
            label_boxes.append((float(bb.x0), float(bb.y0), float(bb.x1), float(bb.y1)))

        ll_final, lf_final = _count_crossings(all_placed)
        lbl_overlaps = 0
        for i in range(len(label_boxes)):
            for j in range(i + 1, len(label_boxes)):
                if _boxes_overlap_2d(label_boxes[i], label_boxes[j], pad=0.002):
                    lbl_overlaps += 1
            for fb in force_label_boxes:
                if _boxes_overlap_2d(label_boxes[i], fb, pad=0.002):
                    lbl_overlaps += 1

        return {
            "callout_count": len(all_placed),
            "callout_crossings": int(ll_final + lf_final),
            "callout_leader_crossings": int(ll_final),
            "callout_force_crossings": int(lf_final),
            "callout_label_overlaps": int(lbl_overlaps),
            "callout_max_angle_deg": round(float(max_angle_deg), 2),
            "callout_horizontal_count": int(horiz_count),
            "obj_bbox_fig": [round(obj_x0, 4), round(obj_y0, 4), round(obj_x1, 4), round(obj_y1, 4)],
        }

    # -----------------------------------------------------------------------
    # Finalization & Export
    # -----------------------------------------------------------------------
    def finalize(self) -> None:
        """Flush unified depth-sorted solid mesh, de-overlap 3D cones, and layout clean callouts."""
        if self._finalized:
            return
        self._finalized = True

        # 1. Flush unified solid mesh (all solid polygons sorted per-face in 3D!)
        if self._solid_verts:
            solid_coll = Poly3DCollection(
                self._solid_verts,
                facecolors=self._solid_fcs,
                edgecolors=self._solid_ecs,
                linewidths=self._solid_lws,
                antialiaseds=True,
                zorder=4,
            )
            self.ax.add_collection3d(solid_coll)

        # 2. Flush surface-attached contour/cut-edge lines
        for pts_line, col, lw, alp, ls_style, zo in self._solid_lines:
            self.ax.plot(
                pts_line[:, 0], pts_line[:, 1], pts_line[:, 2],
                color=col, lw=lw, alpha=alp, ls=ls_style, zorder=zo,
            )

        # 3. Enforce true equal-scale 3D bounding box BEFORE 2D projection constraints run
        if self._explicit_bounds is not None:
            xlim, ylim, zlim = self._explicit_bounds
        elif self._bounds is not None:
            x0, x1, y0, y1, z0, z1 = self._bounds
            dx = max(x1 - x0, 1e-3)
            dy = max(y1 - y0, 1e-3)
            dz = max(z1 - z0, 1e-3)
            pad = 0.06
            xlim = (x0 - pad * dx, x1 + pad * dx)
            ylim = (y0 - pad * dy, y1 + pad * dy)
            zlim = (z0 - pad * dz, z1 + pad * dz)
        else:
            xlim, ylim, zlim = (-1.0, 1.0), (-1.0, 1.0), (-1.0, 1.0)

        self.ax.set_xlim(*xlim)
        self.ax.set_ylim(*ylim)
        self.ax.set_zlim(*zlim)
        aspect_tuple = (
            max(xlim[1] - xlim[0], 1e-3),
            max(ylim[1] - ylim[0], 1e-3),
            max(zlim[1] - zlim[0], 1e-3),
        )
        try:
            self.ax.set_box_aspect(aspect_tuple, zoom=self.zoom)
        except TypeError:
            self.ax.set_box_aspect(aspect_tuple)

        # 4. Initial draw locks the exact 3D->2D projection matrix & figure transform
        self.fig.canvas.draw()

        # 5. Project cutaway rim segments & force vectors, then de-overlap deferred streamline cones
        rim_segs_2d: List[Tuple[Tuple[float, float], Tuple[float, float]]] = [
            (self._proj_to_fig(p0), self._proj_to_fig(p1))
            for (p0, p1) in self._rim_segs_3d
        ]
        force_segs_2d: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
        for fv in self._force_vectors_3d:
            o2 = self._proj_to_fig(fv["origin"])  # type: ignore[arg-type]
            t2 = self._proj_to_fig(fv["tip"])  # type: ignore[arg-type]
            c2 = self._proj_to_fig(fv["cone_center"])  # type: ignore[arg-type]
            force_segs_2d.append((o2, t2))
            self._register_3d_arrow_screen_pos(c2, t2, kind="force", force_accept=True)

        self._place_deferred_stream_cones(rim_segs_2d=rim_segs_2d, force_segs_2d=force_segs_2d)

        # 6. Flush all foreground 3D cone arrowheads grouped by zorder
        if self._front_polys:
            by_z: Dict[int, Tuple[List[np.ndarray], List[Tuple[float, float, float, float]]]] = {}
            for vs, fcs, zo in self._front_polys:
                bucket = by_z.setdefault(int(zo), ([], []))
                bucket[0].extend(vs)
                bucket[1].extend(fcs)
            for zo, (vs, fcs) in sorted(by_z.items()):
                coll = Poly3DCollection(vs, facecolors=fcs, edgecolors="none", antialiaseds=True, zorder=zo)
                self.ax.add_collection3d(coll)

        # Verify pairwise 2D arrowhead separation across all rendered 3D cones
        arrow_overlaps = 0
        for i in range(len(self._placed_arrows_2d)):
            ci = self._placed_arrows_2d[i]["center"]
            for j in range(i + 1, len(self._placed_arrows_2d)):
                cj = self._placed_arrows_2d[j]["center"]
                if math.hypot(ci[0] - cj[0], ci[1] - cj[1]) < 0.92 * self.min_arrow_sep:
                    arrow_overlaps += 1

        # 7. Project 3D vector labels and solve frameless callout layout on clean 2D overlay canvas
        self.fig.canvas.draw()
        renderer = self.fig.canvas.get_renderer()
        inv_fig = self.fig.transFigure.inverted()

        ov = self.fig.add_axes([0.0, 0.0, 1.0, 1.0], frameon=False, zorder=20)
        ov.set_xlim(0.0, 1.0)
        ov.set_ylim(0.0, 1.0)
        ov.set_axis_off()
        self._overlay_ax = ov

        force_label_boxes: List[Tuple[float, float, float, float]] = []
        for pt3, lbl, col, fs in self._vector_labels:
            fx, fy = self._proj_to_fig(pt3)
            t_art = ov.text(
                fx, fy, lbl,
                fontsize=fs, fontweight="bold", color=col,
                ha="center", va="center", zorder=24,
            )
            bb = t_art.get_window_extent(renderer).transformed(inv_fig)
            force_label_boxes.append((float(bb.x0), float(bb.y0), float(bb.x1), float(bb.y1)))

        co_metrics = self.layout_callouts(
            ov=ov,
            force_segs_2d=force_segs_2d,
            force_label_boxes=force_label_boxes,
        )

        self.layout_report = {
            **co_metrics,
            "arrowhead_total_placed": len(self._placed_arrows_2d),
            "arrowhead_skipped": int(self._skipped_arrows),
            "arrowhead_slid": int(self._slid_arrows),
            "arrowhead_overlaps": int(arrow_overlaps),
            "min_arrow_sep": float(self.min_arrow_sep),
        }
        LAST_LAYOUT_REPORT.clear()
        LAST_LAYOUT_REPORT.update(self.layout_report)

    def save(
        self,
        out_png: str,
        dpi: int = 600,
        export_editable: bool = False,
        editable_dir: Optional[str] = None,
    ) -> Tuple[str, str]:
        """Finalize 3D scene and export 600-DPI color + grayscale PNG pair."""
        self.finalize()
        _LAST_LAYOUT_REPORTS[str(out_png)] = dict(self.layout_report)
        return save_mcm_figure(
            self.fig,
            out_png,
            dpi=dpi,
            editable_dir=editable_dir,
            export_editable=export_editable,
        )


# ===========================================================================
# SIGNATURE BUILDER 1: 3D Aircraft Aerodynamics, Airflow & Wingtip Vortices
# ===========================================================================
def build_3d_aircraft_aerodynamics_scene(
    out_png: str = "ex_21_3d_aircraft_airflow.png",
    dpi: int = 600,
    export_editable: bool = False,
) -> Tuple[str, str]:
    """Build a 600-DPI sculptural 3D aircraft aerodynamic flow & force-equilibrium diagram."""
    scene = Scene3DBuilder(
        track="A",
        figsize=(8.4, 5.25),
        elev=21.0,
        azim=-142.0,
        show_axes=False,
        axes_rect=(-0.01, -0.02, 0.84, 0.94),
        zoom=1.18,
        min_arrow_sep=0.048,
    )
    scene.set_title("3D Aerodynamic Flow Field, Wingtip Vortices & Force Equilibrium", y=0.96, fontsize=11.4)

    # 1. Subtle ground altitude shadow / reference datum plane
    scene.add_reference_grid(
        xlim=(-5.2, 5.8),
        ylim=(-5.4, 5.4),
        z_plane=-2.15,
        n_lines=7,
        line_color="#CBD5E1",
        fill_color="#F8FAFC",
        fill_alpha=0.55,
        shadow_ellipses=[
            (0.1, 0.0, 3.8, 0.55, 0.22),   # Fuselage shadow
            (0.35, 0.0, 1.15, 4.4, 0.16),  # Wingspan shadow
        ],
    )

    # 2. Sculpted 3D Fuselage (seamless non-overlapping radome -> cabin -> upswept tail cone)
    x_fuse = np.array([
        -4.65, -4.52, -4.28, -3.92, -3.48, -2.95, -2.20, -1.20,
         0.00,  1.20,  2.10,  2.85,  3.50,  4.08,  4.50,  4.68,
    ])
    r_fuse = np.array([
        0.02,  0.16,  0.30,  0.42,  0.50,  0.55,  0.56,  0.56,
        0.56,  0.55,  0.50,  0.42,  0.31,  0.19,  0.09,  0.02,
    ])
    z_off = np.array([
        -0.06, -0.05, -0.04, -0.02,  0.00,  0.00,  0.00,  0.00,
         0.00,  0.01,  0.04,  0.09,  0.15,  0.22,  0.27,  0.29,
    ])
    scene.add_revolved_body(
        x_fuse[:4], r_fuse[:4], axis="x", center=(0.0, 0.0, 0.0),
        color="#7C91A5", centerline_offset=z_off[:4], n_theta=48, specular=0.16,
    )
    scene.add_revolved_body(
        x_fuse[3:], r_fuse[3:], axis="x", center=(0.0, 0.0, 0.0),
        color="#C2CFD9", centerline_offset=z_off[3:], n_theta=48, specular=0.20,
    )
    # Flush-raised dark cockpit windshield band for instant nose orientation
    scene.add_revolved_body(
        np.array([-3.70, -3.46, -3.20]),
        np.array([0.482, 0.530, 0.556]),
        axis="x",
        center=(0.0, 0.0, 0.0),
        theta_range=(0.24 * math.pi, 0.76 * math.pi),
        color="#2B3C4E",
        centerline_offset=np.array([-0.010, 0.0, 0.0]),
        n_theta=24,
        specular=0.28,
    )

    # 3. Swept Cambered NACA Main Wings (mirrored port & starboard)
    span_w = [0.46, 1.35, 2.75, 4.10, 5.15]
    chord_w = [2.15, 1.66, 1.24, 0.86, 0.44]
    xle_w = [-1.42, -0.78, 0.08, 0.94, 1.62]
    z_w = [-0.14, -0.04, 0.12, 0.28, 0.42]
    scene.add_swept_airfoil(
        span_w, chord_w, xle_w, z_w,
        thickness_ratio=0.125, camber=0.028, mirror_y=True,
        color="#A9BAC9", n_chord=26,
    )

    # 4. Twin Underwing Turbofan Engine Nacelles + Pylons
    x_nac = np.array([-1.05, -0.96, -0.68, -0.25, 0.12, 0.34])
    r_nac = np.array([0.22, 0.27, 0.29, 0.27, 0.21, 0.14])
    for sy in (-1.0, 1.0):
        yc = sy * 1.72
        zc = -0.34
        scene.add_revolved_body(x_nac, r_nac, axis="x", center=(0.0, yc, zc), color="#8399AB", n_theta=32, specular=0.18)
        th_in = np.linspace(0.0, 2.0 * math.pi, 28)
        inlet = np.column_stack([np.full_like(th_in, -1.04), yc + 0.21 * np.cos(th_in), zc + 0.21 * np.sin(th_in)])
        scene._append_flat_polygons([inlet], color="#263442", specular=0.05)
        scene.add_vertical_fin(
            z_stations=[zc + 0.22, -0.02],
            chord_stations=[0.95, 1.05],
            x_le_stations=[-0.72, -0.64],
            thickness_ratio=0.12,
            y_center=yc,
            color="#6F8496",
            n_chord=10,
        )

    # 5. Swept Horizontal Stabilizer & Vertical Tail Fin
    scene.add_swept_airfoil(
        span_stations=[0.16, 0.98, 1.88],
        chord_stations=[1.04, 0.72, 0.36],
        x_le_stations=[3.12, 3.64, 4.22],
        z_stations=[0.22, 0.28, 0.36],
        thickness_ratio=0.10, camber=0.0, mirror_y=True,
        color="#97ABC0", n_chord=18,
    )
    scene.add_vertical_fin(
        z_stations=[0.22, 0.88, 1.54, 2.15],
        chord_stations=[1.82, 1.28, 0.86, 0.54],
        x_le_stations=[2.44, 3.16, 3.84, 4.36],
        thickness_ratio=0.105, y_center=0.0,
        color="#4B6884", n_chord=18,
    )

    # 6. Lush High-Contrast 3D CFD Aerodynamic Streamline Sheet + Continuous Translucent Ribbons
    def _wing_le_chord_z(y_abs: float) -> Tuple[float, float, float]:
        xle = float(np.interp(y_abs, span_w, xle_w))
        ch = float(np.interp(y_abs, span_w, chord_w))
        zw = float(np.interp(y_abs, span_w, z_w))
        return xle, ch, zw

    v_min, v_max = 0.86, 1.42
    wing_curves: List[Tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    wing_vals: List[np.ndarray] = []

    # 6a. Near (-Y) port wing silky continuous sheet: 15 densely spaced stations (indices 0..14)
    near_ys = np.linspace(-0.82, -4.96, 15)
    for k_s, sy_val in enumerate(near_ys):
        sy = float(sy_val)
        xle, ch, zw = _wing_le_chord_z(abs(sy))
        # Gently staggered entry/exit envelopes eliminate artificial ruler-edge "comb" ends
        up_pad = 2.05 + 0.34 * math.sin(1.25 * k_s) + 0.12 * (1.0 - abs(sy) / 5.2)
        dn_pad = 2.20 + 0.38 * math.cos(1.10 * k_s) + 0.25 * (abs(sy) / 5.2)
        xs = np.linspace(xle - up_pad, xle + ch + dn_pad, 140)
        s_rel = (xs - xle) / max(ch, 0.30)
        # Authentic NACA cambered airfoil flow: smooth upwash -> suction crest -> coherent downwash
        upwash = 0.09 * np.exp(-((s_rel + 0.52) / 0.50) ** 2)
        arch = (0.28 + 0.14 * ch) * np.exp(-((s_rel - 0.30) / 0.55) ** 2)
        downwash = -0.26 * (1.0 / (1.0 + np.exp(-2.0 * (s_rel - 1.02))))
        zs = zw + 0.11 + upwash + arch + downwash
        # Realistic swept-wing crossflow: gentle inboard draw over camber, smooth tipward curl near tip
        tip_frac = max(0.0, (abs(sy) - 3.55) / 1.60)
        inboard = -np.sign(sy) * (0.15 - 0.11 * tip_frac) * np.exp(-((s_rel - 0.45) / 0.88) ** 2)
        tip_curl = np.sign(sy) * 0.16 * tip_frac * (1.0 / (1.0 + np.exp(-2.3 * (s_rel - 0.92))))
        ys = sy + inboard + tip_curl
        span_boost = 0.055 * math.sin(math.pi * min(1.0, (abs(sy) - 0.6) / 4.5))
        spd = (
            0.93
            + (0.43 + span_boost) * np.exp(-((s_rel - 0.28) / 0.46) ** 2)
            - 0.07 * np.exp(-((s_rel + 0.34) / 0.30) ** 2)
        )
        wing_curves.append((xs, ys, zs))
        wing_vals.append(spd)

    # 6b. Far (+Y) starboard wing silky continuous sheet: 11 densely spaced stations (indices 15..25)
    far_ys = np.linspace(1.48, 4.94, 11)
    far_outer_anchor = (0.0, 4.02, 0.82)
    for k_f, sy_val in enumerate(far_ys):
        sy = float(sy_val)
        xle, ch, zw = _wing_le_chord_z(abs(sy))
        up_pad = 2.00 + 0.32 * math.sin(1.30 * k_f + 0.6)
        # Keep innermost far-wing wake tidy so Lift L shaft stays 100% unobstructed in open sky
        base_dn = 1.25 if k_f == 0 else (1.55 if k_f == 1 else 2.05)
        dn_pad = base_dn + 0.30 * math.cos(1.15 * k_f)
        xs = np.linspace(xle - up_pad, xle + ch + dn_pad, 140)
        s_rel = (xs - xle) / max(ch, 0.30)
        upwash = 0.09 * np.exp(-((s_rel + 0.52) / 0.50) ** 2)
        arch = (0.28 + 0.14 * ch) * np.exp(-((s_rel - 0.30) / 0.55) ** 2)
        downwash = -0.24 * (1.0 / (1.0 + np.exp(-2.0 * (s_rel - 1.02))))
        zs = zw + 0.11 + upwash + arch + downwash
        tip_frac = max(0.0, (abs(sy) - 3.55) / 1.60)
        inboard = -np.sign(sy) * (0.15 - 0.11 * tip_frac) * np.exp(-((s_rel - 0.45) / 0.88) ** 2)
        tip_curl = np.sign(sy) * 0.16 * tip_frac * (1.0 / (1.0 + np.exp(-2.3 * (s_rel - 0.92))))
        ys = sy + inboard + tip_curl
        span_boost = 0.055 * math.sin(math.pi * min(1.0, (abs(sy) - 0.6) / 4.5))
        spd = (
            0.93
            + (0.43 + span_boost) * np.exp(-((s_rel - 0.28) / 0.46) ** 2)
            - 0.07 * np.exp(-((s_rel + 0.34) / 0.30) ** 2)
        )
        wing_curves.append((xs, ys, zs))
        wing_vals.append(spd)
        if k_f == 8:  # y ~ +4.25 outer far-wing suction crest
            i_anc = 60
            far_outer_anchor = (float(xs[i_anc]), float(ys[i_anc]), float(zs[i_anc]))

    # Continuous translucent aerodynamic ribbon veil across BOTH full wingspans
    near_ribbons = [(i, i + 1) for i in range(0, 14)]
    far_ribbons = [(i, i + 1) for i in range(15, 25)]

    # Render all 26 silky alpha-tapered aerodynamic strands with sparse staggered hero cones
    scene.add_fluid_stream_bundle(
        curves=wing_curves,
        values_list=wing_vals,
        cmap="mcm_aero_speed",
        lw_hero=2.20,
        lw_companion=1.18,
        alpha_hero=0.96,
        alpha_companion=0.78,
        hero_indices=(3, 8, 12, 18, 22),
        arrow_fracs={3: (0.76,), 8: (0.24,), 12: (0.74,), 18: (0.24,), 22: (0.72,)},
        arrow_len=0.30,
        ribbon_pairs=near_ribbons + far_ribbons,
        ribbon_alpha=0.14,
        vmin=v_min,
        vmax=v_max,
        halo_hero=False,
        alpha_taper=(0.20, 0.24),
        zorder=8,
    )

    # 7. Twin Braided 4-Strand 3D Helical Wingtip Vortex Bundles (1 crisp cone per vortex)
    near_vortex_anchor = scene.add_vortex_bundle(
        x_start=2.02, x_end=5.45, y0=-5.14, z0=0.42,
        r_start=0.055, r_end=0.46, turns=3.45, direction=-1,
        n_strands=4, cmap="mcm_aero_speed",
        lw_core=1.95, lw_strand=1.14, alpha=0.88,
        arrow_fracs=(0.54,), arrow_len=0.29,
        vmin=v_min, vmax=v_max, zorder=8,
    )
    scene.add_vortex_bundle(
        x_start=2.02, x_end=4.75, y0=5.14, z0=0.42,
        r_start=0.055, r_end=0.39, turns=3.15, direction=1,
        n_strands=4, cmap="mcm_aero_speed",
        lw_core=1.85, lw_strand=1.10, alpha=0.86,
        arrow_fracs=(0.58,), arrow_len=0.28,
        vmin=v_min, vmax=v_max, zorder=8,
    )

    # 8. Four Clean 3D Aerodynamic Force Vectors Radiating with Generous Clearance
    scene.ax.scatter([0.0], [0.0], [0.58], s=42, color="#1D3557", edgecolors="#FFFFFF", linewidths=0.9, zorder=11)
    scene.add_force_vector(
        origin=(0.0, 0.0, 0.60), vec=(0.0, 0.0, 2.65),
        color="#1D3557", lw=2.55, label=r"Lift $\mathbf{L}$",
        label_offset=(0.0, 0.0, 0.42), arrow_ratio=0.17, fontsize=10.2,
    )
    scene.add_force_vector(
        origin=(0.0, 0.0, -0.58), vec=(0.0, 0.0, -1.62),
        color="#4A5A6A", lw=2.45, label=r"Weight $\mathbf{W}$",
        label_offset=(0.0, 0.0, -0.36), arrow_ratio=0.21, fontsize=10.2,
    )
    scene.add_force_vector(
        origin=(-4.70, 0.0, -0.06), vec=(-1.68, 0.0, 0.0),
        color="#236862", lw=2.55, label=r"Thrust $\mathbf{T}$",
        label_offset=(-0.46, 0.0, -0.28), arrow_ratio=0.21, fontsize=10.2,
    )
    scene.add_force_vector(
        origin=(4.70, 0.0, 0.29), vec=(1.78, 0.0, 0.0),
        color="#9A3E30", lw=2.55, label=r"Drag $\mathbf{D}$",
        label_offset=(0.46, 0.0, 0.26), arrow_ratio=0.21, fontsize=10.2,
    )

    # 9. Ultra-Clean Same-Side Horizontal-First Callouts (Zero Crossed Leaders)
    scene.add_frameless_callout(
        pt_3d=far_outer_anchor,
        text="Upper-Surface Flow",
        color="#1E5368", side="left", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(-1.02, 1.08, -0.07),
        text="Leading-Edge Sweep",
        color="#1F2933", side="left", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(4.68, 0.0, 2.02),
        text="Vertical Stabilizer",
        color="#1F2933", side="right", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=near_vortex_anchor,
        text="Wingtip Vortex",
        color="#245672", side="right", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(0.72, -3.20, 0.16),
        text="Swept Airfoil",
        color="#1F2933", side="right", fontsize=9.1,
    )

    # 10. Clean Scalar Colorbar for Local Flow Speed Ratio
    scene.add_colorbar(
        cmap_name="mcm_aero_speed",
        vmin=v_min, vmax=v_max,
        label=r"Local Speed Ratio $V / V_\infty$",
        rect=(0.865, 0.21, 0.022, 0.56),
        ticks=[0.90, 1.00, 1.15, 1.30, 1.40],
    )

    scene.set_bounds(xlim=(-6.5, 6.6), ylim=(-5.7, 5.7), zlim=(-2.45, 3.65))
    return scene.save(out_png, dpi=dpi, export_editable=export_editable)


# ===========================================================================
# SIGNATURE BUILDER 2: 3D Quarter-Cutaway Industrial Furnace & Internal Motion
# ===========================================================================
def build_3d_furnace_cutaway_motion_scene(
    out_png: str = "ex_22_3d_furnace_cutaway_motion.png",
    dpi: int = 600,
    export_editable: bool = False,
) -> Tuple[str, str]:
    """Build a 600-DPI 3D quarter-cutaway thermal furnace with interior T(r,z) & convective motion."""
    scene = Scene3DBuilder(
        track="A",
        figsize=(8.2, 5.45),
        elev=21.0,
        azim=-46.0,
        show_axes=False,
        axes_rect=(0.03, 0.00, 0.72, 0.92),
        zoom=1.18,
        min_arrow_sep=0.048,
    )
    scene.set_title("3D Quarter-Cutaway Thermal Furnace & Internal Convective Circulation", y=0.96, fontsize=11.3)

    # 1. Subtle floor foundation datum plane
    scene.add_reference_grid(
        xlim=(-2.75, 2.75),
        ylim=(-2.75, 2.75),
        z_plane=-0.42,
        n_lines=7,
        line_color="#CBD5E1",
        fill_color="#F8FAFC",
        fill_alpha=0.55,
        shadow_ellipses=[(0.0, 0.0, 2.28, 2.28, 0.24)],
    )

    # 2. Continuous Quarter-Cutaway Refractory Furnace Shell (theta in [0, 270] faces viewer at azim=-46)
    r_in_cyl = 1.54
    r_out_cyl = 2.02
    t_start, t_end = 0.0, 270.0

    # Lower insulated hearth plinth (z = -0.38 .. 0.02)
    scene.add_cutaway_cylinder(
        r_inner=0.04, r_outer=2.12, z_min=-0.38, z_max=0.02,
        theta_start_deg=t_start, theta_end_deg=t_end,
        outer_color="#6E7C8A", inner_color="#53606C", cut_color="#C6CFD8",
        cap_top=True, cap_bottom=True, n_theta=56, n_z=4, outline_cut=True,
    )

    # Unified seamless cylindrical chamber + tapered exhaust dome + flue stack (z = 0.02 .. 4.95)
    z_shell = np.array([
        0.02, 0.65, 1.30, 1.95, 2.60, 3.15,
        3.35, 3.60, 3.88, 4.12, 4.35, 4.65, 4.95,
    ])
    ri_shell = np.array([
        1.54, 1.54, 1.54, 1.54, 1.54, 1.54,
        1.46, 1.24, 0.92, 0.62, 0.54, 0.54, 0.54,
    ])
    ro_shell = np.array([
        2.02, 2.02, 2.02, 2.02, 2.02, 2.02,
        1.92, 1.66, 1.28, 0.92, 0.80, 0.80, 0.80,
    ])
    scene.add_cutaway_revolved_shell(
        z_profile=z_shell, r_inner_profile=ri_shell, r_outer_profile=ro_shell,
        theta_start_deg=t_start, theta_end_deg=t_end,
        outer_color="#8998A8", inner_color="#505D6A", cut_color="#DCE3EA",
        cap_top=True, cap_bottom=False, n_theta=64, outline_cut=True,
    )

    # Two sculptural dark steel reinforcement ribs around outer furnace shell
    for z_band in (0.95, 2.25):
        scene.add_cutaway_cylinder(
            r_inner=r_out_cyl - 0.01, r_outer=r_out_cyl + 0.085,
            z_min=z_band - 0.085, z_max=z_band + 0.085,
            theta_start_deg=t_start, theta_end_deg=t_end,
            outer_color="#536373", inner_color="#536373", cut_color="#98A6B4",
            cap_top=True, cap_bottom=True, n_theta=60, n_z=2, outline_cut=False,
        )

    # Glowing heated hearth / burner zone disk on chamber floor (back 270-deg floor sector)
    th_fl = np.linspace(math.radians(t_start), math.radians(t_end), 48)
    r_fl = np.linspace(0.02, r_in_cyl, 18)
    RF, THF = np.meshgrid(r_fl, th_fl, indexing="ij")
    XF = RF * np.cos(THF)
    YF = RF * np.sin(THF)
    ZF = np.full_like(XF, 0.04)
    T_floor = 980.0 + 700.0 * np.exp(-((RF / 0.88) ** 2))
    scene.add_3d_field_slice(
        XF, YF, ZF, T_floor, cmap="mcm_thermal_matte",
        vmin=650.0, vmax=1720.0, alpha=0.96, add_contours=False,
    )

    # Lateral burner nozzle protruding cleanly on the lower-right side (theta = 16 deg, z = 0.58)
    ang_b = math.radians(16.0)
    s_noz = np.linspace(1.78, 2.55, 8)
    r_noz = np.array([0.20, 0.20, 0.21, 0.21, 0.22, 0.22, 0.26, 0.26])
    th_n = np.linspace(0.0, 2.0 * math.pi, 24)
    SN, THN = np.meshgrid(s_noz, th_n, indexing="ij")
    RN, _ = np.meshgrid(r_noz, th_n, indexing="ij")
    ux, uy = math.cos(ang_b), math.sin(ang_b)
    px, py = -uy, ux
    Xn = SN * ux + RN * np.cos(THN) * px
    Yn = SN * uy + RN * np.cos(THN) * py
    Zn = 0.58 + RN * np.sin(THN)
    scene._append_shaded_grid(Xn, Yn, Zn, base_rgb="#697B8C", specular=0.16)

    # 3. Exposed Interior 3D Temperature Distribution Slice T(r, z) on BOTH Cut Planes (0 & 270 deg)
    z_full = np.linspace(0.04, 4.92, 46)
    r_wall_z = np.interp(z_full, z_shell, ri_shell)
    frac_r = np.linspace(0.0, 0.992, 26)
    FR, ZF_g = np.meshgrid(frac_r, z_full, indexing="xy")
    RW_g = np.repeat(r_wall_z[:, None], len(frac_r), axis=1)
    R_sl = FR * RW_g

    r_norm = R_sl / np.maximum(RW_g, 0.2)
    plume_core = np.exp(-((R_sl / (0.62 + 0.14 * np.minimum(ZF_g, 3.2))) ** 2))
    axial_decay = np.exp(-0.145 * np.maximum(ZF_g - 0.55, 0.0))
    wall_cool = 1.0 - 0.36 * (r_norm ** 1.8)
    T_slice = 650.0 + (1070.0 * (0.28 + 0.72 * plume_core) * axial_decay * wall_cool)
    T_slice = np.clip(T_slice, 650.0, 1720.0)

    for ang_deg in (t_start, t_end):
        rad_a = math.radians(ang_deg)
        X_sl = R_sl * math.cos(rad_a)
        Y_sl = R_sl * math.sin(rad_a)
        scene.add_3d_field_slice(
            X_sl, Y_sl, ZF_g, T_slice,
            cmap="mcm_thermal_matte", vmin=650.0, vmax=1720.0,
            alpha=0.82, add_contours=True, contour_levels=5, contour_color="#1D2733",
        )

    # 4. Lush, High-Contrast 3D Thermal-Fluid Convection Field (23+ Smooth Strands, Sparse Cones)
    # 4a. Swirling Lateral Fuel/Air Burner Jet (5 fluid strands starting strictly INSIDE open cavity)
    jet_curves: List[Tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    jet_temps: List[np.ndarray] = []
    t_j = np.linspace(0.0, 1.0, 100)
    jet_offsets = [
        (0.00,  0.00, 0.14),   # Hero center burner jet filament
        (0.07, -0.04, 0.24),
        (-0.07, 0.04, 0.19),
        (0.11,  0.05, 0.30),
        (-0.10, -0.05, 0.15),
    ]
    for dz_j, dth_j, r_end_j in jet_offsets:
        # Strictly inside open cutaway cavity (r <= 1.44, ang <= -4 deg) -> ZERO wall-face paint-over
        r_j = 1.44 * ((1.0 - t_j) ** 1.15) + r_end_j * (t_j ** 0.85)
        ang_j = math.radians(-5.5) + dth_j - math.radians(48.0) * (t_j ** 1.05)
        z_j = (
            (0.56 + dz_j) * ((1.0 - t_j) ** 1.45)
            + (0.28 + 0.32 * dz_j) * (1.0 - (1.0 - t_j) ** 1.45)
            + 0.85 * (t_j ** 2.4)
        )
        x_j = r_j * np.cos(ang_j)
        y_j = r_j * np.sin(ang_j)
        # Rapid heating from cool inlet gas (760 K) -> ochre mixing -> hot combustion core (1580 K)
        T_j = 760.0 + 820.0 * (t_j ** 1.22)
        jet_curves.append((x_j, y_j, z_j))
        jet_temps.append(T_j)

    scene.add_fluid_stream_bundle(
        curves=jet_curves,
        values_list=jet_temps,
        cmap="mcm_convect_div",
        lw_hero=2.05,
        lw_companion=1.22,
        alpha_hero=0.95,
        alpha_companion=0.80,
        hero_indices=(0,),
        arrow_fracs={0: (0.34,)},
        arrow_len=0.27,
        ribbon_pairs=((0, 1), (0, 2)),
        ribbon_alpha=0.14,
        vmin=700.0,
        vmax=1700.0,
        halo_hero=False,
        alpha_taper=(0.08, 0.18),
        zorder=9,
    )

    # 4b. Braided Rising Buoyant Thermal Core Plume (8 intertwined helical strands -> dome throat -> flue)
    t_core = np.linspace(0.0, 1.0, 150)
    z_core = 0.20 + 4.78 * t_core
    # Smooth funnel contraction through conical dome throat (z = 3.2 .. 4.35)
    throat_scale = np.interp(z_core, z_shell, ri_shell) / r_in_cyl
    plume_curves: List[Tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    plume_temps: List[np.ndarray] = []
    plume_specs = [
        # (r_base, turns, phase_deg, T_top_offset)
        (0.09, 1.90,  -46.0,   45.0),   # Hero strand 0 (inner hot core)
        (0.16, 1.75,   -1.0,  -20.0),
        (0.24, 1.65,   44.0,  -85.0),   # Hero strand 2 (upper-throat cone carrier)
        (0.13, 2.00,   89.0,   20.0),
        (0.22, 1.80,  134.0,  -60.0),
        (0.31, 1.60,  179.0, -120.0),
        (0.18, 1.85,  224.0,  -35.0),
        (0.35, 1.52,  269.0, -145.0),
    ]
    plume_anchor = (0.08, -0.08, 4.42)
    cone_avoid_pts: List[np.ndarray] = []

    for idx_p, (r_b, trn_p, ph_deg, dT_p) in enumerate(plume_specs):
        r_p = r_b * (0.85 + 0.35 * np.sin(math.pi * np.clip(t_core * 1.15, 0.0, 1.0))) * (0.42 + 0.58 * throat_scale)
        th_p = math.radians(ph_deg) + 2.0 * math.pi * trn_p * t_core
        x_p = r_p * np.cos(th_p)
        y_p = r_p * np.sin(th_p)
        T_p = np.clip(1670.0 + dT_p - 380.0 * (t_core ** 0.90), 1140.0, 1700.0)
        plume_curves.append((x_p, y_p, z_core))
        plume_temps.append(T_p)
        if idx_p == 0:
            plume_anchor = (
                float(np.interp(0.88, t_core, x_p)),
                float(np.interp(0.88, t_core, y_p)),
                float(np.interp(0.88, t_core, z_core)),
            )
            cone_avoid_pts.append(
                np.array([float(np.interp(0.28, t_core, x_p)), float(np.interp(0.28, t_core, y_p)), float(np.interp(0.28, t_core, z_core))])
            )
        elif idx_p == 2:
            cone_avoid_pts.append(
                np.array([float(np.interp(0.73, t_core, x_p)), float(np.interp(0.73, t_core, y_p)), float(np.interp(0.73, t_core, z_core))])
            )

    scene.add_fluid_stream_bundle(
        curves=plume_curves,
        values_list=plume_temps,
        cmap="mcm_convect_div",
        lw_hero=2.30,
        lw_companion=1.30,
        alpha_hero=0.97,
        alpha_companion=0.82,
        hero_indices=(0, 2),
        arrow_fracs={0: (0.28,), 2: (0.73,)},
        arrow_len=0.31,
        ribbon_pairs=((0, 1), (3, 4), (5, 6)),
        ribbon_alpha=0.13,
        vmin=700.0,
        vmax=1700.0,
        halo_hero=False,
        alpha_taper=(0.08, 0.04),
        zorder=9,
    )

    # 4c. Multi-Ring Nested 3D Toroidal Wall Recirculation Eddies (4 Left + 4 Right + 2 3D Depth = 10 closed loops)
    eddy_loops: List[Tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    eddy_temps: List[np.ndarray] = []
    recirc_anchor = (1.18, -0.30, 2.25)

    # Nested concentric ring geometry parameters: (r_mid, r_amp, z_mid, z_amp, az_shift_deg)
    ring_defs = [
        (0.92, 0.44, 1.72, 1.32,  0.0),   # Outer primary wall-sweeping boundary loop (hero)
        (0.91, 0.34, 1.70, 1.06,  3.5),   # 2nd nested convective ring
        (0.90, 0.24, 1.68, 0.80,  7.0),   # 3rd nested convective ring
        (0.89, 0.14, 1.66, 0.52, 10.5),   # Tight inner vortex eye loop
    ]
    s_lp = np.linspace(0.0, 1.0, 128)
    # Full seamless closed 2*pi convective loop (zero awkward open break!)
    th_loop = 2.0 * math.pi * s_lp
    cs_t = np.cos(th_loop)
    sn_t = np.sin(th_loop)

    # Left cutaway lobe (indices 0..3) and Right cutaway lobe (indices 4..7)
    for lobe_idx, (base_ang, sw_sign) in enumerate(((-77.0, -1.0), (-13.0, 1.0))):
        for r_idx, (r_mid, r_amp, z_mid, z_amp, az_sh) in enumerate(ring_defs):
            a0 = math.radians(base_ang - sw_sign * az_sh)
            r_lp = r_mid - r_amp * np.sign(cs_t) * (np.abs(cs_t) ** 0.72)
            z_lp = z_mid + z_amp * np.sign(sn_t) * (np.abs(sn_t) ** 0.78)
            az_lp = a0 + sw_sign * 0.09 * np.sin(th_loop)
            x_lp = r_lp * np.cos(az_lp)
            y_lp = r_lp * np.sin(az_lp)
            # Continuous physical thermal cycle: hot inner rise (1520 K) -> cooling dome -> cool wall downflow (780 K)
            cool_span = 410.0 - 52.0 * r_idx
            T_lp = np.clip(1160.0 + cool_span * cs_t - 85.0 * sn_t, 760.0, 1650.0)
            eddy_loops.append((x_lp, y_lp, z_lp))
            eddy_temps.append(T_lp)
            if lobe_idx == 1 and r_idx == 0:
                i_rc = 40
                recirc_anchor = (float(x_lp[i_rc]), float(y_lp[i_rc]), float(z_lp[i_rc]))
            if r_idx == 0:
                cone_avoid_pts.append(np.array([(r_mid + r_amp) * math.cos(a0), (r_mid + r_amp) * math.sin(a0), z_mid + 0.25]))

    # Two 3D mid-cavity depth recirculation loops (indices 8..9) bridging the toroidal volume
    for ang_d, sw_d in ((-58.0, -1.0), (-32.0, 1.0)):
        a0 = math.radians(ang_d)
        r_lp = 0.88 - 0.36 * np.sign(cs_t) * (np.abs(cs_t) ** 0.72)
        z_lp = 1.64 + 1.12 * np.sign(sn_t) * (np.abs(sn_t) ** 0.78)
        az_lp = a0 + sw_d * 0.11 * np.sin(th_loop)
        x_lp = r_lp * np.cos(az_lp)
        y_lp = r_lp * np.sin(az_lp)
        T_lp = np.clip(1165.0 + 365.0 * cs_t - 80.0 * sn_t, 780.0, 1620.0)
        eddy_loops.append((x_lp, y_lp, z_lp))
        eddy_temps.append(T_lp)

    scene.add_convective_eddy_bundle(
        loops=eddy_loops,
        temps_list=eddy_temps,
        cmap="mcm_convect_div",
        lw_hero=2.20,
        lw_nested=1.24,
        alpha_hero=0.96,
        alpha_nested=0.80,
        hero_indices=(0, 4),
        arrow_specs=((0, 0.45), (4, 0.45)),
        arrow_len=0.30,
        vmin=700.0,
        vmax=1700.0,
        halo_hero=False,
        zorder=9,
    )

    # 5. Subtle Depth-Cued Rising Ember / Tracer Particles Riding Along the Braided Plume
    rng = np.random.default_rng(31)
    pxs_l, pys_l, pzs_l, pts_l = [], [], [], []
    for _ in range(160):
        if len(pxs_l) >= 16:
            break
        t_em = float(rng.uniform(0.08, 0.78))
        strand_idx = int(rng.integers(0, len(plume_curves)))
        xp_s, yp_s, zp_s = plume_curves[strand_idx]
        idx_s = int(t_em * (len(xp_s) - 1))
        px = float(xp_s[idx_s]) + float(rng.uniform(-0.07, 0.07))
        py = float(yp_s[idx_s]) + float(rng.uniform(-0.07, 0.07))
        pz = float(zp_s[idx_s])
        cand = np.array([px, py, pz])
        if all(float(np.linalg.norm(cand - ap)) >= 0.48 for ap in cone_avoid_pts):
            pxs_l.append(px)
            pys_l.append(py)
            pzs_l.append(pz)
            pts_l.append(float(np.clip(1680.0 - 400.0 * t_em, 980.0, 1700.0)))
    scene.add_3d_particles(
        pxs_l, pys_l, pzs_l, values=pts_l,
        cmap="mcm_thermal_matte", s=9.5, alpha=0.82, edgecolor="#6A3B28", zorder=10,
    )

    # 6. Inlet Fuel/Air Vector & Upper Flue Exhaust Vector (Cleanly Exiting Above Rim)
    scene.add_force_vector(
        origin=(3.35 * ux, 3.35 * uy, 0.58),
        vec=(-0.80 * ux, -0.80 * uy, 0.0),
        color="#18546B", lw=2.4, label="Fuel / Air Inlet",
        label_offset=(1.28 * ux, 1.28 * uy, 0.44), arrow_ratio=0.30, fontsize=9.0,
    )
    scene.add_force_vector(
        origin=(0.0, 0.0, 5.04),
        vec=(0.0, 0.0, 0.94),
        color="#7A241C", lw=2.5, label="Exhaust Flue",
        label_offset=(0.0, 0.0, 0.30), arrow_ratio=0.28, fontsize=9.4,
    )

    # 7. Short, Crisp, Same-Side Horizontal-First Engineering Callouts
    scene.add_frameless_callout(
        pt_3d=(0.0, -1.78, 2.75),
        text="Refractory Wall\nCutaway",
        color="#1F2933", side="left", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(0.0, -1.16, 1.38),
        text="Internal Field\n$T(r, z)$ Slice",
        color="#1F2933", side="left", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=plume_anchor,
        text="Rising Thermal\nPlume",
        color="#7A241C", side="right", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=recirc_anchor,
        text="Wall Recirculation",
        color="#18546B", side="right", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(0.98, -0.20, 0.04),
        text="Heated Hearth Zone",
        color="#6E3024", side="right", fontsize=9.1,
    )

    # 8. Matte Temperature Colorbar
    scene.add_colorbar(
        cmap_name="mcm_thermal_matte",
        vmin=650.0, vmax=1720.0,
        label="Gas Temperature $T$ (K)",
        rect=(0.848, 0.20, 0.024, 0.57),
        ticks=[700, 950, 1200, 1450, 1700],
    )

    scene.set_bounds(xlim=(-2.80, 3.65), ylim=(-2.80, 2.80), zlim=(-0.48, 6.28))
    return scene.save(out_png, dpi=dpi, export_editable=export_editable)


if __name__ == "__main__":
    build_3d_aircraft_aerodynamics_scene("ex_21_3d_aircraft_airflow.png")
    build_3d_furnace_cutaway_motion_scene("ex_22_3d_furnace_cutaway_motion.png")
