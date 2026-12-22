# Prague's railways in the sources we have (2026-12-22, #65)

**In the tram's districts the railway's tracks are nearly all here, with heights, and mostly within a few decimetres of
OSM.** The 20 pinned DI packages hold 532.9 km of railway track axes. They cover 98 % of OSM's main-line track in those
districts and 99.8 % of its sidings. The trouble is **old data**: 43.6 km of DI's track is not in OSM, much of it lifted
at Smíchov and Bubny, and about 20 km stands twice. Every point has a height, but on 3.7 % of the open track it is over
1 m off.

- **For the whole city** 17 more packages are needed, 5.2 MB ([the list](#what-is-missing)).
- **The tram's reader takes the railway almost as it is:** one record of no length stops it, and it puts most switches
  10-14 m from their tip ([switches](#switches)).
- **Nothing blocks the examination. Building waits only for the roadmap's order**; tunnels, decks and tiles are needed
  by its later stages ([what blocks](#what-blocks-it)).

Sources: DI set 7 of 20 districts (16 at 2026-10-31, 4 at 2026-09-30, JVF 1.4.3) and the OSM extract of 2026-11-04,
both of snapshot `2026-12-18a`; IPR's 1 m terrain and surface; the built city graph `dc3f5662` and its heights. Package
sizes: the provider's index, read 2026-12-22. "Tool" marks numbers that `python -P -E tools/railway_report.py` prints
again. The rest came from scratch scripts on the same inputs. The geometry was also looked at on IPR's 2026 orthophoto:
Vršovice's throat, Výtoň, Lihovar, Smíchov, Bubny and Zahradní Město.

## What the packages hold

| Tracks (tool) | Records | km |
|---|---:|---:|
| As they stand in the 20 packages | 3,957 | 639.0 |
| Each once (a record is repeated whole in every district it touches) | 3,813 | 532.9 |
| Without the earlier copies the tram's reader finds (193) | 3,617 | 494.8 |
| Still there twice after it (a stretch of 40 m or more within 1 m of another) | | 19.9 |

| District | Records | km | District | Records | km |
|---|---:|---:|---|---:|---:|
| Praha 10 | 751 | 107.1 | Praha 6 | 99 | 30.3 |
| Praha 9 | 575 | 95.4 | Praha 3 | 147 | 23.7 |
| Praha 4 | 665 | 95.3 | Praha 15 | 100 | 18.7 |
| Praha 5 | 466 | 66.9 | Praha 12 | 43 | 9.0 |
| Praha 14 | 113 | 59.1 | Zličín | 33 | 8.5 |
| Praha 8 | 268 | 42.7 | Slivenec | 1 | 5.6 |
| Praha 7 | 304 | 38.0 | Praha 1 | 32 | 3.2 |
| Praha 2 | 359 | 32.5 | Praha 13 | 1 | 3.1 |

Praha 17, Libuš, Troja and Štěrboholy have none. The kilometres count whole records, also past the district's border.

- **Types:** one layer, `OsaKolejeZeleznicniTrate`, for main track, sidings and yards alike. Nothing says which is
  which: a record has its line section or track number as text (`1704`, `ONJ kolej č. 505`), never "main" or "siding".
- **Two editors:** 2,825 records (411 km) came in one import of 2025-02-07 and 531 (65 km) are the depot tracks south of
  Vršovice (ONJ) and others by a second editor. The rest, about 57 km, was surveyed again in 2026, mostly accuracy
  class 2 or 3 where the import has 9.
- **Beside it:** 317 metro track records (171.9 km, `OsaKolejeSpecialniDrahy`, with heights), 15 railway crossings
  (`ZeleznicniPrejezd`), bridge outlines.

## Against OSM

OSM's `railway=rail`, km, and how much has no DI track within 3 m (tool). Where both have the track they lie 0.13 m
apart (median, p90 0.56 m).

| OSM's kind | 20 pinned districts | not in DI | Game's tiles | not in DI | Whole city | not in DI |
|---|---:|---:|---:|---:|---:|---:|
| main | 228.8 | 4.3 | 223.0 | 13.0 | 335.6 | 91.9 |
| branch | 28.7 | 0.8 | 25.3 | 0.8 | 33.1 | 3.0 |
| siding | 57.0 | 0.1 | 53.6 | 0.1 | 77.2 | 19.3 |
| yard | 84.2 | 11.8 | 83.6 | 12.9 | 103.3 | 30.8 |
| spur | 31.7 | **27.2** | 29.6 | 25.6 | 52.4 | 48.0 |
| crossover, industrial | 18.2 | 0.2 | 18.0 | 0.5 | 23.3 | 5.0 |
| **all** | **449.0** | **44.4** | **433.3** | **52.9** | **625.1** | **198.1** |

**Missing in the pinned districts:**

- **Private sidings** (27.2 km of spurs), hardly any of which DI has: Malešice (9.6 km), Zličín (7.5 km), the container
  terminal at Uhříněves (3.8 km), Michle (1.9 km), west of Řepy (1.2 km). OSM is the only source for them.
- **Metro depots** (4.8 km of the yards): DI has them in the metro's layer.
- **New main track:** the second track over Branický most and east of it (2.9 km), the new line on its viaduct at Bubny
  (0.7 km).

**In DI, not in OSM as a railway in use: 43.6 km** (tool). OSM has 14.2 km of it as disused, 11.1 km as under
construction or proposed, 3.2 km as abandoned and 19.4 km as nothing at all (a track can be near two kinds). Two places
make up most of the last: **Smíchov** (8.9 km) and **Bubny** (8.2 km). On the 2026 orthophoto both are building sites:
DI draws the old yards' tracks across bare earth and a new station's roof.

| Station (OSM km within a circle of) | OSM | not in DI | DI |
|---|---:|---:|---:|
| Hlavní nádraží (600 m) | 18.9 | 0.3 | 21.5 |
| Masarykovo nádraží (450 m) | 11.7 | 1.2 | 13.9 |
| Vršovice with ONJ (1,300 m) | 57.7 | 2.8 | 54.8 |
| Libeň (900 m) | 34.9 | 0.3 | 34.5 |
| Holešovice (700 m) | 10.8 | 1.0 | 12.1 |
| Krč (900 m) | 11.5 | 1.0 | 11.2 |
| Zahradní Město (900 m) | 14.8 | 0.0 | 15.8 |
| Smíchov (700 m) | 4.8 | 0.1 | **25.7** |
| Bubny (500 m) | 4.8 | 1.0 | **12.2** |
| Malešice (900 m) | 17.6 | **9.8** | 7.8 |

**Bridges:** 21 of 23.1 km in the pinned districts are in DI. **Tunnels:** 14.3 km of track in the city, all but 0.4 km in
DI: both Vítkov tunnels of Nové spojení (5.3 km), the Vinohrady tunnels (6.6 km), Bílá skála (0.7 km). Of the
Chuchle tunnel's 0.4 km, 0.2 km is missing.

## Heights

Every point has a height, none is 0 (the trams' DI has zeros). Against IPR's rasters, every 5 m:

| Where | Median | p10 to p90 |
|---|---:|---|
| Open track, over the terrain (tool) | +0.19 m | -0.05 to +0.25 |
| - the same, surveyed again in 2026 (class 2) | +0.21 m | +0.16 to +0.25 |
| - ONJ | -0.05 m | -0.14 to +0.10 |
| Bridges, over the surface model | +0.06 m | the low end is what stands over the track |
| Tunnels, over the terrain | -32 m | -49 to -12 |

So the height is most likely the **top of rail** (a rail and a sleeper's top over the ballast the lidar sees), and
ONJ's most likely the sleeper's or the ballast's. Neither is stated in the data.

**Wrong heights:** 16.7 of 451.5 km of open track lie over 1 m from that median (tool).

- **One height for a whole station:** Zahradní Město's tracks are 222.71 m throughout, 4-6 m under the ground. In all, 404
  records (16.9 km) have a single height. Most are level yards and right, 29 % of their length is over 1 m off.
- **Long records at another level:** near Krejcárek 550 m at 5.3 m under, Braník 665 m at 3.6 m under, west of Smíchov
  505 m at 5.4 m over.
- **Spikes:** 180 vertices of 62 records step by over 0.5 m, up to 43 m. Ends that meet in plan differ by over 0.5 m at
  80 of 2,742 joints, up to 45.6 m.
- **The level flag is no help:** 92 % of the samples on bridges say level 0, the ground.

IPR's terrain finds these in the open. On bridges the surface model does, in tunnels only the record's own slope.

## Where railways meet the tram's world

**27 places where a railway crosses tram tracks, none of them level** (tool). At 18 the railway passes over, at 8 under, at
Teplárna Michle both. The height is DI's railway less our solved top of tram rail:

| Railway over | m | Railway over | m | Railway under | m |
|---|---:|---|---:|---|---:|
| Výstaviště | 4.8 | Černý kůň | 6.7 | Náměstí Míru (tunnel) | 28-30 |
| Nádraží Holešovice, south | 4.9 | U Kříže | 6.7-7.1 | Hlubočepy | 18 |
| Plzeňka | 5.2-7.0 | Vltavská | 7.0 | Krejcárek, two places | 9-17 |
| **Výtoň** | **5.3** | Nádraží Holešovice, north | 7.1-7.7 | Muzeum (tunnel) | 11-12 |
| Nuselské schody | 5.3-5.7 | Nádraží Zahradní Město | 7.2-7.7 | Lihovar | 8.5-8.8 |
| Otakarova, two places | 5.5 and 7.4 | Balabenka, two levels | 7.4-14.7 | Depo Hostivař | 8.1 |
| Divadlo Na Fidlovačce | 5.9-6.6 | Florenc | 8.7 | Prašný most | 6.9 |
| Hlavní nádraží | 6.6-7.6 | Nádraží Braník | 14.8 | | |

Teplárna Michle has the railway 7.7 m under and 7.3 m over. Plynárna Michle reads 0.4-8.7 m over: one record there has
the street's height. **Výtoň's 5.3 m is the top `docs/knowledge.md` has from the bridge itself**, so DI's railway heights
and our tram's fit there without a correction.

- **Within sight of the tram:** OSM has 27.3 km of railway within 50 m of tram track, 67.0 km within 100 m and 143.4 km
  within 200 m. Side by side at street level (12 m) it runs only 128 m by Hlubočepy. The long neighbours are at Lihovar,
  Ostrčilovo náměstí and Nádraží Modřany.
- **Roads** (places in the city, OSM): railway over a road 113, road over a railway 48, railway tunnel under a road 23,
  road tunnel under a railway 18, level 99.
- **Level crossings:** 274 of roads (55 of them on main and branch lines) and 230 of footways. DI has 15, 13
  of them within 2 m of one of OSM's.
- **Platforms:** 125 beside railway track in OSM, 52 stations and halts, 16 of them outside the pinned districts.
- **One link to the tram:** OSM joins the railway to the tram's track at Sídliště Řepy, the only node they share.

## What the tram's tools make of it

| Step | Result |
|---|---|
| `di_tracks.Source` | Runs as it is, 6 s: 1,977 chains, 1,068 forks |
| `di_network.Network` | **Stops** on one record 0 m long after its ends are joined (`1000424516833`, on the Negrelli viaduct by Vltavská). Without that edge it runs, 146 s |
| The graph | 1,961 nodes, 2,250 edges, 489 km. 474 km hang together in one piece, 50 of the 61 pieces are under 100 m |
| `track_graph.graph` | Writes it in today's format: 0.65 MB, 0.19 MB packed (the tram's 1.64 MB). Nothing in the format has to change |

### Switches

At 819 tips DI draws a switch as **two whole records from the tip** to its end, 27 or 33 m long most often (a slip counts
at each end). The branch mostly has one vertex in the middle: straight to the switch's centre, then straight on at its
full angle. The tram's rule takes a branch lying within 3 cm of the track for a copy of it and forks where it leaves,
which here is near the centre, not the tip. So 593 of 1,068 forks lie over 1 m from any record's end (trams: 11 of 993),
14 m from OSM's switch. Over all forks the branch leaves with a kink of 4° (median; trams 0.9°). OSM's switches lie
2.5 m from the nearest record end.

Some records (Vršovice's throat) draw the branch as a real curve with a vertex every 10 m. There DI lies on the
orthophoto's sleepers and most tips 1 m from OSM's.

**What a railway reader needs:** the fork at the record's end, and a curve through the two straights. Their lengths give
its radius: 16.6 m each side of the centre at 1:9 is 300 m.

### What else differs from tram track

| | Railway | Tram |
|---|---|---|
| Share of track under 50 m radius | 0 % | 7.1 % |
| Under 190 m, under 300 m | 1.0 %, 6.6 % | 14.5 %, 18.8 % |
| Neighbouring tracks apart (median) | 4.25 m (some switch legs in it) | 3.13 m |
| Surface | ballast with sleepers nearly everywhere (not measured) | five styles |
| Wire | 415 km of OSM's 625 at 3 kV, 134 km with none, 73 km untagged | 600 V everywhere |

- **Ballast** exists as a style; sleepers are not drawn yet (the maintainer's pick from #15, in #65).
- **Masts and portals:** `raw/dtmpoints/rail.json` has the archive's points within 60 m of the railway, and
  `tools/dsm_bars.py` found 757 portals on the surface model.
- **The wire's height, cant, sleeper types and platform heights** are in no source looked at here.
- **What a railway edge should say beyond the tram's:** in use or lifted, wire or none, main or siding (all three from
  OSM), and whose height it has. By the [city data model](../decisions/2026-11-29-city-data-model.md) (§5) it is a second
  graph file. Loading it after the first screen keeps the first download as it is.

## What is missing

Seventeen districts with a railway have no pinned package. JVF, state 2026-11-30 (tool, `--index`):

| District | Code | OSM km | not in DI | in the tiles | Bytes |
|---|---|---:|---:|---:|---:|
| Praha 16 | 539601 | 25.8 | 25.8 | | 457,470 |
| Běchovice | 538060 | 22.2 | 22.2 | | 232,081 |
| Praha 22 | 538931 | 20.3 | 19.6 | | 242,129 |
| **Velká Chuchle** | 547115 | 17.4 | 12.2 | **14.6** | 202,355 |
| Praha 20 | 538213 | 15.3 | 12.2 | | 781,275 |
| Čakovice | 547310 | 13.4 | 13.4 | | 333,472 |
| Dolní Počernice | 538175 | 12.2 | 4.9 | | 301,787 |
| Klánovice | 538302 | 11.3 | 11.3 | | 250,683 |
| **Dolní Měcholupy** | 547379 | 11.1 | 8.5 | **9.0** | 123,703 |
| Kolovraty | 538361 | 6.4 | 6.4 | | 232,978 |
| Řeporyje | 539635 | 4.7 | 3.0 | 0.1 | 128,574 |
| Satalice | 538736 | 4.4 | 3.9 | | 150,963 |
| Praha 21 | 538949 | 4.2 | 4.2 | | 311,834 |
| Praha 19 | 547344 | 2.9 | 2.9 | | 328,730 |
| Praha 18 | 547417 | 2.0 | 2.0 | | 455,024 |
| Zbraslav | 539864 | 1.6 | 1.2 | | 398,603 |
| Suchdol | 547271 | 1.0 | 0.0 | | 276,349 |
| **17 packages** | | **176.1** | **153.7** | **23.7** | **5,208,010** |

- The other 20 districts not held have no railway in OSM (3.2 MB). The 20 held would be 24.9 MB at the same state.
- The packages' terms: as the held ones ([track source decision](../decisions/2026-10-27-track-source.md)). Formats: #63.
- **Before they go into `raw/dtm-di/`:** `dtmp_tracks.py` and `dtm_di.py` refuse a package whose tram layer is empty,
  which a district without trams may have. That check has to know which districts have trams.
- **#1367's trial** read DI of all 57 districts from copies that are not pinned. They were not used here.

## What blocks it

**The examination: nothing.** One limit: for the 17 districts it knows only OSM's side.

**Building:** #65 has no blocked-by link. The roadmap's order holds it (W4 after the tram city, label `after-beta`). What
each part needs:

| Issue | Needed for | Blocks |
|---|---|---|
| [#63](https://github.com/jnd-cz/prague-transport-sim/issues/63) | the refresh to one state, which also moves tram tracks | nothing: the railway can be read from the packages as they are |
| [#13](https://github.com/jnd-cz/prague-transport-sim/issues/13), [#1018](https://github.com/jnd-cz/prague-transport-sim/issues/1018) | bridge decks under the railway's rails (18 of the 27 crossings) | stage 2 on bridges |
| [#1152](https://github.com/jnd-cz/prague-transport-sim/issues/1152) | tunnels by rule, the railway's own profile | the 14.3 km in tunnels |
| [#720](https://github.com/jnd-cz/prague-transport-sim/issues/720), [#1145](https://github.com/jnd-cz/prague-transport-sim/issues/1145) | the page drawing from the tiles alone | nothing: a railway layer goes into the tiles from the start |
| [#1367](https://github.com/jnd-cz/prague-transport-sim/issues/1367) | tiles beyond the tram's | the 192 km outside today's tiles |
| [#14](https://github.com/jnd-cz/prague-transport-sim/issues/14), [#277](https://github.com/jnd-cz/prague-transport-sim/issues/277) | masts, portals, signals | stage 5 |
| [#71](https://github.com/jnd-cz/prague-transport-sim/issues/71) | the tram's wire under the railway's bridges | nothing: it gains the heights above |

[#69](https://github.com/jnd-cz/prague-transport-sim/issues/69) (trains) waits for this issue's graph, not the other way.

## The plan

| Stage | What | Needs | Done when |
|---|---|---|---|
| 1 Graph | the railway layer read beside the tram's: switches from their tips, copies and lifted track left out, OSM where DI has none, wrong heights bridged | question 1 to 3 | every OSM main track in the packages' area is in the graph or listed, no height over 1 m off unexplained |
| 2 Pilot | Výtoň's bridge, Vršovice's throat and Lihovar built as places: ballast, sleepers, switches | #13 and #1018 for the bridge | pictures against the orthophoto, the maintainer's look |
| 3 Today's tiles | 433 km as a tile layer, tunnels last | #1152 for tunnels, a rebuild batch | the tile bytes and frame time before and after |
| 4 Whole city | the other 192 km | #1367 | as stage 3 |
| 5 Around the track | masts, portals and wire, platforms, level crossings | #14, #277 | |
| 6 Trains | #69 | stage 3 | |

Stage 1 touches no drawing and no tram file. Drawing costs are not measured: 433 km is more track than the tram's 365 km.

## Questions for the user

1. **May the 17 packages be fetched, 5.2 MB (JVF, 2026-11-30)?** Recommended: yes, when stage 1 starts. The 20 held ones
   (24.9 MB) stay with #63's refresh, because newer packages move tram tracks. With only Velká Chuchle, Dolní Měcholupy
   and Řeporyje (0.45 MB) today's tiles would be complete.
2. **May OSM decide which track is still there?** Recommended: DI track with no `railway=rail` within 3 m is left out, and
   track OSM has and DI does not is drawn from OSM. This drops the old yards at Smíchov and Bubny.
3. **Do private sidings belong in it?** Recommended: yes from OSM where within 200 m of a tram track, the rest with stage 4.
