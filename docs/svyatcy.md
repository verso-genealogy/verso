# The святцы

**English** · [Русский](svyatcy.ru.md)

A child was usually named after a saint kept near its birth or christening, so the name a book gives
and the day it gives check each other. verso-ru ships the saints' calendar for that: the «Алфавит
имён всех святых» of the 1906 Требник, a table of every name the book prints with the days it is kept
(`verso.ru.church_calendar`, the file `data/svyatcy_1906.tsv` beside its licence). It is the Church's
calendar of 1906, not of the year a book was written: a saint canonised in between only adds a day,
which makes a check more lenient, never stricter.

The days are Julian, as the books wrote them until February 1918 ([the checks](checks.md#before-any-check)).

`verso svyatcy` asks the table. A name is matched by the names lexicon's base form, so «Иван» finds the
book's «Іѡа́ннъ» and «Прасковья» its «Параске́ѵа»: inside a workspace by its lexicon; with no workspace at all,
`near` and `dates` by the base the package ships, alone ([without a workspace](../README.md#without-a-workspace)).
`coverage` reads a village's records and needs a workspace.

## While reading a scan

When the ink fits two names, ask which of them the Church kept near the day the record gives (the toy
example, the interface in English):

```
verso svyatcy near 1850-04-16 --gender F --like Мария
```

```text
жен, 16.04.1850 ±7 days: 17 names
   +0  16.04  Агапия
   -3  13.04  Фомаида
   +0  16.04  Хариесса
   ...
```

`verso svyatcy near DATE` lists the names of that gender kept from `--window` days (7) before the day to
as many after it, nearest first: how many days from the day asked, which day, and the name in modern
letters — and, in brackets, the form the records compare it by, where the names lexicon files the book's
name under another. `--like` ranks them by likeness to what you read, comparing with both forms.
`--limit` (25) cuts the list. `DATE` is `YYYY-MM-DD`, a day of the Julian calendar; a saint of
29 February is kept on the 28th in a common year. `--gender` is `M` or `F` (`М` or `Ж` as well).

```
verso svyatcy dates Агапия --gender F
```

`verso svyatcy dates NAME` prints the days a name is kept, as `DD.MM`. A name the book does not know
exits 1.

The names of the people often differ from the book's: a vernacular form the lexicon does not tie to its
saint (Родион to Иродион, Ульяна to Иулиания) has the saint's days counted for it as well, beside the
days of its own. That list is in the code (`ALSO_KEPT`), not in the table.

## A village's names

```
verso svyatcy coverage --village Степанчиково
```

`verso svyatcy coverage` reads a village's reviewed births and says what share of the children's names
the calendar keeps, then lists the names it does not, most frequent first (`--limit`, 30). A name listed
there is not wrong: a child could be named outside the calendar. It is where to look for a misreading,
or a people's form the lookup does not yet tie to its saint.

The same table answers the check `verso facts --check name-days`, which flags a newborn whose name no
saint supports near the birth ([the checks](checks.md#one-record)); `calendar_note=` on the record stands
a finding down.

## The table and its import

The table holds only what the book prints: each headword as printed with its gender, its modern-letter
reading, its days (`MM-DD;MM-DD`), and, for a form given beside another, the headword it stands beside. It is
rebuilt from the digitised Требник of the upstream repository
[slavonic/cu-md-sandbox](https://github.com/slavonic/cu-md-sandbox) (MIT):

```
verso svyatcy import --source cu-md-sandbox/Trebnik1906/chapters/27alf_names.md --commit 94667d4ad2c477ed6665292beb1c7c5919a2ca51
```

`verso svyatcy import` parses the chapter and writes the table with its provenance (the commit) in the
header lines. It is deterministic: the same chapter at the same commit writes the same bytes. A token it
cannot place, or a day that does not exist, fails the import (exit 1) and writes nothing. Without
`--out FILE` it overwrites the package's own table — in a checkout of the library, or in site-packages for
an installed one —, so give `--out` unless you are rebuilding the library's table. A package not on the
file system (imported from a zip) has no table to write: exit 2 without `--out`.

The table changes only with the library: a corpus does not keep its own.
