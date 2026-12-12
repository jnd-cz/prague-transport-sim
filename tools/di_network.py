# SPDX-License-Identifier: AGPL-3.0-or-later
"""DI's track network as a graph, and routes matched over it (#237).

    python -P -E tools/di_network.py --line 17     # build the network, match the line's routes, print what was found

The current DTM transport layer (DI) is the drawn network: its chains (tools/di_tracks.py `Source`, records merged
end to end) split into edges at every place where tracks meet. Nothing of OSM's graph is moved onto it; OSM says
which of it a line uses (its route relations, the GTFS shapes as now) and what it is (bridges, tunnels, switches'
tags).

**Nodes** where DI's tracks meet:
- record ends that meet (within JOIN): a fork, a crossing drawn as four records, a track end;
- a chain's lone end on another chain's middle (within ATTACH): a branch the provider did not split the through
  track for (Palackého náměstí); where the branch first runs on the track as a copy, it joins where it leaves;
- two records overlapping in line, each end on the other's middle (OVERLAP_JOIN): one track, joined halfway along the
  overlap (#934: DI enters a track's next record a few metres back over the last one's end, Spořilov, Smíchov, Kobylisy);
- ends meeting on another chain's middle, one of them leaving in line with it: a branch (#934: north of Vítězné
  náměstí the straight branch starts where three records end, on the curving track);
- an interlaced branch (`Source.interlaced`, Čechův most, Ohrada) joins the through track at its tip;
- two chains crossing inside both (a diamond crossing drawn through).

**Passing a node:** a train goes from one edge into another only where they continue each other: their directions
out of the node (over LOOK m) within TURN of opposite. So from a switch's toe into either leg and back, straight
across a crossing; never from one leg of a switch into the other, never round a crossing's corner.

**A route** (a sequence of positions: OSM's route nodes) is matched as one sequence over the graph (a hidden
Markov model, Viterbi): every STEP m of the route a state is an edge, a direction and a place along it near the
route; the next state follows the previous along the graph, through the passes above, about as far as the route
went. A state off the network (OSM's own line) is allowed at a cost where DI has no track.
"""
import bisect
import heapq
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.ops import substring

sys.path.insert(0, str(Path(__file__).resolve().parent))
import di_tracks  # noqa: E402
import sources  # noqa: E402  (fact_state, #670)

JOIN = di_tracks.JOIN    # m: record ends this near meet
ATTACH = 0.5             # m: a lone chain end this near another chain's middle joins it there
OVERLAP_JOIN = 20.0, 0.08, 0.20  # m: two records overlapping in line by up to this (Kobylisy: 15 m), each end on the
                           # other's middle and lying within the second of each other along the overlap, are one track (DI's
                           # re-entries differ from the old records by up to 8.8 cm; an interlaced track runs 9-17 cm beside
                           # its partner and stays two); within the third where the two were entered on different dates: a
                           # track surveyed again over an old record (Spořilov under the railway bridge: 2026-06-05 over
                           # 2025-01-30's incomplete data, the new track 17.6 cm off the old one at its end)
MEET_ON = 0.05, 5.0      # m: ends meeting this near another chain's middle, and this far from its ends, are a branch of it
                         # (the straight branch north of Vítězné náměstí: 0.8 cm; at 0.2-0.43 m, 45 places, they were records of a
                         # track running beside it; nearer its end the track runs on past the fork: _folded_stubs, Kobylisy)
END_CLEAR = 0.5          # m: a split point this near a chain's end is that end
TIP_MATCH = 1.0          # m: a switch whose fork lies this near the point the maintainer's tip gives it is at that point
                         # already (as the maintainer's placed stop signs, #670: within 1 m is a match; DI's fork at
                         # Ohrada lies 0.75 m along the track from the maintainer's pin since #368, Podolská's 0.18 m)
LOOK = 2.0               # m along an edge for its direction out of a node
TURN = 16.0              # degrees: two edges at a node continue each other when their directions out of it are within
                         # this of opposite (measured on DI 2026-10-31: of 913 switches' diverging legs against their
                         # toe 875 lie within 5°, 912 within 15°; of 1,492 corners of four-way nodes 95 lie within 20°,
                         # the shallow crossings from 15°: Nádraží Braník's at 21-29°)
PARALLEL = 5.0           # degrees: ends of one node this near one direction run parallel
OSM_TURN = 35.0          # degrees, and
OSM_LOOK = 6.0           # m: the same for one of OSM's edges at one of its nodes (tools/osm_tracks.py)
GAUNTLET_LOOK = 5.0      # m out along parallel ends where their order across the track is read
GAUNTLET_RUN = 10.0      # m out along parallel ends where a gauntlet's tracks still lie within its width
GAP = 2.0                # m: two track ends facing each other this near are one track
CROSS_GAP = 8.0          # m: two track ends facing each other across a crossing this far apart are one track
CROSS_TURN = 30.0        # degrees: such ends face each other, and the gap runs along them, within this
ARCHIVE_NEAR = 1.0       # m: the archive's axis this near both ends of a gap fills it
RESURVEY = 1.0, 10.0     # m: a track entered later whose dead end lies this near an older track's middle and runs beside
                         # it, this near, for this far is the older track surveyed again (Nádraží Holešovice: 2026-08-31 over
                         # 2026-01-20, 0.24 m beside it, 0.44 m at its end; the one such end in the city over 0.2 m, 2026-12-04)
WELD_EASE = 25.0         # m from each joint of a track surveyed again with the old track over which it eases from the old
                         # track's line onto its own survey (_eased; Nádraží Holešovice: the new record lies 0.27 m off the
                         # old 5 m before it meets it, which made an 18-20 m radius over 5 m in the loop's 40 m curve)
BRANCH_GAP = 4.0         # m: a dead end this near another track's middle may be a branch DI ended short of it (_branch_gaps)
BRANCH_MEET = 0.5        # m: the archive's axis this near that track is where the branch meets it
OSM_JOIN = 12.0          # m: OSM's tram ways along the branch and along the track share a node this near its end (Vysočanská:
                         # 8.9 m, the ways' join jagged; Ústřední dílny 11.7 m)
SHORT = 2.0              # m: nodes where tracks meet, joined by a shorter edge, are one node
ZONE = 2.7               # m: another track this near makes a junction (plain double track: 2.75-3.5 m apart)
TOUCH_LOOK = 15.0        # m along both tracks either way from where they touch
TOUCH_APART = 2.5        # m apart by then, all four ways: the two tracks only share this place (2 places in the network, Dvorce and Vozovna Střešovice, both confirmed by the maintainer, 2026-11-06)
STUB = 3.0               # m: a shorter dead-end edge from a node where tracks meet is dropped
SECTION_TURN = 60.0      # degrees: the most a section's branch may leave its legs' line at the node they end at
WALK_RADIUS = 50.0       # m: a track ending a step h beside its node gives up its points within sqrt(h * this) of the
                         # node: an S bend of about this radius takes it to the node (h 2 cm: 1 m, 10 cm: 2.2 m, 40 cm: 4.5 m)
WALK_MIN = 0.03          # m: a smaller step is DI's scatter, the fit's tolerance takes it
WALK_MAX = 6.0           # m: at most this far back
THROUGH_LOOK = 6.0       # m out along record ends for which of them continue each other at a node
TWICE = 0.5              # m: two short edges between the same nodes this near each other are one track drawn twice
SECTION_LEGS = 9.0       # m: a switch drawn as a section has legs this long or shorter (Dvorecký most 4.7 m,
                         # Palackého náměstí 6.8 m; the tongues DI draws: 8.4-9 m)
PHOTO_SHARE = 0.8        # of an edge's length a photo track covers for the edge to take it
PHOTO_MATCH = 0.1        # m: DI's line within this of every point of a photo track is as good as the photo (three times
                         # the photo's own 3.1 cm around its curve, Podolská vodárna): the photo fact matches (#670)
HEAD_APART = 0.5         # m between the tips of two switches head to head where DI draws them at one point
                         # (`_head_to_head`): "Tips can be closer than 3m apart, see dvorce", with a photo of Dvorce's
                         # two switch drives a few cobbles apart, and "What if we put the distance at 0.5m minimum?" (the
                         # maintainer, 2026-12-12, #1220). At 1.5 m the fit left 24 nodes over 1 degree (up to 7.4), the
                         # branches unable to leave both forks along the through track; at 0.5 m none of the 29 pairs.
                         # Where DI draws such pairs apart, the closest are 2.32, 3.04 and 3.26 m (of 219)
HEAD_TURN = 30.0         # degrees: a node's two ends on one side leave within this of each other, the two sides opposite
HEAD_FREE = 3 * HEAD_APART / 2  # m of the other track from the old node left to the fit: its line from the fork then
                                 # leaves within 1.5 times DI's angle at the node


def _unit(v):
    l = math.hypot(*v) or 1.0
    return (v[0] / l, v[1] / l)


