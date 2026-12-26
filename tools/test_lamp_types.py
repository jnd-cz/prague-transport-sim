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
        for wrong in ({"at": [FAR + 60, 7], "figure": "bell"}, {"at": [FAR + 10, 7], "figure": "sob"}):
            with self.assertRaises(ValueError):
                lt.assign(layer([(FAR + 10, 6)]), ROADS, NAMES, [], [{"id": "z", **wrong}])

    def test_the_same_input_gives_the_same_columns(self):
        at = [(FAR + 3 * i % 97, 5 + i % 7) for i in range(60)]
        self.assertEqual(json.dumps(run(at)[0]), json.dumps(run(at)[0]))

    def test_the_facts_types_are_known(self):
        facts = lt.read("truth.json")["streetLamps"]["streets"]
        self.assertEqual([f["id"] for f in facts if f["lamp"] not in lt.TYPES], [])
        self.assertEqual(len({f["id"] for f in facts}), len(facts))
        self.assertTrue(all(f.get("source") for f in facts))


if __name__ == "__main__":
    unittest.main(verbosity=2)
