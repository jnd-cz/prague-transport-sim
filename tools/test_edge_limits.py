# SPDX-License-Identifier: AGPL-3.0-or-later
"""The speed limits per edge and direction (tools/edge_limits.py, #1056):

    python -P -E tools/test_edge_limits.py              # the rules on made-up track; the five lines on the page
    python -P -E tools/test_edge_limits.py Rules        # the rules alone (no data, no page)
    python -P -E tools/test_edge_limits.py Lines 17     # one line

**The lines** (skipped without data/city.limits.json): each line's own direction, on its route over the graph as the
page takes it (src/routeFile.js lineRoutes), the city's limits read along it against the page's rule on the line
file (src/route.js speedLimits with the stretches of src/speedRules.js, as src/game.js made them until #1056: kept
here as `OLD`), a metre each:
- `base` (the curves and the posted speeds) and `fine` (the trackwork) apart, each within 0.1 km/h;
- `base` again against the page's rule fed the city's radius and cant read along the route (tools/edge_lists.py): what
  differs there is the rule's move from the route's metres to the edges'; what differs only against the line file is
  the line's own drawing (its curvature and cant: tools/bench/edge_lists.py);
- each metre that differs is put down to its cause: the line's radius or cant not the city's within the metre's
  reach (`input`), a posted speed changing within 5 m (the page read them every 5 m: `posted`), a stretch's end
  within 1.5 m (the route's metres against the edge's: `end`), else `other`: none in `fine`, at most OTHER metres a
  line in `base`.
"""
import faulthandler
import functools
import http.server
import json
import math
import os
import sys
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))  # (python -P leaves tools/ out)
import edge_limits as EL  # noqa: E402

LINES = ("9", "17", "22", "23", "37")
LIMITS = os.path.join(ROOT, "data", "city.limits.json")
# metres a line whose curve limit differs with no cause named: a radius dipping under a whole km/h between two of the
# page's whole metres, which the build reads every GRID m (7 of the five lines' 85,000 on 2026-12-07: 23 km/h for 24 at
# line 23 s 3301-3304, R 44.4 m between metres of 44.5)
OTHER = 5
FACTS = {"facing": 15, "trailingDiverging": 15, "trailingStraight": 30, "crossing": 15, "general": 50,
         "smallRadius": 15, "past": 0, "curveAccel": 1.0}


