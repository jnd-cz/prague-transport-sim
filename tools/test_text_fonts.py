# SPDX-License-Identifier: AGPL-3.0-or-later
"""The inventory of the game's text and its fonts (#1600; tools/text_fonts.py): python -I tools/test_text_fonts.py

Without a browser: how a `font` of a style and of a canvas is read; a small checkout's rows, with a custom property, a
constant and a function's argument followed to their strings; this checkout's own scan (no canvas font left unread,
every script that draws text said to be what, no new stack without a generic family at its end); docs/text-fonts.md as
the tool writes it; a phone's answer checked before it is stored, and the page that takes it.
"""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serve  # noqa: E402
import text_fonts as T  # noqa: E402

PAGE = """<!doctype html><html><head><style>
  :root { --f-label: "Barlow Condensed", "Arial Narrow", sans-serif; --gap: 4px; }
  /* font: 99px Comment, serif */
  body { font: 14px/1.35 system-ui, -apple-system, "Segoe UI", sans-serif; }
  .plate { font: 600 .8em/1.12 var(--f-label); font-stretch: condensed; border: 1px solid #888; }
  @media (max-width: 900px) { #clock { font-family: ui-monospace, monospace !important; } }
  button { font: inherit; }
</style></head><body><select id="pick" style="width:100%;font-family:monospace"></select></body></html>
"""
SHEET = """.meter .fig { font-family: var(--f-label); font-weight: 700; }
#touch button { font: 700 clamp(16px,2vw,20px)/1 system-ui; }
.kmh { font-stretch: condensed; font-family: Arial, sans-serif; font-weight: 600; } .odo { font-family: Arial, sans-serif; }
"""
SCRIPT = """const FIGURES = '"Bahnschrift Condensed", "D-DIN Condensed", sans-serif';
const NAME_FONT = (size) => `600 ${size}px Arial, sans-serif`;
const css = document.createElement('style');
css.textContent = `#box { position: fixed; font: 600 14px/1.2 system-ui, sans-serif; color: #eee }
#box button { font: inherit }`;
function plate(g, numbers, weight = '700') {
  g.font = `${weight} 100px ${FIGURES}`;
  g.font = `bold 100px ${numbers?.font ? `"${numbers.font}", ` : ''}Arial, sans-serif`;
  g.font = NAME_FONT(20);
}
function blind(ctx, early) {
  const put = (text, font) => {
    ctx.font = font; ctx.fillText(text, 0, 0);
  };
  put('a', 'bold 29px serif');
  ctx.font = `bold ${early ? 60 : 80}px ${early ? 'Georgia' : 'Arial'}`;
  Object.assign(el.style, { border: '1px solid #888', font: '12px system-ui, sans-serif' });
  el.style.cssText = 'left:0;font:100px/1 sans-serif';
}
function lost(g, mystery) { g.font = mystery; }
const face = new FontFace('D-DIN Condensed', `url(${URL}) format('woff2')`, { weight: '700' });
"""


