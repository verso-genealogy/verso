# Records JSON

**English** · [Русский](records-json.ru.md)

The built records, written out as JSON without loss and read back in their place — the way to
the records without running Python (`verso.core.records`, schema v1).

```sh
verso export-records --village V [--out DIR]   # records/<village>/<YYYY>/<file>.json + index.json
verso records-schema --check | --write | --validate DIR
```

A GEDCOM file can be written from it: [GEDCOM export](gedcom.md).

## What is written

One JSON per DSL file: documents (record sets) → page runs → records → personas with roles
(`child`, `godparent2`, `member4`, …). Every node has `written` — the arguments its DSL call
passed, evaluated (a constant is its text) — and `derived`, every attribute the built object holds
besides: a surname inherited, the book's default status, the section's month. Enum values are
English codes (`male`, `daughter_in_law`). A day and a month are the book's, by the calendar it used — the
Julian until February 1918 — never converted; the checks read them so.

Field names are neutral (schema v1): a field keeps its DSL attribute's name unless the vocabulary
names its JSON key otherwise (`json_names`). Three rules make those names:

1. an event's day, month and year are one object — `birth`, `baptism`, `marriage`, `death`,
   `burial`, `divorce`, `record`, a roll member's `arrival` and `departure`: `{"birth": {"day": 3,
   "month": "january"}}`; a record's and a book's `year` stays `year`. So are the mark and the reason of a confession list
   (`confession`);
2. a name's forms are one object — `given`, `patronymic` (with `old`), `surname`,
   `maiden_surname`: `{"given": {"original": "Петръ", "modern": "Петр"}}`;
3. no abbreviation is left — `record_num` is `number`, `groom_marriage_num` is
   `groom_marriage_number`.

A group is one level deep. A person's slot has no key: it is a persona, named by its role, so the
ids do not follow the names. In `written` a field stands under its key when its attribute is renamed,
else under the parameter's own name. Schema v0 — the DSL's names — is read no more: an export
written before v1 is stale (`verso export-records` writes it again). The schema carries no interface
text; a field's or an enum's label is a key of the catalogs.

One table — the plugin's vocabulary — names every attribute of every DSL class; the encoder refuses
an attribute it lacks, so a new DSL field fails a test until it has a row, and then
`verso records-schema --write` writes `records-v1.json` again.

## Additions to v1 (all optional; `SCHEMA_ID` stays `records-v1`)

Every item below is additive: a reader that ignores unknown keys reads the new files, and the new
reader reads old files.

- **`verb` on an external-source card.** A card from `criminal_record`, `wwi_record` or `wwii_record`
  writes `written.verb`, because the three take the same keys. Replay builds the card with the named
  factory (`Vocabulary.verbs`); an old export without it replays when its keys fit one factory.
- **Wrapper values in `written`, and `written.context`.** What a wrapper set on a record — a section's
  month and year, a `page()`'s provenance and flag, a `book()`'s name — stands in `written` under the
  attribute's own key. `written.context` lists those keys (flat, as they stand in `written`); a value
  the call wrote itself is the call's and is not listed. `derived` no longer holds them. Replay hands
  the factory the call's keys and sets the listed ones on the record it built, so a file replays from
  `written` alone. A value equal to its field's default is not written, unless the field is one the record set
  gives a record that leaves it unstated (`Vocabulary.inherited`, the flag `reviewed`), its default is a value, not
  `null`, and the set holds another: a name-list entry's or a divorce's `reviewed` (default `true`) under
  `page(…, reviewed=True)` in a set of `reviewed=False` is written. A `null` is never written so. A consumer that edits a wrapper-set field edits it where the wrapper or the set holds it: the marker's
  entry stays. Only a key that a factory takes as a parameter can move to the call's side (drop it from
  `written.context`); a key no factory takes would be refused by decode and replay (`no_factory`,
  `param_spec`). Those are `book` and `inventory` on every metric kind; `archive` and `fund` on a marriage
  and a death; `church` on a death; `birth.month` and `baptism.year` on a christening; `case` on a
  census household.
  The review page's record (`record_view`) keeps the old shape — the wrapper values back in `derived`,
  `written` the call's alone — so the page is unchanged.
- **`written.wrapper`: a wrapper's value beside the call's own** (0.1.20). Where a record's call writes a
  field a wrapper around it also gives — `page="12"` inside `page("11", …)`, a record writing its months
  (or its year) inside a `*_month(…)` / `*_month_year(…)` section — the call's value stands, as in the DSL,
  and the wrapper's is kept under `written.wrapper`, grouped as `written` is: `{"page": "11"}`,
  `{"birth": {"month": "march"}, "baptism": {"month": "march"}}`. It says where the record stands: the
  `page()` around it, the section it is in (a christening's month is the one the section would have dated,
  a day before the birth's rolling it into the next month). Only the leaf of a `page()` and the month and
  year of a section are kept — not a `page()`'s provenance or flag, nor a `book()`'s name. The innermost
  wrapper's value is the one kept; a key the call did not write, or one no wrapper sets, is refused
  (`split_wrapper`). Replay and decode change no value by it and keep it on the record (`_wrapper`); the
  page run is the record's own leaf, as before. `record_view` drops it, as it does `written.context`.
- **`key` on a record node.** Optional, a non-empty string without `/`: the record's own key that
  outlives a corrected number or sex. It is a property of the stored node: the encoder never writes it,
  decode and replay ignore it, ids (`r1`) do not read it, and rebuilding a node from objects drops it —
  code that does so (a backend that stores nodes) copies it from the node it replaces.
  `verso.core.records.schema.check_keys(doc)` names the paths of two records sharing a key; decode
  refuses a malformed one.
- **`vocabulary` and `lang` in the file header.** `vocabulary` is `{"plugin": "ru", "version": 1}` — the
  plugin whose vocabulary the records are written in and its version — and `lang` the book's default
  language (BCP 47, `"ru-Cyrl"`). The plugin declares them (`Plugin.vocabulary`, `Plugin.default_lang`);
  a core without such a plugin writes neither. Decode refuses a vocabulary version newer than the
  enabled plugin of that name reads, naming both. The header is informational until a second plugin
  exists: a file naming a plugin that is not enabled is read with the enabled plugin's rules.
- **`note` on the file node and on record nodes.** The `#` comments of the DSL file, a list of
  `{"text": …, "anchor": {…}}` (the text is Markdown). `anchor.to` is one of: `file` (on the file node);
  `record` (the record below the comment); `argument` (an argument of a record's call or a person, `anchor.arg`); `field` (a comment at
  the end of an argument's line, `anchor.arg`); the `arg` of both is what the JSON names the argument:
  a person's persona slot as its id spells it (`godparent1`, `relative2`, `member4`), else the key of the
  argument in the record node's `written` (`birth.day`, a group's key dotted as `written.context` writes
  it) — a note whose argument the node has no such name for is the record's (`record`); `range` (on the
  first record of a run, `anchor.end` its last, `anchor.arg` the wrapper's name — `page`, `book`, `…_month` — for a wrapper's lead);
  `manual` (a note nobody bound, on the file node). A record is its place among the file's record calls in
  source order, the export's order. Binding, in short: a block directly above a record call, in its
  column and container, is the record's; the lead above a set's first wrapper is the file's; a block
  above a later `page()`, a `*_month()` or a `book()` is a range with that wrapper's name; a group heading
  (a range of numbers or in brackets) is a range over the run, never past the last record of the record set
  (the `*_records(…)` call) of its first record. Commented-out code is no note: a block that parses as Python
  and calls a function by an ASCII name (`birth(…)`) or imports or defines (`import`, `def`, `class`) is
  left out; prose that merely parses («Восприемник: Петровъ», «TODO: recheck», «Иван = Пётр») is a note. A `#` at the end of a line that two records' calls share is `manual`, not guessed. Where the text cannot promise the order
  (a record call in a loop, a comprehension or a `def`, a factory under another name) every note of the
  file is `manual`. The core also checks the plugin's counts: if the plugin's record count, or the number
  of a record at some place, is not the export's, no note goes on a record — each goes on the file as
  `manual` and `Exported.unbound` names the file and why. Notes are invisible to replay and to the
  graph; the encoder never writes them, and editing a comment makes the export stale like any DSL change.
