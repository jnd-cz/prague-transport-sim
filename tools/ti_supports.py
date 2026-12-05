# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the current DTM's public technical infrastructure says stands at the archive's poles (#277): DPP's overhead
line poles by number, the feeder points (`NB`, napájecí bod: DPP's power cable ends at 126 of the 127 asked; maintainer,
#277), the section insulators (`ÚD`), and DPP's cables that end at a pole.

    python -P -E tools/ti_supports.py                       # what is held: poles asked, by what the answer says
    python -P -E tools/ti_supports.py --ask --box W,S,E,N --minutes 30   # asks the map service at the poles in the box
    python -P -E tools/ti_supports.py --gaps                # the track with no archive support near it, by stretch
    python -P -E tools/ti_supports.py --gaps --ask --minutes 90   # reads the service's drawing along those stretches
    python -P -E tools/ti_supports.py --along --ask --minutes 600 # the same along every track

The source is the map service "DTM kraje - WMS technická infrastruktura" (CZ-70883858-DTMK-dtm_ti_ver: the public part
of TI, no login; IPR's rules I.8: CC BY 4.0 for map viewing services, datový podklad © IPR Praha). It draws an area
and answers what stands at one point (`GetFeatureInfo`), without geometry: the places are the archive's second-layer
poles (raw/dtmpoints/city.json, tools/city_points.py), each asked once, a second between two requests. The answers are
kept as the service gives them in raw/dtm-ti-wms/supports.json, by the archive's object number (the snapshot's group
dtm-ti-wms). A run is the user's to approve (AGENTS.md, Data).

**The gaps** (`--gaps`): the archive is of June 2024 and has no point at a support built or recorded since. A stretch of
the city's track (data/city.graph.json) GAP m and more with no archive pole or wall bracket within REACH m of it is a
gap. With `--ask` the service draws its supports layer along each gap (squares of 2 WIN m at 0.2 m a pixel: it draws
supports at fine scales only), every dot of the drawing within REACH m of a track and not at an archive support is
asked as a pole is, and the answers are kept under `gaps` in the same file, by the dot's place.

**Along every track** (`--along`, the maintainer, 2026-12-04: spans are often shorter than the gaps' 60 m, in curves and
depots more supports stand, and a pole moved or added since 2024 beside an archive one leaves no gap): the same drawings
along all of the graph's track, the windows the gaps drew skipped; a dot is asked unless it lies within KNOWN m of an
archive pole the service was asked at (the second layer's) or of a dot asked before. Kept under `gaps` with the rest.
The run of 2026-12-04 (1,392 drawings) found 761 supports more: 669 DPP's poles, 107 other owners' overhead line poles
(the city's and THMP's 92, Správa železnic's 15), 298 hooks on buildings (`hák`, THMP's) and 6 wall brackets. At 8 of
the archive's wall brackets in the centre the service has nothing on any layer within 20 m: its hooks are its own.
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
WALL = 606031              # the archive's wall bracket (tools/city_points.py ALSO)
REACH, GAP = 25.0, 60.0    # m: a track sample's nearest support (a span is up to 35-40 m); a run of track without one
SAMPLE = 5.0               # m between a track's samples
WIN, WIN_PX = 80.0, 800    # m half a drawing's side and its pixels: 0.2 m a pixel, where the service draws supports
DOT_DARK, DOT_MIN = 110, 12   # a support's dot in the drawing: grey under this, this many pixels or more (Veleslavín)
KNOWN = 2.0                # m: a dot this near an archive support is that support
TRACTION = "sloup trakčního vedení"
HOOKS = {"hák", "nástěnná konzola"}   # a support on a building: where a span wire is tied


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


def supports(raw, frame):
    """The archive's poles (both layers) and wall brackets as an (n, 2) array in the city frame."""
    import numpy as np
    pts = [(f["geometry"]["y"], f["geometry"]["x"]) for f in raw["features"]
           if f["attributes"].get("ctmtp_kod") in (POLE, WALL) and "geometry" in f]
    if not pts:
        return np.zeros((0, 2))
    a = np.asarray(pts, float)
    x, y = frame.xy(a[:, 0], a[:, 1])
    return np.column_stack([np.ravel(x), np.ravel(y)])


def gaps(lines, sup, reach=REACH, gap=GAP, step=SAMPLE, covered=None):
    """The stretches of track with no support within `reach` m: [(edge, from, to (m along it), length)], longest first.
    `lines`: the graph's edges as shapely lines; `sup`: the supports' (n, 2) places; covered(points (n, 2)) -> which
    need none (under a roof: tools/pole_review.py)."""
    import numpy as np
    from scipy.spatial import cKDTree
    tree = cKDTree(sup) if len(sup) else None
    out = []
    for e, ln in enumerate(lines):
        n = max(2, int(ln.length / step) + 1)
        s = np.linspace(0.0, ln.length, n)
        p = np.array([(q.x, q.y) for q in (ln.interpolate(v) for v in s)])
        ok = np.isfinite(tree.query(p, distance_upper_bound=reach)[0]) if tree is not None else np.zeros(n, bool)
        if covered is not None:
            ok |= np.asarray(covered(p), bool)
        run = None
        for i in range(n + 1):
            if i < n and not ok[i]:
                run = i if run is None else run
                continue
            if run is not None:
                a, b = s[run], s[i - 1]
                if b - a >= gap:
                    out.append((e, round(float(a), 1), round(float(b), 1), round(float(b - a), 1)))
                run = None
    return sorted(out, key=lambda r: (-r[3], r[0], r[1]))


def windows(stretches, lines, half=WIN):
    """The drawings' centres (city frame) along the stretches: every 1.6 `half` m along each, snapped to a grid of `half`
    m so that the two tracks of a pair share theirs, in the stretches' order."""
    out, seen = [], set()
    for e, a, b, _ in stretches:
        ln = lines[e]
        n = max(1, int((b - a) / (1.6 * half)) + 1)
        for k in range(n + 1):
            q = ln.interpolate(a + (b - a) * k / n)
            key = (round(q.x / half), round(q.y / half))
            if key not in seen:
                seen.add(key)
                out.append((key[0] * half, key[1] * half))
    return out


def drawing(e, n, half=WIN, px=WIN_PX):
    """The GetMap request of the supports layer round S-JTSK (e, n)."""
    return {"service": "WMS", "version": "1.3.0", "request": "GetMap", "layers": "sdil_st_ti_podp_zar", "styles": "",
            "crs": "EPSG:5514", "bbox": f"{e - half:.2f},{n - half:.2f},{e + half:.2f},{n + half:.2f}", "width": px,
            "height": px, "format": "image/png", "transparent": "false"}


def dots(grey, e0, n0, half=WIN, least=None):
    """The support dots of a drawing (a 2-D grey array, rows from the north) as [(e, n)] S-JTSK, (e0, n0) its centre;
    a dot is `least` pixels or more (DOT_MIN)."""
    import numpy as np
    from scipy import ndimage
    px = grey.shape[0]
    lab, _ = ndimage.label(np.asarray(grey) < DOT_DARK)
    out = []
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None or int((lab[sl] == k).sum()) < (least or DOT_MIN):
            continue
        cy, cx = ndimage.center_of_mass(lab[sl] == k)
        cy, cx = cy + sl[0].start, cx + sl[1].start
        out.append((round(e0 - half + (cx + 0.5) / px * 2 * half, 2), round(n0 + half - (cy + 0.5) / px * 2 * half, 2)))
    return out


def get_image(params, url=URL, pause=1.0):
    """The service's drawing as a grey array."""
    import io as _io
    import urllib.parse
    import urllib.request
    import numpy as np
    from PIL import Image
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"User-Agent": "tatra-t3-prague-game/0.1 (ti supports)"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return np.asarray(Image.open(_io.BytesIO(r.read())).convert("L"))
        except Exception as ex:   # (a reset now and then, as the questions had: wait and ask again)
            print(f"  {ex}; retrying", flush=True)
            time.sleep(pause * 5 * (attempt + 1))
    raise SystemExit("the map service does not draw: " + url)


def ask_gaps(wins, frame, lines, sup, held, ask=city_signs.ask, draw=get_image, pause=1.0, until=None, log=None, save=None,
             clock=time.monotonic):
    """Draws each window of `wins` (city frame) not drawn yet, and asks at each dot within REACH m of a track and not at
    an archive support. `held`: {"windows": {"x,y": dots}, "found": {"e,n": {e, n, window, features}}}."""
    import shapely
    from scipy.spatial import cKDTree
    tree, near = shapely.STRtree(lines), cKDTree(sup) if len(sup) else None
    cell = {}   # (the dots asked, by 5 m cell in S-JTSK: the windows overlap, and a dot's centre moves by a pixel)

    def seen(e, nn):
        i, j = int(e // 5), int(nn // 5)
        return any(abs(p[0] - e) <= KNOWN and abs(p[1] - nn) <= KNOWN
                   for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1) for p in cell.get((a, b), ()))
    for r in held["found"].values():
        cell.setdefault((int(r["e"] // 5), int(r["n"] // 5)), []).append((r["e"], r["n"]))
    n = 0
    for x, y in wins:
        key = f"{x:.0f},{y:.0f}"
        if key in held["windows"]:
            continue
        if until is not None and clock() >= until:
            break
        e0, n0 = (float(v) for v in frame.to_jtsk(x, y))
        found = dots(draw(drawing(e0, n0)), e0, n0)
        asked = 0
        for e, nn in found:
            lx, ly = (float(v) for v in frame.from_jtsk(e, nn))
            p = shapely.Point(lx, ly)
            if not tree.query(p, predicate="dwithin", distance=REACH).size:
                continue
            if near is not None and near.query((lx, ly))[0] <= KNOWN:
                continue
            k = f"{e:.1f},{nn:.1f}"
            if k in held["found"] or seen(e, nn):
                continue
            cell.setdefault((int(e // 5), int(nn // 5)), []).append((e, nn))
            res = ask(question(e, nn), URL)
            if "features" not in res:
                raise SystemExit(f"the map service: {str(res)[:200]}")
            held["found"][k] = {"e": e, "n": nn, "window": key,
                                "features": [{"layer": f.get("layerName"), **f.get("properties", {})} for f in res["features"]]}
            asked += 1
            if pause:
                time.sleep(pause)
        held["windows"][key] = len(found)
        n += 1
        if log:
            log(f"window {key}: {len(found)} dots, {asked} asked ({n} drawn, {len(held['found'])} found)")
        if save and n % 10 == 0:
            save()
        if pause:
            time.sleep(pause)
    return n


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
    'traction' (another owner's overhead line pole), 'hook' (a hook or bracket on a building), 'other' (a support of
    another kind alone), 'none'."""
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
    if dpp:
        return "unnumbered"
    kinds = {f.get("podpernezarizeni_t") for f in sup}
    if TRACTION in kinds:   # (another owner's: the city's, THMP's, Správa železnic's; 107 along the track, 2026-12-04)
        return "traction"
    if kinds & HOOKS:       # (a building's: 298 hooks, THMP's, a median 9 m from a track, 2026-12-04)
        return "hook"
    return "other" if sup else "none"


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
    ap.add_argument("--gaps", action="store_true", help="the track with no archive support near it; with --ask, the service's drawing there")
    ap.add_argument("--along", action="store_true", help="as --gaps, along every track")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    held, doc = {}, {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as fh:
            doc = json.load(fh)
        held = doc["poles"]
    if a.gaps or a.along:
        return main_gaps(a, doc)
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
                json.dump({**doc, "asked": time.strftime("%Y-%m-%d"), "source": SOURCE, "service": SERVICE, "url": URL, "layers": LAYERS,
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


def main_gaps(a, doc):
    import city_tiles
    with open(a.points, encoding="utf-8") as fh:
        raw = json.load(fh)
    with open(os.path.join(ROOT, "data", "city.graph.json"), encoding="utf-8") as fh:
        g = json.load(fh)
    F = geo.Frame()
    lines, sup = city_tiles.edges(g), supports(raw, F)
    tot = sum(ln.length for ln in lines)
    held = doc.setdefault("gaps", {"windows": {}, "found": {}})
    if a.along:
        import numpy as np
        st = [(e, 0.0, round(ln.length, 1), round(ln.length, 1)) for e, ln in enumerate(lines) if ln.length > 0]
        asked = [F.from_jtsk(e, n) for _, e, n in poles(raw, F)] + [F.from_jtsk(r["e"], r["n"]) for r in held["found"].values()]
        sup = np.array([(float(x), float(y)) for x, y in asked]).reshape(-1, 2)
        print(f"track {tot / 1000:.1f} km, all of it; {len(sup)} places asked before (the second layer's poles, the dots)", flush=True)
    else:
        st = gaps(lines, sup)
        print(f"{len(sup)} archive supports; track {tot / 1000:.1f} km; {len(st)} stretches of {GAP:.0f} m and more with none within "
              f"{REACH:.0f} m, {sum(r[3] for r in st) / 1000:.1f} km", flush=True)
    wins = windows(st, lines)
    print(f"{len(wins)} drawings of {2 * WIN:.0f} m cover them, {sum(f'{x:.0f},{y:.0f}' not in held['windows'] for x, y in wins)} not drawn yet", flush=True)
    if a.ask:
        def save():
            os.makedirs(os.path.dirname(OUT), exist_ok=True)
            with replacing(OUT, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, ensure_ascii=False)
        n = ask_gaps(wins, F, lines, sup, held, until=time.monotonic() + a.minutes * 60, log=lambda s: print(s, flush=True), save=save)
        save()
        print(f"{n} drawn now; {len(held['windows'])} of {len(wins)} drawn, {len(held['found'])} supports found -> {os.path.relpath(OUT, ROOT)}", flush=True)
    by = {}
    for rec in held["found"].values():
        k = what(rec)
        by[k] = by.get(k, 0) + 1
    print("found in the gaps: " + (", ".join(f"{n} {k}" for k, n in sorted(by.items(), key=lambda kv: -kv[1])) or "none yet"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
