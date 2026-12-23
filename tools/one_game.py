# SPDX-License-Identifier: AGPL-3.0-or-later
"""What only the line game reaches: the code, the strings and the line files' readers that go with it (#1413).

    python -I tools/one_game.py                 # the code by module, its lines and bytes
    python -I tools/one_game.py --units         # each function, class and constant with its lines
    python -I tools/one_game.py --units src/route.js
    python -I tools/one_game.py --strings       # the strings of src/i18n.js only that code asks for
    python -I tools/one_game.py --files         # who names each kind of data/lineN.* file, in src/ and tools/
    python -I tools/one_game.py --tests         # the scripts of tools/ that import that code or open a line game
    python -I tools/one_game.py --unused        # what neither game reaches today (not in the lists above), and who in tools/
                                                # takes it: what a check or an open tool stands on cannot go by itself
    python -I tools/one_game.py --imports       # the imports of modules that stay which name code that goes: they go with it
    python -I tools/one_game.py --write         # the generated tables of docs/one-game.md

The code is found as a bundler drops unused code. The page's entry, src/main.js, hands an address without a line to
the city's page and waits there for ever: what stands below that point is the line game's own. With it left out, a
function, class, constant or method is the line game's only when no code still reached names it. Every doubt keeps
the code: a method lives while anything reached names a method so, whatever the object. So the list is a lower
bound: a branch inside a function both games run is not in it (docs/one-game.md lists those by hand).
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = "docs/one-game.md"
ENTRY, HANDOVER = "src/main.js", "startCity"  # (the statement of the entry that calls it ends what both games run)
DECL = ("function", "class", "const", "let", "var")
BEFORE_REGEX = {"return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do", "await", "yield"}
WORD = re.compile(r"[A-Za-z_$][\w$]*")
NUMBER = re.compile(r"(?:0[xXbBoO][\da-fA-F_]+|(?:\d[\d_]*)?\.?\d[\d_]*(?:[eE][+-]?\d+)?)n?")
# a name of a line's file: line17.json, `data/line${id}.dtm.json`, f"line{n}.ground.json", "line%s.json", lineN.zps.json
LINE_FILE = re.compile(r"\bline(?:\$?\{[^{}]*\}|%s|\d+|N|\*|<[^<>]*>)[.-]([a-z]\w*(?:\.[a-z]\w*)*)")
SUFFIXES = ("json", "bin", "geojson")


def tokens(text):
    """[(kind, value, line)] of a script without its comments: id, str (a quoted string, or a template without
    expressions), part and end (a template's text up to an expression, and after its last one), num, re, p (one character
    of punctuation)."""
    out, i, line, n = [], 0, 1, len(text)
    depth, templates = 0, []  # (templates: the brace depth at which each open template goes on)

    def template(i, line, whole):
        """The template's text from i to its end or its next expression (`whole`: from its first character)."""
        j = i
        while j < n and text[j] != "`" and not text.startswith("${", j):
            j += 2 if text[j] == "\\" else 1
        out.append(("part" if text.startswith("${", j) else "str" if whole else "end", text[i:j], line))
        line += text.count("\n", i, j)
        if text.startswith("${", j):
            return j + 2, line, True
        return j + 1, line, False

    while i < n:
        c = text[i]
        if c == "\n":
            line, i = line + 1, i + 1
        elif c.isspace():
            i += 1
        elif text.startswith("//", i):
            i = text.find("\n", i) if "\n" in text[i:] else n
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            line, i = line + text.count("\n", i, j), j
        elif c in "'\"":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            out.append(("str", text[i + 1:j], line))
            i = j + 1
        elif c == "`" or (c == "}" and templates and templates[-1] == depth):
            if c == "}":
                templates.pop()
            i, line, goes_on = template(i + 1, line, c == "`")
            if goes_on:
                templates.append(depth)
        elif c == "/" and (not out or (out[-1][0] == "p" and out[-1][1] not in ")]}") or out[-1][1] in BEFORE_REGEX):
            j, inside = i + 1, False
            while j < n and (text[j] != "/" or inside):
                inside = True if text[j] == "[" else False if text[j] == "]" else inside
                j += 2 if text[j] == "\\" else 1
            j += 1
            while j < n and text[j].isalpha():
                j += 1
            out.append(("re", text[i:j], line))
            i = j
        elif m := WORD.match(text, i):
            out.append(("id", m[0], line))
            i = m.end()
        elif c.isdigit() or (c == "." and i + 1 < n and text[i + 1].isdigit()):
            m = NUMBER.match(text, i)
            out.append(("num", m[0], line))
            i = m.end()
        else:
            depth += (c == "{") - (c == "}")
            out.append(("p", c, line))
            i += 1
    return out


