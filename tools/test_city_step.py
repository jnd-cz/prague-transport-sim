# SPDX-License-Identifier: AGPL-3.0-or-later
"""The city's simulation step keeps to its side of the boundary (#37 stage 2; src/cityStep.js,
docs/decisions/2026-12-20-simulation-worker.md): python -I tools/test_city_step.py

Reads the sources, runs nothing. The step's module, the game's rules and every module they import: none imports
three.js, none names `document`, `window`, `localStorage`, a wall clock or `Math.random`, but for the two named in
EXCEPT with what they may name. The two classes the page hands over that still draw as well (the timetable's trams, the
cars and walkers) are listed with their drawing imports: stage 3 splits them, and nothing new joins them."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = ["src/cityStep.js", "src/rideGame.js", "src/rideLists.js", "src/freeRide.js", "src/cityJunctions.js", "src/ridePlan.js", "src/traffic.js"]
# (what reads the page where it loads: the language and its texts; the seed from the address or window.runSeed)
EXCEPT = {"src/i18n.js": {"document", "window", "localStorage", "navigator", "location"}, "src/random.js": {"window", "location", "Math.random"}}
MIXED = {"src/cityTrams.js": {"src/models.js", "src/rigged.js", "src/lamps.js"},
         "src/cityTraffic.js": {"src/trafficView.js", "src/cars.js", "src/people.js", "src/networkFeed.js", "src/lineFiles.js"}}
PAGE = re.compile(r"(?<![\w$.'\"-])(document|window|localStorage|sessionStorage|navigator|location|performance(?=\.\w)|requestAnimationFrame|Date\.now|new Date(?=\s*(?:\(\s*\)|[;,)\n]))|Math\.random)\b(?!\s*[:'])")
COMMENT = re.compile(r"/\*.*?\*/|(?<![:\\'\"`])//[^\n]*", re.S)
IMPORT = re.compile(r"^(?:import|export)\s[^'\";]*?\bfrom\s*['\"]([^'\"]+)['\"]|\bimport\(\s*['\"]([^'\"]+)['\"]\s*\)", re.M)


def source(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return COMMENT.sub("", f.read())


def imports(rel, text=None):
    text = source(rel) if text is None else text
    return [os.path.normpath(os.path.join(os.path.dirname(rel), m)).replace(os.sep, "/") if m.startswith(".") else m for a, b in IMPORT.findall(text) for m in [a or b]]


def closure(start):
    todo, seen = list(start), {}
    while todo:
        p = todo.pop()
        if p not in seen:
            seen[p] = [i for i in imports(p)]
            todo += [i for i in seen[p] if i.startswith("src/")]
    return seen


def named(text):
    """What of the page a source (without its comments) names, but a local variable or parameter of that name."""
    own = set(re.findall(r"\b(?:const|let|var)\s+(\w+)\b", text)) | set(re.findall(r"[{,]\s*(\w+)\s*(?==|,|\})", text))
    return {m for m in PAGE.findall(text) if m not in own}


class Boundary(unittest.TestCase):
    def test_core_modules_know_no_page_and_no_drawing(self):
        mods = closure(CORE)
        self.assertGreater(len(mods), 25)
        for want in ("src/autopilot.js", "src/tram.js", "src/tr37.js", "src/cabCommands.js", "src/skipRules.js", "src/junction.js"):
            self.assertIn(want, mods)
        for p, found in sorted(mods.items()):
            with self.subTest(p):
                self.assertEqual([i for i in found if not i.startswith("src/")], [], "only the game's own modules")
                self.assertLessEqual(named(source(p)), EXCEPT.get(p, set()))

    def test_what_still_draws_beside_its_driving(self):
        for p, drawn in MIXED.items():
            page_side = {i for i in imports(p) if i.startswith("src/") and any(not x.startswith("src/") for found in closure([i]).values() for x in found)}
            self.assertEqual(page_side, drawn, f"{p}: the drawing it imports")

    def test_the_reader_sees_a_page_name(self):
        self.assertEqual(named("const a = window.runSeed; x.document; localStorage.setItem('a', 1);"), {"window", "localStorage"})
        self.assertEqual(named("t0 = performance.now(); Math.random()"), {"performance", "Math.random"})
        self.assertEqual(named("a = new Date(); b = new Date(2026, 1, 2); c = new Date(ms); d = Date.now()"), {"new Date", "Date.now"})
        self.assertEqual(named("f({ location: 1 }); const { location } = q; use(location);"), set())
        self.assertEqual(imports("src/a.js", "import * as T from 'three';\nimport {\n b } from './b.js';\nq = 'from' + 'x'; await import('../tools/c.js');"),
                         ["three", "src/b.js", "tools/c.js"])

    def test_every_event_and_command_has_its_other_side(self):
        step, drive, cab = source("src/cityStep.js"), source("src/cityDrive.js"), source("src/cabCommands.js")
        sent = set(re.findall(r"type: '(\w+)'", step)) | set(re.findall(r"\bevent\('(\w+)'", step))
        heard = drive[drive.index("const HEARD = {"):]
        heard = set(re.findall(r"^    (\w+): \(", heard[:heard.index("\n  };")], re.M))
        self.assertEqual(sent, heard)
        table = step[step.index("const COMMANDS = {"):]
        known = set(re.findall(r"^  (\w+)\(", table[:table.index("\n};")], re.M)) | set(re.findall(r"'(\w+)'", cab[cab.index("const CAB"):cab.index(");")]))
        for rel in ("src/cityStep.js", "src/cityDrive.js", "src/input.js", "src/perfTest.js", "src/hud.js"):
            names = set(re.findall(r"\b(?:send|to|apply)\(\s*'(\w+)'", source(rel)))
            self.assertLessEqual(names, known, rel)

    def test_the_page_writes_nothing_of_the_simulation(self):
        # (once the step is made; the page's `api` for tests and the console has the setters named here)
        drive = source("src/cityDrive.js")
        drive = drive[drive.index("const core = new CityStep("):]
        found = set(re.findall(r"\b((?:core|game|tram|ride|trams|junctions|cur)\.[\w.]+) *(?:[-+*/]|\?\?|\|\||&&)?=(?![=>])", drive))
        self.assertEqual(found, {"core.contacts", "core.time", "game.clock", "core.pilot", "game.autopilot", "core.sWas", "core.fast"})


if __name__ == "__main__":
    unittest.main()