class Rules(unittest.TestCase):
    def test_a_metres_speed_is_its_radius_with_the_cants_credit_under_the_posted_or_general_speed(self):
        f = FACTS
        self.assertEqual(EL.design_speed(0, 1e6, 0, f, 1.0), 50)
        self.assertEqual(EL.design_speed(60, 1e6, 0, f, 1.0), 60)            # (the car's top speed is the page's)
        self.assertEqual(EL.design_speed(0, 20, 0.1, f, 1.0), 15)            # (under SMALL_RADIUS: its sign's speed)
        self.assertEqual(EL.design_speed(0, 100, 0, f, 1.0), 36)             # floor(sqrt(1.0 * 100) * 3.6)
        self.assertEqual(EL.design_speed(0, 100, 0.06, f, 1.0), 42)          # (+ 0.06 * 9.81 / 1.5)
        self.assertEqual(EL.design_speed(0, 100, 0, f, 0.8), 32)             # (the autopilot's milder curves)
        self.assertEqual(EL.design_speed(30, 100, 0, f, 1.0), 30)
        # (the cases src/route.js _designSpeed was held to, #451: R 54, 30, 25, 24 m, posted 20, 50 mm cant, open, posted 60)
        self.assertEqual([EL.design_speed(0, 54, 0, f, 1.0), EL.design_speed(0, 30, 0, f, 1.0), EL.design_speed(0, 25, 0, f, 1.0),
                          EL.design_speed(0, 24, 0, f, 1.0), EL.design_speed(20, 54, 0, f, 1.0), EL.design_speed(0, 54, 0.05, f, 1.0),
                          EL.design_speed(0, 1000, 0, f, 1.0), EL.design_speed(60, 1000, 0, f, 1.0)], [26, 19, 18, 15, 20, 30, 50, 60])

    def test_restriction_past_carries_a_metres_speed_on_after_it(self):
        G = graph([[(0, 0), (40, 0)]])
        curv = [[0] * 10 + [int(1e9 / 100)] * 5 + [0] * 26]
        f = dict(FACTS, past=2)
        fwd, back = EL.base_limits(G, curv, 1e9, [{"step": 2, "unit": 1e-5, "c": []}], [[[0, 40, 0]]], f, 1.0)[0]
        self.assertIn([4.95, 16.05, 36], fwd)
        self.assertIn([7.95, 19.05, 36], back)

    def test_a_metres_speed_holds_from_curve_ahead_before_it_the_way_a_tram_runs(self):
        G = graph([[(0, 0), (40, 0)]])
        curv = [[0] * 10 + [int(1e9 / 100)] * 5 + [0] * 26]      # metres 10-14 at R 100 m
        cant = [{"step": 2, "unit": 1e-5, "c": []}]
        base = EL.base_limits(G, curv, 1e9, cant, [[[0, 40, 0]]], FACTS, 1.0)
        fwd, back = base[0]
        self.assertIn([4.95, 14.05, 36], fwd)       # (metres 10-14, read every GRID m; the radius runs in between)
        self.assertIn([9.95, 19.05, 36], back)
        self.assertEqual((fwd[0][0], fwd[-1][1], back[0][0], back[-1][1]), (-5.0, 40.0, 0.0, 45.0))
        lim = {"base": base, "fine": [[[], []]], "loops": []}
        b, _ = EL.along(lim, [[0, 1, 0.0, 40.0, 0.0, 40.0]], 40.0)
        self.assertEqual([m for m in range(41) if b[m] == 36], list(range(5, 15)))     # metres 10-14 and 5 before
        b, _ = EL.along(lim, [[0, -1, 40.0, 0.0, 0.0, 40.0]], 40.0)
        self.assertEqual([m for m in range(41) if b[m] == 36], list(range(21, 31)))    # (edge metres 14-10 at s 26-30)

    def test_a_stretch_past_an_edges_end_runs_on_along_the_routes_next_piece(self):
        G = graph([[(0, 0), (20, 0)], [(20, 0), (40, 0)]])
        curv = [[0] * 21, [int(1e9 / 100)] * 21]
        cant = [{"step": 2, "unit": 1e-5, "c": []}] * 2
        base = EL.base_limits(G, curv, 1e9, cant, [[[0, 20, 0]], [[0, 20, 0]]], FACTS, 1.0)
        lim = {"base": base, "fine": [[[], []], [[], []]], "loops": []}
        b, _ = EL.along(lim, [[0, 1, 0.0, 20.0, 0.0, 20.0], [1, 1, 0.0, 20.0, 20.0, 40.0]], 40.0)
        self.assertEqual([m for m in range(41) if b[m] == 36], list(range(15, 41)))

    def test_a_facing_switch_from_tip_before_the_fork_to_its_frog_on_the_leg_taken(self):
        # a trunk 0 from (-30, 0) to the fork at (0, 0); leg 1 straight on, leg 2 turning off to the left
        G = graph([[(-30, 0), (0, 0)], [(0, 0), (40, 0)], [(0, 0)] + [(t, 0.012 * t * t) for t in range(2, 41, 2)]],
                  passes=[[0, 1, 1, 0], [0, 1, 2, 0]])
        fine, count = EL.trackwork(G, FACTS)
        self.assertEqual(count["facing"], 2)
        (f1,), (f2,) = [x for x in fine[1][0] if x[2] == 15], [x for x in fine[2][0] if x[2] == 15]
        self.assertEqual(f1[0], -4.0)                       # (TIP before the fork, on the trunk)
        self.assertTrue(5 <= f1[1] <= 25, f1)                # (its frog, where the other leg is a gauge off)
        self.assertTrue(5 <= f2[1] <= 25, f2)
        # trailing: from the frog on the leg come by to TIP past the fork, the straight leg at its own speed
        tr1 = [x for x in fine[1][1] if x[2] == 30]
        tr2 = [x for x in fine[2][1] if x[2] == 15 and x[0] < 0]
        self.assertEqual(tr1, [[-4.0, f1[1], 30]])
        self.assertEqual(len(tr2), 1)


