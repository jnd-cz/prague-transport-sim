# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's placed objects per tile (tools/tile_features.py, #715 stage D, #31): python -P -E tools/test_tile_features.py.
No data needed."""
import os
import sys
import unittest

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
