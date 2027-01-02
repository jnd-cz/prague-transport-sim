# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the survey knows of the structures by the tracks, for the models the build opens (#199): tools/tile_passages.py
and tools/tile_canopies.py ask it what stands under a roof or in a passage.

    python -P -E tools/zps_pieces.py    # how many pieces of each kind the pinned packages hold near the tracks

IPR's models are roofs with their walls dropped to the street: what stands under a roof is in none of them. The survey
(DTM ZPS, DATA.md; the pinned packages in raw/dtm) draws it from the ground:

- `buildings` (Budova, at street level: what a building covers there), `roofs` (Zastřešení: a roof's outline),
  `stairs` (Schodiště: a staircase's outline), `pillars` (Patka, deska, monolit, pilíř: a column's or a post's foot),
  `plinths` (Podezdívka: the low base a row of posts stands on), `walks` (the paved ground one walks on: sidewalks,
  yards, platforms), each a list of polygons;
- `edges` (Hranice schodiště: a staircase's edge that no wall stands on, where one walks in) and `inner` (a building's
  lines: its columns are small closed ones), each a list of lines.

All in the city's local metres, those within NEAR m of a track. The packages take 8 s to read for the whole city.
"""
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CELL = 40.0        # m: the pieces are kept in the tracks' cells of this size and the eight round each
AREAS = {"010000000103": "buildings", "010000031503": "roofs", "010000016603": "stairs", "010000018303": "pillars",
         "010000016303": "plinths", "010000000703": "walks", "010000018703": "walks", "010000018903": "walks",
         "010000005503": "walks", "010000005303": "walks"}
LINES = {"010000030102": "edges", "010000031002": "inner"}
COLUMN = (0.02, 3.0)   # m2: a pillar or a small closed outline of this size in a passage is a column


class Pieces:
    """The pieces by kind, asked for by place: `near(kind, area)` the ones that meet it."""

    def __init__(self, **kinds):
        self.of = {k: list(kinds.get(k) or ()) for k in dict.fromkeys([*AREAS.values(), *LINES.values()])}
        self.tree = {k: shapely.STRtree(v) for k, v in self.of.items()}

    def near(self, kind, area):
        return [self.of[kind][i] for i in sorted(self.tree[kind].query(area, predicate="intersects").tolist())]

    def share(self, kind, plan):
        """How much of a plan the pieces of a kind cover, 0 to 1."""
        return shapely.union_all(self.near(kind, plan)).intersection(plan).area / plan.area if plan.area else 0.0

    def columns(self, area):
        """The columns that stand in an area: the survey's pillars, and a building's small closed outlines."""
        out = [g for g in self.near("pillars", area) if COLUMN[0] < g.area < COLUMN[1]]
        for g in shapely.get_parts(shapely.polygonize(self.near("inner", area))):
            if COLUMN[0] < g.area < COLUMN[1] and not any(g.intersects(o) for o in out):
                out.append(g)
        return [g for g in out if area.contains(g.representative_point())]


def _local(g, F):
    """A package's geometry as shapely's, in local metres."""
    kind, c = g

    def xy(pts):
        return np.array([p[:2] for p in pts], float) - (F.E0, F.N0)
    if kind == "Polygon":
        return shapely.Polygon(xy(c[0]), [xy(h) for h in c[1:]]).buffer(0)
    if kind == "LineString":
        return shapely.LineString(xy(c))
    return shapely.union_all([_local(p, F) for p in c]) if kind.startswith("Multi") else None


def read(lines, root=ROOT, log=print):
    """The Pieces near the tracks `lines` (shapely), or None where the packages are not here."""
    import geo
    import gpkg
    from dtm_packages import select_packages
    try:
        packages = select_packages(root)
    except (OSError, ValueError) as e:
        log(f"the survey not read ({e}): no posts, no staircases and no columns from it")
        return None
    if not packages:
        log("the survey's packages are not here (raw/dtm): no posts, no staircases and no columns from it")
        return None
    F = geo.Frame()
    at = np.unique(np.floor(shapely.get_coordinates(shapely.segmentize(lines, CELL / 2)) / CELL).astype(int), axis=0)
    cells = {(int(x) + dx, int(y) + dy) for x, y in at for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    keep, out, seen = gpkg.near(cells, CELL, (F.E0, F.N0)), {}, set()
    for package in packages:
        for path, kinds in ((package.opl, AREAS), (package.kr, LINES)):
            for table in gpkg.layers(path):
                kind = kinds.get(table.split("#")[-1].split("_", 1)[0])
                if kind is None:
                    continue
                for f in gpkg.features(path, table, keep=keep):
                    # (one on a district's border is in both packages; a building's part over the street is no building on it)
                    if not f["geom"] or f.get("ID") in seen or kind == "buildings" and (f.get("UrovenUmisteniObjektuZPS") or 0):
                        continue
                    if f.get("ID"):
                        seen.add(f["ID"])
                    g = _local(f["geom"], F)
                    if g is not None and not g.is_empty:
                        out.setdefault(kind, []).append(g)
    log("the survey's pieces by the tracks: " + ", ".join(f"{k} {len(v)}" for k, v in sorted(out.items())))
    return Pieces(**out)


def city(root=ROOT, log=print):
    """The Pieces by the city's tracks and by the passages that are facts (one may lie farther from a track than the
    pieces are read); None where there are no tracks yet or no packages."""
    import tile_decks
    import tile_vaults
    tracks = tile_decks.city_tracks(root)
    if tracks is None:
        return None
    return read([*tracks.lines(), *(shapely.LineString([f["from"], f["to"]]) for f in tile_vaults.facts(root)[0])], root, log)


if __name__ == "__main__":
    city()
