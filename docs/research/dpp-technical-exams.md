# What the driver does with points, overhead line and faults: DPP's textbooks and technical exams (#1531)

Read in full on 2026-12-24: DPP's driver textbooks for the T6A5, KT8D5R.N2P, 14T and 15T (2009–2012), its 15T handbook
(2011) and eight sets of exam questions on the vehicle (2010–2026), with five vehicle papers from Brno, Magdeburg and
Košice. They are the operator's own teaching: good for what the driver does and what the car then does, weaker for
figures ("about"). They are private in the store and paraphrased here. The T3 is in [t3.md](prazsketramvaje/t3.md) and
[t3-manuals.md](t3-manuals.md), the rule book in [rules-d1-2.md](prazsketramvaje/rules-d1-2.md), contacts and radio in
[switches.md](prazsketramvaje/switches.md), door makers and the on-board computer in
[tram-equipment.md](tram-equipment.md) §1 and §10. This file adds what those do not have.

## Documents and how they are cited

All paths are under `raw/reference/`. Pages are PDF pages, which equal the printed ones.

| short | file | state |
|---|---|---|
| E10 | `dpp/testy_d1_technika.pdf` | 22 p., 175 questions, no date in the text, 2010 by `SOURCES.md` |
| E11 | `dpp/testy_d1_technika_15t.pdf` | 6 p., 42 questions, the 15T alone, 2011 by `SOURCES.md` |
| E12 | `dpp/testy_d1_technika_20120101.pdf` | 27 p., 217 questions, January 2012 |
| E17 | `dpp/testy_d1_4_technicka_priprava_20170430.pdf` | 27 p., 205 questions, from 30 April 2017 |
| E26 | `dpp/testy_d1_4_technicka_priprava_20260201.pdf` | 24 p., 150 questions, footer: from 1 September 2025 |
| E26-52T | `dpp/testy_d1_4_technicka_priprava_52t_20260201.pdf` | 6 p., 25 questions, from 6 November 2025 |
| E26-KT8 | `dpp/testy_d1_4_technicka_priprava_kt8d5_20260201.pdf` | 5 p., 35 questions, the unrebuilt KT8D5, from 23 August 2023 |
| E26-ZR | `dpp/testy_d1_4_technicka_priprava_t3zr_20260201.pdf` | 4 p., 22 questions, T3 with accelerator, from 23 August 2023 |
| B-T6 | `dpp/ucebnice_t6a5.pdf` | 15 p., May 2009 |
| B-KT8 | `dpp/ucebnice_kt8d5rn2p.pdf` | 12 p., May 2009; p. 12 is for notes |
| B-14T | `dpp/ucebnice_14t.pdf` | 16 p., April 2010 |
| B-15T | `dpp/ucebnice_15t.pdf` | 16 p., July 2012 |
| H-15T | `dpp/oskar-15t-2011.pdf` | 16 p., March 2011, scan without a text layer; an earlier state of B-15T |

The 14T's, 15T's and 52T's control switch has the positions off, on (*zapnuto*) and traction (*trakce*).
Everything below is **Prague's own practice** unless marked *analogue*. No national rule is stated in these documents.
Two of them point at DPP's rule book D 1/2.

## Points

### Buttons and contacts

- Two buttons on the panel, *Výhybka 0* and *Výhybka 1*, serve the contact-worked points. *1* asks for the throw. *0*
  makes sure the car takes no current under the contact.
- **What each does depends on the type:**

| type | *Výhybka 1* | *Výhybka 0* | source |
|---|---|---|---|
| T6A5 | cuts traction, feeds the points' resistor | cuts the 600 V auxiliaries and the chopper fan, **traction stays on** | B-T6 p. 7; E17 p. 6 Q45, p. 8 Q59 |
| KT8D5R.N2P | cuts traction | cuts traction and regeneration | B-KT8 p. 6; E17 p. 9 Q71–72; E26 p. 10 Q58 |
| 14T | cuts traction | stops drawing current, cuts regeneration and traction | B-14T p. 6 |
| 15T | as the 14T, red lamp | as the 14T, yellow lamp | B-15T p. 6, H-15T p. 6 |

