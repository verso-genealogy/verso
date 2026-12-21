- `verso folds-repin --village V --person OLD=NEW [--yes]`: a person's id renamed, in a village keyed by its records'
  ids (`[geni] addresses = "r1"`), where the id of a person with a `geni()` entry is its profile's key and is frozen
  once applied. It lists every string literal of `persons/*.py` and `geni.py` that is the id (`person()`,
  `different()`, `geni()`, a list naming the profile) — a mention's slug and an implied pin stay —, checks NEW as the
  loader checks an id, and with `--yes` rewrites them and writes
  `moved { from = geni_profile.p["OLD"] to = geni_profile.p["NEW"] }` into `terraform/geni/_moved_person_ids.tf` (sorted,
  chained after the other `_moved_*.tf`, the same bytes run again). A person keyed by its persona (no `geni()` entry)
  moves no key and gets no `moved`, and the command says so. Refused, exit 1, nothing written: a res_name village, an
  unknown OLD, a NEW taken or no id, a fold pending (`moved=True`), a pinned profile, the migration's batch pending,
  `familio_kin.py` or `terraform/familio/` naming OLD, a `moved` that cannot be chained. The stale slugs' rewrite (no
  `--person`) is as before: a slug is no key, in either addressing.
- `verso r1-move --village V OLD NEW [--write]`: a corrected record's id (its number, sex, shelfmark or book's year) or
  a mention's (its slot), in a village keyed by its records' ids, carries the keys that grew from it. The DSL says NEW
  first; the village is translated and keyed with its folds as they will be written — every string literal of
  `persons/*.py` and `geni.py` naming OLD (a mention, an `implied(…)` record, a keeper) and every pin of
  `union_keys.tsv` naming it (its key, its sources) rewritten to NEW, `#` notes kept. Each key under NEW — the record's
  mentions' profiles, its document, its unions `<record>#<kind>`, a mention's own union `<record>#<role>`, a persona a
  pending fold names — gets `moved { from = <the key under OLD> to = <the key> }` in
  `terraform/geni/_moved_r1_fix.tf` (sorted, chained after every other `_moved_*.tf` and the keyed tree's state blocks,
  the same bytes run again); a fold's profile, keyed by its person's id, does not move; an unpinned fold of unions takes
  the smallest of its sources' keys as they read before and after. Without `--write` it prints the blocks and the
  literals. Refused, exit 1, nothing written: a res_name village, an id of neither level or the two of different levels
  (or the same), the migration's batch pending, OLD still in the DSL (a slot another mention took included), NEW not in
  it, a key another `moved` already leads into, a `moved` that cannot be chained, a tree that cannot be built (a
  `geni_union`'s `union_names` spelling the old number is corrected by hand: they are labels).
- `verso.core.folds.load.reading({path: text})`: inside it a load of the folds (`persons/*.py`) and of `geni.py` reads
  each file given as its text, every other from the disk (`fold_source`) — a tool translates the folds as it will write
  them before it writes a byte. `keys.parse_union_keys(text, path)` reads `union_keys.tsv`'s text;
  `r1_migrate.keyed_tree` is the keyed translation `verso r1-migrate` and the recipes share.
- `verso r1-forget --village V KEY… [--write]`: a key gone from the translation of a village keyed by its records' ids
  (a record removed from the DSL, two unions folded into one) let go of, its Geni resource kept: for each KEY
  `moved { from = <type>.<l>["KEY"] to = <type>.absorbed_<12 hex> }` and `removed { from = <type>.absorbed_<12 hex>
  lifecycle { destroy = false } }` (Terraform takes no `removed` of an instance key), in `_moved_r1_fix.tf` beside
  `verso r1-move`'s blocks, chained and sorted as they are. The type is the key's: `#` a union's (a card's `#scan-<n>` a
  document's), a record's or a record set's id a document's, a mention's (a household's `…/head`) or a person's id a
  profile's. Without `--write` it prints the blocks. A key forgotten already is left as it is (the same bytes run
  again). Refused, exit 1, nothing written: a res_name village, a key of no such form, a key still in the translation
  (a resource it declares, or a persona a fold absorbs), the migration's batch pending, a tree that cannot be built, a
  `moved` that cannot be chained (a key another `moved` takes elsewhere).
