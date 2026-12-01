# SPDX-License-Identifier: AGPL-3.0-or-later
"""The street survey's 3D lines as they come, for review mode's Source layer (#140) and the ground's stairs:
    python -P -E tools/zps_source.py --line 17      -> data/lineN.zps.json

dtm.py turns the survey (ZPS) into areas with fitted heights; review mode shows those. This keeps the
source next to them: every boundary line (Hranice_*), wall and terrain edge of the line's districts
within the corridor (80 m around the route), with its own vertex heights, its level
(UrovenUmisteniObjektuZPS) and its height accuracy class (TridaPresnostiVyska), so a reviewer can tell a
wrong source from a wrong build. Not read by the game outside review mode; the ground reads the stairs'
lines (ground_mesh.survey_edges).
Also the lines of STEPS (the survey's internal division of buildings and structures) that lie inside a level-0
stairs area of data/lineN.dtm.json: the stairs' step edges, every one surveyed in plan (position class 3) but with
no height of the step (height class 5: line 9's stairs 5615 climb 6 m, their step lines 241.4-242.3 m). Their
spacing shows the flights and the landings between them (#653). The layer holds the buildings' inner lines too,
18,000 near the stairs of line 9 alone: only those inside a stairs area are kept.
{"kinds": [names], "lines": [[kind index, level, height class, x, y, z, x, y, z, ...]]} (city frame;
z null where the source has none).
"""
import json
import os
import sys

import shapely

STEPS = "Vnitřní_členění_budov_a_staveb"
STEPS_IN = 0.2   # m: a step line within this of a stairs area's outline lies inside it

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atomic import replacing  # noqa: E402
import gpkg  # noqa: E402
import sources  # noqa: E402
from dtm_packages import DTM, select_packages  # noqa: E402
from geo import Frame  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = ("Hranice", "Zeď", "Terénní_hrana")


def stairs_areas(path):
    """The level-0 stairs areas of a survey file, grown by STEPS_IN, as an STRtree (None without)."""
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        areas = json.load(fh).get("areas") or []
    polys = [shapely.Polygon([q[:2] for q in a["r"]]) for a in areas
             if a.get("c") == "stairs" and a.get("l", 0) == 0 and len(a.get("r") or []) >= 3]
    polys = [(g if g.is_valid else g.buffer(0)).buffer(STEPS_IN) for g in polys]
    return shapely.STRtree(polys) if polys else None


def in_stairs(stairs, loc):
    """Whether a line's points [(x, y, z)] lie inside one of the stairs areas (stairs_areas)."""
    return stairs is not None and len(loc) >= 2 and len(stairs.query(shapely.LineString([p[:2] for p in loc]), predicate="within")) > 0


def main(line_id):
    F = Frame()
    line = json.load(open(os.path.join(ROOT, "data", f"line{line_id}.json"), encoding="utf-8"))
    # (dtm.py's corridor: 40 m cells, two around every route point of both directions)
    cells = {(int(p[0] // 40) + dx, int(p[1] // 40) + dy) for p in line["path"] + line.get("pathBack", [])
             for dx in range(-2, 3) for dy in range(-2, 3)}
    stairs = stairs_areas(os.path.join(ROOT, "data", f"line{line_id}.dtm.json"))
    kinds, out, seen = [], [], set()
    near = gpkg.near(cells, 40, (F.E0, F.N0))  # (a line's box can reach a corridor cell: decoded and asked vertex by vertex)
    for package in select_packages(ROOT, districts=DTM[line_id]):
        for t, info in gpkg.layers(package.kr).items():
            name = t.split("#")[-1].split("_", 1)[-1]
            steps = name == STEPS
            if info["type"] not in ("LINESTRING", "MULTILINESTRING") or not (name.startswith(KEEP) or (steps and stairs)):
                continue
            for f in gpkg.features(package.kr, t, keep=near):
                g = f["geom"]
                if not g:
                    continue
                # (a line on a district border is in both districts' packages)
                key = f.get("ID") and (t, f["ID"])
                if key and key in seen:
                    continue
                seen.add(key)
                for pts in [g[1]] if g[0] == "LineString" else [p[1] for p in g[1]]:
                    loc = [(x - F.E0, y - F.N0, z) for x, y, z in pts]
                    if not any((int(x // 40), int(y // 40)) in cells for x, y, _ in loc):
                        continue
                    if steps and not in_stairs(stairs, loc):
                        continue
                    if name not in kinds:
                        kinds.append(name)
                    row = [kinds.index(name), f.get("UrovenUmisteniObjektuZPS") or 0, f.get("TridaPresnostiVyska")]
                    for x, y, z in loc:
                        row += [round(x, 2), round(y, 2), round(z, 2) if z else None]
                    out.append(row)

    res = {"kinds": kinds, "lines": out}
    res["provenance"] = sources.stamp("zps_source.py", {"lines": sources.single("streets", "zps", len(out))})
    res["attribution"] = sources.attribution(res["provenance"])
    dst = os.path.join(ROOT, "data", f"line{line_id}.zps.json")
    with replacing(dst, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"line {line_id}: {len(out)} source lines of {len(kinds)} kinds -> {dst} ({os.path.getsize(dst) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--line") + 1] if "--line" in sys.argv else "17")
