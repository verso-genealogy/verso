- `verso stale` no longer calls the tree of a village keyed by its records' ids (`[geni] addresses = "r1"`) stale when
  it is not: for one whose hand-written `managed.tf` declares unions, or whose hand batch (`_moved_*.tf`) moves into a
  profile a fold moves into, or whose pin (`lifecycle_ignore_changes`) was lifted beside another. `verso generate-tf --output-dir` into a directory with no `.tf` reads what is kept beside
  the tree — `managed.tf`, the hand batches, the pins carried last — from the village's own `terraform/geni`. A tree
  generated where it stands does not change. A `managed.tf` or a hand batch of such a village that git does not hold
  is named: the check would pass here and fail in CI.
