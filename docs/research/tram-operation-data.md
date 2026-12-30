# How Prague's trams really run: sources for calibrating the simulation (2026-12-07, #1100)

How each fact is known is given with it. Marks used:

- **local**: counted or read tonight from a file of the checkout or its store (script named);
- **read**: the PDF's text layer was extracted (pdf.js) and read here, page given;
- **fetch**: the page was read through the fetch tool, whose small model summarises: wording and single numbers
  from these should be checked on the page before they become a fact in `data/truth.json`;
- **secondary**: a source citing another; **unverified**: could not be checked.

Nothing was downloaded into the repo or the store (#1100); the counts marked **local** came from scratch scripts
over the pinned files. No key was requested, no account made, no terms accepted, the public Overpass API not used.

## 1. Passengers per stop, line and stretch

### Sources

| source | holds | grain | year | address | licence / terms | size |
|---|---|---|---|---|---|---|
| DPP + ROPID, *Komplexní přepravní průzkum tramvajové sítě PID 2016* (the "sborník") | manual count in every tram: boardings at every stop, people on board after each stop, real departure time; alightings computed | **per line × direction × stop** (trips, alighting, boarding, turnover, trips with no turnover); **per stretch between neighbouring stops × direction** (lines, places offered, passengers, trips); per line × hour at its busiest stretch (planned and real interval) | Wed 9 Nov 2016 (some shifts 8 and 10 Nov), 06:00–23:00 | http://data.pid.cz/pruzkumy/2016_TRAM_sbornik.pdf (linked from https://pid.cz/o-systemu/dopravni-pruzkumy/) | none stated in the PDF (no "licence" or © in its text). pid.cz's open-data page says of the web: "Data, která lze stáhnout přímo zde z webu, jsou stejně jako celý obsah webu opatřena licencí" CC BY 4.0 (fetch); whether that covers `data.pid.cz/pruzkumy/` is not said | 175 pp., 4,631,624 bytes, has a text layer |
| ROPID, *Vyhodnocení tramvajového průzkumu z listopadu 2016* | the summary: busiest lines, hubs, stretches, change against 2014 | top 5–17 of each | 2016 | https://pid.cz/vyhodnoceni-tramvajoveho-pruzkumu-2016/ | pid.cz web: CC BY 4.0 (as above) | page |
| ROPID, *Přepravní průzkum nočních linek 2018* (sborník) | the same tables for night trams 91–99 and night buses | per line × direction × stop, per stretch | nights 23/24 Nov and 30 Nov/1 Dec 2018 (Friday to Saturday), 23:00–06:00 | http://data.pid.cz/pruzkumy/2018_TRAM_a_BUS_NOCNI_PROVOZ_sbornik.pdf | none stated | 245 pp., 8.2 MB, text layer |
| ROPID, metro survey 2015 (sborník) | metro station counts (for tram stops at metro) | not opened | Nov 2015 | http://data.pid.cz/pruzkumy/2015_METRO_sbornik.pdf | none checked | not fetched |
| Novinky.cz (ČTK), 2 Aug 2011 | the 10–12 May 2011 tram survey: passengers per line, three hubs | per line | 2011 | https://www.novinky.cz/clanek/ekonomika-nejvice-prazanu-jezdi-tramvaji-22-nejcasteji-prestupuji-na-andelu-109203 | press article | page |
| TSK, *Ročenka dopravy Praha 2025* (in the store, `raw/reference/tsk/`) | network totals only | network | 2025 | store | sharing with the source named (p. 87, per `docs/research/prague-traffic-2025.md`) | stored |
| ROPID, *Standardy kvality PID – Tramvaje* (Jan 2025; text in the scratchpad from #1007) | § 4.2.7.2: trams carry certified automatic passenger counters, used evenly over all lines | – | 2025 | https://pid.cz/wp-content/uploads/system/sk_tram/Standardy_kvality_tram_2025-02.pdf | – | stored row in SOURCES.md |

ROPID's survey page lists 11 summaries, two of them with trams (2016 and the night lines of 2018), the newest of April 2019 (fetch). No open data set of
boardings exists: pid.cz's open-data page lists timetables, real-time positions, stops, points of sale and an RSS feed, no
passenger counts (fetch); the automatic counters' data is not published anywhere found.

### Key numbers

2016 survey, all read from the sborník (**read**; sums are **local**, a scratch script over the text layer):

- 1,074,383 passengers 06:00–23:00 on 24 day lines and substitute bus X11, pull-outs and pull-ins included (p. 4);
  1,067,200 without them, on 6,135 trips; 121,609 train-km, 3,055,234 passenger-km: **25.1 passengers on board on
  average** (passenger-km ÷ vehicle-km as the report counts them), mean ride 2.86 km; 284 trips where demand passed the offered places somewhere (p. 8).
- Counting: in two-car trains only the first car was counted, the second taken as equal (coefficient 1.00, p. 3). The
  capacity standard used: 69 people a single car, 138 a pair or an articulated tram (p. 4).
- Per-stop tables (pp. 12–151): 1,562 rows of line × direction × stop. Over all of them **1,062,675 boardings in
  174,626 stop visits: 6.09 boarding and 6.08 alighting per stop visit of a train**. By row, turnover (on + off) per
  visit: 10th percentile 3.6, median 9.9, 90th 22.9, highest 59.
- "Spojů bez obratu" (trips where nobody got on or off): 7.6 % of all stop visits; **28.9 % at the 105 rows marked
  "x"** (taken to be request stops: Baterie, Ořechovka, Sibeliova on line 1, p. 14; the mark is not explained in the
  text), 6.1 % at the others. Boardings per visit at "x" stops 1.6, at the others 6.4.
- Example row (p. 14, line 1 towards Spojovací): Hradčanská 105 trips, 1,418 off, 2,021 on; Sibeliova (x) 108 trips,
  73 off, 258 on, 27 trips (25.0 %) with no turnover.
- Busiest stretch, appendix pp. 166–175 (647 directed stretches): **I. P. Pavlova → Štěpánská 42,690 passengers** in
  one direction on 565 trips (lines 4, 6, 10, 16, 22) with 77,349 places offered; the other direction 42,021 (p. 168–169).
  Next: Spálená/Lazarská → Novoměstská radnice → Karlovo náměstí 41,314 on 818 trips (p. 167); the stretches
  around Jindřišská and Václavské náměstí 39,400–39,700 on 706–710 trips (pp. 167–168).
- ROPID's summary page gives the same as both directions together (**fetch**): Karlovo náměstí – I. P. Pavlova 84,731,
  Václavské náměstí – Jindřišská 78,578, Národní divadlo – Národní třída 65,128, Hlavní nádraží – Husinecká 60,739,
  Strossmayerovo náměstí – Kamenická 59,385. Hubs (turnover): Anděl 83,480, Karlovo náměstí 73,790, I. P. Pavlova
  65,552, Palmovka 54,688, Hradčanská 44,184. Lines: 22: 118,075; 9: 101,226; 10: 65,520; 26: 58,548; 16: 54,891;
  17: 53,924. Boardings per trip: line 24: 274, 10: 265, 22: 258.
- Other tables shown as samples of what DPP/ROPID can print (pp. 154–163): single trips with planned and real
  departure (to the minute), alighting, boarding and load at each stop (line 6, Karlovo náměstí – I. P. Pavlova,
  7:30–8:15, p. 154); per stop × hour for a line (15, p. 155); per stop at its busiest hour (17, p. 156); hourly
  loads of a stretch sliding by 15 min (pp. 158–159). "Komplexní výsledky … jsou k dispozici u zpracovatelů" (p. 4):
  the full database is DPP's and ROPID's, in CHAPS's ASW PRŮZKUMY.

Night survey 2018 (**read**): 21,980 passengers on 326 trips of the nine night tram lines in one Friday-to-Saturday
night (p. 7); 31,517 on all 34 night lines (p. 4); busiest stretch per line and direction 270–708 passengers a night
(p. 6: line 98 Jindřišská → Hlavní nádraží 708).

2011 (**fetch**, press): line 22: 125,264, 9: 110,100, 10: 67,707, 26: 58,314 … 2: 4,200; Anděl almost 88,000.

2025 (TSK yearbook p. 24, **local**): 1,266,210 passengers on an average school-term weekday on 7,002 trips (200 at
night), most on 17 Dec: 1,465,587; 368,154,000 a year. Against 2016's 1,074,383 (06–23 only, one counted day) that is
1.18 ×: a scale for the 2016 shape, not a like-for-like growth figure.

## 2. Real run times, dwell times and delays

### Sources

| source | holds | grain | year | address | licence / terms | size |
|---|---|---|---|---|---|---|
| the pinned `raw/PID_GTFS.zip` | timetable only (see below) | stop time to the minute | feed 2026-10-21 … 11-03 | store | CC BY 4.0 per pid.cz's open-data page | 50.8 MB |
| Golemio Public Transport API, OpenAPI spec | endpoint list, fields, limits | – | read 2026-12-07 | https://api.golemio.cz/pid/docs/openapi/ (the page loads https://api.golemio.cz/docs/static/vp-output-gateway/openapi.json) | the spec's text has no licence section and links no terms (fetch); `docs/research/prague-open-data-transport.md` records the catalogue's "no copyright, no database right" | 207 k characters |
| pid.cz, *Otevřená data PID* | what ROPID publishes and under what terms; the GTFS extensions | – | read 2026-12-07 | https://pid.cz/o-systemu/opendata/ | CC BY 4.0 for what is downloaded from the web; linked sources under their own licence; data "poskytována jako „preview“ bez záruky", may be moved or reshaped without warning; systematic use: opendata@pid.cz | page |
| ROPID, *Standardy kvality PID – Tramvaje, souhrnné výsledky 2023* | measured punctuality of DPP's trams per quarter | network × quarter | 2023 (and the year 2022) | https://pid.cz/wp-content/uploads/system/sk_vyhodnoceni/sk_v_tram/v-sk_tram_2023.pdf (index: https://pid.cz/standardy-kvality/sk-vyhodnoceni/) | none stated; pid.cz web CC BY 4.0 | 1 p., 211 kB |
| DPP rule book D 1/2 (stored, `raw/reference/dpp/predpis_d1-2_20260201.pdf`, "účinnost od 1. září 2025") | what counts as on time | rule | 2025 | store | private reference (SOURCES.md) | stored |
| TSK yearbook 2025, p. 24 and table of PID modes | network mean speed, stop spacing | network | 2025 | store | as above | stored |
| the 2016 sborník (question 1) | planned and real interval per line × hour at the busiest stretch; real departure minutes in the sample tables | line × hour | 2016 | as above | as above | as above |
| ČVUT FD, *Zpráva z měření průjezdů tramvajových souprav světelně řízenou křižovatkou* (T. Kapal) | tram delay and speed over 134 m with the signal off and on | one junction | 30 Oct and 4 Dec 2002 | https://projects.fd.cvut.cz/k612x1rk/soubory/techzpr.pdf | student report, none stated | 1 p., 17 kB |
| Lupa.cz, 31 Dec 2020 | DPP began passing tram positions to PID's systems | – | 2020 | https://www.lupa.cz/aktuality/dopravni-podnik-konecne-predava-aktualni-data-o-poloze-prazskych-tramvaji/ | press | page (search result only, not opened) |

### (a) What the pinned GTFS carries beyond a plain timetable (**local**, a scratch script)

- 20 files. `stop_times.txt` columns: `trip_id, arrival_time, departure_time, stop_id, stop_sequence, stop_headsign,
  pickup_type, drop_off_type, shape_dist_traveled, trip_operation_type, bikes_allowed, stop_icons, headsign_icons`.
  No `timepoint` column.
- Trams (37 routes, 16,252 trips, 469,383 stop-time rows in the whole feed): **every time ends in :00** (the metro's do
  not: 07:29:15). Arrival equals departure in 468,506 rows (99.8 %); the other 877 are holds of 1–7 min (60 s: 389,
  120 s: 94, 180 s: 44, 240 s: 87, 300 s: 172, 360 s: 61, 420 s: 30). So the feed says nothing about dwell.
- `shape_dist_traveled` is filled on every tram row (km, matching `shapes.txt`). `pickup_type`/`drop_off_type` = 3 on
  42,729 tram rows (not looked into: request stops or depot legs).
- Timetable speed on 2026-10-21, public rows only (7,286 trips, 98,790 km, 5,045 h): **19.58 km/h**; mean distance
  between consecutive stops 489 m. By hour of departure: 21.1 at 4–5 h, 20.1 at 6 h, **19.2–19.4 from 7 to 18 h**,
  20.3 at 20 h, 21.4 at 22 h, 18.4 at 1–3 h (night lines). By line: slowest 23: 16.0, 4: 16.2, 6: 16.5; fastest
  17: 22.9, 20: 22.8. (TSK's 2025 network figure is 19.09 km/h.)
- The timetable barely varies through the day: of 2,295 line × stop-pair hops, 2,079 have one run time all day and
  216 have two (whole minutes).
- Layover at termini (same vehicle run by `trips.txt` order, same stop name, 6,172 pairs): 10 % are 0 (a run changing
  line: Nákladové nádraží Žižkov, Nádraží Holešovice); otherwise **minimum 6 min, median 13 min**, 75th percentile
  19 min, 90th 27 min. Medians: Sídliště Řepy 15, Spojovací 12, Bílá Hora 14, Sídliště Barrandov 14, Náměstí Bratří
  Synků 7, Nádraží Hostivař 20, Zahradní Město 29.

### (b) Golemio (documentation only; **fetch**)

- Every path of the Public Transport API needs a key: the spec's global security is `ApiKeyAuth` (`X-Access-Token`)
  and no operation overrides it, the `/v2/public/…` paths included. A key comes from https://api.golemio.cz/api-keys
  after free registration with a verified e-mail (not done).
- Limits: 20 requests per 8 s per key; at most 10,000 rows a request.
- Paths: `/v2/vehiclepositions` (all vehicles; `updatedSince`, `includeNotTracking`), `/v2/vehiclepositions/{gtfsTripId}`;
  GTFS Realtime protobuf `/v2/vehiclepositions/gtfsrt/trip_updates.pb`, `vehicle_positions.pb`, `pid_feed.pb` (both),
  `alerts.pb`; departure boards `/v2/pid/departureboards`, `/v3/public/departureboards`, `/v3/` and `/v4/pid/transferboards`;
  the static GTFS as `/v2/gtfs/…`.
- A vehicle's record: `last_position.delay.actual` (s, from its place on the shape), `delay.last_stop_arrival` and
  `delay.last_stop_departure` (s; arrival is null where the timetable's arrival equals its departure),
  `last_stop` and `next_stop` (id, sequence, timetable times), `speed` (km/h), `shape_dist_traveled`,
  `origin_timestamp`, `state_position` (`at_stop`, `on_track`, `before_track`, `after_track` …); `trip.vehicle_type`,
  `vehicle_registration_number`, `wheelchair_accessible`, `air_conditioned`; `all_positions` (the trip's known positions).
- **No archive.** The furthest back: departure boards 30 minutes (`minutesBefore`), transfer boards 6 hours
  (`timeFrom`). A history means polling with a key and keeping it. Two readings a few seconds apart of
  `last_stop_arrival` and `last_stop_departure` at each stop would give real run times and, where both exist, dwell;
  trams have sent positions since 30 Dec 2020 (Lupa.cz, search result).
- Terms: the spec's description and Golemio's documentation page
  (https://operator-ict.gitlab.io/golemio/documentation/en/open-data-api/) speak of "Open Data" and link no terms of
  use; nothing on storing or republishing. pid.cz adds no file for real time: its open-data page only points to the
  Golemio documentation and lists no `.pb` address and no history. The terms shown when a key is made were not seen.
- No public data set of past PID delays was found (searches for an archive, Kaggle, Zenodo, GitHub: nothing).

### (c) Published measurements

- **Punctuality, ROPID's evaluation of DPP's trams, 2023** (**read**, the one page): "T11 Přesnost provozu – pro přesný
  provoz" (level asked 80 %): Q1 86.60 %, Q2 84.50 %, Q3 90.50 %, Q4 83.50 %; year 2022: 85.83 %. "Nepřijatelně předjeté
  spoje" (asked ≤ 1 %): 0.06 %, 0.08 %, 0.08 %, 0.10 %; 2022: 0.14 %. "T1 Plnění grafikonu": 99.90–99.91 %.
  Low-floor share in service: 71–74 % against 62–66 % planned.
- **What "on time" means**: departure from a stop on the way 0 to +179 s against the timetable, from the first stop
  0 to +59 s; leaving early is not tolerated (D 1/2 § 16 art. 2, p. 16; Standardy kvality § 4.1.1.5 and indicator T5:
  80 % of measured trips on time, at most 1 % early by more than 59 s). A driver waits for a late connection at most
  179 s past the timetable (Standardy § 4.1.1.6). So in 2023 about 14 % of the measured departures fell outside
  0 … +179 s, nearly all of them late.
- **Network speed and spacing**: 19.09 km/h, 522 m between stops (TSK yearbook 2025, p. 24); 19.34 km/h in 2024
  (cs.wikipedia citing DPP's annual report: **secondary**, the report itself is over the fetch tool's 10 MB limit).
  No per-line speed is published; the GTFS gives the timetabled one (above).
- **Regularity in 2016**: the sborník's per-line hourly tables give planned and real interval at the busiest stretch,
  e.g. line 1, 8–9 h: 8 trips planned (7:30), 7 seen (8:34) (p. 12).
- **A signal's cost, 2002** (**read**): Sokolovská × Na Břehu, 134 m between the end of the stop island Poliklinika
  Vysočany and feeder 96d, about 20 passes a direction and day, 16–18 h. Signal off: mean delay 11 s (44.1 km/h)
  towards the centre, 14 s (35.5 km/h) outwards. Signal on, without priority: 21 s (28.7 km/h) and 25 s; trams had
  to stop at red in 30 % and 23 % of passes; outwards 38 % of passes were hindered by cars.
- **Dwell times at one stop were in our own store** (found 2026-12-24, #1531): the survey of 2016 has a sample table to the second, p. 162.
  I. P. Pavlova towards Štěpánská, 16–17 h, 43 trams: 46 to 155 s standing, the middle 79 s, any wait for the signal included
  ([signals-tsk-practice.md](signals-tsk-practice.md)). For the rest of the network:
- **Dwell times: nothing measured for Prague's trams was found** (searches in Czech and English, ČVUT's DSpace
  search). ČVUT theses found are on buses (L. Hrdina 2015, K. Pecinová 2020, E. Vaganov 2023, http://hdl.handle.net/10467/107443)
  or are designs without numbers in their abstracts (M. Kujal 2023, 10467/111402; A. Studený 2026, *Preference
  tramvají v úseku Újezd – Malostranské náměstí*, https://hdl.handle.net/10467/185470, "dopravní průzkumy" of
  Karmelitská: the full text was not opened).

## 3. Speed limits

### Sources

| source | holds | grain | year | address | licence / terms |
|---|---|---|---|---|---|
| DPP rule book D 1/2 (stored) | the general limits and the signs that set local ones | rule | in force from 1 Sep 2025 | `raw/reference/dpp/predpis_d1-2_20260201.pdf` | private reference |
| the local OSM extract `raw/osm/praha.osm.pbf` (2026-11-04) | `maxspeed` on `railway=tram` ways | per way | 2026 | store | ODbL |
| Geofabrik taginfo, Czech Republic | the same for the whole country | tag statistics | data until 2026-11-30 | https://taginfo.geofabrik.de/europe:czech-republic/tags/railway=tram#combinations | ODbL |
| e15.cz, 31 Oct 2019 | DPP's spokeswoman on the maximum, the plan to raise it | – | 2019 | https://www.e15.cz/byznys/doprava-a-logistika/praha-dohani-brno-a-ostravu-chysta-se-zvysit-maximalni-rychlost-tramvaji-1363786 | press |
| IPR, *Standardy tramvajových tratí* (stored, `raw/reference/ipr-katalog/`) | track standards (not searched for speeds tonight) | – | – | store | SOURCES.md |

**No published list of local limits per section was found** (no "tabulky traťových rychlostí", no passport of the tram
tracks). The limits stand on the signs along the track; OSM is the only place where they are written down per section.

### Key numbers

D 1/2 § 25 "Rychlost jízdy" (pp. 21–22, **local**, from the PDF's text):

- 50 km/h on the tram railway unless signs say otherwise; signs may lower it or allow more (art. 1).
- At most 5 km/h: coupling, over an inspection pit, over a switch or place under a "slow and careful" order (art. 2).
- At most 10 km/h: in depot and workshop halls, reversing and driving from the auxiliary stand, facing a switch set
  to the branch in a depot yard, pushing (except uphill), where work is going on at the track, over a mobile crossover (art. 3).
- At most **15 km/h: facing a switch** set straight or to the branch, **trailing a switch from its branch**, over
  track and overhead-wire crossings (each unless a sign sets another speed), in depot yards, and **in the curves of
  loops** between the first diverging and the last converging switch (art. 4).
- At most **30 km/h: trailing a switch from its straight leg** (unless signed), and **passing the stop sign of a
  regular or request stop without having stopped** in the stop (art. 5).
- The speed in a lowered section holds from the front of the train entering to its rear leaving; a raised one
  from the rear passing the "Rychlostník" (art. 1).
- Signs (§ on speed signs, pp. 52–55): "Omezení rychlosti" with a number, without one "Pomalu" = 10 km/h;
  "Předzvěstní štít" at braking distance when the limit drops by 30 km/h or more; "Místo s omezenou rychlostí" (a
  point the front passes at the number); **"Rychlostník" = a section allowing more than the rule book, white number
  on black, may differ by tram type**; "Oblouk o malém poloměru" = curve under 25 m radius, 15 km/h through all of
  it; "Rychlost přes výhybku" = 10 km/h facing into the branch; "Zóna s omezením rychlosti" with hours.
- A fast switch ("rychlostní výhybka", § 30, § 46) shows on its signal the speed allowed in the set direction.

OSM, Prague extract of 2026-11-04 (**local**, a scratch script): 2,625 `railway=tram` ways, 355.1 km of single
track, yards included. `maxspeed` is on 1,298 ways, 187.0 km (53 %); on track that is not `service=*`: 180.8 of
311.6 km (58 %).

| maxspeed | ways | km |
|---|---|---|
| none | 1,327 | 168.1 |
| 50 | 490 | 126.0 |
| 60 | 62 | 22.3 |
| 15 | 516 | 20.2 |
| 30 | 119 | 5.3 |
| 65 | 10 | 4.6 |
| 70 | 8 | 1.9 |
| 5 | 27 | 1.9 |
| 35 | 5 | 1.4 |
| 20 | 30 | 1.3 |
| 10 | 21 | 1.0 |
| 25, 40, `CZ:pedestrian_zone` | 10 | 1.1 |

`maxspeed:conditional` is on 58 ways, `maxspeed:type` on 6. Country-wide (Geofabrik taginfo, **fetch**): `maxspeed` on
3,014 `railway=tram` ways (53.4 %); 50: 1,209, 15: 745, 30: 372, 60: 303, 20: 128.

Press (**fetch**): DPP in 2019: "Nejvyšší konstrukční rychlost tramvají je šedesát kilometrů v hodině, není-li
omezena dopravními značkami"; some signs allow 70; a rise by up to 10 km/h on segregated track was being prepared,
Koněvova and Švěhlova named as candidates; no list of sections given.

## 4. Tram priority at signals

### Sources

| source | holds | grain | year | address | licence / terms | size |
|---|---|---|---|---|---|---|
| TSK yearbook 2025, § 6.1 and § 7.1 (pp. 41, 51–52) | counts, kinds, the year's changes, the series since 1990 | network; junctions changed in the year by number and name | 2025 | store | as above | stored |
| ROPID's map "PID preference", layer *Preference TRAM* | **every signal as a point**: `SSZ` (TSK's number, e.g. 0.315), `Nazev` (Vršovická x Petrohradská), `typ_pref_TRAM` (A absolute, P conditional, "-" none), `Pref_TRAM`, `Pref_BUS`, `detekce_BUS`, `poznamka`, `vlastnik` | per signal, with coordinates | last edited 30 Nov 2026 | map: https://ropid.maps.arcgis.com/apps/webappviewer/index.html?id=e7b90000010d41fcb796dba91ba85cef ; layer: https://services7.arcgis.com/TFW8U4NY7aHqgcr7/arcgis/rest/services/Preference_BUS_a_TRAM_na_SSZ_v_Praze/FeatureServer/1 | description and copyright text empty; linked from pid.cz/o-systemu/preference/ (web CC BY 4.0) | 655 points |
| the same service, *Problémová místa – TRAMVAJE* | 8 stretches where trams are held up, with the cause in words | stretch | 2017 project, edited 2021 | …/arcgis/rest/services/Projekt_preference/FeatureServer/1 | as above | 8 lines |
| preference.prazsketramvaje.cz, "Světelné signalizace" | series 1993–2023, how priority and detection work, what it saves | network; examples | to 2023 | http://preference.prazsketramvaje.cz/showpage.php?name=ssz | "© Pražské tramvaje 2004–2026", no licence | page |
| the same site's table `ssz.xls` | every signal on the tram network: number, name, priority yes/no, A/P, detection (PTK, "brnkačky", track circuits, STOD, EOV), controller, how hard the traffic makes priority ("jedn.", "slož.", "velmi slož."), notes; sheets `ssz`, `graf`, `vývoj`, `rozvoj` | per signal | notes mention renewals of 2020 and 2021 | http://preference.prazsketramvaje.cz/ostatni/ssz.xls | none stated | 289,280 bytes (old binary XLS; only its string table was read) |
| the same site, "Technika" | detectors and controllers | – | – | http://preference.prazsketramvaje.cz/showpage.php?name=technika | as above | page |
| pid.cz, *Preference* | kinds of priority, detection, links to ROPID's 2017 "Projekt preference" documents | – | – | https://pid.cz/o-systemu/preference/ | CC BY 4.0 | page; `Projekt-preference.pdf` is 35 pp., 7.3 MB, pictures without a text layer |
| ČVUT 2002 measurement | question 2 | | | | | |

### Key numbers

- 2025 (TSK yearbook p. 51, **local**): 258 signals on the tram network; **243 (94 %) with tram priority: 64 absolute
  (25 %), 179 conditional (69 %)**; 15 without. The one added in 2025: 1.108 Újezd – Hellichova (conditional).
  "Absolutní preference znamená, že na SSZ projedou (kromě příjezdů více tramvají za sebou) všechny tramvaje bez
  zastavení"; conditional: delays and stops at least clearly fewer than without.
- Series (p. 41): 1990: 1; 2000: 59; 2010: 145; 2015: 189; 2020: 219; 2023: 240; 2024: 242; 2025: 243.
  The enthusiasts' page gives totals too (**fetch**): 1993: 2 of 183; 2000: 59 of 188; 2010: 146 of 229; 2020: 219 of
  247; 2023: 240 of 257.
- ROPID's layer on 2026-12-07 (**fetch**, a grouped count): A 65, P 179, "-" 15, no tram value 396 (signals off the
  tram network). That is the per-junction list the yearbook lacks, one junction off TSK's 64.
- What it saves (preference.prazsketramvaje.cz, **fetch**, no measurement cited): absolute priority cuts a tram's
  delay at the signal by 85–95 %, conditional by 30–90 %; under a fixed programme without priority a tram can wait
  up to two cycles, 2–3 min, when trams come in the "wrong" order.
- How it works (same pages, **fetch**): a check-in detector about 30 s of travel ahead and a check-out one behind the
  junction; with a switch before the junction a third, near detector and the switch's set direction (from its
  electric control, EOV) tell where the tram goes, 5–10 s ahead; a switch can be set from at most 40 m before it; a
  remote radio receiver picks up the tram's switch command earlier (200 m at Národní divadlo); a "kontaktní zámek"
  lets the driver ask by key when detection fails (D 1/2 p. 36, "Signály pro tramvaje" art. 2: the call comes
  from detectors, from the set route, or by hand with the universal key in the "kontaktní zámek"). Controllers step in 0.5 s (SBH) or 1.0 s
  (Siemens/Yunex). PTK1 trolley contacts are given as 99.5–99.9 % reliable.
- Where nothing helps: náměstí I. P. Pavlova is named as without priority because of the north–south road's
  coordination (pid.cz, **fetch**). ROPID's eight problem stretches: I. P. Pavlova – Karlovo náměstí – Palackého náměstí –
  Anděl (not enough priority at junctions), Právnická fakulta – Staroměstská – Národní divadlo, Malá Strana, Nusle,
  Libeň, Vinohrady (congestion, cars), Holešovice/Letná (missing priority, badly parked cars), Smíchov (cars).
- At night and in weak traffic: 67 % of signals run all day; 139 places run "flashing yellow with pedestrian demand",
  where public transport has no priority (yearbook, already in `prague-traffic-2025.md`).

## 5. Network facts for a simulator

| fact | value | how known |
|---|---|---|
| switches: how they are set | by hand with the setting key, or remotely from the train (radio), or by a control outside it; a remote switch always has a light signal; its circuit starts at the sign "Přijímač rádiového signálu" and ends at the unblocking device; one receiver sets one switch or a pair; no train may pass the receiver sign while another is inside the circuit; a blinking aspect = blocked against being thrown | D 1/2 § 29 art. 2, 14–16 (pp. 26–27), § 45 (pp. 42–44), **local** |
| locking switch ("uzamykatelná") | tongues locked in the end position, with a light signal or the sign; trailing it against its setting is forbidden | D 1/2 § 29 art. 3, 7 |
| spring switch ("zajišťovací") | returns to its base position by a spring after the car passes | D 1/2 § 29 art. 4 |
| fast switch ("rychlostní") | always locking, with a call signal, an entry signal and track circuits; several trains may be in its circuit; the call shows about 5 s after the radio registers the train; its signal may show a number = the speed allowed in the set direction | D 1/2 § 30 (p. 27), § 46 (pp. 44–46) |
| speeds over switches | 15 facing; 15 trailing from the branch; 30 trailing from the straight; 10 facing into the branch where the sign "Rychlost přes výhybku" stands | D 1/2 § 25, sign art. 20 |
| switch nodes in OSM (Prague) | 1,017 `railway=switch` nodes on tram ways (yards included), 346 `railway=railway_crossing`; `railway:switch:electric` on 526 of them (yes 237, no 289); `ref` on 257; `railway:switch` on 222 | **local**, a scratch script; how complete the electric tag is was not checked |
| history of switch control | electric switches from the mid-20th century set by a trolley contact; radio tested from the mid-1990s, the only kind for new and rebuilt switches from 2007; depot fans by hand except Pankrác | cs.wikipedia, *Tramvajová doprava v Praze*, **secondary, fetch** |
| section insulators | the sign "Úsekový dělič": pass with all collectors up and **without drawing current**; "Diodový úsekový dělič": may be passed under power. Starting behind another train: when trains bunch, more than 50 m apart (the supply may overload), after a power failure more than 100 m, or only once the train ahead has passed the next section insulator | D 1/2 sign art. 23, 27 (pp. 55–56); the starting rule p. 30, art. 7; **no count or list of places found** |
| fleet in service | T3R.P 266, T3R.PV 20, T3R.PLF 87, T3M2-DVC 6, KT8D5R.N2P 62, 14T 55, 15T 249, 52T 34 (table dated 16 Nov 2026); 784 vehicles at 31 Dec 2024 | cs.wikipedia, **secondary, fetch** |
| depots | Hloubětín, Kobylisy, Motol, Pankrác, Strašnice, Vokovice, Žižkov; Střešovice for the historic cars | DPP company profile (state of 31 Dec 2021) and cs.wikipedia, **fetch** |
| types per line in 2026 | **not found in any document.** It can be read from Golemio's `trip.vehicle_type` and `vehicle_registration_number` (key needed), as #26 and #985 did from tram.mobilnitabla.cz; the 52T runs mainly from Hloubětín (press, search result) | – |
| layover at loops | minimum 6 min, median 13 min in the timetable (question 2a) | **local** |
| network | 148.8 km, 285 stop names at 624 poles, 429 trains at the peak (2025) | TSK yearbook p. 24 |
| separated track, kerbs | 13,850 m of raised kerbs along tram track; ROPID's list with charts: https://pid.cz/wp-content/uploads/system/preference/bumliky_prehled.pdf (not opened) | yearbook; pid.cz |

## Sources worth storing

| what | address | licence as stated | size |
|---|---|---|---|
| the 2016 tram survey sborník: boardings per stop and line, loads per stretch | http://data.pid.cz/pruzkumy/2016_TRAM_sbornik.pdf | none in the file; pid.cz web CC BY 4.0 (to be confirmed with ROPID for this folder) | 4.63 MB |
| the 2018 night survey sborník | http://data.pid.cz/pruzkumy/2018_TRAM_a_BUS_NOCNI_PROVOZ_sbornik.pdf | the same | 8.2 MB |
| ROPID's summary of 2016 | https://pid.cz/vyhodnoceni-tramvajoveho-pruzkumu-2016/ | CC BY 4.0 | page |
| ROPID's quality results for trams, 2023 (and the other years on the index) | https://pid.cz/wp-content/uploads/system/sk_vyhodnoceni/sk_v_tram/v-sk_tram_2023.pdf | none in the file | 211 kB |
| ROPID's layer of signals with the kind of tram priority | https://services7.arcgis.com/TFW8U4NY7aHqgcr7/arcgis/rest/services/Preference_BUS_a_TRAM_na_SSZ_v_Praze/FeatureServer/1 | none stated: ask ROPID (opendata@pid.cz) before a snapshot | 655 points |
| the enthusiasts' table of signals with detection and controller | http://preference.prazsketramvaje.cz/ostatni/ssz.xls | none stated: private reference only | 289 kB |
| the ČVUT 2002 measurement | https://projects.fd.cvut.cz/k612x1rk/soubory/techzpr.pdf | none stated | 17 kB |
| Golemio's Public Transport OpenAPI spec (for a later collector) | https://api.golemio.cz/docs/static/vp-output-gateway/openapi.json | – | about 210 kB |

Already stored and used above: D 1/2, the quality standards (SOURCES.md rows), the TSK yearbook, the GTFS, the OSM extract.

## What could not be found or verified

1. **Dwell times**: but for the one stop above, no measurement of Prague tram stop times, door-open times or a planning norm for them; the
   timetable has none (whole minutes, arrival = departure).
2. **Real run times and delays as data**: no open archive. Golemio gives the present only, with a key. Its terms on
   storing and republishing were not found in the public documentation; the key page is an application that shows
   nothing without signing in.
3. **Boardings after 2016**: no newer tram survey is published (the page ends with April 2019 buses); the automatic
   counters' data is not public. The 2016 full database (per trip, per hour) is with DPP and ROPID.
4. **Per-line commercial speed** as published by DPP or ROPID: only the network mean. DPP's annual reports for 2023
   and 2024 exceed the fetch tool's 10 MB limit and were not read; the 19.34 km/h for 2024 and the fleet counts come
   through Wikipedia.
5. **A list of local speed limits**, of the "Rychlostník" sections (60, 65, 70 km/h) and of small-radius curves: none
   published; OSM carries 58 % of the running track. Whether OSM's 60–70 km/h sections match the signs was not checked.
6. **The number of switches** and how many are radio-set; **section insulators** (count, places); **depot
   allocations by line**; none in a readable public document.
7. **Seconds saved by priority per junction**: only the 2002 single-junction measurement and the enthusiasts'
   percentage ranges, which cite no measurement.
8. Not opened: the full texts of the two ČVUT priority theses (DSpace pages need a browser), ROPID's "Projekt
   preference" (pictures only), the yearbook's p. 52 picture (its text layer is unreadable: a map or chart of the
   signals), the 2015 metro sborník, `bumliky_prehled.pdf`, the Lupa.cz and ČT24 articles on tram positions (search
   results only; ČT24's headline says positions refresh every 30 s).
9. `v-sk_tram_2024.pdf` at the address a search gave returned 404; the index page
   https://pid.cz/standardy-kvality/sk-vyhodnoceni/ was not opened.
10. The "x" mark in the 2016 per-stop tables is read as "request stop" from the stops that carry it; the sborník's
    text layer does not explain it.
