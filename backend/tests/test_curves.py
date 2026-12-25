"""Curve names and units from other companies."""
import unittest
from pathlib import Path

import lasio
import numpy as np

from app.services.curve_service import convert, match_curves
from app.services.trust_service import assess_trust
from app.services.welllog_service import las_to_dataframe

SALT = Path(__file__).resolve().parent / "fixtures" / "FORCE_17_11-1_salt.las"


def renamed(names=None, units=None):
    las = lasio.read(str(SALT))
    for old, unit in (units or {}).items():
        las.curves[old].unit = unit
    for old, new in (names or {}).items():
        las.curves[old].mnemonic = new
    return las


class CurveTests(unittest.TestCase):
    def test_common_names_give_the_same_data(self):
        first = las_to_dataframe(renamed())
        other = las_to_dataframe(renamed({"GR": "SGR", "RHOB": "RHOZ", "NPHI": "TNPH", "DTC": "DT", "RT": "LLD"}),
                                 rt_curve="LLD", nphi_curve="TNPH")
        for name in ("GR", "RHOB", "NPHI", "RT", "SONIC"):
            np.testing.assert_allclose(first[name], other[name])
        self.assertEqual(other.attrs["curves"]["GR"], "SGR")

    def test_trust_reads_the_same_curves(self):
        las = renamed({"GR": "SGR", "RHOB": "ZDEN", "RT": "AT90"})
        self.assertEqual(assess_trust(las, "m")["shares"], assess_trust(renamed(), "m")["shares"])

    def test_shallow_resistivity_is_offered_but_never_picked(self):
        found = match_curves(renamed({"RT": "MSFL"}))["RT"]
        self.assertIsNone(found["curve"])
        self.assertEqual([o["curve"] for o in found["options"]], ["MSFL"])

    def test_density_correction_is_not_offered_as_density(self):
        las = renamed({"NPHI": "DRHO"}, {"NPHI": "g/cm3"})
        self.assertNotIn("DRHO", [o["curve"] for o in match_curves(las)["RHOB"]["options"]])

    def test_blank_units(self):
        values, note = convert("RHOB", [2300, 2400, 2500], "", "DEN")
        self.assertAlmostEqual(values[1], 2.4)
        self.assertIn("kg/m3", note)
        self.assertAlmostEqual(convert("NPHI", [20, 30, 25], "", "CNL")[0][0], .2)
        with self.assertRaisesRegex(ValueError, "density unit"):
            convert("RHOB", [90, 95, 99], "", "DEN")
        with self.assertRaisesRegex(ValueError, "density unit"):
            convert("RHOB", [2.3, 2.4], "counts", "DEN")

    def test_one_curve_cannot_fill_two_roles(self):
        with self.assertRaisesRegex(ValueError, "two different logs"):
            las_to_dataframe(renamed(), rt_curve="GR")

    def test_choosing_another_gamma_ray_keeps_the_first(self):
        las = renamed(); las.append_curve("CGR", las["GR"] - 5, unit="gAPI")
        data = las_to_dataframe(las, gr_curve="CGR")
        np.testing.assert_allclose(data.GR, las["CGR"])
        np.testing.assert_allclose(data.GR_IN_FILE, las["GR"])


if __name__ == "__main__":
    unittest.main()
