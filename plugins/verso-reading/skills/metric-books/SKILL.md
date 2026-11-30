---
name: metric-books
description: >
  Read a year of a metric book (метрическая книга) from a directory of its scans — verify the
  дело is whole, find where части 1/2/3 begin, and cut the pages into the crops that are
  actually legible. Use when sweeping a year for a surname, continuing a year-by-year pass
  through a дело, re-checking one record against its scan, or when a reading disagrees with
  what the corpus already holds — and for the checks to ask once a year is written. For revision
  and confession lists use the `census` skill instead; for producing a reviewable .txt, the
  `transcription` skill.
compatibility: >
  Needs Python 3.14+ and the verso library on PATH — pip install 'verso-core[scans]>=0.1.43'
  'verso-ru>=0.1.43' (verso-core[heic] for a phone's own format) — and an agent that can open
  local image files.
---

A year is ~36 листов = ~72 pages. Reading them whole costs several times what it needs and gets surnames wrong.
Four mechanical steps are `verso scans`; the rest is reading. This text — about 8 thousand characters — is read
once when the skill is used. Why each rule holds, with the measurements: `EVIDENCE.md` beside this file.

Other skills are named bare (`census`, `transcription`); in the Claude Code plugin they are `verso-reading:census`,
`verso-reading:transcription`. Откуда кадры, the record of each дело (first and last лист, parts, links) and the
village's surnames and estates — в AGENTS.md проекта.

## The four steps

The input is a directory of the дело's frames, best named `<кадр>_<лист>[об]` (`0118_57.jpg`, `0119_57об.jpg`, a
spread `0241(131об-132).jpg`). `verso scans` needs `pip install 'verso-core[scans]>=0.1.43' 'verso-ru>=0.1.43'`;
a phone's own format `'verso-core[heic]>=0.1.43'`, and `verso scans jpeg DIR` turns each HEIC frame into a JPEG in
place.

```bash
FR=/path/to/the/frames               # the дело's frames, as the project keeps them
SC=/tmp/mn1887                       # scratchpad, never the project tree nor $FR

# 1. Is the дело whole? --first/--last from the project's record of the дело. ALWAYS first.
verso scans check $FR --first 57 --last 92

# 2. Where do части 1/2/3 begin? The running header names the part; a BLANK strip is a part title page.
verso scans headers $FR --out $SC/headers

# 3. Cut ONE PART AT A TIME, so the crop drops the columns with no names. Folio ranges from step 2.
verso scans crops $FR --out $SC/c1 --verso-only --part 1 --from 58 --to 74
verso scans crops $FR --out $SC/c2 --verso-only --part 2 --from 75 --to 77
verso scans crops $FR --out $SC/c3 --verso-only --part 3 --from 78 --to 91
```

4. Read `$SC/c1/*.jpg` (then `c2`, `c3`) in order. For a record worth keeping, pull its facing recto **row-aligned**:

```bash
verso scans spread $FR --folio 64об --band 0.41 0.63 --out $SC/spread_64об.jpg
```

## Rules of the cut

- **`check` before anything else.** It catches a page never photographed and, with `--first/--last`, a leaf filed
  under the wrong year. A gap in FRAME numbers is no defect (the cover is frame 1); a missing folio SIDE is.
- **A дело with gaps is completed, not read around.** When the case is online whole (the project's record of the
  дело has the link), match the frames against the case's previews, download the missing originals and add them
  without deleting anything (the AGENTS.md проекта names the tools). An aggregator's OCR text is the fastest way to
  LOCATE a family in a case — search the surnames, then read every hit on the scan.
- **Verso only.** The spread is `об` (left) + the next leaf's recto (right). The `об` carries numbers, dates and the
  child + parents (ч. 1), the couple (ч. 2), the deceased (ч. 3). The recto carries godparents / sureties; in ч. 3 it
  carries cause of death, confessor and burial — **no names**, so do not read ч. 3 rectos.
- **Half pages, name columns only.** Halves overlap slightly so a record straddling the cut is whole in one. `--part`
  drops the счётъ and мѣсяцъ columns: same output size, bigger glyphs. ч. 1 keeps «Имена родившихся» beside the
  parents, ч. 3 keeps the age column, ч. 2 spans nearly the whole leaf.
- **`spread`, never two separate crops.** It takes the same y-band from both halves and stacks them: the row at a
  height on top is the same record as the row at that height below. Aligning by eye attributes another family's
  godparents.
