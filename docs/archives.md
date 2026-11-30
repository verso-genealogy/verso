# Archives and sources

**English** · [Русский](archives.ru.md)

Three small tools between a record and where it came from: `verso echz` downloads a case's scans from an
archive's electronic reading room, `verso show-record` finds a record in its DSL file, and
`verso fetch-record` sets a record of a Google Sheet beside the CSV written of it. What to do with the
scans once they are on disk is [the scan tools](scans.md).

## Scans from a reading room

Many Russian regional archives run their electronic reading room (ЭЧЗ) on one platform, КАИСА-Архив, and
speak one protocol. `verso echz` knows two of them, chosen with `--archive`: `gavo` (the State Archive of
Vladimir Oblast, the default) and `gato` (the State Archive of Tambov Oblast). Another archive on the
platform differs only by its configuration in `verso.ru.archives.kaisa`.

**Access.** The reading room sells access by the hour, and it is activated by hand in the personal cabinet.
Until it is, the viewer gives no page at all — an empty answer, not an error — and `meta` cannot list a
case's scans. The hour runs while you work, so find the case and the folios you want in the archive's
catalogue before activating it. The session's token goes into `echz_token.txt` in the current directory,
copied from the signed-in browser session of the reading room as the reading room stores it: for `gavo`
with its `Bearer ` in front, for `gato` the bare JWT.

Every step works in the current directory, one case at a time, and each can be run again. `meta` saves the
archive in `echz_meta.json`, and `notes` and `get` use it: `--archive` is given to `meta`, and naming another
archive to a later step is refused. A `meta` of another case removes the `notes.json` of the one before.

```
verso echz --archive gavo meta 100 2 345
verso echz get 51-119
```

- `meta FUND INVENTORY CASE` finds the case and writes `echz_meta.json`: its title, dates, its folio count
  by the inventory, its number of scans and the address of each. A case that is not digitised, or numbers
  that are wrong, is refused; a case found with no page means the hour is not active.
- `get FOLIOS` downloads the scans of those folios — `51-119`, `51,60-64`, or `all` — into
  `<fund>-<inventory>-<case>/` (or `--out`), each under the archive's name of the scan (as `.jpg`), a scan
  already there skipped. `FOLIOS` takes numbers alone: `51` brings its lettered `51а` too. `--workers` (6)
  sets how many at once. A case's scans are named by the archive in several ways (a page and a folio, a
  spread of a verso and a recto, a folio behind a letter, the folio alone). A district's case may run to
  two thousand scans while a parish holds thirty folios of it, so without `notes.json` `get` finds the
  folios by a binary search over the names, not by reading every one; with it, `get` reads the index.
  `get all` without `notes.json` names the files by the scan's number (`0001.jpg`).
- `notes` reads the name of every scan into `notes.json` (`--workers`, 12) and prints the folio index: the
  range, the folios missing, the spreads, the lettered folios («51а»), and the scans that are no folio (a
  cover, the inner inventory, the certifying leaf). Run it for the whole picture. Where the names carry no
  folio numbers, only `get all` downloads the case. A bare number (`001.jpg`) reads as a folio when at least a quarter of
  the names with no page prefix show a verso or a spread (`002об-003.jpg`); otherwise it is a scan's
  number. A `notes.json` a session left half done is still read as complete: run `notes` again.

A scan that could not be downloaded is listed as `NOT downloaded` with a word on 302 and 402 — the session
or the hour ran out — and `get` exits 1. Renew the token or the access and run the same command again: what
is on disk is skipped. A session that runs out while `get` searches shows as names that carry no folio
number. Without `echz_token.txt` a step says so and stops.

## A record in its DSL file

```
verso show-record Степанчиково 1850 рождение 1
```

`verso show-record VILLAGE_DIR YEAR TYPE NUMBER` prints the lines of the year's DSL file where the record
of that number begins — two lines before it and ten after —, with the file and line. `TYPE` is `рождение`,
`брак`, `смерть`, `развод` or `ревизия`; the file is the year's
`*_<births|marriages|deaths|divorces|census>_<year>.py`, the first one found where a year has two. The
number is matched on the line that opens the record (`birth(1,`), so it is a whole number. A number the
book used twice (two months each starting from 1) prints each. For `ревизия`, `NUMBER` counts the file's
households from 0, and the whole household is printed. Nothing found exits 1.

## A record in its sheet

A village whose records were first typed into a Google Sheet, in the `familio-extended` layout, can
compare a record of the sheet with the CSV the DSL writes of it:

```
verso fetch-record --site stepanchikovo births 1850 1 -g муж -m 1
```

`verso fetch-record --site SITE TYPE YEAR NUMBER` finds the record by its number and month (`-m`, 1–12),
and its sex for a birth or a death (`-g`, `муж` or `жен`), in the sheet's tab of that type and in the
year's `<csv_prefix>_<year>_<type>_familio.csv`, and prints their fields side by side; a field that both
hold and that differs is marked `← DIFF` (one empty and one not is not marked). `TYPE` is `births`, `marriages` or `deaths`. `--source sheet` or `--source csv`
shows one of them. `SITE` names the village by its `[sheets] site` in `village.toml`, the table that also
gives the sheet's id and the CSV's prefix. The sheet is read with `gspread` (the extra `verso-ru[sheets]`),
which needs a Google OAuth client file (`~/.config/gspread/credentials.json`) and asks for a sign-in the
first time; `--source csv` needs neither. Nothing found in either exits 1.
