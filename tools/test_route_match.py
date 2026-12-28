# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's route matcher (#1017; src/routeMatch.js) against tools/graph_routes.py: every tram shape of the pinned feed
matched in a headless page gives data/city.routes.json's route, its edges, length, stops, status and the ends' turns.

- From the tool's own inputs: each shape's points and every stop in the city frame as tools/geo.py gives them, the
  stops' names, the shapes' lines, trips and pull-in shares: the matcher alone.
- From lat/lon: the same shapes and stops brought to the city frame by the file's `frame` (graph_routes.py frame_fit),
  as the page brings a timetable's.
- By the stops alone (stopsRoute): each shape's route made from its stops' order, as for a shape the timetable does not
  draw: each covered, how many on the file's edges (MIN_BY_STOPS), the rest listed with the metres they differ by, all at
  an end's loop or platform track (MAX_ASTRAY).

Each route that differs is listed with its first difference; the counts are the test's (MAX_DIFFERENT).

    python -P -E tools/test_route_match.py [--limit N]   (serves the checkout on a free port; needs raw/PID_GTFS.zip
    and raw/proj, data/city.graph.json, city.speeds.json and a city.routes.json of this build with its `frame`;
    --limit: the first N shapes, their turns not compared)
"""
import argparse
import functools
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = [os.path.join("raw", "PID_GTFS.zip"), os.path.join("data", "city.graph.json"), os.path.join("data", "city.speeds.json"),
         os.path.join("data", "city.routes.json")]
MAX_DIFFERENT = {"xy": 0, "latlon": 0}  # routes of 574 that may differ from the file's (2026-12-18)
ROUND = {"xy": 0.011,       # m: the file's metres are rounded to the centimetre, its stops' to the decimetre;
         "latlon": 0.111}   # from lat/lon (the frame 13 mm at most off) a stop's s may round to the next decimetre,
                            # and a route cut at it moves so (23 routes of 574 by 0.1 m, 2026-12-18)
MIN_BY_STOPS = 550  # of the 574 routes, those the stops' order alone gives on the file's edges (2026-12-19)
MAX_ASTRAY = 250    # m: the most another runs beside its file route (241 at Ústřední dílny's loop, 92 at Olšanské hřbitovy)
LIMIT = None

MATCH = """async ([latlon, limit]) => {
  const { MatchNet, matchContext, routeOf, routeEnds, frameXY } = await import('/src/routeMatch.js');
  const { TrackGraph } = await import('/src/trackGraph.js');
  const j = async (u) => (await fetch(u)).json();
  const [graph, speeds, file, P] = await Promise.all(['/data/city.graph.json', '/data/city.speeds.json', '/data/city.routes.json',
    '/payload.json'].map(j));
  const g = new TrackGraph(graph), net = new MatchNet(g, speeds.dir);
  const xy = (q) => (latlon ? frameXY(file.frame, q[0], q[1]) : [q[2], q[3]]);
  const stops = new Map(Object.entries(P.stops).map(([k, q]) => [k, xy(q)]));
  const ctx = matchContext(net, file, stops, new Map(Object.entries(P.names)));
  const shapes = limit ? P.shapes.slice(0, limit) : P.shapes, recs = [], ms = [];
  const t0 = performance.now();
  for (const sh of shapes) {
    const t = performance.now();
    recs.push(routeOf(ctx, { ...sh, xy: sh.pts.map(xy) }));
    ms.push(Math.round(performance.now() - t));
  }
  const t1 = performance.now(), moved = limit ? [] : routeEnds(ctx, recs).map((r) => r.shape);
  return { recs, ms, match: Math.round(t1 - t0), ends: Math.round(performance.now() - t1), moved };
}"""


BY_STOPS = """async ([limit]) => {
  const { MatchNet, matchContext, stopsRoute } = await import('/src/routeMatch.js');
  const { TrackGraph } = await import('/src/trackGraph.js');
  const j = async (u) => (await fetch(u)).json();
  const [graph, speeds, file, P] = await Promise.all(['/data/city.graph.json', '/data/city.speeds.json', '/data/city.routes.json',
    '/payload.json'].map(j));
  const ctx = matchContext(new MatchNet(new TrackGraph(graph), speeds.dir), file,
    new Map(Object.entries(P.stops).map(([k, q]) => [k, [q[2], q[3]]])), new Map(Object.entries(P.names)));
  const t0 = performance.now(), recs = (limit ? P.shapes.slice(0, limit) : P.shapes).map((sh) => stopsRoute(ctx, sh));
  return { recs, ms: Math.round(performance.now() - t0) };
}"""


def payload():
    """The tool's inputs: its shapes in its order, each point and stop as [lat, lon, x, y], the stops' names."""
    import graph_routes as G
    from geo import Frame
    F = Frame()
    shapes, pts, stops = G.gtfs()
    order = sorted(shapes, key=lambda s: (shapes[s]["route"].zfill(3), shapes[s]["direction"], -shapes[s]["trips"], s))
    out = []
    for sid in order:
        la, lo = [p[0] for p in pts[sid]], [p[1] for p in pts[sid]]
        xs, ys = F.xy(la, lo)
        sh = shapes[sid]
        out.append({"shape": sid, **{k: sh[k] for k in ("route", "route_id", "direction", "trips", "pullIn", "pullOut", "stops")},
                    "pts": [[a, b, float(x), float(y)] for a, b, x, y in zip(la, lo, xs, ys)]})
    ks = sorted(stops)
    xs, ys = F.xy([stops[k][0] for k in ks], [stops[k][1] for k in ks])
    return {"shapes": out, "stops": {k: [*stops[k], float(x), float(y)] for k, x, y in zip(ks, xs, ys)}, "names": G.stop_names()}


def first_difference(a, b, turns=True, near=0.011):
    """The first way route a (the page's) differs from b (the file's), or None."""
    if a["status"] != b["status"]:
        return f"status {a['status']!r}, the file's {b['status']!r}"
    if len(a["edges"]) != len(b["edges"]):
        k = next((k for k, (p, q) in enumerate(zip(a["edges"], b["edges"])) if p[:2] != q[:2]), min(len(a["edges"]), len(b["edges"])))
        return f"{len(a['edges'])} pieces, the file's {len(b['edges'])}: from piece {k} ({a['edges'][k:k + 2]} / {b['edges'][k:k + 2]})"
    for k, (p, q) in enumerate(zip(a["edges"], b["edges"])):
        if p[:2] != q[:2] or abs(p[2] - q[2]) > near or abs(p[3] - q[3]) > near:
            return f"piece {k}: {p}, the file's {q}"
    if abs(a["length"] - b["length"]) > max(0.11, near):
        return f"length {a['length']}, the file's {b['length']}"
    for k, (p, q) in enumerate(zip(a["stops"], b["stops"])):
        if p[0] != q[0] or (p[1] is None) != (q[1] is None) or (p[1] is not None and (abs(p[1] - q[1]) > 0.11 or abs(p[2] - q[2]) > 0.11)):
            return f"stop {k}: {p}, the file's {q}"
    if turns and (a.get("turn") != b.get("turn") or any(
            (x is None) != (y is None) or (x is not None and abs(x - y) > 0.11) for x, y in zip(a.get("turnM") or [], b.get("turnM") or []))):
        return f"turn {a.get('turn')} {a.get('turnM')}, the file's {b.get('turn')} {b.get('turnM')}"
    return None


class Payload(http.server.SimpleHTTPRequestHandler):
    path_to = None

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/payload.json":
            with open(self.path_to, "rb") as fh:
                data = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        super().do_GET()


class RouteMatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        missing = [n for n in NEEDS if not os.path.exists(os.path.join(ROOT, n))]
        if missing:
            raise unittest.SkipTest(f"no {', '.join(missing)}")
        with open(os.path.join(ROOT, "data", "city.routes.json"), encoding="utf-8") as fh:
            cls.file = json.load(fh)
        if "frame" not in cls.file:
            raise unittest.SkipTest("data/city.routes.json has no `frame`: tools/graph_routes.py of #1017 first")
        cls.tmp = tempfile.TemporaryDirectory()
        Payload.path_to = os.path.join(cls.tmp.name, "payload.json")
        t = time.time()
        with open(Payload.path_to, "w", encoding="utf-8") as fh:
            json.dump(payload(), fh, ensure_ascii=False)
        print(f"  the tool's inputs in {time.time() - t:.0f} s")
        cls.server = serve.Server(("127.0.0.1", 0), functools.partial(Payload, directory=ROOT))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = gpu.launch(cls.pw)[0]
        cls.page = cls.browser.new_page()
        cls.page.set_default_timeout(1800000)
        cls.page.goto(f"http://127.0.0.1:{cls.server.server_port}/README.md")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.tmp.cleanup()

    def compare(self, how):
        r = self.page.evaluate(MATCH, [how == "latlon", LIMIT])
        file = {x["shape"]: x for x in self.file["routes"]}
        diff = [(x["shape"], first_difference(x, file[x["shape"]], turns=not LIMIT, near=ROUND[how])) for x in r["recs"]]
        diff = [d for d in diff if d[1]]
        ms = sorted(r["ms"])
        print(f"  {how}: {len(r['recs'])} shapes matched in {r['match'] / 1000:.1f} s (median {ms[len(ms) // 2]} ms, most "
              f"{ms[-1]} ms), their ends in {r['ends'] / 1000:.1f} s; {len(r['moved'])} moved onto their loop's leg; "
              f"{len(diff)} differ from the file's")
        for s, why in diff[:40]:
            print(f"    {s}: {why}")
        self.assertLessEqual(len(diff), MAX_DIFFERENT[how], diff[:5])

    def test_by_the_stops_order_alone(self):
        r = self.page.evaluate(BY_STOPS, [LIMIT])
        file = {x["shape"]: x for x in self.file["routes"]}
        same, trips, rest, none = 0, 0, [], []
        for x in r["recs"]:
            f = file[x["shape"]]
            self.assertEqual(x["by"], "stops")
            # (the metres of either on an edge the other does not run)
            run = [{tuple(p[:2]): abs(p[3] - p[2]) for p in y["edges"]} for y in (f, x)]
            off = max(sum(m for k, m in a.items() if k not in b) for a, b in (run, run[::-1]))
            if x["status"] != "covered":
                none.append((x["shape"], x["status"]))
            elif [p[:2] for p in x["edges"]] == [p[:2] for p in f["edges"]]:
                same, trips = same + 1, trips + x["trips"]
            else:
                rest.append((off, x))
        print(f"  by their stops alone: {same} of {len(r['recs'])} shapes on the file's edges ({trips} of "
              f"{sum(x['trips'] for x in r['recs'])} trips), in {r['ms'] / 1000:.1f} s")
        for off, x in sorted(rest, key=lambda q: -q[0])[:40]:
            print(f"    {x['shape']} ({x['trips']} trips): {off:.0f} m another way")
        self.assertEqual(none, [], "every route is made from its stops' order")
        self.assertLessEqual(max([off for off, _ in rest], default=0), MAX_ASTRAY)
        if not LIMIT:
            self.assertGreaterEqual(same, MIN_BY_STOPS)

    def test_from_the_tools_inputs(self):
        self.compare("xy")

    def test_from_lat_lon_by_the_files_frame(self):
        self.compare("latlon")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    args, rest = ap.parse_known_args()
    LIMIT = args.limit
    unittest.main(argv=[sys.argv[0], *rest], verbosity=2)
