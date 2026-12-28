# A village's site

**English** · [Русский](site.ru.md)

`verso site` writes a village's records as a static site: every book as the document it was read
from, record by record, with an index of the names and a search. Plain files — HTML, one
stylesheet, one script for the search, Verso's icon for the browser's tab and the footer (`assets/icon.svg`), and four
fonts of their own (SIL OFL 1.1, each beside its licence in `assets/fonts/`; GitHub's mark beside the
footer's link to the village's repository on github.com is drawn inline, its MIT licence in `assets/`) — that any
host of static pages serves, at any path (`verso.ru.site`). Nothing is fetched from another host.

```sh
verso site --village V --out _site
    [--records DIR] [--docs DIR] [--title T] [--summary S]
    [--repo-url U] [--site-url U] [--revision R]
    [--license NAME --license-url U] [--strict]
```

`--out` is a new or an empty directory. Exit 0; 1 with `--strict` when a DSL file did not import
or the built site holds a dead link; 2 for a refusal — a directory that holds something, two books
of one address, prose that links nowhere, two persons of one address.

## What is drawn

The records are built as `verso export-records` builds them — or read from an export, `--records`
— and drawn by the interface's schema, `ui-v1.json`: a kind's dates, its people in the order of
the book's columns, the members of a household as a table, a card of an external catalog with the
link to it. So the site shows what the [records JSON](records-json.md) holds, and a field the
vocabulary gains reaches the page by itself.

- **What the record writes is the text; what the library derived stands beside it, marked.** A
  name is shown in the spelling of the source; a modern form, a surname a child takes from the
  father, an estate carried from a parent are set in another face. A newborn's patronymic, where the
  record writes none, is the father's as the library derives it (`derive_patronymic`: what the Geni translator
  and the CSV give the child) — the site's own, not the records JSON's, and marked the same. A value the book's defaults
  give every entry — the parish as the place, «крестьянин» — is said once, at the head of the book.
- **An unread record is shown and marked.** A record that is `reviewed=False` carries a mark, and
  its book and the front page count them ([the review ratchet](review-ratchet.md)). The mark is the
  export's verdict of the built record (`review`), never the presence of a key: a leaf released
  inside a held set is read, its neighbours are not. A node that carries no verdict is refused.
