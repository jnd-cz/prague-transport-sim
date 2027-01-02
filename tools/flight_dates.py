# SPDX-License-Identifier: AGPL-3.0-or-later
"""The days an orthophoto can have been flown on, told from the shadows in it (#735): a check of the date its
provider states, which two of IPR's services have wrong (docs/knowledge.md, What the orthophoto tells of its day).

    python -P -E tools/flight_dates.py --flight leafoff                  # the days that fit, the clock time per place
    python -P -E tools/flight_dates.py --flight summer --claim 2026-08-12 --claim 2024-06-08   # which of these fit
    python -P -E tools/flight_dates.py --flight leafoff --at=850,-4150   # one place (the city frame, its middle)

Nothing is fetched: it reads the tiles tools/lane_marks.py has (raw/ortho-tiles/, the machine's cache) and IPR's 1 m
surface and terrain (raw/). Where buildings stand over open level ground it throws their shadows for a sun at every
azimuth and height and keeps the sun whose shade matches the photo's dark ground best, within EDGE metres of the shade's
edge. Azimuth and height give the sun's declination, and that the day; the azimuth gives the clock time.

What it cannot tell: **the year** (the sun repeats), which of the **two days** a year with the same sun (April or
September: the trees say), and much about June, when the declination stands still for weeks. So it prints every day that
fits. TOLERANCE is measured on flights of known days, not derived. The surface is of spring 2026: on an older flight a
place built since fits badly and is left out (FIT).

Half a minute on six cores for 12 places. Exit code 1 where a claimed day does not fit. The report goes to reports/flight-dates/<flight>.json (scratch)."""
import argparse
import datetime as dt
import json
import math
import os
import sys
from multiprocessing import Pool
from zoneinfo import ZoneInfo

import numpy as np
from scipy.ndimage import binary_erosion, gaussian_filter, maximum_filter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "flight-dates")
PRAGUE = ZoneInfo("Europe/Prague")
SIDE = 3             # tiles of 100 m a place is across
CELL = 0.5           # m: the grid the sun is fitted on (the search before it: 1 m)
REACH = 90.0         # m: how far toward the sun an obstacle is looked for
HEIGHTS = (30.0, 65.0)     # degrees over the horizon searched: no flight is made under a lower sun
AZIMUTHS = (100.0, 275.0)  # degrees from grid north searched: 06:30 to 17:00 of true solar time in April
TALL = 8.0           # m: what throws a shadow that is read (a car's or a hedge's is too short to measure)
HIGHEST = 60.0       # m: a place with anything higher is not taken: its shadow would leave REACH
LEVEL = 0.35         # m: surface and terrain within this are open ground
SLOPE = 0.12         # rise over run: ground steeper than this is not read
# m: how far the surface's buildings reach out over their true walls (made by matching images, in 1 m cells). Measured:
# with 0.75 the sun came out 0.4 to 0.7 degrees too high on each of three flights of known days (April and August 2026,
# April 2024), with 1.75 0.7 to 1.0 too low
BULGE = 1.15
EDGE = 4.0           # m either side of the thrown shade's edge the brightness is compared
FIT = 0.5            # the least correlation of thrown shade and dark ground a place counts with
TOLERANCE = 0.8      # degrees of declination
LEAST = 4            # places: under this many no day is ruled out


