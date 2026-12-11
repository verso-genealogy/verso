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