class Network:
    """nodes: {id: {'xy', 'kind'}}; edges: {id: {'a', 'b', 'line', 'src', 'records'}}, `line` from a to b;
    at[node]: [(edge, end)] the edge ends at the node (end 0: the edge starts there)."""

    def __init__(self, source, tips=(), photo=None, archive=None, steps=()):
        self.source = source
        self.archive = archive
        self.nodes, self.edges = {}, {}
        self.at = defaultdict(list)
        self.report = defaultdict(int)
        # the state of each truth.json fact applied over DI (sources.fact_state, #670): {section: [entry with `at`]}
        self.facts = {'switchTips': [], 'photoTracks': [], 'steppedAnswers': []}
        self._reach = {}
        self._zones = {}
        self._build(source)
        if tips or photo is not None:
            self.move_tips(tips)
            self.take_photo(photo)
            self.index()
        self.unique_pairs()
        self._walk_back()
        self.index()
        self.state_steps(steps)

    # ------------------------------------------------------------------ construction
    def _node(self, xy, kind):
        n = len(self.nodes)
        self.nodes[n] = {'xy': (float(xy[0]), float(xy[1])), 'kind': kind}
        return n

    def _build(self, src):
        chains = [c['line'] for c in src.chains]
        recs = [c['records'] for c in src.chains]
        # 1. split points per chain: {chain: [(s, node)]}; ends first
        cuts = defaultdict(list)
        tips = [(c, 0) for c in range(len(chains))] + [(c, 1) for c in range(len(chains))]
        txy = [chains[c].coords[0] if e == 0 else chains[c].coords[-1] for c, e in tips]
        ttree = shapely.STRtree(shapely.points(txy))
        group = list(range(len(tips)))

        def root(i):
            while group[i] != i:
                group[i] = group[group[i]]
                i = group[i]
            return i
        for i, xy in enumerate(txy):
            for j in ttree.query(Point(xy).buffer(JOIN)):
                if math.dist(xy, txy[int(j)]) <= JOIN:
                    group[root(int(j))] = root(i)
        members = defaultdict(list)
        for i in range(len(tips)):
            members[root(i)].append(i)
        end_node = {}
        for g, ms in members.items():
            n = self._node(self._meet_point(ms, chains, tips, txy),
                           'end' if len(ms) == 1 else 'joint' if len(ms) == 2 else 'meet')
            for m in ms:
                end_node[m] = n
        for i, (c, e) in enumerate(tips):
            cuts[c].append((0.0 if e == 0 else chains[c].length, end_node[i], None))
        # 2. lone ends on another chain's middle, interlaced branches at their tips
        ctree = shapely.STRtree(chains)
        inter = [(it['tip'], it) for it in getattr(src, 'interlaced', [])]
        joined = set()
        tip_of = {t: i for i, t in enumerate(tips)}
        self.joined_at = []  # (what: overlap or meeting, where, the overlap's length or the meeting's distance from the track)

        def on_middle(xy, j):
            """How far along chain j a point lies, if within ATTACH of its middle (END_CLEAR from either end), else None."""
            if chains[j].distance(Point(xy)) > ATTACH:
                return None
            sj = chains[j].project(Point(xy))
            return sj if END_CLEAR < sj < chains[j].length - END_CLEAR else None

        def entered(c, xy):
            """When the record of chain c nearest the point xy was entered (DI's DatumVkladu), or ''."""
            r = min((r for r in recs[c] if isinstance(r, dict) and len(r.get('coords') or ()) > 1),
                    key=lambda r: LineString([q[:2] for q in r['coords']]).distance(Point(xy)), default=None)
            return ((r or {}).get('attrs') or {}).get('DatumVkladu') or ''

        def in_line(c, sc, j, sj):
            a, b = _unit(self._dir(chains[c], sc)), _unit(self._dir(chains[j], sj))
            return abs(a[0] * b[0] + a[1] * b[1]) >= math.cos(math.radians(TURN))

        def end_to(c, e, i, n):
            """Chain c's end e (tip i) goes to node n."""
            cuts[c][:] = [(s0, n if (s0 == (0.0 if e == 0 else chains[c].length) and nd == end_node[i]) else nd, f)
                          for s0, nd, f in cuts[c]]
        # 2a. two records overlapping in line, each end on the other's middle: one track, joined halfway along the overlap
        # (as a copy each was trimmed back to where the other begins, and neither branch was joined: the other's end lay
        # within END_CLEAR of it, so a gap the length of the overlap stood where DI drew the track twice)
        for i, (c, e) in enumerate(tips):
            if i in joined or len(members[root(i)]) != 1:
                continue
            xy = txy[i]
            for j in ctree.query(Point(xy).buffer(ATTACH)):
                j = int(j)
                sj = on_middle(xy, j) if j != c else None
                if sj is None:
                    continue
                for e2 in (0, 1):
                    i2 = tip_of[(j, e2)]
                    if i2 in joined or len(members[root(i2)]) != 1:
                        continue
                    sc = on_middle(txy[i2], c)
                    if sc is None or math.dist(xy, txy[i2]) > OVERLAP_JOIN[0] or not in_line(c, sc, j, sj):
                        continue
                    # (the two lie on each other along the overlap: a re-entry, not an interlaced pair)
                    a0, a1 = sorted((sc, 0.0 if e == 0 else chains[c].length))
                    k = max(2, int((a1 - a0) / 0.5))
                    gap = max(chains[j].distance(chains[c].interpolate(a0 + (a1 - a0) * q / k)) for q in range(k + 1))
                    if gap > (OVERLAP_JOIN[2] if entered(c, xy) != entered(j, txy[i2]) else OVERLAP_JOIN[1]):
                        continue
                    # (each end lies inside the other record: c's end ahead of j's end e2 along the track, both ways)
                    if (sc < chains[c].length / 2) != (e == 0) or (sj < chains[j].length / 2) != (e2 == 0):
                        continue
                    m = ((xy[0] + txy[i2][0]) / 2, (xy[1] + txy[i2][1]) / 2)
                    n = self._node(m, 'joint')
                    cuts[c].append((chains[c].project(Point(m)), None, f'trim{e}'))
                    cuts[j].append((chains[j].project(Point(m)), None, f'trim{e2}'))
                    end_to(c, e, i, n)
                    end_to(j, e2, i2, n)
                    joined |= {i, i2}
                    self.report['overlaps joined'] += 1
                    self.joined_at.append(('overlap', m, round(math.dist(xy, txy[i2]), 1)))
                    break
                if i in joined:
                    break
        # 2b. ends meeting on another chain's middle, one of them leaving in line with it: the meeting is a branch of that
        # track (only a lone end was joined so: the straight branch north of Vítězné náměstí starts where three records end)
        for g, ms in members.items():
            if len(ms) < 2 or any(i in joined for i in ms):
                continue
            xy = txy[ms[0]]
            own = {tips[i][0] for i in ms}
            for j in ctree.query(Point(xy).buffer(ATTACH)):
                j = int(j)
                if j in own:
                    continue
                sj = on_middle(xy, j)
                if sj is None or chains[j].distance(Point(xy)) > MEET_ON[0] or min(sj, chains[j].length - sj) < MEET_ON[1]:
                    continue
                if not any(in_line(tips[i][0], 0.5 if tips[i][1] == 0 else chains[tips[i][0]].length - 0.5, j, sj) for i in ms):
                    continue
                n = end_node[ms[0]]
                cuts[j].append((sj, n, None))
                joined |= set(ms)
                self.report['meetings joined as branches'] += 1
                self.joined_at.append(('meeting', xy, round(chains[j].distance(Point(xy)), 3)))
                break
        for i, (c, e) in enumerate(tips):
            if i in joined or len(members[root(i)]) != 1:
                continue
            xy = txy[i]
            best = None
            for j in ctree.query(Point(xy).buffer(ATTACH)):
                j = int(j)
                if j == c:
                    continue
                d = chains[j].distance(Point(xy))
                s = chains[j].project(Point(xy))
                if d <= ATTACH and END_CLEAR < s < chains[j].length - END_CLEAR and (best is None or d < best[0]):
                    best = (d, j, s)
            if best is None:
                continue
            _, j, s = best
            line = chains[c] if e == 0 else LineString(chains[c].coords[::-1])
            # (a branch leaves its track within TURN: an end meeting a track's middle steeper is a crossing track the
            # provider broke there, Ohrada; _crossing_gaps joins it to its continuation)
            q = line.interpolate(min(1.0, line.length))
            vb, vt = _unit((q.x - xy[0], q.y - xy[1])), _unit(self._dir(chains[j], s))
            if abs(vb[0] * vt[0] + vb[1] * vt[1]) < math.cos(math.radians(TURN)):
                self.report['steep ends not joined as branches'] += 1
                continue
            # an interlaced branch: joins at its tip on the through track (TONGUE back where DI starts it beside)
            tip = next((t for t, it in inter if chains[j].distance(Point(t)) <= JOIN and math.dist(t, xy) <= di_tracks.TONGUE + 2.0), None)
            if tip is not None:
                s = chains[j].project(Point(tip))
                kind = 'interlaced'
            else:
                # a copy running on the track first: the branch leaves where it parts (OVERLAP)
                d0, run = chains[j].distance(Point(xy)), 0.0
                while run + 0.5 <= line.length and chains[j].distance(line.interpolate(run + 0.5)) <= d0 + di_tracks.OVERLAP:
                    run += 0.5
                if run >= di_tracks.OVERLAP_MIN:
                    # (no copy where another track's end faces this end across a gap: the track goes on over the piece DI
                    # lacks, _crossing_gaps. Ohrada: a branch 20 cm beside the through track for 35 m, its curve starts 5 m on)
                    q = line.interpolate(1.0)
                    out = _unit((xy[0] - q.x, xy[1] - q.y))
                    if self._end_faced(xy, out, c, tips, txy):
                        self.report['copies kept: an end faces them across a gap'] += 1
                        continue
                    p = line.interpolate(run)
                    s = chains[j].project(p)
                    # (the copy part is dropped: the branch starts where it leaves)
                    cuts[c].append((run if e == 0 else chains[c].length - run, None, f'trim{e}'))
                    self.report['copies trimmed'] += 1
                kind = 'branch'
            if not END_CLEAR < s < chains[j].length - END_CLEAR:
                continue
            n = self._node(chains[j].interpolate(s).coords[0], kind)
            cuts[j].append((s, n, None))
            joined.add(i)
            self.report[f'{kind} joins'] += 1
            # the branch's end goes to the node
            cuts[c] = [(s0, n if (s0 == (0.0 if e == 0 else chains[c].length) and nd == end_node[i]) else nd, f)
                       for s0, nd, f in cuts[c]]
        # 3. crossings inside both chains
        touched = []
        for a in range(len(chains)):
            for b in ctree.query(chains[a]):
                b = int(b)
                if b <= a:
                    continue
                x = chains[a].intersection(chains[b])
                for g in getattr(x, 'geoms', [x]):
                    if g.is_empty or g.geom_type != 'Point':
                        continue
                    sa, sb = chains[a].project(g), chains[b].project(g)
                    if not (END_CLEAR < sa < chains[a].length - END_CLEAR and END_CLEAR < sb < chains[b].length - END_CLEAR):
                        continue
                    # (a touch at a fork the provider drew through is not a crossing: the angle tells)
                    da = _unit(self._dir(chains[a], sa)); db = _unit(self._dir(chains[b], sb))
                    ang = math.degrees(math.acos(min(1.0, abs(da[0] * db[0] + da[1] * db[1]))))
                    if ang < 2 * TURN / 3:
                        self.report['shallow touches'] += 1
                        # (two tracks that run together only here share their rails: two switches back to back, the
                        # loop at Dvorce; a fork drawn through has one side that stays together)
                        if self._touch_switch(chains[a], sa, chains[b], sb) and not any(
                                x == (a, b) and abs(s0 - sa) < TOUCH_LOOK for x, s0 in touched):
                            touched.append(((a, b), sa))
                            n = self._node((g.x, g.y), 'touch')
                            cuts[a].append((sa, n, None))
                            cuts[b].append((sb, n, None))
                            self.report['tracks touching: switches back to back'] += 1
                        continue
                    n = self._node((g.x, g.y), 'crossing')
                    cuts[a].append((sa, n, None))
                    cuts[b].append((sb, n, None))
                    self.report['crossings'] += 1
        # 4. edges between consecutive cuts
        for c, cs in cuts.items():
            cs = sorted(cs, key=lambda t: t[0])
            pts = [(s, n) for s, n, f in cs if f is None]
            # (a copy dropped: the end node moves to where the branch leaves; read per end, a copy starting 0.5 m from
            # the far end was taken for the near end's and the track ran 12 m out and back, line 17 at Kobylisy and
            # Ďáblice. Nothing left between the two: the whole chain is a copy of the track it lies on)
            t0 = next((s for s, _, f in cs if f == 'trim0'), None)
            t1 = next((s for s, _, f in cs if f == 'trim1'), None)
            if t0 is not None:
                pts = [(t0, pts[0][1])] + [p for p in pts[1:] if p[0] > t0]
            if t1 is not None:
                pts = [p for p in pts[:-1] if p[0] < t1] + [(t1, pts[-1][1])]
            if (t0 is not None or t1 is not None) and pts[-1][0] - pts[0][0] < SHORT:
                self.report['chains wholly copies'] += 1
                continue
            for (s0, a), (s1, b) in zip(pts, pts[1:]):
                if s1 - s0 < 1e-3 or a == b:
                    continue
                self.add_edge(a, b, substring(chains[c], s0, s1).coords, self.source.name, recs[c], c)
        for n, ends in self.at.items():
            k = self.nodes[n]['kind']
            if k == 'meet':
                self.nodes[n]['kind'] = 'fork' if len(ends) == 3 else 'meet'
        self.tips = {}   # interlaced tips: {node: the direction the branch leaves in} (_interlaced_tips)
        self._interlaced_tips(getattr(src, 'interlaced', []))
        self._gaps()
        self._stubs()
        self._crossing_gaps(self.archive)
        self._resurveyed()
        self._branch_gaps(self.archive)
        self._contract()
        self._folded_stubs()
        self._sections()
        self._sections_into_junctions()
        self._twice()
        self.index()
        self._gauntlets()
        self.index()
        self._head_to_head()
        self.index()

    def _head_to_head(self):
        """A node where four track ends meet, two leaving one way and two the other (within HEAD_TURN; not a crossing,
        not a gauntlet's), is two switches head to head: DI ends their records at one point, and a tram could pass
        from either track on one side onto either on the other there. "There shouldn't be node merging 4 tracks
        together, always one track branching to two tracks" (the maintainer, 2026-12-12, #1220): the node becomes two
        forks HEAD_APART apart on the through track (the two ends leaving most opposite), and the piece between them is
        that track's; each side's other track starts at its side's fork, its first HEAD_APART / 2 m gone."""
        cos = math.cos(math.radians(HEAD_TURN))
        dot = lambda u, v: u[0] * v[0] + u[1] * v[1]   # noqa: E731
        h = HEAD_APART / 2
        for n in list(self.at):
            ends = list(self.at[n])
            if (len(ends) != 4 or len({e for e, _ in ends}) != 4 or self.nodes[n]['kind'] in ('crossing', 'gone')
                    or n in self._paired):
                continue   # (a loop's edge back into its node: both its ends here)
            dirs = {x: self.out_dir(*x) for x in ends}
            x0 = ends[0]
            rest = sorted(ends[1:], key=lambda y: -dot(dirs[x0], dirs[y]))
            A, B = [x0, rest[0]], rest[1:]
            if dot(dirs[A[0]], dirs[A[1]]) < cos or dot(dirs[B[0]], dirs[B[1]]) < cos:
                continue
            if dot(_unit(np.add(dirs[A[0]], dirs[A[1]])), _unit(np.add(dirs[B[0]], dirs[B[1]]))) > -cos:
                continue
            if any(self.edges[e]['line'].length <= h + END_CLEAR for e, _ in ends):
                self.report['switches head to head on too short edges'] += 1
                continue
            a, b = min(((p, q) for p in A for q in B), key=lambda t: dot(dirs[t[0]], dirs[t[1]]))   # (the through track)

            def first(x):   # (the edge's first h m from the node, from the node outwards)
                line = self.edges[x[0]]['line']
                return list(substring(line, 0, h).coords) if x[1] == 0 else list(substring(line, line.length - h, line.length).coords)[::-1]
            fa, fb = first(a), first(b)
            ta, tb = self._node(fa[-1], 'fork'), self._node(fb[-1], 'fork')
            shared = fa[::-1] + fb[1:]
            src, recs, chain = self.edges[a[0]]['src'], self.edges[a[0]]['records'], self.edges[a[0]].get('chain')
            for side, T in ((A, ta), (B, tb)):
                for x in side:
                    ed = self.remove_edge(x[0])
                    line = ed['line']
                    # (the other track loses its first HEAD_FREE m: DI's line from the one node lies beside the
                    # through track at the fork, and from the fork straight to its next point a tram turned 10-30
                    # degrees; the fit leaves the fork along the through track and bends it in, as at any switch)
                    cut = h if x in (a, b) else min(HEAD_FREE, line.length - END_CLEAR)
                    if x[1] == 0:
                        c = list(substring(line, cut, line.length).coords)
                        c = c if x in (a, b) else [self.nodes[T]['xy']] + c
                        self.add_edge(T, ed['b'], c, ed['src'], ed['records'], ed.get('chain'))
                    else:
                        c = list(substring(line, 0, line.length - cut).coords)
                        c = c if x in (a, b) else c + [self.nodes[T]['xy']]
                        self.add_edge(ed['a'], T, c, ed['src'], ed['records'], ed.get('chain'))
            self.add_edge(ta, tb, shared, src, recs, chain)
            self.nodes[n]['kind'] = 'gone'
            self.report['switches head to head parted'] += 1

    @staticmethod
    def _meet_point(ms, chains, tips, txy):
        """Where record ends meeting at one place (within JOIN) have their node: on the straight track through them,
        which a branch must not pull aside: straight tracks have priority (maintainer, 2026-11-06; the mean of a fork's
        three ends lay up to 12 cm off it). Two straight pairs crossing: where they cross. Else the mean."""
        xs = [txy[m] for m in ms]
        mean = (sum(x for x, _ in xs) / len(xs), sum(y for _, y in xs) / len(xs))
        real = [m for m in ms if chains[tips[m][0]].length >= 1.0]
        if len(real) < 3:
            return mean
        dirs = {}
        for m in real:
            c, e = tips[m]
            l = chains[c]
            t = min(THROUGH_LOOK, l.length)
            q = l.interpolate(t if e == 0 else l.length - t)
            dirs[m] = _unit((q.x - txy[m][0], q.y - txy[m][1]))
        dot = lambda u, v: u[0] * v[0] + u[1] * v[1]
        pairs = sorted((dot(dirs[a], dirs[b]), a, b) for i, a in enumerate(real) for b in real[:i])
        straight = [p for p in pairs if p[0] <= math.cos(math.radians(180 - TURN))]
        if not straight:
            return mean
        mid = lambda a, b: ((txy[a][0] + txy[b][0]) / 2, (txy[a][1] + txy[b][1]) / 2)
        _, a, b = straight[0]
        pa = mid(a, b)
        rest = [p for p in straight if not {p[1], p[2]} & {a, b}]
        if not rest:
            return pa
        _, c, d = rest[0]
        pc, u, v = mid(c, d), dirs[a], dirs[c]
        cross = u[0] * v[1] - u[1] * v[0]
        if abs(cross) < math.sin(math.radians(PARALLEL)):
            return mean        # (parallel: a gauntlet's tracks meeting)
        t = ((pc[0] - pa[0]) * v[1] - (pc[1] - pa[1]) * v[0]) / cross
        x = (pa[0] + t * u[0], pa[1] + t * u[1])
        return x if math.dist(x, mean) <= JOIN else mean

    def _stubs(self):
        """A dead-end edge under STUB from a node where tracks meet is a scrap of a record, not a track (Kobylisy:
        0.6 m beside the track read as a switch's leg)."""
        while True:
            hit = next((e for e, ed in self.edges.items() if ed['line'].length < STUB and
                        sorted((len(self.at[ed['a']]), len(self.at[ed['b']]))) [0] == 1 and
                        max(len(self.at[ed['a']]), len(self.at[ed['b']])) >= 3), None)
            if hit is None:
                return
            ed = self.remove_edge(hit)
            for n in (ed['a'], ed['b']):
                if not self.at[n]:
                    self.nodes[n]['kind'] = 'gone'
            self.report['stubs dropped'] += 1

    def _folded_stubs(self):
        """Two ends at a node, both leaving the same way, one of them under STUB and on to a node where tracks meet: the
        short one is the through track running on past the fork, the other a branch that ended there. The fork is at the
        far node; left apart nobody passes the branch's node and the track it joins is lost to it (50.1324 N 14.4526 E,
        line 17: 2.5 m, found by tools/bench/track_topology.py)."""
        cos = math.cos(math.radians(TURN))
        for n in list(self.at):
            ends = self.at[n]
            if len(ends) != 2:
                continue
            u, v = self.out_dir(*ends[0]), self.out_dir(*ends[1])
            if u[0] * v[0] + u[1] * v[1] < cos:
                continue
            (s, send), (o, oend) = sorted(ends, key=lambda x: self.edges[x[0]]['line'].length)
            short = self.edges[s]['line'].length
            far = self.edges[s]['b'] if send == 0 else self.edges[s]['a']
            if s == o or short >= STUB or far == n or len(self.at[far]) < 3:
                continue
            ed = self.edges[o]
            if ed['line'].length <= short:
                continue
            c = list(ed['line'].coords)
            c = c if oend == 0 else c[::-1]
            l = LineString(c)
            kept = [q for q in c if l.project(Point(q)) > short]
            c = [self.nodes[far]['xy']] + kept
            ed['line'] = LineString(c if oend == 0 else c[::-1])
            ed['a' if oend == 0 else 'b'] = far
            self.remove_edge(s)
            self.at[n].remove((o, oend))
            self.at[far].append((o, oend))
            self.nodes[n]['kind'] = 'gone'
            self.report['folded stubs'] += 1

    def _contract(self):
        """Nodes where tracks meet, joined by an edge under SHORT, are one node: a junction DI draws in pieces
        (Nádraží Braník, line 17: a shallow crossing as two four-way nodes 0.7 m apart, its middle drawn twice as 1 m
        records; read apart, a train could turn from the route into the crossing track)."""
        while True:
            # (never a crossing point of two DI chains: it lies exactly on both; three chains crossing within 2 m at
            # Strossmayerovo náměstí, merged at their midpoint, bent all three 0.3 m towards it)
            hit = next((e for e, ed in self.edges.items() if ed['line'].length < SHORT and ed['a'] != ed['b']
                        and len(self.at[ed['a']]) >= 3 and len(self.at[ed['b']]) >= 3
                        and 'crossing' not in (self.nodes[ed['a']]['kind'], self.nodes[ed['b']]['kind'])), None)
            if hit is None:
                return
            a, b = self.edges[hit]['a'], self.edges[hit]['b']
            for e in [e for e, ed in self.edges.items() if {ed['a'], ed['b']} == {a, b} and ed['line'].length < SHORT]:
                self.remove_edge(e)
            xa, xb = self.nodes[a]['xy'], self.nodes[b]['xy']
            mid = ((xa[0] + xb[0]) / 2, (xa[1] + xb[1]) / 2)
            self.nodes[a]['xy'] = mid
            for e, end in list(self.at[b]):
                ed = self.edges[e]
                ed['a' if end == 0 else 'b'] = a
                self.at[a].append((e, end))
            self.at[b] = []
            self.nodes[b]['kind'] = 'gone'
            for e, end in self.at[a]:
                ed = self.edges[e]
                c = list(ed['line'].coords)
                c[0 if end == 0 else -1] = mid
                ed['line'] = LineString(c)
            if self.nodes[a]['kind'] in ('end', 'joint'):
                self.nodes[a]['kind'] = 'meet'
            self.report['short edges contracted'] += 1

    def _sections(self):
        """A switch drawn as a section (Podolská vodárna, Dvorecký most): from its tip X two legs as records of
        SECTION_LEGS m or less end together at Y, where the two tracks go on. The switch is at the tip: the two
        legs go, the tracks leaving Y start at X (each with one leg's points before its own)."""
        for X in list(self.at):
            ends = self.at[X]
            if len(ends) != 3:
                continue
            far = defaultdict(list)
            for e, end in ends:
                ed = self.edges[e]
                if ed['line'].length <= SECTION_LEGS:
                    far[ed['b'] if end == 0 else ed['a']].append((e, end))
            Y, legs = next(((y, ls) for y, ls in far.items() if len(ls) == 2 and y != X), (None, None))
            if Y is None or len(self.at[Y]) != 4:
                continue
            leg_ids = {e for e, _ in legs}
            onward = [x for x in self.at[Y] if x[0] not in leg_ids]
            if len(onward) != 2:
                continue
            # (each track with the leg on its own side, and without Y's point: Y is the middle of the two legs' ends,
            # about 0.2 m apart; on it, each track stepped 10 cm towards the other)
            xx, xy = self.nodes[X]['xy']
            yx, yy = self.nodes[Y]['xy']
            u = _unit((yx - xx, yy - xy))
            side = lambda q, u=u, xx=xx, xy=xy: u[0] * (q[1] - xy) - u[1] * (q[0] - xx)
            pieces = []
            for e, end in legs:
                ed = self.remove_edge(e)
                c = list(ed['line'].coords)
                pieces.append(c if end == 0 else c[::-1])   # from X to Y
            pieces.sort(key=lambda c, side=side: side(c[max(0, len(c) - 2)]))
            onward.sort(key=lambda x, side=side: side(self._ahead(x, 3.0).coords[0]))
            for (e, end), piece in zip(onward, pieces):
                ed = self.remove_edge(e)
                c = list(ed['line'].coords)
                if end == 0:
                    self.add_edge(X, ed['b'], piece[:-1] + c[1:], ed['src'], ed['records'], ed.get('chain'))
                else:
                    self.add_edge(ed['a'], X, c[:-1] + piece[::-1][1:], ed['src'], ed['records'], ed.get('chain'))
            self.nodes[X]['kind'] = 'fork'
            self.nodes[Y]['kind'] = 'gone'
            self.report['sections to their tips'] += 1

    def _sections_into_junctions(self):
        """A switch drawn as a section whose two legs end at a node where other tracks meet too (Strossmayerovo náměstí:
        from the fork both legs run side by side 8 m into a crossing, where the diverging curve leaves 35° off; both DI
        forks there are right: maintainer, 2026-11-05): the straight leg stays; the other leg goes and the diverging
        track starts at the fork, DI's points from where it leaves on (the fit joins it to the fork tangent). Tracks crossing
        through the node (two ends of one chain) are not the branch."""
        cos_t = math.cos(math.radians(TURN))
        cos_max = math.cos(math.radians(SECTION_TURN))
        for X in list(self.at):
            ends = self.at[X]
            if len(ends) != 3:
                continue
            far = defaultdict(list)
            for e, end in ends:
                ed = self.edges[e]
                if ed['line'].length <= SECTION_LEGS:
                    far[ed['b'] if end == 0 else ed['a']].append((e, end))
            Y, legs = next(((y, ls) for y, ls in far.items() if len(ls) == 2 and y != X), (None, None))
            if Y is None or len(self.at[Y]) <= 4:
                continue
            leg_ids = {e for e, _ in legs}
            at_y = [x for x in self.at[Y] if x[0] not in leg_ids]
            chain_n = defaultdict(int)
            for e, _ in at_y:
                chain_n[self.edges[e].get('chain')] += 1
            free = [x for x in at_y if chain_n[self.edges[x[0]].get('chain')] < 2]
            # the legs arrive at Y in direction u (into Y): the straight continuation leaves along u, the branch off it
            l0 = legs[0]
            arrive = self.out_dir(l0[0], 1 - l0[1])
            u = (-arrive[0], -arrive[1])
            dev = lambda x, u=u: u[0] * self.out_dir(*x)[0] + u[1] * self.out_dir(*x)[1]
            straight = [x for x in free if dev(x) >= cos_t]
            branch = [x for x in free if cos_max <= dev(x) < cos_t]
            if len(straight) != 1 or len(branch) != 1:
                continue
            # (the leg off the straight track's line goes: both run within centimetres, the kept one must continue the
            # straight track without an angle; Strossmayerovo náměstí kept the branch's and bent it 0.21 m)
            yx, yy = self.nodes[Y]['xy']
            off = lambda leg, u=u, yx=yx, yy=yy: max(abs(u[0] * (q[1] - yy) - u[1] * (q[0] - yx))
                                                    for q in self.edges[leg[0]]['line'].coords)
            gone = max(legs, key=off)
            self.remove_edge(gone[0])
            b, bend = branch[0]
            ed = self.remove_edge(b)
            c = list(ed['line'].coords)
            xy = self.nodes[X]['xy']
            if bend == 0:
                self.add_edge(X, ed['b'], [xy] + c[1:], ed['src'], ed['records'], ed.get('chain'))
            else:
                self.add_edge(ed['a'], X, c[:-1] + [xy], ed['src'], ed['records'], ed.get('chain'))
            self.report['sections into junctions'] += 1

    def _walk_back(self):
        """A track ending beside its node (DI's record end a step h off: a branch ending on a track, a provider's joint,
        a fork whose ends lie apart) gives up its points within sqrt(h * WALK_RADIUS) of the node: the curve fit takes it
        to the node in a smooth bend instead of following DI's ragged end. A straight track with no step keeps all its
        points (`_meet_point` put the node on it). So the join to another DI track, or to the source taking over from DI,
        is smooth and without kinks (maintainer, 2026-11-06)."""
        for n, v in self.nodes.items():
            ends = self.at.get(n, [])
            if v['kind'] in ('crossing', 'mid') or len(ends) < 2:
                continue
            xy = v['xy']
            for e, end in ends:
                ed = self.edges[e]
                if ed['src'] == 'ortho':
                    continue
                c = list(ed['line'].coords)
                if end == 1:
                    c = c[::-1]
                if len(c) < 4:
                    continue
                # the step: the node's distance from the line through the edge's own first points
                p0 = c[1]
                q = next((q for q in c[2:-1] if math.dist(q, p0) >= 2.5), None)
                if q is None:
                    continue
                h = abs((q[0] - p0[0]) * (xy[1] - p0[1]) - (q[1] - p0[1]) * (xy[0] - p0[0])) / math.dist(p0, q)
                if h < WALK_MIN:
                    continue
                w = min(WALK_MAX, math.sqrt(h * WALK_RADIUS))
                keep = [c[0]] + [q for q in c[1:-1] if math.dist(q, xy) >= w] + [c[-1]]
                if len(keep) < len(c):
                    ed['line'] = LineString(keep if end == 0 else keep[::-1])
                    ed.setdefault('walk', set()).add(end)
                    self.report['joins walked back'] += 1

    def _gauntlets(self):
        """Parallel tracks meeting at one node (a gauntlet, Malostranské náměstí: two tracks 9 cm apart, their records
        ending together) never touch: each pair of ends gets a node of its own, on its own track. At one node each was
        pinched 5 cm towards the other, a break of 5.6° in 2 m."""
        for n, pairs in self._paired.items():
            for i, (a, b) in enumerate(pairs):
                own = []
                for e, end in (a, b):
                    c = list(self.edges[e]['line'].coords)
                    own.append(c[1] if end == 0 else c[-2])
                xy = ((own[0][0] + own[1][0]) / 2, (own[0][1] + own[1][1]) / 2)
                m = n if i == 0 else self._node(xy, 'joint')
                self.nodes[m]['xy'], self.nodes[m]['kind'] = xy, 'joint'
                for e, end in (a, b):
                    ed = self.edges[e]
                    c = list(ed['line'].coords)
                    c[0 if end == 0 else -1] = xy
                    ed['line'] = LineString(c)
                    if m != n:
                        self.at[n].remove((e, end))
                        self.at[m].append((e, end))
                        ed['a' if end == 0 else 'b'] = m
            self.report['gauntlets kept apart'] += 1

    def _twice(self):
        """Two short edges (SECTION_LEGS or less) between the same two nodes, within TWICE of each other, are one track
        drawn twice: one goes (Strossmayerovo náměstí: two 8 m records from a fork into the crossing;
        the DI forks there are right, the bend came from the double: maintainer, 2026-11-05). A gauntlet's tracks are
        longer."""
        by = defaultdict(list)
        for e, ed in self.edges.items():
            if ed['a'] != ed['b'] and ed['line'].length <= SECTION_LEGS:
                by[frozenset((ed['a'], ed['b']))].append(e)
        for es in by.values():
            keep = es[0]
            for e in es[1:]:
                if e in self.edges and self.edges[e]['line'].hausdorff_distance(self.edges[keep]['line']) <= TWICE:
                    self.remove_edge(e)
                    self.report['tracks drawn twice'] += 1

    def split_at(self, e, s, n):
        """Edge e split s m along it at the existing node n (moved nowhere: the pieces end at n's place)."""
        ed = self.remove_edge(e)
        line = ed['line']
        self.add_edge(ed['a'], n, substring(line, 0, s).coords, ed['src'], ed['records'], ed.get('chain'))
        self.add_edge(n, ed['b'], substring(line, s, line.length).coords, ed['src'], ed['records'], ed.get('chain'))

    @staticmethod
    def _touch_switch(la, sa, lb, sb):
        """Two chains meeting at sa, sb that lie TOUCH_APART or more apart TOUCH_LOOK m on, all four ways."""
        if min(sa, la.length - sa, sb, lb.length - sb) < TOUCH_LOOK:
            return False
        return all(lb.distance(la.interpolate(sa + d)) >= TOUCH_APART and la.distance(lb.interpolate(sb + d)) >= TOUCH_APART
                   for d in (-TOUCH_LOOK, TOUCH_LOOK))

    def _end_faced(self, xy, out, c, tips, txy):
        """Another chain's end lies ahead of the end at xy (`out`: its direction out of its chain c), across a gap of up
        to CROSS_GAP, in line and facing it."""
        cos = math.cos(math.radians(CROSS_TURN))
        chains = [ch['line'] for ch in self.source.chains]
        for (c2, e2), p in zip(tips, txy):
            g = math.dist(xy, p)
            if c2 == c or not JOIN < g <= CROSS_GAP:
                continue
            w = _unit((p[0] - xy[0], p[1] - xy[1]))
            l2 = chains[c2] if e2 == 0 else LineString(chains[c2].coords[::-1])
            q = l2.interpolate(1.0)
            o2 = _unit((p[0] - q.x, p[1] - q.y))
            if out[0] * w[0] + out[1] * w[1] >= cos and out[0] * o2[0] + out[1] * o2[1] <= -cos:
                return True
        return False

    def _crossing_gaps(self, archive):
        """Two track ends facing each other across a gap of up to CROSS_GAP are one track the provider broke where
        it crosses another (Ohrada: the track from the east ends on the through track, its continuation starts 5 m on;
        data missing there, filled with a curve fit: maintainer, 2026-11-05). They are joined
        along the archive's axis where it runs within ARCHIVE_NEAR of both ends, else straight (the curve fit smooths
        it as fill); where the joint crosses another track the two meet in a crossing, each going on as itself."""
        # (an end left without a continuation at a node where tracks meet: none of the node's other ends lies within
        # TURN of opposite it, Ohrada; it leaves the node for its own, to be joined across the gap)
        cos_t = math.cos(math.radians(180 - TURN))
        lone = [n for n, v in self.nodes.items() if len(self.at[n]) == 1]
        ltree = shapely.STRtree(shapely.points([self.nodes[n]['xy'] for n in lone])) if lone else None
        dot = lambda u, v: u[0] * v[0] + u[1] * v[1]

        def faced(n0, d):
            """A lone track end across a gap from node n0, in line with direction d (into this track) and facing it."""
            p = self.nodes[n0]['xy']
            for j in (ltree.query(Point(p).buffer(CROSS_GAP)) if ltree is not None else ()):
                m = lone[int(j)]
                q = self.nodes[m]['xy']
                g = math.dist(p, q)
                if g <= CROSS_GAP:
                    w = _unit((q[0] - p[0], q[1] - p[1]))
                    if dot(d, self.out_dir(*self.at[m][0])) <= math.cos(math.radians(180 - CROSS_TURN)) and                             -dot(d, w) >= math.cos(math.radians(CROSS_TURN)):
                        return True
            return False
        for n0 in [n for n in list(self.at) if len(self.at[n]) >= 3]:
            for x in list(self.at[n0]):
                d = self.out_dir(*x)
                devs = {y: dot(d, self.out_dir(*y)) for y in self.at[n0] if y != x}
                if any(v <= cos_t for v in devs.values()):
                    # (it continues an end here: still a dead end where a lone end faces it across a gap and the end it
                    # continues continues another more straightly: Ohrada, 16° against a 9° through pair)
                    y = min(devs, key=devs.get)
                    others = [dot(self.out_dir(*y), self.out_dir(*z)) for z in self.at[n0] if z not in (x, y)]
                    if not (faced(n0, d) and others and min(others) < devs[y]):
                        continue
                e, end = x
                # (at its own last point: the junction's node stands on the tracks going through)
                c = list(self.edges[e]['line'].coords)
                if len(c) > 2:
                    c = c[1:] if end == 0 else c[:-1]
                    self.edges[e]['line'] = LineString(c)
                n1 = self._node(c[0] if end == 0 else c[-1], 'end')
                self.at[n0].remove(x)
                self.at[n1].append(x)
                self.edges[e]['a' if end == 0 else 'b'] = n1
                self.report['dead ends detached from a junction'] += 1
        ends = [n for n, v in self.nodes.items() if len(self.at[n]) == 1]
        if not ends:
            return
        tree = shapely.STRtree(shapely.points([self.nodes[n]['xy'] for n in ends]))
        arch = [c['line'] for c in archive.chains] if archive is not None else []
        atree = shapely.STRtree(arch) if arch else None
        cos_face = math.cos(math.radians(180 - CROSS_TURN))
        done = set()
        for n in ends:
            if n in done or len(self.at[n]) != 1:
                continue
            p = self.nodes[n]['xy']
            u = self.out_dir(*self.at[n][0])      # into the track: the gap lies the other way
            best = None
            for j in tree.query(Point(p).buffer(CROSS_GAP)):
                m = ends[int(j)]
                if m == n or m in done or len(self.at[m]) != 1:
                    continue
                q = self.nodes[m]['xy']
                v = self.out_dir(*self.at[m][0])
                g = math.dist(p, q)
                w = _unit((q[0] - p[0], q[1] - p[1]))
                if g <= CROSS_GAP and u[0] * v[0] + u[1] * v[1] <= cos_face \
                        and -(u[0] * w[0] + u[1] * w[1]) >= math.cos(math.radians(CROSS_TURN)) and (best is None or g < best[0]):
                    best = (g, m)
            if best is None:
                continue
            m = best[1]
            q = self.nodes[m]['xy']
            coords, src = [p, q], 'gap'
            if atree is not None:
                for k in atree.query(LineString([p, q]).buffer(ARCHIVE_NEAR)):
                    a = arch[int(k)]
                    if a.distance(Point(p)) <= ARCHIVE_NEAR and a.distance(Point(q)) <= ARCHIVE_NEAR:
                        s0, s1 = a.project(Point(p)), a.project(Point(q))
                        piece = substring(a, min(s0, s1), max(s0, s1))
                        c = list(piece.coords) if s0 <= s1 else list(piece.coords)[::-1]
                        coords, src = [p] + c[1:-1] + [q], 'dtmp'
                        break
            chain = f'gap-{n}-{m}'
            e = self.add_edge(n, m, coords, src, [], chain)
            done.update((n, m))
            self.nodes[n]['kind'] = self.nodes[m]['kind'] = 'gap'
            self.report['crossing gaps filled'] += 1
            # where the joint crosses another track: a crossing node on both
            for f in [f for f, fd in self.edges.items() if f != e and fd['line'].crosses(self.edges[e]['line'])]:
                x = self.edges[f]['line'].intersection(self.edges[e]['line'])
                if x.geom_type != 'Point':
                    continue
                le, lf = self.edges[e]['line'], self.edges[f]['line']
                se, sf = le.project(x), lf.project(x)
                if not (END_CLEAR < sf < lf.length - END_CLEAR and END_CLEAR < se < le.length - END_CLEAR):
                    continue
                c = self._node((x.x, x.y), 'crossing')
                self.split_at(f, sf, c)
                self.split_at(e, se, c)
                e = next(g for g, gd in self.edges.items() if gd.get('chain') == chain and c in (gd['a'], gd['b']) and m in (gd['a'], gd['b']))
                self.report['crossings on filled gaps'] += 1

    @staticmethod
    def _entered(ed):
        """The dates an edge's DI records were entered: (earliest, latest), '' where it has none."""
        ds = [r['attrs'].get('DatumVkladu') or '' for r in ed.get('records') or [] if isinstance(r, dict) and r.get('attrs')]
        return (min(ds), max(ds)) if ds else ('', '')

    def _resurveyed(self):
        """A track surveyed again beside its old record: an edge entered later than the tracks near it, with a dead end
        within RESURVEY[0] of an older track's middle, running beside the older tracks within RESURVEY[0] for
        RESURVEY[1] m or more and meeting them again at its other end. The old track's stretch beside it goes, and the new
        track's dead end is joined to the old one where it comes off (Nádraží Holešovice: DI's track of 2026-08-31 runs
        0.24 m beside that of 2026-01-20 for 37 m and met it at its far end as a switch; the maintainer, #934,
        2026-12-04: weld it together over the gap, both for driving and for display)."""
        R, along = RESURVEY
        for n in [n for n in list(self.at) if len(self.at[n]) == 1]:
            if len(self.at.get(n, ())) != 1:
                continue
            e, end = self.at[n][0]
            ed = self.edges[e]
            new0, _ = self._entered(ed)
            if not new0:
                continue
            p, ln = Point(self.nodes[n]['xy']), ed['line']
            old = [f for f, fd in self.edges.items() if f != e and fd['line'].distance(ln) <= R and fd.get('records')
                   and self._entered(fd)[1] and self._entered(fd)[1] < new0]
            f = next((f for f in old if END_CLEAR < self.edges[f]['line'].project(p) < self.edges[f]['line'].length - END_CLEAR
                      and self.edges[f]['line'].distance(p) <= R), None)
            if f is None:
                continue
            olds = shapely.MultiLineString([self.edges[g]['line'] for g in old])
            L = ln.length
            ss = np.arange(0.0, L + 1e-9, 1.0)
            pts = shapely.line_interpolate_point(ln, ss if end == 0 else L - ss)
            d = shapely.distance(pts, olds)
            far = (d > R).nonzero()[0]
            run = int(far[0]) if len(far) else len(d)
            other = Point(ln.coords[-1] if end == 0 else ln.coords[0])
            if run < along or (len(far) and run < len(d) - 1) or olds.distance(other) > R:
                continue   # (not beside them all along, or not meeting them again at its other end)
            fl = self.edges[f]['line']
            k = self.split(f, fl.project(p), 'resurvey')
            # (the old pieces beside the new track: nine tenths of their length within R of it)
            for g in [g for g, gd in list(self.edges.items()) if g != e and gd.get('records') and self._entered(gd)[1] < new0
                      and gd['line'].distance(ln) <= R]:
                gl = self.edges[g]['line']
                m = max(2, int(gl.length / 0.5) + 1)
                dg = shapely.distance(shapely.line_interpolate_point(gl, np.linspace(0, gl.length, m)), ln)
                if (dg <= R).mean() >= 0.9:
                    self.remove_edge(g)
                    self.report['old track beside a track surveyed again dropped'] += 1
            # (the new track's dead end onto the old track where it comes off, and both its joints eased)
            c = list(ed['line'].coords)
            if end == 0:
                c[0] = self.nodes[k]['xy']
            else:
                c[-1] = self.nodes[k]['xy']
            c = self._eased(c, olds)
            self.remove_edge(e)
            self.add_edge(k if end == 0 else ed['a'], ed['b'] if end == 0 else k, c, ed['src'], ed['records'], ed.get('chain'))
            self.nodes[k]['kind'] = 'resurvey'
            self.report['tracks surveyed again welded'] += 1

    @staticmethod
    def _eased(coords, olds, ease=WELD_EASE, step=1.0):
        """A track surveyed again, its ends on the old track (`olds`: the old tracks' lines), eased onto the old track's
        line near both ends: within `ease` m of an end a point lies at the nearest point of the old line, moved toward
        its own place by the share w = t^3 (10 - 15 t + 6 t^2), t its distance from the end over `ease`. w and its first
        two derivatives are 0 at the end, so at each joint the track runs on in the old track's direction and with its
        radius, and leaves it for its own survey in an S of the least curvature over that length (#934: the maintainer,
        2026-12-04, a weld in a smooth curve, matching the radius before or after it). Between the two stretches the
        survey's own points stay."""
        line = LineString(coords)
        L = line.length
        if L <= 0 or olds.is_empty:
            return coords
        k = int(math.ceil(min(ease, L / 2) / step))
        head = np.linspace(0.0, min(ease, L / 2), k + 1)
        tail = L - head[::-1]
        mid = [s for s in (line.project(Point(q)) for q in coords) if head[-1] < s < tail[0]]
        ss = np.concatenate([head, mid, tail]) if tail[0] > head[-1] else np.concatenate([head, tail[1:]])
        q = shapely.get_coordinates(shapely.line_interpolate_point(line, ss))
        o = shapely.get_coordinates(shapely.get_point(shapely.shortest_line(shapely.points(q), olds), 1))
        t = np.clip(np.minimum(ss, L - ss) / ease, 0.0, 1.0)
        w = t ** 3 * (10 - 15 * t + 6 * t ** 2)
        out = o + w[:, None] * (q - o)
        return [tuple(v) for v in out]

    def _branch_gaps(self, archive):
        """A branch DI ends short of the track it leaves: a dead end within BRANCH_GAP of another track's middle, the
        archive's axis running on from it to within BRANCH_MEET of that track, and OSM's tram ways along the branch and
        along the track sharing a node within OSM_JOIN of the end. Joined along the archive's axis, the track split where
        the axis meets it (Vysočanská: DI's branch stops 2.9 m short of the curve, the archive carries it on 6.7 m to
        it and OSM's ways join 8.9 m on; the maintainer, #934, 2026-12-04: it needs to be bridged). Without OSM, or
        where OSM has the ways as no tram track in use (Smíchov's disused links, which the archive also joins), no
        join."""
        if archive is None:
            return
        try:
            import osm_local
            if not osm_local.available():
                return
        except ImportError:
            return
        from geo import Frame
        frame = Frame()
        arch = [c['line'] for c in archive.chains]
        atree = shapely.STRtree(arch) if arch else None
        if atree is None:
            return
        for n in [n for n in list(self.at) if len(self.at[n]) == 1]:
            if len(self.at.get(n, ())) != 1:
                continue
            e, end = self.at[n][0]
            p = Point(self.nodes[n]['xy'])
            u = self.out_dir(e, end)                 # into the branch: the gap lies the other way
            near = [f for f, fd in self.edges.items() if f != e and fd['line'].distance(p) <= BRANCH_GAP
                    and END_CLEAR < fd['line'].project(p) < fd['line'].length - END_CLEAR and fd['line'].distance(p) > 0.05]
            if not near:
                continue
            best = None
            for j in atree.query(p.buffer(ARCHIVE_NEAR)):
                a = arch[int(j)]
                if a.distance(p) > ARCHIVE_NEAR:
                    continue
                s0 = a.project(p)
                q0 = a.interpolate(min(a.length, s0 + 1.0))
                sgn = 1.0 if (q0.x - p.x) * -u[0] + (q0.y - p.y) * -u[1] >= 0 else -1.0
                for s in np.arange(0.25, 3 * BRANCH_GAP, 0.25):
                    t = s0 + sgn * s
                    if not 0.0 <= t <= a.length:
                        break
                    q = a.interpolate(t)
                    hit = [f for f in near if self.edges[f]['line'].distance(q) <= BRANCH_MEET]
                    if hit:
                        f = min(hit, key=lambda f: self.edges[f]['line'].distance(q))
                        if best is None or s < best[0]:
                            best = (s, a, s0, t, f)
                        break
            if best is None:
                continue
            _, a, s0, t, f = best
            if not self._osm_joined(frame, osm_local, self.edges[e]['line'], self.edges[f]['line'], p, a.interpolate(t)):
                self.report['branch gaps the archive closes and OSM does not join'] += 1
                continue
            # (the branch meets the track on along it from where the archive comes within BRANCH_MEET, so that it joins
            # within TURN / 2 and a tram passes there: Vysočanská's archive came in 20° off the curve, no pass)
            fl, q = self.edges[f]['line'], a.interpolate(t)
            sq, h = fl.project(q), fl.distance(q)
            q1 = a.interpolate(t - (1.0 if s0 <= t else -1.0))
            hd = _unit((q.x - q1.x, q.y - q1.y))
            t0, t1 = fl.interpolate(max(0.0, sq - 0.5)), fl.interpolate(min(fl.length, sq + 0.5))
            tq = _unit((t1.x - t0.x, t1.y - t0.y))
            way = 1.0 if tq[0] * hd[0] + tq[1] * hd[1] >= 0 else -1.0
            sm = min(fl.length - END_CLEAR, max(END_CLEAR, sq + way * h / math.tan(math.radians(TURN / 2))))
            k = self.split(f, sm, 'gap')
            piece = substring(a, min(s0, t), max(s0, t))
            c = list(piece.coords) if s0 <= t else list(piece.coords)[::-1]
            self.add_edge(n, k, [p.coords[0]] + c[1:-1] + [q.coords[0], self.nodes[k]['xy']], 'dtmp', [], f'branch-{n}-{k}')
            self.nodes[n]['kind'] = 'gap'
            self.report['branches joined across a gap along the archive'] += 1

    @staticmethod
    def _osm_joined(frame, osm_local, branch, track, p, q):
        """Whether OSM's tram ways along the branch (within 1 m of it 3 m in from its end p) and along the track (within
        1 m of it where the branch meets it at q) share a node within OSM_JOIN of p."""
        la, lo = frame.ll(p.x, p.y)
        dlat, dlon = OSM_JOIN * 3 / 111_000, OSM_JOIN * 3 / 71_000
        ways = osm_local.ways(lambda t: t.get('railway') == 'tram',
                              (float(la) - dlat, float(lo) - dlon, float(la) + dlat, float(lo) + dlon))
        sb = branch.project(p)
        pb = branch.interpolate(min(branch.length, sb + 3.0) if sb < branch.length / 2 else max(0.0, sb - 3.0))
        pt = track.interpolate(track.project(q))
        along_b, along_t = [], []
        for w in ways:
            gm = w['geometry']
            x, y = frame.xy([g['lat'] for g in gm], [g['lon'] for g in gm])
            xy = list(zip(np.ravel(x).tolist(), np.ravel(y).tolist()))
            if len(xy) < 2:
                continue
            wl = LineString(xy)
            nodes = dict(zip(w.get('nodes', []), xy))
            if wl.distance(pb) <= 1.0:
                along_b.append(nodes)
            if wl.distance(pt) <= 1.0:
                along_t.append(nodes)
        for nb in along_b:
            for nt in along_t:
                if any(math.dist(nb[k], p.coords[0]) <= OSM_JOIN for k in set(nb) & set(nt)):
                    return True
        return False

    def _gaps(self):
        """Two track ends facing each other within GAP join with a straight edge: a record the provider ended short
        (Kobyliské náměstí, line 17: 1.3 m between two ends of one track)."""
        ends = [n for n, v in self.nodes.items() if len(self.at[n]) == 1]
        if not ends:
            return
        tree = shapely.STRtree(shapely.points([self.nodes[n]['xy'] for n in ends]))
        cos = math.cos(math.radians(180 - TURN))
        done = set()
        for n in ends:
            if n in done:
                continue
            p = self.nodes[n]['xy']
            u = self.out_dir(*self.at[n][0])
            best = None
            for j in tree.query(Point(p).buffer(GAP)):
                m = ends[int(j)]
                if m == n or m in done:
                    continue
                q = self.nodes[m]['xy']
                v = self.out_dir(*self.at[m][0])
                g = math.dist(p, q)
                w = _unit((q[0] - p[0], q[1] - p[1]))
                # (facing each other, the gap along their direction: n's track leaves away from m)
                if g <= GAP and u[0] * v[0] + u[1] * v[1] <= cos and -(u[0] * w[0] + u[1] * w[1]) >= math.cos(math.radians(TURN)) \
                        and (best is None or g < best[0]):
                    best = (g, m)
            if best:
                g, m = best
                e = self.at[n][0][0]
                self.add_edge(n, m, [self.nodes[n]['xy'], self.nodes[m]['xy']], self.edges[e]['src'], [])
                self.nodes[n]['kind'] = self.nodes[m]['kind'] = 'gap'
                done.update((n, m))
                self.report['gaps joined'] += 1

    def unique_pairs(self):
        """Every edge between two different nodes and no two edges between the same pair (the curve fit keys its
        edges by their nodes): a loop or a second edge splits at its middle (the gauntlet's two tracks between the
        same two nodes)."""
        seen = set()
        for e in list(self.edges):
            ed = self.edges[e]
            key = frozenset((ed['a'], ed['b']))
            if ed['a'] == ed['b'] or key in seen:
                self.split(e, ed['line'].length / 2, 'mid')
                self.report['edges split for a unique pair'] += 1
            else:
                seen.add(key)

    def through(self, n):
        """A switch node's ends: (toe, through leg, diverging leg) by the passes and directions, or None."""
        ends = self.at[n]
        if len(ends) != 3:
            return None
        dirs = {x: self.out_dir(*x) for x in ends}
        toe = next((x for x in ends if len(self.passes.get(x, ())) == 2), None)
        if toe is None:
            return None
        legs = self.passes[toe]
        d0 = dirs[toe]
        a, b = sorted(legs, key=lambda y: d0[0] * dirs[y][0] + d0[1] * dirs[y][1])   # most opposite first
        return toe, a, b

    def move_tips(self, tips):
        """A switch whose tip the maintainer placed (data/truth.json trackSources.switchTips: [(near, tip)] in city metres)
        forks at the point of its through track nearest the tip: the through edge splits there and the diverging
        leg starts at it (Podolská vodárna: 3.3 m east of DI's fork, at the manhole). The switch is the through fork
        nearest the tip within di_tracks.FORK, else nearest `near` (DI's fork when the maintainer answered): DI's network may
        have moved its fork since (#677: Ohrada's interlaced switch forks at the maintainer's pin since #368). A fork within
        TIP_MATCH of that point stays. Each tip's state (#670): matches where the fork lies within TIP_MATCH of that
        point (the tip has no effect), holds where it is still at `near`, changed where it is at neither. A tip with no
        switch, or whose point lies past the switch's through edges, stops the build with its place (#677: both tips
        went unplaced, as counts in the log, before #670 stated them)."""
        same = lambda a, b: math.dist(a, b) <= TIP_MATCH  # noqa: E731
        forks = [n for n in self.nodes if self.through(n)]
        for t in tips:
            near, tip = t[0], t[1]
            place = t[2] if len(t) > 2 else f'at {tip[0]:.1f}, {tip[1]:.1f}'
            F = None
            for p in (tip, near):
                c = [(math.dist(self.nodes[n]['xy'], p), n) for n in forks if math.dist(self.nodes[n]['xy'], p) <= di_tracks.FORK]
                if c:
                    F = min(c)[1]
                    break
            if F is None:
                raise SystemExit(f"data/truth.json switchTips: no switch within {di_tracks.FORK:.0f} m of the tip "
                                 f"or of DI's fork when answered: {place}")
            toe, thr, div = self.through(F)
            fx, fy = self.nodes[F]['xy']
            # the tip's point: the nearest of the through track's (a manhole beside the track: Podolská)
            _, x = min(((self.edges[y[0]]['line'].distance(Point(tip)), y) for y in (toe, thr)), key=lambda z: z[0])
            line = self.edges[x[0]]['line']
            s = line.project(Point(tip))
            at = line.interpolate(s).coords[0]
            if len(t) > 2:
                self.facts['switchTips'].append({
                    'id': t[2], 'state': sources.fact_state(at, near, (fx, fy), same, unchanged=lambda a, b: math.dist(a, b) <= END_CLEAR),
                    'off': round(math.dist((fx, fy), at), 2), 'at': [round(tip[0], 2), round(tip[1], 2)],
                    'src': [round(fx, 2), round(fy, 2)]})
            if same((fx, fy), at):
                # (the maintainer confirmed the fork: the fit holds it as it holds a tip placed elsewhere; it slid one
                # 1.5 m, at (695.1, -3591.1), #1220)
                self.nodes[F]['kind'] = 'tip'
                self.report['switch tips at their fork already'] += 1
                continue
            if not END_CLEAR < s < line.length - END_CLEAR:
                raise SystemExit(f"data/truth.json switchTips: the tip's point lies past the switch's through edge "
                                 f"({s:.1f} m of its {line.length:.1f} m, the fork {math.dist((fx, fy), at):.1f} m off): {place}")
            Q = self.split(x[0], s, 'tip')
            # (a tip behind the fork: the branch runs along the through track from the tip to the fork first, a long
            # thin switch, Ohrada; ahead of it, the branch starts at the tip)
            lead = [self.nodes[Q]['xy']]
            if x == toe:
                toe_e = next(e for e, end in self.at[Q] if e != div[0] and
                             {self.edges[e]['a'], self.edges[e]['b']} == {Q, F})
                c = list(self.edges[toe_e]['line'].coords)
                lead = c if self.edges[toe_e]['a'] == Q else c[::-1]
                lead = lead[:-1]
            ed = self.remove_edge(div[0])
            coords = list(ed['line'].coords)
            if div[1] == 0:
                self.add_edge(Q, ed['b'], lead + ([(fx, fy)] if x == toe else []) + coords[1:], ed['src'], ed['records'])
            else:
                self.add_edge(ed['a'], Q, coords[:-1] + ([(fx, fy)] if x == toe else []) + lead[::-1], ed['src'], ed['records'])
            self.nodes[F]['kind'] = 'joint'
            self.report['switch tips placed'] += 1

    def state_steps(self, steps):
        """The 'smooth' answers of the stepped-curve review (data/truth.json trackSources.steppedAnswers, #368) against
        DI's own line (#672): tools/lint.js steppedCurves' rule (stepped_review.stepped_places) on DI's lines through the
        place, each followed STEP_FOLLOW m on along the passes either way. A step within the answer's reach: holds (the
        answer still smooths it); none: matches (DI's line has no step there now); no DI line within reach: changed. With
        the step's radii recorded with the answer (`step`, from its card), a step DI now draws otherwise is changed too.
        `steps`: [{'id', 'xy', 'reach', 'step': (r5, r25) or None}]."""
        import stepped_review
        for f in steps:
            pt = Point(f['xy'])
            near = [e for e in (self.eids[i] for i in self.tree.query(pt.buffer(f['reach'])))
                    if self.edges[e]['line'].distance(pt) <= f['reach']]
            found = []
            for e in near:
                for q in stepped_review.stepped_places(self.line_through(e)):
                    if math.dist(q['xy'], f['xy']) <= f['reach']:
                        found.append(q)
            worst = max(found, key=lambda q: q['r25'] / q['r5'], default=None)
            now = None if not near else ('step', worst['r5'], worst['r25']) if worst else ('none',)
            rec = ('step', *f['step']) if f.get('step') else None
            same_step = lambda a, b: a[0] == b[0] == 'step' and all(abs(x - y) <= STEP_SAME * y for x, y in zip(a[1:], b[1:]))
            state = 'changed' if now is None else sources.fact_state(('none',), rec, now, unchanged=same_step)
            self.facts['steppedAnswers'].append({
                'id': f['id'], 'state': state, 'at': [round(v, 1) for v in f['xy']], 'lines': len(near),
                'step': None if worst is None else {'r5': round(worst['r5']), 'r25': round(worst['r25'])}})

    def line_through(self, e):
        """Edge e's line followed STEP_FOLLOW m on either way along the passes, the straightest pass at each node."""
        c = list(self.edges[e]['line'].coords)
        fwd = self._follow(e, 1, c)
        back = self._follow(e, 0, c[::-1])
        return back[::-1] + c + fwd

    def _follow(self, e, end, path):
        out, seen, need = [], {e}, STEP_FOLLOW
        last = list(path[-2:])
        while need > 0:
            nxt = [x for x in self.passes.get((e, end), ()) if x[0] not in seen]
            if not nxt or len(last) < 2:
                break
            hx, hy = last[1][0] - last[0][0], last[1][1] - last[0][1]

            ways = [list(self.edges[f]['line'].coords)[::1 if fend == 0 else -1] for f, fend in nxt]
            cos = [(hx * (c[1][0] - c[0][0]) + hy * (c[1][1] - c[0][1])) /
                   ((math.hypot(hx, hy) * math.hypot(c[1][0] - c[0][0], c[1][1] - c[0][1])) or 1) for c in ways]
            k = max(range(len(nxt)), key=cos.__getitem__)
            (f, fend), c = nxt[k], ways[k]
            out += c[1:]
            last = (c[-2], c[-1])
            need -= self.edges[f]['line'].length
            seen.add(f)
            e, end = f, 1 - fend
        return out

    def take_photo(self, photo):
        """Tracks measured on the orthophoto the maintainer took over DI's (data/truth.json photoTracks): an edge the photo
        track covers along PHOTO_SHARE of its length within di_tracks.PHOTO_COVER takes the photo's line between its
        nodes. Each photo's state against DI's lines it replaces (#670): matches where they lie within PHOTO_MATCH of
        every point of it, holds where they are farther, changed where DI no longer covers it (the photo is not taken)."""
        if photo is None:
            return
        for ch in photo.chains:
            pl = ch['line']
            replaced = []  # DI's lines the photo takes over, as they were
            for e in list(self.edges):
                line = self.edges[e]['line']
                if line.distance(pl) > di_tracks.PHOTO_COVER:
                    continue
                n = max(2, int(line.length))
                near = sum(pl.distance(line.interpolate(line.length * i / n)) <= di_tracks.PHOTO_COVER for i in range(n + 1))
                if near < PHOTO_SHARE * (n + 1):
                    continue
                s0, s1 = pl.project(Point(line.coords[0])), pl.project(Point(line.coords[-1]))
                piece = substring(pl, min(s0, s1), max(s0, s1))
                coords = list(piece.coords) if s0 <= s1 else list(piece.coords)[::-1]
                ed = self.edges[e]
                replaced.append(ed['line'])
                coords[0], coords[-1] = self.nodes[ed['a']]['xy'], self.nodes[ed['b']]['xy']
                ed['line'] = LineString(coords)
                ed['src'], ed['records'] = 'ortho', ch['records']
                self.report['edges from the orthophoto'] += 1
            off = max(min(d.distance(Point(p)) for d in replaced) for p in pl.coords) if replaced else None
            for r in ch['records']:
                if isinstance(r, dict) and r.get('place'):
                    state = 'changed' if off is None else 'matches' if off <= PHOTO_MATCH else 'holds'
                    self.facts['photoTracks'].append({'id': r['place'], 'state': state, 'off': None if off is None else round(off, 2),
                                                      'at': [round(v, 1) for v in pl.interpolate(0.5, normalized=True).coords[0]]})

    def index(self):
        """The search tree and the passes, after the edges changed."""
        self._zones, self._reach = {}, {}
        self.eids = list(self.edges)
        self.tree = shapely.STRtree([self.edges[e]['line'] for e in self.eids])
        self._passes()

    # ------------------------------------------------------------------ editing
    def add_edge(self, a, b, coords, src, records, chain=None):
        # (the line gets points every END_STEP before its ends go to its nodes' places: a node sits where record ends
        # meet, at a crossing point or between merged nodes, up to decimetres off this record's end, and DI draws
        # straight track with vertices tens of metres apart; moved alone, the end point turned the whole first
        # segment: Strossmayerovo náměstí, 12 m of straight 0.1-0.4 m off its record)
        coords = dense(list(coords), END_STEP) if len(coords) > 1 else list(coords)
        # (cut where the nodes project onto it: a node a little ahead along the track of the record's first point made
        # the line step forward to it and back, 1 m at Kobylisy, line 17)
        pa, pb = self.nodes[a]['xy'], self.nodes[b]['xy']
        line = LineString(coords) if len(coords) > 1 else None
        if line is not None and line.length > 0 and a != b:
            s0, s1 = line.project(Point(pa)), line.project(Point(pb))
            if s1 - s0 > 0.05:
                coords = list(substring(line, s0, s1).coords)
        coords[0], coords[-1] = pa, pb
        # (no point within END_CLEAR of a node: a node a few centimetres beside the line, joined to a point centimetres
        # from it, turned the line 125-179° in a step the fit read as a 5 m radius, Kobylisy)
        while len(coords) > 2 and math.dist(coords[0], coords[1]) < END_CLEAR:
            del coords[1]
        while len(coords) > 2 and math.dist(coords[-1], coords[-2]) < END_CLEAR:
            del coords[-2]
        e = max(self.edges, default=-1) + 1
        self.edges[e] = {'a': a, 'b': b, 'line': LineString(coords), 'src': src, 'records': records, 'chain': chain}
        self.at[a].append((e, 0))
        self.at[b].append((e, 1))
        return e

    def remove_edge(self, e):
        ed = self.edges.pop(e)
        self.at[ed['a']].remove((e, 0))
        self.at[ed['b']].remove((e, 1))
        return ed

    def split(self, e, s, kind):
        """A new node at s m along edge e, the edge split there; the node."""
        ed = self.edges[e]
        line = ed['line']
        n = self._node(line.interpolate(s).coords[0], kind)
        self.remove_edge(e)
        self.add_edge(ed['a'], n, substring(line, 0, s).coords, ed['src'], ed['records'], ed.get('chain'))
        self.add_edge(n, ed['b'], substring(line, s, line.length).coords, ed['src'], ed['records'], ed.get('chain'))
        return n

    def _interlaced_tips(self, interlaced):
        """An interlaced branch DI starts beside the track at a record joint (the fork there) is joined at its tip
        (`Source.interlaced`, a tongue back along the track): the through edge splits at the tip and the branch's
        end moves there, the piece from the tip to where DI starts it drawn straight (Čechův most: 13 cm beside the
        track for 8.5 m). Each tip's node goes to `tips` {node: the direction the branch leaves in} (Drawn: the Y)."""
        for it in interlaced:
            tip, u, side = it['tip'], it['dir'], it['side']
            near = [(math.dist(v['xy'], tip), n) for n, v in self.nodes.items()
                    if math.dist(v['xy'], tip) <= di_tracks.TONGUE + 8.0]
            if near and min(near)[0] <= 1.0:
                self.tips[min(near)[1]] = u
            if not near or min(near)[0] <= 1.0:
                continue
            # the node ahead of the tip where branch and track part (three or more ends)
            ahead = [(d, n) for d, n in near if len(self.at[n]) >= 3 and
                     (self.nodes[n]['xy'][0] - tip[0]) * u[0] + (self.nodes[n]['xy'][1] - tip[1]) * u[1] > 0]
            if not ahead:
                self.report['interlaced tips without a node ahead'] += 1
                continue
            J = min(ahead)[1]
            jx, jy = self.nodes[J]['xy']
            outs = [(e, end) for e, end in self.at[J] if self.out_dir(e, end)[0] * u[0] + self.out_dir(e, end)[1] * u[1] > 0.5]
            ins = [(e, end) for e, end in self.at[J] if (e, end) not in outs]
            if len(outs) != 2 or len(ins) != 1:
                self.report['interlaced tips without a switch (gauntlet)'] += 1
                continue

            def far(x):
                line = self.edges[x[0]]['line']
                q = line.interpolate(min(5.0, line.length) if x[1] == 0 else max(0.0, line.length - 5.0))
                return (q.x, q.y)
            # the branch: the out edge on the branch's side of the other one
            a, b = outs
            pa, pb = far(a), far(b)
            cross = u[0] * (pa[1] - pb[1]) - u[1] * (pa[0] - pb[0])
            branch = a if (cross > 0) == (side > 0) else b
            e_in, end_in = ins[0]
            line = self.edges[e_in]['line']
            s = line.project(Point(tip))
            if not END_CLEAR < s < line.length - END_CLEAR:
                self.report['interlaced tips off the track edge'] += 1
                continue
            T = self.split(e_in, s, 'interlaced')
            self.tips[T] = u
            ed = self.remove_edge(branch[0])
            coords = list(ed['line'].coords)
            if branch[1] == 0:
                self.add_edge(T, ed['b'], [self.nodes[T]['xy']] + coords, ed['src'], ed['records'])
            else:
                self.add_edge(ed['a'], T, coords + [self.nodes[T]['xy']], ed['src'], ed['records'])
            self.nodes[J]['kind'] = 'joint'
            self.report['interlaced joins'] += 1

    @staticmethod
    def _dir(line, s):
        p, q = line.interpolate(max(0.0, s - 0.5)), line.interpolate(min(line.length, s + 0.5))
        return (q.x - p.x, q.y - p.y)

    def out_dir(self, e, end, look=LOOK):
        """The unit direction out of edge e's end `end` (0: its start) into the edge, over `look` m."""
        line = self.edges[e]['line']
        p0 = line.coords[0] if end == 0 else line.coords[-1]
        q = line.interpolate(min(look, line.length) if end == 0 else max(0.0, line.length - look))
        return _unit((q.x - p0[0], q.y - p0[1]))

    def _passes(self):
        """self.passes[(edge, end)]: the (edge, end) pairs a train may leave the node by, arriving by this end."""
        cos = math.cos(math.radians(180 - TURN))
        par = math.cos(math.radians(PARALLEL))
        self.passes = {}
        paired = 0
        self._paired = {}
        for n, ends in self.at.items():
            if not ends:
                continue
            dirs = {x: self.out_dir(*x) for x in ends}
            for x in ends:
                self.passes[x] = [y for y in ends if y != x and dirs[x][0] * dirs[y][0] + dirs[x][1] * dirs[y][1] <= cos]
            # parallel tracks meeting at one node, two or more each way (a gauntlet, Malostranské náměstí: two tracks
            # 9 cm apart, their records ending together): each continues the one on its own side
            d = dirs[ends[0]]
            one = [x for x in ends if dirs[x][0] * d[0] + dirs[x][1] * d[1] >= par]
            two = [x for x in ends if dirs[x][0] * d[0] + dirs[x][1] * d[1] <= -par]
            # (only where the tracks on each side still run within a gauntlet's width 10 m out: two switches meeting at
            # one node, Královka, spread apart there)
            def close(xs):
                for i, a in enumerate(xs):
                    for b in xs[:i]:
                        d = min(GAUNTLET_RUN, self.edges[a[0]]['line'].length, self.edges[b[0]]['line'].length)
                        if self.edges[b[0]]['line'].distance(self._ahead(a, d)) > di_tracks.INTERLACE[1]:
                            return False
                return True
            if len(one) >= 2 and len(one) == len(two) and len(one) + len(two) == len(ends) and close(one) and close(two):
                nx, ny = self.nodes[n]['xy']
                side = lambda x, d=d, nx=nx, ny=ny: (lambda q: d[0] * (q.y - ny) - d[1] * (q.x - nx))(self._ahead(x, GAUNTLET_LOOK))
                one.sort(key=side)
                two.sort(key=side)
                for a, b in zip(one, two):
                    self.passes[a], self.passes[b] = [b], [a]
                self._paired[n] = list(zip(one, two))
                paired += 1
        # two DI chains crossing through each other (a node of kind 'crossing'): each goes on only as itself, however
        # shallow (Vozovna Kobylisy: 14-15°, within TURN)
        for n, ends in self.at.items():
            if self.nodes[n]['kind'] != 'crossing':
                continue
            by = defaultdict(list)
            for x in ends:
                by[self.edges[x[0]].get('chain')].append(x)
            # (each chain running through: its two ends pass only each other; the other ends not into them)
            through = {k: v for k, v in by.items() if k is not None and len(v) == 2}
            runs = {x for v in through.values() for x in v}
            for a, b in through.values():
                self.passes[a], self.passes[b] = [b], [a]
            for x in ends:
                if x not in runs:
                    self.passes[x] = [y for y in self.passes[x] if y not in runs]
        # (two track ends joined across a gap: a train passes, whatever the bend; the fit smooths it)
        for n, ends in self.at.items():
            if self.nodes[n]['kind'] == 'gap' and len(ends) == 2:
                self.passes[ends[0]], self.passes[ends[1]] = [ends[1]], [ends[0]]
        # (OSM's track, tools/osm_tracks.py, #1037: drawn by hand, a switch's branch leaves its track at up to OSM_TURN
        # over OSM_LOOK m where DI's leaves within TURN over LOOK; a pass with one of OSM's edges at one of its nodes)
        loose = math.cos(math.radians(180 - OSM_TURN))
        for n, ends in self.at.items():
            if not self.nodes[n].get('osm') or len(ends) < 2:
                continue
            dirs = {x: self.out_dir(*x, look=OSM_LOOK) for x in ends}
            for x in ends:
                for y in ends:
                    if (y != x and y not in self.passes[x] and 'osm' in (self.edges[x[0]]['src'], self.edges[y[0]]['src'])
                            and dirs[x][0] * dirs[y][0] + dirs[x][1] * dirs[y][1] <= loose):
                        self.passes[x].append(y)
        dead = sum(1 for n, ends in self.at.items() if len(ends) >= 2 and all(not self.passes[x] for x in ends))
        self.report['nodes nobody passes'] = dead
        self.report['parallel meets paired'] = paired

    def _ahead(self, x, dist):
        line = self.edges[x[0]]['line']
        return line.interpolate(min(dist, line.length) if x[1] == 0 else max(0.0, line.length - dist))

    def summary(self):
        kinds = defaultdict(int)
        for v in self.nodes.values():
            kinds[v['kind']] += 1
        return {'nodes': len(self.nodes), 'edges': len(self.edges), 'kinds': dict(kinds), **self.report}

    def in_zone(self, e, t):
        """Whether t m along edge e lies in a junction: another track within ZONE m, not one this edge continues into
        at its ends (DI 2026-10-31: plain double track lies 2.75-3.5 m apart, 205 km of it; junctions below)."""
        z = self._zones.get(e)
        if z is None:
            ed = self.edges[e]
            skip = {e} | {f for end in (0, 1) for f, _ in self.passes.get((e, end), ())}
            line = ed['line']
            n = max(1, int(line.length))
            # (a point every metre and the edges near it, asked of GEOS at once: one call per point was most of a line's
            # matching, #517)
            ps = shapely.line_interpolate_point(line, line.length * np.arange(n + 1) / n)
            k, j = self.tree.query(shapely.buffer(ps, ZONE))
            others = [self.eids[int(x)] for x in j]
            ok = np.array([f not in skip for f in others], bool)
            inside = np.zeros(n + 1, bool)
            if ok.any():
                near = shapely.distance(np.asarray([self.edges[f]['line'] for f in others], object)[ok], ps[k[ok]]) < ZONE
                inside[k[ok][near]] = True
            z = []
            for i, v in enumerate(inside):
                if v:
                    a, b = line.length * max(0, i - 1) / n, line.length * min(n, i + 1) / n
                    if z and a <= z[-1][1]:
                        z[-1] = (z[-1][0], b)
                    else:
                        z.append((a, b))
            self._zones[e] = z
        return any(a <= t <= b for a, b in z)

    # ------------------------------------------------------------------ travel
    def reach(self, e, end, bound):
        """{(edge, end entered by): distance} from leaving edge e by its end `end` (at that node), over the passes, up
        to `bound` m (the distance counts the edges passed whole, not the one entered)."""
        key = (e, end, bound)
        hit = self._reach.get(key)
        if hit is not None:
            return hit
        out, heap = {}, [(0.0, e, end)]
        seen = set()
        while heap:
            d, x, xe = heapq.heappop(heap)
            if (x, xe) in seen:
                continue
            seen.add((x, xe))
            for y, ye in self.passes.get((x, xe), ()):
                if (y, ye) not in out or d < out[(y, ye)]:
                    out[(y, ye)] = d
                nd = d + self.edges[y]['line'].length
                if nd <= bound:
                    heapq.heappush(heap, (nd, y, 1 - ye))
        self._reach[key] = out
        return out


