# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/one_game.py's list of what only the line game reaches (#1413): on a small page made here, and on the repository.

    python -I tools/test_one_game.py
"""
import os
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)

import one_game as G  # noqa: E402

PAGE = '<script src="src/boot.js"></script><b data-i18n="menu.page">x</b><script type="module" src="src/main.js"></script>'
FILES = {
    "src/boot.js": "window.booted = true;\n",
    "src/main.js": """// the entry
import { startCity, NAME } from './city.js';
import { shared, lineOnly, onlyLine } from './rules.js';
import { World } from './world.js';
import { t } from './i18n.js';
const params = new URLSearchParams(location.search);
if (params.get('line') === NAME) {
  await startCity(params);
  await new Promise(() => {});
}
const world = new World(shared());
world.show(t('msg.line'), t(`pen.${lineOnly()}`), onlyLine());
""",
    "src/city.js": """import { shared, Maker } from './rules.js';
import { Lent } from './lent.js';
import { t } from './i18n.js';
export const NAME = 'city';
export async function startCity() {
  const { late } = await import('./late.js');
  const worker = new Worker(new URL('./worker.js', import.meta.url));
  late(shared(), new Maker().used(), worker, t('msg.city'), t(`res.${NAME}`), t(`${NAME}.failed`));
}
class Ride {}
for (const k of ['borrowed']) Ride.prototype[k] = Lent.prototype[k];
""",
    "src/rules.js": """// what both games read
