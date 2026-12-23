# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check the railway report's reading and measures on small cases (#65).

    python -P -E tools/test_railway_report.py
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

import numpy as np
import shapely
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent))
import railway_report as rr
from test_dtm_di import jvf_package


def rec(*coords, day='2025-02-07', year='2020', name='r'):
    return {'id': name, 'coords': list(coords), 'attrs': {'DatumVkladu': day + 'T10:00', 'RokGeodetickehoPorizeni': year}, 'sources': []}


class Report(unittest.TestCase):
    def test_a_record_in_two_packages_is_kept_once(self):
        """In both JVF versions, the railway's layer and not the trams'."""
        same = ('7', '-742806 -1043024 200.0 -742706 -1043024 201.0')
        with tempfile.TemporaryDirectory() as tmp:
            raw, entries = Path(tmp), []
            for code, version, tracks in (('1', '1.4.3', [same]), ('2', '1.5.0.2', [same, ('8', '-742806 -1043004 200 -742806 -1042954 200')])):
                path = jvf_package(raw / f'{code}.zip', version, tracks)
                with zipfile.ZipFile(path) as z:
                    xml = z.read('DI.jvf.xml').decode('utf-8')
                with zipfile.ZipFile(path, 'w') as z:
                    z.writestr('DI.jvf.xml', xml.replace('OsaKolejeTramvajoveDrahy', rr.LAYER))
                entries.append({'code': code, 'name': code, 'state': '2026-11-30T00:00', 'file': path.name})
            (raw / 'provenance.json').write_text(json.dumps({'packages': entries}), encoding='utf-8')
            recs, per = rr.tracks(raw)
        self.assertEqual([r['id'] for r in recs], ['7', '8'])
        self.assertEqual(recs[0]['coords'], [(0.0, 0.0, 200.0), (100.0, 0.0, 201.0)])
        self.assertEqual([(p['records'], round(p['km'], 3)) for p in per.values()], [(1, 0.1), (2, 0.15)])

    def test_missing_counts_the_metres_away_from_every_track(self):
        track = [LineString([(0, 0), (60, 0)])]
        gone = rr.missing([LineString([(0, 1), (100, 1)]), LineString([(0, 4.5), (60, 4.5)]), LineString()], track)
        self.assertAlmostEqual(gone[0], 38, delta=2)   # (3 m past the end is still near it)
        self.assertAlmostEqual(gone[1], 60)            # the neighbouring track
        self.assertEqual(gone[2], 0.0)

    def test_a_copy_is_counted_and_a_switch_leg_is_not(self):
        old = LineString([(0, 0), (500, 0)])
        again = LineString([(100, 0.05), (300, 0.05)])
        leg = LineString([(400, 0), (433, 1.8)])
        self.assertAlmostEqual(rr.copied([again, old, leg]), 200)
        self.assertEqual(rr.copied([old, leg, LineString([(0, 4), (500, 4)])]), 0.0)

    def test_of_two_copies_the_later_entry_stays(self):
        old = rec((0, 0, 200), (500, 0, 200), name='1')
        again = rec((100, 0.2, 200), (300, 0.2, 200), day='2026-04-01', name='2')
        beside = rec((0, 4, 200), (500, 4, 200), day='2026-04-01', name='3')
        left = rr.newest([old, again, beside])
        self.assertEqual([r['id'] for r, _ in left], ['1', '1', '2', '3'])
        self.assertAlmostEqual(left[0][1].length + left[1][1].length, 300, delta=4)
        same = [rec((0, 0, 200), (50, 0, 200), year=y, name=n) for y, n in (('2019', '9'), ('2021', '4'), ('', '5'))]
        self.assertEqual([r['id'] for r, _ in rr.newest(same)], ['4'])   # (one day of entry: the later survey)

    def test_a_step_between_two_records_of_one_entry_is_counted(self):
        a, b = rec((0, 0, 200), (50, 0, 200)), rec((50.1, 0, 204), (90, 0, 204))
        c = rec((90, 0, 204.1), (120, 0, 204.1))
        self.assertEqual(rr.steps([a, b, c]), {'2025-02': [2, 1]})
        self.assertEqual(rr.steps([a, rec((50, 0, 209), (90, 0, 209), day='2026-04-01')]), {})

    def test_heights_far_from_the_terrain_are_found(self):
        flat = [rec((0, 0, 200.2), (1000, 0, 200.2)), rec((0, 50, 194.0), (100, 50, 194.0)), rec((0, 90, 210.0), (100, 90, 210.0))]
        bridge = shapely.box(-10, 80, 110, 100)
        km, mid, off = rr.off_terrain(flat, lambda x, y: np.full(len(x), 200.0), bridge)
        self.assertAlmostEqual(km, 1.1)
        self.assertAlmostEqual(mid, 0.2)
        self.assertAlmostEqual(off, 0.1)
        rows = rr.batches(flat + [rec((0, 200, 200.2), (100, 200, 200.2), day='2026-04-01')], lambda x, y: np.full(len(x), 200.0), bridge, mid)
        self.assertEqual([(k, b['records'], round(b['off_terrain_km'], 2)) for k, b in rows.items()], [('2025-02', 3, 0.1), ('2026-04', 1, 0.0)])

    def test_a_crossing_says_which_track_is_on_top(self):
        edges = [LineString([(50, -50), (50, 50)]), LineString([(500, -50), (500, 50)])]
        rail = [rec((0, 0, 205.0), (100, 0, 206.0)), rec((0, 4, 205.3), (100, 4, 206.3)), rec((400, 0, 190.0), (600, 0, 190.0))]
        found = rr.crossings(rail, edges, lambda e, s: 200.0)
        self.assertEqual([(c['tracks'], c['over']) for c in found], [(1, [-10.0, -10.0]), (2, [5.5, 5.8])])
        self.assertEqual(rr.crossings(rail[:1], edges[1:], lambda e, s: 200.0), [])

    def test_the_newest_listed_package_gives_the_size(self):
        rows = [{'formats': [{'format': 'JVF', 'obec_kod': '1', 'platnost': d + 'T00:00', 'velikost': v}
                             for d, v in (('2026-11-30', '12'), ('2026-09-30', '9'))] +
                            [{'format': 'GPKG', 'obec_kod': '1', 'platnost': '2026-12-31T00:00', 'velikost': '1'}]}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'index.json'
            for data in (rows, {'downloads': rows}):
                path.write_text(json.dumps(data), encoding='utf-8')
                self.assertEqual(rr.sizes(path), {'1': ('2026-11-30', 12)})


if __name__ == '__main__':
    unittest.main()
