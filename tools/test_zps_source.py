# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's source lines kept for review mode and the ground (tools/zps_source.py): the step lines inside the stairs
(#653): python -P -E tools/test_zps_source.py."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zps_source as Z  # noqa: E402


class Steps(unittest.TestCase):
    STAIRS = {"c": "stairs", "l": 0, "r": [[0, 0, 100.0], [3, 0, 100.0], [3, 10, 105.0], [0, 10, 105.0]]}

    def tree(self, *areas):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "line0.dtm.json")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump({"areas": list(areas)}, fh)
            return Z.stairs_areas(p)

    def test_a_step_line_across_the_stairs_is_kept_and_a_buildings_line_is_not(self):
        t = self.tree(self.STAIRS, {**self.STAIRS, "c": "sidewalk", "r": [[5, 0, 1], [9, 0, 1], [9, 9, 1]]})
        self.assertTrue(Z.in_stairs(t, [(0.0, 2.0, 241.5), (3.0, 2.0, 241.5)]))   # (to the outline: within STEPS_IN)
        self.assertTrue(Z.in_stairs(t, [(-0.1, 2.0, None), (3.1, 2.0, None)]))
        self.assertFalse(Z.in_stairs(t, [(6.0, 2.0, 241.5), (8.0, 2.0, 241.5)]))   # (in another area: a building's)
        self.assertFalse(Z.in_stairs(t, [(2.0, 2.0, 241.5), (5.0, 2.0, 241.5)]))   # (out of the stairs)
        self.assertFalse(Z.in_stairs(t, [(1.0, 2.0, 241.5)]))

    def test_only_level_0_stairs_count(self):
        self.assertIsNone(self.tree({**self.STAIRS, "l": 1}))
        self.assertIsNone(Z.stairs_areas(os.path.join(tempfile.gettempdir(), "no-such-line.dtm.json")))
        self.assertFalse(Z.in_stairs(None, [(0.0, 2.0, 1.0), (3.0, 2.0, 1.0)]))

    def test_the_kind_is_the_layers_name(self):
        self.assertEqual(Z.STEPS, "Vnitřní_členění_budov_a_staveb")
        import ground_mesh as gm
        self.assertEqual(gm.STAIRS_EDGES[Z.STEPS], "step")   # (the ground reads them as the steps' edges)
        self.assertEqual(gm.STEP_IN, Z.STEPS_IN)


if __name__ == "__main__":
    unittest.main()
