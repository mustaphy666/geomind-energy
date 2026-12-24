"""Monte Carlo net-pay uncertainty: determinism, bounds, sensitivity and API."""
import asyncio
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path

import httpx
import numpy as np

from app.main import app
from app.services.uncertainty_service import Spread, run_net_pay_uncertainty
from app.services.welllog_service import depth_settings, las_to_dataframe, load_las_file

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "Demo01_m.las"
BASE = dict(vsh_model="linear", porosity_basis="total", sw_model="archie", phi_sh=None,
            r_sh=None, gr_clean=20.0, gr_shale=120.0, rho_matrix=2.65, rho_fluid=1.0,
            rw=0.05, a=1.0, m=2.0, n=2.0, vsh_cutoff=0.40, porosity_cutoff=0.10,
            sw_cutoff=0.60)


def run(**kw):
    las = load_las_file(str(FIXTURE))
    unit, step = depth_settings(las)
    return run_net_pay_uncertainty(las_to_dataframe(las), dict(BASE), depth_unit=unit,
                                   sample_step=step, **kw)


class UncertaintyTests(unittest.TestCase):
    def test_same_seed_reproduces_and_seeds_differ(self):
        a, b, c = run(draws=60, seed=1), run(draws=60, seed=1), run(draws=60, seed=2)
        self.assertEqual(a["net_pay"], b["net_pay"])
        self.assertEqual(a["sample_pay_probability"], b["sample_pay_probability"])
        self.assertNotEqual(a["sample_pay_probability"], c["sample_pay_probability"])

    def test_percentiles_ordered_and_probabilities_bounded(self):
        r = run(draws=80)
        p = r["net_pay"]
        self.assertLessEqual(p["p10"], p["p50"])
        self.assertLessEqual(p["p50"], p["p90"])
        self.assertTrue(all(0 <= x <= 1 for x in r["sample_pay_probability"]))
        self.assertEqual(len(r["depth"]), len(r["sample_pay_probability"]))
        self.assertGreaterEqual(r["probability_any_pay"], 0)

    def test_zero_width_ranges_collapse_to_deterministic_result(self):
        fixed = {k: Spread(BASE[k], BASE[k])
                 for k in ("rw", "m", "n", "gr_clean", "gr_shale", "rho_matrix")}
        r = run(draws=20, spreads=fixed)
        self.assertEqual(r["net_pay"]["p10"], r["net_pay"]["p90"])
        self.assertEqual(r["net_pay"]["p50"], r["base_net_pay"])
        self.assertEqual(r["sensitivity"], [])

    def test_wider_rw_range_cannot_narrow_the_spread(self):
        narrow = run(draws=120, spreads={"rw": Spread(0.049, 0.051)})
        wide = run(draws=120, spreads={"rw": Spread(0.02, 0.2)})
        span = lambda r: r["net_pay"]["max"] - r["net_pay"]["min"]
        self.assertGreaterEqual(span(wide), span(narrow))

    def test_rw_sensitivity_is_negative(self):
        # Saltier (lower) Rw lowers Sw, so more net pay. Higher Rw reduces it.
        r = run(draws=150, spreads={"rw": Spread(0.02, 0.2)})
        row = next(s for s in r["sensitivity"] if s["parameter"] == "rw")
        self.assertLess(row["rank_correlation"], 0)

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            run(draws=5)
        with self.assertRaises(ValueError):
            run(draws=20, spreads={"rw": Spread(0.1, 0.2)})  # base outside range
        with self.assertRaises(ValueError):
            run(draws=20, spreads={"rw": Spread(-0.1, 0.2)})
        with self.assertRaises(ValueError):
            run(draws=20, spreads={"bogus": Spread(0, 1)})

    def test_cutoffs_are_not_sampled(self):
        r = run(draws=20)
        for name in ("vsh_cutoff", "porosity_cutoff", "sw_cutoff"):
            self.assertNotIn(name, r["parameters"])

    def test_api_endpoint(self):
        async def call():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://test") as client:
                up = await client.post("/welllogs/upload",
                                       files={"file": (FIXTURE.name, FIXTURE.read_bytes())})
                well = up.json()["well_id"]
                ok = await client.post(f"/petrophysics/uncertainty/{well}",
                                       json={"draws": 30, "ranges": {"rw": {"low": 0.03, "high": 0.08}}})
                bad = await client.post(f"/petrophysics/uncertainty/{well}",
                                        json={"draws": 30, "ranges": {"rw": {"low": 0.06, "high": 0.08}}})
                missing = await client.post("/petrophysics/uncertainty/nope", json={})
                return ok, bad, missing

        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            ok, bad, missing = asyncio.run(call())
        self.assertEqual(ok.status_code, 200, ok.text)
        body = ok.json()
        self.assertEqual(body["draws"], 30)
        self.assertEqual(body["parameters"]["rw"]["low"], 0.03)
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()
