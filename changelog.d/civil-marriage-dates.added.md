- `marriage(marriage_date=)`: the earlier wedding a civil act registers, an `EventDate`; refused outside a
  `civil=True` set and as text. The facts layer's `MarriedOn` is that day, the act's ages stay dated to the act,
  both spouses are `SurvivedUntil` the act's day (derived: they came to register it); `wedding-calendar`,
  `wedding-ages` and `date-order` read the wedding, `reconcile` dates the entry by its own day (`Dated.named`). The Geni union is married on it (no place:
  the act does not say where), the document adds «Дата брака», the CSVs say «поздняя регистрация: брак DD.MM.YYYY»
  in the comment.
- `marriage(groom_birth_date=, bride_birth_date=)`: the births a civil act writes of the spouses, `EventDate`s. The
  facts layer asserts `BornOn` of each (read by `birth-claims`), `wedding-ages` asks the age a birth makes where the
  act states none, the Geni profile is born on it, the document's partner line says «р. D.M.YYYY», the CSVs say
  «жених р. D.MM.YYYY» / «невеста р. D.MM.YYYY» in the record's comment.
- `verso fix-civil-dates FILE… [--check]`: lifts «поздняя регистрация: брак DD.MM.YYYY» (the record's comment), «р.
  D.MM.YYYY» (a spouse's comment) and «жених/невеста р. D.MM.YYYY» (the record's) into the fields, guarded by the
  Records JSON as `fix-parent-ages` is; «поздняя регистрация: рег. …, брак …» — an act dated by its wedding — is
  counted and left, since lifting it moves the act to its registration's year.
