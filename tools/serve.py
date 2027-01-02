# SPDX-License-Identifier: AGPL-3.0-or-later
"""Static dev server with caching disabled (so edited ES modules reload).

    python tools/serve.py 8742          # the project root on http://localhost:8742
    python tools/serve.py 8744 1500     # each response sent no faster than 1500 KB/s (the loading screen
                                        # on a slow connection; from the remote session's serve_nocache.py)
    python tools/serve.py 8742 --lan    # also to the home network (a phone: review mode, #129): only what
                                        # the game loads, read-only apart from review verdicts
                                        # and feedback notes;
                                        # prints the address to open
    python tools/serve.py 8742 --timetables alpha   # a host's timetable archive at timetables/, as that host serves its
                                        # own: this machine's copy of a site's, or a folder (tools/timetable_archive.py,
                                        # #1471). Without it there is none and the page reads the pinned feed.

TRAM_PACKED=1 in the environment: the page as the host has it, its code in a few packs made from the checkout when first
asked for (tools/pack_code.py, #1682), by this and every tool's own server. A module asked for by its name is then the pack's.
"""
import argparse
import datetime
import functools
import http.server
import io
import json
import os
import posixpath
import re
import shutil
import socket
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback  # noqa: E402
import reviews  # noqa: E402


# what --lan serves: the game and its data, not the sources in raw/, .git or the tools' caches
LAN_TOP = {"", "index.html", "README.md", "README.en.md", "src", "lib", "assets", "data", "tools", "reports", "favicon.ico"}


