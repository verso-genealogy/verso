# census — the album, windows and frame traps

Part of the `census` skill.

**Declare the album in `scans.toml`.** A revision tale is photographed as a SPREAD far more often than a metric book,
the filename naming one лист only (`63об.jpg` holding 63об and 64). Declared once in the frames' directory
(`check`, `headers`, `crops`, `spread`, `zoom`, `rows` read it there; `zoom`/`rows` also the file `--layout` or
`--village` names), every recto becomes addressable and a window's fractions are of the leaf:

```toml
[album."1834 РС 8 (АРХИВ 1-1-200)"]
frames = "spread"      # one file, two leaves — the NAME gives the left one
top = 0.19             # where the ruled household table begins; bottom = … too
```

`top`/`bottom` make `zoom --row N OF` land on the right двор. Keep a found household's window: a whole-дело sweep
re-reads the same дворы. `verso scans` never writes `scans.toml`; if the project has a tool that remembers windows,
the AGENTS.md проекта names it — otherwise note the `--box` beside the двор in the project's notes on the дело.

**Cut windows with `zoom --box`, not ad-hoc PIL.** `--box` takes FRACTIONS of the leaf (under `frames = "spread"`
its half of the frame; otherwise, or under `--frames`, the whole frame), so the window survives any render size:

```bash
verso scans zoom $FR --folio 27 --part 1 --box 0.12 0.61 0.94 0.84 --scale 1 \
    --album-title "1834 РС 8" --out $SC/rs1834_d54.jpg
```

- Under frame numbering `--folio 27` is the 27th file, labelled «кадр27».
- `--scale 1` on a whole-двор window is ~3400 px wide, enough for a figure; go to 3–4 only on a one-column strip.
  Comparing digits («3» or «5»?) wants a 3–4× strip of one column beside the same digit elsewhere on the page.
- `--out` is a FILE path; a directory fails inside PIL with «unknown file extension».
- **Orientation**: a sideways album needs `rotate` in its stanza (boxes are fractions of the turned frame), a frame
  shot differently `rotate_frames = { "кадр1" = 90 }`, which replaces `rotate` for it. The phone's tag over a flat
  book is often wrong: try the turn, check which way up the text lands before deciding which half is the male page,
  then declare it. Never apply pillow-heif's `info["original_orientation"]` again — the decoder already did.
- **A crooked ledger** (lines falling a degree or two, so a window takes in the next двор's rows) takes
  `zoom --angle auto` or `--angle DEG` (counter-clockwise, within ±45); `rotate` is for quarter turns only. The
  `metric-books` skill has the details, `rows --angle` among them.

Two traps that renumber the frames under you:

- **Never write anything into the frames' directory**: every image there is a frame, so a `contact.jpg` beside them
  shifts «кадр 6» onto another page. Send crops to `--out` elsewhere. A phone's own format is read with
  `verso-core[heic]>=0.1.43`; `verso scans jpeg DIR` replaces each HEIC with a JPEG of the same name, keeping the count.
- **A number in the filename is read as the лист**: `000.png … 048.png` are often FILE numbers, and `--folio 41` opens
  `041.png` though the page says 86. Rename each `<кадр>_<лист>` (`0041_86.png`, `0042_86об.png`) off the page's
  top-right corner (the AGENTS.md проекта says how where it keeps frames); a name naming no лист (`0000_обложка`) is a
  frame and no page; re-key windows noted under old numbers. Timestamp names never count as a лист — `--frames`
  numbers by position.
