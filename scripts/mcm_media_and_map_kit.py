"""Real Geographic Cartography & Open-License Context Photo Toolkit for MCM/ICM Papers.

Supports two authentic O-prize visual media beyond synthetic plots and SVGs:
  1. Real Georeferenced Basemaps & GIS Overlays (Esri World Light Gray Canvas,
     World Ocean Bathymetry, World Physical Relief, World Street, World Imagery,
     plus optional local GeoJSON fallback) projected cleanly in Web Mercator
     (EPSG:3857) with true lon/lat degree ticks, geodesic km scale bars,
     minimalist north arrows, and muted academic styling.
  2. Real-World Context Photos & Domain Exemplars (open-license scientific specimen
     retrieval via iNaturalist API with verified CC attribution, plus clean hairline
     academic framing, multi-panel photo-to-model composites, and vector callouts).
"""

import io
import json
import math
import os
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import requests
from PIL import Image, ImageOps

from mcm_mpl_kit import apply_mcm_style, get_palette, save_mcm_figure

USER_AGENT = "MCM-Academic-Paper-MapKit/1.0 (Academic Research & Cartography)"
EARTH_RADIUS_M = 6378137.0

ESRI_LAYERS = {
    "light_gray": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "labels": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
        "credit": "Basemap: Esri World Light Gray Canvas",
    },
    "ocean": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}",
        "labels": "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Reference/MapServer/tile/{z}/{y}/{x}",
        "credit": "Basemap: Esri World Ocean Bathymetry",
    },
    "physical": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Physical_Map/MapServer/tile/{z}/{y}/{x}",
        "labels": "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
        "credit": "Basemap: Esri World Physical Relief",
    },
    "street": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        "labels": None,
        "credit": "Basemap: Esri World Street Map",
    },
    "imagery": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "labels": "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
        "credit": "Imagery: Esri World Imagery",
    },
}


# ---------------------------------------------------------------------------
# Web Mercator Projection Helpers (EPSG:4326 <-> EPSG:3857)
# ---------------------------------------------------------------------------
def lonlat_to_merc(lon, lat):
    """Convert longitude/latitude (degrees) to Web Mercator meters (x, y)."""
    lon_arr = np.asarray(lon, dtype=float)
    lat_arr = np.clip(np.asarray(lat, dtype=float), -85.05112878, 85.05112878)
    x = EARTH_RADIUS_M * np.radians(lon_arr)
    y = EARTH_RADIUS_M * np.log(np.tan(np.pi / 4.0 + np.radians(lat_arr) / 2.0))
    return x, y


def _deg2tile_float(lon: float, lat: float, z: int) -> Tuple[float, float]:
    lat_rad = math.radians(max(min(lat, 85.05112878), -85.05112878))
    n = 2.0 ** z
    xt = (lon + 180.0) / 360.0 * n
    yt = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return xt, yt


def _tile2lonlat(xt: float, yt: float, z: int) -> Tuple[float, float]:
    n = 2.0 ** z
    lon = xt / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(math.pi * (1.0 - 2.0 * yt / n)))
    return lon, math.degrees(lat_rad)


def _choose_zoom(lon_min: float, lon_max: float, lat_min: float, lat_max: float, max_tiles: int = 36) -> int:
    for z in range(15, 1, -1):
        x0, y1 = _deg2tile_float(lon_min, lat_max, z)
        x1, y0 = _deg2tile_float(lon_max, lat_min, z)
        nx = int(math.floor(x1)) - int(math.floor(x0)) + 1
        ny = int(math.floor(y0)) - int(math.floor(y1)) + 1
        if nx * ny <= max_tiles and nx >= 2 and ny >= 2:
            return z
    return 4


