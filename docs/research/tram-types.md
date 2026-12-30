# Other tram types: equipment, documents and the build order (#959)

Research of 2026-12-01: read-only web research in two rounds, plus the documents in `raw/reference/` (snapshot
2026-12-01r).

**Verdict.** Besides the T3SUCS's TR 37, the project now holds the maker's equipment manuals of the KT8D5 (UA22P, in
full), the K2 (UA 12) and the Soviet T6B5 (UB26P, a TV3 relative), all scans; the UA 12 and UB26P step tables were read
on 2026-12-03 (#1007, §§ 2, 4), and the UA22P drive and ZVRZ tables on 2026-12-18 (#1420, § 4). It also holds the limits but not
the step tables of the TV Progress choppers that drive more than half of Prague's fleet; every other type needs
estimates, a ride or a book. **Build order:** the T2R first (the TR 37
unchanged), then the TV Progress class on the T3 body (T3R.P, T3R.PLF), the T3M, the TV3 cars from their manual
(KT8D5, T6A5), the KT8D5R.N2P on the KT8D5's body, the K2, the Škoda cars from rides, and last the KT4, the Ringhoffer
cars and the T1 and T2.

Tags as in [articulated-trams.md](articulated-trams.md): **[S]** stated by the cited source, **[D]** derived (the basis
is given), **[E]** estimate, **[?]** not found. A held document is cited by its path under `raw/reference/` (its row
is in `raw/reference/SOURCES.md`); "online, not held" gives the URL. The running gear (bogies, joints, positions) of
the KT8D5, K2, KT4, 14T, 15T and 52T is in [articulated-trams.md](articulated-trams.md) and not repeated here. The
project's TR 37 model is `src/tr37.js`, derived in [prazsketramvaje/t3-accelerator.md](prazsketramvaje/t3-accelerator.md).
Prague fleet counts are DPP's of 1 Jan 2026 (the 52T's of 18 Dec 2025). Round 2 corrects round 1 in three places: the
UA22P and T3SU sets are not lost (their host needs current TLS, §10); the DPP T3 textbook was held without a row; not
every T3R.P has the CDC 100B container (§5).

## 1. The types at a glance

