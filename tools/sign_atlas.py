# SPDX-License-Identifier: AGPL-3.0-or-later
"""The faces of the signs a tram driver reads, drawn into one atlas (#1521).

    python -P -E tools/sign_atlas.py             # assets/signs/atlas.png and atlas.json
    python -P -E tools/sign_atlas.py --check     # the files hold what this draws (tools/test_sign_atlas.py)
    python -P -E tools/sign_atlas.py --sheet F   # every face with its name, enlarged, for a look

The signs are those of DPP's regulation D 1/2 (in force from 1 September 2025), § 45 to 49; the table of them, with what
each tells the driver, is docs/research/driver-signs.md. The shapes are the regulation's drawings, their figures,
colours and proportions what the signs on the street have (the maintainer's photos of October to December 2026: the
figures a condensed DIN 1451, the green dark, the point restriction's triangle small on a white strip). Everything is
drawn here from lines, arcs and polygons, the figures and letters too (GLYPHS): no font, no picture and no photo is
read, so the atlas is the same on every machine.

A face is a cell of the atlas: `cells` {key: [x, y, w, h, metres wide, metres high, hangers]}, x, y, w, h in pixels from
the top left. A key is the sign's kind and what it says, joined by ':' (`restriction:30`, `restriction:10:left`,
`smallRadius:right`, `section`). `hangers`: 1 a clamp in the middle of its top, 2 a strap near each end (the wide ones,
as on the photos). The sizes are real; the page shows them SIGN_SCALE times (src/speedSigns.js). The size of the speed
plates is an estimate from their family (200 x 300 mm: docs/research/prazsketramvaje/signals.md).

Round a face the pixels go on in its border's colour for PAD px, so that a small picture of it far away takes nothing
from its neighbours; outside a triangle or a diamond the alpha is 0.
"""
import argparse
import io
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "assets", "signs")
FORMAT = 1
W, H = 1024, 1536   # px
PAD = 8             # px round a cell in its border's colour (three mip levels)
PLATE = (0.20, 0.30)  # m
SHADES = 8          # steps of an edge between two colours: few enough for a palette of 256 (a third of the bytes)
FRAME = 0.03        # m, the white frame
STRIP = 0.05        # m, the white strip under a plate: an arrow, the point restriction's triangle

WHITE, BLACK, STEEL = (236, 236, 230), (20, 20, 20), (150, 153, 156)
YELLOW, RED, GREEN, BLUE = (246, 190, 20), (190, 34, 38), (10, 104, 84), (24, 44, 112)
ORANGE, GREY, FADED = (232, 112, 20), (176, 178, 180), (170, 170, 168)


# ------------------------------------------------------------------ shapes: signed distances in pixels, inside < 0
def dist_segments(X, Y, pts, butt=False):
    """The distance to the line through pts; `butt`: its two ends cut square, not round."""
    best = np.full(X.shape, 1e9)
    for i in range(len(pts) - 1):
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        ex, ey = bx - ax, by - ay
        L2 = ex * ex + ey * ey
        if L2 <= 0:
            continue
        t = ((X - ax) * ex + (Y - ay) * ey) / L2
        d = np.hypot(X - ax - ex * np.clip(t, 0, 1), Y - ay - ey * np.clip(t, 0, 1))
        if butt:
            L = math.sqrt(L2)
            if i == 0:
                d = np.maximum(d, np.where(t < 0, d + 1e6 * np.minimum(1, -t * L), d))
            if i == len(pts) - 2:
                d = np.maximum(d, np.where(t > 1, d + 1e6 * np.minimum(1, (t - 1) * L), d))
        best = np.minimum(best, d)
    return best


def dist_polygon(X, Y, pts):
    d = dist_segments(X, Y, [*pts, pts[0]])
    inside = np.zeros(X.shape, bool)
    n = len(pts)
    for i in range(n):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % n]
        if ay == by:
            continue
        cross = (ay > Y) != (by > Y)
        inside ^= cross & (X < (bx - ax) * (Y - ay) / (by - ay) + ax)
    return np.where(inside, -d, d)