# the matcher's weights
STEP = 2.0          # m between the route's samples
RADIUS = 8.0        # m: edges this near a sample are its candidates
SIGMA = 1.5         # m: the spread of the route's positions about the track (OSM's 2.2 m at Anděl costs 1.1)
HEADING = 45.0      # degrees: a candidate edge runs within this of the route's direction
TURN_COST = 2.0     # per unit of (1 - cos) between the route's direction and the edge's
BETA = 1.0          # m: a metre of difference between the route's step and the distance along the network costs 1
OFF_COST = 8.0      # per sample off the network (OSM's own line): a sample 4.9 m from a track costs as much
OFF_SWITCH = 20.0   # to leave the network or come back to it
ZONE_WEIGHT = 0.05  # of a sample's position and heading cost inside a junction: OSM's line there is not trusted (it
                    # snaps to the wrong track, Anděl); the network's connections between the anchors decide


class Match:
    """A route matched over the network. pts: the route's positions in order (OSM's route nodes).
    After construction: `pieces` [(edge, dir, t0, t1) | ('off', [points])] in order (dir 1: along the edge's line,
    t along it), `node_s` the route position of each input point along the matched line, `points` the line,
    `edges` the edges used, `report`."""

    def __init__(self, net, pts):
        self.net = net
        if not hasattr(net, '_reach'):
            net._reach = {}
        # samples: every input point, and points between them at most STEP apart
        samples, owner = [], []
        clean = [pts[0]] + [p for p, q in zip(pts[1:], pts) if math.dist(p, q) > 1e-6]
        for i, p in enumerate(clean):
            if i:
                q = clean[i - 1]
                n = math.ceil(math.dist(p, q) / STEP)
                for k in range(1, n):
                    samples.append((q[0] + (p[0] - q[0]) * k / n, q[1] + (p[1] - q[1]) * k / n))
                    owner.append(None)
            samples.append(tuple(p))
            owner.append(i)
        self.samples = samples
        heads = []
        for k in range(len(samples)):
            a, b = samples[max(0, k - 1)], samples[min(len(samples) - 1, k + 1)]
            heads.append(_unit((b[0] - a[0], b[1] - a[1])))
        steps = [0.0] + [math.dist(a, b) for a, b in zip(samples, samples[1:])]
        cands = self._candidates(samples, heads)
        # Viterbi: state = (edge, dir, t) or None (off the network)
        prev = {None: (OFF_COST + OFF_SWITCH, None)}
        for c, (e, dr, t, cost) in cands[0].items():
            prev[c] = (cost, None)
        back = [prev]
        for k in range(1, len(samples)):
            cur = {}
            states = list(cands[k].items()) + [(None, None)]
            for c, info in states:
                emit = info[3] if info else OFF_COST
                best = None
                for pc, (pcost, _) in prev.items():
                    tr = self._transition(pc, cands[k - 1].get(pc) if pc else None, c, info, steps[k])
                    if tr is None:
                        continue
                    v = pcost + tr
                    if best is None or v < best[0]:
                        best = (v, pc)
                if best is not None:
                    cur[c] = (best[0] + emit, best[1])
            back.append(cur)
            prev = cur
        # the best end, back to the start
        c = min(prev, key=lambda x: prev[x][0])
        self.cost = prev[c][0]
        seq = []
        for k in range(len(samples) - 1, -1, -1):
            seq.append(c)
            c = back[k][c][1]
        seq.reverse()
        self.states = [(cands[k][c][:3] if c is not None else None) for k, c in enumerate(seq)]
        self._pieces(owner, clean)

    def _candidates(self, samples, heads):
        """Per sample, {key: (edge, dir, t, emission cost)} of the edges within RADIUS of it running within HEADING of its
        heading. GEOS answers for all the samples at once (one call each was 37 of build_line's 111 s under cProfile,
        #517): the same operations, and the arithmetic after them as it was, in the order the tree gives the edges."""
        net, cos = self.net, math.cos(math.radians(HEADING))
        pts = shapely.points(np.asarray(samples, float))
        k, i = net.tree.query(shapely.buffer(pts, RADIUS))
        lines = np.asarray([net.edges[net.eids[int(x)]]['line'] for x in i], object)
        d = shapely.distance(lines, pts[k])
        ok = d <= RADIUS
        k, i, lines, d = k[ok], i[ok], lines[ok], d[ok]
        t = shapely.line_locate_point(lines, pts[k])
        length = shapely.length(lines)
        a = shapely.line_interpolate_point(lines, np.maximum(0.0, t - 0.5))  # (Network._dir, at once)
        b = shapely.line_interpolate_point(lines, np.minimum(length, t + 0.5))
        out = [{} for _ in samples]
        for s, x, dist, tt, dx, dy in zip(k.tolist(), i.tolist(), d.tolist(), t.tolist(),
                                          (shapely.get_x(b) - shapely.get_x(a)).tolist(),
                                          (shapely.get_y(b) - shapely.get_y(a)).tolist()):
            e, h = net.eids[x], heads[s]
            v = _unit((dx, dy))
            c = v[0] * h[0] + v[1] * h[1]
            if abs(c) < cos:
                continue
            dr = 1 if c > 0 else -1
            w = ZONE_WEIGHT if net.in_zone(e, tt) else 1.0
            out[s][(e, dr)] = (e, dr, tt, w * (0.5 * (dist / SIGMA) ** 2 + TURN_COST * (1 - abs(c))))
        return out

    def _transition(self, pc, pinfo, c, info, step):
        """The cost from state pc to c over a route step, None where c cannot follow pc."""
        if pc is None and c is None:
            return 0.0
        if pc is None or c is None:
            return OFF_SWITCH
        e1, d1, t1 = pinfo[:3]
        e2, d2, t2 = info[:3]
        if (e1, d1) == (e2, d2):
            run = (t2 - t1) * d1
            if run < -0.5:
                return None
            return abs(run - step) / BETA
        len1 = self.net.edges[e1]['line'].length
        rem = (len1 - t1) if d1 > 0 else t1
        bound = step * 2 + 10.0
        if rem > bound:
            return None
        reach = self.net.reach(e1, 1 if d1 > 0 else 0, round(bound - rem + 0.5))
        entry = 0 if d2 > 0 else 1
        if (e2, entry) not in reach:
            return None
        len2 = self.net.edges[e2]['line'].length
        run = rem + reach[(e2, entry)] + (t2 if d2 > 0 else len2 - t2)
        return abs(run - step) / BETA

    def _pieces(self, owner, clean):
        """The matched line: pieces along edges and off the network, and where each input point lies on it."""
        net, pieces = self.net, []
        sample_s = []
        s = 0.0

        def add(e, dr, t0, t1):
            nonlocal s
            if pieces and pieces[-1][0] == e and pieces[-1][1] == dr:
                pieces[-1] = (e, dr, pieces[-1][2], t1)
            else:
                pieces.append((e, dr, t0, t1))
            s += abs(t1 - t0)
        prev = None
        for k, st in enumerate(self.states):
            if st is None:
                p = self.samples[k]
                if pieces and pieces[-1][0] == 'off':
                    s += math.dist(pieces[-1][1][-1], p)
                    pieces[-1][1].append(p)
                else:
                    if pieces and prev is not None:
                        q = net.edges[prev[0]]['line'].interpolate(prev[2])
                        s += math.dist((q.x, q.y), p)
                        pieces.append(('off', [(q.x, q.y), p]))
                    else:
                        pieces.append(('off', [p]))
                sample_s.append(s)
                prev = None
                continue
            e, dr, t = st
            if prev is None:
                if pieces and pieces[-1][0] == 'off':
                    q = net.edges[e]['line'].interpolate(t)
                    s += math.dist(pieces[-1][1][-1], (q.x, q.y))
                    pieces[-1][1].append((q.x, q.y))
                pieces.append((e, dr, t, t))
            elif (prev[0], prev[1]) == (e, dr):
                add(e, dr, prev[2], max(t, prev[2]) if dr > 0 else min(t, prev[2]))
            else:
                # through the network from prev to this state: the shortest way over the passes
                for (x, xd, a, b) in self._between(prev, st):
                    add(x, xd, a, b)
            sample_s.append(s)
            if pieces[-1][0] != 'off':
                last = pieces[-1]
                prev = (last[0], last[1], last[3])
            else:
                prev = st
        self.pieces = [p for p in pieces if p[0] == 'off' or abs(p[3] - p[2]) > 1e-6 or len(pieces) == 1]
        self.node_s = [sample_s[k] for k, o in enumerate(owner) if o is not None]
        self.length = s
        self.edges = {p[0] for p in self.pieces if p[0] != 'off'}
        pts = []
        for p in self.pieces:
            if p[0] == 'off':
                seg = p[1]
            else:
                line = net.edges[p[0]]['line']
                seg = [(q.x, q.y) for q in [line.interpolate(p[2])]] + \
                      [c for c, cs in zip(line.coords, _acc(line)) if min(p[2], p[3]) < cs < max(p[2], p[3])][::(1 if p[1] > 0 else -1)] + \
                      [(q.x, q.y) for q in [line.interpolate(p[3])]]
            for q in seg:
                if not pts or math.dist(pts[-1], q) > 0.01:
                    pts.append(q)
        self.points = pts
        off = sum(math.dist(a, b) for p in self.pieces if p[0] == 'off' for a, b in zip(p[1], p[1][1:]))
        self.report = {'samples': len(self.samples), 'pieces': len(self.pieces), 'edges': len(self.edges),
                       'off_m': round(off, 1), 'length_m': round(s, 1), 'cost': round(self.cost, 1)}
        # (where the route ran off the network: the first point and the length of each such piece)
        self.off = [(p[1][0], sum(math.dist(a, b) for a, b in zip(p[1], p[1][1:]))) for p in self.pieces if p[0] == 'off']

    def _between(self, a, b):
        """[(edge, dir, t0, t1)] from state a to state b over the passes, a's edge to its end first."""
        net = self.net
        e1, d1, t1 = a
        e2, d2, t2 = b
        len1 = net.edges[e1]['line'].length
        out = [(e1, d1, t1, len1 if d1 > 0 else 0.0)]
        # Dijkstra with parents from leaving e1
        start = (e1, 1 if d1 > 0 else 0)
        heap, par, seen = [(0.0, start)], {start: None}, set()
        goal = (e2, 0 if d2 > 0 else 1)
        found = None
        while heap:
            d, (x, xe) = heapq.heappop(heap)
            if (x, xe) in seen:
                continue
            seen.add((x, xe))
            for y, ye in net.passes.get((x, xe), ()):
                if (y, ye) == goal:
                    par.setdefault(('goal', 0), (x, xe))
                    found = True
                    break
                nxt = (y, 1 - ye)
                if nxt not in par:
                    par[nxt] = (x, xe)
                    heapq.heappush(heap, (d + net.edges[y]['line'].length, nxt))
            if found:
                break
        if not found:
            return out + [(e2, d2, (0.0 if d2 > 0 else net.edges[e2]['line'].length), t2)]
        chain, cur = [], par[('goal', 0)]
        while cur != start:
            chain.append(cur)
            cur = par[cur]
        for x, xe in reversed(chain):   # (x left by end xe: passed whole, entered at 1 - xe)
            l = net.edges[x]['line'].length
            out.append((x, 1 if xe == 1 else -1, 0.0 if xe == 1 else l, l if xe == 1 else 0.0))
        out.append((e2, d2, 0.0 if d2 > 0 else net.edges[e2]['line'].length, t2))
        return out


