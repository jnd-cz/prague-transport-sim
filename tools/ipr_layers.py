# SPDX-License-Identifier: AGPL-3.0-or-later
"""IPR's planning layers kept whole in the snapshot (#1113; the maintainer, 2026-12-07: store them): what a building
is (its storeys and roof kind, its period), what a place is (its locality's structure type, the built-up area by year)
and what stands along the streets (noise walls with heights, fences by kind). No build reads them yet: #55 and #986
(buildings), #1097 (a place's character), #14 (placed objects).

    python -I tools/ipr_layers.py                    # what is held: raw/ipr-layers/provenance.json against LAYERS
    python -I tools/ipr_layers.py --fetch            # asks the map server for the layers not held yet
    python -I tools/ipr_layers.py --fetch NAME ...   # these layers, again if held (a refresh)

Each is a hosted layer of IPR's portal (HOST/<name>/FeatureServer/0), asked for whole: its own description, its
portal item (the licence is stated there, not on the service), its count, then pages of as many records as the layer
gives at once, by `objectid` (the next page starts past the last one's highest, as tools/city_points.py `fetch_all`),
one request at a time, PAUSE s between two. The geometry comes in WGS 84 (the layers are stored in Web Mercator;
tools/geo.py converts from WGS 84). A page is kept as served in reports/ipr-layers/<name>/ until the layer is whole, so
a fetch cut short goes on where it stopped; a layer whose records are not as many as the service counts, or whose count
changed under the fetch, is not written. A server that refuses or does not answer stops the fetch: run it again later.

raw/ipr-layers/<name>.json.gz: {"layer": the layer's description as served, "features": [every record as served]};
raw/ipr-layers/provenance.json: per layer its address, the portal item's licence and credit, the layer's last edit,
the day asked, the counts, the file's bytes and SHA-256. A fetch is the maintainer's to approve (AGENTS.md, Data).
"""
import argparse
import gzip
import hashlib
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "raw", "ipr-layers")
PARTS = os.path.join(ROOT, "reports", "ipr-layers")
HOST = "https://mp.iprpraha.cz/arcgis/rest/services/Hosted/{}/FeatureServer"
ITEM = "https://mp.iprpraha.cz/portal/sharing/rest/content/items/{}"
AGENT = "tatra-t3-prague-game/0.1 (ipr layers)"
PAUSE = 1.0   # s between two requests
# the layers: what each holds, and the issue it is for
LAYERS = {
    "URK_CUR_URK_SS_PODLAZNOST_P": "storeys (to the cornice, in all, in the roof, in a slope), roof kind and object type per building (#55, #986)",
    "URK_CUR_URK_STARIZASTAVBY_P": "a building's period, twelve from before 1842 to 2011-2020 (#55)",
    "URK_CUR_URK_LOKALITYSTAV_P": "the localities of the present state with their structure type, use and stability (#1097)",
    "URK_CUR_URK_VYVOJZASTAVBY_P": "the built-up area at seven years from 1840 to 2010 (#1097)",
    "HM_CUR_HM_HLUKOCHR_BARIERY_L": "noise walls with their height (#14)",
    "URK_CUR_URK_SS_PREKPROST_L": "fences, noise walls, banks and other barriers to walking, by kind (#14)",
    # TSK's layers on the same portal (the carriageway's division, #556: tools/carriageway.py reads the first two)
    "DOP_CUR_DOP_ZPS_USEKY_P": "TSK's parking sections in the paid zones: a polygon per stretch of kerb with its stall count (#556)",
    "DOP_CUR_DOP_TSK_ULICUSPAKOM_L": "TSK's street sections with their road class, MK I to IV (#556)",
    "DOP_CUR_DOP_ZPS_ZAS_P": "stalls reserved for deliveries (#556)",
    "DOP_CUR_DOP_ZPS_SPEC_P": "stalls reserved for special use (#556)",
    "DOP_CUR_DOP_ZPS_ZTP_SDR_P": "shared stalls for disabled drivers (#556)",
    "DOP_CUR_DOP_ZPS_ZTP_RZ_P": "stalls for disabled drivers by registration plate (#556)",
    "DOP_CUR_DOP_ZPS_ZM_P": "no-parking sections of the paid zones (#556)",
    "DOP_CUR_DOP_CYKLOTRASY_L": "the city's cycle map: painted and protective cycle lanes, bus lanes, contraflow, by line (#556)",
}


