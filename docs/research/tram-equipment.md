# The fleet's equipment: doors, collectors, seats, couplers, wheels, motors and the on-board computer (#1007)

Research of 2026-12-03. The fan database tram.mobilnitabla.cz was read car by car: a sample of 196 cars at regular
intervals across each type's numbers plus every heritage car, then every car of the T3R.P, KT8D5.RN2P, 14T and 15T (696
pages, read by a script 2 s apart). seznam-autobusu.cz gave 25 list pages and 46 car pages, read in the app's browser
pane, which the maintainer opened, after the site's browser check passed by itself. Six research strands (doors;
collectors; seats; couplers, wheels and air conditioning; motors and running gear; the information system) added
makers' sheets, contracts and theses. The files are in snapshot 2026-12-03b.

**Verdict.** Every type DPP runs or keeps as a heritage car now has an equipment list, car by car. ČKD's manual parts,
held, document the T3 family and the KT8D5 down to drawings and settings; the 14T and 15T are known from DPP's
textbooks, the fan site's type tables and a few maker documents; the 52T (2025–26) has no published pantograph, motor,
gearbox or coupler. One body, bogie, gear, motor curve and KE 13 pantograph serve the whole T3 family, and with longer
pivots, disc brakes and 44 kW motors the T3R.PLF too. What varies car by car (door leaves, a cab A/C box, VM or PR-1
tyres, a DT-01 or DT-06) now has counted shares, so the game can draw a realistic mix. New for the driving model: ČKD's
sheet settles the TE 022 at 40 kW; the type tables give the T6A5's and KT8D5.RN2P's gear ratios; their T3SU brake
currents are Ivanov's relay table, which the ride of 7290 favours over the steps the model inferred until #1015 (§12). The displays
and announcements can follow PID's binding rules; the commonest unit, Apex's DT-06, is known from a 2023 contract, a
2013 cab photo and a fan's simulator, not a manual (§10.1). Missing: wheel-profile drawings, a sourced coupling height,
the DT-06's screens as fitted in a T3R.P, Stemmann Fb 500 data, colours confirmed by photos, any
recording of equipment sounds. DPP's procurement records and the project's own rides are the best routes to them.

Tags as in [tram-types.md](tram-types.md): **[S]** stated by the cited source, **[D]** derived (the basis is given),
**[E]** estimate, **[?]** not found, **[M]** read off a drawing ([articulated-trams.md](articulated-trams.md) §3a). A
held document is cited by its path under `raw/reference/` (its row is in `raw/reference/SOURCES.md`); "online, not
held" gives the URL. Short names:

- **Fan site**: tram.mobilnitabla.cz, held in `web/mobilnitabla/`: pages `car-pages-2026-12-03.zip`; per-car fields
  `car-facts-2026-12-03.json`; per-type technical tables ("type tables") `type-tables-2026-12-03.json`; car list
  `seznam_vozu-2026-12-03.html`, `list-2026-12-03.json`; side views `side-views-2026-12-03.zip`. "In service" means
  without the site's "long not out" flag, not DPP's count. The type tables look like DPP data (drawing numbers,
  measured axle loads) and agree with ČKD's motor sheets where they overlap [D]; where DPP differs, both values are
  given.
- **seznam-autobusu.cz**: `web/seznam-autobusu/dpp-cars-2026-12-03.md` (each car's equipment, notes, paint, retrofit
  dates).
- **Ivanov**: Ivanov, Ponomarev, Ieropolsky, *Трамвайные вагоны Т-3*, 1977,
  `books/ivanov-1977-tramvajnye-vagony-t3.pdf`.
- **ČKD parts**: the T3SU set `ckd-t3su/` and the KT8D5 set `ckd-kt8d5/casti/`, by part number (paths under "Held").
- **DPP**: textbooks `DPP_ucebnice_T3.pdf` (T3 family), `dpp/ucebnice_t6a5.pdf`, `dpp/ucebnice_kt8d5rn2p.pdf`,
  `dpp/ucebnice_14t.pdf`, `dpp/ucebnice_15t.pdf`; exams `dpp/testy_*`; rule book **D 1/2**
  `dpp/predpis_d1-2_20260201.pdf`.
- **Caletka**: slides `other/caletka-2007-tramvajove-vozy-ng.pdf`, talk `theses/technika_tramvaji_darkblue.pdf`.
- **PID**: standards, annexes and the certified-device list in `equipment/ois-displays/pid-standardy-tram/` (§10).

Not repeated here: the traction control families in [tram-types.md](tram-types.md); bogie positions, joints and curve
radii of the articulated cars in [articulated-trams.md](articulated-trams.md); the T3SUCS's pedals, motor curve and
brake values in [prazsketramvaje/t3-accelerator.md](prazsketramvaje/t3-accelerator.md) and
[prazsketramvaje/t3.md](prazsketramvaje/t3.md); the D 1/2 driving rules in
[prazsketramvaje/rules-d1-2.md](prazsketramvaje/rules-d1-2.md), [signals.md](prazsketramvaje/signals.md) and
[switches.md](prazsketramvaje/switches.md).

## 1. The fleet at a glance

Read 2026-12-03 from the fan site's per-car fields and type tables unless named; the cars read are in the first column;
"–" means no entry. Counts of the swept types are over cars in service. The KT4D museum car 8001 has no entries.

### 1.1 Body and passenger equipment

| Type (cars read) | Doors, drive | Collector | Seats | Coupler | Wheels | A/C cab / saloon |
|---|---|---|---|---|---|---|
| **MV** motor cars 1899–1948 (19, e.g. ponorka 3062, "Mevro" 3083) | – | historic diamond on 13 | wooden benches | Prague (2294) | VM-U13 14, PR-1 3 | none |
| **VV** trailers (17, e.g. "Krasin") | – | none | wooden benches | Prague (608) | VM-U13 | none |
| **PL** 4072 works car, 1952 (1) | – | – | – | – | VM-U13 | none |
| **T1** 5002 (1) | Tatra folding | KE 13M (built with a pole) | leatherette bench | – | VM-U13 | none |
| **T2** 6002, **T2R** 6003, 6004 (3) | T2R Tatra folding | T2 trolley pole; T2R KE 13M | T2R leatherette | Prague | T2R PR-1; 640 mm | none |
| **T3** heritage (5: 5602, 6102, 6312, 6892, 6921) | Tatra folding, ČKD/MEZ TS030-DS7 | KE 13M | laminate; 6102 leatherette | Prague | VM-U13 3, PR-1 1; 700 mm | none |
| **T4YU** 5500 (1) | folding, 2-2-0 | KE 13M | 1+2, 42 | Prague | VM-U13 | none |
| **K2** 7000 (1) | folding, two per section | KE 13M | laminate 2+1 | Prague | – | none |
| **T3SU** 7001, 7012; **T3SUCS** 7021–7292 (13) | Tatra folding, TS030-DS7 | KE 13M | laminate 1+2 / 1+1 | Prague | VM-U13 (PR-1 on 2); 700 mm | none |
| **T3M**, **T3M2-DVC** 8005–8106 (9) | Tatra folding | KE 13M | laminate | Prague | VM-U13 7, PR-1 2 | none |
| **T6A5** 8601–8750, retired 2021 (7) | 3 IFE two-leaf swing-out plug, LA30 R26 | Stemmann Fb 500.54 | Fainsa Arianne textile | +GF+ automatic, Sécheron head | PR-1; 700 mm | none |
| **KT8D5** 9048, museum (1) | Tatra folding | "KE 13M" (built KE 23/29) | leatherette | Prague | VM-U13; 700 mm | none |
| **T3R.P** 8211–8579: 311 listed, 247 in service | Tatra 240, SKD plastic 7; Bahoza DPJ-3 | KE 13M | Arianne plastic 246 | Prague, behind covers | PR-1 180, VM-U13 67; 700 mm | none 189, Konvekta KL20E facelift 46, "Konvekta" 12 / none |
| **T3R.PV** 8151–8185 (6) | SKD, bonded glass | KE 13M | Arianne | Prague | PR-1 5 | KL20E facelift on 8151, 8159 |
| **T3R.PLF** (19) | SKD to 2017, Dopp 2021–26; DPJ3 or IGE | KE 13M | Arianne | Prague, behind a curtain | PR-1 9 of 11 | Thermo King SR-10R (8251–8261), Konvekta or none |
| **KT8D5.RN2P** 9051–9112: 62 listed, 46 in service | Dopp 29, SKD 17; DPJ3 or IGE RC2 | two a car: Fb 500.97 (38), Sécheron SPL26 (8) | Arianne | Prague, sprung, behind curtains | PR-1 43, VM-U13 3 | Bahoza KALBA-1 33, KL20E facelift 13 / none |
| **14T** 9114–9172: 60 listed, 44 in service | 6 Bode sliding plug | Lekov EPDE 02-3100 41, 01-2600 3 | MSV textile 38, plastic 6 | Alfa Union, folding, Prague head | PR-1; 610 mm | Thermo King RAC 4-DP / none |
| **15T** 9201–9325: 125 listed, 112 in service | Ultimate 83, IFE 2, "IGE II" 2, none listed 25 | Stemmann Fb 800.25 | Vogelsitze Pino 71, City Wing 41 | tow bar, Prague head | PR-K 111, PR-1 1; 666 mm | Bahoza S78S / KTV-1, no cooling |
| **15Tf** 9326–9450 (12, all alike) | Ultimate | Fb 800.25 | Pino | as 15T | PR-K | S78S / KLMT 15002 |
| **52T** 9501– (7) | ULTIMATE, 5 double-leaf | "?" | STER 8MI, 70 | not published | K100; 640 mm | whole car (Škoda) |
| **EVO1** 1033 (1) | sliding plug | Fb 500.54 | – | Prague, removable | VM-U13; 610 mm | – |
| **Service cars**: ploughs 5415, 5419; training and measuring 5519–5525; 5572; Coupé 5573 (8) | Tatra folding | KE 13M; 5415 also a de-icer (§3) | – | Prague | VM-U13 | none |

### 1.2 Running gear and the on-board unit

Control families: [tram-types.md](tram-types.md) §1. Exterior displays per type: §10.3.

