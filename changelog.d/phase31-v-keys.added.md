- `[geni] addresses` in a village.toml: `"res_name"` (not written) or `"r1"`; anything else is refused.
  `verso.core.corpus_data.addresses_mode`. In `"r1"` mode `verso generate-tf` computes the key of every Geni
  resource the translation declares, from the records' ids (`verso.ru.targets.geni.translator.keys.GeniKeys`):
  a fold's canonical (of a `geni(…)` entry) its person's id, every other profile its persona's id whether or not
  `persons/` names it; a union `<record id>#<kind>`
  (`#parents`, `#couple`, `#family-3` …: a roll's union by exactly the members whose names its res_name label is
  built from, in the label's order, a fold's by the members its partners are), the
  key `terraform/geni/union_keys.tsv` pins for one of its sources where there is one; unpinned, a union one file
  merged from several records by a coincidence of labels is refused, and a fold of unions takes its sources'
  smallest key, numbers compared as numbers. A key or a source on two lines of `union_keys.tsv` is refused; a document its record's id. A resource it cannot key (a duplicate key, a canonical
  no person reaches, an appearance minted twice) stops the command with exit 2 before anything is written. With
  the switch off no byte moves.
- In `[geni] addresses = "r1"` mode `verso generate-tf` writes the keys: every generated file keeps its name and its
  resources' bodies, as one `locals { geni_<type>_<file stem> = { "<key>" = { … } } }` per type, a reference to a
  profile of the module `geni_profile.p["<key>"].id`; a new `resources.tf` declares the three resources,
  `geni_profile.p`, `geni_union.u`, `geni_document.d`, each a `for_each` over the `merge` of its type's locals
  (`local.geni_union_managed` of a hand-written `managed.tf` with the unions), one `try(each.value.<attr>, null)` an
  attribute; a body with an attribute the list does not have is refused (exit 2). A profile with `lifecycle { ignore_changes }` is refused in this mode (exit 2). In a union's lists only
  `"profile-<digits>"` is a Geni id there; the res_name mode reads ids as before. `resources.tf` is removed when a
  tree goes back to res_name addresses.
- `RecordIds.document(record_set)`: a record set's id as the records JSON names its document; `RecordIds.walk`
  takes the file's path in its village (`file=`).
- In `[geni] addresses = "r1"` mode the folds' state blocks are written in keys, by a full run (a `--year`
  run writes none, as in the res_name mode): a fold with `moved` moves its keeper's
  profile (`geni_profile.p["<persona id>"]`) onto the person's (`geni_profile.p["<person id>"]`), and every other
  source — every source of an `adopt_external` fold — is moved out to `geni_profile.absorbed_<12 hex>` and
  `removed { destroy = false }` there (Terraform refuses a `removed` of one instance). A fold's `keeper` may be
  written as the id of the person's mention in such a village. A profile with `lifecycle_ignore_changes` is a
  resource of its own, `geni_profile.pinned_<12 hex>`, every reference to it so; `_moved_pinned_profiles.tf` moves
  it there from `geni_profile.p["<key>"]`, and back when its pin is lifted. Every `moved` written is chained
  (`foreach.chain`): one that would share its `to` with an earlier one points at that one's `from` (a lifted pin of a
  folded profile goes `pinned_<12 hex>` → its keeper → the person); a fork or a cycle stops the command (exit 2).
  `GeniKeys.minted_key`: the key a res_name's appearance had before a fold.
- In `[geni] addresses = "r1"` mode a record set's document (a name list) is never keyed by a counted set id
  (`<book>~2`, a second untagged set of its book, which moves when a set is inserted before it): `verso generate-tf`
  stops (exit 2, `geni.keys.counted_list`) naming both sets, and the set new to the book states `tag=`.
  `RecordIds.counted_after(record_set)`: the book's first untagged set a counted set was counted after;
  `RecordIds.site(record_set)`: its file and the name the file binds it to.
- In `[geni] addresses = "r1"` mode no resource's key — a profile's persona, a union's source, a record's document —
  is built on a counted record id (an untagged repeat's `~k`, a numberless record's `_k`, k ≥ 2, which moves when a
  record of its number is inserted before it, a tagged set's records among its book's too; a folded source keys
  nothing, its fold's state blocks naming the address it had): `verso generate-tf` stops (exit 2, `geni.keys.counted_record`) naming every such
  record by file and line with the record that holds the first of its key, and the record new to its group states
  `tag=` (REP001; `verso r1-rekey --write` writes every tag). `RecordIds.counted()`: those records;
  `RecordIds.walked(record)`: its file and the file's records.
- In `[geni] addresses = "r1"` mode a `--year` run translates the whole village as a full run does — its ids, keys,
  references and `resources.tf` are the full run's (a card, whose book states no year, is counted among every year's
  cards; a year's unions and folds reach profiles of other years) — and writes of it the files a res_name year run
  writes (`mk_`, `rs_`, `ext_`, `list_` files of its years) and `resources.tf`; a stale file a full run would not write
  is merged by none. Such a run with `--strict` fails on a file of any year that fails to import. A key held twice
  is checked twice: within a run by `GeniKeys` (a duplicate key stops `verso generate-tf`), and across the maps
  `resources.tf` merges — the generated files, a hand-written `managed.tf`'s `local.geni_union_managed` — by
  Terraform: per type `resources.tf` lists the merged maps' keys once (`local.keys_of_<type>`) and an output `<type>_keys_once = true` holds the precondition that none
  is held twice, so `terraform plan` fails naming them and the maps that hold each. A map that holds one key twice
  itself — a hand-written one; `GeniKeys` refuses it in a generated one — Terraform keeps the last of silently, and no
  precondition sees it. The outputs are a plan's only change on their first apply;
  `make tf-apply`'s gate and `make tf-drift` read resources alone.