def checkout(root):
    os.makedirs(os.path.join(root, "src"))
    for rel, text in (("index.html", PAGE), ("src/panel.css", SHEET), ("src/plates.js", SCRIPT)):
        with open(os.path.join(root, rel), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


class Reading(unittest.TestCase):
    def test_a_font_value(self):
        f = T.shorthand('600 .8em/1.12 "Barlow Condensed", Arial Narrow, sans-serif')
        self.assertEqual((f["weight"], f["style"], f["ways"]), ("600", "normal", [["Barlow Condensed", "Arial Narrow", "sans-serif"]]))
        f = T.shorthand('italic bold ${Math.min(h * 0.78, (w * 1.27) / t.length)}px Arial, sans-serif')
        self.assertEqual((f["weight"], f["style"], f["ways"]), ("700", "italic", [["Arial", "sans-serif"]]))
        self.assertEqual(T.shorthand("700 clamp(16px,2vw,20px)/1 system-ui")["ways"], [["system-ui"]])
        self.assertEqual(T.shorthand("12px / 1.2 monospace")["ways"], [["monospace"]])
        for none in ("inherit", "1px solid #888", "2px dashed red", "${dy}px ${dx}px", "caption", "bold"):
            self.assertIsNone(T.shorthand(none), none)

    def test_computed_parts(self):
        f = T.shorthand("bold ${n}px ${early && row === 1 ? 'Georgia' : 'Arial'}")
        self.assertEqual(f["ways"], [["Georgia"], ["Arial"]])
        f = T.shorthand('bold 100px ${numbers?.font ? `"${numbers.font}", ` : \'\'}Arial, sans-serif')
        self.assertEqual(f["ways"], [["Arial", "sans-serif"]])
        self.assertIn("first a font the data names", f["notes"][0])
        source = "const FIGURES = '\"D-DIN Condensed\", sans-serif'; function fit(g, { family = FIGURES, weight = '700' } = {}) {}"
        f = T.shorthand("${weight} 100px ${family}", source)
        self.assertEqual((f["weight"], f["ways"]), ("700", [["D-DIN Condensed", "sans-serif"]]))

    def test_a_string_of_a_script(self):
        text = "x = `a ${b ? `c ${d}` : {e: 1}} f`; y = 'it\\'s'; z = \"open"
        self.assertEqual(T.literal(text, 4), ("a ${b ? `c ${d}` : {e: 1}} f", 34))
        self.assertEqual(T.literal(text, text.index("'it")), ("it\\'s", text.index("; z")))
        self.assertIsNone(T.literal(text, text.index('"open')))

    def test_a_family_as_a_font_string_takes_it(self):
        self.assertEqual([T.token(n) for n in ("system-ui", "-apple-system", "Segoe UI", "Roboto", "Sans-Serif")], ["system-ui", "-apple-system", '"Segoe UI"', '"Roboto"', "sans-serif"])


class Checkout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        checkout(cls.tmp.name)
        cls.found = T.scan(cls.tmp.name)
        cls.rows = {(r["file"], r["line"], r["key"]): r for r in cls.found["rows"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def row(self, file, line, key):
        self.assertIn((file, line, key), self.rows, sorted(self.rows))
        return self.rows[(file, line, key)]

    def test_the_pages_rules(self):
        label = "barlow condensed, arial narrow, sans-serif"
        self.assertEqual(self.row("index.html", 2, label)["what"], "--f-label")
        self.assertEqual(self.row("index.html", 4, "system-ui, -apple-system, segoe ui, sans-serif")["what"], "body")
        r = self.row("index.html", 5, label)  # (through var(), and the border on its line is no font)
        self.assertEqual((r["what"], r["weight"], r["stretch"], r["declared"]), (".plate", "600", "condensed", "font: 600 .8em/1.12 var(--f-label)"))
        self.assertEqual(self.row("index.html", 4, "system-ui, -apple-system, segoe ui, sans-serif")["stretch"], "normal")
        self.assertEqual(self.row("index.html", 6, "ui-monospace, monospace")["what"], "#clock")
        self.assertEqual(self.row("index.html", 8, "monospace")["what"], "<select id=pick style>")
        self.assertEqual(self.found["inherits"]["index.html"], 1)
        self.assertFalse([k for k in self.rows if "comment" in k[2]], "a rule in a comment is none")

    def test_the_sheet_reads_the_pages_property_and_a_script_its_own_strings(self):
        # (the sheet is read first: its var() is the page's only where the sheet defines none)
        self.assertEqual(self.row("src/panel.css", 2, "system-ui")["weight"], "700")
        # a rule's own width and weight beside its family; the next rule on the line has neither
        both = [r for r in self.found["rows"] if r["file"] == "src/panel.css" and r["line"] == 3]
        self.assertEqual([(r["what"], r["weight"], r["stretch"]) for r in both], [(".kmh", "600", "condensed"), (".odo", "", "normal")])
        rows = {(line, key): r for (file, line, key), r in self.rows.items() if file == "src/plates.js"}
        self.assertEqual(rows[(1, "bahnschrift condensed, d-din condensed, sans-serif")]["what"], "FIGURES =")
        self.assertEqual(rows[(2, "arial, sans-serif")]["what"], "NAME_FONT =")
        self.assertEqual((rows[(4, "system-ui, sans-serif")]["what"], rows[(4, "system-ui, sans-serif")]["canvas"]), ("#box", False))
        r = rows[(7, "bahnschrift condensed, d-din condensed, sans-serif")]
        self.assertEqual((r["what"], r["weight"], r["canvas"]), ("plate()", "700", True))
        self.assertIn("first a font the data names", rows[(8, "arial, sans-serif")]["notes"][0])
        self.assertEqual(rows[(15, "serif")]["what"], "blind()")
        self.assertEqual({k for (line, k) in rows if line == 16}, {"georgia", "arial"})
        self.assertEqual((rows[(17, "system-ui, sans-serif")]["canvas"], rows[(18, "sans-serif")]["declared"]), (False, "font: 100px/1 sans-serif"))
        self.assertEqual(self.found["inherits"]["src/plates.js"], 1)
        self.assertEqual(len(rows), 10, sorted(rows))

    def test_a_canvas_font_from_a_name_is_followed_or_reported(self):
        # NAME_FONT(20) and put()'s `font` lead to strings the scan has; `mystery` leads nowhere
        self.assertEqual(T.unexplained(self.found, self.tmp.name), [("src/plates.js", 20, "mystery; }")])

    def test_the_faces_the_game_brings_itself(self):
        self.assertEqual(self.found["loads"], [("D-DIN Condensed", "src/plates.js", 21)])
        one = os.path.join(self.tmp.name, "src", "fonts.js")
        with open(one, "w", encoding="utf-8", newline="\n") as f:
            f.write("export const FACES = [\n  { family: 'Barlow Condensed', weight: '600', files: [] },\n  { family: 'Barlow Condensed', weight: '700', files: [] }];\nexport const LABEL = '\"Barlow Condensed\", Arial, sans-serif';\n")
        try:
            self.assertEqual(T.loads(self.tmp.name)[0], ("Barlow Condensed", "src/fonts.js", 2))
            known = T.imported("import { LABEL as L, fillMiddle } from './fonts.js';", os.path.join(self.tmp.name, "src"))
            self.assertEqual(T.shorthand("bold ${h * 0.8}px ${L}", known)["ways"], [["Barlow Condensed", "Arial", "sans-serif"]])
        finally:
            os.remove(one)
        with open(os.path.join(self.tmp.name, "src", "faces.css"), "w", encoding="utf-8", newline="\n") as f:
            f.write('/* ours */\n@font-face { font-display: swap; font-family: "Barlow Condensed"; src: url(a.woff2) format("woff2"); }\n')
        try:
            self.assertEqual(T.loads(self.tmp.name), [("Barlow Condensed", "src/faces.css", 2), ("D-DIN Condensed", "src/plates.js", 21)])
        finally:
            os.remove(os.path.join(self.tmp.name, "src", "faces.css"))

    def test_what_a_browser_is_asked(self):
        ask = {p["key"]: p for p in T.probes(self.found)}
        plate = ask["600 condensed | barlow condensed, arial narrow, sans-serif"]
        self.assertEqual((plate["tokens"], plate["stretch"]), (['"Barlow Condensed"', '"Arial Narrow"', "sans-serif"], "condensed"))
        self.assertIn("700 | georgia", ask)
        self.assertNotIn("400 | georgia", ask)  # (a canvas's font is asked as it is set)
        # a rule's stack in the three weights a rule further in may give it
        self.assertEqual(sorted(k for k in ask if k.endswith("| monospace")), ["400 | monospace", "600 | monospace", "700 | monospace"])
        self.assertIn("700 italic | arial, sans-serif", {T.face_name("700", "italic", "normal") + " | arial, sans-serif"})


class Ours(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = T.scan()

    def test_every_canvas_font_is_read(self):
        self.assertEqual(T.unexplained(self.found), [], "a canvas font set from a name the scan cannot follow to its string")
        self.assertGreater(len(self.found["rows"]), 100)

    def test_every_script_that_draws_text_is_said_to_be_what(self):
        drawing = {r["file"] for r in self.found["rows"] if r["canvas"]} | set(self.found["sets"])
        self.assertEqual(sorted(drawing - set(T.WHERE)), [], "say in tools/text_fonts.py WHERE what this file's text is")
        self.assertEqual(sorted(f for f in T.WHERE if not os.path.exists(os.path.join(T.ROOT, f))), [])

    def test_every_stack_names_a_family_and_ends_in_a_generic_one(self):
        # A stack that ends in a name gets the browser's default where the name is missing; `serif` or `sans-serif` alone
        # is another font in each browser of one system (docs/decisions/2026-12-28-text-fonts.md)
        self.assertEqual({r["key"] for r in self.found["rows"] if r["stack"][-1].lower() not in T.GENERIC}, set())
        self.assertEqual({(r["file"], r["key"]) for r in self.found["rows"] if not T.decided(r["stack"])}, set())

    def test_the_boards_list_is_followed_through_its_import(self):
        label = "barlow condensed, arial narrow, arial, sans-serif"
        self.assertEqual({r["file"] for r in self.found["rows"] if r["key"] == label}, {"src/fonts.js", "src/models.js", "src/cars.js"})
        self.assertEqual({f for f, _, _ in self.found["loads"]}, {"Barlow Condensed", "D-DIN Condensed"})

    def test_what_the_decision_allows(self):
        self.assertEqual(T.decided(["Barlow Condensed", "Arial Narrow", "Arial", "sans-serif"]), ["barlow condensed"])
        self.assertEqual(T.decided(["system-ui", "Segoe UI", "sans-serif"]), ["system-ui", "segoe ui"])
        self.assertEqual(T.decided(["ui-monospace", "monospace"]), ["ui-monospace", "monospace"])
        self.assertEqual((T.decided(["Arial", "sans-serif"]), T.decided(["sans-serif"])), (["arial"], []))

    def test_the_document_is_current(self):
        self.assertEqual(T.main(["--check"]), 0, "python -I tools/text_fonts.py --write")

    def test_every_stack_is_measured_somewhere(self):
        # (a system measured before a stack was added shows "not asked" for it, a phone's cannot be asked again at
        # will: one system at hand must have answered each stack)
        ask = {p["key"] for p in T.probes(self.found)}
        answered = {k for rec in T.records().values() for entry in rec["browsers"].values() if "error" not in entry for k in entry["stacks"]}
        self.assertEqual(sorted(ask - answered), [], "a new stack: python -P -E tools/text_fonts.py --measure")


class Answers(unittest.TestCase):
    KEYS = {"400 | system-ui, sans-serif"}
    GOOD = {"ua": "Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36", "listed": None, "tried": 99,
            "stacks": {"400 | system-ui, sans-serif": {"winner": "system-ui", "same": ["Roboto", "Google Sans"], "box": 1.172, "ascent": 0.928, "digit": 0.562, "text": 0.5}}}

    def test_an_answer_is_checked(self):
        got = T.checked(json.loads(json.dumps(self.GOOD)), self.KEYS)
        self.assertEqual(got["stacks"]["400 | system-ui, sans-serif"], {"winner": "system-ui", "same": ["Roboto", "Google Sans"], "box": 1.172, "ascent": 0.928, "digit": 0.562, "text": 0.5})
        bad = json.loads(json.dumps(self.GOOD))
        bad["stacks"]["400 | system-ui, sans-serif"].update({"winner": "<img src=x onerror=1>", "same": ["a|b\n<script>"] * 40, "box": "1e999", "extra": {"deep": 1}, "face": "Roboto <b>Condensed</b>"})
        s = T.checked(bad, self.KEYS)["stacks"]["400 | system-ui, sans-serif"]
        self.assertEqual((s["winner"], s["same"][0], len(s["same"]), s["box"], s["face"]), ("img srcx onerror1", "abscript", 12, 0, "Roboto bCondensed/b"))
        self.assertNotIn("extra", s)
        with self.assertRaises(KeyError):
            T.checked({**self.GOOD, "stacks": {"another": {}}}, self.KEYS)
        with self.assertRaises((KeyError, TypeError)):
            T.checked({"stacks": {}}, self.KEYS)

    def test_the_browser_by_its_name_and_the_font_by_one(self):
        self.assertEqual(T.browser_of(self.GOOD["ua"]), ("Chromium", "140.0.0.0"))
        self.assertEqual(T.browser_of("Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1"), ("Safari", "18.2"))
        self.assertEqual(T.browser_of("Mozilla/5.0 (Android 15; Mobile; rv:140.0) Gecko/140.0 Firefox/140.0"), ("Firefox", "140.0"))
        self.assertEqual(T.best(["Arial", "Helvetica", "Liberation Sans"], {"Liberation Sans", "Noto Sans"}), "Liberation Sans")
        self.assertEqual(T.best(["Noto Sans SemiBold", "Noto Sans"], set()), "Noto Sans")
        self.assertIsNone(T.best([], set()))

    def test_the_page_for_another_device(self):
        took = []
        T.ProbePage.stacks, T.ProbePage.names = [{"key": k, "stack": "system-ui, sans-serif", "tokens": ["system-ui", "sans-serif"], "weight": "400", "style": "normal"} for k in self.KEYS], ["Roboto"]
        T.ProbePage.took = staticmethod(lambda answer: took.append(answer) or "stored")
        server = serve.Server(("127.0.0.1", 0), T.ProbePage)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            def ask(method, path, body=None):
                c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
                c.request(method, path, body=body)
                r = c.getresponse()
                return r.status, r.read().decode("utf-8")

            status, page = ask("GET", "/")
            self.assertEqual(status, 200)
            self.assertIn("const PROBE = async", page)
            self.assertIn('"tokens": ["system-ui", "sans-serif"]', page)
            self.assertEqual(ask("GET", "/blank")[1], T.BLANK)
            self.assertEqual(ask("GET", "/tools/text_fonts.py")[0], 404, "the page serves no file")
            self.assertEqual(ask("POST", "/result", json.dumps(self.GOOD)), (200, "stored"))
            self.assertEqual(took[0]["stacks"]["400 | system-ui, sans-serif"]["same"], ["Roboto", "Google Sans"])
            self.assertEqual(ask("POST", "/result", "{}")[0], 400)
            try:  # (too long: refused by its length, before it is read; the sender may find the door shut while it writes)
                self.assertEqual(ask("POST", "/result", "x" * 700_000)[0], 400)
            except (BrokenPipeError, ConnectionResetError):
                pass
            self.assertEqual(ask("POST", "/elsewhere", json.dumps(self.GOOD))[0], 400)
            self.assertEqual(len(took), 1)
        finally:
            server.shutdown()
            server.server_close()
            T.ProbePage.took = None

    def test_the_document_of_a_record(self):
        found = {"rows": [{"file": "index.html", "line": 3, "what": "body", "declared": "font: 14px system-ui, sans-serif", "weight": "400", "style": "normal",
                           "stack": ["system-ui", "sans-serif"], "key": "system-ui, sans-serif", "canvas": False, "notes": [], "kind": "page"}], "inherits": {"index.html": 2}, "sets": {}, "texts": {}}
        entry = T.tidy(self.GOOD, set())
        rec = {"system": "a phone", "measured": "2026-12-28", "browsers": {"chromium": {"version": "140", "listed": None, "tried": 99, "stacks": entry}, "webkit": {"error": "not installed"}}}
        text = T.render(found, {"pixel": rec})
        self.assertIn("| S1 (400) | system-ui, sans-serif | Roboto (by `system-ui`) |", text)
        self.assertIn("| S1 (600, 700) | system-ui, sans-serif | not measured since it was added |", text)
        self.assertIn("Webkit did not start: not installed.", text)
        self.assertIn("| Roboto | 400 | 1.172 | 0.928 | 0.562 | 0.500 | chromium |", text)
        self.assertIn("| `body` | `font: 14px system-ui, sans-serif` | S1 | 400 |", text)
        self.assertIn("2 more of its rules take `font: inherit`", text)


if __name__ == "__main__":
    unittest.main()
