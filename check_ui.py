"""Optional end-to-end test. Requires Playwright and installed Chrome."""
import os
import subprocess
import sys
import time

import httpx
from playwright.sync_api import sync_playwright, expect


def exercise(page):
    page.goto("http://127.0.0.1:8157")
    page.locator(".node").first.click()
    page.locator("dialog .profile").first.click()
    expect(page.locator("dialog code")).to_be_visible()
    page.keyboard.press("Escape")
    page.click("#run")
    page.wait_for_selector("#result details")
    page.screenshot(path="/tmp/agenttrust-desktop.png")
    page.fill("#brief", "cheap portable laptop")
    page.click("#run")
    expect(page.locator("#error")).to_contain_text("ranking priority")
    page.select_option("#priority", "ML")
    page.click("#run")
    expect(page.locator("#evidence")).to_contain_text("withheld")
    expect(page.locator("#state")).to_have_text("completed")
    page.click('a[href="#directory"]')
    page.click('#profiles [data-agent="Delta"]')
    expect(page.locator("dialog")).to_contain_text("Writing")
    expect(page.locator("dialog")).to_contain_text("Analysis")
    page.keyboard.press("Escape")
    page.click('a[href="#trust"]')
    page.click('#analytics [data-agent="Scout"]')
    expect(page.locator("dialog")).to_contain_text("92 → 97")
    page.keyboard.press("Escape")
    page.click('#analytics [data-run]')
    expect(page.locator("dialog")).to_contain_text("Recommendation delivered")
    page.keyboard.press("Escape")
    page.click('a[href="#directory"]')
    page.click('[data-availability="Analyst"]')
    expect(page.locator('[data-availability="Analyst"]')).to_have_attribute('aria-checked','false')
    page.click('a[href="#workspace"]')
    page.click('#run')
    expect(page.locator('#map')).to_contain_text("Delta")
    expect(page.locator('#state')).to_have_text("completed")
    page.click('#inspect')
    expect(page.locator('#audit')).to_contain_text("Offline")
    page.click('a[href="#directory"]')
    page.click('[data-availability="Analyst"]')
    expect(page.locator('[data-availability="Analyst"]')).to_have_attribute('aria-checked','true')
    page.set_viewport_size({"width":390,"height":844})
    for view in ["directory","trust","workspace","lab"]:
        page.click(f'a[href="#{view}"]')
        assert page.evaluate("document.body.scrollWidth") == 390, view
    for case, evidence in [("impersonation","Mask / Analysis"),("reviews","5/5"),("bad","98 → 73")]:
        page.click(f'[data-attack="{case}"]')
        expect(page.locator("#evidence")).to_contain_text(evidence, timeout=10000)
        expect(page.locator("#state")).to_have_text("completed",timeout=10000)
    page.locator(".network").scroll_into_view_if_needed()
    page.screenshot(path="/tmp/agenttrust-mobile.png")
    page.click('#inspect')
    page.reload()
    expect(page.locator('#audit')).to_contain_text("Replacement → Analyst")
    expect(page.locator('#audit .comparison')).to_contain_text("₹78,900")
    assert page.evaluate("document.body.scrollWidth") == 390
    page.locator('.rejected').scroll_into_view_if_needed()
    page.screenshot(path="/tmp/at6-mobile.png")
    page.set_viewport_size({"width":1440,"height":960})
    page.evaluate("window.scrollTo(0,0)")
    page.screenshot(path="/tmp/at6-desktop.png")
    page.select_option('#auditRun',index=1)
    expect(page.locator('#audit')).to_contain_text("Alias5")
    page.click('a[href="#workspace"]')
    page.click("#run")
    page.click("#stop")
    expect(page.locator("#state")).to_have_text("cancelled")
    page.reload()
    expect(page.locator("#state")).to_have_text("cancelled")


if __name__ == "__main__":
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--port", "8157",
                               "--log-level", "warning"],
                              env=dict(os.environ, AGENT_DB=":memory:", STEP_DELAY="0.35"))
    try:
        for _ in range(50):
            if server.poll() is not None:
                raise RuntimeError("Test server failed to start")
            try:
                httpx.get("http://127.0.0.1:8157/api/state").raise_for_status()
                break
            except httpx.ConnectError:
                time.sleep(0.1)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width":1440,"height":960})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.set_default_timeout(6000)
            exercise(page)
            assert not errors, errors
            browser.close()
            print("Browser checks passed")
    finally:
        server.terminate()
        server.wait()