def arc(cx, cy, rx, ry, a0, a1):
    """Points of an ellipse's arc, degrees, y up."""
    n = max(3, int(abs(a1 - a0) / 7.5) + 1)
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1)))) for i in range(n)]


# ------------------------------------------------------------------ the figures and letters: (width, lines), 1 high
# DIN 1451's condensed form as the plates have it: a figure 0.46 as wide as high, its stroke 0.15. A line runs along the
# stroke's middle; y up from the base.
STROKE = 0.15
_l, _r, _c, _h, _b, _t = 0.075, 0.385, 0.23, 0.155, 0.075, 0.925
GLYPHS = {
    "0": (0.46, [[*arc(_c, 0.77, _h, 0.155, 180, 0), *arc(_c, 0.23, _h, 0.155, 0, -180), (_l, 0.77)]]),
    "1": (0.31, [[(0.02, 0.76), (0.215, 0.95)], [(0.235, 0), (0.235, 1)]]),
    "2": (0.46, [[*arc(_c, 0.755, _h, 0.17, 172, -28), (0.10, _b)], [(0.03, _b), (0.45, _b)]]),
    "3": (0.46, [arc(_c, 0.75, _h - 0.01, 0.175, 165, -90), arc(_c, 0.305, _h, 0.23, 90, -168)]),
    "4": (0.48, [[(0.255, 1), (0.085, 0.27), (0.48, 0.27)], [(0.335, 0.52), (0.335, 0)]]),
    "5": (0.46, [[(0.42, _t), (0.10, _t), (0.085, 0.46)], arc(_c, 0.325, _h, 0.25, 142, -165)]),
    "6": (0.46, [[*arc(_c, 0.77, _h, 0.155, 12, 180), (_l, 0.27)], [*arc(_c, 0.30, _h, 0.225, 180, -180)]]),
    "7": (0.45, [[(0, _t), (0.375, _t), (0.165, 0)]]),
    "8": (0.46, [arc(_c, 0.745, 0.14, 0.18, 0, 360), arc(_c, 0.31, _h, 0.235, 0, 360)]),
    "9": (0.46, [[*arc(_c, 0.23, _h, 0.155, -168, 0), (_r, 0.73)], [*arc(_c, 0.70, _h, 0.225, 0, 360)]]),
    "-": (0.30, [[(0.02, 0.42), (0.28, 0.42)]]),
    "!": (0.18, [[(0.09, 1), (0.09, 0.30)], [(0.09, 0.17), (0.09, 0)]]),
    "R": (0.50, [[(0.08, 0), (0.08, 1)], [(0.08, _t), (0.25, _t), *arc(0.25, 0.735, 0.17, 0.19, 90, -90), (0.08, 0.545)], [(0.25, 0.545), (0.425, 0)]]),
    "Z": (0.46, [[(0.02, _t), (0.375, _t), (0.085, _b), (0.45, _b)]]),
    "N": (0.52, [[(0.08, 0), (0.08, 1)], [(0.10, 0.96), (0.42, 0.04)], [(0.44, 0), (0.44, 1)]]),
    "A": (0.54, [[(0.07, 0), (0.27, 0.98), (0.47, 0)], [(0.13, 0.27), (0.41, 0.27)]]),
    "O": (0.50, [[*arc(0.25, 0.75, 0.17, 0.175, 180, 0), *arc(0.25, 0.25, 0.17, 0.175, 0, -180), (0.08, 0.75)]]),
    "T": (0.48, [[(0, _t), (0.48, _t)], [(0.24, 1), (0.24, 0)]]),
    "K": (0.52, [[(0.08, 0), (0.08, 1)], [(0.44, 1), (0.10, 0.44)], [(0.20, 0.58), (0.45, 0)]]),
    "h": (0.44, [[(0.08, 0), (0.08, 1)], [*arc(0.22, 0.49, 0.14, 0.15, 180, 0), (0.36, 0)]]),
    "r": (0.38, [[(0.10, 0), (0.10, 0.75)], [*arc(0.36, 0.40, 0.25, 0.27, 175, 88)]]),
}
GLYPHS["Ó"] = (0.50, [*GLYPHS["O"][1], [(0.22, 1.08), (0.34, 1.24)]])
GAP, SPACE = 0.09, 0.24  # of the height: between two figures, a space


