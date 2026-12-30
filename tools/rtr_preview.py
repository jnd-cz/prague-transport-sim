# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serve the local vehicle study and opt-in line 17 traffic. See tools/rtr/README.md."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import serve  # noqa: E402

MODELS = ROOT / "tools/rtr/models"
BUILD = "Generate the optional local models first (tools/rtr/README.md)."

OVERLAY = {"/src/carTypes.js": "/tools/rtr/types.js", "/src/cars.js": "/tools/rtr/traffic.js"}


class Preview(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        url = urlsplit(path)
        if url.query != "original":
            path = OVERLAY.get(url.path, path)
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


def server(port):
    return serve.Server(("127.0.0.1", port), partial(Preview, directory=str(ROOT)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8743)
    args = parser.parse_args()
    if not any(MODELS.glob("*.glb")):
        parser.error(BUILD)
    with server(args.port) as httpd:
        print(f"http://127.0.0.1:{httpd.server_port}/tools/rtr/?drive", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
