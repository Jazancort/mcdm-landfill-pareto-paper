# -*- coding: utf-8 -*-
"""r3_analyze.py: analise da rodada 3 a partir de outputs/r3/consolidated (gerado por consolidate_r3.py na Athena)."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "outputs" / "r3" / "consolidated"
AN = ROOT / "outputs" / "r3" / "analysis"
AN.mkdir(parents=True, exist_ok=True)
CELLS = [("saw", "minmax", "greedy"), ("saw", "minmax", "optimal"), ("saw", "vector", "greedy"),
         ("saw", "vector", "optimal"), ("topsis", "minmax", "greedy"), ("topsis", "minmax", "optimal"),
         ("topsis", "vector", "greedy"), ("topsis", "vector", "optimal")]
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)


def mat(df, col="q2"):
    p = df.pivot_table(index="draw", columns=["agg", "norm", "mont"], values=col, aggfunc="first")
    return p[CELLS]


def contrasts(P):
    c = {k: P[k].values.astype(float) for k in CELLS}
    g = lambda a, n, m: c[(a, n, m)]
    o = {}
    o["C1_norm_all4"] = 0.25 * (g("saw", "minmax", "greedy") + g("saw", "minmax", "optimal") + g("topsis", "minmax", "greedy") + g("topsis", "minmax", "optimal")) \
        - 0.25 * (g("saw", "vector", "greedy") + g("saw", "vector", "optimal") + g("topsis", "vector", "greedy") + g("topsis", "vector", "optimal"))
    o["C6_norm_greedy"] = 0.5 * (g("saw", "minmax", "greedy") + g("topsis", "minmax", "greedy")) - 0.5 * (g("saw", "vector", "greedy") + g("topsis", "vector", "greedy"))
    o["saw_norm_greedy"] = g("saw", "minmax", "greedy") - g("saw", "vector", "greedy")
    o["top_norm_greedy"] = g("topsis", "minmax", "greedy") - g("topsis", "vector", "greedy")
    o["norm_info_3cell"] = (1 / 3) * ((g("saw", "minmax", "greedy") - g("saw", "vector", "greedy")) + (g("topsis", "minmax", "greedy") - g("topsis", "vector", "greedy")) + (g("topsis", "minmax", "optimal") - g("topsis", "vector", "optimal")))
    o["agg_3cell"] = (1 / 3) * ((g("saw", "minmax", "greedy") - g("topsis", "minmax", "greedy")) + (g("saw", "vector", "greedy") - g("topsis", "vector", "greedy")) + (g("saw", "vector", "optimal") - g("topsis", "vector", "optimal")))
    o["asm_saw_vec"] = g("saw", "vector", "optimal") - g("saw", "vector", "greedy")
    o["asm_top_vec"] = g("topsis", "vector", "optimal") - g("topsis", "vector", "greedy")
    o["asm_top_mm"] = g("topsis", "minmax", "optimal") - g("topsis", "minmax", "greedy")
    return o


def bse(x, nb=20):
    x = np.asarray(x, float)
    k = len(x) // nb
    m = x[: k * nb].reshape(nb, k).mean(1)
    return float(m.std(ddof=1) / np.sqrt(nb))


def x1():
    d = pd.read_csv(DATA / "x1_all.csv.gz")
    rows, cells, tost = [], [], []
    for (kappa, seed), g in d.groupby(["kappa", "seed"]):
        P = mat(g)
        n = len(P)
        for name, v in contrasts(P).items():
            se = v.std(ddof=1) / np.sqrt(n)
            rows.append(dict(kappa=kappa, seed=seed, n=n, contrast=name, mean_pp=100 * v.mean(), se_pp=100 * se,
                             batch_se_pp=100 * bse(v), lo=100 * (v.mean() - 1.96 * se), hi=100 * (v.mean() + 1.96 * se)))
        for k in CELLS:
            q = P[k].values.astype(float)
            cells.append(dict(kappa=kappa, seed=seed, n=n, agg=k[0], norm=k[1], mont=k[2], q2=100 * q.mean(), se=100 * q.std(ddof=1) / np.sqrt(n)))
        v = contrasts(P)["agg_3cell"] * 100
        se = v.std(ddof=1) / np.sqrt(n)
        for delta in (1.0, 2.5, 5.0):
            lo, hi = v.mean() - 1.645 * se, v.mean() + 1.645 * se
            tost.append(dict(kappa=kappa, seed=seed, delta=delta, mean=v.mean(), lo90=lo, hi90=hi, equivalent=bool(lo > -delta and hi < delta)))
    R = pd.DataFrame(rows); R.to_csv(AN / "x1_contrasts.csv", index=False)
    pd.DataFrame(cells).to_csv(AN / "x1_cells.csv", index=False)
    T = pd.DataFrame(tost); T.to_csv(AN / "x1_tost.csv", index=False)
    print("=== X1 contrastes principais (pp, SE de Monte Carlo)")
    print(R[R.contrast.isin(["C6_norm_greedy", "C1_norm_all4", "agg_3cell", "saw_norm_greedy", "top_norm_greedy"])].round(2).to_string(index=False))
    print("=== X1 TOST agg_3cell")
    print(T.round(2).to_string(index=False))


def x2():
    d = pd.read_csv(DATA / "x2_all.csv.gz")
    amp = pd.read_csv(DATA / "x2_amplitudes.csv")
    rows = []
    for vec, g in d.groupby("vec"):
        P = mat(g)
        r = dict(vec=vec, n=len(P))
        for k, v in contrasts(P).items():
            r[k] = 100 * v.mean()
            r[k + "_se"] = 100 * v.std(ddof=1) / np.sqrt(len(v))
        for k in CELLS:
            r["q2_" + "_".join(k)] = 100 * P[k].mean()
        rows.append(r)
    R = pd.DataFrame(rows).merge(amp, on="vec", how="left")
    R.to_csv(AN / "x2_by_vector.csv", index=False)
    print("=== X2 resumo entre %d vetores nominais" % len(R))
    S = {}
    for c in ("C6_norm_greedy", "C1_norm_all4", "saw_norm_greedy", "top_norm_greedy", "agg_3cell", "asm_saw_vec", "asm_top_vec"):
        v, se = R[c], R[c + "_se"]
        S[c] = dict(median=v.median(), q05=v.quantile(.05), q95=v.quantile(.95), frac_pos=(v > 0).mean(),
                    frac_sig_pos=((v - 1.96 * se) > 0).mean(), frac_sig_neg=((v + 1.96 * se) < 0).mean())
    S = pd.DataFrame(S).T.round(3); S.to_csv(AN / "x2_summary.csv"); print(S.to_string())
    for c in ("C6_norm_greedy", "C1_norm_all4"):
        print(c, "spearman vs TV:", round(R[c].corr(R["TV"], method="spearman"), 3), " vs m_eff:", round(R[c].corr(R["m_eff"], method="spearman"), 3))
    fam = R.assign(family=np.where(R.vec.str.startswith("dir1"), "dirichlet1", R.vec))
    print(fam[fam.family != "dirichlet1"][["vec", "C6_norm_greedy", "C1_norm_all4", "agg_3cell", "TV"]].round(2).to_string(index=False))


def x4():
    d = pd.read_csv(DATA / "x4_all.csv.gz")
    meta = pd.read_csv(DATA / "x4_meta.csv")
    rows = []
    for rep, g in d.groupby("rep"):
        P = mat(g)
        r = dict(rep=rep, n=len(P))
        for k, v in contrasts(P).items():
            r[k] = 100 * v.mean()
        rows.append(r)
    R = pd.DataFrame(rows).merge(meta, on="rep", how="left")
    R.to_csv(AN / "x4_by_rep.csv", index=False)
    print("=== X4 reamostragem de sitios (%d reps, N'=%d, trios medianos=%d)" % (len(R), R.n_sites.iloc[0], R.n_trios.median()))
    S = {}
    for c in ("C6_norm_greedy", "C1_norm_all4", "saw_norm_greedy", "top_norm_greedy", "agg_3cell", "asm_saw_vec", "asm_top_vec"):
        v = R[c]
        S[c] = dict(mean=v.mean(), sd=v.std(ddof=1), q025=v.quantile(.025), q975=v.quantile(.975), frac_pos=(v > 0).mean())
    S = pd.DataFrame(S).T.round(3); S.to_csv(AN / "x4_summary.csv"); print(S.to_string())


def x5():
    d = pd.read_csv(DATA / "x5_all.csv.gz")
    rows = []
    for (kappa, ref, agg, norm, mont), g in d.groupby(["kappa", "ref", "agg", "norm", "mont"]):
        rows.append(dict(kappa=kappa, ref=ref, agg=agg, norm=norm, mont=mont, n=len(g), q2=100 * g.q2.mean(), se=100 * g.q2.std(ddof=1) / np.sqrt(len(g))))
    R = pd.DataFrame(rows); R.to_csv(AN / "x5_cells.csv", index=False)
    out = []
    for (kappa, ref), g in d.groupby(["kappa", "ref"]):
        sub = g[g.mont == "greedy"]
        a = sub[sub.norm == "minmax"].groupby("draw").q2.mean()
        b = sub[sub.norm == "vector"].groupby("draw").q2.mean()
        dd = 100 * (a - b)
        sub2 = g[g.mont == "optimal"]
        a2 = sub2[sub2.norm == "minmax"].groupby("draw").q2.mean()
        b2 = sub2[sub2.norm == "vector"].groupby("draw").q2.mean()
        d2 = 100 * (a2 - b2)
        out.append(dict(kappa=kappa, referee=ref, mm_minus_vec_greedy=dd.mean(), se_g=dd.std(ddof=1) / np.sqrt(len(dd)),
                        mm_minus_vec_optimal=d2.mean(), se_o=d2.std(ddof=1) / np.sqrt(len(d2)), n=len(dd)))
    O = pd.DataFrame(out); O.to_csv(AN / "x5_contrast_by_referee.csv", index=False)
    print("=== X5 contraste mm - vec por normalizador-arbitro (pp)")
    print(O.round(2).to_string(index=False))
    print(R[(R.kappa == 200)].pivot_table(index=["agg", "mont", "norm"], columns="ref", values="q2").round(1).to_string())


if __name__ == "__main__":
    for name, fn in (("x1", x1), ("x2", x2), ("x4", x4), ("x5", x5)):
        if len(sys.argv) < 2 or sys.argv[1] in (name, "all"):
            try:
                fn()
            except Exception as e:
                import traceback; traceback.print_exc()