def text_width(text, gap=GAP):
    return sum(SPACE if ch == " " else GLYPHS[ch][0] for ch in text) + gap * (len(text) - 1)


# ------------------------------------------------------------------ a face
class Face:
    """A face drawn on a W x H m plate at `ppm` px a metre; its places in m from the plate's top left, y down."""

    def __init__(self, w, h, ppm, border=WHITE, outline=None):
        self.w, self.h, self.ppm = w, h, ppm
        self.pw, self.ph = round(w * ppm), round(h * ppm)
        self.sx, self.sy = self.pw / w, self.ph / h
        n = self.ph + 2 * PAD, self.pw + 2 * PAD
        self.Y, self.X = np.mgrid[0:n[0], 0:n[1]].astype(float) + 0.5 - PAD
        # (outside the plate the picture goes on: the nearest place on it)
        self.X, self.Y = np.clip(self.X, 0.5, self.pw - 0.5), np.clip(self.Y, 0.5, self.ph - 0.5)
        self.rgb = np.ones((*n, 3)) * np.array(border, float)
        self.a = np.ones(n)
        if outline:
            y, x = np.mgrid[0:n[0], 0:n[1]].astype(float) + 0.5 - PAD
            self.a = np.clip(0.5 - dist_polygon(x, y, self.px(outline)), 0, 1)

    def px(self, pts):
        return [(x * self.sx, y * self.sy) for x, y in pts]

    def _paint(self, d, color):
        k = np.rint(np.clip(0.5 - d, 0, 1) * SHADES)[..., None] / SHADES
        self.rgb = self.rgb * (1 - k) + np.array(color, float) * k

    def poly(self, pts, color):
        self._paint(dist_polygon(self.X, self.Y, self.px(pts)), color)
        return self

    def rect(self, x, y, w, h, color):
        return self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], color)

    def line(self, pts, width, color, butt=True):
        self._paint(dist_segments(self.X, self.Y, self.px(pts), butt) - width * (self.sx + self.sy) / 4, color)
        return self

    def dot(self, x, y, r, color):
        self._paint(np.hypot(self.X - x * self.sx, self.Y - y * self.sy) - r * (self.sx + self.sy) / 2, color)
        return self

    def text(self, text, cx, cy, h, color, max_w=None, gap=GAP, stroke=STROKE):
        """`text` with its figures h m high, its middle at cx, cy; narrower where it would pass max_w."""
        text = str(text)
        w = text_width(text, gap) * h
        k = min(1.0, max_w / w) if max_w else 1.0
        x, base = cx - w * k / 2, cy + h / 2
        best = np.full(self.X.shape, 1e9)
        for ch in text:
            if ch == " ":
                x += (SPACE + gap) * h * k
                continue
            gw, lines = GLYPHS[ch]
            for ln in lines:
                pts = self.px([(x + px_ * h * k, base - py * h) for px_, py in ln])
                closed = pts[0] == pts[-1] or math.dist(pts[0], pts[-1]) < 0.02
                best = np.minimum(best, dist_segments(self.X, self.Y, pts, butt=not closed))
            x += (gw + gap) * h * k
        self._paint(best - stroke * h * (self.sy + self.sx * k) / 4, color)
        return self

    def arrow(self, cx, cy, w, h, way, color=BLACK):
        d = -1 if way == "left" else 1
        tip, tail = cx + d * w / 2, cx - d * w / 2
        self.line([(tail, cy), (tip - d * h * 0.8, cy)], h * 0.32, color)
        return self.poly([(tip, cy), (tip - d * h * 1.15, cy - h / 2), (tip - d * h * 1.15, cy + h / 2)], color)

    def frame(self, width=0.0025, color=(120, 120, 118)):
        """the plate's thin grey edge"""
        x, y = self.w, self.h
        for a, b in (((0, 0), (x, 0)), ((x, 0), (x, y)), ((x, y), (0, y)), ((0, y), (0, 0))):
            self.line([a, b], 2 * width, color, butt=False)
        return self

    def pixels(self):
        out = np.empty((*self.a.shape, 4))
        out[..., :3], out[..., 3] = self.rgb, self.a * 255
        return np.rint(out).astype(np.uint8)


