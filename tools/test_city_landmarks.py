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


class File(unittest.TestCase):
    def test_a_landmark_kept_at_its_quantum_its_corners_once(self):
        t = np.array([[[100.0, 200.0, 250.0], [110.0, 200.0, 250.0], [110.0, 210.0, 290.02]],
                      [[100.0, 200.0, 250.0], [110.0, 210.0, 290.02], [100.0, 210.0, 250.0]],
                      [[100.0, 200.0, 250.0], [100.01, 200.0, 250.0], [100.0, 210.0, 250.0]]])   # (folds to a line)
        o, u, tri = C.encode(t)
        self.assertEqual(o.tolist(), [100.0, 200.0, 250.0])
        self.assertEqual((len(u), len(tri), u.dtype.str, tri.dtype.str), (4, 2, "<i2", "<u2"))
        back = u[tri] * C.Q + o
        self.assertTrue(np.allclose(back, t[:2], atol=C.Q / 2))
        with self.assertRaises(ValueError):
            C.encode(np.array([[[0, 0, 0], [2000, 0, 0], [0, 1, 0]]], float))   # (past int16 at 5 cm)

    def blocks(self):
        zs = np.full((2, 3), np.nan, np.float32)
        tmin, tmean = np.full_like(zs, 200.0), np.full_like(zs, 201.0)
        zs[0, 1], zs[1, 1] = 280.0, 250.0
        return {"zs": zs, "tmin": tmin, "tmean": tmean, "corner": (1000.0, 2000.0)}

    def test_a_structure_is_a_column_per_block_faces_out(self):
        from geo import Frame
        t = C.columns([(0, 1), (1, 1), (1, 2)], self.blocks(), Frame())   # (the last has no surface: none)
        self.assertEqual(t.shape, (2 * 10, 3, 3))
        x0, y0 = Frame().from_jtsk(1008.0, 1992.0)
        top = t[:2]
        self.assertTrue(np.allclose(top[:, :, 2], 280.0))
        self.assertAlmostEqual(float(top[:, :, 0].min()), float(x0))
        self.assertAlmostEqual(float(top[:, :, 1].min()), float(y0))
        mid = t.mean(axis=1)
        nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        for k in range(2):   # (each face's normal away from its column's middle)
            c = t[10 * k:10 * k + 10].reshape(-1, 3).mean(axis=0)
            self.assertTrue(np.all(np.einsum("ij,ij->i", nrm[10 * k:10 * k + 10], mid[10 * k:10 * k + 10] - c) > 0))

    def test_a_tower_is_a_slender_column_at_its_block(self):
        from geo import Frame
        t = C.columns([(0, 1)], self.blocks(), Frame(), C.TOWER)
        self.assertEqual(t.shape, (10, 3, 3))
        xs, ys = t[:, :, 0], t[:, :, 1]
        self.assertAlmostEqual(float(xs.max() - xs.min()), C.TOWER)
        self.assertAlmostEqual(float(ys.max() - ys.min()), C.TOWER)
        x0, y0 = Frame().from_jtsk(1012.0, 1996.0)   # (the block's middle)
        self.assertAlmostEqual(float(xs.mean()), float(x0), places=6)
        self.assertAlmostEqual(float(ys.mean()), float(y0), places=6)

    def test_a_chimney_by_its_shape(self):
        mk = lambda w, h: (np.array([0.0, 0.0, 200.0]), np.array([w, w, 200.0 + h]))  # noqa: E731
        self.assertTrue(C.chimney(*mk(6.8, 120.5)))       # (Michle's, gone by 2026)
        self.assertFalse(C.chimney(*mk(2.5, 74.0)))       # (a mast)
        self.assertFalse(C.chimney(*mk(19.9, 49.8)))      # (a building)
        self.assertFalse(C.chimney(*mk(8.0, 30.0)))       # (not four times as high as wide)

    def test_the_silhouette_is_the_terrains_mean_a_cell(self):
        from geo import Frame
        b = self.blocks()
        b["tmean"] = np.arange(24 * 36, dtype=np.float32).reshape(24, 36) / 10 + 200
        b["tmean"][:12, :12] = np.nan
        head, z = C.silhouette(b, Frame())
        self.assertEqual((head["w"], head["h"], head["step"]), (3, 2, 96))
        self.assertEqual(int(z[0, 0]), C.SIL_NONE)
        want = float(np.mean(b["tmean"][12:, 24:]))
        self.assertAlmostEqual(head["z0"] + int(z[1, 2]) * C.SIL_UNIT, want, delta=C.SIL_UNIT)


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
