# Tatra TV1 and TV3 in traction, braking and sound

[Open the sound lab](traction-lab/index.html) locally in a modern browser. [Tram research index](tram-types.md#4-thyristor-choppers-tv1-t3m-and-tv3-kt8d5-t6a5) · [Issue 1420](https://github.com/jnd-cz/prague-transport-sim/issues/1420) · 18 December 2026

**The Barnaul book describes the export T6B5, called Т-3М in the USSR.** It shares TV3 with the KT8D5. Prague’s T3M uses TV1. All three regulate current independently by bogie. See the [motor and gearing comparison](#motor-and-gearing-comparison) and the [T6B5 simulation](#the-t6b5-in-the-lab).

Describing the KT8D5 as a slight modification understates the changes. The single most useful comparison is the TV1 bogie drawing against UA22P sheet 2. Compare the conducting and freewheel paths first, then the turn-off circuit. The gate electronics and pedal mapping need separate evidence.

## How TV1 became TV3

ČKD kept one thyristor chopper per bogie for traction and electric braking. It redesigned the power switches, regulator and driver controls. Prague’s operator calls TV3 the successor to TV1. [DP kontakt, September 2016, p. 15](https://www.dpp.cz/data/leaflets/documents/2020-04-17-12-05-55_09-Zari.pdf#page=15)

### Which cars used TV3?

| Application | What the evidence establishes |
|---|---|
| KT4t / KT4Dt | Thyristor version of the articulated KT4. Berlin also ran resistor-controlled KT4D cars. [ČKD catalogue, p. 4](https://mhd-ostrava.cz/soubory/tramvajeckdpraha89/tramvajeckdpraha89.pdf#page=4) · [DPP on Berlin](https://www.dpp.cz/data/leaflets/documents/2020-04-17-11-59-40_09-Zari.pdf#page=25) |
| T6A2 | Motor cars including Magdeburg’s T6A2. B6A2 was the accompanying trailer. [MVB specifications](https://www.mvbnet.de/files/2019/12/mvb_typenblaetter-arbeitswagen_A4.pdf#page=3) · [ČKD catalogue, p. 6](https://mhd-ostrava.cz/soubory/tramvajeckdpraha89/tramvajeckdpraha89.pdf#page=6) |
| T6B5 / T6B5SU | The export car sold as T3M in the USSR. Its UB26P equipment is the match for the Barnaul book. [ČKD catalogue, pp. 13–14](https://mhd-ostrava.cz/soubory/tramvajeckdpraha89/tramvajeckdpraha89.pdf#page=13) |
| KT8D5 | Original three-section, eight-motor cars. Four choppers, one for each motor pair. [DPP history, pp. 26–28](https://www.dpp.cz/data/leaflets/documents/2020-04-17-11-47-12_07-Cervenec.pdf#page=26) · [UA22P sheet 1](https://k5.sh.cvut.cz/~oskar/KT8D5/schemata/UA22P_trakcni_obvody.pdf#page=1) |
| T6A5 | Standard TV3 version. ČKD’s brochure also shows a separate TV13 design. [ČKD circuit comparison](https://www.prazsketramvaje.cz/clanky/1997-t6a5.pdf#page=3) · [DPP, p. 15](https://www.dpp.cz/data/leaflets/documents/2020-04-17-12-05-55_09-Zari.pdf#page=15) |
| T7B5 | Small series with hand control and TV3. [Pražské tramvaje, T7B5](https://www.prazsketramvaje.cz/view.php?cisloclanku=2006041247) |
| T5A5 | Experimental installation on a development car, separate from the production applications. [Development history](https://www.prazsketramvaje.cz/view.php?cisloclanku=2006040822) |

**Check the individual car before using a recording.** Brno’s [KT8D5R.N2 no. 1701](https://www.bmhd.cz/aktuality/aktualita.php?1671=) retained TV3. Prague’s [KT8D5.RN2P rebuild](https://www.prazsketramvaje.cz/obrazky/stahuj/testy/ucebnice_kt8d5rn2p.pdf#page=3) uses Progress. A low-floor centre section alone cannot identify the electronics.

### The strongest link to the Barnaul book

ČKD’s [GC23P test specification, p. 4](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-28-Zkusebni.specifikace.GC23P.pdf#page=4) explicitly says TV3. Its annotations and the [ZVRZ calibration sheets, pp. 5–6](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-15-Jednotka.ZVRZ-1C.pdf#page=5) give three closely related versions.

| Car on sheet | Regulator | Input module | Top drive / brake request |
|---|---|---|---|
| KT4Dt | GC23PA | ZVRZ-1A | 5.50 / 4.75 V |
| T3M | GC23PB | ZVRZ-1B | 5.50 / 4.50 V |
| KT8D5 | GC23PC | ZVRZ-1C | 6.00 / 4.50 V |

The voltages are decoded current requests. ČKD’s [1982 T6B5 (T3M) manual, pp. 2 and 5–6](https://disk.yandex.ru/i/PO-5dM_7K2sLYA) names UB26P and reproduces all seven traction values on PDF p. 14 of the supplied book. The Czech T3M uses TV1.

## What carried over?

Compare [Krupička, Fig. 4, p. 18](https://dspace5.zcu.cz/bitstream/11025/27560/1/BP_Krupicka.pdf#page=18) for TV1 with ČKD’s [UA22P drawing 3-39-390 509, sheet 2](https://k5.sh.cvut.cz/~oskar/KT8D5/schemata/UA22P_napajeni_podvozku.pdf#page=1) for TV3. Both show a single bogie. The diagrams reveal where the two designs diverge.

| Function | Prague T3M · TV1 | Original KT8D5 · TV3 |
|---|---|---|
| Motor groups | Two independent choppers, each feeding two TE 022 motors. | Four choppers driving pairs of TE 023 motors. Each GC23P controls two groups independently. |
| Power switches | Four main devices in two parallel branches of two in series. Transformer DT balances the branches. Two auxiliary devices switch them off. | PE15A/B uses one main thyristor T1 and one commutating thyristor T2 per bogie. The two cabinet layouts mirror each other. |
| Commutation | C1, marked 90 µF, and L1 form the turn-off circuit. C4 supplies brake excitation. | C1 and L1 force T1 off when T2 fires. C2 supplies initial brake excitation. Matching functions can carry different labels. |
| Pedals | A belt moves a magnet past reed contacts that select resistors. This feels nearly continuous. Auxiliary contacts prepare the circuit before current rises. | Three contacts encode seven requests plus zero in Gray code. ZVRZ converts the code to a voltage. ZLTZ shapes the rise in demand. |
| Field weakening | Krupička describes J2 closing as brake contactors release for forward travel. Reverse inhibits it. The drawing shows a resistive shunt R2. | J2 connects inductive shunt SHA at full conduction on steps 3–7. Current regulation resumes. Each bogie can switch at its own instant. |
| Coasting | Zero ammeter indication. B1A, B1B and common B2 prepare for braking. | Gate pulses stop. Contactors open after current ceases. B1 closes and the field current stays at zero. |
| Braking | Each bogie has a roof resistor. The original Prague cars dissipate energy as heat. | The original Prague circuit sends armature current through R1 during the off interval. Field current circulates separately. |
| Adhesion | Driver sanding. No automatic wheel spin or slide protection. | Axle speed feedback allows the regulator to reduce the current request during wheel spin or slide. |

**TV1 evidence.** P. Krupička, [Rekuperace v tramvajových vozech, pp. 15–24](https://dspace5.zcu.cz/bitstream/11025/27560/1/BP_Krupicka.pdf#page=15), ZČU, 2017. [DPP driver manual, pp. 9–14](https://www.prazsketramvaje.cz/obrazky/stahuj/testy/ucebnice_t3.pdf#page=9) · [Brno museum, car 1594](https://expozicemhd.cz/exponaty/tramvaje/brno-tramvaj-t3m-c-1594/) · [DPP engineering interview, p. 19](https://www.dpp.cz/data/leaflets/documents/2020-04-17-12-06-13_10-Rijen.pdf#page=19).

**TV3 evidence.** ČKD [ch. 02, pp. 2–9](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-02-Funkce.a.obsluha.el.vyzbroje.UA22P.pdf#page=5), [ch. 25, pp. 1–4](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-25-Pulzni.menic.PE15A-B.pdf#page=1), [ch. 24-28, pp. 14–19](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-28-Zkusebni.specifikace.GC23P.pdf#page=14) and [GC23P block diagram](https://k5.sh.cvut.cz/~oskar/KT8D5/schemata/GC23PA_blokove_schema_regulatoru.pdf#page=1). Krupička, [pp. 26–28](https://dspace5.zcu.cz/bitstream/11025/27560/1/BP_Krupicka.pdf#page=26), distinguishes the Prague installation from regenerative variants.

## Why the Prague T3M and KT8D5 can sound different

Both designs reach roughly 400 Hz in the published specifications. The sound depends on how quickly the current rises and falls, when the field connection changes, and which parts of the car vibrate.

**TV1** 25–400 Hz · **TV3 PE15** 0–400 Hz · **TV3 trigger train** 2 kHz.

[Krupička, p. 19](https://dspace5.zcu.cz/bitstream/11025/27560/1/BP_Krupicka.pdf#page=19) · [PE15, p. 4](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-25-Pulzni.menic.PE15A-B.pdf#page=4) · [GC23P, pp. 16–17](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-28-Zkusebni.specifikace.GC23P.pdf#page=16). The 2 kHz train consists of 65 µs trigger pulses during the on interval. The power circuit can stay on across many triggers.

### How the KT8D5 determines the next pulse

ZRSH regulates the average armature current. ZROH compares instantaneous current against upper and lower thresholds. At the upper threshold T2 fires, forcing T1 off. Current then decays through the freewheel path. At the lower threshold the controller can fire T1 again, provided the commutating capacitor has enough charge. Both the on-time and the period vary. A fixed-frequency PWM model would miss this behavior.

The [GC23P test specification, p. 15](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-28-Zkusebni.specifikace.GC23P.pdf#page=15) gives full hysteresis widths of **40 A in traction and 54 A in braking**. The [ZROH-1 test chart, p. 4](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-09-Jednotka.ZROH-1.pdf#page=4) independently shows different threshold widths. The [general introduction](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-00-Elektronicky.regulator.GC23P.uvod.pdf#page=1) gives 45 A without separating modes. For this controller version the detailed tests are the stronger evidence.

The PE15 sheet separately lists continuous ratings of 200 Hz maximum in traction and 100 Hz in braking. A protective limiter near 550 Hz and a 330 µs restart inhibit appear in [GC23P, p. 17](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-28-Zkusebni.specifikace.GC23P.pdf#page=17). These are separate from the audible pitch.

### What to listen for

**Original KT8D5.** At high demand the chopper can conduct nearly continuously. The shunt logic detects a very low repetition rate near full duty, closes J2 and allows a second period of chopping. The module description gives about 8 Hz and the system description uses 10 Hz. A fading tone followed by a renewed sweep is a plausible acoustic consequence. Steps 1–2 omit this transition. [ZLOS-1, p. 2](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-13-Jednotka.ZLOS-1.pdf#page=2) · [GC23P, p. 18](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-28-Zkusebni.specifikace.GC23P.pdf#page=18) · [UA22P, pp. 5–6](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-02-Funkce.a.obsluha.el.vyzbroje.UA22P.pdf#page=5)

**T3M.** DPP links pulse duration to armature current and frequency to field current. It identifies the reactors and inductors as audible sources. The different shunt arrangement, current ripple, cooling equipment and two versus four independently switching groups can all affect the spectrum. [DP kontakt, p. 14](https://www.dpp.cz/data/leaflets/documents/2020-04-17-12-05-55_09-Zari.pdf#page=14) · [Krupička, pp. 16–19](https://dspace5.zcu.cz/bitstream/11025/27560/1/BP_Krupicka.pdf#page=16)

**Evidence limit.** The circuit comparison predicts differences in the sweep and harmonics. No matched recordings were measured here. TV1’s precise thresholds and timing remain unresolved.

## What the patents establish

The strongest match is functional. ČKD’s early patents explain several features visible in the tram schematics. No stored patent identifies a production TV1 regulator by name.

### From the power circuit to the current regulator

**Antonín First · [DE2115998C3](https://patents.google.com/patent/DE2115998C3/en), 1970 priority.** [Figure 2](https://patents.google.com/patent/DE2115998C3/en) puts one chopper in the negative return. Changeover contactors select motoring or rheostatic braking. During a braking off interval the armature feeds the resistor and field current circulates separately. Compare the resistor and diode paths in TV1 Fig. 4 with the KT8D5 sheet 2. Extra switching and protection components differ between cars.

**Josef Jarolím · [GB1361301A](https://patents.google.com/patent/GB1361301A/en), 1971 priority.** Pages 3–4 and [Fig. 1](https://patents.google.com/patent/GB1361301A/en) compare requested and actual current, then check whether the capacitor can turn off the thyristor at that current. This is a particularly close functional match to the KT8D5’s [ZROH-1, p. 2](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-09-Jednotka.ZROH-1.pdf#page=2). The exact TV1 comparator circuit remains unverified.

**Přemysl Holub · [DE2506649A1](https://patents.google.com/patent/DE2506649A1/en), 1974 priority.** [Figure 5](https://patents.google.com/patent/DE2506649A1/en) plots a curved frequency response for a specific interleaved two-phase design. It illustrates how a varying pitch can arise. TV1’s two parallel main branches share current. That alone gives no evidence that they fire in alternating phases.

**A. and M. First · [CS243713B1](https://patentimages.storage.googleapis.com/fe/7f/e8/a0ac278dfc8407/CS243713B1.pdf#page=2), filed 1982.** The description explains why two-position control produces variable frequency, can reach full conduction and can excite a supply filter resonance. It provides background on filtering. It does not identify a particular tram’s acoustic spectrum.

### Cross-checking the Barnaul book

The [ZVRZ table, p. 6](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-15-Jednotka.ZVRZ-1C.pdf#page=6) confirms **010** for position 3 and **001** for position 7, resolving the duplicated code on Barnaul PDF p. 35. The export [ČKD manual, pp. 4–6](https://disk.yandex.ru/i/PO-5dM_7K2sLYA) gives variable operation up to 400 Hz, contradicting the 20,000 Hz printed on Barnaul p. 13. Its seven drive values of 65–275 A apply to one motor pair.

KT8D5 [ch. 02, p. 6](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-02-Funkce.a.obsluha.el.vyzbroje.UA22P.pdf#page=6) gives indicative values of 60, 105, 150, 195, 240, 285 and 330 A per group. [PE15, p. 4](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-25-Pulzni.menic.PE15A-B.pdf#page=4) specifies 40–300 A traction. The sources serve different purposes. Treat 330 A as a published request pending confirmation of the car’s calibration and current limits.

**Where to look next.** [J. Ryant and A. First, Elektrotechnický obzor 69 (1980), pp. 215–219](https://trid.trb.org/View/167134) describes T3 conversion circuits. The bibliographic record and abstract were available. The full article was unavailable for this comparison.

For the TV1 schematic see P. Krupička, *Rekuperace v tramvajových vozech* (2017), theses/krupicka-2017-zcu.pdf. The library stores each patent page under patents/ followed by its publication number.


## Reading the drawings and calibration sheets

Page references in this section count PDF pages. Scans are held privately under `raw/reference/`. The links above point to outside copies or patent records. The actual drawings, including lettering and handwritten version markings, take precedence over OCR.

### Prague T3M

Krupička Fig. 4 shows T11/T12 and T21/T22, DT, T31/T32 and the L1–C1 commutation branch. Two series devices share voltage within each main path. DT helps the parallel paths share current. Counting four devices as four independently switching sound sources would multiply the apparent frequency incorrectly. C1 is 90 µF. C4 (also 90 µF) provides initial excitation in braking. Trace J1 and J2, D2, the 0.66 Ω R2 shunt, B1/B2 and the R4 brake path (4.25 Ω, LO). See pp. 16–22 for operating sequence, the two regulators ETR1/ETR2 and the pedal's initial contact travel.

The [Prague driver manual, pp. 9–14](https://www.prazsketramvaje.cz/obrazky/stahuj/testy/ucebnice_t3.pdf#page=11) gives 100–520 A drive, 80–360 A brake and zero while coasting. Those are ammeter indications. Dividing them equally between two bogies is an estimate. The potentiometer selects resistors by reed contacts. The exact number, pedal angles, current limits, timing and brake handover remain open. No TV3 step table resolves those questions.

### KT8D5 and the export T3M

Within `ckd-kt8d5/` see `schemata/UA22P_napajeni_podvozku.pdf`, `schemata/UA22P_trakcni_obvody.pdf` and `schemata/GC23PA_blokove_schema_regulatoru.pdf`. The latter illustrates the family. For the KT8D5 calibration use version C. Chapter identifiers below are the filename prefixes after `casti/KT8D5-`.

[ZVRZ-1, ch. 24-15, pp. 5–6](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-15-Jednotka.ZVRZ-1C.pdf#page=6) gives the contact order XRZ1, XRZ2, XRZ3. Compare Tanygin’s XKZ1–3 in `books/tanygin-1993-elektrooborudovanie-t3m.pdf`, pp. 14, 35, 56–57, 66. The name Т-3М and the 1984 UB26P drawing refer to T6B5. B drive volts times 50 reproduce each of the book’s seven current requests.

| Position | Bits | B drive (V) | T6B5 drive (A) | C drive (V) | C brake (V) | KT8D5 indicative drive (A) |
|---|---|---:|---:|---:|---:|---:|
| 0 | 000 | 0 | 0 | 0 | 0 | 0 |
| 1 | 100 | 1.30 | 65 | 1.42 | 1.06 | 60 |
| 2 | 110 | 2.00 | 100 | 2.18 | 1.64 | 105 |
| 3 | 010 | 2.70 | 135 | 2.94 | 2.20 | 150 |
| 4 | 011 | 3.40 | 170 | 3.70 | 2.78 | 195 |
| 5 | 111 | 4.10 | 205 | 4.48 | 3.36 | 240 |
| 6 | 101 | 4.80 | 240 | 5.24 | 3.92 | 285 |
| 7 | 001 | 5.50 | 275 | 6.00 | 4.50 | 330 |

- The step-3 correction also follows independently from JK3 on p. 56 and rear control S4 on p. 57. Tanygin p. 30 calls out C2 for turn-off failure. Prefer C1 from pp. 6, 13–15 and 55. C2 initiates braking. The printed 20–20,000 Hz on p. 13 conflicts with the manufacturer's variable ≤400 Hz specification. The 20 kHz on p. 51 concerns lighting.
- [UA22P T-50799, ch. 02, pp. 5–9](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-02-Funkce.a.obsluha.el.vyzbroje.UA22P.pdf#page=5) describes roughly 250 A/s rise from 60 A, immediate decreases, a 0.855 braking factor and two mechanical stages (steps 3–7 and 6–7). [GC23P T-50788a, pp. 14–19](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-28-Zkusebni.specifikace.GC23P.pdf#page=14) describes a 40 A start. Keep this discrepancy visible. The table's last column follows ch. 02 independently of the voltage columns.
- [PE15 T-50648, ch. 25, pp. 2–4](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-25-Pulzni.menic.PE15A-B.pdf#page=2) lists L1 = 60 µH, C1 = C2 = 60 µF, 4.5 Ω braking resistance, 600 V nominal, 400–720 V traction supply, 40–300 A traction and 40–225 (240) A braking. The 2.5 mH maximum concerns the supply circuit. It does not specify total motor-loop inductance.
- [ZROH-1, ch. 24-09, pp. 2–4](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-09-Jednotka.ZROH-1.pdf#page=2) shows ±0.40 and ±0.54 V thresholds. Ch. 24-28 gives the corresponding ±20 and ±27 A. The average-current PI loop and the instantaneous switching comparator play separate roles. The model approximates the resulting limit cycle, omitting PI transients and capacitor charge history.
- [TE 023, ch. 03, pp. 2–3](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-03-Trakcni.motor.TE023.pdf#page=2) gives 300 V, 175 A, 1,720 rpm at full field and 100 A, 3,910 rpm at 55% field. At 20 °C the armature, auxiliary and main field resistances are 0.0580, 0.0260 and 0.0285 Ω. Summing and doubling gives a cold full-field pair near 0.225 Ω.

## Motor and gearing comparison

ČKD describes two four-pole DC series motors, each rated at 300 V. One chopper feeds a series pair on each bogie. The comparison uses the TE 022 J documented for the T3 family as the reference for Prague's T3M. Suffixes matter when identifying a particular car or replacement motor.

| Per motor | [TE 022 J, part 04, pp. 1–2](https://k5.sh.cvut.cz/~oskar/T3SU/T3SU-04-Trakcni.motor.TE.022.pdf#page=2) | [TE 023, part 03, pp. 1–3](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-03-Trakcni.motor.TE023.pdf#page=2) |
|---|---:|---:|
| Full-field output | 40 kW | 45 kW |
| Rated current | 150 A | 175 A |
| Rated speed | 1,750 rpm | 1,720 rpm |
| Torque calculated from those ratings | 218 N·m | 250 N·m |
| Maximum speed | 4,200 rpm | 4,350 rpm |
| Mass | 320 kg | 287 kg |
| Cooling | Forced air, 7.5 m³/min | Self-ventilated, shaft fan |

The TE 023 delivers 12.5% more rated power at 25 A higher current and weighs 33 kg less. Rated shaft torque follows 9,550 × kW / rpm. The TE 023 sheet also gives a second continuous operating point at 55% field current, 24 kW at 100 A and 3,910 rpm. The TE 022 J sheet specifies 55% weakening, but its plotted weak-field curve is labelled 50%. The lab compares the full-field curves.

**At the same current**, the TE 023 runs somewhat faster with less torque. At 150 A and 300 V the curves give roughly 1,780 rpm and 224 N·m for the TE 022 versus 1,880 rpm and 208 N·m for the TE 023. At 200 A the corresponding estimates are 1,570 rpm and 332 N·m versus 1,610 rpm and 309 N·m. The lab interpolates readings from [TE 022 drawing 4-40-500171, p. 14](https://k5.sh.cvut.cz/~oskar/T3SU/T3SU-04-Trakcni.motor.TE.022.pdf#page=14) and [TE 023 drawing 1-40-500280, p. 13](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-03-Trakcni.motor.TE023.pdf#page=13). The chart calculator multiplies torque by angular speed. Reading and rounding the curves separately gives slight differences from the nameplates. These are comparison points at a fixed terminal voltage. Actual voltage varies with chopper duty.

### Gearing and the sound on coast

For wheel diameter d in metres, road speed v in m/s and reduction G, wheel revolutions per second are v / (π d). Motor rpm are 60 G times that value. Multiply a gear's revolutions per second by its tooth count to get the mesh frequency. At **25 km/h on 700 mm wheels** the wheel turns about 189.5 rpm.

| Vehicle or application | Reduction | Motor rpm at 25 km/h | Mechanical interpretation |
|---|---:|---:|---|
| Prague T3 and T3M | 7.43 | 1,408 | Single hypoid pair, 7 and 52 teeth, about 164 Hz |
| T6B5 (UB26P p. 7) | 7.36 | 1,395 | Two-stage estimate, about 418 and 123 Hz |
| Original KT8D5 ([UA22P ch. 02 p. 6](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-02-Funkce.a.obsluha.el.vyzbroje.UA22P.pdf#page=6)) | 7.36 | 1,395 | Same two-stage estimate |
| Prague T6A5 | 7.43 | 1,408 | Hypoid despite TV3 and TE 023 variants |
| T2 and flat-route Soviet T3SU | 7.36 | 1,395 | Spur and bevel stages |
| K2 performance curves | 8.77 | 1,662 | Greater multiplication of motor torque at the wheel |
| Hill-route Soviet T3SU | 9.36 | 1,773 | About 27% more wheel torque than 7.36 at equal motor torque and losses |

See [gearbox sources and variants](tram-equipment.md#82-gearing). The last four rows use the same wheel diameter for comparison. The T3SU flat-route tooth counts give (34/18) × (39/10) ≈ 7.367. They supply the lab's **provisional** TV3 mesh orders of 18 times shaft speed and 39 times wheel speed. The two TV3 manuals establish the nominal ratio. Their exact tooth counts remain open. The KT8D5.RN2P table corroborates the two-stage layout on the rebuild.

The two lab ratios change shaft speed by less than 1%. A much larger pitch difference can come from the number of teeth entering contact per revolution. The gear tones follow road speed even on coast. The electrical pulse rate follows current and duty and can vanish when the main thyristor stays on. A shaft-mounted fan can add a speed-dependent sound on TE 023. The lab omits a separate fan tone.

## The listening experiment

Open [traction-lab/index.html](traction-lab/index.html). Choose **Test run** for a repeatable comparison. It starts from rest, powers for ten seconds, coasts for two and brakes to a stop. A manual command takes over. Reset before trying the next car. W, Space and S select those commands. The lever holds a partial request. To hear the switches alone, set the lower audio slider to zero. Switch car mid-run to keep speed, with the closest available pedal command and a fresh current ramp. A stationary car is silent here. An actual tram still runs auxiliaries.

Choose **Listen at 25 km/h** in Gear tones for coasting at constant speed. Switch cars, then press Power to add the electrical sound. Fixed speed holds the road speed through drive and braking. Reset releases it. The Motor curves slider is independent of the drive controls.

### The T6B5 in the lab

The [1986 UB26P manual](https://yadi.sk/i/PDY3AvvXMiaFZQ) is held as `ckd/t3msu-ub26p-1986-ru.djvu`. Page numbers here count DjVu images. Compare the [1982 manual, pp. 4–6](https://disk.yandex.ru/i/PO-5dM_7K2sLYA) with the supplied Tanygin PDF. The single car uses two PE20A/B choppers, one per pair of TE 023 motors. The KT8D5 uses four PE15A/B units.

| Feature | Evidence | Simulation choice |
|---|---|---|
| Vehicle | UB26P p. 7, [ČKD catalogue pp. 13–14](https://www.mhd-ostrava.cz/soubory/tramvajeckdpraha89/tramvajeckdpraha89.pdf#page=13) | 18.9 t empty plus an illustrative 3 t load, 65 km/h cap |
| Pedals | Tanygin pp. 14, 35, 56, UB26P pp. 21–24 | Seven drive requests per bogie, 65, 100, 135, 170, 205, 240 and 275 A. Displayed angles approximate step entry to about 1.5°. |
| Current | UB26P pp. 7, 21–24, 1982 manual pp. 4–6 | Start at 40 A in drive and brake, rise at 250 A/s, decrease immediately. Brake request is drive × 0.855, limited to 235 A per bogie. |
| Switching | UB26P pp. 19, 182, 374–377 | 600 V, 60 µH, 60 µF, 4.5 Ω, variable rate up to 400 Hz. Use about 48 A peak-to-peak for both modes as a working estimate from the faint scan on p. 182. |
| Field | UB26P pp. 21–23, Tanygin p. 66 | From step 3, each bogie can latch J2 near continuous conduction. Assume ±1% back EMF spread in Sample 2, 100 ms qualification and a 60 ms field time constant. |
| Low-speed braking | Tanygin pp. 25–26 | LO releases around 120 A near 4 km/h in the full-stop description. Blend electric braking out from 5 to 3 km/h. Model partial discs on steps 3–5 and full discs on 6–7 with estimated decelerations of 0.55 and 1.34 m/s². |

The model omits the detailed relay circuit, parking latch and track brakes. It borrows the KT8D5 estimates for effective loop inductance and minimum off time. The 3 mH smoothing reactor alone cannot determine the inductance of a complete motor circuit. The 48 A assumption matters audibly. At half duty and 10.6 mH, changing it to 40 A would move the calculated drive peak from 295 to 354 Hz. The relative pitches of the two TV3 cars therefore remain a testable hypothesis. Neither model enforces continuous thermal limits.

### From current to sound

[model.js](traction-lab/model.js) uses a quasi-steady approximation to a current controller. Over one switching period, hold the back EMF E and mean resistive drop RI constant. During drive, the slopes are (U − E − RI)/L and −(E + RI)/L. At balance the fraction of time conducting is D = (E + RI)/U. Add the times needed to traverse the whole current band ΔI in each direction and invert.

```text
drive         U = 600 V                        D = (E + R I) / U
brake         U = I R_brake                    D = 1 − (E − R I) / U
both          f ≈ U D (1 − D) / (L_loop ΔI)
commutation   f_LC = 1 / (2 π √(L1 C1))
```

With T1 on in braking, the generator builds current. With T1 off, the resistor takes energy. The model caps the effective generated voltage at the loop drop plus 98% of the available resistor voltage. This approximates field reduction without solving the separate field circuit. Coast has zero mean current. Full conduction can carry current with zero switching. The trace plots a representative 20 ms of triangular current ripple, separate from the audio waveform.

**Two inductances matter.** L_loop sets the rise and fall of motor current. L1 is a much smaller part in the turn-off circuit. With 60 µH and 60 µF, the ideal TV3 LC frequency is about 2.65 kHz. Assuming the same L1 with 90 µF gives 2.17 kHz for TV1. The latter is a sensitivity example. Neither calculation measures a mechanical resonance. Changing the assumed TV1 L1 by a factor of two moves the ringing frequency by a factor of √2 in the opposite direction.

### Prague T3M and KT8D5 calibration

| Quantity | T3M / TV1 | KT8D5 / TV3 | Evidence and simplification |
|---|---|---|---|
| Drive request | 50–260 A | Seven requests above, clipped at 300 A | TV1 equal split and linear interpolation. TV3 upper bound chosen from PE15 |
| Brake request | 40–180 A | Drive table × 0.855, clipped at 225 A | Per bogie, simple low-speed fade |
| Rise | 310 A/s from zero | 250 A/s from 60 A in drive | TV1 assumed. KT8D5 brake starts at zero in this model |
| Pair resistance | 0.22 Ω | 0.225 Ω before J2 | T3 game estimate vs TE 023 cold winding sum. After J2 the estimated pair resistance tends to 0.199 Ω |
| Effective loop L | 9 mH | 10.6 mH | Listening estimates chosen for an audible plateau and a curved sweep within the published envelopes |
| Full band, drive / brake | 36 / 46 A | 40 / 54 A | TV1 assumed. TV3 from GC23P |
| Drive field | 0.85 flux multiplier | TE 023 full and 55% excitation curves | TV1 assumed. TV3 uses the published curves as endpoints and estimates the transition between them |
| Series pair / wheel | 7.43 gearing | 7.36 gearing | Assumed 350 mm wheel radius for both |
| Effective mass | 20.1 t | 43 t | Illustrative loading on level track, 70 km/h cap |

The T3 full-field rpm curve and common running sound come from [src/tr37.js](../../src/tr37.js) and [src/audio.js](../../src/audio.js) in the game. Compare [the acoustic research](tram-equipment.md#11-what-the-game-can-use-first) and [the sound change](https://github.com/jnd-cz/prague-transport-sim/commit/a7a107ec7f5c94845d6523bc7ed8720981e94199). Both TV3 cars use the TE 023 chart below. Braking retains the earlier approximation scaled at 175 A to the TE 023 nameplate. Full-duty current is solved against the available voltage. Force follows the motor pair's back EMF per unit speed times current, with a drive efficiency of 94%. Drag in m/s² is 0.035 + 0.0009 v² for v in m/s. On Prague T3M and KT8D5 a blended friction stop replaces electric braking between 2.35 and 0.7 m/s. This convenience omits the detailed two-stage interlocks and protection logic.

At half duty the estimated TV1 rate before limiting is 463 Hz. It is clipped into the 25–400 Hz range while switching. With Sample 2, T6B5 bogie 1 peaks at 295 Hz and KT8D5 at 354 Hz in drive. A 20% increase in L_loop reduces the unconstrained rate by about 17%. The model limits TV3 to 400 Hz and allows at least 330 µs of off time. It does not enforce thermal continuous-duty ratings. Brake sweeps can also reach the ceiling. The [T3M 8080 pickup description](https://www.youtube.com/watch?v=Yr-_eJywHCs) suggests a different ceiling near 435 Hz. That report merits checking with synchronized measurements.

[sound.js](traction-lab/sound.js) runs the switching kernel at the browser sample rate. Each bogie has its own phase. TV1 and TV3 Sample 2 also use small frequency offsets (−0.7% to +1.1%) for beating. Each turn-off excites a damped oscillator with a 0.58 ms decay. The mix adds a weaker turn-on transient, current ripple and its squared component as a proxy for magnetic force. Levels, damping and detuning are listening choices. Current, duty, rate and the trace follow bogie 1 before detuning. The drive panel counts the engaged J2 contactors. Mechanical sound uses the mean current across bogies.

The T3 mechanical layer reproduces the game's 2, 7, 7.03, 14 and 29 shaft orders, load-dependent low-pass filter and rolling-noise band. Brake load gets the game's 0.85 weight. None of the cars draws the classic accelerator's coasting preparation current. Choose *Use T3 running sound on all cars* for a common mechanical background. By default both TV3 cars use the two-stage approximation from [tram-equipment.md §11](tram-equipment.md#11-what-the-game-can-use-first). Its spur and bevel meshes rise by about 16.7 and 4.93 Hz per km/h. The assumed 18/34 and 10/39 tooth counts remain unconfirmed for a particular car. This estimate keeps the T3 gain envelope and rolling bed. Both versions omit the auxiliary converter, motor-generator, rail impacts, curve squeal and interior acoustics. No original recordings or manual scans are distributed with the lab.

### TV3 bogie sound controls

[ČKD GC23P, p. 15](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-28-Zkusebni.specifikace.GC23P.pdf#page=15) gives each motor group its own current regulator. The [ZROH test, p. 4](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-09-Jednotka.ZROH-1.pdf#page=4) specifies tolerances on comparator readings. The [current transducer, p. 3](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-31-Cidlo.proudu.GA19.pdf#page=3) has a stated accuracy of ±1.5% of its 400 A nominal current. A common offset can move both thresholds together without changing their separation. These tests establish plausible sources of variation, while the actual distribution of current band widths is unknown.

- **Sample 2** reproduces the earlier lab. KT8D5 has back EMF factors 1.005, 0.985, 1.015 and 0.995. The respective pitch multipliers are 1, 0.993, 1.004 and 1.011. T6B5 uses 1.01 and 0.99 for back EMF and the first two pitch multipliers.
- **Sample 3** is the initial TV3 selection in the page. Motors are matched and pitch multipliers are unity. The full current band on each KT8D5 bogie is multiplied by 1.003, 0.990, 1.010 and 0.997. The two T6B5 factors are 1.010 and 0.990. The same factors apply to the respective brake bands. At the 400 Hz ceiling some tones can coincide.
- **Intermediate settings** interpolate all three sets of factors before calculating the sound. The controller state and oscillator phases carry through. All wheels stay at 700 mm. The small displays give the per-bogie frequency targets including pitch offsets, before smoothing.

At 10.5 km/h under full power with J2 open, Sample 3 has KT8D5 rates around 352.7, 357.3, 350.3 and 354.8 Hz. Identical motor characteristics make the transition to full conduction more synchronous. In a 5 ms simulation of the test run, all four choppers were simultaneously at zero switching rate between 22 and 27 km/h for 0 ms on Sample 2, 20 ms at the midpoint and 70 ms on Sample 3. Current and mechanical sound continue through this interval. At both endpoints the isolated acceleration samples matched the earlier fixed-speed-profile experiment sample for sample at 48 kHz. The new free-running test has a different speed history. Its braking extension is a prediction.

A future T6A5 profile can use this two-channel controller approach with the appropriate regulator calibration and Prague 7.43 hypoid gearing. The T6B5 entry covers the Soviet export car.

### Testing lower TV1 pitches

In [DP kontakt, October 2016, pp. 18–19](https://www.dpp.cz/data/leaflets/documents/2020-04-17-12-06-13_10-Rijen.pdf#page=19), Drahomír Šťastný recalls the large reactors and the 400 Hz capability of the early thyristors. This supports a hardware limit. It leaves open how long production cars spent near that limit and which harmonics reached the saloon. The lab's 9 mH assumption puts the calculated drive rate at the ceiling for about 2.13 seconds of the 10-second test start. That sustained high pitch is a consequence of the assumed parameters.

The pitch slider changes the effective motor-loop inductance in the ripple calculation for acceleration and braking. Keep the 36 A drive band, 46 A brake band and 25–400 Hz limits fixed. The duty and mean current calculation is unchanged.

| Trial loop inductance | Peak drive | Peak brake |
|---|---:|---:|
| 9 mH, original | 400 Hz | 400 Hz |
| 14 mH | 298 Hz | 297 Hz |
| 18 mH, lower | 231 Hz | 231 Hz |

These are synthetic comparisons under the same pedal sequence. The switching law constrains the product of inductance and current band. Even a measured frequency alone cannot determine both. Check a verified TV1 recording for a moving fundamental and its harmonics through drive, coast and braking. A gear tone can persist in coast. A lower audible tone may also reflect mechanical amplification. The held 8088 rides contain GPS data only.

### Why the KT8D5 went quiet near 25 km/h

In the first lab version all four choppers followed one duty calculation. Their audio phases differed, but they reached full conduction together. The simulated current continued to flow while the entire chopper layer stopped. A single J2 flag then changed the flux multiplier from 1 to 0.68 in one update. The second sweep began abruptly. This explains the reported discontinuity. TV1 does not have this simulated transition.

**What ČKD specifies.** [UA22P, pp. 5–6](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-02-Funkce.a.obsluha.el.vyzbroje.UA22P.pdf#page=5) describes continuous conduction, connection of the inductive shunt and a return to pulsed regulation. J2 stays in until release. [GC23P, p. 18](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-28-Zkusebni.specifikace.GC23P.pdf#page=18) explicitly switches by bogie. [ZLOS-1, pp. 2–5](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-24-13-Jednotka.ZLOS-1.pdf#page=2) describes separate RIA and RIB detectors, a latch and an output rise delay of at least 75 ms in the module test. The step test on p. 5 measures an electrical command. Actual contact closure and field settling require separate timing data. No fixed 25 km/h switch point appears in this sequence.

**Motor calibration.** The [TE 023 chart, drawing 1-40-500280, p. 13](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-03-Trakcni.motor.TE023.pdf#page=13) gives separate speed curves for 100% and 55% field current. Approximate readings at 300 A and 300 V per motor are 1,340 and 1,840 rpm. With 7.36 gearing and 700 mm wheels these correspond to about 24 and 33 km/h. This places the first transition near the reported speed at full demand. At 150 A the full-field curve gives roughly 1,880 rpm, or 34 km/h. The transition moves with current, line voltage and wheel diameter.

The model interpolates the two curves at 25 A intervals from 100 to 300 A and approximates flux below 100 A as proportional to current. Back EMF per unit speed is derived separately for each endpoint from motor voltage minus winding drop, divided by shaft speed. At 300 A the resulting ratio is about 0.74. The label 55% describes field current, so applying 0.55 directly to magnetic flux would overstate the change.

**Timing assumptions.** On steps 3–7 each group watches for duty above 95% and rate below 8 Hz. A 100 ms qualifying interval approximates the detector and contactor together. Once latched, the effective field approaches the weaker curve with a 60 ms exponential time constant. This represents current redistribution in the field and the [OT20 shunt, PE15 p. 3](https://k5.sh.cvut.cz/~oskar/KT8D5/casti/KT8D5-25-Pulzni.menic.PE15A-B.pdf#page=3). Neither time is a measured value for a running car. The model omits slip intervention. No sound is inserted to cover the dip.

**Sensitivity to the four bogies.** At full power from rest, sample the nominal switching rates every 5 ms between 22 and 27 km/h. Count intervals in which all four rates are zero. The first release gave 115 ms and a single jump from zero to 275 Hz. With the new field response, varying only the assumed spread in back EMF per unit speed gives the following results.

| Maximum deviation from nominal | All four at zero rate | All four below 25 Hz |
|---|---:|---:|
| Identical bogies | 70 ms | 150 ms |
| ±0.5% | 45 ms | 120 ms |
| ±1% | 15 ms | 85 ms |
| ±1.5% (Sample 2) | 0 ms | 55 ms |

The four factors are evenly spaced across the chosen range to approximate differences in motor characteristics and wheel wear. With the Sample 2 spread, bogie 1's largest change was 24 Hz per 5 ms in that window. Individual groups still reach full conduction, and a dip remains audible. The table shows why the duration of a gap on a real KT8D5 cannot be inferred from the regulator drawing alone.

### Reproducible checks and open questions

Using Sample 2 for TV3 and the original TV1 setting, in 5 ms model steps on level track, full drive from rest for 10 s followed by 2 s coasting and full braking gave these **simulated** values.

| Model | First continuous conduction | Renewed chopping | Speed at 10 s | Speed after coasting | Peak drive rate |
|---|---|---|---:|---:|---:|
| T3M TV1 | 5.74 s, 29.4 km/h | None | 41.0 km/h | 39.9 km/h | 400 Hz |
| T6B5 TV3, bogie 1 | 4.40 s, 24.9 km/h | 4.47 s, about 6 Hz initially | 44.4 km/h | 43.2 km/h | 295 Hz |
| KT8D5 TV3, bogie 1 | 3.73 s, 23.9 km/h | 3.81 s, about 24 Hz initially | 46.0 km/h | 44.7 km/h | 354 Hz |

All three reached zero current and speed by 30 s. In a separate Chromium check for Prague T3M and KT8D5, hold v at 4 m/s, request 65% (step 5 on TV3), mute mechanics and sample 16,384 points after settling. The strongest Hann-windowed FFT bins were about 398 and 345 Hz respectively, against nominal 400 and 344 Hz. Small differences follow from bin spacing and bogie spread. This checks audio rendering only.

For validation, record known unmodified cars through a complete start, coast and stop with speed, pedal position and ammeter in sync. Compare frequency against duty or speed, then the timing of the second sweep and the spacing between bogie peaks. A stationary segment identifies auxiliaries. Coasting identifies speed-related gear orders. A magnetic pickup and a saloon microphone measure different transfer paths. Fit the switching law first, then the transfer to audible sound. Until that is done the lab illustrates a plausible mechanism and the degree of resemblance to a particular tram remains unknown.
