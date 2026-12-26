# -*- coding: utf-8 -*-
"""run_e8_highk.py — E8 High-Cardinality Factorial (k > 3) via Benson (1978) Efficiency MILP.

Implements PRESPEC_E8_HIGHK.md (DEC-02 option a''):
  1. Validates Benson (1978) efficiency MILP + Minimax Gap MILP against the exact exhaustive
     181-trio Pareto frontier on Fogo k=3 (mc_unified_raw.csv, kappa=200, seed 42).
  2. Runs full 8-cell factorial (SAW/TOPSIS x mm/vec x greedy/opt, Convention A, kappa=200, 500 draws):
     - Fogo (d_min = 5 km) at k = 5 and k = 10
     - Fogo (d_min = 10 km) at k = 5 (optimal 4 cells + greedy infeasibility rate)
     - Santiago S-T (d_min = 10 km) at k = 5 (seed 17 from run_santiago_mc.py)

Uses pure binary Benson reduction (eliminating explicit slack columns d_1..d_3 since
max sum d_l is equivalent to max (-F1 - F2 + F3) + const over {F1<=ft1, F2<=ft2, F3>=ft3})
and parallel HiGHS workers (threads=1 per worker).

Writes:
  - results/e8/e8_highk_summary.json
  - results/e8/e8_highk_draws.csv
  - macros/macros_e8.tex
"""
import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix, hstack, vstack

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
    COST,
    F1_CRIT,
    F2_CRIT,
    F3_CRIT,
    INV,
    _build_decision_matrix,
    _norm,
    haversine_km,
    impute_nan,
    load_data,
)
from run_milp_benchmark import _build_clique_matrix, build_maximal_clique_cover
from run_santiago_mc import (
    ST_GROUPS,
    ST_W0,
    compute_group_objectives,
    get_branch_rngs,
    load_branch_data,
    make_santiago_scorers,
)
from scoring import make_scorers

E1_SHA = "bea05275e85bc6ddbd754c88c0a05c90a568374ff76eacfc8b522750a4aef487"
EPS = 1e-9
RHS_SLACK = 1e-12
B_BOOT = 2000
BOOT_SEED = 42
import warnings
MILP_OPTS = {"mip_rel_gap": 0.0, "threads": 1, "presolve": True}
warnings.filterwarnings("ignore", message="Unrecognized options detected", category=RuntimeWarning)

OUT_DIR = ROOT / "results" / "e8"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_JSON = OUT_DIR / "e8_highk_summary.json"
OUT_CSV = OUT_DIR / "e8_highk_draws.csv"
OUT_TEX = ROOT / "macros" / "macros_e8.tex"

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


def greedy_k(scores: np.ndarray, d_mat: np.ndarray, dmin: float, k: int) -> tuple[int, ...] | None:
    """Sequential greedy k-selection respecting pairwise distance >= dmin. Returns None if deadlocked."""
    order = np.argsort(-scores, kind="mergesort")
    chosen: list[int] = []
    for idx in order:
        ii = int(idx)
        if all(d_mat[ii, c] >= dmin for c in chosen):
            chosen.append(ii)
            if len(chosen) == k:
                return tuple(sorted(chosen))
    return None


def optimal_k(scores: np.ndarray, a_clq: csc_matrix, n_clq: int, k: int) -> tuple[int, ...]:
    """Exact optimal k-portfolio via maximal-clique MILP."""
    n = len(scores)
    lb = np.concatenate([[float(k)], np.full(n_clq, -np.inf)])
    ub = np.concatenate([[float(k)], np.ones(n_clq, dtype=np.float64)])
    res = milp(
        c=-scores.astype(np.float64),
        integrality=np.ones(n, dtype=int),
        bounds=Bounds(0.0, 1.0),
        constraints=LinearConstraint(a_clq, lb, ub),
        options=MILP_OPTS,
    )
    assert res.success, f"optimal_k MILP failed (k={k}): {res.message}"
    chosen = tuple(int(i) for i in np.where(np.round(res.x) > 0.5)[0])
    assert len(chosen) == k
    return chosen