END_STEP = 1.0      # m: an edge's line has points this far apart before its ends go to its nodes' places
DENSE = 2.0         # m: at most this between a surveyed line's points given to the curve fit
CHORD_CORNER = 0.3  # degrees: a smaller turn at a point of DI's line is no corner
CHORD_LENGTH = (3.0, 40.0)  # m: a stretch between two corners turning the same way, this long, is a chord of a curve
CHORD_END = 1.5     # m from a line's ends, where its end points were moved to their nodes: no corners read there
CHORD_SAG = 0.02    # m: under this the arc lies within the curve fit's tolerance of its chord (track_curve.TOL): it can bend anyway
CHORD_RADIUS = 1500.0  # m: wider is a straight with small corners, no curve: freed, one on line 17 (s 17624, 2372 m) took the
                       # tracks from an even 3.0 m to 2.86 m apart; the curves drawn in chords are 250-500 m
CHORD_ALIKE = 3.0   # the larger corner over the smaller: a curve drawn in chords turns about alike at each vertex (4.0 and 4.0, 5.0
                    # and 5.0 degrees at Ohrada - Palmovka); a large corner beside a small one is a straight meeting a bend
CHORD_BESIDE = 5.0  # a chord's radius over the curve's just outside it, past which the chord is that curve's lead-in: a curve drawn in
                    # chords keeps about its radius past the chord. Lines 22 and 23 at Malostranské náměstí have a 31 m straight
                    # between curves of 25 and 33 m, on both tracks; its corners of 0.5-1.4 degrees read as chords of 590 m, and
                    # freed, the tracks went from an even 3.75 m to 3.54 m apart
