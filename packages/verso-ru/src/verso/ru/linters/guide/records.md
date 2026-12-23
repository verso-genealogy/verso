# DSL linter rules — what every kind of record shares: ages, days, retractions, ids, the reviewed flag, places, one line a call, the facade's imports

Part of the linters' guide ([`../CLAUDE.md`](../CLAUDE.md): what a finding is, and the index of every
check).

## `ages` — AGE001

Beyond malformed age literals, AGE001 flags an age that PARSES but spells a whole number
of years as a string — `age="1 год"`, `"5 лет"`, or a quoted bare number `age="70"` —
where the integer is meant. `split_age()` returns the same (Лет, Мес, Нед, Дней) tuple
for `1` and `"1 год"`, so the integer costs nothing. (The death doc's `Умерший:` line once
doubled the unit of such a string, «1 год лет»; it renders the age through `format_age` now.)

Idioms (`"полгода"`, `"полтора года"` — they carry a MONTHS component), sub-year units and
compound ages are never flagged. Carries a `replace_kwarg` quick fix.

AGE002 is an age `split_age()` cannot read. Where only its fractions keep it from being read
(«20 ¾», «20 1/2», «1/2»), the variant `fraction` names the age to write («20¾», «20½», «½»):
`joined_fractions`.

## `day_without_month` — DWM001

A record writes a day — of the birth, the christening, the death, the burial, the wedding, the divorce — and
nothing gives the day its month: it stands in no month section and writes no `b_month=`/`k_month=`/`d_month=`/
`w_month=` of its own. Every reader downstream then says «the 25th, month not written».

It is a contradiction, not an omission: the book that wrote the day wrote its month, at the head of the leaf's
month column or on an earlier leaf when a month runs on. The shape behind it is a `page()` opened for a new leaf
without its month section — the reader carried the records over and left the month on the last leaf. Its first
corpus run found such records in two years of one parish, each under a month its scans show (at the head of the
leaf in one book; in the other a month heading only where the month changes, and a line of the month's total
closing it), and one more elsewhere.

The month is resolved as the DSL resolves it: a section fills a month only where the record writes none, and
reaches a record through any `page()` or `book()` between them. A section whose month the check cannot read as `Month.X` is
taken to give one. **A section of `None` is a declaration** — `marriage_month(None, …)`: the reader looked and the
book has no month (one book heads its marriages with two years at once and writes the day alone) — and is
quiet. So is a day of `0` (an empty column), a record bound to a name, whose section the check does not follow, and
a record that spreads `**kwargs`, which may carry its month.

On records JSON it is class `source`: a section of `None` leaves no trace in the export (a section of a month is
kept in `written.context`), so a record in a section of `None` reads as a record in none, and only the source tells the declaration from the slip.

Advisory: each finding is set right against its scan, not by a fix. It becomes hard once the corpus reaches zero.

## `unmapped_location` — ULC001

Warning: residence / census member origin/destination not among the corpus's places
(`corpus/places.toml`, `verso.core.places`); the message says so in Russian since 0.1.0.

## `single_line_calls` — and the auto-fixes

Every `person(...)` on one line, plus "use the constant, not the string literal" and
"this kwarg repeats RecordDefaults". The multi-line half is the one DSL finding whose
repair contains no judgement at all — an editor wraps a dozen calls at once and the fix is
whitespace — so it is the one the linter can apply itself:

    python3 dsllint.py --fix [--dry-run] <files>      # or: verso dsllint --fix [--dry-run] <files>

`packages/verso-ru/src/verso/ru/linters/fixes.py` joins the wrapped lines, tightens the brackets and drops the magic
trailing comma, then **rewrites only if the file re-parses to an identical AST**. That is
the whole safety argument: whitespace inside a call carries no meaning, so an unchanged
tree means an unchanged record, and any join that would change one is discarded instead.
A call carrying a `#` comment is skipped and reported — joining would swallow the rest of
the line, and comments are not in the AST, so the comparison could not catch it.

The second rule `--fix` applies is AGE002 `fraction` (`fix_fractions`): an age whose fractions alone keep it
from being read («20 ¾», «20 1/2», «1/2») is written as it is read («20¾», «20½», «½»), and the file is
rewritten only if it re-parses to the same tree but for those string constants. The age is the one
`joined_fractions` reads — no judgement left in it.

The constant/redundant-kwarg halves keep their `replace_kwarg` / `remove_kwarg` fix dicts
for the IDE extensions; `--fix` deliberately does not apply those, because choosing a
constant is a judgement the extensions surface to a human. Verso's save does apply the
constant fix (`bookdefaults.replaceable`) — to the one record saved, where
the human typed the words and pressed «Сохранить» — and names the replacement in its
reply. That fix carries `kwarg` (the field), as the removal fixes do; the other
`replace_kwarg` fixes (AGE001, `genders`, `relationship_ref`) are never applied.

## `reviewed_redundancy` — RVR001

A `reviewed=` restating the value it would already inherit. Three levels resolve
innermost-first — the record → `page(…)` → its record set (`name_list_records`,
`census_records`, `birth_records`, `marriage_records`, `death_records`, `divorce_records`;
default `True`) —
so an inner flag is redundant exactly when the value it would otherwise inherit is the
same, and deleting it is a true no-op. Both `True` and `False` are flagged: holding a лист
twice is as repeatable as releasing one twice.

