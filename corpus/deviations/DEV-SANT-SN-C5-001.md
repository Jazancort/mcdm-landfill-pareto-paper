# DEV-SANT-SN-C5-001 — Post-seal S-N audit: C-5 B2 contingency trigger omitted
Date: 2026-11-04
Type: post-seal implementation discrepancy (code audit of `scripts/santiago_extract.py`)
Branch: S-N only

## PRESPEC declaration
PRESPEC_SANTIAGO Contingency C-5 triggers fallback handling when OSM water-point coverage for `B2` falls below 20 features (analogous to C-2 for wells in S-T and C-6 for `B3` streams in S-N).

## Finding
In `extract_sn()` (`scripts/santiago_extract.py`), only the `B3 < 20` fallback check (`[C-6]`) was implemented inside the OSM extraction loop; no parallel `< 20` feature check was coded for `B2` water points.

## Handling and impact (Rule R4)
Sealed Stage 3–4 files remain untouched per Rule R4. In `results/santiago/df_santiago_sn.csv`, `dist_B2_waterpoints (m)` spans 190 distinct distances across admissible candidates (`>= 468.2 m`), showing active OSM water-point features were used without constant fallback distances.
