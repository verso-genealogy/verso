- `verso folds-migrate --check` held a config's `profile_move_list` to the adapter's as written. A config that writes
  it by hand, in part or not at all, failed, though the translator folds alike: it adds every `profile_names` string
  to the list. The check now compares what the translator folds by — the merged list with its spelling aliases and
  its index of stripped names — not the order or the number of entries written.
