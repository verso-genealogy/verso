# The rules of a record

**English** · [Русский](writing-records.ru.md)

What the library itself holds a DSL file to, whoever reads the scan. A corpus adds its own rules on
top — its landlords' statuses, its estates, the surnames of its villages — and says where they are in
its AGENTS.md; an agent that finds none there writes by these. The calls and their parameters are in
[the DSL](dsl.md) and [the DSL API](reference/dsl-api.md); the examples here are invented.

## The record says what it says

- **Names as the scribe wrote them**: pre-reform orthography (ѣ, і, ѳ, ъ), nominative case. The modern
  form is derived; a name typed modern is a name the record does not hold.
- **The derivation reads «і» as «и»** (Марія → Мария, Родіоновъ → Родионов), but for a few loanwords
  in which «і» before a vowel stood for «й»: a word that starts with маіор-, маіол-, маіонез-, раіон-,
  іодист-, іодоформ- or іорк-, and the word іодъ, get «й» (маіоръ → майор, Нью-Іоркъ → Нью-Йорк; Іодко keeps
  «и»). The list is `verso/ru/naming/data/orthography/i_as_short_i.toml`; a stem joins it only when pre-reform
  texts are seen writing it so.
  A surname whose «і» was «й» and that starts with no listed stem takes `last_name_modern_orth=`.
- **The patronymic in the book's own form** — «Петровъ», «Ѳомина». Write «Петровичъ» only where the book
  writes it (the civil registry's books do). An entry that writes no patronymic gets `None` in its place,
  not one recovered from another record.
- **The surname is the third positional argument** of `person()`; `last_name_orig=` only when a slot
  before it is empty (`person("?", last_name_orig="Обноскина")`).
- **Kinship is what this entry states.** `father=`, `mother=`, a `relative(…, Relationship.FATHER)` name a
  person the entry names. What another record tells you — a father's patronymic, a mother's maiden name —
  goes into that person's `comment=`, with the record it came from; the people are joined later, by the
  corpus's consolidation, where it is a claim with its evidence.
- **What the record implies is not typed.** A newborn's patronymic and surname come from the father (with
  no father named, the surname from the mother), a wife's surname from her husband, a status from the book's `RecordDefaults`; a value typed equal to its
  derivation is a finding (BRD, CRD, VSR).

## Doubt goes into a comment

- `"?"` is a word that does not read; `"Ва?"` keeps the letters that do.
- `"Агрипина?"` — a whole word with «?» after it — is a word settled from the context (the names
  lexicon, a lint finding, the neighbouring years), not plainly from the scan: «check on the scan».
- Two readings are both named in the record's `comment=`; the name field holds the one you would bet on,
  with its «?».
- A person whose name does not read stays in the record as `person("?")`: a person left out never
  reaches the tree, and nobody reads a comment about them.
- A lint finding on a name you have just read is first a question about the reading: crop the word again
  at 4–5×. Do not add a row to the names layer to clear it unless the scan plainly shows that form.
- A note an AI writes in the file — above a record, inside its call, at the end of a line, at the file's head — has
  each of its lines marked `# ai:` (`# ai:` alone for an empty one). An unmarked `#` note is the researcher's: Verso
  shows the two apart, and a corpus that marks (`[notes] ai_marked`) refuses an unmarked note its researcher did not
  accept (dsllint NTE001). Only the researcher runs `verso notes accept`.

## Ages and dates

- **An age is a number of years or a string of units**: `age=60`, `age="2 мес"`, `age="1 г 6 мес"`,
  `age="3 нед"`, `age="4 дн"`; an idiom («полгода») passes as written. A whole number of years is an
  integer, not `"60 лет"` (AGE001); a form the parser does not know is AGE002. An age is an interval:
  «1 год» is [1, 2) years.
- **The unit of a bare number is the дело's convention**, and it can change between the years of one
  дело. A child born and buried inside one book proves it; `verso death-age` and `verso sibling-spacing`
  find an age read in the wrong unit.
- **Dates are the book's**: the day and month as written, by the calendar the book used — the Julian
  (old style) until February 1918. Never convert them: the святцы and the paschalion the checks ask are
  Julian.
- **A christening the next month**: when its day is smaller than the birth's, `birth()` takes it as the
  next month; a christening in the next year needs `k_year=`.
- **A date the act names is an `EventDate`**: `divorce(marriage_date=EventDate(1927, Month.FEBRUARY, 24))` —
  `EventDate(1927, Month.FEBRUARY)` for a month, `EventDate(1927)` for a year, `circa=True`, a range by `year_end=`.
  A text there is DSL v1's and deprecated: kept as written, read by no check (DVC001 offers the `EventDate`).
