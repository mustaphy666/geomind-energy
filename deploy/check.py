from playwright.sync_api import sync_playwright, expect

with sync_playwright() as runner:
    browser = runner.chromium.launch(channel="chrome")
    page = browser.new_page()
    page.goto("http://127.0.0.1:10000/")
    page.get_by_role("link", name="Try the demo").click()
    page.get_by_label("Access key").fill("fixture")
    page.get_by_role("button", name="Continue").click()
    page.get_by_role("button", name="Run sample well").click()
    expect(page.get_by_role("table", name="Candidate pay").locator("tbody tr")).to_have_count(2)
    expect(page.get_by_text("6.000 m", exact=True).first).to_be_visible()
    browser.close()
    print("PASS container login, LAS upload and six metres net pay")