class NoCache(http.server.SimpleHTTPRequestHandler):
    def send_head(self):
        # (the first segment after normalising: /src/../raw/x is raw)
        parts = posixpath.normpath(unquote(self.path.split("?", 1)[0].split("#", 1)[0])).lstrip("/").split("/")
        top = parts[0]
        if top == "timetables" and getattr(self.server, "timetables", None):
            return self.timetable("/".join(parts[1:]))
        if self.server.lan and top not in LAN_TOP:
            self.send_error(404)
            return None
        return super().send_head()

    def timetable(self, name):
        """timetables/<name> of the copy asked for (--timetables): the body for do_GET, None after a 404."""
        import timetable_archive  # (here: a server without a copy needs only what it has beside it)
        got = timetable_archive.read(self.server.timetables, name)
        if not got:
            self.send_error(404)
            return None
        body = open(got[1], "rb") if got[0] == "file" else io.BytesIO(got[1])
        self.send_response(200)
        self.send_header("Content-Type", "application/json" if name.endswith(".json") else "application/octet-stream")
        self.send_header("Content-Length", str(os.path.getsize(got[1]) if got[0] == "file" else len(got[1])))
        self.end_headers()
        return body

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        if self.server.identity:
            self.send_header("X-Tram-Server-Identity", self.server.identity)
        super().end_headers()

    def copyfile(self, source, outputfile):
        rate = self.server.rate
        if not rate:
            return shutil.copyfileobj(source, outputfile)
        chunk = max(1024, int(rate / 10))
        while data := source.read(chunk):
            outputfile.write(data)
            time.sleep(len(data) / rate)

    def do_POST(self):
        """Lint reports from the page: POST /report/<name>.json -> reports/<name>.json (local only).
        Review verdicts (#136): POST /review/<name>.json merges into reports/reviews/<name>.json, also
        from the home network (with the page's X-Review header, which no cross-site form sends)."""
        name = os.path.basename(self.path)
        if self.path.split("?", 1)[0] == "/feedback.php":
            self.feedback()
            return
        if self.path.split("?", 1)[0] == "/submit.php":
            self.submit()
            return
        if self.path.startswith("/review/"):
            n = int(self.headers.get("Content-Length", 0))
            if not self.headers.get("X-Review") or not reviews.NAME.fullmatch(name.removesuffix(".json")) or n > reviews.MAX:
                self.send_error(400)
                return
            try:
                new = json.loads(self.rfile.read(n))
            except ValueError:
                self.send_error(400)
                return
            path = os.path.join(REVIEWS, name)
            with REVIEW_LOCK:
                out = reviews.merge(reviews.load(path), new if isinstance(new, dict) else {})
                reviews.save(path, out)
            body = json.dumps({"ok": True, "items": len(out["items"])}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.server.lan or not self.path.startswith("/report/") or not re.fullmatch(r"[\w.-]+\.json", name):
            self.send_error(404)
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        os.makedirs("reports", exist_ok=True)
        with open(os.path.join("reports", name), "wb") as fh:
            fh.write(body)
        self.send_response(204)
        self.end_headers()

    def submit(self):
        """A vehicle package submitted from the Vehicles... page (#580) as the host's submit.php takes it, into
        <submissions>/local/ (tools/submissions.py DEST, which lists it)."""
        import email
        import email.policy
        import submissions  # (here: a server never posted to needs only feedback.py and reviews.py beside it)
        n = int(self.headers.get("Content-Length", 0))
        cap = submissions.rules()["caps"]["package"] + submissions.MAX_META + 65536
        if not self.headers.get("X-Submit") or n > cap:
            while n > 0:  # (read and dropped, as feedback's)
                n -= len(self.rfile.read(min(n, 1 << 16)) or b"x" * n)
            self.send_error(405 if not self.headers.get("X-Submit") else 413)
            return
        body = self.rfile.read(n)
        head = b"Content-Type: " + self.headers.get("Content-Type", "").encode() + b"\r\n\r\n"
        msg = email.message_from_bytes(head + body, policy=email.policy.HTTP)
        fields = {p.get_param("name", header="content-disposition"): p.get_payload(decode=True)
                  for p in (msg.iter_parts() if msg.is_multipart() else [])}
        code, ans = submissions.take(os.path.join(submissions.DEST, "local"), fields.get("meta"), fields.get("pack"),
                                     sender=self.client_address[0])
        out = json.dumps(ans).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def feedback(self):
        """A player's note (src/report.js, #350) as the host's feedback.php takes it, into
        <feedback>/local/ (tools/feedback.py DEST, which lists it); also from the home network."""
        n = int(self.headers.get("Content-Length", 0))
        if not self.headers.get("X-Feedback"):
            self.send_error(405)
            return
        if n > feedback.MAX_BODY:
            # (read and dropped: a reply before the body is taken aborts the sender's connection)
            while n > 0:
                n -= len(self.rfile.read(min(n, 1 << 16)) or b"x" * n)
            self.send_error(413)
            return
        try:
            rec = json.loads(self.rfile.read(n))
        except ValueError:
            rec = None
        if feedback.invalid(rec):
            self.send_error(400)
            return
        rec["id"] = feedback.new_id()
        rec["received"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        feedback.save(os.path.join(feedback.DEST, "local"), rec)
        body = json.dumps({"ok": True, "id": rec["id"]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


REVIEWS = os.path.join(ROOT, "reports", "reviews")
REVIEW_LOCK = threading.Lock()


def plain_page(asker):
    """Whether who asks for a module has the plain ones, as on the host: a page that is not the game's (the asset viewer, a
    test's own), or one of the plain modules it has. What the game's page and the benches on it ask for is the pack's."""
    path = posixpath.normpath(unquote(asker.split("?", 1)[0].split("#", 1)[0]).split("//", 1)[-1].partition("/")[2])
    if path in (".", "index.html") or path.startswith("src/pack-"):
        return False
    return path.startswith("src/") or not path.endswith((".js", ".mjs"))


def packed_head(self, plain=http.server.SimpleHTTPRequestHandler.send_head):
    """A handler's send_head with the packs, and the page that starts them, in place of its folder's files (TRAM_PACKED)."""
    if os.environ.get("TRAM_PACKED") != "1":
        return plain(self)
    import pack_code  # (here: a server without packs needs only what it has beside it)
    path = posixpath.normpath(unquote(self.path.split("?", 1)[0].split("#", 1)[0])).lstrip("/.") or pack_code.PAGE
    if path != pack_code.PAGE and not pack_code.NAME.match(path) and plain_page(self.headers.get("Referer") or ""):
        return plain(self)
    body = None
    if (path == pack_code.PAGE or path.startswith("src/")) and os.path.isfile(os.path.join(self.directory, "src", "main.js")):
        with PACK_LOCK:  # (made once a folder)
            body = pack_code.served(os.path.abspath(self.directory)).get(path)
    if body is None:
        return plain(self)
    self.send_response(200)
    self.send_header("Content-Type", self.guess_type(path))
    self.send_header("Content-Length", str(len(body)))
    self.end_headers()
    return io.BytesIO(body)


PACK_LOCK = threading.Lock()
http.server.SimpleHTTPRequestHandler.send_head = packed_head  # (for every handler a tool makes for its own server)


class Server(http.server.ThreadingHTTPServer):
    # (every tool's server, with the tool's own handler: tools/test_page_server.py, #1590. The default backlog of 5
    # overflows when a page asks for its tiles or headless.py --jobs loads several pages at once, and on Windows a full
    # backlog refuses the connection: the page then says "Cannot start")
    request_queue_size = 128
    timetables = None  # (the folder of a host's archive served at timetables/, --timetables)
    # POSIX reuse permits restart after TIME_WAIT, not a second active listener. On Windows use
    # exclusive ownership instead: SO_REUSEADDR there can allow two listeners on one port.
    allow_reuse_address = not hasattr(socket, 'SO_EXCLUSIVEADDRUSE')

    def server_bind(self):
        # Windows SO_REUSEADDR can allow two listeners on one port. Never share a dev server's socket.
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('port', type=int, nargs='?', default=8737)
    ap.add_argument('rate', type=float, nargs='?', default=0)
    ap.add_argument('--lan', action='store_true', help='listen on every interface, read-only, the game files only')
    ap.add_argument('--timetables', metavar='SITE|DIR', help="serve this copy of a host's timetable archive at timetables/")
    ap.add_argument('--identity', help=argparse.SUPPRESS)
    ap.add_argument('--ready-file', type=Path, help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.timetables:
        import timetable_archive
        args.timetables = timetable_archive.folder_of(args.timetables)
    ready = {'identity': args.identity, 'pid': os.getpid(), 'root': ROOT}

    def announce(value):
        if args.ready_file:
            tmp = args.ready_file.with_suffix('.part')
            tmp.write_text(json.dumps(value), encoding='utf-8')
            os.replace(tmp, args.ready_file)

    try:
        host = '0.0.0.0' if args.lan else '127.0.0.1'
        server = Server((host, args.port), functools.partial(NoCache, directory=ROOT))
    except OSError as e:
        announce({**ready, 'error': f'cannot bind {host}:{args.port}: {e}'})
        raise SystemExit(str(e)) from e
    server.identity, server.rate, server.lan = args.identity, args.rate * 1024, args.lan
    server.timetables = args.timetables
    if args.lan:
        # (the address other devices reach: the interface that would route outwards; nothing is sent)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.connect(('10.255.255.255', 1))
                ip = s.getsockname()[0]
            except OSError:
                ip = '<this computer>'
        print(f'on the home network: http://{ip}:{server.server_port}/?review (read-only, review verdicts saved)', flush=True)
    # POST reports are relative to this checkout too, independent of the caller's cwd.
    os.chdir(ROOT)
    with server:
        announce({**ready, 'port': server.server_port})
        server.serve_forever()


if __name__ == '__main__':
    main()
