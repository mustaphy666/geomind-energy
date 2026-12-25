"""Single-well pilot acceptance tests using the real ASGI app and local fixtures."""
import asyncio
import csv
from contextlib import chdir
from io import BytesIO
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from pypdf import PdfReader

from app.main import app
from app.services.data_quality_service import assess_data_quality
from app.services.formation_ai import build_formation_summary
from app.services.pay_zone_service import detect_pay_intervals
from app.services.pdf_service import generate_formation_pdf
from app.services.petrophysics_service import run_petrophysical_analysis
from app.services.report_service import build_formation_report
from app.services.reservoir_quality_service import score_intervals
from app.services.welllog_service import load_las_file, las_to_dataframe
from app.services.zonation_service import classify_zones
from app.services.zone_ai_service import build_zone_prompt


HERE = Path(__file__).resolve().parent / "fixtures"


def read(case):
    las = load_las_file(str(HERE / f"Demo01_{case}.las"))
    return las_to_dataframe(las), las.curves[0].unit.lower(), abs(float(las.well.STEP.value))


def evaluate(case="m", cutoff=0.60, minimum=2.0):
    raw, unit, step = read(case)
    df = run_petrophysical_analysis(raw, sw_cutoff=cutoff)
    intervals = detect_pay_intervals(df, max_sw=cutoff, depth_unit=unit,
                                     sample_step=step, min_thickness=minimum)
    summary = build_formation_summary(df, well_name="Demo01", intervals=intervals, depth_unit=unit)
    return df, intervals, summary



async def request_analysis(case="m", settings=None, edit=None, pdf=False):
    fixture = HERE / f"Demo01_{case}.las"
    content = fixture.read_text()
    if edit:
        content = edit(content)
    with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            upload = await client.post("/welllogs/upload", files={"file": (fixture.name, content.encode())})
            if upload.status_code != 200:
                assert not list(Path("well_logs").glob("*.las"))
                return upload
            well_id = upload.json()["well_id"]
            result = await client.post(f"/petrophysics/analyze/{well_id}", json=settings or {})
            if pdf:
                result.raise_for_status()
                return await client.post("/petrophysics/report/pdf", json=result.json()["report"])
            return result


