# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/zps_decks.py: the survey's decks against their structures, flat over the openings, their thickness (#445).

    python -P -E tools/test_zps_decks.py
"""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zps_decks as zd  # noqa: E402

GROUND = 200.0
DECK = 210.0


def ground(x, y):
    return np.full(np.shape(x), GROUND)


def bridge(x0, y0, x1, y1, z, fid=7):
    """A Mosty 3D stand-in: one flat top over a rectangle."""
    tris = np.array([[[x0, y0, z], [x1, y0, z], [x1, y1, z]], [[x0, y0, z], [x1, y1, z], [x0, y1, z]]], float)
    return SimpleNamespace(tris=tris, ids=[fid], owner=np.array([0, 0]))


def area(pts, cls="road", level=1):
    return {"c": cls, "l": level, "r": [list(p) for p in pts]}


def square(x0, y0, w, z, cls="road", level=1):
    zs = z if isinstance(z, list) else [z] * 4
    return area([(x0, y0, zs[0]), (x0 + w, y0, zs[1]), (x0 + w, y0 + w, zs[2]), (x0, y0 + w, zs[3])], cls, level)


NO_RAILS = zd.Rails((np.zeros(0), np.zeros(0), np.zeros(0)), ground)


class Frame:
    """tools/geo.Frame's xy: lat/lon are y/x over 1000."""

    def xy(self, lat, lon):
        return np.asarray(lon, float) * 1000, np.asarray(lat, float) * 1000


def way(wid, pts, **tags):
    return {"id": wid, "tags": {"highway": "residential", **tags}, "geometry": [{"lat": y / 1000, "lon": x / 1000} for x, y in pts]}


class Check(unittest.TestCase):
    def test_a_sag_takes_the_model_and_its_decks_offset(self):
        """Krejcárek: a deck vertex at the ground under the model's top takes the top less the deck's own offset."""
        model = zd.Model(bridge(0, 0, 40, 20, DECK))
        a = square(0, 0, 10, [DECK - 0.7, DECK - 0.7, DECK - 0.7, GROUND])  # (one corner took the ground's line)
        out = zd.check([a], model, NO_RAILS)
        self.assertEqual(out["vertices"], {"model": 1, "rails": 0, "surface": 0, "inside": 0})
        self.assertAlmostEqual(a["r"][3][2], DECK - 0.7)

    def test_the_neighbours_offset_where_the_area_has_none_on_it(self):
        model = zd.Model(bridge(0, 0, 40, 20, DECK))
        good = square(0, 0, 10, DECK - 0.5, cls="tram")
        sunk = square(10, 0, 10, GROUND, cls="tram")  # (touches the good one: the same deck)
        zd.check([good, sunk], model, NO_RAILS)
        self.assertEqual([q[2] for q in sunk["r"]], [DECK - 0.5] * 4)

    def test_an_area_partly_under_a_structure_is_another_deck(self):
        """A level-1 area at the ground running under a bridge and past it, no vertex of its deck on the bridge: it stays."""
        model = zd.Model(bridge(0, 0, 40, 20, DECK + 6))
        a = area([(30, 0, GROUND + 0.2), (39, 0, GROUND + 0.2), (39, 10, GROUND + 0.2), (30, 10, GROUND + 0.2),
                  (30, 30, GROUND + 0.2), (20, 30, GROUND + 0.2), (20, 10, GROUND + 0.2)], cls="rail")
        out = zd.check([a], model, NO_RAILS)
        self.assertEqual(len(out["heldAreas"]), 1)
        self.assertEqual(a["r"][0][2], GROUND + 0.2)

    def test_an_area_inside_a_model_with_the_grounds_heights_takes_its_top(self):
        """Výtoň: the railway and its walkway on Železniční most's land span carry the street's heights, 5 m under the
        model's slab; a portal's face over one corner (a truss, a pylon) is not the deck."""
        tris = bridge(0, 0, 40, 20, 197.5).tris
        portal = bridge(8, 8, 12, 12, 210.4).tris
        model = zd.Model(SimpleNamespace(tris=np.concatenate([tris, portal]), ids=[7], owner=np.zeros(4, int)))
        a = square(0, 0, 10, [192.0, 192.1, 192.2, 191.9], cls="rail")
        out = zd.check([a], model, NO_RAILS)
        self.assertEqual((out["vertices"]["inside"], out["held"]), (4, 0))
        self.assertEqual([q[2] for q in a["r"]], [197.5] * 4)

    def test_a_piece_under_the_portal_takes_its_decks_level(self):
        """Výtoň's walkway: a small piece of the deck lies wholly under a portal's face; the deck's level is the slab's."""
        tris = bridge(0, 0, 40, 20, 197.5).tris
        portal = bridge(8, 4, 13, 9, 210.4).tris
        model = zd.Model(SimpleNamespace(tris=np.concatenate([tris, portal]), ids=[7], owner=np.zeros(4, int)))
        track = area([(x_, 0, 192.0) for x_ in range(0, 21, 4)] + [(x_, 4, 192.0) for x_ in range(20, -1, -4)], cls="rail")
        walk = square(9, 4, 3, 191.0, cls="sidewalk")
        zd.check([track, walk], model, NO_RAILS)
        self.assertEqual([q[2] for q in walk["r"]], [197.5] * 4)

    def test_where_two_features_meet_the_decks_own_one_counts(self):
        """Libeň: two viaducts side by side at 210.3 and 212.0 m; a corner at the seam belongs to the deck's own one."""
        a_, b_ = bridge(0, 0, 20, 20, 212.0).tris, bridge(20.5, 0, 40, 20, 210.3).tris
        model = zd.Model(SimpleNamespace(tris=np.concatenate([a_, b_]), ids=[551, 548], owner=np.array([0, 0, 1, 1])))
        a = area([(5, 5, 211.8), (19, 5, 211.8), (20.6, 15, 195.7), (5, 15, 211.8)], cls="rail")
        out = zd.check([a], model, NO_RAILS)
        self.assertEqual(out["held"], 0)
        self.assertAlmostEqual(a["r"][2][2], 211.8)

    def test_the_models_edge_reaches_past_its_faces(self):
        """Krejcárek's road deck: its outline runs a few decimetres off the model's edge; the corner there is on it."""
        model = zd.Model(bridge(0, 0, 40, 20, DECK))
        a = area([(10, 5, DECK - 0.3), (20, 5, DECK - 0.3), (20, 20.8, GROUND), (10, 20.8, DECK - 0.3)])
        zd.check([a], model, NO_RAILS)
        self.assertAlmostEqual(a["r"][2][2], DECK - 0.3)

    def test_the_rails_where_no_model_is(self):
        """Divadelní: no Mosty 3D model, the rails on the deck 5.3 m over IPR's floor."""
        x = np.linspace(-5, 25, 31)
        rails = zd.Rails((x, np.full(31, 5.0), np.full(31, 193.25)), lambda x, y: np.full(np.shape(x), 187.95))
        a = square(0, 0, 10, [193.2, 193.2, 187.9, 193.2])
        out = zd.check([a], zd.Model(), rails)
        self.assertEqual(out["vertices"], {"model": 0, "rails": 1, "surface": 0, "inside": 0})
        self.assertAlmostEqual(a["r"][2][2], 193.2)

    def test_the_surface_where_neither_is(self):
        """Hlavní nádraží's ramp by the station: no model, no rails; the surface model gives the deck's top, a corner on
        the storey below takes it less the deck's own offset; one under a tree's crown, and an area under a roof with
        every corner under the surface, keep their heights."""
        class Dsm:
            def sample(self, E, N):
                return np.full(np.shape(E), DECK + zd.SURFACE_OFFSET)

        class Id:
            def to_jtsk(self, x, y):
                return np.asarray(x, float), np.asarray(y, float)
        import shapely
        crown = shapely.Point(31.0, 1.0).buffer(zd.CROWN)
        surface = zd.Surface(Dsm(), Id(), cover=crown, ground=ground)
        import zps_ground
        indexed = zd.Surface(Dsm(), Id(), cover=zps_ground.Covers([crown]), ground=ground)
        np.testing.assert_array_equal(indexed.mask([31., 50.], [1., 1.]), surface.mask([31., 50.], [1., 1.]))
        ramp = square(0, 0, 10, [DECK - 0.2, DECK - 0.2, DECK - 0.2, GROUND])
        treed = square(30, 0, 10, [GROUND, DECK - 0.2, DECK - 0.2, DECK - 0.2])  # (its first corner under the crown)
        roofed = square(60, 0, 10, GROUND + 3.0)  # (a paved yard under a roof: no corner on the surface)
        out = zd.check([ramp, treed, roofed], zd.Model(), NO_RAILS, surface)
        self.assertEqual(out["vertices"], {"model": 0, "rails": 0, "surface": 1, "inside": 0})
        self.assertAlmostEqual(ramp["r"][3][2], DECK - 0.2)
        self.assertEqual(treed["r"][0][2], GROUND)
        self.assertEqual([q[2] for q in roofed["r"]], [GROUND + 3.0] * 4)

    def test_a_peak_over_the_surface(self):
        """Hlavní nádraží's ramp: a corner 3 m over the surface the deck's others lie on comes down to it."""
        class Dsm:
            def sample(self, E, N):
                return np.full(np.shape(E), DECK + zd.SURFACE_OFFSET)

        class Id:
            def to_jtsk(self, x, y):
                return np.asarray(x, float), np.asarray(y, float)
        a = square(0, 0, 10, [DECK, DECK, DECK + 3.0, DECK])
        out = zd.check([a], zd.Model(), NO_RAILS, zd.Surface(Dsm(), Id(), ground=ground))
        self.assertEqual(out["vertices"]["surface"], 1)
        self.assertAlmostEqual(a["r"][2][2], DECK)

    def test_a_corner_comes_down_only_to_its_decks_level(self):
        """Line 17's bridge: where the surface sees the storey below and a corner of the deck lies there, agreeing with
        it, the deck's corners over it stay (walked from a corner on the deck's own level, the surface steps)."""
        class Dsm:
            def sample(self, E, N):
                return np.where(np.asarray(N) > 5, GROUND, DECK) + zd.SURFACE_OFFSET

        class Id:
            def to_jtsk(self, x, y):
                return np.asarray(x, float), np.asarray(y, float)
        a = area([(0, 0, DECK), (10, 0, DECK), (10, 10, DECK), (8, 10, GROUND), (0, 10, DECK)])
        out = zd.check([a], zd.Model(), NO_RAILS, zd.Surface(Dsm(), Id(), ground=ground))
        self.assertEqual(out["vertices"]["surface"], 0)
        self.assertEqual([q[2] for q in a["r"]], [DECK, DECK, DECK, GROUND, DECK])

    def test_the_walk_starts_where_the_surface_sees_its_corner(self):
        """Line 17's bridge: the surface reads the quay 1 m inside a corner Mosty 3D holds on the deck; a walk from it
        would run on the quay and bring the deck's corner off the model down to it. It starts from a corner the surface
        sees, and steps."""
        class Dsm:
            def sample(self, E, N):
                return np.where(np.asarray(N) < 3, DECK, GROUND) + zd.SURFACE_OFFSET

        class Id:
            def to_jtsk(self, x, y):
                return np.asarray(x, float), np.asarray(y, float)
        model = zd.Model(bridge(0, 0, 12, 10, DECK + 1))
        a = area([(0, 0, DECK), (20, 0, DECK), (20, 10, DECK), (12, 10, DECK)])
        out = zd.check([a], model, NO_RAILS, zd.Surface(Dsm(), Id(), ground=ground))
        self.assertEqual(out["vertices"]["surface"], 0)
        self.assertEqual(a["r"][2][2], DECK)

    def test_a_lower_deck_under_the_surface(self):
        """A lower deck 4 m over the ground, partly under a higher bridge the surface sees: its corners under the
        bridge lie on no ground, and stay (the Chotkova ramp over a sidewalk at Klárov)."""
        class Dsm:
            def sample(self, E, N):
                return np.where(np.asarray(E) < 5, GROUND + 4.0, DECK) + zd.SURFACE_OFFSET

        class Id:
            def to_jtsk(self, x, y):
                return np.asarray(x, float), np.asarray(y, float)
        surface = zd.Surface(Dsm(), Id(), ground=ground)
        lower = area([(-10, 0, GROUND + 4), (0, 0, GROUND + 4), (10, 0, GROUND + 4), (10, 10, GROUND + 4),
                      (0, 10, GROUND + 4), (-10, 10, GROUND + 4)])
        out = zd.check([lower], zd.Model(), NO_RAILS, surface)
        self.assertEqual(out["vertices"]["surface"], 0)
        self.assertEqual([q[2] for q in lower["r"]], [GROUND + 4] * 6)

    def test_past_the_models_side_the_rails_of_the_same_deck(self):
        """Krejcárek: the deck's corners on the model also agree with the rails; a tram area past the model's side sags."""
        model = zd.Model(bridge(0, 0, 40, 5, DECK))
        x = np.linspace(-5, 45, 51)
        rails = zd.Rails((x, np.full(51, 4.0), np.full(51, DECK + 0.6)), ground)
        on = square(0, 0, 10, DECK)  # (on the model and 0.6 m under the rails)
        past = area([(10, 0, DECK), (20, 0, DECK), (20, 12, GROUND + 8.5), (10, 12, GROUND + 8.5)], cls="tram")
        zd.check([on, past], model, rails)
        self.assertEqual([q[2] for q in past["r"]], [DECK] * 4)

    def test_a_deck_over_the_track_is_not_the_tracks_deck(self):
        """A footbridge 6 m over raised rails: not lowered to them."""
        x = np.linspace(-5, 25, 31)
        rails = zd.Rails((x, np.full(31, 5.0), np.full(31, DECK)), ground)
        a = square(0, 0, 10, DECK + 6)
        zd.check([a], zd.Model(), rails)
        self.assertEqual(a["r"][0][2], DECK + 6)

    def test_rails_at_grade_check_nothing(self):
        x = np.linspace(-5, 25, 31)
        rails = zd.Rails((x, np.full(31, 5.0), np.full(31, GROUND + 0.2)), ground)
        a = square(0, 0, 10, [GROUND + 6, GROUND + 6, GROUND, GROUND + 6])
        zd.check([a], zd.Model(), rails)
        self.assertEqual(a["r"][2][2], GROUND)

    def test_not_decks(self):
        model = zd.Model(bridge(0, 0, 40, 20, DECK))
        walls = [square(0, 0, 10, GROUND, cls=c) for c in ("wall", "stairs", "roof", "underpass", "tunnel")]
        walls.append(square(0, 0, 10, GROUND, level=0))
        out = zd.check(walls, model, NO_RAILS)
        self.assertEqual(out["vertices"], {"model": 0, "rails": 0, "surface": 0, "inside": 0})


