# SPDX-License-Identifier: AGPL-3.0-or-later
"""The archive survey's points round every track of the city (#973): what tools/dtm_points.py fetches along one
line's route (street lights, poles, signals, traffic signs, covers: the codes tools/features.py keeps), asked once
for the city's tiles within REACH m of a track (tools/city_tiles.py), as the city's stop signs are
(tools/city_signs.py).

    python -P -E tools/city_points.py            # what is there: the answer's counts, or how many tiles a fetch asks
    python -P -E tools/city_points.py --fetch    # asks the map server: raw/dtmpoints/city.json (a snapshot input)

The source is tools/dtm_points.py's (Archivní DTM Prahy, the state of 30 June 2024, CC BY 4.0, datový podklad © IPR
Praha), a second between two requests, the answers kept raw in WGS 84 and in a line's form ({fetched, features}), so
that tools/features.py --city reads the file in place of the lines' answers together. A fetch is the user's to
approve (AGENTS.md, Data): it is not a step of the rebuild.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import city_signs  # noqa: E402
import city_tiles  # noqa: E402
from features import DTMP  # noqa: E402
import geo  # noqa: E402
import track_graph  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "raw", "dtmpoints", "city.json")
LAYER = "DTMP_CUR_TMISZNAK_B"  # (tools/dtm_points.py's layer)
REACH = 60.0   # m from a track: the tiles asked for (a line's boxes reach as far)
PAGE = 2000    # records an answer holds at most


def fetch(boxes, ask=city_signs.ask, pause=1.0, log=None):
    """Every point of the kept codes in `boxes` (w, s, e, n in WGS 84), each once by its `objectid`, as the server
    gives them: [{attributes: {objectid, ctmtp_kod}, geometry: {x, y}}], sorted by objectid."""
    feats = {}
    where = "ctmtp_kod IN (" + ",".join(map(str, sorted(DTMP))) + ")"
    for i, (w, s, e, n) in enumerate(boxes):
        offset = 0
        while True:
            res = ask({"where": where, "geometry": f"{w},{s},{e},{n}", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
                       "spatialRel": "esriSpatialRelIntersects", "outFields": "objectid,ctmtp_kod", "returnGeometry": "true",
                       "outSR": 4326, "resultOffset": offset, "resultRecordCount": PAGE, "f": "json"},
                      city_signs.URL.format(LAYER))
            if "error" in res:
                raise SystemExit(f"the map server: {res['error']}")
            for f in res.get("features", []):
                feats[f["attributes"]["objectid"]] = f
            if not res.get("exceededTransferLimit"):
                break
            offset += PAGE
            if pause:
                time.sleep(pause)
        if log and (i + 1) % 25 == 0:
            log(f"box {i + 1}/{len(boxes)}, {len(feats)} points")
        if pause:
            time.sleep(pause)
    return [feats[k] for k in sorted(feats)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", action="store_true", help="ask the map server and write raw/dtmpoints/city.json")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    with open(track_graph.OUT, encoding="utf-8") as f:
        g = json.load(f)
    boxes = city_signs.envelopes(city_tiles.edges(g), geo.Frame(), REACH)
    if args.fetch:
        print(f"{len(boxes)} tiles within {REACH:.0f} m of a track: over {len(boxes) * 1.5 / 60:.0f} min")
        feats = fetch(boxes, log=print)
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with replacing(OUT, "w", encoding="utf-8") as fh:
            json.dump({"fetched": time.strftime("%Y-%m-%d"), "source": city_signs.SOURCE, "layer": LAYER, "graph": g["build"],
                       "reach": REACH, "features": feats}, fh, ensure_ascii=False)
        print(f"{len(feats)} points -> {os.path.relpath(OUT, ROOT)}")
        return 0
    if not os.path.exists(OUT):
        print(f"no {os.path.relpath(OUT, ROOT)}: --fetch asks the map server for {len(boxes)} tiles within {REACH:.0f} m of a track "
              "(tools/features.py --city reads the lines' answers together meanwhile)")
        return 0
    with open(OUT, encoding="utf-8") as f:
        raw = json.load(f)
    kinds = {}
    for f in raw["features"]:
        k = DTMP.get(f["attributes"]["ctmtp_kod"], "other")
        kinds[k] = kinds.get(k, 0) + 1
    print(f"{len(raw['features'])} points fetched {raw['fetched']} (graph {raw.get('graph')}): "
          + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items(), key=lambda kv: -kv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
