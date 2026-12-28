# The built data of each alpha tag published under the ODbL; the raw sources stay private (#721)

Status:
- **Agreed by the maintainer, 2026-11-18** (the project review): the built data may be published per alpha tag, so
  that others can build and check.
- **Decided by the maintainer, 2026-12-14** (#721, the PR's questions): published on GitHub's release of each alpha
  tag; the ODbL over the whole, the CC BY contents keeping their credits; IPR's network scheme of track surfaces
  treated as IPR's other data, a fact extraction that the review checks and improves. DI's raw packages stay marked
  **ask**: no raw file is published.

## What is published, and where

The `data/` of each alpha tag, as its `data/MANIFEST.json` names it, in zips on GitHub's release of the tag with the
manifest, `LICENCES.md` and `release.json` (DATA.md, Public data releases). GitHub serves a public repository's
release files to anyone without a login, keeps them with the tag, and takes files under 2 GiB each; the data of
2026-12-14 is 941 MB in 1,838 files. The repository is public and AGPL-3.0-or-later, so the tools that make the data
are there at the same tag.

The raw snapshots are not published: they are the sources' own files (most of them anyone can download from their
holder), 4.3 GB and more, and `reference/` holds documents no licence clears. Whether each group may be public is
recorded all the same (`tools/sources.py` `RAW`), for the day someone asks to build the world without the store.

## The licence: the ODbL 1.0 over the whole

Read on 2026-12-14 from the ODbL 1.0 text (https://opendatacommons.org/licenses/odbl/1-0/):

- **A Derivative Database, not a Collective one.** The ODbL defines a Collective Database as the database *in
  unmodified form* beside independent ones (1.0), and the OSMF's Collective Database Guideline (board, 2016-06-17)
  keeps OSM and other data apart only where a data type of a feature is all OSM or all not within a region. The build
  mixes them per feature: a track is DI's where DI has it and OSM's in DI's gaps (`sources.LAYERS` tracks), streets
  are the survey's with OSM's centre lines, stops OSM's with PID's names. So the built data is a Derivative Database
  of OSM.
- **Share alike (4.4.a, 4.4.c).** A Derivative Database that is Publicly Used is under the ODbL, a later version or a
  compatible licence; it is Publicly Used when a Produced Work made from it is. The game's view is a Produced Work,
  public on sim.8b.cz since alpha-1: the built data is Publicly Used already.
- **Access (4.6).** Whoever Publicly Uses a Derivative Database, or a Produced Work from one, offers its recipients the
  entire Derivative Database, or a file of all the changes or the method of making them with any added contents, in
  machine-readable form, free of charge over the internet. The tools are the method, but the added contents (IPR's,
  ČÚZK's, PID's files) are in the private store; the release of each alpha's data is the entire database (4.6.a).
  The site serves the files the page reads, one by one, without those only the build reads (`make_dist.BUILD_ONLY`)
  and, before #721, without a notice of what they are: the release is the offer.
- **Notices (4.2).** Whoever Publicly Conveys the database keeps its notices intact and includes the licence or its
  address with it; where a file's format cannot hold the notice, it goes where users would look (4.2.d). Our JSON and
  binary files carry no notice of their own: `LICENCES.md` goes beside them in the release, in its zips, beside a
  fetched release and on every deployed site (`data/LICENCES.md`).
- **Produced Works (4.3).** A public Produced Work says that its contents come from the database under the ODbL (the
  licence's example: "Contains information from …, which is made available here under the Open Database License").
  The game's credits line names OSM's contributors and the ODbL.
- **No restricting terms or measures (4.7).** Nothing is added: the release has no login, no terms of its own.

## The CC BY sources inside it

Most contents come from IPR Praha (the survey, DI, the terrain and surface models, 3D buildings and bridges, walls,
trees, the orthophoto), ČÚZK, PID and TSK under CC BY 4.0, or CC BY with no version, which IPR's rules for providing
data (I.8) name as 4.0. CC BY 4.0 asks the holder's credit as they ask for it, the licence's address and a note that
the data was changed (3.a.1); a database holding a substantial part of a CC BY database is Adapted Material (4.b),
and its adapter's licence must not keep recipients from giving the credit (3.a.4); nothing may restrict the rights
(2.a.5.C). The ODbL leaves the rights in the contents to the contents' own licences (2.4) and keeps every notice intact
(4.2.c), so the CC BY credit travels with the database: `LICENCES.md` gives each holder's credit, the licences and how
the data was changed.

The OSMF counts every CC BY version as incompatible *for importing into OSM* without a waiver (its Licence
Compatibility page, 2.4): OSM credits its sources only on its contributors' pages, not in every copy. That concerns
data put into OSM. Here OSM's data is put into a database of ours with its own notice file, which keeps each credit.
The maintainer took this reading (2026-12-14); it is not legal advice.

## What may not go out, or not yet

`sources.LICENCES` says per licence whether built data from it may be published: yes for the ODbL, CC BY and the
project's own facts and rules; no for `reference/`'s documents (no built file holds them). IPR's *Standardy
tramvajových tratí* states no licence for its network scheme of track surfaces; the build holds only the class of each
stretch of track read off its drawing (`data/city.scheme.json`, #1112), facts rather than the drawing, and the review
checks and improves them (#1114). The maintainer treats it as IPR's other data (2026-12-14): yes, with IPR's credit.
`tools/data_release.py build` refuses data whose provenance names a source of a licence that still waits for an answer
(`built` None), and names it; no licence waits now.

DI's set 7 (the tram track axes) is served without a login under IPR's rules I.8, CC BY 4.0, while its catalogue record
says `openData=false` ([the track source](2026-10-27-track-source.md)): its built data goes out under I.8 like the
survey's; its raw packages are marked **ask**.

## The check run

A public deploy takes a commit whose GitHub check runs all passed, the tests workflow's `tools` among them
(`tools/deploy.py` `unchecked`): CI runs it on every push to main, so a tag on main has one. The browser checks need
the data and run on the development PC, not in CI; the release's smoke is the maintainer's look at the site.
