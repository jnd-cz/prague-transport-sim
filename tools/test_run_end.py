# SPDX-License-Identifier: AGPL-3.0-or-later
"""A run's end on the city's page (#1261 steps 1-3; src/runEnd.js, src/rideGame.js, src/cityDrive.js):
python -P -E tools/test_run_end.py (tools/serve.py's handler on a free port; needs data/ with the city's tiles,
data/city.routes.json and data/tram.gtfs.zip).

Of the pinned feed's first day a vehicle of two trips or more is picked: its run begun two calls before its first trip's
end, on the autopilot to that trip's last stop, shows the trip's card (its points, the run's so far, its stops), and the
card goes as the tram moves off. On that run F9 opens the feedback form over the ride, and the note it sends (to a stub
feedback.php) carries the ride's state: the run, its trip now, the tram on the graph, lat/lon. Then the tram is derailed
(the curve under it read as R 20 m at 54 km/h): the end screen shows "Derailed" over the paused ride, the keys stop at it,
and Back on the rails sets the tram back standing, the controls its again. The same vehicle's last trip begun two calls
before its end and driven to it ends the run: the end screen with the run's points and stops; Esc rides on free, the
keys drive again, P pauses and Back to menu opens the menu."""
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
STEP = 0.05  # s a step
# A ride by its address has its seed, traffic level, weather and temperature named, as begin_paused's. On a fresh seed
# (src/random.js) a car or a walker can stand the autopilot on the 68 permille climb to Vozovna Kobylisy within 3 m of
# the contact of the depot's first switch: it then passes the contact drawing current, the switch goes against the
# run's route, the autopilot lets go and the run never ends (src/autopilot.js; the same on main's data).
PINNED = "&seed=1&traffic=medium&temp=autumn&weather=dry"


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


# a vehicle of two trips or more whose run chains them, the first trip's and the last trip's call two before its end
PICK = """async (restTrip) => {
  const { runRoute, forward } = await import('/src/cityRun.js');
  const { readRuns } = await import('/src/runCards.js');
  const { Ways } = await import('/src/cityRuns.js');
  const j = async (u) => (await fetch(u)).json();
  const [routes, speeds, depots, truth] = await Promise.all([...['routes', 'speeds', 'depots'].map((n) => j(`/data/city.${n}.json`)), j('/data/truth.json')]);
  const g = window.ride.ride.graph, ways = forward(Ways, g, speeds.dir);
  const day = await readRuns(await (await fetch('/data/tram.gtfs.zip')).arrayBuffer(), { ...truth.vehicleRuns, track: depots.stops }, null, { calls: true, ids: true });
  const byShape = new Map(routes.routes.map((r) => [r.shape, r]));
  // (a trip's call two before its last, in the record's stops of its trip k)
  const near = (rec, k) => { const c = rec.stops.filter((x) => x[4] === k && x[5] != null).map((x) => x[5]); return c.length >= 3 ? c[c.length - 3] : null; };
  // test_skip_wait also needs the approach to a specific resting track on this same day.
  const rest = restTrip && runRoute(day, byShape, ways, restTrip);
  if (rest?.error) throw Error(rest.error);
  for (const r of day.runs) for (const v of r.vehicles) {
    if (v.trips.length < 2) continue;
    const a = runRoute(day, byShape, ways, v.trips[0]);
    if (a.error || a.trips.length !== v.trips.length || a.endAt) continue;
    const last = v.trips[v.trips.length - 1], b = runRoute(day, byShape, ways, last);
    if (b.error || b.trips.length !== 1) continue;
    const ca = near(a.rec, 0), cb = near(b.rec, 0);
    if (ca === null || cb === null) continue;
    return { date: day.date, first: v.trips[0], firstCall: ca, trips: a.trips.length, last, lastCall: cb, run: `${r.group}/${r.number}`,
      ...(rest ? { restCall: near(rest.rec, 0) } : {}) };
  }
  return null;
}"""