# ------------------------------------------------------------------ the signs
PPM = 480           # px a metre of a speed plate: 96 x 144
FIGURE = 0.113      # m, the speed plates' figures (src/speedSigns.js FIGURE_H, the photos)


def speed_plate(panel=YELLOW, strip=0.0):
    f = Face(PLATE[0], PLATE[1] + strip, PPM)
    f.rect(FRAME, FRAME, PLATE[0] - 2 * FRAME, PLATE[1] - 2 * FRAME, panel)
    return f


def number(f, v, color=BLACK):
    return f.text(v, PLATE[0] / 2, PLATE[1] / 2, FIGURE, color, max_w=0.122)


def restriction(v=None, way=None):
    f = speed_plate(strip=STRIP if way else 0)
    if v:
        number(f, v)
    if way:
        f.arrow(0.10, PLATE[1] + STRIP / 2 - 0.012, 0.15, 0.028, way)
    return f.frame()


def slash(f, color, width=0.024, h=None):
    return f.line([(0, h or f.h), (f.w, 0)], width, color, butt=False)


def point(v):
    f = number(speed_plate(strip=STRIP), v)
    y = PLATE[1] - 0.008
    return f.poly([(0.055, y), (0.145, y), (0.10, y + 0.042)], BLACK).frame()


def warning(digit=None):
    w, h = 0.40, 0.30
    f = Face(w, h, 360, outline=[(0, 0), (w, 0), (w / 2, h)])
    m = 0.024
    f.poly([(m * 1.8, m), (w - m * 1.8, m), (w / 2, h - m * 1.65)], YELLOW)
    return f.text(digit, w / 2, h * 0.39, h * 0.5, BLACK) if digit else f


def small_radius(way):
    f = speed_plate()
    f.text("r", 0.106, 0.097, 0.098, BLACK, stroke=0.21)
    return f.arrow(0.10, 0.222, 0.10, 0.026, way).frame()


def switch_v():
    f = speed_plate()
    return f.poly([(0.036, 0.034), (0.066, 0.034), (0.10, 0.205), (0.134, 0.034), (0.164, 0.034), (0.114, 0.266), (0.086, 0.266)], BLACK).frame()


def zone(v, end=False):
    w, h = 0.20, 0.312
    f, ink = Face(w, h, PPM), FADED if end else BLACK
    f.text("ZÓNA", w / 2, 0.028, 0.026, ink, gap=0.3, stroke=0.17)
    f.text("22-6 h", w / 2, 0.062, 0.026, ink, gap=0.12, stroke=0.17)
    f.rect(0.027, 0.084, w - 0.054, h - 0.111, BLACK if not end else FADED).rect(0.030, 0.087, w - 0.060, h - 0.117, WHITE if end else YELLOW)
    f.text(v, w / 2, 0.184, 0.095, ink)
    return (slash(f, BLACK, 0.012) if end else f).frame()


def gradient(permille, up, end=False):
    w, h, m, s = 0.30, 0.33, 0.014, 0.44
    f = Face(w, h, 440, border=GREY)
    ys = [m, h * (1 - 0.56), h - m] if up else [h - m, h * 0.56, m]
    f.poly([(w / 2, ys[0]), (w - m, h * s if up else h * (1 - s)), (w - m, ys[2]), (m, ys[2]), (m, h * s if up else h * (1 - s))], WHITE)
    f.text(permille, w / 2, h * (0.575 if up else 0.47), 0.095, RED, stroke=0.17)
    return slash(f, BLACK, 0.014) if end else f


