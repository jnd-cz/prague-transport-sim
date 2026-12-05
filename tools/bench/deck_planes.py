# SPDX-License-Identifier: AGPL-3.0-or-later
"""The survey's decks (level-1 areas) against IPR's surface model (#1018 step 3): the corners on the storey below
before and after tools/zps_decks.py takes the surface model as their structure where neither a Mosty 3D model nor the
surveyed rails are.

    python -P -E tools/bench/deck_planes.py [--lines 9,17,22,23,37] [--top 8] [--json reports/deck-planes.json]

Over the areas as built (data/lineN.dtm.json: zps_decks.check against the models and the rails already applied), each
deck corner (level 1 and up, not NOT_DECK) is read on the surface as zps_decks.Surface reads it: SURFACE_IN m inside
its area, less SURFACE_OFFSET, nothing under a building (OSM), a survey roof or a tree's crown (the register's cells in
raw/, tools/dtm.py tree_crowns), as the build reads them:
- **on the surface:** within zps_decks.TOL of it (the check's agreement);
- **on the storey below:** more than TOL under it, in a deck group (zps_decks.deck_groups) with corners on it: the
  issue's two-storey areas, the corners the check now lifts;
- **under the surface alone:** more than TOL under it in a group with none on it (a yard under a glass roof, a deck the
  model sees nothing of): held, as the check holds them; "below" counts by deck group, so it holds whole areas on one
  level under a roof or a canopy the cover misses too: the issue's two-storey areas are those whose outline steps
  between storeys (zps_decks.storeys's "found"), counted before the checks and after them;
- **masked:** under a cover; **none:** the surface has no height there.
Then the build's check is run with the surface (zps_decks.check(..., surface)) and the outlines' storeys
(zps_decks.storeys) on a copy of the areas, and the corners counted again; the lifts and the lowerings made (how far,
where).
"""
import copy
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import shapely  # noqa: E402

import zps_decks as zd  # noqa: E402
import zps_ground  # noqa: E402
from geo import Frame  # noqa: E402


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def classify(areas, surface):
    """Each deck corner's class against the surface: {(area, ring, vertex): class}, and the surface's heights."""
    where, xyz = zd._vertices(areas)
    if not len(where):
        return {}, where, np.zeros(0)
    s = surface.at(areas, where)
    z = xyz[:, 2]
    group = zd.deck_groups(areas)
    gr = np.array([group.get(ai, ai) for ai, _, _ in where])
    with np.errstate(invalid="ignore"):
        on = np.abs(z - s) <= zd.TOL
        low = s - z > zd.TOL
    seen = set(gr[on].tolist())
    out = {}
    for n, w in enumerate(where):
        if not np.isfinite(s[n]):
            out[w] = "none"
        elif on[n]:
            out[w] = "on"
        elif low[n]:
            out[w] = "below" if gr[n] in seen else "under alone"
        else:
            out[w] = "over"
    return out, where, s


def cover_of(areas, F, line):
    """The build's cover over the surface: OSM's buildings, the survey's roofs, the trees' crowns (tools/dtm.py)."""
    import dtm
    lifted = [a for a in areas if a["l"] >= 1 and len(a["r"]) >= 3]
    xy = np.array([q[:2] for a in lifted for q in a["r"]], float)
    box = (*(xy.min(0) - zd.CROWN - 5), *(xy.max(0) + zd.CROWN + 5))
    roofs = [shapely.Polygon(np.asarray(a["r"], float)[:, :2]).buffer(0) for a in areas if a["c"] == "roof" and len(a["r"]) >= 3]
    buildings = []
    try:
        import osm_local
        if osm_local.available():
            pts = line["path"] + line.get("pathBack", [])
            buildings = zps_ground.osm_covers(osm_local.ways(lambda t: "building" in t, bbox=F.bbox(pts, 220)), F)
    except ImportError:
        pass
    crowns = dtm.tree_crowns(ROOT, F, box)
    return shapely.union_all(list(buildings) + roofs + crowns), (len(buildings), len(roofs), len(crowns))


