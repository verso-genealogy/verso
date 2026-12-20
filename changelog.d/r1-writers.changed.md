- On a village keyed by its records' ids (`[geni] addresses = "r1"`) `verso moved-blocks` and
  `verso canonicalize-legacy-tf` refuse, exit 1, before reading a plan or a tree: they pair profiles by the res_name
  form, and a keyed village has no renames — a re-read name is an `update` of its key; a corrected record number,
  sex, shelfmark or year is `verso r1-move`, a shift between a record's slots is `verso verify-plan`'s
  `identity_shift`. A res_name village is as before. `canonicalize_legacy_tf.main` takes `argv`.
- `merge_plan.record_slot` reads a persona's key (`r1:…/<role><slot>`) as (record id, role); a person's id, a record's
  id alone and a union's key are no slot (None). `renamed_record` is None for a key: a re-reading moves no key, so
  `verso merge-plan` over a keyed plan never resolves a merge as a renamed record. A res_name is read as before.
- `verso stale-stubs --suggest` on a village keyed by its records' ids matches as on a res_name village: the config's
  entries and the corpus (the translation's res_names) are res_names in both modes. A key (`r1:…`) is neither asked
  about nor offered — `stale_stubs.suggest` returns None for one and skips one in its corpus, rather than reading its
  segments as a res_name's record marker.
- `verso detector` refuses a village keyed by its records' ids (the directory of `--config` or of `--plan`), exit 1,
  before it reads the plan: a keyed plan names keys, and the detector writes them into a fold's res_names and prints
  `geni_union.<label>` blocks and `terraform state mv` of labels. There a fold is written by `verso tree-conflicts
  --write` or by hand, and the state blocks of folds and unions by `verso generate-tf`. `--normalize-sort` reads no
  plan and works as before. `detector.main` takes `argv` and returns its exit code.
