# Plain language

[Agent rules](../AGENTS.md) · [Developer guide](../DEVELOPING.md) · [Where the rules came from](working-rules.md)

Use this guide for every text that someone else will read: issues, PR descriptions and comments, reports to the
maintainer, notes between sessions, commit messages, documents, the player guides and the game's own text.
It does not cover code, identifiers or data keys.

The project follows ISO 24495-1:2023, the international plain language standard (#1688).
A text is in plain language when its intended readers can easily find what they need, understand what they find
and use it. The test is what the reader can do with the text. It is not a score.

## In short

1. Decide who reads the text and what they will do next.
2. Put what they need first: the result, the decision you ask of them, what is not done.
3. Leave out what they do not need.
4. Use the words they know, in whole sentences, one idea in each.
5. Read it once as that reader before you send it.

## Our readers

- **The maintainer** often reads on a phone, away from the computer. They decide, answer questions and give the
  word to merge or publish. They need the result first, and each decision as a numbered question with a
  recommendation and its cost. They should not have to open a link to understand the text.
- **A session in another chat** starts without your conversation. It reads every word as written and may act at
  once. It needs the goal, and files, commands, commits and issues by name. It needs to know what is already
  ruled out, what done looks like and what it must not do.
- **A contributor or a player** comes from outside and reads Czech or English. They do not know the project's
  words. They need what to do, in steps, with the project's terms explained or avoided.
- **Someone months later** searches an issue or the history to learn why something is as it is. They need dates,
  figures with what they were measured on, the decision and who made it.

A text often has two of these readers. Write for the one who knows least.

## 1. The reader gets what they need

- **Name the reader and their next step** before you write. A report that asks for a decision differs from one
  that records a result.
- **Put the text where its reader looks.** Progress goes in the PR's comments and a finding on its lane's list.
  A decision's reasons go in [decisions](decisions/) and a data quirk in [knowledge](knowledge.md).
  A question for the maintainer goes in the PR and in the chat.
- **Say the result, the evidence, what is left and what you did not check.** A failed or skipped check is part
  of the result.
- **Leave out the way you got there**, unless the reader has to repeat it. Keep the dead ends that would cost
  the next session time, in a line each.
- **Give a reader who starts cold what the text rests on.** Do not point to "the earlier run" or "the fix above".
  Name the commit, the file and the command.

## 2. The reader finds it

- **Begin with the answer.** A PR begins with its verdict. A message begins with a line that stands alone.
  A long text begins with a summary.
- **Order the text as the reader needs it**: what every reader needs before what some need, what they must act
  on before what they may look up.
- **Give each part a heading that says what is under it**: "Checks", "Questions for the user", "Remaining".
- **Choose the form by the content.** Figures to compare go in a table and steps in a numbered list.
  Items of one kind go in a list. Reasons go in sentences, never in a table's cells.
- **Keep one place per fact** and link to it. A link's words say where it leads.
- **Keep what only supports the text apart**: logs, long lists and derivations go at the end or behind a link.
- **Make the text as long as its reader needs, and no longer.** The last 30 merged PR descriptions had
  1,101 words in the middle and 2,979 at the most (2 January 2027). Each of them had a reader with a phone.

## 3. The reader understands it

### Words

- **Use the word the reader knows.** The project's own terms (batch, lane, matrix, seeded tier, locality set)
  suit the maintainer and the sessions. Explain them at first use for anyone else.
- **Use one word for one thing** through a text. A second word reads as a second thing.
- **Do not use a name you made up during the work**, for a run, a variant or a file, unless you say what it is.
- **Spell out an abbreviation** the reader does not use themselves.
- **Name things exactly**: `tools/heavy.py`, #1688, commit `f40bb202`, a place with its coordinates.

### Sentences and paragraphs

- **One idea in a sentence.** Say who does what: "the rebuild wrote 1,148 files", not "1,148 files were written".
- **Write whole sentences.** Notes without verbs and symbols in place of words leave the reader to guess.
  An arrow stands only between a figure before and the figure after: 1,190 → 929.
- **Put a condition before the instruction it decides.** "If the check fails, stop" is read in the order it is done.
- **Give a figure its unit and what it is compared with**: measured on which data, at which commit, against what.
- **Say how sure you are, once, where it applies**: measured, inferred or not checked.
- **One subject in a paragraph**, and its point in the first sentence.

### Tone, pictures and the whole

- **Stay factual and respectful.** No blame for a person or another session. No praise of your own work and no
  urgency that is not real. Address the reader as "you".
- **Show a picture where a shape or a place is the point**: track geometry, lanes, a junction. Say what to
  look at. Link it by commit.
- **Make the text hold together.** The summary and the body use the same words, the same order and the same figures.
- **Write Czech as Czech**, not as translated English. Update both player guides together, Czech first.

## 4. The reader can use it

- **Read the text as its reader before you send it.** Can they act without asking you? Does anything rest on
  what only your chat holds?
- **Check each figure against its source** once more.
- **Treat a reader's question about your meaning as a finding.** If they ask what you meant, or do something
  else than you meant, the text failed. Correct it. If its form is used again (a PR description, a batch
  report, a hand-over), correct the form. A rule learned this way gets its row in
  [where the rules came from](working-rules.md).
- **Try a new form on its reader.** Ask the maintainer once, after the first use, whether it worked.
- **Keep a guide true.** The change that makes a document wrong corrects it or removes it.

## What plain language is not

- **Not less exact.** Figures, names and limits stay.
- **Not short at any price.** A reader who starts cold needs the context.
- **Not a score.** No formula for readability decides. The standard itself does not use one.
- **Not a simpler language for readers with less skill.** That is easy language, another field.
- **Not a reason to reword evidence.** Where the words are the evidence, quote them as they were.

## Before you send

- [ ] The first lines give the result or the question.
- [ ] A reader who did not see the work can follow it and act on it.
- [ ] Nothing is there only because it took effort.
- [ ] Every figure has its unit, its source and what it is compared with.
- [ ] Every name is exact, and every term means one thing.
- [ ] What is not done, not checked or not sure is said.

## The standard and what this guide rests on

- **The standard**: ISO 24495-1:2023, *Plain language — Part 1: Governing principles and guidelines*.
  The Czech edition is ČSN ISO 24495-1:2024, *Srozumitelný jazyk*. Both are sold. Their text is not in this
  repository, and it must not be copied into it.
- **What is public, and what this guide is built from** (read on 2 January 2027): the standard's table of
  contents with its four principles and the headings of their guidelines, and the International Plain Language
  Federation's pages on the definition and on the standard (iplfederation.org).
  The rules above are the project's own, ordered by the four principles.
- **What that leaves open**: the guidelines' full wording and the standard's sample checklist were not read.
  The guide is to be compared with them once the maintainer has a copy.
- **What the project may say**: it follows the standard's principles. Nobody certifies that. A part of the
  standard for an organization's certification is in preparation.
- **Other parts**: Part 2 (legal communication, 2025) and Part 3 (science writing, 2026) build on Part 1.
  The project does not use them.
