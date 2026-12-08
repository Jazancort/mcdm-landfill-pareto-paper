# DEV-SANT-SN-A6-001 — Post-seal S-N audit: A6 aerodrome 3,000 m exclusion omitted
Date: 2026-11-04
Type: post-seal implementation discrepancy (code audit of `scripts/santiago_extract.py`)
Branch: S-N only

## PRESPEC declaration
PRESPEC_SANTIAGO §5.3 and `apply_exclusion_sn()` (`scripts/santiago_extract.py`) declare an exclusion buffer of `< 3,000 m` around the Praia aerodrome (`dist_A6 >= 3000`).

## Finding
In `extract_sn()` (`scripts/santiago_extract.py`), the inline admissibility mask intentionally skipped the `A6 < 3,000 m` exclusion while retaining `dist_A6_aerodrome (m)` as a benefit criterion. Consequently, 5 of the 190 admissible sites in `results/santiago/df_santiago_sn.csv` lie between `1,688.4 m` and `2,298.5 m` from the aerodrome.

## Handling and sensitivity (Rule R4)
Sealed Stage 3–4 CSV outputs (`mc_SN_raw.csv`, `mc_SN_e1_fix2.csv`, `df_santiago_sn.csv`) were preserved untouched per Rule R4. A post-hoc sensitivity run (`scripts/run_sn_excl_sensitivity.py`) excluding all admissible sites with `dist_A6_aerodrome < 3,000 m` (`N_adm = 185`, `70,090` feasible trios) confirmed `S0`, `S1`, `S2`, `S5`, `S6`, `S7a`, and `S7b`, while `S3a` and `S3b` shifted from `CONFIRMED` (`99.2%` / `98.6%`) to `NOT CONFIRMED` (`100.0%` / `100.0%`) as binary `Q_2` saturated at marginal `TV_W = 0.053`. Continuous value regret (`S7a`, `S7b`) remained positive (`0.06` vs `0.45 pp`).
