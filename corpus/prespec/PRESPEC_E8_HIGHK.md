# PRESPEC_E8_HIGHK — Post-Hoc Extension for Portfolio Cardinality k > 3 via Benson's Efficiency Test

```
Status:     Pre-specified post-hoc extension written BEFORE implementing or running E8.
Parent:     PRESPEC.md, PRESPEC_E7_KAPPA.md (A1–A2).
Written:    2026-12-07
Applies to: R13-PO-03 / DEC-02 option (a'')
```

## 1. Research Question

Does the normalisation effect (`SAW/TOPSIS x mm/vec x greedy/opt`) observed at portfolio cardinality `k = 3` persist for larger portfolio sizes `k > 3` (`k = 5, 6` or `k = 5, 10`) without requiring exhaustive enumeration (`O(N^k)`) or full Pareto frontier approximation (`ε-constraint`)?

## 2. Pre-Data Geometric Feasibility Check (Critical Constraint)

Before fixing `k` values, maximum-packing (`max sum x_i` subject to `x_i + x_j <= 1` for `d_ij < d_min`) and greedy sequential feasibility were verified on the candidate coordinates:

1. **Fogo (`N = 389`, `d_min = 10 km`):**
   - Independence number `α(G) = 7` (`29,234` conflict edges). **`k = 10` is mathematically infeasible on Fogo at `d_min = 10 km`.**
   - Moreover, deterministic greedy sequential selection (`SAW`) stalls at **`4` mutually 10-km separated sites** (`[180, 268, 241, 51]`), meaning **greedy assembly fails feasibility even at `k = 5`** under `d_min = 10 km`.
2. **Fogo (`N = 389`, `d_min = 5 km`):**
   - Greedy `SAW` reaches `16` sites, so **both `greedy` and `optimal` assembly are feasible for all `k in {5, 10}`**.
3. **Santiago `S-T` (`N = 601`, `d_min = 10 km`):**
   - Independence number `α(G) = 14` (`39,289` conflict edges), allowing `k in {3, 5, 10}` for MILP clique benchmarks and `k = 5` for full factorial comparisons.

## 3. Experimental Design

### Part A — Technical MILP Formulation Note (Supplementary Material)
- Compare pairwise conflict cuts (`x_i + x_j <= 1`) against maximal-clique inequalities (Erkut et al., 1996) on `S-T` (`N = 601`, `d_min = 10 km`) and Fogo (`N = 389`, `d_min = 10 km` for `k in {3, 5, 7}` and `d_min = 5 km` for `k in {3, 5, 10}`), reporting LP relaxation gap, clique count, and HiGHS solve time.

### Part B — High-Cardinality Factorial (`E8`, κ = 200, 500 draws, Fogo seed 42)
- **Exact Pareto Efficiency Check (`Q_2`) via Benson (1978) MILP:**
  For any portfolio `t` (`sum t_i = k`) with group objective vector `(F_1(t), F_2(t), F_3(t))` (`G_1, G_2` cost; `G_3` benefit):
  ```
  max   δ_1 + δ_2 + δ_3
  s.t.  F_1(x) + δ_1 <= F_1(t)
        F_2(x) + δ_2 <= F_2(t)
        F_3(x) - δ_3 >= F_3(t)
        δ_1, δ_2, δ_3 >= 0
        sum_i x_i = k
        clique separation constraints (d_min)
        x_i in {0, 1}
  ```
  Portfolio `t` is Pareto-efficient iff optimal objective `<= 1e-9` (`tol = 1e-9` matching `k = 3` precision). Note: solver must first validate `100%` agreement against the `181`-trio exhaustive frontier on Fogo `k = 3` (`500` draws x `8` cells) before running `k > 3`.
- **Exact Minimax Gap (`Q_3`) via MILP:**
  `Λ_ℓ = max_{T} F_ℓ - min_{T} F_ℓ` computed via 6 single-objective MILPs (`min`/`max` per `F_ℓ`), then `max { z : z <= ΔF_ℓ(x, t) / Λ_ℓ, sum x_i = k, separation, x in {0,1}^N }`. (Ideal/nadir frontier sensitivity remains restricted to `k = 3`, where exact nadir is known.)
- **Scope (`8` cells: `SAW/TOPSIS x mm/vec x greedy/opt`, Convention A, `κ = 200`):**
  1. **Primary Fogo `k > 3` sweep (`d_min = 5 km`, `k in {5, 10}`):** Full `8`-cell comparison where both greedy and optimal assemblies are feasible.
  2. **Fogo `d_min = 10 km` at `k = 5` (optimal assembly + greedy infeasibility rate):** Evaluates `optimal` (`SAW/TOPSIS x mm/vec`) at `k = 5` and records the exact draw-level infeasibility fraction of greedy selection when `k = 5 > 4`.
  3. **Santiago `S-T` (`d_min = 10 km`, `k = 5`):** Confirms persistence on the larger `601`-site island (`α(G) = 14`), using `S-T` `k = 200` seed (`17`).

## 4. Hypotheses and Decision Criteria (Registered Pre-Run)

1. **H-E8-1 (Normalisation gap persists under `d_min = 5 km`):** For both `k = 5` and `k = 10`, `Q_2(SAW, mm, greedy) - Q_2(SAW, vec, greedy) > 0` with `95%` paired bootstrap CI (`B = 2000`) strictly above `0` (and lower bound exceeding equivalence margin `Δ = 2.5 pp` where substantial).
2. **H-E8-2 (Assembly rescues feasibility and efficiency at `d_min = 10 km`, `k = 5`):** Under `d_min = 10 km` on Fogo, greedy fails to reach `k = 5` on a majority of draws, whereas clique-MILP finds feasible portfolios on `100%` of draws with `Q_2(SAW, mm, opt) = 100.0%` (Proposition 1).
3. **H-E8-3 (`TOPSIS` invariance under `opt` vs `greedy`):** `Q_2(TOPSIS, vec, opt) > Q_2(TOPSIS, vec, greedy)` for `k in {5, 10}` (`d_min = 5 km`).

All cells and failure/infeasibility counts will be reported verbatim regardless of direction.
