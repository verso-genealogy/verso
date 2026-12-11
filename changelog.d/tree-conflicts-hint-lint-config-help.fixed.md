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
