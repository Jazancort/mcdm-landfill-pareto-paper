# DEV-SANT-SN-B2-001 — Post-seal S-N audit: B2 water-point 400 m buffer omitted
Date: 2026-11-04
Type: post-seal implementation discrepancy (code audit of `scripts/santiago_extract.py`)
Branch: S-N only

## PRESPEC declaration
Cabral (2012) / PRESPEC_SANTIAGO specify a `400 m` exclusion buffer around water points (`B2`).

## Finding
Neither `apply_exclusion_sn()` nor the inline admissibility mask in `extract_sn()` (`scripts/santiago_extract.py`) included a `dist_B2_waterpoints (m) >= 400` constraint.

## Handling and impact (Rule R4)
Inspection of `results/santiago/df_santiago_sn.csv` shows zero admissible sites with `dist_B2_waterpoints < 400 m` (minimum across all 190 admissible sites is `468.2 m`). The omission had zero effect on `df_santiago_sn.csv` and zero effect on any Stage 4 verdict.
