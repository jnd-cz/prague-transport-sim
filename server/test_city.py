# SPDX-License-Identifier: AGPL-3.0-or-later
"""Two browser clients and a local Worker against the same PID pack. Pass the timetable .ttp as argv[1]."""
import faulthandler
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright


def main():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as state, sync_playwright() as pw:
        proc = subprocess.Popen(["node", "server/city.mjs", sys.argv[1], state, "0"], cwd=root,
                                stdout=subprocess.PIPE, encoding="utf-8")
        # Also stop the server if Chromium or the first readline stalls.
        watchdog = threading.Timer(115, proc.terminate)
        watchdog.start()
        faulthandler.dump_traceback_later(120, exit=True)
        try:
            url = proc.stdout.readline().strip().split()[-1]
            print(url, flush=True)
            browser = pw.chromium.launch(headless=True, args=["--enable-unsafe-swiftshader"])
            errors = []

            def open_city(path):
                page = browser.new_page(viewport={"width": 1280, "height": 820})
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("requestfailed", lambda r: print(r.url, r.failure, flush=True))
                page.on("console", lambda m: print(m.text) if m.type == "error" else None)
                page.set_default_timeout(20000)
                page.goto(url + path)
                page.locator("#nearby button").first.wait_for()
                return page

            a = open_city("")
            b = open_city("")
            a.locator("#nearby button").first.click()
            a.locator("#claim").wait_for()
            a.locator("#claim").click()
            expect(a.locator("#claim")).to_contain_text("Hand back")
            print(ascii(a.locator("#info").inner_text()))
            assert b.locator("#status").inner_text() == "Shared city"
            vehicle = a.locator("#info").get_attribute("data-vehicle")
            other = b.locator(f'#nearby button[data-vehicle="{vehicle}"]')
            other.click()
            expect(b.locator("#claim")).to_have_text("Already claimed")
            expect(b.locator("#claim")).to_be_disabled()
            b.locator("#from").fill(a.locator("#info").get_attribute("data-stop"))
            b.locator("#to").fill(a.locator("#info").get_attribute("data-next"))
            b.locator("#route").click()
            expect(b.locator("#plan")).to_contain_text("→")
            b.locator("#start").click()
            other.click()
            b.locator("#board").click()
            expect(b.locator("#journey")).to_contain_text("On board")
            if os.environ.get("CITY_SCREEN"):
                a.screenshot(path=os.environ["CITY_SCREEN"])
            a.locator("#view").click()
            scene = a.frame_locator("iframe")
            scene.locator("output").wait_for(state="hidden", timeout=35000)
            scene.locator("button").click()
            a.wait_for_timeout(1500)
            if os.environ.get("CITY_SCREEN"):
                a.screenshot(path=os.environ["CITY_SCREEN"].replace(".png", "-3d.png"))
            a.locator("#view").click()
            a.locator("#depart").click()
            a.locator("#lever").focus()
            a.keyboard.press("End")
            expect(b.locator("#info")).to_contain_text("Next")
            a.locator("#claim").click()
            expect(a.locator("#claim")).not_to_contain_text("Hand back")
            expect(b.locator("#journey")).to_contain_text("On board")
            c = open_city("?local")
            c.locator("#pause").click()
            c.wait_for_timeout(250)
            old = c.locator("#time").inner_text()
            c.locator("#save").click()
            expect(c.locator("#resume")).to_be_enabled()
            expect(c.locator("#notice")).to_contain_text("Saved on this device")
            c.locator("#pause").click()
            expect(c.locator("#time")).not_to_have_text(old)
            c.reload()
            expect(c.locator("#resume")).to_be_enabled(timeout=20000)
            c.locator("#resume").click()
            expect(c.locator("#status")).to_have_text("Loading service…")
            expect(c.locator("#status")).to_have_text("Single player", timeout=20000)
            expect(c.locator("#time")).to_have_text(old)
            assert not errors, errors
            print("Two shared clients and Worker save/restore OK")
            browser.close()
        finally:
            watchdog.cancel()
            proc.terminate()
            proc.wait(timeout=10)
    faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    main()
