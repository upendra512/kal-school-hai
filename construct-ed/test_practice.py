from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path="/usr/bin/chromium",args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":360,"height":800})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(Path(__file__).with_name("constructed-practice.html").resolve().as_uri())
    assert page.locator("#next").is_disabled()
    page.locator("#choices button").nth(1).click()
    assert "Correct" in page.locator("#feedback").inner_text()
    page.locator("#lang").click()
    assert page.locator("html").get_attribute("lang")=="hi"
    assert "सही" in page.locator("#feedback").inner_text()
    page.locator("#next").click()
    page.locator("#choices button").nth(0).click()
    assert "फिर सोचें" in page.locator("#feedback").inner_text()
    page.locator("#next").click()
    page.locator("#choices button").nth(2).click()
    page.locator("#next").click()
    assert "2/3" in page.locator("#question").inner_text()
    page.locator("#reset").click()
    assert page.locator("#next").is_disabled()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors,errors
    browser.close()
print("PASS: mobile viewport, language continuity, wrong/correct feedback, scoring, reset, no JS exceptions")
