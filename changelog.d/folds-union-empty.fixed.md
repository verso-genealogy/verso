- `verso folds-migrate --check` held a union's empty option (`undocumented_children: []`, `exclude_children: []`,
  `undocumented_partner: ""`) against its absence and failed. The codemod does not write such an option, and the
  translator reads it as none, so the check now holds the two alike, as it does a profile's.
