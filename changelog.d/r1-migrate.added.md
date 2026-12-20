- `verso verify-plan --moves-only` (`check_plan(..., moves_only=True)`): the gate of a migration's batch — every
  resource change is to be a `no-op` (a move is one); an update, a create, a delete or a `removed` block's `forget` is
  `not_a_move`. A data source's read and the outputs (`output_changes`) are not read.
- `identity_shift`, an error of every plan: a profile keyed `r1:<record>/<role>` that an update turns into the person
  (sex, name, patronymic, surname) another key of its record had — that key updated or deleted — or whose own person
  a key of the record the plan creates takes; across records, keys that take each other's person round (a swap, a
  cycle of three or more; a chain of namesakes is none, and a swap whose one side is respelled is not seen —
  `--moves-only` refuses it in a migration). A keyed union's delete or replace is an error (a label union's delete,
  childless, stays a warning).
- `verso r1-migrate --village DIR --state STATE.json [--write]`: one batch of `moved` carrying a village's state
  (`terraform state pull`) from its labels to its records' ids. The village is translated once — its labels and its
  keys — and every managed resource of the state is followed along the config's pending `moved` (`_moved_*.tf`) to
  the label the translation declares and moved to its key; a data source is not moved; a union of the hand-written
  `managed.tf` moves to `geni_union.u["<label>#managed"]` and `managed.tf` is written as
  `locals { geni_union_managed = { … } }`, its references keyed. Every `moved` is chained with those `verso
  generate-tf` writes for the keyed tree (the folds', the pinned profiles'). Refused, exit 1, each class listed: a
  state already keyed (the village is migrated; `geni_profile.pinned_<hash>` is a keyed form), a state address with no
  pair (a module's resource among them), two into one, a pending `removed` of a state address, a block of
  `_moved_*.tf` it cannot read (a module's), a tree that cannot be keyed (a union two records share by a coincidence
  of labels: pinned in `union_keys.tsv` by hand) or does not load, a `managed.tf` that cannot be keyed, a pin naming
  another key, a migration written by half (`r1-map.tsv` or the batch back missing: restored from git, not rebuilt),
  and a migration already written whose map differs from this one's (the batch back is the first write's, against the
  config it removed). The folds'
  keeper-pin warnings are said beside. It prints the map; `--write` writes `terraform/geni/_moved_r1.tf` (sorted),
  removes the other `_moved_*.tf`, writes `r1-map.tsv` and `_moved_r1_reverse.tf.off` (the batch back, chained with
  the config it reverses to), sets `[geni] addresses = "r1"`, and writes the same bytes run again over the same
  state.
- `verso r1-migrate --write` pins in `terraform/geni/union_keys.tsv` every union built from more than one source (a
  fold of unions, a union pinned) to the key its `moved` points to — at the migration, before its apply, rather than
  after the first apply as the keys' design first had it — so that a source of a smaller key joining it later moves no
  key. A union a line already pins is left as it is; a line that names another key for it refuses the migration.
- `GeniKeys.union_sources(key)`, the keys a union's sources take; `foreach.chain_after(fixed, moves)`;
  `foreach.render_files(..., pinned_elsewhere)`; `generate_tf.keyed_state_blocks`, the keyed tree's state blocks.
