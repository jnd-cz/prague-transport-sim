# Trains on Prague's railway: timetable, tracks, control (2026-12-23, #65, #69)

What it takes to have passenger trains in the game, first as traffic one can ride, later as something to drive. It was
measured on a trial: every train of one day matched to the tracks, then run with several rules of control. Nothing of the trial
is in the game or in the build. The tracks themselves: [railways](railways.md).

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
| Smallest useful first step? | Trains by the timetable on their tracks, seen from trams, and one can ride in them. No controller, no new driving physics ([stages](#stages)) |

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

**The licence is the open point.** Nobody states one for the national timetable or for the SR70 list. See
[the questions](#questions-for-the-maintainer).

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

Four types make about 69 % of PID's trains: **471 CityElefant (36 %), 847 RegioFox (13 %), 655 Pesa (10 %), 640.2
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

Each stage is useful by itself. The first two need no drawing of tracks, and nothing of the tram changes.

| Stage | What | Needs | Done when |
|---|---|---|---|
| **1 Railway graph** | OSM's network as the graph, DI's heights and finer position on it, speed, wire, track and platform numbers; the repair of heights; closed track marked | the renewed sources | every train of a day finds a way; every main track of OSM is in it; no height over 1 m off without a reason in the log |
| **2 Plan of the day** | tool: each train's way, its platform and line tracks; clashes moved apart; passing times by the speeds; the list of odd ways and impossible runs | 1; terms of the national timetable (else the planner) | no odd way without a reason; no clash over 30 s |
| **3 Trains to see and ride** | boxes in the right colours and lengths, then simple models, by the timetable on their tracks; boarding at a platform, a seat, the outside view | 2; the mode in the pack's reader | one can ride S9 from hl.n. to Hostivař on time; frame time and first download before and after |
| **4 The track drawn** | ballast, sleepers and rails in today's tiles; then decks, tunnels, wire | 1; #1018, #1152; a rebuild batch | #65's own acceptance |
| **5 Signals and the controller** | route locks, aspects, delays, watchdog | 2 | a day without a jam on three seeds of delays; no two trains on one piece of track |
| **6 A train to drive** | a type, its traction and brakes, the driver's safety systems, the cab | 5, #724 | |
| 7 The rest | the whole city's tiles, platforms' furniture, crossings with barriers, long-distance trains, freight | #1367 | |

- **Why OSM's graph first:** the trial ran on it as it is. The tram's own way (DI into a network) puts railway switches 10-14 m
  from their tips and needs a new reader. OSM and DI lie 0.13 m apart (median), so the finer position can come later.
- **Stage 3 before stage 4 is possible:** the ground is ready for it. In the open the terrain lies 0.2 m under the rails. On bridges the
  city's 3D models are there for 16.5 of the 20.6 km that trains use, with their top 0.26 m under the rail (median; 94 % within -0.3 to
  +0.8 m). Without a model are above all the new viaduct at Bubny and Výstaviště (2.2 km), then short bits elsewhere: trains
  would hang in the air there until decks are built.
- **Smallest playable network:** stages 1 to 3, inside today's tiles: 218 of the 334 km that trains use. Beyond them there is only the
  coarse far ground until #1367.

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
7. **Heights from the station list.** SR70's 106 points could guard the railway's heights in a test.

## Questions for the maintainer

1. **Will you ask Správa železnic (or the Ministry of Transport) for one sentence of terms** for the national timetable files (CZPTTCIS)
   and the SR70 list? Recommended: yes. They give the real track of every train, and no text on their pages forbids or allows it. Until then the planner of stage 2 is the fallback.
2. **May the whole year's file be fetched for research** (`JR2027.ZIP`, 24.3 MB, `portal.cisjr.cz`)? Recommended: yes, kept outside `raw/`.
   It would show whether the real tracks are free of clashes.
3. **Which renewal?** Recommended: one snapshot with DI of all 57 districts, OSM and the PID feed from the same weeks after 13 December.
4. **Long-distance trains that PID lacks:** recommended to add them with the national timetable, not before.
5. **Is the order right:** trains by the timetable to see and ride (stages 1-3) before drawn track and signals? Recommended: yes.
6. **May riding in trams as a passenger be its own issue, first?** Recommended: yes, it is small and useful now.

## Not verified

- The controller's trial used guessed tracks, one autumn day and guessed vehicle chains. Its percentages compare rules. They do not
  predict the game.
- 65 % of the national timetable's files were not read. All its numbers here are from the other 35 %.
- Where trains stand between trips, their length on a given day, and which vehicle runs on 28 % of the trains.
- The dwell and the acceleration of each type: no open source found.
- The cost of drawing: frame time, tile bytes.
- Level crossings: only counted.
