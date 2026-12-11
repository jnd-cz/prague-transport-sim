# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sources per layer, in fallback order, and the provenance every built file carries (#10).

The one table of what the world is built from: SOURCES (who, licence, the date of the data, the height
datum) and LAYERS (per layer the sources in the order they are used; a feature's fallback level is its
index there, 0 = the preferred source). Decision: docs/decisions/2026-10-30-source-per-layer.md.

A build tool stamps each output file, per list (JSON key) the layer and the count per level:
    out["provenance"] = stamp("city_terrain.py", {"cells": entry("terrain", [n_ipr, n_dmr5g, n_coarse], "cells")})
    out["attribution"] = attribution(out["provenance"])
A list whose features come from several levels gives each feature its level (`fb`, or a parallel `fb`
array for lists of bare coordinates); a list from one level has no per-feature field: its counts say
which. Rules (no data behind them) are sources
too (`rule:…`), so a heuristic's output is never mistaken for data.

Stdlib only (tools run with -I). `python -I tools/sources.py` prints the table with the snapshot's dates.
"""
from dataclasses import dataclass
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# m: a terrain height under this is no ground, in every terrain source the tools read: IPR's raster (ipr_dtm.py), the
# DMR 5G tiles (city_terrain.py) and the coarse grid (build_line.py). 170 m lies well under Prague's lowest point
# (maintainer, #428). IPR's lowest cell is 170.73 m
# (the file's minVal); line 17's 10 m grid holds 57 cells of 163.1-169.8 m at Troja (docs/knowledge.md, #325).
TERRAIN_FLOOR = 170.0


@dataclass(frozen=True)
class Source:
    title: str
    group: str | None  # snapshot group (snapshots/<id>.json) with the files; None: a rule, or not pinned yet
    attribution: str  # for the game's credits line, "what: holder" (grouped by holder); "" for rules
    date: str  # the data's date as far as it is known; "@…" is read from the snapshot (dated())
    date_kind: str  # state (the whole dataset as of), capture (observation years), fetched (no stated date),
    # records (no date of its own: each record says when and where it was said, data/truth.json's `source`)
    datum: str = ""  # height sources: what their heights are


IPR = "datový podklad © IPR Praha (CC BY 4.0)"
SOURCES = {
    # terrain
    "ipr-dtm": Source("IPR Praha digital terrain model, 1 m raster", "ipr-dtm", f"Terrain: {IPR}",
                      "lidar 2023, corrected and resampled 2025-07-10", "capture",
                      "Bpv assumed: the file states none; measured against DMR 5G on every city mesh build (dmr5g.datum_check), IPR asked (#62)"),
    "dmr5g": Source("ČÚZK DMR 5G, 2 m", "dem", "Terrain: ČÚZK DMR 5G (CC BY 4.0)",
                    "lidar 2009-2013, updated since; exported 2026-10-21..23", "capture", "Bpv"),
    # the surface: the terrain with what stands on it (buildings, decks, trees), read where the terrain has nothing (#1052)
    "ipr-dsm": Source("IPR Praha digital surface model, 1 m raster (photogrammetric)", "ipr-dsm",
                      "Surface: datový podklad © IPR Praha (CC BY)", "aerial images of spring 2026 (DSM2026), file of 2026-11-25",
                      "capture", "Baltic 1977 height, as the file's GeoKeys state (S-JTSK / Krovak East North + Baltic 1977 height)"),
    "coarse": Source("the line's 10 m grid of DMR 5G (build_line.py)", "dem", "Terrain: ČÚZK DMR 5G (CC BY 4.0)",
                     "as dmr5g", "capture", "Bpv"),
    # surveyed streets, tracks, points
    "zps": Source("Prague DTM, ZPS street survey (OPL areas, KR 3D lines)", "dtm", f"Streets (DTM Praha): {IPR}",
                  "@zps", "state", "Bpv"),
    "dtm-di": Source("Prague DTM, DI set 7 tram track axes", "dtm-di", f"Tracks (DTM Praha): {IPR}",
                     "@dtm-di", "state", "Bpv"),
    "dtmp-tracks": Source("archived Prague technical map (DTMP), tram track axes", "dtmp-tracks",
                          f"Tracks (archived DTM Praha): {IPR}", "archive closed 2024-07; records changed up to 2024-04-18",
                          "state", "Bpv"),
    "dtmp": Source("archived Prague technical map (DTMP), street lines at the bridges", "dtmp-lines",
                   f"Streets (archived DTM Praha): {IPR}", "archive closed 2024-07; each line keeps its record's date",
                   "state", "Bpv"),
    "dtmpoints": Source("archived Prague technical map (DTMP), surface points", "dtmpoints",
                        f"Street furniture (archived DTM Praha): {IPR}", "state 2024-06-30", "state"),
    "dtm-ti-wms": Source("Prague DTM, technical infrastructure (public part), map service answers", "dtm-ti-wms",
                         f"Overhead line supports (DTM Praha): {IPR}", "asked 2026-12-02 to 2026-12-05", "fetched"),
    # IPR Geoportál layers
    "lod2": Source("IPR Praha 3D buildings (LOD2)", "geoportal", f"3D buildings: {IPR}",
                   "2020 (the layer's alias BD3_2020_mp); fetched 2026-10-21..23, the whole layer 2026-12-05", "state", "Bpv"),
    "mosty3d": Source("IPR Praha 3D bridges (Mosty 3D)", "geoportal", f"3D bridges: {IPR}",
                      "photogrammetry 2001-2008", "capture", "Bpv"),
    "walls": Source("IPR Praha retaining walls", "geoportal", f"Retaining walls: {IPR}", "fetched 2026-11-06", "fetched"),
    "trees": Source("IPR Praha tree register and tree rows", "geoportal", f"Trees: {IPR}", "fetched 2026-11-06", "fetched"),
    "ortho": Source("IPR Praha orthophoto, leaf-off", "ortho", f"Orthophoto: {IPR}", "flight 2026", "capture"),
    # (the same ImageServer, whose own description says the flight's days were 5, 8, 9 and 10 March 2025, read
    # 2026-12-11: which of the two dates holds is asked in PR #1223; the tiles' record keeps the service's words)
    "ortho-tiles": Source("IPR Praha orthophoto, leaf-off: the tiles under the streets tools/lane_marks.py read", "ortho-tiles",
                          f"Orthophoto: {IPR}", "flown 5, 8, 9 and 10 March 2025 (the service's description); fetched 2026-12",
                          "capture"),
    # what each track is laid in, read off a published drawing: the class per stretch is kept, not the drawing (#1112)
    "ipr-scheme": Source("IPR Praha, Standardy tramvajových tratí: the network scheme of track surfaces (pp. 18-19)", "reference",
                         "Track surfaces: IPR Praha, Standardy tramvajových tratí", "the network at 2025-12-31", "state"),
    # TSK's open data on IPR's portal (tools/ipr_layers.py, #556)
    "tsk-parking": Source("TSK Praha, parking sections of the paid zones and reserved stalls", "ipr-layers",
                          "Parking: TSK hl. m. Prahy, Geoportál Praha (CC BY)", "fetched 2026-12-10", "fetched"),
    "tsk-streets": Source("TSK Praha, street sections with their road class", "ipr-layers",
                          "Road classes: TSK hl. m. Prahy, Geoportál Praha (CC BY)", "fetched 2026-12-10", "fetched"),
    # the paint: lane lines read off the orthophoto, the reading kept and not the photo (tools/lane_marks.py, #556)
    "paint": Source("painted lines along the streets, read from IPR Praha's leaf-off orthophoto (tools/lane_marks.py)",
                    "lane-marks", f"Road paint (orthophoto): {IPR}",
                    "flown 5, 8, 9 and 10 March 2025 (the service's description); read 2026-12", "capture"),
    # open data
    "osm": Source("OpenStreetMap, Geofabrik extract", "osm", "Map data: © OpenStreetMap contributors (ODbL)", "@osm", "state"),
    "gtfs": Source("PID GTFS timetable", "gtfs", "Timetable: PID GTFS, data.pid.cz (CC BY 4.0)", "@gtfs", "state"),
    # rules: what a heuristic decided where no source says (knowledge.md, "Heuristics …")
    "rule:assumed": Source("a default value (no data)", None, "", "", ""),
    "rule:parking": Source("parallel parking where the carriageway leaves § 25's widths (tools/carriageway.py estimate)",
                           None, "", "", ""),
    "rule:placement": Source("placement rules (spacing, offsets from tracks and kerbs)", None, "", "", ""),
    "rule:curvature": Source("limits from track curvature and switches", None, "", "", ""),
    "truth": Source("the user's answers and facts (data/truth.json, each with its quote)", None, "", "", "records"),
    "rule:curve": Source("the vertical profile's curve across a held stretch up to 60 m (tools/line_heights.py)", None,
                         "", "", ""),
    "rule:surface": Source("the surveyed surface or terrain under the track plus its style's offset (in the game)",
                           None, "", "", ""),
}

# Each layer's sources, preferred first. Levels not built yet stay in the chain: a file's counts show
# them as 0, so the report says what the layer still falls back to.
LAYERS = {
    "terrain": ("ipr-dtm", "dmr5g", "coarse"),
    "streets": ("zps", "dtmp", "osm"),  # areas and kerbs; OSM: road centre lines with widths
    # where a lane's edges lie (tools/carriageway.py): on the photo's painted lines, by the rules between the
    # survey's kerbs, about OSM's line
    "lanes": ("paint", "zps", "osm"),
    "tracks": ("ortho", "dtm-di", "dtmp-tracks", "osm"),  # centrelines (#20); the orthophoto only where the maintainer took
                                                          # it (truth.json photoTracks, #204); OSM reviewed gaps only
    # top of rail (#197): numeric DI, the archive, the maintainer's reviewed spans, survey plus the style fact, the lidar where
    # nothing else has a height (#202), the curve across a short hold; where none, the game's surface profile
    "heights": ("dtm-di", "dtmp-tracks", "truth", "zps", "ipr-dtm", "rule:curve", "rule:surface"),
    # what a track is laid in where no fact, list, survey or lidar says (tools/track_styles.py `Scheme`, #1112)
    "trackSurface": ("ipr-scheme",),
    "structures": ("zps", "mosty3d", "osm"),  # bridge decks (survey) over the model over OSM tags (#13)
    # the feature layer (#14, tools/features.py): the maintainer's objects, the archive survey's points, the survey's
    # shelter footprints, OSM's nodes of the kinds the survey lacks, rules
    "furniture": ("truth", "dtm-ti-wms", "dtmpoints", "zps", "osm", "rule:placement"),  # (dtm-ti-wms: the overhead
                                                                                       # line's poles, #277)
    "buildings": ("lod2", "osm"),
    "walls": ("zps", "walls", "rule:placement"),
    "trees": ("trees", "osm"),
    "stops": ("osm", "gtfs"),  # platforms and stop positions from OSM, names and lines from the timetable
    "signs": ("truth", "dtmpoints", "osm", "gtfs"),  # where the tram front stops: the maintainer's placed sign, the archive
                                                     # DTM's sign, OSM's stop position (#258)
    "timetable": ("gtfs",),
    "signals": ("osm", "rule:placement"),
    "speeds": ("truth", "osm", "rule:curvature"),  # a posted speed the maintainer saw over OSM's maxspeed (#612)
    "clearances": ("osm", "rule:assumed"),  # OSM maxheight, else the default per kind
    "headroom": ("osm",),  # the clearance posted for the way that runs under a structure with the track (#71)
    "crossings": ("osm",),  # where roads and paths cross the tracks (#24)
    "areas": ("osm",),  # water, green, landuse
    # the carriageway's division (#556, tools/carriageway.py): where cars park at the kerb, and the class that caps a lane
    "parking": ("zps", "tsk-parking", "osm", "rule:parking"),
    "roadclass": ("tsk-streets", "osm"),
}


def _snapshot(root=ROOT):
    sid = open(os.path.join(root, "snapshots", "CURRENT"), encoding="utf-8").read().strip()
    return json.load(open(os.path.join(root, "snapshots", f"{sid}.json"), encoding="utf-8"))


def _files(group, root=ROOT):
    return [f["path"] for g in _snapshot(root)["groups"] if g["name"] == group for f in g["files"]]


def dated(sid, root=ROOT):
    """The source's date; "@…" dates come from the snapshot's files (one place: the files themselves)."""
    d = SOURCES[sid].date
    if not d.startswith("@"):
        return d
    key = d[1:]
    if key == "osm":  # Geofabrik names the extract by its date: czech-republic-YYMMDD.osm.pbf
        ds = sorted(m.group(1) for p in _files("osm", root) if (m := re.search(r"-(\d{6})\.osm\.pbf$", p)))
        return f"state 20{ds[-1][:2]}-{ds[-1][2:4]}-{ds[-1][4:]}" if ds else "unknown"
    if key == "gtfs":
        with zipfile.ZipFile(os.path.join(root, "raw", "PID_GTFS.zip")) as z:
            rows = z.read("feed_info.txt").decode("utf-8-sig").splitlines()
        r = dict(zip(rows[0].split(","), rows[1].split(",")))
        f = lambda v: f"{v[:4]}-{v[4:6]}-{v[6:]}"  # noqa: E731
        return f"feed {f(r['feed_start_date'])}..{f(r['feed_end_date'])}"
    if key == "zps":
        ms = sorted({m.group(1) for p in _files("dtm", root) if (m := re.search(r"_\d{6}_(\d{8})_ZPS_", p))})
        return "state " + ", ".join(f"{m[:4]}-{m[4:6]}-{m[6:]}" for m in ms) if ms else "unknown"
    if key == "dtm-di":
        prov = json.load(open(os.path.join(root, "raw", "dtm-di", "provenance.json"), encoding="utf-8"))
        return "state " + ", ".join(sorted({p["state"][:10] for p in prov["packages"]}))
    raise KeyError(d)


def entry(layer, counts, unit="features", checks=None):
    """One list of a built file: its layer and how many of its features came from each level of the
    layer's chain. `checks`: what the tool measured to trust a source (the terrain datum check), kept
    with the data it vouches for."""
    chain = LAYERS[layer]
    if len(counts) != len(chain):
        raise ValueError(f"{layer}: {len(counts)} counts for the {len(chain)} levels {chain}")
    return {"layer": layer, "levels": list(chain), "count": [int(c) for c in counts], "unit": unit} | (
        {"checks": checks} if checks else {})


def single(layer, source, n, unit="features"):
    """A list of n features that all came from one level of the layer's chain."""
    if source not in LAYERS[layer]:
        raise KeyError(f"{source} is not in the {layer} chain {LAYERS[layer]}")
    return entry(layer, [n if s == source else 0 for s in LAYERS[layer]], unit)


