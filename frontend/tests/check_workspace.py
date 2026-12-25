import json
"""Exercise the real workspace against local servers. No AI keys are needed."""
from io import BytesIO
from pathlib import Path
from unicodedata import normalize

from playwright.sync_api import expect, sync_playwright
from pypdf import PdfReader


FIXTURES = Path(__file__).resolve().parents[2] / "backend" / "tests" / "fixtures"


def check(page, unit, coordinate):
    page.goto("http://localhost:3000/workspace", wait_until="domcontentloaded", timeout=120_000)
    upload = page.get_by_role("button", name="Upload Well Log")
    expect(upload).to_be_enabled()
    with page.expect_file_chooser() as picker:
        upload.click()
    with page.expect_response("**/welllogs/upload") as response:
        picker.value.set_files(FIXTURES / f"Demo01_{unit}.las")
    assert response.value.ok, response.value.text()
    expect(page.get_by_text(f"Demo01_{unit}.las", exact=True)).to_be_visible()
    run = page.get_by_role("button", name="Run Formation Evaluation")
    expect(run).to_be_visible()
    page.get_by_text("Advanced settings (Rw", exact=False).click()
    expect(page.get_by_role("checkbox", name="Include optional AI")).not_to_be_checked()
    run.click()
    table = page.get_by_role("table", name="Intervals")
    rows = table.locator('tbody tr[data-kind="pay"]')
    expect(rows).to_have_count(2)
    expect(rows.first.locator("td").nth(1)).to_have_text(f"{float(coordinate.split()[0]):.1f} {unit}")
    for row in rows.all():
        expect(row.locator("td").nth(3)).to_have_text("3.0 m")
        expect(row.locator("td").nth(4)).to_have_text("3.0 m")
    summary = page.get_by_role("region", name="Summary")
    expect(summary).to_contain_text("6.0 m")
    expect(summary).to_contain_text("Trust check not available", timeout=30_000)
    expect(page.locator(".js-plotly-plot")).to_contain_text(f"Depth ({unit})", timeout=60_000)
    with page.expect_download() as download:
        page.get_by_role("button", name="Download PDF").click()
    pdf = PdfReader(BytesIO(download.value.path().read_bytes()))
    text = " ".join(p.extract_text() for p in pdf.pages)
    assert f"{float(coordinate.split()[0]):.1f}" in text and "GeoMind found 6.0 m of possible pay" in " ".join(text.split())
    assert "How sure is the net pay?" not in text
    page.get_by_text("How sure is the net pay?").click()
    page.get_by_role("button", name="Run analysis").click()
    expect(page.get_by_text("Interval stability")).to_be_visible(timeout=60_000)
    expect(page.get_by_text("What moves the answer")).to_be_visible()
    with page.expect_download() as download:
        page.get_by_role("button", name="Download PDF").click()
    text = " ".join(p.extract_text() for p in PdfReader(BytesIO(download.value.path().read_bytes())).pages)
    assert "How sure is the net pay?" in text, "The PDF left out the uncertainty result"
    if unit == "m":
        page.get_by_label("Project name").fill("Reference")
        page.get_by_role("button", name="Save evaluation").click()
        expect(page.get_by_text("Evaluation saved", exact=True)).to_be_visible()
    page.get_by_text("Compare two sets of settings").click()
    page.get_by_role("button", name="Save baseline A").click()
    expect(page.get_by_text("Explain changes (0 samples)")).to_be_visible()
    page.get_by_label("Max Sw", exact=True).fill("0.50")
    expect(page.get_by_text("Settings changed.", exact=False)).to_be_visible()
    run.click()
    expect(rows).to_have_count(1)
    page.get_by_text("Explain changes (3 samples)").click()
    expect(page.get_by_text("A2 disappeared")).to_be_visible()
    expect(page.locator("#comparison details").get_by_text("Sw above cutoff")).to_have_count(2)
    with page.expect_download() as export:
        page.get_by_role("button", name="Export comparison JSON").click()
    report = json.loads(export.value.path().read_bytes())
    assert abs(report["delta"] + 3) < 1e-7
    assert report["changes"][0]["reason"] == "Below minimum gross thickness"
    assert report["baseline"]["source_sha256"] == report["current"]["source_sha256"]
    page.get_by_label("Minimum gross (m)", exact=True).fill("1")
    run.click()
    expect(rows).to_have_count(2)
    expect(summary).to_contain_text("4.0 m")
    expect(page.get_by_text("Lost 2.000 m", exact=True)).to_be_visible()
    page.get_by_role("button", name="Toggle full screen").click()
    page.wait_for_function("!!document.fullscreenElement")
    page.get_by_role("button", name="Toggle full screen").click()
    page.wait_for_function("!document.fullscreenElement")
    page.get_by_label("Project name").fill("Pilot " + unit)
    page.get_by_role("button", name="Save evaluation").click()
    expect(page.get_by_text("Evaluation saved", exact=True)).to_be_visible()
    page.reload(wait_until="domcontentloaded")
    page.get_by_placeholder("Find project or well").fill("Pilot " + unit)
    restore = page.get_by_role("button", name="Restore", exact=True)
    restore.scroll_into_view_if_needed()
    restore.click()
    try:
        expect(page.get_by_text("Evaluation restored", exact=True)).to_be_visible()
    except AssertionError:
        print("Restore state", page.locator("body").inner_text()[:1200])
        raise
    page.get_by_text("Compare two sets of settings").click()
    expect(page.get_by_text("Lost 2.000 m", exact=True)).to_be_visible()
    printed = PdfReader(BytesIO(page.pdf(format="A4")))
    # Some fonts print "ff" as one joined character. NFKC turns it back into letters.
    content = normalize("NFKC", " ".join(p.extract_text() for p in printed.pages))
    assert "Sw above cutoff" in content and "Upload Well Log" not in content, content[:500]
    print(f"PASS {unit} fullscreen, saved project, reload, restore and comparison PDF")
    page.get_by_role("button", name="Clear baseline").click()
    expect(page.get_by_role("button", name="Save baseline A")).to_be_visible()
    page.get_by_role("button", name="Save baseline A").click()
    page.get_by_text("Advanced settings (Rw", exact=False).click()
    page.get_by_label("Shale model").select_option("larionov_older")
    page.get_by_label("Saturation model").select_option("indonesia")
    page.get_by_label("Shale porosity (fraction)").fill("0.1")
    page.get_by_label("Shale resistivity (ohm m)").fill("2")
    run.click()
    expect(page.get_by_text("Indonesia uses effective porosity.", exact=False)).to_be_visible()
    page.get_by_text("Petrophysical crossplots", exact=True).click()
    expect(page.locator("#diagnostics .js-plotly-plot")).to_have_count(2)
    expect(page.locator("#diagnostics")).to_contain_text("Archie 100%")
    expect(page.locator("#comparison")).to_contain_text("larionov_older")
    print(f"PASS {unit} shale models, effective porosity and crossplots")
    print(f"PASS Interpretation Lab comparison and export {unit}")
    print(f"PASS {unit} upload, plot, table, PDF and 6 to 3 to 4 m sensitivity")


