# village.db

**English** · [Русский](village-db.ru.md)

`village.db` is a SQLite file in a village's directory: every person the village's records name, one row per
appearance, with a full-text index over the names. It is a **search index**, not a store. It is built from the
DSL and holds nothing the DSL does not; it is dropped and rebuilt whole every time, and no tool writes to it in
between. Edit the DSL and rebuild; never edit the file.

`verso find-person` reads it; the reading skills and agents ask it whether a surname is one the village's
records hold, and the parish registers who died before a revision.

## Building and rebuilding

```bash
verso all-persons Маниловка                       # writes Маниловка/village.db
verso find-person Маниловка "Зотов"               # a substring of the indexed name columns
verso find-person Маниловка "Зотов" --year 1795 --type ревизия
```

`verso all-persons <village>` reads every DSL file of the village — births, marriages, deaths, divorces,
revision and confession lists, external-source cards, name lists (the file name decides the kind:
`*/*_births_*.py`, `*/*_census_*.py`, `*/*_confessions_*.py` and so on) — deletes `village.db`, writes it
again, and prints the counts of each table. Its `--help` lists the tables and their columns.

**When it is stale.** A DSL file modified after `village.db` was written makes it stale. `verso find-person`
checks this on every run and prints a warning to stderr, naming the newer files and the command that rebuilds
the index: a «not found» from a stale index is **not** proof of absence. Rebuild after writing or changing a
year, before asking the index about it. The check compares the files' times only, so it does not see:

- a file that failed to load or holds no records of its kind: `all-persons` prints a `WARNING` and skips it,
  and the index it writes is newer than the file — its people are missing with no warning until it is fixed;
- a DSL file deleted: its rows stay until the next rebuild.

Without `village.db` at all `find-person` stops with an error and the command that builds it.

## Tables

The record tables hold one row per record, the `persons` table one row per person a record names. A person
row points at its record by `record_type` and `record_id`. Dates are the record's day and month (a month is
its number, 1–12) with the record set's `year`; a column the DSL left empty is NULL in a record table and an
empty string in `persons`. A record's number is the book's, so a column declared INTEGER can hold text
(«12а»): compare such numbers as text.

### `births`

One row per birth or christening.

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER | the row's id; `persons.record_id` of the record's people |
| `year` | INTEGER | the record set's year |
| `record_num` | INTEGER | the record's number in the book |
| `b_day` | INTEGER | day of birth |
| `b_month` | INTEGER | month of birth |
| `k_day` | INTEGER | day of christening |
| `k_month` | INTEGER | month of christening |
| `page` | TEXT | the leaf |
| `comment` | TEXT | the record's comment, with the parents' ages where the record states them |
| `source_file` | TEXT | the DSL file, relative to the village directory |

### `marriages`

One row per marriage.

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER | the row's id |
| `year` | INTEGER | the record set's year |
| `record_num` | INTEGER | the record's number in the book |
| `w_day` | INTEGER | day of the wedding |
| `w_month` | INTEGER | month of the wedding |
| `groom_marriage_num` | INTEGER | which marriage it is for the groom |
| `bride_marriage_num` | INTEGER | which marriage it is for the bride |
| `page` | TEXT | the leaf |
| `comment` | TEXT | the record's comment |
| `source_file` | TEXT | the DSL file |

### `deaths`

One row per death or burial.

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER | the row's id |
| `year` | INTEGER | the record set's year |
| `record_num` | INTEGER | the record's number in the book |
| `d_day` | INTEGER | day of death |
| `d_month` | INTEGER | month of death |
| `age` | REAL | the deceased's age as the DSL holds it: a number where it is one, else the text («2 мес») |
| `cause_of_death` | TEXT | the cause, where the record gives one |
| `page` | TEXT | the leaf |
| `comment` | TEXT | the record's comment |
| `source_file` | TEXT | the DSL file |

### `divorces`

One row per divorce.

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER | the row's id |
| `year` | INTEGER | the record set's year |
| `record_num` | INTEGER | the record's number in the book |
| `d_day` | INTEGER | day of the divorce |
| `d_month` | INTEGER | month of the divorce |
| `husband_age` | INTEGER | the husband's age |
| `wife_age` | INTEGER | the wife's age |
| `marriage_date` | TEXT | the date of the marriage dissolved, as the record gives it |
| `children` | TEXT | the children the record names |
| `initiator` | TEXT | who sought the divorce |
| `page` | TEXT | the leaf |
| `comment` | TEXT | the record's comment |
| `source_file` | TEXT | the DSL file |

### `census_households`

One row per household of a revision list or a confession list.

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER | the row's id |
| `year` | INTEGER | the list's year |
| `household_idx` | INTEGER | the household's place in its file, from 0 |
| `page` | TEXT | the leaf |
| `comment` | TEXT | the household's comment |
| `source_file` | TEXT | the DSL file |

### `persons`