def stamp(tool, lists, prev=None, root=ROOT, facts=None):
    """A built file's provenance: per list (the file's JSON key) its layer, levels and counts, and the
    sources used with their dates. Several tools writing one file (lineN.json) each add their lists
    to the block already there (`prev`). `facts`: per data/truth.json section, the state of each of its facts the tool
    applied over a source (fact_state, #670); kept from `prev` like the lists, and absent while no tool states one."""
    out = {"lists": dict((prev or {}).get("lists", {}))}
    for key, e in lists.items():
        out["lists"][key] = {"tool": tool} | e
    used = []
    for e in out["lists"].values():
        used += [s for s, c in zip(e["levels"], e["count"]) if c and s not in used]
    out["sources"] = {s: {k: v for k, v in (("title", SOURCES[s].title), ("date", dated(s, root)),
                                            ("attribution", SOURCES[s].attribution), ("datum", SOURCES[s].datum)) if v}
                      for s in used}
    stated = dict((prev or {}).get("facts", {}))
    for section, es in (facts or {}).items():
        for e in es:
            if e.get("state") not in FACT_STATES:
                raise ValueError(f"{section} {e.get('id')}: state {e.get('state')!r} is not one of {FACT_STATES}")
        if es:
            stated[section] = {"tool": tool, "facts": sorted(es, key=lambda e: str(e["id"]))}
        else:  # none of the section's facts applies to this file
            stated.pop(section, None)
    if stated:
        out["facts"] = stated
    return out


