A corpus's output moves nowhere by this alone: a record without `tag=` keeps its id, and a village without
`[records] r1_tags` names its godparents by the slot as before. One switch, `[records] r1_tags = true` in a
village.toml, turns on both the godparents' roles by sex and the checks REP001–REP004; `verso r1-rekey --write`
sets it, so the move of a village's ids — its repeats by their tags, its godparents by sex — is a declared change
of that village's ids, made on a commit of the corpus's own, with the map of what moved (`old_id<TAB>new_id`).
