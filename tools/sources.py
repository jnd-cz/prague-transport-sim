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

The licences (#721): each source names its licence (LICENCES: what a published build owes it, and whether built data
from it may be published), and RAW says per snapshot group whether its raw files may be made public. `notice()` writes
the LICENCES.md that goes with the built data (a data release, tools/data_release.py; the site's data/, tools/deploy.py).

Stdlib only (tools run with -I). `python -I tools/sources.py` prints the table with the snapshot's dates, `--licences`
the licence table (Markdown).
"""
from dataclasses import dataclass
import gzip
import hashlib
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
    licence: str = "cc-by-4.0"  # LICENCES' key
    note: str = ""  # what a tool must know before it reads the source (a reading: what its blind re-read found, READINGS)


@dataclass(frozen=True)
class Licence:
    title: str
    url: str
    owes: str  # what the published built data owes it (#721; ODbL 1.0 and CC BY 4.0 cited by their sections)
    built: bool | None  # built data from it may be published: True, False, or None while it waits for the maintainer


# The licences of the sources and what a published build owes each (#721; docs/decisions/2026-12-14-public-data-release.md).
LICENCES = {
    "odbl-1.0": Licence(
        "Open Database License 1.0", "https://opendatacommons.org/licenses/odbl/1-0/",
        "the whole built data under the ODbL (4.4.a): OSM's features are joined, clipped and replaced feature by feature "
        "with the other sources', a Derivative Database, not one kept apart beside them (1.0's Collective Database; the "
        "OSMF's Collective Database Guideline); the licence's address and OSM's notice with the data, and in a file where "
        "users look (4.2.b-d: LICENCES.md in the release and in the site's data/); the game's view, a Produced Work, says "
        "that its data comes from OSM under the ODbL (4.3: the credits line); the whole derived data offered free over the "
        "internet to whoever plays the game (4.6.a: the data release of each alpha tag, 4.4.c); no terms or measures that "
        "restrict it (4.7)", True),
    "cc-by-4.0": Licence(
        "Creative Commons Attribution 4.0 International", "https://creativecommons.org/licenses/by/4.0/",
        "the holder's credit as they ask for it, the licence's address and that the data was changed (3.a.1), in "
        "LICENCES.md and the game's credits line; a database holding a substantial part of it is adapted material (4.b), "
        "and the ODbL over the whole must leave recipients able to give the credit (3.a.4): it does, its notices are kept "
        "intact (ODbL 4.2.c) and it leaves the contents' own rights to them (ODbL 2.4); nothing added restricts it (2.a.5.C)",
        True),
    "cc-by": Licence(
        "Creative Commons Attribution, no version stated (read as 4.0: IPR's rules for providing data, I.8, name CC BY 4.0)",
        "https://creativecommons.org/licenses/by/4.0/", "as CC BY 4.0", True),
    "unstated": Licence(
        "no licence stated", "",
        "as IPR's other data, its credit (maintainer, #721, 2026-12-14): the built data holds only facts read off the "
        "publication (the class of each stretch of track), not the publication, and the review checks and improves them",
        True),
    "private": Licence("for private reference only, no licence cleared", "", "nothing: no built file holds it", False),
    "project": Licence(
        "the project's own: the maintainer's facts (data/truth.json, in the repository) and the tools' rules",
        "https://github.com/jnd-cz/prague-transport-sim", "nothing beyond the built data's own licence", True),
}

# Whether a snapshot group's raw files may be made public as they are (#721): True, False, or None where an answer is
# needed first, and why. Nothing of raw/ is published: a data release holds the built data only.
RAW = {
    "osm": (True, "ODbL: the extract conveyed with OSM's notice and the licence (4.2)"),
    "gtfs": (True, "CC BY 4.0 open data, with PID's credit"),
    "dtm": (True, "CC BY 4.0 open data, served without a login"),
    "dtm-di": (None, "served without a login under IPR's rules I.8 (CC BY 4.0), but its catalogue record says "
                     "openData=false: ask IPR before sharing the packages (docs/decisions/2026-10-27-track-source.md)"),
    "geoportal": (True, "CC BY 4.0 open data"),
    "dem": (True, "ČÚZK's open data, CC BY 4.0"),
    "ipr-dtm": (True, "CC BY 4.0 open data"),
    "ipr-dsm": (True, "CC BY (no version stated) open data"),
    "ipr-layers": (True, "CC BY, as each layer's portal item states"),
    "dtmpoints": (True, "CC BY 4.0, IPR's rules I.8"),
    "dtm-ti-wms": (True, "the answers and drawings of a public map viewing service, CC BY 4.0 by IPR's rules I.8"),
    "dtmp-tracks": (True, "CC BY 4.0, IPR's rules I.8"),
    "dtmp-lines": (True, "CC BY 4.0, IPR's rules I.8"),
    "ortho": (True, "CC BY 4.0 open data"),
    "ortho-tiles": (True, "CC BY 4.0 open data (2.1 GB; kept in the store on the maintainer's word, 2026-12-11)"),
    "lane-marks": (True, "the project's reading of IPR's orthophoto: CC BY 4.0, changed"),
    "support-reading": (True, "the project's reading of IPR's orthophoto: CC BY 4.0, changed"),
    "lamp-reading": (True, "the project's reading of IPR's orthophoto: CC BY 4.0, changed"),
    "lamp-search": (True, "the project's reading of IPR's orthophoto: CC BY 4.0, changed"),
    "bus-stop-reading": (True, "the project's reading of IPR's orthophoto: CC BY 4.0, changed"),
    "railway-reading": (True, "the project's reading of IPR's orthophoto, CC BY 4.0, changed, with OSM's signals, platforms and ways onto them: "
                              "ODbL, with OSM's notice"),
    "proj": (True, "CC BY 4.0, ČÚZK, through PROJ-data"),
    "reference": (False, "manuals, theses, papers, drawings and recordings kept for private reference, no licence "
                         "cleared (raw/reference/SOURCES.md)"),
}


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
                      "capture", "Baltic 1977 height, as the file's GeoKeys state (S-JTSK / Krovak East North + Baltic 1977 height)",
                      licence="cc-by"),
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
    # (the ImageServer's own description names the March 2025 flight; its sheets are the 2026 one's, 7 and 8 April
    # 2026 at 7 cm: tools/lane_marks.py's docstring has the measure)
    "ortho-tiles": Source("IPR Praha orthophoto, leaf-off: the tiles under the streets tools/lane_marks.py read", "ortho-tiles",
                          f"Orthophoto: {IPR}", "flown 7 and 8 April 2026, 7 cm a pixel; fetched 2026-12",
                          "capture"),
    # what each track is laid in, read off a published drawing: the class per stretch is kept, not the drawing (#1112)
    "ipr-scheme": Source("IPR Praha, Standardy tramvajových tratí: the network scheme of track surfaces (pp. 18-19)", "reference",
                         "Track surfaces: IPR Praha, Standardy tramvajových tratí", "the network at 2025-12-31", "state",
                         licence="unstated"),
    # the times and stops of one car's day, read off two published sheets: the facts are kept, not the sheets (#1554)
    "greasing-runs": Source("Dopravní podnik hl. m. Prahy, the two run sheets of the Christmas greasing car 5572", "reference",
                            "Christmas greasing car's run: Dopravní podnik hl. m. Prahy, dpp.cz/vanoce",
                            "sheets of 23 and 25 December 2026, read 2026-12-24", "state", licence="unstated"),
    # TSK's open data on IPR's portal (tools/ipr_layers.py, #556)
    "tsk-parking": Source("TSK Praha, parking sections of the paid zones and reserved stalls", "ipr-layers",
                          "Parking: TSK hl. m. Prahy, Geoportál Praha (CC BY)", "fetched 2026-12-10", "fetched", licence="cc-by"),
    "tsk-streets": Source("TSK Praha, street sections with their road class", "ipr-layers",
                          "Road classes: TSK hl. m. Prahy, Geoportál Praha (CC BY)", "fetched 2026-12-10", "fetched", licence="cc-by"),
    # the paint: lane lines read off the orthophoto, the reading kept and not the photo (tools/lane_marks.py, #556)
    "paint": Source("painted lines along the streets, read from IPR Praha's leaf-off orthophoto (tools/lane_marks.py)",
                    "lane-marks", f"Road paint (orthophoto): {IPR}",
                    "flown 7 and 8 April 2026, 7 cm a pixel; read 2026-12", "capture"),
    # the street lamps, read off both flights (#1542): which of the archive's stand (tools/lamp_reading.py), and those it has not (tools/lamp_search.py).
    # tools/lamp_changes.py is the one that takes lamps away and adds them by these; tools/lamp_wires.py asks the first about lamps over a roadway
    "lamps-read": Source("the street lamps of the city's archive within 150 m of a tram track, looked for one by one in IPR Praha's orthophotos of both "
                         "flights (tools/lamp_reading.py)", "lamp-reading", f"Street lamps read (orthophoto): {IPR}",
                         "flown 7 and 8 April 2026, 7 cm a pixel, and 12 and 13 August 2026; read 2026-12", "capture",
                         note="NOT FIT to build from, by the blind check (PR #1656, 2026-12-31): a lamp gone for one reader only (15 of 19 stand or cannot be "
                              "told), unless the third reader has it gone too (`third`). Fit: a lamp that stands (40 of 41); fit with a caveat: one gone for every reader (71 of 76). Not checked: form, "
                              "height, and the lamps farther than 150 m from a track"),
    "lamps-found": Source("street lamps the city's archive has not, found in IPR Praha's orthophotos of both flights along lit streets within 600 m of a "
                          "tram track (tools/lamp_search.py)", "lamp-search", f"Street lamps found (orthophoto): {IPR}",
                          "flown 7 and 8 April 2026, 7 cm a pixel, and 12 and 13 August 2026; read 2026-12-30 and 31", "capture",
                          note="NOT FIT to build from, by the blind check (PR #1656, 2026-12-31): a find marked `low` (4 of 7 not right) that the last reader did not confirm (`final`). Fit: one marked "
                               "`high` or `medium` (58 of 59). Not checked: form, height, what the search misses"),
    # the bus routes' stops, read off both flights (#1603; the tool, tools/trolleybus_reading.py --bus, and the reading's note come
    # with PR #1604: this entry went ahead of them so that a snapshot can pin the files). No layer reads them yet. A tool that
    # does takes each record through unfit() below: the blind re-read (PR #1628) found two things in them not fit to build from
    "bus-stops-read": Source("the bus routes' stops (how the bus stands, the bay, the kerb, the stop's paint, shelters, the sign post, a bus "
                             "lane before and after), read from IPR Praha's orthophotos of both flights (tools/trolleybus_reading.py --bus)",
                             "bus-stop-reading", f"Bus stops read (orthophoto): {IPR}",
                             "flown 7 and 8 April 2026, 7 cm a pixel, and 12 and 13 August 2026; read 2026-12-28 and 29", "capture",
                             note="NOT FIT to build from, by the blind re-read of 100 stops (PR #1628, 2026-12-29): a sign post read `low` "
                                  "(the same post at 14 of 19) and a bus lane's `yes` (right at 1 of 4 before the stop). unfit() names them "
                                  "per record. Fit: how the bus stands, a bay or an island, the paint, a shelter read and its length, a post "
                                  "read `high` or `medium`. Weak: no shelter read (4 of 49 have one), a bus lane's `no` (OSM has a lane at 7 of "
                                  "the 100, the reading at 5), no change between the flights (3 of 6 missed). Not read again: the kerb's line "
                                  "and the bay's ends. docs/research/bus-stop-reading-2026-12.md (#1604)"),
    # the railways read the same way (#1619; the tools and the note come with PR #1621, this entry went ahead of them so that a snapshot can
    # pin the files). No layer reads them yet. A tool that does takes each record through unfit() below
    "railways-read": Source("the railways (platforms, tracks with their sleepers, the contact wire's supports, level crossings, signals' feet, yellow "
                            "plates between the rails, fouling point markers), read from IPR Praha's orthophotos of both flights "
                            "(tools/railway_reading.py, tools/railway_marks.py)",
                            "railway-reading", f"Railways read (orthophoto): {IPR}; signals and ways onto platforms: © OpenStreetMap contributors (ODbL)",
                            "flown 7 and 8 April 2026, 7 cm a pixel, and 12 and 13 August 2026; read 2026-12-29", "capture", licence="odbl-1.0",
                            note="NOT FIT to build from on the first reader's word, by the blind re-read of 180 pictures and 144 turnouts (PR #1621, 2026-12-30): "
                                 "a dwarf signal (the same foot at 11 of 34), a signal read `low` (23 of 35), sleepers read `low` (108 of 175), a yellow "
                                 "plate only one flight shows (15 of 19, the rest trains' roofs) and a way onto a platform the reader alone has. Later "
                                 "readers and OSM (2026-12-31) settled 264 of the 412 signals, 240 of the 479 plates and, with a caveat (84 %), 1,049 of the "
                                 "1,828 sleepers, and found 30 plates of both flights to be none: settled() puts that on the records, unfit() names what is "
                                 "left. Fit: platforms, supports, signals on masts and gantries, the wire, sleepers read `high` or `medium`, "
                                 "crossings, plates of both flights, fouling point markers. Weak: how many tracks a yard's row or a crossing has, wood "
                                 "read `medium` (71 of 83), plates missed (10 of 60), `low` supports in yards (9 of 12). Ways onto a platform are "
                                 "OSM's. docs/research/railway-reading-2026-12.md"),
    # open data
    "osm": Source("OpenStreetMap, Geofabrik extract", "osm", "Map data: © OpenStreetMap contributors (ODbL)", "@osm", "state",
                  licence="odbl-1.0"),
    "gtfs": Source("PID GTFS timetable", "gtfs", "Timetable: PID GTFS, data.pid.cz (CC BY 4.0)", "@gtfs", "state"),
    # rules: what a heuristic decided where no source says (knowledge.md, "Heuristics …")
    "rule:assumed": Source("a default value (no data)", None, "", "", "", licence="project"),
    "rule:parking": Source("parallel parking where the carriageway leaves § 25's widths (tools/carriageway.py estimate)",
                           None, "", "", "", licence="project"),
    "rule:placement": Source("placement rules (spacing, offsets from tracks and kerbs)", None, "", "", "", licence="project"),
    "rule:curvature": Source("limits from track curvature and switches", None, "", "", "", licence="project"),
    "truth": Source("the user's answers and facts (data/truth.json, each with its quote)", None, "", "", "records",
                    licence="project"),
    "rule:curve": Source("the vertical profile's curve across a held stretch up to 60 m (tools/line_heights.py)", None,
                         "", "", "", licence="project"),
    "rule:surface": Source("the surveyed surface or terrain under the track plus its style's offset (in the game)",
                           None, "", "", "", licence="project"),
}

# The project's own readings that were read again blind before any use (AGENTS.md: calibrate by case against independent evidence), each held
# to the files it was handed over as (tools/test_sources.py): `files` {path: (bytes, SHA-256)} as the snapshot pins them; `pack` the hand-over in
# the store's hand-off folder and the file here that it is, byte for byte (`later` the same of later readers); `awaits` the files a coming
# snapshot pins, registered ahead of it; `checked` where the re-read and the decision on it are written;
# `unfit` {field of a record: (whether this record's value is one a build leaves out, why)}. A tool reads a record through unfit(), so that what
# is not fit reaches no build unawares; it may still show such a value as a guess, never build from it alone. `earlier` {path: SHA-256}: the files
# of an earlier reading that the snapshot pins until these take their place.
READINGS = {
    "lamps-read": {
        "files": {"raw/lamp-reading/lamps.json.gz": (1030439, "afae20157494172011e8ae250b3fc16372a0926fa03ace9c2510e675cf3e95ed"),
                  "raw/lamp-reading/readers.json.gz": (3034286, "4587f9a9b6318e6fcf9a5844b292640c7973e7cd7fba0f81bf5618644d71db67")},
        "earlier": {"raw/lamp-reading/lamps.json.gz": "5a5f155add29b41512810d50244d9c9ffea3a440dcb65929b8f1a6d0914613a4",
                    "raw/lamp-reading/readers.json.gz": "0c00f64750d0f48fcb59e46ae6d881959238ee8a386e025cb0ec17ff809973f3"},
        "pack": ("lamp-reading-laptop-2026-12-31f.json.gz", "raw/lamp-reading/readers.json.gz"),
        "checked": "PR #1656: 254 places of both readings judged again blind on 2026-12-31; the maintainer's decision of the same day (PR #1624): lamps gone for "
                   "every reader are removed where the place is open to the sky and no main street goes dark; the 406 gone for one of two had a third reader the same day "
                   "(228 gone, 34 stand, the rest untold: a row's `third`)",
        "unfit": {
            "stands": (lambda r: r.get("stands") == "none" and r.get("third") != "gone" and (len(r["readers"]) < 2 or set(r["readers"]) != {"none"}),
                       "gone for one reader only: the check has 15 of 19 such lamps standing or in doubt"),
        },
    },
    "lamps-found": {
        "files": {"raw/lamp-search/found.json.gz": (267583, "2f4e8694a69558966bf8f735d5b73fdcdfa678525b8892ac8b539e96be75ea52"),
                  "raw/lamp-search/readers.json.gz": (821328, "d8f04f3c144047d0a745eb78034337919cc69d2f548b14cc90fd69741f3311ef")},
        "pack": ("lamp-search-laptop-2026-12-31d.json.gz", "raw/lamp-search/readers.json.gz"),
        "checked": "PR #1656: 66 finds judged again blind on 2026-12-31; the maintainer's decision of the same day (PR #1624): those marked `high` or `medium` "
                   "are built; the 563 marked `low` had one more blind reader the same day (373 lamps, 357 of them built: a row's `final`)",
        "unfit": {
            "sure": (lambda r: r.get("sure") == "low" and r.get("final") != "lamp", "a find marked `low`, no last reader's lamp: the check has 4 of 7 not right"),
        },
    },
    "bus-stops-read": {
        "files": {"raw/bus-stop-reading/readings.json.gz": (604053, "31aa452c6cfa9602b0bfdb209392ee92efbeb346922029f6a5b1e295c4674207"),
                  "raw/bus-stop-reading/readers.json.gz": (1270466, "9c9bbd6f7a4fffe1455478be259d42fd30b157307650ab18c6e5861b296bc916")},
        "pack": ("bus-stop-reading-laptop-2026-12-29a.json.gz", "raw/bus-stop-reading/readers.json.gz"),
        "checked": "PR #1628: 100 stops read again blind, seed 20261229; the maintainer's decision of 2026-12-29 on it (PR #1604): a build may "
                   "use the fields as the re-read's table says, a `low` post and a bus lane's `yes` left out; the `low` posts are not read "
                   "again; the pictures with a bus lane's `yes` are looked at again only when a build is to draw bus lanes",
        "unfit": {
            "sign": (lambda r: bool(r.get("sign")) and r["sign"][-1] == "low",
                     "a post read `low` is a guess: the blind reader had the same post within 1.5 m at 14 of 19 (74 %, the limit is 80 %); "
                     "the city's archive map has it within 1.5 m at 22 of 37"),
            "buslane": (lambda r: "yes" in (r.get("buslane") or ()),
                        "a bus lane's `yes` does not stand alone: the blind reader agreed at 1 of 4 before the stop and 3 of 4 after it; "
                        "a cycle strip or the stop's own strip is taken for one"),
        },
    },
    # (a record is one of any of its lists: `rows`, `supports`, `signals`, `plates`, `platforms` ...; a signal alone has `faces`, a plate `flights`.
    # `settled`, `osm` and `seen` are the later readers' and OSM's word, put on it by settled(); a record without them is judged by the first reading alone)
    "railways-read": {
        "files": {"raw/railway-reading/readings.json.gz": (492026, "0fee74e26316aa0bd9661c4b581a032505470bc8084d8887ee0f81810bdfac6d"),
                  "raw/railway-reading/readers.json.gz": (1018246, "573adf475eae2591762e4eb22e2685ae34719d8c266f7d2b32592f5f3df163c5"),
                  "raw/railway-reading/settled.json.gz": (5969, "29218e27a9d700d83969d68dc091fb67761fc49b4a38bb9097f3062003168948"),
                  "raw/railway-reading/second-readers.json.gz": (284470, "b5218f9b001cfd0f5b4827e54c1eacbc6a68b49bc055611a2b7c9004b9f8e251")},
        "awaits": {"raw/railway-reading/settled.json.gz", "raw/railway-reading/second-readers.json.gz"},
        "pack": ("railway-reading-laptop-2026-12-29a.json.gz", "raw/railway-reading/readers.json.gz"),
        "later": ("railway-reading-second-laptop-2026-12-31a.json.gz", "raw/railway-reading/second-readers.json.gz"),
        "checked": "PR #1621: 180 pictures and 144 turnouts read again blind on 2026-12-30, seed 1463476039, against a bar posted before "
                   "(fit from 90 %, with a caveat from 80 %); 97 later readers on 2026-12-31 and OSM's signals on what was not fit, taken in on "
                   "the maintainer's word of that day",
        "unfit": {
            "bed": (lambda r: isinstance(r.get("tracks"), list) and any(
                        t[-1] == "low" and not (r.get("settled") and r["settled"][i] is True) for i, t in enumerate(r["tracks"])),
                    "what a track lies on, where its last word is `low` and no second reader says the same: the blind reader had the same sleepers at "
                    "108 of 175 (62 %), a third what two agree on at 218 of 261 (84 %); the row's other tracks and every track's place are fit"),
            "signal": (lambda r: "faces" in r and (r["k"] == "dwarf" or r["sure"] == "low") and r.get("osm") is not True,
                       "a dwarf's foot (the same at 11 of 34) or a signal read `low` (23 of 35) with no signal of OSM's within 4 m, which 3 to 5 in 100 "
                       "have by chance; OSM's signal itself, its name and direction stand"),
            "plate": (lambda r: "flights" in r and (r.get("seen") is False or r["flights"] != "both" and r.get("seen") is not True),
                      "a plate only one flight shows and no reader confirms, or one no reader sees at all: wagon loads, engines' roofs, a glinting rail"),
            "access_read_alone": (lambda r: bool(r.get("access_read_alone")),
                                  "ways onto a platform OSM does not have: mostly the staff's steps; as many ways at 29 of 45"),
        },
    },
}


def settled(readings, words):
    """The railways' readings with the later readers' and OSM's word on each weak record, for unfit(): both files' bytes as they are in raw/. A row gets
    `settled` (per track: true, false, or null where nobody could say), a signal `osm` and `second`, a plate `seen`. The words are by the records'
    numbers, so they hold for that one file of readings and are refused for any other."""
    doc, said = json.loads(gzip.decompress(readings)), json.loads(gzip.decompress(words))
    if hashlib.sha256(readings).hexdigest() != said["of"]:
        raise ValueError("sources: settled.json.gz was made for another readings.json.gz")
    for i, them in said["beds"].items():
        doc["rows"][int(i)]["settled"] = them
    for i, them in said["signals"].items():
        doc["signals"][int(i)].update(them)
    for r, seen in zip(doc["plates"], said["plates"], strict=True):
        r["seen"] = seen
    return doc


def unfit(sid, record):
    """The fields of one record of a reading that a build leaves out, by the reading's blind re-read: {field: why}. Empty: all of it may be used
    as the source's note says. A source that is no reading of READINGS has no such verdict: KeyError, so that none passes for checked."""
    return {field: why for field, (bad, why) in READINGS[sid]["unfit"].items() if bad(record)}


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
    # what a track is laid in where no fact, list, survey or lidar says (tools/track_styles.py `Scheme`, #1112), and where
    # the scheme does not say either, what was read on the orthophoto (tools/style_reading.py `settled`, #1114)
    "trackSurface": ("ipr-scheme", "ortho"),
    "structures": ("zps", "mosty3d", "osm"),  # bridge decks (survey) over the model over OSM tags (#13)
    # the feature layer (#14, tools/features.py): the maintainer's objects, the archive survey's points, the survey's
    # shelter footprints, OSM's nodes of the kinds the survey lacks, rules
    "furniture": ("truth", "dtm-ti-wms", "dtmpoints", "zps", "osm", "lamps-found", "rule:placement"),  # (dtm-ti-wms: the overhead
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
    with open(os.path.join(root, "snapshots", "CURRENT"), encoding="utf-8") as f:
        sid = f.read().strip()
    with open(os.path.join(root, "snapshots", f"{sid}.json"), encoding="utf-8") as f:
        return json.load(f)


def snapshot_files(group, root=ROOT):
    """Paths in one source group. Only this read of CURRENT and the manifest can use a group key (#1462)."""
    selected = [g for g in _snapshot(root)["groups"] if g["name"] == group]
    paths = [f["path"] for g in selected for f in g["files"]]
    sys.audit("tram.snapshot_group", os.path.abspath(root), group, selected)
    return paths


def dated(sid, root=ROOT):
    """The source's date; "@…" dates come from the snapshot's files (one place: the files themselves)."""
    d = SOURCES[sid].date
    if not d.startswith("@"):
        return d
    key = d[1:]
    if key == "osm":  # Geofabrik names the extract by its date: czech-republic-YYMMDD.osm.pbf
        ds = sorted(m.group(1) for p in snapshot_files("osm", root) if (m := re.search(r"-(\d{6})\.osm\.pbf$", p)))
        return f"state 20{ds[-1][:2]}-{ds[-1][2:4]}-{ds[-1][4:]}" if ds else "unknown"
    if key == "gtfs":
        with zipfile.ZipFile(os.path.join(root, "raw", "PID_GTFS.zip")) as z:
            rows = z.read("feed_info.txt").decode("utf-8-sig").splitlines()
        r = dict(zip(rows[0].split(","), rows[1].split(",")))
        f = lambda v: f"{v[:4]}-{v[4:6]}-{v[6:]}"  # noqa: E731
        return f"feed {f(r['feed_start_date'])}..{f(r['feed_end_date'])}"
    if key == "zps":
        ms = sorted({m.group(1) for p in snapshot_files("dtm", root) if (m := re.search(r"_\d{6}_(\d{8})_ZPS_", p))})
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


# ---------------------------------------------------------------- the licences of published built data (#721)
REPO_URL = "https://github.com/jnd-cz/prague-transport-sim"
YES = {True: "yes", False: "no", None: "ask"}


def used(provs):
    """{source id: how many of the files name it} from {file: its provenance or None}."""
    out = {}
    for p in provs.values():
        for s in (p or {}).get("sources", {}):
            out[s] = out.get(s, 0) + 1
    return out


def unpublishable(provs):
    """[(source id, why)] for the sources the files name whose built data may not be published (yet)."""
    out = []
    for s in sorted(used(provs)):
        if s not in SOURCES:
            out.append((s, "not in tools/sources.py (a file of an older build?)"))
        elif (b := LICENCES[SOURCES[s].licence].built) is not True:
            out.append((s, f"{LICENCES[SOURCES[s].licence].title}: "
                           + ("waits for the maintainer's answer (#721)" if b is None else "may not be published")))
    return out


def _cell(t):
    return t.replace("|", "\\|").replace("\n", " ")


def notice(provs, tag=None, manifest=None):
    """The LICENCES.md that goes with the built data (ODbL 4.2: with it and where users look for it): its licence, the
    credits of every source the build may use, which of them the files' provenance names, and how the data was changed.
    `provs`: {file: provenance or None} of the files (an empty one: no counts); `manifest`: data/MANIFEST.json's."""
    man = manifest or {}
    n = len(man.get("files", provs))
    counts = used(provs)
    dates = {}
    for p in provs.values():
        for s, v in (p or {}).get("sources", {}).items():
            dates.setdefault(s, v.get("date", ""))
    what = f"{n} files of `data/`, as `data/MANIFEST.json` names them" if n else "the files of `data/`"
    if man.get("snapshot"):
        what += f" (source snapshot {man['snapshot']}, built at commit {man.get('built_at_commit', '?')})"
    out = [f"# Licences and attributions of the built data{' of ' + tag if tag else ''}", "",
           f"The built game data of the Tatra T3 tram game in Prague ({REPO_URL}{'/releases/tag/' + tag if tag else ''}): "
           f"{what}. The project's tools (AGPL-3.0-or-later, in the repository at that commit) built it from the pinned "
           "source snapshot.", "",
           "## Licence", "",
           f"This database is made available under the Open Database License (ODbL) 1.0: {LICENCES['odbl-1.0'].url}. It "
           "contains information from OpenStreetMap (https://www.openstreetmap.org/copyright), © OpenStreetMap "
           "contributors, which is made available here under the ODbL.", "",
           "Contents from the other sources below keep their own licence and credit (ODbL 2.4): whoever uses or shares "
           "them gives that credit, links the licence and says that the data was changed (CC BY 4.0, 3.a.1). The "
           "project's own facts and rules come under this database's licence.", "",
           "## Credits", ""]
    by = {}
    for s in SOURCES.values():
        what_, _, holder = s.attribution.partition(": ")
        if holder and LICENCES[s.licence].built is not False and what_ not in by.setdefault(holder, []):
            by[holder].append(what_)
    out += [f"- {', '.join(w)}: {h}." for h, w in by.items()]
    out += ["", "## Sources", "", "| source | credit | licence | date of the data | files naming it |", "|---|---|---|---|---|"]
    for sid, s in SOURCES.items():
        if not s.attribution or LICENCES[s.licence].built is False:
            continue
        lic = LICENCES[s.licence]
        date = dates.get(sid) or ("" if s.date.startswith("@") else s.date)
        out.append(f"| {_cell(s.title)} | {_cell(s.attribution)} | "
                   f"{f'[{_cell(lic.title)}]({lic.url})' if lic.url else _cell(lic.title)} | {_cell(date)} | "
                   f"{counts.get(sid, 0) if provs else ''} |")
    bare = sorted(f for f, p in provs.items() if not (p or {}).get("sources"))
    out += ["", "## Changes", "",
            "Every source was changed: converted to the game's frame, joined, fitted, clipped, simplified and checked "
            "against the others by the tools at the commit above, which are the method of every change (ODbL 4.6.b). A "
            "built file's `provenance` names, per list, the tool that wrote it and how many of its features came from "
            "each source."]
    if provs and bare:
        out += ["", f"{len(bare)} of the files carry no provenance of their own yet ({REPO_URL}/issues/716): the "
                    "tiles' files and " + ", ".join(f"`{f}`" for f in bare if not f.startswith("tiles/"))
                + ". They are built from the same sources."]
    return "\n".join(out) + "\n"


def licence_table():
    """The licence table (Markdown): per source its licence and whether its raw snapshot may be public, then what the
    built data owes each licence."""
    out = ["| source | what | credit | licence | raw snapshot (group): may be public |", "|---|---|---|---|---|"]
    named = set()
    for sid, s in SOURCES.items():
        if not s.group and sid != "truth":
            continue
        raw = RAW.get(s.group) if s.group else None
        named.add(s.group)
        out.append(f"| `{sid}` | {_cell(s.title)} | {_cell(s.attribution.partition(': ')[2] or '-')} | "
                   f"{_cell(LICENCES[s.licence].title)} | "
                   + (f"{s.group}: **{YES[raw[0]]}**, {_cell(raw[1])}" if raw else "in git" if not s.group else "?") + " |")
    rest = [g for g in RAW if g not in named]
    if rest:
        out += ["", "Snapshot groups no source of the build names:", "", "| group | raw may be public |", "|---|---|"]
        out += [f"| {g} | **{YES[RAW[g][0]]}**, {_cell(RAW[g][1])} |" for g in rest]
    out += ["", "What the built data owes each licence:", ""]
    for key, lic in LICENCES.items():
        out.append(f"- **{lic.title}**{f' ({lic.url})' if lic.url else ''}: built data may be published: "
                   f"**{YES[lic.built]}**. Owes: {lic.owes}.")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--licences" in sys.argv:
        print(licence_table(), end="")
        raise SystemExit(0)
    for layer, chain in LAYERS.items():
        print(f"{layer:11} " + " -> ".join(chain))
    print()
    for sid, s in SOURCES.items():
        if s.group or s.attribution:
            print(f"{sid:12} {dated(sid)[:60]:60} {s.title}")
    for sid, s in SOURCES.items():
        if s.note:
            print(f"\n{sid}: {s.note}")
