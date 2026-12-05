# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/city_landmarks.py: the landmark rule, the surface's structures, the review's cards and their import (#715).
No data needed: small made-up buildings, blocks and answers."""
import json
import os
import re
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_landmarks as C  # noqa: E402


def blds(rows):
    """Buildings from (id, x0, y0, z0, x1, y1, z1) rows."""
    a = np.asarray(rows, float)
    return {"id": a[:, 0].astype(np.int64), "lo": a[:, 1:4], "hi": a[:, 4:7],
            "tris": {int(r[0]): np.zeros((2, 3, 3)) for r in rows}}


class Rule(unittest.TestCase):
    def test_the_constants_are_the_pages(self):
        src = os.path.join(C.ROOT, "src")
        with open(os.path.join(src, "landmarks.js"), encoding="utf-8") as f:
            js = f.read()
        m = re.search(r"LANDMARK_TALL = (\d+), LANDMARK_HIGH = (\d+), LANDMARK_RISE = (\d+)", js)
        self.assertEqual(tuple(float(v) for v in m.groups()), (C.TALL, C.HIGH, C.RISE))
        stretch = float(re.search(r"LANDMARK_STRETCH = (\d+)", js).group(1))
        with open(os.path.join(src, "weather.js"), encoding="utf-8") as f:
            fog = float(re.search(r"dry: \{[^}]*fog: \[\d+, (\d+)\]", f.read()).group(1))
        self.assertEqual(C.SEEN, fog * stretch)

    def test_tall_or_high_on_high_ground(self):
        b = blds([(1, 0, 0, 200, 10, 10, 245),    # 45 m: tall
                  (2, 0, 0, 290, 10, 10, 325),    # 35 m standing 90 m over the ground: high
                  (3, 0, 0, 250, 10, 10, 285),    # 35 m, 50 m over it: no
                  (4, 0, 0, 300, 10, 10, 320)])   # 20 m: no
        self.assertEqual(C.picked(b, 200.0).tolist(), [True, True, False, False])


class Parts(unittest.TestCase):
    def test_touching_boxes_are_one_building(self):
        b = blds([(30, 0, 0, 0, 10, 10, 40), (10, 12, 0, 0, 20, 10, 40), (20, 100, 0, 0, 110, 10, 40)])
        self.assertEqual(sorted(C.parts(b, [0, 1, 2])), [[1, 0], [2]])   # (each group by its features' IDs)


class Structures(unittest.TestCase):
    def test_joined_blocks_and_their_highest(self):
        top = np.full((10, 10), 5.0, np.float32)
        top[2:4, 2:5] = 45.0
        top[3, 4] = 90.0
        top[8, 8] = 41.0
        top[0, 9] = np.nan
        st = C.structures(top, (1000.0, 2000.0))
        self.assertEqual(len(st), 2)
        big = max(st, key=lambda s: s["top"])
        self.assertEqual((big["top"], big["area"], big["box"]), (90.0, 6 * 64.0, (2, 4, 2, 5)))
        self.assertEqual((big["e"], big["n"]), (1000.0 + 4.5 * 8, 2000.0 - 3.5 * 8))


def measured():
    """A measure() of two buildings the rule picks and three structures."""
    b = blds([(7, 0, 0, 200, 20, 20, 260),      # 60 m, the surface sees 12: a card
              (8, 21, 0, 200, 40, 20, 255),     # its other part: on the same card
              (9, 500, 0, 200, 520, 20, 245)])  # 45 m, the surface 38: no card
    st = [{"e": -1.0, "n": -2.0, "x": 900.0, "y": 0.0, "top": 95.0, "area": 128.0, "track": 100.0, "model": False},
          {"e": -3.0, "n": -4.0, "x": 1900.0, "y": 0.0, "top": 50.0, "area": 800.0, "track": 100.0, "model": False},
          {"e": -5.0, "n": -6.0, "x": 2900.0, "y": 0.0, "top": 50.0, "area": 128.0, "track": 100.0, "model": False},
          {"e": -7.0, "n": -8.0, "x": 3900.0, "y": 0.0, "top": 99.0, "area": 900.0, "track": 100.0, "model": True},
          {"e": -9.0, "n": -9.0, "x": 9900.0, "y": 0.0, "top": 99.0, "area": 900.0, "track": 9000.0, "model": False}]
    return {"b": b, "seen": np.array([True, True, True]), "surface": np.array([12.0, 10.0, 38.0]), "structures": st}


class Cards(unittest.TestCase):
    def test_the_cards(self):
        got = {c["id"]: c for c in C.cards(measured())}
        self.assertEqual(sorted(got), ["b3d:7", "dsm@-1,-2", "dsm@-3,-4"])
        self.assertEqual(got["b3d:7"]["members"], ["b3d:7", "b3d:8"])
        self.assertEqual((got["b3d:7"]["height"], got["b3d:7"]["surface"]), (60.0, 12.0))
        self.assertTrue(all(c["options"][-1] == C.UNSURE for c in got.values()))

    def test_a_settled_place_has_no_card(self):
        truth = {"landmarks": {"buildings": [{"id": "b3d:5", "members": ["b3d:5", "b3d:8"]}],
                               "structures": [{"id": "dsm@-1,-2"}]}}
        self.assertEqual([c["id"] for c in C.cards(measured(), truth)], ["dsm@-3,-4"])


class Import(unittest.TestCase):
    def test_answers_into_truth(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "data"))
            os.makedirs(os.path.join(root, "reports", "reviews"))
            os.makedirs(os.path.join(root, "reports", "review"))
            found = C.cards(measured())
            C.write_set(found, root)
            truth = {"note": "n", "readers": {"x": "y"}, "places": {"a": 1}}
            with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8") as f:
                json.dump(truth, f, ensure_ascii=False, indent=1)
            t = 1796400000000
            items = [{"kind": C.KIND_LOW, "id": "b3d:7", "v": "gone or lower since 2020: no landmark", "t": t},
                     {"kind": C.KIND_NEW, "id": "dsm@-1,-2", "v": "a tower, a mast or a chimney: a landmark", "t": t,
                      "note": " Komín  spalovny "},
                     {"kind": C.KIND_NEW, "id": "dsm@-1,-2", "v": C.UNSURE, "t": t - 1},     # (older: the newest wins)
                     {"kind": C.KIND_NEW, "id": "dsm@-3,-4", "v": C.UNSURE, "t": t}]
            with open(os.path.join(root, "reports", "reviews", "line17.json"), "w", encoding="utf-8") as f:
                json.dump({"items": {str(i): r for i, r in enumerate(items)}}, f)
            out = []
            sec = C.import_answers(root, log=out.append)
            with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
                after = json.load(f)
            self.assertEqual(after["landmarks"], sec)
            self.assertEqual(after["places"], {"a": 1})
            self.assertEqual(after["readers"], {"x": "y", "landmarks": C.READER})
            (b,), (s,) = sec["buildings"], sec["structures"]
            self.assertEqual((b["id"], b["members"], b["landmark"]), ("b3d:7", ["b3d:7", "b3d:8"], False))
            self.assertEqual((s["what"], s["landmark"], s["name"]), ("tower", True, "Komín spalovny"))
            self.assertIn("(#715): a tower, a mast or a chimney: a landmark; note: Komín spalovny", s["source"])
            self.assertIn("held: 1 unsure", out[-1])
            self.assertEqual([c["id"] for c in C.cards(measured(), after)], ["dsm@-3,-4"])


if __name__ == "__main__":
    unittest.main()
