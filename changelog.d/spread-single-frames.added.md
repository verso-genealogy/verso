- `scans.toml`: `single = ["90об", …]` in an album of spreads (`frames = "spread"`) names the frames shot as one
  page, by the label their name gives; each stays one page in `check`, `headers`, `crops`, `spread`, `zoom` and
  `rows`, as a frame that stands up already did. The stanza reader gives it as `Stanza.single`, and `load_pages`
  takes it as `single=`: a reader that sees only the frames' names, not their images, has it to go by.
