# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/junction_corridors.py: which day's buses count, how far a corridor reaches, what a bus street is (#1505).

    python -P -E tools/test_junction_corridors.py          # no data needed
"""
import json
import os
import sys
import tempfile
import types
import unittest

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junction_corridors as jc  # noqa: E402
import junction_reading as jr  # noqa: E402


def service(name, start, end, wednesday="1"):
    return {"service_id": name, "start_date": start, "end_date": end, "wednesday": wednesday}


class Day(unittest.TestCase):
    CAL = [service("work", "20261021", "20261110"), service("saturday", "20261021", "20261110", "0")]
    OFF = [{"date": "20261028", "service_id": "work", "exception_type": "2"}, {"date": "20261028", "service_id": "saturday", "exception_type": "1"}]

    def test_a_holiday_is_not_the_day(self):
        self.assertEqual(jc.busiest_wednesday(self.CAL, self.OFF, {"work": 100, "saturday": 60}), ("20261021", {"work"}))

    def test_what_runs_that_day_only_is_counted(self):
        extra = [*self.OFF, {"date": "20261104", "service_id": "school", "exception_type": "1"}]
        self.assertEqual(jc.busiest_wednesday(self.CAL, extra, {"work": 100, "school": 5}), ("20261104", {"work", "school"}))


class Corridors(unittest.TestCase):
    # 0 -100 m- 1 -200 m- 2 -50 m- 3, and 0 -500 m- 3
    E = {"a": [0, 1, 2, 0], "b": [1, 2, 3, 3], "length": [100000, 200000, 50000, 500000]}

    def test_the_shortest_way_along_them(self):
        self.assertEqual(jc.reach(self.E, {0, 1, 2, 3}, {0}), {0: 0.0, 1: 100.0, 2: 300.0, 3: 350.0})
        self.assertEqual(jc.reach(self.E, {0, 1, 3}, {0})[3], 500.0)

    def test_what_no_corridor_leads_to_is_not_there(self):
        self.assertEqual(jc.reach(self.E, {0}, {0}), {0: 0.0, 1: 100.0})

    def test_links_are_main_streets_too(self):
        self.assertTrue(jc.is_main("primary_link") and jc.is_main("tertiary"))
        self.assertFalse(jc.is_main("residential") or jc.is_main("service"))

    def test_a_street_the_bus_only_crosses_is_none(self):
        mm = lambda *p: np.round(np.diff(np.array(p, float) * 1000, axis=0, prepend=[[0, 0]])).astype(int).ravel().tolist()  # noqa: E731
        city = types.SimpleNamespace(E={"a": [0, 1, 2], "b": [1, 2, 3], "car": [1, 1, 1], "psv": [1, 1, 1],
                                        "xy": [mm((0, 0), (100, 0)), mm((50, -40), (50, 40)), mm((100, 0), (200, 0))]})
        bus = shapely.LineString([(-10, 2), (110, 2)])
        run = lambda n: jc.bus_edges(city, [(bus, n, {"1"})], shapely.STRtree([bus]))  # noqa: E731
        self.assertEqual(run(jc.BUS_TRIPS), {0})
        self.assertEqual(run(jc.BUS_TRIPS - 1), set())


class Works(unittest.TestCase):
    def read(self, doc):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "works.json")
            if doc is not None:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(doc, f)
            return jr.works_of(path, {"junctions": [{"n": 2001}]})

    def test_the_list_is_held_to_the_plan_and_the_words(self):
        self.assertEqual(self.read(None), {})
        self.assertEqual(self.read({"2001": {"A": "temporary"}}), {2001: {"A": "temporary"}})
        for bad in ({"2001": {"A": "yellow"}}, {"9": {"A": "closed"}}):
            with self.assertRaises(SystemExit):
                self.read(bad)


if __name__ == "__main__":
    unittest.main()
