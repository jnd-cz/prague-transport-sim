# SPDX-License-Identifier: AGPL-3.0-or-later
"""A contributor's folder of street models checked, with a report in Czech and English (#726).

    python -P -E tools/check_package.py FOLDER                      # both languages, on the screen
    python -P -E tools/check_package.py FOLDER --lang cs            # one of them
    python -P -E tools/check_package.py FOLDER --out FILE.txt       # into a file instead (not into the repository)
    python -P -E tools/check_package.py FOLDER --json FILE.json     # what was found, for a script

The check is the asset viewer's (asset-viewer.html, src/packageCheck.js), the one a contributor runs on the same folder: which
files it holds and how large, whether each is what its name says, the licence and the credit, and every model by the
viewer's rules (origin, scale, axis, compression, lights in the file). This tool opens that page without a window and hands
it the folder.

Nothing of the folder is run or opened: its files are read as bytes, given to the page one by one under numbers of this
tool's own server, never under their names, and the page takes them as data. A link in the folder is not followed. The
page may ask only this server and three.js's. Exit code: 0 it can be taken, 1 something has to be put right, 2 no folder.
"""
import argparse
import contextlib
import faulthandler
import json
import os
import re
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
import serve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RULES = json.loads((ROOT / "src" / "packageRules.json").read_text(encoding="utf-8"))
THREE = "https://cdn.jsdelivr.net/npm/three@"
LIMIT = 600  # s for the whole check: a page's promise has none of its own
CHECK = """async ([name, files]) => { const v = window.assetViewer, given = [];
  for (const [i, path, bytes] of files) given.push({ path, file: bytes === null ? new File([], 'x') : await (await fetch(`/given/${i}`)).blob() });
  const result = await v.openFolder(name, given);
  return { result, text: Object.fromEntries(['cs', 'en'].map((l) => [l, v.reportText(result, name, l)])) }; }"""


def files_of(folder):
    """([(path from the folder down, the file)], [links left out]): every plain file under it. A link, to a file or to a
    folder, is named and not followed: it could lead anywhere on this machine."""
    out, links = [], []
    for base, dirs, names in os.walk(folder, followlinks=False):
        here = Path(base)
        links += [here / d for d in dirs if (here / d).is_symlink()]
        dirs[:] = sorted(d for d in dirs if not (here / d).is_symlink())
        for n in sorted(names):
            p = here / n
            if p.is_symlink():
                links.append(p)
            elif p.is_file():
                out.append((p.relative_to(folder).as_posix(), p))
    return out, sorted(p.relative_to(folder).as_posix() for p in links)


@contextlib.contextmanager
def site(given):
    """This checkout on a free port of this machine, and the folder's files as /given/<number>."""
    class Handler(serve.NoCache):
        def do_GET(self):
            m = re.fullmatch(r"/given/(\d+)", self.path)
            if not m:
                return super().do_GET()
            if int(m[1]) >= len(given):
                return self.send_error(404)
            body = given[int(m[1])][1].read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Handler(*a, directory=str(ROOT), **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()


def check(folder, name=None):
    """{ result, text: {cs, en}, links } of a folder (src/packageCheck.js checkFolder; src/packageText.js reportText)."""
    folder = Path(folder)
    given, links = files_of(folder)
    # (over the caps nothing is handed over: the page says so by the numbers alone)
    total, caps = sum(p.stat().st_size for _, p in given), RULES["caps"]
    if len(given) > caps["entries"]:
        raise SystemExit(f"{folder}: {len(given)} files, more than the {caps['entries']} that are looked through")
    if total > caps["archive"]:
        raise SystemExit(f"{folder}: {total} bytes, more than is read into a page ({caps['archive']})")
    with site(given) as origin, sync_playwright() as p:
        browser, _ = gpu.launch(p, quiet=True)
        try:
            page = browser.new_page(viewport={"width": 900, "height": 700})
            page.set_default_timeout(LIMIT * 1000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith((origin + "/", THREE)) and r.request.method == "GET" else r.abort())
            page.goto(origin + "/asset-viewer.html")
            page.wait_for_function("() => window.assetViewer")
            out = page.evaluate(CHECK, [name or folder.resolve().name, [[i, path, f.stat().st_size or None] for i, (path, f) in enumerate(given)]])
        finally:
            browser.close()
    if errors:
        raise RuntimeError("; ".join(errors))
    return {**out, "links": links}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog="More in the file's head.")
    ap.add_argument("folder")
    ap.add_argument("--lang", choices=("cs", "en", "both"), default="both")
    ap.add_argument("--out", help="write the report into this file")
    ap.add_argument("--json", dest="data", help="write what was found into this file")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not os.path.isdir(a.folder):
        print(f"no folder {a.folder}", file=sys.stderr)
        return 2
    faulthandler.dump_traceback_later(LIMIT, exit=True)
    got = check(a.folder)
    faulthandler.cancel_dump_traceback_later()
    text = "\n\n".join(got["text"][k] for k in ("cs", "en") if a.lang in (k, "both"))
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    else:
        print(text)
    if got["links"]:
        print(f"links not followed: {len(got['links'])}", file=sys.stderr)
    if a.data:
        Path(a.data).write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if got["result"]["stops"] else 0


if __name__ == "__main__":
    sys.exit(main())
