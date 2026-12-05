- The tests have no `reportArgumentType` warning of pyright left: their helpers are annotated as wide as what they
  are called with, the linters' issue dicts are read as `dict[str, Any]`, a gender is `Gender.MALE` rather than its
  string. `assertions_of` takes any record-id callable (`RecordId`, as its extractors do), and
  `generate_res_name_2`'s `record_number` says the str, int or None its callers pass. No output moves.
