# SPDX-License-Identifier: AGPL-3.0-or-later
"""The build's wire rule against the page's (tools/wire.py, src/wire.js; #1059): python -P -E tools/test_wire_build.py.
Both run on the same made-up tracks, structures and posted clearances, in a page that serves the checkout itself on a
free port, and every answer is held together: the lifted undersides, the low points, the places, the wire's height and
the nearest lifted point at scattered places."""
import functools
import http.server
import json
import math
import os
import random
import sys
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
import wire  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NORMAL = 5.34
LIMIT = 120   # s for the page

PAGE = '''async (S) => {
  const {Ceilings, makeWire, headroomAt} = await import('/src/wire.js');
  const C = new Ceilings();
  for (const [x, y, z, zr] of S.points) C.add(x, y, z, zr === null ? NaN : zr);
  const posted = headroomAt(S.headroom);
  const lifted = C.lift(posted);
  const W = makeWire(S.tracks, C, S.normal);
  return {count: C.count, lifted, low: W.low, drops: W.drops, impossible: W.impossible, lifts: W.lifts,
    posted: S.ask.map(([x, y]) => posted(x, y)),
    over: S.ask.map(([x, y, zr]) => W.over(x, y, zr)),
    liftAt: S.ask.map(([x, y]) => { const p = W.liftAt(x, y); return p ? [p.x, p.y, p.z] : null; }),
    liftNear: S.ask.map(([x, y]) => W.liftNear(x - 3, y - 3, x + 3, y + 3)),
    highest: S.ask.map(([x, y]) => C.highest(x, y, 0.45)),
    lowest: S.ask.map(([x, y, zr]) => C.lowest(x, y, zr + 3.6, zr + S.normal + 0.15))};
}'''


def scene(seed):
    """Tracks in a 400 m square at their own heights, slabs over them at 3.5 to 7 m (some too low for a collector, some
    with a thin deck), and posted clearances on ways beside some."""
    r = random.Random(seed)
    tracks, points, headroom = [], [], []
    for _ in range(6):
        x, y, hd, z = r.uniform(-200, 200), r.uniform(-200, 200), r.uniform(0, math.tau), r.uniform(190, 230)
        sm, zs = [], []
        for _ in range(r.randint(40, 160)):
            sm.append([x, y])
            zs.append(z)
            st = r.uniform(0.6, 9.0)
            hd += r.uniform(-0.05, 0.05)
            x, y, z = x + math.cos(hd) * st, y + math.sin(hd) * st, z + r.uniform(-0.03, 0.03) * st
        tracks.append({"smooth": sm, "z": zs})
    for t in tracks:
        for _ in range(r.randint(0, 3)):
            i = r.randrange(len(t["smooth"]))
            (cx, cy), zr = t["smooth"][i], t["z"][i]
            under, depth = r.uniform(3.5, 7.0), r.uniform(0.2, 1.4)
            w, ln, a = r.uniform(2, 9), r.uniform(4, 14), r.uniform(0, math.tau)
            u = 0.0
            while u <= ln:
                v = -w
                while v <= w:
                    px, py = cx + math.cos(a) * u - math.sin(a) * v, cy + math.sin(a) * u + math.cos(a) * v
                    rail = zr if r.random() < 0.97 else None
                    points.append([px, py, zr + under + r.uniform(0, 0.05), rail])
                    points.append([px, py, zr + under + depth, rail])
                    v += 0.4
                u += 0.4
            if r.random() < 0.5:
                headroom.append({"p": [[cx - 30, cy - 4], [cx + 30, cy + 6]], "mh": r.choice([3.1, 3.5, 4.0, 4.5])})
    ask = []
    for t in tracks:
        for _ in range(60):
            i = r.randrange(len(t["smooth"]))
            ask.append([t["smooth"][i][0] + r.uniform(-8, 8), t["smooth"][i][1] + r.uniform(-8, 8), t["z"][i] + r.uniform(-0.5, 0.5)])
    return {"tracks": tracks, "points": points, "headroom": headroom, "ask": ask, "normal": NORMAL}


def build(S):
    C = wire.Ceilings()
    for x, y, z, zr in S["points"]:
        C.add(x, y, z, math.nan if zr is None else zr)
    posted = wire.headroom_at(S["headroom"])
    lifted = C.lift(posted)
    W = wire.make_wire(S["tracks"], C, S["normal"])
    return {"count": C.count, "lifted": lifted, "low": W.low, "drops": W.drops, "impossible": W.impossible, "lifts": W.lifts,
            "posted": [posted(x, y) for x, y, _ in S["ask"]],
            "over": [W.over(x, y, zr) for x, y, zr in S["ask"]],
            "liftAt": [(lambda p: [p["x"], p["y"], p["z"]] if p else None)(W.lift_at(x, y)) for x, y, _ in S["ask"]],
            "liftNear": [W.lift_near(x - 3, y - 3, x + 3, y + 3) for x, y, _ in S["ask"]],
            "highest": [C.highest(x, y, 0.45) for x, y, _ in S["ask"]],
            "lowest": [C.lowest(x, y, zr + 3.6, zr + S["normal"] + 0.15) for x, y, zr in S["ask"]]}


def close(a, b, tol=1e-9):
    """Two answers the same: numbers within tol, the rest alike."""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    return a == b


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Parity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.set_default_timeout(LIMIT * 1000)
        cls.page.goto(f"http://127.0.0.1:{cls.server.server_port}/README.md")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()

    def test_the_build_answers_as_the_page_on_made_up_scenes(self):
        seen = {"lifted": 0, "low": 0, "drops": 0, "impossible": 0, "lifts": 0, "lowered": 0}
        for seed in range(1, 7):
            S = scene(seed)
            js = self.page.evaluate(PAGE, json.loads(json.dumps(S)))
            py = build(S)
            for k in js:
                self.assertTrue(close(js[k], py[k]), f"seed {seed}: `{k}` differs: the page {str(js[k])[:300]} the build {str(py[k])[:300]}")
            for k in ("lifted", "low", "drops", "impossible", "lifts"):
                seen[k] += len(py[k])
            seen["lowered"] += sum(1 for h in py["over"] if h < NORMAL - 0.01)
        # (the scenes do reach every branch of the rule: none of the lists is empty over the six)
        for k, n in seen.items():
            self.assertGreater(n, 0, f"no scene had any `{k}`")

    def test_a_wire_under_a_slab_and_back_on_its_slope(self):
        C = wire.Ceilings()
        x = 0.0
        while x <= 4:
            y = -5.0
            while y <= 5:
                C.add(x, y, 204.8, 200.0)
                C.add(x, y, 206.0, 200.0)
                y += 0.4
            x += 0.4
        C.lift(lambda x, y: 0)
        track = {"smooth": [[-600 + 1.5 * i, 0.0] for i in range(801)], "z": [200.0] * 801}
        W = wire.make_wire([track], C, NORMAL)
        self.assertAlmostEqual(W.over(2.0, 0.0, 200.0), 4.8 - wire.WIRE_UNDER, places=6)
        self.assertAlmostEqual(W.over(102.0, 0.0, 200.0), 4.8 - wire.WIRE_UNDER + 98 * wire.WIRE_GRADE, delta=0.01)
        self.assertEqual(W.over(400.0, 0.0, 200.0), NORMAL)
        self.assertEqual([d["under"] for d in W.drops], [4.8])


if __name__ == "__main__":
    unittest.main()
