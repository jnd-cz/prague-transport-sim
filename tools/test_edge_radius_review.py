# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/edge_radius_review.py: the city's edges under the floor's radius as cards (#1107). No data needed.

    python -P -E tools/test_edge_radius_review.py
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edge_radius_review as er  # noqa: E402
import track_graph  # noqa: E402


def city(profiles):
    """A graph of straight edges 40 m apart, each 200 m long, with heights z(s) every 2 m."""
    g = {'build': 'cafe', 'nodes': {'xy': [], 'kind': []}, 'edges': {'a': [], 'b': [], 'xy': [], 'src': []}}
    h = {'graph': 'cafe', 'step': 2.0, 'z': [], 'src': []}
    for k, (z, src) in enumerate(profiles):
        y = 40000 * k
        g['nodes']['xy'] += [0, y, 200000, y]
        g['nodes']['kind'] += ['end', 'end']
        g['edges']['a'].append(2 * k)
        g['edges']['b'].append(2 * k + 1)
        g['edges']['xy'].append([0, y, 200000, 0])
        g['edges']['src'].append('di')
        h['z'].append([None if z(2.0 * i) is None else int(round(z(2.0 * i) * 1000)) for i in range(101)])
        h['src'].append([[0.0, 200.0, src]])
    return g, h


ridge = lambda s: 200 + .02 * s if s < 100 else 202 - .02 * (s - 100)          # a break of 40 per mille at s 100  # noqa: E731
curve = lambda s: 200 + (s - 100) ** 2 / (2 * 1000.0)                           # a 1000 m radius throughout  # noqa: E731


class Places(unittest.TestCase):
    def test_a_break_of_grade_is_a_place_and_a_curve_over_the_floor_is_not(self):
        g, h = city([(ridge, 'di'), (curve, 'dtmp')])
        got = er.places(g, h)
        self.assertEqual(len(got), 1)
        r, e, at, x, y = got[0]
        self.assertEqual(e, 0)
        self.assertLess(r, 200)
        self.assertAlmostEqual(at, 100, delta=3)
        self.assertAlmostEqual(x, 100, delta=3)

    def test_an_answered_place_a_surface_fill_and_an_edge_with_a_gap_are_no_places(self):
        g, h = city([(ridge, 'di'), (ridge, 'surface'), (lambda s: None if 20 < s < 30 else ridge(s), 'di')])
        self.assertEqual([p[1] for p in er.places(g, h)], [0])
        self.assertEqual(er.places(g, h, [shapely.Point(100, 0).buffer(er.ANSWERED)]), [])

    def test_both_tracks_of_one_place_are_one_card(self):
        g, h = city([(ridge, 'di')])
        g['nodes']['xy'] += [0, 4000, 200000, 4000]
        g['edges']['a'].append(2)
        g['edges']['b'].append(3)
        g['edges']['xy'].append([0, 4000, 200000, 0])
        g['edges']['src'].append('di')
        h['z'].append(list(h['z'][0]))
        h['src'].append([[0.0, 200.0, 'di']])
        self.assertEqual(len(er.places(g, h)), 1)


class Card(unittest.TestCase):
    def test_the_card_carries_its_place_its_question_and_its_chart(self):
        g, h = city([(ridge, 'di')])
        lines = [shapely.LineString(track_graph.edge_points(g, 0))]
        pl = er.places(g, h)[0]
        f = er.card(g, h, lines, shapely.STRtree(lines), pl, lambda x, y: (50.0 + y * 1e-5, 14.0 + x * 1e-5))
        self.assertEqual(f['kind'], 'track radius')
        self.assertTrue(f['id'].startswith('edge-radius-50.'))   # (its place: the same after a rebuild that leaves it there)
        self.assertEqual(f['options'], er.OPTIONS)
        c = f['chart']
        built, flat = (next(s for s in c['series'] if s['key'] == k)['y'] for k in ('built', 'held'))
        self.assertEqual(len(c['x']), len(built))
        self.assertEqual(len(c['xy']), len(built))
        self.assertIn(0.0, [round(v) for v in c['x']])
        # (held to the floor the ridge is rounded: lower at the break, no change of grade past the floor's)
        i = int(np.argmin(np.abs(np.array(c['x']))))
        self.assertLess(flat[i], built[i] - .05)
        bend = np.abs(np.diff(np.array(flat), 2)) / 2.0 ** 2
        self.assertLess(bend.max(), 1.02 / er.FLOOR)

    def test_held_leaves_a_curve_within_the_floor_as_it_is(self):
        z = [curve(2.0 * i) for i in range(101)]
        self.assertLess(np.abs(er.held(z, 2.0) - np.array(z)).max(), 1e-6)


if __name__ == '__main__':
    unittest.main()
