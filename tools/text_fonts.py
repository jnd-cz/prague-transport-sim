# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the game draws text, the fonts it asks for and the fonts a system's browsers give it (#1600).

    python -I tools/text_fonts.py                      # the places and their stacks, read from the sources: a summary
    python -I tools/text_fonts.py --write              # docs/text-fonts.md again, from the sources and docs/text-fonts/*.json
    python -I tools/text_fonts.py --check              # exit 1 when docs/text-fonts.md is not what --write gives
    python -P -E tools/text_fonts.py --measure [--name arch-kde] [--browsers chromium,firefox,webkit]
    python -I tools/text_fonts.py --serve [--bind 0.0.0.0] --name pixel-8-chrome
    python -I tools/heavy.py --expect 6m "#1600 live text" -- python -P -E tools/text_fonts.py --live [--name arch-kde]

The game brings the panel's and the boards' face and the speed signs' figures (src/fonts.js). Every other text is drawn
in what the browser finds for the families a rule or a canvas names, and that differs between systems and between
browsers on one system. `decided` says what each stack may be drawn in: tools/test_game_fonts.py holds the game's pages
to it. Four parts:

- The scan (no browser): every `font` and `font-family` of the pages' styles, src/*.css and the styles the scripts
  write, every font a script sets on a canvas, and the family lists they are built from. One row a place: the file and
  line, what is styled, the families in their order, the weight. `var(--f-label)` is read from its definition, a
  canvas font built from a constant from that constant.
