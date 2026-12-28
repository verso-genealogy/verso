# The scan tools

**English** · [Русский](scans.ru.md)

`verso scans` works on the frames of a scanned book already on disk — a directory of an album's images, as an
archive's reading room or a phone gave them. It verifies the album is whole, finds where the book's parts begin,
cuts the pages into crops that read, lines a spread's two pages up row for row, zooms one record, and finds where
each record of a leaf begins. It fetches nothing and writes no window into `scans.toml`: getting the frames onto disk
(a photo library, a cloud folder) and remembering windows are the review page's (Verso).

## Install

The tools need Pillow, the extra `scans` of verso-core; a phone's HEIC frames need pillow-heif as well, the extra
`heic`. Without them the pure parts (filenames, continuity, the windows' arithmetic) still import and run.

```bash
pip install 'verso-core[scans]'    # JPEG, PNG, TIFF
pip install 'verso-core[heic]'     # and HEIC
```

## Subcommands

`verso scans --help` lists them: the core's first, then each installed plugin's (`Plugin.scans`, [plugins](plugins.md)).
`DIR` is a directory of frames. Every window is given in fractions of the frame or the leaf (0..1), never in pixels:
the frames of one дело drift by a few pixels in size.

| Subcommand | Package | Writes | Exit |
|---|---|---|---|
| `strips ALBUM --box X0,Y0,X1,Y1 --out DIR [--frames FIRST-LAST] [--per 20] [--size 900]` | core | `strips_<first>-<last>.jpg`, each path printed | 0; 2 when there is no album or no frame |
| `quadrants IMAGE… --out DIR` | core | `<stem>_{tl,tr,bl,br}.png`, upscaled 3× | 0 |
| `descreen IMAGE [l,t,r,b\|-] [SCALE] [MODE] [ROT]` | core | `<dir of IMAGE>/crops/<stem>_<box>_<scale>_<mode>_<rot>.png`, its path and size printed | 0 |
| `jpeg DIR` | core | each HEIC of DIR as a JPEG of the same name, quality 92, turned upright; the HEIC removed | 1 when a frame was not written |
| `check DIR [--first N] [--last N]` | ru | a report: the leaves the album covers, a side absent or doubled, a leaf outside the inventory's range | 1 on any defect |
| `headers DIR --out OUT [--strip 0.17] [--rows 8] [--frames]` | ru | `headers_NN.jpg`, contact sheets of the running headers | 0 |
| `crops DIR --out OUT [--verso-only] [--part 1\|2\|3] [--from N] [--to N] [--with-count] [--x0] [--x1] [--scale] [--top 0.07] [--grey] [--enhance N] [--frames] [--form F]` | ru | `<frame:04d>_<leaf>_{a,b}.jpg`, half-page crops | 0 |
| `spread DIR --folio 120об [--band 0.07 0.56] [--scale 2.6] [--enhance N] [--out F]` | ru | `spread_<leaf>_<y0>-<y1>.jpg` in DIR: an об page's band over the facing recto's | 1 when the album has no leaf numbers, or no such page |
| `zoom DIR --folio F [--part] [--col] [--row N OF] [--box X0 Y0 X1 Y1] [--scale 6] [--top 0.17] [--pad 0.02] [--colour] [--enhance N] [--frames] [--tag a] [--out F] [--layout F] [--village DIR] [--album-title T] [--angle DEG|auto] [--form F]` | ru | `zoom_<leaf>_<tag>.jpg` in DIR: one record, grey and autocontrasted | 1 when there is no such page or the window does not read |
| `rows DIR --part N --folio F… [--x0] [--x1] [--count X0 X1] [--top] [--bottom] [--layout] [--village] [--album-title] [--out] [--angle DEG|auto] [--frames] [--form F]` | ru | `rows_<first>[-<last>]_<part>.jpg` in DIR: each leaf's marks and cuts drawn; the marks printed | 1 on a leaf that does not read, or no such page |
| `cards ALBUM OUT [--header B] [--table B] [--number B] [--leaf B] [--zoom IDX:x0:y0:x1:y1]` | ru | `NN.jpg`, `numbers.jpg`, `leaves.jpg` (or `zoom_NN.jpg`) of the 1917 farm-census cards | 1 when ALBUM holds no image |

An argument argparse cannot read exits 2, as every command of `verso` does.

A frame of verso-ru's albums is named `<frame>_<leaf>.jpg` — `0118_57.jpg`, `0119_57об.jpg`, a spread
`0241(131об-132).jpg` — and its pages are read by leaf. An album that still carries a phone's names (`IMG_0001.jpg`)
is read by position instead («кадр 12»), which verifies nothing; `--frames` asks for that numbering outright. A bare
number (`0001.jpg`) is read as a leaf. The archives' own names — `Ф.Р-1 оп.2 д.3 л.069об-070.jpg`,
`л.123об.-124.jpg` — are read by leaf where the album has no stanza; an album that has one is read as it always was,
by position, until it is marked, so the windows and turns on its «кадрN» stay where they are.

Every subcommand, the proofsheet and the review App take an album's pages from one calculation,
`verso.ru.scans.pages.album_pages`: the album's marking, else its frames' names, else their place.

## What is read from `scans.toml`

The album's stanza, `[album."<title>"]`, is read and never written:

| Key | What it does |
|---|---|
| `frames` | `"spread"`: a frame named by one leaf holds the facing side too — a frame standing up stays one page (`check`, `headers`, `crops`, `spread`, `zoom`, `rows`) |
| `single` | under `frames = "spread"`, the frames shot as one page, by the label their name gives (`["90об", "31аоб"]`; leading zeros, spaces and case do not matter): each stays one page, whatever its image — the word for a frame that lies on its side, and for a reader that sees only the names. Ignored outside `frames = "spread"` and under `--frames` |
| `top`, `bottom` | where the writing begins and ends, as fractions of the leaf (`zoom`, `rows`) |
| `rotate`, `rotate_frames` | the turn on top of the frame's own EXIF tag, for the album and per page |
| `scan_folio` | `[3001, "200"]`: the album's files are named by scan number, one side a scan in reading order, and scan 3001 is л. 200 — every page is relabelled by leaf (3002 is 200об) |
| `marking`, `checked`, `selective` | the album's marking: which pages each frame holds (below). Where there is one, the album's pages and turns are its, and `frames`, `single`, `rotate_frames` and `scan_folio` are passed over |
| `enhance` | the push a faded hand needs (`zoom`, when no `--enhance` is given) |
| `form` | the book's printed form, when it is not the usual one the column presets were measured on (`1838`): `"pre1838"` — a book printed before the Synod's form of 1838, the whole row on one page, the day written out at the head of the names column, ч. 1 with a narrow column of the christening day (`--col baptism`) and ч. 2 with the sureties on the same page. `crops --part`, `zoom --col`, `rows` and a proofsheet's `column` crop cut by its presets; `--form` overrides it; a word that is no form is refused with the forms there are |
| `village` | in an album's own copy, the directory whose `scans.toml` is the durable one: `enhance` and `form` are asked there too |

Every other key — the windows (`[[album."…".box]]`), the columns, the look's other keys, the source — is passed over.

### An album's marking

The review App marks an album — which pages each frame holds — and writes the marking into its stanza, one line a
frame, in the album's order, keyed by the frame's file name and size (`verso.core.scans.marking`):

```toml
[album."Маниловка 1900"]
checked = true
marking = [
  { file = "IMG_0001.jpg", size = 2480133, kind = "none", pages = [] },
  { file = "IMG_0002.jpg", size = 2511020, anchor = "8", pages = ["7об", "8"] },
  { file = "IMG_0003.jpg", size = 2500111, pages = ["8об", "9"] },
  { file = "IMG_0004.jpg", size = 2493310, kind = "repeat", pages = [] },
  { file = "IMG_0005.jpg", size = 2490087, kind = "page", manual = ["88об"], turn = 180, pages = ["88об"] },
  { file = "IMG_0006.jpg", size = 2470001 },
]
```

| Key | What it is |
|---|---|
| `file`, `size` | the frame: its file's name, and its size in bytes — another size says the file was replaced since |
| `kind` | `spread` (two pages), `page` (one), `none` (not a leaf: a cover, a blank, an inventory) or `repeat` (a second shot of the frame `of` names, else of the one before: not counted); absent, the frame's shape decides |
| `anchor` | the leaf the count starts from: on a spread the number in the corner of its right page (`"8"` makes it 7об \| 8), on a page its leaf and side (`"8об"`) |
| `manual` | the frame's pages typed outright, uncounted: a reverse binding |
| `of` | a repeat's frame, by its file |
| `turn` | degrees counter-clockwise on top of the file's tag; it replaces `rotate` for this frame |
| `pages` | the pages the count gave the frame, left to right — what every reader takes. A frame with none is not marked yet and is read by its place, «кадрN» |
| `checked`, `selective` | a person said the marking is right; frames were shot here and there, so a jump between anchors is expected |

A frame on disk the marking does not list is read by its place, after the listed ones; `check` names it, and a
listed frame that is gone, replaced, or holds a page another frame holds fails it. A value that does not read is
dropped and named (`marking.problems`), never guessed.
`check`, `headers`, `crops` and `spread` read the album directory's own `scans.toml`, and its only album: they take
no flag that names another file or a title. `zoom` and `rows` read the one `--layout` names, else the album's own,
else `--village`'s; the title is `--album-title` (exact, or the one album whose title contains it), else the file's
only album. Under `frames = "spread"` a window's fractions are of the leaf — the half of the frame it lies on, cut
0.75% of the frame's width past the middle — in every subcommand. A page of a spread is shown wider, 5.5% of the
frame's width past the middle, because a gutter is seldom at the middle: `headers`, `spread`, a proofsheet's page and
spread band, and a `crops` window whose edge is the leaf's (exactly 0 or 1) show the strip of the facing leaf by the
gutter. The fractions do not move with it: the strip lies below 0 on a right-hand page and above 1 on a left-hand
one, and a window may run up to 0.1 past the leaf across — on a right-hand page `--box -0.08 0.2 0.5 0.4`; where
there is no strip it takes paper white. `--frames` reads frames by position and leaves them whole. `check` expects such an album's sides
from its first to its last: the recto before the first spread's left leaf and the verso after the last spread's
right leaf are the neighbouring albums'. A `scans.toml` that does not read as TOML is refused in a line, exit 2.

The windows are the review page's: Verso writes them, and `verso-scans` (the App's) remembers one with
`zoom --record --remember` or a leaf's at once with `windows`. `verso scans rows` finds the marks and draws them; it
writes nothing.

