# SPDX-License-Identifier: AGPL-3.0-or-later
"""A day's routes by shape (#1017; src/dayRoutes.js): the file's route of a shape is the day's only where the day's trips
on that shape call at its stops; a shape whose trips call elsewhere (another timetable giving the ID to another way:
L10V11 in October's feed and December's, #1183) gets a stand-in route whose status says why, and its trips are not
driven (src/cityRun.js runRoute's error, the run picker's reason).

    python -P -E tools/test_day_routes.py   (serves the checkout on a free port; the pinned feed's part needs data/
    with city.routes.json, city.speeds.json, city.depots.json and tram.gtfs.zip)
"""
import functools
import http.server
import os
import sys
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["city.routes.json", "city.speeds.json", "city.depots.json", "tram.gtfs.zip"]

# two shapes, A's trips calling at its route's stops, B's somewhere else; C without a route in the file
SYNTHETIC = """async () => {
  const { dayRoutes } = await import('/src/dayRoutes.js');
  const { runRoute } = await import('/src/cityRun.js');
  const route = (shape, stops) => ({ route: '1', route_id: 'L1', direction: 0, shape, trips: 1, status: 'covered', length: 100,
    edges: [[0, 1, 0, 100]], off: [], stops: stops.map((id, k) => [id, k * 50, 1]) });
  const routes = [route('A', ['s1', 's2', 's3']), route('B', ['s1', 's2', 's3']), route('Z', ['s9'])];
  const stopIds = ['s1', 's2', 's3', 's4'];
  const trip = (id, shape) => [id, '1', 'one', 3600, 'three', 3720, 'three', shape];
  const day = { date: '2026-12-19', runs: [], trips: [trip('a1', 'A'), trip('a2', 'A'), trip('b1', 'B'), trip('c1', 'C')],
    stopIds, callStops: [[0, 1, 2], [0, 1, 2], [0, 1, 3], [0, 3]].map((x) => Int32Array.from(x)),
    calls: [[0, 3600, 1, 3660, 2, 3720], [0, 3600, 1, 3660, 2, 3720], [0, 3600, 1, 3660, 2, 3720], [0, 3600, 1, 3720]].map((x) => Int32Array.from(x)) };
  const own = dayRoutes(day, routes);
  const a = runRoute(day, own.byShape, null, 'a1'), b = runRoute(day, own.byShape, null, 'b1'), c = runRoute(day, own.byShape, null, 'c1');
  return { report: own.report, same: own.byShape.get('A') === routes[0], z: own.byShape.get('Z') === routes[2],
    b: own.byShape.get('B').status, n: own.routes.length, a: a.error ?? a.rec.stops.length, bErr: b.error ?? null, cErr: c.error ?? null };
}"""

# the pinned feed's first day: every shape on the file's route; then one shape's trips given another line's shape ID
PINNED = """async () => {
  const { dayRoutes } = await import('/src/dayRoutes.js');
  const { runRoute, forward } = await import('/src/cityRun.js');
  const { readRuns } = await import('/src/runCards.js');
  const { Ways } = await import('/src/cityRuns.js');
  const { TrackGraph } = await import('/src/trackGraph.js');
  const j = async (u) => (await fetch(u)).json();
  const [routes, speeds, depots, truth, graph] = await Promise.all([...['routes', 'speeds', 'depots'].map((n) => j(`/data/city.${n}.json`)),
    j('/data/truth.json'), j('/data/city.graph.json')]);
  const day = await readRuns(await (await fetch('/data/tram.gtfs.zip')).arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
  const own = dayRoutes(day, routes.routes), used = new Set(day.trips.map((t) => t[7]).filter(Boolean));
  // (line 10's busiest shape's trips under line 9's busiest ID: the ID's route stops elsewhere)
  const busiest = (line) => routes.routes.filter((r) => r.route === line).sort((x, y) => y.trips - x.trips)[0].shape;
  const ten = busiest('10'), nine = busiest('9');
  const swapped = { ...day, trips: day.trips.map((t) => (t[7] === ten ? [...t.slice(0, 7), nine] : t[7] === nine ? [...t.slice(0, 7), 'gone'] : t)) };
  const sw = dayRoutes(swapped, routes.routes), tid = day.trips.find((t) => t[7] === ten)[0];
  const g = new TrackGraph(graph), ways = forward(Ways, g, speeds.dir);
  const before = runRoute(day, own.byShape, ways, tid), after = runRoute(swapped, sw.byShape, ways, tid);
  return { date: day.date, used: used.size, report: own.report, file: routes.routes.length, sw: sw.report, nine, ten,
    status: sw.byShape.get(nine).status, before: before.error ?? before.trips.length, after: after.error ?? null };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class DayRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.set_default_timeout(120000)
        cls.page.goto(f"http://127.0.0.1:{cls.server.server_port}/README.md")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()

    def test_a_shape_whose_trips_stop_elsewhere_gets_a_stand_in(self):
        r = self.page.evaluate(SYNTHETIC)
        self.assertEqual(r["report"], {"same": 1, "other": 1, "none": 1, "trips": {"same": 2, "other": 1, "none": 1}})
        self.assertTrue(r["same"], "A's trips call at its route's stops: the file's route")
        self.assertTrue(r["z"], "a route the day does not use stays as it is")
        self.assertEqual(r["n"], 3)
        self.assertIn("another way", r["b"])
        self.assertIn("from the 3. on (s4 where the file has s3)", r["b"])
        self.assertEqual(r["a"], 3, "A's trip drives its route with its three stops")
        self.assertIn(r["b"], r["bErr"], "B's trip is not driven, its reason the stand-in's")
        self.assertIn("is no route over the graph", r["cErr"])

    def test_the_pinned_feeds_day_and_a_shape_id_given_to_another_way(self):
        missing = [n for n in NEEDS if not os.path.exists(os.path.join(ROOT, "data", n))]
        if missing:
            self.skipTest(f"no data/{', data/'.join(missing)}")
        r = self.page.evaluate(PINNED)
        print(f"  {r['date']}: {r['used']} shapes in use, {r['report']}")
        self.assertEqual(r["report"]["other"], 0, "the pinned feed's shapes all call at their routes' stops")
        self.assertEqual(r["report"]["none"], 0)
        self.assertEqual(r["report"]["same"], r["used"])
        self.assertEqual(r["sw"]["other"], 1, f"line 10's {r['ten']} under line 9's {r['nine']}")
        self.assertIn("another way", r["status"])
        self.assertIsInstance(r["before"], int)
        self.assertGreaterEqual(r["before"], 1)
        self.assertIsNotNone(r["after"])
        self.assertIn(r["status"], r["after"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
