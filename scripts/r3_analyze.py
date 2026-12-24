# -*- coding: utf-8 -*-
"""
r3_analyze.py -- Analise local dos resultados da rodada 3 (outputs/r3).

  uv run python scripts/r3_analyze.py x1|x2|x4|x5|all

Saidas em outputs/r3/analysis/*.csv e *.txt. Nenhum numero entra no manuscrito
sem passar por este script.
"""
import sys, glob, re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "r3"
AN = OUT / "analysis"
AN.mkdir(parents=True, exist_ok=True)
CELLS = [("saw", "minmax", "greedy"), ("saw", "minmax", "optimal"), ("saw", "vector", "greedy"),
         ("saw", "vector", "optimal"), ("topsis", "minmax", "greedy"), ("topsis", "minmax", "optimal"),
         ("topsis", "vector", "greedy"), ("topsis", "vector", "optimal")]


def cell_matrix(df, col="q2"):
    """draws x 8 matriz (0/1)."""
    p = df.pivot_table(index="draw", columns=["agg", "norm", "mont"], values=col, aggfunc="first")
    return p[CELLS]


def contrasts(P):
    c = {k: P[k].values.astype(float) for k in CELLS}
    g = lambda a, n, m: c[(a, n, m)]
    out = {}
    out["C1_norm_all4"] = 0.25 * (g("saw", "minmax", "greedy") + g("saw", "minmax", "optimal") + g("topsis", "minmax", "greedy") + g("topsis", "minmax", "optimal")) \
        - 0.25 * (g("saw", "vector", "greedy") + g("saw", "vector", "optimal") + g("topsis", "vector", "greedy") + g("topsis", "vector", "optimal"))
    out["C6_norm_greedy"] = 0.5 * (g("saw", "minmax", "greedy") + g("topsis", "minmax", "greedy")) \
        - 0.5 * (g("saw", "vector", "greedy") + g("topsis", "vector", "greedy"))
    out["norm_info_3cell"] = (1 / 3) * ((g("saw", "minmax", "greedy") - g("saw", "vector", "greedy"))
                                        + (g("topsis", "minmax", "greedy") - g("topsis", "vector", "greedy"))
                                        + (g("topsis", "minmax", "optimal") - g("topsis", "vector", "optimal")))
    out["agg_3cell"] = (1 / 3) * ((g("saw", "minmax", "greedy") - g("topsis", "minmax", "greedy"))
                                  + (g("saw", "vector", "greedy") - g("topsis", "vector", "greedy"))
                                  + (g("saw", "vector", "optimal") - g("topsis", "vector", "optimal")))
    out["asm_saw_vec"] = g("saw", "vector", "optimal") - g("saw", "vector", "greedy")
    out["asm_top_vec"] = g("topsis", "vector", "optimal") - g("topsis", "vector", "greedy")
    out["asm_top_mm"] = g("topsis", "minmax", "optimal") - g("topsis", "minmax", "greedy")
    out["saw_norm_greedy"] = g("saw", "minmax", "greedy") - g("saw", "vector", "greedy")
    out["top_norm_greedy"] = g("topsis", "minmax", "greedy") - g("topsis", "vector", "greedy")
    return out


def batch_se(x, n_batches=20):
    """Erro padrao por medias de lotes (autocorrelacao nula entre draws independentes)."""
    x = np.asarray(x, dtype=float)
    k = len(x) // n_batches
    if k < 2:
        return float("nan")
    m = x[: k * n_batches].reshape(n_batches, k).mean(1)
    return float(m.std(ddof=1) / np.sqrt(n_batches))


def x1():
    rows = []
    files = sorted(glob.glob(str(OUT / "x1" / "x1_k*_s*_c*.csv")))
    meta = {}
    for f in files:
        m = re.search(r"x1_k(\d+)_s(\d+)_c(\d+)", f)
        meta.setdefault((int(m.group(1)), int(m.group(2))), []).append(f)
    allrows = []
    for (kappa, seed), fl in sorted(meta.items()):
        df = pd.concat([pd.read_csv(f) for f in sorted(fl)], ignore_index=True)
        P = cell_matrix(df)
        n = len(P)
        for name, v in contrasts(P).items():
            allrows.append(dict(kappa=kappa, seed=seed, n_draws=n, contrast=name,
                                mean_pp=100 * v.mean(), mc_se_pp=100 * v.std(ddof=1) / np.sqrt(n),
                                batch_se_pp=100 * batch_se(v),
                                ci_lo=100 * (v.mean() - 1.96 * v.std(ddof=1) / np.sqrt(n)),
                                ci_hi=100 * (v.mean() + 1.96 * v.std(ddof=1) / np.sqrt(n))))
        for k in CELLS:
            q = P[k].values.astype(float)
            rows.append(dict(kappa=kappa, seed=seed, n_draws=n, agg=k[0], norm=k[1], mont=k[2],
                             q2_pct=100 * q.mean(), se_pct=100 * q.std(ddof=1) / np.sqrt(n)))
    pd.DataFrame(allrows).to_csv(AN / "x1_contrasts.csv", index=False)
    pd.DataFrame(rows).to_csv(AN / "x1_cells.csv", index=False)
    # TOST agg_3cell por margem
    tost = []
    for (kappa, seed), fl in sorted(meta.items()):
        df = pd.concat([pd.read_csv(f) for f in sorted(fl)], ignore_index=True)
        v = 100 * contrasts(cell_matrix(df))["agg_3cell"]
        se = v.std(ddof=1) / np.sqrt(len(v))
        for delta in (1.0, 2.5, 5.0):
            lo, hi = v.mean() - 1.645 * se, v.mean() + 1.645 * se
            tost.append(dict(kappa=kappa, seed=seed, delta_pp=delta, mean=v.mean(), ci90_lo=lo, ci90_hi=hi,
                             equivalent=bool(lo > -delta and hi < delta)))
    pd.DataFrame(tost).to_csv(AN / "x1_tost_agg3.csv", index=False)
    print(pd.DataFrame(allrows).query("contrast in ['C6_norm_greedy','agg_3cell','C1_norm_all4']").round(2).to_string())


