- verso-ru, `verso fetch-record`: a marriage is looked for by its year in column 13 of a familio-extended sheet, as
  `verso validate-import` reads it, where it read column 14 — the groom's residence — and found none. The year
  columns are the site's `year_col_map` over the defaults (`verso.ru.importers.validation.YEAR_COLS`), so a village
  that overrides one tab's keeps the others'.
