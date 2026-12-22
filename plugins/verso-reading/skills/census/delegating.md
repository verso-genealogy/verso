# census — delegating to subagents

Part of the `census` skill.

Give each agent a fingerprint (names *and* ages), the page range, the full-resolution path for its own crops, an
instruction to flag uncertainty rather than smooth it, and to **count the people of each двор against the page** —
people and patronymics never seen at all are a large share of silent errors, and the end of a long двор reads worse
than its start. About ten records' worth per agent, parallel reads:
`verso-reading:scan-reader`, Opus 5.6 at effort medium, for a sweep that only reports (no model on the reading benchmark
left fewer silent errors through the API, and a higher effort did not lower them); `verso-reading:dsl-writer`, which
writes the DSL, at medium too. Where `opus` still means 5.5 (an older Claude Code), pass effort high to both: at medium
5.5 left more silent errors when reading (the DSL route was not measured). For a long sweep one brief per agent, run from outside
the repository (the AGENTS.md проекта says whether there is a launcher). Outside the plugin give your harness's subagent
the same brief — the crops listed, read-only, «?» for what does not read.
