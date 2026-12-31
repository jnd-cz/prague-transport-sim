# SPDX-License-Identifier: AGPL-3.0-or-later
"""A day's routes by shape (#1017; src/dayRoutes.js): a shape runs the file's route of its line that calls at its trips'
stops, whatever ID the timetable gives it (PID numbers its shapes anew in nearly every release: L10V11 in October's feed
and December's, #1183); a shape without one whose ID the file gives to other stops gets a stand-in route whose status
says why, and its trips are not driven (src/cityRun.js runRoute's error, the run picker's reason).

Matched (matchDay, src/routeMatch.js in its worker): the pinned feed's day keeps the file's routes, from its GTFS zip and
from the host's pack of it, and with two shapes' IDs swapped in it (trips and points); the two routes left out of the file
are matched, each as the file has it, and their trips drive them. Trips the feed gives no shape, and a shape drawn a
kilometre off its stops, run by their stops' order (routeMatch.js stopsRoute), as the file has their routes.

    python -P -E tools/test_day_routes.py   (serves the checkout on a free port; the pinned feed's part needs data/
    with city.routes.json (of #1017's graph_routes.py: its `frame`), city.speeds.json, city.depots.json and
    tram.gtfs.zip; the pack's raw/PID_GTFS.zip)
"""
import csv
import datetime as dt
import functools
import http.server
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import zipfile

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402
import vehicle_runs  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["city.routes.json", "city.speeds.json", "city.depots.json", "tram.gtfs.zip"]
PINNED_FEED = os.path.join(ROOT, "raw", "PID_GTFS.zip")
NEAR = 0.111  # m: a route matched from lat/lon lies this near the file's (tools/test_route_match.py ROUND)

# A's trips call at its route's stops, B's somewhere else; C has no route in the file; D calls at the stops of the file's
# route Z, E too, of another line
SYNTHETIC = """async () => {
  const { dayRoutes } = await import('/src/dayRoutes.js');
  const { runRoute } = await import('/src/cityRun.js');
  const route = (shape, stops) => ({ route: '1', route_id: 'L1', direction: 0, shape, trips: 1, status: 'covered', length: 100,
    edges: [[0, 1, 0, 100]], off: [], stops: stops.map((id, k) => [id, k * 50, 1]) });
  const routes = [route('A', ['s1', 's2', 's3']), route('B', ['s1', 's2', 's3']), route('Z', ['s9'])];
  const stopIds = ['s1', 's2', 's3', 's4', 's9'];
  const trip = (id, shape, line = '1') => [id, line, 'one', 3600, 'three', 3720, 'three', shape];
  const day = { date: '2026-12-19', runs: [], trips: [trip('a1', 'A'), trip('a2', 'A'), trip('b1', 'B'), trip('c1', 'C'), trip('d1', 'D'), trip('e1', 'E', '2')],
    stopIds, callStops: [[0, 1, 2], [0, 1, 2], [0, 1, 3], [0, 3], [4], [4]].map((x) => Int32Array.from(x)),
    calls: [[0, 3600, 1, 3660, 2, 3720], [0, 3600, 1, 3660, 2, 3720], [0, 3600, 1, 3660, 2, 3720], [0, 3600, 1, 3720], [0, 3600], [0, 3600]].map((x) => Int32Array.from(x)) };
  const own = dayRoutes(day, routes);
  const a = runRoute(day, own.byShape, null, 'a1'), b = runRoute(day, own.byShape, null, 'b1'), c = runRoute(day, own.byShape, null, 'c1'),
    d = own.byShape.get('D'), e = runRoute(day, own.byShape, null, 'e1');
  return { report: own.report, same: own.byShape.get('A') === routes[0], z: own.byShape.get('Z') === routes[2],
    b: own.byShape.get('B').status, n: own.routes.length, a: a.error ?? a.rec.stops.length, bErr: b.error ?? null, cErr: c.error ?? null,
    d: [d.shape, d.trips, d.status, d.stops[0][0]], eErr: e.error ?? null };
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
  // (line 10's busiest shape's trips under line 9's busiest ID: line 10's route, found by its stops; with that route not
  // in the file, the ID's route stops elsewhere)
  const busiest = (line) => routes.routes.filter((r) => r.route === line).sort((x, y) => y.trips - x.trips)[0].shape;
  const ten = busiest('10'), nine = busiest('9');
  const swapped = { ...day, trips: day.trips.map((t) => (t[7] === ten ? [...t.slice(0, 7), nine] : t[7] === nine ? [...t.slice(0, 7), 'gone'] : t)) };
  const sw = dayRoutes(swapped, routes.routes), cut = dayRoutes(swapped, routes.routes.filter((r) => r.shape !== ten)), tid = day.trips.find((t) => t[7] === ten)[0];
  const g = new TrackGraph(graph), ways = forward(Ways, g, speeds.dir);
  const before = runRoute(day, own.byShape, ways, tid), after = runRoute(swapped, sw.byShape, ways, tid),
    lost = runRoute(swapped, cut.byShape, ways, tid);
  return { date: day.date, used: used.size, report: own.report, file: routes.routes.length, sw: sw.report, nine, ten,
    cut: cut.report, status: cut.byShape.get(nine).status, before: before.error ?? [before.trips.length, before.rec.length],
    after: after.error ?? [after.trips.length, after.rec.length], lost: lost.error ?? null };
}"""


