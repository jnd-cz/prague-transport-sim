# SPDX-License-Identifier: AGPL-3.0-or-later
"""python -P -E tools/test_railway_blind.py: the blind re-read's package gives nothing away, and its comparison counts what it says."""
import json
import os
import random
import sys
import tempfile
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import railway_blind as B  # noqa: E402
import railway_reading as R  # noqa: E402

ROW = {"q": "clear", "why": "", "by": "april", "tracks": [[0.0, "concrete", "used", "high"]], "wire": "yes", "supports": [["mast", 10.0, 5.0, "high"]], "over": [], "signals": [], "note": ""}


class Package(unittest.TestCase):
    def test_bare(self):
        p = {"n": 1012, "set": "track", "tier": 1, "row": [120.0, 34.0, 12], "rows": [{"at": [1.0, 2.0], "heading": [1, 0], "m": 115}], "osm": {"tags": {"name": "X"}}}
        self.assertEqual(B.bare(p), {"n": 1012, "set": "track", "row": [120.0, 34.0, 12], "rows": [{}]})
        x = {"n": 3001, "set": "crossing", "at": [1.0, 2.0], "heading": [1, 0], "size": [60.0, 36.0, 20], "osm": {"barrier": ["no"]}}
        self.assertEqual(set(B.bare(x)), {"n", "set", "row", "size"})

    def test_brief(self):
        """The brief handed over is the first readers' own but for the paragraph that points to the results."""
        with open(os.path.join(B.ROOT, "docs", "research", "railway-reading.md"), encoding="utf-8") as f:
            whole = f.read()
        got = B.brief(whole)
        self.assertNotIn("railway-reading-2026", got)
        self.assertEqual(got.split("## For every set")[1], whole.split("## For every set")[1])

    def test_spots(self):
        marks = [{"due": [float(i), 0.0], "by": "photo" if i % 3 else "V" if i % 2 else None} for i in range(600)]
        got = B.spots(marks, [[1.0, 0.0]], random.Random(1))
        self.assertEqual(Counter(m["by"] == "photo" for m in got), {True: 96, False: 48})
        self.assertNotIn([1.0, 0.0], [m["due"] for m in got])
        self.assertGreater(sum(m["by"] != "photo" for m in got[:72]), 10)          # (mixed, not one kind after the other)

    def test_not_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "x"), "w").close()
            with self.assertRaises(SystemExit):
                B.package(tmp, 1, 1, {}, log=lambda *_: None)