def compute_lambda_bounds(
    f1v: np.ndarray, f2v: np.ndarray, f3v: np.ndarray, a_clq: csc_matrix, n_clq: int, k: int
) -> tuple[float, float, float]:
    """Compute exact feasible objective ranges Lambda_l = max_T F_l - min_T F_l via 6 MILPs."""
    n = len(f1v)
    lb = np.concatenate([[float(k)], np.full(n_clq, -np.inf)])
    ub = np.concatenate([[float(k)], np.ones(n_clq, dtype=np.float64)])
    cons = LinearConstraint(a_clq, lb, ub)
    bounds = Bounds(0.0, 1.0)
    integ = np.ones(n, dtype=int)
    ranges = []
    for fv in (f1v, f2v, f3v):
        res_min = milp(c=fv, integrality=integ, bounds=bounds, constraints=cons, options=MILP_OPTS)
        res_max = milp(c=-fv, integrality=integ, bounds=bounds, constraints=cons, options=MILP_OPTS)
        assert res_min.success and res_max.success
        lo = float(fv @ np.round(res_min.x))
        hi = float(fv @ np.round(res_max.x))
        ranges.append(max(hi - lo, 1e-12))
    return float(ranges[0]), float(ranges[1]), float(ranges[2])


def benson_efficiency_milp(
    ft1: float,
    ft2: float,
    ft3: float,
    f1v: np.ndarray,
    f2v: np.ndarray,
    f3v: np.ndarray,
    a_clq: csc_matrix,
    n_clq: int,
    k: int,
    tol: float = EPS,
) -> tuple[int, float]:
    """Pure binary Benson (1978) Pareto-efficiency MILP.

    Solves min (f1 + f2 - f3) @ x s.t. F1(x) <= ft1, F2(x) <= ft2, -F3(x) <= -ft3, clique cuts.
    At optimum, slack_sum = (ft1 + ft2 - ft3) - min_obj = max(delta_1 + delta_2 + delta_3).
    """
    n = len(f1v)
    obj_rows = np.vstack([f1v, f2v, -f3v])
    a_full = vstack([a_clq, csc_matrix(obj_rows)], format="csc")
    lb = np.concatenate([[float(k)], np.full(n_clq, -np.inf), [-np.inf, -np.inf, -np.inf]])
    ub = np.concatenate([[float(k)], np.ones(n_clq, dtype=np.float64),
                         [ft1 + RHS_SLACK, ft2 + RHS_SLACK, -ft3 + RHS_SLACK]])
    c_vec = f1v + f2v - f3v
    res = milp(
        c=c_vec,
        integrality=np.ones(n, dtype=int),
        bounds=Bounds(0.0, 1.0),
        constraints=LinearConstraint(a_full, lb, ub),
        options=MILP_OPTS,
    )
    assert res.success, f"Benson MILP failed: {res.message}"
    slack_sum = float(max(0.0, (ft1 + ft2 - ft3) - float(res.fun)))
    q2 = 0 if slack_sum > tol else 1
    return q2, slack_sum


def minimax_gap_milp(
    ft1: float,
    ft2: float,
    ft3: float,
    f1v: np.ndarray,
    f2v: np.ndarray,
    f3v: np.ndarray,
    r1: float,
    r2: float,
    r3: float,
    a_clq: csc_matrix,
    n_clq: int,
    k: int,
) -> float:
    """Exact Chebyshev minimax dominance gap eq:gap via single MILP over T_k."""
    n = len(f1v)
    zero1 = csc_matrix((1 + n_clq, 1), dtype=np.float64)
    top = hstack([a_clq, zero1], format="csc")

    obj_rows = np.zeros((3, n + 1), dtype=np.float64)
    obj_rows[0, :n] = f1v
    obj_rows[0, n] = r1
    obj_rows[1, :n] = f2v
    obj_rows[1, n] = r2
    obj_rows[2, :n] = -f3v
    obj_rows[2, n] = r3
    a_full = vstack([top, csc_matrix(obj_rows)], format="csc")

    lb = np.concatenate([[float(k)], np.full(n_clq, -np.inf), [-np.inf, -np.inf, -np.inf]])
    ub = np.concatenate([[float(k)], np.ones(n_clq, dtype=np.float64), [ft1, ft2, -ft3]])
    c_vec = np.concatenate([np.zeros(n, dtype=np.float64), np.array([-1.0])])
    integ = np.concatenate([np.ones(n, dtype=int), np.zeros(1, dtype=int)])
    b_lo = np.zeros(n + 1, dtype=np.float64)
    b_hi = np.concatenate([np.ones(n, dtype=np.float64), np.array([1.0])])

    res = milp(
        c=c_vec, integrality=integ, bounds=Bounds(b_lo, b_hi),
        constraints=LinearConstraint(a_full, lb, ub), options=MILP_OPTS,
    )
    assert res.success, f"Minimax gap MILP failed: {res.message}"
    x_sel = np.round(res.x[:n]) > 0.5
    d1 = (ft1 - float(f1v[x_sel].sum())) / r1
    d2 = (ft2 - float(f2v[x_sel].sum())) / r2
    d3 = (float(f3v[x_sel].sum()) - ft3) / r3
    return float(max(0.0, min(d1, d2, d3)))


