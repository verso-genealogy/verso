- An album's stanza of `scans.toml` may declare the printed form of its book: `form = "pre1838"` — a book printed
  before the Synod's form of 1838, the whole row on one page, the day written out at the head of the names column,
  ч. 1 with a narrow column of the christening day and ч. 2 with the sureties on the same page. `zoom --col`,
  `crops --part`, `rows` and a proofsheet's `column` crop cut by its presets (`zoom --col baptism` is the new
  christening column; `name`, `parents` and `dates` land on the one names column), `--form` overrides the stanza,
  and a word that is no form is refused with the forms there are. A stanza without `form` cuts as before.
  In Python: `Stanza.form`, `stanza.form_for`, `zoom.FORMS`, `zoom.DEFAULT_FORM`, `zoom.columns_of`, a `form`
  argument to `column_window`, `resolve` and `rows.count_window`, and `cli.add_form_flag`, `cli.form_of`.
- `zoom --col` now names every form's columns (`baptism`, `couple`, `confession`, `burial` beside the usual
  ones) in its help and its choices; a column of another form than the album's is refused by the presets, exit 1,
  with the album's form's columns, where argparse used to refuse it with exit 2.
- A stanza's `form` of another kind than a string is carried as TOML wrote it rather than read as none: `form = 1838`
  is the usual form, `form = true` or a list a word the presets do not know, refused.
