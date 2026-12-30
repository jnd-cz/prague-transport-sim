# SPDX-License-Identifier: AGPL-3.0-or-later
"""The painted lines along the city's streets, read from IPR's orthophoto (#556): what tools/carriageway.py moves its
lanes' edges onto. No layer of the survey, of TSK or of OSM holds the paint; only the photo does
(docs/research/profily-ulic/README.md).

    python -P -E tools/lane_marks.py --priority tram            # the streets with a track: raw/lane-marks/marks.json.gz
    python -P -E tools/lane_marks.py --priority main            # those and the main streets (primary to tertiary)
    python -P -E tools/lane_marks.py --priority all             # every surveyed street
    python -P -E tools/lane_marks.py --box x0,y0,x1,y1 --out F  # the edges with a station in the box (a day's try)
    python -P -E tools/lane_marks.py --priority main --tiles    # how many tiles that needs and how many are cached
    python -P -E tools/lane_marks.py --strip x,y                # the street straightened at the station nearest (x, y)
                                                                # with its marks ticked (reports/places/, looked at)
    python -P -E tools/lane_marks.py --priority main --to-raw   # the cached tiles of those streets into raw/ortho-tiles/
                                                                # with their record, for the snapshot's next publish

**The photo**: IPR Praha's leaf-off orthophoto (ImageServer `ort/mimovegetacni_letecke_snimkovani`, 0.05 m a pixel,
CC BY 4.0), asked in tiles of TILE m of the city frame, one request at a time, each kept as the JPEG the service sent:
read from raw/ortho-tiles/<flight>/ where the snapshot has it, else from the machine's cache
(TRAMDATA_CACHE/ortho-tiles/, else reports/ortho-tiles/), where a fetch puts it. Never committed. The tiles may be
kept in the data store with when they were taken (the maintainer, 2026-12-11: "fetched ortophotos can be saved on the
storage server, noting when were they taken"): --to-raw links the planned streets' cached tiles into
raw/ortho-tiles/<flight>/ and writes raw/ortho-tiles/provenance.json (the service, its own words on the flight's days,
each tile's day fetched, the licence), for the holder of `rebuild` to publish. The flight is that of 7 and 8 April 2026 at
7 cm a pixel, by IPR's archive of orthophotos (ort/ortofotomapa_archiv, layer "Ortofotomapa 2026 mimovegetační"): the
ImageServer's own description still names the March 2025 flight, but its sheets are the 2026 layer's (measured
2026-12-11 on three patches of 80 m: a mean grey difference of 1.5 to 1.7 to the 2026 layer, 22 to 37 to the 2025
one). No day per sheet is stated: the catalogue has no date field. This tool's reading
is raw/lane-marks/ (its own snapshot source), so that a build needs no photo. --no-fetch reads the tiles held only.

**The reading**, at every station of tools/carriageway.py's (its `stations`: the same places) with a road cell of the
street surface across it:
1. the street straightened: sections every DA m for ALONG m either way along the edge, offsets every DO m across;
2. a painted line is a narrow ridge of white: the least of red, green and blue (white paint is bright in all three; a
   car's colour, grass and yellow paint are not) over its median of ±BASE m across by RATIO of that median and MIN_RISE,
   in a run of at most RIDGE m across, on the road cells only (a zebra's bar, a stop line and a pale car are wider);
3. a mark is an offset where such ridges recur in PRESENCE of the sections: its presence (a solid line near 1, a
   dashed one its share), its width. The lit sections are read by default; an offset mostly in shade (asphalt under
   SHADE) is read there with the brightness lifted and the contrast up (`ridges`), and its mark says so;
4. along the edge a mark that the next or the last station has within CHAIN m is one line: `run`, the stations in a
   row it was seen at (a lone mark is an arrow, a word or a pale patch as often as a line);
5. three or more marks under HATCH m apart are hatching or a crossing's bars along the street: none of them is a
   line; nor is a mark with paint wider than a line on it in BLOB of its sections: an arrow (its shaft is a line in
   the middle of its lane, its head tells it), a word, a crossing's bar (both counted);
6. the offsets under a level over the road (the survey's areas of level 1 and up: a bridge's deck) are not read: the
   photo shows the deck, not the street beneath it (the maintainer, 2026-12-11: a railway's ballast over a street
   "was different level in the ortophoto, not a real defect of the road underneath, similar to other bridges").
   Rails, kerb stones and a parking stall's own lines are marks like the others: the division knows where its rails
   and kerbs are and passes them over.

**The file** (raw/lane-marks/marks.json.gz): `roads` the road graph's build it was read on, `station` m, `flight`,
`px`, `ways`: {OSM way: [[x cm, y cm, heading in 0.1 degree, from cm, to cm (the offsets read across), dark (the share
in per cent of the road cells in shade, SHADE), [offset cm, presence per cent, width cm, run, shade (1: read in the
shade, lifted), ...], [an arrow's or a word's offset cm, ...], [a hatched stretch's first and last mark cm, ...]], ...]}
a station of the way, offsets positive to the right of the heading. A station is its way and its place, so the
division finds it again after the road graph is built anew (carriageway.py `Paint`). The arrows and the hatching
are no lines, and are kept for what they tell (`format` 2; 1 had neither): an arrow lies in the middle of a lane, so
the line beside it has a lane on that side (the city's first reading drew a solid edge line as the divider of two
lanes whose arrows lay both left of it); a hatched stretch holds no lane.
"""
import argparse
import gzip
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, OrderedDict, defaultdict

