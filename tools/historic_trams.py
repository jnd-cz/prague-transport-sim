# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prague's historic trams drawn alone (#1519): contact sheets by day and night, a viewer, the shapes' cost.

    python -P -E tools/historic_trams.py --out reports/1519/sheets        # every sheet as a JPEG
    python -P -E tools/historic_trams.py --out reports/1519/sheets pair   # this one alone
    python -P -E tools/historic_trams.py --table                          # triangles, draw calls, bytes, sizes, ms
    python -P -E tools/historic_trams.py --serve                          # the viewer page, on a free port; the cars of
                                                                          # docs/research/museum-trams stand in its list too

The page is tools/bench/historic_trams.js: src/historicTrams.js with the game's import map, no line, no city. Its own
server on a free port; pictures by tools/gpu.py's browser, so run them through tools/heavy.py beside other jobs.
"""
import argparse
import base64
import contextlib
import functools
import http.server
import re
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGE = "/historic-trams.html"
BENCH = "/tools/bench/historic_trams.js"


def page_html(script):
    imap = re.search(r'<script type="importmap">.*?</script>', (ROOT / "index.html").read_text(encoding="utf-8"), re.S)[0]
    return f'<!doctype html><meta charset="utf-8"><title>historic trams</title>{imap}<body style="margin:0">{script}'


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] != PAGE:
            return super().do_GET()
        view = f'<script type="module">(await import("{BENCH}")).viewer()</script>'
        body = page_html("" if "?bare" in self.path else view).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


@contextlib.contextmanager
def server():
    with serve.Server(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT))) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{s.server_port}{PAGE}"
        finally:
            s.shutdown()


@contextlib.contextmanager
def bench(p):
    """call(function name, *arguments) of tools/bench/historic_trams.js in a bare page; a page error is raised."""
    with server() as url:
        browser, _ = gpu.launch(p)
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.set_default_timeout(120_000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url + "?bare")

        def call(name, *args):
            out = page.evaluate("async ([b, n, a]) => { const m = await import(b);"
                                " return typeof m[n] === 'function' ? m[n](...a) : Object.keys(m[n]); }", [BENCH, name, list(args)])
            if errors:
                raise RuntimeError("; ".join(errors))
            return out
        try:
            yield call
        finally:
            browser.close()


def jpeg(url):
    return base64.b64decode(url.split(",", 1)[1])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sheets", nargs="*", help="the sheets to draw (all without any)")
    ap.add_argument("--out", type=Path, help="the folder the sheets go to")
    ap.add_argument("--table", action="store_true", help="the shapes' triangles, draw calls, bytes and sizes")
    ap.add_argument("--serve", action="store_true", help="the viewer, until Ctrl+C")
    args = ap.parse_args()
    if args.serve:
        with server() as url:
            print(url, flush=True)
            with contextlib.suppress(KeyboardInterrupt):
                threading.Event().wait()
        return
    with sync_playwright() as p, bench(p) as call:
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            for name in args.sheets or call("SHEETS"):
                data = jpeg(call("sheet", name))
                (args.out / f"{name}.jpg").write_bytes(data)
                print(f"{name}.jpg {len(data) // 1000} kB", flush=True)
        if args.table:
            for id_, r in call("measure")["shapes"].items():
                n, f = r["near"], r["far"]
                size = " x ".join(f"{b - a:.3f}" for a, b in zip(n["body"]["min"], n["body"]["max"]))
                kb = sum(g["bytes"] for g in n.values()) / 1000
                print(f"{id_}: near {r['car']['triangles']:.0f} triangles in {r['car']['draws']} draws (body {n['body']['triangles']:.0f}), "
                      f"far {f['triangles']:.0f} in 1; {kb:.0f} + {f['bytes'] / 1000:.0f} kB; body {size} m; "
                      f"made in {r['ms']['near']:.1f} + {r['ms']['far']:.1f} ms, a car set up in {r['ms']['car']:.1f} ms")


if __name__ == "__main__":
    main()
