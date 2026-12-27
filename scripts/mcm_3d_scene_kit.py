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


# ---------------------------------------------------------------------------
# Strictly Non-Neon Matte Thermal Colormap (Monotonic Grayscale Luminance)
# ---------------------------------------------------------------------------
def _register_scene3d_colormaps() -> None:
    """Register matte thermal and aerodynamic flow colormaps with zero HSV neon."""
    specs = {
        "mcm_thermal_matte": [
            "#25364A",  # Cool slate navy (low T)
            "#4A5D73",  # Steel slate
            "#8A5448",  # Muted brick rust
            "#BA764B",  # Warm terracotta
            "#D6A468",  # Muted ochre gold
            "#F2DEC0",  # Luminous warm ivory core (high T)
        ],
        "mcm_aero_speed": [
            "#AEC5D6",  # Slow stagnation cool steel
            "#7FA4BE",  # Freestream steel blue
            "#4A829D",  # Accelerated teal-blue
            "#255E74",  # Suction crest deep teal
            "#163A52",  # Peak speed deep navy
        ],
        "mcm_convect_div": [
            "#18546B",  # Descending cooler recirculation (deep teal)
            "#3B768B",  # Mid-cool transition
            "#8A6B5D",  # Neutral transition
            "#9A3C2C",  # Ascending hot core (deep rust)
            "#6B1F18",  # Peak thermal plume core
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
    ) -> None:
        _register_scene3d_colormaps()
        self.track = track
        self.pal = apply_mcm_style(track)
        self.elev = float(elev)
        self.azim = float(azim)
        self.show_axes = bool(show_axes)
        self.bg_color = bg_color
        self.zoom = float(zoom)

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
        self._front_polys: List[Tuple[List[np.ndarray], List[Tuple[float, float, float, float]], int]] = []
        self._callouts: List[Dict[str, object]] = []
        self._vector_labels: List[Tuple[Tuple[float, float, float], str, str, float]] = []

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

        if halo:
            self.ax.plot(xa, ya, za, color="#FFFFFF", lw=lw + 1.8, alpha=0.82, zorder=zorder - 0.3)

        cm_obj = plt.get_cmap(cmap)
        norm = None
        if values is not None:
            va = np.asarray(values, dtype=float)
            lo = float(np.nanmin(va)) if vmin is None else float(vmin)
            hi = float(np.nanmax(va)) if vmax is None else float(vmax)
            if hi <= lo:
                hi = lo + 1.0
            norm = Normalize(vmin=lo, vmax=hi)
            segs = np.stack([pts[:-1], pts[1:]], axis=1)
            mid_v = 0.5 * (va[:-1] + va[1:])
            seg_cols = cm_obj(norm(mid_v))
            seg_cols[:, 3] = alpha
            lc = Line3DCollection(segs, colors=seg_cols, linewidths=lw, zorder=zorder)
            self.ax.add_collection3d(lc)
        else:
            va = None
            self.ax.plot(xa, ya, za, color=color, lw=lw, alpha=alpha, zorder=zorder)

        # Arc-length parameterized solid 3D conical arrowheads
        deltas = np.diff(pts, axis=0)
        seg_lens = np.linalg.norm(deltas, axis=1)
        cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
        total_len = float(cum[-1])
        if total_len < 1e-6 or not arrow_fracs:
            return

        cone_verts: List[np.ndarray] = []
        cone_fcs: List[Tuple[float, float, float, float]] = []
        for frac in arrow_fracs:
            target = float(np.clip(frac, 0.04, 0.98)) * total_len
            idx = int(np.searchsorted(cum, target))
            idx = max(1, min(idx, len(pts) - 1))
            t_seg = (target - cum[idx - 1]) / max(cum[idx] - cum[idx - 1], 1e-9)
            p_pos = pts[idx - 1] + t_seg * (pts[idx] - pts[idx - 1])
            i_prev = max(0, idx - 2)
            i_next = min(len(pts) - 1, idx + 1)
            tang = _unit_vec(pts[i_next] - pts[i_prev])
            tip = p_pos + 0.45 * arrow_len * tang

            if values is not None and norm is not None:
                v_at = float(va[idx - 1] + t_seg * (va[idx] - va[idx - 1]))
                a_rgb = cm_obj(norm(v_at))[:3]
            else:
                a_rgb = to_rgb(color)

            tris = _cone_mesh(tip, tang, length=arrow_len, radius=0.33 * arrow_len, n_sides=10)
            shaded = _shade_polygon_list(tris, a_rgb, ls=self.ls, view_dir=self._view_dir, ambient=0.44, diffuse=0.52)
            cone_verts.extend(tris)
            cone_fcs.extend([(r, g, b, min(1.0, alpha + 0.05)) for (r, g, b) in shaded])

        if cone_verts:
            self._front_polys.append((cone_verts, cone_fcs, zorder + 1))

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

        tris = _cone_mesh(tip, d_hat, length=head_len, radius=0.36 * head_len, n_sides=12)
        shaded = _shade_polygon_list(tris, to_rgb(color), ls=self.ls, view_dir=self._view_dir, ambient=0.45, diffuse=0.50)
        self._front_polys.append((tris, [(r, g, b, 0.98) for (r, g, b) in shaded], zorder + 1))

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
    # Primitive 10: Frameless Projected Engineering Callout
    # -----------------------------------------------------------------------
    def add_frameless_callout(
        self,
        pt_3d: Sequence[float],
        xy_text_frac: Tuple[float, float],
        text: str,
        color: str = "#1F2933",
        leader_color: str = "#64748B",
        ha: str = "left",
        va: str = "center",
        fontsize: float = 9.2,
    ) -> None:
        """Queue a bare frameless callout (no box, muted thin leader + dot anchor) on a 3D feature."""
        self._callouts.append(
            {
                "pt_3d": (float(pt_3d[0]), float(pt_3d[1]), float(pt_3d[2])),
                "xy_text_frac": (float(xy_text_frac[0]), float(xy_text_frac[1])),
                "text": str(text),
                "color": color,
                "leader_color": leader_color,
                "ha": ha,
                "va": va,
                "fontsize": float(fontsize),
            }
        )

    # -----------------------------------------------------------------------
    # Finalization & Export
    # -----------------------------------------------------------------------
    def finalize(self) -> None:
        """Flush unified depth-sorted solid mesh, enforce equal 3D aspect, and project all callouts."""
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

        # 3. Flush foreground 3D cone arrowheads grouped by zorder
        if self._front_polys:
            by_z: Dict[int, Tuple[List[np.ndarray], List[Tuple[float, float, float, float]]]] = {}
            for vs, fcs, zo in self._front_polys:
                bucket = by_z.setdefault(int(zo), ([], []))
                bucket[0].extend(vs)
                bucket[1].extend(fcs)
            for zo, (vs, fcs) in sorted(by_z.items()):
                coll = Poly3DCollection(vs, facecolors=fcs, edgecolors="none", antialiaseds=True, zorder=zo)
                self.ax.add_collection3d(coll)

        # 4. Enforce true equal-scale 3D bounding box so spheres/cylinders/aircraft never distort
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

        # 5. Project 3D vector labels and frameless callouts onto a clean 2D overlay canvas
        self.fig.canvas.draw()
        inv_fig = self.fig.transFigure.inverted()
        ov = self.fig.add_axes([0.0, 0.0, 1.0, 1.0], frameon=False, zorder=20)
        ov.set_xlim(0.0, 1.0)
        ov.set_ylim(0.0, 1.0)
        ov.set_axis_off()
        self._overlay_ax = ov

        def _proj_to_fig(pt3: Tuple[float, float, float]) -> Tuple[float, float]:
            x2, y2, _ = proj3d.proj_transform(pt3[0], pt3[1], pt3[2], self.ax.get_proj())
            disp = self.ax.transData.transform([x2, y2])
            fx, fy = inv_fig.transform(disp)
            return float(fx), float(fy)

        for pt3, lbl, col, fs in self._vector_labels:
            fx, fy = _proj_to_fig(pt3)
            ov.text(
                fx, fy, lbl,
                fontsize=fs, fontweight="bold", color=col,
                ha="center", va="center", zorder=24,
            )

        for co in self._callouts:
            fx_p, fy_p = _proj_to_fig(co["pt_3d"])
            tx, ty = co["xy_text_frac"]
            ha = str(co["ha"])
            va = str(co["va"])
            lc = str(co["leader_color"])

            # Slight gap between leader tip and text start so ink never touches letters
            gap = 0.008
            if ha == "left":
                lx_end = tx - gap
            elif ha == "right":
                lx_end = tx + gap
            else:
                lx_end = tx

            # Crisp 2-segment engineering leader (short horizontal landing shoulder + diagonal pointer)
            shoulder = 0.018
            elbow_span = shoulder + 0.015
            if ha == "left" and (lx_end - fx_p) > elbow_span:
                kx = lx_end - shoulder
                ov.plot([fx_p, kx, lx_end], [fy_p, ty, ty], color=lc, lw=0.90, alpha=0.86, solid_capstyle="round", zorder=21)
            elif ha == "right" and (fx_p - lx_end) > elbow_span:
                kx = lx_end + shoulder
                ov.plot([fx_p, kx, lx_end], [fy_p, ty, ty], color=lc, lw=0.90, alpha=0.86, solid_capstyle="round", zorder=21)
            else:
                ov.plot([fx_p, lx_end], [fy_p, ty], color=lc, lw=0.90, alpha=0.86, solid_capstyle="round", zorder=21)

            ov.scatter([fx_p], [fy_p], s=14, color=lc, edgecolors="#FFFFFF", linewidths=0.55, zorder=22)
            ov.text(
                tx, ty, str(co["text"]),
                fontsize=float(co["fontsize"]),
                fontweight="semibold",
                color=str(co["color"]),
                ha=ha, va=va, zorder=23,
            )

    def save(
        self,
        out_png: str,
        dpi: int = 600,
        export_editable: bool = False,
        editable_dir: Optional[str] = None,
    ) -> Tuple[str, str]:
        """Finalize 3D scene and export 600-DPI color + grayscale PNG pair."""
        self.finalize()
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
        figsize=(8.2, 5.25),
        elev=20.0,
        azim=-130.0,
        show_axes=False,
        axes_rect=(-0.06, -0.02, 0.88, 0.94),
        zoom=1.22,
    )
    scene.set_title("3D Aerodynamic Flow Field, Wingtip Vortices & Force Equilibrium", y=0.96, fontsize=11.4)

    # 1. Subtle ground altitude shadow / reference datum plane
    scene.add_reference_grid(
        xlim=(-5.2, 6.0),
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
    # Disjoint axial segments eliminate any radome-to-fuselage surface z-fighting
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

    # 6. 3D Airflow Streamlines Sweeping Over the Cambered Wings & Fuselage
    def _wing_le_chord_z(y_abs: float) -> Tuple[float, float, float]:
        xle = float(np.interp(y_abs, span_w, xle_w))
        ch = float(np.interp(y_abs, span_w, chord_w))
        zw = float(np.interp(y_abs, span_w, z_w))
        return xle, ch, zw

    stream_ys = [-3.95, -2.75, -1.45, 0.0, 1.45, 2.75, 3.95]
    v_min, v_max = 0.86, 1.40
    for sy in stream_ys:
        if abs(sy) < 0.2:
            xs = np.linspace(-5.15, 3.30, 95)
            bump = 0.68 * np.exp(-((xs + 1.15) / 2.35) ** 2) + 0.16 * np.exp(-((xs - 1.2) / 1.8) ** 2)
            zs = 0.14 + bump
            ys = np.zeros_like(xs)
            spd = 0.96 + 0.30 * np.exp(-((xs + 1.45) / 1.5) ** 2)
            scene.add_motion_streamline(
                xs, ys, zs, values=spd, cmap="mcm_aero_speed",
                lw=1.85, alpha=0.88, arrow_fracs=(0.20, 0.68), arrow_len=0.34,
                vmin=v_min, vmax=v_max, zorder=8,
            )
        else:
            xle, ch, zw = _wing_le_chord_z(abs(sy))
            xs = np.linspace(xle - 2.30, xle + ch + 2.65, 110)
            s_rel = (xs - xle) / max(ch, 0.3)
            arch = (0.36 + 0.14 * ch) * np.exp(-((s_rel - 0.32) / 0.56) ** 2)
            downwash = -0.22 * (1.0 / (1.0 + np.exp(-2.2 * (s_rel - 1.05))))
            zs = zw + 0.14 + arch + downwash
            inboard = -np.sign(sy) * 0.14 * np.exp(-((s_rel - 0.55) / 0.95) ** 2)
            ys = sy + inboard
            spd = 0.94 + 0.42 * np.exp(-((s_rel - 0.30) / 0.48) ** 2) - 0.08 * np.exp(-((s_rel + 0.35) / 0.32) ** 2)
            scene.add_motion_streamline(
                xs, ys, zs, values=spd, cmap="mcm_aero_speed",
                lw=1.95, alpha=0.92, arrow_fracs=(0.22, 0.72), arrow_len=0.34,
                vmin=v_min, vmax=v_max, zorder=8,
            )

    # 7. Twin Counter-Rotating 3D Helical Wingtip Vortices
    for sy, rot_dir in ((-1.0, -1), (1.0, 1)):
        y_tip = sy * 5.14
        z_tip = 0.42
        scene.add_helical_vortex(
            x_start=1.96, x_end=5.95, y0=y_tip, z0=z_tip,
            r_start=0.07, r_end=0.48, turns=2.55, direction=rot_dir,
            color="#245672", lw=1.95, alpha=0.90, phase_offset=0.0,
            arrow_fracs=(0.34, 0.76), arrow_len=0.31, zorder=8,
        )
        scene.add_helical_vortex(
            x_start=2.04, x_end=5.75, y0=y_tip, z0=z_tip,
            r_start=0.06, r_end=0.36, turns=2.35, direction=rot_dir,
            color="#628CA6", lw=1.25, alpha=0.72, phase_offset=math.pi,
            arrow_fracs=(0.54,), arrow_len=0.25, zorder=8,
        )

    # 8. Four Clean 3D Aerodynamic Force Vectors Radiating from Center of Gravity
    scene.ax.scatter([0.0], [0.0], [0.58], s=44, color="#1D3557", edgecolors="#FFFFFF", linewidths=0.9, zorder=11)
    scene.add_force_vector(
        origin=(0.0, 0.0, 0.60), vec=(0.0, 0.0, 2.68),
        color="#1D3557", lw=2.6, label=r"Lift $\mathbf{L}$",
        label_offset=(0.0, 0.0, 0.44), arrow_ratio=0.17, fontsize=10.2,
    )
    scene.add_force_vector(
        origin=(0.0, 0.0, -0.58), vec=(0.0, 0.0, -1.72),
        color="#4A5A6A", lw=2.5, label=r"Weight $\mathbf{W}$",
        label_offset=(0.0, 0.0, -0.38), arrow_ratio=0.21, fontsize=10.2,
    )
    scene.add_force_vector(
        origin=(-4.70, 0.0, -0.06), vec=(-1.72, 0.0, 0.0),
        color="#236862", lw=2.6, label=r"Thrust $\mathbf{T}$",
        label_offset=(-0.48, 0.0, -0.28), arrow_ratio=0.21, fontsize=10.2,
    )
    scene.add_force_vector(
        origin=(4.72, 0.0, 0.28), vec=(1.82, 0.0, 0.0),
        color="#9A3E30", lw=2.6, label=r"Drag $\mathbf{D}$",
        label_offset=(0.48, 0.0, 0.28), arrow_ratio=0.21, fontsize=10.2,
    )

    # 9. Calm Frameless Engineering Callouts (Zero Crossed Leaders, Zero Colorbar Collision)
    scene.add_frameless_callout(
        pt_3d=(0.0, 0.0, 0.58), xy_text_frac=(0.25, 0.80),
        text="Center of Gravity (CG)", color="#1D3557", ha="right", fontsize=9.2,
    )
    scene.add_frameless_callout(
        pt_3d=(0.15, 2.75, 0.72), xy_text_frac=(0.19, 0.63),
        text="Upper-Surface\nSuction Flow", color="#1E5368", ha="right", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(4.05, 0.0, 1.78), xy_text_frac=(0.64, 0.83),
        text="Vertical Stabilizer", color="#1F2933", ha="left", fontsize=9.2,
    )
    scene.add_frameless_callout(
        pt_3d=(0.62, -3.55, 0.24), xy_text_frac=(0.56, 0.14),
        text="Swept Cambered Airfoil", color="#1F2933", ha="left", fontsize=9.2,
    )
    scene.add_frameless_callout(
        pt_3d=(4.05, -5.16, 0.58), xy_text_frac=(0.68, 0.26),
        text="Wingtip Vortex\nRoll-Up", color="#245672", ha="left", fontsize=9.1,
    )

    # 10. Clean Scalar Colorbar for Local Flow Speed Ratio
    scene.add_colorbar(
        cmap_name="mcm_aero_speed",
        vmin=v_min, vmax=v_max,
        label=r"Local Speed Ratio $V / V_\infty$",
        rect=(0.885, 0.21, 0.022, 0.56),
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
        figsize=(8.0, 5.45),
        elev=21.0,
        azim=-46.0,
        show_axes=False,
        axes_rect=(-0.03, 0.00, 0.74, 0.92),
        zoom=1.18,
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
            alpha=0.88, add_contours=True, contour_levels=5, contour_color="#26323E",
        )

    # 4. Internal 3D Convective Circulation Streamlines & Swirling Thermal Plume
    # 4a. Central helical rising thermal core plume ascending into the exhaust chimney
    t_core = np.linspace(0.0, 1.0, 120)
    z_core = 0.18 + 5.26 * t_core
    r_swirl = 0.19 * (1.0 - 0.30 * np.clip((z_core - 3.0) / 2.2, 0.0, 1.0))
    th_sw = math.radians(-46.0) + 2.10 * math.pi * t_core
    x_c = r_swirl * np.cos(th_sw)
    y_c = r_swirl * np.sin(th_sw)
    T_c = 1690.0 - 440.0 * t_core
    scene.add_motion_streamline(
        x_c, y_c, z_core, values=T_c, cmap="mcm_convect_div",
        lw=2.5, alpha=0.98, arrow_fracs=(0.24, 0.56, 0.86), arrow_len=0.33,
        vmin=780.0, vmax=1650.0, halo=True, zorder=9,
    )

    # 4b. Twin symmetrical 3D toroidal convective recirculation cells flanking the open cutaway
    for ang_l, sw_sign in ((-76.0, -1.0), (-16.0, 1.0)):
        a0 = math.radians(ang_l)
        s = np.linspace(0.0, 1.0, 110)
        th_loop = 2.0 * math.pi * (0.04 + 0.90 * s)
        r_mid = 0.84
        r_amp = 0.49
        z_mid = 1.66
        z_amp = 1.24
        cs_t = np.cos(th_loop)
        sn_t = np.sin(th_loop)
        r_lp = r_mid - r_amp * np.sign(cs_t) * (np.abs(cs_t) ** 0.72)
        z_lp = z_mid + z_amp * np.sign(sn_t) * (np.abs(sn_t) ** 0.78)
        az_lp = a0 + sw_sign * 0.12 * np.sin(th_loop)
        x_lp = r_lp * np.cos(az_lp)
        y_lp = r_lp * np.sin(az_lp)
        # Buoyancy-consistent thermal polarity: hot rising inner core (cs_t > 0) -> cool descending outer wall (cs_t < 0)
        T_lp = 1190.0 + 460.0 * cs_t - 90.0 * sn_t
        scene.add_motion_streamline(
            x_lp, y_lp, z_lp, values=T_lp, cmap="mcm_convect_div",
            lw=2.25, alpha=0.96, arrow_fracs=(0.08, 0.48, 0.88), arrow_len=0.30,
            vmin=780.0, vmax=1650.0, halo=True, zorder=9,
        )

    # 5. Depth-Cued 3D Suspended Tracer Particles (refined size & density so arrows stay unobstructed)
    rng = np.random.default_rng(17)
    n_p = 22
    p_z = rng.uniform(0.35, 4.45, n_p)
    p_rmax = np.interp(p_z, z_shell, ri_shell * 0.76)
    p_r = rng.uniform(0.10, 0.88, n_p) * p_rmax
    p_ang = np.radians(rng.uniform(-80.0, -10.0, n_p))
    pxs = p_r * np.cos(p_ang)
    pys = p_r * np.sin(p_ang)
    p_temp = 1660.0 - 540.0 * (p_r / np.maximum(p_rmax, 0.2)) - 95.0 * p_z
    scene.add_3d_particles(
        pxs, pys, p_z, values=np.clip(p_temp, 700.0, 1700.0),
        cmap="mcm_thermal_matte", s=18.0, alpha=0.88, edgecolor="#3B2A22", zorder=10,
    )

    # 6. Inlet Fuel/Air Vector & Upper Flue Exhaust Vector
    scene.add_force_vector(
        origin=(3.38 * ux, 3.38 * uy, 0.58),
        vec=(-0.82 * ux, -0.82 * uy, 0.0),
        color="#18546B", lw=2.4, label="Fuel / Air Inlet",
        label_offset=(1.28 * ux, 1.28 * uy, 0.48), arrow_ratio=0.30, fontsize=9.0,
    )
    scene.add_force_vector(
        origin=(0.0, 0.0, 4.95),
        vec=(0.0, 0.0, 0.92),
        color="#7A241C", lw=2.5, label="Exhaust Flue",
        label_offset=(0.0, 0.0, 0.30), arrow_ratio=0.28, fontsize=9.4,
    )

    # 7. Calm Frameless Engineering Callouts (Zero Boxes, Generous Clearance From Colorbar)
    scene.add_frameless_callout(
        pt_3d=(0.0, -1.78, 3.05), xy_text_frac=(0.17, 0.75),
        text="Refractory Wall\nCutaway", color="#1F2933", ha="right", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(0.0, -1.24, 2.52), xy_text_frac=(0.16, 0.47),
        text="Internal Field\n$T(r, z)$ Slice", color="#1F2933", ha="right", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(0.14, -0.18, 3.35), xy_text_frac=(0.61, 0.77),
        text="Rising Thermal\nCore Plume", color="#7A241C", ha="left", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(1.28, -0.37, 1.78), xy_text_frac=(0.62, 0.51),
        text="Wall Recirculation\n(Cooler Downflow)", color="#18546B", ha="left", fontsize=9.1,
    )
    scene.add_frameless_callout(
        pt_3d=(0.45, -0.45, 0.14), xy_text_frac=(0.62, 0.14),
        text="Heated Hearth &\nBurner Zone", color="#6E3024", ha="left", fontsize=9.1,
    )

    # 8. Matte Temperature Colorbar
    scene.add_colorbar(
        cmap_name="mcm_thermal_matte",
        vmin=650.0, vmax=1720.0,
        label="Gas Temperature $T$ (K)",
        rect=(0.875, 0.20, 0.024, 0.57),
        ticks=[700, 950, 1200, 1450, 1700],
    )

    scene.set_bounds(xlim=(-2.80, 3.65), ylim=(-2.80, 2.80), zlim=(-0.48, 6.20))
    return scene.save(out_png, dpi=dpi, export_editable=export_editable)


if __name__ == "__main__":
    build_3d_aircraft_aerodynamics_scene("ex_21_3d_aircraft_airflow.png")
    build_3d_furnace_cutaway_motion_scene("ex_22_3d_furnace_cutaway_motion.png")
