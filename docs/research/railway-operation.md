# Trains on Prague's railway: timetable, tracks, control (2026-12-23, #65, #69)

What it takes to have passenger trains in the game, first as traffic one can ride, later as something to drive. It was
measured on a trial: every train of one day matched to the tracks, then run with several rules of control. Nothing of the trial
is in the game or in the build. The tracks themselves: [railways](railways.md).

## Decided on 2026-12-23

| The maintainer's answer | What follows |
|---|---|
| 1. The terms of such public data should be stated somewhere | They are: [free for any use](railway-data.md#26-licence). The national timetable can be a source |
| 2. The whole file may be read | Done: [the trial](#the-trial-with-renewed-sources) |
| 3. All sources are renewed together, first as a trial | The railway's half of the trial is below and went well |
| 4. Long-distance trains are not needed at first. The trains that stop often in the city are | The S lines: 990 trains on a weekday, **all of them in PID's feed** |
| 5. **No trains without their track.** First come tracks and trains as traffic to see, with one or two models; signals can wait or be simple | New [stages](#stages) and a [first stretch](#the-first-stretch) |
| 6. Riding as a passenger is an issue of its own, trams first, with much design work | An own issue |

## The answers in short

| Question | Answer |
|---|---|
| Does the timetable follow OSM's track lines, as for trams? | **It follows OSM's drawn line, but not the train's own track.** 40 % of the points lie midway between two tracks. The shape says the corridor, not the track ([shapes](#the-shapes-are-corridors)) |
| Can a train be matched to the tracks? | **Yes, all 1,306 trains of a day in 9 s**, length right within 2 % |
| How to choose among many station tracks? | **The national timetable says the track, and its numbers are OSM's numbers.** 97 % of the stops fit, at Praha hl.n. all. Without it our guess is right at hl.n. for 8 % ([large stations](#large-stations)) |
| What about going round other trains? | The timetable already plans it: 34 trains a day are overtaken standing at Běchovice, 10 between points. Every train on its planned track and time needs no other rule |
| Do we need our own controller? | **For trains that keep to the timetable: no.** For late trains and for a train the player drives: **yes, a small one of our own** ([control](#control)) |
| Track, platform and station numbers? | OSM has all three, for most stations ([numbers](#numbers-and-codes)) |
| Speeds and wires from OSM? | Yes: on the tracks passenger trains use, 99 % have a speed and all say whether they have a wire ([speeds](#speeds-and-wires)) |
| Free dispatcher games to build on? | None of a Prague station with an open licence. The rules are worth taking, no engine fits ([simulators](railway-simulators.md)) |
| Smallest useful first step? | One drawn stretch with one model: line S7 from the tunnel over Výtoň to Smíchov ([the first stretch](#the-first-stretch)). No controller, no new driving physics |

## The timetable

PID's feed has the trains already, and **our timetable pack carries them all today**. The page skips them.

| | Pinned feed, Wednesday 2026-10-21 | Pack of the alpha host, Wednesday 2026-12-16 |
|---|---:|---:|
| Train trips | 2,786 | 2,932 |
| With two or more points in Prague | 1,306 | 1,346 |

- **Points passed without stopping are in it, with times.** In the pack they are calls with no boarding and no alighting. Request
  stops have their own mark (3). Times are in half minutes.
- **The train's number is the middle part of the trip id** (`1119_52_251214` is rj 52), in all 5,653 train trips. So the pack
  needs no new column to be joined to other sources.
- **Vehicle chains are missing.** `block_id` is on 526 of 5,653 trips. A guess (same line, same station, soonest departure)
  makes 722 vehicles of 1,306 trains; 584 links are guesses.
- **PID's feed lacks trains.** Of the trains calling at hl.n. on 2026-12-16 in our part of the national timetable, 87 of 314 are not
  in PID's: all of them long-distance trains (to Ostrava, Vienna, Dresden, Munich, Cheb). The national files also say where a train goes to be put away
  (the depot south of Vršovice, Malešice). Freight is in neither.
- **The timetable changed on 13 December.** 57 trains a day now cross the Negrelli viaduct between Masarykovo and Bubny. In
  the pinned autumn feed there was one.

### The shapes are corridors

Per point of the 160 patterns in Prague: 40.5 % lie midway between two tracks, 16.8 % on a line with one track, 23.9 % on the
middle one of several. Both directions often share one line. So a shape gives the way through the network and never the
track. The tram's matcher (`src/routeMatch.js`) counts on the shape being on the right track.

### Matching trains to the track

The trial built a graph from OSM's ways (4,422 edges, 801 km with a margin round the city), allowed no turn over 40°, and searched the
cheapest way through all points of a trip. Costs: distance from the shape, wrong direction on a track with a usual direction,
a stop without a platform, a reversal.

| | |
|---|---|
| Trains matched | 1,306 of 1,306, 9 s in Python |
| Way against the shape's length | median 0.998, p5 0.978 |
| On the wrong side of a double track | 1.7 % |
| Different ways in a day | 314, made of 425 pieces between points |
| All ways of a day as a file | **94 KB, 12 KB packed** |
| Track used | 342 km |

One pattern failed: Masarykovo to Bubny went round by 58.9 km, because the pinned OSM has the Negrelli viaduct as closed
([why](railways.md#copies-and-lifted-track)). SUMO's authors met the same and give good advice: **list the odd ways, do not hide them.**
They show where the graph or the sources have a hole.

**The timetable also checks the graph.** With OSM's speeds and an ordinary train (0.5 m/s² up, 0.6 down) the 4,804 runs between
stops leave 29 s to spare (median). Only 0.2 % are over 15 s too short. A run that cannot be kept is a sign of a wrong speed
or a wrong way.

## Numbers and codes

| What | Where | How complete |
|---|---|---|
| **Station track** | OSM `railway:track_ref` | 210 of 248 track pieces at platforms |
| **Platform** | OSM `ref` on the platform (in Czechia the platform's number, not the track's) | 166 of the 248 |
| **Station** | OSM `railway:ref` is the national number (SR70, six digits, 570762 = hl.n.); PID uses its own ids (`U142Z301`), in OSM as `ref:PID` | of PID's 47 stations in the city: 35 with the national number, 17 with PID's id, 44 by name |
| **Points passed** | PID's `T…` ids are the national number without its check digit | all 34 in the city, 2 of them in OSM |
| **Track of each train** | national timetable (CZPTTCIS), `LocationSubsidiaryCode` | every stop in a station; none at stops on the open line |
| Track to platform | OSM, or the EU's register (RINF) | RINF: 435 of 464 stops at hl.n. |
| Signals' names | OSM; the national timetable names some as points (`Lc105-Lc102` in hl.n.'s throat) | 2,523 signals, 819 of them main |
| Track in PID's feed | `platform_code` | **empty at all 803 train stops** |

**What the feed has to match:** the station by its name (PID's ids are its own; one small table of 47 names settles it), then the track number of the stop, then a way that joins them in order.
One GTFS stop stands for the whole station (hl.n. is one point), so the stop's place says nothing of the track.

**The join was tried in both timetable years** on the 35 % of the national files that the research read:

| Test | Result |
|---|---|
| Train numbers of the December pack found in the sample | 987 of 2,749, 36 %: as many as a 35 % sample can have |
| Times at the same places in Prague | 95 % the same to half a minute |
| Stops in Prague stations with a track number that OSM has at a platform | **2,583 of 2,653, 97 %** (hl.n. 464 of 464; Ruzyně and Řeporyje have no numbers in OSM) |
| Trains with the real tracks forced on the matcher | **453 of 453 found a way without a reversal**, length 0.99-1.02 of the free choice; 1,418 of 1,457 stops on the wanted track |

### The trial with renewed sources

The same was done again on 2026-12-23 with everything fresh: the whole national timetable, PID's feed of 23 December and OSM of 22 December
(the pinned extract with 48 daily change files, 57 MB; the whole country would be 950). The day is Tuesday 2027-01-05.

| | Autumn sources, 35 % of the timetable | Renewed sources, all of it |
|---|---|---|
| PID's trains with two or more points in Prague | 1,306 | 1,348 |
| Found in the national timetable | 36 % | **all 1,348** |
| Trains with a way | all, but one pattern went round by 59 km | **all** |
| Stops with a track number that end on the real track | 1,418 of 1,457 | **4,486 of 4,602** |
| PID's lines off OSM's track, 99 % of points within | 88 m | **7 m** |
| Times the same to half a minute | 95 % | 94 % |

- **The 116 stops that miss** are Řeporyje (60) and Ruzyně (52), where OSM has no track numbers, and four single ones. Two stations' numbers in
  `data/truth.json` or in OSM settle it.
- **2,010 of 6,612 stops have no track**: stops on the open line, where the direction decides.
- **One train of the day turns round on its way**, Os 9850 at Libeň at 00:40. That is real.
- **With the old OSM and the new timetable** 26 trains found no way and 85 turned back, all at the Negrelli viaduct. So OSM and the timetable must be renewed together.
- **PID lacks 232 of the 1,579 trains** that stop in Prague, nearly all of them (226) at hl.n. None is a stopping (Os) or fast regional (Sp) train.
- **For the tram the renewal is small.** OSM's tram tracks moved by over 0.5 m on 169 m at two places, (-1500, -1500) and (4200, -1650). DI
  changed Staroměstská and Želivského. The full trial, a build of the tram's world from the renewed sources, was not done here.

## Large stations

Praha hl.n. has 764 PID calls a day, up to 50 an hour, on 13 through tracks and 3 bays, most of them split in halves with a signal
in the middle.

1. **Planned track from the national timetable.** It decides everything else. S9 alone uses six tracks, so a rule "line to
   track" would be wrong.
2. **Without that source: a planner in the build.** It gives each stop a track with its platform long enough, free in the time window,
   reachable from the line the train comes from and goes to, at the least detour. In the trial two trains shared a platform
   track 25-32 times a day; with simply the shortest way it was 632-645 times. It works, but the tracks are not the real ones:
   the same track at 50 % of stops, at hl.n. 16 of 203.
3. **Stops on the open line** (Klánovice, Kyje, Podbaba and others) have no track number anywhere. The direction decides.
4. **The way through the throat** follows from the line, the track and the direction. OSM's switches allow it for all 453
   trains with real tracks.

The rule for a late train: keep the planned track, and change only when it is still taken as the train gets near
(another game uses 1,500 m). Then the announcement changes too, as in reality.

## Control

### Trains on time need no controller

If every train is exactly where the timetable has it, two trains touch the same piece of track at the same moment 266 times
a day among 1,305 trains, over 30 s 50 times, over 60 s 22 times and never over 2 minutes. That is with our guessed tracks and
with times in half minutes. So **trains drawn by the timetable alone look right nearly everywhere**, as the game's distant trams
already do (`fleet.where(v, t)` in `src/cityTrams.js`).

The 50 clashes tell what the plan still has to do in the build:

| Clashes | What it is | What helps |
|---:|---|---|
| 20 | another track runs beside. Seven are two trains that leave hl.n. at the same minute for the same side (S88 and R49 towards Vršovice) | **plan the line's tracks too, not only the platform's**; the trial let both take the shortest |
| 23 | trains meeting on single track (Dejvice 15, Veleslavín 4, Kačerov 3, Satalice 1) | shift one by seconds inside the rounded half minute |
| 7 | trains crossing in hl.n.'s throat | the real platform tracks |

**With the real platform tracks and a second pass the plan is nearly free of clashes.** On the renewed sources 96 pairs overlapped for over 30 s, in about ten
patterns that come back each hour. Trains that clash then looked for the free track beside, keeping their platform: 84 trains moved
and **12 pairs were left** (4 over 60 s, 90 s at most). Nine of them meet on the single track at Dejvice and Veleslavín. There the
time has to move by seconds. The pass took 8 seconds.

**Passing times cannot be followed point by point.** They are rounded to half a minute, so 96 of 10,780 pieces would need over
165 km/h, up to 200, mostly Uhříněves to Kolovraty, Velká Chuchle to Radotín and the way out by Klánovice. The plan should keep the
times of the stops and lay the points between by the speeds.

### Late or driven trains need one

The trial ran the 722 vehicles through the day with route locks from signal to signal, released behind the tail, up to 57 trains
at once. A train that stood for half an hour was taken out and counted as jammed, with the 2 to 6 a day that never got in at the city's
border. A rule that jams many trains looks more punctual than it is: the jammed ones make no arrivals.

| Rule | Jammed of 722 | Late over 3 min | Over 10 min |
|---|---:|---:|---:|
| Shortest way, next signal free | 349 | 35 % | 27 % |
| Planned tracks, next signal free | 194 | 11 % | 8 % |
| Planned tracks, only up to a place where it can stand without blocking others | 41 | 7.5 % | 4.4 % |
| Planned tracks, and only if all trains can still finish | 15 | 9.5 % | 3.6 % |
| - the same, and another free way or platform after 90 s | 13 | 10.6 % | 4.1 % |
| - **all three: places to stand, all can finish, another way** | **9** | 10.6 % | 4.6 % |
| - all can finish, and the planned order, waiting up to 5 min for the train before | 12 | 22.8 % | 4.5 % |
| - the same, up to 10 min | 17 | 39.9 % | 12.9 % |
| - the same, without a limit | 321 | 59 % | 51 % |

| Late at the city's border by, on average (three seeds) | Without another way: jammed, over 3 min | With it |
|---|---:|---:|
| 2 minutes | 14-16, 18 % | **7-9, 16-17 %** |
| 5 minutes | 17-21, 31-32 % | **8-10, 28-29 %** |

What it teaches:

- **The planned track matters most.** Next comes the question "can everybody still get through if this train goes now?". It needs to be
  asked only on tracks used both ways.
- **Another way or platform halves the jams when trains are late.** It is taken 150-240 times a day, mostly at hl.n. and Libeň.
- **Waiting for the planned order is a trap.** One late train stops the others, and without a limit half the city stands. The planned order is
  right only as long as the plan has no clash and nobody is late.
- **It is not finished.** One in a hundred trains still jams, mostly at four places: the border of the single track to Hostivice,
  hl.n.'s throats, Masarykovo to Hrabovka, and Vršovice to Krč. A watchdog must stay, and it must be counted in F8.
- **Two single tracks make 68 % of the delay:** Bubny to Ruzyně and Krč to Zbraslav. There the timetable has no slack.
- **It is cheap:** a day in 40-50 s of Python.

### The controller proposed

Two layers, so that a player can later take the place of the second:

| Layer | Does | Where |
|---|---|---|
| **Interlocking** (what is safe) | locks a whole route or nothing, from signal to the next place to stand; turns its switches; frees each piece behind the tail; gives the signal its aspect | page, with the trains |
| **Dispatcher** (what is wise) | asks for the next route in time; planned track first, another one late; lets a train go only if all can still finish; gives waiting trains priority with time; watchdog | page |
| **Plan** (what should happen) | each train's way, tracks and times, clashes moved apart, odd ways listed | build |

Take the idea of the locks from our own switches (`Switch.lock` in `src/trackGraph.js`), which hold one switch per tram. A
railway route needs all its switches and tracks at once.

## Signals

The Czech rules, with sources and 36 rules a program can use: [Czech railway signals](railway-signals.md). What OSM has:

- 819 main or combined signals in the area. At 1,080-1,154 of the day's 6,109 stops there is none before the next switch, so some must
  be generated.
- Measured from OSM's own signals in Prague (metres):

| Signal | n | p10 | Median | p90 |
|---|---:|---:|---:|---:|
| Exit, before a switch where tracks join | 289 | 54 | 75 | 166 |
| Exit, before a switch where tracks part | | 4 | 23 | 131 |
| Entry, before the first switch | 91 | 223 | 367 | 1,130 |
| Block to block on the open line | 149 | 715 | 1,020 | 1,321 |

- **The way they are used changes:** ETCS runs on several lines now. On most of them the light signals stay. hl.n., Smíchov, Vršovice, Vysočany and
  Masarykovo work with light signals today.

## Speeds and wires

| OSM tag | All railway track, 625 km | Used by passenger trains, 321 km |
|---|---:|---:|
| `maxspeed` | 71 % | **99 %** |
| `electrified` | 88 % | **100 %** (81 % has a wire) |
| `railway:etcs` | 77 % | 88 % |
| `railway:track_ref` | 53 % | 54 % |

- The wire is 3 kV DC everywhere in Prague (RINF). 25 kV begins south of Benešov and west of Králův Dvůr.
- Crossovers carry the speed of their switches: 50 km/h (95), 40 (37), 80 (33), 60 (23), 100 (13). 46 have none.
- RINF has a top speed per section between stations. It is a check, not a profile.

## Vehicles

**For the trains that stop often** (S lines, 990 on a weekday):

| Model | Lines | Trains | Track they need in today's tiles |
|---|---|---:|---:|
| **471 CityElefant** | S1, S2, S7, S9 | 479, 48 % | 115 km |
| 847 RegioFox | S3, S6, S8, S88 | 159, 16 % | 63 km |
| both | | 638, 64 % | 140 km |
| 655 Pesa | S49, S61 | 136, 14 % | 52 km |
| 640.2 RegioPanter | S4 | 82, 8 % | 30 km |
| 841, S5 and S34 unknown | S65, S54, S5, S34 | 134, 14 % | |
| All S lines | | 990 | 225 km |

So the CityElefant is the first model and the RegioFox the second. The R lines beside them would be missing, or shown later.

**For all of PID's trains** four types make about 69 %: **471 CityElefant (36 %), 847 RegioFox (13 %), 655 Pesa (10 %), 640.2
RegioPanter (9 %)**. Then 841 (3 %), and locomotives with cars on the R lines. The class 810 that #69 names has just left Prague's
lines. No free model worth using was found for any of the four, so they have to be made. Lengths, masses and powers:
[open data](railway-data.md#7-trains-on-pragues-lines).

## What the game has and lacks

Reusable as it is: `TrackGraph`, `GraphRoute` and `TrackPlace` (two graphs can live side by side, the railway's would be
about 3 MB), the timetable pack, the pattern "near ones simulated, far ones by the timetable", the tile layers.

| Where | Now | Needed |
|---|---|---|
| `src/timetablePack.js:156`, `:199` | skips every mode but trams; keeps only the departure | the mode as a parameter; arrival and "passes" per call |
| `src/cityRuns.js` `Fleet` | 50 km/h, 1 m/s², 20 s at each stop; a depot at both ends; every call is a stop | values from the vehicle's type and the track; trains that enter at the city's border |
| `src/routeMatch.js` | right-hand platforms, one direction per track; drops trips that leave the network | not used for trains: the build's plan instead |
| `src/cityTrams.js` | drives on sight 200 m ahead, brakes at 1 m/s² | not for trains at 120 km/h: they need the locks |
| `src/cityMain.js:79` | one graph, fixed names `data/city.*` | a second set of files |
| `tools/track_graph.py:51`, `tools/di_network.py:1757` | sources and layer of the tram | the railway's |
| `tools/city_tile.py:83`, `:92` | one graph per tile | a railway layer; its ballast replaces the survey's railway area there |
| the tiles' overhead layer | wire over every track | "no wire" and masts of another kind |
| `src/consist.js:38`, `src/tram.js:40` | every car is a T3 | #724 (a type as data), cars of different kinds in one train |
| `docs/architecture.md:135` | "Metro and trains: mostly the meso and macro tiers" | a decision: trains one can ride need the near tier too |

Missing altogether: riding in a vehicle one does not drive (trams have it neither), railway signals, route locks, platforms at
railway height, station announcements, barriers at the 274 level crossings with roads.

**Where the tram's driver would see trains.** Trains a day over the tram tracks (pinned autumn feed, PID's only; since 13 December
about 57 at Vltavská and Florenc too):

| Over the tram | Trains | Over the tram | Trains |
|---|---:|---|---:|
| Hlavní nádraží, north (1202, -313) | 439 | Nádraží Holešovice, north | 109 |
| Balabenka | 372 | Výtoň, Plzeňka, Nuselské schody, Divadlo Na Fidlovačce | 106 |
| Otakarova | 316 | Výstaviště | 84 |
| Nádraží Zahradní Město | 191 | Nádraží Holešovice, south | 77 |
| U Kříže | 112 | Nádraží Braník, Černý kůň | 67, 57 |

## Stages

In the order of the maintainer's answer 5: the track is drawn before a train runs on it.

| Stage | What | Needs | Done when |
|---|---|---|---|
| **1 Railway graph** | OSM's network as the graph, DI's heights and finer position on it, speed, wire, track and platform numbers; the repair of heights; closed track marked | the renewed sources | every train of a day finds a way; every main track of OSM is in it; no height over 1 m off without a reason in the log |
| **2 The first stretch drawn** | ballast, sleepers, rails and switches from the tunnel over Výtoň to Smíchov, on its bridges | 1 | pictures against the orthophoto; tile bytes and frame time before and after |
| **3 The plan of the day** | tool: each train's way, its platform and line tracks; clashes moved apart; passing times by the speeds; the list of odd ways | 1 | no odd way without a reason; no clash over 30 s |
| **4 Trains as traffic to see** | one CityElefant model; S7 by the timetable, only where its track is drawn; then the RegioFox | 2, 3; the mode in the pack's reader | from Výtoň's stop S7 is seen at its times all day; no train on bare ground; frame time and first download before and after |
| **5 More track** | the east arm to Hostivař (S9), then hl.n. and the lines by their number of trains | 2-4, #1018, #1152 | the S lines' 225 km in today's tiles |
| **6 A passenger in the train** | boarding at a platform | 4 and the passenger issue | |
| **7 Signals and the controller** | simple signals that show the block behind a train first; route locks, delays and a watchdog later | 3 | a day without a jam on three seeds of delays; no two trains on one piece of track |
| 8 The rest | a train to drive (#724), long-distance trains, freight, the whole city's tiles (#1367) | | |

- **Why OSM's graph first:** the trial ran on it as it is. The tram's own way (DI into a network) puts railway switches 10-14 m
  from their tips and needs a new reader. OSM and DI lie 0.13 m apart (median), so the finer position can come later.
- **The ground is ready for the track.** In the open the terrain lies 0.2 m under the rails. On bridges the
  city's 3D models are there for 16.5 of the 20.6 km that trains use, with their top 0.26 m under the rail (median; 94 % within -0.3 to
  +0.8 m). Without a model are above all the new viaduct at Bubny and Výstaviště (2.2 km).

### The first stretch

**From the south end of the Vinohrady tunnels over the Nusle valley and the Výtoň bridge to Smíchov.**

| | West arm: tunnel - Výtoň - Smíchov | East arm: tunnel - Vršovice - Hostivař |
|---|---:|---:|
| Track that S7 and S9 use, in today's tiles | **10.6 km** | 21.7 km |
| Of it within 200 m of the tram | **10.3 km** | 6.9 km |
| Switches | 28 | 49 |
| On bridges | 1.2 km | 0.7 km |
| Open track whose height is over 0.3 m off the ground's | **1.5 %** | 3.0 % |
| All track beside, main and sidings | 16 km | 119 km |
| Trains a day | 124 (81 S7, 43 R) | 143 S9 at each stop |
| The tram passes under or beside it at | Výtoň, Plzeňka, Nuselské schody, Fidlovačka | Otakarova, Nádraží Zahradní Město |

- **A tunnel is a good end.** Trains come out of the dark and need no hl.n. behind it, which is the hardest place of all.
- One line and one model fill it: S7 with the CityElefant.
- At the other end, past Smíchov, the track has to go on to the edge of the tiles (S7 runs on to Radotín), or the train ends its way in
  Smíchov station out of sight. To be looked at on pictures.
- The east arm has more wrong heights (Vršovice's throat, and [Eden and Zahradní Město](railways.md#heights)) and the big yard at Vršovice. It comes second.

## New ideas

1. **Ride in trams first.** The same "passenger in a vehicle I do not drive" works at once for hundreds of trams, and #1450 asks for a
   sightseeing ride. Trains then only add a place to board.
2. **Trains bring the crowds.** The timetable knows when a train arrives at Smíchov. Passengers at the tram stops by stations could come in waves after it.
3. **The dispatcher as a game.** The second layer of the controller is what a signaller does. A panel of hl.n. would need no 3D at all.
4. **Real delays.** The public real-time feed has trains (11 of them at 00:59 on 23 December, no key needed). A few weeks of it would
   give the usual delay per line and hour, better than an invented one.
5. **Train spotting for free.** The build can say when a train passes over the tram at Výtoň. The tram's sound of a train on the
   bridge would do much with little.
6. **Names of signals as addresses.** A Czech signal's name says its direction and track. With them the timetable's points in the throat become a
   check of the way a train was given.
7. **Heights from the station list.** SR70's 106 points could guard the railway's heights in a test, once its terms are known.

## Questions for the maintainer

1. **Is the west arm (tunnel - Výtoň - Smíchov) the right first stretch, with the CityElefant as the first model?** Recommended: yes.
2. **When is the tram's half of the trial built?** The street survey of November comes with the next full rebuild (#63, decided). Recommended: DI, OSM and
   PID's feed in the same rebuild, tried one night before in a worktree of its own with nothing published.

## Not verified

- The controller's trial (jams, delays) was not run again with the real tracks. It used guessed tracks, one autumn day and guessed vehicle chains. Its percentages compare rules. They do not
  predict the game.
- The numbers of the first join are from 35 % of the national timetable, those of the trial from all of it. Its monthly changes were not read.
- Where trains stand between trips, their length on a given day, and which vehicle runs on 28 % of the trains.
- The dwell and the acceleration of each type: no open source found.
- The cost of drawing: frame time, tile bytes.
- Level crossings: only counted.
