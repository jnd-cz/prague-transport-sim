# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's decks per tile (tools/tile_decks.py, #1059): python -P -E tools/test_tile_decks.py.
No data needed: a made-up bridge, 40 m of carriageway on its outline, over nothing or over a track."""
import math
import os
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_bridges  # noqa: E402
import tile_decks as td  # noqa: E402
import tile_file  # noqa: E402


def area(c, x0, x1, y0, y1, z=lambda x, y: 210.0, **more):
    return {"c": c, "l": 1, "r": [[x, y, z(x, y)] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], **more}


def no_ground(xs, ys):
    e = np.zeros(0)
    return e.astype(np.int64), e, e.astype(str), e.astype(str)


class Ground:
    """The tiles' ground as the build asks it: nothing, or a surface of `kind` at h everywhere, or over a box (x0, x1,
    y0, y1) alone."""

    def __init__(self, h=None, kind="survey", box=None):
        self.h, self.kind, self.box = h, kind, box or (-1e4, 1e4, -1e4, 1e4)

    def levels(self, xs, ys):
        if self.h is None:
            return no_ground(xs, ys)
        x0, x1, y0, y1 = self.box
        m = np.flatnonzero((xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1))
        return m, np.full(len(m), self.h), np.full(len(m), self.kind), np.full(len(m), "road")

    def triangles(self, *_):
        if self.h is None:
            return np.zeros((0, 3, 3)), np.zeros(0, str), np.zeros(0, str)
        x0, x1, y0, y1 = self.box
        T = np.array([[[x0, y0, self.h], [x1, y0, self.h], [x1, y1, self.h]], [[x0, y0, self.h], [x1, y1, self.h], [x0, y1, self.h]]])
        return T, np.full(2, self.kind), np.full(2, "road")


def build(areas, tracks=None, ground=None):
    return td.build(td.Decks(areas, tracks), tracks, ground or Ground(), 500.0, 250.0, 250.0, log=lambda *a: None)


def corners(out, c):
    return np.asarray([p for by in out.values() for p in by.get(c, [])], float).reshape(-1, 3, 3)


def plan(T):
    """The triangles' area in plan, m2."""
    a, b = T[:, 1, :2] - T[:, 0, :2], T[:, 2, :2] - T[:, 0, :2]
    return float(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2)


def track(z=200.0, wire=5.34):
    return tile_bridges.Tracks([(0, [(20.0, -30.0), (20.0, 30.0)], [z, z], [wire, wire])])


class Top(unittest.TestCase):
    def test_indexed_heights_match_full_search_at_edges_and_outside(self):
        deck = td.Decks([area("road", 0, 40, 0, 10, trk=True, tri=[0, 1, 2, 2, 3, 0])])
        tin = deck.tin[0]
        tin["v"][:, 2] = [1., 2., 4., 7.]
        tin["i"] = np.tile(tin["i"], (40, 1))
        pts = np.random.default_rng(42).uniform([-1, -1], [41, 11], (300, 2))
        pts[:3] = [(0, 0), (20, 5), (40, 10)]
        expected = np.concatenate([deck.lin(0, q) for q in np.array_split(pts, 6)])
        self.assertNotIn("boxes", tin)
        np.testing.assert_array_equal(deck.lin(0, pts), expected)
        self.assertIn("boxes", tin)

    def test_a_top_is_cut_to_five_metres_at_its_outlines_heights(self):
        slope = lambda x, y: 210.0 + 0.02 * x  # noqa: E731
        d = td.Decks([area("road", 0, 40, -4, 4, slope)])
        T = d.top(0)
        side = np.linalg.norm(T[:, [1, 2, 0], :2] - T[:, :, :2], axis=2)
        self.assertLessEqual(float(side.max()), td.MESH + 1e-9)
        self.assertAlmostEqual(plan(T), 320.0, places=6)
        P = T.reshape(-1, 3)
        self.assertLess(float(np.abs(P[:, 2] - slope(P[:, 0], P[:, 1])).max()), 0.05)

    def test_an_area_without_a_height_or_at_the_ground_is_no_deck(self):
        a = area("road", 0, 10, 0, 10)
        a["r"][1][2] = None
        self.assertEqual(len(td.Decks([a, {**area("road", 0, 10, 0, 10), "l": 0}]).polys), 0)

    def test_a_slab_has_its_top_lifted_an_underside_and_sides(self):
        out, n = build([area("road", 0, 40, -4, 4)])
        T = np.concatenate([corners(out, "road"), corners(out, "slab")])
        z = np.round(T[:, :, 2].mean(axis=1), 2)
        self.assertEqual(sorted(set(z.tolist())), [209.0, 209.35, 209.69, 210.02])   # (the underside, the sides' two halves, the top)
        self.assertEqual(n["sides"], 4)
        self.assertEqual(int((z == 210.02).sum()), n["top"])
        # (the top in its class, the underside and the sides concrete as `slab`, #733)
        self.assertTrue(np.allclose(corners(out, "road")[:, :, 2], 210.02))
        self.assertLess(float(corners(out, "slab")[:, :, 2].min()), 209.01)
        out, _ = build([area("road", 0, 40, -4, 4, t=0.4), area("roof", 100, 110, 0, 10)])
        self.assertAlmostEqual(float(corners(out, "slab")[:, :, 2].min()), 209.6)   # (the build's thickness)
        self.assertAlmostEqual(float(corners(out, "roof")[:, :, 2].min()), 209.7)   # (a roof's, its own class)


