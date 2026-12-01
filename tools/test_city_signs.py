# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's stop signs (tools/city_signs.py, #715 step 4): python -P -E tools/test_city_signs.py"""
import os
import sys
import unittest

import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import city_signs as C  # noqa: E402
import geo  # noqa: E402
from placement import Route  # noqa: E402

EAST = [(0.0, 0.0), (400.0, 0.0)]   # a track run eastwards: its right is south (y < 0)
ROUTES = [(shapely.LineString(EAST), Route(EAST))]


class PlainFrame:
    """A frame for the tests: a box's corners as they are (no file of the real one needed)."""

    def bbox(self, pts, margin=0.0):
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(ys) - margin, min(xs) - margin, max(ys) + margin, max(xs) + margin


class Fetch(unittest.TestCase):
    def test_the_boxes_are_the_tiles_round_the_tracks(self):
        e, n = (int(v) for v in geo.tile_index(0.0, 0.0))
        x0, y0, x1, y1 = geo.tile_box(e, n)
        track = shapely.LineString([(x0 + 200, y0 + 250), (x0 + 300, y0 + 250)])   # 200 m and more from the tile's edges
        self.assertEqual(C.envelopes([track], PlainFrame(), reach=60), [(x0, y0, x1, y1)])
        self.assertEqual(len(C.envelopes([track], PlainFrame(), reach=210)), 3)     # with the west and east tiles

    def test_every_sign_once_from_both_layers_and_every_page(self):
        asked = []

        def ask(params, url):
            layer = url.split("/Hosted/")[1].split("/")[0]
            asked.append((layer, params["geometry"], params["resultOffset"]))
            self.assertEqual(params["where"], "ctmtp_kod IN (605240,605241)")
            if layer == C.LAYERS[0] and params["resultOffset"] == 0:   # a first page that says there is more
                return {"features": [{"attributes": {"objectid": 1, "ctmtp_kod": 605240}, "geometry": {"x": 14.4, "y": 50.1}}],
                        "exceededTransferLimit": True}
            return {"features": [{"attributes": {"objectid": 2, "ctmtp_kod": 605241}, "geometry": {"x": 14.5, "y": 50.2}},
                                 {"attributes": {"objectid": 3, "ctmtp_kod": 605240}}]}   # (one without a place: left out)

        signs = C.fetch([(14.0, 50.0, 14.1, 50.1), (14.1, 50.0, 14.2, 50.1)], ask=ask, pause=0)
        # (the same sign in two boxes is one; a layer's ids are its own)
        self.assertEqual([(s["layer"], s["id"], s["kod"]) for s in signs],
                         [(C.LAYERS[1], 2, 605241), (C.LAYERS[0], 1, 605240), (C.LAYERS[0], 2, 605241)])
        self.assertEqual(len(asked), 6)   # two boxes of two layers, the first layer's each in two pages
        self.assertEqual(signs[1]["lat"], 50.1)

    def test_the_servers_error_stops_the_fetch(self):
        with self.assertRaises(SystemExit):
            C.fetch([(14.0, 50.0, 14.1, 50.1)], ask=lambda p, u: {"error": {"code": 400}}, pause=0)


class Signs(unittest.TestCase):
    def test_a_stops_sign_is_the_nearest_on_the_right_within_reach(self):
        rt = ROUTES[0][1]
        signs = [(100.0, -3.0),    # right of travel, 3 m off, at s 100
                 (104.0, 3.0),     # left: the other direction's
                 (110.0, -7.0),    # 7 m from the track
                 (150.0, -3.0)]    # 50 m along from the reference
        self.assertEqual(C.sign_of(rt, 103.0, signs)[1:4], (100.0, 100.0, -3.0))
        self.assertIsNone(C.sign_of(rt, 103.0, signs[1:]))
        self.assertEqual(C.sign_of(rt, 130.0, signs)[1], 150.0)   # (the nearer to its reference of the two in reach)

    def test_what_each_source_says_of_a_stop(self):
        rt = ROUTES[0][1]
        stops = [({"id": "A", "name": "Stop", "code": "A", "q": [100.0, -1.0]}, rt),
                 ({"id": "B", "name": "Other", "code": "A", "q": [300.0, -1.0]}, rt),
                 ({"id": "C", "name": "Off", "code": "A", "q": [200.0, 80.0]}, rt)]    # beyond its path's reach
        signs = [(104.0, -3.0), (330.0, -3.0)]
        nodes = [("Stop", 106.0, 0.2), ("Stop", 300.0, 0.0),     # the second of that name is 200 m along: another stop's
                 ("Other", 300.0, 5.0)]                           # 5 m off the track: not on it
        rows = C.compare(stops, signs, nodes)
        self.assertEqual([(r["id"], r["gtfs"], r["osm"], r["dtm"]) for r in rows], [("A", 100.0, 106.0, 104.0), ("B", 300.0, None, 330.0)])
        c = C.counts(rows)
        self.assertEqual((c["stops"], c["dtm"], c["none"], c["osm"]), (2, 2, 0, 1))
        self.assertEqual((c["vs_osm"]["n"], c["vs_osm"]["over2"]), (1, 0))             # 2 m from OSM's: not over it
        self.assertEqual((c["vs_gtfs"]["over2"], c["vs_gtfs"]["over5"]), (2, 1))       # 4 m and 30 m from the feed's
        self.assertEqual((c["either_over2"], c["either_over5"]), (1, 1))               # B, by the feed's point alone

    def test_a_stop_without_a_sign(self):
        rows = C.compare([({"id": "A", "name": "Stop", "code": "A", "q": [100.0, -1.0]}, ROUTES[0][1])], [], [("Stop", 101.0, 0.0)])
        c = C.counts(rows)
        self.assertEqual((rows[0]["dtm"], c["none"], c["none_osm"], c["vs_osm"]["median"]), (None, 1, 1, None))


if __name__ == "__main__":
    unittest.main()
