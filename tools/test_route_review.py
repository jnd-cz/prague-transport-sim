# SPDX-License-Identifier: AGPL-3.0-or-later
"""The shown routes read on the orthophoto (tools/route_review.py, #1487): python -P -E tools/test_route_review.py"""
import json
import math
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import route_review as R  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUIET = {"log": lambda *a: None}
CAR = {"id": "car@7+>9", "x": 105.0, "y": 210.0, "s": 10.0, "src": "rule", "stop": [104.0, 205.0], "heading": [0.0, 1.0]}
TRAM = {"id": "55@12-#2", "x": 103.0, "y": 212.0, "s": 12.0, "src": "rule", "stop": [100.0, 206.0], "heading": [0.0, 1.0]}
GAP = {"id": "catenary_pole:rule:1,2", "x": 95.0, "y": 215.0, "s": 15.0, "src": "rule:placement", "by": "gap"}


def doc(ride, picture, at, things):
    """A picture's .json: 44 x 50 m at 20 px a metre, our tram running north."""
    return {"ride": ride, "picture": picture, "s": 20.0 + 40 * picture, "at": at, "heading": [0.0, 1.0], "scale": 20,
            "size": [880, 1000], "things": things}


def fault(picture, cls, ids, text="read", real=None, sure="high", ride="drive"):
    return {"ride": ride, "picture": picture, "class": cls, "things": [], "ids": ids, "text": text, "real_px": real, "sure": sure}


def folder(root, faults, checked=None):
    """The reading folder of two pictures that overlap, the drive's 0 and 1, read by one reader each."""
    for sub in ("drive", "ride", "read"):
        os.makedirs(os.path.join(root, sub), exist_ok=True)
    things = {"C1": CAR, "T1": TRAM, "P1": GAP}
    files = {"drive/000.json": doc("drive", 0, [100.0, 200.0], things), "drive/001.json": doc("drive", 1, [100.0, 220.0], things)}
    for k in (0, 1):
        files[f"read/drive-{k}.json"] = {"read": [{"ride": "drive", "picture": k, "hard": "shadow" if k else ""}],
                                         "faults": [f for f in faults if f["picture"] == k]}
    if checked is not None:
        files["checked.json"] = checked
    for name, d in files.items():
        with open(os.path.join(root, name), "w", encoding="utf-8") as f:
            json.dump(d, f)
    return root


