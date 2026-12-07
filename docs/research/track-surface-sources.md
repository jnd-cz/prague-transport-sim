# What a track is laid in: the three sources put together (2026-12-07, #1100)

For the track styles (#574, #591). Three sources say something of a track's surface. Each was measured on every
5 m of the city's track graph (345.6 km, graph and styles as on main `7669b271`):

| source | what it can tell | what it cannot |
|---|---|---|
| IPR's network scheme, state at 2025-12-31 (`tools/ipr_track_scheme.py`, #1095) | the class of every track outside the depots: asphalt, setts, BKV panels, precast, pavers, grass, open, unpaved; and where the rails are 49E1 | where a class ends, nearer than about 50 m |
| the rails over the lidar's ground (`tools/track_styles.py` `ballast_runs`, #591) | open track against everything else, to a few metres along the track | grass from paved (both lie level with the rail heads); anything where the height is the lidar's own, on a deck, or on track built after the flight |
| the maintainer's marks and answers, the grassed-track list, the survey's green (`data/truth.json`, `track_styles.py`) | what they name | the rest: 190 km is `panels` because nothing says otherwise |

## A gap in the scheme's reader, closed

The reader skipped a thin black line as "a year's figure". It is open track on 49E1 rails: 228 straight pieces on
the two pages, 45.7 km of the graph (Hlušičkova – Motol, Zahradní Město – Hostivař, the Modřany line, Hotel Golf –
Kotlářka). With it the scheme names a class on **320 km** of the graph (285 before). The 25 km left are the depots,
the yards and the central workshops, which the scheme does not draw.

## The lidar confirms the scheme's open track

A check neither the scheme nor the marks had a part in (`ipr_track_scheme.py --calibrate`, `over_lidar`): the rails'
height over the lidar's ground, where a survey gave the height (DI or the archive) and the two are within 1 m,
312 km.

| the scheme's class | km | median, m | 0.10 m and more |
|---|---|---|---|
| open | 60.2 | 0.18 | 78 % |
| asphalt | 106.4 | 0.01 | 5 % |
| setts | 62.4 | 0.01 | 9 % |
| grass | 33.7 | 0.00 | 9 % |
| BKV panels | 20.7 | 0.00 | 6 % |
| pavers | 5.4 | 0.02 | 13 % |
| infill panels | 3.7 | 0.01 | 5 % |
| unpaved | 2.8 | 0.04 | 26 % |
| not named | 15.4 | 0.02 | 10 % |

- **Open track is told apart cleanly.** Before the thin black was read, the "not named" row stood at 0.15 m and
  61 %: the lidar had already said that the scheme's blank stretches were open track.
- **Grass is not.** A grassed track lies level with its rails, as a paved one. Only the list, the survey's green and
  the scheme know it.
- **The other way round:** of the 48.8 km the styles lay as ballast from the lidar, the scheme says open on 39.1 km
  (80 %), paved on 8.3 km and grass on 0.3 km.

## What the game draws against what the scheme says (km)

Rows: our style and where it came from (`data/city.styles.json`). Columns: the scheme.

| ours | BKV, precast, infill | setts | asphalt, concrete | pavers | grass | open, unpaved | not named | all |
|---|---|---|---|---|---|---|---|---|
| panels, the default | 22.4 | 37.0 | 80.5 | 2.8 | 6.5 | 20.2 | 20.9 | 190.2 |
| ballast, the lidar | 1.0 | 3.2 | 3.8 | 0.3 | 0.3 | 39.4 | 0.7 | 48.8 |
| embedded, a junction | 3.6 | 17.5 | 18.5 | 0.4 | 0.3 | 2.6 | 2.8 | 45.8 |
| grass, the list | 0.1 | 3.2 | 5.6 | 1.5 | 21.9 | 1.7 | 0.4 | 34.5 |
| embedded, a crossing's hole | 0.3 | 1.5 | 2.4 | 0.6 | 3.0 | 1.5 | 0.1 | 9.4 |
| the maintainer's marks and answers | 2.5 | 2.9 | 1.7 | 0.0 | 4.0 | 3.7 | 0.0 | 14.7 |
| grass, the survey | 0.1 | 0.0 | 0.3 | 0.0 | 0.0 | 0.8 | 0.1 | 1.3 |

(Setts at a junction by the answers, 0.8 km, all setts in the scheme, is left out.)

- **The default is right on 22 km of 190.** By the scheme, a track with no fact or rule is asphalt (80 km), setts
  (37 km), open track (20 km), then panels (22 km). Drawn by the scheme, the city has 30 km of panels where the game
  now draws 192, and 66 km of setts where it draws 1.
- **A junction is setts as often as asphalt** (17.5 against 18.5 km). The maintainer's seven junction answers say
  setts at six.
- **Open track the lidar rule cannot see, 17.9 km of the default.** The longest: Černý kůň – Belárie (835 m; the
  height there is the lidar's own), the Hlubočepy viaduct and the Trojský bridge (decks, 13-19 m over the lidar's
  ground), Dědina – Ciolkovského (the rails 0.62 m over the lidar: not the track's ground), Říčanova – Břevnovský
  klášter (level with the lidar, 290 m on each track: one of the two is wrong there, #876's stretch).
- **The grassed-track list against the scheme:** grass on 21.9 of its 34.5 km, paved on 10.4 km, 5.5 km of it in 63 runs of
  60 m and more (Bořislavka – Na Pískách 155 m, Bohemians 125 m, Sídliště Petřiny – Petřiny 145 m as setts). The list's
  stretches run from stop to stop; the scheme draws a stop's and a crossing's paving inside them.

## How near the scheme's borders are

Where the scheme changes between open track and a paved class on an edge with a survey's heights (109 changes), the
lidar changes on the same edge at 95. The distance between the two: a quarter within 15 m, **half within 45 m**,
three quarters within 125 m; 46 % within 30 m. So the scheme gives the class and the lidar, a crossing's hole or a
junction's end gives the border.

## Where they part, looked at on the orthophoto

17 places from the longest disagreeing runs, each a 90 m picture of IPR's leaf-off flight of April 2026
(`tools/place_picture.py --at=x,y --half 45 --no-edges --no-platforms`), read by eye:

| the two sources | places looked at | right |
|---|---|---|
| the list says grass, the scheme paved, in mid-stretch | Bořislavka – Na Pískách (−3721, 1787), Hadovka (−2922, 1780), Sídliště Petřiny – Petřiny (−5614, 787), Zborov (5309, −1874), Limuzská (5723, −1889) | the list, 5 of 5: a green band between the kerbs |
| the same at a structure | Bohemians (1942, −2654, the bridge over the Botič), Kubánské náměstí (3686, −2550, the loop) | the scheme, 2 of 2: paved; under the railway bridge at Otakarova (1169, −2538) the track is hidden |
| the lidar says open, the scheme paved | Vozovna Vokovice – Nad Džbánem (−6099, 1531), Sídliště Hloubětín – Lehovec (9077, 927), Zahradní Město (5761, −3892), Hostivařská – Nádraží Hostivař (7442, −4922), Střelničná – Kyselova (3483, 3873) | the lidar, 5 of 5: sleepers in ballast |
| no fact, the scheme says open, the lidar level | Říčanova – Břevnovský klášter (−4707, 99), Ládví – Štěpničná (4348, 3871) | the scheme, 2 of 2: sleepers in ballast, drawn as panels today |
| no fact, the scheme says grass | Invalidovna (3367, 768), Hradčanská (−920, 1271) | the scheme, 2 of 2: grass, drawn as panels today |

So a source that looked at the place (the list, the lidar) wins over the scheme, and the scheme wins over the
default. Where the scheme paves the list's grass on Evropská it draws asphalt with 49E1: perhaps the cover the
green was laid on. At the two places of the fourth row our rails lie level with the lidar's ballast, where open
track stands 0.18 m over it: the heights there are suspect (noted on #732).

**The same over the graph:** the scheme says open track, a survey gave the height, and the rails lie within 0.07 m
of the lidar's ground on 10.7 km, 2.3 km of it in 15 runs of 100 m and more. Beside the two above: Trojská (edges
1375 and 1389, 220 and 120 m), Kavalírka (236 and 248, 190 m each), Lihovar (546 and 541, 150 and 130 m), Smíchovské
nádraží (541 and 546, 120 m each), Obora Hvězda (19, 125 m), Říčanova (202, 105 m). Not looked at on the orthophoto:
each is either a height to check or the scheme's border lying off.

## The rails

The scheme also draws where the rails are 49E1 (flat-bottom, on sleepers or in grass) and not grooved: **79 km** of
the graph (open track 45.7 km, grass 26.1, asphalt 6.0, the rest 1.2). Nothing in the build knows a track's rail
profile yet; it is what the rail's model and the rolling sound would read.

## What this gives the styles (#574, #591)

A rule order that the numbers support, to be tried on the styles' own checks:

1. The maintainer's marks and answers, as now.
2. Open track from the lidar where a survey gave the height, as now; elsewhere from the scheme (17.9 km).
3. Grass from the list and the survey, as now, and kept where the scheme paves it in mid-stretch (the list was
   right at 5 of 5); the scheme's grass where neither has it (6.5 km; right at 2 of 2). On a bridge and round a loop
   the scheme's paving cuts the list's stretch (right at 2 of 2).
4. The paved class from the scheme in place of `panels` (140 km), and at junctions in place of `embedded` where it
   says setts (17.5 km).
5. Depots and yards keep the default (25 km).
6. A border between open and paved track moves to the lidar's change within 60 m of the scheme's.

Open against paved moves the bed's height (`railAboveDeck`), so the change is a rebuild of every line; asphalt,
setts and panels stand the same height over the bed. A style for concrete pavers (5.6 km) does not exist yet.

**Applied in #1112** (the maintainer's word, 2026-12-07), with what the rule's own run showed: the default falls
from 190.1 to 33.5 km; the scheme's open track is laid on 12.0 km, not 17.9 (none on a bridge or in a tunnel: a bare
slab on Trojský most; none in a piece under 60 m beside the lidar's own border), its grass on 1.1 km, not 6.5 (most
of the rest lies in the platforms' holes of the list's grass, where the scheme draws grass through the stop); rule 3's
"the scheme's paving cuts the list's stretch on a bridge and round a loop" was not taken: the list wins everywhere,
and those places are cards (#1114).

## Not done

- No rule was changed and nothing was rebuilt.
- The orthophoto was read by eye at 17 places only; a greenness measure along every track would settle grass against paved everywhere, and needs the flight's tiles for 346 km of track.
- The lists of runs come from a scratch script over the tool's output; the tables above are repeated by
  `ipr_track_scheme.py --calibrate`.