CHORD_LOOK = 15.0   # m beyond a chord's ends where that curve is looked for
MIN_SPAN = 2.0      # m: a shorter stretch of an edge the corridor's track ways run on is not drawn
FULL = 1.0          # m: a drawn stretch this near both ends of its edge is the whole edge
EXTEND = 40.0       # m: a corridor way is matched lengthened this far along OSM's track at both ends
CONTINUE = 30.0     # degrees: OSM's track continues a way within this
ALT_LOOK = 14.0     # m along a switch's other leg for the point the game shows it by (`alt`)
SWITCH_GAP = 3.0    # m: a facing switch this near the one before is the same place (two forks of one crossover)
GAUGE = 1.435       # m: the frog lies where the other leg's centre line is this far off: the two inner rails meet there
FROG_RANGE = (5.0, 25.0)   # m past the fork. Outside it the legs were not read as parting there: a shared stretch, or a
                           # section drawn with its fork at the joint (0.5 m, 46 m and 56 m among line 17's and 37's), #211


def _frog(leg, on_route):
    """How far along the route from a fork its other leg (a LineString) lies one gauge off, to 0.5 m, or None outside
    FROG_RANGE: the game takes the measured median then. `on_route(d)` is the route's point d m past the fork."""
    for k in range(1, int(FROG_RANGE[1] * 2) + 1):
        d = k * 0.5
        x, y = on_route(d)
        if leg.distance(Point(x, y)) >= GAUGE:
            return d if d >= FROG_RANGE[0] else None
    return None