def fogo_site_objs_fn(df_via: pd.DataFrame, col_names: list[str]):
    """Pre-compute normalized criterion matrix on df_via for fast per-draw f1v, f2v, f3v."""
    n = len(df_via)
    crit_cols = np.zeros((n, len(col_names)), dtype=np.float64)
    group_ids = []
    for j, k in enumerate(col_names):
        x = df_via[COL[k]].values.astype(np.float64)
        if k == "aspect":
            c = np.where((x >= 90.0) & (x <= 180.0), 0.0, 1.0)
        elif k in INV:
            c = 1.0 - _norm(x, x)
        elif k in COST:
            c = _norm(x, x)
        else:
            c = _norm(x, x)
        crit_cols[:, j] = c
        if k in F1_CRIT:
            group_ids.append(0)
        elif k in F2_CRIT:
            group_ids.append(1)
        else:
            group_ids.append(2)
    gid = np.array(group_ids)

    def _objs(w: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        wc = crit_cols * w
        return wc[:, gid == 0].sum(1), wc[:, gid == 1].sum(1), wc[:, gid == 2].sum(1)

    return _objs


# ── Worker state for ProcessPoolExecutor ─────────────────────────────────────
_WORKER_CTX: dict = {}


def _init_worker(ctx: dict) -> None:
    global _WORKER_CTX
    _WORKER_CTX = ctx
    if ctx["mode"] == "fogo":
        _WORKER_CTX["scorers"] = make_scorers(ctx["X_via"], ctx["X_adj"], ctx["norms_via"], ctx["benefit"])
    else:
        _WORKER_CTX["scorers"] = make_santiago_scorers(ctx["X_mm"], ctx["rho_j"])


def _eval_draw_worker(d: int) -> list[dict]:
    ctx = _WORKER_CTX
    w = ctx["W"][d]
    d_mat = ctx["d_mat"]
    d_min = ctx["d_min"]
    k = ctx["k"]
    a_clq = ctx["a_clq"]
    n_clq = ctx["n_clq"]
    cells = ctx["cells"]
    label = ctx["label"]
    compute_gap = ctx["compute_gap"]

    # Objectives
    if ctx["mode"] == "fogo":
        wc = ctx["crit_cols"] * w
        gid = ctx["gid"]
        f1v, f2v, f3v = wc[:, gid == 0].sum(1), wc[:, gid == 1].sum(1), wc[:, gid == 2].sum(1)
        saw_sc, topsis_sc = ctx["scorers"]
        def _score(agg, norm):
            return saw_sc(w, norm) if agg == "saw" else topsis_sc(w, norm)
    else:
        # Santiago compute_group_objectives outputs ALL 3 groups as benefit (higher=better).
        # Benson MILP assumes f1,f2 cost (lower=better) and f3 benefit (higher=better), so negate G1,G2.
        F_site = compute_group_objectives(ctx["X_mm"], w, ctx["A_ones"], ST_GROUPS)
        f1v, f2v, f3v = -F_site[:, 0], -F_site[:, 1], F_site[:, 2]
        saw_mm, saw_vec, top_mm, top_vec = ctx["scorers"]
        def _score(agg, norm):
            if agg == "saw":
                return saw_mm(w) if norm == "minmax" else saw_vec(w)
            return top_mm(w) if norm == "minmax" else top_vec(w)

    # First select portfolios & test efficiency via Benson MILP (caching unique portfolios)
    selected = {}
    q2_cache = {}
    dom_ports = []
    for agg, norm, mont in cells:
        sc = _score(agg, norm)
        port = greedy_k(sc, d_mat, d_min, k) if mont == "greedy" else optimal_k(sc, a_clq, n_clq, k)
        selected[(agg, norm, mont)] = port
        if port is not None and port not in q2_cache:
            ft1 = float(f1v[list(port)].sum())
            ft2 = float(f2v[list(port)].sum())
            ft3 = float(f3v[list(port)].sum())
            q2, _ = benson_efficiency_milp(ft1, ft2, ft3, f1v, f2v, f3v, a_clq, n_clq, k)
            q2_cache[port] = (q2, ft1, ft2, ft3)
            if q2 == 0:
                dom_ports.append(port)

    # Lazy Lambda computation ONLY if compute_gap and at least one dominated portfolio in draw
    gap_cache = {}
    if compute_gap and dom_ports:
        r1, r2, r3 = compute_lambda_bounds(f1v, f2v, f3v, a_clq, n_clq, k)
        for port in dom_ports:
            _, ft1, ft2, ft3 = q2_cache[port]
            gap_cache[port] = minimax_gap_milp(ft1, ft2, ft3, f1v, f2v, f3v, r1, r2, r3, a_clq, n_clq, k)

    rows = []
    for agg, norm, mont in cells:
        port = selected[(agg, norm, mont)]
        if port is None:
            rows.append({
                "scenario": label, "d_min": d_min, "k": k, "draw": d,
                "agg": agg, "norm": norm, "mont": mont,
                "feasible": 0, "q2": 0, "gap": np.nan,
            })
        else:
            q2 = q2_cache[port][0]
            gap = (0.0 if q2 == 1 else gap_cache[port]) if compute_gap else np.nan
            rows.append({
                "scenario": label, "d_min": d_min, "k": k, "draw": d,
                "agg": agg, "norm": norm, "mont": mont,
                "feasible": 1, "q2": q2, "gap": gap,
            })
    return rows


def validate_fogo_k3(n_check_draws: int = 50) -> dict:
    """Validate pure-binary Benson MILP + minimax gap MILP 100% against mc_unified_raw.csv on Fogo k=3."""
    t0 = time.perf_counter()
    df_all, _, _ = load_data()
    df_imp = impute_nan(df_all)
    df_via = df_imp[df_imp[COL["protected"]] > 0].copy()
    n = len(df_via)
    col_names = list(AHP_WEIGHTS.keys())
    d_mat = haversine_km(df_via["latitude (degrees)"].values, df_via["longitude (degrees)"].values)
    cliques, _ = build_maximal_clique_cover(d_mat, 10.0)
    a_clq, n_clq = _build_clique_matrix(n, cliques)
    objs_fn = fogo_site_objs_fn(df_via, col_names)

    wmat_path = ROOT / "results" / "e1" / "e1_weights_k200.npy"
    assert hashlib.sha256(wmat_path.read_bytes()).hexdigest() == E1_SHA
    W = np.load(wmat_path)
    raw200 = pd.read_csv(ROOT / "results" / "unified" / "mc_unified_raw.csv")

    X_via, benefit = _build_decision_matrix(df_via)
    X_adj = X_via.copy()
    for j, b in enumerate(benefit):
        if not b:
            X_adj[:, j] = 1.0 - X_via[:, j]
    norms_via = np.maximum(np.sqrt((X_via ** 2).sum(0)), 1e-12)
    saw_sc, topsis_sc = make_scorers(X_via, X_adj, norms_via, benefit)

    n_checked = 0
    max_gap_diff = 0.0
    for d in range(n_check_draws):
        w = W[d]
        f1v, f2v, f3v = objs_fn(w)
        sub = raw200[raw200["draw"] == d].set_index(["agg", "norm", "mont"])
        b_cache = {}
        r_bounds = None

        for agg, norm, mont in CELLS_8:
            sc = saw_sc(w, norm) if agg == "saw" else topsis_sc(w, norm)
            trio = greedy_k(sc, d_mat, 10.0, 3) if mont == "greedy" else optimal_k(sc, a_clq, n_clq, 3)
            assert trio is not None
            row = sub.loc[(agg, norm, mont)]
            ref_trio = (int(row["i0"]), int(row["i1"]), int(row["i2"]))
            assert tuple(sorted(trio)) == tuple(sorted(ref_trio))

            if trio not in b_cache:
                ft1 = float(f1v[list(trio)].sum())
                ft2 = float(f2v[list(trio)].sum())
                ft3 = float(f3v[list(trio)].sum())
                q2_milp, slack = benson_efficiency_milp(ft1, ft2, ft3, f1v, f2v, f3v, a_clq, n_clq, k=3)
                if q2_milp == 0:
                    if r_bounds is None:
                        r_bounds = compute_lambda_bounds(f1v, f2v, f3v, a_clq, n_clq, k=3)
                    gap_milp = minimax_gap_milp(ft1, ft2, ft3, f1v, f2v, f3v, *r_bounds, a_clq, n_clq, k=3)
                else:
                    gap_milp = 0.0
                b_cache[trio] = (q2_milp, slack, gap_milp)

            q2_milp, slack, gap_milp = b_cache[trio]
            q2_ref = int(row["nd_Q2Ap"])
            assert q2_milp == q2_ref, (
                f"Q2 mismatch draw={d} {agg}/{norm}/{mont}: milp={q2_milp} (slack={slack:.3e}) vs ref={q2_ref}"
            )
            diff = abs(gap_milp - float(row["gap"]))
            max_gap_diff = max(max_gap_diff, diff)
            assert diff < 1e-8, f"Gap mismatch draw={d} {agg}/{norm}/{mont}: {gap_milp} vs {row['gap']}"
            n_checked += 1

    dt = time.perf_counter() - t0
    print(f"[Gate E8-V] Fogo k=3 Benson+Gap validated: {n_checked}/{n_check_draws*8} exact match, max_gap_diff={max_gap_diff:.2e} ({dt:.1f}s)", flush=True)
    return {"n_validate_draws": int(n_check_draws), "n_checked": n_checked, "max_gap_diff": max_gap_diff, "elapsed_s": round(dt, 2)}


def _run_parallel_scenario(ctx: dict, n_draws: int, n_workers: int) -> pd.DataFrame:
    t0 = time.perf_counter()
    label = ctx["label"]
    all_rows = []
    with ProcessPoolExecutor(max_workers=n_workers, initializer=_init_worker, initargs=(ctx,)) as pool:
        for i, draw_rows in enumerate(pool.map(_eval_draw_worker, range(n_draws), chunksize=5), start=1):
            all_rows.extend(draw_rows)
            if i % 100 == 0 or i == n_draws:
                print(f"  [{label}] draw {i:3d}/{n_draws} ({time.perf_counter()-t0:.1f}s)", flush=True)
    return pd.DataFrame(all_rows)


def _boot_ci(diff_pp: np.ndarray) -> dict:
    rng = np.random.default_rng(BOOT_SEED)
    boots = np.array([rng.choice(diff_pp, size=len(diff_pp), replace=True).mean() for _ in range(B_BOOT)])
    obs = float(diff_pp.mean())
    lo = float(np.percentile(boots, 2.5))
    hi = float(np.percentile(boots, 97.5))
    p_two = 2.0 * min(float((boots <= 0.0).mean()), float((boots >= 0.0).mean()))
    p_two = max(min(p_two, 1.0), 1.0 / B_BOOT)
    return {"mean": round(obs, 2), "ci_lo": round(lo, 1), "ci_hi": round(hi, 1), "p_two": round(p_two, 4)}


def summarize_scenario(df_sc: pd.DataFrame) -> dict:
    label = str(df_sc["scenario"].iloc[0])
    out = {
        "scenario": label,
        "d_min_km": float(df_sc["d_min"].iloc[0]),
        "k": int(df_sc["k"].iloc[0]),
        "n_draws": int(df_sc["draw"].nunique()),
        "cells": {},
        "contrasts": {},
    }
    for (agg, norm, mont), sub in df_sc.groupby(["agg", "norm", "mont"]):
        cname = f"{agg}_{norm}_{mont}"
        n_feas = int(sub["feasible"].sum())
        n_tot = len(sub)
        q2_pct = round(float(sub["q2"].mean() * 100.0), 1)
        q3_pct = round(float(sub["gap"].dropna().mean() * 100.0), 3) if sub["gap"].notna().any() else None
        out["cells"][cname] = {
            "q2_pct": q2_pct,
            "q3_gap_pct": q3_pct,
            "feasible_draws": n_feas,
            "total_draws": n_tot,
            "infeasible_pct": round(100.0 * (n_tot - n_feas) / n_tot, 1),
        }

    pv = df_sc.pivot_table(index="draw", columns=["agg", "norm", "mont"], values="q2")
    if all(c in pv.columns for c in CELLS_8):
        def _c(a, n, m):
            return pv[(a, n, m)].values.astype(float)

        contrasts = {
            "H1_SAW_norm_grd": (_c("saw", "minmax", "greedy") - _c("saw", "vector", "greedy")) * 100.0,
            "Norm_greedy_pooled": 0.5 * ((_c("saw", "minmax", "greedy") + _c("topsis", "minmax", "greedy"))
                                         - (_c("saw", "vector", "greedy") + _c("topsis", "vector", "greedy"))) * 100.0,
            "Norm_optimal_pooled": 0.5 * ((_c("saw", "minmax", "optimal") + _c("topsis", "minmax", "optimal"))
                                          - (_c("saw", "vector", "optimal") + _c("topsis", "vector", "optimal"))) * 100.0,
            "H3_TOPSIS_vec_asm": (_c("topsis", "vector", "optimal") - _c("topsis", "vector", "greedy")) * 100.0,
            "SAW_vec_asm": (_c("saw", "vector", "optimal") - _c("saw", "vector", "greedy")) * 100.0,
            "Agg_pooled3": (1.0 / 3.0) * (
                (_c("saw", "minmax", "greedy") - _c("topsis", "minmax", "greedy"))
                + (_c("saw", "vector", "greedy") - _c("topsis", "vector", "greedy"))
                + (_c("saw", "vector", "optimal") - _c("topsis", "vector", "optimal"))
            ) * 100.0,
        }
        for k_name, arr in contrasts.items():
            out["contrasts"][k_name] = _boot_ci(arr)
    return out


def measure_fogo_d10_greedy_infeasibility(df_via, d_mat, W, saw_sc, topsis_sc, k: int, n_draws: int) -> dict:
    infeas = {"saw_minmax": 0, "saw_vector": 0, "topsis_minmax": 0, "topsis_vector": 0}
    for d in range(n_draws):
        w = W[d]
        for agg, norm in [("saw", "minmax"), ("saw", "vector"), ("topsis", "minmax"), ("topsis", "vector")]:
            sc = saw_sc(w, norm) if agg == "saw" else topsis_sc(w, norm)
            if greedy_k(sc, d_mat, 10.0, k) is None:
                infeas[f"{agg}_{norm}"] += 1
    return {cell: {"infeasible_draws": cnt, "total_draws": n_draws, "infeasible_pct": round(100.0 * cnt / n_draws, 1)}
            for cell, cnt in infeas.items()}


def _write_e8_macros(summary: dict, n_draws: int) -> None:
    val_res = summary["gate_validation_k3"]
    s_d5_5 = summary["scenarios"]["Fogo_d5_k5"]
    s_d5_10 = summary["scenarios"]["Fogo_d5_k10"]
    s_d10_5 = summary["scenarios"]["Fogo_d10_k5_opt"]
    s_st_5 = summary["scenarios"]["Santiago_ST_d10_k5"]
    fogo_d10_grd_infeas = summary["fogo_d10_k5_greedy_infeasibility"]

    lines = [
        "% AUTO-GENERATED by scripts/run_e8_highk.py -- DO NOT EDIT BY HAND",
        "% Source: results/e8/e8_highk_summary.json (PRESPEC_E8_HIGHK, Benson 1978 MILP)",
        f"\\newcommand{{\\EeightValDraws}}{{{val_res.get('n_validate_draws', val_res['n_checked'] // 8)}}}",
        f"\\newcommand{{\\EeightValChecked}}{{{val_res['n_checked']}}}",
        f"\\newcommand{{\\EeightDraws}}{{{n_draws}}}",
    ]
    for prefix, sc in [("EeightFogoDfiveKfive", s_d5_5), ("EeightFogoDfiveKten", s_d5_10), ("EeightSTfive", s_st_5)]:
        for cname, cdict in sc["cells"].items():
            tag = "".join(p.capitalize() for p in cname.split("_"))
            lines.append(f"\\newcommand{{\\{prefix}{tag}Qtwo}}{{{cdict['q2_pct']:.1f}}}")
            if cdict["q3_gap_pct"] is not None:
                lines.append(f"\\newcommand{{\\{prefix}{tag}Gap}}{{{cdict['q3_gap_pct']:.2f}}}")
        h1 = sc["contrasts"].get("H1_SAW_norm_grd")
        if h1:
            lines.append(f"\\newcommand{{\\{prefix}SawNormGrdMean}}{{{h1['mean']:.1f}}}")
            lines.append(f"\\newcommand{{\\{prefix}SawNormGrdLo}}{{{h1['ci_lo']:.1f}}}")
            lines.append(f"\\newcommand{{\\{prefix}SawNormGrdHi}}{{{h1['ci_hi']:.1f}}}")
        h3 = sc["contrasts"].get("H3_TOPSIS_vec_asm")
        if h3:
            lines.append(f"\\newcommand{{\\{prefix}TopVecAsmMean}}{{{h3['mean']:.1f}}}")
            lines.append(f"\\newcommand{{\\{prefix}TopVecAsmLo}}{{{h3['ci_lo']:.1f}}}")
            lines.append(f"\\newcommand{{\\{prefix}TopVecAsmHi}}{{{h3['ci_hi']:.1f}}}")
    for cname, cdict in s_d10_5["cells"].items():
        tag = "".join(p.capitalize() for p in cname.split("_"))
        lines.append(f"\\newcommand{{\\EeightFogoDtenKfive{tag}Qtwo}}{{{cdict['q2_pct']:.1f}}}")
        if cdict["q3_gap_pct"] is not None:
            lines.append(f"\\newcommand{{\\EeightFogoDtenKfive{tag}Gap}}{{{cdict['q3_gap_pct']:.2f}}}")
    for cname, idict in fogo_d10_grd_infeas.items():
        tag = "".join(p.capitalize() for p in cname.split("_"))
        lines.append(f"\\newcommand{{\\EeightFogoDtenKfive{tag}GrdInfeas}}{{{idict['infeasible_pct']:.1f}}}")

    # Contrast: SAW/vec opt minus grd reversal recovery at k=5 and k=10 (Fogo d5)
    for prefix, sc in [("EeightFogoDfiveKfive", s_d5_5), ("EeightFogoDfiveKten", s_d5_10)]:
        sv = sc["contrasts"].get("SAW_vec_asm")
        if sv:
            lines.append(f"\\newcommand{{\\{prefix}SawVecAsmMean}}{{{sv['mean']:.1f}}}")
            lines.append(f"\\newcommand{{\\{prefix}SawVecAsmLo}}{{{sv['ci_lo']:.1f}}}")
            lines.append(f"\\newcommand{{\\{prefix}SawVecAsmHi}}{{{sv['ci_hi']:.1f}}}")

    OUT_TEX.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--validate-draws", type=int, default=50, help="Fogo k=3 draws to validate against mc_unified_raw.csv")
    parser.add_argument("--draws", type=int, default=500, help="MC draws for E8 scenarios (500 canonical)")
    parser.add_argument("--workers", type=int, default=min(10, os.cpu_count() or 4), help="Parallel HiGHS workers")
    parser.add_argument("--validate-only", action="store_true", help="Run Gate E8-V only")
    parser.add_argument("--update-val-only", action="store_true", help="Run Gate E8-V and update gate_validation_k3 in summary/macros")
    parser.add_argument("--no-gap", action="store_true", help="Skip Minimax Gap MILPs (debug only)")
    args = parser.parse_args()

    t_start = time.perf_counter()
    val_res = validate_fogo_k3(n_check_draws=args.validate_draws)
    if args.update_val_only and OUT_JSON.exists():
        summary = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        summary["gate_validation_k3"] = val_res
        OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        _write_e8_macros(summary, summary["scenarios"]["Fogo_d5_k5"]["n_draws"])
        print(f"Updated gate_validation_k3 ({val_res['n_validate_draws']} draws / {val_res['n_checked']} cell-draws) and {OUT_TEX}")
        return
    if args.validate_only:
        return

    compute_gap = not args.no_gap
    opt_only_4 = [("saw", "minmax", "optimal"), ("saw", "vector", "optimal"),
                  ("topsis", "minmax", "optimal"), ("topsis", "vector", "optimal")]

    # Pre-load Fogo shared data
    df_all, _, _ = load_data()
    df_imp = impute_nan(df_all)
    df_via = df_imp[df_imp[COL["protected"]] > 0].copy()
    n_fogo = len(df_via)
    col_names = list(AHP_WEIGHTS.keys())
    d_fogo = haversine_km(df_via["latitude (degrees)"].values, df_via["longitude (degrees)"].values)
    wmat_path = ROOT / "results" / "e1" / "e1_weights_k200.npy"
    assert hashlib.sha256(wmat_path.read_bytes()).hexdigest() == E1_SHA
    W_fogo = np.load(wmat_path)

    crit_cols = np.zeros((n_fogo, len(col_names)), dtype=np.float64)
    gids = []
    for j, col_k in enumerate(col_names):
        xv = df_via[COL[col_k]].values.astype(np.float64)
        c = np.where((xv >= 90.0) & (xv <= 180.0), 0.0, 1.0) if col_k == "aspect" else (
            1.0 - _norm(xv, xv) if col_k in INV else _norm(xv, xv)
        )
        crit_cols[:, j] = c
        gids.append(0 if col_k in F1_CRIT else (1 if col_k in F2_CRIT else 2))
    gid_arr = np.array(gids)

    X_via, benefit = _build_decision_matrix(df_via)
    X_adj = X_via.copy()
    for j, b in enumerate(benefit):
        if not b:
            X_adj[:, j] = 1.0 - X_via[:, j]
    norms_via = np.maximum(np.sqrt((X_via ** 2).sum(0)), 1e-12)
    fogo_scorers = make_scorers(X_via, X_adj, norms_via, benefit)

    clq_d5, _ = build_maximal_clique_cover(d_fogo, 5.0)
    a_clq_d5, n_clq_d5 = _build_clique_matrix(n_fogo, clq_d5)
    clq_d10, _ = build_maximal_clique_cover(d_fogo, 10.0)
    a_clq_d10, n_clq_d10 = _build_clique_matrix(n_fogo, clq_d10)

    # Pre-load Santiago S-T shared data
    st_data = load_branch_data("ST")
    clq_st, _ = build_maximal_clique_cover(st_data["D"], 10.0)
    a_clq_st, n_clq_st = _build_clique_matrix(st_data["N"], clq_st)
    rng_st, _ = get_branch_rngs(200)
    W_st = np.array([rng_st.dirichlet(200.0 * ST_W0) for _ in range(args.draws)], dtype=np.float64)
    st_scorers = make_santiago_scorers(st_data["X_mm"], st_data["rho_j"])

    configs = [
        {"mode": "fogo", "label": "Fogo_d5_k5", "d_min": 5.0, "k": 5, "cells": CELLS_8, "W": W_fogo,
         "d_mat": d_fogo, "a_clq": a_clq_d5, "n_clq": n_clq_d5, "crit_cols": crit_cols, "gid": gid_arr,
         "X_via": X_via, "X_adj": X_adj, "norms_via": norms_via, "benefit": benefit, "compute_gap": compute_gap},
        {"mode": "fogo", "label": "Fogo_d5_k10", "d_min": 5.0, "k": 10, "cells": CELLS_8, "W": W_fogo,
         "d_mat": d_fogo, "a_clq": a_clq_d5, "n_clq": n_clq_d5, "crit_cols": crit_cols, "gid": gid_arr,
         "X_via": X_via, "X_adj": X_adj, "norms_via": norms_via, "benefit": benefit, "compute_gap": compute_gap},
        {"mode": "fogo", "label": "Fogo_d10_k5_opt", "d_min": 10.0, "k": 5, "cells": opt_only_4, "W": W_fogo,
         "d_mat": d_fogo, "a_clq": a_clq_d10, "n_clq": n_clq_d10, "crit_cols": crit_cols, "gid": gid_arr,
         "X_via": X_via, "X_adj": X_adj, "norms_via": norms_via, "benefit": benefit, "compute_gap": compute_gap},
        {"mode": "st", "label": "Santiago_ST_d10_k5", "d_min": 10.0, "k": 5, "cells": CELLS_8, "W": W_st,
         "d_mat": st_data["D"], "a_clq": a_clq_st, "n_clq": n_clq_st, "X_mm": st_data["X_mm"],
         "rho_j": st_data["rho_j"], "A_ones": np.ones(len(ST_W0), dtype=np.float64), "compute_gap": compute_gap},
    ]

    dfs = [_run_parallel_scenario(cfg, args.draws, args.workers) for cfg in configs]
    all_df = pd.concat(dfs, ignore_index=True)
    all_df.to_csv(OUT_CSV, index=False)

    fogo_d10_grd_infeas = measure_fogo_d10_greedy_infeasibility(
        df_via, d_fogo, W_fogo, fogo_scorers[0], fogo_scorers[1], k=5, n_draws=args.draws
    )
    summary = {
        "gate_validation_k3": val_res,
        "fogo_d10_k5_greedy_infeasibility": fogo_d10_grd_infeas,
        "scenarios": {str(df_sc["scenario"].iloc[0]): summarize_scenario(df_sc) for df_sc in dfs},
        "total_elapsed_s": round(time.perf_counter() - t_start, 2),
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    _write_e8_macros(summary, args.draws)
    print("\n=== E8 HIGH-K SUMMARY ===", flush=True)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
