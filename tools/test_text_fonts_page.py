# SPDX-License-Identifier: AGPL-3.0-or-later
"""The fonts a browser really draws, as tools/text_fonts.py measures them (#1600): python -P -E tools/test_text_fonts_page.py

Its own server on a free port, a blank page: no game is loaded. In Chromium, for every stack of the game's sources:
- the font found by drawing is the one the browser itself names for a text in that stack (the DevTools protocol's
  platform fonts): two ways that share nothing but the stack;
- a family nobody has is passed over, a stack of nothing but such a family gets the browser's default, and a stack that
  begins with a family that is there gets that family;
- the page for another device (--serve) measures in the browser that opens it and its answer comes back checked.
In Firefox and WebKit, where Playwright has them and they start: every stack gets a font with a name, and system-ui is known
as the entry that won (WebKit's default font on a Linux desktop is the same one, which once hid it, 2026-12-28).
"""
import os
import sys
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
import serve  # noqa: E402
import text_fonts as T  # noqa: E402


class Measured(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = T.scan()
        cls.record = T.measure(cls.found, ["chromium", "firefox", "webkit"])
        cls.chromium = cls.record["browsers"]["chromium"]["stacks"]

    def test_the_font_drawn_is_the_font_the_browser_names(self):
        self.assertGreater(len(self.chromium), 20)
        named = 0
        for key, v in self.chromium.items():
            self.assertNotIn("error", v, key)
            if not v.get("browser"):
                continue
            named += 1
            family = v["browser"][0].rsplit(" (", 1)[0]
            # (a weight's own family name, "Noto Sans SemiBold", is the face of "Noto Sans")
            self.assertTrue(v["font"] and (family == v["font"] or family in v["same"] or family.startswith(v["font"] + " ")),
                            f"{key}: drawn {v['font']} {v['same']}, the browser names {v['browser']}")
            # under a rule's font-stretch the family's own narrow face, by the name the browser gives it
            self.assertIn(v.get("face"), (None, family), key)
        self.assertEqual(named, len(self.chromium), "the browser named a font for every stack")

    def test_the_entry_that_won(self):
        for key, v in self.chromium.items():
            face, names = key.split(" | ")[0], key.split(" | ")[1].split(", ")
            if v["winner"] is None:
                self.assertNotIn(names[-1], ("serif", "sans-serif", "monospace"), key)
                continue
            winner = v["winner"].strip('"').lower()
            self.assertIn(winner, names, key)
            # a generic family alone gets what the stack that it won gets
            if winner in ("serif", "sans-serif", "monospace") and f"{face} | {winner}" in self.chromium:
                self.assertEqual(v["font"], self.chromium[f"{face} | {winner}"]["font"], key)

    def names_every_font(self, which):
        got = self.record["browsers"][which]
        if "error" in got:
            self.skipTest(f"{which} did not start: {got['error'][:120]}")
        for key, v in got["stacks"].items():
            self.assertTrue(v.get("font"), f"{key}: {v}")
            self.assertGreater(v["box"], 0.8, key)
            if key.split(" | ")[1].startswith("system-ui"):
                self.assertEqual(v["winner"], "system-ui", key)

    def test_firefox_names_every_font_too(self):
        self.names_every_font("firefox")

    def test_webkit_names_every_font_too(self):
        self.names_every_font("webkit")


class Asked(unittest.TestCase):
    def ask(self, page, *stacks):
        ask = [{"key": str(i), "tokens": list(s), "weight": "400", "style": "normal", "stretch": "normal"} for i, s in enumerate(stacks)]
        r = page.evaluate(T.PROBE, {"stacks": ask, "names": sorted(set(T.system_families()) | set(T.USUAL))})
        return [r["stacks"][str(i)] for i in range(len(stacks))]

    def test_a_family_nobody_has_and_one_that_is_there(self):
        T.ProbePage.stacks, T.ProbePage.names, took = T.probes(T.scan()), sorted(T.USUAL), []
        T.ProbePage.took = staticmethod(lambda answer: took.append(answer) or "stored")
        server = serve.Server(("127.0.0.1", 0), T.ProbePage)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                page = browser.new_page(locale="en-US")
                page.goto(f"http://127.0.0.1:{server.server_port}/blank")
                mono, missing, alone, bad = self.ask(page, ["monospace"], ['"No Such Family 1600"', "monospace"], ['"No Such Family 1600"'], ["12px"])
                self.assertEqual((missing["winner"], missing["same"]), ("monospace", mono["same"]))
                self.assertTrue(mono["same"], "the monospace font has a name")
                self.assertIsNone(alone["winner"])
                self.assertIn("error", bad)
                # the font monospace gets, asked by its own name before another generic: that name wins
                name = mono["same"][0]
                first, = self.ask(page, [f'"{name}"', "serif"])
                self.assertEqual((first["winner"], name in first["same"]), (f'"{name}"', True))
                # the page for another device: it measures by itself and sends its answer
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                page.wait_for_function("() => document.getElementById('out').textContent.startsWith('stored')", timeout=120000)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
            T.ProbePage.took = None
        self.assertEqual(len(took), 1)
        self.assertEqual(T.browser_of(took[0]["ua"])[0], "Chromium")
        self.assertEqual(set(took[0]["stacks"]), {p["key"] for p in T.ProbePage.stacks})
        self.assertTrue(all("winner" in v for v in took[0]["stacks"].values()))


if __name__ == "__main__":
    unittest.main()
