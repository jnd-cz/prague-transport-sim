# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/stop_depots.py: the depot nearest by track to each platform, in its direction, reversing only at a depot (#985).

    python -P -E tools/test_stop_depots.py      (the city graph's part needs data/ and raw/)
"""
import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stop_depots as S  # noqa: E402

# one track along x: depot A's yard ends at node 0 (x -1000), depot B's at node 3 (x 10000); no loop anywhere
NODES = [(-1000, 0), (0, 0), (5000, 0), (10000, 0)]
XY = {"VA": (-900.0, 0.0), "VB": (9900.0, 0.0), "S2": (2000.0, 0.0), "S6": (6000.0, 0.0), "PW": (4000.0, 0.0),
      "PE": (4000.0, 0.0)}
NAMES = {"VA": "Vozovna A", "VB": "Vozovna B", "S2": "Dva", "S6": "Šest", "PW": "Půl", "PE": "Půl"}
# (trip, its stops): PW is the westbound platform, PE the eastbound one
TRIPS = [("w", ["S6", "PW", "S2"]), ("e", ["S2", "PE", "S6"]), ("a", ["VA", "S2"]), ("b", ["S6", "VB"])]


def graph():
    xy = [v for x, y in NODES for v in (x * 1000, y * 1000)]
    edges = [(0, 1), (1, 2), (2, 3)]
    flat = []
    for a, b in edges:
        (x0, y0), (x1, y1) = NODES[a], NODES[b]
        flat.append([x0 * 1000, y0 * 1000, (x1 - x0) * 1000, (y1 - y0) * 1000])
    return {"format": 1, "build": "test", "nodes": {"xy": xy, "kind": ["end", "meet", "meet", "end"]},
            "edges": {"a": [a for a, _ in edges], "b": [b for _, b in edges], "src": ["di"] * 3, "records": [[]] * 3,
                      "length": [abs(NODES[b][0] - NODES[a][0]) * 1000 for a, b in edges], "xy": flat},
            "passes": [0, 1, 1, 0, 1, 1, 2, 0]}


def feed(path):
    rows = {
        "routes.txt": ["route_id,route_short_name,route_type", "R,1,0"],
        "trips.txt": ["route_id,service_id,trip_id"] + [f"R,S,{t}" for t, _ in TRIPS],
        "stops.txt": ["stop_id,stop_name,stop_lat,stop_lon"] + [f"{s},{NAMES[s]},50.0,14.0" for s in XY],
        "stop_times.txt": ["trip_id,arrival_time,departure_time,stop_id,stop_sequence"]
        + [f"{t},06:00:00,06:00:00,{s},{k}" for t, ss in TRIPS for k, s in enumerate(ss, start=1)],
    }
    with zipfile.ZipFile(path, "w") as z:
        for name, lines in rows.items():
            z.writestr(name, "\n".join(lines) + "\n")


class Track(unittest.TestCase):
    def test_a_platforms_depots_follow_its_direction(self):
        with tempfile.TemporaryDirectory() as tmp:
            g, f, t = (os.path.join(tmp, n) for n in ("graph.json", "feed.zip", "truth.json"))
            json.dump(graph(), open(g, "w"))
            feed(f)
            json.dump({"vehicleRuns": {"depots": [{"name": "A", "stop": "Vozovna A", "digit": 1},
                                                  {"name": "B", "stop": "Vozovna B", "digit": 2}]}}, open(t, "w"))
            d = S.build(g, f, t, places=lambda stops: XY)
        st = d["stops"]
        self.assertEqual(d["yards"], {"A": 1, "B": 1})
        # westbound: drives on west into A (5 km); a pull-out to it comes from B, the only depot it can face west from
        self.assertEqual(st["PW"]["in"][0], ["A", 5000])
        self.assertEqual(st["PW"]["out"][0][0], "B")
        self.assertEqual(st["PE"]["in"][0], ["B", 6000])
        self.assertEqual(st["PE"]["out"][0][0], "A")
        # (into A eastbound only by reversing at B, the only place it may: 6 km to B, 11 km back)
        self.assertEqual(st["PE"]["in"][1], ["A", 17000])

    @unittest.skipUnless(os.path.exists(S.GRAPH) and os.path.exists(S.GTFS_ZIP), "needs data/ and raw/")
    def test_the_city(self):
        d = S.build()
        with zipfile.ZipFile(S.GTFS_ZIP) as z:
            import csv
            import io
            names = {r["stop_id"]: r["stop_name"] for r in csv.DictReader(io.TextIOWrapper(z.open("stops.txt"), encoding="utf-8-sig"))}
        first = {}
        for s, v in d["stops"].items():
            if "in" in v:
                first.setdefault(names[s], set()).add(v["in"][0][0])
        # (Sídliště Řepy: Motol is entered from the west by reversing at it; Radlická's runs leave Motol in service)
        for stop, depot in (("Sídliště Řepy", "Motol"), ("Radlická", "Motol"), ("Spořilov", "Pankrác"), ("Lehovec", "Hloubětín")):
            self.assertEqual(first[stop], {depot}, stop)
        self.assertGreater(len(d["stops"]), 600)


if __name__ == "__main__":
    unittest.main(verbosity=2)
