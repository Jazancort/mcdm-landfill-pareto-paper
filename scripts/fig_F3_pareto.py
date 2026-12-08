"""F3 — Pareto frontier projections, Intervention Window style."""
import sys, os, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fig_utils import set_rcparams, savefig, COL2, WONG, C_TREATMENT, C_BASELINE, C_GRAY
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
import matplotlib.patches as mpatches

set_rcparams()

here = os.path.dirname(os.path.abspath(__file__))

pareto = []
with open(os.path.join(here, "results", "pareto_front_Aprime.csv")) as f:
    for r in csv.DictReader(f):
        pareto.append((float(r["F1P"]), float(r["F2P"]), float(r["F3P"])))

canonical = []
with open(os.path.join(here, "results", "space_aprime_canonical.csv")) as f:
    for r in csv.DictReader(f):
        canonical.append({
            "label": r["label"].strip(),
            "f1": float(r["f1_P"]), "f2": float(r["f2_P"]), "f3": float(r["f3_P"]),
            "in_front": r["in_Aprime"].strip().lower() in ("true","1"),
        })

F = [[p[i] for p in pareto] for i in range(3)]
C = [[c["f1"], c["f2"], c["f3"]] for c in canonical]

projections = [
    (0, 1, r"$F_1$ (cost, min)", r"$F_2$ (impact, min)"),
    (0, 2, r"$F_1$ (cost, min)", r"$F_3$ (safety, max)"),
    (1, 2, r"$F_2$ (impact, min)", r"$F_3$ (safety, max)"),
]
panel_labels = ["(a)", "(b)", "(c)"]

fig, axes = plt.subplots(1, 3, figsize=(COL2, COL2 * 0.36))

for ax, (xi, yi, xlabel, ylabel), plbl in zip(axes, projections, panel_labels):
    # Frontier
    ax.scatter(F[xi], F[yi], color=C_GRAY, s=10, alpha=0.40,
               linewidths=0, zorder=1)
    # Canonical
    for c_dict, row in zip(canonical, C):
        if c_dict["label"] == "BCS_IEEE":
            continue  # identical coordinates to SAW optimal
        xv = row[xi]; yv = row[yi]
        if c_dict["label"] == "SAW greedy":
            ax.scatter([xv - 0.004], [yv + 0.005], color=C_TREATMENT,
                       marker="D", s=42, zorder=7, linewidths=0.7, edgecolors="white")
        elif c_dict["in_front"]:
            ax.scatter([xv], [yv], color=C_TREATMENT,
                       marker="D", s=55, zorder=5, linewidths=0.6,
                       edgecolors="white")
        else:
            ax.scatter([xv], [yv], color=C_BASELINE,
                       marker="X", s=60, zorder=6, linewidths=0.6,
                       edgecolors="white")

    # Non-overlapping method labels in panel (c) (F2 vs F3)
    if (xi, yi) == (1, 2):
        offsets = {
            "SAW greedy":        (-0.032,  0.034, "right"),
            "SAW optimal":       ( 0.028, -0.002, "left"),
            "TOPSIS-VN optimal": ( 0.026, -0.012, "left"),
            "TOPSIS-VN greedy":  (-0.020, -0.018, "right"),
            "VIKOR greedy":      (-0.024,  0.008, "right"),
            "TOPSIS-MM greedy":  (-0.018,  0.006, "right"),
            "PROMETHEE greedy":  ( 0.020, -0.004, "left"),
        }
        short = {
            "SAW greedy": "SAW-g",
            "SAW optimal": "SAW-o",
            "TOPSIS-VN optimal": "TOP-vo",
            "TOPSIS-VN greedy": "TOP-vg",
            "VIKOR greedy": "VIK",
            "TOPSIS-MM greedy": "TOP-m",
            "PROMETHEE greedy": "PROM",
        }
        for c_dict, row in zip(canonical, C):
            lbl = c_dict["label"]
            if lbl not in offsets:
                continue
            dx, dy, ha = offsets[lbl]
            xv, yv = row[xi], row[yi]
            col = C_TREATMENT if c_dict["in_front"] else C_BASELINE
            ax.annotate(
                short[lbl],
                xy=(xv, yv),
                xytext=(xv + dx, yv + dy),
                fontsize=6.8,
                color=col,
                fontweight="bold",
                ha=ha,
                va="center",
                zorder=7,
                arrowprops=dict(arrowstyle="-", color=col, lw=0.6, shrinkA=1, shrinkB=2),
            )

    ax.set_xlabel(xlabel, fontweight="bold")
    ax.set_ylabel(ylabel, fontweight="bold")
    ax.text(0.05, 0.95, plbl, transform=ax.transAxes,
            fontsize=14, fontweight="bold", va="top")

handles = [
    mlines.Line2D([], [], marker="o", color="w", markerfacecolor=C_GRAY,
                  alpha=0.65, markersize=6, label=f"Pareto frontier ($n={len(pareto)}$)"),
    mlines.Line2D([],[],marker="D",color="w",markerfacecolor=C_TREATMENT,
                  markersize=8, label="Canonical: efficient"),
    mlines.Line2D([],[],marker="X",color="w",markerfacecolor=C_BASELINE,
                  markersize=8, label="Canonical: dominated"),
]
fig.legend(handles=handles,
           loc="upper center", bbox_to_anchor=(0.5, -0.06),
           ncol=3, frameon=False)

plt.tight_layout(pad=0.5, w_pad=1.0)
plt.subplots_adjust(bottom=0.20)
savefig(fig, "fig_F3_pareto")
