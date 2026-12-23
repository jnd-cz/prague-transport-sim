# One controller per junction area: what the build supplies, what the page decides, and what it guarantees (#33)

Status: **proposed**. It decides how signals work from here on: #33's controller, the signal part of #1160 (nobody
waits for good), #1195 (the city's heads) and the distant signals. A prototype is in this PR:
`tools/junction_plan.py` makes the plans and `src/junctionCore.js` runs them. Nothing in the game reads either yet.

Two of the maintainer's points came with the task on 2026-12-22 and are written nowhere else: a distant signal belongs to
its junction and is solved here, and a timetable's tram must never wait for good.

Where a number comes from, on the data of main `c16514fc`:

- the waits, limits, conflicting greens, stages and garbage: `python -P -E tools/bench/junction_core.py` (3 min, through
  the queue);
- the areas, pairs and sizes: `python -P -E tools/junction_plan.py` (15 s; `--far 20 30 40 50 60 100` for §1's table);
- SSZ 5.068, #33's missing pairs and the flooded runs: `python -P -E tools/test_junction_core.py` (2 min, through the
  queue);
- the norm and the real plans: §12.

## Why

- **One junction is several controllers.** `data/city.junctions.json` has 1,287, each with the heads of one road node. The
  city has 682 controllers, 258 on the tram network (TSK yearbook 2025, `raw/reference/tsk/rocenka-dopravy-2025.md`). The
  1,287 are 745 junction areas (§1).
- **So conflicting greens show together.** In an hour of the timetable's trams, 346 of the 745 areas have two groups open
  at once whose movements meet. In 233 they meet within 25 m of both stop lines.
- **Today's program can starve a group.** Trams that call in turn for two stages always come before the turn. In that hour
  7 areas leave a group at red for over 5 minutes, two of them for the whole hour (`car@27248715+>8810430` at `j8810430`,
  `walk@r1239715118` at `j26424623`).
- **The build and the page work out the same thing twice.** The build finds where movements meet. The page then makes
  the stages, shares and intergreens from it at every start.

## The decision in short

1. The build makes one **plan** per junction area: groups, conflicts, intergreens, stages in order, least greens.
2. The page runs it with one small core that decides only **when**: how long a stage stays, and which comes next.
3. Every group has a **limit**, the most seconds it may wait. Whatever costs others time is done only while everyone is
   still reached by their limit.
4. A distant signal is a face of its junction's tram group and nothing of its own.

## 1. The model

**A movement** is a way past a stop line: a tram's along each timetable route, a car's along each path of its lanes, a
walker's over the crossing. It is followed to the next stop line of its own kind, 60 m at most.

**A junction area** is all of today's controllers whose movements meet, joined until none does. No list of areas is kept
by hand.

The 60 m is measured against the city's real count:

| followed for | not at all | 20 m | 30 m | 40 m | 50 m | **60 m** | 100 m | the city |
|---|---|---|---|---|---|---|---|---|
| areas | 1,288 | 1,004 | 900 | 830 | 782 | **745** | 651 | 682 |
| of them with trams | 475 | 381 | 331 | 314 | 302 | **291** | 256 | 258 |
| groups in the largest | 14 | 20 | 20 | 20 | 23 | **26** | 40 | |

The largest at 60 m is Výtoň. 100 m comes as near the city's count, but joins junctions into areas of 40 groups.

It finds 49 of the 50 tram pairs in #33's list that no controller holds apart. The 50th, at Jana Masaryka, is one signal
recorded on two tracks that join.

