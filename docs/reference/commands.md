<!-- Written by tools/reference.py from the code — do not edit; `make reference`. -->

# Commands

**English** · [Русский](commands.ru.md)

`verso <command> [args]` runs the command's module as a program; `verso --help` lists them. `--workspace DIR` names the workspace for that command. A command whose name is a link has a guide.


## The core

| Command | Module | What it does |
|---|---|---|
| `verso agent` | `verso.core.agent.cli` | Read a Verso server's scans with a model of your own and send back what it read: unread records, corrections of the records there are, the leaf numbers of an album nobody marked yet and whether people alike are one, for their person to decide; make a book and put its scans on their Disk, if they allowed it (`verso agent <subcommand>`). |
| `verso persons-schema` | `verso.core.folds.codec` | persons-v1 — a village's folds as JSON, beside its records JSON: `<root>/<village>/persons.json`. |
| [`verso records-schema`](../records-json.md) | `verso.core.records.schema` | records-v1.json — the JSON Schema of the records JSON, built from the field table. |
| [`verso scans`](../scans.md) | `verso.core.scans.cli` | The scan tools on frames already on disk, a directory of an album's images (`verso scans <subcommand>`). |
| `verso tools` | `verso.core.tools` | Where terraform and geni are: PATH first, then the workspace's `[tools] path`. |
| `verso ui-schema` | `verso.core.records.ui` | ui-v1.json — the review page's schema, built from the vocabulary and a plugin's hints. |
| `verso workspace` | `verso.core.workspace` | Where the corpus is: the one place the library finds its data. |

## Plugin `ru`

