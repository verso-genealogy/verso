- `verso agent`: reads a Verso server's scans with a model of the person's own and sends back what it read. The server turns the leaf
  into unread records as its own reading does; nothing else can be done through it. `verso agent login --server URL --name NAME` shows a
  code its person types on the server, and run again takes the key: for one project, 8 or 24 hours, kept in the macOS keychain or in
  a file only its owner reads. Then `books`, `leaves`, `leaf`, `crop`, `records`, `task` (the prompt and the schema the server's own
  reading uses), `people`, `send` and `status`; every answer is JSON. For a cloud agent `VERSO_AGENT_TOKEN` and `VERSO_AGENT_SERVER`.
  It asks for a server that knows agents and has them turned on. In Python: `verso.core.agent`.