def load_network():
    """DI's network with the maintainer's switch tips and orthophoto tracks (data/truth.json trackSources), built once per machine
    for its sources and this code (tools/dtmp_tracks.py `kept`: ~20 s in each build_line, #517)."""
    import json
    from dtmp_tracks import DI, RAW, archive_checked, di_checked, kept, sha
    di_checked()
    archive_checked()
    truth = Path(__file__).resolve().parent.parent / 'data' / 'truth.json'
    tracks = json.loads(truth.read_text(encoding='utf-8'))['trackSources']
    import osm_local
    # (OSM's extract too: _branch_gaps asks it whether a branch joins its track)
    key = [sha(DI / 'provenance.json'), sha(RAW / 'provenance.json'), json.dumps(tracks, sort_keys=True),
           osm_local.base_id() if osm_local.available() else None]

    def build():
        di, archive = di_tracks.load_sources()
        net = Network(di, di_tracks.switch_tips(), di_tracks.photo_source(), archive, di_tracks.stepped_facts())
        # (OSM's tram track where DI has none, the depots' halls and fans, joined where they meet: #1037)
        if osm_local.available():
            import osm_tracks
            osm_tracks.extend(net, log=None)
        return net
    return kept('network', key, build, code=('di_network.py', 'di_tracks.py', 'osm_tracks.py'))