A window's `box` is in fractions of its page's leaf: the frame turned as the album says, a spread cut to the page's
half. One with `on = "frame"` is in fractions of the whole frame as shot — its orientation tag applied, the album's turn
not —: so Verso keeps a window drawn on a whole frame of a spread or of a turned album, and any over both pages of a
spread, filed under the page it begins on. A proofsheet cuts it from the whole frame, and marks it on its page where it
lies there.

A leaf photographed at a slant takes `--angle DEG|auto` (degrees counter-clockwise, within ±45; `auto` measures
the lines). `rows` turns the page level before it reads the rows: the leaf, `--x0`/`--x1`, `--top`/`--bottom` and
`--count` are measured on the page as it lies and carried to the turned page around their middle, and the ruler is
drawn on it, so its marks and cuts are the turned page's fractions. `zoom` carries its window, named on the page as
it lies, to the turned page and cuts it level; the line it writes says the turn. Without `--angle` nothing turns.

## Proofsheets

`verso scans proofsheet` puts questions about readings to the owner: a spec (`proofsheet-v1`, TOML) lists the questions
and the records they are about; `build` cuts the crops from the albums' remembered windows and writes one static page,
light or dark as the system is; the owner's answers, copied from the page, are read back into `answers.toml`. Nothing is
applied by the tool: the answers are for whoever edits the records next
([the skill](../plugins/verso-reading/README.md) `verso-reading:proofsheet`).

