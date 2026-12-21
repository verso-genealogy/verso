- `verso r1-finish --village V [--write]`: a migrated village (`[geni] addresses = "r1"`) taken off its res_names.
  Every `legacy=[…]` of `geni.py` is dropped; a keeper written as a res_name becomes its mention's id, and a pending
  fold (`moved=True`) of two profiles or more with no keeper gets the first `legacy` string's written out; a
  `geni_union`'s `union_names` become its unions' keys and its hints' profiles a mention's id (`#` notes kept,
  libcst). The map is the village's translation as it stands; `terraform/geni/r1-map.tsv`, where it stands, is held to
  it. The edit is translated before a byte is written and its keyed tree (the generated files, the folds' state
  blocks, the raw translation) held to the bytes before. Without `--write` it prints the edit (a unified diff) and the
  file it would delete; with it, it writes `geni.py` and deletes `r1-map.tsv` — nothing else, not
  `_moved_r1_reverse.tf.off`, not the state. A village with no `legacy` and no res_name of the union side left is
  finished: said so, exit 0, nothing written; one whose `legacy` was removed by hand, its union side left in
  res_names, is written in keys. Refused, exit 1, nothing written: a village not keyed, the migration's batch pending, a tree that cannot be
  built, a res_name no key answers (or two do), a union the keys would fold elsewhere, a pending fold whose `legacy`
  stands in another order than its mentions, a keyed tree that warns (a «keeper-pin»: the keeper the committed
  `_moved_consolidated_profiles.tf` keeps named), a row of `r1-map.tsv` that disagrees, a res_name the rewrite cannot
  reach, an edit that moves a byte of the tree. Without libcst (the extra `[dsl-tools]`) `verso r1-finish` and
  `verso r1-move` say so, exit 1. No output moves: the tree after it is the one before, byte for byte.
- `GeniKeys.minted_labels()` (every label an appearance was minted as, with every key it was minted under),
  `keys.personas_of(gen, ids)`, `Consolidation.union_name_written(res_name)`; `r1_migrate.keyed_tree(…,
  translated=(gen, ids))` keys a translation made already, and its `KeyedTree.state_files` holds the texts of the
  folds' and the pinned profiles' state blocks.
