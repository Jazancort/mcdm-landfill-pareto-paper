# -*- coding: utf-8 -*-
"""run_milp_benchmark.py — MILP validation, clique strengthening (Erkut et al. 1996), and k>3 scaling.

Compares pairwise separation inequalities (x_i + x_j <= 1) vs maximal-clique edge cover cuts
(sum_{i in C} x_i <= 1) across Fogo (A and A', d_min=10 km and 5 km), Santiago S-T, and S-N.
Reports LP relaxation gap, clique count, HiGHS solve times for k in {3, 5, 7, 10}, exact match
against 3D enumeration at k=3, and alternative-optima uniqueness checks.

Writes:
  - results/milp_benchmark.json
  - macros/macros_milp.tex
"""
import json
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, vstack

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

from mcdm_experiment import AHP_WEIGHTS, COL, MIN_DIST_KM, _build_decision_matrix, haversine_km, impute_nan, load_data
from run_santiago_mc import SN_BENEFIT, SN_CRIT_COLS, SN_W0, ST_BENEFIT, ST_CRIT_COLS, ST_W0, build_trio_array, haversine_matrix

OUT_JSON = ROOT / "results" / "milp_benchmark.json"
OUT_TEX = ROOT / "macros" / "macros_milp.tex"


def build_maximal_clique_cover(d_mat: np.ndarray, dmin: float) -> tuple[list[np.ndarray], float]:
    """Cover every conflict edge (d_ij < dmin) with maximal cliques (Erkut et al., 1996)."""
    t0 = time.perf_counter()
    n = len(d_mat)
    adj = (d_mat < dmin) & (~np.eye(n, dtype=bool))
    deg = adj.sum(1)
    uncov = np.triu(adj, k=1).copy()
    cliques: list[np.ndarray] = []

    for u in range(n):
        nbrs = np.where(uncov[u])[0]
        while len(nbrs) > 0:
            v = int(nbrs[np.argmax(deg[nbrs])])
            c_nodes = [u, v]
            cand = (adj[u] & adj[v]).copy()
            cand[u] = cand[v] = False
            while cand.any():
                c_idx = np.where(cand)[0]
                best = int(c_idx[np.argmax(deg[c_idx])])
                c_nodes.append(best)
                cand &= adj[best]
            arr = np.array(c_nodes, dtype=np.int32)
            # Every clique produced is maximal and covers all internal conflict edges
            assert not np.any(np.all(adj[arr], axis=0)), "Non-maximal clique encountered"
            uncov[np.ix_(arr, arr)] = False
            cliques.append(arr)
            nbrs = np.where(uncov[u])[0]

    assert not uncov.any(), "Uncovered conflict edges remain"
    dt_ms = (time.perf_counter() - t0) * 1000.0
    return cliques, dt_ms


def _build_pairwise_matrix(d_mat: np.ndarray, dmin: float):
    n = len(d_mat)
    i_conf, j_conf = np.where(np.triu(d_mat < dmin, k=1))
    n_conf = len(i_conf)
    rows = np.concatenate([
        np.zeros(n, dtype=np.int32),
        np.arange(1, 1 + n_conf, dtype=np.int32),
        np.arange(1, 1 + n_conf, dtype=np.int32),
    ])
    cols = np.concatenate([np.arange(n, dtype=np.int32), i_conf, j_conf])
    vals = np.ones(len(rows), dtype=np.float64)
    a_mat = coo_matrix((vals, (rows, cols)), shape=(1 + n_conf, n)).tocsc()
    return a_mat, n_conf


def _build_clique_matrix(n: int, cliques: list[np.ndarray]):
    rows_list = [np.zeros(n, dtype=np.int32)]
    cols_list = [np.arange(n, dtype=np.int32)]
    for r_idx, cl in enumerate(cliques, start=1):
        rows_list.append(np.full(len(cl), r_idx, dtype=np.int32))
        cols_list.append(cl)
    rows = np.concatenate(rows_list)
    cols = np.concatenate(cols_list)
    vals = np.ones(len(rows), dtype=np.float64)
    a_mat = coo_matrix((vals, (rows, cols)), shape=(1 + len(cliques), n)).tocsc()
    return a_mat, len(cliques)


