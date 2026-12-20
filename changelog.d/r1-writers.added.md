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
