# SPDX-License-Identifier: AGPL-3.0-or-later
"""How many files a first visit asks for and their bytes as the host sends them (#1682): to the menu, and straight to a ride.

    python -I tools/heavy.py --expect 3m "request count" -- python -P -E tools/request_count.py
    ... tools/request_count.py --visit menu --out reports/after.json --against reports/before.json   # before -> after
    ... tools/request_count.py --root ../another-checkout                     # that checkout's page, by this tool
    ... tools/request_count.py --modules                                     # the code as plain modules, not in the host's packs
    ... tools/request_count.py --files src                                    # and each file of the kinds beginning so

The page is the one the host has, its code in packs (tools/pack_code.py). Each visit is a fresh browser (headless, its own server on a free port), counted until nothing has been asked for 4 s. The
requests are the page's and its workers'; blob: and data: addresses are none. A file of ours counts with the bytes the host
sends, worked out from the file, for the local server compresses nothing: brotli 11 for what tools/deploy.py packs, gzip 6 for
the text the host compresses itself, else the file's own size. A file asked for again that the browser still
has is a request without bytes. A file of another host counts as it came over the wire.
Headers are not counted, and a question without an answer's body (HEAD: is there a reviews.html?) never counts as a file that
did not come. tools/test_request_count.py holds the counts to LIMITS.
"""
import argparse
import concurrent.futures
import functools
import gzip
import http.server
import json
import os
import sys
import threading
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import gpu  # noqa: E402
import pack_code  # noqa: E402
import serve  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STOP = "U515Z1P"  # Olšanské hřbitovy, platform A: the ride #1682 was measured on
QUIET, LONGEST = 4, 240  # s: nothing asked for so long ends a visit; a visit's limit
VISITS = {
    "menu": ("index.html", "() => window.runCards && document.getElementById('pickList').options.length > 0"),
    "ride": (f"index.html?line=city&from={STOP}", "() => !!window.ride"),
}
# the most requests a first visit may make beside the map's tiles, whose number goes by how long the map loads before the
# visit ends (20 to 43 were seen): a change that needs more says why, here
TILES = "data: tiles"
LIMITS = {"menu": 100, "ride": 105}
# what the host compresses (tools/deploy.py: its own brotli packs, the rest text by the host's gzip)
PACKED_DIRS, PACKED_TYPES, PACKED_LIB = ("data/", "assets/"), (".json", ".bin", ".glb", ".gltf"), "lib/"
TEXT = (".js", ".css", ".html", ".json", ".md", ".txt", ".svg", ".webmanifest")


def kind(url, base):
    """What a request is for, as the table groups it."""
    if "/npm/three@" in url:
        return "three.js"  # (from jsDelivr until #1682: --root an older checkout)
    if not url.startswith(base + "/"):
        return "other hosts: " + urllib.parse.urlsplit(url).netloc
    path = rel(url, base)
    if path.startswith("src/"):
        return "src" if path.endswith(".js") else "src: other"
    if path.startswith("lib/"):
        return "three.js"
    if path.startswith("data/tiles/"):
        return TILES
    if path.startswith("data/"):
        return "data: city" if path.startswith("data/city.") else "data: other"
    if path.startswith("assets/"):
        return "assets: " + (path.split("/")[1] if path.count("/") > 1 else "other")
    return "page"


def rel(url, base):
    return urllib.parse.unquote(urllib.parse.urlsplit(url[len(base) + 1:]).path) or "index.html"


def host_bytes(path, data):
    """The bytes the host sends for a file of ours."""
    if path.startswith(PACKED_DIRS) and path.endswith(PACKED_TYPES) or path.startswith(PACKED_LIB) and path.endswith(".js") or pack_code.NAME.match(path):
        import brotli
        return len(brotli.compress(data, quality=11))
    return len(gzip.compress(data, 6)) if path.endswith(TEXT) else len(data)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Count:
    """The requests of a browser context, as they end."""

    def __init__(self, context):
        self.rows, self.open, self.most, self.last = [], 0, 0, time.time()
        context.on("request", self.started)
        context.on("requestfinished", lambda r: self.ended(r, True))
        context.on("requestfailed", lambda r: self.ended(r, False))

    def started(self, r):
        if r.url.startswith(("blob:", "data:")):
            return
        self.open += 1
        self.most = max(self.most, self.open)
        self.last = time.time()

    def ended(self, r, came):
        if r.url.startswith(("blob:", "data:")):
            return
        self.open -= 1
        self.last = time.time()
        self.rows.append((r, came))

    def settle(self, page):
        end = time.time() + LONGEST
        while self.open > 0 or time.time() - self.last < QUIET:
            if time.time() > end:
                raise SystemExit(f"still asking after {LONGEST} s: {self.open} open")
            page.wait_for_timeout(200)  # (the events come while the page is waited on)


def visit(browser, base, name):
    """[{url, kind, came, wire}] of one first visit, and the most requests open at once."""
    address, ready = VISITS[name]
    context = browser.new_context(viewport={"width": 1280, "height": 720})
    try:
        count, page = Count(context), context.new_page()
        page.goto(f"{base}/{address}", timeout=180_000)
        page.wait_for_function(ready, timeout=240_000)
        count.settle(page)
        rows = []
        for r, came in count.rows:
            wire = r.sizes()["responseBodySize"] if came else 0
            rows.append({"url": r.url, "kind": kind(r.url, base), "came": came or r.method == "HEAD", "wire": wire})
        return rows, count.most
    finally:
        context.close()


