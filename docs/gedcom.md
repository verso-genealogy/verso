# GEDCOM export

**English** · [Русский](gedcom.ru.md)

`verso export-gedcom` writes a village's records as a GEDCOM file, in either of the two standards in use, **5.5.1** and
**7**. It reads [records JSON](records-json.md) alone — no DSL file is executed — so it works on a workspace's export
(`--village`) and on any folder of records JSON, such as the one an App export unpacks to (`--records`).

```
verso export-gedcom (--village V | --records DIR) --standard 5.5.1|7 --out FILE
                    [--drafts] [--names modern|written] [--patronymic both|givn|tag] [--ai-notes]
                    [--allow-skipped]
```

- `--village V` reads the workspace's export `records/V/` (or `VERSO_RECORDS`) and refuses one that is stale, as every
  reader of records JSON does.
- `--records DIR` reads every records-v1 file under `DIR`, with or without an `index.json`, taken in the export's
  order. A folder that holds the records of two villages, a file that is not records-v1, or an empty folder is refused.
- `--standard` has no default: the file's standard is the reader's choice.
- The structural check runs before the file is written. A file it refuses is not written. Its warnings (5.5.1's
  field lengths: every `REFN` of a village exceeds 20, by design) go to stderr one line a kind, with how many there
  are and the first line: `warning ×5012, first at line 31: INDI.REFN over the 5.5.1 limit of 20 characters`.
- The command prints one line: `INDI n, FAM n, SOUR n; unreviewed n; clergy n` — the individuals, families and
  sources written, the records left out as unreviewed, and the clergy written as phrases (below).

| Exit | Meaning |
|---|---|
| 0 | the file is written (warnings, if any, are on stderr) |
| 1 | the structural check refused the file; nothing is written |
| 2 | the input is refused: a DSL file the export skipped, a stale or missing export (`--village`), two villages, records of another village than `--village` names (a renamed directory), a file that is not records-v1 or that does not decode, no files, a missing folder; nothing is written |

The same records give the same bytes: UTF-8 with a byte-order mark, LF line ends, no date in the header.

## Options

| Option | Values | Default | |
|---|---|---|---|
| `--standard` | `5.5.1`, `7` | none, required | |
| `--drafts` | flag | off | add the records not yet proofread (`reviewed=False`), each marked: quality 0 and a note «не вычитано» |
| `--names` | `modern`, `written` | `modern` | the form of the primary `NAME`; the other form is always a second `NAME` |
| `--patronymic` | `both`, `givn`, `tag` | `both` in 7, `givn` in 5.5.1 | the patronymic in `GIVN` and in a `_PATR` tag; in `GIVN` alone; in the tag alone |
| `--ai-notes` | flag | off | add the `#` notes an AI wrote (`ai_note`), each opened by «ИИ: » |
| `--allow-skipped` | flag | off | an export lists the DSL files that failed to import (`skipped` in its `index.json`); the command warns of each, with its reason, and refuses, since their records would be missing; the flag writes the file anyway |

A record is unreviewed by the review ratchet's rule: one that is already on Geni is still unreviewed. The researcher's
notes are always exported, an AI's only when asked for, and the clergy are never individuals. A family is made only of links a record states.

## What becomes what

The file is built from the [facts layer](checks.md)'s assertions: a claim an author withdrew exports nothing.

