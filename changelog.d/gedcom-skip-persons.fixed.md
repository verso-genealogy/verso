- An export of a village that writes its folds in the new form holds `persons.json` (persons-v1) beside `index.json`,
  and three readers took it for a file of records: `verso export-gedcom --records` refused the export («not a
  records-v1 file»), `verso site` failed on it, and `verso records-schema --validate` reported it invalid. They now
  pass it by. `verso.core.pipeline.records.NOT_RECORDS` names an export's files that hold no records beside its year
  directories, and `record_files` lists the rest; in a year directory a file of either name is a book like any.
