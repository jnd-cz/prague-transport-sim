#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A ride's steady drive and brake steps from a phone's accelerometer and its GPS track, against the model's (#1016).
The #1007 comparison of the TR 37's brake steps (docs/research/tram-types.md § 2) was done by hand before.

    python -I tools/ride_log.py RIDE.csv RIDE.gpx                 # gForce (~117 Hz, in g) with its GPX (1 Hz, speed)
    python -I tools/ride_log.py RIDE.csv RIDE.gpx --saved 15:44:38 # the CSV's save time in UTC, when its name has none
    python -I tools/ride_log.py RIDE.zip                          # a Sensor Logger export: every sensor on one clock
    python -P -E tools/ride_log.py RIDE.csv RIDE.gpx --gradient terrain   # the gradient from IPR's 1 m terrain
    python -I tools/ride_log.py ... --json OUT.json               # the pieces and the alignment as JSON

What it does, in order:
1. **Aligns** the phone with the GPS track. gForce names its file by its save time, not its start, and keeps its own
   clock: the phone's 1 Hz forward acceleration is correlated with the GPS's (the speed's central difference) over
   ±180 s round the start the save time gives; the best offset and the axis's sign follow. A Sensor Logger export has
   one clock and needs none, only the axis (the one of the two level axes that correlates best).
2. **Zeroes** the forward axis at each stand (≥ 4 s of low vertical vibration: the 2 s spread of the vertical axis
   under 1.6× its lowest decile), between stands linearly. An accelerometer reads the specific force: the tram's
   acceleration plus G × the grade (uphill +), which is the drive's or the brake's force a unit of mass less the
   running resistance: what a step sets, on any slope. A brake holding speed down a 2 % descent reads 0.2 m/s². So the
   grade is not taken out on the move, but at a stand the reading is the phone's mounting bias plus G × the stand's
   grade (about 0.1 m/s² a per cent): with --gradient the stand's grade is taken out of it, so that the zero is the
   bias alone (`terrain`: IPR's 1 m bare-earth raster at the GPS positions, through tools/geo.py and tools/ipr_dtm.py,
   numpy and pyproj, wrong on a bridge or in a tunnel; `baro`: the barometer's relative altitude). The grade at a point
   is the slope of the heights within ±GRADE_REACH m of travel round it, and each piece reports its own.
3. **Finds steady pieces:** smoothed over 1 s, braking (or driving) over 0.15 m/s², within ±0.05 m/s² of their median
   for ≥ 2 s, off the stands; each with its speed and grade.
4. **Compares** them with the model's steps (MODEL: src/tr37.js's currents, tools/test_ride_log.py holds them in step,
   through the model's current–deceleration curve with 40 passengers, docs/research/tram-types.md § 2).

Stdlib only, but --gradient terrain. The ride files lie in raw/reference/rides/ (raw/reference/SOURCES.md).
"""
import argparse
import csv
import io
import json
import math
import os
import re
import statistics as st
import sys
import zipfile
from datetime import datetime, timedelta, timezone

G = 9.81
STAND_S, VIB_K = 4.0, 1.6  # (a stand: s of low vibration; under this × the lowest decile of the 2 s spread)
LEVEL, TOL, STEADY_S = 0.15, 0.05, 2.0  # (m/s²: a piece's least level, its spread round its median; its least s)
SEARCH = 180  # (s: the offsets tried round the save time's start)
GRADE_REACH = 15.0  # (m of travel each side of a point whose heights give its grade)
# The model's steps (src/tr37.js `brakeCurrent`, `driveCurrent`) and what they give through its current-deceleration
# curve with 40 passengers, and the brake steps it had until #1015, scaled from the drive's, the same way: the decelerations are
# docs/research/tram-types.md § 2's (#1007, [D]); tools/test_ride_log.py holds the currents to src/tr37.js
# and the decelerations to its motor chart
MODEL = {
    "brake": {"current": [140, 170, 210, 250, 350], "decel": [0.27, 0.38, 0.58, 0.72, 1.11]},
    "former": {"current": [160, 211, 262, 306, 350], "decel": [0.33, 0.59, 0.77, 0.93, 1.11]},
    "drive": {"current": [220, 290, 360, 420, 480]},
}
COAST = 0.07  # (m/s²: coasting's deceleration, the same source)


# ------------------------------------------------------------------ reading

def gpx(text):
    """A GPX track's points as dicts {t (UTC s of the epoch), lat, lon, ele, speed (m/s or None)}, in order."""
    out = []
    for m in re.finditer(r"<trkpt\s+lat=\"([-\d.]+)\"\s+lon=\"([-\d.]+)\"\s*>(.*?)</trkpt>", text, re.S):
        body = m.group(3)
        tm = re.search(r"<time>([^<]+)</time>", body)
        if not tm:
            continue
        t = datetime.fromisoformat(tm.group(1).replace("Z", "+00:00")).timestamp()
        ele, spd = re.search(r"<ele>([-\d.]+)</ele>", body), re.search(r"<speed>([-\d.]+)</speed>", body)
        out.append({"t": t, "lat": float(m.group(1)), "lon": float(m.group(2)),
                    "ele": float(ele.group(1)) if ele else None, "speed": float(spd.group(1)) if spd else None})
    return out


def prague_offset(dt):
    """Prague's offset from UTC in hours at local time dt: CEST (+2) from the last Sunday of March, 02:00, to the last
    Sunday of October, 03:00, else CET (+1). (zoneinfo needs tzdata, which Windows' Python lacks.)"""
    def last_sunday(month):
        d = datetime(dt.year, month, 31)
        return d - timedelta(days=(d.weekday() + 1) % 7)
    on, off = last_sunday(3).replace(hour=2), last_sunday(10).replace(hour=3)
    return 2 if on <= dt < off else 1


def saved_utc(path):
    """The UTC time a gForce file was saved, from its name (gForce_2026-11-07_16-44-38.csv: Prague's local time), or
    None."""
    m = re.search(r"(\d{4})-(\d\d)-(\d\d)_(\d\d)-(\d\d)-(\d\d)", os.path.basename(path))
    if not m:
        return None
    local = datetime(*map(int, m.groups()))
    return (local - timedelta(hours=prague_offset(local))).replace(tzinfo=timezone.utc).timestamp()


def gforce(path, axis="gFy"):
    """A gForce CSV: (t from its start in s, the axis in m/s², the vertical gFz in m/s²)."""
    t, a, z = [], [], []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            t.append(float(r["time"]))
            a.append(float(r[axis]) * G)
            z.append(float(r["gFz"]) * G)
    return t, a, z


def sensor_logger(path):
    """A Sensor Logger export (a zip of one CSV a sensor, each with `time` in ns of the epoch and `seconds_elapsed`, on
    one clock): {"t0": its start (UTC s), "acc": {axis: [(s, m/s²)]} with gravity (TotalAcceleration.csv, else
    Accelerometer.csv), "gps": gpx()'s points (Location.csv), "baro": [(UTC s, relative altitude m)] or None
    (Barometer.csv)}. Read by its documented columns: no export has been recorded yet (#1016)."""
    with zipfile.ZipFile(path) as zf:
        names = {os.path.basename(n).lower(): n for n in zf.namelist()}

        def rows(name):
            n = names.get(name.lower())
            if not n:
                return None
            return list(csv.DictReader(io.TextIOWrapper(zf.open(n), encoding="utf-8")))
        acc = rows("TotalAcceleration.csv") or rows("Accelerometer.csv")
        loc, bar = rows("Location.csv"), rows("Barometer.csv")
    if not acc or not loc:
        raise ValueError(f"{path}: no TotalAcceleration.csv / Accelerometer.csv or no Location.csv")
    t0 = int(acc[0]["time"]) / 1e9
    gps = [{"t": int(r["time"]) / 1e9, "lat": float(r["latitude"]), "lon": float(r["longitude"]),
            "ele": float(r["altitude"]) if r.get("altitude") else None,
            "speed": max(0.0, float(r["speed"])) if r.get("speed") not in (None, "", "-1") else None} for r in loc]
    return {"t0": t0, "acc": {k: [(int(r["time"]) / 1e9 - t0, float(r[k])) for r in acc] for k in ("x", "y", "z")},
            "gps": gps, "baro": [(int(r["time"]) / 1e9, float(r["relativeAltitude"])) for r in bar] if bar else None}


# ------------------------------------------------------------------ the steps

def window(t):
    """Samples a second: one over the mean step, rounded (#1007's rule: 118 for gForce's 8.5 ms)."""
    return max(1, round(1.0 / ((t[-1] - t[0]) / (len(t) - 1))))


def smooth(x, w):
    """A centred moving average over w samples."""
    out, s = [], 0.0
    for i, v in enumerate(x):
        s += v
        if i >= w:
            s -= x[i - w]
        out.append(s / min(i + 1, w))
    n = len(x)
    return [out[min(i + w // 2, n - 1)] for i in range(n)]


def stands(t, z):
    """Whether each sample is at a stand: the vertical axis's spread over 2 s under VIB_K × its lowest decile."""
    n, w = len(t), window(t)
    vib = [(i, st.pstdev(z[max(0, i - w): i + w])) for i in range(0, n, max(1, w // 2))]
    quiet = sorted(v for _, v in vib)[len(vib) // 10]
    out = [False] * n
    for i, v in vib:
        if v < quiet * VIB_K:
            for j in range(max(0, i - w // 4), min(n, i + w // 4)):
                out[j] = True
    return out


def stand_spans(t, stand):
    """The stands of STAND_S or more as (first, past-the-last) sample indices."""
    out, i, n = [], 0, len(t)
    while i < n:
        if stand[i]:
            j = i
            while j < n and stand[j]:
                j += 1
            if t[j - 1] - t[i] >= STAND_S:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def zero_line(n, spans, level):
    """A value a sample: each stand's level (level(i0, j0)) over it, linear between stands, flat before the first and
    after the last."""
    if not spans:
        raise ValueError("no stands of 4 s or more: the zero is not known")
    z = [0.0] * n
    vals = [level(i, j) for i, j in spans]
    for k, ((i0, j0), v) in enumerate(zip(spans, vals)):
        for q in range(i0, j0):
            z[q] = v
        if k + 1 < len(spans):
            i1, v1 = spans[k + 1][0], vals[k + 1]
            for q in range(j0, i1):
                z[q] = v + (v1 - v) * (q - j0) / max(1, i1 - j0)
    for q in range(0, spans[0][0]):
        z[q] = vals[0]
    for q in range(spans[-1][1], n):
        z[q] = vals[-1]
    return z


def at_seconds(series, sec):
    """A {whole second: value} series at a time, linear between its seconds; None off it."""
    a = math.floor(sec)
    if a in series and a + 1 in series and series[a] is not None and series[a + 1] is not None:
        return series[a] + (series[a + 1] - series[a]) * (sec - a)
    return series.get(round(sec))


def align(t, y, gps, start, search=SEARCH):
    """(offset s, correlation) of the phone's forward reading y (zeroed, smoothed) against the GPS's acceleration, the
    phone's start taken at start + offset (UTC s) for offsets within ±search; the sign of the correlation is the axis's
    (forward is + when it is +)."""
    speed = {round(p["t"]): p["speed"] for p in gps if p["speed"] is not None}
    gacc = {s: (speed[s + 1] - speed[s - 1]) / 2 for s in speed if s - 1 in speed and s + 1 in speed}
    w = window(t)
    ph = {int(t[i]): y[i] for i in range(0, len(t), w)}
    best = None
    for off in range(-search, search + 1):
        xs, ys = [], []
        for k, v in ph.items():
            g = gacc.get(round(start + off + k))
            if g is not None:
                xs.append(v)
                ys.append(g)
        if len(xs) > 100:
            mx, my = st.fmean(xs), st.fmean(ys)
            den = math.sqrt(sum((p - mx) ** 2 for p in xs) * sum((q - my) ** 2 for q in ys))
            c = sum((p - mx) * (q - my) for p, q in zip(xs, ys)) / den if den else 0.0
            if best is None or abs(c) > abs(best[1]):
                best = (off, c)
    if best is None:
        raise ValueError("the phone and the GPS track do not overlap")
    return best


def grades(gps, heights):
    """The grade (rise over run) at each GPS point: the least-squares slope of `heights` (one a point, None unknown)
    against the distance travelled (the speed integrated), over the points within GRADE_REACH m of it; at a stand the
    way it then moves on, as the distance does not move. None where fewer than 3 heights are near."""
    d, s = [0.0], 0.0
    for p, q in zip(gps, gps[1:]):
        v = [x for x in (p["speed"], q["speed"]) if x is not None]
        s += (st.fmean(v) if v else 0.0) * (q["t"] - p["t"])
        d.append(s)
    out = []
    for i in range(len(gps)):
        pts = [(d[j] - d[i], heights[j]) for j in range(len(gps))
               if heights[j] is not None and abs(d[j] - d[i]) <= GRADE_REACH]
        if len({round(x, 1) for x, _ in pts}) < 3:
            out.append(None)
            continue
        mx, mz = st.fmean(x for x, _ in pts), st.fmean(z for _, z in pts)
        sxx = sum((x - mx) ** 2 for x, _ in pts)
        out.append(sum((x - mx) * (z - mz) for x, z in pts) / sxx if sxx > 1e-6 else None)
    return out


def terrain_heights(gps):
    """IPR's 1 m bare-earth heights at the GPS points (tools/ipr_dtm.py through tools/geo.py: numpy and pyproj)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from geo import Frame
    from ipr_dtm import IprDtm
    f = Frame()
    x, y = f.xy([p["lat"] for p in gps], [p["lon"] for p in gps])
    e, n = f.to_jtsk(x, y)
    h = IprDtm().sample(e, n)
    return [None if math.isnan(v) else float(v) for v in h]


def baro_heights(gps, baro):
    """The barometer's relative altitude at the GPS points, averaged over 5 s round each."""
    out = []
    for p in gps:
        near = [a for tb, a in baro if abs(tb - p["t"]) <= 2.5]
        out.append(st.fmean(near) if near else None)
    return out


def pieces(t, x, stand, speed, grade, sign):
    """Steady pieces of sign × x (+1 drive, -1 brake): over LEVEL, within TOL of their median for STEADY_S or more,
    off the stands; each {t, s (long), level, v0, v1 (km/h), grade (‰ or None)}."""
    n, w = len(t), window(t)
    d = [sign * v for v in x]
    out, i = [], 0
    while i < n:
        if d[i] > LEVEL and not stand[i]:
            j = i
            while j < n and d[j] > LEVEL and not stand[j]:
                j += 1
            k = i
            while k + round(STEADY_S * w) <= j:
                m = k + round(STEADY_S * w)
                med = st.median(d[k:m])
                if all(abs(v - med) <= TOL for v in d[k:m]):
                    e = m
                    while e < j and abs(d[e] - med) <= TOL:
                        e += 1
                    g = [grade[q] for q in range(k, e, w) if grade[q] is not None]
                    out.append({"t": round(t[k], 1), "s": round(t[e - 1] - t[k], 1), "level": round(st.median(d[k:e]), 4),
                                "v0": round((speed[k] or 0) * 3.6, 1), "v1": round((speed[e - 1] or 0) * 3.6, 1),
                                "grade": round(st.fmean(g) * 1000, 1) if g else None})
                    k = e
                else:
                    k += max(1, w // 4)
            i = j
        else:
            i += 1
    return out


def nearest_step(level, decel):
    """The step (1-based) whose deceleration lies nearest `level`, and how far off (m/s²)."""
    k = min(range(len(decel)), key=lambda i: abs(decel[i] - level))
    return k + 1, round(level - decel[k], 3)


def clusters(ps, edges=(0.19, 0.25, 0.36, 0.47, 0.65, 0.71, 0.95, 1.05, 1.3, 1.5)):
    """How many pieces lie in each band [edges[2k], edges[2k+1]]: the bands docs/research/tram-types.md § 2 names."""
    return [{"band": [lo, hi], "pieces": sum(1 for p in ps if lo <= round(p["level"], 2) <= hi)}
            for lo, hi in zip(edges[::2], edges[1::2])]


# ------------------------------------------------------------------ a ride

def read(args):
    """The ride as {"t", "a" (the forward axis's candidates: name -> values), "z", "gps", "start" (UTC s of the
    phone's t 0, or None: to be aligned), "baro"}."""
    if args.phone.lower().endswith(".zip"):
        sl = sensor_logger(args.phone)
        t = [s for s, _ in sl["acc"]["x"]]
        axes = {k: [v for _, v in sl["acc"][k]] for k in "xyz"}
        vert = max(axes, key=lambda k: abs(st.fmean(axes[k])))  # (gravity's axis)
        return {"t": t, "a": {k: v for k, v in axes.items() if k != vert}, "z": axes[vert], "gps": sl["gps"],
                "start": sl["t0"], "baro": sl["baro"], "kind": "sensor logger"}
    if not args.gpx:
        raise ValueError("a gForce CSV needs its GPX")
    t, a, z = gforce(args.phone, args.axis)
    with open(args.gpx, encoding="utf-8") as f:
        track = gpx(f.read())
    if args.saved:
        day = datetime.fromtimestamp(track[0]["t"], timezone.utc)
        h, m, s = map(int, args.saved.split(":"))
        end = day.replace(hour=h, minute=m, second=s).timestamp()
    else:
        end = saved_utc(args.phone)
        if end is None:
            raise ValueError("the CSV's name holds no save time: --saved HH:MM:SS (UTC)")
    return {"t": t, "a": {args.axis: a}, "z": z, "gps": track, "start": None, "guess": end - t[-1], "baro": None,
            "kind": "gforce"}


def analyse(ride, gradient="none"):
    """The pieces and how they were found, as a dict (the --json output)."""
    t, z, gps = ride["t"], ride["z"], ride["gps"]
    n, w = len(t), window(t)
    stand = stands(t, z)
    spans = stand_spans(t, stand)
    best = None
    for name, a in ride["a"].items():  # (the forward axis: the one that correlates best with the GPS)
        y = smooth([v - q for v, q in zip(a, zero_line(n, spans, lambda i, j, a=a: st.fmean(a[i:j])))], w)
        if ride["start"] is None:
            off, c = align(t, y, gps, ride["guess"])
            start = ride["guess"] + off
        else:
            (off, c), start = align(t, y, gps, ride["start"], search=0), ride["start"]
        if best is None or abs(c) > abs(best["corr"]):
            best = {"axis": name, "offset": off, "corr": c, "start": start, "a": a}
    sgn = 1 if best["corr"] > 0 else -1
    a = [sgn * v for v in best["a"]]
    speed_s = {round(p["t"]): p["speed"] for p in gps}
    speed = [at_seconds(speed_s, best["start"] + ti) for ti in t]
    # the gradient at each sample (0 without one): the grade of the GPS second it falls in
    gr = [None] * len(gps)
    if gradient == "terrain":
        gr = grades(gps, terrain_heights(gps))
    elif gradient == "baro":
        if not ride.get("baro"):
            raise ValueError("--gradient baro: the ride has no barometer")
        gr = grades(gps, baro_heights(gps, ride["baro"]))
    elif gradient != "none":
        raise ValueError(f"--gradient {gradient}: none, terrain or baro")
    gs = {round(p["t"]): g for p, g in zip(gps, gr)}
    grade = [at_seconds(gs, best["start"] + ti) for ti in t]
    lift = [G * (g or 0.0) for g in grade]  # (m/s²: what the slope adds to the forward reading, up the slope +)
    # the zero: the mounting bias at each stand (its reading less its slope's), between stands linear. The slope on the
    # move stays in the reading: the specific force is the step's force a unit of mass (a brake holding speed down a
    # descent reads as braking), what the model's steps are compared by
    bias = zero_line(n, spans, lambda i, j: st.fmean(a[q] - lift[q] for q in range(i, j)))
    x = smooth([a[q] - bias[q] for q in range(n)], w)
    stands_out = [{"t": round(t[i], 1), "s": round(t[j - 1] - t[i], 1),
                   "grade": round(st.fmean(grade[q] or 0.0 for q in range(i, j)) * 1000, 1) if gradient != "none" else None,
                   "reading": round(st.fmean(a[i:j]), 3), "bias": round(bias[i], 3)} for i, j in spans]
    drive, brake = pieces(t, x, stand, speed, grade, 1), pieces(t, x, stand, speed, grade, -1)
    for p in brake:
        p["model"], p["former"] = nearest_step(p["level"], MODEL["brake"]["decel"]), nearest_step(p["level"], MODEL["former"]["decel"])
    return {"kind": ride["kind"], "samples": n, "rate_hz": w, "stands": len(spans), "stand_zeros": stands_out, "axis": best["axis"],
            "forward": "+" if sgn > 0 else "-", "offset_s": best["offset"], "correlation": round(best["corr"], 3),
            "start_utc": datetime.fromtimestamp(best["start"], timezone.utc).isoformat(), "gradient": gradient,
            "drive": drive, "brake": brake, "brake_bands": clusters(brake), "model": MODEL, "coast": COAST}


def report(r, out=sys.stdout):
    print(f"{r['kind']}: {r['samples']} samples at {r['rate_hz']} Hz, {r['stands']} stands; axis {r['axis']} "
          f"{r['forward']} = forward; offset {r['offset_s']:+d} s, correlation {r['correlation']:+.2f}; "
          f"gradient: {r['gradient']}", file=out)
    if r["gradient"] != "none":  # (each stand's reading, its grade's share and the bias left: m/s², ‰)
        print("stands (t, s long: reading = bias + G × grade): " + "; ".join(
            f"{z['t']:.0f} ({z['s']:.0f} s): {z['reading']:+.2f} = {z['bias']:+.2f} + {G * z['grade'] / 1000:+.2f} "
            f"({z['grade']:+.0f} ‰)" for z in r["stand_zeros"]), file=out)
    for name in ("drive", "brake"):
        ps = r[name]
        print(f"{name.upper()}: {len(ps)} steady pieces of {STEADY_S:g} s or more (m/s², km/h at start -> end, grade ‰"
              + (", nearest step: model / former model" if name == "brake" else "") + ")", file=out)
        for p in ps:
            g = f"{p['grade']:+6.1f}" if p["grade"] is not None else "     -"
            more = (f"  model {p['model'][0]} ({p['model'][1]:+.2f})  former {p['former'][0]} ({p['former'][1]:+.2f})"
                    if name == "brake" else "")
            print(f"  t={p['t']:6.1f}  {p['s']:4.1f} s  {p['level']:.2f}  {p['v0']:4.1f} -> {p['v1']:4.1f}  {g}{more}",
                  file=out)
    print("brake bands: " + "; ".join(f"{b['band'][0]:.2f}-{b['band'][1]:.2f}: {b['pieces']}" for b in r["brake_bands"]),
          file=out)
    print("the model's brake steps: " + " / ".join(f"{v:.2f}" for v in MODEL["brake"]["decel"])
          + "; the former: " + " / ".join(f"{v:.2f}" for v in MODEL["former"]["decel"]) + f"; coasting {COAST:.2f}",
          file=out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("phone", help="a gForce CSV, or a Sensor Logger zip")
    ap.add_argument("gpx", nargs="?", help="the ride's GPX (with a gForce CSV)")
    ap.add_argument("--saved", help="the CSV's save time, HH:MM:SS UTC (default from its name, Prague's time)")
    ap.add_argument("--axis", default="gFy", help="gForce: the forward axis's column (default gFy)")
    ap.add_argument("--gradient", choices=("none", "terrain", "baro"),
                    help="the slope taken out: none (default for gForce), terrain (IPR's 1 m raster; python -P -E), baro "
                         "(the barometer; default for a Sensor Logger export that has one)")
    ap.add_argument("--json", help="write the pieces and the alignment here")
    a = ap.parse_args(argv)
    try:
        ride = read(a)
        r = analyse(ride, a.gradient or ("baro" if ride.get("baro") else "none"))
    except (OSError, ValueError, KeyError) as e:
        ap.exit(1, f"ride_log: {e}\n")
    report(r)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
