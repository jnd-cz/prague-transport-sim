# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/deck_fit.py: the survey's decks laid to their ways after the rails, the survey's own heights kept (#1018)."""
import copy
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deck_fit  # noqa: E402
import zps_decks as zd  # noqa: E402


def area(pts, cls="road", level=1):
    return {"c": cls, "l": level, "r": [list(p) for p in pts]}


def ground(x, y):
    return np.full(np.shape(x), 190.0)


TRACK = {"p": [[0, 0], [60, 0]], "z": (200.0 + 0.01 * np.arange(0, 61, 2.0)).tolist(), "step": 2.0}


def survey():
    """A tram bed 0.3-0.5 m off its rails and a street at level 0 beside it."""
    return [area([(0, -2, 200.3), (60, -2, 201.1), (60, 2, 200.2), (0, 2, 199.6)], cls="tram"),
            area([(0, 5, 190.0), (60, 5, 190.0), (60, 9, 190.0), (0, 9, 190.0)], level=0)]


class Fit(unittest.TestCase):
    def test_surface_masks_a_shared_boundary_without_combining_distant_roofs(self):
        from unittest.mock import patch
        import zps_ground

        roofs = [area([(x, 0, 210), (x + 2, 0, 210), (x + 2, 2, 210), (x, 2, 210)], "roof")
                 for x in (0, 2, 5000)]
        with (patch("ipr_dtm.IprDtm"), patch("ipr_dsm.IprDsm"), patch("dtm.tree_crowns", return_value=[]),
              patch("osm_local.available", return_value=False)):
            surface, _ = deck_fit.surface(roofs, [])
        self.assertIsInstance(surface.cover, zps_ground.Covers)
        self.assertEqual(surface.mask([0, 1, 2, 3, 5], [1] * 5).tolist(), [False, True, True, True, False])

    def test_the_bed_lies_at_its_rails_and_keeps_what_the_survey_said(self):
        areas, was = survey(), survey()
        out = deck_fit.fit(areas, [], [TRACK], None, ground)
        bed = np.asarray(areas[0]["r"], float)
        self.assertTrue(np.allclose(bed[:, 2], 200.0 + 0.01 * bed[:, 0], atol=0.03))
        self.assertEqual(areas[0]["r0"], was[0]["r"])
        self.assertNotIn("r0", areas[1])  # (the street at level 0 is not the fit's)
        self.assertEqual(areas[1], was[1])
        self.assertEqual(out["areas"], 1)

    def test_unfit_gives_the_survey_back_and_a_second_fit_writes_the_same(self):
        areas = survey()
        areas[0]["r"] = areas[0]["r"][:2] + [[60, 2, 200.2], [30, 2, 200.0], [0, 2, 199.6]]
        was = copy.deepcopy(areas)
        # (a gap in the bed over a drop: the fit makes a deck there, inv 2)
        gap = [area([(0, -2, 200.0), (25, -2, 200.25), (25, 2, 200.25), (0, 2, 200.0)], cls="tram"),
               area([(35, -2, 200.35), (60, -2, 200.6), (60, 2, 200.6), (35, 2, 200.35)], cls="tram")]
        deck_fit.fit(gap, [], [TRACK], None, ground)
        self.assertEqual([a.get("inv") for a in gap], [None, None, 2])
        once = json.dumps(gap)
        deck_fit.fit(gap, [], [TRACK], None, ground)
        self.assertEqual(json.dumps(gap), once)
        self.assertEqual(len(zd.unfit(gap)), 2)
        deck_fit.fit(areas, [], [TRACK], None, ground)
        self.assertEqual(zd.unfit(areas), was)

    def test_a_made_deck_takes_the_archives_lines_and_a_snapshot_without_them_leaves_its_band(self):
        """A gap in the bed over a drop, the archive's kerb 4 m beside the band: the made deck's carriageway reaches
        it; with no lines (a snapshot without raw/dtmp-lines: street_lines gives None) the band alone is made."""
        def gap():
            return [area([(0, -2, 200.0), (25, -2, 200.25), (25, 2, 200.25), (0, 2, 200.0)], cls="tram"),
                    area([(35, -2, 200.35), (60, -2, 200.6), (60, 2, 200.6), (35, 2, 200.35)], cls="tram")]
        kerb = [{"kind": "road", "coords": [(0.0, 5.6, 200.0), (60.0, 5.6, 200.6)]}]
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(deck_fit.street_lines(root))
        a, b = gap(), gap()
        out = deck_fit.fit(a, [], [TRACK], None, ground)
        self.assertEqual((out["lines"], out.get("across", 0), [x.get("inv") for x in a]), (0, 0, [None, None, 2]))
        out = deck_fit.fit(b, [], [TRACK], None, ground, lines=kerb)
        self.assertEqual((out["lines"], out["across"], [x.get("inv") for x in b]), (1, 1, [None, None, 2, 2]))
        strip = np.asarray(b[3]["r"], float)
        self.assertTrue(np.isclose(strip[:, 1].max(), 5.6, atol=0.05) and np.isclose(strip[:, 1].min(), 1.6, atol=0.05))
        once = json.dumps(b)
        deck_fit.fit(b, [], [TRACK], None, ground, lines=kerb)
        self.assertEqual(json.dumps(b), once)


class Tracks(unittest.TestCase):
    def root(self, graph, heights):
        d = tempfile.mkdtemp(prefix="test_deck_fit_")
        self.addCleanup(__import__("shutil").rmtree, d, True)
        os.makedirs(os.path.join(d, "data"))
        for name, v in (("city.graph.json", graph), ("city.heights.json", heights)):
            with open(os.path.join(d, "data", name), "w", encoding="utf-8") as f:
                json.dump(v, f)
        return d

    def test_every_edge_with_its_solved_heights(self):
        g = {"build": "b1", "edges": {"xy": [[0, 0, 4000, 0, 2000, 3000]]}}
        h = {"graph": "b1", "step": 2.0, "z": [[200000, 200100, None, 200300]]}
        [t] = deck_fit.tracks(self.root(g, h))
        self.assertEqual(t["p"], [[0.0, 0.0], [4.0, 0.0], [6.0, 3.0]])
        self.assertEqual((t["step"], t["z"][:2], t["z"][3]), (2.0, [200.0, 200.1], 200.3))
        self.assertTrue(np.isnan(t["z"][2]))

    def test_heights_of_another_graph_stop_it(self):
        g = {"build": "b2", "edges": {"xy": [[0, 0, 4000, 0]]}}
        with self.assertRaises(SystemExit):
            deck_fit.tracks(self.root(g, {"graph": "b1", "step": 2.0, "z": [[200000, 200100]]}))


class Staging(unittest.TestCase):
    def test_the_rails_staging_reads_the_survey_not_the_fit(self):
        """tools/track_decks.py survey_areas: a fitted deck's survey rings (r0), no deck the fit made."""
        import track_decks
        areas = survey()
        was = copy.deepcopy(areas[0]["r"])
        deck_fit.fit(areas, [], [TRACK], None, ground)
        areas.append({"c": "tram", "l": 1, "inv": 2, "r": [[70, -2, 200.7], [80, -2, 200.8], [80, 2, 200.8]]})
        got = list(track_decks.survey_areas(areas))
        self.assertEqual([i for i, _, _, _ in got], [0, 1])
        self.assertEqual(got[0][2], was)
        self.assertNotEqual(areas[0]["r"], was)


if __name__ == "__main__":
    unittest.main()