TEXT = ("str", "part", "end")
GOES_ON = {"in", "instanceof", "of", "as", "from", "else", "catch", "finally"}  # (a word that goes on with the statement before)


def parted(tk, j):
    """Whether a statement ends between the tokens j - 1 and j with no semicolon: a new line that starts with a word, after
    what an expression may end with. (A statement cut in two where it went on is no harm: both run as the module loads.)"""
    a, b = tk[j - 1], tk[j]
    if b[0] != "id" or b[1] in GOES_ON or b[2] <= a[2] + (a[1].count("\n") if a[0] in TEXT else 0):
        return False
    return a[0] in ("num", "re", "str", "end") or (a[0] == "id" and a[1] not in BEFORE_REGEX) or a[1] in (")", "]", "}")


def closes(tk, i):
    """The index past the bracket that closes the one at i."""
    d = 0
    for j in range(i, len(tk)):
        if tk[j][0] == "p":
            d += (tk[j][1] in "({[") - (tk[j][1] in ")}]")
            if d == 0:
                return j + 1
    return len(tk)


class Unit:
    """A top-level statement of a module, or a method of its class: the names it declares, its tokens and lines."""

    def __init__(self, module, kind, names, tk, exported=False, owner=None):
        self.module, self.kind, self.names, self.exported, self.owner = module, kind, names, exported, owner
        self.said(tk)
        self.first, self.last = tk[0][2], max(x[2] + (x[1].count("\n") if x[0] in TEXT else 0) for x in tk)
        self.live, self.methods = False, []

    def said(self, tk):
        """What its tokens name: words, strings, and `lent`: names it takes nothing of but `.prototype`."""
        self.words = {v for k, v, _ in tk if k == "id"}
        self.strings = {v for k, v, _ in tk if k in TEXT}
        self.ends = {v for k, v, _ in tk if k == "end"}
        plain = {x[1] for i, x in enumerate(tk) if x[0] == "id" and [y[1] for y in tk[i + 1:i + 3]] != [".", "prototype"]}
        self.lent = self.words - plain

    @property
    def name(self):
        own = ", ".join(self.names) or "(statement)"
        return f"{self.owner.names[0]}.{own}" if self.owner else own


def declared(tk):
    """The names a const, let or var statement declares at its own level, destructured ones too."""
    out, i, naming = [], 1, True
    while i < len(tk):
        k, v, _ = tk[i]
        if naming and v in ("{", "["):
            end = closes(tk, i)
            for j in range(i + 1, end - 1):
                if tk[j][0] == "id" and tk[j + 1][1] != ":":
                    out.append(tk[j][1])
            i, naming = end, False
            continue
        if naming and k == "id":
            out.append(v)
            naming = False
        elif k == "p" and v in "({[":
            i = closes(tk, i)
            continue
        elif k == "p" and v == ",":
            naming = True
        i += 1
    return out


