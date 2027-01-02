# SPDX-License-Identifier: AGPL-3.0-or-later
"""three.js as the game serves it itself (lib/three-VERSION/, #1682): the minified files, and what they are made from.

    python -P -E tools/three_files.py                   # lib/ against its record and the pages' importmaps; exit 1 on a difference
    python -P -E tools/three_files.py --fetch 0.188.0   # another version into lib/, then the lines the pages need

three.js's own package has no minified build. jsDelivr makes one of each file (Terser) and says its bytes may change, so no
hash of them can be asked for again: the files are in the repository, and lib/three-VERSION/files.json says what each is:
its address, its SHA-256, and the SHA-256 of the package's file it was made from, which is fixed. `--fetch` takes a minified
file only when a page (headless) finds it the same as that original: the same exports, each with the same methods,
parameters and constant value, and every text of its shaders to the letter (src/standardLight.js and the materials' changes
find their places in those). Their names are the package's (`three.core.js`, no `.min`), for the files import each other by them.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CDN = "https://cdn.jsdelivr.net/npm/three@"
FILES = ("build/three.module.js", "build/three.core.js", "examples/jsm/loaders/GLTFLoader.js",
         "examples/jsm/utils/BufferGeometryUtils.js", "examples/jsm/utils/SkeletonUtils.js")
MAP = re.compile(r'<script type="importmap">(.*?)</script>', re.S)
# every page that loads three.js; the first two carry each file's hash too
PAGES = ("index.html", "asset-viewer.html", "tools/bench/object_container.html", "tools/bench/tile_container.html",
         "tools/rtr/index.html", "tools/t3-model/index.html")
HASHED = PAGES[:2]
# what a module holds, as text that two builds of it share
FACTS = """async (address) => {
  const m = await import(address), out = {}, own = (o) => Object.getOwnPropertyNames(o).sort().filter((k) => !['length', 'name', 'prototype'].includes(k));
  for (const k of Object.keys(m).sort()) {
    const v = m[k];
    out[k] = typeof v === 'function' ? [v.name, v.length, own(v), v.prototype ? own(v.prototype) : null]
      : v && typeof v === 'object' ? JSON.stringify(v, (_, x) => (typeof x === 'function' ? 'function' : x)) : String(v);
  }
  return out;
}"""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def sri(data):
    return "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode()


def folder(root=ROOT):
    """lib/three-VERSION of a checkout, as a path from its root."""
    found = [f"lib/{d}" for d in sorted(os.listdir(os.path.join(root, "lib"))) if d.startswith("three-")]
    if len(found) != 1:
        raise SystemExit(f"lib/ has {len(found)} versions of three.js, wants one: {', '.join(found)}")
    return found[0]


def read(*path):
    with open(os.path.join(*path), "rb") as fh:
        return fh.read()


def importmap(where, up="./", hashes=None):
    """A page's importmap: `where` lib/three-VERSION, `up` the way from the page to the root; hashes: {file: sri}."""
    at = up + where + "/"
    out = {"imports": {"three": at + FILES[0], "three/addons/": at + "examples/jsm/"}}
    if hashes:
        out["integrity"] = {at + f: h for f, h in hashes.items()}
    return out


def problems(root=ROOT):
    """What is not as the record says, [] when all is."""
    where = folder(root)
    record, out = json.loads(read(root, where, "files.json")), []
    there = {os.path.relpath(os.path.join(b, f), os.path.join(root, where)).replace(os.sep, "/") for b, _, fs in os.walk(os.path.join(root, where)) for f in fs}
    if there != {*FILES, "files.json", "LICENSE"}:
        out.append(f"{where} holds {sorted(there)}")
    if record["version"] != where.rsplit("-", 1)[-1]:
        out.append(f"{where}/files.json is of version {record['version']}")
    hashes = {}
    for f in FILES:
        data = read(root, where, f)
        hashes[f] = sri(data)
        if record["files"].get(f, {}).get("sha256") != sha256(data):
            out.append(f"{where}/{f} is not the file its record names")
    for page in PAGES:
        up = "../" * page.count("/") or "./"
        got = json.loads(MAP.search(read(root, page).decode("utf-8")).group(1))
        if got != importmap(where, up, hashes if page in HASHED else None):
            out.append(f"{page}: its importmap is not {where}'s (--fetch says the lines)")
    return out


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "three_files.py"}), timeout=60) as r:
        return r.read()


def same(before, after):
    """The differences between two builds of one module, from their FACTS."""
    return [k for k in sorted({*before, *after}) if before.get(k) != after.get(k)]


def compare(builds):
    """{file: the exports that differ}; builds: {"original" | "minified": {file: bytes}}."""
    from playwright.sync_api import sync_playwright
    import gpu
    origin, out = "http://localhost", {}

    def answer(name, files):
        start = f'<!doctype html><script type="importmap">{json.dumps(importmap(name))}</script>'

        def handle(route):
            f = route.request.url.split(f"/{name}/", 1)[-1]
            route.fulfill(content_type="text/javascript", body=files[f]) if f in files else route.fulfill(content_type="text/html", body=start)
        return handle
    with sync_playwright() as p:
        browser = gpu.launch(p, gpu=False, quiet=True)[0]
        facts = {}
        for name, files in builds.items():
            page = browser.new_page()
            page.route(origin + "/**", answer(name, files))
            page.goto(origin + "/")
            facts[name] = {f: page.evaluate(FACTS, f"{origin}/{name}/{f}") for f in files}
            page.close()
        browser.close()
    for f in FILES:
        out[f] = same(facts["original"][f], facts["minified"][f])
    return out


def fetch(version):
    """Another version into lib/ (the one before it stays until it is deleted by hand)."""
    original = {f: get(f"{CDN}{version}/{f}") for f in FILES}
    minified = {f: get(f"{CDN}{version}/{f[:-3]}.min.js") for f in FILES}
    unlike = {f: d for f, d in compare({"original": original, "minified": minified}).items() if d}
    if unlike:
        raise SystemExit(f"not taken: the minified files differ from the package's: {unlike}")
    where = f"lib/three-{version}"
    record = {"about": "three.js as the pages load it, minified by jsDelivr from the package's files (tools/three_files.py; #1682).",
              "version": version, "licence": "MIT", "licenceFile": "LICENSE",
              "files": {f: {"source": f"{CDN}{version}/{f[:-3]}.min.js", "bytes": len(minified[f]), "sha256": sha256(minified[f]),
                            "original": f"{CDN}{version}/{f}", "originalSha256": sha256(original[f])} for f in FILES}}
    put = {**minified, "LICENSE": get(f"{CDN}{version}/LICENSE"), "files.json": (json.dumps(record, indent=1) + "\n").encode()}
    for f, data in put.items():
        path = os.path.join(ROOT, where, f)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
    print(f"{where}: {sum(map(len, minified.values())):,} bytes of {sum(map(len, original.values())):,}, the same exports and shaders")
    print(f"the importmap of {' and '.join(HASHED)}:\n" + shown(importmap(where, "./", {f: sri(minified[f]) for f in FILES})))
    print(f"the others': {json.dumps(importmap(where, '../../'))}")


def shown(m):
    rows = ",\n".join(f'    "{u}": "{h}"' for u, h in m["integrity"].items())
    return f'{{ "imports": {json.dumps(m["imports"])[:-1]} }},\n  "integrity": {{\n{rows}\n  }} }}'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fetch", metavar="VERSION")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.fetch:
        return fetch(a.fetch)
    bad = problems()
    print("\n".join(bad) or f"{folder()}: as its record says, and every page's importmap with it")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
