# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's placed objects per tile (tools/tile_features.py, #715 stage D, #31): python -P -E tools/test_tile_features.py.
No data needed."""
import os
import sys
import unittest
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_features as tf  # noqa: E402
import tile_file  # noqa: E402

T, E0, N0 = 500.0, 0.0, 0.0
FEATURES = {"version": 1, "groups": [
    {"kind": "bench", "source": "osm", "mount": "ground", "id": ["a", "b", "c"], "xy": [10.0, 20.0, 510.0, 20.0, 30.0, 40.0],
     "heading": [90, None, 180], "headingFrom": "street", "variant": [None, "backless", None]},
    {"kind": "manhole", "source": "dtmpoints", "mount": "ground", "id": ["m"], "xy": [520.0, 30.0]},
    {"kind": "clock", "source": "osm", "mount": "ground", "id": [], "xy": []}]}


def ground(xs, ys):
    """200 m, a metre higher east of 500, none past x = 515."""
    z = np.where(np.asarray(xs) < 500, 200.0, 201.0)
    return np.where(np.asarray(xs) > 515, np.nan, z)


class Cut(unittest.TestCase):
    def test_a_groups_records_go_to_their_tiles_with_their_columns_and_the_ground_under_each(self):
        out = tf.cut(FEATURES, ground, T, E0, N0)
        self.assertEqual(sorted(out), [(0, 0), (1, 0)])
        west, = out[(0, 0)]
        self.assertEqual((west["kind"], west["id"], west["xy"]), ("bench", ["a", "c"], [10.0, 20.0, 30.0, 40.0]))
        self.assertEqual((west["heading"], west["variant"], west["gz"]), ([90, 180], [None, None], [200.0, 200.0]))
        self.assertEqual(west["headingFrom"], "street")              # (a group's own word, not a column)
        east = {g["kind"]: g for g in out[(1, 0)]}
        self.assertEqual((east["bench"]["id"], east["bench"]["variant"], east["bench"]["gz"]), (["b"], ["backless"], [201.0]))
        self.assertEqual(east["manhole"]["gz"], [None])               # (off the tiles' ground)
        self.assertNotIn("clock", {g["kind"] for gs in out.values() for g in gs})   # (a group with no record)

    def test_a_shelters_stop_is_named_beside_it(self):
        f = {"version": 1, "groups": [{"kind": "shelter", "source": "zps", "mount": "ground", "id": ["s", "t", "u"],
                                       "xy": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0], "stop": ["U1Z1P", None, "U9Z9P"]}]}
        g, = tf.cut(f, ground, T, E0, N0, {"U1Z1P": "Na Knížecí"})[(0, 0)]
        self.assertEqual((g["stop"], g["name"]), (["U1Z1P", None, "U9Z9P"], ["Na Knížecí", None, None]))
        self.assertNotIn("name", tf.cut(FEATURES, ground, T, E0, N0, {})[(0, 0)][0])    # (a group with no stop)

    def test_a_support_stands_on_its_tracks_structure_where_the_rail_is_over_the_ground(self):
        # (edge 0 a deck 12 m over the ground from 20 m along it, edge 1 in a cutting 3 m under it, edge 2 without heights)
        heights = {"step": 10.0, "z": [[200000, 200000, 212000, 212000], [197000, 197000], None]}
        f = {"version": 1, "groups": [
            {"kind": "catenary_pole", "source": "rule:placement", "mount": "ground", "id": ["on", "deck", "half", "cut", "none", "x"],
             "xy": [10.0, 20.0, 30.0, 20.0, 50.0, 20.0, 70.0, 20.0, 90.0, 20.0, 110.0, 20.0],
             "edge": [0, 0, 0, 1, 2, None], "span": [5.0, 25.0, 15.0, 5.0, 5.0, None]},
            {"kind": "manhole", "source": "dtmpoints", "mount": "ground", "id": ["m"], "xy": [30.0, 20.0]}]}
        log = Counter()
        poles, manhole = tf.cut(f, ground, T, E0, N0, rail=tf.rails(heights), log=log)[(0, 0)]
        # (on the ground at 200 m; on the deck its foot FOOT under the 212 m rail; half way up the ramp the rail is 206 m,
        # more than STAND over the ground: on the ramp; in the cutting on the ground, counted; no heights, no edge: the ground)
        self.assertEqual(poles["gz"], [200.0, 212.0 - tf.FOOT, 206.0 - tf.FOOT, 200.0, 200.0, 200.0])
        self.assertEqual(poles["on"], ["ground", "track", "track", "ground", "ground", "ground"])
        self.assertEqual(log, Counter({("track", "rule:placement"): 2, ("over", "rule:placement"): 1}))
        self.assertEqual((manhole["gz"], "on" in manhole), ([200.0], False))   # (not a support: the ground's, no `on`)
        self.assertEqual(tf.cut(f, ground, T, E0, N0)[(0, 0)][0]["gz"], [200.0] * 6)   # (no heights given: the ground's)

    def test_a_rails_height_between_its_samples(self):
        rail = tf.rails({"step": 2.0, "z": [[100000, 101000, 103000], [150000], [], None]})
        self.assertEqual((rail(0, 0), rail(0, 1), rail(0, 3), rail(0, 9)), (100.0, 100.5, 102.0, 103.0))
        self.assertEqual((rail(1, 7), rail(2, 1), rail(3, 1), rail(9, 1), rail(None, 1), rail(0, None)), (150.0, None, None, None, None, None))

    def test_a_column_is_a_list_as_long_as_the_ids(self):
        g = {"kind": "x", "id": ["a", "b"], "xy": [0, 0, 1, 1], "heading": [1, 2], "headingFrom": ["s", "t"], "note": [1, 2, 3]}
        self.assertEqual(tf.columns(g), ["id", "heading", "headingFrom"])

    def test_a_tiles_file_is_a_feature_file_of_its_records(self):
        out = tf.cut(FEATURES, ground, T, E0, N0)
        blob = tile_file.pack({"tile": "e0_n0", "layer": "features", "graph": "cafe", "version": 1, "groups": out[(0, 0)]}, b"")
        header, payload = tile_file.unpack(blob)
        self.assertEqual((header["version"], header["groups"][0]["id"], payload), (1, ["a", "c"], b""))


if __name__ == "__main__":
    unittest.main()
