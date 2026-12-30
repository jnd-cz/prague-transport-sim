# SPDX-License-Identifier: AGPL-3.0-or-later
"""The check of a contributor's folder (#726; src/packageCheck.js, tools/check_package.py): python -P -E tools/test_check_package.py [--shots DIR]

Folders made here in a temporary place, their models by tools/test_asset_viewer.py's lamp; nothing of a contributor's is
read or kept. Checks: a sound folder passes; each fault put into it is found, at its level and with its file; the licences
and credits a text names, on written examples and on the licence files this repository ships; a .gltf in its own folders;
the caps, before a model is read; the same folder through the page as a contributor gives it, its report saved in both
languages, a model of it shown. Nothing of a folder is run: a page, a script and a name with markup in it stay data, a link
is not followed, a terminal's control characters do not reach the report, and no request leaves this machine but
three.js's. Function only, nothing is timed.

**On Windows**, whose file system holds no name with < > : " | ? * or a control character in it, none that ends in a dot or a
space or is a device's (CON), and one of Notes.txt and notes.txt: a case with such a name lies there under numbers, and the page
is told the names all the same, so every case runs. On Linux that case runs both ways. Linux alone: such names read from the
disk, a link in the folder, and a control character in a name on the terminal.
"""
import faulthandler
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_package  # noqa: E402
import gpu  # noqa: E402
import test_asset_viewer as viewer  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EVIL = '<img src=x onerror="window.pwned=1">.txt'
ENTITY = "&lt;img src=x onerror=window.pwned=1&gt; & it's.txt"  # (markup once read as HTML, and a name Windows holds)
POSIX = os.name == "posix"
NOT_ON_WINDOWS = re.compile(r'[<>:"\\|?*\x00-\x1f]|[. ](?=/|$)|(?:^|/)(?:con|prn|aux|nul|com\d|lpt\d)(?=[./]|$)', re.I)
GOOD = {"lamp.glb": viewer.glb(), "LICENSE.txt": b"These models are under CC BY 4.0,\nhttps://creativecommons.org/licenses/by/4.0/\n",
        "CREDITS.txt": "Autor: Jana Testová\n".encode(), "notes.txt": b"The height is from a photo.\n"}


def gltf(folder="", uri="parts/lamp.bin", image="parts/steel.png"):
    """A .gltf with its buffer and its picture in a folder beside it."""
    j, data = viewer.lamp(change=lambda j: (j["buffers"][0].update(uri=uri), j["images"].__setitem__(0, {"uri": image})))
    return {f"{folder}lamp.gltf": json.dumps(j).encode(), f"{folder}parts/lamp.bin": data, f"{folder}parts/steel.png": viewer.png(8, 4)}


def without(*names, **more):
    return {**{k: v for k, v in GOOD.items() if k not in names}, **more}


def also(files):
    return {**GOOD, **files}


