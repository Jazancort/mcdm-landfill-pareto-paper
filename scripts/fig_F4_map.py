# -*- coding: utf-8 -*-
"""fig_F4_map.py -- Publication-grade topographic cartography for Fogo Island (Fig. 2).

Uses local repository layers (reproduces 100% offline):
  - data/geo/fogo_dem.npz                (ASTER GDEM v3 crop shaded relief)
  - data/geo/fogo_boundary.geojson       (coastline)
  - data/geo/fogo_protected_area.geojson (Parque Natural do Fogo, 84 excluded sites)
  - data/idecv_ilhas.geojson             (Cabo Verde archipelago inset locator)
  - scripts/results/mcdm_rankings.csv    (389 admissible candidate sites)
"""
import csv
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fig_utils import COL2, savefig, set_rcparams

import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from matplotlib.colors import LightSource
from matplotlib.lines import Line2D
from matplotlib.patches import PathPatch
from matplotlib.patches import Polygon as MplPolygon
from matplotlib.path import Path as MplPath
from pyproj import Transformer

set_rcparams()

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEM_NPZ = ROOT / "data" / "geo" / "fogo_dem.npz"
BOUNDARY_GEO = ROOT / "data" / "geo" / "fogo_boundary.geojson"
PROTECTED_GEO = ROOT / "data" / "geo" / "fogo_protected_area.geojson"
ISLANDS_GEO = ROOT / "data" / "idecv_ilhas.geojson"
RANKINGS_CSV = HERE / "results" / "mcdm_rankings.csv"

C_SITE = "#475569"
C_PORT = "#0072B2"
C_PARK_FILL = "#2E7D32"
C_PARK_EDGE = "#1B5E20"
C_COAST = "#1E293B"
C_OCEAN = "#F4F7FA"


