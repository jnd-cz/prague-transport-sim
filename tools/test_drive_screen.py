# SPDX-License-Identifier: AGPL-3.0-or-later
"""The drive's screen kept clear and the controls explained on request (#1469; src/chips.js, src/controlsHelp.js):
python -P -E tools/test_drive_screen.py [--pictures DIR]   (its own server on a free port; needs the city's data)

- The bound: on a phone in both orientations and at 1280 x 800 the top bar, the chips, the messages and the hint cover at most
  BOUND % of the screen at the busiest moment of the reference test's ride and MEAN % over it (tools/drive_screen.py).
  On the phone on its side once more with the top bar's and the messages' letters WIDER apart: the bound is held in a wider
  font than this system's too (#1600: the start's message broke into a second line in Noto Sans, and the test failed).
- The chips, every one wanted at once, in both languages: in one row, on a narrow screen two; a signal at stop and a wrong
  switch in every width, first; what needs an action before what informs; no key named on a touch screen, and the
  table's key elsewhere.
- No key line; the hint stands for the ride's first seconds and names the help's key.
- The help: F1 opens and shuts it, Esc and the pause key shut it; the game stands under it and goes on as it was, no key drives
  under it; with the game's `overlaysPause` off neither it nor the route map stops the game. It shows the keyboard, with
  a gamepad connected the pad, on a phone the touch controls, opened there by a tap on the hint and from the pause
  panel, shut by a tap; every control named from the tables, so a key changed in src/keys.js moves its name; in Czech and
  English; inside the window.
--pictures: the help for each device, in both languages, saved there.
"""
import argparse
import faulthandler
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drive_screen  # noqa: E402
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
from shot import site  # noqa: E402

# % of the screen at the busiest moment, and over the ride's 75 s. Main before #1469 covered 18.0-18.4 and 10.4-10.8 on the
# phone upright, 20.2-21.9 and 13.7-14.8 on its side, 13.2-13.7 and 11.7-11.9 on the desktop; #1469 left 13.0 and 5.7,
# 18.6 and 11.5, 8.3 and 5.4 (2026-12-22). The busiest moment is the ride's start, its two messages half of it
BOUND = {"portrait": 15, "landscape": 20, "desktop": 10}
MEAN = {"portrait": 7, "landscape": 13, "desktop": 7}
# 0.04 of their size between the letters: about 8 % on a text's width, Noto Sans over Segoe UI 7 % (docs/text-fonts.md). The
# chips are fitted by their measured widths whatever the font (src/chips.js widthOf), which a letter spacing would belie
WIDER = "#top, #msgs { letter-spacing: 0.04em !important }"
NEED = ["tiles.json", "city.graph.json", "city.routes.json", "city.placement.json", "tram.gtfs.zip"]