def check_trust(page):
    page.goto("http://localhost:3000/workspace", wait_until="domcontentloaded", timeout=120_000)
    upload = page.get_by_role("button", name="Upload Well Log")
    expect(upload).to_be_enabled()
    with page.expect_file_chooser() as picker:
        upload.click()
    picker.value.set_files(FIXTURES / "FORCE_17_11-1_salt.las")
    page.get_by_role("button", name="Run Formation Evaluation").click()
    summary = page.get_by_role("region", name="Summary")
    expect(summary).to_contain_text("Salt found", timeout=60_000)
    expect(summary).to_contain_text("is in red zones", timeout=60_000)
    expect(page.get_by_role("table", name="Intervals")).to_contain_text("Looks like pay, but don't trust it")
    panel = page.get_by_role("region", name="Lithology trust check")
    panel.get_by_text("Thickest zones to review", exact=False).click()
    expect(panel.get_by_role("table", name="Zones to review")).to_contain_text("unlike the training wells")
    with page.expect_download() as download:
        page.get_by_role("button", name="Download PDF").click()
    text = " ".join(p.extract_text() for p in PdfReader(BytesIO(download.value.path().read_bytes())).pages)
    text = " ".join(text.split())
    story = summary.get_by_role("heading", name="Interpretation").locator("xpath=following-sibling::div[1]").locator("p").all_inner_texts()
    assert len(story) >= 5
    for part in [*story, "Looks like pay, but don't trust it", "Well logs", "Can the rock prediction be trusted?",
                 "Thickest zones to review", "What these results assume"]:
        assert " ".join(part.split()) in text, f"Missing from the PDF: {part}"
    assert "AI interpretation disabled" not in text
    print("PASS salt left out of pay, red pay flagged on page and in PDF")


