# Prague's railway tracks in the sources we have (2026-12-23, #65)

**The regional DTM (DI) has nearly every railway track of Prague, with heights: 98 % of OSM's main track and of its
sidings.** It has two faults, and both can be handled by rule:

- **Old track.** 45 km of DI's track is not in OSM as a railway in use. The dates in the records solve the *doubled* tracks
  completely, but only OSM knows what was *lifted* and what is only *closed for now*.
- **Wrong heights** on 3 % of the open track, nearly all in one import of February 2025. The later surveys are good.

| The maintainer's answers of 2026-12-23 | What came of it |
|---|---|
| 1. Newer packages may be fetched for research, not published; all tracks are to be renewed together | [Three month-ends of the whole city compared](#three-states-compared) |
| 2. OSM decides what is still there; try the records' dates too; look into the archive | [Dates](#copies-and-lifted-track), [archive](#the-archive) |
| 3. Any railway track available is welcome | Private sidings come from OSM (46 km that DI lacks) |
| Later that day: renew all sources together, first as a trial; download what is useful from the archive | [The trial](railway-operation.md#the-trial-with-renewed-sources); [the archive](#the-archive) adds only sidings |

How trains can run on it: [railway operation](railway-operation.md). Beside it: [Czech signals](railway-signals.md),
[open data](railway-data.md), [simulators and dispatcher games](railway-simulators.md).

**Sources.** DI set 7 of all 57 districts at 2026-11-30 (33.4 MB, fetched from the state's DMVS service for this research
only, kept outside `raw/`); the 20 pinned packages of snapshot `2026-12-18a` (2026-09-30 and 10-31); the OSM extract of
2026-11-04; IPR's 1 m terrain; the city graph `dc3f5662` with its heights. "Tool" marks numbers that
`python -P -E tools/railway_report.py` prints for the pinned packages, or with `--raw DIR` for a folder of others. The rest
came from scratch scripts on the same inputs.

## What the packages hold

| Tracks | Pinned, 20 districts | November, 57 districts |
|---|---:|---:|
| Records, each once (tool) | 3,813, 532.9 km | 4,967, 733.2 km |
| Without the earlier copies the tram's reader finds (tool) | 494.8 km | 658.4 km |
| Still there twice after it (tool) | 19.9 km | 33.4 km |
| **The later entry of two copies only, inside the city (tool)** | | **564.8 km, none twice** |
| Districts with railway records | 16 | 33 |

- **Types:** one layer, `OsaKolejeZeleznicniTrate`, for main track, sidings and yards alike. Nothing says which is
  which: a record has its line section or track number as text (`1704`, `ONJ kolej č. 505`), never "main" or "siding".
- **Three entries** (tool, whole city, records as they are):

| Entered | What | Records | km | Off by over 1 m in the open | Joints within it, with a step over 0.3 m |
|---|---|---:|---:|---:|---:|
| 2024-10 | the depot tracks south of Vršovice (ONJ) | 531 | 64.7 | 0.4 of 64.6 km | 896, 0 |
| **2025-02** | **one import of the whole network** | 3,441 | 557.7 | **18.1 of 505.2 km** | 4,922, **184** |
| 2026-03 to 10 | surveyed again, accuracy class 2 or 3 | 995 | 110.8 | 0.9 of 106.1 km | 1,028, 0 |

- **Beside it:** 317 metro track records (171.9 km, `OsaKolejeSpecialniDrahy`, with heights), 15 railway crossings
  (`ZeleznicniPrejezd`), bridge outlines.

### Three states compared

The DMVS service keeps three month-ends (30 September, 31 October, 30 November). By the records' numbers and points:

| | Railway | Tram |
|---|---|---|
| Pinned packages against November, same districts | **the same 3,813 records** | 23 came, 27 gone, 2 moved: 0.3 km |
| September to October | 20 came, 1 moved | 2,465 came, 1,276 gone (the known re-entry) |
| October to November | 15 gone: 61.3 km at the city's edge, 12 of them whole-line records of the old import | the 0.3 km above |

- **The tram's changes are small and local:** the junction at **Staroměstská** (-395, 205) was entered again on
  2026-11-09, now with heights instead of zeros; two records at **Želivského** (3531, -1460) moved; scraps in Praha 2 and 3.
  An earlier version of this note said that newer packages move the tram tracks. For November that is wrong.
- **So renewing all sources together is cheap for the tracks:** the November packages would change the tram in two places.
- The October file on DMVS was made again in the new format (JVF 1.5.0.2). Our reader takes both.
- **New layer `TechnologickyPortalLinie`:** 979 records of the railway's owner, entered 2026-11-19 (Velká Chuchle 317,
  Praha 10 294, Praha 2 85). 52 lie across the tracks like portals, 552 are the size of a point, some with a foot and a top
  about 9 m apart, like masts. Other things are mixed in. It is worth a look for #277 and #14.

## Against OSM

OSM's `railway=rail`, km, and how much has no DI track within 3 m (tool, November). Where both have the track they lie
0.13 m apart (median, p90 0.56 m, pinned packages).

| OSM's kind | City | not in DI | Game's tiles | not in DI |
|---|---:|---:|---:|---:|
| main | 335.6 | 5.1 | 223.0 | 4.3 |
| branch | 33.1 | 0.8 | 25.3 | 0.8 |
| siding | 77.2 | 1.2 | 53.6 | 0.1 |
| yard | 103.3 | 18.7 | 83.6 | 12.9 |
| spur | 52.4 | **46.1** | 29.6 | 25.6 |
| crossover, industrial | 23.3 | 0.9 | 18.0 | 0.2 |
| **all** | **625.1** | **72.8** | **433.3** | **43.8** |

**Only in OSM:**

- **Private sidings** (46 km of spurs): Malešice, Zličín, the container terminal at Uhříněves, Michle, west of Řepy.
- **Metro depots** (4.8 km of the yards): DI has them in the metro's layer.
- **New main track:** the second track over Branický most and east of it (2.9 km), the new line on its viaduct at Bubny
  (0.7 km).

**On the track that passenger trains use** (333.6 km, [matched](railway-operation.md#matching-trains-to-the-track)) DI
lacks 5.4 km, and 4.3 km of it is over 1 m off in height. 20.6 km is on bridges, 13.1 km in tunnels, 218.4 km inside
today's tiles, 80.2 km within 200 m of a tram track.

**Bridges:** 21 of 23.1 km in the pinned districts are in DI. **Tunnels:** 14.3 km of track in the city, all but 0.4 km in
DI: both Vítkov tunnels of Nové spojení (5.3 km), the Vinohrady tunnels (6.6 km), Bílá skála (0.7 km). Of the
Chuchle tunnel's 0.4 km, 0.2 km is missing.

## Copies and lifted track

**Doubled track: the dates solve it.** `DatumVkladu` says when a record was entered. Two rules were tried on the whole city:

| Rule | km left | Still twice | Not in OSM |
|---|---:|---:|---:|
| None | 704.5 | 97.4 | 45.4 |
| An older record is cut where a newer one lies within 0.5 m | 600.9 | 5.0 | 45.1 |
| **The same within 1 m; on one day of entry the later survey year, then the higher number** (tool, `newest`) | **564.8** | **0.0** | 40.7 |

- It works because the new surveys stand *beside* the old records, which nobody removed.
- **Its price:** the leg of a switch loses its first metres too, where it is within 1 m of the main track. A graph builder must
  join the leg again at the switch.

**Lifted track: the dates cannot find it.** Nobody enters "this track is gone". The survey year is only a hint: of the
import's track surveyed in the 1950s 81 % is not in OSM, of the 1960s 25 %, of the 1970s to 1990s 8-14 %, since 2010 1 % (274 km
have no year). By place, not in OSM: Smíchov 23.9 km, Bubny 7.8, Masarykovo 3.4, by Korytná 1.0, by Kubánské náměstí 1.0.

**OSM's word needs care too.** In the pinned districts OSM knows 14.2 km of these tracks as `disused`, 11.1 km as
`construction` or `proposed`, 3.2 km as `abandoned`, and 19.4 km not at all (a track can be near two kinds). "Disused" is not
"lifted": **our extract of 2026-11-04 has the Negrelli viaduct as `disused` and Masarykovo's new tracks 3 to 9 as `construction`,
and since 13 December 57 trains a day run there.** So the rule should be:

| OSM says | The track is |
|---|---|
| `rail` | there and in use |
| `disused`, `construction` | kept, marked closed; opened when the timetable runs trains over it |
| `abandoned`, `razed`, `proposed` or nothing, and DI's record is of the old import | lifted, left out and listed |

And it is why the sources should be renewed together: OSM, DI and the timetable have to be from the same weeks. OSM of 2026-12-22 has the viaduct
and the tracks in use again: 5.9 km went from `disused` to `rail`, 1.8 km from `construction`.

### The archive

The older city map (DTMP, state June 2024) has railway axes too. Its server came back on 2026-12-23 at 21:13, and the four layers were
fetched for this research (3.9 MB, kept outside `raw/`). **It is not needed as a source:** it adds nothing under the tracks that trains use.

| Code | What | Features | km |
|---|---|---:|---:|
| 51100 | railway axes | 4,252 | 259.7 |
| 55018 | private sidings, axes | 102 | 4.4 |
| 55015 | metro on the surface, axes | 514 | 15.3 |
| 51805 | private sidings, other lines | 19 | 0.3 |

- **Where DI has no track.** OSM has 73.7 km of track in use that DI lacks. The archive has 27.5 km of it: 21.2 km of sidings and spurs, 6.0 km in
  yards. Of the 5.2 km that trains use and DI lacks it has 0.04 km.
- **Its position is good** (0.18 m from OSM there, 0.05 m from DI elsewhere, medians). **Its heights are worse than DI's.** On open track 25 % of the archive's
  heights are over 0.3 m off beside DI's import of 2025-02, DI's own 3 %. The archive's 110 km marked `JDM` lie 0.3 m low and scatter; its as-built surveys (`DSP`)
  of 1992, 2012 and 2015 are mostly good.
- **As a witness for DI's wrong heights:** it lies beside 3.5 km of DI's open track that is over 1 m off. On 2.5 km the archive agrees with the terrain within 1 m,
  so DI is wrong there (Balabenka, Jinonice, Malešice). At Libeň both say 6.2 m over the terrain on 0.3 km, so there it is likely the terrain, or a structure
  OSM does not name.
- For the sidings the terrain plus 0.2 m gives nearly the same: the archive's heights there lie from 0.23 m under to 0.28 m over the ground (90 % of them).

## Heights

Every point has a height, none is 0. On 524 km of open track after the date rule, against IPR's 1 m terrain every 5 m:

| | |
|---|---|
| Median over the terrain | +0.20 m (p5 -0.10, p95 +0.30): most likely the **top of rail** |
| Over 0.3 m from that | 39.3 km |
| Over 1 m | 15.5 km |
| Over 5 m | 6.1 km |
| Of 331.5 km of main and branch track in use, over 1 m | 5.9 km |
| Slope at 50, 90, 95, 99 % of the length | 3.2, 11.5, 14.9, 23.0 ‰; 3.6 km steeper than 30 ‰ |

**An independent check agrees with DI.** The infrastructure manager's list of points (SR70) has a height for 106 places in the
city. DI's track is +0.01 m from it (median), and 101 of 105 are within 0.5 m. The four others are DI's known faults, for example
Praha-Strašnice: SR70 228.97 m, DI 222.71 m.

### The least accurate batches

| Batch | How bad | How to know it |
|---|---|---|
| **The import of 2025-02** | 14.1 of its 362 km over 1 m off; **every height step at a joint in the city is in it** | `DatumVkladu` 2025-02 |
| - its records with one single height | 3.7 of 7.8 km off | all points equal over a long record |
| - its surveys of 1989 and 1992 | 1.9 of 5.7 km off | `RokGeodetickehoPorizeni` |
| ONJ, 2024-10 | even, but **0.25 m lower as a whole**: likely the sleeper or the ballast, not the rail | `DatumVkladu` 2024-10 |
| The surveys of 2026 | about 1 % off | good as they are |

| Most misleading places | km over 1 m off | Typical error |
|---|---:|---|
| Bubny | 4.4 | partly the terrain's fault: it is older than the new viaduct |
| Eden and Zahradní Město (Korytná) | 3.5 | **-6.2 m**, one height for the whole station |
| Libeň | 0.9 | |
| Balabenka (Odlehlá) | 0.8 | -4.4 m |
| Jinonice (Pod Šmukýřkou) | 0.6 | +4.8 m |
| Masarykovo (Pernerova) | 0.5 | +6.6 m |
| Horní Počernice (Lukavecká) | 0.5 | +1.2 m |
| Vítkov | 0.3 | +4.2 m |
| Rokytka | 0.3 | -2.1 m |

- **The level flag is no help:** 92 % of the samples on bridges say level 0, the ground.
- **In tunnels** there is no second source. Only the record's own slope and SR70's points at both ends can check it.

**A repair rule (idea, not built):** trust 2026 and ONJ (+0.25 m). In the import, drop points where the height is over 1 m off
the terrain in the open, or where a joint steps by over 0.3 m, and bridge the gap between trusted points with a slope limit of
25-30 ‰. Pin the result to SR70 where a point is near. Log every bridged stretch.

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

## What it takes to build it

**The railway's bridges are mostly in the game already:** IPR's 3D models stand under 16.5 of the 20.6 km of bridge track that trains
use, their top 0.26 m under DI's rail (median). The rest is above all the new viaduct at Bubny and Výstaviště (2.2 km), which is
younger than the models.

| Issue | Needed for | Blocks |
|---|---|---|
| [#63](https://github.com/jnd-cz/prague-transport-sim/issues/63) | the refresh to one state | nothing: the railway can be read from the packages as they are |
| [#13](https://github.com/jnd-cz/prague-transport-sim/issues/13), [#1018](https://github.com/jnd-cz/prague-transport-sim/issues/1018) | bridge decks that carry the drawn track, and bridges without a model | the drawing on bridges |
| [#1152](https://github.com/jnd-cz/prague-transport-sim/issues/1152) | tunnels by rule, the railway's own profile | the 14.3 km in tunnels |
| [#1367](https://github.com/jnd-cz/prague-transport-sim/issues/1367) | tiles beyond the tram's | the 192 km outside today's tiles |
| [#14](https://github.com/jnd-cz/prague-transport-sim/issues/14), [#277](https://github.com/jnd-cz/prague-transport-sim/issues/277) | masts, portals, signals | the last stage |

- **The whole city needs all 57 packages** of one month-end: 33.4 MB at 2026-11-30 for set 7. That is for the common refresh.
- **Before they go into `raw/dtm-di/`:** `dtmp_tracks.py` and `dtm_di.py` refuse a package whose tram layer is empty,
  which a district without trams may have. That check has to know which districts have trams.
- **Drawing costs are not measured:** 433 km inside today's tiles is more track than the tram's 365 km.
- The stages for track and trains together are in [railway operation](railway-operation.md#stages).
