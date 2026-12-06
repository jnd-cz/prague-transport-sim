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

FIRST, SECOND = C.LAYERS
HAS = {FIRST: ["objectid", "ctmtp_kod", "nazev"], SECOND: ["objectid", "ctmtp_kod", "uhel", "rok", "dat_zmena", "nazev"]}


def point(i, kod=606010, x=14.4, y=50.08, **more):
    return {"attributes": {"objectid": i, "ctmtp_kod": kod, **more}, "geometry": {"x": x, "y": y}}


def server(answer):
    """A map server: a layer's description by what HAS says, else answer(params, layer)."""
    def ask(params, url):
        layer = next(n for n in sorted(C.LAYERS, key=len, reverse=True) if f"/{n}/" in url)
        if not url.endswith("/query"):
            return {"fields": [{"name": n} for n in HAS[layer]]}
        return answer(params, layer)
    return ask


class Fetch(unittest.TestCase):
    BOX = [(14.0, 50.0, 14.1, 50.1)]

    def test_every_point_once_through_the_pages_of_each_box(self):
        asked = []

        def answer(params, layer):
            asked.append((layer, params["geometry"], params["resultOffset"]))
            if params["geometry"].startswith("14.0"):   # (the first box answers in two pages)
                if params["resultOffset"] == 0:
                    return {"features": [point(3), point(1)], "exceededTransferLimit": True}
                return {"features": [point(2)]}
            return {"features": [point(2), point(9)]}    # (the second box holds one of the first's points too)

        out = C.fetch([(14.0, 50.0, 14.1, 50.1), (14.1, 50.0, 14.2, 50.1)], ask=server(answer), pause=0, layers=(FIRST,))
        self.assertEqual([f["attributes"]["objectid"] for f in out], [1, 2, 3, 9])
        self.assertEqual(asked, [(FIRST, "14.0,50.0,14.1,50.1", 0), (FIRST, "14.0,50.0,14.1,50.1", C.PAGE), (FIRST, "14.1,50.0,14.2,50.1", 0)])

    def test_both_layers_are_asked_and_a_point_says_its_layer(self):
        # (the two layers number their objects apart: the same number in each is two objects)
        out = C.fetch(self.BOX, ask=server(lambda p, layer: {"features": [point(7, uhel=90.0)] if layer == SECOND else [point(7)]}), pause=0)
        self.assertEqual([(f["layer"], f["attributes"]["objectid"]) for f in out], [(FIRST, 7), (SECOND, 7)])
        self.assertEqual(out[1]["attributes"]["uhel"], 90.0)

    def test_it_asks_for_the_kept_codes_and_the_wall_brackets_and_the_fields_a_layer_has(self):
        seen = {}

        def answer(params, layer):
            seen[layer] = dict(params)
            return {"features": []}

        C.fetch(self.BOX, ask=server(answer), pause=0)
        codes = sorted(set(F.DTMP) | set(C.ALSO))
        self.assertIn(606031, codes)
        self.assertEqual(seen[FIRST]["where"], "ctmtp_kod IN (" + ",".join(str(k) for k in codes) + ")")
        self.assertEqual((seen[FIRST]["outFields"], seen[SECOND]["outFields"]), ("objectid,ctmtp_kod", "objectid,ctmtp_kod,uhel,rok,dat_zmena"))
        self.assertEqual((seen[FIRST]["inSR"], seen[FIRST]["outSR"]), (4326, 4326))   # (asked for S-JTSK the server leaves out the datum shift)

    def test_the_servers_error_stops_the_fetch(self):
        with self.assertRaises(SystemExit):
            C.fetch(self.BOX, ask=server(lambda p, layer: {"error": {"code": 400}}), pause=0)
        with self.assertRaises(SystemExit):   # (and where a layer does not describe itself, before any box is asked)
            C.fetch(self.BOX, ask=lambda p, u: {"error": {"code": 404}}, pause=0)

    def test_the_answer_is_what_the_feature_layer_reads(self):
        kept = sorted(F.DTMP)[0]
        out = C.fetch(self.BOX, ask=server(lambda p, layer: {"features": [point(7, kept), point(8, 606031)]}), pause=0)
        recs = F.survey_points({"features": out}, lambda lat, lon: (lon, lat))
        # (the first layer's ids as a line's are; the second's apart; no record of a wall bracket yet, #277)
        self.assertEqual([(o["id"], o["source"]) for o in recs], [("dtmp:7", "dtmpoints"), ("dtmp:ads:7", "dtmpoints")])


class FetchAll(unittest.TestCase):
    """--prague: the whole of each layer, paged past the last page's highest objectid (#1089)."""

    def test_pages_by_objectid_until_an_empty_one(self):
        asked = []
        pts = {FIRST: [point(i) for i in (2, 5, 8, 11)], SECOND: [point(4, uhel=10.0)]}

        def answer(params, layer):
            asked.append((layer, params["where"].rsplit(" AND ", 1)[1]))
            self.assertNotIn("geometry", params)
            self.assertEqual(params["orderByFields"], "objectid")
            last = int(params["where"].rsplit("> ", 1)[1])
            return {"features": [p for p in pts[layer] if p["attributes"]["objectid"] > last][:3]}

        out = C.fetch_all(ask=server(answer), pause=0)
        self.assertEqual([(f["layer"], f["attributes"]["objectid"]) for f in out],
                         [(FIRST, 2), (FIRST, 5), (FIRST, 8), (FIRST, 11), (SECOND, 4)])
        self.assertEqual(asked, [(FIRST, "objectid > -1"), (FIRST, "objectid > 8"), (FIRST, "objectid > 11"),
                                 (SECOND, "objectid > -1"), (SECOND, "objectid > 4")])

    def test_it_asks_for_the_kept_codes_and_stops_where_the_server_does_not_move_on(self):
        seen = []

        def answer(params, layer):
            seen.append(params["where"])
            return {"features": [point(3)]}   # (the same page again: a server ignoring the where clause)

        with self.assertRaises(SystemExit):
            C.fetch_all(ask=server(answer), pause=0, layers=(FIRST,))
        codes = sorted(set(F.DTMP) | set(C.ALSO))
        self.assertTrue(seen[0].startswith("ctmtp_kod IN (" + ",".join(str(k) for k in codes) + ") AND "))
        with self.assertRaises(SystemExit):
            C.fetch_all(ask=server(lambda p, layer: {"error": {"code": 400}}), pause=0)


if __name__ == "__main__":
    unittest.main()
