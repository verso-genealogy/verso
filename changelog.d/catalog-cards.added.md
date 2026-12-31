- `ui-v1.json`: a field's type `date`; on a kind of record, `sections` (its own fields under a rule of their own), `source`
  (the shelfmark and the web page of a record that has a source of its own) and `verbs` (what each call that makes the kind
  is called, the fields it does not take, the enumeration's class that is its own). A vocabulary names its date class
  (`Vocabulary.date`).
- The books `external_sources` and `divorces` are filters of the review queue (`queue`).
- `verso.ru.records.dates`: `date_text` writes a date of the records JSON as one line of words, `date_node` reads one back;
  `verso.ru.domain.event_date` has `short_date` and `read_short_date`, which say once what the two ends of a range share
  («21–23 марта 1915»).
