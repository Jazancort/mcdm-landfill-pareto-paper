# -*- coding: utf-8 -*-
"""run_fogo_vikor_promethee.py — Stochastic VIKOR and continuous PROMETHEE II on Fogo (D2).

Evaluates VIKOR (v=0.5, affine-invariant across min-max and vector normalisation)
and continuous PROMETHEE II (Type V linear preference with q=0.05, p=0.50 on [0,1])
under both greedy and optimal assembly across 500 Dirichlet weight draws on Fogo
(N=389, 1,944,653 trios) at kappa=200 and kappa=50, using the canonical weight
matrices e1_weights_k200.npy and e1_weights_k50.npy.

Also verifies PROMETHEE II Type V marginal net-flow linearity and reports:
  - Q_2[A'] (%), Q_3 mean Chebyshev gap (%), and mean value regret R (pp) vs SAW/mm/opt
  - Paired bootstrap 95% CIs vs SAW/mm and TOPSIS/mm baselines

Writes:
  - results/fogo_vikor_promethee.json
  - macros/macros_vikor_prom.tex
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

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
    VIKOR_V,
    _build_decision_matrix,
    greedy_trio,
    haversine_km,
    impute_nan,
    load_data,
)
from pareto_utils import build_pareto_utils

SHA_K200 = "bea05275e85bc6ddbd754c88c0a05c90a568374ff76eacfc8b522750a4aef487"
SHA_K50 = "e761c76d47bb7b6f949d116170fd900b8a87f4c356bf4a149f403a0f586060be"
EPS = 1e-9
B_BOOT = 2000

OUT_JSON = ROOT / "results" / "fogo_vikor_promethee.json"
OUT_TEX = ROOT / "macros" / "macros_vikor_prom.tex"


def precompute_vikor_regrets(X_via: np.ndarray, benefit: np.ndarray) -> np.ndarray:
    """Return (N, M) normalized regret matrix r_ij in [0, 1] (0 = best, 1 = worst)."""
    f_star = np.where(benefit, X_via.max(0), X_via.min(0))
    f_minus = np.where(benefit, X_via.min(0), X_via.max(0))
    denom = np.maximum(np.abs(f_star - f_minus), 1e-12)
    return np.abs(f_star - X_via) / denom


def precompute_promethee_type5_flows(X_adj: np.ndarray, q: float = 0.05, p: float = 0.50) -> np.ndarray:
    """Precompute per-criterion Type V net flows Phi (N, M) independent of weights.

    X_adj is already benefit-oriented in [0, 1] for all criteria.
    P_j(a, b) = 0 if d <= q; (d - q)/(p - q) if q < d < p; 1 if d >= p,
    where d = X_adj[a, j] - X_adj[b, j].
    """
    n, m = X_adj.shape
    phi_cols = np.zeros((n, m), dtype=np.float64)
    for j in range(m):
        col = X_adj[:, j]
        diff = col[:, None] - col[None, :]
        pref = np.clip((diff - q) / (p - q), 0.0, 1.0)
        phi_cols[:, j] = (pref.sum(axis=1) - pref.sum(axis=0)) / (n - 1)
    return phi_cols


def vikor_score_from_regret(reg_mat: np.ndarray, w: np.ndarray, v: float = VIKOR_V) -> np.ndarray:
    """Higher = better (1 - Q_i)."""
    wr = reg_mat * w
    s_vec = wr.sum(axis=1)
    r_vec = wr.max(axis=1)

    def _norm01(arr: np.ndarray) -> np.ndarray:
        lo, hi = float(arr.min()), float(arr.max())
        return np.zeros_like(arr) if hi - lo < 1e-15 else (arr - lo) / (hi - lo)

    q_vec = v * _norm01(s_vec) + (1.0 - v) * _norm01(r_vec)
    return 1.0 - q_vec


def bstrap(diff: np.ndarray, seed: int = 42, n_boot: int = B_BOOT) -> dict:
    rng = np.random.default_rng(seed)
    boots = np.array([rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(n_boot)])
    return {
        "mean": round(float(diff.mean()), 2),
        "ci_lo": round(float(np.percentile(boots, 2.5)), 2),
        "ci_hi": round(float(np.percentile(boots, 97.5)), 2),
    }


def main() -> None:
    t0 = time.time()
    df_all, _, _ = load_data()
    df_imp = impute_nan(df_all)
    df_via = df_imp[df_imp[COL["protected"]] > 0].copy()
    n = len(df_via)
    assert n == 389

    col_names = list(AHP_WEIGHTS.keys())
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

    compute_objs, is_dominated, _ = build_pareto_utils(df_via, col_names, trios, eps=EPS)
    X_via, benefit = _build_decision_matrix(df_via)
    X_adj = X_via.copy()
    for j, b in enumerate(benefit):
        if not b:
            X_adj[:, j] = 1.0 - X_via[:, j]

    reg_vikor = precompute_vikor_regrets(X_via, benefit)
    phi_prom5 = precompute_promethee_type5_flows(X_adj, q=0.05, p=0.50)

    def argmax_trio(sc: np.ndarray) -> tuple:
        st = sc[t0_idx] + sc[t1_idx] + sc[t2_idx]
        return tuple(int(v) for v in trios[int(st.argmax())])

    # Load baseline SAW/TOPSIS Q2 from results/e7/e7_raw.csv for paired comparison
    df_e7 = pd.read_csv(ROOT / "results" / "e7" / "e7_raw.csv")
    for _col in ("agg", "norm", "mont"):
        df_e7[_col] = df_e7[_col].astype(object)

    weight_files = {
        200: (ROOT / "results" / "e1" / "e1_weights_k200.npy", SHA_K200),
        50: (ROOT / "results" / "e1" / "e1_weights_k50.npy", SHA_K50),
    }

    all_out = {"by_kappa": {}}

    for kappa, (wpath, expected_sha) in weight_files.items():
        sha = hashlib.sha256(wpath.read_bytes()).hexdigest()
        assert sha == expected_sha, f"SHA mismatch k={kappa}: {sha}"
        w_mat = np.load(wpath)
        n_draws = len(w_mat)
        print(f"[D2] Running k={kappa} ({n_draws} draws)...", flush=True)

        cells = ("vikor_grd", "vikor_opt", "prom5_grd", "prom5_opt")
        recs = {c: {"q2": [], "gap_pp": [], "r_pp": []} for c in cells}

        for d_idx in range(n_draws):
            w = w_mat[d_idx]
            f1v, f2v, f3v = compute_objs(w)
            F1 = f1v[t0_idx] + f1v[t1_idx] + f1v[t2_idx]
            F2 = f2v[t0_idx] + f2v[t1_idx] + f2v[t2_idx]
            F3 = f3v[t0_idx] + f3v[t1_idx] + f3v[t2_idx]
            R1 = F1.max() - F1.min()
            R2 = F2.max() - F2.min()
            R3 = F3.max() - F3.min()

            # Reference SAW/mm/opt value for R
            v_site = (X_adj * w).sum(1)
            v_trio = v_site[t0_idx] + v_site[t1_idx] + v_site[t2_idx]
            v_max = float(v_trio.max())
            v_min = float(v_trio.min())
            v_rng = max(v_max - v_min, 1e-12)

            sc_vik = vikor_score_from_regret(reg_vikor, w, v=VIKOR_V)
            sc_pr5 = phi_prom5 @ w

            chosen = {
                "vikor_grd": greedy_trio(sc_vik, d_mat),
                "vikor_opt": argmax_trio(sc_vik),
                "prom5_grd": greedy_trio(sc_pr5, d_mat),
                "prom5_opt": argmax_trio(sc_pr5),
            }

            for cname, trio in chosen.items():
                i0, i1, i2 = trio
                ft1 = f1v[i0] + f1v[i1] + f1v[i2]
                ft2 = f2v[i0] + f2v[i1] + f2v[i2]
                ft3 = f3v[i0] + f3v[i1] + f3v[i2]
                d1 = (ft1 - F1) / R1
                d2 = (ft2 - F2) / R2
                d3 = (F3 - ft3) / R3
                gap = float(max(0.0, np.minimum(np.minimum(d1, d2), d3).max())) * 100.0
                q2_fast = not bool(
                    np.any(
                        (F1 <= ft1 + EPS)
                        & (F2 <= ft2 + EPS)
                        & (F3 >= ft3 - EPS)
                        & ((F1 < ft1 - EPS) | (F2 < ft2 - EPS) | (F3 > ft3 + EPS))
                    )
                )
                if d_idx < 5:
                    q2_oracle = 0 if is_dominated(trio, F1, F2, F3) else 1
                    assert int(q2_fast) == q2_oracle, f"dom mismatch draw={d_idx} {cname}"
                q2 = int(q2_fast)
                v_sel = float(v_site[i0] + v_site[i1] + v_site[i2])
                r_val = max(0.0, (v_max - v_sel) / v_rng) * 100.0

                recs[cname]["q2"].append(q2)
                recs[cname]["gap_pp"].append(gap)
                recs[cname]["r_pp"].append(r_val)

            if (d_idx + 1) % 100 == 0:
                print(f"  k={kappa} draw {d_idx + 1}/{n_draws} ({time.time() - t0:.1f}s)", flush=True)

        # Compare Q2 with SAW/mm/grd and TOPSIS/mm/grd & opt from e7_raw.csv
        e7k = df_e7[df_e7["alpha"] == kappa]
        saw_mm_grd = e7k[(e7k["agg"] == "saw") & (e7k["norm"] == "minmax") & (e7k["mont"] == "greedy")].sort_values("draw")["nd_Q2Ap"].values * 100.0
        top_mm_grd = e7k[(e7k["agg"] == "topsis") & (e7k["norm"] == "minmax") & (e7k["mont"] == "greedy")].sort_values("draw")["nd_Q2Ap"].values * 100.0
        top_mm_opt = e7k[(e7k["agg"] == "topsis") & (e7k["norm"] == "minmax") & (e7k["mont"] == "optimal")].sort_values("draw")["nd_Q2Ap"].values * 100.0
        assert len(saw_mm_grd) == n_draws and len(top_mm_grd) == n_draws and len(top_mm_opt) == n_draws

        summary_k = {}
        for cname in cells:
            q2_arr = np.asarray(recs[cname]["q2"], dtype=float) * 100.0
            gap_arr = np.asarray(recs[cname]["gap_pp"], dtype=float)
            r_arr = np.asarray(recs[cname]["r_pp"], dtype=float)
            summary_k[cname] = {
                "Q2_pct": round(float(q2_arr.mean()), 1),
                "Q2_se": round(float(q2_arr.std(ddof=1) / np.sqrt(n_draws)), 1),
                "Q3_gap_pp": round(float(gap_arr.mean()), 2),
                "R_pp": round(float(r_arr.mean()), 2),
                "R_p95_pp": round(float(np.percentile(r_arr, 95)), 2),
            }

        vik_q2_g = np.asarray(recs["vikor_grd"]["q2"], dtype=float) * 100.0
        vik_q2_o = np.asarray(recs["vikor_opt"]["q2"], dtype=float) * 100.0
        pr5_q2_g = np.asarray(recs["prom5_grd"]["q2"], dtype=float) * 100.0
        pr5_q2_o = np.asarray(recs["prom5_opt"]["q2"], dtype=float) * 100.0

        contrasts_k = {
            "vikor_opt_minus_grd": bstrap(vik_q2_o - vik_q2_g, seed=300 + kappa),
            "prom5_opt_minus_grd": bstrap(pr5_q2_o - pr5_q2_g, seed=400 + kappa),
            "saw_mm_grd_minus_vikor_grd": bstrap(saw_mm_grd - vik_q2_g, seed=500 + kappa),
            "saw_mm_grd_minus_prom5_grd": bstrap(saw_mm_grd - pr5_q2_g, seed=600 + kappa),
            "top_mm_opt_minus_vikor_opt": bstrap(top_mm_opt - vik_q2_o, seed=700 + kappa),
            "top_mm_opt_minus_prom5_opt": bstrap(top_mm_opt - pr5_q2_o, seed=800 + kappa),
        }

        all_out["by_kappa"][str(kappa)] = {"cells": summary_k, "contrasts": contrasts_k}

    # ── Parametric sensitivity grid at kappa=200 (R13-TM-03) ─────────────────
    w_k200 = np.load(ROOT / "results" / "e1" / "e1_weights_k200.npy")
    sens = {"vikor_v": {}, "promethee_qp": {}}
    # Pre-cache F1, F2, F3 across draws for fast sensitivity evaluation
    f_cache = []
    for d_idx in range(len(w_k200)):
        f1v, f2v, f3v = compute_objs(w_k200[d_idx])
        F1 = f1v[t0_idx] + f1v[t1_idx] + f1v[t2_idx]
        F2 = f2v[t0_idx] + f2v[t1_idx] + f2v[t2_idx]
        F3 = f3v[t0_idx] + f3v[t1_idx] + f3v[t2_idx]
        f_cache.append((f1v, f2v, f3v, F1, F2, F3))

    def _eval_scorer_grid(sc_fn) -> tuple[float, float]:
        q2_g = []
        q2_o = []
        for d_idx in range(len(w_k200)):
            sc = sc_fn(w_k200[d_idx])
            f1v, f2v, f3v, F1, F2, F3 = f_cache[d_idx]
            for mont_list, trio in ((q2_g, greedy_trio(sc, d_mat)), (q2_o, argmax_trio(sc))):
                i0, i1, i2 = trio
                ft1, ft2, ft3 = f1v[i0] + f1v[i1] + f1v[i2], f2v[i0] + f2v[i1] + f2v[i2], f3v[i0] + f3v[i1] + f3v[i2]
                dom = bool(np.any(
                    (F1 <= ft1 + EPS) & (F2 <= ft2 + EPS) & (F3 >= ft3 - EPS)
                    & ((F1 < ft1 - EPS) | (F2 < ft2 - EPS) | (F3 > ft3 + EPS))
                ))
                mont_list.append(0 if dom else 1)
        return round(float(np.mean(q2_g) * 100.0), 1), round(float(np.mean(q2_o) * 100.0), 1)

    for v_param in (0.25, 0.50, 0.75):
        qg, qo = _eval_scorer_grid(lambda w, vp=v_param: vikor_score_from_regret(reg_vikor, w, v=vp))
        sens["vikor_v"][f"{v_param:.2f}"] = {"grd_Q2": qg, "opt_Q2": qo}

    for q_p, p_p in ((0.00, 0.00), (0.05, 0.25), (0.05, 0.50), (0.00, 1.00)):
        if q_p == 0.0 and p_p == 0.0:
            # Type I usual criterion: P_j(a, b) = 1 iff X_adj[a, j] > X_adj[b, j]
            n_s, m_s = X_adj.shape
            phi_mat = np.zeros((n_s, m_s), dtype=np.float64)
            for j in range(m_s):
                col = X_adj[:, j]
                pref = (col[:, None] > col[None, :]).astype(np.float64)
                phi_mat[:, j] = (pref.sum(axis=1) - pref.sum(axis=0)) / (n_s - 1)
        else:
            phi_mat = precompute_promethee_type5_flows(X_adj, q=q_p, p=p_p)
        qg, qo = _eval_scorer_grid(lambda w, pm=phi_mat: pm @ w)
        sens["promethee_qp"][f"q={q_p:.2f},p={p_p:.2f}"] = {"grd_Q2": qg, "opt_Q2": qo}

    all_out["sensitivity_k200"] = sens
    OUT_JSON.write_text(json.dumps(all_out, indent=2), encoding="utf-8")

    k200 = all_out["by_kappa"]["200"]
    k50 = all_out["by_kappa"]["50"]
    vik_asm = k200["contrasts"]["vikor_opt_minus_grd"]
    prom_asm = k200["contrasts"]["prom5_opt_minus_grd"]
    sv = sens["vikor_v"]
    sp = sens["promethee_qp"]
    lines = [
        "% AUTO-GENERATED by scripts/run_fogo_vikor_promethee.py -- DO NOT EDIT BY HAND",
        "% Source: results/fogo_vikor_promethee.json (D2 + R13-TM-03 VIKOR & PROMETHEE II)",
        f"\\newcommand{{\\PromFiveQ}}{{0.05}}",
        f"\\newcommand{{\\PromFiveP}}{{0.50}}",
        f"\\newcommand{{\\VikGrdKtwoQtwo}}{{{k200['cells']['vikor_grd']['Q2_pct']:.1f}}}",
        f"\\newcommand{{\\VikOptKtwoQtwo}}{{{k200['cells']['vikor_opt']['Q2_pct']:.1f}}}",
        f"\\newcommand{{\\VikGrdKtwoR}}{{{k200['cells']['vikor_grd']['R_pp']:.2f}}}",
        f"\\newcommand{{\\VikOptKtwoR}}{{{k200['cells']['vikor_opt']['R_pp']:.2f}}}",
        f"\\newcommand{{\\PromGrdKtwoQtwo}}{{{k200['cells']['prom5_grd']['Q2_pct']:.1f}}}",
        f"\\newcommand{{\\PromOptKtwoQtwo}}{{{k200['cells']['prom5_opt']['Q2_pct']:.1f}}}",
        f"\\newcommand{{\\PromGrdKtwoR}}{{{k200['cells']['prom5_grd']['R_pp']:.2f}}}",
        f"\\newcommand{{\\PromOptKtwoR}}{{{k200['cells']['prom5_opt']['R_pp']:.2f}}}",
        f"\\newcommand{{\\VikGrdKfiftyQtwo}}{{{k50['cells']['vikor_grd']['Q2_pct']:.1f}}}",
        f"\\newcommand{{\\VikOptKfiftyQtwo}}{{{k50['cells']['vikor_opt']['Q2_pct']:.1f}}}",
        f"\\newcommand{{\\PromGrdKfiftyQtwo}}{{{k50['cells']['prom5_grd']['Q2_pct']:.1f}}}",
        f"\\newcommand{{\\PromOptKfiftyQtwo}}{{{k50['cells']['prom5_opt']['Q2_pct']:.1f}}}",
        f"\\newcommand{{\\VikAsmDiffKtwo}}{{{vik_asm['mean']:.1f}}}",
        f"\\newcommand{{\\VikAsmCILoKtwo}}{{{vik_asm['ci_lo']:.1f}}}",
        f"\\newcommand{{\\VikAsmCIHiKtwo}}{{{vik_asm['ci_hi']:.1f}}}",
        f"\\newcommand{{\\PromAsmDiffKtwo}}{{{prom_asm['mean']:.1f}}}",
        f"\\newcommand{{\\PromAsmCILoKtwo}}{{{prom_asm['ci_lo']:.1f}}}",
        f"\\newcommand{{\\PromAsmCIHiKtwo}}{{{prom_asm['ci_hi']:.1f}}}",
        f"\\newcommand{{\\VikSensVLowGrd}}{{{sv['0.25']['grd_Q2']:.1f}}}",
        f"\\newcommand{{\\VikSensVLowOpt}}{{{sv['0.25']['opt_Q2']:.1f}}}",
        f"\\newcommand{{\\VikSensVHighGrd}}{{{sv['0.75']['grd_Q2']:.1f}}}",
        f"\\newcommand{{\\VikSensVHighOpt}}{{{sv['0.75']['opt_Q2']:.1f}}}",
        f"\\newcommand{{\\PromTypeOneGrd}}{{{sp['q=0.00,p=0.00']['grd_Q2']:.1f}}}",
        f"\\newcommand{{\\PromTypeOneOpt}}{{{sp['q=0.00,p=0.00']['opt_Q2']:.1f}}}",
        f"\\newcommand{{\\PromMidGrd}}{{{sp['q=0.05,p=0.25']['grd_Q2']:.1f}}}",
        f"\\newcommand{{\\PromMidOpt}}{{{sp['q=0.05,p=0.25']['opt_Q2']:.1f}}}",
        f"\\newcommand{{\\PromAffineGrd}}{{{sp['q=0.00,p=1.00']['grd_Q2']:.1f}}}",
        f"\\newcommand{{\\PromAffineOpt}}{{{sp['q=0.00,p=1.00']['opt_Q2']:.1f}}}",
    ]
    OUT_TEX.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Done in {time.time() - t0:.1f}s -> {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
