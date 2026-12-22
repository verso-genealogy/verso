- `verso.core.records.ids.parse` reads a document's repeat off its kind (`…/cards~2`: kind `cards`, repeat `2`), and
  refuses with `ValueError` an id of too few or too many segments or with an empty repeat after `~`, where it raised
  `IndexError`, dropped segments or read the repeat as none. A persona's role is unescaped, as it is escaped when written.
- `Ids.record_id` refuses (`FormatError`) an id a second record would take: numbers spelled alike — a numberless
  record's (`_1`), a sex written into the number (`m` + `12`, `m12`), one number in two Unicode forms — took one id.
- The folds' check of a mention a record implies names the persona as `persona_id` does.
- The site's `book_of` and `anchor` take a persona's id to its record's book and anchor.