**Real large squares are often several controllers that keep time with each other:** Karlovo náměstí three,
I. P. Pavlova two, Palackého náměstí one with a crossing apart ([list of signals](https://preference.prazsketramvaje.cz/ostatni/ssz.pdf),
an enthusiasts' site, 10 November 2026). One controller per area does the same job without the timekeeping between them.
The price is a longer turn at the largest ones (question 2 in the PR).

## 2. The build supplies, the page decides

The maintainer's rule of 2026-12-06 applies: what can be worked out ahead without much data belongs in the build.

| | build (`tools/junction_plan.py`) | page (`src/junctionCore.js`) |
|---|---|---|
| groups, their heads, buttons, least greens | yes | |
| which pairs conflict, which may go together giving way | yes | |
| intergreen, both ways, per pair | yes | |
| stages, their order, their green | yes | |
| where the contacts and distant signals are | yes, as today | |
| each group's limit | could move here | yes |
| how long the running stage stays, which comes next | | yes |
| what each head shows | | yes |

**Size.** The plans are 118 kB compressed. Today's file is 138 kB; its contacts and shared sections, 28 kB of that, stay
beside the plans. So the page loads about 8 kB more.

**Cost.** Running all 745 areas at 60 updates a second allocates 200 kB and takes 1.3 ms for each second of the game. For
comparison, the road traffic allocates 12 MB a second (#1481). The first version of the core made 6 MB. The step is now
written in place, and `test_junction_core.py` fails above 1 MB.

## 3. Conflicts and intergreens

**A conflict** is two movements that come within reach of each other: at an angle, joining, or head on.

**Some pairs may go together, one giving way** (TP 81, p. 162). They get no intergreen:

- cars that have turned, and the walkers over the street they turn into. A turn is 40° within 20 m. A street that bends
  as far in 60 m is driven straight on, so its walkers are a conflict (38 pairs of the city);
- opposite streets, where one turns left;
- two lanes of one approach that join only past the junction. They have one signal in reality;
- two lanes side by side (4.5 m at most between their stop lines) whose ways cross past the line, the sharper turn giving
  way. SSZ 5.068 has two such pairs (VB, VD), each on one signal. Lanes further apart whose ways cross are a conflict: we
  have no plan that lets them go together.

The plan names who gives way: `soft` for cars over walkers, `left` for a turning car before another car. No two car ways
cross in one green with nobody named: 407 of the 418 pairs name one, the other 11 are lanes that join. The core needs only
`soft`. The traffic needs both.

**A lane on the rails and the tram behind or before it are one queue**, so no pair: neither can pass the other. Six such
pairs of the city part or cross further on. The car's lane lies on the track's middle in four of them, 1.4 and 1.7 m
beside it in two: too near for a car and a tram to stand abreast.

**A car turning over the tracks and a tram are a conflict.** TP 81 would let a left turn go beside the trams on a full
green. Prague's real plans that we have do not: at SSZ 5.068 Lidická–Zborovská the left turn has 4 and 6 s against both
trams (p. 4), and a 2019 study for Praha 9 wants lanes and arrows of their own for the lefts over Poděbradská's tracks, so
that the trams' preference keeps working ([PDF](https://www.praha9.cz/sites/default/files/downloads/import/us-podebradska_191211_mensi_cast3.pdf)).
Letting them go together would save trams 0.4 s on average (`--permit-tram`).

**An intergreen** is TP 81's (App. J, p. 157–163): time to clear, less time to arrive, plus a safety time, in whole
seconds. Speeds and lengths are its table J3 (p. 161): cars 35 km/h, 25 in a turn; walkers 5 km/h; trams 25 km/h in and
35 out, 15 m long, never above the game's own limit there. The formula gives the norm's eight worked car examples
(table J4) to 0.02 s.

**Walkers never start while turning cars are running over their crossing** (TP 81, p. 71). Those cars stop and start again
1 s after the walkers.

## 4. Stages

1. Find every largest set of groups with no conflict.
2. Take the fewest of them that hold every group (TP 81, p. 25: as few stages as will do).
3. Among those, take the choice and order that lose the least time between stages (same page).

Least green is 5 s for everybody, and for walkers long enough to walk two thirds of the crossing (p. 29). The program aims
at 60 s with two stages, 80 with three and 90 above (p. 28: best 50–80 s, at most 100). Spare green goes to the stages by
the number of car lanes, because no flows are known.

| stages | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| today's program, per record | 359 | 425 | 238 | 151 | 95 | 12 | 3 | 4 |
| the new stages, per record | 359 | 427 | 237 | 150 | 96 | 11 | 6 | 1 |
| the new stages, per area | 178 | 238 | 209 | 90 | 26 | 4 | 0 | 0 |

**Checked against a plan that really ran.** SSZ 5.068's documentation of 11 December 2015
([PDF](https://www.praha5.cz/app/uploads/2017/01/Studie-cykloopatreni-ke-krizovatce-Lidicka-a-Zborovska-3.pdf), p. 4–11)
has three main stages: Zborovská; both trams with the cars beside them; the turns from Lidická. The build makes the same
three in the same order. Its table has 46 intergreens between motor, tram and walkers' groups:

- 36 are in ours too, 1.1 s apart on average. Ours are 1.0 s shorter on average, from 4 s shorter (cars from Lidická before
  the walkers over Zborovská) to 1 s longer. Why is not known: the real stop lines and crossings may lie further apart.
- 10 have none in ours. Eight are turns that the real plan protects against walkers or the opposite street and ours lets
  give way. Two are a turn and the tram beside it (VC and TD), whose ways do not meet in our lanes.
- Ours has no conflict that the real one lacks.

## 5. What the core does

It decides every 0.5 s of its own clock. Asked the same between the same two decisions, it does the same, whatever the
updates in between were. That is all it promises. A call a moment before a decision and one a moment after are heard half
a second apart, and a change can then come seconds later or go to another stage first.

- **In a drive** that gives the same run at any frame rate: the city steps its simulation, junctions and trams together, by
  1/60 s each time (`STEP` in `src/cityDrive.js`).
- **A skipped wait** steps by 1/20 s and F8's slow or fast time by up to 1/30 s. A tram's call can then fall on the other
  side of a decision, so those runs may differ from the unskipped one, as the trams' own movement already does.

A time that is not a number is refused and counted (`refused` in F8). It cannot stop or hang the core.


- **The guard.** A group starts only when everything it conflicts with has ended and its intergreen has run. Nothing else
  can start one.
- **The turn.** Stages come in their order. A stage nobody waits for is left out, if everyone keeps their limit without
  it. Leaving one out is not always quicker: a group it would have ended goes on, and its intergreen starts later. Then the
  turn passes through the stage and ends that group at once (`passes` in F8).
- **A tram's call** puts its stage in out of turn and leaves the turn where it was. A stage with cars keeps at least 8 s
  of green from it, and gets the green it lost back in its next turn.
- **The tram's go** ends when it checks out, or 20 s past the stage's green (TP 81, p. 61: an extension needs a cap). A
  tram that has not checked out is offered two more goes, as today. After that the driver asks again (p. 62).
- **A tram committed to the junction** keeps its go up to 10 s past the stage's green, while the others can wait. If the go
  ends all the same, its warning lasts 10 s more at most, and everybody it meets stays at red. The warning is given up
  sooner if anybody would wait more than 10 s past their limit for it.
- **A car's red and amber** never goes back to red. Walkers who press while it shows wait for their next green. It lasts
  longer than its 2 s only while a tram in the junction is held.
- **Two trams that meet** go in the order they called, one of the criteria TP 81 lists (p. 62).
- **An empty track** shows go beside cars it does not meet, as today (the maintainer on #33, 2026-12-07). Where there are
  only trams and walkers, the walkers rest at green and a tram's call stops them (TP 81, p. 74).

Preference has three settings per junction: put in out of turn, only shorten and stretch in turn, or none. Prague has all
three: of 258 junctions on the tram network 64 have absolute preference and 179 conditional (TSK yearbook 2025).

## 6. The guarantees

1. **Two groups that conflict are never open together**, and none starts before its intergreen has run.
2. **No green is shorter than its least.**
3. **Every group goes within its limit**, whoever else calls and however often. That holds for cars, walkers and trams.
4. **A tram that asks is served within its limit**, so none waits for good at a signal. Its wait counts from the time it
   said it is ready. If it puts that off, the wait counts from 20 s after the first time it named. The limit is only for
   the signal: the tram may still not be ready when its go comes.

**Why the third can always be kept.** The core works out how long each group would wait at worst if everything ran at its
least greens, from any state, with one tram put in first. The limit is never below that. Before it stays longer, puts a tram
in, lets a group join or leaves a stage out, it checks that everyone would still be reached. If not, it goes on with the
turn, stage by stage.

| limit, s | half of the groups | nine in ten | most |
|---|---|---|---|
| tram | 47 | 87 | 113 |
| walkers | 90 | 90 | 109 |
| cars | 120 | 120 | 122 |

The 90 and 120 s are ours. TP 81 asks for walkers to wait at most 60 s (p. 71), which an 80 s cycle cannot always give.
At SSZ 5.068 the walkers' longest red is 46–73 s, by program (p. 9–10). Two Dutch specifications stop favouring public
transport once somebody has waited 90 s ([Amstelveen](https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties/298007/documenten/9249853/content)) or
120 s ([Haarlemmermeer](https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties/246892/documenten/6984608/content)).

**Two things are outside the limit**, and F8 shows them apart:

- a tram still in the junction after its go. It takes nobody more than **10 s past their limit**, however many trams stand
  there and however often: before each half second of hold the core checks exactly that. At worst that is 130 s for most
  cars, 100 for most walkers and 123 for a tram. With the timetable's trams nobody goes past their limit. When the hold
  is given up, the others get their green with a tram still in the junction, and must see it as they would any car there;
- a way on that is taken (a shared section, a stop past the junction that is full). The tram's wait counts from when it
  is free.

**The guarantee ends at the signal.** A tram can still stand behind a car or another tram that does not move. That is
#1160's other half and #1483's.

### How it was tested

`tools/test_junction_core.py` runs every one of the 1,287 records on its own and all 745 areas, at the timetable's trams
and flooded. Flooded means:

- every tram group always has a tram calling, and half of them cannot use their go;
- some say again and again that they will be ready in a second, and some stay in the junction;
- the walkers' buttons are always pressed, and ways on are blocked at random.

A separate check follows each step against the plan and finds no broken guarantee. The waits are also held to fixed caps
that do not come from the core: 115 s for trams, 110 for walkers, 125 for cars, and 10 more in the flood. One more run
says of every tram group, all the time, that a tram stands in the junction.

Seven cores broken on purpose fail the check, each on another point: one that starts a second early, one that ignores the
limit, one that ignores least greens, one that leaves cars at green across a change, one that starts walkers under turning
cars, one that shows no red and amber, and one that holds for a tram without looking at the others.

A second harness, written by the reviewer of #1492 without this one, found what this one had missed: the stage left out,
the unbounded holds, the red and amber taken back. After the fixes it ran 136,000 times over the areas, today's records and
random plans (463 million decisions, in Node, not kept in the repository). Nobody went past their limit, and nobody more
than 10 s past it with a hold. A tram's call can be heard 0.5 s late on top of that.

## 7. Measured beside today's

An hour of the timetable's trams (7 % of the day's), each calling 20 s ahead, on all 745 areas. Seconds:

| | tram waits, mean | 90 % under | longest | walkers' longest | cars' longest | conflicting greens together |
|---|---|---|---|---|---|---|
| today | 3.9 | 14 | 160 | 3,538 | 3,564 | 346 areas |
| the core on today's records | 2.4 | 10 | 67 | 90 | 120 | not counted |
| **the core, one per area** | **7.1** | **23** | **92** | **107** | **120** | **none** |
| the same, in turn only | 11.7 | 34 | 81 | 104 | 120 | none |
| the same, no preference | 22.1 | 52 | 87 | 90 | 120 | none |

- **Trams wait 3 s longer on average than today, and that is the cost of the conflicts now kept.** Today's shorter wait
  comes from greens that meet somebody else's.
- **On the same records the core is better than today's program** for trams and for everybody's longest wait. The price is
  in the walkers' ordinary waits: nine in ten are under 79 s, 60 s today.
- **Cars' green** in the areas with trams is 35 % of the time, as today.
- **Preference is worth 15 s a tram.** For comparison, line 17 at Štefánikův most waited 7 s with and 66 s without in
  2004, on a 100 s program ([source](https://preference.prazsketramvaje.cz/showpage.php?name=antipreference)).

The waits count signals only. No queue of cars and no stopping distance is in them. The full tables and the ten worst
areas are in the PR.

## 8. Distant signals

Today a distant signal is a yes or no on the main signal's record. The page puts it 120 m back along the route driven,
and only for our own route. 74 main signals have one.

- **The build places it** as a record of its own, with its edge, its place and the tram group it belongs to (#1057). A main
  signal reached from two tracks gets one on each. It then stands on whatever track one looks at.
- **The controller lights it.** `distant(group, s)` gives "expect go" when the group goes, or is certain to within the
  `s` seconds of run to the main signal. Otherwise it is "expect stop" (DPP D 1/2, §44: it says what to expect and
  promises nothing).
- **It asks for nothing.** Calls stay with the contacts.

The core takes back an announced start only when the way on becomes blocked, and puts it off only for a tram still in the
junction. A go already running can end before the tram arrives, when others have reached their limit.

## 9. What F8 and `window.game` show

`report()` of the area gives, as plain data:

- the area's name, today's controllers it holds, the stage, how long it has run and whether it was put in for a tram;
- each group's aspect, its calls, **how long it has waited and how long is left to its limit**;
- the last 20 decisions with their reason: `turn`, `for a tram`, `put in`, `towards a tram`, `joins`, `the limit`, `passes`,
  `rest`;
- **what is assumed:** a cross street nobody drew (35 areas of trams alone), and a way on that is blocked.

F8's text shows it for the nearest area. #1338's page draws the same as a time axis per group.

## 10. Flashing yellow at night

A third of Prague's signals go to flashing yellow, 139 with a set phase. TSK suggests 21:00–06:00 on working days for
crossings and small junctions and 22:00–05:00 for large ones
([method](https://cdn.tsk-praha.cz/portal/2025/05/Metodicky-pokyn-faze-BZ_2015-11-12.pdf), 2015). The core needs only one
more state, all dark for trams and walkers. The traffic then needs the rule of the road at every junction, which it does
not have yet. So it is not part of these steps.

## 11. The steps

Each is one PR that can be tried on its own. The thresholds are this document's; a step may argue for another.

| | step | issue | proof |
|---|---|---|---|
| 1 | **The core runs today's records** on the city's page behind `?core=1` | #33 | below |
| 2 | **It becomes the default** and the traffic reads it. Cars give way on the pairs that may go together (`soft`, `left`) | #1160, #1195 | the city's drives, seeds 1–5, against main: no run stuck at a signal, no new collision, no mean outside the seeds' spread. No car stands in a permitted pair for good (`test_city_give_way`). The frame's p50 within 0.2 ms of main's, back to back |
| 3 | **The build writes areas.** `tools/junctions.py` takes in `tools/junction_plan.py`. The file holds one plan per area with its contacts and sections | #33 | the city file rebuilt by the rebuild owner. `test_junction_core.py` on the published file: 0 broken guarantees, 49 of #33's 50 pairs. Trams wait 7.1 s ± 0.5 on average in the measurement. The maintainer looks at ten areas in F8 |
| 4 | **Distant signals** as placed records lit by their group | #1057, #1195 | all 74 of today have a record within 5 m of where they are drawn now. On drives of the lines that have them, at least 95 % of "expect go" end in go for a tram that keeps to its speed |
| 5 | **F8 and the time axis** | #1338 | every group's aspect on the axis is the head's own at each step of a recorded hour; a picture of one area |
| 6 | **The line games change over** and `src/junction.js` goes | #33 | the full browser matrix passes. The five lines' seeded comparison: no mean outside the seeds' spread, no new stuck, unfinished or penalty run |

From step 1 on, `src/junctionCore.js` is loaded by a page. That step moves it from the `tool` row of `tools/tiers.py` to
the `simulation` row. Every step keeps the garbage test.

### Step 1 in detail

It ends the starvation without waiting for the areas, and is measured against the same records. It needs no new source,
but it does need **a new built file**: the core takes stages, intergreens and least greens, and only the build makes them.

**The build** writes `data/city.plans.json`, one plan per record of today (`from_record`), 102 kB compressed. Only
`?core=1` loads it. The rebuild owner publishes it; no line is rebuilt. Step 3 folds the plans into the junction file.

**The page** changes `src/cityJunctions.js` (after PR #1470, which changes it too):

| today's `Junction` | the core |
|---|---|
| `request`, `move`, `hold`, `called`, `aspect`, `open` | the same names |
| `leave(id)` | the same; the tram may be named |
| `clock`, `green.has(id)` | `now`, `toGo(id) === 0` |
| `starting` (the call bar's last 3 s, the hand call) | `toGo(id)`, null while nothing is decided |
| `stage`, `next`, `waiting` (the overlay's line) | `report()` |
| `pulse(cid)`: a wire contact calls or checks out | **to write.** One check-in may call several groups, and the check-out withdraws the others |
| `sect`, `inside`, `gone`: collectors counted in a shared section | **to write** beside the core: it counts them and says `block(entry, true)` |
| `ending`, `stretched`, `held` (seconds of warning and hold left, for the autopilot) | **to write:** two readers |
| `yields`: the walkers of a crossing on demand wait for a gap between trams (#1309) | **to write:** the plan has it, the core does not read it yet |
| `flush`: cars queued before a tram on its track (#1190) | only the line games use it: step 6 |

**Its proof**, with `?core=1` against without, the same trips and seeds:

- `test_junction.py`'s scenes pass on both, but for those that state today's stage order;
- `tools/bench/city_signals.py` on the five lines, seeds 1–3: seconds held at signals no longer on any line's mean, no
  head passed at stop, no more hand calls;
- `tools/bench/junction_core.py`: nobody past their limit, trams' mean wait at most 3.9 s (today's);
- `test_city_give_way.py` and `test_city_queue.py` pass;
- all cores together: at most 1 MB allocated and 5 ms taken for each second of the game.

**To settle on the way:** the call bar. DPP's D 1/2 (§42.5) has it flash at go when the go is about to end. The game blinks
the go head instead.

**Known gap:** 153 areas have walkers' heads only. Their cars have no head in the data, so the walkers are always at
green, as today (#732).

## 12. Sources

Read for this document in December 2026. None is in `raw/`: they were read, and nothing is built from them.

- **TP 81**, *Zásady pro navrhování světelných signalizačních zařízení*, 3rd edition, December 2015
  ([PDF](https://pjpk.rsd.cz/data/USR_001_2_8_TP/TP_81.pdf)). Page numbers here are the printed ones; the PDF's are 2 higher.
- **SSZ 5.068 Lidická–Zborovská**, documentation of 11 December 2015, in a study for Praha 5
  ([PDF](https://www.praha5.cz/app/uploads/2017/01/Studie-cykloopatreni-ke-krizovatce-Lidicka-a-Zborovska-3.pdf)). Its
  table of intergreens is in `tools/test_junction_core.py`.
- **TSK Praha**: rules for the call signals, 21 May 2018
  ([PDF](https://cdn.tsk-praha.cz/portal/2025/05/Zasady-vyzvovych-navestidel-tramvaji.pdf)), and for flashing yellow (§10).
- **DPP D 1/2**, in force from 1 September 2025: `raw/reference/dpp/predpis_d1-2_20260201.pdf`.
- **TSK yearbook 2025**: `raw/reference/tsk/rocenka-dopravy-2025.md`.

## What was not chosen

- **Keep the controllers and make neighbours keep time.** That is how the largest squares work. It needs an offset for each
  pair of neighbours, which nothing in the data gives, and a guard across controllers anyway.
- **Stages made on the page, as today.** Trying every choice and order costs time at each start, and what comes out cannot
  be checked before the data is published.
- **A free choice of groups each second, without stages** (the Dutch way). It gives shorter waits. A limit for everyone is
  harder to prove, and nobody could read the program in F8.
- **A fixed bound on preference, such as one tram per cycle.** It is simple, but it refuses trams where there is plenty of
  time, and says nothing of how long the others wait.