def ask(params, url):
    """One answer of the map server as (parsed, the bytes served). It is asked up to four times, longer apart each
    time; a refusal (403, 429) is not asked again."""
    q = url + "?" + urllib.parse.urlencode(params)
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": AGENT}), timeout=180) as r:
                raw = r.read()
            return json.loads(raw.decode("utf-8")), raw
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                raise SystemExit(f"the map server refuses ({e.code}) {url}: wait and run the fetch again later") from e
            print(f"  {e}; asking again", file=sys.stderr)
        except Exception as e:  # noqa: BLE001 (back off and ask again)
            print(f"  {e}; asking again", file=sys.stderr)
        time.sleep(10 * (k + 1))
    raise SystemExit(f"the map server did not answer {url}: run the fetch again later")


def checked(res, what):
    if "error" in res:
        raise SystemExit(f"the map server, {what}: {res['error']}")
    return res


def described(name, ask=ask, pause=PAUSE):
    """(the layer's description, its portal item, its count) as the server gives them: three or four requests."""
    base = HOST.format(name)
    service, _ = ask({"f": "json"}, base)
    checked(service, name)
    time.sleep(pause)
    layer, _ = ask({"f": "json"}, base + "/0")
    checked(layer, name)
    time.sleep(pause)
    item = {}
    if service.get("serviceItemId"):
        item, _ = ask({"f": "json"}, ITEM.format(service["serviceItemId"]))
        checked(item, f"{name}'s portal item")
        time.sleep(pause)
    return layer, item, count(name, ask)


def count(name, ask=ask):
    res, _ = ask({"where": "1=1", "returnCountOnly": "true", "f": "json"}, HOST.format(name) + "/0/query")
    return checked(res, name)["count"]


def held_parts(folder):
    """The pages kept of a fetch cut short, in order: [(path, the page's features)]. One that does not parse (written
    half) and those after it are left out."""
    out = []
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
        if not f.endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, f), "rb") as fh:
                page = json.loads(fh.read().decode("utf-8"))
        except ValueError:
            break
        if "features" not in page:
            break
        out.append((os.path.join(folder, f), page["features"]))
    return out


def pages(name, layer, ask=ask, pause=PAUSE, parts=PARTS, log=None):
    """Every record of the layer, by its object id: the pages kept in `parts`/<name> first, then asked for past their
    last id until an answer is empty."""
    oid, size = layer.get("objectIdField") or "objectid", int(layer.get("maxRecordCount") or 1000)
    folder = os.path.join(parts, name)
    os.makedirs(folder, exist_ok=True)
    feats, n = [], 0
    for _, page in held_parts(folder):
        feats += page
        n += 1
    if n and log:
        log(f"{name}: {n} pages kept, {len(feats)} records; going on")
    last = max((f["attributes"][oid] for f in feats), default=-1)
    while True:
        res, raw = ask({"where": f"{oid} > {last}", "outFields": "*", "returnGeometry": "true", "outSR": 4326,
                        "orderByFields": oid, "resultRecordCount": size, "f": "json"}, HOST.format(name) + "/0/query")
        page = checked(res, name).get("features", [])
        if not page:
            break
        top = max(f["attributes"][oid] for f in page)
        if top <= last:
            raise SystemExit(f"the map server: {name} answered no record past {oid} {last}")
        with replacing(os.path.join(folder, f"{n:05d}.json"), "wb") as fh:
            fh.write(raw)
        feats += page
        last, n = top, n + 1
        if log and n % 10 == 0:
            log(f"{name}: page {n}, {len(feats)} records, {oid} {last}")
        if pause:
            time.sleep(pause)
    return feats


