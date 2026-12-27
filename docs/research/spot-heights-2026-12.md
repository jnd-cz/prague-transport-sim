# The built ground against the survey's spot heights (23 December 2026, #63)

**The streets fit: half of the roads' spots are within 3.5 cm of our ground and half of the sidewalks' within 5.2
cm.** Some 555 places on street surfaces are more than 20 cm off, 190 of them by the tracks.

Set 1 of the regional technical map has heights measured on the ground, also in the middle of roads and sidewalks. The
build does not read them, so they check it independently. The 20 districts we hold have 504,292 of them at ground
level; 211,982 lie over 1 m from any line the build reads, and 189,103 of those lie on built ground.

Measured with `python -P -E tools/spot_heights.py --packages DIR` (2 minutes) on the published ground at `6e184641`
and the packages of 2026-11-30 (GeoPackage, 205 MB, kept outside `raw/` and not in the snapshot).

## How near the ground is

| Surface | Spots | Built less spot, median | Distance, median | 9 in 10 within | Over 20 cm |
|---|---:|---:|---:|---:|---:|
| road | 27,962 | -0.3 cm | 3.5 cm | 13.5 cm | 4.1 % |
| sidewalk | 29,593 | -0.9 cm | 5.2 cm | 15.7 cm | 6.1 % |
| tram area | 7,707 | -3.7 cm | 4.6 cm | 18.4 cm | 4.9 % |
| platform | 618 | +2.1 cm | 5.4 cm | 23.6 cm | 13.8 % |
| other paving | 5,100 | 0.0 cm | 5.2 cm | 34.3 cm | 17.5 % |
| parking | 1,468 | +1.3 cm | 5.3 cm | 37.4 cm | 14.0 % |
| green | 12,434 | +3.7 cm | 12.4 cm | 60.9 cm | 33.4 % |
| terrain away from the streets | 100,912 | +4.0 cm | 13.4 cm | 60.0 cm | 36.7 % |

Within 25 m of a track the roads are at 2.2 cm and the sidewalks at 5.2 cm (medians). The terrain is a coarse mesh on
purpose, so its differences are no fault.

## Where it is wrong

A place counts where our ground is over 20 cm off and the city's lidar has the spot's height to 8 cm: two sources
against ours. That is 1,112 spots on street surfaces, 665 of them too low. The ones to look at first:

| Place | From a track | Spots | Our ground | Surface |
|---|---:|---:|---:|---|
| Rašínovo nábřeží by Výtoň (-761, -2259) | 9 m | 8 | **-2.36 m** | sidewalk |
| Vozovna Střešovice (-2176, 1069) | on it | 29 | -0.22 m | the depot's paving |
| Na Pankráci by Pankrác (709, -4011) | on it | 11 | -0.25 m | tram area, sidewalk |
| Nádražní by Lihovar (-1404, -3844) | 2 m | 4 | -0.40 m | paving, sidewalk |
| Evropská by Divoká Šárka (-6851, 1524) | 14 m | 5 | -0.33 m | sidewalk |
| Vlastina by Sídliště Na Dědině (-7868, 1390) | 21 m | 11 | -0.33 m | sidewalk |
| Svatovítská by Prašný most (-1646, 1114) | 7 m | 5 | +0.32 m | road, sidewalk |
| Nádraží Hostivař (7707, -4851) | on it | 12 | +0.28 m | platform |
| Vinohradské hřbitovy (4026, -1632) | on it | 9 | +0.24 m | platform |
| Vinohradská tržnice (1378, -1364) | 6 m | 13 | +0.22 m | sidewalk, road |
| nábřeží Ludvíka Svobody (569, 592) | 60 m | 14 | -0.42 m | cycle path |
| Oldřichova by Ostrčilovo náměstí (-86, -2434) | 55 m | 14 | -0.39 m | sidewalk |
| Křižovnické náměstí (-549, -62) | 37 m | 10 | -0.31 m | sidewalk |
| Dvořákovo nábřeží (-286, 500) | 62 m | 15 | -0.23 m | sidewalk |

- **Výtoň** is a fault of the mesh: the sidewalk's triangles along the embankment take their outer corner from the
  quay below (188.4 m instead of 192.4 m), so the sidewalk's edge falls 4 m.
- The others were not looked into. The full list comes from the tool (`--json`).

## What to keep in mind

- **On a rail the difference is not a fault.** At Krejcárek (3939, 348) and Dědina (-8530, 1474) the spots lie 0.7 m
  from the track's axis, on the rail, and our bed is 0.2 m under it. This also pulls the tram areas' median down.
- The spots are of November, the build's survey of October (three districts: November). The lidar is of 2023.
- Where several surfaces lie over each other, the spot is compared with the nearest in height, which favours the
  build.
- Only ground level is compared, no decks.
