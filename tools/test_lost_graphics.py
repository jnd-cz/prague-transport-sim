# SPDX-License-Identifier: AGPL-3.0-or-later
"""The graphics context lost under a ride, and given back (#1605; src/graphics.js):
python -P -E tools/test_lost_graphics.py [--browser chromium|firefox|webkit|all] [--shots DIR]
(tools/serve.py's handler on a free port; needs data/ with the city's tiles, lines 9 and 17)

The context lost by WEBGL_lose_context, half a second later given back, as a phone's browser does. On the city's page, in
the line game and in the city's review mode: the card comes up over everything; nothing is drawn and no step is taken from the
loss on, also after the context is back; no error on the page. The city's card says that the ride is kept, and after its
reload Continue in the menu begins it at its place and clock. With the browser's storage full since the ride was last kept
the card says so and from when Continue goes on, and Continue does (#1652; every way a write fails: test_ride_books). The line game's names the stop, and its reload opens the
menu on the same trip from that stop, on line 9's way back too, where its stops have the names of the way out. A loss behind the city's menu, no ride driven: the card alone.
--shots DIR: the two cards, in English and Czech."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_screen_awake import READY, RIDE, browsers, launched, opened, run  # noqa: E402
# (its browsers start in `run`'s sync_playwright: tools/test_all.py tells a page test by that word)

# the draws counted, whatever draws; the context lost, given back after `back` ms, and what went on in the 3 s after
COUNT = "() => { const R = window.renderer, was = R.render; window.drawn = 0; R.render = function (...a) { window.drawn++; return was.apply(this, a); }; }"
LOSE = """async (back) => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms)), R = window.renderer, ext = R.getContext().getExtension('WEBGL_lose_context');
  const G = () => window.game ?? window.ride?.game ?? null, clock = () => G()?.clock ?? null;
  const before = window.drawn;
  await wait(2000);
  const drew = window.drawn - before;
  ext.loseContext();
  await wait(back);
  const n = window.drawn, t = clock();
  ext.restoreContext();
  await wait(3000);
  const card = document.getElementById('glReload')?.closest('.overlay'), b = document.getElementById('glReload')?.getBoundingClientRect();
  return { drew, since: window.drawn - n, clock: [t, clock()], back: !R.getContext().isContextLost(), paused: G()?.paused ?? null,
    text: card ? card.innerText : null, top: !!b && document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2)?.id === 'glReload' };
}"""
CITY = "() => { const R = window.ride.ride; return { edge: R.place.edge, off: R.place.off, clock: window.ride.game.clock }; }"
MENU = "() => !document.getElementById('menu').classList.contains('hidden') && !document.getElementById('loading').checkVisibility()"


def body(name, pw, base, check, shots=None):
    browser = launched(pw, name)

    def lose(page, what):
        page.evaluate(COUNT)
        r = page.evaluate(LOSE, 500)
        check(r["drew"] > 0 and r["back"], f"{what}: drawn before, the context given back: {r['drew']} draws, {r['back']}")
        check(r["text"] and r["top"], f"{what}: the card over everything: {r['text']!r}")
        check(r["since"] == 0 and r["clock"][0] == r["clock"][1] and r["paused"] is not False,
              f"{what}: nothing drawn, the clock stands: {r['since']} draws, clock {r['clock']}, paused {r['paused']}")
        check(page.errors == [], f"{what}: no page errors: {len(page.errors)} {page.errors[:2]}")
        return r["text"] or ""

    def shot(page, what):
        if shots:
            page.screenshot(path=os.path.join(shots, f"{what}-{name}.png"))

    page = opened(browser)
    page.goto(base + RIDE)
    page.wait_for_function(READY)
    began = page.evaluate(CITY)
    page.evaluate("() => { const A = window.ride; A.paused = true; A.tram.eq.setLever(2); A.step(0.05, 80); A.tram.eq.setLever(-5); A.step(0.05, 200); A.paused = false; }")
    text = lose(page, "the city's ride")
    was = page.evaluate(CITY)
    check((was["edge"], was["off"]) != (began["edge"], began["off"]) and was["clock"] > began["clock"] and not page.evaluate("() => window.ride.game.derailed"),
          f"driven on from where it began, not derailed: {began} to {was}")
    check("Your ride is kept" in text and "smaller line" not in text, "the city's card says the ride is kept")
    shot(page, "lost-city-en")
    page.click("#glReload")
    page.wait_for_function("() => performance.now() < 200000 && !document.getElementById('glReload')")
    page.wait_for_function(MENU)
    page.click("#btnContinue")  # (the ride under the menu stands at the same place, with a clock of its own, until this one is made)
    page.wait_for_function("() => window.cityPage?.ride && !window.cityPage.ride.backdrop && window.ride?.game.paused && document.getElementById('pausePanel').classList.contains('show')")
    now = page.evaluate(CITY)
    check(now["edge"] == was["edge"] and abs(now["off"] - was["off"]) < 0.5 and abs(now["clock"] - was["clock"]) < 0.05,
          f"reloaded, Continue: the ride at its place: {now}, lost at {was}")
    page.context.close()

    page = opened(browser)
    page.goto(base + RIDE)
    page.wait_for_function(READY)
    page.evaluate("() => { const A = window.ride; A.paused = true; A.tram.eq.setLever(2); A.step(0.05, 80); A.tram.eq.setLever(-5); A.step(0.05, 200); window.cityPage.keep(); }")
    kept = page.evaluate(CITY)
    full = """() => {
      const set = Storage.prototype.setItem;
      Storage.prototype.setItem = function (k, v) { if (k === 'tram.cityPlace') throw new DOMException('full', 'QuotaExceededError'); return set.call(this, k, v); };
      const A = window.ride; A.paused = true; A.tram.eq.setLever(2); A.step(0.05, 80); A.tram.eq.setLever(-5); A.step(0.05, 200); A.paused = false; }"""
    page.evaluate(full)
    text = lose(page, "the storage full")
    was = page.evaluate(CITY)
    at = "%02d:%02d" % (kept["clock"] // 3600, kept["clock"] % 3600 // 60)
    check(was["clock"] > kept["clock"] + 10 and "Your ride is kept" not in text and "could not be saved" in text and f"from {at}" in text,
          f"the storage full: the card says from when Continue goes on, {at}, lost at {was['clock']:.1f}, kept at {kept['clock']:.1f}")
    page.click("#glReload")
    page.wait_for_function("() => performance.now() < 200000 && !document.getElementById('glReload')")
    page.wait_for_function(MENU)
    page.click("#btnContinue")
    page.wait_for_function("() => window.cityPage?.ride && !window.cityPage.ride.backdrop && window.ride?.game.paused && document.getElementById('pausePanel').classList.contains('show')")
    now = page.evaluate(CITY)
    check(now["edge"] == kept["edge"] and abs(now["off"] - kept["off"]) < 0.5 and abs(now["clock"] - kept["clock"]) < 0.05,
          f"the storage full, reloaded, Continue: from there: {now}, kept at {kept}")
    page.evaluate(full)  # (continued, the ride has an id of its own; what is kept is still under the first one's)
    text = lose(page, "continued, the storage full")
    check("not saved" not in text and f"from {at}" in text, f"continued and lost again, the storage still full: the card says from {at} again")
    page.context.close()

    page = opened(browser, lang="cs")
    page.goto(f"{base}/index.html?line=city&radio=0")
    page.wait_for_function(MENU)
    text = lose(page, "behind the city's menu")
    check("Načíst znovu" in text and "Pokračovat" not in text, "no ride driven: nothing said of one")
    shot(page, "lost-menu-cs")
    page.context.close()

    page = opened(browser, lang="cs")
    page.goto(f"{base}/index.html?line=17")
    page.wait_for_function("() => window.startRun && !document.getElementById('menu').classList.contains('hidden')")
    page.evaluate("() => { void window.startRun({ autopilot: true, traffic: 'off', seed: 1, trip: 40, startStop: 3 }); }")
    page.wait_for_function("() => window.game && document.getElementById('menu').classList.contains('hidden')")
    page.wait_for_timeout(1000)
    text = lose(page, "the line game")
    stop = page.evaluate("() => window.game.stops[window.game.nextStop].name")
    check(stop in text and "menší linka" not in text, f"the line game's card names the stop {stop}")
    shot(page, "lost-line-cs")
    page.click("#glReload")
    page.wait_for_function("() => !window.game && window.startRun && !document.getElementById('menu').classList.contains('hidden')")
    m = page.evaluate("() => { const s = document.getElementById('selStop'); return { stop: s.selectedOptions[0].text, trip: +document.getElementById('selTrip').value }; }")
    check(m["stop"].endswith(stop) and m["trip"] == 40, f"reloaded: the menu on the same trip from that stop: {m}")
    page.context.close()

    page = opened(browser)
    page.goto(f"{base}/index.html?line=9")
    page.wait_for_function("() => window.startRun && !document.getElementById('menu').classList.contains('hidden')")
    page.evaluate("() => { void window.startRun({ autopilot: true, traffic: 'off', seed: 1, trip: 40, startStop: 45 }); }")
    page.wait_for_function("() => window.game && document.getElementById('menu').classList.contains('hidden')")
    lose(page, "line 9's way back")
    was = page.evaluate("() => { const g = window.game, k = g.nextStop, name = g.stops[k].name; return { k, name, first: g.stops.findIndex((s) => s.name === name) }; }")
    page.click("#glReload")
    page.wait_for_function("() => !window.game && window.startRun && !document.getElementById('menu').classList.contains('hidden')")
    now = page.evaluate("() => +document.getElementById('selStop').value")
    check(was["first"] < was["k"] == now, f"reloaded: the menu at that call, not at the first of its name: {now}, lost before {was}")
    page.context.close()

    page = opened(browser)
    page.goto(f"{base}/index.html?line=city&review&at=0,0")
    page.wait_for_function("() => window.review && !document.getElementById('loading').checkVisibility()")
    lose(page, "the city's review mode")
    browser.close()


if __name__ == "__main__":
    names, shots = browsers(__doc__)
    sys.exit(run(names, lambda *a: body(*a, shots=shots), "the graphics lost"))