class Split(unittest.TestCase):
    def test_an_area_over_two_viaducts_is_two_decks(self):
        """Libeň: a railway area spans two viaducts side by side at 205.7 and 212 m with a 4 m gap between them; each
        piece lies on its own deck, straight across the span, and the gap goes."""
        low, high = bridge(0, 0, 40, 10, 205.7).tris, bridge(0, 14, 40, 24, 212.0).tris
        model = zd.Model(SimpleNamespace(tris=np.concatenate([low, high]), ids=[548, 551], owner=np.array([0, 0, 1, 1])))
        a = area([(5, 2, 205.5), (35, 2, 205.5), (35, 22, 211.8), (5, 22, 211.8)], cls="rail")
        areas = [a]
        out = zd.split(areas, model)
        self.assertEqual((out["areas"], out["pieces"]), (1, 2))
        levels = sorted(round(float(np.mean([q[2] for q in p["r"]])), 1) for p in areas)
        self.assertEqual(levels, [205.5, 211.8])
        for p in areas:
            zs = [q[2] for q in p["r"]]
            self.assertLess(max(zs) - min(zs), 0.01)  # (flat on its deck)
        ys = sorted(max(q[1] for q in p["r"]) for p in areas)
        self.assertLessEqual(ys[0], 10 + zd.EDGE + 0.1)  # (the lower piece ends at its viaduct's edge)

    def test_a_piece_beside_its_deck_over_a_lower_structure_stays_on_its_deck(self):
        """Modřany: a piece's edge EDGE beside its deck lies over a structure far under it (193 m under 209 m); it takes
        its own deck, not the face under it."""
        low, under, high = bridge(0, 0, 40, 10, 205.7).tris, bridge(0, 10, 40, 14, 193.0).tris, bridge(0, 14, 40, 24, 212.0).tris
        model = zd.Model(SimpleNamespace(tris=np.concatenate([low, under, high]), ids=[548, 549, 551],
                                         owner=np.array([0, 0, 1, 1, 2, 2])))
        areas = [area([(5, 2, 205.5), (35, 2, 205.5), (35, 22, 211.8), (5, 22, 211.8)], cls="rail")]
        zd.split(areas, model)
        self.assertEqual(len(areas), 2)
        for p in areas:
            zs = [q[2] for q in p["r"]]
            self.assertLess(max(zs) - min(zs), 0.01)

    def test_a_piece_follows_its_slabs_top(self):
        """Libeň: a slab's top and underside 1.2 m apart, the underside shorter; the railway area lies 1 m under the
        top, nearer the underside. Every vertex of its piece keeps 1 m under the top, also past the underside's end."""
        top, under = bridge(0, 0, 40, 10, 205.8).tris, bridge(0, 0, 36, 10, 204.6).tris
        high = bridge(0, 14, 40, 24, 212.0).tris
        model = zd.Model(SimpleNamespace(tris=np.concatenate([top, under, high]), ids=[548, 549, 551],
                                         owner=np.array([0, 0, 1, 1, 2, 2])))
        areas = [area([(5, 2, 204.8), (39, 2, 204.8), (39, 22, 211.8), (5, 22, 211.8)], cls="rail")]
        zd.split(areas, model)
        low = [p for p in areas if max(q[2] for q in p["r"]) < 208]
        self.assertEqual(len(low), 1)
        self.assertEqual(sorted({q[2] for q in low[0]["r"]}), [204.8])

    def test_an_area_on_one_deck_stays_whole(self):
        model = zd.Model(bridge(0, 0, 40, 20, 212.0))
        a = area([(5, 2, 211.8), (35, 2, 211.0), (35, 12, 210.5), (5, 12, 211.5)], cls="rail")
        areas = [a]
        self.assertEqual(zd.split(areas, model), {"areas": 0, "pieces": 0})
        self.assertEqual(len(areas), 1)

    def test_a_sloping_deck_stays_whole(self):
        """Most Legií: the road falls 2.9 m over 139 m and the survey's outline has vertices only at its two ends; the
        ends are more than TOL apart but one deck slopes between them."""
        x0, x1, z0, z1 = 0.0, 140.0, 193.3, 196.3
        tris = np.array([[[x0, 0, z0], [x1, 0, z1], [x1, 20, z1]], [[x0, 0, z0], [x1, 20, z1], [x0, 20, z0]]], float)
        model = zd.Model(SimpleNamespace(tris=tris, ids=[9], owner=np.array([0, 0])))
        a = area([(1, 2, 193.3), (1, 18, 193.3), (139, 18, 196.3), (139, 2, 196.3)])
        areas = [a]
        self.assertEqual(zd.split(areas, model), {"areas": 0, "pieces": 0})
        self.assertEqual(len(areas), 1)


def ramp(zs_end=None, low=None):
    """A ramp 30 x 10 m falling 5 % along x from 205 m, its corners every 10 m; zs_end: the heights of its two corners at
    x = 0 (another deck's edge over it); low: the two corners at x = 30 put there (the storey under it)."""
    pts = [(0, 0), (10, 0), (20, 0), (30, 0), (30, 10), (20, 10), (10, 10), (0, 10)]
    r = [[x, y, round(205.0 - 0.05 * x, 2)] for x, y in pts]
    if zs_end is not None:
        r[0][2] = r[7][2] = zs_end
    if low is not None:
        for q in r:
            if q[0] >= 30:
                q[2] = low
    return {"c": "road", "l": 1, "r": r}


def held(out):
    """storeys's counts, and the reason its one held area was held."""
    c = {k: v for k, v in out.items() if k != "heldAreas"}
    if out["heldAreas"]:
        c["why"] = out["heldAreas"][0]["why"]
    return c