# every chip at once, by what the driver must do; then all as it should be
CHIPS = r"""async () => {
  const { chipsOf, fitChips, chipsShown } = await import('/src/chips.js'), { setLang, getLang } = await import('/src/i18n.js'), { KEYS } = await import('/src/keys.js');
  const was = getLang(), game = (bad) => ({ tram: { s: 0, panto: 0, v: 14, grade: 0.05 }, opts: { autoIrc: false }, autopilot: true, atPlatform: false, doorState: bad ? 'open' : 'closed',
    signals: [{ s: 100, state: bad ? 'stop' : 'go', show: { goDir: 'left' } }], heatingDraws: () => true, contactCurrent: () => !bad, tramAheadGap: () => (bad ? 20 : 120) });
  const near = (bad, touch) => ({ st: { request: true, target: 200, waiting: bad ? 1 : 0, alightFrac: 0 }, sw: { s: 90, needSide: 'right', curSide: bad ? 'straight' : 'right', passedContact: true },
    ct: { contact: 80, required: 'left' }, ahead: { v: bad ? 15 : 60, d: 90 }, ready: bad, touch });
  const out = {};
  for (const lang of ['cs', 'en']) {
    setLang(lang);
    const all = chipsOf(game(true), true, near(true, false)), fine = chipsOf(game(false), true, near(false, false));
    const fits = [];
    for (let room = 80; room <= 1300; room += 20) {
      const kept = fitChips(all, room, 8, (x) => 28 + 7 * x.length), ids = kept.map((c) => c.id);
      let rows = 1, x = 0;
      for (const c of kept) { const w = Math.min(room, 28 + 7 * c.text.length); if (x && x + 8 + w > room) { rows++; x = 0; } x += (x ? 8 : 0) + w; }
      fits.push({ room, ids, rows });
    }
    const d = KEYS.doors;
    KEYS.doors = ['j'];
    const moved = chipsOf(game(true), true, near(true, false)).find((c) => c.id === 'doors').text;
    KEYS.doors = d;
    out[lang] = { all: all.map((c) => [c.id, c.text, c.must]), fine: fine.map((c) => [c.id, c.text, c.must]), fits, moved,
      touch: chipsOf(game(true), true, near(true, true)).map((c) => c.text), off: chipsOf(game(true), false, near(true, false)).map((c) => c.id),
      shown: chipsShown(game(true), true, near(true, document.body.classList.contains('touch'))).map((c) => c.id) };
  }
  setLang(was);
  return out;
}"""
# the help as it stands: open, the device, the game, the words on the drawn controls, whether it is inside the window
HELP = """() => { const box = document.getElementById('controlsHelp'), g = window.ride.game, r = box?.getBoundingClientRect(), pic = box?.querySelector('svg');
  return { open: !!box?.open, paused: g.paused, tab: box?.querySelector('[aria-pressed=true]')?.textContent ?? null, title: box?.querySelector('header strong').textContent ?? null,
    first: [...(box?.querySelectorAll('.key.first') ?? [])].map((k) => [...k.querySelectorAll('text')].map((x) => x.textContent).join(' ')),
    named: Object.fromEntries([...(box?.querySelectorAll('.key[data-act]') ?? [])].map((k) => [k.dataset.act + ':' + k.querySelector('.cap').textContent, [...k.querySelectorAll('.what')].map((x) => x.textContent).join(' ')])),
    list: Object.fromEntries([...(box?.querySelectorAll('.keys') ?? [])].flatMap((l) => [...l.querySelectorAll('kbd')].map((k) => [k.textContent, k.nextElementSibling.textContent]))),
    picture: pic ? Math.round(pic.getBoundingClientRect().width) : 0, wide: box ? box.querySelector('.body').scrollWidth - box.querySelector('.body').clientWidth : 0,
    inside: !!r && r.left >= 0 && r.top >= 0 && r.right <= innerWidth + 0.5 && r.bottom <= innerHeight + 0.5,
    hint: !document.getElementById('helpHint').classList.contains('hidden'), hintText: document.getElementById('helpHint').textContent,
    hintLabel: document.getElementById('helpHint').getAttribute('aria-label'), hintOver: [...document.querySelectorAll('#top > div, #assist .chip, #msgs > div, #mirror, #touch .pedal, #touch button')].filter((e) => {
      const a = e.getBoundingClientRect(), b = document.getElementById('helpHint').getBoundingClientRect();
      return a.width && b.width && a.left < b.right - 0.5 && a.right > b.left + 0.5 && a.top < b.bottom - 0.5 && a.bottom > b.top + 0.5; }).map((e) => e.id || e.className || e.textContent) }; }"""
PAD = """() => { const pad = { id: 'Test pad (STANDARD GAMEPAD)', index: 0, connected: true, mapping: 'standard', axes: [0, 0, 0, 0],
    buttons: Array.from({ length: 17 }, () => ({ value: 0, pressed: false })) };
  navigator.getGamepads = () => [pad]; const e = new Event('gamepadconnected'); e.gamepad = pad; window.dispatchEvent(e); }"""
