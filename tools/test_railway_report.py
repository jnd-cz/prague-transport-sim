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


def rec(*coords):
    return {'id': 'r', 'coords': list(coords), 'attrs': {}, 'sources': []}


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

    def test_heights_far_from_the_terrain_are_found(self):
        flat = [rec((0, 0, 200.2), (1000, 0, 200.2)), rec((0, 50, 194.0), (100, 50, 194.0)), rec((0, 90, 210.0), (100, 90, 210.0))]
        bridge = shapely.box(-10, 80, 110, 100)
        km, mid, off = rr.off_terrain(flat, lambda x, y: np.full(len(x), 200.0), bridge)
        self.assertAlmostEqual(km, 1.1)
        self.assertAlmostEqual(mid, 0.2)
        self.assertAlmostEqual(off, 0.1)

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
