- `tag=` on every record and record set of the DSL: a repeat of a number states its own mark, and its `r1` id
  is cited by it (`…/birth/m1~февр`, `…/m_a`, a set `<book>~<tag>`) instead of the counted `~k`; the first of a
  group states none and keeps its id. A tag is short text without `%`, `/`, `~`, `;` or a space, not all digits.
- `[records] r1_tags = true` in a village.toml: the village's godparents are named by sex in their ids —
  `godfather`, `godmother`, the second of one sex `godfather2` — by `gender=` where the call states it, else by
  the slot (1 and 3 a man, 2 and 4 a woman), never by the names' dictionary. The records JSON's `role` and
  `slot` stay the slot's. `RecordIds.for_village`, `RecordIds.persona`, `Ids.persona` name a persona so.
- `verso r1-rekey --village DIR [--write]`: the tags a village's repeats take (a book numbered by the month by
  the month, `февр`; else the letters, `b`, `c`), the `gender=` of every godparent the record holds as of the
  other sex than the slot's, and the map of every id that moves (`old_id<TAB>new_id`, on stdout). `--write`
  writes the DSL by its calls, the mentions of `persons/*.py` and `[records] r1_tags = true`; a file it cannot
  match call for call, or one that does not load, refuses the village and nothing is written.
- Linter `repeats`, hard, on only where the village says `[records] r1_tags = true`: REP001 a repeat of a number
  with no tag, REP002 one tag twice in a group, REP003 two record sets of one book without their own tags,
  REP004 a godparent the names' dictionary reads as of the other sex than the slot's, with no `gender=` (a
  quick fix writes it).
