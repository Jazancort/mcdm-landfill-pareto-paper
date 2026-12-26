# -*- coding: utf-8 -*-
"""Regression tests for Santiago Stage 2 extraction fixes (Amendment R13)."""

import sys
import unittest
from pathlib import Path

import geopandas as gpd
import numpy as np
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import santiago_extract as se  # noqa: E402


def _base_sn_arrays(n: int = 1) -> dict[str, np.ndarray]:
    """Return a valid S-N criterion array dictionary passing every exclusion threshold."""
    return {
        "dist_A1":  np.full(n, 600.0),
        "dist_A2":  np.full(n, 600.0),
        "dist_A3":  np.full(n, 100.0),
        "dist_A4":  np.full(n, 600.0),
        "dist_A5":  np.full(n, 50.0),
        "dist_A6":  np.full(n, 3500.0),
        "dist_A7":  np.full(n, 600.0),
        "B1_score": np.full(n, 0.472),
        "dist_B2":  np.full(n, 500.0),
        "dist_B3":  np.full(n, 50.0),
        "slope":    np.full(n, 10.0),
        "dist_D2":  np.full(n, 600.0),
    }


def _dummy_gdf(n: int = 1) -> gpd.GeoDataFrame:
    pts = [Point(850000.0 + i * 1000.0, 1650000.0) for i in range(n)]
    return gpd.GeoDataFrame(geometry=pts, crs="EPSG:32627")


class TestSantiagoExtractR13(unittest.TestCase):
    """Verify S-N exclusion enforcement, B1 strict mapping, C-4/C-5 weights, and UTM aspect."""

    def test_apply_exclusion_sn_boundaries(self) -> None:
        """Verify every Cabral S-N buffer rejects below threshold and keeps at exact boundary."""
        cases = [
            ("dist_B3", 19.99, 20.0),
            ("dist_A6", 2999.99, 3000.0),
            ("dist_B2", 399.99, 400.0),
            ("dist_A1", 499.99, 500.0),
            ("dist_A3", 79.99, 80.0),
            ("dist_A4", 499.99, 500.0),
            ("dist_A5", 0.0, 0.1),
            ("dist_A7", 499.99, 500.0),
            ("slope", 20.01, 20.0),
            ("dist_D2", 499.99, 500.0),
            ("B1_score", 0.0, 0.472),
        ]
        gdf = _dummy_gdf(2)
        for key, bad_val, ok_val in cases:
            with self.subTest(key=key):
                arrs = _base_sn_arrays(2)
                arrs[key][0] = bad_val
                arrs[key][1] = ok_val
                mask = se.apply_exclusion_sn(gdf, arrs)
                self.assertEqual(list(mask), [False, True])

    def test_classify_b1_pc_all_geojson_codes_and_strict_unknown(self) -> None:
        """All cod_form values in geologia_santiago_wfs.geojson map cleanly; unknowns raise."""
        self.assertTrue(se.GEOL_GEOJSON.exists())
        self.assertTrue(se.AGRI_GEOJSON.exists())
        geol = gpd.read_file(se.GEOL_GEOJSON)
        for val in geol["cod_form"].unique():
            unit, score = se.classify_b1_pc(val)
            self.assertIn(unit, {"Base", "Intermedia", "Recente"})
            self.assertIn(score, {0.0, 0.472, 1.0})
        with self.assertRaisesRegex(ValueError, "Unknown cod_form"):
            se.classify_b1_pc("INVALID_UNIT_XYZ")

    def test_w_cabral_c4_c5_renormalisation(self) -> None:
        """W_CABRAL omits A2 (C-4) and B2 (C-5), leaving 12 criteria summing to 1.0."""
        self.assertEqual(len(se.W_CABRAL), 12)
        self.assertNotIn("A2", se.W_CABRAL)
        self.assertNotIn("B2", se.W_CABRAL)
        self.assertTrue(np.isclose(sum(se.W_CABRAL.values()), 1.0, atol=1e-12))

    def test_extract_dem_values_uses_utm27(self) -> None:
        """DEM extraction runs on EPSG:32627 projected raster and returns valid azimuths."""
        self.assertTrue(se.DEM_UTM_TIF.exists())
        gdf = gpd.GeoDataFrame(geometry=[Point(857000.0, 1656000.0)], crs="EPSG:32627")
        slope_v, asp_v = se.extract_dem_values(gdf, se.DEM_GEO_TIF, se.DEM_UTM_TIF)
        self.assertTrue(np.isfinite(slope_v[0]))
        self.assertTrue((asp_v[0] == -1.0) or (0.0 <= asp_v[0] < 360.0))


if __name__ == "__main__":
    unittest.main()
