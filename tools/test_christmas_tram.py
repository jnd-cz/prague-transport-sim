# SPDX-License-Identifier: AGPL-3.0-or-later
"""The season's decorated trams (#1547): python -P -E tools/test_christmas_tram.py
The season's days against the operator's two last seasons, the day's pick, the strings' places and what a model is
given, in a page of its own on a free port; from the sources, that the drawing loads on a day of the season alone;
and on the city's page with the clock set, that an ordinary ride on the game's own timetable goes by today's date
and a seeded one by the timetable's day."""
import functools
import http.server
import os
import re
import sys
import threading
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


class Page(http.server.SimpleHTTPRequestHandler):
    """The checkout, and an empty page with the game's own importmap."""

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/__christmas.html":
            return super().do_GET()
        maps = re.search(r'<script type="importmap">.*?</script>', read("index.html"), re.S).group(0)
        body = f"<!doctype html><meta charset=utf-8>{maps}".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


RUN = '''async () => {
  const S = await import('/src/season.js'), C = await import('/src/christmasTram.js'), { pragueToday } = await import('/src/runCards.js');
  const { makeT3 } = await import('/src/models.js');
  const day = (ms) => new Date(ms).toISOString().slice(0, 10);
  const vehicles = [];
  for (let line = 1; line <= 26; line++) for (let run = 1; run <= 20; run++) vehicles.push({ line: String(line), run, cars: line === 23 ? 1 : 2 });
  const first = '2026-10-21', look = (o) => S.lookDay({ today: '2026-12-25', ...o });
  const names = (d, v = vehicles) => [...C.pick(v, d)].map(([x, style]) => `${style} ${x.line}/${x.run}`);
  const car = async (model, k) => {
    const m = model.userData.cars[k].children.filter((o) => o.name === 'christmas-lights');
    const at = [], col = [], M = new (await import('three')).Matrix4();
    if (m.length === 1) for (let i = 0; i < m[0].count; i++) { m[0].getMatrixAt(i, M); at.push([M.elements[12], M.elements[13], M.elements[14]]); col.push([...m[0].instanceColor.array.slice(3 * i, 3 * i + 3)]); }
    return { meshes: m.length, at, col };
  };
  const single = makeT3({ line: '23', cars: 1, run: '602', dest: null }), pair = makeT3({ line: '9', cars: 2, run: '804', dest: null });
  const t0 = performance.now();
  C.dress(single, 'single'); C.dress(pair, 'pair'); C.dress(pair, 'pair');
  const f = C.festive(vehicles, '2026-12-24');
  return {
    advent: [2025, 2026, 2027].map((y) => day(S.firstAdvent(y))),
    on: ['2026-11-29', '2026-12-24', '20261224', '2026-12-31', '2027-01-01', '2027-01-06', '2025-11-30'].map(S.christmasSeason),
    off: ['2026-11-28', '2027-01-07', '2026-07-01', '2025-11-29', '', null, 'tomorrow'].map(S.christmasSeason),
    thursday: names('2026-12-24'), again: names('20261224'), saturday: names('2026-12-26'), friday: names('2026-12-25'),
    listed21: names('2026-12-29'), listed9: names('2026-12-30'), lacks: names('2026-12-28'), no21: names('2026-12-29', vehicles.filter((v) => v.line !== '21')),
    newYear: names('2027-01-01'), school: names('2027-01-04'), last: names('2027-01-06'), monday: names('2026-12-07'), tuesday: names('2026-12-08'), weekend: names('2026-12-12'),
    stretches: names('2026-12-24', [...vehicles, { line: '9', run: 4, cars: 2 }, { line: 23, run: '7', cars: 1 }]),
    no23: names('2026-12-24', vehicles.filter((v) => v.line !== '23')), none: names('2026-12-24', []),
    single: await car(single, 0), lead: await car(pair, 0), trailer: await car(pair, 1), ms: Math.round(performance.now() - t0),
    runs: f.runs, has: vehicles.filter((v) => f.has(v)).length, ruled: C.festive(vehicles, '2026-12-07').runs,
    days: Object.entries(C.LISTED).map(([d, runs]) => [d, S.christmasSeason(d), runs.every((r) => r === null || /^\\d+\\/\\d+$/.test(r))]),
    // (as tools/test_city_light.py LOOK_DAY, #1557: the same rule read by the light)
    look: [look({ day: first }), look({}), look({ asked: first, day: first, standIn: first }), look({ asked: first, day: first }),
      look({ asked: '2026-10-23', day: '2026-10-23', standIn: first }), look({ asked: '2026-12-28', day: first, standIn: first }),
      look({ asked: 'x', day: first, standIn: first }), look({ asked: first, day: first, standIn: first, fixed: true }), look({ day: first, fixed: true })],
    today: [[11, 24, 22, 59], [11, 24, 23, 0], [5, 30, 21, 59], [5, 30, 22, 0]].map(([m, d, h, min]) => pragueToday(new Date(Date.UTC(2026, m, d, h, min)))),
  };
}'''


