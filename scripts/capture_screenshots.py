"""Capture dashboard screenshots with Playwright.

    pip install playwright && playwright install chromium
    python scripts/capture_screenshots.py --url http://troyreece --user analyst --password 'Insights@2026'
"""
import argparse
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument("--url", default="http://troyreece")
p.add_argument("--user", default="analyst")
p.add_argument("--password", default="Insights@2026")
p.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "docs" / "screenshots"))
a = p.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
exe = os.environ.get("CHROMIUM_PATH")

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1, reduced_motion="reduce")
    page.goto(a.url)
    page.wait_for_selector("#lf")
    page.screenshot(path=out / "01-login.png")
    page.fill("#u", a.user)
    page.fill("#p", a.password)
    page.click("button[type=submit]")
    page.wait_for_selector(".bar > i")
    page.wait_for_timeout(1600)
    page.screenshot(path=out / "02-overview.png", full_page=True)

    page.goto(a.url + "/#/segments")
    page.wait_for_selector("#c-radar")
    page.wait_for_timeout(1600)
    page.screenshot(path=out / "03-segments.png", full_page=True)

    page.goto(a.url + "/#/segments/Champions")
    page.wait_for_selector("#c-trend")
    page.wait_for_timeout(1600)
    page.screenshot(path=out / "04-segment-detail.png", full_page=True)

    page.goto(a.url + "/#/customers")
    page.wait_for_selector("tr.click")
    page.wait_for_timeout(400)
    page.screenshot(path=out / "05-customers.png")
    page.click("tr.click >> nth=0")
    page.wait_for_selector(".drawer #c-cust")
    page.wait_for_timeout(1600)
    page.screenshot(path=out / "06-customer-detail.png")
    page.keyboard.press("Escape")

    page.goto(a.url + "/#/movement")
    page.wait_for_selector("#c-flow")
    page.wait_for_timeout(1600)
    page.screenshot(path=out / "07-movement.png", full_page=True)

    page.goto(a.url + "/#/lookup")
    page.wait_for_selector("#f")
    page.click("button[type=submit]")
    page.wait_for_selector(".result")
    page.screenshot(path=out / "08-segment-finder.png")
    browser.close()
print("Screenshots written to", out)
