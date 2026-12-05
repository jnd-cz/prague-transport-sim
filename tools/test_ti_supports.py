# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ti_supports.py: what the public TI map service says stands at the archive's poles (#277). No request leaves
the test: the map service is a function.

    python -P -E tools/test_ti_supports.py
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ti_supports as T  # noqa: E402

DPP = "Dopravní podnik hl. m. Prahy, akciová společnost"


def support(desc, owner=DPP):
    return {"layerName": "sdil_st_ti_podp_zar", "properties": {"popisobjektu": desc, "podpernezarizeni_t": "sloup trakčního vedení",
                                                                "nazevvlastnika": owner}}


def route(kind, owner=DPP):
    return {"layerName": "el_ved_trasa", "properties": {"popisobjektu": "JDCT (tram)", "typtrasyelektrickesite_t": kind, "nazevvlastnika": owner}}


class Frame:
    def xy(self, lat, lon):
        return lon * 1000, lat * 1000

    def to_jtsk(self, x, y):
        return -x, -y

    def from_jtsk(self, e, n):
        return -e, -n


def point(i, lon, lat, layer=T.ADS, kod=T.POLE):
    return {"layer": layer, "attributes": {"objectid": i, "ctmtp_kod": kod}, "geometry": {"x": lon, "y": lat}}


class Poles(unittest.TestCase):
    def test_the_second_layers_poles_inside_the_box(self):
        raw = {"features": [point(1, 14.40, 50.07), point(2, 14.50, 50.07), point(3, 14.41, 50.07, layer="DTMP_CUR_TMISZNAK_B"),
                            point(4, 14.41, 50.07, kod=606560), {"layer": T.ADS, "attributes": {"objectid": 5, "ctmtp_kod": T.POLE}}]}
        self.assertEqual([p[0] for p in T.poles(raw, Frame())], [2, 1])                       # (from the west, in S-JTSK)
        self.assertEqual([p[0] for p in T.poles(raw, Frame(), (14.39, 50.0, 14.45, 50.1))], [1])


class Ask(unittest.TestCase):
    def test_each_pole_once_at_the_middle_of_its_picture(self):
        asked = []

        def ask(params, url):
            asked.append(params)
            return {"features": [support("JDCT (tram) - 221 07")]}

        held = {"7": {"e": 0, "n": 0, "features": []}}
        n = T.ask_at([(7, -743000.0, -1044000.0), (8, -743540.18, -1044401.49)], held, ask=ask, pause=0)
        self.assertEqual((n, len(asked)), (1, 1))                                             # (7 is held: not asked again)
        q = asked[0]
        self.assertEqual(q["bbox"], "-743550.18,-1044411.49,-743530.18,-1044391.49")
        self.assertEqual((q["width"], q["i"], q["j"], q["crs"], q["request"]), (201, 100, 100, "EPSG:5514", "GetFeatureInfo"))
        self.assertEqual(held["8"]["features"][0]["popisobjektu"], "JDCT (tram) - 221 07")
        self.assertEqual(held["8"]["features"][0]["layer"], "sdil_st_ti_podp_zar")

    def test_it_stops_at_its_time_and_at_an_answer_that_is_not_one(self):
        ticks = iter([0.0, 5.0, 11.0, 12.0])
        held = {}
        n = T.ask_at([(1, 0.0, 0.0), (2, 0.0, 0.0), (3, 0.0, 0.0)], held, ask=lambda p, u: {"features": []}, pause=0, until=10.0,
                     clock=lambda: next(ticks))
        self.assertEqual((n, sorted(held)), (2, ["1", "2"]))
        with self.assertRaises(SystemExit):
            T.ask_at([(9, 0.0, 0.0)], {}, ask=lambda p, u: {"error": "x"}, pause=0)