class ChristmasTram(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = serve.Server(("127.0.0.1", 0), functools.partial(Page, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}/__christmas.html")
                cls.got = page.evaluate(RUN)
                browser.close()
        finally:
            server.shutdown()

    def test_the_season_is_the_operators(self):
        """30 November 2025 to 6 January 2026 and 29 November 2026 to 6 January 2027, as announced."""
        self.assertEqual(self.got["advent"], ["2025-11-30", "2026-11-29", "2027-11-28"])
        self.assertEqual(self.got["on"], [True] * 7)
        self.assertEqual(self.got["off"], [False] * 7)

    def test_a_listed_day_has_the_operators_runs(self):
        """The runs the operator's page names for a day (dpp.cz/vanoce, read 2026-12-24 and 2026-12-31): Thursday 24 December 2026 ran a
        Saturday's timetable with 8083 on 23/7 (not the working days' 23/2) and the pair on 9/4; the holidays 23/10; the
        pair on line 21 on 29 December, 8083 that day on its standing run; on 1 January, a Sunday's timetable, 8083 on the
        weekend's; the pair on line 15 on 4 January and on 9/11 on the last day; every vehicle of a listed run."""
        g = self.got
        self.assertEqual(g["thursday"], ["single 23/7", "pair 9/4"])
        self.assertEqual(g["thursday"], g["again"])
        self.assertEqual(g["friday"], ["single 23/10", "pair 9/4"])
        self.assertEqual(g["saturday"], ["single 23/10", "pair 9/4"])
        self.assertEqual(g["listed21"], ["single 23/2", "pair 21/5"])
        self.assertEqual(g["listed9"], ["single 23/2", "pair 9/14"])
        self.assertEqual(g["newYear"], ["single 23/13", "pair 9/4"])
        self.assertEqual(g["school"], ["single 23/2", "pair 15/13"])
        self.assertEqual(g["last"], ["single 23/2", "pair 9/11"])
        # (a run cut at a depot break is two vehicles; the line a string or a number, the run too)
        self.assertEqual(g["stretches"], ["single 23/7", "single 23/7", "pair 9/4", "pair 9/4"])
        self.assertEqual(g["runs"], ["single on 23/7 (the operator's list of the day)", "pair on 9/4 (the operator's list of the day)"])
        self.assertEqual(g["has"], 2)
        self.assertEqual(len(g["days"]), 15)
        for day, in_season, well_formed in g["days"]:
            self.assertTrue(in_season and well_formed, day)

    def test_another_day_goes_by_the_rule(self):
        """Off the list 8083's run of line 23 is the operator's standing one (2 on working days, 13 on Saturdays and
        Sundays) and the pair's a two-car run of line 9 by the day, the same for everybody; so is a listed day whose run
        the timetable lacks; without line 23 no single car of this made-up day stands in, with no trams none."""
        g = self.got
        self.assertEqual(g["monday"][0], "single 23/2")
        self.assertEqual(g["weekend"][0], "single 23/13")
        for name in ("monday", "tuesday", "weekend", "no21", "lacks"):  # (28 December's 9/26: this made-up day ends at run 20)
            self.assertEqual(len(g[name]), 2, name)
            self.assertRegex(g[name][1], r"^pair 9/\d+$", name)
        self.assertNotEqual(g["monday"][1], g["tuesday"][1])
        self.assertEqual(g["no21"][0], "single 23/2")
        self.assertRegex(g["ruled"][0], r"^single on 23/2 \(the operator's standing run\)$")
        self.assertRegex(g["ruled"][1], r"^pair on 9/\d+ \(picked by the date\)$")
        self.assertEqual(g["no23"], ["pair 9/4"])  # (every other car of this made-up day is a pair: no single to stand in)
        self.assertEqual(g["none"], [])

    def test_one_draw_a_car_laid_on_the_body(self):
        g = self.got
        for name in ("single", "lead", "trailer"):
            c = g[name]
            self.assertEqual(c["meshes"], 1, name)  # (and the second dress of the pair added none)
            self.assertGreater(len(c["at"]), 900, name)
            self.assertLess(len(c["at"]), 3500, name)
            for x, y, z in c["at"]:
                self.assertLessEqual(abs(x), 1.36, (name, x, y, z))
                self.assertLessEqual(abs(z), 7.15, (name, x, y, z))
                self.assertTrue(0.3 <= y <= 3.1, (name, x, y, z))
                # proud of the body, not inside it: on a side or on an end
                self.assertTrue(abs(x) > 0.8 or abs(z) > 5.6, (name, x, y, z))
                # (round the front's corners with the body, not on the headlights' hidden beams before it, #1554)
                if abs(x) >= 0.85 and y < 1.45:
                    self.assertLessEqual(z, 6.86, (name, x, y, z))
        self.assertLess(g["ms"], 3000)

    def test_the_strings_are_where_the_film_shows_them(self):
        g = self.got
        at, col = g["single"]["at"], g["single"]["col"]
        band = [p for p in at if p[1] >= 2.6]
        self.assertGreater(len(band), 500)  # the roof band is most of it
        self.assertFalse([p for p in band if p[2] > 6.5 and abs(p[0]) < 0.42], "the band is parted at the destination box")
        doors = [(-6.04, -4.71), (-1.41, -0.10), (4.71, 6.03)]  # (src/t3simple.js DOORS, the right side: x < 0)
        on_leaf = [p for p in at if p[0] < -1.1 and 0.5 < p[1] < 2.55 and any(a + 0.1 < p[2] < b - 0.1 for a, b in doors)]
        self.assertEqual(on_leaf, [], "nothing hangs on a door's leaves")
        self.assertTrue([p for p in at if p[0] > 1.1 and abs(p[1] - 1.66) < 0.03 and 0.2 < p[2] < 1.4], "a window's sill on the left")
        self.assertFalse([p for p in at if p[1] < 0.6], "8083 has no strip along the skirt")
        self.assertTrue([p for p in g["lead"]["at"] if p[1] < 0.6 and abs(p[0]) > 1.1], "the pair has")
        self.assertTrue(all(c[2] > c[0] for c in col), "8083 is cold white throughout")
        self.assertTrue(any(c[0] > c[2] + 0.3 for c in g["lead"]["col"]), "the pair's band is golden")

    def test_the_drawing_loads_on_a_day_of_the_season_alone(self):
        """No script of the game imports the drawing at its start: only the city's page asks for it, behind the season."""
        for name in os.listdir(os.path.join(ROOT, "src")):
            if name.endswith(".js") and name != "greasingCarModel.js":  # (the greasing car's model hangs its strings with it, #1554)
                self.assertNotRegex(read(f"src/{name}"), r"(?m)^import .*(christmasTram|greasingCar|greasingCarModel)\.js", name)
        drive = read("src/cityDrive.js")
        self.assertRegex(drive, r"if \(christmasSeason\(look\)\) \{\s*import\('\./christmasTram\.js'\)")
        self.assertRegex(drive, r"if \(!christmasSeason\(look\)\) return null;[^{}]*\{\s*const \{ greasingCar \} = await import\('\./greasingCar\.js'\)")
        self.assertEqual(drive.count("greasingCar.js"), 1)
        self.assertNotIn("three", re.findall(r"(?m)^import .*$", read("src/season.js")).__repr__())

    def test_the_looks_day_is_the_day_picked_else_todays(self):
        """The game ships one timetable, weeks old: with no day asked for, or only the stand-in the picker offers where
        no timetable covers today, the look goes by today's date in Prague; a day picked on purpose stays, the game's
        first day too where it is no stand-in; a seeded, headless or performance ride keeps the day read (the
        maintainer, 25 December 2026; the rule is the light's, #1557)."""
        self.assertEqual(self.got["look"], ["2026-12-25"] * 3 + ["2026-10-21", "2026-10-23", "2026-12-28", "2026-12-25", "2026-10-21", "2026-10-21"])
        # (Prague's day turns at 23:00 UTC in winter and at 22:00 in summer)
        self.assertEqual(self.got["today"], ["2026-12-24", "2026-12-25", "2026-06-30", "2026-07-01"])


AT = (4673.84, -1830.48)  # (tools/test_city_trams.py's place: trams near at 8:00)
# A page a program drives keeps the timetable's day (src/cityDrive.js dayFixed): this makes it a player's browser.
PLAYER = "Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => false })"


class TheRidesDay(unittest.TestCase):
    """The city's page with the browser's clock set: which day its Christmas trams go by."""

    @classmethod
    def setUpClass(cls):
        server = serve.Server(("127.0.0.1", 0), functools.partial(Page, directory=ROOT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.got = {}
        try:
            with sync_playwright() as p:
                browser = gpu.launch(p)[0]
                for name, now, more in (("december", "2026-12-25T10:00:00Z", ""), ("july", "2026-07-01T10:00:00Z", ""),
                                        ("seeded", "2026-12-25T10:00:00Z", "&seed=1"), ("picked", "2026-12-25T10:00:00Z", "&day=2026-10-23"),
                                        ("driven", "2026-12-25T10:00:00Z", "")):
                    page = browser.new_page()
                    page.set_default_timeout(120000)
                    if name != "driven":
                        page.add_init_script(PLAYER)
                    said, asked = [], []
                    page.on("console", lambda m, said=said: said.append(m.text))
                    page.on("request", lambda r, asked=asked: asked.append(r.url))
                    page.clock.set_fixed_time(now)
                    page.goto(f"http://127.0.0.1:{server.server_port}/?line=city&at={AT[0]},{AT[1]}&time=08:00{more}", timeout=120000)
                    try:
                        page.wait_for_function("() => window.ride")
                    except Exception as e:  # (which of the five, and what the page last said)
                        raise AssertionError(f"{name}: no ride ({type(e).__name__}); the page said {said[-6:]}") from None
                    if name == "december":
                        for _ in range(100):
                            if any("Christmas trams of" in s for s in said):
                                break
                            page.wait_for_timeout(200)
                    else:
                        page.wait_for_timeout(3000)
                    cls.got[name] = {"said": [s for s in said if "Christmas" in s], "timetable": [s for s in said if "vehicles of" in s],
                                     "drawing": [u for u in asked if u.endswith("christmasTram.js")]}
                    page.close()
                browser.close()
        finally:
            server.shutdown()

    def test_an_ordinary_ride_in_december_shows_them(self):
        g = self.got["december"]
        self.assertEqual(len(g["said"]), 1, g)
        self.assertRegex(g["said"][0], r"^free ride: Christmas trams of 2026-12-25 \(the timetable's day is \d{4}-\d\d-\d\d\): single on 23/\d+ \(")
        self.assertEqual(len(g["drawing"]), 1)

    def test_an_ordinary_ride_in_july_does_not(self):
        g = self.got["july"]
        self.assertTrue(g["timetable"], "the timetable's trams were read")
        self.assertEqual((g["said"], g["drawing"]), ([], []))

    def test_a_seeded_ride_keeps_the_timetables_day(self):
        """`&seed=` with `&at=`: the ride tools/headless.py drives. The shipped timetable's day is outside the season."""
        g = self.got["seeded"]
        self.assertTrue(g["timetable"], "the timetable's trams were read")
        self.assertEqual((g["said"], g["drawing"]), ([], []))

    def test_a_page_a_program_drives_keeps_the_timetables_day(self):
        """The same address as December's ordinary ride, in a browser that says a program drives it: every page test's.
        Nothing of the season: such a ride is the same all year."""
        g = self.got["driven"]
        self.assertTrue(g["timetable"], "the timetable's trams were read")
        self.assertEqual((g["said"], g["drawing"]), ([], []))

    def test_a_day_picked_on_purpose_stays(self):
        """`&day=2026-10-23`, a day of the game's own timetable that is not the picker's stand-in (its first day)."""
        g = self.got["picked"]
        self.assertTrue(g["timetable"] and "2026-10-23" in g["timetable"][0], g)
        self.assertEqual((g["said"], g["drawing"]), ([], []))


if __name__ == "__main__":
    unittest.main()