def _solve_from_matrix(scores: np.ndarray, a_mat, n_cuts: int, p: int, check_alt: bool = False) -> dict:
    n = len(scores)
    lb = np.concatenate([[float(p)], np.full(n_cuts, -np.inf)])
    ub = np.concatenate([[float(p)], np.ones(n_cuts, dtype=np.float64)])
    c_vec = -scores.astype(np.float64)
    bounds = Bounds(0.0, 1.0)
    cons = LinearConstraint(a_mat, lb, ub)

    t_lp0 = time.perf_counter()
    res_lp = milp(c=c_vec, integrality=np.zeros(n, dtype=int), bounds=bounds, constraints=cons)
    lp_ms = (time.perf_counter() - t_lp0) * 1000.0

    t_ip0 = time.perf_counter()
    res_ip = milp(c=c_vec, integrality=np.ones(n, dtype=int), bounds=bounds, constraints=cons)
    ip_ms = (time.perf_counter() - t_ip0) * 1000.0

    if not res_ip.success:
        return {
            "feasible": False,
            "n_vars": int(n),
            "n_constraints": int(n_cuts),
            "lp_feasible": bool(res_lp.success),
            "z_lp": float(-res_lp.fun) if res_lp.success else None,
            "lp_ms": round(lp_ms, 2),
            "solve_ms": round(ip_ms, 2),
            "message": str(res_ip.message),
        }

    chosen = tuple(int(i) for i in np.where(np.round(res_ip.x) > 0.5)[0])
    assert len(chosen) == p
    obj_ip = float(scores[list(chosen)].sum())
    obj_lp = float(-res_lp.fun)
    lp_gap_pct = 100.0 * max(0.0, obj_lp - obj_ip) / max(abs(obj_ip), 1e-12)

    out = {
        "feasible": True,
        "n_vars": int(n),
        "n_constraints": int(n_cuts),
        "lp_ms": round(lp_ms, 2),
        "solve_ms": round(ip_ms, 2),
        "z_lp": round(obj_lp, 8),
        "obj": obj_ip,
        "lp_gap_pct": round(lp_gap_pct, 4),
        "chosen_pos": list(chosen),
    }

    if check_alt:
        # No-good cut sum_{i in chosen} x_i <= p - 1 to verify uniqueness of optimal portfolio
        ng_row = coo_matrix((np.ones(p), (np.zeros(p, dtype=int), np.array(chosen, dtype=int))), shape=(1, n)).tocsc()
        a_alt = vstack([a_mat, ng_row], format="csc")
        res_alt = milp(
            c=c_vec,
            integrality=np.ones(n, dtype=int),
            bounds=bounds,
            constraints=LinearConstraint(
                a_alt,
                np.concatenate([lb, [-np.inf]]),
                np.concatenate([ub, [float(p - 1)]]),
            ),
        )
        if res_alt.success:
            alt_pos = [int(i) for i in np.where(np.round(res_alt.x) > 0.5)[0]]
            alt_obj = float(scores[alt_pos].sum())
            out["second_best_obj"] = alt_obj
            out["second_best_gap"] = float(obj_ip - alt_obj)
            out["unique_optimum"] = bool((obj_ip - alt_obj) > 1e-12)
        else:
            out["second_best_obj"] = None
            out["unique_optimum"] = True

    return out


def solve_milp_exact(scores: np.ndarray, d_mat: np.ndarray, dmin: float = 10.0, p: int = 3, check_alt: bool = False) -> dict:
    """Pairwise conflict formulation."""
    t0 = time.perf_counter()
    a_mat, n_conf = _build_pairwise_matrix(d_mat, dmin)
    build_ms = (time.perf_counter() - t0) * 1000.0
    res = _solve_from_matrix(scores, a_mat, n_conf, p=p, check_alt=check_alt)
    res["build_ms"] = round(build_ms, 2)
    res["total_ms"] = round(build_ms + res["solve_ms"], 2)
    res["n_conflict_constraints"] = int(n_conf)
    return res