def _fetch_tile_mosaic(
    lon_bounds: Tuple[float, float],
    lat_bounds: Tuple[float, float],
    style: str = "light_gray",
    with_labels: bool = False,
    zoom: Optional[int] = None,
    timeout: int = 10,
) -> Tuple[Optional[Image.Image], Tuple[float, float, float, float], str]:
    """Fetch and stitch georeferenced Esri map tiles into a single RGB mosaic."""
    cfg = ESRI_LAYERS.get(style, ESRI_LAYERS["light_gray"])
    lon_min, lon_max = lon_bounds
    lat_min, lat_max = lat_bounds
    z = zoom if zoom is not None else _choose_zoom(lon_min, lon_max, lat_min, lat_max)
    n_max = (1 << z) - 1

    fx0, fy0 = _deg2tile_float(lon_min, lat_max, z)
    fx1, fy1 = _deg2tile_float(lon_max, lat_min, z)
    tx0 = max(0, int(math.floor(fx0)))
    tx1 = min(n_max, int(math.floor(fx1)))
    ty0 = max(0, int(math.floor(fy0)))
    ty1 = min(n_max, int(math.floor(fy1)))

    nx = tx1 - tx0 + 1
    ny = ty1 - ty0 + 1
    mosaic = Image.new("RGBA", (nx * 256, ny * 256), (236, 241, 245, 255))
    sess = requests.Session()
    sess.headers.update({"User-Agent": USER_AGENT})

    ok_count = 0
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            url = cfg["url"].format(z=z, x=tx, y=ty)
            try:
                r = sess.get(url, timeout=timeout)
                if r.status_code == 200 and len(r.content) > 400:
                    tile = Image.open(io.BytesIO(r.content)).convert("RGBA")
                    mosaic.paste(tile, ((tx - tx0) * 256, (ty - ty0) * 256))
                    ok_count += 1
            except Exception:
                continue
            if with_labels and cfg.get("labels"):
                try:
                    rl = sess.get(cfg["labels"].format(z=z, x=tx, y=ty), timeout=timeout)
                    if rl.status_code == 200 and len(rl.content) > 200:
                        ltile = Image.open(io.BytesIO(rl.content)).convert("RGBA")
                        mosaic.alpha_composite(ltile, ((tx - tx0) * 256, (ty - ty0) * 256))
                except Exception:
                    pass

    if ok_count == 0:
        return None, (0.0, 1.0, 0.0, 1.0), cfg["credit"]

    west_lon, north_lat = _tile2lonlat(tx0, ty0, z)
    east_lon, south_lat = _tile2lonlat(tx1 + 1, ty1 + 1, z)
    mx0, my1 = lonlat_to_merc(west_lon, north_lat)
    mx1, my0 = lonlat_to_merc(east_lon, south_lat)
    return mosaic.convert("RGB"), (float(mx0), float(mx1), float(my0), float(my1)), cfg["credit"]


def _fmt_deg(v: float, pos_hemi: str, neg_hemi: str, step: float) -> str:
    if abs(v) < 1e-6:
        return "0°"
    hemi = neg_hemi if v < 0 else pos_hemi
    if step >= 1.0 - 1e-6:
        return f"{int(round(abs(v)))}°{hemi}"
    if step >= 0.1 - 1e-6:
        return f"{abs(v):.1f}°{hemi}"
    return f"{abs(v):.2f}°{hemi}"


def _nice_ticks(lo: float, hi: float, n_target: int = 4) -> Tuple[np.ndarray, float]:
    span = abs(hi - lo)
    raw = span / max(n_target, 2)
    for step in [0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 15.0, 20.0, 30.0, 45.0, 60.0, 90.0]:
        if step >= raw * 0.78:
            start = math.ceil(lo / step - 1e-9) * step
            vals = np.arange(start, hi + step * 1e-6, step)
            if 2 <= len(vals) <= 6:
                return vals, step
    vals = np.linspace(lo, hi, n_target)
    return vals, float(abs(vals[1] - vals[0])) if len(vals) > 1 else 1.0