# a day matched over the graph in the page (`url`: a GTFS zip, or [network, timetable] of a pack): its report and, for
# each of `shapes`, its route and a trip on it driven; `without`: the file's routes of these shapes left out
MATCHED = """async ([url, date, shapes, without = []]) => {
  const { matchDay } = await import('/src/dayRoutes.js');
  const { runRoute } = await import('/src/cityRun.js');
  const { readRuns } = await import('/src/runCards.js');
  const { TrackGraph } = await import('/src/trackGraph.js');
  const j = async (u) => (await fetch(u)).json();
  const get = async (u) => (await fetch(u)).arrayBuffer();
  const [file, speeds, depots, truth, graph] = await Promise.all([...['routes', 'speeds', 'depots'].map((n) => j(`/data/city.${n}.json`)),
    j('/data/truth.json'), j('/data/city.graph.json')]);
  const buffer = Array.isArray(url) ? { network: await get(url[0]), timetable: await get(url[1]) } : await get(url);
  const day = await readRuns(buffer, { ...truth.vehicleRuns, track: depots.stops }, date, { calls: true, ids: true, shapes: true });
  file.routes = file.routes.filter((r) => !without.includes(r.shape));
  const g = new TrackGraph(graph);
  if (without.length) g.build += ' without'; // (a matcher of its own: the page keeps one per graph)
  const own = await matchDay(day, file, g, speeds.dir);
  const used = new Set(day.trips.map((t) => t[7]).filter(Boolean));
  const out = { date: day.date, used: used.size, shapes: day.shapes.length, matched: own.matched, report: own.report, routes: {} };
  for (const s of shapes) {
    const r = own.byShape.get(s), t = day.trips.find((x) => x[7] === s), x = t ? runRoute(day, own.byShape, null, t[0], 1) : null;
    out.routes[s] = { status: r?.status, edges: r?.edges, stops: r?.stops.map((q) => q[0]), drive: x ? (x.error ?? x.rec.edges.length) : null,
      byStops: x?.trips?.[0].byStops ?? null };
  }
  return out;
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    feeds = None  # (the test's own feeds, served at /_feed/<name>)

    def log_message(self, *args):
        pass

    def translate_path(self, path):
        if path.startswith("/_feed/"):
            return os.path.join(self.feeds, path[len("/_feed/"):].split("?")[0])
        return super().translate_path(path)


class DayRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        Quiet.feeds = cls.tmp.name
        cls.server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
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
        cls.tmp.cleanup()

    def need(self, raw=False):
        missing = [n for n in NEEDS if not os.path.exists(os.path.join(ROOT, "data", n))]
        if missing:
            self.skipTest(f"no data/{', data/'.join(missing)}")
        if raw and not os.path.exists(PINNED_FEED):
            self.skipTest("no raw/PID_GTFS.zip (python -I tools/snapshot.py fetch)")
        with open(os.path.join(ROOT, "data", "city.routes.json"), encoding="utf-8") as fh:
            file = json.load(fh)
        if "frame" not in file:
            self.skipTest("data/city.routes.json has no `frame`: tools/graph_routes.py of #1017 first")
        return file

    def assertRouteNear(self, got, want, what):
        self.assertEqual(got["status"], "covered", what)
        self.assertEqual([p[:2] for p in got["edges"]], [p[:2] for p in want["edges"]], what)
        for p, q in zip(got["edges"], want["edges"]):
            self.assertLessEqual(max(abs(p[2] - q[2]), abs(p[3] - q[3])), NEAR, f"{what}: {p} / {q}")
        self.assertEqual(got["stops"], [q[0] for q in want["stops"]], what)

    def test_a_shape_whose_trips_stop_elsewhere_gets_a_stand_in(self):
        r = self.page.evaluate(SYNTHETIC)
        self.assertEqual(r["report"], {"same": 1, "renamed": 1, "other": 1, "none": 2,
                                       "trips": {"same": 2, "renamed": 1, "other": 1, "none": 2}})
        self.assertTrue(r["same"], "A's trips call at its route's stops: the file's route")
        self.assertTrue(r["z"], "a route the day does not use stays as it is")
        self.assertEqual(r["n"], 4)
        self.assertIn("another way", r["b"])
        self.assertIn("from the 3. on (s4 where the file has s3)", r["b"])
        self.assertEqual(r["a"], 3, "A's trip drives its route with its three stops")
        self.assertIn(r["b"], r["bErr"], "B's trip is not driven, its reason the stand-in's")
        self.assertIn("is no route over the graph", r["cErr"])
        self.assertEqual(r["d"], ["D", 1, "covered", "s9"], "D calls at Z's stops: Z's route under D's ID")
        self.assertIn("is no route over the graph", r["eErr"], "another line's route is not taken")

    def test_the_pinned_feeds_day_and_a_shape_id_given_to_another_way(self):
        missing = [n for n in NEEDS if not os.path.exists(os.path.join(ROOT, "data", n))]
        if missing:
            self.skipTest(f"no data/{', data/'.join(missing)}")
        r = self.page.evaluate(PINNED)
        print(f"  {r['date']}: {r['used']} shapes in use, {r['report']}")
        self.assertEqual(r["report"]["other"], 0, "the pinned feed's shapes all call at their routes' stops")
        self.assertEqual(r["report"]["none"], 0)
        self.assertEqual(r["report"]["same"], r["used"])
        self.assertEqual((r["sw"]["renamed"], r["sw"]["other"], r["sw"]["none"]), (2, 0, 0), f"line 10's {r['ten']} under line 9's {r['nine']}")
        self.assertIsInstance(r["before"], list, r["before"])
        self.assertEqual(r["after"], r["before"], "the vehicle's trips drive the same way under the other ID")
        self.assertEqual((r["cut"]["renamed"], r["cut"]["other"]), (1, 1), "without line 10's route in the file")
        self.assertIn("another way", r["status"])
        self.assertIn(r["status"], r["lost"])

    def test_the_pinned_feeds_day_matched_keeps_the_files_routes(self):
        self.need()
        r = self.page.evaluate(MATCHED, ["/data/tram.gtfs.zip", None, []])
        print(f"  {r['date']}: {r['used']} shapes in use, {r['report']}")
        self.assertTrue(r["matched"])
        self.assertEqual(r["shapes"], r["used"])
        self.assertEqual((r["report"]["kept"], r["report"]["matched"]), (r["used"], 0), "every shape runs its file route's way")

    def feed(self, name, change):
        """the game's timetable with the rows of trips.txt and shapes.txt changed: change(file, header, row)"""
        src = os.path.join(ROOT, "data", "tram.gtfs.zip")
        with zipfile.ZipFile(src) as z, zipfile.ZipFile(os.path.join(self.tmp.name, name), "w", zipfile.ZIP_DEFLATED) as out:
            for info in z.infolist():
                data = z.read(info.filename)
                if info.filename in ("trips.txt", "shapes.txt"):
                    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
                    for row in rows[1:]:
                        change(info.filename, rows[0], row)
                    buf = io.StringIO()
                    csv.writer(buf, lineterminator="\n").writerows(rows)
                    data = buf.getvalue().encode("utf-8")
                out.writestr(info.filename, data)

    @staticmethod
    def busiest(file, line):
        return sorted((r for r in file["routes"] if r["route"] == line), key=lambda r: -r["trips"])[0]["shape"]

    def test_two_shapes_ids_swapped_each_get_the_route_of_the_shape_it_is(self):
        file = self.need()
        ten, nine = self.busiest(file, "10"), self.busiest(file, "9")

        def swap(_, head, row):
            k = head.index("shape_id")
            row[k] = {ten: nine, nine: ten}.get(row[k], row[k])
        self.feed("swapped.zip", swap)
        r = self.page.evaluate(MATCHED, ["/_feed/swapped.zip", None, [ten, nine]])
        print(f"  {r['date']} with {ten} and {nine} swapped: {r['report']}")
        self.assertEqual((r["report"]["renamed"], r["report"]["other"]), (2, 0), "the two shapes' routes are found by their stops")
        self.assertEqual((r["report"]["kept"], r["report"]["matched"]), (r["used"], 0))
        cut = self.page.evaluate(MATCHED, ["/_feed/swapped.zip", None, [ten, nine], [ten, nine]])
        print(f"  and with neither route in the file: {cut['report']}")
        self.assertEqual((cut["report"]["kept"], cut["report"]["matched"], cut["report"]["covered"]), (cut["used"] - 2, 2, 2))
        routes = {x["shape"]: x for x in file["routes"]}
        for got in (r, cut):
            self.assertRouteNear(got["routes"][nine], routes[ten], f"{nine}, line 10's way")
            self.assertRouteNear(got["routes"][ten], routes[nine], f"{ten}, line 9's way")
            for s in (ten, nine):
                self.assertIsInstance(got["routes"][s]["drive"], int, got["routes"][s]["drive"])

    def test_a_shape_not_drawn_or_drawn_away_from_its_stops_runs_by_their_order(self):
        file = self.need()
        ten, nine = self.busiest(file, "10"), self.busiest(file, "9")

        def spoil(name, head, row):
            k = head.index("shape_id")
            if name == "trips.txt" and row[k] == ten:
                row[k] = ""
            elif name == "shapes.txt" and row[k] == nine:
                row[head.index("shape_pt_lat")] = f"{float(row[head.index('shape_pt_lat')]) + 0.01:.6f}"
        self.feed("undrawn.zip", spoil)
        r = self.page.evaluate(MATCHED, ["/_feed/undrawn.zip", None, ["10 by stops 1", nine], [ten, nine]])
        print(f"  {r['date']}, {ten} not drawn and {nine} drawn 1.1 km off, neither route in the file: {r['report']}")
        self.assertEqual((r["report"]["matched"], r["report"]["covered"], r["report"]["byStops"]), (2, 2, 2))
        routes = {x["shape"]: x for x in file["routes"]}
        self.assertRouteNear(r["routes"]["10 by stops 1"], routes[ten], f"{ten} by its stops")
        self.assertRouteNear(r["routes"][nine], routes[nine], f"{nine} by its stops")
        for s in ("10 by stops 1", nine):
            self.assertIsInstance(r["routes"][s]["drive"], int, r["routes"][s]["drive"])
        self.assertIn("draws no way", r["routes"]["10 by stops 1"]["byStops"], "the ride says why its route is its stops'")
        self.assertTrue(r["routes"][nine]["byStops"])
        r = self.page.evaluate(MATCHED, ["/_feed/undrawn.zip", None, ["10 by stops 1", nine]])
        self.assertEqual((r["report"]["kept"], r["report"]["matched"]), (r["used"], 0), "the file's routes of their lines with their stops")
        self.assertIsNone(r["routes"][nine]["byStops"])

    def test_the_pinned_feeds_pack_keeps_the_files_routes(self):
        self.need(raw=True)
        import timetable_pack as P
        day = vehicle_runs.first_day(PINNED_FEED)
        net, tm = P.read_feed(PINNED_FEED, day, 1)
        P.tram_runs(PINNED_FEED, tm)
        names = P.pack(net, tm, self.tmp.name, "x")
        r = self.page.evaluate(MATCHED, [[f"/_feed/{names[0]}", f"/_feed/{names[1]}"], day.isoformat(), []])
        print(f"  {r['date']} from the pack: {r['used']} shapes in use, {r['report']}")
        self.assertEqual(r["shapes"], r["used"])
        self.assertEqual((r["report"]["kept"], r["report"]["matched"]), (r["used"], 0), "every shape runs its file route's way")


if __name__ == "__main__":
    unittest.main(verbosity=2)