def methods(module, cls, tk):
    """A class's tokens parted into (the class without its named methods, [a Unit for each method])."""
    body = next(i for i, x in enumerate(tk) if x[1] == "{" and x[0] == "p")
    end, i, rest, out = closes(tk, body) - 1, body + 1, list(tk[:body + 1]), []
    while i < end:
        a = i
        while tk[i][0] == "id" and tk[i][1] in ("static", "async", "get", "set") and tk[i + 1][1] not in ("(", "=", ";"):
            i += 1
        while tk[i][1] in ("*", "#"):
            i += 1
        name, j = tk[i], i + 1
        if j < end and tk[j][1] == "(":  # a method: its arguments, its body
            j = closes(tk, closes(tk, j))
            if name[1] == "constructor":
                rest += tk[a:j]
            else:
                out.append(Unit(module, "method", [name[1]], tk[a:j], owner=cls))
        else:  # a field, or a static block
            while j < end and tk[j][1] != ";":
                j = closes(tk, j) if tk[j][0] == "p" and tk[j][1] in "({[" else j + 1
            j += j < end
            rest += tk[a:j]
        i = max(j, a + 1)
    return rest + list(tk[end:]), out


class Module:
    """A script's top-level statements (units), what it imports ({local name: (path, name there)}) and loads."""

    def __init__(self, path, text):
        self.path, self.units, self.names, self.loads, self.passed = path, [], {}, set(), {}
        self.lines = text.count("\n")
        self.live = False
        tk, i = tokens(text), 0
        while i < len(tk):
            i = self.statement(tk, i)
        self.by_name = {n: u for u in self.units if not u.owner for n in u.names}

    def at(self, spec):
        return os.path.normpath(os.path.join(os.path.dirname(self.path), spec)).replace(os.sep, "/")

    def statement(self, tk, a):
        i, exported = a, False
        if tk[i][1] == "import" and tk[i + 1][1] not in ("(", "."):
            return self.imported(tk, a)
        if tk[i][1] == "export":
            i, exported = i + 1, True
            if tk[i][1] == "default":
                i += 1
            if tk[i][1] in ("{", "*"):
                return self.passed_on(tk, i)
        if tk[i][1] == "async" and tk[i + 1][1] == "function":
            i += 1
        kind = tk[i][1] if tk[i][0] == "id" and tk[i][1] in DECL else "statement"
        if kind in ("function", "class"):
            j = i + 1 + (tk[i + 1][1] == "*")
            names = [tk[j][1]] if tk[j][0] == "id" and tk[j][1] != "extends" else []
            if kind == "function":
                j = closes(tk, j + len(names))  # (past the arguments)
            while tk[j][1] != "{":
                j += 1
            end = closes(tk, j)
            unit = Unit(self.path, kind, names, tk[a:end], exported)
            if kind == "class":
                own, unit.methods = methods(self.path, unit, tk[a:end])
                unit.said(own)
                self.units += [unit, *unit.methods]
            else:
                self.units.append(unit)
            return end
        j = i
        while j < len(tk) and tk[j][1] != ";":
            if j > i + 1 and parted(tk, j) and not (kind == "statement" and tk[i][1] in ("if", "for", "while", "do")):
                j -= 1
                break
            block = tk[j][1] == "{" and tk[j][0] == "p"
            j = closes(tk, j) if tk[j][0] == "p" and tk[j][1] in "({[" else j + 1
            # (a block of a statement that needs no semicolon: if, for, try)
            if kind == "statement" and block and tk[i][1] in ("if", "for", "while", "try", "{") and \
                    not (j < len(tk) and tk[j][1] in ("else", "catch", "finally")):
                j -= 1
                break
        end = min(j + 1, len(tk))
        if end - a > 1:
            self.units.append(Unit(self.path, kind, declared(tk[i:end]) if kind != "statement" else [], tk[a:end], exported))
        return end

    def imported(self, tk, a):
        j = a + 1
        while tk[j][0] != "str":
            j += 1
        spec, i = tk[j][1], a + 1
        if spec.startswith("."):
            path = self.at(spec)
            self.loads.add(path)
            while i < j:
                if tk[i][0] == "id" and tk[i][1] not in ("from", "as"):
                    there = here = tk[i][1]
                    if tk[i + 1][1] == "as":
                        here, i = tk[i + 2][1], i + 2
                    self.names[here] = (path, there)
                elif tk[i][1] == "*":
                    self.names[tk[i + 2][1]], i = (path, "*"), i + 2
                i += 1
        return j + 1 + (j + 1 < len(tk) and tk[j + 1][1] == ";")

    def passed_on(self, tk, i):
        """`export { a, b as c } [from './x.js']` and `export * from './x.js'`: {the name given: (path, name there)}."""
        end = closes(tk, i) if tk[i][1] == "{" else i + 1
        path = self.path
        j = end
        if j + 1 < len(tk) and tk[j][1] == "from":
            path, j = self.at(tk[j + 1][1]), j + 2
            self.loads.add(path)
        k = i + 1
        while k < end - 1:
            if tk[k][0] == "id":
                there = given = tk[k][1]
                if tk[k + 1][1] == "as":
                    given, k = tk[k + 2][1], k + 2
                self.passed[given] = (path, there)
            k += 1
        if tk[i][1] == "*":
            self.passed["*"] = (path, "*")
        return j + (j < len(tk) and tk[j][1] == ";")


