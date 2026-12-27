# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's stops for review (tools/city_stops_review.py, #967): python -P -E tools/test_city_stops_review.py"""
from contextlib import redirect_stdout
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import city_platforms as C  # noqa: E402
import city_stops_review as R  # noqa: E402
import stop_points  # noqa: E402
from test_city_platforms import plain, tracks, way  # noqa: E402

OSM_AT = {"B": 239.5, "D": 309.5}   # (x of the OSM stop positions of city()'s two stops without a survey sign)


def city(truth=None):
    """A small city: the eastward track at y 0 with three platforms right of it (a survey sign 8 m behind the first's
    stop, OSM's stop positions at the other two's fronts), and a stop with no platform at x 380."""
    T = tracks()
    beside = C.Beside(T)
    platforms = C.world(C.osm_platforms([way([(100, -3), (160, -3)], 1), way([(200, -3), (240, -3)], 2),
                                         way([(270, -3), (310, -3)], 3)], plain, T.lines), beside)
    stops = [{"id": "A", "name": "Far", "code": "A", "q": [158.0, -1.5], "lines": ["9"]},
             {"id": "B", "name": "Osm", "code": "A", "q": [239.0, -1.5], "lines": ["9"]},
             {"id": "D", "name": "Osm2", "code": "A", "q": [309.0, -1.5], "lines": ["9"]},
             {"id": "N", "name": "Bare", "code": "A", "q": [380.0, -1.5], "lines": ["9", "17"]}]
    bound, _, _ = C.bind(platforms, stops, beside)
    nodes = [(239.5, 0.0), (309.5, 0.0)]
    points = stop_points.world(T, platforms, beside, [], [(150.0, -2.5)], nodes)
    named = {"Osm": [(239.5, 0.0, 77)], "Osm2": [(309.5, 0.0, 78)], "Far": [(158.5, 0.0, 76)]}
    stop_points.bind(T, platforms, bound, points, beside, {k: [v[:2] for v in vs] for k, vs in named.items()})
    W = {"graph": "g", "platforms": [{k: p[k] for k in C.WORLD if k in p} for p in platforms], "points": points}
    S = {"graph": "g", "stops": bound}
    return W, S, T, beside, named