NAMES = also({"žlutá.txt": b"a", "Notes.txt": b"a", EVIL: b"a"})
ODD = {("look", "oddName"): [EVIL, "žlutá.txt"], ("look", "sameName"): ["notes.txt", "Notes.txt"]}
TOLD = "names, the files elsewhere under numbers"
PE = b"MZ" + b"\0" * 58 + struct.pack("<I", 64) + b"PE\0\0" + b"\0" * 60
# a folder, what is found of the folder: {(level, code): files or None}, what of its models: {path: {(level, code)}}
CASES = [
    ("a sound folder", GOOD, {}, {"lamp.glb": set()}),
    ("a licence without an ending, its text the MIT's with a name", without("LICENSE.txt", "CREDITS.txt", LICENSE=b"MIT License\n\nCopyright (c) 2026 Jana Testova\n\nPermission is hereby granted, free of charge, to any person"), {}, {}),
    ("no licence", without("LICENSE.txt"), {("stop", "noLicence"): None}, {}),
    ("no credit", without("CREDITS.txt"), {("stop", "noCredit"): None}, {}),
    ("a licence nobody can name", without(**{"LICENSE.txt": b"Do what is right.\n"}), {("stop", "licenceUnread"): ["LICENSE.txt"]}, {}),
    ("all rights reserved", without(**{"LICENSE.txt": "Všechna práva vyhrazena.\n".encode()}), {("stop", "reserved"): ["LICENSE.txt"]}, {}),
    ("no derivatives", without(**{"LICENSE.txt": b"CC BY-ND 4.0\n"}), {("stop", "noDerivatives"): None}, {}),
    ("an older version", without(**{"LICENSE.txt": b"Creative Commons Attribution 3.0\n"}), {("stop", "licenceOther"): None}, {}),
    ("no version", without(**{"LICENSE.txt": b"CC BY\n"}), {("look", "licenceVersion"): None}, {}),
    ("non-commercial", without(**{"LICENSE.txt": b"CC BY-NC 4.0\n"}), {("note", "nonCommercial"): None}, {}),
    ("two licences", without(**{"LICENSE.txt": b"Models: CC BY 4.0\nTextures: CC0\n"}), {("look", "licences"): None}, {}),
    ("a template not filled in", without("CREDITS.txt", **{"LICENSE.txt": b"MIT License\nCopyright (c) [year] [fullname]\n"}), {("stop", "blank"): ["LICENSE.txt"]}, {}),
    ("no model", without("lamp.glb"), {("stop", "noModel"): None}, {}),
    ("an empty folder", {}, {("stop", "noFiles"): None}, {}),
    ("programs and pages", also({"run.bat": b"echo", "index.html": b"<script>window.pwned=1</script>", "tool.py": b"print(1)", "setup.exe": PE}), {("stop", "program"): ["index.html", "run.bat", "setup.exe", "tool.py"]}, {}),
    ("a hidden program, a system's folder", also({".run.exe": PE, ".git/config": b"x", "__MACOSX/._lamp.glb": b"x"}), {("stop", "program"): [".run.exe"], ("note", "system"): [".git/config", "__MACOSX/._lamp.glb"]}, {"lamp.glb": set()}),
    ("programs under other names", also({"steel.png": b"#!/bin/sh\n", "part.bin": PE}), {("stop", "hiddenProgram"): None}, {}),
    ("not what the name says", also({"steel.png": viewer.glb(), "old.glb": b"nothing", "read.txt": b"a\0b"}), {("stop", "notWhat"): ["old.glb", "read.txt", "steel.png"]}, {"lamp.glb": set()}),
    ("an archive, a drawing program's file, an unknown one", also({"all.zip": b"PK\3\4", "lamp.blend": b"BLENDER", "a.xyz": b"1"}), {("stop", "archive"): ["all.zip"], ("look", "source"): ["lamp.blend"], ("stop", "otherKind"): ["a.xyz"]}, {}),
    ("what a system leaves, a sound, a picture for us, an empty file", also({"Thumbs.db": b"x", ".DS_Store": b"x", "hum.ogg": b"OggS", "photo.png": viewer.png(4, 4), "a.txt": b""}),
     {("note", "system"): [".DS_Store", "Thumbs.db"], ("note", "sounds"): ["hum.ogg"], ("note", "unused"): ["photo.png"], ("stop", "nothingIn"): ["a.txt"]}, {}),
    ("names", NAMES, ODD, {}),
    (TOLD, NAMES, ODD, {}),
    ("a name of HTML's own signs", also({ENTITY: b"a"}), {("look", "oddName"): [ENTITY]}, {}),
    ("a text in the old Czech encoding", also({"popis.txt": "žlutá lampa".encode("cp1250")}), {("look", "oldText"): ["popis.txt"]}, {}),
    ("models by the viewer's rules", also({"sunk.glb": viewer.glb(viewer.moved(y=-0.6)), "cm.glb": viewer.glb(viewer.moved(by=100)), "mm.glb": viewer.glb(viewer.moved(by=1000)), "tiny.glb": viewer.glb(viewer.moved(by=0.01)),
                                           "zup.glb": viewer.glb(lambda p: [p[0], -p[2], p[1]]), "light.glb": viewer.glb(change=viewer.light), "draco.glb": viewer.glb(change=viewer.needs("KHR_draco_mesh_compression")), "cut.glb": viewer.glb()[:-200]}), {},
     {"lamp.glb": set(), "sunk.glb": {("look", "sunk")}, "cm.glb": {("look", "largeUnits")}, "mm.glb": {("look", "largeUnits")}, "tiny.glb": {("look", "smallUnits")}, "zup.glb": {("look", "lying")}, "light.glb": {("look", "lights")},
      "draco.glb": {("stop", "packed")}, "cut.glb": {("stop", "cut")}}),
    ("a pack of several models: the numbers are of its default scene, and it says so", also({"pack.glb": viewer.SCENES}), {}, {"lamp.glb": set(), "pack.glb": {("look", "scenes")}}),
    ("a post in the paving is told, as a note", also({"post.glb": viewer.glb(viewer.moved(y=-0.2))}), {}, {"lamp.glb": set(), "post.glb": {("note", "post")}}),
    ("a .gltf in its folders", without("lamp.glb", **gltf("lamps/")), {}, {"lamps/lamp.gltf": set()}),
    ("two of them, each with its own files", without("lamp.glb", **gltf("a/"), **gltf("b/")), {}, {"a/lamp.gltf": set(), "b/lamp.gltf": set()}),
    ("a .gltf whose files lie elsewhere", without("lamp.glb", **{k.replace("parts/", ""): v for k, v in gltf().items()}), {}, {"lamp.gltf": {("stop", "missing"), ("look", "elsewhere")}}),
    ("a .gltf that names an address and a file outside", without("lamp.glb", **gltf(uri="https://example.invalid/lamp.bin", image="../../secret.png")), {("note", "unused"): ["parts/steel.png"]}, {"lamp.gltf": {("stop", "missing"), ("look", "elsewhere")}}),
]