class Code:
    """The scripts of a page's folder, and what of them its pages reach: with the line game's part left out, or (`whole`)
    as they are today."""

    def __init__(self, root=ROOT, whole=False):
        self.root, self.whole = root, whole
        paths = sorted(glob.glob(os.path.join(root, "src", "**", "*.js"), recursive=True))
        self.text = {os.path.relpath(p, root).replace(os.sep, "/"): read(p) for p in paths}
        self.modules = {p: Module(p, t) for p, t in self.text.items()}
        self.entries = {}  # a page -> the scripts it starts
        for page in sorted(glob.glob(os.path.join(root, "*.html"))):
            self.entries[os.path.basename(page)] = [s for s in re.findall(r"""<script[^>]*\ssrc=["']([^"':]+)["']""", read(page))
                                                    if s in self.modules]
        self.words, self.todo = set(), []
        self.waiting = {}  # a method's name -> the methods of the classes reached, not reached yet themselves
        for scripts in self.entries.values():
            for s in scripts:
                self.load(s)
        while self.todo:
            self.reach(self.todo.pop())

    def load(self, path):
        """A module loaded: its statements that declare nothing run, and what it imports loads."""
        m = self.modules.get(path)
        if m is None or m.live:
            return
        m.live = True
        units = m.units
        if path == ENTRY and not self.whole:
            last = next((i for i, u in enumerate(units) if u.kind == "statement" and HANDOVER in u.words), None)
            if last is None:
                raise SystemExit(f"{ENTRY}: no statement calls {HANDOVER}(): the hand-over to the city's page is not found")
            for u in units[:last + 1]:
                self.mark(u)
            for n in {n for u in units[:last + 1] for n in u.words} & set(m.names):
                self.load(m.names[n][0])
            return
        for p in sorted(m.loads):
            self.load(p)
        for u in units:
            if u.kind == "statement" or path == ENTRY:  # (the entry's constants are the page's making: `const x = init()`)
                self.mark(u)

    def mark(self, unit):
        if unit.live:
            return
        unit.live = True
        self.todo.append(unit)
        for u in unit.methods:  # (a class: its methods named anywhere reached, now or later)
            if u.names[0] in self.words:
                self.mark(u)
            else:
                self.waiting.setdefault(u.names[0], []).append(u)

    def take(self, unit, by, word):
        """What `by` reaches of a unit it names: all of it; of a class it only takes `.prototype` of, the methods it names."""
        if word in by.lent and unit.methods:
            for u in unit.methods:
                if u.names[0] in by.words or u.names[0] in by.strings:
                    self.mark(u)
        else:
            self.mark(unit)

    def named(self, path, name, by=None, word=None):
        """The unit another module's import of a name reaches (`by`: the unit that names it, as `word`)."""
        m = self.modules.get(path)
        if m is None:
            return
        self.load(path)
        if name == "*":
            for u in m.units:
                if u.exported:
                    self.mark(u)
            return
        if name in m.by_name:
            if by:
                self.take(m.by_name[name], by, word)
            else:
                self.mark(m.by_name[name])
        elif name in m.passed and m.passed[name] != (path, name):
            self.named(*m.passed[name], by, word)
        elif "*" in m.passed and name not in m.names:
            self.named(m.passed["*"][0], name, by, word)
        elif name in m.names:  # (imported, then given on)
            self.named(*m.names[name], by, word)

    def reach(self, unit):
        m = self.modules[unit.module]
        for w in unit.words:
            if w in m.by_name:
                self.take(m.by_name[w], unit, w)
            elif w in m.names:
                self.named(*m.names[w], unit, w)
        for s in unit.strings:  # (a module or a worker loaded as it runs; the names taken of it are among the words)
            if s.startswith(".") and s.endswith(".js") and m.at(s) in self.modules:
                p = m.at(s)
                self.load(p)
                for w in unit.words & set(self.modules[p].by_name):
                    self.named(p, w)
        for w in (unit.words | {s for s in unit.strings if WORD.fullmatch(s)}) - self.words:
            self.words.add(w)
            for u in self.waiting.pop(w, []):
                self.mark(u)

    def dead(self, path):
        """The units of a module nothing reaches; a class nothing makes stands for its methods, but for those lent."""
        return [u for u in self.modules[path].units if not u.live and not (u.owner and not u.owner.live)]

    def kept(self, unit):
        """The lines of a class nothing makes that stay: the methods another class takes of its prototype."""
        return {i for u in unit.methods if u.live and not unit.live for i in range(self.span(u)[0], u.last + 1)}

    def unloaded(self):
        """The modules no page loads once the line game is out, main.js apart: gone whole."""
        return sorted(p for p, m in self.modules.items() if not m.live)

    def span(self, unit):
        """(first, last) line of a unit with the comment lines right above it."""
        rows, a = self.text[unit.module].split("\n"), unit.first
        while a > 1 and rows[a - 2].strip().startswith("//") and "SPDX" not in rows[a - 2]:
            a -= 1
        return a, unit.last


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def unused(code):
    """{module: the lines nothing reaches}; a module no page loads, all of it."""
    out = {}
    gone = set(code.unloaded())
    for path, m in code.modules.items():
        took = set(range(1, m.lines + 1)) if path in gone else set()
        for u in [] if took else code.dead(path):
            a, b = code.span(u)
            took |= set(range(a, b + 1)) - code.kept(u)
        out[path] = took
    return out


