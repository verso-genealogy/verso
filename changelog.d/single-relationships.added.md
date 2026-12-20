- RLA004 (`relative_attachment_hard`, hard): a record's second relative of a relation one person has only one of, to
  the same person — two fathers of the groom, two husbands of one godmother. The first stands, each later one is the
  finding; an unnumbered «восприемница» and «восприемника №2» are one godmother. A reference that settles on no one is
  RLA001's and is not compared. In a marriage, the bride's husbands and the groom's wives are late by construction (the
  living spouse is the other party): a widow may name several late husbands, and the rule counts none of them (the
  translator wires the first to the bride; a later one, and a groom's late wife, stay profiles with no edge). The
  rule runs on records JSON too (`on_json`) and refuses a hosted write. A corpus that holds such a record fails
  `dsllint` until one of the two is corrected; the corpus this release was measured on holds none.
- `ui-v1.json`: an enumeration's members carry `single` where the plugin's hints name the members one person has one
  of (`single` of `[enums.<name>]`; a member the enumeration lacks is refused, `records.ui.unknown_member`).
  `relationship` names father, mother, husband and wife; the in-laws, the step- and foster relations and the
  children stay many. RLA004 reads this one fact, and the review page is to.