def _draw_local_geojson(ax: plt.Axes, geojson_path: str, land_fc: str = "#E6EAEE", edge_ec: str = "#6B7885") -> None:
    """Optional offline fallback drawing polygons from a local GeoJSON file in Web Mercator."""
    data = json.load(open(geojson_path, encoding="utf-8"))
    feats = data.get("features", [data])
    for ft in feats:
        geom = ft.get("geometry", ft)
        gtype = geom.get("type")
        polys = [geom["coordinates"]] if gtype == "Polygon" else (geom["coordinates"] if gtype == "MultiPolygon" else [])
        for poly in polys:
            if not poly:
                continue
            ring = np.asarray(poly[0], dtype=float)
            xs, ys = lonlat_to_merc(ring[:, 0], ring[:, 1])
            ax.fill(xs, ys, facecolor=land_fc, edgecolor=edge_ec, lw=0.65, zorder=1)


# ---------------------------------------------------------------------------
# Public Cartographic Functions
# ---------------------------------------------------------------------------
def geodesic_polyline_km(lons: Sequence[float], lats: Sequence[float]) -> float:
    """Compute true Haversine geodesic distance (km) along a sequence of (lon, lat) coordinates."""
    if len(lons) < 2 or len(lats) < 2:
        return 0.0
    R_km = 6371.0088
    total = 0.0
    for i in range(len(lons) - 1):
        p1, p2 = math.radians(lats[i]), math.radians(lats[i + 1])
        dp = p2 - p1
        dl = math.radians(lons[i + 1] - lons[i])
        a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
        total += 2.0 * R_km * math.asin(min(1.0, math.sqrt(a)))
    return total


def draw_wind_arrow(
    ax: plt.Axes,
    lon: float,
    lat: float,
    wind_from_deg: float,
    span_frac: float = 0.12,
    color: str = "#33414E",
    label: str = "",
) -> None:
    """Plot a meteorologically accurate downwind vector arrow from a 'wind-from' azimuth (deg).

    Meteorological convention: 0 deg = wind FROM North (blows South); 270 deg = wind FROM West (blows East).
    """
    x0, y0 = lonlat_to_merc(lon, lat)
    xlim, ylim = ax.get_xlim(), ax.get_ylim()
    step = span_frac * min(abs(xlim[1] - xlim[0]), abs(ylim[1] - ylim[0]))
    downwind_rad = math.radians((wind_from_deg + 180.0) % 360.0)
    dx = step * math.sin(downwind_rad)
    dy = step * math.cos(downwind_rad)
    ax.annotate(
        "",
        xy=(float(x0) + dx, float(y0) + dy),
        xytext=(float(x0), float(y0)),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=1.6, mutation_scale=12),
        zorder=11,
    )
    if label:
        ax.text(
            float(x0) + 0.5 * dx, float(y0) + 0.5 * dy, label,
            ha="center", va="bottom", fontsize=9.2, fontweight="bold", color=color,
            bbox=dict(facecolor="white", edgecolor="#CBD4DC", pad=1.4, alpha=0.88),
            zorder=12,
        )


def add_north_arrow(ax: plt.Axes, loc: Tuple[float, float] = (0.93, 0.84), color: str = "#1C252C") -> None:
    """Draw a minimalist academic north arrow inside axes-fraction coordinates."""
    x, y = loc
    arrow_head, arrow_tail = 0.065, 0.035
    ax.annotate(
        "",
        xy=(x, y + arrow_head),
        xytext=(x, y - arrow_tail),
        xycoords="axes fraction",
        textcoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>", color=color, lw=1.4, mutation_scale=11),
        zorder=12,
    )
    ax.text(
        x, y + 0.072, "N",
        transform=ax.transAxes, ha="center", va="bottom",
        fontsize=9.6, fontweight="bold", color=color,
        bbox=dict(facecolor="white", edgecolor="none", pad=0.6, alpha=0.84),
        zorder=12,
    )


