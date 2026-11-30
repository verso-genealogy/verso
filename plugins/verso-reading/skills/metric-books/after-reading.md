# metric-books — after the reading, the checks

Part of the `metric-books` skill: open it once the DSL of a year is written and builds (steps 1–3 of the skill).

4. The checks — each finding a reason to look at the scan again, never a correction:

   | It finds | Ask | When the scan says the record is right |
   |---|---|---|
   | a name no saint near the birth supports | `verso facts --village <village> --check name-days` | `calendar_note=` |
   | a wedding in a fast or on a day the Church did not marry | `… --check wedding-calendar` | `calendar_note=` |
   | a christening or a burial long after | `… --check baptism-lag`, `… --check burial-lag` | `lag_note=` |
   | an age under the marriage minimum of its date | `… --check wedding-ages` | `age_note=` |
   | a burial age the birth record disproves — often the unit | `verso death-age --village <village>` | `namesake=` (the age is right and is another child's) |
   | two children of one couple too close: a birth year derived from a burial age | `verso sibling-spacing --village <village>` | — |
   | a comment's «самая ранняя запись» an earlier record now overturns | `verso stale-claims --village <village>` | edit the comment |

   When the scan shows the BOOK is wrong, the record declares it: `source_date_error=` (a christening before the
   birth, a burial before the death) or `source_age_error=`; these withdraw the value. When the reading was wrong, fix
   the reading. All but `verso stale-claims` read reviewed records only, so a `reviewed=False` year answers them once
   read back against the scan. Then the project's own post-reading checks (the AGENTS.md проекта).
5. Record the year's composition (part boundaries, inserted leaves, frame range) where the project keeps the record of
   the дело — the next year's `check --first/--last` depends on it.
