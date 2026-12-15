- `verso tree-conflicts --write` writes where it read. An explicit `--config generate_config_names.py.legacy`
  on a village that writes its folds read the folds but appended into the `.legacy`; a missing config of another
  name on such a village was read as nothing but written as the folds. One rule now decides both
  (`verso.core.pipeline.config.folds_stand_in`), and `verso detector --write` and
  `verso conflict-capture --write`, which take a `--config` too, follow it.
- `verso tree-conflicts --write` on a village with neither a config nor folds is refused (exit 2) before Geni is
  asked, instead of a `FileNotFoundError` traceback once the merges were found.
- On a village that writes its folds, the report's AUTO line names the fold into the person (`persons/`, `geni.py`)
  instead of the config's `profile_names`. The «Tree conflicts» guide names the first steps after `--write`
  (`lint-config` or `folds-check --translate`, then `generate-tf`). Nothing a corpus generates moves, nor any
  command's help.
