# -*- coding: utf-8 -*-
"""
r3_run.py -- Rodada 3 (CPU). Modos:

  validate   compara o nucleo com pareto_utils (3 draws)
  x1         precisao Monte Carlo: muitos draws, kappa e semente dados
  x2         grade de vetores de pesos nominais (um arquivo por vetor)
  x4         bootstrap de sitios: subamostras de N' sitios entre os 389

Resume: cada unidade grava um CSV e e pulada se o arquivo ja existir.
Uso: uv run python scripts/r3_run.py x1 --kappa 200 --seed 42 --draws 10000 --chunk 500
"""
import argparse, sys, time, json
from pathlib import Path
from multiprocessing import Pool
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r3_core as rc  # noqa: E402

OUTROOT = rc.ROOT / "outputs" / "r3"
_INST = None


def _init():
    global _INST
    _INST = rc.Instance(rc.load_df_via())


class _DfOnly:
    pass


def _init_df():
    global _INST
    _INST = _DfOnly()
    _INST.df = rc.load_df_via()


def nominal_vectors(n_total=50, seed=2026):
    m = len(rc.W_AHP)
    ranks = np.arange(1, m + 1)
    # ordem de importancia = ordem dos pesos AHP
    order = np.argsort(-rc.W_AHP)
    roc = np.zeros(m)
    for pos, j in enumerate(order, start=1):
        roc[j] = sum(1.0 / q for q in range(pos, m + 1)) / m
    rs = np.zeros(m)
    for pos, j in enumerate(order, start=1):
        rs[j] = (m - pos + 1)
    rs = rs / rs.sum()
    vecs = [("ahp", rc.W_AHP), ("equal", np.full(m, 1.0 / m)), ("roc", roc / roc.sum()), ("rs", rs)]
    rng = np.random.default_rng(seed)
    for i in range(n_total - len(vecs)):
        vecs.append((f"dir1_{i:02d}", rng.dirichlet(np.ones(m))))
    return vecs


def task_x2(args):
    idx, name, w_nom, kappa, n_draws, seed, outdir = args
    f = Path(outdir) / f"x2_{idx:02d}_{name}.csv"
    if f.exists() and f.stat().st_size > 0:
        return (name, "skip")
    t0 = time.time()
    df = rc.run_draws(_INST, w_nom, kappa, n_draws, seed + idx, tag=name, log_every=0)
    df.insert(0, "vec", name)
    df.to_csv(str(f) + ".tmp", index=False)
    Path(str(f) + ".tmp").replace(f)
    return (name, f"ok {time.time()-t0:.0f}s")


