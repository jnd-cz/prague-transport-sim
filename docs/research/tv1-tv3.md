# Tatra TV1 and TV3 in traction, braking and sound

[Open the sound lab](traction-lab/index.html) locally in a modern browser. [Tram research index](tram-types.md#4-thyristor-choppers-tv1-t3m-and-tv3-kt8d5-t6a5) · [Issue 1420](https://github.com/jnd-cz/prague-transport-sim/issues/1420) · 18 December 2026

**The two cars share a control principle.** Describing the KT8D5 as a slight modification understates the changes. The single most useful comparison is the TV1 bogie drawing against UA22P sheet 2. Compare the conducting and freewheel paths first, then the turn-off circuit. The gate electronics and pedal mapping need separate evidence.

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

## Why the two cars can sound different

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

## The listening experiment

Open [traction-lab/index.html](traction-lab/index.html). Press **Power** for about ten seconds, **Coast** for two and **Brake** through the stop. Reset before trying the other car. W, Space and S select those commands. The lever holds a partial request. To hear the switches alone, set *T3 motor & wheels* to zero. Switch car mid-run to keep speed, with the closest available pedal command and a fresh current ramp. A stationary car is silent here. An actual tram still runs auxiliaries.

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

### Parameters exposed for future calibration

| Quantity | T3M / TV1 | KT8D5 / TV3 | Evidence and simplification |
|---|---|---|---|
| Drive request | 50–260 A | Seven requests above, clipped at 300 A | TV1 equal split and linear interpolation. TV3 upper bound chosen from PE15 |
| Brake request | 40–180 A | Drive table × 0.855, clipped at 225 A | Per bogie, simple low-speed fade |
| Rise | 310 A/s from zero | 250 A/s from 60 A in drive | TV1 assumed. TV3 brake starts at zero in this model |
| Pair resistance | 0.22 Ω | 0.225 Ω | T3 game estimate vs TE 023 cold winding sum, held fixed |
| Effective loop L | 9 mH | 10.6 mH | Listening estimates chosen for an audible plateau and a curved sweep within the published envelopes |
| Full band, drive / brake | 36 / 46 A | 40 / 54 A | TV1 assumed. TV3 from GC23P |
| Drive field scale | 0.85 | 1 then 0.68 | Strengths assumed. TV3 J2 latches on steps 3–7 after 120 ms above 99.8% duty and clears on release |
| Series pair / wheel | 7.43 gearing | 7.36 gearing | Assumed 350 mm wheel radius for both |
| Effective mass | 20.1 t | 43 t | Illustrative loading on level track, 70 km/h cap |

The T3 full-field rpm curve and common running sound come from [src/tr37.js](../../src/tr37.js) and [src/audio.js](../../src/audio.js) in the game. Compare [the acoustic research](tram-equipment.md#11-what-the-game-can-use-first) and [the sound change](https://github.com/jnd-cz/prague-transport-sim/commit/a7a107ec7f5c94845d6523bc7ed8720981e94199). The KT8D5 electrical proxy scales that curve at 175 A to the TE 023 nameplate. Full-duty current is solved against the available voltage. Force follows the motor pair's back EMF per unit speed times current, with a drive efficiency of 94%. Drag in m/s² is 0.035 + 0.0009 v² for v in m/s. A blended friction stop replaces electric braking between 2.35 and 0.7 m/s. This convenience omits the detailed two-stage interlocks and protection logic.

At half duty the estimated TV1 rate before limiting is 463 Hz. It is clipped into the 25–400 Hz range while switching. TV3 peaks at 354 Hz in drive with these parameters. A 20% increase in L_loop reduces the unconstrained rate by about 17%. The model limits TV3 to 400 Hz and allows at least 330 µs of off time. It does not enforce thermal continuous-duty ratings. Brake sweeps can also reach the ceiling. The [T3M 8080 pickup description](https://www.youtube.com/watch?v=Yr-_eJywHCs) suggests a different ceiling near 435 Hz. That report merits checking with synchronized measurements.

[sound.js](traction-lab/sound.js) runs the switching kernel at the browser sample rate. Each bogie has its own phase and a small frequency offset (−0.7% to +1.1%) to allow beating. Each turn-off excites a damped oscillator with a 0.58 ms decay. The mix adds a weaker turn-on transient, current ripple and its squared component as a proxy for magnetic force. Levels, damping, detuning and the shared J2 transition are listening choices. The display reports the nominal rate before detuning.

The mechanical layer reproduces the game's 2, 7, 7.03, 14 and 29 shaft orders, load-dependent low-pass filter and rolling-noise band. Brake load gets the game's 0.85 weight. Neither chopper car draws the classic accelerator's coasting preparation current. The shared T3 layer isolates electrical differences. On TV3, select *Use KT8 gearbox estimate* to replace the T3 orders with the two-stage approximation from [tram-equipment.md §11](tram-equipment.md#11-what-the-game-can-use-first). Its spur and bevel meshes rise by about 16.7 and 4.93 Hz per km/h. The assumed 18/34 and 10/39 tooth counts remain unconfirmed for a particular car. The option keeps the T3 gain envelope and rolling bed. Both versions omit the auxiliary converter, motor-generator, rail impacts, curve squeal and interior acoustics. No original recordings or manual scans are distributed with the lab.

### Reproducible checks and open questions

In 5 ms model steps on level track, full drive from rest for 10 s followed by 2 s coasting and full braking gave these **simulated** values.

| Model | First continuous conduction | Renewed chopping | Speed at 10 s | Speed after coasting | Peak drive rate |
|---|---|---|---:|---:|---:|
| TV1 | 5.74 s, 29.4 km/h | None | 41.0 km/h | 39.9 km/h | 400 Hz |
| TV3 | 3.84 s, 24.4 km/h | 3.95 s, about 275 Hz | 46.0 km/h | 44.8 km/h | 354 Hz |

Both reached zero current and speed by 30 s. In a separate Chromium check, hold v at 4 m/s, request 65% (step 5 on TV3), mute mechanics and sample 16,384 points after settling. The strongest Hann-windowed FFT bins were about 398 and 350 Hz respectively, against nominal 400 and 345 Hz. Small differences follow from bin spacing and bogie spread. This checks audio rendering only.

For validation, record known unmodified cars through a complete start, coast and stop with speed, pedal position and ammeter in sync. Compare frequency against duty or speed, then the timing of the second sweep and the spacing between bogie peaks. A stationary segment identifies auxiliaries. Coasting identifies speed-related gear orders. A magnetic pickup and a saloon microphone measure different transfer paths. Fit the switching law first, then the transfer to audible sound. Until that is done the lab illustrates a plausible mechanism and the degree of resemblance to a particular tram remains unknown.
