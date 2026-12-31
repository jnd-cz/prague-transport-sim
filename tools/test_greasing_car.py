# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Christmas greasing car 5572 (#1554): python -P -E tools/test_greasing_car.py
Two pages on a free port (tools/serve.py's handler). An empty one with the game's importmap: the sheet of each day
(src/greasingCar.js sheetOf), its pace through the sheet's minutes (evenTimes, paced) on made-up ways, and its model (src/greasingCarModel.js): one
car of a T3's size, the deck cut down, its strings and figures on it, its draws and triangles. The city's page (needs data/ with
the city's tiles and data/tram.gtfs.zip, else said and skipped) at one place and time, the browser's day set, six rides one
after another on the one page (RIDES): an ordinary one in July has nothing of it, fetched or driven. One on 23 December, on
the game's own timetable of October, no day picked, goes by today's date (src/season.js lookDay): 5572 is one of the day's vehicles, passes
every stop of its sheet in the sheet's minute by its plan, stands at none it passes nor on another waiting tram, is found there driving its route, on its
time to LATE s, with its model in the world, and F8 says so. A seeded one after it has the timetable's own vehicles again
and no greasing car; an ordinary one after that has the greasing car's fleet back, not planned anew; one on 25 December the
weekend's sheet; one on a day picked on purpose, 23 October, none.
Whom it follows is the same from the trams' kept places as by the full search (#1438).
Those are a player's rides (PLAYER); a page a program drives has none on 23 December either."""
import faulthandler
import json
import os
import re
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

# (on Ruská, where 5572 passes at 15:54 by the working day's sheet of 4 January 2027: a minute later it is 300 m on, clear of our own tram)
AT = (1820.4, -1974.9)
TIME = "15:55"
FOR = 90      # s the page is stepped on from there
LATE = 60     # s behind its sheet at most (held up by a signal or a tram, as the timetable's in tools/test_city_trams.py)
MOST_DRAWS, MOST_TRIANGLES = 13, 25000  # (as built: 12 and 20,700)

UNIT = '''async () => {
  const { sheetOf, evenTimes, paced } = await import('/src/greasingCar.js'), THREE = await import('three');
  const { makeGreasingCar, clipped } = await import('/src/greasingCarModel.js'), { disposeModel, placeConsist } = await import('/src/models.js');
  const days = Object.fromEntries(['2026-12-23', '20261223', '2026-12-24', '2026-12-25', '2026-12-26', '2026-12-28', '2026-12-31', '2027-01-01', '2027-01-02', '2027-01-06',
    '2027-01-07', '2026-11-28', '2026-11-29', '2026-10-21', '2025-12-24', '2025-12-27', ''].map((d) => [d, sheetOf(d)]));
  // the even pace: within each window, no gate reached faster than the free run, straight where it may be
  const even = [];
  for (const [gates, start] of [[[[100, 0, 1000]], 0], [[[10, 20, 30], [20, 100, 110], [60, 150, 160]], 0], [[[10, 5, 30], [20, 6, 31], [30, 90, 91]], 0], [[[50, 10, 20], [60, 10, 20], [100, 300, 310]], 5]]) {
    const T = evenTimes(gates, start);
    even.push({ T, late: gates.map(([x, lo, hi], i) => T[i] > hi + 1e-6 && T[i] - start > x + 1e-6 && T[i]), early: gates.some(([, lo], i) => T[i] < lo - 1e-6),
      fast: gates.some(([x], i) => T[i] - (i ? T[i - 1] : start) < x - (i ? gates[i - 1][0] : 0) - 1e-6) });
  }
  // (a limit is in km/h)
  const lim = { at: (s) => (s > 600 && s < 700 ? 15 : 45) }, pts = [[0, 3600], [500, 3660], [900, 3720], [2000, 4020], [3000, 4200]], P = paced(lim, 3000, pts, 3600);
  let over = 0, back = 0;
  for (let t = 0; t < P.total; t += 0.5) { const a = P.pos(t), b = P.pos(t + 0.5); if (b < a - 1e-9) back++; if (b - a > lim.at((a + b) / 2) / 3.6 / 2 + 0.6) over++; }
  const pace = { off: pts.slice(1).map(([s, t]) => 3600 + P.when(s) - t), over, back, least: Math.min(...Array.from({ length: 300 }, (_, i) => P.pace(i * 10))), total: P.total };
  // the plane's cut: half of a box
  const half = clipped(new THREE.BoxGeometry(2, 2, 2), (x) => x), hp = half.attributes.position.array;
  let area = 0; const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  for (let i = 0; i < half.attributes.position.count; i += 3) { a.fromArray(hp, 3 * i); b.fromArray(hp, 3 * i + 3); c.fromArray(hp, 3 * i + 6); area += b.sub(a).cross(c.sub(a)).length() / 2; }
  const m = makeGreasingCar(), t0 = performance.now(), again = makeGreasingCar(), ms = performance.now() - t0;
  const parts = {}, box = (o) => { const B = new THREE.Box3(), M = new THREE.Matrix4(), g = o.geometry; g.computeBoundingBox();
    for (let i = 0; i < (o.isInstancedMesh ? o.count : 1); i++) { if (o.isInstancedMesh) o.getMatrixAt(i, M); B.union(g.boundingBox.clone().applyMatrix4(M)); } return [...B.min.toArray(), ...B.max.toArray()]; };
  for (const o of m.userData.cars[0].children) if (o.isMesh && o.visible) parts[o.name] = { tris: (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3 * (o.isInstancedMesh ? o.count : 1), n: o.count ?? 1, box: box(o) };
  // the body behind the cabin: its highest point
  const p = m.userData.cars[0].children.find((o) => o.name === 'body').geometry.attributes.position; let deck = 0;
  for (let i = 0; i < p.count; i++) if (p.getZ(i) < -1.7) deck = Math.max(deck, p.getY(i));
  const same = ['body', 'parts', 'christmas-figures'].every((n) => m.userData.cars[0].children.find((o) => o.name === n).geometry === again.userData.cars[0].children.find((o) => o.name === n).geometry);
  let gone = 0; m.userData.cars[0].children.find((o) => o.name === 'body').geometry.addEventListener('dispose', () => gone++);
  disposeModel(m);
  return { days, even, pace, area, parts, deck, same, gone, ms, cars: m.userData.cars.length, kind: m.userData.kind, name: m.userData.fleet };
}'''

# (a page a program drives keeps the timetable's day, src/cityDrive.js `dayFixed`: a player's browser has no such flag)
PLAYER = "Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => false })"
URL = f"?line=city&at={AT[0]},{AT[1]}&time={TIME}"
RIDES = [("july", "2026-07-01", ""), ("working", "2027-01-04", ""), ("seeded", "2027-01-04", "&seed=1"), ("again", "2027-01-04", ""), ("weekend", "2026-12-25", ""), ("picked", "2027-01-04", "&day=2026-10-23")]
BRIEF = '''() => { const A = window.ride, F = A.trams.fleet, kept = F === window.fleet0; window.fleet0 ??= F.vehicles.some((x) => x.works) ? F : undefined;
  return { vehicles: F.vehicles.length, works: F.vehicles.filter((x) => x.works).length, status: A.greasing && { ...A.greasing }, look: cityPage.ride.facts().lookDay, kept }; }'''

# by the plan, 5572 (out of its depot) standing on another tram that waits at a terminus, every 15 s: their bodies' points within 1.2 m
OVER = '''() => { const F = window.ride.trams.fleet, g = F.g, v = F.vehicles.find((x) => x.works), p = F.plan(v), at = (R, s) => { const q = R.placeAt(Math.max(0, Math.min(R.length - 0.01, s))); return g.pointAlong(q.edge, 0, q.off); };
  const body = (x, w) => Array.from({ length: x.cars * 14 }, (_, i) => at(w.R, w.s - i)), out = { looks: 0, on: [], loop: p.filter((m) => m.kind === 'rest' && m.place === 'B\u00edl\u00e1 labu\u0165').length };
  for (let t = p[0].t0; t < p[p.length - 1].t1; t += 15) {
    const w = F.where(v, t); if (!w?.standing || !['rest', 'trip'].includes(w.move.kind)) continue;
    out.looks++; const A = body(v, w);
    for (const o of F.at(t)) { const u = o !== v && F.where(o, t); if (!u || !u.standing || !['rest', 'turn'].includes(u.move.kind) || Math.hypot(at(u.R, u.s)[0] - A[0][0], at(u.R, u.s)[1] - A[0][1]) > 60) continue;
      if (body(o, u).some((b) => A.some((a) => Math.hypot(a[0] - b[0], a[1] - b[1]) < 1.2)) && out.on.length < 5) out.on.push([t, `${o.line}/${o.run}`, u.move.place ?? u.move.kind]); }
  }
  return out; }'''

CITY = '''async ([TIME0, FOR]) => {
  const wait = async (f) => { for (let i = 0; i < 300 && !f(); i++) await new Promise((ok) => setTimeout(ok, 100)); return f(); };
  await wait(() => window.ride && window.ride.trams);
  const A = window.ride, C = A.trams, F = C.fleet, g = F.g, v = F.vehicles.find((x) => x.works);
  A.paused = true;
  const out = { vehicles: F.vehicles.length, works: F.vehicles.filter((x) => x.works).length, status: A.greasing && { ...A.greasing } };
  if (!v) return out;
  // its plan against the sheet: each stop passed in its minute, the times of its moves
  const get = async (f) => (await fetch(f)).json(), { greasingRun } = await import('/src/greasingCar.js');
  const [file, routes, speeds, limits, stops] = await Promise.all(['src/greasingRun.json', 'data/city.routes.json', 'data/city.speeds.json', 'data/city.limits.json', 'data/city.stops.json'].map(get));
  const G = greasingRun({ file, graph: g, routes, dir: speeds.dir, limits, names: stops.stops, date: '2027-01-04' });
  const p = F.plan(v), on = [];
  out.why = v.why; out.moves = p.map((m) => [m.kind, m.t0, m.t1]); out.off = []; out.passes = 0; out.stands = 0;
  for (const m of p) if (m.kind === 'trip') {
    const T = G.trips.find((x) => x.id === m.trip.id);
    T.points.forEach(([s, t], k) => { if (!k) return; out.passes++; const at = m.t0 + m.trip.run.when(s); if (at < t || at >= t + 60) out.off.push([T.id, k, Math.round(at - t)]); });
    for (let t = m.t0 + 10; t < m.t1 - 10; t += 5) if (F.where(v, t + 1).s - F.where(v, t).s < 0.05) out.stands++;
  }
  // there now: driven by the page's own steps
  const near = () => { const n = C.near.get(v), w = F.where(v, A.time); return n && w ? { kind: n.move.kind, late: n.late, why: n.why, v: n.v, s: n.place.s - n.off, planned: w.s, wrong: n.place.log.wrong, inWorld: !!n.model?.parent, model: n.model?.userData.works ?? null, name: n.model?.userData.fleet?.[0] ?? null,
    behind: Math.max(0, w.s - (n.place.s - n.off)) } : null; };
  // whom it follows where its trips pass a track more than once (#1438): a tram put with its tail 45 m ahead of it, every
  // 50 m of each trip, by the full search and from the kept places. `other`: another answer were the pass not said, as at
  // its first pass of a track
  const P = out.passed = { asked: 0, wrong: 0, differ: 0, other: 0, ex: null }, near0 = C.near, held0 = C._held, kept0 = C.tramDecisions;
  const second = F.vehicles.find((x) => x !== v);
  for (const m of p) if (m.kind === 'trip') {
    const R = m.segs[0], reader = C._along(R);
    const at = (s) => { const n = { R, place: { s, length: 15 }, v: 0, pts: null }; C._setBody(n); return n; };
    for (let s = 20; s + 60 < R.length; s += 50) {
      const n = at(s);
      C.near = new Map([[v, n], [second, at(s + 60)]]);
      const ask = (kept, near) => {
        const H = C._held = { room: Infinity, why: null, by: null, lead: Infinity, cap: Infinity, capBy: null }, W = C._wayD;
        W.R = R; W.s0 = s; W.n = 0;
        C.tramDecisions = kept;
        C._leaders(reader, n, 60, W, C._key(v), near);
        return [H.room, H.why, H.by === second, H.lead, H.cap, H.capBy === second];
      };
      const full = ask(false, s), kept = ask(true, s), first = ask(true, null);
      P.asked++;
      if (Math.abs(full[3] - 45) > 0.5) { P.wrong++; P.ex ??= [m.trip.id, s, ...full]; }
      if (full.some((x, k) => x !== kept[k])) P.differ++;
      if (full.some((x, k) => x !== first[k])) P.other++;
    }
  }
  C.near = near0; C._held = held0; C.tramDecisions = kept0;
  // (as it drives: read on the pass it is on, from the trams' kept places as from the full search, #1438)
  const L = out.ahead = { asked: 0, differ: 0 }, leaders = C._leaders.bind(C), on0 = C.tramDecisions;
  C._leaders = (reader, n, look, W, key, near) => {
    if (n !== C.near.get(v)) return leaders(reader, n, look, W, key, near);
    const H = C._held, full = C._held = { ...H };
    if (near !== n.place.s) L.pass = near;
    C.tramDecisions = false;
    leaders(reader, n, look, W, key, near);
    C._held = H; C.tramDecisions = true; W.n = 0;
    leaders(reader, n, look, W, key, near);
    C.tramDecisions = on0;
    L.asked++;
    if (Object.keys(full).some((k) => full[k] !== H[k])) L.differ++;
  };
  A.time = TIME0;
  out.seen = [];
  for (let i = 0; i < FOR; i++) { A.step(0.05, 20); const n = near(); if (n) out.seen.push([n.late, n.v, n.s]); }
  C._leaders = leaders;
  out.near = near(); out.text = { ...A.greasing };
  await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  out.panel = document.getElementById('rideBox').textContent;
  out.redRuns = C.redRuns.filter((r) => r.run.startsWith('M/')).length;
  return out;
}'''


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def unit(page, base, check):
    index = open(os.path.join(serve.ROOT, "index.html"), encoding="utf-8").read()
    maps = re.search(r'<script type="importmap">.*?</script>', index, re.S).group(0)
    page.route("**/__greasing.html", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=f"<!doctype html><meta charset=utf-8>{maps}"))
    page.goto(f"{base}/__greasing.html")
    r = page.evaluate(UNIT)
    want = {"2026-12-23": "workday", "20261223": "workday", "2026-12-24": None, "2026-12-25": "weekend", "2026-12-26": "weekend", "2026-12-28": "workday",
            "2026-12-31": None, "2027-01-01": "weekend", "2027-01-02": "weekend", "2027-01-06": "workday", "2027-01-07": None, "2026-11-28": None,
            "2026-11-29": "weekend", "2026-10-21": None, "2025-12-24": None, "2025-12-27": "weekend", "": None}
    check(r["days"] == want, f"the sheet of a day: {[(d, x, want[d]) for d, x in r['days'].items() if x != want[d]]}")
    for e in r["even"]:
        check(not e["early"] and not any(e["late"]) and not e["fast"], f"the even pace out of its windows or faster than the track lets it: {e}")
    k = r["pace"]
    check(all(0 <= x < 60 for x in k["off"]), f"a stop passed outside its minute, s after it began: {k['off']}")
    check(k["over"] == 0 and k["back"] == 0 and k["least"] >= 1, f"the paced drive over the limits or back: {k}")
    check(abs(r["area"] - 12) < 1e-4, f"half a 2 m box's faces: {r['area']} m2 for 12")
    P, draws, tris = r["parts"], len(r["parts"]), sum(x["tris"] for x in r["parts"].values())
    print(f"the model: {draws} draws, {tris:.0f} triangles, {P['christmas-lights']['n']} bulbs, the second in {r['ms']:.1f} ms")
    check(r["cars"] == 1 and r["kind"] == "simple" and r["name"] == ["5572"], f"one car of the built-in kind: {r['cars']}, {r['kind']}, {r['name']}")
    check(draws <= MOST_DRAWS and tris <= MOST_TRIANGLES, f"{draws} draws, {tris:.0f} triangles")
    check(abs(r["deck"] - 1.7) < 0.02, f"the body behind the cabin is {r['deck']:.2f} m high, not cut to the deck's wall")
    check(P["body"]["box"][4] > 2.9 and P["body"]["box"][2] < -6.9 and P["body"]["box"][5] > 6.9, f"the body's box: {P['body']['box']}")
    check(900 < P["christmas-lights"]["n"] < 2500, f"{P['christmas-lights']['n']} bulbs")
    for name in ("christmas-lights", "christmas-figures", "beacons"):
        b = P[name]["box"]
        check(b[0] > -1.75 and b[3] < 1.45 and b[2] > -7.2 and b[5] < 7.2 and b[1] > 0.3 and b[4] < 3.45, f"{name} off the car: {b}")
    check(P["christmas-figures"]["box"][4] > 3.0, "the towers stand over the deck")
    check(r["same"] and r["gone"] == 0, "the second car's geometries are the first's, and disposing one leaves them")


def city(browser, base, check, rides=RIDES, player=True):
    """The rides' brief facts by their names, the working day's with CITY's and what the page had fetched by then."""
    page, asked, errors, out = browser.new_context(viewport={"width": 1100, "height": 800}).new_page(), {}, [], {}
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: asked.__setitem__(r.url.split("?")[0].split("/", 3)[3], r))
    page.set_default_timeout(120000)
    if player:
        page.add_init_script(PLAYER)
    for name, day, more in rides:
        page.clock.set_fixed_time(f"{day}T12:00:00Z")
        if not out:
            page.goto(f"{base}/{URL}{more}")
        else:
            page.evaluate("(u) => cityPage.begin(u).then(() => null)", URL + more)
        page.wait_for_function("() => window.ride?.trams")
        out[name] = page.evaluate(BRIEF)
        if name in ("working", "weekend"):
            out[name]["over"] = page.evaluate(OVER)
        if name == "working":
            h, m = map(int, TIME.split(":"))
            out[name].update(page.evaluate(CITY, [h * 3600 + m * 60, FOR]))
        out[name]["bytes"] = {u: os.path.getsize(os.path.join(serve.ROOT, *u.split("/"))) for u in asked if "greasing" in u or "christmas" in u.lower()}
    check(not errors, f"page errors: {errors[:3]}")
    page.context.close()
    return out


