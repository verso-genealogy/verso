- A consumer that validates records JSON against an older closed schema refuses `ai_note`, as it refuses `note`; an
  older library reads `# ai: …` as the researcher's note «ai: …». A workspace that writes `[notes] ai_marked` or
  `researcher` is refused by an older library.
