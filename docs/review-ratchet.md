# The review ratchet

**English** · [Русский](review-ratchet.ru.md)

One flag says whether a record has been read against its scan, and a list says which unread
records are already on Geni (`verso.ru.dsl.records.reviewed`, `verso.core.ratchet`).

## `reviewed=`

`reviewed=False` holds a record off Geni and out of the facts layer, on every record type. It is
resolved innermost-first — the record, its `page(…)`, its record set (`birth_records(…,
reviewed=…)`, `census_records(…)`, …) — and defaults to `True`. Where the flag is written decides
how it is dropped:

- on the record (`birth(…, reviewed=False)`) — dropping it makes the record visible and mints its
  profiles;
- on a page (`page("341об", reviewed=False, …)`) — reviewing one record of the leaf writes an
  explicit `reviewed=True` on it, and the last one removes the page's flag and every explicit
  `True` with it;
- on the record set — dropped the same way, record by record.

A divorce takes the flag too (`divorce(…, reviewed=False)`, `divorce_records(…, reviewed=False)`). It reaches no Geni document, so the list never names one — the facts layer reads it once it is reviewed; held, it is `held` in the
records JSON and left out wherever only the reviewed records are read (`tables(…, reviewed_only=True)`).

RVR001 flags a `reviewed=` restating the value it would inherit.

## The list

A corpus can hold records that reached Geni before they were read. Each village's
`unreviewed_on_geni.tsv` lists them by fingerprint; an unreviewed record reaches Geni only while the
list names it unchanged, and a new one is held.

- **The fingerprint** is the AST of the record's call without `reviewed=`, of every call around it
  without its records or flag, and of the file's module-level assignments (`DEFAULTS`): formatting
  and comments do not count; a changed name, number, date, лист or default does; a change of the
  translator does not.
- **A listed record edited without being reviewed is held** — its profiles would leave the tree and
  the next plan destroy them — so `verso review-ratchet --village V` fails («changed»). Review it, or revert
  the edit.
- **Or rebind it**: `verso review-ratchet --village V --rebind FILE` repoints each «changed» line of the file at
  the held record with its own call, number, sex and лист, one line to one record, and refuses
  anything else.
- **The list only shrinks.** A line whose record is reviewed is struck (`--prune`); a CI check with
  `--base REV` fails a line the base commit's list lacks. `--seed` writes a village's list once,
  from Terraform state.
- **A record taken back** — one counted as read that was not, marked `reviewed=False` after the
  fact — is already on its way to Geni: the base commit held it reviewed. `--extend` adds to a
  list that exists the records taken back that Terraform state holds, and keeps the lines it has;
  `--records TSV` narrows it to the records whose r1 id opens a line of the file, `--report TSV`
  writes what it decided for each, and `--dry-run` writes no list. A village with no Geni tree of
  its own names its records with `--records`, and every one is listed: the list then keeps on the
  translation what the other targets publish from it and what the folds name. `--base` accepts such
  a line when the base commit's source prints its record the same and states it reviewed.
- **A card is listed apart.** A catalogue card (`wwi_record`, `wwii_record`, `criminal_record`) is
  no row of Verso's; the ratchet fingerprints it in a walk of its own, so no row's print moves. Its
  document is its first scan's. A name list's entries share the list's document — a held entry
  would take its line out of the document's text — so `--seed` and `--extend` list them all or none.
- **Familio's list.** `unreviewed_on_familio.tsv` names, the same way, the unreviewed records already
  on Familio: a record on it reaches Familio's translation (the projection, its folds and the facts it
  reads) and is held from Geni's. `--target familio --extend --records TSV` writes it, for the records
  named only (`--seed` is refused): a record is on Familio when it names a kin Familio's state holds, or a
  fold rests on it. The folds' readers read it in a village with no Geni tree; the check, `--prune`,
  `--drop`, `--rebind` and `--base` take every list a village has, and a review strikes its line off
  both. A line the base commit's Familio list lacks is accepted only for a record taken back, from the
  list's first line.
