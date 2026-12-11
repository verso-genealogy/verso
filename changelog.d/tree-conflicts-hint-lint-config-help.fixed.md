- `verso tree-conflicts --write` named `verso detector --write` for the union blocks as the next step, but no writer
  writes them: `detector --write` writes profile folds. It now names the steps as they are — on a village that writes
  its folds, after the fold report's `folds-check --translate` and `generate-tf`; elsewhere, `verso lint-config` and
  `verso generate-tf` first — then a fresh plan exported to `_plan.json`, `verso detector` (read-only: it prints the
  `moved` and `removed` blocks the merged unions need, to paste by hand) and `verso verify-plan`.
- `verso lint-config --help` took `--help` for a path and failed on `FileNotFoundError`. The command now parses its
  arguments with argparse: `--help` prints its usage, `[--json] [PATH]` and the exit codes are as before (1 on an
  error, 2 on a village that writes its folds or on bad arguments); an unknown flag is refused (exit 2) instead of read
  as a path.
