- `verso.core.scans.image.show_half` and `Shown`: a half of a spread as it is shown, `SPREAD_SHOWN` (0.055 of the
  frame's width) past the middle, with the leaf `cut_half` gives marked on it; `verso.ru.scans.album.show_page`. A
  window in the leaf's fractions lands on it through `Shown.column`, `span` and `fraction`.
- `level_crop(..., leaf=(left, right))`: a window of a leaf lying inside a wider image, past the leaf taking the image
  beside it.
- `verso.core.scans.window.SPILL` and `within`: a window may run 0.1 of the leaf's width past it across, onto the strip
  by a spread's gutter; `zoom --box` and a proofsheet's `box` and marks take such a window.