| In the records | In the file |
|---|---|
| a person of a record | one `INDI`; the clergy of an entry are not individuals |
| the written and the modern form of a name | the primary `NAME` by `--names`, the other a second `NAME` (`TYPE OTHER` with a `PHRASE` in 7, `TYPE aka` in 5.5.1); a birth surname one more `NAME` with `TYPE BIRTH` (`birth` in 5.5.1), whichever form is primary |
| the patronymic | the second word of `GIVN`, and a `_PATR` tag (in 5.5.1 only when asked for), by `--patronymic` |
| a status (сословие) | `CAST` (with `TYPE` in 7) |
| birth, baptism, death, burial | `BIRT`, `CHR`, `DEAT`, `BURI` |
| a death's cause | `CAUS` under the `DEAT` (none when the record states none) |
| a roll's entry | `CENS` dated by the roll, with «двор № N» as its type |
| a move away, an arrival | `EVEN` of type «Убыл», «Прибыл», with the place and the reason as a note |
| a residence | `RESI` with `PLAC` |
| a person's age | `AGE` under the event of the same record it is dated to; the previous figure of a roll or a confession list, and an age with no event, as a note |
| a marriage, a divorce | `MARR`, `DIV` on the pair's `FAM`; the partner's age under it (an age the standard cannot state, such as a word that names no duration: in 5.5.1 a note that says whose, «возраст жениха: …») |
| a pair, a child's parents | `FAM`, per record: a child of both stated parents is a `CHIL` of the pair, of one parent a `CHIL` of that parent's own `FAM`, a foster child has `PEDI FOSTER`; a household makes no `FAM` of its own |
| a godparent | `ASSO` with `GODP` on the child, under `CHR` in 7, on the child's `INDI` with `RELA` in 5.5.1 |
| a surety at a wedding | `ASSO` with `WITN` under `MARR` in 7; on the vouched partner's `INDI` in 5.5.1 (on both partners when the side is not stated) |
| a roll's kin | `ASSO` on the **anchor's** `INDI`, the pointed member's role to the anchor as `RELA` (5.5.1) or the `PHRASE` of `ROLE OTHER` (7) |
| the cleric of an event | in 7 `ASSO @VOID@` under the event, `ROLE OFFICIATOR`, the name and title as its `PHRASE`; in 5.5.1 a `NOTE` «Совершал: …» on the event. The event is a christening, a burial or a wedding; with none of them in the record the cleric goes on the person's `INDI`, never on a birth or a death |
| a record | one `SOUR`: title, `TEXT`, the record's id, its notes; its archive a `REPO` with the shelfmark (a card's shelf after it) as `CALN` under it; a card's bibliography and link to the original a note |
| a card (a war's, a conviction's) | its date an `EVEN` typed by the kind of card («Карточка участника Первой мировой войны») |
| the file's `#` note | one shared note, cited by every source of that file |
| an AI's `#` note (`ai_note`) | nothing; with `--ai-notes` as the researcher's, after them, its text opened once by «ИИ: » |
| a record's id (`r1`) | `EXID` in 7; in 5.5.1 `REFN`, with `TYPE` and `_UID` on an individual |
| a place | `PLAC` as the record writes it; where the workspace's places know it, its full name and, in 7, `MAP` |

