# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/city_points.py: the archive survey's points round every track of the city (#973). No request leaves the test:
the map server is a function.

    python -P -E tools/test_city_points.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_points as C  # noqa: E402
import features as F  # noqa: E402


def point(i, kod=606010, x=14.4, y=50.08):
    return {"attributes": {"objectid": i, "ctmtp_kod": kod}, "geometry": {"x": x, "y": y}}


class Fetch(unittest.TestCase):
    def test_every_point_once_through_the_pages_of_each_box(self):
        asked = []

        def ask(params, url):
            asked.append((params["geometry"], params["resultOffset"], url))
            if params["geometry"].startswith("14.0"):   # (the first box answers in two pages)
                if params["resultOffset"] == 0:
                    return {"features": [point(3), point(1)], "exceededTransferLimit": True}
                return {"features": [point(2)]}
            return {"features": [point(2), point(9)]}    # (the second box holds one of the first's points too)

        out = C.fetch([(14.0, 50.0, 14.1, 50.1), (14.1, 50.0, 14.2, 50.1)], ask=ask, pause=0)
        self.assertEqual([f["attributes"]["objectid"] for f in out], [1, 2, 3, 9])
        self.assertEqual([(g, o) for g, o, _ in asked],
                         [("14.0,50.0,14.1,50.1", 0), ("14.0,50.0,14.1,50.1", C.PAGE), ("14.1,50.0,14.2,50.1", 0)])
        self.assertTrue(all(C.LAYER in url for _, _, url in asked))

    def test_it_asks_for_the_codes_the_feature_layer_keeps(self):
        seen = {}

        def ask(params, url):
            seen.update(params)
            return {"features": []}

        C.fetch([(14.0, 50.0, 14.1, 50.1)], ask=ask, pause=0)
        self.assertEqual(seen["where"], "ctmtp_kod IN (" + ",".join(str(k) for k in sorted(F.DTMP)) + ")")
        self.assertEqual((seen["inSR"], seen["outSR"]), (4326, 4326))   # (asked for S-JTSK the server leaves out the datum shift)

    def test_the_servers_error_stops_the_fetch(self):
        with self.assertRaises(SystemExit):
            C.fetch([(14.0, 50.0, 14.1, 50.1)], ask=lambda p, u: {"error": {"code": 400}}, pause=0)

    def test_the_answer_is_what_the_feature_layer_reads(self):
        out = C.fetch([(14.0, 50.0, 14.1, 50.1)], ask=lambda p, u: {"features": [point(7, sorted(F.DTMP)[0])]}, pause=0)
        recs = F.survey_points({"features": out}, lambda lat, lon: (lon, lat))
        self.assertEqual([(o["id"], o["source"]) for o in recs], [("dtmp:7", "dtmpoints")])


if __name__ == "__main__":
    unittest.main()
