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
