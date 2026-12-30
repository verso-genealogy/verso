- `verso agent` reads the leaf numbers of an album: `frames` gives its frames, `frame` one of them as it was shot (`--box` for a part of it),
  `task --kind numbers` what the server asks its model with, and `mark` sends the numbers (`agent-marks-v1`; `AgentClient.mark`). They wait on
  the album's page for its person, who ticks «send leaf numbers» on connecting the agent; `status` and `withdraw` take such an upload too. A server
  of an earlier Verso App has none of it and answers 404.
