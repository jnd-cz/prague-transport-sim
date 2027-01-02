# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game's code in a few files for the host (#1682; docs/deployment.md, Packed code). The code itself stays plain modules.

    python -I tools/pack_code.py                          # the packs of this checkout: modules and bytes
    python -I tools/pack_code.py --where pack-game.1a2b3c4d5e.js:1234   # the module and line of a line of a pack, as a
                                                          # player's note names it (run it in a checkout of that commit)
    python -I tools/pack_code.py --out DIR                # the packs as files, to read

build(root) gives {path: bytes}: index.html starting the packs, src/pack-*.js and their source maps. tools/deploy.py and
tools/make_dist.py make them from the checkout each time and never read one from disk, so none can be stale; none is in git.
TRAM_PACKED=1 makes every tool's server (tools/serve.py) serve them in place of the modules: the tests on the packed page.

The packs: `game` is all that the page's own scripts import at once, `later` what the game imports during a ride or behind a
setting, `rare` what follows from RARE, and each worker has its own; `start` begins the game. A module becomes a function that
runs once, when it is first imported, in the order the modules would run. Comments and indents are left out and every line
stays in its place, so a pack's line is a module's line. All names carry one hash of all the packs: a page never mixes two
builds, and the host may let browsers keep them for good.

It knows the imports and exports this code writes and refuses the rest with the file and line: a default export, an exported
`let` (an importer would keep its first value), modules that import each other in a ring, top-level await in a module others
import. After leaving the comments out it reads each module again: every token must be as it was.
"""
import argparse
import functools
import gzip
import hashlib
import html
import json
import os
import posixpath
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = "index.html"
NAME = re.compile(r"^src/pack-([A-Za-z]+)\.([0-9a-f]{10})\.js(\.map)?$")
# the modules behind a day of the year or a setting: with all that only they import they are no part of a ride's own pack
RARE = ("src/christmasTram.js", "src/greasingCar.js", "src/greasingCarModel.js", "src/historicShow.js", "src/networkReview.js")
LATER = "src/later.js"  # (its packIn waits for a pack asked for later)
BUILD = "@BUILD@"  # (stands for the hash until the packs are whole)
HEAD = "/* SPDX-License-Identifier: AGPL-3.0-or-later. Made by tools/pack_code.py from the modules beside this file; https://github.com/jnd-cz/prague-transport-sim */"

# ------------------------------------------------------------------ reading the code
TOKEN = re.compile(r"""(?P<gap>(?:[\s\ufeff]+|//[^\n]*|/\*.*?\*/)+)|(?P<string>'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")|(?P<word>[\w$]+|\#[\w$]+)|(?P<mark>\+\+|--|=>|\?\.(?!\d)|.)""", re.S)
REGEX = re.compile(r"/(?:[^/\\\[\n]|\\[^\n]|\[(?:[^\]\\\n]|\\[^\n])*\])+/\w*")
TEMPLATE = re.compile(r"(?:[^`\\$]|\\.|\$(?!\{))*(`|\$\{)", re.S)
BEFORE_REGEX = {"return", "typeof", "case", "in", "of", "delete", "void", "throw", "else", "do", "instanceof", "yield", "await", "new"}
OPENS, CLOSES = {"(": ")", "[": "]", "{": "}"}, {")", "]", "}"}


class Refused(SystemExit):
    """Code this packer does not know: packed it might run as something else."""

    def __init__(self, path, text, at, why):
        super().__init__(f"{path}:{text.count(chr(10), 0, at) + 1}: {why}")


def tokens(path, text):
    """[(kind, text, where, depth)]: gap (spaces and comments), string, template (a part of one), regex, word, mark; depth:
    how many brackets are open around it."""
    out, stack, at, before, last = [], [], 0, None, None  # before, last: the two tokens before, without gaps

    def template(start):
        m = TEMPLATE.match(text, start)
        if not m:
            raise Refused(path, text, start, "a template without its end")
        return m.end(), m[1] == "${"

    while at < len(text):
        c = text[at]
        ends_value = last is not None and (last[0] in ("string", "regex") or last[0] == "template" and not last[1].endswith("${")
                                           or last[0] == "word" and (last[1] not in BEFORE_REGEX or before is not None and before[1] in (".", "?."))
                                           or last[1] in ("]", ")", "++", "--") and last[4:] != (True,))
        depth = len(stack)
        if c == "`" or c == "}" and stack and stack[-1][0] == "`":
            if c == "}":
                stack.pop()
                depth -= 1
            end, opens = template(at + 1)
            kind = "template"
            if opens:
                stack.append(("`", at))
        elif c == "/" and text[at + 1:at + 2] not in ("/", "*") and not ends_value:
            if last is not None and last[1] == "}":
                raise Refused(path, text, at, "a / after a }: a division or a pattern?")
            m = REGEX.match(text, at)
            if not m:
                raise Refused(path, text, at, "a pattern without its end")
            kind, end = "regex", m.end()
        else:
            m = TOKEN.match(text, at)
            kind, end = m.lastgroup, m.end()
            if kind == "mark" and m[0] in ("'", '"', "/*"):
                raise Refused(path, text, at, "a string without its end")
        token = (kind, text[at:end], at, depth)
        if kind == "mark" and c in OPENS:
            stack.append((c, at, last is not None and last[1] in ("if", "while", "for", "with") and (before is None or before[1] not in (".", "?."))))
        elif kind == "mark" and c in CLOSES:
            if not stack or OPENS.get(stack[-1][0]) != c:
                raise Refused(path, text, at, f"a {c} that closes nothing")
            opened = stack.pop()
            token = (kind, c, at, depth - 1) + ((True,) if c == ")" and opened[2] else ())  # (True: after it a statement begins)
        out.append(token[:4])
        if kind != "gap":
            before, last = last, token
        at = end
    if stack:
        raise Refused(path, text, stack[-1][1], f"a {stack[-1][0]} without its end")
    return out


WORDS = re.compile(r"[\w$#\\]")


def spare(a, b):
    """Whether a space between two tokens says nothing."""
    x, y = a[-1], b[0]
    return not (WORDS.match(x) and WORDS.match(y) or x == y and x in "+-/" or "/" in (x, y) or x.isdigit() and y == ".")


def squeezed(toks):
    """The tokens as text: each gap its line breaks, or a space where one is needed."""
    out, last, gap = [], "", None
    for kind, text, *_ in toks:
        if kind == "gap":
            gap = (gap or "") + text
            continue
        if text == "":
            continue
        if gap is not None:
            n = gap.count("\n")
            out.append("\n" * n if n else "" if not last or spare(last, text) else " ")
            gap = None
        out.append(text)
        last = text
    if gap:
        out.append("\n" * gap.count("\n"))
    return "".join(out)


# ------------------------------------------------------------------ a module
class Module:
    """A module's imports and exports, and its text with both taken out."""

    def __init__(self, path, text):
        self.path, self.text = path, text
        self.imports = []   # [(module or package, [(its name, here)] or '*name' or None)]
        self.exports = {}   # {name: the name here}
        self.passed = []    # [(module, [(its name, the name given)] or None: all)]
        self.lazy = []      # [(index of `import`, index of `)`, module)] of import('./x.js')
        self.workers = []   # [(index of the string, module)] of new URL('./x.js', import.meta.url)
        self.waits = None   # where a top-level await stands
        self.toks = tokens(path, text)
        self.real = [i for i, t in enumerate(self.toks) if t[0] != "gap"]
        self.read()

    def refuse(self, i, why):
        raise Refused(self.path, self.text, self.toks[i][2], why)

    def beside(self, spec):
        return posixpath.normpath(posixpath.join(posixpath.dirname(self.path), spec)) if spec.startswith(".") else spec

    def drop(self, a, b):
        """The tokens real[a..b] taken out; the line breaks among them stay."""
        for i in range(self.real[a], self.real[b] + 1):
            if self.toks[i][0] != "gap":
                self.toks[i] = (self.toks[i][0], "", *self.toks[i][2:])

    def word(self, k):
        return self.toks[self.real[k]][1] if k < len(self.real) else ""

    def names(self, k):
        """[(name, as)] of a { } list beginning at real[k], and where it ends."""
        out, k = [], k + 1
        while self.word(k) != "}":
            name = other = self.word(k)
            k += 1
            if self.word(k) == "as":
                other, k = self.word(k + 1), k + 2
            if "default" in (name, other) or not re.fullmatch(r"[\w$]+", name + other):
                self.refuse(self.real[k - 1], "a name this packer does not know")
            out.append((name, other))
            if self.word(k) == ",":
                k += 1
        return out, k

    def source(self, k):
        """The module named at real[k], after `from`, and the statement's end."""
        t = self.toks[self.real[k]]
        if t[0] != "string":
            self.refuse(self.real[k], "an import without a name in quotes")
        return self.beside(t[1][1:-1]), k + (self.word(k + 1) == ";")

    def read(self):
        k, declared, arrow = 0, {}, False  # arrow: an async function in this statement, whose own await it may be
        while k < len(self.real):
            i = self.real[k]
            kind, text, at, depth = self.toks[i]
            member = k and self.word(k - 1) in (".", "?.")
            if depth == 0 and (text == ";" or kind == "word" and text == "async"):
                arrow = text == "async" and self.word(k + 1) != "function"
            if kind != "word" or member:
                k += 1
            elif text == "import" and self.word(k + 1) == "(":
                self.later(k)
                k += 2
            elif text == "import" and self.word(k + 1) == ".":
                self.address(k)
                k += 4
            elif depth == 0 and text == "import":
                k = self.static(k)
            elif depth == 0 and text == "export":
                k = self.export(k)
            else:
                if depth == 0 and text == "await" and self.waits is None and not arrow:
                    self.waits = at
                if depth == 0 and text in ("let", "var") and self.word(k + 1) not in ("{", "["):
                    for name in self.declared(k + 1):
                        declared[name] = i
                k += 1
        for name, here in self.exports.items():
            if here in declared:
                self.refuse(declared[here], f"{name} is exported and may change: an importer would keep its first value. Export a const object that holds it")

    def static(self, k):
        first, k, what = k, k + 1, None
        if self.toks[self.real[k]][0] != "string":
            if self.word(k) == "*":
                what, k = "*" + self.word(k + 2), k + 3
            elif self.word(k) == "{":
                what, k = self.names(k)
                k += 1
            else:
                self.refuse(self.real[k], "a default import")
            if self.word(k) != "from":
                self.refuse(self.real[k], "an import this packer does not know")
            k += 1
        module, end = self.source(k)
        self.imports.append((module, what))
        self.drop(first, end)
        return end + 1

    def export(self, k):
        i, word = self.real[k], self.word(k + 1)
        if word in ("{", "*"):
            names, end = self.names(k + 1) if word == "{" else (None, k + 1)
            if self.word(end + 1) == "from":
                module, end = self.source(end + 2)
                self.passed.append((module, names))
            elif names is None:
                self.refuse(i, "an export this packer does not know")
            else:
                self.exports.update({name: here for here, name in names})
                end += self.word(end + 1) == ";"
            self.drop(k, end)
            return end + 1
        n = k + 1 + (word == "async")
        if self.word(n) in ("function", "class"):
            n += 1 + (self.word(n + 1) == "*")
            self.exports[self.word(n)] = self.word(n)
        elif word == "const":
            if self.word(k + 2) in ("{", "["):
                self.refuse(i, "an export of several names taken from a value")
            self.exports.update({name: name for name in self.declared(k + 2)})
        else:
            self.refuse(i, f"`export {word}`: a function, a class, a const or a list of names is exported here, no changing value")
        self.drop(k, k)
        return k + 1

    def declared(self, k):
        """The names of a declaration whose first is at real[k]: `a = 1, b = 2;`."""
        out = [self.word(k)]
        while k < len(self.real) and not (self.word(k) == ";" and self.toks[self.real[k]][3] == 0):
            if self.word(k) == "," and self.toks[self.real[k]][3] == 0:
                out.append(self.word(k + 1))
            k += 1
        if k == len(self.real):
            self.refuse(self.real[k - 1], f"the declaration of {out[0]} has no ;")
        for name in out:
            if not re.fullmatch(r"[A-Za-z_$][\w$]*", name):
                self.refuse(self.real[k], f"the declaration of {out[0]}: {name!r} is no name")
        return out

    def later(self, k):
        t = self.toks[self.real[k + 2]]
        if t[0] != "string" or self.word(k + 3) != ")":
            self.refuse(self.real[k], "import() of something else than one name in quotes")
        self.lazy.append((self.real[k], self.real[k + 3], self.beside(t[1][1:-1])))

    def address(self, k):
        """import.meta.url: a pack is in src/, so it holds for a module that is there too. Before it, the file's name."""
        if [self.word(k + n) for n in (2, 3, 4)] != ["meta", ".", "url"] or posixpath.dirname(self.path) != "src":
            self.refuse(self.real[k], "import.meta of a module outside src/, or not its url")
        t = self.toks[self.real[k - 2]]
        if self.word(k - 1) == "," and t[0] == "string" and t[1][1:-1].endswith(".js"):
            self.workers.append((self.real[k - 2], self.beside(t[1][1:-1])))

    def body(self):
        """The module's text without comments, each line in its place; every token checked to be as it was."""
        text = squeezed(self.toks)
        a, b = ([t[1] for t in toks if t[0] != "gap" and t[1]] for toks in (self.toks, tokens(self.path, text)))
        if a != b:
            n = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            raise SystemExit(f"{self.path}: without its comments it reads otherwise, at {' '.join(a[n:n + 5])!r}")
        if text.count("\n") != self.text.count("\n"):
            raise SystemExit(f"{self.path}: its lines moved")
        return text


# ------------------------------------------------------------------ all of them
class Code:
    """The modules the page needs, and which pack each goes in."""

    def __init__(self, root=ROOT, read=None):
        self.root = root
        self.read = read or self.from_disk
        self.modules = {}
        self.page = self.read(PAGE)
        self.entries = re.findall(r'<script type="module" src="(src/[^"]+\.js)"></script>', self.page)
        if not self.entries:
            raise SystemExit(f"{PAGE}: no <script type=\"module\" src=\"src/...\">")
        self.groups = {}  # {module: pack}
        self.worker_of = {}  # {worker module: [its modules in the order they run]}
        self.sort()

    def from_disk(self, path):
        with open(os.path.join(self.root, path), encoding="utf-8", newline="") as fh:
            return fh.read().replace("\r\n", "\n")

    def module(self, path):
        if path not in self.modules:
            self.modules[path] = Module(path, self.read(path))
        return self.modules[path]

    def order(self, entries, known=()):
        """The modules the entries import at once, each after those it imports: as they run."""
        out, state = [], dict.fromkeys(known, 2)

        def visit(path, way):
            if state.get(path) == 2:
                return
            if state.get(path) == 1:
                raise SystemExit("modules that import each other: " + " -> ".join([*way[way.index(path):], path]))
            state[path] = 1
            m = self.module(path)
            for dep in [d for d, _ in m.imports] + [d for d, _ in m.passed]:
                if self.ours(dep):
                    visit(dep, [*way, path])
                    if self.module(dep).waits is not None:
                        raise Refused(dep, self.module(dep).text, self.module(dep).waits, f"a top-level await, and {path} imports it")
            state[path] = 2
            out.append(path)
        for e in entries:
            visit(e, [])
        return out

    @staticmethod
    def ours(path):
        return path.startswith("src/")

    def sort(self):
        for path in self.order(self.entries):
            self.groups[path] = "game"
        # (what the game imports later: RARE and what only they need apart; a module there may import more later)
        lazy = lambda: [d for p in list(self.groups) for _, _, d in self.module(p).lazy if self.ours(d)]  # noqa: E731
        for pack, wanted in (("later", lambda d: d not in RARE), ("rare", lambda d: True)):
            while new := [d for d in dict.fromkeys(lazy()) if d not in self.groups and wanted(d)]:
                for path in self.order(new, self.groups):
                    self.groups[path] = pack
        for path in list(self.groups):
            for _, w in self.module(path).workers:
                self.worker_of.setdefault(w, self.order([w]))
        if self.groups.get(LATER) != "game" or "packIn" not in self.module(LATER).exports:
            raise SystemExit(f"{LATER} packIn is not among the game's own modules: a lost pack would be missing in silence")
        for name in RARE:
            if self.groups.get(name) != "rare":
                raise SystemExit(f"RARE names {name}, which is {'in pack ' + self.groups[name] if name in self.groups else 'not imported later'}")
        for w, paths in self.worker_of.items():
            for p in paths:
                m = self.module(p)
                if m.workers or any(self.ours(d) for *_, d in m.lazy) or any(not self.ours(d) for d, _ in m.imports):
                    raise SystemExit(f"{w}: {p} imports a package, or a module later: a worker's pack has neither")

    def exported(self, path):
        """Every name the module exports, those it passes on included."""
        m, out = self.module(path), []
        for dep, names in m.passed:
            out += self.exported(dep) if names is None else [name for _, name in names]
        return list(dict.fromkeys([*m.exports, *out]))


def number(paths):
    return {p: f"$m{i}" for i, p in enumerate(sorted(paths))}


class Pack:
    """One pack's text, and the module and line each of its lines comes from."""

    def __init__(self, code, name, paths, number, group=lambda p: None):
        self.code, self.name, self.paths, self.number, self.group = code, name, paths, number, group
        self.packages, self.needs, self.lines, self.sources = [], {}, [], []
        bodies = [self.wrapped(p) for p in paths]
        once = "const $once=f=>{let m,d;return()=>d?m:(m=f(),d=true,m)};"
        head = "".join(f"import*as $x{i} from'{p}';" for i, p in enumerate(self.packages))
        head += "".join(f"import{{{','.join(sorted(ms, key=lambda m: int(m[2:])))}}}from'./{file(g)}';" for g, ms in sorted(self.needs.items()))
        self.text = f"{HEAD}{head}{once}\n" + "".join(bodies)
        self.lines.insert(0, None)

    def module(self, path):
        """What gives a module's exports, from this pack."""
        n, g = self.number[path], self.group(path)
        if g != self.name and g is not None:
            self.needs.setdefault(g, set()).add(n)
        return f"{n}()"

    def given(self, dep):
        if self.code.ours(dep):
            return self.module(dep)
        if dep not in self.packages:
            self.packages.append(dep)
        return f"$x{self.packages.index(dep)}"

    def wrapped(self, path):
        m = self.code.module(path)
        if re.search(r"\$(?:[mx]\d|once)\b", m.text):
            raise SystemExit(f"{path}: a name as the packer's own, $m1, $x1 or $once")
        head = []
        for dep, what in m.imports:  # (in the order they stand: a module runs what it imports before its own first line)
            self.known(path, dep, [a for a, _ in what] if isinstance(what, list) else [])
            value = self.given(dep)
            if what is None:
                head.append(f"{value};" if self.code.ours(dep) else "")
            elif isinstance(what, str):
                head.append(f"const {what[1:]}={value};")
            else:
                head.append("const{" + ",".join(a if a == b else f"{a}:{b}" for a, b in what) + f"}}={value};")
        gives = []
        for i, (dep, names) in enumerate(m.passed):
            self.known(path, dep, [a for a, _ in names or []])
            head.append(f"const $p{i}={self.given(dep)};")
            gives += [f"...$p{i}"] if names is None else [f"{b}:$p{i}.{a}" for a, b in names]
        gives += [a if a == b else f"{a}:{b}" for a, b in m.exports.items()]
        kept = m.toks
        m.toks = list(kept)
        for a, b, dep in m.lazy:
            if not self.code.ours(dep):
                continue
            g = self.group(dep)
            if g in (self.name, "game"):  # (here already)
                text = f"Promise.resolve().then(()=>{self.module(dep)})"
            else:  # (a pack that does not come is said to be missing, src/later.js packIn)
                text = f"{self.module(LATER)}.packIn(import('./{file(g)}'),'pack-{g}.js').then(m=>m.{self.number[dep]}())"
            for i in range(a, b + 1):
                if m.toks[i][0] != "gap":
                    m.toks[i] = ("mark", text if i == a else "", *m.toks[i][2:])
        for i, w in m.workers:
            m.toks[i] = ("string", f"'./{file(worker(w))}'", *m.toks[i][2:])
        changed, m.toks = m.toks, kept
        body = m.body()  # (checked as it was written; then with its imports changed, whose tokens are ours)
        if changed != kept:
            body = squeezed(changed)
        n = body.count("\n") + 1
        self.sources.append(path)
        self.lines += [(path, i + 1) for i in range(n)] + [None]
        wait = "async" if m.waits is not None else ""
        return f"export const {self.number[path]}=$once({wait}()=>{{{''.join(head)}{body}\nreturn{{{','.join(gives)}}}}});\n"

    def known(self, path, dep, names):
        if self.code.ours(dep) and (lost := set(names) - set(self.code.exported(dep))):
            raise SystemExit(f"{path} imports {', '.join(sorted(lost))} from {dep}, which exports no such name")

    def map(self):
        """Its source map: each line's start from its module's line."""
        index, out, was = {p: i for i, p in enumerate(self.sources)}, [], (0, 0)
        for line in self.lines:
            if line is None:
                out.append("")
                continue
            now = (index[line[0]], line[1] - 1)
            out.append("A" + vlq(now[0] - was[0]) + vlq(now[1] - was[1]) + "A")
            was = now
        return {"version": 3, "file": file(self.name), "sources": [posixpath.relpath(p, "src") for p in self.sources], "names": [], "mappings": ";".join(out)}


def vlq(n):
    digits, n, out = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", -2 * n + 1 if n < 0 else 2 * n, ""
    while True:
        n, d = n >> 5, n & 31
        out += digits[d | (32 if n else 0)]
        if not n:
            return out


def file(pack):
    return f"pack-{pack}.{BUILD}.js"


def worker(path):
    return posixpath.basename(path).removesuffix(".js")


def packs(code):
    """{pack: Pack} of the page's code."""
    n = number(code.groups)
    out = {g: Pack(code, g, [p for p in code.groups if code.groups[p] == g], n, code.groups.get) for g in dict.fromkeys(code.groups.values())}
    for w, paths in code.worker_of.items():
        out[worker(w)] = p = Pack(code, worker(w), paths, number(paths), lambda _, w=w: worker(w))
        p.text += f"{p.number[w]}();\n"
        p.lines.append(None)
    return out


def start(code, n):
    """What begins the game: the page's own modules run in their order. An error of theirs is the page's, as a module's is."""
    calls = "".join(f"run({n[e]});" for e in code.entries)
    return (f"{HEAD}import{{{','.join(dict.fromkeys(n[e] for e in code.entries))}}}from'./{file('game')}';\n"
            f"const run=async f=>{{try{{await f()}}catch(e){{reportError(e)}}}};{calls}\n")


def page(code, size):
    """index.html with the packs in place of its modules; src/boot.js is told how much code comes in one piece (size: its bytes, gzip)."""
    out, tags = code.page, [f'<script type="module" src="{e}"></script>' for e in code.entries]
    boot = '<script src="src/boot.js"></script>'
    for t in (*tags, boot):
        if out.count(t) != 1:
            raise SystemExit(f"{PAGE}: {t} stands there {out.count(t)} times, wants 1")
    for t in tags[1:]:
        out = out.replace("\n" + t, "").replace(t, "")
    out = out.replace(tags[0], f'<link rel="modulepreload" href="src/{file("game")}">\n<script type="module" src="src/{file("start")}"></script>')
    return out.replace(boot, f'<script src="src/boot.js" data-code="{html.escape(str(round(size / 1000)))}"></script>')


def whole(code):
    """({path: text} of the page, the packs and their maps, {pack: Pack}, the build's hash)."""
    ps = packs(code)
    texts = {f"src/{file(name)}": p.text + f"//# sourceMappingURL={file(name)}.map\n" for name, p in ps.items()}
    texts[f"src/{file('start')}"] = start(code, number(code.groups))
    texts.update({f"src/{file(name)}.map": json.dumps(p.map(), separators=(",", ":")) for name, p in ps.items()})
    texts[PAGE] = page(code, len(gzip.compress(ps["game"].text.encode(), 6)))
    build = hashlib.sha256("\0".join(f"{k}\0{v}" for k, v in sorted(texts.items()) if k != PAGE).encode()).hexdigest()[:10]
    return {k.replace(BUILD, build): v.replace(BUILD, build) for k, v in texts.items()}, ps, build


def build(root=ROOT):
    """{path: bytes} of what the host gets in place of the page that starts the modules."""
    return {k: v.encode() for k, v in whole(Code(root))[0].items()}


def hash_of(files):
    """The hash in the packs' names among these paths."""
    return next(m[2] for p in files if (m := NAME.match(p)))


def facades(code, build_id):
    """{module: bytes}: each packed module as one that hands on what the pack's has, for the tests' own imports on a packed
    page (TRAM_PACKED): import('/src/tram.js') there must be the game's tram.js and no second one."""
    n, out = number(code.groups), {}
    for path, g in code.groups.items():
        up = "../" * (path.count("/") - 1) or "./"
        out[path] = (f"import {{ {n[path]} }} from '{up}{file(g).replace(BUILD, build_id)}';\nconst m = {n[path]}();\n"
                     + "".join(f"export const {x} = m.{x};\n" for x in code.exported(path))).encode()
    return out


@functools.lru_cache(maxsize=2)
def served(root):
    """What a tool's server gives under TRAM_PACKED: the host's files, and the facades."""
    code = Code(root)
    texts, _, build_id = whole(code)
    return {**facades(code, build_id), **{k: v.encode() for k, v in texts.items()}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--where", metavar="PACK:LINE", help="the module and line of a pack's line")
    ap.add_argument("--out", metavar="DIR", help="write the packs there")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    texts, ps, build_id = whole(Code())
    if a.where:
        m = re.fullmatch(r"(?:.*/)?pack-(\w+)\.([0-9a-f]{10})\.js:(\d+)(?::\d+)?", a.where)
        if not m or m[1] not in ps:
            raise SystemExit(f"{a.where}: wants pack-NAME.{build_id}.js:LINE, NAME one of {', '.join(ps)}")
        if m[2] != build_id:
            raise SystemExit(f"{a.where}: this checkout's packs are {build_id}; check out the commit the note names")
        lines = ps[m[1]].lines
        at = lines[int(m[3]) - 1] if 0 < int(m[3]) <= len(lines) else None
        print(f"{at[0]}:{at[1]}" if at else "the packer's own line")
        return 0
    for name, p in ps.items():
        data = p.text.encode()
        print(f"pack-{name}: {len(p.paths)} modules, {len(data) / 1e3:,.0f} kB, {len(gzip.compress(data, 6)) / 1e3:,.0f} kB gzip")
    print(f"build {build_id}")
    if a.out:
        for path, text in texts.items():
            to = os.path.join(a.out, path)
            os.makedirs(os.path.dirname(to), exist_ok=True)
            with open(to, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
