# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which street lamp stands where (tools/lamp_types.py, #1089): python -P -E tools/test_lamp_types.py. No data needed
but data/truth.json's own facts."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lamp_types as lt  # noqa: E402

FAR = 9000.0   # (east of everything: outside the inner city)
# a street along y = 0 east of FAR and one in the middle, a service road along y = 100, a tunnel along y = 200
ROADS = {"classes": ["primary", "service"], "edges": {
    "xy": [[int(FAR * 1000), 0, 500000, 0], [-500000, 0, 1000000, 0], [int(FAR * 1000), 100000, 500000, 0], [int(FAR * 1000), 200000, 500000, 0]],
    "cls": [0, 0, 1, 0], "car": [1, 1, 1, 1], "psv": [1, 1, 1, 1], "level": [0, 0, 0, -1]}}
NAMES = [{"n": "Lucerny", "p": [[FAR + 300, 0], [FAR + 400, 0]]}, {"n": "Most", "p": [[FAR + 400, 0], [FAR + 500, 0]]}]


def layer(lamps, poles=(), kind="light_on_pole"):
    """`lamps` (x, y) or (x, y, the index of the pole it stands on)."""
    g = lambda k, xy: {"kind": k, "source": "dtmpoints", "mount": "ground", "id": [("p" if k == "catenary_pole" else "") + str(i) for i in range(len(xy))], "xy": [v for p in xy for v in p]}  # noqa: E731
    on = [f"p{p[2]}" if len(p) > 2 else None for p in lamps]
    return {"groups": [g(kind, [p[:2] for p in lamps]) | {"on": on}, g("catenary_pole", list(poles)), g("light_on_building", [(FAR, 5)])]}


def run(lamps, poles=(), facts=(), kind="light_on_pole"):
    f = layer(lamps, poles, kind)
    log = lt.assign(f, ROADS, NAMES, list(facts))
    return f["groups"][0], log, f


