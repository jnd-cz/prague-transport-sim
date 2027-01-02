# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game's code in packs (tools/pack_code.py, #1682): python -I tools/test_pack_code.py

On small made-up modules: what is read (strings, templates, patterns, comments), what is refused and where, which pack a module
goes in and in what order, names passed on, workers. On this checkout: every module the page reaches is in a pack, each pack's
line is its module's line (the source map and --where), the page starts the packs and no module, one change of a module is
another build, and git has no pack. That the packs run as the modules do: tools/test_packed_page.py, and the suite with
TRAM_PACKED=1."""
import json
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack_code as pc  # noqa: E402

PAGE = '<script src="src/boot.js"></script>\n<script type="module" src="src/main.js"></script>\n<script type="module" src="src/more.js"></script>\n'
LATER = "export function packIn(p, f) { return p; }\n"


def code(**files):
    """The code of a made-up page: main='...' is src/main.js."""
    have = {pc.PAGE: PAGE, "src/later.js": LATER, "src/more.js": "import './later.js';\n", **{f"src/{k}.js": v for k, v in files.items()}}
    rare, pc.RARE = pc.RARE, ()
    try:
        return pc.Code("", have.__getitem__)
    finally:
        pc.RARE = rare


def squeezed(text):
    return pc.Module("src/a.js", text).body()


class Reading(unittest.TestCase):
    def test_comments_and_spaces_go_and_lines_stay(self):
        self.assertEqual(squeezed("// one\n  const a = 1; // two\n/* three\n four */ let b = a  +  2;\n"), "\nconst a=1;\n\nlet b=a+2;\n")
        self.assertEqual(squeezed("const a = b /* x */ in c, d = e + +f, g = h - -i, j = 1 .toFixed(), k = x / /y/.source;"),
                         "const a=b in c,d=e+ +f,g=h- -i,j=1 .toFixed(),k=x / /y/.source;")

    def test_what_only_looks_like_a_comment_stays(self):
        for line in ("const a='http://x/*y*/';", 'const a="a // b";', "const a=`// ${b /* c */} /* d */ ${`//${e}`}`;", "const a=/[/*]\\/\\/'/g.test(b);", "if(a)/'/.test(b);", "const a=b/c/d;",
                     "const a=(b)/c;//'".split("//")[0], "const a=b[1]/2;", "const a=b++/2;", "const a={return:1}.return/2;", "const a=`\n  two ${{a:1}.a}\n  lines`;"):
            with self.subTest(line):
                self.assertEqual(squeezed(line).replace(" ", ""), re.sub(r"\$\{b /\* c \*/\}", "${b}", line).replace(" ", ""))
        self.assertIn("\n  two ", squeezed("const a = `\n  two ${1}\n`;"))

    def test_what_it_does_not_know_is_refused_with_its_line(self):
        for text, why in (("\nexport default 1;", "a.js:2: `export default`"), ("export let a = 1;", "no changing value"), ("import a from './b.js';", "a default import"),
                          ("let a = 1;\nexport { a };", "may change"), ("export const { a } = b;", "several names"), ("const a = 'x\n';", "a string without its end"), ("const a = `x", "a template"),
                          ("f(a];", "closes nothing"), ("const b = {", "without its end"), ("import(a);", "not one name in quotes"), ("import('./' + a);", "not one name in quotes"),
                          ("export const a = 1", "has no ;")):
            with self.subTest(text), self.assertRaises(SystemExit) as e:
                pc.Module("src/a.js", text)
            self.assertIn(why.replace("not one name in quotes", "something else than one name in quotes"), str(e.exception))
        with self.assertRaises(SystemExit):
            pc.Module("src/deep/a.js", "const u = import.meta.url;")

    def test_imports_and_exports(self):
        m = pc.Module("src/deep/a.js", "import { a, b as c } from '../b.js';\nimport * as D from 'three';\nimport './e.js';\nexport { f as g } from './f.js';\nexport * from './h.js';\n"
                      "export const x = [1, 2], y = { a, b: 2 };\nexport async function z() { await 1; }\nconst q = 1;\nexport { q, q as r };\nexport class K {}\nx.import = 1;\n")
        self.assertEqual(m.imports, [("src/b.js", [("a", "a"), ("b", "c")]), ("three", "*D"), ("src/deep/e.js", None)])
        self.assertEqual(m.passed, [("src/deep/f.js", [("f", "g")]), ("src/deep/h.js", None)])
        self.assertEqual(m.exports, {"x": "x", "y": "y", "z": "z", "q": "q", "r": "q", "K": "K"})
        self.assertIsNone(m.waits)
        self.assertEqual(m.body().split("\n")[5:8], ["const x=[1,2],y={a,b:2};", "async function z(){await 1;}", "const q=1;"])

    def test_a_top_level_await_is_told_from_a_functions_own(self):
        for text, waits in (("await f();", True), ("const a = await f();", True), ("const a = async () => b ??= await f();", False), ("async function g() {}\nawait g();", True), ("const a = async () => 1;\nawait a();", True)):
            self.assertEqual(pc.Module("src/a.js", text).waits is not None, waits, text)


class Sorting(unittest.TestCase):
    def test_which_pack_and_in_what_order(self):
        c = code(main="import { a } from './a.js';\nimport { b } from './b.js';\nconst w = new Worker(new URL('./w.js', import.meta.url), { type: 'module' });\nimport('./late.js').then((m) => m.l);\nawait a;\n",
                 a="import { b } from './b.js';\nexport const a = b;\n", b="export const b = 1;\n", late="import { b } from './b.js';\nimport './c.js';\nexport const l = b;\nimport('./last.js');\nimport('./a.js');\n",
                 c="", last="", w="import { b } from './b.js';\nself.b = b;\n")
        self.assertEqual(c.groups, {"src/b.js": "game", "src/a.js": "game", "src/main.js": "game", "src/later.js": "game", "src/more.js": "game", "src/c.js": "later", "src/late.js": "later", "src/last.js": "later"})
        self.assertEqual(c.worker_of, {"src/w.js": ["src/b.js", "src/w.js"]})
        texts, ps, build = pc.whole(c)
        self.assertEqual(sorted(ps), ["game", "later", "w"])
        n = pc.number(c.groups)
        game, late = ps["game"].text, ps["later"].text
        self.assertIn(f"{n['src/main.js']}=$once(async()=>{{const{{a}}={n['src/a.js']}();const{{b}}={n['src/b.js']}();", game)
        self.assertIn(f".packIn(import('./pack-later.{pc.BUILD}.js'),'pack-later.js').then(m=>m.{n['src/late.js']}())", game)
        self.assertIn(f"Promise.resolve().then(()=>{n['src/last.js']}())", late)  # (beside it)
        self.assertIn(f"Promise.resolve().then(()=>{n['src/a.js']}())", late)     # (the game has it already)
        self.assertIn(f"new URL('./pack-w.{pc.BUILD}.js',import.meta.url)", game)
        self.assertTrue(ps["w"].text.endswith("$m1();\n"))
        start = texts[f"src/pack-start.{build}.js"]
        self.assertLess(start.index(f"run({n['src/main.js']})"), start.index(f"run({n['src/more.js']})"))
        self.assertNotIn(pc.BUILD, "".join(texts.values()))

    def test_what_would_not_run_as_the_modules_do_is_refused(self):
        for files, why in (({"main": "import './a.js';", "a": "import './b.js';", "b": "import './a.js';"}, "src/a.js -> src/b.js -> src/a.js"),
                           ({"main": "import './a.js';", "a": "await 1;"}, "src/a.js:1: a top-level await"),
                           ({"main": "const w = new URL('./w.js', import.meta.url);", "w": "import * as T from 'three';"}, "a worker's pack has neither")):
            with self.subTest(why), self.assertRaises(SystemExit) as e:
                code(**files)
            self.assertIn(why, str(e.exception))
        with self.assertRaises(SystemExit) as e:
            pc.whole(code(main="import { no } from './a.js';", a="export const a = 1;"))
        self.assertIn("src/main.js imports no from src/a.js", str(e.exception))

    def test_names_passed_on(self):
        c = code(main="import { a, z } from './a.js';", a="export * from './b.js';\nexport { y as z } from './b.js';\nexport const a = 1;\n", b="export const y = 2;\n")
        self.assertEqual(c.exported("src/a.js"), ["a", "y", "z"])
        self.assertIn("return{...$p0,z:$p1.y,a}", pc.whole(c)[1]["game"].text)


class ThisCheckout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = pc.Code()
        cls.texts, cls.packs, cls.build = pc.whole(cls.code)

    def test_every_module_the_page_reaches_is_in_a_pack(self):
        todo, seen = list(self.code.entries), set()
        while todo:
            path = todo.pop()
            if path in seen:
                continue
            seen.add(path)
            with open(os.path.join(pc.ROOT, path), encoding="utf-8") as fh:
                text = re.sub(r"^\s*//.*$", "", fh.read(), flags=re.M)
            todo += [os.path.normpath(os.path.join(os.path.dirname(path), f)).replace(os.sep, "/") for f in re.findall(r"""(?:from\s*|import\s*\(?\s*|new URL\()['"](\.\.?/[^'"]+\.js)['"]""", text)]
        reached = {p for p in seen if p.startswith("src/")}
        self.assertGreater(len(reached), 200)
        self.assertEqual(reached, set(self.code.groups) | set(self.code.worker_of) | {p for ps in self.code.worker_of.values() for p in ps})

    def test_a_packs_line_is_its_modules_line(self):
        words = re.compile(r"[A-Za-z_$][\w$]{3,}")
        for name, p in self.packs.items():
            lines, checked = p.text.split("\n"), 0
            source = {path: self.code.read(path).split("\n") for path in p.paths}
            self.assertEqual(len(lines), len(p.lines) + 1, name)
            for text, at in zip(lines, p.lines):
                if at and at[1] > 1 and "import" not in source[at[0]][at[1] - 1]:
                    self.assertLessEqual(set(words.findall(text)), set(words.findall(source[at[0]][at[1] - 1])) | {"pack"}, f"{name}: {at}")
                    checked += 1
            self.assertGreater(checked, 100, name)

    def test_the_source_map_says_the_same(self):
        digits = {c: i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")}
        for name, p in self.packs.items():
            m = json.loads(self.texts[f"src/pack-{name}.{self.build}.js.map"])
            source = line = 0
            for want, seg in zip(p.lines, m["mappings"].split(";"), strict=True):
                values, n, shift = [], 0, 0
                for c in seg:
                    d = digits[c]
                    n |= (d & 31) << shift
                    shift += 5
                    if not d & 32:
                        values.append(-(n >> 1) if n & 1 else n >> 1)
                        n = shift = 0
                if want is None:
                    self.assertEqual(values, [])
                    continue
                source, line = source + values[1], line + values[2]
                self.assertEqual((os.path.normpath("src/" + m["sources"][source]).replace(os.sep, "/"), line + 1), want)

    def test_the_page_starts_the_packs(self):
        page = self.texts[pc.PAGE]
        self.assertEqual(re.findall(r'<script type="module" src="([^"]+)"', page), [f"src/pack-start.{self.build}.js"])
        self.assertIn(f'<link rel="modulepreload" href="src/pack-game.{self.build}.js">', page)
        self.assertRegex(page, r'<script src="src/boot\.js" data-code="\d{2,4}"></script>')
        with open(os.path.join(pc.ROOT, pc.PAGE), encoding="utf-8") as fh:
            plain = fh.read()
        # (the rest is the checkout's page: its importmap too, whose hash its Content-Security-Policy names)
        def rest(t):
            return re.sub(r'\n?<(?:script|link)[^>]*src/[^>]*(?:\.js)[^>]*>(?:</script>)?', "", t)
        self.assertEqual(rest(page), rest(plain))

    def test_every_name_is_a_packs_and_of_one_build(self):
        names = set(self.texts) - {pc.PAGE}
        self.assertTrue(all(pc.NAME.match(n) for n in names), names)
        self.assertEqual(pc.hash_of(names), self.build)
        used = set(re.findall(r"pack-\w+\.[0-9a-f]{10}\.js", "".join(self.texts.values())))
        self.assertEqual({f"src/{u}" for u in used}, {n for n in names if n.endswith(".js")})

    def test_a_change_is_another_build_and_none_is_in_git(self):
        self.assertEqual(pc.whole(pc.Code())[2], self.build)
        disk = self.code.read
        other = pc.Code(read=lambda p: disk(p) + ("const changed = 1;\n" if p == "src/tram.js" else ""))
        self.assertNotEqual(pc.whole(other)[2], self.build)
        try:
            tracked = subprocess.run(["git", "ls-files", "src"], cwd=pc.ROOT, capture_output=True, text=True, check=True).stdout.split()
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("no git here")
        self.assertEqual([f for f in tracked if f.startswith("src/pack-")], [])

    def test_where(self):
        p = self.packs["game"]
        k = next(i for i, at in enumerate(p.lines) if at and at[0] == "src/tram.js" and at[1] == 40)
        got = subprocess.run([sys.executable, "-I", os.path.join(pc.ROOT, "tools", "pack_code.py"), "--where", f"pack-game.{self.build}.js:{k + 1}:7"], capture_output=True, text=True)
        self.assertEqual((got.returncode, got.stdout.strip()), (0, "src/tram.js:40"), got.stderr)
        old = subprocess.run([sys.executable, "-I", os.path.join(pc.ROOT, "tools", "pack_code.py"), "--where", "pack-game.0000000000.js:5"], capture_output=True, text=True)
        self.assertIn("check out the commit", old.stderr)


if __name__ == "__main__":
    unittest.main()