- --measure (Playwright, its own server on a free port, a blank page: light, no game is loaded): for every stack of the
  scan, in each browser: the entry of the stack that won, the font really drawn, and that font's box and widths. The
  font is found by drawing: a text in the stack is compared, pixel for pixel, with the same text in every family the
  system lists (Chromium's local fonts, fc-list) and in a list of the systems' usual ones. In Chromium the browser's
  own answer (the DevTools protocol's platform fonts) is stored beside it; tools/test_text_fonts_page.py holds the
  two to each other. Stored as docs/text-fonts/NAME.json, one file a system; then the document is written again.
- --serve: the same measurement as a page for a browser Playwright does not drive: a phone on the same network opens
  the address printed (--bind 0.0.0.0), a browser on this machine http://127.0.0.1:PORT/. Its answer is checked and
  stored under NAME like a measured browser's. The page reads nothing but the stacks and sends nothing but its answer.
- --live (the game's pages opened: an exclusive turn of the heavy queue): the font every text of a line's ride, the
  city's menu and the other pages computes to, and every font set on a canvas while they open, against the scan: what
  the scan does not name is text in the browser's own font (a button, a field without `font: inherit`).
"""
import argparse
import datetime
import functools
import http.server
import json
import os
import platform
import re
import subprocess
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from serve import Server  # noqa: E402  (the queue of 128 every tool's page server has, #1590)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs", "text-fonts.md")
STORE = os.path.join(ROOT, "docs", "text-fonts")
PAGES = ("index.html", "reviews.html", "overview.html", "asset-viewer.html", "pano.html")
GENERIC = ("serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-serif", "ui-sans-serif",
           "ui-monospace", "ui-rounded", "math", "emoji", "fangsong")
BARE = (*GENERIC, "-apple-system", "blinkmacsystemfont")  # (written without quotes: quoted they are a family's name)
STRETCH = ("ultra-condensed", "extra-condensed", "condensed", "semi-condensed", "semi-expanded", "expanded", "extra-expanded", "ultra-expanded")
STYLE_WORDS = ("normal", "small-caps")
SIZE = re.compile(r"(?:\d*\.?\d+(?:px|em|rem|pt|%|vh|vw|vmin|vmax)\b|(?:clamp|calc|min|max|var)\(|\$\{)")
# What a file's text is, for the files that draw on a canvas or style a page: (kind, what). A script that sets a
# canvas's font and has no line here fails tools/test_text_fonts.py: say what its text is.
WHERE = {
    "index.html": ("page", "the game's page: the menus, the top bar, the chips, the messages"),
    "reviews.html": ("tool page", "the review cards' page"),
    "overview.html": ("tool page", "the work overview"),
    "asset-viewer.html": ("tool page", "the asset viewer"),
    "pano.html": ("tool page", "the panorama page"),
    "src/panel.css": ("panel", "the driver's panel: plates, lamps, meters, the touch desk, the controls' help"),
    "src/panel.js": ("panel", "the pedal bar's step numbers, the labels' fitting"),
    "src/assetViewer.js": ("tool page", "the asset viewer's picture caption"),
    "src/cars.js": ("world", "the cars' number plates"),
    "src/chips.js": ("page", "the chips' widths, measured as the page draws them"),
    "src/fonts.js": ("world", "the list of the boards and number plates, for the scripts that draw them"),
    "src/greasingCarModel.js": ("world", "the greasing car's sign"),
    "src/greasingWrap.js": ("world", "the greasing tram's painted lettering"),
    "src/historicTrams.js": ("world", "the historic trams' numbers, plates and line boxes"),
    "src/hud.js": ("page", "the route strip's figures"),
    "src/models.js": ("world", "the vehicles' line numbers, destination boards and plates, the stop signs' names, the speed signs"),
    "src/networkReview.js": ("tool page", "the network review's map labels"),
    "src/perfStrip.js": ("page", "the frame-time strip"),
    "src/review.js": ("tool page", "review mode's panel"),
    "src/reviewView.js": ("tool page", "review mode's labels in the scene"),
    "src/rigged.js": ("world", "rigged vehicles' line, destination, side, run and fleet numbers"),
    "src/shelters.js": ("world", "the shelters' name plates"),
    "src/speedSigns.js": ("world", "the speed signs' figures and letters"),
    "src/stopModels.js": ("world", "the stop signs' glyph sheet: names, lines, codes"),
    "src/t3photo.js": ("world", "the photographed T3's destination blind"),
    "src/t3simple.js": ("world", "the simple T3's fleet numbers"),
}
KINDS = {"page": "The game's page", "panel": "The driver's panel", "world": "Textures in the world", "tool page": "The other pages and review mode"}
# families a system may have that it cannot list to a page (a phone): tried by name beside the listed ones
USUAL = ("Arial", "Arial Narrow", "Helvetica", "Helvetica Neue", "Segoe UI", "Segoe UI Variable", "Tahoma", "Verdana", "Georgia",
         "Times New Roman", "Courier New", "Consolas", "Cascadia Mono", "Cascadia Code", "Bahnschrift", "Calibri", "Segoe Script",
         "Roboto", "Roboto Condensed", "Roboto Mono", "Roboto Flex", "Noto Sans", "Noto Serif", "Noto Sans Mono", "Droid Sans",
         "Droid Sans Mono", "Google Sans", "SamsungOne", "Samsung Sans", "One UI Sans", "MiSans", "HarmonyOS Sans", "OPPO Sans",
         "San Francisco", "SF Pro", "SF Pro Text", "SF Pro Display", "SF Mono", ".SF NS", ".AppleSystemUIFont", "Menlo", "Monaco",
         "Courier", "Times", "Lucida Grande", "Geneva", "Avenir", "Avenir Next", "Snell Roundhand", "Brush Script MT",
         "Liberation Sans", "Liberation Sans Narrow", "Liberation Serif", "Liberation Mono", "DejaVu Sans", "DejaVu Sans Mono",
         "DejaVu Serif", "Nimbus Sans", "Nimbus Sans Narrow", "Cantarell", "Adwaita Sans", "Adwaita Mono", "Ubuntu", "Ubuntu Mono",
         "Open Sans", "Inter", "Fira Sans", "Hack", "Barlow Condensed", "D-DIN Condensed", "DIN Condensed", "Bahnschrift Condensed",
         "Bahnschrift SemiCondensed")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


# ------------------------------------------------------------------------------------------------- reading the sources
def blank(text, pattern):
    """`text` with what `pattern` matches turned to spaces, its line breaks kept: positions and lines stay."""
    return re.sub(pattern, lambda m: re.sub(r"[^\n]", " ", m.group()), text, flags=re.S)


def split_top(text, sep):
    """`text` cut at `sep` (a character; None: white space) outside quotes, brackets and `${}`."""
    out, cur, depth, quote = [], "", 0, ""
    for c in text:
        if quote:
            cur += c
            quote = "" if c == quote else quote
        elif c in "'\"" and not depth:
            quote, cur = c, cur + c
        elif c in "({":
            depth, cur = depth + 1, cur + c
        elif c in ")}":
            depth, cur = max(0, depth - 1), cur + c
        elif not depth and (c.isspace() if sep is None else c == sep):
            out.append(cur)
            cur = ""
        else:
            cur += c
    out.append(cur)
    return [p.strip() for p in out if p.strip()]


def literal(text, i):
    """The JavaScript string that opens at text[i]: (its content, the index past it), or None. A template's `${}` may
    hold braces and templates of its own."""
    q, j, depth = text[i], i + 1, 0
    while j < len(text):
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if q == "`":
            if text.startswith("${", j):
                depth, j = depth + 1, j + 2
                continue
            if depth and c == "{":
                depth += 1
            elif depth and c == "}":
                depth -= 1
            elif not depth and c == "`":
                return text[i + 1:j], j + 1
        elif c == q:
            return text[i + 1:j], j + 1
        elif c == "\n":
            return None
        j += 1
    return None


def resolve(text, name, depth=0):
    """What a script's constant or default parameter `name` is set to, where that is a string: its content."""
    for m in re.finditer(rf"(?<![\w.$]){re.escape(name)}\s*=\s*(?=(['\"`])|([A-Za-z_$][\w$]*)\b)", text):
        if m.group(1):
            got = literal(text, m.end())
            if got:
                return got[0]
        elif depth < 3 and m.group(2) != name:
            got = resolve(text, m.group(2), depth + 1)
            if got is not None:
                return got
    return None


def families(text, source="", notes=None):
    """The families of a list as written, in order: [[names], ...], one list for each way a computed part can come out."""
    notes = [] if notes is None else notes
    names, items = [], split_top(re.sub(r"\s*!important\s*$", "", text.strip()), ",")
    for item in items:
        m = re.fullmatch(r"\$\{\s*([A-Za-z_$][\w$]*)\s*\}", item)
        if m and (inner := resolve(source, m.group(1))) is not None:
            names += families(inner, source, notes)[0]
        elif item.startswith("${") and item.endswith("}") and len(items) == 1:
            # the whole list is computed: each string in it is one way
            ways = [w for w in re.findall(r"(['\"])((?:(?!\1).)+)\1", item) if re.match(r"[A-Za-z\"-]", w[1])]
            if ways:
                return [families(w[1], source, notes)[0] for w in ways]
            notes.append(f"computed: {item}")
        elif "${" in item:
            rest = re.sub(r"\$\{(?:[^{}]|\{[^{}]*\}|\$\{[^{}]*\})*\}", "", item).strip()
            notes.append("first a font the data names, where it names one")
            if rest:
                names.append(rest.strip("'\""))
        else:
            names.append(re.sub(r"\s+", " ", item.strip("'\"")))
    return [names]


def shorthand(value, source=""):
    """A `font` value, CSS's or a canvas's: {weight, style, size, ways: [[families]], notes}, or None where it is none
    (`inherit`, a system font's keyword, no size, a border's `1px solid #888`)."""
    toks, notes, weight, style, stretch, i = split_top(value, None), [], "400", "normal", "normal", 0
    while i < len(toks):
        t = toks[i].lower()
        if t in ("italic", "oblique"):
            style = "italic"
        elif t in STRETCH:
            stretch = t
        elif t in ("bold", "bolder"):
            weight = "700"
        elif re.fullmatch(r"[1-9]00", t):
            weight = t
        elif re.fullmatch(r"\$\{\s*[A-Za-z_$][\w$]*\s*\}", toks[i]) and i + 1 < len(toks) and SIZE.match(toks[i + 1]):
            got = resolve(source, toks[i][2:-1].strip())
            weight = {"bold": "700", "normal": "400"}.get(got, got) if got and re.fullmatch(r"bold|normal|[1-9]00", got) else weight
            notes.append(f"the weight computed ({toks[i]}{', ' + got + ' unless said' if got else ''})")
        elif t not in STYLE_WORDS:
            break
        i += 1
    if i >= len(toks) or not SIZE.match(toks[i]):
        return None
    size, i = toks[i], i + 1
    if i < len(toks) and toks[i].startswith("/"):  # (a line height written apart: 12px / 1.2)
        i += 2 if toks[i] == "/" else 1
    rest = value[value.index(toks[i]):] if i < len(toks) else ""
    if not rest:
        return None
    ways = [w for w in families(rest, source, notes) if w]
    # (a family is a name: no colour, no unit, no border's style)
    if not ways or any(not re.fullmatch(r"[A-Za-z_.-][\w .-]*", n) or re.match(r"(?:solid|dashed|dotted|double|none)\b|(?:px|em|rem)$", n) for w in ways for n in w):
        return None
    return {"weight": weight, "style": style, "stretch": stretch, "size": size.split("/")[0], "ways": ways, "notes": notes}


def key_of(names):
    return ", ".join(n.lower() for n in names)


def selector_at(text, pos):
    """The selector of the rule a declaration at `pos` stands in ('' outside any)."""
    depth, j = 0, pos - 1
    while j >= 0:
        if text[j] == "}":
            depth += 1
        elif text[j] == "{":
            if not depth:
                break
            depth -= 1
        j -= 1
    if j < 0:
        return ""
    k = j - 1
    while k >= 0 and text[k] not in "{};`":
        k -= 1
    return re.sub(r"\s+", " ", text[k + 1:j]).strip()


DECL = r"(?<![\w$-])(font-family|font|--[\w-]+)\s*:\s*"


def css_rows(text, custom, script=False):
    """The rows of a style sheet's text (or, `script`, of a script that writes styles): ([(pos, row)], the count of
    `font: inherit`). `custom`: the custom properties that hold a family list, filled as they are met."""
    out, inherits = [], 0
    clean = text if script else blank(text, r"/\*.*?\*/")
    for m in re.finditer(DECL + (r"(?:(['\"])(.*?)\2|([^;{}`\n]+))" if script else r"([^;{}]+)"), clean):
        prop = m.group(1)
        value = (m.group(3) if m.group(2) else m.group(4)) if script else m.group(2)
        value = re.sub(r"\s*!important$", "", re.sub(r"\s+", " ", value or "").strip())
        if script and not m.group(2):  # (the end of the string the style stands in)
            value = value.rstrip("'\"")
        if not value:
            continue
        if prop.startswith("--"):
            if re.search(r"(?:^|,)\s*(?:%s)\s*$" % "|".join(GENERIC), value) and not SIZE.match(value):
                custom[prop] = value
                out.append((m.start(), {"what": prop, "declared": value, "weight": "", "style": "", "ways": families(value), "notes": ["a family list the rules take by var()"]}))
            continue
        if value.lower() in ("inherit", "initial", "unset"):
            inherits += 1
            continue
        full = re.sub(r"var\((--[\w-]+)\)", lambda v: custom.get(v.group(1), v.group(0)), value)
        got = shorthand(full, text) if prop == "font" else {"weight": "", "style": "", "stretch": "normal", "ways": families(full, text), "notes": []}
        if not got or not any(got["ways"]) or any(not re.fullmatch(r"[A-Za-z_.-][\w .-]*", n) for w in got["ways"] for n in w):
            continue
        # what the same rule sets apart: a width after the shorthand (which resets it), a weight beside a family
        rule = clean[m.end():rule_end(clean, m.end())] if prop == "font" else clean[rule_start(clean, m.start()):rule_end(clean, m.end())]
        if wide := re.search(r"(?<![\w-])font-stretch\s*:\s*([a-z-]+)", rule):
            got["stretch"] = wide.group(1) if wide.group(1) in STRETCH else "normal"
        if prop == "font-family" and (heavy := re.search(r"(?<![\w-])font-weight\s*:\s*(bold|[1-9]00)", rule)):
            got["weight"] = "700" if heavy.group(1) == "bold" else heavy.group(1)
        what = selector_at(clean, m.start())
        if script and (not what or re.search(r"[=()+]|=>", what)):
            what = ""  # (an object of styles or a style's text, not a rule: the function it stands in is named instead)
        out.append((m.start(), {"what": what, "declared": f"{prop}: {value}", **{k: got[k] for k in ("weight", "style", "stretch", "ways", "notes")}}))
    return out, inherits


def rule_start(text, pos):
    """Where the declarations a position stands among begin: past the nearest `{` or `}` before it."""
    return max(text.rfind("{", 0, pos), text.rfind("}", 0, pos)) + 1


def rule_end(text, pos):
    """Where they end: the nearest `}` or `{` after it (a string's end in a script's style of one line)."""
    ends = [i for i in (text.find("}", pos), text.find("{", pos), text.find("`", pos)) if i >= 0]
    return min(ends) if ends else len(text)


FUNCTION = re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s*\*?\s*(\w+)|^\s*(?:export\s+)?(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>"
                      r"|^\s{2,4}(?:static\s+|async\s+)?(\w+)\s*\([^)]*\)\s*\{")
FONT_START = re.compile(r"(['\"`])(?=(?:(?:italic|oblique|normal|bold|[1-9]00|\$\{\s*\w+\s*\})\s+)*(?:\d*\.?\d+px|\$\{(?:[^{}`]|\{[^{}]*\})*\}px)\s+[A-Za-z\"'$-])")
NAME = r"(?:\"[A-Za-z][\w .-]*\"|'[A-Za-z][\w .-]*'|[A-Za-z-][\w .-]*)"
LIST = re.compile(rf"(['\"`])({NAME}(?:\s*,\s*{NAME})*\s*,\s*(?:sans-serif|serif|monospace))\1")


def function_at(lines, n):
    """The function line `n` stands in, by the braces above it ('' at the top of a file)."""
    open_ = 0
    for j in range(n, -1, -1):
        if j < n:
            open_ += lines[j].count("{") - lines[j].count("}")
        if open_ > 0 or j == n:
            m = FUNCTION.match(lines[j])
            name = m and (m.group(1) or m.group(2) or m.group(3))
            if name and name not in ("if", "for", "while", "switch", "catch") and (open_ > 0 or lines[j].count("{") > lines[j].count("}")):
                return name
            open_ = 0
    return ""


def imported(text, folder):
    """The strings of the constants a script imports from its own folder's modules, as lines `resolve` can read."""
    out = []
    for m in re.finditer(r"import\s*\{([^}]*)\}\s*from\s*'\./(\w+\.js)'", text):
        names = [n.split(" as ") for n in m.group(1).split(",") if re.fullmatch(r"\s*[A-Z][A-Z0-9_]*(?:\s+as\s+\w+)?\s*", n)]
        path = os.path.join(folder, m.group(2))
        if names and os.path.exists(path):
            there = read(path)
            for n in names:
                if (got := resolve(there, n[0].strip())) is not None:
                    out.append(f"const {n[-1].strip()} = `{got}`;")
    return "\n".join(out)


def script_rows(text, known=""):
    """The rows of a script: the styles it writes, the fonts it sets on a canvas and the family lists it keeps:
    ([(line, row)], the count of `font: inherit`, the lines that set a canvas's font). `known`: `imported` constants."""
    lines, starts = text.split("\n"), [0]
    for line in lines:
        starts.append(starts[-1] + len(line) + 1)

    def line_of(pos):
        lo, hi = 0, len(starts) - 1
        while lo < hi - 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if starts[mid] <= pos else (lo, mid)
        return lo

    def where(n):
        name = function_at(lines, n)
        own = re.match(r"\s*(?:export\s+)?(?:const|let)\s+(\w+)\s*=", lines[n])  # (a constant at the file's top)
        return f"{name}()" if name else f"{own.group(1)} =" if own else ""

    found, taken = {}, []
    styles, inherits = css_rows(text, {}, script=True)
    for m in FONT_START.finditer(text):
        got = literal(text, m.start())
        parsed = got and len(got[0]) <= 400 and shorthand(got[0], text + "\n" + known)
        if parsed:
            taken.append((m.start(), got[1]))
            n = line_of(m.start())
            for way in parsed["ways"]:
                found[(n, key_of(way))] = (m.start(), {"what": where(n), "declared": got[0], "canvas": True, "weight": parsed["weight"], "style": parsed["style"], "stretch": parsed["stretch"],
                                                     "ways": [way], "notes": parsed["notes"]})
    for pos, row in styles:  # (a style's `font:` is the page's text, not a canvas's, though its string reads the same)
        n = line_of(pos)
        found[(n, key_of(row["ways"][0]))] = (pos, {**row, "what": row["what"] or where(n), "canvas": False})
    for m in LIST.finditer(text):
        n = line_of(m.start())
        if any(a <= m.start() < b for a, b in taken) or any(k[0] == n for k in found):
            continue
        name = re.search(r"([A-Za-z_$][\w$]*)\s*[:=]\s*$", text[starts[n]:m.start()])
        found[(n, key_of(families(m.group(2))[0]))] = (m.start(), {"what": f"{name.group(1)} =" if name else where(n), "declared": m.group(2), "canvas": True, "weight": "", "style": "",
                                                    "ways": families(m.group(2)), "notes": ["a family list the fonts of this file are built from"]})
    sets = [(n, re.search(r"\.font\s*=\s*(.*)", line).group(1)) for n, line in enumerate(lines) if re.search(r"\.font\s*=(?!=)", line)]
    return [(line_of(pos) + 1, row) for pos, row in sorted(found.values(), key=lambda x: x[0])], inherits, sets


def scan(root=ROOT):
    """Every place the sources ask for a font: {rows, inherits, sets, texts}. A row: file, line, what, declared, weight,
    style, stack (the families), key, kind, canvas, notes."""
    rows, inherits, sets, texts, custom = [], {}, {}, {}, {}

    def add(file, line, row):
        for names in row["ways"]:
            rows.append({"file": file, "line": line, "what": row["what"], "declared": re.sub(r"\s+", " ", row["declared"])[:140], "weight": row["weight"], "style": row["style"],
                         "stretch": row.get("stretch", "normal"), "stack": names, "key": key_of(names), "canvas": bool(row.get("canvas")), "notes": row["notes"]})

    src = os.path.join(root, "src")
    for file in sorted(f"src/{f}" for f in os.listdir(src) if f.endswith(".css")):  # (first: the pages' rules read its custom properties)
        text = read(os.path.join(root, file))
        got, inherits[file] = css_rows(text, custom)
        for pos, row in got:
            add(file, text.count("\n", 0, pos) + 1, row)
    for file in PAGES:
        if not os.path.exists(os.path.join(root, file)):
            continue
        text, n = read(os.path.join(root, file)), 0
        for block in re.finditer(r"<style[^>]*>(.*?)</style>", text, re.S):
            got, k = css_rows(block.group(1), custom)
            n += k
            for pos, row in got:
                add(file, text.count("\n", 0, block.start(1) + pos) + 1, row)
        for attr in re.finditer(r"<(\w+)([^>]*?)\sstyle=\"([^\"]*)\"", text):
            got, k = css_rows("x{" + attr.group(3) + "}", custom)
            n += k
            ident = re.search(r"\sid=\"([^\"]+)\"", attr.group(2))
            for _, row in got:
                add(file, text.count("\n", 0, attr.start()) + 1, {**row, "what": f"<{attr.group(1)}{' id=' + ident.group(1) if ident else ''} style>"})
        inherits[file] = n
        if k := len(re.findall(r"<text\b", text)):
            texts[file] = k
    for name in sorted(os.listdir(src)):
        if not name.endswith(".js"):
            continue
        file, text = f"src/{name}", read(os.path.join(src, name))
        got, k, s = script_rows(text, imported(text, src))
        for line, row in got:
            add(file, line, row)
        if k:
            inherits[file] = k
        if s:
            sets[file] = s
        if k := len(re.findall(r"<text\b", text)):
            texts[file] = k
    for r in rows:
        r["kind"] = WHERE.get(r["file"], ("page", ""))[0]
    return {"rows": rows, "inherits": inherits, "sets": sets, "texts": texts, "loads": loads(root)}


def loads(root=ROOT):
    """The faces the game brings itself: src/fonts.js's FACES, a script's `new FontFace` or a style's `@font-face`:
    [(family, file, line)], each family of a file once."""
    out, src = [], os.path.join(root, "src")
    for file in [f for f in PAGES if os.path.exists(os.path.join(root, f))] + sorted(f"src/{f}" for f in os.listdir(src) if f.endswith((".js", ".css"))):
        text = read(os.path.join(root, file))
        for m in re.finditer(r"new FontFace\(\s*(['\"`])([^'\"`]+)\1|@font-face\s*\{[^}]*?font-family:\s*[\"']?([^;\"'}]+)", text):
            out.append((m.group(2) or m.group(3).strip(), file, text.count("\n", 0, m.start()) + 1))
        if os.path.basename(file) == "fonts.js":
            out += [(m.group(1), file, text.count("\n", 0, m.start()) + 1) for m in re.finditer(r"family: '([^']+)', weight:", text)]
    return [x for i, x in enumerate(out) if x[:2] not in [y[:2] for y in out[:i]]]


def decided(names):
    """The entries of a stack its text may be drawn in, by docs/decisions/2026-12-28-text-fonts.md: the panel's labels and
    the boards in the game's own face alone, the speed signs in Bahnschrift or ours, a page's text in the system's font, a
    fixed width in any of its stack, and the rest in a family it names, never in the `serif` or `sans-serif` at its end."""
    low = [n.lower() for n in names]
    if "barlow condensed" in low:
        return ["barlow condensed"]
    if "d-din condensed" in low:
        return ["bahnschrift condensed", "d-din condensed"]
    return low if low[-1] == "monospace" else [n for n in low if n not in ("serif", "sans-serif")]


def unexplained(found, root=ROOT):
    """The canvas fonts set from a name whose string the scan did not find: [(file, line, what is set)]."""
    out = []
    for file, sets in found["sets"].items():
        lines = read(os.path.join(root, file)).split("\n")
        mine = [r for r in found["rows"] if r["file"] == file]
        for n, rhs in sets:
            if any(r["line"] == n + 1 for r in mine):
                continue
            name, fn = re.match(r"([A-Za-z_$][\w$]*)", rhs.strip()), function_at(lines, n)
            # the name is set from a string the scan has (a constant, a function that builds it), or is a parameter
            # of a function whose calls hold the strings
            said = name and any(re.search(rf"(?<![\w$.]){re.escape(name.group(1))}\b", lines[r["line"] - 1]) for r in mine)
            passed = fn and any(re.search(rf"(?<![\w$.]){re.escape(fn)}\(", lines[r["line"] - 1]) for r in mine)
            if not (said or passed):
                out.append((file, n + 1, rhs.strip()[:80]))
    return out


def stacks_of(found):
    """The scan's stacks, each once, in the order first met: {key: {names, faces: [(weight, style, stretch)], rows,
    kinds}}. A stack of a page's rule is asked in 400, 600 and 700 too: a rule further in sets the weight alone
    (`#msgs div`, `#nextstop .name`), for whatever family it inherits."""
    out = {}
    for r in found["rows"]:
        s = out.setdefault(r["key"], {"names": r["stack"], "faces": [], "rows": 0, "kinds": []})
        s["rows"] += 1
        faces = [(r["weight"] or "400", r["style"] or "normal", r.get("stretch") or "normal")]
        if not r["canvas"] and not r["what"].startswith("--"):
            faces += [(w, "normal", "normal") for w in ("400", "600", "700")]
        s["faces"] += [f for f in dict.fromkeys(faces) if f not in s["faces"]]
        if r["kind"] not in s["kinds"]:
            s["kinds"].append(r["kind"])
    return out


def face_name(weight, style, stretch):
    return " ".join([weight] + [x for x in (style, stretch) if x != "normal"])


def token(name):
    """A family as a font string takes it: a keyword bare, a name quoted."""
    return name.lower() if name.lower() in BARE else json.dumps(name, ensure_ascii=False)


def probes(found):
    """What a browser is asked: [{key, stack, tokens, weight, style, stretch}], each stack in each weight, style and
    width it is used in."""
    return [{"key": f"{face_name(w, st, wide)} | {key}", "stack": key, "tokens": [token(n) for n in s["names"]], "weight": w, "style": st, "stretch": wide}
            for key, s in stacks_of(found).items() for w, st, wide in sorted(s["faces"])]


# ------------------------------------------------------------------------------------------------- measuring in a page
# Runs in any browser, with nothing but a canvas. `names`: the families tried by name beside what the browser lists.
PROBE = r"""async ({ stacks, names, faces = [] }) => {
  const cv = document.createElement('canvas'); cv.width = 620; cv.height = 150;
  const g = cv.getContext('2d', { willReadFrequently: true });
  const TEXT = 'Zastávka na znamení 0123456789 Příliš žluťoučký kůň úpěl ďábelské ódy', INK = 'Rag 0689 ěšřů';
  const GENERIC = /^(serif|sans-serif|monospace|cursive|fantasy)$/, KEYWORD = /^(system-ui|ui-serif|ui-sans-serif|ui-monospace|ui-rounded|math|emoji|fangsong)$/;
  const set = (font) => { g.font = '10px serif'; g.font = font; return g.font !== '10px serif'; };
  const sig = (font) => { if (!set(font)) return null; const m = g.measureText(TEXT);
    return [m.width, m.fontBoundingBoxAscent ?? 0, m.fontBoundingBoxDescent ?? 0].map((x) => Math.round(x * 50)).join(' '); };
  const ink = (font) => { set(font); g.clearRect(0, 0, cv.width, cv.height); g.fillStyle = '#000'; g.textBaseline = 'alphabetic'; g.fillText(INK, 4, 110);
    const d = g.getImageData(0, 0, cv.width, cv.height).data; let h = 2166136261;
    for (let i = 3; i < d.length; i += 4) { h ^= d[i]; h = Math.imul(h, 16777619); }
    return h >>> 0; };
  let local = null;
  try { if (window.queryLocalFonts) { const fonts = await window.queryLocalFonts(); local = [...new Set(fonts.map((f) => f.family))]; faces = [...new Set([...faces, ...fonts.map((f) => f.fullName)])]; } }
  catch { /* not allowed: the names given */ }
  const all = [...new Set([...(local || []), ...names])], q = (n) => JSON.stringify(n), cache = new Map();
  // every family that is there in this weight and style, by how the text measures in it
  const there = (pre) => {
    if (cache.has(pre)) return cache.get(pre);
    const c = { mono: sig(pre + 'monospace'), serif: sig(pre + 'serif'), none: sig(pre + '"No Such Family 1600"'), by: new Map() };
    for (const n of all) {
      const s = sig(pre + q(n) + ', monospace');
      if (s === null || (s === c.mono && sig(pre + q(n) + ', serif') === c.serif)) continue;
      if (!c.by.has(s)) c.by.set(s, []);
      c.by.get(s).push(n);
    }
    cache.set(pre, c);
    return c;
  };
  const out = {};
  for (const { key, tokens, weight, style, stretch = 'normal' } of stacks) {
    // (a width asked for takes a family's own narrow face where it has one: the families are compared at their own
    // width first, so "Noto Sans SemiCondensed" is named, and with the width asked only if none of them is it)
    const wide = stretch === 'normal' ? '' : stretch + ' ', pre = `${style} ${weight} ${wide}100px `, c = there(`${style} ${weight} 100px `);
    const whole = pre + tokens.join(', '), target = sig(whole);
    if (target === null) { out[key] = { error: 'not a font this canvas takes' }; continue; }
    let winner = null;
    const mono = wide ? sig(pre + 'monospace') : c.mono, serif = wide ? sig(pre + 'serif') : c.serif, none = wide ? sig(pre + '"No Such Family 1600"') : c.none;
    for (const t of tokens) {
      if (GENERIC.test(t)) { winner = t; break; }
      // (a keyword this browser does not know is a family nobody has: the next entry's turn)
      if (KEYWORD.test(t) ? sig(pre + t) !== none : (sig(pre + t + ', monospace') !== mono || sig(pre + t + ', serif') !== serif)) { winner = t; break; }
    }
    const pixels = ink(whole);
    let same = (c.by.get(target) || []).filter((n) => ink(`${style} ${weight} 100px ` + q(n) + ', monospace') === pixels);
    let face = null;
    if (!same.length && wide) {
      same = (there(pre).by.get(target) || []).filter((n) => ink(pre + q(n) + ', monospace') === pixels);
      // the family's face of that width by its own name ("Noto Sans SemiCondensed SemiBold"), drawn at its own width
      const own = `${style} ${weight} 100px `;
      face = faces.filter((f) => same.some((n) => f.startsWith(n + ' '))).find((f) => sig(own + q(f) + ', monospace') === target && ink(own + q(f) + ', monospace') === pixels) ?? null;
    }
    // (its sizes at 1000 px: a browser may give the box in whole pixels)
    set(`${style} ${weight} ${wide}1000px ` + tokens.join(', '));
    const m = g.measureText(TEXT), r = (x) => Math.round(x) / 1000;
    out[key] = { winner, same, face, box: r((m.fontBoundingBoxAscent ?? 0) + (m.fontBoundingBoxDescent ?? 0)), ascent: r(m.fontBoundingBoxAscent ?? 0),
      digit: r(g.measureText('0123456789').width / 10), text: r(m.width / TEXT.length) };
  }
  return { ua: navigator.userAgent, listed: local ? local.length : null, tried: all.length, stacks: out };
}"""
NODES = """(stacks) => { for (const [i, s] of stacks.entries()) { const d = document.createElement('div'); d.id = 'probe' + i;
  d.style.font = `${s.style} ${s.weight} ${s.stretch && s.stretch !== 'normal' ? s.stretch + ' ' : ''}20px ${s.tokens.join(', ')}`; d.textContent = 'Zastávka 0689 ěšřů'; document.body.append(d); } }"""
LISTED = "async () => { try { return [...new Set((await window.queryLocalFonts()).map((f) => f.family))]; } catch { return []; } }"
BLANK = "<!doctype html><meta charset=\"utf-8\"><title>text fonts</title><body>"


def system_families():
    """The families fontconfig lists, where the system has it ([] elsewhere: Chromium lists them to the page there)."""
    try:
        out = subprocess.run(["fc-list", "--format", "%{family[0]}\n"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return sorted({line.strip() for line in out.splitlines() if line.strip()})


def system_faces():
    """Every name fontconfig knows a face by ("Noto Sans SemiCondensed SemiBold" beside "Noto Sans")."""
    try:
        out = subprocess.run(["fc-list", ":", "family", "fullname"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return sorted({n.strip() for line in out.splitlines() for part in line.split(":") for n in part.replace("fullname=", "").split(",") if n.strip()})


def system_name():
    """This system in a few words."""
    name, version = platform.system(), platform.release()
    if name == "Linux":
        try:
            rel = dict(line.rstrip().split("=", 1) for line in read("/etc/os-release").splitlines() if "=" in line)
            name, version = rel.get("NAME", "Linux").strip('"'), rel.get("VERSION_ID", "").strip('"')
        except OSError:
            pass
        desk = os.environ.get("XDG_CURRENT_DESKTOP", "")
        version = ", ".join(x for x in (version, desk) if x)
    elif name == "Windows":
        version = platform.version()
    elif name == "Darwin":
        name, version = "macOS", platform.mac_ver()[0]
    return f"{name} {version}".strip()


def best(same, listed):
    """One name for the font drawn: a family the system lists before a usual name that only leads to it, the shortest."""
    if not same:
        return None
    return min([n for n in same if n in listed] or same, key=lambda n: (len(n), n))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class ProbePage(Quiet):
    """The measurement's own page: a blank one for Playwright, and for another device a page that measures and sends."""
    stacks, names, took = [], [], None

    def do_GET(self):
        path = self.path.split("?")[0]
        if path not in ("/", "/blank"):
            self.send_error(404)
            return
        body = BLANK
        if path == "/":
            body += ("<pre id=\"out\">measuring…</pre><script>\nconst PROBE = " + PROBE + ";\nconst ASK = " + json.dumps({"stacks": self.stacks, "names": self.names}, ensure_ascii=False).replace("</", "<\\/")
                     + ";\nconst out = document.getElementById('out');\n"
                     "PROBE(ASK).then((r) => fetch('/result', { method: 'POST', body: JSON.stringify(r) }).then((x) => x.text()).then((said) => {\n"
                     "  out.textContent = said + '\\n\\n' + Object.entries(r.stacks).map(([k, v]) => k + '\\n    ' + (v.winner || 'the default') + ': ' + (v.same || []).join(' = ')).join('\\n'); }))\n"
                     "  .catch((e) => { out.textContent = 'failed: ' + e; });\n</script>")
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if self.path != "/result" or not 0 < n <= 600_000:
            self.send_error(400)
            return
        try:
            answer = checked(json.loads(self.rfile.read(n).decode("utf-8")), {p["key"] for p in self.stacks})
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            self.send_error(400, "not a measurement: " + re.sub(r"[^\w .:,'-]", "", str(e))[:100])
            return
        data = (self.took(answer) if self.took else "received").encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def checked(answer, keys):
    """A page's answer with nothing in it but what a measurement holds (it comes from another device)."""
    def num(x):
        return round(float(x), 3) if isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 1e4 else 0

    def word(x, n=80):
        return re.sub(r"[^\w .,;:()/+\-'\"]", "", str(x))[:n]

    out = {"ua": word(answer["ua"], 300), "listed": answer.get("listed") if isinstance(answer.get("listed"), int) else None,
           "tried": int(answer.get("tried") or 0), "stacks": {}}
    for key, v in answer["stacks"].items():
        if key not in keys:
            raise KeyError(f"a stack that was not asked: {key[:60]}")
        out["stacks"][key] = {"error": word(v["error"])} if "error" in v else {
            "winner": word(v["winner"]) if v.get("winner") else None, "same": [word(n) for n in list(v.get("same") or [])[:12]], **({"face": word(v["face"])} if v.get("face") else {}),
            **{k: num(v.get(k)) for k in ("box", "ascent", "digit", "text")}}
    return out


def browser_of(ua):
    for pattern, name in ((r"Firefox/([\d.]+)", "Firefox"), (r"FxiOS/([\d.]+)", "Firefox on iOS"), (r"EdgA?/([\d.]+)", "Edge"), (r"CriOS/([\d.]+)", "Chrome on iOS"),
                          (r"SamsungBrowser/([\d.]+)", "Samsung Internet"), (r"(?:HeadlessChrome|Chrome)/([\d.]+)", "Chromium"), (r"Version/([\d.]+).*Safari", "Safari"),
                          (r"AppleWebKit/([\d.]+)", "WebKit")):
        if m := re.search(pattern, ua):
            return name, m.group(1)
    return "a browser", ""


def tidy(result, listed):
    """A page's answer as it is stored: per stack the entry that won, the font drawn, its sizes."""
    out = {}
    for key, v in result["stacks"].items():
        if "error" in v:
            out[key] = v
            continue
        font = best(v.get("same") or [], listed)
        out[key] = {"winner": v["winner"], "font": font, "same": sorted(set(v.get("same") or []) - {font}), **{k: v[k] for k in ("box", "ascent", "digit", "text")}}
        if v.get("face"):
            out[key]["face"] = v["face"]
    return out


def measure(found, browsers):
    """This system's browsers asked for every stack: the stored record."""
    from playwright.sync_api import sync_playwright
    import gpu
    in_english = getattr(gpu, "in_english", lambda browser: browser)  # (#1597 brings it; the context below names its language too)
    ask, fams = probes(found), system_families()
    names = sorted(set(fams) | set(USUAL))
    record = {"system": system_name(), "measured": datetime.date.today().isoformat(), "listed": len(fams), "browsers": {}}
    ProbePage.stacks, ProbePage.names = ask, names
    server = Server(("127.0.0.1", 0), ProbePage)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            for which in browsers:
                try:
                    browser = in_english(getattr(p, which).launch(headless=True))
                except Exception as e:  # (not installed, or the system lacks what it needs)
                    lines = [x.strip(" ║") for x in str(e).splitlines() if x.strip(" ║╔╗╚╝═")]
                    why = " ".join(lines[:1] + [x for x in lines[1:] if re.match(r"lib|sudo apt|Host system", x)])[:300]
                    record["browsers"][which] = {"error": why}
                    print(f"{which}: not started: {why}", flush=True)
                    continue
                ctx = browser.new_context(locale="en-US")
                if which == "chromium":
                    try:
                        ctx.grant_permissions(["local-fonts"])  # (the page may list the system's families)
                    except Exception:
                        pass
                page = ctx.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}/blank")
                r = page.evaluate(PROBE, {"stacks": ask, "names": names, "faces": system_faces()})
                listed = set(fams) | set(page.evaluate(LISTED) if which == "chromium" else [])
                entry = {"version": browser.version, "listed": r["listed"], "tried": r["tried"], "stacks": tidy(r, listed)}
                if which == "chromium":  # the browser's own answer beside the drawn one
                    cdp = ctx.new_cdp_session(page)
                    cdp.send("DOM.enable")
                    cdp.send("CSS.enable")
                    page.evaluate(NODES, ask)
                    root = cdp.send("DOM.getDocument")["root"]["nodeId"]
                    for i, s in enumerate(ask):
                        node = cdp.send("DOM.querySelector", {"nodeId": root, "selector": f"#probe{i}"})["nodeId"]
                        fonts = sorted(cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"], key=lambda f: -f["glyphCount"])
                        if fonts and "error" not in entry["stacks"].get(s["key"], {"error": 1}):
                            entry["stacks"][s["key"]]["browser"] = [f"{f['familyName']} ({f.get('postScriptName') or '?'})" for f in fonts]
                record["browsers"][which] = entry
                print(f"{which} {browser.version}: {len(entry['stacks'])} stacks, {r['tried']} families tried", flush=True)
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
    return record


def serve(found, bind, port, name):
    """The page for another device, until one answer has come (Ctrl-C: none): which browser it was and its entry."""
    done, got = threading.Event(), {}

    def took(answer):
        which, version = browser_of(answer["ua"])
        got.update({"which": which, "entry": {"version": version, "ua": answer["ua"], "listed": answer["listed"], "tried": answer["tried"], "stacks": tidy(answer, set())}})
        done.set()
        return f"stored as {name}: {which} {version}, {len(answer['stacks'])} stacks"

    ProbePage.stacks, ProbePage.names, ProbePage.took = probes(found), sorted(USUAL), staticmethod(took)
    server = Server((bind, port), ProbePage)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"open http://{'THIS-MACHINE' if bind == '0.0.0.0' else bind}:{server.server_port}/ in the browser to measure (Ctrl-C ends)", flush=True)
    try:
        while not done.wait(1):
            pass
    except KeyboardInterrupt:
        return None
    finally:
        server.shutdown()
        server.server_close()
        ProbePage.took = None
    return got


# ------------------------------------------------------------------------------------------------- the game's own pages
HOOK = """(() => { const seen = window.__fontsSet = new Map();
  for (const C of [window.CanvasRenderingContext2D, window.OffscreenCanvasRenderingContext2D]) { if (!C) continue;
    const d = Object.getOwnPropertyDescriptor(C.prototype, 'font');
    Object.defineProperty(C.prototype, 'font', { ...d, set(v) { seen.set(String(v), (seen.get(String(v)) || 0) + 1); d.set.call(this, v); } }); } })();"""
WALK = """(selectors) => {
  const seen = new Map(), done = new Set(), own = new Map();
  const path = (el) => { const parts = []; for (let e = el; e && e.nodeType === 1 && parts.length < 3; e = e.parentElement) {
    parts.unshift(e.id ? '#' + e.id : e.localName + (e.classList?.length ? '.' + [...e.classList].slice(0, 2).join('.') : '')); if (e.id) break; } return parts.join(' > '); };
  const note = (el) => { const cs = getComputedStyle(el), key = [cs.fontFamily, cs.fontWeight, cs.fontStyle].join('|');
    if (!seen.has(key)) seen.set(key, { family: cs.fontFamily, weight: cs.fontWeight, style: cs.fontStyle, texts: 0, shown: 0, samples: [] });
    const e = seen.get(key), shown = el.getClientRects().length > 0;
    e.texts++; e.shown += shown ? 1 : 0;
    if (e.samples.length < 3 && !e.samples.includes(path(el))) e.samples.push(path(el));
    // a font that is not its container's and that no rule of ours gives it: the browser's own for that element
    const up = el.parentElement;
    if (!up || getComputedStyle(up).fontFamily === cs.fontFamily || el.style.fontFamily || el.hasAttribute('font-family')) return;
    for (const sel of selectors) { try { if (el.matches(sel)) return; } catch { /* a function's name, not a selector */ } }
    const k = el.localName + '|' + cs.fontFamily;
    if (!own.has(k)) own.set(k, { tag: el.localName, family: cs.fontFamily, texts: 0, sample: path(el) });
    own.get(k).texts++; };
  const walker = document.createTreeWalker(document.documentElement, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) { const p = n.parentElement;
    if (!p || done.has(p) || !n.nodeValue.trim() || /^(script|style|title|noscript|template|option)$/.test(p.localName)) continue;
    done.add(p); note(p); }
  for (const el of document.querySelectorAll('input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=file]):not([type=hidden]), textarea, select, button')) if (!done.has(el)) { done.add(el); note(el); }
  return { dom: [...seen.values()], own: [...own.values()], canvas: [...(window.__fontsSet || new Map()).entries()] };
}"""
LIVE = (("a line's ride", "/index.html?line=17", "desktop", True), ("a line's ride on a phone", "/index.html?line=17", "phone", True), ("the city's menu", "/index.html?line=city", "desktop", False),
        ("the review cards", "/reviews.html", "desktop", False), ("the overview", "/overview.html", "desktop", False), ("the asset viewer", "/asset-viewer.html", "desktop", False))


def live(found):
    """The game's pages opened in Chromium: the fonts their texts compute to and the fonts set on canvases, each said to
    be in the scan or not."""
    from playwright.sync_api import sync_playwright
    import gpu
    known = {r["key"] for r in found["rows"]}
    selectors = sorted({r["what"] for r in found["rows"] if not r["canvas"] and r["what"] and not r["what"].startswith(("--", "<")) and not r["what"].endswith(("()", "="))})
    out = {"pages": [], "dom": {}, "own": {}, "canvas": {}}
    server = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = gpu.launch(p)[0]
            out["version"] = browser.version
            for what, path, size, start in LIVE:
                phone = size == "phone"
                ctx = browser.new_context(viewport={"width": 844, "height": 390} if phone else {"width": 1600, "height": 900}, is_mobile=phone, has_touch=phone,
                                          device_scale_factor=2 if phone else 1, locale="en-US")
                ctx.add_init_script(HOOK)
                ctx.add_init_script("try { localStorage.setItem('tram-fullscreen', '0'); } catch {}")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                try:
                    page.goto(f"http://127.0.0.1:{server.server_port}{path}", timeout=180000)
                    if path.startswith("/index.html"):
                        page.wait_for_function("() => !document.getElementById('menu').classList.contains('hidden')", timeout=180000)
                    if start:
                        page.click("#btnStart")
                        page.wait_for_function("() => window.game && document.body.classList.contains('shift')", timeout=120000)
                    page.wait_for_timeout(2500)
                    got = page.evaluate(WALK, selectors)
                except Exception as e:
                    out["pages"].append({"what": what, "error": str(e).splitlines()[0][:200]})
                    print(f"{what}: {str(e).splitlines()[0][:200]}", flush=True)
                    ctx.close()
                    continue
                for d in got["dom"]:
                    names = families(d["family"])[0]
                    e = out["dom"].setdefault(key_of(names), {"names": names, "scan": key_of(names) in known, "texts": 0, "shown": 0, "pages": [], "samples": [], "faces": []})
                    e["texts"] += d["texts"]
                    e["shown"] += d["shown"]
                    e["pages"] += [what] if what not in e["pages"] else []
                    e["samples"] += [s for s in d["samples"] if s not in e["samples"]][:max(0, 4 - len(e["samples"]))]
                    e["faces"] += [[d["weight"], d["style"]]] if [d["weight"], d["style"]] not in e["faces"] else []
                for d in got["own"]:
                    names = families(d["family"])[0]
                    e = out["own"].setdefault(f"{d['tag']} | {key_of(names)}", {"tag": d["tag"], "names": names, "texts": 0, "pages": [], "sample": d["sample"]})
                    e["texts"] += d["texts"]
                    e["pages"] += [what] if what not in e["pages"] else []
                for font, n in got["canvas"]:
                    parsed = shorthand(font)
                    names = parsed["ways"][0] if parsed else [font]
                    e = out["canvas"].setdefault(key_of(names), {"names": names, "scan": key_of(names) in known, "set": 0, "pages": [], "as": font})
                    e["set"] += n
                    e["pages"] += [what] if what not in e["pages"] else []
                out["pages"].append({"what": what, "texts": sum(d["texts"] for d in got["dom"]), "canvasFonts": len(got["canvas"]), "errors": errors[:3]})
                print(f"{what}: {sum(d['texts'] for d in got['dom'])} texts in {len(got['dom'])} fonts, {len(got['canvas'])} fonts set on canvases", flush=True)
                ctx.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    return out


# ------------------------------------------------------------------------------------------------- the document
def records(store=STORE):
    out = {}
    if os.path.isdir(store):
        for f in sorted(os.listdir(store)):
            if f.endswith(".json"):
                out[f[:-5]] = json.loads(read(os.path.join(store, f)))
    return out


def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def got_text(v):
    if v is None:
        return "not measured since it was added"
    if "error" in v:
        return v["error"]
    font = v.get("face") or v.get("font") or "a font no name tried draws"
    return f"{font} (by {('`' + v['winner'].strip(chr(34)) + '`') if v.get('winner') else 'the default'})"


def render(found, recs):
    stacks = stacks_of(found)
    ids = {key: f"S{i + 1}" for i, key in enumerate(stacks)}
    rows = found["rows"]
    L = ["# Text and its fonts", "",
         "<!-- Generated by tools/text_fonts.py: python -I tools/text_fonts.py --write. Do not edit. -->", "",
         "[Developer guide](../DEVELOPING.md) · [The decision](decisions/2026-12-28-text-fonts.md) · #1600", "",
         "Each text is drawn in the first family of its rule's or its canvas's list that the game brings or the browser finds.",
         "This page lists every place the sources ask for a font, in each file's order, and what each system measured gives.",
         "`python -I tools/text_fonts.py --write` writes it again from the sources and `docs/text-fonts/*.json`;",
         "`python -P -E tools/text_fonts.py --measure` measures the system it runs on, `--serve` a phone's browser.", "",
         "## The stacks", "",
         f"{len(rows)} places in {len({r['file'] for r in rows})} files ask for {len(stacks)} different lists of families.", "",
         "| | Families, in order | Places | Asked in | Where |", "|---|---|---|---|---|"]
    for key, s in stacks.items():
        faces = ", ".join(sorted({face_name(*f) for f in s["faces"]}))
        L.append(f"| {ids[key]} | {cell(', '.join(s['names']))} | {s['rows']} | {faces} | {', '.join(s['kinds'])} |")
    L += ["", ("The game brings " + ", ".join(f"{family} (`{file}`)" for family, file, line in found["loads"]) + " itself. "
               "The measurements below are of the system alone, on a blank page: where such a face arrives, it draws the stacks that name it."
               if found.get("loads") else "The game brings no face of its own."),
          "", "## What each stack gets", ""]
    if not recs:
        L += ["No system is measured yet.", ""]
    for name, rec in recs.items():
        browsers = rec["browsers"]
        ok = [b for b in browsers if "error" not in browsers[b]]
        L += [f"### {name}: {rec['system']}", "",
              f"Measured {rec['measured']}. " + " ".join(
                  f"{b.capitalize()} {v['version']} ({v['tried']} families tried by name{', ' + str(v['listed']) + ' of them listed by the browser' if v.get('listed') else ''})." if "error" not in v
                  else f"{b.capitalize()} did not start: {v['error']}." for b, v in browsers.items()), "",
              "The font drawn, and the entry of the stack that brought it. Weights of a stack that get the same font share a line;",
              "`condensed` is a rule's `font-stretch`, which takes a family's own narrow face where it has one.", "",
              "| | Families asked for | " + " | ".join(b.capitalize() for b in ok) + " |", "|---|---|" + "---|" * len(ok)]
        for key, s in stacks.items():
            lines = {}
            for face in sorted(s["faces"]):
                answer = tuple(got_text(browsers[b]["stacks"].get(f"{face_name(*face)} | {key}")) for b in ok)
                lines.setdefault(answer, []).append(face_name(*face))
            for answer, faces in lines.items():
                label = ids[key] + (f" ({', '.join(faces)})" if len(lines) > 1 else "")
                L.append(f"| {label} | {cell(', '.join(s['names']))} | " + " | ".join(cell(a) for a in answer) + " |")
        L += ["", "The fonts drawn, as the canvas measures them: the box a line of text takes (ascent and descent), a figure's",
              "width and the mean width of a character of a Czech sentence, in parts of the font size.", "",
              "| Font | Weight | Box | Ascent | A figure | A character | Browsers |", "|---|---|---|---|---|---|---|"]
        faces = {}
        for b in ok:
            for k, v in browsers[b]["stacks"].items():
                if "error" not in v:
                    faces.setdefault((v.get("face") or v.get("font") or "unnamed", k.split(" | ")[0], v["box"], v["ascent"], v["digit"], v["text"]), set()).add(b)
        for (font, w, box, asc, digit, text), bs in sorted(faces.items()):
            L.append(f"| {cell(font)} | {w} | {box:.3f} | {asc:.3f} | {digit:.3f} | {text:.3f} | {', '.join(sorted(bs))} |")
        if live_rec := rec.get("live"):
            L += ["", f"The game's own pages opened in Chromium {live_rec.get('version', '')}: "
                  + "; ".join(f"{p['what']} ({p['texts']} texts, {p['canvasFonts']} canvas fonts)" if "error" not in p else f"{p['what']} did not open ({p['error']})" for p in live_rec["pages"]) + ".", ""]
            strays = [e for e in live_rec["dom"].values() if not e["scan"]]
            L += ["Stacks their texts compute to that the scan does not have: " + "; ".join(f"{cell(', '.join(e['names']))} ({e['texts']} texts, `{e['samples'][0]}`)" for e in strays) + "."
                  if strays else "Every text computes to one of the stacks above.", ""]
            if own := sorted(live_rec.get("own", {}).values(), key=lambda e: (-e["texts"], e["tag"])):
                L += ["Text in the browser's own font for its element: not its container's font, and no rule of ours gives it one.", "",
                      "| Element | Computes to | Texts | For example | On |", "|---|---|---|---|---|"]
                L += [f"| `{e['tag']}` | {cell(', '.join(e['names']))} | {e['texts']} | `{cell(e['sample'])}` | {cell(', '.join(e['pages']))} |" for e in own]
                L.append("")
            elif "own" in live_rec:
                L += ["No text is in the browser's own font for its element: each has its container's font or one a rule of ours gives it.", ""]
            cstrays = [e for e in live_rec["canvas"].values() if not e["scan"]]
            L += [f"Canvas fonts set while the pages opened: {len(live_rec['canvas'])} stacks, {len(cstrays)} of them not in the scan"
                  + (": " + "; ".join(f"`{cell(e['as'])}` ({', '.join(e['pages'])})" for e in cstrays) if cstrays else "") + "."]
        L.append("")
    L += ["## Where text is drawn", ""]
    for kind, title in KINDS.items():
        mine = [r for r in rows if r["kind"] == kind]
        if not mine:
            continue
        L += [f"### {title}", ""]
        for file in dict.fromkeys(r["file"] for r in mine):
            what, extra = WHERE.get(file, ("", ""))[1], []
            if n := found["inherits"].get(file):
                extra.append(f"{n} more of its rules take{'s' if n == 1 else ''} `font: inherit`")
            if n := found["texts"].get(file):
                extra.append(f"its {n} SVG `<text>` take{'s' if n == 1 else ''} the font of {'its' if n == 1 else 'their'} class or container")
            L += [f"`{file}`" + (f": {what}" if what else "") + ("; " + "; ".join(extra) if extra else "") + ".", "",
                  "| What | Asks for | Stack | Face |", "|---|---|---|---|"]
            for r in (r for r in mine if r["file"] == file):
                note = f" ({'; '.join(r['notes'])})" if r["notes"] else ""
                asks = "`" + r["declared"].replace("`", "'") + "`"
                face = face_name(r["weight"], r["style"] or "normal", r.get("stretch") or "normal") if r["weight"] else (r.get("stretch") or "").replace("normal", "")
                # (no line numbers: the document would be stale with every line added above a rule)
                L.append(f"| {cell('`' + r['what'][:70] + '`') if r['what'] else ''} | {cell(asks + note)} | {ids[r['key']]} | {face} |")
            L.append("")
    return "\n".join(L).rstrip() + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="write docs/text-fonts.md")
    ap.add_argument("--check", action="store_true", help="exit 1 when docs/text-fonts.md is out of date")
    ap.add_argument("--measure", action="store_true", help="measure this system's browsers (Playwright)")
    ap.add_argument("--browsers", default="chromium,firefox,webkit")
    ap.add_argument("--serve", action="store_true", help="a page another browser opens to be measured")
    ap.add_argument("--bind", default="127.0.0.1", help="the address --serve listens on (0.0.0.0: the network's devices too)")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--live", action="store_true", help="open the game's pages and compare their fonts with the scan (the heavy queue)")
    ap.add_argument("--name", help="the system's name in docs/text-fonts/ (default: TRAM_MACHINE, else the system's own)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    found = scan()
    name = re.sub(r"[^a-z0-9]+", "-", (a.name or os.environ.get("TRAM_MACHINE") or system_name()).lower()).strip("-")
    path = os.path.join(STORE, f"{name}.json")
    if a.measure or a.serve or a.live:
        rec = json.loads(read(path)) if os.path.exists(path) else {"system": name if a.serve else system_name(), "measured": datetime.date.today().isoformat(), "browsers": {}}
        if a.measure:
            new = measure(found, a.browsers.split(","))
            rec = {**rec, **{k: new[k] for k in ("system", "measured", "listed")}, "browsers": {**rec.get("browsers", {}), **new["browsers"]}}
        if a.serve:
            got = serve(found, a.bind, a.port, name)
            if not got:
                return 1
            rec["browsers"][got["which"].lower()] = got["entry"]
            rec["measured"] = datetime.date.today().isoformat()
        if a.live:
            rec["live"] = live(found)
        write(path, json.dumps(rec, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        print(f"wrote {os.path.relpath(path, ROOT)}")
    text = render(found, records())
    if a.check:
        if not os.path.exists(DOC) or read(DOC) != text:
            print("docs/text-fonts.md is out of date: python -I tools/text_fonts.py --write")
            return 1
        return 0
    if a.write or a.measure or a.serve or a.live:
        write(DOC, text)
        print(f"wrote {os.path.relpath(DOC, ROOT)}")
        return 0
    stacks = stacks_of(found)
    print(f"{len(found['rows'])} places in {len({r['file'] for r in found['rows']})} files ask for {len(stacks)} stacks:")
    for s in stacks.values():
        print(f"  {s['rows']:3}  {', '.join(s['names'])}")
    for file, line, rhs in unexplained(found):
        print(f"not found where its string stands: {file}:{line} .font = {rhs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