def diamond(bar=False, dots=(), green=0.70):
    """the overhead line's signs: a square on its corner, 0.40 m a side; `green`: how far its field reaches"""
    d = 0.40 * math.sqrt(2)
    c = d / 2

    def ring(r):
        return [(c, c - r), (c + r, c), (c, c + r), (c - r, c)]
    f = Face(d, d, 144 / d, outline=ring(c))
    f.poly(ring(c * 0.86), BLACK).poly(ring(c * green), GREEN)
    if bar:
        r = 0.032
        f.line([(c - 0.115 + r, c), (c + 0.115 - r, c)], 2 * r, WHITE, butt=False)
    for x, y in dots:
        f.dot(c + x, c + y, 0.030, WHITE)
    return f


def receiver():
    w = 0.30
    f = Face(w, w, 128 / w, border=BLACK).rect(0.014, 0.014, w - 0.028, w - 0.028, WHITE)
    c, y = w / 2, 0.092
    f.dot(c, y, 0.024, BLACK)
    # (three arcs under the dot, widening downwards)
    for r, half in ((0.062, 46), (0.098, 46), (0.134, 46)):
        pts = [(c + r * math.sin(math.radians(a)), y + r * math.cos(math.radians(a))) for a in np.linspace(-half, half, 17)]
        f.line(pts, 0.016, BLACK)
    return f


def contact():
    w = 0.30
    f = Face(w, w, 128 / w)
    return f.poly([(w / 2, 0.03), (w - 0.03, w - 0.045), (0.03, w - 0.045)], BLACK).rect(w / 2 - 0.035, 0.145, 0.07, 0.07, ORANGE).frame()


def speed_switch(number_):
    f = Face(0.40, 0.30, 320, border=BLACK)
    return f.text(f"R {number_}", 0.20, 0.15, 0.17, WHITE, max_w=0.34)


def panel_plate(color, w=PLATE[0], h=PLATE[1]):
    return Face(w, h, PPM).rect(FRAME, FRAME, w - 2 * FRAME, h - 2 * FRAME, color)


def safety_stop():
    f = Face(*PLATE, PPM, border=GREEN).rect(0.032, 0.032, 0.136, 0.236, WHITE)
    return f.poly([(0.032, 0.032), (0.062, 0.032), (0.168, 0.226), (0.168, 0.268), (0.138, 0.268), (0.032, 0.074)], GREEN)


def meeting(give, types=None, way=None, end=False):
    """§ 49.4-7: give way to the oncoming tram (green left, red right) or go first (red left, green right)"""
    h0, row = 0.30, 0.08
    f = Face(0.20, h0 + (row if types else 0) + (row if way else 0), PPM)
    f.rect(0, 0, 0.10, h0, GREEN if give else RED).rect(0.10, 0, 0.10, h0, RED if give else GREEN)
    if types:
        f.text(types, 0.10, h0 + row / 2, 0.05, BLACK, gap=0.12)
    if way:
        f.line([(0, h0 + row), (0.20, h0 + row)], 0.004, BLACK).arrow(0.10, h0 + row * 1.5, 0.14, 0.04, way)
    return (slash(f, BLACK, 0.016) if end else f).frame()


def letter_plate(ch):
    """§ 47.6, 48.1: a hand-set lockable switch (U), one that springs back (Z)"""
    f = panel_plate(YELLOW)
    if ch == "Z":
        f.line([(0.03, 0.040), (0.17, 0.040)], 0.02, RED).line([(0.162, 0.045), (0.038, 0.255)], 0.022, RED).line([(0.03, 0.260), (0.17, 0.260)], 0.02, RED)
    else:
        f.line([(0.040, 0.03), (0.040, 0.26), (0.160, 0.26), (0.160, 0.03)], 0.022, RED)
    return f.frame()


