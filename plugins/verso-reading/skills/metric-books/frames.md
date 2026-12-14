# metric-books — the frames' geometry

Part of the `metric-books` skill: a pale hand, a sideways or slanted frame, `scans.toml`, frames never
renamed, a strip of one column.

## The cut, continued

- **A pale hand takes `--enhance 1.7`** (`crops`, `spread`, `zoom`); a dark hand it crushes, so it is a dial, not a
  default. Once found, set `enhance = 1.7` in the album's stanza of `scans.toml`.
- **Frames are rotated by EXIF tag, not pixels.** Every `verso scans` subcommand applies the tag; a Pillow script of
  your own must call `ImageOps.exif_transpose` first. The tag is the phone's guess and over a flat book often wrong:
  declare a frame still lying sideways in `scans.toml` (`rotate`, `rotate_frames`), upright as the phone's own viewer
  shows it. Never apply pillow-heif's `info["original_orientation"]` again: the decoder already did.
- **A slanted leaf takes `--angle`** (`zoom`, `rows`; degrees counter-clockwise within ±45, or `auto`). A window cut
  straight around a slanted record takes in the next record's lines. Under 0.1° counts as none, so give `--angle auto`
  whenever a page looks crooked.
  - `zoom --angle`: the window is named on the frame **as it lies** and cut from the frame turned level; its line says
    the turn.
  - `rows --angle`: marks, cuts and ruler are the **turned page's** fractions — use them to count records, never as a
    `zoom --box` (that takes the frame as it lies); name that window off the frame, or with `--row N OF`, and give it
    the same `--angle`.

## Ленты по одной графе — one column across the дело

For ONE column over many frames — a surname in the parents' column, a year's «Имена родившихся», household numbers —
cut it from every frame and lay the strips side by side, each labelled with its frame:

```bash
verso scans strips $FR --box X0,Y0,X1,Y1 [--frames FIRST-LAST] [--per 20] [--size 900] --out $SC/strips
```

The box is in fractions of the frame; a tall box is laid left to right, a wide one stacked. A strip finds; the frame it
names is then read at full size. It needs a steady layout (an archive's scans): phone photographs drift and a fixed
box misses. The `census` skill has a measured example.

## When the frames were never renamed

Frames named as the phone wrote them (`IMG_20000101_120000.jpg`): every subcommand but `spread` numbers pages by
**position** («кадр 12»); `--from`/`--to` select frames, `--frames` forces the mode, and `check` can verify nothing.

```bash
verso scans headers $FR --out $SC/headers --rows 6   # → кадр1 … кадр38
verso scans crops   $FR --out $SC/p3 --from 31 --to 38 --part 3
verso scans zoom    $FR --folio 35 --box 0.28 0.55 0.82 0.63 --scale 3.4 --out $SC/z35.jpg
```

This mode **verifies nothing** (a missing leaf and a leaf of another year both look tidy): rename the frames
`<кадр>_<лист>[об]` off each page's corner before reading a year twice. **`spread` does not apply** — cut the two halves
by hand with `crops --x0/--x1`. **A number in the filename is read as the лист**: `000.png … 048.png` are often FILE
numbers, and `--folio 41` opens `041.png` though the page says 86. Rename them `<кадр>_<лист>` (`0041_86.png`).

## `scans.toml` — what the album knows about itself

Declared once in the frames' directory; `check`, `headers`, `crops`, `spread`, `zoom` and `rows` read it, and its only
album; `zoom` and `rows` also take `--layout FILE` or `--village DIR` (the project's durable copy) and `--album-title`
when the file holds several albums.

```toml
[album."Маниловка 1902"]
frames = "spread"       # the file is a spread though the NAME gives one лист
top = 0.19              # where the writing area begins; bottom = … as well
rotate_frames = { "кадр7" = 270 }
enhance = 1.7
```

- **`frames = "spread"`** makes the right-hand leaf exist: albums that name a frame by its LEFT leaf (`47об.jpg` holds
  47об and 48) otherwise report every recto missing. With it `check` counts both leaves, `headers`/`crops` show each
  page from its half (the `--part` columns are the leaf's; a page is shown with a strip of the facing leaf by the
  gutter, below 0 on a right-hand page, above 1 on a left-hand one — a `--box` may run 0.1 onto it), `spread` stacks
  the halves, `zoom`/`rows` find either leaf; `--frames` reads frames by position, whole. Safe on mixed albums: a page whose facing side has its own file is
  left alone, and so is a frame that STANDS (taller than wide, after its tag and `rotate`) — `standing_frames`.
  **`single = ["90об", "31аоб"]`** names the frames shot as one page outright, by their label — for a frame that lies
  on its side, and for a reader that has the frames' names but not their images (the review server, on a Disk).
- **`top`/`bottom`** make `zoom --row N OF` land: the writing area starts at a different height in every дело, and a
  page whose last third is signatures divides into rows that are all too tall.
- **`rotate`** turns every frame that many degrees counter-clockwise on top of its tag;
  **`rotate_frames = { "кадр1" = 0, "кадр7" = 270 }`** gives one frame its own turn, keyed by the label `--folio`
  names, and REPLACES `rotate` (`0` = the phone got it right). Every window is in fractions of the TURNED frame, so a
  changed declaration moves every window on its frames.
- **`enhance`** — `zoom` takes it when no `--enhance` is given.
- **`village`**, in the frames' own copy, names the directory whose `scans.toml` is the durable one.
- **`scan_folio = [3001, "200"]`** relabels an album named by SCAN number (`3001.jpg`) by лист: one side a scan, scan
  3001 is л. 200, 3002 is 200об.
- **`marking = [ … ]`**, written by the review App once a person marked the album, gives each frame its pages outright,
  a line a frame keyed by its file (`pages = ["7об", "8"]`, `kind = "repeat"`, `turn = 180`): where it is, the
  album's pages and turns are its, and `frames`, `single`, `rotate_frames` and `scan_folio` are passed over. A frame
  it does not mark is «кадрN» by its place; `check` names those and fails on a marked frame gone or replaced. Edit it
  in the App, not by hand.

`verso scans` never writes `scans.toml`. A record's window, once found, is worth keeping: if the project has a tool
that remembers windows, the AGENTS.md проекта names it; otherwise write the `--box` into the project's notes on the дело.