# The state of a data/truth.json fact the build applies over a source, on every build, so that a correction can be
# retired once the source matches it (#670). A correction holds while the source still differs from it, matches once
# the source gives the fact's value (it can be retired: deleted from truth.json on the maintainer's word, git history
# keeping it), and changed when the source gives neither the value recorded with the fact nor the fact's (look again).
# A confirmation (the maintainer said the source was right) agrees while the source still gives it, and moved once the
# source left it: the fact then holds against the source.
FACT_STATES = ("holds", "matches", "changed", "agrees", "moved")

# The data/truth.json sections whose facts override a source (#670): where their facts are in the file, each fact's
# stable id (its own id, else its place: never an array index), the tool that states them, and which of them the build
# applies where not all (the others, such as a "not grass" answer, only keep a review card away). tools/fact_status.py
# lists a fact of these that no built file states as not stated.
OVERRIDES = {
    "postedSpeeds": (("postedSpeeds",), lambda f: f["id"], "tools/osm_speeds.py"),
    "stopSigns": (("stopSigns", "signs"), lambda f: f"{f['stop']} → {f['towards']}" if f.get("towards")
                  else f"{f['stop']}, from {f.get('from')}", "tools/build_line.py"),
    "switchTips": (("trackSources", "switchTips"), lambda f: f["place"], "tools/di_network.py, through tools/build_line.py"),
    "photoTracks": (("trackSources", "photoTracks"), lambda f: f["place"], "tools/di_network.py, through tools/build_line.py"),
    "steppedAnswers": (("trackSources", "steppedAnswers"), lambda f: f["decision"], "tools/di_network.py, through tools/build_line.py",
                       lambda f: f.get("answer") == "smooth"),
    "structures": (("trackHeights", "structures"), lambda f: f["id"], "tools/import_track_heights.py, through tools/line_heights.py"),
    "surveyGround": (("surveyGround", "places"), lambda f: f"{f['lat']},{f['lon']}", "tools/dtm.py (zps_ground.judge)"),
    "grassReview": (("grassReview", "answers"), lambda f: f["id"], "tools/track_styles.py",
                    lambda f: f.get("answer") == "grass"),
    "features": (("features", "facts"), lambda f: f["id"], "tools/features.py"),
    "trackSurfaceReview": (("trackSurfaceReview", "answers"), lambda f: f["id"], "tools/track_styles.py",
                           lambda f: f.get("answer") in ("setts", "embedded", "panels", "grass")),
}