def risk(length):
    """§ 49.28: a stretch of raised accident risk and its length"""
    w, h = 0.60, 0.59
    f = Face(w, h, 160 / w, border=BLUE).rect(0.06, 0.065, w - 0.12, 0.215, WHITE).rect(0.06, 0.31, w - 0.12, 0.22, WHITE)
    for k in (-1, 0, 1):
        f.text("!", w / 2 + k * 0.105, 0.172, 0.165, RED, stroke=0.24)
    return f.text(length, w / 2, 0.42, 0.15, BLACK, stroke=0.21)


def narrow():
    """§ 49.30: yellow and black stripes where the clearance is less"""
    w, h, s = 0.15, 0.60, 0.075
    f = Face(w, h, 320, border=YELLOW)
    y = -w
    while y < h + w:
        f.poly([(0, y), (w, y + w), (w, y + w + s), (0, y + s)], BLACK)
        y += 2 * s
    return f


def signs():
    """{key: (face, hangers)} of every sign, in the order the atlas is laid out."""
    out = {}

    def add(key, face, hangers=1):
        out[key] = (face, hangers)
    for v in (10, 15, 20, 25, 30, 35, 40, 45):
        add(f"restriction:{v}", restriction(v))
    add("slow", restriction())
    add("end", slash(speed_plate(), BLACK).frame())
    for v in (55, 60, 65, 70):
        add(f"higher:{v}", number(speed_plate(BLACK), v, WHITE).frame())
    add("higherEnd", slash(speed_plate(BLACK), WHITE).frame())
    for way in ("left", "right"):
        add(f"smallRadius:{way}", small_radius(way))
    add("switchV", switch_v())
    add("priorityCrossing", panel_plate(GREEN).frame(), 2)
    add("stop", panel_plate(RED).frame(), 2)
    add("safetyStop", safety_stop())
    add("give:end", meeting(True, end=True), 2)
    add("priority:end", meeting(False, end=True), 2)
    add("lockable", letter_plate("U"))
    add("springback", letter_plate("Z"))
    for v in (30, 40):
        add(f"zone:{v}", zone(v))
        add(f"zoneEnd:{v}", zone(v, end=True))
    for v in (10, 15, 20, 30, 40):
        for way in ("left", "right"):
            add(f"restriction:{v}:{way}", restriction(v, way))
    for v in (10, 15, 20, 25, 30):
        add(f"point:{v}", point(v))
    for way in ("left", "right"):
        add(f"give:T KT:{way}", meeting(True, "T-KT", way), 1)
        add(f"priority:T KT:{way}", meeting(False, "T-KT", way), 1)
    for d in (1, 2, 3, None):
        add(f"warning:{d}" if d else "warning", warning(d))
    for kind, up in (("climb", True), ("descent", False)):
        add(f"{kind}:80", gradient(80, up), 2)
        add(f"{kind}End:80", gradient(80, up, end=True), 2)
    add("section", diamond(dots=[(-0.133, 0), (-0.053, 0), (0.053, 0), (0.133, 0)], green=0.76))
    add("diode", diamond(bar=True))
    add("receiver", receiver(), 2)
    add("contact", contact(), 2)
    for k in range(1, 10):
        add(f"speedSwitch:R0{k}", speed_switch(f"0{k}"), 2)
    add("risk:500", risk(500), 2)
    add("narrow", narrow(), 2)
    return out


def layout(faces):
    """{key: (x, y)} px of each cell's plate, on shelves by height, the tallest first."""
    at, x, y, shelf = {}, 0, 0, 0
    for key in sorted(faces, key=lambda k: (-faces[k][0].ph, list(faces).index(k))):
        f = faces[key][0]
        w, h = f.pw + 2 * PAD, f.ph + 2 * PAD
        if x + w > W:
            x, y, shelf = 0, y + shelf, 0
        if y + h > H:
            raise SystemExit(f"the atlas is full at {key}: make it larger than {W} x {H} px")
        at[key] = (x + PAD, y + PAD)
        x, shelf = x + w, max(shelf, h)
    return at


