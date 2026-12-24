"""Data-quality status must not reward complete-but-implausible logs."""
import unittest

import numpy as np
import pandas as pd

from app.services.data_quality_service import assess_data_quality


def log(n=200, **overrides):
    rng = np.random.default_rng(0)
    data = {
        "GR": 60 + rng.normal(0, 8, n),
        "RT": 10 + rng.normal(0, 1, n),
        "RHOB": 2.4 + rng.normal(0, 0.03, n),
        "NPHI": 0.2 + rng.normal(0, 0.01, n),
    }
    data.update(overrides)
    return pd.DataFrame(data)


class DataQualityTests(unittest.TestCase):
    def test_clean_complete_log_is_excellent(self):
        q = assess_data_quality(log())
        self.assertEqual(q["status"], "excellent")
        self.assertEqual(q["issues"], [])

    def test_missing_curve_can_no_longer_score_good(self):
        q = assess_data_quality(log().drop(columns="NPHI"))
        self.assertEqual(q["score"], 75.0)  # completeness unchanged
        self.assertEqual(q["status"], "limited")
        self.assertEqual(q["missing_curves"], ["NPHI"])

    def test_null_sentinel_is_flagged_even_when_complete(self):
        gr = log().GR.to_numpy().copy()
        gr[:20] = -999.25
        q = assess_data_quality(log(GR=gr))
        self.assertEqual(q["curve_completeness"]["GR"], 100.0)
        self.assertEqual(q["status"], "limited")
        self.assertTrue(any(i["curve"] == "GR" for i in q["issues"]))

    def test_constant_curve_flagged(self):
        q = assess_data_quality(log(RHOB=np.full(200, 2.5)))
        self.assertTrue(q["curve_checks"]["RHOB"]["constant"])
        self.assertEqual(q["status"], "limited")

    def test_spikes_cap_at_good(self):
        rt = log().RT.to_numpy().copy()
        rt[::10] += 500.0
        q = assess_data_quality(log(RT=rt))
        self.assertEqual(q["status"], "good")

    def test_empty_log_does_not_divide_by_zero(self):
        q = assess_data_quality(pd.DataFrame({c: [] for c in ("GR", "RT", "RHOB", "NPHI")}))
        self.assertEqual(q["status"], "poor")


if __name__ == "__main__":
    unittest.main()