One row per person a record names: in a birth the child, the parents, the first two godparents and every
relative; in a marriage the groom, the bride, the first four witnesses and every relative; in a death the
deceased, the first relative and two witnesses; in a divorce the husband and the wife; every member of a
household; the person of an external-source card and of a name list's entry.

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER | the row's id; the full-text index's rowid |
| `record_type` | TEXT | the kind of record: `рождение`, `брак`, `смерть`, `развод`, `ревизия`, `исповедная роспись`, an external source's kind (`судимость`, `военная служба`, `Великая Отечественная война`), `Именной список` — the values `find-person --type` takes |
| `record_id` | INTEGER | the record's `id` in its table (`births`, `marriages`, `deaths`, `divorces`, `census_households`); for an external card its number or place, for a name list's entry its number |
| `year` | INTEGER | the record's year; a card's year of the event, NULL where it has none |
| `record_num` | INTEGER | the record's number; in a list, the household's number as written («12», «1а»), or its place in the file, from 0, where it has none |
| `role` | TEXT | who the person is in the record: `ребенок`, `отец`, `мать`, `восприемник_1`, `восприемник_2`, `жених`, `невеста`, `свидетель_1` … `свидетель_4`, `умерший`, `муж`, `жена`; a relative by the kinship the record says (`отец`, `мать`, `сын`, `свёкор` …, `родственник` where it says none); a household member by the list's role (`хозяин`, `жена`, `сын` …, empty where the list gives none); `external`, `listed` |
| `name_orig` | TEXT | the given name as written |
| `patr_orig` | TEXT | the patronymic as written |
| `last_name` | TEXT | the surname as written |
| `name_modern` | TEXT | the given name in modern spelling |
| `patr_old` | TEXT | the patronymic's short form in modern spelling («Петров»); a newborn's is derived from the father |
| `patr_modern` | TEXT | the patronymic's full modern form («Петрович») |
| `last_name_modern` | TEXT | the surname in modern spelling, written or derived (a newborn son's from the father, or, with no father named, from the mother in its masculine form; a newborn daughter's derived surname is her maiden name, which no column holds) |
| `fio` | TEXT | the full name in its canonical modern form, surname first («Свиристелев Агапит Петрович») |
| `status` | TEXT | the person's status (сословие, rank) |
| `residence` | TEXT | the place the person is of |
| `gender` | TEXT | `муж` or `жен`; empty where the DSL gives none |
| `birth_date` | TEXT | a newborn's date of birth (`DD.MM.YYYY`, or `MM.YYYY` / `YYYY` where the record gives less); a year of birth estimated from a stated age (a deceased's number of years, a household member's whole age), or a card's or a list's year of birth; else empty |
| `death_date` | TEXT | a deceased's date of death, formatted as `birth_date`; else empty |
| `iof_orig` | TEXT | given name, patronymic and surname as written, in one string |
| `iof_modern` | TEXT | the same in modern spelling (the patronymic's short form) |
| `source_file` | TEXT | the DSL file |

## The full-text index

`persons_fts` is an FTS5 table with the **trigram** tokenizer and one column: for each person, seven columns of
`persons` — `fio`, `name_modern`, `patr_old`, `patr_modern`, `last_name_modern`, `iof_orig`, `iof_modern` —
joined, lower-cased, its rowid the person's `id`. It answers a substring query of three characters or more,
case-insensitive in Cyrillic as well, and a match never spans two of those columns. It is contentless: it
returns rowids, not text, so join `persons` on `id` for the names. The written forms (`name_orig`, `patr_orig`,
`last_name`) are in it only inside `iof_orig`.

`verso all-persons` builds it last, after `persons` is complete. A SQLite without FTS5 builds none — the command
prints `Full-text index: SKIPPED` — and `find-person` falls back to scanning the columns with `LIKE`, which is
slower, folds only ASCII case (type a Cyrillic query in the case the names are written in) and reads `%` and
`_` in the query as wildcards. A query shorter than three characters always takes the scan.

## Querying it directly

`sqlite3` reads the file as any other. Ask the `*_orig` columns when the spelling varies — with `LIKE`,
`%` on the side that varies: «Евдокимовъ» and «Авдокимовъ» are one patronymic, found by `'%докимов%'`; ask the
modern ones when it should not matter.

```bash
# every appearance of a patronymic as written, up to 1800
sqlite3 -column -header Маниловка/village.db "SELECT year, record_type, record_num, role, name_orig, patr_orig \
  FROM persons WHERE patr_orig LIKE 'Зотов%' AND year <= 1800 ORDER BY year;"

# who died before the 1795 revision, with the date of death
sqlite3 -column -header Маниловка/village.db "SELECT p.fio, p.death_date, d.age, p.source_file \
  FROM persons p JOIN deaths d ON p.record_type = 'смерть' AND p.record_id = d.id \
  WHERE p.role = 'умерший' AND p.last_name_modern = 'Свиристелев' AND p.year < 1795;"

# through the index: every row whose names hold «агапит», in any case
sqlite3 -column -header Маниловка/village.db "SELECT p.year, p.record_type, p.role, p.fio \
  FROM persons_fts f JOIN persons p ON p.id = f.rowid WHERE persons_fts MATCH '\"агапит\"';"
```