def packed(layer, feats):
    """The layer's file: gzip of {"layer", "features"}, the same bytes for the same records."""
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as z:
        z.write(json.dumps({"layer": layer, "features": feats}, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return buf.getvalue()


def fetch(name, ask=ask, pause=PAUSE, out=OUT, parts=PARTS, log=None, today=None):
    """One layer whole into `out`/<name>.json.gz; its provenance entry. Nothing is written unless every record came."""
    layer, item, n0 = described(name, ask, pause)
    oid = layer.get("objectIdField") or "objectid"
    feats = pages(name, layer, ask, pause, parts, log)
    n1 = count(name, ask)
    ids = {f["attributes"][oid] for f in feats}
    if n0 != n1:
        raise SystemExit(f"{name}: the service counted {n0} records before the fetch and {n1} after: it changed, fetch it again "
                         f"(delete {os.path.relpath(os.path.join(parts, name), ROOT)})")
    if len(ids) != len(feats) or len(feats) != n1:
        raise SystemExit(f"{name}: {len(feats)} records came, {len(ids)} apart, the service counts {n1}: not written")
    data = packed(layer, feats)
    os.makedirs(out, exist_ok=True)
    with replacing(os.path.join(out, name + ".json.gz"), "wb") as fh:
        fh.write(data)
    folder = os.path.join(parts, name)
    for f in os.listdir(folder):   # (the layer is whole: its pages go)
        os.remove(os.path.join(folder, f))
    os.rmdir(folder)
    edit = (layer.get("editingInfo") or {}).get("lastEditDate")
    return {"what": LAYERS.get(name, ""), "url": HOST.format(name) + "/0",
            "item": ITEM.format(item["id"]) if item.get("id") else None,
            "licence": item.get("licenseInfo") or "", "credit": item.get("accessInformation") or "",
            "title": item.get("title") or layer.get("name") or name, "geometry": layer.get("geometryType"),
            "fields": [f["name"] for f in layer.get("fields", [])],
            "lastEdit": time.strftime("%Y-%m-%d", time.gmtime(edit / 1000)) if edit else None,
            "fetched": today or time.strftime("%Y-%m-%d"), "count": n1, "features": len(feats), "outSR": 4326,
            "file": name + ".json.gz", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def provenance(out=OUT):
    p = os.path.join(out, "provenance.json")
    if not os.path.exists(p):
        return {"layers": {}}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def record(entry, name, out=OUT):
    """The layer's entry into `out`/provenance.json, written whole."""
    prov = provenance(out)
    prov["source"] = "IPR Praha, hosted layers of mp.iprpraha.cz (tools/ipr_layers.py)"
    prov["layers"][name] = entry
    prov["layers"] = dict(sorted(prov["layers"].items()))
    with replacing(os.path.join(out, "provenance.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")


def held(out=OUT):
    """{name: its provenance entry} of the layers whose file is there with the recorded bytes."""
    got = {}
    for name, e in provenance(out)["layers"].items():
        p = os.path.join(out, e["file"])
        if os.path.exists(p) and os.path.getsize(p) == e["bytes"]:
            got[name] = e
    return got


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", nargs="*", metavar="NAME", help="ask the map server: the layers not held, or those named")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    got = held()
    if a.fetch is None:
        for name, what in LAYERS.items():
            e = got.get(name)
            print(f"{name}: " + (f"{e['features']} records of {e['fetched']} (edited {e['lastEdit']}), {e['bytes'] / 1e6:.1f} MB, "
                                 f"licence {e['licence']!r}" if e else "not held (--fetch)") + f": {what}")
        return 0
    unknown = [n for n in a.fetch if n not in LAYERS]
    if unknown:
        sys.exit(f"not a layer of LAYERS: {', '.join(unknown)}")
    for name in a.fetch or [n for n in LAYERS if n not in got]:
        t = time.time()
        e = fetch(name, log=lambda m: print("  " + m, flush=True))
        record(e, name)
        print(f"{name}: {e['features']} records, {e['bytes'] / 1e6:.1f} MB, licence {e['licence']!r}, edited {e['lastEdit']}; "
              f"{time.time() - t:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
