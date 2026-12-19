- `verso.core.targets.geni.address`: a Geni resource's address in either of its forms, written and read in one
  place — the label of the past (`geni_profile._1913_01_30_x`) and the key of a `for_each` block
  (`geni_profile.p["r1:…"]`, the key an HCL string). `render`, `ref`, `hcl_string`, `parse`, `from_change` (a plan's
  `resource_changes[]`), `from_state` (a state's `instances[]`), `name_of`, and the labels a move leaves:
  `absorbed_<hash>`, `pinned_<hash>`. Nothing calls it yet: what a corpus writes does not move.