def removable(code, today=None):
    """[{module, whole, lines, of, bytes, units: [(first, last, name)]}], the largest first: what goes with the line
    game. What nothing reaches already `today` (Code(whole=True)) is not the line game's: left out."""
    before = unused(today or Code(code.root, whole=True))
    out = []
    for path, took in unused(code).items():
        took -= before[path]
        if not took:
            continue
        m, rows = code.modules[path], code.text[path].split("\n")
        whole = not m.live
        units = [] if whole else [(*code.span(u), u.name) for u in code.dead(path) if set(range(u.first, u.last + 1)) & took]
        out.append({"module": path, "whole": whole, "lines": len(took), "of": m.lines,
                    "bytes": sum(len(rows[i - 1].encode()) + 1 for i in took), "units": units})
    return sorted(out, key=lambda r: -r["lines"])


def strings(code):
    """[(line, key)] of src/i18n.js's strings no code still reached asks for; and those nothing asks for today."""
    path = "src/i18n.js"
    if path not in code.text:
        return [], []
    # (a key made at run time, t(`pen.${k}`), t(`${page}.failed`): its part before the expression, or after it)
    made, made_end = re.compile(r"[a-z]\w*\.[\w.]*"), re.compile(r"(?:\.\w+)+")
    keys = {}
    for i, ln in enumerate(code.text[path].split("\n"), 1):
        for k in re.findall(r"(?:^|[,{]\s*|^\s*)'([\w.]+)':\s", ln):
            keys.setdefault(k, i)
    pages = " ".join(read(os.path.join(code.root, p)) for p in code.entries)
    asked = {True: set(), False: set()}  # (by the code still reached, by all of it)
    ends = {True: set(), False: set()}  # (the texts after a template's last expression)
    for m in code.modules.values():
        for u in m.units:
            if m.path == path and "DICT" in u.names:
                continue
            for live in {False, u.live}:
                asked[live] |= u.strings
                ends[live] |= {e for e in u.ends if made_end.fullmatch(e)}
    in_pages = set(re.findall(r"[\w.]+\.[\w.]+", pages))

    def used(k, live):
        return k in asked[live] or k in in_pages or any(k.endswith(e) for e in ends[live]) or \
            any(k.startswith(p) for p in asked[live] if made.fullmatch(p) and p not in keys)
    nobody = [(i, k) for k, i in keys.items() if not used(k, False)]
    line = [(i, k) for k, i in keys.items() if used(k, False) and not used(k, True)]
    return sorted(line), sorted(nobody)