import numpy as np
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from atomic import replacing  # noqa: E402

OUT = os.path.join(ROOT, "raw", "lane-marks", "marks.json.gz")
RAW_TILES = os.path.join(ROOT, "raw", "ortho-tiles")
ISSUE = 556
FLIGHTS = {
    "leafoff": ("https://gs-pub.praha.eu/imgs/rest/services/ort/mimovegetacni_letecke_snimkovani/ImageServer",
                "IPR Praha, leaf-off orthophoto, flown 7 and 8 April 2026 at 7 cm a pixel (IPR's archive layer of 2026, which the "
                "service's sheets are), asked at 0.05 m"),
    "summer": ("https://gs-pub.praha.eu/imgs/rest/services/ort/letecke_snimkovani/ImageServer",
               "IPR Praha, orthophoto, 0.1 m a pixel (flown 12 and 13 August 2026; the service's own description is stale: it says "
               "8 June 2024)"),
    # the archive's leaf-off flights, for a second look at what 2026 does not tell (#1545): `older2025` and the like; 2024 is `leafoff2024`
    **{f"older{y}": (f"https://gp-dc.iprpraha.cz/arcgis/rest/services/ort/ort_hist_{y}_mimoveget/ImageServer",
                     f"IPR Praha, leaf-off orthophoto of {y} from the archive (the service names no day), 0.05 m a pixel")
       for y in (2021, 2022, 2023, 2025)},
    "leafoff2024": ("https://gp-dc.iprpraha.cz/arcgis/rest/services/ort/ort_hist_2024_mimoveget/ImageServer",
                    "IPR Praha, leaf-off orthophoto of 7 and 8 April 2024 at 5 cm a pixel (IPR's archive layer)"),
    "true2025": ("https://gp-dc.iprpraha.cz/arcgis/rest/services/ort/ort_hist_2025_true/ImageServer",
                 "IPR Praha, true orthophoto of 30 June 2025 at 10 cm a pixel: what stands does not lean (IPR's archive layer)"),
}
# (what IPR states of when the photos were taken, read 2026-12-11; no date per sheet)
FLIGHT_WORDS = {"leafoff": "ort/ortofotomapa_archiv, Ortofotomapa 2026 mimovegetační: Barevná mimovegetační ortofotomapa Prahy. "
                           "Rozlišení je 7 cm/px  Termíny snímkování: 7.–8. 4. 2026 (the ImageServer's own description is "
                           "stale: it names 5.3.2025, 8.3.2025, 9.3.2025 a 10.3.2025)",
                "summer": "Barevná ortofotomapa Prahy. Rozlišení je 10 cm/px  Datum snímkování: 8.6.2024"}
TILE = 100.0     # m a tile's side, in the city frame
PX = 0.05        # m a pixel asked of the service (the leaf-off flight's own; at 0.1 m a quarter of the marks are lost)
PAUSE = 0.3      # s between two requests
ALONG = 5.0      # m either way along the street: a station's stretch (the stations are 10 m apart)
DA = 0.1         # m between sections
DO = 0.05        # m between offsets
BASE = 0.75      # m either way: the asphalt's brightness is the median over this much across
RATIO = 0.18     # a ridge is this share of the asphalt's brightness over it (paint in shade is dimmer by the same share)
MIN_RISE = 12.0  # and this many of 255 at least
RIDGE = 0.45     # m: the widest ridge across that is a line (the widest painted line is 0.25 m; blur adds)
PRESENCE = 0.12  # a mark: ridges at one offset in this share of the sections (a dashed line of 1.5 m in 10 m)
CHAIN = 0.35     # m: a mark this near one of the next station's is the same line
HATCH = 0.9      # m: marks nearer than this, three or more in a row, are hatching
SYMBOL = 1.0     # m: an arrow's or a word's marks nearer than this are one symbol
WIDE_BASE = 2.0  # m either way: the asphalt under paint wider than a line
BLOB_MIN, BLOB_MAX = 0.65, 1.3   # m across: an arrow's head, a letter (a line with its blur is under, a pale car over)
BLOB = 0.08      # a mark with paint wider than a line on it in this share of its sections is an arrow or a word (an
# arrow's shaft is a line 3 m long in the middle of its lane; its head, 2 m of the stretch's 10, is what tells it)
SHADE = 60.0     # of 255: asphalt darker than this lies in shade
LIT = 0.3        # an offset lit in this share of its sections is read in them alone
SHADE_RISE = 4.0   # of 255: the least ridge in shade, over the shade's black
SHADE_RATIO = 0.3  # in shade a ridge is this share of the asphalt's brightness over the black (lifted, the noise
SHADE_NOISE = 3.5  # is lifted with it: and this many of the shade's own deviations)
KEEP = 24        # tiles held in memory
REFUSALS = (401, 403, 407, 429)   # the provider says no: not asked again (AGENTS.md)


