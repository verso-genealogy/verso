# census — confession lists

Part of the `census` skill.

## Confession lists (исповедные росписи)

Searched the same way — двор → page index, interpolate, jump — with a weaker fingerprint.

- **Locating the двор**: the number stands in the leftmost column **against the first line of its household**. The two
  «Число людей» columns beside it number *people*: a «100» there is not двор 100. Expect ~3–5 дворы a page.
- **Men and women are numbered apart**, each straight through the whole roll, so one household holds, say, men 118–120
  and women 117–121, and № 118 is two people. The scribe's number goes into `member(source_number=)` (verso-ru 0.1.93 and
  later; an earlier one refuses it: leave the number out). `member(number)`, the first argument, is the member's place in
  the household, 1 to N: `ref_member` goes by it, never by the scribe's.
- **The numbers check the reading**: within a sex they run on without a gap, over the household's end too. One that does
  not follow is a number misread, a line missed, a wrong age column or the scribe's own slip: look again, and write what
  stands there. Write only a number read on the page, never one counted out.
- **The last columns («Показаніе дѣйства») say who came to confession and communion.** Write the exceptions alone:
  `member(confession=Confession.ABSENT)` for «не были», `Confession.CONFESSED_ONLY` for «исповѣдались токмо, а не
  причастились», the reason in `confession_reason=` in the roll's own words («за малолѣтствомъ», «за отлучкою»), never
  supplied from an age (verso-ru 0.1.108 and later; an earlier one refuses both: put the entry into that member's `comment=`).
  - A brace or a «Вси» in these two columns gives the mark and its reason to every member it covers. In the first column
    («кто былъ») it is written nowhere, over the whole household or a part of it; `Confession.ATTENDED` is for a mark against
    one person's own line where somebody of the household is marked in the other two (a blank is not such a mark).
  - Left out means «not recorded»: a mark you could not read is left out, with why in `comment=`; a clear mark with an
    illegible reason goes in alone, and `comment=` says so. Words that stand outside these columns, or on another person's
    line, are `comment=`, not a reason.
  - Keep these columns inside the crop: they stand at the far edge of the leaf.
- **The age column decides the sex** («Мужеска пола» / «Женска пола»); when your reading of a name disagrees, the
  column wins. **Exactly one age per person.**
- **A name may wrap onto a second line** («Иванова жена Пелагея / Петрова» is one woman) with no age of its own:
  **count the ages and the people before writing** — if they differ, a wrap was taken for a person and every age below
  is off by one row.
- No previous-revision column, and ИР ages drift by years between rolls: identify by the household's *shape* (head +
  wife + sons in birth order + сноха), cross-checked against the metric books. In return a roll dates a household to
  one year, women and girls included.