class Left_out(unittest.TestCase):
    def test_a_bridges_outline_is_drawn_only_beside_what_it_carries(self):
        out, n = build([area("deck", -2, 42, -8, 8), area("road", 0, 40, -4, 4)])
        T = corners(out, "deck")
        top = T[np.abs(T[:, :, 2] - 210.02).max(axis=1) < 1e-6]
        mid = top.mean(axis=1)
        inside = (mid[:, 0] > 0) & (mid[:, 0] < 40) & (np.abs(mid[:, 1]) < 4)
        self.assertFalse(inside.any())
        area_out = plan(top)
        self.assertAlmostEqual(area_out, 44 * 16 - 320, delta=20.0)                 # (cut to a metre along the border)
        self.assertGreater(n["outline under another area"], 0)
        # (another area more than OUTLINE_REACH m over it is another structure: the outline whole)
        out, _ = build([area("deck", -2, 42, -8, 8), area("road", 0, 40, -4, 4, lambda x, y: 216.0)])
        T = corners(out, "deck")
        top = T[np.abs(T[:, :, 2] - 210.02).max(axis=1) < 1e-6]
        self.assertAlmostEqual(plan(top), 44 * 16, delta=1e-6)

    def test_a_surface_the_tiles_ground_holds_is_not_drawn_again(self):
        out, n = build([area("road", 0, 40, -4, 4)], ground=Ground(210.05))
        self.assertEqual(n["top"], 0)
        self.assertGreater(n["own"], 0)
        _, n = build([area("road", 0, 40, -4, 4)], ground=Ground(203.0))             # (the street under the bridge)
        self.assertGreater(n["top"], 0)


