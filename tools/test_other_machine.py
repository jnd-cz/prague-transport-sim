# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/other_machine.py: the other machine differs where one does and nowhere else, and the check finds it (#1618).

    python -P -E tools/test_other_machine.py
"""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import other_machine as om  # noqa: E402

TOOLS = os.path.dirname(os.path.abspath(__file__))


def on(what, code):
    """What `code` prints as JSON in a process on the machine `what` ("": this one)."""
    start = f"import sys\nsys.path.insert(0, {TOOLS!r})\nimport other_machine as om\n" + (f"om.become({what!r})\n" if what else "")
    r = subprocess.run([sys.executable, "-P", "-E", "-c", start + "import json, math\nimport numpy as np\nimport shapely\n" + textwrap.dedent(code)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


class Machine(unittest.TestCase):
    TREE = """
        from scipy.spatial import cKDTree
        P = np.random.default_rng(0).integers(0, 12, (900, 2)).astype(float)
        q = shapely.points(np.random.default_rng(1).uniform(0, 12, (60, 2)))
        t, k = shapely.STRtree(shapely.points(P)), cKDTree(P)
        hits = t.query(q, predicate="dwithin", distance=1.5)
        near, d = t.query_nearest(q, return_distance=True, all_matches=False)
        kd, ki = k.query(shapely.get_coordinates(q), k=2)
        print(json.dumps({"hits": sorted(map(tuple, hits.T.tolist())), "order": hits[1].tolist(), "one": sorted(t.query(q[0].buffer(1)).tolist()),
                          "d": d.tolist(), "true": bool(np.allclose(shapely.distance(q[near[0]], t.geometries[near[1]]), d)),
                          "scalar": float(shapely.distance(q[3], t.geometries[t.nearest(q[3])])), "at": P[near[1]].tolist(), "near": near[1].tolist(),
                          "kd": kd.tolist(), "ktrue": bool(np.allclose(np.hypot(*(P[ki[:, 1]] - shapely.get_coordinates(q)).T), kd[:, 1])),
                          "ball": sorted(k.query_ball_point([5, 5], 1.2)), "pairs": sorted(map(list, k.query_pairs(0.5)))[:40],
                          "sin": math.sin(0.3)}))
    """

    def test_a_tree_answers_the_same_in_another_order(self):
        own, other = on("", self.TREE), on("tree:1", self.TREE)
        self.assertTrue(own.pop("true") and other.pop("true") and own.pop("ktrue") and other.pop("ktrue"))
        self.assertNotEqual(own.pop("order"), other.pop("order"))
        self.assertNotEqual(own.pop("near"), other.pop("near"))
        self.assertEqual(own, other)     # (the hits, the distances, the places of the nearest; the maths library stays)

    def test_the_maths_library_is_off_by_the_last_bit_at_most(self):
        code = """
            v = np.random.default_rng(2).uniform(0.1, 3, 400)
            print(json.dumps([[float(x) for x in f(v)] for f in (np.sin, np.exp, lambda v: np.hypot(v, 1.0))] + [[math.atan2(x, 2.0) for x in v], [math.cos(0.0)]]))
        """
        own, other, again = on("", code), on("libm:1", code), on("libm:1", code)
        self.assertEqual(other, again)
        self.assertEqual(own[-1], other[-1])
        for a, b in zip(own[:-1], other[:-1]):
            off = [abs(x - y) / x for x, y in zip(a, b)]
            self.assertGreater(sum(v > 0 for v in off), 100)
            self.assertLess(max(off), 3e-16)

    def test_an_index_sent_to_a_worker_answers_as_before(self):
        r = on("tree:1", """
            import pickle
            from scipy.spatial import cKDTree
            P = np.random.default_rng(0).uniform(0, 12, (300, 2))
            t, k = shapely.STRtree(shapely.points(P)), cKDTree(P)
            t2, k2 = pickle.loads(pickle.dumps((t, k)))
            box = shapely.box(2, 2, 6, 6)
            print(json.dumps([t2.query(box).tolist() == t.query(box).tolist(), k2.query(P[:50], 3)[1].tolist() == k.query(P[:50], 3)[1].tolist(),
                              len(t.query(box))]))""")
        self.assertEqual(r[:2], [True, True])
        self.assertGreater(r[2], 5)

    def test_a_whole_number_and_a_length_along_an_axis_stay(self):
        # (every maths library gives hypot(14, 0) as 14; moved, it dropped a point at a rule's reach that no machine drops)
        r = on("libm:1", """
            x = np.arange(1.0, 200.0)
            print(json.dumps([np.hypot(x, 0).tolist() == x.tolist(), all(float(np.hypot(v, 0.0)) == v for v in x.tolist()),
                              np.hypot(0, x / 7).tolist() == (x / 7).tolist(), float(np.hypot(0.0, 0.3)) == 0.3,
                              np.hypot(x, x / 7).tolist() == np.hypot.reduce([x, x / 7]).tolist()]))""")
        # (a length along one axis is exact too; any other is off by the last bit here and there)
        self.assertEqual(r, [True, True, True, True, False])

    def test_a_sort_with_no_kind_leaves_equal_keys_another_way(self):
        code = """
            v = np.random.default_rng(3).integers(0, 9, 200)
            print(json.dumps([v[np.argsort(v)].tolist(), np.argsort(v, kind="stable").tolist(), np.argsort(v).tolist()]))
        """
        own, other = on("", code), on("sort:1", code)
        self.assertEqual(own[:2], other[:2])
        self.assertNotEqual(own[2], other[2])

    def test_the_surveys_surface_midway_between_four_corners_is_the_same(self):
        """zps_ground.surface_at takes three corners: of a square's four, as far from its middle, the first three."""
        code = """
            import zps_ground
            ring = np.array([[0, 0, 200.0], [8, 0, 200.4], [8, 8, 201.0], [0, 8, 200.2]])
            print(json.dumps(zps_ground.surface_at(ring, 4, 4)))
        """
        for seed in (1, 2, 3):
            self.assertAlmostEqual(on(f"sort:{seed}", code), 200.4666667)

    def test_what_differs_is_said_in_words(self):
        with tempfile.TemporaryDirectory() as d:
            p, q = (os.path.join(d, n) for n in ("a.json", "b.json"))
            for path, v in ((p, {"z": [1.0, 2.0], "id": "x"}), (q, {"z": [1.0, 2.5], "id": "y"})):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(v, f)
            self.assertEqual(om.differs(p, p), "")
            self.assertIn("1 numbers (the most by 0.5) and 1 others", om.differs(p, q))
            self.assertEqual(om.differs(p, os.path.join(d, "none")), "written on one side alone")


