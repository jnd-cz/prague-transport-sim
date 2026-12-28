# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/bus_words.py: the lanes joined from OSM's ways, the strips' frame, the words gathered and the verdicts.

Usage: python -P -E tools/test_bus_words.py
"""
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bus_words as B  # noqa: E402


def street():
    """Three ways in a row along x (1 and 2 drawn eastwards, 3 westwards), and a side street north off their second node."""
    return {1: ([10, 11], [[0, 0], [100, 0]]), 2: ([11, 12], [[100, 0], [200, 0]]), 3: ([13, 12], [[300, 0], [200, 0]]),
            4: ([11, 14], [[100, 0], [100, 80]])}


class Photo:
    """A photo whose red is x and green is y, in m."""

    def at(self, X, Y):
        return np.stack([X, Y, np.zeros_like(X)], axis=-1).astype(np.float32)


class Lanes(unittest.TestCase):
    def test_a_lane_runs_on_across_ways_whichever_way_they_are_drawn(self):
        pieces = B.directed(street(), {1: [1], 2: [1], 3: [-1], 4: [1]})
        runs = B.chained(pieces)
        self.assertEqual(runs[0], [(1, 1), (2, 1), (3, -1)])
        self.assertEqual(runs[1], [(4, 1)])     # (the side street turns off: a lane of its own)
        line = B.joined(pieces, runs[0])
        self.assertEqual(line.tolist(), [[0, 0], [100, 0], [200, 0], [300, 0]])

    def test_the_two_directions_are_two_lanes(self):
        runs = B.chained(B.directed(street(), {1: [1, -1], 2: [1, -1]}))
        self.assertEqual(sorted(runs), [[(1, 1), (2, 1)], [(2, -1), (1, -1)]])

    def test_a_way_is_never_its_own_way_back(self):
        runs = B.chained(B.directed({1: ([10, 11], [[0, 0], [100, 0]])}, {1: [1, -1]}))
        self.assertEqual(sorted(runs), [[(1, -1)], [(1, 1)]])

    def test_a_ring_is_one_lane_and_ends(self):
        arc = lambda k: [[50 * np.cos(t), 50 * np.sin(t)] for t in np.linspace(k * np.pi / 2, (k + 1) * np.pi / 2, 12)]   # noqa: E731
        ring = {w: ([w, w % 4 + 1], arc(w - 1)) for w in (1, 2, 3, 4)}     # a roundabout of four ways
        runs = B.chained(B.directed(ring, {w: [1] for w in ring}))
        self.assertEqual(len(runs), 1)
        self.assertEqual(sorted(runs[0]), [(1, 1), (2, 1), (3, 1), (4, 1)])

    def test_where_a_point_lies_by_a_line(self):
        s, x, ok = B.along([[0, 0], [100, 0], [100, 100]], [[30, -4], [30, 4], [104, 50], [-5, 0], [50, 40]])
        self.assertEqual(np.round(s).tolist()[:3], [30, 30, 150])
        self.assertEqual(np.round(x).tolist()[:3], [4, -4, 4])      # (south of a line driven east is its right)
        self.assertEqual(ok.tolist(), [True, True, True, False, False])

    def test_the_pictures_along_a_lane_and_the_way_they_were_read(self):
        lane = [[0, 0], [300, 0]]
        pics = [{"n": 1, "line": [[x, 3] for x in range(40, 91, 2)]},          # along it, 3 m to its left
                {"n": 2, "line": [[x, -2] for x in range(200, 149, -2)]},      # read against it
                {"n": 3, "line": [[120, y] for y in range(-20, 21, 2)]},       # the street across
                {"n": 4, "line": [[x, 40] for x in range(0, 51, 2)]}]          # another street beside
        got = B.shown(lane, pics)
        self.assertEqual([(p["n"], p["from"], p["to"], p["way"]) for p in got], [(1, 40, 90, 1), (2, 150, 200, -1)])
        self.assertEqual(got[0]["x"], -3)

    def test_lanes_on_the_read_streets_only_and_followed_past_them(self):
        ways = {w: (n, np.asarray(p, float)) for w, (n, p) in street().items()}
        tags = {1: {"name": "Dlouhá", "bus:lanes": "no|designated"}, 2: {"name": "Dlouhá"}, 3: {"name": "Dlouhá"}, 4: {"name": "Krátká"}}
        pics = [{"n": 7, "line": [[x, 0] for x in range(20, 71, 2)]}]
        got = B.lanes_of(ways, {1: [1], 2: [1], 3: [-1], 4: [1]}, tags, pics)
        self.assertEqual([(r["n"], r["id"], r["name"], r["length"]) for r in got], [(1, "w1+", "Dlouhá", 300)])
        self.assertEqual(got[0]["read"], 50)
        self.assertEqual(got[0]["tags"], ["bus:lanes=no|designated"])
        self.assertEqual(got[0]["pictures"][0]["n"], 7)

    def test_a_bus_road_is_not_a_tagged_lanes_next_way(self):
        ways = {w: (n, np.asarray(p, float)) for w, (n, p) in street().items()}
        tags = {1: {"highway": "primary"}, 2: {"highway": "busway"}, 3: {"highway": "busway"}, 4: {"highway": "primary"}}
        pics = [{"n": 7, "line": [[x, 0] for x in range(0, 301, 2)]}]
        got = B.lanes_of(ways, {1: [1], 2: [1], 3: [-1]}, tags, pics)
        self.assertEqual([(r["kind"], r["ways"]) for r in got], [("lane", [[1, 1]]), ("busway", [[2, 1], [3, -1]])])


class Strips(unittest.TestCase):
    def test_the_strips_cover_the_lane_and_its_lead(self):
        for total in (10.0, 60.0, 61.0, 437.0):
            w = B.windows(total)
            self.assertEqual(w[0][0], -B.LEAD - B.MARGIN)
            self.assertGreaterEqual(w[-1][1] - B.MARGIN, total + B.LEAD)
            self.assertTrue(all(abs((b - a) - (B.CORE + 2 * B.MARGIN)) < 1e-9 for a, b in w))
            self.assertTrue(all(abs(w[i][1] - w[i + 1][0] - 2 * B.MARGIN) < 1e-9 for i in range(len(w) - 1)))

    def test_a_strip_is_driven_up_the_picture_with_the_right_at_the_right(self):
        line = [[0.0, float(y)] for y in range(0, 201, 2)]     # a lane driven north
        img = B.cut(Photo(), line, 50, 120)
        self.assertEqual(img.shape, (70 * B.SCALE, 2 * B.HALF * B.SCALE, 3))
        self.assertAlmostEqual(float(img[0, 0, 1]), 120, delta=1)          # the top row is the far end
        self.assertAlmostEqual(float(img[-1, 0, 1]), 50, delta=1)
        self.assertLess(float(Photo().at(*B.S.frame(line, np.array([60.0]), np.array([-5.0])))[0, 0]), 0)   # left is west
        x, y, *_ = B.place({"line": line}, 60, 5, frame=Flat())
        self.assertEqual((round(x), round(y)), (5, 60))
        rows = {"w1+": [{"flight": "april", "m": 60.0, "to": None, "x": 5.0, "up": True, "what": "BUS", "state": "clear", "note": ""},
                        {"flight": "april", "m": 10.0, "to": 30.0, "x": None, "up": False, "what": "hidden", "state": "", "note": "shade"}]}
        got = B.places([{"n": 3, "id": "w1+", "name": "Dlouhá", "line": line}], rows, frame=Flat())
        self.assertEqual([t[:10] for t in got], [(3, "Dlouhá", "april", 60.0, 5.0, 1, "BUS", "clear", 5.0, 60.0)])

    def test_the_shade_is_lifted_and_the_lit_road_is_not(self):
        img = np.full((200, 200, 3), 30, np.uint8)
        img[:, 100:] = 140
        img[80:120, 20:60] = 45        # paint in the shade: half as bright again as the asphalt
        got = B.lifted(img)
        self.assertGreater(int(got[10, 10, 0]), 90)
        self.assertEqual(int(got[10, 190, 0]), 140)
        self.assertGreater(int(got[100, 40, 0]) - int(got[100, 70, 0]), 25)

    def test_a_refusal_ends_the_run(self):
        with self.assertRaises(B.Refused):
            B.careful("lane_marks: tile 3,4: HTTP Error 403: Forbidden")
        B.careful("lane_marks: tile 3,4: HTTP Error 500: Internal Server Error")


class Flat:
    def ll(self, x, y):
        return np.asarray(y) / 1e5, np.asarray(x) / 1e5


def lane(total=300.0, pictures=None):
    return {"n": 1, "id": "w1+", "name": "Dlouhá", "kind": "lane", "ways": [[1, 1]], "length": total, "line": [[0, 0], [total, 0]],
            "pictures": pictures if pictures is not None else [{"n": 5, "from": 0, "to": 50, "way": 1, "x": 0}, {"n": 6, "from": 50, "to": 100, "way": 1, "x": 0},
                                                              {"n": 7, "from": 100, "to": 150, "way": -1, "x": 0}]}


def row(flight, m, what="BUS", up=True, to=None, note=""):
    return {"flight": flight, "m": m, "to": to, "x": 2.0, "up": up, "what": what, "state": "clear", "note": note}


class Words(unittest.TestCase):
    def test_a_word_outside_a_picture_is_no_fault_of_its_reader(self):
        j = B.judged(lane(), [row("april", 20), row("april", 160), row("august", 21), row("august", 240)])
        self.assertEqual((len(j["at"]["april"]), len(j["at"]["august"])), (2, 2))
        self.assertEqual(j["every"], [20, 160, 240])      # (August's word at 21 m is April's at 20)
        self.assertEqual(j["gaps"], [140, 80])
        self.assertEqual(j["held"], [5])
        self.assertEqual(j["verdict"], "words on both flights; 2 of 3 read pictures show none")

    def test_a_word_just_past_a_pictures_end_was_in_its_readers_view(self):
        j = B.judged(lane(), [row("april", 53), {**row("april", 120), "state": "worn"}])
        self.assertEqual((j["held"], j["faint"]), ([5, 6, 7], [7]))
        self.assertTrue(j["verdict"].startswith("words in April only"))

    def test_a_picture_of_the_carriageway_beside_is_not_the_lanes(self):
        pics = [{"n": 5, "from": 0, "to": 50, "way": 1, "x": 0.3}, {"n": 9, "from": 0, "to": 50, "way": -1, "x": -9.0},
                {"n": 10, "from": 50, "to": 100, "way": -1, "x": 8.5}]
        j = B.judged(lane(pictures=pics), [row("april", 20)])
        self.assertEqual((j["pictures"], j["held"], j["beside"], j["seen"]), (1, [5], 2, [9]))
        self.assertEqual(j["verdict"], "words in April only; 0 of 1 read pictures show none")

    def test_a_lane_painted_after_the_flight_that_was_read(self):
        j = B.judged(lane(), [row("august", 20), row("august", 70)])
        self.assertEqual(j["verdict"], "words in August only; 3 of 3 read pictures show none")

    def test_the_oncoming_lanes_word_and_a_taxi_alone_do_not_count(self):
        j = B.judged(lane(), [row("april", 20, up=False), row("april", 60, what="TAXI"), row("august", 90, what="BUS TAXI")])
        self.assertEqual((j["at"]["april"], j["at"]["august"]), ([], [90]))

    def test_a_word_in_the_lane_beside_or_past_the_tags_end_is_not_the_lanes(self):
        j = B.judged(lane(), [{**row("april", 20), "state": "beside"}, row("april", 320), row("april", 305), row("august", -6)])
        self.assertEqual((j["at"]["april"], j["at"]["august"]), ([305], [-6]))

    def test_no_word_and_a_lane_that_cannot_be_seen(self):
        self.assertEqual(B.judged(lane(), [row("april", 0, "hidden", to=40)])["verdict"], "no word on either flight")
        hid = [row(f, 0, "hidden", to=200) for f in ("april", "august")] + [row("august", 150, "hidden", to=260)]
        j = B.judged(lane(), hid + [row("", None, "note", note="a wide solid line")])
        self.assertEqual(j["hidden"], {"april": 200, "august": 260})
        self.assertEqual(j["verdict"], "cannot be seen")
        self.assertEqual(j["notes"], ["a wide solid line"])

    def test_the_pictures_own_readings_beside(self):
        read = {5: {"rows": [[12, [["drive", 1, 0, 3, "paint", "asphalt"]], 0]], "marks": []},                          # missed
                6: {"rows": [[12, [["bus", 1, 0, 3, "paint", "asphalt"]], 0]], "marks": []},                            # a bus strip
                7: {"rows": [[12, [["drive", -1, 0, 3, "paint", "asphalt"]], 0]], "marks": [[["word", "BUS", 10, 13, 1, 3, -1, 1], 1]]}}   # the word, read against
        j = B.judged(lane(), [row("april", 20), row("april", 70), row("april", 120)], read)
        self.assertEqual((j["held"], j["missed"], j["known"]), ([5, 6, 7], [5], 3))
        self.assertTrue(j["verdict"].endswith("in view and not read at 1 of 3"))
        self.assertEqual(B.read_bus(read[7], {"way": 1}), (False, False))    # (a word for the oncoming lane is not this lane's)

    def test_the_readers_strips_become_one_row_a_word(self):
        index = [{"file": "001-01.jpg", "lane": 1, "from": -20, "to": 50}, {"file": "001-02.jpg", "lane": 1, "from": 40, "to": 110}]
        reads = {"A": [{"file": "001-01.jpg", "words": [{"flight": "april", "m": 44, "x": 2, "up": 1, "what": "BUS", "state": "clear"}],
                        "hidden": [{"flight": "august", "from": -20, "to": 10, "by": "trees"}]},
                       {"file": "001-02.lift.jpg", "words": [{"flight": "april", "m": 46, "x": 2.4, "up": 1, "what": "bus", "state": "worn"},
                                                             {"flight": "august", "m": 46, "x": 2.4, "up": 1, "what": "BUS"}]}],
                 "B": [{"file": "001-01", "words": [{"flight": "april", "m": 43, "x": 1.8, "up": 1, "what": "BUS"},
                                                    {"flight": "april", "m": 43, "x": -3, "up": 0, "what": "BUS"}]}]}
        rows = B.gathered(reads, [lane()], index)
        self.assertEqual([r["note"] for r in rows if r["what"] == "read"], ["all strips by A"])     # (B read one of the two)
        got = [(r["flight"], r["m"], r["up"], r["what"], r["state"], r["note"]) for r in rows if r["what"] not in ("hidden", "read")]
        self.assertEqual(got, [("april", 43, 0, "BUS", "clear", "read by B"), ("april", 44, 1, "BUS", "worn", "read by A+B"),
                               ("august", 46, 1, "BUS", "clear", "read by A")])
        self.assertEqual([(r["m"], r["to"]) for r in rows if r["what"] == "hidden"], [(-20, 10)])
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "words.tsv")
            B.written(rows, p)
            back = B.words(p)
            self.assertEqual(len(back["w1+"]), 5)
            lines, n = B.table([lane()], back)
            self.assertIn("| 1 | Dlouhá (1) | 300 | 1 | 1 |", lines[2])
            self.assertEqual((n["lanes"], n["words on both flights"], n["read pictures along the lanes"], n["of them with an April word in view"]), (1, 1, 3, 1))
            self.assertEqual(B.table([{**lane(), "kind": "busway"}], back, kind="lane")[1]["lanes"], 0)
        with self.assertRaises(SystemExit):
            B.gathered({"A": [{"file": "001-01.jpg", "words": [{"flight": "april", "m": 90, "x": 0, "what": "BUS"}]}]}, [lane()], index)

    def test_the_committed_words_are_well_formed(self):
        if not os.path.exists(B.WORDS):
            self.skipTest("no words file")
        for rows in B.words().values():
            for r in rows:
                self.assertIn(r["what"].split()[0], ("BUS", "TAXI", "POZOR", "hidden", "note", "read"), r)
                self.assertTrue("POZOR" not in r["what"] or r["state"] == "beside" or not r["up"], r)   # (it warns the others)
                self.assertTrue("BUS" not in r["what"] or r["state"] in ("clear", "worn", "part", "beside"), r)
                self.assertTrue(r["what"] == "note" or r["m"] is not None, r)
                self.assertTrue(r["what"] != "hidden" or r["to"] is not None and r["to"] > r["m"], r)


if __name__ == "__main__":
    unittest.main()
