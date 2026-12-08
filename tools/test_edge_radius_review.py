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
    def test_the_other_track_is_one_edge_and_the_card_carries_the_rails_height(self):
        # (the track beside it 4 m off the whole way, 1 m higher; a short leg 2 m off for 20 m, 5 m higher: the nearest
        # edge at each point took the leg there and the line jumped by 4 m)
        g, h = city([(ridge, 'di')])
        for y, x0, x1, dz in ((4000, 0, 200000, 1.0), (2000, 90000, 110000, 5.0)):
            n = len(g['nodes']['kind'])
            g['nodes']['xy'] += [x0, y, x1, y]
            g['nodes']['kind'] += ['end', 'end']
            g['edges']['a'].append(n)
            g['edges']['b'].append(n + 1)
            g['edges']['xy'].append([x0, y, x1 - x0, 0])
            g['edges']['src'].append('di')
            h['z'].append([int(round((ridge(x0 / 1000 + 2.0 * i) + dz) * 1000)) for i in range((x1 - x0) // 2000 + 1)])
            h['src'].append([[0.0, (x1 - x0) / 1000, 'di']])
        lines = [shapely.LineString(track_graph.edge_points(g, e)) for e in range(3)]
        pl = next(p for p in er.places(g, h) if p[1] == 0)
        f = er.card(g, h, lines, shapely.STRtree(lines), pl, lambda x, y: (50.0, 14.0))
        built, other = (next(s for s in f['chart']['series'] if s['key'] == k)['y'] for k in ('built', 'other'))
        self.assertTrue(all(o is not None and abs(o - b - 1.0) < 0.01 for o, b in zip(other, built)))
        self.assertAlmostEqual(f['z'], ridge(pl[2]), delta=0.05)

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



class Import(unittest.TestCase):
    LINES = [shapely.LineString([(0, 0), (200, 0)]), shapely.LineString([(0, 40), (200, 40)])]
    LL = staticmethod(lambda x, y: (50 + y * 1e-5, 14 + x * 1e-5))

    def item(self, v, note='', x=100.0, y=0.0, **more):
        return {'kind': 'track radius', 'id': f'edge-radius-{v[:4]}-{x:.0f}', 'v': v, 'note': note, 'x': x, 'y': y, 't': 1796657763201, **more}

    def test_hold_and_keep_are_the_solves_answers_at_the_place(self):
        got = er.facts([self.item('hold 500 m', 'the other track too'), self.item('keep as built', x=50.0)], self.LINES, self.LL)
        self.assertEqual([a['answer'] for a in got], ['hold the radius', 'follow the data'])
        self.assertEqual(got[0]['place'], [50.0, 14.001])
        self.assertEqual(got[0]['quote'], "page answer 'hold 500 m': the other track too")
        self.assertEqual((got[0]['date'], got[0]['source'], got[0]['decision']), ('2026-12-07', er.SOURCE, 'edge-radius-hold-100'))
        self.assertNotIn('area', got[0])

    def test_follow_the_ground_is_an_area_along_the_cards_edge(self):
        for it in (self.item('follow the ground', y=40.0), self.item('unsure', 'follow the lidar without the hump', y=40.0)):
            a, = er.facts([it], self.LINES, self.LL)
            self.assertEqual((a['answer'], a['radius_min']), ('follow the ground', 250))
            area = shapely.Polygon([((lon - 14) * 1e5, (lat - 50) * 1e5) for lat, lon in a['area']])
            self.assertAlmostEqual(area.area, 2 * er.REACH * 2 * er.AREA_HALF, delta=1.0)
            self.assertTrue(area.covers(shapely.LineString([(51, 40), (149, 40)])))      # (its own edge's stretch)
            self.assertFalse(area.intersects(self.LINES[0]))                               # (not the edge 40 m off)

    def test_unsure_and_other_kinds_give_no_fact(self):
        self.assertEqual(er.facts([self.item('unsure'), self.item('unsure', 'not sure what the hump is'),
                                   {**self.item('hold 500 m'), 'kind': 'track piece'}, {**self.item('hold 500 m'), 'id': 'radius-1'}],
                                  self.LINES, self.LL), [])


if __name__ == '__main__':
    unittest.main()