class Run(unittest.TestCase):
    """The whole way round in a small checkout: a step that takes the first of equally near points, and one that sorts."""
    STEP = """
        import json, os, sys
        import multiprocessing as mp
        import shapely
        from pathlib import Path
        ROOT = str(Path(__file__).resolve().parents[1])    # (as many tools have it: a linked tools/ led to the checkout)

        def first(tree):
            hits = tree.query(shapely.Point(1, 0)).tolist()
            return (sorted(hits) if "--sorted" in sys.argv else hits)[0]

        if __name__ == "__main__":
            with mp.get_context("spawn").Pool(1) as pool:    # (a step's own workers are on the other machine too)
                v = pool.map(first, [shapely.STRtree([shapely.Point(i % 3, 0) for i in range(60)])])
            tmp = os.path.join(ROOT, "data", "x.tmp")
            with open(tmp, "w") as f:
                json.dump({"first": v}, f)
            os.replace(tmp, os.path.join(ROOT, "data", "x.json"))
    """

    def test_a_step_that_goes_by_the_trees_order_is_found_and_the_checkouts_data_stays(self):
        with tempfile.TemporaryDirectory() as d:
            root = os.path.join(d, "checkout")
            for n in ("tools", "data"):
                os.makedirs(os.path.join(root, n))
            with open(os.path.join(root, "tools", "step.py"), "w", encoding="utf-8") as f:
                f.write(textwrap.dedent(self.STEP))
            with open(os.path.join(root, "data", "x.json"), "w", encoding="utf-8") as f:
                f.write("as published")
            exe, got = om.python(os.path.join(d, "python")), {}
            for name, steps, what in (("own", "step.py", ""), ("other", "step.py", "tree:1"), ("own-s", "step.py --sorted", ""),
                                      ("other-s", "step.py --sorted", "tree:1")):
                self.assertEqual(om.run(exe, os.path.join(d, name), [steps], what, os.path.join(d, name + "-cache"), root), ["x.json"])
                got[name] = os.path.join(d, name, "data", "x.json")
            self.assertIn("/first/0", om.differs(got["own"], got["other"]))
            self.assertEqual(om.differs(got["own-s"], got["other-s"]), "")
            with open(os.path.join(root, "data", "x.json"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "as published")


if __name__ == "__main__":
    unittest.main()
