- `tag=` on every record and record set of the DSL: a repeat of a number states its own mark, and its `r1` id
  is cited by it (`…/birth/m1~февр`, `…/m_a`, a set `<book>~<tag>`) instead of the counted `~k`; the first of a
  group states none and keeps its id. A tag is short text without `%`, `/`, `~`, `;` or a space, not all digits.
- `[records] r1_tags = true` in a village.toml: the village's godparents are named by sex in their ids —
  `godfather`, `godmother`, the second of one sex `godfather2` — by `gender=` where the call states it, else by
  the slot (1 and 3 a man, 2 and 4 a woman), never by the names' dictionary. The records JSON's `role` and
  `slot` stay the slot's. `RecordIds.for_village`, `RecordIds.persona`, `Ids.persona` name a persona so.
