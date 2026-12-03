- `person(orthography_note=…)`: a name of a book before the reform written in two orthographies by the scribe —
  «так в подлиннике» — stands NOR001 down on the person, in `dsllint` and on records JSON. The records JSON's persona
  and the review page's schema (`ui-v1.json`, with `checks = true`) have the field.
- A finding may carry an `identity` — what it is known by where its linter names it otherwise than by its params:
  `dsllint --json` prints it, `findings.new_findings` (an edit's new findings) and the advisory baseline's key read it
  in place of the params, the JSON walk's `Finding` carries it.
