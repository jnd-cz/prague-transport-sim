# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/city_coverage.py's reading of the browser's coverage (#1413), on a small page made here; the tour itself is not run.

    python -I tools/test_city_coverage.py
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import city_coverage as C  # noqa: E402
import one_game  # noqa: E402

FILES = {
    "index.html": '<script type="module" src="src/main.js"></script>',
    "src/main.js": "import { startCity } from './city.js';\nimport { World } from './world.js';\nstartCity();\nconst world = new World();\n",
    # (the emoji: V8's offsets count it as two)
    "src/city.js": """import { Lent } from './lent.js';
const mark = '\U0001F68B';
export function startCity() { both(); Lent.prototype.borrowed.call({}); }
function both() { return mark; }
export function lineOnly() { return 1; }
""",
    "src/lent.js": """export class Lent {
  borrowed() { return 1; }
  own() { return 2; }
}
""",
    "src/world.js": "import { lineOnly } from './city.js';\nimport { Lent } from './lent.js';\n"
                    "export class World { constructor() { lineOnly(); new Lent().own(); } }\n",
}


def called(text, *names):
    """A coverage result in which the functions whose source starts with `names` were called."""
    units = lambda s: len(s.encode("utf-16-le")) // 2  # noqa: E731
    out = []
    for path, src in text.items():
        functions = [{"functionName": "", "ranges": [{"startOffset": 0, "endOffset": units(src), "count": 1}]}]
        for name in names:
            if name in src:
                a = src.index(name)
                b = src.index("}", a) + 1
                functions.append({"functionName": name, "ranges": [{"startOffset": units(src[:a]), "endOffset": units(src[:b]), "count": 1}]})
        out.append({"url": f"http://127.0.0.1:1/{path}?v=1", "functions": functions})
    return out + [{"url": "http://127.0.0.1:1/vendor/three.js", "functions": []}]


class Coverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        for name, text in FILES.items():
            path = os.path.join(cls.dir.name, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        cls.code = one_game.Code(cls.dir.name)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def run_of(self, *names):
        return C.ran(called(self.code.text, *names), self.code.text)

    def test_lines(self):
        """The lines of what ran, past a character of two units; a script's top level and other scripts left out."""
        self.assertEqual(self.run_of("function both"), {"src/city.js": {(4, 4, "function both")}})

    def test_nothing_listed_ran(self):
        self.assertEqual(C.listed(self.code, self.run_of("function startCity", "function both", "borrowed")), [])

    def test_a_listed_one_ran(self):
        self.assertEqual(C.listed(self.code, self.run_of("function lineOnly")), [("src/city.js", "lineOnly")])
        self.assertEqual(C.listed(self.code, self.run_of("own() {")), [("src/lent.js", "Lent")])
        self.assertEqual(C.listed(self.code, self.run_of("constructor")), [("src/world.js", "World")])

    def test_not_called(self):
        got = called(self.code.text, "function lineOnly")
        for script in got:
            for f in script["functions"]:
                f["ranges"][0]["count"] = 0
        self.assertEqual(C.ran(got, self.code.text), {})

    def test_idle(self):
        self.assertEqual(C.idle(self.code, self.run_of("function startCity")), {"src/city.js": ["both"]})


if __name__ == "__main__":
    unittest.main()
