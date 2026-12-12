- An AI's `#` notes apart from the researcher's: a DSL note whose every line is marked `# ai:` is exported under
  `ai_note`, beside `note` on the same node (records v1, additive), and a GEDCOM file writes it after the researcher's,
  opened once by «ИИ: ». A run of `#` lines is cut where the mark changes, and each piece binds as the run would.
- `verso notes mark-ai [VILLAGE …] [--write]` marks every unmarked note of a corpus (no line added or removed, the
  tree and the notes read back the same), and `verso notes accept FILE…` keeps the researcher's own notes in his list.
- `verso.toml` `[notes] ai_marked` and `researcher`; dsllint NTE001 (hard, where `ai_marked`: an unmarked note the
  researcher's list does not hold) and NTE002 (advisory: a mark misspelled, `#ai:`, `# AI:`, `# ИИ:`).
