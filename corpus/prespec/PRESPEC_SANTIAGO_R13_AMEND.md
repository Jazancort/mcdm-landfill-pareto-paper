# PRESPEC_SANTIAGO — Amendment R13: Pre-registered Fidelity Restoration & Aspect CRS Fix

```
Status:     Pre-registered amendment (R13) created BEFORE re-running Santiago extraction
            or Monte Carlo evaluation for the corrected S-N / UTM-aspect run.
Parent:     PRESPEC_SANTIAGO.md + Amendments A5, A5a, A5b.
Written:    2026-12-07
Applies to: R13-GIS-01 (DEC-01 option a')
```

## 1. Purpose and Scope (Why R4 Re-opening Preserves Integrity)

Two distinct issues were identified in post-seal A1 peer review of the Santiago pipeline (`scripts/santiago_extract.py`):

1. **Implementation mismatch vs pre-specification in S-N (restored here):**
   `extract_sn()` bypassed `apply_exclusion_sn()` with an incomplete inline mask and introduced five departures from `PRESPEC_SANTIAGO.md` (and `DEV-SANT-A5-001`):
   - Omitted `B3 < 20 m` stream buffer (`8` sites at `2.10–18.71 m` illegally retained).
   - Omitted `A6 < 3000 m` aerodrome buffer (`5` sites at `1,688–2,299 m` illegally retained).
   - Omitted `B2 < 400 m` water-point buffer check in both `extract_sn()` and `apply_exclusion_sn()`.
   - Omitted contingency `C-5` (`B2 < 20` OSM features; actual count in S-N + 1 km buffer = `2`, INGRH unavailable -> omit `B2` as evaluation criterion and renormalise remaining `12` Cabral leaf weights).
   - **A5 retention note (false-positive audit cleanup):** `DEV-SANT-SN-A5-001` originally flagged passing `regadios_gdf` instead of `agri_all_utm` into `dist_A5_criterion`. Checking `carta_agricola_st_wfs.geojson` confirms that the 7 `tipo_agric` polygons form a wall-to-wall partition of Santiago (making `dist == 0.0` for all `178` sites under `agri_all_utm`). Retaining `regadios_gdf` for both distance and exclusion strictly matches `DEV-SANT-A5-001` (`L78`: *"dist_A5_agriculture = distance from candidate site to nearest Regadios polygon"*).
   Restoring `S-N` to match the pre-specified Cabral (2012) exclusion buffers and contingency `C-5` eliminates code-level defects rather than selecting outcomes post hoc.

2. **Metric grid distortion in DEM aspect (fixed in both S-T and S-N):**
   `extract_dem_values()` computed the 3x3 finite-difference gradient on the `EPSG:4326` degree grid (`DEM_GEO_TIF`), introducing `cos(lat) ≈ 0.966` E-W vs N-S anisotropy. Aspect is recomputed with Horn's 3x3 gradient (`gdaldem aspect` metric formula) directly on the projected `EPSG:32627` DEM (`dem_santiago_utm27.tif`, `30 m x 30 m` pixels). For diagnostic transparency, the exact count of candidate sites whose S-T binary `SE-facing` class (`[90°, 180°]`) changes relative to the sealed `EPSG:4326` grid will be computed and reported.

3. **Unchanged elements (frozen across R13):**
   - **S-T main admissibility rule (`apply_exclusion_st`):** UNCHANGED (`dist_protected_area > 0`), matching the source Fogo methodology (`473 -> 389`). To address GIS realism concerns without breaking comparability with Fogo, a **post-hoc exploratory sensitivity** on S-T (excluding urban core `= 0`, aerodrome `= 0`, slope `> 20°`, streams `< 20 m`, and protected `< 500 m`) is added and clearly labelled exploratory.
   - **`B1` categorical mapping (`classify_b1_pc`):** `_PC_UNIT` table verified against all `27` distinct `cod_form` strings (`+ 136` nulls -> `Intermedia`) in `geologia_santiago_wfs.geojson`. The silent `"Base"` fallback is replaced with an explicit `ValueError`.
   - **All `16` pre-specified items (`3` deterministic checks `S0, K1, K2` + `13` empirical predictions), decision rules, `B = 2000`, `Δ = 2.5 pp`, Holm procedures, and `SeedSequence.spawn(2)` seeds (Amendment A5b):** UNCHANGED.
   - **Extraction provenance:** `write_report()` populates `"flat_cells_aspect"` (no longer `null`) and logs `C-5` status.

## 2. Updated Weight Vector for S-N under C-4 + C-5 (12 Criteria)

Dropping `A2` (`3.14`, per `C-4`) and `B2` (`10.15`, per `C-5`, OSM features = `2 < 20`, INGRH unavailable) from `_W_CABRAL_ORIG` leaves sum `= 100.00 - 3.14 - 10.15 = 86.71`, renormalised proportionally across `12` criteria within the same four Cabral groups (`A = {A1, A3, A4, A5, A6, A7}`, `B = {B1, B3}`, `C = {C1, C2}`, `D = {D1, D2}`).

## 3. Protocol & Outcome Acceptance Commitment

1. Commit fixed `scripts/santiago_extract.py` and regression tests (`tests/test_santiago_extract_r13.py`) asserting zero violations of `B3 < 20 m`, `A6 < 3000 m`, `B2 < 400 m`, `slope > 20°`, etc., and strict error on unknown `cod_form`.
2. Tag commit as `prespec-santiago-amend-R13` **before** running extraction or Monte Carlo.
3. Log `DEV-SANT-R13-*` in `tab:sant-dev` (`supplementary.tex`) with reason *"implementation did not match pre-specification"*.
4. Report sealed vs corrected verdicts side-by-side in `supplementary.tex` for all `13` empirical predictions (`S1–S7b`, `K3–K6`), accepting all outcomes identically whether `S3a`/`S3b` hold or flip.