class Over_a_track(unittest.TestCase):
    def test_a_slab_over_a_track_is_as_thin_as_the_wire_asks(self):
        out, n = build([area("rail", 0, 40, -4, 4, lambda x, y: 206.0)], track())
        self.assertEqual(n["thinned"], 1)
        self.assertAlmostEqual(float(corners(out, "slab")[:, :, 2].min()), 200.0 + 5.34 + td.SLAB_OVER, places=6)
        out, n = build([area("rail", 0, 40, -4, 4, lambda x, y: 206.0)], track(wire=4.6))   # (the wire lower under it)
        self.assertEqual(n["thinned"], 0)
        self.assertAlmostEqual(float(corners(out, "slab")[:, :, 2].min()), 205.0, places=6)
        out, n = build([area("rail", 0, 40, -4, 4, lambda x, y: 205.3)], track())    # (never thinner than SLAB_MIN)
        self.assertAlmostEqual(float(corners(out, "slab")[:, :, 2].min()), 205.3 - td.SLAB_MIN, places=6)

    def test_nothing_is_drawn_in_the_trams_space(self):
        out, n = build([area("paved", 0, 40, -4, 4, lambda x, y: 202.0)], track())
        self.assertGreater(n["in space"], 0)
        T = corners(out, "paved")
        top = T[np.abs(T[:, :, 2] - 202.02).max(axis=1) < 1e-6].mean(axis=1)
        self.assertTrue((np.abs(top[:, 0] - 20.0) >= td.ENVELOPE - 1e-9).all())
        # (the deck the track runs on stays)
        out, n = build([area("tram", 0, 40, -4, 4, lambda x, y: 199.87)], track())
        self.assertEqual(n["in space"], 0)
        # (a walkway's outline across the track 3.7 m over its rails, the wire 4.0 m: no side stands over the track,
        # the rest of its sides do; Královka's footbridge over the south track, #1145)
        out, n = build([area("sidewalk", 0, 40, -4, 4, lambda x, y: 203.7)], track(wire=4.0))
        self.assertGreater(n["sides in space"], 0)
        S = corners(out, "slab")
        S = S[(S[:, :, 2].max(axis=1) - S[:, :, 2].min(axis=1)) > 1e-6]         # (the sides: upright)
        mid = S.mean(axis=1)
        self.assertTrue((np.abs(mid[:, 0] - 20.0) >= td.ENVELOPE - td.SIDE_PIECE).all())
        self.assertTrue((np.abs(mid[:, 0] - 20.0) > 10).any())

    def test_a_deck_at_a_track_lies_no_higher_than_the_street_beside_it(self):
        street = 200.0 - td.STREET_BELOW
        d = td.Decks([area("road", 0, 60, -4, 4, lambda x, y: 200.0)], track())
        T = d.top(0).reshape(-1, 3)
        near = np.abs(T[:, 0] - 20.0) <= td.CAP_REACH
        self.assertTrue(near.any() and (~near).any())
        self.assertTrue(np.allclose(T[near, 2], street))                     # (the rails stand out of it)
        self.assertTrue(np.allclose(T[~near, 2], 200.0))
        pt, z, _, _ = d.levels(np.array([20.0, 50.0]), np.array([0.0, 0.0]))
        self.assertEqual(np.round(z, 3).tolist(), [round(street, 3), 200.0])
        # (a kerb beside the track stands: another deck is laid only from CAP_NEAR over the street's level)
        d = td.Decks([area("sidewalk", 0, 60, -4, 4, lambda x, y: 200.15)], track())
        self.assertTrue(np.allclose(d.top(0)[:, :, 2], 200.15))
        d = td.Decks([area("paved", 0, 60, -4, 4, lambda x, y: 200.15)], track())
        self.assertTrue(np.allclose(d.top(0)[:, :, 2], 200.15))
        # (a deck under the street's level, and one over the track, stay)
        d = td.Decks([area("road", 0, 60, -4, 4, lambda x, y: 199.9), area("road", 0, 60, 10, 18, lambda x, y: 206.0)], track())
        self.assertTrue(np.allclose(d.top(0)[:, :, 2], 199.9) and np.allclose(d.top(1)[:, :, 2], 206.0))

    def test_a_deck_at_an_open_track_lies_under_its_bed(self):
        # (rails 0.17 m over their bed: the street beside them is the bed's level, src/groundDraw.js flushDtm)
        rail = track()
        rail.E[0]["lift"] = [0.17, 0.17]
        # (a carriageway 0.12 m under the rails' heads: under a flush track's street, 0.1 m over this bed's)
        d = td.Decks([area("road", 0, 60, -4, 4, lambda x, y: 199.88)], rail)
        T = d.top(0).reshape(-1, 3)
        near = np.abs(T[:, 0] - 20.0) <= td.CAP_REACH
        self.assertTrue(np.allclose(T[near, 2], 200.0 - 0.17 - td.STREET_BELOW))
        self.assertTrue(np.allclose(T[~near, 2], 199.88))
        self.assertTrue(np.allclose(td.Decks([area("road", 0, 60, -4, 4, lambda x, y: 199.88)], track()).top(0)[:, :, 2], 199.88))

    def test_a_tram_strip_at_a_track_is_laid_whole_as_a_tracks_deck(self):
        # (0.24 m over the street's level: a kerb stands, a tram strip is laid; line 37's bridge, #1145)
        street = 200.0 - td.STREET_BELOW
        d = td.Decks([area("tram", 0, 60, -4, 4, lambda x, y: street + 0.24), area("paved", 0, 60, 10, 14, lambda x, y: street + 0.24)], track())
        T = d.top(0).reshape(-1, 3)
        near = np.abs(T[:, 0] - 20.0) <= td.CAP_REACH
        self.assertTrue(np.allclose(T[near, 2], street) and np.allclose(T[~near, 2], street + 0.24))
        self.assertTrue(np.allclose(td.Decks([area("paved", 0, 60, -4, 4, lambda x, y: street + 0.24)], track()).top(0)[:, :, 2], street + 0.24))

    def test_a_tiles_file_names_its_runs_classes(self):
        out, _ = build([area("road", 0, 40, -4, 4), area("sidewalk", 0, 40, 4, 6)])
        (key, by), = out.items()
        header, _ = tile_file.unpack(td.decks_file("t", "g", by, (0.0, 0.0, 500.0, 500.0)))
        self.assertEqual(header["classes"], ["road", "sidewalk", "slab"])
        self.assertEqual([r[0] for r in header["runs"]], [len(by["road"]), len(by["sidewalk"]), len(by["slab"])])

    def test_a_tracks_deck_is_the_builds_triangles_with_its_rails_points(self):
        # (a strip 8 m wide along x, the track on y = 0 through its middle: the build's points on the axis, 0.3 m over)
        a = area("tram", 0, 40, -4, 4, lambda x, y: 200.3)
        a.update(trk=1, p=[[0.0, 0.0, 200.3], [40.0, 0.0, 200.3]], tri=[0, 1, 5, 0, 5, 4, 4, 5, 2, 4, 2, 3])
        rail = tile_bridges.Tracks([(0, [(-10.0, 0.0), (50.0, 0.0)], [200.0, 200.0], [5.34, 5.34])])
        d = td.Decks([a], rail)
        T = d.top(0)
        self.assertEqual(T.shape, (4, 3, 3))                                 # (as written: not cut again)
        on_axis = np.abs(T[:, :, 1]) < 1e-9
        self.assertTrue(np.allclose(T[on_axis][:, 2], 200.0 - td.STREET_BELOW))   # (a track's deck is laid whole, from 0.3 m over)
        self.assertTrue(np.allclose(T[~on_axis][:, 2], 200.3))               # (its edges, past the reach, as stored)
        # (read linear in its triangles: half way from the axis to the edge)
        z = d.lin(0, np.array([[20.0, 2.0], [20.0, -2.0], [20.0, 0.0]]))
        mid = (200.0 - td.STREET_BELOW + 200.3) / 2
        self.assertTrue(np.allclose(z, [mid, mid, 200.0 - td.STREET_BELOW], atol=1e-9))
        pt, z, _, cls = d.levels(np.array([20.0]), np.array([2.0]))
        self.assertEqual((np.round(z, 4).tolist(), cls.tolist()), ([round(mid, 4)], ["tram"]))
        out, n = td.build(d, rail, Ground(), 500.0, 250.0, 250.0, log=lambda *a: None)
        self.assertEqual((n["tin"], n["top"], n["in space"]), (1, 4, 0))
        # (a deck marked without triangles, or with corners it has not, is read as any other)
        b = area("tram", 0, 40, -4, 4, lambda x, y: 200.3)
        b.update(trk=1)
        c = {**a, "tri": [0, 1, 9]}
        self.assertEqual(td.Decks([b, c], rail).tin, [None, None])