def cache_dir():
    base = os.environ.get("TRAMDATA_CACHE")
    return os.path.join(base, "ortho-tiles") if base else os.path.join(ROOT, "reports", "ortho-tiles")


class Refused(Exception):
    """The provider refused a tile. Nothing more is asked of it in this run."""


class Photo:
    """The orthophoto by tile of the city frame: (i, j) covers x in [i, i + 1) * TILE, y likewise. fetch=False reads
    the cached tiles only; a tile it has not is None."""

    def __init__(self, flight="leafoff", cache=None, fetch=True, log=print):
        self.flight, self.fetch, self.log = flight, fetch, log
        self.dir = os.path.join(cache or cache_dir(), flight)
        self.raw = os.path.join(RAW_TILES, flight) if cache is None else self.dir   # (the snapshot's, read first)
        self.held = OrderedDict()
        self.asked = 0

    def path(self, i, j):
        """Where the tile is: the snapshot's copy, else the cache's (where a fetch writes it)."""
        p = os.path.join(self.raw, f"{i}_{j}.jpg")
        return p if os.path.exists(p) else os.path.join(self.dir, f"{i}_{j}.jpg")

    def has(self, i, j):
        return os.path.exists(self.path(i, j))

    def download(self, i, j):
        from geo import ORIGIN
        e0, n0 = i * TILE + ORIGIN[0], j * TILE + ORIGIN[1]
        n = int(round(TILE / PX))
        url = (f"{FLIGHTS[self.flight][0]}/exportImage?bbox={e0},{n0},{e0 + TILE},{n0 + TILE}&bboxSR=5514&imageSR=5514"
               f"&size={n},{n}&format=jpg&compressionQuality=90&f=image")
        for wait in (0, 5, 15, 45):
            time.sleep(wait or PAUSE)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "tram-game-prototype/0.1"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = r.read()
                if data[:2] == b"\xff\xd8":
                    os.makedirs(self.dir, exist_ok=True)
                    with replacing(self.path(i, j), "wb") as f:
                        f.write(data)
                    self.asked += 1
                    return True
            except urllib.error.HTTPError as err:
                if err.code in REFUSALS:
                    raise Refused(f"tile {i},{j}: {err}") from err
                self.log(f"lane_marks: tile {i},{j}: {err}")
            except OSError as err:
                self.log(f"lane_marks: tile {i},{j}: {err}")
        return False

    def tile(self, i, j):
        key = (i, j)
        if key in self.held:
            self.held.move_to_end(key)
            return self.held[key]
        if not self.has(i, j) and not (self.fetch and self.download(i, j)):
            img = None
        else:
            from PIL import Image
            img = np.asarray(Image.open(self.path(i, j)).convert("RGB"))
        self.held[key] = img
        while len(self.held) > KEEP:
            self.held.popitem(last=False)
        return img

    def at(self, X, Y):
        """The photo's colours at the points (arrays of one shape), bilinear: float32 [..., 3]; None where a tile is
        missing."""
        n = int(round(TILE / PX))
        out = np.zeros(X.shape + (3,), dtype=np.float32)
        ti, tj = np.floor(X / TILE).astype(np.int64), np.floor(Y / TILE).astype(np.int64)
        for i, j in set(zip(ti.ravel().tolist(), tj.ravel().tolist())):
            img = self.tile(i, j)
            if img is None:
                return None
            m = (ti == i) & (tj == j)
            col = (X[m] - i * TILE) / PX - 0.5
            row = ((j + 1) * TILE - Y[m]) / PX - 0.5   # (the image's rows go south)
            c0 = np.clip(np.floor(col).astype(int), 0, n - 2)
            r0 = np.clip(np.floor(row).astype(int), 0, n - 2)
            fc, fr = np.clip(col - c0, 0, 1)[:, None], np.clip(row - r0, 0, 1)[:, None]
            out[m] = (img[r0, c0] * (1 - fc) * (1 - fr) + img[r0, c0 + 1] * fc * (1 - fr)
                      + img[r0 + 1, c0] * (1 - fc) * fr + img[r0 + 1, c0 + 1] * fc * fr)
        return out


