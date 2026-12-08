# Familio

**English** · [Русский](familio.ru.md)

[Familio](https://familio.org) takes a corpus's records two ways, and verso-ru writes both:

- **a справочник** — an `.xlsx` workbook of a parish's metric books, sent to Familio's volunteer
  indexing program and published in its people directories: `verso familio-spravochnik`;
- **a family tree** — a few people (the researcher's kin and their spouses) as persons and marriages on
  Familio, through Terraform and the provider `dmalch/familio`: `verso generate-familio-tf`.

Neither reads a CSV: both are written from the records.

## A справочник

```
verso familio-spravochnik Степанчиково 1850 1858
```

`verso familio-spravochnik PARISH FROM TO` reads the record sets of the village's DSL files of those
years whose parish (a record set's `village`) is `PARISH`, and writes one workbook: a tab for births, one
for marriages, one for deaths (a type with no record is left out), with the sheets `about` and
`location`. The workbook goes to `familio_submissions/mk_<parish>_<years>.xlsx` in the books' directory —
the parish's name in Latin letters, as a res_name spells it, and the years' label with `_` for `, ` —, or
to `--out`.

- **Which years.** `FROM TO` is a range; `--years 1850,1858` names years instead. Their label is
  `1850-1858` for years that follow each other, `1850, 1858` otherwise; `--years-label` gives another. The
  label is written into `about` and names the file.
- **Which directory.** The books are read from `./<PARISH>`; `--village-dir DIR` reads another, for a
  parish whose books lie in a village directory of another name. The workbook, `location.csv` and
  `about.json` are in that directory's `familio_submissions/`.
- **Which records.** Only the proofread ones: a record held back with `reviewed=False` is left out and
  counted; `--with-unreviewed` puts them in. A range with nothing proofread is refused, not written empty.
  A file `village.toml` names in `[csv] skip` is passed over. A DSL file of those years that fails to
  import is refused: the workbook would be short.
- **Which дела.** `--cases 1-2-345,6-7-89` keeps the records of those cases only (`fund-inventory-case`,
  as the record's archive reference writes them).

**Two numbers.** Familio's loader needs column «А» to be a continuous number, unique in its sheet; it ties
together the people of one record. The command writes it: per tab, records grouped by дело — the cases
ordered by their earliest year — and in their book's order within one. The record's own number, as the
book wrote it, stays in its column: it is how a reader finds the record on the leaf.

The people are written as the template wants them: the principals in their modern forms (the `(совр.)`
columns of the records), godparents and witnesses by their full name. A value that begins with `=` is
written as text, never as a formula.

**The workbook.** By default the library builds it in the layout of Familio's metric-book template: the
record sheets with the template's two header rows and columns, `about` and `location`, and none of the
template's helper sheets, lists or formatting. `--template FILE` fills Familio's own template file instead,
its helper sheets and lists kept.

**`location`** lists every place the records name, so no lookup in the workbook is left without an answer:
first the rows of `familio_submissions/location.csv` (or `--location-csv`) as they are — its
columns `place`, `type`, `region`, `district`, `volost`, `link` —, then each other place, with what the
corpus's `places.toml` says of it (its type, province, district, volost and Familio link), or its name alone.
The command counts the rows that say nothing but a name: fill those in before sending.

**`about`** comes from `familio_submissions/about.json` (or `--about-json`): `spravochnik_name`,
`description`, `author_name`, `author_familio_url`, `author_telegram`, `otchestvo_type` (`современный` by
default, or `старый`), `is_update`, `prior_catalog_url`. A text may hold `{village}`, `{from_year}`,
`{to_year}` and `{years}`. The rows of the years are the years' label. Without the file, the library's
workbook gets the years' rows alone, and Familio's template (`--template`) is left as it is.
In Familio's template a row the file fills keeps none of the template's sample: a field left empty is
cleared, and a link is the value's own (the profile URL itself, the Telegram nickname's `t.me` page).

**Consents.** Familio's template from ver.2026-10c locks its record sheets in Excel until the compiler ticks
three consents on `about` (`B29:B31`, «✔ Согласен»): its user agreement, its privacy policy, and publishing
the compiler's name, profile and Telegram. They are the compiler's own, so the library never writes them; with
`--template` the command says which are not ticked (or that it cannot read the template's `CONSENT_OK`). Tick
them in the file before sending it.

`--no-regenerate` is accepted and does nothing (the workbook was once built from CSVs).

**Sending it again.** Familio replaces a published справочник with a new file sent over it. Keep its rows
in the same order as before and say what changed. The same records give the same order; a record
proofread since, or `--with-unreviewed` given or left out, puts rows in and moves every later number of
column «А».

## A family tree on Familio

Where Geni receives every person of the books ([from the DSL to Geni](geni.md)), Familio's tree receives
the people a village lists in `<village>/familio_kin.py`:

```python
KIN = {
    "ivan_petrovich_sidorov_1801": None,                                    # create
    "marfa_ivanovna_sidorova_1830": "<familio person UUID>",                  # adopt an existing person
}
PARENT_OVERRIDES = {"marfa_ivanovna_sidorova_1830": ("ivan_petrovich_sidorov_1801",)}
FAMILIO_SOURCES = {
    "ivan_petrovich_sidorov_1801": [
        {"type": "case", "reference_uuid": "…", "comment": "…"},
    ],
}
```

- `KIN` (required) — a person's res_name on Geni, the one consolidation gives the person, and the Familio
  person's UUID, or `None` to create one. A res_name the village does not produce is an error, never
  dropped in silence;
- `PARENT_OVERRIDES` — a person's parents, where the records model them imprecisely: each a res_name of
  `KIN`, or the UUID of a parent who is on Familio alone; at most two, and they replace the parents the
  unions give;
- `FAMILIO_SOURCES` — a person's sources on Familio: a `case` (an archive case by its UUID) or a
  `catalog_person` (an entry of a справочник: its `reference_uuid` and `catalog_key`).

```
verso generate-familio-tf --village Степанчиково
```

`verso generate-familio-tf` runs the same translation as `verso generate-tf`, consolidation included, and
projects the people of `KIN` onto the provider's schema. It writes `<village>/terraform/familio/` (or
`--output-dir`):

| File | What |
|---|---|
| `familio_persons.tf` | a `familio_person` per person, with the parents who are in `KIN` (or `PARENT_OVERRIDES`) |
| `familio_marriages.tf` | a `familio_marriage` per union both of whose partners are in `KIN` |
| `familio_imports.tf` | an `import {}` for each person with a UUID |
| `familio_locals.tf` | the settlements' UUIDs, from the `familio` attribute of `places.toml` |

A parent outside `KIN` is left out, never left dangling. Each event of a person carries a comment citing
the record that documents it: their own birth or christening, burial and wedding, and every record that
states their age. A marriage cites the couple's own wedding or, when the corpus has none, the weddings of
their children that name them as parents. The module's `main.tf` — the provider and the backend, a state
apart from `terraform/geni/` — is written by hand; the command never writes it.

`--strict` refuses a DSL file that fails to import: its records, and the kin among them, would be
missing. `verso stale --familio` holds the committed module to what the command writes now
([drift and stale](geni.md#drift-and-stale)).

When consolidation folds a record into a person, a `KIN` key that named the record's own profile no
longer exists. `verso lint-kin` (FKN001) finds such a key without a translation, reading the config beside
the file, and names the person's res_name to write instead:

```
verso lint-kin Степанчиково/familio_kin.py
```

Without a path it reads `./familio_kin.py`. It exits 1 on a finding; FKN000 is a `KIN` that is not a
literal dict. `--json` prints the findings for a tool.