# ---- the sun -----------------------------------------------------------------------------------------------------
def sun(when, lat, lon):
    """(azimuth from true north, height with refraction, declination) in degrees at an aware datetime: Meeus's low
    precision series, good to 0.01 degrees."""
    jd = when.timestamp() / 86400 + 2440587.5
    c = (jd + 69 / 86400 - 2451545) / 36525   # (69 s: terrestrial time ahead of UTC)
    mean = (280.46646 + c * (36000.76983 + .0003032 * c)) % 360
    m = math.radians(357.52911 + c * (35999.05029 - .0001537 * c))
    centre = ((1.914602 - c * .004817) * math.sin(m) + .019993 * math.sin(2 * m) + .000289 * math.sin(3 * m))
    node = math.radians(125.04 - 1934.136 * c)
    lam = math.radians(mean + centre - .00569 - .00478 * math.sin(node))
    tilt = math.radians(23.439291 - .0130042 * c + .00256 * math.cos(node))
    dec = math.asin(math.sin(tilt) * math.sin(lam))
    ra = math.atan2(math.cos(tilt) * math.sin(lam), math.cos(lam))
    hour = math.radians((280.46061837 + 360.98564736629 * (jd - 2451545) + lon) % 360) - ra
    p = math.radians(lat)
    up = math.degrees(math.asin(math.sin(p) * math.sin(dec) + math.cos(p) * math.cos(dec) * math.cos(hour)))
    if up > -1:
        up += 1.02 / math.tan(math.radians(up + 10.3 / (up + 5.11))) / 60
    az = math.atan2(-math.sin(hour), math.tan(dec) * math.cos(p) - math.sin(p) * math.cos(hour))
    return math.degrees(az) % 360, up, math.degrees(dec)


def declination(az, up, lat):
    """The sun's declination from where it stands (true azimuth, height), degrees."""
    a, e, p = math.radians(az), math.radians(up), math.radians(lat)
    return math.degrees(math.asin(math.sin(p) * math.sin(e) + math.cos(p) * math.cos(e) * math.cos(a)))


def clock(day, az, lat, lon):
    """The moment of the day the sun stands at a true azimuth, as Prague's time."""
    lo = dt.datetime(day.year, day.month, day.day, 4, tzinfo=dt.timezone.utc)
    hi = lo + dt.timedelta(hours=14)
    for _ in range(20):
        mid = lo + (hi - lo) / 2
        if sun(mid, lat, lon)[0] < az:
            lo = mid
        else:
            hi = mid
    return lo.astimezone(PRAGUE)


def noon_declination(day):
    return sun(dt.datetime(day.year, day.month, day.day, 11, tzinfo=dt.timezone.utc), 50.08, 14.43)[2]


def spans(dec, tolerance, year):
    """The days of a year whose sun has the declination within the tolerance: [(first, last)], one span or two."""
    out, day = [], dt.date(year, 1, 1)
    while day.year == year:
        if abs(noon_declination(day) - dec) <= tolerance:
            if out and out[-1][1] == day - dt.timedelta(1):
                out[-1] = (out[-1][0], day)
            else:
                out.append((day, day))
        day += dt.timedelta(1)
    return out


# ---- the shadows -------------------------------------------------------------------------------------------------
def inside(shape, az, cell):
    """The part of a picture (two slices) from where the whole REACH toward a grid azimuth lies in it: elsewhere what
    throws the shade may be off it. Rows go south."""
    a = math.radians(az)
    down, right = -math.cos(a) * REACH / cell, math.sin(a) * REACH / cell
    h, w = shape
    return (slice(max(0, math.ceil(-down)), min(h, h - math.ceil(down) - 1)),
            slice(max(0, math.ceil(-right)), min(w, w - math.ceil(right) - 1)))


def horizon(surface, ground, az, cell):
    """For every point of inside() toward a grid azimuth: the steepest rise to an obstacle within REACH (rise over run)
    and that obstacle's height over the point."""
    a = math.radians(az)
    rows, cols = inside(surface.shape, az, cell)
    z = ground[rows, cols]
    best, top = np.full(z.shape, -1, np.float32), np.zeros(z.shape, np.float32)
    rise, part = np.empty(z.shape, np.float32), np.empty(z.shape, np.float32)
    late = cell / 2 + .5   # (a roof is met half a step and half a cell of the surface behind its edge on average)
    for t in np.arange(1.0, REACH, cell):
        down, right = -math.cos(a) * t / cell, math.sin(a) * t / cell
        r, c = math.floor(down), math.floor(right)
        fr, fc = down - r, right - c
        np.negative(z, out=rise)
        for dr, dc, share in ((0, 0, (1 - fr) * (1 - fc)), (0, 1, (1 - fr) * fc), (1, 0, fr * (1 - fc)), (1, 1, fr * fc)):
            if share > 1e-6:
                np.multiply(surface[rows.start + r + dr:rows.stop + r + dr, cols.start + c + dc:cols.stop + c + dc],
                            np.float32(share), out=part)
                rise += part
        run = np.float32(t - late + BULGE)
        m = np.greater(rise, np.multiply(best, run, out=part))
        np.copyto(top, rise, where=m)
        rise /= run
        np.copyto(best, rise, where=m)
    return best, top


