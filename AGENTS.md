# AGENTS.md — verso, the library

Guidance for coding agents working in this repository: the library of Verso, two distributions
under one namespace package.

| Distribution | Import | What it is |
|---|---|---|
| `verso-core` | `verso.core` | the core: knows no language of the records |
| `verso-ru` | `verso.ru` | the plugin `ru`: records written in Russian, the Russian naming system — DSL, domain, naming, linters, facts, translator |

`verso` is a namespace package (PEP 420, no `verso/__init__.py`): each part can be its own
distribution without an import changing. A corpus — the DSL files of the books, its places,
names tables and configs — lives in a repository of its own and installs this library from a tag.
Nothing of a real corpus is in this repository: its tests read a synthetic one.

## Commands

```bash
make bootstrap        # .venv with both distributions editable and the dev tools (requirements-dev.txt)
make ci               # what CI runs, in its order: lint, tests, the core alone, the ratchets, the reference
make standalone       # the tests from `git archive HEAD` in a clean venv of the wheels, the sentinel on
make premerge         # make ci and make standalone: before every merge and release, as CI runs on a PR
make sync-reference   # the ids and nodes of the sync's invented cases (in make ci); write=1 writes them, base=REV holds the set to REV
make secrets-check    # gitleaks over `git archive HEAD`
make stamp v=X.Y.Z    # a version into both distributions (their `version` and the sister pin)
```

`make ci` and `.github/workflows/ci.yml` say the same thing (`tests/repo/test_kit.py` holds them
to each other). Python ≥ 3.14; CI tests on 3.14 and 3.15, the versions the classifiers name, and runs the
standalone tests on 3.14 alone, the lowest of them. verso-app needs 3.15+, and its server runs 3.15.

## Layout

```
packages/verso-core/src/verso/core/   the core: workspace, plugin registry, pipeline (load, config),
                                      records JSON codec, places, corpus data, ratchet, Geni's HCL
                                      models (targets/geni), i18n, `verso <command>` (cli.py), the scan
                                      tools (scans: `verso scans`, Pillow by the extras [scans]/[heic])
packages/verso-ru/src/verso/ru/       the plugin: dsl (the facade and its catalogs), domain, naming,
                                      facts, consolidation, linters, exporters, importers, translator
                                      (targets/geni/translator), records vocabulary, cli modules, the scan
                                      tools of a metric book's numbering (scans: `Plugin.scans`)
tests/                                the library's tests; tests/core — the core alone on a toy plugin;
                                      tests/repo — this repository's own tools
tools/                                layers, reference, release, standalone, secrets check, i18n codemod
docs/                                 the public guides, each with its Russian translation beside it (X.ru.md);
                                      docs/reference is written from the code, in both languages
                                      (the Russian of the code's sentences: tools/reference_ru.toml)
examples/                             the toy example (`examples/run.py`)
ide/                                  the VS Code and IntelliJ plugins of dsllint
plugins/verso-reading/                the Claude Code plugin of the scan-reading skills and agents; the repository is
                                      its marketplace `verso` (.claude-plugin/marketplace.json). It names no corpus:
                                      a corpus's rules, albums and archives are its own AGENTS.md's
                                      (tests/plugins/test_verso_reading.py)
```

## The rules the checks hold

- **The core imports no plugin** (LAY006, never listed). What the core needs of the plugin it asks
  the registry (`verso.core.plugins`): the DSL (record kinds, call dialect, vocabulary, citation),
  the transliterator, the content profile, the plugin's `village.toml` tables, place attributes,
  names tables, commands. `make test-core` runs `tests/core` with `verso.ru` blocked
  (`tests/core/block.py`): a test that fails on the blocker is the core calling the plugin — fix
  the core.
- **Layers** (`tools/layers.toml`, `make layering`): each package sits in a tier and imports its
  own package and lower tiers only (LAY002); nobody imports `verso.ru.cli` but the CLI, `verso <command>`
  and the plugin's command table (LAY001); no top-level import cycle (LAY003); the library never
  imports a corpus's package (LAY005). `tests/layering_allowlist.txt` only shrinks.