- **A book of the civil registry says so**: its second date is a registration.
- **Not drawn**: the `#` comments of the DSL (`note`), a path to a scan (`scan_file`), the labels
  of a target, and nothing of Terraform or of a tree — the site reads records, not what was made
  of them. The index of names lists mentions, a persona of one record each; whom the researcher joined
  into a person has a page only where the village asks for it ([the pages of persons](#the-pages-of-persons)).
- **Every page says what made it**: the footer's last line, «Generated with Verso», links to Verso's
  repository, with Verso's small logo before the name. The licence and the data repository
  (`--repo-url`), in the line above it, are those of the village's data.

## The pages and their addresses

| Page | Address |
|---|---|
| the front page | `/` |
| the books by archive, fund and file | `books/` |
| a book and its records | `books/<village>/<fund>-<inventory>-<case>[_<part>]/[<year>/]<kind>/` |
| the cards of an external catalog | `cards/<village>/<kind>/` |
| the years, and the books of one | `years/`, `years/<year>/` |
| the surnames, and the mentions of one | `names/`, `names/<surname>/` |
| those written with no surname, by patronymic | `patronymics/`, `patronymics/<patronymic>/` |
| the persons, and one of them — where the village asks for them | `persons/`, `persons/<person>/` |
| the search and its index | `search/`, `search/index.json` |
| the settlement's prose | `about/`, `<page>/` |

A record's address is rule `r1` of its id: the page of the book it is cited from — the id less its
token — and the token as the anchor (`…/1900/birth/#f4`, `#m12~2`, `#m_1`). A record that states a
shelfmark of its own stands on that book's page. The segments of a book's path are Latin, by the
workspace's transliteration of addresses (`[translit] address`), whose profile is frozen; a page of
names is named by the name itself. So an address moves when the id does — a corrected number, sex
or shelfmark — and never with a rebuild: the same records make the same bytes. Two books whose ids
make one path are refused, naming both.

The years' page gives each year its books and counts its records: births, marriages and deaths each in a column of
its own, and every other kind — divorces, households of a revision or a confession list (a household is one record),
those in lists — in one, «other»; a column only where the dated books hold its kind, and none at all where one column
would repeat the total. Then the total, which the columns sum to, and, where a dated book holds a record not yet read
against its scan, how many of the year's are not. A year with none of a kind, or with every record read, leaves that cell empty. A book
with no year (the cards) stands below the table and is not counted.

The books' page opens with its contents: each archive, and its funds beside it, leads to its heading
below. The headings' anchors are made of the shelfmark, not of its words on the page, so a link to a fund
holds in any language: the archive by the same transliteration, then fund and inventory (`books/#gato`,
`books/#gato-1049-10`); `#unknown` for books of no archive, `#cards` for the cards. A second heading of one
spelling takes a number (`-2`).

Every link is relative, so the site is served the same from a project's path on a host and from a
domain of its own; to read a built site on your own machine, serve its directory
(`python -m http.server --directory _site`) — opened as files, a browser lists a directory where
a page links to one and lets the search fetch nothing. `--site-url` adds what needs the address: `sitemap.xml`, the
canonical links, and the links of `404.html`. Nothing is fetched from another host: no font, no
script, no counter.

## Finding a person

Without JavaScript: the index of surnames, a page for each with every mention of it in the order
of the years; a feminine form stands with its masculine one where the corpus has both. A surname
the library derived counts as one — a child stands under the father's. Those left with no surname
are found by the patronymic in the book's form, those with a name alone have a page of their own.
A reading in doubt («Сидоров?») stands, marked, on the page of the name read surely; one not made
out has a page of its own in the index's last section; a «?» alone is no name to find anyone by.
A record's card links the surname it shows to the page of the index its mention stands on — the
written one, else the modern one beside the name — so from a mention the reader reaches every other
of that name. A woman indexed by a maiden name the card does not show has no such link.

A mention is one line in the same words wherever it is listed — a surname's page, a person's, the search —: the year
of the book (a card's own date is on a person's page alone), who the person is in the record («отец невесты»,
«умершая»), the name as written with the modern form under it, and the record by its kind and number («Рождение № 7
(м)», «Двор № 12»), its book in the hint and, where it is another than the site's own, the parish under it. On a phone
a line is a block.

With it: the search reads `search/index.json` once and looks for every word of the query in the
modern and the written forms, folded — lower case, the letters the 1918 reform dropped as their
modern ones, no hard sign at a word's end — so «Феодор» finds «Ѳеодоръ». A result of an unread
record carries the same mark as the record. The found are counted over a table of such lines, the first 200 of them drawn.

The search page narrows what it finds by years (a book without a year — the cards — is left out of
any bound), by source (metric books, civil registers, revisions and confession lists, other lists,
the cards of external catalogs), by parish, and to the records read against their scans. It draws
only the filters its site has a use for, and the address keeps them with the query
(`?q=федор&from=1850&source=census`), so a narrowed search is a link to send.

## The pages of persons

A village whose [folds](persons.md) say which records are one person can give each a page. It asks for them in
its `village.toml`, by the year of the publication; without the year the site is as it was, byte for byte, and the
folds are not drawn.

```toml
[site]
published = 2026

[site.moved]
ivan_petrov = "ivan_petrovich_sidorov"
petr_1850 = ""
```

- **Whose page.** A person of two mentions or more among the records the site draws. A mention in a record the site
  does not hold is passed by.
- **What it says.** The name — the fold's, else the form most records give —, the spellings of the books; the birth
  surname a fold gives, beside the married one, or once where nothing says another surname; the life by dates; the
  parents, the spouses, under each the children of that marriage on a line of their own, the children of no known other parent on the last, the brothers and sisters; the godparents, the
  godchildren and the couples the person stood surety for; and every mention, with the role, the spelling, the age and
  the record. Each fact leads to its record, and a record not read against its scan carries its mark here too. A
  relative with no page of their own leads to the record that names them, under a dotted line.
- **Whom the folds do not join.** Two wives of one name and patronymic in the records of one man's children stand as one line, with
  the number of the mentions nobody joined. A brother is said to be of one father (or mother) alone where the folds
  hold the two mothers (or fathers) for two persons; where the other parent is not known to be the same, the page says so.
- **What the researcher adds** — a date, a place, an occupation, a cause of death, a part of the name a fold writes beside the
  records (`name=`, `fixed=`, `known=`) — is said to be no record's. The comments of the folds are never drawn; the page links to the fold's lines in the repository (`--repo-url`).
- **The possibly living.** One born 110 years before the publication or later — for 2026, in 1916 or later — whose death neither
  a record nor the fold says, has no page and is not named on anybody else's: a line counts such children, brothers
  or godchildren without a name. Where records disagree about the birth, or bound it («after 1916»), the latest year
  they allow is taken; `fixed=` of the fold settles it. A date on record weighs more than an age. One whose birth nothing dates is hidden where they are first written in the
  boundary year or later and a record names them as somebody's child — a parent or a spouse is taken to be 14 or older in the record —, or where
  another mention of the same spouse is dated so late. The rule is of the pages of persons alone: the books show the records as they
  are. `published` is written by hand, so that a rebuild makes the same bytes; it moves with a new publication.
- **From a record.** Beside the name of one who has a page the record's card carries a count of the mentions, a link to it; the
  menu and the front page lead to the index of the persons, by surname.

A person's address is the fold's id, in the Latin of the addresses' transliteration. A fold renamed after the
publication is written into `[site.moved]`, the old id to the new one: the old address keeps a page that leads to the new. An empty string
says that the page was taken down. An old id that is a page still, a new one that has none, and two old ids of one address are refused. Two folds whose ids make
one address are refused too.

## The settlement's prose

`<village>/docs/*.md` (`--docs`) become pages: `README.md` is the contents (`about/`), every other
file a page under its own name, in the order the contents links them. A link to another page of
the prose leads to that page; a link to a DSL file leads to its book on the site; any other link
into the workspace leads to the repository (`--repo-url`), and is refused where none is named. A
link out of the workspace, a link to nothing and an image are refused, and so is a page that is a
link to another file (a symlink); raw HTML in the text is shown as text. The front page's paragraph about the settlement is `--summary`, else the first
paragraph of `history.md` as plain text, on one line: a paragraph written on several lines has its lines
joined by a space.

A heading's id is GitHub's — its text in lower case, everything but letters, digits, `_`, `-` and spaces
dropped, each space a hyphen, a heading met again numbered (`-1`) — so a link to a section
(`places.md#храмы`) reads the same in the repository and on the site; a link to a section the page
lacks fails a `--strict` build. A page is named by letters, digits, `_` and `-`, and may not take
a name the site keeps for itself, in any case of its letters: `assets`, `books`, `cards`, `years`,
`names`, `patronymics`, `persons`, `search`, `about` (`verso.ru.site.RESERVED`).

Markdown is read by markdown-it-py (CommonMark and tables), the extra `verso-ru[site]`; a village
without prose needs none.

## On GitHub Pages

A repository of a village's DSL builds its site on every push and deploys it from the default
branch; a pull request gets the same build as an artifact.

```yaml
jobs:
  site:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: '3.14'
      - run: pip install 'verso-ru[site]'
      - run: verso site --village Горюхино --out _site --strict
      - uses: actions/upload-pages-artifact@v5.0.0
        with:
          path: _site
  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: site
    runs-on: ubuntu-latest
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
    steps:
      - uses: actions/deploy-pages@v5.0.1
```

The repository's Pages are set to build from GitHub Actions (Settings → Pages → Source) before
the first push: the workflow's token cannot switch them on.

## In Python

```python
from verso.ru.site import build

built = build(files, out=out, village="Горюхино", site_url="https://example.org/gorjuhino/")
built.pages, built.bytes, built.unreviewed     # what was written
built.persons, built.hidden                    # pages of persons, and persons left without one as possibly living
built.problems                                 # dead links and anchors, an id met twice: empty when sound
```

`files` are records-v1 file nodes of one village, in any order. `persons=` is the village's `persons.json`, and
`settings=Settings(2026)` the year and the moved addresses; without either there are no pages of persons. `verso.ru.site.check.verify(out)`
judges any built directory the same way.
