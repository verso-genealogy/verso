---
name: census
description: >
  Find a family in a revision list (ревизская сказка) or a confession list (исповедная
  роспись) by reading the scans, then write the households into the DSL. Use when the user
  asks to find someone in РС 1719/1795/1811/1816/1834/1850/1858 or in an ИР of a given year,
  to trace a line one revision further back, to sweep a whole дело for a surname, to cut a
  directory of a дело's frames into what reads, or when scans are photographs of a screen
  and the handwriting will not resolve.
compatibility: >
  Needs Python 3.14+ and the verso library on PATH — pip install 'verso-core[scans]>=0.1.43'
  'verso-ru>=0.1.43' (verso-core[heic] for a phone's own format) — and an agent that can open
  local image files.
---

Locating one family in a 500-household revision list is a search problem, not a transcription problem: the methods
below find the двор in ten to thirty image reads. This text — about 7 thousand characters — is read once when the skill
is used; the measurements behind it are in `EVIDENCE.md` beside this file. Read the project's census extraction rules
before writing any DSL (for a confession list, its confession-list rules too) — this skill covers finding and
verifying, those rules the encoding. Альбомы, архивы и региональные правила — в AGENTS.md проекта. Other skills are
named bare (`metric-books`); in the Claude Code plugin, `verso-reading:metric-books`.

## The method: work backwards one revision at a time

Never start from the earliest source. Start from the revision where you know the family and step back: each revision
states the ages from the previous one, which gives an exact fingerprint.

1. Take the household you know (say РС‑8 1834, семья 257).
2. Read every member's `previous_age` — the age at the **prior** revision.
3. Convert to the revision you search. The gaps are fixed (authoritative table: `verso.ru.census_revisions`):

   | revision | prior | gap |
   |---|---|---|
   | 1745 | 1719 | 26 |
   | 1762 | 1745 | 17 |
   | 1795 | 1782 | 13 |
   | 1811 | 1795 | 16 |
   | 1816 | 1811 | 5 |
   | 1834 | 1816 | 18 |
   | 1850 | 1834 | 16 |
   | 1858 | 1850 | 8 |

4. Search for the **household fingerprint** — a head of a given age plus sons of given ages — not the name. Forty men
   are called Иван Ивановъ; five ages agreeing within a year prove the identification.

**Age arithmetic is your error detector.** Both age columns of one person differ by exactly the gap. A pair that does
not is **a misreading, not a source inconsistency** (the numbers were copied forward). Compute the expected partner
of every number you read; when it disagrees, re-crop before believing either. A pair that fits is strong evidence even
on bad ink.

## Getting the scans

The input is a directory of the дело's frames, best named `<кадр>_<лист>[об]`; откуда кадры — в AGENTS.md проекта.
`verso scans` needs `pip install 'verso-core[scans]>=0.1.43' 'verso-ru>=0.1.43'`.

```bash
FR=/path/to/the/frames/rs1834          # the дело's frames, as the project keeps them
SC=/tmp/rs1834                         # scratchpad, never the project tree nor $FR
verso scans check $FR                  # is the дело whole?
```

Cut every window with `zoom --box` (fractions of the leaf), never ad-hoc PIL, and always `--out` a file outside the
frames' directory — anything written beside the frames renumbers them:

```bash
verso scans zoom $FR --folio 27 --part 1 --box 0.12 0.61 0.94 0.84 --scale 1 --out $SC/rs1834_d54.jpg
```

⚠ **A reading is not a finding until the person who knows the hand agrees.** A misread letter propagates into the
DSL, the fold and the tree. Cut the window, show it, ask — a disputed one on a proofsheet (`verso-reading:proofsheet`).

## Sweeping a whole дело cheaply

The left margin holds the household number and the head's name, at a quarter of a full page's cost:

```bash
# 4 pages side by side, left 37% of each — head names and numbers, nothing else
verso scans strips $FR --box 0,0,0.37,1 --per 4 --size 1700 --out $SC/margins
```

Build the household-number → page index first, then jump to the band your fingerprint predicts. For the index alone,
cheaper still — a strip of the «№ семьи» column, 27 frames to a sheet:

```bash
verso scans strips $FR --box 0.065,0.26,0.145,0.93 --frames 0310-0409 --per 27 --size 800 --out $SC/strips
```

The box is in fractions of the frame (a 9th/10th-revision spread: both number columns at x 0.065–0.145, the table from
y 0.26). Numbers only — the head's name needs the 37 % strip or the frame. Archive scans only: phone photographs drift
and a fixed box misses.

- **Predicting the band**: household order is broadly kept across revisions. Sample two pages, interpolate — 4–5
  households a page is typical.
- **The margin's blind spot**: it often clips the patronymic and cannot show a man listed as a son inside another
  двор. An empty margin sweep is no proof of absence: widen the crop or sweep by given name, which reads far more
  reliably than a patronymic.

## Delegating to subagents

Only with the user's explicit go-ahead. Fan-out is good for the sweep (covering ground, the page → household index, a
marginal remark you cropped away, honest negatives) and bad for the verdict (patronymics; a range declared clean that
held the target). **Re-read every line yourself before it goes into the DSL**: their ages and remarks are leads, never
data. When readings conflict, the age arithmetic usually decides; when it cannot, crop that word at 8×.