def solve_milp_cliques(
    scores: np.ndarray,
    d_mat: np.ndarray,
    dmin: float = 10.0,
    p: int = 3,
    cliques: list[np.ndarray] | None = None,
    clique_build_ms: float = 0.0,
    check_alt: bool = False,
) -> dict:
    """Maximal-clique strengthened formulation (Erkut et al., 1996)."""
    if cliques is None:
        cliques, clique_build_ms = build_maximal_clique_cover(d_mat, dmin)
    t0 = time.perf_counter()
    a_mat, n_clq = _build_clique_matrix(len(scores), cliques)
    mat_ms = (time.perf_counter() - t0) * 1000.0
    res = _solve_from_matrix(scores, a_mat, n_clq, p=p, check_alt=check_alt)
    res["clique_cover_ms"] = round(clique_build_ms, 2)
    res["build_ms"] = round(mat_ms, 2)
    res["total_ms"] = round(clique_build_ms + mat_ms + res["solve_ms"], 2)
    res["n_cliques"] = int(n_clq)
    return res


def solve_enum_3d(scores: np.ndarray, d_mat: np.ndarray, dmin: float = 10.0) -> dict:
    """Vectorised 3D feasible trio enumeration + exact argmax."""
    t0 = time.perf_counter()
    trios = build_trio_array(d_mat, dmin)
    t_enum = time.perf_counter()
    trio_scores = scores[trios[:, 0]] + scores[trios[:, 1]] + scores[trios[:, 2]]
    best_idx = int(trio_scores.argmax())
    t_end = time.perf_counter()
    chosen = tuple(int(v) for v in trios[best_idx])
    return {
        "n_trios": int(len(trios)),
        "enum_ms": round((t_enum - t0) * 1000.0, 2),
        "argmax_ms": round((t_end - t_enum) * 1000.0, 2),
        "total_ms": round((t_end - t0) * 1000.0, 2),
        "chosen_pos": list(chosen),
        "obj": float(trio_scores[best_idx]),
    }


def load_santiago_nominal(branch: str) -> tuple[np.ndarray, np.ndarray]:
    if branch == "ST":
        csv_path = ROOT / "results" / "santiago" / "df_santiago_st.csv"
        cols, benefit, w0 = ST_CRIT_COLS, ST_BENEFIT, ST_W0
    else:
        csv_path = ROOT / "results" / "santiago" / "df_santiago_sn.csv"
        cols, benefit, w0 = SN_CRIT_COLS, SN_BENEFIT, SN_W0

    df = pd.read_csv(csv_path)
    adm = df[df["admissible"] == 1].copy().reset_index(drop=True)
    n = len(adm)
    m = len(cols)
    x_raw = np.zeros((n, m), dtype=np.float64)
    for j, col in enumerate(cols):
        raw = adm[col].values.astype(np.float64)
        if col == "slope_aspect (degrees)":
            raw = np.where(raw < 0, 0.5, ((raw >= 90.0) & (raw <= 180.0)).astype(float))
        x_raw[:, j] = raw
    xmin = x_raw.min(0)
    xmax = x_raw.max(0)
    rng = xmax - xmin
    x_mm = np.where(rng > 1e-9, (x_raw - xmin) / rng, 0.5)
    for j, is_ben in enumerate(benefit):
        if not is_ben:
            x_mm[:, j] = 1.0 - x_mm[:, j]
    scores = (x_mm * w0).sum(1)
    d_mat = haversine_matrix(adm["latitude (degrees)"].values, adm["longitude (degrees)"].values)
    return scores, d_mat


def _benchmark_k_sweep(name: str, scores: np.ndarray, d_mat: np.ndarray, dmin: float, ks: list[int]) -> list[dict]:
    cliques, clq_ms = build_maximal_clique_cover(d_mat, dmin)
    t_pw0 = time.perf_counter()
    pw_mat, n_pw = _build_pairwise_matrix(d_mat, dmin)
    pw_build_ms = (time.perf_counter() - t_pw0) * 1000.0
    t_cq0 = time.perf_counter()
    cq_mat, n_cq = _build_clique_matrix(len(scores), cliques)
    cq_build_ms = (time.perf_counter() - t_cq0) * 1000.0
    rows = []
    for k in ks:
        pw = _solve_from_matrix(scores, pw_mat, n_pw, p=k, check_alt=False)
        cq = _solve_from_matrix(scores, cq_mat, n_cq, p=k, check_alt=False)
        if pw["feasible"] and cq["feasible"]:
            assert pw["chosen_pos"] == cq["chosen_pos"] or abs(pw["obj"] - cq["obj"]) < 1e-12
        pw_tot = pw_build_ms + pw["solve_ms"]
        cq_tot = clq_ms + cq_build_ms + cq["solve_ms"]
        rows.append({
            "instance": name,
            "d_min_km": float(dmin),
            "k": int(k),
            "feasible": bool(cq["feasible"]),
            "n_pairwise": int(n_pw),
            "n_cliques": int(n_cq),
            "clique_cover_ms": round(clq_ms, 2),
            "pairwise_build_ms": round(pw_build_ms, 2),
            "clique_build_ms": round(cq_build_ms, 2),
            "pairwise_lp_gap_pct": pw.get("lp_gap_pct"),
            "clique_lp_gap_pct": cq.get("lp_gap_pct"),
            "pairwise_solve_ms": pw["solve_ms"],
            "pairwise_total_ms": round(pw_tot, 2),
            "clique_solve_ms": cq["solve_ms"],
            "clique_total_ms": round(cq_tot, 2),
            "lp_gap_ratio": round(pw["lp_gap_pct"] / max(cq["lp_gap_pct"], 1e-9), 2)
            if (pw.get("lp_gap_pct") is not None and cq.get("lp_gap_pct", 0) > 1e-9) else None,
        })
    return rows


