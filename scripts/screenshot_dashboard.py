"""Render PNG screenshots of the dashboard panels for the README (Stage E).

This is a dev-only helper. It opens docs/index.html in a headless Chrome through
Playwright, waits for the network to go idle and for the Plotly charts to draw
(the svg mark), then saves a full-page shot and one shot per panel into
docs/screenshots.

Playwright is NOT in requirements.txt on purpose (it is a dev tool, not needed to
run the pipeline). If it or Chrome is not installed, this prints how to install it
and exits cleanly, so the build does not break.

Install once:
    .venv/bin/pip install playwright
    .venv/bin/playwright install chrome

Then run:
    make screenshots
"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PAGE = os.path.join(ROOT, "docs", "index.html")
OUT_DIR = os.path.join(ROOT, "docs", "screenshots")

PANELS = {
    "panel-checks": "01_check_overview.png",
    "panel-covered": "02_covered_days.png",
    "panel-detection": "03_detection.png",
    "panel-trend": "04_run_trend.png",
}


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright is not installed. this is a dev-only tool, so that is fine.")
        print("to generate screenshots:")
        print("  .venv/bin/pip install playwright")
        print("  .venv/bin/playwright install chrome")
        return

    if not os.path.exists(PAGE):
        raise SystemExit("docs/index.html not found. run: make dashboard")

    os.makedirs(OUT_DIR, exist_ok=True)
    url = "file://" + PAGE

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1040, "height": 900})
        page.goto(url, wait_until="networkidle")
        # wait for Plotly to actually draw a chart (its svg mark)
        page.wait_for_selector(".plotly svg", timeout=15000)
        page.wait_for_timeout(600)

        page.screenshot(path=os.path.join(OUT_DIR, "00_full_page.png"), full_page=True)
        for div_id, name in PANELS.items():
            el = page.query_selector(f"#{div_id}")
            if el is not None:
                el.screenshot(path=os.path.join(OUT_DIR, name))
                print("wrote", os.path.join("docs", "screenshots", name))
        browser.close()

    print("wrote", os.path.join("docs", "screenshots", "00_full_page.png"))


if __name__ == "__main__":
    main()
