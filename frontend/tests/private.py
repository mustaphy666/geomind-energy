from pathlib import Path

from playwright.sync_api import sync_playwright, expect

LOGS = Path(__file__).resolve().parents[2] / "backend" / "private_logs"

with sync_playwright() as driver:
    browser = driver.chromium.launch(channel="chrome")
    page = browser.new_page()
    page.goto("http://localhost:3000/workspace")
    for key in ["wrong", "alice", "bob"]:
        page.get_by_label("Access key").fill(key)
        page.get_by_role("button", name="Continue").click()
        if key == "wrong":
            expect(page.get_by_text("Invalid access key")).to_be_visible()
            continue
        expect(page.get_by_role("button", name="Run sample well")).to_be_visible()
        expect(page.get_by_role("button", name="Restore")).to_have_count(0)
        if key == "alice":
            page.get_by_role("button", name="Run sample well").click()
            # A restarted server loses its uploads. The page should send the file again.
            for log in LOGS.glob("alice/*.las"):
                log.unlink()
            page.get_by_text("How sure is the net pay?").click()
            page.get_by_role("button", name="Run analysis").click()
            expect(page.get_by_text("Interval stability")).to_be_visible(timeout=60_000)
            assert len(list(LOGS.glob("alice/*.las"))) == 1
            page.get_by_role("button", name="Save evaluation").click()
            expect(page.get_by_role("button", name="Restore")).to_be_visible()
        page.get_by_role("button", name="Sign out").click()
    page.get_by_role("button", name="Try it as a guest").click()
    expect(page.get_by_text("don't upload confidential logs", exact=False)).to_be_visible()
    page.get_by_role("button", name="Run real well").click()
    expect(page.get_by_role("region", name="Summary")).to_contain_text("43.5 m is in red zones", timeout=60_000)
    # Feedback must reach the form with the typed answers only, never the access key.
    posts = []
    def formspree(route):
        posts.append((route.request.all_headers(), route.request.post_data or ""))
        route.fulfill(json={"ok": True}, headers={"Access-Control-Allow-Origin": "*"})
    page.route("https://formspree.io/**", formspree)
    page.get_by_role("button", name="Share feedback").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_label("What did you try?")).to_have_value("North Sea demo")
    dialog.get_by_label("What would you question").fill("Check the salt base.")
    dialog.get_by_role("button", name="Send feedback").click()
    expect(dialog.get_by_text("Your feedback was sent.", exact=False)).to_be_visible()
    headers, body = posts[0]
    assert len(posts) == 1 and "authorization" not in headers and "Check the salt base." in body
    browser.close()
    print("PASS private sign-in, sample evaluation and session separation, and recovery of a lost upload")
