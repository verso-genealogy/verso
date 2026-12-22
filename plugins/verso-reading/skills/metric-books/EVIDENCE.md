# metric-books — why the rules hold

The skill's rules stand on their own; this file is the evidence behind them, for a reader who wants it. Nothing here
is an instruction the skill does not already give.

## The cut

- **`check` first.** A SELECTIVE set (80 frames for 288 sides) and a gappy one (27 sides absent) were both found the
  expensive way, after a hundred crops had been read. One album held a лист of another year, found only after the year
  had been read once.
- **A дело with gaps.** One set held 64 of the case's 92 scans, its filenames shifted against the scan numbers
  (`317.jpeg` was scan 315); the missing 28 held a birth, two weddings and a burial of the family being swept.
- **Whole pages** at a readable scale exceed what the viewer shows and are downscaled again; halves are not.
- **`--with-count`.** Taking the female series of ч. 1 for the male one is how a correct attribution got reported as
  an error.
- **`--enhance 1.7`.** Plain autocontrast left one book guessable but not readable; 1.7 clips the histogram at both
  ends and pushes contrast and edges, and the surnames came out plain.
- **EXIF.** A tagged frame opened without the tag applied has every fractional window cut against the wrong axis — a
  `--part 3` crop slicing across the columns. On one set of phone albums the tag was wrong on most spreads and right
  on the odd single page. Applying pillow-heif's orientation again would have put four years of one village's albums
  upside down.
- **`--angle`.** On a leaf turned 2° `rows` found one mark too many as the page lay (the slanted rules broke into a
  mark of their own) and the right ones turned. A window cut straight around a slanted record is how a godparent gets
  read off the wrong row.
- **`spread`.** Aligning the recto band by eye is the most repeated error of a reading session: crop 3 % too low and
  you attribute another family's godparents.

## Reading

- **Two tiers.** On a 1.8× full-width sweep of 1887 «дочь **Платонида**» read as «дочь Пелагія», and the phantom
  contradiction with a birth three weeks earlier cost more than the crops did. A single letter decided between two
  surnames for two years of records.
- **Святцы.** In one corpus 78 % of births have a saint's day of the child's name within ±7 days of the christening,
  against 24 % for a random day. Платонида is kept on 6 April and nowhere else.
- **A reading is not a finding.** Twice in one session a model read this kind of hand wrong at 9–12× — one surname for
  another of the same shape — and built a conclusion on it; each retraction cost more than the crop did.

## Where the errors are

Counting every error, flagged or not, over twelve strong runs of six models on the reading benchmark: a surety's
surname was wrong or blank in 56 % of the cases, a father's in 47 %, a godparent's in 37 %, a child's name in 4 %. One
bad source held 15 % of the fields and 46 % of the errors; no measure of the crop (pixels, sharpness, contrast) told a
hard record from an easy one inside a source. Nine in ten misread surnames are surnames the parish does not have. Half
of the misreadings two readers of one model share are the same wrong word; a reader of another vendor shares far
fewer. As a second reader (a name it read otherwise becomes flagged) one took Fable 5.2 at high from 3.5 to 0.9
silent errors per 100 names and Opus 5.5 at high from 6.8 to 2.6, where a model's own second run took them to 2.8 and 4.1
— computed on answers already collected; no tool runs such a second reader yet. None of the advice drawn from this
analysis was itself measured as an instruction.

## The people of the nearest years

Through the API, a record per request with the list in its brief, two runs each: Opus 5.5 at high's errors in all fell by
a quarter (21.4 to 15.7 per 100 names), its silent errors only within noise (7.3 to 6.3); a reader of another vendor's
fell by half (10.7 to 5.7), silent from 3.6 to 2.1 — four fifths of that on screen photographs (9.3 to 1.0 per 100
names there). Surnames gained most per name. A bare list of the parish's surnames moved silent errors not at all.

## Subagents and models

Opus 5.6 at effort medium, about ten records per agent, parallel reads. Through the API, on 167 records in two runs, it
left 1.5 silent errors per 100 names against 7.3 for Opus 5.5 at high, at half the API price; low read as well, high
and xhigh left no fewer (xhigh made fewer errors in all, on one run). On 72 records of one village that entered the
project later, read at high only, 6.1 fell to 3.6 [−4.2; −1.1], one run each: short of the halving set beforehand as
confirmation, so it is not ruled out that the model had seen some of the older records. Opus 5.5 at medium left 8.9 (one
run), more than at high: medium is for 5.6 alone. As a subagent, on 30 records in two runs, it left 1.5 and 0.8,
against 4.6 to 6.1 over five setups of Opus 5.5 at high.

On the DSL route (`dsl-writer` on ready crops, the same 30 records, two runs at each effort) Opus 5.6 made no silent
errors in either run at medium and one in two runs at high, of 261 name fields a run (the child's patronymic the library
derives from the father, in 10 of the 11 births, is not counted); medium cost 29 % less at list price. The records were
easy for it: a difference on harder pages could have gone unseen. Opus 5.5 at high left eight on them in one run,
batched differently (266 fields); at medium it is not measured on this route.

The older models: Fable 5.2 at high left 4.0 silent errors per 100 names against 7.3 for Opus 5.5 at high (two runs
each, 3.3 fewer [−4.9; −2.0]), with as many flags (22.5 % against 24.7 %), at 1.75× the price — through the API, a
record per request, not as a subagent and not on the DSL route; for Opus 5.5 a subagent read as well as the API (on 30 records), for Fable nobody has checked.