def add_scale_bar(
    ax: plt.Axes,
    lon_bounds: Tuple[float, float],
    lat_bounds: Tuple[float, float],
    loc: Tuple[float, float] = (0.05, 0.06),
    color: str = "#1C252C",
) -> None:
    """Draw a latitude-calibrated geodesic km scale bar in axes-fraction space."""
    lat_mid = 0.5 * (lat_bounds[0] + lat_bounds[1])
    x0, _ = lonlat_to_merc(lon_bounds[0], lat_mid)
    x1, _ = lonlat_to_merc(lon_bounds[1], lat_mid)
    merc_span = abs(float(x1) - float(x0))
    # True ground span in km at lat_mid (Mercator stretches by 1/cos(lat))
    true_km = (merc_span * math.cos(math.radians(lat_mid))) / 1000.0
    target_km = true_km * 0.22
    nice_km = 1.0
    for cand in [0.5, 1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000]:
        if cand <= target_km * 1.25:
            nice_km = cand
    bar_frac = (nice_km * 1000.0 / math.cos(math.radians(lat_mid))) / max(merc_span, 1.0)
    bar_frac = min(max(bar_frac, 0.08), 0.34)
    bx, by = loc
    pad_x, pad_y, tick_half = 0.015, 0.022, 0.008
    # Subtle white backdrop pill for readability over ocean/imagery
    rect = mpatches.FancyBboxPatch(
        (bx - pad_x, by - pad_y), bar_frac + 2 * pad_x, 0.072,
        boxstyle="round,pad=0.008", transform=ax.transAxes,
        facecolor="white", edgecolor="#CBD4DC", lw=0.6, alpha=0.88, zorder=11,
    )
    ax.add_patch(rect)
    ax.plot([bx, bx + bar_frac], [by, by], transform=ax.transAxes, color=color, lw=2.2, solid_capstyle="butt", zorder=12)
    ax.plot([bx, bx], [by - tick_half, by + tick_half], transform=ax.transAxes, color=color, lw=1.1, zorder=12)
    ax.plot([bx + bar_frac, bx + bar_frac], [by - tick_half, by + tick_half], transform=ax.transAxes, color=color, lw=1.1, zorder=12)
    lbl = f"{int(nice_km)} km" if nice_km >= 1 else f"{int(nice_km * 1000)} m"
    ax.text(bx + bar_frac / 2.0, by + 0.013, lbl, transform=ax.transAxes, ha="center", va="bottom",
            fontsize=9.2, fontweight="bold", color=color, zorder=12)