def near(mask, cells):
    return maximum_filter(mask.view(np.uint8), size=2 * cells + 1, mode="constant").view(bool)


def matches(dark, surface, ground, level, az, ups, cell):
    """How well the shade thrown by a sun at a grid azimuth and each height matches the dark ground: the correlation
    near the shade's edge, -1 where there is too little of it."""
    part = inside(level.shape, az, cell)
    steep, top = horizon(surface, ground, az, cell)
    m, dark = level[part], dark[part]
    r, out = int(round(EDGE / cell)), []
    for up in ups:
        shade = steep > math.tan(math.radians(up))
        edge = near(shade & m & (top > TALL), r) & near(~shade & m, r) & m
        k = shade[edge]
        few = min(int(k.sum()), int((~k).sum())) * cell * cell < 60   # (m2 of either)
        out.append(-1.0 if few else float(np.nan_to_num(np.corrcoef(dark[edge], k)[0, 1], nan=-1.0)))
    return out


def fit(photo, surface, ground, cell=CELL):
    """(correlation, grid azimuth, height) of the sun whose shade matches the photo's (grey, 0 to 255) best. All three
    arrays are of one grid, rows going south, `cell` metres apart."""
    smooth = gaussian_filter(ground, 1 / cell)
    dy, dx = np.gradient(smooth, cell)
    level = (np.abs(surface - ground) < LEVEL) & (np.hypot(dx, dy) < SLOPE)
    level = binary_erosion(level, iterations=max(1, int(.5 / cell)))
    dark = -np.log(gaussian_filter(photo.astype(np.float32), .25 / cell) + 4)
    n = int(round(1 / cell))
    coarse = [a[n // 2::n, n // 2::n] for a in (dark, surface, ground, level)]
    best = (-1.0, 180.0, 45.0)
    ups = np.arange(HEIGHTS[0], HEIGHTS[1] + .1, 2.0)
    for az in np.arange(AZIMUTHS[0], AZIMUTHS[1] + .1, 5.0):
        best = max(best, max(zip(matches(*coarse, az, ups, cell * n), [float(az)] * len(ups), ups.tolist())))
    for d_az, d_up, k in ((1.5, .5, 2), (.5, .15, 3)):   # (two finer looks round the best so far)
        ups = best[2] + d_up * np.arange(-2 * k, 2 * k + 1)
        azs = best[1] + d_az * np.arange(-k, k + 1)
        rows = [(az, matches(dark, surface, ground, level, az, ups, cell)) for az in azs]
        best = max((v, float(az), float(u)) for az, r in rows for v, u in zip(r, ups))
    return best


# ---- the places --------------------------------------------------------------------------------------------------
def worth(h):
    """How much a place's shadows can tell, from its heights over the terrain at points and 1 m beside them [2, ...]: open
    ground times flat roofs over 2 * TALL (a crown is not flat); 0 for a place with something over HIGHEST, no data, or
    next to nothing of either."""
    if not np.isfinite(h).all() or h.max() > HIGHEST:
        return 0.0
    roofs = float(((h[0] > 2 * TALL) & (np.abs(h[1] - h[0]) < .2)).mean())
    level = float((np.abs(h[0]) < LEVEL).mean())
    return roofs * level if .01 < roofs < .3 and level > .3 else 0.0


def choose(tiles, heights, count):
    """The places most worth reading, [(i, j)] by their south-west tile, none sharing a tile with another. `heights`
    gives a place's heights over the terrain."""
    full = sorted(t for t in tiles if all((t[0] + a, t[1] + b) in tiles for a in range(SIDE) for b in range(SIDE)))
    ranked = sorted(((worth(heights(i, j)), i, j) for i, j in full), reverse=True)
    out = []
    for w, i, j in ranked:
        if w > 0 and len(out) < count and all(abs(i - a) >= SIDE or abs(j - b) >= SIDE for a, b in out):
            out.append((i, j))
    return out


class City:
    """The photo's cached tiles and IPR's two rasters, read by place."""

    def __init__(self, flight, cache=None):
        from geo import ORIGIN, Frame
        from ipr_dsm import IprDsm
        from ipr_dtm import IprDtm
        from lane_marks import TILE, Photo
        self.photo = Photo(flight, cache=cache, fetch=False)
        self.origin, self.frame, self.tile = ORIGIN, Frame(), TILE
        self.surface, self.terrain = IprDsm(), IprDtm()

    def tiles(self):
        out = set()
        for d in {self.photo.raw, self.photo.dir}:
            for f in os.listdir(d) if os.path.isdir(d) else ():
                if f.endswith(".jpg"):
                    out.add(tuple(int(v) for v in f[:-4].split("_")))
        return out

    def grid(self, i, j, cell, east=0.0):
        n = int(round(SIDE * self.tile / cell))
        x = i * self.tile + (np.arange(n) + .5) * cell + east
        y = (j + SIDE) * self.tile - (np.arange(n) + .5) * cell
        X, Y = np.meshgrid(x, y)
        E, N = X + self.origin[0], Y + self.origin[1]
        return self.surface.sample(E, N), self.terrain.sample(E, N)

    def heights(self, i, j):
        (s, g), (s1, g1) = self.grid(i, j, 10.0), self.grid(i, j, 10.0, 1.0)
        return np.stack([s - g, s1 - g1])

    def picture(self, i, j, cell):
        from PIL import Image
        n = int(round(self.tile / cell))
        out = np.zeros((SIDE * n, SIDE * n), np.float32)
        for a in range(SIDE):
            for b in range(SIDE):
                with Image.open(self.photo.path(i + a, j + b)) as im:
                    grey = im.convert("L").resize((n, n), Image.BOX)
                out[(SIDE - 1 - b) * n:(SIDE - b) * n, a * n:(a + 1) * n] = np.asarray(grey)
        return out

    def turn(self, x, y):
        """What a grid azimuth lacks to the true one there, degrees (Krovak's grid is turned by 7.8 in Prague)."""
        (a, b), (c, d) = self.frame.ll(x, y), self.frame.ll(x, y + 100)
        return math.degrees(math.atan2((d - b) * math.cos(math.radians(a)), c - a))

    def read(self, i, j):
        s, g = self.grid(i, j, CELL)
        r, az, up = fit(self.picture(i, j, CELL), s, g)
        x, y = (i + SIDE / 2) * self.tile, (j + SIDE / 2) * self.tile
        lat, lon = (float(v) for v in self.frame.ll(x, y))
        az = (az + self.turn(x, y)) % 360
        return {"x": x, "y": y, "lat": round(lat, 5), "lon": round(lon, 5), "fit": round(r, 3), "azimuth": round(az, 2),
                "height": round(up, 2), "declination": round(declination(az, up, lat), 2)}


CITY = None


def _open(flight, cache):
    global CITY
    CITY = City(flight, cache)   # (each worker its own: an open file's place is shared over a fork)


def _read(place):
    return CITY.read(*place)


# ---- the verdict ------------------------------------------------------------------------------------------------
def judge(places, claims, year):
    """What the places say together: the median declination, its tolerance (TOLERANCE, or twice the median's error where
    the places disagree more), the days that fit and, per claimed day, whether it is one of them."""
    good = [p for p in places if p["fit"] >= FIT]
    out = {"places": len(places), "read": len(good), "spans": [], "claims": {}}
    if not good:
        return out
    d = np.array([p["declination"] for p in good])
    dec = float(np.median(d))
    error = float(1.25 * d.std(ddof=1) / math.sqrt(len(d))) if len(d) > 1 else None
    tol = max(TOLERANCE, 2 * (error or 0))
    out.update(declination=round(dec, 2), error=None if error is None else round(error, 2), tolerance=round(tol, 2),
               spans=[[a.isoformat(), b.isoformat()] for a, b in spans(dec, tol, year)])
    for c in claims:
        off = dec - noon_declination(c)
        says = "fits" if abs(off) <= tol else "does not fit" if len(good) >= LEAST else "too few places to rule it out"
        out["claims"][c.isoformat()] = {"off": round(off, 2), "says": says}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--flight", default="leafoff",
                    help="a flight of tools/lane_marks.py FLIGHTS (leafoff, summer, leafoff2024 …)")
    ap.add_argument("--claim", action="append", default=[], type=dt.date.fromisoformat, metavar="YYYY-MM-DD",
                    help="a day to check; may be repeated")
    ap.add_argument("--at", action="append", default=[], metavar="X,Y",
                    help="a place's middle in the city frame instead of the best places")
    ap.add_argument("--places", type=int, default=12)
    ap.add_argument("--jobs", type=int, default=min(6, os.cpu_count() or 1))
    ap.add_argument("--cache", help="the tiles' folder (as tools/lane_marks.py)")
    args = ap.parse_args(argv)
    from lane_marks import FLIGHTS
    if args.flight not in FLIGHTS:
        ap.error(f"no flight {args.flight}: {', '.join(FLIGHTS)}")
    city = City(args.flight, args.cache)
    tiles = city.tiles()
    if args.at:
        places = [tuple(round(float(v) / city.tile - SIDE / 2) for v in at.split(",")) for at in args.at]
        lacking = [(i, j) for i, j in places
                   if any((i + a, j + b) not in tiles for a in range(SIDE) for b in range(SIDE))]
        if lacking:
            raise SystemExit(f"flight_dates: no cached {args.flight} photo for all of {lacking} (tools/lane_marks.py "
                             "fetches tiles)")
    else:
        places = choose(tiles, city.heights, args.places)
    if not places:
        raise SystemExit(f"flight_dates: no place of {SIDE} x {SIDE} cached tiles with tall buildings over open ground "
                         f"({len(tiles)} tiles of {args.flight})")
    with Pool(min(args.jobs, len(places)), initializer=_open, initargs=(args.flight, args.cache)) as pool:
        rows = pool.map(_read, places, chunksize=1)
    year = args.claim[0].year if args.claim else dt.date.today().year
    v = judge(rows, args.claim, year)
    fitting = [c for c in args.claim if v["claims"].get(c.isoformat(), {}).get("says") == "fits"]
    day = fitting[0] if fitting else dt.date.fromisoformat(v["spans"][0][0]) if v["spans"] else None
    print(f"{args.flight}: {len(tiles)} cached tiles, {len(rows)} places"
          + (f"; clock times as on {day}" if day else ""))
    for p in sorted(rows, key=lambda p: -p["fit"]):
        p["clock"] = clock(day, p["azimuth"], p["lat"], p["lon"]).strftime("%H:%M") if day else None
        print(f"  {p['lat']:.5f} N {p['lon']:.5f} E  fit {p['fit']:.2f}  azimuth {p['azimuth']:5.1f}"
              f"  height {p['height']:4.1f}"
              f"  declination {p['declination']:5.1f}  {p['clock'] or ''}{'' if p['fit'] >= FIT else '  (left out)'}")
    if v["read"]:
        print(f"declination {v['declination']} +- {v['tolerance']} from {v['read']} places; the days that fit, in any year: "
              + ", ".join(f"{a[5:]} to {b[5:]}" for a, b in v["spans"]))
        for c, r in v["claims"].items():
            print(f"  {c}: {r['says']} ({r['off']:+.1f} degrees)")
    else:
        print("no place could be read")
    os.makedirs(OUT, exist_ok=True)
    with replacing(os.path.join(OUT, f"{args.flight}.json"), "w", encoding="utf-8") as f:
        json.dump({"flight": args.flight, **v, "rows": rows}, f, indent=1)
    return 1 if any(r["says"] == "does not fit" for r in v["claims"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