def draw():
    """(the atlas's pixels, H x W x 4; its atlas.json)"""
    faces = signs()
    at = layout(faces)
    img = np.zeros((H, W, 4), np.uint8)
    img[..., :3] = STEEL
    cells = {}
    for key, (f, hangers) in faces.items():
        x, y = at[key]
        px = f.pixels()
        img[y - PAD:y + f.ph + PAD, x - PAD:x + f.pw + PAD] = px
        cells[key] = [x, y, f.pw, f.ph, round(f.w, 4), round(f.h, 4), hangers]
    return img, {"format": FORMAT, "size": [W, H], "cells": cells}


def png(img):
    """The picture as a PNG with a palette: its own colours where they are 256 or fewer, else the 256 commonest and the
    nearest of them for the rest."""
    from PIL import Image
    flat = img.reshape(-1, 4)
    colours, index, count = np.unique(flat, axis=0, return_inverse=True, return_counts=True)
    order = np.argsort(-count, kind="stable")
    keep = colours[order[:256]].astype(int)
    to = np.abs(colours[:, None].astype(int) - keep[None]).sum(axis=2).argmin(axis=1)
    out = Image.fromarray(to[index.reshape(-1)].reshape(img.shape[:2]).astype(np.uint8), "P")
    out.putpalette(keep[:, :3].astype(np.uint8).tobytes())
    b = io.BytesIO()
    out.save(b, "PNG", optimize=True, transparency=keep[:, 3].astype(np.uint8).tobytes())
    return b.getvalue()


def sheet(path, zoom=1):
    """Every face on grey with its key."""
    from PIL import Image, ImageDraw
    img, meta = draw()
    cw, ch, cols = 176, 250, 10
    keys = list(meta["cells"])
    out = Image.new("RGB", (cols * cw, ch * math.ceil(len(keys) / cols)), (118, 138, 158))
    pen = ImageDraw.Draw(out)
    for i, key in enumerate(keys):
        x, y, w, h = meta["cells"][key][:4]
        cell = Image.fromarray(img[y:y + h, x:x + w])
        px, py = (i % cols) * cw, (i // cols) * ch
        out.paste(cell, (px + (cw - w) // 2, py + 6), cell)
        pen.text((px + 8, py + ch - 16), key, fill=(255, 255, 255))
    out.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="the files hold what this draws")
    ap.add_argument("--sheet", metavar="FILE", help="every face with its name")
    a = ap.parse_args()
    if a.sheet:
        sheet(a.sheet)
        print(f"wrote {a.sheet}")
        return 0
    img, meta = draw()
    if a.check:
        from PIL import Image
        with open(os.path.join(DIR, "atlas.json"), encoding="utf-8") as f:
            same = json.load(f) == meta
        had, now = (np.asarray(Image.open(f).convert("RGBA")).astype(int) for f in (os.path.join(DIR, "atlas.png"), io.BytesIO(png(img))))
        # (a shade on an edge may round the other way on another machine: a few pixels, never a shape)
        far = int((np.abs(had - now).max(axis=2) > 1).sum()) if had.shape == now.shape else W * H
        print(f"atlas.json {'as drawn' if same else 'DIFFERS'}; atlas.png: {far} px differ")
        return 0 if same and far <= 50 else 1
    os.makedirs(DIR, exist_ok=True)
    data = png(img)
    with replacing(os.path.join(DIR, "atlas.png"), "wb") as f:
        f.write(data)
    text = '{"format":%d,"size":[%d,%d],"cells":{\n' % (FORMAT, W, H) + ",\n".join(
        f"{json.dumps(k, ensure_ascii=False)}:{json.dumps(v, separators=(',', ':'))}" for k, v in meta["cells"].items()) + "\n}}\n"
    with replacing(os.path.join(DIR, "atlas.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"{len(meta['cells'])} faces: atlas.png {len(data) / 1000:.1f} kB, atlas.json {len(text.encode()) / 1000:.1f} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
