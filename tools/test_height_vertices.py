# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests of the supplied heights no track can have (tools/height_vertices.py, #1510) on synthetic records:
python -P -E tools/test_height_vertices.py"""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import height_vertices as hv  # noqa: E402

GRADE = -0.014  # (Nádražní's)
RAIL = 200.0


def track(x):
    return RAIL + GRADE * x


def record(i, xs, wrong=None, z=track):
    """A track record along y 0 with a vertex at each x; `wrong`: {x: metres too high}."""
    return {'id': i, 'attrs': {}, 'coords': [(float(x), 0.0, z(x) + (wrong or {}).get(x, 0.0)) for x in xs]}


def flat(over, z=track):
    """A ground `over` m from the rail everywhere."""
    return lambda xs, ys: [z(x) + over for x in xs]


LIDAR, SURFACE = flat(-0.19), flat(-0.09)


def run(di, archive, ground=LIDAR, surface=SURFACE, radius=500):
    return hv.settled(di, archive, ground, surface, radius)


def straight(a, b, step=1.5):
    """DI's record between two of the archive's vertices: a straight line, a vertex every 1.5 m."""
    n = max(1, round((b[0] - a[0]) / step))
    return [(a[0] + (b[0] - a[0]) * k / n, 0.0, a[2] + (b[2] - a[2]) * k / n) for k in range(n + 1)]


class Lone(unittest.TestCase):
    def test_one_point_a_metre_too_high_takes_its_neighbours_line(self):
        rec = record(1, range(0, 101, 10), {50: 1.0})
        _, archive, out = run([], [rec])
        self.assertEqual([(w['id'], w['vertex'], w['dataset']) for w in out], [(1, 5, 'archive')])
        self.assertAlmostEqual(out[0]['off'], 1.0)
        self.assertAlmostEqual(out[0]['lidar'], 1.0)
        self.assertAlmostEqual(archive[0]['coords'][5][2], track(50))
        self.assertAlmostEqual(rec['coords'][5][2], track(50) + 1.0)  # (the record as supplied is not touched)

    def test_a_right_record_is_the_same_object(self):
        rec = record(1, range(0, 101, 10), {50: 0.4})
        di, archive, out = run([rec], [rec])
        self.assertEqual(out, [])
        self.assertIs(archive[0], rec)
        self.assertIs(di[0], rec)

    def test_a_point_the_ground_has_too_stays(self):
        # (a crossing's hump, a kerb: both measurements of the ground rise with it)
        hump = lambda x: track(x) + (1.0 if x == 50 else 0.0)  # noqa: E731
        self.assertEqual(run([], [record(1, range(0, 101, 10), z=hump)], flat(-.19, hump), flat(-.09, hump))[2], [])

    def test_one_ground_alone_rejects_nothing(self):
        # (track raised since the lidar's flight; a deck the bare-earth lidar has cut away)
        hump = lambda x: track(x) + (1.0 if x == 50 else 0.0)  # noqa: E731
        rec = record(1, range(0, 101, 10), z=hump)
        self.assertEqual(run([], [rec], LIDAR, flat(-.09, hump))[2], [])
        self.assertEqual(run([], [rec], flat(-.19, hump), SURFACE)[2], [])

    def test_a_ground_without_a_height_there_rejects_nothing(self):
        rec = record(1, range(0, 101, 10), {50: 1.0})
        self.assertEqual(run([], [rec], LIDAR, lambda xs, ys: [float('nan')] * len(xs))[2], [])

    def test_a_dip_a_track_can_have_stays(self):
        # (an underpass with sparse vertices: 24 m either side, 0.55 m under their line, a bend of 524 m, while the lidar
        # has the ground over it and the surface model the deck)
        rec = record(1, (0, 24, 48, 72, 96), {48: -0.55})
        self.assertEqual(run([], [rec])[2], [])
        self.assertEqual(len(run([], [record(1, (0, 24, 48, 72, 96), {48: -0.65})])[2]), 1)

    def test_a_bridge_and_a_tunnel_stay(self):
        # (its vertices either side are off the ground too: the ramp over a deck the lidar lacks, the tube under a hill)
        for way in (1, -1):
            z = lambda x, way=way: track(x) + way * max(0, 6 - abs(x - 50) / 5)  # noqa: E731
            self.assertEqual(run([], [record(1, range(0, 101, 10), z=z)])[2], [], way)

    def test_the_points_beside_a_wrong_one_stay(self):
        # (3 m too high: the next points stand 1.5 m under the line through it)
        out = run([], [record(1, range(0, 101, 10), {50: 3.0})])[2]
        self.assertEqual([w['vertex'] for w in out], [5])

    def test_two_records_that_meet_at_the_wrong_point(self):
        a, b = record(1, range(0, 51, 10), {50: 1.0}), record(2, range(50, 101, 10), {50: 1.0})
        for recs in ([a, b], [a, {**b, 'coords': b['coords'][::-1]}]):
            _, archive, out = run([], recs)
            self.assertEqual([w['id'] for w in out], [1, 2])
            self.assertTrue(all(abs(z - track(x)) < 1e-9 for r in archive for x, _, z in r['coords']))

    def test_a_records_end_with_nothing_after_it_stays(self):
        self.assertEqual(run([], [record(1, range(0, 51, 10), {50: 1.0})])[2], [])

    def test_a_doubled_vertex_is_no_neighbour(self):
        out = run([], [record(1, (0, 10, 20, 20.2, 30, 40), {20: 1.0, 20.2: 1.0})])[2]
        self.assertEqual([w['vertex'] for w in out], [2, 3])


    def test_a_ground_rebuilt_since_the_lidar_judges_nothing(self):
        # (the depot Hostivař: the record of 2024 lies 0.5 m over the lidar of 2023 all along, the surface model with it)
        recs = [record(1, range(0, 101, 10), {50: -0.75})]
        self.assertEqual(run([], recs, ground=flat(-0.5))[2], [])
        self.assertEqual(len(run([], recs, ground=flat(-0.4))[2]), 1)


class Hung(unittest.TestCase):
    def nadrazni(self):
        """The archive's record with one vertex 1 m too high, DI's two records cut there, straight to its height."""
        archive = record(7, range(0, 101, 10), {50: 1.0})
        c = archive['coords']
        return [{'id': 'a', 'attrs': {}, 'coords': straight(c[1], c[5])}, {'id': 'b', 'attrs': {}, 'coords': straight(c[5], c[7])}], [archive]

    def test_dis_straight_ramps_to_the_wrong_point_are_left_out(self):
        di, archive, out = run(*self.nadrazni())
        self.assertEqual([(w['dataset'], w.get('repeats')) for w in out], [('archive', None), ('di', 7), ('di', 7)])
        for rec, end in ((di[0], 0), (di[1], -1)):
            has = [k for k, v in enumerate(rec['coords']) if v[2] is not None]
            self.assertEqual(has, [end % len(rec['coords'])])  # (its other end is a height of its own)
        self.assertEqual(sum(w['heights'] for w in out[1:]), sum(len(r['coords']) - 1 for r in di))
        self.assertAlmostEqual(archive[0]['coords'][5][2], track(50))

    def test_only_as_far_as_it_runs_straight(self):
        di, archive = self.nadrazni()
        bend = straight((-20.0, 0.0, track(-20)), di[0]['coords'][0])
        di[0]['coords'] = bend[:-1] + di[0]['coords']
        got = run(di, archive)[0][0]['coords']
        self.assertTrue(all((z is not None) == (x <= 10) for x, _, z in got), got)

    def test_on_while_it_stands_off_the_archive_the_wrong_points_way(self):
        # (Nádražní's records bend: 5 cm out of straight halfway, the last vertices back on the incline)
        di, archive = self.nadrazni()
        di[0]['coords'] = [(x, y, z - 0.06 * math.sin(math.pi * (x - 10) / 40)) for x, y, z in di[0]['coords']]
        got = run(di, archive)[0][0]['coords']
        left = [(x, z - track(x)) for x, _, z in got if z is not None]
        self.assertTrue(left and all(off <= hv.RAMP_OFF for _, off in left), left)
        self.assertLess(max(x for x, _ in left), 20)

    def test_dis_own_lone_vertex_goes_alone(self):
        di, _, out = run([record('d', range(0, 101, 10), {50: 1.0})], [])
        self.assertEqual([k for k, v in enumerate(di[0]['coords']) if v[2] is None], [5])
        self.assertEqual((out[0]['dataset'], out[0]['heights']), ('di', 1))

    def test_a_di_height_of_its_own_at_the_wrong_point_stays(self):
        # (DI measured anew: the archive's fault is not its fault)
        di = [record('d', range(0, 101, 10))]
        got, _, out = run(di, [record(1, range(0, 101, 10), {50: 1.0})])
        self.assertIs(got[0], di[0])
        self.assertEqual([w['dataset'] for w in out], ['archive'])


class Staged(unittest.TestCase):
    def test_the_staging_takes_the_archive_where_dis_ramp_was(self):
        """At Nádražní's shape the staged heights follow the incline; without the rule they stand up to 1 m over it."""
        from dtmp_tracks import Segments, samples
        from track_heights import HeightGuard

        def heights(di, archive):
            old, out = Segments(archive), []
            for r in samples(Segments(di), None):
                match = old.match(r['x'], r['y'], r['ux'], r['uy'], details=True)
                d = HeightGuard().choose({'id': r['id'], 'z': r['z']}, match, r['x'], r['y'], terrain=track(r['x']) - .19)
                out.append((d['z'] - track(r['x']), d['height_source']['dataset']))
            return out
        di, archive = Hung().nadrazni()
        self.assertGreater(max(off for off, _ in heights(di, archive)), 0.9)
        after = heights(*run(di, archive)[:2])
        self.assertLess(max(abs(off) for off, _ in after), 1e-6)
        self.assertEqual({src for _, src in after}, {'archive'})


if __name__ == '__main__':
    unittest.main()
