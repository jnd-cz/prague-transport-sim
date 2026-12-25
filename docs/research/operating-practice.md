# How Prague's trams are driven in practice

What drivers do that no manual says: at switches, signals, stops and termini, with the bell and with the timetable.
Collected on 24 December 2026 for [#1532](https://github.com/jnd-cz/prague-transport-sim/issues/1532) from the saved
forum pages of k-report and Tram-fórum, the articles saved from prazsketramvaje.cz and the maintainer's ten recorded
rides.

**Read with these.** The first forum reading answered questions about the T3 (#1488); its ten notes are in
[forums/](forums/) and are not repeated here, only linked where a finding continues one. The rules themselves are in
[rules-d1-2.md](prazsketramvaje/rules-d1-2.md), the articles' facts in [web-notes.md](prazsketramvaje/web-notes.md) § 4.

**How it was searched.** These 42 findings come from a keyword filter over all 235,062 saved posts. The threads on Prague
and its cars were afterwards read whole, 132,455 posts: their 2,481 findings are in [forums/topics/](forums/topics/README.md), which go
further and are newer. Posts about Brno, Liberec, Ostrava and Potsdam were left out.

**How far to trust it.** Posts are one person's word, often years old. *Posts* counts the posts linked, not checked
for being different people. **High**: a rule or an official answer quoted, or several posts that agree;
**medium**: one or two drivers, nothing against; **low**: an opinion. Where the rule in force since 1 September 2025
says otherwise, the rule wins and the row says so.

**Links:** K is a post on k-report's thread *Tramvaje v Praze* (four in two other threads), T one on Tram-fórum, each with its date.

**The simulation** column is main at 0347559b: *does*, *partly*, *differs*, *lacks*.

## 1 Switches and their radio receivers

| # | finding | posts | trust | simulation | issue |
|---|---|---|---|---|---|
| 1 | A train may pass the receiver's sign with its front, or the working contact with its collector, only when no other train is in the switch's area (D 1/2 § 35.15 as quoted) [T 3 Jun 2012](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=166966#p166966) | 1 | high | does | #1254 |
| 2 | The same holds where the radio is out of order: since 13 September 2007 the sign stays up, crossed with an orange strip, and the driver waits as if it worked [T 24 Jun 2008](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=97454#p97454). Before, the sign was covered and nobody waited [T 20 Jun 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=77939#p77939) | 2 | high | lacks the sign | #1521 |
| 3 | One receiver can serve two switches in a row (Palmovka, Otakarova): the box works out which one to throw or hold [T 31 May 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=76527#p76527) | 1 | medium | not checked | #1254 |
| 4 | When the wire contacts went, receivers were moved nearer to the switch, to let trams close up [T 10 Apr 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=73908#p73908), [T 7 May 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=75212#p75212). An old photo may show the sign farther back | 2 | medium | 20 m before the points everywhere | #1254 |
| 5 | Switches still worked by a contact stay held until the last car of the train ahead has cleared its own contact; at Ke Stírce that ate up the gain of the long converging track [T 21 Aug 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=81382#p81382) | 1 | medium | holds until the rear leaves the frog | #1254 |
| 6 | At the Sparta loop (switch 999) the main signal shows only the last tram's setting: ours is thrown a metre after the receiver, out of the driver's sight [T 28 Jun 2008](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=97609#p97609) | 1 | medium | lacks | #1252 |
| 7 | A tram behind one standing over the switch waits at the receiver although the stop beyond is empty; a controller that remembers the next request was planned [T 5 Feb 2010](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=123050#p123050) | 1 | medium | does the waiting | #1254 |
| 8 | Speeds given by drivers: straight 15 against the points and 30 along them, diverging 10 and 15; with the dot shown, at most 5 after testing the lock [K 11 Jan 2010](https://www.k-report.net/discus/archiv2010/48/513-archiv-2.html#POST1656059) | 1 | medium | the rule as it stands: 15 against the points either way, 30 and 15 along them (D12-V7, V8) | none |
| 9 | Whether a frog alone counts as a crossing (15 km/h) was never settled among them: no [T 11 May 2005](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=38010#p38010), [T 28 Mar 2015](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=196873#p196873); yes [K 19 Feb 2015](https://www.k-report.net/discus/archiv2015/48/513-archiv-9.html#POST3287914); asked informally in 2007, two of the operator's people said no [T 20 Nov 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=85730#p85730), [T 20 Nov 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=85735#p85735), while at Hradčanská the on-board limiter wanted 15 in 2015 [K 19 Feb 2015](https://www.k-report.net/discus/archiv2015/48/513-archiv-9.html#POST3287885); carefully anyway [T 21 Nov 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=85776#p85776) | 7 | medium | see § 8 | none |

## 2 Junctions and their signals

| # | finding | posts | trust | simulation | issue |
|---|---|---|---|---|---|
| 10 | **Full green beside GO is ordinary.** At many junctions cars beside the tram have a full green and may turn left over the track while the tram has GO. The tram has priority; its driver still slows or stops for them [T 18 Feb 2008](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=90595#p90595), [K 18 Aug 2020](https://www.k-report.net/diskuse/archiv2020/48/513-archiv-32.html#POST4234172), [K 18 Aug 2020](https://www.k-report.net/diskuse/archiv2020/48/513-archiv-32.html#POST4234175) | 3 | high | cars give way and the autopilot brakes for one on the track; it does not slow for one waiting to turn | #33 |
| 11 | Arrows that keep left-turning cars off the track were put up after accidents, not from the start [K 21 Oct 2016](https://www.k-report.net/discus/archiv2016/48/513-archiv-46.html#POST3640866); drivers asked for them elsewhere [T 20 Mar 2008](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=92070#p92070) | 2 | medium | one rule for all junctions | #33 |
| 12 | GO means the way is allowed, not that it is empty: the driver looks for a free exit first [T 10 May 2013](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=178259#p178259) | 1 | medium | does | #33 |
| 13 | At a jammed junction trams do enter, as otherwise they never get through; behind it they usually can go on, cars cannot [T 3 Sep 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=82266#p82266) | 1 | low | the autopilot keeps out of a junction the tram ahead has not left | #33 |
| 14 | Cars waiting on the tracks at Dělnická and Komunardů held three trams at once for 4–5 minutes [T 9 Mar 2015](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=196467#p196467) | 1 | medium | cars keep clear | #33 |
| 15 | GO that ends just as the doors close is a known grievance: Olšanské hřbitovy [T 25 Sep 2013](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=181528#p181528), Nad Džbánem [T 26 Nov 2019](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=218340#p218340) | 2 | medium | GO is called by the tram's readiness | #33 |
| 16 | Signal design counts a tram at 7 m/s (25 km/h) straight through when it works out clearance times [T 21 Feb 2012](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=163057#p163057) | 1 | medium | #33's plan has the same 7.0 m/s where the track's limits allow | #33 |
| 17 | Where trams lose time: Arbesovo náměstí in the evening and all weekend, 1–1.5 min on line 9, then up to half a minute at Újezd [T 8 Apr 2016](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=203734#p203734). Cars hold trams most in Karmelitská and on Smetanovo nábřeží; elsewhere trams hold each other [K 8 Jun 2015](https://www.k-report.net/discus/archiv2015/48/513-archiv-25.html#POST3359375) | 2 | medium | not compared by place | #33 |

Call lights, the dark lamp during GO, shortest GO and switch release times: [tram-forum-5-priority.md](forums/tram-forum-5-priority.md).

## 3 The bell

| # | finding | posts | trust | simulation | issue |
|---|---|---|---|---|---|
| 18 | **No bell is due when starting from a stop.** The duty of 2010 [K 18 Nov 2010](https://www.k-report.net/discus/archiv2010/48/513-archiv-69.html#POST1961359), [K 19 Nov 2010](https://www.k-report.net/discus/archiv2010/48/513-archiv-69.html#POST1962520) was taken out of D 1/2 about 2013 [T 4 Apr 2014](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=187045#p187045), [K 12 Mar 2016](https://www.k-report.net/discus/archiv2016/48/513-archiv-15.html#POST3528698), [K 18 Dec 2014](https://www.k-report.net/discus/archiv2014/48/513-archiv-86.html#POST3242532), [K 8 Apr 2019](https://www.k-report.net/diskuse/archiv2019/48/513-archiv-12.html#POST4046731) | 6 | high | does: the autopilot rings only for a hazard | none |
| 19 | The operator's reason: constant ringing made walkers deaf to it, and accidents did not rise without it [K 6 Feb 2023](https://www.k-report.net/discus/messages/48/333265.html#POST4514030) | 1 | high | | none |
| 20 | Habit differs. Some still ring at every start in the centre, hardly any at night on an estate [K 12 Mar 2016](https://www.k-report.net/discus/archiv2016/48/513-archiv-15.html#POST3528698); at night main beam replaces the bell for something on the track [K 3 Aug 2016](https://www.k-report.net/discus/archiv2016/48/513-archiv-38.html#POST3603708) | 2 | medium | rings day and night alike | #1311 |
| 21 | Without the bell drivers start as gently as they can and watch the walkers; a 15T is so quiet that some step in front of it [T 4 Apr 2014](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=187048#p187048), [T 10 Sep 2012](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=170836#p170836), [K 12 Mar 2016](https://www.k-report.net/discus/archiv2016/48/513-archiv-15.html#POST3528704), [K 6 Feb 2023](https://www.k-report.net/discus/messages/48/333265.html#POST4514050) | 4 | medium | walkers do not react to how loud a tram is | #1311 |

## 4 Doors and stops

| # | finding | posts | trust | simulation | issue |
|---|---|---|---|---|---|
| 22 | On the 14T and 15T doors can close by themselves: about 5 s after the last person the warning sounds, 3 s later they move [K 7 Jan 2017](https://www.k-report.net/discus/archiv2017/48/513-archiv-1.html#POST3678800) | 1 | medium | one press shuts all doors | #295 |
| 23 | The warning lasts 3 s by the operator's rule, 2 s by the general one [K 1 May 2015](https://www.k-report.net/discus/archiv2015/48/513-archiv-21.html#POST3335654) | 1 | medium | 3 s to shut, warning and movement together | #295 |
| 24 | **A runner is judged by the signal.** With GO in sight the driver shuts the doors; when it has just gone to STOP they wait with doors open [K 6 Oct 2010](https://www.k-report.net/discus/archiv2010/48/513-archiv-59.html#POST1921700), [K 9 Feb 2014](https://www.k-report.net/discus/archiv2014/48/513-archiv-10.html#POST3022898) | 2 | medium | waits for runners whatever the signal | #1203 |
| 25 | **The second tram at a stop** need not stop again at the post, except for a person in a wheelchair or with a white cane; as many may serve as fit (the operator's answer of 2020) [K 4 Nov 2020](https://www.k-report.net/diskuse/archiv2020/48/513-archiv-44.html#POST4262000), the same in 2010 [K 23 Nov 2010](https://www.k-report.net/discus/archiv2010/48/513-archiv-69.html#POST1966359), [K 23 Nov 2010](https://www.k-report.net/discus/archiv2010/48/513-archiv-69.html#POST1966394). Some stop again all the same [K 3 Sep 2015](https://www.k-report.net/discus/archiv2015/48/513-archiv-42.html#POST3411673). The third and later train must, by today's rule (D12-S2) | 4 | high | does, without the exception and without the third train's second stop | #1203 |
| 26 | On a 14T or 15T the front post of the cab's door is the farthest that may reach the stop post [T 14 Jan 2016](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=202206#p202206); many run past it, as the first passenger door is far from the front | 1 | medium | the front at the post for every type | #1520 |
| 27 | At a first stop some open at once, some only a minute before leaving [K 16 Sep 2016](https://www.k-report.net/discus/archiv2016/48/513-archiv-42.html#POST3624374) | 1 | low | opens on arrival | #1203 |
| 28 | **Passing a request stop:** 15 km/h past the post came in 2008 [T 20 Jul 2008](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=98401#p98401) and was still taught in 2015 [T 7 Oct 2015](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=200326#p200326); in April 2025 trams nearly stopped [K 6 Apr 2025](https://www.k-report.net/discus/messages/48/340561.html#POST4710457), below 15 for want of enough request buttons [K 6 Apr 2025](https://www.k-report.net/discus/messages/48/340561.html#POST4710467). **The rule now says 30** (D12-V8) | 4 | high | does, by the rule | none |

## 5 The timetable

| # | finding | posts | trust | simulation | issue |
|---|---|---|---|---|---|
| 29 | **Early running is checked at control points only.** Between them a driver up to a minute early goes on, so as not to block the trams behind [K 7 Oct 2020](https://www.k-report.net/diskuse/archiv2020/48/513-archiv-39.html#POST4251856) | 1 | medium | differs: the autopilot waits out the time at every stop, and every stop is scored | #1203 |
| 30 | Waiting for time at a control point holds up everything behind [K 13 Mar 2010](https://www.k-report.net/discus/archiv2010/48/513-archiv-20.html#POST1724795), [K 13 Mar 2010](https://www.k-report.net/discus/archiv2010/48/513-archiv-20.html#POST1725062) | 2 | medium | the same, at more stops | #1203 |
| 31 | One second early was fined in 2006 [T 28 Jun 2006](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=57483#p57483), [T 4 Jul 2006](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=57791#p57791); by 2013 five or six cases under a minute a month passed, over a minute always counted [T 15 May 2013](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=178403#p178403) | 3 | medium | a penalty from 5 s early, at any stop | #1203 |
| 32 | Leaving a first stop more than a minute late without a reason was fined; waiting for a runner had to be written down [K 25 Apr 2016](https://www.k-report.net/discus/archiv2016/48/513-archiv-24.html#POST3552723) | 1 | medium | the same class at every stop | none |
| 33 | Lateness is carried over: with turnarounds of 6–7 minutes line 16 often left Braník late [T 17 Apr 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74324#p74324); drivers made it up from their own break [T 17 Apr 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74332#p74332), [T 17 May 2020](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=219603#p219603) | 3 | medium | timetable trams keep their delay to the next trip | none |
| 34 | The on-board computer says one minute before the time that departure from the terminus is due, and warns by sound when running early ([prazsketramvaje.cz, DORIS](https://www.prazsketramvaje.cz/view.php?cisloclanku=2013010201)) | article | high | lacks both | #640 |
| 35 | On weekdays most lines change drivers on the way: Palmovka, Anděl, I. P. Pavlova, Hradčanská, Nádraží Braník ([list of 2018](https://www.prazsketramvaje.cz/view.php?cisloclanku=2018010201)) | article | high | lacks; the tram stands longer there | #1203 |

## 6 Braking, grip and the types

| # | finding | posts | trust | simulation | issue |
|---|---|---|---|---|---|
| 36 | **Sand is given before the slippery place**, not in it: downhill in Vinohradská [T 5 Dec 2012](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=173828#p173828) | 1 | medium | the autopilot does on leaves; sand also comes by itself with the track brakes, already on #733 | #640 |
| 37 | The T3R.P's slide protection is slow, differs from car to car and often gives no sand; some drivers switch it off [T 5 Dec 2012](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=173824#p173824) | 1 | medium | lacks the type | #1520 |
| 38 | On ice a car can slide past the post from 2 km/h [K 10 Feb 2015](https://www.k-report.net/discus/archiv2015/48/513-archiv-8.html#POST3281841); rail grease and rain do the same below the Motol crematorium [K 17 Jan 2015](https://www.k-report.net/discus/archiv2015/48/513-archiv-3.html#POST3264449) | 2 | medium | grip by weather and leaves; no grease | none |
| 39 | T3R.P: release the shoes by the button, then press drive, or the car jerks [T 13 Apr 2007](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=74141#p74141). T6 and KT8: stop on the lower disc step or tilt the lever [T 1 Dec 2005](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=47571#p47571), [T 3 Apr 2006](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=55238#p55238) | 3 | medium | lacks the types | #1520 |
| 40 | A T3 may still brake in a curve, then coasts and drives out; a 14T must be down to speed before it, in places to 10 km/h or less [K 29 May 2013](https://www.k-report.net/discus/archiv2013/48/513-archiv-31.html#POST2814656) | 1 | medium | one way of driving | #1520 |
| 41 | After a relief the driver sets seat and mirrors anew, and every car brakes differently [K 20 Mar 2010](https://www.k-report.net/discus/archiv2010/48/513-archiv-23.html#POST1732313) | 1 | medium | lacks | none |
| 42 | Motol has the new cars, Strašnice the worst kept [T 22 May 2008](https://tram-forum.prazsketramvaje.cz/viewtopic.php?p=95649#p95649), [K 16 Jun 2011](https://www.k-report.net/discus/archiv2011/48/513-archiv-33.html#POST2177065) | 2 | low, 2008–2011 | | none |

## 7 What the maintainer's rides show

Ten GPS records of October and November 2026, about 67 km (`raw/reference/rides/`), measured anew:

- 153 stands of 8 s or more: **half last 13 to 25 s, the middle one 17 s**; 32 last longer.
- On line 23's rides the tram stood 21 to 40 % of the time.
- A stand is any halt, at a stop or a signal: the records do not tell them apart.

The simulation's timetable trams plan 20 s at a stop (`src/cityRuns.js` `DWELL`), a late one stands 15 s
(`src/lineJunctions.js` `EXCHANGE`): both lie inside that range. How the rides were used for the T3's driving:
[t3-ride-2026-12-05.md](t3-ride-2026-12-05.md), #351, #396, #500.

## 8 Where the sources disagree

1. **Leaving early between control points.** The rule allows no second at any stop (D12-J1); in practice only control
   points are looked at, and drivers go on rather than block the trams behind (29, 31). Open.
2. **A frog alone,** where two tracks part or join: a crossing at 15 km/h or not (9). The rule names crossings of tracks
   and does not mention frogs. Open.
3. **How far a 14T or 15T may stop past the post.** The rule puts the front at the post or before it (D12-S1); a driver
   remembers being taught the front post of the cab's door (26), 1 to 2 m farther. Open.
4. **Speed past a request stop:** drivers 15 km/h until 2025, the rule since September 2025 30 (28). Settled: the
   simulation follows the rule (#211).
