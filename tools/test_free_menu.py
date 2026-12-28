# SPDX-License-Identifier: AGPL-3.0-or-later
"""The free ride from the game's menu (#1146; src/freeMenu.js, src/ridePlan.js, src/rideGuide.js, src/cityDrive.js):
python -P -E tools/test_free_menu.py
(tools/serve.py's handler on a free port; needs data/ with the city's files and line 37's).

- The menu, at a phone's and a desktop's width: "Free ride" in the line's list shows its form and hides the line's
  own controls; a start stop found by its name without its diacritics, its platforms named by the stops after them;
  an end stop's way (km, facing switches) or, from a platform past which only a track's end lies, why there is none.
  Nothing wider than the screen. The choice kept: the page loaded again shows it.
- Three start stops, both directions each: the ride opens with the tram's front at the platform's stop sign, on its
  edge and facing the way trams pass it.
- An end stop across a junction: its way on the minimap, before each facing switch the side to take on the desk's
  chip and the ride's line and whether the switch lies so; the switches set as the way needs, the tram arrives.
- A wrong turn: the switch thrown against the way, the tram past it on the other leg, a new way from there.
- Tab at a junction's corner (two switches within src/freeRide.js GROUP m on the timetable's tracks): each press the
  corner's next way out, left, straight, right, every switch of it set together; so too at a loop no timetable route
  runs on (Spojovací); in a depot one switch at a time.
- The ride's "Back to menu": the menu over the ride with the free ride and its stops picked, no page loaded (#1202).
- The radio, the menu's default since #1202 (the rides above ask for Tab and the contacts, `&radio=0`): driven along
  the way with no Tab, each switch lies so as the tram reaches it, the one against the way thrown by radio, the desk's
  chip saying "IRC", no contact worked.
"""
import faulthandler
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

LINE = "37"  # (the menu is the line page's: its world behind it)
SIZES = {"phone": ((390, 844), True), "desktop": ((1280, 720), False)}
# three start stops, both directions each (platform ids of data/city.placement.json)
STARTS = {"Anděl": ["U1040Z1P", "U1040Z2P"], "Malostranská": ["U360Z1P", "U360Z2P"], "Palmovka": ["U529Z1P", "U529Z2P"]}
JUNCTION = ("U360Z2P", "Čechův most")     # 0.68 km over 2 facing switches, one lying against the way
WRONG = ("U1040Z1P", "Karlovo náměstí")  # 1.27 km over 4
NO_WAY = ("Libuš", "U533Z4P", "Anděl")    # the stub terminus beyond it: no way without reversing
CORNER = "U1040Z1P"                      # Anděl A: a corner of two switches 1 m ahead, left / straight / right
DEPOT = ((-5944.37, -1423.54), -1)       # Vozovna Motol's yard, 40 m before a switch with another 25 m behind its leg
LOOP = ((5572.48, -277.64), 1)           # Spojovací, 40 m before the loop's switch, its second 16.4 m on (no timetable route)
SHOTS = os.path.join(serve.ROOT, "reports", "free-menu")
SETTLED = "() => window.ride && (!window.tileObjects || window.tileObjects.settled)"
# the ride's line: within the screen, and over no touch button and not under the mirror
BOX = """() => {
  const r = document.getElementById('rideBox').getBoundingClientRect();
  const hit = (q) => q.width > 0 && q.left < r.right && q.right > r.left && q.top < r.bottom && q.bottom > r.top;
  const els = [...document.querySelectorAll('#touch button, #touch [data-k]'), document.getElementById('mirror')].filter((e) => e && e.offsetParent !== null);
  return { box: [r.left, r.top, r.right, r.bottom], w: innerWidth, in: r.left >= 0 && r.right <= innerWidth + 0.5 && r.top >= 0,
    over: els.filter((e) => hit(e.getBoundingClientRect())).map((e) => e.id || e.dataset.k || e.textContent), text: document.getElementById('rideBox').textContent };
}"""
# (the ride's line shows with the F8 overlay only, #1261: hidden without it, its place read with it on; the way's end stop
# and its length on the top bar's trip box instead)
F8_BOX = """async () => {
  const box = document.getElementById('rideBox'), hidden = box.classList.contains('hidden'), O = window.ride.overlay;
  const frame = () => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  if (!O.on) O.toggle();
  await frame();
  const shown = !box.classList.contains('hidden');
  O.toggle();
  await frame();
  return { hidden, shown, after: box.classList.contains('hidden'), trip: document.querySelector('#trip .dir').textContent,
    sub: document.querySelector('#trip .sub').textContent };
}"""
MENU = "() => !document.getElementById('menu').classList.contains('hidden') && document.getElementById('selLine').options.length > 1"
PLAN = "() => window.freeRide && window.freeRide.plan"


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