def check_other_names(page):
    """A file from another company: different curve names and a blank density unit."""
    text = (FIXTURES / "FORCE_17_11-1_salt.las").read_text()
    def upload(renames):
        content = text
        for old, new in renames.items():
            assert old in content, old
            content = content.replace(old, new, 1)
        page.goto("http://localhost:3000/workspace", wait_until="domcontentloaded", timeout=120_000)
        button = page.get_by_role("button", name="Upload Well Log")
        expect(button).to_be_enabled()
        with page.expect_file_chooser() as picker:
            button.click()
        picker.value.set_files({"name": "other.las", "mimeType": "text/plain", "buffer": content.encode()})
        expect(page.get_by_text("Logs in this file:")).to_be_visible()
    header = {n: next(l for l in text.splitlines() if l.split(".")[0].strip() == n and ":" in l) for n in ("GR", "RHOB", "RT")}
    run = page.get_by_role("button", name="Run Formation Evaluation")

    upload({header["GR"]: header["GR"].replace("GR", "SGR", 1), header["RHOB"]: header["RHOB"].replace("RHOB", "RHOZ", 1).replace("g/cm3", ""),
            header["RT"]: header["RT"].replace("RT", "ILD", 1)})
    expect(page.get_by_text("general values, not values measured", exact=False)).to_be_visible()
    run.click()
    summary = page.get_by_role("region", name="Summary")
    expect(summary).to_contain_text("gamma ray SGR, density RHOZ, resistivity ILD", timeout=60_000)
    expect(summary).to_contain_text("RHOZ has no unit. Read as g/cc")
    expect(summary).to_contain_text("in red zones", timeout=60_000)

    # An unknown name is never guessed. The user has to choose it.
    upload({header["RT"]: header["RT"].replace("RT", "XYZ1", 1)})
    expect(run).to_be_disabled()
    page.get_by_label("Resistivity curve").select_option("XYZ1")
    expect(run).to_be_enabled()

    # Without a density log there is nothing to choose, so the page says so.
    upload({header["RHOB"]: header["RHOB"].replace("RHOB", "ABC", 1).replace("g/cm3", "xyz")})
    expect(page.get_by_text("This file has no density log", exact=False)).to_be_visible()
    expect(run).to_be_disabled()
    print("PASS other curve names, blank density unit, unknown and missing logs")


