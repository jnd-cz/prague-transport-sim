# SPDX-License-Identifier: AGPL-3.0-or-later
"""One server for every page a tool opens: tools/serve.py's Server, with its queue of 128 waiting connections (#1590).

    python -I tools/test_page_server.py

Python's own servers keep 5 waiting. A page asks for its modules and tiles in one burst, and what the queue does not hold
Windows refuses: the page stops with "Cannot start", and a test that waits for the menu waits to its limit.
And who gets the code in packs under TRAM_PACKED (#1682): the game's page, and what asks on it; no other page.
"""
import ast
import functools
import http.server
import os
from pathlib import Path
import re
import socket
import sys
import threading
import unittest
from unittest import mock
import urllib.request

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import serve  # noqa: E402

PLAIN = {"HTTPServer", "ThreadingHTTPServer", "HTTPSServer", "ThreadingHTTPSServer", "TCPServer", "ThreadingTCPServer"}
# (file: why it has a server of Python's own)
OWN = {"serve.py": "the shared one is made of it",
       "test_headless_server.py": "another program's server, which holds the port serve.py asks for: it has to share it as Python's own do"}


def plain(source):
    """The lines of a tool that name one of Python's own servers: made, made a base of, or imported by name."""
    return sorted({n.lineno for n in ast.walk(ast.parse(source))
                   if isinstance(n, ast.Attribute) and n.attr in PLAIN or isinstance(n, ast.Name) and n.id in PLAIN
                   or isinstance(n, ast.ImportFrom) and any(a.name in PLAIN for a in n.names)})


class OneServer(unittest.TestCase):
    def test_no_tool_has_a_server_of_its_own(self):
        found = {}
        for p in sorted(TOOLS.rglob("*.py")):
            s = p.read_text(encoding="utf-8")
            if any(n in s for n in PLAIN) and (lines := plain(s)):  # (few files are read as code: the rest never name one)
                found[p.relative_to(TOOLS).as_posix()] = lines
        self.assertEqual([f"tools/{f}:{lines[0]}" for f, lines in found.items() if f not in OWN], [],
                         "a server of Python's own keeps 5 connections waiting and Windows refuses the rest (#1590): "
                         "take serve.Server (tools/serve.py), with the tool's own handler")
        self.assertEqual(sorted(OWN), sorted(f for f in found if f in OWN), "OWN names a file that has none any more")

    def test_what_counts_as_one(self):
        for s in ("import http.server\ns = http.server.ThreadingHTTPServer(a, b)", "from http.server import HTTPServer",
                  "import http.server\nclass S(http.server.ThreadingHTTPServer):\n    request_queue_size = 128",
                  "import socketserver as q\nwith q.TCPServer(a, b) as s: pass"):
            self.assertTrue(plain(s), s)
        self.assertEqual(plain("import http.server\nimport serve\n# not a ThreadingHTTPServer(...)\n"
                               "class H(http.server.SimpleHTTPRequestHandler): pass\ns = serve.Server(a, H)"), [])


class Packed(unittest.TestCase):
    def test_who_gets_the_plain_modules(self):
        for asker, want in (("", False), ("/", False), ("/?line=city", False), ("/index.html?line=17", False), ("/tools/bench/u3.js", False), ("/src/pack-game.0123456789.js", False),
                            ("/asset-viewer.html", True), ("/README.md", True), ("/src/assetViewer.js", True), ("/lane-change-test", True)):
            self.assertEqual(serve.plain_page("http://localhost:1" + asker if asker else ""), want, asker)

    def test_the_game_has_its_packs_and_another_page_its_modules(self):
        with mock.patch.dict(os.environ, {"TRAM_PACKED": "1"}), serve.Server(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=serve.ROOT)) as s:
            threading.Thread(target=s.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{s.server_address[1]}"

            def get(path, asker):
                with urllib.request.urlopen(urllib.request.Request(f"{url}/{path}", headers={"Referer": url + asker})) as r:
                    return r.read().decode()
            page = get("", "/reviews.html")
            start = re.search(r"src/pack-start\.\w+\.js", page)[0]
            self.assertIn("pack-game", get(start, "/src/patient.js"))
            self.assertIn("pack-game", get("src/patient.js", "/?line=city"))
            with open(os.path.join(serve.ROOT, "src", "patient.js"), encoding="utf-8", newline="") as fh:
                self.assertEqual(get("src/patient.js", "/asset-viewer.html"), fh.read())
            s.shutdown()


class Queue(unittest.TestCase):
    def test_a_burst_waits_for_a_busy_server(self):
        """The server takes none of them yet: each is connected all the same. (Past a full queue Windows refuses at once,
        Linux leaves the caller to try again after a second.)"""
        server = serve.Server(("127.0.0.1", 0), None)
        self.addCleanup(server.server_close)
        for k in range(100):
            try:
                c = socket.create_connection(server.server_address, timeout=0.9)
            except OSError as e:
                self.fail(f"connection {k + 1} of 100 was not taken: {e!r}")
            self.addCleanup(c.close)


if __name__ == "__main__":
    unittest.main()