def measure(p, root=ROOT, visits=tuple(VISITS), packed=True):
    """count() of the page with its code in packs, as the host has it, or as modules."""
    was = os.environ.get("TRAM_PACKED")
    os.environ["TRAM_PACKED"] = "1" if packed else "0"  # (tools/serve.py)
    try:
        return count(p, root, visits, pack_code.served(os.path.abspath(root)) if packed else {})
    finally:
        os.environ.pop("TRAM_PACKED") if was is None else os.environ.update(TRAM_PACKED=was)


def count(p, root, visits, made):
    """{visit: {requests, bytes, most, kinds: {kind: [requests, bytes]}, files: [[path or address, kind, bytes]], failed}}; p: Playwright."""
    server = serve.Server(("127.0.0.1", 0), functools.partial(Quiet, directory=root))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base, got = f"http://127.0.0.1:{server.server_port}", {}
    try:
        browser = gpu.launch(p, quiet=True)[0]
        try:
            for name in visits:
                got[name] = visit(browser, base, name)
        finally:
            browser.close()
    finally:
        server.shutdown()
    return {name: summed(rows, most, base, sizes(root, rows, base, made)) for name, (rows, most) in got.items()}


def sizes(root, rows, base, made):
    """{path: the bytes the host sends} of the files of ours among the rows (made: those that are not the disk's)."""
    paths = sorted({rel(r["url"], base) for r in rows if r["came"] and r["url"].startswith(base + "/")})

    def one(path):
        if path in made:
            return path, host_bytes(path, made[path])
        with open(os.path.join(root, path), "rb") as fh:
            return path, host_bytes(path, fh.read())
    there = [p for p in paths if p in made or os.path.isfile(os.path.join(root, p))]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:  # (brotli 11 lets go of the interpreter's lock)
        return dict(pool.map(one, there))


def summed(rows, most, base, size):
    kinds, files = {}, []
    # (a file asked for again without a body is one the browser has; a worker's own script never tells its body's bytes)
    told, seen = {r["url"] for r in rows if r["wire"]}, set()
    for r in rows:
        ours = r["url"].startswith(base + "/")
        name = rel(r["url"], base) if ours else r["url"]
        fresh = r["wire"] or r["url"] not in told | seen
        seen.add(r["url"])
        n = r["wire"] if not ours else size.get(name, 0) if fresh else 0
        k = kinds.setdefault(r["kind"], [0, 0])
        k[0] += 1
        k[1] += n
        files.append([name, r["kind"], n])
    return {"requests": len(rows), "bytes": sum(b for _, b in kinds.values()), "most": most,
            "kinds": dict(sorted(kinds.items(), key=lambda kv: -kv[1][0])), "files": sorted(files),
            "failed": sorted(rel(r["url"], base) if r["url"].startswith(base + "/") else r["url"] for r in rows if not r["came"])}


def beside_tiles(v):
    """A visit's requests without the map's tiles."""
    return v["requests"] - v["kinds"].get(TILES, [0])[0]


def cell(now, before, scale=1):
    """A number, or before -> after where it is another."""
    a, b = (None if x is None else f"{x / scale:,.0f}" for x in (now, before))
    return a if b is None or b == a else f"{b} → {a}"


def table(now, before=None):
    """The lines of a markdown table: a row a kind, and the whole; before -> after where there is a before."""
    out = []
    for name, v in now.items():
        was = (before or {}).get(name)
        old = was or {"requests": None, "bytes": None, "most": None, "kinds": {}}
        kinds = list(dict.fromkeys([*v["kinds"], *old["kinds"]]))
        out += [f"| First visit, {name} | Requests | kB as the host sends them |", "|---|---|---|",
                f"| **all** | {cell(v['requests'], old['requests'])} | {cell(v['bytes'], old['bytes'], 1000)} |"]
        for k in kinds:
            (n, size), (n0, size0) = v["kinds"].get(k, (0, 0)), old["kinds"].get(k, (0, 0) if was else (None, None))
            out.append(f"| {k} | {cell(n, n0)} | {cell(size, size0, 1000)} |")
        out += ["", f"Most open at once: {cell(v['most'], old['most'])}." + (f" Not come: {', '.join(v['failed'])}." if v["failed"] else ""), ""]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=ROOT, help="the checkout whose page is counted (this one)")
    ap.add_argument("--visit", choices=sorted(VISITS), action="append", help="this visit alone")
    ap.add_argument("--modules", action="store_true", help="the plain modules in place of the packs")
    ap.add_argument("--out", help="write what was counted into this file")
    ap.add_argument("--against", help="a file --out wrote: the table says before -> after")
    ap.add_argument("--files", metavar="KIND", help="each file of the kinds whose name begins so")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        got = measure(p, os.path.abspath(a.root), tuple(a.visit or VISITS), not a.modules)
    before = None
    if a.against:
        with open(a.against, encoding="utf-8") as fh:
            before = json.load(fh)
    print("\n".join(table(got, before)))
    if a.files:
        for name, v in got.items():
            print("\n".join(f"{name} {n:>9,} {path}" for path, k, n in v["files"] if k.startswith(a.files)))
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(got, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
