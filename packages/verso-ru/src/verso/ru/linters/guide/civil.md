# DSL linter rules — the civil registry's acts

Part of the linters' guide ([`../CLAUDE.md`](../CLAUDE.md): what a finding is, and the index of every
check); its sections moved here verbatim.

## `civil_register` / `civil_register_advisory` — ZGS001–ZGS009

A book of the civil registry is `civil=True` on its record set: the same kinds and people as
a parish book, its second date a registration (`docs/dsl.md`). These ask what an act cannot
say, or what a book of 1918 on could not have written.

- **ZGS001** (hard): a church slot in a civil book — `god_parent1..4`, a marriage's
  `witness1..6`, the clergy (`priest=`, `deacon=`, `dyachok=`, `sexton=`), or a
  `christening()` entry. An act writes none of them; a parish book's template copied into the
  civil one is the usual cause. A death's `witness1/2` is not one: an act may name who
  declared it.
- **ZGS002** (hard): a civil birth registered before it was born, by an explicit `k_month=` or
  `k_year=`. A smaller registration day inside a `birth_month()` block is the next month, as
  `birth_month_year()` reads it, and is no finding.
- **ZGS003**: a book of 1918 on that names no church (`church=""`) without `civil=True`,
  whose registrations would read as christenings and burials. The year only guards it: a
  book of before with its church unknown is no finding (the corpus held none when the check
  came). Not the reverse — `civil=True` before 1917 is a civil registration too: the police
  books of the Old Believers (from 1874) and the sectarians (1879), the Kingdom of Poland's
  acts. The flag means «the second date is a registration», not «a Soviet book».
- **ZGS004**: an estate of the old order in a civil book — an owner, a ministry, an
  однодворец, дворянин, мещанин, купец — on a `status=` or the book's `RecordDefaults`.
  Estates were abolished in November 1917. Plain «крестьянин» is no finding: the acts kept
  it as a social position.
- **ZGS005**: a name in a civil book in the old orthography (ѣ, і, ѳ, ѵ, a final ъ), once a
  person. The DSL keeps the book's spelling; this asks whether the act or the typing hand
  wrote it so.
- **ZGS006**: a civil birth's `comment=` still says a parent's age («отцу 26, матери 22») while that
  role's field (`father_age=`, `mother_age=`) is empty — one finding a role, «Возраст отца — в comment;
  перенесите в father_age=». It fires on exactly what `verso fix-parent-ages` would move:
  `verso.ru.parent_age_text.read_comment` is the one reader of both, so a figure the field cannot take
  (cut «3…», interleaved «2[?](?)») is no finding, and a doubt («42 (?)», «34 (или 31 ?)», «40(?)/43(?)») is
  — its first figure goes to the field, the doubt stays in the comment; «испр.» («34 испр. 31») and a fraction
  («42 1/2») are no finding. A role whose field is
  written is skipped. Advisory: the codemod is the fix.
- **ZGS007**: a civil marriage act writes a spouse's age (`groom_age=`) and birth (`groom_birth_date=`) that disagree
  on the act's own day: the age the birth makes lies more than a year outside the interval the age asserts
  (`age_bounds`: «26» is [26, 27)). A birthday not yet come and a clerk's rounding are inside; two years apart is a
  figure misread, most often. A date «около», «до», «после» asks nothing; `age_note=` (the scan says so) stands it
  down.
- **ZGS008** (hard): a civil marriage act's dates out of order — the wedding it names (`marriage_date=`) after its
  registration, or more than 75 years before it (a misread year: the spouses would be ninety); a spouse born after
  the wedding, or after the act when it names none. A date in part is read whole: a month of the act's own month is
  no finding.
- **ZGS009**: a civil marriage's comment still says a date in a reading's fixed form while its field is empty —
  «поздняя регистрация: брак DD.MM.YYYY» (`marriage_date=`), «жених р. …» on the record or «р. …» on a spouse
  (`groom_birth_date=` / `bride_birth_date=`): exactly what `verso fix-civil-dates` moves
  (`verso.ru.domain.civil_date_text` is the one reader). And the older form «поздняя регистрация: рег. …, брак …»
  — an act dated by its wedding — which no codemod moves: the record goes to its registration's year by hand.

ZGS007–ZGS009 are the rules of `checks/civil_marriage.py` on plain values (`Act`): `civil_register` reads the acts off
the AST, `on_json.estates` off an export, so the two cannot drift.

Hard and advisory are two registry entries from one module, as `witness_side`'s. Not
checked: a deed's births and deaths of one year in two files, one flagged and one not — a
check reads one file, and ZGS003 flags the unflagged one anyway. A death registered before it
happened stays DBD001's, worded «registration … precedes death» when the book is civil.

## `divorces` — DVC001

A divorce's `marriage_date=` written as text. The library reads a date as an `EventDate`; DSL v1 still takes the
text (a `DeprecationWarning`, refused from 0.2), keeps it and exports it, and no reader parses it — so the facts
layer does not see the wedding the act names. Advisory: a corpus that wrote the text moves on a commit of its own.
Where the text is a date in a form `read_written_date` knows, the finding carries a `replace_kwarg` quick fix to
`EventDate(1927, Month.FEBRUARY, 24)`; the IDE adds no import, so the message says where `EventDate` and `Month`
come from. A text in its place (the eighth positional) is said without a fix. On records JSON (`on_json.common`)
a divorce whose written `marriage_date` is a string answers the same words.
