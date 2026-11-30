# census — delegating to subagents

Part of the `census` skill.

Give each agent a fingerprint (names *and* ages), the page range, the full-resolution path for its own crops, an
instruction to flag uncertainty rather than smooth it, and to **count the people of each двор against the page** —
people and patronymics never seen at all are a large share of silent errors, and the end of a long двор reads worse
than its start. Opus at effort high (a stronger model read better still through the API — Fable 5.2, not measured as a subagent; in Claude Code `model: "fable"` on the Agent call overrides the agents' own `opus`), about ten
records' worth per agent, parallel reads, `verso-reading:scan-reader` for a sweep that only reports; for a long sweep
one brief per agent, run from outside the repository (the AGENTS.md проекта says whether there is a launcher). Outside
the plugin give your harness's subagent the same brief — the crops listed, read-only, «?» for what does not read.