def plot_geo_basemap(
    lon_bounds: Tuple[float, float],
    lat_bounds: Tuple[float, float],
    style: str = "light_gray",
    with_labels: bool = False,
    zoom: Optional[int] = None,
    ax: Optional[plt.Axes] = None,
    track: str = "A",
    desaturate: float = 0.25,
    add_scale: bool = True,
    add_north: bool = True,
    add_credit: bool = True,
    local_geojson: Optional[str] = None,
) -> Tuple[plt.Figure, plt.Axes, Callable]:
    """Render an authentic georeferenced Esri basemap ready for Matplotlib overlays.

    Returns (fig, ax, lonlat_to_merc) so callers plot directly in geographic coordinates:
        xs, ys = proj(lons, lats)
        ax.plot(xs, ys, ...)
    """
    apply_mcm_style(track)
    if ax is None:
        fig, ax = plt.subplots(figsize=(6.3, 4.2))
    else:
        fig = ax.figure

    ax.spines["top"].set_visible(True)
    ax.spines["right"].set_visible(True)
    for sp in ax.spines.values():
        sp.set_color("#3C4650")
        sp.set_linewidth(0.85)

    mosaic, extent, credit = _fetch_tile_mosaic(lon_bounds, lat_bounds, style=style, with_labels=with_labels, zoom=zoom)
    if mosaic is not None:
        if desaturate > 0 and style != "imagery":
            arr = np.asarray(mosaic, dtype=float)
            gray = arr.mean(axis=2, keepdims=True)
            arr = arr * (1.0 - desaturate) + gray * desaturate
            mosaic = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        ax.imshow(mosaic, extent=extent, origin="upper", interpolation="bilinear", zorder=0)
    elif local_geojson and os.path.exists(local_geojson):
        ax.set_facecolor("#EDF3F7")
        _draw_local_geojson(ax, local_geojson)
        credit = f"Coastlines: {os.path.basename(local_geojson)}"
    else:
        ax.set_facecolor("#EEF3F7")
        credit = "Geographic Graticule (Offline Mode)"

    xmin, ymin = lonlat_to_merc(lon_bounds[0], lat_bounds[0])
    xmax, ymax = lonlat_to_merc(lon_bounds[1], lat_bounds[1])
    ax.set_xlim(float(xmin), float(xmax))
    ax.set_ylim(float(ymin), float(ymax))
    ax.set_aspect("equal", adjustable="box")

    lon_ticks, lon_step = _nice_ticks(lon_bounds[0], lon_bounds[1], 4)
    lat_ticks, lat_step = _nice_ticks(lat_bounds[0], lat_bounds[1], 4)
    tx, _ = lonlat_to_merc(lon_ticks, np.full_like(lon_ticks, lat_bounds[0]))
    _, ty = lonlat_to_merc(np.full_like(lat_ticks, lon_bounds[0]), lat_ticks)
    ax.set_xticks(tx)
    ax.set_xticklabels([_fmt_deg(v, "E", "W", lon_step) for v in lon_ticks], fontsize=9.4)
    ax.set_yticks(ty)
    ax.set_yticklabels([_fmt_deg(v, "N", "S", lat_step) for v in lat_ticks], fontsize=9.4)
    ax.grid(True, linestyle="--", linewidth=0.5, alpha=0.28, color="#4A5560", zorder=2)

    if add_scale:
        if abs(lat_bounds[1] - lat_bounds[0]) > 45.0:
            # Single linear km scale bar is cartographically distorted across global Web Mercator extents
            ax.text(
                0.02, 0.02, "Web Mercator (scale varies with lat.)", transform=ax.transAxes,
                ha="left", va="bottom", fontsize=8.4, color="#4A5560",
                bbox=dict(facecolor="white", edgecolor="#CBD4DC", pad=1.0, alpha=0.86),
                zorder=12,
            )
        else:
            add_scale_bar(ax, lon_bounds, lat_bounds)
    if add_north:
        add_north_arrow(ax)
    if add_credit:
        ax.text(
            0.985, 0.02, credit, transform=ax.transAxes,
            ha="right", va="bottom", fontsize=9.0, color="#4A5560",
            bbox=dict(facecolor="white", edgecolor="none", pad=0.8, alpha=0.82),
            zorder=12,
        )
    return fig, ax, lonlat_to_merc


def plot_locator_and_detail_map(
    regional_lon: Tuple[float, float],
    regional_lat: Tuple[float, float],
    detail_lon: Tuple[float, float],
    detail_lat: Tuple[float, float],
    site_label: str,
    site_lonlat: Tuple[float, float],
    regional_style: str = "physical",
    detail_style: str = "street",
    track: str = "D",
    out_png: str = "fig_study_area_map.png",
) -> Tuple[str, str]:
    """O-prize 1x2 Regional Locator + Site Detail Cartographic Pair."""
    pal = apply_mcm_style(track)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.4, 3.15))

    _, _, proj1 = plot_geo_basemap(
        regional_lon, regional_lat, style=regional_style, with_labels=True,
        ax=ax1, track=track, desaturate=0.18, add_scale=True, add_north=True, add_credit=True,
    )
    bx0, by0 = proj1(detail_lon[0], detail_lat[0])
    bx1, by1 = proj1(detail_lon[1], detail_lat[1])
    rect = mpatches.Rectangle((bx0, by0), bx1 - bx0, by1 - by0, fill=False, edgecolor=pal["accent"], lw=1.8, zorder=6)
    ax1.add_patch(rect)
    sx, sy = proj1(site_lonlat[0], site_lonlat[1])
    ax1.scatter([sx], [sy], s=55, color=pal["accent"], edgecolor="white", lw=0.9, zorder=8)
    ax1.set_title(f"(a) Regional Context: {site_label}", fontsize=9.8, color=pal["primary"])

    _, _, proj2 = plot_geo_basemap(
        detail_lon, detail_lat, style=detail_style, with_labels=False,
        ax=ax2, track=track, desaturate=0.15, add_scale=True, add_north=False, add_credit=True,
    )
    sx2, sy2 = proj2(site_lonlat[0], site_lonlat[1])
    ax2.scatter([sx2], [sy2], s=70, marker="*", color=pal["accent"], edgecolor="#1C252C", lw=0.7, zorder=8)
    ax2.set_title(f"(b) Study Area Detail ({site_label})", fontsize=9.8, color=pal["primary"])

    fig.tight_layout(w_pad=1.6)
    return save_mcm_figure(fig, out_png)


