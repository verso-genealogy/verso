- On a village keyed by its records' ids (`[geni] addresses = "r1"`) `verso moved-blocks` and
  `verso canonicalize-legacy-tf` refuse, exit 1, before reading a plan or a tree: they pair profiles by the res_name
  form, and a keyed village has no renames — a re-read name is an `update` of its key; a corrected record number,
  sex, shelfmark or year is `verso r1-move`, a shift between a record's slots is `verso verify-plan`'s
  `identity_shift`. A res_name village is as before. `canonicalize_legacy_tf.main` takes `argv`.