class Reading(unittest.TestCase):
    def test_a_pixel_of_the_right_half_is_a_place(self):
        d = doc("drive", 0, [100.0, 200.0], {})
        self.assertEqual(R.pixel_place(d, 888 + 440, 500), (100.0, 200.0))        # (the middle)
        self.assertEqual(R.pixel_place(d, 888 + 440 + 40, 500 - 100), (102.0, 205.0))    # (2 m right, 5 m on)
        east = {**d, "heading": [1.0, 0.0]}
        self.assertEqual(R.pixel_place(east, 888 + 440 + 40, 500 - 100), (105.0, 198.0))

    def test_the_view_and_the_pixel_place_agree(self):
        class Straight:
            at = staticmethod(lambda s: (100.0, 200.0))
            heading = staticmethod(lambda s: (0.6, 0.8))
        v = R.View(Straight, 0.0)
        d = {**doc("drive", 0, [100.0, 200.0], {}), "heading": [0.6, 0.8]}
        x, y = 107.3, 191.2
        a, b = v.px(x, y)
        got = R.pixel_place(d, a + v.w + 8, b)
        self.assertLess(math.dist(got, (x, y)), 1e-9)

    def test_a_fault_has_the_rule_of_its_thing(self):
        car, gap = {"kind": "car"}, {"kind": "support", "by": "gap"}
        self.assertEqual(R.rule_of("head_in_road", [car]), "car-pole")
        self.assertEqual(R.rule_of("head_in_road", [{"kind": "tram"}]), "tram-pole")
        self.assertEqual(R.rule_of("head_in_road", [{"kind": "tram", "src": "fact"}]), "fact")    # (the maintainer's mark, not the rule's)
        self.assertEqual(R.rule_of("stop_line_off", [{"kind": "tram", "src": "fact"}]), "tram-line")
        self.assertEqual(R.rule_of("support_false", [gap]), "support-gap")
        self.assertEqual(R.rule_of("support_false", [{"kind": "support", "by": "across"}]), "support-place")
        self.assertEqual(R.rule_of("zebra_missing", []), "zebra-osm")
        for cls, (_, by) in R.CLASSES.items():
            self.assertLessEqual(set(by.values()), set(R.RULES), cls)

    def test_the_rules_name_files_and_functions_that_are_there(self):
        for key, (where, _) in R.RULES.items():
            if not where:
                continue
            path = where.split()[0]
            with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                text = f.read()
            for name in re.findall(r"[A-Za-z_][\w.]*", re.sub(r"\(.*", "", where[len(path):])) if path.endswith(".py") else ():
                if name in ("signal", "rules"):
                    continue
                self.assertRegex(text, rf"(def|class) {name.split('.')[-1]}\b", f"{key}: {name}")
            for name in re.findall(r"\b[A-Z][A-Z_]{3,}\b", where):
                self.assertIn(name, text, f"{key}: {name}")

    def test_windows_cover_the_way_and_what_stands_past_its_end(self):
        for length in (1483.0, 4928.0):
            w = R.windows(length)
            self.assertLessEqual(max(b - a for a, b in zip(w, w[1:])), R.STEP)
            self.assertLessEqual(w[0] - R.LONG / 2, 0)
            self.assertGreaterEqual(w[-1] + R.LONG / 2, length + 20)    # (the last stop's head stands past the way: #1490)

    def test_a_way_goes_on_straight_past_its_ends(self):
        w = R.Straight(100.0, 200.0, 0.6, 0.8)
        x, y = w.at(R.LONG / 2)
        self.assertLess(math.dist((x, y), (100.0, 200.0)), 1e-6)
        x, y = w.at(R.LONG + 10)
        self.assertLess(math.dist((x, y), (100.0 + 0.6 * (R.LONG / 2 + 10), 200.0 + 0.8 * (R.LONG / 2 + 10))), 1e-6)

    def test_a_streets_shade_is_taken_out(self):
        """A painted bar in deep shade stands out from its street nearly as it does in the sun."""
        import numpy as np
        road = np.full((240, 480, 3), 110, dtype=np.uint8)
        road[60:180, 60:72] = road[60:180, 420:432] = 190
        road[:, :240] = (road[:, :240] * 0.15).astype(np.uint8)
        got = R.lifted(road).astype(int)
        step = lambda x: int(got[120, x + 6, 0] - got[120, x + 40, 0])  # noqa: E731
        self.assertEqual((got.shape, R.lifted(road).dtype), (road.shape, np.uint8))
        self.assertLess(int(road[120, 66, 0]) - int(road[120, 100, 0]), 15)    # (as the photo holds it)
        self.assertGreater(step(60), 0.6 * step(420))
        self.assertLess(abs(int(got[20, 120, 0]) - int(got[20, 360, 0])), 40)

    def test_a_tile_is_fetched_only_when_asked(self):
        """The photo is the held tiles' unless --fetch says so (AGENTS.md: a fetch is put to the maintainer first)."""
        import inspect
        self.assertIs(inspect.signature(R.pictures).parameters["fetch"].default, False)
        self.assertIs(inspect.signature(R.gap_sheets).parameters["fetch"].default, False)


