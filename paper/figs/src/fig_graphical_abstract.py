# -*- coding: utf-8 -*-
"""fig_graphical_abstract.py — Graphical abstract for Omega submission.

Three-panel summary figure:
  Left  : 2×2×2 factorial design schematic
  Centre: Q₂ bar chart for the 8 canonical cells (SAW/TOPSIS × min-max/vector × greedy/optimal)
  Right : Key finding callout (normalisation effect)

Output: paper/figs/final/fig_graphical_abstract.png  (300 dpi, ≥531 px wide)
        paper/figs/final/fig_graphical_abstract.pdf
"""
import sys, os, csv
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "..", "scripts"))
from fig_utils import set_rcparams, COL2, C_TREATMENT, C_BASELINE, C_GREEN
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

set_rcparams()

# ── Load Q₂ data (8 canonical cells: SAW+TOPSIS × minmax+vector × greedy+optimal) ──
here  = os.path.dirname(os.path.abspath(__file__))
_data = os.path.join(here, "..", "..", "..", "scripts", "results")

cells = {}
with open(os.path.join(_data, "mc_18cells_summary.csv"), newline="") as f:
    for r in csv.DictReader(f):
        if r["agg"] in ("saw", "topsis") and r["norm"] in ("minmax", "vector"):
            key = (r["agg"], r["norm"], r["mont"])
            cells[key] = float(r["pct_Q2Ap"])

# 8 cells in display order
CELLS = [
    ("saw",    "minmax", "greedy"),
    ("saw",    "minmax", "optimal"),
    ("saw",    "vector", "greedy"),
    ("saw",    "vector", "optimal"),
    ("topsis", "minmax", "greedy"),
    ("topsis", "minmax", "optimal"),
    ("topsis", "vector", "greedy"),
    ("topsis", "vector", "optimal"),
]
LABELS = [
    "SAW\nmm·Grd", "SAW\nmm·Opt",
    "SAW\nvec·Grd", "SAW\nvec·Opt",
    "TOP\nmm·Grd", "TOP\nmm·Opt",
    "TOP\nvec·Grd", "TOP\nvec·Opt",
]
Q2 = [cells[c] for c in CELLS]

# Colours: min-max = C_TREATMENT (blue), vector = C_BASELINE (red)
BAR_COLORS = [
    C_TREATMENT, C_TREATMENT, C_BASELINE, C_BASELINE,
    C_TREATMENT, C_TREATMENT, C_BASELINE, C_BASELINE,
]
# Hatch: greedy = no hatch, optimal = diagonal
HATCHES = ["", "//", "", "//", "", "//", "", "//"]

# ── Figure layout ────────────────────────────────────────────────────────────
fig = plt.figure(figsize=(COL2, 3.5))
gs  = fig.add_gridspec(1, 3, width_ratios=[1.1, 2.0, 0.9],
                        left=0.04, right=0.97, bottom=0.18, top=0.88,
                        wspace=0.35)

# ─────────────────────────────────────────────────────────────────────────────
# Panel A — Factorial design schematic
# ─────────────────────────────────────────────────────────────────────────────
ax_a = fig.add_subplot(gs[0])
ax_a.set_xlim(0, 1); ax_a.set_ylim(0, 1)
ax_a.axis("off")

ax_a.text(0.5, 0.97, "Factorial Design", ha="center", va="top",
          fontsize=10, fontweight="bold")

factors = [
    ("Aggregation",    ["SAW", "TOPSIS"],          0.80),
    ("Normalisation",  ["Min–max", "Vector"],       0.55),
    ("Assembly",       ["Greedy", "Optimal"],       0.30),
]
for fname, levels, y in factors:
    ax_a.text(0.5, y + 0.07, fname, ha="center", va="center",
              fontsize=8.5, color="#444444", style="italic")
    for i, lv in enumerate(levels):
        xpos = 0.22 + i * 0.56
        box = FancyBboxPatch((xpos - 0.20, y - 0.06), 0.40, 0.12,
                             boxstyle="round,pad=0.02",
                             facecolor="#EAF4FB", edgecolor="#2980B9", lw=0.8)
        ax_a.add_patch(box)
        ax_a.text(xpos, y, lv, ha="center", va="center", fontsize=8)

ax_a.text(0.5, 0.10, "8 cells × B=10 000 draws", ha="center", va="center",
          fontsize=7.5, color="#666666")