# ---------------------------------------------------------------------------
# Open-License Context Photo Sourcing & Academic Framing
# ---------------------------------------------------------------------------
def fetch_inaturalist_photo(
    taxon_query: str,
    out_jpg: str,
    prefer_landscape: bool = True,
    timeout: int = 12,
) -> Optional[Dict[str, str]]:
    """Retrieve a verified CC-licensed landscape scientific organism photo from iNaturalist API.

    Searches matching taxa and their research-grade taxon_photos to select a crisp horizontal
    specimen image with full photographer & license attribution for IEEE References.
    """
    sess = requests.Session()
    sess.headers.update({"User-Agent": USER_AGENT})
    try:
        r = sess.get(
            "https://api.inaturalist.org/v1/taxa",
            params={"q": taxon_query, "rank": "species", "per_page": 5},
            timeout=timeout,
        )
        r.raise_for_status()
        results = r.json().get("results", [])
        if not results:
            r = sess.get("https://api.inaturalist.org/v1/taxa", params={"q": taxon_query, "per_page": 5}, timeout=timeout)
            results = r.json().get("results", [])
        # Collect candidate photos from top matching taxon (default + taxon_photos if fetched by id)
        candidates = []
        for item in results[:2]:
            tid = item.get("id")
            tname = item.get("name", taxon_query)
            cname = item.get("preferred_common_name", taxon_query)
            dp = item.get("default_photo") or {}
            if dp:
                candidates.append((tname, cname, dp))
            if tid:
                try:
                    rd = sess.get(f"https://api.inaturalist.org/v1/taxa/{tid}", timeout=timeout)
                    for tp in (rd.json().get("results") or [{}])[0].get("taxon_photos", [])[:8]:
                        ph = tp.get("photo") or {}
                        if ph:
                            candidates.append((tname, cname, ph))
                except Exception:
                    pass
            break  # stay focused on exact top species

        def _score(cand):
            _, _, ph = cand
            lic = (ph.get("license_code") or "").lower()
            if not lic or "all-rights" in lic:
                return -1.0
            dims = ph.get("original_dimensions") or {}
            w, h = float(dims.get("width", 0)), float(dims.get("height", 0))
            if w < 400 or h < 300:
                return 0.1
            ar = w / max(h, 1.0)
            ar_score = 2.0 if (prefer_landscape and 1.15 <= ar <= 1.85) else (1.0 if ar >= 1.0 else 0.2)
            return ar_score + min(w / 2000.0, 1.0)

        candidates.sort(key=_score, reverse=True)
        for tname, cname, ph in candidates:
            if _score((tname, cname, ph)) <= 0:
                continue
            img_url = ph.get("medium_url") or ph.get("url")
            if not img_url:
                continue
            large_url = img_url.replace("/medium.", "/large.").replace("/square.", "/large.")
            img_r = sess.get(large_url, timeout=timeout)
            if img_r.status_code != 200 or len(img_r.content) < 8000:
                img_r = sess.get(img_url, timeout=timeout)
            if img_r.status_code == 200 and len(img_r.content) >= 5000:
                os.makedirs(os.path.dirname(os.path.abspath(out_jpg)), exist_ok=True)
                with open(out_jpg, "wb") as f:
                    f.write(img_r.content)
                return {
                    "taxon_name": tname,
                    "common_name": cname,
                    "attribution": ph.get("attribution", "iNaturalist Contributor"),
                    "license_code": (ph.get("license_code") or "").upper(),
                    "source_url": large_url,
                    "local_path": out_jpg,
                }
    except Exception:
        return None
    return None


