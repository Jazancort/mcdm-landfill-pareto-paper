# -*- coding: utf-8 -*-
"""run_santiago_convb_diag.py — Convention B vector normalisation check on Santiago S-T and S-N.

Implements R13-TM-02: checks Convention B (orienting cost criteria BEFORE L2 normalisation,
i.e., rho_j^B = 1 / ||X_mm[:, j]||_2) at kappa=200 (500 draws) on Santiago S-T and S-N,
plus G1 u G2 pre-norm inversion (matching Fogo run_fogo_convb_diag.py) on S-T.

Writes:
  - results/santiago/santiago_convb_diag.json
  - macros/macros_sant_convb.tex
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from run_santiago_mc import (
    EPS,
    N_DRAWS,
    SN_GROUPS,
    SN_W0,
    ST_GROUPS,
    ST_W0,
    compute_group_objectives,
    get_branch_rngs,
    greedy_selector,
    load_branch_data,
    make_santiago_scorers,
)
from santiago_numba import check_dom_multi, opt_trios_multi

OUT_JSON = ROOT / "results" / "santiago" / "santiago_convb_diag.json"
OUT_TEX = ROOT / "macros" / "macros_sant_convb.tex"


def eval_convb_branch(branch_key: str) -> dict:
    t0 = time.perf_counter()
    data = load_branch_data(branch_key)
    X_mm = data["X_mm"]  # already benefit-adjusted (1=best, 0=worst)
    D = data["D"]
    trios = data["trios"]
    groups = ST_GROUPS if branch_key == "ST" else SN_GROUPS
    w0 = ST_W0 if branch_key == "ST" else SN_W0
    A_ones = np.ones(len(w0), dtype=np.float64)

    # Convention B: normalize already benefit-oriented columns X_mm by column L2 norm
    l2_b = np.maximum(np.sqrt((X_mm ** 2).sum(0)), 1e-12)
    rho_b = 1.0 / l2_b

    # Effective weights, TV, TV_B, TV_W under Convention B
    u_b = float(np.dot(w0, rho_b))
    w_eff_b = (w0 * rho_b) / u_b
    tv_b_total = float(0.5 * np.abs(w_eff_b - w0).sum())
    tv_b_bet = float(0.5 * sum(abs(sum(w_eff_b[i] for i in g) - sum(w0[i] for i in g)) for g in groups))
    tv_b_wit = float(0.5 * sum(sum(abs(w_eff_b[i] / sum(w_eff_b[k] for k in g) - w0[i] / sum(w0[k] for k in g)) * sum(w0[k] for k in g) for i in g) for g in groups))

    # Convention A TV for side-by-side comparison
    rho_a = data["rho_j"]
    u_a = float(np.dot(w0, rho_a))
    tv_a = float(0.5 * np.abs((w0 * rho_a) / u_a - w0).sum())

    _, saw_vec_b, _, topsis_vec_b = make_santiago_scorers(X_mm, rho_b)
    rng_st, rng_sn = get_branch_rngs(200)
    rng = rng_st if branch_key == "ST" else rng_sn

    cnt = {"saw_vec_grd": 0, "saw_vec_opt": 0, "top_vec_grd": 0, "top_vec_opt": 0}
    for _ in range(N_DRAWS):
        w = rng.dirichlet(200.0 * w0)
        F_site = np.ascontiguousarray(compute_group_objectives(X_mm, w, A_ones, groups), dtype=np.float64)
        s_saw = np.ascontiguousarray(saw_vec_b(w), dtype=np.float64)
        s_top = np.ascontiguousarray(topsis_vec_b(w), dtype=np.float64)

        opt_idx = opt_trios_multi(np.vstack([s_saw, s_top]), trios)
        t_saw_opt = trios[int(opt_idx[0])]
        t_top_opt = trios[int(opt_idx[1])]
        t_saw_grd = greedy_selector(s_saw, D)
        t_top_grd = greedy_selector(s_top, D)

        q_mat = np.ascontiguousarray(
            np.vstack([
                F_site[t_saw_grd[0]] + F_site[t_saw_grd[1]] + F_site[t_saw_grd[2]],
                F_site[t_saw_opt[0]] + F_site[t_saw_opt[1]] + F_site[t_saw_opt[2]],
                F_site[t_top_grd[0]] + F_site[t_top_grd[1]] + F_site[t_top_grd[2]],
                F_site[t_top_opt[0]] + F_site[t_top_opt[1]] + F_site[t_top_opt[2]],
            ]),
            dtype=np.float64,
        )
        dom = check_dom_multi(F_site, trios, q_mat, EPS)
        if not dom[0]:
            cnt["saw_vec_grd"] += 1
        if not dom[1]:
            cnt["saw_vec_opt"] += 1
        if not dom[2]:
            cnt["top_vec_grd"] += 1
        if not dom[3]:
            cnt["top_vec_opt"] += 1

    return {
        "N_adm": int(data["N"]),
        "n_trios": int(data["n_trios"]),
        "TV_convA": round(tv_a, 4),
        "TV_convB": round(tv_b_total, 4),
        "TV_B_convB": round(tv_b_bet, 4),
        "TV_W_convB": round(tv_b_wit, 4),
        "q2_pct_convB": {k: round(100.0 * v / N_DRAWS, 1) for k, v in cnt.items()},
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def eval_st_g1g2() -> dict:
    """Symmetric G1 u G2 pre-norm complement on S-T (mirrors Fogo convB_G1G2)."""
    t0 = time.perf_counter()
    data = load_branch_data("ST")
    X_mm = data["X_mm"]
    D = data["D"]
    trios = data["trios"]
    groups = ST_GROUPS
    w0 = ST_W0
    A_ones = np.ones(len(w0), dtype=np.float64)

    # In Fogo's X_via, G1 was cost and G2 was benefit; flipping G1 u G2 before norm
    # leaves G1 as benefit (X_mm) and turns G2 into cost (1 - X_mm). G3 stays benefit.
    X_for_norm = X_mm.copy()
    g2_cols = groups[1]
    X_for_norm[:, g2_cols] = 1.0 - X_mm[:, g2_cols]
    norms_g1g2 = np.maximum(np.sqrt((X_for_norm ** 2).sum(0)), 1e-12)
    rho_g1g2 = 1.0 / norms_g1g2

    u = float(np.dot(w0, rho_g1g2))
    we_g1g2 = (w0 * rho_g1g2) / u
    tv = float(0.5 * np.abs(we_g1g2 - w0).sum())
    tv_b_g1g2 = float(0.5 * sum(abs(sum(we_g1g2[i] for i in g) - sum(w0[i] for i in g)) for g in groups))
    tv_w_g1g2 = float(0.5 * sum(sum(abs(we_g1g2[i] / sum(we_g1g2[k] for k in g) - w0[i] / sum(w0[k] for k in g)) * sum(w0[k] for k in g) for i in g) for g in groups))

    topsis_is_ben = np.ones(len(w0), dtype=bool)
    topsis_is_ben[g2_cols] = False
    X_top = X_for_norm * rho_g1g2

    def saw_fn(w):
        return (X_mm * rho_g1g2 * w).sum(1)

    def top_fn(w):
        V = X_top * w
        PIS = np.where(topsis_is_ben, V.max(0), V.min(0))
        NIS = np.where(topsis_is_ben, V.min(0), V.max(0))
        dp = np.sqrt(((V - PIS) ** 2).sum(1))
        dn = np.sqrt(((V - NIS) ** 2).sum(1))
        denom = dp + dn
        return np.where(denom == 0, 0.5, dn / denom)

    rng_st, _ = get_branch_rngs(200)
    cnt = {"saw_vec_grd": 0, "saw_vec_opt": 0, "top_vec_grd": 0, "top_vec_opt": 0}
    for _ in range(N_DRAWS):
        w = rng_st.dirichlet(200.0 * w0)
        F_site = np.ascontiguousarray(compute_group_objectives(X_mm, w, A_ones, groups), dtype=np.float64)
        s_saw = np.ascontiguousarray(saw_fn(w), dtype=np.float64)
        s_top = np.ascontiguousarray(top_fn(w), dtype=np.float64)
        opt_idx = opt_trios_multi(np.vstack([s_saw, s_top]), trios)
        t_saw_opt = trios[int(opt_idx[0])]
        t_top_opt = trios[int(opt_idx[1])]
        t_saw_grd = greedy_selector(s_saw, D)
        t_top_grd = greedy_selector(s_top, D)
        q_mat = np.ascontiguousarray(
            np.vstack([
                F_site[t_saw_grd[0]] + F_site[t_saw_grd[1]] + F_site[t_saw_grd[2]],
                F_site[t_saw_opt[0]] + F_site[t_saw_opt[1]] + F_site[t_saw_opt[2]],
                F_site[t_top_grd[0]] + F_site[t_top_grd[1]] + F_site[t_top_grd[2]],
                F_site[t_top_opt[0]] + F_site[t_top_opt[1]] + F_site[t_top_opt[2]],
            ]),
            dtype=np.float64,
        )
        dom = check_dom_multi(F_site, trios, q_mat, EPS)
        if not dom[0]:
            cnt["saw_vec_grd"] += 1
        if not dom[1]:
            cnt["saw_vec_opt"] += 1
        if not dom[2]:
            cnt["top_vec_grd"] += 1
        if not dom[3]:
            cnt["top_vec_opt"] += 1

    return {
        "TV_g1g2": round(tv, 4),
        "TV_B_g1g2": round(tv_b_g1g2, 4),
        "TV_W_g1g2": round(tv_w_g1g2, 4),
        "q2_pct_g1g2": {k: round(100.0 * v / N_DRAWS, 1) for k, v in cnt.items()},
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def main() -> None:
    st_res = eval_convb_branch("ST")
    st_g1g2 = eval_st_g1g2()
    res = {
        "ST": st_res,
        "ST_G1G2": st_g1g2,
        "SN": eval_convb_branch("SN"),
    }
    OUT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")

    st, sg, sn = res["ST"], res["ST_G1G2"], res["SN"]
    lines = [
        "% AUTO-GENERATED by scripts/run_santiago_convb_diag.py -- DO NOT EDIT BY HAND",
        "% Source: results/santiago/santiago_convb_diag.json (R13-TM-02 Convention B on S-T & S-N)",
        f"\\newcommand{{\\SantSTConvBTV}}{{{st['TV_convB']:.3f}}}",
        f"\\newcommand{{\\SantSTConvBTVB}}{{{st['TV_B_convB']:.3f}}}",
        f"\\newcommand{{\\SantSTConvBTVW}}{{{st['TV_W_convB']:.3f}}}",
        f"\\newcommand{{\\SantSTConvBSawVecGrd}}{{{st['q2_pct_convB']['saw_vec_grd']:.1f}}}",
        f"\\newcommand{{\\SantSTConvBSawVecOpt}}{{{st['q2_pct_convB']['saw_vec_opt']:.1f}}}",
        f"\\newcommand{{\\SantSTConvBTopVecGrd}}{{{st['q2_pct_convB']['top_vec_grd']:.1f}}}",
        f"\\newcommand{{\\SantSTConvBTopVecOpt}}{{{st['q2_pct_convB']['top_vec_opt']:.1f}}}",
        f"\\newcommand{{\\SantSTConvBGoneGtwoTV}}{{{sg['TV_g1g2']:.3f}}}",
        f"\\newcommand{{\\SantSTConvBGoneGtwoTVB}}{{{sg['TV_B_g1g2']:.3f}}}",
        f"\\newcommand{{\\SantSTConvBGoneGtwoTVW}}{{{sg['TV_W_g1g2']:.3f}}}",
        f"\\newcommand{{\\SantSTConvBGoneGtwoSawVecGrd}}{{{sg['q2_pct_g1g2']['saw_vec_grd']:.1f}}}",
        f"\\newcommand{{\\SantSTConvBGoneGtwoSawVecOpt}}{{{sg['q2_pct_g1g2']['saw_vec_opt']:.1f}}}",
        f"\\newcommand{{\\SantSTConvBGoneGtwoTopVecGrd}}{{{sg['q2_pct_g1g2']['top_vec_grd']:.1f}}}",
        f"\\newcommand{{\\SantSTConvBGoneGtwoTopVecOpt}}{{{sg['q2_pct_g1g2']['top_vec_opt']:.1f}}}",
        f"\\newcommand{{\\SantSNConvBTV}}{{{sn['TV_convB']:.3f}}}",
        f"\\newcommand{{\\SantSNConvBSawVecGrd}}{{{sn['q2_pct_convB']['saw_vec_grd']:.1f}}}",
        f"\\newcommand{{\\SantSNConvBSawVecOpt}}{{{sn['q2_pct_convB']['saw_vec_opt']:.1f}}}",
        f"\\newcommand{{\\SantSNConvBTopVecGrd}}{{{sn['q2_pct_convB']['top_vec_grd']:.1f}}}",
        f"\\newcommand{{\\SantSNConvBTopVecOpt}}{{{sn['q2_pct_convB']['top_vec_opt']:.1f}}}",
    ]
    OUT_TEX.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2), flush=True)


if __name__ == "__main__":
    main()
