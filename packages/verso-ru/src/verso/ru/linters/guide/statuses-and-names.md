# DSL linter rules — statuses and names: what a status repeats or names, the old orthography, a soldier's status, a name's gender

Part of the linters' guide ([`../CLAUDE.md`](../CLAUDE.md): what a finding is, and the index of every
check).

## `status_redundancy` — VSR001

An explicit `status=` on a person in a BIRTH / MARRIAGE / DEATH record that repeats what
`defaults=RecordDefaults(...)` (in the call, or `defaults=DEFAULTS` bound at the top of
the file — Глуповы Горы had hidden ones) would apply anyway — removal
re-applies the identical
constant, so it is byte-neutral and auto-fixable. `census_status_redundancy` (CSR001) is
the same rule for `member()`; VSR001 is HARD where CSR001 is advisory, because the vital
corpus reached 0 in the commit that added the check.

Covers every slot `RecordDefaults.apply_to_*` actually visits: `groom`/`bride`,
`witness1…6`, `father`/`mother`, `god_parent1…4`, and each `relatives=` entry.
`status_groom`/`status_bride`/`status_mother` pre-empt the gendered default for their slot.

NOT covered — birth `child` and death `deceased`: `Birth.__init__`/`Death.__init__` derive
their сословие from the parent (`child_status_for`) BEFORE defaults run, so removing an
explicit status there yields the derived value, not the default.

**Nor the parent that derivation reads** (`checks/newborn_status.py`, shared
with `single_line_calls`). Only a WRITTEN parent status feeds it — the father's, else the
mother's; a death's first FATHER relative, else MOTHER, a foster parent where neither is
named (`relationship.status_parents`) — so when it is the one written
status the newborn's rests on, it is not redundant even though it equals the default:
without it the child takes the book's `status_male`/`status_female` («казенная
крестьянка») instead of the derived form («казенная крестьянская дочь»). Every repeated
status is weighed as removed together, because the IDE fixes and Verso's defaults dialog
take them all at once: of a father and a mother both on the default, the mother's is
flagged and the father's — the one consulted — stays. A status the AST cannot resolve is
kept. Found when «Умолчания книги…» could not add `status_mother` to one book's births:
the check demanded two mothers' `status=` go, and their going moved the children.
`single_line_calls` also stopped flagging a dead child's own status a parent's would
replace — the same derivation, seen from the child.

**The model is now conservative, deliberately**. Since that day the
translator also derives a child from a parent on the BOOK's default
(`RecordDefaults.apply_to_birth` / `apply_to_death` style the parents first), so a
written parent status equal to the default no longer moves the child when it goes —
it is in fact redundant. `newborn_status` still reads only written statuses and keeps it
as load-bearing: the error runs towards keeping a status, and no finding is new.
Teaching it the new rule would make VSR001 (hard) fire on those statuses across the
corpus, records on Geni and unreviewed among them, which the ratchet holds — a
cleanup of its own.

## `status_orthography` — SOR001

A `status=` (or its `RecordDefaults` forms) or `departure_reason=` written in pre-reform
orthography — ѣ, і, ѳ, ѵ, or a hard sign closing a word. A ruling of the maintainers: names (`person()`) and the source's own words in a member's `comment=` keep the
scribe's spelling; classification fields are modern, so they can be parsed and standardized,
as the status catalog already is. Reads a string literal
and a constant the file defines itself (through `file_bindings`); the message proposes the
modern spelling — `modern_spelling` also turns -аго into -ого and без- before a voiceless
consonant into бес- — and names the catalog constant when the spelling is one («священникъ»
→ PRIEST, «дьячекъ» → DYACHOK). **Hard from birth**: the first findings (Маниловка most of them,
«крестьянинъ собственникъ» among the commonest) were rewritten in the same
wave, so Verso refuses a save that writes a new one.

## `name_orthography` — NOR001

