# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ti_scan.py: the windows of each phase, the supports asked in a phase's zone and the rest after, the places
asked before left out, a run stopped and resumed (#277). The map service is a function here.

    python -P -E tools/test_ti_scan.py
"""
import io
import os
import sys
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ti_scan as S  # noqa: E402


class Frame:
    # (the city frame is S-JTSK shifted, so a test can say where a dot is in both)
    def to_jtsk(self, x, y):
        return x - 740000.0, y - 1040000.0

    def from_jtsk(self, e, n):
        return e + 740000.0, n + 1040000.0


def png(dots, e0, n0, half=S.WIN, px=S.T.WIN_PX):
    """A drawing with a dark 5 x 5 pixel square at each (e, n)."""
    from PIL import Image
    a = np.full((px, px), 255, np.uint8)
    for e, n in dots:
        c = int((e - (e0 - half)) / (2 * half) * px)
        r = int(((n0 + half) - n) / (2 * half) * px)
        a[r - 2:r + 3, c - 2:c + 3] = 0
    b = io.BytesIO()
    Image.fromarray(a).save(b, format="PNG")
    return b.getvalue()


class Windows(unittest.TestCase):
    def test_tiles(self):
        # (160 m windows 150 m apart: a window meets the zone; a support on a border is whole in one of two)
        self.assertEqual(S.tiles(shapely.LineString([(0, 0), (300, 0)]).buffer(1.0)), [(0.0, 0.0), (150.0, 0.0), (300.0, 0.0)])
        self.assertEqual(S.tiles(shapely.box(-10, -10, 10, 10)), [(0.0, 0.0)])
        self.assertEqual(S.tiles(shapely.box(70, -10, 76, 10)), [(0.0, 0.0), (150.0, 0.0)])
        self.assertEqual(S.tiles(shapely.Polygon()), [])


class Run(unittest.TestCase):
    def setUp(self):
        # (one window at city (0, 0) = S-JTSK (-740000, -1040000); dots 10 m, 50 m and 70 m north of the track, and
        # one at a place asked before)
        self.e0, self.n0 = -740000.0, -1040000.0
        self.dots = [(self.e0 + 1, self.n0 + 10), (self.e0 + 1, self.n0 + 50), (self.e0 + 1, self.n0 + 70), (self.e0 - 40, self.n0 - 5)]
        self.asked = []

    def ask(self, q, url):
        e, n = (float(v) for v in q["bbox"].split(",")[:2])
        self.asked.append((round(e + S.T.HALF, 1), round(n + S.T.HALF, 1)))
        return {"features": [{"layerName": "sdil_st_ti_podp_zar", "properties": {"podpernezarizeni_t": "hák", "nazevvlastnika": "X"}}]}

    def steps(self):
        return [("tram", [(0.0, 0.0)], shapely.LineString([(-100, 0), (100, 0)]).buffer(60.0))]

    def test_the_zone_then_the_rest(self):
        held = S.Held({}, before=[(self.e0 - 40.5, self.n0 - 5.5)])
        nw, na = S.run(self.steps(), Frame(), held, draw=lambda p: png(self.dots, self.e0, self.n0), ask=self.ask, pause=0,
                       log=lambda s: None, pngs=None)
        self.assertEqual(nw, 1)
        # (the zone's two first, the one 70 m out in `rest`; the one asked before never)
        got = [(round(e - self.e0), round(n - self.n0)) for e, n in self.asked]
        self.assertEqual((sorted(got[:2]), got[2:]), ([(1, 10), (1, 50)], [(1, 70)]))
        self.assertEqual([r["phase"] for r in held.doc["found"].values()], ["tram", "tram", "rest"])
        self.assertEqual(len(held.doc["windows"]["0,0"]["dots"]), 4)
        self.assertEqual(S.T.what(next(iter(held.doc["found"].values()))), "hook")

    def test_a_stopped_run_goes_on(self):
        doc = {}
        held = S.Held(doc)
        calls = iter([False, False, True])
        S.run(self.steps(), Frame(), held, draw=lambda p: png(self.dots, self.e0, self.n0), ask=self.ask, pause=0,
              log=lambda s: None, stop=lambda: next(calls, True), pngs=None)
        self.assertEqual(len(self.asked), 1)
        held = S.Held(doc)        # (the next night: the window drawn is not drawn again, its dots are asked in `rest`)
        drawn = []
        S.run(self.steps(), Frame(), held, draw=lambda p: drawn.append(p) or png(self.dots, self.e0, self.n0), ask=self.ask,
              pause=0, log=lambda s: None, pngs=None)
        self.assertEqual(drawn, [])
        self.assertEqual(len(self.asked), 4)

    def test_until(self):
        t = [1_000_000.0]
        stop = S.until("07:00", clock=lambda: t[0])
        self.assertFalse(stop())
        t[0] += 86401
        self.assertTrue(stop())


if __name__ == "__main__":
    unittest.main()
