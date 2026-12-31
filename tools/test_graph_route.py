# SPDX-License-Identifier: AGPL-3.0-or-later
"""The routes over the city's track graph on the page (#32: src/trackGraph.js, src/graphRoute.js, src/trackPlace.js):

    python -P -E tools/test_graph_route.py           # the five lines
    python -P -E tools/test_graph_route.py 17        # one

On every line, the routes of the timetable's shapes (data/city.routes.json, src/routeFile.js) that the line file's drawn
route (data/lineN.json `route.path` and `.pathBack`) was made from, over data/city.graph.json:
- the shapes are found and their edges are the line file's, each piece at the drawn route's s; a route that leaves the
  drawn one says where;
- its pieces lead each into the next through one of the graph's passes;
- the facing switches, trailing switches and crossings the page reads from the graph's nodes and passes are the line
  file's (`switches`, `trackwork`, which the build found the same way, tools/di_network.py): each at the same `s` to
  0.1 m, the same leg and side, the other leg's point within 0.2 m and the frog within 0.5 m;
- a place driven along the route over its switches, each requested for the route's leg, stays on it with `s` within
  1 mm of the route's; one switch set against the route stops it at the switch and counts it.
And once, over every edge of the graph: `pointAlong` by the edge's running lengths (#1284) gives the point the walk
from the edge's end gave before, from either end, at each of its points, between them and past its ends, within 1 µm;
its `out` form writes into the array given; `GraphRoute.placeAt` into a given object is its plain form's.
"""
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
from game_lines import LINES  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RUN = """async (line) => {
  const { TrackGraph, checkGraph } = await import('/src/trackGraph.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const { TrackPlace } = await import('/src/trackPlace.js');
  const { Route } = await import('/src/route.js');
  const { RouteFile, lineRoutes } = await import('/src/routeFile.js');
  const graphFile = window.__graphFile ||= await (await fetch('/data/city.graph.json')).json();
  const graph = window.__graph ||= new TrackGraph(graphFile);
  // how far the graph draws a node from DI's (a switch's node moved back to where its branch leaves, #1220): a line
  // file's switch is at DI's node, the graph's as drawn, so the two may lie this far apart besides their rounding.
  // A line file's `alt` is read on the line build's own fit of the other leg (build_line: Drawn over its route's
  // edges and legs), the graph's on the city's fit, which slides a switch and refits its branch in steps of 0.5 m
  // (track_curve SLIDE_STEP): line 17's switch at s 19981.6, by Výstaviště's crossing, 0.54 m apart along the leg.
  const ALT_FIT = 0.5;
  const moved = (n) => { const N = graphFile.nodes; return N.di ? Math.hypot(N.xy[2 * n] - N.di[2 * n], N.xy[2 * n + 1] - N.di[2 * n + 1]) / 1000 : 0; };
  const rf = window.__routes ||= new RouteFile(await (await fetch('/data/city.routes.json')).json(), graph);
  const data = await (await fetch(`/data/line${line}.json`)).json();
  checkGraph(data, graph);
  const out = { line, fails: [] };
  const fail = (m) => out.fails.push(m);
  const route = new Route(data.path, data.pathExt);
  // the routes from the route file: the timetable's shapes the drawn route was made from, their edges the line file's
  // (the route file's metres to its rounding), each piece at the drawn route's s
  const lr = lineRoutes(rf, data);
  out.shapes = {};
  for (const k of ['path', 'pathBack']) {
    const r = lr[k], drawn = data.route[k];
    if (!r) continue;
    out.shapes[k] = r.shapes;
    if (r.from !== 'routes') { fail(`${k}: the line file's route, not the route file's: ${r.why}`); continue; }
    let worst = 0;
    r.pieces.forEach((q, i) => {
      const d = drawn[i];
      if (q[0] !== d[0] || q[1] !== d[1] || q[4] !== d[4] || q[5] !== d[5]) fail(`${k} piece ${i}: ${q}, the line file's ${d}`);
      worst = Math.max(worst, Math.abs(q[2] - d[2]), Math.abs(q[3] - d[3]));
    });
    out.shapes[k + 'Off'] = Math.round(worst * 1000) / 1000;
  }
  // a run's first shape alone runs along the drawn route's first part, to the s where its last edge ends
  const parts = lr.path?.shapes ?? [];
  if (parts.length > 1) {
    const a = rf.along(rf.edgesOf(parts.slice(0, 1)).edges, data.route.path);
    if (a.error) fail(`the run's first shape ${parts[0]}: ${a.error}`);
    else {
      const q = a.pieces[a.pieces.length - 1], d = data.route.path[a.pieces.length - 1];
      out.part = [parts[0], a.pieces.length, q[5]];
      if (q[4] !== d[4] || Math.abs(q[5] - (d[4] + (q[3] - d[2]) * (d[5] - d[4]) / (d[3] - d[2]))) > 1e-6) fail(`the run's first shape ends at s ${q[5]}, the drawn piece ${d}`);
    }
  }
  // the other direction's route leaves the drawn one and says where
  const back = rf.edgesOf(lr.pathBack?.shapes ?? []);
  const off = back.edges ? rf.along(back.edges, data.route.path) : back;
  if (!off.error) fail(`the other direction's route is driven along the drawn one`);
  out.leaves = off.error;
  if (!rf.edgesOf(['no-such-shape']).error) fail(`an unknown shape gives a route`);
  const gr = new GraphRoute(graph, lr.path?.pieces ?? data.route.path);
  if (data.pathBack?.length > 1) new GraphRoute(graph, lr.pathBack?.pieces ?? data.route.pathBack); // (throws where a piece leads nowhere)
  if (Math.abs(gr.length - route.length) > 0.01) fail(`route ${gr.length.toFixed(2)} m, the path ${route.length.toFixed(2)} m`);
  const at = (s) => route.at(s);
  // the facing switches
  const fac = gr.facing(at), want = data.switches;
  out.facing = [fac.length, want.length];
  if (fac.length !== want.length) fail(`facing switches: ${fac.length} from the graph, ${want.length} in the line file`);
  for (let i = 0; i < Math.min(fac.length, want.length); i++) {
    const a = fac[i], b = want[i];
    const what = [];
    if (Math.abs(a.s - b.s) > 0.1) what.push(`s ${a.s}`);
    if (a.routeDiverging !== b.routeDiverging) what.push(`routeDiverging ${a.routeDiverging}`);
    if (a.routeSide !== b.routeSide) what.push(`routeSide ${a.routeSide}`);
    if (Math.hypot(a.alt[0] - b.alt[0], a.alt[1] - b.alt[1]) > 0.2 + ALT_FIT + moved(a.node)) what.push(`alt ${a.alt}`);
    if ((a.frog ?? null) === null ? b.frog !== undefined : Math.abs(a.frog - (b.frog ?? -9)) > 0.5) what.push(`frog ${a.frog}`);
    if (what.length) fail(`facing switch at s ${b.s} (${JSON.stringify(b)}): ${what.join(', ')}`);
  }
  // the trailing switches and the crossings
  const tw = gr.trackwork(at), wt = data.trackwork;
  out.trailing = [tw.trailing.length, wt.trailing.length];
  out.crossings = [tw.crossings.length, wt.crossings.length];
  if (tw.trailing.length !== wt.trailing.length) fail(`trailing switches: ${tw.trailing.length} from the graph, ${wt.trailing.length} in the line file`);
  for (let i = 0; i < Math.min(tw.trailing.length, wt.trailing.length); i++) {
    const a = tw.trailing[i], b = wt.trailing[i];
    if (Math.abs(a.s - b.s) > 0.1 + 1e-6 || a.fromDiverging !== b.fromDiverging ||   // (both written to 0.1 m)
        ((a.frog ?? null) === null ? b.frog !== undefined : Math.abs(a.frog - (b.frog ?? -9)) > 0.5)) fail(`trailing switch ${JSON.stringify(b)}: the graph's ${JSON.stringify(a)}`);
  }
  if (JSON.stringify(tw.crossings) !== JSON.stringify(wt.crossings)) {
    const off = tw.crossings.filter((s) => !wt.crossings.some((t) => Math.abs(t - s) <= 0.1));
    const miss = wt.crossings.filter((s) => !tw.crossings.some((t) => Math.abs(t - s) <= 0.1));
    if (off.length || miss.length) fail(`crossings: the graph's not in the line file ${off}, the line file's not from the graph ${miss}`);
  }
  // a place driven over the route, each switch requested for the route's leg on the way (as a tram does)
  const place = new TrackPlace(gr, 0, 30);
  let maxErr = 0, steps = 0;
  for (let s = 0; s < gr.length - 1; ) {
    for (const p of gr.pieces) if (p.facing && p.s1 > place.s && p.s1 - place.s < 60) p.facing.request(p.leg);
    const ds = 0.7 + (steps % 13) * 0.37;
    place.advance(ds);
    s += ds; steps++;
    if (place.s !== s) { fail(`place at s ${place.s}, driven ${s}`); break; }
    // its edge metres against s (s is added up as driven; at a node the place may stand at one piece's end where the
    // route's placeAt gives the next one's start, the same point)
    if (place.beyond) continue;
    const p = gr.pieces[place.i], sp = p.k ? p.s0 + (place.off - p.from) / p.k : p.s0;
    maxErr = Math.max(maxErr, Math.abs(sp - s));
    if (Math.abs(sp - s) > 1e-6) { fail(`place at s ${s}: edge ${place.edge} ${place.off} is s ${sp}`); break; }
  }
  out.drive = { steps, maxErr, passed: place.log.passed, onRoute: place.log.onRoute, wrong: place.log.wrong };
  if (maxErr > 1e-3) fail(`driven place: s off the route's by ${maxErr} m`);
  const nFacing = gr.pieces.filter((p) => p.facing).length;
  if (place.log.passed !== nFacing || place.log.onRoute !== nFacing || place.log.wrong) fail(`driven place: ${JSON.stringify(place.log)}, ${nFacing} facing switches on the route`);
  // a switch set against the route: the place stops at it
  const p = gr.pieces.find((q) => q.facing && !q.facing.over);
  if (p) {
    const other = p.facing.legs.find((z) => z !== p.leg);
    p.facing.set = other;
    const t = new TrackPlace(gr, Math.max(0, p.s1 - 5), 30);
    t.advance(20);
    out.wrongSwitch = { at: p.s1, stoppedAt: t.s, wrong: t.log.wrong };
    if (Math.abs(t.s - p.s1) > 1e-6 || t.log.wrong !== 1) fail(`a switch set against the route at s ${p.s1}: the place went to ${t.s}, ${JSON.stringify(t.log)}`);
    p.facing.set = p.leg;
  }
  return out;
}"""