def dense(coords, step=DENSE):
    """A surveyed line with points at most `step` m apart along its own segments: DI draws a straight track with
    vertices tens of metres apart, and the fit, with no data between them, sagged 0.41 m in a 462 m straight leaning
    into curves at both ends (line 37 east of Ohrada). Straight tracks are stiffer (maintainer, 2026-11-06)."""
    out = [coords[0]]
    for a, b in zip(coords, coords[1:]):
        n = int(math.dist(a, b) / step)
        out += [(a[0] + (b[0] - a[0]) * i / (n + 1), a[1] + (b[1] - a[1]) * i / (n + 1)) for i in range(1, n + 1)]
        out.append(b)
    return out


def chords(coords):
    """The stretches of a line that are chords of a curve, as (first index, last index): straight between two corners that turn
    about alike and the same way, with the arc through them over CHORD_SAG from the chord and its radius under CHORD_RADIUS and
    within CHORD_BESIDE of the curve just outside it. A corner at only one end is a real straight meeting a curve; over
    CHORD_LENGTH it is a straight."""
    if len(coords) < 3:
        return []
    cum = [0.0]
    for a, b in zip(coords, coords[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    corners = []
    for i in range(1, len(coords) - 1):
        if cum[i] < CHORD_END or cum[-1] - cum[i] < CHORD_END:
            continue
        a, b, c = coords[i - 1], coords[i], coords[i + 1]
        u, v = math.atan2(b[1] - a[1], b[0] - a[0]), math.atan2(c[1] - b[1], c[0] - b[0])
        d = math.degrees(math.atan2(math.sin(v - u), math.cos(v - u)))
        if abs(d) >= CHORD_CORNER:
            corners.append((i, d))
    bend = lambda s, t: math.radians((abs(s) + abs(t)) / 2)  # (the radius is the chord over the corners' mean; the sag l^2 / 8R)
    return [(i, j) for (i, s), (j, t) in zip(corners, corners[1:])
            if s * t > 0 and max(abs(s), abs(t)) <= CHORD_ALIKE * min(abs(s), abs(t)) and CHORD_LENGTH[0] <= cum[j] - cum[i] <= CHORD_LENGTH[1]
            and (cum[j] - cum[i]) * bend(s, t) / 8 >= CHORD_SAG and cum[j] - cum[i] <= CHORD_RADIUS * bend(s, t)
            and (cum[j] - cum[i]) / bend(s, t) <= CHORD_BESIDE * min(_radius_over(coords, cum, cum[i] - CHORD_LOOK, cum[i]),
                                                                     _radius_over(coords, cum, cum[j], cum[j] + CHORD_LOOK))]


def _radius_over(coords, cum, lo, hi, tip=3.0):
    """A line's radius between lo and hi m along it, from its direction over the first and last `tip` m; none past its ends."""
    if lo < 0 or hi > cum[-1]:
        return math.inf

    def at(s):
        k = max(0, min(bisect.bisect_right(cum, s) - 1, len(cum) - 2))
        f = (s - cum[k]) / max(cum[k + 1] - cum[k], 1e-9)
        return coords[k][0] + f * (coords[k + 1][0] - coords[k][0]), coords[k][1] + f * (coords[k + 1][1] - coords[k][1])

    def heading(s, t):
        a, b = at(s), at(t)
        return math.atan2(b[1] - a[1], b[0] - a[0])

    d = heading(hi - tip, hi) - heading(lo, lo + tip)
    d = abs(math.atan2(math.sin(d), math.cos(d)))
    return (hi - lo - tip) / d if d > 1e-9 else math.inf


STEP_FOLLOW = 40.0  # m of DI's line followed on either way from an edge near a 'smooth' answer (state_steps: lint's rule
# reads 12.5 m either side of each point, within the answer's 10 m)
STEP_SAME = 0.25  # of each radius: a step DI draws within this of the one recorded with the answer is the same step
SMOOTHED = None  # the 'smooth' answers of the stepped-curve review, [(xy, reach)], read once (di_tracks.stepped_answers)


def without_steps(coords, nodes=(True, True)):
    """A surveyed line for the curve fit without its points within reach of a place the maintainer answered 'smooth' on the
    stepped-curve review (#368): the fit draws one curve through there. The line's own ends stay where they are its nodes
    (`nodes`); an end walked back to a node is DI's record end 1.8-2.3 m from it, and held, it kept the step (Čechovo
    náměstí: line 22's track hooked 3.5 cm in the last 0.76 m before the fork, 44 m over 5 m)."""
    global SMOOTHED
    if SMOOTHED is None:
        SMOOTHED = [(xy, r) for xy, a, r in di_tracks.stepped_answers() if a == 'smooth']
    if not SMOOTHED or len(coords) < 3:
        return coords
    free = lambda p: all(math.dist(p, xy) > r for xy, r in SMOOTHED)
    return ([coords[0]] if nodes[0] or free(coords[0]) else []) + [p for p in coords[1:-1] if free(p)] + \
        ([coords[-1]] if nodes[1] or free(coords[-1]) else [])


def smooth_nodes(pos, pts, net):
    """The surveyed nodes within reach of a place the maintainer answered 'smooth' on, as track_curve's `loose` {(node, edge): 0}:
    no data point there, the node lands where the fitted curve passes (#368). Freeing the points between nodes was not
    enough where the node itself lies on the step: at Čechovo náměstí DI zig-zags -8 to +9 cm in the 10 m before a fork,
    and the fork lands 8.7 cm from DI's node (with the walked-back record ends freed too, without_steps; line 22, s 14233:
    44 m over 5 m in a 198 m curve before). A crossing stays where it is."""
    if SMOOTHED is None:
        without_steps([])
    out = {}
    for key in pts:
        for n in key:
            if net.nodes[n]['kind'] != 'crossing' and any(math.dist(pos[n], xy) <= r for xy, r in SMOOTHED or ()):
                out[(n, key)] = 0.0
    return out


TONGUE_MIN = 2.0  # m: DI's first vertex past an interlaced tip further than this on a leaving track: a tongue chord


def splay_ends(net):
    """At each interlaced tip (`Network.tips`), the end approaching it and the two leaving it: {node: ((e, end) approaching,
    [(e, end), (e, end)] leaving)}. Unlike a classic switch's straight track, neither leaving track continues the approach:
    both leave its axis, on either side (maintainer, 2026-11-08, on a street-view photo of Čechův most: an interlaced
    switch splays both tracks, unlike a classic one; DI there: +4.7 and -8.7 cm off the
    approach's axis 7 m on, which the fit had drawn as a straight track and a branch, with a 2-degree bend 1 m past each tip)."""
    out = {}
    for n, u in getattr(net, 'tips', {}).items():
        ends = net.at.get(n, [])
        dot = {x: net.out_dir(*x)[0] * u[0] + net.out_dir(*x)[1] * u[1] for x in ends}
        back, fwd = [x for x in ends if dot[x] < -0.5], [x for x in ends if dot[x] > 0.5]
        if len(ends) == 3 and len(back) == 1 and len(fwd) == 2:
            out[n] = (back[0], fwd)
    return out


def tongue(net, e, end):
    """How far from this end of edge e the first of DI's own vertices lies, where it is over TONGUE_MIN (else 0): DI draws the
    first metres past an interlaced tip as one straight (4.6-10 m at the 18 tips), and the points the fit would take along it
    are interpolated, not measured."""
    line = net.edges[e]['line']
    at = [line.project(Point(c[:2])) for r in net.edges[e]['records'] if isinstance(r, dict) for c in r['coords']
          if line.distance(Point(c[:2])) < 0.05]
    first = min((t if end == 0 else line.length - t for t in at if (t if end == 0 else line.length - t) > 0.3), default=0.0)
    return first if first > TONGUE_MIN else 0.0


def without_tongue(coords, cut):
    """The points of a surveyed line within cut (m from its start, from its end) of it dropped: a tongue chord's interior.
    The line's own ends stay."""
    if len(coords) < 3 or not any(cut):
        return coords
    acc = [0.0]
    for p, q in zip(coords, coords[1:]):
        acc.append(acc[-1] + math.dist(p, q))
    L = acc[-1]
    keep = [i for i in range(1, len(coords) - 1) if acc[i] >= cut[0] - 0.05 and L - acc[i] >= cut[1] - 0.05]
    return [coords[0]] + [coords[i] for i in keep] + [coords[-1]]


def without_chords(coords):
    """A surveyed line for the curve fit without the points inside the chords of a curve. DI draws some curves with vertices 22-28 m
    apart and 4-5 degrees at each (line 37, Ohrada - Palmovka: a stepped curve instead of a continuous radius,
    maintainer, 2026-11-06). The vertices lie on the curve and the chords inside it, 22 cm at their middles: the opposite track, at
    vertices every 1.25 m, runs parallel to the curve through the vertices alone, and the archive's vertices lie within
    3.2 cm of it."""
    drop = set()
    for i, j in chords(coords):
        drop.update(range(i + 1, j))
    return [p for i, p in enumerate(coords) if i not in drop]


def _clean(pts, gap=0.1):
    """A polyline without points within `gap` m of the one before (a chain's joints, a stretch's end node and its first
    sample)."""
    out = []
    for q in pts:
        if not out or math.dist(out[-1], q) > gap:
            out.append(q)
    return out


class Routed:
    """A route given by its pieces over the network, [(edge, dir, t0, t1)] in order (dir 1 along the edge's line, t
    along it), with what a line's build reads of a Match: `pieces`, `edges`, `points`, `length`, `off` (none), `report`,
    and `node_s`, where each of `pts` lies along it (each from where the last lay on: a route passing a place twice).
    #715 step 2: a line's route taken from the timetable's route over the city graph (tools/graph_routes.py), not
    matched over the network again."""

    def __init__(self, net, pieces, pts=()):
        self.net, self.cost, self.off = net, 0.0, []
        merged = []
        for e, dr, t0, t1 in pieces:
            # (a route's next piece on the same edge and way: one piece; the graph's routes join such pieces within 1 m)
            if merged and merged[-1][:2] == (e, dr) and abs(merged[-1][3] - t0) < 1.0:
                merged[-1] = (e, dr, merged[-1][2], t1)
            else:
                merged.append((e, dr, t0, t1))
        self.pieces = [p for p in merged if abs(p[3] - p[2]) > 1e-6 or len(merged) == 1]
        self.edges = {p[0] for p in self.pieces}
        self.length = sum(abs(p[3] - p[2]) for p in self.pieces)
        out = []
        for e, dr, t0, t1 in self.pieces:
            line = net.edges[e]['line']
            seg = [(q.x, q.y) for q in [line.interpolate(t0)]] + \
                  [c[:2] for c, cs in zip(line.coords, _acc(line)) if min(t0, t1) < cs < max(t0, t1)][::(1 if dr > 0 else -1)] + \
                  [(q.x, q.y) for q in [line.interpolate(t1)]]
            for q in seg:
                if not out or math.dist(out[-1], q) > 0.01:
                    out.append(q)
        self.points = out
        line = LineString(out) if len(out) > 1 else None
        self.node_s, s = [], 0.0
        for k, p in enumerate(pts):
            if line is None:
                self.node_s.append(0.0)
                continue
            reach = 50.0 + 3 * (math.dist(p, pts[k - 1]) if k else 0.0)
            part = substring(line, max(0.0, s - 2.0), min(line.length, s + reach))
            got = max(0.0, s - 2.0) + part.project(Point(p)) if part.length > 0 else s
            s = max(s, got) if k else got
            self.node_s.append(s)
        self.report = {'pieces': len(self.pieces), 'edges': len(self.edges), 'off_m': 0.0,
                       'length_m': round(self.length, 1), 'from': 'route'}


class Drawn:
    """The edges a line draws, fitted as smooth curves (tools/track_curve.py `Network`, #204).
    pts[e]: the fitted points of edge e from its node a to b."""

    def __init__(self, net, edges, fit=True):
        import track_curve
        self.net, self.edges = net, set(edges)
        k = lambda a, b: (a, b) if str(a) < str(b) else (b, a)
        pos, pts, kind, limit = {}, {}, {}, {}
        errors = track_curve.class_errors()
        splay = splay_ends(net)
        leaving = {x for _, fwd in splay.values() for x in fwd}
        for e in self.edges:
            ed = net.edges[e]
            a, b = ed['a'], ed['b']
            pos[a], pos[b] = net.nodes[a]['xy'], net.nodes[b]['xy']
            c = list(ed['line'].coords)
            # (not on the orthophoto's tracks: only its measured centres are data, and the 11.7 m chord from the switch to
            # the first of them at Podolská vodárna, filled, put a corner in the curve and moved it 0.48 m off them)
            if ed['src'] in ('di', 'dtmp'):
                # (no points on the chord an end walked back leaves: nothing is known there, _walk_back)
                walk = ed.get('walk', ())
                head, tail = c[:1] if 0 in walk else [], c[-1:] if 1 in walk else []
                # (a track leaving an interlaced tip: no points on DI's tongue chord, the fit eases it off the approach)
                cut = [tongue(net, e, end) if not wb and (e, end) in leaving else 0.0 for end, wb in ((0, head), (1, tail))]
                body = c[len(head):len(c) - len(tail)]
                # (walked back from both ends to nothing between: a short join, Vysočanská's branch across its gap, which
                # the fit draws from node to node)
                mid = without_steps(without_chords(dense(body)), (not head, not tail)) if body else []
                c = head + without_tongue(mid, cut) + tail
            # (a join across a crossing's gap, _crossing_gaps: data is missing there and the fit fills it, maintainer,
            # 2026-11-05. The archive's axis the join follows is no measurement of today's track: held, its vertex 0.9 m
            # from Ohrada's gap node kept the turn between the two tracks, 3.7 degrees, within 2 m of the node, 2.8
            # degrees of it at the node (#1220); from node to node the turn spreads over the join's 5.2 m.)
            if str(ed.get('chain') or '').startswith('gap-') and len(c) > 2:
                c = [c[0], c[-1]]
            key = k(a, b)
            pts[key] = c if key == (a, b) else c[::-1]
            kind[key] = ed['src']
            classes = {r['attrs'].get('TridaPresnostiPoloha') for r in ed['records'] if isinstance(r, dict)}
            known = [errors[c] for c in classes if c in errors]
            if known and None not in classes:
                limit[key] = max(known)
        self.report = {}
        # which drawn edges continue each other at each node: the passes (the fit joins only these into one curve)
        continues = defaultdict(set)
        for e in self.edges:
            ed = net.edges[e]
            for end, n in ((0, ed['a']), (1, ed['b'])):
                for f, fend in net.passes.get((e, end), ()):
                    if f in self.edges and f != e:
                        other = lambda x, xend: net.edges[x]['b'] if xend == 0 else net.edges[x]['a']
                        continues[n].add(frozenset((other(e, end), other(f, fend))))
        # an interlaced tip whose three tracks this line draws is a Y: no two of them continue each other, the approach is
        # fitted first and both leaving tracks start along it (track_curve `approach`)
        approach = {}
        for n, ((e, end), fwd) in splay.items():
            if e in self.edges and all(f in self.edges for f, _ in fwd):
                continues[n] = set()
                approach[n] = net.edges[e]['b'] if end == 0 else net.edges[e]['a']
        self.pos = dict(pos)
        if fit:
            tc = track_curve.Network(pos, pts, kind, smooth_nodes(pos, pts, net), limit, continues,
                                     solid={n for n in pos if net.nodes[n]['kind'] == 'crossing'}, approach=approach,
                                     placed={n for n in pos if net.nodes[n]['kind'] == 'tip'})
            fitted, self.report = tc.pts, tc.report
            self.pos = dict(tc.pos)
        else:
            fitted = pts
        self.pts = {}
        for e in self.edges:
            ed = net.edges[e]
            key = k(ed['a'], ed['b'])
            p = fitted[key]
            self.pts[e] = list(p) if key == (ed['a'], ed['b']) else list(p)[::-1]

    def piece(self, e, dr, t0, t1):
        """The fitted points of edge e from t0 to t1 (m along DI's line), in the direction travelled."""
        p = self.pts.get(e) or list(self.net.edges[e]['line'].coords)
        raw = self.net.edges[e]['line'].length or 1.0
        line = LineString(p) if len(p) > 1 else None
        if line is None or line.length == 0:
            return [tuple(p[0])]
        f = line.length / raw
        a, b = sorted((t0 * f, t1 * f))
        seg = substring(line, a, b)
        c = [tuple(q) for q in (seg.coords if seg.geom_type == 'LineString' else [seg.coords[0]])]
        return c if dr > 0 else c[::-1]

    def route(self, match):
        """The route's points through the fitted edges, and the route position where each piece ends."""
        pts, idx = [], []
        for p in match.pieces:
            seg = p[1] if p[0] == 'off' else self.piece(*p)
            for q in seg:
                if not pts or math.dist(pts[-1], q) > 0.1:
                    pts.append(tuple(q))
            idx.append(len(pts) - 1)
        cum = [0.0]
        for a, b in zip(pts, pts[1:]):
            cum.append(cum[-1] + math.dist(a, b))
        ends = [cum[i] for i in idx]
        return pts, ends

    def facing(self, match, ends, at_s):
        """The facing switches along a matched route: where it leaves a node by one of two or more ends the end it
        arrived by passes to. [{'s', 'routeDiverging', 'routeSide', 'alt'}] as the game reads them; `at_s(s)` the
        route's point at route position s."""
        net, out = self.net, []
        pieces = match.pieces
        for i in range(len(pieces) - 1):
            p, q = pieces[i], pieces[i + 1]
            if p[0] == 'off' or q[0] == 'off':
                continue
            x = (p[0], 1 if p[1] > 0 else 0)
            y = (q[0], 0 if q[1] > 0 else 1)
            alts = [z for z in net.passes.get(x, ()) if z != y]
            if not alts:
                continue
            s = ends[i]
            if out and s - out[-1]['s'] < SWITCH_GAP:
                continue
            here = at_s(s)
            back = at_s(max(0.0, s - 2.0))
            d_in = _unit((here[0] - back[0], here[1] - back[1]))
            ahead = at_s(s + ALT_LOOK)
            v_route = (ahead[0] - here[0], ahead[1] - here[1])
            z = alts[0]
            line = LineString(self.pts.get(z[0]) or list(net.edges[z[0]]['line'].coords))
            tgt = line.interpolate(min(ALT_LOOK, line.length) if z[1] == 0 else max(0.0, line.length - ALT_LOOK))
            v_alt = (tgt.x - here[0], tgt.y - here[1])
            ang = lambda u, v: math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) /
                                                                  ((math.hypot(*u) * math.hypot(*v)) or 1)))))
            cr = d_in[0] * v_route[1] - d_in[1] * v_route[0]
            ca = d_in[0] * v_alt[1] - d_in[1] * v_alt[0]
            w = {'s': round(s, 1), 'routeDiverging': ang(d_in, v_route) > ang(d_in, v_alt),
                 'routeSide': 'left' if cr > ca else 'right', 'alt': [round(tgt.x, 1), round(tgt.y, 1)],
                 'node': net.edges[p[0]]['b'] if p[1] > 0 else net.edges[p[0]]['a']}
            frog = _frog(line, lambda d, s=s: at_s(s + d))
            if frog is not None:
                w['frog'] = frog
            out.append(w)
        return out

    def trackwork(self, match, ends, at_s):
        """What else the route passes that D 1/2 § 25.4-5 slows: {'trailing': [{'s', 'fromDiverging', 'frog'?}], 'crossings':
        [s]}. A trailing switch: a node where the route could have come by another end; a crossing: DI's crossing node."""
        net, trailing, crossings = self.net, [], []
        pieces = match.pieces
        for i in range(len(pieces) - 1):
            p, q = pieces[i], pieces[i + 1]
            if p[0] == 'off' or q[0] == 'off':
                continue
            x = (p[0], 1 if p[1] > 0 else 0)
            y = (q[0], 0 if q[1] > 0 else 1)
            s = ends[i]
            node = net.edges[p[0]]['b'] if p[1] > 0 else net.edges[p[0]]['a']
            if net.nodes[node]['kind'] == 'crossing':
                if not crossings or s - crossings[-1] >= SWITCH_GAP:
                    crossings.append(round(s, 1))
                continue
            alts = [z for z in net.passes.get(y, ()) if z != x]
            if not alts or len(net.passes.get(x, ())) > 1:    # (none: no other way in; several: a facing switch too)
                continue
            if trailing and s - trailing[-1]['s'] < SWITCH_GAP:
                continue
            here = at_s(s)
            on = _unit((at_s(s + 2.0)[0] - here[0], at_s(s + 2.0)[1] - here[1]))
            back = at_s(max(0.0, s - ALT_LOOK))
            v_route = (back[0] - here[0], back[1] - here[1])
            z = alts[0]
            line = LineString(self.pts.get(z[0]) or list(net.edges[z[0]]['line'].coords))
            tgt = line.interpolate(min(ALT_LOOK, line.length) if z[1] == 0 else max(0.0, line.length - ALT_LOOK))
            v_alt = (tgt.x - here[0], tgt.y - here[1])
            # (each leg against the way on: 1 = in line, the more in line is the straight branch)
            in_route = -(on[0] * v_route[0] + on[1] * v_route[1]) / (math.hypot(*v_route) or 1)
            in_alt = -(on[0] * v_alt[0] + on[1] * v_alt[1]) / (math.hypot(*v_alt) or 1)
            w = {'s': round(s, 1), 'fromDiverging': in_route < in_alt}
            frog = _frog(line, lambda d, s=s: at_s(max(0.0, s - d)))
            if frog is not None:
                w['frog'] = frog
            trailing.append(w)
        return {'trailing': trailing, 'crossings': crossings}

    def chains(self, flags, spans=None, xy=3):
        """The drawn edges merged into chains through nodes where exactly two drawn edges meet with the same
        source and flags ({edge: bridge}): [{'p', 'src', 'b'?}] as the game reads `tracks`. An edge drawn only along
        a stretch (`spans` {edge: (t0, t1)} m along it) is a chain of its own, that stretch."""
        net = self.net
        spans = spans or {}
        part = {e for e, (a, b) in spans.items() if e in self.edges and (a > FULL or b < net.edges[e]['line'].length - FULL)}
        out = []
        for e in sorted(part):
            a, b = spans[e]
            # (cleaned as the chains below: a stretch's first sample lay 2 mm from its end node at Národní divadlo, and
            # lint read the 2 mm segment's heading as a 6.8 deg corner, #514)
            c = _clean(self.piece(e, 1, a, b))
            if len(c) > 1:
                t = {'p': [[round(x, xy), round(y, xy)] for x, y in c], 'src': net.edges[e]['src']}
                if flags.get(e):
                    t['b'] = 1
                out.append(t)
        at = defaultdict(list)
        for e in self.edges - part:
            at[net.edges[e]['a']].append(e)
            at[net.edges[e]['b']].append(e)
        key = lambda e: (net.edges[e]['src'], bool(flags.get(e)))
        used = set(part)

        def walk(e, n):
            """Edges on from edge e beyond its node n while the chain runs on."""
            seq = []
            while len(at[n]) == 2:
                f = at[n][0] if at[n][1] == e else at[n][1]
                if f in used or key(f) != key(e) or f == e:
                    break
                # (only into an edge a train passes to: two legs of a switch drawn without its toe are two chains)
                end_e, end_f = (0 if net.edges[e]['a'] == n else 1), (0 if net.edges[f]['a'] == n else 1)
                if (f, end_f) not in net.passes.get((e, end_e), ()):
                    break
                used.add(f)
                seq.append((f, n))
                e = f
                n = net.edges[f]['b'] if net.edges[f]['a'] == n else net.edges[f]['a']
            return seq
        for e in sorted(self.edges - part):
            if e in used:
                continue
            used.add(e)
            ed = net.edges[e]
            fwd = walk(e, ed['b'])
            bwd = walk(e, ed['a'])
            pts = []
            for f, n in reversed(bwd):   # (entered at n, from the far end towards n)
                p = self.pts[f]
                pts += p[::-1] if net.edges[f]['a'] == n else p
            for q in self.pts[e]:
                pts.append(q)
            for f, n in fwd:
                p = self.pts[f]
                pts += p if net.edges[f]['a'] == n else p[::-1]
            clean = _clean(pts)
            if len(clean) < 2:
                continue
            t = {'p': [[round(x, xy), round(y, xy)] for x, y in clean], 'src': ed['src']}
            if flags.get(e):
                t['b'] = 1
            out.append(t)
        return out

    def sources(self, match, ends):
        """[[s0, s1, source], ...] along a matched route."""
        out, s0 = [], 0.0
        for p, s1 in zip(match.pieces, ends):
            src = 'osm' if p[0] == 'off' else self.net.edges[p[0]]['src']
            if out and out[-1][2] == src:
                out[-1][1] = s1
            else:
                out.append([s0, s1, src])
            s0 = s1
        return [[round(a, 1), round(b, 1), c] for a, b, c in out if b - a > 0.05]