def overriding(truth, section):
    """The facts of an OVERRIDES section in data/truth.json (as loaded) that the build applies, in file order."""
    v = truth
    for k in OVERRIDES[section][0]:
        v = (v or {}).get(k) if isinstance(v, dict) else None
    applies = OVERRIDES[section][3] if len(OVERRIDES[section]) > 3 else None
    return [f for f in v or [] if applies is None or applies(f)]


def fact_id(section, fact):
    return OVERRIDES[section][1](fact)


def fact_state(fact, recorded, now, same=None, confirms=False, unchanged=None):
    """The state of a fact whose value is `fact`, recorded when the source said `recorded` (None: not recorded), where
    the source now says `now` (None: nothing there). `same(a, b)`: within the kind's tolerance (default: equal);
    `unchanged(a, b)`: the source says what it said when the maintainer answered (default: equal). A correction
    whose source is unchanged holds, even within the tolerance of the fact: the maintainer saw that value and set theirs
    apart (#685: Královka's sign, placed 1.6 m from the DTM's the maintainer judged misplaced); a match is a source
    that moved."""
    same = same or (lambda a, b: a == b)
    unchanged = unchanged or (lambda a, b: a == b)
    if confirms:
        return "agrees" if now is not None and same(now, fact) else "moved"
    if recorded is not None and now is not None and unchanged(now, recorded):
        return "holds"
    if now is not None and same(now, fact):
        return "matches"
    if recorded is None or (now is not None and same(now, recorded)):
        return "holds"
    return "changed"


def attribution(*provs):
    """The credits for the sources the files used, once per holder: "Terrain, Trees: © IPR …"."""
    by = {}
    for p in provs:
        for s in (p or {}).get("sources", {}).values():
            what, _, holder = s.get("attribution", "").partition(": ")
            if holder and what not in by.setdefault(holder, []):
                by[holder].append(what)
    return " ".join(f"{', '.join(w)}: {h}." for h, w in by.items())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for layer, chain in LAYERS.items():
        print(f"{layer:11} " + " -> ".join(chain))
    print()
    for sid, s in SOURCES.items():
        if s.group or s.attribution:
            print(f"{sid:12} {dated(sid)[:60]:60} {s.title}")
