- `verso merge-plan` and `verso lint-kin` (FKN001) read only `generate_config_names.py`, which a village that writes
  its folds in `persons/` and `geni.py` no longer has. `merge-plan` stopped («cannot load …»), and FKN001 checked
  nothing without a word. Both now read the folds as the translator does: the move list `make_consolidation` builds
  of them. `merge-plan` finds a dissolved key's records in `geni.py`'s history (`geni(key, legacy=[…])`), then in the
  old config's from before the codemod, and a village with neither folds nor a config folds nothing. On a village
  that keeps the old config both read it as before. `lint-kin` says so when the folds do not load (exit 2).
