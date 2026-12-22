- The plugin `verso-reading`: `scan-reader` reads on Opus at effort medium, not high. On the reading benchmark Opus 5.6
  at medium left 1.5 silent errors per 100 names against 7.3 for Opus 5.5 at high (through the API, on 167 records;
  whether the model had seen some of them is not ruled out), and as a subagent, on 30 records in two runs, 1.5 and 0.8.
  Where Claude Code's `opus` still means 5.5, pass effort high: 5.5 reads worse at medium. `dsl-writer` stays at high:
  it is not measured on 5.6. The `metric-books`, `census` and
  `transcription` skills say so, and their `EVIDENCE.md` names the version behind each older figure. No code, no output
  of a corpus moves.
