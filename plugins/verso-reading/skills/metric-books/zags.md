# metric-books — books of the civil registry

Part of the `metric-books` skill.

## Books of the civil registry (ЗАГС, from 1918)

A book per kind of record, with the registry's columns, which differ between years and offices; a birth has no
godparents. Look at one leaf whole before trusting `--part`: when it cuts across the names use `crops --x0/--x1` or
`strips`; `headers` may find no part titles. The record set is `civil=True`; its second date is the day of
REGISTRATION (a birth's `k_day`, a death's `b_day`). A birth act's parents' ages go into `father_age=` /
`mother_age=` of `birth()` (the first reading), not the comment — a doubt about one stays in the comment. An act of
marriage that registers an earlier (church) wedding keeps the registration as its date and gives the wedding's day
in `marriage_date=EventDate(year, Month.MONTH, day)`; a form that writes each spouse's birth gives
`groom_birth_date=` / `bride_birth_date=` (an `EventDate`, a year alone where the act says no more) — not the
comment. Patronymics are written whole («Иванович»); keep either orthography as written.
