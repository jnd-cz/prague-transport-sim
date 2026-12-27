# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's decks laid to their ways, after the rails are solved (#1018): one structure, one surface.

    python -P -E tools/deck_fit.py --line 9      # data/line9.dtm.json, in place
    python -P -E tools/deck_fit.py --city        # data/city.dtm.json

The rails have priority (the maintainer, #1106: "rails have priority, including railway heights when we will implement
them. Deck fit should follow after that"): this step runs after tools/line_heights.py, which writes the solved top of
rail of every edge of the city's track graph (data/city.heights.json), and before what reads the decks with the rails
(tools/line_structures.py, tools/edge_structures.py: where a deck carries a track; tools/street_profile.py: where a
street meets a deck). It runs tools/zps_decks.py `align` on the survey file tools/dtm.py wrote:
- the tracks: every edge of the track graph with its solved heights (a track's deck lies at its rails; a road flush
  beside it on one structure too; a track on a structure with no deck gets one);
- the car roads: the line's `roads`, the city's OSM roads for the city (tools/city_osm.py); a road without a track is
  extruded from its two ends along IPR's surface model;
- the surface model under the same cover as tools/dtm.py reads it (OSM's buildings, the survey's roofs, the tree
  register's crowns), IPR's terrain as the ground;
- the archive's street lines at the bridges (tools/dtmp_lines.py), where the snapshot has them: a deck the fit makes
  takes its carriageway and sidewalks from them (zps_decks `_across`); without them it is its way's band.

**What the survey said stays in the file.** An area whose outline the fit changes keeps the survey build's rings as
`r0` (and `h0`, its holes); a deck the fit makes carries `inv` 2. `zps_decks.unfit` gives the areas back as the survey
build left them: this step starts from that (run twice, it writes the same), and the rails' staging reads the decks
that way (tools/track_decks.py load_decks), so the rails never take a height the decks took from the rails. The
counts go to the file's provenance (`checks.deckFit`).
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
import zps_decks  # noqa: E402
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY = "city"
BUILDINGS = 220.0  # m round the tracks OSM's buildings are read in (tools/dtm.py's)


def tracks(root=ROOT):
    """Every edge of the city's track graph with its solved top of rail: [{"p": points, "z": m every "step" m}], and
    the points of all of them. The heights are of this graph or the step stops: the decks would lie at another's rails."""
    with open(os.path.join(root, "data", "city.graph.json"), encoding="utf-8") as f:
        g = json.load(f)
    with open(os.path.join(root, "data", "city.heights.json"), encoding="utf-8") as f:
        h = json.load(f)
    if h.get("graph") != g["build"]:
        sys.exit(f"data/city.heights.json is of graph {h.get('graph')}, the graph is {g['build']}: tools/line_heights.py first")
    out = []
    for flat, z in zip(g["edges"]["xy"], h["z"]):
        p = (np.cumsum(np.asarray(flat, float).reshape(-1, 2), axis=0) / 1000).tolist()
        out.append({"p": p, "z": [np.nan if v is None else v / 1000 for v in z], "step": float(h["step"])})
    return out


def surface(areas, pts, root=ROOT):
    """IPR's surface model as tools/dtm.py reads it for the decks (under no OSM building, survey roof or tree's crown),
    and IPR's terrain as the ground: (zps_decks.Surface or None where the model is not in the snapshot, ground(x, y))."""
    import shapely
    import zps_ground
    from dtm import tree_crowns
    from geo import Frame
    from ipr_dtm import IprDtm
    F, ipr = Frame(), IprDtm()

    def ground(x, y):
        return ipr.sample(np.asarray(x, float) + F.E0, np.asarray(y, float) + F.N0)
    try:
        from ipr_dsm import IprDsm
        dsm = IprDsm()
    except SystemExit:
        print("deck fit: no surface model (raw/ipr-dsm): the roads keep their decks' own line")
        return None, ground
    lifted = [a for a in areas if a["l"] >= 1 and len(a["r"]) >= 3]
    cover = []
    if lifted:
        xy = np.array([q[:2] for a in lifted for q in a["r"]], float)
        box = (*(xy.min(0) - zps_decks.CROWN - 5), *(xy.max(0) + zps_decks.CROWN + 5))
        cover = [shapely.Polygon(np.asarray(a["r"], float)[:, :2]).buffer(0) for a in areas
                 if a["c"] == "roof" and len(a["r"]) >= 3] + tree_crowns(root, F, box)
    try:
        import osm_local
        if osm_local.available() and len(pts):
            cover += list(zps_ground.osm_covers(osm_local.ways(lambda t: "building" in t, bbox=F.bbox(pts, BUILDINGS)), F))
    except ImportError:
        pass
    # Surface only asks about points. Covers resolves shared boundaries by merging
    # the touching polygons locally, as in the city survey.
    return zps_decks.Surface(dsm, F, cover=zps_ground.Covers(cover) if cover else None, ground=ground), ground


def street_lines(root=ROOT):
    """The archive's street lines at the bridges (tools/dtmp_lines.py, the snapshot's raw/dtmp-lines), None where the
    checkout's snapshot has none: a made deck stays its way's band there."""
    import pathlib

    import dtmp_lines
    raw = pathlib.Path(root) / "raw" / "dtmp-lines"
    return dtmp_lines.lines(raw) if (raw / "provenance.json").exists() else None


def fit(areas, cars, trk, surf, ground, within=None, lines=None):
    """The areas laid to their ways (in place): the survey build's first (zps_decks.unfit), then zps_decks.align; each
    area the fit changed keeps the survey's rings as `r0` / `h0`. within: where the file's survey reaches (align).
    lines: the archive's street lines (street_lines), a made deck's structure across. Returns align's counts, with
    `lines` (how many lines the fit was given: 0 with no archive in the snapshot)."""
    zps_decks.unfit(areas)
    was = [(a["r"], a.get("h")) for a in areas]
    before = [json.dumps([r, h]) for r, h in was]
    out = zps_decks.align(areas, cars, trk, surf, None, ground, within=within, lines=lines)
    out["lines"] = len(lines or [])
    kept = 0
    for a, (r, h), b in zip(areas, was, before):  # (align appends its own decks after the survey's)
        if json.dumps([a["r"], a.get("h")]) != b:
            a["r0"] = json.loads(b)[0]
            if h:
                a["h0"] = json.loads(b)[1]
            kept += 1
    out["areas"] = kept
    return out


def build(line, root=ROOT):
    name = "city" if line == CITY else f"line{line}"
    path = os.path.join(root, "data", f"{name}.dtm.json")
    with open(path, encoding="utf-8") as f:
        D = json.load(f)
    trk = tracks(root)
    if line == CITY:
        import city_osm
        cars = city_osm.city_roads(root)[1]
        pts, within = [q for t in trk for q in t["p"][::10]], None
    else:
        import shapely
        from dtm_packages import CORRIDOR
        with open(os.path.join(root, "data", f"line{line}.json"), encoding="utf-8") as f:
            L = json.load(f)
        cars, pts = L.get("roads") or [], L["path"] + L.get("pathBack", [])
        # (the line's survey reaches its corridor: the packages' cells round its path, tools/dtm_packages.py)
        within = shapely.union_all([shapely.LineString([q[:2] for q in p]).buffer(CORRIDOR)
                                    for p in (L["path"], L.get("pathBack") or []) if len(p) > 1])
    surf, ground = surface(D["areas"], pts, root)
    out = fit(D["areas"], cars, trk, surf, ground, within, street_lines(root))
    D.setdefault("provenance", {}).setdefault("checks", {})["deckFit"] = out
    with replacing(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(D, f, ensure_ascii=False, separators=(",", ":"))
    print(f"deck fit {name}: {out}")
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    line = CITY if "--city" in argv else argv[argv.index("--line") + 1] if "--line" in argv else None
    if line is None:
        sys.exit(__doc__)
    import heavy
    heavy.turn(f"deck_fit {line}")  # (the city's takes 3 min and 2.6 GB; under rebuild.py in its turn)
    build(line)


if __name__ == "__main__":
    main()
