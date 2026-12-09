- `verso folds-migrate` translated the village with the old config's own objects and then wrote from them. The
  translator writes an override's place into the very event an `additional_info` item gave the profile, so the
  codemod wrote `known=` with that place (`Known(Burial(…, place=…))`), and `--check`, comparing with the same objects,
  could not see it: `generate-tf --strict` then found the override redundant (ROV001). The translator now gets a copy
  of the config of its own; the codemod writes, and `--check` holds, what the file says.