def load_geojson_rings(path: Path) -> list[list[tuple[float, float]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rings = []
    for feat in data["features"]:
        geom = feat["geometry"]
        gtype = geom["type"]
        if gtype == "Polygon":
            rings.append([(pt[0], pt[1]) for pt in geom["coordinates"][0]])
        elif gtype == "MultiPolygon":
            for poly in geom["coordinates"]:
                rings.append([(pt[0], pt[1]) for pt in poly[0]])
    return rings


def _rings_to_clip_path(rings: list[list[tuple[float, float]]]) -> MplPath:
    verts = []
    codes = []
    for ring in rings:
        n = len(ring)
        if n < 3:
            continue
        verts.extend(ring)
        verts.append(ring[0])
        codes.append(MplPath.MOVETO)
        codes.extend([MplPath.LINETO] * (n - 1))
        codes.append(MplPath.CLOSEPOLY)
    return MplPath(np.asarray(verts, dtype=float), codes)


# ── Load site data ───────────────────────────────────────────────────────────
sites = []
with open(RANKINGS_CSV, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        sites.append({
            "idx": int(r[""]),
            "lat": float(r["latitude (degrees)"]),
            "lon": float(r["longitude (degrees)"]),
        })

lats = [s["lat"] for s in sites]
lons = [s["lon"] for s in sites]
bcs_target = {"184", "430", "460"}
bcs = [s for s in sites if str(s["idx"]) in bcs_target]
bcs_lat = [s["lat"] for s in bcs]
bcs_lon = [s["lon"] for s in bcs]

D_MIN_KM = 10.0
lat_center = sum(lats) / len(lats)
lon_scale = math.cos(math.radians(lat_center))

coast_rings = load_geojson_rings(BOUNDARY_GEO)
prot_rings = load_geojson_rings(PROTECTED_GEO)

# ── Figure layout (Elsevier COL2 = 7.48 in) ──────────────────────────────────
FIG_W = COL2
FIG_H = COL2 * 0.78

fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
ax.set_facecolor(C_OCEAN)

# 1. Subtle hypsometric DEM hillshade clipped cleanly to island coastline
dem_data = np.load(DEM_NPZ)
dem = dem_data["dem"].astype(np.float64)
dem_lons = dem_data["lons"]
dem_lats = dem_data["lats"]
dem_masked = np.where(np.isnan(dem), 0.0, np.clip(dem, 0.0, None))

hypso_cmap = mcolors.LinearSegmentedColormap.from_list(
    "fogo_terrain",
    [
        (0.00, "#ECE8DD"),
        (0.18, "#E4DEC9"),
        (0.45, "#D6CCB6"),
        (0.75, "#C7BEB0"),
        (1.00, "#EFECE8"),
    ],
)
ls = LightSource(azdeg=315, altdeg=40)
rgb_hill = ls.shade(
    dem_masked,
    cmap=hypso_cmap,
    blend_mode="soft",
    vert_exag=2.0,
    vmin=0.0,
    vmax=2800.0,
)

# Subtle base land fill + clipped hillshade + elevation contours
for ring in coast_rings:
    ax.add_patch(
        MplPolygon(ring, closed=True, facecolor="#ECE8DD", edgecolor="none", zorder=1)
    )

clip_patch = PathPatch(_rings_to_clip_path(coast_rings), transform=ax.transData)
extent_dem = [float(dem_lons[0]), float(dem_lons[-1]), float(dem_lats[-1]), float(dem_lats[0])]
im = ax.imshow(
    rgb_hill,
    extent=extent_dem,
    origin="upper",
    interpolation="bilinear",
    aspect="auto",
    zorder=2,
)
im.set_clip_path(clip_patch)

cs = ax.contour(
    dem_lons,
    dem_lats,
    np.flipud(np.flipud(dem_masked)),
    levels=[400, 800, 1200, 1600, 2000, 2400],
    colors="#64748B",
    linewidths=0.45,
    alpha=0.35,
    zorder=2.5,
)
for coll in cs.collections if hasattr(cs, "collections") else [cs]:
    coll.set_clip_path(clip_patch)

# Island coastline edge
for ring in coast_rings:
    ax.add_patch(
        MplPolygon(ring, closed=True, facecolor="none", edgecolor=C_COAST, linewidth=1.15, zorder=3)
    )

# 2. Protected area polygon (Parque Natural do Fogo — soft fill, no harsh hatch)
for ring in prot_rings:
    ax.add_patch(
        MplPolygon(
            ring,
            closed=True,
            facecolor=C_PARK_FILL,
            edgecolor="none",
            alpha=0.16,
            zorder=3.2,
        )
    )
    ax.add_patch(
        MplPolygon(
            ring,
            closed=True,
            facecolor="none",
            edgecolor=C_PARK_EDGE,
            linestyle="--",
            linewidth=1.1,
            alpha=0.85,
            zorder=3.4,
        )
    )

# 3. Admissible candidate grid (n = 389) — discrete fine slate dots
ax.scatter(lons, lats, s=4.8, color=C_SITE, alpha=0.48, linewidths=0, zorder=4)

# 4. Exact 10 km separation circles (EPSG:32626 -> WGS 84), wholly within viewport
_to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32626", always_xy=True)
_to_wgs = Transformer.from_crs("EPSG:32626", "EPSG:4326", always_xy=True)
_theta = [2.0 * math.pi * k / 160.0 for k in range(160)]
for lat_c, lon_c in zip(bcs_lat, bcs_lon):
    cx, cy = _to_utm.transform(lon_c, lat_c)
    xs_u = [cx + (D_MIN_KM * 1000.0) * math.cos(t) for t in _theta]
    ys_u = [cy + (D_MIN_KM * 1000.0) * math.sin(t) for t in _theta]
    lons_c, lats_c = _to_wgs.transform(xs_u, ys_u)
    ax.add_patch(
        MplPolygon(
            list(zip(lons_c, lats_c)),
            closed=True,
            fill=False,
            edgecolor=C_PORT,
            linestyle="--",
            linewidth=1.05,
            alpha=0.62,
            zorder=4.5,
        )
    )

# 5. Best-compromise portfolio {184, 430, 460} with crisp white halo
ax.scatter(
    bcs_lon,
    bcs_lat,
    s=125,
    color=C_PORT,
    marker="D",
    zorder=6,
    linewidths=1.2,
    edgecolors="white",
)

halo = [pe.withStroke(linewidth=2.8, foreground="white", alpha=0.92)]
label_cfg = {
    "184": {"dx": -0.022, "dy": -0.012, "ha": "right"},
    "430": {"dx": 0.018, "dy": -0.014, "ha": "left"},
    "460": {"dx": 0.018, "dy": 0.010, "ha": "left"},
}
for s in bcs:
    cfg = label_cfg[str(s["idx"])]
    ax.text(
        s["lon"] + cfg["dx"],
        s["lat"] + cfg["dy"],
        f"#{s['idx']}",
        fontsize=10.5,
        color=C_PORT,
        fontweight="bold",
        ha=cfg["ha"],
        va="center",
        zorder=7,
        path_effects=halo,
    )

# 6. Main settlements
settlements = {
    "São Filipe": (14.897, -24.496, "right", "center", -0.010, 0.000, False),
    "Mosteiros": (15.039, -24.335, "left", "bottom", 0.008, 0.006, False),
    "Sta. Catarina": (14.881, -24.284, "left", "center", 0.078, -0.004, True),
}
for name, (lat_s, lon_s, ha_s, va_s, dx_t, dy_t, use_leader) in settlements.items():
    ax.plot(lon_s, lat_s, "s", color="#111827", ms=5.0, zorder=7, markeredgewidth=0.6, markeredgecolor="white")
    if use_leader:
        ax.annotate(
            name,
            xy=(lon_s, lat_s),
            xytext=(lon_s + dx_t, lat_s + dy_t),
            fontsize=8.8,
            color="#111827",
            ha=ha_s,
            va=va_s,
            style="italic",
            zorder=8,
            path_effects=halo,
            arrowprops=dict(arrowstyle="-", color="#475569", lw=0.75, shrinkA=1, shrinkB=3),
        )
    else:
        ax.text(
            lon_s + dx_t,
            lat_s + dy_t,
            name,
            fontsize=8.8,
            color="#111827",
            ha=ha_s,
            va=va_s,
            style="italic",
            zorder=8,
            path_effects=halo,
        )

# 7. Extent, aspect & graticule (generous margin so 10 km circles and labels never clip)
x_min = -24.64
x_max = -24.10
y_min = 14.70
y_max = 15.13
ax.set_aspect(1.0 / lon_scale)
ax.set_xlim(x_min, x_max)
ax.set_ylim(y_min, y_max)

ax.set_xticks([-24.6, -24.5, -24.4, -24.3, -24.2])
ax.set_yticks([14.7, 14.8, 14.9, 15.0, 15.1])
ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{abs(x):.1f}°W"))
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f"{y:.1f}°N"))
ax.tick_params(axis="both", labelsize=9, length=4, color="#475569", labelcolor="#1E293B")
ax.grid(True, linestyle=":", linewidth=0.55, color="#CBD5E1", alpha=0.85, zorder=0.5)

for spine_name in ("top", "right", "left", "bottom"):
    ax.spines[spine_name].set_visible(True)
    ax.spines[spine_name].set_linewidth(0.85)
    ax.spines[spine_name].set_color("#475569")

ax.set_xlabel("Longitude (WGS 84 / EPSG:4326)", fontsize=10, fontweight="bold", labelpad=5)
ax.set_ylabel("Latitude (WGS 84 / EPSG:4326)", fontsize=10, fontweight="bold", labelpad=5)

# 8. Cabo Verde Archipelago inset locator map (top-left ocean)
ax_ins = ax.inset_axes([0.022, 0.675, 0.255, 0.295])
ax_ins.set_facecolor("#FFFFFF")
islands_data = json.loads(ISLANDS_GEO.read_text(encoding="utf-8"))
for feat in islands_data["features"]:
    name_il = str(feat.get("properties", {}).get("nom_ilha", "")).upper()
    geom = feat["geometry"]
    polys = [geom["coordinates"][0]] if geom["type"] == "Polygon" else [p[0] for p in geom["coordinates"]]
    if name_il == "FOGO":
        fc, ec, lw = C_PORT, C_PORT, 0.7
    elif name_il == "SANTIAGO":
        fc, ec, lw = "#94A3B8", "#475569", 0.55
    else:
        fc, ec, lw = "#E2E8F0", "#94A3B8", 0.4
    for ring in polys:
        ax_ins.add_patch(MplPolygon(ring, closed=True, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=2))

ax_ins.set_xlim(-25.65, -22.45)
ax_ins.set_ylim(14.55, 17.55)
ax_ins.set_aspect(1.0 / math.cos(math.radians(16.0)))
ax_ins.set_xticks([])
ax_ins.set_yticks([])
for sp in ax_ins.spines.values():
    sp.set_edgecolor("#475569")
    sp.set_linewidth(0.75)

ax_ins.text(-25.52, 17.42, "Cabo Verde", fontsize=7.5, fontweight="bold", color="#1E293B", va="top")
ax_ins.text(-24.42, 15.16, "Fogo", fontsize=7.0, fontweight="bold", color=C_PORT, ha="center")
ax_ins.text(-23.58, 14.70, "Santiago", fontsize=6.5, color="#475569", ha="center", va="center")

# 9. North arrow (top-right inside frame)
ax.annotate(
    "",
    xy=(0.955, 0.945),
    xytext=(0.955, 0.865),
    xycoords="axes fraction",
    arrowprops=dict(arrowstyle="-|>", color="#1E293B", lw=1.6),
)
ax.text(
    0.955,
    0.953,
    "N",
    transform=ax.transAxes,
    ha="center",
    va="bottom",
    fontsize=10.5,
    fontweight="bold",
    color="#1E293B",
)

# 10. Alternating cartographic 5 km scale bar (bottom-left ocean)
x_sb_left = x_min + 0.025
y_sb = y_min + 0.032
_sb_cx, _sb_cy = _to_utm.transform(x_sb_left, y_sb)
x_sb_mid, _ = _to_wgs.transform(_sb_cx + 2500.0, _sb_cy)
x_sb_right, _ = _to_wgs.transform(_sb_cx + 5000.0, _sb_cy)
bar_h = 0.005
ax.add_patch(mpatches.Rectangle((x_sb_left, y_sb), x_sb_mid - x_sb_left, bar_h, fc="#1E293B", ec="#1E293B", lw=0.7, zorder=8))
ax.add_patch(mpatches.Rectangle((x_sb_mid, y_sb), x_sb_right - x_sb_mid, bar_h, fc="#FFFFFF", ec="#1E293B", lw=0.7, zorder=8))
ax.text(x_sb_left, y_sb + bar_h + 0.005, "0", ha="center", va="bottom", fontsize=7.8, color="#1E293B", zorder=8)
ax.text(x_sb_mid, y_sb + bar_h + 0.005, "2.5", ha="center", va="bottom", fontsize=7.8, color="#1E293B", zorder=8)
ax.text(x_sb_right, y_sb + bar_h + 0.005, "5 km", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#1E293B", zorder=8)
ax.text(x_sb_left, y_sb - 0.008, "Relief: ASTER GDEM v3 | CRS: EPSG:4326", ha="left", va="top", fontsize=7.3, color="#475569", zorder=8)

# 11. Centered horizontal legend below axis (Intervention Window style)
legend_elements = [
    mpatches.Patch(facecolor="#D6CCB6", edgecolor=C_COAST, lw=1.0, label="Fogo relief (coastline & contours)"),
    mpatches.Patch(facecolor=C_PARK_FILL, edgecolor=C_PARK_EDGE, ls="--", lw=1.0, alpha=0.55, label="Protected area (84 excluded sites)"),
    Line2D([0], [0], marker="o", color="w", markerfacecolor=C_SITE, alpha=0.65, markersize=5.0, label="Admissible grid ($n = 389$)"),
    Line2D([0], [0], marker="D", color="w", markerfacecolor=C_PORT, markersize=7.8, label=r"Best-compromise $\{184,\,430,\,460\}$"),
    Line2D([0], [0], linestyle="--", color=C_PORT, lw=1.1, label=fr"Separation radius ($d_{{\min}} = {D_MIN_KM:.0f}$ km)"),
    Line2D([0], [0], marker="s", color="w", markerfacecolor="#111827", markersize=5.5, label="Main settlements"),
]
ax.legend(
    handles=legend_elements,
    loc="upper center",
    bbox_to_anchor=(0.5, -0.14),
    ncol=3,
    fontsize=8.6,
    frameon=False,
    columnspacing=1.2,
    handletextpad=0.5,
)

plt.tight_layout(pad=0.35)
savefig(fig, "fig_F4_map")
