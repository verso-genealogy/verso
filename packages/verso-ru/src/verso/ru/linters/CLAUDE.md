# DSL linter rules — what each check exists for

`packages/verso-ru/src/verso/ru/linters/checks/` holds the DSL linters; `packages/verso-ru/src/verso/ru/linters/dsllint.py` is the unified
wrapper that runs them all in one process with `--json` output (the repo-root `dsllint.py`
delegates to it, for IDE extensions).

The rules (in `guide/`, by subject; the index below) are **not** derivable from the check source — they record
why each one fires and what the generator does downstream if you ignore it.

## A finding is its code, its params and its token

Every check answers through `verso.ru.linters.issue`: `issue(CODE, variant, line, level=…,
token=…, col=…, end_col=…, fix=…, **params)`, or `says(CODE, variant, token=…, **params)` spread
into a dict. Its text is the catalog's `CODE.variant` (`packages/verso-ru/src/verso/ru/locales/ru.toml`
and `en.toml`),
put together when it is read; the message is a `Text`, a `str` to every reader that compares
text, carrying `code`, `variant`, `params`, `token`.

- **params** hold what the DSL wrote (a name, a status, a place, a kwarg, a member's number), never
  a word of a language. A part said in words of its own («член двора 3 (Иван)», «умер») is a
  message itself (`t()`), and a role is named by its id and rendered from the catalog's forms
  (`status_words.role_word`/`who` → `forms.role.<id>.<case>`: `nom`, `gen`, `dat` and their
  capitals in Russian, `nom` alone in English). In `--json` a nested message is `{key, params}`.
- **A param that is an id said as a word** — a role, a slot, a book, a month, a list of hosts — is a
  `Said` (`linters/words.py`): the id as a `str`, which is what `--json` and the baseline key read, and
  the catalog's word in the text (`words.census_role`, `role`, `expected`, `slot`, `book`, `month`,
  `either`). Never interpolate such an id into a Russian template bare: it printed «статус son»,
  «погребение 8 MAY», «'a' or 'b'». A
  nested message instead would move the param, and with it every baselined finding's key.