class Cards(unittest.TestCase):
    def test_the_sets_cards_by_stop_and_class(self):
        W, S, T, beside, named = city()
        self.assertEqual([(s["id"], s["platform"], W["points"][s["point"]]["src"] if s.get("point") is not None else None, s.get("far"))
                          for s in S["stops"]], [("A", 0, "dtm", 8.0), ("B", 1, "osm", None), ("D", 2, "osm", None), ("N", None, None, None)])
        a, b, classes = R.cards(W, S, T, beside, {}, named)
        # the stop with no platform: pinned at the timetable's point, every answer, the white front for its cars
        self.assertEqual([(c["id"], c["kind"], c["x"], c["y"], c["options"]) for c in a], [("N", R.KIND["platforms"], 380.0, -1.5, R.EVERY)])
        self.assertEqual(a[0]["place_options"], {R.PLATFORM2: 2, R.STREET2: 2, R.MISPLACED: 1})
        self.assertEqual(a[0]["place_option"], R.MISPLACED)   # (what a page before #967 reads: one point)
        self.assertEqual(a[0]["front"], [380.0, 0.0])
        # the points: the far one, and the OSM class (two stops) by a sample of SAMPLE
        self.assertEqual(sorted((c["id"], c["class"]) for c in b), [("A", "far"), ("B", "osm"), ("D", "osm")])
        far = next(c for c in b if c["id"] == "A")
        self.assertEqual(far["options"], [R.SIGN, R.OSM, R.GTFS, R.FRONT, R.OWN, R.UNSURE])
        self.assertEqual((far["place_options"], far["place_option"]), ({R.OWN: 1}, R.OWN))
        self.assertEqual((far["points"][R.SIGN], far["points"][R.OSM], far["points"][R.GTFS], far["osm_node"]),
                         ([150.0, -2.5], [158.5, 0.0], [158.0, 0.0], 76))
        self.assertEqual({c["class"]: c["cards"] for c in classes}, {"far": 1, "none": 0, "osm": 2, "rule": 0, "track": 0})

    def test_a_point_on_the_track_asks_for_the_signs_place(self):
        # (#967: a five lines' answer at a pin on the track, a survey sign on the centre line: no place of the sign)
        W, S, T, beside, named = city()
        a = next(s for s in S["stops"] if s["id"] == "A")
        W["points"][a["point"]] = {"on": [158.0, 0.0], "edge": 0, "src": "truth"}
        del a["far"]
        _, b, classes = R.cards(W, S, T, beside, {}, named)
        card = next(c for c in b if c["id"] == "A")
        self.assertEqual((card["class"], card["options"], card["marks"][0]["label"]), ("track", [R.OWN, R.UNSURE], "the point now, on the track"))
        self.assertIn("Place the sign where it stands", card["info"])
        f = R.facts_of("points", card, {"x": card["x"], "y": card["y"], "v": R.OWN, "px": 158.2, "py": -2.6, "t": 1})["stopSigns"][0]
        self.assertEqual((f["x"], f["y"], f["class"], f["pinFrom"]), (158.2, -2.6, "track", "truth"))

    def test_a_class_by_rule_and_sample(self):
        W, S, T, beside, named = city()
        old, R.SAMPLE, every, R.ASK_ALL = R.SAMPLE, 1, R.ASK_ALL, set()
        try:
            _, b, _ = R.cards(W, S, T, beside, {}, named)
            self.assertEqual(len([c for c in b if c["class"] == "osm"]), 1)
            # the maintainer's word asks every stop of the class (ASK_ALL)
            R.ASK_ALL = {"osm"}
            _, b, _ = R.cards(W, S, T, beside, {}, named)
            self.assertEqual(sorted(c["id"] for c in b if c["class"] == "osm"), ["B", "D"])
            R.ASK_ALL = set()
            first = next(c for c in b if c["class"] == "osm")["id"]
            other = ({"B", "D"} - {first}).pop()
            # the sample answered for the rule: the rest follow it, no card
            ok = {"stopSigns": {"signs": [{"id": first, "class": "osm", "how": R.HOW[R.OSM], "x": 0, "y": 0}]}}
            _, b, classes = R.cards(W, S, T, beside, ok, named)
            self.assertEqual(([c["id"] for c in b if c["class"] == "osm"], next(c for c in classes if c["class"] == "osm")["answered"]), ([], 1))
            # an own mark within 5 m along of OSM's position keeps the rule (the first sample's, 2026-12-01: 0.4-3.8 m)
            near = {"stopSigns": {"signs": [{"id": first, "class": "osm", "how": R.HOW[R.OWN], "x": OSM_AT[first] - 3.5, "y": -2.5}]}}
            _, b, classes = R.cards(W, S, T, beside, near, named)
            self.assertEqual(next(c for c in classes if c["class"] == "osm")["against"], 0)
            # against the rule: every stop of the class is asked
            no = {"stopSigns": {"signs": [{"id": first, "class": "osm", "how": R.HOW[R.OWN], "x": OSM_AT[first] - 9.0, "y": -2.5}]}}
            _, b, classes = R.cards(W, S, T, beside, no, named)
            self.assertEqual([c["id"] for c in b if c["class"] == "osm"], [other])
            self.assertEqual(next(c for c in classes if c["class"] == "osm")["against"], 1)
        finally:
            R.SAMPLE, R.ASK_ALL = old, every

    def test_the_maintainers_word_on_a_stop(self):
        W, S, T, beside, named = city()
        street = {"stopPlaces": {"stops": [{"id": "N", "kind": "street", "source": "maintainer, #965 (2026-12-01): on the road"}]}}
        a, _, _ = R.cards(W, S, T, beside, street, named)
        self.assertEqual(a[0]["options"], [R.STREET2, *R.CARS, R.UNSURE])
        self.assertIn("The maintainer: on the road, no platform (maintainer, #965 (2026-12-01)).", a[0]["info"])
        for kind in ("misplaced", "not built", "osm"):   # (settled: no card)
            a, _, _ = R.cards(W, S, T, beside, {"stopPlaces": {"stops": [{"id": "N", "kind": kind, "source": "s"}]}}, named)
            self.assertEqual(a, [], kind)

    def test_a_stop_whose_bound_platform_gives_it_no_ends(self):
        # (#1058: the record has no platform ends; the first set's card, the bound platform's ends shown)
        W, S, T, beside, named = city()
        st = next(x for x in S["stops"] if x["platform"] is not None)
        a0, _, _ = R.cards(W, S, T, beside, {}, named)
        a, _, _ = R.cards(W, S, T, beside, {}, named, no_ends={st["id"]})
        (card,) = [c for c in a if c["id"] == st["id"]]
        self.assertEqual(len(a), len(a0) + 1)
        self.assertEqual(card["kind"], R.KIND["platforms"])
        self.assertEqual(sum(1 for m in card["marks"] if "bound to it" in m["label"]), 2)
        self.assertIn("has no platform ends along its track", card["info"])
        given = {"cityPlatforms": {"platforms": [{"id": st["id"]}]}}   # (a platform given since: no card)
        self.assertEqual(len(R.cards(W, S, T, beside, given, named, no_ends={st["id"]})[0]), len(a0))