LANG = "(l) => import('/src/i18n.js').then((m) => m.setLang(l))"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pictures", help="a folder for the help's pictures")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    faulthandler.dump_traceback_later(1500, exit=True)  # (page.evaluate has no timeout of its own)
    if not all(os.path.exists(os.path.join(drive_screen.ROOT, "data", f)) for f in NEED):
        print(f"no data/ {NEED}: python -I tools/snapshot.py data-fetch (skipped)")
        return 0
    if a.pictures:
        os.makedirs(a.pictures, exist_ok=True)
    fails = []

    def check(ok, what):
        print(("ok    " if ok else "FAIL  ") + what, flush=True)
        if not ok:
            fails.append(what)

    def picture(page, name):
        if a.pictures:
            page.wait_for_timeout(100)
            page.screenshot(path=os.path.join(a.pictures, f"{name}.jpg"), type="jpeg", quality=85)

    def bound(page, size, seconds=75):
        early = drive_screen.drive(page, 5)
        hint = page.evaluate(HELP)
        r = drive_screen.drive(page, seconds)
        print(drive_screen.row(size, r), flush=True)
        check(early["samples"] > 5 and hint["hint"], f"{size}: the hint stands as the ride begins: {hint['hintText']!r}")
        check(r["most"]["hud"] <= BOUND[size], f"{size}: the overlays cover at most {BOUND[size]} % of the screen: {r['most']['hud']} %")
        check(r["mean"] <= MEAN[size], f"{size}: at most {MEAN[size]} % over the ride: {r['mean']} %")
        check(page.locator("#help").count() == 0 and not page.evaluate(HELP)["hint"], f"{size}: no key line, and the hint gone")
        return hint

    def chips(page, size):
        r = page.evaluate(CHIPS)
        for lang, c in r.items():
            ids = [i for i, _, _ in c["all"]]
            check(ids[:2] == ["signal", "switch"] and [i for i, _, m in c["all"] if m] == ["signal", "switch"] and len(ids) == 9, f"{size} {lang}: every chip at once, the signal and the switch first: {c['all']}")
            check(all(f["ids"][:2] == ["signal", "switch"] for f in c["fits"]), f"{size} {lang}: both in every width")
            check(all(f["rows"] <= (2 if f["room"] < 600 else 1) for f in c["fits"] if f["room"] >= 300), f"{size} {lang}: two rows at most under 600 px, one above: {[(f['room'], f['rows'], len(f['ids'])) for f in c['fits'][::10]]}")
            check(not any(m for _, _, m in c["fine"]) and [i for i, _, _ in c["fine"]][:2] == ["tram", "limit"], f"{size} {lang}: nothing to do, all may give way: {c['fine']}")
            check("(J)" in c["moved"] and not any("(" in x for x in c["touch"]), f"{size} {lang}: the key from the table ({c['moved']}), none on a touch screen: {c['touch']}")
            check(c["off"] == ["autopilot"], f"{size} {lang}: without the assist the autopilot's alone: {c['off']}")
            print(f"      {size} {lang}: of 9 wanted, shown here: {c['shown']}")

    with sync_playwright() as p, site(drive_screen.ROOT) as url:
        browser = gpu.launch(p)[0]
        # ---------------------------------------------------------------- the desktop, the keyboard and a gamepad
        ctx, page = drive_screen.open_page(browser, url, "desktop", "en")
        hint = bound(page, "desktop")
        check(hint["hintText"] == "F1: controls", f"the hint names the key: {hint['hintText']!r}")
        chips(page, "desktop")
        page.keyboard.press("F1")
        h = page.evaluate(HELP)
        check(h["open"] and h["paused"] and h["inside"] and h["tab"] == "Keyboard" and h["wide"] <= 0, f"F1: the help over the paused game, the keyboard: {[h[k] for k in ('open', 'paused', 'inside', 'tab', 'wide', 'picture')]}")
        check(h["named"].get("doors:D") == "Doors" and h["named"].get("help:F1") == "Controls" and h["named"].get("panel:Tab") == "Route", f"the keys named: {h['named']}")
        check(all(any(w in f for f in h["first"]) for w in ("Drive", "Brake", "Doors", "Bell", "Pause")), f"what a drive starts with stands out: {h['first']}")
        check(h["list"].get("W / ↑", "").startswith("towards drive"), "the lists under it, from the same table")
        picture(page, "help-keyboard-en")
        doors = page.evaluate("window.ride.game.doorState")
        page.keyboard.press("d")
        check(page.evaluate("window.ride.game.doorState") == doors, "no key drives under the help")
        page.keyboard.press("F1")
        h = page.evaluate(HELP)
        check(not h["open"] and not h["paused"], "F1 again: shut, the game goes on")
        for key in ("Escape", "p"):
            page.keyboard.press("F1")
            page.keyboard.press(key)
            h = page.evaluate(HELP)
            check(not h["open"] and not h["paused"], f"{key} shuts it, the game goes on")
        page.keyboard.press("p")
        page.keyboard.press("F1")
        page.keyboard.press("F1")
        check(page.evaluate("window.ride.game.paused"), "opened in a pause: the pause stands after it")
        page.keyboard.press("p")
        page.keyboard.press("F2")
        page.keyboard.press("F1")
        check(page.locator("#routeMap").count() == 1 and page.locator("#controlsHelp").count() == 0 and page.evaluate("window.ride.game.paused"), "one overlay at a time: the map stays")
        page.keyboard.press("F2")
        check(not page.evaluate("window.ride.game.paused"), "the map shut, the game goes on")
        page.evaluate("window.ride.game.opts.overlaysPause = false")
        for key, box in (("F1", "#controlsHelp"), ("F2", "#routeMap")):
            page.keyboard.press(key)
            up = page.locator(box).count() == 1
            going = not page.evaluate("window.ride.game.paused")
            page.keyboard.press(key)
            check(up and going and page.locator(box).count() == 0, f"overlaysPause off: {key} opens and shuts, the game goes on under it")
        page.evaluate("window.ride.game.opts.overlaysPause = true")
        page.evaluate("import('/src/keys.js').then((k) => { k.KEYS.doors = ['j']; k.KEYS.exterior = ['d']; })")
        page.evaluate(LANG, "cs")
        page.keyboard.press("F1")
        h = page.evaluate(HELP)
        check(h["named"].get("doors:J") == "Dveře" and h["title"] == "Ovládání" and h["tab"] == "Klávesnice", f"a key changed in the table, in Czech: {[h['title'], h['tab'], h['named'].get('doors:J')]}")
        page.evaluate("import('/src/keys.js').then((k) => { k.KEYS.doors = ['d']; k.KEYS.exterior = ['j']; })")
        page.keyboard.press("F1")
        page.keyboard.press("F1")
        picture(page, "help-keyboard-cs")
        page.evaluate(PAD)
        h = page.evaluate(HELP)
        check(h["tab"] == "Gamepad" and h["list"].get("A") == "dveře" and h["list"].get("RT", "").startswith("jízda") and h["wide"] <= 0, f"a gamepad connected while it is open: the pad, {h['list']}")
        picture(page, "help-pad-cs")
        page.click("#controlsHelp .tabs button:nth-child(1)")
        check(page.evaluate(HELP)["tab"] == "Klávesnice", "another device by its tab")
        page.click("#controlsHelp .shut")
        page.evaluate(LANG, "en")
        page.keyboard.press("F1")
        check(page.evaluate(HELP)["tab"] == "Gamepad", "opened again: the pad connected")
        picture(page, "help-pad-en")
        page.keyboard.press("Escape")
        check(page.errors == [], f"no page errors: {page.errors[:3]}")
        ctx.close()
        # ---------------------------------------------------------------- the phone in both orientations
        for size, lang in (("portrait", "cs"), ("landscape", "cs")):
            ctx, page = drive_screen.open_page(browser, url, size, lang)
            drive_screen.drive(page, 2)
            page.wait_for_timeout(200)
            picture(page, f"hint-{size}")
            hint = bound(page, size)
            check(hint["hintText"] == "?" and hint["hintLabel"] == "Ovládání", f"{size}: the hint is a sign, no key: {hint['hintText']!r}, {hint['hintLabel']!r}")
            check(hint["hintOver"] == [], f"{size}: the hint lies over no chip, message, button or mirror: {hint['hintOver']}")
            chips(page, size)
            page.tap("#touch button[data-k=p]")
            page.wait_for_selector("#pausePanel.show")
            page.tap("#btnControls")
            h = page.evaluate(HELP)
            check(h["open"] and h["inside"] and h["tab"] == "Dotyk" and h["wide"] <= 0 and h["picture"] > 200, f"{size}: the pause panel's Controls: the touch screen, {[h[k] for k in ('open', 'inside', 'tab', 'wide', 'picture')]}")
            check(h["list"].get("Dveře") == "dveře" and h["list"].get("B1–5"), f"{size}: its controls from src/touch.js: {h['list']}")
            picture(page, f"help-touch-{size}-cs")
            page.tap("#controlsHelp .shut")
            h = page.evaluate(HELP)
            check(not h["open"] and h["paused"], f"{size}: shut by a tap, still in the pause")
            check(page.errors == [], f"{size}: no page errors: {page.errors[:3]}")
            ctx.close()
        # ---------------------------------------------------------------- the same in a wider font
        ctx, page = drive_screen.open_page(browser, url, "landscape", "cs")
        page.add_style_tag(content=WIDER)
        r = drive_screen.drive(page, 5)  # (the ride's start is its busiest moment)
        print(drive_screen.row("landscape, wider letters", r), flush=True)
        check(r["most"]["hud"] <= BOUND["landscape"] and r["most"]["messageTexts"], f"landscape, wider letters: at most {BOUND['landscape']} %: {r['most']['hud']} %, {r['most']['messageTexts']}")
        ctx.close()
        # ---------------------------------------------------------------- the hint tapped, at a ride's start
        ctx, page = drive_screen.open_page(browser, url, "portrait", "en")
        page.wait_for_selector("#helpHint:not(.hidden)")
        page.tap("#helpHint")
        h = page.evaluate(HELP)
        check(h["open"] and h["paused"] and h["tab"] == "Touch", f"the hint tapped: the help, the game paused: {[h['open'], h['paused'], h['tab']]}")
        picture(page, "help-touch-portrait-en")
        page.tap("#controlsHelp .shut")
        h = page.evaluate(HELP)
        check(not h["open"] and not h["paused"] and not h["hint"], "shut: the game goes on, the hint not said again")
        ctx.close()
        browser.close()
    print("\nOK" if not fails else f"\nFAILED {len(fails)}: " + "; ".join(f[:120] for f in fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
