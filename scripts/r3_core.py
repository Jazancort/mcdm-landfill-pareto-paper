# -*- coding: utf-8 -*-
"""
r3_core.py -- Nucleo reutilizavel da rodada 3 (CPU).

Replica o pipeline de mc_unified.py (Convention A, space A', k=3, 8 celulas
factoriais) sem depender de results/e1/e1_weights_k200.npy: os pesos sao
Dirichlet(kappa * w_nominal) gerados aqui com semente explicita.

Validacao: validate_against_reference() compara q2 e gap com as funcoes
canonicas (pareto_utils.build_pareto_utils) em poucos draws.
"""
import os, sys, time
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

if "MCDM_DATA_DIR" not in os.environ:
    _athena = "/home/julioazancort/scratch/mcdm"
    if os.path.exists(_athena):
        os.environ["MCDM_DATA_DIR"] = _athena

from mcdm_experiment import (  # noqa: E402
    load_data, impute_nan, COL, AHP_WEIGHTS, haversine_km, MIN_DIST_KM,
    _build_decision_matrix, greedy_trio, INV, COST, F1_CRIT, F2_CRIT, F3_CRIT, _norm,
)
from scoring import make_scorers  # noqa: E402

EPS = 1e-9
CELLS_8 = [
    ("saw", "minmax", "greedy"), ("saw", "minmax", "optimal"),
    ("saw", "vector", "greedy"), ("saw", "vector", "optimal"),
    ("topsis", "minmax", "greedy"), ("topsis", "minmax", "optimal"),
    ("topsis", "vector", "greedy"), ("topsis", "vector", "optimal"),
]
COL_NAMES = list(AHP_WEIGHTS.keys())
W_AHP = np.array(list(AHP_WEIGHTS.values()), dtype=np.float64)


def load_df_via():
    df_all, _, _ = load_data()
    df_imp = impute_nan(df_all)
    df_via = df_imp[df_imp[COL["protected"]] > 0].copy().reset_index(drop=True)
    return df_via


def build_trios(valid):
    n = valid.shape[0]
    parts = []
    for i in range(n - 2):
        js = np.flatnonzero(valid[i, i + 1:]) + i + 1
        for j in js:
            ks = np.flatnonzero(valid[i, j + 1:] & valid[j, j + 1:]) + j + 1
            if ks.size:
                t = np.empty((ks.size, 3), dtype=np.int32)
                t[:, 0] = i
                t[:, 1] = j
                t[:, 2] = ks
                parts.append(t)
    return np.concatenate(parts, axis=0)


