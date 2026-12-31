- `ui-v1.json`: a field's type `date`; on a kind of record, `sections` (its own fields under a rule of their own), `source`
  (the shelfmark and the web page of a record that has a source of its own) and `verbs` (what each call that makes the kind
  is called, the fields it does not take, the enumeration's class that is its own). A vocabulary names its date class
  (`Vocabulary.date`).
- The books `external_sources` and `divorces` are filters of the review queue (`queue`).
- `verso.ru.records.dates`: `date_text` writes a date of the records JSON as one line of words, `date_node` reads one back;
  `verso.ru.domain.event_date` has `short_date` and `read_short_date`, which say once what the two ends of a range share
  («21–23 марта 1915»).
- `verso.ru.dsl.source`: `find_records`, `apply` and `struck` take `apart=True`, which reads and edits a file of catalogue entries
  or of divorces — the records that are no row of a metric book, a roll or a list, which it answered none of. A date is written as `EventDate(…)`
  from the object of the records JSON or from words. Without `apart` nothing changes, and the linters' findings keep their identity.
- A short date is read with prepositions as well: «с 21 марта по 3 апреля 1915».
- A catalogue entry's marital status is a catalog's word in the interface's schema (`catalog: marital`), as a household member's is.