def task_x4(args):
    rep, subn, kappa, n_draws, seed, outdir = args
    f = Path(outdir) / f"x4_rep{rep:03d}.csv"
    if f.exists() and f.stat().st_size > 0:
        return (rep, "skip")
    t0 = time.time()
    rng = np.random.default_rng(seed + rep)
    base = _INST.df
    idx = np.sort(rng.choice(len(base), size=subn, replace=False))
    inst = rc.Instance(base.iloc[idx].reset_index(drop=True))
    df = rc.run_draws(inst, rc.W_AHP, kappa, n_draws, seed + 10_000 + rep, tag=f"rep{rep}", log_every=0)
    df.insert(0, "rep", rep)
    df.to_csv(str(f) + ".tmp", index=False)
    Path(str(f) + ".tmp").replace(f)
    meta = dict(rep=rep, n_sites=int(subn), n_trios=int(len(inst.trios)))
    (Path(outdir) / f"x4_rep{rep:03d}.json").write_text(json.dumps(meta))
    return (rep, f"ok {time.time()-t0:.0f}s trios={len(inst.trios):,}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["validate", "x1", "x2", "x4", "x5", "x6"])
    ap.add_argument("--kappa", type=float, default=200.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--draws", type=int, default=500)
    ap.add_argument("--chunk", type=int, default=500)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--vectors", type=int, default=50)
    ap.add_argument("--reps", type=int, default=100)
    ap.add_argument("--subn", type=int, default=250)
    ap.add_argument("--variant", choices=["noperm", "permrand"], default="noperm")
    ap.add_argument("--limit", type=int, default=0, help="limita unidades (teste de fumaca)")
    a = ap.parse_args()

    if a.mode == "validate":
        inst = rc.Instance(rc.load_df_via())
        print(f"Sites={inst.N} Trios={len(inst.trios):,}")
        bad = rc.validate_against_reference(inst, n_draws=3)
        print(f"VALIDATE: divergencias q2 vs pareto_utils = {bad}")
        sys.exit(1 if bad else 0)

    if a.mode == "x1":
        outdir = OUTROOT / "x1"
        outdir.mkdir(parents=True, exist_ok=True)
        inst = rc.Instance(rc.load_df_via())
        n_chunks = a.draws // a.chunk
        todo = 0
        for c in range(n_chunks):
            f = outdir / f"x1_k{int(a.kappa)}_s{a.seed}_c{c:03d}.csv"
            if f.exists() and f.stat().st_size > 0:
                print(f"[skip] {f.name}", flush=True)
                continue
            if a.limit and todo >= a.limit:
                break
            t0 = time.time()
            seed_c = int(np.random.SeedSequence([a.seed, int(a.kappa), c]).generate_state(1)[0])
            df = rc.run_draws(inst, rc.W_AHP, a.kappa, a.chunk, seed_c, tag=f"c{c}", draw_offset=c * a.chunk, log_every=0)
            df.to_csv(str(f) + ".tmp", index=False)
            Path(str(f) + ".tmp").replace(f)
            todo += 1
            print(f"[{c+1}/{n_chunks}] {f.name} {time.time()-t0:.0f}s", flush=True)
        print(f"CONCLUIDO x1 kappa={a.kappa} seed={a.seed}", flush=True)
        return

    if a.mode == "x2":
        outdir = OUTROOT / "x2"
        outdir.mkdir(parents=True, exist_ok=True)
        vecs = nominal_vectors(a.vectors)
        jobs = [(i, n, w, a.kappa, a.draws, a.seed, str(outdir)) for i, (n, w) in enumerate(vecs)]
        if a.limit:
            jobs = jobs[:a.limit]
        pd.DataFrame([dict(idx=i, name=n, **{f"w{j}": float(x) for j, x in enumerate(w)})
                      for i, (n, w) in enumerate(vecs)]).to_csv(outdir / "x2_vectors.csv", index=False)
        ok = skipped = 0
        t0 = time.time()
        with Pool(a.workers, initializer=_init) as pool:
            for k, (name, st) in enumerate(pool.imap_unordered(task_x2, jobs), start=1):
                skipped += st == "skip"
                ok += st != "skip"
                print(f"[{k}/{len(jobs)}] {name}: {st}  | {time.time()-t0:.0f}s", flush=True)
        print(f"CONCLUIDO x2: {ok} novos, {skipped} pulados, {time.time()-t0:.0f}s", flush=True)
        return

    if a.mode == "x5":
        outdir = OUTROOT / "x5"
        outdir.mkdir(parents=True, exist_ok=True)
        inst = rc.Instance(rc.load_df_via())
        n_chunks = a.draws // a.chunk
        for c in range(n_chunks):
            f = outdir / f"x5_k{int(a.kappa)}_s{a.seed}_c{c:03d}.csv"
            if f.exists() and f.stat().st_size > 0:
                print(f"[skip] {f.name}", flush=True)
                continue
            t0 = time.time()
            seed_c = int(np.random.SeedSequence([a.seed, int(a.kappa), c, 5]).generate_state(1)[0])
            df = rc.run_draws_refs(inst, rc.W_AHP, a.kappa, a.chunk, seed_c, draw_offset=c * a.chunk)
            df.to_csv(str(f) + ".tmp", index=False)
            Path(str(f) + ".tmp").replace(f)
            print(f"[{c+1}/{n_chunks}] {f.name} {time.time()-t0:.0f}s", flush=True)
        print(f"CONCLUIDO x5 kappa={a.kappa} seed={a.seed}", flush=True)
        return
    if a.mode == "x6":
        outdir = OUTROOT / "x6"
        outdir.mkdir(parents=True, exist_ok=True)
        df = rc.load_df_via()
        pcol = rc.COL["perm"]
        w_nom = rc.W_AHP.copy()
        ip = rc.COL_NAMES.index("perm")
        if a.variant == "permrand":
            rng0 = np.random.default_rng(777)
            df = df.copy()
            df[pcol] = rng0.permutation(df[pcol].values)
        inst = rc.Instance(df)
        n_chunks = a.draws // a.chunk
        for c in range(n_chunks):
            f = outdir / f"x6_{a.variant}_k{int(a.kappa)}_s{a.seed}_c{c:03d}.csv"
            if f.exists() and f.stat().st_size > 0:
                print(f"[skip] {f.name}", flush=True)
                continue
            t0 = time.time()
            seed_c = int(np.random.SeedSequence([a.seed, int(a.kappa), c, 6]).generate_state(1)[0])
            if a.variant == "noperm":
                keep = [j for j in range(len(w_nom)) if j != ip]
                wk = w_nom[keep] / w_nom[keep].sum()
                Wk = rc.dirichlet_weights(wk, a.kappa, a.chunk, seed_c)
                W = np.zeros((a.chunk, len(w_nom)))
                W[:, keep] = Wk
            else:
                W = rc.dirichlet_weights(w_nom, a.kappa, a.chunk, seed_c)
            out = []
            for d in range(a.chunk):
                for agg, norm, mont, q2, gap in inst.evaluate_draw(W[d]):
                    out.append((c * a.chunk + d, agg, norm, mont, q2, gap))
            pd.DataFrame(out, columns=["draw", "agg", "norm", "mont", "q2", "gap"]).to_csv(str(f) + ".tmp", index=False)
            Path(str(f) + ".tmp").replace(f)
            print(f"[{c+1}/{n_chunks}] {f.name} {time.time()-t0:.0f}s", flush=True)
        print(f"CONCLUIDO x6 {a.variant} kappa={a.kappa} seed={a.seed}", flush=True)
        return
    if a.mode == "x4":
        outdir = OUTROOT / "x4"
        outdir.mkdir(parents=True, exist_ok=True)
        jobs = [(r, a.subn, a.kappa, a.draws, a.seed, str(outdir)) for r in range(a.reps)]
        if a.limit:
            jobs = jobs[:a.limit]
        ok = skipped = 0
        t0 = time.time()
        with Pool(a.workers, initializer=_init_df) as pool:
            for k, (rep, st) in enumerate(pool.imap_unordered(task_x4, jobs), start=1):
                skipped += st == "skip"
                ok += st != "skip"
                print(f"[{k}/{len(jobs)}] rep{rep}: {st}  | {time.time()-t0:.0f}s", flush=True)
        print(f"CONCLUIDO x4: {ok} novos, {skipped} pulados, {time.time()-t0:.0f}s", flush=True)
        return


if __name__ == "__main__":
    main()