| Type | Prague then → now | Equipment and controls | Motors | Held (main) | Missing → where | Verdict |
|---|---|---|---|---|---|---|
| **T3, T3SU, T3SUCS** | 6101–6992, 7001–7292 → T3 6921, 6312 and T3SUCS 7290, 7122 ridden on line 23 | ČKD TR 37: pedals HG 14, drive 0–5, brake 0–7; accelerator 99 positions | 4 × TE 022 | `raw/reference/ckd-t3su/`; `raw/reference/books/ivanov-1977-tramvajnye-vagony-t3.pdf`; rides | brake steps 1–4 from the Soviet table (§2, #1015) | The existing model |
| **T2R** | 6003, 6004 (DPP's since 2018) → retro line 23 | TR 37 from the T3 | 4 × 40 or 44 kW; wheels 640 mm, wheelbase 1,900 mm | `raw/reference/ckd/t2-leaflet.pdf`; rides of both cars | gear ratio, mass → fit to the rides | **Build now** |
| **K2** | 1966 prototypes → 7000 (ex Bratislava) on lines 23, 42 since Feb 2023 | ČKD UA 12, an adapted TR 37: 2 pedals of 5 steps each, a push-button sixth; drive step 1 a manoeuvre step; an accelerator of 2 × 99 steps (§ 2) | 4 × TE 022; a bogie's two in series, the bogies in parallel | `raw/reference/dpp/k2-7000-technicke-detaily.pdf`; ČKD's UA 12 manual in Russian `raw/reference/ckd/ua12-k2-elektrooborudovanie-ru.djvu` (read 2026-12-03) | currents read off 1967 curves; rides of 7000 or Bratislava's 317 | From the manual |
| **KT4** | prototypes tested 1973–74 → never in service | ČKD OA22, 101 positions; 5 pedal steps, step 1 240 A; 30–60 A preparation | 4 × TE 022(H), 40–45.5 kW [conflict] | `raw/reference/books/rozvodiuk-2017-energospozhyvannia.pdf`; `raw/reference/web/depo-vn/kt4su.html` | steps 2–5, brake steps → ČKD KT4SU manuals (not online), Köhler 2009 | Estimates; no Prague service |
| **T3M** (T3M2-DVC) | 8005–8106 (1976–81), 8003 → 13 | ČKD TV1: two choppers, 25–400 Hz; pedals as set-points; ammeter 100–520 A drive, 80–360 A brake, 0 A coasting | 4 × TE 022 [D] | `raw/reference/DPP_ucebnice_T3.pdf`; Krupička; rides of 8088 | pedal-to-set-point map → NDK books; no TV1 manual is known | Estimates |
| **T6A5** | 8601–8750 → retired 19 Jun 2021 | ČKD TV3, regulator GC 56P; hand lever 7 drive (130–550 A), 0, 7 brake (110–440 A), 8–9 rail brakes | 4 × TE 023 A01, 45 kW, 300 V, 175 A | `raw/reference/dpp/ucebnice_t6a5.pdf`; the UA22P set (same regulator family) | gear ratio | Build from the TV3 class |
| **KT8D5** | 9001–9048 → all rebuilt as R.N2P; DPMK Košice ran 11 originals in 2020 | ČKD UA22P (TV3): regulator GC23PC, controller HH84/HH99, 4 choppers PE15A-B; 7 drive steps of 60–330 A per motor group | 8 × TE 023, 45 kW | `raw/reference/ckd-kt8d5/` (the maker's full manual) | 330 A request vs 300 A PE15 rating | **Documented in full** |
| **T3R.P, T3R.PV, T3R.PLF** | from 2000 → 298 and 76 | TV Progress: one IGBT container per bogie (CDC 100B, 100BP; PLF 161P NF); pedals, 7 + 7 coded steps, about 35 positions by depth; drive 60–250 A, brake 48–200 A per bogie | 4 × TE 022 kept | DPP T3 textbook pp. 15–21; `raw/reference/cegelec/` | position-to-current table → DPP, Electric Components; the analogue (RDC) cars as their own subtype (§5) | Estimates (narrow) |
| **KT8D5R.N2P** | from 2004 → 60 | 4 × TV Progress (CDC 130P); hand lever 7 drive, 0, 7 brake to parking, 2 rail-brake steps | 8 × TE 023, 45 kW | `raw/reference/dpp/ucebnice_kt8d5rn2p.pdf`; `raw/reference/theses/sihlovec-2017-cvut.pdf` | as the T3R.P; gear ratio [conflict] | After the T3R.P, on the KT8D5's body |
| **14T, 15T, 52T** | → 55, 250, 20 | Škoda three-phase drives: stepless lever, tempomat, ED brake to standstill | 6 × 90 kW; 16 × 46.6 kW PMSM; [?] | DPP textbooks (14T, 15T), the 52T test, Škoda sheets | effort and braking → rides with an accelerometer | Estimates, later |
| **Ringhoffer "ponorka"** 3005–3068 | 64 cars, 1935–42 → 3062 on line 41 | direct drum controllers: 9 drive / 7 brake (Škoda) or 9 / 8 (ČKD) notches | 2 × TM 28/42, 55 kW hourly | `raw/reference/dpp/testy_d8_1_ridic_historicky_20260201.pdf`; Linert 1975 | resistances, gearing, wheels → Linert 1996, Fojtík & Mara | Estimates (a direct-control class) |
| **T2** (TR 36), **T1** (TR 32) | prototypes 6001, 6002 → 6002 a museum car; 5001–5133 → 5001, 5002 | TR 36: 5 drive and 5 brake current steps, parking, a 2-step track brake; TR 32 [?] | 4 × 44 kW (T2, ČKD leaflet) | the T2 leaflet; `raw/reference/books/linert-1975-dopravni-prostredky.pdf` | positions, currents → Mara 2001 (NDK), Mara's T2 book | Needs a book |
| **T5C5** (Budapest) | prototypes 8011, 8012 tried in Prague 1978 | ČKD contactors notched by an electronic unit, series-parallel; lever 7 drive, 7 brake current set-points | 4 × 45 kW, a bogie's two in series | `raw/reference/bkv/` | gear ratio | A reference, not a build |
| **T3D, T4D** (DDR) | — | TR 37 family ("UB 13" on forums); a Steuerschalter for sets | 4 × TE 022 | `raw/reference/web/strassenbahnforum/`; the CVAG report | notch currents from a document | Not a Prague car |
| Others | T3R.E 6554 (TV Europulse, one car); TV8 cars 8200, 8201; T3 Coupé; VarioLF (never in Prague) | — | — | — | — | Not worth building |

## 2. Accelerator cars: the TR 37 and its relatives

**Held for the T3 family** [S]: the ČKD T3SU set `raw/reference/ckd-t3su/` (the model's source); the 1977 book
`raw/reference/books/ivanov-1977-tramvajnye-vagony-t3.pdf` (a scan without text; contact tables p. 236: drive 0–5, brake
0–7 with 5 latched and 6 the rail brake, contacts ZR4, ZR5, ZR3 at accelerator positions 80, 90, 95; Table 1 p. 7:
1.8 m/s² starting and service braking empty, 2.3 m/s² emergency, 65 km/h at 600 V, 17.0 t, gears 1:7.43, 1:7.36 or
1:9.36); `raw/reference/web/poezdvl/` (auxiliaries, protection, relays); all 11 Kharkov drawings in
`raw/reference/web/kharkov/`; Caletka's slides `raw/reference/other/caletka-2007-t3-schema.pdf` (quoting Jansa 1987);
CVAG's report `raw/reference/papers/cvag-2025-smartram-schlussbericht.pdf` pp. 15–24 (how the T3D-M drives: 40 A brake
preparation on releasing the drive pedal, a saw-tooth speed profile).

**The T3's limiting-relay table** (Ivanov 1977, Table 9, p. 137, PDF page 70 of
`raw/reference/books/ivanov-1977-tramvajnye-vagony-t3.pdf`; eltroll2.ru's T3SU relay page,
https://eltroll2.ru/tram/Tatra_T3SU_E8.php, shows the same table as image `Tatra_T3SU_E250.jpg` with the book's text, and
mobilnitabla's type table gives 140 / 170 / 210 / 250 / 340 A, its middles but for step 1's 138; #1007) [S], beside the model's currents
(`src/tr37.js`, car current):

| pedal position | regulating winding, V | relay setpoint drive / brake, A | car current drive / brake, A | model drive / brake, A |
|---|---|---|---|---|
| 0 | 24 | — | — / 30–60 (coasting) | — / 50 |
| 1 | 24 | 100–115 / 67–74 | 200–230 / 133–143 | 220 / 140 (160 until #1015) |
| 2 | 16 | 140–150 / 81–89 | 280–300 / 162–178 | 290 / 170 (211) |
| 3 | 12 | 171–189 / 100–110 | 342–378 / 200–220 | 360 / 210 (262) |
| 4 | 8 | 200–220 / 119–131 | 399–441 / 238–262 | 420 / 250 (306) |
| 5 | 0 | 240 (max) / 161–178 | 480 (max) / 323–357 | 480 / 350 |

- The relay's power winding carries only motors 3 and 4, so its setpoint is half the car's current; with no other
  winding fed it picks up at 480–500 A. The book's brake step 1 does not agree with itself: 67–74 A doubles to 134–148,
  its car current is 133–143 (read again on the page, #1015). Coasting, the preparation winding lowers it to 30–60 A [S, same page].
- [D] Every drive step of the model, brake step 5 and the preparation current fall in the table's ranges. Until #1015
  brake steps 1–4 lay 14–25 % above the middle of its ranges, inferred from the wiring diagram, since ČKD documents
  only step 5 (t3-accelerator.md § 2.2). In what follows "the model" is that one.
- **Which brake currents hold** (#1007). ČKD sets three points in the car: drive step 1 at 220–240 A (resistor RGR),
  drive step 5 at 460–480 A (the relay's spring) and brake step 5 at 340–360 A (`ckd-t3su/T3SU-26-Zkouseni.ve.voze.pdf`
  p. 4); part 19 leaves the relay's setting to the works (`T3SU-19-Omezovaci.rele.RC.36.pdf` p. 4) and gives no
  currents [S]. Brake steps 1–4 are in no ČKD part [?]. The table agrees with ČKD wherever both give a number (drive
  1–5, brake 5, coasting) and reads as a setting specification, nominal ± 5 % [D]. The model's steps scale drive by
  350 / 480; the same linear balance of the relay's coils misses drive step 1 by 26 % (t3-accelerator.md § 8.2) [D].
  The phone fixed in T3SUCS 7290 (`rides/gForce_2026-11-07_16-44-38.csv`), aligned with its GPS track (offset 1 s,
  correlation 0.55) and zeroed at each stand, reads the drive steps within about 0.1 m/s² of the model's. Its steady
  braking (≥ 2 s within ± 0.05 m/s²) lies most often at 0.19–0.25 m/s² (8 pieces, several holding speed down a
  descent) and 0.36–0.47 (10), then 0.65–0.71 (4) and 1.0 (1); 1.34–1.44 (3) adds the track or shoe brakes [S ride].
  Through the model's own current–deceleration curve (40 passengers) 140 / 170 / 210 / 250 / 340 A give about 0.27 / 0.38 /
  0.58 / 0.72 / 1.07 m/s² (0.22 on step 1 until #1015's review, a line drawn on below the old steps) and the model's steps 0.33 / 0.59 / 0.77 / 0.93 / 1.11; coasting gives about 0.07 [D]. Of the
  two levels the drivers used most, 0.36–0.47 is the table's step 2, which the model cannot make; 0.19–0.25 lies under
  every step of both, nearer the table's step 1 (0.27) than the model's (0.33), so it proves neither. **Verdict:**
  140 / 170 / 210 / 250 A on steps 1–4, the values of Jansa 1987 and the type tables inside Ivanov's ranges, with ČKD's
  350 A on step 5 [D]. The phone zeroed at a stand carries the
  stand's gradient (about 0.1 m/s² a per cent), and the T2R rides' phones drift too far to add to this.
  `tools/ride_log.py` reproduces these numbers (#1016). Taking each stand's grade from IPR's 1 m terrain at its GPS
  position out of its zero leaves the 13 stands' biases no steadier (their spread 0.34 → 0.42 m/s²) [D]: the terrain
  does not give a stand's grade well enough, and a barometer's recording is still to try. Krupička 2017
  (Tab. 1, p. 12, held) lists drive 220 / 290 / 360 / 420 / 480 max. A (ČKD: step 1 at 220–240, step 5 at 460–480)
  and brake 140 / 170 / 210 / **350** / 360 max. A [S]: step 4 at 350 A beside step 5's 360 is probably 250 mistyped
  [D].
- The same site, data that confirm the model [S; agreement D]: the accelerator's 95 resistor elements total 3.614 Ω,
  short-circuited at position 75 (`accBrake` 3.614 Ω); TE 022 windings 0.1050 Ω at 20 °C (the model assumes 0.11 Ω);
  TE 022 hourly rating 45 kW at 150 A and 1,750 rpm, 320 kg; the relay LO holds the electric brake down to 120 A, reached
  at 2–4 km/h (`loCurrent` 120 A).
- eltroll2's general-arrangement drawing of the T3SU (`Tatra_T3SU_A10.jpg`, online, not held) [S]: 15,104 mm over
  couplers, body 14,000 mm, 552 mm coupler overhang, 3,800 mm from the body end to the first pivot, pivots 6,400 mm,
  wheelbase 1,900 mm, roof 3,060 mm, coupler height 525 mm.

**The T4D's accelerator as former DDR staff describe it** (forum posts of 2006–2012, no document cited;
`raw/reference/web/strassenbahnforum/t155.html`, `t1614.html`, `t2242.html`,
`raw/reference/web/drehscheibe/5-4392701.html`) [S]: five pedal steps of 180, 240, 300, 380 and 460 A (operators set
the top near 450–470 A; some blocked it); the accelerator about 2.65 Ω, its 99 fingers run forward in drive and back
through four or six shunt steps [conflict]; no free-wheeling, the brake preparation holding 60–80 A or 50–70 A; the ED
brake down to about 3 km/h; 2–3 s from drive to brake; brake steps 1–5 service, 6 the rear bogie's track brakes, 7 all
[conflict with another post]; the Steuerschalter and how a B4D trailer's solenoid brakes are fed from the motor car
(t2242). [D] The forum's drive steps 1–4 lie below the Soviet table's: another operator's setting, or memory; check, do
not adopt. The preparation current is 40 A (CVAG), 30–60 A (the Soviet table, Rozvodiuk) or 50–80 A (forums):
probably a per-car relay setting.

**T2R.** A T2 body and bogies with the T3's TR 37, so the equipment model carries over [S cs.wiki; round 1]. ČKD's
leaflet `raw/reference/ckd/t2-leaflet.pdf`: tare about 17,500 kg, body 14,000 × 2,500 mm, bogie wheelbase 1,900 mm,
640 mm rubber-sprung wheels, 4 × 44 kW at 300 V, 65 km/h [S]. With the T3's motors at the same speed the gear would be
about 7.43 × 640 / 700 ≈ 6.8 [E]. Efremov 1970 (`books/efremov-1970-teoriya-mekhanicheskogo-oborudovaniya.djvu`, p.
371, read 2026-12-03, #1007) gives the T-2's gearbox as two-stage, a helical spur pair and a bevel pair, **7.36** in all
[S]: the Soviet cars' T-2, with nothing to say Prague's differ [D]. Fit the mass, and check the ratio, against the GPS
and accelerometer rides of 6003 and 6004 in `raw/reference/rides/`.

**K2.** Held: DPP's annex for car 7000 `raw/reference/dpp/k2-7000-technicke-detaily.pdf` (motor grouping; the whole
accelerator in circuit at starting, unlike the T2 and T3; the motor-generator cools the front bogie's motors, the rear
bogie has its own fan; the unmotored middle bogie has disc and rail brakes) [S];
`raw/reference/web/imhd/k2-bratislava.html`; DPMB's releases `raw/reference/operators/dpmb-2022-*-k2.pdf`;
`raw/reference/web/bmhd/reko_k2.html`. The Sarajevo evaluation `raw/reference/other/mzv-2012-sarajevo-evaluace.pdf`
repeats the annex's wording for the K2YU, so it is not an independent source [D].
- Held since 2026-12-01: ČKD's Russian-language manual of the equipment set, "Комплект электрооборудования UA 12 для
  вагонов" (`raw/reference/ckd/ua12-k2-elektrooborudovanie-ru.djvu`, a DjVu scan, 14.9 MB, from eltroll2.ru's library),
  the only source found of the UA 12's steps; read 2026-12-03 with DjVu.js (#1007; notes in the session's
  `k2_ua12_manual.md`, pages are the DjVu file's) [S unless marked]:
  - **Circuit.** A bogie's two TE 022 always in series, the two bogies always in parallel, no series–parallel switch;
    both branches share one resistor chain (RM 0.7 Ω, RP 0.56 Ω, the accelerator's 2.65 Ω). The middle bogie has no
    motors and brakes by its shoe brake (p11).
  - **Accelerator OA 16.** A start takes two strokes of 99 steps, each 5 ± 0.5 s at 24 V (p68): the forward stroke cuts
    the resistance out, the return stroke brings in four field-shunt steps. Braking uses both strokes, 198 steps.
  - **Steps**, motor current read off ČKD's 1967 traction curves (pp. 15–18; gear 8.77 on them, wheels 700 mm), ± 5 A:

    | Step | Drive pedal (of 40°) | Drive | Brake pedal | Brake |
    |---|---|---|---|---|
    | 1 | 7–20°, manoeuvre (RP stays in) | 180 A | 5–11.5° | 170 A |
    | 2 | 20–25.5° | 280 A | 11.5–16° | 220 A |
    | 3 | 25.5–32° | 335 A | 16–20.5° | 252 A |
    | 4 | 32–36° | 420 A | 20.5–24° | 312 A |
    | 5 | 36–40° | 480 A | 24–27°, parking | 362 A |
    | 6 | push-button | 540 A | push-button | 404 A |

  - **Braking.** Coasting holds about 40 A in the motors; the shoe brake takes over when the brake current falls below
    120 ± 5 A (relay LO, p97), no speed stated; the middle bogie's shoe brake from brake step 2; the track brakes at
    33°, 35° and 37°, rear, middle and front bogie. The line contactor's overload relay trips at 750 ± 20 A.
  - **Unclear:** the switching table on p178 has labels that look swapped against the text, and one angle (BK8)
    differs; the pantograph's section is missing from the scan.
  Online, not held: Ivanov, Alpatkin, Ieropolsky,
  *Устройство и эксплуатация трамвая*, 2nd ed., covering the T-3 and K-2 (eltroll2.ru id 453) (§9.5).
- A second original K2 runs: Bratislava's 317 (ČKD 1971, a historic car since 1994, never generally overhauled, out in
  April 2026) [S, https://imhd.sk/ba/vehicle/415/CKD-Tatra-K2-317]. Sarajevo's 90 K2YU (201–290, 1973–83) had UA 12;
  the last were taken out after an accident in February 2026 [S MZV report p. 53; en.wiki].
- BAHOZA (Prague) replaced the limiting relay and the disc-brake regulator of Bratislava's unrebuilt K2s in 1997–98 [S
  imhd.sk]; an electronic limiting relay must encode the step currents [E].
- Missing: the step count, the currents, field weakening, the disc-brake regulator [?].

**KT4.** Held (M. P. Rozvodiuk, also transliterated Rozvodyuk): his 2012 book
`raw/reference/books/rozvodyuk-2012-pryskoryuvach.pdf` (OA22: 101 positions, 5 starting steps, 30–60 A preparation,
braking 1 → 101 then back), his 2011 article, `raw/reference/books/mokin-rozvodiuk-2005-modeli.pdf`,
`raw/reference/books/rozvodiuk-2017-energospozhyvannia.pdf`, `raw/reference/books/hrabko-shevchuk-2015-halmuvannia.pdf`,
`raw/reference/theses/lehtla-2006-taltech.pdf`, `raw/reference/web/depo-vn/kt4su.html`, the strassenbahn-online pages,
the MVB type sheet, SIGNAL 01/1996 and Köhler's corrections. Round 2 adds [S]:
- drive step 1 is 240 A (Rozvodiuk 2017 § 2.10 p. 64; per group or per car is not said); steps 2–5 [?];
- the KT4SU's TE 022 windings are the T3's (armature 0.0545, main poles 0.026, interpoles 0.0245 Ω; from ČKD's 1989
  KT4SU manual, Rozvodiuk 2017), so it is the same motor [D];
- the motor-generator SMD 5001 draws 8.16 kW and charges the battery at up to 50 A; the 24 V side gives 112 A
  (Rozvodiuk 2017 pp. 35–37);
- coasting downhill and gathering speed, the accelerator turns back and puts resistance in (Mokin and Rozvodiuk 2005);
- the original KT4 never coasts freely: a resistor keeps the motors magnetised (Lehtla 2006 Fig. 3.5, p. 92);
- Ukrainian brake tests: from 20 km/h on clean dry rail, a service stop within 12 m and an emergency stop within 5.5 m;
  mechanical braking alone below about 5 km/h (Hrabko and Shevchuk 2015 p. 29);
- depo.vn.ua: 4 × 45.5 kW continuous, 20.3 t, gear 1:7.43 for 65 km/h or 1:8.77 for 55 km/h (conflicts in §8).

Missing: steps 2–5 and the brake steps, which are in ČKD's *КТ4СУ. Описание и инструкция по уходу за
электрооборудованием* (1989, 231 pp.) and *Техническое описание … КТ4SU* (1988, 468 pp.), neither online, and in
Köhler 2009 § 6.2, pp. 52–57 (contents: https://www.kt4-buch.de/leseproben/KT4_Inhaltsverzeichnis.pdf).

## 3. Contactors notched by an electronic unit: the T5C5, a third family

BKV's tram-driver school publishes its type notes: Szeitl 2007 `raw/reference/bkv/t5c5-jegyzet.pdf`, Varga and Kustos
2003 `raw/reference/bkv/t5c5k-jegyzet.pdf`, the 2025 notes `raw/reference/bkv/t5c5k2-jegyzet-2025.pdf`; the body is ČKD's
`raw/reference/ckd/type-drawings/VT5C5.gif`. BKV wanted a hand controller and series-parallel and judged ČKD's chopper
immature, so the car got contactors notched by an electronic unit in place of the accelerator [S
https://villamosok.hu/nza/tatra/, online, not held]. Each lever position is a mode and a current sent to the unit, not
a resistance step [S Szeitl pp. 77–84]:

| position | mode | current limit, A | spring brake (RET), once every resistor is out |
|---|---|---|---|
| T (shunting) | series | 50 | |
| S1, S2, S3, S4 | series | 100, 140, 180, 200 | |
| P | parallel | 400 | |
| Sh | parallel, field weakened | 540 (maximum) | |
| F1 | brake | 180 (minimum) | none |
| F2, F3, F4 | brake | 200, 300, 400 | about 50 % force; released at 0 |
| F5 | brake | 500 (maximum) | full force; stays on at 0 |

- [S Szeitl] In series, once the resistors are out, the bridge contactor closes. T can be held: the unit rotates the
  resistors. The lever tilted left halves the starting current in drive, and freezes the current in brake (a hill hold).
  Drive to 0 is a "soft switch-off". The motors brake in cross-field connection; the spring brake applies at 3–5 km/h.
  The unit preselects resistors from speed, so a start or a brake from speed need not begin at the first step (§ 5.4.3).
  Wheel-spin halves the current; a slide drops it to 180 A, sands and applies the rear bogie's track brake. 15,640 mm,
  18,500 kg; 4 × 45 kW series motors at 300 V, a bogie's two in series; reverser 4–6 s; two-stage gearing, ratio [?].
- The T5C5K (an IGBT chopper rebuild) [S Varga and Kustos; 2025 notes]: 1,000 Hz up to 95 % duty; 7 drive and 5 brake
  set-points; regenerative braking first, the brake resistor switched in at 720–800 V; below 8 km/h the motors no longer
  excite; 1.8 m/s² empty, 1.3 m/s² loaded, emergency 3.1 m/s²; wheels 630–690 mm. [D] A cross-check for the TV Progress
  class (7 + 7 steps).

## 4. Thyristor choppers: TV1 (T3M) and TV3 (KT8D5, T6A5)

**T3M (TV1).** Held: `raw/reference/DPP_ucebnice_T3.pdf`, Krupička pp. 14–22 `raw/reference/theses/krupicka-2017-zcu.pdf`,
the rides of 8088 in `raw/reference/rides/`. They give [S]: two TV1 choppers, one per bogie, 25–400 Hz; 90 µF
commutation capacitors; a reed-relay potentiometer turning pedal travel into an almost stepless set-point; ammeter
ranges 100–520 A in drive and 80–360 A in braking, 0 A coasting; a roof brake resistor per bogie; two parking stages; no
anti-slip; no regeneration. The ČKD manual in Russian "with thyristor control" on eltroll2.ru (id 465), once taken for
a TV1 one, is the T6B5's UB26P (its file `T3MSU_EO_UB26P_-_1986`; below, T6A5), so no TV1 manual is known [S file
name]. Missing: the pedal-to-set-point map, the step count, the per-bogie limits, the ED fade-out speed [?].

**TV1 power schematic (#963, #1420).** [Krupička Fig. 4, p. 18](https://dspace5.zcu.cz/bitstream/11025/27560/1/BP_Krupicka.pdf#page=18)
shows one bogie [S]. Two series pairs in parallel share current through DT. C1 and L1 commutate the main switches,
C4 starts the brake, R4 is 4.25 Ω and J2 switches a resistive shunt. The detailed ETR regulator wiring remains open.
[DP kontakt, September 2016, pp. 14–15](https://www.dpp.cz/data/leaflets/documents/2020-04-17-12-05-55_09-Zari.pdf#page=14)
identifies TV3 as the successor. See the [circuit comparison and calibration tables](tv1-tv3.md) and
[interactive listening experiment](traction-lab/index.html) [E]. The lab runs separately from the game.

Three 1980 articles by its designers list schematics, in print only (not in the NDK, MZK
or the Czech Digital Library; the NTK probably holds them [E]) [S, the Czech article bibliography]:
- J. Ryant, A. First, "Regulační a silové obvody tyristorového pulsního měniče pro modernizaci tramvají typu T3",
  *Elektrotechnický obzor* 69 (1980) no. 4, pp. 215–219, 5 schematics;
- A. First, "Modernizace tyristorové výzbroje TV1 a její návrh na tramvajové vozy", *EO* 69 (1980) no. 7, pp. 406–411,
  7 schematics, 4 graphs, 2 tables;
- J. Ryant, "Regulační obvody tyristorového pulsního měniče pro modernizaci tramvají typu T3", *Elektrotechnik* 35
  (1980) no. 2, pp. 50–53, 8 schematics.

The circuit principle of the TV1's time is in ČKD's patents, held as the pages DEPATISnet serves (none names the TV1, so
the match is [D]):
- `raw/reference/patents/DE2115998C3/` (A. First, CS application 1970): driving and resistance braking with one chopper
  and two contactors; the motor a series motor in drive and self-excited in braking; the current held between a
  maximum and a minimum by switching the chopper, braking to almost standstill whatever the line voltage;
- `raw/reference/patents/GB1361301A/` (J. Jarolím, 1971): a main and a commutating thyristor with the commutating
  capacitor; a potentiometer sets the current; a hysteresis unit fires the main thyristor until the current reaches
  the set-point; a comparator caps the current at what the capacitor's charge can still commutate; transistor-level
  regulator drawings;
- `raw/reference/patents/DE2506649A1/` (P. Holub, 1974): the control set of interleaved two-phase choppers; its Fig. 5
  gives the switching frequency against the control voltage as a parabola, highest mid-range.

For the sound [D]: under hysteresis control the chopping frequency is about f ≈ D(1−D)·U / (L·ΔI) (D the duty), so it
rises from tens of hertz at the start to a ceiling near mid-duty and falls towards full conduction, as Krupička's
25–400 Hz range permits. Holub's Fig. 5 is for an interleaved design. TV1's parallel branches alone do not prove interleaving. A magnetic-pickup recording of T3M 8080 (YouTube, "tratoi", 2026,
https://www.youtube.com/watch?v=Yr-_eJywHCs) is described by its uploader as current hysteresis control with the
frequency clamped near 435 Hz and the current read every 0.333 ms [S]. Liberec's 2012 release on 8106 recalls the 1993
tests' 20 % energy saving and the car's "singing" tones when starting and braking
(`raw/reference/other/kraj-lbc-2012-t3m-8106.pdf`) [S]. About ten T3M2-DVC still ran in October 2026, two pairs
regularly [S, a video description]: their sound can still be recorded, not for long [D].

**KT8D5: the maker's manual is held.** `raw/reference/ckd-kt8d5/` holds ČKD's UA22P documentation: 33 chapters in
`casti/` (61 files, chapter 24's regulator GC23P in 29 parts) and 10 diagrams in `schemata/`, ČKD's typescript scanned
in March 2008 [S file metadata]. None has a text layer, so they are read as images [D]. The parts that carry the driving
are the function and operation `raw/reference/ckd-kt8d5/casti/KT8D5-02-Funkce.a.obsluha.el.vyzbroje.UA22P.pdf` (34 pp.),
the controller `raw/reference/ckd-kt8d5/casti/KT8D5-10-Jizdni.a.brzdovy.radic.HH84.HH99.pdf`, the motor
`raw/reference/ckd-kt8d5/casti/KT8D5-03-Trakcni.motor.TE023.pdf` (13 pp.), the regulator GC23P (`KT8D5-24-00` to
`24-28` in the same folder; the set-point unit `KT8D5-24-15-Jednotka.ZVRZ-1C.pdf`, the Gray-coded steps
`KT8D5-24-23-Jednotka.ZDVN.pdf`), the chopper `KT8D5-25-Pulzni.menic.PE15A-B.pdf`, the brake resistor
`KT8D5-26-Brzdovy.odpornik.R1.pdf`, and the diagrams `raw/reference/ckd-kt8d5/schemata/UA22P_trakcni_obvody.pdf`,
`UA22P_spinaci_programy_radice.pdf` and `GC23PA_blokove_schema_regulatoru.pdf`.

**UA22P scans read for #1420 [S].** Ch. 02 pp. 5–9 gives the 7.36 gear ratio for its indicative table,
a 60 A start and about 250 A/s rise. J2 switches the inductive shunt near full conduction on steps 3–7.
Ch. 24-28 pp. 14–19 and 24-09 pp. 2–4 give full current bands of 40 A drive and 54 A brake.
Ch. 25 pp. 2–4 gives C1 60 µF, L1 60 µH and 0–400 Hz variable power switching. The 2 kHz pulses
trigger the gate. The top drive request exceeds the 300 A rating, so check the car's calibration before
treating 330 A as delivered current. See the [report](tv1-tv3.md) for conflicting figures and scan links.

Krupička's Tab. 7 (pp. 24–26) [S] agrees on drive steps of 60, 105,
150, 195, 240, 285 and 330 A per motor group, 7 brake steps, the field held below the armature current above 50 km/h,
the mechanical brake joining on brake steps 3–7 (stage 2 on 6–7). The MZV report pp. 56–57: one motor per axle, a
bogie's two in series on one converter, a cardan shaft and a **two-stage gearbox**, the saloon heated mainly by the
roof brake resistors, 38 t. Prague's cars braked into resistors; Miskolc's 212–217 regenerated
(https://villamosok.hu/miskolc/kt8d5.html). Online, not held: V. Kraus, *Tramvaj KT8D5* (Czech, pdf 50 MB, eltroll2.ru
id 1636). DPMK Košice had 11 unmodernised KT8D5 and 29 T6A5 in 2020, to be replaced by 30 new trams still being
tendered in 2026 (`raw/reference/operators/dpmk-2020-obnova-elektricek.pdf`; TED 447153-2026) [S]: the last operator
where driving a TV3 KT8D5 is current practice [D]. The body: `raw/reference/ckd/type-drawings/VKT8D5.gif`; DPP's test
of the original car: `raw/reference/dpp/testy_d1_4_technicka_priprava_kt8d5_20260201.pdf`.

**T6A5.** `raw/reference/dpp/ucebnice_t6a5.pdf` [S]: 7 drive steps of 130–550 A, 0, 7 brake steps of 110–440 A (7 parks),
spring-return 8 (rear rail brakes) and 9 (all); the ED brake to about 4 km/h; no mechanical brake on steps 1–2, stage 1
on 3–5, stage 2 on 6–7; the lever deflected right as a modifier; a rear station of 3 + 3 positions; no regeneration.
Its regulator GC 56P differs from the KT8D5's GC23PC only in the set-point unit, ZVRZ01B against ZVRZ01C (Krupička
p. 26) [S], so the UA22P manual documents the T6A5's regulator but for that unit [D]. Bratislava runs 58 T6A5 (until
about 2030, per its riders' forum) and Košice 29 (2020) [S]. The Soviet T6B5 (TV3 as UB26P), held since 2026-12-01:
ČKD's *Электрооборудование трамвайного вагона T6B5 (T3M)* (`raw/reference/ckd/t6b5-elektrooborudovanie-1982-ru.pdf`,
re-typeset; the file says 1982, the site's listing 1980) and ČKD's description, operation and repair of the UB26P, 1986
(`raw/reference/ckd/t3msu-ub26p-1986-ru.djvu`, a scan). The UB26P manual was read on 2026-12-03 with DjVu.js (#1007;
notes in the session's `t6b5_ub26p_manual.md`; DjVu pages) [S]:
- **Regulator GC23P**, as the KT8D5's (p13, p176). A bogie's two TE 023 always in series.
- **Steps**, per motor group (p22, checked on the page): drive **65 / 100 / 135 / 170 / 205 / 240 / 275 A**, set within
  a stated tolerance; braking the same × 0.855 (p24), about 56–235 A; the car's maxima 550 A starting, 470 A braking
  (p7). The current jumps to 40 A, then ramps at about 250 A/s; coasting leaves the fields at zero. The fields are
  shunted (J2) from step 3.
- **Braking.** The electric brake works to about 4 km/h; below it the mechanical brake applies by itself on brake steps
  3–7, its stage 2 only on 6–7; step 7 is the pedal's latched parking position; two further steps put on the rear, then
  the front track brakes, the second with the bell.
- **Chopper** (pp. 19, 182, 374–377). PE20A/B uses variable frequency up to 400 Hz. The lab estimates a full band
  of about 48 A from the faint p. 182, with separate drive and brake thresholds still unconfirmed. Ratings are at most
  200 Hz continuously in drive, 100 Hz in braking. Turn-off thyristor T2 with a 60 µH choke and a 60 µF capacitor; a 1
  mH, 600 µF line filter; a 3 mH smoothing reactor per motor circuit.
- **Static converter 2-UKSBR-DB**, as the KT8D5's: 400 Hz ± 20 % (p115, checked on the page), noise class N75, no fan.
- **Motors** TE 023 (p84–85): 45 / 24 kW, 300 V, 175 / 100 A, 1,720 / 3,910 rpm, at most 4,350 rpm; gear 1:7.36 (p7,
  p22).

Held since 2026-12-18 (#1420), from the maintainer: N. Tanygin, *Электрооборудование вагона Т-3М*, Barnaul 1993
(`raw/reference/books/tanygin-1993-elektrooborudovanie-t3m.pdf`; eltroll2.ru id 464). It is a typewritten teaching aid
of the Barnaul tram and trolleybus enterprise for drivers and electricians: circuit walk-throughs per mode,
fault-finding lists and an appendix of ČKD drawings. Its Т-3М is the T6B5 with the UB 26P, not Prague's T3M:
- PDF p. 66 is ČKD's high-voltage diagram of the UB 26P, 1-39-390126 rev. B, 29.11.84.
- Its drive steps (p. 14) are the UB26P manual's.

PDF page = printed + 8 from printed page 5. Read on 2026-12-18 from rendered pages and the OCR text layer. It fills
none of the T3M (TV1) gaps above. Against the UB26P notes it adds [S unless marked]:
- **Pedal travel to step** (p. 56, ČKD's switching programme redrawn): both pedals travel 0–35°. Drive steps 6 and 7
  begin at the printed 25° and 29°. The other angles are measured off the drawing, ±1.5° [D]:
  - drive steps 1–5 begin at about 3, 8, 12.5, 16 and 20°;
  - brake steps 1–7 begin at about 3, 6, 9, 12, 15.5, 18.5 and 21.5°;
  - the parking-latch contact BK10 closes at about 22°;
  - beyond the latch the rail brakes come on: the second bogie's at about 29°, then the first bogie's at about 32°,
    with the bell.
  The step reaches the regulator as a 3-bit Gray code on wires 216–218, shared by both pedals (pp. 35, 56). The typed
  table's row 3 duplicates row 7. ČKD ch. 24-15 p. 6 confirms 010 at 3 and 001 at 7. The ZVRZ-1B drive
  column multiplied by 50 A/V gives all seven T6B5 currents [D]. These angles belong to the T6B5.
- **Two cautions.** Prefer ČKD's variable ≤400 Hz to the 20–20,000 Hz printed on p. 13. Prefer C1 for
  turn-off (pp. 6, 13–15, 55) over C2 in the p. 30 fault text. C2 starts braking. See the
  [cross-checks](tv1-tv3.md#cross-checking-the-barnaul-book).
- **The electric brake's end** (p. 25). Spring-applied brakes are held off by solenoids through contactors BR1 and BR2,
  which the brake-lock relay LO holds. LO's low-voltage coil is cut from brake step 6. Its current coil holds it while
  the brake current is above 120 A, reached at about 4 km/h. Then both contactors drop and the car brakes fully on the
  mechanical brake. BR1 alone dropped feeds the solenoids through R101: a partial brake, stage 1 (p. 26).
- **Safety interlocks.**
  - Control switches on only with the brake pedal on its latch or the safety pedal BS held (pp. 17–18).
  - Releasing BS before the brake pedal reaches parking brakes the car as the emergency buttons do: rail brakes of
    both cars with the bell, and the full mechanical brake (p. 28).
  - The reset is the control switch VR to 2. VR must be held in 2 for at least 3 s, or the regulator's supply
    contactor drops (pp. 33, 36).
- **Traction needs the motor fan** (pp. 24, 38–39). The start signal passes the fan's relay. The 24 V fan runs while
  driving or with the brakes released, and stops 30 s after the car is held or line voltage is lost.
- **Slip and slide protection** by the regulator from four axle sensors, shown by lamp VSO. A slide also puts on the
  second bogie's rail brakes (pp. 28–29, 32, 48, 56). How the regulator acts on the current is not described.
- **Rail brakes:** two per bogie, from 24 V through 60 A fuses (pp. 27, 29).
- **Dead section:** an inverter charges the chopper's capacitors to 320–400 V from the battery when line voltage is
  lost (p. 54), so the electric brake can probably still start there [D].
- **Static converter** 600/26 V, working between 440 and 760 V of line voltage (p. 53).
- **The driver sees:**
  - a fault lamp on the desk with a buzzer and a silence button;
  - a side panel with line contactor, fan, regulator and converter lamps, overcurrent per bogie, slip and slide, and
    brake release per bogie, lit 3 s after release starts and held in memory (pp. 48–50).
- **Rear station:** 3 drive positions (steps 2–4) and 3 brake positions (steps 2, 4, 6), with a safety button held
  except at full brake (pp. 41–42).
- It gives the chopper frequency as "20–20000 Hz" (p. 13), legible but surely a typing error; keep the UB26P
  manual's 400 Hz.

ČKD ch. 03 pp. 2–3 gives TE 023 full-field 45 kW at 1,720 rpm, 300 V and 175 A. At 55% field the sheet
gives 24 kW at 3,910 rpm and 100 A. Keep these separate from the T6A2 fleet sheet's 45 kW at 3,910 rpm.
UB26P p. 7 and the original KT8D5 UA22P ch. 02 p. 6 use 7.36. Prague's T6A5 has a 7.43 hypoid gear.
See [motor curves and gearing](tv1-tv3.md#motor-and-gearing-comparison) and
[the T6B5 in the lab](tv1-tv3.md#the-t6b5-in-the-lab) for the three-car comparison.

## 5. IGBT choppers: TV Progress (T3R.P, T3R.PV, T3R.PLF, KT8D5R.N2P)

Held: `raw/reference/DPP_ucebnice_T3.pdf` pp. 15–21; `raw/reference/dpp/ucebnice_kt8d5rn2p.pdf`; Krupička § 2.5;
Brodawka 2001 `raw/reference/papers/brodawka-2001-tv-progress.pdf`; Cegelec's leaflets, 2003 annual report and reference
lists in `raw/reference/cegelec/`; Freml 2019 `raw/reference/theses/freml-2019-zcu.pdf`; Bartoš 2024
`raw/reference/theses/bartos-2024-vsb.pdf`; Sihlovec 2017 `raw/reference/theses/sihlovec-2017-cvut.pdf`.

**Round 1's limits** [S Krupička, Brodawka, DPP]: 7 + 7 Gray-coded steps chosen by pedal depth, about 35 positions; per
bogie 60–250 A drive and 48–200 A brake in Prague (Gdańsk 60–300 A); ramps of 250 A/s, 2,000 A/s in emergency braking;
500–2,000 Hz; the ED brake holding to 4–2 km/h; a crowbar into a 3 Ω resistor from 800 V; limits of 1,000 V, 850 V
coasting and 820 V braking; mechanical stage 1 from brake step 4, parking on stage 2 at steps 6–7; 40–43 % energy saved;
an energy model of the T3R.P (17.33 t, 14.54 N/kN at 50 km/h, 7 kW auxiliaries, efficiencies 89–90 % motor, 94–98 %
chopper, 97 % gears).

**The TV Progress leaflet** `raw/reference/cegelec/tv-progress-leaflet.pdf` [S]: "dimensioned for 2 x 180 kW and for
electrodynamical brake of 2 x 250 kW with two driven bogies" ([D] 180 kW at 600 V is about 300 A a bogie, Brodawka's
maximum start); main and stand-by IGBT converters, each bogie independent, its stand-by brake included; an
instantaneous change from drive to brake "with the excitation current in traction motors being kept"; contactless, the
line contactors closed throughout fault-free running; short-circuit current limited to 400 A; maximum-speed limiting;
anti-slip; "fluent current regulation under the running, excitation weakening and braking"; the regulators "Analog
regulator RDC" and "Microprocessor regulator TRS-DC"; the static converter SMTK 6,3.

**Containers per Prague type** (`raw/reference/cegelec/reference-list-2011.pdf`; one container a motor bogie) [S]:

| container | Prague type | containers to Sep 2011 |
|---|---|---|
| CDC 100B | T3 (T3R.P) | 119, all 1999–2007 |
| CDC 100BP | T3 (T3R.P) | 654 |
| CDC 130P | KT8D5R.N2P ("KT8N2") | 140; 192 = 48 × 4 by 2015 (`raw/reference/cegelec/reference-list-2015.pdf`) |
| CDC 161P NF | T3R.PLF | 68 |
| CDC 1200NF | RT6N | 2 |

Prague also took 425 SMTK 6,3 static converters in 1997–2011 [S]. Plzeň's in-house analogue cars match its CDC 100B
count and its INEKO cars "with digital regulation" its CDC 100BP; Bratislava's T3P are "CDC 100BP … digitálnym
mikroprocesorovým regulátorom" (imhd.sk). So a "P" marks the microprocessor regulator, and Prague's containers would
equip about 60 early analogue T3R.P and about 327 digital ones (DPP counts 298 T3R.P today), the PLF and KT8D5R.N2P
digital [D]. The analogue cars still run in Prague, fewer each year (perhaps no longer 60), and are a distinct part of
the fleet: a subtype of their own, whose driving, and perhaps its sound, can be modelled once its schematics are found
(maintainer, #959). Cegelec's 2003 report `raw/reference/cegelec/annual-report-2003.pdf`:
DPP took 40 sets in 2003 and signed for 280 more over about five years [S].

**Line voltages during regeneration** (Bartoš 2024: DPO's Martinov substation, 660 V busbars, diode rectifiers,
February; tram types not named) [S]: idle 695–705 V; above 705 V a tram is braking into its resistor; in partial
regeneration the voltage held at about 785 V while the excess went into resistors; resistor braking dominates at night
and at weekends. [D] With Krupička's limits: the line idles near 700 V at the substation, a regenerating car pushes the
local voltage to its clamp near 800–820 V, and 785 V at the substation is that clamp less the feeder drop.

**The driver's input differs by operator** [S Freml; plzensketramvaje.cz, online]: Prague's T3R.P, T3R.PV and T3R.PLF
have pedals; Plzeň's in-house cars a hand controller, its INEKO-built digital cars pedals until 9 Aug 2017; every
KT8D5R.N2P a hand lever. [E] The set-points per step are the container's; only the input device differs. [D] For the
model: hold the motors' field while coasting, so braking starts at once (unlike the T3M's 0 A); a converter fault costs
one bogie's power, not the car's.

**Motors and masses** [S]: Plzeň's T3R.P 4 × 44 kW TE 022, 16,250 kg; the KT8D5R.N2P 8 × 45 kW TE 023, 38,500 kg (Freml's
tables). Sihlovec's Table 2 (p. 24, a Simulink model of the KT8D5R.N2P; no source given; labels paired from a jumbled
layout [D]): 8 × TE 023 series motors of 45 kW, 1,720 rpm, 256 Nm, hourly current 175 A, efficiency 0.89; gear 1:7.36;
wheel radius 0.35 m; 38,500 kg; 65 km/h; 360 kW. [D] 45 kW at 1,720 rpm is 250 Nm, consistent; with 1:7.36 and 700 mm
wheels the hourly point is about 31 km/h.

**Missing** [?]: the depth-position to set-point table, Prague's 7 + 7 step currents, the field-weakening thresholds and
the blending table. The makers issued TV Progress documentation to operators against signature; a 2009 post from the
Liberec operator's side on k-report says passing it on is punishable, and that its in-house driver textbook covers
Progress fault-finding [S]. DPP buys TV Progress repairs from Cegelec under a framework running to 28 Dec 2026 (TED
239679-2026, https://ted.europa.eu/en/notice/-/detail/239679-2026) [S]; the technical annexes sit on DPP's Tenderarena
profile, which scripts cannot read, and a follow-on tender in 2026–27 is likely [E]. The routes are DPP's own training
material, and rides [D].

## 6. Škoda's three-phase cars (14T, 15T, 52T)

No new data in round 2. DPP's textbooks `raw/reference/dpp/ucebnice_14t.pdf` and `raw/reference/dpp/ucebnice_15t.pdf`
say "the car has no drive or brake steps": a stepless lever with a tempomat position, a 5 km/h step speed limiter, a
software cap of 60 km/h, an ED brake to standstill corrected for load, rail brakes in two lever stages [S]. The 15T has
16 × 46.6 kW gearless PMSM wheel motors, starting torque 16 × 2,270 Nm (Krupička) [S]; the 52T 48 t and 70 km/h, power
not published [S]. No tractive-effort or braking curve is published for any of them [?]. Kocourek's 2015 VUT thesis
measured braking distances and decelerations by tram type, types unknown
(https://theses.cz/id/c1kg1f/DP_Ondej_Kocourek.pdf, behind a bot check). https://k5.sh.cvut.cz/~oskar/stah/15T.pdf is
16 scanned pages of 2011, content unseen (online, not held).

## 7. Direct control: Ringhoffer cars, the T1 and the T2

Held: DPP's exam for historic-tram drivers `raw/reference/dpp/testy_d8_1_ridic_historicky_20260201.pdf` (notch one at a
time; drop a drive notch only through zero; the rear controller only at 10 km/h or less; at least the second brake notch
on 8 % descents) [S]; Linert 1975; the T2 leaflet. The ponorka 3005–3068: 2 × TM 28/42 (55 kW hourly, 40 kW continuous),
Škoda controllers 9 drive / 7 brake or ČKD 9 / 8, 11,500–12,880 kg [S cs.wiki, round 1]. DPP renovated 3062's controller
in 2021–23 (DP kontakt 9/2023) [S]. Printed plans exist: S. Linert's 1974 drawing set *Československá železniční vozidla,
řada 4 – Tramvajová vozidla* and Z. Maruna's 1974 *Modely tramvajových vozidel* (the ponorka, the "Krasin" trailer, a
1926 Ringhoffer car) [S, a Tram-fórum topic on tram drawings]. TR 36: Mara 2001 p. 12 (NDK) and Mara's T2 book p. 106 (on
site only). Krupička's chapter 2.1 "Odporová výzbroj TR–32, 36, 37" (read 2026-12-03, #1007) gives the TR 37's step
currents (§ 2) and the accelerator's contactor points, M2 at element 75 and the shunts F4, F1, F3, F2 at 80, 85, 90, 95
(p. 14) [S]. A forum member who studies
the T2 says no T2 driver handbook was ever printed; only the 1960s operating regulations gave brief T1 and T2 fault
procedures [S, k-report, 2026-01].

## 8. Sources disagree

| quantity | values (source) | working value |
|---|---|---|
| TE 022 rating | 40 kW continuous at 300 V, 150 A (1977 book; imhd; DPP) · 45 kW hourly at 150 A, 1,750 rpm (eltroll2) · 44 kW (Krupička Tab. 15; Freml) · 43 kW (DDR forums; Dresden's museum T4D-MT) | 40 kW continuous, 45 kW hourly [D]; ČKD's `raw/reference/ckd-t3su/T3SU-04-Trakcni.motor.TE.022.pdf` decides |
| KT4 motors | 4 × 40 kW TE 022H (strassenbahn-online) · 45 kW (ru, uk.wiki; a Ploiești fan page) · 45.5 kW continuous (depo.vn.ua) | the TE 022's, as above [D] |
| gear ratio | T3 1:7.43 (ČKD sheet, Prague), options 1:7.36 and 1:9.36 (1977 book) · KT4 65 km/h 1:7.36 (strassenbahn-online) vs 1:7.43 (depo.vn.ua) · KT8D5R.N2P 1:7.36 (Sihlovec, unsourced) on a two-stage gearbox (MZV) where the T3's is single-stage | T3 1:7.43; KT4 [?]; original KT8D5 1:7.36 for the UA22P current table [S ch. 02 p. 6], verify by fleet |
| TE 023 | 45 kW, 300 V, 175 A (imhd; Sihlovec) · 45 kW at 3,910 min⁻¹ (MVB) · TE 026A02 46.8 kW for the T6A5 (cs.wiki) · 44 kW (Krupička) | 45 kW |
| KT8D5R.N2P mass | 44 t (DPP 2009) · 43.1 t (DPP 2026) · 38.5 t (cs.wiki; Freml; Sihlovec) | 43.1 t (DPP) |
| KT8D5 mass | 38 t (MZV) · 37 t (Miskolc) | [?] |
| T3R.P mass | 16 t (DPP textbook) · 16,250 kg (Freml, Plzeň) · 17.3 t (DPP 2026) · 17.33 t (Krupička) | DPP 2026 |
| T3 mass | 17.0 t (1977 book; eltroll2) · 18.1 t (imhd, Bratislava) | per type |
| KT4SU mass | 19.5 t (strassenbahn-online) · 20.3 t (depo.vn.ua) | [?] |
| T3 brake steps 1–4 | 133–143 … 238–262 A (Ivanov 1977, Table 9) · 160 / 211 / 262 / 306 A (inferred from the wiring diagram, the model's until #1015) | Ivanov's: ČKD's parts are silent, a ride favours it (§ 2, #1007) |
| brake preparation | 40 A (CVAG) · 30–60 A (Soviet table; Rozvodiuk) · 50–70 or 60–80 A (DDR forums) · 50 A (`src/tr37.js`) | a per-car setting [D] |
| T4D steps | brake 6 the rear track brakes and 7 all, or 5 rear and 6 emergency; four or six shunt steps (forum posts) | [?] |
| T3R.P containers | CDC 100B for all (round 1) · CDC 100B and 100BP (Cegelec's lists) | Cegelec |

## 9. Where the missing data could come from

### 9.1 Archives

Anyone may study in a Czech state archive after filling in a reader's sheet with an ID [S SOA rules]. Closed
(unprocessed) fonds can be asked for: under § 38(3) of act 499/2004 Sb. the archive processes them on request "in a
reasonable time"; a letter from a cultural or scientific institution may let a researcher in first (§ 38(4)); refusals
can be appealed [S]. Catalogues: ARON of the SOA Praha (https://aron.soapraha.cz) and the national register
(https://portal.nacr.cz/aron).

| archive: fond | NAD | holds | access |
|---|---|---|---|
| SOA Praha: ČKD Dopravní systémy, a.s. [1897]–2013 | 1458 | 543 boxes; its entry names "návody k obsluze", catalogues, the technical section | closed, unprocessed: ask for processing |
| SOA Praha: ČKD Praha, o. p., GŘ (1949) 1958–1990 | 2236 | "technická a výrobní dokumentace", "prospekty výrobků" | **open**, inventoried |
| SOA Praha: Ringhoffer 1931–1947 (Tatra Smíchov 1946–49, Vagonka Tatra 1950–63) | 2999 | "technické popisy", catalogues | partly open, unprocessed |
| SOA Praha: ČKD Praha – závod Trakce 1945–1985 | 2984 | not known | closed |
| SOA Praha: ČKD Praha – závod Elektrotechnika 1961–1985 | 2589 | technical reports 1961–67 | open, inventoried |
| Archiv NTM: Siemens Kolejová vozidla 1854–[2000] | 828 | 24,000 drawings 1854–1973 | closed; reading room by booking 3 working days ahead |
| Národní archiv: Pragoinvest 1957–1991 (the exporter) | 1126 | 122 m, export trade incl. ČKD | closed, unprocessed |
| Archiv hl. m. Prahy: DPP 1961–2021 | 165 | management papers, no technical files | closed |
| Archiv města Brna: DPMB 1900–2022 | 262 | partly inventoried; 3 drawings 1958–73 | partly open |

The SOA's central reading room (Archivní 4/2257, Praha 4) allows one's own camera after a consent form; the NTM's takes
named items only, at most 5 boxes or 5 drawing rolls a day [S]. P. Dlouhý, *Archivní časopis* 65 (2015) 2, pp. 137–163,
maps the ČKD fonds (not read). DPP's technical papers are not in the city archive, so they stay in its own [D].

### 9.2 Books in the NDK (registration)

A remote registration at the National Library (https://registrace.nkp.cz: BankID, or a pre-registration plus the
agreement sent by data box, a qualified e-signature or an officially verified signature; a fee for 365 days, 100 CZK per
a search summary) opens every `dnnto` title from home, read-only: no downloads, prints or copies [S]. Other routes: a
contracted library's card with an eduID.cz or knihovny.cz login, or a validated mojeID at the Moravská zemská knihovna
[S]. `dnntt` and "covid"-only titles are read in the library; whether `dnnto` works from abroad [?]. Pages are the
full-text hits [S, Kramerius 5 API].

| title | label | hits | link |
|---|---|---|---|
| Jansa, F., *Vozidla elektrické trakce*, 2nd ed., NADAS 1987 | dnnto | "výzbroj TV3" p. 385; the T3's curves and accelerator (per Caletka) | https://www.ndk.cz/uuid/uuid:5059e600-5ce2-11e3-ae59-005056827e52 |
| Linert, Fojtík, Mahel, *Kolejová vozidla pražské MHD*, 2005 | dnnto | KT8D5 pp. 57, 144, 146, 351; TV3 pp. 146, 151; TV1 p. 228 | https://www.ndk.cz/uuid/uuid:ed747f90-5b6f-11e4-8b11-005056827e51 |
| Fojtík, Linert, Prošek, *Historie MHD v Praze*, 2005 | dnnto | TV1 p. 245 | https://www.ndk.cz/uuid/uuid:c956e490-5b6f-11e4-8b11-005056827e51 |
| Mara, Bureš, *Tatra T3 1960–2000*, 2001 | dnnto | TR 36 p. 12; TV1 pp. 84, 125 | https://www.ndk.cz/uuid/uuid:f40c5540-d1a6-11ef-9315-5ef3fc9bb22f |
| Mara, R., *Tramvaje Tatra T2* | on site | TR 36 p. 106 | https://www.ndk.cz/uuid/uuid:10ede520-a57d-11e6-840e-005056827e52 |
| *Železniční modelář*, 17.12.1986 (KT8D5) and 31.08.1988 p. 258 (T3M) | dnnto | possible model plans | https://www.ndk.cz/uuid/uuid:c0a5a900-f25d-11e4-8936-005056827e51 |
| *100 let elektrické pouliční dráhy v Brně 1900–2000* | dnnto | TV1 pp. 73, 76, 169; TV3 p. 81; KT8D5 p. 178 | https://www.ndk.cz/uuid/uuid:8f05d1d0-30f8-11ee-973a-005056827e51 |
| *Košické koľaje 1891–2004* | dnnto | KT8D5 table p. 81 | https://www.ndk.cz/uuid/uuid:a073cc90-2a2c-11e6-a7c6-005056827e52 |
| Losos, L., *Atlas tramvají*, 1981 | dnnto | type data (unchecked) | https://www.ndk.cz/uuid/uuid:b890a340-38aa-11e4-8e0d-005056827e51 |

Not in the NDK by title: Vandas 1969 (*Učebnice řidiče tramvaje a trolejbusu*, the T2's pedals) and Fojtík & Mara's
*Encyklopedie pražské MHD* [?].

### 9.3 Books to buy or borrow

| book | ISBN | fills |
|---|---|---|
| Köhler, I., *KT4 D \| SU \| YU – Der Kurzgelenkwagen aus Prag*, GVE 2009 (in print, EUR 34.80) | 978-3-89218-104-0 | the KT4's control, § 6.2 pp. 52–57 |
| Mara, R., Bureš, *Tatra T3 1960–2000*, K-Report 2001 | 80-903012-0-7 | TV1, TR 36 comparison |
| Mara, R. et al., *Tramvaje Tatra T2*, Malkus 2005 | 80-903012-7-4 | TR 36; the T2R rebuilds pp. 260–262 |
| Linert, Fojtík, Mahel, *Kolejová vozidla pražské MHD*, DPP 2005 | 80-239-5463-6 | TV1, TV3 per Prague type |
| Linert, S., *Vozidla pražské tramvajové dopravy*, DPP/Nadatur 1996 | 80-85884-58-5 | Ringhoffer and ponorka data pp. 106–110 |
| Fojtík, P., Mara, R., *Encyklopedie pražské MHD*, DPP 2014–2020 | [?] | the ponorka pp. D.8.91–95 |
| *Bahn im Bild 109: Die Straßenbahnwagen der Bauart Tatra*, Pospischil 1992 | [?] | K2 and KT4 tables |
| Hinčica, L. et al., "Konec tramvají typu KT8D5 v původním provedení v Praze", *Čs. dopravák* 2013/5 | magazine | the KT8D5 in Prague |

### 9.4 Institutions

- **DPP**: its in-house archive (no public reading rules found), Muzeum MHD (muzeum.dpp.cz), training (the held
  textbooks), the workshops; the technical conditions of its rebuilds (T3R.P, T3R.PLF, KT8D5R.N2P) [D], whose type
  approvals the Drážní úřad holds [D]. Workshop staff have called the diagrams DPP's intellectual property (Tram-fórum,
  2007) [S], so requests go through DPP itself [D].
- **DPMB** (Brno): rebuilt K2 7000 for DPP (2021–22); says obtaining a vehicle's drawings is "the first and often the
  hardest task" (press release, 20 Apr 2020) [S]. **DPO** (Ostrava): issued driver handbooks for the T3 (with a TV1
  chapter), the KT8D5 and the T6A5 [S forum]. **DPB** (Bratislava): K2 317, 58 T6A5 [S]. **DPMK** (Košice): the last
  original KT8D5 and T6A5 [S].
- **KJKP GRAS** (Sarajevo): its tram works kept UA 12 K2YU running until 2026; the parts lists of the 2009–11 Czech aid,
  bought by the Česká rozvojová agentura, are annexes to contracts and tenders, not in the report (MZV pp. 15–17, 27) [S].
- **Electric Components a.s.** (Cegelec a.s. until Škoda Group bought it in 2024): makes and repairs TV Progress [S].
- **Pragoimex a.s.**: K2 bogie and electrical parts (2009) and KT8D5 parts (2011) for Sarajevo; T3R.PLF bodies [S].
- **Technické služby BAHOZA s.r.o.** (Prague): the K2's electronic limiting relay and disc-brake regulator in Bratislava
  (1997–98) [S imhd.sk]; per a forum post also the T3's electronic limiting relay in Prague's Strašnice depot [S].
- **SKD Trade**: licensed for the TE motors (2002); named on the forums for TV8 regulator documentation [S].
- **Abroad**: BKV's villamosoktatás, the Straßenbahnmuseum Dresden (plans and a T4D driving simulator, per de.wiki),
  VNTU Vinnytsia and TalTech (KT4 research), Köhler's publisher GVE.
- **Where ČKD's documentation went**, by forum accounts (k-report, 2013–2026) [S]: the archive was sold to Siemens; the
  series cars' spare-part documentation went to SKD TRADE, ALFA UNION and Wikov; operators hold customer documentation;
  former staff kept parts. Drážní inspekce reports (mirrored at era.europa.eu) print tachograph records of drive and
  brake commands; none read so far concerns a TV Progress car [S].

### 9.5 Online, not held

- eltroll2.ru (an enthusiast site; listings https://eltroll2.ru/tram/Book_1.php, Book_5.php, Book_51.php). Its download
  page (`files_counter/download.php?id=N`) leads after an advertisement to a public Yandex Disk share. Held since
  2026-12-01, on the maintainer's word: the UA 12 manual (id 462), the UB26P manual (465), the T6B5 description (466)
  and Ефремов 1970 (455); since 2026-12-18, from the maintainer, Tanygin's Т-3М textbook (464, § 4, #1420). Not
  held: Kraus's *Tramvaj KT8D5* (1636), Reznik and
  Chertok's driver's textbook (468), the K-2 textbook (453); its own T3SU pages: the limiting-relay table, the
  accelerator, the TE 022, the GA drawing, the power circuit (`Tatra_T3SU_E40.jpg`).
- villamosok.hu (the T5C5, Miskolc's KT8D5, Szeged's T6A2 with TV 14D, a TV Progress relative); BKV's other notes at
  https://villamosoktatas.hu/jvt/elmelet/tipus/; Cegelec's 2006 reference list (Wayback, 27 pp.); Kocourek 2015.
- ČKD's Czech author certificates of 1975–86 by the same chopper team (e.g. CS179174B1, CS192847B1, CS198506B1,
  CS256788B1): full texts only at ÚPV (isdv.upv.gov.cz), behind a reCAPTCHA per PDF; a person can open them [S].
- O. Caletka's ("Oskar") material (#963). Held: the T3SU and KT8D5 sets, his talk slides and audio (`theses/
  technika_tramvaji_darkblue.pdf`, `other/caletka-2007-tramvajove-vozy-ng.pdf`, `audio/avc-2007-*.mp3`), DPP's 15T
  handbook of 2011 (`dpp/oskar-15t-2011.pdf`), a door-interlock fault recording and a T6A5 chopper tone imitation
  (`audio/oskar-*`). His sets are also in the Wayback Machine under the host's old name shell.sh.cvut.cz (parts
  2011–2024), and a third name, logout.sh.cvut.cz, serves the same tree [S]. Lost: `brzdenit3rp.mp3` (a T3R.P braking
  without regeneration, Tram-fórum p74058, 2007) and the rest of his `zvuk-ukazky/` [?]. His talk 2 slides tell the
  types apart by sound: the T3M's buzz, the analogue and the digital T3R.P's different whistle [S]. Tram-fórum p87675
  (2008): a bound volume of the KT8D5's electrical equipment, about 10 cm thick, in the library of ČVUT's Faculty of
  Transportation, for reading there [S].

### 9.6 The community

Members of the k-report and Tram-fórum forums say they hold operators' driver handbooks for T3/TV1, KT8D5 and T6A5,
and K2 schematics. The paper originals of the T3SU and KT8D5 sets were lent for scanning by forum members whose names
are not public. Driver handbooks were printed in numbers and given away (DPP's KT8D5 booklets of 1987 among them), so
one public request on both forums, with an offer to scan on site, may find more copies than private messages [E].

## 10. Sites that refuse scripts or need current TLS (2026-12-01; none was bypassed)

| site | what happened | what works |
|---|---|---|
| k5.sh.cvut.cz/~oskar | Windows curl (Schannel) fails the TLS handshake (exit 35); round 1 took the host for gone | Python (OpenSSL), a current browser |
| web.archive.org | WebFetch cannot reach it; its CDX was offline for hours | curl, `id_` URLs |
| prazsketramvaje.cz `/obrazky/stahuj/testy/` | folder listing 403, HEAD 466 | a plain GET (`Range: bytes=0-0` for size and date) |
| theses.cz; dspace.vut.cz, spkv.upce.cz; tenderarena.cz, skodagroup.com | proof-of-work bot check; Anubis; client-side apps | a browser; NUŠL for metadata; TED notices |
| archive.today; Deutsche Digitale Bibliothek; milanfon.cz; seznam-autobusu.cz; forumbmhd.cz | CAPTCHA; bot check; Cloudflare challenge; 429; TLS closed without a reply | — |
| depo.vn.ua, gortransport.kharkov.ua pages, rigassatiksme.lv, city-adm.lviv.ua, rusneb.ru, verkehrsportal.de, core.ac.uk | 403 | the Wayback copy where there is one; Kharkov's GIFs answer |
| strassenbahn-online.de, transport-in-comun.ro, spvd.cz; otik.uk.zcu.cz; praha.eu (K2 annex) | HTTPS refused or a wrong certificate; DNS failure; 404 | HTTP; dspace5.zcu.cz bitstream paths; Wayback 2023-03-20 (held) |
| ir.lib.vntu.edu.ua | resets after many API calls | a pause; `pdftotext -enc UTF-8` for the Cyrillic text layer |
| k-report.net | robots.txt forbids its site search; search engines index neither it nor Tram-fórum | read threads page by page |
| sop.mosmetro.ru; tramclub.org; repozitorij.unios.hr; Wikimedia Commons API | refused; 404 (forum offline); 418; refuses after several queries | — |

## 11. What the maintainer can request

1. **eltroll2.ru's T3SU page images** (§9.5), the brake table's only source; its four most useful scans are held.
2. **Rides** with the accelerometer and a sound recorder: K2 7000 (or Bratislava's 317), a T3R.P (analogue and
   digital), a T3R.PLF, a T3M while some still run, a KT8D5R.N2P, the Škoda cars: they fix what no document gives.
3. **The TV1 articles** (§4): copies of *Elektrotechnický obzor* 1980 nos. 4 and 7 and *Elektrotechnik* 1980 no. 2,
   about 17 pages, from the NTK, for regulator detail beyond Krupička Fig. 4.
4. **One NDK registration** (§9.2): Jansa 1987 (and 1983 pp. 54–56, which name the TV1), Linert/Fojtík/Mahel 2005,
   Mara 2001, *Železniční modelář* 1986 and 1988.
5. **DPP** (training, archive): the T3R.P's position-to-current table, for the analogue (RDC) and the digital cars
   apart, the analogue cars' schematics, the T3M's set-points, K2 7000's UA 12 papers.
6. **One public post** on k-report and Tram-fórum asking for driver handbooks (T3/TV1, KT8D5, T6A5) and K2 schematics.
7. **BAHOZA**: the settings of the K2's electronic limiting relay.
8. **SOA Praha**: one visit to NAD 2236 (open); a request to process NAD 1458's operating instructions.
9. **Köhler's KT4 book**, when the KT4 comes up.

## 12. Build order

| rank | type | reuses | why here | first step |
|---|---|---|---|---|
| 1 | **T2R** 6003, 6004 | the TR 37 unchanged | two parameters (gear, mass); rides of both cars held; runs in Prague today | fit the gear (≈6.8 [E]) and the mass to the rides |
| 2 | **T3R.P, T3R.PV, T3R.PLF** (374) | the T3SUCS body, TE 022 curve and bogies | today's Prague tram: with the KT8D5R.N2P 434 of about 772 cars, 56 % [D]; the leaflet now fixes the structure (field kept, stand-by converter, field weakening) | a per-bogie set-point class; the step table from DPP, else linear steps [E] |
| 3 | **T3M** (13) | the same body and motors; the rank-2 class without regeneration, 0 A coasting, roof resistors | the rides of 8088 are held; the cheapest second use of the class | a T3M parameter set |
| 4 | **KT8D5** (original) and **T6A5** | a TV3 class: current steps per motor group, Gray-coded | up from rank 6: the maker's full manual is held, the only one besides the TR 37's; the T6A5's regulator is the same family and has its textbook; Košice still drives both | read parts 02, 10, 24-15, 24-23 and the switching programmes into a step table |
| 5 | **KT8D5R.N2P** (60) | 4 × the rank-2 bogie class on the rank-4 body; a hand lever | in Prague today, but it needs both ranks before it | the lever's 7 + 7 steps on rank 2's set-points |
| 6 | **K2** 7000 | the TR 37 logic, two parallel bogie branches | runs in Prague; ČKD's UA 12 manual is read (§ 2, the step table from its curves), so it may move up | check the step table against rides of 7000 |
| 7 | **15T, 14T, 52T** | the set-point idea only | controls documented, effort unknown | rides with an accelerometer |
| 8 | **KT4** | the TR 37 structure; step 1 at 240 A | never in Prague service; steps 2–5 only in print | Köhler 2009 |
| 9 | **Ponorka** 3062 | none: a direct-control class | the D 8 rules and the ratings held; resistances only in books | Linert 1996, Fojtík & Mara |
| 10 | **T2** 6002 (TR 36), **T1** | the TR 37 as a stand-in | history only | Mara 2001 (NDK), Mara's T2 book |

Not ranked: the T5C5 and the T3D/T4D (not Prague cars; they serve as checks), and the T3R.E, the TV8 cars, the T3 Coupé
and the VarioLF (not worth building).