def x2():
    files = sorted(glob.glob(str(OUT / "x2" / "x2_[0-9][0-9]_*.csv")))
    vec_meta = pd.read_csv(OUT / "x2" / "x2_vectors.csv")
    amp = OUT / "x2" / "x2_amplitudes.csv"
    amp_df = pd.read_csv(amp) if amp.exists() else None
    rows = []
    for f in files:
        df = pd.read_csv(f)
        name = df["vec"].iloc[0]
        P = cell_matrix(df)
        cs = contrasts(P)
        r = dict(vec=name, n_draws=len(P))
        for k, v in cs.items():
            r[k + "_pp"] = 100 * v.mean()
            r[k + "_se"] = 100 * v.std(ddof=1) / np.sqrt(len(v))
        for k in CELLS:
            r["q2_" + "_".join(k)] = 100 * P[k].mean()
        rows.append(r)
    res = pd.DataFrame(rows)
    if amp_df is not None:
        res = res.merge(amp_df, on="vec", how="left")
    res.to_csv(AN / "x2_by_vector.csv", index=False)
    summ = {}
    for c in ("C6_norm_greedy", "C1_norm_all4", "saw_norm_greedy", "top_norm_greedy", "agg_3cell"):
        v = res[c + "_pp"]
        se = res[c + "_se"]
        summ[c] = dict(n_vectors=len(v), median=v.median(), q05=v.quantile(.05), q95=v.quantile(.95),
                       frac_positive=(v > 0).mean(), frac_sig_pos=((v - 1.96 * se) > 0).mean(),
                       frac_sig_neg=((v + 1.96 * se) < 0).mean())
    pd.DataFrame(summ).T.round(3).to_csv(AN / "x2_summary.csv")
    print(pd.DataFrame(summ).T.round(3).to_string())
    if "TV" in res.columns:
        print("spearman(C6, TV) =", res["C6_norm_greedy_pp"].corr(res["TV"], method="spearman"))


def x4():
    files = sorted(glob.glob(str(OUT / "x4" / "x4_rep*.csv")))
    rows = []
    for f in files:
        df = pd.read_csv(f)
        P = cell_matrix(df)
        cs = contrasts(P)
        r = dict(rep=int(df["rep"].iloc[0]), n_draws=len(P))
        for k, v in cs.items():
            r[k + "_pp"] = 100 * v.mean()
        rows.append(r)
    res = pd.DataFrame(rows)
    res.to_csv(AN / "x4_by_rep.csv", index=False)
    summ = {}
    for c in ("C6_norm_greedy", "C1_norm_all4", "agg_3cell", "asm_saw_vec", "asm_top_vec"):
        v = res[c + "_pp"]
        summ[c] = dict(n_reps=len(v), mean=v.mean(), sd=v.std(ddof=1), q025=v.quantile(.025), q975=v.quantile(.975),
                       frac_positive=(v > 0).mean())
    pd.DataFrame(summ).T.round(3).to_csv(AN / "x4_summary.csv")
    print(pd.DataFrame(summ).T.round(3).to_string())


def x5():
    files = sorted(glob.glob(str(OUT / "x5" / "x5_k*_s*_c*.csv")))
    meta = {}
    for f in files:
        m = re.search(r"x5_k(\d+)_s(\d+)", f)
        meta.setdefault(int(m.group(1)), []).append(f)
    rows = []
    for kappa, fl in sorted(meta.items()):
        df = pd.concat([pd.read_csv(f) for f in sorted(fl)], ignore_index=True)
        n = df["draw"].nunique()
        for (ref, agg, norm, mont), g in df.groupby(["ref", "agg", "norm", "mont"]):
            rows.append(dict(kappa=kappa, ref=ref, agg=agg, norm=norm, mont=mont, n_draws=n,
                             q2_pct=100 * g["q2"].mean(), se_pct=100 * g["q2"].std(ddof=1) / np.sqrt(len(g)),
                             gap_mean=g["gap"].mean()))
    res = pd.DataFrame(rows)
    res.to_csv(AN / "x5_cells.csv", index=False)
    # contraste mm - vec (greedy, pooled agg) por arbitro
    out = []
    for kappa, fl in sorted(meta.items()):
        df = pd.concat([pd.read_csv(f) for f in sorted(fl)], ignore_index=True)
        for ref, g in df.groupby("ref"):
            sub = g[g["mont"] == "greedy"]
            a = sub[sub.norm == "minmax"].groupby("draw")["q2"].mean()
            b = sub[sub.norm == "vector"].groupby("draw")["q2"].mean()
            d = 100 * (a - b)
            out.append(dict(kappa=kappa, ref=ref, norm_greedy_mm_minus_vec_pp=d.mean(),
                            se=d.std(ddof=1) / np.sqrt(len(d)), n_draws=len(d)))
    pd.DataFrame(out).to_csv(AN / "x5_contrast_by_referee.csv", index=False)
    print(pd.DataFrame(out).round(2).to_string())


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in (("x1", x1), ("x2", x2), ("x4", x4), ("x5", x5)):
        if what in (name, "all"):
            try:
                fn()
            except Exception as e:
                print(f"[{name}] erro/sem dados: {e}")
