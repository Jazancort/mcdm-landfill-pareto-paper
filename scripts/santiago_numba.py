# -*- coding: utf-8 -*-
"""Numba CPU parallel kernels for trio enumeration scoring and Pareto dominance checks."""

import numpy as np

try:
    from numba import njit, prange
    NUMBA_OK = True
except ImportError:
    NUMBA_OK = False


if NUMBA_OK:

    @njit(parallel=True)
    def opt_trios_multi(scores_mat: np.ndarray, trios: np.ndarray) -> np.ndarray:
        """Find optimal trio index (argmax sum of 3 site scores) for S score vectors in one pass."""
        S = scores_mat.shape[0]
        n = trios.shape[0]
        n_threads = 16
        chunk = (n + n_threads - 1) // n_threads
        t_best_v = np.full((n_threads, S), -1e300, dtype=np.float64)
        t_best_i = np.zeros((n_threads, S), dtype=np.int64)
        for tid in prange(n_threads):
            s = tid * chunk
            e = min(s + chunk, n)
            for sc_idx in range(S):
                lv = -1e300
                li = 0
                sv = scores_mat[sc_idx]
                for i in range(s, e):
                    v = sv[trios[i, 0]] + sv[trios[i, 1]] + sv[trios[i, 2]]
                    if v > lv:
                        lv = v
                        li = i
                t_best_v[tid, sc_idx] = lv
                t_best_i[tid, sc_idx] = li
        out = np.zeros(S, dtype=np.int64)
        for sc_idx in range(S):
            bv = -1e300
            bi = 0
            for tid in range(n_threads):
                if t_best_v[tid, sc_idx] > bv:
                    bv = t_best_v[tid, sc_idx]
                    bi = t_best_i[tid, sc_idx]
            out[sc_idx] = bi
        return out

    @njit(parallel=True)
    def check_dom_multi(F_site: np.ndarray, trios: np.ndarray,
                        queries: np.ndarray, eps: float = 1e-9) -> np.ndarray:
        """Check whether each of Q query objective vectors is Pareto-dominated by any valid trio."""
        n = trios.shape[0]
        Q = queries.shape[0]
        G = queries.shape[1]
        n_threads = 16
        chunk = (n + n_threads - 1) // n_threads
        hits = np.zeros((n_threads, Q), dtype=np.int8)
        for tid in prange(n_threads):
            s = tid * chunk
            e = min(s + chunk, n)
            for i in range(s, e):
                a = trios[i, 0]
                b = trios[i, 1]
                c = trios[i, 2]
                for q in range(Q):
                    if hits[tid, q] == 1:
                        continue
                    ge_all = True
                    gt_any = False
                    for g in range(G):
                        fg = F_site[a, g] + F_site[b, g] + F_site[c, g]
                        qg = queries[q, g]
                        if fg < qg - eps:
                            ge_all = False
                            break
                        if fg > qg + eps:
                            gt_any = True
                    if ge_all and gt_any:
                        hits[tid, q] = 1
        out = np.zeros(Q, dtype=np.bool_)
        for q in range(Q):
            for tid in range(n_threads):
                if hits[tid, q] == 1:
                    out[q] = True
                    break
        return out

    @njit(parallel=True)
    def v_stats_from_site(site_scores: np.ndarray, trios: np.ndarray) -> tuple:
        """Compute exact float64 (v_max, v_min, opt_idx, v_second, opt_idx_f32) without full-T array."""
        n = trios.shape[0]
        n_threads = 16
        chunk = (n + n_threads - 1) // n_threads
        t_max1 = np.full(n_threads, -1e300, dtype=np.float64)
        t_max2 = np.full(n_threads, -1e300, dtype=np.float64)
        t_idx1 = np.zeros(n_threads, dtype=np.int64)
        t_min  = np.full(n_threads, 1e300, dtype=np.float64)
        t_max_f32 = np.full(n_threads, np.float32(-1e30), dtype=np.float32)
        t_idx_f32 = np.zeros(n_threads, dtype=np.int64)
        for tid in prange(n_threads):
            s = tid * chunk
            e = min(s + chunk, n)
            m1 = -1e300
            m2 = -1e300
            i1 = 0
            mn = 1e300
            mf32 = np.float32(-1e30)
            if32 = 0
            for i in range(s, e):
                v = site_scores[trios[i, 0]] + site_scores[trios[i, 1]] + site_scores[trios[i, 2]]
                if v < mn:
                    mn = v
                if v > m1:
                    m2 = m1
                    m1 = v
                    i1 = i
                elif v > m2:
                    m2 = v
                vf32 = np.float32(v)
                if vf32 > mf32:
                    mf32 = vf32
                    if32 = i
            t_max1[tid] = m1
            t_max2[tid] = m2
            t_idx1[tid] = i1
            t_min[tid]  = mn
            t_max_f32[tid] = mf32
            t_idx_f32[tid] = if32
        g_max1 = -1e300
        g_max2 = -1e300
        g_idx1 = 0
        g_min  = 1e300
        g_mf32 = np.float32(-1e30)
        g_if32 = 0
        for tid in range(n_threads):
            if t_min[tid] < g_min:
                g_min = t_min[tid]
            if t_max1[tid] > g_max1:
                g_max2 = max(g_max1, t_max2[tid])
                g_max1 = t_max1[tid]
                g_idx1 = t_idx1[tid]
            elif t_max1[tid] > g_max2:
                g_max2 = t_max1[tid]
            if t_max2[tid] > g_max2 and t_max1[tid] != g_max1:
                g_max2 = max(g_max2, t_max2[tid])
            if t_max_f32[tid] > g_mf32:
                g_mf32 = t_max_f32[tid]
                g_if32 = t_idx_f32[tid]
        return float(g_max1), float(g_min), int(g_idx1), float(g_max2), int(g_if32)

else:

    def opt_trios_multi(scores_mat: np.ndarray, trios: np.ndarray) -> np.ndarray:
        t0, t1, t2 = trios[:, 0], trios[:, 1], trios[:, 2]
        return np.array([int((sv[t0] + sv[t1] + sv[t2]).argmax()) for sv in scores_mat], dtype=np.int64)

    def check_dom_multi(F_site: np.ndarray, trios: np.ndarray,
                        queries: np.ndarray, eps: float = 1e-9) -> np.ndarray:
        F_trios = F_site[trios[:, 0]] + F_site[trios[:, 1]] + F_site[trios[:, 2]]
        out = np.zeros(len(queries), dtype=bool)
        for q, f in enumerate(queries):
            dom = np.all(F_trios >= f - eps, axis=1) & np.any(F_trios > f + eps, axis=1)
            out[q] = bool(dom.any())
        return out

    def v_stats_from_site(site_scores: np.ndarray, trios: np.ndarray) -> tuple:
        V = site_scores[trios[:, 0]] + site_scores[trios[:, 1]] + site_scores[trios[:, 2]]
        v_max = float(V.max())
        v_min = float(V.min())
        opt_idx = int(V.argmax())
        v_second = float(np.partition(V, -2)[-2]) if len(V) >= 2 else v_max
        opt_f32 = int(V.astype(np.float32).argmax())
        return v_max, v_min, opt_idx, v_second, opt_f32
