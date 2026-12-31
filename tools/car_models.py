# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build the three street vehicle levels from metre profiles (#864). python -P -E tools/test_cars.py --bake

+X forward, +Z right, origin on the road midway between axles. All surfaces are original.
The study in tools/rtr is a visual reference only. See docs/assets-inventory.md for the designs.
"""
from collections import defaultdict
from dataclasses import dataclass
import json
from math import cos, sin, pi, sqrt
import struct

import numpy as np


@dataclass(frozen=True)
class Cabin:
    belt: float          # height at the foot of the windscreen
    cowl: float          # longitudinal positions, from the front towards the rear
    header: float
    roof_end: float
    tail: float
    inset: float         # narrowing from the shoulder to the edge of the roof
    rise: float          # belt rise to the back
    pillar: float        # top of the B pillar
    bonnet_drop: float


CABINS = {
    # Fabia and a longer, lower Scala-like hatch
    'small': Cabin(.925, .99, .32, -1.40, -1.865, .168, .072, -.30, .175),
    'compact': Cabin(.952, 1.075, .27, -1.32, -2.02, .187, .094, -.24, .216),
    # Octavia liftback and Combi share the bonnet and A pillars
    'sedan': Cabin(.948, 1.19, .31, -.96, -2.04, .181, .101, -.25, .206),
    'estate': Cabin(.948, 1.19, .31, -1.84, -2.236, .166, .078, -.25, .206),
    'suv': Cabin(1.055, 1.15, .41, -1.53, -2.102, .164, .095, -.245, .145),
    'mpv': Cabin(1.012, 1.295, .605, -1.97, -2.164, .131, .056, -.285, .195),
    'van': Cabin(1.103, 2.035, 1.245, -2.385, -2.507, .118, .031, .386, .185),
    'largeVan': Cabin(1.205, 2.455, 1.735, -2.789, -2.898, .156, .031, .646, .257),
    'box': Cabin(1.233, 2.972, 2.28, 1.26, 1.12, .133, 0, 1.42, .256),
    'truck': Cabin(1.667, 4.12, 3.848, 1.94, 1.64, .103, 0, 2.34, .18),
}
SIDES = (-1, 1)
PAINT = 'paint'
GLASS = 'glass'
TRIM = 'trim'
PLATE = 'plate_text'
LIGHTS = ['headlamp', 'brake', 'indicator_left', 'indicator_right', 'high_brake']
# sRGB. Colours are baked per vertex so trim, recesses and metal can share a draw.
COLOURS = {PAINT: 0x487990, GLASS: 0x324654, TRIM: 0x20232b, PLATE: 0xffffff,
           'headlamp': 0xd4e3eb, 'brake': 0xb61c28, 'indicator_left': 0xee8320, 'indicator_right': 0xee8320}
RUBBER, DARK, METAL, BRIGHT = 0x16191e, 0x0d1016, 0x889198, 0xc9d1d6
LEVELS = ('near', 'street', 'far')


def mix(a, b, f):
    return a + (b - a) * f


def unit(x):
    return min(1., max(0., x))


def steps(n):
    return [i/n for i in range(n+1)]


def linear(rgb):
    return tuple(round(((v / 255 + .055) / 1.055) ** 2.4, 5) for v in rgb.to_bytes(3, 'big'))


class Mesh:
    """A grid shares normals within one curved patch. Start a new patch at a fold."""
    def __init__(self):
        self.parts = defaultdict(list)

    def grid(self, mat, rows, out=None, colour=None, uv=None):
        p = np.asarray(rows, dtype=float)
        h, w, _ = p.shape
        idx = np.arange(h*w).reshape(h, w)[:-1, :-1].reshape(-1, 1, 1) + [[0, 1, w], [w, 1, w+1]]
        idx = idx.reshape(-1, 3)
        p = p.reshape(-1, 3)
        if out is not None:
            a, b, c = p[idx].transpose(1, 0, 2)
            if np.cross(b-a, c-a).sum(0) @ out < 0:
                idx = idx[:, ::-1]
        colour = COLOURS.get(mat, 0xffffff) if colour is None else colour
        rgb = np.tile(linear(colour), (len(p), 1)) if isinstance(colour, int) else np.asarray(colour).reshape(-1, 3)
        tex = np.asarray(uv).reshape(-1, 2) if uv is not None else np.zeros((len(p), 2))
        self.parts[mat].append((p, idx, rgb, tex))

    def block(self, pos, size, colour, mat=TRIM, *, side_colour=None):
        for k in range(3):
            face, shade = (TRIM, side_colour) if k == 2 and side_colour is not None else (mat, colour)
            for sign in SIDES:
                axis = np.eye(3)[k] * sign
                self.grid(face, [[pos + .5 * np.asarray(size) * (axis + np.roll([0, i, j], k))
                                  for i in SIDES] for j in SIDES], axis, shade)

    def stroke(self, points, width, offset, colour=DARK, mat=TRIM):
        # A ribbon on a panel, with its normal facing out of the panel.
        p = np.asarray(points)
        tangents = np.gradient(p, axis=0)
        across = np.cross(offset, tangents)
        across *= .5 * width / np.linalg.norm(across, axis=1)[:, None]
        self.grid(mat, [p-across, p+across], offset, colour)

    def geometry(self, mat):
        points, indices, colours, uv = zip(*self.parts[mat])
        offsets = np.cumsum([0] + [len(p) for p in points[:-1]])
        p = np.concatenate(points)
        faces = np.concatenate([i+o for i, o in zip(indices, offsets, strict=True)])
        a, b, c = p[faces].transpose(1, 0, 2)
        normals = np.cross(b-a, c-a)
        area = np.linalg.norm(normals, axis=1)
        if np.min(area) < 1e-10:
            raise ValueError(f'{mat}: degenerate face {p[faces[area.argmin()]]}')
        n = np.zeros_like(p)
        for corner in faces.T:
            np.add.at(n, corner, normals / area[:, None])
        n /= np.linalg.norm(n, axis=1)[:, None]
        if not np.isfinite(n).all():
            raise ValueError(f'{mat}: invalid normal')
        return p, n, np.concatenate(colours), np.concatenate(uv), faces


class Vehicle(Mesh):
    def __init__(self, t, level):
        super().__init__()
        self.t, self.id = t, t['id']
        self.c = CABINS[self.id]
        self.near, self.far = level == 'near', level == 'far'
        self.goods = self.id in ('box', 'truck')
        self.truck = self.id == 'truck'
        self.panel = self.id in ('van', 'largeVan')
        self.tall = self.panel or self.goods or self.id == 'mpv'
        self.L, self.W, self.A = t['length']/2, t['width']/2, t['wheelbase']/2
        self.R, self.H = t['wheelRadius'], t['height']
        self.roof = 2.86 if self.truck else 2.30 if self.goods else self.H
        self.B = t['track']/2 + .135 if self.goods else self.W
        self.start = self.c.tail if self.goods else -self.L + (.064 if self.tall else .085)
        self.end = self.L - (.09 if self.truck else .135)
        self.sill = self.R - .133 if not self.truck else .325
        self.arc = self.R + (.066 if self.tall else .046)
        self.n = 8 if self.near else 4 if not self.far else 3
        self.bands = [-1+2*f for f in steps(2*self.n)]
        self.instances = []
        self.build()

    def deck(self, x):
        c = self.c
        aft = unit((c.cowl-x)/(c.cowl-c.tail))
        hood = unit((x-c.cowl)/(self.end-c.cowl))
        return c.belt + c.rise * aft - c.bonnet_drop * (.38*hood + .62*hood**2)

    def breadth(self, x):
        # Plan taper and the roll at the corners, independently of the vertical profile.
        front, back = unit(1-(self.end-x)/.38), unit(1-(x-self.start)/.31)
        return self.B - .141*front**2.5 - (.139 if not self.goods else .052)*back**2.5

    def edge(self, x, f):
        # Body from sill to the glass line, with a tucked sill, convex door and rolled shoulder.
        # Rolled highlight under the belt, a shallow hollow below the crease.
        waist = max(0, 1-abs(f-.78)/.12)
        return self.breadth(x) - (.065*(1-f)**4 + .052*f**10 + .024*sin(f*pi)**2) + .008*waist

    def side(self, s, x, y, d=0):
        return x, y, s*(self.edge(x, unit((y-self.sill)/(self.deck(x)-self.sill)))+d)

    def build(self):
        for s in SIDES:
            self.flank(s)
        self.cabin()
        self.end_panel(1)
        if self.goods:
            self.cargo()
        else:
            self.end_panel(-1)
        self.block((0, self.sill+.056, 0), (2*self.A+.32, .112, self.t['track']-.33), DARK)
        if self.goods:
            # Frame and sprung cargo body with a visible gap over the axle.
            self.block((-.38, .68, 0), (2*self.L-1.1, .22, 1.10), DARK)
            for sign in SIDES:
                self.block((.09, .85, sign*.49), (2*self.A+.34, .15, .12), RUBBER)

    def bumper_stations(self):
        return [0, .48, 1] if self.far else [0, .13, .26, .32, .48, .55, .82, 1]

    def flank(self, s):
        out = (0, 0, s)
        angles = [pi*(1-f) for f in steps(2*self.n)]
        border = [(self.start, self.sill)]
        for a in ([self.A] if self.goods else [-self.A, self.A]):
            radius = self.arc
            # One continuous opening around each tyre, including the returns below the hub.
            arch = [(a-radius-.014, self.sill)]
            arch += [(a+radius*cos(q), self.R+radius*sin(q)) for q in angles]
            arch += [(a+radius+.014, self.sill)]
            border.extend(arch)
            outer = [(x, y, s*self.B) for x, y in arch]
            inner = [(x, y, s*(self.B-.23)) for x, y in arch]
            self.grid(TRIM, [inner, outer], colour=DARK, out=(0, -1, 0))
            # Close off the wheel well behind the tyre, including when steered.
            self.grid(TRIM, [[(x, self.sill-.018, z) for x, y, z in inner], inner], out, DARK)
            if not self.far:
                wide = 1.109 if self.id == 'suv' else 1.064
                lip = [(a+(x-a)*wide, self.R+(y-self.R)*wide, s*self.B) for x, y in arch]
                self.grid(TRIM if self.id == 'suv' else PAINT, [outer, lip], out)
                self.grid(PAINT, [lip, [(x, y, z-s*.05) for x, y, z in lip]], (0, 1, 0))
            if not self.near:
                continue
            self.stroke(np.array(outer)+[0, 0, s*.001], .012, out)
        border.append((self.end, self.sill))
        # Sample corners and the shoulder at fixed stations. Do not cover an arch with a sill.
        for x in (self.start+.038, self.start+.105, self.start+.215, self.end-.33, self.end-.21,
                  self.end-.108, self.end-.05, self.c.cowl, self.c.tail, self.c.pillar, 0):
            if self.start < x < self.end and min(abs(x-u) for u, _ in border) > .005 and abs(abs(x)-self.A) > self.arc+.014:
                border.append((x, self.sill))
        border.sort()
        rows = []
        # Match the bumper samples exactly on the outermost edges, avoiding open
        # seams at grazing angles without flattening the shoulder elsewhere.
        for j, v in enumerate([0, .68, 1] if self.far else [0, .105, .42, .69, .79, .89, .964, 1]):
            row = []
            for x, y in border:
                top = self.deck(x)
                h = mix(y, top, self.bumper_stations()[j] if x in (self.start, self.end) else v)
                point = self.side(s, x, h)
                if abs(abs(x)-self.A) < self.arc+.016:
                    point = (x, h, mix(s*self.B, point[2], unit(.28+v*1.35) if v else 0))
                row.append(point)
            rows.append(row)
        self.grid(PAINT, rows, out)
        # A broad repeater behind the top of the wheel arch, including on
        # crossing traffic small enough to use the rigid mesh.
        x = self.A-.31
        y = max(self.deck(x)-.105, self.R+self.arc+.006)
        self.block((x, y, s*(self.B-.015)), (.18, .066, .03), 0xf0af45, LIGHTS[2+(s > 0)])
        # Belt crease, bumper returns and wheel-arch clearance.
        if not self.far:
            self.doors(s)

    def doors(self, s):
        c = self.c
        out = (0, 0, s)
        rear = c.pillar if self.panel or self.goods else max(c.tail+.3, -self.A+.038)
        front = c.cowl-.135
        if self.panel:
            rear -= 1.31
        if self.near:
            for x in [rear, c.pillar, front] if not self.goods else [c.pillar, front]:
                d = abs(abs(x)-self.A)
                bottom = self.R + sqrt(self.arc**2-d**2)+.052 if d < self.arc else self.sill+.076
                top = self.deck(x)
                if bottom >= top:
                    continue
                self.stroke([self.side(s, x+.035*(f-1), mix(bottom, top, f), .01) for f in steps(10)], .009, out)
            for x in [c.pillar+.162] + ([] if self.goods else [c.pillar-.68 if not self.panel else c.pillar-.17]):
                y = self.deck(x)-.096
                p = self.side(s, x, y, .004)
                self.block(p, (.158, .031, .021), RUBBER)
                self.block((x, y+.009, p[2]+s*.012), (.133, .021, .012), METAL)
            if self.panel or self.id == 'mpv':
                self.stroke([self.side(s, x, self.deck(x)-.13, .008) for x in (self.start+.30, rear+.12)], .033, out)
        if not self.goods:
            limit = self.A-self.arc-.025
            high = self.tall or self.id == 'suv'
            # Cover the full rocker length including where the wings flare out.
            xs = [-limit, -limit+.085, 0, limit-.085, limit]
            self.grid(TRIM, [[(x, self.sill+v, s*(self.B-.004-.006*(1-abs(x)/limit))) for x in xs]
                             for v in (.012, .046, .101) if v <= .046 or high], out, RUBBER)
        for end in ([1] if self.goods else SIDES):
            x0 = self.end if end == 1 else self.start
            xs = [mix(x0, end*(self.A+self.arc+.03), u) for u in steps(8)]
            self.grid(TRIM, [[self.side(s, x, self.sill+v, .014) for x in xs]
                             for v in (.006, .044, .079 if self.tall or self.id == 'suv' else .052)], out, RUBBER)
        if self.near:
            x0, x1 = (self.start+.17, c.cowl) if self.goods else (self.start+.21, self.end-.18)
            xs = (mix(x0, x1, f) for f in steps(32))
            self.stroke([self.side(s, x, self.deck(x)-.045, .007) for x in xs], .009, out, METAL)
        # The sliding panel's rubbing strip, or a slim lower crease on the passenger doors.
        if self.near and not self.goods:
            limit = self.A-self.arc-.044
            xs = [mix(-limit, limit, f) for f in steps(8)]
            self.grid(TRIM, [[self.side(s, x, self.sill+.185+y+.038*(1-x/limit), .008) for x in xs]
                             for y in (0, .076 if self.panel else .045 if self.tall else .013)], out,
                      RUBBER if self.tall else METAL)


    def pane_edge(self, u, v):
        """Cabin side from trailing pillar (u=0) to screen, and shoulder (v=0) to cant rail."""
        c = self.c
        x0 = mix(c.tail, c.cowl, u)
        x1 = mix(c.roof_end, c.header, u)
        smooth = v**4
        x = mix(x0, x1, v*.85+.15*smooth)
        y = mix(self.deck(x0), self.roof-.077-.056*(2*u-1)**2, v)
        z = mix(self.edge(x0, 1), self.B-c.inset, .67*v+.33*smooth)
        return x, y, z

    def cabin(self):
        # The roof arches both ways. Bezier-like corner rolls at the header and both gutters.
        def roof(u, q):
            x, y, z = self.pane_edge(u, 1)
            return x+.046*(2*u-1)*(1-q*q), y+.077*(1-.45*q*q-.55*q**10), q*z

        self.grid(PAINT, [[roof(u, q) for q in self.bands] for u in steps(self.n*2)], (0, 1, 0))
        for end in SIDES:
            self.screen(end)
        for s in SIDES:
            self.windows(s)
            if not self.far:
                self.mirror(s)
            if self.id in ('estate', 'suv', 'mpv') and self.near:
                rail = [np.array(roof(u, s*.78))+[0, .017, 0] for u in steps(12)]
                for u, p in zip(steps(12), rail, strict=True):
                    p[1] = min(self.H, p[1]-.027*abs(2*u-1)**8)
                self.grid(TRIM, [rail, np.array(rail)-[0, .032, 0]], (0, 0, s), METAL)
                self.grid(TRIM, [rail, np.array(rail)-[0, 0, .042*s]], (0, 1, 0), METAL)

    def screen(self, end):
        c = self.c
        front = end > 0
        u = int(front)
        out = (end, .35, 0)
        x0 = c.cowl if front else c.tail
        last = self.end if front else self.start
        solid = not front and (self.goods or self.panel)
        # A hatchback has only a narrow ledge below the rear screen. The bow at
        # the glass foot must stay on that ledge, even at the centre of the car.
        bow = min(.045, .65 * abs(last-x0))

        def screen(q, v):
            x, y, z = self.pane_edge(u, v)
            bend = (1-q*q)
            return x+end*(mix(bow, .046, v)+.026*sin(pi*v))*bend, y+mix(.024, .077*(1+.55*(q*q+q**4+q**6+q**8)), v)*bend, q*z

        if x0 != last:
            def deck(q, f):
                x = mix(x0, last, f)
                y = self.deck(x)
                rib = .014 * sin(pi*f) * max(0, 1-abs(abs(q)-.62)*8) if front else 0
                return (x+end*bow*(1-q*q)*(1-f), y+.024*(1-q*q)+rib, q*self.edge(x, 1))
            self.grid(PAINT, [[deck(q, f) for q in self.bands] for f in steps(self.n)], (0, 1, 0))
            if self.near and front:
                for side in SIDES:
                    self.stroke([deck(.79*side, f) for f in steps(self.n)], .006, (0, 1, 0))
        if solid:
            self.grid(PAINT, [[screen(q, v) for q in self.bands] for v in steps(self.n)], out)
            if self.panel and not self.far:
                self.stroke([np.array(screen(0, v))+[-.005, 0, 0] for v in steps(self.n)], .018, out)
                for s in SIDES:
                    for f in (.21, .81):
                        self.block(np.array(screen(s*.944, f))+[-.021, 0, 0], (.041, .095, .081), METAL)
                    self.stroke([np.array(screen(s*.824, f))+[-.005, 0, 0] for f in steps(8)], .013, out)
            if self.panel:
                self.block(np.array(screen(0, .902))+[-.013, 0, 0], (.026, .068, .43), 0x9d151a, 'high_brake')
            return
        limit = .71 if self.id == 'largeVan' else .83 if self.goods else .93
        for lo, hi, mat in [(0, .051, TRIM), (.051, limit, GLASS), (limit, 1, PAINT)]:
            vs = [mix(lo, hi, f) for f in steps(self.n if mat == GLASS else 2)]
            for left, right, material in [(-1, -.935, PAINT), (-.935, .935, mat), (.935, 1, PAINT)]:
                qs = [mix(left, right, f) for f in steps(2*self.n if right-left > 1 else 1)]
                self.grid(material, [[screen(q, v) for q in qs] for v in vs], out,
                          uv=[[(1+.5*(q+1), v/limit) for q in qs] for v in vs])
        if not front:
            self.stroke([np.array(screen(q*.46, .877))+[-.015, .008, 0] for q in self.bands], .059, out, 0x901322, 'high_brake')
        if self.near:
            for s in SIDES:
                path = [np.array(screen(s*.935, v))+[end*.004, 0, 0] for v in steps(self.n)]
                self.stroke(path, .025, out)
            for q in ([-.51, .38] if front else [0]):
                path = [np.array(screen(q+.67*(u-.5), .082+.048*u))+[end*.009, .004, 0] for u in steps(6)]
                self.stroke(path, .016, out)

    def windows(self, s):
        c = self.c
        # Build windows and pillars as adjacent strips. Narrow the top corners of each pane.
        b = (c.pillar-c.tail)/(c.cowl-c.tail)
        pillar = .044/(c.cowl-c.tail)
        back = .096 if self.id in ('estate', 'suv', 'mpv') else .137
        regions = [(0, b-pillar, PAINT)]
        if not (self.panel or self.goods):
            regions = [(0, back, PAINT)]
            if self.id in ('estate', 'suv', 'mpv'):
                regions += [(back, .282, GLASS), (.282, .306, TRIM)]
            regions.append((regions[-1][1], b-pillar, GLASS))
        regions += [(b-pillar, b+pillar, TRIM), (b+pillar, .952, GLASS), (.952, 1, PAINT)]
        out = (0, 0, s)

        def at(u, v):
            # Keep B pillar upright while the A and D pillars lean.
            x, y, z = self.pane_edge(u, v)
            top = mix(c.roof_end, c.header, b)
            y += .056*(2*u-1)**2*v
            x += (c.pillar-.052-top)*min(u/b, (1-u)/(1-b))*v
            y -= .056*(2*(x-mix(c.tail, c.roof_end, v))/(mix(c.cowl-c.tail, c.header-c.roof_end, v))-1)**2*v
            return np.array([x, y, z*s])

        top = .677 if self.id == 'largeVan' else .801 if self.goods else .891
        for left, right, mat in regions:
            us = steps(1 if right-left < .045 else self.n)
            parts = [(0, 1, mat)] if mat == PAINT else [(0, .072, PAINT), (.072, top, mat), (top, 1, PAINT)]
            for a, end, material in parts:
                vs = steps(2 if end-a < .2 else self.n)
                rows = []
                for v in vs:
                    row = []
                    for f in us:
                        u = mix(left, right, f)
                        rounding = (.045*(2*f-1)**6 if mat == GLASS else 0)
                        row.append(at(u, mix(a, end, v) - rounding * (v if end == top else 1-v if a == top else 0)))
                    rows.append(row)
                self.grid(material, rows, out, uv=[[(f, v) for f in us] for v in vs])
                if material == GLASS and not self.far:
                    for edge in [rows[-1], rows[0], [r[0] for r in rows], [r[-1] for r in rows]]:
                        self.stroke(np.asarray(edge)+[0, 0, s*.006], .022, out, RUBBER)
            if self.near and mat == PAINT and right-left > .3 and self.panel:
                # Shallow swage around the window blank on the sliding cargo door.
                for v in (.105, top):
                    self.stroke([at(mix(.05, right-.03, f), v)+[0, 0, s*.005] for f in steps(10)], .014, out, METAL)
                for u in (.045, right-.034, right*.52):
                    self.stroke([at(u, mix(.105, top, v))+[0, 0, s*.006] for v in steps(8)], .012, out, RUBBER)

    def mirror(self, s):
        tip = self.t['mirrors']*.5
        h = .149 if self.tall else .063
        a = .105 if self.tall else .088
        x = self.c.cowl-.205
        y = self.c.belt+(.204 if self.tall else .105)
        z = tip-a
        self.block((x, y-h*.45, s*(self.B+z-.135)*.5), (.071, .036, z-self.B+.155), RUBBER)
        # Rounded housing with a flat reflective back.
        us = [pi*2*f for f in steps(12)]
        # A tall commercial mirror has a straighter outer edge and a longer arm.
        def curve(q):
            return q * (1.42-.42*q*q) if self.tall else q * (1.19-.19*q*q)
        def ring(r, dx):
            return [(dx, h*r*curve(sin(q)), a*r*curve(cos(q))) for q in us]

        rim = ring(1, .009)
        cover = "mirror_cap" if not self.tall else TRIM
        cap = Mesh()
        cap.grid(cover, [ring(.10, .086), ring(.77, .063), rim])
        cap.block((.078, 0, 0), (.016, h*.26, a*.29), None, cover)
        self.instances.append((cover, cap.geometry(cover), (x, y, s*z), False))
        shell = np.array([rim, ring(.94, -.046), ring(.05, -.047)]) + (x, y, s*z)
        self.grid(TRIM, shell[:2], colour=RUBBER)
        self.grid(TRIM, shell[1:], (-1, 0, 0), METAL)

    def end_panel(self, sign):
        front = sign == 1
        x = self.end if front else self.start
        d = self.deck(x)
        out = (sign, 0, 0)
        low = self.sill
        # The bumper is broadest at its rub strip. Return its corners into the wings.
        def face(z, y, recess=0):
            f = unit((y-low)/(d-low))
            q = z / self.edge(x, f)
            curvature = 1-abs(q)**3
            crown = .016 - (.069 if front else .05)*abs(f-.48)**1.4
            roll = .019*unit((.23-f)/.23)
            crown += self.L-abs(x)-.034
            crown -= .024*unit((.17-f)/.17) + .022*unit((f-.72)/.28)
            return sign*(abs(x)+curvature*(crown-roll)-recess), y+.024*(1-q*q)*f**7, z

        fs = self.bumper_stations()
        self.grid(PAINT, [[face(q*self.edge(x, f), mix(low, d, f)) for q in self.bands] for f in fs], out)

        # Connect the bonnet (or hatch lip) to the top of the bumper. The ends
        # converge at the wings. Overlap the deck by 0.2 mm to keep the last
        # triangles open after rounding to the common position grid.
        qs = [q*.999 for q in self.bands]
        lip = [[(x-sign*.0002, d+.024*(1-q*q), q*self.edge(x, 1)) for q in qs],
               [face(q*self.edge(x, 1), d) for q in qs]]
        self.grid(PAINT, lip, (0, 1, 0))

        def insert(mat, shade, path, lift=.009, end_side=None):
            # Sweep a shaped insert over the face. Each station is z, bottom, top.
            rows = [[face(z, mix(a, b, f), -lift) for z, a, b in path] for f in (0, .5, 1)]
            if mat == 'headlamp':
                shade = [[linear(value)] * len(path) for value in (0x576777, 0xd9e1eb, 0x8793a0)]
            self.grid(mat, rows, out, shade)
            if self.near and lift > .006:
                for edge in (rows[0], rows[-1]):
                    self.grid(TRIM, [edge, np.array(edge)-[sign*lift, 0, 0]], (0, -1 if edge is rows[0] else 1, 0), RUBBER)
                if end_side:
                    for j, s in ((0, -end_side), (-1, end_side)):
                        edge = np.array(rows)[:, j]
                        self.grid(TRIM, [edge, edge-[sign*lift, 0, 0]], (0, 0, s), RUBBER)

        def band(z, y, h, shade=RUBBER, lift=.008):
            insert(TRIM, shade, [(q*z, y + .02*q*q, y+h+.02*q*q) for q in self.bands], lift)

        panel = self.panel or self.goods
        y = d - (.243 if panel else .16)
        # A lower lip follows the bumper's curved return.
        if not self.far:
            band(self.edge(x, 0)-.025, low+.006, .042 if not panel else .068)
            if not front:
                band(self.edge(x, .34)-.04, low+.161, .019, RUBBER)
                band(self.B*.49, d-.306, .018, BRIGHT)
        half = self.B-.169
        height = .20 if panel else .139
        suv = self.id == 'suv'
        compact = self.id == 'compact'
        small = self.id == 'small'
        if front:
            # Taller slats for early hatches, a flatter lamp and wide air intake
            # on the later compact, stacked lighting and a skid plate on the SUV.
            grille = half*{'truck': .732, 'small': .465, 'compact': .548, 'mpv': .533,
                           'suv': .624, 'van': .624, 'largeVan': .512, 'box': .512}.get(self.id, .59)
            if small or self.id == 'mpv':
                y -= .024
                height += .021
            if compact or suv:
                y += .035
                height -= .036
            if self.truck:
                y = .68
            base = y-(.18 if panel else .127 if suv else .042 if compact else .019)
            top = y+height if not self.truck else 1.34
            insert(TRIM, DARK, [(q*grille, base+.045*abs(q)**4, top-.031*abs(q)**3) for q in self.bands])
            if panel:
                for yy in np.linspace(base+.04, top-.04, 5 if self.truck else 3):
                    band(grille*.96, yy, .025, METAL, .017)
            if not self.far:
                for y0 in (base, top):
                    self.stroke([face(q*grille, y0+(.035*q**4 if y0 == base else -.023*abs(q)**3), -.009)
                                 for q in self.bands], .014, out, BRIGHT)
                if self.near:
                    for q in range(-6, 7, 2 if small or suv else 1) if not panel else ():
                        z = grille*q/7
                        self.stroke([face(z, base+.028, -.013), face(z, top-.018, -.013)], .021 if small or suv else .011, out, METAL)
                    self.block(face(0, top-.019, -.017), (.021, .055, .074), BRIGHT)
                    self.block(face(0, top-.019, -.029), (.006, .041, .05), DARK)
            if compact:
                insert(TRIM, DARK, [(half*q, low+.061+.021*q*q, low+.154-.061*q**6) for q in self.bands], .012)
            elif not self.truck:
                band(half*(.52 if small else .77 if suv else .88), low+.074, .1 if not panel else .135)
            if not self.far:
                if suv:
                    band(half*.98, low+.031, .056)
                    band(half*.62, low+.023, .044, METAL, .017)
                if panel:
                    band(half*.96, low+.014, .173, RUBBER, .012)
                    band(half*.53, low+.067, .055, DARK, .019)
                if self.near:
                    # Parting line of the moulded bumper wraps outside the plate.
                    for side in SIDES:
                        line = [face(side*half*q, low+.281+.058*q*q, -.006) for q in (.47, .61, .78, .93)]
                        self.stroke(line, .009, out, 0x474b53)
        else:
            band(half*.94, low+.054, .068)
            if suv and not self.far:
                band(half*.97, low+.018, .147)
                band(half*.58, low+.021, .055, METAL, .016)
            if self.panel:
                self.stroke([face(0, mix(low+.18, d, f), -.006) for f in steps(8)], .016, out)
            if not self.far:
                band(half*.62, y-.122, .012, METAL)
        for side in SIDES:
            self.lamp(sign, side, face, grille+.014 if front else half*.489, y, height)
            if front and suv and not self.far:
                # The lower projector follows the sweep of the upper lens.
                path = [(side*half*f, y-a, y-b) for f, a, b in (
                    (.680, .086, .040), (.701, .101, .025), (.832, .092, .021),
                    (.951, .072, .018), (.977, .054, .028))]
                insert(TRIM, DARK, [(z, a-.009, b+.009) for z, a, b in path], .010, side)
                insert('headlamp', None, [(mix(z, side*.83*half, .092), a, b) for z, a, b in path], .015, side)
            if front and self.near:
                start = .046 if self.truck else .074
                width = .098 if suv or compact else .064
                insert(TRIM, DARK, [(side*half*f, low+start, low+start+width+.035*f) for f in (.676, .87, .96)], .015)
                insert(TRIM, METAL, [(side*half*f, low+.112, low+.143) for f in (.735, .91)], .021)
        if not self.far and not front:
            for s in SIDES:
                path = [face(s*half*mix(.75, .53, f**.3), mix(d-.158, low+.181, f), -.012) for f in steps(8)]
                self.stroke(path, .013, out)
                insert(TRIM, 0xb61c28, [(s*half*f, low+.093, low+.131) for f in (.632, .86)], .012)
            self.stroke([face(q*half*.53, low+.181, -.012) for q in self.bands], .012, out)
            if self.panel:
                self.block(face(-.12, d-.088, -.009), (.031, .06, .176), RUBBER)
        self.plate(sign, low+.224 if front else d-.396 if not self.panel else low+.319)

    def lamp(self, sign, side, face, inner, bottom, height):
        """One lens follows the bumper to the corner, then turns onto the wing."""
        front = sign == 1
        x = self.end if front else self.start
        deck = self.deck(x)
        tall = not front and (self.tall or self.id == 'small')
        slim = self.id in ('compact', 'suv')
        if tall:
            inner = (self.B-.169)*.71
            bottom -= .167
            height += .16
        elif not front:
            if self.id == 'compact':
                inner = (self.B-.169)*.332
            bottom -= .032
            height += .032
        elif slim:
            bottom -= .013
            height += .013
        # The outer edge stays broad and ends in a short radius instead of a point.
        reach = .068 if self.truck else .088 if tall else .132 if slim else .106
        rake = .006 if tall or self.truck else .035 if slim else .022
        turn = LIGHTS[2+(side > 0)]
        light = 'headlamp' if front else 'brake'
        out = (sign, 0, side)
        us = [0, .08, .28, .56, .73, .9, 1, 1.33, 1.72, 1.92, 2]
        vs = [0, .28, .64, 1] if tall else [0, .18, .71, 1]
        cut = 0 if tall else us.index(.56)
        if self.far:
            # At 80 m the narrower front insert could hit a single pixel
            # on a cab-over. Reserve more of the face for the amber band.
            us = [0, .28, .56, 1, 1.55, 2]
            vs = [0, .25, .69, 1] if tall else [0, .14, .77, 1]
            cut = 0 if tall else us.index(.28 if front else .56)

        def point(u, v, lift=.014):
            # u = 0 at the grille or tailgate, 1 on the fold and 2 at the end of
            # the return. The shared corner is at the panel width at this height.
            f = min(u, 1.)
            wing = u-f
            radius = .016 * abs(u-1)**16
            lo = bottom + rake*f + wing*(.012 if tall else .016) + radius
            hi = min(deck-.016, bottom+height+.45*rake*f) + .002*wing - radius
            y = mix(lo, hi, v)
            if front:
                lift += .006*4*v*(1-v)
            if wing:
                return self.side(side, x-sign*reach*wing, y, lift)
            edge = self.edge(x, unit((y-self.sill)/(deck-self.sill)))
            z = mix(inner, edge, f)
            # Rotate the offset through the corner with the surface. Keep the
            # lens within the bonnet line and the inner edge clear of the grille.
            px, py, _ = face(side*z, y, -lift*(1-f**8))
            return px, py, side*(z+lift*f**8)

        grid = np.array([[point(u, v) for u in us] for v in vs])
        # Split along shared edges for the amber insert. No coplanar overlays or
        # gaps between the lens and its separately switched indicator.
        palette = (0x556475, 0xb7c7d4, 0x8799aa, 0x394252) if front else (0x490d1a, 0xb11b29, 0x99111d, 0x580914)
        colours = np.array([[linear(c)] * len(us) for c in palette])
        # Each unit across the inner face holds one reflector. Clamp at the
        # last complete cup so the pattern stops where the indicator starts.
        cups = 1 if self.id == 'small' or self.truck else 2
        uv = np.array([[(min(u/.56, 1)*cups, v) for u in us] for v in vs])
        if cut:
            self.grid(light, grid[:, :cut+1], out, colours[:, :cut+1], uv[:, :cut+1])
        for i, mat in enumerate((light, turn, light)):
            self.grid(mat, grid[i:i+2, cut:], out, None if mat == turn else colours[i:i+2, cut:], uv[i:i+2, cut:])

        if self.far:
            return
        # Flare the gasket out from the lens, with shared corners all the way
        # back into the body. The inner end sits next to the grille.
        rim = grid - np.array(out)*.002
        rim[0, :, 1] -= .009
        rim[-1, :, 1] += .009
        rim[:, 0, 2] -= side*.008
        rim[:, -1, 0] -= sign*.009
        for points, edge, normal in (
            (grid[0], rim[0], (0, -1, 0)), (grid[-1], rim[-1], (0, 1, 0)),
            (grid[:, 0], rim[:, 0], (0, 0, -side)), (grid[:, -1], rim[:, -1], (-sign, 0, 0)),
        ):
            self.grid(TRIM, [points, edge], out, DARK)
            self.grid(TRIM, [edge, edge - np.array(out)*.020], normal, RUBBER)
        if self.near and not front:
            self.stroke([point(u, .095, .018) for u in us[1:-1]], .008, out, 0xf67470)

    def plate(self, sign, y):
        if self.far:
            self.block((sign*(self.L-.018), y, 0), (.036, .107, .48), BRIGHT)
            return
        self.block((sign*(self.L-.048), y, 0), (.09, .132, .506), RUBBER)
        plate = Mesh()
        plate.grid(PLATE, [[(0, v*.056, u*.246) for u in SIDES] for v in SIDES],
                   (1, 0, 0), uv=[[(.5-.5*u, .5+.5*v) for u in SIDES] for v in SIDES])
        self.instances.append((PLATE, plate.geometry(PLATE), (sign*self.L, y, 0), sign < 0))

    def cargo(self):
        c, w = self.c, self.W
        rear = -self.L+.046
        end = c.tail-.065
        y = 1.185 if self.truck else .985
        # The cab and its detachable load body age differently. Preserve the
        # chosen livery on the cab with a pale insulated panel on the van box.
        # Colour the sides themselves. A second skin fights the painted face at a distance.
        self.block(((end+rear)/2, (self.H+y)/2, 0), (end-rear, self.H-y, w*2), None, PAINT,
                   side_colour=None if self.truck else 0xe9ebee)
        self.block(((end+rear)/2, y-.069, 0), (end-rear, .138, w*1.95), RUBBER)
        self.block((rear-.012, (self.H+y)*.5, 0), (.027, self.H-y-.105, 2*w-.139), 0xbec5c8)
        self.block((rear-.026, (self.H+y)*.5, 0), (.014, self.H-y-.10, .016), DARK)
        self.block((rear, y-.27, 0), (.084, .216, w*1.90), RUBBER)
        self.plate(-1, y-.27)
        for s in SIDES:
            self.block((rear-.032, y-.27, s*(w-.45)), (.023, .17, .32), None, 'brake')
            self.block((rear-.032, y-.27, s*(w-.187)), (.023, .17, .186), None, LIGHTS[2+(s > 0)])
            self.block((-self.A, self.R+self.arc+.042, s*(self.t['track']/2)), (2*self.arc+.06, .073, .28), DARK)
            if self.far:
                continue
            # Lower frame, top rail, cargo-box corner posts and rear locking rods.
            for yy in (self.H-.031, y+.031):
                self.block(((end+rear)*.5, yy, s*(w-.006)), (end-rear, .062, .021), METAL)
            for x in (end-.035, rear+.035):
                self.block((x, (self.H+y)/2, s*(w-.006)), (.07, self.H-y, .021), BRIGHT)
            self.block((rear-.03, (self.H+y)/2, s*.462), (.029, self.H-y-.189, .032), METAL)
            self.block((rear-.039, y+.48, s*.353), (.012, .04, .232), DARK)
            self.block((-self.A-self.arc, self.R, s*(self.t['track']/2)), (.045, self.R*1.73, .275), RUBBER)
            self.block((0, .576, s*(w-.225)), (2.12, .407, .338), METAL)
            if self.near:
                # Reflective edge tape and two locks on each leaf of the tailgate.
                self.block((rear-.029, y+.105, s*w*.475), (.014, .031, w*.80), 0xbc3021)
                for yy in (y+.131, self.H-.131):
                    self.block((rear-.031, yy, s*.462), (.029, .058, .086), DARK)
                self.block((rear-.033, self.H-.088, s*(w-.12)), (.024, .053, .119), 0xb61c28)
                if self.truck:
                    for xx in np.linspace(rear+.57, end-.57, 8):
                        self.grid(TRIM, [[(xx+u, yy, s*(w+.001)) for u in (-.009, .009)]
                                         for yy in (y+.062, self.H-.061)], (0, 0, s), METAL)
                for k in range(3):
                    self.block((rear-.03, y+.245+k*(self.H-y-.49)*.5, s*(w-.121)), (.03, .082, .16), METAL)
                for k in range(5):
                    self.block((rear+.34+k*.87, y-.065, s*(w*.975)), (.118, .051, .009), 0xffb032)



def wheel(t, level):
    """Turned sidewall, cast rim and hub about Z. One mesh reused by four nodes."""
    g = Mesh()
    radius = t['wheelRadius']
    far = level == 'far'
    steel = t['id'] in ('van', 'largeVan', 'truck', 'box', 'mpv')
    n = 8 if far else 24 if level == "near" else 12
    ring = [2*pi*f for f in steps(n)]

    def section(r, z):
        return [(radius*r*cos(a), radius*r*sin(a), z) for a in ring]

    def lathe(profile, shade):
        g.grid('wheel_vertex', [section(r, z) for r, z in profile], colour=shade)

    lathe([(1, -.076), (1, .076)], RUBBER)
    for s in SIDES:
        profile = [(1, .076), (.61, .095)] if far else [(1, .076), (.966, .094), (.84, .104), (.643, .097)]
        lathe([(r, z*s) for r, z in profile[::s]], 0x26282a)
        if far:
            lathe([(.61, .095*s), (.02, .095*s)][::s], METAL)
            continue
        lathe([(.65, .098*s), (.615, .106*s), (.545, .099*s)][::s], BRIGHT)
        lathe([(.55, .094*s), (.165, .094*s)][::s], 0x31353a if steel else 0x40434a)
        lathe([(.237, .099*s), (.193, .112*s), (.025, .112*s)][::s], METAL)
        spokes = 8 if steel else (6 if t['id'] in ('small', 'compact') else 5)
        for i in range(spokes):
            a = i*2*pi/spokes
            span = .242 if steel else .158
            g.grid('wheel_vertex', [[(r*radius*cos(a+d), r*radius*sin(a+d), z*s)
                                     for d in (-width, width)] for r, width, z in
                                    [(.165, .297, .112), (.337, span, .105), (.592, span*.86, .102)]],
                   (0, 0, s), 0x9ca5ab if steel else BRIGHT)
            if level == 'near':
                # Lug recess and a highlight on the outer face of each spoke.
                g.block((radius*.154*cos(a), radius*.154*sin(a), .113*s), (.013, .013, .004), DARK, 'wheel_vertex')
                if not steel:
                    line = [(radius*r*cos(a+.078), radius*r*sin(a+.078), z*s)
                            for r, z in ((.202, .113), (.337, .108), (.59, .104))]
                    g.stroke(line, .009, (0, 0, s), METAL, 'wheel_vertex')
    return g


# A common grid keeps creases and indicator seams coincident across materials.
# The truck reaches 4.25 m either way. One step is about 0.13 mm.
GRID = 7600
WHEEL_RADIUS = .325


class Pack:
    """One named root per scene, with shared mesh, accessor and buffer tables."""
    def __init__(self, quantized):
        self.quantized = quantized
        self.data = bytearray()
        self.views, self.accessors, self.meshes, self.materials = [], [], [], []
        self.nodes, self.scenes = [], []
        self.blocks, self.arrays, self.shapes, self.palette = {}, {}, {}, {}

    def store(self, a, kind, component=5126, positions=False):
        a = a.astype({5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5126: '<f4'}[component])
        # Each vertex starts on a four-byte boundary, even for BYTE VEC3.
        stride = 0
        if component in (5120, 5122):
            stride = 4*a.itemsize
            raw = np.pad(a, ((0, 0), (0, 1))).tobytes()
        else:
            raw = a.tobytes()
        if raw not in self.blocks:
            self.blocks[raw] = len(self.views)
            view = dict(buffer=0, byteOffset=len(self.data), byteLength=len(raw))
            if stride:
                view['byteStride'] = stride
            self.views.append(view)
            self.data.extend(raw)
            self.data.extend(bytes(-len(self.data) % 4))
        index = self.blocks[raw]
        if self.views[index].get('byteStride', 0) != stride:
            raise ValueError('incompatible buffer strides')
        key = (index, kind, component, positions)
        if key not in self.arrays:
            self.arrays[key] = len(self.accessors)
            acc = dict(bufferView=index, componentType=component, type=kind, count=len(a))
            if positions:
                acc.update(min=a.min(0).tolist(), max=a.max(0).tolist())
            if component in (5120, 5121, 5122):
                acc['normalized'] = True
            self.accessors.append(acc)
        return self.arrays[key]

    def material(self, name):
        if name not in self.palette:
            self.palette[name] = len(self.materials)
            colour = linear(COLOURS[PAINT if name == 'mirror_cap' else name]) if name in (PAINT, GLASS, 'mirror_cap') else (1, 1, 1)
            pbr = dict(baseColorFactor=[*colour, 1], metallicFactor=0, roughnessFactor=.48)
            self.materials.append(dict(name=name, pbrMetallicRoughness=pbr))
        return self.palette[name]

    def mesh(self, name, geo, roles=None):
        p, n, rgb, uv, idx = geo
        if len(p) >= 65535:
            raise ValueError(f'{name} needs wider indices')
        if self.quantized:
            if np.abs(p).max()*GRID > 32767:
                raise ValueError(f'{name} outside the vehicle grid')
            p, n = np.rint(p*GRID), np.rint(n*127)
        attrs = {'POSITION': self.store(p, 'VEC3', 5122 if self.quantized else 5126, positions=True),
                 'NORMAL': self.store(n, 'VEC3', 5120 if self.quantized else 5126)}
        if name in (PLATE, 'headlamp', GLASS):
            attrs['TEXCOORD_0'] = self.store(uv, 'VEC2')
        if roles is not None:
            attrs['_ROLE'] = self.store(roles, 'SCALAR')
        if name not in (PAINT, PLATE, GLASS, 'mirror_cap'):
            rgba = np.column_stack((np.rint(rgb*255), np.full(len(p), 255)))
            attrs['COLOR_0'] = self.store(rgba, 'VEC4', 5121)
        indices = self.store(idx.ravel(), 'SCALAR', 5123)
        key = (name, tuple(attrs.items()), indices)
        if key not in self.shapes:
            self.shapes[key] = len(self.meshes)
            prim = dict(attributes=attrs, material=self.material(name), indices=indices)
            self.meshes.append(dict(name=name, primitives=[prim]))
        return self.shapes[key]

    def node(self, **props):
        self.nodes.append(props)
        return len(self.nodes)-1

    def add(self, t, level):
        body = Vehicle(t, level)
        name = f"{t['id']}--{level}"
        scale = 32767/GRID if self.quantized else 1
        children = []
        root = self.node(name=name, children=children)
        self.scenes.append(dict(nodes=[root]))
        if level == 'far':
            # Keep each rigid car a single primitive and a single draw.
            geo, roles = distant(body)
            mesh = self.mesh(TRIM, geo, roles)
            children.append(self.node(mesh=mesh, scale=[scale]*3))
            return
        for mat in body.parts:
            children.append(self.node(mesh=self.mesh(mat, body.geometry(mat)), scale=[scale]*3))
        for mat, geo, pos, reverse in body.instances:
            rotate = dict(rotation=[0, 1, 0, 0]) if reverse else {}
            children.append(self.node(mesh=self.mesh(mat, geo), translation=pos, scale=[scale]*3, **rotate))

        # One mesh per rim design and level. The tyre width is independent of radius.
        tyre = wheel(dict(t, wheelRadius=WHEEL_RADIUS), level)
        mesh = self.mesh('wheel_vertex', tyre.geometry('wheel_vertex'))
        radius = scale*body.R/WHEEL_RADIUS
        for x in (body.A, -body.A):
            for s in SIDES:
                key = ('F' if x > 0 else 'R')+('R' if s > 0 else 'L')
                w = self.node(name=name+'--wheel_'+key, mesh=mesh, scale=[radius, radius, scale])
                children.append(self.node(name=name+'--steer_'+key, children=[w], translation=[x, body.R, s*t['track']/2]))

    def glb(self):
        doc = dict(asset=dict(version='2.0', generator='Prague street vehicles #864'), scene=0, scenes=self.scenes,
                   nodes=self.nodes, meshes=self.meshes, materials=self.materials, buffers=[dict(byteLength=len(self.data))],
                   bufferViews=self.views, accessors=self.accessors)
        if self.quantized:
            doc['extensionsRequired'] = doc['extensionsUsed'] = ['KHR_mesh_quantization']
        header = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode()
        header += b' ' * (-len(header) % 4)
        return (struct.pack('<4sIII4s', b'glTF', 2, 28+len(header)+len(self.data), len(header), b'JSON') + header
                + struct.pack('<I4s', len(self.data), b'BIN\0') + self.data)


def distant(body):
    parts, roles = [], []
    for name in body.parts:
        geo = body.geometry(name)
        role = 1 if name == PAINT else 2 if name == GLASS else 3+LIGHTS.index(name) if name in LIGHTS else 0
        parts.append(geo)
        roles.append(np.full(len(geo[0]), role))
    p, n, col, uv, idx = wheel(body.t, 'far').geometry('wheel_vertex')
    for x in (body.A, -body.A):
        for s in SIDES:
            parts.append((p+[x, body.R, s*body.t['track']/2], n, col, uv, idx))
            roles.append(np.zeros(len(p)))
    positions, normals, rgb, uv, faces = zip(*parts)
    offsets = np.cumsum([0]+[len(q) for q in positions[:-1]])
    idx = np.concatenate([i+o for i, o in zip(faces, offsets, strict=True)])
    return (np.concatenate(positions), np.concatenate(normals), np.concatenate(rgb), np.concatenate(uv), idx), np.concatenate(roles)


def pack(types, *, quantized=True):
    """The float variant is for comparison in tests and the viewer only."""
    fleet = Pack(quantized)
    for t in types:
        for level in LEVELS:
            fleet.add(t, level)
    return fleet.glb()
