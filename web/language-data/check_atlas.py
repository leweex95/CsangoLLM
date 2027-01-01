"""Verify the running private Atlas with an installed Chrome and Playwright."""
import argparse
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument("--url", default="http://127.0.0.1:8766/atlas.html")
p.add_argument("--screenshots", type=Path)
a = p.parse_args()
chrome = os.environ.get("CHROME_PATH", "C:/Program Files/Google/Chrome/Application/chrome.exe")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome)
    for width in (1440, 390):
        page = browser.new_page(viewport={"width": width, "height": 900})
        errors = []
        page.on("pageerror", lambda exc, collected=errors: collected.append(str(exc)))
        page.goto(a.url)
        page.wait_for_selector("#results details")
        page.select_option("#village", "Jugán")
        assert page.locator("#results > details").count() > 0
        page.fill("#query", "a")
        page.wait_for_timeout(100)
        assert page.locator("#results").inner_text().strip()
        page.fill("#query", "")
        page.select_option("#village", "")
        page.locator("#results > details").first.locator("summary").first.click()
        assert not errors, errors
        if a.screenshots:
            a.screenshots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(a.screenshots / f"atlas-{width}.png"))
        print(f"Atlas rendered and filtered at {width}px")
        page.close()
    browser.close()
