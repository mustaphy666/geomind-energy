from playwright.sync_api import sync_playwright, expect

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
            page.get_by_role("button", name="Save evaluation").click()
            expect(page.get_by_role("button", name="Restore")).to_be_visible()
        page.get_by_role("button", name="Sign out").click()
    browser.close()
    print("PASS private sign-in, sample evaluation and session separation")
