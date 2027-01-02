- `member(confession=, confession_reason=)` and the enumeration `Confession` (`ATTENDED`, `CONFESSED_ONLY`, `ABSENT`): what a
  confession list (исповедная роспись) marks beside a name, and the reason it gives in its own words. Records JSON:
  `confession.mark`, `confession.reason`. The site shows it in the household's table; Geni, Familio, GEDCOM and the CSVs get
  nothing of it.
- The interface's schema says what a household member's «+ поле» offers and how: `menu` (columns of titled sections),
  `pairs` (the second role and whose it is), a shorter label (`row_label`) for a field of a line or a pair, and the book a
  field is offered in (`offer`'s `with` and `without`). A revision's arrival, departure and № записи are not offered in a
  confession list, nor the confession in a revision.