class Types(unittest.TestCase):
    def test_by_place(self):
        g, log, f = run([(FAR + 10, 6), (100, -6), (FAR + 10, 50), (FAR + 10, 104), (FAR + 10, 200)])
        self.assertEqual(g["lamp"], ["crook", "crook:green", "park", "park", "park"])   # (a service road and a tunnel are no street)
        self.assertEqual(g["lampBy"], ["street", "inner", "park", "park", "park"])
        self.assertEqual(g["heading"], [180, 0, None, 180, None])   # (to the road's middle: south, north; to the service road; none)
        self.assertEqual(g["mast"], [None] * 5)
        self.assertNotIn("lamp", f["groups"][2])                   # (a lamp on a building gets no type)
        self.assertEqual(log["crook", "street"], 1)

    def test_a_lamp_on_an_overhead_mast_is_its_head_at_the_mast(self):
        g, log, _ = run([(FAR + 10, 30.4, 0), (FAR + 40, 31.2)], [(FAR + 10, 30), (FAR + 40, 30)])
        self.assertEqual(g["mast"], [[FAR + 10, 30], None])       # (beside a pole it does not stand on)
        self.assertEqual(g["lamp"], ["crook", "park"])
        self.assertEqual(log["mast"], 1)

    def test_a_second_record_of_a_lamp_is_not_drawn_and_the_one_on_the_mast_stays(self):
        g, _, _ = run([(FAR + 10, 7), (FAR + 11, 7, 0), (FAR + 50, 7), (FAR + 50, 8.5), (FAR + 50, 10)], [(FAR + 11.1, 7)])
        self.assertEqual(g["lamp"], ["none", "crook", "crook", "none", "crook"])

    def test_the_decorative_code_counts_by_a_street_only(self):
        g, _, _ = run([(FAR + 10, 6), (FAR + 10, 50)], kind="decorative_light_on_pole")
        self.assertEqual((g["lamp"], g["lampBy"]), (["lantern", "park"], ["code", "park"]))

    def test_a_photographed_street_goes_before_the_rule(self):
        facts = [{"id": "a", "street": "Lucerny", "lamp": "lantern", "within": [FAR + 300, -20, FAR + 350, 20]}, {"id": "b", "street": "Most", "lamp": "quad"}]
        g, _, _ = run([(FAR + 310, 6), (FAR + 380, 6), (FAR + 450, 6, 0), (FAR + 470, 6)], [(FAR + 450, 6)], facts)
        self.assertEqual(g["lamp"], ["lantern", "crook", "quad", "crook"])     # (outside the photo's part; no mast for four arms)
        self.assertEqual(g["lampBy"], ["fact", "street", "fact", "street"])
        with self.assertRaises(ValueError):
            run([(FAR + 310, 6)], facts=[{"id": "c", "street": "Nikde", "lamp": "level"}])
        with self.assertRaises(ValueError):
            run([(FAR + 310, 6)], facts=[{"id": "d", "street": "Most", "lamp": "svítilna"}])

    def test_the_christmas_figures_hang_where_a_photo_shows_them(self):
        street = [{"id": "a", "street": "Lucerny", "lamp": "level"}]
        xmas = [{"id": "x", "street": "Lucerny", "lamp": "level", "figure": "star"}, {"id": "y", "at": [FAR + 10, 7], "figure": "comet"}]
        f = layer([(FAR + 310, 6), (FAR + 310, 7), (FAR + 380, 6), (FAR + 10, 6), (FAR + 10, 40)])
        log = lt.assign(f, ROADS, NAMES, street, xmas)
        self.assertEqual(f["groups"][0]["xmas"], ["star", None, "star", "comet", None])   # (none on a second record)
        self.assertEqual((log["xmas"], log["xmas star"]), (3, 2))
        # one of two records a little apart, the part of the street and the reach of the fact
        row = {"id": "x", "street": "Lucerny", "lamp": "crook", "figure": "sheaf", "within": [FAR + 300, -20, FAR + 380, 20], "reach": 8}
        f = layer([(FAR + 310, 6), (FAR + 313, 5), (FAR + 340, 7), (FAR + 360, 9), (FAR + 390, 6)])
        lt.assign(f, ROADS, NAMES, [], [row])
        self.assertEqual(f["groups"][0]["xmas"], [None, "sheaf", "sheaf", None, None])
        for wrong in ({"at": [FAR + 60, 7], "figure": "bell"}, {"at": [FAR + 10, 7], "figure": "sob"}):
            with self.assertRaises(ValueError):
                lt.assign(layer([(FAR + 10, 6)]), ROADS, NAMES, [], [{"id": "z", **wrong}])

    def test_a_figures_photo_names_its_lamps_type_and_way(self):
        f = layer([(FAR + 10, 40), (FAR + 20, 40), (FAR + 10, 6)])
        lt.assign(f, ROADS, NAMES, [], [{"id": "a", "at": [FAR + 10, 40], "lamp": "level", "heading": 275, "figure": "fountain"}])
        g = f["groups"][0]
        self.assertEqual((g["lamp"], g["lampBy"]), (["level", "park", "crook"], ["fact", "park", "street"]))
        self.assertEqual((g["heading"][0], g["heading"][2], g["xmas"]), (275, 180, ["fountain", None, None]))
        with self.assertRaises(ValueError):      # (no figure on a low post)
            lt.assign(layer([(FAR + 10, 40)]), ROADS, NAMES, [], [{"id": "b", "at": [FAR + 10, 40], "figure": "fountain"}])

    def test_the_same_input_gives_the_same_columns(self):
        at = [(FAR + 3 * i % 97, 5 + i % 7) for i in range(60)]
        self.assertEqual(json.dumps(run(at)[0]), json.dumps(run(at)[0]))

    def test_the_facts_types_are_known(self):
        facts = lt.read("truth.json")["streetLamps"]["streets"]
        self.assertEqual([f["id"] for f in facts if f["lamp"] not in lt.TYPES], [])
        self.assertEqual(len({f["id"] for f in facts}), len(facts))
        self.assertTrue(all(f.get("source") for f in facts))