def extend(ids, adj, pos, length=EXTEND):
    """A way's nodes lengthened at both ends along OSM's straightest continuation (within CONTINUE degrees) up to
    `length` m: it enters and leaves a junction anchored on plain track. (nodes, index of the way's first node)."""
    def on(seq):
        out, run = [], 0.0
        prev, cur = seq[-2], seq[-1]
        seen = set(seq)
        while run < length:
            u = _unit((pos[cur][0] - pos[prev][0], pos[cur][1] - pos[prev][1]))
            nxt = [m for m in adj[cur] if m not in seen and pos[m] != pos[cur]]
            if not nxt:
                break
            m = max(nxt, key=lambda m: (lambda v: u[0] * v[0] + u[1] * v[1])(_unit((pos[m][0] - pos[cur][0], pos[m][1] - pos[cur][1]))))
            v = _unit((pos[m][0] - pos[cur][0], pos[m][1] - pos[cur][1]))
            if u[0] * v[0] + u[1] * v[1] < math.cos(math.radians(CONTINUE)):
                break
            out.append(m)
            seen.add(m)
            run += math.dist(pos[cur], pos[m])
            prev, cur = cur, m
        return out
    if len(ids) < 2:
        return ids, 0
    head = on(ids[::-1])[::-1]
    tail = on(ids)
    return head + ids + tail, len(head)


def corridor(net, ways, pos, bridges=(), route=()):
    """Where OSM's track ways of the corridor run on the network: each way lengthened along OSM's track (`extend`) and
    matched as a route; per edge the stretch the way itself covers ({edge: (t0, t1)}, m along it, from the first to
    the last metre covered), and whether it is on a bridge (`bridges`: the ids of the ways on one, by length). `route`: the
    edges the line itself draws whole, drawn tracks too for what must not break."""
    adj = defaultdict(set)
    for w in ways:
        ns = [n for n in w['nodes'] if n in pos]
        for a, b in zip(ns, ns[1:]):
            if a != b:
                adj[a].add(b)
                adj[b].add(a)
    spans, on_bridge, run_on = {}, defaultdict(float), defaultdict(float)
    for w in ways:
        ids = [n for n in w['nodes'] if n in pos]
        ids = [n for i, n in enumerate(ids) if i == 0 or pos[n] != pos[ids[i - 1]]]
        if len(ids) < 2:
            continue
        ext, first = extend(ids, adj, pos)
        m = Match(net, [pos[n] for n in ext])
        s0, s1 = m.node_s[first], m.node_s[first + len(ids) - 1]
        s = 0.0
        for p in m.pieces:
            if p[0] == 'off':
                s += sum(math.dist(a, b) for a, b in zip(p[1], p[1][1:]))
                continue
            run = abs(p[3] - p[2])
            lo, hi = max(s, s0), min(s + run, s1)
            if hi - lo > 1e-3:
                # (the part of this piece between the way's own ends, in t along the edge)
                ta = p[2] + (lo - s) * p[1]
                tb = p[2] + (hi - s) * p[1]
                a, b = sorted((ta, tb))
                old = spans.get(p[0])
                spans[p[0]] = (a, b) if old is None else (min(old[0], a), max(old[1], b))
                run_on[p[0]] += b - a
                if w.get('id') in bridges:
                    on_bridge[p[0]] += b - a
            s += run
    # (a stretch never ends inside a junction: from there it runs on to the edge's end, the network's connection)
    for e, (a, b) in list(spans.items()):
        length = net.edges[e]['line'].length
        spans[e] = (0.0 if net.in_zone(e, a) else a, length if net.in_zone(e, b) else b)
    spans = {e: sp for e, sp in spans.items() if sp[1] - sp[0] >= MIN_SPAN}
    flags = {e: on_bridge[e] >= 0.5 * run_on[e] for e in spans}
    # (an edge under MIN_SPAN with drawn tracks going on from both its ends is a piece of them: left out, the rail broke
    # between two crossings 1.3 m apart, Strossmayerovo náměstí, at two spots: maintainer, 2026-11-06)
    # (nor may a drawn track end in the air where its only continuation reaches another drawn track: the way runs on the
    # track beside it, Ohrada's long interlaced switch, a branch 13 cm beside the through track to its tip 92 m on: an
    # interlaced switch draws two tracks up to its fork point, maintainer, 2026-11-06)
    for e, ed in net.edges.items():
        # (also an edge drawn only partly: a stretch that stops short of a drawn track, line 22's 54 m at Vypich)
        if e in route or (e in spans and spans[e][0] <= 0.0 and spans[e][1] >= ed['line'].length):
            continue
        ends = [[f for f, _ in net.passes.get((e, end), ()) if f in flags or f in route] for end in (0, 1)]
        nodes = (ed['a'], ed['b'])
        # (at the far end any drawn track will do: a switch's other leg, its toe may lie outside the corridor)
        lone = [i for i, n in enumerate(nodes) if len(net.at[n]) == 2 and ends[i]
                and any(f in flags or f in route for f, _ in net.at[nodes[1 - i]] if f != e)]
        if lone or (all(ends) and ed['line'].length < MIN_SPAN):
            spans[e] = (0.0, ed['line'].length)
            flags[e] = flags.get(e, flags.get(ends[lone[0] if lone else 0][0], False))
    return spans, flags

def _acc(line):
    out, s = [0.0], 0.0
    c = list(line.coords)
    for a, b in zip(c, c[1:]):
        s += math.dist(a, b)
        out.append(s)
    return out


def main():
    import json
    import time
    line = sys.argv[sys.argv.index('--line') + 1] if '--line' in sys.argv else '17'
    t = time.time()
    di, _ = di_tracks.load_sources()
    t1 = time.time()
    net = Network(di, di_tracks.switch_tips(), di_tracks.photo_source(), steps=di_tracks.stepped_facts())
    print(f"sources {t1 - t:.1f} s, network {time.time() - t1:.1f} s: {net.summary()}")
    root = Path(__file__).resolve().parent.parent
    d = json.loads((root / 'data' / f'line{line}.json').read_text(encoding='utf-8'))
    for key in ('path', 'pathBack'):
        t2 = time.time()
        m = Match(net, [tuple(p[:2]) for p in d[key]])
        print(f"{key}: {time.time() - t2:.1f} s {m.report}")


if __name__ == '__main__':
    main()
