# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/loop_rests.py: the termini's resting tracks and each line's (#1161).

    python -P -E tools/test_loop_rests.py      (the city's part needs data/ and raw/)
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loop_rests as LR  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def track(room, name="t"):
    return {"edge": 0, "dir": 1, "front": 0.0, "room": room, "length": room, "name": name}


class Rooms(unittest.TestCase):
    def test_a_track_stands_its_trams_clear_of_both_switches(self):
        # (200 m stretch: its last edge 120 m, 80 m before it; the front CLEAR before the far switch)
        front, room = LR.track_room([120.0], 0, 1, None, 80.0)
        self.assertAlmostEqual(front, 120.0 - LR.CLEAR)
        self.assertAlmostEqual(room, 200.0 - 2 * LR.CLEAR)
        front, room = LR.track_room([120.0], 0, -1, None, 0.0)   # (run the other way: the far end is its node a)
        self.assertAlmostEqual(front, LR.CLEAR)
        self.assertAlmostEqual(room, 120.0 - 2 * LR.CLEAR)

    def test_a_track_stands_its_trams_where_it_has_parted_from_the_others(self):
        # (a switch's leg parting later than CLEAR: the front and the room's start that far from its switches)
        front, room = LR.track_room([120.0], 0, 1, None, 80.0, out=22.0, into=18.0)
        self.assertAlmostEqual(front, 120.0 - 22.0)
        self.assertAlmostEqual(room, 200.0 - 22.0 - 18.0)
        front, room = LR.track_room([120.0], 0, 1, None, 80.0, out=9.0)   # (parted sooner: CLEAR still)
        self.assertAlmostEqual(front, 120.0 - LR.CLEAR)

    def test_parting_is_where_the_centre_lines_are_part_apart(self):
        from shapely.geometry import LineString
        # (a track run toward its switch at (0, 0), another leaving that switch at 1 in 10: 3 m apart 30.15 m back)
        lines = [LineString([(100.0, 0.0), (0.0, 0.0)]), LineString([(0.0, 0.0), (100.0, 10.0)]), LineString([(0.0, 0.0), (-50.0, 0.0)])]
        x = LR.parting(lines, [(0, 1)], True, step=0.05)
        self.assertAlmostEqual(x, LR.PART / math.sin(math.atan(0.1)), delta=0.06)
        self.assertEqual(LR.parting(lines, [(0, 1)], False), 0.0)   # (its other end: nothing near)

    def test_on_a_curve_two_trams_need_more_than_on_straight_track(self):
        from shapely.geometry import LineString
        # (two concentric arcs, the inner one of 25 m radius: the inner track's ends swing out toward the outer one,
        # the outer one's middle bulges in toward the inner one)
        arc = lambda r: LineString([(r * math.cos(a / 100), r * math.sin(a / 100)) for a in range(0, 158)])  # noqa: E731
        inner, outer = arc(25.0), arc(29.0)
        s = inner.length / 2
        d, need = LR.clear_of(inner, s, outer)
        self.assertAlmostEqual(d, 4.0, delta=0.01)
        self.assertAlmostEqual(need, 2 * LR.HALF + LR.SWING / 25.0 + LR.INNER / 29.0, delta=0.02)
        self.assertGreater(need, LR.PART + 0.9)
        d, need = LR.clear_of(LineString([(0, 0), (100, 0)]), 50.0, LineString([(0, 3.2), (100, 3.2)]))
        self.assertAlmostEqual(need, LR.PART)   # (straight: the half widths alone)

    def test_the_first_stop_on_the_track_is_its_front(self):
        front, room = LR.track_room([120.0], 0, 1, 70.0, 0.0)
        self.assertEqual(front, 70.0)
        self.assertAlmostEqual(room, 70.0 - LR.CLEAR)

    def test_a_platform_has_its_edge_behind_it_and_the_one_before_where_only_one_leads_in(self):
        passes = {(0, 0): {(1, 1)}}   # (edge 0 entered at its node a from edge 1's node b alone)
        self.assertEqual(LR.platform_room([50.0, 30.0], passes, 0, 1, 20.0), 50.0)
        passes = {(0, 0): {(1, 1), (2, 1)}}   # (a switch: two lead in)
        self.assertEqual(LR.platform_room([50.0, 30.0, 10.0], passes, 0, 1, 20.0), 20.0)

    def test_most_at_once(self):
        self.assertEqual(LR.most_at_once([(0, 10), (5, 15), (12, 20), (14, 16)]), 3)
        self.assertEqual(LR.most_at_once([(0, 10), (10, 20)]), 1)


class Rule(unittest.TestCase):
    """The maintainer's rule (2026-12-09): the least room needed on the shortest track, the most on the longest."""

    def test_lines_ranked_by_need_onto_tracks_ranked_by_room(self):
        tracks = [track(60, "a"), track(130, "b"), track(90, "c")]
        stats = {"9": {"need": 40.0, "most": 2, "car": 30.4}, "31": {"need": 10.0, "most": 2, "car": 15.2},
                 "11": {"need": 25.0, "most": 2, "car": 30.4}}
        got = LR.by_rule(stats, tracks, {ln: {0, 1, 2} for ln in stats})
        self.assertEqual(got, {"31": 0, "11": 2, "9": 1})

    def test_more_lines_than_tracks_share_from_the_shortest(self):
        tracks = [track(60), track(130)]
        stats = {ln: {"need": n, "most": 1, "car": 30.4} for ln, n in (("1", 5.0), ("2", 10.0), ("3", 20.0), ("4", 40.0))}
        self.assertEqual(LR.by_rule(stats, tracks, {ln: {0, 1} for ln in stats}), {"1": 0, "2": 0, "3": 1, "4": 1})

    def test_a_line_alone_takes_the_shortest_track_its_trams_fit_on(self):
        tracks = [track(60), track(130)]
        fit = {"7": {"need": 20.0, "most": 1, "car": 30.4}}
        self.assertEqual(LR.by_rule(fit, tracks, {"7": {0, 1}}), {"7": 0})
        many = {"7": {"need": 60.0, "most": 3, "car": 30.4}}
        self.assertEqual(LR.by_rule(many, tracks, {"7": {0, 1}}), {"7": 1})

    def test_a_line_gets_the_nearest_of_the_tracks_its_ways_reach(self):
        tracks = [track(60), track(90), track(130)]
        stats = {"1": {"need": 5.0, "most": 1, "car": 15.2}, "2": {"need": 50.0, "most": 2, "car": 30.4}}
        self.assertEqual(LR.by_rule(stats, tracks, {"1": {1, 2}, "2": {0, 1, 2}}), {"1": 1, "2": 2})

    def test_a_clear_stretch_between_crossings(self):
        # (from the front back: the first clear stretch that holds a pair; else the longest; with `at` the one holding it)
        blocks = [(40.0, 47.0), (80.0, 90.0)]
        self.assertEqual(LR.free_span(blocks, 15.0, 120.0, LR.DOUBLE), (90.0, 120.0) if 30.0 >= LR.DOUBLE else (47.0, 80.0))
        self.assertEqual(LR.free_span(blocks, 15.0, 110.0, LR.DOUBLE), (47.0, 80.0))   # (20 m in front: too short)
        self.assertEqual(LR.free_span(blocks, 15.0, 100.0, 50.0), (47.0, 80.0))        # (none holds 50: the longest)
        self.assertEqual(LR.free_span(blocks, 0.0, 120.0, LR.DOUBLE, at=20.0), (0.0, 40.0))
        self.assertIsNone(LR.free_span([(0.0, 100.0)], 15.0, 60.0, LR.DOUBLE))

    def test_crossings_along_a_way_each_its_half_width(self):
        roads = {"edges": {"lanes": [[2, 2], [0, 0]]}, "crossings": [
            {"kind": "level", "road": 0, "track": [5, 10000]}, {"kind": "level", "road": 1, "track": [6, 3000]},
            {"kind": "tram", "control": "zebra", "track": [6, 20000]}, {"kind": "road", "road": [1, 0]}]}
        cross = LR.crossings_of(roads)
        self.assertEqual(sorted(cross), [5, 6])
        self.assertAlmostEqual(cross[5][0][1], 4 * LR.LANE / 2 + LR.MARGIN)   # (four lanes)
        self.assertAlmostEqual(cross[6][0][1], 2 * LR.LANE / 2 + LR.MARGIN)       # (lanes untagged: two)
        self.assertAlmostEqual(cross[6][1][1], LR.FOOT_HALF + LR.MARGIN)
        # (edge 5 run backwards, 30 m long: its crossing 10 m along it is 20 m along the way; edge 6 after it)
        got = LR.blocks_along([(5, -1), (6, 1)], {5: 30.0, 6: 40.0}, cross, switches=[70.0])
        self.assertAlmostEqual(got[0][0], 20.0 - cross[5][0][1])
        self.assertAlmostEqual(got[1][0], 33.0 - cross[6][0][1])
        self.assertEqual(got[-1], (70.0 - LR.CLEAR, 70.0 + LR.CLEAR))
        self.assertEqual(LR.place_on([(5, -1), (6, 1)], {5: 30.0, 6: 40.0}, 35.0), (6, 1, 5.0))
        self.assertEqual(LR.place_on([(5, -1), (6, 1)], {5: 30.0, 6: 40.0}, 25.0), (5, -1, 5.0))

    def test_no_rule_without_two_loop_tracks(self):
        self.assertEqual(LR.by_rule({"1": {"need": 1.0, "most": 1, "car": 15.2}}, [track(60, LR.PLATFORM)], {"1": {0}}), {})


@unittest.skipUnless(all(os.path.exists(os.path.join(ROOT, p)) for p in
                         ("data/city.graph.json", "data/city.routes.json", "data/city.speeds.json", "data/city.depots.json",
                          "raw/PID_GTFS.zip")), "needs data/ and raw/")
class City(unittest.TestCase):
    """The pinned feed's day over the city's graph."""

    @classmethod
    def setUpClass(cls):
        d, cls.calib = LR.build()
        cls.by = {(p["name"], p.get("arrive")): p for p in d["places"]}
        cls.d = d

    def line(self, place, ln, arrive=None):
        p = self.by[(place, arrive)]
        return p["tracks"][p["lines"][ln]["track"]]["name"], p["lines"][ln]["by"]

    def test_the_recorded_facts_hold(self):
        # (data/truth.json loopTracks: Spojovací's lines diverted there on 2026-10-21, #940)
        self.assertEqual(self.line("Spojovací", "37"), ("outer", "fact"))
        self.assertEqual(self.line("Spojovací", "30"), ("middle", "fact"))
        self.assertEqual(self.line("Spojovací", "31"), ("inner", "fact"))
        self.assertEqual(self.line("Depo Hostivař", "19")[1], "fact")
        # (its fact's points lie on both tracks to the east: both its, the emptiest first, the user, 2026-12-09)
        p = self.by[("Depo Hostivař", None)]
        self.assertEqual(sorted(p["tracks"][i]["name"] for i in p["lines"]["19"]["tracks"]), ["inner", "outer"])

    def test_lines_arriving_on_tracks_of_their_own_rest_there(self):
        # (Sídliště Petřiny: line 1 arrives at B on the outer track, line 2 at D on the inner, #1161)
        self.assertEqual(self.line("Sídliště Petřiny", "1")[0], "outer")
        self.assertEqual(self.line("Sídliště Petřiny", "2")[0], "inner")

    def test_slivenecs_three_tracks(self):
        # (the maintainer, #1161: three tracks, the outer one 23-29 m off the other two, which run 6.9 m apart; SIDE
        # dropped it before)
        p = self.by[("Slivenec", None)]
        self.assertEqual(sorted(t["name"] for t in p["tracks"] if t["name"] != LR.PLATFORM), ["inner", "middle", "outer"])

    def test_two_places_of_two_tracks_one_after_the_other(self):
        # (Nádraží Podbaba: 556 and 557, then round the loop 551 and 554, the maintainer, #1161)
        p = self.by[("Nádraží Podbaba", None)]
        got = {t["name"]: t["edge"] for t in p["tracks"] if t["name"] != LR.PLATFORM}
        self.assertEqual(len(got), 4)
        self.assertEqual({n.split(" ")[0] for n in got}, {"first", "second"})   # (each place by its order along the way)

    def test_vozovna_pankrác_holds_behind_its_zebra(self):
        # (the maintainer, #1161: a zebra OSM lacks, 14-15 m along both tracks from the switch, given in loopTracks)
        p = self.by[("Vozovna Pankrác", None)]
        at = {1104: 14.3, 1105: 15.4}   # (m along each from the switch)
        for t in p["tracks"]:
            self.assertGreater(t["front"], at[t["edge"]] + LR.FOOT_HALF + LR.MARGIN - 0.2, t)

    def test_vozovna_pankrács_18_rests_on_the_outer_track_and_ends_at_its_platform(self):
        # (the maintainer, 2026-12-29, #1608: the outer track line 18's, the inner where it is full; the timetable ends its
        # trips at B, on the inner, so they end at D instead)
        import json
        p = self.by[("Vozovna Pankrác", None)]
        names, line = [t["name"] for t in p["tracks"]], p["lines"]["18"]
        self.assertEqual(self.line("Vozovna Pankrác", "18"), ("outer", "fact"))
        self.assertEqual([names[i] for i in line["overflow"]], ["inner"])
        self.assertEqual(sorted(p["turns"]["U866Z2P>U866Z1P"]), [0, 1])
        rec = p["off"]["U866Z2P>U866Z1P"][str(line["track"])]
        self.assertEqual((rec["miss"], rec["alight"][0]), ("arrival", p["tracks"][line["track"]]["edge"]))
        with open(os.path.join(ROOT, "data", "truth.json"), encoding="utf-8") as f:
            fact = next(q for q in json.load(f)["loopTracks"]["places"] if q["terminus"] == "Vozovna Pankrác")
        self.assertEqual(rec["stop"], next(t for t in fact["tracks"] if t["name"] == "outer")["arrives"]["U866Z2P"])
        # (no other place's spare says where its trams end: the facts alone do)
        self.assertEqual([q["name"] for q in self.d["places"] for v in q.get("off", {}).values() for m in v.values() if "stop" in m], ["Vozovna Pankrác"])

    def test_ústřední_dílny_waits_on_the_opposite_loop(self):
        # (the maintainer, #1161: line 11 on 95's loop where its own would hold it, passengers off at 95's stop, on at
        # 11's other, U807Z7P on 2390)
        p = self.by[("Ústřední dílny DP", None)]
        rec = next(iter(p["off"]["U807Z4P>U807Z3P"].values()))
        self.assertEqual(rec["miss"], "arrival and departure")
        self.assertEqual(rec["board"][0], 2390)
        self.assertEqual(rec["alight"][0], p["tracks"][int(next(iter(p["off"]["U807Z4P>U807Z3P"])))]["edge"])

    def test_nádraží_hostivařs_inner_track_is_a_spare_by_the_platform_beside_it(self):
        # (the maintainer, #1161: a track of no line's, Nádraží Hostivař's third; #1229: its trams board at the platform
        # 2.5 m beside it, which city.platforms.json binds to an edge 28.5 m off)
        p = self.by[("Nádraží Hostivař", None)]
        inner = next(i for i, t in enumerate(p["tracks"]) if t["name"] == "inner")
        for turn in ("U453Z2P>U453Z1P", "U453Z4P>U453Z3P"):
            rec = p["off"][turn][str(inner)]
            self.assertEqual(rec["board"][0], p["tracks"][inner]["edge"], (turn, rec))

    def test_platforms_wait_behind_their_platform(self):
        # (the maintainer, #1161: Čechovo náměstí's D, its platform drawn by the next edge; Sídliště Řepy's C, its stop
        # past its platform's end)
        for name, edge in (("Čechovo náměstí", 1505), ("Sídliště Řepy", 6)):
            t = next(t for t in self.by[(name, None)]["tracks"] if t["edge"] == edge)
            self.assertGreater(abs(t["stop"] - t["front"]), 10.0, (name, t))
            self.assertGreater(t["pull"], 0.0, (name, t))
        # (Vysočanská's A, a street stop with none, would stand a tram's length back, but its sign stands 31.6 m past the
        # switch behind it, a car and CLEAR: the first waits at the sign, and no queue pulls up past it, #1241, where its
        # stop was the timetable's point 11 m past the sign)
        t = next(t for t in self.by[("Vysočanská", None)]["tracks"] if t["edge"] == 2145)
        self.assertAlmostEqual(t["front"], 93.62, delta=2.0)
        self.assertNotIn("pull", t)

    def test_a_platform_its_trams_arrive_on_short_of_room_waits_at_its_stop(self):
        # (#1229: the track from where its trams arrive to its stop, `span`, too short for a pair waiting behind the one at
        # the stop: the first waits at the stop; behind its platform the waiting pairs stood on the ones arriving. Bílá
        # Hora's 17, 56 m. Ústřední dílny DP's 2389: line 11 arrived 54.5 m short of the stop at its timetable point;
        # with its stop at its sign (#1241), 118.7 m, and its arrival at its own, 53.2 m, 65.5 m: a pair waits behind
        # the platform, 1.7 m clear of the one arriving. Sídliště Řepy's 6, 176 m, keeps its trams behind its platform)
        for name, edge, span, waits in (("Ústřední dílny DP", 2389, 65.5, "behind"), ("Bílá Hora", 17, 56.0, "at")):
            t = next(t for t in self.by[(name, None)]["tracks"] if t["edge"] == edge)
            got = abs(t.get("stop", t["front"]) - t["front"]) + t["room"]
            self.assertAlmostEqual(got, span, delta=1.0, msg=(name, t))
            self.assertEqual(waits, "at" if got < 2 * LR.DOUBLE + LR.QUEUE_GAP else "behind", (name, t))
            if waits == "at":
                self.assertNotIn("pull", t, (name, t))
            else:
                self.assertGreater(t["pull"], 0.0, (name, t))

    def test_libuš_is_a_dead_end(self):
        self.assertTrue(any(t.get("stub") for t in self.by[("Libuš", None)]["tracks"]))

    def test_bílá_labuť_rests_on_its_loop_between_the_zebras(self):
        # (the maintainer, #1161: in the single-track loop nearer Florenc between its two zebras, not on the street; the
        # flyover over it is no crossing, the switch to 1442 that no line runs is stood over)
        p = self.by[("Bílá labuť", None)]
        loop = [t for t in p["tracks"] if t["name"] == "loop"]
        self.assertEqual(len(loop), 1)
        self.assertGreater(loop[0]["room"], 90.0)
        for ln in ("7", "23"):
            self.assertEqual(self.line("Bílá labuť", ln), ("loop", "fact"))

    def test_waiting_trams_stand_clear_of_the_crossings(self):
        # (Depo Hostivař's and Březiněveská's hold short of the road, the maintainer, #1161: no front within a crossing's
        # reach on any side-by-side track)
        import json
        with open(os.path.join(ROOT, "data", "city.roads.json"), encoding="utf-8") as f:
            cross = LR.crossings_of(json.load(f))
        for p in self.d["places"]:
            for t in p["tracks"]:
                if t["name"] == LR.PLATFORM:
                    continue
                for off, half in cross.get(t["edge"], ()):
                    self.assertGreaterEqual(abs(off - t["front"]), half - 0.01, (p["name"], t))

    def test_starý_hloubětín_by_the_rule_as_the_review_answered(self):
        # (the maintainer's answer on the card, 2026-12: line 8 on the outer track; our first guess was the inner)
        self.assertEqual(self.line("Starý Hloubětín", "8")[0], "outer")

    def test_every_turn_names_its_tracks_and_every_front_lies_on_its_edge(self):
        import json
        g = json.load(open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8"))
        L = g["edges"]["length"]
        for p in self.d["places"]:
            for key, idx in p["turns"].items():
                self.assertTrue(idx and all(0 <= i < len(p["tracks"]) for i in idx), (p["name"], key))
            for t in p["tracks"]:
                self.assertTrue(0 <= t["front"] <= L[t["edge"]] / 1000 + 0.01 and t["room"] >= 0, (p["name"], t))
            for ln, v in p["lines"].items():
                self.assertIn(v["by"], ("fact", "rule", "only"), (p["name"], ln))

    def test_no_front_lies_behind_where_the_trams_arrive_on_its_track(self):
        # (Vozovna Pankrác: the timetable's B lies on the inner track, its stop 39.5 m along it the way it is run)
        p = self.by[("Vozovna Pankrác", None)]
        t = next(t for t in p["tracks"] if t["name"] == "inner")
        self.assertLessEqual(t["front"] * -t["dir"], 39.6 * -t["dir"] if t["dir"] < 0 else 1e9)


if __name__ == "__main__":
    unittest.main(verbosity=2)