class Pilot(unittest.TestCase):
    def test_01_separate_intervals(self):
        _, intervals, summary = evaluate()
        self.assertEqual([(i["top"], i["base"]) for i in intervals["pay"]], [(1000, 1002), (1010, 1012)])
        self.assertEqual(summary["net_pay"], 6)
        self.assertEqual(summary["gross_pay_thickness"], 6)
        self.assertEqual(summary["net_to_gross"], 1)

    def test_02_equivalent_feet(self):
        _, intervals, summary = evaluate("ft")
        self.assertEqual(summary["depth_unit"], "ft")
        self.assertEqual(summary["thickness_unit"], "m")
        self.assertEqual(len(intervals["pay"]), 2)
        self.assertAlmostEqual(summary["net_pay"], 6, places=7)
        self.assertAlmostEqual(min(x["top"] for x in intervals["pay"]) * .3048, 1000)

    def test_03_cutoff_sensitivity(self):
        # Expected values determined from the synthetic design, in metres.
        for cutoff, passed, net in [(60, 6, 6), (55, 5, 5), (50, 4, 3), (45, 3, 3), (40, 2, 2), (35, 1, 0)]:
            with self.subTest(cutoff=cutoff):
                df, _, summary = evaluate(cutoff=cutoff / 100)
                self.assertEqual(int(df.PAY.sum()), passed)
                self.assertEqual(summary["net_pay"], net)

    def test_04_minimum_thickness_effect(self):
        _, _, summary = evaluate(cutoff=.50, minimum=1)
        self.assertEqual(summary["pay_interval_count"], 2)
        self.assertEqual(summary["net_pay"], 4)

    def test_05_no_pay_across_unlogged_depths(self):
        _, intervals, summary = evaluate("gap")
        self.assertEqual(len(intervals["pay"]), 2)
        self.assertEqual(summary["net_pay"], 6)

    def test_06_reservoir_zonation_at_missing_depths(self):
        df, _, _ = evaluate("gap")
        zones = classify_zones(df)
        measured = [z["thickness"] for z in zones if z["classification"] == "candidate_reservoir"]
        self.assertEqual(measured, [3, 3], "Only two runs of three one-metre samples are logged.")

    def test_07_depth_alias(self):
        raw, _, _ = read("alias")
        self.assertIn("DEPTH", raw.columns, "Normalize the LAS depth index DEPT at ingestion.")

    def test_08_missing_resistivity(self):
        _, intervals, summary = evaluate("missing")
        self.assertEqual(summary["net_pay"], 3)
        try:
            scored = score_intervals(intervals["reservoir"])
        except TypeError as exc:
            self.fail(f"Cannot rank an interval with unavailable saturation. {exc}")
        # Withholding an unsupported score is acceptable. Do not invent Sw.
        self.assertTrue(any(i["top"] == 1000 and i.get("quality_score") is not None for i in scored))
        self.assertFalse(any(i["top"] == 1010 and i.get("quality_score") is not None for i in scored))

    def test_09_metric_prompt(self):
        df, intervals, _ = evaluate()
        prompt = build_zone_prompt(classify_zones(df), intervals["pay"], "Demo01")
        self.assertFalse(" ft" in prompt.lower(), "Metric-only example was labelled in feet.")
        self.assertRegex(prompt.lower(), r"\b(?:m|metres?|meters?)\b")

    def test_10_metric_pdf(self):
        df, intervals, summary = evaluate()
        report = build_formation_report("Demo01", summary, assess_data_quality(df),
                                        classify_zones(df), score_intervals(intervals["reservoir"]),
                                        intervals["pay"], "Offline test", "Offline test")
        pdf = PdfReader(generate_formation_pdf(report))
        content = " ".join(page.extract_text() for page in pdf.pages).lower()
        self.assertFalse(" ft" in content, "Metric-only report was labelled in feet.")
        self.assertRegex(content, r"\b(?:m|metres?|meters?)\b")

    def test_11_upload_and_analyze(self):
        result = asyncio.run(request_analysis(settings={"sw_cutoff": .5}))
        self.assertEqual(result.status_code, 200, result.text[:240])
        self.assertEqual(result.json()["summary"]["net_pay"], 3)
        out = result.json()
        self.assertEqual(out["report"]["formation_summary"], out["summary"])
        self.assertEqual(out["report"]["pay_intervals"], out["pay_intervals"]["pay"])
        self.assertEqual(out["summary"]["raw_pay_samples"], 4)
        self.assertEqual([r["DEPTH"] for r in out["data"] if r["RETAINED_PAY"]], [1000, 1001, 1002])

    def test_all_reference_scenarios(self):
        with (HERE / "scenarios.csv").open() as stream:
            cases = list(csv.DictReader(stream))
        self.assertEqual(len(cases), 18)
        for row in cases:
            with self.subTest(row=row):
                settings = {"sw_cutoff": float(row["maximum_sw_percent"]) / 100,
                            "min_thickness": float(row["minimum_gross_m"])}
                response = asyncio.run(request_analysis(settings=settings))
                response.raise_for_status()
                out = response.json()
                self.assertEqual(out["summary"]["net_pay"], float(row["net_pay_m"]))
                self.assertEqual(len(out["pay_intervals"]["pay"]), int(row["retained_interval_count"]))
                self.assertEqual([r["DEPTH"] for r in out["data"] if r["RETAINED_PAY"]],
                                 list(map(float, row["retained_sample_depths_m"].split())))

    def test_feet_pdf_and_zone_units(self):
        result = asyncio.run(request_analysis("ft", pdf=True))
        result.raise_for_status()
        content = " ".join(page.extract_text() for page in PdfReader(BytesIO(result.content)).pages)
        self.assertIn("Top (ft)", content)
        self.assertIn("3280.8", content)
        self.assertIn("GeoMind found 6.0 m of possible pay in 2 intervals.", content)
        self.assertNotIn("AI interpretation disabled", content)
        self.assertNotIn("3.0 ft", content)
        out = asyncio.run(request_analysis("ft")).json()
        self.assertTrue(all(z["depth_unit"] == "ft" and z["thickness_unit"] == "m" for z in out["zones"]))

    def test_pdf_prints_page_text_safely(self):
        report = {"formation_summary": {"depth_unit": "m", "net_pay": 0}, "well_id": "x",
                  "page": {"well": "<b>A & B", "interpretation": ["Rw < 1 & <para> stays text"], "intervals": [],
                           "log": {"depth": [1, 2, None, 4], "curves": {"RT": [1, 0, None, 5]}}}}
        content = " ".join(p.extract_text() for p in PdfReader(generate_formation_pdf(report)).pages)
        self.assertIn("Rw < 1 & <para> stays text", content)
        self.assertIn("<b>A & B", content)

    def test_unreadable_report_is_refused(self):
        async def send():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                return await client.post("/petrophysics/report/pdf", json={"page": {"intervals": [{"top": "x"}]}})
        self.assertEqual(asyncio.run(send()).status_code, 422)

    def test_missing_saturation_in_json(self):
        out = asyncio.run(request_analysis("missing")).json()
        self.assertIsNone(out["data"][-1]["SW"])
        self.assertIsNone(out["zones"][-1]["average_sw"])
        self.assertIsNone(out["report"]["formation_summary"]["reservoir_intervals"][-1]["average_sw"])
        self.assertEqual(out["summary"]["unassessed_sw_samples"], 3)
        self.assertEqual(out["summary"]["unranked_reservoirs"], 1)
        self.assertEqual(len(out["reservoir_quality"]), 1)

    def test_no_usable_resistivity(self):
        def zero_rt(text):
            header, rows = text.split("~ASCII\n")
            return header + "~ASCII\n" + "".join(r.rsplit(" ", 1)[0] + " 0\n" for r in rows.splitlines())

        out = asyncio.run(request_analysis(edit=zero_rt, settings={"sw_cutoff": 1})).json()
        self.assertIsNone(out["summary"]["average_sw"])
        self.assertIsNone(out["summary"]["net_to_gross"])
        self.assertIsNone(out["report"]["best_reservoir"])
        self.assertTrue(all(r["SW"] is None and not r["PAY"] for r in out["data"]))

    def test_breaks_and_missing_data_cannot_be_bridged(self):
        settings = {"max_gap_m": 20, "max_gap_samples": 20}
        out = asyncio.run(request_analysis("gap", settings)).json()
        self.assertEqual([r["DEPTH"] for r in out["data"] if r["DEPTH_BREAK"]], [1010])
        self.assertEqual(out["summary"]["gross_pay_thickness"], 6)
        out = asyncio.run(request_analysis(settings=settings,
                          edit=lambda s: s.replace(" 30 2.254", " -999.25 2.254"))).json()
        self.assertEqual(out["zones"][1]["classification"], "unclassified")
        self.assertFalse(out["data"][1]["PAY"])
        self.assertFalse(out["data"][1]["RETAINED_PAY"])

    def test_bridge_excludes_nonpay_from_net_and_plot(self):
        out = asyncio.run(request_analysis(settings={"max_gap_m": 7, "max_gap_samples": 7})).json()
        self.assertEqual(out["summary"]["net_to_gross"], 6 / 13)
        self.assertEqual(out["summary"]["gross_pay_thickness"], 13)
        self.assertEqual(sum(r["RETAINED_PAY"] for r in out["data"]), 6)
        self.assertEqual(len(out["zones"]), 3)

    def test_curve_mapping_and_conversion(self):
        def convert(text):
            header, rows = text.replace("RT.OHMM", "RDEP.OHMM").replace("NPHI.V/V", "NPHI_SAN.%").split("~ASCII\n")
            converted = []
            for row in rows.splitlines():
                depth, gr, density, neutron, rt = row.split()
                converted.append(f"{depth} {gr} {float(density)*1000} {float(neutron)*100} {rt}")
            return header.replace("G/C3", "KG/M3") + "~ASCII\n" + "\n".join(converted) + "\n"

        self.assertEqual(asyncio.run(request_analysis(edit=convert)).status_code, 422)
        settings = {"rt_curve": "RDEP", "nphi_curve": "NPHI_SAN"}
        out = asyncio.run(request_analysis(settings=settings, edit=convert)).json()
        self.assertEqual(out["summary"]["settings"]["rt_curve"], "RDEP")
        self.assertAlmostEqual(out["data"][0]["POROSITY"], .22)
        self.assertEqual(out["summary"]["net_pay"], 6)

    def test_invalid_inputs(self):
        for settings in ({"rw": 0}, {"gr_shale": 15}, {"max_gap_m": -1}, {"sw_cutoff": 1.2},
                         {"include_ai": "yes"}, {"rt_curve": "GR"}):
            with self.subTest(settings=settings):
                self.assertEqual(asyncio.run(request_analysis(settings=settings)).status_code, 422)
        for source, invalid in (("DEPTH.M", "DEPTH.YD"), ("STEP.M", "STEP.FT"),
                                ("RT.OHMM", "RT.MV"), ("1001.0000000000", "1000.0000000000")):
            with self.subTest(source=source):
                result = asyncio.run(request_analysis(edit=lambda s: s.replace(source, invalid)))
                self.assertEqual(result.status_code, 422)

    def test_offline_default_never_requests_ai(self):
        with patch("app.api.petrophysics.interpretations", new_callable=AsyncMock) as provider:
            out = asyncio.run(request_analysis()).json()
            provider.assert_not_awaited()
            self.assertIn("disabled", out["interpretation"])

    def test_opt_in_missing_sdk_and_provider_failure(self):
        failed = SimpleNamespace(llm_service=SimpleNamespace(interpret_zones=AsyncMock(side_effect=TimeoutError)))
        for provider in [None, failed]:
            with patch.dict(sys.modules, {"app.services.llm_service": provider}):
                out = asyncio.run(request_analysis(settings={"include_ai": True})).json()
                self.assertIn("unavailable", out["interpretation"])
                self.assertEqual(out["summary"]["net_pay"], 6)
        failed.llm_service.interpret_zones.assert_awaited_once()

    def test_lab_irregular_support_and_membership(self):
        def irregular(text):
            return text.replace("1002.0000000000", "1002.2000000000")

        a = asyncio.run(request_analysis(edit=irregular)).json()
        b = asyncio.run(request_analysis(settings={"sw_cutoff": .50}, edit=irregular)).json()
        self.assertEqual(a["summary"]["source_sha256"], b["summary"]["source_sha256"])
        self.assertNotEqual(a["summary"]["source_sha256"],
                            asyncio.run(request_analysis()).json()["summary"]["source_sha256"])
        self.assertAlmostEqual(a["data"][1]["SUPPORT_M"], 1.1)
        self.assertEqual([r["PAY_ZONE_ID"] for r in a["data"]], [1]*3 + [0]*7 + [2]*3)
        for result in (a, b):
            net = sum(r["SUPPORT_M"] for r in result["data"] if r["RETAINED_PAY"])
            self.assertAlmostEqual(net, result["summary"]["net_pay"])

    def test_advanced_models(self):
        import pandas as pd
        raw = pd.DataFrame(dict(GR=[20, 70, 120], RHOB=2.32, NPHI=.2, RT=5.))
        out = run_petrophysical_analysis(raw, vsh_model="larionov_older",
            porosity_basis="effective", phi_sh=.1, sw_model="indonesia", r_sh=2)
        self.assertAlmostEqual(out.VSH[1], .33)
        self.assertAlmostEqual(out.PHIT[1], .2)
        self.assertAlmostEqual(out.PHIE[1], .167)
        self.assertAlmostEqual(out.SW[0], .5)
        self.assertAlmostEqual(out.SW[1], 1 / (5**.5 * (.33**.835 / 2**.5 + .167 / .05**.5)))
        self.assertAlmostEqual(out.SW_ARCHIE[1], .1/.167)
        self.assertLess(out.SW[1], out.SW_ARCHIE[1])

    def test_model_constraints_and_unassessed_samples(self):
        for settings in [{"sw_model":"indonesia"}, {"porosity_basis":"effective"},
                         {"r_sh":0}, {"phi_sh":1.1}, {"vsh_model":"unknown"}]:
            self.assertEqual(asyncio.run(request_analysis(settings=settings)).status_code, 422)
        settings = dict(sw_model="indonesia", porosity_basis="effective", phi_sh=.3, r_sh=2)
        out = asyncio.run(request_analysis("missing", settings)).json()
        self.assertIsNone(out["data"][-1]["SW"])
        self.assertIsNone(out["data"][4]["SW"])
        self.assertFalse(out["data"][4]["PAY"])
        self.assertEqual(out["report"]["formation_summary"]["settings"]["sw_model"], "indonesia")