def frame_context_photo(
    img_paths: Sequence[str],
    out_png: str,
    panel_titles: Optional[Sequence[str]] = None,
    arrow_between: bool = False,
    callouts: Optional[List[Dict]] = None,
    track: str = "A",
    width_in: float = 6.2,
) -> Tuple[str, str]:
    """Frame 1 or 2 real-world context photographs with clean borders, titles, and optional callouts.

    Each callout dict supports: {panel: 0, text: '...', xy: (0.4, 0.5), xytext: (0.7, 0.8), color: '#1D3557'}
    where xy and xytext are normalized image fractions in [0, 1].
    """
    pal = apply_mcm_style(track)
    n = len(img_paths)
    assert n in (1, 2), "frame_context_photo supports 1 or 2 panels."
    imgs = [ImageOps.exif_transpose(Image.open(p)).convert("RGB") for p in img_paths]

    # Harmonize height when showing 2 photos side by side (clean crop, never stretch)
    if n == 2:
        target_ar = 1.45
        cropped = []
        for im in imgs:
            w, h = im.size
            cur_ar = w / max(h, 1)
            if cur_ar > target_ar:
                nw = int(h * target_ar)
                left = (w - nw) // 2
                im = im.crop((left, 0, left + nw, h))
            else:
                nh = int(w / target_ar)
                top = (h - nh) // 2
                im = im.crop((0, top, w, top + nh))
            cropped.append(im)
        imgs = cropped
        fig_h = (width_in / 2.05) / target_ar + (0.42 if panel_titles else 0.15)
        fig, axes = plt.subplots(1, 2, figsize=(width_in, fig_h))
        axes_list = list(axes)
    else:
        w, h = imgs[0].size
        fig_h = min(width_in * (h / max(w, 1)), 4.1) + (0.35 if panel_titles else 0.12)
        fig, ax0 = plt.subplots(figsize=(width_in, fig_h))
        axes_list = [ax0]

    for idx, (ax, im) in enumerate(zip(axes_list, imgs)):
        ax.imshow(im)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(True)
            sp.set_color("#3C4650")
            sp.set_linewidth(0.95)
        if panel_titles and idx < len(panel_titles):
            ax.set_title(panel_titles[idx], fontsize=9.6, fontweight="bold", color=pal["primary"], pad=6)

    if callouts:
        for c in callouts:
            pi = c.get("panel", 0)
            ax = axes_list[pi]
            col = c.get("color", pal["primary"])
            ax.annotate(
                c["text"],
                xy=c["xy"],
                xytext=c["xytext"],
                xycoords="axes fraction",
                textcoords="axes fraction",
                fontsize=8.0,
                fontweight="bold",
                color=col,
                bbox=dict(boxstyle="round,pad=0.28", fc="white", ec=col, lw=0.9, alpha=0.94),
                arrowprops=dict(arrowstyle="->", color=col, lw=1.3, shrinkA=3, shrinkB=4),
                zorder=10,
            )

    if n == 2 and arrow_between:
        fig.subplots_adjust(wspace=0.18)
        fig.text(0.5, 0.48, "→", ha="center", va="center", fontsize=22, fontweight="bold", color=pal["primary"])
    else:
        fig.tight_layout(w_pad=1.2)

    return save_mcm_figure(fig, out_png, dpi=300)
