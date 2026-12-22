# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the page's drawing, desk and sound read of the simulation's objects: the snapshot's first draft (#37, stage 1 of
docs/decisions/2026-12-20-simulation-worker.md).

Usage: python -I tools/core_fields.py [--json FILE] [--files src/hud.js,src/audio.js] [--names game,tram,eq]

Reads the sources, runs nothing. A page-side module is one of src/ that imports three.js or names `document`. In each,
every `name.property` is listed where `name` is one the simulation's objects usually go by (game, tram, eq, traffic,
trams, ride, junctions), and a chain's next step under `name.property` (tram.eq.lever: `eq` of tram, `lever` of
tram.eq), with the files that do. After a file's name: `()` it calls the property, `=` it writes it. Comments are left out.

A floor, not the whole: a read through another name (a parameter `g`, a field taken apart, a loop's `c` over the cars)
is not seen. Since stage 2 the city's step is src/cityStep.js (`core` on the page), so src/cityDrive.js's reads are the
page's own: what it draws, and what it makes of the ride before its step begins.
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = ("game", "tram", "eq", "traffic", "trams", "ride", "junctions", "core")
HOST = "src/cityDrive.js"

COMMENT = re.compile(r"/\*.*?\*/|(?<![:\\'\"`])//[^\n]*", re.S)
PAGE_SIDE = re.compile(r"from\s+['\"]three['\"]|from\s+['\"]three/|\bdocument\.")


def reads(text, names=NAMES):
    """{object: {property: marks}} of a source's text: `object` a name or name.property, marks a set of '', '()', '='."""
    text = COMMENT.sub("", text)
    alt = "|".join(map(re.escape, names))
    tail = r"(\s*\(|\s*(?:[-+*/|&]{0,2})=(?![=>]))?"
    out = defaultdict(lambda: defaultdict(set))
    for m in re.finditer(rf"(?<![\w.$])({alt})\.([A-Za-z_$][\w$]*)(?:\.([A-Za-z_$][\w$]*))?{tail}", text):
        a, b, c, t = m.groups()
        mark = "()" if t and t.strip() == "(" else "=" if t else ""
        if c:
            out[a][b].add("")
            out[f"{a}.{b}"][c].add(mark)
        else:
            out[a][b].add(mark)
    return {k: {p: set(v) for p, v in d.items()} for k, d in out.items()}


def page_side(text):
    return bool(PAGE_SIDE.search(COMMENT.sub("", text)))


def scan(files=None, names=NAMES, root=ROOT):
    """{object: {property: {file: its marks}}} over the page-side modules (or `files`)."""
    if files is None:
        files = sorted(f"src/{f}" for f in os.listdir(os.path.join(root, "src")) if f.endswith(".js"))
        chosen = None
    else:
        chosen = set(files)
    out = defaultdict(dict)
    for rel in files:
        with open(os.path.join(root, rel), encoding="utf-8") as f:
            text = f.read()
        if chosen is None and not page_side(text):
            continue
        for obj, props in reads(text, names).items():
            for p, marks in props.items():
                out[obj].setdefault(p, {})[rel] = "".join(sorted(m for m in marks if m))
    return {o: dict(sorted(d.items())) for o, d in sorted(out.items())}


def table(res):
    rows = []
    for obj, props in res.items():
        views = [p for p, by in props.items() if set(by) != {HOST}]
        rows.append(f"{obj}: {len(props)} properties, {len(views)} read outside {HOST}")
        for p, by in props.items():
            rows.append(f"  {p:24} {', '.join(f.removeprefix('src/') + m for f, m in by.items())}")
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--files", help="these files only (comma separated), page-side or not")
    ap.add_argument("--names", default=",".join(NAMES))
    ap.add_argument("--json", help="write the list here")
    a = ap.parse_args()
    res = scan(a.files.split(",") if a.files else None, tuple(a.names.split(",")))
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(table(res)))
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
