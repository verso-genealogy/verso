# metric-books — subagents and a people list

Part of the `metric-books` skill.

**Subagents** are optional. Give each about ten records (each pays its context before its first page):
`verso-reading:scan-reader`, Opus 5.6 at effort medium, for a sweep that only reports; `verso-reading:dsl-writer`, at
effort high on whatever `opus` means in your Claude Code, straight from the scan for the DSL (measured on Opus 5.5 at
high, not on 5.6). For reading, no model on the benchmark left fewer silent errors than Opus 5.6 through the
API, and a higher effort did not lower them. **Medium is for 5.6:** where `opus` still means 5.5 (an older Claude Code),
pass effort high — at medium 5.5 left more silent errors (8.9 against 7.3 per 100 names). Outside the plugin
give your harness's subagent the same brief — the crops listed, read-only, «?» for what does not read. For a long
sweep run readers from outside the repository (the AGENTS.md проекта says whether there is a launcher).

- **Give a reader the village's people of the nearest years** — from proofread records of ±10 years, never the year
  being read (`verso.ru.reading.people`, verso-ru 0.1.44+, builds such a list from a records export; the
  AGENTS.md проекта says whether the project has a command). Call it a reading aid and ask for «?» where the page does not show
  the name: given a list, a reader also writes a frequent parish surname over the ink.
