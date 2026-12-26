# SPDX-License-Identifier: AGPL-3.0-or-later
"""Height-import guard regressions: python -P -E tools/test_track_heights.py."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import math
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch

from shapely.geometry import LineString, Point, box

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dtmp_tracks import Segments, ROOT, di_data, archive_data, surface_evidence
import dtmp_tracks as research
import height_vertices
from track_heights import HeightGuard
import import_track_heights as stage
from track_decks import Decks, load_decks

# the city frame's transformation grid is in the snapshot (raw/proj/): tests that convert coordinates
# skip without it (a checkout with data/ only, CI)
HAS_GRID = (ROOT / 'raw/proj/cz_cuzk_table_-y-x_3_v1710.tif').exists()


def path(identity, z, y=0):
    return {'id': identity, 'coords': [(0, y, z), (10, y, z)], 'attrs': {}, 'sources': []}


def match(*paths):
    return Segments(paths).match(5, 0, 1, 0, details=True)


def evidence(z=200, **updates):
    return {'id': 'survey-1', 'di_id': 'di-1', 'xy': [5, 0], 'radius_m': .5,
            'kind': 'surface', 'level': 0, 'reviewed': True, 'z': z,
            'vertical_datum': 'Bpv', 'height_meaning': 'top_of_rail',
            'source': {'dataset': 'independent-survey', 'record': 'point-1', 'date': '2026-09-01'}, **updates}


class Guard(unittest.TestCase):
    def test_repeated_di_geometry_keeps_each_packages_attributes_and_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            entries = []
            for code, quality in [('500054', '2'), ('500089', '3')]:
                name = code + '.zip'
                xml = f'''<obj:JVFDTM xmlns:obj="objtyp" xmlns:r="track" xmlns:atr="atr"
                    xmlns:di="dopinf" xmlns:gml="http://www.opengis.net/gml/3.2">
                    <di:ObvodDatoveSady><gml:Polygon><gml:posList>0 0 10 0 10 10 0 0</gml:posList>
                    </gml:Polygon></di:ObvodDatoveSady><obj:OsaKolejeTramvajoveDrahy><r:ZaznamObjektu>
                    <atr:ID>same</atr:ID><atr:TridaPresnostiVyska>{quality}</atr:TridaPresnostiVyska>
                    <gml:LineString srsName="EPSG:5514" srsDimension="3"><gml:posList>0 0 200 10 0 200</gml:posList>
                    </gml:LineString></r:ZaznamObjektu></obj:OsaKolejeTramvajoveDrahy></obj:JVFDTM>'''
                with zipfile.ZipFile(folder / name, 'w') as z:
                    z.writestr('DI.xml', xml)
                entries.append({'code':code, 'file':name, 'state':'2026-09-30',
                                'sha256':hashlib.sha256((folder/name).read_bytes()).hexdigest()})
            (folder / 'provenance.json').write_text(json.dumps({'packages':entries}), encoding='utf-8')
            with patch.object(research, 'DI', folder):
                _, paths = di_data()
        self.assertEqual(len(paths), 1)
        self.assertEqual([s['attributes']['TridaPresnostiVyska'] for s in paths[0]['sources']], ['2','3'])
        self.assertEqual([s['file'] for s in paths[0]['sources']], ['500054.zip','500089.zip'])

    def test_trojsky_di_wins_and_archive_disagreement_remains_flagged(self):
        di = {'id': '1000413716080', 'z': 194.398, 'attrs': {'UrovenUmisteniObjektuDI': '0'}}
        m = match(path(5168282, 180.412, .137))
        result = HeightGuard().choose(di, m, 5, 0, structure_hint=True)
        self.assertEqual(result['z'], 194.398)
        self.assertEqual(result['height_source']['dataset'], 'di')
        self.assertIn('di_archive_height_disagreement', result['review_flags'])
        self.assertEqual(result['candidates'][1]['id'], 5168282)

    def test_reviewed_deck_level_supports_di_and_preserves_archive_disagreement(self):
        e = evidence(194.45, di_id='1000413716080', kind='deck', level=1)
        result = HeightGuard([e]).choose({'id': e['di_id'], 'z': 194.398},
            match(path(5168282, 180.412, .137)), 5, 0, structure_hint=True)
        self.assertEqual(result['height_source'], {'dataset': 'di', 'id': e['di_id']})
        self.assertEqual(result['z'], 194.398)
        self.assertIn('di_archive_height_disagreement', result['review_flags'])
        self.assertEqual(result['evidence_ids'], [e['id']])

    def test_ordinary_agreeing_surface_preserves_geometry_and_separate_height_source(self):
        di, m = {'id': 'di-1', 'z': 200.05}, match(path(1, 200))
        original = deepcopy((di, m))
        result = HeightGuard().choose(di, m, 5, 0)
        self.assertEqual(result['z'], 200.05)
        self.assertEqual(result['height_source']['dataset'], 'di')
        self.assertEqual((di, m), original)

    def test_archive_fills_missing_di_but_never_overrides_numeric_di(self):
        for z in (None, 0, 224.93):
            result = HeightGuard([evidence()]).choose({'id': 'di-1', 'z': z}, match(path(1, 200)), 5, 0)
            self.assertEqual(result['z'], 224.93 if z==224.93 else 200)
            self.assertEqual(result['height_source']['dataset'], 'di' if z==224.93 else 'archive')

    def test_ordinary_surface_archive_fills_without_a_reviewed_point(self):
        result = HeightGuard().choose({'id': 'di-1', 'z': None}, match(path(1, 200)), 5, 0)
        self.assertEqual(result['status'], 'selected')
        self.assertEqual(result['z'], 200)
        self.assertEqual(result['height_source']['dataset'], 'archive')

    def test_terrain_holds_an_archive_height_nothing_else_confirms(self):
        # Malovanka (#190): one archive record 83 m above the street, with neither DI nor a survey there
        held = HeightGuard().choose({'id': 'di-1', 'z': None}, match(path(1, 354.6)), 5, 0, terrain=271.2)
        self.assertEqual(held['status'], 'review')
        self.assertIn('archive_terrain_height_disagreement', held['review_flags'])
        self.assertEqual(held['terrain_z'], 271.2)
        kept = HeightGuard().choose({'id': 'di-1', 'z': None}, match(path(1, 200.4)), 5, 0, terrain=199.6)
        self.assertEqual((kept['status'], kept['z']), ('selected', 200.4))
        self.assertNotIn('archive_terrain_height_disagreement', kept['review_flags'])

    def test_a_terrain_hold_spreads_to_neighbours_still_half_a_metre_off(self):
        # Troja (#190): a wrong record held at 4 m off, its remnant at 0.94 m would survive the 1 m limit alone
        guard, rows = HeightGuard(), []
        for i, z in enumerate((271.1, 271.94, 275.0, 271.7, 271.3)):
            choice = ({'id': 'di-1', 'z': None}, match(path(1, z)), 5 * i, 0, False, (), False, None, 271.0)
            rows.append({'x': 5 * i, 'y': 0, 'choice': choice, 'decision': guard.choose(*choice)})
        held = [r['decision']['status'] for r in stage.extend_holds(rows, guard)]
        self.assertEqual(held, ['selected', 'review', 'review', 'review', 'selected'])

    @unittest.skipUnless(HAS_GRID, 'fetch the snapshot: raw/proj/')
    def test_the_users_libensky_most_holds_its_eastern_approach_as_a_structure(self):
        from geo import Frame
        mask, ids = stage.truth_structures(ROOT, box(0, 0, 0, 0), [])
        self.assertIn('truth:libensky-most-east', ids)
        frame = Frame()
        deck = frame.xy(50.10347, 14.46767)     # archive 184.0 m on the ground under the demolished section
        palmovka = frame.xy(50.10352, 14.47100)  # at grade
        self.assertTrue(mask.intersects(Point(float(deck[0]), float(deck[1]))))
        self.assertFalse(mask.intersects(Point(float(palmovka[0]), float(palmovka[1]))))

    @unittest.skipUnless(HAS_GRID, 'fetch the snapshot: raw/proj/')
    def test_a_users_structure_matches_once_the_sources_map_it(self):
        # #670: the share of its line from 'from' to 'to' that OSM, Mosty 3D or the survey's decks cover
        from geo import Frame
        frame = Frame()
        a, b = frame.xy(50.10347, 14.46767), frame.xy(50.10352, 14.47100)
        a, b = (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data').mkdir()
            (root / 'data/truth.json').write_text(json.dumps({'trackHeights': {'structures': [
                {'id': 'span', 'from': [50.10347, 14.46767], 'to': [50.10352, 14.47100]}]}}), encoding='utf-8')
            length = math.dist(a, b)
            for share, state in ((0.95, 'matches'), (0.5, 'holds'), (0.0, 'holds')):
                mapped = LineString([a, (a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share)]).buffer(1) if share else box(0, 0, 0, 0)
                f = stage.structure_states(root, mapped)
                self.assertEqual((f[0]['id'], f[0]['state']), ('span', state), share)
                self.assertAlmostEqual(f[0]['cover'], share, delta=1.5 / length + 0.01)
            self.assertEqual(stage.structure_states(Path(tmp) / 'none', box(0, 0, 1, 1)), [])

    def test_terrain_never_judges_numeric_di_or_a_flagged_structure(self):
        di = HeightGuard().choose({'id': 'di-1', 'z': 192.7}, match(path(1, 192.7)), 5, 0, terrain=180.4)
        self.assertEqual((di['status'], di['z']), ('selected', 192.7))
        bridge = HeightGuard().choose({'id': 'di-1', 'z': None}, match(path(1, 192.7)), 5, 0, True, terrain=180.4)
        for result in (di, bridge):
            self.assertNotIn('archive_terrain_height_disagreement', result['review_flags'])

    def test_ambiguous_levels_need_local_level_evidence(self):
        m = match(path(1, 200), path(2, 205, .1))
        self.assertEqual(m['status'], 'ambiguous')
        self.assertIsNone(HeightGuard().choose({'id': 'di-1', 'z': None}, m, 5, 0)['z'])
        result = HeightGuard([evidence(205, level=1, kind='deck')]).choose({'id': 'di-1', 'z': None}, m, 5, 0)
        self.assertEqual(result['height_source'], {'dataset': 'archive', 'id': 2})
        conflicting = [evidence(), evidence(205, id='survey-2', level=1, kind='deck')]
        self.assertIn('conflicting_level_evidence', HeightGuard(conflicting).choose(
            {'id': 'di-1', 'z': None}, m, 5, 0)['review_flags'])

    def test_nearest_missing_z_is_not_replaced_by_a_farther_numeric_track(self):
        m = match(path(1, 0), path(2, 200, .1))
        result = HeightGuard([evidence()]).choose({'id': 'di-1', 'z': None}, m, 5, 0)
        self.assertIsNone(result['z'])
        self.assertIn('nearest_archive_missing_z', result['review_flags'])
        self.assertEqual([(c['id'],c['excluded']) for c in result['candidates']],
                         [(1,'missing_z'), (2,'nearest_archive_missing_z')])

    def test_disagreement_record_is_flagged_even_where_current_z_is_missing(self):
        result = HeightGuard(conflicts=[1]).choose({'id': 'di-1', 'z': None}, match(path(1, 200)), 5, 0)
        self.assertIsNone(result['z'])
        self.assertIn('known_archive_disagreement', result['review_flags'])

    def test_obsolete_and_uncertain_alignments_cannot_be_selected(self):
        m = match(path(1, 200))
        for dataset, identity, status in [('archive', 1, 'obsolete'), ('di', 'di-1', 'obsolete'), ('di', 'di-1', 'uncertain')]:
            review = {'dataset': dataset, 'id': identity, 'status': status, 'source': 'reviewed reconstruction plan'}
            result = HeightGuard([evidence()], [review]).choose({'id': 'di-1', 'z': None}, m, 5, 0)
            self.assertIsNone(result['z'])
            self.assertIn(f'{dataset}_{status}_alignment', result['review_flags'])

    def test_evidence_cannot_be_reused_for_another_track_or_location(self):
        for e in (evidence(di_id='other'), evidence(xy=[7, 0])):
            result = HeightGuard([e], conflicts=[1]).choose({'id': 'di-1', 'z': None}, match(path(1, 200)), 5, 0)
            self.assertIsNone(result['z'])

    def test_structure_buffer_cannot_overrule_reviewed_surface_level(self):
        result = HeightGuard([evidence()]).choose({'id': 'di-1', 'z': None},
            match(path(1, 200)), 5, 0, structure_hint=True)
        self.assertEqual(result['z'], 200)
        self.assertEqual(result['confidence'], 'reviewed_level_match')

    def test_raw_deck_diagnostic_datum_or_unreviewed_evidence_cannot_approve_z(self):
        for e in (evidence(height_meaning='deck_surface'), evidence(vertical_datum='unknown'),
                  evidence(reviewed=False), evidence(source={'dataset':'compiled-zps','record':'vertex','date':'2026-09-30'})):
            with self.assertRaises(ValueError):
                HeightGuard([e])

    def test_short_large_disagreements_are_not_lost_below_the_ten_metre_screen(self):
        rows = [{'z': 214, 'weight': 1, 'archive': match(path(1, 200))}]
        self.assertEqual(stage.conflict_records(rows), {'1'})

    def test_staging_keeps_di_xy_raw_z_provenance_and_does_not_add_archive_only_geometry(self):
        hump = {**path(98, 200), 'coords': [(x, 30, 201 if x == 60 else 200) for x in (0, 20, 40, 60, 80, 100, 120)]}
        di, archived = path('di-1', 0), [path(1, 200), path(99, 250, 20), hump]
        di['sources'] = [{'file': 'DI.zip', 'sha256': 'hash', 'state': '2026-09-30'}]
        original = deepcopy(di)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'snapshots').mkdir()
            (root / 'snapshots/CURRENT').write_text('test')
            with (
                patch.multiple(
                    stage,
                    ROOT=root,
                    di_data=lambda: ([{'polygon': box(-1, -1, 11, 1)}], [di]),
                    archive_data=lambda: ({'acquired': '2026-10-30'}, {}, archived),
                    structure_mask=lambda **kw: (box(50, 50, 60, 60), [], box(50, 50, 60, 60)),
                    load_line=lambda n: {'path': [[0, 0], [10, 0]]},
                    load_decks=lambda root: Decks([]),
                    load_context=lambda decks: __import__('track_context').TrackContext(),
                    surface_evidence=lambda rows: None,
                    height_vertices=ground_at(200),
                    Terrain=lambda: lambda xs, ys: [None]*len(xs),
                    bridge_structures=lambda structures, ids, *rest: (structures, ids, [], None),
                ),
                redirect_stdout(io.StringIO()),
            ):
                result = stage.stage({})
        self.assertEqual([(w['id'], w['z']) for w in result['rejected_vertices']], [(98, 201)])  # (#1510)
        self.assertEqual(di, original)
        self.assertEqual(len(result['geometry']), 1)
        self.assertEqual(result['geometry'][0]['xy'], [(0, 0), (10, 0)])
        self.assertEqual(result['geometry'][0]['raw_z'], [0, 0])
        self.assertEqual(result['geometry'][0]['sources'], di['sources'])
        self.assertTrue(
            all(
                r['z'] == 200 and r['height_source']['dataset'] == 'archive' for r in result['height_samples']
            )
        )
        self.assertTrue(
            all(
                'record' in r['height_source'] and 'date' in r['height_source']
                for r in result['height_samples']
            )
        )
        self.assertEqual(result['overall']['selected_by_source_m'], {'di': 0, 'archive': 10, 'deck': 0})
        self.assertEqual(len(result['lines']), 5)

    def test_route_coverage_matches_archive_to_di_heading_not_route_heading(self):
        dy = math.tan(math.radians(14))
        di = {'id': 'di-1', 'coords': [(-1, -dy, 0), (1, dy, 0)], 'attrs': {}, 'sources': []}
        archived = {'id': 1, 'coords': [(-1, dy, 200), (1, -dy, 200)], 'attrs': {}, 'sources': []}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'snapshots').mkdir()
            (root / 'snapshots/CURRENT').write_text('test')
            with (
                patch.multiple(
                    stage,
                    ROOT=root,
                    di_data=lambda: ([{'polygon': box(-2, -2, 2, 2)}], [di]),
                    archive_data=lambda: ({'acquired': '2026-10-30'}, {}, [archived]),
                    structure_mask=lambda **kw: (box(50, 50, 60, 60), [], box(50, 50, 60, 60)),
                    load_line=lambda n: {'path': [[-1, 0], [1, 0]]},
                    load_decks=lambda root: Decks([]),
                    load_context=lambda decks: __import__('track_context').TrackContext(),
                    surface_evidence=lambda rows: None,
                    height_vertices=ground_at(200),
                    Terrain=lambda: lambda xs, ys: [None]*len(xs),
                    bridge_structures=lambda structures, ids, *rest: (structures, ids, [], None),
                ),
                redirect_stdout(io.StringIO()),
            ):
                result = stage.stage({})
        self.assertTrue(all(r['selected_by_source_m']['archive'] == 0 for r in result['lines']))


def ground_at(z):
    """The rule of tools/height_vertices.py over a level ground in place of the pinned rasters (raw/ is not in CI)."""
    flat = lambda xs, ys: [z]*len(xs)  # noqa: E731
    return SimpleNamespace(settled=height_vertices.settled, told=height_vertices.told, grounds=lambda: (flat, flat))


def deck_record(identity='deck-1', z=200):
    return {'id':identity, 'ring':[(0,-2,z),(10,-2,z),(10,2,z),(0,2,z)], 'level':1,
            'source':{'record':identity,'date':'2026-09-30','file':'fixture.gpkg','sha256':'fixture'}}


def offset_fact(value=.2, **updates):
    return {'id':'offset-1','metres':value,'scope':'all','source':'test fixture','date':'2026-10-30',**updates}


class Workers(unittest.TestCase):
    def test_samples_decided_in_workers_as_here(self):
        """decide's samples shared out to worker processes (#516): each sample's surfaces, construction and decision as
        this process decides them, in order."""
        decks = Decks([deck_record(), deck_record('deck-2', 203)], [offset_fact()])
        context = __import__('track_context').TrackContext()
        guard = HeightGuard([evidence(kind='deck', level=1)])
        archived = match(path(1, 200), path(2, 201, .1))
        todo = [(x / 7, (k % 5 - 2) / 2, 'di-1', None if k % 3 else 200.0 + k / 100, 1.0, 0.0, archived, bool(k % 2),
                 k % 4 == 0, 199.0 + k / 50) for k, x in enumerate(range(0, 70))]
        current = Segments([path('di-1', 200), path('di-2', 0, .5)])
        archive = Segments([path(1, 200), path(2, 201, .1), path(3, 205, 1.2)])
        at = [(x / 7, (k % 7 - 3) * .5, 1.0 if k % 3 else -1.0, 0.0) for k, x in enumerate(range(0, 70))]
        here = (stage._decide_all(todo, decks, context, guard), stage._archive_matches(at, archive),
                stage._hits(at, current, archive))
        with patch.object(stage, 'CHUNK', 9), stage._pool(decks, context, current, archive) as pool:
            there = (stage._decide_all(todo, decks, context, guard, pool), stage._archive_matches(at, archive, pool),
                     [h for part in pool.map(stage._hits, stage._chunks(at)) for h in part])
        self.assertEqual(there, here)
        self.assertGreater(len({json.dumps(d, sort_keys=True, default=str) for _, _, d in here[0]}), 3)
        self.assertGreater(len({m['status'] for m in here[1]}), 1)
        self.assertGreater(sum(t is not None for _, t, _ in here[2]), 10)


class DeckFallback(unittest.TestCase):
    def test_independent_rail_observation_can_resolve_an_unclassified_deck(self):
        decks = Decks([deck_record()],[offset_fact(0)])
        result = HeightGuard([evidence(kind='deck',level=1)]).choose(
            {'id':'di-1','z':None},match(),5,0,structure_hint=True,decks=decks.candidates(5,0,'di-1'))
        self.assertEqual(result['z'],200)
        self.assertEqual(result['confidence'],'reviewed_level_match')

    def choose(self, decks, archived=(), di_z=None):
        return HeightGuard().choose({'id':'di-1','z':di_z}, match(*archived),5,0,
                                    structure_hint=True,decks=decks.candidates(5,0,'di-1'),
                                    construction={'kind':'paved'})

    def test_deck_only_uses_survey_height_plus_fact_and_keeps_provenance(self):
        result = self.choose(Decks([deck_record()],[offset_fact()]))
        self.assertAlmostEqual(result['z'],200.2)
        self.assertEqual(result['height_source']['dataset'],'deck')
        self.assertEqual(result['height_source']['record'],'deck-1')
        self.assertEqual(result['height_source']['rail_above_deck_m'],.2)
        self.assertEqual(result['height_source']['offset_fact_ids'],['offset-1'])

    def test_archive_has_priority_when_it_agrees_with_the_deck(self):
        result = self.choose(Decks([deck_record()],[offset_fact(0)]),[path(1,200)])
        self.assertEqual(result['height_source']['dataset'],'archive')

    def test_archive_only_structure_contradicted_by_deck_is_not_selected(self):
        result = self.choose(Decks([deck_record(z=214)],[offset_fact(0)]),[path(1,200)])
        self.assertIsNone(result['z'])
        self.assertIn('archive_deck_height_disagreement',result['review_flags'])
        self.assertEqual({c['dataset'] for c in result['candidates']},{'archive','deck'})

    def test_numeric_di_wins_even_when_archive_and_deck_disagree(self):
        result = self.choose(Decks([deck_record(z=214)],[offset_fact(0)]),[path(1,200)],di_z=215)
        self.assertEqual(result['z'],215)
        self.assertEqual(result['height_source']['dataset'],'di')
        self.assertIn('archive_deck_height_disagreement',result['review_flags'])

    def test_several_deck_levels_stay_ambiguous(self):
        result = self.choose(Decks([deck_record('lower',200),deck_record('upper',210)],[offset_fact(0)]))
        self.assertIsNone(result['z'])
        self.assertIn('ambiguous_deck_levels',result['review_flags'])

    def test_missing_or_conflicting_offset_facts_are_not_guessed(self):
        for facts, flag in [([], 'deck_rail_offset_missing'),
                            ([offset_fact(0),offset_fact(.2,id='offset-2')], 'ambiguous_rail_offset_facts')]:
            result = self.choose(Decks([deck_record()],facts))
            self.assertIsNone(result['z'])
            self.assertIn(flag,result['review_flags'])

    def test_slope_is_interpolated_from_survey_vertices(self):
        record = deck_record()
        record['ring'] = [(0,-2,200),(10,-2,201),(10,2,201),(0,2,200)]
        result = self.choose(Decks([record],[offset_fact()]))
        self.assertAlmostEqual(result['z'],200.7)

    def test_nearby_deck_is_not_extrapolated_as_a_deck_only_fallback(self):
        decks = Decks([deck_record()],[offset_fact()])
        candidates = decks.candidates(5,3,'di-1')
        self.assertTrue(candidates)
        self.assertFalse(candidates[0]['inside'])
        result = HeightGuard().choose({'id':'di-1','z':None},match(),5,3,decks=candidates)
        self.assertIsNone(result['z'])

    def test_all_four_user_approved_style_facts_are_read_from_truth(self):
        facts = json.loads((ROOT/'data/truth.json').read_text(encoding='utf-8'))['trackHeights']['railAboveDeck']
        for style,value in [('embedded',0),('panels',0),('grass',.04),('ballast',.17)]:
            regions = [{'style':style,'polygon':box(-1,-3,11,3)}]
            result = self.choose(Decks([deck_record()],facts,regions))
            self.assertAlmostEqual(result['z'],200+value)
            self.assertEqual(result['height_source']['offset_fact_ids'],['rail-above-deck-'+style])
        default = self.choose(Decks([deck_record()],facts))
        self.assertEqual(default['z'],200)
        self.assertIn('track_style_defaulted_panels',default['review_flags'])

    def test_a_small_disagreement_does_not_blacklist_an_entire_archive_record(self):
        rows = [{'z':200.5,'weight':20,'archive':match(path(1,200))}]
        self.assertEqual(stage.conflict_records(rows),set())

    def test_all_surface_classes_check_archive_at_the_surveyed_track_level(self):
        for cls in ('tram', 'road', 'sidewalk', 'island', 'paved', 'green'):
            record = {**deck_record(z=214), 'class': cls}
            decks = Decks([deck_record('track-level', 214), record], [offset_fact(0)])
            result = self.choose(decks, [path(1, 200)])
            self.assertIsNone(result['z'], cls)
            flag = (
                'archive_deck_height_disagreement' if cls == 'deck' else 'archive_surface_height_disagreement'
            )
            self.assertIn(flag, result['review_flags'])

    def test_on_paved_track_the_survey_over_the_archive_wins_where_the_lidar_backs_it(self):
        # (#539, maintainer: Bělohorská's track does not sit lower, Plzeňská's about level with the road)
        road = {**deck_record('road', 200.2), 'class': 'road', 'level': 0}
        cands = Decks([road], [offset_fact(0)]).candidates(5, 0, 'di-1')
        choose = lambda arch, terrain, di=None: HeightGuard().choose(  # noqa: E731
            {'id': 'di-1', 'z': di}, match(path(1, arch)), 5, 0, decks=cands, construction={'kind': 'paved'},
            terrain=terrain)
        won = choose(200.0, 200.25)
        self.assertEqual((won['z'], won['height_source']['dataset'], won['confidence']),
                         (200.2, 'survey', 'surveyed_paved_surface_over_archive'))
        self.assertIn('archive_under_survey_and_terrain', won['review_flags'])
        self.assertEqual(choose(200.15, 200.3)['z'], 200.15)    # (the survey within 10 cm: the archive stays)
        self.assertEqual(choose(200.0, 200.05)['z'], 200.0)     # (the lidar under the survey: the archive stays)
        self.assertEqual(choose(200.0, 200.25, di=199.9)['z'], 199.9)   # (numeric DI is never replaced)

    def test_ground_road_and_water_under_bridge_never_validate_archived_ground_z(self):
        ground = {**deck_record('road-under', 180), 'class': 'road', 'level': 0}
        water = {**deck_record('river', 180), 'class': 'water', 'level': 0}
        track = {**deck_record('tram-on-bridge', 194), 'class': 'tram'}
        decks = Decks([track, ground, water], [offset_fact(0)])
        candidates = decks.candidates(5, 0, 'di-1', structure_hint=True)
        self.assertEqual([c['track_level'] for c in candidates], [1, 1, 1])
        self.assertEqual(candidates[1]['excluded'], 'survey_level_mismatch')
        self.assertEqual(candidates[2]['excluded'], 'non_track_surface')
        result = HeightGuard().choose(
            {'id': 'di-1', 'z': None}, match(path(1, 180)), 5, 0, structure_hint=True, decks=candidates,
            construction={'kind':'paved'}
        )
        self.assertIsNone(result['z'])
        self.assertIn('archive_surface_height_disagreement', result['review_flags'])

    def test_no_structure_level_proof_keeps_archive_for_review_even_if_ground_agrees(self):
        for cls in ('road', 'tram', 'water'):
            ground = {**deck_record('under', 180), 'class': cls, 'level': 0}
            decks = Decks([ground], [offset_fact(0)])
            candidates = decks.candidates(5, 0, 'di-1', structure_hint=True)
            result = HeightGuard().choose(
                {'id': 'di-1', 'z': None}, match(path(1, 180)), 5, 0, structure_hint=True, decks=candidates
            )
            self.assertIsNone(result['z'], cls)
            self.assertIn('structure_unverified', result['review_flags'])

    def test_nearby_wrong_level_surface_keeps_its_exclusion(self):
        record = {**deck_record('under', 180), 'class': 'road', 'level': 0}
        record['ring'] = [(x, y + 5, z) for x, y, z in record['ring']]
        decks = Decks([deck_record('bridge', 194), record], [offset_fact(0)])
        candidates = decks.candidates(5, 1.6, 'di-1', structure_hint=True)
        self.assertFalse(candidates[1]['inside'])
        result = HeightGuard().choose(
            {'id': 'di-1', 'z': None}, match(path(1, 180)), 5, 1.6, structure_hint=True, decks=candidates
        )
        self.assertEqual(result['candidates'][-1]['excluded'], 'survey_level_mismatch')
        self.assertIsNone(result['z'])

    def test_deck_above_covering_ground_tram_cannot_supply_that_tracks_level(self):
        ground = {**deck_record('ground-track', 180), 'class': 'tram', 'level': 0}
        decks = Decks([ground, deck_record('overhead', 194)], [offset_fact(0)])
        candidates = decks.candidates(5, 0, 'di-1', structure_hint=True)
        self.assertTrue(all(c['track_level'] is None for c in candidates))
        result = HeightGuard().choose(
            {'id': 'di-1', 'z': None}, match(path(1, 194)), 5, 0, structure_hint=True, decks=candidates
        )
        self.assertIsNone(result['z'])

    def test_roof_cannot_validate_track_height_even_with_the_same_level_code(self):
        track = {**deck_record('tram', 200), 'class': 'tram'}
        track['ring'] = [(x, y, None) for x, y, z in track['ring']]
        roof = {**deck_record('roof', 180), 'class': 'roof'}
        decks = Decks([track, roof], [offset_fact(0)])
        candidates = decks.candidates(5, 0, 'di-1', structure_hint=True)
        result = HeightGuard().choose(
            {'id': 'di-1', 'z': None}, match(path(1, 180)), 5, 0, structure_hint=True, decks=candidates
        )
        self.assertEqual(result['candidates'][-1]['excluded'], 'non_track_surface')
        self.assertIsNone(result['z'])

    def test_overlapping_tram_levels_stay_ambiguous_without_an_osm_structure_tag(self):
        lower = {**deck_record('lower', 180), 'class': 'tram', 'level': 0}
        upper = {**deck_record('upper', 194), 'class': 'tram', 'level': 1}
        decks = Decks([lower, upper], [offset_fact(0)])
        candidates = decks.candidates(5, 0, 'di-1')
        result = HeightGuard().choose({'id': 'di-1', 'z': None}, match(path(1, 180)), 5, 0, decks=candidates)
        self.assertIsNone(result['z'])
        self.assertIn('track_zps_level_unverified', result['review_flags'])

    def test_nonzero_road_level_without_track_anchor_is_not_assumed_to_be_ground(self):
        road = {**deck_record('upper-road', 194), 'class': 'road', 'level': 1}
        decks = Decks([road], [offset_fact(0)])
        candidates = decks.candidates(5, 0, 'di-1')
        result = HeightGuard().choose({'id': 'di-1', 'z': None}, match(path(1, 180)), 5, 0, decks=candidates)
        self.assertIsNone(result['z'])
        self.assertIn('track_zps_level_unverified', result['review_flags'])

    def test_tunnel_without_di_stays_on_hold_and_local_review_can_resolve_it(self):
        args = ({'id': 'di-1', 'z': None}, match(path(1, 200)), 5, 0)
        result = HeightGuard().choose(*args, tunnel_hint=True)
        self.assertIsNone(result['z'])
        self.assertIn('tunnel_unverified', result['review_flags'])
        reviewed = HeightGuard([evidence(kind='tunnel', level=-1)]).choose(*args, tunnel_hint=True)
        self.assertEqual(reviewed['z'], 200)
        self.assertIn('tunnel_unverified', reviewed['review_flags'])
        numeric = HeightGuard().choose({'id': 'di-1', 'z': 201}, args[1], 5, 0, tunnel_hint=True)
        self.assertEqual(numeric['z'], 201)

    def test_paved_tram_survey_can_validate_and_supply_missing_height(self):
        decks = Decks([{**deck_record(), 'class': 'tram'}], [offset_fact(0)])
        self.assertEqual(self.choose(decks, [path(1, 200)])['z'], 200)
        self.assertEqual(self.choose(decks)['z'], 200)
        self.assertEqual(self.choose(decks)['height_source']['dataset'], 'survey')

    def test_loader_discovers_new_lines_and_keeps_all_surface_classes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data').mkdir()
            (root / 'snapshots').mkdir()
            (root / 'data/MANIFEST.json').write_text(json.dumps({'snapshot': 'test', 'files': {}}))
            (root / 'snapshots/test.json').write_text(json.dumps({'groups': [
                {'name':'dtm','files':[{'path':'raw/dtm/provenance.json'}]}]}))
            (root / 'data/truth.json').write_text('{}')
            for line, cls in [(9, 'road'), (37, 'tram'), (123, 'water')]:
                record = deck_record()
                area = {'c': cls, 'l': 1, 'r': record['ring']}
                (root / f'data/line{line}.dtm.json').write_text(json.dumps({'areas': [area]}))
            decks = load_decks(root)
        self.assertEqual({r['class'] for r in decks.records}, {'road', 'tram', 'water'})
        self.assertEqual(len(decks.records), 3)

    @unittest.skipUnless(HAS_GRID, 'fetch the snapshot: raw/proj/')
    def test_structure_masks_distinguish_bridge_tunnel_covered_and_negative_layer(self):
        from geo import Frame

        lat, lon = Frame().ll(0, 0)
        geometry = [{'lat': float(lat), 'lon': float(lon)}, {'lat': float(lat) + 0.0001, 'lon': float(lon)}]
        ways = [
            {'id': i, 'tags': tags, 'geometry': geometry}
            for i, tags in enumerate(
                [{'bridge': 'yes'}, {'tunnel': 'yes'}, {'covered': 'yes'}, {'layer': '-1'}]
            )
        ]
        with patch('osm_local.ways', return_value=ways):
            all_mask, ids, tunnel_mask = research.structure_mask(separate_tunnels=True)
        self.assertEqual(ids, [0, 1, 2, 3])
        self.assertFalse(all_mask.is_empty)
        self.assertFalse(tunnel_mask.is_empty)
        with patch('osm_local.ways', return_value=ways[:1]):
            _, _, tunnel_mask = research.structure_mask(separate_tunnels=True)
        self.assertTrue(tunnel_mask.is_empty)

    @unittest.skipUnless(HAS_GRID, 'fetch the snapshot: raw/proj/')
    def test_a_disused_or_unfinished_tram_keeps_its_structure_but_other_rail_does_not(self):
        from geo import Frame

        lat, lon = Frame().ll(0, 0)
        geometry = [{'lat': float(lat), 'lon': float(lon)}, {'lat': float(lat) + 0.0001, 'lon': float(lon)}]
        tags = [{'railway': 'tram', 'bridge': 'yes'},
                {'railway': 'disused', 'disused:railway': 'tram', 'bridge': 'yes', 'layer': '2'},  # Libeňský most
                {'railway': 'construction', 'construction:railway': 'tram', 'bridge': 'yes'},
                {'railway': 'construction', 'construction': 'subway', 'tunnel': 'yes'},  # metro D under a street
                {'railway': 'disused', 'disused:railway': 'rail', 'bridge': 'yes'},
                {'railway': 'tram'}]
        ways = [{'id': i, 'tags': t, 'geometry': geometry} for i, t in enumerate(tags)]
        with patch('osm_local.ways', side_effect=lambda keep: [w for w in ways if keep(w['tags'])]):
            _, ids = research.structure_mask()
        self.assertEqual(ids, [0, 1, 2])


@unittest.skipUnless(
    (ROOT / 'raw/dtmp-tracks/provenance.json').exists(), 'fetch snapshot for real source regression'
)
class PinnedBridge(unittest.TestCase):
    def test_trojsky_ids_use_di_and_do_not_import_archived_ground_z(self):
        _, di = di_data()
        _, _, archived = archive_data()
        current = Segments([p for p in di if p['id'] == '1000413716080'])
        index = Segments([p for p in archived if p['id'] == 5168282])
        x, y = 1422.058, 2620.908
        row = min(zip(current.rows, current.geoms), key=lambda r: r[1].distance(Point(x, y)))[0]
        ux, uy = (row['b'][0] - row['a'][0]) / row['length'], (row['b'][1] - row['a'][1]) / row['length']
        hit = current.match(x, y, ux, uy)
        m = index.match(hit['x'], hit['y'], ux, uy, details=True)
        self.assertEqual(m['id'], 5168282)
        self.assertAlmostEqual(hit['z'], 194.398, delta=0.02)
        self.assertAlmostEqual(m['z'], 180.412, delta=0.02)
        self.assertAlmostEqual(m['distance'], 0.137, delta=0.02)
        decks = load_decks(ROOT).candidates(hit['x'], hit['y'], hit['id'], structure_hint=True)
        self.assertTrue(decks)
        self.assertTrue(any(c.get('z') is not None for c in decks))
        result = HeightGuard().choose(hit, m, hit['x'], hit['y'], structure_hint=True, decks=decks)
        self.assertEqual(result['z'], hit['z'])
        self.assertEqual(result['height_source']['dataset'], 'di')
        missing_di = {**hit, 'z': None}
        fallback = HeightGuard().choose(missing_di, m, hit['x'], hit['y'], structure_hint=True, decks=decks)
        self.assertIsNone(fallback['z'])
        self.assertTrue(
            {
                'archive_surface_height_disagreement',
                'archive_deck_height_disagreement',
                'structure_unverified',
            }.intersection(fallback['review_flags'])
        )
        examples = [{'xy': [hit['x'], hit['y']]}]
        surface_evidence(examples)
        # (the survey's deck there: 194.43-194.55 m as surveyed; fitted to its rails, #1106, 2 cm under DI's 194.398)
        self.assertTrue(
            any(
                194.3 < z < 194.6
                for e in examples[0]['compiled_survey_deck_evidence']
                for z in e['nearest_vertex_z']
                if z is not None
            )
        )


if __name__ == '__main__':
    unittest.main(verbosity=2)