- **Part 1 of a metric book runs two series of numbers**, boys and girls («Мужескаго пола | Женскаго
  пола»), so «№ 4» is in a year twice: the pair `(number, Gender)` says which.
- **An исповедная роспись numbers its people the same way**, men and women apart, each straight through the whole
  roll. That number is `member(source_number=)`; `number`, the first argument, stays the member's place in the
  household, 1 to N, since `ref_member` and the record's id go by it and a man and a woman of one household may
  hold the same number of the scribe's.
- **Who came to confession and communion** is `member(confession=)`: `Confession.ATTENDED`, `Confession.CONFESSED_ONLY` (came
  to confession, not to communion), `Confession.ABSENT`; the reason the roll gives for not coming to one or to both goes into
  `confession_reason=` in its own words («за малолѣтствомъ», «за отлучкою»). Leave both out where the roll marks nothing or
  you did not read it: left out, it is «not recorded», never «did not come». A «Вси» the scribe
  braces over a household that came need not be written out member by member. Only the record says it: nothing of it goes to Geni, Familio
  or a CSV, and the site shows it in the household's table.
- **Why a member of a revision left is `departure_reason=`**, when is `departure_year=`. A death the roll records is «умер»
  or «умерла» alone, with nothing added (details go into `comment=`): only then does it become
  [a death on Geni](geni.md#when-a-revisions-member-died). Any other departure of a living person tells the generator until
  when they were alive.

## What the source contradicts, and what only looks wrong

A record keeps what the source says. Where the source is wrong, the record declares it; where a value is
right and only looks wrong, the record notes it. Free text; never published; read by the checks it
answers.

| Field | Of | When | What it does |
|---|---|---|---|
| `source_date_error=` | `birth()`, `death()`, `divorce()` | a christening dated before the birth, a burial before the death, a divorce before the marriage its own act names, or naming another day of it than the wedding's record | withdraws that date (of a divorce: the marriage's) |
| `source_age_error=` | `birth()`, `death()`, `member()` | a stated age the source got wrong (of a birth: the parents' ages) | withdraws the age |
| `previous_age_error=` | `member()` | the previous revision's age the roll carried over wrong | withdraws that figure alone |
| `source_kin_error=` | `marriage()` | the entry's kinship contradicts itself | stands down the father check on it |
| `namesake=` | `death()` | a burial whose age is right but belongs to another child of that name | stands down `death-age` |
| `calendar_note=` | `birth()`, `christening()`, `marriage()`, `divorce()` | a name out of the calendar, a wedding in a fast (of a divorce: the wedding its act names) — so in the book | notes it; the value stays believed |
| `lag_note=` | `birth()`, `death()` | a christening or a burial long after — so in the book | notes it |
| `age_note=` | `marriage()` | the ages at a wedding — so in the book | notes it |
| `orthography_note=` | `person()` | a name of a book before the reform in two orthographies, «Иванъ Петров» — so in the book | stands down NOR001 on the person |

A field on a call that does not take it fails the file's build (`verso export-csv`).

## Not yet read against the scan: `reviewed=False`

Everything read from a scan and not yet read back against it by a person is `reviewed=False` — on the
record, on the `page()` around it, or on the whole record set; the innermost says. It keeps the record off
Geni and out of the facts layer until it is reviewed — and so out of the checks: of the commands, only
`verso stale-claims` reads it; the signals of one record (`signals_on_json`, [records JSON](records-json.md))
read it too. See [the review ratchet](review-ratchet.md).

## Books of the civil registry

A book of the civil registry (ЗАГС) is `civil=True` on its record set. It is a book per kind of record,
not three parts of one; its second date is the day of registration (`k_day` of a birth, `b_day` of a
death), never a christening or a burial. See [the DSL](dsl.md).

An act of birth states the parents' ages: write them in `father_age=` and `mother_age=` of `birth()`, as the first
reading, a number of years as everywhere (`mother_age=24`). A doubt about one stays in the `comment=` (the field
takes the first reading); an age the source got wrong is `source_age_error=`. A file written before the fields kept
the ages in the comment: `verso fix-parent-ages FILE… [--check]` moves them, and only when the records JSON stays
the same but for the new fields and the `comment`.

An act of marriage may register a wedding of years before — a church wedding of before 1918 registered in
1919–1921. Its date is still the registration (the record stays in the set of that year); the wedding's day is
`marriage_date=EventDate(1905, Month.OCTOBER, 16)`, and the facts layer dates the marriage by it. A form that writes
each spouse's birth («1907 г. 4/VII») gives `groom_birth_date=` / `bride_birth_date=`, an `EventDate` too — a year
alone, `EventDate(1907)`, where the act says no more. A file written before the fields kept them in comments —
«поздняя регистрация: брак 16.10.1905» on the record, «р. 4.07.1907» on a spouse:
`verso fix-civil-dates FILE… [--check]` lifts them.

## An example

```python
from verso.ru.dsl import Gender, Month, RecordDefaults, birth, birth_month, birth_records, page, person
from verso.ru.dsl.statuses import STATE_PEASANT_FEMALE, STATE_PEASANT_LEGAL_WIFE, STATE_PEASANT_MALE

stepanchikovo_births_1852 = birth_records(
    "ГА", "1", "2", "5", "Степанчиково", "Степанчиковская", 1852,
    *page("7об",
          *birth_month(Month.MARCH,
                       birth(4, Gender.MALE, 2, 3,
                             child=person("Ѳеодоръ"),
                             father=person("Петръ", "Степановъ", "Видоплясовъ"),
                             mother=person("Анна", "Ѳомина"),
                             god_parent1=person("Николай", "Ильинъ", "Фалалеевъ"),
                             god_parent2=person("Марія", "?", "Ежевикина")),
                       birth(4, Gender.FEMALE, 5, 7,
                             child=person("Агрипина?"),
                             father=person("Иванъ", None, "Обноскинъ", comment="отчество — по записи о его венчании: Иванъ Ѳомичъ"),
                             mother=person("Ва?"),
                             comment="имя ребёнка: «Агрипина» или «Агафія» — чернила расплылись"),
                       ),
          reviewed=False),
    defaults=RecordDefaults(residence="Степанчиково", status_male=STATE_PEASANT_MALE,
                            status_female=STATE_PEASANT_FEMALE, status_mother=STATE_PEASANT_LEGAL_WIFE),
)
```

```python
from verso.ru.dsl import Gender, Month, RecordDefaults, Relationship, death, death_month, death_records, person, relative
from verso.ru.dsl.statuses import STATE_PEASANT_FEMALE, STATE_PEASANT_MALE

stepanchikovo_deaths_1852 = death_records(
    "ГА", "1", "2", "5", "Степанчиково", "Степанчиковская", 1852,
    *death_month(Month.MAY,
                 death(1, Gender.MALE, 3, 5, deceased=person("Ѳеодоръ"), age="2 мес",
                       relatives=[relative(person("Петръ", "Степановъ", "Видоплясовъ"), Relationship.FATHER)]),
                 death(2, Gender.FEMALE, 4, 6, deceased=person("Пелагея", "Иванова", "Обноскина"), age=60),
                 death(3, Gender.MALE, 9, 21, deceased=person("Сидоръ", "Ильинъ"), age="1 г 6 мес",
                       lag_note="погребён 21-го: так в подлиннике, скан сверен")),
    defaults=RecordDefaults(residence="Степанчиково", status_male=STATE_PEASANT_MALE, status_female=STATE_PEASANT_FEMALE),
    reviewed=False,
)
```

The two births are № 4 of the boys and № 4 of the girls. The second father's patronymic is not in the
entry, so it is `None`, and what his wedding says of it is his comment.

Every record that writes a day stands in a month section, through any `page()` between them, or writes its
month itself (`b_month=`, `k_month=`, `d_month=`, `w_month=`). The book wrote the month: at the head of the
month column of the leaf, or on an earlier leaf when a month runs on — so a new `page()` opens with the month
section again. Where the book truly writes none, say so with a section of `None`, `marriage_month(None, …)`.
A day left with no month is DWM001.

## When a file is done

A file is handed over when:

1. `verso dsllint FILE…` reports no finding of level error. It reads the file's text: it does not import it.
2. `verso export-csv --village V --year Y` exits 0. It builds every file of the year, so a file that does
   not import — a constant its statuses module lacks, a misspelt import — fails here.
3. The checks a new year answers have been asked ([the checks](checks.md)), and each finding read again on the scan.

Two things make a check say «OK — 0 findings» about records it never read:

- **A file that does not import** is skipped by every other command with a warning — `skipping …`,
  `failed to load …` — and the checks report on what is left. Their OK means something only when every
  file loaded.
- **A record that is `reviewed=False`** is not read by the checks but `verso stale-claims` (see above): a
  year just written answers them once it is reviewed.
