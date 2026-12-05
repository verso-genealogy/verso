- `verso build-batches` (`verso.ru.consolidation.batches.build`): the village's review batches rebuilt from its
  saved plan, run from the village as `python -m verso.ru.consolidation.batches.build` was (which still works), or
  given `--village DIR`. Its arguments are now read: `--help` prints the usage and an unknown argument exits 2,
  where before either rewrote `batches/`. No byte of its output moves.
