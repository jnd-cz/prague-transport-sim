# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests of tools/streets_diff.py (#449): python -P -E tools/test_streets_diff.py"""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import streets_diff as D  # noqa: E402

# a street of two edges over a track at its middle node, and a zebra on its second edge
OLD = {"build": "a", "graph": "g", "nodes": {"id": [1, 0, 2], "xy": [0, 0, 5000, 0, 9000, 0]},
       "edges": {"way": [7, 7], "a": [0, 1], "b": [1, 2]}, "junctions": [[0], [2]],
       "approaches": [{"edge": 1, "dir": 1, "junction": 1, "stop": 100, "src": "edge", "kind": "none", "lanes": 1}],
       "crossings": [{"kind": "level", "control": "unknown", "id": 0, "xy": [5000, 0], "track": [3, 40000], "road": 1},
                     {"kind": "road", "control": "zebra", "id": 5, "xy": [7000, 0], "road": [1, 2000], "foot": 4}]}
# the same street over the track's tunnel: one edge, the numbers after it moved up
NEW = {**OLD, "build": "b", "nodes": {"id": [1, 2], "xy": [0, 0, 9000, 0]}, "edges": {"way": [7], "a": [0], "b": [1]},
       "junctions": [[0], [1]], "approaches": [{**OLD["approaches"][0], "edge": 0}],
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
