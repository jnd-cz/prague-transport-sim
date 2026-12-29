# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/budovy3d.py and tools/mosty3d.py fetch_layer: a whole I3S layer fetched from a local server, its leaf meshes
only, and a second fetch takes none again.

    python -I tools/test_budovy3d.py
"""
import functools
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import budovy3d  # noqa: E402
import serve  # noqa: E402

# (a layer of 3 nodes on pages of 2: the root with two leaves, one of them on the second page)
FILES = {
    "/layer": {"nodePages": {"nodesPerPage": 2}},
    "/layer/nodepages/0": {"nodes": [{"index": 0, "children": [1, 2], "mesh": {"geometry": {"resource": 0}}},
                                     {"index": 1, "mesh": {"geometry": {"resource": 1}}}]},
    "/layer/nodepages/1": {"nodes": [{"index": 2, "mesh": {"geometry": {"resource": 2}}}]},
    "/layer/nodes/1/geometries/0": b"one",
    "/layer/nodes/2/geometries/0": b"two",
}


class Layer(http.server.BaseHTTPRequestHandler):
    def do_GET(self, asked=None):
        path = self.path.split("?")[0]
        self.server.asked.append(path)
        body = FILES.get(path)
        if body is None:
            self.send_error(404)
            return
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class FetchLayer(unittest.TestCase):
    def test_the_leaves_fetched_once(self):
        server = serve.Server(("127.0.0.1", 0), functools.partial(Layer))
        server.asked = []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as raw:
                url = f"http://127.0.0.1:{server.server_port}/layer"
                self.assertEqual(budovy3d.fetch(raw, url, workers=2), (3, 2, 2, 6))
                self.assertEqual(sorted(os.listdir(raw)), ["g1.bin", "g2.bin", "layer.json", "np0.json", "np1.json"])
                with open(os.path.join(raw, "g2.bin"), "rb") as f:
                    self.assertEqual(f.read(), b"two")
                server.asked.clear()
                self.assertEqual(budovy3d.fetch(raw, url, workers=2), (3, 2, 0, 0))   # (the pages again, no mesh)
                self.assertFalse([p for p in server.asked if "geometries" in p])
        finally:
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
