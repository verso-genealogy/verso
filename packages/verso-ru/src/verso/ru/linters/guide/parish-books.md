# DSL linter rules — a parish book's births, marriages and deaths: parents, the dead and their kin, sureties, relatives

Part of the linters' guide ([`../CLAUDE.md`](../CLAUDE.md): what a finding is, and the index of every
check); its sections moved here verbatim.

## `parent_status` — PSA001–PSA004

**Hard**: the corpus reached 0 findings, so a new one fails CI.

- **PSA001**: parent and child state DIFFERENT сословия — a ясачный child of a landlord's serf.
- **PSA002**: one of them omits `status=` and so inherits a different estate from
  `RecordDefaults`. Birth children and deceased children are exempt: `Birth`/`Death.__init__`
  derive their сословие from the parent via `statuses.child_status_for`, and bare `PEASANT`
  is compatible with qualified peasant estates.
- **PSA003**: newborn given an adult `..._MALE` instead of a `..._SON`.
- **PSA004** (hard from birth): husband and wife only — one states an estate,
  the other omits `status=` and the book's default names NONE («крестьянка» beside
  «крестьянин вотчины г-на Ноздрева»). Bare PEASANT under-specifies, which is harmless
  for a child (derived from the parent) and is why PSA001/PSA002 accept it; nothing
  derives a wife's estate, so on the default she loses it. First run: most of the findings sat in one
  village's early books (mothers, and a few deceased wives); a few more once «крестьянин
  отчины гг. Головлевых» became a catalog constant the rule could read (merged into
  GOLOVLEV_PEASANT). Fixed by `status_mother=` in the
  book's `DEFAULTS` — the wife written as her husband's: «жена крестьянина вотчины г-на
  Ноздрева» — and an explicit `status=` where one book holds a second wording (земской,
  the Горелово state peasants, the priest's wife «жена священника»).
  A временнообязанный and a крестьянин собственник (`TEMP_OBLIGED_PEASANT_MALE`,
  `PROPRIETOR_PEASANT_MALE`) read as plain PEASANT (`ESTATE_ALIASES`): a stage
  of land tenure after 1861, not an estate, so the wife on «законная жена крестьянина» is
  right. Without the alias the constant made many mothers of one village's 1870s books PSA004.
  `GOSUDARSTVENNYJ_PEASANT` reads as `STATE_PEASANT`: two names the catalog
  gives one estate, spelled alike; the wives and children (`STATE_PEASANT_LEGAL_WIFE`,
  `_WIFE`, `_SON`, `_DAUGHTER`) exist under the second only, and read by prefix a
  husband on the first and his wife on the second were PSA001.

**A finding is worded for the review page**: the person by role and name, both
statuses in their words, and the fix — the stated estate in the silent person's sex, as
words and constant, when the catalog holds it (`status_words.counterpart`): «[PSA004] У мужа
(Иванъ Петровъ) сословие не указано — по умолчанию книги он просто «крестьянин», а
умершая (Марія Сидорова) — «казенная крестьянка». У супругов одно сословие: укажите
мужу «казенный крестьянин» (KAZENNYJ_PEASANT_MALE).» Until then it said «у муж не указан
status=, и RecordDefaults даёт PEASANT_MALE — без сословия». What a status says, and how a
person is named, live in `checks/status_words.py`, shared with `residence_title`.

**The book's own words count as written** (`packages/verso-ru/src/verso/ru/linters/checks/file_bindings.py`):
`defaults=DEFAULTS` bound at the top of the file, and a status constant the file defines
itself (`GORELOVO_PEASANT = "…"`, read as its string; it shadows a catalog constant of
the same name, as it does when Python runs the file). Every Глуповы Горы file writes
both, and no other village; until it was fixed PSA ran there with no defaults and no
statuses at all, and hid two PSA002 (a priest's wife on «крестьянка»). VSR001, CSR001,
ULC, RTV and `single_line_calls` read `defaults=` through the same helper.

**«вотчины X» names owner X — in PSA only.** The Глуповы Горы books never write
«помещика»; `estate_of` reads only that, so PSA reads the surname closing «вотчины …»
(or the 1850s «отчины …») itself (the rest — г-на, гг., дворянина, малолетных детей, наследников — is honorific).
It is deliberately NOT in `estate_of`: estate-conflicts would then read the estate
changing hands (Тентетниковъ → Ноздревъ 1787, Ноздревъ → Головлевы 1821/22) as one person
holding two — Глуповы Горы had several, almost all of them that handover, which is
evidence of nothing.

Exempt estates skip a pair, but along two different axes. **Military** is exempt on both:
conscription pulled a man out of his father's estate, and our own constants say it did NOT
pull his wife out of it (`YASAK_SOLDIER_WIFE` → YASAK_PEASANT), so a soldier beside a
peasant wife is the model working. **Clergy** is exempt only between GENERATIONS — a rank is
not a fiscal estate and father and son routinely differ — but NOT between spouses: духовенство
was a closed estate whose wives belonged to it, and the books name them by the husband's rank
(«жена пономаря», «попадья», «дьячиха»), never «крестьянка». So the husband↔wife pairs (birth
father~mother, death муж~умершая) compare clergy while parent~child pairs skip it —
`SPOUSE_EXEMPT_ESTATES` drops `CLERGY_ESTATES` from `EXEMPT_ESTATES`. That split is what caught
a пономарь's wife who carried the parish «законная жена казенного
крестьянина» default. `ESTATE_ALIASES` folds POPADIA/DYACHIKHA/HIEREUS onto the rank each names,
so the wife's own word never reads as a rank of her own.

**Free text is read by its words**, with the `estate_of` that `estate-conflicts` uses, when
either side of a pair is a string no constant spells («дворовый человек помещицы Лукерьи
Кузьминичны Маниловой», «вдова мещанка», «однодворец»). It used to be skipped — and with it the
child the book's default made ясачный beside such a parent, which is exactly the error the
check exists for: the findings of its first run, every one a
statusless child or wife on the parish default. Two readings are deliberate:

- **A солдатка is compared by the origin her status names.** «солдатская жена из крестьян
  помещика X» kept X's estate (the reading `YASAK_SOLDIER_WIFE` → YASAK_PEASANT already
  encodes), so her child on the ясачный default is flagged; a bare «солдатка» names no estate
  and contradicts nobody. Military on the other side stays exempt.
- **An owner is matched by family, given name and the first four letters of the
  patronymic**: the books write «Демьяна Назаровича» and «Демьяна Назарова» Манилова for
  one man. Two owners of one family with different given names still differ, as their
  constants do. A bare «дворовый человек» names no owner and under-specifies any landlord.

**A landlord's дворовый and his крестьянин are one сословие**: the books
style one household either way — a man is «дворовый» in one book and «крестьянин» in another,
his wife and daughters «крестьянка», «крестьянская дочь» beside him. So
`estates_compatible` reads `X_DVOROVY` as `X_PEASANT`; the owner must still agree. That retired
5 PSA001 and made the constant path agree with the words, which `estate_of` already read that
way. Two PSA001 remain, both two owners of one family (a son of one owner's serf beside the
other's дворовый).

The words are coarser than the constants (ясачный ~ экономический are one `state`), which is
why constant↔constant pairs keep their own comparison: they are the only ones that can tell
those apart.

## `deaths_residence` — DRA001, DRA002

- **DRA001**: deceased and relative explicitly in DIFFERENT villages — one household, two residences.
- **DRA002**: a relative's `residence=` repeating the deceased's — the deceased keeps it in
  the DSL, the relative's copy is derived by `Death.__init__`.

## `deaths_relatives` — DRL001

A `death()` naming MORE than one relative. `add_death_records` emits `relatives[0]` ONLY;
the rest vanish with no profile, no union, no doc mention.

This is a guard on a latent limit, not a rule about the sources: no such record exists
today. Delete it together with the limit if the translator ever grows real multi-relative
support — the hard part there is making the 2nd parent `partner_2` of the SAME union, not
a second parent union.

## `deaths_burial_date` — DBD001, DBD002

- **DBD001**: the burial precedes the death.
- **DBD002**: a day its month does not have (31 November; 29 February outside a leap year).
  An impossible day is reported INSTEAD of DBD001, which it would always trip too: 31
  November is later than every November burial.

Asks at authoring time what `verso facts --check date-order` asks after generation. On its first run
that check found eight such records; six were fixed and two declared, and run
against the files as they stood before that this check reports all eight — seven DBD001,
one DBD002 — and nothing after. It gates at zero, not baselined.

Its first corpus run found four more that `date-order` could not: a burial one or two days
past its month's end, «29» February in a non-leap year and «31» June. Each falls AFTER its
death, so no ordering broke. All four read the same on the scan, so they are the book's own
and are declared, not changed.

Every one of the eight was a DSL shape, not a slip of arithmetic: a swapped day pair
(`death(1, M, 9, 8)`); a month override on the wrong side (`d_month=Month.SEPTEMBER` inside
an AUGUST block, so `b_month` inherits AUGUST); a next-month burial never stated
(`death(57, F, 31, 1)` in AUGUST — wants `b_month=Month.SEPTEMBER`); and the one DBD002, a
record under the wrong month block. So the check resolves months **the way
`death_month_year()` does**: the block fills `d_month`/`b_month` only where they are None,
an explicit `None` inherits, and an override on one side leaves the other on the block. A
month it cannot read as `Month.X`, or a `death_month(None, …)` block, orders nothing.

The comparison is `FactDate.definitely_before`'s: a burial with no day covers its whole
month; `b_day=0` is an empty column, not day nought. February is **Julian** before 1918,
where 1800 and 1900 are leap years; a record whose year cannot be read allows the 29th.

**The year boundary is flagged, deliberately.** A `death()` has ONE `year` for both dates —
there is no burial counterpart of `birth(k_year=)` — so death 31 December, burial 2
January cannot be stated: `b_month=Month.JANUARY` dates the burial eleven months BEFORE
the death, and that is what the CSV and the facts layer read. Staying silent would only
move the finding downstream. The message says to leave the out-of-year date undated and
state it in `comment=`; a December block never advises `b_month=Month.JANUARY`. A `b_year=`
kwarg is the real fix — build it with the first such record, of which the corpus has none.

`source_date_error="…"` on the record stands BOTH codes down: re-read on the scan, the book
itself buries first («померъ 9 | погребенъ 8»). An empty
string is no reason, as in `Death` and the facts layer.

## `marriage_residence` — MRA001

A party and their own parent with explicit DIFFERING villages — one household before the
wedding. Implicit sides are never compared; clergy-safe.

## `witness_side` / `witness_side_advisory` — WSD001–WSD006

Whom a wedding's поручитель stood surety for, declared on the person:
`witness3=person(…, side=Side.BRIDE)`. Часть 2 lists the sureties «по женихѣ» and «по
невѣстѣ». The slot (`witnessN`) is part of the res_name on Geni, so a side is NEVER
expressed by renumbering slots. A witness without `side=` is one whose side the record
does not say.

- **WSD001** (hard): `side=` anywhere but a marriage's `witness1..6` — a groom, a bride,
  the clergy, a relative, a godparent. Nothing reads it there.
- **WSD002** (hard): `side=` contradicts the same witness's `comment=` words.
- **WSD003**: the side is in words — a witness's `comment=` names it while `side=` is
  missing (declare it) or already says the same (drop the words: the Familio export
  writes them from `side=`), or the record's `comment=` names sides («поручители 1 и 2 —
  по женихе, 3 и 4 — по невесте») while a witness lacks `side=`. Reads «по жениху /
  женихе / женихѣ», «по невесте / невѣстѣ» and «со стороны жениха/невесты». A side named
  only in a `#` comment is out of reach: comments are not in the AST.
- **WSD004**: in one record some witnesses carry `side=` and some do not.
- **WSD005**: a groom's surety in a later slot than a bride's. The books write the groom's
  first, so look at the reading again — but never renumber an applied slot to fix it.
- **WSD006**: more than three sureties for one side; the Familio справочник has three
  columns per side.

Hard and advisory are two registry entries from one module, because the registry sets
severity per linter. The hard pair gated at zero from birth; the advisory four
go through the baseline ratchet.

## `relative_attachment` — RLA001–RLA004

How a `relative()` attaches to the subject its `relationship_ref` names. RLA001–RLA003 are
advisory (no finding is a mechanical fix); RLA004 is hard (`relative_attachment_hard`).

- **RLA001**: the ref does not attach — it names a slot the record lacks, or one the
  TRANSLATOR never resolves, so the relative is emitted with no relationship edge. Note this
  is deliberately stricter than `relationship_ref`, which only checks spelling against an
  allowlist. It found 44 sites, all since fixed: 41 unnumbered «восприемница» (rewritten to
  «восприемника №N»), and 3 that needed the translator to learn a ref it had never wired —
  «мать» (a relative of the mother, in незаконнорождённые births) and the new «поручитель №N»
  (a relative of a wedding поручитель, which a record had been spelling
  «восприемника №6» because marriages had no vocabulary for them).
- **RLA002**: the subject's patronymic cannot come from the father relative's name. Compares
  stems, not exact suffixes — Иона yields both «Ионична» (our rule) and the «Ионовна» the
  books write, and that is not a contradiction. `STEP_FATHER`/`FOSTER_FATHER` are never
  compared: a stepdaughter's patronymic legitimately names another man.
- **RLA003**: father and child surnames that cannot both be right (feminized for a daughter).

NOT checked, and deliberately so: **spouse** surnames. A HUSBAND/WIFE relative whose surname
does not feminize to their partner's looks like an error but is the norm — these books
routinely record a married woman under her MAIDEN surname (a widow named with her father's
surname beside her late husband; two sisters of one family in one birth, one of them married).
Both corpus findings of the spouse-surname check that briefly existed (it was called RLA004 then,
before the public history; the code names another rule now, below) were that convention, so the
check was removed rather than baselined. Do not re-add it without a rule that separates a
maiden name from a wrong one.

When the SOURCE itself disagrees — a patronymic or surname that cannot come from the relative
the same entry names, verified against the scan — declare it on the record with
`marriage(..., source_kin_error="…")` and RLA002/RLA003 stand down, the way `source_date_error`
works for `date-conflicts`. The reason is free text and never reaches terraform. RLA001 is NOT
silenced by it: whether a ref resolves is our modelling, not the scribe's.

A surname missing on ONE side is silent in RLA003 — that is derivation territory
(`Death.__init__` already fills the deceased's from a FATHER/HUSBAND relative;
marriages and births do not yet), not a contradiction between two stated readings.

**RLA004** (`relative_attachment_hard`, hard from birth): two relatives of one relation that a person has
only one of, to the same person — two fathers of the groom, two husbands of the second godmother. Which
relations are single is `single` of `[enums.relationship]` in `records/ui-hints.toml`, written into
`ui-v1.json` (`"single": true` on its members), and read from there by the check and its on_json rule (the
review page is to read it too, in its next release): father, mother, husband and wife (the owner's choice; the
in-laws and the step- and foster relations stay multiple). The first relative stands, each later one is the
finding. «Whose» is the slot the reference settles on (an unnumbered «восприемница» and «восприемника №2» are
one godmother, «№02» and «№2» one slot); a reference that settles on no one is RLA001's, and two of those are
not compared. A burial is checked too, but DRL001 already refuses any second relative of a death. The corpus
held 0 when it came: the translator wires a marriage's first father and leaves a second without an edge, and
gives a birth's godparent (or the mother, for «мать») two parents' unions.

Not read by the AST reader, as RLA001 is not: a godparent passed positionally or through a name, a
`Relationship` bound to a name, a starred `relatives=[*…]`. The JSON reader sees the values, so the hosted
server may refuse such a file that `dsllint` passes; the corpus writes none of them.
