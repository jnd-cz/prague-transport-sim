# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/ride_log.py (#1016): a phone aligned with its GPS track, zeroed at its stands, its steady pieces found; the
#1007 numbers from the T3SUCS 7290 ride (raw/reference/rides/, skipped without it); the model's currents held to
src/tr37.js and data/truth.json, its decelerations to the motor chart. python -I tools/test_ride_log.py"""
import argparse
import io
import json
import os
from pathlib import Path
import random
import re
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timezone

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import ride_log  # noqa: E402

RIDES = ROOT / "raw" / "reference" / "rides"
PHONE, TRACK = RIDES / "gForce_2026-11-07_16-44-38.csv", RIDES / "20261107-162859_-_T3SUCS_7290_linka_23_vyluka_2.gpx"
T0 = datetime(2026, 11, 7, 15, 30, tzinfo=timezone.utc).timestamp()


def profile():
    """A made-up ride, 1 Hz: (speed m/s, acceleration m/s²) a second. A stand of 10 s, a drive at 1.0 m/s² for 8 s to
    8 m/s, a run, a brake held at 0.40 for 6 s and at 0.70 for 8 s to a stand; three times, and a last stand: 136 s
    (the alignment wants 100 s together)."""
    acc = ([0.0] * 10 + [1.0] * 8 + [0.0] * 10 + [-0.40] * 6 + [-0.70] * 8) * 3 + [0.0] * 10
    v, out = 0.0, []
    for a in acc:
        a = max(a, -v)  # (stops at 0)
        out.append((v, a))
        v += a
    return out


def synthetic(offset=7, bias=1.8, sign=-1, rate=100, seed=1016):
    """A gForce-like phone (in g) of profile() at `rate` Hz, its axis `sign` × (acceleration + bias), vibrating when
    moving, and its GPX; its start `offset` s after the start its save time gives."""
    rnd = random.Random(seed)
    prof = profile()
    n = (len(prof) - 1) * rate + 1  # (its last sample on a whole second: the save time has no fraction)
    rows = ["time,gFx,gFy,gFz,gFTotal"]
    for i in range(n):
        s = i / rate
        v, a = prof[int(s)]
        vib = 0.05 * rnd.gauss(0, 1) if v > 0.2 or a > 0 else 0.002 * rnd.gauss(0, 1)
        y = sign * (a + bias + 0.01 * rnd.gauss(0, 1)) / ride_log.G
        rows.append(f"{s:.4f},0,{y:.6f},{(ride_log.G + vib) / ride_log.G:.6f},1")
    start = T0 + offset  # (the phone starts here; the GPS at T0 - 30)
    pts = []
    for k in range(-30, len(prof) + 30):
        v = prof[k][0] if 0 <= k < len(prof) else 0.0
        t = datetime.fromtimestamp(start + k, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        pts.append(f'<trkpt lat="50.08" lon="14.43"><ele>240</ele><time>{t}</time><speed>{v:.3f}</speed></trkpt>')
    saved = datetime.fromtimestamp(start - offset + (n - 1) / rate, timezone.utc)
    return "\n".join(rows) + "\n", "<gpx><trk><trkseg>" + "\n".join(pts) + "</trkseg></trk></gpx>", saved


class Reading(unittest.TestCase):
    def test_a_gpx_track(self):
        p = ride_log.gpx('<trkpt lat="50.1" lon="14.4"><ele>242.3</ele><time>2026-11-07T15:28:59Z</time><speed>1.5</speed>'
                         '<sat>27</sat></trkpt><trkpt lat="50.2" lon="14.5"><time>2026-11-07T15:29:00Z</time></trkpt>')
        self.assertEqual([(q["lat"], q["ele"], q["speed"]) for q in p], [(50.1, 242.3, 1.5), (50.2, None, None)])
        self.assertEqual(p[1]["t"] - p[0]["t"], 1)

    def test_the_save_time_from_the_name_in_prague_time(self):
        self.assertEqual(datetime.fromtimestamp(ride_log.saved_utc("gForce_2026-11-07_16-44-38.csv"), timezone.utc)
                         .strftime("%H:%M:%S"), "15:44:38")  # (CET: UTC+1, as #1007 took it)
        self.assertEqual(datetime.fromtimestamp(ride_log.saved_utc("x/gForce_2026-07-01_12-00-00.csv"), timezone.utc).hour, 10)
        self.assertIsNone(ride_log.saved_utc("ride.csv"))
        self.assertEqual([ride_log.prague_offset(datetime(2026, 3, 29, h)) for h in (1, 2)], [1, 2])  # (the last Sunday)
        self.assertEqual([ride_log.prague_offset(datetime(2026, 10, 25, h)) for h in (2, 3)], [2, 1])

    def test_a_sensor_logger_export(self):
        """Its documented columns (no export recorded yet): one clock, the level axes the forward candidates."""
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ride.zip")
            ns = int(T0 * 1e9)
            with zipfile.ZipFile(path, "w") as zf:
                zf.writestr("TotalAcceleration.csv", "time,seconds_elapsed,z,y,x\n" + "".join(
                    f"{ns + k * 10_000_000},{k / 100},{9.81 + 0.01 * (k % 3)},{0.3},{0.1}\n" for k in range(500)))
                zf.writestr("Location.csv", "time,seconds_elapsed,bearingAccuracy,speedAccuracy,verticalAccuracy,"
                            "horizontalAccuracy,speed,bearing,altitude,longitude,latitude\n" + "".join(
                                f"{ns + k * 1_000_000_000},{k},1,1,1,1,{k * 0.5},0,240,14.43,50.08\n" for k in range(5)))
                zf.writestr("Barometer.csv", "time,seconds_elapsed,relativeAltitude,pressure\n"
                            f"{ns},0,0.0,990\n{ns + 2_000_000_000},2,0.2,989.98\n")
            sl = ride_log.sensor_logger(path)
            ride = ride_log.read(argparse.Namespace(phone=path, gpx=None, axis="gFy", saved=None))
        self.assertEqual(sl["t0"], T0)
        self.assertEqual(len(sl["acc"]["z"]), 500)
        self.assertEqual([p["speed"] for p in sl["gps"]], [0, 0.5, 1.0, 1.5, 2.0])
        self.assertEqual(sl["baro"][1], (T0 + 2, 0.2))
        # (gravity's axis is the vertical; the two level ones are the forward's candidates; one clock: no offset sought)
        self.assertEqual((sorted(ride["a"]), ride["start"], ride["kind"]), (["x", "y"], T0, "sensor logger"))
        self.assertAlmostEqual(ride["z"][0], 9.81)


class Steps(unittest.TestCase):
    def ride(self, **kw):
        csv_text, gpx_text, saved = synthetic(**kw)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        phone, track = os.path.join(d.name, "phone.csv"), os.path.join(d.name, "ride.gpx")
        Path(phone).write_text(csv_text, encoding="utf-8")
        Path(track).write_text(gpx_text, encoding="utf-8")
        args = argparse.Namespace(phone=phone, gpx=track, axis="gFy", saved=saved.strftime("%H:%M:%S"), gradient=None)
        return ride_log.analyse(ride_log.read(args))

    def test_the_phone_is_aligned_and_its_sign_found(self):
        r = self.ride(offset=7, sign=-1)
        self.assertEqual((r["offset_s"], r["forward"]), (7, "-"))
        self.assertGreater(abs(r["correlation"]), 0.9)
        self.assertEqual(r["stands"], 4)

    def test_the_steady_pieces_and_their_steps(self):
        r = self.ride(offset=-12, sign=1)
        self.assertEqual(r["offset_s"], -12)
        levels = sorted(round(p["level"], 2) for p in r["brake"])
        self.assertEqual(levels, [0.4] * 3 + [0.7] * 3)  # (the mounting bias of 1.8 m/s² gone with the stands' zero)
        self.assertEqual([round(p["level"], 2) for p in r["drive"]], [1.0] * 3)
        p = min(r["brake"], key=lambda p: p["level"])
        self.assertEqual((p["model"][0], p["former"][0]), (2, 1))  # (0.40: the model's step 2, 0.38; the former 1, 0.33)
        self.assertAlmostEqual(p["v0"], 8 * 3.6, delta=4)  # (km/h: the brake begins at 8 m/s)
        self.assertEqual(ride_log.clusters(r["brake"])[1]["pieces"], 3)

    def test_a_stands_grade_is_taken_out_of_its_zero_not_out_of_the_ride(self):
        """A stand reads the bias plus G × its grade; on the move the specific force is the step's force."""
        n, spans = 10, [(0, 2), (8, 10)]
        reading = [1.8 + ride_log.G * 0.02] * 2 + [0.0] * 6 + [1.8] * 2  # (the first stand on a 2 % rise)
        lift = [ride_log.G * 0.02] * 2 + [0.0] * 8
        bias = ride_log.zero_line(n, spans, lambda i, j: sum(reading[q] - lift[q] for q in range(i, j)) / (j - i))
        self.assertTrue(all(abs(b - 1.8) < 1e-9 for b in bias))

    def test_grades_from_heights_along_the_way(self):
        gps = [{"t": T0 + k, "speed": 5.0, "lat": 0, "lon": 0} for k in range(20)]  # (5 m a second)
        g = ride_log.grades(gps, [200 + 0.02 * 5 * k for k in range(20)])
        self.assertTrue(all(abs(x - 0.02) < 1e-9 for x in g if x is not None))
        self.assertIsNotNone(g[10])
        still = [{"t": T0 + k, "speed": 0.0 if k < 5 else 5.0, "lat": 0, "lon": 0} for k in range(15)]
        g = ride_log.grades(still, [200.0] * 5 + [200 + 0.03 * 5 * (k - 4) for k in range(5, 15)])
        self.assertGreater(g[2], 0.01)  # (a stand: the grade of the way it moves on)


