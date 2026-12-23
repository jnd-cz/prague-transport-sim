# Open data for Prague's trains: tracks, platforms, codes, speeds, vehicles (2026-12-23, #65)

Read on the web for the [railway operation note](railway-operation.md), which has the measures of OSM and of the join. "Verified" means that I opened the page or the file and saw the fact there.
"Not verified" means that I could not open the primary page, or that only another party says it.
"Computed" means that I counted it in a downloaded sample or in the pinned `PID_GTFS.zip`.

## 1. The short answer

| Question | Answer |
|---|---|
| Does an open source say which **track** a train uses at Praha hl.n.? | **Yes: the national timetable XML (CZPTTCIS).** In my sample all 464 passenger stops at Praha hl.n. have a track. Verified. |
| Does it say the **platform**? | No. The EU register RINF says which platform each track has. Joined, 435 of the 464 stops get a platform. Track 14 (29 stops) has none in RINF. |
| Real example | Train Os 9004 (line S8), timetable from 13 December 2026: Praha-Vršovice **track 9** 06:59–07:00, passes point "Lc105-Lc102" 07:02, arrives Praha hl.n. **track 26** at 07:04:00. RINF: track 26 is at **platform 6**. |
| Does PID GTFS say it? | No. `platform_code` is empty for every train stop in the pinned feed (0 of 803). |
| Can the two be joined? | Yes: same train number; points passed by number (GTFS `T57075` = CZPTT `57075`), stations by name. |
| Licence | CZPTTCIS: **public for non-commercial and commercial use, says the ministry** ([2.6](#26-licence)). RINF: EUPL 1.2 on ERA's own archived copy. |

## 2. National timetable XML (CZPTTCIS)

### 2.1 Files

| Item | Value | Source | State |
|---|---|---|---|
| Folder | one folder per timetable year, only the current year is kept | https://portal.cisjr.cz/pub/draha/celostatni/szdc/ | verified |
| Whole year | `2027/JR2027.ZIP`, 24.3 MB, 13,194 XML files, 452 MB unpacked, dated 4 Dec 2026 | same folder | verified. Section 2 rests on 35 % of the files; the whole file was read on 2026-12-23: 2,358 trains touch Prague, 1,580 on a weekday ([result](railway-operation.md#the-trial-with-renewed-sources)) |
| Changes | monthly folders, for example `2027/2026-12/`, about 8,100 small zip files: new paths `PA_…` and cancellations `cancel_PA_…` | same folder | verified |
| Update rhythm | the year file once, the change files continuously | file dates in the folder | verified |
| Format description | version 1.10, 24 Nov 2026 | https://portal.cisjr.cz/pub/draha/celostatni/szdc/Popis%20DJ%C5%98_CIS_v1_10.pdf | verified |
| Code lists | "KADR Doplněk číselníky" version 1.04, in the same folder. It is marked as an internal paper, yet it is published there | same folder | verified |

### 2.2 What one train holds

| Wanted | Where it is | Remark |
|---|---|---|
| **Track** | `LocationSubsidiaryCode` with `LocationSubsidiaryTypeCode="1"` | This is the **traffic (service) track number**, not the number shown to passengers (description, §5.2). When a train leaves from another track than it came to, the location is repeated. |
| Platform | not there | take it from RINF or OSM |
| Track on the open line | not there | the points in the station throat help, see 2.4 |
| Station | `LocationPrimaryCode`, 5 digits (SR70 without the check digit) and the name | same number as GTFS `T…` stop ids |
| Passed points | all of them, with a time | since version 1.07 |
| Times | `ALA` arrival, `ALD` departure, with `Offset` for days after midnight | steps of half a minute: 53,595 times end in :00, 40,031 in :30 (computed) |
| Why it stops | `TrainActivityType`: 0001 passenger stop, 0002 operational stop, 0030 request stop and others | |
| Line | `CZPassengerServiceNumber`: 1001 = S1 … 1009 = S9, 1061 = S61, 1088 = S88 | list is in the code list document |
| Days | `PlannedCalendar`: a row of bits and a validity period | cancelled days come in separate messages; apply those first |
| Vehicle class | left out on purpose | see section 7 |

Source for the whole table: the format description above. Verified, and checked against the sample.

### 2.3 How complete the track is (computed from the 35 % sample)

| Place | Passenger stops | With a track |
|---|---|---|
| Praha hl.n. | 464 | 464 |
| Praha Masarykovo n. | 250 | 250 |
| Praha-Libeň | 229 | 229 |
| Praha-Vršovice | 166 | 166 |
| Praha-Smíchov | 148 | 148 |
| Praha-Zahradní Město | 132 | 132 |
| Praha-Bubny | 129 | 129 |
| Praha-Běchovice, Vysočany, Hostivař, Eden, Uhříněves, Holešovice, Radotín, Kačerov | each | all |
| Klánovice, Kyje, Dolní Počernice, Podbaba, Sedlec, Rajská zahrada, Kolovraty, Horní Měcholupy, Velká Chuchle | each | **none** |

The places with no track are stops on the open line. There the direction of travel must choose the track.

Tracks that lines use at Praha hl.n. (sample, "a/b" halves joined):

| Line | Stops | Most used tracks |
|---|---|---|
| S9 | 105 | 32 (24), 24 (18), 30 (16), 26 (15), 28 (14), 20 (13) |
| S3 | 28 | 28 (6), 24 (6), 22 (5), 20 (5) |
| S7 | 22 | 9 (14), 7 (5) |
| S2 | 18 | 30 (7), 24 (5) |
| S61 | 16 | 2 (14), 13 (2) |
| R17 | 16 | 22 (15) |
| R9 | 21 | 22 (7), 7 (4), 1 (4) |

So a train has a planned track each day, but a line does not have one fixed track. A rule "line → track" would be wrong for S9.

### 2.4 Which way a train enters the station

The timetable also gives points in the station throat. For Praha hl.n.: 57072 "Lc201,Lc202", 57073 "Lc105-Lc102",
57075 "L601b,L602b" and 58323 "Vítkov". These names are signal names. Together with the station track they fix the route
through the throat closely enough to search for it in the OSM tracks.

### 2.5 More real examples

| Train | Place | Track | Time |
|---|---|---|---|
| 1500 Kutná Hora → Praha | Praha hl.n. | 1b | arrives 05:31 |
| 2519 (S9) Milovice → Benešov | Praha hl.n. | 20 | 07:49–07:51, 10 Mar 2027 |
| 8821 (S7) Beroun → Praha | Praha hl.n. | 9 | 08:38 |
| 9004 (S8) Čerčany → Praha | Krč 8 (operational stop), Kačerov 102, Vršovice 9, hl.n. 26 | | 06:52–07:04 |

### 2.6 Licence

**The terms are stated: the data may be used by anybody, also commercially** (read on 2026-12-23, after the maintainer's hint).

| Where | What it says |
|---|---|
| Ministry of Transport, "Podmínky užití dat CIS JŘ" at the end of https://md.gov.cz/Dokumenty/Verejna-doprava/Jizdni-rady,-kalendare-pro-jizdni-rady,-metodi-(1)/Jizdni-rady-verejne-dopravy | data published through the national timetable system are public for non-commercial and commercial use |
| National register of transport information, https://registr.dopravniinfo.cz/cs/sources/cz-mdcr_NeTEx-timetables-v1.0/ | the ministry's timetables in NeTEx: "No licence - No contract", open data |
| Decree 173/1995, § 54 (4) and § 58a | the railway operator hands the timetable to the system, and it must be published at once for remote access in a form machines can read |
| Act 106/1999, § 5a, § 4c, § 14c | public registers are to be published as open data; the public body gives up its right to the database or licenses it without limits |
| FOSDEM 2026 talk, https://fosdem.org/2026/events/attachments/R3EF8T-czech-transport-data/slides/266999/slides_hmq8mfu.pdf | the railway manager publishes the XML because the law requires it; the NeTEx is a good base with faults |
| National open data catalogue (data.gov.cz) | **not read**: it answered 504 at each try |

- **It is not public domain by default.** Czech law leaves laws, decisions and public registers without copyright (Act 121/2000, § 3), but the
  maker of a database has a right of its own (§ 88-94). Here the owner has stated the terms, so the question does not arise.
- Government Regulation 425/2016 named these timetables as open data (item 5), but it was repealed on 2021-08-26. The act itself has the
  duty now. Do not cite the regulation.
- The register speaks of the NeTEx files, the ministry's page of all data of the system. The XML files we read
  (`/pub/draha/celostatni/szdc/`) are published by the same system on the same portal.
- **The station list (SR70, from 2027-01-15 "číselník DVM") has no terms** on its page. We do not need it: the XML has each station's number and
  name. This is reading, not legal advice.

**Judgement: usable.** Name the Ministry of Transport's timetable system (CIS JŘ) as the source.

## 3. PID GTFS and Golemio

| Item | Value | Source | State |
|---|---|---|---|
| Licence | CC BY 4.0 | https://pid.cz/en/opendata/ | verified |
| File | http://data.pid.cz/PID_GTFS.zip , new each day | https://pid.cz/o-systemu/opendata/ | verified |
| Train routes | 91 routes with `route_type` 2, 5,653 trips; all have a shape and a train number in `trip_short_name` | pinned feed 21 Oct – 3 Nov 2026 | computed |
| `platform_code` | 0 of 803 train stops | same | computed |
| `T…` stops | passed points; the number is SR70 without the check digit | same | computed |
| `block_id` | on 526 trips; joins trips that run on as another line | pid.cz page and feed | verified |
| `vehicle_*.txt` files | only the metro, nothing on trains | same | computed |
| Join test with CZPTTCIS | 1,312 of 3,261 train numbers found in the 35 % sample | two different timetable years | computed. Tested later in one timetable year: 987 of 2,749 numbers of 16 Dec 2026, 95 % of the times the same |

| Golemio | What it says | Key needed | State |
|---|---|---|---|
| `/v2/pid/departureboards` | for trains, `platform_code` is the platform, empty when not known | yes | documentation only: https://api.golemio.cz/pid/docs/openapi/ |
| `/v3` and `/v4/pid/transferboards` | the example value is "2/3", platform and track | yes | documentation only |
| GTFS realtime files, for example https://api.golemio.cz/v2/vehiclepositions/gtfsrt/vehicle_positions.pb | trains are in it, with ids such as `train-2501` | **no** | verified, 11 trains at 00:59 on 23 Dec |

No real departure board answer was read, because that needs a key.

## 4. Správa železnic

| Source | Content | Terms | Judgement |
|---|---|---|---|
| **SR70 list of points**, https://provoz.spravazeleznic.cz/portal/ViewArticle.aspx?oid=34462 , xlsx, 1.2 MB, new edition about monthly. Verified | 4,370 points: 6-digit number, names, type, line km, S-JTSK and WGS84 position, **height above sea level (Bpv)**. Praha hl.n. = 570762, 209.547 m. L601b/L602b 214.337 m, Vítkov 217.184 m | none stated | good check for our heights; ask for terms before using it as input |
| **railML export**, https://provoz.spravazeleznic.cz/portal/ViewArticle.aspx?oid=2276481 , 4 MB zip. Verified | 17,689 tracks with names and lengths, line speed by direction, electric system, mean gradient. No track geometry, no signals, no switches, no platforms | a note in the file forbids use without the owner's consent | **do not use** |
| **GRAPP**, live train positions, https://grapp.spravazeleznic.cz/ . Verified | map of running trains | the footer says that any use of the data without consent breaks copyright law | **do not use** |
| Code list web service, https://provoz.spravazeleznic.cz/kadrws/ciselniky.asmx | points, lines, activity codes | none stated | opens without login; not called |
| Thematic line maps, portal page oid=133 | print maps | only for registered users | not usable |
| Line tables (TTP) | speeds, signal positions by km | – | **not found in public** by search. The Slovak railway does publish its own |
| Network statement (Prohlášení o dráze) and its annexes | probably platform and track lengths | – | **not read**: www.spravazeleznic.cz has a broken certificate chain, all my clients refused it |
| Station schemes (plánky stanic) | – | – | **not verified**, same reason |
| mapy.spravazeleznic.cz | answers with an empty page | – | **not verified** |

## 5. EU register of infrastructure (ERA RINF)

### 5.1 Access and licence

| Item | Value | Source | State |
|---|---|---|---|
| Web | https://rinf.data.era.europa.eu/ | | verified |
| Query service (SPARQL), no login | https://graph.data.era.europa.eu/repositories/rinf-plus | | verified, I ran queries |
| Whole data set | `export-rinfkg.nq.gz`, 580 MB, version 12.0 of 6 Dec 2026 | https://zenodo.org/records/24899606 | page data verified, file not downloaded |
| **Licence on that record** | **EUPL 1.2**, publisher is ERA | same | verified |
| EUPL 1.2 and AGPL | the EU's own table says that EUPL parts may go into a larger AGPL work | https://interoperable-europe.ec.europa.eu/collection/eupl/matrix-eupl-compatible-open-source-licences | verified |
| Older terms of use | public by law, rights stay with the body that sent the data | https://www.era.europa.eu/system/files/2022-11/rinf_terms_of_use_en.pdf | verified |

**Judgement: usable.** The licence and the older terms do not fully agree, so name ERA and Správa železnic as the source.
Small queries are enough; the 580 MB file is not needed for Prague.

### 5.2 Praha hl.n. (`CZ57076`): track to platform. Verified

| Platform | Tracks | Length | | Platform | Tracks | Length |
|---|---|---|---|---|---|---|
| 1 | 9 | 332 m | | 4 | 16, 20 | |
| 1a | 11a, 13a | 101 m, 79 m | | 5 | 22, 24 | |
| 2 | 1, 7 | 418 m (track 7) | | 6 | 26, 28 | |
| 3 | 2, 8 | | | 7 | 30, 32 | 400 m |

- All these platforms are 550 mm high. Track names are the same as in CZPTTCIS (1, 1b, 2, 2b, 7, 7b … 34a).
- RINF gives no platform for the "b" halves (26b and so on) nor for 12 and 14.
- **Assumption, not verified:** "26b" is the other half of the same track at the same platform. With it 435 of 464 stops get
  a platform (246 directly, 189 by this rule). The other 29 stops are on track 14 and 14b. Check both in OSM.

### 5.3 Other Prague stations. Verified

| Station | Track → platform |
|---|---|
| Praha-Libeň | 0, 1 → III; 2 → II (350 m); 6, 10 → I (215 m) |
| Praha-Smíchov | 9 → 1; 1, 7 → 2; 2, 6 → 3; 2, 4 → 3A; 13, 15 → 1A |
| Praha Masarykovo n. | 1 → I; 2, 3 → II; 4, 5 → III; 6, 7 → IV. **Out of date**: the timetable now uses tracks 8 and 9 |

### 5.4 Speed and electric system between Prague stations. Verified by query

| Section | Speed km/h | Electric |
|---|---|---|
| hl.n. – Vítkov / hl.n. – L601b,L602b | 100 / 110 | 3 kV DC |
| hl.n. – Lc105-102 and Lc201,202 | 60 | 3 kV DC |
| Libeň – Kyje – Dolní Počernice – Běchovice | 160 | 3 kV DC |
| Hostivař – Zahradní Město, Uhříněves – Kolovraty | 160 | 3 kV DC |
| Zahradní Město – Eden – Vršovice | 120 | 3 kV DC |
| Kačerov – Krč | 85 | 3 kV DC |
| Krč – Braník – Modřany | 80 | none stated |
| Bubny – Výstaviště | 70 | 3 kV DC |
| Výstaviště – Dejvice – Veleslavín | 70 | none stated |
| Smíchov – Žvahov, Waltrovka – Jinonice – Zličín | 70 | none stated |

These are the top speeds of a section, not a speed profile. RINF also holds minimum curve radius, braking distance and ETCS.
Its gradient field is `+00.0` for most Prague sections, so **do not use it for heights**.

**Is any line near Prague on 25 kV AC?** In RINF 3 kV DC goes as far as Benešov and Beroun / Králův Dvůr. The 25 kV sections
begin south of Benešov (towards Bystřice) and west of Králův Dvůr (towards Zdice). Inside Prague all wires are 3 kV DC.
Verified by query. I found no date for a change of the Prague node.

## 6. OpenStreetMap tagging in Czechia

| Fact | Tag | Source | State |
|---|---|---|---|
| Station track number | `railway:track_ref` on the way | https://wiki.openstreetmap.org/wiki/Key:railway:track_ref | verified |
| **Platform number** | `ref` on `railway=platform`. In Czechia this is the platform number, not the track number as in Germany | https://wiki.openstreetmap.org/wiki/Cs:OpenRailwayMap/Tagging | verified |
| **Track number at the platform** | `ref` on the `public_transport=stop_position` node. The page calls this a Czech special case | same | verified |
| Platform edge | `railway=platform_edge` with `ref`, `height` | https://wiki.openstreetmap.org/wiki/Tag:railway%3Dplatform_edge | verified |
| Kilometre post | `railway=milestone`, `railway:position`, `railway:position:exact` | https://wiki.openstreetmap.org/wiki/OpenRailwayMap/Tagging | verified |
| Switch | `railway=switch`, `railway:switch=default/single_slip/double_slip/…` | same | verified |
| Train control | `railway:etcs`, `railway:ls` (the Czech LS), `railway:pzb` | same | verified |
| Electric | `electrified`, `voltage`, `frequency` | Czech page above | verified |
| Station code | `railway:ref`: SR70 with its check digit (570762 = Praha hl.n.); PID's own id as `ref:PID` | our extract | measured |

The Czech page says that usage, electrification and gauge are nearly complete, and that speed is mapped only in places.
That text is old: in our extract speed is on 99 % of the track passenger trains use.

### 6.1 Signals

| Fact | Value | Source |
|---|---|---|
| Main signal | `railway=signal`, `railway:signal:main=CZ-D1:<name>` or `CZ-D1:yes`, plus `:function`, `:form`, `:height`, `:states`, `railway:signal:direction` | https://wiki.openstreetmap.org/wiki/Cs:Key:railway:signal:main |
| Two prefixes are in use | `CZ-D1:` and `Cs-D1:`; a reader must take both | https://wiki.openstreetmap.org/wiki/Cs:Railway_OSM_vs_ORM and the label page below |
| Legend of signal names | tables of all name patterns | https://wiki.openstreetmap.org/wiki/Cs:Descriptive_labels_for_railway_signals |
| Signs (speed boards and others) | about 60 values, for example `CZ-D1:rychlostnik`, `CZ-D1:konec_nastupiste`, `CZ-D1:misto_zastaveni`. Status: proposed | https://wiki.openstreetmap.org/wiki/Proposal:Czech_Railway_Signalling_(Signs) |

All verified.

**The signal name is a rule we can use.** It says the direction and the track:

| Name | Meaning |
|---|---|
| `L`, `S` | entry signal; L = from the start of the line (odd train numbers), S = from its end (even train numbers) |
| `1 L`, `2 S` | entry signal for line track 1 or 2 |
| `L 5`, `S 5` | exit signal of station track 5 |
| `L 5a` | one of several signals on track 5 |
| `S 3-7` | one exit signal for the group of tracks 3 to 7 |
| `Lc 2`, `Sc 2` | signal inside the station for track 2 |
| `Př L`, `OPř L` | distant signal, repeated distant signal |
| `Se 10` | shunting signal |

So the timetable's track 26 leads to the exit signals `L 26` and `S 26`, and the timetable point "Lc105-Lc102" is a pair of
signals inside the station.

## 7. Trains on Prague's lines

### 7.1 Lines and vehicles, timetable 2026/2027

"Trains" is the count of trips with a stop in Prague on Tuesday 27 October 2026 in the pinned PID feed: 1,315 in all, 765 of
them at Praha hl.n. (computed). Trains outside the PID feed are not counted.

| Vehicle | Lines | Trains | Source for the vehicle | State |
|---|---|---|---|---|
| **471 CityElefant** | S1 122, S2 61, S7 132, S9 143, S22 21 (S22 is now part of S9) | 479 (36 %) | https://pid.cz/prvni-vlak-novem-designu-pid-vyjizdi-paterni-linky/ (2022) and https://pid.cz/zmeny-jizdnich-radu-vlaku-pid-od-13-12-2026/ | S9 and Radotín–Beroun verified for this timetable, S1 and S2 from 2022 |
| **847 RegioFox** | S3 42, S6 60, S8 29, S88 28, R43 8 | 167 (13 %) | https://m.cdprovas.cz/tiskove-centrum/tiskove-zpravy/regiofoxy-pro-pid-jsou-kompletni-denne-najedou-pres-10-000-kilometru | verified; R43 only from Czech Wikipedia |
| **655 Pesa Regio160** (RegioJet) | S49 68, S61 68 | 136 (10 %) | https://www.railvolution.net/news/regiojet-s-class-655-emus-in-commercial-service | verified |
| **640.2 RegioPanter** | S4 82, R41 37 | 119 (9 %) | https://pid.cz/na-stredoceske-trate-miri-prvni-regiopanter-pid/ | verified for the longer trains; short S4 trains may be 471 |
| **841 Stadler RS1** | S65 39, S54 4 | 43 (3 %) | PID page of 13 Dec 2026 | S65 verified, S54 likely |
| Locomotive + cars with a driving car | short S9 trains Praha – Strančice | part of S9 | same PID page | verified |
| Not found | S5 43, S34 30, R9, R10, R16–R21, R24, R26, R42, R44, R45, R49 | 371 (28 %) | – | **not verified**. R9 went to RegioJet in December 2026 |

**Four types cover about 69 % of the trains (901 of 1,315): 471, 847, 655 and 640.2.** With 841 it is 72 %.
A fifth model that helps most is a locomotive with cars, for the R lines.

### 7.2 Data of the types

| Type | Length m | Seats | Mass t | Power kW | Power per tonne (computed) | Top speed km/h | Wire | Source |
|---|---|---|---|---|---|---|---|---|
| 471, 3 cars | 79.2 | 310 | 155.4 | 2,000 (4 × 500) | 12.9 | 140 | 3 kV DC only | Škoda sheet https://dev-admin.skodagroup.com/wp-content/uploads/2024/09/471-CITY-ELEFANT-EN.pdf |
| 640.2, 3 cars | 79.4 | 225 (PID), 234 (others) | 151 | 2,040 | 13.5 | 160 | 3 kV DC and 25 kV | PID page above, https://cs.wikipedia.org/wiki/RegioPanter |
| 655, 3 cars | not verified | up to 231 | not verified | not verified | | not verified | electric | Railvolution above |
| 847, 2 cars | 44.5 | 115 | 92.1 | 750 | 8.1 | 120 | none (diesel) | https://cs.wikipedia.org/wiki/Motorov%C3%A1_jednotka_847 |
| 841, 1 car | 25.5 | 51 + 20 folding | 48.5 | 530 | 10.9 | 120 | none | https://cs.wikipedia.org/wiki/Motorov%C3%A9_vozy_840_a_841 |
| 844, 2 cars | 43.7 | 120 | 84.4 | 780 | 9.2 | 120 | none | https://cs.wikipedia.org/wiki/Motorov%C3%A1_jednotka_844 |
| 814, 2 cars | 28.4 | 84 | 39.6 | 242 | 6.1 | 80 | none | https://cs.wikipedia.org/wiki/Motorov%C3%A1_jednotka_814 |
| 854, 1 car | 24.8 | 48 | 50.3 | 596 | 11.8 | 120 | none | https://cs.wikipedia.org/wiki/Motorov%C3%BD_v%C5%AFz_854 |
| 810, 1 car | 14.0 | 55 | 20 | 155 | 7.8 | 80 | none | https://cs.wikipedia.org/wiki/Motorov%C3%BD_v%C5%AFz_810 |

- **Acceleration and the number of doors were on none of these pages.** Only the door width of the RegioPanter: 1.5 m.
- 471 and 640.2 have an entry height of 550 mm, the same as the platforms at Praha hl.n. (Czech Wikipedia pages of both).
  For the other types it was not checked.
- Up to four 471 units can run coupled (Škoda sheet). How many units a given train has is in no open source that I found.
- https://www.vagonweb.cz/razeni/ lists compositions per train. It states no terms, and train pages refused my reader (403).
  Do not take data from it without asking.

### 7.3 Free 3D models

I searched Sketchfab for downloadable models (its public search, 14 queries).

| Model | Licence | Remark |
|---|---|---|
| "CD810 motor train", https://sketchfab.com/3d-models/cd810-motor-train-121922992c4c44c9a121a40c82c79382 | CC BY 4.0, 26,902 faces | the author's text says it comes from a game mod ("Immersive Railroading"), so ask who owns it. The 810 has just left Prague's lines |
| "EJ 675 Ukrzaliznytsia train", https://sketchfab.com/3d-models/none-16deeccb4dd34cba8ce7770cf73ab951 | CC BY, 2,124 faces | the Ukrainian sister of the 471, very simple; could be a base for a CityElefant |

Nothing for RegioPanter, RegioFox, Pesa Elf / Regio160, RS1, Regionova or Vectron. We must model them ourselves.

## 8. Recommendation

1. Take the timetable, line names and shapes from PID GTFS, as for trams.
2. Take the **track** from CZPTTCIS, joined by train number and station number.
3. Take the **platform** from OSM (`ref` on the platform and on the stop position), check it against RINF.
4. Take top speeds and the electric system from OSM, check them against RINF.
5. Use the throat points and the signal names to choose the route through Praha hl.n.
6. On the open line choose the track by direction: the timetable gives none.
7. Without CZPTTCIS a train needs a track chooser. The line does not decide it, see S9 in 2.3.

## 9. Not verified, in one place

- Terms for the SR70 list.
- Everything on www.spravazeleznic.cz: network statement, annexes, station schemes, open data page.
- Line tables (TTP) in public; mapy.spravazeleznic.cz.
- Golemio's platform values for trains in a real answer.
- Whether Praha hl.n. shows passengers other track numbers than the service numbers. I found no sign of it.
- "b" halves of a track have the platform of the main half; the platform of track 14.
- Vehicles of S5, S34 and most R lines; acceleration, doors; data of class 655.
