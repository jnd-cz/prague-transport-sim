# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests of tools/streets_diff.py (#449): python -P -E tools/test_streets_diff.py"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import streets_diff as D  # noqa: E402

# a street of two edges over a track at its middle node, and a zebra on its second edge
OLD = {"build": "a", "graph": "g", "nodes": {"id": [1, 0, 2], "xy": [0, 0, 5000, 0, 9000, 0]},
       "edges": {"way": [7, 7], "a": [0, 1], "b": [1, 2], "xy": [[0, 0, 5000, 0], [5000, 0, 4000, 0]]}, "junctions": [[0], [2]],
       "approaches": [{"edge": 1, "dir": 1, "junction": 1, "stop": 100, "src": "edge", "kind": "none", "lanes": 1}],
       "crossings": [{"kind": "level", "control": "unknown", "id": 0, "xy": [5000, 0], "track": [3, 40000], "road": 1},
                     {"kind": "road", "control": "zebra", "id": 5, "xy": [7000, 0], "road": [1, 2000], "foot": 4}]}
# the same street over the track's tunnel: one edge, the numbers after it moved up
NEW = {**OLD, "build": "b", "nodes": {"id": [1, 2], "xy": [0, 0, 9000, 0]},
       "edges": {"way": [7], "a": [0], "b": [1], "xy": [[0, 0, 9000, 0]]},
       "junctions": [[0], [1]], "approaches": [{**OLD["approaches"][0], "edge": 0, "stop": 5100}],
       "crossings": [{**OLD["crossings"][1], "road": [0, 7000], "foot": 3}],
       "over": [{"way": 7, "on": "road", "track": [3, 40000], "xy": [5000, 0], "by": "ground"}]}


class StreetsDiff(unittest.TestCase):
    def test_new_numbers_are_no_change(self):
        d = D.diff(OLD, NEW)
        self.assertEqual((d["junctions"], d["approaches"]), (([], []), ([], [])))
        gone, came = d["crossings"]
        self.assertEqual(([c[0] for c in gone], came), (["level"], []))
        self.assertEqual(D.unexplained(gone, came, NEW["over"]), ([], [], []))
        self.assertEqual(D.diff(OLD, OLD)["crossings"], ([], []))

    def test_over_fails_when_a_stop_moves_two_metres_with_the_same_number_of_approaches(self):
        moved = copy.deepcopy(NEW)
        moved["approaches"][0]["stop"] += 2000
        with tempfile.TemporaryDirectory() as folder:
            for name, doc in (("old", OLD), ("new", moved)):
                with open(os.path.join(folder, name), "w") as f:
                    json.dump(doc, f)
            run = subprocess.run([sys.executable, "-I", D.__file__, "old", "new", "--over"], cwd=folder, capture_output=True, text=True)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn("approaches: 1 -> 1, 1 went", run.stdout)

    def test_stop_on_an_earlier_edge_allows_only_rounding_at_the_same_place(self):
        old, new = copy.deepcopy(OLD), copy.deepcopy(NEW)
        old["approaches"][0].update(stopEdge=[0, 1], stop=4500)
        new["approaches"][0]["stop"] = 4502
        self.assertEqual(D.diff(old, new)["approaches"], ([], []))
        new["approaches"][0]["stop"] = 4503
        gone, came = D.diff(old, new)["approaches"]
        self.assertEqual((gone[0][-1], came[0][-1]), ((4500, 0), (4503, 0)))

    def test_rounding_cannot_explain_two_stops_with_one_match(self):
        old, new = copy.deepcopy(OLD), copy.deepcopy(NEW)
        old["approaches"].append(dict(old["approaches"][0]))
        new["approaches"][0]["stop"] += 1
        gone, came = D.diff(old, new)["approaches"]
        self.assertEqual((len(gone), came), (1, []))

    def test_what_the_rule_does_not_explain(self):
        gone, came = D.diff(OLD, NEW)["crossings"]
        far = [{**NEW["over"][0], "track": [3, 44000]}]
        self.assertEqual(D.unexplained(gone, came, far), (gone, far, []))
        moved = copy.deepcopy(NEW)
        moved["crossings"][0]["control"] = "signals"    # (one that changed went and came)
        gone, came = D.diff(OLD, moved)["crossings"]
        lost, idle, new = D.unexplained(gone, came, NEW["over"])
        self.assertEqual(([c[1] for c in lost], idle, [c[1] for c in new]), (["zebra"], [], ["signals"]))

    def test_two_crossings_at_one_place_count_twice(self):
        twice = {**OLD, "crossings": OLD["crossings"] + OLD["crossings"][:1]}
        self.assertEqual(len(D.diff(twice, OLD)["crossings"][0]), 1)

    def test_not_of_two_track_graphs(self):
        with self.assertRaises(ValueError):
            D.diff(OLD, {**NEW, "graph": "h"})


if __name__ == "__main__":
    unittest.main()
