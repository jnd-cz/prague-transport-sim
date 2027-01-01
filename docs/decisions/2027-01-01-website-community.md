# The game's website and community: one address, a small server of its own, replays, by tiers (#1674)

Status: **proposed** (1 January 2027). What the maintainer decided that day is listed first. The rest is a proposal and
ends in questions. No code.

It reads from [what brings a player back](2026-12-31-player-engagement.md) (#1668): the driver's book and a ride's
summary are designed there. This record says where a ride goes once it leaves the browser.

## In short

- **One host name for the front, the game and the server.** The browser's storage belongs to a host name, so settings,
  the book and installed packages stay together. Old releases kept for replays are the one thing put on another name.
- **A small server of its own,** in plain PHP with a database, in its own folder with its own tests. It grows by tiers.
- **A player is a device first, then a driver's card, then an account.** Each step joins what the earlier one sent.
- **A replay is the ride's inputs, tied to one release,** with a second, plainer form that any later release can show.
- **Seven tiers.** Tiers 0 to 2 are meant for the beta as far as they get. None of them holds a release.

## Decided by the maintainer (1 January 2027)

- **The name** is *MHD simulátor Praha*, in English *Prague public transport simulator*. A ride's title names the line
  and where it goes: "Linka 17 → Vozovna Kobylisy – MHD simulátor Praha".
- **Its own domain.** The alpha's address is temporary.
- **The community is the focus.** It needs a proper PHP set-up in place of single scripts. It can be developed apart from
  the game, with its own tests and a faster loop.
- **By the beta:** the address settled and the basic server features ready, as far as they get. No milestone of this
  holds the beta.
- **A driver's card before accounts.** Each device has its own number. One player on several devices with one history
  comes with accounts. A nickname is taken if the player fills one in.
- **Replays** are stored and shared. The traffic round the tram is not recorded. The old code is not kept alive inside
  the new. Old releases kept in folders or on another host name, with a replay sent there, is the way to examine.

## The address

**The maintainer's question:** would different subdomains not share data, or be complicated to build?

They are not hard to build. They do not share what the browser keeps:

| what | kept where | shared between `a.example` and `b.example`'s subdomains |
|---|---|---|
| settings, the kept ride, the book | `localStorage` | no: one store for each host name |
| installed packages | the origin's private files (`src/packages.js`) | no |
| a sign-in | a cookie | yes, if the server sets it for the whole domain |
| a history kept on the server | the server | yes |

So a game on one subdomain and a site on another would each see its own book, until accounts keep the history on the
server. A page of one can ask the other through a hidden frame, which is more code and one more thing to break.

**Proposed: one host name, parts by path.**

| path | what |
|---|---|
| `/` | the front and the site's pages |
| `/hra/` | the game |
| `/api/` | the server |
| another host name, `archiv.` | old releases, for replays only (below) |

**What one host name costs.** A fault in a community page that lets a visitor's text run as code could read the game's
storage. The answer is the rule the game already keeps: no inline code, text from players written as text, and no file
from a player served from this host name.

**The move from the alpha's address** happens once, and every browser's storage stays behind at the old name. So:

- the domain is settled **before the book ships**, or the first books are made at an address that will be left;
- the old address keeps one page, *Take my settings along*, which hands the browser's store to the new address;
- the book's *Save to a file* (#1668) is the way that always works.

**Being found.** The site's pages may be indexed. The game's own folder and the archive keep asking search engines away.

## The name

*MHD simulátor Praha* / *Prague public transport simulator*, in the page's title, the app's manifest, the credits and the
site. A ride's title is made from the trip: the line, the last stop, the name. It is a small change to the game, with
its own issue once the domain is known, because the installed app takes its name and start address from the same file.

## Who a player is

| step | what it is | what it allows | what it keeps about a person |
|---|---|---|---|
| **A device's number** (tier 2) | a random number made in the browser | two sendings of one device are one player | nothing |
| **A nickname** (tier 2) | free text, optional | a name beside the rides, shown to nobody yet | what the player typed |
| **A driver's card** (tier 3) | a secret the server gives, kept in the browser and in the book's file | read one's own rides back, show a ride to others, delete what was sent | nothing more |
| **An account** (tier 6) | a sign-in that joins several cards | one history on several devices, a card got back after a lost browser | an e-mail address, or a sign-in with another service |

Every ride has its own random number from the start (#1668). So joining two devices later never doubles a ride.

The card is carried to another device as a short code or with the book's file. That already gives two devices one
history, without an account. An account is needed when the card is lost, and for what has to be one person's over years.

## The server's set-up

**Today:** four PHP scripts, each alone, each keeping files in a folder the web cannot read. Python tests run them under
`php -S` on a free port, in CI too (`tools/test_feedback.py`, `tools/test_timetable_php.py`).

**Proposed:**

- **A folder of its own,** `server/`, beside `src/` and `tools/`: the entry scripts under `api/`, what they share, and the
  database's numbered changes. `tools/deploy.py` uploads it as it uploads the scripts today.
- **Plain PHP, no framework, no package manager.** The scripts are small, and the open-source system of this kind that
  was read (phpVMS) asks for a set-up that ordinary shared hosting does not give. A framework would be a new dependency
  and needs its own decision.
- **A database** through PHP's own PDO. Which one depends on the host (question 2):

  | | SQLite | MariaDB / MySQL |
  |---|---|---|
  | what it is | one file outside the web's reach | the host's database server |
  | copy kept by the project | the file, pulled as the notes are | a dump made by a script, pulled the same way |
  | tests | no server to start | a database server on every machine and in CI |
  | many writers at once | one at a time, enough for a game of this size | many |

  Proposed: SQLite where the host's PHP has it. It keeps the tests as quick as the maintainer asks for.
- **Its own tests and its own row in the test tiers** (`tools/tiers.py`): a change under `server/` runs the server's
  tests and nothing of the game's browser matrix. The tests stay Python driving `php -S`, as today.
- **The rules the scripts already keep, kept:** caps on size, count and rate, a header a cross-site form cannot send, no
  IP address stored, everything a player sent deletable by that player.
- **The take-in scripts stay as they are** until a tier needs them changed.

## A ride on the server

The book's entry (#1668 step 1a) with what a server adds. The virtual airlines' flight report was read for comparison
(phpVMS: who, what, where, planned and flown, times, measures, where it came from, its state of review).

| part | fields |
|---|---|
| whose | the ride's number, the device's number, the card, the nickname |
| which trip | day, trip, line, first and last stop driven, planned departure, km |
| how it went | the summary's measures (#1668 step 1b), by driven stretches |
| what it was driven on | the game's commit, the city's data snapshot, the night's timetable, the seed, the settings that change the drive |
| replay | none, or the replay's checksum and size |
| state | as sent, checked by a second drive, hidden |

## Replays

**What there is.** The city's page steps at a fixed 1/60 s, with the cab's commands in and events out (`src/cityStep.js`,
`src/cabCommands.js`, #1479). A seeded autopilot run repeats itself (`tools/bench/city_run.js`). A player's commands are
not recorded: #173 was shelved on 1 November 2026, when the step was not yet fixed.

**Two forms, both small:**

| | the exact replay | the plain replay |
|---|---|---|
| holds | the release, the ride's address, the seed, the settings, and each command with its step's number | our tram's place and speed each second, each signal met with what it showed, each stop with its times |
| shows | the whole ride again: the traffic, the signals, the passengers | our tram alone, driven along today's track by the record |
| works on | the release it was driven on | any later release whose track still has the place |
| proves | that these commands give this result | nothing |
| size | a few kB for a shift with keys (#173's estimate); more with a pedal's every change, to be measured | about 100 kB for an hour, by the count of its rows |

The plain form answers the maintainer's worry from the other side. Recording the traffic does not help once the code
changes. Recording only what our own tram did needs none of the old code.

**What is not known: whether a ride repeats on another machine.** The seeded comparisons run in one browser. The page
loads tiles while it drives, and the benches settle them between steps to make a seed's cars alike
(`tools/bench/city_run.js`). Two browsers may also round a sine differently. **This is to be measured before a replay
is promised**: one recorded ride, played in three browsers and at two frame rates. The replay carries the summary it
ended with, so a replay that did not repeat says so by itself.

**Old releases.**

- **What one weighs:** `src/` 4.7 MB, `assets/` 48 MB, `data/` 892 MB in the checkout, before the host's Brotli.
  Most of the data does not change from one release to the next.
- **Proposed:** each release in its own folder, and the data's files named by their contents, so two releases share
  every file that did not change. An archived release then costs its code and what the data changed. It also ends a
  fault the deployment has today: files are replaced in place, so a page open during an upload can get two builds'
  files (`docs/deployment.md`).
- **On another host name.** An old release must not read or write today's settings and book, and it cannot be changed
  after it was released. On `archiv.` it has a store of its own and nothing to spoil. A replay's link goes to the front,
  which sends it to its release's folder.
- **How many are kept** is a number to choose: by count or by months. A replay older than the oldest kept release is
  shown in its plain form.
- **Checking a result needs no archive on the host.** The project's machine has every release by its tag and the data
  store's snapshots.

**What others do** (read on 1 January 2027; the source's kind is given):

- Factorio's replays play only in the exact version, and old builds stay downloadable (forum, from a search result).
- osu!'s replay file carries the client's version and checksums of the map and of itself (read on its wiki).
- Doom's newer engines imitate the old ones by numbered levels (from a search result). That is the way the maintainer
  does not want, and it is the costly one.
- TrackMania's replays hold inputs. Cheats were found by analysing those inputs, years later (from a search result).
  **A second drive proves that the inputs give the result. It does not prove that a person's hands made them.**

## What the communities do, and what this site can offer them

**Public transport enthusiasts' places** (looked at on 1 January 2027; *read* means the page was opened, *search* means
a search result or an article about it):

| place | what people do there | who they are there | what is kept in order | how it was seen |
|---|---|---|---|---|
| K-report | argue and report in long threads: "Prague trams" has 18,473 posts, the lines' routing 14,267, both written in during the last week of December 2026 | nicknames; editors delete and bar | little: threads and dated pictures | read |
| seznam-autobusu.cz | record fleets, photos, and which vehicle ran on which line each day, trams too | readers need no account; only its administrators sign in | a page for each vehicle, liveries, photos with a date and place | search: the site refused automated reading, and it was not tried again |
| Pražské tramvaje | read: 1,815 articles on vehicles, tracks, depots, signals and operation, with news | no accounts seen | by topic | read |
| imhd.sk | forum, news, photos, and the day's vehicles by line and fleet number, taken in automatically | nicknames | the day's deployment with a calendar | read |
| Transphoto | photos with the line and the place, a vehicle list, a ranking of contributors | named contributors, editors for each city | photos with line and place | read |
| mapa.pid.cz | the official live map of vehicles, by line, type and number | nobody | the vehicles now | an article about it |

None of them states a licence to reuse what it holds, and Transphoto forbids it without the author's leave. So the site
links to them and copies nothing.

**What they say of simulators** (K-report's board *Games and Simulators*, read):

- A Czech simulator of buses, trolleybuses and trams had an active thread on 30 December 2026. Praised: how the
  trolleybus behaves, frequent updates. Complained of: it must be online, it tracks activity, it costs a yearly fee.
  Asked for: a steering wheel, Linux, repaints.
- A thread on tram games praised sounds, announcements and a city one recognises. It complained of freezes and of
  missing traffic, and asked for vehicle variants and right destination signs.
- A paid simulator of Prague's trams with 37 lines and a free one of Brno's came out too (an article, read). The first
  one's author says that real drivers send him corrections.
- K-report's rules let a member open a topic of their own only on that board, and ask for the editors' leave for
  commercial activity.

**What none of these places was seen to offer.** This part is the researcher's and this record's inference. Not seen
is not the same as not there.

| what | why it fits them | where it sits |
|---|---|---|
| **A link that opens one ride:** the line, the day and time, the vehicle's type | it can be pasted under a photo or a post. The game's address already names a day, a trip and a stop | tier 1 |
| **A driver's log like a spotter's list:** lines, termini, depots and types driven | they already keep lists of what they saw | #1668, lines learned |
| **A closure or a diversion to drive** | diversions are what the threads are about | a tier of the world's, not this record's |
| **A proposed routing driven, with its time,** said plainly to be simulated | the routing thread is the second largest | later |
| **Historic lines on their real days** | line 42 and the museum's cars | #1551 |
| **Corrections from people who know,** by stop, signal or vehicle, with credit and the day it was fixed | drivers and spotters already send corrections to another simulator | tier 3, with #730 |
| **A day in the network's history to drive,** linked to the article about it | anniversaries are daily reading there | news, tier 1 |

**What the site should not try to be:** a forum, a news service on diversions, a fleet list, a photo gallery, a live map,
an encyclopaedia of Prague's trams. Each exists, and is better at it.

**What it says about this game.** It is free, it runs in a browser, on Linux too, and it asks nobody to sign in. Those
are the very complaints read above. So two rules for every tier: **driving and reading never need a card or an
account,** and **the site says in plain words what is kept about a player.**

**Simulators' own platforms** (read on 1 January 2027):

| platform | what it is | what brings players back | what it costs to run |
|---|---|---|---|
| TrucksBook, Trucky | a logbook of every job, virtual haulage firms, statistics, convoys, monthly awards | a visible record, the firm's company, events | a program on the player's PC to log and check jobs, owners and volunteer moderators |
| Bus Company Simulator (OMSI 2) | virtual bus firms with rosters set by players, a driving test to join, rated tours | rosters and rank | a permanent connection; its reviews are mixed (half of about 400 positive, read on its shop page) |
| Virtual airlines (phpVMS) | a filed report of every flight, ranks, a roster | being told what to fly today, rank, a record | a database, a queue and a scheduler |
| A daily challenge (Spelunky) | one seed and one board for everybody each day | everyone compares on equal terms | scores removed by hand when they were forged |
| OpenTTD | add-ons with a sign-in by another service, a list of servers | what players make | a paid content network and several servers |

How much each brings players back is what guides and players' posts say. No platform's own figures were found.

## Tiers and milestones

Each tier works without the next. A tier's first slice gets its own issue when the tier before it is in use.

| tier | what a visitor gets | the server | needs | milestone |
|---|---|---|---|---|
| **0. Name and address** | the new name, the final address, the game at `/hra/`, settings taken along from the old address | nothing new | the domain (the maintainer) | the address is final |
| **1. A site that shows** | the front, how to drive, what the game has, the museum's first pages, news, credits, a link that opens one ride, a way to write to us when the game does not start | the notes' script as it is | tier 0 | the beta opens behind a front page |
| **2. Rides taken in** | *Send my rides*, a nickname | `server/` and its database begin; rides stored with the device's number; nothing read back | the book (#1668 step 1a) | the first figures of all players, made by a tool and put up as a file |
| **3. The driver's card** | my rides on the site and on a second device, a ride's page to show to others, delete what I sent, the ride of the week with no ranking, corrections with credit | the first data read back, the card's secret, limits for each card | tier 2, a rule for names | a player shows a ride to a friend |
| **4. Replays** | watch a ride again, one's own or a shown one | replay files, the archive of releases | the commands recorded in the game (#173), the measurement above | a replay opens from a link |
| **5. Set runs and a board** | the duty of the day: one trip, day, weather and seed for everybody; a board for each duty | a board for each duty and release, marked *unchecked*, the top checked by a second drive on the project's machine | tier 4, the duty of the day (#1668 step 2) | the first checked board |
| **6. Accounts and depots** | one history on every device, a profile, a home depot with its month's figures, drives on a day arranged ahead | sign-in, joining cards, depots as a fixed list | tiers 3 and 5 | a depot's month |

**For the beta:** tiers 0 and 1, and tier 2 if the book is in the game by then. The others come when they come.

**Depots as a fixed list.** The platforms' virtual firms need someone to found, name, staff and police them. Prague's
real depots are a list that nobody has to make up or moderate. A player picks one as home, and a depot's page shows
what its drivers drove this month. The list and its names come from the city's data.

**What stays true from #1668:** nothing is locked, nothing is lost by staying away, and only real driving is praised.
A board keeps to a set run, where a trip's length cannot win.

## Not run by the project

What the platforms show to be steady work for several people, and what one maintainer should leave to others:

- **A forum and a chat.** The enthusiasts have theirs. Where this game's players talk is question 4.
- **Hosting large add-ons.** A package stays at its author's address unless the author asks otherwise (#580).
- **Open uploads, walls of free text, private messages.** Each needs someone who reads them every day.
- **Passwords of its own,** where a sign-in link or another service will do.
- **A hidden check in the page against cheating.** The page's code is open to everybody.
- **Firms run by players, with their own money and dispatchers.**

## Questions for the user

1. **One host name with the game at `/hra/`, and old releases on `archiv.`?** Recommended: yes. Subdomains for the site
   or the community would split the browser's store.
2. **Which database does the host give?** It needs a look in the host's panel: whether its PHP has `pdo_sqlite`, and
   whether a MariaDB or MySQL database comes with the hosting. Recommended: SQLite if it is there.
3. **The server's code in this repository, in `server/`?** Recommended: yes, with its own tests and its own row in the
   test tiers. A repository of its own would split the issues and the deployment.
4. **Where do players talk?** Recommended: not on a forum of our own. A place someone else runs, linked from the site.
   Which one is yours to choose.
5. **How many old releases are kept for replays?** Recommended: decide it at tier 4, from what a release then weighs.