| Type | Controller steps | Motors | Gearbox | Pivots / wheelbase / bogie, mm, kg | Friction / track brake | OIS unit |
|---|---|---|---|---|---|---|
| **MV, VV, PL** | drum controllers | MV 2 × 25.7–40 kW (§8.1); PL 2 × TM60, 34 kW | nose-suspended | two-axle | hand, short-circuit; ponorka 2 pairs of rail brakes | none |
| **T1** | TR 32 | 4 × TM 22, 40 or 44 kW (§12) | – | TRC licence | – | none |
| **T2** / **T2R** | TR 36 / TR 37 since 1985 | 4 × 44 or 40 kW (§12) | cardan, bevel | – / 1,900 / – | drum on each motor shaft below 3–5 km/h / 4 rail brakes | – / DT-06 |
| **T3, T3SU, T3SUCS** | 5 drive 220–480 A, 5 brake 140–340 A, 2 track | 4 × TE 022 (J), 40 kW | hypoid 52:7 = 7.43 | 6,400 / 1,900 / 3,700 | MB 225 drum / 4 × FC33, 60 kN | T3 DT-06; T3SU DT-06, DT-01; T3SUCS DT-01 6, DT-06 4 |
| **T4YU** | UB13, TR 37 from 1969 | 4 × TE 022 B, 43 kW | as T3 | as T3 | as T3 | – |
| **K2** | UA 12 | 4 × TE 022, end bogies | as T3 | T3 end bogies, trailing middle bogie | middle bogie disc (DPP) or shoes (cs.wiki) + track | none |
| **T3M, T3M2-DVC** | HH73: 28 drive, 12 brake | 4 × TE 022 | 7.43 | as T3 | MB 225 / FC33 | DT-01 (DVC: 3; DT-06 2) |
| **T6A5** | HH102/128: 7 drive 130–550 A, 7 brake 110–440 A | 4 × TE 023 A01 or TE 026 (§12) | hypoid 7.43, torque strut | 6,700 / 1,900 / 4,310 | Dako M1 two-stage disc / 4 × FC41, 70 kN | DT-01 |
| **KT8D5** | UA22P | 8 × TE 023, 45 kW | two-stage spur + bevel | 3 × 7,500 / 1,900 / – | disc, LA20 / 8 × FC33 | DT-01 |
| **T3R.P, T3R.PV** | HG24: 7 drive 120–500 A, 5 brake 96–400 A, 2 track | 4 × TE 022 J, 40 kW | 7.43 | 6,400 / 1,900 / 3,700 | MB 225, LA11 / FC33 | T3R.P DT-06 233, DT-01 14; T3R.PV DT-06 |
| **T3R.PLF** | as T3R.P | 4 × TE 022H (TE033), 44 kW | 7.43 | 7,500 / 1,900 / 3,765 | Dako M1 disc / FC34N 80 kN or "7 t" (§12) | DT-06 |
| **KT8D5.RN2P** | HH128AU: 7 drive 280–1,200 A, 7 brake 220–900 A, 2 track | 8 × TE 023, 45 kW, or TE 023H (TE037), 48 kW | 7.36, spur + bevel | 7,500 / 1,900 / 3,860, 4,040 | Dako M1 two-stage disc, LA20 / FC34N, 80 kN | DT-06 all 46 |
| **14T** | HH263: 7 drive 0–1,200 A, 7 brake, 2 track | 6 × Škoda 8MLU 3436K/4, 90 kW | Wikov two-stage helical, 6.8406 | 6,300 » 4,300 » 6,300 / 1,880 / 4,360 | DAKO 220/K.P.T.001 electro-hydraulic spring accumulator / HS70/FC63, 70 kN | DT-06 33, DT-01 11 |
| **15T, 15Tf** | drive dynamic 0–1,500 A, 7 brake, 2 track | 16 × HLU3436 P/44-VA PMSM, 46.6 kW | none | 7,750 » 1,900 » 7,700 » 1,900 » 7,750 / 1,900 / 5,250, 4,890 | Dako K.P.T.010 spring accumulator / FC63, 70 kN | 15T DT-04 104, DT-06 8; 15Tf DT-04 |
| **52T** | "?" | not published | not published | 2 free, 2 limited bogies | electric to standstill, electromechanical friction, track brakes | DT-10 (PID list) |
| **EVO1** | IGBT, asynchronous | 4 × 65 kW | cardan, gearbox | 7,000 / 1,780 / – | disc | – |
| **Service cars** | TR 37 or TV1 (5415 from 1981, 5572 from 1991) | TE 022 | 7.43 | as T3 | as T3 | DT-01 / DT-06 |

## 2. Doors

Held: ČKD part 06 `ckd-t3su/T3SU-06-Motor.dverni.DS.7.pdf` and part 24
`ckd-t3su/T3SU-24-Popis.funkci.elektricke.vyzbroje.TR.37.pdf`; Ivanov; DPP; Bode's brochure
`equipment/doors/bode/Bode_Bro_Schiene_EN_web.pdf`; the DPJ-3 photo `equipment/doors/bahoza/DPJ-3_product.png`;
`web/prazsketramvaje/2015071901.html`. Online, not held: Bahoza's DPJ-3 page
http://www.bahoza.cz/dverni-systemy/pro-skladaci-kridla/dverni-system-typ-dpj-3-18.html and references
http://www.bahoza.cz/reference/; DPP's orders on hlidacstatu.cz (records 17440563, 40307609, 16661963); Railvolution
https://www.railvolution.net/news/innotrans-2024-report-14.

**ČKD's four-leaf folding door is on every high-floor Tatra except the T6A5**; rebuilt cars keep its geometry with new
leaves and drives [S]. The doorway is **1,300 mm clear**, the aisle 2,400 mm high (Ivanov Table 1). Above each door
(Ivanov §§ 15–16; part 06) [S]: a DS 7 series motor, 24 V, 13 A, 0.185 kW for 15 min, 1,750 rpm; a 1:175 spur-and-worm
gearbox; a cone clutch slipping at about 44 N·m; a lever and rods turning both leaf axes 90°; cams stopping the motor
at both ends. Closed, the clutch squeezes the seals with 100–150 N; the door can still be pushed open by hand. **A
stroke takes 2–3 s**; the game uses 2.0 and 3.0 s (t3.md T3-D1). Part 24 § 7: a warning button before closing, one lamp
lit when every door is closed (green on DPP's cars; the Soviet car's shows red while a door is open, Ivanov § 47),
buzzers at open doors, door 1 opened from outside by a button behind the apron so the driver can throw points [S].

**Rebuilt cars** [S]: SKD TRADE (Prague) makes plastic leaves with bonded glass and contact strips (DPP material
545873995, 2,484,000 CZK in 2021, ordered again in November 2026); DOPP TRADE CZ (Studénka) aluminium leaves and
hardware. The **Bahoza DPJ-3** drive: a 90 W 24 V DC motor, angle gearbox, toothed belt, crank disc and push rods;
overcurrent anti-pinch; **about 3–4 s a stroke**; unit 400 × 200 × 150 mm, 8 kg; door outline 2,194 × 1,380 mm; 1,859
delivered. No data on the IGE drives; ige.cz is parked [?]. SKD leaves with bonded glass also mark the T3R.PV's VarCB3
body (Caletka, slide 52). Dated retrofits (seznam-autobusu.cz): SKD on 8377 from 7/2003 and 9051 from 5/2008; 8284
aluminium SKD with LED signalling to 12/2022, then plastic; Dopp on 8775 in 2025.

**Passenger-selected doors (DVC)** (T3 textbook pp. 15–17; the switch in t3.md T3-D3) [S]: a lit "V" flashes on a
fault; bottom locks; a cut-out switch above each door; an emergency handle releases the belt. At the low-floor middle
doors of the T3R.PLF and KT8D5.RN2P, a ramp request lights a blue button with a sound and blocks closing and starting
until acknowledged (p. 21; KT8D5R.N2P textbook pp. 7–9).

**T6A5: three two-leaf IFE swing-out plug doors, widening the car by up to 25 cm** (textbook pp. 8–9, 13) [S]. Closing
onto an obstacle a door retries and stays open after three attempts; opening into one it stops, tries twice more, then
stays partly open. A harsh warning, and a three-tone gong after closing on later series (Caletka, slide 35; DPP: series
2 and 3). Braník's platform edges were held to 24 cm for these doors.

**Škoda cars: outward sliding-plug doors** [S]:
- **14T**: six Bode doors, door 1 the driver's; "SST-E-Z" probably Schwenkschiebetür–elektrisch–Zahnriemen [E]. Bode's
  double-leaf BIDS spans 1,300–1,950 mm clear and uses about 150 Ws a cycle. The automat closes a door after **about 5
  s** with nobody passing (exam Q139); three attempts on an obstacle; the display shows six rectangles, green closed,
  yellow request, red open; a gong-volume button; the emergency lever brakes at maximum service when moving (textbook
  pp. 7–8, 10).
- **15T**: six double-leaf doors, each with its own control unit, and a swing-out cab door widening the profile (pp.
  6–7); three attempts; the emergency lever gives maximum service brake, the first rail-brake step and the bell.
  Bahoza's 130 W "DPJ-4 15T" is plausibly the cab door's drive [E].
- **52T: five double-leaf ULTIMATE Europe doors, 1,300 mm clear**: system 131 kg, actuator 51 kg (from 62), sensitive
  edges on both leaf edges, SIL2 control (Railvolution); boarding edge 350 mm (PID). An emergency opening when moving
  also shows that door's camera (52T test Q5067).

**Rules** [S]: the closing warning is acoustic and optical together, **at least 3 s** (D 1/2 art. 12, p. 60). PID
4.2.4.5: passenger buttons dark until released, green when released or requested, dark while open, dark or red while
closing, flashing green in AUTOMAT.

