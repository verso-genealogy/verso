- An album's stanza of `scans.toml` may declare the printed form of its book: `form = "pre1838"` — a book printed
  before the Synod's form of 1838, the whole row on one page, the day written out at the head of the names column,
  ч. 1 with a narrow column of the christening day and ч. 2 with the sureties on the same page. `zoom --col`,
  `crops --part`, `rows` and a proofsheet's `column` crop cut by its presets (`zoom --col baptism` is the new
  christening column; `name`, `parents` and `dates` land on the one names column), `--form` overrides the stanza,
  and a word that is no form is refused with the forms there are. A stanza without `form` cuts as before.
  In Python: `Stanza.form`, `stanza.form_for`, `zoom.FORMS`, `zoom.DEFAULT_FORM`, `zoom.columns_of`, a `form`
  argument to `column_window`, `resolve` and `rows.count_window`, and `cli.add_form_flag`, `cli.form_of`.