# [a text, the licences in it, whose it is]
PAPERS = [
    ["CC BY-NC-SA 4.0 © 2026 Jan Novák", ["CC-BY-NC-SA-4.0"], "Jan Novák"],
    ["Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International", ["CC-BY-NC-SA-4.0"], None],
    ["Attribution-NoDerivatives 4.0 International", ["CC-BY-ND-4.0"], None],
    ["Licence: CC-BY-4.0\nAuthor: Eva Dvořáková", ["CC-BY-4.0"], "Eva Dvořáková"],
    ["https://creativecommons.org/publicdomain/zero/1.0/", ["CC0-1.0"], None],
    ["SPDX-License-Identifier: MIT\nCopyright (c) 2024-2026 Studio Lampa", ["MIT"], "Studio Lampa"],
    ["## Autoři\n\nVytvořila: Petra Malá", [], "Petra Malá"],
    ["GNU GENERAL PUBLIC LICENSE\n Version 3, 29 June 2007\nCopyright (C) 2007 Free Software Foundation, Inc.\nunder version 3 of the GNU Affero General Public License", ["GPL-3.0"], None],
    ["Attribution-ShareAlike 4.0 International\n\nThe text of the Creative\nCommons public licenses is dedicated to the public domain under the CC0\nPublic Domain Dedication.", ["CC-BY-SA-4.0"], None],
    ["Copyright notice: keep this text. The licensor's copyright and similar rights stay.", [], None],
    ["Modely lamp podle fotografií, vlastní práce.", [], None],
]
PAPER = "async (list) => { const { licencesIn, creditIn } = await import('/src/packageCheck.js'); return list.map((t) => [licencesIn(t), creditIn(t)]); }"
# the caps, tried with small ones: nothing is read past them
CAPS = """async () => { const { checkFolder } = await import('/src/packageCheck.js'), rules = await (await fetch('/src/packageRules.json')).json();
  let read = 0; const file = (n) => ({ size: n, slice: () => { read++; return new Blob(['x']); }, arrayBuffer: async () => { read++; return new ArrayBuffer(1); } }), out = [];
  for (const [caps, sizes] of [[{ entries: 3 }, [1, 1, 1, 1]], [{ package: 10 }, [6, 6]], [{ model: 5 }, [6]]]) {
    const r = await checkFolder(sizes.map((n, i) => ({ path: `m${i}.glb`, file: file(n) })), { ...rules, caps: { ...rules.caps, ...caps } }); out.push([r.findings.map((f) => f.code), read]); }
  return out; }"""


def write(folder, files):
    for name, data in files.items():
        p = folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return folder


def holds(files):
    """Whether this system's disk can hold these names side by side."""
    return POSIX or not any(NOT_ON_WINDOWS.search(n) for n in files) and len({n.lower() for n in files}) == len(files)


def laid(folder, files, numbered=False):
    """The files written, and [(path, file)] of them as tools/check_package.py hands them to the page: read from the folder, or,
    `numbered`, their names told and the files under numbers (it gives the page the bytes by number either way)."""
    if not numbered:
        write(folder, files).mkdir(exist_ok=True)
        return check_package.files_of(folder)[0]
    write(folder, {f"{i}.bin": data for i, data in enumerate(files.values())})
    return [(name, folder / f"{i}.bin") for i, name in enumerate(files)]