```bash
verso scans proofsheet check SPEC [--frames ROOT] [--village DIR] [--records DIR] [--export-hint T] [--remember-hint T] [--structure]
verso scans proofsheet build SPEC --frames ROOT [--village DIR] [--records DIR] [--export-hint T] [--remember-hint T] [--out DIR]
verso scans proofsheet answers SPEC [--from FILE] [--close NOTE] [--show]
```

| Command | Does | Exit |
|---|---|---|
| `check` | the spec against the records and the frames: C1–C9 refuse, W1–W4 warn; `--structure` checks the spec's shape alone | 0 clean, 1 refusals, 2 unusable input |
| `build` | `index.html`, the crops under `crops/`, `contact-N.jpg` sheets for the session to look at, `manifest.txt`, a `.proofsheet-build` marker | the same |
| `answers` | the owner's block (a file, or standard input) into `answers.toml` beside the spec; `--show` lists the answers, `--close` marks them applied | the same |

### The spec

A spec is a TOML file: `schema`, `id`, `rev`, `title`, `date` (a string), `intro`, `outro`, `[source]`, `[[note]]` and at
least one `[[question]]` of kind `reading`, `fold`, `value` or `free`, with its facts, options (or parts), crops and
`more` blocks. A crop is a `record` (the record's remembered windows), a `box`, a `spread`, a `column` or a `page` with
`marks`. A complete example:

```toml
schema = "proofsheet-v1"
id = "toy-1900-godparents"
rev = 1
title = "Хлестаковка 1900: восприемники № м5 и свод"
date = "2026-12-08"                  # a string: a bare TOML date is C1
intro = """Ничего не менялось: ни DSL, ни свод. Кропы — по окнам из `scans.toml`."""
outro = "Ответы можно и просто написать в чат."

[source]
album = "Хлестаковка 1900"           # default for crops naming no album and no record
case = "755-473-169"                 # the дело, shown in the header

[[note]]
title = "Где запись"
text = "№ м5 начат на кадре 7 и **продолжен** на кадре 8."
[[note.crop]]
kind = "page"
folio = "кадр7"
caption = "кадр 7 целиком"
collapsed = true                     # a whole leaf is folded behind its caption
marks = [{ record = "r1:Хлестаковка/755-473-169/1900/birth/m5", role = "current" }]

[[question]]
id = "q1"
kind = "reading"
title = "№ м5: имя младенца"
pro = "Вторая буква — «и», как строкой выше."
con = "Перо смазано."
ask = "Какое чтение записать?"
[[question.fact]]
label = "Сейчас в DSL"
role = "current"
quote = ["r1:Хлестаковка/755-473-169/1900/birth/m5"]
roles = ["child"]
[[question.fact]]
label = "Предлагается"
role = "proposed"
text = "**другое** чтение"
[[question.crop]]
kind = "record"
record = "r1:Хлестаковка/755-473-169/1900/birth/m5"   # two windows → two images
scale = "reading"
role = "proposed"
caption = "№ м5"
[[question.option]]
key = "a"
text = "как предлагается"
recommended = true
[[question.option]]
key = "b"
text = "как сейчас"

[[question]]
id = "q2"
kind = "fold"
title = "Отцы № м2 и № м8 — один человек?"
none_found = true                    # nothing against was found: said on the page, not left out
pro = "Имя, отчество, звание и село совпадают."
ask = "Сводить?"
[[question.fact]]
label = "Записи"
quote = ["r1:Хлестаковка/755-473-169/1900/birth/m2", "r1:Хлестаковка/755-473-169/1900/birth/m8"]
roles = ["father"]
[[question.part]]
key = "a"
text = "№ м2 и № м8"                 # a fold's options default to yes/no
[[question.crop]]
kind = "record"
record = "r1:Хлестаковка/755-473-169/1900/birth/m2"
caption = "№ м2"
group = "pair"
[[question.crop]]
kind = "record"
record = "r1:Хлестаковка/755-473-169/1900/birth/m8"
caption = "№ м8"
group = "pair"
[[question.more]]
summary = "Для сравнения — кадр 9 целиком"
text = "Соседние записи того же месяца."
[[question.more.crop]]
kind = "page"
folio = "кадр9"
caption = "кадр 9"
```

A crop with no remembered window and no `row` or `box` is refused; a `row = [N, M]` is a guess the page marks as such.
A crop with `collapsed = true` is folded behind its caption, alone or within its `group`; a whole leaf (`page`) is
collapsed, and crops to compare share a `group`.

`check` prints one line a finding, its code first (`C5 q2.crop[1]: …`), refusals before warnings. A C1 in the spec's
structure ends the check after the parse: C8, C9, the records and the frames are not checked. Past the parse every crop
is checked, and a crop reports its first refusal (and C7 beside it).

| Code | When |
|---|---|
| C1 | the spec's structure, or a crop's value: a key unknown, missing or of the wrong type or value; two keys that exclude each other; a question id or an option key used twice; no question; a question with nothing to answer with |
| C2 | an `r1` id is not in the records export |
| C3 | no album named, or none found for the record's year (or the record has no year); the album unknown or ambiguous; its stanza's `form` none a `column` crop knows |
| C4 | the album has no frames directory or more than one; its frames lack the leaf, or the leaf facing a `spread`'s |
| C5 | nothing to cut: a `record` crop names no record, or has no remembered window and no `row` (a `box` crop names its window outright); a `row` for a record whose leaf is not known and no `folio`; a `piece` beyond the number of the record's windows; a `spread` with no `band` and no window; a `page` mark whose record has no window on that leaf |
| C6 | a guessed `row` at the reading scale (a `zoom` of 4 or more, or no `zoom` and `scale = "reading"`) without `guess_ok = true` |
| C7 | a crop with a `role` in a `reading` question at `scale = "overview"` and no `zoom` (a `page` aside) |
| C8 | a `reading` question without a fact of `role = "current"`, or without one of `role = "proposed"` |
| C9 | a question other than `free` without `pro`, or with neither `con` nor `none_found = true` |
| W1 | a guessed `row` below the reading scale: check it on the contact sheet |
| W2 | an album taken by the year alone: no title or frames directory carries the record's case |
| W3 | no frames root (`--frames`) to check the leaves against |
| W4 | a hint template (`--export-hint`, `--remember-hint`) that does not fill |

Prose fields take `**bold**` and `` `code` `` and nothing else. Any edit of a spec changes its hash; raise `rev` when a
question the owner may have answered changes.

### The answers block

The page's «Copy answers» button puts a block on the clipboard: a header line, a `copied` line, and a line
`target: value` per question (`q1`) or part (`q2.a`), where the value is an option key, `—` (unanswered), `clear` (withdrawn),
or the owner's own word as `own="…"` (a key may precede it).

```text
proofsheet-v1 toy-1900-godparents 1 3f9a2c41b0d7
copied 2026-12-08T14:03:00+03:00
q1: a
q2.a: no own="только если в 1911 г."
```

`answers` finds the header in the pasted text (a Markdown fence and the chat's curled quotes are tolerated), refuses a block of
another `id`, `rev` or hash, an unknown target or key, and keeps the owner's words as they were written. A block is the page's
whole state: it replaces the answers of the same hash. When the spec has changed since, the old answers move to
`[previous."r<rev>-<hash>"]` and are never shown as answers to the new questions.

### The look

The sheet looks as the review page does: its colours, its fonts (Onest, JetBrains Mono), a card a question, the arguments for
and against side by side. It follows the system's light or dark theme; the scans keep their own colours in both, and paper is
always light. What the record says now is red and what is proposed is green, in the facts and in a crop's frame, and the
crop's caption says it in a word as well. The fonts are inside `index.html`, about 75 KB of it: the page still asks nobody for anything.

### The pre-reform letters

While a free answer is being typed, a tile under it offers the letters a modern keyboard has not, as the review page's does:

| Letter | Mac | Elsewhere |
|---|---|---|
| ѣ | ⌥е | Alt+е |
| і | ⌥и | Alt+и |
| ѳ | ⌥ф | Alt+ф |
| ѯ | ⌥к | Alt+к |
| ѵ | a click | a click |

A click types a letter at the caret and leaves the focus in the field; the keys work by their place, in any layout. With Shift
it is the capital; on a touch screen the tile's ⇧ makes the next letter one. The sheet's records decide whether it has the
tile: a sheet whose every quote, crop and mark names a record of 1922 or later has none; any other has it.

### Files

| File | Where | Holds |
|---|---|---|
| `spec.toml` | `<village>/proofsheets/<id>/` | the questions |
| `answers.toml` | beside it | the answers, the hash they answer, `[closed]` once applied |
| `index.html`, `crops/`, `contact-N.jpg`, `manifest.txt` | `--out` | a build; crops are rebuilt from the spec, never kept in git |

`--out` defaults to `~/.cache/verso/proofsheets/<village>/<id>-r<rev>/`. It is cleared on a rebuild only when it is
empty or holds an earlier build's marker.

## Proposals in the card

A proofsheet asks on a page of its own. A reading offered in place of one a record holds can also stand beside the field
it is about, in the review page's card: the file `<village>/proofsheets/<id>/proposals.toml` lists such offers, the owner
takes one (an ordinary edit of the record) or keeps what is written, and a refusal is remembered in
`<village>/proofsheets/kept.toml`, so it is never asked again. A folder may hold a proofsheet's `spec.toml`, proposals, or both.

```toml
schema = "proposals-v1"
id = "births-1900-reread"               # the folder's name
source = "births of 1900, read again"   # where the readings come from
# closed = "2027-01-10"                 # an ISO date, a string: nothing of the file is shown any more

[[proposal]]
id = "m2-godparent"
record = "r1:Хлестаковка/755-473-169/1900/birth/m2"
who = { given = "Никифоръ", patronymic = "Андреевъ", surname = "Образцовъ" }
why = "The fourth letter has the loop of «в» as in № 5."
  [[proposal.set]]
  path = "godparent/1/surname.original"
  was = "Образцовъ"                     # as the record has it now; "" where nothing is written
  value = "Образовъ"                    # or clear = true: offers to empty the field
  or = ["Образковъ"]                    # up to three other readings of a text field, shown as words
  [proposal.comment]                    # a comment the new reading may make needless
  path = "godparent/1/comment"
  was = "the surname is unclear"
```

- A proposal is about one record and one person of it, or about the record's own fields; its fields are decided together.
- A path is the review page's own ([the interface's schema](records-json.md#the-interfaces-schema)): `birth.day`,
  `father/patronymic.original`, `godparent/2/given.original`, `members/3/age`, `members/3/person/given.original`. Every
  value is a string, a number and an age too.
- `who` is whom the proposal is about, as the record writes them. A numbered place (a godparent, a household's member)
  needs it: when the numbers shift, the proposal follows its person. `check ID --who` writes it from the record.
- What a record's id and place are made of — a number, a sex, a shelfmark, a year, a leaf —, who is whose in a household
  and a flag are never proposed: ask those on a proofsheet. A reason is up to 1000 characters, a value up to 2000.

A proposal's state is computed from the record each time, never stored: it waits while a field holds `was` and the value
was not refused; it is taken once the fields hold what was offered; kept once refused; changed otherwise, or with no one
to ask about when the record or the person is gone. So a reading corrected by hand closes its proposal by itself.

```bash
verso proposals check  --village DIR [ID …] [--who] [--records DIR]
verso proposals status --village DIR [--records DIR]
verso proposals export --village DIR [--out FILE]
```

| Command | Does | Exit |
|---|---|---|
| `check` | every file's format; with `ID`, that folder's proposals against the records too: a wrong `was` or `who`, nothing new, asked twice or refused before is an error, a name the names base does not know a warning; a closed file's are not held to the records | 0 clean, 1 errors, 2 unusable input |
| `status` | counts how the open files' proposals stand, and names those changed otherwise or with no one to ask about | the same |
| `export` | the open files' proposals and the refusals as JSON, for a server | the same |

A refusal is a row of `kept.toml`: the record, who stood there, the field, the value refused (or `clear = true`), which
proposal asked and when. It holds to the record, the field and the value, whatever file offers them again.

```toml
schema = "kept-v1"

[[kept]]
record = "r1:Хлестаковка/755-473-169/1900/birth/m2"
who = { given = "Никифоръ", patronymic = "Андреевъ", surname = "Образцовъ" }
path = "godparent/1/surname.original"
value = "Образовъ"
from = "births-1900-reread/m2-godparent"
at = "2027-01-05"
```

`gone = true` on a row of either file says that its record is no more: it stays as history, and is neither checked
against the records nor exported. The export is `{"schema": "proposals-v1", "village", "proposals", "kept"}`: a proposal's
`id` is `<folder>/<id>`, its `sets` are the fields (`path`, `was`, `value`, `or`), a `value` of `null` empties the field.

`check` with an `ID` and `status` read the village's records export (`verso export-records`), and refuse one the DSL has
since moved from. `verso r1-move` carries a record's proposals and refusals to its corrected id.

## In Python

The modules' `__all__` is public ([compatibility](compatibility.md)):

| Module | What it gives |
|---|---|
| `verso.core.scans.image` | `open_upright`, `turn_upright`, `cut_half`, `show_half`, `Shown`, `upright_size`, `turned_frame_size`, `image_names`, `heic_to_jpeg`, `convert_heic_frames`, `heic_clashes`, `pil`; `IMAGE_SUFFIXES`, `HEIC_SUFFIXES` |
| `verso.core.scans.window` | `Box`, a window in fractions; `FULL_WIDTH`, `SPILL`, `within` |
| `verso.core.scans.level` | `turn`, `turned_size`, `level_crop`, `line_angle`, `slant`, `carry`; `STRAIGHT`, `MAX_ANGLE` |
| `verso.core.scans.look` | `Look`, `legible`, `coloured_ink`; `PLAIN`, `INKS`, `MAX_ENHANCE` |
| `verso.core.scans.stanza` | `Stanza`, `Stanzas`, `StanzaError`, `for_album`, `rotation`, `enhance_for`, `form_for`, `RecordWindow`, `normalize_record`, `same_album`, `MAX_ANGLE`, `ON_FRAME` |
| `verso.core.scans.marking` | `Marking`, `MarkedFrame`, `Problem`, `read`, `problems`, `render`, `render_frame`, `label`, `same_file`; `KINDS`, `KEYS`, `TURNS` |
| `verso.core.scans.sheets` | `contact_sheet`, `strips_sheet`, `fit_width`, `grid_sheets` |
| `verso.ru.scans.folio` | `Page`, `parse_album`, `parse_frame`, `frame_pages`, `check_album`, `check_pages`, `format_report`, `expand_spreads`, `renumber_scans`; `FRAME_PREFIX`, `VERSO_SUFFIX` |
| `verso.ru.scans.pages` | `album_pages` — an album's pages, for every reader of it; `count` — each frame's pages from the marking's anchors; `marked` — the count written into the marking; `bare_numbers`; `AlbumPages`, `Frame`, `Counted`, `AlbumStanza` |
| `verso.ru.scans.zoom` | `COLUMNS`, `FORMS`, `DEFAULT_FORM`, `DEFAULT_TOP`, `columns_of`, `column_window`, `row_band`, `resolve` |
| `verso.ru.scans.rows` | `detect`, `count_window`, `ruler`, `sheet`, `parse_keys`, `pair`, `cuts_from` |
| `verso.ru.scans.album` | `read_album`, `load_pages`, `open_page`, `show_page`, `page_size`, `find`, `page_named`, `where`, `titled`, `note_frame_mode`, `album_of`, `spread_frames` |
| `verso.ru.scans.cutting` | `window_image`, `band_image` — the pixels of a zoom window and of a spread band, which a proofsheet's crops cut too |
| a subcommand's module, `verso.core.scans.cli.<sub>`, `verso.ru.scans.cli.<sub>` | `HELP`, `add_arguments`, `run` (`Plugin.scans`); `verso.ru.scans.cli.rows` also `leaf`, `report`; `verso.ru.scans.cli.zoom` also `locate`, `cut`, `Target` — the page found, then a window cut from it, which a caller may hand its own window and turn |
| `verso.ru.scans.cli` | `add_frames_flag`, `add_enhance_flag`, `add_angle_flag`, `add_form_flag`, `form_of` |
| `verso.core.scans.cli` | `main`, `verso scans` itself |

Nothing else of these modules is public — a value of a type they do not list (`Rows`) is read by its
attributes, not imported.