class Answers(unittest.TestCase):
    def setUp(self):
        W, S, T, beside, named = city()
        a, b, _ = R.cards(W, S, T, beside, {}, named)
        self.plat, self.far = a[0], next(c for c in b if c["id"] == "A")
        self.points = W["points"]

    def test_an_answer_and_its_facts(self):
        rec = {"x": self.plat["x"], "y": self.plat["y"], "t": 1764590400000}   # (2025-12-01)
        f = R.facts_of("platforms", self.plat, {**rec, "v": R.PLATFORM2, "px": 370.0, "py": -3.0, "px2": 400.0, "py2": -3.0})
        self.assertEqual(f["cityPlatforms"][0]["ends"], [[370.0, -3.0], [400.0, -3.0]])
        self.assertEqual((f["cityPlatforms"][0]["type"], f["cityPlatforms"][0]["id"], f["cityPlatforms"][0]["feed"]), ("platform", "N", [380.0, -1.5]))
        self.assertIn("reports/review/city-platforms.json, 2025-12-01 (#967)", f["cityPlatforms"][0]["source"])
        cars = next(o for o, n in R.CARS.items() if n == 2)
        f = R.facts_of("platforms", self.plat, {**rec, "v": cars, "note": "the sign by the kiosk"})
        self.assertEqual({k: f["cityPlatforms"][0][k] for k in ("front", "cars", "type")}, {"front": [380.0, 0.0], "cars": 2, "type": "street"})
        self.assertIn("note: the sign by the kiosk", f["cityPlatforms"][0]["source"])
        f = R.facts_of("platforms", self.plat, {**rec, "v": R.MISPLACED, "px": 150.2, "py": -2.4})   # at the survey's sign
        self.assertEqual((f["stopPlaces"][0]["kind"], f["stopPlaces"][0]["at"]), ("misplaced", [150.2, -2.4]))
        self.assertNotIn("stopSigns", R.facts_of("platforms", self.plat, {**rec, "v": R.MISPLACED, "px": 150.2, "py": -2.4}, self.points))
        self.assertEqual(R.facts_of("platforms", self.plat, {**rec, "v": R.MISPLACED, "px": 390.0, "py": -2.4}, self.points)["stopSigns"][0]["x"], 390.0)
        self.assertEqual(R.facts_of("platforms", self.plat, {**rec, "v": R.NOT_BUILT})["stopPlaces"][0]["kind"], "not built")
        # a stop point: the source's point, or the own mark
        rec = {"x": self.far["x"], "y": self.far["y"], "t": 1}
        f = R.facts_of("points", self.far, {**rec, "v": R.OSM})["stopSigns"][0]
        self.assertEqual((f["x"], f["y"], f["how"], f["class"], f["osm_node"], f["gtfs"], f["pinFrom"]),
                         (158.5, 0.0, "OSM's stop position", "far", 76, [158.0, -1.5], "dtm"))
        self.assertEqual(R.facts_of("points", self.far, {**rec, "v": R.OWN, "px": 157.0, "py": -2.0})["stopSigns"][0]["how"], "placed on the map")

    def test_answers_held(self):
        rec = {"x": self.plat["x"], "y": self.plat["y"]}
        self.assertEqual(R.facts_of("platforms", self.plat, {**rec, "v": R.UNSURE}), "unsure")
        self.assertIn("not all placed", R.facts_of("platforms", self.plat, {**rec, "v": R.PLATFORM2, "px": 1.0, "py": 2.0}))
        self.assertIn("pin moved", R.facts_of("platforms", self.plat, {"x": 300.0, "y": 0.0, "v": R.NOT_BUILT}))
        self.assertIn("not one of the card's answers", R.facts_of("points", self.far, {"x": self.far["x"], "y": self.far["y"], "v": R.MISPLACED}))

    def test_the_import(self):
        with tempfile.TemporaryDirectory() as root:
            for d in ("data", os.path.join("reports", "review"), os.path.join("reports", "reviews")):
                os.makedirs(os.path.join(root, d))
            old = {"stop": "Old", "towards": "Next", "x": 1.0, "y": 2.0, "how": "placed on the map", "source": "#258"}
            with open(os.path.join(root, "data", "truth.json"), "w", encoding="utf-8") as f:
                json.dump({"readers": {}, "stopSigns": {"note": "n", "signs": [old]}}, f, indent=1)
            for key, c in (("platforms", self.plat), ("points", self.far)):
                with open(os.path.join(root, "reports", "review", R.SETS[key]), "w", encoding="utf-8") as f:
                    json.dump({"findings": [c]}, f)

            def answers(line, items):
                with open(os.path.join(root, "reports", "reviews", f"line{line}.json"), "w", encoding="utf-8") as f:
                    json.dump({"items": {str(i): r for i, r in enumerate(items)}}, f)
            p = {"kind": R.KIND["platforms"], "id": "N", "x": self.plat["x"], "y": self.plat["y"]}
            q = {"kind": R.KIND["points"], "id": "A", "x": self.far["x"], "y": self.far["y"]}
            answers("17", [{**p, "v": R.NOT_BUILT, "t": 1}, {**q, "v": R.UNSURE, "t": 5}])
            answers("9", [{**p, "v": next(iter(R.CARS)), "t": 2}, {**q, "v": R.SIGN, "t": 1}])   # (newer, on another line's page)
            with redirect_stdout(io.StringIO()) as out:
                R.do_import(root)
            self.assertIn("held: Far A (A): unsure", out.getvalue())
            with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
                t = json.load(f)
            self.assertEqual([(f["id"], f["cars"]) for f in t["cityPlatforms"]["platforms"]], [("N", 1)])
            self.assertEqual(t["cityPlatforms"]["note"], R.NOTES["cityPlatforms"])
            self.assertNotIn("stopPlaces", t)   # (the older answer, not built, lost to the newer)
            self.assertEqual(t["stopSigns"]["signs"], [old])   # (the unsure answer is the newest: held)
            # the answer changed: the set's fact for the stop replaced, not added to
            answers("9", [{**p, "v": R.NOT_BUILT, "t": 3}, {**q, "v": R.SIGN, "t": 9}])
            with redirect_stdout(io.StringIO()):
                R.do_import(root)
                R.do_import(root)   # (again: the same)
            with open(os.path.join(root, "data", "truth.json"), encoding="utf-8") as f:
                t = json.load(f)
            self.assertEqual((t["cityPlatforms"]["platforms"], [f["kind"] for f in t["stopPlaces"]["stops"]]), ([], ["not built"]))
            self.assertEqual([(f.get("id"), f["how"]) for f in t["stopSigns"]["signs"]], [(None, "placed on the map"), ("A", "the survey's sign")])


