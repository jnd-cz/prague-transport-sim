# SPDX-License-Identifier: AGPL-3.0-or-later
"""Two starts that went wrong without a useful word (#1605; src/graphics.js makeRenderer, src/audio.js usePack):
python -P -E tools/test_cannot_start.py [--browser chromium|firefox|webkit|all] [--shots DIR]
(tools/serve.py's handler on a free port; needs data/ with the city's tiles and line 17)

- A browser with WebGL off (Chromium's --disable-3d-apis, Firefox's webgl.disabled, in WebKit a canvas that gives no such
  context): the city's page in Czech and the line game in English say so in a player's words with what to try, three.js's
  own sentence only in the errors that go with a report.
- Sounds never decoded: the city's page opens its ride all the same, SOUND_WAIT after they were asked for. The ride says
  once that some are missing, the built-in ones play for them and the recordings that are there for the others; answered,
  they take their sounds over during the ride. The next ride says nothing more.
- The pack's file (one for all its recordings, #1682) the host never answers: a shift of the line game begins all the same,
  with the built-in sounds for every one. Its stop announcement is heard meanwhile.
- It and the MP3 one are lost after the shift began: the game says that sounds are missing (src/missing.js), until a ride has them."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402
from test_screen_awake import READY, RIDE, browsers, launched, opened, run  # noqa: E402

LIMIT = 8  # s: src/audio.js SOUND_WAIT
NO_GL = """(() => { const was = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (type, ...a) { return /webgl/.test(type) ? null : was.call(this, type, ...a); }; })()"""
# every second decode left without an answer until window.answer() is called; the times of the asking kept
HOLD = """(() => {
  const was = AudioContext.prototype.decodeAudioData, waits = [];
  let n = 0;
  window.decodes = { asked: 0, held: 0, first: null };
  AudioContext.prototype.decodeAudioData = function (...a) {
    window.decodes.asked++; window.decodes.first ??= performance.now();
    if (window.answered || n++ % 2) return was.apply(this, a);
    window.decodes.held++;
    return new Promise((ok, no) => waits.push(() => was.apply(this, a).then(ok, no)));
  };
  window.answer = () => { window.answered = true; for (const w of waits.splice(0)) w(); };
})()"""
# the pack as it is now: its recordings and loops there, and which of its events the built-in sounds answer
SOUNDS = """(A) => { const p = A.pack; A.trace = [];
  for (const e of p.events.keys()) A.emit(e, { level: 0.01, current: 100 });
  const by = A.trace; A.trace = null;
  return { files: A.late?.files.size ?? null, there: A.late?.buffers.size ?? null, loops: Object.keys(p.loops).length, events: p.events.size,
    pack: by.filter((x) => x.by === 'pack').length, builtIn: by.filter((x) => x.by !== 'pack').length }; }"""
SAID = """(what) => (what === 'ride' ? window.ride.game : window.game).messages.some((m) => m.text.includes("Some of the tram's sounds are still loading"))"""


def without_gl(name, pw):
    """A browser with WebGL off, and the scripts its pages need for it."""
    if name == "firefox":
        return gpu.in_english(pw.firefox.launch(headless=True, firefox_user_prefs={"webgl.disabled": True})), []
    if name == "webkit":
        return gpu.in_english(pw.webkit.launch(headless=True)), [NO_GL]
    return gpu.in_english(pw.chromium.launch(headless=True, args=["--disable-3d-apis"])), []


def no_graphics(name, pw, base, check, shots):
    browser, scripts = without_gl(name, pw)
    for at, lang, title, says in (("?line=city", "cs", "Nelze spustit", ("WebGL 2", "akceleraci", "jiný prohlížeč")),
                                  ("?line=17", "en", "Cannot start", ("WebGL 2", "acceleration", "another browser"))):
        page = opened(browser, *scripts, lang=lang)
        page.goto(f"{base}/index.html{at}")
        page.wait_for_function("(title) => document.getElementById('loadPct').textContent === title", arg=title)
        page.wait_for_timeout(1000)
        r = page.evaluate("async () => ({ text: document.getElementById('loadStep').innerText, tries: document.querySelectorAll('#loadTries li').length, "
                          "send: !!document.querySelector('.fbSendError'), errors: (await import('/src/report.js')).errors.map((e) => e.msg) })")
        check(all(s in r["text"] for s in says) and "Error creating" not in r["text"] and r["tries"] == 3, f"no WebGL, {at}: said with what to try: {r['text']!r}")
        check(r["send"] and any("WebGL" in e for e in r["errors"]), f"no WebGL, {at}: the report has three.js's own sentence: {r['errors']}")
        if shots:
            page.screenshot(path=os.path.join(shots, f"no-webgl-{lang}-{name}.png"))
        page.context.close()
    browser.close()


def slow_sounds(name, pw, base, check, shots):
    browser = launched(pw, name)

    def late(page, audio, what, some=True):
        a = page.evaluate(f"() => ({SOUNDS})({audio})")
        if some:
            check(a["files"] and 0 < a["there"] < a["files"] and a["pack"] > 0 and a["builtIn"] > 0, f"{what}: some recordings play, the built-in sounds for the rest: {a}")
        else:
            check(a["files"] and a["there"] == 0 and a["pack"] == 0 and a["builtIn"] == a["events"] > 0, f"{what}: the built-in sounds play for all: {a}")
        return a

    def whole(page, audio, what, a):
        page.wait_for_function(f"() => {audio}.late.buffers.size === {audio}.late.files.size", timeout=60000)
        b = page.evaluate(f"() => ({SOUNDS})({audio})")
        check(b["builtIn"] == 0 and b["loops"] == 4 and b["events"] == a["events"], f"{what}: answered, every sound the pack's: {b}")
        check(page.errors == [], f"{what}: page errors: {page.errors[:3]}")

    # decodes without an answer, the city's page
    page = opened(browser, HOLD)
    page.goto(base + RIDE)
    try:
        page.wait_for_function("() => window.ride", timeout=90000)
        page.wait_for_function(READY)
    except Exception:
        check(False, f"decodes unanswered: the ride never began in 90 s: {page.evaluate('() => [window.decodes, document.getElementById(`loadStep`).textContent]')}")
        page.context.close()
    else:
        check(page.evaluate(SAID, "ride"), "decodes unanswered: the ride began and says that sounds are missing")
        if shots:
            page.wait_for_timeout(700)
            page.screenshot(path=os.path.join(shots, f"late-sounds-{name}.png"))
        a = late(page, "window.ride.audio", "decodes unanswered")
        page.evaluate("() => window.answer()")
        whole(page, "window.ride.audio", "decodes unanswered", a)
        page.context.close()

    # the pack's file without an answer, a shift of the line game
    page = opened(browser)
    held, asked, answered = [], [], []

    def hold(route):
        asked.append(route.request.url)
        if not answered:
            held.append(route)
        else:
            route.continue_()
    page.route(re.compile(r"/assets/jnd\.t2r6004/.*\.(wav|ogg|mp3|pack)$"), hold)
    page.goto(f"{base}/index.html?line=17")
    page.wait_for_function("() => window.startRun && !document.getElementById('menu').classList.contains('hidden')")
    page.evaluate("() => { window.began = performance.now(); void window.startRun({ sounds: 'jnd.t2r6004', traffic: 'off', seed: 1, trip: 40 }).then(() => { window.took = performance.now() - window.began; }); }")
    try:
        page.wait_for_function("() => window.took", timeout=90000)
    except Exception:
        check(False, f"files unanswered: the shift never began in 90 s: {len(held)} of {len(asked)} held")
    else:
        took = page.evaluate("() => window.took / 1000")
        check(LIMIT <= took < LIMIT + 60, f"files unanswered: the shift began {took:.1f} s after Start")
        a = late(page, "window.game.audio", "files unanswered", some=False)
        check(len(asked) == 1 and asked[0].endswith("/sounds.ogg.pack"), f"files unanswered: one file is asked for: {asked}")
        check(page.evaluate(SAID, "game"), "files unanswered: the shift says so")
        page.evaluate("async () => (await import('/src/missing.js')).missing('sounds:jnd.t2r6004')")  # (as from a ride before)
        page.evaluate("async () => { const S = await import('/src/audio.js'), A = window.game.audio; await S.takeSounds(A, { ...A.pack }); }")
        check(page.evaluate("() => window.missingParts.size") == 1, "files unanswered: what was missing before still is while they are on their way")
        try:
            page.wait_for_function("() => window.game.audio.announcements.source || window.game.audio.announcements.utterance", timeout=30000)
            heard = True
        except Exception:
            heard = False
        check(heard, "files unanswered: the first stop's announcement is heard all the same")
        answered.append(True)
        for r in held:
            r.continue_()
        page.evaluate("() => { window.took = 0; }")
        whole(page, "window.game.audio", "files unanswered", a)
        page.wait_for_function("() => window.missingParts.size === 0", timeout=10000)
        page.evaluate("() => { void window.startRun({ sounds: 'jnd.t2r6004', traffic: 'off', seed: 1, trip: 40 }).then(() => { window.took = 1; }); }")
        page.wait_for_function("() => window.took")
        check(not page.evaluate(SAID, "game"), "the next shift says nothing of them")
        page.context.close()

    # a file lost after the shift began
    page = opened(browser)
    state, first = {"lose": True}, []

    def lose(route):
        if not state["lose"]:
            route.continue_()
        elif first or not route.request.url.endswith(".ogg.pack"):
            route.fulfill(status=404, body="") if state.get("gone") else route.continue_()
        else:
            first.append(route)
    page.route(re.compile(r"/assets/jnd\.t2r6004/.*\.(wav|ogg|mp3|pack)$"), lose)
    page.goto(f"{base}/index.html?line=17")
    page.wait_for_function("() => window.startRun && !document.getElementById('menu').classList.contains('hidden')")
    start = "async () => { await window.startRun({ sounds: 'jnd.t2r6004', traffic: 'off', seed: 1, trip: 40 }); return [...window.missingParts]; }"
    check(page.evaluate(start) == [], "a file lost late: nothing missing as the shift begins")
    state["gone"] = True
    first[0].fulfill(status=404, body="")
    try:
        page.wait_for_function("() => window.missingParts.has('sounds:jnd.t2r6004')", timeout=30000)
        said = page.evaluate("() => window.game.messages.map((m) => m.text)")
    except Exception:
        said = None
    check(said is not None and any("sound" in s for s in said), f"a file lost late: the shift says so: {said}")
    state["lose"] = False
    check(page.evaluate(start) == [], "a file lost late: the next shift has it, nothing missing any more")
    browser.close()


def body(name, pw, base, check, shots=None):
    no_graphics(name, pw, base, check, shots)
    slow_sounds(name, pw, base, check, shots)


if __name__ == "__main__":
    names, shots = browsers(__doc__)
    sys.exit(run(names, lambda *a: body(*a, shots=shots), "starts said and not held up"))