- On the 14T and 15T both buttons are for coasting or braking only (B-14T p. 6, B-15T p. 6). So a driver does not power
  through the contact and then press.
- Pressing *1* for long on the 15T may leave it dead for a while (B-15T p. 6; E26 p. 19 Q119). It is a short press.
- In the 15T's limp-home mode the contact buttons do not work (B-15T p. 15).
- On the T6A5 *0* is also the wash button, the reset after an overcurrent trip and the way off an insulator (B-T6 p. 7).
- **Both pantographs up:** the KT8D5R.N2P may run so, but the textbook warns of points numbered in the 200s and 300s.
  They have no track circuits and may throw under the car. The rule is the first pantograph alone, with D 1/2 named as
  the source (B-KT8 p. 6). This is DPP's own word for what switches.md SW-C7 has from a student club.
- The 2×T6A5 may run on both pantographs, or on the front or rear one alone. Their spacing is 0.7 m more than on a 2×T3
  (B-T6 p. 7).

### Radio points

- All types work them from the on-board computer in one of three modes: automatic, manual or network (B-14T p. 6,
  B-15T p. 6, B-T6 p. 8). None of the books describes a separate direction lever.
- **Automatic mode stands on the announced stop.** The computer picks the way from the stop announced before the fork.
  A wrong or missed announcement therefore asks for the wrong way (E10 p. 19 Q147; E12 p. 24 Q189; E17 p. 23 Q177).
- The display shows the letter A and an arrow for the way asked for. With no radio points after the stop it shows a
  cross instead (E10 p. 19 Q150; E12 p. 24 Q192; E17 p. 24 Q180).
- Network mode serves a car off its own route. It is chosen from the second menu. The way appears only after the stop is
  announced, and only with the points control left in automatic. Entering a line code ends it (E17 p. 25 Q183–185).
- A mode that blocks the radio points also exists: E17 p. 25 Q184 names it among the choices, and the computer pictured
  in B-14T p. 11 has a key for it.
- A computer switched off for under a minute returns in the state it had (E17 p. 25 Q186).
- On the 15T's touch screen the driver changes the way by touching the arrow field (B-15T p. 12, H-15T p. 12). The way
  asked for is repeated on the car's main display (B-14T p. 10, B-15T p. 9, H-15T p. 9).
- **No document gives where the receiver lies or how far ahead to choose.** D 1/2 does (truth `radio-switch-distances`).
- A points broom is part of the 15T's cab gear (B-15T p. 2, H-15T p. 2).

## Overhead line

### Pantograph and disconnector

- Before leaving, the driver looks that the pantograph is on the wire (B-14T p. 3, B-15T p. 2, H-15T p. 2).
- The disconnector and earthing switch is turned only with the pantograph down and secured (E26 p. 23 Q139). On the 52T
  it is earthed only standing and with the pantograph down (E26-52T p. 6 Q25).
- For work on the 600 V fuses the pantograph is 1 m below the wire. At need 0.3 m is enough on cars with the
  disconnector (E26 p. 23 Q138, 144). Cars without it always need 1 m (E26-ZR p. 3 Q16).
- KT8D5R.N2P: the disconnector is on in the driving cab and off in the other. The pantograph rises only where it is on
  (B-KT8 p. 6; E26 p. 8 Q42). On the T6A5, too, only pantographs of cars with the switch on rise, and one button serves
  the whole set (B-T6 p. 6).
- T6A5: the pantograph can be latched down to pass under a lowered wire (B-T6 p. 7).
- All these types raise it by a button and have a hand crank as reserve (B-T6 p. 7, B-KT8 p. 6, B-14T p. 6, B-15T p. 6).

### Section insulators

- KT8D5R.N2P: *0* is also pressed when crossing an insulator, to stop regeneration (B-KT8 p. 6). Drivers' posts of 2023
  say this is no longer required ([forum notes](forums/tram-forum-3-types.md), question 6).
