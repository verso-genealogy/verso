- `verso.core.records.ids.parse` reads a document's repeat off its kind (`…/cards~2`: kind `cards`, repeat `2`), and
  refuses with `ValueError` an id of too few or too many segments or with an empty repeat after `~`, where it raised
  `IndexError`, dropped segments or read the repeat as none. A persona's role is unescaped, as it is escaped when written.
- `Ids.record_id` refuses (`FormatError`) a number spelled as a numberless record's (`_1`): the two took one id.
- The site's `book_of` and `anchor` take a persona's id to its record's book and anchor.
