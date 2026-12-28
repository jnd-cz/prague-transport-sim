# The cars change lane to reach their turn (#1508)

Status:
- **Proposed (Claude, 2026-12-24)** and built as a prototype, off by default: `&lanechange=1` on the city's page and
  the line games (`src/laneChange.js`).
- **The maintainer's to decide:** how early a car may start, the room before a tram on the rails, and whether the
  streets of one lane get the turns no car is ever dealt (see [Open choices](#open-choices)).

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
much as the room left asks: 8 m along for each metre across at speed, 2.5 m at a crawl, never under 4 m/s (`cap`).
Standing, it does not move sideways. In a queue before a red light it goes over as the queue moves.

**3. It goes where the other lane has room** (`_carsLeaveRoom`):

| Gap to | Room |
|---|---|
| the car ahead | 4 m or 0.7 s of its own speed, and what it gains on that car |
| the car behind | 5 m or 1.2 s of that car's speed, and 2 s of what it gains |
| within 60 m of the line | 0.8 of both |
| a bold driver | 0.75 of both |

It also begins only where it can get halfway over if what is ahead stops now (`roomOver`: half its way over, less that
one's braking distance, and a margin). On its own way the margin is 2 m, to a car of another lane half in its strip too:
once it goes over it watches the other lane alone and would clip that one's corner. On the other lane it is the 8 m the
traffic halts behind a standing car: else it halts across both. A car stood so for 24 s before a red light on the first
day drive of route 17.

Cars on the edges before and after count, and one coming onto the same lane from its other side: the one with the
lower number goes first, whatever order the cars are stepped in.

A car beside it that drives on would stay beside it for good at the same speed. So the car goes 2 m/s slower than that one
(`DROP`) and falls in behind it, never under 4 m/s. Beside a standing queue it drives on.

**4. Four things forbid it**, each counted once a wish:

- **A tram on the rails it goes onto** (`_trams`): beside, or its rear nearer than 6 m ahead, or its front nearer behind
  than 12 m or 6 s of its speed. A bold driver takes 3 s: in front of a tram at 30 km/h that is 25 m, near enough for
  the tram's driver to ring. The act lets a car onto the tram's strip lengthwise to pass or to turn, and it must not
  endanger or hinder the tram ([§ 13 (2)](https://businesscenter.podnikatel.cz/pravo/zakony/silnicni-provoz/f2084311/)
  of 361/2000 Sb.). Our tram, the trams ahead, the oncoming ones and the timetable's are all asked.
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

- A car's draw comes from the traffic's stream (`src/random.js` through `Traffic.rand`), one per approach. With the
  switch off the class is not made: no draw, no field read but `null`, main's runs step for step.
- Every car decides on the places the step began with, so the cars' order in the list changes nothing (tested).
- Nothing is allotted in a step but the change begun (`{ to, from, d, why }`, as #1191's). The groups, needs and
  overlaps of strips are worked out once a lane and kept.
- It reads the traffic's lanes, cars and trams alone, nothing of the scene, so it goes into the Worker with the
  simulation (#37).

## What it exposes

`game.laneTurns` (the line game's `window.game`, the city's `window.ride.game`) and a line of F8's text:

- `decided`: approaches with a choice of lane; `wanted`: came in another lane than the way's;
- `made`, of them `late` (under 30 m before the line) and `rails` (onto the rails);
- `refused` by a car, a tram, a stop or an island; `missed`; `lost` (no lane leads there any more).

The traffic lint counts a lane change of any kind made where the strips do not lie side by side (`laneGap`), by its own
measure of the strips.

## What it found in #1191's passing

A lane that begins along its edge (a turn lane) was taken for one that is there from the edge's start: a car passing
another could be set onto it before it begins, as far off as its start. There are seven such lanes on main and more
with `--turn-lanes`. Fixed here for both (`m0`).

## Not in the prototype

- **Making room for another car.** The car behind does not slow to let one in, and two queues do not take turns where a
  lane ends (§ 12 (5) of the act). A full lane is one nobody gets into.
- **Short approaches.** By the trams 102 of 499 approaches with a choice are under 30 m long, too short to go over at
  speed. Choosing the lane there belongs to the junction before.
- **A lane that ends.** The cars on it still leave by its last path.

## Before it can be the default

The day proof drives one route, 17, on four seeds with the switch off and on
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

## Open choices

1. **How early a car may start.** Recommended: 150 m. Longer brings changes across two junctions, shorter misses the
   turn in a queue.
2. **The room before a tram on the rails.** Recommended: 6 s of its speed for a calm driver, 3 s for a bold one, never
   under 12 m.
3. **Streets of one lane.** Recommended: deal their turns by the same shares too, as a change of its own with its own
   seeded comparison. It moves far more cars than the lane changes do.

### 28 December 2026

The [maintainer's answer on PR #1549](https://github.com/jnd-cz/prague-transport-sim/pull/1549)
confirms the prototype values. The front may be up to 150 m from the stop line. A tram behind
must have at least six seconds at its speed for a calm driver, three for a bold driver, with
12 m from tram front to car rear as the floor for both. Keep turn selection on one-lane
streets for a separate change and comparison.
