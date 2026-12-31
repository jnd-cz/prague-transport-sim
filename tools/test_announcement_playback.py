# SPDX-License-Identifier: AGPL-3.0-or-later
"""Browser smoke checks for #894, including a seeded autopilot approach on line 17."""
from contextlib import closing, contextmanager
import faulthandler
import json
from pathlib import Path
import re
import sys
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from announcements import OUTPUT, ROOT  # noqa: E402
from headless import serve, stop_server  # noqa: E402
import gpu  # noqa: E402
import menu_ui  # noqa: E402  (the menu's controls in their tabs, #896)

FIXTURE = """<!doctype html><html lang="en"><button id="start">Start</button>
<select id="selLine"><option>17</option></select>
<label hidden><span></span><select id="optAnnouncementVoice"></select></label>
<label hidden><span></span><select id="optAnnouncementDistance"></select></label>
<label hidden><span></span><input id="optAnnouncementVolume" type="range" min="0" max="100" step="5"><output></output></label>
<script type="module">
import { TramAudio, initAnnouncementMenu } from '/src/audio.js';
import { RideGame } from '/src/rideGame.js';
initAnnouncementMenu(() => 'en', () => {});
window.audio = new TramAudio();
window.RideGame = RideGame;
document.querySelector('#start').onclick = () => {
  audio.start();
  audio.setActive(true);
};
</script>"""

SPEECH_FIXTURE = """() => {
  const synth = new EventTarget();
  let voices = [];
  window.spoken = [];
  window.setVoices = list => { voices = list; synth.dispatchEvent(new Event('voiceschanged')); };
  synth.getVoices = () => voices;
  synth.speak = utterance => spoken.push(utterance);
  synth.cancel = () => spoken.at(-1)?.onerror();
  Object.defineProperty(window, 'speechSynthesis', {value: synth});
  window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
}"""

APPROACH = """i => {
  window.headless = true;
  const stop = game.stops[i];
  const announcements = game.audio.announcements;
  for (let n = 0; n < 9000 && !announcements.run.seen.has(i) && !game.finished; n++) {
    run.step(1 / 30, null, null, false);
  }
  return { name: stop.name, distance: stop.target - game.tram.s, seen: [...announcements.run.seen] };
}"""


def is_recording(request):
    return urlsplit(request.url).path.endswith(".pack")


