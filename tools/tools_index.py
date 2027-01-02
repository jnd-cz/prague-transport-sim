# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generate tools/INDEX.md and the developer guides' tables of contents (#913, #1404).

    python -I tools/tools_index.py           # writes the index and guide contents
    python -I tools/tools_index.py --check   # exit 1 when any are out of date (test_tools_index.py runs it)

A session reads INDEX.md instead of searching tools/ (#913): each line has the file, how it runs, the
first line of what it says of itself and the section of the developer guides that names it most for
its length (where()). How it runs:
`-I` when everything it imports is in the standard library or in tools/, `-P -E` when it needs the user site
packages (as tools/test_all.py decides for a test), `browser` when it starts one; `page` for a script the game's page
loads, `host` for a script on the web host. The tests are not listed: `python -I tools/test_all.py --list` has them.
Long guides opt into generated navigation with a Contents heading followed by a level-two section.
"""
import argparse
import ast
import functools
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
INDEX = os.path.join(TOOLS, "INDEX.md")
REFERENCES = ("docs/testing.md", "docs/heavy-jobs.md", "docs/world-build.md", "docs/review.md",
              "docs/deployment.md", "docs/performance.md", "docs/known-failures.md", "docs/working-rules.md",
              "docs/plain-language.md")
DOCS = ("AGENTS.md", "DEVELOPING.md", "DATA.md", *REFERENCES)
WIDTH = 160  # (a line's most characters)
KINDS = {"tools": (".py", ".js", ".php"), "tools/bench": (".py", ".js", ".html")}


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


@functools.lru_cache(maxsize=None)
def tree_of(path):
    """A Python file's syntax tree, or None; parsed once for its imports and its docstring."""
    try:
        return ast.parse(read(path), path)
    except SyntaxError:
        return None


@functools.lru_cache(maxsize=None)
def imports(path):
    """Module names a Python file imports, at any depth of it (a tool imports some inside a function). Cached: every
    tool's imports are walked through the same modules (197 tools took 30 s without it, 4 s with it)."""
    tree = tree_of(path)
    if tree is None:
        return frozenset()
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            out.add(n.module.split(".")[0])
    return frozenset(out)


def runs(path, tools=TOOLS):
    """How a tool runs: '-I', '-P -E' or '-P -E, browser' for Python; 'page' or 'host' for the others."""
    ext = os.path.splitext(path)[1]
    if ext in (".js", ".html"):
        return "page"
    if ext == ".php":
        return "host"
    seen, todo, third = set(), [path], False
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        for name in imports(p):
            mine = os.path.join(tools, name + ".py")
            if os.path.exists(mine):
                todo.append(mine)
            elif name not in sys.stdlib_module_names:
                third = True
    text = read(path)
    browser = re.search(r"sync_playwright|chromium\.launch|import headless|from headless", text)
    return "-P -E, browser" if browser else "-P -E" if third else "-I"


def summary(path):
    """The first line of what a tool says of itself: its docstring, else its first comment after the licence."""
    text = read(path)
    if path.endswith(".py"):
        tree = tree_of(path)
        lines = ((ast.get_docstring(tree) if tree else None) or "").splitlines()
    elif path.endswith(".html"):
        m = re.search(r"<title>(.*?)</title>", text, re.S) or re.search(r"<!--(.*?)-->", text, re.S)
        lines = [m.group(1)] if m else []
    else:
        lines = [re.sub(r"^\s*(//|#|\*|/\*\*?)\s?", "", ln) for ln in text.splitlines()
                 if re.match(r"\s*(//|#|\*|/\*)", ln) and "SPDX" not in ln]
    lines = [" ".join(ln.split()) for ln in lines if ln.strip() and not ln.strip().startswith("<?php")]
    return lines[0] if lines else ""


def sections(root=ROOT):
    """[(doc, heading, text)] of DOCS, each ## or ### with the text beneath it up to the next heading."""
    out = []
    for doc in DOCS:
        p = os.path.join(root, doc)
        if not os.path.exists(p):
            continue
        head, buf = doc.split(".")[0], []
        for ln in read(p).splitlines() + ["## (end)"]:
            m = re.match(r"#{2,3} (.+)", ln)
            if m:
                out.append((doc, head, "\n".join(buf)))
                head, buf = m.group(1).strip(), []
            else:
                buf.append(ln)
    return out


def where(rel, secs):
    """'docs/heavy-jobs.md › Scheduling': the section that names the tool (its path or its file name in backticks) most for
    its length: the mentions over the square root of its characters, so that a short section about the tool outranks
    a long one that names it in passing (feedback.py: Feedback, not the frame-time section); a tie goes to the
    earlier section."""
    name = os.path.basename(rel)
    pat = re.compile(r"(?<![\w/])(?:" + re.escape(rel) + r"|`" + re.escape(name) + r")\b")
    best, at = 0.0, None
    for doc, head, text in secs:
        n = len(pat.findall(text))
        score = n / (len(text) + 200) ** 0.5
        if n and score > best:
            best, at = score, (doc, head)
    return f"{at[0]} › {at[1]}" if at else ""


def tools_of(root=ROOT):
    """[(path relative to the root, its full path)] of every tool, in order."""
    out = []
    for d, exts in KINDS.items():
        full = os.path.join(root, d)
        for f in sorted(os.listdir(full)) if os.path.isdir(full) else []:
            if f.endswith(exts) and not f.startswith("test_") and os.path.isfile(os.path.join(full, f)):
                out.append((f"{d}/{f}", os.path.join(full, f)))
    return out


def index(root=ROOT):
    """INDEX.md's text."""
    secs, tools = sections(root), os.path.join(root, "tools")
    out = ["# The tools", "",
           "Generated by `python -I tools/tools_index.py` (#913); `tools/test_tools_index.py` fails when it is out of date.",
           "A line: the tool, how it runs (`-I`, `-P -E`, `browser`; `page`: the game's page loads it; `host`: on the "
           "web host),",
           "what it says of itself, and the section of the developer guides that tells more. The tests: "
           "`python -I tools/test_all.py --list`.", ""]
    group = None
    for rel, path in tools_of(root):
        d = os.path.dirname(rel)
        if d != group:
            out += ([""] if group else []) + [f"## {d}/", ""]
            group = d
        head = f"- `{os.path.basename(rel)}` ({runs(path, tools)})"
        doc = where(rel, secs)
        tail = f" · {doc}" if doc else ""
        text = summary(path)
        room = WIDTH - len(head) - len(tail) - 3
        if len(text) > room:
            text = text[:max(0, room - 1)].rstrip() + "…"
        out.append(f"{head}: {text}{tail}" if text else head + tail)
    return "\n".join(out) + "\n"


def contents(text):
    """A guide with its contents (between '## Contents' and the next '## ') made from its headings."""
    lines = text.split("\n")
    toc = ["## Contents", "", "<!-- Generated by tools/tools_index.py -->", ""]
    fence = False
    for ln in lines:
        if ln.startswith("```"):
            fence = not fence
        m = None if fence else re.match(r"(##|###) (.+)", ln)
        if not m or m.group(2) == "Contents":
            continue
        link = "[{0}](#{1})".format(m.group(2), re.sub(r"[^\w\- ]", "", m.group(2).lower()).replace(" ", "-"))
        if m.group(1) == "##":
            toc.append(f"- {link}")
            subs = 0
        else:
            toc[-1] += (": " if not subs else " · ") + link
            subs += 1
    try:
        a = lines.index("## Contents")
        b = next(i for i in range(a + 1, len(lines)) if lines[i].startswith("## "))
    except (ValueError, StopIteration):
        a = b = next(i for i, ln in enumerate(lines) if ln.startswith("## "))
    return "\n".join(lines[:a] + toc + [""] + lines[b:])


def wanted(root=ROOT):
    """{path: the text it should have}."""
    dev = os.path.join(root, "DEVELOPING.md")
    with open(dev, encoding="utf-8") as fh:
        text = fh.read()
    files = {os.path.join(root, "tools", "INDEX.md"): index(root), dev: contents(text)}
    for rel in REFERENCES:
        path = os.path.join(root, rel)
        if os.path.isfile(path):
            guide = read(path)
            if "## Contents" in guide.splitlines():
                files[path] = contents(guide)
    return files


def stale(root=ROOT):
    """The files whose text is not what tools_index.py makes, relative to the root."""
    out = []
    for path, text in wanted(root).items():
        try:
            with open(path, encoding="utf-8", newline="") as fh:
                same = fh.read() == text
        except OSError:
            same = False
        if not same:
            out.append(os.path.relpath(path, root).replace("\\", "/"))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="exit 1 for a stale tool index or guide contents")
    a = ap.parse_args(argv)
    if a.check:
        bad = stale()
        if bad:
            print(f"out of date: {', '.join(bad)} (python -I tools/tools_index.py writes them)")
            return 1
        print("tools/INDEX.md and guide contents are up to date")
        return 0
    for path, text in wanted().items():
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print(f"wrote {os.path.relpath(path, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
