# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests of the top-of-rail assembly (tools/line_heights.py, #197) and of the answers' rules in front of it
(tools/height_answers.py, #418) on synthetic chains:
python -P -E tools/test_line_heights.py"""
import contextlib
import io
import math
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geo  # noqa: E402
import height_answers as ha  # noqa: E402
import line_heights as lh  # noqa: E402


def chain(xy, z, kind='paved', terrain=None):
    """A Chain along the polyline xy with a staged height z(s) (None: held) every 5 m bin."""
    c = lh.Chain(xy, [])
    for b in range(int(c.length // lh.BIN) + 1):
        s = min((b + .5) * lh.BIN, c.length)
        h = z(s)
        p = c.line.interpolate(s)
        c.bins.append({'s': s, 'z': h, 'w': 0.0 if h is None else 1.0, 'src': None if h is None else 'dtmp',
                       'kind': kind, 'terrain': terrain(s) if terrain else None, 'xy': (p.x, p.y), 'flags': []})
    return c


def arc(x0, y0, r, a0, a1, n=40):
    return [(x0 + r * math.cos(a0 + (a1 - a0) * k / n), y0 + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


def quiet(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


class Assembly(unittest.TestCase):
    def test_fork_takes_the_through_tracks_height(self):
        # a turnout leaving a 1 % grade, its own data 0.2 m higher: its end takes the through track's height
        through = chain([(0, 0), (300, 0)], lambda s: 100 + .01 * s)
        branch = chain([(100, 0)] + arc(100, 50, 50, -math.pi / 2, 0)[1:], lambda s: 101.2 + .01 * s)
        summary = quiet(lh.assemble, [through, branch])
        self.assertLess(abs(branch.z_at(0)[0] - through.z_at(100)[0]), .01)
        self.assertEqual(summary['over_1cm'], 0)

    def test_a_turnouts_tracks_share_one_height_while_they_share_their_rails(self):
        # the turnout's own data 0.2 m higher: pinned at the fork alone it stood 11 cm over the through track 6 m on,
        # where the two centres are 0.36 m apart and the rails still common
        through = chain([(0, 0), (300, 0)], lambda s: 100 + .01 * s)
        branch = chain([(100, 0)] + arc(100, 50, 50, -math.pi / 2, 0)[1:], lambda s: 101.2 + .01 * s)
        self.assertEqual([round(t) for t, _ in lh.alongside(branch, 0.0, through)], [6])
        with mock.patch.object(lh, 'SHARE_STEP', 2.0):
            self.assertEqual([round(t) for t, _ in lh.alongside(branch, 0.0, through)], [2, 4, 6])
        quiet(lh.assemble, [through, branch])
        for s in (2, 4, 6):
            u = through.line.project(branch.line.interpolate(s))
            self.assertLess(abs(branch.z_at(s)[0] - through.z_at(u)[0]), .01)
        # (and it comes away to its own heights)
        self.assertLess(abs(branch.z_at(70)[0] - 101.9), lh.BAND + .02)
        # a track that crosses the fork's point and goes its own way shares nothing with it
        self.assertEqual(lh.alongside(chain([(100, 0), (100, 80)], lambda s: 101.0), 0.0, through), [])

    def test_tracks_crossing_at_a_shallow_angle_share_their_height_on_both_sides(self):
        # 5 % across each other: within 0.4 m for 8 m either side of the point, the second track's data 0.2 m higher
        a = chain([(0, 0), (200, 0)], lambda s: 100.0)
        b = chain([(0, -5), (200, 5)], lambda s: 100.2)
        t = b.line.project(lh.Point(100, 0))
        self.assertEqual([round(x - t) for x, _ in lh.alongside(b, t, a, 1)], [8])
        self.assertEqual([round(x - t) for x, _ in lh.alongside(b, t, a, -1)], [-8])
        quiet(lh.assemble, [a, b])
        for d in (-8, -4, 0, 4, 8):
            self.assertLess(abs(b.z_at(t + d)[0] - a.z_at(a.line.project(b.line.interpolate(t + d)))[0]), .01)

    def test_a_loop_closing_on_its_own_track_takes_its_height_there(self):
        # out along y 0, round and back onto the track at x 50, heading the same way; its data 0.35 m higher by then
        xy = ([(0, 0), (100, 0)] + arc(100, 30, 30, -math.pi / 2, math.pi / 2)[1:] + [(50, 60)]
              + arc(50, 30, 30, math.pi / 2, 3 * math.pi / 2)[1:])
        c = chain(xy, lambda s: 100.0 + max(0.0, s - 250) * .004)
        self.assertAlmostEqual(lh.own_meet(c, c.length), 50.0, places=1)
        self.assertIsNone(lh.own_meet(c, 0.0))
        self.assertEqual([(round(c.length - t), round(u)) for t, u in lh.alongside(c, c.length, c)], [(4, 46)])
        quiet(lh.assemble, [c])
        self.assertLess(abs(c.z_at(c.length)[0] - c.z_at(50.0)[0]), .01)
        self.assertLess(abs(c.z_at(c.length - 4)[0] - c.z_at(46.0)[0]), .01)

    def test_an_end_on_two_through_tracks_meets_both(self):
        # a second track runs 0.2 m beside the first and ends 4 m past the fork: the end lies on both
        a = chain([(0, 0), (300, 0)], lambda s: 100.0)
        b = chain([(0, .2), (104, .2)], lambda s: 100.1)
        leg = chain([(100, .1)] + arc(100, 50.1, 50, -math.pi / 2, 0)[1:], lambda s: 100.2)
        d, = [x for x in lh.junctions([a, b, leg])[0] if x['end'] == (2, 0.0)]
        self.assertEqual(sorted([d['through'][0]] + [j for j, _ in d['others']]), [0, 1])
        quiet(lh.assemble, [a, b, leg])
        self.assertLess(abs(leg.z_at(0)[0] - a.z_at(100)[0]), .01)
        self.assertLess(abs(leg.z_at(0)[0] - b.z_at(100)[0]), .01)

    def test_crossing_at_grade_shares_one_height(self):
        a = chain([(0, 0), (200, 0)], lambda s: 100.0)
        b = chain([(100, -100), (100, 100)], lambda s: 100.06)
        summary = quiet(lh.assemble, [a, b])
        self.assertLess(abs(a.z_at(100)[0] - b.z_at(100)[0]), .01)
        self.assertEqual(summary['crossings_apart'], [])

    def test_two_tracks_crossing_twice_meet_in_the_same_order_whatever_geos_says(self):
        from shapely.geometry import MultiPoint
        from shapely.geometry.base import BaseGeometry
        cut = BaseGeometry.intersection

        def backwards(self, other, *k):
            x = cut(self, other, *k)
            return MultiPoint(list(x.geoms)[::-1]) if x.geom_type == 'MultiPoint' else x
        chs = [chain([(0, 0), (200, 0)], lambda s: 100.0), chain([(0, -5), (60, 5), (120, -5), (200, 5)], lambda s: 100.0)]
        found = lh.junctions(chs)[2]
        with mock.patch.object(BaseGeometry, 'intersection', backwards):
            self.assertEqual(lh.junctions(chs)[2], found)
        at = [g['members'][0][1] for g in found]
        self.assertEqual((len(at), at), (3, sorted(at)))

    def test_track_over_another_is_not_pinned(self):
        a = chain([(0, 0), (200, 0)], lambda s: 100.0)
        b = chain([(100, -100), (100, 100)], lambda s: 106.0)
        summary = quiet(lh.assemble, [a, b])
        self.assertGreater(abs(a.z_at(100)[0] - b.z_at(100)[0]), 5)
        self.assertEqual(len(summary['crossings_apart']), 1)

    def test_a_hold_over_60_m_cuts_the_profile(self):
        c = chain([(0, 0), (300, 0)], lambda s: None if 100 < s < 190 else 100 + .005 * s)
        quiet(lh.assemble, [c])
        self.assertEqual(len(c.runs), 2)
        self.assertEqual(len(c.held), 1)
        self.assertIsNone(c.z_at(145)[0])
        short = chain([(0, 0), (300, 0)], lambda s: None if 100 < s < 140 else 100 + .005 * s)
        quiet(lh.assemble, [short])
        self.assertEqual(len(short.runs), 1)
        self.assertAlmostEqual(short.z_at(120)[0], 100.6, delta=.02)  # (bridged by the curve)
        self.assertEqual(short.z_at(120)[1], 'curve')

    def test_a_long_hold_on_a_structure_without_a_deck_is_bridged_by_the_curve(self):
        """#715: left empty, the later fill took the lidar under the bridges and over the tunnels (steps of 1-6 m on 13
        of the city's edges). Off a structure a long hold still cuts the profile (the test above)."""
        c = chain([(0, 0), (300, 0)], lambda s: None if 100 < s < 190 else 100 + .005 * s, terrain=lambda s: 93.0)
        for x in c.bins:
            if x['z'] is None:
                x['flags'] = ['structure_hint']
        filled, left = lh.surface_fill([c], NoLift())
        self.assertEqual((filled, left), (0.0, 90.0))
        quiet(lh.assemble, [c])
        self.assertEqual(len(c.runs), 1)
        self.assertEqual(c.held, [])
        for t in (110, 145, 180):   # (the grade of both sides across it, not the ground 7 m under)
            self.assertAlmostEqual(c.z_at(t)[0], 100 + .005 * t, delta=.02)
        self.assertEqual(c.z_at(145)[1], 'curve')

    def test_a_bridged_hold_follows_the_surface_models_deck_between_the_known_heights(self):
        """#715, the long viaduct's river span: level track both sides, the deck a crest 0.6 m over the straight line
        between them and read 0.2 m over the rails; the archive's point at each abutment 0.5 m under the track."""
        crest = lambda s: 100.0 + .6 * math.sin(math.pi * (s - 100) / 200) ** 2 if 100 < s < 300 else 100.0
        c = chain([(0, 0), (400, 0)], lambda s: None if 100 < s < 300 else 100.0, terrain=lambda s: 92.0 if 105 < s < 295 else 100.0)
        for x in c.bins:
            if x['z'] is None:
                x['flags'] = ['structure_hint']
        ends = [x for x in c.bins if x['s'] in (97.5, 302.5)]
        self.assertEqual(len(ends), 2)
        for x in ends:
            x['z'] = 99.5
        lh.surface_fill([c], NoLift(), lambda xy: crest(xy[0]) + .2)
        self.assertTrue(all(x['z'] is None and x['bridge'] for x in ends))   # (the abutments' points are the hold's)
        quiet(lh.assemble, [c])
        self.assertEqual(len(c.runs), 1)
        for t in (90, 150, 200, 250, 310):   # (the held bins pull at HOLD_WEIGHT: the crest comes within a decimetre)
            self.assertAlmostEqual(c.z_at(t)[0], crest(t), delta=.12)
        self.assertGreater(c.z_at(200)[0], 100.45)
        # (without the model there: from each side's grade to the straight line, no corner and no crest)
        d = chain([(0, 0), (400, 0)], lambda s: None if 100 < s < 300 else 100.0, terrain=lambda s: 92.0 if 105 < s < 295 else 100.0)
        for x in d.bins:
            if x['z'] is None:
                x['flags'] = ['structure_hint']
        lh.surface_fill([d], NoLift(), lambda xy: None)
        quiet(lh.assemble, [d])
        for t in (150, 200, 250):
            self.assertAlmostEqual(d.z_at(t)[0], 100.0, delta=.02)

    def test_between_two_points_the_height_follows_the_curve_through_them(self):
        """#715: read along the chords between the 5 m points, a 500 m curve was a corner of 10 per mille at every point."""
        R = 500.0
        c = chain([(0, 0), (200, 0)], lambda s: 100 + (s - 100) ** 2 / (2 * R))
        c.runs = [{'s': [x['s'] for x in c.bins], 'z': [x['z'] for x in c.bins], 'src': ['dtmp'] * len(c.bins)}]
        zs = [c.z_at(50 + .5 * k)[0] for k in range(201)]   # (50 m to 150 m, every half metre)
        true = [100 + (50 + .5 * k - 100) ** 2 / (2 * R) for k in range(201)]
        self.assertLess(max(abs(a - b) for a, b in zip(zs, true)), .0005)
        bend = [abs(zs[k + 1] - 2 * zs[k] + zs[k - 1]) / .25 for k in range(1, 200)]   # (1 / radius)
        self.assertLess(max(bend), 1.6 / R, max(bend) * R)
        for x in c.bins[2:-2]:   # (at a point, the point's height)
            self.assertAlmostEqual(c.z_at(x['s'])[0], x['z'], places=9)

    @staticmethod
    def sag(s):
        # -6 % into +6 % along a 100 m radius: no curve at the street's 500 m stays within 10 cm of it
        if s < 94:
            return 100 - .06 * s
        if s < 106:
            return 100 - .06 * s + (s - 94) ** 2 / 200
        return 100 - .06 * 106 + 144 / 200 + .06 * (s - 106)

    @staticmethod
    def tightest(c):
        return min(min(lh.implied_radii(run['s'], run['z']), default=math.inf) for run in c.runs)

    def test_a_sag_tighter_than_the_floor_holds_the_floor_and_goes_to_review(self):
        # (the 500 m minimum radius held everywhere, what cannot fit goes to review; maintainer, 2026-11-07)
        c = chain([(0, 0), (200, 0)], self.sag, terrain=self.sag)
        quiet(lh.assemble, [c])
        self.assertGreater(self.tightest(c), lh.radii()['min'] * .97)
        self.assertGreater(max(abs(c.z_at(b['s'])[0] - b['z']) for b in c.bins), lh.BAND + .005)  # (the band gave way)
        self.assertEqual([(p['kind'], p['factor'], p['fits']) for p in c.review], [('band', 1.0, False)])
        self.assertGreater(c.review[0]['excess'], .005)
        follow = c.review[0]['final']  # (the card's 'follow the data': within the band, below the floor)
        self.assertLess(min(lh.implied_radii([a for a, _ in follow], [b for _, b in follow]), default=math.inf), lh.radii()['min'])

    def test_a_follow_answer_given_before_the_floor_gives_way_only_to_it(self):
        c = chain([(0, 0), (200, 0)], self.sag, terrain=self.sag)
        ha.RADIUS_ANSWERS, ha.FLOOR_SINCE = [{'xy': (100.0, 0.0), 'answer': ha.FOLLOW, 'date': '2026-11-03'}], '2026-11-07'
        try:
            quiet(lh.assemble, [c])
            # (the build is the one without the answer: that the solver met it, and did not take it, is asserted here, #418)
            self.assertIs(ha.answer_at([(100.0, 0.0)], (ha.FOLLOW,)), ha.RADIUS_ANSWERS[0])
            self.assertFalse(ha.below_floor([(100.0, 0.0)]))
        finally:
            ha.RADIUS_ANSWERS, ha.FLOOR_SINCE = [], None
        self.assertGreater(self.tightest(c), lh.radii()['min'] * .97)
        self.assertFalse(c.review[0]['fits'])

    def test_a_follow_answer_given_since_the_floor_follows_the_data_below_it(self):
        c = chain([(0, 0), (200, 0)], self.sag, terrain=self.sag)
        ha.RADIUS_ANSWERS, ha.FLOOR_SINCE = [{'xy': (100.0, 0.0), 'answer': ha.FOLLOW, 'date': '2026-11-08'}], '2026-11-07'
        try:
            quiet(lh.assemble, [c])
        finally:
            ha.RADIUS_ANSWERS, ha.FLOOR_SINCE = [], None
        self.assertLess(max(abs(c.z_at(b['s'])[0] - b['z']) for b in c.bins), lh.BAND + lh.FIT)
        self.assertLess(self.tightest(c), lh.radii()['min'])

    def test_pins_that_need_a_tighter_curve_get_it_and_go_to_review(self):
        # (two meeting points 4 m apart, 20 cm apart in height, on a level track: the rails join, below the floor)
        c = chain([(0, 0), (200, 0)], lambda s: 100.0)
        quiet(lh.solve, c, {100.0: 100.0, 104.0: 100.2}, lh.radii())
        self.assertLess(abs(c.z_at(104.0)[0] - 100.2), .01)
        tight = [p for p in c.review if p['below']]
        self.assertEqual(len(tight), 1)
        self.assertLess(tight[0]['radius'], lh.radii()['min'])

    def test_a_hold_answer_at_a_junction_holds_the_floor_and_the_tracks_meet_half_way(self):
        # (a track crossing two others 4 m apart whose heights differ by 20 cm: alone it meets them on a 320 m curve; held,
        # the two give way towards it: the best fit to the 500 m limit, even at a larger height difference from the source;
        # maintainer, 2026-11-07)
        a = chain([(100, -150), (100, 150)], lambda s: 100.0)
        b = chain([(104, -150), (104, 150)], lambda s: 100.2)
        c = chain([(0, 0), (200, 0)], lambda s: 100.1)
        ha.RADIUS_ANSWERS = [{'xy': (102.0, 0.0), 'answer': ha.HOLD, 'date': '2026-11-07'}]
        try:
            quiet(lh.assemble, [a, b, c])
        finally:
            ha.RADIUS_ANSWERS = []
        self.assertGreater(self.tightest(c), lh.radii()['min'] * .97)
        self.assertLess(abs(c.z_at(100)[0] - a.z_at(150)[0]), .01)
        self.assertLess(abs(c.z_at(104)[0] - b.z_at(150)[0]), .01)
        self.assertFalse([p for p in c.review if p['below']])

    def test_on_open_track_the_radius_gives_way_to_the_floor_and_no_review(self):
        # (a 700 m sag: under the open track's 1000 m, over the floor, within the band at it)
        c = chain([(0, 0), (300, 0)], lambda s: 100 + (s - 150) ** 2 / 1400 * (1 if abs(s - 150) < 60 else 0)
                  + (0 if abs(s - 150) < 60 else (60 ** 2 / 1400 + 120 / 1400 * (abs(s - 150) - 60))), kind='open')
        quiet(lh.assemble, [c])
        self.assertEqual(c.review, [])
        self.assertGreater(self.tightest(c), lh.radii()['min'] * .97)
        self.assertLess(max(abs(c.z_at(b['s'])[0] - b['z']) for b in c.bins), lh.BAND + lh.FIT)

    def test_a_curve_at_the_radius_within_the_band_is_solved(self):
        # (a 600 m sag with +-4 cm of noise: within 10 cm at 500 m, nothing for review, the noise not followed)
        noise = lambda s: .04 if int(s // 5) % 2 else -.04
        c = chain([(0, 0), (300, 0)], lambda s: 100 + (s - 150) ** 2 / 1200 + noise(s))
        quiet(lh.assemble, [c])
        self.assertEqual(c.review, [])
        self.assertLess(max(abs(c.z_at(s)[0] - (100 + (s - 150) ** 2 / 1200)) for s in range(10, 290, 5)), .03)

    def test_an_answer_to_hold_the_radius_keeps_it_and_the_place_is_reviewed(self):
        c = chain([(0, 0), (200, 0)], self.sag, terrain=self.sag)
        ha.RADIUS_ANSWERS = [{'xy': (100.0, 0.0), 'answer': ha.HOLD}]
        try:
            quiet(lh.assemble, [c])
            # (the floor holds this sag without the answer too: that the solver met it is asserted here, #418)
            self.assertIs(ha.answer_at([(100.0, 0.0)]), ha.RADIUS_ANSWERS[0])
        finally:
            ha.RADIUS_ANSWERS = []
        self.assertGreater(max(abs(c.z_at(b['s'])[0] - b['z']) for b in c.bins), lh.BAND + .005)  # (the radius held)
        self.assertEqual([(p['kind'], p['factor']) for p in c.review], [('band', 1.0)])

    def test_an_answer_that_discards_the_outliers_fits_the_radius_to_the_rest(self):
        # (a 1 m hump over 30 m, 50 m radius at its top: without the answer the radius gives way to follow it, held
        # alone the curve misses the top by 16 cm)
        hump = lambda s: 100 + math.exp(-((s - 100) / 10) ** 2)
        c = chain([(0, 0), (200, 0)], hump, terrain=hump)
        ha.RADIUS_ANSWERS = [{'xy': (100.0, 0.0), 'answer': ha.HOLD, 'outliers': 'drop'}]
        try:
            quiet(lh.assemble, [c])
        finally:
            ha.RADIUS_ANSWERS = []
        # (the four top bins dropped; the curve at the radius within the band of the rest)
        self.assertEqual(len(c.dropped), 4)
        self.assertEqual([(p['kind'], p['factor']) for p in c.review], [('band', 1.0)])
        self.assertLess(c.z_at(100)[0], hump(100) - .5)
        top = lambda si: any(abs(x - si) < .01 for x, _ in c.dropped)
        self.assertTrue(all(abs(c.z_at(b['s'])[0] - b['z']) <= lh.BAND + lh.FIT for b in c.bins if not top(b['s'])))

    def test_the_outliers_discarded_are_those_two_other_sources_contradict(self):
        # (Dvorce's loop track as staged, #971: three of DI's heights 0.25 to 0.5 m under the archive's record and the
        # lidar, which lie within 5 cm of each other there. By the excess from each round's curve, which the dip still
        # pulled down, the good height after the dip went and the dip's first one stayed: a dip of 11 cm was built)
        di = [193.32, 193.354, 193.378, 193.059, 192.816, 192.840, 193.245, 193.246, 193.224, 193.198, 193.171, 193.157, 193.140]
        archive = [193.217, 193.25, 193.289, 193.306, 193.323, 193.337, 193.348, 193.403, 193.440, 193.476, 193.425, 193.209, 193.145]
        lidar = [193.28, 193.27, 193.254, 193.358, 193.322, 193.286, 193.243, 193.174, 193.123, 193.141, 193.157, 193.129, 193.119]
        of = lambda v, s: 193.32 if s < 70 else v[int((s - 70) // 5)] if s < 135 else 193.14 - .004 * (s - 132.5)
        c = chain([(0, 0), (200, 0)], lambda s: of(di, s), terrain=lambda s: of(lidar, s))
        for x in c.bins:
            x['src'], x['archive'] = 'di', of(archive, x['s'])
        ha.RADIUS_ANSWERS = [{'xy': (95.0, 0.0), 'answer': ha.HOLD, 'outliers': 'drop'}]
        try:
            quiet(lh.assemble, [c])
            self.assertEqual(sorted(round(x, 1) for x, _ in c.dropped), [87.5, 92.5, 97.5])
            # (the track runs on from 193.38 to 193.25 across the three: no dip left)
            self.assertGreater(min(c.z_at(s)[0] for s in (87.5, 92.5, 97.5)), 193.22)
            # (without the answer the three stay: the rule is the answer's)
            ha.RADIUS_ANSWERS = []
            d = chain([(0, 0), (200, 0)], lambda s: of(di, s), terrain=lambda s: of(lidar, s))
            for x in d.bins:
                x['src'], x['archive'] = 'di', of(archive, x['s'])
            quiet(lh.assemble, [d])
            self.assertEqual(d.dropped, [])
        finally:
            ha.RADIUS_ANSWERS = []

    def test_a_lone_bump_is_dropped(self):
        c = chain([(0, 0), (200, 0)], lambda s: 100.5 if abs(s - 102.5) < 1 else 100.0)
        quiet(lh.assemble, [c])
        self.assertLess(abs(c.z_at(102.5)[0] - 100), .05)
        self.assertEqual(c.review, [])

    def test_the_archive_on_the_ground_under_a_deck_is_not_followed(self):
        # (a 5 m dive over 20 m and back, steeper than any track: a step, not a sag)
        c = chain([(0, 0), (300, 0)], lambda s: 195.0 if 140 < s < 160 else 200.0)
        quiet(lh.assemble, [c])
        self.assertLess(abs(c.z_at(150)[0] - 200), .05)
        self.assertEqual(c.review, [])
        self.assertTrue(c.steps)

class Lines(unittest.TestCase):
    def test_a_line_past_a_fork_has_no_step(self):
        through = chain([(0, 0), (300, 0)], lambda s: 100 + .01 * s)
        branch = chain([(100, 0)] + arc(100, 50, 50, -math.pi / 2, 0)[1:], lambda s: 101.0 + .01 * s)
        quiet(lh.assemble, [through, branch])
        path = [(0, 0), (100, 0)] + arc(100, 50, 50, -math.pi / 2, 0)[1:]
        zs, srcs, _ = lh.Lookup([through, branch]).along(path)
        self.assertTrue(all(z is not None for z in zs))
        steps = [abs(b - a) for a, b in zip(zs, zs[1:])]
        self.assertLess(max(steps), .025)  # (2 m at grades of 1 %: no jump between the two tracks)

    def test_the_opposite_track_beside_ours(self):
        path = [(0, 0), (100, 0)]
        back = [(100, 3.5), (0, 3.5)]
        off, zs = lh.across(path, back, [200.0 + .01 * k for k in range(51)])
        self.assertTrue(all(abs(o - 3.5) < 1e-6 for o in off))
        self.assertAlmostEqual(zs[0], 200.5, places=3)  # (our s 0 is the opposite track's s 100)

    def test_past_the_opposite_routes_end_there_is_no_opposite_track(self):
        # (#344, line 23 near Těšnov: 52 m past the opposite route's end, its end 3 m to the side was taken as beside ours)
        path = [(0, 0), (100, 0)]
        back = [(60, 3.0), (0, 3.0)]
        off, zs = lh.across(path, back, [200.0 + .01 * k for k in range(31)])
        self.assertTrue(all(o is not None for o in off[:30]))
        self.assertTrue(all(o is None and z is None for o, z in zip(off[33:], zs[33:])))

    def test_a_track_ending_on_another_takes_its_height(self):
        through = {'p': [[0, 0], [40, 0]], 'zs': [100 + .02 * 2 * k for k in range(21)]}
        branch = {'p': [[20, .3], [40, 10]], 'zs': [100.43 + .01 * k for k in range(13)]}
        lh.join_ends([through, branch])
        self.assertAlmostEqual(branch['zs'][0], 100.4, places=3)  # (the through track's height at x 20)
        self.assertAlmostEqual(branch['zs'][-1], 100.43 + .12, places=3)  # (its far end, free, unchanged)

    def test_ends_meeting_only_each_other_take_their_mean(self):
        a = {'p': [[0, 0], [20, 0]], 'zs': [100.0] * 11}
        b = {'p': [[20, .2], [40, 5]], 'zs': [100.04] * 12}
        lh.join_ends([a, b])
        self.assertAlmostEqual(a['zs'][-1], 100.02, places=3)
        self.assertAlmostEqual(b['zs'][0], 100.02, places=3)

    def test_ranges(self):
        self.assertEqual(lh.ranges(['di', 'di', 'dtmp', 'dtmp', 'surface']),
                         [[0, 3.0, 'di'], [3.0, 7.0, 'dtmp'], [7.0, 8, 'surface']])


class AtOnce(unittest.TestCase):
    """Lookup.along, across and staged_along ask GEOS for every point at once (#516): the same output, to its last bit,
    as asking one point at a time (the code before, here)."""

    def setUp(self):
        import random
        rng = random.Random(7)
        self.chs = []
        for k in range(14):  # (tracks side by side, crossing and forking, with runs of heights and steps)
            y0, bend = 3.5 * (k % 5), rng.uniform(-.004, .004)
            xy = [(x, y0 + bend * (x - 150) ** 2 / 10 + (k // 5) * x * .2) for x in range(0, 301, 7)]
            self.chs.append(chain(xy, lambda s, k=k: 200 + .01 * s + k * .1))
        quiet(lh.assemble, self.chs)
        for c in self.chs[::3]:
            for run in c.runs:
                run['step'] = [False] * len(run['s'])
        self.path = [(x, y + .05 + ((x % 13) - 6) * .02) for x, y in self.chs[0].xy]  # (along one track, wavering)
        self.back = [(x, y - .05) for x, y in reversed(self.chs[1].xy)]  # (the track beside it, the other way)

    def along_one_by_one(self, lookup, pts, step=lh.OUT_STEP):
        from shapely.geometry import LineString
        line = LineString(pts)
        L = line.length
        n = max(1, math.ceil(L / step - 1e-9))
        zs, srcs = [], []
        for k in range(n + 1):
            s = min(L, k * step)
            over = k * step - s
            p, a, b = line.interpolate(s), line.interpolate(max(0.0, s - 1)), line.interpolate(min(L, s + 1))
            d = math.hypot(b.x - a.x, b.y - a.y) or 1
            ux, uy = (b.x - a.x) / d, (b.y - a.y) / d
            cands = []
            for j in lookup.tree.query(p.buffer(lh.MATCH)):
                c = lookup.chs[int(j)]
                dist = c.line.distance(p)
                if dist > lh.MATCH:
                    continue
                t = c.line.project(p)
                vx, vy = c.direction(t)
                cos = ux * vx + uy * vy
                if abs(cos) >= math.cos(math.radians(lh.ANGLE)):
                    cands.append((dist, int(j), t + (over if cos > 0 else -over)))
            acc = wsum = 0.0
            src = None
            for dist, j, t in sorted(cands):
                z, sj = lookup.chs[j].z_at(t)
                if z is None:
                    continue
                w = (1 - dist / lh.MATCH) / (dist + .02) ** 2
                acc, wsum, src = acc + w * z, wsum + w, src or sj
            zs.append(round(acc / wsum, 3) if wsum else None)
            srcs.append(src if wsum else 'surface')
        return zs, srcs, L

    def across_one_by_one(self, path, back, back_z, step=lh.OUT_STEP):
        from shapely.geometry import LineString
        a, b = LineString(path), LineString(back)
        n = max(1, math.ceil(a.length / step - 1e-9))
        off, zs = [], []
        for k in range(n + 1):
            s = min(a.length, k * step)
            p, u0, u1 = a.interpolate(s), a.interpolate(max(0.0, s - 1)), a.interpolate(min(a.length, s + 1))
            d = math.hypot(u1.x - u0.x, u1.y - u0.y) or 1
            ux, uy = (u1.x - u0.x) / d, (u1.y - u0.y) / d
            t = b.project(p)
            q, v0, v1 = b.interpolate(t), b.interpolate(max(0.0, t - 1)), b.interpolate(min(b.length, t + 1))
            e = math.hypot(v1.x - v0.x, v1.y - v0.y) or 1
            lat = (q.y - p.y) * ux - (q.x - p.x) * uy
            i = min(int(t / step), len(back_z) - 2)
            z0, z1 = back_z[i], back_z[i + 1]
            if (not lh.ACROSS_MIN <= abs(lat) <= lh.ACROSS_MAX or p.distance(q) > lh.ACROSS_MAX or z0 is None or z1 is None
                    or abs(ux * (v1.x - v0.x) + uy * (v1.y - v0.y)) / e < math.cos(math.radians(lh.ANGLE))):
                off.append(None)
                zs.append(None)
                continue
            off.append(round(lat, 2))
            zs.append(round(z0 + (z1 - z0) * (t / step - i), 3))
        return off, zs

    def staged_one_by_one(self, pts, lookup):
        from shapely.geometry import LineString
        line_, out = LineString(pts), []
        for j in lookup.tree.query(line_, predicate='dwithin', distance=lh.MATCH):
            c = lookup.chs[int(j)]
            for run in c.runs:
                if any(run['step']):
                    continue
                for s, raw in zip(run['s'], run['raw']):
                    if raw is None:
                        continue
                    p = c.line.interpolate(s)
                    if line_.distance(p) <= .3:
                        out.append([round(line_.project(p), 1), round(raw, 3)])
        return sorted(out)

    def test_as_one_point_at_a_time(self):
        lookup = lh.Lookup(self.chs)
        got = lookup.along(self.path)
        self.assertEqual(got, self.along_one_by_one(lookup, self.path))
        self.assertGreater(sum(z is not None for z in got[0]), 50)
        back_z = lookup.along(self.back)[0]
        self.assertEqual(lh.across(self.path, self.back, back_z), self.across_one_by_one(self.path, self.back, back_z))
        self.assertGreater(sum(o is not None for o in lh.across(self.path, self.back, back_z)[0]), 5)
        got = lh.staged_along(self.path, lookup)
        self.assertEqual(got, self.staged_one_by_one(self.path, lookup))
        self.assertGreater(len(got), 10)


class TruePlaces(unittest.TestCase):
    def bins(self, grade=0.05):
        # a straight 5 % grade, each bin's sample up to 2.4 m off its centre and its height true to where it lies
        line = lh.LineString([(0, 0), (200, 0)])
        out = []
        for b in range(40):
            s = (b + .5) * lh.BIN
            t = s + 2.4 * math.sin(b * 1.7)
            out.append({'s': s, 'z': 100 + grade * t, 'xy': (t, 0.0)})
        return line, out

    def test_a_grade_stays_a_grade(self):
        line, series = self.bins()
        before = max(abs(x['z'] - (100 + .05 * x['s'])) for x in series)
        lh.at_true_places(series, line)
        after = max(abs(x['z'] - (100 + .05 * x['s'])) for x in series[1:-1])
        self.assertGreater(before, .1)
        self.assertLess(after, .001)

    def test_a_held_bin_stays_held(self):
        line, series = self.bins()
        series[7]['z'] = None
        series[7]['xy'] = None
        lh.at_true_places(series, line)
        self.assertIsNone(series[7]['z'])

    def test_a_bin_with_no_sample_near_keeps_its_height(self):
        line = lh.LineString([(0, 0), (200, 0)])
        series = [{'s': 2.5, 'z': 100.0, 'xy': (2.5, 0.0)}, {'s': 102.5, 'z': 104.0, 'xy': (102.5, 0.0)}]
        lh.at_true_places(series, line)
        self.assertEqual([x['z'] for x in series], [100.0, 104.0])

    def test_a_chain_passing_a_sample_twice_leaves_it_in_its_bin(self):
        # (project finds the chain's other pass, far from this bin's centre)
        line = lh.LineString([(0, 0), (200, 0)])
        series = [{'s': 2.5, 'z': 100.0, 'xy': (2.5, 0.0)}, {'s': 7.5, 'z': 100.0, 'xy': (150.0, 0.0)}, {'s': 12.5, 'z': 100.0, 'xy': (12.5, 0.0)}]
        lh.at_true_places(series, line)
        self.assertEqual([x['z'] for x in series], [100.0, 100.0, 100.0])


class Answers(unittest.TestCase):
    def setUp(self):
        self.old = ha.STEP_ANSWERS
        self.addCleanup(lambda: setattr(ha, 'STEP_ANSWERS', self.old))

    def test_an_answer_drops_a_sources_heights_along_a_stretch(self):
        # (line 9 at Olšanské hřbitovy: DI's 65 cm dip left of the card's marker goes, the curve bridges it)
        dip = lambda s: 100.0 - (0.6 if 30 <= s <= 60 else 0.0)
        c = chain([(0, 0), (200, 0)], dip)
        for x in c.bins:
            x['src'] = 'di'
        ha.IGNORE_ANSWERS = [{'ignore': 'stretch', 'stretch': [(25.0, 0.0), (65.0, 0.0)], 'sources': ['di'], 'xy': (45.0, 0.0), 'reach': 15}]
        try:
            self.assertEqual(ha.answered_ignore([c]), sum(1 for x in c.bins if 25 <= x['s'] <= 65))
            quiet(lh.assemble, [c])
        finally:
            ha.IGNORE_ANSWERS = []
        self.assertAlmostEqual(c.z_at(45)[0], 100.0, delta=.02)

    def test_an_answer_drops_the_heights_between_a_junctions_switches(self):
        # (Malovanka: a 30 cm hump between the switches; within the junction's 15 cm band the curve rose half of it)
        c = chain([(0, 0), (200, 0)], lambda s: 100.0 + (0.3 if 90 <= s <= 110 else 0.0))
        c.switch = [(85.0, 95.0), (105.0, 115.0)]
        ha.IGNORE_ANSWERS = [{'ignore': 'switches', 'xy': (100.0, 0.0), 'reach': 40, 'stretch': [], 'sources': []}]
        try:
            quiet(lh.solve, c, {}, lh.radii())
        finally:
            ha.IGNORE_ANSWERS = []
        self.assertAlmostEqual(c.z_at(100)[0], 100.0, delta=.03)

    def test_an_answer_has_the_tracks_follow_the_ground_in_an_area(self):
        # (Královka's west arm: the data level, the ground stepping 60 cm down at 12 % over 5 m; the step was dropped as
        # steeper than any track and the arm stayed 15-78 cm above the ground)
        ground = lambda s: 100.0 if s <= 95 else 99.4 if s >= 100 else 100.0 - .12 * (s - 95)
        c = chain([(0, 0), (260, 0)], lambda s: 100.0, terrain=ground)
        ha.GROUND_ANSWERS = [{'area': ha.Polygon([(70, -5), (150, -5), (150, 5), (70, 5)]), 'answer': ha.FOLLOW, 'date': None,
                              'radius_min': 250.0}]
        try:
            self.assertGreater(ha.answered_ground([c]), 0)
            for x in c.bins:
                x['staged'] = x['z']
            quiet(lh.assemble, [c])
        finally:
            ha.GROUND_ANSWERS = []
        self.assertAlmostEqual(c.z_at(125)[0], 99.4, delta=lh.GROUND_BAND + .01)
        self.assertAlmostEqual(c.z_at(80)[0], 100.0, delta=lh.GROUND_BAND + .01)
        self.assertAlmostEqual(c.z_at(240)[0], 100.0, delta=lh.BAND)
        # (the edge makes no step: no grade steeper than any track's beyond the ground's own step)
        s = [5.0 * k for k in range(52)]
        z = [c.z_at(t)[0] for t in s]
        self.assertLess(max(abs(b - a) / 5 for t, a, b in zip(s, z, z[1:]) if not 85 <= t <= 105), ha.MAX_GRADE)
        # (no tighter than the area's limit, within the solver's tolerance: the step itself needs 42 m)
        self.assertGreater(min(lh.implied_radii(c.runs[0]['s'], c.runs[0]['z'])), 250.0 * lh.TIGHT)

    def test_an_archive_answer_takes_the_archive_and_holds_where_it_has_none(self):
        ha.STEP_ANSWERS = [{'xy': (0.0, 0.0), 'use': 'archive', 'drop': False, 'blend': False, 'radius': None, 'reach': 70.0}]
        series = [{'xy': (10.0, 0.0), 'z': 190.0, 'w': 1.0, 'src': 'di', 'archive': 191.5}, {'xy': (20.0, 0.0), 'z': 190.0, 'w': 1.0, 'src': 'di', 'archive': None},
                  {'xy': (90.0, 0.0), 'z': 190.0, 'w': 1.0, 'src': 'di', 'archive': 191.5}]
        ha.answered_source(series)
        self.assertEqual([(x['z'], x['w'], x['src']) for x in series], [(191.5, 1.0, 'dtmp'), (None, 0.0, None), (190.0, 1.0, 'di')])

    def test_a_di_answer_leaves_the_height(self):
        ha.STEP_ANSWERS = [{'xy': (0.0, 0.0), 'use': 'di', 'drop': False, 'blend': False, 'radius': None, 'reach': 70.0}]
        series = [{'xy': (10.0, 0.0), 'z': 190.0, 'w': 1.0, 'src': 'di', 'archive': 191.5}]
        ha.answered_source(series)
        self.assertEqual(series[0]['z'], 190.0)
        self.assertIs(ha.step_answer_at((10.0, 0.0)), ha.STEP_ANSWERS[0])  # (met there, and the height left: #418)

    def test_outliers_go_only_within_the_reach(self):
        c = chain([(0, 0), (300, 0)], lambda s: 100 + .01 * s)
        for x in c.bins:
            x['survey'] = None
        c.bins[10]['z'] += .3
        c.bins[50]['z'] += .3
        ha.STEP_ANSWERS = [{'xy': (52.5, 0.0), 'use': 'di', 'drop': True, 'blend': False, 'radius': None, 'reach': 70.0}]
        self.assertEqual(ha.answered_noise([c])[0], 1)
        self.assertIsNone(c.bins[10]['z'])
        self.assertIsNotNone(c.bins[50]['z'])

    def test_a_noisy_height_takes_the_mean_with_the_survey(self):
        c = chain([(0, 0), (300, 0)], lambda s: 100 + .01 * s)
        for x in c.bins:
            x['survey'] = 100.0 + .01 * x['s']
        c.bins[10]['z'] += .1
        ha.STEP_ANSWERS = [{'xy': (52.5, 0.0), 'use': 'di', 'drop': False, 'blend': True, 'radius': None, 'reach': 70.0}]
        before = c.bins[10]['z']
        self.assertGreaterEqual(ha.answered_noise([c])[1], 1)
        self.assertLess(c.bins[10]['z'], before)

    def test_the_surveys_pull_makes_no_step_between_bins(self):
        # the survey 20 cm under a noisy stretch: the heights fade towards it, no two neighbours over 5 cm further apart than the grade
        c = chain([(0, 0), (300, 0)], lambda s: 100 + .01 * s)
        for k, x in enumerate(c.bins):
            x['survey'] = 99.8 + .01 * x['s']
            if k % 2:
                x['z'] += .06
        ha.STEP_ANSWERS = [{'xy': (150.0, 0.0), 'use': 'di', 'drop': False, 'blend': True, 'radius': None, 'reach': 70.0}]
        ha.answered_noise([c])
        steps = [abs(b['z'] - a['z'] - .05) for a, b in zip(c.bins, c.bins[1:])]
        self.assertLess(max(steps), .09)
        self.assertLess(c.bins[30]['z'], 100 + .01 * c.bins[30]['s'] - .02)

    def test_a_toward_answer_moves_the_archive_half_way_and_fades_at_its_edge(self):
        # (Malovanka, 2026-11-07: "Let's pick the half option"; the survey and lidar 20 cm over the archive)
        c = chain([(0, 0), (300, 0)], lambda s: 100.0)
        for x in c.bins:
            x['archive'], x['survey'], x['terrain'] = 100.0, 100.2, 100.2
        c.bins[0]['terrain'] = 101.0  # (another level: stays)
        ha.STEP_ANSWERS = [{'xy': (60.0, 0.0), 'use': 'archive', 'drop': False, 'blend': False, 'radius': None, 'reach': 70.0,
                            'toward': {'heights': 'survey+lidar', 'share': 0.5}}]
        ha.answered_toward([c])
        # (s 2.5 on another level, s 62.5 at the answer, s 7.5 and 112.5 in the fade 52.5 m off, s 132.5 past the reach)
        for k, want in ((0, 100.0), (12, 100.1), (1, 100.0875), (22, 100.0875), (26, 100.0)):
            self.assertAlmostEqual(c.bins[k]['z'], want, places=6)
        steps = [abs(b['z'] - a['z']) for a, b in zip(c.bins[1:], c.bins[2:])]
        self.assertLess(max(steps), .03)

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_a_step_answer_replaces_the_radius_answers_in_its_reach(self):
        truth = {'trackHeights': {'radiusAnswers': [{'place': [50.08862, 14.40603], 'answer': ha.HOLD}, {'place': [50.05, 14.4], 'answer': ha.HOLD}],
                                  'stepAnswers': [{'place': [50.08862, 14.40603], 'use': 'archive', 'radius': 'follow'}]}}
        out = ha.load_radius_answers(truth)
        self.assertEqual(sorted(a['answer'] for a in out), [ha.FOLLOW, ha.HOLD])
        self.assertEqual(ha.answer_at([out[-1]['xy']]), None)

    @unittest.skipUnless(geo.have_grid(), geo.NO_GRID)
    def test_load_sets_the_answers_where_the_rules_read_them(self):
        names = ('RADIUS_ANSWERS', 'STEP_ANSWERS', 'IGNORE_ANSWERS', 'GROUND_ANSWERS', 'FLOOR_SINCE')
        old = {n: getattr(ha, n) for n in names}
        self.addCleanup(lambda: [setattr(ha, n, v) for n, v in old.items()])
        place = [50.08862, 14.40603]
        ha.load({'trackHeights': {'radiusAnswers': [{'place': place, 'answer': ha.HOLD},
                                                    {'place': place, 'answer': ha.HOLD, 'ignore': 'switches'},
                                                    {'area': [place, [50.0887, 14.4061], [50.0886, 14.4062]], 'answer': ha.FOLLOW}],
                                  'stepAnswers': [{'place': place, 'use': 'archive'}]},
                 'trackGeometry': {'facts': [{'id': 'vertical-radius-min', 'date': '2026-11-07'}]}})
        self.assertEqual([len(ha.RADIUS_ANSWERS), len(ha.STEP_ANSWERS), len(ha.IGNORE_ANSWERS), len(ha.GROUND_ANSWERS)], [2, 1, 1, 1])
        self.assertEqual(ha.FLOOR_SINCE, '2026-11-07')
        self.assertIs(ha.step_answer_at(ha.STEP_ANSWERS[0]['xy']), ha.STEP_ANSWERS[0])

    def test_the_answers_live_in_height_answers_alone(self):
        # (#418: set on line_heights, an answer would sit on a copy that no rule reads, and the tests pass on nothing)
        for n in ('RADIUS_ANSWERS', 'STEP_ANSWERS', 'IGNORE_ANSWERS', 'GROUND_ANSWERS', 'FLOOR_SINCE', 'NEIGHBOUR_LOG', 'LIDAR_LOG'):
            self.assertTrue(hasattr(ha, n), n)
            self.assertFalse(hasattr(lh, n), n)


class Neighbour(unittest.TestCase):
    def tracks(self, f=lambda s: 100 + .02 * s, g=lambda s: 100.3 + .02 * s):
        return chain([(0, 0), (400, 0)], f), chain([(0, 3.5), (400, 3.5)], g)

    def test_a_dip_on_one_track_takes_the_other_tracks_height_and_their_offset(self):
        a, b = self.tracks()
        for k in (40, 41, 42):
            a.bins[k]['z'] -= 1.0
        self.assertEqual(ha.snap_to_neighbour([a, b]), 3)
        for k in (40, 41, 42):
            self.assertAlmostEqual(a.bins[k]['z'], 100 + .02 * a.bins[k]['s'], delta=.01)

    def test_tracks_that_really_differ_stay_apart(self):
        a, b = self.tracks()
        self.assertEqual(ha.snap_to_neighbour([a, b]), 0)
        self.assertAlmostEqual(b.bins[40]['z'] - a.bins[40]['z'], .3, delta=1e-6)

    def test_a_dip_on_both_stays(self):
        a, b = self.tracks()
        for k in (40, 41, 42):
            a.bins[k]['z'] -= 1.0
            b.bins[k]['z'] -= 1.0
        self.assertEqual(ha.snap_to_neighbour([a, b]), 0)

    def test_a_lone_track_stays(self):
        a, _ = self.tracks()
        a.bins[40]['z'] -= 1.0
        self.assertEqual(ha.snap_to_neighbour([a]), 0)


def sag(s, a=150.0, b=240.0, depth=1.0):
    """A dip of `depth` m between a and b m along (Trebenicka's track in its tube, #1152)."""
    return depth * math.sin(math.pi * (s - a) / (b - a)) if a <= s <= b else 0.0


class Floor(unittest.TestCase):
    """A track that leaves the survey's floor in a tunnel while the track beside it keeps to it (#1152)."""

    def tracks(self, f=lambda s: 100 + .02 * s - sag(s), g=lambda s: 100 + .02 * s):
        return chain([(0, 0), (400, 0)], f), chain([(0, 3.2), (400, 3.2)], g)

    def floor(self, chs, d, x0=140.0, x1=250.0, level=-1):
        import json
        path = Path(d) / 'city.dtm.json'
        z = lambda x: 100 + .02 * x - .1  # noqa: E731  (the tram's floor 0.1 m under the rails, as the grade)
        path.write_text(json.dumps({'areas': [{'c': 'tram', 'l': level, 'r': [
            [x0, -2.1, z(x0)], [x1, -2.1, z(x1)], [x1, 5.5, z(x1)], [x0, 5.5, z(x0)]]}]}))
        return quiet(ha.tunnel_floors, chs, path)

    def test_a_sag_under_the_floor_takes_the_track_besides_height(self):
        import tempfile
        a, b = self.tracks()
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.floor([a, b], d), 2 * 22)
        n = ha.off_the_floor([a, b])
        self.assertGreater(n, 10)
        self.assertEqual(len(ha.FLOOR_LOG), n)
        for x in a.bins:
            if abs(x['z'] - x['tunnel_floor'] if x['tunnel_floor'] is not None else 0) > ha.FLOOR_WITH:
                self.fail(f"{x['s']}: {x['z']:.2f} over a floor at {x['tunnel_floor']:.2f}")
            if sag(x['s']) > .5:
                self.assertAlmostEqual(x['z'], 100 + .02 * x['s'], delta=.01)
        self.assertTrue(all(abs(x['z'] - (100 + .02 * x['s'])) < 1e-9 for x in b.bins))

    def test_their_offset_is_carried(self):
        import tempfile
        a, b = self.tracks(g=lambda s: 100.15 + .02 * s)
        with tempfile.TemporaryDirectory() as d:
            self.floor([a, b], d)
        self.assertGreater(ha.off_the_floor([a, b]), 10)
        for x in a.bins:
            if sag(x['s']) > .5:
                self.assertAlmostEqual(x['z'], 100 + .02 * x['s'], delta=.01)

    def test_both_off_the_floor_stay(self):
        # (the last corners at a mouth carry the street's height over the tube: both tracks lie under them alike)
        import tempfile
        a, b = self.tracks(g=lambda s: 100 + .02 * s - sag(s))
        with tempfile.TemporaryDirectory() as d:
            self.floor([a, b], d)
        self.assertEqual(ha.off_the_floor([a, b]), 0)

    def test_a_lone_track_a_short_dip_and_the_ground_level_stay(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            a, b = self.tracks()
            self.floor([a], d)
            self.assertEqual(ha.off_the_floor([a]), 0)
            a, b = self.tracks(f=lambda s: 100 + .02 * s - sag(s, 190, 200))
            self.floor([a, b], d)
            self.assertEqual(ha.off_the_floor([a, b]), 0)
            a, b = self.tracks()
            self.assertEqual(self.floor([a, b], d, level=0), 0)
            self.assertEqual(ha.off_the_floor([a, b]), 0)
            self.assertEqual(quiet(ha.tunnel_floors, [a, b], Path(d) / 'none.json'), 0)


class Sources(unittest.TestCase):
    def hump(self, both=False, flags=()):
        # (#344, line 9 at Sídliště Řepy: one track's DI humped up to 0.97 m over the lidar for 90 m, the archive and the
        # track beside it on the lidar)
        ground = lambda s: 100 + .02 * s
        bump = lambda s: max(0.0, 0.9 * (1 - abs(s - 200) / 50))
        a = chain([(0, 0), (400, 0)], lambda s: ground(s) + 0.15 + bump(s), terrain=ground)
        b = chain([(0, 3), (400, 3)], lambda s: ground(s) + 0.15 + (bump(s) if both else 0.0), terrain=ground)
        for c in (a, b):
            for x in c.bins:
                x['src'], x['archive'], x['flags'] = 'di', ground(x['s']) + 0.15, list(flags)
        return a, b, ground

    def test_dis_hump_on_one_track_takes_the_archive(self):
        a, b, ground = self.hump()
        self.assertGreater(ha.archive_over_di([a, b]), 0)
        self.assertLess(max(abs(x['z'] - ground(x['s']) - 0.15) for x in a.bins), ha.SOURCES_EDGE + 1e-9)
        self.assertTrue(all(x['src'] == 'di' for x in b.bins))

    def test_a_hump_on_both_tracks_stays(self):
        # (a rebuild may have raised both tracks since the archive)
        a, b, _ = self.hump(both=True)
        self.assertEqual(ha.archive_over_di([a, b]), 0)

    def test_on_a_structure_dis_height_stays(self):
        a, b, _ = self.hump(flags=['structure_hint'])
        self.assertEqual(ha.archive_over_di([a, b]), 0)


class Older(unittest.TestCase):
    def hump(self, year=1999, top=0.9, flags=(), held=()):
        # (#539, line 9 at Bertramka: the archive's records of 1999 humped up to 0.83 and 0.92 m over the 2023 lidar for
        # 200 m on both tracks, no numeric DI; around it the archive 5 cm over the lidar, and DI 20 cm over it from s 340)
        ground = lambda s: 200 - .025 * s
        bump = lambda s: top * max(0.0, 1 - abs(s - 200) / 100)
        c = chain([(0, 0), (400, 0)], lambda s: ground(s) + .05 + bump(s), terrain=ground)
        for k, x in enumerate(c.bins):
            x['archive'], x['survey'], x['year'], x['flags'] = x['z'], None, year, list(flags)
            if x['s'] > 340:
                x['src'], x['z'] = 'di', ground(x['s']) + .2
            if k in held:
                x['z'], x['w'], x['src'] = None, 0.0, None
        return c, ground

    def test_an_older_record_over_the_lidar_takes_it_with_the_rails_offset(self):
        c, ground = self.hump()
        n = ha.archive_before_lidar([c])
        self.assertEqual(n, sum(x['src'] == 'lidar' for x in c.bins))
        # (the whole stretch over SOURCES_EDGE goes, not only the part over SOURCES_OFF)
        self.assertTrue(all(x['src'] == 'lidar' for x in c.bins if 115 < x['s'] < 285))
        self.assertLess(max(abs(x['z'] - ground(x['s']) - .05) for x in c.bins if x['src'] != 'di'), ha.SOURCES_EDGE + 1e-9)
        # (the rail's offset over the lidar is the network's: not the archive's around the stretch, nor DI's, which
        # stands 0.2 m over the lidar here as at Sokolovská's junction)
        self.assertTrue(all(abs(x['z'] - ground(x['s']) - ha.LIDAR_OFFSET) < 1e-9 for x in c.bins if x['src'] == 'lidar'))
        self.assertTrue(all(x['src'] == 'dtmp' for x in c.bins if x['s'] < 80 or 320 < x['s'] < 340))

    def test_an_older_record_under_the_lidar_takes_it_too(self):
        # (#539, line 9 at (-2606, -1405) west of Bertramka: the archive's record of 1999 0.29-0.59 m under the lidar
        # for 100 m on both tracks; where DI has a height beside such a record it lies with the lidar)
        c, ground = self.hump(top=-0.4)
        n = ha.archive_before_lidar([c])
        self.assertGreater(n, 0)
        # (the record lies 0.05 m over the lidar round the dip: under it by more than SOURCES_EDGE from s 140 to 260)
        self.assertTrue(all(x['src'] == 'lidar' for x in c.bins if 140 < x['s'] < 260))
        self.assertGreater(min(x['z'] - ground(x['s']) for x in c.bins), -ha.SOURCES_EDGE - 1e-9)
        self.assertTrue(all(abs(x['z'] - ground(x['s']) - ha.LIDAR_OFFSET) < 1e-9 for x in c.bins if x['src'] == 'lidar'))
        c, _ = self.hump(top=-0.2)   # (0.15 m under at most: within what the rails and the lidar differ by)
        self.assertEqual(ha.archive_before_lidar([c]), 0)
        c, _ = self.hump(top=-0.4, year=2024)
        self.assertEqual(ha.archive_before_lidar([c]), 0)

    def test_under_the_lidar_by_less_where_the_survey_keeps_to_the_record(self):
        # (#539: on paved track 0.10-0.20 m under the lidar, where the survey lies within 5 cm of the record, DI sides
        # with the lidar at 668 of 686 samples; without the survey alongside at 89 %, and the record stays)
        for survey, kind, moved in ((0.02, 'paved', True), (0.10, 'paved', False), (None, 'paved', False),
                                    (0.02, 'unknown', False)):
            c, ground = self.hump(top=-0.2)   # (0.15 m under at most, s 175 to 225 more than SOURCES_EDGE under)
            for x in c.bins:
                x['kind'] = kind
                x['survey'] = None if survey is None else x['archive'] + survey
            ha.archive_before_lidar([c])
            taken = [x for x in c.bins if x['src'] == 'lidar']
            self.assertEqual(bool(taken), moved, (survey, kind))
            if moved:
                self.assertTrue(all(x['src'] == 'lidar' for x in c.bins if 177 < x['s'] < 223))
                self.assertTrue(all(abs(x['z'] - ground(x['s']) - ha.LIDAR_OFFSET) < 1e-9 for x in taken))

    def test_a_track_beside_a_stretch_taken_goes_with_it(self):
        # (ground batch D, Sokolovská's junction on line 37: tracks 0.2 m under the lidar taken, the short ones beside them
        # 0.11-0.22 m under it left, their rails 11-15 cm under their neighbours' beds)
        a, ground = self.hump(top=-0.4)
        b, _ = self.hump(top=-0.2)    # (0.15 m under at most: alone it stays, test_an_older_record_under_...)
        far, _ = self.hump(top=-0.2)
        for c, y in ((b, 3.0), (far, 20.0)):
            for x in c.bins:
                x['xy'] = (x['xy'][0], y)
        ha.archive_before_lidar([a, b, far])
        # (b under the lidar by more than SOURCES_EDGE from s 175 to 225, 3 m beside a's stretch)
        self.assertTrue(all(x['src'] == 'lidar' for x in b.bins if 177 < x['s'] < 223))
        self.assertTrue(all(x['src'] != 'lidar' for x in b.bins if x['s'] < 170 or x['s'] > 230))
        self.assertTrue(all(x['src'] != 'lidar' for x in far.bins))

    def test_a_held_height_in_the_stretch_takes_it_too(self):
        # (with the style marked paved, the survey 0.4 m under the archive holds the hump's top: #591's mark at Bertramka)
        c, _ = self.hump(held=range(36, 44))
        ha.archive_before_lidar([c])
        self.assertTrue(all(x['src'] == 'lidar' and x['z'] is not None for x in c.bins[36:44]))

    def test_a_record_of_the_lidars_year_or_later_stays(self):
        # (a track rebuilt since the flight: the archive's records of 2023 and 2024 stand over 0.5 m over the lidar on
        # 4.9 and 9.1 % of their length, the older ones on 0-1.1 %)
        for year in (2023, 2024, None):
            c, _ = self.hump(year=year)
            self.assertEqual(ha.archive_before_lidar([c]), 0)

    def test_a_low_hump_stays(self):
        c, _ = self.hump(top=0.4)
        self.assertEqual(ha.archive_before_lidar([c]), 0)

    def test_a_low_hump_goes_where_the_lidar_lies_with_the_surveys_street(self):
        # (#971, Vozovna Střešovice: a record of 1999 up to 0.56 m over the lidar on a depot's leg of no known
        # construction, the survey's paved area under it with the lidar)
        c, ground = self.hump(top=0.4)
        for x in c.bins:
            x['kind'], x['street'] = 'unknown', ground(x['s']) - ha.LIDAR_ON_STREET
        n = ha.archive_before_lidar([c])
        self.assertGreater(n, 0)
        self.assertTrue(all(x['src'] == 'lidar' for x in c.bins if 140 < x['s'] < 260))   # (over STREET_OVER, and on to the edge)
        self.assertTrue(all(abs(x['z'] - ground(x['s']) - ha.LIDAR_OFFSET) < 1e-9 for x in c.bins if x['src'] == 'lidar'))
        # the lidar off the survey's street by more than LIDAR_WITH: the two do not agree, and the record stays
        c, ground = self.hump(top=0.4)
        for x in c.bins:
            x['street'] = ground(x['s']) - .2
        self.assertEqual(ha.archive_before_lidar([c]), 0)
        # under the lidar from STREET_UNDER on with it, on track of any construction; without the street not before UNDER_OFF
        c, ground = self.hump(top=-0.17)
        self.assertEqual(ha.archive_before_lidar([c]), 0)
        for x in c.bins:
            x['street'] = ground(x['s']) - ha.LIDAR_ON_STREET
        self.assertGreater(ha.archive_before_lidar([c]), 0)

    def test_the_surveys_paved_areas_give_the_bins_their_street(self):
        import json
        import tempfile
        c, _ = self.hump()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'city.dtm.json'
            path.write_text(json.dumps({'areas': [
                {'c': 'road', 'l': 0, 'r': [[100, -5, 150.0], [200, -5, 150.0], [200, 5, 152.0], [100, 5, 152.0]]},
                {'c': 'tram', 'l': 0, 'r': [[200, -5, 160.0], [300, -5, 160.0], [300, 5, 160.0], [200, 5, 160.0]]},
                {'c': 'building', 'l': 0, 'r': [[300, -5, 170.0], [350, -5, 170.0], [350, 5, 170.0], [300, 5, 170.0]]}]}))
            self.assertEqual(quiet(ha.street_heights, [c], path), 40)
            self.assertTrue(all(abs(x['street'] - 160.0) < 1e-6 for x in c.bins if 200 < x['s'] < 300))
            # (the tram body is no street under track that is not known as paved: grass and ballast lie on it too)
            for x in c.bins:
                x['kind'] = 'open'
            self.assertEqual(quiet(ha.street_heights, [c], path), 20)
            self.assertEqual(quiet(ha.street_heights, [c], Path(d) / 'none.json'), 0)
        self.assertEqual([x['street'] for x in c.bins if x['s'] < 100 or x['s'] > 200], [None] * 61)
        self.assertTrue(all(abs(x['street'] - 151.0) < 1e-6 for x in c.bins if 100 < x['s'] < 200))

    def test_on_a_structure_and_another_level_the_archive_stays(self):
        c, _ = self.hump(flags=['structure_hint'])
        self.assertEqual(ha.archive_before_lidar([c]), 0)
        c, _ = self.hump()
        for x in c.bins[38:42]:   # (the bare earth under a small bridge nothing marks)
            x['terrain'] -= 2.0
        self.assertGreater(ha.archive_before_lidar([c]), 0)
        self.assertTrue(all(x['src'] == 'dtmp' for x in c.bins[38:42]))

    def test_a_lidar_that_steps_more_than_a_track_climbs_is_not_taken(self):
        c, _ = self.hump()
        c.bins[40]['terrain'] += 0.6   # (a wall's cell: 12 % from the bin before)
        self.assertEqual(ha.archive_before_lidar([c]), 0)

    def test_di_and_a_reviewed_span_stay(self):
        c, _ = self.hump()
        for x in c.bins:
            x['src'] = 'di'
        self.assertEqual(ha.archive_before_lidar([c]), 0)

    def test_over_the_lidar_open_track_and_track_of_no_known_construction_stay(self):
        # (a ballast bed on its own body stands over the ground beside it, and the lidar's cell reads both)
        for kind in ('open', 'unknown'):
            c, _ = self.hump()
            for x in c.bins:
                x['kind'] = kind
            self.assertEqual(ha.archive_before_lidar([c]), 0)

    def test_under_the_lidar_open_track_and_track_of_unknown_construction_take_it_too(self):
        # (#539, line 22 on Bělohorská: the archive's record of 2014 0.20-0.26 m under the lidar for 50 m, no OSM surface;
        # #876, its grass track: records of 1999 and 2014 0.2-0.45 m under the lidar for 1.6 km, the rails 0.14 m under
        # the roads beside a track body the lidar has 0.12-0.14 m over them. No rail lies under the lawn or the ballast)
        for kind in ('unknown', 'open'):
            c, ground = self.hump(top=-0.4)
            for x in c.bins:
                x['kind'] = kind
            self.assertGreater(ha.archive_before_lidar([c]), 0, kind)
            self.assertTrue(all(x['src'] == 'lidar' for x in c.bins if 140 < x['s'] < 260), kind)
            self.assertTrue(all(abs(x['z'] - ground(x['s']) - ha.LIDAR_OFFSET) < 1e-9 for x in c.bins if x['src'] == 'lidar'))
            c, _ = self.hump(top=-0.2)   # (0.15 m under at most: the survey's clause is paved track's alone)
            for x in c.bins:
                x['kind'], x['survey'] = kind, x['archive'] + 0.02
            self.assertEqual(ha.archive_before_lidar([c]), 0, kind)


class Held(unittest.TestCase):
    def track(self, archive, survey, held=range(20, 40), flags=()):
        # (#202: a held stretch, the archive and the survey 0.35 m apart, as on line 17 between Čechův most and
        # Strossmayerovo náměstí; around it DI 5 cm over the lidar)
        ground = lambda s: 100 + .01 * s
        c = chain([(0, 0), (300, 0)], lambda s: ground(s) + .05, terrain=ground)
        for k, x in enumerate(c.bins):
            x['src'], x['flags'] = 'di', list(flags)
            x['archive'] = x['survey'] = None
            if k in held:
                x['z'], x['w'], x['src'] = None, 0.0, None
                x['archive'] = None if archive is None else ground(x['s']) + archive
                x['survey'] = None if survey is None else ground(x['s']) + survey
        return c, ground

    def test_the_lidar_picks_the_archive(self):
        c, ground = self.track(.02, -.33)
        self.assertEqual(ha.held_settled([c]), (20, 0, 0))
        self.assertTrue(all(x['src'] == 'dtmp' and abs(x['z'] - ground(x['s']) - .02) < 1e-9 for x in c.bins[20:40]))

    def test_the_lidar_picks_the_survey(self):
        c, _ = self.track(.4, -.03)
        self.assertEqual(ha.held_settled([c]), (20, 0, 0))
        self.assertTrue(all(x['src'] == 'zps' for x in c.bins[20:40]))

    def test_neither_near_the_lidar_stays_held(self):
        c, _ = self.track(.3, -.3)
        self.assertEqual(ha.held_settled([c]), (0, 0, 0))
        self.assertTrue(all(x['z'] is None for x in c.bins[20:40]))

    def test_only_the_lidar_gives_it_with_the_rails_offset_around(self):
        c, ground = self.track(None, None)
        self.assertEqual(ha.held_settled([c]), (0, 20, 0))
        self.assertTrue(all(x['src'] == 'lidar' and abs(x['z'] - ground(x['s']) - .05) < 1e-9 for x in c.bins[20:40]))

    def test_the_lidar_confirms_a_lone_source(self):
        # (#480: line 37 at Palmovka, only the archive, 1-2 cm off the lidar)
        c, ground = self.track(.02, None)
        self.assertEqual(ha.held_settled([c]), (0, 0, 20))
        self.assertTrue(all(x['src'] == 'dtmp' and abs(x['z'] - ground(x['s']) - .02) < 1e-9 for x in c.bins[20:40]))
        c, _ = self.track(None, -.04)
        self.assertEqual(ha.held_settled([c]), (0, 0, 20))
        self.assertTrue(all(x['src'] == 'zps' for x in c.bins[20:40]))
        c, _ = self.track(.3, None)   # (the lidar does not confirm it: held)
        self.assertEqual(ha.held_settled([c]), (0, 0, 0))

    def test_a_lidar_steeper_than_any_track_stays_held(self):
        # (Petřín's funicular: held its whole length, the hill's bare earth stepped 2-6 m)
        c, ground = self.track(None, None)
        for x in c.bins:
            x['terrain'] += .3 * max(0.0, x['s'] - 100)   # (30 % from s 100)
        self.assertEqual(ha.held_settled([c]), (0, 0, 0))

    def test_a_lidar_that_does_not_meet_the_heights_beside_stays_held(self):
        c, _ = self.track(None, None)
        for x in c.bins[20:40]:
            x['terrain'] += 0.6
        self.assertEqual(ha.held_settled([c]), (0, 0, 0))

    def test_on_a_structure_it_stays_held(self):
        # (the bare-earth lidar lies under a deck and over a tunnel)
        c, _ = self.track(None, None, flags=['structure_hint'])
        self.assertEqual(ha.held_settled([c]), (0, 0, 0))


class Smoothed(unittest.TestCase):
    def test_it_hardly_moves_a_height_near_a_junction(self):
        through = chain([(0, 0), (400, 0)], lambda s: 100 + .15 * math.sin(s / 6))
        branch = chain([(200, 0), (200, 100)], lambda s: 100.0)
        z0 = {round(x['s']): x['z'] for x in through.bins}
        lh.smooth_heights([through, branch])
        reach, small = lh.SMOOTH_JUNCTION
        at = [x for x in through.bins if abs(x['s'] - 200) <= reach]
        self.assertTrue(at)
        self.assertLessEqual(max(abs(x['z'] - z0[round(x['s'])]) for x in at), small + 1e-9)

    def test_a_short_run_stays(self):
        c = chain([(0, 0), (90, 0)], lambda s: 100 + .1 * math.sin(s / 6))
        z0 = [x['z'] for x in c.bins]
        lh.smooth_heights([c])
        self.assertEqual([x['z'] for x in c.bins], z0)

    def test_it_moves_a_height_at_most_the_clamp(self):
        c = chain([(0, 0), (300, 0)], lambda s: 100 + .15 * math.sin(s / 6))
        z0 = [x['z'] for x in c.bins]
        lh.smooth_heights([c])
        self.assertLessEqual(max(abs(x['z'] - z) for x, z in zip(c.bins, z0)), lh.SMOOTH_CLAMP + 1e-9)



class NoLift:
    def at(self, xy):
        return 0.04 if xy and xy[0] > 150 else 0.0


class Surface(unittest.TestCase):
    """Where no source has a height (#480): the surface plus the style's lift, no sample left without one."""

    def test_a_long_hold_takes_the_surface_and_a_short_one_stays_for_the_curve(self):
        held = lambda a, b: (lambda s: None if a <= s <= b else 100.0)  # noqa: E731
        long_, short = chain([(0, 0), (300, 0)], held(50, 200), terrain=lambda s: 100.5), chain([(0, 0), (300, 0)], held(100, 140), terrain=lambda s: 100.5)
        filled, left = lh.surface_fill([long_, short], NoLift())
        got = [(x['s'], x['z'], x['src']) for x in long_.bins if x['src'] == 'surface']
        self.assertEqual(got[0][:2], (52.5, 100.5))
        self.assertEqual(got[-1][:2], (197.5, 100.54))   # (past s 150 the grass lift)
        self.assertTrue(all(x['z'] is None for x in short.bins if 100 <= x['s'] <= 140))
        self.assertEqual((filled, left), (150.0, 0.0))

    def test_not_on_a_steep_hill_and_on_a_structure_the_deck(self):
        steep = chain([(0, 0), (300, 0)], lambda s: None if 50 <= s <= 200 else 100.0, terrain=lambda s: 100 + 0.2 * s)
        deck = chain([(0, 0), (300, 0)], lambda s: None if 50 <= s <= 200 else 100.0, terrain=lambda s: 90.0)
        for x in deck.bins:
            if x['z'] is None:
                x['flags'], x['survey'] = ['structure_hint'], 101.0
        lh.surface_fill([steep, deck], NoLift())
        self.assertTrue(all(x['z'] is None for x in steep.bins if 50 <= x['s'] <= 200))   # (Petřín's funicular)
        self.assertEqual({x['z'] for x in deck.bins if 50 <= x['s'] <= 200}, {101.0})   # (not the lidar under it)

    def test_a_tracks_end_past_its_chain_meets_its_own_height(self):
        zs = [None, None, 101.0, 101.2, None, None, None, 101.4]
        filled = lh.fill_gaps([(0, 0), (14, 0)], zs, srcs := ['x'] * 8, lambda xy: 100.0 + xy[0] * 0.01)
        self.assertEqual(filled, 10.0)
        # (an end: the shift at the one side, the surface's slope kept; between: the shifts at both sides, linear)
        self.assertEqual(zs[:2], [100.96, 100.98])
        self.assertEqual(zs[4:7], [101.25, 101.3, 101.35])
        self.assertEqual(srcs, ['surface', 'surface', 'x', 'x', 'surface', 'surface', 'surface', 'x'])

    def test_a_surface_steeper_than_any_track_is_not_filled_in(self):
        """#715: the ground under a deck between two known heights: the straight line between them."""
        zs = [101.0, None, None, None, 101.4]
        under = lambda xy: 101.0 + xy[0] * .05 if xy[0] < 1 or xy[0] > 7 else 94.0
        lh.fill_gaps([(0, 0), (8, 0)], zs, None, under)
        self.assertEqual(zs, [101.0, 101.1, 101.2, 101.3, 101.4])


class Workers(unittest.TestCase):
    def test_first_solves_in_workers_as_in_one_process(self):
        """#511: the chains' first solves side by side in worker processes give what one process gives, with the answers
        this process holds (a 'hold' answer at a crossing), and the pinned pass after them the same pins."""
        def network():
            out = [chain([(0, 40 * k), (400, 40 * k)], lambda s, k=k: 101 + .001 * k * (s - 200) + (.3 if 150 < s < 160 else 0))
                   for k in range(18)]  # (each at 101 m where the long track crosses it: pinned there)
            return out + [chain([(200, -50), (200, 18 * 40)], lambda s: 101.0)]  # (crossing them all)
        saved = ha.RADIUS_ANSWERS
        self.addCleanup(setattr, ha, 'RADIUS_ANSWERS', saved)
        ha.RADIUS_ANSWERS = [{'xy': (200.0, 80.0), 'answer': ha.HOLD}]
        one, many = network(), network()
        with mock.patch.object(lh, 'POOL', 10 ** 6):
            a = quiet(lh.assemble, one)
        with mock.patch.object(lh, 'POOL', 2):
            b = quiet(lh.assemble, many)
        self.assertEqual(a['pinned'], 18)
        self.assertEqual(a['pinned'], b['pinned'])
        for x, y in zip(one, many):
            self.assertEqual(len(x.runs), len(y.runs))
            for p, q in zip(x.runs, y.runs):
                self.assertEqual(p['s'], q['s'])
                for u, v in zip(p['z'], q['z']):  # (one BLAS thread in the workers: equal to its last bits, or nearly)
                    self.assertAlmostEqual(u, v, places=9)
            self.assertEqual((len(x.review), len(x.dropped), len(x.apart), x.held), (len(y.review), len(y.dropped), len(y.apart), y.held))


class Kept(unittest.TestCase):
    def test_runs_kept_as_solved_again(self):
        """#516: a run whose points are as at an earlier solve of its chain keeps what it found then: the network's
        heights to their last bit as when every run is solved again (one process), and some runs were kept."""
        def network():
            out = [chain([(0, 40 * k), (1000, 40 * k)], lambda s, k=k: 101 + .001 * k * (s - 200) + (.3 if 150 < s < 160 else 0))
                   for k in range(6)]  # (solved first: the longest)
            # (a track crossing them, its runs cut by a held stretch: the far one has no pins)
            far = lambda s: None if 300 < s < 420 else 101.0 + .002 * (s - 300) * (s > 420)  # noqa: E731
            return out + [chain([(200, -50), (200, 6 * 40 + 400)], far)]
        saved = ha.RADIUS_ANSWERS
        self.addCleanup(setattr, ha, 'RADIUS_ANSWERS', saved)
        ha.RADIUS_ANSWERS = [{'xy': (200.0, 80.0), 'answer': ha.HOLD}]
        solved = [0]
        run = lh.solve_run

        def counted(*a):
            solved[0] += 1
            return run(*a)
        with mock.patch.object(lh, 'POOL', 10 ** 6), mock.patch.object(lh, 'solve_run', counted):
            kept_net = network()
            a = quiet(lh.assemble, kept_net)
            n_kept = solved[0]
            fresh_net, keys = network(), iter(range(10 ** 9))
            with mock.patch.object(lh, '_key', lambda run: next(keys)):
                b = quiet(lh.assemble, fresh_net)
            n_fresh = solved[0] - n_kept
        self.assertEqual(a, b)
        self.assertLess(n_kept, n_fresh)
        for x, y in zip(kept_net, fresh_net):
            self.assertEqual((x.runs, x.held, x.steps, x.review, x.dropped, x.apart),
                             (y.runs, y.held, y.steps, y.review, y.dropped, y.apart))



class GraphHeights(unittest.TestCase):
    """The city's track graph's heights (data/city.heights.json, #715): every edge read as a line's path is."""

    def test_every_edge_every_2_m_from_its_first_node(self):
        import json
        import tempfile
        c = chain([(0.0, 0.0), (200.0, 0.0)], lambda s: 200 + 0.01 * s)
        quiet(lh.assemble, [c])
        lookup = lh.Lookup([c])
        # (three edges: along the chain from x = 0 to 100, along it from x = 150 back to 100, and one 50 m off it)
        g = {"build": "0badc0de", "nodes": {"xy": [0, 0, 100000, 0, 150000, 0, 0, 50000, 60000, 50000], "kind": ["end"] * 5},
             "edges": {"a": [0, 1, 3], "b": [1, 2, 4], "xy": [[0, 0, 100000, 0], [150000, 0, -50000, 0], [0, 50000, 60000, 0]]}}
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "city.graph.json", Path(d) / "city.heights.json"
            src.write_text(json.dumps(g), encoding="utf-8")
            wrong = [{"xy": [50.04, 0.0], "z": 201.5, "line": 200.5, "dataset": d} for d in ("archive", "di")]
            out = quiet(lh.write_graph_heights, lookup, src, dst, lambda xy: None, wrong)  # (no surface there either)
            back = json.loads(dst.read_text(encoding="utf-8"))
        self.assertEqual(back["graph"], "0badc0de")
        self.assertEqual(back["step"], lh.OUT_STEP)
        z0, z1, z2 = back["z"]
        self.assertEqual(len(z0), 51)
        self.assertTrue(all(abs(z - (200000 + 10 * 2 * k)) <= 1 for k, z in enumerate(z0)), z0[:5])
        self.assertTrue(all(abs(z - (201500 - 10 * 2 * k)) <= 1 for k, z in enumerate(z1)), z1[:5])  # (from x = 150 down)
        self.assertTrue(all(z is None for z in z2))
        self.assertEqual(back["src"][2], [[0.0, 60.0, "surface"]])
        self.assertEqual(back["rejected"], [[50.0, 0.0, 201.5, 200.5]])  # (one point, whichever records carry it: #1510)
        self.assertEqual(out["z"], back["z"])

    def test_a_sample_no_chain_gives_takes_the_surface_and_edges_meet_at_their_node(self):
        """#715: the page drew an edge's sample without a height at 0 m (line 22, 4634,-1893: two of four edges had none
        at the node) and edges met 1.4 cm apart; the file now carries every height, as a line's drawn tracks do."""
        import json
        import tempfile
        c = chain([(0.0, 0.0), (100.0, 0.0)], lambda s: 200 + 0.01 * s)
        quiet(lh.assemble, [c])
        lookup = lh.Lookup([c])
        # (an edge along the chain and 20 m past its end; two edges leaving its start, one of them 3 cm higher there)
        g = {"build": "0badc0de", "nodes": {"xy": [0, 0, 120000, 0, 0, 30000, 0, -30000], "kind": ["end"] * 4},
             "edges": {"a": [0, 0, 0], "b": [1, 2, 3], "xy": [[0, 0, 120000, 0], [0, 0, 0, 30000], [0, 0, 0, -30000]]}}
        real = lookup.along

        def along(pts):
            zs, srcs, L = real(pts)
            if pts[-1][1] > 1:  # (the edge north: 3 cm over the others at the node, as a short edge sampled off its chain)
                zs = [200.03] * len(zs)
            elif pts[-1][1] < -1:
                zs = [200.0] * len(zs)
            return zs, srcs, L
        with mock.patch.object(lookup, "along", along), tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "city.graph.json", Path(d) / "city.heights.json"
            src.write_text(json.dumps(g), encoding="utf-8")
            quiet(lh.write_graph_heights, lookup, src, dst, lambda xy: 150.0 + 0.01 * xy[0])
            back = json.loads(dst.read_text(encoding="utf-8"))
        z0, z1, z2 = back["z"]
        self.assertTrue(all(z is not None for z in z0), z0[-12:])
        # (past the chain's end the surface's slope, shifted to meet the chain's last height: 201.0 m at x = 100)
        self.assertLessEqual(abs(z0[-1] - 201200), 25, z0[-12:])
        self.assertIn("surface", [r[2] for r in back["src"][0]])
        # (the three ends at the node within a millimetre of each other; 10 m and more along, each its own again)
        self.assertLessEqual(max(z0[0], z1[0], z2[0]) - min(z0[0], z1[0], z2[0]), 1, (z0[0], z1[0], z2[0]))
        self.assertEqual(z1[-1], 200030)
        self.assertEqual(z2[-1], 200000)

    def test_no_graph_no_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(quiet(lh.write_graph_heights, None, Path(d) / "none.json", Path(d) / "out.json"))
            self.assertFalse((Path(d) / "out.json").exists())



class RadiusReview(unittest.TestCase):
    def test_no_place_left_deletes_the_set(self):
        # (#729: an empty set was written at every rebuild and kept as a stub)
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / 'reports' / 'review' / 'track-radius.json'
            dst.parent.mkdir(parents=True)
            dst.write_text('{"findings": []}', encoding='utf-8')
            with mock.patch.object(lh, 'ROOT', Path(d)):
                self.assertEqual(lh.radius_review([], 'snap'), [])
            self.assertFalse(dst.exists())


if __name__ == '__main__':
    unittest.main()