# the menu's form as it stands
FORM = """() => {
  const $ = (id) => document.getElementById(id), shown = (el) => !!el && !el.hidden && el.getClientRects().length > 0;
  const box = (el) => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  return { line: $('selLine').value, free: shown($('freeBox')), stop: shown($('selStop')), trip: shown($('selTrip')), pick: shown($('pickBox')),
    from: $('freeFrom').value, to: $('freeTo').value, dirs: [...$('freeDir').options].map((o) => [o.value, o.text]), dir: $('freeDir').value,
    way: $('freeWay').textContent, bad: $('freeWay').classList.contains('bad'), start: !$('btnStart').disabled && shown($('btnStart')),
    list: [...$('freeFromList').children, ...$('freeToList').children].map((b) => b.textContent),
    lists: [$('freeFromList'), $('freeToList')].filter(shown).map(box), wide: document.documentElement.scrollWidth - innerWidth,
    card: box($('menuCard')), w: innerWidth };
}"""

# the ride as it opened: the front at the platform's stop sign, facing its way
OPENED = """() => {
  const A = window.ride, R = A.ride, o = A.opened, g = R.graph;
  const f = R.at(R.s), h = R.heading(R.s - 2);
  return { from: o.from, to: o.to, way: o.way, edge: R.place.edge, front: f, tram: A.tram.length, s: R.s, heading: h, platform: A.platform,
    sign: A.platform ? g.pointAlong(A.platform.edge, 0, A.platform.off) : null,
    // (the edge's own direction at the platform, times the way trams pass it)
    along: A.platform ? (() => { const a = g.pointAlong(A.platform.edge, 0, Math.max(0, A.platform.off - 2)), b = g.pointAlong(A.platform.edge, 0, A.platform.off + 2), l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      return [(b[0] - a[0]) / l * A.platform.dir, (b[1] - a[1]) / l * A.platform.dir]; })() : null };
}"""

# Tab at the switch ahead, once per way out of its corner: the way the switches lie in, its name, every switch of it set
TABS = """() => {
  const A = window.ride, R = A.ride, g = R.graph;
  A.paused = true;
  const tab = () => { window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', code: 'Tab', bubbles: true })); window.dispatchEvent(new KeyboardEvent('keyup', { key: 'Tab', code: 'Tab', bubbles: true })); };
  const n0 = R.nextSwitch(80);
  const others = (n) => [...g.switches.values()].filter((w) => w !== n.sw && n.sw.legs.some((y) => g.length[y >> 1] < 30 && g.switchAt(y ^ 1) === w));
  const near = others(n0), sets0 = near.map((w) => w.set);
  const out = { dist: n0.dist, corner: n0.corner, ways: n0.paths.map((q) => q.name), legs: n0.legs.length, at0: n0.at, near: near.length, presses: [] };
  for (let i = 0; i < n0.paths.length; i++) {
    tab();
    const n = R.nextSwitch(80), q = n.paths[n.at];
    out.presses.push({ at: n.at, name: q.name, steps: q.steps.length, set: q.steps.every(([w, leg]) => w.set === leg),
      follows: q.steps.every(([w, leg]) => R.route.pieces.find((p, j) => j >= n.piece && p.facing === w)?.leg === leg),
      chip: A.game.nextSwitch().curSide, nearMoved: near.filter((w, k) => w.set !== sets0[k]).length });
  }
  return out;
}"""

