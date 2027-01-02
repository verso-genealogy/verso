# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[compatibility](docs/compatibility.md) — while 0.x, a minor version may break compatibility.

The next version's entries wait in [`changelog.d/`](changelog.d/README.md), a file each, until its release.

## 0.1.107 — 2027-01-02

No village's Terraform tree, CSVs or records JSON moves. Verso App 0.58.0 finds the wife of a household's man by this version's index of people.

Sync rules: unchanged.

### Changed

- The review page's texts of a household's checks name its members as the table shows them, by number and name, and no longer by a number of the record that a confession list
  does not show. A father too young at a child's birth, and a child older than the father, name both. What `dsllint` and the reports print is as it was, and no output of a corpus moves.
- **A husband's wife on a record's day is found however the books write him** (`verso.ru.persons.people.PeopleIndex.wives_for`,
  asked by the review page): his given name is matched by its base form too, his patronymic by its modern one, so «Ѳедаръ
  Игнатьевъ» of one book finds the wife of «Ѳеодоръ Игнатіевъ» of another. A wife written two ways is one row. Asked for a
  member of a roll (`RecordContext.slot`), a husband dead by its day has his wife all the same: the roll lists both.

### Fixed

- **Both wives of one household's man are paired with him** in the people index (`spouse_pairs`, `Sighting.spouses`, a tuple in
  place of `spouse`): only the first was.

## 0.1.106 — 2027-01-02

No village's Terraform tree, CSVs or records JSON moves. Verso App 0.57.0 takes scans of catalogue entries on their card with this version.

Sync rules: unchanged.

### Added

- The scans of a catalogue's entry (`scan_file`) are a field of the interface's schema: its type is `texts` — one text, or a list of
  them —, and the kind's `source` names it (`scans`), so that a page shows the images where a book's scan is and can add one.
  `verso.ru.dsl.source` writes and reads a list of texts.
- `criminal_record` and `wwi_record` say that they take several scans, as `wwii_record` did; the values they took are the same.

## 0.1.105 — 2027-01-01

A review page can now show the records it had no card for: the entries of a published catalogue (`wwi_record`,
`wwii_record`, `criminal_record`) and divorces. The interface's schema places their every field, dates included. No byte
of a corpus's output moves but a village site's: on a card and a divorce the age, the birth and the marital status stand
beside the person, and three labels read otherwise («воинское звание», «что случилось», «где случилось»), a card is headed «Запись каталога» for
«Карточка», and the other fields stand in the page's order: a card's kind of document first and its comment last, a divorce's
marriage date first and who asked for it before the children.

No village's Terraform tree, CSVs or records JSON moves. Verso App 0.56.0 shows the cards of catalogue entries and divorces with this version.

Sync rules: unchanged.

### Added

- `ui-v1.json`: a field's type `date`; on a kind of record, `sections` (its own fields under a rule of their own), `source`
  (the shelfmark and the web page of a record that has a source of its own) and `verbs` (what each call that makes the kind
  is called, the fields it does not take, the enumeration's class that is its own). A vocabulary names its date class
  (`Vocabulary.date`).
- The books `external_sources` and `divorces` are filters of the review queue (`queue`).
- `verso.ru.records.dates`: `date_text` writes a date of the records JSON as one line of words, `date_node` reads one back;
  `verso.ru.domain.event_date` has `short_date` and `read_short_date`, which say once what the two ends of a range share
  («21–23 марта 1915»).
- `verso.ru.dsl.source`: `find_records`, `apply` and `struck` take `apart=True`, which reads and edits a file of catalogue entries
  or of divorces — the records that are no row of a metric book, a roll or a list, which it answered none of. A date is written as `EventDate(…)`
  from the object of the records JSON or from words. Without `apart` nothing changes, and the linters' findings keep their identity.
- A short date is read with prepositions as well: «с 21 марта по 3 апреля 1915».
- A catalogue entry's marital status is a catalog's word in the interface's schema (`catalog: marital`), as a household member's is.
- `verso.ru.consolidation.fold_decisions` writes the right reading chosen among a person's records (`Choose`): a part of
  the name into the `name=` of their `person(…)`, the days of the birth or of the death into its `fixed=`; the other words
  said there stay, but an alias that is the name chosen; `None` takes the part out again; an option written by hand another
  way, or with a comment in it or after it, is refused with the reason
- **The sync reference**: cases of invented records shipped with `verso-ru` (`verso/ru/records/sync_reference/*.json`), each with the ids and the nodes this library makes
  of it and of each act on it ([records JSON](docs/records-json.md#the-sync-reference)). Verso's tests hold its stores to them, so a version whose rules Verso does not keep is
  found before a server refuses a village's push. `make sync-reference` holds the cases to the library, and with `base=REV` to a revision: the set only grows.

### Changed

- Labels of a catalogue's entry: «воинское звание», «что случилось», «где случилось» for «звание», «причина выбытия», «место
  выбытия»; a kind's name by its call («Первая мировая», «Великая Отечественная», «Судимость»); its book is «каталоги».
- A shorter label of a field (`row_label`) may stand in a section of a kind, not in a person's row alone.
- The review page's hint of whose a child of a household is (`ref_hint` of `ui-v1`) passes by a man whose wife stands below the
  child: a confession list writes a man's children after his wife, so the head's daughter written between his son and that son's
  wife is no longer offered to the son. The search goes on up, to the next man who fits. A roll that lays its men first loses
  with the wrong hints the right one of a grandson written above his mother. The rule's new key `spouse_above` says it

### Notes

- Every version's entry says from now on whether the rules a corpus and a Verso server sync by changed: «Sync rules: unchanged.», or what changed (a fragment
  `changelog.d/<name>.sync.md`).

## 0.1.104 — 2026-12-31

A village site moves: its headings change their face, and with them its stylesheet, its fonts and the HTML of the pages of people
and names. No other output of a corpus moves. The new commands of `verso agent` need Verso App 0.55.0 on the server.

### Added

- `verso agent` goes through the people alike: `alike` lists the pairs the server's searches take for one person and nobody answered about, `pair` puts two of them side
  by side, and `propose` takes a file of answers too (`{"pairs": [{"a", "b", "answer", "why"}]}`, `agent-alike-v1`; `AgentClient.answer`). An answer joins nobody: it stands beside
  the pair on the page «People» until the person answers. `status` and `withdraw` take such an upload. A server of Verso App 0.54.0 or earlier has none of it and refuses it.
- **An agent of your own makes a book and uploads its scans**, where its person ticked it on connecting and the server allows it:
  `verso agent new-book FILE` makes the book by the page's own rules, `verso agent upload --book REF DIR` puts a folder of scans into the
  book's album on the person's Yandex Disk. The frames go straight to the Disk, by an address for one file; nothing there is written over,
  and an upload broken off goes on when the command is run again. A phone's HEIC is written as JPEG, by the extra `verso-core[heic]`.
- **`verso agent books --year YEAR --kind KIND`** lists the books of a year or a kind alone.

### Changed

- **`verso agent` says when a sandbox is in its way**: a server that does not answer, and a kept key that does not open, are told with
  that reason too, the network or the keychain shut to the program. The guide for agents says what to do where an album's leaves are
  known by the files' names, where a frame shows two numbers, and where a window across a spread's fold keeps an album from being marked.
- `verso agent login` opens the server's page «Agents» in the browser with the window where the agent is allowed, and waits for the answer: no code is typed and
  the command is not run twice. What is allowed there comes back to 127.0.0.1 with a proof, so a foreign link gives its sender nothing. Where no window can be
  opened — a cloud, a sandbox, SSH, a server that does not know it — and with `--no-browser` the code is typed as before.
- **A village site's headings are PT Sans Narrow, upright**, where they were Cormorant Garamond italic; the name of a person, a
  surname and a patronymic keep the italic — in a record's head, over their own page (`<h1 class="who">`) and over a surname's
  group of the people's index (`<h2 class="who">`). The site ships one font more, 19 KB, called «Verso Headings»: PT Sans is
  a reserved name (NOTICE). Only the site moves: its
  stylesheet, its fonts, and the HTML of the pages of persons, surnames and patronymics and of the people's index.

### Fixed

- `verso.ru.linters.dead_code` no longer calls `handle_error` of a server dead: `socketserver` calls it (DEAD001).

## 0.1.103 — 2026-12-31

No output of a corpus moves. The new commands need Verso App 0.54.0 on the server.

### Added

- `verso agent` reads the leaf numbers of an album: `frames` gives its frames, `frame` one of them as it was shot (`--box` for a part of it),
  `task --kind numbers` what the server asks its model with, and `mark` sends the numbers (`agent-marks-v1`; `AgentClient.mark`). They wait on
  the album's page for its person, who ticks «send leaf numbers» on connecting the agent; `status` and `withdraw` take such an upload too. A server
  of an earlier Verso App has none of it and refuses them.

## 0.1.102 — 2026-12-30

The checks of the facts hear what the person folds say is known (`accepted=[Accepted(…)]`). A corpus that has such
answers finds fewer findings in `verso facts --check` and lower counts in its `facts_findings.tsv`, which
`verso facts-snapshot` writes anew. Nothing a target writes moves.

### Added

- `Accepted(check, id, …, why="…")`: why the records of one person disagree, in words. `persons.json` carries it, and
  `fold_decisions.Accept(why=…)` writes it.
- `verso.ru.facts.known`: `answers_to` says which `Accepted` cover a line of `verso.ru.facts.across`.

### Changed

- `verso facts --check` and `verso facts-snapshot` hear `accepted=[Accepted(…)]` of the person folds: `father-claims`,
  `birth-claims`, `death-claims`, `date-order`, `premarital-birth`, `posthumous-birth` and `birth-days` leave out the
  disagreement of the records it names. A corpus with no `Accepted` in its folds reads the same reports.

## 0.1.101 — 2026-12-30

A dead foster child's status moves where it is not written: «казенная крестьянка» of two years becomes «казенная
крестьянская дочь», in every output that says it. The rest of a corpus's output does not move.

### Added

- `verso agent history --ref REF`: what the fields of a record held before, for an agent whose person ticked «history» when connecting it. It needs
  a server that shows it; the guide tells of the longer terms of a key too, up to 90 days ([your own agent](docs/agent-api.md)).
- `verso.ru.facts.across`: what two records of one person say against each other, told record by record — the findings
  of `father-claims`, `birth-claims`, `death-claims`, `date-order`, `premarital-birth`, `posthumous-birth`, `birth-days`
  and `verso death-age`, each at the record and the field that can answer it, in one sentence of the catalogs
  (`facts.across.*`). `keys_of` and `scope` name what to read to reckon one changed record again,
  `told_once` makes one line of what the fold and the names both find;
  `verso.ru.pipeline.across` reads the assertions off the records JSON, a village's files or one record. No report and
  no output of a corpus moves ([the checks](docs/checks.md#the-same-record-by-record)).
- `verso familio-spravochnik VILLAGE YEAR --kind rs` makes the справочник of a revision roll by Familio's РС template: one
  case of one year, a row for each person, the workbook built by the library or Familio's own file filled (`--template`).
  It reads `location_rs.csv` (the places with the years their province and district held) and `about_rs.json` of
  `familio_submissions/`, and says what is worth a look before sending: ages that do not fit, places with no link, women
  Familio would take for born in the village. `--kind mk`, the metric books, is the default ([Familio](docs/familio.md)).
- A corpus's `familio.toml` names the archives as Familio's list has them (`[archives]`) and the landlords in the
  nominative (`[landlords]`).
- `verso alike --village X [--json] [--out FILE]`: every pair of people the discovery channels think may be one
  person, once each, with what agrees in the records of the two and what differs, as codes with parameters.
- `accepted=[Accepted("born", "r1:…", …)]` in `person(…)` (`verso.ru.dsl.persons`): a disagreement of the person's
  records that is known and leaves them one person. No target reads it; `persons.json` holds it in `written`.
- `verso.ru.consolidation.fold_decisions.decide` writes answers about two mentions into a village's folds — one
  person, two people (`different(…)`), neither said, a disagreement accepted —, one at a time: one that does not load
  is taken back and the rest are written.

### Changed

- `verso familio-spravochnik` writes the archive by the corpus's `familio.toml`, for the metric books too («ГАЭО (Энск)» for
  «ГАЭО»), and says which archives the table does not name. Nothing changes for a corpus without the file.
- `different(…)` is heard by every channel that looks for people to join (`verso candidates`,
  `verso union-duplicates`, `verso split-couples`, `verso name-variants`, `verso reconcile`, and the counts of
  `verso facts-snapshot`): two people a fold keeps apart are not proposed again, and a group of three or more names
  the two of it that are kept apart. A corpus without such a pair
  among its candidates sees the same reports, byte for byte.
- The deceased of a burial that names a foster father or a foster mother, and neither a father nor a mother, takes the
  child's form of the foster parent's сословие («крестьянская дочь», «крестьянский сын»), as a dead child of a father
  does, not the book's default of an adult. A stepfather and a stepmother still give none. VSR001 keeps the written
  status of a foster parent the deceased's rests on, and SLC005 the deceased's own beside one, as they do beside a father.

### Fixed

- A year typed as an age («1918») no longer stops the checks of a whole village (`birth-claims` and what is built on it raised `ValueError`): a birth
  such an age would put before the first year there is has no span, so it is compared with nothing.

## 0.1.100 — 2026-12-29

A roll's man of two wives who is not the head gets a second union on Geni: where a village has one whose unions are not folded,
its plan creates the union, moves one wife's children into it, and where the wife the roll lists first was not the one on Geni,
changes the wife of `#family-<n>`: read such a plan. Where they are folded, a child who names no mother leaves the second wife's
union, or only the comment that lists what the fold gathers. A union of the head with another man's wife, made of her children
alone, goes. A wife of a hidden man of two is no longer written among his children. No other byte moves.

### Added

- A refusal of the DSL's constructors — an impossible day, a father written as a woman, a name the names table does not
  have — carries a code and params (`verso_code`, `verso_params`), and the catalogs hold the review page's sentence of it,
  `ui.refusal.<code>`; `verso.ru.domain.refusal.said(error)` gives the message, also behind a replay's error.
  `ImportProblem` of `verso.core.pipeline.load` has `params` beside `code`. The exceptions' types and texts are what they
  were, and no output of a corpus moves.

### Changed

- The guide for outside agents says how a path names a member of a household: by the line, not by their number. The
  protocol's shared examples hold a household that skips a number.
- The guide for outside agents and `verso agent propose` say the record's `version` in a correction: at a numbered place of a record
  (`members/3/…`) the server asks for it, and refuses the correction when the record has been changed since the agent read it.
- A `geni_union` may name either wife's union of such a man by its own key, `#family-<n>-<w>`; one that names `#family-<n>`
  gathers both, as before, where no fold names the other.

### Fixed

- Geni and Familio: a man of a roll who is not its head and has two wives (a brother, a son or the father of the head, widowed
  and married again) has a union with each, and each child is in one of them: the union of the mother the row names by
  `secondary_role` and `secondary_ref_member`. Both unions were written under his one label and became one: one of the wives was
  in no union, and her children stood under the other. One wife keeps the union's key, `#family-<n>`: the first the roll
  lists, before one a hidden row restores, before one named by `secondary_role=WIFE` or `HUSBAND` alone, before a
  son-in-law's wife written as the head's hidden daughter (the wife a restored man's own row names by `ref_member`, and the
  `MOTHER` beside the head's `FATHER`, before all); each other's is `#family-<n>-<w>`, as the head's second marriage already is. A child who names no mother, but the head and
  others his `MOTHER` is written with, and a foster child, is in the first's union alone, folded or not: a fold of the two put it in both.
- Geni and Familio: a child whose row names the wife of another man of the household is no longer in a second union, of the head
  with her. A step-child who names her may stay there.

## 0.1.99 — 2026-12-28

No byte of a corpus's Terraform, CSVs, records JSON or review ratchet moves. A village's site looks otherwise once it is
built again: its search, the tables of a surname and of a person, and a person's page.

### Added

- The catalogs hold a second text of a finding for the review page: `ui.finding.<key>`, one sentence, what is wrong, and
  `ui.advice.<key>`, why and what can be done on the page, a line each. Both speak in the words of the page's fields — no
  parameter, constant or English word in the Russian. `dsllint` prints the texts it printed (but CAI002, below), and a
  finding's params, its key in a baseline and `--json` are what they were.

### Changed

- The guides say what the library does now: how a revision's line becomes a death on Geni, that a village may join its records by
  person folds and that a name moves no address in a village keyed by its records' ids, how a person's page writes the birth surname.
- The site (`verso site`): the search lists what it finds as a table — the year, who the person is in the record, the name as
  written with the modern form under it, the record by its kind and number — and counts it as the pages do («17 упоминаний»).
  The tables of a surname and of a person say a mention in the same words: the role in small letters, a woman's by a woman's
  word, a relative by kinship and whose («отец невесты», «сын умершей»), a record as «Рождение № 7 (м)» with its book in the
  hint and a parish other than the site's own under it; a godmother's or a woman surety's husband is no longer a man's
  («муж восприемницы № 2»); a book's own page names whose relative one is the same way. `search/index.json` lists the records apart: `[book,
  anchor, name, unread]`, and a mention is `[folded, written, modern, record, role]`.
- A person's page: the children of a marriage stand on a line of their own, «дети», under the spouse, those of no known
  other parent under «другие дети»; what a roll of a later year tells of a life names that year («Семья № 21, 1850»).
- New catalog keys `site.record.*`, `site.search.mentions_of`, `site.persons.role.*`; `site.search.found`,
  `site.search.found_of` and `site.col.book` are gone. Only the site moves.
- verso-ru pins `libcst==1.10.0` (it was 1.9.0) in the extra `[dsl-tools]`, which rewrites the DSL.

### Fixed

- CAI002 names an age read off a comment in the interface's language: «'12 лет' (из комментария)», where the Russian text
  of `dsllint` held «(from comment)». The param and the baseline's key do not change.
- The site on a phone: the menu of a village of a long name stood in a column; the name with the theme button, the menu and the
  search are now three rows of their own, and nothing is wider than a screen of 320 pixels. Only the site moves.

## 0.1.98 — 2026-12-28

The Geni tree of a corpus moves where a household implies its head's father and only some of its members state an
origin: that father's profile loses the birth place he had from them, or shows the one another of his records gives.
No other byte of a corpus's Terraform, and none of its CSVs, records JSON or review ratchet, moves.

Two things look otherwise once they are built again: a village's site, wherever it names a person the records know by a
birth surname alone, and a proofsheet.

### Added

- A guide, [an agent of your own](docs/agent-api.md): connecting Claude Code, Codex or another agent to a Verso server, reading a leaf with it,
  the shape of an upload and of corrections, and what the answers mean.
- `verso agent propose FILE` sends what an agent reads otherwise in the records there are, `verso agent withdraw SUBMISSION`
  takes back what nobody decided yet, and `verso agent status` tells of both kinds of an upload. Each proposal waits in its
  record's card for its person; it changes nothing by itself. It needs a Verso server whose door for agents knows proposals.
- verso-ru: the status `KAZENNYJ_PEASANT_ZHONKA` («женка из казенных крестьян») in `verso.ru.dsl.statuses`, beside
  `ECON_PEASANT_ZHONKA`.
- A proofsheet offers the pre-reform letters under the free answer being typed into, as the review page does: ѣ, і, ѳ, ѯ by
  Alt (Option on a Mac) with е, и, ф, к, all of them and ѵ by a click, the capitals with Shift — on a touch screen by the tile's
  ⇧. A sheet of records of 1922 or later alone has no tile. The answers block is as it was; a sheet built before has the
  tile once it is built again.

### Changed

- A proofsheet looks as the review page does, in both themes: its colours, fonts and buttons, a card a question, the arguments
  for and against side by side, the question itself over its answers. A crop's caption says in a word whether it holds the
  current or the proposed reading. The light theme changes with it. A sheet is about 80 KB heavier, for the fonts are inside
  the page. The answers block and the answers already given are as they were; a sheet built before keeps its look until it
  is built again.

### Fixed

- verso-ru: the father a roll implies but does not write (the head has a brother or a sister, no parent) takes a birth
  place on Geni only when every written member of the household states that place as their origin. One member's origin
  was enough before, so a daughter-in-law's native village became her husband's father's.
- A person's page no longer writes «X (née X)» where the records know the person by the birth surname alone: the name gives
  the married surname the fold knows, else that surname once.

## 0.1.97 — 2026-12-28

The Geni translator reads a living departure as evidence of life. A member of a revision who was transferred, married
out, sent for a soldier or fled now has a death «after about» the year they left, or the previous revision's year
where the roll dates no departure. A corpus's Terraform moves: profiles without a death gain this bound, a fold's
earlier «after» moves up to it, and its «before» may become a range that starts from it. Each is an update in place. On
Familio a relative's bound appears or moves the same way, without its «about».

A woman whom a revision records as «умерла» gains her death in a corpus's Terraform, an update in place. In a fold it takes
the place of an earlier «after», or closes it into a range where the roll dates no departure. On Familio a published
relative's death appears the same way.

### Added

- `verso agent`: reads a Verso server's scans with a model of the person's own and sends back what it read. The server turns the leaf
  into unread records as its own reading does; nothing else can be done through it. `verso agent login --server URL --name NAME` shows a
  code its person types on the server, and run again takes the key: for one project, 8 or 24 hours, kept in the macOS keychain or in
  a file only its owner reads. Then `books`, `leaves`, `leaf`, `crop`, `records`, `task` (the prompt and the schema the server's own
  reading uses), `people`, `send` and `status`; every answer is JSON. For a cloud agent `VERSO_AGENT_TOKEN` and `VERSO_AGENT_SERVER`.
  It asks for a server that knows agents and has them turned on. In Python: `verso.core.agent`.
- Proposals: a reading offered in place of one a record holds, for the review page to show beside the field.
  `<village>/proofsheets/<id>/proposals.toml` (`proposals-v1`) lists them, `<village>/proofsheets/kept.toml` (`kept-v1`)
  keeps the owner's refusals; no generated byte reads either ([proposals in the card](docs/scans.md#proposals-in-the-card)).
- `verso proposals check | status | export`: the files held to their format and, by the folder's name, to the records;
  how the proposals stand; both files as JSON for a server.
- `verso r1-move` carries a record's proposals and refusals to its corrected id.

### Changed

- The Geni translator bounds the death of a revision's member who left the household alive and has no current age: after
  about the departure's year, else the previous revision's where the line gives the age told there. A departure written
  as a death («умер», «скончался», «за смертью» …) or as «двор пуст» gives no such bound, and in a fold a burial, or a
  bound of the same year that is not «about», wins over it.
- The Geni translator reads «умерла» (and «умеръ») as it reads «умер»: a revision's member gone by that reason has a death
  about the departure's year, or before the roll where it dates none. Until now she had none, or, with a current age
  written, one «after» the roll.

## 0.1.96 — 2026-12-27

The age check of revision lists reads the previous revision's year from the roll. A corpus's lint findings move where a
roll writes a year other than the chain's, and where a roll's ages as a whole contradict its year, written or the chain's: one CAI006
stands for its many CAI002. Check those years, and the advisory baseline, before moving the pin. No
generated byte moves: the translator and the facts layer still date by the chain. `verso merge-plan` detaches nobody in the rare
cases 0.1.95 left to the reader.

### Added

- CAI006: a roll whose ages as a whole count from another revision than the year it writes (or the chain gives). It is one
  advisory finding, at the year, and CAI002 is silent on such a roll.
- `on_json.roll_ages(document)`: what a roll's ages say of its previous revision. `lint_record` and `lint_header` take it
  as `ages=`; without it a record answers CAI002 as before, and CAI006 is not answered.
- `census_age.rolls_ages(text)`: the same of each roll of a DSL file, by the line its call starts on.

### Changed

- CAI002 measures a roll's two age columns by the previous revision the roll itself writes (`prev_revision_year=`), and
  by the revision chain only where it writes none. A roll of a year the chain does not know, such as 1782, is checked too
  once it writes one. The household page's `age_gap` takes the same year as `previous_year=`.
- A roll judged as a whole is judged again at every edit: the age that brings it back to its year gives CAI002 at each member
  still off it, in place of the one CAI006.

### Fixed

- `verso merge-plan` detaches nobody from a union whose hand-written block names, by its Geni id, a profile whose merge is
  not decided, in the place of the member it drops: the detach is a note.
- `verso merge-plan` counts a forgotten profile as merged already when a profile the plan keeps has its Geni id, though
  neither the config nor the unions say whose it was. Where the config or `--into` folds it into another
  profile, that is a CONFLICT.
- `verso merge-plan` leaves merges that go round (two profiles named into each other with `--into`) UNRESOLVED.
- `verso merge-plan` says in a note when Geni fuses a forgotten union with a kept one while the plan puts a child of it in
  a third.
- `verso triage-unions` no longer says «no union re-binding suspects» above a list of unions to check by hand.

## 0.1.95 — 2026-12-27

Nothing a corpus generates moves. `verso merge-plan` lists far fewer needless detaches: none it cannot see to be dropped, and a note
in place of one an open merge may decide. `verso r1-move` and `verso r1-forget` take ids with a space; a proofsheet cuts the windows
drawn on a whole frame where they lie; `verso triage-unions` no longer suspects a union for a member the plan creates in it.

### Added

- `verso.core.scans.stanza.ON_FRAME` and `RecordWindow.on`: what a window of `scans.toml` is a fraction of, the whole
  frame as shot or ("") its page's leaf. `verso.core.scans.window.Box.turned`: a window on its sheet turned by quarters.

### Fixed

- `verso merge-plan` no longer reads a union's living members as dropped when the same plan creates a new member of it.
  Terraform shows none of such a set before the apply, and the command listed everybody in it for
  `geni profile detach-union`; with `--run-after` it detached them. It now detaches nobody from a set it cannot read,
  names the union in a note, and asks for a run on the second, refreshed plan. For the same reason it no longer calls a
  forgotten union a child's only parent union, nor picks a merge's canonical by a union's children, where the child
  may stand in a set it cannot read: it says so, as it does of a merge it cannot check against the unions.
- `verso merge-plan` no longer lists a detach from a union the plan keeps under another address.
- `verso r1-move` and `verso r1-forget` take the ids of a village or a shelfmark with a space in its name
  (`r1:Малые Глупцы/12-3-45 А/…`). Every such id was refused as no id of rule r1.
- `verso merge-plan` lists no detach, and `--run-after` runs none, while a merge that decides it is UNRESOLVED or a
  CONFLICT: the member's own, or that of a partner of the union or of the other union that holds the member. Such a
  merge, once settled, may fuse the two unions or show the first to be another couple's. The detach is a note with its
  command.
- `verso merge-plan` follows a merge in a union that names the merged profile by its Geni id, as a hand-written one may,
  and a merge into a profile that itself merges into a third: it listed a detach of the survivor from that union.
- `verso merge-plan` detaches nobody from a union the plan keeps where the merges make it one couple with another it
  keeps, and that one holds the member: Geni fuses the two. A note names them.
- A proofsheet reads a window's `on = "frame"` in `scans.toml`: such a window — the review App's, drawn on the
  whole frame of a spread or of a turned album, or over both pages of a spread — is a fraction of the
  whole frame as shot, and was cut as a fraction of the page's leaf, beside its record. A `record` crop now cuts it from
  the whole frame, a `spread` takes its band, and a `page` marks it where it lies. A window without the key is cut as before.
- `verso triage-unions` no longer calls a union a suspected mis-binding when the plan creates its new partner or child.
  Terraform shows none of such a set before the apply, and the report read everybody in it as removed. A union whose
  partners and children both change, one of the sets not shown, is listed apart, to be checked by hand.

### Notes

- Read the list of `verso merge-plan` before `--run-after` where a hand-written union names a forgotten profile by its Geni id: a
  detach that an open merge decides may still be listed there. Two `--into` that send two profiles into each other are not
  refused, and make a wrong one.
- After the refreshed plan a merge resolved by the unions alone may read as UNRESOLVED, and its detaches are then notes that
  `--run-after` does not run: give the same `--into` again.

## 0.1.94 — 2026-12-26

Nothing a corpus generates moves. Addresses by res_name are deprecated and go in 0.2; in a village keyed by its records' ids the
reports on a plan advise what such a village does, and the proofsheet's page has a dark theme.

### Changed

- `verso scans proofsheet`: the page has a dark theme. It follows the system's, or a viewer's that sets `data-theme`; the
  crops keep the scan's colours, the light theme is as it was, and print is light.
- In a village keyed by its records' ids the reports on a plan say what such a village does. `verso triage-unions`: let a
  union's key go (`verso r1-forget`) or pin it, never a `moved` or «safe». `verso drift` and `verso verify-plan`: a mention
  in `persons/`, `keeper=` and `moved=True`, not `profiles_to_consolidate`. `verso tree-conflicts`: its next steps name
  `verso triage-unions`, not the detector, which refuses such a village. What the commands find, their exit codes and the
  `kind` of `verify-plan --json` are as they were; its `detail` is the new text.
- `verso candidates` drafts a fold, in a village keyed by its records' ids, as `verso tree-conflicts --write` would write it:
  the calls `person(…)` and `geni(…)` of a new person or of the one there is, or why there is none.
- The toy example is keyed by its records' ids.

### Deprecated

- Addresses by res_name go in 0.2: a village whose `village.toml` does not say `[geni] addresses = "r1"` makes `verso
  generate-tf` warn (`DeprecationWarning`). An applied village moves with `verso r1-migrate` and `verso r1-finish`; one with
  no state yet writes the key and generates.
- `verso moved-blocks`, `verso detector` and `verso canonicalize-legacy-tf`, which work on those addresses alone, warn and go
  in 0.2 with them. In a village keyed by its records' ids they refuse, as before.

## 0.1.93 — 2026-12-25

Nothing a corpus generates moves. A member of a confession list may keep the number the scribe wrote, apart from their place in
the household.

### Added

- `member(source_number=)`: the number the scribe wrote beside a person. An исповедная роспись counts men and women
  apart, each straight through the whole roll; the member's own `number` stays its place in the household, which
  references and ids go by. Of what is generated only the records JSON holds it
  (`source_number`). Written into an unread record a review list names, it is an edit as any other: the record's
  fingerprint moves.
- The interface schema's rule `number_series` on a household: a page of an исповедная роспись suggests the next number
  of a member's sex and marks one that does not follow (`household_hints.series_hint`, `series_gap`).

### Fixed

- Reading a roll whose two series hold one number twice, `of_targets` took «чей» for the first member with that number.
  A member is never taken for its own, and a number two others hold names neither, unless one of them is the head.

## 0.1.92 — 2026-12-25

Nothing a corpus generates moves. A village with no Geni tree finishes its move to record ids, and a page may label a field
shorter where it stands in its person's row.

### Added

- `ui-v1.json`: a record's field drawn in a person's row may have a shorter label there, `row_label`, a key as `label` is. A
  wedding's four have one: «возраст» for the groom's and the bride's age, «который брак» for the number of their marriage
  (`ui.card.groom_marriage_number`, `ui.card.bride_marriage_number`). `label` stays the full one; a page that does not read
  `row_label` draws what it drew. The sites and every generated file are as they were.

### Fixed

- `verso r1-finish` finishes a village with no Geni tree whose folds rest on unread records Familio's list admits: it
  reads the lists `verso folds-check` reads, and asks no `union_keys.tsv` of a village that addresses no resource. It
  refused such a village before. A village with a Geni tree is finished as it was.

## 0.1.91 — 2026-12-24

What moves for a corpus:

- every village's `facts_findings.tsv` gets a row of the new check between records, `divorce-claims`: write the snapshots
  again on the pin (`verso facts-snapshot --village V`);
- a GEDCOM file moves for every village (`verso export-gedcom`, and the App's export): an age in months, weeks or days
  goes into `AGE` instead of a note, a former age reads in words, a 5.5.1 file has no `_PATR` and no two `TYPE` lines
  that Gramps reports as errors, and an AI's notes are left out unless asked for;
- a village's site moves where a roll writes both ages: the household's table has the previous revision's age before
  today's, as the roll does.

Nothing else a corpus generates moves. A village's site can also show its people, a page to each person the folds join of
two records or more; the pages move no byte of a site whose village does not ask for them.

### Added

- `verso facts --check divorce-claims`: an act of divorce against the records of weddings. The act names another day of the
  marriage than the record of it (one day by the old style and the new is no difference; `divorce(source_date_error=)` answers), or one of
  the two married somebody else before the divorce. The couple is found by both names in full; whose the other wedding is,
  the consolidation says. The report counts the acts read and those whose wedding is in the books.
- `verso export-gedcom --ai-notes` (`GedcomOptions.ai_notes`) adds the `#` notes an AI wrote, each opened by «ИИ: ».
- A village's site gives a page to each person its folds join of two records or more: the life by dates, the family with the
  children of each marriage, the godparents and godchildren, and every mention, each fact with a link to its record; an index of the persons,
  and a link to the page beside the name in a record's card. The village asks for them in its `village.toml` (`[site] published`, the year of
  the publication); one born 110 years before it or later with no death on record has no page and is named on nobody's.
  `[site.moved]` keeps a renamed page's old address. `verso.ru.site.build` takes `persons=` and `settings=`.

### Changed

- GEDCOM: an AI's `#` notes are no longer exported by default.
- GEDCOM 5.5.1: the patronymic goes into `GIVN` alone by default; `--patronymic both` writes the `_PATR` tag too, as
  before. In 7, which declares the tag in its header, the default stays `both`.
- GEDCOM 5.5.1: no `TYPE` under a `CAST` and under a source's `REFN`. Gramps 6.0 reported each as an error and put a
  note «Records not imported» on the person or the source.
- A village's site puts a member's age at the previous revision before today's, as the review page's table does: the
  fields of `ui-v1.json` stand in that order.
- The household's table (`columns` of `ui-v1.json`) puts a member's age at the previous revision before today's, as a
  roll writes them and as the card's rows (`layout`) had them. No record moves: the DSL and the records JSON keep theirs.

### Fixed

- GEDCOM: an age in months, weeks or days, in words or with a fraction («3 мес», «15 лет 8 мес», «полгода», «17½») is
  written as `AGE` (`3m`, `15y 8m`, `6m`, `17y 6m`; weeks are days in 5.5.1). It was a phrase or a note.
- GEDCOM: a former age, and one with no event, reads in words in its note: «36 лет», «1 месяц», not «36», «0.083 лет».
- `verso scans proofsheet`: the page stays light in a viewer with a dark theme. It named the colour of its text and
  not its ground, so its questions were dark on dark.
- `verso scans proofsheet`: a quoted date without its day reads «октябрь», not «None.10»; one whose day the record
  does not name at all was left out.
- `ui-v1.json`: whose relative one is (`relationship_ref`) is asked of no burial's relative, the deceased's always
  (`auto`): a page's «+» offered it as a text with nothing to choose. One a record writes is shown as before.
- The parents' ages on a birth are labelled in lower case, «возраст», as the other fields' are.

### Notes

- `persons` is a name the site keeps for itself: a settlement's prose page `docs/persons.md` is refused, rename it.
- A `village.toml` with `[site]` is refused by an earlier version of the library, as any key it does not know: write the table after
  every reader of the village is on this one.
- The extra `verso-ru[site]` takes `markdown-it-py` 4.4.0 (4.3.0 before): a corpus that pins it beside the library moves
  its pin too.

## 0.1.90 — 2026-12-23

The folds of a village keyed by its records' ids are read after `verso r1-finish`. No output of a corpus moves.

### Removed

- The message key `cli.merge_plan.by_mentions` of `verso-ru`: nothing says it any more.

### Fixed

- `verso candidates` knows the folds of a village keyed by its records' ids once `verso r1-finish` has dropped their
  `legacy`: the draft appends to an existing fold instead of redefining it, and the surnames a fold holds side by
  side corroborate a pair again. The res_names a fold gathers are the translation's.
- `verso name-variants` and the recurring pairs of `verso facts` take a profile that a union fold's hint names by its
  key for one the config names, as they take a res_name.
- `verso merge-plan` over the plan of a village keyed by its records' ids knows whose fold a forgotten profile is, by
  the mention's id or the absorbed name made of it, with `legacy` and without, and finds a person held under a pinned
  address; folds `verso generate-tf` refuses, it refuses, and a `--config` of res_names for such a village. It refused
  a village without `legacy`; with it, the unions alone answered, and a union bound to another couple was no conflict.
- `verso merge-plan --into` takes a forgotten profile by its key as well as by its absorbed name, and refuses a name no
  profile the plan forgets has.
- `verso r1-rekey --write` refuses a village keyed by its records' ids where an id would move: the key it left with no
  `moved` deleted a profile, an id it left in `geni.py` could name another person of the record, and a new repeat
  written before the applied record took its key. There `tag=` is written by hand, on the new record. A file with a
  Unicode line break inside a line is rewritten in the right places.

## 0.1.89 — 2026-12-22

### Changed

- The plugin `verso-reading`: `dsl-writer` writes the DSL on Opus at effort medium, not high. Measured on Opus 5.6, 30
  records, two runs at each effort: medium cost 29 % less and left no silent errors, high one (a child's patronymic the
  library derives from the father is not counted). The records were easy for the model, so a difference on harder pages
  could have gone unseen. Where Claude Code's `opus` still means 5.5, pass effort
  high. The `metric-books` and `census` skills say so. No code, no output of a corpus moves.
- The plugin `verso-reading`: `scan-reader` reads on Opus at effort medium, not high. On the reading benchmark Opus 5.6
  at medium left 1.5 silent errors per 100 names against 7.3 for Opus 5.5 at high (through the API, on 167 records;
  whether the model had seen some of them is not ruled out), and as a subagent, on 30 records in two runs, 1.5 and 0.8.
  Where Claude Code's `opus` still means 5.5, pass effort high: 5.5 reads worse at medium. The `metric-books`, `census` and
  `transcription` skills say so, and their `EVIDENCE.md` names the version behind each older figure. No code, no output
  of a corpus moves.
- The site (`verso site`): the footer of every page ends with a line of its own, «Generated with Verso», linked to
  Verso's repository, with Verso's small logo (`assets/icon.svg`) before the name. New catalog key
  `site.footer.made`. The link to the village's own repository now reads «the data repository», so the two are not
  confused. A corpus's output does not move: only a built site's pages change.

### Fixed

- A `moved` or `removed` block of a hand batch (`_moved_*.tf`) is read wherever its comments stand: one on the
  opening line (`moved { # why`) or after an address hid the block from `verso r1-migrate`, `r1-move`, `r1-finish`,
  `stale-moved`, `generate-tf`, `folds-repin --person` and the fold writer. The migration's batch back could then lead
  two addresses into one, which Terraform refuses, and a rename wrote its file anew without the block. A block that
  cannot be read is now refused and named, never passed over.
- `verso folds-repin --person` and `verso stale-moved` refuse a `removed` block in a file they write anew with its
  `moved` alone (`_moved_person_ids.tf`, `_moved_r1.tf`): it was dropped without a word.
- `verso r1-finish` refused a village with a pinned profile (`lifecycle_ignore_changes`) once a row of `r1-map.tsv` led
  one of its fold's res_names to the profile's own resource, `geni_profile.pinned_<hash>`: the row was read as
  disagreeing with the translation. It is now held to the key the hash is of; a row to another profile's resource is
  refused as before.

## 0.1.88 — 2026-12-22

### Fixed

- `verso stale` no longer calls the tree of a village keyed by its records' ids (`[geni] addresses = "r1"`) stale when
  it is not: for one whose hand-written `managed.tf` declares unions, or whose hand batch (`_moved_*.tf`) moves into a
  profile a fold moves into, or whose pin (`lifecycle_ignore_changes`) was lifted beside another. `verso generate-tf --output-dir` into a directory with no `.tf` reads what is kept beside
  the tree — `managed.tf`, the hand batches, the pins carried last — from the village's own `terraform/geni`. A tree
  generated where it stands does not change. A `managed.tf` or a hand batch of such a village that git does not hold
  is named: the check would pass here and fail in CI.

## 0.1.87 — 2026-12-22

The Terraform tree of a village keyed by its records' ids (`[geni] addresses = "r1"`) is written so that a plan of it
is linear in its resources: a reference to a profile of the `for_each` and `resources.tf` change their text, and
`verso generate-tf` has to be run again there. No address, no attribute and no value changes, so the regenerated tree
goes in the commit that moves the pin, and a refreshed `terraform plan` of it must say «No changes» before that
merges. A village of the `res_name` addresses gets the same bytes as before.

The records JSON says which held lists hold a record: a record on Familio's review list writes `listed` beside
`review`, and the export reads every held list. A corpus's records JSON moves only where a village has Familio's list
(`unreviewed_on_familio.tsv`): each record it holds gains `listed`, and the village's `index.json` gains the list as an
input. Every other export, and every Terraform tree, CSV and Familio module, moves no byte.
The export now pairs Familio's list with the DSL as it pairs Geni's: a file Familio's list names whose record calls
cannot be paired with its records stops the export, as it stops Familio's translation and the ratchet's check.

### Added

- Records JSON: `listed` on a record that a held list other than Geni's holds (`["familio"]`, or `["geni", "familio"]`
  with `review: on_geni`), in the schema, the encoder, decode and replay; `unreviewed_on_familio.tsv` among the
  index's inputs where it stands.

### Changed

- `verso generate-tf` in a village of `[geni] addresses = "r1"`: a reference to a profile is `local.profile_id["<key>"]`
  (was `geni_profile.p["<key>"].id`), and each resource's `for_each` is `local.all_<type>` (was the `merge` itself).
  Terraform evaluated the `merge` again for every instance, and built the whole `geni_profile.p` for every local that named
  a profile. A hand-written `managed.tf` that names `geni_profile.p["<key>"].id` stays valid. A
  hand-written local of the village may not be named `profile_id` or `all_geni_<type>`. A village migrated by this version
  whose pin goes back to an older one needs `generate-tf` run again in full, and in its `managed.tf` each
  `local.profile_id["<key>"]` written back to `geni_profile.p["<key>"].id` by hand.

### Removed

- `verso.core.targets.geni.address.ref`: nothing refers to a keyed resource's id by its address any more.

### Fixed

- `verso r1-finish` takes a fold's res_name that two appearances were minted as — the parents of twins, one res_name
  for the two births — as the tree takes it: one profile, its first key (the keeper written, the key a row of
  `r1-map.tsv` takes it to). It refused such a `legacy` string or keeper as answered by two keys; a pending fold of
  one such string gets its keeper written out, as a fold of two strings does. A hint's res_name of two keys no fold
  holds is still refused. No byte of a tree moves.
- `verso.core.records.ids.parse` reads a document's repeat off its kind (`…/cards~2`: kind `cards`, repeat `2`), and
  refuses with `ValueError` an id of too few or too many segments or with an empty repeat after `~`, where it raised
  `IndexError`, dropped segments or read the repeat as none. A persona's role is unescaped, as it is escaped when written.
- `Ids.record_id` refuses (`FormatError`) an id a second record would take: numbers spelled alike — a numberless
  record's (`_1`), a sex written into the number (`m` + `12`, `m12`), one number in two Unicode forms — took one id.
- The folds' check of a mention a record implies names the persona as `persona_id` does.
- The site's `book_of` and `anchor` take a persona's id to its record's book and anchor.
- The records export no longer refuses Familio's mark (`on_familio`): it wrote no word of Familio's list, so a reader
  of the JSON could not tell a record on Familio from one held everywhere.
- Read from the records JSON, a module is never handed Familio's mark: a walk sets it where it asks for Familio's
  list, as from the DSL, so a record on Familio's list alone cannot reach Geni's translation.
- `union_keys.tsv` reads each source of a pin whole when its book has a part (`r1:<village>/<shelfmark>;<part>/…`, a
  roll's `archive_suffix`): the `;` between the shelfmark and the part is the id's own, not the one between sources.
  `generate-tf` refused such a village's pins as a source written twice, and `r1-move` rewrote them in pieces. The
  file's bytes do not change.

### Notes

- No id of a corpus moves: a role holds none of the escaped characters, no number is spelled as a numberless record's.
  Counted ids (`~k`, `_k`) read from one file or one year still count among themselves alone; a village's tags (`[records]
  r1_tags`, `verso r1-rekey`) are what make them the whole village's.

## 0.1.86 — 2026-12-22

### Added

- `verso review-ratchet --extend` adds to a village's existing list the records taken back — counted as read, marked `reviewed=False` after the fact — that Terraform state holds, and keeps the lines it has; `--records TSV` narrows it to named r1 ids (and names them for a village with no Geni tree), `--report TSV` writes each decision, `--dry-run` writes no list. `--base` accepts such a line when the base commit's source prints its record the same and states it reviewed (`ratchet.taken_back`, `ratchet.stated_flags`).
- The ratchet lists catalogue cards (`wwi_record`, `wwii_record`, `criminal_record`) apart from Verso's rows: `CallDialect.apart`, `RecordKind.apart`, `ratchet.apart_prints`, `ratchet.runtime_apart`, `ratchet.pair_listed`. The rows' prints do not move.
- `--extend` holds a record whose document name another record also mints (which of the two state holds cannot be told), refuses to split a name list whose document is on Geni, skips the ids of other villages in `--records`, and is quiet on a second run. `ratchet.stated_flags` reads a record's flag only when it is written inside its record set's call (`CallDialect.sets`); a row and a card in one file no longer move each other's print.
- Familio's list, `unreviewed_on_familio.tsv` (`verso.core.targets.familio.held`, `ratchet.FAMILIO`, `ratchet.HELD_LISTS`): the unreviewed records already on Familio, admitted to Familio's translation alone (`village_modules(lists=…)`, `consolidated_facts(lists=…)`, `generate_familio_tf`). `verso review-ratchet --target familio --seed|--extend` writes it from the Familio module's state; the check, `--prune`, `--drop`, `--rebind` and `--base` read every list a village has, and `ratchet.strike` strikes a reviewed record off each. A line the base's Familio list lacks is accepted only for a record taken back.
- Familio's list takes only the records named (`--extend --target familio --records TSV`; `--seed --target familio` is refused): a record on Familio names a kin Familio's state holds, or a fold rests on it (`folded_into`: folded into another profile, or the keeper others fold into). The fold readers and writers (`folds-check --translate`, `stale-moved`, the fold writer) and the timeline translate with every list the village has (`ratchet.village_lists`), and `verso r1-rekey` rebinds both lists.

### Fixed

- `--seed` names a card's document (its first scan's) and a name list's entries (the list's, shared), so a card or a list entry on Geni is listed rather than held; the shared-document warning leaves a name list's entries out (`TerraformGenerator.document_is_shared`).
- `--seed` and `--extend` find a document in a village on r1 addresses (`geni_document.d["r1:…"]`) by its record's id, or a name list's set id; before, every record of such a village read as not on Geni.

## 0.1.85 — 2026-12-22

### Added

- `verso site`: every page names Verso's icon as the browser tab's (`assets/icon.svg`, the App's drawing «B1 · Мягкий»:
  a spine and a page leaving it, on a dark tile).

### Changed

- Docs: the README links the scan tools (`docs/scans.md`) and the village.db page (`docs/reference/village-db.md`),
  lists the GEDCOM export guide in its Documentation, names the `verso-reading:proofsheet` skill, and says CI tests
  Python 3.14 and 3.15 and verso-app needs 3.15+. The scan tools' guide has a table of `verso scans proofsheet check`'s
  codes (C1–C9, W1–W4); the records JSON guide drops a bare internal label. A corpus's output does not move.

## 0.1.84 — 2026-12-21

### Fixed

- `verso export-gedcom` on a village that names its godparents by sex (`[records] r1_tags`): an individual is its
  persona as the records JSON names it (`…/godfather`, `…/godmother`), so its name as written is no longer empty
  and its `EXID`/`REFN` is the persona's id. A village without the switch moves no byte.

## 0.1.83 — 2026-12-21

A village addressed by its records' ids folds its persons by their mentions once its `geni.py` writes no
`legacy=[…]`. While a `legacy` string stands, the village folds by the strings and its tree is byte for byte the one
before; the strings must agree with the mentions, and a string folding a household's head stub now also needs the
person's `implied(…)` of it — refused, with the `implied(…)` to write, where it is missing. Removing `legacy` then
moves no fold; where a person's mentions stand in another order than its strings, the absorbed pairs of
`_moved_consolidated_profiles.tf` change order; a moved fold of two profiles or more must write its `keeper` first,
and a village that keeps `legacy` on some entries and not on others is refused. A village
without `[geni] addresses = "r1"` moves no byte.

A facts report in Russian moves where it holds a loose `wedding-calendar` signal: the sentence that explains a loose
ban is reworded. The English catalog, the signal's key and its data move no byte.

### Added

- `verso r1-finish --village V [--write]`: a migrated village (`[geni] addresses = "r1"`) taken off its res_names.
  Every `legacy=[…]` of `geni.py` is dropped; a keeper written as a res_name becomes its mention's id, and a pending
  fold (`moved=True`) of two profiles or more with no keeper gets the first `legacy` string's written out; a
  `geni_union`'s `union_names` become its unions' keys and its hints' profiles a mention's id (`#` notes kept,
  libcst). The map is the village's translation as it stands; `terraform/geni/r1-map.tsv`, where it stands, is held to
  it. The edit is translated before a byte is written and its keyed tree (the generated files, the folds' state
  blocks, the raw translation) held to the bytes before. Without `--write` it prints the edit (a unified diff) and the
  file it would delete; with it, it writes `geni.py` and deletes `r1-map.tsv` — nothing else, not
  `_moved_r1_reverse.tf.off`, not the state. A village with no `legacy` and no res_name of the union side left is
  finished: said so, exit 0, nothing written; one whose `legacy` was removed by hand, its union side left in
  res_names, is written in keys. Refused, exit 1, nothing written: a village not keyed, the migration's batch pending, a tree that cannot be
  built, a res_name no key answers (or two do), a union the keys would fold elsewhere, a pending fold whose `legacy`
  stands in another order than its mentions, a keyed tree that warns (a «keeper-pin»: the keeper the committed
  `_moved_consolidated_profiles.tf` keeps named), a row of `r1-map.tsv` that disagrees, a res_name the rewrite cannot
  reach, an edit that moves a byte of the tree. Without libcst (the extra `[dsl-tools]`) `verso r1-finish` and
  `verso r1-move` say so, exit 1. No output moves: the tree after it is the one before, byte for byte.
- `GeniKeys.minted_labels()` (every label an appearance was minted as, with every key it was minted under),
  `keys.personas_of(gen, ids)`, `Consolidation.union_name_written(res_name)`; `r1_migrate.keyed_tree(…,
  translated=(gen, ids))` keys a translation made already, and its `KeyedTree.state_files` holds the texts of the
  folds' and the pinned profiles' state blocks.
- `verso folds-repin --village V --person OLD=NEW [--yes]`: a person's id renamed, in a village keyed by its records'
  ids (`[geni] addresses = "r1"`), where the id of a person with a `geni()` entry is its profile's key and is frozen
  once applied. It lists every string literal of `persons/*.py` and `geni.py` that is the id (`person()`,
  `different()`, `geni()`, a list naming the profile) — a mention's slug and an implied pin stay —, checks NEW as the
  loader checks an id, and with `--yes` rewrites them and writes
  `moved { from = geni_profile.p["OLD"] to = geni_profile.p["NEW"] }` into `terraform/geni/_moved_person_ids.tf` (sorted,
  chained after the other `_moved_*.tf`, the same bytes run again). A person keyed by its persona (no `geni()` entry)
  moves no key and gets no `moved`, and the command says so. Refused, exit 1, nothing written: a res_name village, an
  unknown OLD, a NEW taken or no id, a fold pending (`moved=True`), a pinned profile, the migration's batch pending,
  `familio_kin.py` or `terraform/familio/` naming OLD, a `moved` that cannot be chained. The stale slugs' rewrite (no
  `--person`) is as before: a slug is no key, in either addressing.
