"""Run against a fresh local demo on port 8787. Writes two example schedules and withdraws the last one."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pl:
    browser = pl.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
    root = "http://127.0.0.1:8787/staff"
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(root)
    click = page.click

    def check(selector, text):
        expect(page.locator(selector)).to_contain_text(text, timeout=8000)

    check("#version", "Revision 0")
    check("#stat", "32 of 48")
    pdf = Path("originals/bd24.pdf")
    click("#import")
    if pdf.is_file():
        page.locator("#file").set_input_files(pdf)
        check("#origin", "Exact SHA-256")
        page.get_by_text("Open matching order").click()
        check("#version", "Revision 0")
        click("#import")
    previous = page.input_value("#text")
    page.fill(
        "#text", "Kanpur Nagar classes 1 to 8 24 January 2026 holiday except exams"
    )
    click("#inspect")
    check("#fields", "District differs")
    check("#fields", "Different year")
    page.locator("#fields button").first.click()
    assert (
        page.evaluate(
            "window.getSelection().toString() || document.getElementById('text').value.slice(document.getElementById('text').selectionStart,document.getElementById('text').selectionEnd)"
        )
        == "Kanpur Nagar"
    )
    click("#parse")
    check("#warning", "No draft applied")
    page.fill("#text", previous)
    click("#parse")
    page.wait_for_selector("#modal", state="hidden")
    check("#stat", "32 of 48")
    click("#verified")
    click("#publish")
    check("#decision", "denied")
    click('[data-kind="pair"]')
    check("#stat", "8 of 24")
    click("#fix")
    check("#stat", "0 of 16")
    click("#corrected")
    assert "24 Jan 2024 and 27 Jan 2024" in page.input_value("#shareText")
    click("#close")
    stale = browser.new_page()
    stale.goto(root)
    expect(stale.locator("#version")).to_contain_text("Revision 0")
    stale.click("#fix")
    expect(stale.locator("#stamp")).to_contain_text("Matches order")
    stale.check("#verified")

    def publish(mode, number):
        page.select_option("#mode", mode)
        check("#stamp", "Matches order")
        click("#verified")
        click("#publish")
        check("#decision", f"Revision {number}")

    publish("online", 1)
    stale.click("#publish")
    expect(stale.locator("#decision")).to_contain_text("Stale revision")
    stale.close()
    click("#familyTab")
    check("#cards", "Online · demo")
    check("#cards", "Holiday confirmed")
    family = browser.new_page()
    family.goto(page.url)
    expect(family.locator("#cards")).to_contain_text("Online · demo")
    # A lost connection must not leave old schedules or revision history visible.
    expect(family.locator("#history")).to_contain_text("Revision 1")
    family.route("**/api/household", lambda route: route.abort())
    expect(family.locator("#familyStatus")).to_contain_text(
        "Could not confirm", timeout=13000
    )
    expect(family.locator("#cards article")).to_have_count(0)
    expect(family.locator("#history p")).to_have_count(0)
    family.unroute("**/api/household")
    expect(family.locator("#cards")).to_contain_text("Online · demo", timeout=13000)
    click("#schoolTab")
    check("#version", "Revision 1")
    click("#fix")
    check("#stamp", "Matches order")
    publish("campus", 2)
    expect(family.locator("#cards")).to_contain_text("On campus", timeout=13000)
    page.once("dialog", lambda popup: popup.accept())
    publish("withdrawn", 3)
    expect(family.locator("#familyStatus")).to_contain_text("withdrawn", timeout=13000)
    expect(family.locator("#cards")).to_contain_text("Check the timetable")
    click("#audit")
    check("#auditLog", "Revision 3")
    check("#auditLog", "Reviewer demo")
    click("#close")
    family.close()
    page.select_option("#doc", "kn07")
    check("#version", "Revision 0")
    click("#fix")
    check("#stat", "0 of 40")
    page.select_option("#type", "council")
    check("#evidence", "separate provision")
    for width in [320, 375, 390, 768, 960, 1280]:
        page.set_viewport_size({"width": width, "height": 850})
        for tab in ["#familyTab", "#schoolTab"]:
            click(tab)
            if tab == "#familyTab":
                check("#cards", "Separate confirmation")
            else:
                check("#evidence", "separate provision")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width,
                tab,
            )
    assert not errors, errors
    browser.close()
    print(
        "Passed publication, stale edit, family refresh, exception and six viewport checks"
    )