def frame(x, y, nx, ny, across):
    """The points of a station's straightened stretch: (X, Y) [section, offset], and the offsets."""
    a = np.arange(-ALONG, ALONG + 1e-9, DA)
    o = np.arange(-across, across + 1e-9, DO)
    ux, uy = -ny, nx
    return x + ux * a[:, None] + nx * o[None, :], y + uy * a[:, None] + ny * o[None, :], o


def rolling_median(v, half):
    pad = np.pad(v, [(0, 0), (half, half)], mode="edge")
    return np.median(np.lib.stride_tricks.sliding_window_view(pad, 2 * half + 1, axis=1), axis=2)


def narrow(hot, least=0.0, most=RIDGE):
    """The cells of `hot` [section, offset] in runs across of `least` to `most` m."""
    run = np.zeros_like(hot)
    lo, hi = int(round(least / DO)), int(round(most / DO))
    d = np.diff(np.concatenate([np.zeros((hot.shape[0], 1), np.int8), hot.astype(np.int8),
                                np.zeros((hot.shape[0], 1), np.int8)], axis=1), axis=1)
    for r in range(hot.shape[0]):
        for a, b in zip(np.flatnonzero(d[r] == 1), np.flatnonzero(d[r] == -1)):
            if lo <= b - a <= hi:
                run[r, a:b] = True
    return run


def ridges(S, o, road):
    """The marks of a straightened stretch S [section, offset, 3] at offsets `o`, on the offsets `road` (bool) says are
    the carriageway's: ([(offset m, presence, width m, read in shade)], the share of the road cells in shade, the
    offsets of the marks passed over as an arrow's or a word's: BLOB).

    The lit sections are read by default: an offset lit in LIT of its sections has its presence of them alone. One
    mostly in shade is read there with the brightness lifted and the contrast up (the maintainer, 2026-12-11:
    "measure in lit sections by default. Fo shadows you can up the contrast and lift brightness a bit"): the shade's
    black (its 2nd percentile) is taken off, and a ridge is SHADE_RATIO of what is left of the asphalt, SHADE_RISE and
    SHADE_NOISE of the shade's own deviations at least; such a mark says so."""
    W = S.min(axis=2)
    if road.sum() < 8:
        return [], 0.0, []
    base = rolling_median(W, int(round(BASE / DO)))
    lit = base >= SHADE
    rise = W - base
    hot = (rise > np.maximum(MIN_RISE, RATIO * base)) & lit & road[None, :]
    dim = ~lit & road[None, :]
    hot_dim = np.zeros_like(hot)
    if dim.any():
        black = float(np.percentile(W[dim], 2))
        noise = float(np.median(np.abs(rise[dim] - np.median(rise[dim])))) * 1.4826
        hot_dim = (rise > np.maximum(np.maximum(SHADE_RISE, SHADE_NOISE * noise), SHADE_RATIO * (base - black))) & dim
    run_lit, run_dim = narrow(hot), narrow(hot_dim)
    n_lit = (lit & road[None, :]).sum(axis=0)
    n_dim = dim.sum(axis=0)
    by_lit = n_lit >= LIT * S.shape[0]
    p = np.where(by_lit, run_lit.sum(axis=0) / np.maximum(n_lit, 1), run_dim.sum(axis=0) / np.maximum(n_dim, 1))
    p = np.convolve(p, np.ones(3) / 3, mode="same")
    run = np.where(by_lit[None, :], run_lit, run_dim)
    used = np.where(by_lit[None, :], lit & road[None, :], dim)
    # paint wider than a line: bright over the asphalt of ±WIDE_BASE m (the median of ±BASE is the paint's own there)
    q = 4
    far = np.repeat(rolling_median(W[:, ::q], int(round(WIDE_BASE / DO / q))), q, axis=1)[:, :W.shape[1]]
    blob = narrow((W - far > np.maximum(MIN_RISE, RATIO * far)) & road[None, :] & (far >= SHADE), BLOB_MIN, BLOB_MAX)
    out, j, symbols = [], 1, []
    while j < len(p) - 1:
        if p[j] >= PRESENCE and p[j] >= p[j - 1] and p[j] >= p[j + 1]:
            a = b = j
            while a > 0 and p[a - 1] >= p[j] / 2:
                a -= 1
            while b < len(p) - 1 and p[b + 1] >= p[j] / 2:
                b += 1
            rows = used[:, a:b + 1].any(axis=1)
            if rows.sum() >= 10 and blob[:, a:b + 1].any(axis=1).sum() >= BLOB * rows.sum():
                symbols.append(float((o[a] + o[b]) / 2))
            elif (b - a + 1) * DO <= RIDGE + 0.3 and rows.sum() >= 10:   # (a wider hump is no line)
                out.append((float((o[a] + o[b]) / 2), float(run[:, a:b + 1].any(axis=1).sum() / rows.sum()),
                            float((b - a + 1) * DO), not bool(by_lit[a:b + 1].any())))
            j = b + 1
        else:
            j += 1
    return out, float(dim.sum() / max(1, road.sum() * S.shape[0])), symbols