def main():
    faulthandler.dump_traceback_later(800, exit=True)  # (page.evaluate has no time limit)
    shots = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
    fails = []

    def check(what, ok, got=""):
        print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": {got}"))
        if not ok:
            fails.append(what)

    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        tmp = Path(tmp)
        # ---- each folder through one page, as tools/check_package.py hands it over
        folders, given = [tmp / f"case {i}" for i in range(len(CASES))], []
        for f, (name, files, _, _) in zip(folders, CASES):
            given += [(f.name, *g) for g in laid(f, files, name == TOLD or not holds(files))]
        browser, _ = gpu.launch(p, quiet=True)
        with check_package.site([(path, file) for _, path, file in given]) as origin:
            page = browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-GB", accept_downloads=True, device_scale_factor=2 if shots else 1).new_page()
            page.set_default_timeout(120_000)
            errors, asked = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: asked.append(viewer.ask(r)))
            page.add_init_script(viewer.WATCH)
            page.goto(origin + "/asset-viewer.html")
            page.wait_for_function("() => window.assetViewer")
            for f, (name, files, want, models) in zip(folders, CASES):
                mine = [[i, path, file.stat().st_size or None] for i, (case, path, file) in enumerate(given) if case == f.name]
                out = page.evaluate(check_package.CHECK, [f.name, mine])
                r = out["result"]
                got = {}
                for x in r["findings"]:
                    got.setdefault((x["level"], x["code"]), []).extend(x.get("files") or [])
                check(f"{name}: {', '.join(c for _, c in want) or 'nothing of the folder'}", got.keys() == want.keys() and all(v is None or sorted(v) == sorted(got[k]) for k, v in want.items()), got)
                for n in {EVIL, ENTITY} & files.keys():
                    check(f"  as text on the page: {n}", n in page.inner_text("#pack") and page.locator("#pack img").count() == 0, page.inner_text("#pack"))
                own = {m["path"]: {(x["level"], x["code"]) for x in m["findings"]} for m in r["models"]}
                if models:
                    check(f"  its models: {len(models)}", own == models, own)
                every = [x["level"] for x in r["findings"]] + [x["level"] for m in r["models"] for x in m["findings"]]
                check("  counted", (r["stops"], r["looks"]) == (every.count("stop"), every.count("look")), (r["stops"], r["looks"]))
                for lang, text in out["text"].items():
                    check(f"  in words, {lang}", all(m["path"] in text for m in r["models"]) and "undefined" not in text and "{" not in text and " w." not in text and "\x1b" not in text, text)
            check("a page, a script and a name with markup in the folders stay data", page.evaluate("() => window.pwned") is None)

            # ---- the licences and the credits texts name; the licence files the repository itself ships
            got = page.evaluate(PAPER, [t for t, _, _ in PAPERS])
            for (text, ids, who), g in zip(PAPERS, got):
                check(f"read in {text[:44]!r}: {ids}, {who}", g == [ids, who], g)
            ships = {"LICENSE": "AGPL-3.0-or-later", "assets/t3/LICENSE.txt": "CC-BY-NC-4.0", "assets/people/mint/LICENSE.txt": "CC0-1.0"}
            for path, g in zip(ships, page.evaluate(PAPER, [(ROOT / path).read_text(encoding="utf-8") for path in ships])):
                check(f"read in the repository's {path}: {ships[path]}", ships[path] in g[0] and (path != "LICENSE" or g == [[ships[path]], None]), g)
            caps = page.evaluate(CAPS)
            check("over a cap: said, and nothing read", caps == [[["tooMany"], 0], [["folderBig"], 0], [["tooBig", "noLicence", "noCredit"], 0]], caps)

            # ---- as a contributor does it: the folder chosen on the page
            bad = write(tmp / "Lampy Žižkov", {**gltf("lamps/"), "sunk.glb": viewer.glb(viewer.moved(y=-0.6)), "CREDITS.txt": GOOD["CREDITS.txt"], "setup.exe": PE})
            page.set_input_files("#files", str(bad))
            page.wait_for_function("() => window.assetViewer.facts().pack?.result && window.assetViewer.facts().model")
            side = page.inner_text("#pack")
            check("the page says what is wrong", "Not yet: 2 to fix first." in side and "setup.exe" in side and "There is no licence" in side and "Jana Testová (in CREDITS.txt)" in side, side)
            check("the first model stands beside ours", page.evaluate("() => window.assetViewer.facts().model.file") == "lamps/lamp.gltf")
            if shots:
                shots.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(shots / "folder.png"))
            page.click("#pack button[aria-label='Show: sunk.glb']")
            page.wait_for_function("() => window.assetViewer.facts().model?.file === 'sunk.glb'")
            check("another is shown when asked for, the folder's report stays", page.locator("#verdict").count() == 1 and page.inner_text("#warnings").startswith("The origin is not at the foot"))
            with page.expect_download() as d:
                page.click("#savePack")
            saved = Path(d.value.path()).read_text(encoding="utf-8")
            # (one text in both places: what the viewer's own summary says of this model stands in the folder's report)
            own = page.input_value("#summaryText")
            fix = own[own.index("To fix:"):own.index("\n\n", own.index("To fix:"))]
            check("the report tells of a model in the words of the viewer's summary", fix.count("\n") == 1 and f"sunk.glb\n--------\n{fix}\n" in saved and own[own.index("What the game expects"):] in saved, fix)
            check(f"the report saved in both languages: {d.value.suggested_filename}", saved.index("Kontrola složky Lampy Žižkov") < saved.index("Check of the folder Lampy Žižkov") and "Chybí licence" in saved and "There is no licence" in saved)
            check("a model without a fault is said to be in order, under no heading, in both languages", all(f"lamps/lamp.gltf\n---------------\n{w}\n" in saved for w in ("The model is in order: nothing odd was found.", "Model je v pořádku, nic zvláštního jsme nenašli.")), saved)
            page.click("#language")
            check("and in Czech on the page", "Ještě ne." in page.inner_text("#pack"))
            if shots:
                page.screenshot(path=str(shots / "folder-cs.png"))
            page.evaluate(viewer.OPEN, [[["lamp.glb", viewer.b64(GOOD["lamp.glb"])]]])
            check("a single file takes the folder away", page.locator("#packBox.hidden").count() == 1)
            page.set_viewport_size({"width": 390, "height": 844})
            check("no sideways scroll on a phone", page.evaluate("() => document.getElementById('side').scrollWidth <= innerWidth"))

            away = viewer.strays(asked, origin, ROOT, ("version.json", *(f"given/{i}" for i in range(len(given)))))
            check("no request has room for anything of a folder: this server's own files, the folder's by their numbers, three.js's", not away, away)
            check("the page keeps its policy", page.evaluate("() => window.__csp") == [], page.evaluate("() => window.__csp"))
            check("no error on the page", errors == [], errors)
        browser.close()

        # ---- the command: its exit code, a link, a name that would write on the terminal
        def run(folder, *args):
            r = subprocess.run([sys.executable, "-P", "-E", str(ROOT / "tools" / "check_package.py"), str(folder), *args], capture_output=True, encoding="utf-8", cwd=tmp, timeout=300)
            return r.returncode, r.stdout, r.stderr
        good = write(tmp / "good", GOOD)
        code, text, _ = run(good, "--lang", "en")
        check("the command passes a sound folder", code == 0 and text.startswith("Check of the folder good") and "It can be sent." in text and "Kontrola" not in text, (code, text[:200]))
        secret = write(tmp / "outside", {"secret.txt": b"Author: Nobody Else\nCC0\n"}) / "secret.txt"
        odd = write(tmp / "odd", {"lamp.glb": GOOD["lamp.glb"], ENTITY: b"x", **({"\x1b[31mred.txt": b"x"} if POSIX else {})})
        if POSIX:
            os.symlink(secret, odd / "LICENSE.txt")
            os.symlink(secret.parent, odd / "more")
        code, text, err = run(odd, "--json", str(tmp / "odd.json"))
        found = json.loads((tmp / "odd.json").read_text(encoding="utf-8"))
        check("the command says what is wrong, a name as it is", code == 1 and ENTITY in text and found["result"]["licence"]["ids"] == [], (code, text))
        if POSIX:
            check("a link is not followed, and named", "Nobody" not in text and found["links"] == ["LICENSE.txt", "more"] and "2" in err, (found["links"], err))
            check("no control character on the terminal", "\x1b" not in text and "[31mred.txt" in text)
        else:
            print("Linux alone, not run here: names with markup and in two cases from the disk, a link in the folder, a control character on the terminal")
        check("no folder: exit code 2", run(tmp / "none")[0] == 2)
    faulthandler.cancel_dump_traceback_later()
    print(f"{len(fails)} failed" if fails else "all passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
