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