- T6A5: traction may stay locked after a crossing of wires or an insulator. The lever goes to zero and is moved to drive
  again (E10 p. 8 Q57; E17 p. 7 Q55). B-T6 p. 5 gives the cause: any lock is reset only at zero.
- **Stopped with the pantograph in the dead piece**, the car first has to release its brake without line voltage:

| type | how | source |
|---|---|---|
| T3M | the drive pedal alone | E26 p. 1 Q2 |
| T3R.P | a dedicated button for the brake | E26 p. 2 Q8 |
| KT8D5 | wash button and a short press of the drive pedal | E26-KT8 p. 4 Q25 |
| T6A5 | *0*/wash button and drive; a pair can use the second car's pantograph | B-T6 p. 7 |
| KT8D5R.N2P | change to the pantograph of the other cab | E26 p. 7 Q34 |
| 14T, 15T | control *zapnuto*, emergency-run switch on, lever to drive | B-14T p. 15, B-15T p. 14; E26 p. 15 Q90, p. 21 Q125 |
| 52T | runs off on its battery, on the level or a gentle grade only | E26-52T p. 3 Q9 |

- On the 14T and 15T this only releases the brake, so the car has to roll off by itself. The edition of 2026 speaks of a
  car stopped there *ze svahu* (coming down a slope), where 2010–2017 did not (E26 p. 15 Q90 against E17 p. 14 Q104).
- After running on battery the 52T has to be un-earthed and its pantograph raised (E26-52T p. 6 Q23).
- The 14T's and 15T's wash button is for a stretch of lowered voltage. The driver does not use it (B-14T p. 15,
  B-15T p. 14).

### Loss of line voltage

- The driver learns of it by sound and lamp: T3R.P an LED goes out and a buzzer sounds (E26 p. 2 Q12). On the
  KT8D5R.N2P a horn sounds, the main panel's mains lamp lights and the diagnostic panel's goes out (E26 p. 10 Q56,
  B-KT8 p. 8).
- Starting is blocked on the T6A5, 14T and 15T (B-T6 p. 5, B-14T p. 4, B-15T p. 3).
- **The electric brake still works.** The 14T brakes electrically down to its first stop (E26 p. 12 Q66). In general the
  electric brake ends when the wheels stop, not with the line voltage (E26 p. 3 Q16).
- Saloon lights: the KT8D5R.N2P keeps half its tubes (B-KT8 p. 9), the 14T all at half power (B-14T p. 12). The T6A5
  keeps 4 of 10 tubes after 30 s (B-T6 p. 11).

## Driving

- **Lever types** (T6A5, KT8, 14T, 15T, 52T) have three marked positions: coast, first drive step, and full service
  brake, which is also the parking position (B-T6 p. 4, B-14T p. 4, B-15T p. 3; E26-52T p. 4 Q15).
- 14T, 15T: the first position drives at 5 km/h from rest. Above 5 km/h it holds the speed it was set at, on the level
  and uphill, but not downhill (B-14T p. 4, B-15T p. 3).
- **Speed limiter:** steps of 5 km/h, 5–50 on the 14T and 5–55 on the 15T. It also holds downhill. A yellow mark on the
  speedometer shows it, and tipping the lever cancels it (same pages). On the 52T one touches the speedometer's rim
  (E26-52T p. 2 Q6).
- **The software never lets a 14T or 15T pass 60 km/h**, downhill included (same pages). A red mark shows such a limit
  (E26 p. 21 Q128).
- The 14T also limits by the curve it is in, but only once in it (B-14T p. 4). On the 15T this did not work in 2011 nor
  in July 2012 (H-15T p. 3, B-15T p. 3). None of these limits relieves the driver (E26 p. 18 Q109).
- DPP recommends holding speed or limiter through crossings, points and curves for a smooth ride (B-14T p. 4,
  B-15T p. 3).
- Uphill the first step of the T6A5 lets the car roll back (B-T6 p. 4). The 14T's does not (B-14T p. 4). Both Škoda
  types stop and hold by themselves if they come to rest coasting uphill (B-14T p. 5, B-15T p. 4). The 15T does not in
  its emergency modes.