# on the autopilot until `until` holds, or `max` steps (the page's policy allows no eval: the conditions by name)
DRIVE = """async ([until, max]) => {
  const A = window.ride, G = A.game, card = document.getElementById('tripCard');
  A.paused = true;
  if (!A.pilot) { const { Autopilot } = await import('/src/autopilot.js'); A.pilot = new Autopilot(); }
  const done = { card: () => !card.hidden || G.ended, cardGone: () => card.hidden, derailed: () => G.derailed, ended: () => G.ended }[until];
  let i = 0;
  for (; i < max && !done(); i++) A.step(%s);
  return i;
}""" % STEP

# the same, something standing it with its collector about `short` m before the contact to coast under on a climb for 5 s, the
# contact out of its sight until then, or it would stand further back (#1623); whether it passed it drawing current, whether the
# ride left its run and the switch iron came out, and its end
STOOD = """async ([short, max]) => {
  const A = window.ride, G = A.game, T = G.tram;
  const { Autopilot } = await import('/src/autopilot.js');
  A.paused = true;
  A.pilot = new Autopilot();
  let at = null, ob = null, stood = 0, i = 0, left = false, irons = 0, out = false, from = null;
  const contact = G.nextContact.bind(G);
  for (; i < max && !G.ended && A.pilot; i++) {
    const c = contact();
    if (at === null && c?.required === 'straight' && G.profile.grade(c.contact - 5) > 0.05) { at = c.contact; G.nextContact = () => null; G.obstacles.push(ob = { type: 'parked', state: 'there', lat: 0, half: 0, s: at - short + T.s - T.panto + 5.8 }); }
    if (ob && at - T.panto < short + 8 && T.v < 0.02 && (stood += %s) > 5) { from = at - T.panto; G.obstacles.splice(G.obstacles.indexOf(ob), 1); ob = null; G.nextContact = contact; }
    A.step(%s);
    left ||= A.ride.left?.why === 'thrown';
    if (!!G.action?.driver !== out && (out = !out)) irons++;
  }
  return { steps: i, from, drawn: A.worked[0]?.current, left, irons, off: !!G.off, ended: G.ended, pilot: !!A.pilot };
}""" % (STEP, STEP)

STATE = """() => {
  const A = window.ride, G = A.game, q = (id) => document.getElementById(id), card = q('tripCard');
  return { paused: G.paused, derailed: G.derailed, ended: G.ended, finished: G.finished, onRun: G.onRun, v: A.tram.v, score: G.score,
    lever: A.tram.eq.lever ?? null, step: A.tram.eq.step ?? null, results: !q('results').classList.contains('hidden'),
    resultsText: q('resultsCard').innerText, buttons: [...q('resultsCard').querySelectorAll('button')].map((b) => b.textContent),
    card: card && !card.hidden, cardText: card ? card.innerText : '', pause: q('pausePanel').classList.contains('show'),
    menu: !q('menu').classList.contains('hidden'), feedback: !!q('rpBtn'), log: G.log.length, pilot: !!A.pilot };
}"""


# the first lines of a drive over a run in tools/test_run_crowd.py and tools/test_run_walkers.py (`A` the ride, `G` its game):
# the network's tiles handed to the traffic every 20 s of the drive and not as they arrive, as the seeded drives do
# (tools/bench/city_run.js), and what holds a tram that stands (tools/bench/stuck.js)
PRELUDE = """
  const X = A.traffic, feed = X?.feed, { stuckWatch, stuckScene } = await import('/tools/bench/stuck.js');
  if (feed) feed.auto = false;
  const settle = async () => { if (feed) await feed.sync(...X.traffic.focus()); };
  const held = (s) => ({ stuck: s, scene: X ? stuckScene(G, X.traffic, A.pilot) : null });
"""