class Bridge(unittest.TestCase):
    # (#720: track 0 north along x 20, its rails' top at 200 m, a bridge over its whole 60 m; right of it a walkway from
    # x 24 to 27 at the deck's level whose outer corners the survey had 1.05 m higher (its `r0`), left of it one from x
    # 13 to 16 the survey had level)
    def decks(self, *more):
        tr = track()
        tr.E[0]["m"] = [0.0, 60.0]
        right = area("paved", 24, 27, -20, 20)
        right["r0"] = [[x, y, z + (1.05 if x > 25 else 0.0)] for x, y, z in right["r"]]   # (the survey's, before the fit)
        left = area("paved", 13, 16, -20, 20)
        d = td.Decks([right, left, *more], tr)
        n = td.on_bridges(d, tr, [[[0.0, 60.0]]])
        return d, tr, n

    def test_a_track_alone_bridges_walkways_keep_their_heights(self):
        d, _, n = self.decks()
        self.assertEqual((n["flat spans"], n["corners on bridges"], n["on a flat span"]), (1, 8, 8))
        self.assertTrue(np.allclose(d.rings[0][0][:, 2], 210.0))

    def test_its_parapets_where_the_survey_had_a_top_and_on_the_side_without_one(self):
        d, tr, _ = self.decks()
        walls, n = td.parapets(d, tr)
        self.assertEqual((n["parapets from the survey"], n["parapets on the other side"]), (1, 1))
        got = sorted((round(p[0], 1), round(q[0], 1), round(h, 3), round(ix, 1)) for p, q, h, ix, _ in walls)
        self.assertEqual(got, [(13.0, 13.0, 1.05, 1.0), (27.0, 27.0, 1.05, -1.0)])   # (at the outer edges, facing the track)
        out, _ = td.build(d, tr, Ground(), 500.0, 250.0, 250.0, log=lambda *a: None, walls=walls)
        wall = [v for t in out.values() for v in t.get("wall", [])]
        self.assertEqual(len(wall), 2 * 6 * 3)
        self.assertAlmostEqual(max(v[2] for v in wall), 210.0 + td.LIFT + 1.05, places=6)

    def test_where_the_survey_has_no_top_the_outer_edges_take_the_standard_height(self):
        tr = track()
        tr.E[0]["m"] = [0.0, 60.0]
        d = td.Decks([area("paved", 24, 27, -20, 20), area("paved", 13, 16, -20, 20)], tr)
        td.on_bridges(d, tr, [[[0.0, 60.0]]])
        walls, n = td.parapets(d, tr)
        self.assertEqual(n["parapets of the standard height"], 2)
        self.assertEqual(sorted((round(p[0], 1), h) for p, _, h, _, _ in walls), [(13.0, td.PARAPET_STD), (27.0, td.PARAPET_STD)])

    def test_with_a_carriageway_no_parapet_stands(self):
        d, tr, n = self.decks(area("road", 4, 12, -20, 20))
        self.assertEqual((n["spans with a carriageway"], n["on a flat span"]), (1, 0))
        self.assertEqual(td.parapets(d, tr)[0], [])


class Levels_and_file(unittest.TestCase):
    def test_levels_answers_the_decks_under_a_point(self):
        d = td.Decks([area("deck", -2, 42, -8, 8), area("road", 0, 40, -4, 4, lambda x, y: 210.5), area("roof", 0, 40, -4, 4, lambda x, y: 230.0)])
        pt, z, kind, cls = d.levels(np.array([20.0, 20.0, 99.0]), np.array([0.0, 6.0, 0.0]))
        got = sorted(zip(pt.tolist(), np.round(z, 2).tolist(), kind.tolist(), cls.tolist()))
        self.assertEqual(got, [(0, 210.0, "survey", "paved"), (0, 210.5, "survey", "road"), (1, 210.0, "survey", "paved")])

    def test_a_tiles_file_holds_every_corner_by_class(self):
        out, _ = build([area("road", 0, 40, -4, 4), area("sidewalk", 0, 40, 4, 7)])
        (key, by), = out.items()
        self.assertEqual(key, (0, 0))
        header, payload = tile_file.unpack(td.decks_file("e0_n0", "g1", by, (-250.0, -250.0, 250.0, 250.0)))
        v = np.array(struct.unpack(f"<{len(payload) // 4}f", payload)).reshape(-1, 3) + np.asarray(header["o"])
        self.assertEqual([r[0] for r in header["runs"]], [len(by["road"]), len(by["sidewalk"]), len(by["slab"])])
        self.assertEqual([r[1:4] for r in header["runs"]], [td.rgb("road"), td.rgb("sidewalk"), td.rgb("slab")])
        want = np.asarray(by["road"] + by["sidewalk"] + by["slab"], float)
        self.assertLess(float(np.abs(v - want).max()), 1e-3)
        self.assertEqual(len(v) % 3, 0)