class Answers(unittest.TestCase):
    def folder(self, tmp, name, which, pictures, records):
        os.makedirs(os.path.join(tmp, "read"), exist_ok=True)
        for f, doc in (("plan.json", {"pictures": pictures}), ("batches.json", {name: {"set": which, "pictures": [p["n"] for p in pictures]}}), (f"read/R-{name}.json", {"reader": "R", "batch": name, "pictures": records})):
            with open(os.path.join(tmp, f), "w", encoding="utf-8") as g:
                json.dump(doc, g)
        return B.check(os.path.join(tmp, "read", f"R-{name}.json"), log=lambda *_: None)

    def test_check(self):
        rows = [{"n": 1012, "set": "track", "row": [120.0, 34.0, 12], "rows": [{}]}]
        spot = [{"n": 8001, "set": "marks", "row": [24.0, 9.0, 26], "rows": [{}, {}]}]
        asked = {k: v for k, v in ROW.items() if k != "signals"}
        for name, which, p, r, bad in (
                ("T01", "track", rows, [{"n": 1012, "rows": {"a": ROW}, "note": ""}], 0),
                ("T01", "track", rows, [{"n": 1012, "rows": {"a": asked}, "note": ""}], 1),
                ("E01", "yellow", rows, [{"n": 1012, "rows": {"a": {"yellow": [[4.0, 0.1, "plate", "high"]], "note": ""}}}], 0),
                ("E01", "yellow", rows, [{"n": 1012, "rows": {"a": {"yellow": [[4.0, 0.1, "balise", "high"]], "note": ""}}}], 1),
                ("E01", "yellow", rows, [], 1),
                ("K01", "marks", spot, [{"n": 8001, "places": {"a": [[12.0, 0.0, "dots", "high"]], "b": "hidden"}}], 0),
                ("K01", "marks", spot, [{"n": 8001, "places": {"a": []}}], 1)):
            with self.subTest(name=name, records=r), tempfile.TemporaryDirectory() as tmp:
                self.assertEqual(self.folder(tmp, name, which, p, r), bad)

    def test_met(self):
        n = Counter()
        B.met([[10.0, 0.0, "plate", "both"], [50.0, 0.0, "plate", "april"]], [[10.5, 0.2, "plate", "high"], [80.0, 0.0, "small", "low"]], B.SAME_PLATE, lambda side, sure, has, q: n.update([(side, sure, has)]))
        self.assertEqual(n, {(0, "both", True): 1, (0, "april", False): 1, (1, "high", True): 1, (1, "low", False): 1})

    def test_things(self):
        got = B.things({**ROW, "supports": [["portal", None, None, 30.0, -7.0, "medium"], ["mast", 0.4, 5.0, "high"]], "signals": [["dwarf", 20.0, 2.0, None, "?", "low"]]})
        self.assertEqual(got, {"supports": [[30.0, -7.0, "portal", "medium"]], "signals": [[20.0, 2.0, "dwarf", "low"]]})

    def test_again(self):
        bed = lambda word, sure="high": {**ROW, "tracks": [[0.3, word, "used", sure]]}   # noqa: E731
        one = {**ROW, "tracks": [[0.0, "wood", "used", "low"], [5.0, "concrete", "used", "high"]], "signals": [["dwarf", 10.0, 2.0, 0, "?", "medium"], ["mast", 30.0, 2.0, 0, "?", "high"], ["mast", 50.0, 2.0, 0, "?", "low"]]}
        got = B.weak(one)
        self.assertEqual([k for k, _, _ in got], ["bed", "dwarf", "signal low"])
        for row, say in ((bed("wood"), True), (bed("concrete"), False), (bed("?"), None), ({**bed("wood"), "q": "unreadable"}, None), ({**ROW, "tracks": []}, None), (None, None)):
            self.assertIs(B.again(*got[0], row), say)
        self.assertIs(B.again(*got[1], {**ROW, "signals": [["mast", 10.4, 2.2, 0, "?", "low"]]}), True)       # (a foot there, whatever it is called)
        self.assertIs(B.again(*got[1], ROW), False)

    def test_by_osm(self):
        rows = [{"what": "dwarf", "at": [0.0, 0.0], "confirmed": True}, {"what": "dwarf", "at": [500.0, 0.0], "confirmed": False}, {"what": "bed", "at": [0.0, 0.0], "confirmed": True}]
        n = B.by_osm(rows, [[0.0, 3.0]], log=lambda *_: None)
        self.assertEqual([r.get("osm") for r in rows], [True, False, None])
        self.assertEqual(sum(n["dwarf, contradicted, moved aside"].values()), 20)

    def test_settled(self):
        """Each word lands on its own record, and a record nobody was asked about has none."""
        doc = {"rows": [{"picture": 1, "row": "a", "tracks": [[0.0, 0.0, "wood", "used", "low"], [0.0, 5.0, "wood", "used", "high"], [0.0, 9.0, "?", "used", "low"]]}, {"picture": 1, "row": "b", "tracks": []}],
               "signals": [{"at": None}, {"at": [3.0, 3.0], "k": "dwarf", "sure": "high"}, {"at": [3.0, 3.0], "k": "mast", "sure": "high"}], "plates": [{"picture": 1, "at": [1.0, 1.0]}, {"picture": 1, "at": [2.0, 9.0]}]}
        weak = [{"what": "bed", "picture": 1, "row": "a", "at": [0.0, 0.0], "first": [0.0, "wood", "used", "low"], "confirmed": True}, {"what": "bed", "picture": 1, "row": "a", "at": [0.0, 9.0], "first": [9.0, "?", "used", "low"], "confirmed": None},
                {"what": "dwarf", "picture": 1, "row": "a", "at": [3.0, 3.0], "confirmed": False, "osm": True}]
        got = B.settled(doc, "x", weak, [{"picture": 1, "at": [2.0, 9.0], "confirmed": False}, {"picture": 1, "at": [7.0, 7.0], "sure": "high"}])
        self.assertEqual((got["beds"], got["signals"], got["plates"]), ({"0": [True, None, None]}, {"1": {"osm": True, "second": False}}, [None, False]))
        self.assertEqual([q["at"] for q in got["plates_alone"]], [[7.0, 7.0]])

    def test_key_of(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "blind"))
            self.assertEqual(os.path.basename(B.key_of("/x/second", tmp)), "key.json")
            open(os.path.join(tmp, "blind", "second.key.json"), "w").close()
            self.assertEqual(os.path.basename(B.key_of("/x/second", tmp)), "second.key.json")

    def test_sample(self):
        plan = {"pictures": [{"n": first + i, "set": which} for which, first in R.SETS.items() for i in range(90)]}
        held = {which: {"calibration": [first], "second": [first + 1]} for which, first in R.SETS.items()}
        got = R.sample(plan, held, {p["n"] for p in plan["pictures"]}, 7, 3)
        self.assertEqual({k: len(v) for k, v in got.items()}, {k: 3 * v for k, v in R.BLIND.items()})
        self.assertFalse({first + i for first in R.SETS.values() for i in (0, 1)} & {n for v in got.values() for n in v})


if __name__ == "__main__":
    unittest.main()