class Instance:
    """Instancia de selecao de 3 sitios com as 8 celulas factoriais."""

    def __init__(self, df_via, min_dist=MIN_DIST_KM):
        self.df = df_via
        self.N = len(df_via)
        self.D = haversine_km(df_via["latitude (degrees)"].values,
                              df_via["longitude (degrees)"].values)
        valid = self.D >= min_dist
        self.trios = build_trios(valid)
        self.T0, self.T1, self.T2 = self.trios[:, 0], self.trios[:, 1], self.trios[:, 2]
        self.min_dist = min_dist
        X_via, benefit = _build_decision_matrix(df_via)
        X_adj = X_via.copy()
        for j, b in enumerate(benefit):
            if not b:
                X_adj[:, j] = 1.0 - X_via[:, j]
        norms = np.maximum(np.sqrt((X_via ** 2).sum(0)), 1e-12)
        self.saw_sc, self.topsis_sc = make_scorers(X_via, X_adj, norms, benefit)
        # colunas normalizadas por min-max dentro da propria instancia (space A')
        self._cols = []
        for k in COL_NAMES:
            x = df_via[COL[k]].values.astype(np.float64)
            if k == "aspect":
                c = np.where((x >= 90) & (x <= 180), 0.0, 1.0)
            elif k in INV:
                c = 1.0 - _norm(x, x)
            else:
                c = _norm(x, x)
            grp = 1 if k in F1_CRIT else (2 if k in F2_CRIT else 3)
            self._cols.append((c, grp))

    def objs(self, w):
        f1 = np.zeros(self.N)
        f2 = np.zeros(self.N)
        f3 = np.zeros(self.N)
        for (c, grp), wj in zip(self._cols, w):
            if grp == 1:
                f1 += c * wj
            elif grp == 2:
                f2 += c * wj
            else:
                f3 += c * wj
        return f1, f2, f3

    def trio_index(self, trio):
        a, b, c = sorted(int(t) for t in trio)
        m = (self.T0 == a) & (self.T1 == b) & (self.T2 == c)
        return int(np.flatnonzero(m)[0])

    def select(self, agg, norm, mont, w):
        sc = self.saw_sc(w, norm) if agg == "saw" else self.topsis_sc(w, norm)
        if mont == "greedy":
            return greedy_trio(sc, self.D, self.min_dist)
        st = sc[self.T0] + sc[self.T1] + sc[self.T2]
        return tuple(int(v) for v in self.trios[int(st.argmax())])

    def evaluate_draw(self, w):
        f1v, f2v, f3v = self.objs(w)
        F1 = f1v[self.T0] + f1v[self.T1] + f1v[self.T2]
        F2 = f2v[self.T0] + f2v[self.T1] + f2v[self.T2]
        F3 = f3v[self.T0] + f3v[self.T1] + f3v[self.T2]
        R1, R2, R3 = F1.max() - F1.min(), F2.max() - F2.min(), F3.max() - F3.min()
        rows = []
        for agg, norm, mont in CELLS_8:
            trio = self.select(agg, norm, mont, w)
            idx = self.trio_index(trio)
            f1t, f2t, f3t = float(F1[idx]), float(F2[idx]), float(F3[idx])
            weak = (F1 <= f1t + EPS) & (F2 <= f2t + EPS) & (F3 >= f3t - EPS)
            strict = (F1 < f1t - EPS) | (F2 < f2t - EPS) | (F3 > f3t + EPS)
            weak[idx] = False
            q2 = int(not (weak & strict).any())
            d1 = (f1t - F1) / R1
            d2 = (f2t - F2) / R2
            d3 = (F3 - f3t) / R3
            gap = float(max(0.0, np.minimum(np.minimum(d1, d2), d3).max()))
            if q2 == 1 and gap > EPS:
                raise AssertionError(f"q2=1 mas gap={gap:.3e} em {agg}/{norm}/{mont}")
            rows.append((agg, norm, mont, q2, round(gap, 10)))
        return rows


def dirichlet_weights(w_nom, kappa, n, seed):
    rng = np.random.default_rng(seed)
    return rng.dirichlet(kappa * np.asarray(w_nom, dtype=np.float64), size=n)


def run_draws(inst, w_nom, kappa, n_draws, seed, tag="", draw_offset=0, log_every=100):
    W = dirichlet_weights(w_nom, kappa, n_draws, seed)
    out = []
    t0 = time.time()
    for d in range(n_draws):
        for agg, norm, mont, q2, gap in inst.evaluate_draw(W[d]):
            out.append((draw_offset + d, agg, norm, mont, q2, gap))
        if log_every and (d + 1) % log_every == 0:
            el = time.time() - t0
            print(f"  [{tag}] draw {d+1}/{n_draws}  {el:.0f}s  ETA {el/(d+1)*(n_draws-d-1):.0f}s", flush=True)
    return pd.DataFrame(out, columns=["draw", "agg", "norm", "mont", "q2", "gap"])


def validate_against_reference(inst, n_draws=3, seed=7):
    """Compara com pareto_utils.build_pareto_utils em n_draws (fonte canonica)."""
    from pareto_utils import build_pareto_utils
    compute_objs, is_dominated, _ = build_pareto_utils(inst.df, COL_NAMES, inst.trios, eps=EPS)
    W = dirichlet_weights(W_AHP, 200, n_draws, seed)
    bad = 0
    for d in range(n_draws):
        w = W[d]
        f1v, f2v, f3v = compute_objs(w)
        F1 = f1v[inst.T0] + f1v[inst.T1] + f1v[inst.T2]
        F2 = f2v[inst.T0] + f2v[inst.T1] + f2v[inst.T2]
        F3 = f3v[inst.T0] + f3v[inst.T1] + f3v[inst.T2]
        mine = inst.evaluate_draw(w)
        for (agg, norm, mont, q2, gap) in mine:
            trio = inst.select(agg, norm, mont, w)
            ref = int(not is_dominated(trio, F1, F2, F3))
            if ref != q2:
                bad += 1
    return bad


