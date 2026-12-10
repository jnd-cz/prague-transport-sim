# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run of the day's timetable on the city's page (?line=city&trip=…&day=…, src/cityRun.js, src/cityDrive.js; #985
step 3): python -P -E tools/test_run_ride.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles, data/city.routes.json and
data/tram.gtfs.zip). Every vehicle of the pinned feed's first day is chained in the page from its first trip: each chain
is one route the graph drives (src/graphRoute.js), every first trip is on the graph, and each chain ends at the
vehicle's last trip or with its reason. Then a run is opened: the tram at its first trip's first stop, the clock a minute
before it leaves, the run's tram not among the others; driven by its own steps through the trip's end and the
terminus's turn, it stays on the run's route into the second trip with every faced switch in the route's leg."""
import faulthandler
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = ["tiles.json", "city.routes.json", "city.speeds.json", "city.depots.json", "tram.gtfs.zip"]
KINDS = ("the vehicle's last trip", "the track ends at ", "trip ")  # (the reasons a chain ends, src/cityRun.js)


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


# every vehicle of the day chained from its first trip, as the page reads them
CHAIN = """async () => {
  const { runRoute, runEnds, forward } = await import('/src/cityRun.js');
  const { readRuns } = await import('/src/runCards.js');
  const { Ways } = await import('/src/cityRuns.js');
  const { GraphRoute } = await import('/src/graphRoute.js');
  const j = async (u) => (await fetch(u)).json();
  const [routes, speeds, depots, truth] = await Promise.all([...['routes', 'speeds', 'depots'].map((n) => j(`/data/city.${n}.json`)), j('/data/truth.json')]);
  const g = window.ride.ride.graph;
  const ways = forward(Ways, g, speeds.dir); // (as a one-ended car turns: forward only)
  const day = await readRuns(await (await fetch('/data/tram.gtfs.zip')).arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
  const byShape = new Map(routes.routes.map((r) => [r.shape, r]));
  const out = { date: day.date, runs: day.runs.length, vehicles: 0, trips: 0, full: 0, chained: 0, errors: [], whys: {}, unbuilt: [], best: null };
  for (const r of day.runs) for (const v of r.vehicles) {
    out.vehicles++;
    out.trips += v.trips.length;
    const x = runRoute(day, byShape, ways, v.trips[0]);
    if (x.error) { out.errors.push(x.error); continue; }
    out.chained += x.trips.length;
    if (x.trips.length === v.trips.length) out.full++;
    const why = x.endAt ? `the track ends at ${x.endAt}` : x.why;
    out.whys[why] = (out.whys[why] || 0) + 1;
    try { new GraphRoute(g, x.rec.edges); } catch (e) { out.unbuilt.push(`${v.trips[0]}: ${e.message}`); }
    // (the run to drive: two trips or more chained, the shortest first trip)
    if (x.trips.length > 1 && (!out.best || x.trips[0].s1 < out.best.s1)) out.best = { trip: v.trips[0], date: day.date, s1: x.trips[0].s1, s2: x.trips[1].s0, group: r.group, number: r.number };
  }
  // (where each trip's run ends for the player: the menu's warning)
  const ends = runEnds(day, byShape, ways);
  out.ends = {};
  for (const at of ends.values()) out.ends[at] = (out.ends[at] || 0) + 1;
  return out;
}"""

# the run driven by the tram's own steps through its first trip's end into the second trip
DRIVE = """async (past) => {
  const A = window.ride, R = A.ride, T = A.tram, L = R.line;
  A.paused = true;
  const out = { opened: A.opened, time: A.time, following: R.following, at: R.s - L.s0, trips: L.rec.trips.length,
    others: A.trams ? A.trams.fleet.vehicles.filter((v) => v.trips.some((t) => L.rec.trips[0].id === t.id)).length : null };
  const goal = L.s0 + L.rec.trips[1].s0 + past;
  for (let i = 0; i < 200000 && R.s < goal && R.following; i++) {
    T.eq.setLever(T.v < 11 ? 5 : T.v > 13 ? -3 : 0);
    A.step(0.05);
  }
  out.drove = { at: R.s - L.s0, following: R.following, left: R.left, log: { ...R.place.log } };
  await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  out.panel = document.getElementById('rideBox').textContent;
  return out;
}"""


def main_test(base):
    errors = []
    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        page = browser.new_page(viewport={"width": 960, "height": 600}, locale="en-US")
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&trams=0")
        page.wait_for_function("() => window.ride")
        got = page.evaluate(CHAIN)
        print(json.dumps({k: v for k, v in got.items() if k != "errors"}, ensure_ascii=True, indent=1))
        assert got["vehicles"] >= got["runs"] > 400, got["runs"]
        assert got["errors"] == [], got["errors"][:5]
        assert got["unbuilt"] == [], got["unbuilt"][:5]
        assert all(any(w.startswith(k) for k in KINDS) for w in got["whys"]), got["whys"]
        assert got["full"] >= 0.9 * got["vehicles"], f"{got['full']} of {got['vehicles']} chained to their last trip"
        b = got["best"]
        page.goto(f"{base}/index.html?line=city&trip={b['trip']}&day={b['date']}")
        page.wait_for_function("() => window.ride && window.ride.ride.line")
        out = page.evaluate(DRIVE, 300)
        print(json.dumps({k: v for k, v in out.items() if k != "panel"}, ensure_ascii=True, indent=1))
        print(out["panel"].encode("ascii", "replace").decode())
        run = out["opened"]["run"]
        assert run and run["trip"] == b["trip"] and run["group"] == b["group"] and run["number"] == b["number"], run
        assert out["following"] and abs(out["at"]) < 60, out["at"]  # (the front at the first stop, near the route's start)
        assert out["time"] < out["opened"]["run"]["dep"], (out["time"], out["opened"]["run"])
        assert out["others"] == 0, "the run's tram is not among the timetable's others"
        assert out["drove"]["following"], out["drove"]
        assert out["drove"]["at"] >= b["s2"] + 300 - 1, out["drove"]
        assert out["drove"]["log"].get("wrong", 0) == 0, out["drove"]["log"]
        assert f"trip 2 of {out['trips']}" in out["panel"], out["panel"]
        browser.close()
    assert errors == [], errors


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(1800, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("ok")
