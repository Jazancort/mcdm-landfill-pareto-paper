# -*- coding: utf-8 -*-
"""run_sens_zdti_distrib.py — SENS-ZDTI-DISTRIB: Stage 4 S-N with within-Group-A redistribution.

Declared in: corpus/deviations/DEV-SANT-ZDTI-001.md §SENS-ZDTI-DISTRIB (2026-11-03)
Status:      POST-DATA sensitivity (S-N results sealed 2026-10-28); descriptive only.

Repeats Stage 4 S-N with W0_DISTRIB: A2 weight redistributed proportionally among
the 6 remaining Group A criteria (A1, A3, A4, A5, A6, A7), preserving Cabral group
weights for B, C, D.

Scale factor = 0.208 / (0.208 - 0.0314) = 1.17780

Output: results/santiago/sens_zdti_distrib.csv  (same schema as mc_SN_raw.csv)

Run on Athena:
    cd ~/scratch/mcdm-landfill-pareto-paper
    uv run python scripts/run_sens_zdti_distrib.py
"""

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

# ─────────────────────────────────────────────────────────────────────────────
# §1  W0_DISTRIB (DEV-SANT-ZDTI-001.md + R13 C-5 12 criteria)
# ─────────────────────────────────────────────────────────────────────────────
# Order: A1, A3, A4, A5, A6, A7, B1, B3, C1, C2, D1, D2 (B2 omitted per C-5)
# Scale Group A by 20.80 / 17.66 so Group A preserves its 20.80% share pre-C5
_GA_RAW = np.array([3.85, 2.62, 3.85, 1.58, 3.14, 2.62], dtype=float)
_GA_DISTRIB = _GA_RAW * (20.80 / _GA_RAW.sum())
W0_DISTRIB_RAW = np.concatenate([
    _GA_DISTRIB,
    np.array([20.30, 10.15, 7.35, 2.45, 9.50, 19.30], dtype=float),
])
W0_DISTRIB = W0_DISTRIB_RAW / W0_DISTRIB_RAW.sum()

assert abs(W0_DISTRIB.sum() - 1.0) < 1e-6, f"W0_DISTRIB sum={W0_DISTRIB.sum()}"
print(f"W0_DISTRIB sum = {W0_DISTRIB.sum():.8f}  (OK)")
print(f"Group A = {W0_DISTRIB[:6].sum():.5f}  (expected 20.80/89.85 = 0.23150)")
print(f"Group B = {W0_DISTRIB[6:8].sum():.5f}  (expected 30.45/89.85 = 0.33890)")
print(f"Group C = {W0_DISTRIB[8:10].sum():.5f}  (expected 9.80/89.85 = 0.10907)")
print(f"Group D = {W0_DISTRIB[10:].sum():.5f}  (expected 28.80/89.85 = 0.32053)")

# ─────────────────────────────────────────────────────────────────────────────
# §2  Patch run_santiago_mc: W0, RESULTS dir, output paths
# ─────────────────────────────────────────────────────────────────────────────
import run_santiago_mc as rmc

# Use a separate checkpoint dir so original mc_SN_k*.npz are not overwritten
SENS_DIR = rmc.RESULTS / "sens_zdti"
SENS_DIR.mkdir(exist_ok=True)

# Override W0 and RESULTS before run_branch is called
rmc.SN_W0 = W0_DISTRIB
rmc.BRANCH_CONFIG["SN"]["w0"] = W0_DISTRIB
rmc.RESULTS = SENS_DIR  # checkpoints go here

DEADLOCK_COUNTS = {}
_orig_compute_q2 = rmc.compute_q2_all_cells


def _compute_q2_safe(X_mm, w, A_j_mm, groups, trios, D, scorers):
    saw_mm, saw_vec, topsis_mm, topsis_vec = scorers
    F_mm_site = np.ascontiguousarray(rmc.compute_group_objectives(X_mm, w, A_j_mm, groups), dtype=np.float64)
    sc_map = {
        "SAW_mm":    np.ascontiguousarray(saw_mm(w), dtype=np.float64),
        "SAW_vec":   np.ascontiguousarray(saw_vec(w), dtype=np.float64),
        "TOPSIS_mm": np.ascontiguousarray(topsis_mm(w), dtype=np.float64),
        "TOPSIS_vec": np.ascontiguousarray(topsis_vec(w), dtype=np.float64),
    }
    scorer_keys = ["SAW_mm", "SAW_vec", "TOPSIS_mm", "TOPSIS_vec"]
    scores_mat = np.ascontiguousarray(np.vstack([sc_map[k] for k in scorer_keys]), dtype=np.float64)
    opt_indices = rmc.opt_trios_multi(scores_mat, trios)
    opt_map = {k: int(opt_indices[i]) for i, k in enumerate(scorer_keys)}

    queries = []
    valid_idx = []
    res = {}
    for cell in rmc.CELLS_8:
        key = next(k for k in scorer_keys if k in cell)
        if "_grd" in cell:
            try:
                trio = rmc.greedy_selector(sc_map[key], D)
            except ValueError:
                DEADLOCK_COUNTS[cell] = DEADLOCK_COUNTS.get(cell, 0) + 1
                res[cell] = 0
                continue
        else:
            trio = trios[opt_map[key]]
        f_sel = F_mm_site[trio[0]] + F_mm_site[trio[1]] + F_mm_site[trio[2]]
        valid_idx.append(cell)
        queries.append(f_sel)

    if queries:
        q_mat = np.ascontiguousarray(np.vstack(queries), dtype=np.float64)
        dom_flags = rmc.check_dom_multi(F_mm_site, trios, q_mat, rmc.EPS)
        for i, cell in enumerate(valid_idx):
            res[cell] = 0 if dom_flags[i] else 1
    return res


rmc.compute_q2_all_cells = _compute_q2_safe

print("\n" + "=" * 70)
print("SENS-ZDTI-DISTRIB — Stage 4 S-N with W0_DISTRIB")
print("=" * 70)
print(f"Checkpoint dir: {SENS_DIR}")
print(f"Output CSV:     results/santiago/sens_zdti_distrib.csv")
print()

rmc.run_branch("SN")
print(f"Greedy deadlocks (Q2=0 assigned): {DEADLOCK_COUNTS}", flush=True)

# ─────────────────────────────────────────────────────────────────────────────
# §3  Move/copy output CSV to canonical location
# ─────────────────────────────────────────────────────────────────────────────
import shutil

src = SENS_DIR / "mc_SN_raw.csv"
dst = ROOT / "results" / "santiago" / "sens_zdti_distrib.csv"

if src.exists():
    shutil.copy2(src, dst)
    import hashlib, pandas as pd
    sha = hashlib.sha256(dst.read_bytes()).hexdigest()[:16]
    n = len(pd.read_csv(dst))
    print("\n" + "=" * 70)
    print(f"DONE: sens_zdti_distrib.csv  ({n} rows, SHA={sha})")
    print("=" * 70)
else:
    print("\nERROR: mc_SN_raw.csv not found in sens_zdti dir")
    sys.exit(1)