def styled(style, z=200.0):
    """track() with a style over its whole length (data/city.styles.json), its points' m along it."""
    t = track(z)
    t.E[0]["m"], t.E[0]["styles"] = [0.0, 60.0], [[0.0, 60.0, style, "scheme"]]
    return t


class Look(unittest.TestCase):
    """A tram bridge's deck concrete with its tracks' strips; nothing drawn twice where the ground lies (#733)."""

    def test_a_top_is_cut_along_a_bed_the_ground_lays_at_it(self):
        # (the ground's bed 3 cm over the drawn top, 4 m wide across the deck: that part left out, cut on its edges;
        # Hlubočepy, where the two crossed in patches)
        bed = Ground(210.05, "bed", (18.0, 22.0, -10.0, 10.0))
        out, n = build([area("road", 0, 40, -4, 4)], ground=bed)
        T = corners(out, "road")
        self.assertAlmostEqual(plan(T), 40 * 8 - 4 * 8, delta=0.01)   # (the ground's triangles taken 0.1 mm wider)
        mid = T.mean(axis=1)
        self.assertFalse(((mid[:, 0] > 18.0) & (mid[:, 0] < 22.0)).any())
        self.assertTrue(np.allclose(T[:, :, 2], 210.02))
        self.assertGreater(n["cut by the ground"], 0)
        # (a bed 0.3 m under it, and the terrain at it, the lidar's reading of the deck: the top whole)
        for g in (Ground(209.7, "bed", (18.0, 22.0, -10.0, 10.0)), Ground(210.02, "terrain")):
            out, n = build([area("road", 0, 40, -4, 4)], ground=g)
            self.assertAlmostEqual(plan(corners(out, "road")), 40 * 8, delta=1e-3)
            self.assertEqual(n["cut by the ground"] + n["own"], 0)

    def test_a_tram_bridges_deck_is_concrete_with_its_open_tracks_strips(self):
        # (a tram strip 20 m wide, the track through its middle at x 20: a ballast strip STRIP_OPEN m each side, the
        # rest concrete; the rails' level, so nothing is in the trams' space)
        street = 200.0 - td.STREET_BELOW
        out, n = build([area("tram", 10, 30, -10, 10, lambda x, y: street)], styled("ballast"))
        self.assertEqual(sorted(k for by in out.values() for k in by), ["bed:ballast", "deck", "slab"])
        S, D = corners(out, "bed:ballast"), corners(out, "deck")
        self.assertAlmostEqual(plan(S), 2 * td.STRIP_OPEN * 20, delta=1e-3)
        self.assertAlmostEqual(plan(D), 20 * 20 - 2 * td.STRIP_OPEN * 20, delta=1e-3)
        self.assertTrue((np.abs(S.mean(axis=1)[:, 0] - 20.0) < td.STRIP_OPEN).all())
        self.assertGreater(n["in strips"], 0)
        # (a paved track: the strip whole in its paving, as the ground draws it; a bridge's outline beside a paved
        # track stays concrete)
        out, _ = build([area("tram", 10, 30, -10, 10, lambda x, y: street)], styled("embedded"))
        self.assertAlmostEqual(plan(corners(out, "bed:embedded")), 400.0, delta=1e-3)
        out, _ = build([area("deck", 10, 30, -10, 10, lambda x, y: street)], styled("embedded"))
        self.assertAlmostEqual(plan(corners(out, "deck")), 400.0, delta=1e-3)
        # (no style known, or a road's deck: its own class)
        for a, t in ((area("tram", 10, 30, -10, 10, lambda x, y: street), track()), (area("road", 10, 30, -10, 10, lambda x, y: street), styled("ballast"))):
            out, n = build([a], t)
            self.assertAlmostEqual(plan(corners(out, a["c"])), 400.0, delta=1e-3)
            self.assertEqual(n["in strips"], 0)

    def test_two_open_tracks_side_by_side_lie_in_one_bed(self):
        # (the maintainer, 22 December: Krejcárek's two tracks in one bed, no thin concrete strip between them. 3.5 m
        # apart: the bed from 1.6 m outside the one to 1.6 m outside the other; 8 m apart: two strips, concrete between)
        street = 200.0 - td.STREET_BELOW
        for gap, want in ((3.5, 3.5 + 2 * td.STRIP_OPEN), (8.0, 4 * td.STRIP_OPEN)):
            x0, x1 = 20.0 - gap / 2, 20.0 + gap / 2
            t = tile_bridges.Tracks([(0, [(x0, -30.0), (x0, 30.0)], [200.0, 200.0], [5.34, 5.34]),
                                     (1, [(x1, -30.0), (x1, 30.0)], [200.0, 200.0], [5.34, 5.34])])
            for e, s in ((0, "ballast"), (1, "grass")):
                t.E[e]["m"], t.E[e]["styles"] = [0.0, 60.0], [[0.0, 60.0, s, "scheme"]]
            out, _ = build([area("tram", 10, 30, -10, 10, lambda x, y: street)], t)
            beds = [k for by in out.values() for k in by if k.startswith("bed:")]
            self.assertEqual(sorted(set(beds)), ["bed:ballast", "bed:grass"])
            B = np.concatenate([corners(out, k) for k in ("bed:ballast", "bed:grass")])
            self.assertAlmostEqual(plan(B), want * 20, delta=0.05)
            self.assertAlmostEqual(plan(corners(out, "deck")), 20 * 20 - want * 20, delta=0.05)

    def test_a_track_on_a_bridge_takes_the_style_around_its_gap(self):
        # (tools/track_styles.py gives a track on a bridge no style: the ground draws no bed there. Between panels and
        # ballast it carries ballast; between two pavings the nearer one)
        t = tile_bridges.Tracks([(0, [(0.0, 0.0), (100.0, 0.0)], [200.0, 200.0], [5.34, 5.34])])
        t.E[0]["m"] = [0.0, 100.0]
        for styles, want in (([[0, 20, "panels", "s"], [60, 100, "ballast", "s"]], {10: "panels", 30: "ballast", 50: "ballast", 80: "ballast"}),
                             ([[0, 20, "panels", "s"], [60, 100, "embedded", "s"]], {30: "panels", 50: "embedded"}),
                             ([[0, 20, "grass", "s"]], {50: "grass"})):
            t.E[0]["styles"] = styles
            self.assertEqual({m: td.style_on(t, 0, 0, m / 100) for m in want}, want)
        t.E[0]["styles"] = []
        self.assertIsNone(td.style_on(t, 0, 0, 0.5))

    def test_the_colours_are_the_pages(self):
        # (src/groundDraw.js: the survey's classes, DTM_COLORS, and the beds', STYLE_BED_HEX; the deck concrete)
        import re
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "groundDraw.js"), encoding="utf-8") as f:
            js = f.read()
        for name, pre in (("DTM_COLORS", ""), ("STYLE_BED_HEX", "bed:")):
            body = re.search(name + r" = \{(.*?)\};", js, re.S).group(1)
            page = {pre + k: v for k, v in re.findall(r"(\w+): '(#[0-9a-f]{6})'", body)}
            self.assertTrue(page)
            for k, v in page.items():
                self.assertEqual(td.COLORS.get(k), v, k)
        self.assertEqual(td.COLORS["deck"], td.COLORS["slab"])



