- A village addressed by its records' ids (`[geni] addresses = "r1"`) whose `geni.py` writes no `legacy=[…]` any
  more folds by its persons' mentions: the fold of a person with a `geni(…)` entry is the profiles of its mentions'
  personas (an `implied` head: its household's stub), matched by the res_name each is minted with — no spelling
  alias, no surname token stripped. A res_name minted for a folded and an unfolded appearance, or for two persons,
  is refused; one the translation asks of before its appearance is minted (a union fold's `undocumented_children`
  naming a later record) makes the translation run again with the move list the first run completed, so a lookup
  never answers otherwise than the finished fold. While any `legacy` string stands, the village folds by them as
  before, spellings and keepers resolved as before.
- In that mode, while `legacy` stands, `verso generate-tf` and `verso folds-check --translate` also refuse a
  `legacy` string that folds a household's head stub its person does not name by `implied(…)`, saying the
  `implied(…)` to write: the fold the mentions keep once `legacy` is removed. The strings were already held to the
  mentions (a string reaching a record the person does not mention, a mention no string reaches).
- Once `legacy` is gone, `_moved_consolidated_profiles.tf` takes a fold's sources from the person's mentions the
  translation gives a profile, in the person's order. `keeper` is a mention's id, refused unless it is one of those
  mentions; a `moved=True` fold of two profiles or more that writes none is refused (`verso generate-tf`, `verso
  folds-check --translate`), since the first mention need not be the profile the `legacy` order kept. A person with
  a `geni(…)` entry none of whose mentions the translation gives a profile is an error. A mention no record of the
  village holds is refused by every command that translates the village. `verso merge-plan`, which does not
  translate, refuses such a village; FKN001 says once that it did not check it.
- In that mode a `geni(…)` entry of a person with mentions and no `legacy`, beside entries that write it, is refused
  wherever the folds are read (every command that translates, `verso folds-check`), naming both groups: the village
  folds by its strings or by its mentions, never by both.
- `verso r1-migrate` refuses, before it writes anything, a village whose keyed tree `verso generate-tf` would
  refuse for its folds (a `legacy` string folding a head stub with no `implied(…)`, a mixed village).