class BridgeLights(unittest.TestCase):
    profile = {"id": "test-span", "axis": [0, 0, 100, 0], "level": [[0, 200], [100, 200]],
               "left": [[[0, 8], [100, 8]]], "right": [[[0, -8], [100, -8]]], "head": "flat"}

    def fixtures(self, lamps, poles):
        g, _, f = run([p[:2] for p in lamps], poles)
        g["gz"] = [p[2] for p in lamps]
        p = f["groups"][1]
        p.update(gz=[199.5] * len(poles), hz=[207] * len(poles))
        return g, p

    def test_each_bridge_type_fits_exactly_one_head_per_recorded_mast(self):
        for head in (*lt.ON_MAST, "lantern"):
            with self.subTest(head=head):
                g, p = self.fixtures([(10, 7, 200), (10.2, 7, 200), (20, -7, 200)], [(10, 7), (20, -7), (40, 7)])
                out = {0: [g, p]}
                lt.bridge_lamps(out, [dict(self.profile, head=head)])
                self.assertEqual(lt.tile_counts(out)[head, "bridge"], 2)
                self.assertEqual(g["mast"], [[10, 7], None, [20, -7]])
                self.assertEqual(g["lamp"], [head, "none", head])

    def test_wires_and_bridge_heads_share_a_tile(self):
        g, p = self.fixtures([(10, 7, 200), (30, 7, 200)], [(10, 7)])
        wire = [30, 2, 30, 12, 0.5]
        g["lamp"][1], g["lampBy"][1], g["wire"] = "span", "hook", [None, wire]
        wall = {"kind": lt.WALL, "lamp": [None, "span", "light"], "lampBy": [None, "wall", "nowire"],
                "wire": [None, [40, 2, 40, 12, 0.3, 0.7], None]}
        out = {0: [g, p, wall]}
        lt.bridge_lamps(out, [dict(self.profile, standalone=[25, 35])])
        self.assertEqual(g["lamp"], ["flat", "span"])
        counts = lt.tile_counts(out)
        self.assertEqual((counts["mast"], counts["wired"], counts["light", "nowire"]), (1, 3, 1))
        self.assertEqual((counts["span", "hook"], counts["span", "wall"]), (1, 1))
        self.assertNotIn((None, None), counts)

    def test_only_extend_the_photographed_row_and_keep_quay_light(self):
        for extend in (False, True):
            g, p = self.fixtures([(10, 7, 188), (18, -7, 200)], [(10, 7), (20, -7), (40, 0), (50, 7)])
            p["hz"][-1] = None
            out = {0: [g, p]}
            lt.bridge_lamps(out, [dict(self.profile, extend=extend)])
            self.assertEqual(g["lamp"], ["crook:green", "flat"])
            self.assertEqual(g["mast"], [None, [20, -7]])
            self.assertEqual((g["heading"][1], g["headingFrom"][1]), (0, "test-span"))
            self.assertEqual(lt.tile_counts(out)["flat", "bridge"], 1 + extend)
            self.assertEqual(len(out[0]), 2 + extend)
            if extend:
                a = out[0][-1]
                self.assertEqual((a["id"], a["fixed"], a["heading"]), (["light:p0"], ["added"], [180]))

    def test_mast_link_beats_the_ground_below_and_a_closer_unassigned_point(self):
        g, p = self.fixtures([(10, 7, 196), (13, 7, 200), (21, -7, 200), (40, 7, None)], [(13, 7), (20, -7), (40, 7)])
        g["mast"] = [[13, 7], None, [22, -7], [40, 7]]
        out = {0: [g, p]}
        lt.bridge_lamps(out, [dict(self.profile, head="short", extend=True)])
        self.assertEqual(g["lamp"], ["short", "crook:green", "crook:green", "short"])
        self.assertEqual(g["mast"], [[13, 7], None, [22, -7], [40, 7]])
        self.assertEqual(g["gz"][3], p["gz"][2])
        self.assertEqual(out[0][-1]["id"], ["light:p1"])

    def test_mast_owns_a_light_across_a_seam(self):
        g, p = self.fixtures([(49.99, 7, 200), (49.99, -7, 200)], [(50, 7), (50, -7)])
        out = {0: [g], 1: [p]}
        lt.bridge_lamps(out, [dict(self.profile, head="pendants", extend=True)])
        self.assertEqual(out[0], [])
        self.assertEqual(sorted(row["id"] for row in out[1][1:]), [["0"], ["1"]])
        self.assertTrue(all(row["xy"] == row["mast"][0] and row["heading"] == [90] for row in out[1][1:]))

    def test_no_columns_under_the_arch_and_short_heads_turn_out(self):
        g, p = self.fixtures([(30, 2, 200), (30, -3, 200), (45, -2, 200)], [(25, 6), (90, 6), (90, -6)])
        out = {0: [g, p]}
        g["lamp"][1:], g["lampBy"][1:] = ["light", "none"], ["roadway", "gone"]
        arch = {"median": [10, 80], "ends": [12, 78], "lateral": 5.3}
        lt.bridge_lamps(out, [dict(self.profile, head="short", hangers=arch, extend=True)])
        self.assertEqual((g["id"], g["lamp"]), (["0", "1", "2"], ["light", "light", "none"]))
        self.assertEqual(g["lampBy"], ["hanger", "hanger", "gone"])
        self.assertEqual(lt.tile_counts(out)["light", "hanger"], 2)
        a = out[0][-1]
        self.assertEqual((a["mast"], a["heading"]), ([[90, 6], [90, -6]], [0, 180]))

    def test_free_standing_lanterns_only_in_the_photographed_range(self):
        g, p = self.fixtures([(70, 7, 200), (90, -7, 200)], [])
        lt.bridge_lamps({0: [g, p]}, [dict(self.profile, head="lantern", standalone=[85, 95])])
        self.assertEqual(g["lamp"], ["crook:green", "lantern"])
        self.assertEqual(g["mast"], [None, None])


if __name__ == "__main__":
    unittest.main(verbosity=2)
