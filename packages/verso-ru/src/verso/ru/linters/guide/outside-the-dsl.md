# DSL linter rules — the imports of a DSL file, the linters that read no DSL (names.csv, the source)

Part of the linters' guide ([`../CLAUDE.md`](../CLAUDE.md): what a finding is, and the index of every
check); its sections moved here verbatim.

## `names_csv` — NCSV001–NCSV006, and it is not a DSL check

The one linter in this tree that reads **`names.csv` itself** rather than DSL
files, so it is not in the `dsllint` registry: `verso names-csv`, run from
`py-lint`. `checks/names` validates `person()` calls AGAINST the table; this
validates the table's own claims.

- **NCSV001** `Имя-основа` names a form the table does not hold as an `Имя` —
  `canonicalize_name` then returns a name that is not in the dictionary.
- **NCSV002** `Имя-основа` repeats `Имя`; a canonical row leaves it empty.
- **NCSV003** `Имя-основа` points at a name that is itself a variant.
- **NCSV004** the row repeats an earlier row in every column — dead weight,
  because `setdefault` already ignored it.
- **NCSV005** / **NCSV006** `Пол` outside `М`/`Ж`; empty `Имя`.

**NCSV003 is advisory, and that is the interesting part.** The chain is a real
defect — `canonicalize_name` does not follow one, so `Саламанида → Салманида →
Соломонида` stops a step short and two spellings of one woman get different
res_names. But flattening it CHANGES what `canonicalize_name` returns, and that
feeds `res_names`, so every applied village would need `moved` blocks. It is a
migration a human schedules, not something a linter may force. Eight chains
stand today.

**Row order is deliberately NOT checked, and the file must never be sorted.**
The table compiles into its layer (`verso.ru.naming.legacy`) index by index «first
row wins», so the first row carrying a key wins and the later ones are the variants it
deliberately shadows — «Абрамов» resolving to «Авраамович» rather than
«Абрамович» is the mechanism, not a duplicate. 572 of 4049 rows sit out of
alphabetical order; sorting them would silently re-pick 400+ canonical forms.
`verso.ru.cli.names add` exists so nobody has to place a row by hand under that
constraint: it follows the nearest smaller name, is pushed FORWARD past any row
whose index key it would steal, and splices one line rather than rewriting the
file (which would strip hand-written quoting from six unrelated rows).

## `dead_code` — DEAD001 and DEAD002, and neither is a DSL check

The second linter in this tree that reads **the source itself** rather than DSL
files, so like `names_csv` it is not in the `dsllint` registry: `verso dead-code`,
run from `py-lint`. It reports a function defined in the packages of `verso` — the library,
the App and the adapter, found by import (under `lib/` and `app/`) — whose name appears
nowhere in the repository — not in the code, not in the three trees of tests, not in `tools/`,
not in the per-village DSL or config.

**Why it exists.** The data side has had such checks for a year — CST001
(stale stubs), SMB001 (moved blocks that address nothing), ROV001 (dead
overrides), `stale_claims` — each hunting a config entry that no longer points
at anything. The Python side had none: ruff catches unused imports and locals,
and pyright's `reportUnusedFunction` is **off by decision**
(`pyrightconfig.json` says why — it counts same-file use only, so every
cross-module helper would false-positive). `_emit_clergy` sat in
`generator.py` with no call site for as long as anyone can remember, while
three tests pinned that clergy profiles are NOT emitted.

**Why it is name-based, and why that under-reports.** Every definition in
the packages of `verso` is collected; every name loaded, attribute accessed, string literal
written or symbol imported anywhere goes into one flat set. A definition whose
name is not in that set is reported. Two functions sharing a name therefore
shield each other, and a short name that is also an ordinary word (`at`,
`child`, `key`) is shielded by every unrelated use. That is the intended
trade: resolving each call to its definition would eventually report a live
function because an import was spelled unusually, and **a lint that deletes
live code once is never trusted again**. Missing rot is the cheap failure.

**Exemptions, and the reason for each.** `main` — every CLI is reached as
`python -m verso.ru.cli.X`, so no module names it. `visit_*` and `generic_visit` —
`ast.NodeVisitor` dispatches on the node class name at runtime. `__dunder__`.
A name called by a runtime string that this scan cannot see belongs in
`EXEMPT_NAMES` **with an explanation**, not silently.

**It gates at zero**, like VSR001 rather than like the advisory ratchet: the
seven findings of its first run (`_emit_clergy`, `full_name_en`,
`duplicate_title`, `_exact_span_years` and three unread alias properties in
`verso.ru.facts.model`) were removed in the commit that added the check, so a new
finding is a regression rather than debt.

### DEAD002 — a schema key the linter accepts and no code reads

`profiles_to_consolidate` entries are consumed key by key — `entry.get("keeper")`,
`cfg_entry.get("preference")` — so a key in `PROFILE_SCHEMA_KEYS` that appears
nowhere else is one the linter ACCEPTS and the generator ignores. That is worse
than dead code: the config looks like it says something, a curator writes it in
good faith, and nothing happens. `current_resource_name` had fourteen such
lines in Горюхино and `ignore_birth_dates_before` one; all fifteen were
removed with the check, and the tree regenerated byte-identical, which is the
proof they never did anything.

Two distinctions the first draft got wrong, both worth keeping:

* **The per-village `generate_config_names.py` files are code and DO count.**
  Нижняя Яичница's reads `union_data.get("union_names", [])` to build its own
  move list, so the first draft called a live key dead. Only the two schema
  set-literals are hidden from the scan now, not the whole module that
  declares them — `lint_config` itself uses keys elsewhere
  (`names_field = "profile_names" if ... else "union_names"`).
* **Writing a key is not reading it.** A string that is a KEY of a dict literal
  is the config stating something — the very data whose liveness is in
  question — so it does not count as a use. Counting it made every key alive by
  virtue of being written.

References from `tests/` do not count either: a test asserting the schema
accepts a key is not a consumer of it, and that was exactly the shape the two
legacy keys had.

⚠ Do not add `terraform` to `SKIP_PARTS`. The village `terraform/` trees hold
`.tf` and no Python, but `packages/verso-core/src/verso/core/targets/geni/` is a package — skipping the bare
name hid `generator.py` and `profile.py`, which is where two of the seven
findings were.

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