class Gaps(unittest.TestCase):
    """The archive has no point at a support built since June 2024: the stretches of track with none near them, the
    service's drawing along them, and the dots in it asked as poles are."""

    def test_a_stretch_with_no_support_within_reach(self):
        import shapely
        lines = [shapely.LineString([(0, 0), (200, 0)])]
        sup = np.array([(0.0, 10.0), (200.0, 10.0)])
        self.assertEqual(T.gaps(lines, sup), [(0, 25.0, 175.0, 150.0)])           # (25 m reach from either support)
        self.assertEqual(T.gaps(lines, np.vstack([sup, [(100.0, 0.0)]])), [])     # (a pole in the middle: two 50 m runs)
        self.assertEqual(T.gaps(lines, np.zeros((0, 2))), [(0, 0.0, 200.0, 200.0)])

    def test_the_drawings_along_a_stretch_shared_by_both_tracks(self):
        import shapely
        lines = [shapely.LineString([(0, 0), (200, 0)]), shapely.LineString([(0, 4), (200, 4)])]
        st = [(0, 25.0, 175.0, 150.0), (1, 25.0, 175.0, 150.0)]
        self.assertEqual(T.windows(st, lines), [(0.0, 0.0), (80.0, 0.0), (160.0, 0.0)])

    def test_a_dot_of_the_drawing_and_its_place(self):
        g = np.full((800, 800), 255, np.uint8)
        g[400:404, 600:604] = 40          # (16 pixels: a support)
        g[100:102, 100:102] = 40          # (4: a speck of a label)
        self.assertEqual(T.dots(g, 1000.0, 2000.0), [(1040.4, 1999.6)])

    def test_the_dots_near_a_track_and_off_the_archive_are_asked(self):
        import shapely
        g = np.full((800, 800), 255, np.uint8)
        g[400:404, 600:604] = 40          # (local (-40.4, 0.4): on the track)
        g[400:404, 500:504] = 40          # (local (-20.4, 0.4): the archive's support)
        g[700:704, 600:604] = 40          # (local (-40.4, 60.4): 60 m off the track)
        drawn, asked = [], []

        def draw(params):
            drawn.append(params)
            return g

        def ask(params, url):
            asked.append(params)
            return {"features": [support("JDCT (tram) - 512 03")]}
        held = {"windows": {}, "found": {}}
        lines = [shapely.LineString([(-100, 0), (100, 0)])]
        n = T.ask_gaps([(0.0, 0.0)], Frame(), lines, np.array([(-20.4, 0.4)]), held, ask=ask, draw=draw, pause=0)
        self.assertEqual((n, len(drawn), len(asked)), (1, 1, 1))
        self.assertEqual(drawn[0]["bbox"], "-80.00,-80.00,80.00,80.00")
        self.assertEqual(held["windows"], {"0,0": 3})
        self.assertEqual(list(held["found"]), ["40.4,-0.4"])
        self.assertEqual(T.what(held["found"]["40.4,-0.4"]), "numbered")
        self.assertEqual(T.ask_gaps([(0.0, 0.0)], Frame(), lines, np.zeros((0, 2)), held, ask=ask, draw=draw, pause=0), 0)  # (drawn)


class What(unittest.TestCase):
    def rec(self, *feats):
        return {"features": [{"layer": f["layerName"], **f["properties"]} for f in feats]}

    def test_a_pole_by_its_description(self):
        self.assertEqual(T.what(self.rec(support("JDCT (tram) - ÚD 5"), route("zemnící lano"))), "ÚD")
        self.assertEqual(T.what(self.rec(support("JDCT (tram) - NB 221c"))), "NB")
        self.assertEqual(T.what(self.rec(support("JDCT (tram) - 221 07"), support("", owner=""))), "numbered")
        self.assertEqual(T.what(self.rec(support("JDCT (tram) - "))), "unnumbered")
        self.assertEqual(T.what(self.rec(support("", owner="HLAVNÍ MĚSTO PRAHA"))), "traction")   # (another owner's)

        def kind(k):
            s = support("", owner="HLAVNÍ MĚSTO PRAHA")
            s["properties"]["podpernezarizeni_t"] = k
            return s
        self.assertEqual(T.what(self.rec(kind("hák"))), "hook")
        self.assertEqual(T.what(self.rec(kind("nástěnná konzola"))), "hook")
        self.assertEqual(T.what(self.rec(kind("sloup jiný"))), "other")
        self.assertEqual(T.what(self.rec(route("silové vedení"))), "none")

    def test_dpps_cables_at_a_pole(self):
        r = self.rec(support("JDCT (tram) - ÚD 51"), route("silové vedení"), route("zemnící lano"), route("zemnící lano"),
                     route("silové vedení", owner="PREdistribuce, a.s."))
        self.assertEqual(T.cables(r), ["silové vedení", "zemnící lano"])
        self.assertEqual(T.cables(self.rec(support("x"), route("silové vedení", owner="PREdistribuce, a.s."))), [])


if __name__ == "__main__":
    unittest.main()