- Ammeter when coasting: 40–90 A with an accelerator (E26-ZR p. 1 Q2), 0 A on the T3M (E26 p. 1 Q1) and T6A5 (B-T6 p. 5).
- **Vigilance:** 14T and 15T only. After 2 minutes without a move of the lever a sound warns, then the car brakes at
  full service, not with the rescue brake (B-14T p. 5, B-15T p. 4; E26 p. 12 Q68). On the 15T the warning lasts about
  10 s, the limiter's button counts as a sign of life, and one must park the lever before going on (B-15T p. 4). The
  bell and indicators do not count.
- Reversing from the front cab: 2 m, then the direction has to be chosen anew (B-14T p. 6, B-15T p. 6; E26 p. 12 Q73).
  From the rear stand at most 10 km/h with a button held down (B-14T p. 6, B-15T p. 5).
- Change of cab on the KT8D5R.N2P at a crossover: loads off, control off, pantograph down, disconnector off and lever
  safe; in the other cab the reverse (B-KT8 p. 11). In 2026 the lever is first put in the brake, and the driver checks
  that one pantograph is fully down and the other on the wire (E26 p. 11 Q59).
- The bell is on the lever's right side and the right pedal on the 15T, the headlight flash on the left
  (B-15T p. 3). On the KT8D5R.N2P both are on the lever (B-KT8 p. 4).

## Brakes

- Blending on the T6A5: the electric brake holds down to about 4 km/h, then the disc brake takes over. Steps 1–2 bring
  no disc brake, 3–5 its first stage, 6–7 its second. The soft stop taught is on the first stage, going to the second
  only once standing (B-T6 p. 5).
- 14T, 15T: electric to a standstill, then the mechanical brake. The driver parks the lever only after the stop
  (B-14T p. 5, B-15T p. 4). A light touch of brake on the 15T (*malá brzda*) holds a constant speed downhill (B-15T p. 4;
  E26 p. 16 Q98).
- Rail brakes come in two stages. First stage: the rear bogie on the T6A5 (B-T6 p. 5), the last bogie on the 14T (E26
  p. 15 Q88), the last two on the 15T (B-15T p. 4). Second stage: all bogies.
- **Two red buttons, two brakes** (14T, 15T, 52T). The emergency brake is full electric brake with all rail brakes and
  slide protection, undone by a turn even while moving. The rescue brake is the uncontrolled mechanical brake with all
  rail brakes and the bell, without slide protection, undone only at rest on the 15T. It works with the control off.
  The maker keeps it for when nothing else answers: it is **not** the strongest brake and flattens wheels (B-14T p. 5,
  B-15T p. 4–5; E26 p. 17 Q103–104). On the 52T it also sands (E26-52T p. 1 Q4).
- T3: the rescue brake needs the control on (E26 p. 4 Q23). It is lost if both cars of a pair have their control switch
  in position 1 (E26 p. 3 Q15).
- **Passengers' brake button:** 15T full service brake, all rail brakes and bell, until the car stands and is parked
  (B-15T p. 5; E12 p. 20 Q155). T6A5: a rescue-brake button above every door (B-T6 p. 5–6).

## Sand

- Left pedal, or the button for wheel slip. The same button switches off the protection against spinning, never that
  against sliding (B-14T p. 6, B-15T p. 5). On the KT8D5R.N2P it switches off both (B-KT8 p. 5).
- Where it falls: 14T both wheels of axle 1, the left of axle 3, the right of axle 5 (B-14T p. 6). 15T both wheels of
  axles 1, 3 and 5, none at the last bogie (B-15T p. 5). T6A5 both of axle 1 and the left of axle 3, in both cars
  (B-T6 p. 7).
- It also falls by itself when slide protection acts, on the 15T only in braking (B-15T p. 5).
- Works with control off: T6A5 yes (B-T6 p. 7); KT8D5R.N2P only axle 1 and only by the pedal (B-KT8 p. 5); KT8D5 no
  (E26-KT8 p. 2 Q12).