How to brief each agent, and which model: open `delegating.md`.

## Writing the result

Encode per the project's census extraction rules — role in the source's own word, `ref_member` for a non-head parent,
pre-reform orthography, no `comment=` on `household()`. A confession list: `census_records(**CONFESSION_LIST)` and
the project's confession-list rules — same roles and `ref_member`, always the двор number, never `previous_age`;
`member(number)` 1 to N, the scribe's own number in `source_number=`, who did not come to confession or communion in
`confession=` (`confession-lists.md`).

- **`reviewed=False`** while any reading is open (`census_records(reviewed=False)` for the file,
  `household(reviewed=…)` per двор); an unreviewed household emits no profiles, document or union.
- **A fraction is part of the age.** «20½» goes in as written, `age="20½"` (and `previous_age="20½"`), not rounded
  and not as a decimal: the library reads ½ ¼ ¾ as the number they are (verso-ru 0.1.55 and later).
- **Never fill a gap from arithmetic**: an illegible figure is omitted, with why in `comment=` — never back-computed
  from the other revision's column, which turns a transcription into an assertion.
- **Count the people of each двор against the page** before writing, and write a name settled from context rather
  than plainly from the scan with «?» after it.
- **A `#` note of the session's is written `# ai: …`** on every line; an unmarked `#` line is the researcher's own,
  never the session's (dsllint NTE001 refuses it where the project marks its notes), and a session never runs
  `verso notes accept`.
- **Record contested readings in `comment=`** rather than picking silently («имя при повторном чтении разобрано как
  Матвей», «цифра возраста в скане не читается»).

Then `verso dsllint <file>` — no error (it imports nothing) — and `verso export-csv --village <village> --year YYYY`,
which must exit 0: a file that does not import is skipped by every later check with an «OK». The roll's own linters
(CAI, CPL) are in `dsllint`. Its ages are checked against the metric books by
`verso facts --village <village> --check birth-claims`, on reviewed households once the corpus has joined each
person's records.

## When you need more

- **The album and its windows** — `scans.toml` for a spread, `zoom --box`, a sideways or crooked ledger, the traps
  that renumber frames: open `windows.md` beside this file before cutting any window.
- **A confession list**: open `confession-lists.md` before reading one.
- **Scans that are photographs of a screen** (moiré, shifting orientation): open `screen-photos.md`.
- **Handing a sweep to subagents**: open `delegating.md` first.
- **The parish registers** (`village.db`: who died before a revision, an independent confirmation): `registers.md`;
  its tables and columns: `verso all-persons --help`.
- **Dropping `reviewed=False` from a roll**: open `release.md` first — the fold comes before any plan.

A worked example of the whole method, a двор found in about twenty-five image reads: `EVIDENCE.md`.
