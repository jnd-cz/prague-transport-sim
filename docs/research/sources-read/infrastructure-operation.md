# What has been read: infrastructure and operation

The section of `docs/research/sources-read.md` (the index, #1532) for `signals`, `overhead`, `dpp`, `norms`, `tsk` and `operators` in `raw/reference/`,
read on 2026-12-24 (#1531). The columns are explained there. “Read before” is judged from what the repository and the notes cite, so it is a
lower bound. What the documents say against the game is in [infrastructure-operation-vs-ours.md](../infrastructure-operation-vs-ours.md).

## Counts

A row is a document; a norm and its text copy are one, a folder of pictures is one.

| | documents | read in full before | read in full today, in part before | read in full today, not at all before (or unknown) | still read in part |
|---|---|---|---|---|---|
| Operator's rules and exams: `dpp/` | 20 | 2 | 11 | 7 | 0 |
| Operators elsewhere: `operators/` | 5 | 3 | 1 | 1 | 0 |
| Law, technical conditions and signals: `signals/` | 27 | 3 | 14 | 8 | 2 |
| Overhead line: `overhead/` | 14 | 3 | 7 | 3 | 1 |
| Norms: `norms/` | 3 | 0 | 3 | 0 | 0 |
| The city's yearbook and the passenger surveys: `tsk/`, `operators/pid-pruzkumy/` | 3 | 0 | 1 | 0 | 2 |
| **all** | 72 | 11 | 37 | 19 | 5 |

## What is still unread, and why

- **Siemens' catalogue**: about 590 of its 847 pages, railway and high-voltage parts a tram line does not have. No need seen.
- **Decree 294/2015**, annexes 1 to 7: the road signs, only searched for trams, rails and stops. Worth reading when road signs are placed.
- **The two passenger surveys**: the tables of the single lines. They were summed by a script; whoever sets passengers per stop
  should take them from there, not read them.
- **The ministry's index page** of technical conditions: only the entries of TP 81.
- Some drawings and photos were not seen as pictures where the text said enough; "read now" says which pages were.

**Documents that others lean on and the store does not hold:** ČSN 28 0318 (the tram's clearances and their widening in curves),
ČSN 73 6405 and 73 6412 (track geometry), ČSN 73 6021 (where signal heads stand), ČSN 33 3516 (overhead line), TP 133 (road marking).

## Operator's rules and exams: `dpp/`

| document | what it is | size | trust | read before | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `dpp/predpis_d1-2_20260201.pdf` | DPP's rule book for running and signals, in force from 1 September 2025 | 62 p. | A, operator's rule | part: the clauses the three digests cite, drawings p. 38–58 | #211, #1056, #1254, #1521; `truth.json` `operation` | full | [D 1/2](../prazsketramvaje/rules-d1-2.md), [signals](../prazsketramvaje/signals.md), [switches](../prazsketramvaje/switches.md) |
| `dpp/testy_d1_1_pps_20260201.pdf` | exam set on the operating rules, 206 questions, right answers marked | 41 p. | A, operator's exam key | part: questions on speeds and points | #211, #380; `truth.json` `operation` | full, with the drawings | [driver exams](../dpp-driver-exams.md) |
| `dpp/testy_d1_2_psp_20260201.pdf` | exam set on the road traffic rules for tram drivers, 165 questions | 38 p. | A for DPP's teaching, B for the road act itself | no | – | full, with the drawings | [driver exams](../dpp-driver-exams.md) |
| `dpp/testy_d1_0_skladba_20260201.pdf` | what a D1 exam is made of | 1 p. | A, operator's | no | – | full | [driver exams](../dpp-driver-exams.md) |
| `dpp/testy_d8_0_skladba_20260201.pdf` | the same for the historic tram's driver | 1 p. | A, operator's | no | – | full | [driver exams](../dpp-driver-exams.md) |
| `dpp/testy_d8_1_ridic_historicky_20260201.pdf` | exam set for a historic two-axle tram | 5 p. | A, operator's exam key | no | – | full | [driver exams](../dpp-driver-exams.md) |
| `dpp/testy_d1_4_technicka_priprava_20260201.pdf` | technical exam, 150 questions, from September 2025 | 24 p. | A, operator's exam key | part: the T3's questions | [t3.md](../prazsketramvaje/t3.md), [t3-cab.md](../prazsketramvaje/t3-cab.md) | full, text | [technical exams](../dpp-technical-exams.md) |
| `dpp/testy_d1_4_technicka_priprava_20170430.pdf` | the same exam of 2017, 205 questions | 27 p. | A, superseded | part: one question | [t3-cab.md](../prazsketramvaje/t3-cab.md) | full, text | [technical exams](../dpp-technical-exams.md) |
| `dpp/testy_d1_4_technicka_priprava_52t_20260201.pdf` | technical exam, 52T | 6 p. | A, operator's exam key | no | – | full, text | [technical exams](../dpp-technical-exams.md) |
| `dpp/testy_d1_4_technicka_priprava_kt8d5_20260201.pdf` | technical exam, unrebuilt KT8D5 | 5 p. | A, operator's exam key | part (cited without pages) | [tram-types.md](../tram-types.md) | full, text | [technical exams](../dpp-technical-exams.md) |
| `dpp/testy_d1_4_technicka_priprava_t3zr_20260201.pdf` | technical exam, T3 with accelerator | 4 p. | A, operator's exam key | full | `truth.json`, [t3-accelerator.md](../prazsketramvaje/t3-accelerator.md) | full, text | [technical exams](../dpp-technical-exams.md) |
| `dpp/testy_d1_technika.pdf` | technical exam, about 2010, 175 questions | 22 p. | A, superseded | no | – | full, text | [technical exams](../dpp-technical-exams.md) |
| `dpp/testy_d1_technika_15t.pdf` | technical exam on the 15T, about 2011 | 6 p. | A, superseded | no | – | full, text | [technical exams](../dpp-technical-exams.md) |
| `dpp/testy_d1_technika_20120101.pdf` | technical exam of January 2012, 217 questions | 27 p. | A, superseded | part: a few questions | [t3-cab.md](../prazsketramvaje/t3-cab.md), [tram-equipment.md](../tram-equipment.md) | full, text | [technical exams](../dpp-technical-exams.md) |
| `dpp/ucebnice_14t.pdf` | driver's textbook 14T, April 2010 | 16 p. | A, operator's textbook | part: p. 7–8, 10 | [tram-equipment.md](../tram-equipment.md), [tram-types.md](../tram-types.md) | full; pictures of p. 5–12 | [technical exams](../dpp-technical-exams.md) |
| `dpp/ucebnice_15t.pdf` | driver's textbook 15T, July 2012 | 16 p. | A, operator's textbook | part: p. 2, 12 | [articulated-trams.md](../articulated-trams.md), [tram-equipment.md](../tram-equipment.md) | full; pictures of p. 5–14 | [technical exams](../dpp-technical-exams.md) |
| `dpp/ucebnice_kt8d5rn2p.pdf` | driver's textbook KT8D5R.N2P, May 2009 | 12 p. | A, operator's textbook | part: lever, mass, length | [tram-types.md](../tram-types.md) | full | [technical exams](../dpp-technical-exams.md) |
| `dpp/ucebnice_t6a5.pdf` | driver's textbook T6A5, May 2009 | 15 p. | A, operator's textbook | part: lever steps, currents | [tram-types.md](../tram-types.md) | full, text | [technical exams](../dpp-technical-exams.md) |
| `dpp/oskar-15t-2011.pdf` | DPP's handbook of the 15T, March 2011, a scan | 16 p. | A, superseded by the textbook | part: ramp, tones, one drawing | [tram-equipment.md](../tram-equipment.md) | full, from pictures | [technical exams](../dpp-technical-exams.md) |
| `dpp/k2-7000-technicke-detaily.pdf` | sheet on the K2 no. 7000 | 1 p. | B, for the public | full | [tram-types.md](../tram-types.md) | full | [technical exams](../dpp-technical-exams.md) |

## Operators elsewhere: `operators/`

| document | what it is | size | trust | read before | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `operators/dpmb-2022-08-19-k2.pdf` | Brno's press release on the K2 no. 7000 | 2 p. | B, press | full | [tram-types.md](../tram-types.md) | full; nothing on operation | [technical exams](../dpp-technical-exams.md) |
| `operators/dpmb-2022-11-10-k2.pdf` | a second release on the same car | 2 p. | B, press | full | [tram-types.md](../tram-types.md) | full; nothing on operation | [technical exams](../dpp-technical-exams.md) |
| `operators/dpmk-2020-obnova-elektricek.pdf` | Košice, proposal for new trams, 2020 | 15 p. | B, plan of another operator | part: the fleet | [tram-types.md](../tram-types.md) | full | [technical exams](../dpp-technical-exams.md) |
| `operators/mvb-2021-typenblatt-kt4d.pdf` | Magdeburg's type sheet KT4D | 1 p. | A, operator's sheet (elsewhere) | no | – | full | [technical exams](../dpp-technical-exams.md) |
| `operators/mvb-typenblatt-t6a2.pdf` | Magdeburg's type sheet T6A2 | 1 p. | A, operator's sheet (elsewhere) | full | [tv1-tv3.md](../tv1-tv3.md) | full | [technical exams](../dpp-technical-exams.md) |

## Law, technical conditions and signals: `signals/`

| document | what it is | size | trust | read before | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `signals/docs/ds173.pdf` | decree 173/1995, operating order of railways, trams included; text of 9 January 2024 | 92 p. | A, law | part: the distant signal | #1234, #1521 | full, text (the drawings are apart; the railway tables of p. 44–50 not value by value) | [decree 173](../decree-173-tram-operation.md) |
| `signals/docs/ds173-drawings/` (26 pictures) | the decree's drawings, one sheet of them the tram signs; fetched 2026-12-24 | 521 KB | A, law | no | – | full, as pictures | [decree 173](../decree-173-tram-operation.md) |
| `signals/docs/ssz-tram-preference-2026-11-10.pdf` | a private site's list of the tram network's installations with their preference, 10 November 2026; fetched 2026-12-24 | 262 rows | B, careful private list | no (its older table was, from the web) | #33 (from the web) | full, text | [TSK](../signals-tsk-practice.md) |
| `signals/docs/tp81-2015.pdf` | TP 81, design of traffic signals, 3rd edition | 177 p. | A, national guidance | part: printed p. 13, 21–29, 61–62, 71, 74, 93, 157–164 | #33, #1234 | full, text; 34 pages as pictures | [TP 81](../signal-design-tp81.md) |
| `signals/docs/tp81-2018-dodatek1.pdf` | its amendment 1, cyclists' signals | 15 p. | A, national guidance | part: 8.2.2 | #1234 | full, with pictures | [TP 81](../signal-design-tp81.md) |
| `signals/docs/tp81-2024-dodatek2.pdf` | its amendment 2, alternating traffic at works | 21 p. | A, national guidance | no | – | full, text | [TP 81](../signal-design-tp81.md) |
| `signals/docs/vyhl-294-2015.html` | decree 294/2015 on road signs and signals, text of 1 July 2025 | 383 KB | A, law | part: annex 9 | #1234 | part: § 1–29 and annexes 8–16 full; annexes 1–7 (road signs) filtered for trams and stops | [TP 81](../signal-design-tp81.md) |
| `signals/docs/decree/` (12 pictures) | the decree's drawings of the tram signals S 15a–g and three car signals | 421 KB | A, law | full | #1234 (signal models) | no: seen before | [signals](../prazsketramvaje/signals.md) |
| `signals/docs/cmadz-ns20-prenosna.pdf` | trade sheet on portable signals | 2 p. | B, restates standards | no | – | full | [TP 81](../signal-design-tp81.md) |
| `signals/docs/cmadz-rs18-rev1.pdf` | trade sheet on signal heads: sizes, classes | 2 p. | B, restates standards | part: p. 2 | #1234 | full | [TP 81](../signal-design-tp81.md) |
| `signals/docs/pjpk-tp.html` | the ministry's index of technical conditions | 221 KB | A, index | no | dates TP 81's edition | part: the entries of TP 81 | [TP 81](../signal-design-tp81.md) |
| `signals/findings.md` | our own notes for the signal models, 23 December 2026 | 21 KB | own record | full | #1234 | full | – |
| `signals/photos/` (26 and their index) | photos of Prague signals from Commons, 2006–2020 | – | A, photos | full (described one by one in the index) | #1234 | index only | – |
| `signals/docs/tsk-servis-ssz.pdf` | TSK's service contract for Prague's signals, 2022, with the list of installations | 110 p. | A for what is owed and what exists | part: the parts list | #1234 | full | [TSK](../signals-tsk-practice.md) |
| `signals/docs/tsk-rad-udrzby-2026.pdf` | order of preventive maintenance of signals, 2026 | 9 p. | A, the city's order | no | – | full | [TSK](../signals-tsk-practice.md) |
| `signals/docs/azd-jinocany-ssz.pdf` | design of two walkers' crossings, Jinočany, 2021 | 9 p. | B, analogue | part: head heights | #1234 | full, text; p. 7–9 as pictures | [TSK](../signals-tsk-practice.md) |
| `signals/docs/chrastava-ssz.pdf` | design of one walkers' crossing, Chrastava, 2017 | 23 p. | B, analogue; the post's drawing is exact | part: head heights | #1234 | full, text; p. 1, 3, 14–23 as pictures | [TSK](../signals-tsk-practice.md) |
| `signals/docs/brno-vykaz.pdf` | list of works for a tram junction in Brno, 2017 | 17 p. | B, analogue | part: tram heads | – | full | [TSK](../signals-tsk-practice.md) |
| `signals/docs/katalog-stozaru-ssz.pdf` | Hradec Králové's catalogue of posts and heads, 2018 | 14 p. | B, analogue, no sizes | part | – | full, text; 6 pages as pictures | [TSK](../signals-tsk-practice.md) |
| `signals/docs/siemens-led-navestidlo-mhd.pdf` | maker's leaflet, head for public transport | 2 p. | B, maker's | part | #1234 | full | [TSK](../signals-tsk-practice.md) |
| `signals/docs/futurled3.pdf` | maker's leaflet, LED lamps | 6 p. | B, maker's | part | #1234 | full | [TSK](../signals-tsk-practice.md) |
| `signals/docs/swarco-alustar-apm.pdf` | maker's sheet, aluminium heads | 5 p. | B, maker's | no | – | full; nothing used | – |
| `signals/docs/swarco-alustar-brochure-us.pdf` | the same for America | 2 p. | B, maker's | no | – | full; nothing used | – |
| `signals/docs/swarco-futurit-standard.pdf` | maker's leaflet, heads | 2 p. | B, maker's | part | #1234 | full; nothing new | – |
| `signals/docs/yunex-yulux2-cz.pdf` | maker's leaflet, LED heads | 9 p. | B, maker's | part: colours | #1234 | full | [TSK](../signals-tsk-practice.md) |
| `signals/docs/fpren-12368-2015.pdf` | draft European standard for signal lamps | 46 p. | B, a draft | part: cl. 6.2, table 12 | #1234 | full | [TSK](../signals-tsk-practice.md) |
| `signals/docs/wiki-signaly-tram.json` | Czech Wikipedia on tram signals | 32 KB | C, a lead | no | – | full | [TSK](../signals-tsk-practice.md) |

## Overhead line: `overhead/`

| document | what it is | size | trust | read before | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `overhead/docs/jdct-standardy-mr-tv.doc` | DPP's requirements for substations, overhead line and point control; annex of a tender, undated | Word, no pages | A, operator's requirement for new equipment | part: the section on the line | #1234 | full | [overhead](../overhead-line-standards.md) |
| `overhead/docs/krstc-107331-pozadavky.doc` | the same for trolleybus lines | Word, no pages | A, the same | part: masts | #1234 | full | [overhead](../overhead-line-standards.md) |
| `overhead/docs/smlouvy-17793820-depot-tz.pdf` | technical report on the overhead line of **Plzeň's** depot Slovany, 2019 (taken for DPP's before) | 12 p. | B, analogue | part: p. 11 | #1234 | full | [overhead](../overhead-line-standards.md) |
| `overhead/docs/olomouc-dpmo-standardy.pdf` | standards of Olomouc's operator, 2020 | 172 p. | B, analogue | part: masts p. 157–161, arm, stagger | #1234 | full, text; the drawings as pictures | [overhead](../overhead-line-standards.md) |
| `overhead/docs/elzel-trakcni-vedeni-jas.pdf` | builder's leaflet on railway lines | 8 p. | B, maker's | part: spans | #1234 | full | [overhead](../overhead-line-standards.md) |
| `overhead/docs/elzel-klarov.html` | builder's page on Klárov – Štefánikův most, 2006 | 94 KB | B, press | full | #1234 | full | [overhead](../overhead-line-standards.md) |
| `overhead/docs/elzel-mhd.html` | builder's parts list, page 1 of 3 | 416 KB | B, maker's | part | – | full, what is saved | [overhead](../overhead-line-standards.md) |
| `overhead/docs/elektroline-list66.html` | Elektroline's catalogue, a menu without data | 153 KB | – | unknown | cited by #1234, but the pages cited are not saved | full: menus only | [overhead](../overhead-line-standards.md) |
| `overhead/docs/elektroline-list67.html` | Elektroline's catalogue, a menu without data | 59 KB | – | unknown | cited by #1234, but the pages cited are not saved | full: menus only | [overhead](../overhead-line-standards.md) |
| `overhead/docs/elektroline-list95.html` | Elektroline's catalogue, a menu without data | 68 KB | – | unknown | cited by #1234, but the pages cited are not saved | full: menus only | [overhead](../overhead-line-standards.md) |
| `overhead/docs/brno-t07p1.pdf` | Brno's standard T07, annex 1, in force from May 2022 | 172 p. | B, analogue; its heights and slopes quote a national standard | part: p. 17, 43, 78–79, 169–172 | #1234 | full, text (p. 63 unreadable); 9 pages as pictures | [Brno, Siemens](../overhead-line-brno-siemens.md) |
| `overhead/docs/siemens-contact-line-material.pdf` | Siemens' catalogue of contact line equipment, 2021 | 847 p. | B, maker's, exact in sizes | part: p. 137, 411, 638–641 | #1234 | part, about 260 pages: the general part and the kinds of parts a tram line has; not the railway cantilevers, AC equipment, single clamps and tools | [Brno, Siemens](../overhead-line-brno-siemens.md) |
| `overhead/findings.md` | our own notes for the support models, 23 December 2026 | 15 KB | own record | full | #1234 | full | – |
| `overhead/photos/` (24 and their index) | photos of Prague's supports from Commons, 1897–2016 | – | A, photos | full (described one by one in the index) | #1234 | index only | – |

## Norms: `norms/`

| document | what it is | size | trust | read before | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `norms/CSN_73_6110_2006.pdf`, its `.txt` | ČSN 73 6110, design of local roads | 128 p. | A, norm for new design | part: chapters 3, 7–9, crossings | #512; `truth.json`, `tools/street_profile.py`, `tools/kerbs.py` | full, text; 8 pages as pictures | [norms](../norms-streets-stops.md) |
| `norms/CSN_73_6110_Z1_2010.pdf`, its `.txt` | its amendment Z1 | 24 p. | A, norm | part: kerbs | [knowledge](../../knowledge.md) | full, text; 2 pages as pictures | [norms](../norms-streets-stops.md) |
| `norms/CSN_73_6425-1.pdf`, its `.txt` | ČSN 73 6425-1, stops | 52 p. | A, norm for new design | part: chapter 7, 6.2.2 | #512, #252; `tools/ground_mesh.py` | full, text; p. 34–51 as pictures | [norms](../norms-streets-stops.md) |

## The city's yearbook and the passenger surveys: `tsk/`, `operators/pid-pruzkumy/`

| document | what it is | size | trust | read before | used by | read now | digest |
|---|---|---|---|---|---|---|---|
| `tsk/rocenka-dopravy-2025.pdf`, its `.md` | TSK's transport yearbook 2025 | 88 p. | A, the city's counts | part, by subject | [prague-traffic-2025.md](../prague-traffic-2025.md), #33 | full but p. 2, a picture | [TSK](../signals-tsk-practice.md) |
| `operators/pid-pruzkumy/2016_TRAM_sbornik.pdf` | count of all day trams, November 2016 | 176 p. | A for that day | part: summary, samples | [tram-operation-data.md](../tram-operation-data.md) | part: p. 1–15, 153–163, 166; the other lines' tables only summed by a script | [TSK](../signals-tsk-practice.md) |
| `operators/pid-pruzkumy/2018_TRAM_a_BUS_NOCNI_PROVOZ_sbornik.pdf` | count of all night lines, November and December 2018 | 245 p. | A for two weekend nights | part: summary | [tram-operation-data.md](../tram-operation-data.md) | part: p. 1–21, 235–245; the other lines' tables not read | [TSK](../signals-tsk-practice.md) |