- **`ai_note` beside `note`, on the same nodes.** An AI's notes: the DSL writes each of their lines `# ai: …` (the
  mark, then one space and the text; `# ai:` alone for an empty line), and the export puts them under `ai_note`, the
  researcher's (unmarked) under `note` — the same shape and anchors, each list in the file's order. A run of `#` lines
  is cut where the mark changes before it is bound (an empty line takes the kind above it), and every piece binds as
  the run would: an AI's note and the researcher's right above one record are both that record's. The mark is exact:
  `#ai:`, `# AI:`, `# ai :` are the researcher's text (dsllint NTE002 says so). `verso notes mark-ai` marks a corpus's
  notes, and where `verso.toml` says `[notes] ai_marked = true` an unmarked note must be in the researcher's list
  (`[notes] researcher`, `verso notes accept`) — dsllint NTE001.
- **`reviewed` on a divorce.** `divorce(…, reviewed=)` and `divorce_records(…, reviewed=)` resolve the
  flag as the other kinds do. The records JSON writes it as it writes a name list's entry's, not a birth's: the
  vocabulary's default is `True` and is written nowhere, so a divorce book that never names the flag exports byte for
  byte as before, and an old export reads as reviewed. A `False` stands where a birth's does — the call's own in
  `written`, a `page()`'s or the book's in `written` under `written.context` — and a held divorce's `review` is
  `held`. A `page(…, reviewed=True)` inside `divorce_records(…, reviewed=False)` is written as the entry's is: the
  default, which is not the book's, under `written.context`.