A name of a book before the reform (`*_records` whose year, a number, is before 1918, and not `civil=True`) in two
orthographies: one word in the old (a final ъ after a consonant, or ѣ, і, ѳ, ѵ, ѯ, ѱ), another on a consonant with no ъ —
«Иванъ Петров» — or both in one word, «Ѳедор». The parts read are the book's own (`name_orig`, `patr_orig`, `last_name_orig`; a surname with
`last_name_in_book=False` is the transcriber's and is not read). The finding gives the old form, a ъ written to each
such word; ѣ, і, ѳ, ѵ are not guessed (a word on a vowel, ь or й says nothing) and the message asks to check them against
the scan. A part with «?» anywhere says nothing; so does a word with a letter that is not Cyrillic, a full stop, a single
letter, or two letters on a consonant («Ив», cut short); a double surname is read word by word, capitals take Ъ. `civil=`
is read as a literal or a constant the file binds; a flag the check cannot read keeps the book unread. A contradiction, not an omission: a name all in the new orthography is no finding. A civil book is
ZGS005's (the reverse question), a status SOR001's.

**Known by the person, not the name** (0.1.63): the finding's `identity` is `{record, role}` — the record as its call
cites it (the function, its written number, «?» where none can be read, the sex: «birth 8 male», «household 12 / member
3») and the parameters the person stands in («father», «relatives/person»: not its place in a list, two in one list
are told apart by their count); on records JSON, the persona's id. A record renumbered, or its sex corrected, is cited
anew — its persons' findings are new ones. An edit's new findings (`findings.new_findings`) and the advisory baseline's key read it in place of the
params, which carry `full` and `old` for the message: a name half fixed, or a letter of it corrected, is the same
finding and passes; another person's name in two orthographies is new. A record inserted elsewhere moves nothing.
**So in the book**: `person(orthography_note="так в подлиннике")` (any words; None or "" say nothing) stands the check
down on the person — the scribe's own two orthographies, checked against the scan — in both readers.

**Advisory from birth** (2026-12-03): on the corpus it was written for 642 findings, 511 of them in one list of 1917
whose file says the scribe wrote both forms on one page and forbids aligning them — the source's, checked. The rest:
XVIII-century rolls (a superscript letter carries no ъ), and the hand that typed. The fix is
`dsllint --fix --hard-signs`, by name only: a bare `--fix`, which a corpus runs over every village, is whitespace with
no judgement, and would rewrite the checked list. Not caught by design: «Дементий Ильинъ» — a missing і before a vowel
is a guess (several hundred such persons on the corpus at birth).

## `military_status` — MIL001

