- **`verso names pairs`** rewrites a names layer's `patronymics.tsv` from a row a spelling to a row a pair, the son's spelling beside
  the daughter's. It asks every lookup before and after, and writes nothing when an answer would move.
- `verso.ru.naming.pairs`: the pair (`PatronymicPair`), which two spellings are one (`paired`) and an edit of a table of pairs
  (`edited`), with no file read or written. `FilesLayer.pairs()` reads a layer's patronymics as pairs, whichever form its file
  has, and `FilesLayer.put_all(…, unpin=…)` takes pins out and writes others in one edit.