POINTS = """async () => {
  const { TrackGraph } = await import('/src/trackGraph.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const graphFile = window.__graphFile ||= await (await fetch('/data/city.graph.json')).json();
  const g = window.__graph ||= new TrackGraph(graphFile);
  // (the walk from the edge's end, as pointAlong was before #1284)
  const walk = (i, end, d) => {
    const p = g.points(i), n = p.length;
    let left = Math.max(0, d);
    for (let k = 0; k < n - 1; k++) {
      const a = end ? p[n - 1 - k] : p[k], b = end ? p[n - 2 - k] : p[k + 1];
      const l = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (left <= l || k === n - 2) { const t = l > 0 ? Math.min(1, left / l) : 0; return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]; }
      left -= l;
    }
    return end ? p[0] : p[n - 1];
  };
  let worst = 0, at = null, asked = 0;
  for (let i = 0; i < g.a.length; i++) {
    const c = g.lengths(i), L = c[c.length - 1], ds = [-1, 0, L / 3, L / 2, L - 1e-3, L, L + 5];
    for (let k = 1; k < c.length; k++) ds.push(c[k], (c[k - 1] + c[k]) / 2);
    for (const end of [0, 1]) for (const d of ds) {
      const q = g.pointAlong(i, end, d), r = walk(i, end, d), e = Math.hypot(q[0] - r[0], q[1] - r[1]);
      asked++;
      if (e > worst) { worst = e; at = { i, end, d, q, r }; }
    }
  }
  const out = [7, 7], got = g.pointAlong(0, 0, 1, out);
  const R = new GraphRoute(g, [[0, 1, 0, g.length[0]]]), plain = R.placeAt(R.length / 2), into = R.placeAt(R.length / 2, { edge: -1 });
  return { edges: g.a.length, asked, worst, at, same: got === out, into: JSON.stringify(plain) === JSON.stringify(into) };
}"""