def holder(got):
    """What holds the tram that stands, in a line, from stuckScene: the car on its track and whom each waits for."""
    scene = got["scene"] or {}
    chain = next((c["waits"] for c in scene.get("carsOnTrack", ()) if c["waits"]), [])
    who = " > ".join(f"{w['id']} ({w['why'] or w.get('state')})" for w in chain) or json.dumps({k: scene.get(k) for k in ("plan", "signal", "tramAhead", "obstacles")})
    return f"s {got['stuck']}, held by {who}"


def begin_paused(page, trip, date, *, stop=0, radio=False, seed=1, traffic=None):
    """Begin with timetable trams on an open city page. Freeze before its first driving frame (#1385). `traffic`: the cars'
    and walkers' level; None: the page's own, which is `off` where its address said so."""
    page.evaluate("""async ([url, seed]) => {
      window.runSeed = seed;
      if (!await window.cityPage.begin(url)) throw Error('test trip did not start');
      const A = window.ride;
      A.paused = true;
      if (!A.game.onRun || !A.trams) throw Error('missing run or timetable trams');
    }""", [f"?trams=1&temp=autumn&weather=dry&day={date}&trip={trip}&stop={stop}&radio={int(radio)}{f'&traffic={traffic}' if traffic else ''}", seed])


def run_page(page, base, trip, date, call):
    page.goto(f"{base}/index.html?line=city&radio=0&trams=0&trip={trip}&day={date}&stop={call}{PINNED}")
    page.wait_for_function("() => window.ride && window.ride.ride.line && window.ride.game.onRun")