- `verso r1-move --village V OLD NEW [--write]`: a corrected record's id (its number, sex, shelfmark or book's year) or
  a mention's (its slot), in a village keyed by its records' ids, carries the keys that grew from it. The DSL says NEW
  first; the village is translated and keyed with its folds as they will be written — every string literal of
  `persons/*.py` and `geni.py` naming OLD (a mention, an `implied(…)` record, a keeper) and every pin of
  `union_keys.tsv` naming it (its key, its sources) rewritten to NEW, `#` notes kept. Each key under NEW — the record's
  mentions' profiles, its document, its unions `<record>#<kind>`, a mention's own union `<record>#<role>`, a persona a
  pending fold names — gets `moved { from = <the key under OLD> to = <the key> }` in
  `terraform/geni/_moved_r1_fix.tf` (sorted, chained after every other `_moved_*.tf` and the keyed tree's state blocks,
  the same bytes run again); a fold's profile, keyed by its person's id, does not move; an unpinned fold of unions takes
  the smallest of its sources' keys as they read before and after. Without `--write` it prints the blocks and the
  literals. Refused, exit 1, nothing written: a res_name village, an id of neither level or the two of different levels
  (or the same), the migration's batch pending, OLD still in the DSL (a slot another mention took included), NEW not in
  it, a key another `moved` already leads into, a `moved` that cannot be chained, a tree that cannot be built (a
  `geni_union`'s `union_names` spelling the old number is corrected by hand: they are labels).
- `verso.core.folds.load.reading({path: text})`: inside it a load of the folds (`persons/*.py`) and of `geni.py` reads
  each file given as its text, every other from the disk (`fold_source`) — a tool translates the folds as it will write
  them before it writes a byte. `keys.parse_union_keys(text, path)` reads `union_keys.tsv`'s text;
  `r1_migrate.keyed_tree` is the keyed translation `verso r1-migrate` and the recipes share.
- `verso r1-forget --village V KEY… [--write]`: a key gone from the translation of a village keyed by its records' ids
  (a record removed from the DSL, two unions folded into one) let go of, its Geni resource kept: for each KEY
  `moved { from = <type>.<l>["KEY"] to = <type>.absorbed_<12 hex> }` and `removed { from = <type>.absorbed_<12 hex>
  lifecycle { destroy = false } }` (Terraform takes no `removed` of an instance key), in `_moved_r1_fix.tf` beside
  `verso r1-move`'s blocks, chained and sorted as they are. The type is the key's: `#` a union's (a card's `#scan-<n>` a
  document's), a record's or a record set's id a document's, a mention's (a household's `…/head`) or a person's id a
  profile's. Without `--write` it prints the blocks. A key forgotten already is left as it is (the same bytes run
  again). Refused, exit 1, nothing written: a res_name village, a key of no such form, a key still in the translation
  (a resource it declares, or a persona a fold absorbs), the migration's batch pending, a tree that cannot be built, a
  `moved` that cannot be chained (a key another `moved` takes elsewhere).
