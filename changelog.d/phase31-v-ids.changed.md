- `verso.core.records.ids.ParsedId.repeat` is text: a counted repeat's `"2"`, or a record's tag. `Token` stays the
  pair `(prefix, number)` a caller unpacks; a record's tag is asked apart (`entry_tag`, `Citation.entry_tag`) and
  `Ids.record_id` takes it as `tag=`.
- `verso <command>` says a record the ids refuse (`FormatError`: a tag named twice, a record with no sex) in one
  line, `verso <command>: <why>`, in place of a traceback; the exit code stays 1.