- Refilling: the 15T's driver is not expected to do it at the terminus (B-15T p. 5), the KT8D5R.N2P is filled in the
  depot (B-KT8 p. 5).

## Doors and passengers

- 14T, 15T: doors open or are released only at rest, with the lever parked, by a press **after** the stop (B-14T p. 7,
  B-15T p. 7). T6A5: lever at brake step 6 or 7 (B-T6 p. 9).
- Not every door obeys: the first door of the T6A5 (B-T6 p. 8) and KT8D5 (E26-KT8 p. 4 Q23) opens while moving.
- **Open or release.** Release lets each door open on a passenger's button. A passenger's request lights the driver's
  yellow lamp. A release nobody used blinks red, and the closing button or just driving off cancels it (B-T6 p. 9,
  B-14T p. 7, B-15T p. 6–7).
- **Closing:** light and sound last as long as the driver holds the button (or the tipped lever). The doors move when it
  is let go (B-T6 p. 9, B-14T p. 7, B-15T p. 7). The length of the warning is in the driver's hand.
- Automatic closing, 14T and 15T, works only with released doors (E10 p. 17 Q138, B-15T p. 7). A door shuts after a set
  time with nobody in it, about 5 s on the 14T (E26 p. 16 Q94).
- An obstacle: the door reopens a little and tries again by itself; after three tries it stays open (B-T6 p. 9,
  B-14T p. 7, B-15T p. 7).
- An open door or an unlocked ramp blocks starting (B-14T p. 4, B-15T p. 3). A faulty door is shut by hand, locked and
  switched off, and the car goes on (E26 p. 11 Q60; E26-52T p. 3 Q11).
- Emergency opening on the move: full service brake on the 14T (B-14T p. 7), the same with the first rail-brake stage
  and bell on the 15T and 52T (B-15T p. 7; E26-52T p. 4 Q17), rescue brake on the T6A5 and KT8D5R.N2P (B-T6 p. 9,
  B-KT8 p. 8).
- Open doors widen the T6A5 by up to 25 cm (B-T6 p. 8). On the 15T only the cab door widens the car (E26 p. 20 Q123).
- The driver of a 15T or 52T whose front stands in a curve may leave by the first passenger door, after holding its
  button for 3–5 s (B-15T p. 7; E26-52T p. 3 Q10).
- The stop is announced by the driver's button on the 14T and 15T, repeated on the grip at the right (B-14T p. 10,
  B-15T p. 10). Later practice announces by position ([forum notes](forums/tram-forum-3-types.md)).

## Lights at the terminus

- 14T, 15T: on a short stay the lever is parked and the control turned from *trakce* to *zapnuto*. On the 14T this puts
  the day lights out (B-14T p. 3, 9, 15; E26 p. 11 Q62, p. 20 Q124). KT8D5R.N2P and T6A5: day lights go with the control
  (B-KT8 p. 9, B-T6 p. 11).
- T3 pairs: with T3M and T3SU each car's lights are switched in that car (E26-ZR p. 2 Q12).

## Faults and the speeds they allow

| state | 14T (B-14T p. 13–14) | 15T (B-15T p. 13, H-15T p. 13, display pictured) |
|---|---|---|
| part of the motors off | one bogie of three 40 km/h, two 20 km/h | up to 2 axles of 8 no limit, 3–5 axles 40 km/h, 6–7 axles 20 km/h, all 8 unfit to run |
| fault not dealt with | – | 10 km/h |
| limp-home mode | about 20 km/h | 20 km/h (B-15T p. 15) |

- One released bogie does not call for the emergency-run switch on the 15T, two or three do. With all released the car is
  pushed or towed (B-15T p. 14; E26 p. 18 Q111).
- Limp-home mode takes away most of what the driver leans on: door supervision, high beams, vigilance, contact buttons,
  passengers' brake, slip button, first rail-brake stage (B-15T p. 15).