REFEREES = ["mm", "vec", "z", "rank"]


def _ref_norm(x, ref):
    from scipy.stats import rankdata
    if ref == "mm":
        return _norm(x, x)
    if ref == "vec":
        mmx = _norm(x, x)
        return mmx / max(np.sqrt((mmx ** 2).sum()), 1e-12)
    if ref == "z":
        s = x.std()
        return (x - x.mean()) / (s if s > 0 else 1.0)
    if ref == "rank":
        return rankdata(x, method="average") / (len(x) + 1.0)
    raise ValueError(ref)


def _ref_cols(inst, ref):
    cols = []
    for k in COL_NAMES:
        x = inst.df[COL[k]].values.astype(np.float64)
        if k == "aspect":
            b = ((x >= 90) & (x <= 180)).astype(np.float64)
            c = 1.0 - _ref_norm(b, ref)
        elif k in INV:
            c = 1.0 - _ref_norm(x, ref)
        else:
            c = _ref_norm(x, ref)
        grp = 1 if k in F1_CRIT else (2 if k in F2_CRIT else 3)
        cols.append((c, grp))
    return cols


def evaluate_draw_refs(inst, w, ref_cols):
    """Q2 e gap das 8 celulas contra a fronteira de cada normalizador-arbitro."""
    trios = [(c, inst.select(*c, w)) for c in CELLS_8]
    idxs = [inst.trio_index(t) for _, t in trios]
    rows = []
    for ref, cols in ref_cols.items():
        f1 = np.zeros(inst.N); f2 = np.zeros(inst.N); f3 = np.zeros(inst.N)
        for (c, grp), wj in zip(cols, w):
            if grp == 1:
                f1 += c * wj
            elif grp == 2:
                f2 += c * wj
            else:
                f3 += c * wj
        F1 = f1[inst.T0] + f1[inst.T1] + f1[inst.T2]
        F2 = f2[inst.T0] + f2[inst.T1] + f2[inst.T2]
        F3 = f3[inst.T0] + f3[inst.T1] + f3[inst.T2]
        R1, R2, R3 = F1.max() - F1.min(), F2.max() - F2.min(), F3.max() - F3.min()
        for ((agg, norm, mont), _), idx in zip(trios, idxs):
            f1t, f2t, f3t = float(F1[idx]), float(F2[idx]), float(F3[idx])
            weak = (F1 <= f1t + EPS) & (F2 <= f2t + EPS) & (F3 >= f3t - EPS)
            strict = (F1 < f1t - EPS) | (F2 < f2t - EPS) | (F3 > f3t + EPS)
            weak[idx] = False
            q2 = int(not (weak & strict).any())
            gap = float(max(0.0, np.minimum(np.minimum((f1t - F1) / R1, (f2t - F2) / R2), (F3 - f3t) / R3).max()))
            rows.append((ref, agg, norm, mont, q2, round(gap, 10)))
    return rows


def run_draws_refs(inst, w_nom, kappa, n_draws, seed, draw_offset=0):
    ref_cols = {r: _ref_cols(inst, r) for r in REFEREES}
    W = dirichlet_weights(w_nom, kappa, n_draws, seed)
    out = []
    for d in range(n_draws):
        for ref, agg, norm, mont, q2, gap in evaluate_draw_refs(inst, W[d], ref_cols):
            out.append((draw_offset + d, ref, agg, norm, mont, q2, gap))
    return pd.DataFrame(out, columns=["draw", "ref", "agg", "norm", "mont", "q2", "gap"])