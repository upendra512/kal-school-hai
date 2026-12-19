"""Check both the served archive and the single-file version without external traffic."""

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from study import summarize

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("offline", type=Path)
parser.add_argument("--original", type=Path)
args = parser.parse_args()


def check(browser, source, offline):
    p = browser.new_page(viewport={"width": 375, "height": 850})
    errors = []
    requests = []
    p.on("pageerror", lambda err: errors.append(str(err)))
    p.on("request", lambda r: requests.append(r.url))
    if offline:
        p.context.set_offline(True)
    p.goto(source)
    expect(p.locator("#answers")).to_contain_text("Holiday")
    expect(p.locator("#answers")).to_contain_text("Ask about class mode")
    assert p.locator("#source option").count() == 30
    p.click("#tour")
    expect(p.locator("#walkBody article")).to_have_count(2)
    p.click("#next")
    for count in ("32 / 48", "8 / 24", "0 / 16"):
        expect(p.locator("#walkBody")).to_contain_text(count)
        p.click("#walkBody button")
    p.click("#next")
    expect(p.locator("#walkBody")).to_contain_text("Date not covered")
    p.click("#next")
    p.click("#walkBody button")
    expect(p.locator("#walkBody")).to_contain_text("Revision 2")
    p.click("#next")
    p.click("#forward summary")
    expect(p.locator("#count")).to_contain_text("32 of 48")
    p.check("#explicit")
    expect(p.locator("#count")).to_contain_text("8 of 24")
    p.check("#junior")
    expect(p.locator("#count")).to_contain_text("0 of 16")
    p.locator(".utils button").nth(1).click()
    expect(p.locator("#citation")).to_contain_text("27-01-2024")
    p.click("#shortcuts button:nth-child(2)")
    expect(p.locator("[data-code=outside]")).to_have_count(2)
    p.select_option("#source", "kn07")
    p.check("#council")
    expect(p.locator("[data-code=exception]")).to_have_count(2)
    p.select_option("#source", "kgp2")
    expect(p.locator("[data-code=break]")).to_have_count(1)
    p.locator("#day").fill("2026-01-06")
    p.locator("#day").dispatch_event("change")
    expect(p.locator("[data-code=break]")).to_have_count(1)
    p.select_option("#other", "clri")
    expect(p.locator("[data-code=break]")).to_have_count(1)
    expect(p.locator("[data-code=unknown]")).to_have_count(1)
    expect(p.locator("#citation a")).to_have_count(2)
    with TemporaryDirectory() as tmp:
        with p.expect_download() as receipt:
            p.click("#save")
        dest = Path(tmp) / "archive.txt"
        receipt.value.save_as(dest)
        saved = dest.read_text(encoding="utf8")
        assert (
            "Does not update" in saved
            and "Kharagpur" in saved
            and "CLRI" in saved
            and saved.count("https://") == 2
        )

    p.select_option("#source", "clri")
    p.locator("#day").fill("2026-01-06")
    p.locator("#day").dispatch_event("change")
    expect(p.locator("[data-code=unknown]")).to_have_count(1)
    p.click("#identity summary")
    p.set_input_files(
        "#localPdf",
        {"name": "copy.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-changed"},
    )
    expect(p.locator("#match")).to_contain_text("No exact match")
    if args.original:
        p.set_input_files("#localPdf", args.original)
        p.locator("#match button").click()
        expect(p.locator("#source")).to_have_value("bd24")
    else:
        p.select_option("#source", "bd24")
    for lang in ["en", "hi"]:
        if lang == "hi":
            p.click("#lang")
            expect(p.locator("#answers")).to_contain_text("छुट्टी")
        for width in [320, 375, 390, 768, 960, 1280]:
            p.set_viewport_size({"width": width, "height": 840})
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                lang,
                width,
                offline,
            )
    for arm in "ABCD":
        p.click("#study")
        p.select_option("#stage select", arm)
        p.locator("#stage button").first.click()
        for _ in range(6):
            p.locator("#stage button").first.click()
            p.locator("#stage button").first.click()
        with TemporaryDirectory() as temp, p.expect_download() as dl:
            p.locator("#stage button").first.click()
            # The synthetic response is checked and removed immediately.
            file = Path(temp) / "test.json"
            dl.value.save_as(file)
            assert summarize([file])["participants"] == 1
        p.click("#exitTrial")
        expect(p.locator("#stage")).to_be_empty()
    assert not errors, errors
    assert all(
        url.startswith(("file:", "blob:"))
        or (not offline and url.startswith("http://127.0.0.1:8787/"))
        for url in requests
    ), requests
    p.close()


with sync_playwright() as pl:
    browser = pl.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
    check(browser, args.offline.resolve().as_uri(), True)
    check(browser, "http://127.0.0.1:8787/", False)
    browser.close()
    print(
        "Passed online and offline, four study sequences, two languages, calendar scope, PDF identity and six widths."
    )