- RLA004 (`relative_attachment_hard`, hard): a record's second relative of a relation one person has only one of, to
  the same person — two fathers of the groom, two husbands of one godmother. The first stands, each later one is the
  finding; an unnumbered «восприемница» and «восприемника №2» are one godmother. A reference that settles on no one is
  RLA001's and is not compared. In a marriage, the bride's husbands and the groom's wives are late by construction (the
  living spouse is the other party): a widow may name several late husbands, and the rule counts none of them (the
  translator wires the first to the bride; a later one, and a groom's late wife, stay profiles with no edge). The
  rule runs on records JSON too (`on_json`) and refuses a hosted write. A corpus that holds such a record fails
  `dsllint` until one of the two is corrected; the corpus this release was measured on holds none.
- `ui-v1.json`: an enumeration's members carry `single` where the plugin's hints name the members one person has one
  of (`single` of `[enums.<name>]`; a member the enumeration lacks is refused, `records.ui.unknown_member`).
  `relationship` names father, mother, husband and wife; the in-laws, the step- and foster relations and the
  children stay many. RLA004 reads this one fact, and the review page is to.

### Changed

- A village addressed by its records' ids (`[geni] addresses = "r1"`) whose `legacy=[…]` is all gone names its union
  folds by key: a `geni_union`'s `union_names` by the key each union's record gives it (`<record>#<kind>`), the
  profiles of `undocumented_partner`, `undocumented_children` and `exclude_children` by a mention's id (`…/head` for
  a household's implied head) or a fold's person id. The translation folds a union by its own sources' keys and reads
  a hint's key as the res_name its appearance is minted as, so the tree is the one the res_names made, byte for byte;
  a hint naming an appearance minted later makes the translation run again, as a fold by mentions does. While a
  `legacy` string stands the union side is res_names, as before, and once it is gone res_names still read as before
  (`verso r1-finish` writes them in keys). A key beside a `legacy` string, or keys and res_names together, are
  refused wherever the folds are read (every command that translates the village, `verso folds-check`), a key no
  record of the village holds by every command that translates it, and a key of a record that holds no such union is a dead union name.
  `verso r1-move` rewrites a keyed union fold's keys with the record's other ids. The fold's name, `geni_union`'s
  first argument, stays as written: it is no address.
- A village addressed by its records' ids (`[geni] addresses = "r1"`) whose `geni.py` writes no `legacy=[…]` any
  more folds by its persons' mentions: the fold of a person with a `geni(…)` entry is the profiles of its mentions'
  personas (an `implied` head: its household's stub), matched by the res_name each is minted with — no spelling
  alias, no surname token stripped. A res_name minted for a folded and an unfolded appearance, or for two persons,
  is refused; one the translation asks of before its appearance is minted (a union fold's `undocumented_children`
  naming a later record) makes the translation run again with the move list the first run completed, so a lookup
  never answers otherwise than the finished fold. While any `legacy` string stands, the village folds by them as
  before, spellings and keepers resolved as before.
- In that mode, while `legacy` stands, `verso generate-tf` and `verso folds-check --translate` also refuse a
  `legacy` string that folds a household's head stub its person does not name by `implied(…)`, saying the
  `implied(…)` to write: the fold the mentions keep once `legacy` is removed. The strings were already held to the
  mentions (a string reaching a record the person does not mention, a mention no string reaches).
- Once `legacy` is gone, `_moved_consolidated_profiles.tf` takes a fold's sources from the person's mentions the
  translation gives a profile, in the person's order. `keeper` is a mention's id, refused unless it is one of those
  mentions; a `moved=True` fold of two profiles or more that writes none is refused (`verso generate-tf`, `verso
  folds-check --translate`), since the first mention need not be the profile the `legacy` order kept. A person with
  a `geni(…)` entry none of whose mentions the translation gives a profile is an error. A mention no record of the
  village holds is refused by every command that translates the village. `verso merge-plan`, which does not
  translate, refuses such a village; FKN001 says once that it did not check it.
- In that mode a `geni(…)` entry of a person with mentions and no `legacy`, beside entries that write it, is refused
  wherever the folds are read (every command that translates, `verso folds-check`), naming both groups: the village
  folds by its strings or by its mentions, never by both.
- `verso r1-migrate` refuses, before it writes anything, a village whose keyed tree `verso generate-tf` would
  refuse for its folds (a `legacy` string folding a head stub with no `implied(…)`, a mixed village).
- On a village keyed by its records' ids (`[geni] addresses = "r1"`) `verso moved-blocks` and
  `verso canonicalize-legacy-tf` refuse, exit 1, before reading a plan or a tree: they pair profiles by the res_name
  form, and a keyed village has no renames — a re-read name is an `update` of its key; a corrected record number,
  sex, shelfmark or year is `verso r1-move`, a shift between a record's slots is `verso verify-plan`'s
  `identity_shift`. A res_name village is as before. `canonicalize_legacy_tf.main` takes `argv`.
- `merge_plan.record_slot` reads a persona's key (`r1:…/<role><slot>`) as (record id, role); a person's id, a record's
  id alone and a union's key are no slot (None). `renamed_record` is None for a key: a re-reading moves no key, so
  `verso merge-plan` over a keyed plan never resolves a merge as a renamed record. A res_name is read as before.
- `verso stale-stubs --suggest` on a village keyed by its records' ids matches as on a res_name village: the config's
  entries and the corpus (the translation's res_names) are res_names in both modes. A key (`r1:…`) is neither asked
  about nor offered — `stale_stubs.suggest` returns None for one and skips one in its corpus, rather than reading its
  segments as a res_name's record marker.
- `verso detector` refuses a village keyed by its records' ids (the directory of `--config` or of `--plan`), exit 1,
  before it reads the plan: a keyed plan names keys, and the detector writes them into a fold's res_names and prints
  `geni_union.<label>` blocks and `terraform state mv` of labels. There a fold is written by `verso tree-conflicts
  --write` or by hand, and the state blocks of folds and unions by `verso generate-tf`. `--normalize-sort` reads no
  plan and works as before. `detector.main` takes `argv` and returns its exit code.
- The folds' writer (`verso tree-conflicts --write`, `fold_writer.write_folds`) on a village keyed by its records'
  ids (`[geni] addresses = "r1"`) takes a fold named by keys, as the keyed state names its profiles — a mention's id
  (`r1:…`), a household's implied head (`<household>/head`) — and reads each as the res_name its profile is minted
  with; res_names are taken as before. While a `legacy` string stands it writes the fold byte for byte as on a
  res_name village. Once none does it writes no `legacy`: a new fold is the person's mentions and
  `geni("<id>", keeper="<the survivor's mention>", moved=True)` — the survivor the fold's key names, or the one
  profile of the person carried or of the fold —, its id the survivor's name (`verso.ru.folds.rules.slug_of`, the
  slug of its mention; `_2`… where taken), not a res_name stripped. A fold extended gets the mentions, `moved=True`,
  and keeps its keeper; where it has none and is of two profiles or more after, it writes one: the survivor named, the
  one profile of a pending fold, or the first mention of an applied one (its profile is the person's key: the `moved`
  does nothing). A person with no `geni(…)` entry keeps its id. Not written, a note: two profiles and no survivor
  named, none, a survivor with no name (a household's implied head), a person with a `geni(…)` entry absorbed. A
  write is loaded again as the keyed translation reads the folds (a village by `legacy` and by mentions at once is
  undone).
- `verso stale-moved` on a village keyed by its records' ids (`[geni] addresses = "r1"`) builds the keyed tree as
  `verso generate-tf` does and holds its keys to the state (`terraform state list` or `--state-file`), each instance
  apart (`geni_profile.p["a"]`, `geni_profile.p["b"]`; a data source, a module's resource are none): a fold's blocks
  are the keyed tree's (`generate_tf.keyed_consolidation_blocks`, the derivation `_moved_consolidated_profiles.tf`
  is written by), and `--prune` takes `moved=`/`keeper=` off an inert fold's `geni(…)` (a fold no longer pending needs
  no keeper). The hand batches `_moved_r1.tf`, `_moved_r1_fix.tf` and `_moved_person_ids.tf` are held block by
  block — a `moved` inert once its source has left the state, an absorbed pair once its label has too —, `--prune`
  dropping the inert blocks (the file written again by its tool's writer, deleted when emptied; never
  `_moved_r1_reverse.tf.off` or `r1-map.tsv`). `--prune` also pins in `union_keys.tsv` every union of more than one
  source whose key the state holds and no line pins (`r1_migrate.pins`; a pin there wins, a line naming another key is
  refused, exit 1, nothing written), so a smaller source joining later moves no key. A plain run lists the three
  (`--json`: `batches`, `pins`); `--strict` exits 1 on an inert fold or block; a tree that cannot be built exits 2.
  The command is `verso.ru.cli.stale_moved` (the plugin's table); `python -m verso.ru.consolidation.stale_moved` on a
  keyed village refuses, exit 2. A res_name village is as before, byte for byte. `stale_moved.state_addresses`,
  `stale_moved.state_list`, `stale_moved.parser`, `r1_migrate.render_batch`, `r1_migrate.pins(header=)` and
  `verso.ru.targets.geni.person_ids` (the file `verso folds-repin --person` writes) are new.
- `wedding-calendar` explains a loose ban (Tuesdays, Thursdays, Saturdays, the eves of feasts, Meatfare Sunday) in
  plainer Russian: the church did not marry on these days, yet often did, so the day is worth reading again but may
  well be right. The key `facts.signal.wedding_calendar.loose_why` and its parameters are unchanged.

### Fixed

- `verso <command>` says the folds' errors — folds that do not load, or a fold by mentions the translation cannot
  make — one line each, exit 1, where a traceback stood (`verso facts`, `verso generate-timeline`, `verso
  generate-familio-tf`, `verso review-ratchet` and every other command that translates a village). `verso
  folds-check --translate` reports a fold the translation cannot make as a finding, and `verso generate-tf` the
  folds' errors as a list, exit 2.
- A village folding by its mentions refuses a mention two persons claim wherever its folds are read, not only where
  they are checked against the records, rather than fold it into the first.
- A fold by mentions translated again says a skipped DSL file once, and keeps a config given to
  `translate_village(config=…)`.
- A keeper that is not the id of one of the person's mentions, in a village with no `legacy` left, is said to be
  that, not "not among legacy".
- `verso generate-tf` on a village keyed by its records' ids chains the keyed tree's state blocks
  (`_moved_consolidated_profiles.tf`, `_moved_pinned_profiles.tf`) after every hand batch beside them (each other
  `_moved_*.tf` of the tree's directory: the migration's `_moved_r1.tf`, `_moved_r1_fix.tf`, `_moved_person_ids.tf`),
  which stay as written: a fold's `moved` into an address a batch already leads into — a person's id renamed and a fold
  into the new id — points at the batch's source (the keeper → the old id → the new), where Terraform refused two
  `moved` into one address. A `moved` that cannot be chained after them (a fork, a cycle) or a batch block of no
  managed resource is refused, exit 2. A tree whose blocks share no address with a batch moves no byte.
  `foreach.chain_moved` takes `after=`.
- The fold writer of a keyed village takes no new person's id that a pending `moved` of `terraform/geni/_moved_*.tf`
  still leads out of (`geni_profile.p["<id>"]`: a rename or a forget not yet applied): declared again, Terraform
  would refuse the plan, the moved object still existing. The id is numbered past it. `verso.ru.targets.geni.batches`
  (`moves`, `left_keys`) is new.
- `verso generate-tf` on a keyed village refuses, exit 2, any `moved` — of a hand batch or of the tree's own state
  blocks — whose `from` is an address the tree declares again (a key forgotten and then taken back by a record's
  corrected id, a person renamed into an id a pending rename leaves): Terraform's own refusal («Moved object still
  exists»), said before the plan, the file and the address named.
- `verso r1-move` reads the state: `--state STATE.json` (`terraform state pull`'s JSON, read as `verso r1-migrate`
  reads it; `verso.ru.targets.geni.state`), which `--write` needs. A key it would move into that the state already holds is
  another resource's — moved there, the plan would destroy that one and give its place to the record moved — and is
  refused, the recipe said: a shift (№ 4 read as № 5 and № 3 as № 4, both applied) is carried one record at a time,
  from the end whose new id is free, each applied and its blocks pruned before the next. Before, `r1-move 3 4` was
  taken there and wrote moves into № 4's live keys. A key of NEW, or one it would move into, that a pending `moved` of
  a hand batch leads out of (a forget, another move not applied) is refused too: Terraform refuses the plan, the
  moved object still existing. The docstring no longer says a shift is refused as OLD still in the translation.
- `verso folds-repin --person OLD=NEW` refuses a NEW whose key a pending `moved` of a `_moved_*.tf` leads out of (a
  rename B → C not yet applied, then A → B), which Terraform would refuse at the plan.
- `verso stale-moved` reads a keyed tree whose hand batch leads out of an address it declares again (which
  `verso generate-tf` now refuses), so that the applied block can be pruned; `r1_migrate.keyed_tree(declared=False)`,
  `generate_tf.keyed_state_blocks(declared=False)`.
- `verso stale-moved` on a keyed village judges every fold, every hand-batch block and every `removed` by what the
  state reaches: the addresses it holds closed along every `moved` (the hand batches' and the tree's own state blocks'
  together, `stale_moved.reached`). A block whose source (a `removed`: its label) is reached is load-bearing though the
  state does not hold it; only what nothing in the state reaches is inert. Before, a fold whose keeper a pending
  `r1-move` carried, and a middle link of a pending chain (`r1-move 3 4` then `4 5`; a person renamed twice), were
  judged inert and pruned, and the live resource landed on a key nothing declared: destroyed.
- `verso stale-moved` on a keyed village follows the state along every hand batch — each `_moved_*.tf` but the
  tree's own, a `_moved_manual_profiles.tf` written by hand among them —, the set `verso generate-tf` and
  `verso r1-move` chain after, from one definition (`verso.ru.targets.geni.batches.hand_files`, `GENERATED`). Before,
  it read the three files of our tools alone, and pruned a fix's link the state reached through a hand file: the live
  resource destroyed. A hand file no tool of ours writes is read for reach and never rewritten.
- `verso generate-tf` on a keyed village refuses, exit 2, two hand `moved` into one address — in one `_moved_*.tf` or
  across two — and any hand `moved` the chain would write otherwise than it is written: Terraform refuses the plan
  («Ambiguous move statements»), and the chain redirected one of them silently.
- `verso r1-move` holds a block it wrote already to the state too: run again over a state that holds its target (the
  block applied since, or written over a state out of date), it is refused, the block named as written already.
- `verso folds-repin --person OLD=NEW` reads the state: `--state STATE.json` (`terraform state pull`'s JSON), which
  `--yes` needs, and a NEW whose key the state holds is refused — a person struck from `persons/*.py` and `geni.py`
  while its profile still lives, never forgotten: renamed into, the live profile would take OLD's data, where the plan
  showed a destroy before. `verso.ru.targets.geni.state` (`held`, `read`) is the reader `verso r1-move` shares.
- The fold writer of a keyed village takes no new person id that is a profile's key the state holds:
  `write_folds(held=)`, which `verso tree-conflicts --write` gives from the `terraform state pull` it reads already.
  A caller with no state — or a tree-conflicts whose state pull failed — falls back to the keys the tree on disk
  declares (`foreach.keys_declared`), which miss a person struck after the tree was last generated.

## 0.1.82 — 2026-12-20

A corpus's output moves nowhere by this alone: a record without `tag=` keeps its id, and a village without
`[records] r1_tags` names its godparents by the slot as before. One switch, `[records] r1_tags = true` in a
village.toml, turns on both the godparents' roles by sex and the checks REP001–REP004; `verso r1-rekey --write`
sets it, so the move of a village's ids — its repeats by their tags, its godparents by sex — is a declared change
of that village's ids, made on a commit of the corpus's own, with the map of what moved (`old_id<TAB>new_id`).

### Added

- The names and the святцы answer with no workspace: where no `verso.toml` is found from the working directory up and
  `VERSO_WORKSPACE` is unset, `verso names explain`, `verso svyatcy near` and `dates` answer from the names base the
  package ships, alone, and say so once on stderr with why no workspace was found. In Python the functions of
  `verso.ru.naming` do the same once `use_base_without_workspace()` is called, or inside
  `with base_without_workspace():`; without it they need a workspace and fail as before.
  `verso names add`, `remove`, `pin`, `unpin`, `check` and `verso svyatcy coverage` refuse with a line saying they need
  a workspace. A workspace found, or named by `VERSO_WORKSPACE`, always wins; inside one nothing moves.
- `verso.core.workspace.WorkspaceNotFound`, the `WorkspaceError` of a search that found no `verso.toml`, and
  `workspace.current_or_none()`, the workspace or None when there is none to find.
- `verso.core.targets.geni.address`: a Geni resource's address in either of its forms, written and read in one
  place — the label of the past (`geni_profile._1913_01_30_x`) and the key of a `for_each` block
  (`geni_profile.p["r1:…"]`, the key an HCL string). `render`, `ref`, `hcl_string`, `parse`, `from_change` (a plan's
  `resource_changes[]`), `from_state` (a state's `instances[]`), `name_of`, and the labels a move leaves:
  `absorbed_<hash>`, `pinned_<hash>`. Nothing calls it yet: what a corpus writes does not move.
- `tag=` on every record and record set of the DSL: a repeat of a number states its own mark, and its `r1` id
  is cited by it (`…/birth/m1~февр`, `…/m_a`, a set `<book>~<tag>`) instead of the counted `~k`; the first of a
  group states none and keeps its id. A tag is short text without `%`, `/`, `~`, `;` or a space, not all digits.
- `[records] r1_tags = true` in a village.toml: the village's godparents are named by sex in their ids —
  `godfather`, `godmother`, the second of one sex `godfather2` — by `gender=` where the call states it, else by
  the slot (1 and 3 a man, 2 and 4 a woman), never by the names' dictionary. The records JSON's `role` and
  `slot` stay the slot's. `RecordIds.for_village`, `RecordIds.persona`, `Ids.persona` name a persona so.
- `verso r1-rekey --village DIR [--write]`: the tags a village's repeats take (a book numbered by the month by
  the month, `февр`; else the letters, `b`, `c`), the `gender=` of every godparent the record holds as of the
  other sex than the slot's, a letter for the second record set of a book and after, and the map of every id
  that moves (`old_id<TAB>new_id`, on stdout). `--write` writes the DSL by its calls, the mentions of
  `persons/*.py`, the review ratchet's lines on the edited records' new fingerprints (a record on Geni stays on
  it) and `[records] r1_tags = true`; a file it cannot match call for call, one that does not load, or a tag
  named twice refuses the village and nothing is written.
- A tag named twice in a group (of records, or of a book's sets) is refused by the ids (`FormatError`), and so is
  a tag with an invisible character (U+200B, U+00AD).
- Linter `repeats`, hard, on only where the village says `[records] r1_tags = true`: REP001 a repeat of a number
  with no tag, REP002 one tag twice in a group, REP003 two record sets of one book without their own tags,
  REP004 a godparent the names' dictionary reads as of the other sex than the slot's, with no `gender=` (a
  quick fix writes it).
- `[geni] addresses` in a village.toml: `"res_name"` (not written) or `"r1"`; anything else is refused.
  `verso.core.corpus_data.addresses_mode`. In `"r1"` mode `verso generate-tf` computes the key of every Geni
  resource the translation declares, from the records' ids (`verso.ru.targets.geni.translator.keys.GeniKeys`):
  a fold's canonical (of a `geni(…)` entry) its person's id, every other profile its persona's id whether or not
  `persons/` names it; a union `<record id>#<kind>`
  (`#parents`, `#couple`, `#family-3` …: a roll's union by exactly the members whose names its res_name label is
  built from, in the label's order, a fold's by the members its partners are), the
  key `terraform/geni/union_keys.tsv` pins for one of its sources where there is one; unpinned, a union one file
  merged from several records by a coincidence of labels is refused, and a fold of unions takes its sources'
  smallest key, numbers compared as numbers. A key or a source on two lines of `union_keys.tsv` is refused; a document its record's id. A resource it cannot key (a duplicate key, a canonical
  no person reaches, an appearance minted twice) stops the command with exit 2 before anything is written. With
  the switch off no byte moves.
- In `[geni] addresses = "r1"` mode `verso generate-tf` writes the keys: every generated file keeps its name and its
  resources' bodies, as one `locals { geni_<type>_<file stem> = { "<key>" = { … } } }` per type, a reference to a
  profile of the module `geni_profile.p["<key>"].id`; a new `resources.tf` declares the three resources,
  `geni_profile.p`, `geni_union.u`, `geni_document.d`, each a `for_each` over the `merge` of its type's locals
  (`local.geni_union_managed` of a hand-written `managed.tf` with the unions), one `try(each.value.<attr>, null)` an
  attribute; a body with an attribute the list does not have is refused (exit 2). A profile with `lifecycle { ignore_changes }` is refused in this mode (exit 2). In a union's lists only
  `"profile-<digits>"` is a Geni id there; the res_name mode reads ids as before. `resources.tf` is removed when a
  tree goes back to res_name addresses.
- `RecordIds.document(record_set)`: a record set's id as the records JSON names its document; `RecordIds.walk`
  takes the file's path in its village (`file=`).
- In `[geni] addresses = "r1"` mode the folds' state blocks are written in keys, by a full run (a `--year`
  run writes none, as in the res_name mode): a fold with `moved` moves its keeper's
  profile (`geni_profile.p["<persona id>"]`) onto the person's (`geni_profile.p["<person id>"]`), and every other
  source — every source of an `adopt_external` fold — is moved out to `geni_profile.absorbed_<12 hex>` and
  `removed { destroy = false }` there (Terraform refuses a `removed` of one instance). A fold's `keeper` may be
  written as the id of the person's mention in such a village. A profile with `lifecycle_ignore_changes` is a
  resource of its own, `geni_profile.pinned_<12 hex>`, every reference to it so; `_moved_pinned_profiles.tf` moves
  it there from `geni_profile.p["<key>"]`, and back when its pin is lifted. Every `moved` written is chained
  (`foreach.chain`): one that would share its `to` with an earlier one points at that one's `from` (a lifted pin of a
  folded profile goes `pinned_<12 hex>` → its keeper → the person); a fork or a cycle stops the command (exit 2).
  `GeniKeys.minted_key`: the key a res_name's appearance had before a fold.
- In `[geni] addresses = "r1"` mode a record set's document (a name list) is never keyed by a counted set id
  (`<book>~2`, a second untagged set of its book, which moves when a set is inserted before it): `verso generate-tf`
  stops (exit 2, `geni.keys.counted_list`) naming both sets, and the set new to the book states `tag=`.
  `RecordIds.counted_after(record_set)`: the book's first untagged set a counted set was counted after;
  `RecordIds.site(record_set)`: its file and the name the file binds it to.
- In `[geni] addresses = "r1"` mode no resource's key — a profile's persona, a union's source, a record's document —
  is built on a counted record id (an untagged repeat's `~k`, a numberless record's `_k`, k ≥ 2, which moves when a
  record of its number is inserted before it, a tagged set's records among its book's too; a folded source keys
  nothing, its fold's state blocks naming the address it had): `verso generate-tf` stops (exit 2, `geni.keys.counted_record`) naming every such
  record by file and line with the record that holds the first of its key, and the record new to its group states
  `tag=` (REP001; `verso r1-rekey --write` writes every tag). `RecordIds.counted()`: those records;
  `RecordIds.walked(record)`: its file and the file's records.
- In `[geni] addresses = "r1"` mode a `--year` run translates the whole village as a full run does — its ids, keys,
  references and `resources.tf` are the full run's (a card, whose book states no year, is counted among every year's
  cards; a year's unions and folds reach profiles of other years) — and writes of it the files a res_name year run
  writes (`mk_`, `rs_`, `ext_`, `list_` files of its years) and `resources.tf`; a stale file a full run would not write
  is merged by none. Such a run with `--strict` fails on a file of any year that fails to import. A key held twice
  is checked twice: within a run by `GeniKeys` (a duplicate key stops `verso generate-tf`), and across the maps
  `resources.tf` merges — the generated files, a hand-written `managed.tf`'s `local.geni_union_managed` — by
  Terraform: per type `resources.tf` lists the merged maps' keys once (`local.keys_of_<type>`) and an output `<type>_keys_once = true` holds the precondition that none
  is held twice, so `terraform plan` fails naming them and the maps that hold each. A map that holds one key twice
  itself — a hand-written one; `GeniKeys` refuses it in a generated one — Terraform keeps the last of silently, and no
  precondition sees it. The outputs are a plan's only change on their first apply;
  `make tf-apply`'s gate and `make tf-drift` read resources alone.
- An album's stanza of `scans.toml` may declare the printed form of its book: `form = "pre1838"` — a book printed
  before the Synod's form of 1838, the whole row on one page, the day written out at the head of the names column,
  ч. 1 with a narrow column of the christening day and ч. 2 with the sureties on the same page. `zoom --col`,
  `crops --part`, `rows` and a proofsheet's `column` crop cut by its presets (`zoom --col baptism` is the new
  christening column; `name`, `parents` and `dates` land on the one names column), `--form` overrides the stanza,
  and a word that is no form is refused with the forms there are. A stanza without `form` cuts as before.
  In Python: `Stanza.form`, `stanza.form_for`, `zoom.FORMS`, `zoom.DEFAULT_FORM`, `zoom.columns_of`, a `form`
  argument to `column_window`, `resolve` and `rows.count_window`, and `cli.add_form_flag`, `cli.form_of`.
- `zoom --col` now names every form's columns (`baptism`, `couple`, `confession`, `burial` beside the usual
  ones) in its help and its choices; a column of another form than the album's is refused by the presets, exit 1,
  with the album's form's columns, where argparse used to refuse it with exit 2.
- A stanza's `form` of another kind than a string is carried as TOML wrote it rather than read as none: `form = 1838`
  is the usual form, `form = true` or a list a word the presets do not know, refused.
- `verso verify-plan --moves-only` (`check_plan(..., moves_only=True)`): the gate of a migration's batch — every
  resource change is to be a `no-op` (a move is one); an update, a create, a delete or a `removed` block's `forget` is
  `not_a_move`. A data source's read and the outputs (`output_changes`) are not read.
- `identity_shift`, an error of every plan: a profile keyed `r1:<record>/<role>` that an update turns into the person
  (sex, name, patronymic, surname) another key of its record had — that key updated or deleted — or whose own person
  a key of the record the plan creates takes; across records, keys that take each other's person round (a swap, a
  cycle of three or more; a chain of namesakes is none, and a swap whose one side is respelled is not seen —
  `--moves-only` refuses it in a migration). A keyed union's delete or replace is an error (a label union's delete,
  childless, stays a warning).
- `verso r1-migrate --village DIR --state STATE.json [--write]`: one batch of `moved` carrying a village's state
  (`terraform state pull`) from its labels to its records' ids. The village is translated once — its labels and its
  keys — and every managed resource of the state is followed along the config's pending `moved` (`_moved_*.tf`) to
  the label the translation declares and moved to its key; a data source is not moved; a union of the hand-written
  `managed.tf` moves to `geni_union.u["<label>#managed"]` and `managed.tf` is written as
  `locals { geni_union_managed = { … } }`, its references keyed. Every `moved` is chained with those `verso
  generate-tf` writes for the keyed tree (the folds', the pinned profiles'). Refused, exit 1, each class listed: a
  state already keyed (the village is migrated; `geni_profile.pinned_<hash>` is a keyed form), a state address with no
  pair (a module's resource among them), two into one, a pending `removed` of a state address, a block of
  `_moved_*.tf` it cannot read (a module's), a tree that cannot be keyed (a union two records share by a coincidence
  of labels: pinned in `union_keys.tsv` by hand) or does not load, a `managed.tf` that cannot be keyed, a pin naming
  another key, a migration written by half (`r1-map.tsv` or the batch back missing: restored from git, not rebuilt),
  and a migration already written whose map differs from this one's (the batch back is the first write's, against the
  config it removed). The folds'
  keeper-pin warnings are said beside. It prints the map; `--write` writes `terraform/geni/_moved_r1.tf` (sorted),
  removes the other `_moved_*.tf`, writes `r1-map.tsv` and `_moved_r1_reverse.tf.off` (the batch back, chained with
  the config it reverses to), sets `[geni] addresses = "r1"`, and writes the same bytes run again over the same
  state.
- `verso r1-migrate --write` pins in `terraform/geni/union_keys.tsv` every union built from more than one source (a
  fold of unions, a union pinned) to the key its `moved` points to — at the migration, before its apply, rather than
  after the first apply as the keys' design first had it — so that a source of a smaller key joining it later moves no
  key. A union a line already pins is left as it is; a line that names another key for it refuses the migration.
- `GeniKeys.union_sources(key)`, the keys a union's sources take; `foreach.chain_after(fixed, moves)`;
  `foreach.render_files(..., pinned_elsewhere)`; `generate_tf.keyed_state_blocks`, the keyed tree's state blocks.

### Changed

- An id's segment (rule `r1`, `verso.core.records.ids.escape`) is in NFC: a Terraform address keyed by the id reads
  its key so. An id written in NFD — a village, a name typed with a combining mark — moves to its NFC spelling; a
  corpus in NFC moves nothing.
- Every reader of a plan's or a state's addresses names a resource through `verso.core.targets.geni.address`, in
  either form: the consolidation tools (detector, triage-unions, document-sync, moved-blocks, merge-plan, the
  batches, stale-moved, the guid indexes of candidates and conflict-capture), `review-ratchet`, `facts`'
  compare links, `generate-tf`'s reading of the last `moved` blocks. A `for_each` block's keys are as many
  resources, not one `p`; a label reads as before. A data source a plan lists beside the resources is named by its
  label (it read as `geni_profile.<label>`). Familio's kin takes a record's id (`r1:…`) for a local name whatever
  its segments spell.
- `verso.core.records.ids.ParsedId.repeat` is text: a counted repeat's `"2"`, or a record's tag. `Token` stays the
  pair `(prefix, number)` a caller unpacks; a record's tag is asked apart (`entry_tag`, `Citation.entry_tag`) and
  `Ids.record_id` takes it as `tag=`.
- `verso <command>` says a record the ids refuse (`FormatError`: a tag named twice, a record with no sex) in one
  line, `verso <command>: <why>`, in place of a traceback; the exit code stays 1.
- REP003's `untagged` says, as REP001's does, that the set new to its book states `tag=`, not the one named
  already.

### Fixed

- `verso r1-rekey` tags a group of more than 25 repeats — the records of one book, sex and number, or its records
  without a number — and a book of more than 26 record sets: past `z` the letters go on as `aa`, `ab`, … `zz`,
  `aaa` …, passing over a tag the group holds already; it failed there before. A group of 25 or fewer repeats takes
  the tags it took.
  `verso.ru.records.repeats.tag_letters`.

## 0.1.81 — 2026-12-18

### Changed

- `modernize_orthography` gives «й» for the «і» of a few loanwords, where «і» before a vowel stood for «й»: a word
  that starts with маіор-, маіол-, маіонез-, раіон-, іодист-, іодоформ- or іорк-, and the word іодъ, its case kept
  (маіоръ → майор, Нью-Іоркъ → Нью-Йорк; Іодко keeps «и»). The stems are data, `verso.ru.naming`'s
  `data/orthography/i_as_short_i.toml`, each with the pre-reform text it is written in. Every other «і» is «и», as
  before (Марія, Родіоновъ, Іоаннъ). The reading vocabulary's key (`verso.ru.reading.people`) follows it. A name of a
  corpus that starts with one of the stems and has no `last_name_modern_orth=` moves: its modern form, and what is
  made of it. On the corpus this release was measured on, nothing moves: every such name there already has its
  modern form.
- The development tools: ruff 0.17.7, pytest-xdist 3.9.0.

## 0.1.80 — 2026-12-16

### Fixed

- `verso tree-conflicts --write` writes where it read. An explicit `--config generate_config_names.py.legacy`
  on a village that writes its folds read the folds but appended into the `.legacy`; a missing config of another
  name on such a village was read as nothing but written as the folds. One rule now decides both
  (`verso.core.pipeline.config.folds_stand_in`), and `verso detector --write` and
  `verso conflict-capture --write`, which take a `--config` too, follow it. So does
  `verso detector --normalize-sort`: a `.legacy` beside the folds is refused as the folds are (they have no sort
  order), and a config that does not exist is refused with a message instead of a traceback.
- `verso tree-conflicts --write` on a village with neither a config nor folds is refused (exit 2) before Geni is
  asked, instead of a `FileNotFoundError` traceback once the merges were found.
- On a village that writes its folds, the report's AUTO line names the fold into the person (`persons/`, `geni.py`)
  instead of the config's `profile_names`. The «Tree conflicts» guide names the first steps after `--write`
  (`lint-config` or `folds-check --translate`, then `generate-tf`). Nothing a corpus generates moves, nor any
  command's help.

## 0.1.79 — 2026-12-14

A page of a spread is shown wider: 5.5% of the frame's width past the middle, where it was cut 0.75% past it. A gutter
photographed by a phone lies off the middle by 1.5% of the width at the median and up to 5.2%, and the text beside it was
cut off its page. Nothing a corpus generates moves, and no window moves: every window, column and preset stays a fraction
of the leaf as it was cut, and lands on the very pixels it did. What moves is what `verso scans` and the proofsheet show
of a page of a spread to its edge — `headers`, `spread`, a proofsheet's page and spread band, and a `crops` window
reaching the leaf's edge now carry the strip of the facing leaf by the gutter.

### Added

