# DEV-SANT-R13-001: R13 Restoration of Pre-Specified S-N Exclusions and UTM Aspect (`DEC-01 (a')`)

- **Date:** 2026-12-07
- **Trigger:** Hostile A1 audit (Parecerista C / A / Red Team) uncovered that `extract_sn()` in `scripts/santiago_extract.py` overwrote `adm` inline without calling `apply_exclusion_sn()`, leaving 8 sites within `< 20 m` of streams (`B3`), plus violations of `A6 < 3,000 m`, `B2 < 400 m`, `C-5` (`B2` OSM count = 2 < 20), unprojected `Sobel` aspect in `EPSG:4326`, a silent `1.000` fallback in `classify_b1_pc()`, and `flat_cells_aspect = null`.
- **Justification (`DEC-01 (a')`):** Implementation did not match pre-specification (`PRESPEC_SANTIAGO_R13_AMEND.md`, git tag `prespec-santiago-amend-R13`, sealed R4 preserved verbatim at `results/santiago/sealed_r4_snapshot/`). `S-T` main admissibility (`dist_protected_area > 0`) was kept unchanged to preserve methodological symmetry with Fogo (`473 -> 389`), paired with an exploratory `S-T` realistic exclusion sensitivity.

## 1. Implementation Changes Applied

1. **`apply_exclusion_sn()` wired into `extract_sn()`:** enforced `B3 >= 20 m`, `B2 >= 400 m`, `A6 >= 3,000 m`, `A5` on `regadios_gdf` (per `DEV-SANT-A5-001`), and contingency `C-5` omitting `B2` -> `12` active criteria (`C-4 + C-5`), `N_adm = 178` (was `190`), `64,489` trios (was `77,995`).
2. **Projected aspect (`EPSG:32627`):** recomputed `aspect` on `DEM_UTM_TIF` (`EPSG:32627`, metric grid spacing) for both `S-T` and `S-N`; in `S-T`, `46 / 601` admissible sites flipped SE-facing class (`188 -> 178` admissible; `194 -> 184` across all `650` sites; median shift `5.60 deg`).
3. **Strict `classify_b1_pc()` & report hygiene:** replaced silent `1.000` fallback with explicit `ValueError` on unknown `cod_form`; populated `flat_cells_aspect = 0`.
4. **Exploratory `S-T` realistic exclusion sensitivity (`run_st_excl_sensitivity.py`):** filtered `601 -> 362` admissible sites (`239` removed by urban/aerodrome/cultivation/rivers/slope `> 20 deg` mask, `3,641,716` trios, `TV = 0.2631`). Every `S-T` empirical verdict (`S1..S7b`) remained invariant.

## 2. Side-by-Side Comparison: Sealed R4 vs Restored R13

### Stage 3b Descriptors

| Metric | S-T (R4) | S-T (R13 UTM) | S-N (R4) | S-N (R13 Restored) |
| :--- | :---: | :---: | :---: | :---: |
| Criteria (`M`) | 11 | 11 | 13 | 12 |
| `N_adm` | 601 | 601 | 190 | 178 |
| Valid trios | 16,699,705 | 16,699,705 | 77,995 | 64,489 |
| `TV` | 0.2315 | 0.231802 | 0.0977 | 0.086181 |
| `TV_B` | 0.1955 | 0.195520 | 0.0846 | 0.081072 |
| `TV_W` | 0.1555 | 0.155859 | 0.0566 | **0.046031 (< 0.05)** |
| `m_eff` | 4.49 | 4.486181 | 5.20 | 5.598916 |
| `S5` max point-mass | 0.6173 | 0.6173 | 0.0211 | 0.0225 |

### Empirical Predictions (`S0..S7b`, 13 empirical criteria + 3 deterministic checks)

| Item | S-T Verdict (R13) | S-N (R4 Sealed) | S-N (R13 Restored) |
| :--- | :--- | :--- | :--- |
| `S0` (det.) | PASS | PASS | PASS |
| `S1` | CONFIRMED | CONFIRMED | **INCONCLUSIVE** (`p_Holm = 0.057` at `k=25`) |
| `S2` | NOT CONFIRMED | NOT CONFIRMED | **NOT TESTABLE** (`TV_W = 0.0460 < 0.05`) |
| `S3a` | CONFIRMED | CONFIRMED | **NOT TESTABLE** (`TV_W < 0.05`) |
| `S3b` | NOT CONFIRMED | CONFIRMED | **NOT TESTABLE** (`TV_W < 0.05`) |
| `S4` (`K5`/`K6`) | DESCRIPTIVE | DESCRIPTIVE | DESCRIPTIVE |
| `S5` | NOT TESTABLE | CONFIRMED | **CONFIRMED** |
| `S6` | NOT CONFIRMED | CONFIRMED | **NOT TESTABLE** (`TV_W < 0.05`, `12.32 pp` exploratory) |
| `S7a` | CONFIRMED | CONFIRMED | **CONFIRMED** (`0.07 pp`, CI `[0.05, 0.09]`) |
| `S7b` | CONFIRMED | CONFIRMED | **NOT TESTABLE** (`TV_W < 0.05`, `0.07 < 0.67 pp`) |

## 3. Secondary Sensitivity Notes (`R13`)

- **`SENS-ZDTI-DISTRIB` (`W0_DISTRIB`, 12 criteria):** maximum absolute difference vs `W0` is **`5.2 pp`** at `kappa = 50, SAW_mm_grd` (`74.0% -> 79.2%`). In `kappa = 25`, draw `161` under `TOPSIS_mm_grd` hit a sequential greedy deadlock on `178` sites (2 sites chosen covered all remaining sites `< 10 km`); assigned `Q2 = 0` (`1/500` draws at `kappa = 25`, `1/12,004` total greedy calls).
- **SHA-256 Registry (`R13`):**
  - `santiago_predictions_v2.json`: `ef3e3b9bac7ba7bfda9e5f4c9154b71442878e63771533f9b5a2167b36a414f3`
  - `stage3b_descriptors.json`: `863faf7b6635df5d62509f827d09f87216273b3d2d37f677355238682d1f5a0c`
  - `mc_ST_raw.csv`: `df9a1ad0fdcca3ec3cf33e560fd25363bdc074838752f82ae3020d36472f6969`
  - `mc_SN_raw.csv`: `92201bde1ccd6fcf8eb7ed00d2fa0f5897723bafcf361e24e05e89ffe4b47153`
  - `sens_zdti_distrib.csv`: `a54fc0deef6e1be8` ([:16])
