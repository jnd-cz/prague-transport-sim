# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/catenary.py: the overhead line's supports by the game's rule, in the build (#14).

    python -P -E tools/test_catenary.py

On a made-up straight line running east (the route's left is north): a pole at the kerb past the carriageway, a
rosette on a facade at the kerb or just behind the sidewalk, a pole at a retaining wall's foot, a pole on a bridge's
parapet, a bracket arm in place of a long span, the spans' spacing by the curve's radius, and the records.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catenary as C  # noqa: E402


def line(roads=(), buildings=(), spans=(), curv=0, length=200):
    """A straight double track along y 0 and y -3 (our route on y 0, running east), length m."""
    n = length + 1
    return {"path": [[0, 0], [length, 0]], "pathExt": {"before": [], "after": []},
            "tracks": [{"p": [[0, 0], [length, 0]]}, {"p": [[0, -3], [length, -3]]}],
            "roads": list(roads), "buildings": [{"p": b} for b in buildings], "spans": list(spans),
            "curvature": {"unit": 1e-9, "path": [curv] * n}}


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


class Rule(unittest.TestCase):
    def test_a_pole_at_the_kerb_past_the_carriageway(self):
        # (a 12.6 m carriageway down the tracks, widened 3.2 m for them as the page widens it: its edge 7.6 m out, the pole
        # 0.45 m past the first free 0.4 m step beyond it, on both sides)
        r = C.Rule(line(roads=[{"p": [[0, 0], [200, 0]], "w": 12.6}]))
        wall, lat, x, y = r.anchor(50, 1)
        self.assertFalse(wall)
        self.assertAlmostEqual(lat, 7.6 + 0.45, places=6)
        self.assertAlmostEqual(y, lat, places=6)
        self.assertAlmostEqual(r.anchor(50, -1)[1], 7.6 + 0.45, places=6)

    def test_a_facade_at_the_kerb_or_just_behind_it_carries_a_rosette(self):
        r = C.Rule(line(buildings=[box(0, 3.5, 200, 20)]))
        wall, lat, x, y = r.anchor(50, 1)
        self.assertTrue(wall)
        self.assertAlmostEqual(lat, 3.6 - 0.1, places=6)  # (met at 3.6 m: the facade 3.5 m out)
        r = C.Rule(line(buildings=[box(0, 6.5, 200, 20)]))
        wall, lat, x, y = r.anchor(50, 1)  # (a free kerb at 2.4 m; the facade within 5.5 m behind it)
        self.assertTrue(wall)
        self.assertAlmostEqual(y, 6.4 + 0.4, places=6)

    def test_a_retaining_wall_and_a_bridge(self):
        r = C.Rule(line(roads=[{"p": [[0, 0], [200, 0]], "w": 8}]), walls=[{"p": [[0, 5], [200, 5]]}])  # (the street to 5.3 m)
        wall, lat, _, _ = r.anchor(50, 1)
        self.assertEqual(wall, False)
        self.assertAlmostEqual(lat, 4.8 - 0.5, places=6)  # (the wall's 0.8 m band met at 4.8 m: the pole at its foot)
        r = C.Rule(line(spans=[[40, 60]]))
        self.assertEqual(r.anchor(50, 1)[:2], (False, 8.4))
        self.assertEqual(r.anchor(70, 1)[1], 2.4 + 0.45)  # (past the bridge and its 4 m: the kerb again)

    def test_a_far_anchor_gives_way_to_a_bracket_arm(self):
        # north: a 30 m square (no anchor before a building at 16 m: none); south: the kerb close by
        r = C.Rule(line(roads=[{"p": [[0, 10], [200, 10]], "w": 18}]))
        sup = r.supports()
        sides = {(s, side) for s, side, _ in sup}
        self.assertTrue(sup)
        self.assertTrue(all(side == -1 for _, side in sides))  # (one pole south carries an arm over both tracks)

    def test_spans_closer_on_curves(self):
        self.assertEqual(C.Rule(line()).stations()[:3], [8, 40, 72])  # (straight: every 32 m)
        tight = C.Rule(line(curv=int(1 / 40 / 1e-9)))  # (a 40 m radius: every 12 m)
        self.assertEqual(tight.stations()[:3], [8, 20, 32])

    def test_the_records(self):
        recs = C.records(line(roads=[{"p": [[0, 0], [200, 0]], "w": 12.6}]))
        self.assertEqual({o["kind"] for o in recs}, {"catenary_pole"})
        o = recs[0]
        self.assertEqual((o["source"], o["mount"], o["span"], o["side"], o["lat"]), ("rule:placement", "ground", 8, 1, 8.05))
        self.assertTrue(o["id"].startswith("catenary_pole:rule:"))
        self.assertEqual(len({o["id"] for o in recs}), len(recs))

    def test_a_support_carrying_two_spans_is_one_record(self):
        # (two spans anchored at one place: line 9's route over the city graph had three, and the feature layer refuses
        # two records with one id)
        class Two:
            def __init__(self, line, walls):
                pass

            def supports(self):
                return [(8.0, 1, (False, 8.05, 0.0, 8.05)), (20.0, 1, (False, 8.05, 0.0, 8.05)),
                        (20.0, -1, (False, 8.05, 12.0, -8.05))]
        saved, C.Rule = C.Rule, Two
        try:
            recs = C.records(line())
        finally:
            C.Rule = saved
        self.assertEqual(len(recs), 2)
        self.assertEqual((recs[0]["span"], recs[0]["also"]), (8.0, [[20.0, 1, 8.05]]))
        self.assertNotIn("also", recs[1])

    def test_the_page_widens_the_streets_the_tracks_run_down(self):
        roads = [{"p": [[0, -1.5], [200, -1.5]], "w": 8}, {"p": [[0, 40], [200, 40]], "w": 8}, {"p": [[0, 0], [200, 0]], "w": 4}]
        self.assertEqual(C.widen_tram_streets(roads, line()["tracks"]), [8 + 6.4, 8, 4])  # (double track down the first)

    def test_javascripts_rounding(self):
        self.assertEqual([C._round(v) for v in (0.5, 1.5, 2.5, -0.5)], [1, 2, 3, 0])


if __name__ == "__main__":
    unittest.main()