**Tones.** Each type's door buzzer sounds different (maintainer, #1007). The sources name the signals but describe none
[?]: the T3's buzzers (part 24 § 7), the T6A5's harsh warning and later gong, the 14T's gong-volume button, and on the
15T a door warning and a tone for a ramp request (DPP's 2011 handbook, `dpp/oskar-15t-2011.pdf`). So each is taken
from a recording (tram-photos.md, tier 5).

**Missing [?]:** doorway height, leaf widths and colours; any door tone's pitch and rhythm; the 14T's door widths and
times. The held fault recording `audio/oskar-porucha-blok-dveri.wav` (GSM 6.10, 58 s) is not decoded.

## 3. Current collectors

Held: ČKD part 10 `ckd-t3su/T3SU-10-Pantografovy.sberac.pdf`, part 11 `ckd-t3su/T3SU-11-Stahovak.pdf`, KT8D5 part 27
`ckd-kt8d5/casti/KT8D5-27-Pantografovy.sberac.KE23.KE29.pdf`; a Russian KE-13 page
`web/poezdvl/konstruktsiya-tokopriemnikov-i-ikh-obsluzhivanie.html` and drawing `web/kharkov/pantograph_x1.gif`;
Stemmann 2008 `equipment/pantographs/stemmann-wayback/stemmann_local_traffic_series_en_20081116.html` and 2012
`equipment/pantographs/stemmann-survey/135_STEMMANN-TECHNI.pdf`; Sécheron
`equipment/pantographs/secheron-spl/SG480337BFR_C07_Brochure_Pantograph_SPL_09.24.pdf`; Lekov
`equipment/pantographs/lekov-wayback/`; DP kontakt 2/2016
`equipment/pantographs/dpp-dpkontakt-2016-02/2020-04-17-12-03-40_02-Unor.pdf`; Leksa, VŠB 2017 `theses/vsb_thesis.pdf`.
Online, not held: "Červen 1996" https://www.prazsketramvaje.cz/view.php?cisloclanku=2016070101.

**Every high-floor Tatra except the T6A5 has ČKD's diamond KE 13**, now listed as "Alfa Union KE 13M" [S]. Alfa Union
(1997) bought ČKD Trakce's and Siemens/ČKD's documentation; it lists no pantograph. The other types have electric
single-arm pantographs (§1.1); the 52T's is "?" everywhere.

| Collector | Drive | Force | Mass | Heights | Head, base | Raise / lower | Source |
|---|---|---|---|---|---|---|---|
| ČKD KE 13 ("KE 13M") | springs raise; a hand rope through a 1:2 winch lowers | 70 ± 40 N | 137 kg | folded head 740 mm above the base mounting; stroke 2,300 (top 3,040 [D]); free lift 3,200 (KE 21) | 2,000 mm over the horns (KE 21); base 1,452 wide, lower pivots 935 apart | by hand | part 10 |
| KE 23 (aluminium) / KE 29 (carbon), KT8D5 as built | a cord releases the latch, springs raise; rope lowers | 70 ± 10 N | ~160 kg | working 430–2,630 mm; stroke 2,400 | 1,680 mm over the horns; strips 1,050; head 265 deep on 8 springs | by hand | part 27 |
| Stemmann Fb 500.54 / .97 | 24 V motor, crank | – | – | – | – | – | no datasheet |
| Stemmann Fb 800 (the 15T's Fb 800.25) | 24 V spindle | 60–120 N | 153 kg | folded 270 mm without insulators, 2,330 long; max 3,300 | 1,700 mm; strips 1,050, 300 apart; base 850 × 1,000 | < 6 s | Stemmann 2008 |
| Sécheron SPL26 | 24 V linear actuator, main spring | 60–110 N | 158 ± 5 kg | folded 400 mm above the roof; working 600–3,000 (order code 2,900) | frame 1,000 × 1,700; head 220 high, 300 deep | ≤ 10 s | SPL 09.24 |
| Stemmann de-icer ("NIS 103.200"), ploughs 5412, 5417 (12/2015), 5415 (1/2019) | air from a 24 V compressor | – | – | lowered 4 cm at insulators for Výtoň and Výstaviště | felt roller in 99.5 % glycerine | up about 3.5 min after the compressor starts | DP kontakt |

**KE 13** [S part 10]: a parallelogram keeps the strips level, **1° against the direction of travel**; 50 N sideways at
mid-strip turns the head about 30°; with 7 kg at the rope attachment it balances mid-stroke; it is parked at mid-height
in depots. The Russian page [S]: the head swings up to 15° each way; joints bridged by shunts of at least 25 mm²; four
silent-block insulators; a latch catches a sharp lowering; friction spreads the real force over 30–110 N. Winch (part
11): 1:2 discs, a 3 m × 8 mm hemp rope, 13 kg, a 10 N take-up spring; hooks on the cab's left (t3.md T3-E1). **KE
23/29** [S part 27]: 750 A running, 80 A standing; strips replaced at 2 mm. From late 1995 DPP fitted KT8D5 KE 23s with
KE 13-type double heads ("Červen 1996"), which may explain 9048's KE 13M [E].

**Single-arm data** [S]: the Fb 700 is 133 kg and rises to 2,970 mm in under 5 s; Stemmann builds them on cast-resin
insulators, with a steel lower and an aluminium upper arm. The SPL26 draws 260 W moving, nothing at rest; feet 1,349
and 2,199 mm and head pivot 2,049 mm from the upper arm's front; an optional drop device lowers it in about 3 s;
standard colours RAL 7011, 1003, 3020, 9011. Lekov EPDE (Blovice; later Faiveley, now Wabtec): 750 V DC, 24 V DC
control, IP65; 1,000 A (01-2600), 900 A (02-3100); the suffix is probably the top height in mm [E].

**Working them** [S DPP]: T6A5 lit buttons NAHORU / DOLŮ (DOLŮ wins), the motor works with the control off, a crank
stored over door 1, only the first pantograph of a set up, a 2×T6A5 set's pantographs 70 cm further apart than a
2×T3's; KT8D5.RN2P raised only with the disconnector at "1", normally on the front one; 14T and 15T buttons and a
ceiling crank hole, the 14T's earthing button only 2 min after lowering. D 1/2 signs "Stáhni sběrač", "Zvedni sběrač",
"Změna sběrače"; insulators and crossings in rules-d1-2.md D12-D5, D12-D6. The second car of a T3 pair could reset a
contact point under the train (Caletka).

**History** [S]: trolley poles until 1964–66 (6002 keeps one). Between 27 June and 1 July 1996 the fleet changed from
aluminium strips on a greased wire to carbon strips in double heads on a dry wire: less wear and noise, lower force.
Ploughs carry bronze-edged strips 1 November–31 March, since the frost of 1 December 2014 stopped 16 of 22 lines.
Arcing grows with ice (Leksa).

**Colour.** Most are yellow; museum and retro cars from Střešovice often have them orange (maintainer, #1007). The
type tables give RAL 1003 for the modern cars (§9). A car's colour is read from its photos.

**Missing [?]:** Fb 500 data (not on Stemmann's 2003–2006 pages either, read 2026-12-03: Fb 700, 700S and 800 only);
Lekov dimensions; the KE 13M as now built; roof positions; the colour (§12); the 52T's;
any recording of a Prague pantograph.

## 4. Seats and saloon

Held: Commons interiors `equipment/seats/commons-interiors/`; Fainsa
`equipment/seats/fainsa-wayback/fainsa_tren_referencies_2011.pdf` (photo `ref_p25_praha_kt8d5n2_interior.jpg`),
`fainsa_Aplicacions_ARIANNE_2011.pdf`; Vogelsitze `equipment/seats/vogelsitze-wayback/vogel_pino_2005.pdf`,
`vogel_E-Teile-Pino_2013.pdf`, `vogel_wing-vs-sockel_2013.jpg`; STER `equipment/seats/ster/`; PID 2016
`equipment/seats/pid-zkouska-obsaditelnosti-2016/zkouska_obsaditelnosti_sbornik_2016.pdf`; Škoda's 15T sheet
`equipment/seats/skoda-15t-productsheet/skoda_forcity_alfa_praha_15t_productsheet_439.pdf`;
`photos/52t/dpp-2450-interier-1.webp`; `ckd/type-drawings/VT6A5.gif`. Online, not held: Forbes.cz, 27 Sep 2026,
https://forbes.cz/tuzemska-vitra-pribeh-zidle-kterou-i-diky-tramvajim-znaji-temer-vsichni-cesi/.

**The T3's seat** [S]: Miroslav Navrátil's 1959 glass-laminate shell chair (Vertex Litomyšl), adapted by ČKD and made
by Plastimat Hradec Králové, in the T3 from 1964, **red and grey** after trials in blue and yellow. A 2012 photo:
glossy shells on grey tube frames whose loop is a grab handle; a vented pedestal holding the heater; grey marbled
walls; a ribbed rubber floor. The parent chair measures 81 × 46 × 50 and 79.5 × 46 × 54 cm (Moravská galerie); seat
bases RAL 7043.

**Modern makers** [S]: **Fainsa Arianne** (T3R.P, T3R.PV, T3R.PLF, KT8D5.RN2P, T6A5), a one-piece shell with a
**rectangular hand-hole in the back's top**; anthracite, 1+1 and wall-mounted on the T3R.P with traffic-yellow poles;
light grey with burgundy pads in the KT8D5.RN2P's middle. **Vogelsitze Pino** (15T, 15Tf), 4.9–5.8 kg; the fan site's
"šedá (RAL 6500)" is RAL Design 000 65 00, a light grey shell, with a red RAL 3001 rear cover [D]. **Vogelsitze City
Wing** (41 15T), beech plywood with a rubber pad; DPP began replacing the wooden 15T seats in 2015. **MSV interiér**
(14T), design by Patrik Kotas; the 2007 car had white shells and red pads. **STER 8MI** (52T), leatherette, red pads on
grey shells, 2+1.

**The Pino is the one dimensioned seat** [S]: 420 mm a place, 870 for two; 930 high, seat 455; back 547 above the seat,
handle 70; depth 585, pan about 420; wall-rail cantilever at 355.

| Type | Seats / standing | Layout |
|---|---|---|
| T3SUCS | 24 / 86 (DPP); 24 / 138 at 8/m² (fan site) | 1+1; T3SU 7001–7020 1+2 (Caletka) |
| T3R.P | 24 / 86 (DPP); 22 / 138 (fan site); 22 (PID 2016) | 1+1 |
| T3R.PLF | 22 / 105 (DPP); 21–22 / 149, new series 26 / 138 (fan site) | low-floor middle |
| T6A5 | 25 (last series 31) + 92 (75) (ČT24) | 1+1 in 1995, 1+2 later |
| KT8D5.RN2P | 56 / 171 (cs.wiki); 50 / 272 (fan site) | low floor 350 mm, three steps to 900 mm; heated seats |
| 14T | 69 / 210 at 8/m² | longitudinal; transverse in 31 of 55 by autumn 2023 |
| 15T | 61 / 119 at 4/m² (Škoda); 57 (PID 2016) | 2+1, mostly forward |
| 52T | 70 (44 forward) / 173 at 5/m² (DPP) | flat floor; 2 wheelchair, 2 pram places |
| T3 5602 / T4YU 5500 | 50 / 42 seats | 2+2 / 1+2 |

Standing areas (PID 2016, p. 22) [S]: T3R.P 15.4 m², 14T 24.2 (27.3 after the facelift), 15T 29.7. Under the seats [S
DPP]: sand boxes under the first seats (T3SUCS), the battery switch under the last left seat (T3R.P, T6A5), sand under
the benches (14T). Finishes: umakart and rubber floors on the old Tatras; yellow handrails and grey anti-slip floors on
rebuilt cars; stainless poles on Škoda cars.

**Floor plans** [S]: ČKD's dimensioned type drawings show every seat in plan: `ckd/type-drawings/VT6A5.gif`,
`VT3RF.gif` (the T3R.F, a T3 rebuilt for 1,524 mm gauge: single seats along both sides, doorways 1,200 mm),
`VKT8D5.gif` and `VKT8D5N.gif` (the original KT8D5 and its low-floor middle). Škoda's 15T sheet (p. 2) has a side view
and a plan in vector form, so it renders at any scale. None shows the T3R.P, T3R.PLF or KT8D5.RN2P as rebuilt, nor the
14T or 52T [?]. The 2011 15T handbook's camera drawing (`dpp/oskar-15t-2011.pdf`) is too coarse to count seats.

**PID's occupancy test of 2016** (`zkouska_obsaditelnosti_sbornik_2016.pdf` pp. 16–17, 22) [S], for boarding: people
put into a standing car step by step.

| Type | Standing m² | Seats | 90 % / 100 % of the peak standard | Measured maximum | Maker's maximum | Standing / m² at the maximum |
|---|---|---|---|---|---|---|
| T3R.P | 15.4 | 22 | 63 / 70 | 110 (125 in 2007) | 160 | 5.71 |
| 14T | 24.2 | 67 | 117 / 130 | 205 | 279 | 5.70 |
| 14T facelift | 27.3 | 67 | 117 / 130 | 220 | 279 | 5.60 |
| 15T | 29.7 | 57 | 117 / 130 | 280 (packed) | 283 | 7.51 |

The T3R.P felt full at 65, so the standard was to drop to 65 a car; the 14T held about 120 (its standard 130 → 120,
kept off line 9); the facelift's transverse seats added about 9 %; the 15T felt full at about 140.

**Missing [?]:** dimensions of the other seats; handrail and floor RAL codes; plans of the rebuilt Tatras, the 14T and
the 52T.

## 5. Couplers

Held: Ivanov §§ 12–13, 40; `web/kharkov/coupling_x1.gif`; KT8D5 part 28
`ckd-kt8d5/casti/KT8D5-28-Kontaktni.teleso.sprahla.pdf`; Commons photos
`equipment/couplers-wheels-hvac/commons-couplers/`; exam Q30 in `dpp/testy_d1_4_technicka_priprava_20260201.pdf`.

**The "Prague" coupler is ČKD's handshake bar** (Ivanov § 12) [S]: a **45 × 45 mm** square bar with a cast head, pinned
to an identical head by two vertical pins; a sprung yoke at the car end; a bracket with a locking roller holds it level
when solo. **Every car of a set is powered, so the bar carries no traction force**: it keeps the cars apart, damps
jerks and tows. Control runs through a jumper (§ 40): a 440 × 160 mm lid under the windscreen over a 26-contact socket;
a leather-covered hose of 1,700–2,440 mm, plugs fixed by M16 screws; a 4-wire loudspeaker jumper. A 2007 photo shows a
T3R.P's jumper near a corner, not the middle: the rebuild may have moved the sockets [E].

**Hidden on later cars** [S]: T3R.P behind covers, T3R.PLF behind a curtain (removed before coupling); KT8D5.RN2P
sprung, behind curtains; 14T folded under the front; 15T a tow bar behind a removable nose panel (articulated-trams.md
§3). Nothing on the 52T's. **The T6A5 alone had an automatic coupler** (textbook p. 9) [S]: +GF+ with a Sécheron
electrical head carrying 24 V and 600 V, so the rear car could run with its pantograph down; coupling at no more than
**3.5 km/h**; an adapter behind door 3 for a Prague coupler. The KT8D5 manual has a 75-contact head, 412 × 146 × 50 mm,
6.3 kg (part 28); Prague's KT8D5s used the bar.

**Height and swing.** ČKD's type drawings give the bar's axis **520 mm above the rail on the T3R.F**
(`ckd/type-drawings/VT3RF.gif`) and **about 545 mm on the T6A5** (`VT6A5.gif`) [S]. eltroll2's T3SU drawing gives 525 mm
([tram-types.md](tram-types.md) §2, online, not held). Efremov 1970 draws the Tatra coupler (Fig. 7.3, pp. 173–175:
forked head with a jaw, rod, U-shaped yoke, conical spring) without dimensions. So a T3's bar is at 520–525 mm,
against the game's 0.59 m from other models (docs/knowledge.md, *The T3 and the network it runs on*) [D]; a tape on a
Prague car settles it. No swing
angle was found [?]. The apron is 120 mm above the rail (Ivanov § 13). The bar reaches past the body [D]: **T3 552
mm** ((15,104 − 14,000) / 2, as eltroll2 states; ČKD's T3R.F drawing 472 mm, 14,944 mm over couplers), **T6A5 700 mm**
(ČKD's drawing: 16,100 over couplers, 14,700 body; 600 from the 15,900 given elsewhere), **KT8D5.RN2P 470 mm** (31.24
m). Ivanov limits a T3 to R 15 m alone and R 18 m in a train; reverse curves need R 30 m or a 7 m straight [S]. On R 18 m the bar lies about **23° off each car's axis** (28° on R 15 m), so it needs about ±25°
of swing [D].

**Missing [?]:** a coupling height measured on a Prague car; swing limits; the head's dimensions; the 52T's coupler.

## 6. Wheels and profiles

Held: the S49 article `equipment/couplers-wheels-hvac/prazsketramvaje-s49/s49_2010031701.html`; DPP's 2025 wheel
contract `equipment/couplers-wheels-hvac/smlouvy-35202125-kola-obruce/` and notice
`equipment/couplers-wheels-hvac/ted-243339-2026/ted_243339-2026.pdf`; the BT1 contract
`equipment/couplers-wheels-hvac/smlouvy-36179725-bt1-15t/soubor_43864653.pdf` and notice
`equipment/couplers-wheels-hvac/ted-241486-2026/ted_241486-2026.pdf`; the RICE report
`equipment/motors/zcu-partnerstvi-2013/22190-057-2013.pdf`; Ivanov §§ 8, 23; `ckd/t2-leaflet.pdf`.

**"VM" is Prague's old profile, "PR-1" (PR-01) DPP's own**, made around 2009 by the University of Pardubice [S]. VM: 20
mm flange, 86 mm tyre, 12 mm grooved-rail limit, 16 mm legal minimum since 2008. PR-1: 22 mm flange, 100 mm tyre. Tried
from 2010 on six cars of line 19, each pair one car per profile. Rail heads: NT1 grooved 6 mm radius, S49 13 mm. DPP's
2025 contract [S]: "Monoblok-složené kolo D700 PR1 opr. 100mm", "Obruč kola 666 x 98mm 15T", "Obruč kola LK 610 PR1 14T
100mm"; unpublished drawings "Jízdní obrys PR-1 100 mm" and "PR-K pro obruč 15T"; steel 12 063.7, 880–1,080 MPa,
269–330 HB. So the 15T's "K" is PR-K and the 52T's "K100" probably PR-K on 100 mm [E]. Profiles change wheelset by
wheelset at re-profiling [D]; "U13" is unexplained [?].

**15T Bonatrans BT1** [S]: **666 mm** contact circle, 98 mm tread; PUR segments between tyre and hub; parking-brake
surfaces 103.5 mm wide on 570/470 mm diameters; 175 mm tapered bearings; ten M10 threads on a 360 mm circle for the
motor; three blue stripes at 120°. Up to 450 are being bought.

**T3 resilient wheel** (Ivanov) [S]: 700 mm, 590 mm inside the rim, an 86 +1 mm rim; two rubber inserts at least 19 mm
thick (48–54 Shore); two 25 mm² copper braids, never painted; pressed on with 142 kN at 0 °C, 183 kN at 20 °C. Turned
down to 600 mm (ru.wikipedia), it spins 16.7 % faster and lowers floor and couplers about 50 mm [D]. Other new
diameters: 14T 610 mm (SAB V60 insert), 52T and T2 640 mm, EVO1 610 mm (530 worn).

**Missing [?]:** coordinates, flange angle, taper and worn limits of every Prague profile.

## 7. Air conditioning

Held: Konvekta `equipment/couplers-wheels-hvac/konvekta-kl20e/KONVEKTA_KL20_facelift.pdf` (2012), `BAKL2E0101A.pdf`
(2017); Bahoza `equipment/couplers-wheels-hvac/bahoza/klimatizacni-jednotka-typ-ktv-1-14.html`,
`klimatizacni-jednotka-hvac-typ-klmt-15002-16.html`, `klmt15002_big.png`, `reference.html`.

**Most rebuilt Tatras have no cab A/C** (§1.1). Bahoza delivered 92 KALBA-1 for DPP's KT8s, no data published; the
T3R.PLF's SR-10R dates from June 2014 on 8255; its roof hump holds TV Progress, not A/C [S]. **KL20E facelift**, a 24 V
bus driver's unit [S]: **4.3 kW cooling**, 700 m³/h, R134a 0.7 kg, 68–75 A, **1,300 × 791 × 206 mm, 53 kg** (2017
manual: 1,315 × 802 × 181 mm, 1.3 kg). Turned on with the heater switch anticlockwise; three stages, 5–10 °C below
outside; no start below 24 V, off below 20 V (T3 textbook p. 21).

**Škoda cars** [S]: 14T a cooling-only Thermo King RAC 4-DP over the cab. 15T a Bahoza S78S in the cab; saloon
**KTV-1** heating and ventilating only: 600 V 6 kW, 1,800 m³/h, ≤ 62 dB(A), 1,596 × 1,359 × 495 mm, 175 kg. 15Tf **KLMT
15002**: 16.7 kW cooling, 6 kW heating, 2,300 m³/h, R134a, compressor on its own converter from the line, **≤ 62
dB(A)**, **1,750 × 1,596 × 491 mm, 398 kg**, a low box with two round fans on a chequer-plate top; the 15T type table's
43,790 and 44,300 kg put the A/C at 510 kg a car [D]. ENIKA is to cool the older 15T saloons: 9239 to Łódź in October
2026, 123 to follow (kurzy.cz); three iGlacio 17AC/6AC a car, 17 kW each, per IndexBox [unconfirmed]. 52T: whole-car
A/C, natural refrigerant (PID).

**Missing [?]:** the KL20E's roof position; the number and places of KLMT units; data of the KALBA-1, S78S, RAC 4-DP,
SR-10R, 52T and iGlacio units.

## 8. Motors, gearing, bogies and brakes

Held: ČKD parts 04 `ckd-t3su/T3SU-04-Trakcni.motor.TE.022.pdf`, 05 `ckd-t3su/T3SU-05-Celistova.brzda.a.brzdic.pdf`, 22
`ckd-t3su/T3SU-22-Kolejnicova.brzda.pdf`, 27 `ckd-t3su/T3SU-27-Otoceni.podvozku.a.vymena.motoru.pdf`; KT8D5 parts 03
`ckd-kt8d5/casti/KT8D5-03-Trakcni.motor.TE023.pdf`, 04 `ckd-kt8d5/casti/KT8D5-04-Brzdic.LA20.pdf`, 05
`ckd-kt8d5/casti/KT8D5-05-Kolejnicova.brzda.FC33.pdf`, 07 `ckd-kt8d5/casti/KT8D5-07-Tachoalternator.TAP24-8.pdf`;
eltroll2's drawings `equipment/motors/eltroll2-t3su/`; Vik 2016
`equipment/motors/zcu-vik-2016/BP-Jiri_Vik_kompletni.pdf`; Čepák 2012 `equipment/motors/zcu-cepak-2012/DP_Cepak.pdf`;
Škoda `equipment/motors/skoda-components-catalogue/Skoda-catalogue-Components-EN.pdf`,
`skoda/forcity-alfa-praha-produktovy-list.pdf`. Held, unused: Dvořák 2014 and Nowakowski 2019 in `equipment/motors/`.
Online, not held: https://eltroll2.ru/tram/Tatra_T3SU_M2.php; Do, Herman, Hurák 2020, https://arxiv.org/abs/2001.10231.

### 8.1 Motors

**ČKD's sheet settles the TE 022 J** (part 04) [S]: four-pole series motor, two in series on 600 V; **40 kW at 300 V,
150 A, 1,750 rpm**; 320 kg; 4,200 rpm maximum; field to 55 %; 145 commutator bars; 7.5 m³/min from the motor-generator;
efficiency about 91 % near 100 A, 82 % at 400 A. "45 kW hourly at 150 A" (eltroll2, ru.wiki) cannot be right: 300 V ×
150 A is 45 kW of input [D]. This settles tram-types.md §8's row. The curve is in t3-accelerator.md §5.2; a second
reading here agrees within about 4 % (full field) and 8 % (weak field) [M].

**TE 023**, the self-cooled twin (KT8D5, T6A5, KT8D5.RN2P; part 03) [S]: 45 kW at 175 A, 1,720 rpm, or 24 kW at 100 A,
3,910 rpm at 55 % field; 287 kg; 4,350 rpm; a shaft fan drawing air through louvres in the car side. At 300 V: 1,860
rpm / 206 N·m at 150 A, 1,620 rpm / 308 N·m at 200 A [M]. Rebuilt T3s cool the motors with two RVK250 fans (0.55 kW,
1,380 rpm) instead of the motor-generator (SMD16Ab, 5 kW, up to 2,500 rpm); chopper fans run at 2,650 rpm [S type
tables].

**Škoda** [S]: 14T six asynchronous **8MLU 3436K/4**, 90 kW at 1,973 rpm, 4,800 maximum, a bogie's two as one group.
15T sixteen **HLU3436 P/44-VA** wheel motors, 46.6 kW at 196 rpm (706 maximum), water-glycol cooled, each driving a
free wheel through a tooth coupling (Vik § 3.5.1; Čepák § 2.2): 2,270 N·m rated [D], "/44" read as 44 poles [E]. 52T
unpublished; reportedly from the ForCity Plus of Frankfurt (Oder), Cottbus and Brandenburg, whose sister has two 100 kW
motors a bogie (Urban Transport Magazine). Škoda's catalogue: 60–120 kW, 300–400 kg.

**Heritage motors** (fan site notes) [S]: Křižík MVB35 25.7 kW; Křižík MD39 and Kolben TM40 29.4 kW; Kolben TM60 34 kW
in Prague (44–48 elsewhere); Škoda TIS32 34 kW; Škoda AD28 and ČKD TM28 40 kW (3062, 3083, 3098).

### 8.2 Gearing

**The T3's "PP 7,43" is a single-stage hypoid gear of 7 and 52 teeth: 7.4286**, on an Elbe/Soko cardan; life 500,000
km; input about 3,000 rpm continuous, 4,000 briefly (eltroll2) [S]. Soviet T3SUs had two-stage boxes: "flat" 18/34 spur
and 10:39 bevel, 7.36, to 80 ‰; "hill" 9.36, 80–100 ‰, 50 km/h; the two-stage box reverses the motor (part 27) [S]. The
type tables fill two gaps of tram-types.md §§4, 8 [S]: **T6A5 "PP 7,43 hypoidní s torzní vzpěrou"** (ru.wiki's
two-stage box is the T6B5's); **KT8D5.RN2P "PP 7,36 s čelním a kuželovým soukolím"**, as the T3SU's 34/18 × 39/10 =
7.367 [D, tooth counts unconfirmed]. The KT8D5 drives a TAP-24-8 tacho-alternator from each gearbox (12 slots, 4 poles;
part 07). **The T-2's gear is two-stage, helical spur and bevel, 7.36** (Efremov 1970 p. 371) [S]; ČKD's K2 curves use
8.77 and the T6B5's manual 7.36 (tram-types.md §§ 2, 4). Efremov's Table 5.4 (p. 143) measured the **T-3 at 85–91 dB
inside and 88 dB outside at 10–40 km/h**; no gear whine of a Tatra was measured on its own [?].

### 8.3 Bogies and masses

**Every Tatra bogie from the T2 to the KT8D5 is a two-motor ČKD bogie of 1,900 mm wheelbase** (eltroll2) [S]:
lengthwise motors and cardans; a frame of gear cases and beams pinned with rubber; rubber-sprung wheels; two
coil-spring sets with rubber rings, each an outer 32 mm bar of 5 turns and an inner 20 mm bar of 8.5 (ru.wikipedia);
rated 11 t. The T3's came unchanged from the T2; the T6A5's derive from the KT8D5's.

| Type | Pivots, mm | Wheelbase | Bogie, kg | Empty axle loads, kN | Empty / full, kg |
|---|---|---|---|---|---|
| T3, T3M | 6,400 | 1,900 | 3,700 (3,750 Soviet) | 43.4 / 41.5 | 17,000 / 28,300 |
| T3SU, T3SUCS | 6,400 | 1,900 | 3,700 | – | 15,800 / 27,200 |
| T3R.P, T3R.PV | 6,400 | 1,900 | 3,700 | 45.3 / 41 | 16,800 / 27,900 |
| T3R.PLF | 7,500 | 1,900 | 3,765 | 51.5 / 45 | 19,675 / 32,000 |
| T6A5 | 6,700 | 1,900 | 4,310 | 55.5 / 47.7 | 20,600 / 32,700 |
| KT8D5.RN2P | 7,500 | 1,900 | 3,860, 4,040 | 59.2 / 46.9 / 46.7 / 58.7 | 43,100 / 66,100 |
| 14T | 6,300 » 4,300 » 6,300; centres 10,600 | 1,880 | 4,360 | 71.8 / 67.5 / 66 | 40,000 / 61,800 |
| 15T | 7,750 » 1,900 » 7,700 » 1,900 » 7,750 | 1,900 | 5,250 outer, 4,890 inner | 51.9 / 66.4 / 67.1 / 49.1 | 43,790 / 63,700 |
| 52T | – | – | "?" | – | 48,000 / 64,600 |
| EVO1 | 7,000 | 1,780 | – | 50.4 | 20,000 / 27,770 |

(Type tables [S].) For [articulated-trams.md](articulated-trams.md) [D]: the 14T's 1,880 mm, there only for the 19T, is
now stated for the 14T; the 15T's 7,750 / 7,700 / 7,750 mm agree within 0.05 m with §3a's drawing. Also [S]: the 14T's
fixed bogies yaw ±1–2°, and cracked cross-members kept 9114, 9140, 9170 out from 2014 to 2018/19; the 15T's free wheels
sit on drop-centre axle beams with silentbloc primary springs (Vik); the KT8D5.RN2P numbers its bogies 1–3–4–2.

### 8.4 Brakes and sanders

**Every Tatra brakes in three stages** (T3 textbook p. 5) [S]: electric (regenerative on TV Progress); a
spring-applied, solenoid-released brake on each motor shaft that **takes over at 5–3 km/h**; battery-fed track magnets,
two a bogie, past the parking position (rear bogie, then both). The T3's drum, FC33 and deceleration values are in
t3-accelerator.md §5.1. Added [S]: MB 225 linings 11 mm new, 5 mm worn, the brake 32 kg, acting "only when the electric
brake fails or at low speed" (part 05); actuator rod force 540 (BR 232) or 670 N (LA 13); LA11 on DPP's T3s, LA20 810 N
on the KT8D5 (part 04). The **FC33** weighs 161 kg and hangs **12 mm above the rail with new wheels** (part 22; KT8D5
part 05); its pull depends on the battery (DPP). T3R.P: the drive pedal releases the shoe brake; out of parking the car
can roll back; a button holds it for hill starts. Electric brake to [S]: T3 family 5–3 km/h (LO relay 120 A); T6A5
about 4 km/h; Škoda cars standstill (14T load-corrected); the 52T's friction brake is electromechanical, without
hydraulics. Track-brake steps: T6A5 8 rear, 9 both; 14T stage 1 bogie 3, stage 2 all; 15T stage 1 bogies 3 and 4 (FC63:
40 A, 102 kg). T6A5 blending: tram-types.md §4.

**Sanders** [S]: T3 both first-axle wheels, by Bowden cable, heated boxes under the first seats; T3R.P electric sanders
ahead of the first bogie (right) and third axle (left); 14T axles 1 (both), 3 (left), 5 (right); 15T axles 1, 3, 5,
both sides. **Decelerations**: an empty Ostrava T3 measured at most about 1.55 m/s² (Do, Herman, Hurák 2020) [S],
against Ivanov's 1.8 service and 2.3 emergency; four FC33s (240 kN) at friction 0.1–0.2 add 1.4–2.8 m/s² on 17 t [D].

**Missing [?]:** Škoda and heritage motor curves and masses; the T6A5's motor; tooth counts of the T2, T6A5, KT8D5,
14T; decelerations of the Škoda types, T6A5, KT8D5; magnet friction; disc diameters; the 52T's bogie limits and
track-brake force.

## 9. Paint

Held: the type tables; the side views (livery layouts); seznam-autobusu.cz. Held, not read for colours: PID's
appearance manual (2023, livery and interior placement)
`equipment/ois-displays/pid-standardy-tram/SK_tram_priloha_manual_jednotneho_vzhledu_vozidel_2023-01-01.pdf`.

**Only the type tables give paint codes**, each RAL with a Czech code (RAL 1015 = cz6050, 3020 = cz8140, 7043 = cz1100,
1003 = cz6200); no DPP document confirms them [S]:

| Livery | Body | Roof | Underside | Pantograph | Bumpers | Numbers |
|---|---|---|---|---|---|---|
| Cream-red: T3 family to T3R.PLF ("r", "f" groups) | cream RAL 1015, red RAL 3020 | RAL 7043 (also seat bases) | RAL 7021 | yellow RAL 1003 | brown RAL 8017 (not T3R.PLF) | yellow RAL 1018 |
| Wine-silver: T3R.P 8160, 8571, 8574, 8575; plain T3R.PLF group | silver "RAL 629B3 (Akzo Nobel)", red RAL 3003/3004 | RAL 7043 | RAL 7021 | RAL 1003 | black RAL 9005 | RAL 9005 |
| T6A5; KT8D5.RN2P (also RAL 7043 between windows) | white RAL 9016, red RAL 3020, black RAL 9005 | RAL 7043 | RAL 7021 | RAL 1003 | silver RAL 9007 (also doors) | RAL 1018 |

"629B3" is an Akzo Nobel code, not RAL Classic. seznam-autobusu.cz adds [S]: the PID scheme (grey, red vertical
stripes) on 9112 and the 52T; white-red with a yellow front on the 15Tf; silver-red on the 15T, repainted 2025;
red-white-grey on the T6A5 and original KT8D5; blue-cream on 5602; blue-white on 5573; khaki on 4072.

**Missing [?]:** confirmation of every code; the Škoda cars' codes; handrail and floor colours.

## 10. The on-board computer and displays

The maintainer called this a research task of its own (#1007). Bus on-board computers, which communities such as OMSI
simulate in detail, belong to the bus backlog (maintainer, #1007).

Held, under `equipment/ois-displays/`: PID's tram standards
(`pid-standardy-tram/Standardy_kvality_tram_2016-01-01.pdf`, `Standardy_kvality_tram_2025-02.pdf`,
`Standardy_kvality_tram_2025-02_komplet.pdf`, LCD samples in `pid-lcd-manual-extracts/`); the information-system annex
of Dec 2024 ("OIS annex", `pid-standardy-tram/SK_tram_priloha_odbavovaci_a_informacni_zarizeni_2025-01-01.pdf`); the
certified-device list of 16 March 2026 ("PID list",
`pid-standardy-tram/SK_tram_Seznam_certifikovanych_zarizeni_TRAM_2026-03-16.pdf`); textbook photos
`dpp-textbook-extracts/`; Eichler, ČVUT FD 2019, `cvut-eichler-2019/F6-BP-2019-Eichler-Adam-Bakalarka_sm.pdf`; DPP's
bus on-board-computer specification
`smlouvy-palubni-pocitac-sw/RD_Priloha_2b_Palubni_pocitac_specifikace_ovladaciho_SW.pdf`; DPP tests
`dpp/testy_d1_technika_20120101.pdf`, `dpp/testy_d1_1_pps_20260201.pdf`. Online, not held:
https://www.apex-jesenice.cz/ (its terms forbid copying: the DT 01–04 and ICU 10 sheets were read, not saved);
https://www.buse.cz/; https://www.bobek.cz/buse/; https://wiki.taktpraha.cz/projects/wfdd.

### 10.1 The driver's unit

**Every DPP tram's information system centres on an APEX spol. s r.o. computer** (Jesenice u Prahy, 1992, from
TESLA-VÚST's radio sector) [S]. The fan site's split is in §1.2: **DT-06** on most rebuilt Tatras and 33 of 44 14T,
**DT-01** on the older cars, **DT-04** on the 15T [S]. The PID list names **DT-09** (IBIS + Ethernet; T3R.P, T3R.PLF,
KT8D5.RN2P, 14T, 15T) and **DT-10** (Ethernet; 52T, delivered by Apex through Škoda in 2025), both uncertified because
neither yet meets PID's rules for stop announcements and switching displays to the next stop. Apex lists only DT
01–04; no datasheet or manual of DT-06, DT-09 or DT-10 was found [?].

**DT-06 is Apex's own type name** (focused search, #1007) [S]: DPP bought "50 ks palubních počítačů DT06 pro tramvajové
vozy" from Apex for 2,140,000 Kč without VAT (contract 0005660023, 29 June 2023, one bid; its technical annex 1 is not
published: `equipment/ois-displays/dt06-smlouvy/KS_palubni_pocitace_tram_smlouva25009155.pdf`, annex 2 beside it).
Liberec ordered a "DT06/LTE" in 2025 (`DPMLJ_0280_objednavka_DT06_LTE_smlouva32048268.pdf`), which fits the ex-Liberec
T2R 6003 and 6004 carrying one; DPP's works repaired a DT06 for Strausberg in 2026. DPP's 2023 passenger-counting annex
puts "palubní počítač APEX" on Ethernet (IBIS as fallback) in T3R.PLF, KT8D5.RN2P and 15T, giving GPS position, NTP
time, line and stop numbers (`DPP_APC_priloha1_specifikace_dila_soubor32668583.pdf`). How DT-06 relates to PID's DT-09
is not stated [?]; a later generation or the certified name of the same unit [E].

**What the DT-06 looks like** [S photo; field reading D]: KT8D5.RN2P 9072's cab on 18 August 2013
(`dt06-commons/kt8d5rn2p-9072-cab-2013.jpg`, crop `crop_KT8D5RN2P_9072_2013_apex_touch_unit.jpg`, CC BY-SA 3.0) shows a
compact dark-grey "APEX" unit set into the left of the desk: a landscape colour touch screen (about 7 in [E]), a
touch-memory contact, a speaker grille and a USB port with a blue lamp; the buttons ZAPNUTÍ ŘÍZENÍ, VYPNUTÍ ŘÍZENÍ,
VZAD, PLOŠINA below it. The screen: "Hostivařská", a clock and date, "Nádr. Hostivař", "422" "422" (announcer and
orientation codes [D]), "Terminál podřízený", "22/103" (line/run [D]), "9072", buttons Dispečer, an icon, a green
"Vyhlaš" and an "X" box (no switch set [D]). "Terminál podřízený" on unattended cabs (also on the DT-01 of a T3SUCS in
2011, `dt06-commons/t3sucs-cab-2011.jpg`) suggests the inactive cab's or second car's unit follows the driving one [E].
No photo of a DT-06 in a T3R.P or 14T cab was found [?].

**A fan's simulator of the DT-06** (YouTube 3KEipxzmIy4, "PP APEX DT-06 – Tramvaje Praha (DPP) – malá ukázka", channel
"MHD praha", 4 Nov 2024, 3 min; watched, not saved) [S video; how far it copies the real unit ?]: log-in "Přihlášení"
with "Kód řidiče" and a keypad, "Potvrzení"; the main screen with "Příští zastávka", "Cílová zastávka", "Hlásič",
"Orientace", a line for the departure time and stop ("19:01 Sídliště Řepy") or "Zátah – jízda bez cestujících",
"Linka / pořadí" ("10/315", "0/83" for a depot run), "Ev. číslo", buttons Dispečer, Menu, Vyhlaš (orange) and a green
"A"; "Hlášení" with eight canned announcements (Porucha, Omluva za zpoždění, Konečná zastávka, Trvalá změna linky,
Vyčkáváme na odj. dle JŘ, Přepravní kontrola, Přestup na metro, Přerušen provoz metra); "Změna linky a pořadí" with a
keypad. Its fields match the DT 04's and the 9072 photo's. DPP's 2017 exam (q. 175): the inverse line number of a depot
run is set by entering 1000 + the line number in "Orientace" mode [S].

**DT 01–03, the keypad units** [S Apex]: a black frame with a **yellow-green monochrome LCD, 4 lines × 20 characters**
(up to 5 × 25); dispatcher keys on top, red "! Tíseň !", blue "Dopravní dispečer", yellow "Vlakový dispečer", white
"Provozní dispečer"; soft keys F1–F4 labelled inverse on the bottom line; a column with "Vyhlášení zastávky", "ENTER",
digits and "Alt menu"; a round Touch Memory log-in contact. DT 01: 205 × 115 × 65 mm, 1.3 kg, 16–32 V at 250 mA, IBIS
master; DT 03 adds a graphic screen and VDV 300 timetable comparison. Prague's keys (2012 exam pp. 24–25): **F1
Poloha** (position), **F2 Linka** (line, the depot code at a run's end), **F3 Cíl** (destination), **F4 uFON**
(microphone), **Alt menu, F3 Síť** (network mode), **Enter**. After a cut under a minute it resumes; with no switch set
after a stop it shows "x" after the "A".

**DT 04, the touch unit (2007–08)** [S]: 640 × 480 colour, 130 × 98 mm, a beige 215 × 141 × 55 mm housing; IBIS,
RS-485, Ethernet. In 15T 9201, 2010 (15T textbook p. 12;
`equipment/ois-displays/dpp-textbook-extracts/ucebnice_15t_apex_dt04_touchscreen_9201_2010.jpg`): next and target
stops, time, date, a large arrow for the radio-switch direction, "Linka hlásič 2", "Orientace 9001", "DORIS 90/041",
"Ev. číslo 9201", buttons "Dispečer", "Menu", "Vyhlaš"; touched "jenom prstem, nikoliv tužkou".

**PID's rules for a new unit** (OIS annex §§ 2–3) [S]: an 8-inch touch screen, at least 800 × 600 px and 500 cd/m²; the
stop's character; the delay in seconds under a minute; position to dispatch at least every 30 s; GNSS time; boot within
90 s; VDV 301 over Ethernet. The legacy IBIS (VDV 300): 4 wires, 24 V levels, 1,200 bit/s, 7E2, master–slave, telegrams
such as "z 973" (destination) and "u 1231" (time); Czech "IPIS" adds formatting and clashing character sets (Eichler).
Panels [S photos]: the 14T has a "HLÁŠENÍ ZASTÁVEK" switch, VÝHYBKA 0/I rockers, an announce button on the handle,
"reset OIS"; the 15T a Motorola hand microphone and "RESET OIS"; "vypnout OIS (APEX)" is shut-down step 7. DPP's bus
specification shows a fuller screen: fields A1–A9, icons B1–B10, buttons C1–C12, card log-in.

### 10.2 Dispatch, radio points and priority

**DORIS**, DPP's telematics, was built by Xanthus around 2005 (a search snippet); positions came from infrared beacons,
now from DPP's Galileo-capable receivers [S]. The unit keeps the punctuality times (rules-d1-2.md D12-J1). Blue key
traffic dispatcher, yellow train dispatcher; a radio or information-system fault means changing the train (PPS test q.
193–198). A run number's first digit is the depot: 1 Hloubětín, 2 Kobylisy, 3 Motol, 4 Pankrác, 5 Strašnice, 6
Střešovice, 7 Vokovice, 8 Žižkov (Caletka) [S]. **Radio points**: the unit sends one of three codes (straight, left,
right), chosen automatically when the stop before is announced, or by hand (T3 textbook pp. 6, 18; T6A5 p. 8) [S];
receiver and call signal in switches.md SW-K2, SW-R2. Contact points use "Výhybka 1"; "Výhybka 0" confirms and cuts
regeneration. **Signal priority** uses three wire contacts (far and near log-in, log-out); a bar on the signal shows
the request and flashes 5 s before proceed (Caletka; PID) [S].

### 10.3 Exterior displays

**Three generations** [S]: roll signs, replaced in Prague by square boards (still on heritage lines, PID 2025 § 4.3.5);
since 1995 only digital panels (PID 2016). **BUSE flip-dot with LEDs ("DOT-LED")**: 10 or 15 mm discs, fluorescent
yellow-green, white or retro-reflective yellow, flipped by a pulse, lit by an LED at night. **Amber LED**, mostly
Bustec, EM TEST on the 15T; PID now requires amber. Matrices (PID list) [S]:

| Panel | BUSE DOT-LED (T3R.P, T3R.PLF, KT8D5.RN2P, 14T) | Bustec amber | EM TEST amber (15T) |
|---|---|---|---|
| Front | BS 210.0D, 19×112 ("na dožití") | BT519.12010 19×120 (rebuilt); BT519.14410 19×144 (15T, 52T) | EM 3TG T15, 20×144 |
| Right side, with an inner route strip | BS 212.0A / .AAA, 19×112 | BT519.12010 19×120, inner LCD except 52T | EM 2,5TG T15, 20×120 |
| Rear and left side | BS 210.0A, 19×28 | BT519.03210, 19×32 | EM 0,5TG T15, 20×32 |
| Run number, front left and right | BS 210.7A0FA, 13×28 | white BT516.03207 16×32, BT516.04005 16×40 (T3R.PLF, 52T); red BT526.00810 26×8 (15T) | red EM ČO T15, 24×6 |

The list's EM TEST front and rear look swapped (ROPID codes DPT1 front, DPT3 rear), and its 20 rows are 19 in the
database [D]. ROPID keeps a bitmap database per size: DPT0 interior, DPT1 front, DPT2 side, DPT3 rear, KURZ run number.
Dated retrofits: BUSE on 8072, 8088 (2012); Bustec on 9140 (2026); left-side Bustec on 9114, 9140, 9170 (2026).

**PID's text rules** (OIS annex §§ 4.1–4.2) [S]: line and destination static, centred, evenly bright on all panels;
long codes (X92) smaller; the destination in capitals at the largest size, in two lines when long, with transfer
pictograms, capitals with diacritics at least 80 mm high in two lines. Front ≥ 19×144 (19×112 on existing cars), ≥ 40
characters, with a lower line such as "přes Pražský hrad" or "a dále jako linka 92". Right side ≥ 19×112, ≥ 28
characters: the destination, then "Přes zastávky:" and the next stops in a thin font, dropping off once announced,
flipping every 2 s, metro letters as [A]–[D]. Rear and left 19×32, the line only. Terminus "26 NENASTUPUJTE / DO NOT
GET ON"; depot runs inverse line and "VOZOVNA STRAŠNICE"; run numbers 001–999, at least 75 mm, or a black card with
white 100 mm digits. A retired BUSE BS 210.C takes IBIS telegrams such as `l176` (line) on 24 V (bobek.cz); Takt Praha
drove 140×19, 112×19 and 28×19 BUSE panels of 28-dot modules [S].

### 10.4 Interior displays and announcements

[S PID list] Red single-line LED panels on older rebuilt cars (BUSE 8×135; Bustec or EM TEST 8×136); Bustec LCDs of
19", 22" (T3R.PLF, KT8D5.RN2P) and 29" (KT8D5.RN2P); a double-sided 37" LCD on the 52T; a Bustec system on 15T
9266–9325 and the 15Tf. The clock: two red seven-segment fields, Mikroelektronika GTC 24B on the Tatras, e.g. "09:37
PB1", colon blinking. PID's LCD samples: dark grey ground, the line in a light-grey box, a vertical route line with
minutes to each stop, metro squares (C red, B yellow), zone and clock bottom left. **Announcements are MP3 clips in a
fixed order** (OIS annex § 4.6) [S]: arriving **gong 1** + stop + transfers; leaving **gong 2** + "příští zastávka" +
stop + "na znamení" for request stops; terminus "Konečná zastávka, prosíme, vystupte" and "Final stop, please leave the
tram"; through-running "spoj dále pokračuje jako linka …"; inside, outside and on the driver's monitor; outside for the
blind gong + "linka" + line + "směr" + destination. **The voice: Dagmar Hazdrová 1996–2022, Jan Vondráček on trams
since autumn 2022**, about 1,600 recordings, each stop with rising and falling intonation (PID, 28 Jul 2022). Apex's
ICU 10 plays them; the driver's duty is rules-d1-2.md D12-S5.

**Missing [?]:** the DT-06's screens beyond one 2013 photo and a fan's simulator, the DT-09 and DT-10; the gong recordings; PID's fonts; BUSE disc pitch and colour in
Prague; panel-fitting years; the DORIS protocol.

## 11. What the game can use first

- **Models.** Bodies [S type tables, Ivanov, DPP]: T3 14,000 mm, over couplers 15,104 (Ivanov) / 15.1 m / 15.20 m
  (DPP), 2,500 wide, 3,100 high (T3M 3,380), roof 3,060, floor 900, pivots 6,400 (3,800 from each end [D]). T3R.PLF /
  T6A5 / KT8D5.RN2P: 15.1 / 14.7 / 30.3 m, over couplers 16.2 / 15.64 (DPP 15.9) / 31.34 (DPP 31.24), 2,480 / 2,500 /
  2,480 wide, 3,185 / 3,420 / 3,550 high, floor 860 / 920 / 900 (low 350). 14T / 15T / 52T: 30.25 / 31.4 / 31.99 m,
  over couplers 31.06 / 33.416 / –, 2,460 / 2,460 / 2,500 wide, 3,370 / 3,450 (Škoda 3,600) high, floor 600 / 450 / 450
  (low 350). Pantographs §3, doors §2, coupler §5, wheels §6, roof units §7, seats §4, colours §9.
- **Variety.** T3R.P: cab A/C on 58 of 247 (about 1 in 4), VM tyres on 67 (27 %), SKD leaves on 7, DT-01 on 14 [D];
  other shares in §1.1.
- **Animation.** Door strokes 2–3 s (T3), 3–4 s (DPJ-3), automat after 5 s (14T), T6A5 out by 25 cm (§2). KE 13 down by
  rope through the 1:2 winch (the head travels twice the pull), up by springs; electric pantographs < 5–10 s (§3).
  Coupler ±23° on R 18 m [D]. 14T bogies ±1–2°; the 15T's Jacobs bogies "25°" (en.wikipedia, unexplained;
  articulated-trams.md §7). Magnets drop 12 mm.
- **Driving.** Controller steps of every type in §1.2: the T3SU's drive steps equal `src/tr37.js`, its brake steps
  differ (§12); the T3R.P's HG24 limits are twice tram-types.md §5's per-bogie ones [D]. Gears §8.2, masses §8.3. FC33
  at 0.632 Ω draws about 38 A at 24 V [D]. Curves R 15 m (single T3), R 18 m (train), reverse R 30 m. T6A5 coupling ≤
  3.5 km/h; KT8D5.RN2P on the front pantograph; emergency door levers brake (§2).

**Sound.** Pitches [D] from tooth counts and new wheels, v in km/h:

| Source | Pitch or level |
|---|---|
| T3 motor and cardan (7.4286, 700 mm) | 0.938·v Hz: 61 Hz, 3,660 rpm at 65 km/h |
| T3 hypoid mesh, 52 teeth | 6.57·v Hz: 427 Hz at 65 km/h |
| KT8D5 / KT8D5.RN2P two-stage | spur 16.7·v Hz, bevel 4.93·v Hz |
| TE 022 commutator 145 bars / 29 slots | 136·v Hz / 27.2·v Hz |
| 14T motor (6.8406, 610 mm) | 0.992·v Hz: 3,570 rpm at 60 km/h; stator about 119 Hz |
| 15T | wheel 0.133·v Hz; 2.92·v Hz if 44 poles; pass-by about 70 dB(A) at 5 km/h, ~75 at 10, ~83 at 20, a 10 kHz band from the bogie [S Čepák] |
| Worn 600 mm wheels | every pitch +16.7 %; a T3 motor at 4,270 rpm at 65 km/h, past its 4,200 |
| Hums [S] | T3 motor-generator up to 2,500 rpm; T3R.P fans 1,380 and 2,650 rpm; saloon HVAC ≤ 62 dB(A) |
| Events | shoe-brake solenoid at the first drive press; drum bite at 5–3 km/h, disc at about 4 km/h (T6A5), none before standstill on Škoda cars; magnet thump; sanders; rope and pulley (T3) or 5–10 s of 24 V motor (electric pantographs); arcs with ice; door warning ≥ 3 s, buzzers, gongs; gong 1 / gong 2 announcements |

The held equipment recordings are the door-fault file and a T6A5 chopper-tone imitation
`audio/oskar-60hz-350hz-t6a5.ogg`.

**What makes which sound** (asked by the maintainer, #1007):
- **A T3 under power.** No source names the part for the T3 itself [?]. Efremov 1970 (pp. 142–143) says it for trams
  in general [S]:
  - starting and at low speed the motors and the gears dominate, at speed the wheels and the rail joints;
  - measured spectra put the wheels at 170–210 Hz and the gearing at 350–700 Hz;
  - a motor's noise comes from its ventilation, its armature in the bearings and its brushes;
  - joints add 5–6 dB, worn track 4–5 dB inside and 10 dB outside; rubber-sprung wheels take 6–10 dB off.

  The T3's hypoid mesh at 6.57·v Hz (394 Hz at 60 km/h) falls in that gear band [D]. Gear and motor noise grow with
  torque. Drive runs at 220–480 A, braking at 140–250 A until step 5, so braking at the same speed is quieter [D].
  In the 7 November 2026 recording of T3SUCS 7290, two bands track speed at about 25.3 and 105 Hz per m/s.
  Their ratio fits the pinion and armature slots (29/7). Both run about 7% above the table for new wheels.
  For five 2 m/s bands from 4 to 14 m/s, the mean of the median peaks near the higher tone in 200 ms windows
  was 6 dB higher accelerating than at steady speed. Braking gave a similar rise. GPS and acceleration
  distinguish changes in speed, not pedal positions. The attribution is tentative. The quieter brake in
  the game is a listening adjustment (maintainer, 2026-12-14).
- **The rebuilt cars** (Caletka's talk slides, `other/caletka-2007-tramvajove-vozy-ng.pdf`) [S]:
  - the T3M buzzes: its TV1 chopper at 25–400 Hz;
  - the T3R.P whistles: TV Progress analogue (8211–8321) more and all the time, digital (8322–8599) loudly only when
    braking without regeneration;
  - some cars have a software change that hisses instead.
- **A T6A5 standing.** Its control and auxiliary circuits run from a static converter, and a 24 V fan cools the
  choppers and blows their warm air into the saloon (textbook p. 2) [S].
  - The KT8D5's converter, the 2-UKSBR-DB, is a thyristor unit: 600 V DC in, 26 V DC out, 3.9 kW, **400 Hz ± 20 %**
    (set to 398–400 Hz at 600 V), noise class N75, no fan, under the car (parts 21, 22; Krupička p. 27) [S].
  - Its PB13 transistor inverter (part 20) works at 50 ± 5 Hz [S]. With the wire off, it charges the choppers'
    quenching capacitors from the 24 V battery and gives 220 V AC.
  - The T6B5's manual of 1986 (UB26P, p115) names the same 2-UKSBR-DB at 400 Hz ± 20 % [S], so the T6 family carries
    it. The T6A5 of 1995 most likely does too, which no source states [D].
  - The TV3 chopper runs up to 400 Hz, at most 200 Hz continuously in drive and 100 Hz in braking (UB26P p19) [S]; the
    held 60 → 350 Hz imitation fits that.
  - So a standing T6A5 most likely hums at 400 Hz with its harmonics, the converter's [D]. A recording settles it.
- **Door tones**: §2.

## 12. Sources disagree

- **T3 over couplers**: 15,104 mm (Ivanov) / 15.1 m (fan site) / 15,200 mm (DPP, en.wiki) / 14,944 mm (ČKD's T3R.F
  drawing). Per car generation.
- **T6A5 over couplers**: 16,100 mm (ČKD's drawing) / 15,900 mm. ČKD.
- **T3SU brake steps**: the type tables' 140/170/210/250/340 A lie in Ivanov's relay table's ranges (Table 9, held), as in
  Jansa 1987; `src/tr37.js` has 140/170/210/250/350 A since #1015 (160/211/262/306 inferred before). ČKD's parts state only step 5; the
  table and the ride of 7290 favour 140/170/210/250 A with ČKD's 350 (tram-types.md §2) [D]. Krupička's Tab. 1 (p.
  12) gives 140/170/210/**350**/360 max.: its step 4 beside step 5's 360 is probably 250 mistyped [D].
- **TE 022**: 40 kW (ČKD) / 45 kW hourly (eltroll2, ru.wiki). 40 kW.
- **T6A5 motor**: TE 023 A01 45 kW (imhd.sk) / TE 026A02 46.8 kW (cs.wiki) / TE 026/TDM5005 51.4 kW at 1,610 rpm (fan
  site). No primary source.
- **Other motors**: T1 40 (cs.wiki) / 44 kW (Linert); T2 44 at 300 V (ČKD leaflet) / 40 kW (cs.wiki); T3R.P 40 (fan
  site) / 44 kW (Plzeň's cars).
- **T3R.P mass**: the type tables' 16,800 kg joins tram-types.md §8's four values.
- **T3R.PLF**: FC34N 80 kN, 19,675 kg (fan site) / "7 t", 20.5 t (DPP 2009). DPP for the brake; mass by date.
- **KT8D5.RN2P**: 31.34 / 31.24 m; 43.1 / 44 / 38.5 t; 50 / 56 seats. DPP.
- **15T**: 16 × 46.6 / 16 × 45 kW / 720 or 740 kW in all; 3,450 / 3,600 mm high. 46.6 kW.
- **14T pantograph**: EPDE 02-3100, 01-2600 (car fields) / "EPDE 11-2600" (type table, matching nothing). Car fields.
- **KE 23/29 height**: 430/2,630 mm (data) / "430–2,830" (drawing, part 27).
- **9048's pantograph**: KE 13M (fan site) / KE 23 or 29 as built. Photo.
- **Pantograph colour**: RAL 1003 (type tables) / not stated (pantograph strand). Mostly yellow, often orange on museum
  and retro cars (maintainer, #1007): per car, from photos.
- **8286's doors (2023)**: Dopp (fan site) / plastic SKD (seznam-autobusu.cz, https://seznam-autobusu.cz/vuz/95440).
  Photo.
- **T3R.PLF livery**: cream-red (two groups) / wine-silver (plain group). Photo.
- **T6A5 coupler**: +GF+ with a Sécheron head (DPP, de.wiki) / "semi-automatic ESW" (en.wiki). +GF+.
- **T6A5 gong**: later series (Caletka) / series 2 and 3 (DPP).
- **K2 middle bogie**: disc (DPP) / shoes (cs.wiki). Disc.
- **Coupler bar**: 45 × 45 mm square (Ivanov) / round on a dark photo (docs/knowledge.md). Photo.
- **Seats and standing places**: §4.

## 13. Missing, and where it could come from

What to photograph, measure and record in the field for these gaps: [tram-photos.md](tram-photos.md).

| Gap | Where |
|---|---|
| Wheel profiles (VM, PR-1, PR-K, K100), worn limits | DPP's contract annex 2 drawings (DPP or Pražská strojírna); Holič 2010 (https://theses.cz/id/dycjpr?lang=en); Zelenka's "Kolo–kolejnice" study; Pražská strojírna's 2023 report (https://dfjp.upce.cz/en/publikace-detail/39887980); spkv.upce.cz in a browser |
| Coupling height, swing, head | measuring or calibrated photos (ČKD's drawings give 520 mm on the T3R.F, about 545 on the T6A5: § 5); ČKD's 1982 T3 mechanical manual (print); Efremov 1970 (held; read 2026-12-03 with DjVu.js: an undimensioned drawing only) |
| DT-06, DT-09, DT-10 screens | cab photos (tram-photos.md tier 4); the DT06 contract's unpublished annex 1 (DPP); cab-ride videos (a Prague driver's YouTube channel, per Echo24); Apex. The 2011 15T handbook (read 2026-12-03) shows 9201's Apex screen of June 2010 with the DT-06's fields (Příští zastávka, Cílová zastávka, Linka hlásič, Orientace, DORIS, Ev. číslo; Dispečer, Menu, Vyhlaš) and names no unit |
| 52T collector, motor, gearbox, coupler, bogies, magnets | a future DPP 52T textbook; the fan site's "?" fields; Škoda; DP kontakt |
| Fb 500, Lekov dimensions, KE 13M as built, roof positions | DPP tender Z2022-005444 (pantographs for 15T and KT8, a search summary) on Tenderarena; Wabtec; Alfa Union; photos |
| Door heights, widths, tones | measuring; rides; decoding the held GSM file |
| A/C unit data and positions | Bahoza (ask; datasheet links 404); Thermo King on DirectIndustry (browser); Railway Gazette; invenio.nusl.cz thesis 257756 |
| Seat dimensions | STER's catalogue; the UPM collection; Plastimat; measuring |
| Motor curves, masses, tooth counts | Linert 1975 (held, `books/linert-1975-dopravni-prostredky.pdf`, not re-read); Linert 1996; Fojtík & Mara; DP Kontakt 10/2023; Riga's 7HLU 3436 manual (403) |
| Decelerations, magnet friction, disc diameters | rides with an accelerometer; Kocourek 2015 (theses.cz) |
| Equipment sounds | the project's rides, a microphone beside the accelerometer; the T6A5's converter type (Bratislava and Košice still run T6A5s) |
| Fonts, disc pitch, fitting years, gongs, DORIS, handrail colours, floor plans of the rebuilt Tatras, 14T and 52T | Škoda's 14T sheet, if one was published; | ROPID and PID; bobek.cz and Takt Praha hardware; DPP's tender annexes (TED 240933-2026, 241701-2026, Tenderarena); PID's held appearance manual (§9); photos |

## 14. Sites that refused scripts or failed (2026-12-03; none was bypassed)

| Site | What happened | Used instead |
|---|---|---|
| seznam-autobusu.cz | browser check answers scripts with HTTP 429 | the app's browser pane, opened by the maintainer; the check passed by itself |
| lekov.cz | connection reset (curl, Python) | Wayback 2009, 2010 |
| web.archive.org | HTTP 429 from about 11:06; answered again by 16:00 | Stemmann's 2003–2006 pages then read (no Fb 500); Apex's archive holds DT 01–04 sheets, no DT 05 or 06 |
| prazsketramvaje.cz PDFs | "Access Forbidden" to curl | HTML via WebFetch; textbooks held |
| spkv.upce.cz, dk.upce.cz; theses.cz | Anubis proof-of-work; bot check | not read (wheel–rail papers, Švarcr 2013, Kocourek 2015) |
| vogelsitze.de; konvekta.com / .de, directindustry.com | TLS failure or refusal | Wayback; downloads.konvekta.de; a dealer's copy |
| bahoza.cz | HTTPS fails; /stahnout-soubor/97, /98 404 | plain-HTTP pages |
| manuals.online, invenio.nusl.cz, rigassatiksme.lv, yadda.icm.edu.pl, doaj.org; ioa.org.uk | 403; 404 | – |
| zakazky.dpp.cz, silcrow.secheron.com, stg.secheron.com; prahamhd.vhd.cz; ige.cz | no DNS; offline; parked | TED, Registr smluv, secheron.com |
| apex-jesenice.cz | terms forbid copying | read and linked, not saved |

The earlier run's refusals are in [tram-types.md](tram-types.md) §10.