def line_files(root=ROOT):
    """{a line file's kind ('dtm.json'): {script: [the lines that name it]}}; comment lines and docstrings left out where
    the language is told by its extension, so a tool that only speaks of a file is not its reader."""
    out = {}
    names = sorted(glob.glob(os.path.join(root, "src", "**", "*.js"), recursive=True)
                   + glob.glob(os.path.join(root, "tools", "**", "*.py"), recursive=True)
                   + glob.glob(os.path.join(root, "tools", "**", "*.js"), recursive=True))
    for path in names:
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        text = read(path)
        rows = text.split("\n")
        skip = documented(text) if path.endswith(".py") else {i for i, ln in enumerate(rows, 1) if ln.lstrip().startswith(("//", "*"))}
        for i, ln in enumerate(rows, 1):
            if i in skip:
                continue
            for m in LINE_FILE.finditer(ln):
                kind = m[1]
                if kind.split(".")[-1] in SUFFIXES:
                    out.setdefault(kind, {}).setdefault(rel, []).append(i)
    return out


def documented(text):
    """The lines of a Python script that are its comments or a docstring."""
    import ast
    out = {i for i, ln in enumerate(text.split("\n"), 1) if ln.lstrip().startswith("#")}
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return out
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            d = n.body[0]
            if isinstance(d, ast.Expr) and isinstance(d.value, ast.Constant) and isinstance(d.value.value, str):
                out |= set(range(d.lineno, d.end_lineno + 1))
    return out


OPENS_LINE = re.compile(r"""[?&]line=(?:\d+|\{|\$\{|%s|["'] ?\+)|\bstartRun\b|--lines["', ]+\d""")
OPENS_CITY = re.compile(r"""[?&]line=city|\bcityPage\b|window\.ride\b|--lines["', ]+city""")


TAKES = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(\s*)['"][./]*(src/[\w/]+\.js)['"]""")


def names_gone(code):
    """{module: the names of its top level nothing reaches}."""
    out = {p: {n for u in m.units if not u.owner and not u.live for n in u.names} for p, m in code.modules.items()}
    return {p: names for p, names in out.items() if names}