- `verso.core.scans.image.show_half` and `Shown`: a half of a spread as it is shown, `SPREAD_SHOWN` (0.055 of the
  frame's width) past the middle, with the leaf `cut_half` gives marked on it; `verso.ru.scans.album.show_page`. A
  window in the leaf's fractions lands on it through `Shown.column`, `span` and `fraction`.
- `level_crop(..., leaf=(left, right))`: a window of a leaf lying inside a wider image, taking the image beside the leaf
  past it and paper white past the image; `carry(..., spill=)` lets a carried window run past the leaf across.
- `verso.core.scans.window.SPILL` and `within`: a window may run 0.1 of the leaf's width past it across, onto the strip
  by a spread's gutter; `zoom --box` and a proofsheet's `box` and marks take such a window, level or slanted.

### Changed

- `verso scans headers`, `spread`, `crops` and the proofsheet's `page` and `spread` crops show a page of a spread with
  the strip of its facing leaf by the gutter (`show_page`). A `crops` window's edge at the leaf's edge (exactly 0 or 1,
  as every preset's outer edge is) reaches the page's edge as shown; any other edge is where it was. `zoom`, `rows` and
  every window inside the leaf cut what they cut.

## 0.1.78 — 2026-12-14

A corpus whose death records write dysentery as text («дизентерия», «от дизентерии», «дизентериею», «дизентерией», in
either spelling) fails `dsllint` on the new pin: `SLC002` is a hard check and asks for `DYSENTERY`. Writing the
constant instead moves no generated byte of the record whose text is «дизентерия»; a record that wrote another form
takes the constant's text. A record listed in the review ratchet changes its fingerprint with its code:
`verso review-ratchet --village V --rebind FILE` repoints its line.

An album's pages are now one calculation for every reader of an album — `verso scans`, the proofsheet and the review App — and an album can carry a marking in its stanza: which pages each frame holds, for albums named anyhow. Nothing a corpus generates moves. In `verso scans` and the proofsheet, an album with `scan_folio` is now named by leaf, as the App already named it, and an album named the archives' way (`л.069об-070.jpg`) that has no stanza is read by leaf where it was read by position («кадрN»); one that has a stanza is still read by position until it is marked.

### Added

- A cause of death of its own, `DYSENTERY` («дизентерия»), in `verso.ru.dsl.causes_of_death`, apart from `DIARRHEA`
  («понос»). The linter's constant check (`SLC002`) asks for it where a record writes «дизентерия», «от дизентерии»,
  «дизентериею» or «дизентерией», in the old spelling too; the Google Sheets importer writes the constant for them.
- `verso.ru.scans.pages.album_pages`: an album's pages, one calculation for `verso scans`, the proofsheet and the review App — the album's marking, else its frames' names (`frames`, `single`, `scan_folio`), else their place; `count` gives each frame its pages from a marking's anchors (forward and back, by each frame's shape), `marked` writes them into the marking.
- An album's marking in its stanza of `scans.toml` (`verso.core.scans.marking`): `marking = [ … ]`, one inline table a frame keyed by its file's name and size — `kind`, `anchor`, `manual`, `of`, `turn` and the resolved `pages` — with `checked` and `selective`; read, checked (`problems`) and written back line for line (`render`).
- The archives' own frame names read by leaf: `Ф.Р-1 оп.2 д.3 л.069об-070.jpg`, `л.123об.-124.jpg`, `л.112а.jpg` (`parse_frame(name, archive=True)`), for an album with no stanza yet and for the count; an album that has a stanza keeps its reading by position until it is marked.
- `Stanza.scan_folio`, `Stanza.marking`, `Stanza.turn_of`; `verso.ru.scans.album.read_album`; `verso.ru.scans.folio.check_pages`.

### Changed

- `verso scans` (`check`, `headers`, `crops`, `spread`, `zoom`, `rows`) and the proofsheet read an album's pages through `album_pages`: an album with `scan_folio` is now named by leaf there too, as the review App names it; an album with no stanza whose frames carry the archives' own names is read by leaf, not by position; a marked album takes its pages and per-frame turns from its marking. `check` says what a marking lacks — frames not marked, new, gone or replaced, values dropped — and fails on a frame gone or replaced and on a page two frames hold.
- `Stanza.rotation_for` (and so `stanza.rotation`) of a marked album gives the turn of the frame that holds the page.

### Fixed

- `verso tree-conflicts --help` described only a village that keeps its `generate_config_names.py`: the command
  "wires into the consolidation config", `--config` was a "config file", `--write` "appends into the config". On a
  village that writes its folds (`persons/`, `geni.py`) the default `--config` names no file and the folds are read
  and written, as `verso detector --help` already says. The help now says so: what `--write` writes on either kind
  of village, and that a relative `--config` is taken from `--village`. The default stays: it is how the command
  finds a fold village. A corpus that records the commands' help sees `verso tree-conflicts --help` change; nothing
  else moves.

## 0.1.77 — 2026-12-13

### Added

- An AI's `#` notes apart from the researcher's: a DSL note whose every line is marked `# ai:` is exported under
  `ai_note`, beside `note` on the same node (records v1, additive), and a GEDCOM file writes it after the researcher's,
  opened once by «ИИ: ». A run of `#` lines is cut where the mark changes, and each piece binds as the run would.
- `verso notes mark-ai [VILLAGE …] [--write]` marks every unmarked note of a corpus (no line added or removed, the
  tree and the notes read back the same), and `verso notes accept FILE…` keeps the researcher's own notes in their list.
- `verso.toml` `[notes] ai_marked` and `researcher`; dsllint NTE001 (hard, where `ai_marked`: an unmarked note the
  researcher's list does not hold) and NTE002 (advisory: a mark misspelled, `#ai:`, `# AI:`, `# ИИ:`).
- `verso.ru.numbering.numbered_by_sex(book)`: whether a book is numbered by sex (both sexes have a № 1), the kind
  `next_number` numbers by — for a caller that asks whether a number is taken (by a record of its sex, or by any).

### Notes

- A consumer that validates records JSON against an older closed schema refuses `ai_note`, as it refuses `note`; an
  older library reads `# ai: …` as the researcher's note «ai: …». A workspace that writes `[notes] ai_marked` or
  `researcher` is refused by an older library.

## 0.1.76 — 2026-12-12

### Added

- The people index answers who a man's wife is on a record's day (`PeopleIndex.wives_for`): of the women the
  facts layer pairs him with (`SpouseOf` — a wedding, a birth's parents, a burial's widower, a двор), the last he
  married by the day, if she is not dead by it; with no marriage by then, or a widower by then, the first after
  it. Namesakes of his, and a wife seen with him after a later wife's wedding, give every one a row. A sighting
  carries where its spouse's stands (`Sighting.spouse`); `spouses_of` reads the pairs off the facts.
- The interface schema names the slot whose person a page offers as another slot's wife on the record's day
  (`wife_of`): a birth's and a christening's mother, of the father. The page asks the people index for his wife
  there without knowing a kind of record of its own.
- `verso scans proofsheet check|build|answers`: a sheet of questions for the owner about readings of archival scans. A spec (`proofsheet-v1`, TOML) names the questions and the records and windows to cut; `build` writes one static page with the crops as files beside it, contact sheets for the session to look at, and a manifest; `answers` reads the block the page copies into `answers.toml` beside the spec. The plugin `verso-reading` gains the skill `proofsheet`.

### Changed

- The people index (`verso.ru.persons.people.PeopleIndex`) no longer hides a person whose life only a record
  not yet checked against its scan (`reviewed=False`) rules out on the record's day — a misread age or burial.
  Such a person is offered after those every record lets stand, marked `PersonSuggestion.unreviewed_life`;
  what the checked records rule out stays out. A sighting says whether its record is checked (`Clue.draft`), and
  `verso.ru.persons.lives.checked_only` reads a clue as the checked records alone would date it.

## 0.1.75 — 2026-12-12

### Changed

- A new record of a metric book is numbered by its book's numbering (`verso.ru.numbering.next_number`, used by
  `verso.ru.dsl.source.insert`): in a book (a `book(…)` of the record set, where it holds several) numbered by sex —
  both sexes have a № 1 — the previous record of its sex + 1; in any other, the neighbour's + 1 as before. A sex the
  page gives the new record renumbers it unless a number is given too. No corpus output moves: only a record being
  added is numbered.

### Fixed

- `verso tree-conflicts --write` named `verso detector --write` for the union blocks as the next step, but no writer
  writes them: `detector --write` writes profile folds. It now prints the steps as they are, with the village's
  paths: `verso lint-config` and `verso generate-tf` first (on a village that writes its folds, the fold report's
  `folds-check --translate` and `generate-tf`); a refreshed plan exported to `_plan.json`; `verso detector`, which
  prints the `moved` and `removed` blocks the merged unions need, to paste by hand; a plan exported again; and
  `verso verify-plan`. A REVIEW fold points at `verso detector --write` on a refreshed plan instead of
  `tf-consolidate-write`, which is no command. The guide (`geni.md`, «Tree conflicts») gains the second plan.
- `verso lint-config --help` took `--help` for a path and failed on `FileNotFoundError`. The command now parses its
  arguments with argparse: `--help` prints its usage; `[--json] [PATH]` and the exit codes are as before (1 on an
  error, 2 on a village that writes its folds). Bad usage, an unknown flag and a PATH that is not a file are
  refused with exit 2 and the usage, rather than read as a path or ended by a traceback; a path that begins with `-`
  is written `./-name.py`.

## 0.1.74 — 2026-12-11

### Fixed

- The consolidation tools' writers wrote only `generate_config_names.py`, which a village that writes its folds in
  `persons/` and `geni.py` no longer has: `verso detector --write`, `tree-conflicts --write`,
  `conflict-capture --write` and `stale-moved --prune` failed there. They now write the folds, as the hand recipe
  does, in the files' text with every comment kept:
  - a fold: each persona's `mention` (an unrecorded household head's `implied`) in the person's `person(…)`, the
    res_names at the end of its `geni(…)` `legacy`, with `moved=True`; a new person goes to `persons/<surname>.py`;
  - a merge note: a `GeniProfile(about=…)` at the end of the person's `geni(…)` `additional_info`;
  - a pruned fold: `moved=` and `keeper=` off its `geni(…)` entry.

  A fold that would lose data or that Terraform refuses is not written but named, for a human: a res_name another
  person holds, a person with options to absorb, a person keyed by its own res_name under `moved=True` (Terraform
  refuses `moved` from an address to itself — a new one takes an id of its own, with that res_name as keeper). The
  folds are loaded again after a write, and a write that does not load is undone. A village with its old config is
  written as before.
- `verso stale-stubs` and `verso lint-config` on a village that writes its folds say that
  `verso folds-check --translate` takes their place (exit 2), rather than check the adapter's view or fail on the
  missing file.

## 0.1.73 — 2026-12-11

### Added

- `scans.toml`: `single = ["90об", …]` in an album of spreads (`frames = "spread"`) names the frames shot as one
  page, by the label their name gives; each stays one page in `check`, `headers`, `crops`, `spread`, `zoom` and
  `rows`, as a frame that stands up already did. The stanza reader gives it as `Stanza.single`, and `load_pages`
  takes it as `single=`: a reader that sees only the frames' names, not their images, has it to go by.

### Fixed

- `verso merge-plan` and `verso lint-kin` (FKN001) read only `generate_config_names.py`, which a village that writes
  its folds in `persons/` and `geni.py` no longer has. `merge-plan` stopped («cannot load …»), and FKN001 checked
  nothing without a word. Both now read the folds as the translator does: the move list `make_consolidation` builds
  of them. `merge-plan` finds a dissolved key's records in `geni.py`'s history (`geni(key, legacy=[…])`), then in the
  old config's from before the codemod, and a village with neither folds nor a config folds nothing. On a village
  that keeps the old config both read it as before. `lint-kin` says so when the folds do not load (exit 2).
- `verso dead-code` (DEAD001, DEAD002) passes over a `.py` file removed between listing the tree and reading
  it — another pytest-xdist worker's temporary file — instead of crashing on `FileNotFoundError`; any other
  error reading a file still fails the scan.

## 0.1.72 — 2026-12-10

### Fixed

- `verso folds-migrate` translated the village with the old config's own objects and then wrote from them. The
  translator writes an override's place into the very event an `additional_info` item gave the profile, so the
  codemod wrote `known=` with that place (`Known(Burial(…, place=…))`), and `--check`, comparing with the same objects,
  could not see it: `generate-tf --strict` then found the override redundant (ROV001). The translator now gets a copy
  of the config of its own; the codemod writes, and `--check` holds, what the file says.

## 0.1.71 — 2026-12-09

### Changed

- `verso folds-migrate` runs the old `generate_config_names.py.legacy` through the config loader's new
  `verso.core.pipeline.config.run_config`, which `load_config` uses too. The codemod no longer keeps a loader
  of its own, and no longer sets a module's `__file__` by hand.

### Fixed

- A person written in `persons/` with no `geni(…)` call, which its mentions' shared res_name joins, no longer counts
  as a res_name the config names. The codemod names such a person by that res_name, and the folds' text showed it,
  so `is_loose` turned it from loose to folded: `facts`, `facts-snapshot` and `name-variants` lost its rows, and
  `verso folds-migrate --check` failed on it. The text a reader asks (`config_text`) now leaves out the ids of persons
  no `geni(…)` call carries, where `person(…)` and `different(…)` say them; a comment still says what it says.
- `verso folds-migrate --check` held a config's `profile_move_list` to the adapter's as written. A config that writes
  it by hand, in part or not at all, failed, though the translator folds alike: it adds every `profile_names` string
  to the list. The check now compares what the translator folds by — the merged list with its spelling aliases and
  its index of stripped names — not the order or the number of entries written.
- `verso folds-migrate` stopped with an `IndexError` on an empty `preference=GeniProfile()`. The translator reads such
  a preference as none, so the codemod now writes no `name=` for it, and `--check` holds the two alike.
- `verso dsllint --fix` joined each `person(…)` of a `persons/*.py` onto one line, as it does a record's. A file of the
  folds (`persons/*.py`, `geni.py`) is now left as written: its one-mention-a-line form, as `verso folds-migrate`
  writes it, is the canonical one, and no fix is about it.
- `verso folds-migrate --check` held a union's empty option (`undocumented_children: []`, `exclude_children: []`,
  `undocumented_partner: ""`) against its absence and failed. The codemod does not write such an option, and the
  translator reads it as none, so the check now holds the two alike, as it does a profile's.
- An export of a village that writes its folds in the new form holds `persons.json` (persons-v1) beside `index.json`,
  and three readers took it for a file of records: `verso export-gedcom --records` refused the export («not a
  records-v1 file»), `verso site` failed on it, and `verso records-schema --validate` reported it invalid. They now
  pass it by. `verso.core.pipeline.records.NOT_RECORDS` names an export's files that hold no records beside its year
  directories, and `record_files` lists the rest; in a year directory a file of either name is a book like any.

## 0.1.70 — 2026-12-09

A village can now say which mentions are one person by the records' own ids, in `persons/*.py`, with what only
Geni needs kept apart in a private `geni.py`. This is person folds, the successor of `generate_config_names.py`.
Nothing moves for a village that keeps its config: the translator, `verso facts` and the consolidation channels read
the same structures either way, and a village with folds gets them rebuilt by an adapter. `verso folds-migrate`
writes a village's config as folds and `--check` holds the result to the old file. A corpus moves a village when
its owner decides to.

### Added

- Person folds: `person(id, *mentions, name=, reject=, known=, fixed=)`, `mention(id, slug)`,
  `implied(record, role, pin)` and `different(…)` in the DSL's new module `verso.ru.dsl.persons`, loaded from
  `<village>/persons/*.py` against the records. Every error names its file and line: an unknown id with the nearest
  ids of its book, a stale slug, a mention in two persons, a fact no target reads ([person folds](docs/persons.md)).
- `<village>/geni.py`, the Geni side of the folds: `geni(…)` with the legacy profile names, `keeper`, `moved`,
  the raw `projects`/`about`, `places=` for an event's place that is no place of the corpus, and
  `geni_union(…)`. An adapter rebuilds today's `profiles_to_consolidate`,
  `unions_to_consolidate` and move lists from the two files.
- `verso folds-check --village V [--translate]`: the folds and the Geni layer, loaded and checked, for a corpus's CI.
- `verso folds-migrate --village V [--check] [--report PATH] [--apart RES_NAME]`: the codemod from
  `generate_config_names.py` to folds. It stops on anything it would have to guess, and `--check` proves the result
  rebuilds the old config.
- `verso folds-repin --village V [--yes]`: lists the slugs a corrected reading made stale, then rewrites exactly those.
- `verso folds-index --village V` and `verso export-records` (into the workspace's `records/`) write a village's index of personas to
  `<workspace>/.verso/ids/`; the editor's rule PRS001 checks `persons/*.py` against it without running the DSL.
- `persons.json` (schema `persons-v1`, `verso persons-schema`): the folds as JSON beside the records JSON.
- `[export] derived_persons` in `village.toml`: the targets that emit the persons no fold joins.
- The plugin API's `FoldRules` (`Plugin.folds`): how a plugin's records give slugs, which personas are persons, and
  what a record implies.

### Changed

- With folds, `verso generate-tf` for a whole village also holds `geni.py` to the translation and stops (exit 2) on a
  legacy name or union name that folds nothing.
- A village with both `generate_config_names.py` and folds is a load error: it must have one form.

## 0.1.69 — 2026-12-08

### Added

- `familio-spravochnik --template` says when the consent cells that Familio's template (ver.2026-10c) locks its record sheets behind (`CONSENT_OK`, `about!B29:B31`) are not ticked, or that it cannot read the formula. The consents are the compiler's own: the library reads them and never writes them.
- `verso.ru.records.defaults_advice.advise_defaults`: the value a page may advise for each of a record set's
  `RecordDefaults` — the one its records write out most where the default would stand — with what making it the
  default «as is» does, counted by the book edit's own rules (values taken off, values written on, values that would
  move). A `Memo` keeps the replayed records between calls, so a second call on a book replays only what changed.

### Changed

- `familio-spravochnik --template`: a field left empty in `about.json` clears the template's sample value in `about` instead of leaving it in. The built workbook is unchanged.

### Fixed

- `familio-spravochnik --template`: the `about` sheet no longer keeps the template author's links. A row the writer fills now links to its own value: the Familio profile URL to itself, the Telegram nickname to its `t.me` page, and any other value to nothing. Before, Familio's template kept its sample author's profile and Telegram behind our values.

## 0.1.68 — 2026-12-07

### Removed

- `verso.ru.domain.civil_date_text.with_fragment`, which nothing called, is gone: a corpus's DEAD001 run over the
  library found it.

## 0.1.67 — 2026-12-07

A civil marriage act can now say the two dates a reading kept in its comments: the earlier wedding a late
registration registers, `marriage(marriage_date=EventDate(...))` (only in a `civil=True` set), and each spouse's
birth the registry's form writes, `groom_birth_date=` / `bride_birth_date=`. Nothing a corpus writes today moves:
output changes only for an act that uses a field. Where one does, the act keeps its own date, book, year and id
(rule `r1` is unchanged), the facts layer dates the marriage by the wedding and asserts each birth, the Geni union is
married on the wedding day, and the CSV comment says the dates in the forms the comments used.
`verso fix-civil-dates FILE… [--check]` lifts those forms out of the comments.

### Added

- ZGS007 (advisory): a civil marriage act's age and birth of one spouse that disagree on the act's day by more than
  a year beyond the age's interval; `age_note=` stands it down.
- ZGS008 (hard): a civil marriage act's dates out of order — the wedding after its registration or more than 75 years
  before it, a spouse born after the wedding or the act.
- ZGS009 (advisory): a civil marriage's comment still says a date in the fixed form `verso fix-civil-dates` moves, its
  field empty; and the older form «поздняя регистрация: рег. …, брак …» of an act dated by its wedding.
- `verso facts --check premarital-birth`: a child born before its parents' wedding — any record's, the earlier one a
  civil act registers included; LOW within a year (a child the marriage legitimated), HIGH further back.
- `verso facts --check birth-days`: two records of one person that date the birth to two days; 12 or 13 days apart —
  the old style and the new, which a civil form of the 1920s may write — is LOW, any other gap HIGH.
- `marriage(marriage_date=)`: the earlier wedding a civil act registers, an `EventDate`; refused outside a
  `civil=True` set and as text. The facts layer's `MarriedOn` is that day, the act's ages stay dated to the act,
  both spouses are `SurvivedUntil` the act's day (derived: they came to register it); `wedding-calendar`,
  `wedding-ages` and `date-order` read the wedding, `reconcile` dates the entry by its own day (`Dated.named`). The Geni union is married on it (no place:
  the act does not say where), the document adds «Дата брака», the CSVs say «поздняя регистрация: брак DD.MM.YYYY»
  in the comment.
- `marriage(groom_birth_date=, bride_birth_date=)`: the births a civil act writes of the spouses, `EventDate`s. The
  facts layer asserts `BornOn` of each (read by `birth-claims`), `wedding-ages` asks the age a birth makes where the
  act states none, the Geni profile is born on it, the document's partner line says «р. D.M.YYYY», the CSVs say
  «жених р. D.MM.YYYY» / «невеста р. D.MM.YYYY» in the record's comment.
- `verso fix-civil-dates FILE… [--check]`: lifts «поздняя регистрация: брак DD.MM.YYYY» (the record's comment), «р.
  D.MM.YYYY» (a spouse's comment) and «жених/невеста р. D.MM.YYYY» (the record's) into the fields, guarded by the
  Records JSON as `fix-parent-ages` is; «поздняя регистрация: рег. …, брак …» — an act dated by its wedding — is
  counted and left, since lifting it moves the act to its registration's year.

### Changed

- `wedding-ages` measures an age dated to another day than the wedding back to the wedding before asking the
  minimum, as charitably as the two dates allow: the ages of a late registration, said with their day
  (`wedding_ages.under_age_groom_registered`, `…_bride_registered`). Every age a marriage record stated before was dated to its wedding,
  so no finding moves.

### Notes

- `premarital-birth` and `birth-days` are not in the findings snapshot (`facts_findings.tsv`) yet: adding a row moves
  every corpus's snapshot, which waits for the counts measured on a corpus.

## 0.1.66 — 2026-12-07

The review batches have a command of their own, `verso build-batches`, and pyright's Optional-access and
argument-type rules are errors. No byte a corpus generates moves. A corpus whose pyright config keeps its
switches equal to the library's takes the two rules as errors with this pin, and its own code and tests must have
none of them left.

### Added

- `verso build-batches` (`verso.ru.consolidation.batches.build`): the village's review batches rebuilt from its
  saved plan, run from the village as `python -m verso.ru.consolidation.batches.build` was (which still works), or
  given `--village DIR`. Its arguments are now read: `--help` prints the usage and an unknown argument exits 2,
  where before either rewrote `batches/`. No byte of its output moves.

### Notes

- The library's code has no `reportOptionalMemberAccess` or `reportArgumentType` warning of pyright left: asserts
  where a `raise` or a `continue` above already rules out `None`, annotations as wide as what a function handles
  (`gender_from_relationship`, `fact_date`, `GeniProfile.about`), conditions pyright can narrow. No output moves.
- The tests have no `reportOptionalMemberAccess` or `reportArgumentType` warning of pyright left: a value that
  may be None is asserted, or read through `present()` (`tests/present.py`); a month is the DSL's `Month`; their
  helpers are annotated as wide as what they are called with, the linters' issue dicts are read as
  `dict[str, Any]`, a gender is `Gender.MALE` rather than its string. `assertions_of` takes any record-id callable
  (`RecordId`, as its extractors do), and `generate_res_name_2`'s `record_number` says the str or int its callers
  pass. No output moves.
- pyright's `reportOptionalMemberAccess` and `reportArgumentType` are errors in `pyrightconfig.json`, no longer
  warnings: the library's code and its tests have none left, and `make lint` (CI's) now fails on a new one. A
  corpus whose own pyright config keeps its switches equal to the library's moves the two rules with it. No output
  moves.

## 0.1.65 — 2026-12-03

Importing any module of the library does nothing: the review batches' builder waits for its `main()`. No byte a
corpus generates moves — the batches it writes are the same files, byte for byte.

### Fixed

- `verso.ru.consolidation.batches.build` read the village's `_plan.json` and rewrote its `batches/` at import; its
  work is now `main()`, run as before by `python -m verso.ru.consolidation.batches.build` from the village. A tool
  that imports every module (an image's check, a corpus's guard) no longer has to leave it out.
- `verso verify-batch` (`verso.ru.consolidation.batches.verify`) reads the working directory when it runs, not at
  import.
- `divorce(record_num=)` and `Divorce` are typed `int | None`, as `death()` is: an act with no number was already
  written, read back and exported (an empty cell in the CSV, «none» in the facts).

## 0.1.64 — 2026-12-03

The review page can offer «так в подлиннике» on a name in two orthographies. A corpus's CSVs, Terraform, records
JSON, facts and advisory baseline do not move.

### Added

- NOR001's row in `hosted.toml` names its answer: `stand_down = "orthography_note"`, a field of the person the finding
  is about, not of the record. A page that marks the finding can offer «так в подлиннике» without knowing the code.

## 0.1.63 — 2026-12-03

NOR001 is known by the person, not by the name's text, and a person can say its name is written so in the book. A
corpus's advisory baseline moves: every NOR001 row changes its key, so the pin that takes this version runs
`verso dsllint --baseline dsllint_baseline.tsv --update-baseline --villages` once (the same findings, new keys; no
other code's row moves). `dsllint --json` prints an `identity` beside NOR001's `params`. No generated byte moves:
`orthography_note=` is read by the linters alone.

### Added

- `person(orthography_note=…)`: a name of a book before the reform written in two orthographies by the scribe —
  «так в подлиннике» — stands NOR001 down on the person, in `dsllint` and on records JSON. The records JSON's persona
  and the review page's schema (`ui-v1.json`, with `checks = true`) have the field.
- A finding may carry an `identity` — what it is known by where its linter names it otherwise than by its params:
  `dsllint --json` prints it, `findings.new_findings` (an edit's new findings) and the advisory baseline's key read it
  in place of the params, the JSON walk's `Finding` carries it.

### Changed

- NOR001's `identity` is the person: `{record, role}` — the record as its call cites it (function, written number,
  sex) and the parameter the person stands in; on records JSON, `{persona}`, the persona's id. A name half fixed, or a
  letter of it corrected, is the same finding, so an edit that leaves the name in two orthographies is no longer a new
  advisory finding (which a save through Verso refused); another person's name in two orthographies still is.
  A record renumbered, or its sex corrected, is cited anew: its persons' findings are new ones.

### Fixed

- `verso.ru.gedcom` no longer imports the DSL's loader (`verso.core.pipeline.load`): the book order it sorts records
  JSON by is `verso.core.records.order.book_order` (still importable from `verso.core.pipeline.load`). A reader of
  records JSON that may not load DSL files — the App's records adapter — can project GEDCOM through it.

## 0.1.62 — 2026-12-03

A village's records can be exported as GEDCOM, in standard 5.5.1 or 7, from the records JSON alone: a new command, `verso export-gedcom`, and a guide to what becomes what and to what the common genealogy programs are expected to do with it. A corpus's CSVs, Terraform, records JSON and facts do not move.

`verso dsllint` and the checks of a record on records JSON gain an advisory rule, `NOR001`: a name of a book before the reform written in two orthographies is a warning, so a corpus that gates advisory findings on a baseline records the new ones. A corpus's CSVs, Terraform, records JSON and facts do not move.

### Added

- verso-ru: **`verso export-gedcom`** writes a village's records as a GEDCOM file, in standard 5.5.1 or 7 (`--standard`, required): `--village V` from the workspace's records export (a stale one is refused) or `--records DIR` from any folder of records JSON, with or without an `index.json`. Options: `--drafts` (the unreviewed records too, each marked), `--names modern|written`, `--patronymic both|givn|tag`, `--allow-skipped` (write the file although the export skipped DSL files that did not import; without it such an export is refused). The file is checked before it is written (exit 1 and nothing written if the check refuses it; exit 2 for an input it cannot take, such as records of another village or a file that does not decode); the check's warnings are printed one line a kind, with their count, and the command prints its counts. The projection is `verso.ru.gedcom` (`project`, `write`, `GedcomOptions`); the writers and the checker are `verso.core.targets.gedcom`. Guide: [GEDCOM export](docs/gedcom.md).
- verso-core: `verso.core.pipeline.records.read_files` returns a village's export as file nodes after the staleness check, without executing a DSL file.
- The site's footer (`verso site`) draws GitHub's mark — Octicons `mark-github`, MIT, its licence shipped in
  `assets/LICENSE.octicons.txt` — before the link to the repository where `--repo-url` leads to github.com. A
  corpus's output does not move: only a built site's pages change.
- The site's page of years (`verso site`, `years/`) counts each year's records by kind — births, marriages and
  deaths each in a column, every other kind (divorces, households, those in lists) in one, «other» — and the total
  they sum to, and, where a dated book holds a record not yet proofread, how many of each year's are not. A corpus's
  output does not move: the site is built from the records JSON and writes nothing a corpus compares.
- verso-ru: **a name in two orthographies is flagged, as a warning.** `NOR001` (`name_orthography`): in a book before
  the reform (a record set whose year is before 1918, not `civil=True`), a person whose name has a word in the old
  orthography (a final ъ, ѣ, і, ѳ, ѵ) beside a word on a consonant without its ъ — «Иванъ Петров» — or both in one word, «Ѳедор». The message gives
  the old form («Иванъ Петровъ») and asks to check ѣ, і, ѳ, ѵ against the scan, which it does not guess; a name all in
  the new orthography, a part with a doubt («?»), a surname the book does not write and a civil book (ZGS005's) are quiet.
  On records JSON (`linters.hosted`) too. `verso dsllint --fix --hard-signs` writes the hard sign; a bare `--fix` does
  not, since a scribe may have written both forms.

### Fixed

- `verify-plan` refuses a plan that replaces a `geni_profile` (`profile_replace`): the provider deletes the profile on Geni and creates a new one, so the live id is lost as with a delete. `drift` no longer calls a replace non-destructive.

## 0.1.61 — 2026-12-02

dsllint's Russian texts are Russian throughout: a role, a slot of a record, a book, a month and the list of a source's
hosts were printed as the English ids the code holds («статус son», «для father», «погребение 8 MAY», «'a' or 'b'»).
Their params do not move — `dsllint --json` and a dsllint baseline's keys stay as they were, the id in its place — only
the text, in Russian and in English: a month reads «8 May», «in August», a numbered slot «surety 3», a census role
«daughter-in-law», a member with no role «household member», three hosts «'a', 'b' or 'c'». A corpus's CSVs,
Terraform, records JSON and facts do not move.

### Added

- DWM001 (advisory): a record that writes a day and no month — in no month section and with no `b_month=`, `k_month=`, `d_month=` or `w_month=` of its own; typically a new `page()` opened without its month section. A section of `None` (`marriage_month(None, …)`) declares that the book wrote no month and is quiet. On records JSON it is the source's alone: a section of `None` leaves no trace in the export.
- A place of `places.toml` takes its coordinates, `lat` and `lon`: both or neither, numbers of degrees within
  their bounds (latitude −90 to 90, longitude −180 to 180), refused otherwise with the file and the place named.
  `verso.core.places` holds them beside the place's body as `Places.coordinates` (a canonical key →
  `Coordinates`), and `Places.coordinates_of` answers for a spelling too; all three are public (`docs/compatibility.md`). No location block carries them: a
  corpus's Terraform, CSVs and records move no byte when it writes them. A library older than this
  one refuses a `places.toml` that writes them: move the pin before the data.

### Changed

- verso-ru, dsllint: a param that names a role, a slot, a book or a month is said in the language's words, its id
  kept as the param (`verso.ru.linters.words.Said`): ESC001's hosts join with «или» in Russian; CPL011's role, CSR001's
  and the CRD's member role («сын», «член двора» where it said `member`), BRD003–BRD006's and GND001's role («для
  отца», «для родственницы»), VSR001's slot and book («статус поручителя 3 совпадает с умолчанием книги
  бракосочетавшихся»), DBD001's and DBD002's months («погребение 8 мая раньше смерти 9 мая», «в феврале 1801 нет дня
  29») are words of the catalog (`forms.role.*`, `forms.book.*`, `forms.month.*`, `ui.enum.census_role.*`). In
  English VSR001 names a numbered slot by its role and number («surety 3», «godmother 2»), GND001 a dead person «the
  deceased», CSR001 a member with no role «household member», a census role is spelled as words («daughter-in-law»),
  a month as a word («8 May», «burial in August»), and three hosts read «'a', 'b' or 'c'».
- verso-ru, dsllint: WSD003's `record_comment` asks for `side=` on each surety the comment names (it said «witness»
  in the Russian text).

### Fixed

- `verso merge-plan --run-after` detaches a profile that stands in several unions by the web id of the union
  to leave, where it handed `geni profile detach-union` the short `union-…` id: go-geni matches a short id by
  the children and one shared partner, so a one-parent union the plan forgets and the couple's union it keeps
  both matched, and the detach failed as ambiguous. The web id is the one of the unions `geni profile unions`
  lists whose partners and children are exactly the plan's union's, read on Geni; nothing looser is tried. A
  profile in one union keeps the short id. Where none or several match, or the tree view lists fewer unions
  than the API, the detach fails and names the unions and the command to run by hand.
- verso-ru, the site (`verso site`): the front page's summary taken from `history.md` joins a paragraph written
  on several lines with a space where it glued the lines together (`site.prose.first_paragraph`) — a line
  break, soft or hard, is one space. A village whose first paragraph is one line builds the same bytes. Only
  the site moves.

## 0.1.60 — 2026-11-30

dsllint's age findings say how an age with a fraction is written — one sign, ½, ¼, ¾, ⅓ or ⅔, with no space after its
number («20¾», «5½ мес», a half alone «½») — and where only its fractions keep an age from being read («20 ¾», «20 1/2»,
«1/2») the new variant `AGE002.fraction` names the age to write, the editors offer it as a quick fix and `dsllint --fix`
writes it; AGE001 no longer says that a whole-year string doubles its unit in the death document, which it has not done
since the document's age went through `format_age`. verso.ru's Russian catalog has no English left: the other 153
messages it printed in English — the DSL linters, the scan tools, the census and birth parts the linters' texts are made
of — have a Russian text. `verso document-sync` keeps the diff of a document whose text did not reach Geni and exits 1
(2 when only the state patch failed), where it exited 0 always — 1 also when `--ids` names a document the plan does not
change — and `verso apply-converge` stops with that code where it synced the same documents round after round;
`verso stale` says why a check cannot run and exits 1, where it stopped with a traceback; `verso echz get` exits 1 when
a page did not download; `verso fetch-record` finds a marriage of a familio-extended sheet by its year; `verso echz`
reads a дело that names its scans by лист alone. New guides cover the way from the DSL to Geni, consolidating, Familio,
the святцы and the archives' tools, and the command reference has a Russian translation; `verso names-csv` and
`verso remove-duplicates` are deprecated: they warn and go in 0.2 with `names.csv`. A corpus's CSVs, Terraform, records
JSON and facts do not move, until `dsllint --fix` writes such an age. dsllint findings keep their codes and params, but
their text changes: AGE001 and AGE002 in either language, and in a Russian workspace every finding that printed in
English, where two findings of one line may also change places; `verso scans` prints its notes and help in Russian there
too. An age that only its fractions keep from being read is now `AGE002.fraction`, with a parameter `fixed`, so a
dsllint baseline's row for it no longer matches.

### Added

- verso-ru, dsllint, `AGE002.fraction`: an age that only its fractions keep from being read — a sign apart from its
  number («20 ¾») or a slash («20 1/2», «1/2») — names the age to write: `groom_age='20 ¾'` → «write
  `groom_age='20¾'`» (params `kwarg`, `literal`, `fixed`), with a `replace_kwarg` quick fix where the literal is the
  plain quoted value. `verso.ru.linters.checks.ages.joined_fractions` gives the age, `fractions_of` the fixes of a
  source.
- verso-ru, `dsllint --fix` (`verso.ru.linters.fixes.fix_fractions`): writes each such age as it is read; the file is
  rewritten only when it parses to the same tree but for those ages. `FixResult.fractions` counts them.