ax_a.text(0.5, 0.03, "seed = 42", ha="center", va="center",
          fontsize=7, color="#999999")

# ─────────────────────────────────────────────────────────────────────────────
# Panel B — Q₂ bar chart
# ─────────────────────────────────────────────────────────────────────────────
ax_b = fig.add_subplot(gs[1])

x = np.arange(8)
bars = ax_b.bar(x, Q2, color=BAR_COLORS, width=0.65, zorder=3)
for bar, hatch in zip(bars, HATCHES):
    bar.set_hatch(hatch)
    bar.set_edgecolor("white")
    bar.set_linewidth(0.5)

# Value labels
for xi, q in zip(x, Q2):
    ax_b.text(xi, q + 1.5, f"{q:.0f}", ha="center", va="bottom",
              fontsize=7.5, color="#333333")

ax_b.set_xticks(x)
ax_b.set_xticklabels(LABELS, fontsize=7.5)
ax_b.set_ylim(0, 115)
ax_b.set_ylabel(r"$Q_2[\mathcal{A}']$ (%)", fontsize=9, fontweight="bold")
ax_b.set_title("Pareto Efficiency by Cell", fontsize=9.5, fontweight="bold", pad=4)
ax_b.axhline(100, color="#999999", lw=0.8, ls="--", zorder=2)
ax_b.set_axisbelow(True)
ax_b.yaxis.grid(True, lw=0.5, color="#dddddd", zorder=0)

# Legend
leg_handles = [
    mpatches.Patch(facecolor=C_TREATMENT, label="Min–max"),
    mpatches.Patch(facecolor=C_BASELINE,  label="Vector"),
    mpatches.Patch(facecolor="#cccccc", hatch="//", edgecolor="white", label="Optimal"),
    mpatches.Patch(facecolor="#cccccc", hatch="",   edgecolor="white", label="Greedy"),
]
ax_b.legend(handles=leg_handles, loc="upper center",
            bbox_to_anchor=(0.5, -0.22), ncol=4, fontsize=7.5, frameon=False)

# ─────────────────────────────────────────────────────────────────────────────
# Panel C — Key finding callout
# ─────────────────────────────────────────────────────────────────────────────
ax_c = fig.add_subplot(gs[2])
ax_c.set_xlim(0, 1); ax_c.set_ylim(0, 1)
ax_c.axis("off")

ax_c.text(0.5, 0.97, "Key Finding", ha="center", va="top",
          fontsize=10, fontweight="bold")

# Main effect box
box_main = FancyBboxPatch((0.05, 0.62), 0.90, 0.28,
                          boxstyle="round,pad=0.03",
                          facecolor="#EAF4FB", edgecolor=C_TREATMENT, lw=1.2)
ax_c.add_patch(box_main)
ax_c.text(0.50, 0.82, "+25.4 pp", ha="center", va="center",
          fontsize=16, fontweight="bold", color=C_TREATMENT)
ax_c.text(0.50, 0.70, "min-max vs vector\n(greedy assembly)",
          ha="center", va="center", fontsize=7.5, color="#333333")

# Proposition 1 box
box_p1 = FancyBboxPatch((0.05, 0.36), 0.90, 0.20,
                         boxstyle="round,pad=0.03",
                         facecolor="#E9F7EF", edgecolor=C_GREEN, lw=1.0)
ax_c.add_patch(box_p1)
ax_c.text(0.50, 0.46, "SAW/min-max/optimal\n" + r"$\rightarrow Q_2 = 100\%$ (Prop. 1)",
          ha="center", va="center", fontsize=7.5, color="#1a5e35")

# Mechanism note
ax_c.text(0.50, 0.24, "Mechanism:", ha="center", va="center",
          fontsize=8, fontweight="bold", color="#444444")
ax_c.text(0.50, 0.15,
          r"$w_j^{\rm eff} \propto w_j A_j$",
          ha="center", va="center", fontsize=9, color="#333333")
ax_c.text(0.50, 0.06, "amplitude distortion", ha="center", va="center",
          fontsize=7.5, color="#666666")

# ── Save ─────────────────────────────────────────────────────────────────────
fig_dir = os.path.join(here, "..", "final")
os.makedirs(fig_dir, exist_ok=True)
for ext in ("pdf", "png"):
    out = os.path.join(fig_dir, f"fig_graphical_abstract.{ext}")
    fig.savefig(out, bbox_inches="tight", dpi=300, facecolor="white")
    print(f"  saved {out}")
plt.close(fig)
