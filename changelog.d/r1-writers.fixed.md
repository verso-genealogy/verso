- `verso generate-tf` on a village keyed by its records' ids chains the keyed tree's state blocks
  (`_moved_consolidated_profiles.tf`, `_moved_pinned_profiles.tf`) after every hand batch beside them (each other
  `_moved_*.tf` of the tree's directory: the migration's `_moved_r1.tf`, `_moved_r1_fix.tf`, `_moved_person_ids.tf`),
  which stay as written: a fold's `moved` into an address a batch already leads into — a person's id renamed and a fold
  into the new id — points at the batch's source (the keeper → the old id → the new), where Terraform refused two
  `moved` into one address. A `moved` that cannot be chained after them (a fork, a cycle) or a batch block of no
  managed resource is refused, exit 2. A tree whose blocks share no address with a batch moves no byte.
  `foreach.chain_moved` takes `after=`.
- The fold writer of a keyed village takes no new person's id that a pending `moved` of `terraform/geni/_moved_*.tf`
  still leads out of (`geni_profile.p["<id>"]`: a rename or a forget not yet applied): declared again, Terraform
  would refuse the plan, the moved object still existing. The id is numbered past it. `verso.ru.targets.geni.batches`
  (`moves`, `left_keys`) is new.
- `verso generate-tf` on a keyed village refuses, exit 2, any `moved` — of a hand batch or of the tree's own state
  blocks — whose `from` is an address the tree declares again (a key forgotten and then taken back by a record's
  corrected id, a person renamed into an id a pending rename leaves): Terraform's own refusal («Moved object still
  exists»), said before the plan, the file and the address named.
- `verso r1-move` reads the state: `--state STATE.json` (`terraform state pull`'s JSON, read as `verso r1-migrate`
  reads it; `verso.ru.targets.geni.state`), which `--write` needs. A key it would move into that the state already holds is
  another resource's — moved there, the plan would destroy that one and give its place to the record moved — and is
  refused, the recipe said: a shift (№ 4 read as № 5 and № 3 as № 4, both applied) is carried one record at a time,
  from the end whose new id is free, each applied and its blocks pruned before the next. Before, `r1-move 3 4` was
  taken there and wrote moves into № 4's live keys. A key of NEW, or one it would move into, that a pending `moved` of
  a hand batch leads out of (a forget, another move not applied) is refused too: Terraform refuses the plan, the
  moved object still existing. The docstring no longer says a shift is refused as OLD still in the translation.
- `verso folds-repin --person OLD=NEW` refuses a NEW whose key a pending `moved` of a `_moved_*.tf` leads out of (a
  rename B → C not yet applied, then A → B), which Terraform would refuse at the plan.
- `verso stale-moved` reads a keyed tree whose hand batch leads out of an address it declares again (which
  `verso generate-tf` now refuses), so that the applied block can be pruned; `r1_migrate.keyed_tree(declared=False)`,
  `generate_tf.keyed_state_blocks(declared=False)`.
- `verso stale-moved` on a keyed village judges every fold, every hand-batch block and every `removed` by what the
  state reaches: the addresses it holds closed along every `moved` (the hand batches' and the tree's own state blocks'
  together, `stale_moved.reached`). A block whose source (a `removed`: its label) is reached is load-bearing though the
  state does not hold it; only what nothing in the state reaches is inert. Before, a fold whose keeper a pending
  `r1-move` carried, and a middle link of a pending chain (`r1-move 3 4` then `4 5`; a person renamed twice), were
  judged inert and pruned, and the live resource landed on a key nothing declared: destroyed.
- `verso stale-moved` on a keyed village follows the state along every hand batch — each `_moved_*.tf` but the
  tree's own, a `_moved_manual_profiles.tf` written by hand among them —, the set `verso generate-tf` and
  `verso r1-move` chain after, from one definition (`verso.ru.targets.geni.batches.hand_files`, `GENERATED`). Before,
  it read the three files of our tools alone, and pruned a fix's link the state reached through a hand file: the live
  resource destroyed. A hand file no tool of ours writes is read for reach and never rewritten.
- `verso generate-tf` on a keyed village refuses, exit 2, two hand `moved` into one address — in one `_moved_*.tf` or
  across two — and any hand `moved` the chain would write otherwise than it is written: Terraform refuses the plan
  («Ambiguous move statements»), and the chain redirected one of them silently.
- `verso r1-move` holds a block it wrote already to the state too: run again over a state that holds its target (the
  block applied since, or written over a state out of date), it is refused, the block named as written already.
- `verso folds-repin --person OLD=NEW` reads the state: `--state STATE.json` (`terraform state pull`'s JSON), which
  `--yes` needs, and a NEW whose key the state holds is refused — a person struck from `persons/*.py` and `geni.py`
  while its profile still lives, never forgotten: renamed into, the live profile would take OLD's data, where the plan
  showed a destroy before. `verso.ru.targets.geni.state` (`held`, `read`) is the reader `verso r1-move` shares.
- The fold writer of a keyed village takes no new person id that is a profile's key the state holds:
  `write_folds(held=)`, which `verso tree-conflicts --write` gives from the `terraform state pull` it reads already.
  A caller with no state — or a tree-conflicts whose state pull failed — falls back to the keys the tree on disk
  declares (`foreach.keys_declared`), which miss a person struck after the tree was last generated.