def graph(lines, passes=()):
    """An EL.Graph of made-up edges (each a list of (x, y) points), nodes by their points."""
    nodes, a, b = {}, [], []
    for pts in lines:
        for p, lst in ((pts[0], a), (pts[-1], b)):
            lst.append(nodes.setdefault(p, len(nodes)))
    g = {"build": "t", "nodes": {"xy": [], "kind": ["fork"] * len(nodes)},
         "edges": {"a": a, "b": b, "xy": [], "length": []}, "passes": [v for p in passes for v in p]}
    for pts in lines:
        flat, px, py = [round(pts[0][0] * 1000), round(pts[0][1] * 1000)], pts[0][0], pts[0][1]
        for x, y in pts[1:]:
            flat += [round((x - px) * 1000), round((y - py) * 1000)]
            px, py = x, y
        g["edges"]["xy"].append(flat)
    return EL.Graph(g)


RUN = """async ([line, cityCurv, cityCant]) => {
// The page's rule as it was until #1056 (src/route.js speedLimits and _designSpeed on main 467a9777), the reference
// the build is held to: the curve and posted speed a metre, CURVE_AHEAD before and `past` after, and the stretches.
const OLD = {
  designSpeed(r, s, rad, cant, accel) {
    const { osm } = r._speedInfo(s), floor = r.curveFloor ?? 10;
    const v = rad < 25 ? floor : Math.max(floor, Math.floor(Math.sqrt(((accel ?? 0.8) + cant * 9.81 / 1.5) * rad) * 3.6));
    return Math.min(osm ? Math.min(osm, r.speedTop ?? osm) : 50, v);
  },
  limits(r, extra = [], past = 0, accel = r.curveAccel) {
    const metres = Math.ceil(r.length) + 1, curve = new Float32Array(metres), base = new Float32Array(metres);
    for (let m = 0; m < metres; m++) curve[m] = OLD.designSpeed(r, m, r._radius(m), r.cantAt(m), accel);
    for (let m = 0; m < metres; m++) {
      let v = 99;
      for (let j = Math.max(0, m - past); j <= Math.min(metres - 1, m + 5); j++) v = Math.min(v, curve[j]);
      base[m] = v;
    }
    const fine = new Float32Array(metres).fill(99);
    for (const e of extra) for (let m = Math.max(0, Math.floor(e.from)); m <= Math.min(metres - 1, Math.floor(e.to)); m++) fine[m] = Math.min(fine[m], e.v);
    const metre = (s) => Math.max(0, Math.min(metres - 1, Math.floor(s)));
    return { restriction: (s) => fine[metre(s)], at: (s) => { const m = metre(s); return Math.min(base[m], fine[m]); } };
  },
};
  const { TrackGraph } = await import('/src/trackGraph.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const { RouteFile, lineRoutes } = await import('/src/routeFile.js');
  const { Route } = await import('/src/route.js');
  const SR = await import('/src/speedRules.js');
  const { T3 } = await import('/src/tram.js');
  const graph = window.__graph ||= new TrackGraph(await (await fetch('/data/city.graph.json')).json());
  const rf = window.__rf ||= new RouteFile(await (await fetch('/data/city.routes.json')).json(), graph);
  const truth = window.__truth ||= await (await fetch('/data/truth.json')).json();
  const facts = SR.speedFacts(truth);
  const data = await (await fetch(`/data/line${line}.json`)).json();
  const pieces = lineRoutes(rf, data).path.pieces;
  // (src/game.js: the route, its switches and trackwork on the graph, the posted speeds without OSM's own pieces)
  const mk = (curv, unit, cant) => {
    const r = new Route(data.path, data.pathExt);
    r.useBuilt(curv, unit, cant);
    Object.assign(r, { speedTop: T3.vMax * 3.6, curveFloor: facts.smallRadius, curveAccel: facts.curveAccel });
    return r;
  };
  const route = mk(data.curvature.path, data.curvature.unit, data.cant);
  const gr = new GraphRoute(graph, pieces), at = (s) => route.at(s);
  const switches = gr.facing(at), trackwork = { ...gr.trackwork(at), loops: data.trackwork?.loops || [] };
  const info = data.speed ? { ...data.speed, osm: SR.withoutOwnPieces(data.speed.osm, data.speed.step, switches, trackwork, facts) } : null;
  route.speedInfo = info;
  const extra = [...SR.trackworkStretches(switches, trackwork, facts), ...SR.placeStretches(facts.places, data.stops, data.speed?.osm, data.speed?.step ?? 5)];
  const full = OLD.limits(route, extra, facts.past), base = OLD.limits(route, [], facts.past), gentleOld = OLD.limits(route, [], facts.past, 0.8);
  const city = mk(cityCurv, 1e-9, cityCant);
  city.speedInfo = info;
  const cbase = OLD.limits(city, [], facts.past);
  const { limitsAlong } = await import('/src/edgeLimits.js');
  const LIM = window.__limits ||= await (await fetch('/data/city.limits.json')).json();
  const js = limitsAlong(LIM, pieces, route.length, { top: T3.vMax * 3.6 }), jsGentle = limitsAlong(LIM, pieces, route.length, { top: T3.vMax * 3.6, gentle: true });
  const n = Math.ceil(route.length) + 1, get = (f) => Array.from({ length: n }, (_, m) => f(m));
  return { length: route.length, pieces: pieces.map((p) => [p[0], p[1], p[2], p[3], p[4], p[5]]),
    at: get((m) => full.at(m)), base: get((m) => base.at(m)), fine: get((m) => full.restriction(m)), cityBase: get((m) => cbase.at(m)),
    radius: get((m) => route._radius(m)), cityRadius: get((m) => city._radius(m)), cant: get((m) => route.cantAt(m)), cityCant: get((m) => city.cantAt(m)),
    posted: data.speed?.osm || [], step: data.speed?.step ?? 5,
    gentle: get((m) => gentleOld.at(m)), js: get((m) => js.at(m)), jsFine: get((m) => js.restriction(m)), jsGentle: get((m) => jsGentle.at(m)),
    ends: extra.flatMap((e) => [e.from, e.to]) };
}"""


