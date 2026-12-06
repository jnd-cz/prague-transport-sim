# SPDX-License-Identifier: AGPL-3.0-or-later
"""The archive survey's points round every track of the city (#973): what tools/dtm_points.py fetches along one
line's route (street lights, poles, signals, traffic signs, covers: the codes tools/features.py keeps), asked once
for the city's tiles within REACH m of a track (tools/city_tiles.py), as the city's stop signs are
(tools/city_signs.py).

    python -P -E tools/city_points.py            # what is there: the answer's counts, or how many tiles a fetch asks
    python -P -E tools/city_points.py --fetch    # asks the map server: raw/dtmpoints/city.json (a snapshot input)
    python -P -E tools/city_points.py --railway --fetch   # the same round the railway: raw/dtmpoints/rail.json
    python -P -E tools/city_points.py --prague --fetch    # the whole city: raw/dtmpoints/prague.json (#1089)

`--prague`: every point of the kept codes in all of the archive, which is Prague's: the streets away from the tracks,
the parks and the footpaths too (1.13 million points, 2026-12-06), paged by `objectid` (`fetch_all`).

`--railway`: the railway's tracks (OSM's railway=rail, sidings too) and yards (landuse=railway) inside Prague instead of
the trams' (tools/ti_scan.py `railway`, `prague`). The map service of the current TI holds Správa železnic's poles only
on two rebuilt stretches; the archive holds no overhead line poles there either, but the lights on poles, the signals
and the stations' lamps (4 places measured, 2026-12-05, #277).

The source is tools/dtm_points.py's (Archivní DTM Prahy, the state of 30 June 2024, CC BY 4.0, datový podklad © IPR
Praha), a second between two requests, the answers kept raw in WGS 84 and in a line's form ({fetched, features}), so
that tools/features.py --city reads the file in place of the lines' answers together. A fetch is the user's to
approve (AGENTS.md, Data): it is not a step of the rebuild.

Both of the archive's point layers are asked (LAYERS): the second holds as many poles and lights again as the first,
which a line's fetch reads alone (at Trojanova 10 of the 15 poles and 28 of the 50 lights, #58). A point of the second
says so (`layer`), and keeps the angle, the year and the date of change that layer gives. The overhead line's wall
brackets (ALSO, #277) are asked for with the kept codes and wait in the answer: no record is made of them yet.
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
RAIL_OUT = os.path.join(ROOT, "raw", "dtmpoints", "rail.json")
PRAGUE_OUT = os.path.join(ROOT, "raw", "dtmpoints", "prague.json")
LAYERS = city_signs.LAYERS  # (tools/dtm_points.py's layer, and the archive's second)
ALSO = {606031: "wall_bracket"}  # nástěnná konzola - nadzemní vedení: where the overhead wire's rosettes are (maintainer, #277)
FIELDS = ("objectid", "ctmtp_kod", "uhel", "rok", "dat_zmena")  # (of these, what a layer has)
REACH = 60.0   # m from a track: the tiles asked for (a line's boxes reach as far)
PAGE = 2000    # records an answer holds at most


def fields(layer, ask=city_signs.ask):
    """The FIELDS the layer has, by its own description (one request): a field it lacks would refuse every answer."""
    res = ask({"f": "json"}, city_signs.URL.format(layer).rsplit("/", 1)[0])
    if "error" in res:
        raise SystemExit(f"the map server: {res['error']}")
    has = {f["name"] for f in res.get("fields", [])}
    return [n for n in FIELDS if n in has]


def fetch(boxes, ask=city_signs.ask, pause=1.0, log=None, layers=LAYERS):
    """Every point of the kept codes and ALSO in `boxes` (w, s, e, n in WGS 84) from each of `layers`, each once by
    its layer and `objectid`, as the server gives them with the layer's name: [{layer, attributes: {objectid,
    ctmtp_kod, ...}, geometry: {x, y}}], by layer and objectid."""
    feats = {}
    where = "ctmtp_kod IN (" + ",".join(map(str, sorted(set(DTMP) | set(ALSO)))) + ")"
    for layer in layers:
        out = ",".join(fields(layer, ask))
        for i, (w, s, e, n) in enumerate(boxes):
            offset = 0
            while True:
                res = ask({"where": where, "geometry": f"{w},{s},{e},{n}", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
                           "spatialRel": "esriSpatialRelIntersects", "outFields": out, "returnGeometry": "true",
                           "outSR": 4326, "resultOffset": offset, "resultRecordCount": PAGE, "f": "json"},
                          city_signs.URL.format(layer))
                if "error" in res:
                    raise SystemExit(f"the map server: {res['error']}")
                for f in res.get("features", []):
                    feats[(layers.index(layer), f["attributes"]["objectid"])] = {"layer": layer, **f}
                if not res.get("exceededTransferLimit"):
                    break
                offset += PAGE
                if pause:
                    time.sleep(pause)
            if log and (i + 1) % 25 == 0:
                log(f"{layer}: box {i + 1}/{len(boxes)}, {sum(k[0] == layers.index(layer) for k in feats)} points")
            if pause:
                time.sleep(pause)
    return [feats[k] for k in sorted(feats)]


def fetch_all(ask=city_signs.ask, pause=1.0, log=None, layers=LAYERS):
    """Every point of the kept codes and ALSO in the whole of each of `layers` (the archive is Prague's: the city's
    streets, parks and footpaths alike, #1089), as fetch gives them. Paged by `objectid` (the next page starts past the
    last one's highest), so that no offset grows with the layer's million points."""
    feats = []
    codes = "ctmtp_kod IN (" + ",".join(map(str, sorted(set(DTMP) | set(ALSO)))) + ")"
    for layer in layers:
        out = ",".join(fields(layer, ask))
        last, n = -1, 0
        while True:
            res = ask({"where": f"{codes} AND objectid > {last}", "outFields": out, "returnGeometry": "true", "outSR": 4326,
                       "orderByFields": "objectid", "resultRecordCount": PAGE, "f": "json"}, city_signs.URL.format(layer))
            if "error" in res:
                raise SystemExit(f"the map server: {res['error']}")
            page = res.get("features", [])
            feats += [{"layer": layer, **f} for f in page]
            n += 1
            if not page:
                break
            top = max(f["attributes"]["objectid"] for f in page)
            if top <= last:
                raise SystemExit(f"the map server: {layer} answered no point past objectid {last}")
            last = top
            if log and n % 25 == 0:
                log(f"{layer}: page {n}, {sum(f['layer'] == layer for f in feats)} points, objectid {last}")
            if pause:
                time.sleep(pause)
    return sorted(feats, key=lambda f: (layers.index(f["layer"]), f["attributes"]["objectid"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", action="store_true", help="ask the map server and write raw/dtmpoints/city.json")
    ap.add_argument("--railway", action="store_true", help="round the railway instead: raw/dtmpoints/rail.json")
    ap.add_argument("--prague", action="store_true", help="the whole city instead: raw/dtmpoints/prague.json")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    global OUT
    if args.prague:
        OUT = PRAGUE_OUT
        if args.fetch:
            feats = fetch_all(log=print)
            os.makedirs(os.path.dirname(OUT), exist_ok=True)
            with replacing(OUT, "w", encoding="utf-8") as fh:
                json.dump({"fetched": time.strftime("%Y-%m-%d"), "source": city_signs.SOURCE, "layers": list(LAYERS),
                           "graph": "the whole city", "reach": None, "features": feats}, fh, ensure_ascii=False)
            print(f"{len(feats)} points -> {os.path.relpath(OUT, ROOT)}")
            return 0
        g, boxes = {"build": "the whole city"}, None
    elif args.railway:
        import ti_scan
        F = geo.Frame()
        city = ti_scan.prague(F)
        yards, rails = ti_scan.railway(F)
        lines = [r.intersection(city) for r in rails] + [y.intersection(city).boundary for y in yards]
        lines = [q for ln in lines for q in getattr(ln, "geoms", [ln]) if not q.is_empty and q.length > 0]
        g, OUT = {"build": "railway (OSM)"}, RAIL_OUT
        boxes = city_signs.envelopes(lines, F, REACH)
    else:
        with open(track_graph.OUT, encoding="utf-8") as f:
            g = json.load(f)
        boxes = city_signs.envelopes(city_tiles.edges(g), geo.Frame(), REACH)
    asks = f"{len(boxes)} tiles within {REACH:.0f} m of a track, {len(LAYERS)} layers" if boxes is not None else \
        f"the whole of {len(LAYERS)} layers, by pages of {PAGE}"
    if args.fetch:
        print(f"{asks}: over {len(boxes) * len(LAYERS) * 1.5 / 60:.0f} min")
        feats = fetch(boxes, log=print)
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with replacing(OUT, "w", encoding="utf-8") as fh:
            json.dump({"fetched": time.strftime("%Y-%m-%d"), "source": city_signs.SOURCE, "layers": list(LAYERS), "graph": g["build"],
                       "reach": REACH, "features": feats}, fh, ensure_ascii=False)
        print(f"{len(feats)} points -> {os.path.relpath(OUT, ROOT)}")
        return 0
    if not os.path.exists(OUT):
        print(f"no {os.path.relpath(OUT, ROOT)}: --fetch asks the map server for {asks} "
              "(tools/features.py --city reads the lines' answers together meanwhile)")
        return 0
    with open(OUT, encoding="utf-8") as f:
        raw = json.load(f)
    have = raw.get("layers") or [raw.get("layer")]
    print(f"{len(raw['features'])} points fetched {raw['fetched']} (graph {raw.get('graph')})")
    for layer in have:
        kinds = {}
        for f in raw["features"]:
            if f.get("layer", have[0]) == layer:
                k = DTMP.get(f["attributes"]["ctmtp_kod"]) or ALSO.get(f["attributes"]["ctmtp_kod"], "other")
                kinds[k] = kinds.get(k, 0) + 1
        print(f"   {layer}: " + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items(), key=lambda kv: -kv[1])))
    missing = [x for x in LAYERS if x not in have]
    if missing:
        print(f"   not fetched: {', '.join(missing)} and the wall brackets (--fetch asks for {asks})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