- **token** is what the finding is about — the word a reader points at: VS Code and IntelliJ
  narrow the highlight by it (after `col`/`end_col` and `fix`, before the message's quotes), and
  Verso's offers answer a refusal by it. Give one wherever the finding is about a word of the line.
- **codes**: `linters/codes.py` — `LINTER_CODES`, every code each linter owns (`python -m tools.reference`
  documents them), and `PREFIX`, how the text opens (`[CPL002] `, `ESC001 `, none); a code-less
  finding is a defect (the baseline never holds one).
- **A new message**: its key in both catalogs — the Russian as the rule's author writes it, the
  English written anew, never a transliteration. `i18n.problems` (in the tests) refuses a key no
  code calls, a call no key answers, and a parameter one language lacks.
- **The Russian text is pinned byte for byte**: the samples under `tests/data/linter_samples/` and
  `tests/data/linter_messages_before.json` (`test_message_is_todays_text`) — the findings as they read before
  the catalogs. A deliberate rewording updates the snapshot in the same commit.
- **The baseline** (`baseline.py`, v2) keys a finding by file, code, params and occurrence, never
  its message.

## One tree a file, read-only

A check takes its tree from `checks/shared_ast.py`, never from `ast` itself: `shared_ast.parse(src)` for
`ast.parse`, `shared_ast.walk(node)` for `ast.walk`, `shared_ast.Visitor` for `ast.NodeVisitor` (whose `visit` it
does not override). The thirty-six registered checks then parse a file once and walk each node once between them,
where each parsed it and walked it again on its own — 36 parses a file, 24 million steps of `ast.walk` on one
village's files. The tree is every check's: **no check changes a node**, or the next check reads the change.

## The index: every check, and where its rules are

The rules of each check are in `guide/`, beside this file, by subject:

- [`guide/records.md`](guide/records.md) — what every kind of record shares: ages, days, retractions, ids, the reviewed flag, places, one line a call, the facade's imports
- [`guide/parish-books.md`](guide/parish-books.md) — a parish book's births, marriages and deaths: parents, the dead and their kin, sureties, relatives
- [`guide/civil.md`](guide/civil.md) — the civil registry's acts
- [`guide/censuses.md`](guide/censuses.md) — revision lists and censuses: households and their members
- [`guide/statuses-and-names.md`](guide/statuses-and-names.md) — statuses and names: what a status repeats or names, the old orthography, a soldier's status, a name's gender
- [`guide/outside-the-dsl.md`](guide/outside-the-dsl.md) — the two linters that read no DSL: names.csv, the source

Every check `LINTER_CODES` names has its row here, with all its codes (`tests/repo/test_linters_guide.py` holds the
table to the code and to the sections). A section may speak of fewer codes than its row; a check with no section of its
own points to «Other checks» below, and a check the guide names nowhere has a dash. `docs/reference/linters.md`, which
`python -m tools.reference` writes from the code, says what every code checks. Read the row, then the section it names.

| Check | Codes | File | Section |
|---|---|---|---|
| `single_line_calls` | SLC001–SLC005 | [`guide/records.md`](guide/records.md) | `single_line_calls` |
| `genders` | GND001 | this file | Other checks |
| `names` | NAM001–NAM005 | this file | Other checks |
| `relationship_ref` | REL001, REL002 | this file | Other checks |
| `ages` | AGE001, AGE002 | [`guide/records.md`](guide/records.md) | `ages` |
| `hidden_flag` | HID001, HID002 | this file | Other checks |
| `parent_member` | PM001, PM002 | this file | Other checks |
| `birth_redundancy` | BRD001–BRD006 | this file | Other checks |
| `deaths_residence` | DRA001, DRA002 | [`guide/parish-books.md`](guide/parish-books.md) | `deaths_residence` |
| `deaths_relatives` | DRL001 | [`guide/parish-books.md`](guide/parish-books.md) | `deaths_relatives` |
| `deaths_burial_date` | DBD001, DBD002 | [`guide/parish-books.md`](guide/parish-books.md) | `deaths_burial_date` |
| `day_without_month` | DWM001 | [`guide/records.md`](guide/records.md) | `day_without_month` |
| `marriage_residence` | MRA001 | [`guide/parish-books.md`](guide/parish-books.md) | `marriage_residence` |
| `parent_status` | PSA001–PSA004 | [`guide/parish-books.md`](guide/parish-books.md) | `parent_status` |
| `census_redundancy` | CRD001–CRD006 | [`guide/censuses.md`](guide/censuses.md) | `census_redundancy` |
| `census_status_redundancy` | CSR001 | [`guide/statuses-and-names.md`](guide/statuses-and-names.md) | `status_redundancy` |
| `census_age` | CAI001–CAI005 | [`guide/censuses.md`](guide/censuses.md) | `census_age` |
| `census_member_lines` | CML001 | [`guide/censuses.md`](guide/censuses.md) | `census_member_lines` |
| `census_parent_link` | CPL001–CPL012 | [`guide/censuses.md`](guide/censuses.md) | `census_parent_link` |
| `residence_title` | RTV001, RTV002 | [`guide/statuses-and-names.md`](guide/statuses-and-names.md) | `residence_title` |
| `unmapped_location` | ULC001 | [`guide/records.md`](guide/records.md) | `unmapped_location` |
| `external_sources` | ESC001–ESC004 | — | — |
| `name_lists` | NLC001 | — | — |
| `patronymic_form` | PAF001 | — | — |
| `name_gender_agreement` | NGA001, NGA002 | [`guide/statuses-and-names.md`](guide/statuses-and-names.md) | `name_gender_agreement` |
| `marital_status` | MST001 | — | — |
| `status_redundancy` | VSR001 | [`guide/statuses-and-names.md`](guide/statuses-and-names.md) | `status_redundancy` |
| `status_orthography` | SOR001 | [`guide/statuses-and-names.md`](guide/statuses-and-names.md) | `status_orthography` |
| `name_orthography` | NOR001 | [`guide/statuses-and-names.md`](guide/statuses-and-names.md) | `name_orthography` |
| `military_status` | MIL001 | [`guide/statuses-and-names.md`](guide/statuses-and-names.md) | `military_status` |
| `relative_attachment` | RLA001–RLA003 | [`guide/parish-books.md`](guide/parish-books.md) | `relative_attachment` |
| `relative_attachment_hard` | RLA004 | [`guide/parish-books.md`](guide/parish-books.md) | `relative_attachment` |
| `reviewed_redundancy` | RVR001 | [`guide/records.md`](guide/records.md) | `reviewed_redundancy` |
| `retractions` | RET001–RET004 | [`guide/records.md`](guide/records.md) | `retractions` |
| `witness_side` | WSD001, WSD002 | [`guide/parish-books.md`](guide/parish-books.md) | `witness_side` |
| `witness_side_advisory` | WSD003–WSD006 | [`guide/parish-books.md`](guide/parish-books.md) | `witness_side` |
| `civil_register` | ZGS001, ZGS002, ZGS008 | [`guide/civil.md`](guide/civil.md) | `civil_register` |
| `civil_register_advisory` | ZGS003–ZGS007, ZGS009 | [`guide/civil.md`](guide/civil.md) | `civil_register` |
| `dsl_imports` | IMP001 | [`guide/records.md`](guide/records.md) | `dsl_imports` |
| `folds` | PRS001 | — | — |
| `divorces` | DVC001 | [`guide/civil.md`](guide/civil.md) | `divorces` |
| `repeats` | REP001–REP004 | [`guide/records.md`](guide/records.md) | `repeats` |
| `notes` | NTE001 | — | — |
| `notes_advisory` | NTE002 | — | — |
| `lexicon` | LEX001–LEX010 | — | — |
| `names_csv` | NCSV001–NCSV006 | [`guide/outside-the-dsl.md`](guide/outside-the-dsl.md) | `names_csv` |
| `dead_code` | DEAD001, DEAD002 | [`guide/outside-the-dsl.md`](guide/outside-the-dsl.md) | `dead_code` |

## Other checks

`names`, `genders`, `hidden_flag`, `parent_member`, `relationship_ref`,
`birth_redundancy`.
