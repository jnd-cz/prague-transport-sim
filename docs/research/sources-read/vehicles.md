# What has been read: the vehicles

The section of `docs/research/sources-read.md` (the index, #1532) for `ckd`, `ckd-t3su`, `ckd-kt8d5`, `skoda`, `bkv`, `cegelec`, `equipment`,
`patents`, `adhesion`, `theses`, `papers`, `books` and `audio` in `raw/reference/`, read on 2026-12-24 (#1533). The columns are explained there.
“Read before” is judged from what the repository cites, so it is a lower bound. What the documents say against the game is in
[t3-manuals.md](../t3-manuals.md#from-the-other-vehicle-sources-1533).

**How it was read.** Texts whole, scans page by page as pictures. Helpers did most of the reading and noted each fact with its page and a quoted
word; a program checked every quote from a text against its page. A quote from a scan cannot be checked so. The numbers the digests lean on most
(the T3's shoe brakes, the KT8D5's stages and ramp, the T5C5's first stage, the T3R.P's steps) were read again on the page. Values off curves are readings.

## Counts

A row is a document; parts of one kind and folders of pictures share a row.

| | rows | files | read in full before | in full now, in part before | in full now, not before or unknown | still in part or not read |
|---|---|---|---|---|---|---|
| `ckd-t3su/` | 32 | 33 | 31 | 0 | 1 | 0 |
| `ckd-kt8d5/` | 32 | 72 | 0 | 8 | 24 | 0 |
| `ckd/` | 5 | 13 | 0 | 5 | 0 | 0 |
| `bkv/` | 3 | 3 | 0 | 3 | 0 | 0 |
| `skoda/` | 6 | 6 | 0 | 5 | 1 | 0 |
| `cegelec/` | 7 | 7 | 0 | 4 | 3 | 0 |
| `adhesion/` | 12 | 12 | 0 | 11 | 1 | 0 |
| `theses/` | 13 | 13 | 3 | 8 | 2 | 0 |
| `papers/` | 4 | 4 | 0 | 2 | 2 | 0 |
| `books/` | 7 | 7 | 1 | 3 | 0 | 3 |
| `patents/` | 3 | 49 | 0 | 0 | 3 | 0 |
| `equipment/motors/` | 7 | 10 | 0 | 4 | 3 | 0 |
| `equipment/couplers-wheels-hvac/` | 7 | 29 | 0 | 4 | 1 | 2 |
| `equipment/doors/` | 2 | 3 | 0 | 2 | 0 | 0 |
| `equipment/ois-displays/` | 8 | 30 | 0 | 7 | 0 | 1 |
| `equipment/pantographs/` | 4 | 7 | 0 | 3 | 1 | 0 |
| `equipment/seats/` | 6 | 20 | 0 | 3 | 2 | 1 |
| `audio/` | 4 | 4 | 0 | 0 | 1 | 3 |
| **all** | 162 | 322 | 35 | 72 | 45 | 10 |

## What is still unread, and why

- **The two lectures** on tape, 131 and 161 minutes, and the recording of the failing door interlock: they cannot be heard with the tools here. The lectures' slides
  are in the store; the first one's were read here. A person's ear or a transcript would do it.
- **Three Ukrainian books on the KT4SU** (Hrabko, Mokin, Rozvodiuk 2017): diagnostics, neural and fuzzy models and spare-part statistics were only searched for
  numbers. The chapters on driving, braking and energy were read. No need seen.
- **The occupancy trial**, pp. 24–39: a photo card for each car, with no text in the file. Its table of all the results (p. 22) was read.
- **ROPID's standard of 2016**, pp. 11–31: how stop signs look; superseded.
- **Two wheel contracts**: penalties, termination and secrecy clauses.

**Not in the store:** the K2's pantograph section (missing from the scan), any paper giving the T3's shoe brake in newtons or its doors' times, the 52T's width, height and doors,
the 15T's wheelbase, the 14T's height. DPP's textbooks for the 14T, 15T, T6A5 and KT8D5R.N2P and its exam sets are held too, under `dpp/`, in the section on
infrastructure and operation (#1531): masses, sanded wheels and speeds with a fault are there.

## The T3SU’s equipment TR 37, ČKD 1981–88: `ckd-t3su/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `T3SU-01-Obsah.a.uvod.pdf` | the car: speed, effort, braking | 5 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-01-Vyjimka.z.CSN.341510.pdf` | an exemption from a norm | 1 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-02-Soupis.elektricke.vyzbroje.pdf` | list and layout of the equipment | 12 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | pp. 6, 12 again, on the image | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-03-Funkce.a.obsluha.El.vyzbroje.TR.37.pdf` | how to drive it, faults, coupling | 15 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-04-Trakcni.motor.TE.022.pdf` | the motor and its curves | 14 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-05-Celistova.brzda.a.brzdic.pdf` | drum brake and actuator | 10 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | pp. 3, 7 again | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-06-Motor.dverni.DS.7.pdf` | door motor | 3 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-07-Udrzba.malych.elektromotoru.pdf` | care of small motors | 4 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-08-Elektromagneticke.rele.pdf` | relays | 5 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-09-Elektromagneticke.stykace.pdf` | contactors | 8 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-10-Pantografovy.sberac.pdf` | pantograph KE 13 | 7 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-11-Stahovak.pdf` | the pantograph’s rope drum | 3 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-12-Elektricky.kalorifer.pdf` | cab heater | 2 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-13-Akumulatorova.baterie.pdf` | battery | 7 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-14-Elektromotoricky.zvonec.pdf` | gong | 2 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-15-Motorgenerator.pdf` | motor-generator | 11 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-16-Slapkovy.radic.HG.14.pdf` | the pedals and their contacts | 6 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | p. 6 again | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-17-Zrychlovac.pdf` | accelerator | 9 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-18-Ridici.elektromotor.E506.pdf` | pilot motor | 3 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-19-Omezovaci.rele.RC.36.pdf` | limiting relay | 8 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-20-Skrin.s.hlavnim.stykecem.SL.11.pdf` | line contactor, maximum relay | 6 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-21-Rozhlasove.zarizeni.pdf` | loudspeakers | 5 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-22-Kolejnicova.brzda.pdf` | track brake | 3 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-23-Elektronicky.regulator.dobijeni.GC.11.pdf` | charging regulator | 5 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-24-Popis.funkci.elektricke.vyzbroje.TR.37.pdf` | how every circuit works | 26 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | pp. 12–16 again | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-25-Prehled.udrzby.TR.37.pdf` | care of the equipment | 11 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-26-Zkouseni.ve.voze.pdf` | settings and tests in the car | 7 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | p. 4 again | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-27-Otoceni.podvozku.a.vymena.motoru.pdf` | turning a bogie, changing a motor | 2 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-28-Zarivkove.osvetleni.pdf` | fluorescent lamps | 1 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-29-Odpojovac.uzemnovac.FR.43.pdf` | isolator | 3 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | – | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `T3SU-schema.pdf` | the whole diagram, rev. F of 1987 | 1 | maker’s manual, A | full (23 Dec, #1488) | #1488, #1015, `src/tr37.js` | the shoe brakes’ circuit again | [t3su-tr37](../vehicles/t3su-tr37.md) |
| schema.html, site_index.html | the site’s own pages around them | 2 files | index, C | unknown | – | opened, no facts | – |

## The KT8D5’s equipment UA22P, ČKD 1982–90: `ckd-kt8d5/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| casti/ part 01 | contents and list | 10 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 02 | function and operation | 34 | maker’s manual, A | part (pp. 5–9, #1420) | #1420 | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 03 | motor TE 023 | 13 | maker’s manual, A | part (data) | [tram-equipment](../tram-equipment.md) | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 04 | actuator LA20 | 6 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 05 | track brake FC33 | 3 | maker’s manual, A | part (data) | [tram-equipment](../tram-equipment.md) | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 06 | line contactor | 6 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 07 | speed sender | 3 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 08 | bell | 2 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 09 | cab heater | 2 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 10 | the pedals | 6 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 11 | battery | 2 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 12 | contactors | 13 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 13–18 | relays, six parts | 26 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 19 | capacitors | 2 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 20 | charging inverter | 5 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 21 | static converter | 13 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 22 | its tests | 21 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 23 | isolator FR35 | 3 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 24-00 | regulator GC23P, introduction | 6 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 24-01 … 24-27 | its 27 units | 222 | maker’s manual, A | part (set-point tables, #1420) | #1420 | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 24-28 | its test specification | 33 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 25 | chopper PE15 | 11 | maker’s manual, A | part (limits) | [tram-equipment](../tram-equipment.md) | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 26 | brake resistor | 3 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 27 | pantographs KE 23, KE 29 | 6 | maker’s manual, A | part (data) | [tram-equipment](../tram-equipment.md) | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 28 | coupler contacts | 3 | maker’s manual, A | part (data) | [tram-equipment](../tram-equipment.md) | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 29 | cooling fan | 4 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 30 | voltage sensor | 11 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 31 | current sensor | 11 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 32 | maintenance | 11 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| casti/ part 33 | legend of the diagrams | 6 | maker’s manual, A | no | – | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| schemata/ (ten PDFs) | traction, control, 600 V, heating, pedal contacts, regulator | 10 | maker’s manual, A | part (traction) | [tram-types](../tram-types.md) | full | [kt8d5-ua22p](../vehicles/kt8d5-ua22p.md) |
| `site_index.html` | the site’s index | 1 file | index, C | unknown | – | opened, no facts | – |

## Other ČKD papers: `ckd/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `t3msu-ub26p-1986-ru.djvu` | the thyristor T3M SU’s equipment UB 26P, in Russian | 439 | maker’s manual, A | part (steps, set-points) | [tram-types](../tram-types.md), [tv1-tv3](../tv1-tv3.md) | full; drawings, circuits and parts lists leafed through | [ckd-other-types](../vehicles/ckd-other-types.md) |
| `ua12-k2-elektrooborudovanie-ru.djvu` | the K2’s equipment UA 12, in Russian | 178 | maker’s manual, A | part (function, tables) | [tram-types](../tram-types.md) | full; care and dismantling texts leafed through | [ckd-other-types](../vehicles/ckd-other-types.md) |
| `t6b5-elektrooborudovanie-1982-ru.pdf` | the T6B5’s equipment, in Russian | 34 | maker’s manual, A | part | [tram-types](../tram-types.md) | full | [ckd-other-types](../vehicles/ckd-other-types.md) |
| `t2-leaflet.pdf` | sales leaflet of the T2 | 4 | advertising, B | part | [tram-types](../tram-types.md), [tram-equipment](../tram-equipment.md) | full | [ckd-other-types](../vehicles/ckd-other-types.md) |
| type-drawings/ (nine GIFs) | side views with dimensions: T4D, KT8D5, KT8D5N, T3RF, T5C5, T6A2, T6A5, T6B5, T7B5 | 9 images | maker’s drawing, A | part (four of them) | [tram-equipment](../tram-equipment.md) | full | [ckd-other-types](../vehicles/ckd-other-types.md) |

## Budapest’s drivers’ textbooks: `bkv/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `t5c5-jegyzet.pdf` | T5C5, in Hungarian | 118 | operator’s textbook, A for Budapest | part | [tram-types](../tram-types.md) | full | [t5c5-budapest](../vehicles/t5c5-budapest.md) |
| `t5c5k-jegyzet.pdf` | T5C5K, in Hungarian | 106 | operator’s textbook, A for Budapest | part | [tram-types](../tram-types.md) | full | [t5c5-budapest](../vehicles/t5c5-budapest.md) |
| `t5c5k2-jegyzet-2025.pdf` | T5C5K2, 2025, in Hungarian | 130 | operator’s textbook, A for Budapest | part | [tram-types](../tram-types.md) | full | [t5c5-budapest](../vehicles/t5c5-budapest.md) |

## Škoda: `skoda/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `29t+30t_prospekt.pdf` | 29T and 30T with a technical part, 2014 | 5 | maker’s sheet, B | part | [articulated-trams](../articulated-trams.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `29t_prospekt.pdf` | 29T | 2 | maker’s sheet, B | part | [articulated-trams](../articulated-trams.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `30t_prospekt.pdf` | 30T | 2 | maker’s sheet, B | part | [articulated-trams](../articulated-trams.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `forcity-alfa-praha-produktovy-list.pdf` | 15T, 2022 | 2 | maker’s sheet, B | part | [articulated-trams](../articulated-trams.md), [tram-equipment](../tram-equipment.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `forcity-smart-bratislava-produktovy-list.pdf` | 29T and 30T, 2022 | 2 | maker’s sheet, B | unknown | – | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `skoda-catalogue-city-en.pdf` | catalogue 2025, with the 52T | 27 | maker’s sheet, B | part | [articulated-trams](../articulated-trams.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |

## Cegelec: `cegelec/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `annual-report-2003.pdf` | annual report | 14 | maker’s paper, B | part | [tram-types](../tram-types.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `municipal-transit-2004.pdf` | leaflet | 2 | maker’s paper, B | no | – | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `reference-list-1997-2004.pdf` | deliveries | 2 | maker’s paper, B | no | – | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `reference-list-2011.pdf` | deliveries | 16 | maker’s paper, B | part | [tram-types](../tram-types.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `reference-list-2015.pdf` | deliveries | 23 | maker’s paper, B | part | [tram-types](../tram-types.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `tv-europulse-leaflet.pdf` | the AC drive | 2 | maker’s paper, B | no | – | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `tv-progress-leaflet.pdf` | the T3R.P’s drive | 2 | maker’s paper, B | part | [tram-types](../tram-types.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |

## Wheel, rail and sand: `adhesion/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `raib.pdf` | RAIB, review of the adhesion accidents of autumn 2005 | 92 | official inquiry, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `leaf.pdf` | Ishizaka 2017, leaves on the rail | 34 | review, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `sandrev.pdf` | Skipper 2018, sanding | 49 | review, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `sandops.pdf` | Skipper 2020, sanding in practice | 34 | review, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `sanding1.pdf` | Lewis 2018, sander tests | 20 | measured, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `voltr.pdf` | WILAC on a tram wheel, first paper | 16 | measured, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `wilac.pdf` | WILAC, second paper | 9 | measured, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `t1077fs.pdf` | RSSB T1077, summary | 17 | measured, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `zhu.txt` | Zhu 2011, thesis, as text | text | measured, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `lewis10488.txt` | Arias-Cuevas 2010, friction modifiers, as text | text | measured, A | part | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `matecka-2015-piskovaci-jednotky.pdf` | VUT thesis: tram sanders built and weighed | 91 | measured, A | part (box and dose) | [rail-adhesion](../rail-adhesion.md), #266 | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |
| `jisa-2014-davkovac-pisku.pdf` | VUT thesis: a sand doser | 47 | thesis, B | no | – | full | [rail-adhesion § 6](../rail-adhesion.md#6-what-the-full-reading-added-2026-12-24-1533) |

## Theses and a slide deck: `theses/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `krupicka-2017-zcu.pdf` | energy return in Prague’s trams, with DPP’s figures | 70 | B, DPP’s data A | full (23 Dec, #1488) | #1488, [tv1-tv3](../tv1-tv3.md) | the newer drives again | [prague-drives](../vehicles/prague-drives.md) |
| `dynybyl.pdf` | tram drives in general | 62 | B | full (23 Dec, #1488) | #1488 | – | [prague-drives](../vehicles/prague-drives.md) |
| `vut_thesis_39404.pdf` | VUT thesis | 32 | B | full (23 Dec, #1488) | #1488 | – | [prague-drives](../vehicles/prague-drives.md) |
| `freml-2019-zcu.pdf` | trams of Plzeň | 61 | B | part | [tram-types](../tram-types.md) | full | [prague-drives](../vehicles/prague-drives.md) |
| `sihlovec-2017-cvut.pdf` | storing brake energy, line 1 | 53 | B, calculated | part | [tram-types](../tram-types.md) | full | [prague-drives](../vehicles/prague-drives.md) |
| `hradil_kotlarka.pdf` | rebuilding the loop Kotlářka | 120 | B | no | – | full | [prague-drives](../vehicles/prague-drives.md) |
| `skorus.pdf` | a drivers’ course for Brno | 99 | operator’s course, B | part (pp. 14–18, 47–74) | #1488 | full | [prague-drives](../vehicles/prague-drives.md) |
| `vsb_thesis.pdf` | trams of Ostrava | 50 | B | part (pp. 1–28, 38–40) | #1488 | full | [prague-drives](../vehicles/prague-drives.md) |
| `bartos-2024-vsb.pdf` | line voltage in Ostrava | 46 | measured, A | part | [tram-types](../tram-types.md) | full | [prague-drives](../vehicles/prague-drives.md) |
| `barnet.pdf` | a folding coupler, strength | 97 | B | part (57 pp.) | #1488 | full | [prague-drives](../vehicles/prague-drives.md) |
| `barnet-att.pdf` | its drawing | 1 | B | unknown | – | full | [prague-drives](../vehicles/prague-drives.md) |
| `lehtla-2006-taltech.pdf` | a new drive for Tallinn’s KT4 | 146 | author’s own tests, B | part | [tram-types](../tram-types.md) | full but the references | [kt4-energy-papers](../vehicles/kt4-energy-papers.md) |
| `technika_tramvaji_darkblue.pdf` | slides on tram technology, 2007 | 40 | unsourced, B | part | `data/truth.json`, [switches](../prazsketramvaje/switches.md) | full | [prague-drives](../vehicles/prague-drives.md) |

## Papers: `papers/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `brodawka-2001-tv-progress.pdf` | TV Progress on Gdańsk’s 105Na | 3 | maker, some measured, B | part | [tram-types](../tram-types.md) | full | [kt4-energy-papers](../vehicles/kt4-energy-papers.md) |
| `cvag-2025-smartram-schlussbericht.pdf` | a T3D-M driven by computer, Chemnitz | 57 | operator’s report, A | part | [tram-types](../tram-types.md) | full | [kt4-energy-papers](../vehicles/kt4-energy-papers.md) |
| `rozvodyuk-2011-oa22.pdf` | diagnosing the KT4SU’s accelerator | 3 | theory, B | no | – | full | [kt4-energy-papers](../vehicles/kt4-energy-papers.md) |
| `signal-1996-01-cottbus.pdf` | the low-floor KT4D of Cottbus | 3 | press, B | unknown | – | full | [kt4-energy-papers](../vehicles/kt4-energy-papers.md) |

## Books: `books/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `ivanov-1977-tramvajnye-vagony-t3.pdf` | the Soviet T-3 | 122 (two printed each) | textbook, A for the Soviet car | full (23 Dec, #1488) | #1488 | pp. 66, 98–99, 114, 120 again | [t3su-tr37](../vehicles/t3su-tr37.md) |
| `efremov-1970-teoriya-mekhanicheskogo-oborudovaniya.djvu` | tram mechanics | 480 | textbook, B | part (74 pp., #1488) | #1488 | full; strength, gears and trolleybus theory leafed through | [efremov-mechanics](../vehicles/efremov-mechanics.md) |
| `hrabko-shevchuk-2015-halmuvannia.pdf` | the KT4SU’s brakes, a measured stop | 128 | one test A, else B | part | #1488, [tram-types](../tram-types.md) | pp. 1–48, 83–100; 49–82 searched | [kt4-energy-papers](../vehicles/kt4-energy-papers.md) |
| `mokin-rozvodiuk-2005-modeli.pdf` | statistics of Vinnytsia’s trams | 128 | depot data, B | part | #1488, [tram-types](../tram-types.md) | pp. 10–46; 47–128 searched | [kt4-energy-papers](../vehicles/kt4-energy-papers.md) |
| `rozvodiuk-2017-energospozhyvannia.pdf` | energy of the KT4SU | 95 | measured, B | part | #1488, [tram-types](../tram-types.md) | pp. 3–24, 35–70 | [kt4-energy-papers](../vehicles/kt4-energy-papers.md) |
| `rozvodyuk-2012-pryskoryuvach.pdf` | the accelerator OA22, 25 pages of it | 25 | B | part | [tram-types](../tram-types.md) | full | [kt4-energy-papers](../vehicles/kt4-energy-papers.md) |
| `linert-1975-dopravni-prostredky.pdf` | 100 years of Prague’s transport, a magazine’s supplement by S. Linert | 16 images | careful popular text, B | part | [tram-types](../tram-types.md), [tram-equipment](../tram-equipment.md) | full | [efremov-mechanics](../vehicles/efremov-mechanics.md) |

## Patents: `patents/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `DE2115998C3/` | drive and brake changeover for a chopper, ČKD 1971 | 4 images | patent, A for the idea | no | – | full | [efremov-mechanics](../vehicles/efremov-mechanics.md) |
| `DE2506649A1/` | control of staggered choppers, ČKD 1975 | 36 images | patent, A for the idea | no | – | full | [efremov-mechanics](../vehicles/efremov-mechanics.md) |
| `GB1361301A/` | current control of a chopper, ČKD 1972 | 9 images | patent, A for the idea | no | – | full | [efremov-mechanics](../vehicles/efremov-mechanics.md) |

## Equipment: motors and noise: `equipment/motors/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| eltroll2-t3su/ (four photos) | motors of a T3SU | 4 images | photo, A | unknown | – | seen: M100 and M110 match the pilot motor and the DS 7; M40 and M60 not identified | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `skoda-components-catalogue/` | components, 2025 | 33 | maker, B | part | [tram-equipment](../tram-equipment.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `zcu-cepak-2012/DP_Cepak.pdf` | a 15T’s noise | 55 | measured, A | part | [tram-equipment](../tram-equipment.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `zcu-partnerstvi-2013/22190-057-2013.pdf` | bogies of low-floor trams | 70 | report, B | part | [tram-equipment](../tram-equipment.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `zcu-vik-2016/BP-Jiri_Vik_kompletni.pdf` | an axle bridge | 61 | B, with errors | part | [tram-equipment](../tram-equipment.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `archives-acoustics-2019-nowakowski/` | noise of three trams | 10 | measured, A | no | – | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| `cvut-tee-2014-dvorak/` | a water-cooled motor | 7 | measured, A | no | – | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |

## Equipment: couplers, wheels, heating: `equipment/couplers-wheels-hvac/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| bahoza/ (six pages, three pictures) | a maker’s list and roof units | 9 files | maker, B | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| commons-couplers/ (six photos) | couplers and cables in Prague | 6 images | photo, A | unknown | – | seen | [equipment](../vehicles/equipment.md) |
| konvekta-kl20e/ (two PDFs) | a cab cooler | 12 + 18 | maker, B | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| `prazsketramvaje-s49/` | S49 rail, flanges and tyres | 1 page | enthusiasts quoting DPP, B | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| smlouvy-35202125-kola-obruce/ (six PDFs) | contract for wheels and tyres | 25 + 7 | contract, A | no | – | annexes full, contract pp. 1–15, 21–24: the rest is penalties | [equipment](../vehicles/equipment.md) |
| smlouvy-36179725-bt1-15t/ (three PDFs) | contract for the 15T’s wheels | 27 + 3 | contract, A | part | [tram-equipment](../tram-equipment.md) | annexes full, contract pp. 1–14: the rest is penalties | [equipment](../vehicles/equipment.md) |
| ted-241486-2026/, ted-243339-2026/ | award notices | 7 + 6 | official, A | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |

## Equipment: doors: `equipment/doors/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `bahoza/DPJ-3_product.png` | the folding doors’ drive | 1 image | maker, B | part | [tram-equipment](../tram-equipment.md) | seen | [equipment](../vehicles/equipment.md) |
| bode/ (EN and DE) | door types | 13 + 13 | advertising, B | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |

## Equipment: displays and PID’s standard: `equipment/ois-displays/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `pid-standardy-tram/Standardy_kvality_tram_2025-02_komplet.pdf` | ROPID’s standard with all annexes | 97 | binding, A | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| pid-standardy-tram/ (five parts of it, one older) | the same pages apart, and the annex of 2023 | 29 + 17 + 27 + 22 + 23 | binding, A | part | [tram-equipment](../tram-equipment.md) | full; four are the same pages by a program’s comparison | [equipment](../vehicles/equipment.md) |
| `pid-standardy-tram/Standardy_kvality_tram_2016-01-01.pdf` | the standard of 2016 | 31 | binding then, A | part | [tram-equipment](../tram-equipment.md) | pp. 1–10; pp. 11–31 are the stop signs’ manual | [equipment](../vehicles/equipment.md) |
| `pid-standardy-tram/SK_tram_Seznam_certifikovanych_zarizeni_TRAM_2026-03-16.pdf` | certified devices by type | 3 | official, A | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| `cvut-eichler-2019/` | a model of an on-board unit | 52 | thesis, B | part | [tram-equipment](../tram-equipment.md) | full but the program’s listing | [equipment](../vehicles/equipment.md) |
| dt06-smlouvy/ (five PDFs) | contracts for on-board computers | 15 | contract, A | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| `smlouvy-palubni-pocitac-sw/` | what the driver’s terminal shows | 6 | specification, A | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| dpp-textbook-extracts/, dt06-commons/, pid-lcd-manual-extracts/ (15 pictures) | desks of the 14T, 15T, KT8D5 and T3, screens | 15 images | photo, A | part | [tram-equipment](../tram-equipment.md) | seen | [equipment](../vehicles/equipment.md) |

## Equipment: pantographs: `equipment/pantographs/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `dpp-dpkontakt-2016-02/` | staff magazine: ice on the wire, priority at signals | 32 | journalism with engineers, B | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| `secheron-spl/` | tram pantographs | 8 | maker, B | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| stemmann-survey/, stemmann-wayback/ | pantographs, the Fb 800 | 24 + 1 page | maker, B | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| lekov-wayback/ (two pages) | the EPDE pantographs | 2 pages | maker, B | unknown | – | full | [equipment](../vehicles/equipment.md) |

## Equipment: seats and occupancy: `equipment/seats/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `pid-zkouska-obsaditelnosti-2016/` | how many fit a T3R.P, 14T, 15T | 40 | measured, A | part | [tram-equipment](../tram-equipment.md) | pp. 1–23; pp. 24–39 are photo cards | [equipment](../vehicles/equipment.md) |
| `skoda-15t-productsheet/` | 15T | 2 | maker, B | part | [tram-equipment](../tram-equipment.md) | full | [skoda-cegelec-noise](../vehicles/skoda-cegelec-noise.md) |
| fainsa-wayback/ (three PDFs, two pictures) | seats, references | 2 + 61 + 2 | maker, C | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| vogelsitze-wayback/ (two PDFs, four pictures) | the seat Pino, its parts | 8 + 16 | maker, C | part | [tram-equipment](../tram-equipment.md) | full | [equipment](../vehicles/equipment.md) |
| ster/ (a page, three pictures) | the seat 8MI | 4 files | maker, C | unknown | – | full | [equipment](../vehicles/equipment.md) |
| commons-interiors/ (three photos) | saloons of a 14T, T3, T3R.P | 3 images | photo, A | unknown | – | seen | [equipment](../vehicles/equipment.md) |

## Recordings: `audio/`

| document | what it is | size | kind, trust | read before 2026-12-24 | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `avc-2007-03-13-caletka-technika-tramvaji.mp3` | a talk on tram technology | 131 min | a lecturer’s talk, B | no | its slides are `theses/technika_tramvaji_darkblue.pdf` | no: a recording cannot be heard here | – |
| `avc-2007-12-04-caletka-typy-vozu.mp3` | a talk on tram types | 161 min | a lecturer’s talk, B | no | its slides are `other/caletka-2007-tramvajove-vozy-ng.pdf` | no: the same | – |
| `oskar-60hz-350hz-t6a5.ogg` | a synthetic tone, 60 Hz then 350, imitating a T6A5’s chopper | 2.7 s | made by hand, C | unknown | [tram-equipment](../tram-equipment.md) | its spectrum; it calibrates nothing | – |
| `oskar-porucha-blok-dveri.wav` | a car whose door interlock fails, telephone quality | 58 s | recording, A | unknown | [tram-equipment](../tram-equipment.md) | no: only its format. It needs a listener | – |