class Storeys(unittest.TestCase):
    def test_two_corners_on_the_deck_over_it_take_the_ramps_plane(self):
        """Hlavní nádraží's road 1258: the ramp's two corners on the Magistrála deck's edge, 3 m up within 3 m."""
        a = ramp(zs_end=208.5)
        checked = {(0, 0, 0): 208.5, (0, 0, 7): 208.5, (0, 0, 3): 203.5}
        out = zd.storeys([a], ground, checked)
        self.assertEqual(held(out), {"areas": 1, "vertices": 2, "held": 0, "found": 1})
        self.assertAlmostEqual(a["r"][0][2], 205.0)
        self.assertAlmostEqual(a["r"][7][2], 205.0)
        self.assertEqual(set(checked), {(0, 0, 3)})

    def test_the_storey_below_takes_the_decks_plane(self):
        """The issue's case: the outline's corners on the floor under the deck go up to its plane."""
        a = ramp(low=GROUND)
        out = zd.storeys([a], ground)
        self.assertEqual(out["vertices"], 2)
        self.assertAlmostEqual(a["r"][3][2], 203.5)
        self.assertAlmostEqual(a["r"][4][2], 203.5)

    def test_never_down_to_the_storey_below(self):
        """The longest storey on the ground and a shorter one over it: the area stays, held."""
        a = ramp(zs_end=208.5)
        for q in a["r"]:
            q[2] = GROUND if q[2] < 206 else DECK
        before = [q[2] for q in a["r"]]
        out = zd.storeys([a], ground)
        self.assertEqual(held(out), {"areas": 0, "vertices": 0, "held": 1, "found": 1, "why": "on the ground"})
        self.assertEqual([q[2] for q in a["r"]], before)

    def test_never_under_the_ground(self):
        """Národní divadlo's bridgehead: two corners on the street, the longest storey by the quay 5 m under it; lowered
        to that storey's plane they would be under the ground: they stay."""
        a = ramp(zs_end=208.5)

        def street(x, y):
            return np.where(np.asarray(x) < 5, 208.0, 190.0)
        out = zd.storeys([a], street)
        self.assertEqual(held(out), {"areas": 0, "vertices": 0, "held": 1, "found": 1, "why": "under the ground"})
        self.assertEqual(a["r"][0][2], 208.5)

    def surface(self, f):
        """A Surface whose model reads f(x, y) (plus the model's offset) at each corner's point inside its area."""
        class Dsm:
            def sample(self, E, N):
                return np.asarray(f(np.asarray(E, float), np.asarray(N, float)), float) + zd.SURFACE_OFFSET

        class Id:
            def to_jtsk(self, x, y):
                return np.asarray(x, float), np.asarray(y, float)
        return zd.Surface(Dsm(), Id(), ground=ground)

    def test_under_another_deck_the_surface_sees_that_one(self):
        """Hlavní nádraží: the surface 208.5 m over the two corners, the ramp's own elsewhere: they take the ramp's plane."""
        a = ramp(zs_end=208.5)
        sf = self.surface(lambda x, y: np.where(x < 5, 208.5, 205.0 - 0.05 * x))
        self.assertEqual(zd.storeys([a], ground, surface=sf)["vertices"], 2)
        self.assertAlmostEqual(a["r"][0][2], 205.0)

    def test_nothing_goes_up_over_the_surface(self):
        """Výtoň: the surface sees the floor where a run would go up to the area's longest storey: it stays."""
        a = ramp(low=GROUND)
        sf = self.surface(lambda x, y: np.where(x > 25, GROUND, 205.0 - 0.05 * x))
        out = zd.storeys([a], ground, surface=sf)
        self.assertEqual(held(out), {"areas": 0, "vertices": 0, "held": 1, "found": 1, "why": "over the surface"})
        self.assertEqual(a["r"][3][2], GROUND)

    def test_the_surface_sees_the_runs_storey(self):
        """The surface on the run's heights and off the longest storey's by metres: the run's is the deck; it stays."""
        a = ramp(zs_end=208.5)
        sf = self.surface(lambda x, y: np.full(np.shape(x), 208.5))
        out = zd.storeys([a], ground, surface=sf)
        self.assertEqual(held(out), {"areas": 0, "vertices": 0, "held": 1, "found": 1, "why": "the surface's storey"})
        self.assertEqual(a["r"][0][2], 208.5)

    def test_a_ramp_without_steps_stays(self):
        """10 m up over 100 m in corners 20 m apart: a slope, no step; 3 m over 20 m (15 %) is none either."""
        a = area([(x, 0, GROUND + 0.1 * x) for x in range(0, 101, 20)] + [(x, 10, GROUND + 0.1 * x) for x in range(100, -1, -20)])
        b = area([(0, 0, DECK), (20, 0, DECK + 3), (20, 10, DECK + 3), (0, 10, DECK)])
        out = zd.storeys([a, b], ground)
        self.assertEqual(held(out), {"areas": 0, "vertices": 0, "held": 0, "found": 0})

    def test_not_decks_and_level_0(self):
        a, b = ramp(zs_end=208.5), ramp(zs_end=208.5)
        a["c"], b["l"] = "wall", 0
        self.assertEqual(zd.storeys([a, b], ground)["vertices"], 0)

    def test_the_plane_along_one_side(self):
        """The own storey one straight side: the run off it takes the line along it, no tilt across."""
        r = ([[x, 0, 205.0 - 0.05 * x] for x in (0, 10, 20, 30)] + [[30, 1, 203.5], [20, 1, 208.0], [10, 1, 208.0]]
             + [[0, 1, 205.0]])
        a = area(r)
        self.assertEqual(zd.storeys([a], ground)["vertices"], 2)
        self.assertAlmostEqual(a["r"][5][2], 204.0)
        self.assertAlmostEqual(a["r"][6][2], 204.5)


class Invent(unittest.TestCase):
    """A deck the survey does not draw where a car road runs on a structure the surface model sees (#1018)."""

    def surface(self, f):
        class Dsm:
            def sample(self, E, N):
                return np.asarray(f(np.asarray(E, float), np.asarray(N, float)), float) + zd.SURFACE_OFFSET

        class Id:
            def to_jtsk(self, x, y):
                return np.asarray(x, float), np.asarray(y, float)
        return zd.Surface(Dsm(), Id(), ground=ground)

    ROAD = {"p": [[0, 0], [100, 0]], "w": 8, "c": 1}

    @staticmethod
    def cutting(x, y):
        """The terrain: 200 m, a cutting 8 m deep from x 40 to 60."""
        x = np.asarray(x, float)
        return np.where((x > 40) & (x < 60), 192.0, GROUND)

    def test_the_rest_of_a_bridge_the_survey_draws_half_of(self):
        """Hlavní nádraží's ramp: the survey's deck from the street over the first half of the bridge, 0.4 m over the
        surface model; the rest invented at the surface model's height, and both on one offset from it, blended from
        the survey deck's 0.4 m at its abutment (x 36, 4 m before the road comes on) to the street's height where it
        leaves (x 60). The survey's deck gives the road's band over the run to the deck along it, cut at x 40.5."""
        deck = area([(38, -4, 200.4), (50, -4, 200.4), (50, 4, 200.4), (38, 4, 200.4)])
        areas = [deck]
        out = zd.invent(areas, [self.ROAD], self.surface(lambda x, y: np.full(np.shape(x), 200.0)), self.cutting)
        self.assertEqual((out["areas"], out["roads"], out["moved"], out["cut"]), (1, 1, 4, 1))
        r = np.asarray(deck["r"], float)
        self.assertEqual((r[:, 0].min(), r[:, 0].max()), (38, 40.5))
        self.assertTrue(np.allclose(r[:, 2], 200 + 0.4 * (60 - r[:, 0]) / 24, atol=0.015))
        new = np.asarray(areas[1]["r"], float)
        self.assertEqual((areas[1]["l"], areas[1]["c"], areas[1]["inv"]), (1, "road", 1))
        self.assertAlmostEqual(new[:, 0].min(), 40.5, delta=0.1)
        self.assertAlmostEqual(new[:, 0].max(), 59.5, delta=0.6)
        self.assertAlmostEqual(new[np.argmin(new[:, 0]), 2], 200.325, delta=0.01)
        mid = np.abs(new[:, 0] - 50) < 1.5
        self.assertTrue(np.allclose(new[mid, 2], 200.167, atol=0.04))
        self.assertLess(new[np.argmax(new[:, 0]), 2], 200.05)  # (the street there: the terrain, the surface's)
        self.assertAlmostEqual(new[:, 1].max() - new[:, 1].min(), 8, delta=0.1)

    def test_a_road_at_terrain_height_needs_no_survey_interpolation(self):
        street = area([(0, -4, 200), (100, -4, 200), (100, 4, 200), (0, 4, 200)], level=0)

        def flat(x, y):
            return np.full(np.shape(x), 200.0)

        with patch.object(zd, "_deck_z", side_effect=AssertionError):
            out = zd.invent([street], [self.ROAD], self.surface(flat), flat)
        self.assertEqual(out["areas"], 0)

    def test_a_bridge_the_survey_draws_whole_is_left_to_it(self):
        deck = area([(38, -4, 200.4), (62, -4, 200.4), (62, 4, 200.4), (38, 4, 200.4)])
        areas = [deck]
        out = zd.invent(areas, [self.ROAD], self.surface(lambda x, y: np.full(np.shape(x), 200.0)), self.cutting)
        self.assertEqual((out["areas"], out["moved"], out["cut"], len(areas)), (0, 0, 0, 1))
        self.assertEqual([q[2] for q in deck["r"]], [200.4] * 4)

    def test_a_deck_over_the_road_keeps_its_outline(self):
        """A survey road deck 5 m over the road's profile (a bridge over the ramp) is not cut, the band goes round it."""
        over = area([(45, -4, 205.0), (48, -4, 205.0), (48, 4, 205.0), (45, 4, 205.0)])
        areas = [over]
        out = zd.invent(areas, [self.ROAD], self.surface(lambda x, y: np.full(np.shape(x), 200.0)), self.cutting)
        self.assertEqual((out["cut"], len(over["r"])), (0, 4))
        self.assertEqual(out["areas"], 2)

    def test_the_end_meets_the_street_not_a_road_drawn_down_into_the_cutting(self):
        """Hlavní nádraží's ramp: where it leaves the deck, the survey draws the connector's road at level 0 going down
        into the cutting under it; the deck ends at the terrain's height, which the street keeps, not 0.5 m under it."""
        conn = area([(55, -4, 192.0), (75, -4, 199.0), (75, 4, 199.0), (55, 4, 192.0)], level=0)
        areas = [conn]
        out = zd.invent(areas, [self.ROAD], self.surface(lambda x, y: np.full(np.shape(x), 200.0)), self.cutting)
        self.assertEqual(out["areas"], 1)
        new = np.asarray(areas[1]["r"], float)
        self.assertGreater(new[np.argmax(new[:, 0]), 2], 199.9)

    def test_a_street_under_a_bridge(self):
        """The surface steps up to the bridge over the street: the road does not come onto it, nothing is invented."""
        bridge = lambda x, y: np.where((np.asarray(x) > 40) & (np.asarray(x) < 60), 207.0, GROUND)  # noqa: E731
        areas = []
        out = zd.invent(areas, [self.ROAD], self.surface(bridge), ground)
        self.assertEqual(out["areas"], 0)

    def test_a_bridge_the_survey_does_not_draw(self):
        areas = []
        out = zd.invent(areas, [self.ROAD], self.surface(lambda x, y: np.full(np.shape(x), 200.0)), self.cutting)
        self.assertEqual(out["areas"], 1)
        new = np.asarray(areas[0]["r"], float)
        self.assertAlmostEqual(new[:, 0].min(), 40.5, delta=0.6)
        self.assertTrue(np.allclose(new[:, 2], 200.0, atol=0.01))

    def test_a_culvert_the_survey_draws_the_street_over(self):
        """The terrain dips under the road, the survey draws the street across at its level: no deck."""
        street = area([(30, -4, 200.0), (70, -4, 200.0), (70, 4, 200.0), (30, 4, 200.0)], level=0)
        areas = [street]
        out = zd.invent(areas, [self.ROAD], self.surface(lambda x, y: np.full(np.shape(x), 200.0)), self.cutting)
        self.assertEqual(out["areas"], 0)

    def test_not_a_bridge_or_a_footway(self):
        areas = []
        roads = [dict(self.ROAD, b=1), dict(self.ROAD, f=1, c=0), dict(self.ROAD, w=3)]
        out = zd.invent(areas, roads, self.surface(lambda x, y: np.full(np.shape(x), 200.0)), self.cutting)
        self.assertEqual(out["areas"], 0)