def users(code, gone=None):
    """{script of tools/: {'line': it opens a line game, 'city': the city's page, 'code': {module: [what of the line
    game's own code, or of `gone`, it takes]}}} for those with either. A script takes what it names of a module it imports."""
    if gone is None:
        idle = names_gone(Code(code.root, whole=True))
        gone = {m: left for m, names in names_gone(code).items() if (left := names - idle.get(m, set()))}
    out = {}
    for path in sorted(glob.glob(os.path.join(code.root, "tools", "**", "*.py"), recursive=True)
                       + glob.glob(os.path.join(code.root, "tools", "**", "*.js"), recursive=True)):
        rel, text = os.path.relpath(path, code.root).replace(os.sep, "/"), read(path)
        skip = documented(text) if path.endswith(".py") else {i for i, ln in enumerate(text.split("\n"), 1) if ln.lstrip().startswith("//")}
        body = "\n".join("" if i in skip else ln for i, ln in enumerate(text.split("\n"), 1))
        words = set(WORD.findall(body))
        took = {m: sorted(gone[m] & words) for m in sorted(set(TAKES.findall(body)) & set(gone)) if gone[m] & words}
        line, city = bool(OPENS_LINE.search(body)), bool(OPENS_CITY.search(body))
        if took or line:
            out[rel] = {"line": line, "city": city, "code": took}
    return out


def imports_gone(code):
    """{module that stays: {module it imports of: [the names that go]}}: a page does not start on an import of a name that
    is not there, whether anything uses it or not."""
    gone, out = names_gone(code), {}
    for p, m in code.modules.items():
        if not m.live or p == ENTRY:
            continue
        for here, (path, there) in m.names.items():
            # (a class whose prototype still lends its methods is gone in part only: named by what stays)
            if there in gone.get(path, ()) and not any(u.live and here in u.words for u in m.units):
                out.setdefault(p, {}).setdefault(path, []).append(there)
    return out


def takers_table(code):
    """The scripts of tools/ that take code that goes with the line game, or that no page reaches today."""
    out = ["| Script | Takes of the line game's code | Takes of what no page reaches today |", "|---|---|---|"]
    today = Code(code.root, whole=True)
    line, idle = users(code), users(today, names_gone(today))

    def said(u):
        return "; ".join(f"`{m[4:]}` {', '.join(n[:6])}{f' and {len(n) - 6} more' if len(n) > 6 else ''}" for m, n in u.items()) or "-"
    for p in sorted(set(line) | set(idle)):
        a, b = (said(u.get(p, {}).get("code", {})) for u in (line, idle))
        if a != "-" or b != "-":
            out.append(f"| `{p[6:]}` | {a} | {b} |")
    return "\n".join(out)


def code_table(code):
    rows = removable(code)
    out = ["| Module | Goes | Of | KB | What of it |", "|---|---|---|---|---|"]
    for r in rows:
        what = "all of it" if r["whole"] else ", ".join(f"{n} ({a}-{b})" if a != b else f"{n} ({a})" for a, b, n in r["units"][:6])
        if len(r["units"]) > 6:
            what += f" and {len(r['units']) - 6} more"
        if r["module"] == ENTRY:
            what = f"all below the hand-over (line {min(a for a, _, _ in r['units'])} on), and what only it imports"
        out.append(f"| `{r['module']}` | {r['lines']} | {r['of']} | {r['bytes'] / 1000:.1f} | {what} |")
    out.append(f"| **together** | **{sum(r['lines'] for r in rows)}** | | **{sum(r['bytes'] for r in rows) / 1000:.0f}** | "
               f"{sum(r['whole'] for r in rows)} modules whole, parts of {sum(not r['whole'] for r in rows)} |")
    return "\n".join(out)


def files_table(root=ROOT):
    out = ["| File | Named in `src/` | Named in `tools/` (tests apart) | Tests |", "|---|---|---|---|"]
    for kind, by in sorted(line_files(root).items()):
        page = [f"`{p[4:]}`:{v[0]}" for p, v in by.items() if p.startswith("src/")]
        test = [p for p in by if os.path.basename(p).startswith("test_")]
        tool = [f"`{p[6:]}`" for p in by if p.startswith("tools/") and p not in test]
        out.append(f"| `lineN.{kind}` | {', '.join(page) or '-'} | {', '.join(tool) or '-'} | {len(test)} |")
    return "\n".join(out)


