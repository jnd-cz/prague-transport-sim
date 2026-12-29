# Text the same on every system: what the game brings, what it leaves to the system (#1600)

Status:
- **Asked by the maintainer (#1600, 2026-12-28):** "the game relies on what the browser provides and that differs
  between systems, browsers themselves. We need to look into that deeper so we can have mostly standardized look
  across devices, check fallback font options and consider loading external ones, or prerender them where it would
  help."
- **Decided by the maintainer (2026-12-28):** "fonts as recommended": [questions](#questions-for-the-user) 1 to 6 as
  recommended. On 7: he brings WebKit's libraries himself, and did the same evening ([measured](#in-webkit)); Playwright's
  Android is a later way to a phone's table.
- **Built (#1601):** the first step, [below](#the-first-step-as-built). The measurements before it describe the game
  without a font of its own.

## What is there

[The inventory](../text-fonts.md) (`tools/text_fonts.py`) reads the sources: 123 places in 35 files ask for 18
different lists of families. The game brings one face itself: D-DIN Condensed Bold for the speed signs' figures,
21 176 bytes of woff2 from jsDelivr at a pinned commit, which the game waits for up to 4 s before it draws a sign
(`src/speedSigns.js` `loadFigureFont`; the maintainer, 2026-11-08). Everything else is the system's.

| Kind of text | Places | Asks for | Gets on the Linux machine measured |
|---|---:|---|---|
| The driver's panel: plates, lamps' labels, meters' and the speedometer's figures | 15 | `--f-label`: Barlow Condensed, Roboto Condensed, Arial Narrow, Segoe UI, system-ui | Noto Sans, by `system-ui`: none of the four names is there. The plates and lamp labels also ask for `font-stretch: condensed` and get Noto Sans' own narrow faces, a different one in each browser: SemiCondensed in Chromium, Condensed in Firefox (a mean character 0.463 and 0.423 of the size). The meters' and the speedometer's figures are the regular face |
| The touch desk's plates and lamp labels; the vehicles' line numbers, destination boards and number plates (canvas) | 12 | Arial Narrow, Arial | Liberation Sans, by `Arial`: neither browser takes fontconfig's Nimbus Sans Narrow for Arial Narrow |
| The page: menus, the top bar, chips, messages, the help, the other pages | 44 | `system-ui`, alone or before Segoe UI, Roboto | Noto Sans |
| Figures in a fixed width: the clock, the score, the passengers, the F8 strip, the desk's terminal | 20 | `ui-monospace`, Cascadia Mono, Consolas, `monospace` | Noto Sans Mono, by `monospace`: `ui-monospace` is no keyword to Chromium or Firefox there |
| The world's other textures: stop names, rigged vehicles' boards, the cars' plates (canvas) | 17 | Arial; once Helvetica Neue, Arial, Liberation Sans | Liberation Sans, Arial's widths exactly (box 1.117, a figure 0.556 of the size) |
| The historic trams, the shelters' plates, review mode's labels (canvas) | 9 | `sans-serif` or `serif` alone | Liberation Sans and Serif in Chromium, Noto Sans and Serif in Firefox |
| The speed signs' figures (canvas) | 3 | Bahnschrift Condensed, D-DIN Condensed, … | D-DIN where it has arrived, else `sans-serif` |
| The photographed T3's blind; the greasing tram's lettering (canvas) | 3 | `Georgia` or `Arial`, nothing after; Segoe Script, Brush Script MT, Snell Roundhand, Georgia, `serif` | the browser's default where Georgia is missing, and `serif` for the lettering: Liberation Serif in Chromium, Noto Serif in Firefox |

Measured on EndeavourOS with KDE, Chromium 161 and Firefox 162 (Playwright 1.66), 2026-12-28. The font a browser draws
is found by drawing a text in the stack and in every family the system lists, and comparing the pixels; Chromium's
own answer over the DevTools protocol agrees for all 45 pairs of stack and face. The game's own pages were opened
too (a line's ride at 1600 x 900 and on a phone on its side, the city's menu, the review cards, the overview, the
asset viewer): [the inventory](../text-fonts.md) lists what their texts compute to.

What a wider label font does to the plates, measured in the game's page (Chromium, line 17, English, 27 plates in
view; `src/panel.js` `fit` shrinks a plate's letters in steps of 4 % down to 0.62 until its words fit):

| The labels in | Plates shrunk | The smallest | Still past its plate |
|---|---:|---:|---:|
| the page's font there (Noto Sans SemiCondensed) | 1 | 0.64 | 0 |
| Nimbus Sans Narrow, the shapes and widths of Arial Narrow | 1 | 0.72 | 0 |
| Liberation Sans, Arial's widths: a system with no narrow face | 7 | 0.60 | 1 |
| DejaVu Sans | 4 | 0.60 | 1 |

What the other systems give is known from their makers' lists, not measured here. Windows has Segoe UI as
`system-ui`, with Arial, Georgia, Consolas and Bahnschrift; Arial Narrow comes with Microsoft Office
([Microsoft's list](https://learn.microsoft.com/typography/font-list/arial-narrow)), and Segoe UI has no narrow face.
Android has Roboto on Google's builds and the maker's or the owner's own font on others, and answers Helvetica, Tahoma
and Verdana with it by an alias
([fonts.xml](https://android.googlesource.com/platform/frameworks/base/+/e42aa1c/data/fonts/fonts.xml)).

Not measured: Windows, Android, iOS and macOS are not reachable from that machine. Playwright's WebKit was measured there
later the same day, [below](#in-webkit). `python -P -E tools/text_fonts.py --measure` writes a
system's table on that system; `--serve` gives a page a phone's browser opens. The figures for fonts of those systems
below are their published metrics ([capsize's collection](https://github.com/seek-oss/capsize), 4.5.0), which give
1.362 for Noto Sans' box and 1.117 for Arial's, as measured here.

## Why two page tests fail on Linux and pass on Windows

### The touch desk's meters: the font's box, not its width

`tools/test_panel.py` asks that the box of every figure of a meter lies inside its plate within 0.05 px. The top
figures of the touch desk's two meters, `600` and `40`, are 0.31 px above theirs.

- `src/panel.js` `meter()` puts the centre of the top figure `0.5 × size + 1.5` px under the plate's top edge. The
  box a browser gives an SVG text is the font's ascent and descent, not the ink, so the figure fits while the font's
  box is at most `1 + 3 / size` of the size: 1.375 for the folded strip's 8 px, 1.333 for the panel's 9 px, **1.30
  for the touch desk's 10 px**.
- Noto Sans' box is 1.362 (measured: ascent 1.069, descent 0.293). Half of it at 10 px is 6.81 px, the room is
  6.5 px: 0.31 px past, the test's number. At 8 px it is 0.05 px inside, and the 9 px figures stand under the
  plate's strip, so only the touch desk's fail.
- The width is not it: Noto Sans' figure is 0.572 of the size, under the 0.6 `meter()` allows for. The ink of a
  figure (0.714 high) is well inside the plate: nothing is cut on the screen.
- Measured in the game's page with nine fonts in the labels' place: the two figures are past their plate with Noto
  Sans and Open Sans (box 1.36) and inside it with Liberation Sans (1.12), DejaVu Sans (1.17), Cantarell (1.20),
  Adwaita Sans (1.21) and Nimbus Sans Narrow (1.00).
- On Windows the stack gets Arial Narrow where Office has installed it, else Segoe UI. Segoe UI's published box is
  1.330: by the same sum its top figures would be 0.15 px past the plate, and the test would fail there too. So the
  maintainer's Windows most likely draws the labels in Arial Narrow. This is a prediction from published metrics, not
  a measurement: `--measure` on that machine settles it.

The rule that lets it overflow is `meter()`'s margin, which assumes a box of 1.3 at the largest figure size, with a
font that is whatever the system has.

### The drive's screen on a phone on its side

`tools/test_drive_screen.py` drives the reference ride on a phone on its side (844 × 390, Czech) and holds what the
top bar, the chips, the messages and the hint cover at the busiest moment to 20 % of the screen. That moment is the
ride's start, on both systems.

| % of the screen | All | Top bar | Chips | Messages | Hint |
|---|---:|---:|---:|---:|---:|
| Windows, Segoe UI (#1477, 2026-12-22) | 18.6 | | 3.5 | | |
| Linux, Noto Sans (2026-12-28) | 22.37 | 7.82 | 3.67 | 10.23 | 0.64 |
| the same Noto Sans at 96 % of its width | 19.10 | 7.73 | 3.56 | 7.17 | 0.64 |
| at 92 % | 18.61 | 7.59 | 3.44 | 6.94 | 0.64 |
| at 88 % | 18.28 | 7.52 | 3.37 | 6.74 | 0.64 |
| at 84 % | 17.57 | 7.41 | 3.25 | 6.27 | 0.64 |

The narrower rows give every rule of the page that names `system-ui` or `sans-serif` the same Noto Sans files through
an `@font-face` with `size-adjust`; at 100 % that gives 22.33, the page's own 22.37.

- **Three of the 3.8 points are one line.** The start's message, "Směna začíná na zastávce Palackého náměstí. Dveře
  jsou otevřené — odjezd v 07:59.", 81 characters in 13 px semibold, breaks into two lines in Noto Sans and stands in
  one at 96 % of its width ([the two pictures](../reviews/1600/)). A message that breaks keeps the whole width of its
  column, so the second line costs 542 × 17.6 px: 2.9 % of the screen.
- **The rule.** On a touch screen the messages stand in the notices' column, `body.touch #notices { width:
  var(--head) }` (`src/panel.css`): 542 px on that phone, of which a message's padding leaves 514 for its words. The
  sentence is about 520 px in Noto Sans SemiBold and about 485 px in a font 7 % narrower.
- **The rest is the width itself**: 0.3 to 0.5 of a point for each 4 %. Noto Sans at 92 % gives Windows' 18.6, and
  Segoe UI is 6.5 % narrower by the published mean.
- **So no margin of the font holds the bound: that one sentence fitting its column does.** It names the stop:
  Palackého náměstí has 17 letters, the longest of the city's 284 names 27 (Zborov - Strašnické divadlo). A ride
  that starts there breaks the line in Segoe UI too.
- The same width shows in the top bar: the passengers' box cuts its second line to "cestujících · špič…"
  (`text-overflow: ellipsis`) and shows it whole at 88 %.
- The arrows and signs of the top bar and the chips (↑ ↓ ↖ ▲) are not in Noto Sans: Chromium takes the next stop's
  two arrows from Liberation Sans. Which font has them is each system's own as well.

## The three ways

### A font shipped with the game

Sizes as woff2, read on 2026-12-28 from the [Fontsource](https://fontsource.org) files' headers: the `latin` and
`latin-ext` subsets together, which Czech needs both of (á é í ó ú ý are in the first, č ď ě ň ř š ť ů ž in the
second). All are under the SIL Open Font License 1.1. Box and mean width are the published metrics.

| Family | What it would draw | Files | Bytes | Box | Mean lowercase width |
|---|---|---:|---:|---:|---:|
| Barlow Condensed 600, 700 (static) | the panel, the boards | 4 | 73 908 | 1.200 | 0.341 |
| Barlow Condensed 400, 600, 700 | the same, with a regular weight | 6 | 108 996 | 1.200 | 0.341 |
| Roboto Condensed (variable, every weight) | the panel, the boards | 2 | 87 140 | 1.172 | 0.396 |
| Archivo Narrow (variable, 400 to 700) | the panel, the boards | 2 | 33 912 | 1.347 | 0.368 |
| Roboto (variable, every weight, widths 75 to 100 %) | the panel, the boards and the page from one family | 2 | 112 556 | 1.172 | 0.445 at full width |
| Roboto (variable, every weight, one width) | the page | 2 | 76 272 | 1.172 | 0.445 |
| Barlow 400, 600, 700, 800 (static) | the page | 8 | 149 904 | 1.200 | 0.431 |
| Inter (variable, every weight) | the page | 2 | 130 852 | 1.210 | 0.478 |
| Noto Sans (variable, every weight) | the page | 2 | 208 960 | 1.362 | 0.474 |
| JetBrains Mono, Cascadia Mono (variable) | the fixed-width figures | 2 | 53 676, 61 424 | 1.320, 1.162 | 0.600, 0.586 |
| Arimo (variable; Arial's widths) | the world's Arial | 2 | 114 296 | 1.117 | 0.446 |
| D-DIN Condensed Bold, as loaded today | the speed signs | 1 | 21 176 | | |

For comparison, the system fonts the page's text gets: Segoe UI 1.330 and 0.443, Roboto 1.172 and 0.445, Apple's
system font 1.178 and 0.417, Arial 1.117 and 0.446. Noto Sans is 6.9 % wider than Segoe UI by that mean and 13.8 %
wider than Apple's.
[Selawik](https://learn.microsoft.com/en-us/typography/font-list/selawik) is Microsoft's own replacement for Segoe UI
with its widths, under the same licence, 352 glyphs with Central Europe's; its bytes were not measured.

- **The policy.** `index.html` already says `font-src 'self'` (and the D-DIN folder on jsDelivr); the other four
  pages say `default-src 'self'`, which covers fonts. `style-src 'self' 'unsafe-inline'` lets a page's own style
  declare `@font-face`. A font under `assets/fonts/` needs no change of any policy, and `tools/test_csp.py` stays as
  it is; it can gain "no font is asked from another host" once D-DIN is at home too.
- **Packing.** `tools/make_dist.py` packs `assets/` whole: a file there ships with the next deploy. The licence's
  text goes beside the files, the credit into `ASSETS.md`, the source and its SHA-256 where the other pinned
  downloads are registered.
- **How a canvas waits.** A canvas draws with a face only once it has loaded; before that it silently takes the next
  family, and a texture drawn once keeps what it was drawn in (`src/models.js`). `document.fonts.load('700 100px
  "Barlow Condensed"')` resolves when the face is usable. The game already does this for D-DIN: the load starts with
  the page, the world's load runs beside it, and the first texture waits for the font or 4 s, whichever is first.
  One loader for every shipped face replaces `loadFigureFont`; after the wait the stack's next names draw as today.
- **What a player on a slow connection sees first.** The menu, in the system's font, as now: nothing waits for a
  font there. A ride loads the game's scripts (`src/` is 3.9 MB, 1.3 MB gzipped) and a line's data (line 17's file is 7.0 MB
  on the disk) before the panel or a tram is drawn. Two label faces are 74 kB, about 1 % of that, asked for at the
  page's start: 0.6 s at 1 Mbit/s. If they do not arrive (offline, a blocked request), the panel and the boards
  draw in today's stacks after the wait. Text of the page that takes a shipped face later would use `font-display:
  swap`: the system's font first, the shipped one when it is there, the panel fitting its labels again
  (`src/panel.js` `fit`).

### A fallback stack with adjusted metrics

An `@font-face` over a local font can scale it and give it another box: `src: local("Noto Sans"); size-adjust: 93%;
ascent-override: 100%; descent-override: 20%`. Measured in Chromium 161 and Firefox 162 on the same machine
(2026-12-28):

- `size-adjust: 90%` draws the text 0.9 as wide, on a canvas as in the page;
- `ascent-override` and `descent-override` change the height of a line (Noto Sans from 1.36 to 1.20), what a canvas
  reports as the font's box, and the box of an SVG text: the meters' figures would fit;
- a face whose local font is missing does not load, and the next family draws.

What it cannot do:

- make a regular face condensed: `size-adjust` scales both ways, so labels as narrow as Arial Narrow's would be a
  quarter smaller;
- give the letters' shapes or each word's own width: widths agree in the mean, a given name still differs by a few
  per cent, more than the tests' fractions of a pixel;
- reach Safari whole: it takes `size-adjust` but none of the three overrides
  ([caniuse](https://caniuse.com/mdn-css_at-rules_font-face_ascent-override), read 2026-12-28);
- reach `system-ui` itself: each system's font must be named for `local()`, and Apple's system font has no name a
  page may use.

It is the right tool for one thing: the system's font standing in for a shipped one until it arrives, with the same
mean width and box, so that the swap moves nothing.

### Text prerendered into an atlas

The driver's signs are drawn so (#1521): `tools/sign_atlas.py` draws every face from lines, arcs and polygons, the
figures and letters too, into `assets/signs/atlas.png` (42 411 bytes) with the cells' places beside it. No font is
read, so the picture is the same on every machine, and the page draws no text for them.

- It fits a closed, small set of marks: the signs, the meters' figures (0 to 600 by 200, 0 to 40 by 10), the
  speedometer's.
- Stop names are known when the city is built (284 different names, with Ú á é í ý Č č Ď ě ň Ř ř Š š ť ů Ž ž), so a
  build step could draw them from one font file. That is a build step and a font among the pinned sources, both of
  which need their own decision, and it gives the names one size and one fitting for every sign.
- Line numbers, destinations, run and fleet numbers are put together while the game runs, a vehicle package may name
  its own font for them (`numbers.font`), and the page's text is in two languages with figures that change: a
  picture of each is not practical.

## Each kind of text

| Kind | Shipped font | Adjusted fallback | Prerendered | Recommended |
|---|---|---|---|---|
| The panel's labels and figures | the condensed face the stack already names first; 74 kB; the same plates everywhere, where today Chromium and Firefox on one machine differ by 9 % | cannot be condensed; fixes the meters' box except in Safari | the meters' figures could be; the plates' words in two languages not | **ship**, the first step |
| The touch desk's plates; line numbers, boards and plates of the vehicles | the same files as the panel, no more bytes; the canvases wait as for D-DIN | scales Arial where there is no Arial Narrow, letters a quarter smaller | not for text put together in the game | **the panel's face**, the second step |
| The page's text | 76 to 150 kB; the same wrapping and the same chips everywhere; the menu's first paint in the system's font, then a swap | as the stand-in during that swap | no | **the system's font for now**, with the rules that let it overflow fixed; see question 2 |
| Fixed-width figures | 54 to 61 kB for a face of its own | not needed: widths are 0.55 to 0.60 on every system | no | **leave**; the clock, score and passengers take tabular figures from whatever draws the page |
| The world's Arial | 114 kB for Arial's widths, which Windows, Apple's systems and Linux already draw (Liberation Sans is Arial's metrics exactly) | not needed | stop names could be, at the build | **leave** |
| `sans-serif` or `serif` alone; `Georgia` or `Arial` with nothing after | no | name a family first and a generic last: no bytes | no | **name them**, with the first step |
| The speed signs' figures | D-DIN from the game's own host, 21 kB, for every system instead of Bahnschrift on Windows and D-DIN elsewhere | already done by hand (`squeezeFor`) | #1521's atlas replaces them | **leave to #1521**; see question 6 |

## Recommendation

1. **Ship Barlow Condensed 600 and 700 from `assets/fonts/` and let the panel wait for it.** It is what `--f-label`
   has named first since #246, and no system has it. The panel's plates then hold the same words at the same size
   on every system and in every browser, and the meters' figures stand in a box of 1.2, by the sum above 0.5 px
   inside their plate: `tools/test_panel.py` passes without a looser bound, on Linux and on a Windows without
   Office. The touch desk's plates and lamp labels move from Arial Narrow to the same variable (question 4).
2. **Give every stack a named family and a generic one**: `Arial, sans-serif` where a canvas says `sans-serif`
   alone, a generic after `Georgia` and after `Arial`. The inventory's test (`tools/test_text_fonts.py`)
   already fails on a new stack without a generic end.
3. **Make the drive's overlays hold their bound in any font** rather than in one. The start's message says what
   the top bar already shows, the stop's name and the departure: on a touch screen "Dveře jsou otevřené — odjezd v
   07:59." alone takes under half of the column in any of these fonts (question 5). And
   `tools/test_drive_screen.py` drives its bound once more with the overlays' letters spaced 0.04 of their size
   apart, about 8 % more width on any system, so that the bound is held for a font and not for one.
4. **Then the vehicles' boards and numbers in the same face**, the canvases waiting through one loader that replaces
   `loadFigureFont`.
5. **A check that holds it** (the issue's last criterion): on the game's page, in Chromium, the DevTools protocol
   names the font of a plate and of a meter's figure, and the inventory's drawing names the font a board's canvas
   is set to; the test fails where either is not the shipped face. `tools/text_fonts.py --live` already walks the
   page's texts and canvases for it.

The page's own text stays the system's in this proposal. A shipped page font is the larger step: it changes how
every menu looks on every system and what the first screen shows while it loads, for a gain the overlays' rules can
have without it. With a phone's and Windows' tables in hand it can be decided on numbers.

## The first step as built

- **The files** (`assets/fonts/`): Barlow Condensed 600 and 700, each in two subsets, 73 908 bytes, and D-DIN Condensed
  Bold, 21 176. Czech needs both subsets: `latin` has á é í ó ú ý, and Č Ď Ě Ň Ř Š Ť Ů Ž in both cases are only in
  `latin-ext`. `tools/font_files.py` reads the files: each is the pinned one, every letter of Czech and English, the
  figures and the marks are in the file the page asks for them, and a label face is as high on every system.
- **The loader** (`src/fonts.js`) asks for them as the page opens. Whoever draws a texture awaits `fontsReady()`, whose
  4 s count from there: from the page's opening, as D-DIN's did, a slow line would spend them on the city's files.
  A face that does not come leaves the text to the next family of its list, and `game.fonts()` names it.
- **In Barlow Condensed:** the panel, the touch desk's plates and lamp labels, the built-in cars' line numbers,
  destination and run cards, the switches' number plates and the cars' number plates. In Arial, as before: the route
  boxes and the rigged vehicles' boards, after the photos, and the T3M's dot-matrix displays. The condensed letters stand
  closer than the diodes' pitch: a 17 read as T7.
- **A board's text is centred by its capitals' ink** (`fillMiddle`). A canvas's `middle` is the middle of the font's own
  box, which had been made up for by 0.04 of the size for Arial alone.
- **The meters** leave room for a box of 1.4 of the size at the top figure (`TALL`), so a system's font fits there too.
- **The start's message on a touch screen** is the doors and the departure.
- **Measured after it** on the same machine (Chromium 161, 2026-12-28; [pictures](../reviews/1600/)): the meters' figures
  are inside their plates; on a phone on its side the overlays cover 17.01 % at the busiest moment (22.37 before, bound
  20), the messages 4.88 (10.23), and 17.71 % with the letters 0.04 of their size apart, about 8 % wider.
- **What each stack may be drawn in** is `decided` in `tools/text_fonts.py`; `tools/test_game_fonts.py` fails where a
  page of the game draws one in another. Every stack names a family and ends in a generic one.

### In WebKit

Playwright's WebKit 27.2 on the same machine (2026-12-28, once the maintainer had put `libxml2-legacy` and ICU 74 there). It
is Safari's engine with this system's fonts, not an iPhone's.

- **The system's fonts** are the ones Firefox takes, in every stack: `sans-serif` is Noto Sans where Chromium has Liberation
  Sans, `font-stretch: condensed` gets Noto Sans Condensed where Chromium gets SemiCondensed.
- **With the game's own faces, on a canvas,** a mean character is as wide as in Firefox in all 125 places the first step
  leaves, and as in Chromium in 122. The other three are the speed signs', by 0.8 to 1.4 %: the sentence measured has letters
  D-DIN lacks. Their figures, all a sign draws, are equal.
- **As the page's own text at 12 px** Barlow Condensed is 4 to 5 % wider in WebKit and Firefox than in Chromium (0.369 of
  the size against 0.354 at weight 600), and equal at 100 px. On the panel at 1600 x 900 a label is from 7 % narrower to
  9 % wider than in Chromium, 0.6 % wider in the mean, at the same letter size. None of the 36 labels and none of the
  meters' 19 figures is past its plate in any of the three.
- **`tools/test_panel.py`, `tools/test_game_fonts.py` and `tools/test_drive_screen.py` pass in it** by a launcher that gives
  them WebKit in place of Chromium. It has no DevTools protocol to name the font of a label, so the label's width stood
  in: as with our face named first, and not as without it. And Playwright's WebKit reports no touch point for a phone,
  which the game then takes for a desktop: the launcher says 5, an iPhone's number.
- **The drive's overlays** cover 16.99 % of a phone on its side at the busiest moment (Chromium 17.01, bound 20), 17.69 %
  with wider letters (17.71), 12.09 % of a phone upright (12.09) and 8.85 % of the desktop (8.82).
- **Its sounds need GStreamer's good plug-ins** (`gst-plugins-good`). Without them 6 of the first 11 decodes were never
  answered and no ride began: a ride waits for its sounds with no time limit (#734). With them every sound of the game
  decodes and a ride begins in 10 s.

## Questions for the user

Answered on 2026-12-28: 1 to 6 as recommended. 7: WebKit is [measured](#in-webkit); the phones and Windows are not yet.


1. **Which condensed family for the panel and the boards?** Barlow Condensed 600 and 700 (74 kB, static, the
   narrowest: a mean of 0.341 against Roboto Condensed's 0.396) or Roboto's variable file with the width axis
   (113 kB, every weight and width, and Android's own look; it could draw the page later from the same two files).
   Recommended: Barlow Condensed, which the stack names first.
2. **The page's text: the system's font with tolerant rules, or a shipped face too?** Recommended: the system's for
   now, decided again once `--measure` has run on Windows and `--serve` on a phone.
3. **The files: the upstream subsets as they are, or cut by a tool?** Upstream's `latin` and `latin-ext` files are
   pinned by their SHA-256 and need no tool. A subset of our own (Czech and English letters, figures, the signs we
   use) would be about half the bytes in half the files, and needs fontTools as a dependency of a build step.
   Recommended: upstream's, as they are.
4. **The touch desk's plates name Arial Narrow and Arial, not `--f-label`.** With a shipped face they would still
   differ by system unless they move to it, and on your Windows they would then change from Arial Narrow to Barlow
   Condensed. Recommended: move them.
5. **The start's message on a touch screen: without the stop's name?** The top bar shows the name and the
   departure beside it; the sentence with both is what breaks into a second line. Recommended: on a touch screen
   "Dveře jsou otevřené — odjezd v 07:59." (and its English), the full sentence elsewhere.
6. **D-DIN: from jsDelivr to the game's own host?** One loader, one policy entry less, no request to another host
   for a font. Recommended: yes, with the first step; whether the signs draw it on Windows too, in place of
   Bahnschrift, stays #1521's.
7. **Safari and the phones.** Playwright's WebKit needs `libxml2-legacy` and ICU 74 on this machine, and on Linux it
   would show fontconfig's fonts, not an iPhone's. Recommended: no install; when a phone is at hand,
   `python -I tools/text_fonts.py --serve --bind 0.0.0.0 --name NAME` and open the address on it, once on Android
   and once on an iPhone. And `--measure` on the Windows machine on Friday, which also settles whether its labels
   are Arial Narrow.