class Gather(unittest.TestCase):
    def gather(self, faults, checked=None):
        with tempfile.TemporaryDirectory() as t:
            return R.gather(folder(t, faults, checked), points=[], **QUIET)

    def test_a_fault_two_pictures_show_is_one_the_surer_reading_kept(self):
        got = self.gather([fault(0, "head_in_road", [CAR["id"]], "maybe", sure="low"),
                           fault(1, "head_in_road", [CAR["id"]], "sure", sure="high"),
                           fault(0, "stop_line_off", [CAR["id"]])])
        self.assertEqual([(f["class"], f["text"], f["rule"]) for f in got["faults"]],
                         [("head_in_road", "sure", "car-pole"), ("stop_line_off", "read", "car-line")])
        self.assertEqual(got["faults"][0]["id"], "head_in_road:car@7+>9")
        self.assertEqual(got["read"]["drive"], {"0": "", "1": "shadow"})

    def test_things_unnamed_are_one_by_their_place(self):
        # (picture 1's middle lies 20 m on: the same place 400 px lower in it)
        near = [fault(0, "head_missing", [], real=[1328, 400]), fault(1, "head_missing", [], real=[1338, 800])]
        far = fault(1, "head_missing", [], real=[1328, 300])
        got = self.gather([*near, far])
        self.assertEqual([f["place"] for f in got["faults"]], [[100.0, 205.0], [100.0, 230.0]])
        self.assertEqual({f["rule"] for f in got["faults"]}, {"car-head"})

    def test_a_head_read_beside_a_surveyed_signal_stands_on_it(self):
        """The photo lies off on a bridge's deck, the survey does not: 1 m and nearer is the survey's point."""
        for right, want, on in ((0.8, [100.8, 200.0], "dtmp:1"), (1.5, [100.0, 200.0], None)):
            with tempfile.TemporaryDirectory() as t:
                folder(t, [fault(0, "head_in_road", [CAR["id"]], real=[1328, 500]), fault(0, "stop_line_off", [CAR["id"]], real=[1328, 500])])
                path = os.path.join(t, "drive", "000.json")
                with open(path, encoding="utf-8") as f:
                    d = json.load(f)
                d["things"]["U1"] = {"id": "dtmp:1", "x": 100.0 + right, "y": 200.0, "s": 5.0}
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(d, f)
                by = {f["class"]: f for f in R.gather(t, points=[], **QUIET)["faults"]}
            self.assertEqual((by["head_in_road"]["place"], by["head_in_road"].get("onSurvey")), (want, on))
            self.assertEqual(by["stop_line_off"]["place"], [100.0, 200.0])    # (a line is painted, no pole's)

    def test_a_pole_read_beside_the_archives_stands_on_it(self):
        """A signal before a pole for a head, a pole alone for the wire; what the second reading placed too."""
        points = [(100.3, 200.0, 606010, "dtmp:pole"), (100.7, 200.0, 605250, "dtmp:signal"), (90.0, 205.5, 605250, "dtmp:other")]
        faults = [fault(0, "head_off", [CAR["id"]], real=[1328, 500]), fault(0, "support_missing", [], real=[1128, 400])]
        with tempfile.TemporaryDirectory() as t:
            by = {f["class"]: f for f in R.gather(folder(t, faults), points=points, **QUIET)["faults"]}
            self.assertEqual((by["head_off"]["place"], by["head_off"]["onSurvey"], by["head_off"]["readAt"]), ([100.7, 200.0], "dtmp:signal", [100.0, 200.0]))
            self.assertEqual((by["support_missing"]["place"], by["support_missing"].get("onSurvey")), ([90.0, 205.0], None))
        with tempfile.TemporaryDirectory() as t:
            # (a pole the survey has and the rule leaves out: the rule's fault, no fact)
            f = next(f for f in R.gather(folder(t, faults), points=points, supports=[(90.4, 205.0, "ti:5 (221 28)")], **QUIET)["faults"]
                     if f["class"] == "support_missing")
            self.assertEqual(f["rule"], "support-second")
            self.assertIn("ti:5 (221 28)", f["held"])
        with tempfile.TemporaryDirectory() as t:
            checked = {by["head_off"]["id"]: {"place": [100.2, 200.4]}}
            f = next(f for f in R.gather(folder(t, faults, checked), points=points[:1], **QUIET)["faults"] if f["class"] == "head_off")
            self.assertEqual((f["place"], f["readAt"]), ([100.3, 200.0], [100.2, 200.4]))

    def test_the_second_reading_drops_changes_and_adds(self):
        faults = [fault(0, "head_in_road", [CAR["id"]]), fault(0, "support_false", [GAP["id"]]), fault(0, "head_off", [TRAM["id"]], real=[1400, 400])]
        got = self.gather(faults, {
            "head_in_road:car@7+>9": {"class": "head_false"},
            f"support_false:{GAP['id']}": {"drop": "it stands there"},
            f"head_off:{TRAM['id']}": {"sure": "low"},
            "zebra_missing:1,2": {"class": "zebra_missing", "ride": "ride", "s": 3, "x": 1.0, "y": 2.0, "place": [1.0, 2.0], "text": "added"}})
        self.assertEqual([(f["id"], f["rule"], f["sure"]) for f in got["faults"]],
                         [("head_false:car@7+>9", "car-head", "high"), (f"head_off:{TRAM['id']}", "tram-pole", "low"),
                          ("zebra_missing:1,2", "zebra-osm", "high")])
        self.assertEqual([(f["id"], f["drop"]) for f in got["dropped"]], [(f"support_false:{GAP['id']}", "it stands there")])

    def test_the_table_counts_by_rule_the_most_first(self):
        got = self.gather([fault(0, "head_in_road", [CAR["id"]]), fault(0, "support_false", [GAP["id"]]), fault(0, "support_in_road", [GAP["id"]])])
        self.assertEqual(R.table(got), [("support-gap", {"support_false": {"drive": 1}, "support_in_road": {"drive": 1}}, 2, 2),
                                        ("car-pole", {"head_in_road": {"drive": 1}}, 1, 1)])
        lines = []
        R.printed(got, log=lines.append)
        self.assertIn("3 faults, 0 readings dropped", lines[-1])


FIVE = [fault(0, "head_off", [CAR["id"]], real=[1328 + 100, 300]), fault(0, "stop_line_off", [TRAM["id"]], real=[1328, 420]),
        fault(0, "support_false", [GAP["id"]]), fault(0, "support_missing", [], real=[1128, 400]),
        fault(0, "zebra_tracks", [], real=[1328, 100])]


def cards_of(faults, checked=None):
    """{class: card} of the faults, one a class."""
    with tempfile.TemporaryDirectory() as t:
        return {c["fault"]: c for c in R.cards(R.gather(folder(t, faults, checked), points=[], **QUIET))}


