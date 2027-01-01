# One controller per junction area: what the build supplies, what the page decides, and what it guarantees (#33)

Status: **accepted** (the maintainer, 2026-12-31, #1659). It decides how signals work from here on: #33's controller, the signal part of #1160 (nobody
waits for good), #1195 (the city's heads) and the distant signals. A prototype is in this PR:
`tools/junction_plan.py` makes the plans and `src/junctionCore.js` runs them. The city's page runs them behind `?core=1`
(step 1); nothing else in the game reads either yet.

Two of the maintainer's points came with the task on 2026-12-22 and are written nowhere else: a distant signal belongs to
its junction and is solved here, and a timetable's tram must never wait for good.

Where a number comes from, on the data of main `be15c5a9`:

- the waits, limits, conflicting greens, stages and garbage: `python -P -E tools/bench/junction_core.py` (3 min, through
  the queue; `--lefts own` for the last row of §7);
- the areas, pairs and sizes: `python -P -E tools/junction_plan.py` (15 s; `--far 20 30 40 50 60 100` for §1's table);
- SSZ 5.068, #33's missing pairs and the flooded runs: `python -P -E tools/test_junction_core.py` (2 min, through the
  queue);
- the norm and the real plans: §12.

## Why

- **One junction is several controllers.** `data/city.junctions.json` has 1,257, each with the heads of one road node. The
  city has 682 controllers, 258 on the tram network (TSK yearbook 2025, `raw/reference/tsk/rocenka-dopravy-2025.md`). The
  1,257 are 746 junction areas (§1). 309 of those are in two pieces or more today, and in 195 the pieces conflict within
  25 m of both stop lines. The maintainer met it at Kubánské náměstí, and at Otakarova, where one crossing was in two
  records and showed two phases ([#33](https://github.com/jnd-cz/prague-transport-sim/issues/33#issuecomment-8005984394)).
  The build joins such crossings since #1569.
- **So conflicting greens show together.** In an hour of the timetable's trams, 342 of the 746 areas have two groups open
  at once whose movements meet. In 222 they meet within 25 m of both stop lines.
- **Today's program can starve a group.** Trams that call in turn for two stages always come before the turn, and nothing limits
  how long. At a weekday's busiest hour it is seldom: 3 areas have a wait over 3 minutes, the longest 336 s
  (`walk@r1304975699` at `j12416353896`). With about twice those trams, that group and `walk@r1239715118` at `j26424623` had
  13.75 s of green and then none for the rest of the hour, 3,565 and 3,538 s.
- **The build and the page work out the same thing twice.** The build finds where movements meet. The page then makes
  the stages, shares and intergreens from it at every start.

## The decision in short

1. The build makes one **plan** per junction area: groups, conflicts, intergreens, stages in order, least greens.
2. The page runs it with one small core that decides only **when**: how long a stage stays, and which comes next.
3. Every group has a **limit**, the most seconds it may wait. Whatever costs others time is done only while everyone is
   still reached by their limit.
4. A distant signal is a face of its junction's tram group and nothing of its own.
5. **Trams are preferred everywhere by default** (the maintainer, 2026-12-23), but where a source says they are not (§5).
   Two junctions close together can be timed for one go.
6. **A left turn over the tracks is protected or not, by place.** Where it is not, the car gives way to the tram, and that
   conflict stays in the game for the drivers to handle (§3).

## 1. The model

**A movement** is a way past a stop line: a tram's along each timetable route, a car's along each path of its lanes, a
walker's over the crossing. It is followed to the next stop line of its own kind, 60 m at most.

**A junction area** is all of today's controllers whose movements meet, joined until none does. Two more things join them:

- **one place in two records:** the same tram stop line, or the same crossing (both ends within 2.5 m). Such a crossing
  becomes one group, so its heads show one thing. The city had 42 when this was written. Since #1569 the build joins two nodes
  of one zebra, and 1 is left;
- **a fact** in `data/truth.json` (`junctionPrograms`, `together`).

The 60 m is measured against the city's real count:

| followed for | not at all | 20 m | 30 m | 40 m | 50 m | **60 m** | 100 m | the city |
|---|---|---|---|---|---|---|---|---|
| areas | 1,256 | 1,002 | 897 | 829 | 782 | **745** | 653 | 682 |
| of them with trams | 470 | 380 | 329 | 313 | 301 | **290** | 256 | 258 |
| groups in the largest | 14 | 20 | 20 | 20 | 23 | **24** | 38 | |

The largest at 60 m is Výtoň. 100 m comes as near the city's count, but joins junctions into areas of 38 groups. This is
the rule alone: with the facts below there are 746 areas, 292 with trams.

It holds apart all 50 tram pairs in #33's list that no controller holds apart today. One of them, at Jana Masaryka, is one
signal recorded on two tracks that join.

**A large square is several junctions, as a rule** (the maintainer, 2026-12-23), each run on its own. How far one
controller reaches depends on the place. A [list of the 260 signals on the tram network](https://preference.prazsketramvaje.cz/ostatni/ssz.pdf)
(an enthusiasts' site, 10 November 2026) is the best check found. A number there is an installation. That does not prove
a controller of its own, since one can run several.

| place | the list | the rule |
|---|---|---|
| Kubánské náměstí, Otakarova, Olšanské náměstí, Národní divadlo | one each | one each |
| Karlovo náměstí, south side | Resslova, Ječná | the same two |
| I. P. Pavlova | Sokolská, Legerova | the same two |
| Palackého náměstí | the square; a crossing south of it | the same two |
| Výtoň | Svobodova (2.021a), Vnislavova (2.021b), Libušina (2.020) | **one** |

So the rule finds what belongs together, and at Výtoň goes on along the embankment. A fact can hold such a place apart
(`apart`: today's controllers, by junction). What still conflicts over that line is in the plan (`across`), guarded by
nobody. `tools/junction_picture.py` draws a place's records on the orthophoto. The maintainer decided the model places on
2026-12-27:

- **Výtoň is two**, to be tried: Svobodova with Vnislavova, and Libušina. The first two share a number and differ by its
  letter. No source says what the letter means for the controller. The map in §5 has nine such pairs, 31 to
  138 m apart. Our data has both places of seven, and the rule makes one junction of four.
- **Palackého náměstí is two, but not where the rule had it.** The tram signals at the embankment stop belong to the zebra
  crossing alone: go straight, or stop. The junction begins at the next signal, where the tracks part. The crossing has a
  number of its own (2.017).
- **Karlovo náměstí's south side is two, Otakarova one**, as the rule has them.

Every conflict that is left over these lines is at least 49 m past one of the two stop lines.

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

**Size.** The plans are 129 kB compressed. The contacts and shared sections of today's file stay beside them, 20 kB more.
That is 149 kB together, 12 kB more than today's file.

**Cost.** Running all 746 areas at 60 updates a second allocates 186 kB and takes 1.4 ms for each second of the game. For
comparison, the road traffic allocates 12 MB a second (#1481). The forecast works in
arrays kept for it. A change of stage still makes a few small objects: a line of the log, the calls kept after a tram's go.
`test_junction_core.py` fails above 1 MB.

## 3. Conflicts and intergreens

**A conflict** is two movements that come within reach of each other: at an angle, joining, or head on.

**Some pairs may go together, one giving way** (TP 81, p. 162). They get no intergreen:

- cars that have turned, and the walkers over the street they turn into. A turn is 40° within 20 m. A street that bends
  as far in 60 m is driven straight on, so its walkers are a conflict;
- opposite streets, where one turns left on the full green;
- a car that turns left over the tracks on the full green, and the trams beside it, either way (below);
- two lanes of one approach that join only past the junction. They have one signal in reality;
- two lanes side by side (4.5 m at most between their stop lines) whose ways cross past the line, the sharper turn giving
  way. SSZ 5.068 has two such pairs (VB, VD), each on one signal. Lanes further apart whose ways cross are a conflict: we
  have no plan that lets them go together.

The plan names who gives way: `soft` for cars over walkers, `left` for a turning car before another car or a tram. 425 of
the 437 pairs of streets name one, in the other 12 no two ways cross.

**It is always one car, not a whole street.** Of two streets opposite, each may turn left before the other, so both are in
`left`. Each street therefore has its `turns`: the connectors of `data/city.lanes.json` its cars turn left on. The
traffic asks the core `givesWay(street, from lane, to lane)` for each car and gets those that go now, and which of their
cars give way to this one instead. Where both turn and their ways cross all the same, one is taken by its name. The
traffic also says by its own word whether the car turns left. That decides where the data has streets and no lanes: 75
of the 425 pairs. Where the plan has lanes but not this turn, the two are of different builds: the car gives way, and F8
counts it (`strange`). The reading of junctions from the orthophoto (#1505) is to give the missing lanes and arrows.

**A lane on the rails and the tram behind or before it are one queue**, so no pair: neither can pass the other. Four
pairs cross in the first metres, as they leave that line, and the plan names nobody there. One thing
ends the queue: a left turn, or a turn right round, that takes the car over the tram's way again further on. There the
car gives way like any other. The city has two such places (`j4169136141`, `j25339626`).

### A left turn over the tracks

It depends on the place (the maintainer, 2026-12-23): not every such turn has a green of its own. Prague has three kinds:

| kind | what happens | known at |
|---|---|---|
| `full` | the turn goes on the full green, beside the trams and the street opposite, and gives way to them. TP 81 prefers this where few turn (p. 24) | the default |
| `own` | an arrow: the turn meets nobody but walkers (TP 81, p. 23) | SSZ 5.068 Lidická–Zborovská, 4 to 6 s against both trams (p. 4) |
| `held` | the full green, but red while a tram goes the same way | SSZ 7.163 Dukelských hrdinů–Kostelní, since 2024 ([DP kontakt 2/2025](https://www.dpp.cz/data/leaflets/documents/2025-02-25-08-56-31__DP-kontakt-2-2025-web.pdf)) |

**Which one a place has** is read in this order, and the plan says where it came from (`why`):

1. `fact`: `data/truth.json`, `junctionPrograms`, by the street's car group. There are seven: three for the two places
   above, and four from Street View and the maintainer (2026-12-27). Hradčanská from the east has an arrow of its own.
   Olšanské náměstí from Olšanská, Národní divadlo from Národní and Anděl from Plzeňská have the full green.
2. `two lanes`: two lanes or more only turn left. TP 81 calls an own green necessary there (p. 24). 26 streets.
3. `assumed`: everything else is `full`. 1,165 streets, most of them without tracks. A turn right round counts as a left
   turn. A sharp right one ends the same way and does not: the way it went tells them apart.

**A head for each lane is no proof of an own green.** Anděl has three heads over three lanes, all green at once, and the left
one reads as a full green. At Hradčanská the left head shows a red arrow while the others have green. So the next places are
read on Street View first, by the lens and by what shows together (the maintainer, 2026-12-27).

With an own green, the lanes that only turn left get a group of their own (`{group}:left`). Where the turn shares its lane
with another way, the whole street waits for the arrow.

**The unprotected turn stays a conflict, for the drivers.** 301 pairs of a street and a tram, in 145 areas, have it. It is
one of the most common situations for accidents (the maintainer, 2026-12-23). In Brno it is the most common: over a third
of the 715 accidents of 2021 came from not giving way, most often in a left turn before a tram coming from behind
([DPMB](https://www.dpmb.cz/sites/default/files/inline-files/tz_20220120-1.pdf)). No such count was found for Prague. The
plan gives the metres from both stop lines to where they meet, and the core's `watch(tram group)` says which of those
cars may be going now. In the game that needs three things:

- **The car gives way, or misjudges it.** Cars already give way before the first track they reach (#602, #604), and one
  driver in eight is bold and leaves 0.5 s instead of 2.5 s (#565, #848; `src/traffic.js` `c.bold`). The traffic must
  ask the core (`givesWay`), and tell a tram that is coming from one that stands at its stop or at red.
- **The bell is heard.** No car reacts to it today. #1311 makes parked cars and people on the track react. A driver waiting
  to turn, or just starting, should stop for it. One already on the track clears it.
- **The tram's driver is defensive.** The autopilot stops short of a car already crossing and rings within 60 m
  (`src/autopilot.js`). It does not yet slow down or cover the brake for one that waits to turn. `watch` tells it where.
  Our own driver has to see it without help.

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
| today's program, per record | 337 | 419 | 236 | 151 | 95 | 12 | 3 | 4 |
| the new stages, per record | 337 | 421 | 235 | 150 | 96 | 11 | 6 | 1 |
| the new stages, per area | 184 | 289 | 178 | 71 | 23 | 1 | 0 | 0 |

**Checked against a plan that really ran.** SSZ 5.068's documentation of 11 December 2015
([PDF](https://www.praha5.cz/app/uploads/2017/01/Studie-cykloopatreni-ke-krizovatce-Lidicka-a-Zborovska-3.pdf), p. 4–11)
has three main stages: Zborovská; both trams with the cars beside them; Lidická from the east with its left turn. The build
makes the same three. Their order is the other way round: ours loses 20 s a cycle between stages, the real one would lose
24 s by our intergreens. The greens were retimed in 2022 ([DP kontakt 2/2023](https://www.dpp.cz/data/leaflets/documents/2023-02-27-11-51-27_DP-kontakt-2-2023.pdf)),
so the plan says how the junction is laid out, not its green times today. Its table has 46 intergreens between motor, tram
and walkers' groups:

- 38 are in ours too, 1.1 s apart on average. Ours are 1.0 s shorter on average, from 4 s shorter (cars from Lidická before
  the walkers over Zborovská) to 1 s longer. Why is not known: the real stop lines and crossings may lie further apart.
- 8 have none in ours. Six are turns that the real plan protects against walkers or the opposite street and ours lets
  give way. Two are a turn and the tram beside it (VC and TD), whose ways do not meet in our lanes. So the cars of VC go in two of our
  stages, with VA and with VB. The other groups of the real plan go with whom it has them.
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
- **The turn.** Stages come in their order. A stage nobody waits for is left out as soon as the change to the next one
  can be made. Waiting for that is not always quicker: a group the empty stage would have ended goes on, and its intergreen
  starts later. When somebody's limit allows no more of it, the turn passes through the stage and ends that group at once
  (`passes` in F8).
- **A tram's call** puts its stage in out of turn and leaves the turn where it was. A stage with cars keeps at least 8 s
  of green from it, and gets the green it lost back in its next turn.
- **The tram's go** ends when it checks out, or 20 s past the stage's green (TP 81, p. 61: an extension needs a cap). A
  tram that has not checked out is offered two more goes, as today. After that the driver asks again (p. 62).
- **A tram committed to the junction** keeps its go up to 10 s past the stage's green, while the others can wait. If the go
  ends all the same, its warning lasts 10 s more at most, and everybody it meets stays at red. The warning is given up
  sooner if anybody would wait more than 10 s past their limit for it.
- **A car's red and amber** never goes back to red, also while a tram in the junction keeps the cars waiting. Walkers who
  press while it shows wait for their next green. It lasts longer than its 2 s only while a tram in the junction is held.
- **Two trams that meet** go in the order they called, one of the criteria TP 81 lists (p. 62).
- **An empty track** shows go beside cars it does not meet, as today (the maintainer on #33, 2026-12-07). Where there are
  only trams and walkers, the walkers rest at green and a tram's call stops them (TP 81, p. 74).

**Preference** has three settings per junction: put in out of turn, only shorten and stretch in turn, or none. The first is
the default everywhere (the maintainer, 2026-12-23), until better sources tell how a place runs. Prague has all three: of
258 junctions on the tram network 64 have absolute preference and 179 conditional (TSK yearbook 2025).

**Where there is none.** PID publishes a [map of every signal](https://ropid.maps.arcgis.com/apps/webappviewer/index.html?id=e7b90000010d41fcb796dba91ba85cef) with its preference,
last edited on 1 December 2026. 15 have none. The enthusiasts' list in §1 names the same 15, and the two agree on every
installation both have. PID says why for one: at I. P. Pavlova the signals keep the magistrála's traffic in step
([PID](https://pid.cz/o-systemu/preference/)). 13 of the 15 are facts in `data/truth.json` (`prefer`), and their plans say 0. The other
two, Ječná–Melounova and the crossing by Palmovka, have no controller in our data near them. Seven more are switched off on the map. They
keep the default.

A tram without preference waits for its stage in the turn, so that stage has to be long enough. Its green is made for the
trams of a weekday's busiest hour, 8 s each, using 65 % of it.

**Two crossings in one go.** At I. P. Pavlova the trams cross Sokolská and Legerova, 86 m apart, with no stop between. A
tram that starts early in the go of the first should pass both (the maintainer, 2026-12-27). A fact names the two tram
groups each way (`lead`). A tram's go at the first then tells the second controller when that tram arrives, 18 s later. The second
opens in time and stays open 5 s for it, as far as everyone's limit allows. A tram that starts over 5 s into the go
gets no such word, and may have to wait between. It needs no common cycle, and the guarantees of §6 hold as they are.
§7 has what it gives. The magistrála's own green wave, from crossing to crossing for the cars, is not modelled.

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
| tram | 40 | 85 | 112 |
| walkers | 90 | 90 | 108 |
| cars | 120 | 120 | 120 |

The 90 and 120 s are ours. TP 81 asks for walkers to wait at most 60 s (p. 71), which an 80 s cycle cannot always give.
At SSZ 5.068 the walkers' longest red is 46–73 s, by program (p. 9–10). Two Dutch specifications stop favouring public
transport once somebody has waited 90 s ([Amstelveen](https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties/298007/documenten/9249853/content)) or
120 s ([Haarlemmermeer](https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties/246892/documenten/6984608/content)).

**Two things are outside the limit**, and F8 shows them apart:

- a tram still in the junction after its go. It takes nobody more than **10 s past their limit**, however many trams stand
  there and however often: before each half second of hold the core checks exactly that. At worst that is 130 s for most
  cars, 100 for most walkers and 122 for a tram. With the timetable's trams nobody goes past their limit. When the hold
  is given up, the others get their green with a tram still in the junction, and must see it as they would any car there;
- a way on that is taken (a shared section, a stop past the junction that is full). The tram's wait counts from when it
  is free.

**It holds for the plan, and the plan knows only what the data has:**

- 301 pairs of a car and a tram go together on purpose, the car giving way (§3).
- 99 car groups and 26 tram groups have no way past their stop line in the data, so no conflict of theirs can be worked out.
  No tram of the timetable passes those 26. The plan marks all 125 (`blind`), and F8 can show them.
- What meets over a line that a fact draws between two junctions is listed (`across`), and nobody guards it.

**On the data of 30 December 2026** the lanes show the light of nearly every car head (#1160, #1035), so only 15 car groups
are `blind`, not 99, and their conflicts are in the plans. Five areas now have six or seven stages, before one had six. The
largest is `j2101678550` (seven stages, limits of 126 s for a tram, 121 for walkers, 132 for cars), where five car heads used to
have green in every stage. Before the core goes into the game, that junction needs a look: a line between its parts (`apart`)
or left turns read from its real program.

**The guarantee ends at the signal.** It is a go within the limit, heard at most 0.5 s late. A tram can still stand behind a car or another tram that does not move. That is
#1160's other half and #1483's.

### How it was tested

`tools/test_junction_core.py` runs every one of the 1,257 records on its own and all 746 areas, at the timetable's trams
and flooded. Flooded means:

- every tram group always has a tram calling, and half of them cannot use their go;
- some say again and again that they will be ready in a second, and some stay in the junction;
- the walkers' buttons are always pressed, and ways on are blocked at random.

A separate check follows each step against the plan and finds no broken guarantee. The waits are also held to fixed caps
that do not come from the core: 115 s for trams, 110 for walkers, 125 for cars, and 10 more in the flood. An area of more
than five stages may take 10 s more for each; the test holds the city to five such areas, none over seven stages. A wait may pass its
limit only by the seconds trams were really held during it. One more run says of every tram group, all the time, that a
tram stands in the junction.

Ten cores broken on purpose fail the check, each on another point: one that starts a second early, one that starts a group
in the moment another ends, one that starts turning cars together with the walkers they turn over, one that ignores the
limit, one that ignores least greens, one that leaves cars at green across a change, one that starts walkers under turning
cars, one that shows no red and amber, one that holds for a tram without looking at the
others, and one that is 8 s late with no tram held.

A second harness, written by the reviewer of #1492 without this one, found what this one had missed: the stage left out,
the unbounded holds, the red and amber taken back. On made-up junctions it later found two limits set too low: each
stage that can be left as it starts still takes a decision of its own, 0.5 s, and walkers who just missed their stage
may also wait for cars that clear another crossing first. Each has a test of its own in `test_junction_core.py` now. A
tram's call can be heard 0.5 s late on top of any limit, and no more than that.

An independent review of 27 December found that a pair lost its longest clearance where only one of its ways conflicts and
another alone would be permitted. 123 pairs have up to 8 s more now. It also found that the check itself did not see a group
start in the very moment another ended. It does now, and no core of the city's plans does that. None of this proves every possible
order of calls: it is what about 3 million decisions of the review and the runs here did not break.

## 7. Measured beside today's

An hour of the timetable's trams, each calling 20 s ahead, on all 746 areas, with the city's data of 26 December (#1569).
It is a weekday's busiest hour: 3 % of the feed's trips, since 2.93 % of all its stop calls fall between 16 and 17 h on
Tuesday 27 October 2026. (An earlier version took 7 %. The feed holds the variants of two weeks, so that was over twice the real
trams.) Every row but the second meets the same trams and the same presses of buttons, at the same times. Seconds:

| | tram waits, mean | 90 % under | longest | walkers' longest | cars' longest | conflicting greens together |
|---|---|---|---|---|---|---|
| today | 3.1 | 12 | 53 | 336 | 258 | 342 areas |
| the core on today's records | 1.9 | 9 | 62 | 90 | 120 | not counted |
| **the core, one per area, 13 places without preference** | **4.4** | **16** | **83** | **102** | **120** | **none** |
| the same, preference everywhere | 3.2 | 14 | 83 | 102 | 120 | none |
| the same, in turn only everywhere | 6.5 | 22 | 72 | 105 | 120 | none |
| the same, no preference anywhere | 17.3 | 46 | 86 | 90 | 108 | none |
| every left turn on its own green (`--lefts own`), 13 places without preference | 5.4 | 18 | 83 | 105 | 120 | none |

- **Trams wait 1.3 s longer on average than today. 1.2 s of it comes from the 13 places without preference** (§5). With
  preference everywhere the mean is today's, within 0.1 s, and no greens conflict. Fewer trams go at once, though, and an area's
  longest wait is longer: 36 s or less in nine areas of ten, 22 today.
- **On today's records the core serves trams and everybody's longest wait better than today's program**, but for one tram
  (62 s, 53 today). The price is in the walkers' ordinary waits: nine in ten are under 78 s, 60 s today. This row draws its
  trams anew, so it compares only roughly.
- **Cars' green** in the areas with trams is 41 % of the time, 37 % today.
- **An own green for every left turn** would cost trams 1.0 s on average and leave cars 34 % of green. In exchange no tram
  would meet a turning car. As planned, 32 % of the trams go while cars may turn left over their way, in 136 areas.
- **Preference is worth 14 s a tram.** For comparison, line 17 at Štefánikův most waited 7 s with and 66 s without in
  2004, on a 100 s program ([source](https://preference.prazsketramvaje.cz/showpage.php?name=antipreference)).

**I. P. Pavlova**, 49 trams an hour each way, ten runs of an hour:

| | passed both in one go | of those that started early | wait at the first, mean | at the second | cars' green |
|---|---|---|---|---|---|
| preference | 78 % | 79 % | 3.6 | 2.2 | 42 % |
| no preference, not linked | 15 % | 16 % | 29.3 | 19.7 | 43 % |
| **no preference, linked (the plan)** | **68 %** | **87 %** | **24.9** | **7.1** | **43 %** |

These are single runs, one seed for the city. The waits count signals only. No queue of cars and no stopping distance is in them. The full tables and the ten worst
areas are in the PR.

## 8. Distant signals

Today a distant signal is a yes or no on the main signal's record. The page puts it 120 m back along the route driven,
and only for our own route. 74 main signals have one (`data/city.placement.json`).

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
- **the cars a tram must watch:** per tram group, the streets that may turn left over its way now, and at how many metres;
- **what is assumed:** the kind of a left turn with no source, a cross street nobody drew (35 areas of trams alone), and a way on that is blocked.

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
| 1 | **The core runs today's records** on the city's page behind `?core=1`, its neighbours linked (`link`) | #33 | below |
| 2 | **It becomes the default** and the traffic reads it. Cars give way on the pairs that may go together (`soft`, and `givesWay` for each car), to trams too; a turning driver hears the bell; the autopilot covers the brake for one who waits to turn (`watch`) | #1160, #1195, #1311 | the city's drives, seeds 1–5, against main: no run stuck at a signal, no new collision, no mean outside the seeds' spread. No car stands in a permitted pair for good (`test_city_give_way`). A scene for each: a bold driver turns before the tram, the bell stops one who has not started, the autopilot hits neither. The frame's p50 within 0.2 ms of main's, back to back |
| 3 | **The build writes areas.** `tools/junctions.py` takes in `tools/junction_plan.py`. The file holds one plan per area with its contacts and sections | #33 | the city file rebuilt by the rebuild owner. `test_junction_core.py` on the published file: 0 broken guarantees, all of #33's 50 pairs, Kubánské náměstí and Otakarova one junction each. Trams wait 4.4 s ± 0.5 on average in the measurement. The maintainer looks at ten areas in F8 |
| 4 | **Distant signals** as placed records lit by their group | #1057, #1195 | all 74 of today have a record within 5 m of where they are drawn now. On drives of the lines that have them, at least 95 % of "expect go" end in go for a tram that keeps to its speed |
| 5 | **F8 and the time axis** | #1338 | every group's aspect on the axis is the head's own at each step of a recorded hour; a picture of one area |
| 6 | **The line games change over** and `src/junction.js` goes | #33 | the full browser matrix passes. The five lines' seeded comparison: no mean outside the seeds' spread, no new stuck, unfinished or penalty run |

From step 1 on, `src/junctionCore.js` is loaded by a page. That step moves it from the `tool` row of `tools/tiers.py` to
the `simulation` row. Every step keeps the garbage test.

### Step 1 in detail

It limits every wait without waiting for the areas, and is measured against the same records. It needs no new source,
but it does need **a new built file**: the core takes stages, intergreens and least greens, and only the build makes them.

**The build** writes `data/city.plans.json`, one plan per record of today (`from_record`; its size is in [the build's table](../world-build.md)). Only
`?core=1` loads it. The rebuild owner publishes it; no line is rebuilt. Step 3 folds the plans into the junction file.

**The page** changes `src/cityJunctions.js`; `src/coreProgram.js` is the core under today's names:

| today's `Junction` | the core |
|---|---|
| `request`, `move`, `hold`, `called`, `aspect`, `open` | the same names |
| `leave(id)` | the same; the tram may be named |
| `clock`, `green.has(id)` | `now`, `toGo(id) === 0` |
| `starting` (the call bar's last 3 s, the hand call) | `toGo(id)`, Infinity while nothing is decided |
| `stage`, `next`, `waiting` (the overlay's line) | `report()` |
| `pulse(cid)`: a wire contact calls or checks out | one check-in is one call to several groups, and its check-out withdraws it from all. The page names the tram, so a check-out takes that tram's own call |
| `sect`, `inside`, `gone`: collectors counted in a shared section | counted beside the core, which is told `block(entry, true)`. The two ends take turns: the one that waited while the other had its go comes next, at its limit at the latest once the section is empty. The stage is not held for a tram inside before its next head, as today's is: that tram's own call there is served within its limit |
| `ending`, `stretched`, `held` (seconds of warning and hold left, for the autopilot) | `warnLeft`, `holdLeft`, on both programs |
| `yields`: the walkers of a crossing on demand wait for a gap between trams (#1309) | the core reads it: they wait while a tram has called, but no longer than their own limit |
| `flush`: cars queued before a tram on its track (#1190) | the city uses it too (`CityJunctions.queue`), so the core has it: the cars' stage first, and the tram's limit put off by 20 s at most |

**Its proof**, with `?core=1` against without, the same trips and seeds:

- `test_junction.py`'s scenes pass on both, but for those that state today's stage order;
- `tools/bench/city_signals.py` on the five lines, seeds 1–3: seconds held at signals no longer on any line's mean, no
  head passed at stop, no more hand calls;
- `tools/bench/junction_core.py`: nobody past their limit, trams' mean wait at most today's on the same
  data (3.1 s on that of 26 December);
- `test_city_give_way.py` and `test_city_queue.py` pass;
- all cores together: at most 1 MB allocated and 5 ms taken for each second of the game.

**Settled on 2026-12-31** (the maintainer, #1659):

- The 13 places without tram preference apply as recorded. A menu option, shown with `?core=1`, gives trams preference at
  every junction.
- Walkers at an on-demand crossing wait 90 s at most while trams keep coming.
- Line 9 may be held longer than today while the core stays behind its switch. The goes a tram leaves unused are settled in
  step 2, before the core becomes the default.
- The call bar: DPP's D 1/2 (§42.5) has it flash at go when the go is about to end; the game blinks the go head. The bar is
  built as a menu option, off for now, on every page.

**Known gap:** 154 areas have walkers' heads only. Their cars have no head in the data, so the walkers are always at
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
- **PID's map of preference at signals**, layer *Preference TRAM*, edited 1 December 2026 (§5), read through its public service.
- **Street View**, for the heads at Anděl (June 2026) and Hradčanská (a contributor's panorama, August 2019) (§3).
- **DP kontakt** 2/2023 and 2/2025, DPP's yearly articles on tram preference (§3, §4), and the list of signals (§1).
- **DPP D 1/2**, in force from 1 September 2025: `raw/reference/dpp/predpis_d1-2_20260201.pdf`.
- **TSK yearbook 2025**: `raw/reference/tsk/rocenka-dopravy-2025.md`.

## What was not chosen

- **Keep the controllers and make neighbours keep time**, everywhere. It needs an offset for each pair of neighbours, which
  nothing in the data gives, and a guard across controllers anyway. Where a place is known to run so, a fact links two (§5).
- **Stages made on the page, as today.** Trying every choice and order costs time at each start, and what comes out cannot
  be checked before the data is published.
- **A free choice of groups each second, without stages** (the Dutch way). It gives shorter waits. A limit for everyone is
  harder to prove, and nobody could read the program in F8.
- **A fixed bound on preference, such as one tram per cycle.** It is simple, but it refuses trams where there is plenty of
  time, and says nothing of how long the others wait.