def run_line(ln, dsm, F, model, rails_pts, top):
    areas = json.load(open(os.path.join(ROOT, "data", f"line{ln}.dtm.json"), encoding="utf-8"))["areas"]
    line = json.load(open(os.path.join(ROOT, "data", f"line{ln}.json"), encoding="utf-8"))
    cover, ns = cover_of(areas, F, line)
    ipr_ground = _ground()
    surface = zd.Surface(dsm, F, cover=cover, ground=ipr_ground)
    before, where, s = classify(areas, surface)
    # (the areas whose outline steps between storeys, zps_decks.storeys's own count: before the checks, after both)
    two_storeys = [zd.storeys(copy.deepcopy(areas), ipr_ground)["found"]]
    after_areas = copy.deepcopy(areas)
    checked = zd.check(after_areas, model, zd.Rails(rails_pts, ipr_ground), surface)
    stor = zd.storeys(after_areas, ipr_ground, checked["checked"], surface)
    two_storeys.append(zd.storeys(copy.deepcopy(after_areas), ipr_ground)["found"])
    after, _, _ = classify(after_areas, surface)
    count = lambda c: {k: sum(1 for v in c.values() if v == k) for k in ("on", "below", "under alone", "over", "none")}  # noqa: E731
    cb, ca = count(before), count(after)
    two_b = {w[0] for w, v in before.items() if v == "below"}
    two_a = {w[0] for w, v in after.items() if v == "below"}
    # (how far the check lifted the corners the surface gives)
    lifts, downs = [], []
    for (ai, ri, vi) in where:
        z0 = zd._ring(areas[ai], ri)[vi][2]
        z1 = zd._ring(after_areas[ai], ri)[vi][2]
        if z0 is not None and z1 is not None and abs(z1 - z0) > 1e-6:
            if before.get((ai, ri, vi)) == "below":
                lifts.append((z1 - z0, ai))
            elif before.get((ai, ri, vi)) == "over":
                downs.append((z1 - z0, ai))
    up = np.array([d for d, _ in lifts]) if lifts else np.zeros(0)
    dn = np.array([d for d, _ in downs]) if downs else np.zeros(0)
    by_area = {}
    for d, ai in lifts + downs:
        by_area.setdefault(ai, []).append(d)
    places = []
    for ai, v in sorted(by_area.items(), key=lambda kv: -len(kv[1]))[:top]:
        r = np.asarray(areas[ai]["r"], float)
        places.append({"area": ai, "c": areas[ai]["c"], "corners": len(v), "by": round(max(v, key=abs), 2),
                       "at": [round(float(r[:, 0].mean()), 1), round(float(r[:, 1].mean()), 1)]})
    out = {"cover": {"buildings": ns[0], "roofs": ns[1], "crowns": ns[2]}, "before": cb, "after": ca,
           "two-storey areas": [len(two_b), len(two_a)], "moved by the surface": checked["vertices"]["surface"],
           "lifted by (p10 / median / p90)": [round(float(np.percentile(up, p)), 2) for p in (10, 50, 90)] if len(up) else [],
           "lowered": len(dn),
           "lowered by (p10 / median / p90)": [round(float(np.percentile(dn, p)), 2) for p in (10, 50, 90)] if len(dn) else [],
           "storeys": stor, "outlines on two storeys": two_storeys, "places": places}
    print(f"line {ln}: deck corners {len(where)} (cover: {ns[0]} buildings, {ns[1]} roofs, {ns[2]} crowns)")
    print(f"   before: {cb}; two-storey areas {len(two_b)}")
    out["kept"] = checked.get("surfaceKept", 0)
    print(f"   after:  {ca}; two-storey areas {len(two_a)}; the check moved {checked['vertices']}, lifted by "
          f"{out['lifted by (p10 / median / p90)']} m, lowered {out['lowered']} by {out['lowered by (p10 / median / p90)']} m; "
          f"kept (a step on the surface to their deck) {out['kept']}; runs of an outline on another storey "
          f"{ {k: v for k, v in stor.items() if k != 'heldAreas'} }; areas whose outline steps between storeys "
          f"{two_storeys[0]} -> {two_storeys[1]}")
    for h in stor["heldAreas"]:
        print(f"      held: area {h['area']:5} {h['c']:9} at ({h['x']}, {h['y']}): {h['why']}")
    for p in places:
        print(f"      area {p['area']:5} {p['c']:9} {p['corners']:3} corners by up to {p['by']:+} m at ({p['at'][0]}, {p['at'][1]})")
    return out


_G = {}


def _ground():
    if "f" not in _G:
        from ipr_dtm import IprDtm
        ipr, F = IprDtm(), Frame()
        _G["f"] = lambda x, y: ipr.sample(np.asarray(x, float) + F.E0, np.asarray(y, float) + F.N0)
    return _G["f"]


def main():
    from ipr_dsm import IprDsm
    from mosty3d import Bridges
    F, dsm = Frame(), IprDsm()
    model = zd.Model(Bridges())
    try:
        from dtmp_tracks import archive_data, di_data
        rails_pts = zps_ground.rail_points(di_data()[1] + archive_data()[2])
    except (ImportError, OSError):
        rails_pts = zps_ground.rail_points([])
    top = int(arg("--top", "8"))
    out = {ln: run_line(ln, dsm, F, model, rails_pts, top) for ln in arg("--lines", "9,17,22,23,37").split(",")}
    path = arg("--json", os.path.join(ROOT, "reports", "deck-planes.json"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f)
    print("written", path)


if __name__ == "__main__":
    main()
