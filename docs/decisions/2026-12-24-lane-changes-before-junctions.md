# The cars change lane to reach their turn (#1508)

**Keep both switches off by default.** The lane changes for turns (`lanechange=1`) and the independent
standing-gap trial (`compactqueue=1`) are opt-in. The [28 December answers](#28-december-2026)
set the lane-change limits and leave one-lane streets for another change.

## Why

A car keeps the lane it is in up to the junction and takes a way that lane has. A turn that only the lane beside has is
out of its reach. [`tools/lane_reach.py`](../../tools/lane_reach.py) counts that in the lane graph; the first row's
figures are the ones PR #1497's session posted on #1508.

| Turns no car makes | main | PR #1497 | PR #1497 `--turn-lanes` |
|---|---:|---:|---:|
| City: only from lanes nothing leads into, of 117,326 | 72 | 69 | 83 |
| At the trams' junctions, the same, of 9,318 | 21 | 18 | 32 |
| of those reached by going over to that lane, city / trams | 25 / 7 | 23 / 5 | 37 / 19 |
| Turns that one lane alone of several has, city / trams | 3,627 / 1,205 | 3,612 / 1,189 | 3,622 / 1,199 |
| Never drawn from any lane, city / trams | 32,656 / 2,203 | 32,667 / 2,212 | 32,666 / 2,211 |
| of those on a street of several lanes, city / trams | 1,379 / 463 | 1,391 / 474 | 1,397 / 480 |

Two things come out of it:

- **The dead turns are few, and a marked turn lane adds to them.** It begins shortly before the junction with nothing
  leading into it. Without lane changes a build with more turn lanes read has more turns without cars.
- **Most turns without cars have another cause.** The traffic takes of a lane's ways the one nearest straight on, with
  0.8 of chance added (`_chooseNext`). A square turn scores 0 against 1, so a lane that also goes straight on never
  turns: a quarter of the turns at the trams' junctions. Lane changes do nothing for those. A draw by shares does, and
  the prototype makes it where a street has several lanes.

## The rule

An **approach** is the street up to the next junction with a choice. The city's edges are cut at every node, so the
approach goes back over the edges behind it as long as they lead nowhere else (the middle one by a tram: 68 m with
several lanes, in two edges).

**1. A car decides its way when it comes onto an approach**, once, from every way the approach has, not only its
lane's. Each lane carries as many cars as the one beside it, two going straight on for each that turns; a way's
share is the sum over the lanes that have it. Ways it has no room to reach are left out (`_decide`). A street of one
lane all along keeps the rule of before.

**2. It looks for its lane from 150 m before the stop line** (`EARLY`), signals 1.5 s first (`SIGNAL`), and slows only as
much as the room left asks: 8 m along for each metre across at speed, 2.5 m at a crawl, with a 4 m/s floor on the approach cap. Once the move starts, its initial speed limits acceleration until handover.
Standing, it does not move sideways. In a queue before a red light it goes over as the queue moves.

**3. It goes where the other lane has room** (`_carsLeaveRoom`):

| Gap to | Room |
|---|---|
| the car ahead | 4 m or 0.7 s of its own speed, and what it gains on that car |
| the car behind | 5 m or 1.2 s of that car's speed, and 2 s of what it gains |
| within 60 m of the line | 0.8 of both |
| a bold driver | 0.75 of both |

On the original lane the car needs room to clear the leader's corner by handover, plus 2 m. The destination
lane must have room for the whole change and a 10.6 m stopping margin behind a stationary car. The box scan
subtracts 2.6 m from the first intersecting 2 m sample before `following()` applies the 8 m stop.
A moving leader earns its braking distance at 5 m/s², the maximum used by `_approach`.

The first half uses the car's actual offset and the distance between lane centres. The second half allows at
least 6 m per metre across, the rate at which traffic centres a car after handover. On a 3.2 m lane at 2.5 m/s
this means 4 + 9.6 + 10.6 = 24.2 m behind a stationary queue. Merely reserving 4 + 8 m lets the car stop astride.

Cars on the edges before and after count, and one coming onto the same lane from its other side: the one with the
lower number goes first, whatever order the cars are stepped in.

A car beside it that drives on would stay beside it for good at the same speed. So the car goes 3 m/s slower than that one
(`DROP`) and falls in behind it, never under 4 m/s. Beside a standing queue it drives on.

**4. Four things forbid it**, each counted once a wish:

- **A tram on the rails it goes onto** (`_trams`): beside, or its rear nearer than 6 m ahead, or its front nearer behind
  than 12 m or 6 s of its speed. A bold driver takes 3 s: in front of a tram at 30 km/h that is 25 m, near enough for
  the tram's driver to ring. The act lets a car onto the tram's strip lengthwise to pass or to turn, and it must not
  endanger or hinder the tram ([§ 13 (2)](https://businesscenter.podnikatel.cz/pravo/zakony/silnicni-provoz/f2084311/)
  of 361/2000 Sb.). Our tram, the trams ahead, the oncoming ones and the timetable's are all asked. Check every pass near the lane when a route doubles back.
- **A stop with no platform held by a tram** on the other lane, by the car or within 60 m ahead (#1191's rule).
- **An island, a platform or a parked row** between the lanes: more than 0.6 m between the strips where it would cross
  (`between`), or the other lane not begun yet.
- **A solid line, where one is known.** No build stores them yet. `open()` is the one place that asks whether a car may
  go from lane to lane; a line read from the orthophoto would be a span refused there.

**5. A car that cannot change in time keeps its lane and takes a way it has** (`_miss`), counted as `missed`. It never
stops in a through lane to wait for a gap. The room runs out at 12.8 m for each lane still to go over and 5 m before
the line. It does not plan a new route: no car in the traffic has a destination, so a missed turn costs nothing but
the turn.

**6. The change itself is #1191's**: the car goes over sideways while driving, belongs to the other lane from halfway
and follows the cars there. #1191's own passing of a standing car goes on, but not into a lane that leads away from the
car's way (`allows`).

## Order, seed and cost

- A car's draw comes from the traffic's stream (`src/random.js` through `Traffic.rand`), one per approach. With lane changes off,
  the class is absent and makes no draw. Only the passing guard below also applies with both switches off.
- Every car decides on the places the step began with, so the cars' order in the list changes nothing (tested).
- The groups, needs and overlaps of strips are worked out once per lane and kept.
- It reads the traffic's lanes, cars and trams alone, nothing of the scene, so it goes into the Worker with the
  simulation (#37).

## What it exposes

`game.laneTurns` (the line game's `window.game`, the city's `window.ride.game`) and a line of F8's text:

- `decided`: approaches with a choice of lane; `wanted`: came in another lane than the way's;
- changes begun (`started`) and actual handovers (`made`), including `late` (begun within 30 m) and `rails` (onto rails). Abandoned starts do not count.
- `refused` by a car, a tram, a stop or an island; `missed`; `lost` (no lane leads there any more).

The traffic lint counts a lane change of any kind made where the strips do not lie side by side (`laneGap`), by its own
measure of the strips.

## What it found in #1191's passing

A lane that begins along its edge (a turn lane) was taken for one that is there from the edge's start: a car passing
another could be set onto it before it begins, as far off as its start. Check both ends
of the physical strip (`m0` and `m1`) as well as the file's limits, in either driving direction.

## Not in the prototype

- **Making room for another car.** The car behind does not slow to let one in, and two queues do not take turns where a
  lane ends (§ 12 (5) of the act). A full lane is one nobody gets into.
- **Short approaches.** By the trams 102 of 499 approaches with a choice are under 30 m long, too short to go over at
  speed. Choosing the lane there belongs to the junction before.
- **A lane that ends.** The cars on it still leave by its last path.

## Before it can be the default

The first comparison covered route 17 on four seeds with the switch off and on
([`tools/lane_turns.py`](../../tools/lane_turns.py), figures on PR #1549). That is enough to see faults of the rule's
own, too little to tell a rise of a few car overlaps or walkers met from chance: the same seed is another drive from the
first car dealt otherwise. The night batch still has to run:

1. route 17 and three routes elsewhere, ten seeds and more a side, for the overlaps, the walkers and the tram's delay,
2. the five line games' seeded comparison with the switch on (`headless.py --compare`, all six checks),
3. the full `--browser` matrix, since `src/main.js` is touched, and `frametime.py` against main,
4. the same drives on a build with `--turn-lanes`, where it has the most to do.

The walkers a car is met by come in bunches where a car happens to stand on a way across as a tram empties: the car waits
for the walkers, and they walk through it. That is main's own (#733), but a drive with one such bunch counts 10 to 30
more, so few seeds say nothing about the walkers.

## 28 December 2026

The [maintainer's answer on PR #1549](https://github.com/jnd-cz/prague-transport-sim/pull/1549)
confirms the prototype values. The front may be up to 150 m from the stop line. A tram behind
must have at least six seconds at its speed for a calm driver, three for a bold driver, with
12 m from tram front to car rear as the floor for both. Keep turn selection on one-lane
streets for a separate change and comparison.

## 30 December 2026 · Reviewed head 13045105

The [45 drives after #1617](https://github.com/jnd-cz/prague-transport-sim/pull/1549#issuecomment-8212207364)
used city lines 9, 17 and 22, seeds 1–5, Low traffic. All finished. The original counter of time before
handover missed cars stopped astride after transfer. Count both phases by the car's width at its centre.

| Measure | Both off | Lane changes | Compact queues |
|---|---:|---:|---:|
| Mean departure deviation (s) | 33.13 | 32.80 | 32.80 |
| Cars stopped across lanes | 25 | 35 | 15 |
| P95 standing queue (m) | 34.29 | 34.21 | 17.30 |
| Blocked junction episodes | 1,760 | 1,877 | 1,729 |
| Cars blocking tram crossings | 5 | 2 | 2 |
| Car overlap episodes | 230 | 204 | 265 |

On line 22 the count stopped across lanes rose from 4 to 16 with lane changes. On that revision
`made` counted starts (1,923), including any abandoned before handover.

The compact trial allows a crawl up to 1.5 m/s to a 1.5 m gap behind the car's own same-lane leader.
[Krbálek's Prague observations](https://krbalek.cz/Science/Red_cars.pdf) found a 1.49 m mean.
The measured standing gap fell from 9.97 to 1.60 m. The change keeps separate tram, junction, pedestrian
and signal clearances. Overlaps on line 17 rose from 68 to 101. The [five-route comparison](https://github.com/jnd-cz/prague-transport-sim/pull/1549#issuecomment-8171672186)
also found higher tram delay on line 23, outside this rerun.

### Review checks

In the two-lane scene with a stationary leader, 12.00 m at 2.5 m/s fell just below the old threshold
after projection. At 12.01 m the car stopped 0.81 m across for 12.3 s. At 15 m it stopped after handover
for 9.8 s. The revised rule avoided both stops. See `tools/test_lane_change.py` for these cases, the
5 m remaining on a short edge, both ends of a partial strip and a tram approaching on the second pass.

Replaying line 17 with the reviewed code reproduced all 68 and 101 overlap episodes. At overlap onset,
32 and 50 pairs occupied different connectors. For each actual `_blocks` query returning false with
`seen.gap < 4`, a second read with just that gap set to 4 tested whether the exception changed the result.
Count only decisions before the last 1.5 m, excluding explicit cycle releases. Within the preceding 30 s
this identified one overlapping pair with the switch off and none with compact queues. This does not
explain the extra overlaps. Keep the existing priority rule while investigating the remaining cases.
