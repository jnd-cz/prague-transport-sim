# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/edge_beds.py: the bed of every edge of the city's graph (#715 step 4, stage C), on three edges.

    python -P -E tools/test_edge_beds.py
"""
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edge_beds as B  # noqa: E402
import track_beds  # noqa: E402


def graph(*edges):
    """A city graph of (node a, node b, [points])."""
    xy = []
    for _, _, ps in edges:
        flat = [int(round(ps[0][0] * 1000)), int(round(ps[0][1] * 1000))]
        for p, q in zip(ps, ps[1:]):
            flat += [int(round((q[0] - p[0]) * 1000)), int(round((q[1] - p[1]) * 1000))]
        xy.append(flat)
    length = [int(1000 * sum(((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5 for p, q in zip(ps, ps[1:]))) for _, _, ps in edges]
    return {"build": "test", "edges": {"a": [e[0] for e in edges], "b": [e[1] for e in edges], "xy": xy, "length": length}}


# two tracks 3 m apart running east for 40 m, and one alone 100 m to the north
G = graph((0, 1, [(0, 0), (40, 0)]), (2, 3, [(0, 3), (40, 3)]), (4, 5, [(0, 100), (40, 100)]))
STYLES = [[[0.0, 40.0, "grass", "mark"]], [[0.0, 40.0, "grass", "mark"]], [[0.0, 40.0, "ballast", "survey"]]]


class Beds(unittest.TestCase):
    def test_only_edges_with_changed_styles_or_ground_need_new_beds(self):
        area = {"c": "tram", "l": 0, "r": [[-5, -4], [50, -4], [50, 5], [-5, 5]]}
        dtm = {"areas": [area]}
        with tempfile.TemporaryDirectory() as folder, patch.object(
                track_beds, "track_bed", wraps=track_beds.track_bed) as calculate:
            original = B.build(G, STYLES, dtm, folder=folder)
            self.assertEqual(calculate.call_count, 3)
            dtm["areas"].append(dict(area, r=[[0, 60], [20, 60], [20, 70]]))
            self.assertEqual(B.build(G, STYLES, dtm, folder=folder), original)
            self.assertEqual(calculate.call_count, 3)
            area["h"] = [[[1, -3], [39, -3], [39, -1], [1, -1]]]
            fresh = B.build(G, STYLES, dtm, folder=folder)
            self.assertEqual(calculate.call_count, 5)
            self.assertNotEqual(fresh, original)
            B.build(G, [*STYLES[:2], STYLES[0]], dtm, folder=folder)
            self.assertEqual(calculate.call_count, 6)
            B.build(G, STYLES, dtm, step=1.0, folder=folder)
            self.assertEqual(calculate.call_count, 9)
        self.assertEqual(fresh, B.build(G, STYLES, dtm))

    def test_an_edge_is_a_drawn_track_with_its_own_styles(self):
        d = B.as_tracks(G, STYLES)
        self.assertEqual(len(d["tracks"][0]["zs"]), 21)            # (a sample every 2 m of 40 m, the last at its end)
        self.assertEqual(d["tracks"][2]["styles"], [[0.0, 40.0, "ballast"]])
        self.assertEqual(d["heights"]["step"], 2.0)

    def test_an_edge_has_as_many_bed_samples_as_heights_whatever_its_length_rounds_to(self):
        import math

        import line_heights
        for length in (17.9997, 18.0, 18.0003, 17.3, 0.4):
            pts = [(0.0, 0.0), (length, 0.0)]
            g = graph((0, 1, pts))
            g["edges"]["length"] = [int(round(length * 1000))]     # (as the graph writes it: whole mm)
            drawn = B.track_graph.edge_points(g, 0)
            heights = max(1, math.ceil(math.dist(*drawn) / line_heights.OUT_STEP - 1e-9)) + 1   # (line_heights `along`)
            self.assertEqual(len(B.as_tracks(g, [[[0.0, length, "grass", "mark"]]])["tracks"][0]["zs"]), heights, length)
        self.assertEqual(B.STEP, line_heights.OUT_STEP)

    def test_paired_edges_meet_half_way_and_a_lone_one_takes_its_styles_width(self):
        out = B.build(G, STYLES, None)
        self.assertEqual((out["graph"], out["step"], len(out["bed"])), ("test", 2.0, 3))
        a, b, c = out["bed"]
        # (edge 0 runs east: the other track lies to its left, 3 m away: the bed reaches the middle, 150 cm, and meets)
        self.assertEqual((a["l"][10], a["meet"][10] & 1), (150, 1))
        self.assertEqual((b["r"][10], b["meet"][10] & 2), (150, 2))
        self.assertEqual(a["r"][10], int(track_beds.WIDTH["grass"] * 100))    # (nothing to its right: the style's width)
        self.assertEqual((c["l"][10], c["r"][10], c["meet"][10]), (int(track_beds.WIDTH["ballast"] * 100),) * 2 + (0,))

    def test_a_lines_track_against_the_edges_the_sides_swapped_where_it_runs_against(self):
        bed = B.build(G, STYLES, None)["bed"]
        n = 22
        along = {"p": [[0, 0.1], [40, 0.1]], "bed": {"l": [150] * n, "r": [200] * n, "meet": [1] * n}}
        back = {"p": [[40, 3.1], [0, 3.1]], "bed": {"l": [150] * n, "r": [210] * n, "meet": [1] * n}}   # (edge 1, drawn the other way)
        r = B.compare(G, bed, {"tracks": [along, back, {"p": [[0, 50], [40, 50]], "bed": {"l": [1] * n, "r": [1] * n, "meet": [0] * n}}]})
        self.assertEqual((r["samples"], r["both"]), (2 * n, 2 * n))             # (the third lies on no edge)
        mid = r["d"][20:24] + r["d"][n * 2 + 20:n * 2 + 24]
        self.assertEqual(sorted(set(mid)), [-10, 0])                            # (its 210 against the edge's 200; the rest the same)
        self.assertGreater(r["meet"], 2 * n - 6)


if __name__ == "__main__":
    unittest.main()
