- `verso generate-tf` on a village keyed by its records' ids chains the keyed tree's state blocks
  (`_moved_consolidated_profiles.tf`, `_moved_pinned_profiles.tf`) after every hand batch beside them (each other
  `_moved_*.tf` of the tree's directory: the migration's `_moved_r1.tf`, `_moved_r1_fix.tf`, `_moved_person_ids.tf`),
  which stay as written: a fold's `moved` into an address a batch already leads into — a person's id renamed and a fold
  into the new id — points at the batch's source (the keeper → the old id → the new), where Terraform refused two
  `moved` into one address. A `moved` that cannot be chained after them (a fork, a cycle) or a batch block of no
  managed resource is refused, exit 2. A tree whose blocks share no address with a batch moves no byte.
  `foreach.chain_moved` takes `after=`.
