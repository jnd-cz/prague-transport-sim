# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tiles' network layer read by the page (#1189; src/tileNetwork.js):
python -P -E tools/test_tile_network_page.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles and their network layer, tools/tile_network.py).
For the PAIRS pairs of neighbouring tiles with the most runs, the page reads both tiles' objects files: every edge cut by
their border is a run in each, and the two share the points either side of the border (a walker walks from one into
the other), and each run's stations' heights and sidewalks are as the build wrote them."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

PAIRS = 6
LAYER = "network"


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


JOIN = """async (pairs) => {
  const { networkOf, laneHeader } = await import('/src/tileNetwork.js');
  const h = { tile: 'a', laneKey: 'key', roads: 'r', crossings: [[7, [1, 0]]], stopLanes: [[2, 1, 5, 6, 8]] };
  const t = { name: 'a', network: { laneKey: 'key', laneIds: [4, 17], lanes: 'l' } };
  const meta = { lanes: 'l', roads: 'r' };
  const mapped = laneHeader(h, t, meta);
  if (mapped.lanes !== 'l' || mapped.stopLanes[0][1] !== 17 || mapped.crossings[0][1].join() !== '17,4')
    throw new Error('wrong crossing or stop lane');
  for (const bad of [{ lanes: 'old' }, { laneKey: 'old' }, { laneIds: [4] }, { laneIds: [4, -1] }]) {
    let failed = false;
    try { laneHeader(h, { ...t, network: { ...t.network, ...bad } }, meta); } catch { failed = true; }
    if (!failed) throw new Error('accepted invalid lane table');
  }
  const index = await (await fetch('/data/tiles.json')).json();
  const get = async (name) => networkOf(await (await fetch(`/data/tiles/${name}.objects.bin`)).arrayBuffer(),
    index.tiles.find(t => t.name === name), index.layers.network);
  const out = [];
  for (const [a, b] of pairs) {
    const A = await get(a), B = await get(b);
    const byEdge = new Map();
    for (const r of A.runs) { if (!byEdge.has(r.edge)) byEdge.set(r.edge, []); byEdge.get(r.edge).push(r); }
    let shared = 0, joined = 0, worst = 0, nanZ = 0, badSides = 0;
    for (const r of B.runs) {
      for (const s of byEdge.get(r.edge) || []) {
        const lo = Math.max(r.p0, s.p0), hi = Math.min(r.p0 + r.points.length / 2, s.p0 + s.points.length / 2);
        if (hi - lo < 2) continue;    // (no segment in common: another piece of the edge)
        shared++;
        let d = 0;
        for (let i = lo; i < hi; i++) {
          d = Math.max(d, Math.hypot(r.points[2 * (i - r.p0)] - s.points[2 * (i - s.p0)], r.points[2 * (i - r.p0) + 1] - s.points[2 * (i - s.p0) + 1]));
        }
        worst = Math.max(worst, d);
        joined += d < 0.001;
      }
    }
    for (const r of [...A.runs, ...B.runs]) {
      for (const v of r.z) nanZ += Number.isNaN(v);
      if (r.sides && r.sides.length !== 2 * r.z.length) badSides++;
    }
    out.push({ a, b, runs: [A.runs.length, B.runs.length], shared, joined, worst, nanZ, badSides,
      crossings: A.crossings.length + B.crossings.length, doors: A.doors.length + B.doors.length, ways: A.ways.length + B.ways.length });
  }
  return out;
}"""


def main():
    faulthandler.dump_traceback_later(300, exit=True)
    path = os.path.join(serve.ROOT, "data", "tiles.json")
    index = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    tiles = {(t["e"], t["n"]): t for t in index.get("tiles") or [] if LAYER in t}
    if not tiles:
        print("no network layer in data/tiles.json: python -P -E tools/tile_network.py (skipped)")
        return 0
    pairs = sorted(((tiles[k][LAYER]["count"] + tiles[(k[0] + de, k[1] + dn)][LAYER]["count"], tiles[k]["name"],
                     tiles[(k[0] + de, k[1] + dn)]["name"]) for k in tiles for de, dn in ((1, 0), (0, 1))
                    if (k[0] + de, k[1] + dn) in tiles), reverse=True)[:PAIRS]
    if not pairs:
        print("no two neighbouring tiles with the network layer (skipped)")
        return 0
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails, errors = [], []
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_context().new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/data/tiles.json", timeout=60000)
            res = page.evaluate(JOIN, [[a, b] for _, a, b in pairs])
            browser.close()
    finally:
        server.shutdown()
    for r in res:
        print(f"{r['a']} | {r['b']}: runs {r['runs']}, {r['shared']} edges over the border, {r['joined']} joined "
              f"(at most {r['worst']:.3f} m apart); {r['ways']} road runs, {r['crossings']} crossings, {r['doors']} doors; "
              f"{r['nanZ']} stations with no height")
        if not r["shared"]:
            fails.append(f"{r['a']} | {r['b']}: no edge over their border")
        if r["joined"] != r["shared"]:
            fails.append(f"{r['a']} | {r['b']}: {r['shared'] - r['joined']} of {r['shared']} runs over the border do not meet "
                         f"(at most {r['worst']:.3f} m apart)")
        if r["badSides"]:
            fails.append(f"{r['a']} | {r['b']}: {r['badSides']} runs whose sidewalks are not one a station")
    if errors:
        fails.append(f"page errors: {errors[:3]}")
    for f in fails:
        print("FAIL", f)
    print("the tiles' network runs:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
