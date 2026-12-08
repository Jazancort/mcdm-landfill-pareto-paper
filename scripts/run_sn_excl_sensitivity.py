# -*- coding: utf-8 -*-
"""run_sn_excl_sensitivity.py — Post-hoc sensitivity on Santiago S-N exclusions (PEND-06).

Evaluates the effect of enforcing the two Cabral (2012) exclusion buffers
omitted in santiago_extract.py:
  - A6 aerodrome < 3,000 m (excludes 5 sites in df_santiago_sn.csv)
  - B2 water points < 400 m (excludes 0 sites; min distance = 468.2 m)

Leaves all sealed Stage 3-4 CSVs untouched (R4). Writes:
  - results/santiago/sn_excl_sens.json
  - results/santiago/macros_sn_excl_sens.tex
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

from evaluate_santiago_predictions import B_BOOT, _bs_ci, _holm
from gen_santiago_seeds import KAPPA_VALUES, get_branch_rngs
from run_santiago_mc import (
    D_MIN_KM,
    E1_CELLS,
    N_DRAWS,
    SN_BENEFIT,
    SN_CRIT_COLS,
    SN_GROUPS,
    SN_NAMES,
    SN_W0,
    build_trio_array,
    check_dominated_raw,
    compute_group_objectives,
    compute_q2_all_cells,
    compute_trio_objectives,
    get_e1_amplitudes,
    greedy_selector,
    haversine_matrix,
    make_santiago_scorers,
    optimal_selector,
)
from santiago_eval_core import _agg_pooled3, compute_value_regret

RESULTS_DIR = ROOT / "results" / "santiago"
SN_CSV = RESULTS_DIR / "df_santiago_sn.csv"
OUT_JSON = RESULTS_DIR / "sn_excl_sens.json"
OUT_TEX = RESULTS_DIR / "macros_sn_excl_sens.tex"


def load_filtered_sn() -> tuple[dict, dict]:
    """Load df_santiago_sn.csv and filter A6 >= 3000 m and B2 >= 400 m."""
    df = pd.read_csv(SN_CSV)
    adm_orig = df[df["admissible"] == 1].copy().reset_index(drop=True)
    n_orig = len(adm_orig)

    mask_a6 = adm_orig["dist_A6_aerodrome (m)"].values >= 3000.0
    n_removed_a6 = int((~mask_a6).sum())
    mask_b2_after_a6 = adm_orig.loc[mask_a6, "dist_B2_waterpoints (m)"].values >= 400.0
    n_removed_b2 = int((~mask_b2_after_a6).sum())

    adm = adm_orig[
        (adm_orig["dist_A6_aerodrome (m)"] >= 3000.0)
        & (adm_orig["dist_B2_waterpoints (m)"] >= 400.0)
    ].copy().reset_index(drop=True)

    n_adm = len(adm)
    m = len(SN_CRIT_COLS)
    x_raw = np.column_stack([adm[col].values.astype(np.float64) for col in SN_CRIT_COLS])

    xmin = x_raw.min(0)
    xmax = x_raw.max(0)
    rng = xmax - xmin
    safe = rng > 1e-9
    x_mm = np.where(safe[None, :], (x_raw - xmin[None, :]) / rng[None, :], 0.5)
    for j, is_ben in enumerate(SN_BENEFIT):
        if not is_ben:
            x_mm[:, j] = 1.0 - x_mm[:, j]

    rho_j = np.zeros(m, dtype=np.float64)
    for j in range(m):
        x_unadj = x_mm[:, j] if SN_BENEFIT[j] else 1.0 - x_mm[:, j]
        l2 = float(np.sqrt((x_unadj ** 2).sum()))
        rho_j[j] = 1.0 / l2 if l2 > 1e-12 else 0.0

    # Amplitude descriptors (matches stage3b_descriptors.py)
    w0 = SN_W0.copy()
    u_val = float(np.dot(w0, rho_j))
    w_eff = (w0 * rho_j) / u_val
    tv = float(0.5 * np.abs(w_eff - w0).sum())
    w_g = np.array([w0[g].sum() for g in SN_GROUPS])
    w_eff_g = np.array([w_eff[g].sum() for g in SN_GROUPS])
    tv_b = float(0.5 * np.abs(w_eff_g - w_g).sum())
    tv_w = 0.0
    for g_idx, g in enumerate(SN_GROUPS):
        wg_ratio = w0[g] / w_g[g_idx]
        weff_ratio = w_eff[g] / w_eff_g[g_idx]
        tv_w += float(w_g[g_idx] * 0.5 * np.abs(weff_ratio - wg_ratio).sum())

    # Point mass check (excluding categorical B1 at index 6)
    pm_cont = []
    for j in range(m):
        if SN_NAMES[j] == "B1":
            continue
        vals, counts = np.unique(np.round(x_mm[:, j], 12), return_counts=True)
        pm_cont.append(float(counts.max() / n_adm))
    max_pm_cont = max(pm_cont)

    lat = adm["latitude (degrees)"].values
    lon = adm["longitude (degrees)"].values
    d_mat = haversine_matrix(lat, lon)
    trios = build_trio_array(d_mat, D_MIN_KM)

    removed_a6 = adm_orig.loc[~mask_a6, "dist_A6_aerodrome (m)"]
    a6_min_m = float(removed_a6.min()) if len(removed_a6) else 0.0
    a6_max_m = float(removed_a6.max()) if len(removed_a6) else 0.0
    b2_min_m = float(adm_orig["dist_B2_waterpoints (m)"].min())

    data = {
        "X_mm": x_mm,
        "D": d_mat,
        "trios": trios,
        "w0": w0,
        "groups": SN_GROUPS,
        "names": SN_NAMES,
        "rho_j": rho_j,
        "N": n_adm,
        "n_trios": len(trios),
    }
    meta = {
        "n_orig": n_orig,
        "n_adm": n_adm,
        "n_removed_a6": n_removed_a6,
        "n_removed_b2": n_removed_b2,
        "a6_min_m": round(a6_min_m, 1),
        "a6_max_m": round(a6_max_m, 1),
        "b2_min_m": round(b2_min_m, 1),
        "n_trios": int(len(trios)),
        "TV": round(tv, 6),
        "TV_B": round(tv_b, 6),
        "TV_W": round(tv_w, 6),
        "max_pm_continuous": round(max_pm_cont, 4),
    }
    return data, meta


def main() -> None:
    t_start = time.time()
    print("[PEND-06] Loading filtered S-N candidates (A6 >= 3000 m, B2 >= 400 m)...", flush=True)
    data, meta = load_filtered_sn()
    print(
        f"  orig={meta['n_orig']} -> filtered={meta['n_adm']} "
        f"(removed A6={meta['n_removed_a6']}, B2={meta['n_removed_b2']}), "
        f"trios={meta['n_trios']:,}, TV={meta['TV']:.4f}, TV_B={meta['TV_B']:.4f}, TV_W={meta['TV_W']:.4f}",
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
        t_k = time.time()
        rng_sn = None if kappa == "inf" else get_branch_rngs(kappa)[1]
        n_draws_k = 1 if kappa == "inf" else N_DRAWS
        k_val = np.inf if kappa == "inf" else float(kappa)

        for d_idx in range(n_draws_k):
            w = w0.copy() if kappa == "inf" else rng_sn.dirichlet(kappa * w0)
            w = w / w.sum()
            if kappa == 200:
                w_k200.append(w.copy())

            q2_all = compute_q2_all_cells(x_mm, w, a_ones, groups, trios, d_mat, scorers)
            rows_8.append({"draw": d_idx, "kappa": k_val, **q2_all})

            if kappa in (200, "inf"):
                f_mm_site = compute_group_objectives(x_mm, w, a_ones, groups)
                f_mm_trios = compute_trio_objectives(f_mm_site, trios)
                e1_amps = get_e1_amplitudes(rho_j, groups, w0)
                for e1_name in E1_CELLS:
                    a_e1 = e1_amps[e1_name]
                    sc_opt = (x_mm * a_e1 * w).sum(1)
                    tidx_opt = optimal_selector(sc_opt, trios)
                    trio_opt = trios[tidx_opt]
                    f_opt = f_mm_site[trio_opt[0]] + f_mm_site[trio_opt[1]] + f_mm_site[trio_opt[2]]
                    q2_opt = 0 if check_dominated_raw(f_mm_trios, f_opt) else 1

                    trio_grd = greedy_selector(sc_opt, d_mat)
                    f_grd = f_mm_site[trio_grd[0]] + f_mm_site[trio_grd[1]] + f_mm_site[trio_grd[2]]
                    q2_grd = 0 if check_dominated_raw(f_mm_trios, f_grd) else 1
                    rows_e1.append({
                        "draw": d_idx, "kappa": k_val, "e1_cell": e1_name,
                        "Q2_opt": q2_opt, "Q2_grd": q2_grd,
                    })

        print(f"  kappa={kappa} done ({time.time() - t_k:.1f}s)", flush=True)

    df = pd.DataFrame(rows_8)
    e1 = pd.DataFrame(rows_e1)
    w_k200_arr = np.asarray(w_k200, dtype=np.float64)

    # Value regret at kappa=200 via compute_value_regret
    print("  Computing value regret R at kappa=200...", flush=True)
    regret = compute_value_regret(
        x_mm,
        trios,
        d_mat,
        rho_j,
        w_k200_arr,
        w0,
        e1_fn=lambda: get_e1_amplitudes(rho_j, groups, w0),
        greedy_fn=greedy_selector,
        label="S-N-excl",
        verbose=False,
    )

    # Evaluate S0..S7b with exact evaluate_santiago_predictions formulas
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
    md6, lo6, hi6, p6 = _bs_ci(r_vec_grd, r_vec_opt, seed=6200)
    s6_res = "CONFIRMED" if (testable_s2 and lo6 > 0.0) else "NOT CONFIRMED"

    r_e1b = np.asarray(regret["R_e1b_opt_pp"], dtype=np.float64)
    r_e1w = np.asarray(regret["R_e1w_opt_pp"], dtype=np.float64)
    from numpy.random import SeedSequence
    ss7 = SeedSequence(20261104).spawn(2)
    md7a, lo7a, hi7a, p7a = _bs_ci(r_e1b, np.zeros_like(r_e1b), seed=ss7[0])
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
            "S6": {
                "result": s6_res,
                "R_grd": round(float(r_vec_grd.mean()), 2),
                "R_opt": round(float(r_vec_opt.mean()), 2),
                "diff": round(md6, 2),
                "ci": [round(lo6, 2), round(hi6, 2)],
            },
            "S7a": {
                "result": s7a_res,
                "R_E1B": round(md7a, 2),
                "ci": [round(lo7a, 2), round(hi7a, 2)],
            },
            "S7b": {
                "result": s7b_res,
                "R_E1B": round(float(r_e1b.mean()), 2),
                "R_E1W": round(float(r_e1w.mean()), 2),
                "ci_W_minus_B": [round(lo7b, 2), round(hi7b, 2)],
            },
        },
    }
    OUT_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")

    # Macros
    trios_fmt = f"{meta['n_trios']:,}".replace(",", "{,}")
    a6min_fmt = f"{meta['a6_min_m']:,.1f}".replace(",", "{,}")
    a6max_fmt = f"{meta['a6_max_m']:,.1f}".replace(",", "{,}")
    lines = [
        "% AUTO-GENERATED by scripts/run_sn_excl_sensitivity.py -- DO NOT EDIT BY HAND",
        "% Source: results/santiago/sn_excl_sens.json (post-hoc A6/B2 buffer sensitivity)",
        f"\\newcommand{{\\SantSNExclN}}{{{meta['n_adm']}}}",
        f"\\newcommand{{\\SantSNExclRemovedA}}{{{meta['n_removed_a6']}}}",
        f"\\newcommand{{\\SantSNExclRemovedB}}{{{meta['n_removed_b2']}}}",
        f"\\newcommand{{\\SantSNExclAsixMin}}{{{a6min_fmt}}}",
        f"\\newcommand{{\\SantSNExclAsixMax}}{{{a6max_fmt}}}",
        f"\\newcommand{{\\SantSNExclBtwoMin}}{{{meta['b2_min_m']:.1f}}}",
        f"\\newcommand{{\\SantSNExclTrios}}{{{trios_fmt}}}",
        f"\\newcommand{{\\SantSNExclTV}}{{{meta['TV']:.3f}}}",
        f"\\newcommand{{\\SantSNExclTVB}}{{{meta['TV_B']:.3f}}}",
        f"\\newcommand{{\\SantSNExclTVW}}{{{meta['TV_W']:.3f}}}",
        f"\\newcommand{{\\SantSNExclSzeroN}}{{{s0_n_k200}}}",
        f"\\newcommand{{\\SantSNExclSoneDiff}}{{{s1_k['200']['mean_diff']:.1f}}}",
        f"\\newcommand{{\\SantSNExclSoneCIlo}}{{{s1_k['200']['ci'][0]:.1f}}}",
        f"\\newcommand{{\\SantSNExclSoneCIhi}}{{{s1_k['200']['ci'][1]:.1f}}}",
        f"\\newcommand{{\\SantSNExclStwoDiff}}{{{s2_k['200']['mean_grd_minus_opt']:.1f}}}",
        f"\\newcommand{{\\SantSNExclSthreeaW}}{{{q2_e1w:.1f}}}",
        f"\\newcommand{{\\SantSNExclSthreeaV}}{{{q2_e1v:.1f}}}",
        f"\\newcommand{{\\SantSNExclSfiveMin}}{{{min(s5_k.values()):.1f}}}",
        f"\\newcommand{{\\SantSNExclSsixDiff}}{{{md6:.2f}}}",
        f"\\newcommand{{\\SantSNExclSsixCIlo}}{{{lo6:.2f}}}",
        f"\\newcommand{{\\SantSNExclSsixCIhi}}{{{hi6:.2f}}}",
        f"\\newcommand{{\\SantSNExclSsvnaR}}{{{md7a:.2f}}}",
        f"\\newcommand{{\\SantSNExclSsvnaCIlo}}{{{lo7a:.2f}}}",
        f"\\newcommand{{\\SantSNExclSsvnaCIhi}}{{{hi7a:.2f}}}",
        f"\\newcommand{{\\SantSNExclSsvnbB}}{{{float(r_e1b.mean()):.2f}}}",
        f"\\newcommand{{\\SantSNExclSsvnbW}}{{{float(r_e1w.mean()):.2f}}}",
    ]
    OUT_TEX.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n=== PEND-06 S-N sensitivity verdicts ===", flush=True)
    for pid, pdata in out["predictions"].items():
        if "result" in pdata:
            print(f"  {pid:4s}: {pdata['result']}", flush=True)
    print(f"Done in {time.time() - t_start:.1f}s -> {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