**Every record type participates** since births, marriages and deaths
began defaulting to `None` like the rest (`packages/verso-ru/src/verso/ru/dsl/records/reviewed.py`) and their record
sets (`birth_records`, …) took a file-level `reviewed=`. Before that they defaulted to
`True`, `page(reviewed=…)` never reached them, and removing an explicit flag there would
silently have flipped `False` to `True` — so the check refused to look at them. Widening it
found nothing in the corpus. Removing a redundant flag never moves a ratchet line: the
fingerprint leaves `reviewed=` out (`packages/verso-core/src/verso/core/ratchet.py`). Divorces joined
when `divorce()` and `divorce_records()` took the flag.

Advisory despite the fix being mechanical, because of WHEN it fires: a лист is released by
adding `page(…, reviewed=True)` on top of entries already released one by one, so every
finding appears in the middle of a sweep, in a file someone is still editing. Gating would
fail CI on the very commit that closes a лист. Carries a `remove_kwarg` fix for the IDE
extensions; `--fix` does not apply it (see `single_line_calls` above for why that bar is
an identical-AST comparison, which a kwarg removal cannot meet — RVR001's guarantee is
semantic, not syntactic).

First run: a few findings, all in one file, removed in the same commit that added the
check. `verso generate-tf` produced a byte-identical tree afterwards, which is the
guarantee stated rather than assumed.

## `dsl_imports` — IMP001

A DSL file imports the DSL's facade and nothing else (DSL v1): `verso.ru.dsl`, its
catalogs `verso.ru.dsl.statuses` / `.causes_of_death` / `.marital_status`, and the corpus's
own `corpus.statuses`. Any other import — `geni.*` (DSL v0, whose alias is gone), `calendar`
(`Month` comes from the facade, the same object), `os`, `__future__`, a module of the library
— is «импорт не из фасада DSL: <модуль>», and «— verso upgrade-dsl <файл>» after it for
`geni.*` and `calendar`, the imports the codemod rewrites (the rest it refuses, or keeps an
`os` the file uses). The facade is the DSL's contract (`verso dsl-surface`); a file reaching
past it ties itself to the library's insides, which move. **Hard from birth**: the codemod
left every file on the facade, so a new finding fails CI. No `--fix` — `verso upgrade-dsl` is
the fix for a v0 import, and it checks the ratchet's prints; any other is taken out by hand.

## `retractions` — RET001–RET004

An age retraction that names no age. `member(source_age_error=)` /
`member(previous_age_error=)` / `death(source_age_error=)` withdraw an age — the facts
layer stops believing it and the translator derives no birth from it — and
`death(namesake=)` says a burial age is right but belongs to a second child of that name.
On a record that states no such age each of them is a slip (the wrong line, the wrong
kwarg, a figure never transcribed):

- **RET001**: `previous_age_error=` with no `previous_age=` and no «прошлая РС:» marker.
- **RET002**: `source_age_error=` / `namesake=` on a record with no age (a roll line dated
  by a typed `birth_year=`/`birth_day=` counts as stating one).
- **RET003**: both retractions on one roll line — the whole-line one already covers it.
- **RET004**: `birth(source_age_error=)` with neither `father_age=` nor `mother_age=` stated — it
  withdraws the parents' ages, and the birth states none.

Hard from birth (0 findings on the whole corpus).

## `repeats` — REP001–REP004

A record's id (rule r1) is its book, its sex and its number; a book that gives a number twice cites each repeat by
the tag it states (`tag=`), else by its count (`~2`), which moves when a record is put in before it — and with it the
Terraform address keyed by the id. On only where the village says `[records] r1_tags = true` (village.toml), which
`verso r1-rekey --write` sets after it has written every tag and every godparent's sex: so the check starts at zero
and a village not yet rekeyed is quiet. A village keyed by its records' ids (`[geni] addresses = "r1"`) the command
refuses: there the new record of a number states its tag by hand, wherever in the file it stands.

- **REP001**: a group (one book, one sex, one number; the records with no number a group of their own) holds more
  than one record without a tag — said at the second and after. The sets of one book share one numbering: a set's
  own tag names the set, not its records. **The message asks the new record for the tag**: a record put in untagged
  before the first of a group takes the first's id, and the record that held it is counted `~2` — the finding is at
  the old record, but tagging it would move a live id. The file alone cannot tell which is new; the generator's
  identity check (В9) catches a swap the reader missed. A sex or a number bound to a name at the top of the file
  is read through it; no number and `""` are one group (`entry_token`).
- **One tag twice is refused by the ids too** (`Ids._once`, FormatError): REP002 sees one file, the ids the whole
  village.
- **REP002**: one tag twice in a group.
- **REP003**: two record sets of one book in a file, neither tagged or with one tag (their document ids); a
  book's births and its deaths are two documents. `r1-rekey` tags the second set and after with a letter.
- **REP004**: a godparent the names' dictionary reads as of the other sex than the slot's (`god_parent1` a man,
  `god_parent2` a woman), with no `gender=`. Where the village names godparents by sex the id takes the stated sex,
  else the slot's — never the dictionary's, so a corrected reading of a name moves no id. The quick fix writes it.

Hard from birth. A file is read alone: the repeats of one book across files, a divorce's and a card's, are
`r1-rekey`'s to see (it reads the whole village by its records, as the export counts them).
