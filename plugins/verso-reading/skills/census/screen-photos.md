# census — scans that are photographs of a screen

Part of the `census` skill.

## When the scans are photographs of a screen

- **Orientation varies shot to shot**, even between halves of a spread. The printed headers run *perpendicular* to
  the handwriting: if «…дворовъ» reads horizontally, the names do not — rotate 90°. Straighten before cropping.
- **Moiré is the blocker**: directional stripes that survive contrast stretching and worsen under upscaling; a median
  filter does not remove them. A one-dimensional box blur across the stripes BEFORE upscaling does —
  `verso scans descreen` does exactly this, writing into `crops/` beside the scan:

  ```bash
  verso scans descreen page.png 0.19,0.22,0.66,0.60 1.5     # band of rows, 1.5x, de-screened
  verso scans descreen photo.jpg - 0.4 raw 90               # whole page, rotated, no filter
  verso scans descreen page.png - 1.5 horizontal             # stripes running horizontally
  ```

- **The useful zoom is lower**: ~1.5–2× over a band of 6–10 rows beats 4–5× over one word; 3–4× only for one
  contested letter, believed less than on a real scan.
- **Check for a duplicate frame**: two shots of one spread seconds apart, one sometimes sharper or free of the viewer's
  overlay. Sort by timestamp and compare before calling a word illegible.
- **Say so in the output**: keep the file `reviewed=False`, every contested reading in `comment=`, and tell the user
  which lines need a better scan rather than picking the likelier reading.