if __name__ == "__main__":
    expect.set_options(timeout=20_000)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page()
        page.on("console", lambda msg: print("Browser error", msg.text[:400]) if msg.type == "error" else None)
        page.on("pageerror", lambda err: print("Page error", err))
        page.on("dialog", lambda dialog: (print(dialog.message), dialog.dismiss()))
        page.on("response", lambda r: print(r.status, r.url) if r.status >= 400 else None)
        page.goto("http://localhost:3000/", timeout=120_000)
        expect(page.get_by_role("link", name="Open workspace")).to_have_attribute("href", "/workspace")
        for width in (390, 1280):
            page.set_viewport_size({"width": width, "height": 820})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            for cutoff, net in [("50% · 2 m", 3), ("50% · 1 m", 4), ("60% · 2 m", 6)]:
                page.get_by_role("button", name=cutoff).click()
                expect(page.locator("output")).to_have_text(f"{net} m net pay")
                expect(page.locator("figure svg rect")).to_have_count(net)
            page.screenshot(path=f"/tmp/views/home-{width}.png", full_page=True)
        print("PASS desktop and mobile sample cutoffs and track counts")
        page.get_by_role("link", name="Try the demo").click()
        sample = page.get_by_role("button", name="Run sample well")
        page.route("**/welllogs/upload", lambda route: route.fulfill(status=503), times=1)
        sample.click()
        expect(page.get_by_text("Could not run demo.", exact=False)).to_be_visible()
        with page.expect_request("**/petrophysics/analyze/*") as request:
            sample.click()
        assert request.value.post_data_json["include_ai"] is False
        expect(page.get_by_role("table", name="Intervals").locator('tbody tr[data-kind="pay"]')).to_have_count(2)
        expect(page.get_by_role("region", name="Summary")).to_contain_text("6.0 m")
        page.screenshot(path="/tmp/views/evaluation.png")
        print("PASS demo retry, offline settings and two pay intervals")
        for unit, coordinate in [("m", "1000.000 m"), ("ft", "3280.840 ft")]:
            check(page, unit, coordinate)
        page.reload(wait_until="domcontentloaded")
        ref = page.get_by_label("Compare Reference Demo01_m.las")
        ref.check()
        expect(page.get_by_role("button", name="Compare wells (1/6)")).to_be_disabled()
        duplicate = page.get_by_label("Compare Pilot m Demo01_m.las")
        duplicate.check()
        compare = page.get_by_role("button", name="Compare wells (2/6)")
        compare.click()
        expect(page.get_by_text("Choose only one evaluation per source file.")).to_be_visible()
        duplicate.uncheck()
        page.get_by_label("Compare Pilot ft Demo01_ft.las").check()
        compare.click()
        dialog = page.get_by_role("dialog")
        expect(dialog).to_contain_text("Interpretation settings differ")
        tracks = dialog.locator("article")
        expect(tracks).to_have_count(2)
        expect(tracks.first).to_contain_text("Net 6.000 m")
        expect(tracks.last).to_contain_text("Net 4.000 m")
        for track in tracks.all():
            expect(track).to_contain_text("1000.000")
            expect(track.locator("svg rect")).to_have_count(2)
        dialog.get_by_role("button", name="Close comparison").click()
        page.get_by_role("button", name="Clear selection").click()
        expect(ref).not_to_be_checked()
        print("PASS multi-well ranking, mixed units, settings warning and duplicate protection")
        page.get_by_label("Project name").fill("Batch")
        files = page.get_by_label("Bulk LAS files")
        metre = FIXTURES / "Demo01_m.las"
        feet = FIXTURES / "Demo01_ft.las"
        files.set_input_files([metre] * 7)
        expect(page.get_by_text("Select at most six files per batch.")).to_be_visible()
        files.set_input_files([metre, Path(__file__).resolve(), metre, feet])
        expect(page.get_by_text("Saved 2 of 4 evaluations")).to_be_visible()
        expect(page.get_by_text("check_workspace.py · Expected LAS")).to_be_visible()
        expect(page.get_by_text("Demo01_m.las · Duplicate in batch")).to_be_visible()
        compare.click()
        expect(dialog.locator("article")).to_have_count(2)
        previous = None
        for curve in ["GR", "POROSITY", "SW"]:
            dialog.get_by_label("Shared curve").select_option(curve)
            lines = dialog.locator(f'path[data-curve="{curve}"]')
            expect(lines).to_have_count(2)
            paths = [line.get_attribute("d") for line in lines.all()]
            assert all(path and path.count("L") == 12 for path in paths), paths
            assert paths[0] == paths[1] and paths[0] != previous, paths
            previous = paths[0]
        print("PASS bulk LAS limit, partial success, duplicate protection and mixed-unit curve alignment")
        check_trust(page)
        check_other_names(page)
        browser.close()
