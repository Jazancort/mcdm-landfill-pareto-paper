# -*- coding: utf-8 -*-
"""fig_graphical_abstract.py — Graphical abstract for Omega (Elsevier) submission.

Three-panel summary figure sourced directly from authoritative E7/factorial data
at kappa=200 (500 Dirichlet draws on Fogo Island, space A').

Output: paper/figs/final/fig_graphical_abstract.{png,pdf} (300 dpi, >= 1328x531 px)
        figures/fig_graphical_abstract.{png,pdf}
"""
import csv
import os
import sys

import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(
    0,
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"),
)
from fig_utils import C_BASELINE, C_GREEN, C_TREATMENT, set_rcparams

set_rcparams()

# ── Load authoritative kappa=200 factorial data from results/e7/e7_raw.csv ──
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.abspath(os.path.join(here, "..", "..", ".."))
e7_path = os.path.join(root, "results", "e7", "e7_raw.csv")

sums: dict[tuple[str, str, str], int] = {}
counts: dict[tuple[str, str, str], int] = {}
with open(e7_path, newline="", encoding="utf-8") as fh:
    for row in csv.DictReader(fh):
        if row["alpha"] != "200":
            continue
        key = (row["agg"], row["norm"], row["mont"])
        sums[key] = sums.get(key, 0) + int(row["nd_Q2Ap"])
        counts[key] = counts.get(key, 0) + 1

CELLS = [
    ("saw", "minmax", "greedy"),
    ("saw", "minmax", "optimal"),
    ("saw", "vector", "greedy"),
    ("saw", "vector", "optimal"),
    ("topsis", "minmax", "greedy"),
    ("topsis", "minmax", "optimal"),
    ("topsis", "vector", "greedy"),
    ("topsis", "vector", "optimal"),
]
LABELS = [
    "SAW\nmm\nGrd",
    "SAW\nmm\nOpt",
    "SAW\nvec\nGrd",
    "SAW\nvec\nOpt",
    "TOP\nmm\nGrd",
    "TOP\nmm\nOpt",
    "TOP\nvec\nGrd",
    "TOP\nvec\nOpt",
]
Q2 = [100.0 * sums[c] / counts[c] for c in CELLS]
n_draws = counts[CELLS[0]]
greedy_norm_pp = 0.5 * ((Q2[0] + Q2[4]) - (Q2[2] + Q2[6]))

BAR_COLORS = [
    C_TREATMENT,
    C_TREATMENT,
    C_BASELINE,
    C_BASELINE,
    C_TREATMENT,
    C_TREATMENT,
    C_BASELINE,
    C_BASELINE,
]
HATCHES = ["", "//", "", "//", "", "//", "", "//"]

# ── Figure layout (>= 1328x531 px at 300 dpi -> 7.6 x 3.6 in = 2280x1080 px) ─
fig = plt.figure(figsize=(7.8, 3.7))
gs = fig.add_gridspec(
    1,
    3,
    width_ratios=[1.12, 2.25, 1.08],
    left=0.02,
    right=0.98,
    bottom=0.27,
    top=0.89,
    wspace=0.42,
)

# ── Panel A: 2x2x2 Factorial design schematic ────────────────────────────────
ax_a = fig.add_subplot(gs[0])
ax_a.set_xlim(0, 1)
ax_a.set_ylim(0, 1)
ax_a.axis("off")

ax_a.text(0.5, 0.99, "Factorial Design", ha="center", va="top", fontsize=9.5, fontweight="bold")

factors = [
    ("Aggregation", ["SAW", "TOPSIS"], 0.77),
    ("Normalisation", ["Min\u2013max", "Vector"], 0.50),
    ("Assembly", ["Greedy", "Optimal"], 0.23),
]
for fname, levels, y in factors:
    ax_a.text(0.5, y + 0.105, fname, ha="center", va="bottom", fontsize=8, color="#444444", style="italic")
    for i, lv in enumerate(levels):
        xpos = 0.24 + i * 0.52
        box = FancyBboxPatch(
            (xpos - 0.21, y - 0.065),
            0.42,
            0.13,
            boxstyle="round,pad=0.015",
            facecolor="#FFFFFF",
            edgecolor=C_TREATMENT,
            lw=1.2,
        )
        ax_a.add_patch(box)
        ax_a.text(xpos, y, lv, ha="center", va="center", fontsize=8, color="#111827", fontweight="bold")

ax_a.text(
    0.5,
    0.04,
    f"Fogo: 8 cells \u00d7 {n_draws} draws (\u03ba = 200)",
    ha="center",
    va="center",
    fontsize=7.3,
    color="#555555",
)

# ── Panel B: Pareto Frontier Attainment (Q2) bar chart ───────────────────────
ax_b = fig.add_subplot(gs[1])
x = np.arange(8)
bars = ax_b.bar(x, Q2, color=BAR_COLORS, width=0.64, zorder=3)
for bar, hatch in zip(bars, HATCHES):
    bar.set_hatch(hatch)
    bar.set_edgecolor("white")
    bar.set_linewidth(0.6)

