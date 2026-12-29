# SPDX-License-Identifier: AGPL-3.0-or-later
"""The timetable's modern trams drawn alone (#1520): sheets by day and by night, a curve, their figures.

    python -P -E tools/tram_models.py --out reports/1520/sheets          # every type's sheet and the curve's as JPEGs
    python -P -E tools/tram_models.py --out reports/1520/sheets 15T      # one type's
    python -P -E tools/tram_models.py --table                            # triangles, bytes, build and pose times
    python -P -E tools/tram_models.py --serve                            # a server for the page, on a free port

A sheet has the type's right side, left side, the far level, the right side with its doors open, then the quarters and
ends by day and by night. The page is tools/bench/tram_models.js: the modules src/tramShapes.js, src/tramTypes.js and
src/cityTramTypes.js with the game's import map, no line, no city. Its own server on a free port; pictures by
tools/gpu.py's browser, so run them through tools/heavy.py beside other jobs.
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
PAGE = "/tram-models.html"


def page_html():
    imap = re.search(r'<script type="importmap">.*?</script>', (ROOT / "index.html").read_text(encoding="utf-8"), re.S)[0]
    return f'<!doctype html><meta charset="utf-8"><title>tram models</title>{imap}<body style="margin:0">'


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] != PAGE:
            return super().do_GET()
        body = page_html().encode("utf-8")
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
    """call(function name, *arguments) of tools/bench/tram_models.js in a bare page; an error of the page is raised."""
    with server() as url:
        browser, _ = gpu.launch(p)
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.set_default_timeout(120_000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        # (a shader that does not compile is only a console error)
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(url)

        def call(name, *args):
            out = page.evaluate("async ([n, a]) => (await import('/tools/bench/tram_models.js'))[n](...a)", [name, list(args)])
            if errors:
                raise RuntimeError("; ".join(errors)[:3000])
            return out
        try:
            yield call
        finally:
            browser.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("types", nargs="*", help="the types to draw (all without any)")
    ap.add_argument("--out", type=Path, help="the folder the sheets go to")
    ap.add_argument("--radius", type=float, default=20, help="the curve sheet's radius (m)")
    ap.add_argument("--table", action="store_true", help="triangles, bytes, build and pose times")
    ap.add_argument("--serve", action="store_true", help="the page's server, until Ctrl+C")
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
            sheets = [(t, "sheet", t) for t in call("types") if not args.types or t in args.types]
            if not args.types or "curve" in args.types:
                sheets.append(("curve", "curveSheet", args.radius))
            for name, fn, arg in sheets:
                data = base64.b64decode(call(fn, arg).split(",", 1)[1])
                (args.out / f"{name}.jpg").write_bytes(data)
                print(f"{name}.jpg {len(data) // 1000} kB", flush=True)
        if args.table:
            cost = call("poseCost")
            for t, lv in call("measure").items():
                for k, m in lv.items():
                    print(f"{t:4} {k:4} {m['triangles']:5} triangles {m['vertices']:5} vertices {m['bytes'] / 1000:6.1f} kB, "
                          f"built in {m['ms']:.1f} ms (the longest step {m['most']:.1f})")
                print(f"{t:4} pose: {cost[t]['moving']} us a tram moving, {cost[t]['standing']} standing")


if __name__ == "__main__":
    main()
