# SPDX-License-Identifier: AGPL-3.0-or-later
"""The track signs on the city's page (#1314, src/cityTrackSigns.js): python -P -E tools/test_city_track_signs.py
[--shots DIR] (its own server on a free port).

With the plates off (`gfx=nosigns`), opened before line 9's speed switch R07 (Kotlářka, edge 296, the way to the switch), no timetable's trams:
- the records are the city's files': every board of data/city.limits.json `signs`, a contact sign and a marker at every
  facing switch with a contact (data/city.placement.json `switches`), the plate, call and entry signal of every speed
  switch; with the radio (`radio=1`) a radio switch sign at each instead, and no marker;
- every record within NEAR m of the tram is drawn and none past AWAY m;
- R07's plate, call and entry signal are drawn, on the right of the way to the switch, the plate facing the tram;
- the route's distant signals are drawn (one at least here);
- the route's diagnostic boards are hidden, and shown after F8;
- the signs hang from the overhead line's spans (the user, 2026-12-14): of the boards at least HUNG_MIN of the records
  find a span (246 of 294 on 2026-12-28, 18 of them past the end of their edge; 236 of 289 on 2026-12-14: the rest
  have only an arm from the left, or a span on the side of the board
  that would mislead, or none near), and so do R07's plate and call; each one's rod ends on the rope the tiles draw (#1234).
As the page comes, with the plates (src/signPlates.js, #1521), at the same place with the radio and F8:
- the plates take over every board, contact or radio sign and number plate (none drawn one by one), every face is in the
  atlas, all of them take two draw calls at most, and no matrix of theirs is made again each frame (#908);
- the records are the files': the boards, and of data/city.plates.json (skipped where the build has none) the section
  insulators', the photographed and, with the radio, the receivers' signs; F8 marks those a rule or a photo put there;
- with the supports' switch (`gfx=supports`, #1234) the insulators' diamonds are here unless its models have one;
- R07's plate hangs ahead on the right as without the plates, each plate's rod ends on the rope the tiles draw, and the
  signs take fewer draw calls of a frame;
- what the page fetches for the plates alone (`fetched`: the files a fresh page asks for with them and not without, bytes
  as sent and as read; `all`: every file but the tiles' of the page without and with them, their number and bytes) is
  printed.
`--shots DIR`: a picture from the cab at R07's plate and at three boards (a restriction, a warning, a higher speed), and
at PLATES without and with the plates, with the signs' draw calls (none where the data has no sign near).
"""
import argparse
import faulthandler
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import Error as PlaywrightError, sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves tools/ out)
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
NEAR, AWAY = 300, 360          # (src/cityTrackSigns.js)
HUNG_MIN = 0.8                  # of the boards that hang from a span
R07 = (296, 122.0, -1)          # edge, m, the way: 15 m before R07's plate
SHOTS = {"r07-plate": R07, "board-restriction": (12, 1613.0, -1), "board-warning": (320, 1071.0, 1), "board-higher": (8, 2134.0, 1)}
# before the point restriction at Štvanice; the insulator over Krejcárek; the way out of the Královka loop
PLATES = {"stvanice": (1413, 474.0, 1), "krejcarek": (1716, 592.0, 1), "kralovka": (308, 30.0, 1)}
# the draw calls of a frame, whoever makes them
COUNT_CALLS = """(() => {
  const P = WebGL2RenderingContext.prototype;
  window.__calls = 0;
  for (const k of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced']) {
    const f = P[k];
    P[k] = function (...a) { window.__calls++; return f.apply(this, a); };
  }
})()"""
# the draw calls the signs take of a frame, and the frame's: the same page's, the tram paused, with their group and without
# (two loads of a page differ in their people and cars by more than the signs take)
OWN_CALLS = """async () => {
  const A = window.ride, G = A.trackSigns.group, was = A.paused, frame = () => new Promise((ok) => requestAnimationFrame(ok));
  // (a mean over 24 frames: some also draw the mirror)
  const mean = async () => { for (let i = 0; i < 4; i++) await frame(); const c = window.__calls; for (let i = 0; i < 24; i++) await frame(); return (window.__calls - c) / 24; };
  A.paused = true;
  const all = await mean();
  G.visible = false;
  const without = await mean();
  G.visible = true;
  A.paused = was;
  return { own: +(all - without).toFixed(1), frame: +all.toFixed(1) };
}"""
SIGNS = r"""() => {
  const A = window.ride, T = A.trackSigns, P = T.plates, q = A.ride.at(A.ride.s), h = A.ride.heading(A.ride.s, 3);
  const alone = [...T.drawn.values()].map((o) => o.userData.trackSign).filter((k) => ['board', 'contact', 'radio', 'plate'].includes(k));
  const r07 = P.recs.find((r) => r.key === 'speedSwitch:R07' && P.on.has(r)), dx = r07 ? r07.slot.x - q[0] : 0, dy = r07 ? r07.slot.y - q[1] : 0;
  // (each hung plate's rod against the rope the tiles draw there, m; those whose rope is known)
  const rods = [];
  for (const { slot } of P.on) {
    const rope = slot.hung && window.tileObjects.ropeOver(slot.x, slot.y);
    if (rope) rods.push(+(slot.z + slot.form[2] - rope).toFixed(3));
  }
  return { ...P.counts(), alone, rods, r07: r07 && { ahead: +(dx * h[0] + dy * h[1]).toFixed(1), right: +(dx * h[1] - dy * h[0]).toFixed(1), hung: r07.slot.hung } };
}"""