def no_hatching(marks):
    """The marks without those in a row of three or more under HATCH apart: (kept, how many went, each row's first and
    last offset)."""
    ms = sorted(marks)
    drop, spans = set(), []
    a = 0
    while a < len(ms):
        b = a
        while b + 1 < len(ms) and ms[b + 1][0] - ms[b][0] < HATCH:
            b += 1
        if b - a >= 2:
            drop |= set(range(a, b + 1))
            spans.append((ms[a][0], ms[b][0]))
        a = b + 1
    return [m for i, m in enumerate(ms) if i not in drop], len(drop), spans


def symbols_at(offsets):
    """An arrow's or a word's place across: its marks within SYMBOL of each other (a shaft and its head's sides, a
    word's letters) are one, at their middle."""
    groups = []
    for v in sorted(offsets):
        if groups and v - groups[-1][-1] < SYMBOL:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [(g[0] + g[-1]) / 2 for g in groups]


def chain(rows):
    """Along an edge: per station its marks with `run` after them, the stations in a row a line was seen at. rows: per
    station a list of (offset, presence, width, ...), or None where the station was not read (a line does not run
    across it)."""
    n = len(rows)
    fwd = [[1] * len(r or ()) for r in rows]
    link = [[-1] * len(r or ()) for r in rows]   # the mark of the station before it is the line of
    for k in range(1, n):
        if not rows[k] or not rows[k - 1]:
            continue
        taken = set()
        for i, m in enumerate(rows[k]):
            best = min(((abs(m[0] - q[0]), j) for j, q in enumerate(rows[k - 1]) if j not in taken), default=(9, -1))
            if best[0] <= CHAIN:
                taken.add(best[1])
                link[k][i] = best[1]
                fwd[k][i] = fwd[k - 1][best[1]] + 1
    run = [list(f) for f in fwd]
    for k in range(n - 1, 0, -1):   # the whole chain's length back to its first station
        for i, j in enumerate(link[k]):
            if j >= 0:
                run[k - 1][j] = max(run[k - 1][j], run[k][i])
    return [None if r is None else [m + (run[k][i],) for i, m in enumerate(r)] for k, r in enumerate(rows)]


def plan(priority=None, box=None, log=print):
    """The stations to read: carriageway's stations of the chosen edges with a road cell across them. Returns
    {"st", "where" (edge: slice), "M" (stations x cells), "offs", "E", "roads", "above": {station: [(from, to)]}}.
    priority: tram (the edges with a track in their carriageway), main (those and primary to tertiary), all."""
    import carriageway as cw
    R, G = cw.load("city.roads.json"), cw.load("city.graph.json")
    E, cl = R["edges"], R["classes"]
    car = [e for e in range(len(E["a"])) if (E["car"][e] or E["psv"][e]) and not E["level"][e]]
    P = {e: cw.points(E["xy"][e]) for e in car}
    st, where = cw.stations(P, car)
    surf = cw.Surface()
    offs = np.arange(-cw.ACROSS, cw.ACROSS + 1e-9, cw.STEP)

    def cells(st):
        n = len(st["e"])
        M = np.zeros((n, len(offs)), dtype=np.uint8)
        for a in range(0, n, 20000):
            b = min(n, a + 20000)
            M[a:b] = surf.at(st["x"][a:b, None] + st["nx"][a:b, None] * offs, st["y"][a:b, None] + st["ny"][a:b, None] * offs)
        return M
    pick = set(car)
    if box:
        inside = (st["x"] >= box[0]) & (st["x"] <= box[2]) & (st["y"] >= box[1]) & (st["y"] <= box[3])
        pick &= set(st["e"][inside].tolist())
    if priority in ("tram", "main"):
        main = {e for e in pick if cl[E["cls"][e]].replace("_link", "") in ("motorway", "trunk", "primary", "secondary", "tertiary")}
        # an edge with a track along it, on its carriageway
        cross = cw.cross_lines(st)
        tracks = [shapely.LineString(cw.points(x)) for x in G["edges"]["xy"]]
        ta, _, toff, _ = cw.crossings(st, cross, tracks)
        near = np.abs(toff) <= 12.0
        tram = set(st["e"][ta[near]].tolist())
        pick &= (tram | main) if priority == "main" else tram
    st, where = cw.stations(P, sorted(pick))
    M = cells(st)
    has = (M & 1).any(axis=1)
    above = defaultdict(list)
    polys = cw.survey_above()
    if polys and len(st["e"]):
        ia, _, a0, a1 = cw.intervals(st, cw.cross_lines(st), polys)
        for k, a, b in zip(ia.tolist(), a0.tolist(), a1.tolist()):
            above[k].append((a, b))
    log(f"lane_marks: {len(where)} edges, {len(st['e'])} stations, {int(has.sum())} with a road cell across, "
        f"{len(above)} under a level over the road")
    return {"st": st, "where": where, "M": M, "offs": offs, "E": E, "roads": R["build"], "above": above, "has": has}


