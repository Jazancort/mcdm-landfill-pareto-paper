# -*- coding: utf-8 -*-
"""run_fogo_convb_diag.py — Post-hoc Fogo kappa=200 Convention B diagnostic (PEND-08).

Evaluates Q_2[A'] on Fogo (N=389, 1,944,653 trios, e1_weights_k200.npy, 500 draws)
for SAW/vec and TOPSIS/vec (greedy & optimal) when cost orientation is applied
BEFORE vector L2 normalisation (Convention B), contrasting with the paper's
default Convention A (orientation AFTER L2 normalisation).

Tests both:
  - Conv B (tab:orient_conv / G1+G2): 1 - x_tilde for all G1 u G2 criteria before L2 norm
  - Conv B' (benefit-before-norm / X_adj): 1 - x_tilde for cost criteria (perm, slope, roads) before L2 norm

Writes:
  - results/fogo_convb_diag.json
  - macros/macros_convb.tex
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

if "MCDM_DATA_DIR" not in os.environ:
    _athena = "/home/julioazancort/scratch/mcdm"
    _windows = (
        "G:\\Faculdade\\Estudo\\Doutorado\\2025.1\\"
        "Otimiza\u00e7\u00e3o Bioinspirada\\"
        "Tentativa de dados via GIS"
    )
    os.environ["MCDM_DATA_DIR"] = _athena if os.path.exists(_athena) else _windows

from mcdm_experiment import (
    AHP_WEIGHTS,
    COL,
    MIN_DIST_KM,
    _build_decision_matrix,
    greedy_trio,
    haversine_km,
    impute_nan,
    load_data,
)
from pareto_utils import build_pareto_utils

E1_SHA = "bea05275e85bc6ddbd754c88c0a05c90a568374ff76eacfc8b522750a4aef487"
EPS = 1e-9
OUT_JSON = ROOT / "results" / "fogo_convb_diag.json"
OUT_TEX = ROOT / "macros" / "macros_convb.tex"

G1_G2_SET = {"perm", "slope", "roads", "rivers", "aspect", "coast", "protected", "wells"}


def make_convb_scorers(X_via: np.ndarray, benefit: np.ndarray, flip_mask: np.ndarray):
    """Build SAW/vec and TOPSIS/vec scorers under a pre-norm complement mask."""
    # Matrix used to compute column L2 norms under Convention B:
    X_for_norm = X_via.copy()
    X_for_norm[:, flip_mask] = 1.0 - X_via[:, flip_mask]
    norms_b = np.maximum(np.sqrt((X_for_norm ** 2).sum(0)), 1e-12)

    # Benefit-oriented normalized columns for SAW:
    # Always maximize benefit (higher X_adj is better), scaled by 1 / norms_b.
    X_adj = X_via.copy()
    for j, b in enumerate(benefit):
        if not b:
            X_adj[:, j] = 1.0 - X_via[:, j]
    X_saw_b = X_adj / norms_b

    # For TOPSIS: normalized matrix scaled by w, with PIS/NIS matching direction
    # If j was flipped before norm via flip_mask, higher value in X_for_norm for j in INV
    # becomes LOWER (cost) if flipped, whereas for j in COST it becomes BENEFIT.
    topsis_is_benefit = np.where(flip_mask, ~benefit, benefit)
    X_topsis_b = X_for_norm / norms_b

    def saw_vec_b(w):
        return (X_saw_b * w).sum(1)

    def topsis_vec_b(w):
        V = X_topsis_b * w
        PIS = np.where(topsis_is_benefit, V.max(0), V.min(0))
        NIS = np.where(topsis_is_benefit, V.min(0), V.max(0))
        dp = np.sqrt(((V - PIS) ** 2).sum(1))
        dn = np.sqrt(((V - NIS) ** 2).sum(1))
        denom = dp + dn
        return np.where(denom == 0, 0.5, dn / denom)

    return saw_vec_b, topsis_vec_b, 1.0 / norms_b


def main() -> None:
    t0 = time.time()
    df_all, _, _ = load_data()
    df_imp = impute_nan(df_all)
    df_via = df_imp[df_imp[COL["protected"]] > 0].copy()
    n = len(df_via)
    assert n == 389

    col_names = list(AHP_WEIGHTS.keys())
    w_ahp = np.array(list(AHP_WEIGHTS.values()), dtype=np.float64)
    d_mat = haversine_km(df_via["latitude (degrees)"].values, df_via["longitude (degrees)"].values)
    valid = d_mat >= MIN_DIST_KM
    trios = np.array(
        [
            (i, j, k)
            for i in range(n)
            for j in range(i + 1, n)
            if valid[i, j]
            for k in range(j + 1, n)
            if valid[i, k] and valid[j, k]
        ],
        dtype=np.int32,
    )
    t0_idx, t1_idx, t2_idx = trios[:, 0], trios[:, 1], trios[:, 2]
    print(f"[PEND-08] Sites={n}, trios={len(trios):,}", flush=True)

    compute_objs, is_dominated, _ = build_pareto_utils(df_via, col_names, trios, eps=EPS)
    X_via, benefit = _build_decision_matrix(df_via)

    wmat = ROOT / "results" / "e1" / "e1_weights_k200.npy"
    sha = hashlib.sha256(wmat.read_bytes()).hexdigest()
    assert sha == E1_SHA, f"SHA mismatch: {sha}"
    W = np.load(wmat)
    n_draws = len(W)

    # Mask 1: tab:orient_conv Convention B (flip G1 u G2 before L2 norm)
    mask_g1g2 = np.array([c in G1_G2_SET for c in col_names], dtype=bool)
    # Mask 2: benefit-before-norm (flip benefit==False, i.e., perm/slope/roads)
    mask_cost = ~benefit

    variants = {
        "convB_G1G2": make_convb_scorers(X_via, benefit, mask_g1g2),
        "convB_costOnly": make_convb_scorers(X_via, benefit, mask_cost),
    }

    # TV descriptors under Conv B
    tv_info = {}
    for vname, (_, _, rho_b) in variants.items():
        u = float(np.dot(w_ahp, rho_b))
        weff = (w_ahp * rho_b) / u
        tv = float(0.5 * np.abs(weff - w_ahp).sum())
        tv_info[vname] = {"TV": round(tv, 4), "rho_perm": round(float(rho_b[0]), 4)}

    q2_counts = {
        vname: {"saw_grd": 0, "saw_opt": 0, "top_grd": 0, "top_opt": 0}
        for vname in variants
    }

    def argmax_trio(sc):
        st = sc[t0_idx] + sc[t1_idx] + sc[t2_idx]
        return trios[int(st.argmax())]

    for d_idx in range(n_draws):
        w = W[d_idx]
        f1v, f2v, f3v = compute_objs(w)
        F1 = f1v[t0_idx] + f1v[t1_idx] + f1v[t2_idx]
        F2 = f2v[t0_idx] + f2v[t1_idx] + f2v[t2_idx]
        F3 = f3v[t0_idx] + f3v[t1_idx] + f3v[t2_idx]

        for vname, (saw_fn, top_fn, _) in variants.items():
            sc_s = saw_fn(w)
            t_sg = greedy_trio(sc_s, d_mat)
            t_so = argmax_trio(sc_s)
            sc_t = top_fn(w)
            t_tg = greedy_trio(sc_t, d_mat)
            t_to = argmax_trio(sc_t)

            if not is_dominated(t_sg, F1, F2, F3):
                q2_counts[vname]["saw_grd"] += 1
            if not is_dominated(t_so, F1, F2, F3):
                q2_counts[vname]["saw_opt"] += 1
            if not is_dominated(t_tg, F1, F2, F3):
                q2_counts[vname]["top_grd"] += 1
            if not is_dominated(t_to, F1, F2, F3):
                q2_counts[vname]["top_opt"] += 1

    res = {"n_draws": n_draws, "tv": tv_info, "q2_pct": {}}
    for vname, cnts in q2_counts.items():
        res["q2_pct"][vname] = {k: round(100.0 * v / n_draws, 1) for k, v in cnts.items()}

    OUT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")

    cg = res["q2_pct"]["convB_G1G2"]
    cc = res["q2_pct"]["convB_costOnly"]
    lines = [
        "% AUTO-GENERATED by scripts/run_fogo_convb_diag.py -- DO NOT EDIT BY HAND",
        "% Source: results/fogo_convb_diag.json (Fogo kappa=200 Convention B diagnostic)",
        f"\\newcommand{{\\ConvBSawVecGrd}}{{{cg['saw_grd']:.1f}}}",
        f"\\newcommand{{\\ConvBSawVecOpt}}{{{cg['saw_opt']:.1f}}}",
        f"\\newcommand{{\\ConvBTopVecGrd}}{{{cg['top_grd']:.1f}}}",
        f"\\newcommand{{\\ConvBTopVecOpt}}{{{cg['top_opt']:.1f}}}",
        f"\\newcommand{{\\ConvBTV}}{{{tv_info['convB_G1G2']['TV']:.3f}}}",
        f"\\newcommand{{\\ConvBCostSawVecGrd}}{{{cc['saw_grd']:.1f}}}",
        f"\\newcommand{{\\ConvBCostSawVecOpt}}{{{cc['saw_opt']:.1f}}}",
        f"\\newcommand{{\\ConvBCostTopVecGrd}}{{{cc['top_grd']:.1f}}}",
        f"\\newcommand{{\\ConvBCostTopVecOpt}}{{{cc['top_opt']:.1f}}}",
        f"\\newcommand{{\\ConvBCostTV}}{{{tv_info['convB_costOnly']['TV']:.3f}}}",
    ]
    OUT_TEX.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n=== PEND-08 Fogo kappa=200 Convention B ===", flush=True)
    print(json.dumps(res, indent=2), flush=True)
    print(f"Done in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
