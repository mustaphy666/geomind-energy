"""Trust check: salt, spacing, units and API behaviour on a real FORCE 2020 slice."""
import asyncio
import tempfile
import tracemalloc
import unittest
from contextlib import chdir
from pathlib import Path

import httpx
import lasio
import numpy as np
import pandas as pd

from app.main import app
from app.services.trust_service import assess_trust, load_model, relative_gamma, unfamiliarity

FIX = Path(__file__).resolve().parent / "fixtures"
SALT = FIX / "FORCE_17_11-1_salt.las"


def salt():
    return lasio.read(str(SALT))


def share(result, light, top, base):
    rows = [i for i in result["intervals"] if i["top"] >= top - .2 and i["base"] <= base + .2]
    return sum(i["thickness_m"] for i in rows if i["light"] == light) / sum(i["thickness_m"] for i in rows)


class TrustTests(unittest.TestCase):
    def test_untaught_salt_is_red(self):
        # Halite was never a training class; labelled salt starts at 2530.6 m.
        r = assess_trust(salt(), "m")
        inside = [i for i in r["intervals"] if i["top"] < 2660 and i["base"] > 2545]
        self.assertFalse([i for i in inside if i["light"] == "green"])
        novel = [i for i in r["intervals"] if "unlike" in i["reason"] and i["base"] > 2535]
        self.assertGreater(sum(i["thickness_m"] for i in novel), 60)

    def test_intervals_cover_the_log_once(self):
        r = assess_trust(salt(), "m")
        self.assertAlmostEqual(sum(r["shares"].values()), 1)
        for a, b in zip(r["intervals"], r["intervals"][1:]):
            self.assertLess(a["base"], b["top"])

    def test_feet_match_metres(self):
        las = salt(); m = assess_trust(las, "m")
        las.curves[0].data = las.curves[0].data / 0.3048
        ft = assess_trust(las, "ft")
        for k in m["shares"]:
            self.assertAlmostEqual(m["shares"][k], ft["shares"][k], places=6)
        self.assertAlmostEqual(ft["intervals"][0]["top"] * .3048, m["intervals"][0]["top"], places=3)

    def test_units_convert_or_refuse(self):
        base = assess_trust(salt(), "m")
        las = salt()
        las.curves["RHOB"].data = las.curves["RHOB"].data * 1000; las.curves["RHOB"].unit = "kg/m3"
        las.curves["DTC"].data = las.curves["DTC"].data / .3048; las.curves["DTC"].unit = "us/m"
        self.assertAlmostEqual(assess_trust(las, "m")["shares"]["red"], base["shares"]["red"], places=2)
        las.curves["DTC"].unit = "furlongs"
        with self.assertRaisesRegex(ValueError, "sonic unit"):
            assess_trust(las, "m")

    def test_finer_sampling_gives_similar_answer(self):
        las = salt(); old = las.index; new = np.arange(old[0], old[-1], .076)
        fine = lasio.LASFile(); fine.append_curve("DEPT", new, unit="m")
        for c in las.curves[1:]:
            fine.append_curve(c.mnemonic, np.interp(new, old, c.data), unit=c.unit)
        a, b = assess_trust(las, "m")["shares"], assess_trust(fine, "m")["shares"]
        self.assertAlmostEqual(a["red"], b["red"], delta=.05)

    def test_gamma_ray_alone_is_all_red(self):
        las = salt()
        for c in ("RHOB", "NPHI", "DTC"):
            las.delete_curve(c)
        r = assess_trust(las, "m")
        self.assertEqual(r["shares"]["red"], 1)
        self.assertIn("RHOB", " ".join(r["warnings"]))

    def test_missing_resistivity_lowers_the_trust_figure(self):
        full = assess_trust(salt(), "m")
        las = salt(); las.delete_curve("RT")
        without = assess_trust(las, "m")
        self.assertIn("RDEP", without["tested_without"])
        self.assertNotIn("RDEP", full["tested_without"])
        self.assertLess(without["validation"]["green"], full["validation"]["green"])

    def test_mostly_empty_curve_counts_as_missing(self):
        las = salt(); v = las.curves["RT"].data.copy(); v[: int(len(v) * .8)] = np.nan
        las.curves["RT"].data = v
        self.assertIn("RDEP", assess_trust(las, "m")["tested_without"])

    def test_relative_gamma_ignores_a_shifted_baseline(self):
        gr = 60 + 30 * np.sin(np.arange(3000) / 40)
        np.testing.assert_allclose(relative_gamma(gr), relative_gamma(gr + 25), atol=1e-3)

    def test_coarse_log_refused(self):
        with self.assertRaisesRegex(ValueError, "apart"):
            assess_trust(lasio.read(str(FIX / "Demo01_m.las")), "m")

    def test_memory_fits_a_small_server(self):
        model = load_model()
        logs = pd.DataFrame(np.tile([[60, 2.3, .3, 100, .3]], (3000, 1)), columns=["GR", "RHOB", "NPHI", "DTC", "RDEP"])
        tracemalloc.start()
        unfamiliarity(logs, model)
        peak = tracemalloc.get_traced_memory()[1] / 1e6
        tracemalloc.stop()
        self.assertLess(peak, 100)

    def test_api(self):
        async def call():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                async def up(p):
                    return (await c.post("/welllogs/upload", files={"file": (p.name, p.read_bytes())})).json()["well_id"]
                good, coarse = await up(SALT), await up(FIX / "Demo01_m.las")
                return [await c.post(f"/petrophysics/trust/{w}", json={"rt_curve": "RT"}) for w in (good, coarse, "nope")]
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            ok, coarse, missing = asyncio.run(call())
        self.assertEqual((ok.status_code, coarse.status_code, missing.status_code), (200, 422, 404), ok.text[:300])
        self.assertIn("North Sea", " ".join(ok.json()["notes"]))


if __name__ == "__main__":
    unittest.main()