- **No Cyrillic in the core's code** (strings outside docstrings and comments). The interface's
  text goes through the catalogs: `t("key", name=value)` from the package's `messages`, the text in
  `locales/en.toml` (the source language) and `locales/ru.toml`. `make ui-ratchet` counts, per
  file of `verso-ru`, the lines of code holding Cyrillic: they only shrink. Content (generated prose,
  CSV headers, the sources' vocabulary) never goes through the catalogs; it is declared in
  `tests/ui_content.toml` or marked `# i18n: content`.
- **A parent's age is a fact of the child's birth.** `birth(father_age=, mother_age=)` of a civil act
  becomes an `AgedYears` dated to the birth; `death-age` reads death records' ages alone. Two checks hold it:
  `parent-ages` (one act) and `parent-age-drift` (two acts of one couple); `reconcile --parents` is the channel.
- **No path from `__file__` to data.** A module finds a corpus through the workspace
  (`verso.core.workspace`: `workspace.use()` → `VERSO_WORKSPACE` → `verso.toml` up from the working
  directory, never across a git boundary), never at import.

## What is public, and how it changes

`docs/compatibility.md` is the list: the DSL's facade (`verso.ru.dsl` and its three catalogs,
`packages/verso-ru/src/verso/ru/dsl/api-v1.json`, `DSL_API`), the records JSON's schema
(`records-v1.json`) and the id rule `r1`, the commands of `verso` with their flags and exit codes,
the keys of `verso.toml` and `village.toml`, `[i18n]`, `--lang`, `VERSO_LANG`, the entry point
groups `verso.plugins` and `verso.locales`, the catalogs' keys and their parameters, the linters'
codes and the format of `dsllint --json` (`code`, `params`, `token`), the advisory baseline's row,
the line of the review ratchet's list. Everything else moves without notice.

While the version is 0.x a minor version may break compatibility: a public name to be removed or
renamed lives one minor version beside its successor and warns (`DeprecationWarning`).
`make dsl-surface` refuses a facade that lost a name; `DSL_API` rises only when one goes.

## Byte neutrality is the corpus's gate

A corpus judges every release of this library by comparing its output byte for byte: every byte its producers write
(Terraform trees, CSVs, the records JSON, the facts reports, the review ratchet's fingerprints)
is compared between the pinned tag and the new one. A changed generated byte can re-create a live
Geni document; a changed record fingerprint drops a listed record off Geni. So:

- a refactor moves no byte of output — say so in the PR;
- a change that moves output is deliberate, a minor version, and its changelog entry (a `summary`
  fragment, see «Changelog») names what moves and why;
- the transliteration profile `ru-v1` is frozen by its hash; a new spelling is a new profile.

## Records JSON (v1)

`verso.core.records`: the built DSL records as JSON without loss and back. Documents → page runs →
records → personas with roles; each node has `written` (the call's arguments) and `derived`
(what the object holds besides). Field names are the vocabulary's choosing (`json_names` of
`verso.ru.records.vocabulary`): an event's day, month and year are one object (`birth.day`), a
name's forms are one (`given.original`), no abbreviation (`number`). A person's slot has no key —
it is a persona named by its role — so ids (rule `r1`, a record named as it is cited) do not follow
the names. A new DSL field fails a test until the vocabulary has its row; then
`python -m verso.core.records.schema --write` (`records-v1.json`). The guide: `docs/records-json.md`.

**The sync reference** (`verso-ru`'s `records/sync_reference/*.json`, `make sync-reference`): a corpus and a Verso server
sync by the ids and the nodes, each on its own version of this library, and verso-app's tests hold its stores to these
cases. A case is never rewritten: a new input is a new case, a new step goes last. A change of a rule of the ids or of
the nodes writes a `changelog.d/<name>.sync.md` that begins «Sync rules changed: » — asked for when an `expected`
moves, the author's to remember when no case held the rule (then add one). The release's line «Sync rules: …» comes
from these fragments.

## Ages in generated text

`verso.ru.ages` owns both age paths and keeps them apart: `split_age` is the tabular parser
(years, months, weeks, days — the CSV columns never carry prose), `format_age` the one renderer of
reader-facing text (numeral agreement, abbreviations expanded, fractions as months, idioms and
anything it cannot parse passed through verbatim). It returns None for an age not recorded, so a
call site guards on the rendered value. New age output goes through `format_age`, never by
interpolating the raw value.

## Tests

- `tests/conftest.py` sets the tests' own workspace (`tests/fixtures/workspace`: a synthetic
  corpus, the shipped names base under a layer of the names the tests write, `names-layer/`) before any module is
  imported; `VERSO_TEST_WORKSPACE` swaps it. The tests of the old tables (schema ≤ 5) read `tests/fixtures/legacy-names/`
  (the `legacy_workspace` fixture is a copy a test may write); the mini corpus's names are a layer of their own
  (`tests/fixtures/mini/names/`).
- **Fixtures are invented.** A test written from a bug found on a real record keeps only the shape
  the code reads and invents its people, numbers and days. A corpus's CI scans this tree for its
  words and its records (its `public-check`): a finding is fixed by inventing further, never
  allowlisted.
- A test takes the base's answer to what it asks of a name — when the base answers otherwise than the test was written
  for, the test's expectation changes, not the base. The fixture layer `tests/fixtures/workspace/names-layer/` holds only
  what the base lacks (the books' spellings a test writes) and the ignored names; a test that exists to exercise a layer
  builds its own over the base (`names_registry.answering(Lexicon.of([base().load(), layer]))`, or a workspace in
  `tmp_path`: the `base_workspace` fixture is the base alone). `verso names add`, `verso names check`.
- `tests/sentinel.py` (standalone) refuses any read outside the copy under test.

## Linters

`packages/verso-ru/src/verso/ru/linters/CLAUDE.md` is the guide: every finding is a structure
(`code`, variant, `params`, `token`) whose text the catalog renders (`CODE.variant`); the advisory
baseline is keyed by what a finding is, never by its message.

## Changelog

A change writes its entry in `changelog.d/`, never in `CHANGELOG.md`: a file of its own,
`<name>.<section>.md` — the branch's name, `summary` (the version's prose: what moves for a corpus), `sync` (a changed rule of the sync)
or a section of Keep a Changelog (`added`, `changed`, `deprecated`, `removed`, `fixed`, `security`,
`notes`: a Markdown list). Two PRs never meet in one file. `changelog.d/README.md` is the format;
`tests/repo/test_public_texts.py` holds the fragments to it and to the changelog's own checks (no phase
label, no PR number), and refuses an `## Unreleased` section. A PR written before the fragments, rebased,
moves its entry from `## Unreleased` into a fragment.

