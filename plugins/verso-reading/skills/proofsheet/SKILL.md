---
name: proofsheet
description: >
  Put a question about a reading to the owner as a proofsheet: a TOML spec of questions with crops of the
  scans, built into one static page, whose copied answers are read back into a file. Use when a reading of a
  published village must be corrected, when two records may be one person (a fold), when a date, an age or a
  surname is disputed — anything the session may not decide alone — or when the owner asks for a sheet to
  proofread.
compatibility: >
  Needs Python 3.14+ and a verso library that has `verso scans proofsheet` (verso-core[scans], verso-ru), the
  project's records export and the frames of the albums on disk — and an agent that can open local image files.
---

A reading is not a finding until the person who knows the hand agrees. A proofsheet is how the session asks: one page,
each question with its crops, its arguments for and against, and options to click. Nothing is pasted by hand: crops
are cut from the album's remembered windows, records are quoted by id. Where the frames come from, the export of an
album and the commands that remember a window are named by the hints the project passes (`--export-hint`,
`--remember-hint`); альбомы, архивы и региональные правила — в AGENTS.md проекта. A complete spec to start from:
`example.toml` beside this file. Other skills are named bare (`metric-books`); in the Claude Code plugin,
`verso-reading:metric-books`.

## When a sheet, and what goes on it

- A **sheet** for what you may not settle alone: a correction of a reading already on a published village, a fold of
  two persons, a disputed date, age or surname. Not for a fresh reading of your own year: that is written
  `reviewed=False` and read through by the owner later.
- **One question, one decision.** Separate decisions of one case — a birth year, a census row, a date — are `[[question.part]]`,
  each with its own options and its own answer line. Do not pack «yes to the first, no to the second» into one option.
- A question has a `kind`: `reading` (needs a fact `role = "current"` and one `role = "proposed"`), `fold` (options default to
  yes/no), `value`, `free` (no options, no pro/con, the owner's own word).
- **`con` is never empty.** Say what speaks against; if you looked and found nothing, `none_found = true` says so on the page
  instead of leaving the side out.
- **Quote records by id** (`quote = ["r1:…"]`, `roles` to keep some people); never retype a record's text.
- **What to cut.** The record's windows (`kind = "record"`: every remembered window, one image each); its neighbours when the
  question is about a row's place; the spread for godparents on the facing leaf (`kind = "spread"`); the column for a date
  down a leaf (`kind = "column"`); a household of a roll by its box; the whole leaf (`kind = "page"`, with `marks` for the
  current window in red and the proposed in green) is always `collapsed = true`: it opens on a click. Two crops to compare
  share a `group`; a collapsed crop stays folded within its group, so two whole leaves to compare are collapsed and grouped.
- A crop with no window and no `row` or `box` is refused; a `row = [N, M]` is a guess the page marks as such.

## The sequence

1. Write `<village>/proofsheets/<id>/spec.toml` (the project says where specs live; `date` is a string, `rev` starts at 1).
2. `verso scans proofsheet check SPEC [--frames ROOT]` — the whole check (without `--frames` the leaves are not looked for: W3). `--structure` alone checks the spec's shape with
   no records and no frames. Exit 1: refusals, each coded and said in a line (C1–C9; W1–W4 are warnings): fix them and run again.
   Missing frames print the project's `--export-hint` filled in; a record with no window prints `--remember-hint`.
3. `verso scans proofsheet build SPEC --frames ROOT --out DIR` — the crops, `index.html`, the contact sheets and
   `manifest.txt`. `--out` (default: `.cache/verso/proofsheets/<village>/<id>-r<rev>/` in the home directory) is cleared only if empty or an earlier build's.
4. **Open only the contact sheets** (`contact-1.jpg` …), not every crop: each cell carries its file name. Look for a crop that
   cuts the wrong row, a wrong leaf, an unreadable one. A row-guess that is right: remember it with the printed hint, so the
   next sheet has a window; a wrong one: name `row` or `box`, or remember the right window. Rebuild.
5. Give the owner the path of `index.html`. When the spec changes after the owner may have answered, raise `rev`.
6. The owner presses «Скопировать ответы» and sends the block (a chat may fence or curl it). `verso scans proofsheet answers SPEC
   --from FILE` (standard input by default) writes `answers.toml` beside the spec and prints what changed; a block of another
   `rev` or hash is refused, naming both. `answers SPEC --show` lists the answers in the spec's order.

The block is a header line, `copied …`, and a line `target: value` per question or part: a key, `—` for unanswered, `clear`
to withdraw, `own="…"` for the owner's own word (a key and `own=` may stand together).

## The answers apply nothing

No tool writes an answer into the DSL, a fold or a window. Read `answers --show`, then edit by hand as the owner said:

- A reading on a published village is applied **as proofread**, not `reviewed=False`: the owner has just read it.
- A `fold` answer becomes a person fold of the village's persons files only on the owner's word, or where a consolidation
  channel of the project writes it.
- An answer of the owner's own words is theirs: carry it into `comment=` as written, do not paraphrase.

Then `verso scans proofsheet answers SPEC --close NOTE`, with what was applied (a commit, a file), so the sheet is not
answered twice.
