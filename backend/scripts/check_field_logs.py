"""Optional local cross-check on two fixed, regularly sampled LAS files.

Run from backend with python -m scripts.check_field_logs /path/to/logs.
The files stay local. See docs/single-well.md for provenance and limitations.
"""
import asyncio
from contextlib import chdir
from hashlib import sha256
from io import BytesIO
from itertools import groupby
from math import fsum, isclose, isfinite, sqrt
from pathlib import Path
import sys
import tempfile

import httpx
import lasio
from pypdf import PdfReader

from app.main import app


CASES = [
    ("P-129_out.LAS", "RT_HRLT", "5d8d8b760837eb1ab80d07f513f629cf298c9f8e9cb23a11e87f074a98a7df6b"),
    ("P-130_out.LAS", "M2R9", "569d84b99224df504efbf7ac85c27a58dd943544c386a12d34baedad701d2978"),
]


def clip(value):
    return min(1., max(0., value)) if isfinite(value) else float("nan")


def reference(rows, las, rt):
    """Scalar calculations independent of the application's pandas and grid routines."""
    step = float(las.well.STEP.value)
    assert las.curves[0].unit.upper() == "M" and step > 0
    assert len(rows) == len(las.index)
    flags = []
    valid = 0
    for i, row in enumerate(rows):
        z = las.index[i]
        if i:
            assert isclose(z - las.index[i - 1], step, abs_tol=1e-7)
        assert row["DEPTH"] == z
        gamma, density, neutron, resistivity = (las[c][i] for c in ("GR", "RHOB", "NPHI_SAN", rt))
        vsh = clip((gamma - 20) / 100)
        phi = clip((clip((2.65 - density) / 1.65) + neutron) / 2)
        sw = clip(sqrt(.05 / resistivity) / phi) if phi > 0 and resistivity > 0 else float("nan")
        for key, expected in [("VSH", vsh), ("POROSITY", phi), ("SW", sw)]:
            if isfinite(expected):
                assert isclose(expected, row[key], abs_tol=1e-9), (i, key, expected, row[key])
                valid += 1
            else:
                assert row[key] is None, (i, key, row[key])
        qualifies = bool(vsh <= .4 and phi >= .1 and sw <= .6)
        assert row["PAY"] == qualifies
        flags.append(qualifies)

    runs = []
    for flag, group in groupby(range(len(rows)), key=flags.__getitem__):
        indices = list(group)
        keep = flag and len(indices) * step >= 2 - 1e-9
        assert all(rows[i]["RETAINED_PAY"] == keep for i in indices)
        if keep:
            runs.append((las.index[indices[0]], las.index[indices[-1]], len(indices) * step))
    return runs, valid


async def check(path, rt, digest):
    content = path.read_bytes()
    assert sha256(content).hexdigest() == digest, f"Unexpected version of {path.name}"
    las = lasio.read(str(path))
    with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            upload = await client.post("/welllogs/upload", files={"file": (path.name, content)})
            upload.raise_for_status()
            settings = {"rt_curve": rt, "nphi_curve": "NPHI_SAN"}
            result = await client.post("/petrophysics/analyze/" + upload.json()["well_id"], json=settings)
            result.raise_for_status()
            out = result.json()
            runs, valid = reference(out["data"], las, rt)
            observed = sorted((p["top"], p["base"], p["net_pay"]) for p in out["pay_intervals"]["pay"])
            assert len(observed) == len(runs)
            for expected, actual in zip(runs, observed):
                assert all(isclose(e, a, abs_tol=1e-8) for e, a in zip(expected, actual))
            summary = out["summary"]
            for name in ("net_pay", "gross_pay_thickness"):
                assert isclose(fsum(r[2] for r in runs), summary[name], abs_tol=1e-8)
            assert out["report"]["formation_summary"] == summary
            pdf = await client.post("/petrophysics/report/pdf", json=out["report"])
            pdf.raise_for_status()
            pages = len(PdfReader(BytesIO(pdf.content)).pages)
            assert pages > 0
            print(path.name, "samples", len(out["data"]), "finite values", valid,
                  "intervals", len(runs), "net m", summary["net_pay"], "PDF pages", pages, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit("Usage: python -m scripts.check_field_logs LOG_DIRECTORY (assertions required)")
    for filename, curve, digest in CASES:
        asyncio.run(check(Path(sys.argv[1]).resolve() / filename, curve, digest))