| Command | Module | What it does |
|---|---|---|
| [`verso age-conflicts`](../consolidating.md#a-join-gone-too-far) | `verso.ru.consolidation.age_conflicts` | Flag a canonical parent whose age at a child's birth is implausible. |
| [`verso alike`](../consolidating.md#finding-people-to-join) | `verso.ru.consolidation.alike` | Every pair of people the discovery channels think may be one person, in ONE form. |
| [`verso all-persons`](../reference/village-db.md) | `verso.ru.cli.all_persons` | Aggregates all persons from year-record files under a village directory into village.db. |
| [`verso apply-converge`](../geni.md#applying-until-nothing-is-left) | `verso.ru.consolidation.apply_converge` | Drive a village's terraform tree to convergence: plan → gate → apply → repeat. |
| [`verso audit-matches`](../consolidating.md#from-a-plan) | `verso.ru.consolidation.batches.audit_matches` | Pre-apply audit: surface Geni-side pending tree/record/smart matches that touch profiles managed by this Terraform project. |
| [`verso audit-unions`](../consolidating.md#from-a-plan) | `verso.ru.consolidation.batches.audit_unions` | Pre-apply audit: for every union the plan wants to create, ask Geni whether the same couple already has a union there. |
| `verso build-batches` | `verso.ru.consolidation.batches.build` | Split terraform plan 'update' actions into category-grouped review batches. |
| [`verso candidates`](../consolidating.md#finding-people-to-join) | `verso.ru.consolidation.candidates` | Proactively find consolidation candidates — for the persons of one year's record type (`--tf-file terraform/geni/mk_1840_birth.tf`, or `--year 1840 --type birth`), or for the whole village (`--sweep`, `verso candidates --sweep`). |
| `verso canonicalize-legacy-tf` | `verso.ru.cli.canonicalize_legacy_tf` | Canonicalize legacy Terraform files to match translator output. |
| [`verso conflict-capture`](../consolidating.md#the-geni-side) | `verso.ru.consolidation.conflict_capture` | Inspect Geni merge data-conflicts and preserve external contributors' data. |
| [`verso date-order`](../checks.md#across-records-after-consolidation) | `verso.ru.consolidation.date_order` | Flag a canonical profile whose christening/death/burial is dated before an earlier life event — whole-tree analog of Geni's «Event occurred before birth date» inconsistency. |
| `verso dead-code` | `verso.ru.linters.dead_code` | Things declared and never read. |
| [`verso death-age`](../checks.md#across-records-before-consolidation) | `verso.ru.consolidation.death_age` | Flag a death record whose stated age disagrees with a birth record of the same child in the same village. |
| [`verso detector`](../consolidating.md#from-a-plan) | `verso.ru.consolidation.detector` | Detect duplicate Geni profiles in a terraform plan and suggest consolidation entries for `generate_config_names.py`. |
| [`verso document-sync`](../geni.md#documents-before-the-plan) | `verso.ru.consolidation.document_sync` | Apply pending geni_document changes the Geni OAuth API cannot manage. |
| [`verso drift`](../geni.md#drift-and-stale) | `verso.ru.consolidation.drift` | Categorize external Geni drift from a saved Terraform plan. |
| `verso dsl-surface` | `verso.ru.dsl.surface` | The DSL's surface — every name the facade and its catalogs give, written down. |
| `verso dsllint` | `verso.ru.linters.dsllint` | Unified DSL linter wrapper — runs all DSL linters and outputs unified JSON. |
| [`verso echz`](../archives.md#scans-from-a-reading-room) | `verso.ru.cli.echz` | Download scans from a КАИСА electronic reading room (ЭЧЗ). |
| [`verso estate-conflicts`](../consolidating.md#a-join-gone-too-far) | `verso.ru.consolidation.estate_conflicts` | Flag a consolidated profile whose source records disagree about its ESTATE. |
| `verso export-csv` | `verso.ru.cli.export_csv` | `verso export-csv` — a village's CSVs, written from its DSL files. |
| [`verso export-gedcom`](../gedcom.md) | `verso.ru.cli.export_gedcom` | export-gedcom: a village's records as a GEDCOM file. |
| [`verso export-records`](../records-json.md) | `verso.ru.cli.export_records` | export-records: a village's record sets as records-v1 JSON. |
| [`verso facts`](../checks.md) | `verso.ru.cli.facts` | Extract assertions from a village's records and ask a rule about them. |
| [`verso facts-snapshot`](../checks.md#in-a-corpuss-ci) | `verso.ru.cli.facts_snapshot` | The findings snapshot — a ratchet on the checks that read the assertions. |
| [`verso familio-spravochnik`](../familio.md#a-справочник) | `verso.ru.cli.familio_spravochnik` | Assemble a Familio submission ``.xlsx`` справочник from a parish's records. |
| [`verso fetch-record`](../archives.md#a-record-in-its-sheet) | `verso.ru.cli.fetch_record` | Fetches a specific record from both the Google Sheet and CSV by key, displaying all fields side-by-side for easy comparison. |
| [`verso find-person`](../reference/village-db.md) | `verso.ru.cli.find_person` | Search village.db by name fragment, with optional year/type filters. |
| `verso fix-civil-dates` | `verso.ru.cli.fix_civil_dates` | fix-civil-dates: the dates a civil marriage act names, from the comments' fixed forms into the fields. |
| `verso fix-combined-name-patronymic` | `verso.ru.cli.fix_combined_name_patronymic` | Fix: split 'Name Patronymic' stored as one string into separate name_orig + patr_orig/patr_old fields. |
| `verso fix-ich-patronymics` | `verso.ru.cli.fix_ich_patronymics` | Fix: remove explicit modern-form patronymic from deceased/child when father is specified. |
| `verso fix-parent-ages` | `verso.ru.cli.fix_parent_ages` | fix-parent-ages: a civil birth's parents' ages, from the comment's prose into the fields. |
| `verso folds-check` | `verso.ru.folds.check` | folds-check: a village's folds loaded and checked — what a corpus's CI runs. |
| `verso folds-index` | `verso.ru.folds.index_cli` | folds-index: write a village's index of personas to its cache, for the editor's fold rule (PRS001). |
| `verso folds-migrate` | `verso.ru.folds.migrate` | folds-migrate: a village's `generate_config_names.py` written as person folds — `persons/*.py` and `geni.py`. |
| [`verso folds-repin`](../persons.md#repairing-a-stale-slug) | `verso.ru.folds.slugs` | folds-repin: a slug the records no longer give, rewritten — a reading correction a person has confirmed; and a person's id renamed. |
| [`verso generate-familio-tf`](../familio.md#a-family-tree-on-familio) | `verso.ru.cli.generate_familio_tf` | Generate `familio_*.tf` for a village's blood-relatives. |
| [`verso generate-tf`](../geni.md#writing-the-tree) | `verso.ru.cli.generate_tf` | Generate terraform `.tf` files for a village from its DSL Python records. |
| `verso generate-timeline` | `verso.ru.cli.generate_timeline` | Render a village's blood-relatives as a genealogy timeline — one HTML page. |
| `verso import-sheets` | `verso.ru.importers.google_sheets` | Import a birth, marriage or death sheet of Google Sheets as a DSL year file (formats `familio-extended` and `familio-standard`). |
| [`verso lint-config`](../consolidating.md#checking-the-config) | `verso.ru.consolidation.lint_config` | Static linter for a village's generate_config_names.py. |
| [`verso lint-kin`](../familio.md#a-family-tree-on-familio) | `verso.ru.familio.lint_kin` | Static linter for a village's ``familio_kin.py`` KIN registry. |
| [`verso merge-plan`](../consolidating.md#the-geni-side) | `verso.ru.consolidation.merge_plan` | The Geni-side work a consolidation apply needs, read off a saved plan. |
| `verso migrate-soldier-statuses` | `verso.ru.cli.migrate_soldier_statuses` | Rewrite a soldier's free-text status into its catalog constant (DSL v1). |
| `verso migrate-statuses` | `verso.ru.cli.migrate_statuses` | Migrate DSL files to use statuses constants. |
| [`verso moved-blocks`](../geni.md#a-renamed-record) | `verso.ru.consolidation.moved_blocks` | Turn a plan's rename-induced destroy+create pairs into `moved {}` blocks. |
| [`verso name-variants`](../consolidating.md#finding-people-to-join) | `verso.ru.consolidation.name_variants` | Flag a loose record whose SURNAME the canonical of that name already carries. |
| [`verso names`](../workspace.md#the-names-lexicon) | `verso.ru.cli.names` | Add, remove, check and explain a name in the names layers; `layer-diff` writes a layer from the old tables; `explain` also runs without a workspace, on the base the package ships. |
| [`verso names-csv`](../workspace.md#from-the-old-table-to-a-layer) | `verso.ru.linters.names_csv` | Integrity check for `names.csv` itself — the table, not the DSL that reads it; deprecated, removed in 0.2. |
| `verso notes` | `verso.ru.cli.notes` | Mark an AI's `#` notes of the DSL, and keep the researcher's own (`verso.ru.dsl.ai_notes`). |
| [`verso proposals`](../scans.md#proposals-in-the-card) | `verso.ru.proposals.cli` | proposals: readings offered beside a record's fields, checked, counted and written out for a server. |
| [`verso r1-finish`](../geni.md#finishing-a-migration) | `verso.ru.cli.r1_finish` | r1-finish: a keyed village's folds taken off its res_names — every `legacy=[…]` of `geni.py` dropped, its keepers and its union side written in keys — with its tree the same, byte for byte. |
| [`verso r1-forget`](../geni.md#a-corrected-record-id) | `verso.ru.cli.r1_forget` | r1-forget: a key gone from the translation let go of, its live Geni resource kept — in a village keyed by its records' ids (`[geni] addresses = "r1"`). |
| `verso r1-migrate` | `verso.ru.cli.r1_migrate` | r1-migrate: one batch of `moved` that carries a village's state from its labels to its records' ids. |
| [`verso r1-move`](../geni.md#a-corrected-record-id) | `verso.ru.cli.r1_move` | r1-move: a corrected record's id, or a mention's, carries the keys that grew from it — in a village keyed by its records' ids (`[geni] addresses = "r1"`). |
| `verso r1-rekey` | `verso.ru.cli.r1_rekey` | r1-rekey: a village's repeats tagged, its godparents' sexes written, and the ids that move with them. |
| [`verso reconcile`](../consolidating.md#finding-people-to-join) | `verso.ru.consolidation.reconcile` | Find the canonical a name-list entry or an external card is a duplicate of. |
| [`verso remove-duplicates`](../workspace.md#from-the-old-table-to-a-layer) | `verso.ru.cli.remove_duplicates` | Remove duplicate records from names.csv using smart deduplication; deprecated, removed in 0.2. |
| [`verso review-ratchet`](../review-ratchet.md) | `verso.ru.cli.review_ratchet` | The review ratchet: `<village>/unreviewed_on_geni.tsv` (`verso.core.ratchet`). |
| [`verso show-record`](../archives.md#a-record-in-its-dsl-file) | `verso.ru.cli.show_record` | Show the original source record for a given village/year/type/record number. |
| [`verso sibling-spacing`](../checks.md#across-records-before-consolidation) | `verso.ru.consolidation.sibling_spacing` | Flag two children of one couple born impossibly close together. |
| [`verso site`](../site.md) | `verso.ru.cli.site` | site: a village's records as a static site — its books record by record, an index of the names, a search. |
| [`verso split-couples`](../consolidating.md#finding-people-to-join) | `verso.ru.consolidation.split_couples` | Flag one couple spread over two or more unions held by DIFFERENT profiles. |
| [`verso stale`](../geni.md#drift-and-stale) | `verso.ru.cli.stale` | Fail when a GENERATED artifact is stale with respect to its DSL source. |
| [`verso stale-claims`](../checks.md#across-records-before-consolidation) | `verso.ru.consolidation.stale_claims` | Flag a comment that calls a record the earliest one, when an earlier record of the same person is now in the corpus. |
| [`verso stale-moved`](../geni.md#folds-that-have-landed) | `verso.ru.cli.stale_moved` | SMB001 — consolidation entries whose `moved` / `removed` blocks no longer address anything in terraform state. |
| `verso stale-notes` | `verso.ru.notes.stale_notes` | Notes a proofread has made stale. |
| [`verso stale-stubs`](../consolidating.md#checking-the-config) | `verso.ru.consolidation.stale_stubs` | CST001/CST002 — consolidation-config entries that name a record the DSL no longer produces. |
| [`verso statuses-toml`](../workspace.md#the-corpuss-data) | `verso.ru.cli.statuses_toml` | The workspace's corpus statuses as `statuses.toml`. |
| [`verso strip-dead-overrides`](../consolidating.md#checking-the-config) | `verso.ru.consolidation.strip_dead_overrides` | Codemod: delete ROV001 dead `override` fields from a village config. |
| [`verso svyatcy`](../svyatcy.md) | `verso.ru.cli.svyatcy` | The святцы: import the table, and ask it while reading a scan; `near` and `dates` also run without a workspace, on the table the package ships. |
| [`verso translit`](../workspace.md#the-transliterations-rules) | `verso.ru.cli.translit` | Show, add, remove and check the transliteration's rules; move the corpus's old `transliteration.toml` into a layer. |
| [`verso tree-conflicts`](../geni.md#tree-conflicts) | `verso.ru.consolidation.tree_conflicts` | Triage Geni **tree conflicts** and wire their resolution back into the village's folds or its config. |
| [`verso triage-unions`](../consolidating.md#from-a-plan) | `verso.ru.consolidation.triage_unions` | Triage the geni_union deletes/replaces in a consolidation plan. |
| [`verso union-duplicates`](../consolidating.md#finding-people-to-join) | `verso.ru.consolidation.union_duplicates` | Flag two same-named people sitting inside ONE union — probably one person. |
| [`verso upgrade-dsl`](../dsl.md#files-of-an-older-dsl) | `verso.ru.cli.upgrade_dsl` | `verso upgrade-dsl` — a village's DSL files from v0 to v1. |
| `verso validate-import` | `verso.ru.importers.validation` | Validates the google_sheets_importer.py pipeline end-to-end by comparing the final Familio CSV output against the source Google Sheet data. |
| `verso verify-batch` | `verso.ru.consolidation.batches.verify` | Verify that a saved terraform plan only mutates allowlisted fields. |
| [`verso verify-plan`](../geni.md#the-gate) | `verso.ru.consolidation.verify_plan` | Pre-apply safety gate for a consolidation plan. |
