# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the current DTM's public technical infrastructure says stands at the archive's poles (#277): DPP's overhead
line poles by number, the feeder points (`NB`), the section insulators (`ÚD`), and DPP's cables that end at a pole.

    python -P -E tools/ti_supports.py                       # what is held: poles asked, by what the answer says
    python -P -E tools/ti_supports.py --ask --box W,S,E,N --minutes 30   # asks the map service at the poles in the box

The source is the map service "DTM kraje - WMS technická infrastruktura" (CZ-70883858-DTMK-dtm_ti_ver: the public part
of TI, no login; IPR's rules I.8: CC BY 4.0 for map viewing services, datový podklad © IPR Praha). It draws an area
and answers what stands at one point (`GetFeatureInfo`), without geometry: the places are the archive's second-layer
poles (raw/dtmpoints/city.json, tools/city_points.py), each asked once, a second between two requests. The answers are
kept as the service gives them in raw/dtm-ti-wms/supports.json, by the archive's object number: not a snapshot input
yet. A run is the user's to approve (AGENTS.md, Data).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402
import city_signs  # noqa: E402
import geo  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POINTS = os.path.join(ROOT, "raw", "dtmpoints", "city.json")
OUT = os.path.join(ROOT, "raw", "dtm-ti-wms", "supports.json")
URL = "https://isdtmk.dtm-praha-sck.cz/api/wms/v1/dtm_ti_ver/service.svc/get"
SERVICE = "CZ-70883858-DTMK-dtm_ti_ver"
SOURCE = "DTM kraje - WMS technická infrastruktura (veřejná část), datový podklad © IPR Praha (CC BY 4.0)"
LAYERS = "sdil_st_ti_podp_zar,el_ved_trasa"   # the supports; the electric routes (DPP's cables that end at a pole)
ADS = "DTMP_CUR_TMISZNAK_ADS_B"
POLE = 606010
HALF, PIXELS = 10.0, 201   # m round the pole and the picture's side: 0.1 m a pixel, the pole at its middle
OWNER = "Dopravní podnik"


def poles(raw, frame, box=None):
    """The archive's second-layer poles as [(objectid, easting, northing)] in S-JTSK, inside box (w, s, e, n in WGS 84)
    where one is given, in rows of 200 m from the west so that a run that stops has covered one piece."""
    out = []
    for f in raw["features"]:
        if f.get("layer") != ADS or f["attributes"]["ctmtp_kod"] != POLE or "geometry" not in f:
            continue
        lat, lon = f["geometry"]["y"], f["geometry"]["x"]
        if box and not (box[0] <= lon <= box[2] and box[1] <= lat <= box[3]):
            continue
        x, y = frame.xy(lat, lon)
        e, n = frame.to_jtsk(float(x), float(y))
        out.append((f["attributes"]["objectid"], round(float(e), 2), round(float(n), 2)))
    return sorted(out, key=lambda p: (p[1] // 200, p[2], p[0]))


def question(e, n):
    return {"service": "WMS", "version": "1.3.0", "request": "GetFeatureInfo", "layers": LAYERS, "query_layers": LAYERS,
            "styles": "", "crs": "EPSG:5514", "bbox": f"{e - HALF:.2f},{n - HALF:.2f},{e + HALF:.2f},{n + HALF:.2f}",
            "width": PIXELS, "height": PIXELS, "i": PIXELS // 2, "j": PIXELS // 2, "format": "image/png",
            "info_format": "application/json", "feature_count": 20}


def ask_at(todo, held, ask=city_signs.ask, pause=1.0, until=None, log=None, save=None, clock=time.monotonic):
    """Asks at each of `todo` not in `held` (by objectid, as text) and puts the answer's features there with the place:
    {objectid: {e, n, features: [{layer, ...properties}]}}. Stops at `until` (clock); `save(held)` every 100."""
    n = 0
    for oid, e, nn in todo:
        if str(oid) in held:
            continue
        if until is not None and clock() >= until:
            break
        res = ask(question(e, nn), URL)
        if "features" not in res:
            raise SystemExit(f"the map service: {str(res)[:200]}")
        held[str(oid)] = {"e": e, "n": nn, "features": [{"layer": f.get("layerName"), **f.get("properties", {})} for f in res["features"]]}
        n += 1
        if n % 100 == 0:
            if save:
                save(held)
            if log:
                log(f"{n} asked, {len(held)} held")
        if pause:
            time.sleep(pause)
    return n


def what(rec):
    """What an answer says of the pole: 'ÚD', 'NB', 'numbered', 'unnumbered' (DPP's support without a number),
    'other' (a support of another owner or kind alone), 'none'."""
    sup = [f for f in rec["features"] if f.get("layer") == "sdil_st_ti_podp_zar"]
    dpp = [f for f in sup if OWNER in (f.get("nazevvlastnika") or "")]
    for f in dpp:
        d = (f.get("popisobjektu") or "").split(" - ", 1)[-1].strip() if " - " in (f.get("popisobjektu") or "") else ""
        if d.startswith("ÚD"):
            return "ÚD"
        if d.startswith("NB"):
            return "NB"
    if any((f.get("popisobjektu") or "").split(" - ", 1)[-1].strip() and " - " in (f.get("popisobjektu") or "") for f in dpp):
        return "numbered"
    return "unnumbered" if dpp else "other" if sup else "none"


def cables(rec):
    """The kinds of DPP's electric routes at the pole: sorted `typtrasyelektrickesite_t` values."""
    return sorted({f.get("typtrasyelektrickesite_t") or "?" for f in rec["features"]
                   if f.get("layer") == "el_ved_trasa" and OWNER in (f.get("nazevvlastnika") or "")})


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ask", action="store_true", help="ask the map service at the poles not asked yet")
    ap.add_argument("--box", help="W,S,E,N in WGS 84: the poles inside it only")
    ap.add_argument("--minutes", type=float, default=30.0, help="stop asking after this long")
    ap.add_argument("--points", default=POINTS, help="the archive's points (tools/city_points.py's answer)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    held = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as fh:
            held = json.load(fh)["poles"]
    if a.ask:
        with open(a.points, encoding="utf-8") as fh:
            raw = json.load(fh)
        box = tuple(float(v) for v in a.box.split(",")) if a.box else None
        todo = poles(raw, geo.Frame(), box)
        left = sum(str(p[0]) not in held for p in todo)
        print(f"{len(todo)} second-layer poles{' in the box' if box else ''}, {left} not asked yet; asking for {a.minutes:g} min at most", flush=True)

        def save(h):
            os.makedirs(os.path.dirname(OUT), exist_ok=True)
            with replacing(OUT, "w", encoding="utf-8") as fh:
                json.dump({"asked": time.strftime("%Y-%m-%d"), "source": SOURCE, "service": SERVICE, "url": URL, "layers": LAYERS,
                           "points": raw.get("fetched"), "poles": h}, fh, ensure_ascii=False)
        n = ask_at(todo, held, until=time.monotonic() + a.minutes * 60, log=lambda s: print(s, flush=True), save=save)
        save(held)
        print(f"{n} asked now, {len(held)} held -> {os.path.relpath(OUT, ROOT)}", flush=True)
    by, wires = {}, {}
    for rec in held.values():
        k = what(rec)
        by[k] = by.get(k, 0) + 1
        for c in cables(rec) or ["no cable of DPP"]:
            wires.setdefault(k, {}).setdefault(c, 0)
            wires[k][c] += 1
    print(f"{len(held)} poles asked: " + ", ".join(f"{n} {k}" for k, n in sorted(by.items(), key=lambda kv: -kv[1])))
    for k, w in sorted(wires.items(), key=lambda kv: -by[kv[0]]):
        print(f"   {k}: " + ", ".join(f"{n} with {c}" for c, n in sorted(w.items(), key=lambda kv: -kv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