def main() -> None:
    results = {
        "hardware": {
            "platform": platform.platform(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
        },
        "instances": {},
        "k_sweep": [],
    }

    # 1. Fogo (space A' and space A canonical recovery)
    df_all, _, _ = load_data()
    df_imp = impute_nan(df_all)
    df_via = df_imp[df_imp[COL["protected"]] > 0].copy()
    w_ahp = np.array(list(AHP_WEIGHTS.values()), dtype=np.float64)
    d_fogo = haversine_km(df_via["latitude (degrees)"].values, df_via["longitude (degrees)"].values)

    # Space A' scores
    x_via, benefit = _build_decision_matrix(df_via)
    x_adj_ap = x_via.copy()
    for j, b in enumerate(benefit):
        if not b:
            x_adj_ap[:, j] = 1.0 - x_via[:, j]
    sc_fogo_ap = (x_adj_ap * w_ahp).sum(1)

    # Space A scores (normalized over df_all, selected from df_via — matches Table tab:canonical {184, 430, 460})
    x_all, _ = _build_decision_matrix(df_imp)
    mask_via = (df_imp[COL["protected"]] > 0).values
    x_all_via = x_all[mask_via]
    x_adj_a = x_all_via.copy()
    for j, b in enumerate(benefit):
        if not b:
            x_adj_a[:, j] = 1.0 - x_all_via[:, j]
    sc_fogo_a = (x_adj_a * w_ahp).sum(1)

    via_orig_ids = df_via.index.to_numpy()
    fogo_clq, fogo_clq_ms = build_maximal_clique_cover(d_fogo, MIN_DIST_KM)

    for tag, sc_vec in [("Fogo_Aprime", sc_fogo_ap), ("Fogo_A", sc_fogo_a)]:
        milp_pw = solve_milp_exact(sc_vec, d_fogo, MIN_DIST_KM, check_alt=True)
        milp_cq = solve_milp_cliques(sc_vec, d_fogo, MIN_DIST_KM, cliques=fogo_clq, clique_build_ms=fogo_clq_ms, check_alt=True)
        enum_3d = solve_enum_3d(sc_vec, d_fogo, MIN_DIST_KM)
        assert milp_pw["chosen_pos"] == enum_3d["chosen_pos"]
        assert milp_cq["chosen_pos"] == enum_3d["chosen_pos"]
        assert abs(milp_pw["obj"] - enum_3d["obj"]) < 1e-12
        orig_ids = [int(via_orig_ids[i]) for i in milp_pw["chosen_pos"]]
        if tag == "Fogo_A":
            assert orig_ids == [184, 430, 460], f"Expected [184, 430, 460], got {orig_ids}"
        results["instances"][tag] = {
            "milp": milp_pw,
            "milp_cliques": milp_cq,
            "enum": enum_3d,
            "exact_match": True,
            "orig_site_ids": orig_ids,
        }

    # 2. Santiago S-T and S-N (k=3)
    sc_st, d_st = load_santiago_nominal("ST")
    sc_sn, d_sn = load_santiago_nominal("SN")
    for br, sc_br, d_br in [("ST", sc_st, d_st), ("SN", sc_sn, d_sn)]:
        m_pw = solve_milp_exact(sc_br, d_br, 10.0, check_alt=True)
        m_cq = solve_milp_cliques(sc_br, d_br, 10.0, check_alt=True)
        e_res = solve_enum_3d(sc_br, d_br, 10.0)
        assert m_pw["chosen_pos"] == e_res["chosen_pos"]
        assert m_cq["chosen_pos"] == e_res["chosen_pos"]
        assert abs(m_pw["obj"] - e_res["obj"]) < 1e-12
        results["instances"][br] = {
            "milp": m_pw,
            "milp_cliques": m_cq,
            "enum": e_res,
            "exact_match": True,
        }

    # 3. Scalability & LP relaxation gap across k in {3, 5, 7, 10}
    results["k_sweep"].extend(_benchmark_k_sweep("Fogo_Aprime_d10", sc_fogo_ap, d_fogo, 10.0, [3, 5, 7, 10]))
    results["k_sweep"].extend(_benchmark_k_sweep("Fogo_Aprime_d5", sc_fogo_ap, d_fogo, 5.0, [3, 5, 10]))
    results["k_sweep"].extend(_benchmark_k_sweep("Santiago_ST_d10", sc_st, d_st, 10.0, [3, 5, 10]))
    results["k_sweep"].extend(_benchmark_k_sweep("Santiago_SN_d10", sc_sn, d_sn, 10.0, [3]))

    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Macros (used in §4.5 and supplementary clique note)
    fap = results["instances"]["Fogo_Aprime"]
    fa = results["instances"]["Fogo_A"]
    st = results["instances"]["ST"]
    sn = results["instances"]["SN"]

    def fmt_int(v: int) -> str:
        return f"{v:,}".replace(",", "{,}")

    def fmt_num(v: float) -> str:
        s = f"{v:.1f}"
        parts = s.split(".")
        return f"{int(parts[0]):,}.{parts[1]}".replace(",", "{,}")

    lines = [
        "% AUTO-GENERATED by scripts/run_milp_benchmark.py -- DO NOT EDIT BY HAND",
        "% Source: results/milp_benchmark.json (R14 unified MILP vs Erkut cliques)",
        f"\\newcommand{{\\MilpFogoConf}}{{{fmt_int(fap['milp']['n_conflict_constraints'])}}}",
        f"\\newcommand{{\\MilpFogoMs}}{{{fmt_num(fap['milp']['total_ms'])}}}",
        f"\\newcommand{{\\EnumFogoSec}}{{{fap['enum']['total_ms'] / 1000.0:.2f}}}",
        f"\\newcommand{{\\MilpFogoApMs}}{{{fmt_num(fap['milp']['total_ms'])}}}",
        f"\\newcommand{{\\EnumFogoApSec}}{{{fap['enum']['total_ms'] / 1000.0:.2f}}}",
        f"\\newcommand{{\\MilpFogoAMs}}{{{fmt_num(fa['milp']['total_ms'])}}}",
        f"\\newcommand{{\\EnumFogoASec}}{{{fa['enum']['total_ms'] / 1000.0:.2f}}}",
        f"\\newcommand{{\\MilpFogoCliques}}{{{fmt_int(fap['milp_cliques']['n_cliques'])}}}",
        f"\\newcommand{{\\MilpFogoClqSolveMs}}{{{fmt_num(fap['milp_cliques']['solve_ms'])}}}",
        f"\\newcommand{{\\MilpFogoClqCoverMs}}{{{fmt_num(fap['milp_cliques']['clique_cover_ms'])}}}",
        f"\\newcommand{{\\MilpFogoClqTotalMs}}{{{fmt_num(fap['milp_cliques']['total_ms'])}}}",
        f"\\newcommand{{\\MilpFogoPwLPGap}}{{{fap['milp']['lp_gap_pct']:.2f}}}",
        f"\\newcommand{{\\MilpFogoClqLPGap}}{{{fap['milp_cliques']['lp_gap_pct']:.2f}}}",
        f"\\newcommand{{\\MilpSTConf}}{{{fmt_int(st['milp']['n_conflict_constraints'])}}}",
        f"\\newcommand{{\\MilpSTMs}}{{{fmt_num(st['milp']['total_ms'])}}}",
        f"\\newcommand{{\\EnumSTSec}}{{{st['enum']['total_ms'] / 1000.0:.2f}}}",
        f"\\newcommand{{\\MilpSTCliques}}{{{fmt_int(st['milp_cliques']['n_cliques'])}}}",
        f"\\newcommand{{\\MilpSTClqSolveMs}}{{{fmt_num(st['milp_cliques']['solve_ms'])}}}",
        f"\\newcommand{{\\MilpSTClqTotalMs}}{{{fmt_num(st['milp_cliques']['total_ms'])}}}",
        f"\\newcommand{{\\MilpSTPwLPGap}}{{{st['milp']['lp_gap_pct']:.2f}}}",
        f"\\newcommand{{\\MilpSTClqLPGap}}{{{st['milp_cliques']['lp_gap_pct']:.2f}}}",
        f"\\newcommand{{\\MilpSNConf}}{{{fmt_int(sn['milp']['n_conflict_constraints'])}}}",
        f"\\newcommand{{\\MilpSNMs}}{{{fmt_num(sn['milp']['total_ms'])}}}",
        f"\\newcommand{{\\EnumSNSec}}{{{sn['enum']['total_ms'] / 1000.0:.2f}}}",
        f"\\newcommand{{\\MilpSNCliques}}{{{fmt_int(sn['milp_cliques']['n_cliques'])}}}",
        f"\\newcommand{{\\MilpSNClqTotalMs}}{{{fmt_num(sn['milp_cliques']['total_ms'])}}}",
    ]
    k_words = {3: "Three", 5: "Five", 7: "Seven", 10: "Ten"}
    inst_tags = {
        "Fogo_Aprime_d10": "FogoTen",
        "Fogo_Aprime_d5": "FogoFive",
        "Santiago_ST_d10": "STTen",
        "Santiago_SN_d10": "SNTen",
    }
    for row in results["k_sweep"]:
        if not row["feasible"]:
            continue
        it = inst_tags[row["instance"]]
        kw = k_words[row["k"]]
        p = f"MilpSw{it}K{kw}"
        lines.extend([
            f"\\newcommand{{\\{p}PwConf}}{{{fmt_int(row['n_pairwise'])}}}",
            f"\\newcommand{{\\{p}ClqCount}}{{{fmt_int(row['n_cliques'])}}}",
            f"\\newcommand{{\\{p}PwGap}}{{{row['pairwise_lp_gap_pct']:.2f}}}",
            f"\\newcommand{{\\{p}ClqGap}}{{{row['clique_lp_gap_pct']:.2f}}}",
            f"\\newcommand{{\\{p}PwSolveMs}}{{{fmt_num(row['pairwise_solve_ms'])}}}",
            f"\\newcommand{{\\{p}PwTotalMs}}{{{fmt_num(row['pairwise_total_ms'])}}}",
            f"\\newcommand{{\\{p}ClqSolveMs}}{{{fmt_num(row['clique_solve_ms'])}}}",
            f"\\newcommand{{\\{p}ClqTotalMs}}{{{fmt_num(row['clique_total_ms'])}}}",
        ])
    OUT_TEX.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("=== R13 MILP: Pairwise vs Cliques + Fogo_A vs Fogo_Aprime ===", flush=True)
    for k, v in results["instances"].items():
        print(
            f"  {k:12s}: N={v['milp']['n_vars']:3d}, pw={v['milp']['n_conflict_constraints']:5d} "
            f"(gap={v['milp']['lp_gap_pct']:5.2f}%, {v['milp']['solve_ms']:5.1f}ms) | "
            f"clq={v['milp_cliques']['n_cliques']:4d} (gap={v['milp_cliques']['lp_gap_pct']:5.2f}%, "
            f"{v['milp_cliques']['solve_ms']:5.1f}ms) | enum={v['enum']['total_ms']:6.1f}ms | "
            f"unique={v['milp']['unique_optimum']} (alt_gap={v['milp'].get('second_best_gap')})",
            flush=True,
        )
    print("\n=== k-Sweep (LP Gap & HiGHS IP ms) ===", flush=True)
    for r in results["k_sweep"]:
        print(
            f"  {r['instance']:16s} k={r['k']:2d} feas={str(r['feasible']):5s} | "
            f"pw={r['n_pairwise']:5d} gap={str(r['pairwise_lp_gap_pct']):>6s}% ({r['pairwise_solve_ms']:6.1f}ms) | "
            f"clq={r['n_cliques']:4d} gap={str(r['clique_lp_gap_pct']):>6s}% ({r['clique_solve_ms']:6.1f}ms)",
            flush=True,
        )


if __name__ == "__main__":
    main()