# drive the way: at each facing switch on it what the desk and the ride's line say, the switch set as the way needs
# (as the player would by Tab), on to the end stop
DRIVE = """async ({ wrong }) => {
  const A = window.ride, R = A.ride, T = A.tram, G = A.guide, game = A.game;
  A.paused = true;
  // (driven as a driver drives, #1257: on the drive lever up to the limit under the tram and the lower one ahead, braking
  // for it in time, so never over a curve's or a switch's derailment margin; `top` km/h at most)
  const keep = (top = 99) => {
    const G = A.game, nx = G.nextLimitChange(), lim = Math.min(top, G.currentLimit) / 3.6;
    const ok = nx ? Math.min(lim, Math.sqrt((nx.v / 3.6) ** 2 + 2 * 0.5 * nx.d)) : lim;
    T.eq.setLever(T.v > ok ? -5 : T.v < ok - 0.8 ? 5 : 0);
  };
  A.contacts = false; // (Tab alone sets the switches here: the contacts' rule has src/cityDrive.js's own test)
  const frames = async (n = 2) => { for (let i = 0; i < n; i++) await new Promise((ok) => requestAnimationFrame(ok)); await new Promise((ok) => setTimeout(ok, 60)); };
  const out = { way: G.way && { length: G.way.length, switches: G.way.switches }, coarse: G.coarse?.length ?? 0, seen: [], msgs: [], plans0: G.plans };
  await frames(3);
  out.minimap = { layerWay: A.hud.layer?.way === G.coarse, box: document.getElementById('rideBox').textContent };
  const done = new Set();
  let thrownWrong = null;
  for (let i = 0; i < 12000 && !G.arrived; i++) {
    const sw = game.nextSwitch();
    if (sw && sw.need >= 0 && sw.s - R.s < 70 && !done.has(sw.s)) {
      done.add(sw.s);
      game.update(0, {}); // (no time passes: the chips read the state as it is)
      await frames(2);
      const chip = [...document.querySelectorAll('#assist .chip')].map((c) => [c.textContent, c.className]).find((c) => /Switch|Výhybka/.test(c[0])) || null;
      const rec = { d: sw.s - R.s, side: sw.sideNeed, lies: sw.need === sw.set, legs: sw.legs, chip, box: document.getElementById('rideBox').textContent };
      if (wrong && thrownWrong === null) {
        // (thrown against the way: a way out of the corner whose first leg is not the way's; the tram takes it)
        const n = R.nextSwitch(80), other = n.paths.findIndex((q) => q.steps[0][1] !== n.paths[sw.need].steps[0][1]);
        rec.thrown = n.at === other || R.throwNext(other);
        thrownWrong = { s: sw.s, leg: n.paths[other].steps[0][1] >> 1, took: R.route.pieces[n.piece + 1].entry === n.paths[other].steps[0][1] };
      } else if (!rec.lies) {
        const before = R.nextSwitch(80).set;
        R.throwNext(sw.need);
        rec.set = R.nextSwitch(80)?.set !== before;
      }
      await frames(1);
      rec.after = game.nextSwitch()?.need === game.nextSwitch()?.set;
      out.seen.push(rec);
    }
    keep(32); // (30 km/h or so, under every limit)
    A.step(0.05);
    for (const m of game.messages) if (!out.msgs.includes(m.text)) out.msgs.push(m.text);
    if (thrownWrong && R.s > thrownWrong.s + 30 && !out.wrong) {
      out.wrong = { on: R.place.edge, leg: thrownWrong.leg, took: thrownWrong.took, plans: G.plans, way: G.way && { length: G.way.length, first: G.way.pieces[0][0] }, why: G.why, edge: G.here().edge };
      break;
    }
  }
  T.eq.setLever(-5);
  A.step(0.05, 200);
  await frames(3);
  out.arrived = G.arrived;
  out.left = G.left;
  out.end = document.getElementById('rideBox').textContent;
  out.shown = [...document.querySelectorAll('#msgs div')].map((d) => d.textContent);
  return out;
}"""

