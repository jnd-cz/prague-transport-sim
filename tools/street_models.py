# SPDX-License-Identifier: AGPL-3.0-or-later
"""The overhead line's supports and the signal heads drawn alone (#1234): contact sheets, a viewer, their cost.

    python -P -E tools/street_models.py --out reports/1234/sheets               # every sheet as a JPEG
    python -P -E tools/street_models.py --out reports/1234/sheets span tram-new  # these alone
    python -P -E tools/street_models.py --cost e-1476_n-2093 e-1483_n-2090      # a tile's supports, today and new
    python -P -E tools/street_models.py --table                                  # the parts' triangles and sizes
    python -P -E tools/street_models.py --serve                                  # the viewer page, on a free port

A sheet has a support or a signal from fixed cameras (front, side, three-quarter, beside a T3, close or from behind, the
far level), a signal also with each aspect lit by day and by night. The page is tools/bench/street_models.js: the
modules src/supportModels.js and src/signalModels.js with the game's import map, no line, no city. Its own server on a
free port; pictures by tools/gpu.py's browser, so run them through tools/heavy.py beside other jobs.
"""
import argparse
import base64
import contextlib
import functools
import http.server
import json
import re
import sys
import threading
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGE = "/street-models.html"


def page_html(script):
    imap = re.search(r'<script type="importmap">.*?</script>', (ROOT / "index.html").read_text(encoding="utf-8"), re.S)[0]
    return f'<!doctype html><meta charset="utf-8"><title>street models</title>{imap}<body style="margin:0">{script}'


class Server(http.server.ThreadingHTTPServer):
    # (the city's page asks for its modules all at once: Windows refuses what the default backlog of 5 does not hold, and
    # the page never opens; tools/serve.py's server has the same 128)
    request_queue_size = 128


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] != PAGE:
            return super().do_GET()
        module = re.sub(r"\W", "", self.path.partition("?")[2]) or "street_models"  # (another tool's page: ?stop_models)
        view = f'<script type="module">(await import("/tools/bench/{module}.js")).viewer()</script>'
        body = page_html("" if module == "bare" else view).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


@contextlib.contextmanager
def server():
    with Server(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT))) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{s.server_port}{PAGE}"
        finally:
            s.shutdown()


@contextlib.contextmanager
def bench(p, module="street_models"):
    """call(function name, *arguments) of tools/bench/MODULE.js in a bare page; a page error is raised."""
    with server() as url:
        browser, _ = gpu.launch(p)
        page = browser.new_page(viewport={"width": 1000, "height": 800})
        page.set_default_timeout(120_000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url + "?bare")

        def call(name, *args):
            out = page.evaluate("async ([f, n, a]) => { const m = await import(`/tools/bench/${f}.js`);"
                                " return typeof m[n] === 'function' ? m[n](...a) : Object.keys(m[n]); }", [module, name, list(args)])
            if errors:
                raise RuntimeError("; ".join(errors))
            return out
        try:
            yield call
        finally:
            browser.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sheets", nargs="*", help="the sheets to draw (all without any)")
    ap.add_argument("--out", type=Path, help="the folder the sheets go to")
    ap.add_argument("--cost", nargs="+", metavar="TILE", help="tiles whose supports are counted, after a junction's heads")
    ap.add_argument("--table", action="store_true", help="the parts' triangles and sizes")
    ap.add_argument("--serve", action="store_true", help="the viewer, until Ctrl+C")
    args = ap.parse_args()
    if args.serve:
        with server() as url:
            print(url, flush=True)
            with contextlib.suppress(KeyboardInterrupt):
                threading.Event().wait()
        return
    failed = []
    with sync_playwright() as p, bench(p) as call:
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            for kind, draw in (("SUPPORTS", "supportSheet"), ("SIGNALS", "signalSheet")):
                for name in call(kind):
                    if args.sheets and name not in args.sheets:
                        continue
                    try:
                        data = base64.b64decode(call(draw, name).split(",", 1)[1])
                    except (Error, RuntimeError) as e:  # (the others are still drawn)
                        failed.append(name)
                        print(f"FAIL {name}: {str(e)[:900]}", flush=True)
                        continue
                    (args.out / f"{name}.jpg").write_bytes(data)
                    print(f"{name}.jpg {len(data) // 1000} kB", flush=True)
        if args.cost:
            print(json.dumps(call("signalCost")), flush=True)
            print(json.dumps(call("refillCost", args.cost)), flush=True)
        for tile in args.cost or []:
            print(json.dumps(call("tileCost", tile)), flush=True)
        if args.table:
            m = call("measure")
            for group in ("supports", "signals"):
                for key, lv in m[group].items():
                    n, f = lv["near"], lv["far"]
                    size = " x ".join(f"{b - a:.3f}" for a, b in zip(n["min"], n["max"]))
                    print(f"{key:24} near {n['triangles']:4} far {f['triangles'] if f else 0:4}  {size} m")
            for key, n in m["lamps"].items():
                print(f"lamp {key:19} {n['triangles']:4}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
