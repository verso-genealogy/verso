- `verso folds-migrate` stopped with an `IndexError` on an empty `preference=GeniProfile()`. The translator reads such
  a preference as none, so the codemod now writes no `name=` for it, and `--check` holds the two alike.