# the same way with the radio on (the menu's default, #1202): no Tab, each switch on the way as the tram reaches it,
# the ride's throws counted from its start (the radio's alone: no Tab here; the first may lie within its reach of the
# start stop), the desk's chip at the first, the contacts passed
RADIO = """async () => {
  const A = window.ride, R = A.ride, T = A.tram, G = A.guide, game = A.game;
  A.paused = true;
  // (driven as a driver drives, #1257: on the drive lever up to the limit under the tram and the lower one ahead, braking
  // for it in time, so never over a curve's or a switch's derailment margin; `top` km/h at most)
  const keep = (top = 99) => {
    const G = A.game, nx = G.nextLimitChange(), lim = Math.min(top, G.currentLimit) / 3.6;
    const ok = nx ? Math.min(lim, Math.sqrt((nx.v / 3.6) ** 2 + 2 * 0.5 * nx.d)) : lim;
    T.eq.setLever(T.v > ok ? -5 : T.v < ok - 0.8 ? 5 : 0);
  };
  const frames = async (n = 2) => { for (let i = 0; i < n; i++) await new Promise((ok) => requestAnimationFrame(ok)); await new Promise((ok) => setTimeout(ok, 60)); };
  const out = { irc: game.opts.autoIrc, seen: [], radio: 0, chip: null, worked: A.worked.length };
  const done = new Set();
  for (let i = 0; i < 12000 && !G.arrived; i++) {
    const sw = game.nextSwitch();
    if (sw && sw.need >= 0 && out.chip === null && sw.s - R.s < 60) {
      await frames(2);
      out.chip = [...document.querySelectorAll('#assist .chip')].map((c) => c.textContent).find((c) => /Switch|Výhybka/.test(c)) ?? '';
    }
    if (sw && sw.need >= 0 && sw.s - R.s < 3 && !done.has(sw.s)) {
      done.add(sw.s);
      out.seen.push({ d: +(sw.s - R.s).toFixed(1), lies: sw.need === sw.set, auto: sw.auto, contact: game.nextContact() });
    }
    keep(32);
    A.step(0.05);
  }
  T.eq.setLever(-5);
  A.step(0.05, 200);
  out.arrived = G.arrived;
  out.worked = A.worked.length - out.worked;
  out.radio = R.thrown;
  return out;
}"""


