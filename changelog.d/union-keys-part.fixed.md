- `union_keys.tsv` reads each source of a pin whole when its book has a part (`r1:<village>/<shelfmark>;<part>/…`, a
  roll's `archive_suffix`): the `;` between the shelfmark and the part is the id's own, not the one between sources.
  `generate-tf` refused such a village's pins as a source written twice, and `r1-move` rewrote them in pieces. The
  file's bytes do not change.
