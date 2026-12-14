- `verso tree-conflicts --help` described only a village that keeps its `generate_config_names.py`: the command
  "wires into the consolidation config", `--config` was a "config file", `--write` "appends into the config". On a
  village that writes its folds (`persons/`, `geni.py`) the default `--config` names no file and the folds are read
  and written, as `verso detector --help` already says. The help now says so: what `--write` writes on either kind
  of village, and that a relative `--config` is taken from `--village`. The default stays: it is how the command
  finds a fold village. A corpus that records the commands' help sees `verso tree-conflicts --help` change; nothing
  else moves.