# the files the page has fetched that are not a tile's (those come by the window round the tram): [bytes sent, bytes read]
FETCHED = r"""() => Object.fromEntries(performance.getEntriesByType('resource').map((r) => [new URL(r.name), r])
  .filter(([u]) => !u.pathname.includes('/tiles/')).map(([u, r]) => [u.pathname, [r.transferSize, r.decodedBodySize]]))"""

# the plates' nodes whose world matrix a frame makes again (src/settle.js, as tools/test_sign_draws.py marks them)
STILL = r"""async () => {
  const seen = [], M = Math.PI * 1e-9, frame = () => new Promise((ok) => requestAnimationFrame(ok));
  window.ride.trackSigns.plates.group.traverse((o) => seen.push(o));
  await frame();
  for (const o of seen) o.matrixWorld.elements[3] = M; // (never read of an affine matrix, and 0 when made)
  for (let i = 0; i < 3; i++) await frame();
  const again = seen.filter((o) => o.matrixWorld.elements[3] !== M).length;
  for (const o of seen) o.matrixWorld.elements[3] = 0;
  return { nodes: seen.length, again };
}"""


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


def placed():
    """{rule: n} of data/city.plates.json, or None where the build has none."""
    path = os.path.join(ROOT, "data", "city.plates.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return {k: sum(v.values()) for k, v in json.load(f)["counts"].items()}


def open_at(page, base, at, radio=0, gfx="nosigns", some=True):
    e, m, d = at
    page.goto(f"{base}/?line=city&radio={radio}&trams=0&place={e},{m}&dir={d}" + (f"&gfx={gfx}" if gfx else ""), timeout=300000)
    page.wait_for_function("() => window.ride && window.ride.trackSigns", timeout=300000)
    # (the signs are looked for twice a second of the page's own steps; the frames run)
    page.wait_for_function("() => { const T = window.ride.trackSigns; return T.plates ? %s || T.plates.counts().calls > 0 : %s && (%s || Object.keys(T.counts().drawn).length > 0); }"
                           % ("false" if some else "true", "true" if "nosigns" in gfx else "false", "false" if some else "true"), timeout=120000)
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
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base, fails, out, warned = f"http://127.0.0.1:{server.server_port}", [], {}, []

    def check(ok, what):
        if not ok:
            fails.append(what)
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: warned.append(m.text) if m.type in ("warning", "error") else None)
            page.add_init_script(COUNT_CALLS)
            open_at(page, base, R07)
            r = out["contacts"] = page.evaluate(STATE)
            page.keyboard.press("F8")
            page.wait_for_timeout(1500)
            out["f8"] = page.evaluate("() => window.ride.trackSigns.counts()")
            open_at(page, base, R07, radio=1)
            out["radio"] = page.evaluate(STATE)
            out["callsWithout"] = page.evaluate(OWN_CALLS)
            open_at(page, base, R07, radio=1, gfx="")
            out["callsWith"] = page.evaluate(OWN_CALLS)
            page.keyboard.press("F8")
            page.wait_for_timeout(1500)
            out["signs"] = page.evaluate(SIGNS)
            out["still"] = page.evaluate(STILL)
            open_at(page, base, R07, gfx="")
            out["signsContacts"] = page.evaluate(SIGNS)
            open_at(page, base, R07, radio=1, gfx="supports")
            out["withSupports"] = page.evaluate("async () => ({ insulators: window.ride.trackSigns.plates.counts().records.insulator || 0, theirs: !!(await import('/src/supportModels.js')).DIM.diamond })")
            files = {}
            for gfx in ("nosigns", ""):  # (each in a context of its own: nothing kept from the other)
                ctx = browser.new_context(viewport={"width": 1280, "height": 720})
                fresh = ctx.new_page()
                open_at(fresh, base, R07, gfx=gfx)
                files[gfx] = fresh.evaluate(FETCHED)
                ctx.close()
            own = {k: v for k, v in files[""].items() if k not in files["nosigns"]}
            out["fetched"] = {"files": own, "sent": sum(v[0] for v in own.values()), "read": sum(v[1] for v in own.values()),
                              "all": {gfx or "signs": [len(f), sum(v[0] for v in f.values()), sum(v[1] for v in f.values())] for gfx, f in files.items()}}
            if args.shots:
                os.makedirs(args.shots, exist_ok=True)
                for name, at in SHOTS.items():
                    open_at(page, base, at)
                    page.screenshot(path=os.path.join(args.shots, f"{name}.png"))
                for name, at in PLATES.items():
                    for gfx in ("nosigns", ""):
                        open_at(page, base, at, radio=1, gfx=gfx, some=False)
                        page.wait_for_timeout(8000)    # (the tiles round the place)
                        page.screenshot(path=os.path.join(args.shots, f"plates-{name}-{gfx or 'plates'}.png"))
                        out[f"{name} {gfx or 'plates'}"] = page.evaluate(OWN_CALLS)
            browser.close()
            check(not errors, f"page errors: {errors[:3]}")
    except PlaywrightError:
        print("the page's last warnings:", *warned[-10:], sep="\n  ")
        raise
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
    sg, sc, files = out["signs"], out["signsContacts"], placed()
    check(not sg["alone"] and not sc["alone"], f"with the plates no sign is drawn one by one: {sg['alone'][:5]} {sc['alone'][:5]}")
    check(not sg["missing"] and not sc["missing"], f"every face is in the atlas: {sg['missing']} {sc['missing']}")
    check(0 < sg["calls"] <= 2 and 0 < sc["calls"] <= 2, f"the plates' draw calls: {sg['calls']}, {sc['calls']}")
    check(out["still"]["nodes"] > 1 and out["still"]["again"] == 0, f"the plates stand: their matrices made again in a frame: {out['still']}")
    check(0 < out["callsWith"]["own"] < out["callsWithout"]["own"], f"the signs' draw calls of a frame: {out['callsWithout']} without the plates, {out['callsWith']} with them")
    for name, x in (("radio", sg), ("contacts", sc)):
        n, e = x["records"], x["r07"]
        check(e is not None and e["hung"] and e["ahead"] > 0 and 0.5 < e["right"] < 4, f"R07's plate with the plates on ({name}): {e}")
        check(n.get("plate") == speed, f"the number plates ({name}): {n}")
        check(x["rods"] and max(map(abs, x["rods"])) < 0.02, f"hung plates' rods against the ropes they hang from ({name}), m: {x['rods']}")
        if files:
            check(n.get("board", 0) + n.get("photo", 0) == boards + files["photo"] and n.get("insulator") == files["insulator"], f"the boards and the placed signs ({name}): {n}, the files {boards} and {files}")
    check(sc["records"].get("contact") == contacts and "receiver" not in sc["records"], f"the contact signs without the radio: {sc['records']}")
    if files:
        check(sg["records"].get("receiver") == files["receiver"] and "radio" not in sg["records"], f"the receivers with the radio: {sg['records']}, the file {files}")
        check(sg["marks"] > 0, f"F8's marks: {sg['marks']}")
        ws = out["withSupports"]
        check(ws["insulators"] == (0 if ws["theirs"] else files["insulator"]), f"the insulators' diamonds with the supports' switch, theirs or these: {ws}")
    else:
        print("(data/city.plates.json not built: the insulators and receivers not checked; python -P -E tools/track_plates.py)")
    check("/src/signPlates.js" in out["fetched"]["files"], f"the plates' own files: {out['fetched']}")
    for f in fails:
        print("FAIL", f)
    print("the city's track signs:", "OK" if not fails else f"{len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
