- GEDCOM: an AI's `#` notes are no longer exported by default.
- GEDCOM 5.5.1: the patronymic goes into `GIVN` alone by default; `--patronymic both` writes the `_PATR` tag too, as
  before. In 7, which declares the tag in its header, the default stays `both`.
- GEDCOM 5.5.1: no `TYPE` under a `CAST` and under a source's `REFN`. Gramps 6.0 reported each as an error and put a
  note «Records not imported» on the person or the source.
