# -*- coding: utf-8 -*-
"""compute_e7_holm.py — Holm multiplicity adjustment across the 6 kappa values per E7 contrast (NOVO-24).

Reads results/e7/e7_raw.csv (500 paired draws x 6 kappa x 8 cells) and recomputes
two-sided paired bootstrap p-values for each of the 6 primary E7 contrasts
(Norm_greedy, Norm_optimal, Agg_pooled3, Asm_vec_SAW, Asm_vec_TOP, Asm_mm_TOP),
matching run_e7_kappa_sweep.py seeds (seed = 100 + kappa, B = 2000), then applies
step-down Holm adjustment across the 6 kappa values within each contrast.

Writes:
  - results/e7/e7_holm.json
  - macros/macros_e7_holm.tex
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent.parent
E7_RAW = ROOT / "results" / "e7" / "e7_raw.csv"
OUT_JSON = ROOT / "results" / "e7" / "e7_holm.json"
OUT_TEX = ROOT / "macros" / "macros_e7_holm.tex"

ALPHAS = [25, 50, 100, 200, 400, 1000]
B_BOOT = 2000
CONTRASTS = ["Norm_greedy", "Norm_optimal", "Agg_pooled3", "Asm_vec_SAW", "Asm_vec_TOP", "Asm_mm_TOP"]


def holm_adjust(p_vals: list[float]) -> list[float]:
    """Standard step-down Holm-Bonferroni adjusted p-values (monotone)."""
    m = len(p_vals)
    order = np.argsort(p_vals)
    adj_sorted = np.empty(m, dtype=float)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(p_vals[idx] * (m - rank), 1.0)
        running_max = max(running_max, val)
        adj_sorted[rank] = running_max
    out = [0.0] * m
    for rank, idx in enumerate(order):
        out[idx] = float(adj_sorted[rank])
    return out


def bootstrap_two_sided_p(diff_pp: np.ndarray, seed: int, n_boot: int = B_BOOT) -> tuple[float, float, float, float]:
    rng = np.random.default_rng(seed)
    boots = np.array([rng.choice(diff_pp, size=len(diff_pp), replace=True).mean() for _ in range(n_boot)])
    obs = float(diff_pp.mean())
    lo = float(np.percentile(boots, 2.5))
    hi = float(np.percentile(boots, 97.5))
    p_two = 2.0 * min(float((boots <= 0.0).mean()), float((boots >= 0.0).mean()))
    p_two = max(min(p_two, 1.0), 1.0 / n_boot)
    return obs, lo, hi, p_two


def main() -> None:
    df_raw = pd.read_csv(E7_RAW)
    raw_records: dict[str, list[dict]] = {c: [] for c in CONTRASTS}

    for alpha in ALPHAS:
        dfk = df_raw[df_raw["alpha"] == alpha]
        pv = dfk.pivot_table(index="draw", columns=["agg", "norm", "mont"], values="nd_Q2Ap")

        def c_vec(agg: str, norm: str, mont: str) -> np.ndarray:
            return pv[agg][norm][mont].values.astype(float)

        diffs = {
            "Norm_greedy": 0.5 * (c_vec("saw", "minmax", "greedy") + c_vec("topsis", "minmax", "greedy"))
                           - 0.5 * (c_vec("saw", "vector", "greedy") + c_vec("topsis", "vector", "greedy")),
            "Norm_optimal": 0.5 * (c_vec("saw", "minmax", "optimal") + c_vec("topsis", "minmax", "optimal"))
                            - 0.5 * (c_vec("saw", "vector", "optimal") + c_vec("topsis", "vector", "optimal")),
            "Agg_pooled3": (1.0 / 3.0) * (
                (c_vec("saw", "minmax", "greedy") - c_vec("topsis", "minmax", "greedy"))
                + (c_vec("saw", "vector", "greedy") - c_vec("topsis", "vector", "greedy"))
                + (c_vec("saw", "vector", "optimal") - c_vec("topsis", "vector", "optimal"))
            ),
            "Asm_vec_SAW": c_vec("saw", "vector", "optimal") - c_vec("saw", "vector", "greedy"),
            "Asm_vec_TOP": c_vec("topsis", "vector", "optimal") - c_vec("topsis", "vector", "greedy"),
            "Asm_mm_TOP": c_vec("topsis", "minmax", "optimal") - c_vec("topsis", "minmax", "greedy"),
        }

        for cname, d_arr in diffs.items():
            obs, lo, hi, p_raw = bootstrap_two_sided_p(d_arr * 100.0, seed=100 + alpha)
            raw_records[cname].append({
                "kappa": alpha,
                "diff_pp": round(obs, 2),
                "ci_lo": round(lo, 1),
                "ci_hi": round(hi, 1),
                "sig_unadj": bool(lo > 0.0 or hi < 0.0),
                "p_raw": round(p_raw, 4),
            })

    summary = {}
    n_unadj_total = 0
    n_holm_total = 0
    changed_items = []
    flat_records = []

    for cname, recs in raw_records.items():
        p_adj = holm_adjust([r["p_raw"] for r in recs])
        for r, pa in zip(recs, p_adj):
            r["p_holm"] = round(pa, 4)
            r["sig_holm"] = bool(pa < 0.05)
            n_unadj_total += int(r["sig_unadj"])
            n_holm_total += int(r["sig_holm"])
            if r["sig_unadj"] != r["sig_holm"]:
                changed_items.append({"contrast": cname, "kappa": r["kappa"], "p_raw": r["p_raw"], "p_holm": r["p_holm"]})
            flat_records.append((cname, r))
        summary[cname] = recs

    # Global E7 family-wise Holm adjustment across all m=36 (contrast x kappa) tests (R13-TM-04)
    global_adj = holm_adjust([r["p_raw"] for _, r in flat_records])
    n_global_holm_total = 0
    global_dropped = []
    for (cname, r), pg in zip(flat_records, global_adj):
        r["p_holm_global36"] = round(pg, 4)
        r["sig_holm_global36"] = bool(pg < 0.05)
        n_global_holm_total += int(r["sig_holm_global36"])
        if r["sig_unadj"] and not r["sig_holm_global36"]:
            global_dropped.append({"contrast": cname, "kappa": r["kappa"], "p_raw": r["p_raw"], "p_holm_global36": r["p_holm_global36"]})

    # Santiago global empirical multiplicity audit across testable empirical p-values
    sant_json_path = ROOT / "results" / "santiago" / "santiago_predictions_v2.json"
    sant_family = []
    if sant_json_path.exists():
        sdata = json.loads(sant_json_path.read_text(encoding="utf-8"))
        for br in ("S-T", "S-N"):
            for pred in sdata[br]["predictions"]:
                pid = pred["prediction"]
                if not pred.get("testable", False) or pid in ("S0", "S4"):
                    continue
                if "per_kappa" in pred and pid in ("S1", "S2"):
                    for k_str, kd in pred["per_kappa"].items():
                        if "p_one_sided" in kd:
                            sant_family.append({"branch": br, "test": f"{pid}-k{k_str}", "p_raw": float(kd["p_one_sided"]), "status": pred["result"]})
                elif pid == "S3b":
                    solo_v = int(pred.get("solo_V_k200", 0))
                    solo_w = int(pred.get("solo_W_k200", 0))
                    n_disc = solo_v + solo_w
                    from scipy.stats import binomtest
                    p_mc = float(binomtest(solo_w, n_disc, 0.5, alternative="greater").pvalue) if n_disc > 0 else 1.0
                    sant_family.append({"branch": br, "test": "S3b-k200", "p_raw": p_mc, "status": pred["result"]})
                elif pid == "S6":
                    k200 = pred["per_kappa"]["200"]
                    sant_family.append({"branch": br, "test": "S6-k200", "p_raw": float(k200["p_one_sided"]), "status": pred["result"]})
                elif pid == "S7a":
                    sant_family.append({"branch": br, "test": "S7a-k200", "p_raw": float(pred["p_one_sided"]), "status": pred["result"]})
        if sant_family:
            s_adj = holm_adjust([x["p_raw"] for x in sant_family])
            for x, pa in zip(sant_family, s_adj):
                x["p_holm_global"] = round(pa, 4)
                x["sig_holm_global"] = bool(pa < 0.05)

    out = {
        "n_tests_total": 36,
        "n_sig_unadj": n_unadj_total,
        "n_sig_holm": n_holm_total,
        "n_sig_holm_global36": n_global_holm_total,
        "changed_after_holm": changed_items,
        "changed_after_global36_holm": global_dropped,
        "contrasts": summary,
        "santiago_global_empirical_holm": sant_family,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")

    # Summary counts per contrast for macros
    agg_holm_sig = sum(1 for r in summary["Agg_pooled3"] if r["sig_holm"])
    norm_grd_holm_sig = sum(1 for r in summary["Norm_greedy"] if r["sig_holm"])
    asm_mm_top_holm_sig = sum(1 for r in summary["Asm_mm_TOP"] if r["sig_holm"])
    asm_mm_top_k200_p = [r for r in summary["Asm_mm_TOP"] if r["kappa"] == 200][0]
    sant_sig_global = sum(1 for x in sant_family if x.get("sig_holm_global"))

    lines = [
        "% AUTO-GENERATED by scripts/compute_e7_holm.py -- DO NOT EDIT BY HAND",
        "% Source: results/e7/e7_holm.json (per-contrast m=6 & global m=36 Holm + Santiago family)",
        f"\\newcommand{{\\ESevenUnadjSigCount}}{{{n_unadj_total}}}",
        f"\\newcommand{{\\ESevenHolmSigCount}}{{{n_holm_total}}}",
        f"\\newcommand{{\\ESevenGlobalHolmSigCount}}{{{n_global_holm_total}}}",
        f"\\newcommand{{\\ESevenHolmDroppedCount}}{{{n_unadj_total - n_holm_total}}}",
        f"\\newcommand{{\\ESevenAggHolmSig}}{{{agg_holm_sig}}}",
        f"\\newcommand{{\\ESevenNormGrdHolmSig}}{{{norm_grd_holm_sig}}}",
        f"\\newcommand{{\\ESevenAsmMmTopHolmSig}}{{{asm_mm_top_holm_sig}}}",
        f"\\newcommand{{\\ESevenAsmMmTopKtwoPraw}}{{{asm_mm_top_k200_p['p_raw']:.3f}}}",
        f"\\newcommand{{\\ESevenAsmMmTopKtwoPholm}}{{{asm_mm_top_k200_p['p_holm']:.3f}}}",
        f"\\newcommand{{\\ESevenAsmMmTopKtwoPglobal}}{{{asm_mm_top_k200_p['p_holm_global36']:.3f}}}",
        f"\\newcommand{{\\SantGlobalHolmTests}}{{{len(sant_family)}}}",
        f"\\newcommand{{\\SantGlobalHolmSig}}{{{sant_sig_global}}}",
    ]
    OUT_TEX.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("=== NOVO-24 / R13-TM-04 Holm adjustment ===", flush=True)
    print(f"  Unadjusted SIG: {n_unadj_total}/36 -> Per-contrast (m=6) Holm SIG: {n_holm_total}/36 -> Global (m=36) Holm SIG: {n_global_holm_total}/36", flush=True)
    print(f"  Changed (m=6): {changed_items}", flush=True)
    print(f"  Changed (m=36): {global_dropped}", flush=True)
    print(f"  Santiago testable empirical family (m={len(sant_family)}): {sant_sig_global} SIG after global Holm", flush=True)


if __name__ == "__main__":
    main()