- **`listed`: which held lists hold a record.** `review` says what it always did — `reviewed`, `held` (unreviewed,
  kept off Geni) or `on_geni` (unreviewed, on Geni's list). A record that a list other than Geni's holds — Familio's,
  `unreviewed_on_familio.tsv` — also writes `listed` beside `review`: every list that holds it, by target, in the
  review ratchet's order (`["familio"]`, or `["geni", "familio"]` with `review: on_geni`). A record on Geni's list
  alone writes none, so the export of a village without another list is what it was. The export reads every list
  (`ratchet.HELD_LISTS`), and Familio's is an input of the index where it stands. Decode and replay put each mark
  back (`on_familio` beside `on_geni`) and refuse a `listed` that does not agree with `review` or names a list the
  library does not know. Read back in the DSL's place, a module is handed Geni's mark alone, as before: a walk sets
  Familio's where it asks for that list (`village_modules(lists=…)`), as from the DSL, so a record on Familio's list
  alone never reaches Geni's translation.

## Compatibility and reading an old export

A consumer that validates against the **previous** closed `records-v1.json` rejects a file carrying
`note`, `ai_note`, `key`, `vocabulary`, `lang`, `listed`, `written.context` or `written.wrapper` (the schema is closed on those
nodes), and
every external-source card node, since it carries `verb` (the 0.1.15 schema says «'verb' was
unexpected»), a divorce or a divorce book that writes `reviewed` (a divorce book that never names the flag writes
none), a divorce that writes `source_date_error` or `calendar_note`, and a divorce whose `marriage_date` is an
`EventDate` (an object where the field held text) — the decoder of an older release refuses it too, with no word of the vocabulary's version, which stays 1: take the schema from the release that writes them (`verso records-schema --write`).

An export written before these additions reads as it always did: no `vocabulary`/`lang` means none is
checked; wrapper values found in `derived` with no `written.context` are read as the wrapper's
(`context=True`, the default of `replay_file`, which also handles a value the call wrote and a wrapper
later changed; `context=False` rebuilds from `written` alone and is for files whose context is in `written`); a card without `verb` replays when its keys fit one factory, else `ReplayGap`. To get the new
keys into an old export, export again (`verso export-records`).

**A known limit, until 0.2: a wrapper's field the call wrote as `None`.** A call that writes, as `None` in so many
words, a field a wrapper sets and `written.context` would otherwise carry (`birth(…, year=None)` inside
`birth_month_year(…)`, `listed_person(…, reviewed=None)` inside `page(…, reviewed=True)`; a record's leaf is not one,
its page run gives it) leaves the wrapper to fill it, as if it had not written it. The export keeps the call's `None`
in `written` and the wrapper's value in `derived` alone. `decode_file`, and `replay_file` and `replay_record` with
`context=True` (the default of `replay_file`), read the record right. A rebuild from `written` alone builds the field
the factory's way, unset or the set's value (its flag, a census's record day): `replay_file(…, context=False)`,
`replay_record` with its default `context=False`, a store that keeps `written` alone, and the readers of one record
that replay it so (`on_json.lint_record`, the signals of one record) even when the node carries `derived`. Apart from those, a `book()`'s
priest written as `None` comes back with its value but without the call's `null` from every replay, `context=True`
included, so a re-export of a replayed file drops it; `decode_file` keeps it. One key cannot hold both values, so
the fix is an addition to the format; until then, leave such an argument out rather than write it as `None`.

## A book without a DSL source

A book started where no DSL file exists — on a review page — is a records JSON from its first day.
`verso.ru.records.blank.blank_book(BookSpec(...))` writes it: one document and no pages, made by the record set's own
factory (`birth_records`, `marriage_records`, `death_records`, and `census_records` for a revision list or, with
`preset="confessions"`, a confession list — the vocabulary `CONFESSION_LIST` on the same factory) without any record
and without `reviewed`, so what is typed into it is read as it is typed. Replayed, it is the object the factory builds.

- `sha256` is `""`: «there is no DSL source». It is the sign of such a book, and no reader compares it with a file.
- `file` is the path the DSL file would have had, `<year>/<word>_<fund>-<inventory>-<case>[_<part>].py`; nothing is
  there. `<word>` is the kind (`births`, `marriages`, `deaths`, `census`), `confessions` for a confession list. The
  schema does not change.
- The book lies at `book_path(spec)`, `<locality>/<year>/<word>_<fund>-<inventory>-<case>[_<part>].json`, the variable
  being `<word>_<fund>_<inventory>_<case>[_<part>]`. A metric book's id has no part (rule `r1` takes one from a roll's
  `archive_suffix` alone), so `part` only tells two books of one shelfmark apart in the path. A roll is the other way
  round: its part is `archive_suffix`, in the path and in the id, and `part` is refused.
- A roll's own fields — `preset`, `prev_revision_year`, `female_previous_age`, `district`, `volost`,
  `archive_suffix` — are refused on a metric book, and `prev_revision_year` and `female_previous_age` on a confession
  list. On a roll each is checked as the value it is: a whole year before the book's, `true` or `false`, a text. An
  empty `district`, `volost` or `archive_suffix` is not given: the path and the header hold none.
- `BlankError` refuses a year outside 1700–1930, an empty fund, inventory or case, an empty parish, a `/`, `\` or `..` in
  a field of the path or in the parish (which the id writes between its `/`s), a path field (fund, inventory, case, part,
  archive_suffix, locality) or the parish with spaces at its ends or a control character, a locality that is empty, `.`
  or `..`, defaults the record set does not accept, a kind that is not births, marriages, deaths or census, and a roll's
  field as above. It is a `ValueError`: `str(exc)` is the message in the library's language, `exc.key` the
  catalog key and `exc.params` its parameters, for a caller that says it in its own language (`BlankError(key, message)`
  with a ready message still works, `params` then empty):

  | `key` | `params` |
  |---|---|
  | `records.blank.kind` | `kind` |
  | `records.blank.year` | `year` |
  | `records.blank.shelfmark` | `fund`, `inventory`, `case` |
  | `records.blank.parish` | none |
  | `records.blank.path` | `value` — the offending field |
  | `records.blank.defaults` | `error` — the record set's own refusal |
  | `records.blank.roll_field` | `field` — a roll's field on a book it does not apply to (or `part` on a roll) |
  | `records.blank.roll_value` | `field`, `value` — the field and its value as Python writes it (`'1834'`) |
  | `records.blank.prev_revision` | `previous`, `year` — a previous revision not before the book's year |

<a id="ids"></a>

## Ids — the rule `r1`

A record is named as it is cited:

```
r1:<village of the book>/<fund>-<inventory>-<case>[;<part>][/<year of the book>]/<kind>/<m12|f23|12>
```

a persona as the record's id with its slot (`…/godparent2`), a repeated number with `~2` in export
order, a record with no number `_1`, a card `r1:<village>/card/wwi/<key of its catalog address>`.
A document (a record set) is its book's id, `~2` from the second set of one book on; a set of cards states no
year and takes its file's (`r1:<village>/card/1941/cards`), so it is counted among the sets of its year alone —
an export of some of a village's years numbers it as the whole village's does. What `r1` promises is a record's
id; a document's id names a set within an export.
A corrected name moves no id; a corrected number, sex or shelfmark does. `~k` and `_k` are counted
in export order (years, files by name, records in file order). A record that states a tag (`tag="февр"`) is
cited by it instead and counts nothing — `m1~февр`, `m_a`; a set that states one is `<book>~<tag>`. So a group of
repeats whose first record states no tag and each other its own keeps every id when a record put into it states its
own tag; one put in untagged before the first would take the first's id, so the record put in is the one to tag.
A tag is named once in a group: a second is refused. So is a number spelled as a numberless record's (`_1`): it
would take that record's id. Counted ids (`~k`, `_k`) are counted across the files of the whole village: a reader of
one file, or of one year, counts its repeats among themselves alone, and a tag is what keeps the two alike.
A tag is short text with no `%`, `/`, `~`, `;` or space, and not all digits. A persona's role is escaped as every
segment is (`%`, `/`, `~`, `;`); a document's repeat is read off its kind (`…/cards~2`). Each segment is in NFC: a Terraform
address keyed by the id reads its key so. `r1` versions the rule, not the
schema. The facts layer names its personas by the same ids, and the review page takes one as a
link.

## The sync reference

A corpus and a Verso server hold the same records, and each may run its own version of this library. The server counts the
ids and writes the nodes of a record typed or moved on its page without the DSL. The sync reference is what both sides hold themselves to: a
set of small cases shipped with `verso-ru` (`verso/ru/records/sync_reference/*.json`), each with what this library
makes of it.

A case is a village of invented records:

- `files` — its DSL files, a list of lines each; `roles_by_sex` — whether it names its godparents by sex;
- `expected` — for each file, its record sets and records as the export writes them: the ids, the leaf, `review`,
  `written`, the personas. `derived`, `label`, `written.context`, `written.wrapper` and `written.reviewed` are left out: they
  are computed again, or say how a value came to be written;
- `steps` — acts done one after another, each with the files it changes (`null`: a file that is gone) and the `expected`
  after it. `op` says the act: `insert`, `edit`, `move`, `remove` a record (named by its id: before the act, and `becomes`
  after it), `rename` a book, `create` a record typed on a page, its `fields` by the paths of
  [the interface's schema](#the-interfaces-schema).

Verso's tests do each step in each of its stores and compare what they hold with `expected`.
So a release of the library whose rules Verso does not keep yet is red in Verso's tests on the change that takes it, not on the server
that refuses a village's push.

```sh
make sync-reference            # the cases are what the library makes; in make ci
make sync-reference write=1    # write what it makes: a new case's expected, or a rule's change
make sync-reference base=REV   # the set only grew since REV
```

**A new case** is a file with `about`, `village`, `roles_by_sex`, `files` and `steps`, each step with an empty `expected`;
`write=1` fills them. Read what it wrote: it is what the library does, not yet what it should. A rule of the ids or of the
nodes that no case holds gets one. If the change that adds the case also changes the rule, write the `sync` fragment by hand:
no `expected` moved, and nothing asks for it.

**A case is never rewritten**: a new input is a new case, a new step goes last. An `expected` that moves is a change of
the rules, and `base=REV` asks for a fragment `changelog.d/<name>.sync.md` of its own that says what changed: «Sync rules changed: …».
The release writes it into the version's entry; an entry of a version without one says «Sync rules: unchanged.»
(from 0.1.105): nothing the set holds moved, and nobody said otherwise. A changed line means: take this version into Verso first, or the villages whose records it moves wait for
the server's update.

## Reading the export in the DSL's place

`VERSO_RECORDS=<root>` makes the pipeline read each file's record sets from its JSON: every reader
of the corpus reads the export unchanged. A stale export stops the program — a DSL file changed,
added or removed since; a JSON missing, broken or from another export; another schema; or a changed
input of the derived values (the names tables, the review list, the corpus's statuses — `statuses.toml`, or
`statuses.py` with the library's code). Set it per
command, never `export` it; Terraform generation refuses it outright and is built from the DSL only. Three checks
load the DSL files themselves and do not read the export: `verso death-age`, `verso sibling-spacing` and
`verso stale-claims`.

### The index (`index.json`)

Each village's export has an `index.json` beside its years: `schema`, `village`, `files` (each DSL file's
path in the village → its SHA-256), `skipped` (a file that did not load → why) and `inputs`, what the derived
values rest on besides the DSL, each key → its file's SHA-256 (`""` for a file that is absent):

- `code` — the library's code (the core's and each enabled plugin's packages) and, where the corpus holds its
  statuses as a module, its `statuses.py`;
- `unreviewed_on_geni.tsv` — the village's review list, in the village's directory;
- `unreviewed_on_familio.tsv` — Familio's review list, in the village's directory; the key stands only where the file
  does, so an index of a village without one reads as before;
- `names/<table>` — each names table, in the workspace's `[names] dir`;
- `corpus/statuses.toml` (0.1.20) — the corpus's statuses as data, in the workspace's `[corpus] dir`; the key
  stands only where the file does, so an index of a corpus without it reads as before.

A reader that checks an export against its source resolves each key by that list. `corpus/statuses.toml` lies
under the corpus directory, not under the village: verso-app 0.5.1's importer read every key but `code` and
`names/…` as `<source>/<village>/<key>`, so an import with a source root from a corpus holding `statuses.toml`
read as stale (fixed in verso-app 0.5.2).

### Person folds (`persons.json`)

A village that writes its person folds (`<village>/persons/*.py`) gets a `persons.json` beside its `index.json`
(schema `persons-v1`, `verso.core.folds.codec`; the JSON Schema is `persons-v1.json` beside the codec). The export
loads the folds and checks them against the records it has just written: a fold that does not resolve stops it.

- `persons` — each `person(…)`: its `id`, the `file` and `line` it is written on, its `mentions` (`{"id", "slug"}`,
  or `{"record", "role", "pin"}` for a person a record implies without writing), what it says beyond them as
  written (`written`: each value `{"kind": <class>, …}`), and its `#` comments (`note`);
- `different` — each `different(…)`: its `items` (`{"id", "slug"}` or `{"person"}`), `file`, `line`, `note`;
- `notes` — the comments bound to no call (a file's header), by file;
- `inputs` — its own: `code` (as `index.json`'s), `index` (the SHA-256 of the export's `index.json`) and `files`
  (each fold file → its SHA-256). `index.json` does not change when a fold does.

With `VERSO_RECORDS` the folds are read from `persons.json` in place of `persons/*.py`, and checked against the
records read from the export; a `persons.json` whose inputs are not the folds' any more — a fold file changed, the
export written again, the library changed — or one missing beside a `persons/` stops the program (`StaleRecords`).
The village's Geni layer (`geni.py`) is never exported.

## A single record

`verso.core.records.encode.encode_record(record, record_id, record_set=…)` writes one record as the export
writes it under its record set, given that set; `record_set=None` says there is none, and then a page's flag equal
to its field's default but not the set's is left out (a view's node, not one to store). Left out, the keyword is
`None` and warns (`DeprecationWarning`); it is required from 0.2. The review page's view of a record
(`verso.ru.dsl.view.record_view`) is that record and three things the JSON does not say: `consts`, the
paths the source writes as a constant of a catalog (`{"mother/status": "PEASANT_WIFE"}`); `opaque`, the
paths it writes as an expression (`relatives=ROWS`, `age=2 + 3`), which no edit reaches; and
`version`, the hash of the record's call. `value_at(record, path)` reads one path of a record:
`written` where the source writes it, else `derived`.

A record that has no source — only its JSON node, as a folder of records JSON keeps it (`written` alone,
no `derived`) — is viewed by `verso.ru.dsl.view.node_view(built, node, record_id)`, with `built` the object
`replay_file` made of the node. It gives the same `record` and `consts`, read off `written` by the catalogs
(a status or a cause is a constant when the JSON holds it as an object; of constants that spell one text the
one that sorts last, as the linters on JSON name it), an empty `opaque` (there is no expression in JSON) and no
`version`: a store keeps its own. A constant the file defines itself, or a marital status written as text,
is not told from a literal. A file-level alias of a catalog constant (`GM = GOSUDARSTVENNYJ_PEASANT_MALE`, then
`status=GM`) is not told from the constant either, and the JSON keeps only its text: `consts` names
the constant that sorts last of those that spell that text (`STATE_PEASANT_MALE` here), which is not always the one
the alias names, and never a literal.

## A record on its own

A store that keeps one record per row rebuilds and checks ONE record per edit, not its book. A record is a
function of three things: its `written`, its record set's header (the set's node without its `pages` — its `written`
holds the book's defaults, the parish, `civil`, `reviewed`) and two counters its place in the set gives it. So the
store needs to know, for each record, the header, the leaf the record stands on (`page`) and its `Position`.

```python
from verso.core.records.replay import Position, position_values, replay_record

record = replay_record(node, header=header, page="12об", position=Position(ordinal=4, members_before=17))
position_values(node, position=Position(5, 21))     # {"index": 6}, or {"members[0].record_number": 22, …}
```

`replay_record` builds the record through its set's own factory, so the book's defaults, the clergy's parish and the
`on_geni` mark apply as in the book, and then sets the counters. The result equals the record `replay_file` makes of the
same node inside its book, once the position is given and both read with one `context`. Their defaults differ (`replay_record`'s is `False`,
`replay_file`'s `True`), and at the defaults the two part on a wrapper's field the call wrote as `None` ([the known
limit](#compatibility-and-reading-an-old-export)) and on an export of before v1.x, whose wrapper values only `derived`
holds.

The counters are the whole of a position. `Position.ordinal` is the record's 0-based place among the records of its set,
in the order of the export; it gives a list entry's and a card's `index` (`ordinal + 1`). `Position.members_before` is the
running number a roll has reached before this двор — a household's members are numbered across the roll (№ п/п): a
hidden member takes no number, a member that writes a whole `record_number` of its own keeps it and the count goes on
from it. `position_values` gives the same numbers as paths in the record's `derived` (`"index"`,
`"members[3].record_number"`, a member's place counted from 0) without building anything, and gives nothing for a
member that wrote its own.

A position changes only by a structural act — inserting, removing or moving a record, or editing a member's whole
number: an edit that changes no record's place changes no other record's counters. After the act the store rewrites the
counters of the records after the one acted on, which is what `position_values` is for. Nothing else a record holds
depends on its neighbours.

## The interface's schema

`ui-v1.json`, beside `records-v1.json`, says how a page draws and edits a record: for each kind
of record its fields in order, each with its `path` (its JSON key), its `type` (the vocabulary's:
`text`, `texts`, `integer`, `boolean`, `age`, `date`, `enum`, `catalog`, `ref`) and its `label`; its people's slots
(`godparent` 1–4), the slot a record's field is drawn beside (`row`) and
the shorter label it may have there, where the slot says whose it is (`row_label`: «возраст» for «возраст жениха»), the one-click adder a slot or a
record's own field offers while the record has none (`quick`, its words a label: «+ восприемник»,
«+ причина смерти»), what the field is for where its label alone does not say (`help`, a label too, shown on hover), its lists of entities as groups
(`relatives`, `members`) with their items' fields (below), its dates (`events`), and what a new record opens
with (`draft`); a person's fields; each enumeration's members with their labels (and, in an enumeration whose hints name some, `single`: a
relation one person has one of — a father, a wife; RLA004 reads it); a book's fields, its
defaults and its flags. A label is a key of the plugin's catalogs (`ui.*` of `verso.ru`), never a text:
the page renders it in its language.

Three keys stand only where a kind has them. `sections` — the record's own fields a page draws after its people, each
part under a rule of its own (`{label, fields}`: «Служба» — the rank, the unit). `source` — a kind whose every record
has a source of its own, a catalogue's entry: the fields of its shelfmark (`fields`), its page on the web (`link`) and the field that names its scans (`scans`);
a book's shelfmark is its book's. `verbs` — a kind several calls make (`written.verb`): by the call, its `label`
(«Первая мировая»), the fields it does not take (`without`) and, for an enumeration of several classes, the one whose
members are its own (`enums`). A shorter label (`row_label`) stands in a section too.

A group says how its items are drawn, where its hints give it. `view: "table"` with `columns` — a table, a column per
field. `layout` — the fields that share a line. `pairs` — two fields, the second of which says nothing without the first
(`secondary_role` and whose it is): drawn together, and a page that opens one opens both. A field of a line or of a pair may
have the shorter label too (`row_label`: «причина» beside «исповедь и причастие»). The first field of the line keeps its full
label there, and its shorter one («отметка») is for the menu, under a section's title that says the rest. `menu` — what an item's «+» offers, the
whole of it: a list of columns, each a list of sections (`{label?, fields}`), a field of the item by its path, one of its
person as `person.<path>`, a date by its first part. A field the menu leaves out is offered nowhere and shown where a record
writes it; the second of a pair is opened by the first.

A field may say whom a «+» offers it (`offer`): a person of one sex (`gender`), not one in these roles (`not_in`), in a book
whose reading says yes (`with`) or no (`without`) — `previous_age`, which a revision has and an исповедная роспись has not:
so arrival and departure are a revision's, and the mark of confession a confession list's. A section none of whose fields
is offered is not drawn.

A `date` is one field, whatever the date says: `verso.ru.records.dates` writes the JSON's object as the words of a book —
«21 марта 1915», «21–23 марта 1915», «около 1915» (`date_text`) — and reads what is typed back into it (`date_node`,
None where it is no date). `texts` is one text or a list of them, as the call takes it (`scan_file`); a list of one is written as
the text.

A new record of a metric book starts with a number from `verso.ru.numbering.next_number`, the one rule
the DSL's skeleton (`verso.ru.dsl.source.insert`) and the App's records share. A book — a `book(…)` of a
record set that holds several, else the record set — is numbered by sex
once both sexes have a № 1 among its records: the new record takes the previous number of its sex + 1
(1 where its sex has none yet); `numbered_by_sex` says which kind a book is. Any other book, and a record of no sex, takes the neighbour's + 1 (− 1
put before it). A sex given to the new record renumbers it, unless a number is given with it.

It is built, not written — from the vocabulary and the plugin's hints, `verso/ru/records/ui-hints.toml`
(`Plugin.ui`), which give the order, the labels and what the vocabulary does not say — and checked
against them: `python -m verso.core.records.ui --check` (`--write` after a change). A field the
vocabulary gains fails the build until the hints place it or hide it.

A path addresses one value of a record: a record's field is its key (`birth.day`), a person's field
`<role>/<field>` (`groom/given.original`) or, in a numbered slot, `<role>/<slot>/<field>`
(`godparent/2/surname.original`), and an item of a group `<group>/<n>/<field>`, `n` its place in the
source from 1 (`members/3/age`; its person's fields `members/3/person/given.original`).

A book offers what a new book of its set can be made as (`presets`: `[{name, label}]` — the census's `confessions`,
the `preset` of `BookSpec`). A group may be drawn otherwise than item by item: `view` (`table`) with its `columns`, the
two together — an item's field or its person's (`person.given.original`). A kind's `rules` are what a page runs on its
own fields: `follows`, `late`, `shown_when`, `renumber`, `ref_choices`, and, on a household, four suggestions as it is
typed, which never write into a record:

- `ref_hint` — whose a son, a daughter or a wife is (`path`, the field it fills: `ref_member`): a child of the
  `children` roles, the nearest man above of the `parents` roles with a wife in the household and at least `min_gap`
  years older, his wife above the child too where `spouse_above` is true (in a confession list a man's children follow his wife; a roll that
  lays its men first loses the hint of a grandson written above his mother); a wife
  (`spouse`), the nearest of them without one, at least `min_husband_age` and not more than
  `max_wife_older` years her junior. Both ages written, or no hint.
- `patronymic_hint` — a member of `of_role` (a brother) written with no patronymic (`path`, a person's field) takes the
  patronymic of the member his reference names, of the `from_role` member (the head) where none is written.
- `age_gap` — a member's two ages off the revision gap by more than a year, as CAI002 reads them: `gaps` is the
  revision chain (a roll's year → its previous revision's), read where the roll writes no `prev_revision_year` of its own,
  `prior_comment` the comment's marker of the previous age.
- `number_series` — the number the source itself gives a member (`path`: `source_number`), counted apart by sex, in a
  book whose reading `without` says no (`previous_age`: an исповедная роспись). An empty one is suggested the next of
  its sex after the last written above it; a written one that does not follow that count is marked. No number, and no
  place in the count, for a member the roll does not name (`hidden`); no answer past a member whose sex is not known.

A rule names every item field it reads: `renumber` its `number` and `refs`, `shown_when` its `when.gender_of`, the
hints theirs — `role`, `number`, `age` (`ref_hint`); `role`, `number`, `ref` (`patronymic_hint`); `age`, `previous`,
`departure_year`, `departure_reason`, `hidden`, `comment` (`age_gap`) — so a page reads a member through the rule's
paths alone. `number_series` names its `path`, `role` (the field a member's sex is of) and `hidden`. The library's answers are `verso.ru.records.household_hints`, which read the same keys. A key the build
cannot read is refused: `records.ui.unknown_rule_key`, `rule_not_table` (a table that is not one), `rule_bad_value`
(a key missing or holding the wrong kind of value), `unknown_path` (a field the group lacks), `bad_view`, `bad_preset`.

## Linters on records JSON

`verso.ru.linters.on_json.lint_records(data, codes=…, workspace=…)` lints a records-v1 file node as
`dsllint` lints its DSL source, code by code: the same code, variant and params and the same token, a
finding addressed by the id (rule `r1`) of its record — or of its book, for what the book writes —
instead of a line. A held record (`reviewed=False`) is linted like any other. It is for a reader that
has the JSON and no file; `dsllint` stays the check of the source.

```python
from verso.ru.linters import on_json
found = on_json.lint_records(data, codes=on_json.SUPPORTED, workspace=root)
# [Finding(code, variant, record, params, token, level), …]
```

`codes` is a collection of codes, not a `str` (`TypeError`: «NAM001» would ask for six codes). When it asks for
any, the input is checked first, as `replay_file` checks it: anything but a mapping of schema `records-v1`
with a list of documents (each a mapping), or with a header vocabulary newer than the plugin's, is a
`FormatError`, for a code that reads no replay too. A v0 export, `{}` or a list never reaches a rule.

It answers every code of `hosted.toml` (121) except the 12 that are the form of the source text and the 10 of a names layer.
`on_json.SUPPORTED` lists the 95 codes that have a rule: the 99 left, less the four
positional ones that fold into a keyword code (below). `hosted.toml` gives each code a class, a level
and what it needs, and marks the 19 whose finding is a redundant argument — a written value equal to the one
the record inherits — with `redundant = true` (`hosted.readiness()[code].redundant`; every one is `derived`,
the positional codes folding into one included).

### One record, one set

`lint_record(node, header=…, page=…, position=…, codes=…, workspace=…, file_in_scope=…, run_levels=…, ages=…)` runs
the same rules over one record and its set's header (the record built alone, see «A record on its own»), and
`lint_header(header, codes=…, workspace=…, file_in_scope=…, ages=…)` over a set's header. Every finding of a file is addressed to
a record or to a set, so the findings of `lint_record` over a file's records and of `lint_header` over its sets are
those of `lint_records` — by code, variant, params, token, level and id; not for a wrapper's field the call wrote as
`None` ([the known limit](#compatibility-and-reading-an-old-export)), which `lint_record` answers from the record
unfilled, with no `Unsupported` to say so. `hosted.toml` gives each code a `scope`
(`hosted.readiness()[code].scope`): `record` (96 codes — one record, or one двор, with its set's header; the findings the
same rule addresses to the book, like a default status written in the old orthography, are `lint_header`'s), `set` (ZGS003,
a finding about the header alone, and CAI006, about a roll's ages as a whole: `lint_record` refuses both by name), `file` (ULC001, which fires only in a file where some
set names a parish the corpus's places know: `lint_record` and `lint_header` take that one fact as `file_in_scope`, which
`places.file_in_scope(headers)` computes from the file's set nodes) and `source` (the 12 codes about the text).
A roll's ages are judged as a whole: `on_json.roll_ages(document)`, asked of the whole roll, says whether they contradict
the year of its previous revision, and `ages=` hands its answer to `lint_header`, which then gives CAI006, and to
`lint_record`, which then gives no CAI002 on such a roll. Without `ages=` a record answers CAI002 by itself, CAI006 is not
answered, and on such a roll alone the findings are not those of `lint_records`.
RVR001 is the one code whose finding on a record reads other records: a record's own `reviewed=` is redundant only
if its page run holds an unflagged record built with the set's level, so it reads the review levels of the record's page
run. A store passes them as `run_levels` (the `reviewed` the run's other unflagged records show,
`on_json.review_level(node, built)` of each — a kind whose default `True` is written only where the set holds
another, a divorce or a name list's entry, shows it, also in a node written without its set where a set's `False`
filled the replayed record; an empty collection when the run holds none), and `lint_record` refuses RVR001 asked without it (`Unsupported`,
`on_json.needs_run_levels`) rather than answer from a run it cannot see. So "a record is the unit" holds for linting
except here: when one record's review level changes (its `reviewed=` written or removed, a `page()` flag), re-lint the
records of its page run for RVR001 only — the findings of every other code stay with the record.

### Four classes

- **`written`** (42) — what one record's calls wrote, read from the node's `written` by the factory's
  parameter (`FileView.written`: v1's grouped, renamed keys back to the parameters), and the library's
  own tables.
- **`derived`** (21) — what the factories and the wrappers derive: a death's days from its section, an
  argument written equal to what the book's defaults or the family give (the redundant-kwarg codes), a
  record's `reviewed=` equal to its record set's. The rule reads the objects `replay_file` builds from
  `written` alone (`FileView.replayed`), once per file. An export without `written.context` (from before
  0.1.16) is refused (`Unsupported`, `on_json.no_context`), and so is a file no factory can rebuild
  (`on_json.not_replayable`). The refusal does not discard what the call could answer: the `Unsupported` carries
  `findings`, those of every requested rule that reads no replay, leveled as a call that succeeded levels
  them, and `unanswered`, the sorted requested codes whose rules asked for the replay and were refused. A code is
  in `unanswered` exactly when asked alone it is refused; a derived code whose rule has no record to read in this
  file is answered (with nothing). A returned list is therefore whole, and a refusal is the only report of what
  is missing.
- **`context`** (26) — data outside the record: the book (a record set's `written`: its village, year,
  `civil`, defaults), the corpus's estates and places, the names tables. The
  row's `needs` says which of `names`, `places`, `estates`, `book`, `file` the code reads. A code of another class
  that asks the names table all the same — it reads a name, or replays the file, which builds its
  persons from the table — says `names` too.
- **`source`** (4: SLC001, SLC002, CML001, IMP001) — the form of the source text, which a file has and
  the JSON does not. `lint_records` refuses them by name (`Unsupported`, `on_json.source_code`); so it
  does a code of no row or no rule, that is, no such linter code (`on_json.unsupported`). A code is never skipped
  quietly.

### Levels

A finding's level is its code's severity in `hosted.toml`: `refuse` (a hard check of `dsllint`) is
`"error"`, `warn` (an advisory one) is `"warn"`. Two cases lower an `"error"` to `"warn"`, because
what the rule found rests on a partial reading:

- **No names table.** A workspace that configures no names lexicon (no `[names] layers`, and no `names.csv` in a file of schema ≤ 5) gives a code whose `needs` holds `names` a
  warning, never a raise. A name the rule cannot look up is taken as valid, a sex as not known, a
  patronymic as agreeing, so the finding that rests on it is not made — and a rule that needs the
  replay finds nothing more (`NoReplay`: the persons it builds are validated against the table). Any
  other workspace error — no workspace at all — still raises.
- **No estates.** The same for a code that needs `estates` in a workspace without the corpus's
  `estates.toml`: it has no landlord, owner alias or parish rule to read.

### Positional codes fold into their keyword code

The export keeps a call's arguments by parameter, so it cannot say whether an argument was written by
position or by keyword. A code that tells the two forms apart answers as one on JSON: `hosted.toml`'s
`as` names the keyword code a positional one folds into — BRD002 into BRD001, BRD004 into BRD003, CRD003
into CRD002, CRD006 into CRD005 — and `forms` the variants of the source that the JSON speaks as the
keyword's (`said` → `read`, params renamed or unquoted; DRA002's `redundant_positional` is its
`redundant`). `hosted.fold(code, variant, params)` applies them to a finding of the source: the one
place where the two forms are one. `lint_records` and the oracles read the same table: the oracles fold the
source's findings through `fold`, `lint_records` asks the keyword code through each row's `as_code`. A folded code asked
for answers its `as` code's findings, spoken as that code: `codes=["BRD002"]` returns BRD001 findings,
never a silent empty list.

### The workspace is an argument

The tables a rule reads — the names, the estates, the places, the landlords' statuses — are those of
`workspace=`, entered for the call; `None` is the current workspace. A name is unknown to the table of the
workspace the file is linted in, which is not always the one that wrote it. A hosted caller passes its workspace explicitly, so
a finding never depends on an ambient one.

**Calls are not thread-safe.** Entering a workspace pushes it on a process-global stack
(`verso.core.workspace.use`), and the tables of status constants are cleared through a process-global hook
(`workspace.on_change`): two calls at once, in threads of one process, can read each other's workspace. Serialise
the calls, or run one per process.

### Where the JSON and the source differ

Same codes and params, not always the same count or the same name in a fix. Each class below is spelled
out, with its reasons, in the docstring of the module that holds it (`verso/ru/linters/on_json/`), and
none is in a real corpus today:

- *Argument form.* A keyword and a positional argument are one in `written`; a few checks read some keywords
  alone (`birth_year`, `departure_reason`, `secondary_role` of a member), and the JSON is the stricter reader
  (`census`, `names`; the folded codes in `redundancy`). PM001, PM002, AGE001, AGE002, MRA001 and DRA001 read
  a positional argument as the keyword since 0.1.18, and agree.
- *A value held in a name.* `AGE = 5`, `YEAR = 1858`, a `person()` bound once and used twice: an identifier or
  nothing to a check, a value to the JSON — one finding there, one per record here (`common`, `events`,
  `names`, `estates`, `redundancy`).
- *`RecordDefaults` is written whole.* `status_groom` is derived from `status_male` and the export cannot
  say if the author wrote it: one finding fewer for SOR001, ZGS004, VSR001 (`common`, `estates`,
  `redundancy`).
- *Merged `page()` calls.* The export joins consecutive records of one page, so RVR001 answers what the
  export shows, and only where it cannot be wrong; the `page_*`, `inner_page_*` and part of the
  `inner_records_*` variants are the source's alone (`redundancy`).
- *Aliases of one constant.* Several status or cause constants of one text: the JSON names the one that
  sorts last, `dsllint` the one the author wrote — only the name a fix offers differs (`estates`,
  `redundancy`, `names`).
- *No table.* The two levels above, no names table and no estates (`names`, `estates`, `redundancy`).

### How agreement is held

The rules are not asserted equal to the checks; two oracles compare them, both over the multiset of
(code, params, variant, token) per file, the positional codes folded by `hosted.fold`, the line left out
(an id stands in its place):

- **The samples** (the library, `tests/test_linters_on_json_samples.py`): every DSL text the library's tests
  handed a check (`tests/data/linter_samples/`) and the texts invented for a code none reaches
  (`tests/data/on_json_samples/`) is run through `dsllint` and, encoded to records v1, through
  `lint_records`. The test is parametrised over `SUPPORTED`, so a code added to the registry is judged at once; a
  sample that does not load is counted, and the count of those that do is a ratchet. The few forms the JSON cannot
  show are declared in the test, by code and variant.
- **The corpus** (the corpus oracle, kept with the corpus): every DSL file of a real corpus's
  villages, `check_file_json` against `lint_records` over `SUPPORTED`. On 0.1.17: 85 distinct codes, 0
  differences over its files, 278 findings from 14 advisory codes (the other 71 are
  silent on the corpus, so the samples are what judges them), no linter crash. `lint_records` over all 85
  codes takes about 42 s for the whole corpus (median 16 ms a file, 36 % of the time is replay), against about 52 s
  for `dsllint` — which also reads the source and the four `source` codes, so the figure is context, not a target.

## The signals of one record

Eight checks of the facts layer ([the checks](checks.md); their thresholds, [the reference](reference/checks.md)) need one record and nothing else: a wedding on a day the Church did not marry
(`wedding-calendar`), a newborn's name no saint near the birth supports (`name-days`), a christening or a burial long
after (`baptism-lag`, `burial-lag`), an age at the wedding the law cannot hold (`wedding-ages`), a parent's age no birth can have (`parent-ages`), two dates the entry
itself orders wrongly (`date-order`, its class «inside one entry»), and, of a household of a revision list or a
confession list, a father too young for his child or a child older than him (`household-ages`, its class «a household,
with its roll»). A store that holds one record per row asks them
of the row, the way it lints it:

```python
from verso.ru.pipeline.signals import signals_on_json

got = signals_on_json(node, header=header, page=page, position=position)   # what lint_record takes
for signal in got.found:              # HIGH before LOW, then in the order of signals.CHECKS
    signal.check, signal.variant      # "wedding-calendar", "strict"
    signal.confidence                 # "HIGH" | "LOW" — the finding's own
    signal.said, signal.why           # messages of verso.ru's catalog: a key and plain params
    signal.details                    # more of them: Pascha's date, an open day beside, a look-alike name
    signal.locator                    # the slot: "child", "groom", "bride", "deceased", "husband", "wife";
                                      # "member<N>" — a household's member N (the father); "" — the entry
    signal.stand_down                 # the key of `written` that answers it, or None
got.unanswered                        # the checks that could not be asked
```

- **The rules are the report's.** `signals_on_json` builds the record alone (`replay_alone`) and hands it to
  `verso.ru.facts.signals.signals_of`, which reads its assertions with the record's own extractor and calls the
  functions `verso facts --check` calls, with their thresholds. `signal_of(finding)` is the one place a finding
  becomes words; the report prints from it too (`verso.ru.cli.facts.format_signals`).
- **A record is read whether it is reviewed or not.** `verso facts --check` reads what is reviewed; a card is where
  a record gets reviewed. On reviewed records the two agree record by record, but for a wrapper's field the call wrote as `None` ([the known
  limit](#compatibility-and-reading-an-old-export)): the card reads the record unfilled.
- **A signal refuses nothing.** It is a prompt to look at the scan again. Nothing raises for what the record holds: a
  record the factories cannot build, or a workspace with no names table, leaves the checks `unanswered`.
- **«Так в подлиннике» is a field of the record, or of a person.** `stand_down` names it: `calendar_note` (`name-days`,
  `wedding-calendar`), `lag_note` (the two lags), `age_note` (`wedding-ages`) — notes, the value stays believed —,
  `source_age_error` (`parent-ages`, `household-ages`), which withdraws the age it is written on, and
  `source_date_error` for a christening before the birth, a burial before the death or a divorce before the marriage
  its own act names, which withdraws that date (of a divorce: the marriage's). An
  edit that writes the field is the whole answer; `facts.signal.note_default` is the text a page may offer for it.
  A linter's code may name such a field too: `hosted.readiness()[code].stand_down` (DBD001, DBD002), or a field of
  the person its finding is about (NOR001: `orthography_note`).
- A message's params are text and whole numbers, so a page renders it from its copy of the catalog as Python does.
  `said`, `why` and each of `details` carry their own; `signal.key` is `said`'s key and nothing more.
- `svyatcy_cached()` is the святцы of the current workspace, built once per names lexicon: the rows are the
  package's, the index is read through the lexicon, so a host with a workspace per project gets a table per project.
- Not thread-safe, as `lint_record` is not: the workspace is a process-global stack.

An act of divorce answers two of them: `date-order` (its own two dates, said once of the entry, at the first spouse
it names) and `wedding-calendar` (the church wedding it names, 1917 and before; `calendar_note`). A household of a
roll answers `household-ages` alone, and only with its roll: `signals_of(household, record_set=roll, …)` reads it as
the roll yields it — its year, its dates, its previous revision — and `signals_on_json` passes the set it built; without
the roll the check is `unanswered`. Its signal names the child by its number in the household (`child`), the father by
`locator`. A card and a line of a list answer none of these checks; the checks that compare records need the people
folded first and are not asked of one record.

## Advice for a book's defaults

A page that changes a record set's `RecordDefaults` may advise a value for each field: the one its records write out
most where the default would stand, if making it the default «as is» takes more values off than it writes on. The
library counts it by the rules a book edit runs, so the advice is what the dry run of that change would answer:

```python
from verso.ru.records.defaults_advice import Memo, advise_defaults

memo = Memo()                                    # kept between calls while the workspace's tables stay
advice = advise_defaults(data, document=0, memo=memo)   # data: a records-v1 file; document: the set's index
for name, field in advice.items():               # every field the set's kind reads (`fields_of(kind)`)
    field.value, field.standing                  # the default now; how many values stand on it unwritten
    for c in field.candidates:                   # the values written out where it would stand, most first
        c.value, c.written                       # as most of its records write it; how many write its words
        c.stripped, c.pinned                     # values the change takes off; values written onto those
                                                 # who stood on the old default, so that nothing they say moves
        c.newly_set, c.followers, c.records      # values that would move: none had one; a newborn's or a
                                                 # deceased's status following; the ids of their records
        c.refused, c.gain                        # a redundant value that cannot come off; stripped − pinned
    field.best(3)                                # the one tried candidate of the greatest gain, at least 3
```

- **The change «as is».** Who stands on the default (no value of their own) is pinned to what they have now; what
  then still moves — a newborn's residence derived from a father's now written, a newborn's or a deceased's status
  following a parent's — is pinned too or counted as moving; then the values the new default makes redundant come
  off, by the redundancy codes' own findings (`CODES`: CSR001, SLC005, VSR001 for a status; BRD001, DRA002, SLC004 for
  a place; SLC003 for a cause), each round rebuilt and refused if any value of a record moves. A value redundant in
  the book as it is stays where it is: the change is not a cleanup.
- **The gain** is `stripped − pinned`, and there is none (`None`) where a value would move (`newly_set`,
  `followers`), where the change is refused, or for a candidate not tried: only the first `tries` (2) written at
  least `least` (3) times are. The current value of the field is no candidate.
- **Who a default reaches** is read by replaying the set with the field set to a value no record writes, and seeing
  where it lands: the library's own fallbacks (a woman on `status_male` while `status_female` is unset, a groom on
  `status_male`) are counted as they are, not guessed.
- **Fast after the first call.** Each record is replayed alone (`replay_record`), and a `Memo` keeps the records by
  what they were replayed from — the node, the set's header, the leaf and the place — so a second call on the same
  book replays only what changed. It is valid while the workspace's tables (names, places, statuses) stay as they
  are; a host keeps one per workspace and drops it when they change.
- A set a record of which does not replay gets no candidates. A candidate whose pins leave a record that does not
  build (a woman given the men's constant) is refused, as the book edit refuses it.
- Not thread-safe, as `lint_records` is not: run it in the workspace whose tables the records read.
