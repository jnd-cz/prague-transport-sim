# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pack the playable static site into dist/tatra-t3-prague.zip (no build tools, caches or tests).
The same files are what tools/deploy.py uploads: the page starts its code from packs made here each time (tools/pack_code.py,
#1682), with the plain modules beside them for the other pages and for a reader."""
import fnmatch
import os
import posixpath
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import pack_code  # noqa: E402
import three_files  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DST = os.path.join(ROOT, "dist", "tatra-t3-prague.zip")
# (reports/review: the findings lists for review mode, ?review=reports/review/track-sources-17.json; reviews.html:
# the directory of them, #288; overview.html: the project's overview, #826, test site only; the changelogs: the menu's
# What's new, #931; asset-viewer.html: a contributor's model beside ours, #726; lib: three.js, #1682)
INCLUDE = ["index.html", "app.webmanifest", "reviews.html", "overview.html", "asset-viewer.html", "README.md", "README.en.md", "CHANGELOG.md",
           "CHANGELOG.en.md", "src", "lib", "assets", "data", "reports/review"]
# (built files only later build steps read, not the page: the street surfaces for the ground's partition and weld, #512.
# The ground file ships: the page draws it, #509; left home, the deployed page drew the old layers)
BUILD_ONLY = ["data/line*.streets.*"]


def files(root=ROOT):
    """The site's files, as paths relative to the root with forward slashes. The packs are not among them: they are made, never
    read from disk (pack_code.build; its index.html stands in place of the checkout's)."""
    for item in INCLUDE:
        path = os.path.join(root, item)
        if os.path.isfile(path):
            yield item
            continue
        for base, _, names in os.walk(path):
            for f in sorted(names):
                rel = os.path.relpath(os.path.join(base, f), root).replace(os.sep, "/")
                if not any(fnmatch.fnmatch(rel, g) for g in BUILD_ONLY) and not pack_code.NAME.match(rel):
                    yield rel


# the asset viewer (#726): its page and what the page names itself; the modules follow from their imports
VIEWER_PAGE, VIEWER_FIRST = "asset-viewer.html", "src/assetViewer.js"
VIEWER_ALSO = ["assets/icons/icon-32.png", "src/packageRules.json"]
IMPORTED = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*)['"](\./[^'"]+\.js)['"]""")


def viewer_files(root=ROOT):
    """What the asset viewer's page can ask this site for, relative to the root: the page, its picture, its rules, every module
    its own one imports, at once or later, and three.js with its licence. No data, no model."""
    todo, got = [VIEWER_FIRST], set()
    while todo:
        rel = todo.pop()
        if rel not in got:
            got.add(rel)
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                for module in IMPORTED.findall(fh.read()):
                    # The viewer's reference T3 has printed plates. Only the game's LED variants
                    # request this lazy font and its glyphs (#1572).
                    if rel == "src/passengerSigns.js" and module == "./tramMatrix.js":
                        continue
                    todo.append(posixpath.normpath(posixpath.join(posixpath.dirname(rel), module)))
    where = three_files.folder(root)
    return [VIEWER_PAGE, *VIEWER_ALSO, *(f"{where}/{f}" for f in (*three_files.FILES, "LICENSE")), *sorted(got)]


def main():
    os.makedirs(os.path.dirname(DST), exist_ok=True)
    n, made = 0, pack_code.build(ROOT)
    with zipfile.ZipFile(DST, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel in files():
            if rel not in made:
                z.write(os.path.join(ROOT, rel), rel)
                n += 1
        for rel, body in made.items():
            z.writestr(rel, body)
            n += 1
    print(f"{DST}: {n} files, {os.path.getsize(DST) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
