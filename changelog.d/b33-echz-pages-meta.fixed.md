- verso-ru, `verso echz get` with a complete notes.json: a дело that names its scans by лист alone (`001.jpg` beside
  `002об-003.jpg`) is read as the binary search reads it — a bare `001.jpg` is лист 1 — where the листы such names
  hold were lost (`pages_for('1-4', …)` gave two pages of four). `verso.ru.archives.kaisa` gains `bare_folios` and
  `BARE_SHARE`, and `pages_for` and `folio_index` take `bare_is_folio`, read off the notes when it is not given: a
  quarter of the names without a page prefix must be a лист's own, so one odd spread among scan numbers reads none
  of them as a лист. The folio report of `echz notes` reads them the same way.
- verso-ru, `verso echz`: `meta` removes a notes.json of another дело (the same дело keeps its harvest); the archive
  is saved in echz_meta.json, and `notes` and `get` use it — an `--archive` naming another is refused; `get` exits 1
  when a page did not download; a missing echz_token.txt is a line, not a traceback.