def main():
    lines = [a for a in sys.argv[1:] if a in LINES] or list(LINES)
    faulthandler.dump_traceback_later(600, exit=True)
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    out = []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/README.md")
            for line in lines:
                out.append(page.evaluate(RUN, line))
            points = page.evaluate(POINTS)
            browser.close()
    finally:
        server.shutdown()
        faulthandler.cancel_dump_traceback_later()
    fails = [f"line {r['line']}: {m}" for r in out for m in r["fails"]]
    for r in out:
        print(json.dumps({k: v for k, v in r.items() if k != "fails"}))
    print(f"pointAlong by the running lengths against the walk: {points['edges']} edges, {points['asked']} points, the most apart "
          f"{points['worst']:.2e} m; its out form {points['same']}, placeAt into an object {points['into']}")
    if not (points["worst"] < 1e-6 and points["same"] and points["into"]):
        fails.append(f"pointAlong against the walk: {points}")
    if errors:
        fails.append(f"page errors: {errors[:3]}")
    if fails:
        print("\n".join(fails[:40]))
        sys.exit(f"graph routes: {len(fails)} failing")
    print(f"graph routes: lines {', '.join(lines)}: the switches, trailing switches and crossings from the graph are the line files', a place driven over each stays on its route: pass")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


if __name__ == "__main__":
    main()
