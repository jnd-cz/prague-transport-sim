# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track signs on the city's page (#1314, src/cityTrackSigns.js): python -P -E tools/test_city_track_signs.py
[--shots DIR] (its own server on a free port).

Opened before line 9's speed switch R07 (Kotlářka, edge 296, the way to the switch), no timetable's trams:
- the records are the city's files': every board of data/city.limits.json `signs`, a contact sign and a marker at every
  facing switch with a contact (data/city.placement.json `switches`), the plate, call and entry signal of every speed
  switch; with the radio (`radio=1`) a radio switch sign at each instead, and no marker;
- every record within NEAR m of the tram is drawn and none past AWAY m;
- R07's plate, call and entry signal are drawn, on the right of the way to the switch, the plate facing the tram;
- the route's distant signals are drawn (one at least here);
- the route's diagnostic boards are hidden, and shown after F8;
- the signs hang from the overhead line's spans (the user, 2026-12-14): of the boards at least HUNG_MIN of the records
  find a span (236 of 289 on 2026-12-14: the rest have only an arm from the left, or a span on the side of the board
  that would mislead, or none near), and so do R07's plate and call; each one's rod ends on the rope the tiles draw (#1234).
`--shots DIR`: a picture from the cab at R07's plate and at three boards (a restriction, a warning, a higher speed).
"""
import argparse
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
NEAR, AWAY = 300, 360          # (src/cityTrackSigns.js)
HUNG_MIN = 0.8                  # of the boards that hang from a span
R07 = (296, 122.0, -1)          # edge, m, the way: 15 m before R07's plate
SHOTS = {"r07-plate": R07, "board-restriction": (12, 1613.0, -1), "board-warning": (320, 1071.0, 1), "board-higher": (8, 2134.0, 1)}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except (ConnectionError, OSError):
            pass


# what is drawn against the records, near and far; R07's elements and where they stand from the tram
STATE = r"""() => {
  const A = window.ride, T = A.trackSigns, q = A.ride.at(A.ride.s);
  const near = T.recs.filter((r) => Math.hypot(r.x - q[0], r.y - q[1]) <= NEAR - 5);
  const far = [...T.drawn.keys()].map((id) => T.recs.find((r) => r.id === id)).filter((r) => Math.hypot(r.x - q[0], r.y - q[1]) > AWAY);
  const h = A.ride.heading(A.ride.s, 3), el = {};
  for (const [id, o] of T.drawn) {
    const k = o.userData.trackSign;
    if (!['plate', 'call', 'entry'].includes(k)) continue;
    const dx = o.position.x - q[0], dy = -o.position.z - q[1];
    // (ahead along the tram's heading, and right of it; the face's heading against the tram's)
    el[k] = { ahead: +(dx * h[0] + dy * h[1]).toFixed(1), right: +(dx * h[1] - dy * h[0]).toFixed(1),
      facing: +Math.cos(o.rotation.y - Math.atan2(-h[0], h[1])).toFixed(2) };
  }
  const hungEl = {};
  for (const o of T.drawn.values()) if (['plate', 'call'].includes(o.userData.trackSign)) hungEl[o.userData.trackSign] = !!o.userData.hung;
  // (each hung sign's rod against the rope the tiles draw there, m; those whose rope is known)
  const rods = [];
  for (const o of T.drawn.values()) {
    const rope = o.userData.hung && window.tileObjects.ropeOver(o.position.x, -o.position.z);
    if (rope) rods.push(+(o.position.y + o.userData.boardTop + o.userData.rod - rope).toFixed(3));
  }
  return { ...T.counts(), rods, spanned: T.spanned(), hungEl, near: near.length, missing: near.filter((r) => !T.drawn.has(r.id)).map((r) => r.id).slice(0, 5), far: far.length, el };
}""".replace("NEAR", str(NEAR)).replace("AWAY", str(AWAY))


def records():
    with open(os.path.join(ROOT, "data", "city.limits.json"), encoding="utf-8") as f:
        boards = len(json.load(f).get("signs") or ())
    with open(os.path.join(ROOT, "data", "city.placement.json"), encoding="utf-8") as f:
        sw = json.load(f).get("switches") or ()
    return boards, sum(1 for r in sw if r.get("contact")), sum(1 for r in sw if r.get("speed"))


def open_at(page, base, at, radio=0):
    e, m, d = at
    page.goto(f"{base}/?line=city&radio={radio}&trams=0&place={e},{m}&dir={d}", timeout=300000)
    page.wait_for_function("() => window.ride && window.ride.trackSigns", timeout=300000)
    # (the signs are looked for twice a second of the page's own steps; the frames run)
    page.wait_for_function("() => Object.keys(window.ride.trackSigns.counts().drawn).length > 0", timeout=120000)
    page.wait_for_timeout(1500)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--shots", help="a folder for the pictures")
    args = ap.parse_args()
    for f in ("city.limits.json", "city.placement.json", "city.speeds.json"):
        if not os.path.exists(os.path.join(ROOT, "data", f)):
            print(f"(skipped: no data/{f}; python -I tools/snapshot.py data-fetch)")
            return 0
    boards, contacts, speed = records()
    faulthandler.dump_traceback_later(1200, exit=True)  # the whole test: page.evaluate has no time limit
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base, fails, out = f"http://127.0.0.1:{server.server_port}", [], {}

    def check(ok, what):
        if not ok:
            fails.append(what)
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            open_at(page, base, R07)
            r = out["contacts"] = page.evaluate(STATE)
            page.keyboard.press("F8")
            page.wait_for_timeout(1500)
            out["f8"] = page.evaluate("() => window.ride.trackSigns.counts()")
            open_at(page, base, R07, radio=1)
            out["radio"] = page.evaluate(STATE)
            if args.shots:
                os.makedirs(args.shots, exist_ok=True)
                for name, at in SHOTS.items():
                    open_at(page, base, at)
                    page.screenshot(path=os.path.join(args.shots, f"{name}.png"))
            browser.close()
            check(not errors, f"page errors: {errors[:3]}")
    finally:
        server.shutdown()
    print(json.dumps(out, ensure_ascii=False))
    r, f8, rr = out["contacts"], out["f8"], out["radio"]
    want = {"board": boards, "contact": contacts, "marker": contacts, "plate": speed, "call": speed, "entry": speed}
    check(r["records"] == want, f"the records: {r['records']}, the city's files {want}")
    check(r["near"] > 0 and not r["missing"] and r["far"] == 0, f"drawn near the tram: {r['near']} within {NEAR} m, not drawn {r['missing']}; {r['far']} drawn past {AWAY} m")
    for k in ("plate", "call", "entry"):
        e = r["el"].get(k)
        check(e is not None and e["ahead"] > 0 and 0.5 < e["right"] < 4 and e["facing"] > 0.9, f"R07's {k} ahead on the right, facing the tram: {e}")
    b = r["spanned"].get("board", [0, 1])
    check(b[0] >= HUNG_MIN * b[1], f"boards hung from a span: {b[0]} of {b[1]}")
    check(r["hungEl"] == {"plate": True, "call": True}, f"R07's plate and call hung from a span: {r['hungEl']}")
    check(r["rods"] and max(map(abs, r["rods"])) < 0.02, f"hung signs' rods against the ropes they hang from, m: {r['rods']}")
    check(r["distants"] >= 1, f"the route's distant signals: {r['distants']}")
    check(r["diagnostic"] > 0 and not r["diagShown"] and f8["diagShown"], f"the diagnostic boards: {r['diagnostic']}, shown {r['diagShown']}, after F8 {f8['diagShown']}")
    radios = rr["records"].get("radio", 0)
    check(rr["records"].get("marker", 0) == 0 and radios >= contacts, f"with the radio: {radios} radio signs, {rr['records'].get('marker', 0)} markers (switches with a contact: {contacts})")
    for f in fails:
        print("FAIL", f)
    print("the city's track signs:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