## Releasing

1. `make changelog v=X.Y.Z` writes the fragments into `CHANGELOG.md` as the version's entry and removes them;
   edit it there — what changed, and whether a corpus's output moves. A fragment that reaches `main` after it, before
   the release merges, would wait for the next version unnoticed: rebase the release branch and write it in by hand,
   removing its file (`ls changelog.d` holds only `README.md` in a release commit).
2. `make premerge`, `make stamp v=X.Y.Z`, commit «Release X.Y.Z», tag `vX.Y.Z` (tags `v*` are protected: never
   moved, never deleted), push. CI runs on the commit's push to main, not on the tag. The tag runs
   `publish.yml`: it refuses a tag that does not name the stamped version, builds both distributions, publishes
   each to PyPI once the maintainer approves its `pypi-*` deployment, then installs them from PyPI and runs the
   example. The first release on PyPI also turns the README's «Install» (and its translation) to `pip install`
   from PyPI, in the release commit: until it is published, the git tag is the only way to install.
3. A corpus that pins this library moves its pin and judges the release by comparing its output byte for byte.
4. `make stamp v=X.Y.(Z+1).dev0` on `main`, commit «Open X.Y.(Z+1).dev0 [skip ci]»: a version alone, which
   the release's run has just checked, and a full CI run of the Actions quota. The changelog gets no section for
   it: the next version's entries wait in `changelog.d/`.

## Docs

English is the source; a guide in `docs/`, the README, the example's README, CONTRIBUTING and SECURITY
each have a Russian translation beside them (`X.ru.md`). Change both in the same PR:
`tests/repo/test_public_texts.py` fails when the two differ in headings, table rows, code blocks
(comments aside) or the commands a reader types, or when a translation's link or anchor leads nowhere.

The README's «Documentation» is the readers' index: a new page gets its line there, in both READMEs, and here.
The pages, by subject:

- `docs/workspace.md`, `docs/reference/workspace-keys.md` — a corpus's workspace: `verso.toml`, the names
  lexicon, the transliteration; every key of `verso.toml` and `village.toml`
- `docs/dsl.md`, `docs/writing-records.md`, `docs/reference/dsl-api.md` — the DSL, the rules of a record, its facade
- `docs/checks.md`, `docs/reference/checks.md`, `docs/reference/linters.md` — the checks and the linters' codes
- `docs/consolidating.md`, `docs/persons.md` — one person across many records; person folds, its new form
- `docs/review-ratchet.md` — the flag of a record read against its scan, and the list of the unread records
  already on Geni
- `docs/scans.md`, `docs/archives.md` — the scan tools; archives and sources
- `docs/agent-api.md` — `verso agent`: an outside agent reads a Verso server's scans and sends back what it read
- `docs/reference/village-db.md` — village.db, the search index
- `docs/geni.md`, `docs/familio.md`, `docs/gedcom.md`, `docs/site.md` — the targets: Geni, Familio, GEDCOM, the site
- `docs/records-json.md` — the records JSON (v1)
- `docs/svyatcy.md` — the святцы, the saints a child's name was taken from
- `docs/i18n.md`, `docs/plugins.md` — the interface's language; plugins and the registry
- `docs/reference/commands.md` — every command of `verso`, its module and what it does
- `docs/compatibility.md` — what is public, and how it changes

## Git

Commit messages in English. Never `--amend` a pushed commit. `.github/workflows/publish.yml` publishes a
release tag to PyPI, and by hand a dev trial to TestPyPI; nothing else uploads.
