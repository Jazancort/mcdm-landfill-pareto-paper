# DEV-SANT-SN-A5-001 — Post-seal S-N audit: A5 criterion distance restricted to Regadios
Date: 2026-11-04
Type: post-seal implementation discrepancy (code audit of `scripts/santiago_extract.py`)
Branch: S-N only

## PRESPEC declaration
DEV-SANT-A5-001 restricts A5 *exclusions* to `tipo_agric == "Regadios"` to avoid degeneracy (`N_adm = 0`), while keeping all agricultural classes for continuous criterion distances (`agri_all_utm`).

## Finding
In `extract_sn()` (`scripts/santiago_extract.py`), `agri_all_utm = agri_gdf` was defined on line 820 for the distance criterion, but line 822 passed `regadios_gdf` rather than `agri_all_utm` to `compute_dist_to_polygons()` for `dist_A5_criterion`.

## Handling and impact (Rule R4)
Sealed Stage 3–4 outputs (`df_santiago_sn.csv`, `mc_SN_raw.csv`, `mc_SN_e1_fix2.csv`) remain untouched per Rule R4 and the discrepancy is documented in `tab:sant-dev` and Limitations (§9.6). Note that A5 carries the smallest weight in the S-N model (`w_0 = 0.0163`).