- **Checking a DSL номер needs `--with-count`**: the счётъ column the presets drop is the only thing saying WHICH
  record a row is. Read the column HEADER first: ч. 1 runs two series side by side (boys | girls), so «№ 15» is in a
  year twice, and the DSL's `(number, Gender)` says which.
- **Always `--out` somewhere else.** The frame index counts every image in the directory: a crop written beside the
  frames renumbers everything after it. `spread`, `zoom` and `rows` write into the frames' directory unless `--out`
  names a file.
- **A pale hand, a sideways or slanted frame** — open `frames.md` (`--enhance`, EXIF, `--angle`).

## Reading

- **Two tiers, both obligatory** — two scales of crop, not two readers. The part crop LOCATES a record; then
  **re-crop at 4–5× every name that will enter the DSL**, not only the ones that change a conclusion. Verify every
  reading that changes a conclusion at 4–16× before writing it.
- **Read the year on the surnames the project's notes for the village name, AND on bare patronymics**: a род with
  street surnames is often written with none («Евлампій Агѣевъ безъ фамиліи»), and a surname written once in the
  plural covers every name of the list.
- **Look hardest where errors are**: sureties', fathers' and godparents' surnames, far more than a child's name. A
  surname the village's records do not hold is the first thing to re-crop: a misread surname is almost never another
  family of the parish. Two readers of one model agreeing is no check.
- **When the ink fits two names, ask the святцы**: `verso svyatcy near 1887-04-06 --gender F --like Пелагия` lists the
  names kept around that Julian day, likest first. It narrows the reading; the re-crop decides, and a name the
  святцы do not support is a reason to look again, not to change what the ink says.
- ⚠ **A reading of yours is not a finding.** A hand like this is misread at 9–12× as another surname of the same
  shape. Cut the window, show it, let the person who knows the hand read it.
- **A part boundary tears a spread**: sureties of the last marriages of ч. 2 would stand on the first leaf of ч. 3,
  where the title is — they do not exist; say so in the DSL.
- **An age in ч. 3 is a per-дело convention and can change between years** (a bare number meaning years in one year,
  months in another). Never carry it across a year unchecked; a child born and buried inside one book proves it.
- **A fraction is part of the age.** «2½», «17½», «4¾ мѣс» go into the DSL as written, with the sign ½ ¼ ¾
  (`age="2½"`, `groom_age="17½"`, `age="4¾ мес"`): the library reads them as the number they are. Rounding
  «17½» to `17`, or writing the fraction in `comment=` alone, loses it.
- **Cross-check the year against itself and what is read**: an age in a later year points at a birth to look for.

The second tier's window — a record's rows, then a 4–5× cut of it (`frames.md` has `scans.toml` and `--angle`):

```bash
verso scans rows $FR --part 1 --folio 47об 48об --out $SC/rows_47об.jpg   # where each record begins
verso scans zoom $FR --folio 47об --part 1 --row 3 8 --out $SC/z47об_3.jpg   # the 3rd of the page's 8
verso scans zoom $FR --folio 47об --box 0.18 0.44 0.60 0.97 --scale 9 --angle auto --out $SC/z47об_3.jpg
```

## When you need more

- **The frames' geometry** — a pale hand, a sideways or slanted frame, `scans.toml`, frames never renamed, a strip of
  one column across the дело: open `frames.md` beside this file.
- **Handing the reading to subagents, or giving a reader the village's people**: open `delegating.md`.
- **A book of the civil registry** (ЗАГС, from 1918): open `zags.md`.
- **Once the DSL is written and builds** (steps 1–3 below), open `after-reading.md` for the checks to ask and the
  record of the year's composition.

## After the reading

1. Write the DSL under `<village>/YYYY/` by the project's extraction rules (the AGENTS.md проекта names them per
   kind). With none, by the library's rules of a record: names as written; an unwritten patronymic is `None`, never
   recovered from another record; what another record tells (a father's patronymic, a maiden name) goes into that
   person's `comment=`; a doubt into `comment=` with «?» in the name; all of it `reviewed=False`.
2. `verso dsllint <village>/YYYY/*.py` — no error. It imports nothing: a file it passes may still not load.
3. `verso export-csv --village <village> --year YYYY` exits 0. A file that does not import fails here; every check
   after would skip it and say «OK — 0 findings».

## Limits

`verso scans` fetches nothing: getting frames on disk is the project's. It needs Pillow only —
`verso-core[scans]>=0.1.43`, `verso-core[heic]>=0.1.43` for a phone's format; without them the pure parts
(filenames, continuity, window arithmetic) still run.
