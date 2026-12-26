- `verso merge-plan` detaches nobody from a union whose hand-written block names, by its Geni id, a profile whose merge is
  not decided, in the place of the member it drops: the detach is a note.
- `verso merge-plan` counts a forgotten profile as merged already when a profile the plan keeps has its Geni id, though
  neither the config nor the unions say whose it was. Where the config or `--into` folds it into another
  profile, that is a CONFLICT.
- `verso merge-plan` leaves merges that go round (two profiles named into each other with `--into`) UNRESOLVED.
- `verso merge-plan` says in a note when Geni fuses a forgotten union with a kept one while the plan puts a child of it in
  a third.
