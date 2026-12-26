# Global Visual Asset Sourcing, Context Photos, and Georeferenced Cartography

Visual page-by-page inspection of multi-year O-prize papers confirms that roughly **15%–20% of figures are sourced real-world media or authentic geographic maps** rather than synthetic drawings: real photographs of physical artifacts/species, annotated real infrastructure photos, platform/prompt exemplar graphics, and georeferenced GIS/basin/street maps.

## 1. Four-Media Acquisition Decision Matrix & Default Ban on AI Image Generation

Never draw crude geometric polygons for real coastlines, sketch amateur clipart for large physical scenes, or **call diffusion/AI image generators (such as `image-generator`) to fabricate real photographs, maps, or schematic parts** (and never pass prior AI renders as real photography). Rely strictly on authentic controllable sources: contest media, verified CC0/CC-BY real photographs, authentic GIS basemaps, clean open-source SVGs, continuous vector primitives, and normal-canvas Python/Matplotlib plots.

**Scale-to-Medium Match & Pixel-Exact ROI Cropping**: Keep hand-drawn engineering vector symbols at crisp `35–85 px` scale; populate large realistic hero panels (`>= 160 px`) with genuine real photographs or authentic simulation/cartographic renders, and build every zoom or ROI inset strictly by cropping exact source pixels rather than redrawing cartoon approximations.

| Visual Need | Acquisition Mode | Typical Placement | Required Tooling & Attribution |
| :--- | :--- | :--- | :--- |
| **Tangible physical object, biological specimen, infrastructure site, or platform UI** | **Source & Frame** (contest brief media or open-license photo; optionally annotated with clean vector callouts) | `1.1 Background` (`0.42–0.65\textwidth`) or `Data Setup` (photo-to-model comparison pair) | Retrieve via contest brief, `fetch_inaturalist_photo()`, Wikimedia Commons, NASA, NOAA, or USGS; frame via `frame_context_photo()`; **cite exact source `[k]` in caption & `verified_refs.json`**. |
| **Study-area locator, ocean basin, river watershed, urban road network, or multi-site transfer map** | **Hybrid Real Cartography** (authentic Esri/GIS basemap + georeferenced Matplotlib overlay) | `1.1 Background` (locator + detail pair), `Data/Network Setup`, `Core Spatial Results`, `Generalization` | Render via `plot_geo_basemap()`, `plot_locator_and_detail_map()`, `add_scale_bar()`, `add_north_arrow()`; register in `figure_manifest.json` with basemap citation. |
| **Bespoke modeling workflow, causal feedback loop, neural/system architecture, or force balance** | **Generate Pure-2D Vector SVG** | `1.4 Our Work` (mandatory) & `Core Models` | Build via `mcm_svg_kit.py`, export via `export_diagram_bundle()`, audit via `render_and_audit_figure.py`. |
| **Computed distributions, fits, Pareto frontiers, forecasts+CI, heatmaps, sensitivity** | **Generate 600-DPI Matplotlib** | `Data/EDA`, `Core Results`, `Validation`, `Sensitivity` | Build via `mcm_mpl_kit.py` (`save_mcm_figure()` auto-exports editable `.svg` + `.pptx`). |

## 2. Sourcing Real Photographs & Exemplars (Selection & Framing Rules)

1. **Directed Visual Selection (What to Show)**: Pick the exact framing, scale, or anatomy that directly supports downstream modeling (e.g., worn step cross-section showing tread concavity, dam sluice gates illustrating baffle geometry, species morphology, or game UI grid illustrating scoring rules).
2. **Approved Sources & Quality Floor**: Use only contest-provided images or verified open-license repositories (CC0, CC-BY, Public Domain: iNaturalist API, Wikimedia Commons, NASA, NOAA, USGS, official agency portals). Require native width `>= 600 px`, zero watermarks, preserved aspect ratio (crop cleanly rather than stretching), and consistent lighting/tone when pairing two photos side by side.
3. **Academic Framing & Mandatory Provenance (`Tier 1`)**: Frame via `frame_context_photo()` with crisp `0.9 pt` charcoal borders and optional matched-palette vector callouts (or `arrow_between=True` for real-photo-to-model pairs). Every external photo or prompt graphic must carry a `[k]` citation in its caption, an entry in `verified_refs.json`, and a `figure_manifest.json` record (`source_type`: `"real_photo"` or `"prompt_original"`).

## 3. Georeferenced Cartography & GIS Overlay Standards (`mcm_media_and_map_kit.py`)

Whenever a problem operates in real geographic space (cities, harbors, rivers, lakes, oceans, coastlines, nations, or cross-region generalization sites), plot all spatial layers on real georeferenced coordinates:

| Spatial Domain | Recommended Basemap (`style=`) | Typical Analytical Overlays |
| :--- | :--- | :--- |
| **Urban transit, highways, tourism ports, race routes** | `"light_gray"` or `"street"` | Weighted directed edges, hub stars, bottleneck pins, regional locator inset |
| **Ocean warming, fisheries, marine search & rescue, coasts** | `"ocean"` (Bathymetry) or `"light_gray"` | Semi-transparent `contourf` fields (`alpha=0.55–0.68`) masked to water, migration/drift tracks, geodesic port radius circles |
| **Watersheds, river basins, reservoirs, mountains, parks** | `"physical"` (Relief) or `"light_gray"` | River courses, dam/reservoir markers, basin divides, transfer-site comparisons |
| **Infrastructure damage or local coastal site inspection** | `"imagery"` (Satellite view, high zoom) | Crisp vector pins and leader callouts marking target bridges, dams, or shoreline segments |

### Mandatory Cartographic Elements (`Tier 1`)
- Project all overlays through `lonlat_to_merc()` returned by `plot_geo_basemap()`, with non-duplicated `°N/°S/°E/°W` ticks (`>= 9.4 pt`), subtle dashed graticules, a latitude-calibrated geodesic **scale bar** (`add_scale_bar()`), a clean **north arrow** (`add_north_arrow()`), and explicit basemap attribution (`Basemap: Esri ...`, `>= 9.0 pt` so printed `.svg` text stays `>= 7.0 pt`) cited in References.
- Verify geographic and physical accuracy before saving: check route polylines with `geodesic_polyline_km()` against stated route length (or label schematic corridors transparently), draw meteorological wind arrows strictly in the true downwind direction (`wind_from_deg + 180°`) via `draw_wind_arrow()`, keep callout pins off basemap city labels, and mask marine contours cleanly from terrestrial interiors.
- Export editable `.svg` + native-text `.pptx` alongside the 600-DPI PNG (`save_mcm_figure()` handles this automatically) and log `source_type: "real_map"` in `figure_manifest.json`.