class Undrawn(unittest.TestCase):
    """The platforms OSM draws and the survey does not (#1058)."""

    def setUp(self):
        self.W, self.S, *_ = city()
        self.placement = {"stops": [{"id": "A", "strip": [[0, 100.0], [0, 160.0], 1.5, 4.5]}, {"id": "B"},
                                    {"id": "N", "strip": [[0, 350.0], [0, 381.0], 1.5, 3.9]}]}

    def test_a_card_for_a_stop_whose_strip_the_build_would_lay(self):
        cards = R.undrawn_cards(self.W, self.S, self.placement, {})
        # (B has no strip; N has no platform bound: the first set's)
        self.assertEqual([(c["id"], c["kind"], c["options"], c["width"]) for c in cards],
                         [("A", R.KIND["undrawn"], [R.RAISED, R.GROUND, R.STREET, R.UNSURE], [1.5, 4.5])])
        self.assertEqual([(m["x"], m["y"]) for m in cards[0]["marks"][1:]], [(100.0, -3.0), (160.0, -3.0)])
        said = {"stopPlatforms": {"stops": [{"id": "A", "kind": "ground"}]}}
        self.assertEqual(R.undrawn_cards(self.W, self.S, self.placement, said), [])   # (answered: no card again)

    def test_an_answer_is_a_fact_by_the_stop(self):
        (card,) = R.undrawn_cards(self.W, self.S, self.placement, {})
        rec = {"x": card["x"], "y": card["y"], "t": 1764590400000}
        for v, kind in R.UNDRAWN.items():
            (f,) = R.facts_of("undrawn", card, {**rec, "v": v})["stopPlatforms"]
            self.assertEqual((f["id"], f["kind"], f["way"]), ("A", kind, 1))
            self.assertIn("reports/review/city-platforms-undrawn.json, 2025-12-01 (#1058)", f["source"])
        self.assertEqual(R.facts_of("undrawn", card, {**rec, "v": R.UNSURE}), "unsure")


class Writer(unittest.TestCase):
    def test_a_section_replaced_or_added_the_rest_as_it_was(self):
        # (#351 added substations behind stopSigns, and an import that cut everything after its own section lost them)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "truth.json")
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write('{\n "note": "x",\n "stopSigns": {\n  "signs": []\n },\n "substations": {\n  "list": [1]\n }\n}\n')
            R.write_section(p, "stopSigns", {"signs": [{"stop": "B"}]})
            R.write_section(p, "stopPlaces", {"stops": []})
            with open(p, encoding="utf-8", newline="") as f:
                text = f.read()
            t = json.loads(text)
            self.assertEqual(list(t), ["note", "stopSigns", "substations", "stopPlaces"])
            self.assertEqual((t["stopSigns"]["signs"], t["substations"]), ([{"stop": "B"}], {"list": [1]}))
            self.assertTrue(text.startswith('{\n "note": "x",\n "stopSigns": {\n  "signs": [\n   {\n    "stop": "B"'))
            self.assertNotIn("\r", text)


if __name__ == "__main__":
    unittest.main()
