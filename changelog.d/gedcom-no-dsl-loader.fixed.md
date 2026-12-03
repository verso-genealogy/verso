- `verso.ru.gedcom` no longer imports the DSL's loader (`verso.core.pipeline.load`): the book order it sorts records
  JSON by is `verso.core.records.order.book_order` (still importable from `verso.core.pipeline.load`). A reader of
  records JSON that may not load DSL files — the App's records adapter — can project GEDCOM through it.