def written(text, code):
    """docs/one-game.md's text with its generated tables made again (each between `<!-- one_game.py NAME -->` and
    `<!-- /one_game.py -->`)."""
    made = {"code": lambda: code_table(code), "files": lambda: files_table(code.root), "takers": lambda: takers_table(code)}

    def fill(m):
        if m[1] not in made:
            raise SystemExit(f"{DOC}: no generated table named {m[1]} ({', '.join(made)})")
        return f"<!-- one_game.py {m[1]} -->\n\n{made[m[1]]()}\n\n<!-- /one_game.py -->"
    return re.sub(r"<!-- one_game\.py (\w+) -->.*?<!-- /one_game\.py -->", fill, text, flags=re.S)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--units", nargs="?", const="", metavar="MODULE", help="each function, class, method and constant (of one module)")
    ap.add_argument("--strings", action="store_true", help="the strings only that code asks for")
    ap.add_argument("--files", action="store_true", help="who names each kind of data/lineN.* file")
    ap.add_argument("--tests", action="store_true", help="the scripts of tools/ that import that code or open a line game")
    ap.add_argument("--unused", action="store_true", help="what nothing reaches today already, in neither game")
    ap.add_argument("--imports", action="store_true", help="the imports of modules that stay which name code that goes")
    ap.add_argument("--json", metavar="FILE", help="all of it as JSON")
    ap.add_argument("--write", action="store_true", help=f"the generated tables of {DOC}")
    a = ap.parse_args(argv)
    if a.files:
        for kind, by in sorted(line_files().items()):
            print(f"lineN.{kind}")
            for p, at in by.items():
                print(f"  {p}: {', '.join(map(str, at))}")
        return 0
    code = Code()
    if a.unused:
        today = Code(whole=True)
        takers = users(today, names_gone(today))
        for path, took in unused(today).items():
            if took:
                names = "all of it" if not today.modules[path].live else ", ".join(u.name for u in today.dead(path))
                print(f"{path}: {len(took)} lines ({names})")
                for p, u in takers.items():
                    if path in u["code"]:
                        print(f"    {p} takes {', '.join(u['code'][path])}")
    elif a.imports:
        for p, by in imports_gone(code).items():
            print(f"{p}: {'; '.join(f'{m}: ' + ', '.join(n) for m, n in by.items())}")
    elif a.write:
        path = os.path.join(ROOT, DOC)
        text = written(read(path), code)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print(f"wrote {DOC}")
    elif a.json:
        line, nobody = strings(code)
        with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"code": removable(code), "strings": line, "unused_strings": nobody, "files": line_files(), "tools": users(code)}, fh, indent=1)
        print(f"wrote {a.json}")
    elif a.units is not None:
        for r in removable(code):
            if a.units in ("", r["module"]):
                print(f"{r['module']}: {r['lines']} of {r['of']} lines{' (all of it)' if r['whole'] else ''}")
                for first, last, name in r["units"]:
                    print(f"  {first}-{last} {name}")
    elif a.strings:
        line, nobody = strings(code)
        for title, got in (("asked for by the line game's own code only", line), ("asked for by nothing", nobody)):
            print(f"{len(got)} strings {title}:")
            for i, k in got:
                print(f"  src/i18n.js:{i} {k}")
    elif a.tests:
        got = users(code)
        for p, u in got.items():
            print(f"{p}: {'both games' if u['line'] and u['city'] else 'a line game' if u['line'] else 'its code only'}"
                  f"{''.join(f'; {m}: ' + ', '.join(n) for m, n in u['code'].items())}")
        print(f"{len(got)} scripts, {sum(u['line'] for u in got.values())} of them opening a line game")
    else:
        rows = removable(code)
        for r in rows:
            print(f"{r['lines']:6} of {r['of']:5}  {r['bytes'] / 1000:7.1f} kB  {r['module']}{' (all of it)' if r['whole'] else ''}")
        print(f"{sum(r['lines'] for r in rows):6} lines, {sum(r['bytes'] for r in rows) / 1000:.1f} kB; at least: the branches of shared functions are not counted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
