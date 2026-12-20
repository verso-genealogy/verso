- A village addressed by its records' ids (`[geni] addresses = "r1"`) folds by its persons' mentions, not by
  `legacy=[…]`: the fold of a person with a `geni(…)` entry is the profiles of its mentions' personas (an `implied`
  head: its household's stub), whatever `legacy` says or does not say, matched by the res_name each is minted with —
  no spelling alias, no surname token stripped. A res_name minted for a folded and an unfolded appearance, or for two
  persons, is refused; one the translation asks of before its appearance is minted (a union fold's
  `undocumented_children` naming a later record) makes the translation run again with the move list the first run
  completed, so a lookup never answers otherwise than the finished fold. `legacy` stays readable while the codemod has
  not removed it, and folds nothing. A village without the switch folds by `legacy` as before.
- In that mode `_moved_consolidated_profiles.tf` takes a fold's sources from the person's mentions the translation
  gives a profile: while `legacy` stands, in the order of its strings, otherwise in the person's order. `keeper` is
  a mention's id (or, while `legacy` stands, a res_name of it), refused unless it is one of those mentions, and by
  default the first of them, so the mention of the first `legacy` string while it stands. `verso generate-tf`, `verso
  folds-check --translate` and `verso r1-migrate` no longer hold `legacy` strings to the translation there; a person
  with a `geni(…)` entry none of whose mentions the translation gives a profile is an error.
- In that mode the readers of the folds that do not translate the village — FKN001 (`verso lint-kin`, and dsllint on
  `familio_kin.py`) and `verso merge-plan` — read the folds by their `legacy` strings, as before the switch: a fold
  by mentions is known only once the village is translated. A fold written without `legacy` is not seen by them.
