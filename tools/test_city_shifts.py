# SPDX-License-Identifier: AGPL-3.0-or-later
"""The shift bench's runner (tools/city_shifts.py, #1017), what it reads and judges: python -P -E tools/test_city_shifts.py.

No page: the runs it is given, what fails a shift and what is listed only, and the table. The drive itself is the
bench's (tools/bench/city_shift.js); the faults it found have their own checks (tools/test_run_turns.py,
tools/test_city_give_way.py)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import city_shifts as cs  # noqa: E402


def shift(**o):
    """A shift's result as the bench writes it, nothing wrong with it."""
    trip = {"k": 0, "line": "31", "from": "Laurová", "to": "Lehovec", "dep": "06:00:00", "driven": True, "worst": 90, "arrLate": 20}
    return {"spec": "31/10", "run": "31/10", "done": 2, "km": 20.5, "wallS": 120, "trips": [trip, {**trip, "k": 1, "line": "21"}],
            "begins": [{"stop": "ended: end at Pankrác", "until": {"k": 1, "clock": "08:00:00"}}], "stands": [{"s": 90}],
            "collisions": [], "passed": [], "redRuns": [], "overlaps": [], "conflicts": [], "jams": [], **o}


class Specs(unittest.TestCase):
    def test_a_run_its_vehicle_and_its_trips(self):
        self.assertEqual(cs.parse("31/10"), ("31/10", 0, 0, None))
        self.assertEqual(cs.parse("31/10.2"), ("31/10", 1, 0, None))
        self.assertEqual(cs.parse("20/8:4"), ("20/8", 0, 3, 4))
        self.assertEqual(cs.parse("31/10.2:4-6"), ("31/10", 1, 3, 6))

    def test_what_is_no_run(self):
        for bad in ("31", "31/10:0", "31/10:6-4", "31/10:", "a/1", "../31/10"):
            with self.assertRaises(ValueError, msg=bad):
                cs.parse(bad)


class Faults(unittest.TestCase):
    def test_a_day_driven_whole_is_no_fault_whatever_it_waited(self):
        self.assertEqual(cs.faults(shift()), [])
        self.assertEqual(cs.faults(shift(begins=[{"stop": "asked", "until": {"k": 1, "clock": "08:00:00"}}])), [])

    def test_each_fault_by_its_name(self):
        for o, word in (({"collisions": [{}]}, "driven into"), ({"passed": [{}, {}]}, "2 heads passed at stop"), ({"redRuns": [{}]}, "other trams passed"),
                        ({"overlaps": [{}]}, "inside another"), ({"conflicts": [{}]}, "open together"), ({"jams": [{}]}, "circles"),
                        ({"begins": [{"stop": "stuck", "until": {"k": 1, "clock": "08:00:00"}}]}, "stuck on trip 2 at 08:00:00")):
            got = cs.faults(shift(**o))
            self.assertEqual(len(got), 1, o)
            self.assertIn(word, got[0])
        r = shift()
        r["trips"][1].update(driven=False)
        r["trips"][0]["missed"] = ["Pod Karlovem"]
        self.assertEqual(len(cs.faults(r)), 2)

    def test_a_shift_that_failed_says_why(self):
        self.assertEqual(cs.faults({"error": "no run 99/1 on 2026-12-18\n at"}), ["no run 99/1 on 2026-12-18"])


class Table(unittest.TestCase):
    def test_a_row_a_shift_with_as_many_cells_as_the_head(self):
        rows = cs.table([shift(), {"spec": "99/1", "error": "no run"}]).splitlines()
        self.assertEqual(len(rows), 4)
        self.assertEqual({r.count("|") for r in rows}, {rows[0].count("|")})
        self.assertIn("| 31/10 | 31, 21 | 2 of 2 | 20.5 | 0 |", rows[2])


if __name__ == "__main__":
    unittest.main()
