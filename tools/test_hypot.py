# SPDX-License-Identifier: AGPL-3.0-or-later
"""src/hypot.js (#1481): hyp and hyp3 give Math.hypot's own bits, so what decides by them in the traffic's step decides
as before; and src/waits.js anyCircle, which asks whether there is a circle of waits without making anything, against
circles() on made-up graphs (no data needed), and keeps none of the agents it followed: one kept holds its ride.

    python -P -E tools/test_hypot.py
A browser test (a few seconds): the modules are the page's. A fault here after a Chromium update means V8 sums
Math.hypot another way: seeded runs then move with the browser, not with a change of ours.
"""
import faulthandler
import os
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

CASES = """async () => {
  const { hyp, hyp3 } = await import('/src/hypot.js'), { rng } = await import('/src/random.js');
  const { anyCircle, circles } = await import('/src/waits.js');
  const rand = rng(1481), r = { n: 0, two: 0, three: 0, graphs: 0, rings: 0, wrong: 0 };
  // (metres of a step, a street and the city, and very small and large ones; zeros and equal parts among them)
  const part = () => { const k = rand(); return k < 0.03 ? 0 : (rand() - 0.5) * 10 ** (k < 0.9 ? Math.floor(rand() * 6) - 1 : Math.floor(rand() * 40) - 20); };
  for (let i = 0; i < 1e6; i++) {
    const x = part(), y = i % 50 ? part() : x, z = part();
    r.n++;
    if (hyp(x, y) !== Math.hypot(x, y)) r.two++;
    if (hyp3(x, y, z) !== Math.hypot(x, y, z)) r.three++;
  }
  // agents each waiting for up to two others: a circle where circles() finds one, on lists of all of them
  for (let i = 0; i < 20000; i++) {
    const n = 2 + Math.floor(rand() * 9), as = Array.from({ length: n }, (_, id) => ({ id, w: [null, null] }));
    for (const a of as) for (let k = 0; k < 2; k++) if (rand() < 0.45) { const o = as[Math.floor(rand() * n)]; if (o !== a) a.w[k] = o; }
    const has = circles(as, (a) => a.w.filter(Boolean)).length > 0;
    r.graphs++; if (has) r.rings++;
    if (anyCircle(as, (a, k) => a.w[k], 2) !== has) r.wrong++;
  }
  // a chain of twelve, and the same closed to a circle: followed to its end, then let go
  window.followed = [];
  for (const closed of [false, true]) {
    const as = Array.from({ length: 12 }, (_, id) => ({ id, w: null }));
    as.forEach((a, i) => { a.w = as[i + 1] || (closed ? as[0] : null); });
    if (anyCircle(as, (a) => a.w) !== closed) r.wrong++;
    for (const a of as) window.followed.push(new WeakRef(a));
  }
  return r;
}"""


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


class Hypot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        faulthandler.dump_traceback_later(120, exit=True)
        server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
        server.identity, server.rate, server.lan = None, 0, False
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                try:
                    page = browser.new_page()
                    page.goto(f"http://127.0.0.1:{server.server_port}/src/hypot.js", timeout=60000)
                    cls.r = page.evaluate(CASES)
                    cdp = page.context.new_cdp_session(page)
                    for _ in range(2):
                        cdp.send("HeapProfiler.collectGarbage")
                    cls.kept = page.evaluate("window.followed.map((x) => !!x.deref())")
                finally:
                    browser.close()
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()

    def test_the_bits_of_math_hypot(self):
        self.assertEqual((self.r["n"], self.r["two"], self.r["three"]), (1000000, 0, 0))

    def test_any_circle_as_circles_finds(self):
        self.assertEqual(self.r["wrong"], 0)
        self.assertGreater(self.r["rings"], 1000)
        self.assertGreater(self.r["graphs"] - self.r["rings"], 1000)

    def test_the_agents_followed_are_let_go(self):
        self.assertEqual(self.kept, [False] * 24)


if __name__ == "__main__":
    unittest.main()