- Docs: [archives and sources](docs/archives.md) — `verso echz` (a case's scans from a КАИСА reading room),
  `verso show-record` and `verso fetch-record`.
- Docs: [consolidating](docs/consolidating.md) — the config (`profiles_to_consolidate`, its keys, `preference`
  against `override`, `additional_info` and `ignore`, state continuity), `verso lint-config` and its codes,
  `verso stale-stubs`, `verso strip-dead-overrides`; the channels that find people to join and folds gone too
  far; `verso detector`, `verso triage-unions`, `verso audit-unions`, `verso audit-matches`; `verso merge-plan`
  and `verso conflict-capture`. [The workspace](docs/workspace.md#from-the-old-table-to-a-layer) names
  `verso names-csv` and `verso remove-duplicates`, the old table's commands.
- Docs: [from the DSL to Geni](docs/geni.md) — `verso generate-tf`, the plan the tools read, the gate
  `verso verify-plan` and each kind it refuses, `verso document-sync`, `verso moved-blocks`, `verso stale-moved`,
  `verso apply-converge`, `verso drift` beside `verso stale`, and `verso tree-conflicts`. In the
  [reference](docs/reference/commands.md) a command with a guide links to it.
- Docs: [Familio](docs/familio.md) — a справочник with `verso familio-spravochnik` (its years, records, cases, the two
  numbers, `location` and `about`), and a family tree with `familio_kin.py` and `verso generate-familio-tf`.
- Docs: the [reference](docs/reference/commands.md) in Russian beside the English, written from the code by the
  same generator (`docs/reference/*.ru.md`); the Russian of a sentence the code says in English is in
  `tools/reference_ru.toml`, and `make reference check=1` names a translation missing or stale. The test of the
  translations covers the whole reference, and a Russian text links the Russian pages.
- Docs: [the святцы](docs/svyatcy.md) — `verso svyatcy near`, `dates` and `coverage` while reading a scan, and how
  `verso svyatcy import` rebuilds the 1906 table.

### Changed

- verso-ru, dsllint, `AGE002.unrecognized`: the text says how an age is written — whole years as a number, else
  numbers with units or an idiom — and names the fraction signs and how they are written. `AGE002.*` and `AGE001.*`
  have a Russian text; they spoke English in Russian before.
- verso-ru, dsllint, `AGE001.unit_death`: no longer says that the death document renders «… 1 год лет»; its text is
  `AGE001.unit`'s.
- verso-ru, `verso echz --help`: its two examples name invented cases.
- Docs: [from the DSL to Geni](docs/geni.md) and [archives and sources](docs/archives.md) say what
  `verso document-sync`, `verso apply-converge`, `verso stale` and `verso echz` do since their fixes: a document Geni
  did not get keeps its diff and the command exits 1, a check `verso stale` cannot run says why, and `echz` keeps its
  archive and notes to their case.
- verso-ru, the Russian catalog: every key has its Russian text. A test refuses a key left untranslated without a
  reason and a translation that loses or adds a placeholder.
- verso-ru, dsllint: a check that lists the findings of one line in the order of their text (status, census and birth
  redundancy, relatives, witnesses' sides, retractions, `reviewed=`, the civil registry) orders them by the text in
  English (`verso.ru.linters.issue.in_order`), so a finding's place is the same in every language: the one it had in
  English. In a Russian workspace two findings of one line may change places.

### Deprecated

- verso-ru: `verso names-csv`, the check of the old names table, and `verso remove-duplicates`, its
  deduplication, warn (`DeprecationWarning`) and go in 0.2 with `names.csv`
  ([compatibility](docs/compatibility.md#the-workspaces-schema)); a workspace of schema 6 checks its layers
  with `verso names check`. What they do has not changed.

### Fixed

- verso-ru, `verso document-sync`: a document whose text did not reach Geni — `geni` answered an error, timed out,
  or is not there — keeps its diff: its state is not patched, so the next plan still shows it instead of «no
  changes» over a text Geni holds the old way. One such document makes the command exit 1, naming them, and so
  does an id `--ids` names that the plan does not change; a state patch that fails after the texts reached Geni
  exits 2. It exited 0 always. `verso apply-converge` stops on a failed sync with the reason, where it synced the
  same documents again round after round, exiting with its code.
- verso-ru, `verso stale`: a check that cannot run says why and the command exits 1, where it stopped with a
  traceback — a generator that fails (a DSL file that does not import, a fold conflict left unattached: its exit
  code and the last lines it printed on either stream), no terraform to format the fresh tree with, the DSL files
  that do not export their CSVs (each one's path, the error and the line it was raised at). The other checks still
  run and report what is stale. Its hint for the CSVs names `verso export-csv`, where it named a Makefile target the
  library has not. `verso.ru.cli.export_csv` gains `village_files`, the village's files that write CSVs.
- verso-ru, `verso fetch-record`: a marriage is looked for by its year in column 13 of a familio-extended sheet, as
  `verso validate-import` reads it, where it read column 14 — the groom's residence — and found none. The year
  columns are the site's `year_col_map` over the defaults (`verso.ru.importers.validation.YEAR_COLS`), so a village
  that overrides one tab's keeps the others'.
- verso-ru, `verso echz get` with a complete notes.json: a дело that names its scans by лист alone (`001.jpg` beside
  `002об-003.jpg`) is read as the binary search reads it — a bare `001.jpg` is лист 1 — where the листы such names
  hold were lost (`pages_for('1-4', …)` gave two pages of four). `verso.ru.archives.kaisa` gains `bare_folios` and
  `BARE_SHARE`, and `pages_for` and `folio_index` take `bare_is_folio`, read off the notes when it is not given: a
  quarter of the names without a page prefix must be a лист's own, so one odd spread among scan numbers reads none
  of them as a лист. The folio report of `echz notes` reads them the same way.
- verso-ru, `verso echz`: `meta` removes a notes.json of another дело (the same дело keeps its harvest); the archive
  is saved in echz_meta.json, and `notes` and `get` use it — an `--archive` naming another is refused; `get` exits 1
  when a page did not download; a missing echz_token.txt is a line, not a traceback.

## 0.1.59 — 2026-11-30

A record that names no father gives the child the mother's surname: a newborn son, and a deceased with no father and no
husband among the relatives, take it in its masculine form, a deceased woman as her maiden name (a newborn daughter took
her mother's already). A surname written for the child, in any form, still wins; a father named without a surname still
gives a son none, and a deceased with a stepfather, a foster father or a relative of no stated relationship takes no
surname from the mother. A corpus's output moves: the child's surname enters its Terraform profile and its `res_name`,
so such a profile, and a deceased man's death document, change address — the document's title and text name him with the
surname (a `geni_document` force-replace on an applied corpus unless its text is synced first). On an applied corpus
those profiles are deleted and created anew in the plan, which the data's apply gate refuses, until each is given a
`moved` block. A consolidation entry naming the old `res_name` matches no record (CST001/CST002) until re-pointed. The
records JSON gains the surname on those personas, and with it the facts, the site (a newborn son with no father is
listed under the mother's surname, not his patronymic), `village.db` and the candidates of consolidation; a timeline's
family label may change. A deceased man's death CSV row gains it in «Фамилия», and the Familio справочник's deaths with
it; birth CSVs carry no child's surname and do not move. A DSL that writes such a child's surname beside
`last_name_in_book=False` gets a BRD finding. Measured on a corpus of six villages: 46 newborn sons and 51 deceased gain
a surname; 19 rows of 16 death CSVs move; of the published records, 11 profiles and 4 death documents change address and
3 deceased women gain a maiden name; no dsllint finding moves. The facts snapshot, the consolidation reports and the
timeline were not measured. The plugin `verso-reading`'s skills `metric-books` and `census` keep a compact core with the
rare cases and the evidence in files beside it, and its agent `dsl-writer` is shortened (measured A/B against the long
text); `village.db`, the search index of `verso all-persons`, has a reference page in English and Russian.

### Added

- verso-ru, `verso.ru.naming.masculinize_surname`: a woman's surname in its masculine form (-ова/-ева/-ёва →
  -ов/-ев/-ёв, -ина/-ына → -ин/-ын, -ская/-цкая → -ский/-цкий); any other surname is returned unchanged (masculine
  already, or the same for both sexes), an adjectival -ая/-яя gives `None` (Белая may be Белый or Белой). A surname
  the same for both sexes that ends in one of those endings (Щербина) is changed too.
- `docs/reference/village-db.md` and its Russian translation `village-db.ru.md`: `village.db`, the search index `verso
  all-persons` writes and `verso find-person` reads — how it is built and when it is stale, its six tables and every
  column, the trigram full-text index and what happens without FTS5, and queries to ask it directly.
  `tests/test_village_db_page.py` holds the tables of both to the schema, and the translations' tests hold the Russian
  to the English. The rows of `all-persons` and `find-person` in `docs/reference/commands.md` link it
  (`tools/reference.py`, `GUIDES`); `verso all-persons --help` lists the tables and their columns, read off the
  schema, and points at the page — the `census` skill and the `dsl-writer` agent of `verso-reading` send there. The
  docstring of `verso.ru.cli.all_persons` counts the tables right (six, divorces among them) and names the command.

### Changed

- verso-reading (the plugin): the skills `metric-books` and `census` keep a compact core (the order of work and the hard
  rules); the rare cases (frames, windows, registers, confession lists, screen photos, ЗАГС books, delegating, the
  release) are files beside each skill, read when the core says so, and the measurements behind the rules an
  `EVIDENCE.md` beside each. The agent `dsl-writer` is shortened in place, and it, the `scan-reader` agent and the
  `transcription` skill keep their rules without the benchmark's figures. Measured A/B against the long text (silent
  errors per 100 name fields 6.05 → 5.46, within the non-inferiority margin; `claude plugin eval` passes every item); a
  review afterwards put back into the cores the checks after a year, cutting census windows and never back-computing an
  age. A test holds a skill's pointers to its own directory.
- verso-ru, `birth()`: a birth with no father gives a son his mother's surname in its masculine form, as
  `last_name_modern`; `last_name` stays empty (the book wrote none).
- verso-ru, `death()`: a deceased with no FATHER, HUSBAND, STEP_FATHER or FOSTER_FATHER relative and none of no stated
  relationship takes the surname of a MOTHER relative of their own (one without `relationship_ref`): a man's in its
  masculine form, a woman's as `birth_last_name_modern`.
- verso-ru, dsllint and its records-JSON mirror, BRD003/BRD005/BRD006: on a birth with no father, a child's surname
  written beside `last_name_in_book=False` equal to the one the mother gives is redundant. The DSL check reads a
  father given by position, or a call with `*`/`**`, as one it cannot see and says nothing there.

## 0.1.58 — 2026-11-30

A leaf of a revision or confession list can be marked by household (`book="roll"`), with a prompt and schema of its own;
a metric book's marking prompt and schema have not changed by a byte. Two facts checks read an age written with a
fraction as exact: `wedding-ages` no longer finds «17½» under age (as before 0.1.55; «17¼» is still a finding), and
`household-ages` lets an exact father's age reach the gap's upper end, which moves no finding on a corpus of six
villages. `statuses.catalog()` no longer fails now and then on Python 3.14. The `heic` extra takes pillow-heif 1.9.0. A
corpus's CSVs, Terraform, records JSON and dsllint findings do not move. Of the facts, only `wedding-ages` can, where a
groom's or bride's age is written exactly half a year short of the minimum («17½», «15½»): its report and its row in
`facts_findings.tsv` lose that finding.

### Added

- verso-ru, `verso.ru.reading.marking`: a leaf of a revision or confession list can be marked by household.
  `system_prompt(book="roll")` and `output_schema(book="roll")` give its prompt (`prompts/marking_census.md`) and
  schema: a household runs from its number in the left column to the next one, a revision list's spread is one box
  across both pages, the «Число людей» column is not a household number, and `continues`/`continued` work as for a
  metric book. A confession list is written on one page, so on a spread its two pages are different households and
  no box crosses the fold. Its boxes carry the kind `household` and no `gender`. The calls without `book` mark a
  metric book as before, and its prompt and schema have not changed by a byte.

### Changed

- verso-ru, `verso.ru.reading.marking`: `KINDS` now holds every kind a marked box may carry, `household` included;
  `METRIC_KINDS` is the metric schema's `kind` enum, and `ROLL_KINDS` the roll's. `BOOKS` names the books a leaf is
  marked for (`metric`, `roll`); any other `book` raises `ValueError`.

### Fixed

- verso-ru, `verso facts --check household-ages`: where the father's age is exact (a fraction, «30½»), the gap's
  upper end is reached, so a father exactly 15 years older than his child («30½» and «15½») is of age and no
  finding; a whole age («30»: [30, 31)) is read as before. Measured on a corpus of six villages, with its fractions
  and without: no finding moves.
- verso-ru, `verso.ru.domain.statuses.catalog()`: the module's names are copied before they are read, so a name
  added to the module meanwhile — on 3.14 the interpreter adds `__annotations__` on its first access (PEP 649) —
  no longer stops it with «dictionary changed size during iteration» (a flaky CI run on 3.14).
- verso-ru, `verso facts --check wedding-ages`: an age written with a fraction is exact (0.1.55), so «17½» stands
  on the half-year short of 18 the books allowed, and is no finding; it was one, read as an interval ending there.
  «17¼» is still one, and a whole age («17», [17, 18)) is read as before. On a corpus whose books write such ages
  the under-age finding on an age half a year short of the limit is gone again, as before fractions were read.

## 0.1.57 — 2026-11-28

A household member's role may be left out in the DSL's `member(...)`. It builds the same member as `None`; its records
JSON leaves the field out where `None` writes `"role": null`, and both replay. CPL007 reads a left-out role as `None`. A
call that passes `None` explicitly builds the same object as before. `verso dsl-surface` accepts a parameter that gains
a default and names a default taken away «no default»; DSL v1 stays. A corpus whose DSL writes every member's role,
`None` included, does not move: its CSVs, Terraform, records JSON, facts and dsllint findings are as before.

## 0.1.56 — 2026-11-28

A corpus moves in these places. Its records JSON gains every newborn's patronymic derived from the father, under the
child's `derived` (14 734 newborns on a corpus of six villages), and its facts the same as a Derived claim; the site
lists a newborn with no surname under that patronymic. Its deaths' CSVs, the Familio справочник's deaths too, carry the
comments of the record and of its people where one has any. A name read in doubt that ends in «ъ?» loses the ъ in its
modern forms (10 readings on six villages) — in the records JSON, the site, the CSVs, the Geni profile's name and the
document text that quotes it, so such a `geni_document` is force-replaced (the data's apply gate refuses it until the
documents are synced), and in one village `tf-generate` warns RPF001 on a preference that became redundant. The
reading task's census schema reads a household member's `of` (whose member) and a «убыл» (`departure_year`,
`departure_reason`) and requires them: a client that validates an answer against the 0.1.55 census schema refuses the
new one, and an App that does not know the fields drops them without a word, so an App moves onto this release only
with its own release that reads them (verso-app's copy of `tests/golden/ui/value-at.json` moves with it). `verso drift`
(`make tf-drift`) counts real changes only and lists planned creates and deletes apart. The DSL's source can unreview a
record (`unreview=True`). The metric groups' prompts and schemas do not move, nor do a corpus's Terraform (but for the
«ъ?» names), its births' and marriages' CSVs, the facts snapshot and the reports of `father-claims`, `name-variants`,
`sibling-spacing`, `stale-claims` and `candidates`.

### Added

- verso-ru, the DSL's source (`verso.ru.dsl.source.apply`): `unreview=True` marks a proofread record unreviewed again
  — its own call writes `reviewed=False`, with or without an edit in the same call; a record unreviewed already is
  left as it is, the other records of its leaf or file keep their flags, and no ratchet line is written or struck (the
  caller decides where an unreviewed record may stand). With `mark_reviewed=True` at once it is refused
  (`source.review_and_unreview`). For a sync that carries someone else's edit back into the DSL for the owner to read
  again.
- verso-ru, the reading task (`verso.ru.reading.task`): a census household member is read with `of` — whose member they
  are, by the number of the person they belong to, or by the member's place where the list writes no numbers — and with
  `departure_year` and `departure_reason`, the year and the reason of a «убыл». `task.CARD_KINDS` names the two card
  kinds, «ревизская сказка» and «исповедная роспись». `of`, `departure_year` and `departure_reason` are required in the
  census person: a client that validates an answer against the schema rejects one written to the 0.1.55 census schema.
  `task.of_targets(persons)` resolves each member's `of` to the index of the member it names, one rule for every client:
  by the 1-based place in `persons` when no member has a written `number`, else by `number`; an `of` naming the head,
  oneself or no member (also in a household numbered in part) is no link, never a guess, and `OfTarget.under_head` tells
  the head from oneself and nobody; an `of` written «2?» resolves as «2» and is reported `doubtful`. The census prompt
  and schema changed (the test's `PROMPT_HASH` moves); the metric groups' prompts and schemas did not. The census prompt
  equals the one measured on the reading benchmark apart from the shared «?»/`alternatives` lines main added in 0.1.55.

### Changed

- verso-ru, `Birth.__init__`: a newborn whose record writes no patronymic takes the father's name as one, both forms
  (`patr_old`, `patr_modern`), as `Death.__init__` gives a deceased child; `Birth.child_patronymic_derived()` says
  so (by what the `person()` call wrote), `Birth.written_child()` gives the child without it. Every output that
  already derived it (`derive_child_patronymic`: the Geni translator, the CSVs) is unchanged — «Имена в МК» keeps the
  book's word (`_shallow_person_without_patr`, as for a deceased child). The records JSON gains it under the child's
  `derived`; measured on a corpus of six villages, 14 734 newborns, and nothing else moves there; its Terraform, CSVs,
  familio and timeline do not move.
- verso-ru, the facts layer: the newborn's Stated name claim carries no patronymic, as before; the derived one is
  restated `Derived(PATRONYMIC_FROM_FATHER)` (new in `verso.ru.facts.model`), and neither `father-claims` nor
  `reconcile` counts it — it restates the record's own father. `father-claims` drops the deceased child's Derived
  twin too (its Stated claim says the same). The facts snapshot does not move.
- verso-ru, the consolidation channels (`candidates`, `sibling-spacing`/`death-age`, `stale-claims`), the people's
  lives (`verso.ru.persons.lives`) and a record's label read the newborn as written (`written_child`): a patronymic
  made of the father is no key, and two spellings of his name («Иванъ», «Іоаннъ») would part a child from his own
  burial. Their reports do not move.
- verso-ru, the site: a newborn with no surname is listed under the derived patronymic in the index of patronymics,
  as a deceased child already is, where it was on the page of those written by a name alone; `infant_patronymic`,
  for an export made before this release, derives both forms too.
- Tests: the golden files `tests/golden/records/fixture.json` and `tests/golden/ui/value-at.json` gain the
  newborns' derived patronymic (verso-app keeps a copy of the second).
- Tests: the census-redundancy fixture (`tests/test_check_census_redundancy.py`) names its daughter's maiden surname
  with an invented word; the one it had became a surname of a corpus.

### Fixed

- verso-ru, `verso drift` (`verso.ru.consolidation.drift`, the data's `make tf-drift`): a plan with no drift block is
  read through its `resource_changes`, and every no-op there counted as DERIVED-NAME — thousands of resources where
  nothing changed. No-ops are skipped, and so is a value the plan leaves to be computed (`after_unknown`, a list's
  element too), and an empty the provider writes either way (null, "", [], {}); the header says it lists planned changes
  then, and a planned create or delete is listed apart (PLANNED-CREATE, PLANNED-DELETE), not as MERGE. CONTENT is any
  real difference — every name field (a maiden name, nicknames), an event's date or place, the unions, the rest — where
  it was the surname and the event dates alone; DERIVED-NAME is a difference in an event's name alone.
- verso-ru, the deaths' Familio CSV (`DeathRecordsCsvFamilioExporter`, and so the Familio справочник's deaths):
  `пометки` carries the record's `comment=` and each person's — the deceased, every relative, the witnesses, the
  clergy — before the witnesses' names, as the births' and the marriages' CSVs carry theirs; neither was exported. A
  status kept as a catalog constant leaves the scribe's words in the person's `comment=`, and no CSV had them. The
  plain deaths CSV (`DeathRecordsCsvExporter`) adds the comments of the people its row shows (the deceased, the first
  relative, the witnesses) to `Комментарий`. A corpus's deaths
  CSVs move where a death or one of its people carries a comment; nothing else moves.
- verso-ru, `modernize_orthography`: a word's final ъ is dropped before the «?» of a doubtful reading too
  («Свиристеловъ?» → «Свиристелов?»), as before a space or a stop; the modern fields of such a name kept the ъ. A
  corpus moves where a name ends in «ъ?»: its modern forms in the records JSON and the CSVs, its Geni profile's
  name and the document text that quotes it (a `geni_document` force-replace).

## 0.1.55 — 2026-11-27

The reading task's prompt and schema gain `alternatives`, the other readings of a doubtful name, for the review page's
hint under it (its test's `PROMPT_HASH` moves, with no re-measure of the reading benchmark); the schema requires the
key, so a client that checks an answer against it refuses one written without it — the App does not. The plugin
`verso-reading` writes a fraction into the DSL as the book writes it. An age written with a fraction, as a clerk wrote
it («2½», «17½», «5½ мес»), is read as the number it is. A corpus whose ages write one gains a birth date for such an
age (a census member's, the deceased's, a groom's or bride's, a card's; none was resolved), its intervals in the
checks, no AGE002 on it and CAI002 comparing it; its Familio CSV puts a fraction of a unit in that unit's column («5½
мес»: Месяцев «5½», where Лет held the whole string); the prose of its documents does not move. A corpus whose ages
write no fraction does not move: its CSVs, Terraform, records JSON, facts and dsllint findings are as before.

### Added

- verso-ru, the reading task (`verso.ru.reading.task`): an answer's `alternatives` — for a given name, patronymic
  or surname read two or three ways, the likelier in its field with «?» and listed in `doubtful`, the others
  (at most three) as `{"path": "persons[2].name", "readings": [...]}` by the field's path. The schema requires the
  key (an empty array where nothing is in two minds); `common.md` asks for it. For the review page's hint under a
  doubtful name (verso-app, П15). `PROMPT_HASH` is updated without a re-measure of the reading benchmark, by the
  owner's decision (27.11.2026): the field is new and optional to fill.

### Changed

- verso-ru, `verso.ru.ages`: an age's number may carry ½ ¼ ¾ ⅓ ⅔, bare («2½», «½») or before a unit («5½ мес»,
  «1 г 2½ мес»). `split_age` puts it in its slot (`"5½ мес"` → months `"5½"`; a bare one stays in Лет as before); the
  new `age_number` reads a slot («2½» → 2.5, «2,5» → 2.5); `age_bounds` reads a fraction as exact; `format_age`
  gives an age with a fraction back as written. The birth date from an age (the census resolvers, which also date
  deaths, marriages and cards) carries a fraction down into whole units («20½» → 20 years 6 months, «4½ мес» → 4
  months 15 days); AGE002 (`is_valid_age_string`), the census-age linter and the consolidation finder's ages read it
  too. New public names `FRACTIONS`, `AGE_NUMBER`, `age_number`, `has_fraction`; an age with no fraction sign is read
  exactly as before.
- The plugin `verso-reading` (`dsl-writer`, `metric-books`, `census`): a fraction the book writes goes into the DSL
  as written, `age="2½"`, never rounded, a decimal or a comment alone.

## 0.1.54 — 2026-11-27

Revision and confession lists can be started blank (`BookSpec(kind="census")`, `preset="confessions"`), and the interface schema (ui-v1) draws a household as a table with three hints a page runs as it is typed (whose a child or a wife is, a brother's patronymic, two ages off the revision gap); a household's draft is creatable, and every book gains `presets`. A new facts check, `household-ages` (a father under 15 at his child's birth, or a child older than him, within one roll), joins `verso facts`, the signals of one record (a household, asked with its roll) and the facts snapshot, so every village's `facts_findings.tsv` gains a `household-ages` row — `0 0` where nothing is found, a village with no rolls too — and `verso facts-snapshot --check` fails until it is rewritten. CAI002's skip predicates move to a module of their own; no finding moves. A corpus's CSVs, Terraform, records JSON and facts do not move.

### Added

- verso-ru, **a blank revision list and a blank confession list** (`verso.ru.records.blank`): `BookSpec(kind="census")`
  makes an empty roll on `census_records`, `preset="confessions"` a confession list (`CONFESSION_LIST` on the same
  factory, its file `confessions_…`). A roll's own fields — `preset`, `prev_revision_year`, `female_previous_age`,
  `district`, `volost`, `archive_suffix` — are refused on a metric book (`records.blank.roll_field`, params `field`; so
  is `part` on a roll, whose part is `archive_suffix`, in the path and the id), checked as values on a roll
  (`records.blank.roll_value`, params `field`, `value`; `records.blank.prev_revision`, params `previous`, `year`, for a
  previous revision not before the book's year), and an empty text is not given. `records.blank.kind` names census.
- ui-v1 (`verso.core.records.ui`): a book's `presets` (`[{name, label}]`; the census's `confessions`, label
  `ui.set.confessions`); a group's `view` (`table`) with its `columns`, the two together (an item's field or its
  person's, `person.given.original`) — the household is drawn as a table; and three household rules a page runs as
  it is typed, which write nothing: `ref_hint` (whose a child or a wife is: `path`, `children`, `parents`, `spouse`,
  `min_gap`, `min_husband_age`, `max_wife_older`), `patronymic_hint` (a brother's patronymic from the member he is
  written under, the head's where none is: `path`, `of_role`, `from_role`) and `age_gap` (two ages off the revision
  gap, as CAI002: `gaps`, `prior_comment`). Each names the item fields it reads — `role`, `number`, `age`; `role`,
  `number`, `ref`; `age`, `previous`, `departure_year`, `departure_reason`, `hidden`, `comment` — and the build checks
  them as the group's. The library's answers are `verso.ru.records.household_hints`. New core keys
  `records.ui.rule_bad_value` (a rule's key missing or of the wrong kind), `records.ui.bad_view`,
  `records.ui.bad_preset`.
- verso-ru, the facts check **`household-ages`** (`verso facts --check household-ages`): within one roll, a father under
  15 at his child's birth or a child older than him, read from the ages the roll states (`source_age_error=` stands it
  down). `signals.CHECKS` gains it, `HOUSEHOLD_CHECKS` names it as the one a household answers, and
  `signals_of(..., record_set=)` and `extractor_of(..., record_set=)` take the roll a household is read with
  (`signals_on_json` passes the set it built); without the roll the check is `unanswered`. Its signal names the child
  (`facts.signal.household_ages.too_young`, `.child_older`, param `child`), the father by `locator` (`member<N>`). The
  facts snapshot gains a `household-ages` row.

### Changed

- ui-v1: a household's `draft.creatable` is `true` (its `slots` empty): a page may start a household. An App that draws
  «+» between creatable cards offers «+ двор» on a census book.
- verso-ru: CAI002's skip predicates moved to `linters.checks.census_age.link_age_pair`, which the linter on the JSON and
  the page's `age_gap` both read; no finding moves.

## 0.1.53 — 2026-11-27

A site built by `verso site` moves, from a reader's review: the search narrows what it finds by years, source, parish and to the records read against their scans, the filters kept in the address; a record's surnames lead to their page of the index of names; a reading with a «?» stands on its sure page, marked (its own page under `names/` gone), and one not made out in the indexes' last section; no two books of a year read alike, and a count from five figures on sets its thousands apart; the front page's tiles are their links whole, and the books' page opens with its archives and funds. `search/index.json`'s books gain their year, source and parish. `verso dsllint` and the checks of a record on records JSON (`linters.hosted`) gain an advisory rule, `MIL001`: a soldier's status written as free text that a catalog constant names is a warning, so a corpus that gates advisory findings on a baseline records the new ones (or migrates with the new `verso migrate-soldier-statuses`). The `name-days` signal is worded anew, its catalog params changed (see **Changed**). A corpus's CSVs, Terraform, records JSON and facts do not move.

### Added

- verso-ru, the site (`verso site`), from a reader's review: the search page narrows what it finds — by years
  (from, to, either way round; a book without a year, the cards, left out of any bound), by source, by parish, and
  to the records read against their scans. The sources are metric books, civil registers (a book of divorces is
  one), revisions and confession lists, other lists, and the cards of external catalogs. The page draws only the
  filters its site has a use for: more than one year, source or parish; records both read and not. A year outside
  the site's does not stop the form. The status says how many of the found are kept («Найдено: 3 из 12.»; «С этим
  отбором ничего не найдено, без него — 12.»), and the address keeps the filters with the query
  (`?q=…&from=1850&source=census`), so a narrowed search is a link to send. `search/index.json`'s books gain their
  year, source and parish: `[path, title, year, source, parish]`. New catalog keys `site.search.found_of`,
  `none_of`, `filters`, `any`, `year_from`, `year_to`, `year_to_whole`, `source`, `source_metric`, `source_civil`,
  `source_census`, `source_list`, `source_cards`, `village`, `reviewed`. Only the site moves.
- verso-ru, the site, from the same review: a record's card links each surname to its page of the index of names
  (`names/<surname>/`) — the surname as written, else, where the record writes none (a child under the father's,
  a wife), the modern one beside the name; in a household's table too. A reading in doubt leads to the page it
  stands on, marked; one not made out, to its own. Every mention a page of names lists links back to it from its
  card, but one indexed by a surname the card does not show (a maiden name beside the surname written): that link
  would say one name and open another. `pages.book` takes the links
  (`pages.surname_links`), `records.render` them by the persona's place among the record's `persons`, and a
  `model.Mention` carries that place. The guide's paragraph on «?» readings now says what the index does with them
  (a reading in doubt on its sure page, one not made out in the last section). Only the site moves.
- verso-ru, the site, from the same review: a tile of the front page is its link whole — its title and what it
  leads to — not the title alone. The books' page (`books/`) opens with its contents: each archive and its funds
  beside it, linked to their headings, which gain anchors of the shelfmark, not of its words, so a link holds in
  any language (`#gato`, `#gato-1049-10`, `#unknown`, `#cards`; a second of one spelling numbered). A page of one
  archive's one fund has none. Books of no archive stand under one heading, «шифр не установлен.» said once, not
  twice. New catalog key `site.books.toc`. Only the site moves.
- verso-ru: **a soldier's status written as free text is flagged, as a warning.** `MIL001` (`military_status`) is
  advisory (`severity = "warn"`) and fires on texts a corpus already holds («запасный солдат», «уволенный в запас
  армии», «жена запасного рядового»). A corpus that gates advisory findings on a baseline records them (`verso
  dsllint --baseline FILE --update-baseline --villages`) and migrates with `verso migrate-soldier-statuses`: run
  `verso migrate-soldier-statuses --village V --dry-run --report FILE.tsv`, read the report (its `unplaced` rows are
  for a person to decide), then run it without `--dry-run`. MIL001 becomes hard in a later release, once the
  corpus it was written for reaches zero.
  A `status=` (or a `RecordDefaults` form) written as a string literal or as a constant the file defines, which
  `domain.military_status.classify` places on a catalog constant («запасный солдат» → SOLDIER, «жена запасного
  рядового» → SOLDIER_SPOUSE), is flagged on the DSL and on records JSON. The message names the constant and the
  wording the `comment=` should hold (params `kwarg`, `text`, `constant`, `comment`, and `name` for a bound
  constant; variants `literal`, `bound`); the finding has no `fix`. `classify` places «солдатская девица» as
  SOLDIER_GIRL, «вахмистр …» as UNTER_OFFICER, a leading «кантонист» as SOLDIER_SON and «военный писарь …» as
  SOLDIER. It answers None for an officer, a clerk, a medic, a Cossack or a policeman, for «отставной» or «отпуск»
  with no soldier's word («отставной учитель»), for a capitalised name or place («деревни Солдатовки»), and for a
  woman's or kinsman's wording whose role word does not lead («запасного рядового жена»), or a rank in the genitive
  with no role before it, a dependant's or a servant's («невеста запасного рядового»), and for a status that also names
  an estate — a landlord, or any estate `estate_of` reads (state or economic peasants, однодворцы, мещане, clergy,
  купцы, дворовые …): left as written, the owner's ruling of 2026-11-27 (a constant would drop the estate).
- verso-ru, `verso migrate-soldier-statuses --village V [--village …] [--dry-run] [--report FILE.tsv]`
  (`cli.migrate_soldier_statuses`): the bulk fix of MIL001. A `person(...)`'s `status=` literal that `classify`
  places becomes its constant, imported in the file's own form, and the wording goes into `comment=`, bare and in
  modern spelling, before an existing comment with «; ». Only the status changes when that comment already holds
  the wording (compared in modern spelling, case-folded, «» stripped) or quotes the scribe's own words for the rank
  (a «quoted» part `classify` places or `unplaced` lists, or a soldier constant's catalog text). A person with no
  status whose comment, or one of its «quoted» parts, is a reserve wording `classify` places on SOLDIER
  («запасный рядовой …») gets `status=SOLDIER`, the comment untouched. A soldier's wording `classify` will not
  place (`domain.military_status.unplaced`), a constant the file defines and a `RecordDefaults` form are reported
  in the TSV, never rewritten. A file it cannot edit is named and left as it is, the others go on, and the command exits
  1. `--dry-run` prints a unified diff and writes nothing.

### Changed

- verso-ru, the `name-days` signal (a record's card, `verso facts --check name-days`) is said without «the window»
  and its formula: «Евдокия: от срока имянаречения (14.01–27.01) до ближайшего дня ангела (01.03) — 34
  дня.», was «Евдокия: ближайший святой имени 01.03 — 34 дн. за окном (р. 17.01.1904, кр. 18.01.1904).» The days of
  the window are given as dates (params `start`, `end`), the distance as `count` with its plural forms; `born`,
  `christened` and `outside` are gone from `facts.signal.name_days.far` and `.lookalike`, and `far_why` takes no
  params (was `before`, `after`). `far_why`, `lookalike_why`, `lookalikes` and the report's head are reworded alike.
  The keys and the variants do not change; the facts, their findings and a corpus's outputs do not move.

### Fixed

- verso-ru, the site (`verso site`): a reading with a «?» no longer opens a section of its own among the letters
  of the indexes of surnames and patronymics. One with the «?» at its end whose form without it is read surely in
  the same index — the very spelling first, else as the search compares (the old letters and a final hard sign
  folded: «Сидоровъ?» beside «Сидоров»), else its masculine or feminine («Ионов?» beside «Ионова») — stands on that
  page, its row marked «?» («прочтение под вопросом»). Any other — a part of a name, a letter not made out, a name
  read surely nowhere in the index — keeps a page of its own in the index's last section, «Неразобранные», titled
  as written, its address the same whatever order the records come in. New catalog keys `site.names.doubtful`, `site.names.unread`,
  `site.names.unread_what`. Only the site moves.
- verso-ru, the site (`verso site`), from a reader's review: no two books of a year read alike. A book that is a
  part of its case names it wherever the book is named — at its head, in a year's list, in the search's list of
  books and in the case column of the books' index — as a reader reads it («стр-34-35»; «part-2» as «часть 2»; a
  Latin slug for the village the book names already, as «zamanilovka», not at all); a book whose twin of one village, year
  and kind stands in another case names its case («Браки 1783 — Маниловка, Д. 14»). A year's row that holds books
  of two villages names every book's village, its own parish's too. A book's leaves stand by number, not as its
  records run (a civil register lists its boys, then its girls). A mention whose name was not written reads «(имя не
  записано)» in the indexes and the search, not an empty link. From five figures on a count sets its thousands apart
  with a no-break space («12 257 записей»), on the front page, in the indexes and in the search's status. New
  catalog keys `site.number.group`, `site.names.unnamed`, `site.book.part`, `site.book.case`. Only the site moves.

## 0.1.52 — 2026-11-26

A site built by `verso site` moves: partial dates are written as the library writes them, and a day with no month says so. The site's self-check of its links is faster and case-exact, so a build can now report a link whose letter case differs (see **Fixed**). `verso stale-claims` (`claim-check`) loses a false finding on «Первоначальная запись». The interface schema refuses, when hints are built, a rule key or a rule table its kind does not read, so a plugin's hints with such a key now fail; verso-ru's own are clean and its `ui-v1.json` does not move. A corpus's CSVs, Terraform, records JSON and facts do not move.

### Fixed

- verso-ru, the site (`verso site`): a date is written as the library writes one (`written_date`): after «до»,
  «около», «после» a month alone is in the genitive («до мая 1915», was «до май 1915»), a «до» or «после» takes no
  «около», and a range's end that names a day but no month or year takes the start's («3 мая 1914 — 10 мая 1914», was
  «3 мая 1914 — 10»). A day read with no month is said to be one: «25-го числа 1906 (месяц не записан)», was «25
  1906» (catalog keys `site.date.day_alone`, `site.date.day_alone_year`). Only the site moves.
- verso-ru, the site's self-check of its links reads each page's start tags with one pattern (as `html.parser` reads
  them) and looks every address up in the set of the tree's files instead of asking the file system: a village of
  2636 pages is checked in 2.3 s, was 12 s. An address in another letter case is now a broken link on any file
  system, as GitHub Pages serves it. The search script has a browser test (headless Chrome, `CI` requires one).
- verso-ru, `verso stale-claims` (`claim-check`): «первая запись» is the word «первый» in its own endings, no longer
  any word that begins with «перв» — a comment's «Первоначальная запись» (the act as first written, before a
  correction) claimed primacy and gave a false finding. Only that channel's report moves.
- verso-core, the interface schema (`verso.core.records.ui`): a rule's key its kind does not read is refused
  (`records.ui.unknown_rule_key`), as a path the kind lacks is — a typo such as `stand_dwon` used to ship, and the page
  never read it. The keys each kind reads are `RULE_KEYS`. A rule's tables are held alike (`RULE_TABLES`): `follows`'
  `advance` takes `day_from` and `day_to`, `shown_when`'s `when` takes `book`, `women` and `gender_of`, and either must be
  a table (`records.ui.rule_not_table`; `advance` written as a list used to ship, and a string to fail with a bare
  `ValueError`); `when.gender_of` is a field of the group's item, as `path` is. verso-ru's hints use nothing else:
  `ui-v1.json` does not move.

## 0.1.51 — 2026-11-25

Only a site built by `verso site` moves; a corpus's CSVs, Terraform, records JSON, facts and reports do not. Every
page gains a theme button and reads `assets/theme.js` in its head; `404.html` puts its `<base>` before its links (see
**Added** and **Fixed**).

### Added

- verso-ru, the site (`verso site`): a theme button at the bar's end — as the system's, light or dark, in turn.
  The choice is kept in the browser (`localStorage`, key `verso.site.theme`), so every site served from one host
  shares it, and a page opens in it without a flash of the other theme (`assets/theme.js`, read in the head).
  Without scripts the button stays hidden and the page follows the system, as before. Print is always light.
  Catalog keys `site.theme.auto|light|dark`. Only the site moves.

### Fixed

- verso-ru, the site: `404.html` names its `<base>` before its stylesheet, so a missing page at any depth is drawn
  with the site's look (it was unstyled below the first level: the links resolved before the base).

## 0.1.50 — 2026-11-25

Nothing a corpus already writes moves until a birth gains `father_age=` or `mother_age=`: its CSVs, Terraform, records
JSON and facts stay as they are. What moves at once: every village's `facts_findings.tsv` gains two rows, the command
list gains `fix-parent-ages`, `reconcile --parents` and the checks `parent-ages` and `parent-age-drift`, the records
catalog gains the three birth fields, and a corpus whose birth comments hold the parents' ages gets the advisory ZGS006
on each (a lint baseline will count them), which `verso fix-parent-ages` moves into the fields (see **Added**).

### Added

- verso-ru: the parents' ages of a civil birth act. `birth(father_age=, mother_age=, source_age_error=)` (records
  JSON keys alike); the facts layer reads each as an `AgedYears` dated to the child's birth, and `death-age` now
  compares only ages from death records. The CSV «Комментарий», the Geni texts (through `format_age`) and the
  village.db listing print them. Two checks: `parent-ages` (one act; mother 13–52, father from 15; also a card signal)
  and `parent-age-drift` (two acts of one couple, 2 years of slack), the channel `verso reconcile --parents`, the
  advisory ZGS006 (an age left in the comment while its field is empty), the hard RET004 (`source_age_error` on a birth
  with no age) and the codemod `verso fix-parent-ages FILE… [--check]`, guarded by a records-JSON comparison. Moves in a corpus:
  every village's `facts_findings.tsv` gets two new rows (`parent-ages`, `parent-age-drift`); verso's people index
  reads drafts, so parents gain a birth year there for villages that state ages. The files that write no parent age
  do not move.

## 0.1.49 — 2026-11-24

Only a site built by `verso site` moves; a corpus's CSVs, Terraform, records JSON, facts and reports do not. The
site takes a new look and four fonts of its own (`assets/fonts/`, SIL OFL 1.1), and its years' index tells a year's
books apart (see **Changed**).

### Changed

- verso-ru, the site (`verso site`): a new look. The page is a tile on warm paper with a soft glow behind it, the bar
  a glass tile with its sections as round buttons; a record is a card, its name in a brass display italic (an unread
  one with a stripe at its left), the labels of its parts in small spaced mono capitals, what the library derived
  after an arrow; a book's facts and its leaves are chips. Light and dark follow the system. The site draws with four
  fonts of its own, in `assets/fonts/` beside their licences (SIL OFL 1.1, 130 KB in all; NOTICE names them): Onest,
  Cormorant Garamond italic, JetBrains Mono and Noto Sans's pre-reform letters. The stylesheet's classes are as they
  were; nothing is fetched from another host. No output of a corpus but its site moves.
- verso-ru, the site (`verso site`), from a reader's word: the years' index named a year's books by their kind
  alone, so five rolls of one year read «Ревизия, Ревизия, Ревизия, Ревизия, Ревизия». A book of another village
  than the site's own parish — the one most of its records name, and the village of its directory — is named with it
  («Исповедная роспись — Заманиловка»), and two books a year's row would still name alike by their shelfmarks and
  parts («Рождения — 47-9-755, стр-9»); a year's page names a book's part too. Every page's footer but the 404's
  (whose `<base>` would lead elsewhere) gains «↑ Наверх», back to the head (`id="page.top"`, which no heading's
  GitHub slug can be). No output of a corpus but its site moves.

## 0.1.48 — 2026-11-24

A corpus's CSVs, Terraform and facts (`facts.jsonl`) do not move. What does: the records JSON's id of every set
of cards, which names its file's year (`r1:<village>/card/1941/cards`, see **Changed**); a report's line of an
entry its book left unnumbered — the facts reports among them —, «№none» (or a bare «none») becoming «без номера»
(see **Fixed**); dsllint's report of a corpus with divorces, where a file writes `marriage_date=` by a name bound
to a text (DVC001 says it now) or defines its own `divorce` (it reads no act there); and a site built by
`verso site`, which names a newborn with its father's patronymic.

### Changed

- verso-ru, the site (`verso site`): a newborn is named with a patronymic — its father's, as the library
  derives it (`verso.ru.naming.patronymics.derive_patronymic`, what the Geni translator and the CSV give the
  child), marked derived as the surname the child takes from the father — where the record of the birth or the
  christening writes none and the export derived none. A son of Петр Сидоров was «Иван Сидоров»; he is
  «Иван Петрович Сидоров». The site derives it on its own: the records JSON, the facts
  and every other output of a corpus stay as they were.
- verso-core: the id of a set of cards (a document of external sources) names the year of its file —
  `r1:<village>/card/1941/cards`, where it was `r1:<village>/card/cards~16` — and its `~k` is counted among the
  sets of that year alone. A village's sets of cards were numbered by one counter in export order, so an export
  of some of its years (a tree that leaves the young ones out) gave a set another id than the export of the
  whole village. `Ids.document_id` takes the file (`file=`, as the records JSON writes it); a caller that names
  none counts as before, by the book's text alone. A reviewing application that counts a year's ids from a fresh
  counter already named a set of cards so within its year; the export now agrees with it wherever a year holds one
  set of cards (an application that counts a year's earlier sets must pass `file=` too for a year that holds two).
  No record's id moves, nor a document of a book that states its year. It is still rule `r1`: what `r1` promises
  ([compatibility](docs/compatibility.md), «Outputs that are addresses») is a record's id, which names it in the
  records JSON, the facts and links; a document's id names a set within an export. **A corpus's records JSON
  moves**: the id of every set of cards.
- The guide to writing records (and its translation) and the toy example: their invented surname is now
  «Обноскин» in every form — a corpus turned out to hold the old one. No output of a corpus moves.
- The plugin `verso-reading`: what a reading benchmark's error analysis found, in the agents' prompts and two
  skills. `scan-reader` and `dsl-writer` count a record's people against the scan (a strong reader's blanks are
  people and patronymics it did not see, and asking for «?» does not bring them back — measured through the API); name where
  the errors sit (sureties', fathers' and godparents' surnames, the end of a long household) and the given names
  taken for one another; `dsl-writer` checks every unflagged surname against the village's records
  (`verso find-person`, by its modern stem, never a hit in the year being written) and flags one they do not hold
  instead of replacing it; `scan-reader` takes a list of the parish's people in its brief as a reading aid, not an
  answer. `metric-books` says what a list of the village's people of the nearest years is worth to a reader and that
  two readers of one model agreeing is not a check; `census` asks a reader to count each двор against the page;
  both say that a stronger model reads better than Opus at high and how to ask for it. The sizes the skills and
  the plugin's README state are the texts' sizes again. No code, no output of a corpus moves.

### Fixed

- verso-ru: every report names an entry its book left unnumbered «без номера» — the lines of `union-dups` (households,
  baptisms, deaths, signs of life), `reconcile` (`verso reconcile`, the check under it and `verso name-variants`,
  which describes a record by it) and `estate-conflicts`,
  the noted pairs of `father-claims` and `verso facts --why` (its header, and every evidence line: `str(Citation)`
  wrote «рек. none»), which 0.1.47 left printing «№none» (or a bare «none»). A citation says its number itself,
  `Citation.number` (`verso.ru.facts.labels.record_number`), and a test holds the reports' modules and the catalogs
  to it. **A corpus's reports move** where they name an unnumbered entry: «№none» becomes «без номера».
  The catalog's `cli.facts.father.noted_pair` writes the number it is handed as it is (`{number}`, with its sign):
  a locale of a corpus's own that wrote «№{number}» writes «№» twice, and drops its own.
- verso-core: a field of several types (`OneOf`) refused a value naming no cause: the refusal now says why each type
  did not take it (`records.encode.none_of`, `records.decode.none_of`) — an `EventDate` whose month is no month's
  code is said so. A code no member of an enum has is a reason there, and the next type is tried, where it stopped
  the decoder with a `ValueError`. The decoder names a field's type as the encoder does («EventDate | str»), not by
  its `repr`. The order the vocabulary writes is the order tried, and a test holds it.
- verso-ru: DVC001 reads a text bound once to a name at the head of the file (`MARRIED = "…"`,
  `marriage_date=MARRIED`, by keyword or in its place) and says it at the act, with no quick fix; a file that
  defines, binds or imports from elsewhere than `verso.ru.dsl` its own `divorce` has no act to read.

## 0.1.47 — 2026-11-24

A corpus's CSVs and Terraform do not move. What does, and only where a corpus holds it: the records JSON of a
name-list entry or a divorce under `page(…, reviewed=True)` in a held book (see **Fixed**), and of a divorce whose
`marriage_date=` moves to an `EventDate`; dsllint's report of a divorce that writes it as text (DVC001, advisory); a
facts report's line of an unnumbered entry («без номера»); and, for a corpus with divorces, its facts reports and
`facts_findings.tsv` (see **Added**). A DSL file that still writes `marriage_date=` as text warns, and does not load
where a `DeprecationWarning` is an error (see **Deprecated**). `verso site` is new.

### Added

- verso-ru: **an act of divorce is read by the facts layer.** `verso facts` reads the divorce record sets of a
  village — from the DSL and from the records JSON, in the one walk that reads the rest — and a divorce alone
  (`signals_of`, `signals_on_json`); `verso facts --kind divorce` dumps, explains (`--why`) and counts the bases of
  its assertions. A divorce asserts that the two were spouses (`SpouseOf`), the day the marriage
  was dissolved (the new `DivorcedOn`, of each of them), each one's age that day and, where `marriage_date=` is an
  `EventDate` (see below), the wedding the act names (`MarriedOn`, cited by the divorce); a text there asserts
  nothing. Two checks read it: `date-order`
  gains «a divorce before the marriage its own act names», asked inside one entry only and said once of it, and
  `wedding-calendar` asks the church wedding an act names (1917 and before). The translator still mints no profile
  for a divorce's people: the checks that compare records do not see them, `--check identity` counts them on a
  line of their own («вид без профилей») and the snapshot's `identity-refused-beyond-clergy` leaves them out; a
  finding of theirs inside one entry is in the village's `date-order` report and in `date-order-within`.
  The people index (`verso.ru.persons.people.sightings_of`) reads no divorce, as before.
  **A corpus that holds divorces moves**: its `identity` report and, where an act names its marriage as an
  `EventDate`, its `wedding-calendar` report, its `date-order` report and
  `facts_findings.tsv` (`date-order-within`, `wedding-calendar-strict`) where an act contradicts itself or names a
  church wedding on a strict ban; the dump of each other kind does not move (`--kind divorce --dump` is new). A day
  or a month the DSL holds as words is not recorded, as an empty column is: a divorce never stops a village's reading.
  An older release, or a reader validating against an older `records-v1.json`, refuses a divorce that writes
  `source_date_error` or `calendar_note` ([records JSON](docs/records-json.md), «Compatibility»).
- verso-ru: **the marriage an act of divorce names is an `EventDate`** — `divorce(marriage_date=EventDate(1927,
  Month.FEBRUARY, 24))`, the library's one structure of a date (a point, a month, a year, `circa`, a range), as an
  external card's dates are; the facts layer reads it as it reads a card's. The familio CSV («Дата заключения брака»)
  and `village.db` write it as the corpus wrote the text — «24 февраля 1927», «февраль 1927», «1927», «около мая 1915»,
  «до 1915», «1914–1915»
  (`verso.ru.domain.event_date.written_date`, `date_text`) — so a text already in one of those forms, moved to the
  structure, writes the same CSV. `read_written_date` reads a text in those forms back, and in a few more
  («24.02.1927», «1927 г.», the months in the old spelling): DVC001's fix for such a text writes the CSV's form, so
  its row moves. An older release, or a reader validating against an older `records-v1.json`, refuses an `EventDate`
  in `marriage_date`. The interface's schema hides the field, as a card's dates —
  the review page neither shows nor edits it (it has no card for a divorce); `verso site` draws it, either form.
  `wedding-calendar` asks a single day only: a wedding named «около», «до», «после» or as a range is not asked of
  the calendar.
- verso-ru: **DVC001** (advisory): a divorce's `marriage_date=` written as text, with its `EventDate` offered as the
  quick fix where the text is a date in a known form; answered on records JSON too.
- verso-core: a field of the vocabulary may hold **one of several types** — `OneOf`, written `a|b`
  (`marriage_date:EventDate|str`): encoded by the first type that takes the value, decoded by the first that reads
  it, `anyOf` in `records-v1.json`. An export of before (a text) reads as it was written.
- verso-ru: the reports `verso facts` writes say «без номера» for an entry its book left unnumbered, where they
  printed «№none» (the header of `--why`, the noted pairs of `father-claims` and the lines of the checks `lives`
  and `reconcile` still print the bare number);
  `verso facts --kind divorce` without `--dump`, `--why` or `--basis-census` is refused, saying why (an act of
  divorce names no godparents, witnesses or parents to pair).
- DSL v1: `divorce(source_date_error=)` withdraws the date of the marriage an act of divorce names (the divorce's
  own day stays), `divorce(calendar_note=)` notes that the wedding's day is right although the Church did not marry
  on it. Both are fields of the records JSON and of the interface's schema (marked `checks`).
- verso-core: `discover_records(untranslated=)` hands out the record sets the translator does not read, from the
  same walk; `translate_village(untranslated=)` passes them on. What is yielded and fed is unchanged.
- verso-ru: `verso site --village V --out DIR` — a village's records as a static site ([a village's
  site](docs/site.md)): every book as the document it was read from, drawn record by record by the interface's
  schema (`ui-v1.json`), what the record writes told apart from what the library derived, an unread record marked;
  an index of the names that needs no JavaScript and a search that reads its own index; the settlement's prose
  (`<village>/docs/*.md`, the new extra `verso-ru[site]`: markdown-it-py) as pages. A record's address is its id
  (rule `r1`): the page of its book and its token as the anchor, the same at every build. Every link is relative
  and nothing is fetched from another host, so the site serves from GitHub Pages or a domain of its own. A new
  product: no output a corpus compares moves.
- verso-core: a `late` rule of the interface's schema may name the fields that stand it down — `stand_down` (an
  event late past its days) and `stand_down_before` (one before the first); the build refuses a path the kind lacks.
  verso-ru names them for the christening and the burial: `lag_note` and `source_date_error`, the fields the signals
  of `baptism-lag`, `burial-lag` and `date-order` name (`STAND_DOWN`). The review page says no «проверьте» where the
  record writes one (verso-app's rule `late`).
- Docs: [the rules of a record](docs/writing-records.md) — what goes into each field (names as written, the
  patronymic in the book's form or `None`, kinship only as the entry states it), where a doubt goes, ages and dates
  (Julian until 1918), what declares or notes a value the source contradicts, and when a file is done (`dsllint`
  reads the text and imports nothing; `verso export-csv` builds every file). Its examples are tested.
- Docs: [the checks](docs/checks.md) — every check over the records: the six one record answers alone, with what
  each asks and the field that answers it; those that compare records before consolidation (`death-age`,
  `sibling-spacing`, `stale-claims`, `father-claims` inside one record) and after it; what they do not read (a file
  that does not import, a record that is `reviewed=False`), their exit codes, the names their reports print, and
  a corpus's CI. The reference gains [checks](docs/reference/checks.md), written from the code: the checks of
  `verso facts --check`, which one record answers and what stands each down, and every threshold a check holds
  with its comment (`#:`). Comments only in the code: no output moves.
- verso-reading: the skills say what they cost in context (the plugin's README, «What it costs»; `metric-books` and
  `census` their own size, which a test holds to the text) and that the two tiers of reading are two scales of crop,
  not two passes of readers. «After the reading» of `metric-books` lists the checks a written year answers and the
  field that answers each, says that `dsllint` imports nothing — `verso export-csv` is the build — and that the checks
  read reviewed records only. `metric-books` gains the books of the civil registry and the two series of numbers of
  part 1; `dsl-writer` writes by the library's rules of a record when the project has none, and checks the build.
- The toy example carries a sample of a project's map, `examples/toy/AGENTS.md`: what a corpus tells the reading
  skills — its rules, statuses and places, the checks after a year. The plugin's README points a new project at it.
- Docs: [compatibility](docs/compatibility.md) says how a corpus judges a new version — every output written with
  both, compared byte for byte. [Records JSON](docs/records-json.md) says that its days are the book's (Julian until
  1918) and that `verso death-age`, `verso sibling-spacing` and `verso stale-claims` load the DSL themselves and do
  not read the export under `VERSO_RECORDS`.
- The docstrings and comments of the checks name the library's commands (`verso facts --check name-days`,
  `verso death-age`, `verso candidates --sweep`) where they named a corpus's Makefile targets (`facts-check
  check=…`, `death-age-check`, `consolidation-sweep`). The reports' own first words are unchanged: no output moves.
- verso-ru: a divorce takes the review flag. `divorce(…, reviewed=None)` and
  `divorce_records(…, reviewed=True)`: resolved innermost-first — the record, its `page(…, reviewed=)` (which
  refused a divorce until now), the book — so an unproofread divorce can be held. `Divorce.reviewed` and
  `DivorceRecords.reviewed`; the records JSON writes the flag as it writes a name list's entry's, not a birth's
  (`reviewed` on the `divorce` and `divorces` nodes of `records-v1.json`, default `True`, written nowhere when it is
  the default; a `False` where a birth's stands), and a held divorce's `review` is `held`. A divorce reaches no Geni document, so the review ratchet lists
  none; `tables(…, reviewed_only=True)` leaves a held one out, and RVR001 reads `divorce` and `divorce_records`. The
  interface's schema hides the flag on the divorce and its book, as on the other kinds.

  **The flag moves no output.** A divorce file that does not name it gives the same bytes as on 0.1.46 — its familio
  CSV, its records JSON, the Terraform (a divorce writes none), dsllint; a held divorce moves its records
  JSON alone (its `review`, its `reviewed`), its CSV row stays. A corpus that writes `reviewed=` on a divorce needs
  this version: an older one refuses the keyword, and an older decoder, or a reader validating against an older
  `records-v1.json`, refuses a divorce that writes `reviewed` (the vocabulary's version stays 1) — so the library
  and its readers move before a corpus writes the flag. Writing it as a name list's entry's (default `True`, written
  nowhere), not a birth's (always written), is what keeps an unflagged book's bytes; a `page(…, reviewed=True)` inside
  `divorce_records(…, reviewed=False)` is written as the entry's is (see **Fixed**). RVR001 on the records JSON reads
  a run's levels as the export shows them, `on_json.review_level(node, built)` — a store's `run_levels` too.
- Docs: [records JSON](docs/records-json.md#compatibility-and-reading-an-old-export) names a known limit, until
  0.2: a wrapper's field a call writes as `None` in so many words (`year=None` in a section, `reviewed=None` in a
  `page()`; not a record's leaf) is filled by the wrapper, and only `derived` holds its value, so a rebuild from
  `written` alone leaves it unset or gives it the set's value: `replay_file(…, context=False)`, `replay_record` with its
  default `context=False`, a store that keeps `written` alone, and `on_json.lint_record` and the signals of one record,
  which replay so, silently. A `book()`'s priest written as `None` loses the call's `null` in every replay. The guide's
  claims that `lint_record` gives `lint_records`'s findings, that a card agrees with `verso facts --check`, and that
  `replay_record` equals `replay_file` now name the exception. No corpus file writes the shape, nor any verso-app
  path seen; no output moves.

### Changed

- The reference: a command's or a linter's summary ends at a full stop, not at a colon — fifteen rows of
  `commands.md` and `linters.md` said only «The святцы:», «Fix:» and the like. No output moves.

### Deprecated

- verso-ru: `divorce(marriage_date=)` written as **text**. It is taken, kept and exported as written, and warns
  (`DeprecationWarning`, at the line that wrote it — or, replaying an export that holds the text, in the library;
  shown where Python shows one — a test run, `-W default`); no
  reader parses it, so the facts layer does not see the wedding it names. DVC001 says so and offers the
  `EventDate`. Refused from 0.2. A corpus that wrote the text moves its records to `EventDate`: its CSV does not
  move where the text was in the form the CSV writes, its records JSON and its facts do. **Where a `DeprecationWarning` is an error** — as
  [compatibility](docs/compatibility.md) advises a corpus's checks to run, `PYTHONWARNINGS=error::DeprecationWarning`
  — a DSL file that writes the text no longer loads, and the loader skips it with every record in it, and a replay of
  an export that holds the text (`replay_file`, the linters on JSON, a store's views) raises: move the records, and
  write the export again, in the same commit that takes this release. An empty text (`""`) is no date and does not warn.
- verso-core: `encode_record` without `record_set=`. Left out, it is `None` and warns (`DeprecationWarning`, at the
  caller's line; `warnings.deprecated` on its overload, so a type checker that reports deprecations names the call), so
  a caller written before the keyword — verso-app's rebuild of a record — keeps working and keeps the gap in the node it
  stores until it passes its set. Python shows the warning where it shows a `DeprecationWarning` (a test run,
  `-W default`), not in a server's log. Required from 0.2.

### Fixed

- Records JSON: a wrapper's value equal to its field's default is written under `written.context` when the record
  set holds another value of the field, which the set's factory would give the record otherwise. A name-list entry
  under `page(…, reviewed=True)` in a `name_list_records(…, reviewed=False)`, and a divorce under it in a
  `divorce_records(…, reviewed=False)`, left no trace of the page's flag (`true` is the default of `reviewed`):
  `decode_file` read it right, but `replay_file`, `replay_record` and so the linters on JSON and a store's views
  rebuilt it held. `on_json.review_level` worked around it for RVR001 (for a divorce and a name list's entry, the
  kind's default `True` where `written` says nothing) and is unchanged: on a node the export writes it now agrees with the replayed record, on one written without
  its set (`record_set=None`, an export of before) it still answers the default where the replay answers the set's.
  The fields a set gives its records are the vocabulary's (`Vocabulary.inherited`, verso-ru's `INHERITED`: the flag of
  every kind whose set gives one — not a card, whose set gives none), never inferred from a field's name. `encode_record` takes the set (`record_set=`): `record_set=None`
  says there is none, and the node then leaves the flag out as before (see **Deprecated**).
  An export written before keeps the gap until `verso export-records` writes it again: the bump alone fixes nothing
  a store already holds.
  **A corpus's records JSON moves** for those records alone: each gains `"reviewed": true` in its `written` and
  `"reviewed"` in its `written.context` (the kinds `listed_person` and `divorce`). Its `review` stays `reviewed`; this fix moves
  no schema, Terraform, CSV, facts report or print of the review ratchet (read from the source).

## 0.1.46 — 2026-11-20

A corpus's CSVs do not move: `verso export-csv` writes the bytes it wrote. `verso familio-spravochnik` changes
on purpose — see **Changed**; the workbook it writes is no output a corpus commits.

### Added

- verso-ru: a familio CSV as a table in memory. `verso.ru.exporters.base` gains `CsvTable` (`name`, `headers`,
  `rows`, `text_rows()` — the rows as the csv module writes and reads them back) and `write_table`;
  `verso.ru.exporters.csv_familio` gains `FamilioCsvExporter` (the four exporters' base: `table(record_set,
  records=None)`, and `export()` writing it), `exporter_of`, `tables(record_sets, parish=, years=,
  reviewed_only=)` and `merge_tables`.
- verso-ru: `verso.ru.exporters.familio_spravochnik.collect(record_sets, parish=, years=, reviewed_only=True)`
  → `Collected` (`records_by_type`, `taken`, `left_out`, `parishes`): a справочник's source rows from record
  sets, the unreviewed left out and counted. `RECORD_SET_TYPES`; `years_label_for` (moved from the command).
- verso-ru: `verso.ru.exporters.familio_layout` — the layout of Familio's МК template as data
  (`familio_mk.json`: the record sheets' titles and two header rows, the labels of `about`, the head of
  `location`; no sample value, no list and no text of Familio's file) and `build_workbook()`, an empty workbook
  of it. `FamilioTemplateWriter()` with no template path fills that workbook — and, given no `about`, still
  writes the years it covers (a template's `about` is left as it came).
- verso-ru: the `location` sheet from the records and the places — `referenced_places`, `derive_location`,
  `known_from(places)`, `location_rows(places, curated=, known=)`, `blank_places`: every place a row names
  gets a line; its type, region, district, volost and Familio link are filled where the places dictionary
  says them unambiguously, and left blank where it does not.
- verso-ru: `familio_spravochnik.about_of(data, village, from_year, to_year, years_label)` — the `about` values of a
  mapping (`read_about` is it over a JSON file), for a host that keeps them elsewhere.
- `verso familio-spravochnik --with-unreviewed`. New catalog keys `cli.familio_spravochnik.left_out`,
  `only_unreviewed`, `blank_places`, `not_imported`, `help_with_unreviewed`, `help_no_regenerate`.

### Changed

- `verso familio-spravochnik` reads the village's **records** (the DSL files, or the records export with
  `VERSO_RECORDS`), no `*_familio.csv` from the disk: the workbook no longer depends on the CSVs being fresh.
  A file of `[csv] skip` stays out; a file that does not import is refused, not skipped.
- `verso familio-spravochnik` puts in **only proofread records**: a record held back as `reviewed=False` is
  left out and counted («пропущено невычитанных: N»). `--with-unreviewed` gives the former workbook.
- `verso familio-spravochnik` needs **no template**: without `--template` it writes a workbook the library
  builds — `about`, `location` and the three record sheets, with the template's header rows and columns and
  none of its helper sheets (`INFO`, `spiski`, `Name_M`, `Ends`), dropdowns or formatting. `--template FILE`
  fills Familio's own file as before; `<corpus>/familio/Shablon_MK.xlsx` is no longer read by default.
- The `location` sheet lists every place the rows name: the curated `location.csv` first, as it is, then the
  places it lacks, from the workspace's places. A lookup no longer answers `#N/A` for a place the CSV forgot.
- A value of a record, of `about.json` or of `location.csv` that begins with `=` is written as text, never as
  a formula.
- Two record sets of one parish, year and kind — two дела of a year — both go in; read from the CSVs, the
  second file's CSV had overwritten the first's.
- With `--template` and no curated `location.csv` the template's sample `location` rows are replaced by the
  places the rows name (they were left as they came). The built workbook given no `location` rows lists the
  places by name.
- A cell is written as a number only when it is a plain one — ASCII digits, no leading nought, fifteen digits
  at most: a лист «007», a long run of digits and a digit of another script stay the text they are (the last
  two raised or changed the value). A place name the `location` sheet is asked for is always text.
- A place written with its type («с. X», «село X») gets no type on the `location` sheet: the sheet's formula
  writes «type place».
- The command's `location:` line says how many places are listed and how many of them the curated file gave.
- `--no-regenerate` is accepted and does nothing.

### Removed

- `verso.ru.exporters.familio_spravochnik.read_year_records`; `verso.ru.cli.familio_spravochnik`'s
  `regenerate_year_csvs`, `collect_records`, `default_template`, `TEMPLATE_IN_CORPUS`; the catalog key
  `cli.familio_spravochnik.no_template`.

## 0.1.45 — 2026-11-20

A corpus's output does not move — its Terraform, CSVs, records export and the counts of `facts_findings.tsv` are the
same bytes. What moves is the TEXT of six reports of `verso facts --check` (`name-days`, `wedding-calendar`,
`baptism-lag`, `burial-lag`, `wedding-ages` and the class «inside one entry» of `date-order`): they name the same
records at the same level in new words — the words a record's card says.

### Added

- verso-ru: `verso.ru.facts.signals` — the six checks one record answers alone, asked of ONE record:
  `signals_of(record, record_id=…)` reads a built birth, wedding or death (reviewed or not) and gives its `Signals` —
  each `Signal` a message of the catalog with plain params (`said`), why it is worth a second look (`why`), the lines
  that help the re-reading (`details`), the finding's own confidence, the slot, and `stand_down`, the key of the
  record's `written` that answers it. `signal_of(finding)` is the one translation of a check's finding; `CHECKS`,
  `STAND_DOWN`. `verso.ru.pipeline.signals.signals_on_json(node, header=…, page=…, position=…)` asks the same of one
  record of a records-v1 file, built alone as `lint_record` builds it; a record that cannot be built, or a workspace
  with no names table, leaves the checks `unanswered` and raises nothing. `svyatcy_cached()` is the святцы of the
  current workspace, built once per names lexicon (the rows are the package's; the index is read through the lexicon).
- verso-ru: `verso.ru.facts.checks.dates.within_entry(facts)` — `date-order`'s class «inside one entry» without a
  consolidation, on `verso.ru.facts.identity.self_identity()` (every appearance its own person).
- DSL v1: `birth(lag_note=)`, `death(lag_note=)`, `marriage(age_note=)` — the author's note that a late christening,
  a late burial, the ages at a wedding are RIGHT (re-read on the scan). Each stands its check's findings down for
  the record (`baptism-lag`, `burial-lag`, `wedding-ages`) and nothing else: no retraction, both dates and both ages
  stay believed; never emitted. In the vocabulary (`records-v1.json`), in the interface's schema with `checks = true`
  (`ui.field.lag_note_birth`, `ui.field.lag_note_death`, `ui.field.age_note`). `baptism_lags`, `burial_lags` and
  `wedding_age_findings` now return their findings with the count the notes stood down (`Lags`, `WeddingAges`:
  `.findings`, `.noted`).
- verso-ru: `hosted.toml` rows may name `stand_down`, the key of `written` that stands the code down once the scan
  confirms the source (`hosted.readiness()[code].stand_down`): `source_date_error` for DBD001 and DBD002.

### Changed

- verso-ru: the six reports above are printed by one function, `verso.ru.cli.facts.format_signals`, from the signals
  (`signal_report(check, result)`); `format_name_days`, `format_wedding_calendar`, `format_lags` and
  `format_wedding_ages` are gone. A finding is one line in the signal's words, the helping lines under it, then the
  file, the number and the leaf; why a kind of finding is worth a look is said once, under the report's first line
  and with its level, and so is the field that answers a finding the scan confirms (`cli.facts.stand_down`).

### Deprecated

- verso-ru: the catalog lines those reports printed from — `cli.facts.name_days.{finding,lookalikes,note}`,
  `cli.facts.wedding_calendar.{note,pascha,other_months,other_days}`, `cli.facts.lags.{finding,baptism_note,burial_note}`,
  `cli.facts.wedding_ages.{under_age,gap,note,groom,bride}`, `cli.facts.abbr.{born,christened,died,buried}` — are
  called by nothing; they stay in the catalogs until 0.2.

## 0.1.44 — 2026-11-18

A corpus's output does not move: the list is new, and nothing the DSL produces reads it.

### Added

- verso-ru: `verso.ru.reading.people` — the people of a village's neighbouring years, as a reading vocabulary: the
  proofread (`review == "reviewed"`) records-v1 people of the years ±N around a record's year, never that year,
  never the clergy (`CLERGY`), the nearest pair always in and the next pairs only whole under `MAX_PEOPLE_CHARS`.
  `mentions(docs, places)` reads the documents (`places` maps a place as written to its canonical name), `people_list`
  builds the list, `render` and `people_text` write it. Standard library only, like the rest of `verso.ru.reading`, so
  every caller builds the list with one code.

## 0.1.43 — 2026-11-18

A corpus's output does not move: without `--angle` the scan tools cut what they cut, and nothing the DSL produces
reads them; the statuses are new, and no record names them yet.

### Added

- verso-ru: `verso scans rows|zoom --angle DEG|auto` turn a slanted leaf level before it is read (degrees
  counter-clockwise, within ±45; `auto` measures the lines — `rows` the leaf's, `zoom` the writing inside the
  window). The leaf, `--count` and a zoom's window, measured on the page as it lies, are carried to the turned page
  around their middle; `rows` draws its ruler on the turned page and still writes no window, and `zoom`'s line says
  the turn. verso-core: `verso.core.scans.level` gains `carry`, `slant`, `STRAIGHT` (a slant under 0.1° is none) and
  `MAX_ANGLE`; `verso.ru.scans.cli` gains `add_angle_flag`. New catalog keys `scans.angle.*`.
- verso-ru: the statuses `SOLDIER_LEGAL_WIFE` («законная жена солдата») and `SOLDIER_ZHONKA` («солдатская женка») in
  `verso.ru.dsl.statuses`. Their child, as any soldier's wife's, is a `SOLDIER_SON` / `SOLDIER_DAUGHTER`
  (`child_status_for`).
- The plugin `verso-reading`: the skills `metric-books` and `census` cut a slanted leaf level with `--angle`, and
  their install floors and the plugin README's rise to 0.1.43, the release that brings it.

## 0.1.42 — 2026-11-17

A corpus's output does not move: the reading task changes, and nothing the DSL produces reads it.

### Added

- verso-ru: the reading schema (`verso.ru.reading.task`) lets a model read a relative's relationship. In the groups
  `births`, `marriages` and `deaths` a person gains `relationship` (the records-v1 relationship codes; null for any
  slot but `relative`, and where no code fits). In `births` and `marriages` also `relationship_of`, whose relative it
  is, one closed choice with the party's number in it: `mother`, `godparent 1`…`godparent 4`; `groom`, `bride`,
  `witness 1`…`witness 6`. Null is the child in `births` (or an unsaid party), an unsaid party in `marriages`. New
  public names: `RELATIONSHIPS`, `RELATIONSHIP_OF`, `NUMBERED_PARTIES` (the counts are records-v1's, held by a test) and
  `relationship_of_choices`. The prompts name the fields, so their hash moves: a bench needs re-measuring.

### Changed

- verso-ru: **breaking, the shape of a reading's answer.** A person of `births`, `marriages` and `deaths` no longer
  carries `role` (it was always null outside a census), so that each group stays within Gemini's sixteen nullable
  fields; `census` keeps its `role`.

## 0.1.41 — 2026-11-16

A corpus's output does not move: the scan tools are new, and nothing the DSL produces reads them.

### Added

- verso-core: `verso scans` and `verso.core.scans` (`[scans]`, `[heic]`); verso-ru: `verso.ru.scans` — from
  verso-app, Apache-2.0 by its author. The tools work on the frames of a book already on disk: the core's `strips`,
  `quadrants`, `descreen` (were the reading plugin's scripts; its skills now name `verso scans`) and `jpeg`
  (a directory's HEIC frames as JPEG); verso-ru's `check`, `headers`, `crops`, `spread`, `zoom`, `rows` (verso-app's
  `verso-scans` subcommands of those names, the same files, bytes and output — held by `tests/golden/scans`, captured
  from verso-app on macOS; off macOS, where Pillow's JPEG coder and resampling differ, an image is held to a 32×32
  thumbnail within a tolerance) and `cards` (the 1917 census cards). They read an album's stanza of `scans.toml` and write none:
  the windows stay Verso's. The guide: [the scan tools](docs/scans.md).
  Their public names are what the guide's table lists — each module's `__all__` is exactly that, a subcommand's
  module public in `HELP`, `add_arguments` and `run` (`tests/ru/scans/test_surface.py`).
- `verso.ru.scans.cli.zoom.locate` and `cut` (`Target`): `zoom`'s run in two steps — the page `--folio` names, then
  the window cut from it, enlarged, written and said — so a caller with a window of its own (verso-app's
  `verso-scans zoom --record`, a window remembered in `scans.toml` at the turn it was drawn) hands `cut` that window
  and angle and its output is `zoom`'s. `zoom` itself writes what it wrote.
- `Plugin.scans`: a plugin's subcommands of `verso scans`, as `Plugin.commands` are its commands.
- `frames = "spread"` in an album's stanza is read by `check`, `headers`, `crops` and `spread` too, not only by
  `zoom` and `rows`: a frame named by its left leaf is the two pages it holds, each cut from its half, unless it
  stands up as one page (`verso.ru.scans.album.album_of`, `spread_frames`; `check_album(spreads=)`). `check`
  expects such an album's sides from its first to its last — the recto before its first spread and the verso after
  its last are the neighbouring albums' — and counts «N page(s) on M frame(s)». An album with no such stanza reads
  as before; `tests/golden/scans-spread` holds the six subcommands on an album of spreads.
- A `scans.toml` that is no TOML is refused by every subcommand that reads it, in a line, exit 2
  (`verso.core.scans.stanza.StanzaError`), not a traceback.
- A frame of every suffix the tools open (`IMAGE_SUFFIXES`, HEIC included) is read by its лист when its name carries
  one; `cards` and `strips` take the same suffixes, and `quadrants` and `descreen` stand a frame up by its EXIF tag,
  as the other subcommands do.
- `rows` ends by naming no subcommand of the App's: «check them before a window is cut by them» — the one line of
  `tests/golden/scans` that differs from the capture.

## 0.1.40 — 2026-11-16

A corpus's output does not move: a pin teaches a spelling and changes no answer the lexicon gave, and
`terraform fmt` is run otherwise over a generated tree.

### Added

- `verso names pin | unpin` (`linters.names_layer.new_pin`, `remove_pin`): a row of `patronymics.tsv` written into and taken
  out of the writable layer — a short patronymic read back to its father and modern form, a modern form's short one
  (`--old`), or a form tied to nothing — read first by the layers' linter, whose LEX001, LEX003 and LEX007 refuse it. A pin
  of a form the sum already reads otherwise is written with a warning naming both readings (`names_layer.reading_change`).
  `findings_of(replace=True)` reads a replaced pin against the layers below, as it does a names or forms row.
- LEX003 also at a pin: a father no layer holds as a man's name (`unknown_father`).

### Fixed

- `terraform fmt` formats one file after another in a single thread: over a village's tree of 30 MB it was two thirds
  of the Terraform translation, and `verso stale --tf` paid it twice. `verso generate-tf` and both checks of
  `verso stale` now hand it the tree's files in up to eight groups of about equal bytes, one `terraform fmt` a group,
  at once (`verso.core.targets.geni.fmt.terraform_fmt`); the files formatted are those `terraform fmt DIR` reads, and
  the bytes are the same. A village's translation went from about 14 s to 7, `verso stale --tf` from 23–29 s to 9.

## 0.1.39 — 2026-11-15

A corpus's output does not move: the change is in how often the transliteration's rules are read.

### Fixed

- A word's spelling (`naming.transliteration.spelling`, asked once a name) gathered the layers' rule sources and
  `stat`-ed their files on every call — about a fifth of a village's Terraform translation. The rules summed are now
  kept per workspace (`naming.translit_layers.rules`), their sources' stamps looked at again at most every
  `RECHECK_SECONDS` (1 s, as the names lexicon's), and forgotten at once by a rule written through a source or
  `linters.translit_layer`, a host's source provided or taken back, and another workspace (`translit_layers.reload`).
  The refusal of a `transliteration.toml` left in a corpus of schema 7 is looked at as often.

## 0.1.38 — 2026-11-14

The first release from this repository, imported as one commit. A corpus's output does not move: texts and the
example reworded.

### Changed

- README, CONTRIBUTING and AGENTS.md: installing from a git tag, the names base `verso-ru` ships, the `ru` plugin by
  its record tradition.
- `examples/toy` is a workspace of schema 6: a `names/` layer over the shipped base in place of `names.csv`; with an
  empty layer it takes the base's pre-reform forms (Иоанн, Параскева, Феодор …).
- Tests and docs: archaic single-name ancestors are invented names; neutral wording in comments, docs and tests.

## 0.1.37 — 2026-11-13

A corpus's output does not move: the change is in what `verso translit add|remove` refuses.

### Fixed

- `verso translit add|remove` (`linters.translit_layer`) refuses a rule of the addresses' profile only when the address
  spelling of its word would change: a rule giving what the profile gives — a redundant one, LEX009 — is written or
  taken away over a tree that spells the word (`minted_labels(…, after=)`). With one profile for both roles the refusal
  no longer offers `--profile` of the same profile; it names `[translit] display` (`translit_edit.minted_same`).

## 0.1.36 — 2026-11-13

A corpus's output does not move: docstrings, a guide and tests reworded.

## 0.1.35 — 2026-11-13

A corpus's output does not move: a workspace of schema 6 or older keeps `ru-v1` for both roles and reads its
`transliteration.toml` as before, so every Terraform tree, CSV and records JSON comes out the same byte for byte; only
`verso --help` gains a command. A workspace moves its Geni latin names only by naming `display = "ru-v2"` (schema 7).

### Added

- Transliteration has two roles: `address` (res_names and Terraform addresses) and `display` (Geni's latin names).
  `verso.ru.naming.transliteration`: `address()`, `display()`, `display_name(name)`, `profile_of(role)`;
  `cyrillic_to_latin` stays the address spelling.
- Profiles are data (`TranslitProfile`, `load_profile`, `PROFILES`): a table of letters with word contexts — a word's
  first letter, after ь/ъ, after a hushing consonant, a word's ending — and whole names. `ru-v1` keeps its
  `str.translate` path and its hash. **`ru-v2`** (`naming/data/translit/ru-v2.toml`), frozen by its hash: BGN/PCGN
  without apostrophes — е → e everywhere, -ий/-ый → -y, -ия → -ia after a letter, ё → yo (o after ж ч ш щ), ь/ъ
  dropped and ye/yo/yi/yu/ya after them; the pre-reform letters (ѣ, і, ѳ, ѵ); eight whole names (Alexey, Artyom,
  Yeremey, Yemelyan, Maxim, Pyotr, Semyon, Fyodor). The default profile of a new workspace.
- Workspace schema 7 (`verso.core.workspace`): `[translit] address`, `display` name each role's profile
  (`TranslitRoles`, `Workspace.translit`). Schema 6 and older read as before: `ru-v1` for both, and the corpus's
  `transliteration.toml`; schema 7 refuses that file and names `verso translit migrate`.
- The transliteration's rules are rows of the names layers: `translit.tsv` (profile, word, latin, source, note) beside
  the three tables, summed as the names are — an upper layer's row replaces the lower one, `-` takes it away
  (`verso.ru.naming.translit_layers`: `rules`, `explain`, `sources`, `writable`, `provided` for a host's own source).
- Plugins: `Plugin.display_transliterate` and `plugins.display_transliterator()` (the address one when a plugin gives
  none); Geni's latin names (`targets.geni.profile`) ask it.
- `verso translit show|add|remove|check|migrate` (`verso.ru.linters.translit_layer`): `add` refuses a rule of the
  address profile that would rename a label a generated Terraform tree has minted, and names the display profile
  instead; `remove` writes a `-` row over a lower layer's rule; `migrate` moves `transliteration.toml` into `ru-v1` rows.
- Linters LEX008 (a rule's profile or word missing or unknown), LEX009 (a redundant rule, a removal of nothing),
  LEX010 (latin outside `[A-Za-z' -]`; hard but for `ru-v1`).

## 0.1.34 — 2026-11-13

A corpus's output does not move: dsllint's findings (`--json` and the text), the records JSON and the review ratchet's
prints come out the same byte for byte on every file of the corpus; only how often the same work is done changes.

### Added

- `verso.ru.records.blank` — `BookSpec`, `blank_book`, `book_path`, `BlankError`: an empty metric book (births,
  marriages or deaths) as a records-v1 file, built from the record set's own factory, with no `reviewed` flag and an
  empty `sha256` («no DSL source»); see «A book without a DSL source» in `docs/records-json.md`.
- `verso names add --replace`: replaces the row of a key the writable layer holds already, whole, instead of refusing
  it; the layers under it are not touched (`names_layer.new_entries(…, replace=True)`).
- `BlankError.key` and `.params` (the catalog key and its parameters; `BlankError(key, message)` still works), listed in
  `docs/records-json.md`.
- `blank_book` refuses more: padded or control characters in a path field or the parish, a locality that is empty, `.` or
  `..`, an empty parish (`records.blank.path`, `records.blank.parish`), and defaults the record set does not accept
  (`records.blank.defaults`) — as `BlankError`, no longer a bare `TypeError`.
- `verso names add --replace` on a workspace of schema 5 or older is refused (`cli.names.replace_needs_schema_6`) instead of
  writing a shadowed row; the replaced row is linted against the layers below it, not the row it replaces, and the command
  prints a «replaced» line for it.

### Changed

- dsllint parses a DSL file once for all its checks and walks each node once between them
  (`verso.ru.linters.checks.shared_ast`): each of the 35 checks parsed the file itself, and walked its tree again from
  the root. `shared_ast.parse` keeps the trees of the last texts parsed, `shared_ast.walk` a node's `ast.walk`, and
  `shared_ast.Visitor` is `ast.NodeVisitor` with its handlers looked up once per class and a node's children listed once
  for every visitor. Every finding of one village's 358 files: `--json` 42 s → 9 s, both modes 88 s → 18 s.
- The records' encoder and decoder look the vocabulary up once where they looked it up per field (`written_key_in`,
  `param_of_key_in` beside `param_spec_in`), and `plugins.dsl()` keeps the workspace module it imports. A village's
  decode and re-encode: about 30 % faster.

## 0.1.33 — 2026-11-11

A corpus's output does not move: the change is in the people index's build, which no producer runs.

### Changed

- The people index (`verso.ru.persons.people.PeopleIndex`) builds about three times faster, with every answer the
  same: a name's keys (`match_key` of its written and modern forms) are computed once per distinct pair in a build and
  shared, a person's counts are plain dicts, a life (`verso.ru.persons.lives`) keeps the bounds its questions ask for
  instead of scanning its days for every clue of its name, and the cyclic collector is held off during the build
  (`gc.disable`, let run again when the last build under way ends). On a large synthetic corpus the build fell from 1.1–1.2 s to 0.45 s; on a real corpus, in a process holding its
  records, from 1.1–1.4 s to 0.42 s. `python tests/people_synthetic.py` times it.

## 0.1.32 — 2026-11-11

A corpus's output does not move: the change is in `ui-v1.json`, its build and two labels of the page; no record, records
JSON, translator or CSV byte changes.

### Added

- ui-v1: a field's flag `checks` — a field that only answers the corpus's checks, offered in no «+ поле» of a page and
  shown where it is written. verso-ru marks its seven: «ошибка даты в подлиннике» (`source_date_error`), «имя не по
  святцам — верно» and «венчание в запретный день — верно» (`calendar_note`), «ошибка родства в подлиннике»
  (`source_kin_error`), «ошибка возраста в подлиннике» (`source_age_error`, a burial's and a roll member's), «тёзка
  (возраст чужой)» (`namesake`) and a roll member's «ошибка прошл. возраста» (`previous_age_error`). A page that does
  not read the flag offers them as before.
- ui-v1: a field's flag `auto` — what the plugin sets itself where it can, offered in no «+ поле» and shown where written;
  verso-ru marks «фамилия в книге» (`surname.in_book`), unticked for every surname it derives.
- ui-v1: a person's field may say whom a page's «+» offers it — `offer = {gender, not_in}`: a person of that sex, not one
  standing in those roles; shown, all the same, where written (a hint the build checks: `records.ui.bad_offer`). verso-ru
  offers `maiden_surname.modern` to a woman who is not the child of a birth or a christening: a newborn girl's is derived
  from her parents, a man's is his surname.

### Changed

- `maiden_surname.modern` is labelled «фамилия при рождении» / «birth surname» (it was «девичья фамилия» / «maiden
  surname»): what Geni and Familio keep under it, a word that fits whoever carries it.

## 0.1.31 — 2026-11-10

### Changed

- The review ratchet's prints and the names layers' linter run faster. No output moves: every record's print and label,
  and every finding of `lint_layer`, is what 0.1.30 gives. `record_prints` walks a file once, marking every node that
  holds a record call, and dumps each wrapper's context once for all the records under it — it rebuilt it for each, so
  a record set of N records cost N² (`ast.walk` once a wrapper and a record); LEX005 builds the sum's derivations once
  and asks each pin of the sum's pins without it (`Lexicon.unpinned`, `verso.ru.naming.derived.Unpinned`) rather than
  building a lexicon without each pin. On a large corpus (one machine, wall time): the prints of its
  files 6.8 s → 2.8 s, its `test_every_corpus_file_upgrades` 45.9 s → 37.2 s (the rest is the
  codemod's own libcst), and `lint_layer` of a names layer over the base 16.7 s → 0.1 s.

## 0.1.30 — 2026-11-10

### Changed

- The linters on records JSON and the replay run faster — the path a hosted store runs on every edit, and a corpus's
  tests on every record. No output moves: every finding, every record built and every byte a corpus writes is what
  0.1.29 gives. What changed is what is asked again: a lint call (`lint_records`, `lint_record`, `lint_header`) reads
  what each node wrote once for all its rules (`walk.keeping_written`) and looks at the corpus's `statuses.toml` once,
  as it begins (`statuses.held()` — the next call still sees an edit); a JSON key's factory parameter is a table the
  vocabulary keeps (`Vocabulary.params_of_keys`) rather than a scan per key; the replay asks the workspace's
  vocabulary once a book; `modernize_orthography` keeps its answers. On a large corpus (one machine, wall time) the tests that lint
  every record alone fell from 123 s to 54 s, and those that hold the JSON walk to `dsllint` from 124 s to 92 s (the
  rest is `dsllint` itself).

## 0.1.29 — 2026-11-10

### Fixed

- The святцы's `ALSO_KEPT` holds names, not keys: a `Svyatcy` files them under the lexicon it files the book's names
  under (`Svyatcy.keys`, in place of the module's `name_keys`). 0.1.28 kept the base's key «иулиания», which a layer
  folding Иулиания onto Юлиания never asks, so the people's forms of Юлиания (Ульяна, Улиана, Ульяния, Иулиана) found
  no saint. A corpus's output moves only in `facts-check check=name-days`: those births are read against the book again,
  as before 0.1.28.

## 0.1.28 — 2026-11-09

The names lexicon gets a base of its own and a workspace that needs no table. A corpus of schema ≤ 5 reads as it
did — its `names.csv` compiled into one layer, no base under it —, and its output does not move.

### Added

- **The names base** (`verso.ru.naming.data.base`): 9 667 given names, each row with its source — the 1906
  svyatcy (`trebnik1906:<row>`), Wikidata (`wikidata:Q…`, CC0), the spellings metric books write (`mk`, no record
  in them), a form the rules give (`rule`) or a maintainer's (`editor`). It follows the svyatcy's direction (Иван →
  Иоанн) and their sex for a name they hold; a label outside the Russian alphabet, a patronymic or a surname is left
  out. `tools/names_build/` builds it byte for byte from its inputs (`SOURCES.md` beside it); a check against
  Wiktionary is a comparison only and writes nothing.
- **Workspace schema 6** — `[names] base` (default `"ru"`, or `false`), `layers` (directories above the base,
  lowest first) and `writable` (where `verso names add` writes; the top layer by default). A workspace of schema 6
  without `[names]` reads the base alone. `[names] dir` is schema ≤ 5's and is refused in schema 6
  ([the workspace](docs/workspace.md)).
- **A layer is three TSV files** (`names.tsv`, `forms.tsv`, `patronymics.tsv`, sorted by key; `FilesLayer`). A
  `-` forms or patronymic cell means «no such form» (the rules do not fill it); a names row whose bases are `-`
  removes the lower layers' entry of that key. A layer that derives takes a form it leaves empty from the rules.
- `verso names layer-diff --from-legacy DIR --base ru --oracle FILE --out DIR` — the minimal layer above the base
  that answers every question of an oracle (the recorded answers of the naming functions) as a `names.csv` does.
- `verso names add | remove | check | explain` over the names layers of a workspace of schema 6 ([the workspace](docs/workspace.md#adding-removing-checking-and-explaining-a-name)):
  a name is written to the writable layer after the layers' linter has read it (a hard finding refuses it, LEX005 warns),
  removed — a name only the base holds by a removal row — with a warning when records of the corpus still write it, the layers
  checked (exit 1 on a hard finding), and an answer of each naming function explained by the layer and the entry it came from,
  or by the rule. In a workspace of schema ≤ 5 `add` still writes `names.csv`.
- The layers' linter, `LEX001`–`LEX007`: a key that is not a name (another alphabet, an accent, a space), a key twice,
  a base no layer holds, a base that is itself a variant, a row the sum answers alike without, a base row whose
  source is not one of the base's, two names deriving one form with no pin.
- `verso.ru.naming.layers.provided(directory, source)`: a host hands the library a names layer as a `LayerSource` of its own —
  a server's rows — in place of the directory `[names] layers` names, for the block it works in a workspace; a source
  with an `identity` is kept between workspaces by the registry as a directory is. `IdentifiedSource` (`verso.ru.naming.lexicon`) is the
  typed form of such a source — a `LayerSource` with an `identity` — and its `stamp()` must change with every write, by any process.
- `names_registry.invalidate(identity)`: a host that wrote its own layer drops the lexicon held and the kept lexicons built from that
  layer, and no others (`reload()` drops all of them).

### Changed

- A father in «-ила/-йла» takes «-ович/-овна» (Гаврила → Гаврилович, Самойла → Самойлович), the church name's form.
  The names of the svyatcy whose «-а» is their own — Акила, Арпила, Вавила, Папила, Сила — keep «-ич/-ична» as
  `editor` rows of the base (Сила → Силич); Михаила takes Михаил's forms.
- `derive_old_patronymic` gives the rule's short patronymic for a father the lexicon does not know (Зюзяк →
  Зюзяков), where it gave "". A name it holds — a «no such form» cell, a layer that does not derive, a name of the
  ignore list — keeps its answer.
- A records export names the base's bytes among its inputs: a release that changes only the base makes an older
  export stale.
- The lexicon built from a stack of sources is kept (eight of them, one for a set of sources — an edit makes a new stamp
  and drops the older lexicon —, by each source's identity and stamp): a switch of workspace, or a workspace entered
  again, no longer builds the base's ten thousand names anew (13 ms cold, 0.07 ms from the kept sum). `reload()`
  keeps none: it rebuilds whatever the stamps say (a rewrite of the same size within one tick of a coarse clock shows
  in none).
- `hosted.readiness()` reads `hosted.toml` once; each call still returns a table of its own.
- The church calendar's `ALSO_KEPT` follows the base: `юлиана` is kept with `иулиания` (the key the book files the saint
  under, which the base folds Юлиания onto), not `юлиания`; with the base alone `Ульяна` finds the book. A test holds
  every kept key to the book's keys. A corpus of schema ≤ 5 whose table folds Иулиания onto Юлиания loses that one
  extra key.
- The lexicon trace — `VERSO_LEXICON_TRACE`, `VERSO_LEXICON_TRACE_ROOT`, `names_registry.TRACE_ENV`, `TRACE_ROOT_ENV`,
  `TRACED_KINDS`, `traced_root`, `traced_table`, and `names_csv.read_rows`' refusal under it — is gone: it cut the
  tests' slices of a names table, which the tests no longer need. `names_registry.asked()` stays.

### Fixed

- A name of the ignore list (source `ignore`) in a layer gets no forms from the rules, as it never did from the old tables.
- A name whose one base no layer holds answers as written instead of folding onto a name the lexicon does not know.
- `census_parent_link` (CPL012) no longer fails on a patronymic the lexicon lacks (`ValueError: Cannot canonicalize
  patronymic …`, reported by `dsllint` as a failed linter): such a patronymic says nothing of the father, as in the
  records JSON's CPL012.
- The tests' names slice (`tests/fixtures/workspace/names.csv`, named by the entries below) is gone: the tests read the
  base under a layer of what it lacks.
- `verso names layer-diff` no longer fails with `KeyError: 'genitive'` on an oracle that asks `genitive_from_name` or
  `name_from_genitive` of a name the base answers otherwise.
- `lint_records` refuses a `[names] base` no plugin ships, naming the bases there are, where it read it as a workspace
  with no names.

### Deprecated

- A `names.csv` read as a layer of schema 6 warns (`DeprecationWarning`); it goes in 0.2.

## 0.1.27 — 2026-11-08

A corpus's output does not move: every answer of the naming functions a corpus's producers ask is the same,
and a corpus's byte-for-byte comparison says so.

### Changed

- The names table is read as a lexicon of layers (`verso.ru.naming.lexicon`): each layer holds three tables with a
  unique key — names (sex, name → bases, the form a res_name takes), forms (the exceptions to the rules) and
  patronymics (a form the rules do not tie to a name, an old form of a modern one, a patronymic known without a
  father) —, and an upper layer replaces a lower one's entry of the same key. A `names.csv` with its two ignore lists
  is compiled into one such layer (`verso.ru.naming.legacy`): «the first row wins» is settled there, once, and every
  answer that hung on the order of the rows is written out. The public functions keep their names and signatures.
- The forms the table does not hold — modern and old patronymics, the genitive, a modern patronymic from an old
  one — are derived by one rules module, `verso.ru.naming.forms`, pure and without the table. A father in «-ь» takes
  «-евич/-евна» (Игорь → Игоревич), one in «-ия» takes «-иевич» (Азария → Азариевич).
- `name_from_genitive` answers from the lexicon where the table gave one genitive to several names and the order of
  its rows chose: no corpus asks it.

### Deprecated

- `names_registry.reload()`, `names_registry._names_table_loaded` and `names_registry._find_name_in_table` stay for
  the App and a corpus's tests, and go in 0.2.

## 0.1.26 — 2026-11-07

A corpus's output does not move: only the tests' fixtures change.

### Fixed

- The tests' names slice keeps Сергий's two rows as a real names table holds them («Сергиев» in both old-patronymic
  columns): 0.1.25 took them corrected, which made one of them repeat its neighbour, and a real table keeps them
  as they were.

## 0.1.25 — 2026-11-07

A corpus's output does not move: only the tests' fixtures change.

### Changed

- The tests' names slice (`tests/fixtures/workspace/names.csv`) takes seven rows as a real names table now holds them:
  Анимаиса's genitive is «Анимаисы», Василько's «Василька» (and its old patronymics «Васильков», «Василькова»), the
  patronymics of Аэтий and Гостомысл lose a stray accent and capital, Сергий's old feminine patronymic is «Сергиева»,
  and the two rows that filed Викторий's and Викторин's forms under «Виктор» are gone.

## 0.1.24 — 2026-11-05

A corpus's output does not move: a corpus's byte-for-byte comparison at the bump says so.

### Fixed

- `verso workspace` (and `python -m verso.core.workspace`) no longer warns «'verso.core.workspace' found in sys.modules
  … prior to execution» (0.1.23): the registry imported the module at its top, and runpy ran it as __main__ after. It
  imports it where it asks it again, as before 0.1.23; the plugins' answers stay kept.

## 0.1.23 — 2026-11-05

A corpus's output does not move: the change caches pure functions of a factory and keeps answers that are the same;
a corpus's byte-for-byte comparison at the bump says so.

### Changed

- Rebuilding records from `written` (`replay_file`, `replay_record`) costs about half as much: a factory's signature is
  read once (`factory_params`, `param_names`, `required_params`, `takes_records` are cached — `factory_params` returns a
  tuple now), a record's entity lists are found once rather than once a persona, and `plugins.dsl()` answers a kept DSL
  without building the question. A workspace entered again inside itself from the same verso.toml keeps the plugins'
  answers (it compared by identity, and a host entering its workspace once a book — the hosted server — read the
  entry points and built the DSL anew each time). The first queue of a village on the hosted server: 12 s → 6 s (M1).
  A corpus's output does not move.

## 0.1.22 — 2026-11-04

A corpus's output does not move: a corpus's byte-for-byte comparison of this tree against v0.1.21 is 0 changed, 0 vanished,
0 new — python-dateutil 4.0 included.

### Changed

- verso-ru pins `python-dateutil==4.0.0` (it was 2.9.0.post0), a dependency whose bytes reach the output: see the comparison above.
- The dev tools: `ruff==0.17.3`, `pytest==9.2.0` (`requirements-dev.txt`); a corpus's dev pins follow this tag's.
- verso-core and verso-ru name Python 3.14 alone among their classifiers (3.15 is gone), and CI tests 3.14 alone: the
  hosted server's image runs 3.14, as every venv does. `requires-python` stays `>=3.14`. A corpus's output does not move.

## 0.1.21 — 2026-11-04

A corpus's output does not move: this release adds entry points and a column of `hosted.toml`; no Terraform, CSV,
records JSON, facts report or ratchet fingerprint changes.

### Added

- **`replay_record`: a record rebuilt alone** (`verso.core.records.replay`). A hosted store keeps one record per row and
  rebuilds one per edit. `replay_record(node, header=, page=, position=)` builds a record through its set's own factory,
  given the set's header (the node without its `pages`), the leaf and a `Position` — `ordinal` (0-based place in the set)
  and `members_before` (the roll's running number reached before the двор) — and sets the counters the place gives:
  a list entry's and a card's `index`, a household's `record_number` (a hidden member takes none, a whole number a member
  wrote is kept). It equals the record `replay_file` makes in the book. `position_values(node, position=)` names those
  values as paths in `derived` without building. The vocabulary says which classes hold a place
  (`Vocabulary.positional`: `Positional`, `Numbering`; ru's `POSITIONAL`). `replay_alone` also returns the set built
  around the record. The guide: «A record on its own» in `docs/records-json.md`.
- **`lint_record` and `lint_header`: the checks of one record** (`verso.ru.linters.on_json`). The same rules over a view
  of one record and its set's header (`RecordView`), and over a header alone: the findings of `lint_record` over a
  file's records and of `lint_header` over its sets are those of `lint_records`. `file_in_scope` carries ULC001's one
  fact of the whole file (`places.file_in_scope(headers)`), `run_levels` what RVR001 reads of the rest of a page run:
  RVR001 is refused without it (`on_json.needs_run_levels`), and a change of one record's review level means re-linting
  its page run's records for RVR001 only.
- **`scope` in `hosted.toml`**: every code says where it is answered — `record`, `set` (ZGS003), `file` (ULC001) or
  `source` — read as `hosted.readiness()[code].scope`. Three messages: `on_json.set_scope`, `on_json.needs_file_scope`, `on_json.needs_run_levels`.

## 0.1.20 — 2026-11-01

A corpus's output moves in its records JSON alone (the `records` producer of a corpus's comparison): a record that writes its own
лист inside a `page()`, or its own months or year inside a month section, gains `written.wrapper`. No Terraform,
CSV, facts report or ratchet fingerprint moves.

### Added

- **`written.wrapper`: a wrapper's value beside a record's own** (records v1.x; `SCHEMA_ID` stays `records-v1`,
  `records-v1.json` gains the key). A record writing `page="12"` inside `page("11", …)`, or writing its months
  (or year) inside a `*_month(…)` / `*_month_year(…)` section, kept no trace of the wrapper: its call's value stood
  and the wrapper's was gone, so a reader of the JSON could not say which `page()` or section held it (the App's
  folder admitted both as KNOWN, its R17 and R33). The DSL's wrappers now keep the value they would have set on
  a field the call wrote (`verso.core.written.shadow`, the record's `_wrapper`); the export writes it as
  `written.wrapper`, grouped as `written` is (`{"page": "11"}`, `{"birth": {"month": "march"}, …}`); decode and
  replay keep it on the record and change no value by it; `split_wrapper` reads it and `split_context` leaves it
  out of the call's keys; `record_view` (`context_in_derived`) drops it. Only the leaf of a `page()` and the month
  and year of a section are kept, the innermost wrapper's (`Vocabulary.shadowed` names them; the schema holds
  `written.wrapper` to those keys, never null). Reading is lenient where an editor of the JSON that knows nothing
  of the key left an entry behind: decode and replay drop an entry whose key the call no longer writes — its own
  `page` deleted, an own month unset — or that `written.context` now marks as a wrapper's (a record moved into a
  section); the encoder never writes one.
- **`redundant` in `hosted.toml`.** The 19 codes whose finding is a redundant argument (a written value equal to the
  one the record inherits) — the `derived` codes whose note says «(redundant…», and the positional `BRD002`,
  `BRD004` that fold into one — carry `redundant = true`, read as `hosted.readiness()[code].redundant`
  (`Readiness.redundant`, default False), so a caller no longer searches the note for «(redundant». A test holds
  the field and the notes to one set; a `redundant` on a code that is not `derived` is refused.

### Changed

- **A corpus's `statuses.toml` is an input of its records export.** The index's `inputs` hashed the statuses only
  as `statuses.py`, with the library's code; a corpus holding them as data could change a status's words or sex
  and keep its export. `corpus/statuses.toml` is now an input where the file stands (an index of a corpus without
  it reads as before), resolved in the workspace's `[corpus] dir` (docs/records-json.md, «The index»).
  verso-app 0.5.1's importer resolves every key but `code` and `names/…` under the village, so an import with
  `source_root` from a corpus holding `statuses.toml` reads as stale there; verso-app 0.5.2 resolves it.
- **`corpus_module_name()` is None for a corpus whose statuses are `statuses.toml` alone**: there is no module the
  DSL could import them from, so IMP001 refuses `from <corpus>.statuses import …` there and `verso upgrade-dsl`
  knows none of their names (a v0 file naming one is refused).
- **The statuses of `statuses.toml` register no sex in `Status._gender_registry`.** Their sexes go to
  `Status._data_genders`, replaced whenever the file is read and asked first by `Status.gender_of` (which follows
  the file's stamp while it holds anything), so a constant the file drops gives no sex to a plain-string status of
  its words once the file has changed, and a corpus's constant wins over a library's of the same words and another
  sex — as a corpus's `statuses.py`, imported after the library, always did.
- **An unrecognized name is named as it was checked.** `Person`'s refusal said «Unrecognized first name 'None'
  (original: 'Хщъ')» for a name written in the original alone; it now names the modern form it looked up
  («Unrecognized first name 'Хщ' (original: 'Хщъ')»), and the patronymic's refusal likewise. verso-app's DSL
  backend passes this text through as a refusal: its golden `tests/golden/api_v2/15-edit-refused.json` changes
  from `'None'` to `ValueError: Unrecognized first name 'Васьлиск' (original: 'Васьлискъ')`.

### Deprecated

- The catalog key `statuses.unknown_key` (0.1.19) is no longer called: an unknown key of a constant in
  `statuses.toml` is refused by `corpus_data.check_keys`, with the core's `corpus_data.unknown_key` — the same
  text. The key stays in both catalogs until 0.2, a catalog key being public.

## 0.1.19 — 2026-10-31

### Added

- **A corpus's landlord statuses can be data.** `<[corpus] dir>/statuses.toml` — a table a constant (`text`,
  `gender`), and the alias tables `child_estate_aliases` and `estate_aliases` — is read by `catalog()` without
  executing any Python; with `statuses.py` beside it the workspace is refused (`statuses.both_forms`).
  `verso statuses-toml [--out FILE]` prints the TOML of the module, or writes it to FILE: the migration is
  `--out <corpus dir>/statuses.toml`, then `statuses.py` removed by hand (there is no flag that writes the file
  beside the module and leaves both). `statuses.toml` is read again when its stamp (mtime, size) changes while
  a process runs, as the corpus's other files are, and a TOML text with DEL (U+007F) is written escaped.
- **A record's view from its JSON node.** `verso.ru.dsl.view.node_view(built, node, record_id)` is `record_view`
  for a record that has only its records-v1 node (`written` alone): the same `record`, `consts` read off `written`
  by the catalogs, an empty `opaque` and no `version`.

## 0.1.18 — 2026-10-31

### Changed

- **The checks read an argument written in its place as they read the keyword.** PM001 and PM002 read
  `member()`'s `ref_member` (and `role`, `parent_member`) positionally too, AGE001 and AGE002 a `death()`'s `age`
  and a `marriage()`'s `groom_age`/`bride_age`, MRA001 a marriage's `groom`, `bride` and `relatives`, DRA001,
  DRA002 and DRL001 a death's `deceased` and `relatives`. A positional value was not judged before: the source was
  silent where the records JSON (`lint_records`) found it. Those divergences of 0.1.17 are agreements now
  (`tests/test_linters_on_json_written.py`), and each check's positions are held to its factory's signature.

### Fixed

- **Three redundancy findings no longer name an argument the generator needs.** Each told the author to remove a
  value that `CensusHousehold.__init__` or `Death.__init__` would not give back; `dsllint` and `lint_records` now both
  stay silent there:
  - **CRD004** — a daughter's maiden name (`birth_last_name_modern_orth`) beside a current surname of her own: the
    generator derives no maiden name for a daughter who has a current surname, so hers is the only one.
  - **CRD001-CRD004** — a surname whose source is the member himself, or a member listed after him that derives
    its own, or a chain that leads back to him: the generator makes one pass in member order and would give him
    none. `census_redundancy` now reads the source as `lint_records` already did (`_family_surname`); the two
    findings `dsllint` gave there and the JSON did not are gone.
  - **DRA002** — a relative's residence equal to the deceased's in a death where another relative states a
    different one (DRA001): the household's residence is the FIRST relative's that states one, so the removed
    copy could take the other relative's village.

  Findings only vanish; none is added. A corpus held none of these, so its output and baseline do not
  move (a corpus's comparison against 0.1.17: 0 changed).

## 0.1.17 — 2026-10-31

### Added

- **`lint_records` answers every code that is not the form of the source text.** `verso.ru.linters.on_json`
  was a pilot of two codes (CPL002, ULC001, 0.1.11); it is now a package, a registry of rules by family —
  `census`, `common`, `events`, `names`, `places`, `estates`, `redundancy` — and `on_json.SUPPORTED` lists the
  85 codes it answers: the 42 `written` codes (what one record's calls wrote), the 21 `derived` ones (what the
  factories and the wrappers derive, read off the records `replay_file` rebuilds from `written` alone) and the 26
  `context` ones (the book, the corpus's estates and places, the names tables), less the four positional codes
  folded into their keyword codes. The four `source` codes (SLC001, SLC002, CML001, IMP001) are refused by name
  (`on_json.source_code`), as is a code that is no linter code (`on_json.unsupported`). A finding is the code, variant,
  params and token `dsllint` gives, addressed by the id (rule `r1`) of its record or of its book; its level is
  its code's severity in `hosted.toml` (`refuse` an error, `warn` a warning). `lint_records(data, codes=…,
  workspace=…)` reads the tables of the workspace it is given. The classes of difference between the JSON and the
  source (a positional and a keyword argument are one in `written`, for one) are described in the modules' docstrings and
  in `docs/records-json.md` («Linters on records JSON»). Agreement with `dsllint` is held by the samples oracle
  (`tests/test_linters_on_json_samples.py`, over every code of `SUPPORTED`) and, in a corpus, by a test over the
  corpus.
- **`lint_records` checks its input and keeps what a refusal could answer.** With a non-empty `codes`, before any
  rule, anything but a mapping of schema `records-v1` with a list of documents (and a header vocabulary no newer
  than the plugin's) is a `FormatError`, as `replay_file` refuses it — `{}`, a list, a v0 export, for a code
  that reads no replay too; `codes` as a `str` is a `TypeError`. A file that cannot be replayed (no wrapper
  context, a record no factory rebuilds, a names table that lacks a name the file writes) still refuses with
  `Unsupported`, which now carries `findings` — those of every requested rule that reads no replay, leveled as
  usual — and `unanswered`, the sorted codes that went unanswered. Calls are not thread-safe (the workspace is
  a process-global stack): serialise them or run one per process. Public names of `on_json`: `lint_records`,
  `SUPPORTED`, `RULES`, `Finding`, `FileView`, `Rule`, `Unsupported`, `names_table_present`, `estates_present`.
- **A code that needs the names table warns without one (H7); a code that needs the estates, without them.**
  In a workspace with no `names.csv`, the findings of a code whose `needs` in `hosted.toml` holds `names`
  are warnings, never a raise, and a rule that needs the replay (which builds its persons from the table)
  finds nothing more. The same for a code that needs `estates` in a workspace with no `estates.toml`.
  `names_table_present()` and `estates_present()` ask. `needs = ["names"]` is now on the 19 codes
  of the other classes that read a name or replay the file, not only on the `context` ones.
- **`forms` and `as`: the positional fold has one home, `hosted.toml`.** BRD002 folds into BRD001, BRD004
  into BRD003, CRD003 into CRD002, CRD006 into CRD005 (`as`), and `forms` gives, per code, the variants of the
  source that the JSON speaks as the keyword's (`said`, `read`, `rename`, `unquote`; DRA002's
  `redundant_positional` is its `redundant`). `hosted.Form`, `hosted.Readiness.as_code` and `.forms`, and
  `hosted.fold(code, variant, params)` apply them; `lint_records` and the oracles read the same table. A
  folded code asked of `lint_records` answers its `as` code's findings, spoken as that code.

Internals of the walk, not API (`on_json.walk`): `status_constant` / `status_name` (the constants of the
workspace's catalogs that spell a status the JSON holds as `{text, gender}`, and the one name the rules give it —
the one that sorts last, as the checks' tables are built), `NoReplay` (raised when the file cannot be replayed for
want of a names table; `lint_records` answers what the rule found before) and `ReplayRefused` (the replay's refusal,
which `lint_records` turns into the `Unsupported` that carries the answered findings).

### Changed

- **The checks' tables, patterns and helpers the rules on JSON share are public.** Renames only, with no
  change of behaviour: across `linters/checks/` the module-level names a rule on JSON imports lose their
  leading underscore (`CIVIL_LIKELY_FROM`, `OLD_ESTATE`, `NAME_KWARGS`, `FULL_SUFFIXES`, `is_full_form`,
  `as_peasant`, `estates_compatible`, `landlord_expected`, `Expected`, `Lives`, `relative_label`, the role
  sets of the census checks and the like). A corpus's comparison holds the output of `dsllint` to the byte.
- **One extraction in `census_redundancy`: `patronymic_tier`.** The nested `_tier` closure of the CRD
  check moves, unchanged, to module level as `patronymic_tier(explicit, gen_orig, gen_modern)`, which the check
  and the rule on JSON both call. The same findings.

## 0.1.16 — 2026-10-29

### Added

- **Records v1.x: the `#` notes of a DSL file on its nodes.** The export (`verso export-records`) puts each
  note of a DSL file under `note` — a list of `{"text", "anchor"}`, the text Markdown — on the node it is
  about: a `file` note on the file node, a `record`, `argument` or `field` note on its record's node
  (`anchor.arg` naming the argument as the JSON does, below), a `range` on the first record of the run (`anchor.end`
  its last), and a note nobody bound on the file node as `{"to": "manual"}`. The plugin reads the notes
  (`Plugin.notes` → `SourceNotes`; ru: `verso.ru.dsl.notes.read_notes`), the core places them
  (`verso.core.records.notes`) and holds the plugin's record ordinals to its own records: a file whose
  record count, or the number of a record at some place, is not the export's binds no note to a record —
  each goes on the file as `manual` (`Exported.unbound` names the file and why). Like `key`, `note` is a
  property of the stored node: `decode_file` checks it and `replay_file` ignores it, no part of the graph;
  the encoder never writes it, so the review page's view of a record and `ui-v1.json` are unchanged.
  Additive: `SCHEMA_ID` stays `records-v1`; the JSON Schema gains the optional property on the file and
  record nodes. A plugin without the hook exports no notes.
- **Records v1.x: the vocabulary and the default language in the file header.** A records file may carry
  `vocabulary` (`{"plugin": "ru", "version": 1}`: the plugin whose vocabulary the records are written in and
  that vocabulary's version) and `lang` (the book's language by default, BCP 47: `"ru-Cyrl"`). The core asks
  the registry — `Plugin.vocabulary: tuple[str, int] | None` and `Plugin.default_lang: str | None`
  (verso-ru declares `VOCABULARY_VERSION = 1`, `DEFAULT_LANG = "ru-Cyrl"`) — and names neither itself: a core
  without such a plugin writes neither key. An old file without them reads as before; `decode` refuses a file
  whose vocabulary version is newer than its enabled plugin reads, naming plugin and version, and `replay_file`
  refuses it alike; the graph does not read them. Additive: `SCHEMA_ID` stays `records-v1`, the JSON Schema gains the two optional
  properties, the review page's view of a record is unchanged.
- **Records v1.x: an optional immutable `key` on a record.** A record node may carry `key` (a non-empty
  string without `/`), the record's own key that outlives a corrected number or sex. It is a property of the
  stored node: the DSL never writes one (the export from the DSL has none), decode and replay ignore it (it
  is no part of the graph) and ids (rule `r1`) do not read it. Code that rebuilds a node from objects does
  not carry it — only the folder backend, which sets it on first load, may do that and must copy
  `key` from the node it replaces. `check_keys(doc)` (`verso.core.records.schema`) names the paths of two
  records sharing a key; `decode` refuses a malformed one. Additive: `SCHEMA_ID` stays `records-v1`, the JSON
  Schema gains the optional property, the review page's view of a record (built from the object) is unchanged.
- **Records v1.x: an external-source card writes its verb.** A card from `criminal_record`, `wwi_record` or
  `wwii_record` carries `written.verb` (`"criminal_record"` …), because the three take the same keys and
  `written` alone cannot say which was called. `Vocabulary.verbs` (verso-ru's `VERBS`) names a class's verbs;
  replay builds the card with the named factory. Additive: `SCHEMA_ID` stays `records-v1`, an export without
  `verb` still reads and replays when its keys fit one factory (else `ReplayGap`, as before), and no
  generated byte of the corpus moves — only the records export gains the key (and the review page's
  `record_view` of a card, which also carries `written.verb`; harmless to App 0.4.3).
- **Records v1.x: what a wrapper set lives in `written`.** A section's month and year
  (`birth_month_year()` and its kin), a `page()`'s provenance and flag, a `book()`'s name — the
  vocabulary's `context` — stand in the record's `written` under the attribute's own key (`birth.month`,
  `year`, `book`, `reviewed` …), and `written.context` lists the keys a wrapper set rather than the call;
  `derived` no longer holds them. A value the call wrote itself stays the call's (no marker): `birth(…,
  reviewed=False)` keeps its flag in `_written`. `split_context()` (`verso.core.records.fields`) splits the
  two; replay hands the factory the call's keys and sets the wrappers' values on the record it built, so
  `replay_file(…, context=False)` rebuilds the DSL's graph from `written` alone. Additive: `SCHEMA_ID` stays
  `records-v1`; an export of before (the values in `derived`, no marker) reads and replays as before
  (`context=True`). A consumer that edits a wrapper-set field edits it where the wrapper or the set holds it: the marker's
  entry stays. Only a key that a factory takes as a parameter can move to the call's side (drop it from
  `written.context`); a key no factory takes would be refused by decode and replay (`no_factory`,
  `param_spec`). Those are `book` and `inventory` on every metric kind; `archive` and `fund` on a marriage
  and a death; `church` on a death; `birth.month` and `baptism.year` on a christening; `case` on a
  census household. The review
  page's record (`verso.ru.dsl.view.record_view`) keeps v1.0's shape: `context_in_derived()`
  (`verso.core.records.encode`) moves those values back into `derived`, so the App reads `written` as the call's
  alone, as before; the JSON linters (`verso.ru.linters.on_json`) read the call's keys only.
- **Records v1.x: compatibility note.** A consumer validating against the closed `records-v1.json` of
  0.1.15 or earlier rejects the files this release writes when they carry `note`, `key`, `vocabulary`,
  `lang` or `written.context`, and every external-source card node, since it carries `verb`
  («'verb' was unexpected»); it takes the schema of this release. Old exports still read and replay
  (`docs/records-json.md`, «Compatibility and reading an old export»).
- **Records v1.x: `anchor.arg` names what the JSON names.** On the exported `note` of a record, `argument` and
  `field` anchors carry a person's persona slot as its id spells it (`godparent1`, `member3`) or the key of the
  argument in the node's `written` (`birth.day`), never the DSL's parameter name; an argument the node has no
  such name for makes the note the record's. A `range` keeps the wrapper's name.
- **The `#` notes of a DSL file, each with an anchor** (`verso.ru.dsl.notes.extract_notes`, internal — the
  facade is unchanged). A pure function of the file's text (`tokenize` and `ast`; the file is never run): every
  block of whole `#` lines (a blank line ends one) and every `#` at the end of a line, as `{text, anchor, lines}`.
  The anchor is `file` (outside the sets, above a set's first wrapper, beside a set's own arguments, any block
  not right above a record), `record` (the block on the line above a record's call, in its column and wrapper),
  `argument` (a block inside the call: the argument below, `member3` / `relative2` for a census person), `field` (a `#`
  ending an argument's line), or `range` — a group heading («№ 970–971», «(970–971)», or a range ending on the
  run's last number, within the record set of its first record; never «лл. 12–13») or a block above a later `page()` / `*_month()` or a `book()`, its
  `arg` the wrapper's name. A record is its place among the file's record calls in source order — the records
  export's order (`verso.core.records.ids.walk`); where the text cannot promise that (a record call outside a
  set's call, in a loop, comprehension or `def`, a factory under another name) every note is `manual` rather
  than bound to a wrong record, as is a trailing `#` on a line two records' calls share. Commented-out code (a block that parses and calls a function by an ASCII name, or imports or defines; prose that merely
  parses, «Восприемник: Петровъ», is a note), tool directives, a BOM, `#!` and the coding cookie are no
  notes; the text keeps its Markdown (only `# ` is taken off). The records export places them (above).

## 0.1.15 — 2026-10-28

### Changed

- **Counted nouns agree with their number**, in English («1 birth», «2 births») and in Russian («1 запись»,
  «2 записи», «5 записей»; «2 сословия в 2 записях» where it said «2 сословий»): a message that counts one
  thing is a table of plural forms on its `count`, one that counts two takes each as a phrase of its own
  (`counted.*` of verso-ru's catalogs). The facts checks' heads and spans, `export-records`, `svyatcy`,
  `echz`, `review-ratchet`, `estate-conflicts` and `facts-why`. A linter's message is left as it is: its
  params are its baseline key.
- **`claim-check` names a record's kind in the interface's language** — the English report said «смерть
  1890 № 5».
- **Plan hints run as printed**: `terraform show -json .plan > _plan.json` worked from no folder (`.plan`
  lies in `<village>/terraform/geni/`, `_plan.json` is read from `<village>/`). The detector, `verify-plan`,
  `merge-plan`, `moved-blocks`, `triage-unions` and the sweep's draft now print
  `terraform -chdir=<village>/terraform/geni show -json .plan > <village>/_plan.json`, and `merge-plan`
  without a plan says how to save one (`plan -refresh=false -out=.plan-fast`, where it said
  `terraform plan -refresh=false`, which saves nothing). `consolidation.plan` gives both lines
  (`plan_command`, `export_command`). The sweep's draft comments move.
- **A village or a path is quoted for a shell** in the hints of a stale records export
  (`verso export-records --village 'Две Тестовки'`), of a DSL v0 file and IMP001 (`verso upgrade-dsl`)
  and of `find-person` (`verso all-persons`), as `facts-snapshot`'s already was. IMP001's `path` param is
  the quoted path.
- The consolidation guide's section numbers that 0.1.13 left behind («§5», «§7», «§8», «§11.x» in `drift`,
  `tree-conflicts` and `merge-plan`) are gone; a test keeps shipped code free of them.

## 0.1.14 — 2026-10-28

### Added

- **CPL012** (advisory): a census member's written patronymic that the linked father's name cannot give —
  `parent_member=`, else a SON's or DAUGHTER's `ref_member=`. Only a contradiction: the names agree by the keys
  `father-claims` compares with, now `verso.ru.naming.fathers` for both, so a spelling the names table folds or a
  stem it lacks is silent; a mother as the reference and a `patr_old` that agrees stand it down. A corpus baselines
  what it keeps (`dsllint --update-baseline`).

### Changed

- **The review page labels the `status` field «звание» in Russian**, the word of the metric book's own column
  («Званіе, имя, отчество и фамилія…»), where it said «статус» (`ui.field.status`). The DSL's `status=`, the
  records JSON's field and every generated byte stay as they were.
- Hints that would not run as written now do: the baseline-v1 refusal and a baseline's header say
  `verso dsllint --baseline FILE --update-baseline --villages` (were `verso dsllint --update-baseline`,
  which asks for both); the keeper-pin refusal and `tree-conflicts --write` say that `verso verify-plan`
  reads a fresh plan exported to the village's `_plan.json`.
- `merge-plan`'s apply step is gated again: it printed a bare `terraform plan` / `terraform apply`, which
  typed from the workspace root reach no village's module and skip `verify-plan`; it prints the plan saved
  and exported in the village's module, `verso verify-plan --village …` and `terraform apply .plan`.
- `facts-snapshot` quotes a village of two words for a shell, in its hint and in the header of
  `facts_findings.tsv` (`--village 'Две Тестовки'`): the header of such a village's snapshot moves.
- Texts the label removal of 0.1.13 left broken are mended: `name-variants`' description (a line that
  began «. Read-only»), `find-person`'s hint that named one command twice, a double space in the
  keeper-pin refusal.

## 0.1.13 — 2026-10-28

### Changed

- **Messages name the library's commands, not a corpus's Makefile**: a hint that said `make tf-generate
  village=X`, `make review-ratchet-prune`, `make facts-snapshot`, `make db`, `make export-records`,
  `make tf-consolidate-verify` … says `verso generate-tf --village X`, `verso review-ratchet --prune`,
  `verso facts-snapshot`, `verso all-persons`, `verso export-records`, `verso verify-plan`; a terraform step
  says the `terraform` command; «make bootstrap» says «reinstall the environment's packages». In Russian too, so
  under `locale = "ru"` these lines read otherwise than in 0.1.12: `stale`'s and `moved-blocks`' regeneration
  hints, the review ratchet's «the list lags behind», `merge-plan`'s plan and apply lines, the facts
  snapshot's header (`facts_findings.tsv` — regenerate it), `find-person`'s village.db hints, the plugins'
  refusals, the records export's stale hint and the lexicon trace's refusal.
- The consolidation channels' «a SIGNAL, not a verdict» lines (`reconcile`, `union-duplicates`,
  `split-couples`) no longer point at a section of a corpus's guide.
- The labels of the plan that split the library out are gone from the code, the tests, the tools and the docs: a label that
  dated a change names the release, one that gave a reason gives it. `tests/repo/test_public_texts.py` holds
  that no label, no pointer into a corpus's guides and no Makefile target in the shipped code comes back.

## 0.1.12 — 2026-10-27

### Changed

- **verso-ru speaks through its catalogs alone**: the commands' errors and help, the facts reports, the
  consolidation channels' reports and the reasons their guards give, the importers' refusals, the linters'
  own messages, `dsl-surface`, `upgrade-dsl`, `stale-notes` and the archives' client — 417 keys added to
  `verso.ru`'s catalogs, the Russian moved verbatim, so under `locale = "ru"` every command says what it said.
  Its interface ratchet (`tests/ui_text.tsv`) is at zero: what Cyrillic is left in the code is the sources'
  own — the words a record is matched against, the sheets' columns, what a command writes into a corpus's
  files — declared in `tests/ui_content.toml` or marked `# i18n: content`. Two tests hold it: the linters
  find the same under English, and no message is told by its text.
- A list neighbour's kinship (`verso.ru.facts.checks.neighbours`: `SPOUSE`, `PARENT`, `CHILD`) is a code
  now — `spouse`, `parent`, `child` — worded by the report; `reconcile --json` writes the code.
- `verso.ru.facts.model`'s text — a date's, a citation's, `why()` — is what `facts.jsonl` writes, and stays
  Russian under any interface language.

## 0.1.11 — 2026-10-27

### Added

- **Records rebuilt from `written` alone** (L10, part 1): `verso.core.records.replay.replay_file(data)` builds a
  records-v1 file's record sets by calling the DSL's own factories with what each node wrote, bottom up — no
  source read, nothing `exec`'d — so every value a constructor or a set's factory derives is derived again;
  `decode_file` keeps taking them from `derived`. What a wrapper sets and no call writes (a section's month,
  a sheet's provenance, a book's name) v1 keeps in `derived` alone: the vocabulary names those attributes
  (`Vocabulary.context`, the plugin ru's `CONTEXT`), and replay reads them, or nothing with `context=False`.
  A node that fits no factory, or several, raises `ReplayGap` (`records.replay.no_factory`,
  `records.replay.ambiguous_factory`; a list the chosen factory has no place for, `records.replay.no_list`): a
  card's three verbs (`criminal_record`, `wwi_record`, `wwii_record`) take overlapping keys, and v1 does not
  write which one built it. A node the schema would refuse is a `FormatError` (`records.replay.malformed`). `ClassSpec.factory_for(keys)` and `factories_for(keys)` name the factory. Nothing
  reads replay yet: the output of every command is the same as 0.1.10's.
- **The linters' readiness for records JSON** (L10, part 2): `verso.ru.linters.hosted.readiness()` reads
  `hosted.toml`, a row for each of the 92 codes — its class (`written` 42, `derived` 21 — among them the 19
  redundant-kwarg codes, a written value equal to the one it inherits —, `context` 25, `source` 4: what it needs
  once there is no DSL source), its severity, what a `context` code needs (the
  names tables, the places, the estates, the book) and a line of what it reads. `verso.ru.linters.on_json.
  lint_records(data, codes=…)` lints a records-v1 file node as `dsllint` lints its source — the same codes
  and params, a finding addressed by its record's id — for the pilot, CPL002 and ULC001; any other code is
  refused by name (`on_json.unsupported`). The count can differ where a `person()` is bound once and used in
  several records (one call there, one persona per record here).

## 0.1.10 — 2026-10-27

### Fixed

- The tests of a civil registry book (0.1.9) used a surname that a corpus's books hold. A corpus's
  public-tree scan refused the release, so the surname is now an invented one. Only tests change: the
  output of every command is the same as 0.1.9's.

## 0.1.9 — 2026-10-27

### Added

- **A book of the civil registry:** `birth_records(…, civil=True)`, and `death_records`, `marriage_records`
  alike (`DSL_API` stays 1: a new keyword with a default). A ZAGS book records the same events with the
  same people; its second date is the registration. With the flag the translator emits no baptism or burial
  event from it, titles the documents «Книга ЗАГС …» and the about sections «ЗАГС …», and prints «Дата
  регистрации» (only for a day written) where a parish book prints «Дата крещения» / «Дата венчания»; the
  Familio CSVs leave the christening and burial columns empty and write «зарегистрировано Д.М.Г» into the
  comment (the burial's «пометки»); the facts layer asserts no `BaptizedOn` or `BuriedOn`, and the sweep
  reads no burial. Each record carries the flag as `civil`.
- records-v1: `civil` on births, marriages, deaths and their record sets (default `false`, so a parish
  book's JSON is unchanged); ui-v1: a book flag `civil` (`ui.book.civil`) of the three books, hidden on
  their records.
- **Linters for a civil registry book** — `civil_register` (hard: ZGS001 a godparent, surety, clergy or
  `christening()` in a civil book; ZGS002 a civil birth registered before it was born) and
  `civil_register_advisory` (ZGS003 a book of 1918 on with no church and no `civil=True`; ZGS004 an estate
  of the old order in a civil book; ZGS005 a name in the old orthography in a civil book). `civil=True`
  before 1917 is no finding: the Old Believers' police books (1874) and the Kingdom of Poland's acts are
  civil registrations too. DBD001 says «registration … precedes death» in a civil book
  (`DBD001.registration_precedes`).

Without `civil=True` in a corpus the output of every command is unchanged. dsllint is not: a corpus's
churchless books of 1918 on are ZGS003 (advisory) until they say `civil=True`; the hard checks fire only
inside a civil book.

## 0.1.8 — 2026-10-26

### Fixed

- `stale-notes` hid a note that writes the old reading as «already corrected» when the part of the name the
  proofread kept stood in it: «Фома Фомичъ Опискинъ» → «… Ростаневъ» took the note's own «Фома Фомичъ»
  for the new reading beside the old. Only a pair the new name writes and the old did not counts.
- A surname added to a person is written as its file writes surnames: by `last_name_orig=` in a file that
  names them more often than it writes them third in place, where it always took the next positional
  place; a person created in such a file names its surname too.

The output of every command is unchanged.

## 0.1.7 — 2026-10-26

### Added

- `ui-v1`: a record's own field may name its one-click adder, `quick`, as a slot does — the label of the
  button a page offers while the record neither writes the field nor takes it from its book's defaults.
  The ru plugin's burial offers «+ причина смерти» (`ui.quick.cause_of_death`). A person's, an item's or a
  book's field naming one is refused (`records.ui.quick_not_here`). The key is optional: a page that does
  not read it draws what it drew.

The output of every command is unchanged.

## 0.1.6 — 2026-10-26

### Fixed

- An age a page's edit sets to a whole number of years — «4», «5 лет» — is written as the integer AGE001
  asks for (`age=4`), where it was written as text and the edit was rolled back on the new finding. The
  rule is one, `verso.ru.ages.whole_years`, which AGE001 reads too; «4 мес», «полгода» and a compound age
  stay text, and a roll's ages, which AGE001 does not read, are written as typed.

The output of every command is unchanged.

## 0.1.5 — 2026-10-26

### Fixed

- `verso.ru.dsl.view.value_at` answers None for a path that names no item — a slot or a group without its
  number, or with a word in its place — as for a slot nobody fills, where it raised.
- `verso.core.i18n.categories` looks a pack's language up once, not for each of the 200 numbers it asks.
- A plugin's hints cannot rename the package its labels are keys of: the declared package wins over a
  `package` written in `ui-hints.toml`.
- `ui-v1.json` is read once per schema package, as the workspace's vocabulary names it, where
  `verso.ru.dsl.paths` kept the first one a process met and `view.value_at` read it on every call.
- Two `CallView`s that differ only in `splat` are not equal; `paths`' unreachable `number` type is gone.

The output of every command is unchanged.

## 0.1.4 — 2026-10-25

### Added

- `verso ui-schema` (`--check | --write`), the command of `verso.core.records.ui`, as `records-schema` is of
  the records JSON's schema: every module of the core that runs as a program is a command.

The output of every command is unchanged; `verso --help` lists the new one.

## 0.1.3 — 2026-10-25

### Added

- `ui-v1.json`, the review page's schema, built from the vocabulary and the plugin's hints
  (`verso.core.records.ui`, `Plugin.ui`, `plugins.ui()`); verso-ru's hints as data
  (`verso/ru/records/ui-hints.toml`) and their labels, `ui.*`, in both languages. A field's place
  in a person's row is a flag of the hints: `column` (the people's table), `line` (shown on every
  person), `suggest` (suggested as typed).
- `verso.ru.dsl.paths`: an edit addressed by the records' own names (`birth.day`,
  `godparent/2/given.original`, `members/3/age`) and a typed value, turned into the edits
  `source.apply` writes (`translate`, `path_of`, `opaque`, and `field_of` — the schema's field at a path,
  what its value is typed by); a refusal is a `PathError` with its key (`paths.*`). `source` moves an item
  of `relatives=[…]` (`#k`) as it moves a member.
- `verso.ru.dsl.view`: one record as the review page reads it — the export's record
  (`verso.core.records.encode.encode_record`), the constants its source names, the paths no schema
  can edit, its version — and `value_at`, a path's value.

### Changed

- The first read of a catalog (`verso.core.i18n`) is under a lock: threads asking at once read it once.
- `verso.core.i18n.use()` keeps its language per context (a `ContextVar`): two threads, or two tasks,
  each in a `use()` of their own speak their own.
- A refusal of `verso.ru.dsl.source` (`EditError`, `Stale`) carries its message's `key` and `params`
  (`source.*` of verso.ru's catalogs) and is said through the catalog; the Russian text is the one it
  said before.

### Fixed

- `relatives=[…]` keeps each note with its person: a move is refused when the last relative carries a
  note after its trailing comma (libcst keeps it before `]`, where a move would hand it to whoever comes
  last), and a relative added after it leaves the note on its line; an added relative no longer copies
  the comment line of the list's first separator.
- `ui-v1`'s build refuses a rule naming a path, a group or an event the kind lacks
  (`records.ui.unknown_path`), as it refuses a field: the page writes by the rules.
- `verso.core.pipeline.load.import_problem` ran its child with the caller's environment, and one that
  forces colour (`FORCE_COLOR`, as a desktop app may set it) put escape codes in the error's text; the
  child runs with colour off.

The output of every command is unchanged.

## 0.1.2 — 2026-10-24

### Fixed

- An invented surname in the tests (the patronymic-form tests and two frozen linter samples) came to
  be written by a real corpus; it now spells another invented one of the same length, so a corpus's
  public-tree scan finds nothing in the library.

The output of every command is unchanged.

## 0.1.1 — 2026-10-23

### Added

- `py.typed` (PEP 561) in verso-core and verso-ru: a strict type checker reads the installed library's
  annotations instead of asking for stubs.

### Fixed

- `verso.ru.dsl.describe` re-exports `RECORD_FUNCS` explicitly, as a typed package must for a name it
  hands on.
- A frozen linter sample spelled a name a real names table may come to hold; it now spells an
  invented one, so the sample's finding does not depend on whose table the tests run on.

The output of every command is unchanged.

## 0.1.0 — 2026-10-22

### Added

- The DSL's facade v1 (`verso.ru.dsl`, `DSL_API = 1`) for metric books, revision lists,
  confession lists, name lists and external-source cards, with its catalogs of statuses, causes of
  death and marital statuses.
- The workspace (`verso.toml`, `village.toml`, the corpus's data files) and the plugin registry
  (`verso.plugins` entry points); the plugin `ru`.
- The `verso` command: generating Geni's Terraform and Familio's, CSVs, the records JSON (v1:
  neutral field names — events with dates, names `{original, modern}`; ids by rule `r1`), the timeline; the DSL linters (`verso dsllint`); the facts layer and the
  consolidation checks; the review ratchet.

### Notes

- Python 3.14 and 3.15.