for xi, q in zip(x, Q2):
    ax_b.text(xi, q + 2.2, f"{q:.1f}", ha="center", va="bottom",
              fontsize=7.3, fontweight="bold", color="#111827", zorder=6)

ax_b.set_xticks(x)
ax_b.set_xticklabels(LABELS, fontsize=7.0, linespacing=1.05)
ax_b.set_ylim(0, 118)
ax_b.set_ylabel(r"Pareto efficiency $Q_2[\mathcal{A}']$ (%)", fontsize=8.5, fontweight="bold")
ax_b.set_title(r"Pareto Efficiency by Cell ($\kappa = 200$, Conv. A, $\mathcal{F}_{\mathrm{mm}}$)", fontsize=8.8, fontweight="bold", pad=6)
ax_b.axhline(100, color="#888888", lw=0.8, ls="--", zorder=2)
ax_b.yaxis.grid(True, lw=0.5, color="#dddddd", zorder=0)
ax_b.spines["top"].set_visible(False)
ax_b.spines["right"].set_visible(False)

leg_handles = [
    mpatches.Patch(facecolor=C_TREATMENT, label="Min\u2013max"),
    mpatches.Patch(facecolor=C_BASELINE, label="Vector"),
    mpatches.Patch(facecolor="#cccccc", hatch="//", edgecolor="white", label="Optimal"),
    mpatches.Patch(facecolor="#cccccc", hatch="", edgecolor="white", label="Greedy"),
]
ax_b.legend(
    handles=leg_handles,
    loc="upper center",
    bbox_to_anchor=(0.5, -0.25),
    ncol=4,
    fontsize=7.3,
    frameon=False,
    columnspacing=1.0,
)

# ── Panel C: Mechanism & Key Finding callouts ────────────────────────────────
ax_c = fig.add_subplot(gs[2])
ax_c.set_xlim(0, 1)
ax_c.set_ylim(0, 1)
ax_c.axis("off")

ax_c.text(0.5, 0.99, "Key Findings", ha="center", va="top", fontsize=9.5, fontweight="bold")

box_main = FancyBboxPatch(
    (0.04, 0.61),
    0.92,
    0.27,
    boxstyle="round,pad=0.025",
    facecolor="#FFFFFF",
    edgecolor=C_TREATMENT,
    lw=1.4,
)
ax_c.add_patch(box_main)
ax_c.text(0.50, 0.80, f"+{greedy_norm_pp:.1f} pp", ha="center", va="center", fontsize=14.5, fontweight="bold", color=C_TREATMENT)
ax_c.text(0.50, 0.68, "min\u2013max vs vector\n(greedy, Conv. A)", ha="center", va="center", fontsize=7.2, color="#111827")

box_p1 = FancyBboxPatch(
    (0.04, 0.34),
    0.92,
    0.20,
    boxstyle="round,pad=0.025",
    facecolor="#FFFFFF",
    edgecolor=C_GREEN,
    lw=1.4,
)
ax_c.add_patch(box_p1)
ax_c.text(
    0.50,
    0.44,
    "Fixed affine group-$A_j$\n" + r"$\Leftrightarrow Q_2^{\mathrm{opt}} = 100\%$ (Thm. 1)",
    ha="center",
    va="center",
    fontsize=7.1,
    color="#05241B",
)

ax_c.text(0.50, 0.22, "Mechanism:", ha="center", va="center", fontsize=8, fontweight="bold", color="#333333")
ax_c.text(0.50, 0.13, r"$w_j^{\rm eff} \propto w_j A_j$", ha="center", va="center", fontsize=9, color="#222222")
ax_c.text(0.50, 0.04, r"indices $(\mathrm{TV}, m_{\mathrm{eff}})$ & $(\mathrm{TV}_B, \mathrm{TV}_W)$", ha="center", va="center", fontsize=6.8, color="#555555")

# Flow arrows across panels A -> B -> C
fig.add_artist(mpatches.FancyArrowPatch(
    (0.220, 0.58), (0.250, 0.58),
    transform=fig.transFigure, arrowstyle="-|>", mutation_scale=11,
    lw=1.3, color="#555555",
))
fig.add_artist(mpatches.FancyArrowPatch(
    (0.742, 0.58), (0.772, 0.58),
    transform=fig.transFigure, arrowstyle="-|>", mutation_scale=11,
    lw=1.3, color="#555555",
))

# Abbreviation key footer
fig.text(
    0.50,
    0.025,
    "TOP: TOPSIS; mm: min\u2013max; vec: vector; Grd/Opt: Greedy/Optimal assembly; $Q_2$: Pareto-efficient draw rate.",
    ha="center",
    va="bottom",
    fontsize=6.8,
    color="#444444",
)

# ── Save canonical assets to figures/ ────────────────────────────────────────
out_dirs = [
    os.path.join(root, "figures"),
]
for d in out_dirs:
    os.makedirs(d, exist_ok=True)
    for ext in ("pdf", "png"):
        out = os.path.join(d, f"fig_graphical_abstract.{ext}")
        fig.savefig(out, bbox_inches="tight", dpi=300, facecolor="white")
        print(f"  saved {out}")
plt.close(fig)
