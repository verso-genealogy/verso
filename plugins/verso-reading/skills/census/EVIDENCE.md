# census — why the rules hold, and a worked example

The skill's rules stand on their own; this file is the evidence behind them and the example they were drawn from.

## Age arithmetic

Real examples from one session:

- An agent reported «Аѳанасій 13 → 25» and «Лука 9 → 15» for an 1811 двор. The gap is 16, so both were wrong; the
  readings were 29 and 25.
- Two readers read «Прохоръ 19» where the 1834 list implied 11. At maximum zoom the digit was **12** — a «2» whose
  bottom tail is flat, not a «9» with a closed bowl.

## Scans

- Eyeballed pixel coordinates on a downscaled render miss the row more often than not: one session spent a dozen crops
  landing above or beside the figure it wanted, which is why windows are fractions cut by `zoom --box`.
- A `contact.jpg` saved beside the originals once shifted «кадр 6» onto another page: the births spread came up where
  the burials were. One metric-book album was lying upside down (180 in its stanza; a quarter turn left the text
  running across).
- A reading is not a finding: twice in one session a confident reading at 9–12× turned out to be another surname of
  the same shape, and each retraction cost more than the crop did.

## Sweeps

- A 500-household дело is ~100 page images. Reading one in full costs ~2000 tokens; the left margin a quarter of
  that. Twenty-seven sheets of margins cover a hundred pages.
- The «№ семьи» strip, tested on a 10th-revision дело (reading-room spreads 1500×~1180): 100 frames → 4 sheets in a
  second, giving every anchor of a hand-made index that had taken 35 three-scan montages. The method is ex-USSR
  Kinship Research's «лента по одной графе».

## Screen photographs

The 1-D box blur, measured on one дело of such photos: unreadable at 3× before, readable at 2× after. In PIL it is a
5×5 kernel with only the middle row filled, applied before a 2× LANCZOS upscale, an unsharp mask (radius 4, 160 %,
threshold 2) and autocontrast (cutoff 0.5); transpose the kernel for horizontal stripes. `verso scans descreen` is
that pipeline.

## Subagents

Measured over one session of four agents on about a hundred pages: they covered ground well, found «умеръ въ 1807
году» in a column the lead reader had cropped away, and reported honest negatives; they misread patronymics that
survived their own zoom checks — «Мартыновъ» for Маркеловъ, «Никифоровъ» for Нефедовъ, «Степанъ» for Семенъ — and
one declared a range clean that held the target двор. On the reading benchmark, people and patronymics a reader did
not see at all were over a third of Opus 5.5 at high's silent errors (asking for «?» instead of a blank did not bring
them back — measured through the API, not on the DSL route); the last third of a long двор read about 1.4× as badly
as its start. Fable 5.2 at high left 4.0 silent errors per 100 names against 7.3 for Opus 5.5 at high (two runs each,
through the API, not as a subagent), Opus 5.6 at medium 1.5 (`metric-books`' `EVIDENCE.md`, «Subagents and models»). A much bigger range per agent flags less and leaves more silent errors.

## Rolls

In the case behind «re-read before choosing», a wife «Ѳеодосья» in one roll and «Евдокія» in the next: the later
reading was the wrong one. One confession list's двор tied a birth, two weddings and a later revision's двор into one
household.

## Worked example

Маниловка РС‑6 1811 (АРХИВ 1-1-100, лл. 88–131, 87 scans, 402 households). Target: the Маниловы, known from РС‑8 1834
as семьи 412, 413, 417, 420, 431, 436.

1. 1816 ages from the 1834 file → minus 5 → 1811 ages. Лаврентій Никоновъ 41, Кондратъ 34, Онисимъ Ѳилиповъ 52,
   Прохоръ Онисимовъ 29, Евсѣй 22.
2. `village.db`: «Никонъ Ѳилиповъ» died 1789 — before the 1795 revision, so he will not be in the list. Expect his
   sons to open a двор as «Никоновы дети».
3. 1834 семья 412 ÷ 448 households ≈ the tail of the дело → search pages 074–086 first.
4. Margin montages over the tail → двор 361 «Лаврентій ⎫ Никоновы дети / Кондратъ ⎬», 26 → 42 and 18 → 34. Seven age
   points agree within a year. Двор 362 next door is Онисимъ Ѳилиповъ 37 → 53.
5. Двор 384 gives the root: Ѳилипъ Савельевъ, 64 at the 1795 revision, born about 1731.
6. Five of the six 1834 households resolve onto three дворы of 1811.

Total cost: about twenty-five image reads, a dozen of them single-word crops settling disputed letters.
