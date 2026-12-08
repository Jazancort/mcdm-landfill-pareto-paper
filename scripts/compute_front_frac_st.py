# -*- coding: utf-8 -*-
"""compute_front_frac_st.py — Compute FrontFracST and update macros_descriptive.tex.

Calculates |F(w0)| / |T| for the S-T branch (Santiago-Transfer, 3 objectives,
~16.7M trios) using the same logic as run_santiago_mc.py / compute_descriptive.py.
Updates results/santiago/descriptive_output.json and macros_descriptive.tex.

Usage (on Athena):
    cd ~/scratch/mcdm-landfill-pareto-paper
    uv run python scripts/compute_front_frac_st.py

Output: results/santiago/macros_descriptive.tex  (overwritten)
        results/santiago/descriptive_output.json  (updated with frontier_st)
"""

import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT    = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results" / "santiago"
DATA    = ROOT / "data" / "santiago"

# ── S-T configuration (mirrors run_santiago_mc.py) ────────────────────────────
ST_CRIT_COLS = [
    "dist_low_permeability (m)",
    "slope (degrees)",
    "dist_roads (m)",
    "dist_streams (m)",
    "slope_aspect (degrees)",
    "dist_coastline (m)",
    "dist_protected_area (m)",
    "dist_urban_core (m)",
    "dist_aerodrome (m)",
    "dist_cultivation (m)",
]
ST_BENEFIT = [False, False, False, True, True, True, True, True, True, True]
ST_GROUPS  = [[0, 1, 2], [3, 4, 5, 6], [7, 8, 9]]
ST_W0 = np.array([
    0.160847, 0.119577, 0.031746, 0.096296, 0.079365,
    0.073016, 0.069841, 0.175661, 0.107937, 0.085714,
], dtype=np.float64)
ST_W0 = ST_W0 / ST_W0.sum()
D_MIN_KM = 10.0


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def haversine_matrix(lat, lon):
    R = 6371.0
    la, lo = np.radians(lat), np.radians(lon)
    dlat = la[:, None] - la[None, :]
    dlon = lo[:, None] - lo[None, :]
    a = (np.sin(dlat/2)**2 +
         np.cos(la[:, None]) * np.cos(la[None, :]) * np.sin(dlon/2)**2)
    return 2 * R * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def build_trio_array(D: np.ndarray, dmin: float) -> np.ndarray:
    valid = (D >= dmin)
    ii, jj = np.where(np.triu(valid, k=1))
    n_pairs = len(ii)
    if n_pairs == 0:
        return np.empty((0, 3), dtype=np.int32)
    chunk_size = 2000
    trio_parts = []
    for start in range(0, n_pairs, chunk_size):
        end = min(start + chunk_size, n_pairs)
        bi = ii[start:end]
        bj = jj[start:end]
        pair_v = valid[bi] & valid[bj]
        k_arr  = np.arange(D.shape[0], dtype=np.int32)
        k_gt   = k_arr[None, :] > bj[:, None]
        all_v  = pair_v & k_gt
        pair_idx, k_idx = np.where(all_v)
        if len(pair_idx) == 0:
            continue
        trio_parts.append(np.column_stack([
            bi[pair_idx].astype(np.int32),
            bj[pair_idx].astype(np.int32),
            k_idx.astype(np.int32),
        ]))
    if not trio_parts:
        return np.empty((0, 3), dtype=np.int32)
    return np.concatenate(trio_parts, axis=0)


def pareto_front_size(F: np.ndarray) -> int:
    """GPU-accelerated Pareto dominance for k=3 objectives.

    Algorithm: sort by f0 descending; for each point i, only points j < i
    (in sorted order) can dominate i on f0.  Process in GPU blocks of BI.
    With n=16.7M and BI=100000: 167 outer blocks, each inner scan is at most
    BI x BI x 3 x 1 byte = 30 GB — too large.  Instead use BI x BJ with
    BJ=50000: 100k x 50k x 3 x 1 = 15 GB per sub-block — safe on 32 GB.

    Correctness: after sorting by f0 desc, point j can dominate point i only
    if j appears before i (f0[j] >= f0[i]).  So we only need to check
    candidates with index < i in sorted order.
    """
    import cupy as cp

    n, k = F.shape
    t_start = time.time()
    print(f"    Pareto dominance (GPU sort-scan): n={n:,} k={k}", flush=True)

    # Sort by f0 descending so dominators always have smaller sorted index
    order = np.argsort(-F[:, 0], kind='stable')
    Fs = F[order].astype(np.float32)   # sorted, CPU

    Fs_gpu = cp.asarray(Fs)            # (n, k) on GPU ~200 MB float32
    dominated = cp.zeros(n, dtype=cp.bool_)

    BI = 2000    # outer block (candidates to check)
    BJ = 50000   # inner block (potential dominators, always j < i in sorted order)
    # Memory per sub-block: BJ x BI x k x 4 bytes = 50k x 2k x 3 x 4 = 1.2 GB  OK

    n_outer = (n + BI - 1) // BI
    for b, i0 in enumerate(range(0, n, BI)):
        i1   = min(i0 + BI, n)
        Fi   = Fs_gpu[i0:i1]           # (BI, k) — points to test

        # Only j in [0, i1) can dominate points in [i0, i1) (sorted order)
        # (j >= i1 has f0[j] <= f0[i0] but could still dominate on f1,f2 only
        #  if f0[j]==f0[i0]; include j < i1 to be safe, exclude self)
        dom_any = cp.zeros(i1 - i0, dtype=cp.bool_)

        for j0 in range(0, i1, BJ):
            j1 = min(j0 + BJ, i1)
            Fj = Fs_gpu[j0:j1]         # (BJ, k)

            # dom[a, b] = Fj[a] dominates Fi[b]
            cmp_ge = cp.all(Fj[:, None, :] >= Fi[None, :, :], axis=2)   # (BJ, BI)
            cmp_gt = cp.any(Fj[:, None, :] >  Fi[None, :, :], axis=2)
            dom    = cmp_ge & cmp_gt

            # Remove self-domination
            a_idx  = cp.arange(j1 - j0, dtype=cp.int32)
            b_self = (j0 + a_idx) - i0
            valid  = (b_self >= 0) & (b_self < i1 - i0)
            dom[a_idx[valid], b_self[valid]] = False

            dom_any |= dom.any(axis=0)
            del cmp_ge, cmp_gt, dom

        dominated[i0:i1] = dom_any
        del dom_any
        cp.get_default_memory_pool().free_all_blocks()

        if b % 50 == 0 or b == n_outer - 1:
            elapsed = time.time() - t_start
            pct = (b + 1) / n_outer * 100
            eta = elapsed / (b + 1) * (n_outer - b - 1)
            print(f"    block {b+1:>5}/{n_outer}  {pct:5.1f}%  "
                  f"elapsed={elapsed:.0f}s  eta={eta:.0f}s", flush=True)

    # Map back to original order
    dominated_orig = cp.zeros(n, dtype=cp.bool_)
    dominated_orig[cp.asarray(order)] = dominated
    return int(cp.sum(~dominated_orig).item())


