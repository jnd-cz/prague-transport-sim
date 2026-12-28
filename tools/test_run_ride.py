# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run of the day's timetable on the city's page (?line=city&trip=…&day=…, src/cityRun.js, src/cityDrive.js; #985
step 3): python -P -E tools/test_run_ride.py
(tools/serve.py's handler on a free port; needs data/ with the city's tiles, data/city.routes.json and
data/tram.gtfs.zip). Every vehicle of the pinned feed's first day is chained in the page from its first trip: each chain
is one route the graph drives (src/graphRoute.js), every first trip is on the graph, and each chain ends at the
vehicle's last trip or with its reason. Then a run is opened: the tram at its first trip's first stop, the clock 20 s
before it leaves, its doors open and the stop served (#1202), the run's tram not among the others; driven by its own steps through the trip's end and the
terminus's turn, it stays on the run's route into the second trip with every faced switch in the route's leg.
The stop rules (src/stopRules.js, #1184) give the line game's numbers; on the autopilot the run is driven again from its
first stop through the turn into its third trip: every stop it must serve served, none left early, each needed one
timed, no point lost but the passengers' comfort, and every faced switch in the run's leg (its contacts worked by the
current the line game counts)."""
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
  // The same vehicle from Libuš and back: the last trip alone should warn when picked (#1382).
  for (const [id, line, from] of day.trips) {
    if (line !== '17' || from !== 'Libuš') continue;
    const x = runRoute(day, byShape, ways, id);
    if (x.endAt === from && x.trips.length > 1) { out.stub = [id, x.trips.at(-1).id]; break; }
  }
  return out;
}"""

# the run driven by the tram's own steps through its first trip's end into the second trip
DRIVE = """async (past) => {
  const A = window.ride, R = A.ride, T = A.tram, L = R.line;
  A.paused = true;
  const out = { opened: A.opened, time: A.time, following: R.following, at: R.s - L.s0, trips: L.rec.trips.length,
    // (planned with the others since #1247, so that they plan their tracks with it there, but not driven among them)
    others: A.trams ? A.trams.fleet.vehicles.filter((v) => v.trips.some((t) => L.rec.trips[0].id === t.id) && (!A.trams.skip?.has(v) || A.trams.near.has(v))).length : null,
    doors: A.game.doorState, served: !!A.game.stops[A.game.nextStop]?.served };
  // (a run begins with its doors open, #1202: closed before the drive)
  if (A.game.doorState !== 'closed') A.game.toggleDoors();
  for (let i = 0; i < 400 && A.game.doorState !== 'closed'; i++) A.step(0.05);
  // (driven as a driver drives, #1257: on the drive lever up to the limit under the tram and the lower one ahead, braking
  // for it in time, so never over a curve's or a switch's derailment margin; `top` km/h at most)
  const keep = (top = 99) => {
    const G = A.game, nx = G.nextLimitChange(), lim = Math.min(top, G.currentLimit) / 3.6;
    const ok = nx ? Math.min(lim, Math.sqrt((nx.v / 3.6) ** 2 + 2 * 0.5 * nx.d)) : lim;
    T.eq.setLever(T.v > ok ? -5 : T.v < ok - 0.8 ? 5 : 0);
  };
  const goal = L.s0 + L.rec.trips[1].s0 + past;
  for (let i = 0; i < 200000 && R.s < goal && R.following; i++) {
    keep(47);
    A.step(0.05);
  }
  out.drove = { at: R.s - L.s0, following: R.following, left: R.left, log: { ...R.place.log } };
  await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  out.panel = document.getElementById('rideBox').textContent;
  return out;
}"""


# the stop rules' numbers, the line game's (src/game.js before #1184)
RULES = """async () => {
  const R = await import('/src/stopRules.js');
  return { arrived: [0, 2.9, -3.5, 3.5, 4.5].map((e) => R.arrived(e)), departed: [-10, -5, 0, 60, 61, 180, 181, 300, 1000].map((d) => R.departed(d)),
    missed: R.missed('X'), zone: [R.stopZone({ target: 100 }, 30), R.stopZone({ target: 100, p0: 70, p1: 105 }, 30), R.stopZone({ target: 100, p0: 90, p1: 100 }, 30)] };
}"""

# (the top bar as the line game's, read after two frames: the line, the direction and run, the clock; the signs' lines)
TOP = """const topBar = async () => {
  await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  const A = window.ride, L = A.ride.line, q = (id) => document.getElementById(id);
  const tr = L.rec.trips.find((x, k, all) => A.ride.s - L.s0 >= x.s0 - 1 && (!all[k + 1] || A.ride.s - L.s0 < all[k + 1].s0 - 1));
  return { top: { line: q('line').textContent, shown: q('line').style.display !== 'none', trip: q('trip').innerText, clock: q('clock').firstChild.textContent,
    game: A.game.clock, want: tr && tr.line, head: tr && (tr.head || tr.to), bubble: q('rideBox').textContent }, signs: A.posts.userData.signs, labels: A.hud.labels || [] };
};"""

# the run on the autopilot from its first stop through `trips` trips' turns (src/autopilot.js on src/rideGame.js)
AUTO = """async (trips) => {
  """ + TOP + """
  const A = window.ride, G = A.game, R = A.ride, L = R.line;
  A.paused = true;
  const { Autopilot } = await import('/src/autopilot.js');
  A.pilot = new Autopilot();
  const goal = L.s0 + L.rec.trips[Math.min(trips, L.rec.trips.length - 1)].s0 + 50;
  for (let i = 0; i < 400000 && R.s < goal && G.onRun && !G.finished; i++) A.step(0.05);
  const st = G.stops;
  return { at: R.s - L.s0, goal: goal - L.s0, onRun: G.onRun, left: R.left, score: G.score, penalties: G.penalties, wrong: R.place.log.wrong,
    passed: R.place.log.passed, log: G.log, served: st.filter((x) => x.done && x.served).length, done: st.filter((x) => x.done).length,
    needed: st.filter((x) => x.done && !x.request).length, timed: G.log.filter((x) => x.dev !== undefined).length,
    worked: A.worked.length, pilot: !!A.pilot, ...(await topBar()) };
}"""


def main_test(base):
    errors = []
    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        page = browser.new_page(viewport={"width": 960, "height": 600}, locale="en-US")
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?line=city&radio=0&trams=0")
        page.wait_for_function("() => window.ride")
        got = page.evaluate(CHAIN)
        print(json.dumps({k: v for k, v in got.items() if k != "errors"}, ensure_ascii=True, indent=1))
        assert got["vehicles"] >= got["runs"] > 400, got["runs"]
        assert got["errors"] == [], got["errors"][:5]
        assert got["unbuilt"] == [], got["unbuilt"][:5]
        assert all(any(w.startswith(k) for k in KINDS) for w in got["whys"]), got["whys"]
        assert got["full"] >= 0.9 * got["vehicles"], f"{got['full']} of {got['vehicles']} chained to their last trip"
        # Both rides still reach the stub. Only the trip into it gets the warning at startup.
        for trip in got["stub"]:
            opened = page.evaluate("""async url => {
              await window.cityPage.begin(url);
              const { game, opened } = window.ride;
              return { run: opened.run, warned: game.messages.some(m => m.text.includes('Your run ends at Libuš')) };
            }""", f"?line=city&trip={trip}&day={got['date']}&trams=0&cars=0")
            assert opened["run"]["trip"] == trip and opened["run"]["endAt"] == "Libuš", opened
            assert opened["warned"] == (trip == got["stub"][-1]), opened
        b = got["best"]
        page.goto(f"{base}/index.html?line=city&radio=0&trip={b['trip']}&day={b['date']}")
        page.wait_for_function("() => window.ride && window.ride.ride.line")
        out = page.evaluate(DRIVE, 300)
        print(json.dumps({k: v for k, v in out.items() if k != "panel"}, ensure_ascii=True, indent=1))
        print(out["panel"].encode("ascii", "replace").decode())
        run = out["opened"]["run"]
        assert run and run["trip"] == b["trip"] and run["group"] == b["group"] and run["number"] == b["number"], run
        assert out["following"] and abs(out["at"]) < 60, out["at"]  # (the front at the first stop, near the route's start)
        assert out["opened"]["run"]["dep"] - 25 <= out["time"] < out["opened"]["run"]["dep"], (out["time"], out["opened"]["run"])
        assert out["doors"] == "open" and out["served"], (out["doors"], out["served"])  # (as the line game begins a shift, #1202)
        assert out["others"] == 0, "the run's tram is not among the timetable's others"
        assert out["drove"]["following"], out["drove"]
        assert out["drove"]["at"] >= b["s2"] + 300 - 1, out["drove"]
        assert out["drove"]["log"].get("wrong", 0) == 0, out["drove"]["log"]
        assert f"trip 2 of {out['trips']}" in out["panel"], out["panel"]
        # the stop rules' numbers (#1184)
        r = page.evaluate(RULES)
        pts = lambda e: e and (e["kind"], e["key"], round(e["pts"], 2))  # noqa: E731
        assert [pts(e) for e in r["arrived"]] == [("bonus", "precise", 15), ("bonus", "precise", 15), None, None, ("penalty", "precision", 20)], r["arrived"]
        assert [pts(e) for e in r["departed"]] == [("penalty", "early", 35), ("bonus", "onTime", 40), ("bonus", "onTime", 40), ("bonus", "onTime", 40),
                                                  ("bonus", "departed", 10), ("bonus", "departed", 10), ("penalty", "late", 0.17), ("penalty", "late", 20),
                                                  ("penalty", "late", 80)], r["departed"]
        assert pts(r["missed"]) == ("penalty", "missed", 150)
        assert r["zone"] == [[80, 112], [97, 109], [80, 112]], r["zone"]
        # the run again, on the autopilot through two turns (#1184), the timetable kept on a free track: without the
        # timetable's trams and the cars (#1193: on Smíchov a car on our rails queued at a red held it 69 s, the trip's stops
        # 121-198 s late; what the traffic costs a run is the seeded checks', tools/bench/city_run.js)
        page.goto(f"{base}/index.html?line=city&radio=0&trip={b['trip']}&day={b['date']}&trams=0&cars=0")
        page.wait_for_function("() => window.ride && window.ride.ride.line")
        a = page.evaluate(AUTO, 2)
        print(json.dumps({k: v for k, v in a.items() if k != "log"}, ensure_ascii=True))
        assert a["pilot"] and a["onRun"] and a["at"] >= a["goal"] - 1, a
        assert a["wrong"] == 0 and a["passed"] >= 3, a
        assert a["needed"] >= 10 and a["served"] >= a["needed"], a
        assert not any(x.get("missed") for x in a["log"]), a["log"]
        assert a["timed"] >= a["needed"] - 3 and all(-5 <= x["dev"] <= 120 for x in a["log"] if "dev" in x), a["log"]
        # (no points lost but the passengers' comfort, the line game's rule (#1308), which every drive pays: the jolts of
        # coming to a stand and of starting, 97 % jerk, 0.75-1.15 a km here on 2026-12-27; the line game's line 17 pays about 4)
        lost = dict(a["penalties"])
        comfort = lost.pop("comfort", 0)
        assert lost == {} and a["score"] > 0, (a["penalties"], a["score"])
        assert 0 < comfort < 2 * a["at"] / 1000, f"comfort {comfort} points over {a['at'] / 1000:.1f} km"
        # the top bar as the line game's (the user, 2026-12-10): the trip's line, its direction and the run, the game's
        # clock (the bubble has none of its own); every stop sign along with its lines
        top = a["top"]
        assert top["shown"] and top["line"] == top["want"], top
        assert top["head"] in top["trip"] and f"{b['group']}/{b['number']}" in top["trip"], top
        h, m, sec = (int(x) for x in top["clock"].split(":"))
        assert abs((h * 3600 + m * 60 + sec) - top["game"] % 86400) <= 1, top
        assert a["signs"]["stops"] > 10 and a["signs"]["lined"] >= 0.9 * a["signs"]["stops"], a["signs"]
        # the minimap's stop names: one label per stop name, none over another, inside the map (the user, 2026-12-10)
        lab = a["labels"]
        names = [x["name"] for x in lab]
        assert lab and len(names) == len(set(names)), names
        assert not [(p["name"], q["name"]) for i, p in enumerate(lab) for q in lab[i + 1:]
                    if p["x0"] < q["x1"] and q["x0"] < p["x1"] and p["y0"] < q["y1"] and q["y0"] < p["y1"]], lab
        assert all(x["x0"] >= -2 and x["y0"] >= -2 and x["x1"] <= 442 and x["y1"] <= 442 for x in lab), lab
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