class Keyed(unittest.TestCase):
    """A tile built again only when what reaches it changed (#1243)."""
    INDEX = {"graph": "g1", "tiles": [{"e": e, "n": 0, "ground": {"digest": f"g{e}"}} for e in (-1, 0, 1)]}

    def areas(self, dx=0.0):
        # (one across the border of tiles 0 and 1 at x 250, one in tile 1 alone, one in tile -1 that moves)
        return [area("road", 240, 260, -4, 4), area("sidewalk", 600, 620, 0, 10), area("road", -400 + dx, -380 + dx, 0, 8)]

    def test_a_build_of_some_tiles_is_a_build_of_every_tile_cut_to_them(self):
        tr = track()
        full, _ = td.build(td.Decks(self.areas(), tr), tr, Ground(), 500.0, 250.0, 250.0, log=lambda *a: None)
        self.assertEqual(sorted(full), [(-1, 0), (0, 0), (1, 0)])
        for only in ({(1, 0)}, {(0, 0)}, {(-1, 0), (1, 0)}):
            part, _ = td.build(td.Decks(self.areas(), tr), tr, Ground(), 500.0, 250.0, 250.0, log=lambda *a: None, only=only)
            self.assertEqual(sorted(part), sorted(only))
            for k in only:
                self.assertEqual(part[k], full[k])

    def test_bridge_profiles_share_the_repeat_origin_and_change_only_the_touched_tiles(self):
        def local(pitch, source="test", outer=6):
            run = {"id": "test", "axis": [230, 0, 270, 0], "pitch": pitch, "profile": "bars", "lamps": "lights",
                   "source": source, "spans": {"left": [[0, 40]], "right": [[0, 12], [15, 40]]}}
            decks = td.Decks([area("sidewalk", 230, 270, 4, outer), area("paved", 230, 270, -6, -4)])
            truth = {"bridgeEdges": {"crossings": [run]}, "streetLamps": {"streets": [{"id": "lights", "lamp": "twin"}]}}
            self.assertEqual(td.bridge_profiles(truth, decks)[0]["head"], "twin")
            return td.edge_profiles(truth, 500, 250, 250, decks, [], None)

        def keys(profiles):
            return td.keyed(td.Decks(self.areas(), None), None, self.INDEX, 500, 250, 250, profiles)

        a = local(1.7)
        self.assertEqual(set(a), {(0, 0), (1, 0)})
        self.assertEqual(a[0, 0], a[1, 0])
        r, = a[0, 0]
        self.assertEqual(r["left"], [[[0, 6], [40, 6]]])
        self.assertEqual(r["right"], [[[0, -6], [12, -6]], [[15, -6], [40, -6]]])
        self.assertFalse({"source", "review", "lamps", "head", "spans"} & r.keys())
        self.assertEqual(a, local(1.7, source="a new citation"))
        self.assertEqual(keys(a), keys(local(1.7, source="a new citation")))
        p = keys(a)
        for changed in (local(1.9), local(1.7, outer=6.4)):
            q = keys(changed)
            self.assertEqual({k for k in p if p[k] != q[k]}, set(a))
        self.assertNotIn("edges", p[-1, 0])
        with self.assertRaises(ValueError):
            local(0)
        out, _ = build(self.areas())
        for tile, by in out.items():
            box = (-250, -250, 250, 250)
            h, body = tile_file.unpack(td.decks_file("t", "g", by, box, a.get(tile)))
            self.assertEqual(h.get("edges"), a.get(tile))
            self.assertEqual(body, tile_file.unpack(td.decks_file("t", "g", by, box))[1])

    def test_missing_and_multilevel_decks_are_errors(self):
        r = {"id": "crossing", "axis": [0, 0, 40, 0], "pitch": 2, "profile": "bars", "source": "test", "spans": [0, 40]}
        truth = {"bridgeEdges": {"crossings": [r]}}
        left = area("sidewalk", 0, 40, 4, 6)
        right = area("sidewalk", 0, 40, -6, -4)
        lower = area("paved", 0, 40, -8, -4, z=lambda x, y: 198)
        for areas in ([left], [left, lower], [left, right, lower], [right, area("sidewalk", 0, 30, 4, 6)]):
            with self.assertRaisesRegex(ValueError, "crossing"):
                td.bridge_profiles(truth, td.Decks(areas))

    def test_completed_walk_is_the_decks_surface_with_a_kerb_and_underside(self):
        r = {"id": "gap", "axis": [230, 0, 270, 0], "completeWalk": "right", "spans": [1, 39]}
        decks = td.Decks([area("sidewalk", 230, 270, 4, 6, z=lambda x, y: 210.15),
                          area("paved", 230, 270, -7, -6.5), area("road", 230, 270, -4, 4)])
        self.assertFalse(len(decks.levels([249], [-5])[0]))
        import tile_features
        added = td.complete_walks(decks, [r])
        covers = {"kind": "manhole", "id": ["cover"]}
        h, on = tile_features.on_decks(covers, np.array([[249, -5]]), [200], tile_features.Decks(added))
        self.assertEqual(on, ["deck"])
        self.assertAlmostEqual(h[0], 210.15 + tile_features.DECK_LIFT)
        _, z, _, cls = decks.levels([249, 251], [-5, -5])
        self.assertEqual(cls.tolist(), ["sidewalk", "sidewalk"])
        np.testing.assert_allclose(z, 210.15)
        out, _ = td.build(decks, None, Ground(), 500, 250, 250)
        for tile in [(0, 0), (1, 0)]:
            top = np.asarray(out[tile]["sidewalk"])
            self.assertTrue(np.allclose(top[top[:, 1] < 0, 2], 210.15 + td.LIFT))
            side = np.asarray(out[tile]["slab"])
            self.assertTrue(np.any((side[:, 1] == -4) & np.isclose(side[:, 2], 210.15 - td.SLAB)))
        with self.assertRaisesRegex(ValueError, "already present"):
            td.complete_walks(decks, [r])

    def test_hanger_pins_meet_the_lower_arch_on_each_side(self):
        r = {"id": "fork", "axis": [0, 0, 40, 0], "level": [[0, 210], [40, 210]],
             "hangers": {"ends": [2, 38], "pairs": 4, "origin": 0, "drift": 0, "inset": 0.8, "lateral": 5}}
        arch = []
        for sign in (-1, 1):
            for dz in (0, 2):
                a, b, c, d = [(s, sign * l, 215 + 0.1 * s + sign * 0.1 + dz) for s, l in ((0, 2), (0, 4), (40, 4), (40, 2))]
                arch.extend([a, b, c, a, c, d])
        pins = td.arch_pins(r, np.asarray(arch))
        self.assertEqual(len(pins), 4)
        for i, (s, half, right, left) in enumerate(pins):
            np.testing.assert_allclose([s, half, right, left], [2 + 12 * i, 3.2, 214.9 + s / 10, 215.1 + s / 10])
        with self.assertRaisesRegex(ValueError, "off arch"):
            td.arch_pins(r, np.asarray(arch[:12]))

    def test_reviewed_profiles_have_ordered_runs_and_their_own_street_lamps(self):
        import json
        with open(os.path.join(td.ROOT, "data", "truth.json"), encoding="utf-8") as f:
            truth = json.load(f)
        self.assertNotIn("pending", truth["bridgeEdges"])
        by = {}
        def fitted(r, lift):
            one = {"bridgeEdges": {"crossings": [r]}, "streetLamps": truth["streetLamps"]}
            origin, axes = td.bridge_frame(r)
            end = 600 if r["profile"] == "recesses" else math.ceil(math.dist(r["axis"][:2], r["axis"][2:])) + 20

            def point(s, l):
                x, y = origin + np.array([s, l]) @ axes
                return [x, y, 210 + lift + s * 0.01]
            walls = [(point(s, 3), point(s + 2, 3), 1, 0, -1) for s in range(144, 580, 2)]
            areas = []
            for side, sign in (("left", 1), ("right", -1)):
                run = [point(0, sign * 5), point(0, sign * 7)]
                posts = r.get("posts", {})
                ms = posts.get(side, [])
                if posts.get("kind") == "cap":
                    for a, b, c in np.reshape(ms, (-1, 3)):
                        run.extend([point(a, sign * 7), point((a + b) / 2, sign * 8.7), point(b, sign * 9),
                                    point((b + c) / 2, sign * 8.7), point(c, sign * 7)])
                if posts.get("kind") == "pier":
                    for m in ms:
                        run.extend([point(m - 2, sign * 7), point(m, sign * 8), point(m + 2, sign * 7)])
                run.extend([point(end, sign * 7), point(end, sign * 5)])
                areas.append({"c": "sidewalk", "l": 1, "r": run})
            return td.bridge_profiles(one, td.Decks(areas), walls)[0]

        # Repeat every reviewed span on a synthetic inclined deck. Include a curved
        # return at each group of capped posts and a bulge at each projecting pier.
        for r in truth["bridgeEdges"]["crossings"]:
            self.assertFalse({"level", "left", "right", "review", "rightPath", "shellTrim"} & r.keys())
            self.assertTrue({"profile", "pitch"} <= set(r["estimated"]))
            p, q = fitted(r, 0), fitted(r, 0.55)
            by[p["id"]] = p
            for profile, lift in ((p, 0), (q, 0.55)):
                for s, z in profile["level"]:
                    self.assertAlmostEqual(z, 210 + lift + td.LIFT + 0.01 * s, places=3)
                for side in ("left", "right"):
                    for run in profile.get(side, []):
                        self.assertTrue(all(u[0] < v[0] for u, v in zip(run, run[1:])))
                        for point in run:
                            if point[2:3] == ["pier"]:
                                self.assertEqual(abs(point[1]), 7)
        self.assertEqual(len(by), 10)
        self.assertEqual(by["cechuv-most"]["head"], "pendants")
        self.assertEqual(by["most-legii"]["head"], "lantern")
        self.assertEqual(by["stefanikuv-most"]["head"], "twin")
        self.assertEqual(by["hlavkuv-most-north"]["head"], "quad")
        self.assertNotIn("libensky-most", by)
        for side in ("left", "right"):
            runs = by["most-legii"][side]
            self.assertEqual(sum(p[2:3] == ["cap"] for run in runs for p in run), 12)
            returns = [(p, q) for run in runs for p, q in zip(run, run[1:]) if len(p) > 3]
            self.assertEqual(len(returns), 8)
            self.assertTrue(all(p[2] == q[2] == "cap" and 0 < p[3] < 1 for p, q in returns))
        self.assertEqual(by["stefanikuv-most"]["completeWalk"], "right")
        white = by["dvorecky-most"]
        self.assertEqual(white["head"], "flat")
        self.assertLess(white["pathInfill"][0][1], -3.1)
        self.assertGreater(white["pathInfill"][1][0], 4.2)
        arch = by["trojsky-most"]["hangers"]
        self.assertTrue(arch["median"][0] < arch["ends"][0] < arch["ends"][1] < arch["median"][1])
        self.assertNotIn("crown", arch)
        self.assertFalse(any(run[0][0] < 150 < run[-1][0] for run in by["most-legii"]["left"]))

    def test_an_areas_move_changes_the_keys_of_the_tiles_it_reaches_alone(self):
        def keys(areas, index=self.INDEX):
            return td.keyed(td.Decks(areas, track()), track(), index, 500.0, 250.0, 250.0)
        a = keys(self.areas())
        self.assertEqual(sorted(a), [(-1, 0), (0, 0), (1, 0)])
        b = keys(self.areas(dx=3.0))
        self.assertEqual([c for c in a if a[c] != b[c]], [(-1, 0)])
        c = keys(self.areas()[:1] + [area("sidewalk", 255, 270, 0, 10)] + self.areas()[2:])   # (another area within reach of one)
        self.assertEqual(sorted(k for k in set(a) | set(c) if a.get(k) != c.get(k)), [(0, 0), (1, 0)])
        g = {**self.INDEX, "tiles": [{"e": -1, "n": 0, "ground": {"digest": "new"}}, *self.INDEX["tiles"][1:]]}
        self.assertEqual([k for k in a if a[k] != keys(self.areas(), g)[k]], [(-1, 0)])


if __name__ == "__main__":
    unittest.main()
