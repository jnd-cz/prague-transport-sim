# What has been read of the saved sources

The research folders hold several hundred documents: manuals, catalogues, saved pages, forum threads, photos.
This ledger says for each of them what it is, how far it can be trusted, whether anybody read it and where its
facts went, so nobody opens the same scan twice or takes a skimmed document for a read one.
The documents themselves stay in `raw/reference/` (private in the data store, never in git);
`raw/reference/SOURCES.md` has their addresses.

| section | folders | issue |
|---|---|---|
| [Streets, furniture and operating practice](sources-read/streets-practice.md) | `ipr-katalog`, `web`, `rides`, `other`, `textures-cc0`, `photos`, the forum threads | #1532 |
| Infrastructure and operation: `sources-read/infrastructure-operation.md` | that session's | #1531 |
| Vehicles: `sources-read/vehicles.md` | that session's | #1533 |

One file per section, so that sessions reading at the same time do not meet in one table.

## Columns

| column | meaning |
|---|---|
| document | path inside `raw/reference/` |
| what it is | one line |
| size | pages, or the file's size where it has none |
| trust | **A** binding or first-hand (a rule, a drawing, a measurement, a photo), **B** a careful second-hand source, **C** hearsay or one person's memory |
| read before | how far it had been read before 24 December 2026: full, part (which), no, unknown |
| used by | the note, issue or tool that uses it |
| read now | what the #1531–#1533 reading did: full, part (which), no (why); a set of photos “seen on a contact sheet” |
| digest | where its facts are |

“Read” means the whole text and, where a page carries its content in a drawing, the page seen as a picture.
A text search is not a reading and is written as *filtered*.
