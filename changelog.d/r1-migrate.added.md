- `verso verify-plan --moves-only` (`check_plan(..., moves_only=True)`): the gate of a migration's batch — every
  resource change is to be a `no-op` (a move is one); an update, a create, a delete or a `removed` block's `forget` is
  `not_a_move`. A data source's read and the outputs (`output_changes`) are not read.
- `identity_shift`, an error of every plan: a profile keyed `r1:<record>/<role>` that an update turns into the person
  (sex, name, patronymic, surname) another key of its record had — that key updated or deleted — or whose own person
  a key of the record the plan creates takes. A keyed union's delete is an error (a label union's, childless, stays a
  warning).