def main():
    st_csv  = RESULTS / "df_santiago_st.csv"
    sha_csv = sha256_file(st_csv)
    print(f"df_santiago_st.csv SHA: {sha_csv[:16]}", flush=True)

    df  = pd.read_csv(st_csv)
    adm = df[df["admissible"] == 1].copy().reset_index(drop=True)
    N   = len(adm)
    print(f"N_adm={N}", flush=True)

    # Build X_raw with aspect binary transform (mirrors load_branch_data)
    X_raw = np.zeros((N, len(ST_CRIT_COLS)), dtype=np.float64)
    for j, col in enumerate(ST_CRIT_COLS):
        raw = adm[col].values.astype(float)
        if col == "slope_aspect (degrees)":
            raw = np.where(raw < 0, 0.5, ((raw >= 90.0) & (raw <= 180.0)).astype(float))
        X_raw[:, j] = raw

    # mm-normalise
    xmin, xmax = X_raw.min(0), X_raw.max(0)
    rng  = xmax - xmin
    safe = rng > 1e-9
    X_mm = np.where(safe[None, :], (X_raw - xmin[None, :]) / rng[None, :], 0.5)

    # Benefit-adjust
    for j, is_ben in enumerate(ST_BENEFIT):
        if not is_ben:
            X_mm[:, j] = 1.0 - X_mm[:, j]

    # Group objectives (3 groups → 3 objectives per site, all to maximise)
    F_site = np.zeros((N, len(ST_GROUPS)), dtype=np.float64)
    for g_idx, crit_list in enumerate(ST_GROUPS):
        for j in crit_list:
            F_site[:, g_idx] += ST_W0[j] * X_mm[:, j]

    # Build trios
    lat = adm["latitude (degrees)"].values
    lon = adm["longitude (degrees)"].values
    print("Building distance matrix...", flush=True)
    D = haversine_matrix(lat, lon)
    print(f"Building trios (d_min={D_MIN_KM} km)...", flush=True)
    t0 = time.time()
    trios = build_trio_array(D, D_MIN_KM)
    n_trios = len(trios)
    print(f"n_trios={n_trios:,}  ({time.time()-t0:.1f}s)", flush=True)

    # Portfolio objectives: sum over 3 sites
    i0, i1, i2 = trios[:, 0], trios[:, 1], trios[:, 2]
    F_port = F_site[i0] + F_site[i1] + F_site[i2]

    print("Computing Pareto front...", flush=True)
    t1 = time.time()
    front_size = pareto_front_size(F_port)
    fraction   = front_size / n_trios * 100.0
    print(f"|F(w0)|={front_size:,}  |T|={n_trios:,}  fraction={fraction:.2f}%  ({time.time()-t1:.1f}s)", flush=True)

    frontier_st = {
        "n_adm":        N,
        "n_trios":      n_trios,
        "front_size":   front_size,
        "fraction_pct": round(fraction, 2),
        "sha_csv":      sha_csv,
        "input_shas":   {"df_santiago_st.csv": sha_csv},
    }

    # Update descriptive_output.json
    out_path = RESULTS / "descriptive_output.json"
    data = json.loads(out_path.read_text(encoding="utf-8"))
    data["frontier_st"] = frontier_st
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {out_path.name}", flush=True)

    # Rewrite macros_descriptive.tex: remove placeholder, append FrontFracST block
    macros_path = RESULTS / "macros_descriptive.tex"
    existing_lines = macros_path.read_text(encoding="utf-8").splitlines()
    lines = [l for l in existing_lines
             if "FrontFracST" not in l and "S-T frontier fraction: pending" not in l]
    # Strip trailing blank lines before appending
    while lines and lines[-1].strip() == "":
        lines.pop()
    lines += [
        "",
        "% S-T Pareto frontier fraction |F(w0)| / |T| (3-objective, nominal w0)",
        f"% df_santiago_st.csv SHA: {sha_csv[:16]}",
        f"\\newcommand{{\\FrontFracST}}{{{frontier_st['fraction_pct']}}}",
        f"% |F|={front_size}, |T|={n_trios}",
    ]
    macros_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {macros_path.name}", flush=True)

    print(f"\nFrontFracST = {fraction:.2f}%  (|F|={front_size:,}, |T|={n_trios:,})")


if __name__ == "__main__":
    main()
