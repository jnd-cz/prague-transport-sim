# Designing traffic signals: TP 81, its two amendments, and the decree on signals

Read in full on 24 December 2026 for #1531: **TP 81** (Ministry of Transport, technical conditions for the design of
traffic signals, 3rd edition, valid from 15 December 2015, 177 pages), **amendment 1** (June 2018, 15 pages),
**amendment 2** (September 2024, 21 pages), and two sheets of a trade association, **ČMADZ RS 18** and **NS 20** (2 pages
each). Of **decree 294/2015** (text in force from 1 July 2025) the paragraphs and annexes 8 to 16 were read. Annexes 1 to 7
were only searched for tram, rail and stop.

How far to trust them: TP 81 is national guidance. Most of it says "suitable", not "must". The Prague example shows a design made
to it. The decree is law. The ČMADZ sheets restate standards we do not have.
The files are private, in `raw/reference/signals/docs/`. Everything here is paraphrased.

**Pages are those of the PDF.** In TP 81 the printed page is 2 lower (PDF 163 is printed 161). *[P]* marks a fact about
Prague, *[N]* a national rule, *[E]* a worked example that shows what is possible and is no rule.

Related: [the forum's timings at real Prague signals](forums/tram-forum-5-priority.md),
[tram signals as the driver reads them](prazsketramvaje/signals.md), [tram operation data](tram-operation-data.md).

## The one Prague junction in it: Argentinská × Plynární

TP 81's model project (App. C, PDF 94–103) is a real junction with both tram directions going straight. It is a design for
renewing the signals. That it was built just so is not said. *[P]* throughout.

- It runs 6:00–22:00 every day (PDF 96). It is one of a coordinated group along Argentinská.
- Five stages (PDF 100). The green rests with Argentinská. Plynární and the crossings over Argentinská come on call. The
  left turn out of Plynární has a stage of its own, beside the right turn's arrow, with both trams at stop.
- **The trams get go only when they ask**, though the cars beside them do not meet them (PDF 95). So each tram head has a
  call signal. A call signal is a signal group of its own, and its lamps are not monitored.
- Trams are found by trolley contacts and contact locks, cars by video, walkers by buttons (PDF 97).
- What counts as a detector's fault, and what the controller then does, is set for each detector (PDF 97).
- Least green 5 s for every group, also under manual control. Red and amber 2 s, amber 3 s for the three-colour groups (PDF 97).
- Switching off runs a closing program. A fault does not: the controller goes to its fault state at once (PDF 97).
- There is a spare fixed program without calls (PDF 97).
- In the sample cycle of 80 s both trams go for 15 s, start 1 s ahead of the cars beside them and end 1 s before them (PDF 101).
- The tram heads have a black board with a white border and a black edge. Heads on arms are 300 mm, the others 200 (PDF 95).

**Its intergreens with trams** (PDF 99), from the end of one go to the start of the other, in seconds:

| | the tram clears | the tram enters |
|---|---|---|
| Argentinská southbound | 6 and 7 | 1 and 3 |
| Argentinská northbound | blank in the printed table | 2 and 4 |
| the left turn on its arrow | none printed | 5 and 8 |
| the walkers over the tracks | 4 near the stop line, 9 at the far end | 9 and 3 |

Two of these are shorter than the cars' amber of 3 s: a tram may be given go while the cross street still shows amber.

## Tram preference

### Two kinds

- *[N]* **Absolute** (PDF 59): in ordinary traffic every first tram passes without stopping. It is still capped. A tram close
  behind another passes only if it fits under the longest extension. If its dwell at a stop before the signal exceeds a set
  maximum, the extension ends and the tram waits.
- *[N]* **Conditional** (PDF 59): fewer trams stop, or stop for less time.
- *[N]* Absolute suits junctions standing alone, light to middling traffic, long lanes to queue in and trams on their own
  track. Conditional suits coordinated streets, heavy traffic, short queueing room, and junctions where trams meet each other.

### What the controller may do

*[N]*, PDF 60–62:

- **Stretch** the tram's own stage if the tram can reach the line before the longest extension runs out.
- If it cannot, **end that stage at once**, run another, and come back. This is the opposite of holding on in hope.
- **Shorten** another stage. Walkers' green should not go under what they need to cross.
- **Change the order** of stages. Needs three stages or more.
- **Put in a stage** that otherwise does not run. The same stage may come twice or more in a cycle, which helps most where
  trams turn. In coordination, one longer cycle must be paid back in the next.
- **Add the tram's go to the running stage** at once, if nothing there conflicts with it. Never for walkers whose crossing
  turning cars already use (PDF 47).
- **Build the plan freely.** Only at a junction standing alone.

The go may come **as soon as it can** (best for the driver, who often sees it early; more cars stop) or **just in time** for a
tram at its expected speed (PDF 61).

### Finding the tram

- *[N]* The controller must take calls in steps of 1 s or less (PDF 62–63).
- *[N]* **Check-in 150–350 m** before the stop line (PDF 63).
- *[N]* Stop right before the junction: the check-in may lie before the stop, and the dwell gives the lead (PDF 63).
- *[N]* Stop 150–350 m before it: better to detect the doors closing or the departure, as dwells vary a lot (PDF 63).
- *[N]* Stop more than 150 m before it: an early announcement 150–350 m before the stop, then again later (PDF 70).
- *[N]* **Check-out just before the stop line, or on it at the latest**, so that the extension ends once the front has passed.
  With a pre-signal, at the pre-signal (PDF 63).
- *[N]* The check-out of one signal may be the check-in of the next (PDF 70).
- *[N]* Running times from the check-in, and how much they vary, are to be measured at each place (PDF 63).
- *[N]* A trolley contact gives one bit. It knows no line, no delay, and no direction unless the points tell it (PDF 69).
  Radio with satellite position gives the most (PDF 70).

### When it does not work out

- *[N]* The extension has a set maximum and is then ended by force, if the tram has not checked out (PDF 63).
  **TP 81 gives no number.** Its example 4 stretches by up to 12 s *[E]* (PDF 119).
- *[N]* Where go comes only on call, a tram standing at the line must be able to ask again: a second detector, a transmitter, a
  button, or a contact lock (PDF 64).
- *[N]* Two trams that meet: the designer picks among the kind of vehicle, direction, importance of the line, order of calls, who
  already stands, and the clearing times in the running plan. Delay, connections and load need a data link (PDF 64). The order
  of conflicting calls is best chosen by the intergreens between them (PDF 62).
- *[N]* Where the track divides, trams should be served in the order they came. With a fixed order of stages the second can lose up
  to two cycles, 2 to 3 minutes (PDF 62).
- *[N]* A dead detector must have an answer: fixed greens in its place, its call always on, or fixed programs (PDF 64).
- *[N]* Limits to respect: the cars' queues, the longest reds, crossings in two halves, the neighbouring signals, and the time the
  others need to recover (PDF 64–65).

### Two worked examples with trams

- *[E]* **A tram turning right across the cars' green wave** (example 4, PDF 119–120): cycle 70 s, the tram at 45 km/h. The first
  detector lies 187 m out, the second 37 m: 1 s for the controller and 2 s of running. The go ends 12 s later when a tram asks. The
  cars' green moves by the same 12 s and keeps its length. The tram saves about 35 s.
- *[E]* **A left-turn lane on the tracks** (example 7, PDF 124–127): detectors 345 and 140 m out, which is 25 and 10 s at 50 km/h.
  A car standing 5 s on a loop 10 m before the line calls the left turn. When a tram comes, the turn is let out first and the
  opposite direction stopped. The check-out lies just past the line. Calls are kept until check-out or a fixed moment of the cycle.

## Stages, greens and cycles

- *[N]* **Least green 5 s**: cars, walkers, cyclists and trams alike (PDF 31).
- *[N]* **Amber 3 s** for vehicles, 2 s for cyclists. **Red and amber 2 s**, a fixed value (PDF 31).
- *[N]* **No amber and no red-and-amber is given for trams.** The decree's tram signals have none either (annex 9, S 15).
- *[N]* Walkers should get two thirds of the crossing on green, half at the least. The first walker should be on the conflict area
  1–2 s before the first turning car (PDF 31).
- *[N]* Cars that wait in the middle to turn left may get 2–4 s more to clear (PDF 31).
- *[N]* **Cycle**: 30 s at least, best 50–80 s, at most 100 s, exceptionally 120 (PDF 30, 92).
- *[N]* As few stages as will do, in the order that loses the least in intergreens (PDF 27).
- *[N]* No way of control may shorten an intergreen or a least green (PDF 35).
- *[N]* With a freely built plan the longest reds must be set, and with them the longest wait after a call (PDF 48).
- *[N]* "All red, green at once" (PDF 48–49): everyone rests at red, detectors lie 90 m out or more at 50 km/h, and the controller
  needs 3.1–4.0 s. For quiet times.
- *[N]* A green stretched by the traffic ends at a gap of 2–5 s between cars, 2–3 s when busy (PDF 40–44).

### Left turns

- *[N]* Where few turn, 1–2 cars a cycle and up to 5 at a large junction, the full green beside the opposite direction is preferred.
  **Two left-turn lanes need a stage of their own** (PDF 26).
- *[N]* A turn should not be protected in one part of the day and give way in another (PDF 36).
- *[N]* A directional green must meet nobody but walkers, and then a yellow walker lights beside it (PDF 25, 27).
- *[N]* The green arrow that clears the junction, and the one for turning left, free the car from giving way to oncoming cars and to
  trams both ways (PDF 16–17).
- *[N]* The tram strip may serve as the left-turn lane as an exception, with a control that empties it when a tram calls (PDF 20).
  Waiting to turn should stay under 30–40 s (PDF 46).

## Intergreens

*[N]*, App. J, PDF 159–172. From the end of one green to the start of the other:

**time to clear** (way to the end of the conflict area + own length, at the clearing speed) **− time to enter** (way to its start, at
the entering speed) **+ safety time**. Whole seconds, under 0.30 s down and else up, never negative (PDF 165).

Trams (PDF 163):

| where the tram runs | km/h |
|---|---|
| facing points, into the branch | 10 |
| other points, and crossings | 15 |
| curve under 25 m / 25–60 m / 61–100 m | 15 / 20 / 25 |
| straight or over 100 m, **entering** | 25 |
| straight or over 100 m, **clearing** | 35 |

- The tram's safety time follows its clearing speed at the head: 0 s to 15 km/h, 1 s to 20, 2 s to 25, 3 s above.
- A clearing tram counts as 15 m long, however long it is. It can hardly be overlooked (PDF 164).
- **The real speeds are to be asked of the operator.** The table is only for orientation (PDF 163).
- Ways of several kinds are added up piece by piece. Over points and crossings the piece is as long as the construction and the
  train together: the longest train when clearing, the shortest when entering (PDF 164).
- Other speeds are allowed where measured: a slow piece of track, line speed on plain track for a preferred passage, a real
  starting curve from a stop (PDF 164).
- Cars: 35 km/h straight, 25 in a turn, 5 m long, 2 s of safety. Walkers 5 km/h, none (PDF 163).
- From the cars' green to the walkers' on the crossing behind their own stop line: at least the amber and 1 s more (PDF 164).
- **No intergreen** where the rule of the road decides: turning cars before the walkers of the street they enter, and left turns on
  the full green before oncoming cars and trams both ways (PDF 164).
- Intergreens worked out by the editions of 1996 and 2006 stay valid until the junction changes (PDF 163). So Prague has both.
- Stages may change by degrees: a tram that needs less time to enter may start ahead of the cars of its stage, and a group that clears
  fast may go on longer (PDF 60, 173–176).

## Stops, and pre-signals for trams

- *[N]* Stops alternately before and after signalled junctions suit a tram that runs with the wave (PDF 65).
- *[N]* A stop before the junction uses the red for boarding. One behind it leaves time to choose the next go (PDF 66).
- *[N]* A tram stop **without an island** may lie behind a junction only if no car can enter where people get off. The cross street
  must follow the tram's go at once and for longer than the boarding takes (PDF 66).
- *[N]* **Time island** (PDF 66): where there is no room for a real one, a signal before the stop holds the cars back. The tram's
  detection brings amber for 5 s, then red until the doors have closed.
- *[N]* On its own track a tram may get a signal to **close the doors**, or a pre-signal, timed so that it runs through without
  another stop. For a stop 30–150 m before the junction the controller should know the arrival, each door closing, the departure and
  the check-out (PDF 69).
- *[N]* Names in plans: TA a tram's group, TAP its pre-signal, ZTA its call signal, DTA1–DTA4 the far and the near check-in, the
  check-out at the pre-signal and the one at the stop line (PDF 85–89).

## Walkers and the track

- *[N]* **Over the tracks walkers normally rest at green.** The tram chooses its go by a call, and that brings them red (PDF 76).
- *[N]* Room to wait beside a track in the middle of a road: 2.5 m, 2.0 where tight. A tram pulling into its stop should be
  reachable for those who wait at the kerb (PDF 76).
- *[N]* The wait should not exceed 60 s (PDF 73). It is wholly unsuitable for walkers to start while turning cars run over
  the crossing (PDF 73).
- *[N]* A crossing with a button should answer soon. Both directions of cars get red together, 2 s apart at most. A crossing under
  110 m from a signalled junction is better signalled too, and coordinated with it (PDF 76).

## Coordination

- *[N]* Useful up to 750 m between junctions, exceptionally 1,000 m, at 0.85 to 1.0 of the speed limit (PDF 52). All junctions share
  one cycle (PDF 53). Junctions up to 100 m apart may show the same at once (PDF 57).
- *[N]* Signals that tell drivers a speed do not go with tram preference (PDF 58).

## Night, faults, switching on

- *[N]* Signals need not run when the reason for them is gone. In the evening, at night and at weekends traffic often flows better
  without. Dangerous or unclear junctions may run all day (PDF 18).
- *[N]* **Blinking amber can be a stage** of a running controller. A button or a blind person's transmitter starts the normal program,
  which falls back to blinking after a set time (PDF 18–19). Blinking amber means the junction is not controlled (PDF 16).
- *[N]* Every signalled junction must have priority signs, for when the signals are off (PDF 22).
- *[N]* Programs are not switched, and blinking amber not started, during amber or red and amber (PDF 134).
- *[N]* Alternating one-lane traffic at works is **amendment 2** now (App. G; PDF 140–147 of TP 81 no longer hold). It starts with
  amber for 3–6 s, then all red for the longest intergreen (PDF 18). A missing red or two conflicting greens bring blinking amber
  or dark heads (PDF 20). It says nothing of trams.

## Heads and stop lines

- *[N]* The stop line lies 4.0 m or more before the head, 2.0 at the least, and 1.5 m or more before a crossing (PDF 23).
  Amendment 1 (PDF 6) redraws this. Else it changes only cyclists' signals.
- *[N]* Tram heads are needed when the tram's go differs from the cars' green (PDF 26).
- *[N]* Where heads stand and how high is left to ČSN 73 6021, which we do not have (PDF 15).
- *[N]* Tram lamps are 60 mm across, by ČSN 36 5601-1 (RS 18, PDF 2).
- *[N]* Portable signals: lamps usually 200 mm, 1.8 m or more above the road, 2.0 m at most from the right edge (NS 20).

## What the decree says of trams

- *[N]* Annex 9 has **seven tram signals, S 15a to g**: stop, straight, left, right, and three for two ways at once. They may
  also govern buses in a reserved lane.
- *[N]* **There is no caution signal for trams and no call signal.** This settles SIG-L5 in
  [signals.md](prazsketramvaje/signals.md). What D 1/2 says of *Pozor* is for the sleeper signals.
- *[N]* Signs: A 25 warns of a tram crossing the road. P 5 orders giving way to it, mainly away from junctions (annex 2).
  IP 23a allows passing a standing tram on its left, IP 23b driving beside it on the left, IP 23c marks where buses leave the tram
  strip (annex 5). IJ 4d marks a tram stop, V 11b its area on the road (annexes 5 and 8).
- *[N]* The white line V 5 is the junction's border and may mark where to stop (annex 8).
- *[N]* Blind people's signals: 1.5 beats a second at stop, 8 at go (§ 14).

## Where the documents disagree with themselves

- **Check-out.** Before or on the stop line (PDF 63), after passing it (PDF 70), just behind it (example 7, PDF 124). All mean the
  front at the line, none the rear out of the junction.
- **Order of trams that meet.** The order of calls is one criterion (PDF 64), the least intergreens the better one (PDF 62).
- In the Prague table the trams' clearing times before Argentinská northbound are blank (PDF 99), though the ways cross.
- In the worked examples one entering time is misprinted, 20.10 s for about 2.01 (PDF 165).

## What it does not say

- No longest extension in seconds, and no longest wait for a tram.
- Nothing on **how a call signal behaves**: when it lights or blinks. For that see D 1/2 § 42 and TSK's own rules.
- Nothing on distant signals, sleeper signals, or how the go for a tram ends.
- No number for Prague's network: which place has which preference, contacts or blinking hours. TSK's list has them.
- Nothing on where a tram head or a contact lock stands, beyond the stop line.