class Align(unittest.TestCase):
    """One structure, one surface (#1018): a way over a structure's decks gives its corners one profile."""

    @staticmethod
    def surface(f):
        class Dsm:
            def sample(self, E, N):
                return np.asarray(f(np.asarray(E, float), np.asarray(N, float)), float) + zd.SURFACE_OFFSET

        class Id:
            def to_jtsk(self, x, y):
                return np.asarray(x, float), np.asarray(y, float)
        return zd.Surface(Dsm(), Id(), ground=ground)

    NO = (np.zeros(0), np.zeros(0), np.zeros(0))
    ROAD = {"p": [[0, 0], [60, 0]], "w": 8, "c": 1, "b": 1}

    def test_a_bridge_crumpled_by_its_corners_is_one_slope(self):
        """Těšnov's Magistrála: the survey's corners 0.3-1.3 m under the surface model, unevenly; the carriageway and
        its sidewalk take the surface's slope at the level of the street past the bridge's end (0.1 m under the
        surface there), the sidewalk a kerb over it."""
        slope = lambda x, y: 210.0 + 0.05 * np.asarray(x)  # noqa: E731
        noise = [0.0, -0.6, 0.3, -0.9, 0.1, -0.4]
        road = area([(x, -4, 209.6 + 0.05 * x + n) for x, n in zip(range(0, 60, 10), noise)]
                    + [(x, 4, 209.6 + 0.05 * x - n) for x, n in zip(range(50, -10, -10), noise)])
        walk = area([(0, 4, 209.8), (50, 4, 212.4), (50, 7, 212.2), (0, 7, 209.7)], cls="sidewalk")
        areas = [road, walk]
        street = lambda x, y: np.where(np.asarray(x) > 50, 209.9 + 0.05 * np.asarray(x), 200.0)  # noqa: E731
        out = zd.align(areas, [self.ROAD], [], self.surface(slope), self.NO, street)
        self.assertGreater(out["moved"], 10)
        r = np.asarray(road["r"], float)
        off = r[:, 2] - (210.0 + 0.05 * r[:, 0])
        k = (r[:, 0] > 5) & (r[:, 0] < 45)
        fit = np.polyval(np.polyfit(r[k, 0], off[k], 1), r[k, 0])
        self.assertLess(np.abs(off[k] - fit).max(), 0.02)  # (the offset straight along it: no crumple)
        self.assertLess(abs(np.median(off[k]) + 0.1), 0.03)  # (the street's level at the end, not the survey's corners')
        w = np.asarray(walk["r"], float)
        far = (np.abs(w[:, 1]) > 4.5) & (w[:, 0] > 5) & (w[:, 0] < 45)
        e = r[r[:, 1] > 3.9]
        e = e[np.argsort(e[:, 0])]
        self.assertTrue(np.allclose(w[far, 2] - np.interp(w[far, 0], e[:, 0], e[:, 2]), zd.KERB, atol=0.03))

    def test_a_tram_deck_lies_at_its_rails_and_the_flyover_over_it_stays(self):
        """A tram's decks within 1 m of its rails take them; Těšnov's Magistrála 6 m over the track is not its deck."""
        rails = (np.arange(0, 61, 2.0), np.zeros(31), 200.0 + 0.02 * np.arange(0, 61, 2.0))
        bed = area([(0, -2, 199.6), (60, -2, 201.5), (60, 2, 200.9), (0, 2, 200.3)], cls="tram")
        fly = area([(20, -10, 206.0), (40, -10, 206.0), (40, 10, 206.0), (20, 10, 206.0)])
        areas = [bed, fly]
        flat = lambda x, y: np.full(np.shape(x), 206.0)  # noqa: E731
        zd.align(areas, [], [[[0, 0], [60, 0]]], self.surface(flat), rails, lambda x, y: np.full(np.shape(x), 194.0))
        b = np.asarray(bed["r"], float)
        self.assertTrue(np.allclose(b[:, 2], 200.0 + 0.02 * b[:, 0], atol=0.08))
        self.assertEqual([q[2] for q in fly["r"]], [206.0] * 4)

    def test_a_track_lays_every_deck_at_its_rails_not_only_the_nearest(self):
        """Trojský most: the bridge's outline at the rails and the tram's body in it 0.4 m under them; both take the
        rails, the body's long edges with a corner every few metres."""
        track = {"p": [[0, 0], [60, 0]], "z": (200.0 + 0.03 * np.arange(0, 61, 2.0)).tolist(), "step": 2.0}
        outline = area([(0, -15, 200.0), (60, -15, 201.8), (60, 15, 201.8), (0, 15, 200.0)], cls="deck")
        body = area([(0, -3, 199.6), (60, -3, 201.4), (60, 3, 201.4), (0, 3, 199.6)], cls="tram")
        areas = [outline, body]
        zd.align(areas, [], [track], None, self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        b = np.asarray(body["r"], float)
        self.assertGreater(len(b), 20)
        self.assertTrue(np.allclose(b[:, 2], 200.0 + 0.03 * b[:, 0], atol=0.03))
        o = np.asarray(outline["r"], float)
        self.assertTrue(np.allclose(o[:, 2], 200.0 + 0.03 * o[:, 0], atol=0.03))

    def test_a_decks_end_past_the_end_of_its_way_is_laid_too(self):
        """A bridge's way that ends where OSM's bridge ends, the deck's end askew to it 3 m further: its end corners
        take the way's grade carried straight on, not the survey's 0.5 m under it."""
        track = {"p": [[0, 0], [40, 0]], "z": (200.0 + 0.05 * np.arange(0, 41, 2.0)).tolist(), "step": 2.0}
        body = area([(-1, -3, 199.4), (40, -3, 201.9), (40, 3, 201.9), (-3, 3, 199.3)], cls="tram")
        zd.align([body], [], [track], None, self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        b = np.asarray(body["r"], float)
        self.assertTrue(np.allclose(b[:, 2], 200.0 + 0.05 * b[:, 0], atol=0.03), b[np.argmax(np.abs(b[:, 2] - 200.0 - 0.05 * b[:, 0]))])

    def test_a_decks_end_that_is_a_seam_with_the_next_deck_is_not_reached_past_the_way(self):
        """As above, but the way's line goes on over another deck there (a link leaving a carriageway's deck): the
        seam's corners, 3 m before the way's start, stay the survey's."""
        track = {"p": [[0, 0], [40, 0]], "z": (200.0 + 0.05 * np.arange(0, 41, 2.0)).tolist(), "step": 2.0}
        body = area([(-3, -3, 199.4), (40, -3, 201.9), (40, 3, 201.9), (-3, 3, 199.4)], cls="tram")
        other = area([(-30, -8, 199.4), (-3, -8, 199.4), (-3, 8, 199.4), (-30, 8, 199.4)])
        zd.align([body, other], [], [track], None, self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        b = {(q[0], q[1]): q[2] for q in body["r"]}
        self.assertEqual((b[(-3, -3)], b[(-3, 3)]), (199.4, 199.4))
        self.assertAlmostEqual(b[(40, -3)], 202.0, delta=0.03)

    def test_a_tracks_wide_deck_with_no_road_takes_the_rails_out_to_its_far_corners(self):
        """Dvorecký most's end: a deck 24 m wide under a track and no car road, its far corners 0.25 m over the rails
        take the rails' height; a corner a storey's step off them (0.8 m) stays."""
        track = {"p": [[0, 0], [60, 0]], "z": (200.0 + 0.03 * np.arange(0, 61, 2.0)).tolist(), "step": 2.0}
        deck = area([(0, -12, 200.25), (60, -12, 202.05), (60, 12, 202.05), (30, 12, 201.15), (0, 12, 200.25)])
        zd.align([deck], [], [track], None, self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        d = np.asarray(deck["r"], float)
        self.assertTrue(np.allclose(d[:, 2], 200.0 + 0.03 * d[:, 0], atol=0.03))
        high = area([(0, -12, 200.8), (60, -12, 202.6), (60, 12, 202.6), (0, 12, 200.8)])
        zd.align([high], [], [track], None, self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        self.assertEqual([q[2] for q in high["r"]], [200.8, 202.6, 202.6, 200.8])

    def test_a_bridge_with_a_track_is_fitted_from_its_rails(self):
        """A road bridge with the track beside the carriageway: the surface model reads 0.3 m over the solved rails; the
        road and its sidewalk take the rails' height (the sidewalk a kerb up), not the surface's."""
        track = {"p": [[0, 5], [60, 5]], "z": (200.0 + 0.01 * np.arange(0, 61, 2.0)).tolist(), "step": 2.0}
        bed = area([(0, 3, 200.2), (60, 3, 200.9), (60, 7, 200.9), (0, 7, 200.2)], cls="tram")
        road = area([(0, -4, 200.4), (60, -4, 200.8), (60, 3, 200.8), (0, 3, 200.4)])
        walk = area([(0, -7, 200.5), (60, -7, 201.1), (60, -4, 201.1), (0, -4, 200.5)], cls="sidewalk")
        areas = [bed, road, walk]
        surf = self.surface(lambda x, y: 200.3 + 0.01 * np.asarray(x))
        out = zd.align(areas, [dict(self.ROAD, w=7)], [track], surf, self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        self.assertEqual(out["railed"], 1)
        for a, up in ((bed, 0.0), (road, 0.0)):
            r = np.asarray(a["r"], float)
            r = r[(r[:, 0] > 2) & (r[:, 0] < 58)]
            self.assertTrue(np.allclose(r[:, 2], 200.0 + 0.01 * r[:, 0] + up, atol=0.03), a["c"])
        w = np.asarray(walk["r"], float)
        out_edge = w[(w[:, 1] < -6) & (w[:, 0] > 2) & (w[:, 0] < 58)]
        self.assertTrue(np.allclose(out_edge[:, 2], 200.0 + 0.01 * out_edge[:, 0] + zd.KERB, atol=0.03))

    def test_a_track_on_a_structure_with_no_deck_gets_one_and_the_bridge_road_beside_it(self):
        """Libeňský most's east part: the rails 8 m over the ground from x 10 to 50, no deck in the survey or the surface
        model; the track's band becomes a deck at its rails, and OSM's bridge road 6 m beside it one at the same height."""
        track = {"p": [[0, 0], [60, 0]], "z": [205.0] * 31, "step": 2.0}
        cut = lambda x, y: np.where((np.asarray(x) > 10) & (np.asarray(x) < 50), 197.0, 205.0)  # noqa: E731
        road = {"p": [[0, 6], [60, 6]], "w": 6, "c": 1, "b": 1}
        areas = []
        out = zd.align(areas, [road], [track], self.surface(cut), self.NO, cut)
        self.assertEqual(out["filled"], 2)
        got = {a["c"]: np.asarray(a["r"], float) for a in areas}
        self.assertEqual(sorted(got), ["road", "tram"])
        for c, (y0, y1) in (("tram", (-1.6, 1.6)), ("road", (3, 9))):
            r = got[c]
            self.assertTrue(np.allclose(r[:, 2], 205.0, atol=0.02), c)
            self.assertTrue(10 <= r[:, 0].min() <= 12 and 48 <= r[:, 0].max() <= 50, c)
            self.assertTrue(np.isclose(r[:, 1].min(), y0, atol=0.1) and np.isclose(r[:, 1].max(), y1, atol=0.1), c)

    @staticmethod
    def span(y, z, kind="road", x0=0.0, x1=60.0):
        """One of the archive's street lines along the bridge (tools/dtmp_lines.py `lines`)."""
        return {"kind": kind, "coords": [(x0, y, z), ((x0 + x1) / 2, y, z), (x1, y, z)]}

    def across(self, lines):
        """Libeňský most's east part with two tracks 3 m apart and the archive's lines: the areas by class."""
        tracks = [{"p": [[0, y], [60, y]], "z": [205.0] * 31, "step": 2.0} for y in (0, 3)]
        cut = lambda x, y: np.where((np.asarray(x) > 10) & (np.asarray(x) < 50), 197.0, 205.0)  # noqa: E731
        areas = []
        out = zd.align(areas, [], tracks, self.surface(cut), self.NO, cut, lines=lines)
        by = {}
        for a in areas:
            self.assertEqual(a["inv"], 2)
            by.setdefault(a["c"], []).append(np.asarray(a["r"], float))
        return out, by

    def test_a_made_decks_carriageway_and_sidewalks_come_from_the_archives_lines(self):
        """The kerbs 4.2 and 4 m beside the two tracks' bands, the bridge's edges 3.2 and 3.4 m further, the edge's
        outer face 0.4 m past it; a line of the street under the bridge and one the survey did not see are no part of
        it. The carriageway between the bands and the kerbs, the sidewalks from the kerbs to the outer face, each
        corner at its line's height."""
        lines = [self.span(-5.8, 204.95), self.span(8.6, 204.95), self.span(-9.0, 205.10), self.span(-9.4, 205.20),
                 self.span(12.0, 205.10), self.span(-1.1, 199.0), self.span(6.0, 205.0, "road-unseen"),
                 self.span(14.0, 200.0)]
        out, by = self.across(lines)
        self.assertEqual((out["filled"], out["across"]), (2, 4))
        self.assertEqual({c: len(v) for c, v in by.items()}, {"tram": 2, "road": 2, "sidewalk": 2})
        for c, spans in (("road", [(-5.8, -1.6), (4.6, 8.6)]), ("sidewalk", [(-9.4, -5.8), (8.6, 12.0)])):
            got = sorted((round(float(r[:, 1].min()), 1), round(float(r[:, 1].max()), 1)) for r in by[c])
            self.assertEqual(got, spans, c)
            for r in by[c]:
                self.assertTrue(10 <= r[:, 0].min() <= 13 and 47 <= r[:, 0].max() <= 50, c)
        for r in by["road"]:
            inner = np.abs(r[:, 1] - np.clip(r[:, 1], -1.6, 4.6)) < 0.05
            self.assertTrue(np.allclose(r[inner, 2], 205.0, atol=0.02))    # the band's edge: the rails
            self.assertTrue(np.allclose(r[~inner, 2], 204.95, atol=0.02))  # the kerb line's own height
        left = min(by["sidewalk"], key=lambda r: r[:, 1].min())
        self.assertTrue(np.allclose(left[left[:, 1] < -9.3, 2], 205.20, atol=0.02))
        self.assertTrue(np.allclose(left[left[:, 1] > -5.9, 2], 204.95, atol=0.02))

    def test_a_sidewalk_goes_on_where_the_archives_edge_line_leaves_the_decks_level(self):
        """Libeňský most's east part: the edge line drawn 5-7 m down for 10-15 m at a time; the sidewalk keeps the
        width and rise of the sections either side."""
        lines = [self.span(-5.8, 204.95), self.span(8.6, 204.95), self.span(12.0, 205.10),
                 self.span(-9.0, 205.10, x1=24.0), self.span(-9.0, 199.0, x0=24.0, x1=36.0), self.span(-9.0, 205.10, x0=36.0)]
        out, by = self.across(lines)
        self.assertEqual(len(by["sidewalk"]), 2)
        left = min(by["sidewalk"], key=lambda r: r[:, 1].min())
        mid = left[(left[:, 0] > 26) & (left[:, 0] < 34) & (left[:, 1] < -8.9)]
        self.assertGreater(len(mid), 1)
        self.assertTrue(np.allclose(mid[:, 2], 205.10, atol=0.02))

    def test_a_structure_ends_at_its_edge_line(self):
        """A bridge's edge line as the kerb, its other face 0.4 m past it, and a road line of another structure at the
        deck's level 3 m further: nothing is made past the edge (its 0.4 m of parapet is no deck). Lines of another
        level alone make nothing."""
        lines = [self.span(-5.8, 204.95, "bridge"), self.span(-6.2, 204.95, "bridge"), self.span(-9.0, 205.0),
                 self.span(8.6, 204.95, "railing"), self.span(11.0, 205.0)]
        out, by = self.across(lines)
        self.assertNotIn("sidewalk", by)
        self.assertEqual(sorted((round(float(r[:, 1].min()), 1), round(float(r[:, 1].max()), 1)) for r in by["road"]),
                         [(-5.8, -1.6), (4.6, 8.6)])
        out, by = self.across([self.span(-5.8, 199.0), self.span(8.6, 207.0)])
        self.assertEqual((sorted(by), out.get("across", 0)), (["tram"], 0))

    def test_a_road_with_no_deck_takes_its_kerb_lines_height_not_the_rails(self):
        """By Nový Hloubětín: OSM's bridge road 6 m beside a track on a structure with no deck, its kerb lines 0.25 m
        under the rails (a raised bed). With the lines the road's band lies at its kerbs; without them, at the rails.
        A kerb line of the sidewalk's far edge, 1.1 m down just past the band's edge, is not the road's."""
        track = {"p": [[0, 0], [60, 0]], "z": [205.0] * 31, "step": 2.0}
        cut = lambda x, y: np.where((np.asarray(x) > 10) & (np.asarray(x) < 50), 197.0, 205.0)  # noqa: E731
        road = {"p": [[0, 6], [60, 6]], "w": 6, "c": 1, "b": 1}
        lines = [self.span(3.2, 204.75), self.span(7.9, 204.75), self.span(9.2, 203.9)]
        for given, z in ((None, 205.0), (lines, 204.75)):
            areas = []
            out = zd.align(areas, [road], [track], self.surface(cut), self.NO, cut, lines=given)
            band = max((np.asarray(a["r"], float) for a in areas if a["c"] == "road"), key=len)
            self.assertTrue(np.allclose(band[:, 2], z, atol=0.03), (given is not None, band[:, 2].min(), band[:, 2].max()))
            self.assertEqual(out.get("lined", 0), int(given is not None))

    def test_a_line_crossing_the_structure_is_no_kerb(self):
        """By Nový Hloubětín: a line at the deck's level that one section alone meets, 4 m out, the sections beside it
        nothing: no spike out to it. The same line along the bridge is its kerb."""
        for x0 in np.arange(27.0, 31.0, 0.5):  # (wherever the sections fall, at most one meets it)
            out, by = self.across([{"kind": "road", "coords": [(x0, 6.0, 205.0), (x0 + 2.5, 10.0, 205.0)]}])
            self.assertEqual((sorted(by), out.get("across", 0)), (["tram"], 0), x0)
        out, by = self.across([self.span(8.6, 205.0)])
        self.assertEqual((sorted(by), out["across"]), (["road", "tram"], 1))

    def test_a_decks_tip_past_an_end_far_askew_is_laid_too(self):
        """Povltavská's bridge over the tracks by Trojská: the deck's end 16 m askew to its way, the corner at its tip
        8 m before the way comes onto the deck and the survey's 1.8 m under the rest: laid with the deck, as far as
        the deck the way reads at its end goes on beside it."""
        deck = area([(7, -4, 208.2), (60, -4, 210.0), (60, 4, 210.0), (23, 4, 210.0)])
        areas = [deck]
        flat = lambda x, y: np.full(np.shape(x), 210.0)  # noqa: E731
        zd.align(areas, [self.ROAD], [], self.surface(flat), self.NO, lambda x, y: np.full(np.shape(x), 202.0))
        r = np.asarray(areas[0]["r"], float)
        tip = r[np.argmin(r[:, 0])]
        self.assertTrue(np.allclose(tip[:2], (7, -4)))
        self.assertAlmostEqual(tip[2], 210.0, delta=0.05)
        self.assertTrue(np.allclose(r[:, 2], 210.0, atol=0.05))

    def test_a_deck_is_level_across_its_way_out_to_its_bays_and_the_sidewalk_beside_it(self):
        """Libeňský most's west part: a bay at the stairs' head, its corners 9 m from the way's axis and 2.6 m down
        (the survey's heights there are the stairs', not the deck's), and a sidewalk 8 m wide beside the carriageway,
        its far edge crumpled by 0.9 m. Every corner of the deck the way drives lies at the way's profile, and the
        sidewalk that touches it a kerb over it (the maintainer, 2026-12-07: little to no tilt across; a sidewalk at
        kerb height from the road's surface). A deck a storey down that only touches it in plan stays."""
        flat = lambda x, y: np.full(np.shape(x), 210.0)  # noqa: E731
        low = lambda x, y: np.full(np.shape(x), 202.0)  # noqa: E731
        road = area([(0, -4, 210.0), (60, -4, 210.0), (60, 4, 210.0), (35, 4, 210.0), (35, 9, 207.4), (25, 9, 207.4),
                     (25, 4, 210.0), (0, 4, 210.0)])
        walk = area([(0, -4, 210.1), (0, -12, 210.6), (60, -12, 209.7), (60, -4, 210.3)], cls="sidewalk")
        under = area([(0, 4, 205.0), (20, 4, 205.0), (20, 14, 205.0), (0, 14, 205.0)])
        areas = [road, walk, under]
        out = zd.align(areas, [self.ROAD], [], self.surface(flat), self.NO, low)
        self.assertGreater(out["whole"], 0)
        self.assertTrue(np.allclose(np.asarray(road["r"], float)[:, 2], 210.0, atol=0.03))
        self.assertTrue(np.allclose(np.asarray(walk["r"], float)[:, 2], 210.0 + zd.KERB, atol=0.03))
        self.assertTrue(np.allclose(np.asarray(under["r"], float)[:, 2], 205.0))

    def test_an_outlines_corners_at_another_ways_level_are_that_ways(self):
        """The Magistrála's bridge outline by Hlavní nádraží runs on under its link, 6 m down, for a quarter of its
        length (so the link is not one of the ways that drive the outline): those corners lie within the link's
        reach, and stay; they are no feature on the Magistrála's deck."""
        f = lambda x, y: np.where((np.asarray(y) > 5.5) & (np.asarray(x) > 44), 204.0, 210.0)  # noqa: E731
        low = lambda x, y: np.full(np.shape(x), 195.0)  # noqa: E731
        link = {"p": [[45, 10], [60, 10]], "w": 6, "c": 1, "b": 1}
        high = area([(0, -4, 210.0), (60, -4, 210.0), (60, 4, 210.0), (0, 4, 210.0)])
        under = area([(45, 7, 204.0), (60, 7, 204.0), (60, 13, 204.0), (45, 13, 204.0)])
        outline = area([(0, -4, 210.0), (20, -4, 210.0), (40, -4, 210.0), (60, -4, 210.0), (60, 13, 204.0), (45, 13, 204.0),
                        (45, 5, 210.0), (0, 5, 210.0)], cls="deck")
        zd.align([high, under, outline], [self.ROAD, link], [], self.surface(f), self.NO, low)
        o = {(q[0], q[1]): q[2] for q in outline["r"]}
        self.assertEqual((o[(60, 13)], o[(45, 13)]), (204.0, 204.0))

    def test_a_long_stretch_of_corners_a_storey_off_is_another_level_not_a_feature(self):
        """The same outline coming 6 m down along 40 m with no way mapped there (a street the structure comes down to):
        too long for a bay or a stairs' head, it stays; 10 m of it would be a feature and be laid."""
        flat = lambda x, y: np.full(np.shape(x), 210.0)  # noqa: E731
        low = lambda x, y: np.full(np.shape(x), 195.0)  # noqa: E731
        for x0, z in ((20, 204.0), (50, 210.0)):
            high = area([(0, -4, 210.0), (60, -4, 210.0), (60, 4, 210.0), (0, 4, 210.0)])
            outline = area([(0, -4, 210.0), (20, -4, 210.0), (40, -4, 210.0), (60, -4, 210.0), (60, 5, 210.0), (60, 13, 204.0),
                            (x0, 13, 204.0), (x0, 5, 210.0), (0, 5, 210.0)], cls="deck")
            zd.align([high, outline], [self.ROAD], [], self.surface(flat), self.NO, low)
            o = {(q[0], q[1]): q[2] for q in outline["r"]}
            self.assertAlmostEqual(o[(60, 13)], z, delta=0.03, msg=x0)
            self.assertAlmostEqual(o[(x0, 13)], z, delta=0.03, msg=x0)

    def test_a_short_piece_of_outline_no_way_reaches_lies_straight_between_its_laid_ends(self):
        """Barrandovský most's ramps: a line of corners across the deck 0.3 m up, 10 m past where one way ends and 10 m
        before the next begins, and a tab on the edge there 1.4 m up: straight between the corners the two ways lay.
        The same corners with 60 m of outline between the ways' reaches stay: another part of the structure."""
        flat = lambda x, y: np.full(np.shape(x), 210.0)  # noqa: E731
        low = lambda x, y: np.full(np.shape(x), 202.0)  # noqa: E731
        for gap, z in ((20, 210.0), (60, 210.3)):
            x1 = 45 + gap
            ways = [{"p": [[0, 0], [45, 0]], "w": 8, "c": 1, "b": 1}, {"p": [[x1, 0], [x1 + 45, 0]], "w": 8, "c": 1, "b": 1}]
            xm = 45 + gap / 2
            deck = area([(0, -4, 210.0), (45, -4, 210.0), (xm, -4, 210.3), (x1, -4, 210.0), (x1 + 45, -4, 210.0),
                         (x1 + 45, 4, 210.0), (x1, 4, 210.0), (xm + 1, 4, 210.3), (xm, 5, 211.4), (xm - 1, 4, 210.3),
                         (45, 4, 210.0), (0, 4, 210.0)])
            out = zd.align([deck], ways, [], self.surface(flat), self.NO, low)
            d = {(q[0], q[1]): q[2] for q in deck["r"]}
            self.assertAlmostEqual(d[(xm, -4)], z, delta=0.03, msg=gap)
            self.assertAlmostEqual(d[(xm, 5)], 210.0 if gap == 20 else 211.4, delta=0.03, msg=gap)
            self.assertEqual(out.get("eased", 0) > 0, gap == 20)

    def test_a_lane_that_ends_on_a_carriageway_takes_its_height_there(self):
        """Barrandovský most: a lane's own profile 0.3 m over the carriageway's where it joins it. Its end comes down
        to the carriageway, eased back along the lane, and so does its deck's seam with the carriageway's; 38 m on it
        is its own again. The carriageway does not move."""
        f = lambda x, y: np.where(np.asarray(y) > 1.0, 210.3, 210.0)  # noqa: E731
        low = lambda x, y: np.full(np.shape(x), 200.0)  # noqa: E731
        lane = {"p": [[30, 2], [30, 40]], "w": 8, "c": 1, "b": 1}
        main = area([(0, -4, 210.0), (60, -4, 210.0), (60, 4, 210.0), (0, 4, 210.0)])
        ramp = area([(26, 4, 210.3), (34, 4, 210.3), (34, 40, 210.3), (26, 40, 210.3)])
        out = zd.align([main, ramp], [self.ROAD, lane], [], self.surface(f), self.NO, low)
        self.assertEqual(out["joined"], 1)
        r = np.asarray(ramp["r"], float)
        self.assertTrue(np.allclose(r[r[:, 1] < 4.5, 2], 210.0, atol=0.02))
        self.assertTrue(np.allclose(r[r[:, 1] > 39.5, 2], 210.3, atol=0.02))
        self.assertTrue(np.allclose(np.asarray(main["r"], float)[:, 2], 210.0, atol=0.02))

    def test_two_decks_that_touch_each_its_own_roads_meet_at_one_height(self):
        """A link's deck beside the Magistrála's by Hlavní nádraží begins 6 m from the Magistrála's axis, past
        JOIN_NEAR: its own profile is 0.3 m over the carriageway's. The seam's corners take the longer road's height,
        the link's deck eased to its own over JOIN_EASE m; the carriageway does not move."""
        f = lambda x, y: np.where(np.asarray(y) > 6.0, 210.3, 210.0)  # noqa: E731
        low = lambda x, y: np.full(np.shape(x), 200.0)  # noqa: E731
        link = {"p": [[30, 7], [30, 47]], "w": 8, "c": 1, "b": 1}
        main = area([(0, -6, 210.0), (60, -6, 210.0), (60, 6, 210.0), (34, 6, 210.0), (26, 6, 210.0), (0, 6, 210.0)])
        ramp = area([(26, 6, 210.3), (34, 6, 210.3), (34, 47, 210.3), (26, 47, 210.3)])
        out = zd.align([main, ramp], [dict(self.ROAD, w=12), link], [], self.surface(f), self.NO, low)
        self.assertEqual((out.get("joined"), out.get("seamed")), (None, 1))
        r = np.asarray(ramp["r"], float)
        self.assertTrue(np.allclose(r[r[:, 1] < 6.5, 2], 210.0, atol=0.02))
        self.assertTrue(np.allclose(r[r[:, 1] > 46.5, 2], 210.3, atol=0.02))
        self.assertTrue(np.allclose(np.asarray(main["r"], float)[:, 2], 210.0, atol=0.02))

    def test_a_short_road_on_a_deck_the_survey_draws_even_takes_the_surveys_line(self):
        """The deck over Divadelní: 12 m of road, the survey's corners level at 193.25 m, the surface model sloping
        1.4 m along it (a car in its cells). The deck stays where the survey has it; a long road takes its profile."""
        slope = lambda x, y: 193.25 + 0.12 * (np.asarray(x) - 6)  # noqa: E731
        low = lambda x, y: np.full(np.shape(x), 188.0)  # noqa: E731
        for length, even in ((12, True), (60, False)):
            xs = list(range(0, length + 1, 3))
            deck = area([(x, -4, 193.25) for x in xs] + [(x, 4, 193.25) for x in reversed(xs)])
            out = zd.align([deck], [{"p": [[0, 0], [length, 0]], "w": 8, "c": 1, "b": 1}], [], self.surface(slope), self.NO, low)
            z = np.asarray(deck["r"], float)[:, 2]
            self.assertEqual((out.get("surveyed", 0), bool(np.allclose(z, 193.25, atol=0.03))), (int(even), even), length)

    def test_a_forks_arm_is_its_own_ways_however_short_beside_the_trunks(self):
        """The ramps by Kartouzská: one outline, a trunk of 200 m and an arm of 46 m with its own way, less than
        DRIVE_SHARE of the trunk's. The arm's way lies on the outline along all its length (DRIVE_OWN), so the arm's
        corners are its: one the survey has 1.5 m under the ramp comes up to it."""
        f = lambda x, y: np.full(np.shape(x), 200.0)  # noqa: E731
        trunk = {"p": [[0, 0], [200, 0]], "w": 8, "c": 1, "b": 1}
        arm = {"p": [[100, 0], [100, 50]], "w": 8, "c": 1, "b": 1}
        fork = area([(0, -4, 200.0), (200, -4, 200.0), (200, 4, 200.0), (104, 4, 200.0), (104, 30, 198.5), (104, 50, 200.0),
                     (96, 50, 200.0), (96, 30, 200.0), (96, 4, 200.0), (0, 4, 200.0)])
        zd.align([fork], [trunk, arm], [], self.surface(f), self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        o = {(q[0], q[1]): q[2] for q in fork["r"]}
        self.assertAlmostEqual(o[(104, 30)], 200.0, delta=0.05)
        # (an arm of SHORT_RUN m or less has no profile of its own to speak of: its corners stay)
        stub = dict(arm, p=[[100, 0], [100, 24]])
        fork = area([(0, -4, 200.0), (200, -4, 200.0), (200, 4, 200.0), (104, 4, 200.0), (104, 14, 198.5), (104, 24, 200.0),
                     (96, 24, 200.0), (96, 14, 200.0), (96, 4, 200.0), (0, 4, 200.0)])
        zd.align([fork], [trunk, stub], [], self.surface(f), self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        self.assertEqual({(q[0], q[1]): q[2] for q in fork["r"]}[(104, 14)], 198.5)

    def test_corners_at_the_height_of_the_bridge_over_a_ramp_do_not_keep_the_ramp_from_its_way(self):
        """The ramp by K Barrandovu, a carriageway on its bridge's outline: two corners of the outline, 5 m apart between edges of 40 and 45 m, carry the
        height of the bridge over it, 3.5 m up. The page's reading of the outline rises towards them, so the way reads
        it off along the middle; the way drives it before and after, so along the middle too, and the corners there
        are laid. The two high corners are a feature by their own length, not by the long edges beside them."""
        f = lambda x, y: np.full(np.shape(x), 200.0)  # noqa: E731
        road = area([(0, -3, 200.0), (90, -3, 200.0), (90, 3, 200.0), (0, 3, 200.0)])
        ramp = area([(0, -4, 200.0), (30, -4, 200.3), (45, -4, 200.3), (60, -4, 200.3), (90, -4, 200.0), (90, 4, 200.0),
                     (50, 4, 203.5), (45, 4, 203.5), (0, 4, 200.0)], cls="deck")
        zd.align([road, ramp], [dict(self.ROAD, p=[[0, 0], [90, 0]])], [], self.surface(f), self.NO,
                 lambda x, y: np.full(np.shape(x), 190.0))
        o = {(q[0], q[1]): q[2] for q in ramp["r"]}
        self.assertEqual((o[(30, -4)], o[(45, -4)], o[(60, -4)]), (200.0, 200.0, 200.0))
        self.assertEqual((o[(45, 4)], o[(50, 4)]), (200.0, 200.0))

    def test_a_track_lays_a_deck_shorter_than_a_roads_shortest(self):
        """A culvert's slab under the track over Motolský potok: 2.8 m along the track, 0.6 m off its rails. A track's
        deck within TRAM_JOIN of its rails is its, from TRAM_MIN m; a road's run needs ALIGN_MIN m."""
        track = {"p": [[0, 0], [40, 0]], "z": [200.0] * 21, "step": 2.0}
        slab = area([(18.6, -3, 199.4), (21.4, -3, 199.4), (21.4, 3, 199.4), (18.6, 3, 199.4)], cls="tram")
        zd.align([slab], [], [track], None, self.NO, lambda x, y: np.full(np.shape(x), 199.8))
        self.assertTrue(np.allclose(np.asarray(slab["r"], float)[:, 2], 200.0, atol=0.03))
        road = area([(18, -4, 199.4), (22, -4, 199.4), (22, 4, 199.4), (18, 4, 199.4)])
        out = zd.align([road], [dict(self.ROAD, p=[[0, 0], [40, 0]])], [], self.surface(lambda x, y: np.full(np.shape(x), 200.0)),
                       self.NO, lambda x, y: np.full(np.shape(x), 195.0))
        self.assertEqual(out["runs"], 0)

    def test_a_hole_in_a_decks_way_is_filled(self):
        """Two decks with 6 m between them over a cutting 8 m down: the band between them becomes a deck."""
        a = area([(0, -4, 210.0), (25, -4, 210.0), (25, 4, 210.0), (0, 4, 210.0)])
        b = area([(31, -4, 210.0), (60, -4, 210.0), (60, 4, 210.0), (31, 4, 210.0)])
        areas = [a, b]
        flat = lambda x, y: np.full(np.shape(x), 210.0)  # noqa: E731
        out = zd.align(areas, [self.ROAD], [], self.surface(flat), self.NO, lambda x, y: np.full(np.shape(x), 202.0))
        self.assertEqual(out["filled"], 1)
        new = np.asarray(areas[2]["r"], float)
        self.assertEqual((areas[2]["inv"], areas[2]["c"]), (2, "road"))
        self.assertTrue(25 - 0.1 <= new[:, 0].min() and new[:, 0].max() <= 31 + 0.1)
        self.assertTrue(np.allclose(new[:, 2], 210.0, atol=0.05))

    def test_ways_that_continue_are_one_chain_a_side_street_is_not(self):
        """Těšnov's Magistrála in short ways, one drawn the other way round; a street off it at a right angle."""
        ws = [{"p": [[0, 0], [40, 0]], "c": 1, "w": 8, "b": 1}, {"p": [[80, 2], [40, 0]], "c": 1, "w": 8},
              {"p": [[40, 0], [40, 30]], "c": 1, "w": 6}]
        ch = sorted(zd._car_chains(ws), key=lambda c: -len(c[0]))
        self.assertEqual(len(ch), 2)
        P, hw, fl = ch[0]
        self.assertEqual((P[0].tolist(), P[-1].tolist(), hw, fl.tolist()), ([0, 0], [80, 2], 4.0, [True, True, False]))

    def test_a_way_comes_onto_its_bridge_after_the_street_under_the_outline(self):
        """The link by Hlavní nádraží: its first metres on the street (194 m) under the deck's outline in plan, then OSM's
        bridge, where it comes onto the deck the surface model sees; the street's level is not held."""
        pd = zd.PageDecks([area([(0, -4, 200.0), (50, -4, 202.0), (50, 4, 202.0), (0, 4, 200.0)])])
        x = np.arange(-10, 40, 1.0)
        z, _, _ = pd.follow(x, np.zeros(len(x)), np.full(len(x), 194.0), x > 5, np.full(len(x), 201.0))
        self.assertTrue(np.isnan(z[x <= 5]).all())
        self.assertTrue(np.isfinite(z[x > 5]).all())

    def test_a_street_under_a_bridge_moves_nothing(self):
        deck = area([(20, -10, 207.0), (40, -10, 207.0), (40, 10, 207.0), (20, 10, 207.0)])
        areas = [deck]
        street = dict(self.ROAD, b=0)
        out = zd.align(areas, [street], [], self.surface(lambda x, y: np.full(np.shape(x), 207.0)), self.NO, ground)
        self.assertEqual((out["runs"], out["moved"], out["filled"]), (0, 0, 0))

    def test_a_tracks_strip_of_a_wide_deck_is_a_deck_of_its_own_on_the_rails(self):
        """A slab under a track, its far edge a kerb's 0.6 m over the rails (which stays): the page reads a deck from
        its outline alone, so the surface along the track stood 0.23-0.35 m over the rails. Cut along the track, the
        strip's corners lie on the rails every few metres and the surface with them; what is left keeps its far edge,
        takes the rails' height along the cut."""
        def fit(strips):
            track = {"p": [[-10, 0], [50, 0]], "z": (199.7 + 0.03 * np.arange(0, 61, 2.0)).tolist(), "step": 2.0}
            areas = [area([(0, -6, 200.0), (40, -6, 201.2), (40, 6, 201.8), (0, 6, 200.6)])]
            cut, zd._strips = zd._strips, (zd._strips if strips else lambda *a, **k: None)
            try:
                out = zd.align(areas, [], [track], None, self.NO, lambda x, y: np.full(np.shape(x), 190.0))
            finally:
                zd._strips = cut
            x = np.arange(3, 38.0)
            z, _, _ = zd.PageDecks(areas).at_level(x, np.zeros(len(x)), 200.0 + 0.03 * x)
            return areas, out, z - (200.0 + 0.03 * x)
        _, _, off = fit(False)
        self.assertGreater(off.min(), 0.2)
        areas, out, off = fit(True)
        self.assertEqual(out["strips"], 1)
        self.assertLess(np.abs(off).max(), 0.01)
        # (the track's own bands past the slab's ends are its decks too: marked, class tram)
        strip = [a for a in areas if a.get("trk") and a["c"] == "road"]
        self.assertEqual([(a["c"], a["inv"]) for a in strip], [("road", 2)])
        self.assertTrue(all(a.get("tri") for a in areas if a.get("trk")))
        s = np.asarray(strip[0]["r"], float)
        self.assertTrue(np.allclose(s[:, 2], 200.0 + 0.03 * s[:, 0], atol=0.011))
        self.assertLess(np.abs(s[:, 1]).max(), zd.STRIP_HW + 0.03)
        left = [np.asarray(a["r"], float) for a in areas if not a.get("trk") and a["c"] == "road"]
        self.assertEqual(len(left), 2)
        for r in left:
            far, cut = np.abs(r[:, 1]) > 5.9, np.abs(r[:, 1]) < zd.STRIP_HW + 0.01
            self.assertTrue(np.allclose(r[cut, 2], 200.0 + 0.03 * r[cut, 0], atol=0.011))
            self.assertTrue(np.allclose(r[far & (r[:, 1] > 0), 2] - (200.0 + 0.03 * r[far & (r[:, 1] > 0), 0]), 0.6, atol=0.011))
            self.assertGreater(cut.sum(), 10)  # (a corner every ALIGN_DENSE m along the cut)
        # (a deck the track's strip is nearly all of, its own body, is not cut)
        track = {"p": [[-10, 0], [50, 0]], "z": (199.7 + 0.03 * np.arange(0, 61, 2.0)).tolist(), "step": 2.0}
        body = [area([(0, -1.9, 200.0), (40, -1.9, 201.2), (40, 1.9, 201.2), (0, 1.9, 200.0)], cls="tram")]
        out = zd.align(body, [], [track], None, self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        self.assertNotIn("strips", out)
        # (it is read as a strip is: marked, with its outline's triangles; unfit takes both away again)
        self.assertEqual((body[0].get("trk"), "inv" in body[0]), (1, False))
        self.assertEqual(len(body[0]["tri"]) % 3, 0)
        zd.unfit(body)
        self.assertFalse("trk" in body[0] or "tri" in body[0])

    def test_a_tracks_deck_is_read_linear_between_its_corners(self):
        """A track's deck on a 6 % grade with a corner every 3 m along both sides: read from every point of its outline
        by distance, its end's points outweigh its sides' near the end and the surface is off by the grade times the
        distance; in the triangles of its corners it is the plane. The triangles keep the corners that lie on a line."""
        xs = np.arange(0, 31, 3.0)
        ring = [(x, -1.8, 200 + 0.06 * x) for x in xs] + [(x, 1.8, 200 + 0.06 * x) for x in xs[::-1]]
        deck = area(ring, cls="tram")
        x = np.arange(0.2, 30, 0.4)
        want = 200 + 0.06 * x
        z, _, _ = zd.PageDecks([deck]).at_level(x, np.zeros(len(x)), want)
        self.assertGreater(np.abs(z - want).max(), 0.02)
        deck["trk"] = 1
        z, _, _ = zd.PageDecks([deck]).at_level(x, np.zeros(len(x)), want)
        self.assertLess(np.abs(z - want).max(), 1e-6)
        pts, tri = zd.deck_tris(deck)
        self.assertEqual((pts, set(tri)), ([], set(range(len(ring)))))
        self.assertEqual(len(tri), 3 * (len(ring) - 2))
        # (the file's triangles are the ones read; a moved corner is read after refresh)
        deck["tri"] = tri
        pd = zd.PageDecks([deck])
        self.assertAlmostEqual(pd.z_at(0, 15.0, 0.5), 200.9, places=6)
        for q in deck["r"]:
            q[2] += 1.0
        pd.refresh(0, deck)
        self.assertAlmostEqual(pd.z_at(0, 15.0, 0.5), 201.9, places=6)
        # (two tracks of one deck 8 cm apart in height, its corners at their mean: the plane between its edges misses
        # both; parted along each axis with a point on the rails every 3 m, the surface holds each track's rails, and
        # where an axis crosses the deck's end the point lies on the outline at the outline's height)
        import shapely
        wide = area([(x, -1.8, 200.04) for x in xs] + [(x, 4.8, 200.04) for x in xs[::-1]])
        wide["trk"] = 1
        axes = [(shapely.LineString([(-5, 0), (35, 0)]), lambda x, y: 200.0),
                (shapely.LineString([(0, 3), (30, 3)]), lambda x, y: 200.08)]
        x = np.arange(0.5, 30, 0.5)
        self.assertAlmostEqual(zd.PageDecks([wide]).z_at(0, 15.0, 0.0), 200.04, places=6)
        wide["p"], wide["tri"] = zd.deck_tris(wide, axes)
        self.assertEqual(len(wide["tri"]) % 3, 0)
        self.assertEqual(sorted({q[2] for q in wide["p"]}), [200.0, 200.04, 200.08])
        self.assertEqual({(q[0], q[1]) for q in wide["p"] if q[2] == 200.04}, {(0.0, 0.0), (30.0, 0.0), (0.0, 3.0), (30.0, 3.0)})
        pd = zd.PageDecks([wide])
        inner = (x > 3) & (x < 27)
        self.assertLess(np.abs(np.array([pd.z_at(0, v, 0.0) for v in x[inner]]) - 200.0).max(), 1e-6)
        self.assertLess(np.abs(np.array([pd.z_at(0, v, 3.0) for v in x[inner]]) - 200.08).max(), 1e-6)
        # (a ring that touches itself has no triangles: such a deck is read from its outline as before)
        self.assertIsNone(zd.deck_tris(area([(0, 0, 1.0), (4, 0, 1.0), (2, 2, 1.0), (4, 4, 1.0), (0, 4, 1.0), (2, 2, 1.0)])))

    def test_two_tracks_side_by_side_share_one_strip_and_stacked_decks_one(self):
        """A double track 3 m apart on a slab: one strip under both, each edge on the track beside it. A bridge's
        outline under the carriageway (two decks one over the other in plan) is cut too and gets no second strip."""
        z = (200.0 + 0.0 * np.arange(0, 61, 2.0)).tolist()
        tracks = [{"p": [[-10, 0], [50, 0]], "z": z, "step": 2.0},
                  {"p": [[-10, 3], [50, 3]], "z": [v + 0.04 for v in z], "step": 2.0}]
        road = area([(0, -10, 200.0), (40, -10, 200.0), (40, 13, 200.0), (0, 13, 200.0)])
        outline = area([(0, -11, 200.0), (40, -11, 200.0), (40, 14, 200.0), (0, 14, 200.0)], cls="deck")
        areas = [road, outline]
        out = zd.align(areas, [], tracks, None, self.NO, lambda x, y: np.full(np.shape(x), 190.0))
        self.assertEqual(out["strips"], 1)
        s = np.asarray(next(a["r"] for a in areas if a.get("trk") and a["c"] == "road"), float)
        self.assertAlmostEqual(s[:, 1].min(), -zd.STRIP_HW, delta=0.03)
        self.assertAlmostEqual(s[:, 1].max(), 3 + zd.STRIP_HW, delta=0.03)
        self.assertTrue(np.allclose(s[s[:, 1] < -1, 2], 200.0, atol=0.011))
        self.assertTrue(np.allclose(s[s[:, 1] > 4, 2], 200.04, atol=0.011))
        import shapely
        left = [shapely.Polygon([q[:2] for q in a["r"]]) for a in areas if a["c"] == "deck"]
        self.assertEqual(len(left), 2)  # (the outline's two sides of the tracks)
        self.assertFalse(any(g.contains(shapely.Point(20, 1.5)) for g in left))


class Lift(unittest.TestCase):
    """A structure over a street that the survey draws at the street's height goes up to its own (#1018)."""

    @staticmethod
    def surface(f):
        return Align.surface(f)

    @staticmethod
    def place(deck_z=(201.5, 203.4), street=True):
        """Bělehradská: a street 16 m wide at 201.3 m and a railway bridge's outline across it."""
        out = [area([(0, -8, 201.3), (60, -8, 201.3), (60, 8, 201.3), (0, 8, 201.3)], level=0)] if street else []
        a, b = deck_z
        return out + [area([(20, -12, a), (40, -12, b), (40, 12, b), (20, 12, a)], cls="rail")]

    def test_a_bridge_drawn_at_the_streets_height_goes_up_to_the_surface_models(self):
        top = lambda x, y: np.where((np.asarray(x) > 19) & (np.asarray(x) < 41), 207.0, 201.3)  # noqa: E731
        street = lambda x, y: np.full(np.shape(x), 201.3)  # noqa: E731
        areas = self.place()
        out = zd.lift(areas, self.surface(top), street)
        self.assertEqual((out["areas"], out["m2"]), (1, 480.0))
        self.assertEqual({q[2] for q in areas[1]["r"]}, {207.0})
        self.assertEqual({q[2] for q in areas[0]["r"]}, {201.3})  # (the street under it is the street's)

    def test_what_is_no_such_bridge_stays(self):
        top = lambda x, y: np.where((np.asarray(x) > 19) & (np.asarray(x) < 41), 207.0, 201.3)  # noqa: E731
        street = lambda x, y: np.full(np.shape(x), 201.3)  # noqa: E731
        flat = lambda x, y: np.full(np.shape(x), 201.3)  # noqa: E731
        for name, areas, surf, ground_ in (
                ("no street surveyed under it: the area is the street", self.place(street=False), top, street),
                ("nothing a storey over it", self.place(), flat, street),
                ("room under it: a bridge under another", self.place((204.5, 204.5)), top, street),
                ("no surface model", self.place(), None, street)):
            was = [q[2] for q in areas[-1]["r"]]
            out = zd.lift(areas, self.surface(surf) if surf else None, ground_)
            self.assertEqual((out["areas"], [q[2] for q in areas[-1]["r"]]), (0, was), name)


class Openings(unittest.TestCase):
    def divadelni(self):
        """The street under the deck 5.26 m under its top, maxheight 4.4; the deck's portal corners sag to the floor."""
        floor = lambda x, y: np.full(np.shape(x), 187.95)  # noqa: E731
        deck = area([(0, 0, 193.21), (20, 0, 193.21), (20, 20, 193.21), (15, 20, 187.9), (5, 20, 187.9), (0, 20, 193.21)])
        road = square(5, -30, 10, 187.95, level=0)
        road["r"][2][1] = road["r"][3][1] = 50  # (the street runs on under the deck: 5-15 m wide, -30 to 50 m)
        w = way(141140410, [(10, -30), (10, 50)], tunnel="yes", layer="-1", maxheight="4.4", name="Divadelní")
        return [deck, road], w, floor

    def test_the_deck_stays_on_its_plane_and_leaves_maxheight_and_the_margin(self):
        areas, w, floor = self.divadelni()
        op = zd.openings([w], areas, Frame())
        self.assertEqual([(o["way"], o["width"], o["decks"]) for o in op], [(141140410, "survey", [0])])
        out = zd.flatten(areas, op, floor)
        o = out["openings"][0]
        self.assertEqual(o["sagging"], 2)
        self.assertEqual([q[2] for q in areas[0]["r"]], [193.21] * 6)
        self.assertAlmostEqual(o["gap"], 5.16)  # (5.26 under the plane, less SAG)
        self.assertEqual((o["t"], o["src"]), (0.66, "maxheight"))
        self.assertAlmostEqual(areas[0]["t"], 0.66)
        self.assertAlmostEqual(o["clearance"], 4.5)

    def test_a_sidewalk_passes_under_with_its_street(self):
        """Divadelní: OSM's sidewalk beside the street lies under its own piece of the deck; that piece is the street's."""
        areas, w, floor = self.divadelni()
        areas.append(square(17, 0, 3, 193.21))  # (a piece of the deck by the street)
        kerb = square(15, -30, 8, 188.1, cls="sidewalk", level=0)
        kerb["r"][2][1] = kerb["r"][3][1] = 50
        areas.append(kerb)
        side = way(805407405, [(18.5, -30), (18.5, 50)], highway="footway", footway="sidewalk", tunnel="yes", layer="-1")
        op = zd.openings([w, side], areas, Frame())
        self.assertEqual([(o["way"], o["decks"]) for o in op], [(141140410, [0, 2])])
        zd.flatten(areas, op, floor)
        self.assertEqual((areas[0]["t"], areas[2]["t"]), (0.66, 0.66))

    def test_without_maxheight_the_deck_is_a_metre(self):
        areas, w, floor = self.divadelni()
        del w["tags"]["maxheight"]
        zd.flatten(areas, zd.openings([w], areas, Frame()), floor)
        self.assertNotIn("t", areas[0])

    def test_a_walkway_without_maxheight_keeps_room_to_walk(self):
        """A footway 3.0 m under a deck's top: a metre would leave 2.0 m, the deck leaves 2.2 m and the margin."""
        floor = lambda x, y: np.full(np.shape(x), 190.0)  # noqa: E731
        areas = [square(0, 0, 20, 193.0), square(5, -30, 10, 190.0, cls="sidewalk", level=0)]
        areas[1]["r"][2][1] = areas[1]["r"][3][1] = 50
        w = way(805407405, [(10, -30), (10, 50)], highway="footway", tunnel="yes", layer="-1")
        o = zd.flatten(areas, zd.openings([w], areas, Frame()), floor)["openings"][0]
        self.assertEqual((o["t"], o["src"], o["clearance"]), (0.6, "walk", 2.3))

    def test_the_plane_leaves_what_a_structure_checks(self):
        """By Hlavní nádraží two decks over the same way stand 6 m apart: the lower one, held by its model, stays."""
        areas, w, floor = self.divadelni()
        low = area([(2, 2, 189.0), (8, 2, 189.0), (8, 8, 189.0), (2, 8, 189.0)])  # (under the plane's deck, over the way)
        areas.append(low)
        op = zd.openings([w], areas, Frame())
        zd.flatten(areas, op, floor, checked={(2, 0, i): 189.0 for i in range(4)})
        self.assertEqual([q[2] for q in low["r"]], [189.0] * 4)
        self.assertEqual([q[2] for q in areas[0]["r"]], [193.21] * 6)

    def test_no_way_under_no_opening(self):
        """A ramp to an abutment: its low corners stand on the ground, nothing passes under them."""
        areas, w, floor = self.divadelni()
        self.assertEqual(zd.openings([], areas, Frame()), [])
        self.assertEqual(areas[0]["r"][3][2], 187.9)

    def test_which_ways_pass_under(self):
        self.assertTrue(zd.is_under({"highway": "footway", "tunnel": "yes", "layer": "-1"}))
        self.assertTrue(zd.is_under({"highway": "cycleway", "covered": "yes"}))
        self.assertFalse(zd.is_under({"railway": "subway", "tunnel": "yes", "layer": "-3"}))
        self.assertFalse(zd.is_under({"highway": "footway", "tunnel": "yes", "layer": "-4"}))
        self.assertFalse(zd.is_under({"highway": "residential", "bridge": "yes"}))

    def test_maxheight(self):
        self.assertEqual([zd.maxheight({"maxheight": v}) for v in ("4.4", "3,9", "4 m", "default", "none")],
                         [4.4, 3.9, 4.0, None, None])
        self.assertIsNone(zd.maxheight({}))


class Ramps(unittest.TestCase):
    def test_a_deck_down_to_the_ground(self):
        areas = [square(0, 0, 20, [GROUND + 6, GROUND + 6, GROUND + 0.5, GROUND + 0.5], cls="deck"),
                 square(0, 40, 20, GROUND + 6, cls="deck")]
        self.assertEqual(zd.ramps(areas, ground), 1)


if __name__ == "__main__":
    unittest.main()