def three(root):
    """The cards of a car's pole off its place, a tram's stop line, a false support and a zebra across the tracks."""
    with tempfile.TemporaryDirectory() as t:
        got = R.gather(folder(t, FIVE), points=[], **QUIET)
    os.makedirs(os.path.join(root, "reports", "review"))
    os.makedirs(os.path.join(root, "reports", "reviews"))
    return R.write_set(got, "g", root, **QUIET)


class Cards(unittest.TestCase):
    def test_a_card_offers_what_its_fault_can_be_answered_with(self):
        with tempfile.TemporaryDirectory() as t:
            d = three(t)
        self.assertEqual((d["issue"], d["line"], d["answer_key"], d["graph"]), (1487, "city", "id", "g"))
        by = {c["fault"]: c for c in d["findings"]}
        self.assertEqual(len({c["id"] for c in d["findings"]}), 5)
        self.assertEqual(by["head_off"]["options"], [R.FINE, R.AS_READ, R.ELSE, R.UNSURE])
        self.assertEqual(by["head_off"]["place_options"], {R.ELSE: 1})
        self.assertEqual([m["color"] for m in by["head_off"]["marks"]], [R.OURS, R.READ])
        self.assertEqual(by["support_false"]["options"][0], R.NONE_THERE)
        self.assertEqual((by["zebra_tracks"]["options"], by["zebra_tracks"]["place_options"]), ([R.SO, R.FINE, R.UNSURE], {}))
        # a stop line's card marks the line, not the pole
        self.assertEqual([by["stop_line_off"]["marks"][0][k] for k in "xy"], TRAM["stop"])
        # a card says whether its answer becomes a fact (docs/review.md)
        facts = {k for k, c in by.items() if c["info"].endswith(f"Suggested: \"{R.AS_READ}\". It becomes a fact of this place.")}
        self.assertEqual(facts, {"head_off", "stop_line_off", "support_missing"})
        self.assertTrue(by["support_false"]["info"].endswith("Only a place clicked becomes a fact."))
        self.assertTrue(by["zebra_tracks"]["info"].endswith("no fact of this place is written."))
        self.assertEqual({k for k, c in by.items() if c["fact"]}, facts | {"support_false"})
        for k, c in by.items():    # (#1490: the first answer writes nothing)
            self.assertIsInstance(self.answer(c, c["options"][0]), str, k)

    def test_the_maintainers_own_mark_is_asked_about_and_named(self):
        with tempfile.TemporaryDirectory() as t:
            folder(t, [fault(0, "head_in_road", [TRAM["id"]], real=[1328, 420])])
            path = os.path.join(t, "drive", "000.json")
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            d["things"]["T1"]["src"] = "fact"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(d, f)
            c, = R.cards(R.gather(t, points=[], **QUIET))
        self.assertEqual([m["label"] for m in c["marks"]], ["the maintainer's own mark", "read on the photo"])
        self.assertIn("in place of the maintainer's own mark", c["info"])
        self.assertIn("the maintainer placed it", R.unfit(c, {"v": R.AS_READ, "seen": "both", "look": ""}))
        self.assertIsNone(R.unfit(c, {"v": R.FINE, "look": ""}))

    def test_what_settles_on_the_photo(self):
        """#1490: a fact needs its flight and a sure or twice-read reading; "there is none" needs both flights."""
        faults = [fault(0, "head_off", [CAR["id"]], real=[1428, 300]), fault(0, "support_false", [GAP["id"]]),
                  fault(0, "head_false", [TRAM["id"]])]
        by, low = cards_of(faults), cards_of([{**f, "sure": "medium"} for f in faults])
        fit = lambda c, **a: R.unfit(c, {"look": "", **a}) is None  # noqa: E731
        blind, told = {"on": "2026-12-23", "by": "x", "blind": True}, {"on": "2026-12-23", "by": "x", "blind": False}
        for c, a, want in ((by["head_off"], {"v": R.AS_READ, "seen": "june"}, True), (by["head_off"], {"v": R.AS_READ}, False),
                           (by["head_off"], {"seen": "both"}, False), (low["head_off"], {"v": R.AS_READ, "seen": "both"}, False),
                           (low["head_off"], {"v": R.AS_READ, "seen": "june", "again": blind}, True), (low["head_off"], {"v": R.FINE}, True),
                           (low["head_off"], {"v": R.AS_READ, "seen": "june", "again": told}, False), (low["head_off"], {"v": R.AS_READ, "seen": "both", "again": told}, True),
                           (by["head_false"], {"v": R.NONE_THERE, "seen": "april"}, False), (by["head_false"], {"v": R.NONE_THERE, "seen": "both"}, True),
                           (low["head_false"], {"v": R.NONE_THERE, "seen": "both"}, False), (by["support_false"], {"v": R.NONE_THERE, "seen": "june"}, False),
                           (low["support_false"], {"v": R.NONE_THERE, "seen": "both"}, True)):
            self.assertEqual(fit(c, **a), want, (c["fault"], c["sure"], a))

    def test_a_second_reading_is_taken_from_its_record_alone(self):
        """#1490: a reading that called itself read twice was no crop of the second reader's."""
        c, = cards_of([{**fault(0, "head_off", [CAR["id"]], real=[1428, 300]), "sure": "medium"}]).values()
        every, look = {c["id"]: c}, {"v": R.AS_READ, "seen": "both", "look": "the mast"}
        record = {"on": "2026-12-23", "by": "the second review", "blind": True, "read": {c["id"]: [4]}}
        for settled, second in (({c["id"]: look}, []), ({c["id"]: {**look, "again": True}}, [record]), ({c["id"]: look}, [record, record]),
                                ({c["id"]: look}, [{**record, "read": {c["id"]: [4], "nothing:1": []}}])):
            with self.assertRaises(SystemExit):
                R.settled_cards(every, settled, second)
        for blind, says in ((True, "not told"), (False, "who knew")):
            done, = R.settled_cards(every, {c["id"]: look}, [{**record, "blind": blind}])
            self.assertEqual(done["again"], {"on": "2026-12-23", "by": "the second review", "blind": blind, "crops": [4]})
            (_, fact), = R.facts_of(done, done)
            self.assertTrue(fact["source"].endswith(f"; read the same by a second reader {says} the first reading (the second review, 2026-12-23)"), fact["source"])

    def test_the_committed_facts_say_what_the_set_says(self):
        """Each fact of data/truth.json that was read on the photo is one the committed set settles, in its words: the
        flight, what was seen and any second reading; the sections' notes name what such a fact holds."""
        with open(os.path.join(R.ROOT, "reports", "review", R.SET), encoding="utf-8") as f:
            settled = {c["id"]: c for c in json.load(f)["settled"]}
        with open(os.path.join(R.ROOT, "data", "truth.json"), encoding="utf-8") as f:
            truth = json.load(f)
        said = {}
        for c in settled.values():
            got = R.facts_of(c, c)
            for section, fact in [] if isinstance(got, str) else got:
                self.assertIsNone(R.unfit(c, c), c["id"])
                said.setdefault((section, str(fact["id"])), set()).add(fact["source"])
        held = {}
        for section, part in (("tramSignals", "facts"), ("streetHeads", "facts"), ("tractionPoles", "poles"), ("zebraTracks", "ways")):
            for q in R.MORE_NOTES.get(section, (R.READ_NOTE,)):
                self.assertEqual(truth[section]["note"].count(q), 1, (section, q))
            for fact in truth[section][part]:
                if f"reports/review/{R.SET}" in fact["source"] and R.WORD in fact["source"]:
                    held[section, str(fact["id"])] = fact["source"]
        self.assertTrue(held)
        self.assertEqual(set(held), set(said))
        for i, source in held.items():
            self.assertEqual(source, "; ".join(s for s in sorted(said[i], key=source.find)), i)
        import city_heads
        import pole_review
        import signal_review
        for section, note in (("tramSignals", signal_review.NOTE), ("streetHeads", city_heads.STREET_NOTE), ("tractionPoles", pole_review.NOTE)):
            for q in R.MORE_NOTES[section]:
                self.assertIn(q, note, section)

    def answer(self, card, v, **more):
        return R.facts_of(card, {"v": v, "x": card["x"], "y": card["y"], **more})

    def test_a_head_goes_only_where_it_was_read_that_there_is_none(self):
        """#1490, point 1: a card of a wrong pole or line with no place read says nothing of the head being there."""
        by = cards_of([fault(0, "head_in_road", [TRAM["id"]]), fault(0, "stop_line_off", [CAR["id"]]),
                       fault(0, "head_missing", [TRAM["id"]]), fault(0, "head_false", [CAR["id"]])])
        for cls in ("head_in_road", "stop_line_off", "head_missing"):
            self.assertEqual(by[cls]["options"][0], R.NOT_HERE)
            self.assertNotIn(R.NONE_THERE, by[cls]["options"])
            self.assertIsInstance(self.answer(by[cls], R.NOT_HERE), str, cls)
        self.assertEqual(by["head_false"]["options"][:2], [R.FINE, R.NONE_THERE])
        (section, fact), = self.answer(by["head_false"], R.NONE_THERE)
        self.assertEqual((section, fact["head"], "pole" in fact), ("streetHeads", False, False))
        (section, fact), = self.answer(by["head_in_road"], R.ELSE, px=101.0, py=211.0)
        self.assertEqual((section, fact["head"], fact["pole"]), ("tramSignals", True, [101.0, 211.0]))

    def test_a_missing_heads_neighbours_and_an_arm_get_no_fact(self):
        """#1490, points 1 and 2: the place read is not the thing's named, so it is no place of it."""
        by = cards_of([fault(0, "head_missing", [TRAM["id"]], real=[1328, 420]), fault(0, "head_double", [CAR["id"]], real=[1328, 420]),
                       fault(0, "support_arm", [GAP["id"]], real=[1328, 420])])
        for cls, c in by.items():
            self.assertFalse(c["fact"], cls)
            for v in c["options"]:
                self.assertIsInstance(self.answer(c, v, px=101.0, py=211.0), str, (cls, v))
        self.assertEqual(by["support_arm"]["options"], [R.SO, R.FINE, R.UNSURE])

    def test_no_pole_is_placed_beside_a_surveyed_one(self):
        """#1490, point 2: a placed pole takes away the rule's, never the survey's."""
        surveyed = {**GAP, "id": "catenary_pole:ti:5", "src": "dtm-ti-wms"}
        surveyed.pop("by")
        with tempfile.TemporaryDirectory() as t:
            folder(t, [fault(0, "support_off", ["catenary_pole:ti:5"], real=[1328, 420]), fault(0, "support_in_road", [GAP["id"]], real=[1328, 420])])
            path = os.path.join(t, "drive", "000.json")
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            d["things"]["P2"] = surveyed
            with open(path, "w", encoding="utf-8") as f:
                json.dump(d, f)
            by = {c["fault"]: c for c in R.cards(R.gather(t, **QUIET))}
        self.assertFalse(by["support_off"]["fact"])
        self.assertTrue(self.answer(by["support_off"], R.AS_READ).startswith("held"))
        self.assertEqual(self.answer(by["support_in_road"], R.AS_READ)[0][0], "tractionPoles")

    def test_a_place_the_photo_displaces_is_held(self):
        by = cards_of(FIVE, {"support_missing:%s" % self.key(): {"held": "the deck lies off"}})
        c = by["support_missing"]
        self.assertFalse(c["fact"])
        self.assertTrue(c["info"].endswith("No fact of this place is written: the deck lies off."))
        self.assertEqual(self.answer(c, R.AS_READ), "held: the deck lies off")

    @staticmethod
    def key():
        return cards_of(FIVE)["support_missing"]["id"].split(":", 1)[1]

    def test_the_set_asks_every_place_and_a_sample_of_a_rule(self):
        """docs/review.md, by rule and sample: 30 zebras of a rule are asked by ten, a card that places something always."""
        with tempfile.TemporaryDirectory() as t:
            many = [{**fault(0, "zebra_tracks", [], real=[1328, 100]), "real_px": [900 + 140 * (k % 6), 40 + 140 * (k // 6)]} for k in range(30)]
            got = R.gather(folder(t, [*many, fault(0, "support_missing", [], real=[1128, 400]), fault(0, "support_false", [GAP["id"]]),
                                      fault(0, "head_off", [CAR["id"]], real=[1328, 300])]), points=[], **QUIET)
            self.assertEqual(len(got["faults"]), 33)
            os.makedirs(os.path.join(t, "reports", "review"))
            os.makedirs(os.path.join(t, "reports", "reviews"))
            d = R.write_set(got, "g", t, **QUIET)
            classes = {c["class"]: c for c in d["classes"]}
            self.assertEqual({k: (c["members"], c["cards"], c["byRule"]) for k, c in classes.items()},
                             {"zebra-tracks": (30, 10, 20), "support-source place": (1, 1, 0), "car-pole place": (1, 1, 0),
                              "support-gap": (1, 1, 0)})    # (a pole read as not there is asked by its rule)
            self.assertIsNone(classes["car-pole place"]["rule"])
            # every card's answer finds its rule, whatever the class is called
            for c in d["findings"]:
                for v in c["options"]:
                    self.answer(c, v, px=c["x"], py=c["y"])
            # an answer against the rule: its others are asked
            refuted = next(c for c in d["findings"] if c["fault"] == "zebra_tracks")
            with open(os.path.join(t, "reports", "reviews", "city.json"), "w", encoding="utf-8") as f:
                json.dump({"items": {"1": {"kind": R.KIND, "id": refuted["id"], "x": refuted["x"], "y": refuted["y"], "t": 1, "v": R.FINE}}}, f)
            again = {c["class"]: c for c in R.write_set(got, "g", t, **QUIET)["classes"]}["zebra-tracks"]
            self.assertEqual((again["against"], again["byRule"]), (1, 0))

    def imported(self, answers, truth, store="city.json"):
        with tempfile.TemporaryDirectory() as t:
            by = {c["fault"]: c for c in three(t)["findings"]}
            os.makedirs(os.path.join(t, "data"))
            path = os.path.join(t, "data", "truth.json")
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                json.dump(truth, f, indent=1)
                f.write("\n")
            items = {str(i): {"kind": R.KIND, "id": by[k]["id"], "x": by[k]["x"], "y": by[k]["y"], "t": 1798000000000, **a}
                     for i, (k, a) in enumerate(answers)}
            with open(os.path.join(t, "reports", "reviews", store), "w", encoding="utf-8") as f:
                json.dump({"items": items}, f)
            log = []
            counts = [R.do_import(t, log=log.append) for _ in range(2)]    # (twice: the same facts, none doubled)
            self.assertEqual(*counts)
            with open(path, encoding="utf-8") as f:
                return json.load(f), counts[0], log

    def test_the_answers_become_facts_of_heads_and_poles_only(self):
        old = {"id": "car@7+>9", "kind": "car", "head": True, "pole": [1.0, 1.0], "class": "car/spot", "answer": "right", "source": "before"}
        empty = {"other": 1, "tramSignals": {"note": "n", "facts": []}, "streetHeads": {"note": "s", "facts": [old]},
                 "tractionPoles": {"note": "p", "poles": [{"id": "z", "x": 0.0, "y": 0.0, "source": "q"}], "walls": [3]}}
        t, counts, log = self.imported([("head_off", {"v": R.AS_READ}), ("stop_line_off", {"v": R.ELSE, "px": 101.234, "py": 207.0, "note": "seen"}),
                                        ("support_missing", {"v": R.AS_READ}), ("support_false", {"v": R.NONE_THERE}),
                                        ("zebra_tracks", {"v": R.SO})], empty)
        self.assertEqual(counts, {"streetHeads": 1, "tramSignals": 1, "tractionPoles": 1})
        car, = t["streetHeads"]["facts"]    # (the older answer keeps its class and source, the pole is the new one)
        self.assertEqual((car["pole"], car["class"], car["answer"], car["head"]), ([105.0, 210.0], "car/spot", "right", True))
        self.assertEqual(car["poleWas"], [1.0, 1.0])    # (the place it had stays in the fact)
        self.assertTrue(car["source"].startswith("before; the maintainer's answer, reports/review/first-rides.json ("))
        self.assertEqual(car["source"].count(R.SET), 1)
        tram, = t["tramSignals"]["facts"]
        self.assertEqual({k: tram[k] for k in ("id", "node", "edge", "dir", "toward", "head", "at")},
                         {"id": "55@12-", "node": 55, "edge": 12, "dir": -1, "toward": [0.0, 1.0], "head": True, "at": [101.23, 207.0]})
        self.assertNotIn("pole", tram)
        self.assertEqual(tram["lineWas"], TRAM["stop"])    # (where the build had it)
        self.assertIn("note: seen", tram["source"])
        self.assertEqual([(p["x"], p["y"]) for p in t["tractionPoles"]["poles"]], [(90.0, 205.0), (0.0, 0.0)])
        self.assertEqual((t["tractionPoles"]["walls"], t["tractionPoles"]["note"], t["other"]), ([3], "p" + R.READ_NOTE + R.HOW_NOTE, 1))
        self.assertEqual(sum(R.RULE_S in line for line in log), 4)    # (the false support and the zebra, both times)

    def test_a_tram_heads_fact_of_an_earlier_graph_takes_the_answer(self):
        """One fact a head: the node and the way the tram runs say which, the edge's number changes with the graph."""
        old = {"id": "55@3-", "node": 55, "edge": 3, "dir": -1, "toward": [0.1, 0.99], "head": True, "pole": [9.0, 9.0], "answer": "a", "source": "b"}
        back = {**old, "id": "55@3+", "dir": 1, "toward": [-0.1, -0.99]}
        t, _, _ = self.imported([("stop_line_off", {"v": R.AS_READ})], {"tramSignals": {"note": "", "facts": [back, old]}})
        facts = {f["id"]: f for f in t["tramSignals"]["facts"]}
        self.assertEqual(set(facts), {"55@3-", "55@3+"})
        self.assertEqual(facts["55@3+"], back)
        self.assertEqual((facts["55@3-"]["at"], facts["55@3-"]["pole"], facts["55@3-"]["edge"]), ([100.0, 204.0], [9.0, 9.0], 3))

    def test_what_the_photo_settles_leaves_the_set_and_says_who_read_it(self):
        with tempfile.TemporaryDirectory() as t:
            zebra = "zebra_tracks:zebra@1,2"
            got = R.gather(folder(t, FIVE, {zebra: {"class": "zebra_tracks", "ride": "ride", "s": 3, "x": 1.0, "y": 2.0, "place": [1.0, 2.0],
                                                    "text": "over both", "ways": [77]}}), points=[], **QUIET)
            by = {f["class"]: f["id"] for f in got["faults"]}
            os.makedirs(os.path.join(t, "reports", "review"))
            os.makedirs(os.path.join(t, "reports", "reviews"))
            os.makedirs(os.path.join(t, "data"))
            look = {i: {"v": v, "seen": seen, "look": "seen"} for i, v, seen in (
                (by["head_off"], R.AS_READ, "april"), (by["support_false"], R.NONE_THERE, "both"), (by["support_missing"], R.AS_READ, "both"), (zebra, R.SO, "june"))}
            d = R.write_set(got, "g", t, settled=look, **QUIET)
            self.assertEqual({c["id"] for c in d["settled"]}, set(look))
            self.assertFalse({c["id"] for c in d["findings"]} & set(look))
            self.assertEqual(len(got["faults"]), len(d["settled"]) + len(d["findings"]) + len(d["byRule"]))
            self.assertTrue(all(c["answered"] + c["cards"] + c["byRule"] == c["members"] for c in d["classes"]))
            path = os.path.join(t, "data", "truth.json")
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                json.dump({"streetHeads": {"note": "", "facts": []}, "tractionPoles": {"note": "", "poles": []}}, f, indent=1)
                f.write("\n")
            # (the maintainer's own answer goes before the photo's)
            with open(os.path.join(t, "reports", "reviews", "city.json"), "w", encoding="utf-8") as f:
                json.dump({"items": {"1": {"kind": R.KIND, "id": by["support_missing"], "t": 1798000000000, "v": R.FINE}}}, f)
            for _ in range(2):
                self.assertEqual(R.do_import(t, **QUIET), {"streetHeads": 1, "zebraTracks": 1})
            with open(path, encoding="utf-8") as f:
                truth = json.load(f)
            way, = truth["zebraTracks"]["ways"]
            self.assertEqual((way["id"], way["at"]), (77, [1.0, 2.0]))
            self.assertIn("the maintainer", truth["zebraTracks"]["note"])
            self.assertIn("tools/tile_zebras.py", truth["readers"]["zebraTracks"])
            head, = truth["streetHeads"]["facts"]
            for fact, day in ((way, "8 June 2024"), (head, "7-8 April 2026")):
                self.assertTrue(fact["source"].startswith(f"read on IPR's orthophoto of {day}, "), fact["source"])
                self.assertNotIn("the maintainer's answer", fact["source"])
            self.assertEqual(truth["tractionPoles"]["poles"], [])
            # (a place the maintainer gave is not the photo's to move)
            head.update(source="the maintainer's answer", pole=[1.0, 1.0])
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                json.dump(truth, f, indent=1)
                f.write("\n")
            with self.assertRaisesRegex(SystemExit, "the maintainer's pole"):
                R.do_import(t, **QUIET)
            for bad in ({"nothing:1": {"look": ""}}, {by["support_false"]: {"v": R.UNSURE, "look": ""}}):
                with self.assertRaises(SystemExit):
                    R.write_set(got, "g", t, settled=bad, **QUIET)

    def test_the_citys_store_and_a_lines_are_read_the_newest_answer_kept(self):
        """The set opens on the city's page, which saves to city.json; ?line=17&review=... saves to line17.json."""
        empty = {"tractionPoles": {"note": "", "poles": []}}
        for store in ("city.json", "line17.json"):
            self.assertEqual(self.imported([("support_missing", {"v": R.AS_READ})], empty, store)[1], {"tractionPoles": 1}, store)
        with tempfile.TemporaryDirectory() as t:
            for name, at, v in (("line17.json", 5, R.FINE), ("city.json", 9, R.AS_READ), ("line9.json", 7, R.UNSURE)):
                with open(os.path.join(t, name), "w", encoding="utf-8") as f:
                    json.dump({"items": {"1": {"kind": R.KIND, "id": "a", "t": at, "v": v}}}, f)
            self.assertEqual(R.newest(t, {"a": {}})["a"]["v"], R.AS_READ)

    def test_an_answer_that_settles_nothing_writes_nothing(self):
        empty = {k: {"note": "", p: []} for k, p in (("tramSignals", "facts"), ("streetHeads", "facts"), ("tractionPoles", "poles"))}
        t, counts, log = self.imported([("head_off", {"v": R.ELSE}), ("stop_line_off", {"v": R.FINE}), ("support_missing", {"v": R.UNSURE}),
                                        ("support_false", {"v": R.NONE_THERE, "x": 300.0})], empty)
        self.assertEqual((t, counts), (empty, {}))
        self.assertEqual(sum("its place was not placed" in line or "does not hold" in line or line.endswith("unsure") or "moved" in line
                             for line in log), 8)


class Gaps(unittest.TestCase):
    def test_a_gap_is_between_two_surveyed_supports_along_the_route(self):
        """Edge 0 run up and edge 1 down: the gap goes on over the join, a rule's pole beside a surveyed one is in none."""
        sup = {0: [(10.0, "a", False), (30.0, "r1", True), (50.0, "b", False), (50.5, "r2", True)], 1: [(80.0, "r3", True), (60.0, "c", False)]}
        got = R.gaps_of(sup, [(0, 1, 0.0, 60.0), (1, -1, 100.0, 40.0)])
        self.assertEqual(got, [(40.0, 30.0, "r1"), (50.0, 80.0, "r3")])


if __name__ == "__main__":
    unittest.main()
