# -*- coding: utf-8 -*-
"""
r3_physical.py -- E9 physical description: raw criterion values (natural units)
of the portfolios chosen by greedy SAW and TOPSIS under min--max and vector
normalisation, kappa=200, AHP weights.

For each draw and cell, the portfolio mean of every raw criterion is recorded;
the output is the mean across draws per cell and the paired difference
(min--max minus vector) with a 95% normal interval.

Usage: python scripts/r3_physical.py --draws 500 --seed 2027
Writes outputs/r3/physical/physical_draws.csv and physical_summary.csv.
"""
import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r3_core as rc  # noqa: E402
from mcdm_experiment import COL  # noqa: E402

CELLS = [("saw", "minmax"), ("saw", "vector"), ("topsis", "minmax"), ("topsis", "vector")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=500)
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--kappa", type=float, default=200.0)
    a = ap.parse_args()
    out = rc.ROOT / "outputs" / "r3" / "physical"
    out.mkdir(parents=True, exist_ok=True)
    inst = rc.Instance(rc.load_df_via())
    raw = {k: inst.df[COL[k]].to_numpy(dtype=float) for k in rc.COL_NAMES}
    W = rc.dirichlet_weights(rc.W_AHP, a.kappa, a.draws, a.seed)
    rows = []
    t0 = time.time()
    for d, w in enumerate(W):
        for agg, norm in CELLS:
            trio = list(inst.select(agg, norm, "greedy", w))
            rec = {"draw": d, "agg": agg, "norm": norm}
            for k in rc.COL_NAMES:
                rec[k] = float(raw[k][trio].mean())
            asp = raw["aspect"][trio]
            rec["aspect_se_share"] = float(((asp >= 90) & (asp <= 180)).mean())
            rows.append(rec)
        if (d + 1) % 50 == 0:
            print(f"[{d+1}/{a.draws}] {time.time()-t0:.0f}s", flush=True)
    D = pd.DataFrame(rows)
    D.to_csv(out / "physical_draws.csv", index=False)
    summ = []
    for agg in ("saw", "topsis"):
        mm = D[(D["agg"] == agg) & (D["norm"] == "minmax")].set_index("draw")
        ve = D[(D["agg"] == agg) & (D["norm"] == "vector")].set_index("draw")
        for k in rc.COL_NAMES + ["aspect_se_share"]:
            diff = mm[k] - ve[k]
            se = diff.std(ddof=1) / np.sqrt(len(diff))
            summ.append(dict(agg=agg, criterion=k, unit_col=COL.get(k, "share of southeast-facing sites"), minmax=mm[k].mean(), vector=ve[k].mean(),
                             diff=diff.mean(), lo=diff.mean() - 1.96 * se, hi=diff.mean() + 1.96 * se,
                             share_differs=float((mm[k] != ve[k]).mean())))
    S = pd.DataFrame(summ)
    S.to_csv(out / "physical_summary.csv", index=False)
    print(S.round(3).to_string(index=False))
    print(f"CONCLUIDO physical: {a.draws} draws, {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