def main():
    faulthandler.dump_traceback_later(1500, exit=True)
    if not os.path.exists(os.path.join(serve.ROOT, "data", "tiles.json")) or not os.path.exists(os.path.join(serve.ROOT, "data", f"line{LINE}.json")):
        print("no data/tiles.json or line file: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    os.makedirs(SHOTS, exist_ok=True)
    server = serve.Server(('127.0.0.1', 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    fails = []

    def check(ok, what):
        print(("ok    " if ok else "FAIL  ") + what, flush=True)
        if not ok:
            fails.append(what)

    with sync_playwright() as p:
        browser = gpu.launch(p)[0]

        def context(size, lang="en"):
            (w, h), touch = SIZES[size]
            ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=touch, has_touch=touch, locale="cs-CZ" if lang == "cs" else "en-GB")
            ctx.add_init_script("try { localStorage.setItem('tram.lang', 'en'); } catch {}")
            page = ctx.new_page()
            page.errors = []
            page.on("pageerror", lambda e: page.errors.append(str(e)))
            return ctx, page

        def pick(page, field, text, enter=True):
            page.fill(f"#{field}", "")
            page.click(f"#{field}")
            page.type(f"#{field}", text)
            listed = page.evaluate(FORM)["list"]
            if enter:
                page.press(f"#{field}", "Enter")
            return listed

        def ride_opened(page, what):
            page.wait_for_function("() => window.ride && window.ride.opened", timeout=180000)
            return page.evaluate(OPENED)

        # ---------------------------------------------------------------- the menu at each width
        for size in SIZES:
            ctx, page = context(size)
            page.goto(f"{base}/?line={LINE}&obstacles=off", timeout=240000)
            page.wait_for_function(MENU, timeout=240000)
            page.select_option("#selLine", "city")
            page.wait_for_function(PLAN, timeout=60000)
            f = page.evaluate(FORM)
            # (the run picker stays on top in both modes: the city mode first, the user, 2026-12-10, #1185)
            check(f["free"] and not f["stop"] and not f["trip"] and f["pick"], f"{size}: the free ride's form and the run picker shown, the line's own hidden: {f}")
            listed = pick(page, "freeFrom", "andel", enter=False)
            check(listed[:1] == ["Anděl"], f"{size}: 'andel' finds Anděl first: {listed}")
            f = page.evaluate(FORM)
            check(f["wide"] <= 0 and all(b[0] >= -0.5 and b[2] <= f["w"] + 0.5 for b in f["lists"]), f"{size}: the names found within the screen: {f['lists']}, wider by {f['wide']}")
            page.screenshot(path=os.path.join(SHOTS, f"menu-search-{size}.png"))
            page.press("#freeFrom", "Enter")
            f = page.evaluate(FORM)
            check(f["from"] == "Anděl" and len(f["dirs"]) == 4 and all("→" in d[1] for d in f["dirs"]), f"{size}: Anděl's four platforms by their next stops: {f['dirs']}")
            check("No end stop" in f["way"] and f["start"], f"{size}: no end stop, Start ready: {f['way']!r}")
            page.select_option("#freeDir", "U1040Z1P")
            pick(page, "freeTo", "karlovo nam")
            f = page.evaluate(FORM)
            check(f["to"] == "Karlovo náměstí" and "km over" in f["way"] and not f["bad"], f"{size}: the way to Karlovo náměstí: {f['way']!r}")
            page.screenshot(path=os.path.join(SHOTS, f"menu-way-{size}.png"))
            # (no way: from a platform with only a track's end beyond it)
            pick(page, "freeFrom", NO_WAY[0])
            page.select_option("#freeDir", NO_WAY[1])
            pick(page, "freeTo", NO_WAY[2])
            f = page.evaluate(FORM)
            check(f["bad"] and "reversing" in f["way"], f"{size}: from {NO_WAY[0]} {NO_WAY[1]} to {NO_WAY[2]}, no way and why: {f['way']!r}")
            check(f["wide"] <= 0 and f["card"][2] <= f["w"] + 0.5, f"{size}: the menu within the screen: wider by {f['wide']}, card {f['card']}")
            page.screenshot(path=os.path.join(SHOTS, f"menu-noway-{size}.png"))
            # the choice kept: the page again
            pick(page, "freeFrom", "Malostranská")
            page.select_option("#freeDir", JUNCTION[0])
            pick(page, "freeTo", JUNCTION[1])
            page.reload(timeout=240000)
            page.wait_for_function(MENU, timeout=240000)
            page.wait_for_function(PLAN, timeout=60000)
            f = page.evaluate(FORM)
            check(f["line"] == "city" and f["free"] and f["from"] == "Malostranská" and f["dir"] == JUNCTION[0] and f["to"] == JUNCTION[1],
                  f"{size}: kept for the next visit: {f['line']}, {f['from']}, {f['dir']}, {f['to']}")
            check(not page.errors, f"{size}: the menu's page errors: {page.errors[:3]}")
            if size == "desktop":
                # Start: the ride at the junction's start, guided to its end stop (its switches by Tab: the radio, the
                # menu's default since #1202, unticked and kept for the ride's page; RADIO below has it)
                page.evaluate("() => { const b = document.getElementById('optAutoSwitch'); b.checked = false; b.dispatchEvent(new Event('change')); }")
                page.click("#btnStart")
                o = ride_opened(page, "the junction")
                page.wait_for_function(SETTLED, timeout=120000)
                page.wait_for_timeout(1000)
                f8 = page.evaluate(F8_BOX)
                check(f8["hidden"] and f8["after"] and JUNCTION[1] in f8["trip"] and f8["sub"].endswith(" km"),
                      f"desktop: the ride's line hidden without F8, the way's end stop and length on the top bar: {f8}")
                page.evaluate("() => window.ride.overlay.toggle()")
                page.wait_for_timeout(300)
                b = page.evaluate(BOX)
                page.evaluate("() => window.ride.overlay.toggle()")
                check(f8["shown"] and b["in"] and not b["over"], f"desktop: the ride's line (F8) within the screen, over nothing: {b}")
                check(o["from"] and o["from"]["id"] == JUNCTION[0] and o["to"] == JUNCTION[1] and o["way"] and o["way"].get("switches", 0) >= 2,
                      f"Start opens the ride at {JUNCTION[0]}, guided to {JUNCTION[1]}: {o['from']}, {o['way']}")
                page.screenshot(path=os.path.join(SHOTS, "ride-junction-desktop.png"))
                r = page.evaluate(DRIVE, {"wrong": False})
                check(r["minimap"]["layerWay"] and r["coarse"] > 10, f"the way on the minimap: {r['minimap']['layerWay']}, {r['coarse']} points")
                check(len(r["seen"]) >= 2, f"each facing switch on the way met: {len(r['seen'])} of {r['way']}")
                for s in r["seen"]:
                    chip_ok = s["chip"] and ("bad" not in s["chip"][1]) == s["lies"]
                    check(s["side"] in ("left", "right", "straight") and f"take it {s['side']}" in s["box"] and ("it lies so" in s["box"]) == s["lies"] and chip_ok,
                          f"the switch {s['d']:.0f} m ahead: side {s['side']}, lies so {s['lies']}; the chip {s['chip']}; the line {s['box']!r}")
                    check(s["after"], f"the switch set as the way needs: {s}")
                check(any(not s["lies"] for s in r["seen"]), "a switch on the way lay against it (the chip's other state seen)")
                check(r["arrived"] and any("You are at Čechův most" in m for m in r["msgs"]), f"arrived at {JUNCTION[1]}: {r['arrived']}, left {r['left']:.0f} m, {r['msgs']}")
                # the ride's "Back to menu": the menu over the ride with the free ride picked, no page loaded (#1202),
                # whatever line game was kept
                page.evaluate(f"() => {{ localStorage.setItem('tram.line', '{LINE}'); window.__mark = 1; }}")
                page.evaluate("() => document.getElementById('btnToMenu').click()")
                page.wait_for_function(MENU, timeout=240000)
                page.wait_for_function(PLAN, timeout=60000)
                f = page.evaluate(FORM)
                check(f["free"] and f["from"] == "Malostranská" and f["to"] == JUNCTION[1] and page.evaluate("window.__mark === 1"),
                      f"Back to menu: the free ride picked, no page loaded: {f['line']}, {f['from']}, {f['to']}")
                check(not page.errors, f"the ride's page errors: {page.errors[:3]}")
            ctx.close()

        # ---------------------------------------------------------------- three start stops, both directions
        ctx, page = context("desktop")
        for name, ids in STARTS.items():
            heads = []
            for pid in ids:
                page.goto(f"{base}/?line=city&obstacles=off&radio=0&from={pid}&trams=0", timeout=180000)
                o = ride_opened(page, pid)
                d = ((o["front"][0] - o["sign"][0]) ** 2 + (o["front"][1] - o["sign"][1]) ** 2) ** 0.5
                dot = o["heading"][0] * o["along"][0] + o["heading"][1] * o["along"][1]
                check(o["from"]["id"] == pid and o["edge"] == o["platform"]["edge"] and d < 1.0 and dot > 0.9 and o["s"] >= o["tram"],
                      f"{name} {o['from']['code']} ({pid}): front {d:.2f} m from the stop sign on edge {o['edge']}, facing its way ({dot:.2f}), "
                      f"{o['s']:.1f} m of track behind for the tram's {o['tram']:.1f}")
                heads.append(o["heading"])
                check(not page.errors, f"{name} {pid}: page errors {page.errors[:3]}")
            check(heads[0][0] * heads[1][0] + heads[0][1] * heads[1][1] < 0, f"{name}: its two platforms face opposite ways: {heads}")
        # ---------------------------------------------------------------- a wrong turn: a new way
        page.goto(f"{base}/?line=city&obstacles=off&radio=0&from={WRONG[0]}&to={WRONG[1]}&trams=0", timeout=180000)
        ride_opened(page, "the wrong turn")
        r = page.evaluate(DRIVE, {"wrong": True})
        w = r.get("wrong")
        check(w and w["took"] and w["plans"] > r["plans0"] and (w["way"] or w["why"]) and w["edge"] == w["on"],
              f"the switch thrown against the way, the tram on its other leg, a new way from there: {w}")
        # ---------------------------------------------------------------- Tab at a junction's corner, and in a depot
        page.goto(f"{base}/?line=city&obstacles=off&radio=0&from={CORNER}&trams=0", timeout=180000)
        ride_opened(page, "the corner")
        t = page.evaluate(TABS)
        check(t["corner"] == 2 and sorted(t["ways"]) == ["left", "right", "straight"], f"Anděl A: a corner of two switches, ways {t['ways']} ({t['dist']:.1f} m ahead)")
        n = len(t["ways"])
        check([p["at"] for p in t["presses"]] == [(t["at0"] + k + 1) % n for k in range(n)] and {p["name"] for p in t["presses"]} == {"left", "straight", "right"},
              f"Tab: each press the corner's next way out: {[(p['at'], p['name']) for p in t['presses']]} from {t['at0']}")
        check(all(p["set"] and p["follows"] and p["chip"] == p["name"] for p in t["presses"]), f"Tab: every switch of the way set together, the route by it, the chip naming it: {t['presses']}")
        check(any(p["steps"] == 2 for p in t["presses"]), f"Tab: a way through both switches set at one press: {t['presses']}")
        page.goto(f"{base}/?line=city&obstacles=off&radio=0&at={DEPOT[0][0]},{DEPOT[0][1]}&dir={DEPOT[1]}&trams=0", timeout=180000)
        ride_opened(page, "the depot")
        t = page.evaluate(TABS)
        check(t["corner"] == 1 and len(t["ways"]) == t["legs"] and t["near"] >= 1, f"Vozovna Motol: a switch with another {t['near']} within 30 m stands by itself: {t}")
        check(all(p["set"] and p["steps"] == 1 and p["nearMoved"] == 0 for p in t["presses"]), f"Tab in the depot: one switch at a time, the one behind it untouched: {t['presses']}")
        page.goto(f"{base}/?line=city&obstacles=off&radio=0&at={LOOP[0][0]},{LOOP[0][1]}&dir={LOOP[1]}&trams=0", timeout=180000)
        ride_opened(page, "the loop")
        t = page.evaluate(TABS)
        check(t["corner"] == 2 and t["ways"] == ["farLeft", "left", "straight"] and t["near"] == 1,
              f"Spojovací's loop, off the timetable: its two switches one corner, its two tracks off to the left named apart, ways {t['ways']} ({t['dist']:.1f} m ahead)")
        check(all(p["set"] and p["follows"] and p["chip"] == p["name"] for p in t["presses"]) and any(p["steps"] == 2 for p in t["presses"]),
              f"Tab at the loop: both switches set together, the route by them: {t['presses']}")
        check(w and w["way"] and w["way"]["first"] == w["edge"], f"the new way starts where the tram is: {w}")
        check(any("Off the way" in m for m in r["msgs"]), f"the new way said: {r['msgs']}")
        ctx.close()
        # ---------------------------------------------------------------- the ride at a phone's width
        ctx, page = context("phone")
        page.goto(f"{base}/?line=city&obstacles=off&radio=0&from={JUNCTION[0]}&to={JUNCTION[1]}&trams=0", timeout=180000)
        o = ride_opened(page, "phone")
        page.wait_for_function(SETTLED, timeout=120000)
        page.wait_for_timeout(1000)
        f8 = page.evaluate(F8_BOX)
        check(f8["hidden"] and f8["shown"] and JUNCTION[1] in f8["trip"] and f8["sub"].endswith(" km"),
              f"phone: the ride's line hidden without F8, the way on the top bar: {f8}")
        page.evaluate("() => window.ride.overlay.toggle()")
        page.wait_for_timeout(300)
        b = page.evaluate(BOX)
        page.evaluate("() => window.ride.overlay.toggle()")
        check(b["in"] and not b["over"] and "to Čechův most" in b["text"], f"phone: the ride's line (F8) with the way, within the screen, over nothing: {b}")
        page.screenshot(path=os.path.join(SHOTS, "ride-junction-phone.png"))
        check(not page.errors, f"phone ride: page errors {page.errors[:3]}")
        ctx.close()
        # ---------------------------------------------------------------- the radio, the menu's default (#1202)
        ctx, page = context("desktop")
        page.goto(f"{base}/?line=city&obstacles=off&from={JUNCTION[0]}&to={JUNCTION[1]}&trams=0", timeout=180000)
        ride_opened(page, "the radio")
        page.wait_for_function(SETTLED, timeout=120000)
        r = page.evaluate(RADIO)
        check(r["irc"] and len(r["seen"]) >= 2 and all(s["lies"] and s["auto"] and not s["contact"] for s in r["seen"]),
              f"the radio: each switch on the way lies so as the tram reaches it, by radio, no contact to work: {r['seen']}")
        check(r["radio"] >= 1 and r["chip"] and "IRC" in r["chip"], f"the radio threw the one lying against the way ({r['radio']}), the chip says so: {r['chip']!r}")
        check(r["worked"] == 0 and r["arrived"], f"no contact worked ({r['worked']}), arrived at {JUNCTION[1]}: {r['arrived']}")
        check(not page.errors, f"the radio's page errors {page.errors[:3]}")
        ctx.close()
        browser.close()
    server.shutdown()
    print(f"{'FAIL' if fails else 'ok'}: {len(fails)} failed; pictures in {SHOTS}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
