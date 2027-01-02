# The game's code goes to the host in a few packs (#1682)

Status: **accepted** (the maintainer, 2 January 2027: "yes build the python packer").

A first visit to the menu asked for 349 files, 219 of them the game's code. The maintainer called that way too much and set a
target of about a tenth of the code's requests.

## Decided

- **A small packer of our own in Python,** `tools/pack_code.py`, run by the deploy. No new dependency.
- **Development stays on plain modules** with no build step. The packs are never in git.
- **A few files by when they are needed,** not one: the game, what comes later, rare things, and one for each worker.
- How it works, how a fault shows and what the code may write: [Packed code](../deployment.md#packed-code).

| First visit, menu | Modules | Packs |
|--|--|--|
| Code, requests | 219 | 10 |
| Code, kB as the host sends it | 1,331 | 630 |

## Why not

- **esbuild:** smaller still, as it also shortens names, but a program for each system to fetch, pin and trust. It can take the
  packer's place in the same deploy step if the packer becomes a burden.
- **No pack, only comments out and brotli:** about 720 kB, and still 219 requests.
- **Packs in git:** they go stale and fill the history.
- **A service worker:** none for now (#1459).
- **The menu apart from the ride:** no fewer bytes until `src/main.js` imports the ride's code later.

## What it costs

- A player who returns after an update fetches the whole pack again. With plain modules it was the changed files, 274 kB on a
  median day of December.
- The packer knows the imports and exports this code writes. Another form needs a few lines more in it.
