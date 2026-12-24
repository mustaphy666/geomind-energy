"""Salt and coal must not be reported as pay. Gas sand must not be thrown out."""
import asyncio
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

from app.main import app
from app.services.mineral_service import flag_minerals
from app.services.petrophysics_service import run_petrophysical_analysis

SALT = Path(__file__).resolve().parent / "fixtures" / "FORCE_17_11-1_salt.las"


def sample(**kw):
    return pd.DataFrame([{"DEPTH": 1000.0, "GR": 10, "RHOB": 2.07, "NPHI": .04, "SONIC": 68, "RT": 1000} | kw])


class MineralTests(unittest.TestCase):
    def test_salt_is_not_pay(self):
        out = run_petrophysical_analysis(sample())
        self.assertEqual(out.MINERAL[0], "Salt")
        self.assertFalse(out.PAY[0])
        self.assertEqual(out.POROSITY[0], 0)

    def test_gas_sand_is_kept(self):
        # Same density and low neutron, but sound travels far slower than in salt.
        out = run_petrophysical_analysis(sample(GR=25, SONIC=100, NPHI=.10, RT=50))
        self.assertTrue(pd.isna(out.MINERAL[0]))
        self.assertTrue(out.PAY[0])

    def test_without_sonic_only_near_zero_neutron_counts(self):
        self.assertEqual(flag_minerals(sample(NPHI=.0).drop(columns="SONIC"))[0], "Salt")
        self.assertTrue(pd.isna(flag_minerals(sample(NPHI=.08).drop(columns="SONIC"))[0]))

    def test_coal(self):
        self.assertEqual(flag_minerals(sample(RHOB=1.4, NPHI=.55, SONIC=125, RT=60))[0], "Coal")

    def test_missing_values_are_not_flagged(self):
        self.assertTrue(pd.isna(flag_minerals(sample(GR=np.nan))[0]))

    def test_real_salt_well(self):
        async def call():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                well = (await c.post("/welllogs/upload", files={"file": (SALT.name, SALT.read_bytes())})).json()["well_id"]
                return (await c.post(f"/petrophysics/analyze/{well}", json={})).json()
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            r = asyncio.run(call())
        salt = [i for i in r["summary"]["excluded"] if i["mineral"] == "Salt"]
        self.assertGreater(sum(i["thickness_m"] for i in salt), 60)
        for row in r["data"]:
            self.assertFalse(row["MINERAL"] == "Salt" and row["RETAINED_PAY"])


if __name__ == "__main__":
    unittest.main()