Every individual, event and family cites its record's `SOUR` with the page and a quality: 3 for what the record states,
2 for what is derived, 1 for what it only implies (a roll's member the book does not name carries a note saying so), 0
for a draft (a draft's member the book does not name carries both notes).

**Dates** keep the calendar of the book. Up to 31 January 1918 a date is Julian (`@#DJULIAN@` in 5.5.1, `JULIAN` in
7), from 1 February 1918 Gregorian; a year alone of 1918 is Gregorian. Each end of a range has its own calendar. An
approximate date is `ABT`, a bound `BEF` or `AFT`, a span `BET … AND …`. An age is written in the units the
record states: «15 лет 8 мес» is `15y 8m`, «полгода» `6m`, «4 нед» `4w` in 7 and `28d` in 5.5.1, which has no weeks. A
fraction of a year is rounded to the month (`15.5` is `15y 6m`; under half a month, to the day), a fraction of a month
or a week to the day («5½ мес» is `5m 15d`). A word that states no duration («с годом») is a
`PHRASE` in 7 and a note in 5.5.1. An age that goes into a note is written in words («36 лет», «6 месяцев»), one
with a fraction sign («17½») as the record writes it. A 5.5.1
line holds 254 characters (255 with its end); a longer text goes on in `CONC` lines, never split beside a space.

The words a reader sees in the file — event types, roles, source titles — are Russian, the corpus's language, and
come from the plugin's vocabulary, not from the interface's language.

## Extensions

### `_PATR`

<a id="patr"></a>

`_PATR` is the patronymic, a tag of this export: `2 _PATR Петрович` under a `NAME`, never anywhere else. A
5.5.1 file has no schema section, so a program can only report a tag it does not know, and the tag is written there
only when `--patronymic` asks for it (`both`, `tag`); a 7 file has it by default and declares it in its header:

```
1 SCHMA
2 TAG _PATR https://github.com/verso-genealogy/verso/blob/main/docs/gedcom.md#patr
```

A program that does not know the tag may drop it; `--patronymic both` keeps the patronymic as the
second word of `GIVN` too, so it survives there.

### The id of a record

A record's `r1` id ([the rule](records-json.md#ids)) is `EXID` in 7, with the `TYPE`
`https://github.com/verso-genealogy/verso/blob/main/docs/records-json.md#ids`; in 5.5.1 it is `REFN`, on an
individual with `TYPE r1` (5.5.1 holds a `REFN`'s `TYPE` to 40 characters, too few for the URI) and `_UID`. A program that imports the file again can key on it. The pointers (`@I12@`) may
move when a record is inserted earlier; the ids do not. An individual's id is its persona's as the records JSON names it: a village
that names its godparents by sex (`[records] r1_tags`) has `…/godfather` and `…/godmother` there.

## What programs do with it

Gramps 6.0.8 was run: it imports the 5.5.1 files of five villages, the largest of 27 thousand individuals, with every
individual, family and source and «No errors detected» in its report. Nothing else here was run. The table is read
from the source of Gramps 6.0's importer (`libgedcom.py`) and of the `gramps-gedcom7` add-on, from the grammars of Ancestris (a snapshot of 2022, before its versions 12 and 13), and from
the public documentation of Family Tree Maker (FTM) 2024, whose source is closed: for it most cells are unknown.

*field* — the tag becomes a property of the program; *as is* — kept, without its meaning; *lost* — dropped, at best
with a line in the import log; *?* — unknown.

Whether a program reads 7 at all:

| Program | GEDCOM 7 |
|---|---|
| Gramps 6.0 | **not itself**: its importer has no `PHRASE`, `EXID`, `SNOTE` or `@VOID@` and reads a 7 file as 5.5.1, with losses. The add-on `gramps-gedcom7` converts a 7 file to Gramps XML first |
| Ancestris 12 and later | **yes**, both ways between 5.5.1 and 7 |
| FTM 2024 | no sign that it does: its export writes 5.5.1 and offers no choice |

Hence the App's default standard is 5.5.1; 7 stays in the list.

| # | Construct | Gramps 6.0 (5.5.1 import) | Ancestris | FTM 2024 |
|---|---|---|---|---|
| 1 | `CAST` | field: the attribute Caste; its `TYPE` «not understood» | field | ? |
| 2 | `FACT`/`EVEN` with `TYPE` | field: an attribute or an event of that type | field | ? |
| 3 | `_PATR` under `NAME` | lost: «not understood», and a note «Records not imported» on the person | as is (by the grammar's design, not checked) | ? |
| 4 | a second `NAME` with `TYPE` | field: `aka` is an alternate name, another word a custom type; a `PHRASE` is lost | field | ? |
| 5 | `ASSO` with `RELA` on an individual (5.5.1) | field: a reference to the person, the text of `RELA` its relation | field | ? |
| 6 | `ASSO` with `ROLE` under an event (7) | core: lost; add-on: field | field | no 7 |
| 7 | `@VOID@` with `PHRASE` (7) | core: not checked; add-on: lost without a word | ? | no 7 |
| 8 | `QUAY` | field: confidence | field | ? |
| 9 | `EXID` with `TYPE` (7) | core: becomes a fake event named «EXID»; add-on: an attribute | field | no 7 |
| 10 | `REFN` with `TYPE` | field: an attribute, the `TYPE` in its note; under a `SOUR` the `TYPE` is «not understood» | field | ? (a value over 20 characters to check) |
| 11 | `_UID` | field: an attribute | as is | ? |
| 12 | Julian dates | field: `@#DJULIAN@` with `ABT`, `BEF`, `AFT`, `BET … AND …`; a range whose ends differ in calendar is read as text | field (5.5.1); 7 declared from version 12 | ? |
| 13 | `AGE` | field: an attribute on the event reference | field | ? |
| 14 | `PEDI FOSTER` | field | field | ? |
| 15 | UTF-8 with a byte-order mark | read | ? | ? (Cyrillic: no data) |
| 16 | `CENS`, `RESI` with `PLAC` | field: standard events | field | ? (standard facts) |
| 17 | `NOTE` with `CONT`/`CONC`; `SNOTE` (7) | field; the core does not know `SNOTE`, the add-on does | field | ? |
| 18 | `SOUR` with `REPO`, `CALN`, `PAGE` | field; a `CALN` directly under `SOUR` is lost, under `REPO` it is kept | field | ? |

The writers follow what this table showed: a Julian escape on **each** end of a 5.5.1 range; `CALN` only under a
`REPO` reference; no tag of this export directly under an individual but `_UID`; in 5.5.1 no `_PATR` unless asked for,
and no `TYPE` under a `CAST` or a source's `REFN`. In 7 the clergy stay a bare
`@VOID@` association and 5.5.1 carries the note — a reader of the Gramps add-on loses the cleric's name from a 7 file.
Not measured: how Ancestris and FTM cope with a village of tens of thousands of individuals; Gramps takes under two
minutes over one.
