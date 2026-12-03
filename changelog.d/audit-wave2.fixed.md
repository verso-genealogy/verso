- `verso.ru.consolidation.batches.build` read the village's `_plan.json` and rewrote its `batches/` at import; its
  work is now `main()`, run as before by `python -m verso.ru.consolidation.batches.build` from the village. A tool
  that imports every module (an image's check, a corpus's guard) no longer has to leave it out.
- `verso verify-batch` (`verso.ru.consolidation.batches.verify`) reads the working directory when it runs, not at
  import.
- `divorce(record_num=)` and `Divorce` are typed `int | None`, as `death()` is: an act with no number was already
  written, read back and exported (an empty cell in the CSV, «none» in the facts).
