"""Exercise the integrated matcher in a browser against a public or isolated local build."""
import argparse
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument("--url", required=True)
p.add_argument("--local", action="store_true", help="Use an isolated local review file")
p.add_argument("--paired-fixture", action="store_true",
               help="Exercise the console bridge with fixtures")
p.add_argument("--screenshots", type=Path)
a = p.parse_args()
chrome = os.environ.get("CHROME_PATH", "C:/Program Files/Google/Chrome/Application/chrome.exe")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome)
    for width in (1440, 390):
        page = browser.new_page(viewport={"width": width, "height": 900}, accept_downloads=True)
        errors: list[str] = []
        page.on("pageerror", lambda exc, collected=errors: collected.append(str(exc)))
        if a.paired_fixture:
            fixture = {"entries": [
                {"id": "a", "sense": "water", "variants": [{"form": "one"}],
                 "observations": [{"form": "one", "context": "One full sentence.",
                                   "village": "Jugán"}]},
                {"id": "b", "sense": "water", "variants": [{"form": "two"}],
                 "observations": [{"form": "two", "context": "Another full sentence.",
                                   "village": "Kelgyest"}]}]}

            def bridge_route(route, _request, fixture=fixture):
                path = route.request.url
                if path.endswith("/api/session"):
                    route.fulfill(json={"token": "fixture"})
                elif path.endswith("/api/lexical-matcher"):
                    route.fulfill(json={"snapshot": fixture, "board": None})
                else:
                    route.fulfill(json={"saved": True})

            page.route("**/api/**", bridge_route)
        page.goto(a.url + "#atlas")
        if a.paired_fixture:
            page.locator("#matchConnection summary").click()
            page.locator("#matchConnect").click()
            page.wait_for_function(
                "document.querySelector('#matchNotice').textContent.includes('Local review')"
            )
        page.wait_for_selector("#matchGroups .group-row")
        page.locator("#matchFocus .match-evidence summary").first.click()
        if a.local or a.paired_fixture:
            page.wait_for_selector("#matchFocus .sentence")
        original = page.locator("#matchFocus > .term-card").count()
        suggestion = page.locator("#matchSuggestions > .term-card").first
        assert suggestion.count() == 1
        if width == 1440:
            suggestion.locator(".drag-handle").first.drag_to(
                page.locator("#matchFocus"), target_position={"x": 10, "y": 10})
        else:
            suggestion.get_by_role("button", name="Combine", exact=True).click()
        assert page.locator("#matchFocus > .term-card").count() > original
        page.locator("#matchUndo").click()
        assert page.locator("#matchFocus > .term-card").count() == original
        page.locator("#matchRedo").click()
        page.locator("#matchFocus").get_by_role("button", name="Set canonical").first.click()
        page.locator("#matchFocus").get_by_role("button", name="Separate term").first.click()
        page.locator("#matchFocus").get_by_role("button", name="Approve group").click()
        if a.local or a.paired_fixture:
            page.wait_for_function("document.querySelector('#matchNotice').textContent.includes('saved')")
        if a.local:
            saved = page.request.get(a.url.rsplit("/", 1)[0] + "/atlas-board-state").json()
            assert any(g["approved"] for g in saved["groups"])
            page.reload()
            page.wait_for_selector("#matchGroups .group-row")
        with page.expect_download() as downloaded:
            page.locator("#matchExport").click()
        assert downloaded.value.suggested_filename == "lexical-review.json"
        assert not errors, errors
        if a.screenshots:
            a.screenshots.mkdir(parents=True, exist_ok=True)
            page.locator("#atlas").scroll_into_view_if_needed()
            page.screenshot(path=str(a.screenshots / f"matcher-{width}.png"))
        print(f"Integrated matcher passed at {width}px")
        page.close()
    browser.close()
