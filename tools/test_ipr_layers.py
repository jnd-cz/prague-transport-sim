# SPDX-License-Identifier: AGPL-3.0-or-later
"""IPR's planning layers fetched whole (tools/ipr_layers.py, #1113): python -I tools/test_ipr_layers.py. No network:
a made-up map server."""
import gzip
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ipr_layers as L  # noqa: E402


class Server:
    """A layer of `n` records, `size` an answer, with its description and its portal item."""

    def __init__(self, n=5, size=2, licence="CC BY"):
        self.ids, self.size, self.licence, self.asked, self.fail_after = list(range(1, n + 1)), size, licence, [], None

    def __call__(self, params, url):
        self.asked.append((url, dict(params)))
        if self.fail_after is not None and sum("where" in p and "returnCountOnly" not in p for _, p in self.asked) > self.fail_after:
            raise SystemExit("the map server did not answer")
        if "/portal/" in url:
            res = {"id": "abc", "licenseInfo": self.licence, "accessInformation": "CZ-1-X", "title": "X"}
        elif url.endswith("/FeatureServer"):
            res = {"serviceItemId": "abc", "maxRecordCount": self.size}
        elif url.endswith("/0"):
            res = {"name": "X", "objectIdField": "objectid", "maxRecordCount": self.size, "geometryType": "esriGeometryPolyline",
                   "fields": [{"name": "objectid"}, {"name": "vyska"}], "editingInfo": {"lastEditDate": 1768867200000}}
        elif params.get("returnCountOnly"):
            res = {"count": len(self.ids)}
        else:
            last = int(params["where"].split(">")[1])
            page = [i for i in self.ids if i > last][:int(params["resultRecordCount"])]
            res = {"features": [{"attributes": {"objectid": i, "vyska": i / 2}, "geometry": {"paths": [[[14.4, 50.0 + i / 1000]]]}}
                                for i in page]}
        return res, json.dumps(res).encode("utf-8")


class Fetch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out, self.parts = os.path.join(self.tmp.name, "raw"), os.path.join(self.tmp.name, "parts")

    def tearDown(self):
        self.tmp.cleanup()

    def fetch(self, srv, name="URK_CUR_URK_SS_PREKPROST_L"):
        e = L.fetch(name, ask=srv, pause=0, out=self.out, parts=self.parts, today="2026-12-07")
        L.record(e, name, self.out)
        return e

    def test_a_layer_comes_whole_by_object_id_with_what_the_server_says_of_it(self):
        srv = Server()
        e = self.fetch(srv)
        self.assertEqual((e["count"], e["features"], e["licence"], e["credit"], e["lastEdit"], e["fetched"]),
                         (5, 5, "CC BY", "CZ-1-X", "2026-01-20", "2026-12-07"))
        wheres = [p["where"] for _, p in srv.asked if "where" in p and "returnCountOnly" not in p]
        self.assertEqual(wheres, ["objectid > -1", "objectid > 2", "objectid > 4", "objectid > 5"])   # (past the last one's highest)
        with gzip.open(os.path.join(self.out, e["file"]), "rt", encoding="utf-8") as f:
            doc = json.load(f)
        self.assertEqual([f["attributes"]["objectid"] for f in doc["features"]], [1, 2, 3, 4, 5])
        self.assertEqual(doc["features"][2]["geometry"], {"paths": [[[14.4, 50.003]]]})   # (as served)
        self.assertEqual(doc["layer"]["name"], "X")
        self.assertEqual(L.held(self.out), {"URK_CUR_URK_SS_PREKPROST_L": e})
        self.assertEqual(os.path.getsize(os.path.join(self.out, e["file"])), e["bytes"])
        self.assertFalse(os.path.exists(os.path.join(self.parts, "URK_CUR_URK_SS_PREKPROST_L")))   # (its pages go once it is whole)

    def test_a_fetch_cut_short_goes_on_where_it_stopped_and_writes_nothing_before(self):
        srv = Server()
        srv.fail_after = 2
        with self.assertRaises(SystemExit):
            self.fetch(srv)
        self.assertFalse(os.path.exists(self.out))
        self.assertEqual(len(L.held_parts(os.path.join(self.parts, "URK_CUR_URK_SS_PREKPROST_L"))), 2)
        again = Server()
        e = self.fetch(again)
        self.assertEqual(e["features"], 5)
        self.assertEqual([p["where"] for _, p in again.asked if "where" in p and "returnCountOnly" not in p],
                         ["objectid > 4", "objectid > 5"])

    def test_a_layer_not_whole_or_changed_under_the_fetch_is_not_written(self):
        class Short(Server):
            def __call__(self, params, url):
                res, raw = super().__call__(params, url)
                if params.get("returnCountOnly"):
                    res = {"count": 6}
                return res, json.dumps(res).encode("utf-8")
        with self.assertRaises(SystemExit) as c:
            self.fetch(Short())
        self.assertIn("the service counts 6", str(c.exception))
        self.assertFalse(os.path.exists(self.out))

        class Grows(Server):
            def __call__(self, params, url):
                if params.get("returnCountOnly") and any("where" in p and "returnCountOnly" not in p for _, p in self.asked):
                    self.ids = list(range(1, 8))
                return super().__call__(params, url)
        with self.assertRaises(SystemExit) as c:
            L.fetch("HM_CUR_HM_HLUKOCHR_BARIERY_L", ask=Grows(), pause=0, out=self.out, parts=self.parts)
        self.assertIn("it changed", str(c.exception))

    def test_the_servers_error_stops_it(self):
        def refuses(params, url):
            return {"error": {"code": 400, "message": "Invalid"}}, b"{}"
        with self.assertRaises(SystemExit) as c:
            L.fetch("HM_CUR_HM_HLUKOCHR_BARIERY_L", ask=refuses, pause=0, out=self.out, parts=self.parts)
        self.assertIn("Invalid", str(c.exception))

    def test_the_same_records_pack_to_the_same_bytes_and_every_layer_has_its_snapshot_group(self):
        feats = [{"attributes": {"objectid": 1, "ulice": "Černokostelecká"}}]
        self.assertEqual(L.packed({"name": "X"}, feats), L.packed({"name": "X"}, feats))
        import snapshot
        g = next(g for g in snapshot.SOURCES if g["name"] == "ipr-layers")
        self.assertIn("raw/ipr-layers/provenance.json", g["globs"])
        self.assertIn("ipr_layers.py --fetch", g["refresh"])


if __name__ == "__main__":
    unittest.main()
