# -*- coding: utf-8 -*-
"""
r3_partition.py -- E9 partition check: the Fogo factorial evaluated against
Pareto frontiers built on alternative groupings of the eleven criteria.

Partitions (criteria keep their min--max partial values and AHP weights):
  P3: the paper's three groups (F1 cost, F2 environment, F3 social), control
  P2: F1 and F2 merged into one minimised objective, F3 maximised
  P4: F2 split into water (rivers, coast, wells) and land (aspect, protected)

Usage: python scripts/r3_partition.py <partition> --kappa 200 --draws 2000 --chunk 250 --seed 1
Resumable: each chunk is written to outputs/r3/x7/ and skipped if present.
"""
import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r3_core as rc  # noqa: E402

EPS = rc.EPS
G2_WATER = {"rivers", "coast", "wells"}

PARTITIONS = {
    # each entry: list of (group name, sense) with sense = -1 minimise, +1 maximise
    "P3": None,
    "P2": None,
    "P4": None,
}


def group_of(k, part):
    if k in rc.F1_CRIT:
        base = 1
    elif k in rc.F2_CRIT:
        base = 2
    else:
        base = 3
    if part == "P3":
        return {1: 0, 2: 1, 3: 2}[base]
    if part == "P2":
        return {1: 0, 2: 0, 3: 1}[base]
    if part == "P4":
        if base == 2:
            return 1 if k in G2_WATER else 2
        return {1: 0, 3: 3}[base]
    raise ValueError(part)


SENSES = {"P3": [-1, -1, 1], "P2": [-1, 1], "P4": [-1, -1, -1, 1]}


def evaluate_draw(inst, w, part, col_group):
    g = len(SENSES[part])
    site = np.zeros((g, inst.N))
    for (c, _), wj, gi in zip(inst._cols, w, col_group):
        site[gi] += c * wj
    F = site[:, inst.T0] + site[:, inst.T1] + site[:, inst.T2]
    # orient every objective for maximisation
    F = F * np.array(SENSES[part])[:, None]
    rows = []
    for agg, norm, mont in rc.CELLS_8:
        idx = inst.trio_index(inst.select(agg, norm, mont, w))
        ft = F[:, idx][:, None]
        weak = (F >= ft - EPS).all(axis=0)
        strict = (F > ft + EPS).any(axis=0)
        weak[idx] = False
        rows.append((agg, norm, mont, int(not (weak & strict).any())))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("partition", choices=["P2", "P3", "P4"])
    ap.add_argument("--kappa", type=float, default=200.0)
    ap.add_argument("--draws", type=int, default=2000)
    ap.add_argument("--chunk", type=int, default=250)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    outdir = rc.ROOT / "outputs" / "r3" / "x7"
    outdir.mkdir(parents=True, exist_ok=True)
    inst = rc.Instance(rc.load_df_via())
    col_group = [group_of(k, a.partition) for k in rc.COL_NAMES]
    n_chunks = a.draws // a.chunk
    for c in range(n_chunks):
        f = outdir / f"x7_{a.partition}_k{int(a.kappa)}_s{a.seed}_c{c:03d}.csv"
        if f.exists() and f.stat().st_size > 0:
            print(f"[skip] {f.name}", flush=True)
            continue
        t0 = time.time()
        seed_c = int(np.random.SeedSequence([a.seed, int(a.kappa), c, 7]).generate_state(1)[0])
        W = rc.dirichlet_weights(rc.W_AHP, a.kappa, a.chunk, seed_c)
        out = []
        for d in range(a.chunk):
            for agg, norm, mont, q2 in evaluate_draw(inst, W[d], a.partition, col_group):
                out.append((c * a.chunk + d, agg, norm, mont, q2))
        pd.DataFrame(out, columns=["draw", "agg", "norm", "mont", "q2"]).to_csv(str(f) + ".tmp", index=False)
        Path(str(f) + ".tmp").replace(f)
        print(f"[{c+1}/{n_chunks}] {f.name} {time.time()-t0:.0f}s", flush=True)
    print(f"CONCLUIDO x7 {a.partition} kappa={a.kappa} seed={a.seed}", flush=True)


if __name__ == "__main__":
    main()