def main_test(base):
    errors, notes = [], []
    with sync_playwright() as p:
        browser = gpu.launch(p)[0]
        page = browser.new_page(viewport={"width": 1100, "height": 700}, locale="en-US")
        page.set_default_timeout(600000)
        page.on("pageerror", lambda e: errors.append(str(e)))

        # (a stub feedback.php: the note kept here, an id given back)
        def note(route):
            notes.append(json.loads(route.request.post_data))
            route.fulfill(status=200, content_type="application/json", body='{"id": "test-note"}')
        page.route("**/feedback.php", note)
        page.goto(f"{base}/index.html?line=city&radio=0&trams=0")
        page.wait_for_function("() => window.ride")
        pick = page.evaluate(PICK)
        print(json.dumps(pick))
        assert pick, "no vehicle of two trips chained to its last"

        # the first trip's end: its card, gone as the tram moves off
        run_page(page, base, pick["first"], pick["date"], pick["firstCall"])
        n = page.evaluate(DRIVE, ["card", 40000])
        s = page.evaluate(STATE)
        print(n, json.dumps({k: v for k, v in s.items() if k not in ("resultsText", "cardText")}))
        print(s["cardText"].encode("ascii", "replace").decode())
        assert s["card"] and not s["ended"] and not s["results"], s
        assert f"Trip 1 of {pick['trips']} done" in s["cardText"] and "The run so far" in s["cardText"], s["cardText"]
        assert s["onRun"] and not s["paused"], s  # (the card holds nothing: the ride goes on under it)

        # the feedback form over the ride: F9, a note, its state
        page.keyboard.press("F9")
        page.wait_for_function("() => document.getElementById('rpBox').classList.contains('show')")
        assert page.evaluate("() => window.ride.game.paused"), "the form pauses the ride"
        page.fill("#rpNote", "test note from the city's page")
        page.click("#rpSend")
        page.wait_for_function("() => document.getElementById('rpMsg').textContent.includes('test-note')")
        page.click("#rpCancel")
        assert len(notes) == 1, notes
        f = notes[0]
        print(json.dumps({k: v for k, v in f.items() if k not in ("shot", "errors", "ua")}, ensure_ascii=True))
        assert f["line"] == "city" and f["note"] == "test note from the city's page", f
        assert f["run"]["trip"] == pick["first"] and f["run"]["number"] == pick["run"] and f["run"]["now"]["k"] in (1, 2), f["run"]
        assert isinstance(f["tram"]["edge"], int) and f["tram"]["s"] > 0 and "lat" in f and "lon" in f, f
        assert f["shot"] and f["shot"].startswith("data:image/jpeg"), "a picture with the note"
        assert not page.evaluate("() => window.ride.game.paused"), "the form gives the ride back as it was"

        # the card goes as the tram moves off (the next trip's departure)
        n = page.evaluate(DRIVE, ["cardGone", 40000])
        s = page.evaluate(STATE)
        assert not s["card"] and s["v"] > 0.5, (n, s)

        # a derailment: the end screen over the paused ride, the keys stopped at it; back on the rails
        page.evaluate("() => { const G = window.ride.game; G._radius = G.curves.radiusAt; G.curves.radiusAt = () => 20; window.ride.tram.v = 15; }")
        n = page.evaluate(DRIVE, ["derailed", 200])
        s = page.evaluate(STATE)
        print(n, s["resultsText"].encode("ascii", "replace").decode())
        assert s["derailed"] and s["results"] and s["paused"] and not s["pilot"], s
        assert "Derailed" in s["resultsText"] and s["buttons"][0] == "Back on the rails" and "Back to menu" in s["buttons"], s["buttons"]
        assert "Drive again" in s["buttons"], s["buttons"]  # (the address names the run)
        assert not s["pause"], "no pause panel under the end screen"
        page.evaluate("() => { const G = window.ride.game; G.curves.radiusAt = G._radius; }")
        page.keyboard.press("o")  # (the autopilot's key stops at the end screen)
        assert not page.evaluate("() => !!window.ride.pilot"), "a key passed the end screen"
        page.click("#resultsCard button.primary")
        s = page.evaluate(STATE)
        assert not s["derailed"] and not s["results"] and not s["paused"] and abs(s["v"]) < 0.01, s
        page.keyboard.press("o")
        assert page.evaluate("() => !!window.ride.pilot"), "the keys drive again after Back on the rails"

        # the run's end: the end screen with the run's points and stops; Esc rides on free
        run_page(page, base, pick["last"], pick["date"], pick["lastCall"])
        n = page.evaluate(DRIVE, ["ended", 40000])
        s = page.evaluate(STATE)
        print(n, s["resultsText"].encode("ascii", "replace").decode())
        assert s["ended"] and s["ended"]["why"] == "end" and s["results"] and s["paused"] and not s["finished"], s
        assert "End of the run" in s["resultsText"] and "points" in s["resultsText"] and "Stops" in s["resultsText"], s["resultsText"]
        assert s["buttons"][0] == "Ride on free", s["buttons"]
        page.keyboard.press("Escape")
        s = page.evaluate(STATE)
        assert not s["results"] and not s["paused"] and not s["onRun"], s
        page.keyboard.press("p")
        page.wait_for_function("() => window.ride.game.paused && document.getElementById('pausePanel').classList.contains('show')", timeout=10000)
        page.click("#btnToMenu")
        page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=10000)

        # the last trip again, stood on the climb to Vozovna Kobylisy too close before the depot's contact to coast under it: the
        # switch goes against the route, the autopilot has it set back with the switch iron, and the run ends as any (#1623)
        run_page(page, base, pick["last"], pick["date"], pick["lastCall"])
        r = page.evaluate(STOOD, [0.3, 40000])
        print(json.dumps(r))
        assert r["from"] is not None and r["from"] < 1, r
        assert r["left"] and r["irons"] == 1 and not r["off"], r
        assert r["ended"] and r["ended"]["why"] == "end", r
        browser.close()
    assert errors == [], errors


if __name__ == "__main__":
    if not all(os.path.exists(os.path.join(ROOT, "data", f)) for f in NEEDS):
        print("skipped: needs " + ", ".join(NEEDS))
        sys.exit(0)
    faulthandler.dump_traceback_later(1200, exit=True)  # (a test that drives a page has a time limit)
    server = serve.Server(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=ROOT))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        main_test(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    print("ok")