- **First a restart,** then the emergency switches: about one minute with the battery off (B-14T p. 14–15,
  B-15T p. 12). The text's colour tells how bad it is: green for information, yellow, orange, red for push or tow.
- A towed 15T brakes itself above 10 km/h unless a sealed switch is turned (B-15T p. 16). H-15T does not yet say so.
  With the mechanical brake working, the towed car's lever stays in drive to keep it released.
- 52T: towed with all motors off, control in *trakce* and the emergency run on (E26-52T p. 5 Q20). The 14T and 15T are
  towed in *zapnuto* (B-14T p. 14, B-15T p. 16). The types differ, so do not carry one over to another.
- T6A5 pairs are coupled at no more than 3.5 km/h (B-T6 p. 10).

## What changed between the editions

- **2010 → 2012:** the 15T comes in, first with its own set in 2011. Its three-position emergency switch (H-15T, E11)
  became two switches (B-15T, E12). The red mark no longer stands for curves: E11 p. 5 Q35 names them, E12 p. 22 Q180
  does not.
- **2012 → 2017:** the T6A5 is still in. The computer is called DT-01 instead of APEX. The content is nearly the same.
- **2017 → 2026:** all questions on the on-board computer and the radio points are gone (E17 Q175–186). The T6A5 is gone.
  The accelerator T3, the KT8D5 and the 52T have sets of their own. The KT8's *Výhybka 1* and the 15T's vigilance are no
  longer asked. "Parked" became "full service brake" as the lever position's name.
- 24 V fuses: how often they may be changed was "not set" (E17 p. 25 Q187); now a repeat needs the dispatcher (E26 p. 22
  Q136).
- 14T, one bogie's motors off: control in *trakce* in E10 and E12 p. 16 Q126, in *zapnuto* in E26 p. 15 Q89.

## Analogues

- *Košice*, project proposal of 2020 (`operators/dpmk-2020-obnova-elektricek.pdf`, 15 p.): 36,000 km per tram and year,
  new cars for 600 V prepared for 750 V, with remote control of points. Transport speed fell by a tenth in 15 years.
- *Brno*, two press releases of 2022 on the K2 no. 7000 (`operators/dpmb-2022-*.pdf`): its restoration, no operation.

## What it does not say

- No distance: not where a receiver, contact or release contact lies, nor how far ahead to choose the way.
- Not how the junction's controller decides, how long points take to throw or stay locked, nor what the points signals
  show.
- Not which stops are on request, how long doors stay open, or how fast to pass an insulator.
- Nothing on overhead supports, wire heights or tensioning.
- No braking distance and no deceleration of any type.
- The books on the KT8D5 (unrebuilt) and 52T are not held, only their exam sets.
- All radio-points practice here is from 2009–2017. Whether automatic mode still hangs on the announced stop is open.

## For the vehicles session

- [articulated-trams.md](articulated-trams.md) §11 lists the 14T, 15T and KT8D5R.N2P textbooks, two exam sets, the
  K2 annex and the MVB KT4D sheet as not downloaded. All are held now. It dates the 15T textbook 2015; the cover says July 2012.
- Lengths, widths and motor currents in the books agree with the digests. Not found there: 14T 41 t empty, 60 t full
  (B-14T p. 3); 15T 43.8 t (B-15T p. 2; H-15T p. 2 says the maker gives no mass); T6A5 19.5 t empty, 31.5 t full
  (B-T6 p. 3).
- 15T: bogies 2 and 3 carry more and so pull more (B-15T p. 3).
- MVB KT4D nos. 1286–1293 (`operators/mvb-2021-typenblatt-kt4d.pdf`, 1 p.): 22.15 t, 2.18 m wide, 4×45 kW, 60 km/h,
  coupler at 485 mm.
- MVB T6A2 nos. 1280–1283 (`operators/mvb-typenblatt-t6a2.pdf`, 1 p.): 15.342 m over couplers, 2.20 m wide, 55 km/h.
- K2 no. 7000 (`dpp/k2-7000-technicke-detaily.pdf`, 1 p.): starting uses the whole accelerator resistor, unlike the T3.
