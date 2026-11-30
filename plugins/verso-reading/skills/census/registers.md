# census — cross-checking against the parish registers

Part of the `census` skill.

## Cross-checking against the parish registers

`village.db` is the other half of the search — `verso all-persons <village>` builds it from the DSL, and rebuilds it
after a year is written:

```bash
verso all-persons Маниловка
verso find-person Маниловка "Федот Зотов"
sqlite3 -column -header Маниловка/village.db "SELECT year,record_type,record_num,role,name_orig,patr_orig \
  FROM persons WHERE patr_orig LIKE 'Зотов%' AND year<=1800 ORDER BY year;"
```

- **A death date says whether to look at all**: a father dead before the prior revision is absent — his sons open the
  двор under a bracketed «<Отчество>вы дети» heading with no head line.
- **It confirms the identification independently**: a двор whose head died in 1808 and a burial of the same name dated
  03.02.1808 are the same man.
- Query the `*_orig` columns with `LIKE` prefixes, not the modern forms: «Евдокимовъ» / «Авдокимовъ» are one
  patronymic, and the canonical form maps «Ѳоминъ» to «Фомич».