def read(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def city_inputs(pieces, length):
    """The city's curvature (K / r a metre, K 1e9) and cant (every 2 m, as the line's `cant`) read along the route."""
    import edge_lists
    n = int(math.ceil(length)) + 1
    curv = edge_lists.curvature(pieces, read("city.curvature.json")["curvature"], n)
    cn = read("city.cant.json")
    a = edge_lists.Along(pieces)
    c = []
    for i in range(int(math.ceil(length / 2)) + 1):
        hit = a.at(min(i * 2.0, pieces[-1][5]))
        vals = cn["cant"][hit[0]] if hit else None
        if not vals:
            c.append(0)
            continue
        f = max(0.0, min(len(vals) - 1.001, hit[1] / cn["step"]))
        j, u = int(f), f - int(f)
        c.append(round(vals[j] * (1 - u) + vals[min(j + 1, len(vals) - 1)] * u))
    return curv, {"step": 2, "unit": cn["unit"], "c": c}


def causes(want, got, g, kind):
    """{cause: metres} of the metres where got differs from want by over 0.1 km/h: for `base`, `input` where the page's
    rule on the city's radius and cant gives what the build gives, `posted` near a posted speed's change, `metre` where
    it gives the build's within the metre's reach a metre over (the route's whole metres against the edge's, read every
    GRID m: a radius between two of the page's metres); for `fine`, `end` within 1.5 m of a
    stretch's end; else `other`."""
    out = {}
    post, city = g["posted"], g["cityBase"]
    changes = [i * g["step"] for i in range(1, len(post)) if post[i] != post[i - 1]]
    for m, (w, x) in enumerate(zip(want, got)):
        if abs(w - x) <= 0.1:
            continue
        if kind == "base" and abs(city[m] - x) <= 0.1 and abs(city[m] - w) > 0.1:
            c = "input"
        elif kind == "base" and any(abs(m - s) <= 7.5 for s in changes):
            c = "posted"
        elif kind == "base" and any(abs(g["radius"][j] - g["cityRadius"][j]) > 1e-3 * g["radius"][j]
                                    or abs(g["cant"][j] - g["cityCant"][j]) > 2e-4 for j in range(max(0, m - 1), min(len(city), m + EL.CURVE_AHEAD + 2))):
            c = "input"     # (and the metre: the page's rule on the city's input gives neither)
        elif kind == "base" and any(abs(city[j] - x) <= 0.1 for j in range(max(0, m - 1), min(len(city), m + EL.CURVE_AHEAD + 2))):
            c = "metre"
        elif kind == "fine" and any(abs(m - s) <= 1.5 for s in g["ends"]):
            c = "end"
        else:
            c = "other"
        out.setdefault(c, []).append(m)
    return out


@unittest.skipUnless(os.path.exists(LIMITS), "needs data/city.limits.json (python -P -E tools/edge_limits.py)")
class Lines(unittest.TestCase):
    def test_the_citys_limits_along_each_lines_route_are_the_pages(self):
        from playwright.sync_api import sync_playwright
        import gpu  # (Chromium on the GPU where it has one, #463)
        lines = [a for a in sys.argv[1:] if a in LINES] or list(LINES)
        lim = read("city.limits.json")
        faulthandler.dump_traceback_later(900, exit=True)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        rows, other = [], []
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/README.md")
                for line in lines:
                    d = read(f"line{line}.json")
                    first = page.evaluate(RUN, [line, [0], {"step": 2, "unit": 1e-5, "c": [0]}])
                    curv, cant = city_inputs(first["pieces"], first["length"])
                    g = page.evaluate(RUN, [line, curv, cant])
                    base, fine = EL.along(lim, g["pieces"], g["length"])
                    top = 65   # (the T3's top speed, src/tram.js vMax)
                    base = [min(v, top) for v in base]
                    n = len(g["at"])
                    full = [min(a, b) for a, b in zip(base, fine)][:n]
                    row = {"line": line, "m": n, "gentle": sum(1 for a, b in zip(g["gentle"], g["jsGentle"]) if abs(a - b) <= 0.1)}
                    # (the page's reader is the tool's, to the metre)
                    gb, _ = EL.along(lim, g["pieces"], g["length"], key="gentle")
                    for k, want in (("js", full), ("jsFine", fine[:n]), ("jsGentle", [min(v, top) for v in gb][:n])):
                        bad = [m for m in range(n) if abs(g[k][m] - want[m]) > 1e-6]
                        if bad:
                            other.append(f"line {line}: src/edgeLimits.js {k} differs from tools/edge_limits.py along at {len(bad)} m, from s {bad[:8]}")
                    for k, want, got in (("at", g["at"], full), ("base", g["base"], base[:n]), ("city", g["cityBase"], base[:n]),
                                         ("fine", [min(v, 99) for v in g["fine"]], fine[:n])):
                        c = causes(want, got, g, "fine" if k == "fine" else "city" if k == "city" else "base")
                        row[k] = c
                        if (k == "fine" and c.get("other")) or (k == "base" and len(c.get("other", ())) > OTHER):
                            other.append(f"line {line} {k}: {len(c['other'])} m, from s {c['other'][:12]}")
                    rows.append(row)
                    del d
                browser.close()
        finally:
            server.shutdown()
            faulthandler.cancel_dump_traceback_later()
        print("\n| line | m | limit within 0.1 km/h | base: the page / on the city's radius and cant | fine | base's other metres: input, posted, metre, other | fine's: end, other | gentle (the autopilot's) |")
        print("|---|---|---|---|---|---|---|---|")
        for r in rows:
            def same(c, r=r):
                return r["m"] - sum(len(v) for v in c.values())
            print(f"| {r['line']} | {r['m']} | {same(r['at'])} | {same(r['base'])} / {same(r['city'])} | {same(r['fine'])} | "
                  f"{len(r['base'].get('input', []))}, {len(r['base'].get('posted', []))}, {len(r['base'].get('metre', []))}, {len(r['base'].get('other', []))} | "
                  f"{len(r['fine'].get('end', []))}, {len(r['fine'].get('other', []))} | {r['gentle']} |")
        self.assertEqual(errors, [])
        self.assertEqual(other, [], "\n".join(other))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]] + [a for a in sys.argv[1:] if a not in LINES])
