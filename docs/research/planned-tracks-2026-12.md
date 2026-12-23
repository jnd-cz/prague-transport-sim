# Tram lines being built, their stops, and the plans after them (December 2026, #1499)

Five tram lines are being built in Prague and are due to open between June 2027 and the end of 2028. This note says what open data
knows of their tracks, stops and heights, how sure each stop's place is, and what could be drawn of the plans after
them. Asked for by the maintainer on 2026-12-23. The work is #1499.

**In short.**

- **The track** of all five is known: OpenStreetMap (OSM) draws every track, and the axis in the city's plan agrees
  with it to 0.2-0.8 m (median) on four of the five. Only Václavské náměstí has to come from OSM alone.
- **The stops**: there are 22, new, moved or rebuilt. OSM has a place for 17 of them and platforms for 8. ROPID's book
  of 2025 has them all on its maps. Read from there, a stop lies 1-52 m from OSM's, half of them within 14 m.
- **The heights** can come from today's ground. Under the new tracks it is even, and at Strahov its climb and its top
  come close to the ones ROPID states.
- **The survey** (DI, the technical map's transport layer) has none of it yet, except 80 m of double track between the
  museums. The November edition adds nothing.
- **Of the later plans** about 27 km run along streets of today that a tram can climb, so they could be drawn on the
  heights we have.

## The sources

| Source | What it gives | What it lacks | Licence |
|---|---|---|---|
| IPR, Metropolitan Plan, transport lines (`MPP_CUR_MPP_600_DI_TRASY_L`, `kapitola` = 622) | 64 lines of 50 named projects: 72.6 km planned or being built (`stav` 2), 25.7 km of land reserve (`stav` 3) | one axis for a double track, no heights, no stops, no switches | CC BY 4.0 |
| OSM (our pinned extract of 2026-11-04) | each track, some platforms and stops, planned opening dates | nothing says what it was drawn from; no stops for Strahov or on Václavské náměstí | ODbL |
| ROPID, [Nové tramvajové tratě](https://pid.cz/wp-content/uploads/system/TT2026-28/kniha_tram150t_web.pdf) (2025, 52 pages) | a map of each of the five lines with its stops, their names, the side a platform is on, lengths, tracks, the lines that will run | platform lengths; the maps are small | CC BY 4.0 |
| ROPID, [line development 2022-2032](https://pid.cz/rozvoj-linek-2022-2032/) | the same for later lines, among them [Bohnice](https://pid.cz/wp-content/uploads/system/LV2022-32/LV2022-32_B03.pdf), [Suchdol](https://pid.cz/wp-content/uploads/system/LV2022-32/LV2022-32_B13.pdf) and [Motol-Vypich](https://pid.cz/wp-content/uploads/system/LV2022-32/LV2022-32_B15.pdf) | maps of 2021, known stops lie 7-78 m off on them | CC BY 4.0 |
| Today's bus stops (PID's timetable) | the stops that keep their name and place | only where a bus stops there now | CC BY 4.0 |

**How exact the plan's axis is.**

- On lines in service it lies 0.11 m (median, 0.66 m at the 90th percentile) from the middle of our surveyed track
  pairs, at 12,305 points.
- Dvorecký most is in it to 0.01 m, so there it was most likely copied from the finished track. It says nothing of how
  well the plan foresees a line.
- Against the middle of OSM's pair on the lines being built:

| Line | Median | 90th percentile | Distance between OSM's tracks |
|---|---:|---:|---:|
| Malešice | 0.3 m | 0.5 m | 5.0 m |
| Nové Dvory, the double track | 0.2 m | 0.3 m | 4.0 m |
| Jarov, the double track | 0.5 m | 2.4 m | 3.1 m |
| Strahov | 0.8 m | 4.0 m | 5.6 m |
| Jarov, the single track | 5.5 m | 11.1 m | |
| Nové Dvory, the one-way loop | 2.9 m | 13.4 m | |
| Václavské náměstí | 9.5 m | 9.8 m | |

- OSM may have been drawn from the same documents, so this is agreement and not proof.
- On Václavské náměstí the plan has one axis up the middle of the square. The tracks are laid in the two carriageways.

**Ask for it in WGS 84.** The server's own S-JTSK output (`outSR=5514`) is shifted by (+6.05, +7.64) m, about 10 m.
With `outSR=4326` and `tools/geo.py` `Frame().xy(lat, lon)` it is right.

## The five lines

Dates are the newest stated, most of them from October 2026. ROPID's book of 2025 has earlier ones. Construction dates
move.

| Line | Length | Building since | Opening | Trams |
|---|---:|---|---|---|
| Václavské náměstí and Muzeum | 0.75 km | May 2024 | [end of June 2027](https://www.expats.cz/czech-news/article/rails-return-wenceslas-square-tram-tracks-reconnect-after-46-years) | 6, 14, 29, later 13 |
| Jarov (Olšanská-Habrová) | 1.95 km | 29 August 2026 | [end of August 2027](https://www.newstream.cz/zpravy-z-firem/praha-rozjizdi-tramvajovy-boom-nove-trate-zamiri-na-jarov-strahov-i-do-malesic), or [autumn 2027](https://www.praha3.cz/aktualne-z-trojky/zpravy/case:detailPdf/itemId:842390/cgId:15623) | 5, only trams with a cab at each end; perhaps 11 at first |
| Malešice (Počernická) | 2.2 km | summer 2025 | trial at the end of 2027, or [finished at the start of 2028](https://www.newstream.cz/zpravy-z-firem/praha-stavi-tramvaj-za-1-26-miliardy-na-nove-dvory-dorazi-driv-nez-metro-na-libus) | 15, 16, night 91 |
| Strahov (Malovanka-Strahov) | 1.3 km | [5 October 2026](https://zpravy.kurzy.cz/878560-v-praze-se-stavi-pet-tramvajovych-trati-soucasne-nove-koleje-miri-na-strahov-i-nove-dvory/) | [trial in the middle of 2028](https://www.echo24.cz/a/HAUKq/zpravy-domov-praha-zacne-stavet-tramvajovou-trat-na-strahov) | 28, 29 |
| Nové Dvory (Libuš-Nové Dvory) | 2.0 km | 7 October 2026 | [trial at the end of 2028](https://zpravy.kurzy.cz/877524-praha-12-zahajeni-vystavby-tramvajove-trati-z-libuse-na-nove-dvory/) | 17, night 92 |

The part between Vinohradská, Muzeum and I. P. Pavlova is finished, and lines 11 and 13
[have run there again](https://www.newstream.cz/zpravy-z-firem/obrazem-praha-obnovi-tramvajove-spojeni-pres-muzeum-linky-11-a-13-se-vrati-drive)
since September 2026. Its stops by Škrétova replaced the old Muzeum.

## The stops

![Each stop being built on the orthophoto of April 2026](../reviews/1499/stops-being-built.jpg)

Places are x, y in metres in the city frame (`tools/geo.py`), one for each direction. On the Jarov line OSM's points
are where the front stops, at the platforms' ends. Elsewhere OSM does not say whether a point is the front or the
middle. A place from ROPID's map is the point of the track beside its dot. How sure a place is:

- **A**: OSM has the track, the platform and the stop, and ROPID's map has it within 40 m.
- **B**: OSM has the track and the stop but no platform. Its length and edge are open.
- **C**: only ROPID's map, moved onto OSM's track. Good to about 20-50 m along it.

### Václavské náměstí

| Stop | Place | Platform | Sure |
|---|---|---|---|
| Václavské náměstí, towards Muzeum | (293, -661) | right of the track, at the sidewalk | C |
| Václavské náměstí, towards Jindřišská | (308, -648) | right of the track, at the sidewalk | C |
| Muzeum by the statue, towards Vinohradská | (456, -901) | right of the track, at the sidewalk | C |
| Muzeum by the statue, towards Jindřišská | (471, -888) | right of the track, at the sidewalk | C |
| Muzeum between the museums | (655, -993), (603, -957) | OSM's stops have no name | B |

- Trams will not always stop between the museums. ROPID ties it to the signals at the junctions beside it.
- The tracks of the upper square were joined in October 2026. The wire and some of the surface were missing.

### Jarov

| Stop | Name in ROPID's book | Place | Platform in OSM | Sure |
|---|---|---|---|---|
| Nový Žižkov | the same | (3573, -766), (3504, -769) | two of 70 m | A |
| Bernasova | Nákladová | (3932, -737), (3863, -739) | two of 70 m | A |
| Třebešín | Malešická | (4403, -807), (4338, -797) | two of 67 m | A |
| Vackov | Nad Kapličkou | (4739, -764), (4674, -778) | two of 67 m | A |
| Habrová | the same | (5079, -679), (5046, -687) | one of 35 m, north of the single track, for both directions | A |
| Jarov | the same | (5394, -622), (5393, -614), (5357, -628), (5355, -620) | an island of 40 m between two dead ends | A |

- **Names.** OSM has the newer ones, and an [article of June 2026](https://www.railwaypro.com/wp/prague-begins-construction-of-new-tram-line/)
  uses them too. OSM still calls the first stop Nákladové nádraží Žižkov. ROPID gives the new name Nový Žižkov to all
  stops around the junction.
- **Track.** Double for 1.34 km, then single for about 500 m on the old railway, then the two dead ends (130 m). It
  would be the only single track in regular service in Prague.
- From x = 5000 on, OSM's track lies up to 18 m north of the plan's axis. Which one is right is open. ROPID says that
  Jarov is reached on foot only from the north.
- The line passes under the bridge of K Červenému dvoru, whose deck is 7 m above it today. A new bridge is to be built
  there from February 2027.

### Malešice

| Stop | Today's name | Place | Sure |
|---|---|---|---|
| Hagibor | new | (4360, -1548), (4351, -1552) | B |
| Na Palouku | the same, today 60 m further west | (4739, -1421), (4724, -1418) | B |
| Hostýnská | the same, today 90-150 m further east | (5084, -1412), (5083, -1408) | B |
| Plaňanská | the same, today 100-140 m further east | (5500, -1382), (5446, -1382) | B |
| Tuchorazská | new | (5809, -1353), (5797, -1349) | B |
| Malešice | Sídliště Malešice | (6093, -1325), (6093, -1320) | B |

- OSM has no platforms here. Buses will share Na Palouku, Plaňanská and Malešice.
- ROPID's map draws Plaňanská's two platforms apart, 83 m from one another. OSM's two points are 54 m apart.
- ROPID's map has Malešice 39 m further east than OSM.
- The tracks are 5 m apart, mostly in grass, in the middle of the street. At Tuchorazská cars were parked there in
  April 2026.
- OSM notes that the first 360 m from Vinohradská are laid.

### Strahov

| Stop | Today's name | Place | Sure |
|---|---|---|---|
| Malovanka | the same, today 100-160 m further west | (-2683, 210), on today's track | C |
| Koleje Strahov | the same | (-2317, -407); the bus stops at (-2315, -431) and (-2339, -484) | C |
| Strahov, arrival | Stadion Strahov | (-2447, -698) | C |
| Strahov, departure | Stadion Strahov | (-2448, -662) | C |

- OSM has the tracks and no stops. Trams go around the terminus loop clockwise, and its platforms are on the inner side,
  by a square for walkers.
- The track joins Bělohorská only towards the centre.
- ROPID speaks of several retaining walls. No source draws them.

### Nové Dvory

| Stop | Place | Platform | Sure |
|---|---|---|---|
| Libuš | (1253, -8938) and by today's platform | two of about 70 m in OSM, in the place of today's two of 34 m | A |
| Přírodní | (1101, -8427), (1109, -8460) | two of 35 m in OSM | A |
| Nové Dvory, arrival | (1065, -7889) | right of the track | C |
| Nové Dvory, departure | (1135, -7872) | right of the track | B |
| Chýnovská | (1085, -8200) or (1134, -8187) | right of the track, one direction only | B |

- After Přírodní the line is a one-way loop of 1.2 km: Novodvorská, Durychova, Libušská, Chýnovská, with a siding at the
  end of Novodvorská.
- In Durychova, OSM has the track in the southern carriageway. The plan has it 13 m further north, at the far edge of
  the median. Which one is right is open.
- For Chýnovská, ROPID's map and OSM are 52 m apart.

## Heights

Neither the plan nor OSM has heights. The ground we build on (IPR's terrain) was sampled every metre along OSM's tracks:

| Line | Ground from-to | Slope over 50 m, 95th percentile | Steepest |
|---|---|---:|---:|
| Jarov | 244.9-258.8 m | 20 ‰ | 38 ‰ |
| Malešice | 230.2-249.2 m | 25 ‰ | 80 ‰, at the building site by Hagibor |
| Strahov | 295.9-329.7 m | 58 ‰ | 63 ‰ |
| Nové Dvory | 293.7-307.2 m | 44 ‰ | 47 ‰ |
| Václavské náměstí | 197.4-211.2 m | 64 ‰ | 66 ‰ |

ROPID gives Strahov 55 ‰ and a top of 330 m. So a track laid on today's ground and smoothed as our other tracks are
comes near to what is being built. It will be wrong where the builders change the ground, and we know of these places:
the pits at Hagibor (1.2 m), the earthworks at the Malešice loop (1-2 m), the retaining walls at Strahov.

## What the game needs

1. **Track.** `tools/osm_tracks.py` takes only `railway=tram` and leaves out track being built (#1037, point 3). The five
   lines need a list of their own, because OSM tags them in four ways: `construction`, `proposed`, `disused` with
   `construction:railway=tram`, and `disused` with a note.
2. **Junctions.** Five places where a new line leaves the old track: Jindřišská, Olšanská with Jana Želivského,
   Vinohradská with Počernická, Bělohorská with Vaníčkova, and Libuš. Switches are to be fitted onto the surveyed track as
   #1037 does it.
3. **Platforms.** Those OSM draws are skipped today, because they are not tagged as in use. The others are a rule or a
   fact in `data/truth.json` (`cityPlatforms`).
4. **The street around.** This is the largest part: lanes, parking and kerbs are today's and lie where the track will
   be. It matters most in Počernická and on Václavské náměstí.
5. **Service.** The timetable has no trams there before the opening. Until then the tracks serve the free ride.
6. **The way back.** When the survey has a line, the survey's track replaces ours and the entry goes.

The five lines touch 25 tiles of 500 m, 10.6 MB of ground and objects files today.

## A mode for the plans after them

The plan has 44 more projects, 88.5 km, a few of them rebuilt loops. They could be offered in the menu as a mode of
their own, "future plans", apart from the city of today. The simplest to draw are those in streets that exist, because
the track can lie on the heights we have. Measured for this: the axis within 12 m of the middle of a street for at
least 90 % of the way, no tunnel, and less than 2 % of the way steeper than 80 ‰, which trams climb in Trojská already
(ROPID's book).

| Line | Length | In the plan |
|---|---:|---|
| Kobylisy-Bohnice | 6.6 km | planned |
| Nádraží Hostivař-Petrovice-Jižní Město | 6.4 km | reserve |
| Vozovna Kobylisy-Zdiby | 3.0 km | planned |
| Vypich-Nemocnice Motol-Motol | 2.8 km | planned |
| Budějovická-Dvorce | 2.8 km | planned |
| Petřiny-Vypich | 1.5 km | reserve |
| Slánská-Sídliště Řepy | 1.5 km | reserve |
| Na Žertvách-Balabenka | 1.1 km | planned |
| Pankrác-Budějovická | 1.0 km | planned |
| the Pod Pekárnami loop | 0.3 km | planned |
| **together** | **27.0 km** | 17.6 km planned, 9.4 km reserve |

- **Vypich-Motol** climbs 91 m from Plzeňská to Bělohorská, with 65 ‰ for about 480 m above the hospital. On
  OSM's tracks it meets the rule. The plan's axis leaves the western ramp at Motol, by up to 38 m, and is over 80 ‰
  there.
- **Four more lines (4.7 km) run in streets too** but are steeper or have a tunnel: Jinonice-Nové Butovice, Kubánské
  náměstí-Vinohradská, Vltavská-Bubenské nábřeží and Partyzánská. They need a designed profile.
- **The other 30 leave the streets** for part of the way, for example Suchdol with its climb out of Sedlec, or the lines
  to Terminál 3 and over the Karlín bridge. There today's ground is not where the track will lie.
- **Stops** are known for Bohnice (Služská, Písečná, Čimický háj, Dunajecká, Haltýře, Bohnice) and Suchdol (nine), from
  ROPID's maps of 2021. The first four of Bohnice are bus stops today, 7-21 m from the axis. Vypich-Motol has Kukulova,
  Nemocnice Motol and Motol, the last with a stop on each ramp. Read from the map they are good to about 20 m. For the
  others a rule would have to place them.
- **Data size.** Tiles are built beforehand, so a second state of a place means a second set of its tiles. It should be
  downloaded only by a player who turns the mode on.
- **What it would look like**: Vypich-Motol on the orthophoto, below.
- The mode would have to say that these are plans. A reserve is land kept free, not a decision to build.

![The planned line Vypich-Motol on the orthophoto of April 2026](../reviews/1499/vypich-motol.jpg)

## What was not checked

- What OSM's track and stops of the lines being built were drawn from.
- The builder's drawings. DPP should have them. We have not asked.
- Signals at the new junctions, switch numbers and speed limits: no source was found.
- The street test counts any mapped street, also a service road, and does not ask whether a tram fits in it.
