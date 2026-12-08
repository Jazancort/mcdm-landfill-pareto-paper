# -*- coding: utf-8 -*-
"""run_st_excl_sensitivity.py -- Post-hoc exploratory GIS-realism sensitivity on Santiago S-T.

Evaluates the effect of applying realistic siting exclusions to S-T (which uses the Fogo
protected-area-only admissibility rule in the main analysis):
  - dist_urban_core (m) > 0
  - dist_aerodrome (m) > 0
  - dist_cultivation (m) > 0
  - slope (degrees) <= 20.0
  - dist_streams (m) >= 20.0
  - dist_protected_area (m) >= 500.0

Status: POST-HOC EXPLORATORY sensitivity (does NOT replace main S-T admissibility).
Outputs:
  - results/santiago/st_excl_sens.json
  - results/santiago/macros_st_excl_sens.tex
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from compute_stage3b import compute_TV, compute_TV_between, compute_TV_within, compute_weff  # noqa: E402
from evaluate_santiago_predictions import _bs_ci, _holm  # noqa: E402
from gen_santiago_seeds import KAPPA_VALUES, get_branch_rngs  # noqa: E402
from run_santiago_mc import (  # noqa: E402
    D_MIN_KM,
    E1_CELLS,
    N_DRAWS,
    ST_BENEFIT,
    ST_CRIT_COLS,
    ST_GROUPS,
    ST_NAMES,
    ST_W0,
    build_trio_array,
    compute_group_objectives,
    compute_q2_all_cells,
    get_e1_amplitudes,
    greedy_selector,
    haversine_matrix,
    make_santiago_scorers,
)
from santiago_eval_core import _agg_pooled3, compute_value_regret  # noqa: E402
from santiago_numba import check_dom_multi, opt_trios_multi  # noqa: E402

RESULTS_DIR = ROOT / "results" / "santiago"
ST_CSV = RESULTS_DIR / "df_santiago_st.csv"
OUT_JSON = RESULTS_DIR / "st_excl_sens.json"
OUT_TEX = RESULTS_DIR / "macros_st_excl_sens.tex"


def load_filtered_st() -> tuple[dict, dict]:
    """Load df_santiago_st.csv and apply exploratory realistic siting exclusions."""
    df = pd.read_csv(ST_CSV)
    adm_orig = df[df["admissible"] == 1].copy().reset_index(drop=True)
    n_orig = len(adm_orig)

    conds = {
        "urban_gt_0":      adm_orig["dist_urban_core (m)"].values > 0.0,
        "aero_gt_0":       adm_orig["dist_aerodrome (m)"].values > 0.0,
        "cult_gt_0":       adm_orig["dist_cultivation (m)"].values > 0.0,
        "slope_le_20":     adm_orig["slope (degrees)"].values <= 20.0,
        "streams_ge_20":   adm_orig["dist_streams (m)"].values >= 20.0,
        "protected_ge_500": adm_orig["dist_protected_area (m)"].values >= 500.0,
    }
    mask = np.ones(n_orig, dtype=bool)
    for m_arr in conds.values():
        mask &= m_arr

    adm = adm_orig[mask].copy().reset_index(drop=True)
    n_adm = len(adm)
    m_cols = len(ST_CRIT_COLS)
    x_raw = np.zeros((n_adm, m_cols), dtype=np.float64)
    for j, col in enumerate(ST_CRIT_COLS):
        raw = adm[col].values.astype(np.float64)
        if col == "slope_aspect (degrees)":
            raw = np.where(raw < 0, 0.5, ((raw >= 90.0) & (raw <= 180.0)).astype(float))
        x_raw[:, j] = raw

    xmin = x_raw.min(0)
    xmax = x_raw.max(0)
    rng = xmax - xmin
    safe = rng > 1e-9
    x_mm = np.where(safe[None, :], (x_raw - xmin[None, :]) / rng[None, :], 0.5)
    for j, is_ben in enumerate(ST_BENEFIT):
        if not is_ben:
            x_mm[:, j] = 1.0 - x_mm[:, j]

    rho_j = np.zeros(m_cols, dtype=np.float64)
    for j in range(m_cols):
        x_unadj = x_mm[:, j] if ST_BENEFIT[j] else 1.0 - x_mm[:, j]
        l2 = float(np.sqrt((x_unadj ** 2).sum()))
        rho_j[j] = 1.0 / l2 if l2 > 1e-12 else 0.0

    w0 = ST_W0.copy()
    w_eff, _ = compute_weff(w0, rho_j)
    tv = float(compute_TV(w0, w_eff))
    tv_b = float(compute_TV_between(w0, rho_j, ST_GROUPS))
    tv_w = float(compute_TV_within(w0, rho_j, ST_GROUPS))

    pm_cont = []
    for j in range(m_cols):
        if ST_NAMES[j] == "aspect":
            continue
        _, counts = np.unique(np.round(x_mm[:, j], 12), return_counts=True)
        pm_cont.append(float(counts.max() / n_adm))
    max_pm_cont = max(pm_cont)

    lat = adm["latitude (degrees)"].values
    lon = adm["longitude (degrees)"].values
    d_mat = haversine_matrix(lat, lon)
    trios = build_trio_array(d_mat, D_MIN_KM)

    counts_viol = {k: int((~v).sum()) for k, v in conds.items()}
    data = {
        "X_mm": np.ascontiguousarray(x_mm, dtype=np.float64),
        "D": d_mat,
        "trios": np.ascontiguousarray(trios, dtype=np.int32),
        "w0": w0,
        "groups": ST_GROUPS,
        "names": ST_NAMES,
        "rho_j": rho_j,
        "N": n_adm,
        "n_trios": len(trios),
    }
    meta = {
        "status": "POST-HOC EXPLORATORY",
        "n_orig": n_orig,
        "n_adm": n_adm,
        "n_removed_total": n_orig - n_adm,
        "violations_individual": counts_viol,
        "n_trios": int(len(trios)),
        "TV": round(tv, 6),
        "TV_B": round(tv_b, 6),
        "TV_W": round(tv_w, 6),
        "max_pm_continuous": round(max_pm_cont, 4),
    }
    return data, meta


def main() -> None:
    t0 = time.time()
    print("[DEC-01 Exploratory] Loading filtered S-T candidates...", flush=True)
    data, meta = load_filtered_st()
    print(
        f"  orig={meta['n_orig']} -> filtered={meta['n_adm']} "
        f"(removed={meta['n_removed_total']}), trios={meta['n_trios']:,}, "
        f"TV={meta['TV']:.4f}, TV_B={meta['TV_B']:.4f}, TV_W={meta['TV_W']:.4f}",
        flush=True,
    )

    x_mm = data["X_mm"]
    trios = data["trios"]
    d_mat = data["D"]
    w0 = data["w0"]
    groups = data["groups"]
    rho_j = data["rho_j"]
    scorers = make_santiago_scorers(x_mm, rho_j)
    a_ones = np.ones(len(w0), dtype=np.float64)

    rows_8 = []
    rows_e1 = []
    w_k200 = []

    for kappa in [*KAPPA_VALUES, "inf"]:
        tk = time.time()
        rng_st = None if kappa == "inf" else get_branch_rngs(kappa)[0]
        n_draws_k = 1 if kappa == "inf" else N_DRAWS
        k_val = np.inf if kappa == "inf" else float(kappa)

        for d_idx in range(n_draws_k):
            w = w0.copy() if kappa == "inf" else rng_st.dirichlet(kappa * w0)
            w = w / w.sum()
            if kappa == 200:
                w_k200.append(w.copy())

            q2_all = compute_q2_all_cells(x_mm, w, a_ones, groups, trios, d_mat, scorers)
            rows_8.append({"draw": d_idx, "kappa": k_val, **q2_all})

            if kappa in (200, "inf"):
                f_mm_site = np.ascontiguousarray(compute_group_objectives(x_mm, w, a_ones, groups), dtype=np.float64)
                e1_amps = get_e1_amplitudes(rho_j, groups, w0)
                e1_sc = [np.ascontiguousarray((x_mm * e1_amps[nm] * w).sum(1), dtype=np.float64) for nm in E1_CELLS]
                e1_opts = opt_trios_multi(np.ascontiguousarray(np.vstack(e1_sc)), trios)
                e1_q = []
                for idx_e1, _ in enumerate(E1_CELLS):
                    t_opt = trios[int(e1_opts[idx_e1])]
                    t_grd = greedy_selector(e1_sc[idx_e1], d_mat)
                    e1_q.append(f_mm_site[t_opt[0]] + f_mm_site[t_opt[1]] + f_mm_site[t_opt[2]])
                    e1_q.append(f_mm_site[t_grd[0]] + f_mm_site[t_grd[1]] + f_mm_site[t_grd[2]])
                e1_dom = check_dom_multi(f_mm_site, trios, np.ascontiguousarray(np.vstack(e1_q)), 1e-9)
                for idx_e1, e1_name in enumerate(E1_CELLS):
                    rows_e1.append({
                        "draw": d_idx, "kappa": k_val, "e1_cell": e1_name,
                        "Q2_opt": 0 if e1_dom[2 * idx_e1] else 1,
                        "Q2_grd": 0 if e1_dom[2 * idx_e1 + 1] else 1,
                    })

        print(f"  kappa={kappa} done ({time.time() - tk:.1f}s)", flush=True)

    df = pd.DataFrame(rows_8)
    e1 = pd.DataFrame(rows_e1)
    w_k200_arr = np.asarray(w_k200, dtype=np.float64)

    print("  Computing value regret R at kappa=200...", flush=True)
    regret = compute_value_regret(
        x_mm, trios, d_mat, rho_j, w_k200_arr, w0,
        e1_fn=lambda: get_e1_amplitudes(rho_j, groups, w0),
        greedy_fn=greedy_selector,
        label="S-T-excl",
        verbose=False,
    )

    s0_n_k200 = int((df[df["kappa"] == 200.0]["SAW_mm_opt"] == 1).sum())
    s0_pass = bool((df["SAW_mm_opt"] == 1).all())

    testable_s1 = meta["TV"] >= 0.05
    s1_k = {}
    p_s1 = []
    for k in KAPPA_VALUES:
        grp = df[df["kappa"] == float(k)]
        md, lo, hi, p = _bs_ci(grp["SAW_mm_grd"].values * 100.0, grp["SAW_vec_grd"].values * 100.0, seed=int(1000 + k))
        p_s1.append(p)
        s1_k[str(k)] = {"mean_diff": round(md, 2), "ci": [round(lo, 2), round(hi, 2)], "p": round(p, 4)}
    holm_s1 = _holm(p_s1)
    s1_res = ("CONFIRMED" if (testable_s1 and any(h < 0.05 for h in holm_s1)) else "INCONCLUSIVE") if testable_s1 else "NOT TESTABLE"

    testable_s2 = meta["TV_W"] >= 0.05
    s2_k = {}
    p_s2 = []
    for k in KAPPA_VALUES:
        grp = df[df["kappa"] == float(k)]
        md, lo, hi, p = _bs_ci(grp["SAW_vec_grd"].values * 100.0, grp["SAW_vec_opt"].values * 100.0, seed=int(2000 + k))
        p_s2.append(p)
        s2_k[str(k)] = {"mean_grd_minus_opt": round(md, 2), "ci": [round(lo, 2), round(hi, 2)], "p": round(p, 4)}
    holm_s2 = _holm(p_s2)
    s2_res = ("CONFIRMED" if (testable_s2 and any(h < 0.05 for h in holm_s2)) else "NOT CONFIRMED") if testable_s2 else "NOT TESTABLE"

    e1_200 = e1[e1["kappa"] == 200.0]
    q2_e1w = float(e1_200[e1_200["e1_cell"] == "W"]["Q2_opt"].mean() * 100.0)
    q2_e1v = float(e1_200[e1_200["e1_cell"] == "V"]["Q2_opt"].mean() * 100.0)
    q2_e1b_cnt = int(e1_200[e1_200["e1_cell"] == "B"]["Q2_opt"].sum())
    s3a_res = "CONFIRMED" if (testable_s2 and q2_e1w < 100.0 and q2_e1v < 100.0) else "NOT CONFIRMED"
    testable_s3b = meta["TV_W"] >= 0.05 and meta["TV_B"] >= 0.05
    s3b_res = "CONFIRMED" if (testable_s3b and q2_e1v < q2_e1w) else "NOT CONFIRMED"

    k6_k = {str(k): round(_agg_pooled3(df[df["kappa"] == float(k)]), 2) for k in KAPPA_VALUES}
    s5_k = {str(k): round(float(df[df["kappa"] == float(k)]["SAW_vec_opt"].mean() * 100.0), 2) for k in KAPPA_VALUES}
    testable_s5 = meta["max_pm_continuous"] < 0.5
    s5_res = ("CONFIRMED" if (testable_s5 and all(v > 56.8 for v in s5_k.values())) else "NOT CONFIRMED") if testable_s5 else "NOT TESTABLE"

    r_vec_grd = np.asarray(regret["R_sawvec_grd_pp"], dtype=np.float64)
    r_vec_opt = np.asarray(regret["R_sawvec_opt_pp"], dtype=np.float64)
    md6, lo6, hi6, _ = _bs_ci(r_vec_grd, r_vec_opt, seed=6200)
    # Require tolerance above IEEE-754 summation noise (~1e-14)
    s6_res = "CONFIRMED" if (testable_s2 and lo6 > 1e-6 and md6 > 1e-6) else "NOT CONFIRMED"

    r_e1b = np.asarray(regret["R_e1b_opt_pp"], dtype=np.float64)
    r_e1w = np.asarray(regret["R_e1w_opt_pp"], dtype=np.float64)
    from numpy.random import SeedSequence
    ss7 = SeedSequence(20261104).spawn(2)
    md7a, lo7a, hi7a, _ = _bs_ci(r_e1b, np.zeros_like(r_e1b), seed=ss7[0])
    s7a_res = "CONFIRMED" if (meta["TV_B"] >= 0.05 and lo7a > 0.0) else "NOT CONFIRMED"
    _, lo7b, hi7b, _ = _bs_ci(r_e1w, r_e1b, seed=ss7[1])
    s7b_res = "CONFIRMED" if (testable_s3b and float(r_e1b.mean()) < float(r_e1w.mean())) else "NOT CONFIRMED"

    out = {
        "meta": meta,
        "predictions": {
            "S0": {"result": "PASS" if s0_pass else "FAIL", "n_k200": s0_n_k200},
            "S1": {"result": s1_res, "per_kappa": s1_k, "holm": {str(k): round(h, 4) for k, h in zip(KAPPA_VALUES, holm_s1)}},
            "S2": {"result": s2_res, "per_kappa": s2_k, "holm": {str(k): round(h, 4) for k, h in zip(KAPPA_VALUES, holm_s2)}},
            "S3a": {"result": s3a_res, "Q2_E1W_opt": round(q2_e1w, 2), "Q2_E1V_opt": round(q2_e1v, 2), "E1B_cnt": q2_e1b_cnt},
            "S3b": {"result": s3b_res, "Q2_E1V": round(q2_e1v, 2), "Q2_E1W": round(q2_e1w, 2)},
            "S4": {"K6_per_kappa": k6_k},
            "S5": {"result": s5_res, "per_kappa": s5_k},
            "S6": {"result": s6_res, "R_grd": round(float(r_vec_grd.mean()), 2), "R_opt": round(float(r_vec_opt.mean()), 2), "diff": round(md6, 2), "ci": [round(lo6, 2), round(hi6, 2)]},
            "S7a": {"result": s7a_res, "R_E1B": round(md7a, 2), "ci": [round(lo7a, 2), round(hi7a, 2)]},
            "S7b": {"result": s7b_res, "R_E1B": round(float(r_e1b.mean()), 2), "R_E1W": round(float(r_e1w.mean()), 2), "ci_W_minus_B": [round(lo7b, 2), round(hi7b, 2)]},
        },
    }
    OUT_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")

    trios_fmt = f"{meta['n_trios']:,}".replace(",", "{,}")
    lines = [
        "% AUTO-GENERATED by scripts/run_st_excl_sensitivity.py -- DO NOT EDIT BY HAND",
        "% Source: results/santiago/st_excl_sens.json (post-hoc exploratory realistic S-T exclusions)",
        f"\\newcommand{{\\SantSTExclN}}{{{meta['n_adm']}}}",
        f"\\newcommand{{\\SantSTExclRemoved}}{{{meta['n_removed_total']}}}",
        f"\\newcommand{{\\SantSTExclTrios}}{{{trios_fmt}}}",
        f"\\newcommand{{\\SantSTExclTV}}{{{meta['TV']:.3f}}}",
        f"\\newcommand{{\\SantSTExclTVB}}{{{meta['TV_B']:.3f}}}",
        f"\\newcommand{{\\SantSTExclTVW}}{{{meta['TV_W']:.3f}}}",
        f"\\newcommand{{\\SantSTExclSoneDiff}}{{{s1_k['200']['mean_diff']:.1f}}}",
        f"\\newcommand{{\\SantSTExclSoneCIlo}}{{{s1_k['200']['ci'][0]:.1f}}}",
        f"\\newcommand{{\\SantSTExclSoneCIhi}}{{{s1_k['200']['ci'][1]:.1f}}}",
        f"\\newcommand{{\\SantSTExclStwoDiff}}{{{s2_k['200']['mean_grd_minus_opt']:.1f}}}",
        f"\\newcommand{{\\SantSTExclSthreeaW}}{{{q2_e1w:.1f}}}",
        f"\\newcommand{{\\SantSTExclSthreeaV}}{{{q2_e1v:.1f}}}",
        f"\\newcommand{{\\SantSTExclKsixTwoHundred}}{{{k6_k['200']:.1f}}}",
        f"\\newcommand{{\\SantSTExclSsixDiff}}{{{md6:.2f}}}",
        f"\\newcommand{{\\SantSTExclSsvnaR}}{{{md7a:.2f}}}",
        f"\\newcommand{{\\SantSTExclSsvnbB}}{{{float(r_e1b.mean()):.2f}}}",
        f"\\newcommand{{\\SantSTExclSsvnbW}}{{{float(r_e1w.mean()):.2f}}}",
        f"\\newcommand{{\\SantSTExclSthreebResult}}{{{s3b_res}}}",
        f"\\newcommand{{\\SantSTExclSsixResult}}{{{s6_res}}}",
    ]
    OUT_TEX.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n=== DEC-01 Exploratory S-T exclusion sensitivity verdicts ===", flush=True)
    for pid, pdata in out["predictions"].items():
        if "result" in pdata:
            print(f"  {pid:4s}: {pdata['result']}", flush=True)
    print(f"Done in {time.time() - t0:.1f}s -> {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
