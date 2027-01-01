# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a new player sees on the first screen's two rides (#1665; src/welcome.js FIRST_RIDES): python -P -E
tools/test_first_rides.py (its own server on a free port; needs data/ with the city's tiles and timetable).

- The quiet day (src/timetables.js quietDays, unserved, pickQuietDay), as pure functions: the Sundays before the Saturdays
  of the newest timetable alone; a day passed over where a platform has no tram between the ride's end and an hour
  after its start, a trip's last call being none; where no day serves all, the one with the fewest without; a day that
  cannot be read passed over.
- "Take a ride": its day serves every platform of it at its hour, and `game.quietDay` says which and what was passed over.
  Driven on the autopilot to Královský letohrádek (U20Z2P), the board there has at least one departure at the ride's own
  time, our own tram among them, due (it takes passengers on a known route), and said there from the start on.
  There, in the avenue, no crown covers our tram or the street beside it in the outside view (measured as
  tools/outside_view.py does); the same picture with the crowns whole has the tram covered, so the measurement sees
  them. V to the cab: the crowns wear their ordinary material again; back outside, open again; from the side too.
- "First drive": its day serves its platforms, and at Palackého náměstí (U237Z7P) the board has its six departures."""
import faulthandler
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
from shot import site  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NEEDS = ["tiles.json", "city.placement.json", "city.stops.json", "city.speeds.json", "tram.gtfs.zip"]
READY = "() => window.ride?.game?.onRun && window.tileObjects?.settled && document.getElementById('loading').classList.contains('hidden')"
PURE = """async () => {
  const T = await import('/src/timetables.js'), day = (...trips) => ({ day: { stopIds: ['A', 'B', 'C'],
    callStops: trips.map((t) => Int32Array.from(t.map(([s]) => s))), calls: trips.map((t) => Int32Array.from(t.flatMap(([, d]) => [0, d]))) } });
  const H = 36000, full = day([[0, H + 1900], [1, H + 2000], [2, H + 2100]], [[1, H + 100], [2, H + 2400], [0, H + 2500]]);
  const days = { a: day([[0, H + 1900], [1, H + 1799], [2, H + 3000]]), b: day([[0, H + 1900], [2, H + 2100]]), c: full, d: full };
  const read = async (k) => { if (k === 'x') throw new Error('not read'); return days[k]; };
  const pick = async (list, stops = ['A', 'B']) => { const q = await T.pickQuietDay(list, stops, H, read); return q && [q.date, q.tried.map((t) => [t.date, t.without])]; };
  let thrown = null;
  try { await pick(['x']); } catch (e) { thrown = e.message; }
  return { days: T.quietDays([{ start: '20261001', end: '20261031' }, { start: '20261021', end: '20261103' }]), none: T.quietDays([]),
    short: T.quietDays([{ start: '20261026', end: '20261030' }]), first: await pick(['c', 'd']), second: await pick(['a', 'x', 'c', 'd']),
    best: await pick(['b', 'a'], ['A', 'B', 'C']), last: T.unserved(full.day, ['A', 'B', 'C'], H), empty: await pick([]), thrown };
}"""
# the ride stepped to its stop `id`, standing there with the doors open (or `max` s); the board's rows there, a few frames on
BOARD = """async ([id, max]) => {
  const A = window.ride, st = A.game.stops.find((s) => s.id === id), P = window.tileObjects.pid;
  A.paused = true;
  if (!A.pilot) A.pilot = new (await import('/src/autopilot.js')).Autopilot();
  let t = 0;
  for (; t < max && !(st.arrived || (Math.abs(st.target - A.tram.s) < 6 && A.tram.v < 0.02)); t += 0.1) {
    A.step(1 / 30, 3);
    if (Math.round(t * 10) % 300 === 0) await new Promise((r) => requestAnimationFrame(r));
  }
  for (let i = 0; i < 900 && !window.tileObjects.settled; i++) await new Promise((r) => requestAnimationFrame(r));
  for (let i = 0; i < 20; i++) await new Promise((r) => requestAnimationFrame(r));
  let scene = window.tileObjects.group, lod = null;
  while (scene.parent) scene = scene.parent;
  scene.traverse((o) => { if (o.isLOD && o.name === `PID ${id}`) lod = o; });
  return { t, clock: A.game.clock, day: P.day?.date, rows: lod?.userData.rows?.map((r) => [r.line, r.destination, Math.round(r.seconds), r.source]) ?? null };
}"""
QUIET = """async (kind) => {
  const { FIRST_RIDES } = await import('/src/welcome.js'), { unserved } = await import('/src/timetables.js'), A = window.ride, r = FIRST_RIDES[kind];
  const [h, m, s] = r.clock.split(':').map(Number), day = window.tileObjects.pid.day;
  return { said: A.game.quietDay, date: A.opened.run.date, without: unserved(day, r.stops, h * 3600 + m * 60 + s) };
}"""
# our tram's row on platform `id`'s board, asked of the rule itself (the platform may be far off)
OURS = """async (id) => (await import('/src/pidDepartures.js')).nextDepartures([], id, {}, window.ride.game)[0] ?? null"""
FRAMES = "async () => { for (let i = 0; i < 6; i++) await new Promise((r) => requestAnimationFrame(r)); }"
LOOK = "async () => (await import('/tools/bench/outside_view.js')).look()"
# every crown held: whether it wears the outside view's material
WORN = "() => { const O = window.tileObjects, out = []; for (const ms of O.held.values()) for (const m of ms) if (m.userData.trees) out.push(m.material === O.leafCut); return { n: out.length, cut: out.filter(Boolean).length }; }"


def main():
    faulthandler.dump_traceback_later(600, exit=True)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not all((ROOT / "data" / f).exists() for f in NEEDS):
        print(f"no data/ {NEEDS}: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    fails = []

    def check(ok, what):
        print(("ok    " if ok else "FAIL  ") + what, flush=True)
        if not ok:
            fails.append(what)

    with site(ROOT) as base, sync_playwright() as pw:
        browser, _ = gpu.launch(pw)
        errors = []

        def ride(kind):
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.set_default_timeout(240_000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{base}/src/welcome.js")
            if kind == "ride":
                pure(page)
            url = page.evaluate("async (k) => (await import('/src/welcome.js')).firstRideUrl(k)", kind)
            page.goto(f"{base}/{url}&traffic=off")
            page.wait_for_function(READY)
            page.evaluate("() => { window.ride.paused = true; }")
            q = page.evaluate(QUIET, kind)
            tried = (q["said"] or {}).get("tried") or []
            check(q["said"] and q["said"]["date"] == q["date"] and q["without"] == [] and tried[-1]["date"] == q["date"] and all(t["without"] for t in tried[:-1]),
                  f"{kind}: its trams' day, {q['date']}, serves every platform of it at its hour; `game.quietDay` says so and what was passed over: {q}")
            return page

        def pure(page):
            p = page.evaluate(PURE)
            check(p["days"] == ["2026-10-25", "2026-11-01", "2026-10-24", "2026-10-31"] and p["none"] == [] and p["short"] == [],
                  f"the newest timetable's Sundays, then its Saturdays: {p['days']}")
            check(p["first"] == ["c", [["c", []]]] and p["second"] == ["c", [["a", ["B"]], ["c", []]]] and p["last"] == [],
                  f"the first day that serves every platform, one that cannot be read passed over: {p['first']}, {p['second']}")
            check(p["best"] == ["b", [["b", ["B", "C"]], ["a", ["B", "C"]]]], f"where none does, the earliest with the fewest without: {p['best']}")
            check(p["empty"] is None and p["thrown"] == "not read", f"no days: none; none readable: the error: {p['empty']}, {p['thrown']}")

        page = ride("ride")
        said = page.evaluate(OURS, "U20Z2P")
        b = page.evaluate(BOARD, ["U20Z2P", 1500])
        check(b["rows"] is not None and len(b["rows"]) >= 1, f"Take a ride at Královský letohrádek after {b['t']:.0f} s, {b['clock'] / 3600:.2f} h: departures on its board: {b['rows']}")
        ours = [r for r in b["rows"] or [] if r[3] == "ride"]
        check(ours == [["22", "Pohořelec", 0, "ride"]] and len(b["rows"]) > 1, f"our own tram among them, due, with no trip of the day: {ours}")
        check(said and said["source"] == "ride" and abs(said["seconds"] - b["t"]) < 240,
              f"said on that board from the ride's start: {said and said['seconds']:.0f} s ahead, there after {b['t']:.0f} s")
        page.evaluate("() => { window.ride.view.orbit.drag = 1e9; }")  # (the camera at its place, not trailing)
        page.evaluate(FRAMES)
        w, o = page.evaluate(WORN), page.evaluate(LOOK)
        check(w["n"] > 0 and w["cut"] == w["n"] and o["tramPx"] > 0.005 and o["tram"] < 0.02 and o["street"] < 0.05,
              f"in the avenue no crown covers our tram ({o['tram']:.0%}) nor the street beside it ({o['street']:.0%}); all {w['n']} tiles' crowns open")
        whole = page.evaluate("async () => { const O = window.tileObjects, was = O.leafCut; for (const ms of O.held.values()) for (const m of ms) if (m.userData.trees) m.material = O.leaf;"
                              " const r = (await import('/tools/bench/outside_view.js')).look(); for (const ms of O.held.values()) for (const m of ms) if (m.userData.trees) m.material = was; return r; }")
        check(whole["tram"] > 0.5, f"the same picture with the crowns whole: {whole['tram']:.0%} of the tram covered")
        page.evaluate("() => { window.ride.view.orbit.yaw = 1.4; }")
        page.evaluate(FRAMES)
        side = page.evaluate(LOOK)
        check(side["tramPx"] > 0.005 and side["tram"] < 0.02, f"from the side as well: {side['tram']:.0%} of the tram covered")
        page.keyboard.press("v")
        page.evaluate(FRAMES)
        w = page.evaluate(WORN)
        check(w["n"] > 0 and w["cut"] == 0, f"V to the cab: the crowns drawn as before, in it and in its mirror: {w}")
        page.keyboard.press("v")
        page.evaluate(FRAMES)
        w = page.evaluate(WORN)
        check(w["cut"] == w["n"], f"and outside again, open again: {w}")
        page.close()

        page = ride("drive")
        b = page.evaluate(BOARD, ["U237Z7P", 900])
        check(b["rows"] is not None and len(b["rows"]) == 6, f"First drive at Palackého náměstí after {b['t']:.0f} s: six departures on its board: {b['rows']}")
        page.close()
        check(not errors, f"no page error: {errors[:3]}")
        browser.close()
    print(f"{'FAILED' if fails else 'passed'}: {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
