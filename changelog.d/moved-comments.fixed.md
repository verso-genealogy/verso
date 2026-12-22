- A `moved` or `removed` block of a hand batch (`_moved_*.tf`) is read wherever its comments stand: one on the
  opening line (`moved { # why`) or after an address hid the block from `verso r1-migrate`, `r1-move`, `r1-finish`,
  `stale-moved`, `generate-tf`, `folds-repin --person` and the fold writer. The migration's batch back could then lead
  two addresses into one, which Terraform refuses, and a rename wrote its file anew without the block. A block that
  cannot be read is now refused and named, never passed over.
- `verso folds-repin --person` and `verso stale-moved` refuse a `removed` block in a file they write anew with its
  `moved` alone (`_moved_person_ids.tf`, `_moved_r1.tf`): it was dropped without a word.