def road_mask(o, cells, offs, step, above=()):
    """The offsets `o` that are the carriageway's: a road cell of the street surface (cells at `offs`, `step` m apart),
    not under a level over the road."""
    j = np.clip(np.round((o - offs[0]) / step).astype(int), 0, len(offs) - 1)
    road = (cells[j] & 1).astype(bool)
    for a, b in above:
        road &= ~((o >= a - 0.5) & (o <= b + 0.5))
    return road


def tiles_of(pl):
    """The tiles the plan's stations need: {(i, j)}."""
    st, has = pl["st"], pl["has"]
    need = set()
    k = np.flatnonzero(has)
    road = (pl["M"][k] & 1).astype(bool)
    lo = pl["offs"][road.argmax(axis=1)] - 0.5
    hi = pl["offs"][road.shape[1] - 1 - road[:, ::-1].argmax(axis=1)] + 0.5
    for o in (lo, hi):
        for a in (-ALONG, ALONG):
            X = st["x"][k] + st["nx"][k] * o - st["ny"][k] * a
            Y = st["y"][k] + st["ny"][k] * o + st["nx"][k] * a
            need |= set(zip(np.floor(X / TILE).astype(int).tolist(), np.floor(Y / TILE).astype(int).tolist()))
    return need


def read(pl, photo, log=print):
    """Every planned station's marks: {edge: [None or {"lo", "hi", "dark", "marks": [(offset, presence, width, run)]}]}
    and the counts."""
    import carriageway as cw
    st, M, offs = pl["st"], pl["M"], pl["offs"]
    n = Counter()
    out = {}
    order = sorted(pl["where"], key=lambda e: (int(st["x"][pl["where"][e][0]] // 500), int(st["y"][pl["where"][e][0]] // 500)))
    t0 = time.perf_counter()
    for done, e in enumerate(order):
        a, b = pl["where"][e]
        rows, meta = [], []
        for k in range(a, b):
            cells = M[k]
            if not (cells & 1).any():
                rows.append(None)
                meta.append(None)
                n["no road cell"] += 1
                continue
            js = np.flatnonzero(cells & 1)
            lo, hi = float(offs[js[0]]) - 0.5, float(offs[js[-1]]) + 0.5
            X, Y, o = frame(float(st["x"][k]), float(st["y"][k]), float(st["nx"][k]), float(st["ny"][k]), cw.ACROSS)
            keep = (o >= lo) & (o <= hi)
            S = photo.at(X[:, keep], Y[:, keep])
            if S is None:
                rows.append(None)
                meta.append(None)
                n["no photo"] += 1
                continue
            road = road_mask(o[keep], cells, offs, cw.STEP, pl["above"].get(k, ()))
            if pl["above"].get(k):
                n["under a level over the road"] += 1
            found, dark, symbols = ridges(S, o[keep], road)
            found, gone, hatch = no_hatching(found)
            n["hatching marks"] += gone
            n["arrows' and words' marks"] += len(symbols)
            n["stations with an arrow or a word"] += bool(symbols)
            n["stations with hatching"] += bool(hatch)
            rows.append(found)
            meta.append((lo, hi, dark, symbols_at(symbols), hatch))
            n["read"] += 1
        chained = chain(rows)
        out[e] = [None if m is None else {"lo": m[0], "hi": m[1], "dark": m[2], "marks": c, "arrows": m[3], "hatch": m[4]}
                  for m, c in zip(meta, chained)]
        if done and done % 2000 == 0:
            log(f"lane_marks: {done} of {len(order)} edges, {n['read']} stations, {photo.asked} tiles asked, "
                f"{time.perf_counter() - t0:.0f} s")
    for rows in out.values():
        for r in rows:
            if r:
                n["marks"] += len(r["marks"])
                n["marks in a line of two stations or more"] += sum(1 for m in r["marks"] if m[4] >= 2)
                n["of them read in shade"] += sum(1 for m in r["marks"] if m[4] >= 2 and m[3])
                n["stations with such a line"] += any(m[4] >= 2 for m in r["marks"])
                n["stations mostly in shade"] += r["dark"] > 0.5
                n["of them with such a line"] += r["dark"] > 0.5 and any(m[4] >= 2 for m in r["marks"])
    return out, dict(n)


def write(pl, marks, numbers, flight, path=OUT):
    st, E = pl["st"], pl["E"]
    ways = defaultdict(list)
    for e, rows in marks.items():
        a, _ = pl["where"][e]
        for q, r in enumerate(rows):
            if r is None:
                continue
            k = a + q
            head = math.degrees(math.atan2(float(st["nx"][k]), -float(st["ny"][k])))   # (the edge's direction: the normal turned left)
            flat = []
            for off, p, w, shade, run in r["marks"]:
                flat += [int(round(off * 100)), int(round(p * 100)), int(round(w * 100)), int(run), int(shade)]
            ways[str(E["way"][e])].append([int(round(float(st["x"][k]) * 100)), int(round(float(st["y"][k]) * 100)),
                                           int(round(head * 10)) % 3600, int(round(r["lo"] * 100)), int(round(r["hi"] * 100)),
                                           int(round(r["dark"] * 100)), flat,
                                           [int(round(v * 100)) for v in r.get("arrows", ())],
                                           [int(round(v * 100)) for span in r.get("hatch", ()) for v in span]])
    doc = {"format": 2, "roads": pl["roads"], "station": 10.0, "flight": flight, "px": PX, "source": FLIGHTS[flight][1],
           "counts": numbers, "ways": dict(sorted(ways.items()))}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with replacing(path, "wb") as f:
        with gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as z:
            z.write(json.dumps(doc, separators=(",", ":")).encode("utf-8"))
    if os.path.abspath(path) == os.path.abspath(OUT):
        prov = {"source": FLIGHTS[flight][0], "flight": FLIGHTS[flight][1], "licence": "CC BY 4.0, IPR Praha",
                "read": time.strftime("%Y-%m-%d"), "tool": "tools/lane_marks.py", "px": PX, "stations": numbers.get("read", 0),
                "note": "the photo's tiles are not kept in the snapshot: this reading of them is"}
        with replacing(os.path.join(os.path.dirname(path), "provenance.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(prov, f, ensure_ascii=False, indent=1)
            f.write("\n")
    return os.path.getsize(path)


def to_raw(photo, need, root=None):
    """The tiles `need` that the cache holds, linked (copied where a link cannot be made) into raw/ortho-tiles/<flight>/,
    and the folder's record of every flight there: (tiles there now, their bytes)."""
    import shutil
    root = root or RAW_TILES
    dst = os.path.join(root, photo.flight)
    os.makedirs(dst, exist_ok=True)
    for i, j in sorted(need):
        src, to = os.path.join(photo.dir, f"{i}_{j}.jpg"), os.path.join(dst, f"{i}_{j}.jpg")
        if os.path.exists(src) and not os.path.exists(to):
            try:
                os.link(src, to)
            except OSError:
                shutil.copyfile(src, to)
    record = {"licence": "CC BY 4.0, datový podklad © IPR Praha", "tool": "tools/lane_marks.py",
              "tile": f"{TILE:.0f} m squares of the city frame (tools/geo.py): <i>_<j>.jpg covers x in [i, i + 1) * {TILE:.0f} m, y likewise, "
                      f"north up, {PX} m a pixel, the JPEG as the service sent it (compressionQuality 90)",
              "flights": {}}
    n = size = 0
    for flight in sorted(os.listdir(root)):
        d = os.path.join(root, flight)
        if not os.path.isdir(d) or flight not in FLIGHTS:
            continue
        files = [f for f in os.listdir(d) if f.endswith(".jpg")]
        days = sorted({time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(os.path.join(d, f)))) for f in files})
        b = sum(os.path.getsize(os.path.join(d, f)) for f in files)
        record["flights"][flight] = {"service": FLIGHTS[flight][0], "taken": FLIGHTS[flight][1],
                                     "taken, in IPR's words": FLIGHT_WORDS.get(flight, ""),
                                     "fetched": [days[0], days[-1]] if days else [], "tiles": len(files), "bytes": b}
        n, size = n + len(files), size + b
    with replacing(os.path.join(root, "provenance.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(record, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return n, size


def load(path=OUT):
    """The file, or None where there is none (the division then goes by its rules alone)."""
    if not os.path.exists(path):
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def strip_picture(pl, photo, x0, y0, out, strips=None):
    """The street straightened at the planned station nearest (x0, y0), the way it runs up the picture, 4 px a DO
    across and a DA along; under it a tick per mark (its height the presence; yellow in a line of two stations, grey
    alone), the read extent in red. strips: [(kind, direction, from, to)] drawn over it as boxes (the division's)."""
    from PIL import Image, ImageDraw
    import carriageway as cw
    st = pl["st"]
    d2 = (st["x"] - x0) ** 2 + (st["y"] - y0) ** 2
    d2[~pl["has"]] = 1e18
    k = int(np.argmin(d2))
    e = int(st["e"][k])
    marks, _ = read({**pl, "where": {e: pl["where"][e]}}, photo, log=lambda *_: None)
    r = marks[e][k - pl["where"][e][0]]
    if r is None:
        raise SystemExit("lane_marks: no photo or no road cell at that station")
    X, Y, o = frame(float(st["x"][k]), float(st["y"][k]), float(st["nx"][k]), float(st["ny"][k]), cw.ACROSS)
    keep = (o >= r["lo"] - 2) & (o <= r["hi"] + 2)
    S = photo.at(X[:, keep], Y[:, keep])
    ok = o[keep]
    view = np.clip(S, 0, 255).astype(np.uint8)[::-1]
    sc = 4
    im = Image.fromarray(view).resize((view.shape[1] * sc // 2, view.shape[0] * sc), Image.BILINEAR)
    w, h = im.size
    canvas = Image.new("RGB", (w, h + 48), (20, 20, 20))
    canvas.paste(im, (0, 24))
    d = ImageDraw.Draw(canvas)
    px = lambda off: (off - ok[0]) / DO * sc / 2   # noqa: E731
    rgb = lambda c: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))   # noqa: E731
    for kind, dr, a, b in strips or ():
        col = rgb(cw.READ_COLORS.get(kind, cw.COLORS[kind]))
        d.rectangle([px(a) + 1, 2, px(b) - 1, 21], outline=col, width=2)
        d.text((px((a + b) / 2) - 3, 6), {1: "^", -1: "v", 0: "="}[dr] if kind in ("drive", "bus") else kind[0], fill=col)
    for off, p, _, shade, run in r["marks"]:
        d.line([px(off), h + 25, px(off), h + 25 + 22 * min(1.0, p * 1.5)],
               fill=((120, 200, 255) if shade else (255, 255, 0)) if run >= 2 else (150, 150, 150), width=2)
    for c in (r["lo"], r["hi"]):
        d.line([px(c), h + 25, px(c), h + 47], fill=(255, 60, 60), width=1)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    canvas.save(out)
    return out, k, r


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--priority", choices=("tram", "main", "all"), help="which streets: those with a track, those and "
                    "the main ones, or every surveyed one")
    ap.add_argument("--box", help="x0,y0,x1,y1 in the city frame: the edges with a station in it (write --box=...)")
    ap.add_argument("--flight", choices=sorted(FLIGHTS), default="leafoff")
    ap.add_argument("--out", help="write here instead of raw/lane-marks/marks.json.gz")
    ap.add_argument("--no-fetch", action="store_true", help="the cached tiles only: a station without its tiles is not read")
    ap.add_argument("--tiles", action="store_true", help="count the tiles needed and those cached; reads nothing")
    ap.add_argument("--cache", help="the tiles' folder (TRAMDATA_CACHE/ortho-tiles, else reports/ortho-tiles)")
    ap.add_argument("--to-raw", action="store_true", help="link the planned streets' cached tiles into raw/ortho-tiles/ "
                    "and write its record; fetches and reads nothing")
    ap.add_argument("--strip", help="x,y: the straightened street at the nearest station, to --strip-out")
    ap.add_argument("--strip-out")
    ap.add_argument("--json", help="the counts, written here")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    box = [float(v) for v in a.box.split(",")] if a.box else None
    photo = Photo(a.flight, a.cache, fetch=not a.no_fetch)
    if a.strip:
        x0, y0 = (float(v) for v in a.strip.split(","))
        pl = plan(None, [x0 - 60, y0 - 60, x0 + 60, y0 + 60])
        out, k, r = strip_picture(pl, photo, x0, y0, a.strip_out or os.path.join(ROOT, "reports", "places", f"marks_{x0:.0f}_{y0:.0f}.png"))
        print(out)
        print(" ".join(f"{off:+.2f} m ({p:.0%}, {w:.2f} m, run {run}{', shade' if shade else ''})"
                   for off, p, w, shade, run in r["marks"]) or "no marks")
        return 0
    if not (a.priority or box):
        raise SystemExit("lane_marks: say which streets: --priority tram|main|all, or --box")
    if box and not a.out and not a.tiles and not a.to_raw:
        raise SystemExit("lane_marks: a --box reading is not the city's file: give --out")
    pl = plan(a.priority, box)
    need = tiles_of(pl)
    have = sum(1 for i, j in need if photo.has(i, j))
    print(f"lane_marks: {len(need)} tiles of {TILE:.0f} m, {have} cached in {photo.dir}")
    if a.to_raw:
        n, size = to_raw(photo, need)
        print(f"lane_marks: raw/ortho-tiles/ holds {n} tiles, {size / 2**30:.2f} GB, and provenance.json")
        return 0
    if a.tiles:
        return 0
    t0 = time.perf_counter()
    marks, numbers = read(pl, photo)
    numbers["tiles asked"] = photo.asked
    numbers["seconds"] = round(time.perf_counter() - t0, 1)
    numbers["bytes"] = write(pl, marks, numbers, a.flight, a.out or OUT)
    text = json.dumps(numbers, indent=1, ensure_ascii=False)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
