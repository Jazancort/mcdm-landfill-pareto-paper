# -*- coding: utf-8 -*-
"""run_k3_ideal_nadir.py — Sensitivity of Q3 (Chebyshev gap) and R (value regret) to Ideal/Nadir PF(w) range at k=3.

Implements R13-PO-06 (DEC-02 option a''):
  Primary pre-specified Q3 and R normalize by global feasible range Lambda_l = max_T F_l - min_T F_l.
  Because T contains extreme low-score portfolios (e.g., perm=0), global Lambda_l stretches the
  denominator and compresses Q3 into 0.05–1.14%.
  For k=3 where exhaustive Pareto enumeration PF(w) is exact, computes exact Pareto Ideal/Nadir ranges:
    Lambda_l^PF = max_{PF(w)} F_l - min_{PF(w)} F_l
    V_range^PF  = max_{PF(w)} V   - min_{PF(w)} V
  across 500 draws at kappa=200 on Fogo (N=389, g=3), Santiago S-T (N=601, g=3), and S-N (N=178, g=4).

Uses two-pass Numba parallel anchor-pruning + exact pairwise frontier check in arbitrary dimension g.

Writes:
  - results/k3_ideal_nadir_sens.json
  - macros/macros_ideal_nadir.tex
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numba as nb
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
    _build_decision_matrix,
    greedy_trio,
    haversine_km,
    impute_nan,
    load_data,
)
from pareto_utils import build_pareto_utils
from run_santiago_mc import (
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
from santiago_numba import opt_trios_multi
from scoring import make_scorers

E1_SHA = "bea05275e85bc6ddbd754c88c0a05c90a568374ff76eacfc8b522750a4aef487"
EPS = 1e-9
OUT_JSON = ROOT / "results" / "k3_ideal_nadir_sens.json"
OUT_TEX = ROOT / "macros" / "macros_ideal_nadir.tex"

CELLS_8 = [
    ("saw", "minmax", "greedy"),
    ("saw", "minmax", "optimal"),
    ("saw", "vector", "greedy"),
    ("saw", "vector", "optimal"),
    ("topsis", "minmax", "greedy"),
    ("topsis", "minmax", "optimal"),
    ("topsis", "vector", "greedy"),
    ("topsis", "vector", "optimal"),
]


def _make_anchor_dirs(g: int) -> np.ndarray:
    rng = np.random.default_rng(12345 + g)
    dirs = np.vstack([
        np.eye(g),
        np.ones((1, g)),
        rng.dirichlet(np.ones(g), size=60),
    ])
    return np.ascontiguousarray(dirs, dtype=np.float64)


@nb.njit(parallel=True, cache=True)
def _trio_objs_nd(f_site, trios):
    t_len = trios.shape[0]
    g = f_site.shape[1]
    out = np.empty((t_len, g), dtype=np.float64)
    for k in nb.prange(t_len):
        i0, i1, i2 = trios[k, 0], trios[k, 1], trios[k, 2]
        for d in range(g):
            out[k, d] = f_site[i0, d] + f_site[i1, d] + f_site[i2, d]
    return out


@nb.njit(parallel=True, cache=True)
def _anchor_prune_nd(f_all, anch_f, eps_strict):
    n = f_all.shape[0]
    m = anch_f.shape[0]
    g = f_all.shape[1]
    keep = np.ones(n, dtype=np.bool_)
    for i in nb.prange(n):
        for j in range(m):
            dom = True
            for d in range(g):
                if anch_f[j, d] < f_all[i, d] + eps_strict:
                    dom = False
                    break
            if dom:
                keep[i] = False
                break
    return keep


@nb.njit(cache=True)
def _exact_pairwise_pf_nd(s_f, eps):
    m = s_f.shape[0]
    g = s_f.shape[1]
    nd = np.ones(m, dtype=np.bool_)
    for i in range(m):
        for j in range(m):
            if i == j:
                continue
            weak = True
            strict = False
            for d in range(g):
                if s_f[j, d] < s_f[i, d] - eps:
                    weak = False
                    break
                if s_f[j, d] > s_f[i, d] + eps:
                    strict = True
            if weak and strict:
                nd[i] = False
                break
    return nd


def fast_exact_pf_max(f_site_max: np.ndarray, trios: np.ndarray, anchor_dirs: np.ndarray, eps: float = EPS):
    """Return exact PF (maximize all g columns) and global feasible ranges R_T, V_max, V_rng_T."""
    f_all = _trio_objs_nd(np.ascontiguousarray(f_site_max, dtype=np.float64), trios)
    r_t = np.maximum(f_all.max(0) - f_all.min(0), 1e-12)
    v_all = f_all.sum(1)
    v_max = float(v_all.max())
    v_rng_t = max(v_max - float(v_all.min()), 1e-12)

    site_anch_scores = np.ascontiguousarray(anchor_dirs @ f_site_max.T, dtype=np.float64)
    anch_idx_uniq = np.unique(opt_trios_multi(site_anch_scores, trios))
    anch_f = np.ascontiguousarray(f_all[anch_idx_uniq], dtype=np.float64)

    keep = _anchor_prune_nd(f_all, anch_f, 1e-8)
    s_f = np.ascontiguousarray(f_all[keep], dtype=np.float64)

    if len(s_f) > 10_000:
        sub_idx = np.unique(np.linspace(0, len(s_f) - 1, 256, dtype=np.int64))
        s_f = np.ascontiguousarray(s_f[_anchor_prune_nd(s_f, np.ascontiguousarray(s_f[sub_idx]), 1e-8)])

    if len(s_f) > 4000:
        top_idx = np.argsort(-s_f.sum(1))[:256]
        s_f = np.ascontiguousarray(s_f[_anchor_prune_nd(s_f, np.ascontiguousarray(s_f[top_idx]), 1e-8)])

    nd_mask = _exact_pairwise_pf_nd(s_f, eps)
    pf = s_f[nd_mask]
    return pf, r_t, v_max, v_rng_t


def _pf_and_global_metrics_fogo(n_draws: int = 500) -> dict:
    t0 = time.perf_counter()
    df_all, _, _ = load_data()
    df_imp = impute_nan(df_all)
    df_via = df_imp[df_imp[COL["protected"]] > 0].copy()
    n = len(df_via)
    col_names = list(AHP_WEIGHTS.keys())
    d_mat = haversine_km(df_via["latitude (degrees)"].values, df_via["longitude (degrees)"].values)
    valid = d_mat >= MIN_DIST_KM
    trios = np.array(
        [(i, j, k) for i in range(n) for j in range(i + 1, n) if valid[i, j]
         for k in range(j + 1, n) if valid[i, k] and valid[j, k]],
        dtype=np.int32,
    )
    compute_objs, _, _ = build_pareto_utils(df_via, col_names, trios, eps=EPS)

    X_via, benefit = _build_decision_matrix(df_via)
    X_adj = X_via.copy()
    for j, b in enumerate(benefit):
        if not b:
            X_adj[:, j] = 1.0 - X_via[:, j]
    norms_via = np.maximum(np.sqrt((X_via ** 2).sum(0)), 1e-12)
    saw_sc, topsis_sc = make_scorers(X_via, X_adj, norms_via, benefit)

    wmat_path = ROOT / "results" / "e1" / "e1_weights_k200.npy"
    assert hashlib.sha256(wmat_path.read_bytes()).hexdigest() == E1_SHA
    W = np.load(wmat_path)
    raw_ref = pd.read_csv(ROOT / "results" / "unified" / "mc_unified_raw.csv")
    anch_dirs = _make_anchor_dirs(3)

    recs = {f"{a}_{nm}_{m}": {"q3_T": [], "q3_PF": [], "r_T": [], "r_PF": []} for a, nm, m in CELLS_8}
    pf_sizes = []
    stretch_ratios = {"l1": [], "l2": [], "l3": [], "v": []}

    for d in range(n_draws):
        w = W[d]
        f1v, f2v, f3v = compute_objs(w)
        f_site_max = np.column_stack([-f1v, -f2v, f3v])
        pf, r_t, _, _ = fast_exact_pf_max(f_site_max, trios, anch_dirs, eps=EPS)

        v_site = (X_adj * w).sum(1)
        const_per_site = v_site - (-f1v - f2v + f3v)
        assert np.ptp(const_per_site) < 1e-12
        v_trio_all = _trio_objs_nd(v_site[:, None], trios)[:, 0]
        v_max = float(v_trio_all.max())
        v_rng_t = max(v_max - float(v_trio_all.min()), 1e-12)
        c3 = 3.0 * float(const_per_site[0])
        v_pf = c3 + pf.sum(1)
        v_rng_pf = max(v_max - float(v_pf.min()), 1e-12)

        pf_sizes.append(len(pf))
        r_pf = np.maximum(pf.max(0) - pf.min(0), 1e-12)
        stretch_ratios["l1"].append(float(r_t[0] / r_pf[0]))
        stretch_ratios["l2"].append(float(r_t[1] / r_pf[1]))
        stretch_ratios["l3"].append(float(r_t[2] / r_pf[2]))
        stretch_ratios["v"].append(v_rng_t / v_rng_pf)

        sub = raw_ref[raw_ref["draw"] == d].set_index(["agg", "norm", "mont"])
        sc_arrs = np.vstack([saw_sc(w, "minmax"), saw_sc(w, "vector"), topsis_sc(w, "minmax"), topsis_sc(w, "vector")])
        opt_idx = opt_trios_multi(np.ascontiguousarray(sc_arrs, dtype=np.float64), trios)
        opt_map = {("saw", "minmax"): trios[int(opt_idx[0])], ("saw", "vector"): trios[int(opt_idx[1])],
                   ("topsis", "minmax"): trios[int(opt_idx[2])], ("topsis", "vector"): trios[int(opt_idx[3])]}
        sc_map = {("saw", "minmax"): sc_arrs[0], ("saw", "vector"): sc_arrs[1],
                  ("topsis", "minmax"): sc_arrs[2], ("topsis", "vector"): sc_arrs[3]}

        for agg, norm, mont in CELLS_8:
            trio = greedy_trio(sc_map[(agg, norm)], d_mat) if mont == "greedy" else opt_map[(agg, norm)]
            i0, i1, i2 = int(trio[0]), int(trio[1]), int(trio[2])
            ft = f_site_max[i0] + f_site_max[i1] + f_site_max[i2]
            vt = float(v_site[i0] + v_site[i1] + v_site[i2])

            gap_t = float(max(0.0, ((pf - ft[None, :]) / r_t[None, :]).min(axis=1).max()))
            gap_pf = float(max(0.0, ((pf - ft[None, :]) / r_pf[None, :]).min(axis=1).max()))

            ref_gap = float(sub.loc[(agg, norm, mont), "gap"])
            assert abs(gap_t - ref_gap) < 1e-6, f"Fogo gap_T mismatch d={d} {agg}/{norm}/{mont}: {gap_t} vs {ref_gap}"

            ck = f"{agg}_{norm}_{mont}"
            recs[ck]["q3_T"].append(gap_t * 100.0)
            recs[ck]["q3_PF"].append(gap_pf * 100.0)
            recs[ck]["r_T"].append(max(0.0, (v_max - vt) / v_rng_t) * 100.0)
            recs[ck]["r_PF"].append(max(0.0, (v_max - vt) / v_rng_pf) * 100.0)

        if (d + 1) % 100 == 0:
            print(f"  [Fogo ideal/nadir] {d+1}/{n_draws} ({time.perf_counter()-t0:.1f}s, mean_pf={np.mean(pf_sizes):.1f})", flush=True)

    return _summarize_branch("Fogo_k3", recs, pf_sizes, stretch_ratios, time.perf_counter() - t0)


def _pf_and_global_metrics_santiago(branch_key: str, n_draws: int = 500) -> dict:
    t0 = time.perf_counter()
    data = load_branch_data(branch_key)
    trios = data["trios"]
    X_mm = data["X_mm"]
    rho_j = data["rho_j"]
    d_mat = data["D"]
    groups = ST_GROUPS if branch_key == "ST" else SN_GROUPS
    g_dim = len(groups)
    w0 = ST_W0 if branch_key == "ST" else SN_W0
    A_ones = np.ones(len(w0), dtype=np.float64)
    anch_dirs = _make_anchor_dirs(g_dim)

    rng_st, rng_sn = get_branch_rngs(200)
    rng = rng_st if branch_key == "ST" else rng_sn
    W = np.array([rng.dirichlet(200.0 * w0) for _ in range(n_draws)], dtype=np.float64)
    saw_mm, saw_vec, top_mm, top_vec = make_santiago_scorers(X_mm, rho_j)

    recs = {f"{a}_{nm}_{m}": {"q3_T": [], "q3_PF": [], "r_T": [], "r_PF": []} for a, nm, m in CELLS_8}
    pf_sizes = []
    stretch_ratios = {f"l{d+1}": [] for d in range(g_dim)}
    stretch_ratios["v"] = []

    for d in range(n_draws):
        w = W[d]
        f_site = compute_group_objectives(X_mm, w, A_ones, groups)
        pf, r_t, v_max, v_rng_t = fast_exact_pf_max(f_site, trios, anch_dirs, eps=EPS)

        pf_sizes.append(len(pf))
        r_pf = np.maximum(pf.max(0) - pf.min(0), 1e-12)
        v_rng_pf = max(v_max - float(pf.sum(1).min()), 1e-12)

        for gi in range(g_dim):
            stretch_ratios[f"l{gi+1}"].append(float(r_t[gi] / r_pf[gi]))
        stretch_ratios["v"].append(v_rng_t / v_rng_pf)

        sc_arrs = np.vstack([saw_mm(w), saw_vec(w), top_mm(w), top_vec(w)])
        opt_idx = opt_trios_multi(np.ascontiguousarray(sc_arrs, dtype=np.float64), trios)
        opt_map = {("saw", "minmax"): trios[int(opt_idx[0])], ("saw", "vector"): trios[int(opt_idx[1])],
                   ("topsis", "minmax"): trios[int(opt_idx[2])], ("topsis", "vector"): trios[int(opt_idx[3])]}
        sc_map = {("saw", "minmax"): sc_arrs[0], ("saw", "vector"): sc_arrs[1],
                  ("topsis", "minmax"): sc_arrs[2], ("topsis", "vector"): sc_arrs[3]}

        for agg, norm, mont in CELLS_8:
            trio = greedy_selector(sc_map[(agg, norm)], d_mat) if mont == "greedy" else opt_map[(agg, norm)]
            i0, i1, i2 = int(trio[0]), int(trio[1]), int(trio[2])
            ft = f_site[i0] + f_site[i1] + f_site[i2]
            vt = float(ft.sum())

            gap_t = float(max(0.0, ((pf - ft[None, :]) / r_t[None, :]).min(axis=1).max()))
            gap_pf = float(max(0.0, ((pf - ft[None, :]) / r_pf[None, :]).min(axis=1).max()))

            ck = f"{agg}_{norm}_{mont}"
            recs[ck]["q3_T"].append(gap_t * 100.0)
            recs[ck]["q3_PF"].append(gap_pf * 100.0)
            recs[ck]["r_T"].append(max(0.0, (v_max - vt) / v_rng_t) * 100.0)
            recs[ck]["r_PF"].append(max(0.0, (v_max - vt) / v_rng_pf) * 100.0)

        if (d + 1) % 100 == 0:
            print(f"  [{branch_key} ideal/nadir] {d+1}/{n_draws} ({time.perf_counter()-t0:.1f}s, mean_pf={np.mean(pf_sizes):.1f})", flush=True)

    return _summarize_branch(f"Santiago_{branch_key}_k3", recs, pf_sizes, stretch_ratios, time.perf_counter() - t0)


def _summarize_branch(name: str, recs: dict, pf_sizes: list[int], stretch: dict, elapsed_s: float) -> dict:
    cells = {}
    for ck, d in recs.items():
        q3_t = np.asarray(d["q3_T"], dtype=float)
        q3_pf = np.asarray(d["q3_PF"], dtype=float)
        r_t = np.asarray(d["r_T"], dtype=float)
        r_pf = np.asarray(d["r_PF"], dtype=float)
        cells[ck] = {
            "q3_T_pp": round(float(q3_t.mean()), 2),
            "q3_PF_pp": round(float(q3_pf.mean()), 2),
            "q3_ratio_PF_over_T": round(float(q3_pf.mean() / max(q3_t.mean(), 1e-12)), 2) if q3_t.mean() > 1e-9 else None,
            "r_T_pp": round(float(r_t.mean()), 2),
            "r_PF_pp": round(float(r_pf.mean()), 2),
            "r_ratio_PF_over_T": round(float(r_pf.mean() / max(r_t.mean(), 1e-12)), 2) if r_t.mean() > 1e-9 else None,
        }
    return {
        "instance": name,
        "mean_pf_size": round(float(np.mean(pf_sizes)), 1),
        "median_pf_size": round(float(np.median(pf_sizes)), 1),
        "mean_range_ratio_T_over_PF": {k: round(float(np.mean(v)), 2) for k, v in stretch.items()},
        "cells": cells,
        "elapsed_s": round(elapsed_s, 2),
    }


def main() -> None:
    out = {
        "Fogo": _pf_and_global_metrics_fogo(),
        "ST": _pf_and_global_metrics_santiago("ST"),
        "SN": _pf_and_global_metrics_santiago("SN"),
    }
    OUT_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")

    fg = out["Fogo"]["cells"]
    lines = [
        "% AUTO-GENERATED by scripts/run_k3_ideal_nadir.py -- DO NOT EDIT BY HAND",
        "% Source: results/k3_ideal_nadir_sens.json (Ideal/Nadir PF(w) range normalization sensitivity at k=3)",
        f"\\newcommand{{\\FogoMeanPfSize}}{{{out['Fogo']['mean_pf_size']:.1f}}}",
        f"\\newcommand{{\\FogoStretchFone}}{{{out['Fogo']['mean_range_ratio_T_over_PF']['l1']:.2f}}}",
        f"\\newcommand{{\\FogoStretchV}}{{{out['Fogo']['mean_range_ratio_T_over_PF']['v']:.2f}}}",
    ]
    for cname, label in [
        ("saw_minmax_greedy", "SAWmmGrd"),
        ("saw_vector_greedy", "SAWvecGrd"),
        ("saw_vector_optimal", "SAWvecOpt"),
        ("topsis_minmax_greedy", "TOPmmGrd"),
        ("topsis_minmax_optimal", "TOPmmOpt"),
        ("topsis_vector_greedy", "TOPvecGrd"),
        ("topsis_vector_optimal", "TOPvecOpt"),
    ]:
        c = fg[cname]
        lines += [
            f"\\newcommand{{\\IdNadFogo{label}QthreeT}}{{{c['q3_T_pp']:.2f}}}",
            f"\\newcommand{{\\IdNadFogo{label}QthreePF}}{{{c['q3_PF_pp']:.2f}}}",
            f"\\newcommand{{\\IdNadFogo{label}RT}}{{{c['r_T_pp']:.2f}}}",
            f"\\newcommand{{\\IdNadFogo{label}RPF}}{{{c['r_PF_pp']:.2f}}}",
        ]
    st = out["ST"]["cells"]
    for cname, label in [
        ("topsis_vector_greedy", "TOPvecGrd"),
        ("topsis_vector_optimal", "TOPvecOpt"),
    ]:
        c = st[cname]
        lines += [
            f"\\newcommand{{\\IdNadST{label}QthreeT}}{{{c['q3_T_pp']:.2f}}}",
            f"\\newcommand{{\\IdNadST{label}QthreePF}}{{{c['q3_PF_pp']:.2f}}}",
        ]
    OUT_TEX.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2), flush=True)


if __name__ == "__main__":
    main()