class AnnouncementPlayback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, cls.url = serve(0)
        cls.addClassCleanup(stop_server, cls.server)
        cls.pw = cls.enterClassContext(sync_playwright())
        cls.chromium = None
        cls.lines = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))["lines"]
        cls.stops = cls.lines["17"]

    @classmethod
    @contextmanager
    def fixture_page(cls, **options):
        if cls.chromium is None:
            cls.chromium = gpu.in_english(cls.pw.chromium.launch())
            cls.addClassCleanup(cls.chromium.close)
        with closing(cls.chromium.new_page(**options)) as page:
            yield page

    def test_browser_czech_voice(self):
        with self.fixture_page() as page:
            page.add_init_script(f"({SPEECH_FIXTURE})()")
            path = "/announcement-browser-voice"
            page.route(self.url + path, lambda route: route.fulfill(body=FIXTURE, content_type="text/html"))
            requests = []
            page.on("request", lambda request: requests.append(request.url) if is_recording(request) else None)
            page.goto(self.url + path)
            page.wait_for_function("() => window.audio")
            option = page.locator('#optAnnouncementVoice option[value="browser"]')
            self.assertEqual(option.count(), 0)
            page.evaluate("""setVoices([
                {name: 'English', lang: 'en-GB', default: true},
                {name: 'Online Czech', lang: 'cs-CZ'},
                {name: 'Local Czech', lang: 'cs-CZ', localService: true},
            ])""")
            self.assertEqual(option.text_content(), "Browser Czech voice (Local Czech)")
            menu_ui.select(page, "#optAnnouncementVoice", "browser")
            page.click("#start")
            page.evaluate("stops => audio.announcements.prepareRun('17', stops, 24)", self.stops)
            page.wait_for_function("() => spoken.length === 1")
            self.assertEqual(page.evaluate("[spoken[0].text, spoken[0].voice.name, spoken[0].rate, spoken[0].volume]"),
                             ["Čechův most. Výstup do vozovky. Příští zastávka... Štrosmajerovo náměstí.", "Local Czech", 0.85, 1])
            page.evaluate("audio.setActive(false)")
            self.assertTrue(page.evaluate("!audio.announcements.utterance"))
            page.locator("#optAnnouncementVolume").evaluate("el => { el.value = '45'; el.dispatchEvent(new Event('input')); }")
            page.evaluate("audio.setActive(true)")
            self.assertEqual(page.evaluate("spoken.length"), 2)
            self.assertEqual(page.evaluate("spoken.at(-1).volume"), 0.45)
            page.evaluate("""() => {
                spoken.at(-1).onend();
                audio.announcements.preload(26);
                audio.announcements.approach(25, 99, false);
            }""")
            self.assertTrue(page.evaluate("spoken.at(-1).text.startsWith('Štrosmajerovo náměstí.')"))
            page.evaluate("audio.setMuted(true)")
            self.assertTrue(page.evaluate("!audio.announcements.utterance"))
            page.evaluate("audio.announcements.approach(26, 99, false); audio.setMuted(false)")
            self.assertEqual(page.evaluate("spoken.length"), 3)
            page.evaluate("stops => audio.announcements.prepareRun('17', stops, stops.length - 1)", self.stops)
            page.wait_for_function("() => spoken.length === 4")
            self.assertTrue(page.evaluate("spoken.at(-1).text.endsWith('Konečná zastávka, prosíme, vystupte.')"))
            page.evaluate("""() => {
                const name = 'Nákladové nádraží Žižkov';
                audio.announcements.prepareRide([{id: 'U469Z1P', name}, {id: 'U469Z3P', name}], 0);
                audio.announcements.announce(0);
            }""")
            page.wait_for_function("() => spoken.length === 5")
            self.assertEqual(page.evaluate("spoken.at(-1).text"),
                             "Nákladové nádraží Žižkov. Příští zastávka... Nákladové nádraží Žižkov v Olšanské ulici.")
            self.assertEqual(requests, [])
            page.evaluate("setVoices([{name: 'English', lang: 'en-GB'}])")
            self.assertEqual(option.count(), 0)

    def test_android_browser_czech_next_stop(self):
        with self.fixture_page(**self.pw.devices["Pixel 7"]) as page:
            page.add_init_script(f"({SPEECH_FIXTURE})();")
            path = "/announcement-android-voice"
            page.route(self.url + path, lambda route: route.fulfill(body=FIXTURE, content_type="text/html"))
            page.goto(self.url + path)
            page.wait_for_function("() => window.audio")
            page.evaluate("setVoices([{name: 'Android Czech', lang: 'cs-CZ', localService: true}])")
            menu_ui.select(page, "#optAnnouncementVoice", "browser")
            page.click("#start")
            page.evaluate("stops => audio.announcements.prepareRun('17', stops, 24)", self.stops)
            page.wait_for_function("() => spoken.length === 1")
            self.assertEqual(page.evaluate("spoken[0].text"), "Čechův most. Výstup do vozovky. Příští zastávka: Štrosmajerovo náměstí.")

    def recording_page(self, page, path, czech, answer):
        """The fixture page with a recorded voice chosen, whose file `answer(route)` gives, and with or without a Czech system voice."""
        page.add_init_script(f"({SPEECH_FIXTURE})()")
        page.route(self.url + path, lambda route: route.fulfill(body=FIXTURE, content_type="text/html"))
        page.route(re.compile(r"/assets/announcements/[^/]+\.pack\?"), answer)
        page.goto(self.url + path)
        page.wait_for_function("() => window.audio")
        page.evaluate("czech => setVoices(czech ? [{name: 'Local Czech', lang: 'cs-CZ'}] : [{name: 'English', lang: 'en-GB'}])", czech)
        page.click("#start")
        page.evaluate("stops => audio.announcements.prepareRun('17', stops, 24)", self.stops)
        page.wait_for_function("() => audio.announcements.current")

    def test_a_late_recording_is_spoken_by_the_system(self):
        """A recording on its way for longer than SPEECH_WAIT: the browser's Czech voice says the call; the next is recorded again (#1605)."""
        held = []
        with self.fixture_page() as page:
            self.recording_page(page, "/announcement-late", True, held.append)
            self.assertEqual(page.evaluate("spoken.length"), 0)
            page.wait_for_function("() => spoken.length === 1", timeout=15000)
            self.assertEqual(page.evaluate("[spoken[0].text, spoken[0].voice.name]"),
                             ["Čechův most. Výstup do vozovky. Příští zastávka... Štrosmajerovo náměstí.", "Local Czech"])
            # (the recording comes while it is spoken: not said twice)
            for route in held:
                route.fulfill(body=(OUTPUT / urlsplit(route.request.url).path.split("/")[-1]).read_bytes())
            page.evaluate("async () => { await audio.announcements.run.preloads.get(24).get('Aoede'); }")
            self.assertEqual(page.evaluate("[spoken.length, !!audio.announcements.source]"), [1, False])
            page.evaluate("spoken[0].onend(); audio.announcements.approach(25, 99, false)")
            page.wait_for_function("() => audio.announcements.current?.i === 25 && audio.announcements.source")
            self.assertEqual(page.evaluate("spoken.length"), 1)

    def test_a_lost_recording_is_spoken_by_the_system(self):
        with self.fixture_page() as page:
            self.recording_page(page, "/announcement-lost", True, lambda route: route.fulfill(status=404, body=""))
            page.wait_for_function("() => spoken.length === 1", timeout=15000)
            self.assertTrue(page.evaluate("spoken[0].text.startsWith('Čechův most.')"))

    def test_a_late_recording_without_a_czech_voice_still_plays(self):
        held = []
        with self.fixture_page() as page:
            self.recording_page(page, "/announcement-late-no-voice", False, held.append)
            page.wait_for_timeout(4000)
            self.assertEqual(page.evaluate("[spoken.length, audio.announcements.current?.i]"), [0, 24])
            for route in held:
                route.fulfill(body=(OUTPUT / urlsplit(route.request.url).path.split("/")[-1]).read_bytes())
            page.wait_for_function("() => audio.announcements.source")
            self.assertEqual(page.evaluate("spoken.length"), 0)

    def test_shared_cache_and_changed_itinerary(self):
        with self.fixture_page() as page:
            path = "/announcement-cache"
            page.route(self.url + path, lambda route: route.fulfill(body=FIXTURE, content_type="text/html"))
            cold = []
            page.on("request", lambda r: cold.append((urlsplit(r.url).path.split("/")[-1], r.headers.get("range")))
                    if is_recording(r) else None)
            page.goto(self.url + path)
            page.wait_for_function("() => window.audio")
            page.click("#start")
            for number, stops in self.lines.items():
                page.evaluate("([number, stops]) => audio.announcements.prepareRun(number, stops, stops.length - 2)",
                              [number, stops])
                page.wait_for_function("() => audio.announcements.source")
                self.assertEqual(page.evaluate("audio.announcements.run.calls.at(-1).at(-1)"), "terminus")
                page.evaluate("""async () => {
                    const run = audio.announcements.run;
                    await Promise.all(run.reader.clips.values());
                }""")
            self.assertEqual(cold, [("aoede.opus.pack", None)])
            urls = page.evaluate("""async () => {
                const cache = await audio.announcements.run.reader.cache;
                return (await cache.keys()).map(request => request.url);
            }""")
            self.assertEqual(len(urls), 1)
            self.assertTrue(urls[0].split("?")[0].endswith("/aoede.opus.pack"))
            page.reload()
            page.wait_for_function("() => window.audio")
            page.click("#start")
            requests = []
            page.on("request", lambda request: requests.append(request.url) if is_recording(request) else None)
            page.evaluate("""audio.announcements.prepareRun('diversion',
                [{name: 'Biskupcova'}, {name: 'Zvonařka'}], 0)""")
            page.wait_for_function("() => audio.announcements.source")
            self.assertEqual(page.evaluate("audio.announcements.run.calls[0].includes('next')"), True)
            self.assertEqual(requests, [])

    def test_mp3_fallback_when_opus_cannot_decode(self):
        with self.fixture_page() as page:
            path = "/announcement-mp3-fallback"
            page.route(self.url + path, lambda route: route.fulfill(body=FIXTURE, content_type="text/html"))
            def undecodable_opus(route):
                name = urlsplit(route.request.url).path.split("/")[-1]
                route.fulfill(body=bytes((OUTPUT / name).stat().st_size))

            page.route(re.compile(r"/assets/announcements/[^/]+\.opus\.pack\?"), undecodable_opus)
            requests = []
            page.on("request", lambda r: requests.append(urlsplit(r.url).path.split("/")[-1])
                    if is_recording(r) else None)
            page.goto(self.url + path)
            page.wait_for_function("() => window.audio")
            page.click("#start")
            page.evaluate("stops => audio.announcements.prepareRun('17', stops, stops.length - 2)", self.stops)
            page.wait_for_function("() => audio.announcements.run.pack")
            page.evaluate("""async () => {
                const run = audio.announcements.run;
                if (!(await Promise.all([...run.preloads.values()].flatMap(v => [...v.values()]))).every(Boolean))
                  throw new Error('MP3 fallbacks did not decode');
            }""")
            page.wait_for_function("() => audio.announcements.source")
            self.assertEqual(requests, ["aoede.opus.pack", "aoede.mp3.pack"])

    def test_platform_clips_on_diversions(self):
        with self.fixture_page() as page:
            page.goto(self.url + "/assets/announcements/manifest.json")
            result = page.evaluate("""async () => {
                const {callsForRun} = await import('/src/audio.js');
                const pack = await (await fetch('/assets/announcements/manifest.json')).json();
                const name = 'Nákladové nádraží Žižkov';
                const stops = ['U469Z1P', 'U469Z2P', 'U469Z3P', 'U469Z4P', 'unknown'].map(id => ({id, name}));
                const calls = callsForRun(pack, 'city', stops);
                // (a line file's calls, the last at the other platform)
                pack.lines['9'] = [pack.lines['9'][0], {id: 'U469Z4P', name, request: false}];
                const diverted = pack.lines['9'].map(s => s.name === name ? {...s, id: 'U469Z1P'} : s);
                return [calls.map(c => c[0]), calls.slice(0,-1).map(c => c[2]),
                        callsForRun(pack, '9', diverted)[1][0]];
            }""")
            pack = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
            base = pack["names"]["Nákladové nádraží Žižkov"]
            variant = pack["platformClips"]["U469Z3P"]
            expected = [base, base, variant, variant, base]
            self.assertEqual(result, [expected, expected[1:], base])

    def test_what_a_call_says(self):
        """The order of a call's parts, and a platform's notices on a run, a free ride and a prebuilt line (#894)."""
        with self.fixture_page() as page:
            page.goto(self.url + "/assets/announcements/manifest.json")
            result = page.evaluate("""async () => {
                const {callsForRun} = await import('/src/audio.js');
                const pack = await (await fetch('/assets/announcements/manifest.json')).json();
                const made = { names: { First: 'f', Transfer: 't', Last: 'l' }, lines: { 9: [
                  { id: 'a', name: 'First', request: false }, { id: 'b', name: 'Transfer', request: true },
                  { id: 'c', name: 'Last', request: false }] },
                  notices: { b: { metro: [17000, 86500], train: [20000, 80000], road: true }, c: { metro: [17000, 86500] } } };
                const line = made.lines[9].map(({ name, request }) => ({ name, request }));
                const city = made.lines[9].map((s) => ({ ...s, last: s.id === 'c' }));
                const at = (dep) => callsForRun(made, 'city', city.map((s) => ({ ...s, dep })))[1].slice(2, -2);
                const trips = [{ ...city[1], last: false }, { ...city[2] }, { ...city[1] }, { ...city[2] }].map((s) => ({ ...s, dep: 43200 }));
                const plain = (calls) => calls.map((c) => c.filter((k) => !k.startsWith('stop-')));
                // the tester's ride (line 8 from Florenc) and the same platforms on a free ride by day and at 2:00
                const ride = ['U689Z1P', 'U32Z1P', 'U480Z2P'].map((id, i) => ({ id, name: ['Florenc', 'Bílá labuť', 'Náměstí Republiky'][i] }));
                return {
                  line: callsForRun(made, '9', line), named: callsForRun(made, 'diversion', line),
                  city: callsForRun(made, 'city', city.map((s) => ({ ...s, dep: 43200 }))),
                  hours: [at(43200), at(18000), at(7200), at(86400), at(86400 + 600), at(600), at(null)],
                  first: callsForRun(made, 'city', trips).map((c) => c.includes('road')),
                  road: callsForRun(made, 'city', [city[0], ...trips.slice(0, 2)]).map((c) => c.includes('road')),
                  free: plain(callsForRun(pack, 'city', ride, 'x', 43200)), night: plain(callsForRun(pack, 'city', ride, 'x', 7200)),
                };
            }""")
        whole = [["f", "next", "t", "next-request"], ["t", "request", "metro", "train", "road", "next", "l"], ["l", "metro", "terminus"]]
        self.assertEqual(result["line"], whole)
        self.assertEqual(result["city"], whole)
        self.assertEqual(result["named"], [whole[0], ["t", "request", "next", "l"], ["l", "terminus"]])
        self.assertEqual(result["hours"], [["metro", "train", "road"], ["metro", "road"], ["road"], ["metro", "road"], ["road"], ["road"],
                                           ["metro", "train", "road"]])
        # (nobody gets off where a trip starts: the ride's first stop, and the next trip's in a shift)
        self.assertEqual(result["first"], [False, False, False, False])
        self.assertEqual(result["road"], [False, True, False])
        self.assertEqual(result["free"], [["metro", "next"], ["next"], ["metro"]])
        self.assertEqual(result["night"], [["next"], ["next"], []])

    def test_city_ride_replans_from_the_whole_pack(self):
        requests = []

        def pack_request(route):
            name = urlsplit(route.request.url).path.split("/")[-1]
            binary = (OUTPUT / name).read_bytes()
            header = route.request.headers.get("range")
            requests.append((name, header))
            route.fulfill(body=binary)

        with self.fixture_page() as page:
            path = "/announcements-city-ride"
            page.route(self.url + path, lambda route: route.fulfill(body=FIXTURE, content_type="text/html"))
            page.route(re.compile(r"/assets/announcements/[^/]+\.pack\?"), pack_request)
            page.goto(self.url + path)
            page.wait_for_function("() => window.RideGame")
            page.click("#start")
            page.evaluate("""() => {
                const stops = [
                    {id: 'a', name: 'Anděl', target: 0},
                    {id: 'b', name: 'Újezd', target: 280},
                ];
                const ride = {made: 1, route: {length: 400, pieces: []}, at: s => [s, 0]};
                const lists = {made: 1, switches: [], stops};
                window.rideGame = new RideGame({ride, lists, tram: {s: 0, v: 0}, audio, tracks: []});
            }""")
            page.wait_for_function("() => audio.announcements.run?.pack")
            page.evaluate("rideGame._announce()")
            page.wait_for_function("() => audio.announcements.source")
            page.evaluate("""async () => {
                const g = rideGame, a = audio.announcements;
                a.stopSource();
                a.current = null;
                g.ride.made++;
                g.lists.made++;
                g.lists.stops = [g.lists.stops[0], {id: 'U1121Z1P', name: 'U1121Z1P', target: 300}];
                g.sync();
                g._announce();
                const run = a.run;
                if (run.calls[1].length !== 1 || run.pack.segments[run.calls[1][0]].text !== 'Zvonařka.')
                    throw new Error('Diverted city stop or terminus was wrong');
                if (!await run.preloads.get(1).get('Aoede')) throw new Error('Diverted stop was not preloaded');
            }""")
            self.assertEqual(requests, [("aoede.opus.pack", None)])
            requests.clear()
            page.context.set_offline(True)
            page.evaluate("""() => {
                rideGame.tram.s = 10;
                rideGame._announce();
                rideGame.tram.s = 201;
                rideGame._announce();
            }""")
            page.wait_for_function("() => audio.announcements.current?.i === 1 && audio.announcements.source")
            self.assertEqual(requests, [])

    def test_authored_catalogue_controls_the_voice_menu(self):
        manifest = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        user_voice = "Hlas od Jany"
        manifest["voices"] = [user_voice]
        manifest["packs"] = {user_voice: manifest["packs"]["Aoede"]}
        for segment in manifest["segments"].values():
            segment["clips"] = {user_voice: segment["clips"]["Aoede"]}
        with self.fixture_page() as page:
            path = "/announcement-author-voice"
            page.route(self.url + path, lambda route: route.fulfill(body=FIXTURE, content_type="text/html"))
            page.route("**/assets/announcements/manifest.json", lambda route: route.fulfill(json=manifest))
            page.goto(self.url + path)
            page.locator("#optAnnouncementVoice").select_option(user_voice)
            page.reload()
            page.wait_for_function("voice => document.querySelector('#optAnnouncementVoice').value === voice",
                                   arg=user_voice)
            page.click("#start")
            page.evaluate("stops => audio.announcements.prepareRun('17', stops, 0)", self.stops)
            page.wait_for_function("() => audio.announcements.source")
            self.assertEqual(page.evaluate("audio.announcements.current.voice"), user_voice)

    def test_every_clip_decodes(self):
        with self.fixture_page() as page:
            path = "/announcements-decode"
            page.route(self.url + path, lambda route: route.fulfill(body=FIXTURE, content_type="text/html"))
            page.goto(self.url + path)
            decoded = page.evaluate("""async () => {
                const base = '/assets/announcements/';
                const pack = await fetch(base + 'manifest.json').then(r => r.json());
                const ctx = new OfflineAudioContext(1, 1, 48000);
                let count = 0;
                const entries = Object.entries(pack.segments);
                for (const [voice, codecs] of Object.entries(pack.packs)) {
                    for (const [codec, file] of Object.entries(codecs)) {
                        const bytes = await fetch(base + file.path).then(r => r.arrayBuffer());
                        for (let i = 0; i < entries.length; i += 24) {
                            await Promise.all(entries.slice(i, i + 24).map(async ([key, segment]) => {
                                const [start, length] = segment.clips[voice][codec];
                                const audio = await ctx.decodeAudioData(bytes.slice(start, start + length));
                                if (!audio.getChannelData(0).some(sample => Math.abs(sample) > 0.005))
                                    throw new Error('Silent clip ' + key);
                                count++;
                            }));
                        }
                    }
                }
                return count;
            }""")
            segments = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))["segments"]
            self.assertEqual(decoded, len(segments) * 3 * 2)

    @unittest.skipUnless((ROOT / "data/city.placement.json").exists(), "needs the built city")
    def test_rendered_free_ride_starts_with_platform_announcement(self):
        with closing(gpu.launch(self.pw)[0]) as browser:
            page = browser.new_page(viewport={"width": 960, "height": 600})
            page.goto(self.url + "/?line=city&from=U1040Z1P", timeout=120000)
            page.wait_for_function("() => window.ride?.opened && ride.platform?.name === 'Anděl'", timeout=120000)
            page.keyboard.press("Shift")
            page.wait_for_function("""() => {
                const a = ride.audio.announcements;
                return a.source && a.run.stops[a.current.i].name === 'Anděl';
            }""", timeout=15000)

    def test_audio_lifecycle_and_settings(self):
        with self.fixture_page() as page:
            path = "/announcement-test"
            page.route(self.url + path, lambda route: route.fulfill(body=FIXTURE, content_type="text/html"))
            page.goto(self.url + path)
            page.wait_for_function("() => window.audio")
            page.click("#start")
            page.evaluate("stops => audio.announcements.prepareRun('17', stops, 1)", self.stops)
            page.wait_for_function("() => audio.announcements.current?.i === 1 && audio.announcements.source")
            page.evaluate("""async () => {
                const a = audio.announcements;
                a.preload(3);  // reached stop 2's platform
                await Promise.all([...a.run.preloads.get(2).values(), ...a.run.preloads.get(3).values()]);
                const prepared = await a.run.preloads.get(3).get('Aoede');
                if (prepared.length !== a.run.calls[3].length) throw new Error('Incomplete preload');
            }""")
            requests = []
            page.on("request", lambda request: requests.append(request.url) if is_recording(request) else None)
            page.context.set_offline(True)
            page.evaluate("""() => {
                for (const [i, distance] of [[1, 0], [2, 115], [2, 99], [2, 95]]) {
                    audio.announcements.approach(i, distance, distance === 0);
                }
            }""")
            self.assertEqual(page.evaluate("""() => {
                const a = audio.announcements;
                return [a.current.i, a.current.voice, [...a.run.seen]];
            }"""), [1, "Aoede", [1, 2]])
            page.evaluate("audio.setActive(false)")
            self.assertTrue(page.evaluate("!audio.announcements.source && audio.announcements.current.offset >= 0"))
            page.evaluate("audio.setActive(true)")
            page.wait_for_function("() => audio.announcements.source")
            page.evaluate("audio.setMuted(true)")
            self.assertEqual(page.evaluate("audio.announcements.output.gain.value"), 0)
            page.evaluate("audio.setMuted(false)")
            self.assertEqual(requests, [])
            page.context.set_offline(False)
            menu_ui.select(page, "#optAnnouncementVoice", "Algieba")
            page.evaluate("audio.announcements.preload(3)")
            page.evaluate("async () => { await audio.announcements.run.preloads.get(3).get('Algieba'); }")
            requests.clear()
            page.context.set_offline(True)
            menu_ui.select(page, "#optAnnouncementDistance", "0")
            page.evaluate("""() => {
                const a = audio.announcements;
                a.approach(3, 10, false);
                if (a.run.seen.has(3)) throw new Error('Early arrival announcement');
                a.approach(3, 0, true);
                a.approach(3, 0, true);
            }""")
            self.assertEqual(page.evaluate("[...audio.announcements.run.seen]"), [1, 2, 3])
            page.wait_for_function("() => audio.announcements.current?.voice === 'Algieba' && audio.announcements.source")
            self.assertEqual(page.evaluate("audio.announcements.current.i"), 3)
            self.assertEqual(requests, [])
            page.context.set_offline(False)
            menu_ui.select(page, "#optAnnouncementVoice", "Sulafat")
            page.evaluate("stops => audio.announcements.prepareRun('17', stops, stops.length - 2)", self.stops)
            page.wait_for_function("() => audio.announcements.source")
            last = len(self.stops) - 1
            page.evaluate("i => audio.announcements.approach(i, 0, true)", last)
            page.evaluate("audio.setActive(false, true)")
            page.wait_for_function("i => audio.announcements.current?.i === i && audio.announcements.source", arg=last)
            page.wait_for_function("() => !audio.announcements.current", timeout=20000)
            page.evaluate("""() => {
                audio.announcements.prepareRun('unknown', [{name: 'Uncatalogued stop'}], 0);
                audio.setActive(true);
            }""")
            page.wait_for_function("() => audio.announcements.run?.pack")
            self.assertTrue(page.evaluate("!audio.announcements.source && !audio.announcements.run.calls[0].length"))

    @unittest.skipUnless((ROOT / "data/line17.json").exists(), "needs the built line 17 data")
    def test_seeded_transfer_approach(self):
        with closing(gpu.launch(self.pw)[0]) as browser:
            page = browser.new_page(viewport={"width": 960, "height": 600})
            page.goto(self.url + "/?line=17", timeout=120000)
            page.wait_for_selector("#btnStart", state="visible", timeout=120000)
            menu_ui.select(page, "#selStop", "27")
            menu_ui.select(page, "#optAnnouncementVoice", "Sulafat")
            menu_ui.check(page, "#optAuto")
            page.evaluate("window.runSeed = 894")
            page.click("#btnStart")
            # (window.game first: the shift's start awaits its sound pack, the hybrid's default since #1202)
            page.wait_for_function("() => window.game && game.autopilot && game.audio.active", timeout=120000)
            page.wait_for_function("() => game.audio.announcements.current?.i === 27 && game.audio.announcements.source")
            seen_at = page.evaluate(APPROACH, 28)
            self.assertEqual(seen_at["name"], "Nádraží Holešovice")
            self.assertEqual(seen_at["seen"], [27, 28])
            self.assertGreater(seen_at["distance"], 99)
            self.assertLessEqual(seen_at["distance"], 100)
            page.wait_for_function("() => game.audio.announcements.current?.i === 28 && game.audio.announcements.source")
            page.evaluate("""async () => {
                for (let n = 0; n < 9000 && !game.stops[28].arrived; n++) run.step(1 / 30, null, null, false);
                const voices = game.audio.announcements.run.preloads.get(29);
                if (!voices || !(await Promise.all(voices.values())).every(Boolean)) {
                  throw new Error('Arrival at the previous stop did not preload the next announcement');
                }
            }""")
            page.context.set_offline(True)
            page.evaluate("""() => {
                const timing = document.querySelector('#optAnnouncementDistance');
                timing.value = '50';
                timing.dispatchEvent(new Event('change'));
            }""")
            ordinary = page.evaluate(APPROACH, 29)
            self.assertEqual(ordinary["name"], "Trojská")
            self.assertEqual(ordinary["seen"], [27, 28, 29])
            self.assertGreater(ordinary["distance"], 49)
            self.assertLessEqual(ordinary["distance"], 50)
            page.wait_for_function("() => game.audio.announcements.current?.i === 29 && game.audio.announcements.source")
            page.context.set_offline(False)
            page.evaluate("""async () => {
                const timing = document.querySelector('#optAnnouncementDistance');
                timing.value = '0';
                timing.dispatchEvent(new Event('change'));
                await window.startRun({ startStop: 35, autopilot: true, seed: 894 });
                game.audio.setActive(true);
            }""")
            terminus = page.evaluate(APPROACH, 36)
            self.assertEqual(terminus["name"], "Vozovna Kobylisy")
            self.assertEqual(terminus["seen"], [35, 36])
            self.assertTrue(page.evaluate("game.stops[36].arrived"))
            page.evaluate("game.audio.setActive(false, true)")
            page.wait_for_function("() => game.audio.announcements.current?.i === 36 && game.audio.announcements.source")
            print(f"Seed 894 trigger distances: transfer {seen_at['distance']:.1f} m, "
                  f"ordinary {ordinary['distance']:.1f} m, terminus on arrival ({terminus['distance']:.1f} m).")


if __name__ == "__main__":
    faulthandler.dump_traceback_later(360, exit=True)
    unittest.main(verbosity=2)