A soldier's status written as free text: a `status=` (or its `RecordDefaults` forms) that is a string
literal, or a constant the file defines itself, which `domain.military_status.classify` places on a catalog
constant («запасный солдат» → SOLDIER, «жена запасного рядового» → SOLDIER_SPOUSE, «отставной рядовой» →
RETIRED_SOLDIER). The status says who the person is; the scribe's wording belongs in the member's `comment=`
(param `comment`: the text in modern spelling). The message states both halves and the finding has no `fix`:
the edit is two keyword arguments, and the bulk fix is the codemod (`verso migrate-soldier-statuses`). A
catalog text, an officer, a landlord's peasant, a woman's or kinsman's wording whose role word does not lead
(«запасного рядового жена»: unplaced, the codemod lists it) and a `departure_reason=` are quiet; a cantonist,
a vakhmistr, «солдатская девица» and a military clerk are placed (the owner's ruling of 2026-11-26).
A status that also names an estate — a landlord, or any estate `estate_of` reads (state or economic peasants, однодворцы,
мещане, clergy, купцы, дворовые …) — is quiet and stays as written, the owner's ruling of 2026-11-27: a constant would
drop the estate that `estate_of` and estate-conflicts read.
**Advisory for now** (2026-11-26): a corpus baselines its findings and migrates with the codemod;
Verso warns on a save that writes a new one. It becomes hard in a later release, once the corpus reaches zero. On records JSON the rule reads the same texts (`literal` only; `bound` is the source's).
A known gap, the same as SOR001's: a status written positionally (`person("Иван", None, …, "запасный
солдат")`) is read by the JSON rule — the record holds it as `status` — but not by the DSL check, which reads
keyword arguments only.

## `residence_title` — RTV001, RTV002

A status names where its bearer lived; each rule belongs to ONE parish and runs only on
that parish's books — the record set's `village`, never the path.
The parishes, villages and owners are the corpus's data since 0.1.0 (`corpus/estates.toml`:
`[[state_peasants]]` for RTV001, `[[owners_and_state]]` for RTV002, `[village_aliases]`),
read through the workspace; a workspace without them runs neither rule.

- **RTV001** (hard) — the Горюхино parish (Горюхино, Собакевичево). A landlord's serf lives
  in that landlord's village (`[landlords]` of `corpus/estates.toml`, keyed on the landlord's
  initials; until 0.1.0 the code's `LANDLORD_VILLAGES`); the
  ясачные / казённые in Горюхино. **The ясачные half runs only in books of Горюхино or
  Собакевичево**: before that it ran everywhere and refused a Verso save in
  the Глуповы Горы books — «казенная крестьянка» деревни Горелово, which is right. The
  landlord half still runs everywhere: those owners occur in no other parish.
- **RTV002** (hard) — Глуповы Горы: the село was its owners' (Тентетниковъ → Ноздревъ 1787 →
  Головлевы 1822), Горелово a state village. An owner named in Горелово («вотчины»,
  «отчины», «помещика», «г-на», «гг.», a дворовый), or a state peasant (`estate_of` =
  `state`) in the село, is a contradiction. 0 in the corpus when it landed.
- **A bare «крестьянин» is allowed** — a peasant status naming no estate, in the село or
  in Горелово, written or the book's default. RTV003 (advisory, baselined, later retired) asked for the owner or the ведомство on every one before 1861 —
  hundreds in the baseline when it went — and refused a Verso save of the 1839 books, which write
  plain «крестьянин» and «законная жена крестьянина». A transcription keeps what the
  source says; RTV002 still checks that the estate a status DOES name fits the village.

RTV002 reads the status a person ENDS with — written, else the book's
`RecordDefaults` for the role and sex — because the default is where the error lives.
It skips soldiers («сторож казённого бора, рядовой солдат» lived where service put him),
a reconstructed roll member (`hidden=True`, not in the book), and a newborn or a dead
child with a parent in the record: the parent is what to fix. That skip is sound only
because such a child DOES get the parent's estate: until the same day the catalog held no
`GOLOVLEV_*`/`NOZDREV_*` child forms, and 77 children (1820s–1850s) of fathers styled
«вотчины гг. Головлевых» fell to the book's bare «крестьянин» unseen. A new owner wording
needs its `_SON`/`_DAUGHTER` beside it, or `child_status_for` derives nothing.

**The messages name the person** («Муж (Захаръ Петровъ) живёт в Горелово…»), as PSA's
do since the same day.

## `name_gender_agreement` — NGA001, NGA002 (advisory)

The surname (NGA001) or the patronymic (NGA002) of a `person()` in the other
gender's form: «Степанъ Васильевъ Ляпкина», «Ксения Антонова Сидоров». The
gender is the explicit `gender=`, else the first name's; a name that is unknown
or carries «?» is skipped, and so is a surname with no gendered ending.

`names` only checks that a name and a patronymic exist, and `genders` that a
name fits its role; nothing compared the parts of one name with each other.
That is how an entry slipped through: the scribe's «Степанида Васильева» was
corrected on review to «Степанъ Васильевъ» and the surname stayed feminine. On the
corpus at introduction it found two more.
Advisory, under the ratchet baseline.