def main():
    faulthandler.dump_traceback_later(900, exit=True)
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fails, base = [], f"http://127.0.0.1:{server.server_port}"

    def check(ok, what):
        if not ok:
            fails.append(what)
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            unit(browser.new_page(), base, check)
            gone = [f for f in ("tiles.json", "tram.gtfs.zip", "city.routes.json", "city.speeds.json", "city.depots.json", "city.stops.json", "city.rests.json", "city.limits.json")
                    if not os.path.exists(os.path.join(serve.ROOT, "data", f))]
            if gone:
                print(f"no data/{gone[0]}: python -I tools/snapshot.py data-fetch (the city's page skipped)")
            else:
                rides, driven = city(browser, base, check), city(browser, base, check, [("driven", "2027-01-04", "")], False)["driven"]
                off, on, seeded, again, weekend, picked = (rides[name] for name, _, _ in RIDES)
                print(json.dumps(on))
                print(json.dumps({k: {x: v[x] for x in ("vehicles", "works", "look", "kept")} for k, v in rides.items()}))
                check(off["works"] == 0 and off["status"] is None and off["bytes"] == {}, f"outside the season: {off}")
                check(on["works"] == 1 and on["vehicles"] == off["vehicles"] + 1, f"{on['vehicles']} vehicles in the season, {off['vehicles']} outside it, {on['works']} of them 5572")
                check(on["look"] == "2027-01-04" and on["status"] and on["status"]["sheet"] == "workday" and not on["status"]["assumed"], f"4 January's sheet: {on['look']}, {on['status']}")
                check(seeded["works"] == 0 and seeded["status"] is None and seeded["vehicles"] == off["vehicles"] and seeded["look"] < "2026-11", f"a seeded ride after it: {seeded}")
                check(again["works"] == 1 and again["kept"], f"an ordinary ride after the seeded one: {again}")
                check(weekend["works"] == 1 and not weekend["kept"] and weekend["status"] and weekend["status"]["sheet"] == "weekend", f"25 December: {weekend}")
                check(picked["works"] == 0 and picked["status"] is None and picked["look"] == "2026-10-23", f"a day picked on purpose: {picked}")
                check(driven["works"] == 0 and driven["status"] is None and driven["bytes"] == {} and driven["look"] < "2026-11", f"a page a program drives, on 4 January: {driven}")
                for r in (on, weekend):  # (the sheets' Florenc is the loop at Těšnov, where the timetable's line 7 waits too)
                    check(r["over"]["looks"] > 100 and not r["over"]["on"] and r["over"]["loop"] == 2, f"5572 on other waiting trams, or out of the loop's queue: {r['over']}")
                if on["works"]:
                    check(on["why"] is None and on["passes"] == 224 and not on["off"], f"its plan against the sheet: {on['why']}, {len(on['off'])} of {on['passes']} stops out of their minute: {on['off'][:5]}")
                    check(on["stands"] == 0, f"it stands {on['stands']} times on its way where the sheet has it pass")
                    kinds = [m[0] for m in on["moves"]]
                    check(kinds[0] == "out" and kinds[-1] == "in" and kinds.count("trip") == 9, f"its day: {kinds}")
                    check(set(on["bytes"]) == {"src/greasingCar.js", "src/greasingCarModel.js", "src/greasingWrap.js", "src/greasingRun.json", "src/christmasTram.js"}, f"fetched in the season: {on['bytes']}")
                    n = on["near"]
                    check(n, f"5572 is not within reach of ({AT[0]}, {AT[1]}) at {TIME} + {FOR} s: {on['text']}")
                    if n:
                        check(n["kind"] == "trip" and n["inWorld"] and n["model"] == 5572 and n["name"] == "5572" and n["wrong"] == 0, f"drawn on its route: {n}")
                        check(-1 <= n["late"] <= LATE, f"{n['late']:.0f} s behind its sheet")
                        check(on["seen"][-1][2] - on["seen"][0][2] > 100, "it hardly moved")
                    a, passed = on["ahead"], on["passed"]
                    check(passed["asked"] >= 1000 and passed["other"] >= 1 and passed["wrong"] == 0 and passed["differ"] == 0,
                          f"a tram 45 m ahead of it, on the pass it is on (#1438): {passed}")
                    check(a["asked"] >= 1000 and a["differ"] == 0 and "pass" not in a, f"whom it follows from the trams' kept places against the full search (#1438): {a}")
                    check(on["redRuns"] == 0, f"{on['redRuns']} heads passed at stop")
                    check(on["text"]["out"] and "Christmas greasing car 5572: drives, next " in on["text"]["text"] and "Christmas greasing car 5572: " in on["panel"], f"what F8 says: {on['text']}, {on['panel']!r}")
            browser.close()
    finally:
        server.shutdown()
    for f in fails:
        print("FAIL", f.encode("ascii", "backslashreplace").decode())
    print("the Christmas greasing car:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