class Model(unittest.TestCase):
    def test_its_currents_are_src_tr37s(self):
        js = (ROOT / "src" / "tr37.js").read_text(encoding="utf-8")
        for key, name in (("brake", "brakeCurrent"), ("drive", "driveCurrent")):
            m = re.search(rf"{name}:\s*\[([^\]]*)\]", js)
            self.assertEqual([int(v) for v in m.group(1).split(",")], ride_log.MODEL[key]["current"], name)
        truth = json.loads((ROOT / "data" / "truth.json").read_text(encoding="utf-8"))["operation"]["facts"]
        for key, fact in (("brake", "t3sucs-brake-steps"), ("drive", "t3sucs-drive-steps")):
            self.assertEqual(next(f for f in truth if f["id"] == fact)["value"]["currents"], ride_log.MODEL[key]["current"], fact)

    def test_its_decelerations_are_the_motor_charts(self):
        # (src/tr37.js `braking` at full field on two motors in series a group, src/tram.js' standing resistance, one car with 40 aboard)
        js, tram = ((ROOT / "src" / f).read_text(encoding="utf-8") for f in ("tr37.js", "tram.js"))
        amps, torque = ([float(v) for v in re.search(rf"const {n} = \[([^\]]*)\]", js).group(1).split(",")] for n in ("MI", "T_FULL"))
        spec = {n: float(re.search(rf"\b{n}:\s*([\d.]+)", src).group(1)) for n, src in
                (("gear", js), ("gearEff", js), ("wheelR", js), ("emptyMass", tram), ("rotMass", tram), ("paxMass", tram))}
        mass = spec["emptyMass"] + 40 * spec["paxMass"] + spec["rotMass"]
        for name in ("brake", "former"):
            for amp, told in zip(ride_log.MODEL[name]["current"], ride_log.MODEL[name]["decel"]):
                i = next(k for k in range(1, len(amps)) if amp / 2 <= amps[k])
                nm = torque[i - 1] + (torque[i] - torque[i - 1]) * (amp / 2 - amps[i - 1]) / (amps[i] - amps[i - 1])
                self.assertAlmostEqual((4 * nm * spec["gear"] / spec["gearEff"] / spec["wheelR"] + 650) / mass, told, delta=0.021, msg=f"{name} {amp} A")

    def test_the_nearest_step(self):
        self.assertEqual(len(ride_log.MODEL["brake"]["decel"]), 5)
        self.assertEqual(ride_log.nearest_step(0.40, ride_log.MODEL["brake"]["decel"]), (2, 0.02))


@unittest.skipUnless(PHONE.is_file() and TRACK.is_file(), "needs raw/reference/rides/ (the maintainer's rides)")
class Ride7290(unittest.TestCase):
    """#1007 by hand (docs/research/tram-types.md § 2): offset 1 s, correlation 0.55; steady braking most often at
    0.19-0.25 m/s² (8 pieces) and 0.36-0.47 (10), then 0.65-0.71 (4) and 1.0 (1)."""
    def test_the_numbers_of_1007(self):
        args = argparse.Namespace(phone=str(PHONE), gpx=str(TRACK), axis="gFy", saved=None, gradient=None)
        r = ride_log.analyse(ride_log.read(args))
        self.assertEqual((r["offset_s"], r["forward"], r["stands"]), (1, "+", 13))
        self.assertAlmostEqual(r["correlation"], 0.55, delta=0.01)
        self.assertEqual([b["pieces"] for b in r["brake_bands"]][:4], [8, 10, 4, 1])
        out = io.StringIO()
        ride_log.report(r, out)
        self.assertIn("offset +1 s, correlation +0.55", out.getvalue())


if __name__ == "__main__":
    unittest.main()
