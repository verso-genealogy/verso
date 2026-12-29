- `verso familio-spravochnik VILLAGE YEAR --kind rs` makes the справочник of a revision roll by Familio's РС template: one
  case of one year, a row for each person, the workbook built by the library or Familio's own file filled (`--template`).
  It reads `location_rs.csv` (the places with the years their province and district held) and `about_rs.json` of
  `familio_submissions/`, and says what is worth a look before sending: ages that do not fit, places with no link, women
  Familio would take for born in the village. `--kind mk`, the metric books, is the default ([Familio](docs/familio.md)).
- A corpus's `familio.toml` names the archives as Familio's list has them (`[archives]`) and the landlords in the
  nominative (`[landlords]`).