export const shared = () => helper() / 2;
// the line game's alone,
// with two lines of comment
export function lineOnly() { return /[/]"}/.test('}') ? `a${{ b: '}' }.b}` : onlyIts(); }
function helper() { return 1; }
function onlyIts() { return 2; }
export class Maker {
  static field = 1;
  used() { return this.also; }
  get also() { return 3; }
  // never named
  forgotten() { return onlyIts(); }
}
export const nobodys = 4;
export function onlyLine() { return 1; }
""",
    "src/lent.js": """import { deep } from './deep.js';
export class Lent {
  constructor() { this.x = deep(); }
  borrowed() { return this.needs(); }
  needs() { return 1; }
}
export const line = () => new Lent();
""",
    "src/deep.js": "export function deep() { return 1; }\n",
    "src/late.js": "import { nobodys, shared, onlyLine as spare } from './rules.js';\nexport const late = () => 0;\n",
    "src/worker.js": "import { inWorker } from './inworker.js';\nonmessage = () => inWorker();\n",
    "src/inworker.js": "export { inside as inWorker };\nfunction inside() { return 1; }\n",
    "src/world.js": "import { line } from './lent.js';\nexport class World { show() { return line(); } }\n",
    "src/i18n.js": """const DICT = {
  en: { 'msg.line': 'a', 'msg.city': 'b', 'menu.page': 'c',
    'pen.one': 'd', 'res.city': 'e', 'old.key': 'f', 'news.failed': 'g' },
};
export const t = (k) => DICT.en[k];
""",
    "tools/reads.py": '"""Speaks of data/line17.json."""\nPATH = "data/line17.dtm.json"\nopen(f"data/line{17}.json")  # lineN\n',
    "tools/bench.js": "import { nobodys } from '../src/rules.js';\nnobodys;\n",
    "tools/test_page.py": "URL = '/?line=17'\nJS = \"const { lineOnly } = await import('/src/rules.js')\"\n",
}


class SmallPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        root = cls.dir.name
        for name, text in {"index.html": PAGE, **FILES}.items():
            path = os.path.join(root, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        cls.code = G.Code(root)
        cls.rows = {r["module"]: r for r in G.removable(cls.code)}

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def units(self, path):
        return [n for _, _, n in self.rows[path]["units"]]

    def test_the_entry_past_its_hand_over(self):
        self.assertEqual([(a, b) for a, b, _ in self.rows["src/main.js"]["units"]], [(11, 11), (12, 12)])

    def test_modules_only_the_line_game_loads(self):
        self.assertEqual({p for p, r in self.rows.items() if r["whole"]}, {"src/world.js"})

    def test_a_function_with_the_comment_over_it(self):
        self.assertEqual(self.rows["src/rules.js"]["units"], [(3, 5, "lineOnly"), (7, 7, "onlyIts"), (16, 16, "onlyLine")])

    def test_what_a_method_not_reached_names_is_not_kept_by_it(self):
        # (onlyIts: named by lineOnly and by Maker.forgotten, which nothing names; so neither game reaches it but by lineOnly)
        dead = [u.name for u in self.code.dead("src/rules.js")]
        self.assertEqual(dead, ["lineOnly", "onlyIts", "Maker.forgotten", "nobodys", "onlyLine"])

    def test_nobodys_is_not_the_line_games(self):
        today = G.Code(self.code.root, whole=True)
        self.assertEqual([u.name for u in today.dead("src/rules.js")], ["Maker.forgotten", "nobodys"])

    def test_a_class_only_its_prototype_is_taken_of(self):
        r = self.rows["src/lent.js"]
        self.assertEqual(self.units("src/lent.js"), ["Lent", "line"])
        self.assertEqual(r["lines"], 5)  # (the class's 5 lines and `line`, without the method lent)
        self.assertFalse(self.code.modules["src/lent.js"].by_name["Lent"].live)

    def test_a_worker_and_a_late_module_are_reached(self):
        for p in ("src/late.js", "src/worker.js", "src/inworker.js"):
            self.assertNotIn(p, self.rows)
            self.assertTrue(self.code.modules[p].live)

    def test_strings(self):
        line, nobody = G.strings(self.code)
        self.assertEqual([k for _, k in line], ["msg.line", "pen.one"])
        self.assertEqual([k for _, k in nobody], ["old.key"])  # (news.failed: asked for by its end, `${NAME}.failed`)

    def test_imports_that_name_what_goes(self):
        self.assertEqual(G.imports_gone(self.code), {"src/late.js": {"src/rules.js": ["nobodys", "onlyLine"]},
                                                       "src/lent.js": {"src/deep.js": ["deep"]}})

    def test_who_takes_what_no_page_reaches(self):
        today = G.Code(self.code.root, whole=True)
        self.assertEqual(G.users(today, G.names_gone(today))["tools/bench.js"]["code"], {"src/rules.js": ["nobodys"]})
        rows = G.takers_table(self.code).split("\n")[2:]
        self.assertEqual(rows, ["| `bench.js` | - | `rules.js` nobodys |", "| `test_page.py` | `rules.js` lineOnly | - |"])

    def test_line_files(self):
        self.assertEqual(G.line_files(self.code.root), {"dtm.json": {"tools/reads.py": [2]}, "json": {"tools/reads.py": [3]}})

    def test_users(self):
        self.assertEqual(G.users(self.code), {"tools/test_page.py": {"line": True, "city": False, "code": {"src/rules.js": ["lineOnly"]}}})


class Tokens(unittest.TestCase):
    def test_strings_templates_and_patterns(self):
        got = G.tokens("a = b / 2 / c; // x\n/* y\n*/ d = /['}]/g; e = `p${f(`q${g}`)}r`; h = 1.5e3;")
        self.assertEqual([v for k, v, _ in got if k == "id"], ["a", "b", "c", "d", "e", "f", "g", "h"])
        self.assertEqual([(k, v) for k, v, _ in got if k in G.TEXT], [("part", "p"), ("part", "q"), ("end", ""), ("end", "r")])
        self.assertEqual([v for k, v, _ in got if k == "re"], ["/['}]/g"])
        self.assertEqual({ln for k, v, ln in got if v == "d"}, {3})


class Statements(unittest.TestCase):
    def units(self, text):
        return [(u.kind, u.names) for u in G.Module("src/x.js", text).units]

    def test_no_semicolon(self):
        """A statement without its semicolon ends before the line that starts the next."""
        got = self.units("const a = 1\nfunction b() {}\nlet c = d()\nclass E {}\nrun(a)\nexport const f = `x${a}`\nconst g = 2\n")
        self.assertEqual(got, [("const", ["a"]), ("function", ["b"]), ("let", ["c"]), ("class", ["E"]), ("statement", []),
                               ("const", ["f"]), ("const", ["g"])])

    def test_a_statement_over_lines(self):
        got = self.units("const a =\n  b ||\n  c\n  .d\n  + `x${\n  e}\n`, g = async (x) =>\n  await\n  x;\nconst h = 'in'\n  in a;\nif (a)\n  b();\nelse\n  c();\n")
        self.assertEqual(got[:2], [("const", ["a", "g"]), ("const", ["h"])])
        self.assertEqual({k for k, _ in got[2:]}, {"statement"})


class Repository(unittest.TestCase):
    """The page as it is: what must stand on each side while there are two games."""

    @classmethod
    def setUpClass(cls):
        cls.code = G.Code()
        if not any("buildWorld" in u.words for u in cls.code.modules[G.ENTRY].units):
            raise unittest.SkipTest("src/main.js builds no line's world: the line game is gone (#1413)")
        cls.rows = {r["module"]: r for r in G.removable(cls.code)}

    def test_every_script_read(self):
        for p, m in self.code.modules.items():
            for u in m.units:
                self.assertLessEqual(u.last, m.lines + 1, f"{p}: {u.name}")
        self.assertGreater(sum(len(m.units) for m in self.code.modules.values()), 2000)

    def test_the_two_games(self):
        for p in ("src/world.js", "src/run.js"):
            self.assertTrue(self.rows[p]["whole"], p)
        for p in ("src/cityDrive.js", "src/rideGame.js", "src/cityMenu.js", "src/tram.js"):
            self.assertNotIn(p, self.rows)

    def test_no_text_that_nothing_shows(self):
        self.assertEqual(G.strings(self.code)[1], [], "src/i18n.js: texts no page asks for")

    def test_the_documents_tables_have_their_marks(self):
        text = G.read(os.path.join(G.ROOT, G.DOC))
        self.assertIn("<!-- one_game.py code -->", text)
        self.assertEqual(text.count("<!-- one_game.py "), text.count("<!-- /one_game.py -->"))


if __name__ == "__main__":
    unittest.main()
