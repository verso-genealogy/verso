- A person written in `persons/` with no `geni(…)` call, which its mentions' shared res_name joins, no longer counts
  as a res_name the config names. The codemod names such a person by that res_name, and the folds' text showed it,
  so `is_loose` turned it from loose to folded: `facts`, `facts-snapshot` and `name-variants` lost its rows, and
  `verso folds-migrate --check` failed on it. The text a reader asks (`config_text`) now leaves out the ids of persons
  no `geni(…)` call carries, where `person(…)` and `different(…)` say them; a comment still says what it says.
