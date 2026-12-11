"""CI-only Chromium smoke test of the actual local page."""
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
proc = subprocess.Popen([sys.executable, "demo/server.py", "--port", "8768"], cwd=root)
try:
    for _ in range(50):
        try:
            with urlopen("http://127.0.0.1:8768/", timeout=1) as response:
                if response.status == 200:
                    break
        except OSError:
            time.sleep(.2)
    else:
        raise AssertionError("Server unavailable")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8768/")
        expect(page.locator("#controls")).to_contain_text("Verify caller")
        page.get_by_role("button", name="Verify caller").click()
        page.get_by_role("button", name="fare · suggested", exact=True).click()
        page.get_by_role("button", name="Look up ride").click()
        expect(page.locator("#chat")).to_contain_text("Is that right?")
        expect(page.locator("#trace")).not_to_contain_text("calculate_adjustment")
        page.get_by_role("button", name="Yes, correct").click()
        expect(page.locator("#outcome")).to_contain_text("₹500")
        expect(page.locator("#outcome")).to_contain_text("Handoff: fleet")
        expect(page.locator("#trace")).to_contain_text("calculate_adjustment")
        page.locator("#scenario").select_option("missing")
        page.get_by_role("button", name="Verify caller").click()
        page.get_by_role("button", name="fare · suggested", exact=True).click()
        page.get_by_role("button", name="Look up ride").click()
        page.get_by_role("button", name="Yes, correct").click()
        expect(page.locator("#outcome")).to_contain_text("Handoff: human")
        expect(page.locator("#trace")).not_to_contain_text("calculate_adjustment")
        page.get_by_role("button", name="Start new call").click()
        page.get_by_role("button", name="Safety override").click()
        expect(page.locator("#outcome")).to_contain_text("Handoff: human")
        expect(page.locator("#chat")).to_contain_text("cannot contact a person")
        assert not errors, errors
        browser.close()
finally:
    proc.terminate()
    proc.wait(timeout=10)
