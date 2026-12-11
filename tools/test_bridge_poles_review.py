# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/bridge_poles_review.py: a card a window along a bridge's track, the supports the build stands there marked, and
the answers into data/truth.json `tractionPoles` (#1174).

    python -P -E tools/test_bridge_poles_review.py
"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge_poles_review as B  # noqa: E402
import catenary  # noqa: E402


class Frame:
    def to_jtsk(self, x, y):
        return -x - 740000.0, -y - 1040000.0


class Cards(unittest.TestCase):
    # (a track 400 m east on y 10, a bridge from 100 to 260 m on it; the deck 16 m wide)
    lines = [shapely.LineString([(0, 10), (400, 10)])]

    def test_a_card_a_square_of_a_bridges_track(self):
        pieces = B.bridge_pieces(self.lines, [[[100.0, 260.0], [300.0, 320.0]]])   # (the 20 m one is a culvert: none)
        self.assertEqual([p.length for p in pieces], [160.0])
        sup = [(120, 2.3, "rule:placement", "catenary_pole:rule:1", None), (150, 17.7, "dtmpoints:lamp", "catenary_pole:dtmp:9", None),
               (200, 2.5, "dtm-ti-wms", "catenary_pole:ti:1", "043 13"), (600, 2.5, "rule:placement", "far", None)]
        lamps = np.array([(150, 2.3), (130, 17.7)], float)
        decks = catenary.Decks([shapely.box(100, 2, 260, 18)])
        c = B.cards(pieces, sup, lamps, decks, Frame(), names=lambda x, y: "Stop", bridges=lambda x, y: "most Test")
        self.assertEqual([q["x"] for q in c], [70.0, 210.0])           # (the squares 0-140 and 140-280)
        self.assertEqual([q["title"] for q in c], ["most Test: 40 m of track near Stop", "most Test: 120 m of track near Stop"])
        self.assertEqual(c[0]["supports"], [[120, 2.3, "rule:placement"]])
        self.assertEqual(c[1]["supports"], [[150, 17.7, "dtmpoints:lamp"], [200, 2.5, "dtm-ti-wms"]])
        self.assertIn({"x": 200, "y": 2.5, "color": B.SOURCES["dtm-ti-wms"][0], "label": B.SOURCES["dtm-ti-wms"][1] + " 043 13",
                       "src": "dtm-ti-wms", "sid": "catenary_pole:ti:1"}, c[1]["marks"])
        self.assertEqual(sorted((m["x"], m["y"]) for m in c[1]["marks"] if m["color"] == B.LAMP[0]), [(130.0, 17.7), (150.0, 2.3)])
        self.assertEqual({q["label"] for q in c[1]["lines"]}, {"the bridge's track", "the deck's outline (the survey)"})
        self.assertEqual(c[0]["place_options"], {B.POLES: "many"})

    def test_a_card_lies_at_its_bridges_rail(self):
        # (#1174: the rail's height at the track point nearest the card's middle, the edge's samples every 2 m)
        pieces = B.bridge_pieces(self.lines, [[[100.0, 260.0]]], edges=True)
        cards = [{"x": 150.0, "y": 40.0}, {"x": 201.0, "y": 0.0}]
        B.rail_heights(cards, pieces, {"step": 2, "z": [[200000 + 10 * k for k in range(201)]]})
        self.assertEqual([c["z"] for c in cards], [200.75, 201.0])

    def test_a_right_answer_confirms_the_builds_guesses_only(self):
        card = {"id": "bridge@a", "x": 0, "y": 0, "supports": [[1, 2, "rule:placement"], [3, 4, "dtmpoints:lamp"],
                                                              [5, 6, "dtm-ti-wms"], [7, 8, "truth"], [9, 9, "dtmpoints"]]}
        got = B.facts_of(card, {"v": B.RIGHT}, "s")
        self.assertEqual([(q["x"], q["y"]) for q in got["poles"]], [(1, 2), (3, 4)])
        got = B.facts_of(card, {"v": B.POLES, "pts": [[10, 11]], "rm": [[7, 8]]}, "s")
        self.assertEqual(([(q["x"], q["y"]) for q in got["poles"]], got["rm"]), ([(10.0, 11.0)], [(7.0, 8.0)]))
        self.assertEqual(B.facts_of(card, {"v": B.UNSURE}, "s"), "unsure")


class Import(unittest.TestCase):
    def test_the_newest_answer_of_each_card_into_the_truth(self):
        with tempfile.TemporaryDirectory() as root:
            for d in ("data", os.path.join("reports", "review"), os.path.join("reports", "reviews")):
                os.makedirs(os.path.join(root, d))
            old = [{"id": "poles@x", "x": 7.0, "y": 8.0, "source": "old"}, {"id": "poles@y", "x": 500.0, "y": 8.0, "source": "old", "on": "archive"}]
            with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8") as f:
                json.dump({"readers": {"tractionPoles": "r"}, "tractionPoles": {"note": "n", "poles": old, "walls": []}}, f, indent=1)
            cards = [{"id": "bridge@a", "x": 70.0, "y": 70.0, "supports": [[1, 2, "rule:placement"], [5, 6, "dtm-ti-wms"]]},
                     {"id": "bridge@b", "x": 210.0, "y": 70.0, "supports": []},
                     {"id": "bridge@c", "x": 350.0, "y": 70.0, "supports": []}]
            with open(os.path.join(root, B.SET), "w", encoding="utf-8") as f:
                json.dump({"findings": cards}, f)
            items = {"1": {"kind": B.KIND, "id": "bridge@a", "v": B.RIGHT, "t": 2},
                     "2": {"kind": B.KIND, "id": "bridge@a", "v": B.UNSURE, "t": 1},
                     "3": {"kind": B.KIND, "id": "bridge@b", "v": B.POLES, "t": 1, "pts": [[200, 71], [230, 69]], "rm": [[7.0, 8.0]]},
                     "4": {"kind": B.KIND, "id": "bridge@c", "v": B.POLES, "t": 1, "px": 300, "py": 70},   # (one point: held)
                     "5": {"kind": "pole gap", "id": "bridge@c", "v": B.POLES, "t": 5, "pts": [[1, 1]]}}
            # (the newest answer over the city's store and the lines': bridge@a's in the city's)
            for name, keys in (("line17.json", "2345"), ("city.json", "1")):
                with open(os.path.join(root, "reports", "reviews", name), "w", encoding="utf-8") as f:
                    json.dump({"items": {k: items[k] for k in keys}}, f)
            # (a pole placed before on a support known keeps its `on`: the import's dedupe sets it again)
            self.assertEqual(B.do_import(root=root, known_src={"archive": np.array([[500.0, 8.0]])}), 2)
            with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
                sec = json.load(f)["tractionPoles"]
        self.assertEqual([(q["id"], q["x"], q["y"]) for q in sec["poles"]],
                         [("bridge@a", 1, 2), ("bridge@b", 200.0, 71.0), ("bridge@b", 230.0, 69.0), ("poles@y", 500.0, 8.0)])
        self.assertEqual(sec["note"], "n")
        self.assertEqual([q.get("on") for q in sec["poles"]], [None, None, None, "archive"])


if __name__ == "__main__":
    unittest.main()
